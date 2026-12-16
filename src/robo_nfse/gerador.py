"""Gera XMLs de NFS-e fictícios para demonstração e testes.

Todas as empresas e números são inventados. Os CNPJs têm dígitos
verificadores válidos, mas são gerados ao acaso a partir de uma semente.
"""

from __future__ import annotations

import random
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape

from .validacao import calcular_digitos_cnpj

NS = "http://www.abrasf.org.br/nfse.xsd"

PRESTADORES = [
    "Byte Forte Consultoria em TI Ltda",
    "Riff Digital Marketing Ltda",
    "Grave Estúdio Criativo ME",
    "Distorção Engenharia de Dados Ltda",
    "Palheta Assessoria Contábil Ltda",
]
TOMADORES = [
    "Comercial Horizonte Exemplo S.A.",
    "Padaria Pão Dourado Ltda",
    "Transportes Rota Fictícia Ltda",
    "Clínica Bem Viver Exemplo Ltda",
    "Indústria Metalúrgica Modelo S.A.",
]
SERVICOS = [
    ("1.07", "Suporte técnico em informática"),
    ("1.03", "Processamento e armazenamento de dados"),
    ("17.06", "Campanha de marketing digital"),
    ("17.19", "Serviços de contabilidade"),
    ("7.02", "Execução de obra de engenharia"),
]


def cnpj_ficticio(rng: random.Random) -> str:
    base = f"{rng.randrange(10**7, 10**8)}0001"
    return base + calcular_digitos_cnpj(base)


def gerar_xml(
    numero: int,
    prestador: tuple[str, str],
    tomador: tuple[str, str],
    servico: tuple[str, str],
    valor: Decimal,
    aliquota: Decimal,
    data: datetime,
    iss_retido: bool = False,
    iss_informado: Decimal | None = None,
) -> str:
    iss = iss_informado if iss_informado is not None else (valor * aliquota).quantize(Decimal("0.01"))
    pis = (valor * Decimal("0.0065")).quantize(Decimal("0.01"))
    cofins = (valor * Decimal("0.03")).quantize(Decimal("0.01"))
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<CompNfse xmlns="{NS}">
  <Nfse versao="2.04">
    <InfNfse Id="nfse{numero}">
      <Numero>{numero}</Numero>
      <CodigoVerificacao>{numero:08X}</CodigoVerificacao>
      <DataEmissao>{data:%Y-%m-%dT%H:%M:%S}</DataEmissao>
      <Servico>
        <Valores>
          <ValorServicos>{valor:.2f}</ValorServicos>
          <ValorDeducoes>0.00</ValorDeducoes>
          <ValorPis>{pis:.2f}</ValorPis>
          <ValorCofins>{cofins:.2f}</ValorCofins>
          <ValorInss>0.00</ValorInss>
          <ValorIr>0.00</ValorIr>
          <ValorCsll>0.00</ValorCsll>
          <IssRetido>{1 if iss_retido else 2}</IssRetido>
          <ValorIss>{iss:.2f}</ValorIss>
          <Aliquota>{aliquota * 100:.2f}</Aliquota>
        </Valores>
        <ItemListaServico>{servico[0]}</ItemListaServico>
        <Discriminacao>{escape(servico[1])}</Discriminacao>
        <CodigoMunicipio>3550308</CodigoMunicipio>
      </Servico>
      <PrestadorServico>
        <IdentificacaoPrestador>
          <CpfCnpj><Cnpj>{prestador[0]}</Cnpj></CpfCnpj>
          <InscricaoMunicipal>{prestador[0][:8]}</InscricaoMunicipal>
        </IdentificacaoPrestador>
        <RazaoSocial>{escape(prestador[1])}</RazaoSocial>
      </PrestadorServico>
      <TomadorServico>
        <IdentificacaoTomador>
          <CpfCnpj><Cnpj>{tomador[0]}</Cnpj></CpfCnpj>
        </IdentificacaoTomador>
        <RazaoSocial>{escape(tomador[1])}</RazaoSocial>
      </TomadorServico>
    </InfNfse>
  </Nfse>
</CompNfse>
"""


def gerar_lote(destino: str | Path, quantidade: int = 10, semente: int = 42, com_erros: bool = True) -> list[Path]:
    """Gera um lote de notas. Com ``com_erros``, algumas saem com problemas
    de propósito (CNPJ errado, ISS divergente, XML quebrado) para mostrar
    como o robô se comporta."""
    rng = random.Random(semente)
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    prestadores = [(cnpj_ficticio(rng), nome) for nome in PRESTADORES]
    tomadores = [(cnpj_ficticio(rng), nome) for nome in TOMADORES]
    inicio = datetime(2026, 11, 3, 9, 0, 0)

    arquivos: list[Path] = []
    for i in range(quantidade):
        numero = 1000 + i
        prestador = rng.choice(prestadores)
        tomador = rng.choice(tomadores)
        servico = rng.choice(SERVICOS)
        valor = Decimal(rng.randrange(300_00, 25_000_00)) / 100
        aliquota = rng.choice([Decimal("0.02"), Decimal("0.03"), Decimal("0.05")])
        data = inicio + timedelta(days=i, hours=rng.randrange(0, 8))
        iss_informado = None

        if com_erros and i == 3:
            prestador = ("12345678000100", prestador[1])  # dígito verificador errado
        if com_erros and i == 6:
            iss_informado = (valor * aliquota).quantize(Decimal("0.01")) + Decimal("10.00")

        xml = gerar_xml(numero, prestador, tomador, servico, valor, aliquota, data,
                        iss_retido=rng.random() < 0.3, iss_informado=iss_informado)
        if com_erros and i == 8:
            xml = xml[: len(xml) // 2]  # arquivo cortado, como um download interrompido

        caminho = destino / f"nfse_{numero}.xml"
        caminho.write_text(xml, encoding="utf-8")
        arquivos.append(caminho)
    return arquivos
