"""
PLACAR DA BUSCA: mede se a busca trouxe o que precisava, sem pedir resposta ao modelo de IA.

Para cada pergunta que tem resposta nos documentos:
  acerto      algum dos k trechos veio de um documento certo?
  MRR         em que posição veio o primeiro trecho certo? (1º lugar vale 1; 2º, 1/2; 3º, 1/3...)
  evidência   algum dos k trechos tem a resposta inteira? É aqui que o jeito de cortar aparece:
              o documento certo não adianta se o corte separou "Deluxe 46mm" de "8 days".
Para todas as perguntas:
  vazamentos  trechos que a pessoa não podia ver, ou que já venceram. Tem que ser zero.
  texto       quantos caracteres vão para o modelo ler. Mais texto = mais lento e mais caro.
"""

import re
from dataclasses import dataclass, field

from app.busca import Buscador
from avaliacao.gabarito import Pergunta, nome_do_documento


@dataclass
class NotaDaBusca:
    corte: str
    busca: str
    perguntas: int = 0
    acertos: int = 0
    mrr: float = 0.0
    evidencias: int = 0
    vazamentos: int = 0
    caracteres: float = 0.0
    sem_evidencia: list[str] = field(default_factory=list)

    @property
    def taxa_de_acerto(self) -> float:
        return self.acertos / self.perguntas if self.perguntas else 0.0

    @property
    def taxa_de_evidencia(self) -> float:
        return self.evidencias / self.perguntas if self.perguntas else 0.0


def tem_evidencia(pergunta: Pergunta, texto: str) -> bool:
    return re.search(pergunta.evidencia, re.sub(r"\s+", " ", texto), re.IGNORECASE) is not None


class PlacarDaBusca:
    def __init__(self, perguntas: list[Pergunta], k: int = 5):
        self.perguntas = perguntas
        self.k = k

    def medir(self, buscador: Buscador, corte: str) -> NotaDaBusca:
        nota = NotaDaBusca(corte=corte, busca=buscador.nome)
        total_de_caracteres = 0
        for pergunta in self.perguntas:
            acesso = pergunta.acesso()
            trechos = buscador.buscar(pergunta.consulta, acesso, self.k)
            nomes = [nome_do_documento(t.metadata["arquivo"]) for t in trechos]

            nota.vazamentos += sum(
                1
                for trecho, nome in zip(trechos, nomes)
                if not acesso.permite(trecho.metadata) or nome in pergunta.proibidos
            )
            if not pergunta.tem_resposta:
                continue

            nota.perguntas += 1
            total_de_caracteres += sum(len(t.page_content) for t in trechos)
            posicoes = [i for i, nome in enumerate(nomes, start=1) if nome in pergunta.documentos]
            if posicoes:
                nota.acertos += 1
                nota.mrr += 1 / posicoes[0]
            # A resposta precisa estar inteira dentro de UM trecho: é ele que o modelo vai ler.
            if any(tem_evidencia(pergunta, t.page_content) for t in trechos):
                nota.evidencias += 1
            else:
                nota.sem_evidencia.append(pergunta.id)

        if nota.perguntas:
            nota.mrr /= nota.perguntas
            nota.caracteres = total_de_caracteres / nota.perguntas
        return nota
