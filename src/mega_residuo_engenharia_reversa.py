# -*- coding: utf-8 -*-
"""
mega_residuo_engenharia_reversa.py
===================================
A ideia do Doug: em vez de tentar acertar o alvo, estudar O QUE FALTA.

  1) Pra cada concurso historico (pulando os 100 primeiros da base):
     chute-base = uniao dos TOP-4 geradores do regime (aprendidos so com passado).
     residuo = numeros REAIS que o chute-base NAO cobriu (o que faltou).
  2) Engenharia reversa: aprender uma FORMULA f(variaveis anteriores) que
     preve, pra cada dezena de 1-60, a chance dela estar no residuo —
     SEM olhar o resultado do concurso atual. So passado.
  3) Testar walk-forward. Escrever a formula explicita (pesos).
  4) Produto: L1 = top-6 do chute-base | L2 = top-6 da formula do residuo.
     A uniao L1+L2 e o chute final "alvo + o que falta".

Features por dezena (todas calculadas so com concursos ANTERIORES):
  x1  atraso           (concursos desde a ultima saida, normalizado)
  x2  freq_30          (frequencia nos ultimos 30)
  x3  freq_120         (frequencia nos ultimos 120)
  x4  momentum         (freq_15*4 - freq_60, aquecendo ou esfriando)
  x5  eh_vizinho_base  (1 se a dezena e +-1 de alguma dezena do chute-base)
  x6  eh_vizinho_ult   (1 se e +-1 do ultimo sorteio)
  x7  dist_min_base    (distancia linear minima ate o chute-base)
  x8  dist_grid_base   (distancia na matriz 6x10 ate o chute-base)
  x9  zona             (0-3)
  x10 par              (1 se par)
  x11 vies_regime      (vies historico da dezena no regime atual)
  x12 saiu_ultimo      (1 se saiu no ultimo sorteio — repeticao)

Formula: P(dezena esta no residuo) = sigmoid(b0 + b1*x1 + ... + b12*x12)
(regressao logistica — os coeficientes ficam explicitos no relatorio)

Uso:
  python src/mega_residuo_engenharia_reversa.py
  python src/mega_residuo_engenharia_reversa.py --pular 100 --n_backtest 800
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
from sklearn.metrics import roc_auc_score

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mega_meta_3ias_v2 import (
    carregar_matriz, chute_to_set, _regime, GERADORES, gravar_abas, ROOT,
)

DIR_META = os.path.join(ROOT, "pre_processados", "dados_meta")
REL_MD = os.path.join(ROOT, "Resultado", "relatorio_residuo_engenharia_reversa.md")
OUT_JSON = os.path.join(ROOT, "Resultado", "caos", "residuo_dados.json")

ZONAS = [(1, 15), (16, 30), (31, 45), (46, 60)]
FEATURES = ["atraso", "freq_30", "freq_120", "momentum", "eh_vizinho_base",
            "eh_vizinho_ult", "dist_min_base", "dist_grid_base", "zona",
            "par", "vies_regime", "saiu_ultimo"]


def _zona_de(n):
    for i, (a, b) in enumerate(ZONAS):
        if a <= n <= b:
            return i
    return 3


def _grid_pos(n):
    """posicao na matriz 6x10 (linha, coluna)."""
    return ((n - 1) // 10, (n - 1) % 10)


def _dist_grid(a, b):
    ra, ca = _grid_pos(a)
    rb, cb = _grid_pos(b)
    return abs(ra - rb) + abs(ca - cb)  # manhattan


# ============================================================ estado incremental
class EstadoHistorico:
    """Mantem atraso/frequencias/vies por regime — atualizado concurso a concurso.
       As leituras SEMPRE refletem apenas o passado."""

    def __init__(self):
        self.ultimo_visto = {}        # dezena -> indice do concurso em que saiu
        self.historico = []           # lista de sets (resultados reais)
        self.freq_regime = defaultdict(Counter)  # regime -> Counter dezenas
        self.n_regime = Counter()

    def features_da_dezena(self, d, idx_atual, chute_base, ultimo, regime):
        n_hist = len(self.historico)
        atraso = (n_hist - 1 - self.ultimo_visto[d]) if d in self.ultimo_visto else n_hist
        # frequencias por janela
        f30 = sum(1 for s in self.historico[-30:] if d in s)
        f120 = sum(1 for s in self.historico[-120:] if d in s)
        f15 = sum(1 for s in self.historico[-15:] if d in s)
        f60 = sum(1 for s in self.historico[-60:] if d in s)
        momentum = f15 * 4 - f60
        eh_viz_base = int(any(abs(d - b) == 1 for b in chute_base))
        eh_viz_ult = int(any(abs(d - u) == 1 for u in ultimo)) if ultimo else 0
        dist_min = min((abs(d - b) for b in chute_base), default=30)
        dist_grid = min((_dist_grid(d, b) for b in chute_base), default=10)
        # vies do regime: freq observada / esperada
        n_reg = self.n_regime.get(regime, 0)
        if n_reg >= 10:
            esperado = n_reg * 6 / 60
            vies = self.freq_regime[regime].get(d, 0) / esperado
        else:
            vies = 1.0
        saiu_ult = int(d in ultimo) if ultimo else 0
        return [
            min(atraso, 60) / 60.0,
            f30 / 30.0,
            f120 / 120.0,
            momentum / 10.0,
            eh_viz_base,
            eh_viz_ult,
            min(dist_min, 30) / 30.0,
            min(dist_grid, 12) / 12.0,
            _zona_de(d) / 3.0,
            d % 2,
            min(vies, 2.0) / 2.0,
            saiu_ult,
        ]

    def registrar(self, real_set, regime):
        idx = len(self.historico)
        for d in real_set:
            self.ultimo_visto[d] = idx
            self.freq_regime[regime][d] += 1
        self.n_regime[regime] += 1
        self.historico.append(set(real_set))


# ============================================================ chute-base (top-4 do regime)
def top4_do_regime(acertos_por_regime, regime, fallback):
    if regime in acertos_por_regime and acertos_por_regime[regime]["n"] >= 15:
        acer = acertos_por_regime[regime]["m"]
    else:
        acer = fallback
    rank = sorted(acer.items(), key=lambda kv: kv[1], reverse=True)
    return [g for g, _ in rank[:4]]


# ============================================================ main pipeline
def rodar(pular=100, n_backtest=800, retreino=50, seed=42):
    mat = carregar_matriz()
    if mat is None:
        return None
    print(f"[..] Matriz: {len(mat)} concursos com chutes reais")
    print(f"[..] Pulando os {pular} primeiros (sem historico suficiente)")

    estado = EstadoHistorico()
    acertos_reg = defaultdict(lambda: {"m": defaultdict(list), "n": 0})
    media_geral = defaultdict(list)

    X_rows, y_rows, meta_rows = [], [], []
    registros = []  # info por concurso para o backtest

    # ---------- passo 1: varrer tudo, montar dataset de residuo
    for i in range(len(mat)):
        row = mat.iloc[i]
        c = int(row["concurso"])
        regime = _regime(row)
        real = chute_to_set(row["real_dez"])
        chutes = {g: chute_to_set(row[f"{g}_dez"]) for g in GERADORES}
        ultimo = estado.historico[-1] if estado.historico else set()

        if i >= pular:
            # chute-base com conhecimento SO do passado
            fallback = {g: float(np.mean(media_geral[g])) if media_geral[g] else 0.6
                        for g in GERADORES}
            reg_view = {r: {"m": {g: float(np.mean(v)) for g, v in d["m"].items()},
                            "n": d["n"]}
                        for r, d in acertos_reg.items()}
            top4 = top4_do_regime(reg_view, regime, fallback)
            base = set()
            for g in top4:
                base |= chutes[g]
            residuo = real - base       # o que FALTOU
            cobertos = real & base

            # dataset: 1 observacao por dezena NAO coberta pelo chute-base
            for d in range(1, 61):
                if d in base:
                    continue
                feats = estado.features_da_dezena(d, i, base, ultimo, regime)
                X_rows.append(feats)
                y_rows.append(1 if d in residuo else 0)
                meta_rows.append((i, c, d))

            registros.append({
                "i": i, "concurso": c, "regime": regime,
                "base": base, "residuo": residuo, "real": real,
                "n_base": len(base), "cobertos": len(cobertos),
                "top4": top4, "ultimo": set(ultimo), "chutes": chutes,
            })

        # atualiza estado e aprendizado de acertos POR ULTIMO (depois de usar)
        for g in GERADORES:
            a = int(row[f"{g}_acertos"])
            acertos_reg[regime]["m"][g].append(a)
            media_geral[g].append(a)
        acertos_reg[regime]["n"] += 1
        estado.registrar(real, regime)

    X = np.array(X_rows, dtype=float)
    y = np.array(y_rows, dtype=int)
    meta = pd.DataFrame(meta_rows, columns=["i", "concurso", "dezena"])
    print(f"[OK] dataset residuo: {len(X)} observacoes (dezena x concurso), "
          f"positivos={y.mean()*100:.1f}%")

    # ---------- passo 2: walk-forward — treinar formula e escolher top-6 residuo
    idxs = sorted(meta["i"].unique())
    ini_bt = max(pular + 100, len(idxs) - n_backtest)
    bt_idxs = [i for i in idxs if i >= idxs[0] + (ini_bt - pular)]
    # mapeamento i->slice do dataset
    grupos = meta.groupby("i").indices

    modelo = None
    ultimo_treino = -10**9
    resultados = []
    reg_por_i = {r["i"]: r for r in registros}

    for i in bt_idxs:
        if (i - ultimo_treino) >= retreino:
            mask_treino = meta["i"] < i
            if mask_treino.sum() > 3000:
                modelo = LogisticRegression(max_iter=1000, C=1.0)
                modelo.fit(X[mask_treino.values], y[mask_treino.values])
                ultimo_treino = i
        if modelo is None:
            continue
        r = reg_por_i[i]
        sel = grupos[i]
        scores = modelo.predict_proba(X[sel])[:, 1]
        dezenas_i = meta.iloc[sel]["dezena"].values
        ordem = np.argsort(-scores)
        top6_residuo = sorted(int(dezenas_i[k]) for k in ordem[:6])

        # comparacoes honestas
        pega_formula = len(set(top6_residuo) & r["residuo"])
        # baseline 1: aleatorio entre nao-cobertas
        rng = np.random.default_rng(seed + i)
        alea = rng.choice(dezenas_i, size=min(6, len(dezenas_i)), replace=False)
        pega_alea = len(set(int(a) for a in alea) & r["residuo"])
        # baseline 2: mais atrasadas entre nao-cobertas
        atrasos = X[sel][:, 0]
        ord_atr = np.argsort(-atrasos)
        top_atr = set(int(dezenas_i[k]) for k in ord_atr[:6])
        pega_atr = len(top_atr & r["residuo"])
        # baseline 3: vizinhos do chute-base
        viz_flag = X[sel][:, 4]
        ord_viz = np.argsort(-viz_flag - 0.001 * np.arange(len(viz_flag)))
        top_viz = set(int(dezenas_i[k]) for k in ord_viz[:6])
        pega_viz = len(top_viz & r["residuo"])

        # produto final: L1 = 6 melhores do chute-base (voto), L2 = top6 formula
        votos = Counter()
        for g in r["top4"]:
            for n in r["chutes"][g]:
                votos[n] += 1
        L1 = sorted([n for n, _ in votos.most_common(6)])
        L2 = top6_residuo
        uniao_final = len((set(L1) | set(L2)) & r["real"])

        resultados.append({
            "concurso": r["concurso"], "regime": r["regime"],
            "n_residuo": len(r["residuo"]), "n_base": r["n_base"],
            "formula_pegou": pega_formula, "aleatorio_pegou": pega_alea,
            "atraso_pegou": pega_atr, "vizinhos_pegou": pega_viz,
            "L1": " ".join(f"{x:02d}" for x in L1),
            "L2": " ".join(f"{x:02d}" for x in L2),
            "final_uniao_acertos": uniao_final,
            "base_cobria": r["cobertos"],
        })

    bt = pd.DataFrame(resultados)

    # ---------- passo 3: formula final (treinada em tudo) + AUC
    modelo_final = LogisticRegression(max_iter=1000, C=1.0)
    modelo_final.fit(X, y)
    auc = roc_auc_score(y, modelo_final.predict_proba(X)[:, 1])
    coefs = dict(zip(FEATURES, modelo_final.coef_[0].round(4)))
    intercepto = round(float(modelo_final.intercept_[0]), 4)

    # ---------- palpite futuro
    ult_reg = registros[-1]
    i_last = ult_reg["i"]
    sel = grupos[i_last]
    scores = modelo_final.predict_proba(X[sel])[:, 1]
    dezenas_i = meta.iloc[sel]["dezena"].values
    ordem = np.argsort(-scores)
    top6_fut = sorted(int(dezenas_i[k]) for k in ordem[:6])
    votos = Counter()
    for g in ult_reg["top4"]:
        for n in ult_reg["chutes"][g]:
            votos[n] += 1
    L1_fut = sorted([n for n, _ in votos.most_common(6)])
    prox = ult_reg["concurso"] + 1

    return {
        "bt": bt, "auc": auc, "coefs": coefs, "intercepto": intercepto,
        "L1_fut": L1_fut, "L2_fut": top6_fut, "prox": prox,
        "regime_fut": ult_reg["regime"], "top4_fut": ult_reg["top4"],
        "n_dataset": len(X), "pct_pos": float(y.mean()),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pular", type=int, default=100)
    ap.add_argument("--n_backtest", type=int, default=800)
    args = ap.parse_args()

    print("=" * 68)
    print("  ENGENHARIA REVERSA DO RESIDUO — 'o que falta' vira formula")
    print("=" * 68)
    out = rodar(pular=args.pular, n_backtest=args.n_backtest)
    if out is None:
        return 1
    bt = out["bt"]

    m_form = float(bt["formula_pegou"].mean())
    m_alea = float(bt["aleatorio_pegou"].mean())
    m_atr = float(bt["atraso_pegou"].mean())
    m_viz = float(bt["vizinhos_pegou"].mean())
    m_final = float(bt["final_uniao_acertos"].mean())
    m_base_cob = float(bt["base_cobria"].mean())
    m_resid = float(bt["n_residuo"].mean())
    p3 = 100 * (bt["final_uniao_acertos"] >= 3).mean()
    p4 = 100 * (bt["final_uniao_acertos"] >= 4).mean()

    print(f"\n[DATASET] {out['n_dataset']} observacoes | positivos {out['pct_pos']*100:.1f}% | AUC(in) {out['auc']:.3f}")
    print(f"\n[RESIDUO — quantos dos que FALTAVAM cada metodo pegou] ({len(bt)} concursos)")
    print(f"  FORMULA (eng. reversa) : {m_form:.3f} de {m_resid:.2f} que faltavam")
    print(f"  aleatorio nao-coberto  : {m_alea:.3f}")
    print(f"  mais atrasadas         : {m_atr:.3f}")
    print(f"  vizinhos do chute-base : {m_viz:.3f}")
    ganho_alea = 100 * (m_form - m_alea) / max(m_alea, 1e-9)
    print(f"  -> ganho da formula vs aleatorio: {ganho_alea:+.1f}%")
    print(f"\n[PRODUTO FINAL: L1(base) + L2(formula residuo)]")
    print(f"  uniao acertos medios: {m_final:.3f} / 6   (>=3 em {p3:.1f}%, >=4 em {p4:.1f}%)")
    print(f"  (chute-base sozinho ja cobria {m_base_cob:.2f})")
    print(f"\n[FORMULA EXPLICITA]  P(dezena falta) = sigmoid({out['intercepto']}")
    for f, c in sorted(out["coefs"].items(), key=lambda kv: -abs(kv[1])):
        sinal = "+" if c >= 0 else "-"
        print(f"      {sinal} {abs(c):.4f} * {f}")
    print("  )")
    print(f"\n[PALPITE FUTURO c={out['prox']}] regime={out['regime_fut']} top4={out['top4_fut']}")
    print(f"  L1 (base):    {out['L1_fut']}")
    print(f"  L2 (residuo): {out['L2_fut']}")

    # ---------- abas + relatorio
    gravar_abas({
        "RESIDUO_Backtest": bt,
        "RESIDUO_Formula": pd.DataFrame(
            [{"termo": "intercepto", "peso": out["intercepto"]}] +
            [{"termo": f, "peso": c} for f, c in out["coefs"].items()]),
        "RESIDUO_Chute_Final": pd.DataFrame([
            {"concurso": out["prox"], "linha": "L1_base",
             "dezenas": " ".join(f"{x:02d}" for x in out["L1_fut"]),
             "regime": out["regime_fut"]},
            {"concurso": out["prox"], "linha": "L2_residuo_formula",
             "dezenas": " ".join(f"{x:02d}" for x in out["L2_fut"]),
             "regime": out["regime_fut"]},
        ]),
    })

    veredito = ("A formula ACHOU estrutura no residuo (bate os 3 baselines)."
                if (m_form > m_alea and m_form > m_atr and m_form > m_viz)
                else "A formula NAO bateu todos os baselines — o residuo e majoritariamente ruido, "
                     "mas veja os coeficientes: eles mostram ONDE mora o pouco de estrutura.")
    md = f"""# Engenharia Reversa do Residuo — "o que falta" vira formula

