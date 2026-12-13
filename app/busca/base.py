"""
BUSCADOR: recebe a consulta (a pergunta já em inglês) e devolve os k melhores trechos.

Todo buscador tem a mesma cara por fora. Por isso dá para trocar um pelo outro
e comparar todos no mesmo placar.
"""

from abc import ABC, abstractmethod

from langchain_core.documents import Document

from app.acesso import Acesso


class Buscador(ABC):
    nome = ""

    @abstractmethod
    def buscar(self, consulta: str, acesso: Acesso, k: int) -> list[Document]: ...
