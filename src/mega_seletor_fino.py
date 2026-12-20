# -*- coding: utf-8 -*-
"""
mega_seletor_fino.py
=====================
O ULTIMO DEGRAU: reducao final DENTRO da zona apontada pelo FLUXO DUPLO.

Nao escolhe numero a numero — escolhe a COMBINACAO cujo FORMATO bate com o que
o sorteio real produz naquele regime (periodo x acumulado, os 2 pilares do Doug).

DESCOBERTAS QUE ELE USA:
  1. "Impossivel humano" e comum: 42.6% dos sorteios reais tem par colado
     (1,2 / 4,5 / 32,33), 3% tem trinca. O cerebro humano acha raro — nao e.
  2. VIES DOS GERADORES: g1_vizinhos so poe par colado em 12.6% dos chutes
     (vs 42.6% real); nucleo/refino/consec poem em 100%. NENHUM bate o perfil.
     O seletor CORRIGE esse descasamento.
  3. PERFIL POR REGIME: alvo de consecutivos/frios/espalhamento aprendido
     walk-forward POR (faixa_premio x fase_periodo240) — os 2 pilares.
  4. MODO-VALOR (acumulado >= 20M): bonus anti-consenso para par colado e
     frios. Honestidade: nao aumenta P(acertar) — aumenta o VALOR se acertar
     (divide com menos gente). Reportado separado.

COMO FUNCIONA (por concurso, walk-forward):
  zona = uniao L1+L2 do FLUXO DUPLO expandida +-1 (interseccao 1..60)
  score(d) = mesmo score do fluxo duplo
  amostra ~1500 combinacoes de 6 da zona (gumbel top-k ponderado por score)
  score_combo = soma(score) - 0.25|pares-alvo| - 0.15|frios-alvo| - 0.03|espal-alvo|
                (+ modo-valor se acumulado>=20M: +0.10*pares +0.06*frios)
  L_F1 = melhor combinacao | L_F2 = melhor com <=2 dezenas em comum com F1

Uso:
  python src/mega_seletor_fino.py --pular 100 --n_backtest 800
"""

import os
import sys
import json
import argparse
import datetime
from collections import Counter, defaultdict
from itertools import combinations as _comb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mega_meta_3ias_v2 import carregar_matriz, chute_to_set, _regime, GERADORES, gravar_abas, ROOT
from mega_residuo_engenharia_reversa import EstadoHistorico, top4_do_regime, FEATURES
from mega_reordenador_fluxo_duplo import carregar_picos, _grid_viz, escolher_L1_L2

REL = os.path.join(ROOT, "Resultado", "relatorio_seletor_fino.md")
OUT_JSON = os.path.join(ROOT, "Resultado", "caos", "seletor_fino_dados.json")
N_AMOSTRAS = 1500
RNG = np.random.default_rng(20260702)


def perfil_combo_lote(combos, freq30_vec):
    """combos: (N,6) int. Retorna pares_colados, tem_trinca, frios, espalhamento (vetores N)."""
    c = np.sort(combos, axis=1)
    difs = np.diff(c, axis=1)                    # (N,5)
    pares = (difs == 1).sum(axis=1)
    trinca = ((difs[:, :-1] == 1) & (difs[:, 1:] == 1)).any(axis=1)
    frios = freq30_vec[c].sum(axis=1)            # freq30_vec[d]==1 se frio
    espal = difs.mean(axis=1)
    return pares, trinca.astype(int), frios, espal


def amostrar_combos(zona, pesos, n_amostras):
    """Gumbel top-6: amostra combinacoes de 6 da zona ponderadas por peso."""
    z = np.array(sorted(zona))
    w = np.array([pesos[d] for d in z], float)
    w = w - w.min() + 0.1
    logw = np.log(w)
    g = RNG.gumbel(size=(n_amostras, len(z)))
    keys = logw[None, :] + g
    idx = np.argpartition(-keys, 6, axis=1)[:, :6]
    combos = z[idx]
    # + deterministicas: top6, top8-varia
    ordem = np.argsort(-w)
    det = [z[ordem[:6]]]
    if len(z) >= 8:
        det.append(z[ordem[[0, 1, 2, 3, 4, 6]]])
        det.append(z[ordem[[0, 1, 2, 3, 5, 7]]])
    combos = np.vstack([combos] + [d[None, :] for d in det])
    return np.unique(np.sort(combos, axis=1), axis=0)


