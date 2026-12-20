# -*- coding: utf-8 -*-
"""
mega_desenhos_historicos.py
=============================
IMAGENS DA CARTELA PARA CADA JOGO HISTORICO (real vs chutes das tecnicas).

Para cada um dos ultimos N concursos (padrao 12) + o PROXIMO, desenha a
cartela 6x10 mostrando:
  - VERDE cheio  = dezena sorteada de verdade
  - AZUL borda   = chute da Geometria_M
  - LARANJA borda= chute da IA_COMBINADA
  - ROXO borda   = chute do ESPELHO
  - acerto = celula verde com borda colorida (bateu!)

Le a aba MATRIZ_CHUTES_HISTORICA (gerada pelo mega_chutes_historicos_universal).
Salva PNGs em Resultado/desenhos_historicos/ + um INDEX.md.

Uso:  python src/mega_desenhos_historicos.py [--n 12]
"""

import os as _o
_o.chdir(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))))

import os, sys, argparse, logging
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

logging.basicConfig(level=logging.INFO, format="%(asctime)s [desenhos] %(levelname)s: %(message)s")
log = logging.getLogger("des")

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRUTOS = os.path.join(BASE, "pre_processados", "dados_brutos")
CHUTES = os.path.join(BRUTOS, "CHUTES_MEGA_SENA.xlsx")
HIST = os.path.join(BRUTOS, "historico_mega_sena.xlsx")
OUT = os.path.join(BASE, "Resultado", "desenhos_historicos")
os.makedirs(OUT, exist_ok=True)

TEC_CORES = {"Geometria_M": "#1f77b4", "IA_COMBINADA": "#ff7f0e", "ESPELHO": "#9467bd"}


def carregar_reais():
    df = pd.read_excel(HIST, engine="openpyxl")
    hist = {}
    for _, r in df.iterrows():
        try:
            c = int(r["Concurso"])
        except Exception:
            continue
        ns = r.get("Números Sorteados", "")
        if isinstance(ns, str):
            nums = sorted({int(t) for t in ns.replace(";", ",").split(",")
                           if t.strip().isdigit() and 1 <= int(t) <= 60})
            if len(nums) == 6:
                hist[c] = set(nums)
    return hist


def desenhar(conc, real, chutes, path):
    fig, ax = plt.subplots(figsize=(8, 5.2))
    for n in range(1, 61):
        r, c = (n - 1) // 10, (n - 1) % 10
        x, y = c, 5 - r
        sorteado = real is not None and n in real
        face = "#b7e4b0" if sorteado else "#f4f4f4"
        ax.add_patch(mpatches.Rectangle((x, y), 0.94, 0.94, facecolor=face,
                                        edgecolor="#cccccc", lw=0.8))
        # bordas das tecnicas
        off = 0.0
        for tec, cor in TEC_CORES.items():
            if n in chutes.get(tec, set()):
                ax.add_patch(mpatches.Rectangle((x + off*0.05, y + off*0.05),
                                                0.94 - off*0.10, 0.94 - off*0.10,
                                                facecolor="none", edgecolor=cor, lw=2.2))
                off += 1
        peso = "bold" if sorteado else "normal"
        ax.text(x + 0.47, y + 0.47, f"{n:02d}", ha="center", va="center",
                fontsize=10, fontweight=peso)
    titulo = f"Concurso {conc}" + ("" if real is not None else "  (PROXIMO — chutes)")
    if real is not None:
        acertos = {tec: len(chutes.get(tec, set()) & real) for tec in TEC_CORES}
        titulo += "   " + "  ".join(f"{t.split('_')[0]}={a}/6" for t, a in acertos.items())
    ax.set_title(titulo, fontsize=11)
    handles = [mpatches.Patch(facecolor="#b7e4b0", label="Sorteado")] + \
              [mpatches.Patch(facecolor="none", edgecolor=c, label=t, linewidth=2)
               for t, c in TEC_CORES.items()]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.03),
              ncol=4, fontsize=8, frameon=False)
    ax.set_xlim(-0.1, 10.1); ax.set_ylim(-0.6, 6.1); ax.axis("off")
    plt.tight_layout()
    plt.savefig(path, dpi=110)
    plt.close(fig)


def main(n=12):
    log.info(f"Desenhando cartelas dos ultimos {n} concursos + proximo...")
    reais = carregar_reais()
    dm = pd.read_excel(CHUTES, sheet_name="MATRIZ_CHUTES_HISTORICA", engine="openpyxl")
    concs = sorted(dm["concurso"].unique())
    alvo_fut = concs[-1]
    escolhidos = [c for c in concs if c in reais][-n:] + [alvo_fut]

    index = ["# Desenhos historicos — cartela por concurso\n"]
    for c in escolhidos:
        sub = dm[dm["concurso"] == c]
        chutes = {}
        for tec in TEC_CORES:
            row = sub[sub["tecnica"] == tec]
            if len(row):
                r0 = row.iloc[0]
                chutes[tec] = {int(r0[f"n{i}"]) for i in range(1, 7) if pd.notna(r0[f"n{i}"])}
        real = reais.get(c)
        fname = f"cartela_{c}.png"
        desenhar(c, real, chutes, os.path.join(OUT, fname))
        index.append(f"- {fname}" + ("" if real else "  ← PROXIMO"))
    with open(os.path.join(OUT, "INDEX.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(index))
    log.info(f"[OK] {len(escolhidos)} imagens em {OUT}")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=12)
    sys.exit(main(n=ap.parse_args().n))
