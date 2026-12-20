# -*- coding: utf-8 -*-
"""
mega_analise_backtest_historico.py
====================================
Gera os CHUTES HISTORICOS (walk-forward, "como se fosse a primeira vez") +
o CHUTE FINAL para as DUAS analises novas, e salva em abas dedicadas:

  aba 'MEGA_ANALISE_Massas_PorJogo'  — palpite da Dinamica de Massas para cada
       concurso desde 1000, usando so o passado, com acertos/quase. E o cache.
  aba 'MEGA_ANALISE_Massas_Final'    — palpite de massa para o proximo concurso.
  aba 'MEGA_ANALISE_Caos_PorJogo'    — chute derivado dos modelos de caos
       (ressonancia modular + zona inercial) por concurso. Cache.
  aba 'MEGA_ANALISE_Caos_Final'      — chute de caos para o proximo concurso.

CACHE INCREMENTAL: le as abas _PorJogo, descobre o ultimo concurso ja
processado e so calcula os novos. Igual a Etapa 9.

Roda DEPOIS de mega_analise_etl_externo.py (precisa do unificado com dezenas).

Uso:
    python src/mega_analise_backtest_historico.py
    python src/mega_analise_backtest_historico.py --desde 1000
    python src/mega_analise_backtest_historico.py --rebuild
"""

# [REORG] cwd-fix
import os as _os_reorg
_os_reorg.chdir(_os_reorg.path.dirname(_os_reorg.path.dirname(_os_reorg.path.abspath(__file__))))

import os
import sys
import argparse
import datetime
from collections import Counter, defaultdict
from typing import Dict, List, Set, Tuple, Optional

import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS_BRUTOS = os.path.join(BASE_DIR, "pre_processados", "dados_brutos")
DIR_EXT = os.path.join(BASE_DIR, "pre_processados", "dados_externos")
RESULTADO_DIR = os.path.join(BASE_DIR, "Resultado")
CHUTES_XLSX = os.path.join(DADOS_BRUTOS, "CHUTES_MEGA_SENA.xlsx")
UNIF_CSV = os.path.join(DIR_EXT, "megasena_externo_unificado.csv")
UNIF_PKL = os.path.join(DIR_EXT, "megasena_externo_unificado.pkl")

os.makedirs(RESULTADO_DIR, exist_ok=True)

DESDE_PADRAO = 1000
JANELA_FREQ = 120
ZONA_NOME = {0: "Z1(1-15)", 1: "Z2(16-30)", 2: "Z3(31-45)", 3: "Z4(46-60)"}

ABA_MASSAS_JOGO = "MEGA_ANALISE_Massas_PorJogo"
ABA_MASSAS_FINAL = "MEGA_ANALISE_Massas_Final"
ABA_CAOS_JOGO = "MEGA_ANALISE_Caos_PorJogo"
ABA_CAOS_FINAL = "MEGA_ANALISE_Caos_Final"


# ====================================================================== #
def carregar() -> pd.DataFrame:
    if os.path.isfile(UNIF_PKL):
        df = pd.read_pickle(UNIF_PKL)
    elif os.path.isfile(UNIF_CSV):
        df = pd.read_csv(UNIF_CSV)
    else:
        print("[ERRO] tabela unificada nao encontrada. Rode antes:")
        print("       python src/mega_analise_etl_externo.py")
        return None
    nc = [f"n{i}" for i in range(1, 7)]
    if not all(c in df.columns for c in nc):
        print("[ERRO] faltam dezenas n1..n6.")
        return None
    for c in nc:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=nc).copy()
    df["concurso"] = pd.to_numeric(df["concurso"], errors="coerce")
    df = df.dropna(subset=["concurso"]).sort_values("concurso").reset_index(drop=True)
    for c in nc:
        df[c] = df[c].astype(int)
    return df


def _zona(n: int) -> int:
    if n <= 15:
        return 0
    if n <= 30:
        return 1
    if n <= 45:
        return 2
    return 3


def freq_recente(nums: np.ndarray, ate_idx: int, janela=JANELA_FREQ) -> Counter:
    lo = max(0, ate_idx - janela)
    c = Counter()
    for row in nums[lo:ate_idx]:
        c.update(int(x) for x in row)
    return c


