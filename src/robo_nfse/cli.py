"""Linha de comando: robo-nfse processar | gerar-exemplos | mock-api."""

from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

from . import __version__
from .cliente_api import ClienteSistemaContabil
from .gerador import gerar_lote
from .mock_api import EstadoMock, criar_servidor
from .pipeline import processar_pasta
from .registro import RegistroEnvios
from .relatorio import resumo, salvar_csv


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="robo-nfse",
        description="Lê XMLs de NFS-e, valida e lança no sistema contábil via API.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("-v", "--verbose", action="store_true", help="mostra logs detalhados")
    sub = parser.add_subparsers(dest="comando", required=True)

    p = sub.add_parser("processar", help="processa uma pasta de XMLs")
    p.add_argument("--entrada", required=True, type=Path, help="pasta com os XMLs")
    p.add_argument("--api-url", default=os.getenv("ROBO_NFSE_API_URL", "http://127.0.0.1:8765"))
    p.add_argument("--relatorio", type=Path, default=Path("saida/relatorio.csv"))
    p.add_argument("--registro", type=Path, default=Path("saida/envios.db"),
                   help="banco SQLite que guarda as notas já lançadas")
    p.add_argument("--tentativas", type=int, default=3)
    p.add_argument("--simular", action="store_true", help="só valida, não envia nada")

    g = sub.add_parser("gerar-exemplos", help="gera XMLs fictícios")
    g.add_argument("--saida", type=Path, default=Path("exemplos/notas"))
    g.add_argument("--quantidade", type=int, default=10)
    g.add_argument("--semente", type=int, default=42)
    g.add_argument("--sem-erros", action="store_true", help="gera só notas válidas")

    m = sub.add_parser("mock-api", help="sobe a API falsa do sistema contábil")
    m.add_argument("--porta", type=int, default=8765)
    m.add_argument("--taxa-falha", type=float, default=0.0,
                   help="fração de requisições que devolvem 503 (ex.: 0.2)")
    m.add_argument("--token", default=os.getenv("ROBO_NFSE_TOKEN"))

    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%H:%M:%S",
    )

    if args.comando == "processar":
        return _processar(args)
    if args.comando == "gerar-exemplos":
        arquivos = gerar_lote(args.saida, args.quantidade, args.semente, com_erros=not args.sem_erros)
        print(f"{len(arquivos)} XML(s) gerados em {args.saida}")
        return 0
    if args.comando == "mock-api":
        servidor = criar_servidor(porta=args.porta, estado=EstadoMock(token=args.token, taxa_falha=args.taxa_falha))
        print(f"API falsa em http://127.0.0.1:{args.porta} (Ctrl+C para parar)")
        try:
            servidor.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            servidor.server_close()
        return 0
    return 2


def _processar(args: argparse.Namespace) -> int:
    cliente = None
    if not args.simular:
        cliente = ClienteSistemaContabil(
            args.api_url, token=os.getenv("ROBO_NFSE_TOKEN"), tentativas=args.tentativas
        )
    registro = RegistroEnvios(args.registro)
    try:
        resultados = processar_pasta(args.entrada, cliente, registro, simular=args.simular)
    finally:
        registro.fechar()
    caminho = salvar_csv(resultados, args.relatorio)
    print()
    print(resumo(resultados))
    print(f"Relatório: {caminho}")
    return 0 if all(r.ok for r in resultados) else 1


if __name__ == "__main__":
    sys.exit(main())
