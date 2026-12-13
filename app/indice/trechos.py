"""
Exporta os trechos cortados para um JSONL (um trecho por linha), para abrir e ler.
A busca não usa este arquivo: o texto fica no Qdrant, junto do vetor.
"""

import json

from langchain_core.documents import Document

from app.armazem import Armazem


def caminho_dos_trechos(corte: str) -> str:
    return f"indice/trechos-{corte}.jsonl"


def salvar_trechos(armazem: Armazem, corte: str, trechos: list[Document]) -> None:
    linhas = [
        json.dumps({"id": t.id, "texto": t.page_content, "ficha": t.metadata}, ensure_ascii=False) for t in trechos
    ]
    armazem.escrever(caminho_dos_trechos(corte), ("\n".join(linhas) + "\n").encode("utf-8"))


def carregar_trechos(armazem: Armazem, corte: str) -> list[Document]:
    texto = armazem.ler(caminho_dos_trechos(corte)).decode("utf-8")
    trechos = []
    for linha in texto.splitlines():
        if linha.strip():
            item = json.loads(linha)
            trechos.append(Document(id=item["id"], page_content=item["texto"], metadata=item["ficha"]))
    return trechos
