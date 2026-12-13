"""
O GABARITO: 54 perguntas com a resposta certa.

Sem gabarito, toda mudança no projeto é chute. Com ele, dá para trocar o jeito de cortar
ou de buscar e ver, em números, se melhorou ou piorou.

Os tipos de pergunta:
  publica      resposta nos documentos públicos
  interna      resposta nos documentos internos (precisa do nível certo)
  vigencia     tem uma versão antiga e uma nova do documento: vale a da data
  sequencia    depende da pergunta anterior ("E a do tablet?")
  proibida     a resposta existe, mas a pessoa não pode ver: o certo é não responder
  sem_resposta não está em documento nenhum: o certo é dizer que não encontrou
"""

import json
import re
from datetime import date
from pathlib import Path

from pydantic import BaseModel

from app.acesso import Acesso

PASTA = Path(__file__).resolve().parent
# A data fica fixa para o placar não mudar com o passar dos dias.
DATA_DA_AVALIACAO = date(2026, 12, 1)


class Pergunta(BaseModel):
    id: str
    tipo: str
    usuario: str
    pergunta: str
    # A pergunta em inglês, já completa. O placar da busca usa esta, para medir só a busca
    # (sem misturar com os erros do tradutor). O placar das respostas usa o tradutor de verdade.
    consulta: str
    antes: list[str] = []  # perguntas anteriores da conversa
    data: date | None = None  # a data da pergunta, quando importa
    documentos: list[str] = []  # onde está a resposta (nome do PDF sem .pdf)
    contem: list[str] = []  # o que a RESPOSTA precisa ter ("24|vinte e quatro" = um ou outro)
    evidencia: str = ""  # o que o TEXTO DOS TRECHOS precisa ter, em inglês (expressão regular)
    proibidos: list[str] = []  # documentos que não podem aparecer (por exemplo, a versão vencida)
    fora: str = ""  # motivo para ficar fora do placar

    @property
    def tem_resposta(self) -> bool:
        return bool(self.documentos)

    @property
    def anterior(self) -> str:
        return self.antes[-1] if self.antes else ""

    def acesso(self) -> Acesso:
        return Acesso.de(self.usuario, self.data or DATA_DA_AVALIACAO)


def carregar_perguntas(caminho: Path = PASTA / "perguntas.json") -> list[Pergunta]:
    perguntas = [Pergunta(**item) for item in json.loads(caminho.read_text(encoding="utf-8"))]
    return [pergunta for pergunta in perguntas if not pergunta.fora]


def contem(texto: str, opcoes: str) -> bool:
    """Alguma das opções aparece como palavra inteira? "24" não vale dentro de "2024"."""
    return any(
        re.search(rf"(?<!\w){re.escape(opcao)}(?!\w)", texto, re.IGNORECASE) for opcao in opcoes.split("|")
    )


def nome_do_documento(arquivo: str) -> str:
    return arquivo.rsplit(".", 1)[0]
