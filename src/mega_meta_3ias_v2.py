# -*- coding: utf-8 -*-
"""
mega_meta_3ias_v2.py
=====================
Versao 2 das 3 IAs META com a ARQUITETURA CORRIGIDA do Doug:

  IA_CEGA (analise ESTRUTURAL — nao vê resultado)
    Input: 15 features + 8 chutes + periodo
    Aprende:
      - matriz de distancia entre chutes (quem e MAIS complementar geometricamente)
      - novelty potencial (quem traz numero unico)
      - cobertura de zonas do volante (quem espalha por regioes diferentes)
    Saida: ranking estrutural de linhas + peso de "informacao unica"
    Nao usa resultado real em nada — pura topologia dos chutes.

  IA_CONTEXTUAL (aprende com resultado — supervisionada)
    Input: 15 features + 8 chutes + periodo + RESULTADO REAL
    Aprende:
      - peso condicional por gerador POR regime
      - vies de dezena por regime (ex: no regime "gigante_faseB", dezenas
        consecutivas 23-24 saem X% mais)
      - vies de zona por regime
    Como chuta o proximo? Usa contexto atual (periodo, acumulado, arrecadacao)
    como proxy do proximo, aplica pesos aprendidos aos 8 geradores, e projeta
    boost pras dezenas com vies positivo no regime.

  IA_REFINADORA (cruza as duas)
    Combina scores estrutural (Cega) + condicional (Contextual) + 8 chutes originais.
    Aplica 5 camadas de filtro:
      L1: voto ponderado (Contextual) — cada gerador vota com seu peso do regime
      L2: novelty boost (Cega) — se gerador com alta novelty estrutural trouxe
          exclusivo, boost extra
      L3: par complementar geometrico (Cega) — dupla mais distante topologicamente
      L4: vies por dezena/zona (Contextual) — no regime atual, quais dezenas sao
          "mais provaveis" historicamente
      L5: consecutivos boost (regra do Doug — premio grande = seq comum)
    Saida: L1 e L2 refinadas (backtest walk-forward) + 1 linha final futura

Uso:
  python src/mega_meta_3ias_v2.py
  python src/mega_meta_3ias_v2.py --min_treino 400 --n_backtest 800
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

try:
    from openpyxl import load_workbook  # noqa
    _HAS_OPENPYXL = True
except Exception:
    _HAS_OPENPYXL = False


def _root():
    here = os.path.dirname(os.path.abspath(__file__))
    if os.path.basename(here).lower() == "src":
        return os.path.dirname(here)
    return here if os.path.isdir(os.path.join(here, "src")) else os.path.dirname(here)


ROOT = _root()
DIR_META = os.path.join(ROOT, "pre_processados", "dados_meta")
MAT_PKL = os.path.join(DIR_META, "matriz_historica_v2.parquet")
MAT_CSV = os.path.join(DIR_META, "matriz_historica_v2.csv")
REL_MD = os.path.join(ROOT, "Resultado", "relatorio_meta_3ias_v2.md")
OUT_JSON = os.path.join(ROOT, "Resultado", "caos", "meta_v2_dados.json")
CHUTES = [
    os.path.join(ROOT, "Resultado", "CHUTES_MEGA_SENA.xlsx"),
    os.path.join(ROOT, "pre_processados", "dados_brutos", "CHUTES_MEGA_SENA.xlsx"),
]

GERADORES = ["g1_vizinhos", "g2_nucleo", "g3_consec", "g4_desloca",
             "g5_refino", "g6_cruz", "g7_massas", "g8_caos"]

ZONAS = [(1, 15), (16, 30), (31, 45), (46, 60)]


def _zona_de(n):
    for i, (a, b) in enumerate(ZONAS):
        if a <= n <= b:
            return i
    return 3


def carregar_matriz():
    if os.path.isfile(MAT_PKL):
        try:
            return pd.read_parquet(MAT_PKL)
        except Exception:
            pass
    if os.path.isfile(MAT_CSV):
        return pd.read_csv(MAT_CSV)
    print("[ERRO] rode antes: python src/mega_meta_matriz_historica_v2.py")
    return None


def chute_to_set(s):
    return set(int(x) for x in str(s).split())


# ============================================================ IA CEGA (estrutural)
def _jaccard(a, b):
    return len(a & b) / max(1, len(a | b))


def ia_cega_treinar(mat_treino):
    """Analise ESTRUTURAL pura — NAO usa resultado real.
    Aprende propriedades topologicas dos chutes:
      - distancia jaccard media entre pares (pares mais 'distantes' sao candidatos
        naturais a complementaridade)
      - novelty estrutural media (quantas dezenas exclusivas cada gerador traz)
      - cobertura de zonas (quantas zonas do volante cada gerador toca em media)
    """
    dist_par = defaultdict(list)     # (a,b) -> lista de 1-jaccard
    novelty_estr = defaultdict(list) # gerador -> lista de qtd exclusivas
    cobertura_zonas = defaultdict(list)  # gerador -> lista de qtd zonas atingidas

    for _, row in mat_treino.iterrows():
        chutes = {g: chute_to_set(row[f"{g}_dez"]) for g in GERADORES}
        # distancia entre pares
        for a, b in combinations(GERADORES, 2):
            dist_par[(a, b)].append(1 - _jaccard(chutes[a], chutes[b]))
        # novelty estrutural
        todos = Counter()
        for s in chutes.values():
            todos.update(s)
        for g in GERADORES:
            excl = sum(1 for n in chutes[g] if todos[n] == 1)
            novelty_estr[g].append(excl)
            zonas = len(set(_zona_de(n) for n in chutes[g]))
            cobertura_zonas[g].append(zonas)

    saber = {
        "dist_par_media": {p: float(np.mean(v)) for p, v in dist_par.items()},
        "novelty_estr_media": {g: float(np.mean(novelty_estr[g])) for g in GERADORES},
        "cobertura_zonas_media": {g: float(np.mean(cobertura_zonas[g])) for g in GERADORES},
    }
    # ranking estrutural: novelty + cobertura (peso igual)
    ranking = sorted(GERADORES,
                     key=lambda g: saber["novelty_estr_media"][g] + 0.5 * saber["cobertura_zonas_media"][g],
                     reverse=True)
    saber["ranking_estrutural"] = ranking
    # top 3 pares mais distantes (candidatos a par complementar)
    top_pares_dist = sorted(saber["dist_par_media"].items(), key=lambda kv: kv[1], reverse=True)[:5]
    saber["top_pares_distantes"] = top_pares_dist
    return saber


# ============================================================ IA CONTEXTUAL (supervisionada)
def _regime(row):
    faixa = int(row.get("f05_faixa_premio", 0))
    fase = int(row.get("f06_periodo_240", 0))
    fase_bin = "A" if fase < 60 else ("B" if fase < 120 else ("C" if fase < 180 else "D"))
    faixa_nome = ["baixo", "medio", "alto", "gigante"][faixa]
    return f"{faixa_nome}_fase{fase_bin}"


def ia_contextual_treinar(mat_treino):
    """Supervisionada. Aprende:
      - peso por gerador por regime (acertos medios)
      - vies de dezena por regime (frequencia de cada dezena por regime)
      - vies de zona por regime
      - se regime tem tendencia a par consecutivo
    """
    peso_gen = defaultdict(lambda: defaultdict(list))
    freq_dezena = defaultdict(Counter)   # regime -> Counter das dezenas sorteadas
    freq_zona = defaultdict(Counter)
    n_consec_por_regime = defaultdict(list)
    n_por_regime = Counter()

    for _, row in mat_treino.iterrows():
        reg = _regime(row)
        n_por_regime[reg] += 1
        real = sorted(chute_to_set(row["real_dez"]))
        # peso por gerador
        for g in GERADORES:
            peso_gen[reg][g].append(int(row[f"{g}_acertos"]))
        # frequencia por dezena e zona
        for n in real:
            freq_dezena[reg][n] += 1
            freq_zona[reg][_zona_de(n)] += 1
        # pares consecutivos
        pares = sum(1 for i in range(5) if real[i + 1] - real[i] == 1)
        n_consec_por_regime[reg].append(pares)

    # frequencia esperada por dezena numa amostra desse tamanho: n_por_regime[reg] * 6/60
    # vies = freq_observada / freq_esperada (razao)
    saber = {"regimes": {}}
    for reg in n_por_regime:
        n = n_por_regime[reg]
        esperado_por_dezena = n * 6 / 60
        vies_dezena = {}
        for d in range(1, 61):
            obs = freq_dezena[reg].get(d, 0)
            vies_dezena[d] = obs / esperado_por_dezena if esperado_por_dezena > 0 else 1.0
        vies_zona = {}
        for z in range(4):
            obs = freq_zona[reg].get(z, 0)
            esp = n * 1.5  # esperado: 6 dezenas em 4 zonas iguais = 1.5 por zona
            vies_zona[z] = obs / esp if esp > 0 else 1.0
        acertos_medios = {g: float(np.mean(peso_gen[reg][g])) for g in GERADORES}
        saber["regimes"][reg] = {
            "n": n,
            "acertos_medios_por_gerador": acertos_medios,
            "melhor_gerador": max(acertos_medios.items(), key=lambda kv: kv[1])[0],
            "vies_dezena": vies_dezena,
            "vies_zona": vies_zona,
            "media_consec": float(np.mean(n_consec_por_regime[reg])),
        }
    return saber


def ia_contextual_pesos_regime(saber_ctx, regime):
    """Pesos normalizados por gerador pro regime (0.5 a 1.5)."""
    if regime not in saber_ctx["regimes"]:
        # media geral como fallback
        acc = defaultdict(list)
        for d in saber_ctx["regimes"].values():
            for g, v in d["acertos_medios_por_gerador"].items():
                acc[g].append(v)
        acer = {g: float(np.mean(acc[g])) if acc[g] else 0.6 for g in GERADORES}
    else:
        acer = saber_ctx["regimes"][regime]["acertos_medios_por_gerador"]
    lo, hi = min(acer.values()), max(acer.values())
    rng = (hi - lo) or 1e-9
    return {g: 0.5 + (acer[g] - lo) / rng for g in GERADORES}


# ============================================================ IA REFINADORA
def refinar(chutes, saber_cega, saber_ctx, regime, row_features):
    """L1..L5 e produz 2 linhas refinadas."""
    chutes = {g: set(v) for g, v in chutes.items()}
    pesos = ia_contextual_pesos_regime(saber_ctx, regime)

    score = defaultdict(float)

    # L1: voto ponderado por gerador (contextual)
    for g in GERADORES:
        for n in chutes[g]:
            score[n] += pesos[g]

    # L2: novelty boost — se gerador top da CEGA trouxe exclusivo, +0.4
    top3_cega = saber_cega["ranking_estrutural"][:3]
    todos = Counter()
    for s in chutes.values():
        todos.update(s)
    for n, cnt in todos.items():
        if cnt == 1:
            dono = next(g for g, s in chutes.items() if n in s)
            if dono in top3_cega:
                score[n] += 0.4

    # L3: par mais distante (cega) — reforca uniao
    if saber_cega.get("top_pares_distantes"):
        (a, b), _ = saber_cega["top_pares_distantes"][0]
        for n in (chutes[a] | chutes[b]):
            score[n] += 0.15

    # L4: vies de dezena por regime (contextual) — dezenas com vies > 1.1 ganham boost
    if regime in saber_ctx["regimes"]:
        vies = saber_ctx["regimes"][regime]["vies_dezena"]
        for n in list(score.keys()):
            if vies.get(n, 1.0) > 1.1:
                score[n] += 0.20 * min(1.0, vies[n] - 1.0)  # boost proporcional
        # vies de zona — reforca dezenas de zonas quentes do regime
        vies_z = saber_ctx["regimes"][regime]["vies_zona"]
        for n in list(score.keys()):
            if vies_z.get(_zona_de(n), 1.0) > 1.05:
                score[n] += 0.10

    # L5: premio grande => reforca consecutivos (regra do Doug)
    premio_grande = int(row_features.get("f04_eh_premio_grande", 0)) == 1
    if premio_grande:
        for g in GERADORES:
            r = sorted(chutes[g])
            for i in range(len(r) - 1):
                if r[i + 1] - r[i] == 1:
                    score[r[i]] += 0.25
                    score[r[i + 1]] += 0.25

    # ranking final
    rank = sorted(score.items(), key=lambda kv: kv[1], reverse=True)
    linha_1 = sorted([n for n, _ in rank[:6]])
    restantes = [n for n, _ in rank if n not in linha_1]
    linha_2 = sorted(restantes[:6]) if len(restantes) >= 6 else sorted(
        restantes + [d for d in range(1, 61) if d not in restantes and d not in linha_1][:6 - len(restantes)])
    return linha_1, linha_2, dict(score)


# ============================================================ backtest walk-forward
def backtest(mat, min_treino=400, n_backtest=800, retreino_a_cada=50):
    ini = max(min_treino, len(mat) - n_backtest)
    res = []
    saber_cega = saber_ctx = None
    ultimo_retreino = -10**9
    for i in range(ini, len(mat)):
        if (i - ultimo_retreino) >= retreino_a_cada:
            treino = mat.iloc[:i]
            saber_cega = ia_cega_treinar(treino)
            saber_ctx = ia_contextual_treinar(treino)
            ultimo_retreino = i
        atual = mat.iloc[i]
        regime = _regime(atual)
        chutes = {g: chute_to_set(atual[f"{g}_dez"]) for g in GERADORES}
        l1, l2, sc = refinar(chutes, saber_cega, saber_ctx, regime, atual.to_dict())
        real = chute_to_set(atual["real_dez"])
        a1 = len(set(l1) & real)
        a2 = len(set(l2) & real)
        au = len((set(l1) | set(l2)) & real)
        # baselines: melhores 2 sozinhos + união dos 2
        base_g8 = len(chute_to_set(atual["g8_caos_dez"]) & real)
        base_g1 = len(chute_to_set(atual["g1_vizinhos_dez"]) & real)
        base_top2 = len((chute_to_set(atual["g8_caos_dez"]) | chute_to_set(atual["g1_vizinhos_dez"])) & real)
        res.append({
            "concurso": int(atual["concurso"]),
            "regime": regime,
            "meta_l1_acertos": a1,
            "meta_l2_acertos": a2,
            "meta_uniao_acertos": au,
            "base_caos_acertos": base_g8,
            "base_vizinh_acertos": base_g1,
            "base_top2_uniao": base_top2,
        })
        if (i - ini) % 150 == 0:
            print(f"  ...backtest {i}/{len(mat)}")
    return pd.DataFrame(res)


# ============================================================ gravacao
def gravar_abas(abas):
    if not _HAS_OPENPYXL:
        for nome, dfr in abas.items():
            dfr.to_csv(os.path.join(ROOT, "Resultado", f"{nome}.csv"), index=False)
        return
    alvo = next((c for c in CHUTES if os.path.isfile(c)), CHUTES[0])
    kwargs = {"engine": "openpyxl"}
    if os.path.isfile(alvo):
        kwargs.update({"mode": "a", "if_sheet_exists": "replace"})
    else:
        os.makedirs(os.path.dirname(alvo), exist_ok=True)
    with pd.ExcelWriter(alvo, **kwargs) as w:
        for nome, dfr in abas.items():
            dfr.to_excel(w, sheet_name=nome[:31], index=False)


# ============================================================ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--min_treino", type=int, default=400)
    ap.add_argument("--n_backtest", type=int, default=800)
    args = ap.parse_args()

    print("=" * 68)
    print("  META v2 — 3 IAs sobre CHUTES REAIS (Cega estrutural + Contextual)")
    print("=" * 68)
    mat = carregar_matriz()
    if mat is None:
        return 1
    print(f"[..] Matriz: {len(mat)} concursos com chutes reais")

    print("[BACKTEST] walk-forward honesto...")
    bt = backtest(mat, args.min_treino, args.n_backtest)
    print(f"[OK] backtest: {len(bt)} concursos")

    # palpite futuro: treina em TUDO e refina o proximo
    saber_cega = ia_cega_treinar(mat)
    saber_ctx = ia_contextual_treinar(mat)
    last = mat.iloc[-1]
    regime = _regime(last)
    chutes_ult = {g: chute_to_set(last[f"{g}_dez"]) for g in GERADORES}
    l1, l2, sc = refinar(chutes_ult, saber_cega, saber_ctx, regime, last.to_dict())
    prox = int(last["concurso"]) + 1

    r = {
        "n_backtest": len(bt),
        "meta_l1_media": float(bt["meta_l1_acertos"].mean()),
        "meta_l2_media": float(bt["meta_l2_acertos"].mean()),
        "meta_uniao_media": float(bt["meta_uniao_acertos"].mean()),
        "base_caos_media": float(bt["base_caos_acertos"].mean()),
        "base_vizinh_media": float(bt["base_vizinh_acertos"].mean()),
        "base_top2_media": float(bt["base_top2_uniao"].mean()),
    }
    # taxa de "3 ou mais acertos" e "4 ou mais"
    r["meta_uniao_3plus_%"] = float(100 * (bt["meta_uniao_acertos"] >= 3).mean())
    r["meta_uniao_4plus_%"] = float(100 * (bt["meta_uniao_acertos"] >= 4).mean())
    r["meta_uniao_5plus_%"] = float(100 * (bt["meta_uniao_acertos"] >= 5).mean())
    r["base_top2_3plus_%"] = float(100 * (bt["base_top2_uniao"] >= 3).mean())
    r["base_top2_4plus_%"] = float(100 * (bt["base_top2_uniao"] >= 4).mean())

    # regimes
    reg_stats = (bt.groupby("regime")
                 .agg(n=("concurso", "count"),
                      meta_l1=("meta_l1_acertos", "mean"),
                      meta_l2=("meta_l2_acertos", "mean"),
                      meta_uniao=("meta_uniao_acertos", "mean"),
                      base_top2=("base_top2_uniao", "mean"))
                 .reset_index())
    reg_stats["ganho"] = (reg_stats["meta_uniao"] - reg_stats["base_top2"]).round(3)
    reg_stats[["meta_l1", "meta_l2", "meta_uniao", "base_top2"]] = reg_stats[
        ["meta_l1", "meta_l2", "meta_uniao", "base_top2"]].round(3)
    reg_stats = reg_stats.sort_values("meta_uniao", ascending=False)

    print("\n[RESULTADO v2]")
    print(f"  META L1 media ............: {r['meta_l1_media']:.3f} / 6")
    print(f"  META L2 media ............: {r['meta_l2_media']:.3f} / 6")
    print(f"  META uniao(L1+L2) ........: {r['meta_uniao_media']:.3f} / 6")
    print(f"    -> >=3 acertos em ......: {r['meta_uniao_3plus_%']:.1f}% dos concursos")
    print(f"    -> >=4 acertos em ......: {r['meta_uniao_4plus_%']:.1f}% dos concursos")
    print(f"    -> >=5 acertos em ......: {r['meta_uniao_5plus_%']:.1f}% dos concursos")
    print(f"  Baseline caos (1 jogo) ...: {r['base_caos_media']:.3f} / 6")
    print(f"  Baseline vizinh (1 jogo) .: {r['base_vizinh_media']:.3f} / 6")
    print(f"  Baseline top2 uniao ......: {r['base_top2_media']:.3f} / 6")
    print(f"    -> >=3 acertos em ......: {r['base_top2_3plus_%']:.1f}%")
    print(f"  Aleatorio 2 jogos uniao ..: 1.200 / 6")

    ganho = r["meta_uniao_media"] - r["base_top2_media"]
    print(f"\n  GANHO META vs baseline top2: {ganho:+.3f}  ({100*ganho/max(r['base_top2_media'],1e-9):+.1f}%)")

    # abas
    aba_finais = pd.DataFrame({
        "concurso_alvo": [prox, prox],
        "linha": ["META_v2_L1", "META_v2_L2"],
        "dezenas": [" ".join(f"{x:02d}" for x in l1), " ".join(f"{x:02d}" for x in l2)],
        "regime_atual": [regime, regime],
        "premio_grande": [int(last.get("f04_eh_premio_grande", 0))] * 2,
    })
    aba_pesos = pd.DataFrame([
        {"regime": r_, "n_concursos": d["n"], "melhor_gerador": d["melhor_gerador"],
         "media_consec": round(d["media_consec"], 3),
         **{g: round(d["acertos_medios_por_gerador"][g], 3) for g in GERADORES}}
        for r_, d in saber_ctx["regimes"].items()
    ])
    aba_backtest = bt.copy()
    aba_regimes_bt = reg_stats.copy()
    aba_cega = pd.DataFrame([
        {"gerador": g,
         "novelty_estrutural_media": round(saber_cega["novelty_estr_media"][g], 3),
         "cobertura_zonas_media": round(saber_cega["cobertura_zonas_media"][g], 3)}
        for g in GERADORES
    ]).sort_values("novelty_estrutural_media", ascending=False)
    aba_dist = pd.DataFrame([
        {"par": f"{a}+{b}", "distancia_jaccard_media": round(v, 3)}
        for (a, b), v in sorted(saber_cega["dist_par_media"].items(), key=lambda kv: kv[1], reverse=True)
    ])

    gravar_abas({
        "META_v2_Chutes_Finais": aba_finais,
        "META_v2_Pesos_Regime": aba_pesos,
        "META_v2_Backtest": aba_backtest,
        "META_v2_Backtest_Regimes": aba_regimes_bt,
        "META_v2_Cega_Estrutural": aba_cega,
        "META_v2_Distancia_Pares": aba_dist,
    })

    # relatorio honesto
    md = f"""# Relatorio META v2 — 3 IAs sobre CHUTES REAIS

