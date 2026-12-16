"""Orquestra o processamento: ler → validar → enviar → registrar."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from .cliente_api import ClienteSistemaContabil, ErroApi
from .models import NotaFiscal
from .parser import ErroLeitura, ler_arquivo
from .registro import RegistroEnvios
from .validacao import validar

log = logging.getLogger(__name__)


class Status(str, Enum):
    ENVIADA = "enviada"
    VALIDADA = "validada"  # modo simulação: passou na validação, não foi enviada
    JA_ENVIADA = "ja_enviada"  # o registro local já tinha a nota
    DUPLICADA_NA_API = "duplicada_na_api"  # a API já tinha a nota (409)
    INVALIDA = "invalida"
    ERRO_LEITURA = "erro_leitura"
    ERRO_ENVIO = "erro_envio"


SUCESSO = {Status.ENVIADA, Status.VALIDADA, Status.JA_ENVIADA, Status.DUPLICADA_NA_API}


@dataclass
class Resultado:
    arquivo: str
    status: Status
    detalhe: str = ""
    nota: NotaFiscal | None = None

    @property
    def ok(self) -> bool:
        return self.status in SUCESSO


def processar_pasta(
    pasta: str | Path,
    cliente: ClienteSistemaContabil | None,
    registro: RegistroEnvios | None = None,
    simular: bool = False,
) -> list[Resultado]:
    """Processa todos os .xml da pasta, em ordem alfabética.

    Com ``simular=True`` (ou sem cliente) só lê e valida, sem enviar nada.
    """
    pasta = Path(pasta)
    if not pasta.is_dir():
        raise FileNotFoundError(f"pasta não encontrada: {pasta}")
    registro = registro or RegistroEnvios()
    arquivos = sorted(p for p in pasta.iterdir() if p.suffix.lower() == ".xml")
    log.info("%d arquivo(s) XML em %s", len(arquivos), pasta)

    return [
        processar_arquivo(arquivo, cliente, registro, simular or cliente is None)
        for arquivo in arquivos
    ]


def processar_arquivo(
    arquivo: Path,
    cliente: ClienteSistemaContabil | None,
    registro: RegistroEnvios,
    simular: bool,
) -> Resultado:
    try:
        nota = ler_arquivo(arquivo)
    except ErroLeitura as erro:
        log.error("%s: %s", arquivo.name, erro)
        return Resultado(arquivo.name, Status.ERRO_LEITURA, str(erro))

    problemas = validar(nota)
    if problemas:
        log.warning("%s: nota %s inválida", arquivo.name, nota.numero)
        return Resultado(arquivo.name, Status.INVALIDA, "; ".join(problemas), nota)

    if registro.ja_enviada(nota):
        return Resultado(arquivo.name, Status.JA_ENVIADA, "já lançada em execução anterior", nota)

    if simular:
        return Resultado(arquivo.name, Status.VALIDADA, "simulação: não enviada", nota)

    assert cliente is not None
    try:
        resposta = cliente.enviar_nota(nota)
    except ErroApi as erro:
        log.error("%s: falha no envio: %s", arquivo.name, erro)
        return Resultado(arquivo.name, Status.ERRO_ENVIO, str(erro), nota)

    registro.marcar_enviada(nota, resposta.id_externo)
    if resposta.duplicada:
        return Resultado(arquivo.name, Status.DUPLICADA_NA_API, "a API já tinha esta nota", nota)
    log.info("%s: nota %s lançada (id %s)", arquivo.name, nota.numero, resposta.id_externo)
    return Resultado(arquivo.name, Status.ENVIADA, f"id {resposta.id_externo}", nota)
