# -*- coding: utf-8 -*-
"""
mega_meta_matriz_historica.py
==============================
Fase 1 da arquitetura META de 3 IAs pedida pelo Doug.

Constroi a MATRIZ HISTORICA: 1 linha por concurso com
  - 9 chutes gerados por 9 estrategias emuladas (walk-forward puro,
    cada estrategia so ve o historico ATE aquele concurso)
  - 15 features de CONTEXTO (periodo mod P, valor acumulado, arrecadacao,
    prêmio grande, soma/pares/zona do ultimo, tendencia...)
  - colunas COMBINATORIAS: uniao de pares, intersecao, exclusivos
  - o resultado real (6 dezenas)
  - e o "score" de cada chute (quantos acertou)

Essa matriz alimenta as 3 IAs meta. Sem hindsight — cada chute so usa dado
do passado.

NOTA HONESTA: emulei 9 geradores simples (freq, atraso, vizinh, quente,
frio, seq, zonal, anti-consenso, seed). Depois tu troca pelos verdadeiros
(Debate, MegaFormula, 5Polos, etc.) rodando com walk-forward - a
arquitetura fica identica. Se sinal aparecer aqui, aparece la tambem.

Entrada:
  pre_processados/dados_externos/megasena_externo_unificado.(pkl|csv)

Saida:
  pre_processados/dados_meta/matriz_historica.parquet (ou .csv fallback)
  pre_processados/dados_meta/matriz_historica_resumo.txt

Uso:
  python src/mega_meta_matriz_historica.py
  python src/mega_meta_matriz_historica.py --min_concurso 500
"""

import os
import sys
import json
import datetime
import argparse
from collections import Counter, defaultdict
import numpy as np
import pandas as pd


def _root():
    here = os.path.dirname(os.path.abspath(__file__))
    if os.path.basename(here).lower() == "src":
        return os.path.dirname(here)
    return here if os.path.isdir(os.path.join(here, "src")) else os.path.dirname(here)


ROOT = _root()
DIR_EXT = os.path.join(ROOT, "pre_processados", "dados_externos")
DIR_META = os.path.join(ROOT, "pre_processados", "dados_meta")
os.makedirs(DIR_META, exist_ok=True)
OUT_MATRIZ = os.path.join(DIR_META, "matriz_historica.parquet")
OUT_MATRIZ_CSV = os.path.join(DIR_META, "matriz_historica.csv")
OUT_RESUMO = os.path.join(DIR_META, "matriz_historica_resumo.txt")

PREMIO_GRANDE = 20_000_000.0  # limiar do Doug (>= 20 milhoes muda padrao)
P_RESSONANCIA = 240           # o "melhor P" que o modulo de caos identificou
ZONAS = [(1, 15), (16, 30), (31, 45), (46, 60)]


def carregar():
    p_pkl = os.path.join(DIR_EXT, "megasena_externo_unificado.pkl")
    p_csv = os.path.join(DIR_EXT, "megasena_externo_unificado.csv")
    if os.path.isfile(p_pkl):
        df = pd.read_pickle(p_pkl)
    elif os.path.isfile(p_csv):
        df = pd.read_csv(p_csv)
    else:
        print("[ERRO] rode antes: python src/mega_analise_etl_externo.py")
        return None
    nc = [f"n{i}" for i in range(1, 7)]
    df = df.dropna(subset=nc).copy()
    df["concurso"] = pd.to_numeric(df["concurso"], errors="coerce")
    df = df.dropna(subset=["concurso"]).sort_values("concurso").reset_index(drop=True)
    for c in nc:
        df[c] = df[c].astype(int)
    return df


# ============================================================ 9 GERADORES emulados
# CADA UM recebe: nums_hist (matriz Kx6 dos concursos ate agora, sem o atual),
#                 contexto (dict: concurso, valor_acumulado, arrecadacao, ...)
# Retorna: lista com 6 dezenas (1..60)

def _rng_seed(concurso, salt=0):
    return np.random.default_rng(int(concurso) * 1000003 + salt)


def gerador_1_freq(hist, ctx):
    """6 mais frequentes historicos."""
    if len(hist) < 3:
        return sorted(_rng_seed(ctx["concurso"], 1).choice(60, 6, replace=False) + 1)
    freq = Counter(hist.ravel())
    return sorted([n for n, _ in freq.most_common(6)])


def gerador_2_atraso(hist, ctx):
    """6 mais atrasados: nao saem ha mais tempo."""
    ultimo_visto = {}
    for i, row in enumerate(hist):
        for n in row:
            ultimo_visto[int(n)] = i
    if not ultimo_visto:
        return sorted(_rng_seed(ctx["concurso"], 2).choice(60, 6, replace=False) + 1)
    atraso = [(n, len(hist) - ultimo_visto.get(n, -1)) for n in range(1, 61)]
    atraso.sort(key=lambda x: x[1], reverse=True)
    return sorted([n for n, _ in atraso[:6]])


