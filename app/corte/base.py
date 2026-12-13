"""
CORTADOR: divide um documento em trechos menores.

O modelo de IA só recebe os trechos que a busca achou, então o jeito de cortar muda tudo:
trecho grande demais mistura assuntos e gasta mais; trecho pequeno demais perde o contexto.

Todo cortador funciona igual por fora: recebe as páginas de UM documento e devolve os trechos.
Cada jeito de cortar só precisa dizer como dividir o texto (o método dividir).
"""

import uuid
from abc import ABC, abstractmethod

from langchain_core.documents import Document

SEPARADOR_DE_PAGINAS = "\n\n"
_ESPACO_DOS_IDS = uuid.UUID("6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")


def juntar_paginas(paginas: list[Document]) -> tuple[str, list[tuple[int, int]]]:
    """Junta o texto das páginas e anota onde cada página começa: [(posição, número da página)]."""
    partes, inicios, posicao = [], [], 0
    for pagina in paginas:
        inicios.append((posicao, pagina.metadata["pagina"]))
        partes.append(pagina.page_content)
        posicao += len(pagina.page_content) + len(SEPARADOR_DE_PAGINAS)
    return SEPARADOR_DE_PAGINAS.join(partes), inicios


def pagina_da_posicao(posicao: int, inicios: list[tuple[int, int]]) -> int:
    pagina = inicios[0][1]
    for inicio, numero in inicios:
        if inicio <= posicao:
            pagina = numero
    return pagina


def com_posicoes(texto: str, pedacos: list[str]) -> list[tuple[int, str]]:
    """Acha onde cada pedaço começa dentro do texto (os divisores do LangChain só devolvem o texto)."""
    resultado, a_partir_de = [], 0
    for pedaco in pedacos:
        inicio = texto.find(pedaco, a_partir_de)
        if inicio < 0:
            inicio = max(texto.find(pedaco), 0)
        else:
            a_partir_de = inicio + 1
        resultado.append((inicio, pedaco))
    return resultado


class Cortador(ABC):
    nome = ""

    @abstractmethod
    def dividir(self, texto: str) -> list[tuple[int, str]]:
        """Divide o texto do documento em pedaços: [(posição onde começa, texto do pedaço)]."""

    def cortar(self, paginas: list[Document]) -> list[Document]:
        if not paginas:
            return []
        texto, inicios = juntar_paginas(paginas)
        trechos = []
        for posicao, pedaco in self.dividir(texto):
            pedaco = pedaco.strip()
            if not pedaco:
                continue
            ficha = dict(paginas[0].metadata)
            ficha["pagina"] = pagina_da_posicao(posicao, inicios)
            ficha["trecho"] = len(trechos) + 1
            ficha["corte"] = self.nome
            # O nome do documento vai no começo de cada trecho. Sem isso, um trecho que diz
            # só "Battery life: 8 days" não sabe de qual produto está falando.
            cabecalho = f"{ficha['titulo']} (página {ficha['pagina']})"
            trechos.append(
                Document(
                    id=str(uuid.uuid5(_ESPACO_DOS_IDS, f"{self.nome}/{ficha['arquivo']}/{ficha['trecho']}")),
                    page_content=f"{cabecalho}\n{pedaco}",
                    metadata=ficha,
                )
            )
        return trechos