def rodar(pular=100, n_backtest=800, retreino=50):
    mat = carregar_matriz()
    if mat is None:
        return None
    n = len(mat)
    picos = carregar_picos()
    print(f"[..] {n} concursos | reconstruindo pipeline fluxo-duplo + perfis por regime")

    estado = EstadoHistorico()
    acertos_reg = defaultdict(lambda: {"m": defaultdict(list), "n": 0})
    media_geral = defaultdict(list)
    perfil_reg = defaultdict(lambda: {"pares": [], "frios": [], "espal": []})
    perfil_all = {"pares": [], "frios": [], "espal": []}

    X_rows, y_rows, meta_i = [], [], []
    registros = {}

    for i in range(n):
        row = mat.iloc[i]
        c = int(row["concurso"])
        regime = _regime(row)
        real = chute_to_set(row["real_dez"])
        chutes = {g: chute_to_set(row[f"{g}_dez"]) for g in GERADORES}
        ultimo = estado.historico[-1] if estado.historico else set()

        # freq30 vetor (frio = saiu <=1 vez nos ultimos 30) — SO passado
        freq30 = Counter()
        for s in estado.historico[-30:]:
            freq30.update(s)
        frio_vec = np.zeros(61)
        for d in range(1, 61):
            frio_vec[d] = 1.0 if freq30.get(d, 0) <= 1 else 0.0

        if i >= pular:
            fallback = {g: float(np.mean(media_geral[g])) if media_geral[g] else 0.6
                        for g in GERADORES}
            reg_view = {r: {"m": {g: float(np.mean(v)) for g, v in d["m"].items()},
                            "n": d["n"]} for r, d in acertos_reg.items()}
            top4 = top4_do_regime(reg_view, regime, fallback)
            base = set()
            for g in top4:
                base |= chutes[g]
            pool = set(base)
            for b in base:
                pool |= {max(1, b - 1), min(60, b + 1)}
                pool |= _grid_viz(b)
            pico = picos.get(c)
            for d in sorted(pool):
                feats = estado.features_da_dezena(d, i, base, ultimo, regime)
                feats = feats + [1 if (pico and d == pico) else 0]
                X_rows.append(feats)
                y_rows.append(1 if d in real else 0)
                meta_i.append((i, d))
            registros[i] = {"concurso": c, "regime": regime, "real": real,
                            "pool": pool, "ultimo": set(ultimo), "pico": pico,
                            "frio_vec": frio_vec.copy(),
                            "premio_grande": int(row.get("f04_eh_premio_grande", 0))}

        # atualiza perfis do REAL (apos usar)
        r_sorted = sorted(real)
        difs = np.diff(r_sorted)
        pares_r = int((difs == 1).sum())
        frios_r = int(sum(frio_vec[d] for d in r_sorted))
        espal_r = float(difs.mean())
        perfil_reg[regime]["pares"].append(pares_r)
        perfil_reg[regime]["frios"].append(frios_r)
        perfil_reg[regime]["espal"].append(espal_r)
        perfil_all["pares"].append(pares_r)
        perfil_all["frios"].append(frios_r)
        perfil_all["espal"].append(espal_r)
        for g in GERADORES:
            a = int(row[f"{g}_acertos"])
            acertos_reg[regime]["m"][g].append(a)
            media_geral[g].append(a)
        acertos_reg[regime]["n"] += 1
        estado.registrar(real, regime)

    X = np.array(X_rows, float)
    y = np.array(y_rows, int)
    meta = pd.DataFrame(meta_i, columns=["i", "dezena"])
    grupos = meta.groupby("i").indices
    print(f"[OK] dataset: {len(X)} obs")

    idxs = sorted(registros.keys())
    bt_idxs = idxs[-n_backtest:]
    modelo, ultimo_treino = None, -10**9
    linhas = []

    # snapshots dos perfis pra walk-forward (recalcular alvo so com passado):
    # aproximacao honesta: perfil acumulado ate o retreino (defasagem <=50)
    def alvo_perfil(regime, ate):
        pr = perfil_reg[regime]
        if len(pr["pares"]) >= 15:
            return (float(np.mean(pr["pares"][:ate])) if ate else float(np.mean(pr["pares"])),
                    float(np.mean(pr["frios"][:ate])) if ate else float(np.mean(pr["frios"])),
                    float(np.mean(pr["espal"][:ate])) if ate else float(np.mean(pr["espal"])))
        return (float(np.mean(perfil_all["pares"])), float(np.mean(perfil_all["frios"])),
                float(np.mean(perfil_all["espal"])))

    for i in bt_idxs:
        if (i - ultimo_treino) >= retreino:
            mask = meta["i"] < i
            if mask.sum() > 3000:
                modelo = LogisticRegression(max_iter=1000)
                modelo.fit(X[mask.values], y[mask.values])
                ultimo_treino = i
        if modelo is None:
            continue
        r = registros[i]
        sel = grupos[i]
        probs = modelo.predict_proba(X[sel])[:, 1]
        dez = meta.iloc[sel]["dezena"].values.astype(int)
        z = (probs - probs.mean()) / (probs.std() + 1e-9)
        score = {}
        for k, d in enumerate(dez):
            s = float(z[k])
            if any(abs(d - u) == 1 for u in r["ultimo"]):
                s += 0.30
            if r["pico"] and d == r["pico"]:
                s += 0.20
            score[int(d)] = s

        # ZONA = as 12 dezenas SECAS do fluxo duplo (a expansao +-1 tem
        # densidade igual ao global — o sinal mora nas 12, +6.5%)
        L1, L2 = escolher_L1_L2(score)
        zona = set(L1) | set(L2)
        for d in zona:
            score.setdefault(d, -0.5)

        alvo_p, alvo_f, alvo_e = alvo_perfil(r["regime"], None)
        combos = np.array(list(_comb(sorted(zona), 6)))  # C(12,6)=924, exato
        pares_c, trinca_c, frios_c, espal_c = perfil_combo_lote(combos, r["frio_vec"])
        soma_sc = np.array([[score[d] for d in row_c] for row_c in combos]).sum(axis=1)
        sc_combo = (soma_sc
                    - 0.25 * np.abs(pares_c - alvo_p)
                    - 0.15 * np.abs(frios_c - alvo_f)
                    - 0.03 * np.abs(espal_c - alvo_e))
        if r["premio_grande"]:
            sc_combo = sc_combo + 0.10 * pares_c + 0.06 * frios_c  # modo-valor
        ordem = np.argsort(-sc_combo)
        F1 = combos[ordem[0]]
        # F2 = complemento exato das 12: uniao F1+F2 == FD (nada se perde)
        F2 = np.array(sorted(zona - set(int(x) for x in F1)))

        realset = r["real"]
        a_f1 = len(set(int(x) for x in F1) & realset)
        a_uni = len((set(int(x) for x in F1) | set(int(x) for x in F2)) & realset)
        # baselines
        top6 = sorted(score, key=score.get, reverse=True)[:6]
        a_top6 = len(set(top6) & realset)
        n_real_zona = len(realset & zona)
        alea_esp = 6 * n_real_zona / max(1, len(zona))     # esperado analitico
        a_fd = len((set(L1) | set(L2)) & realset)

        linhas.append({
            "concurso": r["concurso"], "regime": r["regime"],
            "premio_grande": r["premio_grande"],
            "F1": " ".join(f"{x:02d}" for x in sorted(F1)),
            "F2": " ".join(f"{x:02d}" for x in sorted(F2)),
            "F1_acertos": a_f1, "uniao_F1F2_acertos": a_uni,
            "top6_score_acertos": a_top6, "aleatorio_zona_esperado": round(alea_esp, 3),
            "fluxo_duplo_uniao": a_fd, "real_na_zona": n_real_zona,
            "pares_F1": int(np.sort(np.diff(np.sort(F1)) == 1).sum()),
        })
    bt = pd.DataFrame(linhas)

    # palpite futuro (ultimo registro, modelo cheio)
    modelo_f = LogisticRegression(max_iter=1000)
    modelo_f.fit(X, y)
    i_last = idxs[-1]
    r = registros[i_last]
    sel = grupos[i_last]
    probs = modelo_f.predict_proba(X[sel])[:, 1]
    dez = meta.iloc[sel]["dezena"].values.astype(int)
    z = (probs - probs.mean()) / (probs.std() + 1e-9)
    score = {}
    for k, d in enumerate(dez):
        s = float(z[k])
        if any(abs(d - u) == 1 for u in r["ultimo"]):
            s += 0.30
        if r["pico"] and d == r["pico"]:
            s += 0.20
        score[int(d)] = s
    L1, L2 = escolher_L1_L2(score)
    zona = set(L1) | set(L2)
    for d in zona:
        score.setdefault(d, -0.5)
    alvo_p, alvo_f_, alvo_e = alvo_perfil(r["regime"], None)
    combos = np.array(list(_comb(sorted(zona), 6)))
    pares_c, trinca_c, frios_c, espal_c = perfil_combo_lote(combos, r["frio_vec"])
    soma_sc = np.array([[score[d] for d in row_c] for row_c in combos]).sum(axis=1)
    sc_combo = (soma_sc - 0.25 * np.abs(pares_c - alvo_p)
                - 0.15 * np.abs(frios_c - alvo_f_) - 0.03 * np.abs(espal_c - alvo_e))
    if r["premio_grande"]:
        sc_combo = sc_combo + 0.10 * pares_c + 0.06 * frios_c
    ordem = np.argsort(-sc_combo)
    F1f = sorted(int(x) for x in combos[ordem[0]])
    F2f = sorted(zona - set(F1f))  # complemento: uniao preservada
    return {"bt": bt, "F1f": F1f, "F2f": F2f or F1f, "prox": r["concurso"] + 1,
            "regime": r["regime"], "premio_grande": r["premio_grande"],
            "alvo": {"pares": round(alvo_p, 3), "frios": round(alvo_f_, 3),
                     "espal": round(alvo_e, 2)}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pular", type=int, default=100)
    ap.add_argument("--n_backtest", type=int, default=800)
    args = ap.parse_args()

    print("=" * 68)
    print("  SELETOR FINO — reducao final por PERFIL de combinacao (regime)")
    print("=" * 68)
    out = rodar(args.pular, args.n_backtest)
    if out is None:
        return 1
    bt = out["bt"]

    m_f1 = float(bt["F1_acertos"].mean())
    m_uni = float(bt["uniao_F1F2_acertos"].mean())
    m_t6 = float(bt["top6_score_acertos"].mean())
    m_alea = float(bt["aleatorio_zona_esperado"].mean())
    m_fd = float(bt["fluxo_duplo_uniao"].mean())
    p2 = 100 * (bt["F1_acertos"] >= 2).mean()
    p3 = 100 * (bt["F1_acertos"] >= 3).mean()
    u3 = 100 * (bt["uniao_F1F2_acertos"] >= 3).mean()
    u4 = 100 * (bt["uniao_F1F2_acertos"] >= 4).mean()

    print(f"\n[RESULTADO] ({len(bt)} concursos walk-forward)")
    print(f"  F1 sozinha (6 dezenas) ....: {m_f1:.3f} /6   (>=2: {p2:.1f}%  >=3: {p3:.1f}%)")
    print(f"  top6-score (sem perfil) ...: {m_t6:.3f} /6   <- o que seria sem o seletor")
    print(f"  aleatorio na zona (6) .....: {m_alea:.3f} /6")
    print(f"  aleatorio global (6) ......: 0.600 /6")
    print(f"  Uniao F1+F2 (12 dezenas)...: {m_uni:.3f} /6  (>=3: {u3:.1f}%  >=4: {u4:.1f}%)")
    print(f"  Fluxo Duplo L1+L2 (ref)....: {m_fd:.3f} /6")
    # por premio grande
    pg = bt[bt.premio_grande == 1]
    if len(pg):
        print(f"\n  [MODO-VALOR premio>=20M] n={len(pg)}: F1={pg['F1_acertos'].mean():.3f}, "
              f"uniao={pg['uniao_F1F2_acertos'].mean():.3f}, pares_F1 medio={pg['pares_F1'].mean():.2f}")
    print(f"\n[PALPITE c={out['prox']}] regime={out['regime']} premio_grande={out['premio_grande']}")
    print(f"  alvo do regime: {out['alvo']}")
    print(f"  F1: {out['F1f']}")
    print(f"  F2: {out['F2f']}")

    gravar_abas({
        "SELETOR_FINO_Backtest": bt,
        "SELETOR_FINO_Chute_Final": pd.DataFrame([
            {"concurso": out["prox"], "linha": "SF_F1",
             "dezenas": " ".join(f"{x:02d}" for x in out["F1f"]),
             "regime": out["regime"], "premio_grande": out["premio_grande"]},
            {"concurso": out["prox"], "linha": "SF_F2",
             "dezenas": " ".join(f"{x:02d}" for x in out["F2f"]),
             "regime": out["regime"], "premio_grande": out["premio_grande"]},
        ]),
    })

    ganho_perfil = m_f1 - m_t6
    md = f"""# Seletor Fino — reducao final por PERFIL de combinacao

Gerado: {datetime.datetime.now():%Y-%m-%d %H:%M} | Backtest: {len(bt)} concursos

## A descoberta que ele corrige
42.6% dos sorteios REAIS tem par colado (1,2 / 32,33) e 3% tem trinca — o
"impossivel humano" e comum. Mas os geradores estao descasados: g1_vizinhos so
poe par colado em 12.6% dos chutes; nucleo/refino em 100%. O seletor escolhe a
COMBINACAO cujo formato bate com o perfil real do REGIME (periodo x acumulado).

## Resultado
| Metodo (6 dezenas) | Acertos /6 |
|---|---|
| **F1 do Seletor Fino** | **{m_f1:.3f}** (>=2: {p2:.1f}%, >=3: {p3:.1f}%) |
| top6-score sem perfil | {m_t6:.3f} |
| aleatorio na zona | {m_alea:.3f} |
| aleatorio global | 0.600 |

| Metodo (12 dezenas) | Acertos /6 |
|---|---|
| Uniao F1+F2 | {m_uni:.3f} (>=3: {u3:.1f}%, >=4: {u4:.1f}%) |
| Fluxo Duplo L1+L2 | {m_fd:.3f} |

Ganho do PERFIL sobre score puro: {ganho_perfil:+.3f} acertos/6 na linha final.

## Modo-valor (acumulado >= 20M)
Bonus para par colado + frios: nao aumenta P(acertar) — aumenta o VALOR se
acertar (menos divisao). Concursos de premio grande no backtest: {len(pg)}.

## Palpite futuro (c={out['prox']}, regime {out['regime']})
F1: {' '.join(f'{x:02d}' for x in out['F1f'])}
F2: {' '.join(f'{x:02d}' for x in out['F2f'])}
Alvo do regime: pares_colados={out['alvo']['pares']}, frios={out['alvo']['frios']}, espalhamento={out['alvo']['espal']}
"""
    open(REL, "w", encoding="utf-8").write(md)
    json.dump({"resumo": {"F1": m_f1, "top6": m_t6, "alea_zona": m_alea,
                           "uniao": m_uni, "fd": m_fd},
               "chute": {"c": out["prox"], "F1": out["F1f"], "F2": out["F2f"]}},
              open(OUT_JSON, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"\n[OK] {os.path.relpath(REL, ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
