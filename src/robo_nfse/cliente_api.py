"""Cliente HTTP da API do sistema contábil.

Só usa a biblioteca padrão. Tenta de novo, com espera crescente, quando a API
fica fora do ar ou devolve erro 5xx. Erros 4xx não são repetidos, porque
mandar a mesma nota de novo daria o mesmo erro.
"""

from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Callable

from .models import NotaFiscal

log = logging.getLogger(__name__)


class ErroApi(Exception):
    def __init__(self, mensagem: str, status: int | None = None, recuperavel: bool = False):
        super().__init__(mensagem)
        self.status = status
        self.recuperavel = recuperavel


@dataclass(frozen=True)
class RespostaEnvio:
    id_externo: str | None
    duplicada: bool = False


class ClienteSistemaContabil:
    CAMINHO_NOTAS = "/api/v1/notas-servico"

    def __init__(
        self,
        base_url: str,
        token: str | None = None,
        timeout: float = 10.0,
        tentativas: int = 3,
        espera_inicial: float = 0.5,
        dormir: Callable[[float], None] = time.sleep,
    ):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout
        self.tentativas = max(1, tentativas)
        self.espera_inicial = espera_inicial
        self._dormir = dormir

    def enviar_nota(self, nota: NotaFiscal) -> RespostaEnvio:
        corpo = json.dumps(nota.para_payload(), ensure_ascii=False).encode("utf-8")
        ultimo_erro: ErroApi | None = None

        for tentativa in range(1, self.tentativas + 1):
            try:
                status, resposta = self._post(self.CAMINHO_NOTAS, corpo)
            except ErroApi as erro:
                if not erro.recuperavel:
                    raise
                ultimo_erro = erro
            else:
                if status == 409:
                    return RespostaEnvio(id_externo=resposta.get("id"), duplicada=True)
                return RespostaEnvio(id_externo=resposta.get("id"))

            if tentativa < self.tentativas:
                espera = self.espera_inicial * (2 ** (tentativa - 1))
                log.warning(
                    "nota %s: tentativa %d falhou (%s); nova tentativa em %.1fs",
                    nota.chave, tentativa, ultimo_erro, espera,
                )
                self._dormir(espera)

        assert ultimo_erro is not None
        raise ultimo_erro

    def _post(self, caminho: str, corpo: bytes) -> tuple[int, dict]:
        cabecalhos = {"Content-Type": "application/json; charset=utf-8"}
        if self.token:
            cabecalhos["Authorization"] = f"Bearer {self.token}"
        requisicao = urllib.request.Request(
            self.base_url + caminho, data=corpo, headers=cabecalhos, method="POST"
        )
        try:
            with urllib.request.urlopen(requisicao, timeout=self.timeout) as resp:
                return resp.status, _json(resp.read())
        except urllib.error.HTTPError as erro:
            dados = _json(erro.read())
            if erro.code == 409:
                return 409, dados
            mensagem = dados.get("erro") or erro.reason
            raise ErroApi(
                f"API respondeu {erro.code}: {mensagem}",
                status=erro.code,
                recuperavel=erro.code >= 500 or erro.code == 429,
            ) from erro
        except (urllib.error.URLError, TimeoutError, ConnectionError) as erro:
            raise ErroApi(f"API indisponível: {erro}", recuperavel=True) from erro


def _json(conteudo: bytes) -> dict:
    if not conteudo:
        return {}
    try:
        dados = json.loads(conteudo)
    except ValueError:
        return {}
    return dados if isinstance(dados, dict) else {}
