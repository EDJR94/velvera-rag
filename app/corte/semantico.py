import re

import numpy as np
from langchain_core.embeddings import Embeddings

from app.corte.base import Cortador

# Fim de frase, começo de item de lista ou linha em branco
FIM_DE_FRASE = re.compile(r"(?<=[.!?])\s+|\n(?=[•\-–])|\n{2,}")


def dividir_em_frases(texto: str, maximo: int = 400) -> list[tuple[int, int]]:
    """As frases do texto, como (começo, fim). Tabelas viram uma frase enorme, então quebramos nas linhas."""
    frases, inicio = [], 0
    for fim in FIM_DE_FRASE.finditer(texto):
        frases.append((inicio, fim.start()))
        inicio = fim.end()
    frases.append((inicio, len(texto)))

    resultado = []
    for comeco, fim in frases:
        while fim - comeco > maximo:
            quebra = texto.rfind("\n", comeco, comeco + maximo)
            if quebra <= comeco:
                quebra = comeco + maximo
            resultado.append((comeco, quebra))
            comeco = quebra
        resultado.append((comeco, fim))
    return [(a, b) for a, b in resultado if texto[a:b].strip()]


class CorteSemantico(Cortador):
    """
    Corta onde o assunto muda. Divide o texto em frases, gera o embedding de cada uma
    e corta entre duas frases seguidas quando elas são muito diferentes
    (as mais diferentes do documento, acima do percentil escolhido).
    É a mesma ideia do SemanticChunker do LangChain, escrita aqui para dar para ver por dentro.
    Custa mais: precisa de um embedding para cada frase.
    """

    nome = "semantico"

    def __init__(self, embeddings: Embeddings, percentil: float = 90, tamanho_min: int = 200, tamanho_max: int = 1500):
        self.embeddings = embeddings
        self.percentil = percentil
        self.tamanho_min = tamanho_min
        self.tamanho_max = tamanho_max

    def dividir(self, texto: str) -> list[tuple[int, str]]:
        frases = dividir_em_frases(texto)
        if len(frases) < 3:
            return [(0, texto)]

        vetores = np.array(self.embeddings.embed_documents([texto[a:b] for a, b in frases]))
        vetores /= np.linalg.norm(vetores, axis=1, keepdims=True)
        # Distância entre cada frase e a seguinte: 0 = mesmo assunto, perto de 1 = assunto diferente
        distancias = 1 - (vetores[:-1] * vetores[1:]).sum(axis=1)
        limite = np.percentile(distancias, self.percentil)

        pedacos, comeco = [], frases[0][0]
        for i in range(1, len(frases)):
            fim_anterior = frases[i - 1][1]
            mudou_de_assunto = distancias[i - 1] > limite and fim_anterior - comeco >= self.tamanho_min
            ficaria_grande = frases[i][1] - comeco > self.tamanho_max
            if mudou_de_assunto or ficaria_grande:
                pedacos.append((comeco, texto[comeco:fim_anterior]))
                comeco = frases[i][0]
        pedacos.append((comeco, texto[comeco : frases[-1][1]]))
        return pedacos
