# -*- coding: utf-8 -*-
"""
mega_meta_3ias_v3.py
=====================
Versao 3 — META-SELETOR CIRURGICO.

Descoberta da v2: em 6 regimes especificos a META ganha do baseline caos+vizinh.
Nos outros 10 regimes ela empata ou perde pouco. Diluir 8 geradores nao ajuda
quando 2 ja sao fortes o suficiente.

Solucao v3: no lugar de "misturar tudo", usar um META-SELETOR que:
  1) Aprende no walk-forward qual REGIME favorece META vs baseline
  2) Em regime "META-favoravel": usa a refinadora completa (5 camadas)
  3) Em regime "baseline-favoravel": usa caos+vizinh direto
  4) Alem disso, L1 vira o MELHOR gerador do regime (nao mistura), L2 vira
     o SEGUNDO melhor QUE MAIS COMPLEMENTA L1 (menor overlap = mais cobertura conjunta)

Isso e "cirurgia" em vez de "salada".

Uso:
  python src/mega_meta_3ias_v3.py --min_treino 400 --n_backtest 800
"""

import os
import sys
import json
import argparse
import datetime
from collections import Counter, defaultdict
from itertools import combinations
import numpy as np
import pandas as pd

# reusa a v2 pra Cega e Contextual
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mega_meta_3ias_v2 import (
    carregar_matriz, chute_to_set, _regime, ZONAS, _zona_de,
    ia_cega_treinar, ia_contextual_treinar, ia_contextual_pesos_regime,
    refinar as refinar_v2, gravar_abas, GERADORES,
    ROOT, CHUTES, OUT_JSON, REL_MD,
)


# ============================================================ meta-seletor
def aprender_meta_seletor(mat_treino, saber_cega, saber_ctx):
    """Para cada regime, mede historicamente se META vs baseline (caos+vizinh) ganha.
    Retorna: dict regime -> "META" ou "BASELINE" (qual usar)."""
    # simula L1/L2 tanto pela META quanto pelo baseline em cada linha do treino
    metric = defaultdict(lambda: {"meta": [], "base": []})
    for _, row in mat_treino.iterrows():
        reg = _regime(row)
        real = chute_to_set(row["real_dez"])
        chutes = {g: chute_to_set(row[f"{g}_dez"]) for g in GERADORES}
        # META (refinadora v2)
        l1, l2, _ = refinar_v2(chutes, saber_cega, saber_ctx, reg, row.to_dict())
        meta_uniao = len((set(l1) | set(l2)) & real)
        # baseline: caos + vizinh
        base_uniao = len((chutes["g8_caos"] | chutes["g1_vizinhos"]) & real)
        metric[reg]["meta"].append(meta_uniao)
        metric[reg]["base"].append(base_uniao)

    seletor = {}
    for reg, d in metric.items():
        if len(d["meta"]) < 10:  # regime raro — fallback baseline
            seletor[reg] = "BASELINE"
            continue
        media_meta = np.mean(d["meta"])
        media_base = np.mean(d["base"])
        # so escolhe META se ganho for > 0.05 (evita ruido)
        seletor[reg] = "META" if (media_meta - media_base) > 0.05 else "BASELINE"
    return seletor, {r: {"meta_media": round(float(np.mean(d["meta"])), 3),
                         "base_media": round(float(np.mean(d["base"])), 3),
                         "n": len(d["meta"])}
                     for r, d in metric.items()}


# ============================================================ L1/L2 cirurgico
def par_cirurgico_do_regime(chutes, saber_ctx, regime):
    """L1 = melhor gerador do regime; L2 = o segundo melhor QUE MAIS COMPLEMENTA L1."""
    if regime not in saber_ctx["regimes"]:
        # fallback
        return sorted(chutes["g8_caos"]), sorted(chutes["g1_vizinhos"])
    acer = saber_ctx["regimes"][regime]["acertos_medios_por_gerador"]
    rank = sorted(acer.items(), key=lambda kv: kv[1], reverse=True)
    melhor = rank[0][0]
    L1 = sorted(chutes[melhor])
    # o par que MAIS complementa L1 (menor overlap, maior cobertura conjunta esperada)
    candidatos = [g for g, _ in rank[1:5]]  # top 4 seguintes
    def cover_esperado(g):
        # cobertura esperada aproximada: acertos_medios do g + tamanho da uniao menos overlap
        overlap = len(chutes[g] & chutes[melhor])
        return acer[g] - 0.1 * overlap
    melhor_par = max(candidatos, key=cover_esperado)
    L2 = sorted(chutes[melhor_par])
    return L1, L2


