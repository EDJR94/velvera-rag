from app.corte.base import Cortador


class CorteFixo(Cortador):
    """
    Corta a cada N caracteres, sem olhar parágrafo, frase ou palavra.
    É o jeito mais simples. Serve de base para comparar: os outros precisam ganhar dele.
    A sobreposição repete o fim de um trecho no começo do próximo, para não perder o que caiu no corte.
    """

    nome = "fixo"

    def __init__(self, tamanho: int = 800, sobreposicao: int = 100):
        self.tamanho = tamanho
        self.passo = tamanho - sobreposicao

    def dividir(self, texto: str) -> list[tuple[int, str]]:
        return [(inicio, texto[inicio : inicio + self.tamanho]) for inicio in range(0, len(texto), self.passo)]
