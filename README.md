# 🤖 Robô NFS-e

Automação em Python que lê notas fiscais de serviço eletrônicas (NFS-e) em XML, valida cada uma e lança no sistema contábil por API, sem digitação manual.

> Versão de portfólio inspirada num problema real que resolvi num escritório de contabilidade. O código foi escrito do zero e todos os dados (empresas, CNPJs, valores) são fictícios.

**[▶️ Abrir a demonstração online](https://joaovictorpachecoferreira.github.io/Robo-NFSe/)**: o mesmo código Python rodando no navegador, com as notas de exemplo. Dá para validar, lançar, enviar seus próprios XML e baixar o relatório.

[English summary below](#english-summary)

## O problema

Num escritório de contabilidade, o setor fiscal recebe todo mês centenas de NFS-e dos clientes. Cada nota precisava ser aberta, conferida e digitada no sistema contábil. Era um trabalho lento, repetitivo e fácil de errar: um CNPJ trocado ou um ISS calculado errado só aparecia no fechamento.

## O que o robô faz

```mermaid
flowchart LR
    A[Pasta com XMLs] --> B[Leitura<br/>padrão ABRASF]
    B -->|XML quebrado| R[Relatório CSV]
    B --> C[Validação<br/>CNPJ, ISS, valores]
    C -->|nota com problema| R
    C --> D{Já lançada?}
    D -->|sim| R
    D -->|não| E[API do sistema contábil<br/>com novas tentativas]
    E --> F[(Registro SQLite)]
    E --> R
```

1. **Lê** os XMLs no layout ABRASF, com ou sem namespace, aceitando alíquota em percentual (5.00) ou fração (0.05), porque cada prefeitura manda de um jeito.
2. **Valida** antes de lançar: dígitos verificadores do CNPJ, ISS informado contra o calculado, alíquota entre 0% e 5%, data de emissão, formato do item da lista de serviços e retenções (PIS, COFINS, INSS, IR, CSLL e ISS retido).
3. **Lança** no sistema contábil por HTTP. Se a API cair ou responder 5xx, tenta de novo com espera crescente. Erros 4xx não são repetidos.
4. **Não duplica**: guarda num SQLite as notas já lançadas. Rodar o robô duas vezes na mesma pasta é seguro, e um 409 da API também é tratado como "já estava lá".
5. **Gera um relatório** em CSV (abre direto no Excel em português) com o status de cada arquivo e o motivo de cada recusa.

## Como rodar

Precisa de Python 3.10 ou mais novo. O robô não tem dependências externas, só a biblioteca padrão.

```bash
git clone https://github.com/Joaovictorpachecoferreira/Robo-NFSe.git
cd Robo-NFSe
python -m venv .venv && source .venv/bin/activate   # no Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

Em um terminal, suba a API falsa do sistema contábil (com 20% das requisições falhando, para ver as novas tentativas funcionando):

```bash
robo-nfse mock-api --taxa-falha 0.2
```

Em outro terminal, processe as notas de exemplo:

```bash
robo-nfse processar --entrada exemplos/notas
```

Saída esperada:

```
Arquivos processados: 10
  enviada            7
  invalida           2
  erro_leitura       1
Valor lançado nesta execução: R$ 57.018,93
Relatório: saida/relatorio.csv
```

As 3 notas com problema estão lá de propósito: uma com CNPJ inválido, uma com ISS divergente e um XML cortado ao meio.

Outros comandos:

```bash
robo-nfse processar --entrada exemplos/notas --simular   # só valida, não envia nada
robo-nfse gerar-exemplos --quantidade 50 --saida minhas_notas
robo-nfse --help
```

Para apontar para uma API de verdade, use `--api-url` (ou a variável `ROBO_NFSE_API_URL`) e passe o token em `ROBO_NFSE_TOKEN`.

### Demonstração online (GitHub Pages)

O GitHub Pages só hospeda arquivos estáticos, então a página usa o [Pyodide](https://pyodide.org) para rodar o Python no próprio navegador. Ela carrega o mesmo pacote `robo_nfse` e as notas de `exemplos/notas`; só o envio muda, indo para um sistema contábil de teste em memória que recusa nota repetida, como a API falsa. Nenhum XML sai do navegador.

```bash
python scripts/build_pages.py   # monta o site em _site/
```

O workflow `.github/workflows/pages.yml` monta e publica o site a cada push na `main`.

## Testes

```bash
pytest
```

São 35 testes cobrindo leitura do XML, regras de validação, novas tentativas, idempotência, API fora do ar e relatório. Os testes de integração sobem a API falsa numa porta livre, sem depender de nada externo. A demonstração online também é testada: o site é montado e a página roda o pacote extraído do zip, como no navegador.

## Estrutura

```
src/robo_nfse/
├── parser.py       # leitura do XML ABRASF
├── validacao.py    # CNPJ e regras fiscais
├── models.py       # NotaFiscal, Valores (Decimal, nada de float com dinheiro)
├── cliente_api.py  # cliente HTTP com novas tentativas
├── registro.py     # controle de notas já lançadas (SQLite)
├── pipeline.py     # orquestra ler → validar → enviar → registrar
├── relatorio.py    # CSV e resumo
├── mock_api.py     # API falsa do sistema contábil
├── gerador.py      # gera XMLs fictícios
└── cli.py          # linha de comando
pages/              # demonstração online (página + ponte com o Pyodide)
scripts/            # monta o site do GitHub Pages
```

## Decisões que tomei

- **Decimal em vez de float** em todos os valores, porque centavo errado em nota fiscal vira problema no fechamento.
- **Zero dependências** no robô: roda em qualquer máquina do escritório com Python instalado, sem pedir liberação para instalar pacote.
- **XML com DOCTYPE é recusado**, o que fecha a porta para ataques de expansão de entidades em arquivos vindos de fora.
- **Validar antes de enviar**: é mais barato barrar uma nota errada aqui do que estornar um lançamento depois.

## Próximos passos

- Baixar as notas direto do portal da prefeitura, em vez de partir de uma pasta.
- Usar um LLM para sugerir o código de serviço quando a discriminação da nota não bate com o item informado.
- Painel com o volume lançado por cliente e por mês.

---

## English summary

**NFS-e Robot** is a Python automation that reads Brazilian service invoices (NFS-e, ABRASF XML layout), validates them (tax ID check digits, municipal service tax math, withholdings) and posts them to an accounting system API. It retries on 5xx errors with exponential backoff, never posts the same invoice twice (local SQLite log plus HTTP 409 handling) and writes a CSV report with the outcome of every file.

It is a portfolio rewrite of an automation I built at an accounting firm: new code from scratch, fictitious data only, no external dependencies, and 35 tests. Run `pip install -e ".[dev]"`, start the mock API with `robo-nfse mock-api`, then `robo-nfse processar --entrada exemplos/notas`. There is also a [live demo](https://joaovictorpachecoferreira.github.io/Robo-NFSe/) that runs the same package in the browser with Pyodide.

---

Feito por **João Pacheco** · [GitHub](https://github.com/Joaovictorpachecoferreira)
