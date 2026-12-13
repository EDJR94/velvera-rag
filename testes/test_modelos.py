"""
O Gemini pelo Google Cloud, sem chave. Nenhum teste aqui chama o Google:
o cliente só procura o login na primeira chamada, e os testes trocam essa chamada por uma falsa.
"""

import os
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.config import Configuracao
from app.modelos import criar_chat, criar_embeddings
from app.modelos.embeddings import EmbeddingGemini


@pytest.fixture(autouse=True)
def sem_login_de_verdade(monkeypatch, tmp_path):
    """Uma pasta do gcloud vazia e nenhuma chave no ambiente: se algo tentar usar um login, aparece."""
    monkeypatch.setenv("CLOUDSDK_CONFIG", str(tmp_path / "gcloud-vazio"))
    for variavel in ("GOOGLE_API_KEY", "GEMINI_API_KEY", "GOOGLE_APPLICATION_CREDENTIALS"):
        monkeypatch.delenv(variavel, raising=False)


class ModelosFalsos:
    """Faz o papel de cliente.models: guarda cada chamada e devolve um vetor que depende do texto."""

    def __init__(self):
        self.chamadas = []
        self._trava = threading.Lock()

    def embed_content(self, model, contents, config):
        time.sleep(0.01 * (len(contents) % 3))  # umas chamadas demoram mais, para terminarem fora de ordem
        with self._trava:
            self.chamadas.append(SimpleNamespace(model=model, contents=contents, config=config))
        return SimpleNamespace(embeddings=[SimpleNamespace(values=[float(len(contents)), 1.0])])


@pytest.fixture
def gemini() -> EmbeddingGemini:
    embeddings = EmbeddingGemini("gemini-embedding-2", 768, "projeto-teste", "us")
    embeddings._cliente = SimpleNamespace(models=ModelosFalsos())
    return embeddings


def test_embeddings_do_gemini_mandam_um_texto_por_chamada_e_voltam_na_ordem(gemini):
    textos = [f"trecho {'x' * i}" for i in range(20)]
    vetores = gemini.embed_documents(textos)

    chamadas = gemini._cliente.models.chamadas
    assert len(chamadas) == 20
    assert all(isinstance(c.contents, str) for c in chamadas)  # um texto em cada chamada
    assert all(c.contents.startswith("title: none | text: ") for c in chamadas)
    assert all(c.model == "gemini-embedding-2" and c.config.output_dimensionality == 768 for c in chamadas)
    # cada vetor veio do seu próprio texto, na mesma ordem
    esperados = [len(f"title: none | text: {t}") for t in textos]
    assert [round(v[0] / v[1]) for v in vetores] == esperados


def test_pergunta_vai_com_o_prefixo_de_busca(gemini):
    gemini.embed_query("qual o preço da tela?")
    (chamada,) = gemini._cliente.models.chamadas
    assert chamada.contents == "task: search result | query: qual o preço da tela?"


def test_cliente_do_gemini_usa_o_google_cloud_e_nao_tem_chave():
    embeddings = EmbeddingGemini("gemini-embedding-2", 768, "projeto-teste", "us")
    cliente = embeddings._cliente._api_client
    assert cliente.vertexai is True
    assert cliente.api_key is None
    assert (cliente.project, cliente.location) == ("projeto-teste", "us")


def test_chat_usa_o_google_cloud_sem_chave():
    chat = criar_chat(Configuracao(_env_file=None, projeto="projeto-teste"))
    cliente = chat.client._api_client
    assert cliente.vertexai is True
    assert cliente.api_key is None
    assert (cliente.project, cliente.location) == ("projeto-teste", "us")
    assert chat.thinking_level == "low"
    rapido = criar_chat(Configuracao(_env_file=None, projeto="projeto-teste"), regiao="global")
    assert rapido.client._api_client.location == "global"


def test_sem_projeto_o_erro_diz_o_que_falta(monkeypatch):
    monkeypatch.delenv("PROJETO", raising=False)
    config = Configuracao(_env_file=None)
    with pytest.raises(ValueError, match="PROJETO"):
        criar_chat(config)
    with pytest.raises(ValueError, match="PROJETO"):
        criar_embeddings(config)


def test_cloudsdk_config_do_env_vale_para_as_bibliotecas_do_google(monkeypatch):
    monkeypatch.delenv("CLOUDSDK_CONFIG")  # o monkeypatch devolve o ambiente como estava no fim do teste
    Configuracao(_env_file=None, cloudsdk_config="~/gcloud-curso-teste")
    assert os.environ["CLOUDSDK_CONFIG"] == str(Path.home() / "gcloud-curso-teste")
