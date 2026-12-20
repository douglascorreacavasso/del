# -*- coding: utf-8 -*-
"""
telas_web.py — as telas visuais (Matriz Viva + Mandala Hipnótica)
==================================================================
Gera os HTML com os dados REAIS do histórico (todos os concursos) e abre no
navegador. Os templates ficam em src/laboratorio/web/.

  MATRIZ VIVA      — ondulações que se cruzam, formatos (hexagonal, pirâmide,
                     diamante...), ordem das dezenas alterável, N jogos
                     simultâneos em cores diferentes, caleidoscópio.
  MANDALA HIPNÓTICA— 3 camadas (mandala central + números + fundo caleidoscópico),
                     indução theta/BPM, presets de transe, painel pop-up.

Os arquivos gerados vão para Resultado/WEB/ e são abertos no navegador padrão.
"""
import os, json, logging, webbrowser
import pandas as pd

log = logging.getLogger("telas_web")


def _base():
    d = os.path.dirname(os.path.abspath(__file__))
    for _ in range(6):
        if os.path.exists(os.path.join(d, "pre_processados", "dados_brutos",
                                       "historico_mega_sena.xlsx")) or \
           (os.path.exists(os.path.join(d, "Resultado", "CHUTES_POR_TECNICA.xlsx")) or
            os.path.exists(os.path.join(d, "Resultado", "EXCEL", "CHUTES_POR_TECNICA.xlsx"))):
            return d
        nd = os.path.dirname(d)
        if nd == d:
            break
        d = nd
    return os.getcwd()


BASE = _base()
DIR_WEB = os.path.dirname(os.path.abspath(__file__))
DIR_TPL = os.path.join(DIR_WEB, "web")
DIR_OUT = os.path.join(BASE, "Resultado", "WEB")


def carregar_jogos(limite=None):
    """lê o histórico real e devolve [{c: concurso, n: [6 dezenas]}, ...]."""
    p = None
    for rel in ["pre_processados/dados_brutos/historico_mega_sena.xlsx",
                "dados_sena/historico_mega_sena.xlsx"]:
        fp = os.path.join(BASE, rel)
        if os.path.exists(fp):
            p = fp
            break
    if not p:
        return []
    df = pd.read_excel(p, engine="openpyxl")
    jogos = []
    for _, r in df.iterrows():
        try:
            c = int(r["Concurso"])
            ns = r.get("Números Sorteados", "")
            if isinstance(ns, str):
                nums = sorted(int(x) for x in ns.replace(";", ",").split(",")
                              if x.strip().isdigit() and 1 <= int(x) <= 60)
                if len(nums) == 6:
                    jogos.append({"c": c, "n": nums})
        except Exception:
            continue
    jogos.sort(key=lambda j: j["c"])
    if limite:
        jogos = jogos[-limite:]
    return jogos


def gerar(tela, limite=None, abrir=True):
    """tela: 'matriz' | 'mandala'. Injeta os dados reais e abre no navegador."""
    tpl = os.path.join(DIR_TPL, f"{tela}_template.html")
    if not os.path.exists(tpl):
        raise FileNotFoundError(f"template não encontrado: {tpl}")
    jogos = carregar_jogos(limite)
    if not jogos:
        raise RuntimeError("histórico não encontrado ou vazio")

    with open(tpl, encoding="utf-8") as f:
        html = f.read()
    html = html.replace("__DADOS__", json.dumps(jogos, separators=(",", ":")))

    os.makedirs(DIR_OUT, exist_ok=True)
    saida = os.path.join(DIR_OUT, f"{tela}.html")
    with open(saida, "w", encoding="utf-8") as f:
        f.write(html)
    log.info(f"{tela}: {len(jogos)} concursos -> {saida}")

    if abrir:
        webbrowser.open("file://" + os.path.abspath(saida))
    return saida


def gerar_matriz(limite=500, abrir=True):
    """Matriz Viva — ondulações, formatos, jogos simultâneos."""
    return gerar("matriz", limite, abrir)


def gerar_mandala(limite=500, abrir=True):
    """Mandala Hipnótica — 3 camadas, indução theta/BPM."""
    return gerar("mandala", limite, abrir)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("Matriz  ->", gerar_matriz(abrir=False))
    print("Mandala ->", gerar_mandala(abrir=False))
