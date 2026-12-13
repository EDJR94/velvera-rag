"""
CACHE EM DISCO

Guarda resultados que custam uma chamada de IA (vetores e traduções) num arquivo SQLite.
Rodar o mesmo texto de novo não gasta chamada nem cota.
"""

import hashlib
import sqlite3
import threading
from pathlib import Path


class CacheEmDisco:
    def __init__(self, caminho: Path):
        caminho.parent.mkdir(parents=True, exist_ok=True)
        self._conexao = sqlite3.connect(caminho, check_same_thread=False)
        self._conexao.execute("CREATE TABLE IF NOT EXISTS cache (chave TEXT PRIMARY KEY, valor BLOB)")
        self._trava = threading.Lock()

    @staticmethod
    def chave(*partes: str) -> str:
        """Uma chave curta e única para a combinação das partes (modelo, tipo, texto...)."""
        return hashlib.sha256("\x1f".join(partes).encode("utf-8")).hexdigest()

    def pegar(self, chaves: list[str]) -> dict[str, bytes]:
        achados: dict[str, bytes] = {}
        with self._trava:
            for inicio in range(0, len(chaves), 500):
                lote = chaves[inicio : inicio + 500]
                marcas = ",".join("?" * len(lote))
                linhas = self._conexao.execute(
                    f"SELECT chave, valor FROM cache WHERE chave IN ({marcas})", lote
                )
                achados.update(dict(linhas.fetchall()))
        return achados

    def guardar(self, itens: dict[str, bytes]) -> None:
        with self._trava, self._conexao:
            self._conexao.executemany("INSERT OR REPLACE INTO cache VALUES (?, ?)", itens.items())
