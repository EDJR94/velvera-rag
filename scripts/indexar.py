"""
INDEXAR: lê os PDFs, corta em trechos e guarda no banco de vetores.

    uv run python -m scripts.indexar
    uv run python -m scripts.indexar --corte semantico

Segue o .env: de onde vêm os PDFs (ARMAZEM), qual banco (BANCO) e quais embeddings (EMBEDDING).
Apaga o que tinha antes na coleção. Rode de novo sempre que um PDF mudar.
"""

import argparse
import time

from app.armazem import criar_armazem
from app.config import Configuracao
from app.corte import CORTES, criar_cortador
from app.documentos import Fichas
from app.indice import Indexador, criar_banco
from app.modelos import criar_embeddings


def main() -> None:
    parser = argparse.ArgumentParser(description="Lê os PDFs, corta e guarda no banco.")
    parser.add_argument("--corte", choices=CORTES, help="o jeito de cortar (o padrão é o CORTE do .env)")
    args = parser.parse_args()

    config = Configuracao()
    if args.corte:
        config.corte = args.corte
    embeddings = criar_embeddings(config)
    banco = criar_banco(config, embeddings)
    indexador = Indexador(criar_armazem(config), Fichas())

    print(f"PDFs: {config.armazem}. Banco: {config.banco}. Corte: {config.corte}. Embeddings: {config.embedding}.")
    inicio = time.time()
    trechos = indexador.indexar(criar_cortador(config.corte, embeddings), banco)
    documentos = len({trecho.metadata["arquivo"] for trecho in trechos})
    print(f"{documentos} documentos viraram {len(trechos)} trechos em {time.time() - inicio:.0f}s.")
    if indexador.sem_ficha:
        print(f"Ficaram de fora por não ter ficha em dados/fichas.json: {', '.join(indexador.sem_ficha)}")
    if args.corte and args.corte != Configuracao().corte:
        print(f"Para a API usar este corte, coloque CORTE={args.corte} no .env.")


if __name__ == "__main__":
    main()
