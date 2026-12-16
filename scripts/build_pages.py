"""Monta a demonstração estática do GitHub Pages.

A página (pages/) carrega o Python no navegador com o Pyodide e roda o mesmo
pacote robo_nfse, com as notas de exemplo. Uso:

    python scripts/build_pages.py [pasta]   # padrão: _site
"""

from __future__ import annotations

import shutil
import sys
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PACOTE = RAIZ / "src" / "robo_nfse"
# cli e mock_api dependem de terminal e servidor HTTP, que não existem no navegador.
MODULOS = [
    "__init__",
    "cliente_api",
    "gerador",
    "models",
    "parser",
    "pipeline",
    "registro",
    "relatorio",
    "validacao",
]
ARQUIVOS_PAGINA = ["index.html", "estilo.css", "demo.js", "boot.py"]


def build(destino: str | Path) -> Path:
    destino = Path(destino)
    if destino.exists():
        shutil.rmtree(destino)
    destino.mkdir(parents=True)
    with zipfile.ZipFile(destino / "robo_nfse.zip", "w", zipfile.ZIP_DEFLATED) as zf:
        for modulo in MODULOS:
            zf.write(PACOTE / f"{modulo}.py", f"robo_nfse/{modulo}.py")
        for xml in sorted((RAIZ / "exemplos" / "notas").glob("*.xml")):
            zf.write(xml, f"exemplos/notas/{xml.name}")
    for nome in ARQUIVOS_PAGINA:
        shutil.copy(RAIZ / "pages" / nome, destino / nome)
    (destino / ".nojekyll").write_text("")
    return destino


if __name__ == "__main__":
    saida = build(sys.argv[1] if len(sys.argv) > 1 else RAIZ / "_site")
    print(f"Site estático montado em {saida}")
