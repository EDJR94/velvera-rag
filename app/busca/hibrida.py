from langchain_core.documents import Document

from app.acesso import Acesso
from app.busca.base import Buscador
from app.indice.banco import BancoDeVetores


class BuscaHibrida(Buscador):
    """
    Busca híbrida dentro do Qdrant.

    O banco devolve duas listas do mesmo índice: a do vetor denso e a do BM25.
    Junta com RRF (Reciprocal Rank Fusion): em cada lista o trecho ganha ponto pela
    posição, não pela nota, porque cosseno e BM25 não estão na mesma escala.
    Quem aparece bem nas duas sobe.

    No Agent Retrieval o reranking é do próprio banco, o VertexRanker do Google.
    Com reordenar=True, a busca pede a híbrida já reordenada por ele (a hibrida_rerank de lá).
    """

    nome = "hibrida"

    def __init__(self, banco: BancoDeVetores, reordenar: bool = False):
        self.banco = banco
        self.modo = "hibrida_rerank" if reordenar else "hibrida"
        self.nome = self.modo

    def buscar(self, consulta: str, acesso: Acesso, k: int) -> list[Document]:
        return self.banco.buscar(consulta, k, acesso, modo=self.modo)
