"""
ACESSO: quem está perguntando e em que data.

A busca só pode devolver trechos que a pessoa pode ver e que valem naquela data.
Esse filtro vai junto da busca no banco, antes de comparar os vetores, e não depois:
assim um trecho proibido nunca chega perto do modelo de IA.
"""

from dataclasses import dataclass
from datetime import date

from app.config import USUARIOS
from app.documentos import data_em_numero


@dataclass(frozen=True)
class Acesso:
    niveis: tuple[str, ...]
    data: int  # no formato AAAAMMDD, igual às fichas dos trechos

    @classmethod
    def de(cls, usuario: str, data: date | None = None) -> "Acesso":
        if usuario not in USUARIOS:
            raise ValueError(f"Usuário desconhecido: {usuario}")
        return cls(tuple(USUARIOS[usuario]), data_em_numero(data or date.today()))

    def permite(self, ficha: dict) -> bool:
        """A mesma regra do filtro do banco, em Python. A busca por palavras e a avaliação usam esta."""
        return ficha["nivel"] in self.niveis and ficha["vale_de"] <= self.data <= ficha["vale_ate"]
