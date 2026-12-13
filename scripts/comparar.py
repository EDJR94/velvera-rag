"""
O PLACAR: cada jeito de cortar com cada jeito de buscar, nas perguntas do gabarito.

    uv run python -m scripts.comparar
    uv run python -m scripts.comparar --cortes recursivo semantico --buscas hibrida hibrida_rerank

Roda tudo no seu computador, com um Qdrant na memória, sem gastar nada além dos embeddings
(e esses ficam guardados no cache: a segunda rodada não pede nada ao Gemini).
O resultado vai para resultados/comparacao.md e resultados/comparacao.csv.
"""

import argparse
import csv
import time

from app.armazem import criar_armazem
from app.busca import BUSCAS, Reranqueador, criar_buscador
from app.config import RAIZ, Configuracao
from app.corte import CORTES, criar_cortador
from app.documentos import Fichas
from app.indice import BancoQdrant, Indexador
from app.modelos import criar_embeddings
from avaliacao.gabarito import carregar_perguntas
from avaliacao.placar_busca import NotaDaBusca, PlacarDaBusca

PASTA_RESULTADOS = RAIZ / "resultados"


def tabela(notas: list[NotaDaBusca], k: int) -> str:
    linhas = [
        f"| corte | busca | acerto@{k} | MRR | evidência@{k} | vazamentos | caracteres |",
        "|---|---|---|---|---|---|---|",
    ]
    for n in notas:
        linhas.append(
            f"| {n.corte} | {n.busca} | {n.taxa_de_acerto:.0%} | {n.mrr:.2f} | "
            f"{n.taxa_de_evidencia:.0%} | {n.vazamentos} | {n.caracteres:,.0f} |"
        )
    return "\n".join(linhas)


def salvar(notas: list[NotaDaBusca], k: int, embeddings: str) -> None:
    PASTA_RESULTADOS.mkdir(exist_ok=True)
    melhor = max(notas, key=lambda n: (n.taxa_de_evidencia, n.mrr))
    faltas = "\n".join(f"- {n.corte} + {n.busca}: {', '.join(n.sem_evidencia) or 'nenhuma'}" for n in notas)
    texto = f"""# Placar dos cortes e das buscas

Embeddings: {embeddings}. Perguntas com resposta: {notas[0].perguntas}. Trechos por pergunta: {k}.

{tabela(notas, k)}

Melhor evidência: **{melhor.corte} + {melhor.busca}** ({melhor.taxa_de_evidencia:.0%}).

- **acerto@{k}**: algum trecho veio de um documento certo.
- **MRR**: a posição do primeiro trecho certo (1 = sempre em primeiro).
- **evidência@{k}**: algum trecho tem a resposta inteira. É a que mais importa.
- **vazamentos**: trechos que a pessoa não podia ver. Tem que ser 0.
- **caracteres**: quanto texto vai para o modelo ler, em média.

## Perguntas em que a resposta não veio inteira

{faltas}
"""
    (PASTA_RESULTADOS / "comparacao.md").write_text(texto, encoding="utf-8")
    with open(PASTA_RESULTADOS / "comparacao.csv", "w", newline="", encoding="utf-8") as arquivo:
        escritor = csv.writer(arquivo)
        escritor.writerow(["corte", "busca", "acerto", "mrr", "evidencia", "vazamentos", "caracteres", "sem_evidencia"])
        for n in notas:
            escritor.writerow(
                [n.corte, n.busca, f"{n.taxa_de_acerto:.3f}", f"{n.mrr:.3f}", f"{n.taxa_de_evidencia:.3f}",
                 n.vazamentos, f"{n.caracteres:.0f}", " ".join(n.sem_evidencia)]
            )


def main() -> None:
    parser = argparse.ArgumentParser(description="Compara os jeitos de cortar e de buscar.")
    parser.add_argument("--cortes", nargs="+", default=CORTES, choices=CORTES)
    parser.add_argument("--buscas", nargs="+", default=BUSCAS, choices=BUSCAS)
    args = parser.parse_args()

    config = Configuracao()
    embeddings = criar_embeddings(config)
    indexador = Indexador(criar_armazem(config), Fichas())
    documentos = indexador.ler_documentos()
    placar = PlacarDaBusca(carregar_perguntas(), k=config.k)
    precisa_reranqueador = any(busca.endswith("_rerank") for busca in args.buscas)
    reranqueador = Reranqueador(config.pasta_modelos) if precisa_reranqueador else None
    print(f"{len(documentos)} documentos lidos. Embeddings: {config.embedding}.\n")

    notas = []
    for corte in args.cortes:
        inicio = time.time()
        trechos = indexador.cortar(documentos, criar_cortador(corte, embeddings))
        banco = BancoQdrant(embeddings, f"comparar-{corte}")  # na memória: some quando o script termina
        banco.guardar(trechos)
        print(f"{corte}: {len(trechos)} trechos guardados em {time.time() - inicio:.0f}s")
        for busca in args.buscas:
            nota = placar.medir(criar_buscador(busca, banco, reranqueador), corte)
            notas.append(nota)
            print(
                f"  {busca:16s} acerto {nota.taxa_de_acerto:4.0%}   MRR {nota.mrr:.2f}   "
                f"evidência {nota.taxa_de_evidencia:4.0%}   vazamentos {nota.vazamentos}"
            )

    salvar(notas, config.k, config.embedding)
    print(f"\n{tabela(notas, config.k)}\n\nSalvo em resultados/comparacao.md e resultados/comparacao.csv")


if __name__ == "__main__":
    main()
