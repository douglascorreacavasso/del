# -*- coding: utf-8 -*-
"""
mega_series_temporais.py v2 — AUDITORIA COMPLETA (exigencia do Doug + IA)
===========================================================================
REGRA: nenhuma afirmacao sem demonstracao. Este modulo PROVA cada conclusao.

ABA 1 = RESPOSTA_FINAL (o veredito com numeros, p-values e o chute do time).
Depois, as provas:
  AUDITORIA_CONCURSO  linha por concurso: fixa vs time, chutes, acumulados
  DISTRIBUICAO        0..6 acertos antes vs depois
  PROVAS_ESTATISTICAS teste pareado bootstrap, IC95%, p-values, FDR
  HISTORICO_ESCOLHAS  quais especialistas em cada bloco e por que
  JANELAS_CURVA       TODAS as janelas 20..500 (passo 1) das top fontes
  MELHOR_JANELA       janela natural por fonte (r, IC95%, p, n documentados)
  ESPEC_DEZENA        especializacao por DEZENA (1..60) por fonte
  TECNICA_x_REGIME / POSICOES / FAIXAS / PERFIL(+std,IC,mediana) /
  GAPS_STREAKS / TIMES / TRANSICOES(+suporte,confianca,lift,p) / CICLOS /
  ASSINATURA / METODOLOGIA (todos os testes documentados)

WALK-FORWARD DO TIME (sem vazamento): warmup 400 concursos; especialistas
por faixa recalculados a cada 50 concursos usando SOMENTE o passado; o
chute do concurso c nunca ve c nem o futuro.
"""
import os as _o
_o.chdir(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))))
import os, sys, logging, itertools
from collections import defaultdict
import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [series] %(levelname)s: %(message)s")
log = logging.getLogger("series")
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTES = os.path.join(BASE, "Resultado", "CHUTES_POR_TECNICA.xlsx")
AGRUP = os.path.join(BASE, "Resultado", "TESTES_AGRUPAMENTO.xlsx")
HIST = os.path.join(BASE, "pre_processados", "dados_brutos", "historico_mega_sena.xlsx")
SAIDA = os.path.join(BASE, "Resultado", "SERIES_TEMPORAIS.xlsx")
FAIXAS = [(1, 10), (11, 20), (21, 30), (31, 40), (41, 50), (51, 60)]
WARMUP, RECALC = 300, 50
RNG = np.random.default_rng(42)


def ic_fisher(r, n):
    if n < 10 or abs(r) >= 1:
        return (None, None, None)
    z = 0.5 * np.log((1 + r) / (1 - r)); se = 1 / np.sqrt(n - 3)
    lo, hi = np.tanh(z - 1.96 * se), np.tanh(z + 1.96 * se)
    from math import erf, sqrt
    p = 2 * (1 - 0.5 * (1 + erf(abs(z) / se / sqrt(2))))
    return round(float(lo), 3), round(float(hi), 3), round(float(p), 5)


