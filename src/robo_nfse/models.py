"""Modelos de domínio da NFS-e (Nota Fiscal de Serviço eletrônica)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

ZERO = Decimal("0.00")


@dataclass(frozen=True)
class Participante:
    """Prestador ou tomador do serviço."""

    cnpj: str
    razao_social: str
    inscricao_municipal: str | None = None


@dataclass(frozen=True)
class Valores:
    """Valores da nota. Todos os campos monetários usam Decimal."""

    servicos: Decimal
    deducoes: Decimal = ZERO
    pis: Decimal = ZERO
    cofins: Decimal = ZERO
    inss: Decimal = ZERO
    ir: Decimal = ZERO
    csll: Decimal = ZERO
    iss: Decimal = ZERO
    aliquota_iss: Decimal = ZERO  # fração: 0.05 = 5%
    iss_retido: bool = False

    @property
    def base_calculo(self) -> Decimal:
        return self.servicos - self.deducoes

    @property
    def iss_calculado(self) -> Decimal:
        return (self.base_calculo * self.aliquota_iss).quantize(Decimal("0.01"))

    @property
    def retencoes(self) -> Decimal:
        total = self.pis + self.cofins + self.inss + self.ir + self.csll
        if self.iss_retido:
            total += self.iss
        return total

    @property
    def liquido(self) -> Decimal:
        return self.servicos - self.retencoes


@dataclass(frozen=True)
class NotaFiscal:
    numero: str
    codigo_verificacao: str
    data_emissao: datetime
    prestador: Participante
    tomador: Participante
    item_lista_servico: str
    discriminacao: str
    codigo_municipio: str
    valores: Valores
    arquivo: str | None = None

    @property
    def chave(self) -> str:
        """Identificador único da nota: CNPJ do prestador + número."""
        return f"{self.prestador.cnpj}-{self.numero}"

    def para_payload(self) -> dict:
        """Converte a nota no JSON aceito pela API do sistema contábil."""
        v = self.valores
        return {
            "chave": self.chave,
            "numero": self.numero,
            "codigo_verificacao": self.codigo_verificacao,
            "data_emissao": self.data_emissao.isoformat(),
            "prestador": {
                "cnpj": self.prestador.cnpj,
                "razao_social": self.prestador.razao_social,
            },
            "tomador": {
                "cnpj": self.tomador.cnpj,
                "razao_social": self.tomador.razao_social,
            },
            "servico": {
                "item_lista": self.item_lista_servico,
                "discriminacao": self.discriminacao,
                "codigo_municipio": self.codigo_municipio,
            },
            "valores": {
                "servicos": str(v.servicos),
                "deducoes": str(v.deducoes),
                "base_calculo": str(v.base_calculo),
                "aliquota_iss": str(v.aliquota_iss),
                "iss": str(v.iss),
                "iss_retido": v.iss_retido,
                "retencoes_federais": {
                    "pis": str(v.pis),
                    "cofins": str(v.cofins),
                    "inss": str(v.inss),
                    "ir": str(v.ir),
                    "csll": str(v.csll),
                },
                "liquido": str(v.liquido),
            },
        }
