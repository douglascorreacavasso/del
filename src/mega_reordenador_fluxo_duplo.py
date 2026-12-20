# -*- coding: utf-8 -*-
"""
mega_reordenador_fluxo_duplo.py
================================
O REORDENADOR NOVO — nascido da caca de padroes. DNA diferente dos anteriores:

DESCOBERTAS QUE ELE USA:
  1. Fluxo dos errados (+5.3%): faltantes moram PERTO do chute-base
     (formula do residuo — dist linear e grid negativas fortes)
  2. Fluxo dos certos (+4.8%): vizinhos +-1 do ultimo sorteio
  3. Pico das Ondulacoes (+4.8% rel): o Pico_Previsto_Antes da tua propria
     MegaFormula acerta 10.48% vs 10% base em 2928 concursos
  4. ESCADA PLANA (descoberta negativa que vale ouro): consenso entre
     geradores NAO aumenta taxa (5 votos = 0 votos = ~10%). Entao este
     reordenador da ZERO peso a votos — so cobertura importa.

COMO REORDENA (cirurgico, sem diluir):
  POOL = chute-base (top-4 do regime) + vizinhos +-1 + vizinhos de grid
  SCORE(d) = z(P_residuo) + 0.30*eh_vizinho_ultimo + 0.20*eh_pico_ondulacao
             (SEM termo de consenso — a escada e plana)
  L1 = 6 melhores do pool COM trava de espalhamento (max 2 por zona de 15)
  L2 = 6 seguintes com ANTI-OVERLAP de vizinhanca: cada dezena de L2 deve
       cobrir regiao +-1 que L1 ainda nao cobre (maximiza zona coberta)

METRICAS (as 2 que importam):
  - uniao_acertos: acertos secos da uniao L1+L2
  - acerto_zona: reais cobertos pela uniao OU a +-1 dela (a metrica do Doug:
    o sinal e de ZONA, nao de ponto)

Uso:
  python src/mega_reordenador_fluxo_duplo.py --pular 100 --n_backtest 800
"""

import os
import sys
import json
import argparse
import datetime
from collections import Counter, defaultdict
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mega_meta_3ias_v2 import carregar_matriz, chute_to_set, _regime, GERADORES, gravar_abas, ROOT
from mega_residuo_engenharia_reversa import EstadoHistorico, top4_do_regime, FEATURES

CHUTES_XLSX = os.path.join(ROOT, "Resultado", "CHUTES_MEGA_SENA.xlsx")
REL = os.path.join(ROOT, "Resultado", "relatorio_reordenador_fluxo_duplo.md")
OUT_JSON = os.path.join(ROOT, "Resultado", "caos", "reordenador_dados.json")

ZONAS = [(1, 15), (16, 30), (31, 45), (46, 60)]


def _zona_de(n):
    for i, (a, b) in enumerate(ZONAS):
        if a <= n <= b:
            return i
    return 3


def _grid_viz(n):
    """vizinhos na matriz 6x10: lateral +-1 e vertical +-10."""
    out = set()
    for d in (-1, +1, -10, +10):
        v = n + d
        if 1 <= v <= 60:
            # lateral nao pode cruzar borda de linha
            if abs(d) == 1 and (n - 1) // 10 != (v - 1) // 10:
                continue
            out.add(v)
    return out


def carregar_picos():
    """concurso -> pico previsto antes (Ondulacoes)."""
    try:
        d = pd.read_excel(CHUTES_XLSX, sheet_name="MegaFrm_Ondulacoes_Historico")
        d = d.dropna(subset=["Pico_Previsto_Antes"])
        return {int(r["Concurso"]): int(r["Pico_Previsto_Antes"]) for _, r in d.iterrows()}
    except Exception:
        return {}


