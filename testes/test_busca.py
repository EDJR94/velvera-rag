from datetime import date

import pytest

from app.acesso import Acesso
from app.busca import BuscaHibrida, BuscaPorPalavras
from app.indice import BancoQdrant
from testes.conftest import EmbeddingFalso

HOJE = date(2026, 12, 1)


@pytest.fixture
def banco(trechos):
    banco = BancoQdrant(EmbeddingFalso(), "teste")  # sem url: roda na memória
    banco.guardar(trechos)
    return banco


def arquivos(resultado) -> list[str]:
    return [t.metadata["arquivo"] for t in resultado]


def test_acesso():
    caio = Acesso.de("caio", HOJE)
    assert caio.niveis == ("publico", "nivel1", "nivel2")
    assert caio.data == 20261201
    assert caio.permite({"nivel": "publico", "vale_de": 20000101, "vale_ate": 20991231})
    assert not caio.permite({"nivel": "gerencia", "vale_de": 20000101, "vale_ate": 20991231})
    assert not caio.permite({"nivel": "nivel1", "vale_de": 20230101, "vale_ate": 20251231})  # venceu
    with pytest.raises(ValueError):
        Acesso.de("estranho")


def test_banco_so_devolve_o_que_a_pessoa_pode_ver(banco):
    consulta = "watch battery campaign"
    assert "watch_battery_campaign.pdf" not in arquivos(banco.buscar(consulta, 5, Acesso.de("caio", HOJE)))
    assert "watch_battery_campaign.pdf" in arquivos(banco.buscar(consulta, 5, Acesso.de("dora", HOJE)))


def test_banco_respeita_a_validade(banco):
    hoje = arquivos(banco.buscar("battery covered months", 5, Acesso.de("dora", HOJE)))
    em_2024 = arquivos(banco.buscar("battery covered months", 5, Acesso.de("dora", date(2024, 6, 1))))

    assert "warranty_handbook_2026.pdf" in hoje and "warranty_handbook_2023.pdf" not in hoje
    assert "warranty_handbook_2023.pdf" in em_2024 and "warranty_handbook_2026.pdf" not in em_2024


def test_banco_devolve_o_id_do_trecho(banco, trechos):
    resultado = banco.buscar("watch battery", 5, Acesso.de("dora", HOJE))
    assert {t.id for t in resultado} <= {t.id for t in trechos}
    assert all("_id" not in t.metadata for t in resultado)


def test_busca_por_palavras_acha_codigo_exato_e_respeita_o_acesso(banco):
    busca = BuscaPorPalavras(banco)
    assert arquivos(busca.buscar("VW7", Acesso.de("dora", HOJE), 3)) == ["watch_battery_campaign.pdf"]
    assert busca.buscar("VW7", Acesso.de("caio", HOJE), 3) == []


def test_hibrida_junta_as_duas_listas_sem_repetir(banco):
    hibrida = BuscaHibrida(banco)
    resultado = hibrida.buscar("How many days does the Deluxe watch battery last?", Acesso.de("dora", HOJE), 3)

    assert arquivos(resultado)[0] == "velvera_watch.pdf"
    assert len({t.id for t in resultado}) == len(resultado)
