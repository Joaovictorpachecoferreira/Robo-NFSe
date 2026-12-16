"""Leitura de XMLs de NFS-e no padrão ABRASF (versão simplificada).

Prefeituras usam variações do layout ABRASF. O parser ignora namespaces e
procura os campos pelo nome, o que cobre as variações mais comuns.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .models import ZERO, NotaFiscal, Participante, Valores


class ErroLeitura(Exception):
    """O arquivo não é uma NFS-e legível."""


def ler_arquivo(caminho: str | Path) -> NotaFiscal:
    caminho = Path(caminho)
    try:
        conteudo = caminho.read_bytes()
    except OSError as exc:
        raise ErroLeitura(f"não foi possível abrir {caminho.name}: {exc}") from exc
    nota = ler_xml(conteudo)
    return _com_arquivo(nota, caminho.name)


def ler_xml(conteudo: bytes | str) -> NotaFiscal:
    if isinstance(conteudo, str):
        conteudo = conteudo.encode("utf-8")
    # XMLs de nota não usam DTD; recusar evita ataques de expansão de entidades.
    if b"<!DOCTYPE" in conteudo.upper():
        raise ErroLeitura("XML com DOCTYPE não é aceito")
    try:
        raiz = ET.fromstring(conteudo)
    except ET.ParseError as exc:
        raise ErroLeitura(f"XML malformado: {exc}") from exc
    _remover_namespaces(raiz)

    inf = raiz if raiz.tag == "InfNfse" else raiz.find(".//InfNfse")
    if inf is None:
        raise ErroLeitura("elemento InfNfse não encontrado")

    valores = inf.find(".//Servico/Valores")
    if valores is None:
        raise ErroLeitura("elemento Servico/Valores não encontrado")

    return NotaFiscal(
        numero=_obrigatorio(inf, "Numero"),
        codigo_verificacao=_texto(inf, "CodigoVerificacao") or "",
        data_emissao=_data(_obrigatorio(inf, "DataEmissao")),
        prestador=Participante(
            cnpj=_so_digitos(_obrigatorio(inf, "PrestadorServico//Cnpj")),
            razao_social=_obrigatorio(inf, "PrestadorServico/RazaoSocial"),
            inscricao_municipal=_texto(inf, "PrestadorServico//InscricaoMunicipal"),
        ),
        tomador=Participante(
            cnpj=_so_digitos(_obrigatorio(inf, "TomadorServico//Cnpj")),
            razao_social=_obrigatorio(inf, "TomadorServico/RazaoSocial"),
        ),
        item_lista_servico=_obrigatorio(inf, "Servico/ItemListaServico"),
        discriminacao=_texto(inf, "Servico/Discriminacao") or "",
        codigo_municipio=_texto(inf, "Servico/CodigoMunicipio") or "",
        valores=Valores(
            servicos=_decimal(_obrigatorio(valores, "ValorServicos"), "ValorServicos"),
            deducoes=_decimal_opcional(valores, "ValorDeducoes"),
            pis=_decimal_opcional(valores, "ValorPis"),
            cofins=_decimal_opcional(valores, "ValorCofins"),
            inss=_decimal_opcional(valores, "ValorInss"),
            ir=_decimal_opcional(valores, "ValorIr"),
            csll=_decimal_opcional(valores, "ValorCsll"),
            iss=_decimal_opcional(valores, "ValorIss"),
            aliquota_iss=_aliquota(_texto(valores, "Aliquota")),
            # No ABRASF, IssRetido = 1 significa "sim" e 2 significa "não".
            iss_retido=(_texto(valores, "IssRetido") or "2") == "1",
        ),
    )


def _com_arquivo(nota: NotaFiscal, nome: str) -> NotaFiscal:
    from dataclasses import replace

    return replace(nota, arquivo=nome)


def _remover_namespaces(raiz: ET.Element) -> None:
    for elem in raiz.iter():
        if isinstance(elem.tag, str) and "}" in elem.tag:
            elem.tag = elem.tag.split("}", 1)[1]


def _texto(elem: ET.Element, caminho: str) -> str | None:
    valor = elem.findtext(caminho)
    if valor is None:
        return None
    valor = valor.strip()
    return valor or None


def _obrigatorio(elem: ET.Element, caminho: str) -> str:
    valor = _texto(elem, caminho)
    if valor is None:
        raise ErroLeitura(f"campo obrigatório ausente: {caminho}")
    return valor


def _so_digitos(valor: str) -> str:
    return "".join(c for c in valor if c.isdigit())


def _decimal(valor: str, campo: str) -> Decimal:
    try:
        return Decimal(valor.replace(",", ".")).quantize(Decimal("0.01"))
    except InvalidOperation as exc:
        raise ErroLeitura(f"valor inválido em {campo}: {valor!r}") from exc


def _decimal_opcional(elem: ET.Element, campo: str) -> Decimal:
    valor = _texto(elem, campo)
    return ZERO if valor is None else _decimal(valor, campo)


def _aliquota(valor: str | None) -> Decimal:
    """Normaliza a alíquota para fração.

    Algumas prefeituras mandam 5.00 (percentual), outras 0.05 (fração).
    """
    if valor is None:
        return Decimal("0")
    try:
        aliquota = Decimal(valor.replace(",", "."))
    except InvalidOperation as exc:
        raise ErroLeitura(f"alíquota inválida: {valor!r}") from exc
    if aliquota > 1:
        aliquota = aliquota / 100
    return aliquota.normalize()


def _data(valor: str) -> datetime:
    for formato in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(valor[:19], formato)
        except ValueError:
            continue
    raise ErroLeitura(f"data de emissão inválida: {valor!r}")
