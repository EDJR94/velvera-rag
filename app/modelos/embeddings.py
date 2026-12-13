"""
EMBEDDINGS

Um embedding transforma um texto numa lista de números (um vetor).
Textos com sentido parecido viram vetores parecidos. É isso que a busca vetorial compara.

As três classes seguem a interface Embeddings do LangChain, então qualquer banco de vetores
do LangChain (Qdrant, Agent Retrieval...) aceita qualquer uma delas.
"""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from langchain_core.embeddings import Embeddings

from app.cache import CacheEmDisco


def normalizar(vetor) -> list[float]:
    """Deixa o vetor com tamanho 1. Assim a comparação por cosseno e por produto escalar dá o mesmo."""
    vetor = np.asarray(vetor, dtype=np.float32)
    return (vetor / (np.linalg.norm(vetor) or 1.0)).tolist()


class EmbeddingGemini(Embeddings):
    """
    Embeddings do Gemini, pelo Google Cloud. Não tem chave: a biblioteca do Google acha o login sozinha
    (no seu computador, o login do gcloud; no Cloud Run, a conta de serviço da API).

    O gemini-embedding-2 quer saber se o texto é um documento ou uma pergunta.
    Isso vai escrito no começo do texto (o "prefixo"), como pede a documentação do Google.

    No Google Cloud, esse modelo recebe um texto por chamada. Então abrimos várias chamadas ao mesmo tempo.
    A cota padrão é de 60 mil chamadas por minuto, bem mais do que este projeto precisa.
    """

    AO_MESMO_TEMPO = 8  # quantas chamadas ficam abertas juntas

    def __init__(self, modelo: str, dimensao: int, projeto: str, regiao: str):
        from google import genai
        from google.genai import types

        self._types = types
        self.modelo = modelo
        self.dimensao = dimensao
        self.nome = f"gemini/{modelo}/{dimensao}"
        self._usa_prefixo = "embedding-2" in modelo
        # Se o Google pedir para esperar (erro 429) ou falhar por um instante, tenta de novo sozinho.
        tentativas = types.HttpRetryOptions(
            attempts=8, initial_delay=2, max_delay=60, http_status_codes=[429, 500, 503]
        )
        self._cliente = genai.Client(
            enterprise=True,  # o Gemini do Google Cloud, e não o do AI Studio (que pede chave)
            project=projeto,
            location=regiao,
            http_options=types.HttpOptions(retry_options=tentativas),
        )

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if self._usa_prefixo:
            return self._gerar([f"title: none | text: {texto}" for texto in texts])
        return self._gerar(texts, tarefa="RETRIEVAL_DOCUMENT")

    def embed_query(self, text: str) -> list[float]:
        if self._usa_prefixo:
            return self._gerar([f"task: search result | query: {text}"])[0]
        return self._gerar([text], tarefa="RETRIEVAL_QUERY")[0]

    def _gerar(self, textos: list[str], tarefa: str | None = None) -> list[list[float]]:
        config = self._types.EmbedContentConfig(output_dimensionality=self.dimensao, task_type=tarefa)

        def um_texto(texto: str) -> list[float]:
            resposta = self._cliente.models.embed_content(model=self.modelo, contents=texto, config=config)
            return normalizar(resposta.embeddings[0].values)

        if len(textos) == 1:
            return [um_texto(textos[0])]
        # O map devolve os vetores na mesma ordem dos textos, mesmo com as chamadas terminando fora de ordem.
        with ThreadPoolExecutor(max_workers=self.AO_MESMO_TEMPO) as chamadas:
            return list(chamadas.map(um_texto, textos))


class EmbeddingLocal(Embeddings):
    """
    Roda no seu computador, sem o Google. Bom para testar o código sem gastar nada.
    A qualidade é menor que a do Gemini e o vetor tem outro tamanho (384).
    """

    MODELO = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    DIMENSAO = 384

    def __init__(self, pasta_modelos: Path):
        from fastembed import TextEmbedding

        self._modelo = TextEmbedding(self.MODELO, cache_dir=str(pasta_modelos))
        self.nome = f"local/{self.MODELO}"
        self.dimensao = self.DIMENSAO

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [normalizar(vetor) for vetor in self._modelo.embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


class EmbeddingsComCache(Embeddings):
    """Guarda cada vetor em disco. Indexar de novo os mesmos trechos não chama o Gemini outra vez."""

    def __init__(self, base, cache: CacheEmDisco):
        self.base = base
        self.cache = cache
        self.nome = base.nome
        self.dimensao = base.dimensao

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._com_cache(texts, "documento", self.base.embed_documents)

    def embed_query(self, text: str) -> list[float]:
        return self._com_cache([text], "pergunta", lambda textos: [self.base.embed_query(textos[0])])[0]

    def _com_cache(self, textos: list[str], tipo: str, gerar) -> list[list[float]]:
        chaves = [CacheEmDisco.chave(self.nome, tipo, texto) for texto in textos]
        achados = self.cache.pegar(chaves)

        # Só manda para o modelo o que ainda não está no cache (e cada texto uma vez só).
        faltando = {chave: texto for chave, texto in zip(chaves, textos) if chave not in achados}
        if faltando:
            novos = gerar(list(faltando.values()))
            guardar = {
                chave: np.asarray(vetor, dtype=np.float32).tobytes()
                for chave, vetor in zip(faltando, novos)
            }
            self.cache.guardar(guardar)
            achados.update(guardar)

        return [np.frombuffer(achados[chave], dtype=np.float32).tolist() for chave in chaves]