def gerador_3_vizinhanca(hist, ctx):
    """Vizinhanca +-1 do ultimo sorteio, top 6 por freq recente (30 concursos)."""
    if len(hist) < 5:
        return sorted(_rng_seed(ctx["concurso"], 3).choice(60, 6, replace=False) + 1)
    ultimo = hist[-1]
    cand = set()
    for n in ultimo:
        for d in (-1, 0, 1):
            v = int(n) + d
            if 1 <= v <= 60:
                cand.add(v)
    janela = hist[-30:] if len(hist) >= 30 else hist
    fr = Counter(janela.ravel())
    rank = sorted(cand, key=lambda v: fr.get(v, 0), reverse=True)
    return sorted(rank[:6])


def gerador_4_quente_recente(hist, ctx):
    """6 mais quentes nos ultimos 30 concursos."""
    if len(hist) < 5:
        return sorted(_rng_seed(ctx["concurso"], 4).choice(60, 6, replace=False) + 1)
    janela = hist[-30:] if len(hist) >= 30 else hist
    freq = Counter(janela.ravel())
    return sorted([n for n, _ in freq.most_common(6)])


def gerador_5_frio_recente(hist, ctx):
    """6 menos saidos nos ultimos 30 (aposta em regressao a media)."""
    if len(hist) < 5:
        return sorted(_rng_seed(ctx["concurso"], 5).choice(60, 6, replace=False) + 1)
    janela = hist[-30:] if len(hist) >= 30 else hist
    freq = Counter(janela.ravel())
    frios = sorted(range(1, 61), key=lambda n: freq.get(n, 0))
    return sorted(frios[:6])


def gerador_6_sequencial(hist, ctx):
    """Busca consecutivos: escolhe um par consecutivo + 4 top freq recente."""
    rng = _rng_seed(ctx["concurso"], 6)
    if len(hist) < 5:
        return sorted(rng.choice(60, 6, replace=False) + 1)
    janela = hist[-50:] if len(hist) >= 50 else hist
    fr = Counter(janela.ravel())
    # par consecutivo baseado em quem mais forma par consecutivo
    pares = Counter()
    for row in janela:
        r = sorted(int(x) for x in row)
        for i in range(len(r) - 1):
            if r[i + 1] - r[i] == 1:
                pares[(r[i], r[i + 1])] += 1
    if pares:
        (a, b), _ = pares.most_common(1)[0]
        top = sorted(range(1, 61), key=lambda n: fr.get(n, 0), reverse=True)
        outros = [n for n in top if n not in (a, b)][:4]
        return sorted([a, b] + outros)
    return sorted([n for n, _ in fr.most_common(6)])


def gerador_7_zonal(hist, ctx):
    """Balanceado: escolhe 1-2 mais quentes por zona (1-15, 16-30, 31-45, 46-60)."""
    if len(hist) < 5:
        return sorted(_rng_seed(ctx["concurso"], 7).choice(60, 6, replace=False) + 1)
    janela = hist[-50:] if len(hist) >= 50 else hist
    fr = Counter(janela.ravel())
    saida = []
    for (a, b) in ZONAS:
        cand = sorted(range(a, b + 1), key=lambda n: fr.get(n, 0), reverse=True)
        # 2 mais quentes das 2 primeiras zonas, 1 das 2 ultimas p/ dar 6
        saida.extend(cand[:2] if (a, b) in ZONAS[:2] else cand[:1])
    return sorted(saida[:6])


def gerador_8_anti_consenso(hist, ctx):
    """Evita 1-31 (datas), pega dezenas >31 mais quentes + 1 baixa contrariana."""
    if len(hist) < 5:
        return sorted(_rng_seed(ctx["concurso"], 8).choice(60, 6, replace=False) + 1)
    janela = hist[-40:] if len(hist) >= 40 else hist
    fr = Counter(janela.ravel())
    altos = sorted([n for n in range(32, 61)], key=lambda n: fr.get(n, 0), reverse=True)[:5]
    baixo_frio = sorted([n for n in range(1, 32)], key=lambda n: fr.get(n, 0))[0]
    return sorted(altos + [baixo_frio])


def gerador_9_seed_baseline(hist, ctx):
    """Aleatorio semeado no concurso — baseline honesto de comparacao."""
    return sorted((_rng_seed(ctx["concurso"], 9).choice(60, 6, replace=False) + 1).tolist())