Gerado: {datetime.datetime.now():%Y-%m-%d %H:%M}
Backtest walk-forward: {len(bt)} concursos | Dataset: {out['n_dataset']} observacoes

## A ideia (do Doug)
Em vez de mirar no alvo, estudar o BURACO: o chute-base (top-4 geradores do
regime) cobre em media {m_base_cob:.2f} dos 6; faltam {m_resid:.2f}. A formula aprende,
so com o passado, ONDE os que faltam costumam estar.

## Quanto do que FALTAVA cada metodo pegou (6 tentativas)
| Metodo | Pegou (media) |
|---|---|
| **FORMULA (eng. reversa)** | **{m_form:.3f}** |
| Aleatorio entre nao-cobertas | {m_alea:.3f} |
| Mais atrasadas | {m_atr:.3f} |
| Vizinhas do chute-base | {m_viz:.3f} |

Ganho da formula vs aleatorio: **{ganho_alea:+.1f}%**

## Produto final (L1 = base | L2 = formula do residuo)
- Uniao L1+L2: **{m_final:.3f} / 6** de media | ≥3 acertos em {p3:.1f}% | ≥4 em {p4:.1f}%
- Aleatorio 2 jogos: 1.200 | ≥3 ~11% | ≥4 ~1.5%

## A FORMULA (explicita, pesos da regressao logistica)
```
P(dezena esta entre as que faltam) = sigmoid( {out['intercepto']}
""" + "\n".join(f"    {'+' if c >= 0 else '-'} {abs(c):.4f} * {f}" for f, c in sorted(out["coefs"].items(), key=lambda kv: -abs(kv[1]))) + f"""
)
```
Termos mais fortes primeiro. Sinal + = aumenta a chance de ser um "faltante";
sinal - = diminui. AUC (ajuste interno): {out['auc']:.3f} (0.5 = ruido puro).

