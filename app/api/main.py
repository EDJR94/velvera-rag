"""
A API: o assistente atrás de um endereço HTTP.

    uv run uvicorn app.api.main:app --reload       (depois abra http://localhost:8000/docs)

Rotas:
  GET  /saude              a API está de pé?
  GET  /usuarios           os usuários de teste e o que cada um pode ver
  GET  /documentos/{nome}  o PDF de uma fonte, para abrir ou baixar
  POST /perguntar          {"pergunta": "...", "usuario": "dora", "anterior": ""}
  POST /perguntar/fluxo    a mesma pergunta, com a resposta chegando aos poucos

Se CHAVE_DA_API estiver no .env, as rotas (menos /saude) pedem o cabeçalho X-Chave com ela.
Na nuvem isso impede que um estranho gaste a sua cota do Gemini.
Num sistema de verdade, o usuário viria do login da empresa, e não do pedido.
"""

import json
import secrets
from collections.abc import Callable, Iterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field

from app.armazem import Armazem, ArmazemPasta, achar_pdf, criar_armazem
from app.config import USUARIOS, Configuracao
from app.resposta import Assistente
from app.resposta.assistente import Evento, Fonte


class Pedido(BaseModel):
    pergunta: str = Field(min_length=1, max_length=500)
    usuario: str
    anterior: str = Field(default="", max_length=500)


class FonteDaResposta(BaseModel):
    arquivo: str
    pagina: int
    trecho: str
    titulo: str = ""
    caminho: str = ""  # dentro de dados/, por exemplo pdfs/publicos/velvera_watch.pdf


class RespostaDaApi(BaseModel):
    resposta: str
    respondeu: bool
    consulta: str
    fontes: list[FonteDaResposta]
    arquivos_locais: bool = False  # True quando os PDFs estão na pasta dados/ deste computador


def criar_app(
    montar: Callable[[Configuracao], Assistente] | None = None,
    config: Configuracao | None = None,
    armazem: Armazem | None = None,
) -> FastAPI:
    config = config or Configuracao()
    if montar is None:
        from app.montagem import montar_assistente

        montar = montar_assistente

    @asynccontextmanager
    async def ciclo_de_vida(api: FastAPI):
        api.state.assistente = montar(config)  # monta uma vez só, quando a API sobe
        api.state.armazem = armazem or criar_armazem(config)
        yield

    api = FastAPI(title="Assistente de suporte da Velvera", lifespan=ciclo_de_vida)

    def conferir_chave(x_chave: str | None = Header(default=None)) -> None:
        esperada = config.chave_da_api.get_secret_value() if config.chave_da_api else ""
        if esperada and not secrets.compare_digest(x_chave or "", esperada):
            raise HTTPException(status_code=401, detail="Chave da API inválida ou ausente.")

    @api.get("/saude")
    def saude() -> dict:
        return {"ok": True}

    @api.get("/usuarios", dependencies=[Depends(conferir_chave)])
    def usuarios() -> dict[str, list[str]]:
        return USUARIOS

    def fontes_de(fontes: list[Fonte], request: Request) -> list[FonteDaResposta]:
        armazem_atual: Armazem = request.app.state.armazem
        return [
            FonteDaResposta(
                arquivo=fonte.arquivo,
                pagina=fonte.pagina,
                trecho=fonte.trecho,
                titulo=fonte.titulo,
                caminho=achar_pdf(armazem_atual, fonte.arquivo) or "",
            )
            for fonte in fontes
        ]

    def resposta_da_api(resposta, request: Request) -> RespostaDaApi:
        return RespostaDaApi(
            resposta=resposta.texto,
            respondeu=resposta.respondeu,
            consulta=resposta.consulta,
            fontes=fontes_de(resposta.fontes, request),
            arquivos_locais=isinstance(request.app.state.armazem, ArmazemPasta),
        )

    @api.get("/documentos/{nome}", dependencies=[Depends(conferir_chave)])
    def documento(nome: str, request: Request) -> Response:
        caminho = achar_pdf(request.app.state.armazem, nome)
        if caminho is None:
            raise HTTPException(status_code=404, detail="Documento não encontrado.")
        return Response(
            content=request.app.state.armazem.ler(caminho),
            media_type="application/pdf",
            headers={"Content-Disposition": f'inline; filename="{nome}"'},
        )

    @api.post("/perguntar", dependencies=[Depends(conferir_chave)])
    def perguntar(pedido: Pedido, request: Request) -> RespostaDaApi:
        if pedido.usuario not in USUARIOS:
            raise HTTPException(status_code=404, detail="Usuário desconhecido.")
        assistente: Assistente = request.app.state.assistente
        resposta = assistente.responder(pedido.pergunta, pedido.usuario, anterior=pedido.anterior)
        return resposta_da_api(resposta, request)

    @api.post("/perguntar/fluxo", dependencies=[Depends(conferir_chave)])
    def perguntar_fluxo(pedido: Pedido, request: Request) -> StreamingResponse:
        """A resposta em linhas JSON. Cada linha é um aviso, o texto até ali, ou o fim."""
        if pedido.usuario not in USUARIOS:
            raise HTTPException(status_code=404, detail="Usuário desconhecido.")
        assistente: Assistente = request.app.state.assistente

        def linhas() -> Iterator[str]:
            for evento in assistente.responder_em_fluxo(pedido.pergunta, pedido.usuario, anterior=pedido.anterior):
                yield json.dumps(evento_em_dict(evento, request), ensure_ascii=False) + "\n"

        return StreamingResponse(
            linhas(),
            media_type="application/x-ndjson",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    def evento_em_dict(evento: Evento, request: Request) -> dict:
        dados: dict = {"tipo": evento.tipo, "texto": evento.texto}
        if evento.resposta is not None:
            pronta = resposta_da_api(evento.resposta, request)
            dados.update(pronta.model_dump())
        return dados

    return api


app = criar_app()