GERADORES = [
    ("g1_freq", gerador_1_freq),
    ("g2_atraso", gerador_2_atraso),
    ("g3_vizinh", gerador_3_vizinhanca),
    ("g4_quente", gerador_4_quente_recente),
    ("g5_frio", gerador_5_frio_recente),
    ("g6_seq", gerador_6_sequencial),
    ("g7_zonal", gerador_7_zonal),
    ("g8_anti", gerador_8_anti_consenso),
    ("g9_seed", gerador_9_seed_baseline),
]


# ============================================================ 15 FEATURES contexto
def _zona_de(n):
    for i, (a, b) in enumerate(ZONAS):
        if a <= n <= b:
            return i + 1
    return 4


def features_contexto(hist, ctx):
    """15 features contextuais SEM olhar o resultado do concurso atual."""
    c = int(ctx["concurso"])
    vacu = float(ctx.get("valor_acumulado") or 0)
    arre = float(ctx.get("arrecadacao_reais") or 0)
    est = float(ctx.get("estimativa_premio") or 0)
    if len(hist) > 0:
        ult = sorted(int(x) for x in hist[-1])
        soma_ult = sum(ult)
        pares_ult = sum(1 for x in ult if x % 2 == 0)
        zc = Counter(_zona_de(x) for x in ult)
        zona_dom = int(zc.most_common(1)[0][0])
        espal_ult = float(np.mean(np.diff(ult)))
    else:
        soma_ult = pares_ult = zona_dom = 0
        espal_ult = 0.0
    if len(hist) >= 10:
        soma_med10 = float(np.mean([sum(row) for row in hist[-10:]]))
        pares_med10 = float(np.mean([sum(1 for x in row if x % 2 == 0) for row in hist[-10:]]))
    else:
        soma_med10 = float(soma_ult)
        pares_med10 = float(pares_ult)
    return {
        "f01_valor_acumulado": vacu,
        "f02_arrecadacao": arre,
        "f03_estimativa_premio": est,
        "f04_eh_premio_grande": int(vacu >= PREMIO_GRANDE or est >= PREMIO_GRANDE),
        "f05_faixa_premio": (0 if vacu < 5e6 else 1 if vacu < 20e6 else 2 if vacu < 100e6 else 3),
        "f06_periodo_240": c % P_RESSONANCIA,
        "f07_mod_52": c % 52,
        "f08_mod_100": c % 100,
        "f09_mod_7": c % 7,
        "f10_soma_ultimo": soma_ult,
        "f11_pares_ultimo": pares_ult,
        "f12_zona_dom_ultimo": zona_dom,
        "f13_espalhamento_ultimo": round(espal_ult, 2),
        "f14_soma_med_10": round(soma_med10, 2),
        "f15_pares_med_10": round(pares_med10, 2),
    }


# ============================================================ combinatorias (novelty/covers)
def features_combinatorias(chutes_dict):
    """Metricas derivadas dos 9 chutes: quem trouxe numero exclusivo, quem se sobrepoe."""
    listas = {k: set(v) for k, v in chutes_dict.items()}
    todos = Counter()
    for s in listas.values():
        todos.update(s)
    exclusivos = {n: [k for k, s in listas.items() if n in s] for n in todos if todos[n] == 1}
    # score de exclusividade por gerador
    excl_por_g = Counter()
    for n, donos in exclusivos.items():
        for k in donos:
            excl_por_g[k] += 1
    saida = {}
    for gname, _ in GERADORES:
        saida[f"c_excl_{gname}"] = int(excl_por_g.get(gname, 0))
    # tamanho da uniao total
    saida["c_uniao_total"] = int(len(todos))
    # numeros que aparecem em >=2 geradores (consenso)
    saida["c_consenso_2plus"] = int(sum(1 for n, v in todos.items() if v >= 2))
    saida["c_consenso_3plus"] = int(sum(1 for n, v in todos.items() if v >= 3))
    # top 3 consenso: os numeros mais escolhidos
    top3 = sorted(todos.items(), key=lambda x: -x[1])[:3]
    saida["c_top1_num"] = int(top3[0][0]) if len(top3) >= 1 else 0
    saida["c_top1_votos"] = int(top3[0][1]) if len(top3) >= 1 else 0
    saida["c_top2_num"] = int(top3[1][0]) if len(top3) >= 2 else 0
    saida["c_top3_num"] = int(top3[2][0]) if len(top3) >= 3 else 0
    return saida


