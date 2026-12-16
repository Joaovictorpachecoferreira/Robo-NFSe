import csv

import pytest

from robo_nfse.cliente_api import ClienteSistemaContabil, ErroApi
from robo_nfse.parser import ler_arquivo
from robo_nfse.pipeline import Status, processar_pasta
from robo_nfse.registro import RegistroEnvios
from robo_nfse.relatorio import resumo, salvar_csv


def cliente(url, **kwargs):
    return ClienteSistemaContabil(url, dormir=lambda _: None, **kwargs)


def contar(resultados):
    contagem = {}
    for r in resultados:
        contagem[r.status] = contagem.get(r.status, 0) + 1
    return contagem


def test_lote_com_erros(api, pasta_notas):
    url, estado = api
    resultados = processar_pasta(pasta_notas, cliente(url))
    assert contar(resultados) == {Status.ENVIADA: 7, Status.INVALIDA: 2, Status.ERRO_LEITURA: 1}
    assert len(estado.notas) == 7


def test_simulacao_nao_envia(api, pasta_notas):
    url, estado = api
    resultados = processar_pasta(pasta_notas, cliente(url), simular=True)
    assert Status.ENVIADA not in contar(resultados)
    assert estado.requisicoes == 0


def test_segunda_execucao_nao_duplica(api, pasta_notas_validas, tmp_path):
    url, estado = api
    registro = RegistroEnvios(tmp_path / "envios.db")
    processar_pasta(pasta_notas_validas, cliente(url), registro)
    segunda = processar_pasta(pasta_notas_validas, cliente(url), registro)
    assert {r.status for r in segunda} == {Status.JA_ENVIADA}
    assert len(estado.notas) == 5


def test_api_ja_tinha_a_nota(api, pasta_notas_validas):
    url, _ = api
    processar_pasta(pasta_notas_validas, cliente(url))  # registro em memória, descartado
    resultados = processar_pasta(pasta_notas_validas, cliente(url))
    assert {r.status for r in resultados} == {Status.DUPLICADA_NA_API}


def test_tenta_de_novo_quando_api_instavel(api, pasta_notas_validas):
    url, estado = api
    estado.programar_falhas(503, 503)
    resultados = processar_pasta(pasta_notas_validas, cliente(url, tentativas=3))
    assert {r.status for r in resultados} == {Status.ENVIADA}
    assert len(estado.notas) == 5


def test_desiste_depois_das_tentativas(api, pasta_notas_validas):
    url, estado = api
    estado.programar_falhas(503, 503, 503)
    resultados = processar_pasta(pasta_notas_validas, cliente(url, tentativas=3))
    assert resultados[0].status == Status.ERRO_ENVIO
    assert [r.status for r in resultados[1:]] == [Status.ENVIADA] * 4


def test_erro_4xx_nao_repete(api, pasta_notas_validas):
    url, estado = api
    estado.token = "segredo"
    nota = ler_arquivo(sorted(pasta_notas_validas.iterdir())[0])
    with pytest.raises(ErroApi) as erro:
        cliente(url, tentativas=3).enviar_nota(nota)
    assert erro.value.status == 401
    assert estado.requisicoes == 0  # o 401 vem antes de contar a requisição


def test_api_fora_do_ar(pasta_notas_validas):
    resultados = processar_pasta(pasta_notas_validas, cliente("http://127.0.0.1:9", tentativas=2, timeout=1))
    assert {r.status for r in resultados} == {Status.ERRO_ENVIO}


def test_relatorio_csv(api, pasta_notas, tmp_path):
    url, _ = api
    resultados = processar_pasta(pasta_notas, cliente(url))
    caminho = salvar_csv(resultados, tmp_path / "saida" / "relatorio.csv")
    with caminho.open(encoding="utf-8-sig") as f:
        linhas = list(csv.DictReader(f, delimiter=";"))
    assert len(linhas) == 10
    assert linhas[0]["valor_servicos"].count(",") == 1
    assert "Arquivos processados: 10" in resumo(resultados)
