# -*- coding: utf-8 -*-
"""
mega_meta_matriz_historica_v2.py
=================================
Versao 2 da matriz historica META. Usa chutes REAIS do CHUTES_MEGA_SENA.xlsx
(nao mais os emulados). Fonte:
  - Backtest_Escolta_PorJogo   (6 estrategias × 1930 concursos walk-forward)
    hipoteses: VIZINHOS_ULTIMO, NUCLEO_QUENTE, CONSECUTIVOS, DESLOCA_DEZENA,
               REFINO, CRUZ_MEGAFORMULA
  - MEGA_ANALISE_Massas_PorJogo (1930 concursos)
  - MEGA_ANALISE_Caos_PorJogo   (1930 concursos)
  = 8 geradores REAIS ja walk-forward.

Adiciona 15 features de contexto + combinatorias + resultado real.

Uso:
  python src/mega_meta_matriz_historica_v2.py
"""

import os
import sys
import datetime
from collections import Counter
import numpy as np
import pandas as pd


def _root():
    here = os.path.dirname(os.path.abspath(__file__))
    if os.path.basename(here).lower() == "src":
        return os.path.dirname(here)
    return here if os.path.isdir(os.path.join(here, "src")) else os.path.dirname(here)


ROOT = _root()
CHUTES = os.path.join(ROOT, "Resultado", "CHUTES_MEGA_SENA.xlsx")
DIR_EXT = os.path.join(ROOT, "pre_processados", "dados_externos")
DIR_META = os.path.join(ROOT, "pre_processados", "dados_meta")
os.makedirs(DIR_META, exist_ok=True)
OUT_PARQUET = os.path.join(DIR_META, "matriz_historica_v2.parquet")
OUT_CSV = os.path.join(DIR_META, "matriz_historica_v2.csv")
OUT_RES = os.path.join(DIR_META, "matriz_historica_v2_resumo.txt")

PREMIO_GRANDE = 20_000_000.0
P_RESSONANCIA = 240
ZONAS = [(1, 15), (16, 30), (31, 45), (46, 60)]

# 8 geradores REAIS (nome curto pro codigo, mapeamento pra fonte)
GERS = [
    ("g1_vizinhos",  "escolta", "VIZINHOS_ULTIMO"),
    ("g2_nucleo",    "escolta", "NUCLEO_QUENTE"),
    ("g3_consec",    "escolta", "CONSECUTIVOS"),
    ("g4_desloca",   "escolta", "DESLOCA_DEZENA"),
    ("g5_refino",    "escolta", "REFINO"),
    ("g6_cruz",      "escolta", "CRUZ_MEGAFORMULA"),
    ("g7_massas",    "massas",  None),
    ("g8_caos",      "caos",    None),
]


def _zona_de(n):
    for i, (a, b) in enumerate(ZONAS):
        if a <= n <= b:
            return i + 1
    return 4


def _carregar_externo():
    """Base externa (arrecadacao/acumulado + resultado real)."""
    pkl = os.path.join(DIR_EXT, "megasena_externo_unificado.pkl")
    csv = os.path.join(DIR_EXT, "megasena_externo_unificado.csv")
    df = pd.read_pickle(pkl) if os.path.isfile(pkl) else pd.read_csv(csv)
    nc = [f"n{i}" for i in range(1, 7)]
    df = df.dropna(subset=nc).copy()
    df["concurso"] = pd.to_numeric(df["concurso"], errors="coerce").astype("Int64")
    df = df.dropna(subset=["concurso"]).sort_values("concurso").reset_index(drop=True)
    for c in nc:
        df[c] = df[c].astype(int)
    return df