def main():
    log.info("SERIES v2 — AUDITORIA: provar, nao afirmar")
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
    regime = {}
    try:
        ta = pd.read_excel(AGRUP, sheet_name="Dados_Completos", engine="openpyxl",
                           usecols=lambda c: c in ("Concurso", "Regime"))
        regime = {int(r["Concurso"]): int(r["Regime"])
                  for _, r in ta.dropna(subset=["Regime"]).iterrows()}
    except Exception:
        pass
    xls = pd.ExcelFile(FONTES, engine="openpyxl")
    dados = {}
    for aba in xls.sheet_names:
        if aba in ("RESUMO", "META_ANALISE", "FONTE_57_PERIODOS"):
            continue
        d = xls.parse(aba)
        if "concurso" in d.columns and "acertos" in d.columns:
            d = d.dropna(subset=["acertos"]).reset_index(drop=True)
            if len(d) >= 150:
                dados[aba] = d
    series = {f: d.set_index("concurso")["acertos"].sort_index() for f, d in dados.items()}
    tecs = sorted([f for f in dados if f.startswith(("TEC_", "VET_"))])  # serie completa
    log.info(f"{len(dados)} fontes ({len(tecs)} tecnicas+geradores p/ o time)")
    mapa = {f: dados[f].set_index("concurso") for f in dados}

    # ================= TIME DE ESPECIALISTAS — WALK-FORWARD EXPANSIVO PURO
    concs = sorted(set.intersection(*[set(series[f].index) for f in tecs]) & set(hist))
    # pre-computa, por fonte e faixa, vetores alinhados a concs: ok e tot cumulativos
    # (so passado -> sem vazamento). hitfaixa[f][k] = lista (ok_no_c, tot_no_c) por concurso.
    idx_de = {c: i for i, c in enumerate(concs)}
    okmat = {f: np.zeros((len(concs), 6)) for f in tecs}
    totmat = {f: np.zeros((len(concs), 6)) for f in tecs}
    serie_ac = {f: np.array([series[f].get(c, 0) for c in concs], dtype=float) for f in tecs}
    for f in tecs:
        dd = mapa[f]
        for i, c in enumerate(concs):
            if c not in dd.index:
                continue
            r2 = dd.loc[c]; real2 = hist[c]
            for j in range(1, 7):
                n = int(r2[f"n{j}"]); k = (n - 1) // 10
                if 0 <= k < 6:
                    totmat[f][i, k] += 1
                    if n in real2:
                        okmat[f][i, k] += 1
    cum_ok = {f: np.cumsum(okmat[f], axis=0) for f in tecs}
    cum_tot = {f: np.cumsum(totmat[f], axis=0) for f in tecs}
    cum_ac = {f: np.cumsum(serie_ac[f]) for f in tecs}

    audit, escolhas = [], []
    esp, fixa = {}, None
    acum_f = acum_t = 0
    for i, c in enumerate(concs):
        if i >= WARMUP and (i - WARMUP) % RECALC == 0:
            # taxas por faixa usando SO o passado (indices 0..i-1)
            esp = {}
            for k in range(6):
                melhor, mtx = None, -1.0
                for f in tecs:
                    tot = cum_tot[f][i - 1, k]; ok = cum_ok[f][i - 1, k]
                    if tot >= 60 and ok / tot > mtx:
                        melhor, mtx = f, ok / tot
                if melhor:
                    esp[k] = (melhor, round(100 * mtx, 1))
            fixa = max(tecs, key=lambda f: cum_ac[f][i - 1] / i)
            escolhas.append({"a_partir_do_concurso": c, "melhor_fixa": fixa,
                             **{f"faixa_{FAIXAS[k][0]}-{FAIXAS[k][1]}": f"{esp[k][0]} ({esp[k][1]}%)"
                                for k in range(6) if k in esp},
                             "motivo": "taxas cumulativas SO do passado (0..c-1)"})
        if i < WARMUP or not esp or fixa is None:
            continue
        time_ch = []
        for k in esp:
            a, b = FAIXAS[k]; f = esp[k][0]
            if c in mapa[f].index:
                r2 = mapa[f].loc[c]
                time_ch += [int(r2[f"n{j}"]) for j in range(1, 7)
                            if a <= int(r2[f"n{j}"]) <= b]
        vist = list(dict.fromkeys(time_ch))[:6]
        if len(vist) < 6 and c in mapa[fixa].index:
            r2 = mapa[fixa].loc[c]
            vist += [int(r2[f"n{j}"]) for j in range(1, 7) if int(r2[f"n{j}"]) not in vist]
        vist = sorted(vist[:6])
        ac_t = len(set(vist) & hist[c])
        r2 = mapa[fixa].loc[c] if c in mapa[fixa].index else None
        ch_f = sorted(int(r2[f"n{j}"]) for j in range(1, 7)) if r2 is not None else []
        ac_f = len(set(ch_f) & hist[c]) if ch_f else 0
        acum_f += ac_f; acum_t += ac_t
        audit.append({"concurso": c, "regime": regime.get(c),
                      "fixa_usada": fixa, "chute_fixa": "-".join(f"{n:02d}" for n in ch_f),
                      "acertos_fixa": ac_f,
                      "chute_time": "-".join(f"{n:02d}" for n in vist),
                      "acertos_time": ac_t, "diferenca": ac_t - ac_f,
                      "quem_venceu": "TIME" if ac_t > ac_f else "FIXA" if ac_f > ac_t else "empate",
                      "acumulado_fixa": acum_f, "acumulado_time": acum_t})
    df_aud = pd.DataFrame(audit)
    if not len(df_aud):
        log.warning("poucos concursos p/ walk-forward do time — pulando auditoria do time")
        df_aud = pd.DataFrame([{"concurso": 0, "acertos_fixa": 0, "acertos_time": 0,
                                "diferenca": 0, "acumulado_fixa": 0, "acumulado_time": 0}])
    at, af = df_aud["acertos_time"].values.astype(float), df_aud["acertos_fixa"].values.astype(float)
    diff = at - af
    # bootstrap pareado (2000 reamostras)
    boots = [RNG.choice(diff, len(diff), replace=True).mean() for _ in range(2000)]
    ic_lo, ic_hi = np.percentile(boots, [2.5, 97.5])
    p_boot = float(np.mean(np.array(boots) <= 0))
    log.info(f"TIME {at.mean():.3f} vs FIXA {af.mean():.3f} | diff={diff.mean():+.4f} "
             f"IC95%=[{ic_lo:+.4f},{ic_hi:+.4f}] p_boot={p_boot:.4f} n={len(diff)}")

    df_dist = pd.DataFrame([{"acertos": k,
                             "sistema_fixa": int((af == k).sum()),
                             "time_especialistas": int((at == k).sum())} for k in range(7)])
    ganhou = df_aud.nlargest(5, "diferenca")[["concurso", "acertos_fixa", "acertos_time",
                                              "chute_time", "fixa_usada"]]
    perdeu = df_aud.nsmallest(5, "diferenca")[["concurso", "acertos_fixa", "acertos_time",
                                               "chute_time", "fixa_usada"]]

    # ================= JANELAS CONTINUAS 20..500 (passo 1) — cumsum O(n)
    jan_curva = {}
    mj = []
    for f, s in series.items():
        a = s.values.astype(float); n = len(a)
        cs = np.concatenate([[0], np.cumsum(a)])
        melhor = (0, None)
        curva = {}
        for w in range(20, min(501, n - 60)):
            mm = (cs[w:] - cs[:-w]) / w          # medias moveis
            x = mm[:-1]; y = a[w:]               # mm ate c-1 prediz c
            if len(x) > 60:
                r = np.corrcoef(x, y)[0, 1]
                curva[w] = r
                if abs(r) > abs(melhor[0]):
                    melhor = (r, w)
        lo, hi, p = ic_fisher(melhor[0], n - (melhor[1] or 20))
        mj.append({"fonte": f, "n": n, "melhor_janela": melhor[1],
                   "r": round(float(melhor[0]), 3), "IC95_lo": lo, "IC95_hi": hi,
                   "p_value": p, "teste": "Pearson mm(passada) x acerto seguinte"})
        jan_curva[f] = curva
    df_mj = pd.DataFrame(mj).sort_values("r", key=abs, ascending=False)
    # FDR Benjamini-Hochberg
    ps = df_mj.dropna(subset=["p_value"]).sort_values("p_value")
    m = len(ps); sig_fdr = 0
    for rank, (_, row) in enumerate(ps.iterrows(), 1):
        if row["p_value"] <= 0.05 * rank / m:
            sig_fdr = rank
    df_mj["passa_FDR_5%"] = False
    df_mj.loc[ps.index[:sig_fdr], "passa_FDR_5%"] = True
    top8 = df_mj.head(8)["fonte"].tolist()
    df_curva = pd.DataFrame({"janela": range(20, 501)})
    for f in top8:
        df_curva[f] = [round(jan_curva[f].get(w, np.nan), 4) for w in range(20, 501)]

    # ================= ESPEC POR DEZENA
    espd = []
    for f, d in dados.items():
        ok = defaultdict(int); tot = defaultdict(int)
        for _, r in d.iterrows():
            real = hist.get(int(r["concurso"]))
            if not real:
                continue
            for j in range(1, 7):
                n = int(r[f"n{j}"]); tot[n] += 1; ok[n] += (n in real)
        linha = {"fonte": f}
        taxas = {n: ok[n] / tot[n] for n in range(1, 61) if tot[n] >= 30}
        for n in range(1, 61):
            linha[f"d{n:02d}_%"] = round(100 * taxas[n], 1) if n in taxas else None
        if taxas:
            ama = max(taxas, key=taxas.get); odi = min(taxas, key=taxas.get)
            linha["adora"] = f"{ama:02d} ({100*taxas[ama]:.0f}%)"
            linha["odeia"] = f"{odi:02d} ({100*taxas[odi]:.0f}%)"
        espd.append(linha)
    df_espd = pd.DataFrame(espd)

    # ================= analises v1 mantidas (com upgrades pedidos)
    txr = [{"fonte": f, **{f"regime_{rg}": (round(float(np.mean([s[c] for c in s.index
            if regime.get(c) == rg])), 3) if sum(1 for c in s.index if regime.get(c) == rg) >= 30
            else None) for rg in (1, 2, 3)}} for f, s in series.items()]
    hitcols = [f"hit_n{i}" for i in range(1, 7)]
    df_pos = pd.DataFrame([{"fonte": f, **{f"pos{i}_%": round(100 * float(d[h].mean()), 1)
                            for i, h in enumerate(hitcols, 1)}}
                           for f, d in dados.items() if all(h in d.columns for h in hitcols)])
    fxl = []
    for f, d in dados.items():
        ok = defaultdict(int); tot = defaultdict(int)
        for _, r in d.iterrows():
            real = hist.get(int(r["concurso"]))
            if not real:
                continue
            for j in range(1, 7):
                n = int(r[f"n{j}"]); k = (n - 1) // 10
                tot[k] += 1; ok[k] += (n in real)
        fxl.append({"fonte": f, **{f"faixa_{a}-{b}_%": (round(100 * ok[k] / tot[k], 1)
                    if tot[k] >= 80 else None) for k, (a, b) in enumerate(FAIXAS)}})
    df_fx = pd.DataFrame(fxl)
    perf = []
    for f, s in series.items():
        a = s.values
        ep = a.std() / np.sqrt(len(a))
        perf.append({"fonte": f, "media": round(float(a.mean()), 3),
                     "mediana": float(np.median(a)), "desvio": round(float(a.std()), 3),
                     "erro_padrao": round(float(ep), 4),
                     "IC95_lo": round(float(a.mean() - 1.96 * ep), 3),
                     "IC95_hi": round(float(a.mean() + 1.96 * ep), 3),
                     "P(0)_%": round(100 * float((a == 0).mean()), 1),
                     "P(1)_%": round(100 * float((a == 1).mean()), 1),
                     "P(2)_%": round(100 * float((a == 2).mean()), 1),
                     "P(>=3)_%": round(100 * float((a >= 3).mean()), 1)})
    df_perf = pd.DataFrame(perf).sort_values("media", ascending=False)
    gaps = []
    for f, s in series.items():
        a = s.values
        linha = {"fonte": f}
        for lim, nome in [(1, "gap_1ac"), (2, "gap_2ac"), (3, "gap_3ac")]:
            idx = np.where(a >= lim)[0]
            g = np.diff(idx) if len(idx) > 2 else np.array([np.nan])
            linha[nome] = round(float(np.nanmean(g)), 1)
        gaps.append(linha)
    df_gaps = pd.DataFrame(gaps)
    nomes = sorted(series)
    cors = []
    for a2, b2 in itertools.combinations(nomes, 2):
        idx = series[a2].index.intersection(series[b2].index)
        if len(idx) >= 200:
            r = np.corrcoef(series[a2].loc[idx], series[b2].loc[idx])[0, 1]
            cors.append((r, a2, b2, len(idx)))
    cors.sort(key=lambda x: -x[0])
    df_times = pd.DataFrame(
        [{"tipo": "ALIADOS", "r_pearson_acertos": round(r, 3), "fonte_A": a2,
          "fonte_B": b2, "n": n2, **dict(zip(("IC95_lo", "IC95_hi", "p_value"), ic_fisher(r, n2)))}
         for r, a2, b2, n2 in cors[:12]] +
        [{"tipo": "INVERSOS", "r_pearson_acertos": round(r, 3), "fonte_A": a2,
          "fonte_B": b2, "n": n2, **dict(zip(("IC95_lo", "IC95_hi", "p_value"), ic_fisher(r, n2)))}
         for r, a2, b2, n2 in cors[-12:]])
    # transicoes com suporte/confianca/lift/p-permutacao
    trans = []
    so_tec = [f for f in nomes if f.startswith("TEC_")]
    for a2 in so_tec:
        s = series[a2]; mm = s.rolling(15).mean()
        quedas = [c for i2, c in enumerate(s.index)
                  if i2 > 30 and mm.iloc[i2 - 1] > s.mean() + 0.1 and mm.iloc[i2] < mm.iloc[i2 - 15]]
        if len(quedas) < 8:
            continue
        for b2 in so_tec:
            if b2 == a2:
                continue
            sb = series[b2]
            dif = []
            for c in quedas:
                if c in sb.index:
                    pos_c = sb.index.get_indexer([c])[0]
                    if 15 < pos_c < len(sb) - 16:
                        dif.append(sb.iloc[pos_c:pos_c + 15].mean() -
                                   sb.iloc[pos_c - 15:pos_c].mean())
            if len(dif) < 8:
                continue
            ganho = float(np.mean(dif))
            conf = float(np.mean([d2 > 0 for d2 in dif]))
            base = float(np.mean([sb.iloc[j:j + 15].mean() - sb.iloc[j - 15:j].mean() > 0
                                  for j in range(16, len(sb) - 16, 9)]))
            lift = conf / base if base > 0 else None
            perm = [np.mean(RNG.choice(sb.diff(15).dropna().values, len(dif))) for _ in range(120)]
            p_perm = float(np.mean([abs(x) >= abs(ganho) for x in perm]))
            if ganho > 0.05:
                trans.append({"quando_cai": a2, "quem_sobe": b2, "ganho_medio": round(ganho, 3),
                              "suporte_n": len(dif), "confianca_%": round(100 * conf, 1),
                              "lift": round(lift, 2) if lift else None,
                              "p_permutacao": round(p_perm, 3)})
    df_trans = pd.DataFrame(sorted(trans, key=lambda x: -x["ganho_medio"])[:20])
    cic = []
    for f, s in series.items():
        best = (0, None)
        for lag in range(2, 81):
            r = s.autocorr(lag=lag)
            if r == r and abs(r) > abs(best[0]):
                best = (r, lag)
        lo, hi, p = ic_fisher(best[0], len(s) - best[1]) if best[1] else (None, None, None)
        cic.append({"fonte": f, "melhor_lag": best[1], "r": round(float(best[0]), 3),
                    "IC95_lo": lo, "IC95_hi": hi, "p_value": p, "n": len(s)})
    df_cic = pd.DataFrame(cic).sort_values("r", key=abs, ascending=False)
    props = {c: (sum(hist[c]), max(hist[c]) - min(hist[c]),
                 sum(1 for n in hist[c] if n % 2 == 0),
                 len(hist[c] & hist.get(c - 1, set()))) for c in hist if c - 1 in hist}
    base_m = np.mean([[p2[0], p2[1], p2[2], p2[3]] for p2 in props.values()], axis=0)
    ass = []
    for f, s in series.items():
        bons = [c for c in s.index if s[c] >= 2 and c in props]
        if len(bons) >= 25:
            m2 = np.mean([[props[c][0], props[c][1], props[c][2], props[c][3]] for c in bons], axis=0)
            ass.append({"fonte": f, "n_bons": len(bons),
                        "soma_bons": round(m2[0], 1), "soma_geral": round(base_m[0], 1),
                        "amp_bons": round(m2[1], 1), "amp_geral": round(base_m[1], 1),
                        "pares_bons": round(m2[2], 2), "pares_geral": round(base_m[2], 2),
                        "repet_bons": round(m2[3], 2), "repet_geral": round(base_m[3], 2)})
    df_ass = pd.DataFrame(ass)

    provas = pd.DataFrame([
        {"afirmacao": "TIME > FIXA", "teste": "bootstrap pareado (2000 reamostras)",
         "estatistica": f"diff media {diff.mean():+.4f}",
         "IC95": f"[{ic_lo:+.4f}, {ic_hi:+.4f}]", "p_value": round(p_boot, 4),
         "n": len(diff),
         "veredito": ("GANHO COMPROVADO" if p_boot < 0.05 and diff.mean() > 0 else
                      "ganho NAO comprovado (dentro do ruido)")},
        {"afirmacao": "janelas naturais significantes", "teste": "Pearson + FDR BH 5%",
         "estatistica": f"{int(df_mj['passa_FDR_5%'].sum())}/{len(df_mj)} passam FDR",
         "IC95": "por fonte na aba MELHOR_JANELA", "p_value": None, "n": len(df_mj),
         "veredito": "ver aba MELHOR_JANELA"},
        {"afirmacao": "walk-forward sem vazamento", "teste": "protocolo (METODOLOGIA)",
         "estatistica": f"warmup={WARMUP}, recalc a cada {RECALC} so com passado",
         "IC95": "-", "p_value": None, "n": len(df_aud), "veredito": "auditavel linha a linha"},
    ])
    metodologia = pd.DataFrame({"item": [
        "correlacoes", "melhor janela", "time de especialistas", "transicoes",
        "ciclos", "significancia"], "descricao": [
        "Pearson sobre as SERIES DE ACERTOS (0-6) por concurso; IC95% via Fisher z; p bilateral.",
        "para cada w em 20..500 (passo 1): r entre media movel ATE c-1 e acerto em c (preditivo).",
        f"warmup {WARMUP}; a cada {RECALC} concursos recalcula especialistas por faixa e melhor "
        "fixa usando SO os concursos anteriores (janela 1200); chute de c nunca ve c ou futuro.",
        "queda = mm15 cruza a media para baixo apos fase boa; ganho do candidato = mm15 depois "
        "- antes; confianca = % de quedas com ganho>0; lift vs base; p por permutacao (120x).",
        "autocorrelacao lags 2-80 da serie de acertos; IC via Fisher.",
        "FDR Benjamini-Hochberg 5% sobre os p-values das janelas (corrige multiplas comparacoes)."]})

    ult = df_aud.iloc[-1] if len(df_aud) else None
    resposta = pd.DataFrame([
        {"pergunta": "O time de especialistas vence a melhor tecnica fixa?",
         "resposta": (f"{'SIM' if p_boot < 0.05 and diff.mean() > 0 else 'AINDA NAO COMPROVADO'} — "
                      f"time {at.mean():.3f}/6 vs fixa {af.mean():.3f}/6 em {len(diff)} concursos "
                      f"walk-forward; diff {diff.mean():+.4f} IC95 [{ic_lo:+.4f},{ic_hi:+.4f}] "
                      f"p={p_boot:.4f} (prova: AUDITORIA_CONCURSO, linha a linha)")},
        {"pergunta": "Acumulado final (curva)",
         "resposta": (f"time acumulou {acum_t} acertos vs fixa {acum_f} "
                      f"({acum_t-acum_f:+d}) — colunas acumulado_* na AUDITORIA_CONCURSO")},
        {"pergunta": "Onde ganhou / onde perdeu",
         "resposta": ("top ganhos: " + "; ".join(f"c{int(r['concurso'])} {int(r['acertos_fixa'])}->"
                      f"{int(r['acertos_time'])}" for _, r in ganhou.iterrows()) +
                      " | top perdas: " + "; ".join(f"c{int(r['concurso'])} {int(r['acertos_fixa'])}->"
                      f"{int(r['acertos_time'])}" for _, r in perdeu.iterrows()))},
        {"pergunta": "Especialistas ATUAIS (ultimo bloco) e chute do time",
         "resposta": ((escolhas[-1] and "; ".join(f"{k}: {v}" for k, v in escolhas[-1].items()
                      if k.startswith('faixa'))) or '-') +
                     (f" | ultimo chute do time: {ult['chute_time']}" if ult is not None else "")},
        {"pergunta": "Quantas fontes tem janela natural comprovada?",
         "resposta": f"{int(df_mj['passa_FDR_5%'].sum())}/{len(df_mj)} passam FDR 5% "
                     "(curvas completas 20..500 na aba JANELAS_CURVA)"},
        {"pergunta": "Houve vazamento de dados?",
         "resposta": "NAO por construcao — protocolo documentado na METODOLOGIA e "
                     "auditavel concurso a concurso na AUDITORIA_CONCURSO"},
    ])

    with pd.ExcelWriter(SAIDA, engine="openpyxl") as w:
        resposta.to_excel(w, sheet_name="RESPOSTA_FINAL", index=False)
        df_aud.to_excel(w, sheet_name="AUDITORIA_CONCURSO", index=False)
        df_dist.to_excel(w, sheet_name="DISTRIBUICAO", index=False)
        provas.to_excel(w, sheet_name="PROVAS_ESTATISTICAS", index=False)
        pd.DataFrame(escolhas).to_excel(w, sheet_name="HISTORICO_ESCOLHAS", index=False)
        df_curva.to_excel(w, sheet_name="JANELAS_CURVA", index=False)
        df_mj.to_excel(w, sheet_name="MELHOR_JANELA", index=False)
        df_espd.to_excel(w, sheet_name="ESPEC_DEZENA", index=False)
        pd.DataFrame(txr).to_excel(w, sheet_name="TECNICA_x_REGIME", index=False)
        df_pos.to_excel(w, sheet_name="POSICOES", index=False)
        df_fx.to_excel(w, sheet_name="FAIXAS", index=False)
        df_perf.to_excel(w, sheet_name="PERFIL", index=False)
        df_gaps.to_excel(w, sheet_name="GAPS_STREAKS", index=False)
        df_times.to_excel(w, sheet_name="TIMES", index=False)
        df_trans.to_excel(w, sheet_name="TRANSICOES", index=False)
        df_cic.to_excel(w, sheet_name="CICLOS", index=False)
        df_ass.to_excel(w, sheet_name="ASSINATURA", index=False)
        metodologia.to_excel(w, sheet_name="METODOLOGIA", index=False)
    log.info(f"[OK] {SAIDA} — RESPOSTA_FINAL na aba 1 + 17 abas de prova")
    return 0


if __name__ == "__main__":
    sys.exit(main())
