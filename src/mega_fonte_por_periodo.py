# -*- coding: utf-8 -*-
"""
mega_fonte_por_periodo.py — A FONTE 57 (ideia do Doug)
========================================================
"Nunca usar uma formula fixa pra tudo — a mega funciona em PERIODOS."

Esta fonte aplica a logica do Doug: para cada concurso, identifica o
PERIODO/REGIME (do TESTES_AGRUPAMENTO: Regime 1/2/3, que os BLOCs da Mega
Formula calculam pela DATA) e usa o chute da FONTE CAMPEA DAQUELE REGIME —
aprendida so com o passado do mesmo regime (walk-forward, min. 25 amostras
por regime; senao usa a melhor global ate ali).

Saida: aba FONTE_57_PERIODOS no CHUTES_POR_TECNICA.xlsx (concurso, regime,
fonte_escolhida, n1..n6, acertos) + medicao honesta vs a melhor fonte FIXA.
O alcance cresce junto com a matriz (--n maior na sua maquina) e o regime
dos concursos novos e preenchido quando a Mega Formula roda.

Roda no LAB apos a meta-analise. Uso: python src/mega_fonte_por_periodo.py
"""
import os as _o
_o.chdir(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))))
import os, sys, logging
from collections import defaultdict
import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [fonte57] %(levelname)s: %(message)s")
log = logging.getLogger("f57")
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTES_XLSX = os.path.join(BASE, "Resultado", "CHUTES_POR_TECNICA.xlsx")
AGRUP = os.path.join(BASE, "Resultado", "TESTES_AGRUPAMENTO.xlsx")
HIST = os.path.join(BASE, "pre_processados", "dados_brutos", "historico_mega_sena.xlsx")
MIN_REGIME = 25


def main():
    log.info("FONTE 57 — formula certa POR PERIODO (regime)")
    for arq, msg in [(FONTES_XLSX, "rode o por-tecnica antes"),
                     (AGRUP, "rode o regenerador do TESTES_AGRUPAMENTO antes")]:
        if not os.path.exists(arq):
            log.warning(f"{os.path.basename(arq)} ausente — {msg}.")
            return 0
    dfh = pd.read_excel(HIST, engine="openpyxl")
    hist = {}
    for _, r in dfh.iterrows():
        try:
            c = int(r["Concurso"])
        except Exception:
            continue
        ns = r.get("Números Sorteados", "")
        if isinstance(ns, str):
            nums = {int(t) for t in ns.replace(";", ",").split(",")
                    if t.strip().isdigit() and 1 <= int(t) <= 60}
            if len(nums) == 6:
                hist[c] = nums
    # regime por concurso
    ta = pd.read_excel(AGRUP, sheet_name="Dados_Completos", engine="openpyxl",
                       usecols=lambda c: c in ("Concurso", "Regime"))
    regime = {int(r["Concurso"]): int(r["Regime"]) for _, r in ta.dropna(subset=["Regime"]).iterrows()}
    ultimo_reg = regime[max(regime)] if regime else 3
    # todas as fontes
    xls = pd.ExcelFile(FONTES_XLSX, engine="openpyxl")
    chutes = {}
    for aba in xls.sheet_names:
        if aba in ("RESUMO", "META_ANALISE", "FONTE_57_PERIODOS"):
            continue
        d = xls.parse(aba)
        if "concurso" not in d.columns:
            continue
        f = {}
        for _, r in d.iterrows():
            try:
                c = int(r["concurso"])
                ch = [int(r[f"n{i}"]) for i in range(1, 7)]
            except Exception:
                continue
            f[c] = ch
        if len(f) >= 60:
            chutes[aba] = f
    log.info(f"{len(chutes)} fontes + regimes de {len(regime)} concursos")

    concs = sorted(set.union(*[set(f) for f in chutes.values()]) & set(hist))
    hist_por_reg = defaultdict(lambda: defaultdict(list))   # reg -> fonte -> acertos
    hist_global = defaultdict(list)
    linhas, ac57, ac_fixa = [], [], []
    for c in concs:
        reg = regime.get(c, ultimo_reg)
        disponiveis = [f for f in chutes if c in chutes[f]]
        if not disponiveis:
            continue
        # campea do regime (so passado); fallback: campea global
        cand_reg = {f: np.mean(hist_por_reg[reg][f]) for f in disponiveis
                    if len(hist_por_reg[reg][f]) >= MIN_REGIME}
        cand_glob = {f: np.mean(hist_global[f]) for f in disponiveis
                     if len(hist_global[f]) >= MIN_REGIME}
        if cand_reg:
            escolhida = max(cand_reg, key=cand_reg.get)
        elif cand_glob:
            escolhida = max(cand_glob, key=cand_glob.get)
        else:
            escolhida = disponiveis[0]
        ch = chutes[escolhida][c]
        ac = len(set(ch) & hist[c])
        linhas.append({"concurso": c, "regime": reg, "fonte_escolhida": escolhida,
                       **{f"n{i+1}": ch[i] for i in range(6)}, "acertos": ac})
        if cand_glob:
            ac57.append(ac)
            fixa = max(cand_glob, key=cand_glob.get)
            ac_fixa.append(len(set(chutes[fixa][c]) & hist[c]))
        # atualiza aprendizado DEPOIS de chutar
        for f in disponiveis:
            a = len(set(chutes[f][c]) & hist[c])
            hist_por_reg[reg][f].append(a)
            hist_global[f].append(a)

    df = pd.DataFrame(linhas)
    m57 = float(np.mean(ac57)) if ac57 else 0
    mfx = float(np.mean(ac_fixa)) if ac_fixa else 0
    veredito = ("POR-PERIODO VENCEU" if m57 > mfx + 0.01 else
                "EMPATE tecnico" if abs(m57 - mfx) <= 0.01 else "melhor fixa venceu")
    log.info(f"FONTE 57 (por periodo): {m57:.3f}/6 vs melhor fixa: {mfx:.3f}/6 "
             f"(n={len(ac57)}) -> {veredito}")
    df.attrs = {}
    with pd.ExcelWriter(FONTES_XLSX, engine="openpyxl", mode="a",
                        if_sheet_exists="replace") as w:
        df.to_excel(w, sheet_name="FONTE_57_PERIODOS", index=False)
        pd.DataFrame([{"fonte_57_por_periodo": round(m57, 3),
                       "melhor_fixa": round(mfx, 3), "n": len(ac57),
                       "veredito": veredito}]).to_excel(
            w, sheet_name="FONTE_57_PERIODOS", index=False, startrow=len(df) + 3)
    log.info(f"[OK] aba FONTE_57_PERIODOS ({len(df)} concursos)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
