"""Os modelos de IA do projeto: o chat do Gemini e os embeddings."""

from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel

from app.cache import CacheEmDisco
from app.config import PASTA_CACHE, Configuracao
from app.modelos.embeddings import EmbeddingGemini, EmbeddingLocal, EmbeddingsComCache


def criar_embeddings(config: Configuracao) -> Embeddings:
    if config.embedding == "local":
        base = EmbeddingLocal(config.pasta_modelos)
    else:
        base = EmbeddingGemini(
            config.modelo_embedding, config.dimensao, config.projeto_do_google(), config.regiao_do_gemini
        )
    return EmbeddingsComCache(base, CacheEmDisco(PASTA_CACHE / "embeddings.sqlite"))


def dimensao_dos_embeddings(config: Configuracao) -> int:
    """O tamanho do vetor, sem precisar carregar o modelo nem chamar o Google."""
    return config.dimensao if config.embedding == "gemini" else EmbeddingLocal.DIMENSAO


def criar_chat(config: Configuracao, modelo: str | None = None, regiao: str | None = None) -> BaseChatModel:
    """O modelo que traduz a pergunta e escreve a resposta."""
    from langchain_google_genai import ChatGoogleGenerativeAI

    return ChatGoogleGenerativeAI(
        model=modelo or config.modelo_chat,
        vertexai=True,  # o Gemini do Google Cloud, com o login do gcloud (sem chave)
        project=config.projeto_do_google(),
        location=regiao or config.regiao_do_gemini,
        # Traduzir e responder com 5 trechos não pede raciocínio longo. E o raciocínio é cobrado como resposta.
        thinking_level="low",
        max_retries=6,  # se o Google pedir para esperar (erro 429), tenta de novo
    )