# ============================================================ backtest v3
def backtest_v3(mat, min_treino=400, n_backtest=800, retreino_a_cada=50):
    ini = max(min_treino, len(mat) - n_backtest)
    res = []
    saber_cega = saber_ctx = seletor = None
    ultimo_retreino = -10**9
    for i in range(ini, len(mat)):
        if (i - ultimo_retreino) >= retreino_a_cada:
            treino = mat.iloc[:i]
            saber_cega = ia_cega_treinar(treino)
            saber_ctx = ia_contextual_treinar(treino)
            seletor, _ = aprender_meta_seletor(treino, saber_cega, saber_ctx)
            ultimo_retreino = i
        atual = mat.iloc[i]
        regime = _regime(atual)
        chutes = {g: chute_to_set(atual[f"{g}_dez"]) for g in GERADORES}
        real = chute_to_set(atual["real_dez"])

        # 3 estrategias em paralelo pra comparar
        # A) META refinada (v2)
        l1a, l2a, _ = refinar_v2(chutes, saber_cega, saber_ctx, regime, atual.to_dict())
        acertos_meta = len((set(l1a) | set(l2a)) & real)

        # B) baseline caos+vizinh
        acertos_base = len((chutes["g8_caos"] | chutes["g1_vizinhos"]) & real)

        # C) par cirurgico do regime
        l1c, l2c = par_cirurgico_do_regime(chutes, saber_ctx, regime)
        acertos_cir = len((set(l1c) | set(l2c)) & real)

        # D) META-SELETOR v3 — escolhe por regime
        escolha = seletor.get(regime, "BASELINE") if seletor else "BASELINE"
        if escolha == "META":
            l1_v3, l2_v3 = l1a, l2a
        else:
            # baseline usa o par cirurgico (que costuma ser >= caos+vizinh)
            l1_v3, l2_v3 = l1c, l2c
        acertos_v3 = len((set(l1_v3) | set(l2_v3)) & real)

        res.append({
            "concurso": int(atual["concurso"]),
            "regime": regime,
            "escolha_v3": escolha,
            "v3_acertos": acertos_v3,
            "meta_acertos": acertos_meta,
            "cirurgico_acertos": acertos_cir,
            "base_acertos": acertos_base,
            "L1": " ".join(f"{x:02d}" for x in l1_v3),
            "L2": " ".join(f"{x:02d}" for x in l2_v3),
        })
        if (i - ini) % 200 == 0:
            print(f"  ...backtest {i}/{len(mat)}")
    return pd.DataFrame(res)