def _carregar_chutes_reais():
    """Retorna dict: (concurso, gerador_curto) -> [6 dezenas]."""
    xl = pd.ExcelFile(CHUTES)
    tabelas = {}

    # Escolta: uma linha por (concurso, hipotese)
    esc = pd.read_excel(xl, "Backtest_Escolta_PorJogo")
    for _, row in esc.iterrows():
        c = int(row["concurso"])
        hip = row["hipotese"]
        dezenas = []
        for i in range(1, 7):
            v = row[f"n{i}"]
            if pd.notna(v) and 1 <= int(v) <= 60:
                dezenas.append(int(v))
        if len(dezenas) == 6:
            tabelas[(c, "escolta", hip)] = sorted(dezenas)

    # Massas + Caos (1 linha por concurso)
    for src, aba in [("massas", "MEGA_ANALISE_Massas_PorJogo"),
                     ("caos", "MEGA_ANALISE_Caos_PorJogo")]:
        d = pd.read_excel(xl, aba)
        for _, row in d.iterrows():
            c = int(row["concurso"])
            dezenas = [int(row[f"n{i}"]) for i in range(1, 7)
                       if pd.notna(row[f"n{i}"])]
            if len(dezenas) == 6:
                tabelas[(c, src, None)] = sorted(dezenas)

    # [COMBINACAO] engorda a materia-prima: as 12 tecnicas da MATRIZ_CHUTES_
    # HISTORICA (Ondulacao, Molas/LinguagemGeom, Geometria_M, ESPELHO, etc.)
    # entram como geradores extras — exatamente o "proximo ganho" apontado:
    # subir o teto das 12 exige mais linhas boas na boca do funil.
    try:
        if "MATRIZ_CHUTES_HISTORICA" in pd.ExcelFile(xl, engine="openpyxl").sheet_names:
            dm = pd.read_excel(xl, "MATRIZ_CHUTES_HISTORICA")
            for _, row in dm.iterrows():
                try:
                    c = int(row["concurso"])
                    tec = str(row["tecnica"])
                    if tec == "IA_COMBINADA":
                        continue   # meta-voto nao entra como materia-prima
                    dz = [int(row[f"n{i}"]) for i in range(1, 7) if pd.notna(row[f"n{i}"])]
                    if len(dz) == 6:
                        tabelas[(c, f"u12_{tec[:14]}", None)] = sorted(dz)
                except Exception:
                    continue
    except Exception:
        pass
    return tabelas