def escolher_L1_L2(pool_scores, n_por_zona_max=2):
    """L1: top-6 com trava de zona. L2: 6 seguintes com anti-overlap +-1."""
    rank = sorted(pool_scores.items(), key=lambda kv: kv[1], reverse=True)
    L1, conta_zona = [], Counter()
    for d, s in rank:
        z = _zona_de(d)
        if conta_zona[z] >= n_por_zona_max:
            continue
        L1.append(d)
        conta_zona[z] += 1
        if len(L1) == 6:
            break
    if len(L1) < 6:  # completa sem trava
        for d, s in rank:
            if d not in L1:
                L1.append(d)
                if len(L1) == 6:
                    break
    cobertura = set()
    for d in L1:
        cobertura |= {d - 1, d, d + 1}
    L2 = []
    for d, s in rank:
        if d in L1:
            continue
        alcance = {d - 1, d, d + 1}
        if alcance & cobertura and len(L2) < 4:
            # nas 4 primeiras vagas exige cobrir zona NOVA; nas 2 ultimas relaxa
            continue
        L2.append(d)
        cobertura |= alcance
        if len(L2) == 6:
            break
    if len(L2) < 6:
        for d, s in rank:
            if d not in L1 and d not in L2:
                L2.append(d)
                if len(L2) == 6:
                    break
    return sorted(L1), sorted(L2)


