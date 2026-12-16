"""A demonstração do GitHub Pages roda o mesmo pacote no navegador (Pyodide).

Aqui o site é montado e a ponte pages/boot.py roda no Python normal, a partir
do pacote extraído do zip, como o navegador faz.
"""

import ast
import json
import runpy
import zipfile

import pytest

from scripts.build_pages import MODULOS, build


@pytest.fixture
def site(tmp_path):
    return build(tmp_path / "_site")


@pytest.fixture
def boot(site, tmp_path, monkeypatch):
    app = tmp_path / "app"
    with zipfile.ZipFile(site / "robo_nfse.zip") as zf:
        zf.extractall(app)
    monkeypatch.setenv("ROBO_NFSE_APP", str(app))
    return runpy.run_path(str(site / "boot.py"))


def test_site_tem_pagina_pacote_e_exemplos(site):
    for nome in ["index.html", "estilo.css", "demo.js", "boot.py", ".nojekyll"]:
        assert (site / nome).exists()
    with zipfile.ZipFile(site / "robo_nfse.zip") as zf:
        nomes = zf.namelist()
    assert "robo_nfse/cli.py" not in nomes and "robo_nfse/mock_api.py" not in nomes
    assert sum(n.startswith("exemplos/notas/") for n in nomes) == 10


def test_modulos_do_navegador_nao_dependem_de_servidor(site):
    with zipfile.ZipFile(site / "robo_nfse.zip") as zf:
        for modulo in MODULOS:
            arvore = ast.parse(zf.read(f"robo_nfse/{modulo}.py"))
            importados = {
                alias.name.split(".")[0]
                for no in ast.walk(arvore)
                if isinstance(no, ast.Import)
                for alias in no.names
            } | {no.module.split(".")[0] for no in ast.walk(arvore) if isinstance(no, ast.ImportFrom) and no.module}
            assert not importados & {"threading", "http", "argparse", "mock_api", "cli"}, modulo


def test_lancar_duas_vezes_nao_repete_nota(boot):
    primeira = json.loads(boot["processar"](False))
    status = [r["status"] for r in primeira["resultados"]]
    assert status.count("enviada") == 7
    assert status.count("invalida") == 2 and status.count("erro_leitura") == 1
    assert "57.018,93" in primeira["resumo"]

    segunda = json.loads(boot["processar"](False))
    assert [r["status"] for r in segunda["resultados"]].count("ja_enviada") == 7
    assert segunda["lancadas_no_sistema"] == 7
    assert segunda["csv"].count("\n") == 11


def test_simulacao_nao_lanca_e_recomecar_zera(boot):
    simulacao = json.loads(boot["processar"](True))
    assert simulacao["lancadas_no_sistema"] == 0
    assert [r["status"] for r in simulacao["resultados"]].count("validada") == 7
    boot["processar"](False)
    boot["recomecar"]()
    assert json.loads(boot["processar"](False))["lancadas_no_sistema"] == 7


def test_xml_enviado_pela_pagina(boot, site, tmp_path):
    boot["limpar_entrada"]()
    nomes = json.loads(boot["adicionar_arquivo"]("../../fora.txt", b"<nao-e-nfse/>"))
    assert nomes == ["fora.txt.xml"]
    resultado = json.loads(boot["processar"](True))["resultados"][0]
    assert resultado["status"] == "erro_leitura"
