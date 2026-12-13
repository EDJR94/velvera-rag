"""
MONTAGEM: liga as peças conforme o .env.

A API, a tela de linha de comando e a avaliação montam o assistente do mesmo jeito,
então a montagem fica num lugar só.
"""

from app.busca import Reranqueador, Tradutor, criar_buscador
from app.cache import CacheEmDisco
from app.config import PASTA_CACHE, Configuracao
from app.indice import criar_banco
from app.modelos import criar_chat, criar_embeddings
from app.resposta import Assistente


def montar_assistente(config: Configuracao) -> Assistente:
    embeddings = criar_embeddings(config)
    banco = criar_banco(config, embeddings)
    # No Google a hibrida_rerank usa o VertexRanker do próprio banco. O modelo local é o reranking do Qdrant.
    usa_modelo_local = config.busca.endswith("_rerank") and not (
        config.banco == "google" and config.busca == "hibrida_rerank"
    )
    reranqueador = Reranqueador(config.pasta_modelos) if usa_modelo_local else None
    buscador = criar_buscador(config.busca, banco, reranqueador)
    chat = criar_chat(config)
    # A tela responde com o modelo rápido, numa região que começa a escrever antes.
    # Traduzir e avaliar continuam no modelo maior.
    rapido = criar_chat(config, config.modelo_rapido, regiao=config.regiao_do_modelo_rapido)
    tradutor = Tradutor(chat, CacheEmDisco(PASTA_CACHE / "traducoes.sqlite"), config.modelo_chat)
    return Assistente(tradutor, buscador, chat, config.k, modelo_fluxo=rapido)
