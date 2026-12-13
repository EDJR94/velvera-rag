"""
FICHAS: quem pode ver cada documento e até quando ele vale.

As fichas ficam em dados/fichas.json. Num sistema de verdade, viriam do sistema
de documentos da empresa. Documento sem ficha não entra no índice: na dúvida, ninguém vê.
"""

import json
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from app.config import PASTA_DADOS


class Ficha(BaseModel):
    nivel: Literal["publico", "nivel1", "nivel2", "gerencia"]
    vale_de: date = date(2000, 1, 1)
    vale_ate: date = date(2099, 12, 31)


class Fichas:
    def __init__(self, caminho: Path = PASTA_DADOS / "fichas.json"):
        dados = json.loads(caminho.read_text(encoding="utf-8"))
        self._fichas = {nome: Ficha(**ficha) for nome, ficha in dados.items()}

    def do_arquivo(self, nome: str) -> Ficha | None:
        """A ficha de um arquivo pelo nome (por exemplo "velvera_watch.pdf"), ou None se não tiver."""
        return self._fichas.get(nome)

    def __len__(self) -> int:
        return len(self._fichas)
