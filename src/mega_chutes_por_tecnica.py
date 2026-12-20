# -*- coding: utf-8 -*-
"""
mega_chutes_por_tecnica.py
============================
O QUE O DOUG PEDIU: alem das matrizes 6x20 (so os 20 ultimos), o HISTORICO
COMPLETO de chutes de CADA tecnica em ABA PROPRIA — mais base para treino.

Gera Resultado/CHUTES_POR_TECNICA.xlsx com:
  - 1 aba por tecnica (TEC_Geometria_M, TEC_Molas..., 17 abas): concurso,
    n1..n6, acertos, media movel de 20 — do inicio ao fim do que a matriz
    cobrir (walk-forward puro, nunca ve o proprio concurso).
  - Aba RESUMO: media geral por tecnica + P(>=1), P(>=2), P(>=3).

ALCANCE: igual ao da MATRIZ_CHUTES_HISTORICA (hoje 300 concursos; para ir
"do 100 ao 2956" rode na sua maquina:
    python src/mega_chutes_historicos_universal.py --n 2800
e depois rode este modulo de novo — as abas crescem juntas).

Roda no LAB apos a matriz. Uso: python src/mega_chutes_por_tecnica.py
"""
import os as _o
_o.chdir(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))))
import os, sys, logging
import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [por-tec] %(levelname)s: %(message)s")
log = logging.getLogger("portec")
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRUTOS = os.path.join(BASE, "pre_processados", "dados_brutos")
CHUTES = os.path.join(BRUTOS, "CHUTES_MEGA_SENA.xlsx")
HIST = os.path.join(BRUTOS, "historico_mega_sena.xlsx")
SAIDA = os.path.join(BASE, "Resultado", "CHUTES_POR_TECNICA.xlsx")