def fator_massa_serie(df: pd.DataFrame) -> np.ndarray:
    """Fator de massa por concurso (log-normalizado 1.0-3.0) a partir de arrecadacao+acumulado."""
    arr = pd.to_numeric(df.get("arrecadacao_reais", pd.Series([np.nan] * len(df))), errors="coerce").values
    acu = pd.to_numeric(df.get("valor_acumulado", pd.Series([np.nan] * len(df))), errors="coerce").values
    base = np.nan_to_num(arr, nan=0.0) + 0.5 * np.nan_to_num(acu, nan=0.0)
    if base.max() > 0:
        logb = np.log1p(base)
        mn, mx = logb[logb > 0].min() if (logb > 0).any() else 0, logb.max()
        rng = (mx - mn) or 1
        fator = 1.0 + 2.0 * (logb - mn) / rng
        fator[base == 0] = 1.0
    else:
        fator = np.ones(len(df))
    return fator


# ====================================================================== #
#  ESTRATEGIA MASSAS — palpite walk-forward                              #
# ====================================================================== #
def palpite_massa(nums: np.ndarray, fator: np.ndarray, idx_alvo: int) -> Tuple[List[int], int, int]:
    """Vizinhanca +-1 do ultimo, redirecionada pela zona fria (anti-consenso), ponderada por massa."""
    ultimo = nums[idx_alvo - 1]

    # energia de zona ponderada por massa, janela 50
    lo = max(0, idx_alvo - 50)
    energia = np.zeros(4)
    for i in range(lo, idx_alvo):
        f = fator[i] if i < len(fator) else 1.0
        for x in nums[i]:
            energia[_zona(int(x))] += f
    zona_quente = int(np.argmax(energia)) if energia.sum() > 0 else 0
    zona_fria = int(np.argmin(energia)) if energia.sum() > 0 else 3
    inv = energia.max() - energia + 1e-6
    pesos_zona = inv / inv.sum() if inv.sum() > 0 else np.array([0.25] * 4)

    # vizinhanca +-1
    cand = set()
    for n in ultimo:
        for d in (-1, 0, 1):
            v = int(n) + d
            if 1 <= v <= 60:
                cand.add(v)

    fr = freq_recente(nums, idx_alvo)
    score = {}
    for v in cand:
        f = float(fr.get(v, 0)) + 0.5
        score[v] = f * (0.5 + pesos_zona[_zona(v)])
    rank = sorted(score.items(), key=lambda kv: -kv[1])
    palpite = sorted([v for v, _ in rank[:6]])
    return palpite, zona_quente, zona_fria


# ====================================================================== #
#  ESTRATEGIA CAOS — chute por zona inercial + ressonancia modular       #
# ====================================================================== #
def palpite_caos(nums: np.ndarray, idx_alvo: int) -> List[int]:
    """
    Deriva um chute dos conceitos de caos:
    - usa a 'zona inercial' (a que tem memoria mais longa = menos caotica):
      na pratica, a zona cuja frequencia recente e mais ESTAVEL.
    - combina com ressonancia modular leve (numeros cuja orbita M*d mod 60
      co-ocorre com os quentes recentes).
    Sem promessa de acerto — e a leitura 'caos' da serie.
    """
    fr = freq_recente(nums, idx_alvo, janela=120)
    if not fr:
        return sorted(range(1, 7))

    # zona mais estavel (menor desvio relativo de frequencia entre 2 janelas)
    fr_curta = freq_recente(nums, idx_alvo, janela=40)
    estab = {}
    for z in range(4):
        lo, hi = z * 15 + 1, z * 15 + 15
        soma_long = sum(fr.get(n, 0) for n in range(lo, hi + 1))
        soma_curt = sum(fr_curta.get(n, 0) for n in range(lo, hi + 1))
        # estabilidade = quao parecida a proporcao se mantem
        p_long = soma_long / max(sum(fr.values()), 1)
        p_curt = soma_curt / max(sum(fr_curta.values()), 1)
        estab[z] = -abs(p_long - p_curt)  # maior = mais estavel
    zona_inercial = max(estab, key=estab.get)

    # candidatos: quentes da zona inercial + quentes gerais
    lo_z, hi_z = zona_inercial * 15 + 1, zona_inercial * 15 + 15
    quentes_zona = sorted(range(lo_z, hi_z + 1), key=lambda n: -fr.get(n, 0))[:3]
    quentes_geral = [n for n, _ in fr.most_common(10)]

    # ressonancia modular leve: M=7 (um divisor comum de teste)
    M = 7
    orbita = set()
    for q in quentes_zona:
        orbita.add(((M * q) % 60) + 1)

    cand = list(dict.fromkeys(quentes_zona + list(orbita) + quentes_geral))
    return sorted(cand[:6])