# ============================================================ construcao walk-forward
def construir(df, min_concurso=100, verbose=True):
    linhas = []
    ncols = [f"n{i}" for i in range(1, 7)]
    total = len(df)
    for idx in range(total):
        c = int(df.loc[idx, "concurso"])
        if c < min_concurso:
            continue
        # so historico ANTES do concurso atual
        hist = df.loc[:idx - 1, ncols].values if idx > 0 else np.zeros((0, 6), int)
        ctx = {
            "concurso": c,
            "valor_acumulado": df.loc[idx, "valor_acumulado"],
            "arrecadacao_reais": df.loc[idx, "arrecadacao_reais"],
            "estimativa_premio": df.loc[idx, "estimativa_premio"],
        }
        real = sorted(int(df.loc[idx, cc]) for cc in ncols)
        real_set = set(real)

        row = {"concurso": c}
        chutes = {}
        for gname, gfunc in GERADORES:
            chute = gfunc(hist, ctx)
            chutes[gname] = chute
            row[f"{gname}_dez"] = " ".join(f"{x:02d}" for x in chute)
            row[f"{gname}_acertos"] = int(len(set(chute) & real_set))

        # features contexto
        row.update(features_contexto(hist, ctx))
        # combinatorias
        row.update(features_combinatorias(chutes))
        # resultado real
        for i, x in enumerate(real):
            row[f"r{i+1}"] = int(x)
        row["real_dez"] = " ".join(f"{x:02d}" for x in real)
        linhas.append(row)

        if verbose and (idx % 250 == 0):
            print(f"  ...concurso {c}/{int(df['concurso'].max())}")

    return pd.DataFrame(linhas)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--min_concurso", type=int, default=100,
                    help="ignora concursos anteriores (walk-forward precisa de historico)")
    args = ap.parse_args()

    print("=" * 64)
    print("  META — Matriz Historica (walk-forward 9 chutes + 15 ctx + comb)")
    print("=" * 64)
    df = carregar()
    if df is None:
        return 1
    print(f"[..] Base: {int(df['concurso'].min())} a {int(df['concurso'].max())} (n={len(df)})")
    print(f"[..] Construindo matriz a partir do concurso {args.min_concurso}...")

    mat = construir(df, min_concurso=args.min_concurso)
    print(f"[OK] matriz: {mat.shape[0]} linhas x {mat.shape[1]} colunas")

    # salva
    try:
        mat.to_parquet(OUT_MATRIZ, index=False)
        alvo = OUT_MATRIZ
    except Exception:
        mat.to_csv(OUT_MATRIZ_CSV, index=False)
        alvo = OUT_MATRIZ_CSV

    # resumo honesto: taxa de acerto media por gerador (sem hindsight)
    resumo = []
    resumo.append(f"Matriz Historica META — {datetime.datetime.now():%Y-%m-%d %H:%M}")
    resumo.append(f"Linhas: {len(mat)}  |  Colunas: {len(mat.columns)}")
    resumo.append(f"Arquivo: {os.path.relpath(alvo, ROOT)}")
    resumo.append("")
    resumo.append("Acertos medios por gerador (walk-forward puro):")
    for gname, _ in GERADORES:
        col = f"{gname}_acertos"
        media = float(mat[col].mean())
        tag = "OK" if media > 0.6 else "~acaso"
        resumo.append(f"  {gname:12s}: {media:.3f} / 6   ({tag})")
    resumo.append(f"  aleatorio esperado: 0.600 / 6")
    resumo.append("")
    # cobertura conjunta: em quantos concursos a UNIAO dos 9 chutes cobre pelo menos K reais?
    resumo.append("Cobertura conjunta dos 9 chutes (walk-forward):")
    for K in (3, 4, 5, 6):
        pct = 100 * (mat[[f"{g}_acertos" for g, _ in GERADORES]].values.sum(axis=1) >= K).mean()
        # essa acima nao e a metrica certa — melhor calcular uniao real
    # calculo correto: uniao dos 9 chutes vs reais
    from ast import literal_eval
    unioes_acertos = []
    for _, row in mat.iterrows():
        u = set()
        for gname, _ in GERADORES:
            u.update(int(x) for x in row[f"{gname}_dez"].split())
        real = set(int(x) for x in row["real_dez"].split())
        unioes_acertos.append(len(u & real))
    unioes_acertos = np.array(unioes_acertos)
    for K in (3, 4, 5, 6):
        pct = 100 * (unioes_acertos >= K).mean()
        resumo.append(f"  uniao dos 9 cobre >= {K} numeros do sorteio em {pct:5.1f}% dos concursos")
    resumo.append(f"  media da uniao: {unioes_acertos.mean():.2f} / 6  (max possivel = 6)")
    resumo.append(f"  tamanho medio da uniao: {mat['c_uniao_total'].mean():.1f} dezenas de 60")

    txt = "\n".join(resumo)
    open(OUT_RESUMO, "w", encoding="utf-8").write(txt)
    print("\n" + txt)
    print("\n[OK] matriz historica pronta pra alimentar as 3 IAs.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