def main():
    log.info("CHUTES HISTORICOS POR TECNICA — 1 aba por tecnica")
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
    try:
        dm = pd.read_excel(CHUTES, sheet_name="MATRIZ_CHUTES_HISTORICA", engine="openpyxl")
    except Exception as e:
        log.warning(f"matriz ausente ({e}) — rode a matriz universal antes.")
        return 0

    # ===== (b) 30 ESTRATEGIAS DOS VETORES — walk-forward no mesmo alcance
    fontes_extra = {}
    cache_vet = os.path.join(BASE, "Resultado", "cache_series_vet.csv")
    if os.path.exists(cache_vet):
        dcv = pd.read_csv(cache_vet)
        for nome, sub in dcv.groupby("estrategia"):
            fontes_extra[f"VET_{nome}"] = {int(r["concurso"]): [int(r[f"n{i}"]) for i in range(1, 7)]
                                           for _, r in sub.iterrows()}
        log.info(f"vetores do CACHE completo: {len(fontes_extra)} estrategias "
                 f"({int(dcv['concurso'].min())}-{int(dcv['concurso'].max())})")
    elif True:
        pass
    try:
        if fontes_extra:
            raise RuntimeError("cache ja carregado")
        sys.path.insert(0, os.path.join(BASE, "src"))
        import mega_formula_vetores_movimento10 as VM
        hist_vm, _ = VM.carregar_historico()
        concs_vm = sorted(hist_vm)
        alcance = sorted(dm["concurso"].dropna().astype(int).unique())
        ctx = VM.Contexto(hist_vm)
        ini = concs_vm.index(alcance[0]) if alcance[0] in concs_vm else 0
        for c in concs_vm[:ini]:
            ctx.registrar(c)
        for c in alcance + ([alcance[-1] + 1] if alcance else []):
            ests = VM.construir_lista_estrategias(c)
            for nome, fn in ests:
                try:
                    try:
                        sc = fn(ctx, c)
                    except TypeError:
                        sc = fn(ctx)
                    top6 = sorted(sorted(sc, key=lambda n: -sc.get(n, 0))[:6])
                except Exception:
                    continue
                fontes_extra.setdefault(f"VET_{nome}", {})[c] = top6
            if c in hist_vm:
                ctx.registrar(c)
        log.info(f"vetores: {sum(1 for k in fontes_extra if k.startswith('VET_'))} estrategias geradas")
    except Exception as e:
        log.warning(f"vetores indisponiveis: {e}")

    # ===== (c) 5 GERADORES REAIS do DATASET1 (chutes historicos do Doug)
    try:
        d1 = pd.read_excel(CHUTES, sheet_name="DATASET1", engine="openpyxl")
        for g, sub in d1.groupby("nome_gerador"):
            fonte = {}
            for _, r in sub.iterrows():
                try:
                    c = int(r["concurso"])
                    ch = sorted(int(r[f"n{i}"]) for i in range(1, 7) if pd.notna(r[f"n{i}"]))
                except Exception:
                    continue
                if len(ch) == 6 and c not in fonte:   # 1a linha por concurso
                    fonte[c] = ch
            if len(fonte) >= 50:
                fontes_extra[f"GER_{g}"[:31]] = fonte
        log.info(f"DATASET1: geradores reais anexados")
    except Exception as e:
        log.warning(f"DATASET1 indisponivel: {e}")

    resumo = []
    with pd.ExcelWriter(SAIDA, engine="openpyxl") as w:
        for tec, sub in dm.groupby("tecnica"):
            linhas = []
            for _, r in sub.sort_values("concurso").iterrows():
                try:
                    c = int(r["concurso"])
                    ch = sorted(int(r[f"n{i}"]) for i in range(1, 7) if pd.notna(r[f"n{i}"]))
                except Exception:
                    continue
                if len(ch) != 6:
                    continue
                real = hist.get(c)
                ac = len(set(ch) & real) if real else None
                hits = {f"hit_n{i+1}": (1 if real and ch[i] in real else 0) for i in range(6)}
                pos = ",".join(str(i+1) for i in range(6) if real and ch[i] in real)
                linhas.append({"concurso": c, **{f"n{i+1}": ch[i] for i in range(6)},
                               "acertos": ac, **hits, "pos_acertos": pos or "-"})
            d = pd.DataFrame(linhas)
            if not len(d):
                continue
            d["media_movel_20"] = d["acertos"].rolling(20, min_periods=5).mean().round(3)
            aba = ("TEC_" + str(tec))[:31]
            d.to_excel(w, sheet_name=aba, index=False)
            acs = d["acertos"].dropna()
            resumo.append({"tecnica": tec, "n_concursos": len(acs),
                           "media/6": round(float(acs.mean()), 3),
                           "P(>=1)_%": round(100 * float((acs >= 1).mean()), 1),
                           "P(>=2)_%": round(100 * float((acs >= 2).mean()), 1),
                           "P(>=3)_%": round(100 * float((acs >= 3).mean()), 1)})
        for nome, fonte in sorted(fontes_extra.items()):
            linhas = []
            for c in sorted(fonte):
                ch = fonte[c]
                if len(ch) < 6:
                    ch = (ch + [n for n in range(1, 61) if n not in ch])[:6]
                real = hist.get(c)
                ac = len(set(ch) & real) if real else None
                hits = {f"hit_n{i+1}": (1 if real and ch[i] in real else 0) for i in range(6)}
                pos = ",".join(str(i+1) for i in range(6) if real and ch[i] in real)
                linhas.append({"concurso": c, **{f"n{i+1}": ch[i] for i in range(6)},
                               "acertos": ac, **hits, "pos_acertos": pos or "-"})
            d = pd.DataFrame(linhas)
            if not len(d):
                continue
            d["media_movel_20"] = d["acertos"].rolling(20, min_periods=5).mean().round(3)
            d.to_excel(w, sheet_name=nome[:31], index=False)
            acs = d["acertos"].dropna()
            if len(acs):
                resumo.append({"tecnica": nome, "n_concursos": len(acs),
                               "media/6": round(float(acs.mean()), 3),
                               "P(>=1)_%": round(100 * float((acs >= 1).mean()), 1),
                               "P(>=2)_%": round(100 * float((acs >= 2).mean()), 1),
                               "P(>=3)_%": round(100 * float((acs >= 3).mean()), 1)})
        (pd.DataFrame(resumo).sort_values("media/6", ascending=False)
         ).to_excel(w, sheet_name="RESUMO", index=False)
    log.info(f"[OK] {len(resumo)} tecnicas em abas proprias -> {SAIDA}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
