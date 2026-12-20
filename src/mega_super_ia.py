# -*- coding: utf-8 -*-
"""
mega_super_ia.py
==================
A SUPER-IA — aprende com TODAS as tecnicas ao mesmo tempo (stacking real).

Diferenca para a IA_COMBINADA (voto ponderado simples): aqui um MODELO
aprende, dezena a dezena, QUANDO confiar em quem. Para cada dezena 1..60 de
cada concurso, monta features:

  - 1 coluna por tecnica: a tecnica incluiu esta dezena no chute? (0/1)
  - quantas tecnicas a incluiram (consenso)
  - frequencia recente da dezena (janela 60) e gap (atraso)
  - e vizinho (+-1) de dezena do ultimo sorteio? e espelho de quente?
  - fase do periodo (mod 240) e faixa de premio (se disponivel)

Alvo: a dezena saiu no sorteio? Modelo: LogisticRegression (leve, estavel,
interpretavel). TREINO WALK-FORWARD: re-treina a cada bloco de 25 concursos
usando SO o passado; preve o proximo; top-6 probabilidades = chute.

Compara com: IA_COMBINADA, melhor tecnica solo e aleatorio (0.600).
Mostra tambem OS PESOS aprendidos (quem a SUPER-IA aprendeu a ouvir).

Saidas: aba SUPER_IA no CHUTES e RESULTADOS.xlsx + relatorio_super_ia.md
Uso:  python src/mega_super_ia.py
"""

import os as _o
_o.chdir(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))))

import os, sys, logging, datetime
from collections import Counter
import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [super-ia] %(levelname)s: %(message)s")
log = logging.getLogger("super")

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRUTOS = os.path.join(BASE, "pre_processados", "dados_brutos")
RES = os.path.join(BASE, "Resultado")
CHUTES = os.path.join(BRUTOS, "CHUTES_MEGA_SENA.xlsx")
HIST = os.path.join(BRUTOS, "historico_mega_sena.xlsx")
RESULT_X = os.path.join(RES, "RESULTADOS.xlsx")
EXT = os.path.join(BASE, "pre_processados", "dados_externos",
                   "megasena_externo_unificado.csv")

RETREINO = 25


def espelho(n):
    v = int(f"{n:02d}"[::-1])
    return v if 1 <= v <= 60 and v != n else None


def carregar():
    dfh = pd.read_excel(HIST, engine="openpyxl")
    reais = {}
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
                reais[c] = nums
    dm = pd.read_excel(CHUTES, sheet_name="MATRIZ_CHUTES_HISTORICA", engine="openpyxl")
    tecnicas = sorted(t for t in dm["tecnica"].unique() if t != "IA_COMBINADA")
    chutes = {t: {} for t in tecnicas}
    ia_comb = {}
    for _, r in dm.iterrows():
        try:
            c = int(r["concurso"])
            nums = {int(r[f"n{i}"]) for i in range(1, 7) if pd.notna(r[f"n{i}"])}
            if r["tecnica"] == "IA_COMBINADA":
                ia_comb[c] = nums
            else:
                chutes[r["tecnica"]][c] = nums
        except Exception:
            continue
    acum = {}
    if os.path.isfile(EXT):
        try:
            de = pd.read_csv(EXT)
            for _, r in de.iterrows():
                try:
                    v = r.get("valor_acumulado")
                    acum[int(r["concurso"])] = float(v) if pd.notna(v) else 0.0
                except Exception:
                    pass
        except Exception:
            pass
    return reais, chutes, tecnicas, ia_comb, acum


def montar_features(c, idx, concs, reais, chutes, tecnicas, acum, freq, visto):
    """features por dezena (60 linhas) para o concurso c."""
    ult = reais.get(concs[idx - 1], set())
    quentes = {n for n, _ in freq.most_common(12)}
    esp_quente = {espelho(n) for n in quentes if espelho(n)}
    fase = (c % 240) / 240.0
    premio = min(acum.get(c, 0) / 4e7, 1.0)
    X, dezenas = [], []
    for n in range(1, 61):
        cols = [1.0 if n in chutes[t].get(c, set()) else 0.0 for t in tecnicas]
        consenso = sum(cols)
        f = freq.get(n, 0) / 10.0
        gap = min((idx - visto.get(n, idx - 120)) / 60.0, 2.0)
        viz = 1.0 if (n - 1 in ult or n + 1 in ult) else 0.0
        espq = 1.0 if n in esp_quente else 0.0
        X.append(cols + [consenso / max(len(tecnicas), 1), f, gap, viz, espq, fase, premio])
        dezenas.append(n)
    return np.nan_to_num(np.array(X), nan=0.0), dezenas


