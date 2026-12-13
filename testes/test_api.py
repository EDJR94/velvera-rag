import json

import pytest
from fastapi.testclient import TestClient

from app.api.main import criar_app
from app.armazem import ArmazemPasta
from app.config import Configuracao
from app.resposta import Fonte, Resposta
from app.resposta.assistente import Evento


class AssistenteFalso:
    def responder(self, pergunta, usuario, data=None, anterior="", acesso=None):
        return Resposta(
            texto=f"Resposta para {usuario}: {pergunta}",
            respondeu=True,
            consulta="question in English",
            fontes=[Fonte(arquivo="velvera_watch.pdf", pagina=1, trecho="Battery life: 8 days.")],
        )

    def responder_em_fluxo(self, pergunta, usuario, data=None, anterior="", acesso=None):
        yield Evento("status", "Procurando nos documentos...")
        yield Evento("texto", f"Resposta para {usuario}: {pergunta}")
        yield Evento("fim", resposta=self.responder(pergunta, usuario, data, anterior, acesso))


@pytest.fixture
def cliente(tmp_path):
    config = Configuracao(_env_file=None, chave_da_api="segredo")
    app = criar_app(montar=lambda _: AssistenteFalso(), config=config, armazem=ArmazemPasta(tmp_path))
    with TestClient(app) as cliente:
        yield cliente


def test_saude_nao_pede_chave(cliente):
    assert cliente.get("/saude").json() == {"ok": True}


def test_sem_a_chave_nao_entra(cliente):
    assert cliente.get("/usuarios").status_code == 401
    assert cliente.get("/usuarios", headers={"X-Chave": "errada"}).status_code == 401
    assert cliente.get("/usuarios", headers={"X-Chave": "segredo"}).json()["caio"] == ["publico", "nivel1", "nivel2"]


def test_perguntar(cliente):
    resposta = cliente.post(
        "/perguntar", json={"pergunta": "Quanto dura a bateria?", "usuario": "dora"}, headers={"X-Chave": "segredo"}
    )
    assert resposta.status_code == 200
    assert resposta.json() == {
        "resposta": "Resposta para dora: Quanto dura a bateria?",
        "respondeu": True,
        "consulta": "question in English",
        "fontes": [
            {
                "arquivo": "velvera_watch.pdf",
                "pagina": 1,
                "trecho": "Battery life: 8 days.",
                "titulo": "",
                "caminho": "",
            }
        ],
        "arquivos_locais": True,
    }


def test_fluxo_chega_em_linhas(cliente):
    with cliente.stream(
        "POST",
        "/perguntar/fluxo",
        json={"pergunta": "Quanto dura a bateria?", "usuario": "dora"},
        headers={"X-Chave": "segredo"},
    ) as resposta:
        assert resposta.status_code == 200
        linhas = [json.loads(linha) for linha in resposta.iter_lines() if linha]

    assert [linha["tipo"] for linha in linhas] == ["status", "texto", "fim"]
    assert linhas[-1]["resposta"] == "Resposta para dora: Quanto dura a bateria?"
    assert linhas[-1]["respondeu"] is True


def test_pdf_da_fonte_baixa_e_recusa_caminho_estranho(tmp_path):
    pasta = tmp_path / "pdfs" / "publicos"
    pasta.mkdir(parents=True)
    (pasta / "manual.pdf").write_bytes(b"%PDF-1.4 manual")
    config = Configuracao(_env_file=None, chave_da_api="segredo")
    app = criar_app(montar=lambda _: AssistenteFalso(), config=config, armazem=ArmazemPasta(tmp_path))
    with TestClient(app) as cliente:
        cabecalho = {"X-Chave": "segredo"}
        pdf = cliente.get("/documentos/manual.pdf", headers=cabecalho)
        assert pdf.status_code == 200
        assert pdf.content == b"%PDF-1.4 manual"
        assert pdf.headers["content-type"] == "application/pdf"
        assert cliente.get("/documentos/outro.pdf", headers=cabecalho).status_code == 404
        assert cliente.get("/documentos/..%2Fsegredo.pdf", headers=cabecalho).status_code == 404
        assert cliente.get("/documentos/manual.pdf").status_code == 401


def test_usuario_desconhecido_e_pergunta_vazia(cliente):
    cabecalho = {"X-Chave": "segredo"}
    assert cliente.post("/perguntar", json={"pergunta": "oi", "usuario": "zé"}, headers=cabecalho).status_code == 404
    assert cliente.post("/perguntar", json={"pergunta": "", "usuario": "dora"}, headers=cabecalho).status_code == 422