def avaliar(chute: List[int], real: Set[int]) -> Tuple[int, int]:
    acertos = len(set(chute) & real)
    cs = set(chute)
    quase = sum(1 for n in real if n not in cs and ((n - 1) in cs or (n + 1) in cs))
    return acertos, quase


# ====================================================================== #
def carregar_cache(aba: str) -> Tuple[pd.DataFrame, int]:
    if not os.path.exists(CHUTES_XLSX):
        return pd.DataFrame(), 0
    try:
        xls = pd.ExcelFile(CHUTES_XLSX, engine="openpyxl")
        if aba not in xls.sheet_names:
            return pd.DataFrame(), 0
        df = xls.parse(aba)
        if df.empty or "concurso" not in df.columns:
            return pd.DataFrame(), 0
        return df, int(df["concurso"].max())
    except Exception:
        return pd.DataFrame(), 0


def _escrever_aba(aba: str, df: pd.DataFrame):
    if os.path.exists(CHUTES_XLSX):
        with pd.ExcelWriter(CHUTES_XLSX, engine="openpyxl", mode="a", if_sheet_exists="replace") as w:
            df.to_excel(w, sheet_name=aba[:31], index=False)
    else:
        with pd.ExcelWriter(CHUTES_XLSX, engine="openpyxl") as w:
            df.to_excel(w, sheet_name=aba[:31], index=False)


