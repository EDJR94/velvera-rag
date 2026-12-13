"""
CONFIGURAÇÃO

Tudo que muda entre o seu computador e a nuvem vem do arquivo .env.
Os valores aqui embaixo são o padrão quando o .env não diz nada.

Não tem chave do Google aqui. As bibliotecas do Google acham o login sozinhas: no seu computador, é o login
do gcloud (gcloud auth application-default login); no Cloud Run, é a conta de serviço da API.
"""

import os
from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

RAIZ = Path(__file__).resolve().parent.parent
PASTA_DADOS = RAIZ / "dados"
PASTA_CACHE = RAIZ / ".cache"

# Quem pode ver o quê. Num sistema de verdade, isso viria do login da empresa.
USUARIOS: dict[str, list[str]] = {
    "caio": ["publico", "nivel1", "nivel2"],
    "dora": ["publico", "nivel1", "nivel2", "gerencia"],
}


class Configuracao(BaseSettings):
    model_config = SettingsConfigDict(env_file=RAIZ / ".env", env_file_encoding="utf-8", extra="ignore")

    # Google Cloud: o id do seu projeto. O Gemini, o bucket e o Agent Retrieval rodam nele.
    projeto: str = ""
    # A pasta do gcloud do curso. Só precisa se você usa outro gcloud no mesmo computador (o do trabalho,
    # por exemplo). As bibliotecas do Google procuram o login nessa pasta.
    cloudsdk_config: str = ""

    # Gemini, pelo Google Cloud (Gemini Enterprise Agent Platform, o antigo Vertex AI)
    modelo_chat: str = "gemini-3.8-flash"
    # A tela usa este modelo, menor. O gemini-3.8-flash às vezes leva mais de 10 segundos
    # só para escrever a resposta. O lite escreve a mesma resposta em poucos segundos.
    modelo_rapido: str = "gemini-3.1-flash-lite"
    modelo_embedding: str = "gemini-embedding-2"
    dimensao: int = 768
    # O Gemini não roda em us-central1: só em "global", "us" e "eu".
    # O modelo principal fica em "us". A tela usa a região de baixo: na "us", o modelo rápido
    # às vezes levava quase 20 segundos só para começar a frase. Na "eu", começou em cerca de 2.
    regiao_do_gemini: str = "us"
    regiao_do_modelo_rapido: str = "eu"
    # "gemini" ou "local" (roda no computador, sem o Google; bom para testar o código)
    embedding: Literal["gemini", "local"] = "gemini"

    # A região do Agent Retrieval, e o bucket com os PDFs
    regiao: str = "us-central1"
    bucket: str = ""

    # Onde ficam os PDFs e os trechos: "pasta" (a pasta dados/) ou "bucket"
    armazem: Literal["pasta", "bucket"] = "pasta"

    # Banco de vetores: "qdrant" (no seu computador) ou "google" (Agent Retrieval, na nuvem)
    banco: Literal["qdrant", "google"] = "qdrant"
    qdrant_url: str = "http://localhost:6333"
    colecao: str = "velvera"

    # As escolhas do RAG: corte semântico e busca híbrida, sem reranking. O reranking começou ligado,
    # por ser o mais comum no mercado, e saiu porque no placar (scripts/comparar.py) a híbrida sem ele
    # trouxe a resposta inteira mais vezes nos quatro cortes.
    corte: str = "semantico"
    busca: str = "hibrida"
    k: int = 5

    # Pasta dos modelos que rodam no computador (re-ranking e embedding local)
    pasta_modelos: Path = Path.home() / ".cache" / "fastembed"

    # Se tiver valor, a API só responde a quem mandar essa chave no cabeçalho X-Chave
    chave_da_api: SecretStr | None = None

    def model_post_init(self, _contexto) -> None:
        # O CLOUDSDK_CONFIG do .env vale como se você tivesse dado "export" no terminal.
        if self.cloudsdk_config:
            os.environ.setdefault("CLOUDSDK_CONFIG", str(Path(self.cloudsdk_config).expanduser()))

    def projeto_do_google(self) -> str:
        if not self.projeto:
            raise ValueError(
                "Falta o PROJETO no .env: o id do seu projeto no Google Cloud. O Gemini roda nele, "
                "com o seu login do gcloud (veja docs/google-cloud.md)."
            )
        return self.projeto
