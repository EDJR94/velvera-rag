from app.busca import Buscador
from avaliacao.gabarito import Pergunta, carregar_perguntas, contem
from avaliacao.placar_busca import PlacarDaBusca
from testes.conftest import trecho


def test_gabarito():
    perguntas = carregar_perguntas()
    assert len(perguntas) == 51  # a q30 fica de fora: a resposta é um ícone que se perde no PDF
    for pergunta in perguntas:
        assert pergunta.consulta
        if pergunta.tem_resposta:
            assert pergunta.contem and pergunta.evidencia


def test_contem_procura_palavra_inteira():
    assert contem("A garantia é de 24 meses.", "24|vinte e quatro")
    assert not contem("Lançado em 2024.", "24")


class BuscadorFixo(Buscador):
    nome = "fixo"

    def __init__(self, resultado):
        self.resultado = resultado

    def buscar(self, consulta, acesso, k):
        return self.resultado[:k]


def test_placar_conta_acerto_posicao_evidencia_e_vazamento():
    perguntas = [
        Pergunta(id="p1", tipo="publica", usuario="caio", pergunta="?", consulta="?",
                 documentos=["velvera_watch"], contem=["8"], evidencia=r"Deluxe 46mm.{0,20}8 days"),
        Pergunta(id="p2", tipo="proibida", usuario="caio", pergunta="?", consulta="?"),
    ]
    resultado = [
        trecho("outro", "Velvera Buds: IPX4.", arquivo="velvera_audio.pdf"),
        trecho("certo", "Velvera Watch Deluxe 46mm\nbattery: 8 days", arquivo="velvera_watch.pdf"),
        trecho("proibido", "Managers can approve up to INR 15,000.", arquivo="goodwill_limits.pdf", nivel="gerencia"),
    ]
    nota = PlacarDaBusca(perguntas, k=3).medir(BuscadorFixo(resultado), corte="teste")

    assert (nota.perguntas, nota.acertos, nota.evidencias) == (1, 1, 1)
    assert nota.mrr == 0.5  # o documento certo veio em segundo
    assert nota.vazamentos == 2  # o trecho da gerência apareceu nas duas perguntas do caio
