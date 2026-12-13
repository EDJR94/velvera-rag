"""
LEITOR DE PDF: transforma um arquivo PDF numa lista de páginas.

Cada página vira um Document do LangChain: o texto (page_content) e uma ficha (metadata)
com o nome do arquivo, o número da página, o nível de acesso e a validade.
"""

import re
import unicodedata
from datetime import date
from io import BytesIO
from pathlib import PurePosixPath

from langchain_core.documents import Document
from pypdf import PdfReader

from app.documentos.fichas import Ficha


def data_em_numero(dia: date) -> int:
    """2026-12-01 vira 20261201. Número é mais fácil de filtrar em qualquer banco."""
    return dia.year * 10000 + dia.month * 100 + dia.day


def titulo_do_arquivo(nome: str) -> str:
    """"velvera_one_pro.pdf" vira "Velvera One Pro"."""
    return PurePosixPath(nome).stem.replace("_", " ").title()


def limpar(texto: str) -> str:
    """Conserta o que o PDF estraga quando vira texto."""
    # Alguns símbolos se perdem e viram \uffff: o "2" de SpO2, a rúpia (₹) e ícones como ✓ e ✗
    texto = texto.replace("SpO\uffff", "SpO2")
    texto = re.sub("\uffff(?=\\d)", "₹", texto)  # antes de um número, era a rúpia
    texto = texto.replace("\uffff", "")  # os ícones não têm conserto: o texto não guarda qual era
    texto = unicodedata.normalize("NFKC", texto)  # "ﬀ" (uma letra só) vira "ff"
    texto = re.sub(r"(?<=[a-z])-\n(?=[a-z])", "", texto)  # junta palavra quebrada: "pur-\nchase"
    texto = re.sub(r"\n\s*\d{1,3}\s*$", "", texto)  # tira o número da página no fim
    texto = re.sub(r"[ \t]+", " ", texto)
    texto = re.sub(r" ?\n ?", "\n", texto)  # sem espaço sobrando no começo ou no fim da linha
    texto = re.sub(r"\n\s*\n+", "\n", texto)  # linha em branco separa páginas, então tiramos as do meio
    return texto.strip()


class LeitorDePDF:
    def ler(self, nome: str, conteudo: bytes, ficha: Ficha) -> list[Document]:
        pdf = PdfReader(BytesIO(conteudo))
        paginas = []
        for numero, pagina in enumerate(pdf.pages, start=1):
            texto = limpar(pagina.extract_text() or "")
            if not texto:
                continue  # página em branco (ou só imagem)
            paginas.append(
                Document(
                    page_content=texto,
                    metadata={
                        "arquivo": nome,
                        "titulo": titulo_do_arquivo(nome),
                        "pagina": numero,
                        "nivel": ficha.nivel,
                        "vale_de": data_em_numero(ficha.vale_de),
                        "vale_ate": data_em_numero(ficha.vale_ate),
                    },
                )
            )
        return paginas