def rodar(pular=100, n_backtest=800, retreino=50):
    mat = carregar_matriz()
    if mat is None:
        return None
    n = len(mat)
    picos = carregar_picos()
    print(f"[..] {n} concursos | picos de ondulacao: {len(picos)}")

    estado = EstadoHistorico()
    acertos_reg = defaultdict(lambda: {"m": defaultdict(list), "n": 0})
    media_geral = defaultdict(list)

    X_rows, y_rows, meta_i = [], [], []
    registros = {}

    # passo 1: dataset do residuo (pool cirurgico) — walk-forward
    for i in range(n):
        row = mat.iloc[i]
        c = int(row["concurso"])
        regime = _regime(row)
        real = chute_to_set(row["real_dez"])
        chutes = {g: chute_to_set(row[f"{g}_dez"]) for g in GERADORES}
        ultimo = estado.historico[-1] if estado.historico else set()

        if i >= pular:
            fallback = {g: float(np.mean(media_geral[g])) if media_geral[g] else 0.6
                        for g in GERADORES}
            reg_view = {r: {"m": {g: float(np.mean(v)) for g, v in d["m"].items()},
                            "n": d["n"]} for r, d in acertos_reg.items()}
            top4 = top4_do_regime(reg_view, regime, fallback)
            base = set()
            for g in top4:
                base |= chutes[g]
            # POOL cirurgico: base + vizinhos lineares + vizinhos grid
            pool = set(base)
            for b in base:
                pool |= {max(1, b - 1), min(60, b + 1)}
                pool |= _grid_viz(b)
            pico = picos.get(c)
            # observacoes: TODAS as dezenas do pool (cobertas ou nao — o alvo
            # agora e "esta no real", nao so residuo, pq reordenamos o pool todo)
            for d in sorted(pool):
                feats = estado.features_da_dezena(d, i, base, ultimo, regime)
                feats = feats + [1 if (pico and d == pico) else 0]
                X_rows.append(feats)
                y_rows.append(1 if d in real else 0)
                meta_i.append((i, d))
            registros[i] = {"concurso": c, "regime": regime, "real": real,
                            "pool": pool, "base": base, "ultimo": set(ultimo),
                            "pico": pico}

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
    print(f"[OK] dataset pool: {len(X)} obs | positivos {y.mean()*100:.1f}%")

    # passo 2: backtest walk-forward
    idxs = sorted(registros.keys())
    ini = max(pular + 100, len(idxs) - n_backtest)
    bt_idxs = idxs[ini - pular:] if ini - pular < len(idxs) else idxs[-n_backtest:]

    modelo, ultimo_treino = None, -10**9
    linhas_bt = []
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
        dez = meta.iloc[sel]["dezena"].values
        # score = z(prob) + boosts dos 2 fluxos + pico
        z = (probs - probs.mean()) / (probs.std() + 1e-9)
        score = {}
        for k, d in enumerate(dez):
            d = int(d)
            s = float(z[k])
            if any(abs(d - u) == 1 for u in r["ultimo"]):
                s += 0.30
            if r["pico"] and d == r["pico"]:
                s += 0.20
            score[d] = s
        L1, L2 = escolher_L1_L2(score)
        uni = set(L1) | set(L2)
        acertos_uni = len(uni & r["real"])
        # metrica de ZONA: real coberto pela uniao ou a +-1 dela
        alcance = set()
        for d in uni:
            alcance |= {d - 1, d, d + 1}
        zona_cobre = len(r["real"] & alcance)
        # baselines
        row = mat.iloc[i]
        b_top2 = chute_to_set(row["g8_caos_dez"]) | chute_to_set(row["g1_vizinhos_dez"])
        b_ac = len(b_top2 & r["real"])
        b_alc = set()
        for d in b_top2:
            b_alc |= {d - 1, d, d + 1}
        b_zona = len(r["real"] & b_alc)
        linhas_bt.append({
            "concurso": r["concurso"], "regime": r["regime"],
            "L1": " ".join(f"{x:02d}" for x in L1),
            "L2": " ".join(f"{x:02d}" for x in L2),
            "uniao_acertos": acertos_uni, "zona_cobre": zona_cobre,
            "base_top2_acertos": b_ac, "base_top2_zona": b_zona,
        })
    bt = pd.DataFrame(linhas_bt)

    # passo 3: modelo final + palpite futuro
    modelo_f = LogisticRegression(max_iter=1000)
    modelo_f.fit(X, y)
    i_last = idxs[-1]
    r = registros[i_last]
    sel = grupos[i_last]
    probs = modelo_f.predict_proba(X[sel])[:, 1]
    dez = meta.iloc[sel]["dezena"].values
    zz = (probs - probs.mean()) / (probs.std() + 1e-9)
    score = {}
    for k, d in enumerate(dez):
        d = int(d)
        s = float(zz[k])
        if any(abs(d - u) == 1 for u in r["ultimo"]):
            s += 0.30
        if r["pico"] and d == r["pico"]:
            s += 0.20
        score[d] = s
    L1f, L2f = escolher_L1_L2(score)
    coefs = dict(zip(FEATURES + ["eh_pico_ondulacao"], modelo_f.coef_[0].round(4)))

    return {"bt": bt, "L1f": L1f, "L2f": L2f, "prox": r["concurso"] + 1,
            "regime": r["regime"], "coefs": coefs,
            "intercepto": round(float(modelo_f.intercept_[0]), 4)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pular", type=int, default=100)
    ap.add_argument("--n_backtest", type=int, default=800)
    args = ap.parse_args()

    print("=" * 68)
    print("  REORDENADOR FLUXO DUPLO — 3 sinais, zero consenso, max cobertura")
    print("=" * 68)
    out = rodar(args.pular, args.n_backtest)
    if out is None:
        return 1
    bt = out["bt"]

    m_uni = float(bt["uniao_acertos"].mean())
    m_zona = float(bt["zona_cobre"].mean())
    b_uni = float(bt["base_top2_acertos"].mean())
    b_zona = float(bt["base_top2_zona"].mean())
    p3 = 100 * (bt["uniao_acertos"] >= 3).mean()
    p4 = 100 * (bt["uniao_acertos"] >= 4).mean()
    z3 = 100 * (bt["zona_cobre"] >= 3).mean()
    z4 = 100 * (bt["zona_cobre"] >= 4).mean()
    z5 = 100 * (bt["zona_cobre"] >= 5).mean()

    print(f"\n[RESULTADO] ({len(bt)} concursos walk-forward)")
    print(f"  ACERTO SECO  uniao L1+L2 : {m_uni:.3f} /6   (>=3: {p3:.1f}%  >=4: {p4:.1f}%)")
    print(f"               baseline top2: {b_uni:.3f} /6   | aleatorio 2 jogos: 1.200")
    print(f"  ZONA (+-1)   uniao L1+L2 : {m_zona:.3f} /6  (>=3: {z3:.1f}%  >=4: {z4:.1f}%  >=5: {z5:.1f}%)")
    print(f"               baseline top2: {b_zona:.3f} /6")
    ganho_seco = m_uni - b_uni
    ganho_zona = m_zona - b_zona
    print(f"\n  GANHO seco: {ganho_seco:+.3f} | GANHO zona: {ganho_zona:+.3f}")
    print(f"\n[PALPITE c={out['prox']}] regime={out['regime']}")
    print(f"  L1: {out['L1f']}")
    print(f"  L2: {out['L2f']}")

    gravar_abas({
        "FLUXO_DUPLO_Backtest": bt,
        "FLUXO_DUPLO_Chute_Final": pd.DataFrame([
            {"concurso": out["prox"], "linha": "FD_L1",
             "dezenas": " ".join(f"{x:02d}" for x in out["L1f"]), "regime": out["regime"]},
            {"concurso": out["prox"], "linha": "FD_L2",
             "dezenas": " ".join(f"{x:02d}" for x in out["L2f"]), "regime": out["regime"]},
        ]),
        "FLUXO_DUPLO_Formula": pd.DataFrame(
            [{"termo": "intercepto", "peso": out["intercepto"]}] +
            [{"termo": t, "peso": p} for t, p in out["coefs"].items()]),
    })

    md = f"""# Reordenador FLUXO DUPLO — o refinamento novo

Gerado: {datetime.datetime.now():%Y-%m-%d %H:%M} | Backtest: {len(bt)} concursos walk-forward

## DNA (o que ele usa e o que ele RECUSA)
- USA fluxo dos errados: formula do residuo (faltantes moram perto do chute) — +5.3%
- USA fluxo dos certos: vizinhos +-1 do ultimo sorteio — +4.8%
- USA pico das Ondulacoes da tua MegaFormula — 10.48% vs 10% em 2928 concursos
- RECUSA consenso: a escada e PLANA (5 votos = 0 votos = ~10%). Votos = ruido.
- L1 com trava de espalhamento (max 2/zona), L2 com anti-overlap de vizinhanca.

## Resultado ({len(bt)} concursos)
| Metrica | FLUXO DUPLO | Baseline top2 | Aleatorio |
|---|---|---|---|
| Acerto seco (uniao 12 dez) | **{m_uni:.3f}** | {b_uni:.3f} | 1.200 |
| >=3 secos | {p3:.1f}% | — | ~11% |
| **Zona +-1 (uniao)** | **{m_zona:.3f}** | {b_zona:.3f} | — |
| >=4 na zona | {z4:.1f}% | — | — |
| >=5 na zona | {z5:.1f}% | — | — |

## Palpite futuro (concurso {out['prox']}, regime {out['regime']})
| Linha | Dezenas |
|---|---|
| FD_L1 | {' '.join(f'{x:02d}' for x in out['L1f'])} |
| FD_L2 | {' '.join(f'{x:02d}' for x in out['L2f'])} |

## Formula final (pesos)
```
P(dezena sai) = sigmoid({out['intercepto']}
""" + "\n".join(f"    {'+' if p >= 0 else '-'} {abs(p):.4f} * {t}"
                for t, p in sorted(out["coefs"].items(), key=lambda kv: -abs(kv[1]))) + """
)
score final = z(P) + 0.30*vizinho_do_ultimo + 0.20*pico_ondulacao
```

## Abas no CHUTES
FLUXO_DUPLO_Backtest | FLUXO_DUPLO_Chute_Final | FLUXO_DUPLO_Formula
"""
    open(REL, "w", encoding="utf-8").write(md)
    json.dump({"bt_resumo": {"uniao": m_uni, "zona": m_zona, "base_uniao": b_uni,
                              "base_zona": b_zona, "p3": p3, "p4": p4, "z4": z4, "z5": z5},
               "chute": {"c": out["prox"], "L1": out["L1f"], "L2": out["L2f"]},
               "coefs": out["coefs"]},
              open(OUT_JSON, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"\n[OK] {os.path.relpath(REL, ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
