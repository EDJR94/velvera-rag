from app.corte.base import SEPARADOR_DE_PAGINAS, Cortador


class CortePorPagina(Cortador):
    """
    Cada página do PDF vira um trecho. É natural para PDF e não corta nada no meio,
    mas uma página pode ter vários assuntos, e o trecho fica grande (mais texto para o modelo ler).
    """

    nome = "pagina"

    def dividir(self, texto: str) -> list[tuple[int, str]]:
        pedacos, posicao = [], 0
        for pagina in texto.split(SEPARADOR_DE_PAGINAS):
            pedacos.append((posicao, pagina))
            posicao += len(pagina) + len(SEPARADOR_DE_PAGINAS)
        return pedacos
