from app.busca import BuscaPorPalavras, Tradutor
from app.busca.tradutor import Consulta
from app.indice import BancoQdrant
from app.resposta import NAO_ENCONTREI, SEM_PROVA, Assistente
from app.resposta.assistente import RespostaDaIA, conferir, interpretar_fluxo, numeros, texto_visivel
from testes.conftest import ChatFalso, EmbeddingFalso, trecho


def montar(chat, trechos):
    banco = BancoQdrant(EmbeddingFalso(), "assistente")
    banco.guardar(trechos)
    return Assistente(Tradutor(chat), BuscaPorPalavras(banco), chat, k=3)


def test_numeros_ignoram_pontos_e_virgulas():
    assert numeros("A tela custa ₹14,200 (ou 14.200) e chega em 3 dias") == {"14200", "3"}


def test_conferir_recusa_numero_inventado():
    trechos = [trecho("a", "Battery: covered for 18 months.")]
    inventada = RespostaDaIA(encontrou=True, resposta="A bateria é coberta por 24 meses.", trechos_usados=[1])
    certa = RespostaDaIA(encontrou=True, resposta="A bateria é coberta por 18 meses.", trechos_usados=[1])

    assert conferir(inventada, trechos, "Por quantos meses a bateria é coberta?") == []
    assert conferir(certa, trechos, "Por quantos meses a bateria é coberta?") == trechos


def test_conferir_acha_o_trecho_certo_quando_o_modelo_erra_o_numero_dele():
    trechos = [trecho("a", "Phones: 24 months."), trecho("b", "Battery: covered for 18 months.")]
    resposta = RespostaDaIA(encontrou=True, resposta="18 meses.", trechos_usados=[1])
    assert conferir(resposta, trechos, "pergunta") == [trechos[1]]


def test_responde_com_a_fonte(trechos):
    chat = ChatFalso(
        Consulta(consulta="How many days does the Deluxe 46mm watch battery last?"),
        RespostaDaIA(encontrou=True, resposta="A bateria do Deluxe de 46 mm dura 8 dias.", trechos_usados=[1]),
    )
    resposta = montar(chat, trechos).responder("Quantos dias dura a bateria do relógio Deluxe?", "dora")

    assert resposta.respondeu
    assert resposta.texto == "A bateria do Deluxe de 46 mm dura 8 dias."
    assert [f.arquivo for f in resposta.fontes] == ["velvera_watch.pdf"]
    pedido_da_resposta = chat.recebidas[1][1][1]
    assert "Excerpt 1:\nVelvera Watch Deluxe 46mm battery life: 8 days." in pedido_da_resposta


def test_sem_trechos_nem_pergunta_ao_modelo(trechos):
    chat = ChatFalso(Consulta(consulta="Which serial numbers are in the VW7 campaign?"))
    resposta = montar(chat, trechos).responder("Quais séries entram na campanha VW7?", "caio")  # caio não vê a gerência

    assert not resposta.respondeu
    assert resposta.texto == NAO_ENCONTREI
    assert len(chat.recebidas) == 1  # só a tradução


def test_modelo_diz_que_nao_achou(trechos):
    chat = ChatFalso(
        Consulta(consulta="Does the Velvera Watch measure blood glucose?"),
        RespostaDaIA(encontrou=False, resposta="", trechos_usados=[]),
    )
    resposta = montar(chat, trechos).responder("O relógio mede glicose?", "dora")
    assert (resposta.respondeu, resposta.texto) == (False, NAO_ENCONTREI)


def test_resposta_com_numero_que_nao_esta_nos_trechos_vira_sem_prova(trechos):
    chat = ChatFalso(
        Consulta(consulta="How many days does the watch battery last?"),
        RespostaDaIA(encontrou=True, resposta="Dura 12 dias.", trechos_usados=[1]),
    )
    resposta = montar(chat, trechos).responder("Quantos dias dura a bateria do relógio?", "dora")
    assert (resposta.respondeu, resposta.texto) == (False, SEM_PROVA)


