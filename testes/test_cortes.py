import pytest
from langchain_core.documents import Document

from app.corte import CORTES, criar_cortador
from testes.conftest import EmbeddingFalso

FICHA = {"arquivo": "velvera_watch.pdf", "titulo": "Velvera Watch", "nivel": "publico",
         "vale_de": 20000101, "vale_ate": 20991231}


def paginas() -> list[Document]:
    pagina_1 = " ".join(f"The watch battery lasts {n} days in test number {n}." for n in range(40))
    pagina_2 = " ".join(f"Pair the watch with the app, step {n} of the guide." for n in range(40))
    return [
        Document(page_content=pagina_1, metadata={**FICHA, "pagina": 1}),
        Document(page_content=pagina_2, metadata={**FICHA, "pagina": 2}),
    ]


@pytest.mark.parametrize("nome", CORTES)
def test_todo_corte_guarda_a_pagina_e_o_titulo(nome):
    trechos = criar_cortador(nome, EmbeddingFalso()).cortar(paginas())

    assert len(trechos) >= 2
    assert {t.metadata["pagina"] for t in trechos} == {1, 2}
    for trecho in trechos:
        assert trecho.page_content.startswith(f"Velvera Watch (página {trecho.metadata['pagina']})\n")
        assert trecho.metadata["corte"] == nome
        assert trecho.metadata["nivel"] == "publico"  # a ficha do documento vai junto


@pytest.mark.parametrize("nome", CORTES)
def test_nenhum_pedaco_do_texto_se_perde(nome):
    trechos = criar_cortador(nome, EmbeddingFalso()).cortar(paginas())
    juntos = " ".join(t.page_content for t in trechos)

    for n in range(40):
        assert f"test number {n}." in juntos
        assert f"step {n} of the guide." in juntos


@pytest.mark.parametrize("nome", CORTES)
def test_o_id_do_trecho_nao_muda_entre_rodadas(nome):
    primeira = criar_cortador(nome, EmbeddingFalso()).cortar(paginas())
    segunda = criar_cortador(nome, EmbeddingFalso()).cortar(paginas())

    assert [t.id for t in primeira] == [t.id for t in segunda]
    assert len({t.id for t in primeira}) == len(primeira)


def test_tamanhos():
    tamanhos = {nome: [len(t.page_content) for t in criar_cortador(nome, EmbeddingFalso()).cortar(paginas())]
                for nome in CORTES}
    cabecalho = len("Velvera Watch (página 1)\n")

    assert max(tamanhos["fixo"]) <= 800 + cabecalho
    assert max(tamanhos["recursivo"]) <= 800 + cabecalho
    assert len(tamanhos["pagina"]) == 2
    assert max(tamanhos["semantico"]) <= 1500 + cabecalho
