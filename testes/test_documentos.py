from datetime import date
from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from app.armazem import ArmazemPasta
from app.documentos import Ficha, LeitorDePDF, data_em_numero
from app.documentos.leitor import limpar, titulo_do_arquivo
from app.indice import carregar_trechos, salvar_trechos


def pdf_de_teste(*paginas: str) -> bytes:
    arquivo = BytesIO()
    folha = canvas.Canvas(arquivo, pagesize=A4, invariant=1)
    for texto in paginas:
        for linha, frase in enumerate(texto.split("\n")):
            folha.drawString(72, 760 - 16 * linha, frase)
        folha.showPage()
    folha.save()
    return arquivo.getvalue()


def test_limpar_conserta_o_que_o_pdf_estraga():
    texto = "SpO￿ sensor\nPrice: ￿72,999\nDesktop Mode ￿ ￿\nre-\nplace\n\n\nfim\n 12 "
    assert limpar(texto) == "SpO2 sensor\nPrice: ₹72,999\nDesktop Mode\nreplace\nfim"


def test_titulo_e_data():
    assert titulo_do_arquivo("velvera_one_pro.pdf") == "Velvera One Pro"
    assert data_em_numero(date(2026, 12, 1)) == 20261201


def test_leitor_faz_uma_pagina_por_document_com_a_ficha():
    ficha = Ficha(nivel="nivel2", vale_de=date(2026, 1, 1))
    paginas = LeitorDePDF().ler("spare_parts_prices.pdf", pdf_de_teste("Pagina um", "Pagina dois"), ficha)

    assert [p.page_content for p in paginas] == ["Pagina um", "Pagina dois"]
    assert paginas[1].metadata == {
        "arquivo": "spare_parts_prices.pdf",
        "titulo": "Spare Parts Prices",
        "pagina": 2,
        "nivel": "nivel2",
        "vale_de": 20260101,
        "vale_ate": 20991231,
    }


def test_trechos_vao_e_voltam_do_armazem(tmp_path, trechos):
    armazem = ArmazemPasta(tmp_path)
    salvar_trechos(armazem, "teste", trechos)

    assert armazem.listar("indice/") == ["indice/trechos-teste.jsonl"]
    assert carregar_trechos(armazem, "teste") == trechos