# ====================================================================== #
def walk_forward(df: pd.DataFrame, desde: int, rebuild: bool):
    nums = df[[f"n{i}" for i in range(1, 7)]].values
    fator = fator_massa_serie(df)
    concs = df["concurso"].astype(int).tolist()

    # cache
    if rebuild:
        cache_m, ja_m = pd.DataFrame(), set()
        cache_c, ja_c = pd.DataFrame(), set()
    else:
        dm, _ = carregar_cache(ABA_MASSAS_JOGO)
        dc, _ = carregar_cache(ABA_CAOS_JOGO)
        cache_m = dm
        cache_c = dc
        ja_m = set(dm["concurso"].astype(int)) if not dm.empty else set()
        ja_c = set(dc["concurso"].astype(int)) if not dc.empty else set()

    linhas_m, linhas_c = [], []
    ac_m, qu_m, ac_c, qu_c = [], [], [], []
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    for idx in range(len(df)):
        conc = concs[idx]
        if conc < desde:
            continue
        if idx < 60:
            continue
        real = set(int(x) for x in nums[idx])

        # MASSAS
        pm, zq, zf = palpite_massa(nums, fator, idx)
        a, q = avaliar(pm, real)
        ac_m.append(a); qu_m.append(q)
        if conc not in ja_m:
            linhas_m.append({
                "concurso": conc,
                **{f"n{i+1}": pm[i] if i < len(pm) else None for i in range(6)},
                "acertos": a, "quase_vizinhos": q,
                "zona_quente": ZONA_NOME.get(zq), "zona_fria": ZONA_NOME.get(zf),
                "timestamp": ts,
            })

        # CAOS
        pc = palpite_caos(nums, idx)
        a2, q2 = avaliar(pc, real)
        ac_c.append(a2); qu_c.append(q2)
        if conc not in ja_c:
            linhas_c.append({
                "concurso": conc,
                **{f"n{i+1}": pc[i] if i < len(pc) else None for i in range(6)},
                "acertos": a2, "quase_vizinhos": q2,
                "timestamp": ts,
            })

    # salva por-jogo (append ao cache)
    def _merge(cache, novas, aba):
        dfn = pd.DataFrame(novas)
        if cache.empty:
            final = dfn
        elif dfn.empty:
            final = cache
        else:
            final = pd.concat([cache, dfn], ignore_index=True).drop_duplicates(subset=["concurso"], keep="last")
        final = final.sort_values("concurso").reset_index(drop=True)
        _escrever_aba(aba, final)
        return final

    df_m = _merge(cache_m, linhas_m, ABA_MASSAS_JOGO)
    df_c = _merge(cache_c, linhas_c, ABA_CAOS_JOGO)

    # estatisticas
    stats = {
        "massa_media": np.mean(ac_m) if ac_m else 0,
        "massa_quase": np.mean(qu_m) if qu_m else 0,
        "caos_media": np.mean(ac_c) if ac_c else 0,
        "caos_quase": np.mean(qu_c) if qu_c else 0,
        "n_massa": len(linhas_m), "n_caos": len(linhas_c),
        "total_jogos": len([c for c in concs if c >= desde]),
    }

    # CHUTE FINAL (proximo concurso, usa todo o historico)
    proximo = concs[-1] + 1
    pm_final, zq_f, zf_f = palpite_massa(nums, fator, len(df))
    pc_final = palpite_caos(nums, len(df))

    df_mf = pd.DataFrame([{
        "concurso_alvo": proximo,
        **{f"n{i+1}": pm_final[i] if i < len(pm_final) else None for i in range(6)},
        "zona_quente_evitar": ZONA_NOME.get(zq_f),
        "zona_fria_priorizar": ZONA_NOME.get(zf_f),
        "estrategia": "Dinamica de Massas (vizinhanca + zona fria ponderada por arrecadacao)",
        "timestamp": ts,
    }])
    _escrever_aba(ABA_MASSAS_FINAL, df_mf)

    df_cf = pd.DataFrame([{
        "concurso_alvo": proximo,
        **{f"n{i+1}": pc_final[i] if i < len(pc_final) else None for i in range(6)},
        "estrategia": "Caos (zona inercial estavel + ressonancia modular M=7)",
        "timestamp": ts,
    }])
    _escrever_aba(ABA_CAOS_FINAL, df_cf)

    return stats, pm_final, pc_final, proximo, df_m, df_c


def copiar_resultado():
    try:
        import shutil
        shutil.copy2(CHUTES_XLSX, os.path.join(RESULTADO_DIR, "CHUTES_MEGA_SENA.xlsx"))
    except Exception:
        pass


def main(desde=DESDE_PADRAO, rebuild=False):
    print("=" * 64)
    print("  BACKTEST HISTORICO — Massas + Caos (chutes por jogo + final)")
    print("=" * 64)

    df = carregar()
    if df is None:
        return 1
    print(f"[..] {len(df)} concursos ({int(df['concurso'].min())} a {int(df['concurso'].max())})")

    stats, pm_final, pc_final, proximo, df_m, df_c = walk_forward(df, desde, rebuild)

    print(f"[MASSAS] walk-forward: {stats['n_massa']} novos | media {stats['massa_media']:.3f}/6 "
          f"(quase {stats['massa_quase']:.2f}) | total no cache {len(df_m)}")
    print(f"[CAOS]   walk-forward: {stats['n_caos']} novos | media {stats['caos_media']:.3f}/6 "
          f"(quase {stats['caos_quase']:.2f}) | total no cache {len(df_c)}")
    print(f"[FINAL]  concurso {proximo}:")
    print(f"         Massas: {pm_final}")
    print(f"         Caos:   {pc_final}")
    print(f"         (referencia aleatoria: 0.600/6)")

    copiar_resultado()

    print("\n[OK] Abas gravadas no CHUTES_MEGA_SENA.xlsx:")
    print(f"     {ABA_MASSAS_JOGO} / {ABA_MASSAS_FINAL}")
    print(f"     {ABA_CAOS_JOGO} / {ABA_CAOS_FINAL}")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--desde", type=int, default=DESDE_PADRAO)
    ap.add_argument("--rebuild", action="store_true")
    args = ap.parse_args()
    sys.exit(main(desde=args.desde, rebuild=args.rebuild))
