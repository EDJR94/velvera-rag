"""
A PARTE DO GOOGLE CLOUD: confere a configuração e cuida da coleção do Agent Retrieval.

    uv run python -m scripts.nuvem conferir         # o login, o Gemini, o bucket e a coleção estão ok?
    uv run python -m scripts.nuvem criar-colecao    # cria a coleção (uma vez, antes de indexar)
    uv run python -m scripts.nuvem listar           # as coleções do projeto
    uv run python -m scripts.nuvem apagar-colecao   # apaga a coleção e tudo que está nela

Tudo usa o PROJETO e a REGIAO do .env. A coleção se chama COLECAO-CORTE (por exemplo velvera-semantico).
"""

import argparse
import os

from app.config import Configuracao
from app.indice import colecao_google
from app.modelos import dimensao_dos_embeddings

# Que tipo de login a biblioteca do Google achou (pelo nome do módulo da credencial)
TIPOS_DE_LOGIN = {
    "google.oauth2.credentials": "a sua conta, pelo login do gcloud",
    "google.auth.compute_engine.credentials": "a conta de serviço do Google Cloud",
    "google.auth.impersonated_credentials": "uma conta de serviço, emprestada pelo seu login",
    "google.oauth2.service_account": "um arquivo de chave de conta de serviço (GOOGLE_APPLICATION_CREDENTIALS)",
}


def resumo(erro: Exception) -> str:
    return str(erro).strip().splitlines()[0][:300] if str(erro).strip() else type(erro).__name__


def conferir(config: Configuracao, colecao: str) -> None:
    """Confere uma peça de cada vez e diz o que falta."""
    import google.auth
    from google.auth.exceptions import DefaultCredentialsError

    print(f"Projeto do .env: {config.projeto}")
    print(f"Pasta do gcloud: {os.environ.get('CLOUDSDK_CONFIG') or 'a padrão (~/.config/gcloud)'}")

    # 1. O login. A biblioteca procura nesta ordem: a variável GOOGLE_APPLICATION_CREDENTIALS,
    #    o arquivo do "gcloud auth application-default login" e a conta de serviço (no Cloud Run).
    try:
        credenciais, _ = google.auth.default()
    except DefaultCredentialsError:
        print("Login: não achei. Rode: gcloud auth application-default login")
        return
    tipo = TIPOS_DE_LOGIN.get(type(credenciais).__module__, type(credenciais).__name__)
    print(f"Login: ok ({tipo})")

    # O login do gcloud diz em qual projeto as chamadas contam (o "quota project").
    projeto_da_cota = getattr(credenciais, "quota_project_id", None)
    if projeto_da_cota and projeto_da_cota != config.projeto:
        print("  O login está ligado a OUTRO projeto. Parei aqui para não chamar o Google com ele.")
        print("  Confira o CLOUDSDK_CONFIG no .env e rode:")
        print(f"  gcloud auth application-default set-quota-project {config.projeto}")
        return
    if type(credenciais).__module__ == "google.oauth2.credentials" and not projeto_da_cota:
        print(f"  Falta ligar o login ao projeto: gcloud auth application-default set-quota-project {config.projeto}")

    # 2. O Gemini: um embedding de uma palavra (custa menos de um milésimo de centavo de dólar)
    from app.modelos.embeddings import EmbeddingGemini

    try:
        gemini = EmbeddingGemini(config.modelo_embedding, config.dimensao, config.projeto, config.regiao_do_gemini)
        gemini.embed_query("teste")
        print(f"Gemini: ok ({config.modelo_embedding}, região {config.regiao_do_gemini})")
    except Exception as erro:
        print(f"Gemini: {resumo(erro)}")

    # 3. O bucket com os PDFs
    if config.bucket:
        from app.armazem import ArmazemBucket

        try:
            pdfs = [c for c in ArmazemBucket(config.bucket, config.projeto).listar("pdfs/") if c.endswith(".pdf")]
            print(f"Bucket {config.bucket}: {len(pdfs)} PDFs em pdfs/")
        except Exception as erro:
            print(f"Bucket {config.bucket}: {resumo(erro)}")
    else:
        print("Bucket: sem BUCKET no .env (só precisa com ARMAZEM=bucket)")

    # 4. A coleção do Agent Retrieval
    if config.banco != "google":
        print("Coleção: não precisa (BANCO=qdrant)")
        return
    try:
        existe = colecao_google.existe(config.projeto, config.regiao, colecao)
        print(f"Coleção {colecao}: {'existe' if existe else 'não existe (rode: uv run python -m scripts.nuvem criar-colecao)'}")
    except Exception as erro:
        print(f"Coleção {colecao}: {resumo(erro)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Cuida da parte do Google Cloud.")
    parser.add_argument("acao", choices=["conferir", "criar-colecao", "listar", "apagar-colecao"])
    args = parser.parse_args()

    config = Configuracao()
    if not config.projeto:
        raise SystemExit("Falta o PROJETO no .env (o id do seu projeto no Google Cloud).")
    colecao = f"{config.colecao}-{config.corte}"

    if args.acao == "conferir":
        conferir(config, colecao)
    elif args.acao == "criar-colecao":
        dimensao = dimensao_dos_embeddings(config)
        colecao_google.criar(config.projeto, config.regiao, colecao, dimensao)
        print(f"Coleção {colecao} pronta (vetores de {dimensao} números).")
    elif args.acao == "listar":
        print("\n".join(colecao_google.listar(config.projeto, config.regiao)) or "Nenhuma coleção.")
    elif args.acao == "apagar-colecao":
        colecao_google.apagar(config.projeto, config.regiao, colecao)
        print(f"Coleção {colecao} apagada.")


if __name__ == "__main__":
    main()
