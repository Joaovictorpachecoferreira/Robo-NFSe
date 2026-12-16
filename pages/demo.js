// Demonstração do Robô NFS-e no GitHub Pages.
// Carrega o Python (Pyodide), o pacote robo_nfse e as notas de exemplo, e liga
// os botões às funções de boot.py. Nada é enviado para fora do navegador.
(function () {
  "use strict";

  const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v0.27.7/full/";
  const ROTULOS = {
    enviada: ["Lançada", "ok"],
    validada: ["Válida (simulação)", "ok"],
    ja_enviada: ["Já lançada antes", "neutro"],
    duplicada_na_api: ["O sistema já tinha", "neutro"],
    invalida: ["Inválida", "falha"],
    erro_leitura: ["XML ilegível", "falha"],
    erro_envio: ["Falha no envio", "falha"],
  };

  const $ = (id) => document.getElementById(id);
  let py = null;
  let csv = "";

  function el(tag, classe, texto) {
    const e = document.createElement(tag);
    if (classe) e.className = classe;
    if (texto !== undefined && texto !== null) e.textContent = texto;
    return e;
  }

  const brl = (valor) =>
    valor === null ? "" : Number(valor).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  function carregarScript(src) {
    return new Promise((resolve, reject) => {
      const s = document.createElement("script");
      s.src = src;
      s.onload = resolve;
      s.onerror = () => reject(new Error("não consegui baixar " + src));
      document.head.append(s);
    });
  }

  const chamar = (funcao, ...args) => py.globals.get(funcao)(...args);

  function mostrarArquivos(json) {
    const nomes = JSON.parse(json);
    $("contagem").textContent = `(${nomes.length})`;
    const lista = $("lista-arquivos");
    lista.replaceChildren(
      ...nomes.map((nome) => {
        const item = el("li");
        const botao = el("button", "", nome);
        botao.type = "button";
        botao.title = "Ver o XML";
        botao.addEventListener("click", () => {
          $("titulo-xml").textContent = nome;
          $("conteudo-xml").textContent = chamar("ver_xml", nome);
          $("dialogo-xml").showModal();
        });
        item.append(botao);
        return item;
      }),
    );
    if (!nomes.length) lista.append(el("li", "suave", "Nenhuma nota. Use as de exemplo, gere um lote ou envie seus XML."));
  }

  function mostrarResultado(json) {
    const dados = JSON.parse(json);
    csv = dados.csv;
    const r = dados.resultados;
    const conta = (f) => r.filter(f).length;
    const total = r
      .filter((x) => x.status === "enviada")
      .reduce((soma, x) => soma + Number(x.valor_servicos), 0);
    const cartoes = [
      ["Arquivos", r.length],
      ["Válidas ou lançadas", conta((x) => x.status === "enviada" || x.status === "validada")],
      ["Já lançadas antes", conta((x) => x.status === "ja_enviada" || x.status === "duplicada_na_api")],
      ["Com problema", conta((x) => !x.ok)],
      ["Lançado agora (R$)", brl(total)],
      ["No sistema contábil", dados.lancadas_no_sistema],
    ];
    $("cartoes-resumo").replaceChildren(
      ...cartoes.map(([rotulo, valor]) => {
        const d = el("div");
        d.append(el("strong", "", String(valor)), el("span", "suave", rotulo));
        return d;
      }),
    );
    $("linhas").replaceChildren(
      ...r.map((x) => {
        const [rotulo, tipo] = ROTULOS[x.status] || [x.status, ""];
        const tr = el("tr");
        const situacao = el("td");
        situacao.append(el("span", "etiqueta " + tipo, rotulo));
        tr.append(
          el("td", "", x.arquivo),
          situacao,
          el("td", "", x.numero),
          el("td", "", x.prestador),
          el("td", "", x.tomador),
          el("td", "num", brl(x.valor_servicos)),
          el("td", "num", brl(x.iss)),
          el("td", "", x.detalhe),
        );
        return tr;
      }),
    );
    $("resumo-texto").textContent = dados.resumo;
    $("saida").hidden = false;
    $("saida").scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function ocupado(sim) {
    for (const b of document.querySelectorAll("#painel button")) b.disabled = sim;
  }

  function acao(id, funcao) {
    $(id).addEventListener("click", async () => {
      ocupado(true);
      try {
        await funcao();
      } catch (erro) {
        alertar(erro);
      } finally {
        ocupado(false);
      }
    });
  }

  function alertar(erro) {
    const aviso = $("carregando");
    aviso.hidden = false;
    aviso.className = "aviso erro";
    aviso.textContent = "Algo deu errado: " + (erro && erro.message ? erro.message.split("\n").slice(-2).join(" ") : erro);
  }

  async function iniciar() {
    await carregarScript(PYODIDE + "pyodide.js");
    py = await loadPyodide({ indexURL: PYODIDE });
    await py.loadPackage("sqlite3");
    const pacote = await (await fetch("robo_nfse.zip")).arrayBuffer();
    py.unpackArchive(pacote, "zip", { extractDir: "/home/pyodide/app" });
    py.runPython(await (await fetch("boot.py")).text());

    mostrarArquivos(chamar("listar_entrada"));
    acao("btn-exemplos", () => mostrarArquivos(chamar("usar_exemplos")));
    acao("btn-gerar", () => mostrarArquivos(chamar("gerar_novo_lote", Math.floor(Math.random() * 1e6))));
    acao("btn-limpar", () => mostrarArquivos(chamar("limpar_entrada")));
    acao("btn-simular", () => mostrarResultado(chamar("processar", true)));
    acao("btn-lancar", () => mostrarResultado(chamar("processar", false)));
    acao("btn-recomecar", () => {
      mostrarArquivos(chamar("recomecar"));
      $("saida").hidden = true;
    });
    acao("btn-csv", () => {
      const blob = new Blob(["﻿" + csv], { type: "text/csv;charset=utf-8" });
      const link = el("a");
      link.href = URL.createObjectURL(blob);
      link.download = "relatorio-nfse.csv";
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    });
    $("arquivos").addEventListener("change", async (evento) => {
      ocupado(true);
      try {
        let json = chamar("listar_entrada");
        for (const arquivo of evento.target.files) {
          if (arquivo.size > 1_000_000) continue; // NFS-e real tem poucos KB
          json = chamar("adicionar_arquivo", arquivo.name, new Uint8Array(await arquivo.arrayBuffer()));
        }
        mostrarArquivos(json);
      } catch (erro) {
        alertar(erro);
      } finally {
        evento.target.value = "";
        ocupado(false);
      }
    });

    $("carregando").hidden = true;
    $("painel").hidden = false;
  }

  iniciar().catch(alertar);
})();
