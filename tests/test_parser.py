from datetime import datetime
from decimal import Decimal

import pytest

from robo_nfse.gerador import gerar_xml
from robo_nfse.parser import ErroLeitura, ler_arquivo, ler_xml

XML = gerar_xml(
    numero=1234,
    prestador=("11222333000181", "Prestador & Filhos Ltda"),
    tomador=("11444777000161", "Tomador Exemplo Ltda"),
    servico=("17.19", "Serviços de contabilidade"),
    valor=Decimal("2500.00"),
    aliquota=Decimal("0.02"),
    data=datetime(2026, 11, 10, 14, 30),
    iss_retido=True,
)


def test_le_campos_principais():
    n = ler_xml(XML)
    assert n.numero == "1234"
    assert n.prestador.cnpj == "11222333000181"
    assert n.prestador.razao_social == "Prestador & Filhos Ltda"
    assert n.tomador.cnpj == "11444777000161"
    assert n.item_lista_servico == "17.19"
    assert n.data_emissao == datetime(2026, 11, 10, 14, 30)
    assert n.chave == "11222333000181-1234"


def test_valores_e_retencoes():
    v = ler_xml(XML).valores
    assert v.servicos == Decimal("2500.00")
    assert v.aliquota_iss == Decimal("0.02")  # veio como 2.00 no XML
    assert v.iss == Decimal("50.00")
    assert v.iss_retido is True
    # PIS 16,25 + COFINS 75,00 + ISS retido 50,00
    assert v.retencoes == Decimal("141.25")
    assert v.liquido == Decimal("2358.75")


def test_aceita_xml_sem_namespace():
    sem_ns = XML.replace(' xmlns="http://www.abrasf.org.br/nfse.xsd"', "")
    assert ler_xml(sem_ns).numero == "1234"


def test_recusa_doctype():
    malicioso = '<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "a">]><x>&a;</x>'
    with pytest.raises(ErroLeitura, match="DOCTYPE"):
        ler_xml(malicioso)


def test_xml_cortado():
    with pytest.raises(ErroLeitura, match="malformado"):
        ler_xml(XML[:200])


def test_campo_obrigatorio_ausente():
    with pytest.raises(ErroLeitura, match="Numero"):
        ler_xml(XML.replace("<Numero>1234</Numero>", ""))


def test_ler_arquivo_guarda_nome(tmp_path):
    caminho = tmp_path / "nota.xml"
    caminho.write_text(XML, encoding="utf-8")
    assert ler_arquivo(caminho).arquivo == "nota.xml"
