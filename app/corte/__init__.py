"""Os quatro jeitos de cortar os documentos. O placar (scripts/comparar.py) mostra qual acerta mais."""

from langchain_core.embeddings import Embeddings

from app.corte.base import Cortador
from app.corte.fixo import CorteFixo
from app.corte.pagina import CortePorPagina
from app.corte.recursivo import CorteRecursivo
from app.corte.semantico import CorteSemantico

CORTES = ["fixo", "recursivo", "pagina", "semantico"]


def criar_cortador(nome: str, embeddings: Embeddings | None = None) -> Cortador:
    if nome == "fixo":
        return CorteFixo()
    if nome == "recursivo":
        return CorteRecursivo()
    if nome == "pagina":
        return CortePorPagina()
    if nome == "semantico":
        if embeddings is None:
            raise ValueError("O corte semântico precisa de um modelo de embedding.")
        return CorteSemantico(embeddings)
    raise ValueError(f"Corte desconhecido: {nome}. Use um destes: {', '.join(CORTES)}")


__all__ = ["CORTES", "Cortador", "CorteFixo", "CortePorPagina", "CorteRecursivo", "CorteSemantico", "criar_cortador"]