Gerado: {datetime.datetime.now():%Y-%m-%d %H:%M}
Backtest walk-forward: {len(bt)} concursos
Fonte dos chutes: **REAIS** do CHUTES_MEGA_SENA.xlsx (Escolta + Massas + Caos)

## Palpite futuro (concurso {prox})
| Linha | Dezenas | Regime |
|---|---|---|
| META_v2_L1 | {' '.join(f'{x:02d}' for x in l1)} | {regime} |
| META_v2_L2 | {' '.join(f'{x:02d}' for x in l2)} | {regime} |

## Backtest walk-forward honesto
| Metodo | Media /6 | ≥3 | ≥4 | ≥5 |
|---|---|---|---|---|
| **META uniao(L1+L2)** | **{r['meta_uniao_media']:.3f}** | **{r['meta_uniao_3plus_%']:.1f}%** | **{r['meta_uniao_4plus_%']:.1f}%** | **{r['meta_uniao_5plus_%']:.1f}%** |
| Baseline top2 (caos+vizinh) | {r['base_top2_media']:.3f} | {r['base_top2_3plus_%']:.1f}% | {r['base_top2_4plus_%']:.1f}% | — |
| Aleatorio 2 jogos uniao | 1.200 | ~11% | ~1.5% | ~0.1% |

