"""
VER OS CORTES: como cada jeito de cortar divide os mesmos documentos.

    uv run python -m scripts.ver_cortes
    uv run python -m scripts.ver_cortes --arquivo velvera_watch.pdf --pagina 1

Mostra quantos trechos cada corte gera, o tamanho deles e os trechos de uma página.
"""

import argparse
import statistics

from app.armazem import criar_armazem
from app.config import Configuracao
from app.corte import CORTES, criar_cortador
from app.documentos import Fichas
from app.indice import Indexador
from app.modelos import criar_embeddings


def main() -> None:
    parser = argparse.ArgumentParser(description="Compara como cada corte divide os documentos.")
    parser.add_argument("--arquivo", default="velvera_watch.pdf", help="o PDF de exemplo")
    parser.add_argument("--pagina", type=int, default=1, help="a página de exemplo")
    args = parser.parse_args()

    config = Configuracao()
    embeddings = criar_embeddings(config)  # o corte semântico usa embeddings para achar a troca de assunto
    documentos = Indexador(criar_armazem(config), Fichas()).ler_documentos()
    print(f"{len(documentos)} documentos, {sum(len(d) for d in documentos)} páginas.\n")
    print(f"{'corte':10s} {'trechos':>7s} {'média':>6s} {'menor':>6s} {'maior':>6s}  (em caracteres)")

    exemplos = {}
    for nome in CORTES:
        trechos = Indexador.cortar(documentos, criar_cortador(nome, embeddings))
        tamanhos = [len(t.page_content) for t in trechos]
        print(f"{nome:10s} {len(trechos):7d} {statistics.mean(tamanhos):6.0f} {min(tamanhos):6d} {max(tamanhos):6d}")
        exemplos[nome] = [
            t for t in trechos if t.metadata["arquivo"] == args.arquivo and t.metadata["pagina"] == args.pagina
        ]

    for nome, trechos in exemplos.items():
        print(f"\n{'=' * 30} {nome}: {len(trechos)} trechos de {args.arquivo}, página {args.pagina}")
        for trecho in trechos:
            texto = trecho.page_content.split("\n", 1)[-1]  # sem o título que vai no começo
            print(f"--- trecho {trecho.metadata['trecho']} ({len(texto)} caracteres)")
            print(texto if len(texto) <= 500 else texto[:240] + "\n  [...]\n" + texto[-240:])


if __name__ == "__main__":
    main()
