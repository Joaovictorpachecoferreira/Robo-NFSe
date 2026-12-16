"""Ponte entre a página do GitHub Pages e o robô, rodando no navegador (Pyodide).

O pacote robo_nfse é o mesmo do repositório. Só o envio muda: em vez de chamar
uma API por HTTP, as notas vão para um sistema contábil de teste em memória,
que segue as regras da API falsa (mock_api.py): lança nota nova, recusa nota
repetida e não guarda nada fora desta aba.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import uuid
from decimal import Decimal
from pathlib import Path

APP = Path(os.environ.get("ROBO_NFSE_APP", "/home/pyodide/app"))
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

from robo_nfse.cliente_api import RespostaEnvio  # noqa: E402
from robo_nfse.gerador import gerar_lote  # noqa: E402
from robo_nfse.pipeline import processar_pasta  # noqa: E402
from robo_nfse.registro import RegistroEnvios  # noqa: E402
from robo_nfse.relatorio import resumo, salvar_csv  # noqa: E402

EXEMPLOS = APP / "exemplos" / "notas"
ENTRADA = Path(tempfile.mkdtemp(prefix="notas-"))
CSV = ENTRADA.parent / "relatorio-nfse.csv"


class SistemaContabilDemo:
    """Faz o papel da API do sistema contábil, sem rede."""

    def __init__(self) -> None:
        self.notas: dict[str, dict] = {}

    def enviar_nota(self, nota) -> RespostaEnvio:
        payload = nota.para_payload()
        existente = self.notas.get(payload["chave"])
        if existente:
            return RespostaEnvio(existente["id"], duplicada=True)
        self.notas[payload["chave"]] = {"id": uuid.uuid4().hex[:12], **payload}
        return RespostaEnvio(self.notas[payload["chave"]]["id"])


sistema = SistemaContabilDemo()
registro = RegistroEnvios(":memory:")


def _limpar_entrada() -> None:
    for arquivo in ENTRADA.iterdir():
        arquivo.unlink()


def usar_exemplos() -> str:
    """Coloca na pasta de entrada as 10 notas de exemplo do repositório."""
    _limpar_entrada()
    for xml in sorted(EXEMPLOS.glob("*.xml")):
        shutil.copy(xml, ENTRADA / xml.name)
    return listar_entrada()


def gerar_novo_lote(semente: int, quantidade: int = 10) -> str:
    """Gera notas fictícias novas (algumas com erro de propósito)."""
    _limpar_entrada()
    gerar_lote(ENTRADA, quantidade=quantidade, semente=semente, com_erros=True)
    return listar_entrada()


def adicionar_arquivo(nome: str, conteudo: bytes) -> str:
    """Recebe um XML enviado pela página."""
    nome_seguro = Path(nome).name or "nota.xml"
    if not nome_seguro.lower().endswith(".xml"):
        nome_seguro += ".xml"
    # Da página chega um Uint8Array do JavaScript; nos testes, bytes.
    dados = conteudo.to_bytes() if hasattr(conteudo, "to_bytes") else bytes(conteudo)
    (ENTRADA / nome_seguro).write_bytes(dados)
    return listar_entrada()


def limpar_entrada() -> str:
    _limpar_entrada()
    return listar_entrada()


def listar_entrada() -> str:
    return json.dumps(sorted(p.name for p in ENTRADA.glob("*.xml")))


def ver_xml(nome: str) -> str:
    return (ENTRADA / Path(nome).name).read_text(encoding="utf-8", errors="replace")


def _dinheiro(valor: Decimal | None) -> str | None:
    return None if valor is None else f"{valor:.2f}"


def processar(simular: bool) -> str:
    """Roda o robô na pasta de entrada e devolve o resultado em JSON."""
    resultados = processar_pasta(ENTRADA, None if simular else sistema, registro, simular=simular)
    salvar_csv(resultados, CSV)
    linhas = []
    for r in resultados:
        n = r.nota
        linhas.append(
            {
                "arquivo": r.arquivo,
                "status": r.status.value,
                "ok": r.ok,
                "detalhe": r.detalhe,
                "numero": n.numero if n else None,
                "data_emissao": n.data_emissao.date().isoformat() if n else None,
                "prestador": n.prestador.razao_social if n else None,
                "tomador": n.tomador.razao_social if n else None,
                "valor_servicos": _dinheiro(n.valores.servicos) if n else None,
                "iss": _dinheiro(n.valores.iss) if n else None,
                "liquido": _dinheiro(n.valores.liquido) if n else None,
            }
        )
    return json.dumps(
        {
            "resultados": linhas,
            "resumo": resumo(resultados),
            "csv": CSV.read_text(encoding="utf-8-sig"),
            "lancadas_no_sistema": len(sistema.notas),
        },
        ensure_ascii=False,
    )


def recomecar() -> str:
    """Esquece o que já foi lançado e volta para as notas de exemplo."""
    global registro
    sistema.notas.clear()
    registro.fechar()
    registro = RegistroEnvios(":memory:")
    return usar_exemplos()


usar_exemplos()
