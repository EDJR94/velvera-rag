from langchain_core.documents import Document

from app.acesso import Acesso
from app.busca.base import Buscador
from app.indice.banco import BancoDeVetores


class BuscaPorPalavras(Buscador):
    """
    Busca por palavras (BM25), no índice esparso do Qdrant.
    Acha "VP-301" e "INR 15,000". Não entende sinônimo nem outra língua:
    "garantia" não encontra "warranty".
    """

    nome = "palavras"

    def __init__(self, banco: BancoDeVetores):
        self.banco = banco

    def buscar(self, consulta: str, acesso: Acesso, k: int) -> list[Document]:
        return self.banco.buscar(consulta, k, acesso, modo="palavras")
