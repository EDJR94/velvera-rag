"""
PERGUNTAR pelo terminal, sem API e sem tela.

    uv run python -m scripts.perguntar "Até quanto um gerente pode aprovar de reparo por cortesia?" --usuario dora
    uv run python -m scripts.perguntar "E a do tablet?" --anterior "Qual a garantia de um smartphone?"
"""

import argparse

from app.config import USUARIOS, Configuracao
from app.montagem import montar_assistente


def main() -> None:
    parser = argparse.ArgumentParser(description="Faz uma pergunta ao assistente.")
    parser.add_argument("pergunta")
    parser.add_argument("--usuario", default="dora", choices=list(USUARIOS))
    parser.add_argument("--anterior", default="", help="a pergunta anterior, se esta depender dela")
    args = parser.parse_args()

    assistente = montar_assistente(Configuracao())
    resposta = assistente.responder(args.pergunta, args.usuario, anterior=args.anterior)

    print(f"\nBusca em inglês: {resposta.consulta}")
    print(f"\n{resposta.texto}\n")
    for fonte in resposta.fontes:
        print(f"  Fonte: {fonte.arquivo}, página {fonte.pagina}")
    if not resposta.respondeu and resposta.trechos:
        print("Trechos que a busca trouxe:")
        for trecho in resposta.trechos:
            print(f"  {trecho.metadata['arquivo']}, página {trecho.metadata['pagina']}")


if __name__ == "__main__":
    main()
