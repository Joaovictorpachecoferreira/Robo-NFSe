"""API falsa do sistema contábil, para desenvolvimento e testes.

Imita o comportamento de uma API real:
- 201 ao lançar uma nota nova;
- 409 se a mesma nota (chave) já foi lançada;
- 400 para payload incompleto;
- 401 se um token foi configurado e não veio;
- 503 de forma aleatória (taxa configurável) ou programada, para exercitar
  as novas tentativas do robô.
"""

from __future__ import annotations

import json
import random
import threading
import uuid
from collections import deque
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CAMPOS_OBRIGATORIOS = ("chave", "numero", "data_emissao", "prestador", "tomador", "valores")


class EstadoMock:
    def __init__(self, token: str | None = None, taxa_falha: float = 0.0, semente: int | None = None):
        self.token = token
        self.taxa_falha = taxa_falha
        self.notas: dict[str, dict] = {}
        self.falhas_programadas: deque[int] = deque()
        self.requisicoes = 0
        self._aleatorio = random.Random(semente)
        self._trava = threading.Lock()

    def programar_falhas(self, *status: int) -> None:
        """As próximas requisições devolvem estes códigos, em ordem."""
        self.falhas_programadas.extend(status)

    def proxima_falha(self) -> int | None:
        with self._trava:
            self.requisicoes += 1
            if self.falhas_programadas:
                return self.falhas_programadas.popleft()
            if self.taxa_falha and self._aleatorio.random() < self.taxa_falha:
                return HTTPStatus.SERVICE_UNAVAILABLE
        return None


def criar_servidor(host: str = "127.0.0.1", porta: int = 8765, estado: EstadoMock | None = None) -> ThreadingHTTPServer:
    estado = estado or EstadoMock()

    class Handler(BaseHTTPRequestHandler):
        server_version = "MockSistemaContabil/1.0"

        def log_message(self, formato, *args):  # silencioso nos testes
            pass

        def _responder(self, status: int, corpo: dict) -> None:
            dados = json.dumps(corpo, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(dados)))
            self.end_headers()
            self.wfile.write(dados)

        def do_GET(self):
            if self.path == "/saude":
                self._responder(200, {"status": "ok"})
            elif self.path == "/api/v1/notas-servico":
                self._responder(200, {"total": len(estado.notas), "notas": list(estado.notas.values())})
            else:
                self._responder(404, {"erro": "rota não encontrada"})

        def do_POST(self):
            if self.path != "/api/v1/notas-servico":
                self._responder(404, {"erro": "rota não encontrada"})
                return
            if estado.token and self.headers.get("Authorization") != f"Bearer {estado.token}":
                self._responder(401, {"erro": "token ausente ou inválido"})
                return
            falha = estado.proxima_falha()
            if falha:
                self._responder(falha, {"erro": "instabilidade simulada"})
                return
            try:
                tamanho = int(self.headers.get("Content-Length", "0"))
                payload = json.loads(self.rfile.read(tamanho) or b"{}")
            except ValueError:
                self._responder(400, {"erro": "JSON inválido"})
                return
            faltando = [c for c in CAMPOS_OBRIGATORIOS if c not in payload]
            if faltando:
                self._responder(400, {"erro": f"campos ausentes: {', '.join(faltando)}"})
                return
            chave = payload["chave"]
            existente = estado.notas.get(chave)
            if existente:
                self._responder(409, {"erro": "nota já lançada", "id": existente["id"]})
                return
            registro = {"id": str(uuid.uuid4()), **payload}
            estado.notas[chave] = registro
            self._responder(201, {"id": registro["id"]})

    servidor = ThreadingHTTPServer((host, porta), Handler)
    servidor.estado = estado  # type: ignore[attr-defined]
    return servidor