def test_texto_visivel_esconde_a_linha_dos_trechos():
    resposta = "A bateria dura 8 dias."
    assert texto_visivel("A bat") == ""  # ainda pode ser o começo de "\nTRECHOS:"
    parcial = texto_visivel(resposta)
    assert resposta.startswith(parcial) and parcial
    assert texto_visivel(resposta + "\nTRECHOS: 1") == resposta
    assert texto_visivel(resposta, fechado=True) == resposta
    assert texto_visivel("NAO_ENCONTREI") == ""


def test_interpretar_fluxo_separa_a_resposta_dos_trechos():
    lido = interpretar_fluxo("A bateria dura 8 dias.\nTRECHOS: 1, 3")
    assert (lido.encontrou, lido.resposta, lido.trechos_usados) == (True, "A bateria dura 8 dias.", [1, 3])
    assert interpretar_fluxo("NAO_ENCONTREI").encontrou is False


def test_fluxo_entrega_a_resposta_aos_poucos(trechos):
    chat = ChatFalso(
        Consulta(consulta="How many days does the Deluxe 46mm watch battery last?"),
        RespostaDaIA(encontrou=True, resposta="A bateria do Deluxe de 46 mm dura 8 dias.", trechos_usados=[1]),
    )
    eventos = list(montar(chat, trechos).responder_em_fluxo("Quantos dias dura a bateria do relógio Deluxe?", "dora"))

    textos = [evento.texto for evento in eventos if evento.tipo == "texto"]
    assert len(textos) > 1
    assert textos[-1] == "A bateria do Deluxe de 46 mm dura 8 dias."
    assert all(textos[-1].startswith(pedaco) for pedaco in textos)
    assert eventos[-1].tipo == "fim"
    assert eventos[-1].resposta.respondeu
    assert eventos[-1].resposta.consulta == "Quantos dias dura a bateria do relógio Deluxe?"
    assert [fonte.arquivo for fonte in eventos[-1].resposta.fontes] == ["velvera_watch.pdf"]
    assert len(chat.recebidas) == 1  # só a resposta; a pergunta solta não passa pelo tradutor


def test_fluxo_com_pergunta_anterior_traduz(trechos):
    chat = ChatFalso(
        Consulta(consulta="How many days does the Deluxe 46mm watch battery last?"),
        RespostaDaIA(encontrou=True, resposta="A bateria do Deluxe dura 8 dias.", trechos_usados=[1]),
    )
    eventos = list(
        montar(chat, trechos).responder_em_fluxo("E a do Deluxe?", "dora", anterior="Quantos dias dura a bateria?")
    )

    assert eventos[-1].resposta.consulta == "How many days does the Deluxe 46mm watch battery last?"
    assert eventos[-1].resposta.texto == "A bateria do Deluxe dura 8 dias."


def test_fluxo_sem_prova_troca_o_texto_no_fim(trechos):
    chat = ChatFalso(
        Consulta(consulta="How many days does the watch battery last?"),
        RespostaDaIA(encontrou=True, resposta="Dura 12 dias.", trechos_usados=[1]),
    )
    eventos = list(montar(chat, trechos).responder_em_fluxo("Quantos dias dura a bateria do relógio Deluxe?", "dora"))

    assert any(evento.texto == "Dura 12 dias." for evento in eventos if evento.tipo == "texto")
    assert eventos[-1].resposta.texto == SEM_PROVA
    assert not eventos[-1].resposta.respondeu


def test_fluxo_sem_trechos_nem_escreve(trechos):
    chat = ChatFalso(Consulta(consulta="Which serial numbers are in the VW7 campaign?"))
    eventos = list(montar(chat, trechos).responder_em_fluxo("Quais séries entram na campanha VW7?", "caio"))

    assert [evento.tipo for evento in eventos if evento.tipo == "texto"] == []
    assert eventos[-1].resposta.texto == NAO_ENCONTREI


def test_tradutor_usa_a_pergunta_anterior(trechos):
    chat = ChatFalso(Consulta(consulta="What is the standard warranty of a tablet?"))
    consulta = Tradutor(chat).traduzir("E a do tablet?", anterior="Qual a garantia de um smartphone?")

    assert consulta == "What is the standard warranty of a tablet?"
    assert "Previous question: Qual a garantia de um smartphone?" in chat.recebidas[0][1][1]
