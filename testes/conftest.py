"""
Peças falsas para os testes rodarem sem internet, sem o Google e em segundos.

O teste não quer saber se o Gemini é bom: quer saber se o NOSSO código faz a coisa certa
com o que o Gemini devolve. Então o Gemini vira um ChatFalso que devolve o que o teste mandar.
"""

import hashlib
import math
import re
import uuid

import pytest
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from app.config import Configuracao


class EmbeddingFalso(Embeddings):
    """Vetor feito das palavras do texto: textos com palavras em comum ficam parecidos."""

    dimensao = 64
    nome = "falso"

    def _vetor(self, texto: str) -> list[float]:
        vetor = [0.0] * self.dimensao
        for palavra in re.findall(r"[a-z0-9]+", texto.lower()):
            vetor[int(hashlib.md5(palavra.encode()).hexdigest(), 16) % self.dimensao] += 1.0
        tamanho = math.sqrt(sum(x * x for x in vetor)) or 1.0
        return [x / tamanho for x in vetor]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vetor(texto) for texto in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vetor(text)


class _Chunk:
    def __init__(self, content: str):
        self.content = content


class ChatFalso:
    """Faz o papel do Gemini: para cada formato pedido, devolve a próxima resposta preparada desse formato."""

    def __init__(self, *respostas):
        self.respostas = list(respostas)
        self.recebidas: list = []

    def with_structured_output(self, esquema, **_):
        return _SaidaEstruturada(self, esquema)

    def bind(self, **_):
        """O fluxo limita o tamanho da resposta. O teste ignora esse limite."""
        return self

    def stream(self, mensagens):
        """A tela pede texto, não JSON: a resposta e, na última linha, os trechos usados."""
        self.recebidas.append(mensagens)
        for i, resposta in enumerate(self.respostas):
            if resposta.__class__.__name__ == "RespostaDaIA":
                escolhida = self.respostas.pop(i)
                if not escolhida.encontrou or not escolhida.resposta.strip():
                    bruto = "NAO_ENCONTREI"
                else:
                    numeros = ", ".join(str(n) for n in escolhida.trechos_usados)
                    bruto = f"{escolhida.resposta}\nTRECHOS: {numeros}"
                for n in range(0, len(bruto), 12):
                    yield _Chunk(bruto[n : n + 12])
                return
        raise AssertionError("O teste não preparou uma RespostaDaIA para o fluxo")


class _SaidaEstruturada:
    def __init__(self, chat: ChatFalso, esquema):
        self.chat = chat
        self.esquema = esquema

    def invoke(self, mensagens):
        self.chat.recebidas.append(mensagens)
        for i, resposta in enumerate(self.chat.respostas):
            if isinstance(resposta, self.esquema):
                return self.chat.respostas.pop(i)
        raise AssertionError(f"O teste não preparou uma resposta do tipo {self.esquema.__name__}")


def trecho(nome: str, texto: str, arquivo: str = "manual.pdf", nivel: str = "publico", **ficha) -> Document:
    """Um trecho pronto, como o cortador faria."""
    metadata = {
        "arquivo": arquivo,
        "titulo": arquivo.removesuffix(".pdf").replace("_", " ").title(),
        "pagina": 1,
        "trecho": 1,
        "corte": "teste",
        "nivel": nivel,
        "vale_de": 20000101,
        "vale_ate": 20991231,
    }
    metadata.update(ficha)
    return Document(id=str(uuid.uuid5(uuid.NAMESPACE_URL, nome)), page_content=texto, metadata=metadata)


@pytest.fixture
def trechos() -> list[Document]:
    return [
        trecho("relogio", "Velvera Watch Deluxe 46mm battery life: 8 days.", arquivo="velvera_watch.pdf"),
        trecho("buds", "Velvera Buds are IPX4 rated, safe for workouts and light rain.", arquivo="velvera_audio.pdf"),
        trecho("pecas", "VP-301 Charging port Velvera Nexus 1,900 4 days.", arquivo="spare_parts_prices.pdf", nivel="nivel2"),
        trecho("garantia_velha", "Battery: covered for 6 months.", arquivo="warranty_handbook_2023.pdf",
               nivel="nivel1", vale_de=20230101, vale_ate=20251231),
        trecho("garantia_nova", "Battery: covered for 18 months.", arquivo="warranty_handbook_2026.pdf",
               nivel="nivel1", vale_de=20260101),
        trecho("campanha", "Watch battery campaign: serial numbers starting with VW7 get a free battery.",
               arquivo="watch_battery_campaign.pdf", nivel="gerencia"),
    ]


@pytest.fixture
def config() -> Configuracao:
    """A configuração padrão, sem ler o .env de quem está rodando os testes."""
    return Configuracao(_env_file=None)
