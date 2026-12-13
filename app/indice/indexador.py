"""
INDEXADOR: prepara tudo para a busca.

  1. lista os PDFs no armazém (pasta dados/pdfs ou o bucket)
  2. lê cada um com a ficha dele (documento sem ficha fica de fora)
  3. corta em trechos
  4. guarda os trechos no Qdrant, com o vetor denso e o BM25 no mesmo índice

Rode de novo sempre que um PDF mudar. A coleção antiga é apagada antes.
"""

from pathlib import PurePosixPath

from langchain_core.documents import Document

from app.armazem import Armazem
from app.corte import Cortador
from app.documentos import Fichas, LeitorDePDF
from app.indice.banco import BancoDeVetores


class Indexador:
    def __init__(self, armazem: Armazem, fichas: Fichas, leitor: LeitorDePDF | None = None):
        self.armazem = armazem
        self.fichas = fichas
        self.leitor = leitor or LeitorDePDF()
        self.sem_ficha: list[str] = []

    def ler_documentos(self) -> list[list[Document]]:
        """As páginas de cada documento: uma lista por PDF."""
        documentos = []
        for caminho in self.armazem.listar("pdfs/"):
            nome = PurePosixPath(caminho).name
            if not nome.lower().endswith(".pdf"):
                continue
            ficha = self.fichas.do_arquivo(nome)
            if ficha is None:
                self.sem_ficha.append(nome)  # na dúvida, ninguém vê
                continue
            paginas = self.leitor.ler(nome, self.armazem.ler(caminho), ficha)
            if paginas:
                documentos.append(paginas)
        return documentos

    @staticmethod
    def cortar(documentos: list[list[Document]], cortador: Cortador) -> list[Document]:
        return [trecho for paginas in documentos for trecho in cortador.cortar(paginas)]

    def indexar(self, cortador: Cortador, banco: BancoDeVetores) -> list[Document]:
        trechos = self.cortar(self.ler_documentos(), cortador)
        banco.apagar_tudo()
        banco.guardar(trechos)
        return trechos