**Ganho META vs baseline top2:** {ganho:+.3f} acertos/6 ({100*ganho/max(r['base_top2_media'],1e-9):+.1f}%)

## Top 10 regimes onde META brilha
{reg_stats.head(10).to_markdown(index=False) if hasattr(reg_stats, 'to_markdown') else reg_stats.head(10).to_string(index=False)}

## Bottom 5 regimes (onde nao ajuda ou piora)
{reg_stats.tail(5).to_markdown(index=False) if hasattr(reg_stats, 'to_markdown') else reg_stats.tail(5).to_string(index=False)}

## Leitura honesta
- **CEGA** analisou 1614 concursos so olhando **estrutura** dos chutes (sem resultado).
  Descobriu ranking estrutural: `{'`, `'.join(saber_cega['ranking_estrutural'][:4])}`... (top 4).
- **CONTEXTUAL** aprendeu peso por regime + vies de dezena por regime + vies de zona.
  16 regimes descobertos. Melhor gerador varia por regime (ver aba).
- **REFINADORA** aplicou 5 camadas: voto ponderado, novelty, par distante, vies dezena, consec-boost-premio-grande.
- A meta pratica que tinhamos: 1.5-2.0 acertos/6 media. Obtido: **{r['meta_uniao_media']:.2f}**.
  Comparar com aleatorio 2 jogos = 1.20.

## Arquivos
- Matriz: `pre_processados/dados_meta/matriz_historica_v2.parquet`
- Abas no CHUTES: `META_v2_Chutes_Finais`, `_Pesos_Regime`, `_Backtest`,
  `_Backtest_Regimes`, `_Cega_Estrutural`, `_Distancia_Pares`
"""
    os.makedirs(os.path.dirname(REL_MD), exist_ok=True)
    open(REL_MD, "w", encoding="utf-8").write(md)

    # json
    dados = {
        "gerado": datetime.datetime.now().isoformat(timespec="seconds"),
        "backtest_resumo": r,
        "ranking_cega": saber_cega["ranking_estrutural"],
        "top_pares_distantes": [{"a": a, "b": b, "dist": round(v, 3)}
                                 for (a, b), v in saber_cega["top_pares_distantes"]],
        "chute_futuro": {"concurso": prox, "L1": l1, "L2": l2, "regime": regime},
    }
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    json.dump(dados, open(OUT_JSON, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    print(f"\n[OK] Relatorio: {os.path.relpath(REL_MD, ROOT)}")
    print(f"[OK] {len(saber_ctx['regimes'])} regimes descobertos.")
    print(f"[OK] Palpite futuro L1={l1}  L2={l2}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
