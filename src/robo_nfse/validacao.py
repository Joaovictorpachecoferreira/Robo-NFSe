"""Regras de validação aplicadas antes de lançar a nota no sistema contábil."""

from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal

from .models import NotaFiscal

TOLERANCIA = Decimal("0.01")
_ITEM_LISTA = re.compile(r"^\d{1,2}\.\d{2}$")


def calcular_digitos_cnpj(base: str) -> str:
    """Calcula os dois dígitos verificadores para os 12 primeiros dígitos."""
    if len(base) != 12 or not base.isdigit():
        raise ValueError("a base do CNPJ precisa ter 12 dígitos")

    def digito(numeros: str) -> str:
        pesos = list(range(len(numeros) - 7, 1, -1)) + list(range(9, 1, -1))
        soma = sum(int(n) * p for n, p in zip(numeros, pesos))
        resto = soma % 11
        return "0" if resto < 2 else str(11 - resto)

    d1 = digito(base)
    d2 = digito(base + d1)
    return d1 + d2


def cnpj_valido(cnpj: str) -> bool:
    if len(cnpj) != 14 or not cnpj.isdigit() or cnpj == cnpj[0] * 14:
        return False
    return calcular_digitos_cnpj(cnpj[:12]) == cnpj[12:]


def validar(nota: NotaFiscal, agora: datetime | None = None) -> list[str]:
    """Devolve a lista de problemas encontrados. Lista vazia = nota válida."""
    agora = agora or datetime.now()
    problemas: list[str] = []
    v = nota.valores

    if not cnpj_valido(nota.prestador.cnpj):
        problemas.append(f"CNPJ do prestador inválido: {nota.prestador.cnpj}")
    if not cnpj_valido(nota.tomador.cnpj):
        problemas.append(f"CNPJ do tomador inválido: {nota.tomador.cnpj}")
    if nota.prestador.cnpj == nota.tomador.cnpj:
        problemas.append("prestador e tomador são a mesma empresa")

    if nota.data_emissao > agora:
        problemas.append("data de emissão no futuro")

    if not _ITEM_LISTA.match(nota.item_lista_servico):
        problemas.append(f"item da lista de serviços fora do formato NN.NN: {nota.item_lista_servico}")

    if v.servicos <= 0:
        problemas.append("valor dos serviços precisa ser maior que zero")
    if v.deducoes < 0 or v.deducoes > v.servicos:
        problemas.append("deduções fora do intervalo permitido")
    if not Decimal("0") <= v.aliquota_iss <= Decimal("0.05"):
        problemas.append(f"alíquota de ISS fora do intervalo de 0% a 5%: {v.aliquota_iss:%}")
    elif v.aliquota_iss > 0 and abs(v.iss - v.iss_calculado) > TOLERANCIA:
        problemas.append(
            f"ISS informado ({v.iss}) diferente do calculado ({v.iss_calculado})"
        )
    if v.liquido < 0:
        problemas.append("retenções maiores que o valor dos serviços")

    return problemas