def main():
    log.info("=" * 62)
    log.info("SUPER-IA — stacking que aprende com todas as tecnicas")
    log.info("=" * 62)
    try:
        from sklearn.linear_model import LogisticRegression
    except Exception:
        log.error("scikit-learn ausente — instale para a SUPER-IA.")
        return 1
    reais, chutes, tecnicas, ia_comb, acum = carregar()
    concs = sorted(set.intersection(set(reais),
                                    *[set(chutes[t]) for t in tecnicas]))
    fut = max(set().union(*[set(chutes[t]) for t in tecnicas]))
    log.info(f"{len(concs)} concursos treinaveis | {len(tecnicas)} tecnicas | alvo {fut}")

    # pre-computa freq/gap incrementais
    todos = sorted(reais)
    def freq_visto(idx_c):
        f = Counter(); v = {}
        pos = todos.index(idx_c)
        for k in range(max(0, pos - 60), pos):
            for n in reais[todos[k]]:
                f[n] += 1; v[n] = k
        return f, {n: todos.index(idx_c) - (pos - v[n]) if n in v else None for n in v} or {}

    # walk-forward
    modelo = None
    ac_super, ac_comb, ac_best = [], [], []
    med_solo = {t: np.mean([len(chutes[t][c] & reais[c]) for c in concs]) for t in tecnicas}
    best_t = max(med_solo, key=med_solo.get)
    Xs_hist, ys_hist = [], []
    for i, c in enumerate(concs):
        idx = todos.index(c)
        f = Counter(); visto = {}
        for k in range(max(0, idx - 60), idx):
            for n in reais[todos[k]]:
                f[n] += 1; visto[n] = k
        X, dez = montar_features(c, idx, todos, reais, chutes, tecnicas, acum, f, visto)
        y = np.array([1 if n in reais[c] else 0 for n in dez])
        # preve ANTES de treinar com c (walk-forward puro)
        if modelo is not None and i >= 30:
            p = modelo.predict_proba(X)[:, 1]
            top6 = {dez[j] for j in np.argsort(p)[::-1][:6]}
            ac_super.append(len(top6 & reais[c]))
            ac_comb.append(len(ia_comb.get(c, set()) & reais[c]))
            ac_best.append(len(chutes[best_t][c] & reais[c]))
        Xs_hist.append(X); ys_hist.append(y)
        # re-treina por blocos
        if i >= 29 and (i % RETREINO == 0 or modelo is None):
            Xtr = np.vstack(Xs_hist); ytr = np.concatenate(ys_hist)
            modelo = LogisticRegression(max_iter=400, C=0.5)
            modelo.fit(Xtr, ytr)

    # ================= NIVEL 2 (ideia do Doug): refina o refinado =========
    # Um segundo modelo que recebe: a probabilidade do nivel 1, o SINAL
    # POSITIVO agregado (soma dos pesos>0 das tecnicas que apontaram a
    # dezena), o ANTI-SINAL (soma dos pesos<0 — os negativos tambem
    # informam!), consenso das top-4 e das bottom-4, freq e gap. Treinado
    # walk-forward sobre as previsoes do nivel 1. "Funil estatistico".
    ac_n2 = []
    modelo2 = None
    X2_hist, y2_hist = [], []
    ac_n3 = []
    modelo3 = None
    X3_hist, y3_hist = [], []
    if modelo is not None:
        coefs = dict(zip(tecnicas, modelo.coef_[0][:len(tecnicas)]))
        top4 = sorted(coefs, key=lambda t: -coefs[t])[:4]
        bot4 = sorted(coefs, key=lambda t: coefs[t])[:4]
        m1 = LogisticRegression(max_iter=400, C=0.5)
        Xs1, ys1 = [], []
        for i, c in enumerate(concs):
            X, y = Xs_hist[i], ys_hist[i]
            if i >= 30 and (i % RETREINO == 0 or not Xs1 == []):
                pass
            if i >= 30:
                m1.fit(np.vstack(Xs_hist[:i]), np.concatenate(ys_hist[:i])) if (i % RETREINO == 0 or i == 30) else None
                p1 = m1.predict_proba(X)[:, 1]
                dez = list(range(1, 61))
                # quem apontou cada dezena (para sinal, anti-sinal e VIZINHOS)
                apontou_por = {n2: {t for t in tecnicas
                                    if X[n2 - 1][tecnicas.index(t)] > 0.5}
                               for n2 in dez}
                feats2 = []
                for j, n in enumerate(dez):
                    apontou = apontou_por[n]
                    sp = sum(coefs[t] for t in apontou if coefs[t] > 0)
                    sn = sum(coefs[t] for t in apontou if coefs[t] < 0)
                    # [FLUXO-VIZINHOS do Doug]: tecnicas (ponderadas pela
                    # confianca) apontando n-1 ou n+1 reforcam n — captura o
                    # caso "5% apontou 25, 12% apontou 26, 18% apontou 27".
                    viz_p = 0.0
                    for v in (n - 1, n + 1):
                        if 1 <= v <= 60:
                            viz_p += sum(max(coefs[t], 0) for t in apontou_por[v])
                    feats2.append([p1[j], sp, sn,
                                   sum(1 for t in top4 if t in apontou),
                                   sum(1 for t in bot4 if t in apontou),
                                   X[j][len(tecnicas) + 1], X[j][len(tecnicas) + 2],
                                   viz_p])
                X2 = np.nan_to_num(np.array(feats2), nan=0.0)
                if modelo2 is not None and i >= 60:
                    p2 = modelo2.predict_proba(X2)[:, 1]
                    top6 = {dez[k] for k in np.argsort(p2)[::-1][:6]}
                    ac_n2.append(len(top6 & reais[c]))
                    # ===== NIVEL 3 (funil sobre o funil, ideia do Doug):
                    # features derivadas SO do p2: vizinhos de p2, ranking,
                    # delta vs p1 — historico walk-forward igual.
                    rk = np.argsort(np.argsort(p2))  # rank 0..59
                    X3 = np.nan_to_num(np.array([
                        [p2[j],
                         (p2[j - 1] if j > 0 else 0) + (p2[j + 1] if j < 59 else 0),
                         rk[j] / 59.0,
                         p2[j] - p1[j],
                         X[j][len(tecnicas) + 1], X[j][len(tecnicas) + 2]]
                        for j in range(60)]), nan=0.0)
                    if modelo3 is not None and len(X3_hist) >= 30:
                        p3 = modelo3.predict_proba(X3)[:, 1]
                        top6b = {dez[k] for k in np.argsort(p3)[::-1][:6]}
                        ac_n3.append(len(top6b & reais[c]))
                    X3_hist.append(X3); y3_hist.append(y)
                    if len(X3_hist) >= 25 and (len(X3_hist) % RETREINO == 0 or modelo3 is None):
                        modelo3 = LogisticRegression(max_iter=400, C=0.5)
                        modelo3.fit(np.vstack(X3_hist), np.concatenate(y3_hist))
                X2_hist.append(X2); y2_hist.append(y)
                if len(X2_hist) >= 25 and (len(X2_hist) % RETREINO == 0 or modelo2 is None):
                    modelo2 = LogisticRegression(max_iter=400, C=0.5)
                    modelo2.fit(np.vstack(X2_hist), np.concatenate(y2_hist))

    mS = float(np.mean(ac_super)) if ac_super else 0
    mC = float(np.mean(ac_comb)) if ac_comb else 0
    mB = float(np.mean(ac_best)) if ac_best else 0
    log.info(f"SUPER-IA:      {mS:.3f}/6  ({len(ac_super)} concursos)")
    mN2 = float(np.mean(ac_n2)) if ac_n2 else 0
    log.info(f"NIVEL 2 (funil): {mN2:.3f}/6  ({len(ac_n2)} concursos)")
    mN3 = float(np.mean(ac_n3)) if ac_n3 else 0
    log.info(f"NIVEL 3 (funil^2): {mN3:.3f}/6  ({len(ac_n3)} concursos)")
    log.info(f"IA_COMBINADA:  {mC:.3f}/6   | melhor solo ({best_t}): {mB:.3f} | aleatorio 0.600")

    # chute futuro (treina com tudo)
    Xtr = np.vstack(Xs_hist); ytr = np.concatenate(ys_hist)
    modelo = LogisticRegression(max_iter=400, C=0.5).fit(Xtr, ytr)
    idx = todos.index(todos[-1]) + 1
    f = Counter(); visto = {}
    for k in range(max(0, len(todos) - 60), len(todos)):
        for n in reais[todos[k]]:
            f[n] += 1; visto[n] = k
    Xf, dez = montar_features(fut, len(todos), todos + [fut], reais, chutes,
                              tecnicas, acum, f, visto)
    pf = modelo.predict_proba(Xf)[:, 1]
    chute = sorted([dez[j] for j in np.argsort(pf)[::-1][:6]])
    log.info(f"CHUTE SUPER-IA ({fut}): {chute}")

    # ---- futuro do NIVEL 2 + PROB_POR_DEZENA (a combinacao final das %)
    p2f = None
    if modelo2 is not None:
        coefs = dict(zip(tecnicas, modelo.coef_[0][:len(tecnicas)]))
        top4 = sorted(coefs, key=lambda t: -coefs[t])[:4]
        bot4 = sorted(coefs, key=lambda t: coefs[t])[:4]
        apontou_por = {n: {t for t in tecnicas if Xf[n - 1][tecnicas.index(t)] > 0.5}
                       for n in dez}
        feats2 = []
        for j, n in enumerate(dez):
            ap = apontou_por[n]
            sp = sum(coefs[t] for t in ap if coefs[t] > 0)
            sn = sum(coefs[t] for t in ap if coefs[t] < 0)
            viz_p = sum(sum(max(coefs[t], 0) for t in apontou_por[v])
                        for v in (n - 1, n + 1) if 1 <= v <= 60)
            feats2.append([pf[j], sp, sn,
                           sum(1 for t in top4 if t in ap),
                           sum(1 for t in bot4 if t in ap),
                           Xf[j][len(tecnicas) + 1], Xf[j][len(tecnicas) + 2], viz_p])
        X2f = np.nan_to_num(np.array(feats2), nan=0.0)
        p2f = modelo2.predict_proba(X2f)[:, 1]
        chute_n2 = sorted([dez[j] for j in np.argsort(p2f)[::-1][:6]])
        log.info(f"CHUTE NIVEL 2 ({fut}): {chute_n2}")
    else:
        chute_n2 = chute
    # futuro do NIVEL 3 (sobre o p2 do futuro)
    p3f = None
    if p2f is not None and modelo3 is not None:
        rk = np.argsort(np.argsort(p2f))
        X3f = np.nan_to_num(np.array([
            [p2f[j],
             (p2f[j - 1] if j > 0 else 0) + (p2f[j + 1] if j < 59 else 0),
             rk[j] / 59.0,
             p2f[j] - pf[j],
             Xf[j][len(tecnicas) + 1], Xf[j][len(tecnicas) + 2]]
            for j in range(60)]), nan=0.0)
        p3f = modelo3.predict_proba(X3f)[:, 1]
        chute_n3 = sorted([dez[j] for j in np.argsort(p3f)[::-1][:6]])
        log.info(f"CHUTE NIVEL 3 ({fut}): {chute_n3}")
    else:
        chute_n3 = chute_n2

    # pesos: em quem ela aprendeu a confiar
    pesos = sorted(zip(tecnicas, modelo.coef_[0][:len(tecnicas)]),
                   key=lambda kv: -kv[1])
    log.info("Pesos aprendidos (top-6): " +
             ", ".join(f"{t}={w:+.2f}" for t, w in pesos[:6]))

    # grava
    df_out = pd.DataFrame([{"concurso_alvo": fut,
                            **{f"n{i+1}": chute[i] for i in range(6)},
                            "media_bt_/6": round(mS, 4),
                            "ia_combinada": round(mC, 4),
                            "melhor_solo": f"{best_t}={mB:.3f}",
                            "nivel2_funil": round(mN2, 4),
                            "nivel3_funil": round(mN3, 4),
                            **{f"n2_{i+1}": chute_n2[i] for i in range(6)},
                            **{f"n3_{i+1}": chute_n3[i] for i in range(6)},
                            "n_backtest": len(ac_super)}])
    df_pesos = pd.DataFrame([{"tecnica": t, "peso": round(float(w), 4)} for t, w in pesos])
    # PAINEL DE CONFIANCA — traducao dos pesos em % clara (pedido do Doug):
    # base: qualquer dezena tem 10% (6/60). O peso vira multiplicador e^w.
    med_bt = {t: np.mean([len(chutes[t][c] & reais[c]) for c in concs]) for t in tecnicas}
    painel = []
    for t, w in pesos:
        mult = float(np.exp(w))
        p_sozinha = 0.10 * mult / (0.90 + 0.10 * mult)  # ajuste logistico correto
        painel.append({
            "tecnica": t,
            "confianca_aprendida(peso)": round(float(w), 3),
            "multiplicador_de_chance": round(mult, 3),
            "chance_dezena_se_ela_aponta_%": round(100 * p_sozinha, 2),
            "chance_base_%": 10.0,
            "acertos_medios_/6_backtest": round(float(med_bt[t]), 3),
            "vs_aleatorio_%": round(100 * (med_bt[t] - 0.6) / 0.6, 1),
            "leitura": ("CONFIAVEL" if w > 0.08 else
                        "neutra" if w > -0.05 else
                        "redundante/anti-sinal"),
        })
    df_painel = pd.DataFrame(painel)
    # PROB_POR_DEZENA — a COMBINACAO FINAL das porcentagens, dezena a dezena
    coefs_f = dict(zip(tecnicas, modelo.coef_[0][:len(tecnicas)]))
    linhas_pd = []
    for j, n in enumerate(dez):
        aponta = [t for t in tecnicas if Xf[j][tecnicas.index(t)] > 0.5]
        linhas_pd.append({
            "dezena": n,
            "p_nivel1_%": round(100 * float(pf[j]), 2),
            "p_nivel2_%": round(100 * float(p2f[j]), 2) if p2f is not None else None,
            "p_nivel3_%": round(100 * float(p3f[j]), 2) if p3f is not None else None,
            "qtd_tecnicas_apontam": len(aponta),
            "soma_pesos_positivos": round(sum(max(coefs_f[t], 0) for t in aponta), 3),
            "tecnicas_que_apontam": ", ".join(aponta) if aponta else "-",
        })
    chave = ("p_nivel3_%" if p3f is not None else
             "p_nivel2_%" if p2f is not None else "p_nivel1_%")
    df_prob = (pd.DataFrame(linhas_pd)
               .sort_values(chave, ascending=False).reset_index(drop=True))
    df_prob.insert(0, "ranking", range(1, 61))
    for arq in (CHUTES, RESULT_X):
        try:
            if os.path.exists(arq):
                with pd.ExcelWriter(arq, engine="openpyxl", mode="a",
                                    if_sheet_exists="replace") as w:
                    df_out.to_excel(w, sheet_name="SUPER_IA", index=False)
                    df_pesos.to_excel(w, sheet_name="SUPER_IA_PESOS", index=False)
                    df_painel.to_excel(w, sheet_name="PAINEL_CONFIANCA", index=False)
                    df_prob.to_excel(w, sheet_name="PROB_POR_DEZENA", index=False)
        except Exception as e:
            log.warning(f"{os.path.basename(arq)}: {e}")
    try:
        import shutil
        shutil.copy2(CHUTES, os.path.join(RES, "CHUTES_MEGA_SENA.xlsx"))
    except Exception:
        pass
    md = ["# SUPER-IA — stacking sobre todas as tecnicas",
          f"\n**Gerado:** {datetime.datetime.now():%Y-%m-%d %H:%M} | alvo {fut}",
          f"\n| Modelo | Acertos/6 (walk-forward, n={len(ac_super)}) |", "|---|---|",
          f"| SUPER-IA (stacking) | **{mS:.3f}** |",
          f"| IA_COMBINADA (voto) | {mC:.3f} |",
          f"| Melhor solo ({best_t}) | {mB:.3f} |",
          "| Aleatorio 1 jogo | 0.600 |",
          f"\n**Chute p/ {fut}:** {', '.join(f'{n:02d}' for n in chute)}",
          "\n**Em quem ela aprendeu a confiar (pesos):**"]
    for t, w in pesos:
        md.append(f"- {t}: {w:+.3f}")
    md.append("\n> Honestidade: o stacking so vale se BATER a IA_COMBINADA e o melhor solo "
              "de forma consistente conforme os dados crescem. Compare a cada rodada.")
    with open(os.path.join(RES, "relatorio_super_ia.md"), "w", encoding="utf-8") as f2:
        f2.write("\n".join(md))
    log.info("CONCLUIDO — abas SUPER_IA / SUPER_IA_PESOS gravadas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
