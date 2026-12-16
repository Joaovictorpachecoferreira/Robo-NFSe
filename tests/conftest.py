import threading

import pytest

from robo_nfse.gerador import gerar_lote
from robo_nfse.mock_api import EstadoMock, criar_servidor


@pytest.fixture
def api():
    """Sobe a API falsa numa porta livre e devolve (url, estado)."""
    estado = EstadoMock()
    servidor = criar_servidor(porta=0, estado=estado)
    thread = threading.Thread(target=servidor.serve_forever, daemon=True)
    thread.start()
    host, porta = servidor.server_address[:2]
    yield f"http://{host}:{porta}", estado
    servidor.shutdown()
    servidor.server_close()


@pytest.fixture
def pasta_notas(tmp_path):
    pasta = tmp_path / "notas"
    gerar_lote(pasta, quantidade=10, semente=42, com_erros=True)
    return pasta


@pytest.fixture
def pasta_notas_validas(tmp_path):
    pasta = tmp_path / "validas"
    gerar_lote(pasta, quantidade=5, semente=7, com_erros=False)
    return pasta
