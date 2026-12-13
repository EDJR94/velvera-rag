from pathlib import Path

from langchain_core.documents import Document

from app.acesso import Acesso
from app.busca.base import Buscador


class Reranqueador:
    """
    Um modelo pequeno (cross-encoder) que lê a consulta e o trecho juntos e dá uma nota.
    É mais preciso que comparar vetores, mas bem mais lento. Por isso só reordena
    os melhores candidatos que a busca já achou. Roda no computador, sem o Google.
    O modelo é em inglês: por isso a consulta chega traduzida.
    """

    MODELO = "Xenova/ms-marco-MiniLM-L-6-v2"

    def __init__(self, pasta_modelos: Path, modelo: str = MODELO):
        from fastembed.rerank.cross_encoder import TextCrossEncoder

        self._modelo = TextCrossEncoder(model_name=modelo, cache_dir=str(pasta_modelos))

    def ordenar(self, consulta: str, trechos: list[Document]) -> list[Document]:
        if not trechos:
            return []
        notas = list(self._modelo.rerank(consulta, [trecho.page_content for trecho in trechos]))
        ordem = sorted(range(len(trechos)), key=lambda i: notas[i], reverse=True)
        return [trechos[i] for i in ordem]


class BuscaComReranking(Buscador):
    """Pega mais candidatos que o necessário (20) de outra busca e deixa o reranqueador escolher os k melhores."""

    def __init__(self, base: Buscador, reranqueador: Reranqueador, candidatos: int = 20):
        self.base = base
        self.reranqueador = reranqueador
        self.candidatos = candidatos
        self.nome = f"{base.nome}_rerank"

    def buscar(self, consulta: str, acesso: Acesso, k: int) -> list[Document]:
        candidatos = self.base.buscar(consulta, acesso, self.candidatos)
        return self.reranqueador.ordenar(consulta, candidatos)[:k]
