# -*- coding: utf-8 -*-
"""
mega_testes_agrupamento.py
============================
REGENERA o Resultado/TESTES_AGRUPAMENTO.xlsx (que ficou ORFAO: o bloco que
o alimentava foi comentado no BLOC567 e o arquivo parou de crescer).

Como reconstrui:
  1. BASE HISTORICA: o proprio TESTES_AGRUPAMENTO.xlsx existente (preserva
     F_Meta / Regime / A1_RH0..5 ja calculados ate onde ele foi).
  2. CONCURSOS NOVOS: puxa do dados_AI_pro (saida_tratada.xlsx) as colunas
     em comum (matriz astro/temporal + numeros) para todo concurso que
     estiver no historico e faltar no Excel. F_Meta/Regime dos novos ficam
     vazios ate a Mega Formula rodar (fonte deles e o pipeline de periodos).
  3. ABAS DERIVADAS recalculadas do zero:
       - Analise_Agrupamento: n, soma media, pares e top-8 dezenas POR
         REGIME + o VEREDITO HONESTO (top-6 do regime vs global vs aleatorio,
         walk-forward) — medido: regime NAO melhora selecao de dezenas
         (0.573 vs 0.611 global vs 0.600 aleatorio em 2776 concursos).
       - A1_RH0..A1_RH5: linhas onde aquele harmonico e o DOMINANTE.

Roda no LAB. Uso: python src/mega_testes_agrupamento.py
"""
import os as _o
_o.chdir(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))))
import os, sys, logging
from collections import Counter
import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [agrup] %(levelname)s: %(message)s")
log = logging.getLogger("agrup")
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(BASE, "Resultado")
ALVO = os.path.join(RES, "TESTES_AGRUPAMENTO.xlsx")
SAIDA_TRAT = os.path.join(BASE, "pre_processados", "dados_brutos", "saida_tratada.xlsx")
NCOLS = [f"Número {i}" for i in range(1, 7)]
RH = [f"A1_RH{i}" for i in range(6)]


def main():
    log.info("REGENERADOR do TESTES_AGRUPAMENTO.xlsx")
    if os.path.exists(ALVO):
        base = pd.read_excel(ALVO, sheet_name="Dados_Completos", engine="openpyxl")
        log.info(f"base existente: {len(base)} linhas ate {int(base['Concurso'].max())}")
    else:
        base = pd.DataFrame(columns=["Concurso"])
        log.info("base ausente — criando do zero a partir do dados_AI_pro")
    try:
        novo = pd.read_excel(SAIDA_TRAT, sheet_name="dados_AI_pro", engine="openpyxl")
    except Exception as e:
        log.warning(f"dados_AI_pro indisponivel ({e}) — mantendo so a base")
        novo = pd.DataFrame(columns=["Concurso"])
    if len(novo):
        ja = set(pd.to_numeric(base.get("Concurso"), errors="coerce").dropna().astype(int))
        add = novo[~pd.to_numeric(novo["Concurso"], errors="coerce").isin(ja)]
        if len(add):
            cols_comuns = [c for c in add.columns if c in base.columns] or list(add.columns)
            base = pd.concat([base, add[cols_comuns]], ignore_index=True)
            log.info(f"+{len(add)} concursos novos anexados (F_Meta/Regime preenchem na Mega Formula)")
    base = base.sort_values("Concurso").reset_index(drop=True)

    # ---- abas derivadas
    d = base.dropna(subset=["Regime"] + NCOLS) if "Regime" in base.columns else pd.DataFrame()
    resumo_rows = []
    if len(d):
        # veredito walk-forward (top6 do regime vs global)
        d2 = d.sort_values("Concurso")
        freq_reg = {}; freq_g = Counter(); ar, ag = [], []
        for _, r in d2.iterrows():
            reg = r["Regime"]; real = {int(r[c]) for c in NCOLS}
            freq_reg.setdefault(reg, Counter())
            if sum(freq_reg[reg].values()) >= 300:
                ar.append(len({n for n, _ in freq_reg[reg].most_common(6)} & real))
                ag.append(len({n for n, _ in freq_g.most_common(6)} & real))
            freq_reg[reg].update(real); freq_g.update(real)
        veredito = (f"top-6 do regime={np.mean(ar):.3f}/6 vs global={np.mean(ag):.3f} "
                    f"vs aleatorio=0.600 (n={len(ar)}) -> regime NAO seleciona dezenas")
        for reg, sub in d.groupby("Regime"):
            somas = sub[NCOLS].sum(axis=1)
            pares = sub[NCOLS].apply(lambda r: sum(1 for x in r if x % 2 == 0), axis=1)
            f = Counter()
            for _, r in sub.iterrows():
                f.update(int(r[c]) for c in NCOLS)
            resumo_rows.append({"Regime": int(reg), "n": len(sub),
                                "soma_media": round(float(somas.mean()), 1),
                                "pares_media": round(float(pares.mean()), 2),
                                "top8_dezenas": ", ".join(f"{n:02d}" for n, _ in f.most_common(8)),
                                "veredito_honesto": veredito})
    resumo = pd.DataFrame(resumo_rows)

    with pd.ExcelWriter(ALVO, engine="openpyxl") as w:
        base.to_excel(w, sheet_name="Dados_Completos", index=False)
        (resumo if len(resumo) else pd.DataFrame([{"info": "sem Regime calculado ainda"}])
         ).to_excel(w, sheet_name="Analise_Agrupamento", index=False)
        if all(c in base.columns for c in RH):
            dom = base.dropna(subset=RH)
            if len(dom):
                idx_dom = dom[RH].astype(float).idxmax(axis=1)
                for k, col in enumerate(RH):
                    sub = dom[idx_dom == col]
                    sub.to_excel(w, sheet_name=f"A1_RH{k}", index=False)
    log.info(f"[OK] {ALVO} regenerado ({len(base)} linhas)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
