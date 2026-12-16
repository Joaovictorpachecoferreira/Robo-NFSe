"""Controle local de notas já enviadas (SQLite).

Garante que rodar o robô duas vezes na mesma pasta não lança a mesma nota
duas vezes no sistema contábil.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

from .models import NotaFiscal


class RegistroEnvios:
    def __init__(self, caminho: str | Path = ":memory:"):
        if str(caminho) != ":memory:":
            Path(caminho).parent.mkdir(parents=True, exist_ok=True)
        self._con = sqlite3.connect(str(caminho))
        self._con.execute(
            """
            CREATE TABLE IF NOT EXISTS envios (
                chave TEXT PRIMARY KEY,
                numero TEXT NOT NULL,
                prestador_cnpj TEXT NOT NULL,
                id_externo TEXT,
                enviado_em TEXT NOT NULL
            )
            """
        )
        self._con.commit()

    def ja_enviada(self, nota: NotaFiscal) -> bool:
        linha = self._con.execute(
            "SELECT 1 FROM envios WHERE chave = ?", (nota.chave,)
        ).fetchone()
        return linha is not None

    def marcar_enviada(self, nota: NotaFiscal, id_externo: str | None) -> None:
        self._con.execute(
            "INSERT OR REPLACE INTO envios VALUES (?, ?, ?, ?, ?)",
            (
                nota.chave,
                nota.numero,
                nota.prestador.cnpj,
                id_externo,
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        self._con.commit()

    def total(self) -> int:
        return self._con.execute("SELECT COUNT(*) FROM envios").fetchone()[0]

    def fechar(self) -> None:
        self._con.close()
