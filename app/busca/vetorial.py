from langchain_core.documents import Document

from app.acesso import Acesso
from app.busca.base import Buscador
from app.indice.banco import BancoDeVetores


class BuscaVetorial(Buscador):
    """
    Busca por significado: compara o vetor da consulta com o vetor de cada trecho.
    Acha "bateria do relógio" mesmo se o texto disser "battery life of the watch".
    Erra mais com nomes, códigos e números exatos ("VP-301", "8+ Gen 1").
    """

    nome = "vetorial"

    def __init__(self, banco: BancoDeVetores):
        self.banco = banco

    def buscar(self, consulta: str, acesso: Acesso, k: int) -> list[Document]:
        return self.banco.buscar(consulta, k, acesso)
