"""Os jeitos de buscar. O placar (scripts/comparar.py) mostra qual acerta mais."""

from app.busca.base import Buscador
from app.busca.hibrida import BuscaHibrida
from app.busca.palavras import BuscaPorPalavras
from app.busca.reranking import BuscaComReranking, Reranqueador
from app.busca.tradutor import Tradutor
from app.busca.vetorial import BuscaVetorial
from app.indice.banco import BancoDeVetores

BUSCAS = ["vetorial", "palavras", "hibrida", "vetorial_rerank", "hibrida_rerank"]


def criar_buscador(
    nome: str,
    banco: BancoDeVetores,
    reranqueador: Reranqueador | None = None,
) -> Buscador:
    if nome not in BUSCAS:
        raise ValueError(f"Busca desconhecida: {nome}. Use uma destas: {', '.join(BUSCAS)}")

    vetorial = BuscaVetorial(banco)
    if nome.startswith("vetorial"):
        base: Buscador = vetorial
    elif nome == "palavras":
        base = BuscaPorPalavras(banco)
    else:
        base = BuscaHibrida(banco)

    if nome.endswith("_rerank"):
        # No Google o reranking da híbrida é o do próprio banco (o VertexRanker). O modelo local fica para o Qdrant.
        if nome == "hibrida_rerank" and banco.__class__.__name__ == "BancoGoogle":
            return BuscaHibrida(banco, reordenar=True)
        if reranqueador is None:
            raise ValueError(f"A busca {nome} precisa de um reranqueador.")
        return BuscaComReranking(base, reranqueador)
    return base


__all__ = [
    "BUSCAS",
    "BuscaComReranking",
    "BuscaHibrida",
    "BuscaPorPalavras",
    "BuscaVetorial",
    "Buscador",
    "Reranqueador",
    "Tradutor",
    "criar_buscador",
]
