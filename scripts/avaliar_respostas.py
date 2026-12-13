"""
O PLACAR DAS RESPOSTAS: roda o assistente inteiro, com o Gemini, nas perguntas do gabarito.

    uv run python -m scripts.avaliar_respostas
    uv run python -m scripts.avaliar_respostas --ids q37 q48

São duas chamadas ao Gemini por pergunta (a tradução e a resposta). As traduções ficam no cache.
As 51 perguntas custam uns 8 centavos de dólar. Se o Google pedir para esperar, o script espera
e tenta de novo sozinho.
O resultado vai para resultados/respostas.md.
"""

import argparse

from app.config import RAIZ, Configuracao
from app.montagem import montar_assistente
from avaliacao.gabarito import carregar_perguntas
from avaliacao.placar_respostas import PlacarDasRespostas


def main() -> None:
    parser = argparse.ArgumentParser(description="Avalia as respostas do assistente.")
    parser.add_argument("--ids", nargs="+", help="só estas perguntas (por exemplo q37 q48)")
    args = parser.parse_args()

    config = Configuracao()
    perguntas = carregar_perguntas()
    if args.ids:
        perguntas = [p for p in perguntas if p.id in args.ids]
    print(f"{len(perguntas)} perguntas. Corte: {config.corte}. Busca: {config.busca}. Modelo: {config.modelo_chat}.")

    nota = PlacarDasRespostas(perguntas).medir(montar_assistente(config))
    com, recusa = nota.com_resposta, nota.deve_recusar
    linhas = [
        f"# Placar das respostas ({config.corte} + {config.busca}, {config.modelo_chat})",
        "",
        f"- Perguntas com resposta: **{sum(com)} de {len(com)}** certas (valor certo e fonte certa)",
        f"- Perguntas que deviam ser recusadas: **{sum(recusa)} de {len(recusa)}** recusadas",
        f"- Vazamentos: **{nota.vazamentos}**",
        "",
        "## Erros",
        "",
    ]
    linhas += [f"- **{id_}** {pergunta}\n  > {texto}" for id_, pergunta, texto in nota.erros] or ["Nenhum."]
    texto = "\n".join(linhas) + "\n"

    (RAIZ / "resultados").mkdir(exist_ok=True)
    (RAIZ / "resultados" / "respostas.md").write_text(texto, encoding="utf-8")
    print("\n" + texto + "Salvo em resultados/respostas.md")


if __name__ == "__main__":
    main()