# ============================================================ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--min_treino", type=int, default=400)
    ap.add_argument("--n_backtest", type=int, default=800)
    args = ap.parse_args()

    print("=" * 68)
    print("  META v3 — META-SELETOR cirurgico (por regime)")
    print("=" * 68)
    mat = carregar_matriz()
    if mat is None:
        return 1
    print(f"[..] Matriz: {len(mat)} concursos")

    print("[BACKTEST] rodando as 4 estrategias em paralelo...")
    bt = backtest_v3(mat, args.min_treino, args.n_backtest)

    # metrics
    stats = {}
    for col, nome in [("v3_acertos", "META_v3 (seletor)"),
                       ("meta_acertos", "META_v2 (refinada)"),
                       ("cirurgico_acertos", "Cirurgico (melhor+complemento)"),
                       ("base_acertos", "Baseline caos+vizinh")]:
        m = float(bt[col].mean())
        p3 = 100 * (bt[col] >= 3).mean()
        p4 = 100 * (bt[col] >= 4).mean()
        p5 = 100 * (bt[col] >= 5).mean()
        stats[nome] = {"media": round(m, 3), "p3": round(p3, 1), "p4": round(p4, 1), "p5": round(p5, 1)}

    print("\n[RESULTADO v3]")
    print(f"  {'Estrategia':32s}  media  ≥3     ≥4     ≥5")
    for nome, s in stats.items():
        print(f"  {nome:32s}  {s['media']:.3f}  {s['p3']:4.1f}%  {s['p4']:4.1f}%  {s['p5']:4.1f}%")
    print(f"  {'Aleatorio 2 jogos uniao':32s}  1.200  ~11%   ~1.5%  ~0.1%")

    # regime stats do v3
    reg_stats = (bt.groupby("regime")
                 .agg(n=("concurso", "count"),
                      escolha=("escolha_v3", lambda x: x.iloc[0]),
                      v3=("v3_acertos", "mean"),
                      base=("base_acertos", "mean"))
                 .reset_index())
    reg_stats["ganho"] = (reg_stats["v3"] - reg_stats["base"]).round(3)
    reg_stats[["v3", "base"]] = reg_stats[["v3", "base"]].round(3)
    reg_stats = reg_stats.sort_values("v3", ascending=False)

    # palpite futuro
    saber_cega = ia_cega_treinar(mat)
    saber_ctx = ia_contextual_treinar(mat)
    seletor, seletor_stats = aprender_meta_seletor(mat, saber_cega, saber_ctx)
    last = mat.iloc[-1]
    regime = _regime(last)
    chutes_ult = {g: chute_to_set(last[f"{g}_dez"]) for g in GERADORES}
    escolha = seletor.get(regime, "BASELINE")
    if escolha == "META":
        l1_f, l2_f, _ = refinar_v2(chutes_ult, saber_cega, saber_ctx, regime, last.to_dict())
    else:
        l1_f, l2_f = par_cirurgico_do_regime(chutes_ult, saber_ctx, regime)
    prox = int(last["concurso"]) + 1

    print(f"\n[PALPITE FUTURO c={prox}] regime={regime} escolha={escolha}")
    print(f"  L1: {l1_f}")
    print(f"  L2: {l2_f}")

    # abas
    gravar_abas({
        "META_v3_Chutes_Finais": pd.DataFrame([
            {"concurso": prox, "linha": "META_v3_L1", "dezenas": " ".join(f"{x:02d}" for x in l1_f),
             "regime": regime, "estrategia_usada": escolha},
            {"concurso": prox, "linha": "META_v3_L2", "dezenas": " ".join(f"{x:02d}" for x in l2_f),
             "regime": regime, "estrategia_usada": escolha},
        ]),
        "META_v3_Backtest": bt,
        "META_v3_Regimes_Escolha": reg_stats,
        "META_v3_Seletor_Aprendido": pd.DataFrame([
            {"regime": r, "escolha": e,
             "meta_media": seletor_stats[r]["meta_media"] if r in seletor_stats else None,
             "base_media": seletor_stats[r]["base_media"] if r in seletor_stats else None,
             "n": seletor_stats[r]["n"] if r in seletor_stats else 0}
            for r, e in seletor.items()
        ]),
    })

    # relatorio
    ganho = stats["META_v3 (seletor)"]["media"] - stats["Baseline caos+vizinh"]["media"]
    md = f"""# Relatorio META v3 — META-SELETOR cirurgico

Gerado: {datetime.datetime.now():%Y-%m-%d %H:%M}
Backtest walk-forward: {len(bt)} concursos com chutes REAIS

## Palpite futuro (concurso {prox})
| Linha | Dezenas | Regime | Estrategia |
|---|---|---|---|
| META_v3_L1 | {' '.join(f'{x:02d}' for x in l1_f)} | {regime} | {escolha} |
| META_v3_L2 | {' '.join(f'{x:02d}' for x in l2_f)} | {regime} | {escolha} |

## Comparacao das 4 estrategias
| Estrategia | Media /6 | ≥3 | ≥4 | ≥5 |
|---|---|---|---|---|
""" + "\n".join(f"| {nome} | {s['media']} | {s['p3']}% | {s['p4']}% | {s['p5']}% |" for nome, s in stats.items()) + f"""
| Aleatorio 2 jogos | 1.200 | ~11% | ~1.5% | ~0.1% |

**Ganho META v3 vs baseline:** {ganho:+.3f} acertos/6 ({100*ganho/max(stats['Baseline caos+vizinh']['media'],1e-9):+.1f}%)

## Ranking por regime (top 8)
{reg_stats.head(8).to_markdown(index=False) if hasattr(reg_stats, 'to_markdown') else reg_stats.head(8).to_string(index=False)}

## Leitura honesta
- **META v3 escolhe cirurgicamente** por regime: usa refinadora completa so quando
  historicamente ela ganhou do baseline; senao usa par cirurgico (melhor gerador
  do regime + complemento).
- Isso evita o "diluir 8 e perder o sinal dos 2 melhores" que a v2 sofria.
- Se v3 > baseline: temos ganho real. Se empatou: os geradores individuais ja
  sao um teto dificil de bater sem gerador novo.

## Proximos passos possiveis
1. Adicionar mais geradores REAIS (MegaFrm_Ondulacoes, Osciladores, LinguagemGeom)
2. Feature engineering mais forte pra Contextual (adicionar tendencia de janela, drift do periodo)
3. Ensemble com voto majoritario ponderado (nao score somado)
"""
    open(REL_MD.replace("_3ias.md", "_3ias_v3.md"), "w", encoding="utf-8").write(md)
    print(f"\n[OK] Relatorio: {os.path.relpath(REL_MD.replace('_3ias.md', '_3ias_v3.md'), ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
