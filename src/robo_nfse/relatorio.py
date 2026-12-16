"""Relatório do processamento em CSV (abre direto no Excel em português)."""

from __future__ import annotations

import csv
from collections import Counter
from decimal import Decimal
from pathlib import Path

from .pipeline import Resultado, Status

COLUNAS = [
    "arquivo",
    "status",
    "numero",
    "data_emissao",
    "prestador_cnpj",
    "prestador",
    "tomador_cnpj",
    "tomador",
    "valor_servicos",
    "iss",
    "valor_liquido",
    "detalhe",
]


def _br(valor: Decimal) -> str:
    return f"{valor:.2f}".replace(".", ",")


def _moeda(valor: Decimal) -> str:
    texto = f"{valor:,.2f}"  # 57,018.93
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def salvar_csv(resultados: list[Resultado], destino: str | Path) -> Path:
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    # utf-8-sig + ponto e vírgula: o Excel em português abre sem configurar nada.
    with destino.open("w", newline="", encoding="utf-8-sig") as arquivo:
        escritor = csv.writer(arquivo, delimiter=";")
        escritor.writerow(COLUNAS)
        for r in resultados:
            n = r.nota
            escritor.writerow(
                [
                    r.arquivo,
                    r.status.value,
                    n.numero if n else "",
                    n.data_emissao.date().isoformat() if n else "",
                    n.prestador.cnpj if n else "",
                    n.prestador.razao_social if n else "",
                    n.tomador.cnpj if n else "",
                    n.tomador.razao_social if n else "",
                    _br(n.valores.servicos) if n else "",
                    _br(n.valores.iss) if n else "",
                    _br(n.valores.liquido) if n else "",
                    r.detalhe,
                ]
            )
    return destino


def resumo(resultados: list[Resultado]) -> str:
    contagem = Counter(r.status for r in resultados)
    enviadas = [r.nota for r in resultados if r.status == Status.ENVIADA and r.nota]
    total_enviado = sum((n.valores.servicos for n in enviadas), Decimal("0"))
    linhas = [f"Arquivos processados: {len(resultados)}"]
    for status in Status:
        if contagem[status]:
            linhas.append(f"  {status.value:<18} {contagem[status]}")
    linhas.append(f"Valor lançado nesta execução: R$ {_moeda(total_enviado)}")
    return "\n".join(linhas)