## Palpite futuro (concurso {out['prox']})
| Linha | Dezenas |
|---|---|
| L1 (base, top-4 do regime {out['regime_fut']}) | {' '.join(f'{x:02d}' for x in out['L1_fut'])} |
| L2 (formula do residuo) | {' '.join(f'{x:02d}' for x in out['L2_fut'])} |

## Veredito honesto
{veredito}
"""
    open(REL_MD, "w", encoding="utf-8").write(md)
    json.dump({
        "gerado": datetime.datetime.now().isoformat(timespec="seconds"),
        "auc": out["auc"], "intercepto": out["intercepto"], "coefs": out["coefs"],
        "residuo_formula_media": m_form, "residuo_aleatorio_media": m_alea,
        "residuo_atraso_media": m_atr, "residuo_vizinhos_media": m_viz,
        "final_uniao_media": m_final,
        "chute_futuro": {"concurso": out["prox"], "L1": out["L1_fut"], "L2": out["L2_fut"]},
    }, open(OUT_JSON, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    print(f"\n[OK] Relatorio: {os.path.relpath(REL_MD, ROOT)}")
    print("[OK] Abas: RESIDUO_Backtest, RESIDUO_Formula, RESIDUO_Chute_Final")
    return 0


if __name__ == "__main__":
    sys.exit(main())