def _features_ctx(row_ext, hist_reals):
    """15 features derivadas do contexto (sem olhar resultado atual)."""
    c = int(row_ext["concurso"])
    vacu = float(row_ext.get("valor_acumulado") or 0)
    arre = float(row_ext.get("arrecadacao_reais") or 0)
    est = float(row_ext.get("estimativa_premio") or 0)
    if len(hist_reals) > 0:
        ult = sorted(int(x) for x in hist_reals[-1])
        soma_ult = sum(ult)
        pares_ult = sum(1 for x in ult if x % 2 == 0)
        zc = Counter(_zona_de(x) for x in ult)
        zona_dom = int(zc.most_common(1)[0][0])
        espal_ult = float(np.mean(np.diff(ult)))
        if len(hist_reals) >= 10:
            soma_med10 = float(np.mean([sum(row) for row in hist_reals[-10:]]))
            pares_med10 = float(np.mean(
                [sum(1 for x in row if x % 2 == 0) for row in hist_reals[-10:]]))
        else:
            soma_med10, pares_med10 = float(soma_ult), float(pares_ult)
    else:
        soma_ult = pares_ult = zona_dom = 0
        espal_ult = soma_med10 = pares_med10 = 0.0
    return {
        "f01_valor_acumulado": vacu,
        "f02_arrecadacao": arre,
        "f03_estimativa_premio": est,
        "f04_eh_premio_grande": int(vacu >= PREMIO_GRANDE or est >= PREMIO_GRANDE),
        "f05_faixa_premio": (0 if vacu < 5e6 else 1 if vacu < 20e6
                             else 2 if vacu < 100e6 else 3),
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


def _combinatorias(chutes_dict):
    """Metricas derivadas dos chutes."""
    listas = {k: set(v) for k, v in chutes_dict.items()}
    todos = Counter()
    for s in listas.values():
        todos.update(s)
    excl_por_g = Counter()
    for n, cnt in todos.items():
        if cnt == 1:
            dono = next(k for k, s in listas.items() if n in s)
            excl_por_g[dono] += 1
    saida = {}
    for gname, _, _ in GERS:
        saida[f"c_excl_{gname}"] = int(excl_por_g.get(gname, 0))
    saida["c_uniao_total"] = int(len(todos))
    saida["c_consenso_2plus"] = int(sum(1 for v in todos.values() if v >= 2))
    saida["c_consenso_3plus"] = int(sum(1 for v in todos.values() if v >= 3))
    saida["c_consenso_4plus"] = int(sum(1 for v in todos.values() if v >= 4))
    top3 = sorted(todos.items(), key=lambda x: -x[1])[:3]
    saida["c_top1_num"] = int(top3[0][0]) if len(top3) >= 1 else 0
    saida["c_top1_votos"] = int(top3[0][1]) if len(top3) >= 1 else 0
    saida["c_top2_num"] = int(top3[1][0]) if len(top3) >= 2 else 0
    saida["c_top3_num"] = int(top3[2][0]) if len(top3) >= 3 else 0
    return saida


def construir():
    print("[..] Carregando externo (dezenas reais + contexto financeiro)...")
    df = _carregar_externo()
    print(f"     {len(df)} concursos ({int(df['concurso'].min())} a {int(df['concurso'].max())})")

    print("[..] Carregando chutes REAIS do CHUTES_MEGA_SENA.xlsx...")
    tabelas = _carregar_chutes_reais()
    print(f"     {len(tabelas)} chutes reais indexados por (concurso, gerador)")

    linhas = []
    ncols = [f"n{i}" for i in range(1, 7)]
    hist_reals = []  # resultado real acumulado (walk-forward)
    ignorados = 0

    for i, row_ext in df.iterrows():
        c = int(row_ext["concurso"])
        # so processa concursos que TENHAM os 8 chutes reais disponiveis
        chutes = {}
        faltando = False
        for gname, src, hip in GERS:
            key = (c, src, hip)
            if key not in tabelas:
                faltando = True
                break
            chutes[gname] = tabelas[key]
        if faltando:
            hist_reals.append([int(row_ext[cc]) for cc in ncols])
            ignorados += 1
            continue

        real = sorted(int(row_ext[cc]) for cc in ncols)
        real_set = set(real)
        row = {"concurso": c}
        for gname, _, _ in GERS:
            row[f"{gname}_dez"] = " ".join(f"{x:02d}" for x in chutes[gname])
            row[f"{gname}_acertos"] = int(len(set(chutes[gname]) & real_set))
        row.update(_features_ctx(row_ext, hist_reals))
        row.update(_combinatorias(chutes))
        for k, x in enumerate(real):
            row[f"r{k+1}"] = int(x)
        row["real_dez"] = " ".join(f"{x:02d}" for x in real)
        linhas.append(row)
        hist_reals.append(real)

    print(f"[OK] matriz construida: {len(linhas)} concursos com chutes reais + contexto")
    print(f"     ({ignorados} concursos sem chutes reais foram ignorados)")

    mat = pd.DataFrame(linhas)
    try:
        mat.to_parquet(OUT_PARQUET, index=False)
        alvo = OUT_PARQUET
    except Exception:
        mat.to_csv(OUT_CSV, index=False)
        alvo = OUT_CSV

    # resumo
    resumo = [f"Matriz Historica META v2 (CHUTES REAIS) — {datetime.datetime.now():%Y-%m-%d %H:%M}"]
    resumo.append(f"Linhas: {len(mat)}  Colunas: {len(mat.columns)}")
    resumo.append(f"Arquivo: {os.path.relpath(alvo, ROOT)}")
    resumo.append("")
    resumo.append("Acertos medios por gerador REAL (walk-forward original):")
    for gname, _, _ in GERS:
        col = f"{gname}_acertos"
        m = float(mat[col].mean())
        tag = "OK" if m > 0.60 else ("~acaso" if m > 0.55 else "abaixo")
        resumo.append(f"  {gname:14s}: {m:.3f} / 6   ({tag})")
    resumo.append("  aleatorio esperado: 0.600 / 6")
    resumo.append("")

    # cobertura conjunta
    unioes = []
    for _, row in mat.iterrows():
        u = set()
        for gname, _, _ in GERS:
            u.update(int(x) for x in row[f"{gname}_dez"].split())
        real = set(int(x) for x in row["real_dez"].split())
        unioes.append(len(u & real))
    unioes = np.array(unioes)
    resumo.append(f"Cobertura conjunta dos {len(GERS)} chutes REAIS:")
    for K in (3, 4, 5, 6):
        pct = 100 * (unioes >= K).mean()
        resumo.append(f"  uniao dos {len(GERS)} cobre >= {K} numeros em {pct:5.1f}% dos concursos")
    resumo.append(f"  media da uniao: {unioes.mean():.2f} / 6")
    resumo.append(f"  tamanho medio da uniao: {mat['c_uniao_total'].mean():.1f} dezenas de 60")

    txt = "\n".join(resumo)
    open(OUT_RES, "w", encoding="utf-8").write(txt)
    print("\n" + txt)
    return mat


if __name__ == "__main__":
    construir()
