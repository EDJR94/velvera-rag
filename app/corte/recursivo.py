from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.corte.base import Cortador, com_posicoes


class CorteRecursivo(Cortador):
    """
    O mais usado no mercado. Tenta cortar primeiro entre parágrafos; se o pedaço ainda
    ficar grande, entre linhas; depois entre palavras. Só corta uma palavra no meio se não tiver jeito.
    """

    nome = "recursivo"

    def __init__(self, tamanho: int = 800, sobreposicao: int = 100):
        self.divisor = RecursiveCharacterTextSplitter(chunk_size=tamanho, chunk_overlap=sobreposicao)

    def dividir(self, texto: str) -> list[tuple[int, str]]:
        return com_posicoes(texto, self.divisor.split_text(texto))
