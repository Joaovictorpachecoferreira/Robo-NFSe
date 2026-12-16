from datetime import datetime, timedelta
from dataclasses import replace
from decimal import Decimal

import pytest

from robo_nfse.gerador import gerar_xml
from robo_nfse.parser import ler_xml
from robo_nfse.validacao import calcular_digitos_cnpj, cnpj_valido, validar

PRESTADOR = ("11222333000181", "Prestador Exemplo Ltda")
TOMADOR = ("11444777000161", "Tomador Exemplo Ltda")


def nota(**kwargs):
    padrao = dict(
        numero=1, prestador=PRESTADOR, tomador=TOMADOR, servico=("1.07", "Suporte"),
        valor=Decimal("1000.00"), aliquota=Decimal("0.05"), data=datetime(2026, 11, 3, 10),
    )
    padrao.update(kwargs)
    return ler_xml(gerar_xml(**padrao))


@pytest.mark.parametrize("cnpj", ["11222333000181", "11444777000161"])
def test_cnpj_valido(cnpj):
    assert cnpj_valido(cnpj)


@pytest.mark.parametrize("cnpj", ["11222333000180", "00000000000000", "123", "1122233300018a"])
def test_cnpj_invalido(cnpj):
    assert not cnpj_valido(cnpj)


def test_digitos_cnpj():
    assert calcular_digitos_cnpj("112223330001") == "81"


def test_nota_correta_nao_tem_problemas():
    assert validar(nota()) == []


def test_iss_divergente():
    problemas = validar(nota(iss_informado=Decimal("60.00")))
    assert any("ISS informado" in p for p in problemas)


def test_data_no_futuro():
    futura = datetime.now() + timedelta(days=2)
    assert "data de emissão no futuro" in validar(nota(data=futura))


def test_prestador_igual_ao_tomador():
    assert "prestador e tomador são a mesma empresa" in validar(nota(tomador=PRESTADOR))


def test_item_lista_fora_do_formato():
    problemas = validar(nota(servico=("107", "Suporte")))
    assert any("NN.NN" in p for p in problemas)


def test_aliquota_acima_do_teto():
    problemas = validar(nota(aliquota=Decimal("0.08")))
    assert any("alíquota" in p for p in problemas)


def test_valor_zero():
    n = nota()
    n = replace(n, valores=replace(n.valores, servicos=Decimal("0.00"), iss=Decimal("0.00")))
    assert "valor dos serviços precisa ser maior que zero" in validar(n)
