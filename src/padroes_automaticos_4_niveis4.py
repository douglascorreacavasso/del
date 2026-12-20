#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
padroes_automaticos_4_niveis.py
============================================================
"4 - Padrões automático"

Duas partes, na mesma aba:

PARTE A — Benchmark estendido dos palpites
    O benchmark tradicional só mede "acertos". Aqui calculamos
    métricas adicionais que mostram se uma estratégia produz
    palpites estruturalmente diferentes, mesmo sem aumentar
    imediatamente o número de acertos:
        - distância média (ótima) entre o palpite e o resultado
        - quantidade de dezenas a ±1 / ±2 da sorteada
        - cobertura de dezenas de cada gerador ao longo dos concursos
        - diversidade entre apostas geradas no mesmo concurso
        - calibração: a probabilidade empírica que cada gerador
          "atribui" a uma dezena (frequência com que ele a usa)
          realmente se relaciona com o nº de acertos?

PARTE B — Arquitetura de 4 níveis (padrões automáticos)
    Nível 1 -> ~500 atributos por concurso (geometria + os 15
               modelos de M + estatísticas clássicas + versões
               defasadas/rolantes no tempo)
    Nível 2 -> "Estado do concurso": PCA + K-Means reduz os ~500
               atributos a um rótulo de estado
    Nível 3 -> Detecção automática de estados recorrentes: procura
               sequências de estados (bigramas) que se repetem mais
               do que o esperado ao acaso, validado por teste de
               permutação
    Nível 4 -> Gerador automático de hipóteses: escreve, em texto,
               as hipóteses estatísticas encontradas no nível 3

Tudo é DESCRITIVO — não prevê resultados futuros. A pergunta que o
pipeline responde é: "existe alguma combinação de estados que
aparece repetidamente e se comporta de forma diferente do que um
modelo nulo (aleatório) preveria?"

INCREMENTAL / IDEMPOTENTE:
  - Se a aba já existir, os DADOS BASE já calculados (métricas por
    palpite na Parte A, atributos de nível 1 por concurso na Parte
    B) são lidos do cache e NÃO são recalculados; só os registros
    novos (palpites novos / concursos novos) são processados.
  - As ANÁLISES (diversidade, cobertura, calibração, estados,
    padrões recorrentes, hipóteses) são sempre RE-EXECUTADAS do
    zero a cada rodada, usando o conjunto completo e atualizado.

Basta executar:

    python padroes_automaticos_4_niveis.py
============================================================
"""

from __future__ import annotations

import math
from datetime import datetime
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

from scipy.spatial import ConvexHull
from scipy.optimize import linear_sum_assignment
from scipy.stats import spearmanr

from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from sklearn.cluster import KMeans

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from openpyxl.styles import Font, PatternFill, Alignment

# ============================================================
# 0) LOCALIZAÇÃO DO PROJETO
# ============================================================

def encontrar_raiz_projeto() -> Path:
    aqui = Path(__file__).resolve().parent
    candidatos = [aqui, aqui.parent, aqui.parent.parent, aqui.parent.parent.parent, Path.cwd()]

    def valido(p: Path) -> bool:
        return (p / "Resultado" / "CHUTES_MEGA_SENA.xlsx").exists() and \
               (p / "pre_processados" / "dados_brutos" / "historico_mega_sena.xlsx").exists()

    for c in candidatos:
        if valido(c):
            return c
        alvo = c / "Machine_Learning_2"
        if valido(alvo):
            return alvo

    for base in candidatos:
        if not base.exists():
            continue
        for p in base.rglob("CHUTES_MEGA_SENA.xlsx"):
            if p.parent.name == "Resultado":
                raiz = p.parent.parent
                if (raiz / "pre_processados" / "dados_brutos" / "historico_mega_sena.xlsx").exists():
                    return raiz

    raise FileNotFoundError(
        "Não encontrei a raiz do projeto (Machine_Learning_2). "
        "Coloque este script dentro da árvore do projeto (ex: em .../Machine_Learning_2/src/)."
    )


RAIZ = encontrar_raiz_projeto()
HIST_PATH = RAIZ / "pre_processados" / "dados_brutos" / "historico_mega_sena.xlsx"
# [DEST-FIX] salva no CHUTES principal (dados_brutos) e copia pro Resultado
CHUTES_PATH = RAIZ / "pre_processados" / "dados_brutos" / "CHUTES_MEGA_SENA.xlsx"
RESULTADO_PATH = RAIZ / "Resultado" / "CHUTES_MEGA_SENA.xlsx"
# fallback: se o principal nao existir ainda, usa o do Resultado como base
if not CHUTES_PATH.exists() and RESULTADO_PATH.exists():
    try:
        import shutil as _sh
        CHUTES_PATH.parent.mkdir(parents=True, exist_ok=True)
        _sh.copy2(RESULTADO_PATH, CHUTES_PATH)
    except Exception:
        pass
ABA_NOME = "Padroes_Automaticos_4Niveis"
ABA_PALPITES = "DATASET1"

MARCADOR_PALPITES = "###TABELA_METRICAS_PALPITES###"
MARCADOR_ATRIBUTOS = "###TABELA_ATRIBUTOS_BASE_L1###"

N_ESTADOS = 20          # nº de "estados de concurso" (K-Means, nível 2)
N_COMPONENTES_PCA = 20  # denoising antes do K-Means
MIN_SUPORTE_PADRAO = 5  # nº mínimo de ocorrências para considerar um bigrama de estados
LIFT_MINIMO = 1.4       # razão observado/esperado mínima para virar "hipótese"
N_PERMUTACOES = 200     # teste de permutação (nível 3/4)
TOP_HIPOTESES = 20

print(f"[INFO] Raiz do projeto detectada : {RAIZ}")
print(f"[INFO] Histórico                 : {HIST_PATH}")
print(f"[INFO] Excel de destino          : {CHUTES_PATH}")

PRIMOS_1_60 = {2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59}


# ============================================================
# 1) LEITURA DO HISTÓRICO E DOS PALPITES
# ============================================================

def carregar_historico() -> pd.DataFrame:
    df = pd.read_excel(HIST_PATH, sheet_name=0)
    col_conc, col_data, col_dez = "Concurso", "Data Sorteio", "Números Sorteados"
    registros = []
    for _, row in df.iterrows():
        try:
            concurso = int(row[col_conc])
            dezenas = sorted(int(x.strip()) for x in str(row[col_dez]).split(","))
            if len(dezenas) != 6:
                continue
            data_raw = row[col_data]
            if isinstance(data_raw, (datetime, pd.Timestamp)):
                data = pd.Timestamp(data_raw).to_pydatetime()
            else:
                data = datetime.strptime(str(data_raw).strip(), "%d/%m/%Y")
            registros.append({"concurso": concurso, "data": data, "dezenas": dezenas})
        except Exception:
            continue
    out = pd.DataFrame(registros).sort_values("concurso").reset_index(drop=True)
    if out.empty:
        raise RuntimeError("Não foi possível ler nenhum concurso válido do histórico.")
    return out


def carregar_palpites() -> pd.DataFrame:
    wb = load_workbook(CHUTES_PATH, data_only=True)
    if ABA_PALPITES not in wb.sheetnames:
        print(f"[AVISO] Aba '{ABA_PALPITES}' não encontrada; Parte A (métricas de palpites) será pulada.")
        return pd.DataFrame()
    df = pd.read_excel(CHUTES_PATH, sheet_name=ABA_PALPITES)
    necessarias = {"concurso", "jogo_str", "n1", "n2", "n3", "n4", "n5", "n6",
                    "numero_acertos", "nome_gerador"}
    if not necessarias.issubset(df.columns):
        print(f"[AVISO] Aba '{ABA_PALPITES}' não tem as colunas esperadas; Parte A será pulada.")
        return pd.DataFrame()
    return df


# ============================================================
# 2) CACHE GENÉRICO (ler tabela marcada dentro da aba)
# ============================================================

def ler_tabela_existente(caminho_xlsx: Path, aba: str, marcador: str) -> pd.DataFrame:
    if not caminho_xlsx.exists():
        return pd.DataFrame()
    wb = load_workbook(caminho_xlsx, data_only=True)
    if aba not in wb.sheetnames:
        return pd.DataFrame()
    ws = wb[aba]
    linha_marcador = None
    for row in ws.iter_rows(min_col=1, max_col=1):
        if row[0].value == marcador:
            linha_marcador = row[0].row
            break
    if linha_marcador is None:
        return pd.DataFrame()

    header_row = linha_marcador + 1
    headers, c = [], 1
    while True:
        v = ws.cell(row=header_row, column=c).value
        if v is None:
            break
        headers.append(v)
        c += 1
    if not headers:
        return pd.DataFrame()

    dados, r = [], header_row + 1
    while True:
        primeiro = ws.cell(row=r, column=1).value
        if primeiro is None:
            break
        dados.append([ws.cell(row=r, column=ci + 1).value for ci in range(len(headers))])
        r += 1
    return pd.DataFrame(dados, columns=headers)


# ============================================================
# PARTE A — MÉTRICAS ESTENDIDAS DOS PALPITES
# ============================================================

def metricas_palpite(palpite: list[int], resultado: list[int]) -> dict:
    palpite = sorted(palpite)
    resultado = sorted(resultado)
    # distância ótima (assignment bipartido que minimiza a soma das diferenças absolutas)
    custo = np.abs(np.array(palpite)[:, None] - np.array(resultado)[None, :])
    linhas, colunas = linear_sum_assignment(custo)
    distancia_otima = float(custo[linhas, colunas].sum() / 6.0)

    qty_pm1, qty_pm2 = 0, 0
    for p in palpite:
        if p in resultado:
            continue
        diffs = [abs(p - r) for r in resultado]
        dmin = min(diffs)
        if dmin == 1:
            qty_pm1 += 1
        elif dmin == 2:
            qty_pm2 += 1

    return {"distancia_otima": distancia_otima, "qty_pm1": qty_pm1, "qty_pm2": qty_pm2}


def parte_a_metricas_palpites(hist: pd.DataFrame, palpites: pd.DataFrame):
    if palpites.empty:
        return pd.DataFrame(), {}, pd.DataFrame(), pd.DataFrame()

    resultado_por_concurso = {int(row["concurso"]): row["dezenas"] for _, row in hist.iterrows()}

    cache = ler_tabela_existente(CHUTES_PATH, ABA_NOME, MARCADOR_PALPITES)
    if not cache.empty:
        cache["concurso"] = cache["concurso"].astype(int)
        chaves_prontas = set(zip(cache["concurso"], cache["jogo_str"]))
        print(f"[INFO] Parte A: {len(chaves_prontas)} palpite(s) já com métricas calculadas (cache).")
    else:
        chaves_prontas = set()
        print("[INFO] Parte A: nenhum cache anterior. Calculando do zero.")

    novas_linhas = []
    for _, row in palpites.iterrows():
        chave = (int(row["concurso"]), row["jogo_str"])
        if chave in chaves_prontas:
            continue
        resultado = resultado_por_concurso.get(int(row["concurso"]))
        if resultado is None:
            continue
        m = metricas_palpite([row["n1"], row["n2"], row["n3"], row["n4"], row["n5"], row["n6"]], resultado)
        novas_linhas.append({
            "concurso": int(row["concurso"]), "jogo_str": row["jogo_str"],
            "nome_gerador": row["nome_gerador"], "numero_acertos": float(row["numero_acertos"]),
            **m,
        })
    print(f"[INFO] Parte A: {len(novas_linhas)} palpite(s) novo(s) calculado(s) nesta execução.")

    df_novos = pd.DataFrame(novas_linhas)
    if not cache.empty:
        for col in ["numero_acertos", "distancia_otima", "qty_pm1", "qty_pm2"]:
            if col in cache.columns:
                cache[col] = pd.to_numeric(cache[col], errors="coerce")
        df_metricas = pd.concat([cache, df_novos], ignore_index=True) if not df_novos.empty else cache.copy()
    else:
        df_metricas = df_novos.copy()
    df_metricas = df_metricas.drop_duplicates(subset=["concurso", "jogo_str"]).reset_index(drop=True)

    # ---- diversidade: dissimilaridade média (Jaccard) entre palpites do mesmo concurso+gerador ----
    diversidades = []
    chave_grupo = palpites.groupby(["concurso", "nome_gerador"])
    for (concurso, gerador), grupo in chave_grupo:
        if len(grupo) < 2:
            continue
        conjuntos = [set(g) for g in grupo[["n1", "n2", "n3", "n4", "n5", "n6"]].values.tolist()]
        dists = []
        for a, b in combinations(conjuntos, 2):
            jacc = 1.0 - len(a & b) / len(a | b)
            dists.append(jacc)
        diversidades.append({"concurso": int(concurso), "nome_gerador": gerador,
                              "n_palpites": len(grupo), "diversidade_media_jaccard": float(np.mean(dists))})
    df_diversidade_detalhe = pd.DataFrame(diversidades)
    diversidade_por_gerador = (df_diversidade_detalhe.groupby("nome_gerador")["diversidade_media_jaccard"]
                                .mean().round(4) if not df_diversidade_detalhe.empty else pd.Series(dtype=float))

    # ---- cobertura: % das 60 dezenas usadas por cada gerador em todos os seus palpites ----
    cobertura = {}
    for gerador, grupo in palpites.groupby("nome_gerador"):
        usados = set()
        for cols in grupo[["n1", "n2", "n3", "n4", "n5", "n6"]].values.tolist():
            usados.update(cols)
        cobertura[gerador] = round(100.0 * len(usados) / 60.0, 2)

    # ---- calibração: probabilidade empírica (frequência) atribuída pelo gerador x acertos reais ----
    calibracao_resumo = []
    calibracao_bins = []
    for gerador, grupo in palpites.groupby("nome_gerador"):
        freq = {}
        for cols in grupo[["n1", "n2", "n3", "n4", "n5", "n6"]].values.tolist():
            for n in cols:
                freq[n] = freq.get(n, 0) + 1
        total_picks = sum(freq.values())
        prob_empirica = {n: c / total_picks for n, c in freq.items()}

        probs_medias, acertos = [], []
        for cols, ac in zip(grupo[["n1", "n2", "n3", "n4", "n5", "n6"]].values.tolist(), grupo["numero_acertos"]):
            probs_medias.append(float(np.mean([prob_empirica.get(n, 0.0) for n in cols])))
            acertos.append(float(ac))

        if len(set(probs_medias)) > 1 and len(probs_medias) >= 5:
            rho, p_valor = spearmanr(probs_medias, acertos)
        else:
            rho, p_valor = float("nan"), float("nan")
        calibracao_resumo.append({
            "nome_gerador": gerador, "n_palpites": len(grupo),
            "correlacao_spearman_prob_vs_acertos": round(float(rho), 4) if rho == rho else "n/d",
            "p_valor": round(float(p_valor), 4) if p_valor == p_valor else "n/d",
        })

        # bins de probabilidade (quartis) -> média de acertos em cada bin
        if len(probs_medias) >= 8:
            serie = pd.Series(probs_medias)
            try:
                bins = pd.qcut(serie, q=4, duplicates="drop")
                tmp = pd.DataFrame({"bin": bins, "acertos": acertos})
                media_por_bin = tmp.groupby("bin", observed=True)["acertos"].mean()
                for intervalo, media in media_por_bin.items():
                    calibracao_bins.append({"nome_gerador": gerador, "faixa_probabilidade": str(intervalo),
                                             "media_acertos": round(float(media), 4)})
            except Exception:
                pass

    df_calibracao_resumo = pd.DataFrame(calibracao_resumo)
    df_calibracao_bins = pd.DataFrame(calibracao_bins)

    resultado_agregado = {
        "cobertura": cobertura,
        "diversidade_por_gerador": diversidade_por_gerador,
    }
    return df_metricas, resultado_agregado, df_calibracao_resumo, df_calibracao_bins


# ============================================================
# PARTE B — 4 NÍVEIS: ATRIBUTOS -> ESTADO -> PADRÕES -> HIPÓTESES
# ============================================================

def posicao_cartela(numero: int) -> tuple[float, float]:
    n = numero - 1
    return float((n % 10) + 1), float((n // 10) + 1)


def raiz_digital(n: int) -> int:
    n = abs(int(n))
    if n == 0:
        return 0
    r = n % 9
    return 9 if r == 0 else r


def atributos_nivel1(dezenas: list[int], concurso: int, data: datetime,
                      dezenas_anteriores: list[int] | None) -> dict:
    d = sorted(dezenas)
    pts = np.array([posicao_cartela(x) for x in d])
    xs, ys = pts[:, 0], pts[:, 1]

    soma = sum(d)
    produto = 1
    for v in d:
        produto *= v
    diffs = [d[i + 1] - d[i] for i in range(5)]

    centro_x, centro_y = float(xs.mean()), float(ys.mean())
    largura = float(xs.max() - xs.min())
    altura = float(ys.max() - ys.min())
    try:
        hull = ConvexHull(pts)
        area = float(hull.volume)
        perimetro = float(hull.area)
    except Exception:
        area = max(largura * altura * 0.5, 1e-6)
        perimetro = float(2 * (largura + altura))

    pares_pts = list(combinations(range(6), 2))
    distancias = np.array([np.linalg.norm(pts[i] - pts[j]) for i, j in pares_pts])

    # --- 15 modelos de M (reaproveitados como atributos) ---
    Cx, Cy = centro_x, centro_y
    angulo = math.atan2(Cy, Cx)
    raios = np.sqrt((xs - Cx) ** 2 + (ys - Cy) ** 2)
    raio_medio = float(raios.mean())
    I_inercia = float(np.sum(raios ** 2))
    contagem = np.zeros(4)
    for x, y in pts:
        idx = (1 if x >= 6 else 0) + (2 if y >= 4 else 0)
        contagem[idx] += 1
    probs = contagem / 6.0
    entropia = float(-sum(p * math.log2(p) for p in probs if p > 0))
    autovalores_D = sorted(np.linalg.eigvalsh(
        np.linalg.norm(pts[:, None, :] - pts[None, :, :], axis=2)), reverse=True)
    lam1, lam2, lam3 = autovalores_D[0], autovalores_D[1], autovalores_D[2]
    espectro = np.abs(np.fft.fft(np.array(d, dtype=float)))
    energia_fft = float(sum(v ** 2 for v in sorted(espectro, reverse=True)[:5]))
    vecs = pts[1:] - pts[:-1]
    ang_seg = np.arctan2(vecs[:, 1], vecs[:, 0])
    curvatura = float(np.sum(np.diff(ang_seg) ** 2)) if len(ang_seg) > 1 else 0.0

    MOD = 250
    dia = data.day
    numerologia = raiz_digital(dia)
    M1 = soma % MOD
    M2 = produto % MOD
    M3 = (numerologia * soma) % MOD
    M4 = int(sum(d[i] ** ((i % 4) + 2) for i in range(6)) + concurso) % MOD
    M5 = int(sum(diffs[i] ** (i + 2) for i in range(len(diffs)))) % MOD
    M6 = int(math.floor(Cx ** 2 + Cy ** 3 + raio_medio ** 2 + angulo)) % MOD
    M7 = int(math.floor(I_inercia * 100)) % MOD
    M8 = int(math.floor(entropia * 1000)) % MOD
    M9 = int(math.floor(perimetro * 10)) % MOD
    M10 = int(math.floor(lam1 + 2 * lam2 + 5 * lam3)) % MOD
    M11 = int(math.floor(area * perimetro)) % MOD
    M12 = int(math.floor(energia_fft)) % MOD
    M13 = int(math.floor(curvatura * 100)) % MOD
    M14 = int(math.floor(distancias.std() * 1000)) % MOD
    M15 = int(math.floor(37 * I_inercia + 19 * area + 13 * perimetro + 29 * lam1 +
                          17 * energia_fft + 31 * entropia + 23 * curvatura)) % MOD

    # --- estatísticas clássicas ---
    pares_n = sum(1 for x in d if x % 2 == 0)
    impares_n = 6 - pares_n
    primos_n = sum(1 for x in d if x in PRIMOS_1_60)
    mult3 = sum(1 for x in d if x % 3 == 0)
    mult5 = sum(1 for x in d if x % 5 == 0)
    baixos = sum(1 for x in d if x <= 30)
    altos = 6 - baixos
    sequenciais = sum(1 for i in range(5) if d[i + 1] - d[i] == 1)
    repetidos_anterior = (len(set(d) & set(dezenas_anteriores)) if dezenas_anteriores else 0)
    soma_digitos = sum(int(c) for x in d for c in str(x))

    return {
        "soma": soma, "media": soma / 6.0, "desvio_padrao": float(np.std(d)),
        "amplitude": d[-1] - d[0], "minimo": d[0], "maximo": d[-1],
        "pares": pares_n, "impares": impares_n, "primos": primos_n,
        "mult3": mult3, "mult5": mult5, "baixos": baixos, "altos": altos,
        "sequenciais": sequenciais, "repetidos_anterior": repetidos_anterior,
        "soma_digitos": soma_digitos,
        "area_hull": area, "perimetro": perimetro, "largura": largura, "altura": altura,
        "centro_x": centro_x, "centro_y": centro_y,
        "dist_media": float(distancias.mean()), "dist_max": float(distancias.max()),
        "dist_min": float(distancias.min()), "dist_desvio": float(distancias.std()),
        "M1": M1, "M2": M2, "M3": M3, "M4": M4, "M5": M5, "M6": M6, "M7": M7, "M8": M8,
        "M9": M9, "M10": M10, "M11": M11, "M12": M12, "M13": M13, "M14": M14, "M15": M15,
    }


CAMPOS_NIVEL1 = [
    "soma", "media", "desvio_padrao", "amplitude", "minimo", "maximo",
    "pares", "impares", "primos", "mult3", "mult5", "baixos", "altos",
    "sequenciais", "repetidos_anterior", "soma_digitos",
    "area_hull", "perimetro", "largura", "altura", "centro_x", "centro_y",
    "dist_media", "dist_max", "dist_min", "dist_desvio",
] + [f"M{i}" for i in range(1, 16)]


def expandir_para_500_atributos(df_base: pd.DataFrame) -> pd.DataFrame:
    """Nível 1: expande os atributos-base com defasagens (lags) e estatísticas
    móveis (rolling) ao longo da sequência cronológica de concursos, até
    atingir/ultrapassar ~500 atributos."""
    base = df_base[CAMPOS_NIVEL1].astype(float).reset_index(drop=True)
    partes = [base.add_suffix("__atual")]
    for lag in range(1, 6):
        partes.append(base.shift(lag).add_suffix(f"__lag{lag}"))
    for janela in (3, 5, 10, 20):
        partes.append(base.rolling(janela, min_periods=1).mean().add_suffix(f"__media{janela}"))
        partes.append(base.rolling(janela, min_periods=1).std().add_suffix(f"__desvio{janela}"))
    largo = pd.concat(partes, axis=1)
    largo = largo.bfill().fillna(0.0)
    return largo


def parte_b_padroes_automaticos(hist: pd.DataFrame):
    cache = ler_tabela_existente(CHUTES_PATH, ABA_NOME, MARCADOR_ATRIBUTOS)
    if not cache.empty:
        cache["concurso"] = cache["concurso"].astype(int)
        concursos_prontos = set(cache["concurso"].tolist())
        print(f"[INFO] Parte B: {len(concursos_prontos)} concurso(s) já com atributos de nível 1 (cache).")
    else:
        concursos_prontos = set()
        print("[INFO] Parte B: nenhum cache anterior. Calculando do zero.")

    hist_ordenado = hist.sort_values("concurso").reset_index(drop=True)
    novas_linhas = []
    for i, row in hist_ordenado.iterrows():
        if int(row["concurso"]) in concursos_prontos:
            continue
        dez_ant = hist_ordenado.iloc[i - 1]["dezenas"] if i > 0 else None
        atrib = atributos_nivel1(row["dezenas"], int(row["concurso"]), row["data"], dez_ant)
        atrib["concurso"] = int(row["concurso"])
        atrib["data"] = row["data"].strftime("%d/%m/%Y")
        atrib["dezenas"] = ", ".join(f"{n:02d}" for n in row["dezenas"])
        novas_linhas.append(atrib)
    print(f"[INFO] Parte B: {len(novas_linhas)} concurso(s) novo(s) calculado(s) nesta execução.")

    df_novos = pd.DataFrame(novas_linhas)
    if not cache.empty:
        for col in CAMPOS_NIVEL1:
            if col in cache.columns:
                cache[col] = pd.to_numeric(cache[col], errors="coerce")
        df_base = pd.concat([cache, df_novos], ignore_index=True) if not df_novos.empty else cache.copy()
    else:
        df_base = df_novos.copy()
    df_base = df_base.drop_duplicates(subset="concurso").sort_values("concurso").reset_index(drop=True)

    # ---- Nível 1: atributos expandidos (~500) ----
    X_wide = expandir_para_500_atributos(df_base)
    n_atributos = X_wide.shape[1]
    print(f"[INFO] Nível 1: {n_atributos} atributos por concurso ({len(df_base)} concursos).")

    # ---- Nível 2: estado do concurso (PCA + K-Means) ----
    Xz = StandardScaler().fit_transform(X_wide.to_numpy())
    n_comp = min(N_COMPONENTES_PCA, Xz.shape[0] - 1, Xz.shape[1])
    Xp = PCA(n_components=n_comp, random_state=42).fit_transform(Xz)
    k = min(N_ESTADOS, len(df_base))
    estados = KMeans(n_clusters=k, n_init=10, random_state=42).fit_predict(Xp)
    df_base["estado"] = estados

    # ---- Nível 3: detecção automática de estados recorrentes (bigramas) ----
    seq = df_base["estado"].to_numpy()
    concursos_seq = df_base["concurso"].to_numpy()

    def contar_bigramas(sequencia):
        contagem_estado = pd.Series(sequencia).value_counts()
        n_total = len(sequencia)
        contagem_bigrama = {}
        for a, b in zip(sequencia[:-1], sequencia[1:]):
            contagem_bigrama[(a, b)] = contagem_bigrama.get((a, b), 0) + 1
        linhas = []
        for (a, b), obs in contagem_bigrama.items():
            esperado = (contagem_estado.get(a, 0) * contagem_estado.get(b, 0)) / max(n_total, 1)
            lift = obs / esperado if esperado > 0 else float("inf")
            linhas.append((a, b, obs, esperado, lift))
        return linhas

    bigramas_obs = contar_bigramas(seq)
    padroes_significativos = [
        row for row in bigramas_obs
        if row[2] >= MIN_SUPORTE_PADRAO and (row[4] >= LIFT_MINIMO or row[4] <= 1 / LIFT_MINIMO)
    ]
    padroes_significativos.sort(key=lambda r: r[2] * abs(math.log(r[4] + 1e-9)), reverse=True)

    # teste de permutação: quantos padrões "significativos" surgem por puro acaso?
    rng = np.random.RandomState(42)
    n_sig_nulo = []
    for _ in range(N_PERMUTACOES):
        embaralhado = rng.permutation(seq)
        big = contar_bigramas(embaralhado)
        n_sig = sum(1 for row in big if row[2] >= MIN_SUPORTE_PADRAO and
                    (row[4] >= LIFT_MINIMO or row[4] <= 1 / LIFT_MINIMO))
        n_sig_nulo.append(n_sig)
    n_sig_nulo = np.array(n_sig_nulo)
    n_sig_observado = len(padroes_significativos)
    p_valor_global = float(np.mean(n_sig_nulo >= n_sig_observado))

    # ---- Nível 4: gerador automático de hipóteses (texto) ----
    hipoteses = []
    for (a, b, obs, esperado, lift) in padroes_significativos[:TOP_HIPOTESES]:
        exemplos = []
        for i in range(len(seq) - 1):
            if seq[i] == a and seq[i + 1] == b:
                exemplos.append(int(concursos_seq[i]))
            if len(exemplos) >= 3:
                break
        direcao = "mais" if lift >= 1 else "menos"
        texto = (f"Hipótese: o estado {a} tende a ser seguido pelo estado {b} "
                 f"{direcao} do que o esperado ao acaso (observado {obs}x, esperado {esperado:.1f}x, "
                 f"lift={lift:.2f}). Exemplos de concursos onde ocorreu essa transição: "
                 f"{', '.join(str(c) for c in exemplos)}.")
        hipoteses.append({
            "estado_origem": int(a), "estado_destino": int(b), "observado": int(obs),
            "esperado": round(float(esperado), 2), "lift": round(float(lift), 3),
            "exemplos_concursos": ", ".join(str(c) for c in exemplos), "hipotese_texto": texto,
        })
    df_hipoteses = pd.DataFrame(hipoteses)

    distribuicao_estados = df_base["estado"].value_counts().sort_index()

    resumo_niveis = {
        "n_atributos_nivel1": n_atributos,
        "n_estados": k,
        "n_bigramas_totais": len(bigramas_obs),
        "n_padroes_significativos": n_sig_observado,
        "p_valor_permutacao": p_valor_global,
        "media_padroes_no_acaso": float(n_sig_nulo.mean()),
    }

    return df_base, distribuicao_estados, df_hipoteses, resumo_niveis


# ============================================================
# 3) GRAVAÇÃO NO EXCEL
# ============================================================

def main():
    hist = carregar_historico()
    print(f"[INFO] {len(hist)} concursos disponíveis no histórico "
          f"({hist['concurso'].min()} a {hist['concurso'].max()}).")
    palpites = carregar_palpites()

    df_metricas, agregados_a, df_calib_resumo, df_calib_bins = parte_a_metricas_palpites(hist, palpites)
    df_base, distribuicao_estados, df_hipoteses, resumo_niveis = parte_b_padroes_automaticos(hist)

    if not CHUTES_PATH.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {CHUTES_PATH}")

    wb = load_workbook(CHUTES_PATH)
    if ABA_NOME in wb.sheetnames:
        del wb[ABA_NOME]
    ws = wb.create_sheet(ABA_NOME)

    titulo_font = Font(bold=True, size=14, color="1F4E78")
    sub_font = Font(bold=True, size=11, color="FFFFFF")
    sub_fill = PatternFill("solid", fgColor="1F4E78")
    hdr_font = Font(bold=True)
    hdr_fill = PatternFill("solid", fgColor="D9E1F2")

    def bloco_titulo(texto, linha, ate_coluna):
        ws.cell(row=linha, column=1, value=texto)
        ws.cell(row=linha, column=1).font = sub_font
        ws.cell(row=linha, column=1).fill = sub_fill
        ws.merge_cells(f"A{linha}:{get_column_letter(ate_coluna)}{linha}")

    def escrever_df(df, linha_inicio, titulo, ate_coluna=None, largura_texto_col=None):
        if df is None or df.empty:
            bloco_titulo(f"{titulo} (sem dados)", linha_inicio, ate_coluna or 6)
            return linha_inicio + 2
        ate_coluna = ate_coluna or len(df.columns)
        bloco_titulo(titulo, linha_inicio, ate_coluna)
        for c, hcol in enumerate(df.columns, start=1):
            cell = ws.cell(row=linha_inicio + 1, column=c, value=str(hcol))
            cell.font = hdr_font
            cell.fill = hdr_fill
        for r_idx, row in df.reset_index(drop=True).iterrows():
            r = linha_inicio + 2 + r_idx
            for c_idx, col in enumerate(df.columns, start=1):
                val = row[col]
                if isinstance(val, (np.floating,)):
                    val = round(float(val), 4)
                elif isinstance(val, (np.integer,)):
                    val = int(val)
                ws.cell(row=r, column=c_idx, value=val)
        return linha_inicio + 3 + len(df)

    def escrever_df_com_marcador(df, titulo, marcador, linha_inicio, ate_coluna=None):
        """Como escrever_df, mas grava o MARCADOR numa linha própria logo abaixo do
        título e ANTES do cabeçalho, para que a leitura de cache (que espera o
        cabeçalho exatamente 1 linha abaixo do marcador) nunca seja sobrescrita
        pelo título em execuções futuras."""
        bloco_titulo(titulo, linha_inicio, ate_coluna or (len(df.columns) if df is not None and not df.empty else 6))
        linha_marcador = linha_inicio + 1
        ws.cell(row=linha_marcador, column=1, value=marcador)
        if df is None or df.empty:
            return linha_marcador + 2
        for c, hcol in enumerate(df.columns, start=1):
            cell = ws.cell(row=linha_marcador + 1, column=c, value=str(hcol))
            cell.font = hdr_font
            cell.fill = hdr_fill
        for r_idx, row in df.reset_index(drop=True).iterrows():
            r = linha_marcador + 2 + r_idx
            for c_idx, col in enumerate(df.columns, start=1):
                val = row[col]
                if isinstance(val, (np.floating,)):
                    val = round(float(val), 4)
                elif isinstance(val, (np.integer,)):
                    val = int(val)
                ws.cell(row=r, column=c_idx, value=val)
        return linha_marcador + 2 + len(df) + 1

    ws["A1"] = "Padrões Automáticos — Benchmark estendido dos palpites + Arquitetura de 4 níveis"
    ws["A1"].font = titulo_font
    ws["A2"] = (f"Gerado em {datetime.now().strftime('%d/%m/%Y %H:%M')} | "
                f"{len(hist)} concursos no histórico | {len(palpites)} palpites carregados")
    ws["A2"].font = Font(italic=True, size=9, color="555555")
    linha = 4

    # ============== PARTE A ==============
    bloco_titulo("PARTE A — Benchmark estendido dos palpites (além de 'acertos')", linha, 10)
    linha += 2

    if agregados_a:
        cobertura = agregados_a["cobertura"]
        diversidade = agregados_a["diversidade_por_gerador"]
        df_cobertura = pd.DataFrame([
            {"nome_gerador": g, "cobertura_pct_das_60_dezenas": v} for g, v in cobertura.items()
        ])
        df_diversidade = (diversidade.reset_index().rename(
            columns={"index": "nome_gerador", "diversidade_media_jaccard": "diversidade_media_jaccard"})
            if not diversidade.empty else pd.DataFrame())

        linha = escrever_df(df_cobertura, linha, "Cobertura de dezenas por gerador (% das 60 dezenas já usadas)")
        linha = escrever_df(df_diversidade, linha, "Diversidade média entre palpites do mesmo concurso (Jaccard)")
        linha = escrever_df(df_calib_resumo, linha,
                             "Calibração: correlação entre probabilidade empírica atribuída e acertos reais")
        linha = escrever_df(df_calib_bins, linha, "Calibração detalhada: acertos médios por faixa de probabilidade")
    else:
        bloco_titulo("Aba de palpites não encontrada — Parte A não calculada.", linha, 6)
        linha += 2

    linha += 1
    linha = escrever_df_com_marcador(df_metricas, "Métricas por palpite (cache — distância ótima, ±1, ±2)",
                                      MARCADOR_PALPITES, linha)
    linha += 2

    # ============== PARTE B ==============
    bloco_titulo("PARTE B — Arquitetura de 4 níveis (atributos -> estado -> padrões -> hipóteses)", linha, 10)
    linha += 2

    resumo_txt = [
        ("Nível 1 — nº de atributos por concurso", resumo_niveis["n_atributos_nivel1"]),
        ("Nível 2 — nº de estados de concurso (K-Means)", resumo_niveis["n_estados"]),
        ("Nível 3 — nº de bigramas de estados observados", resumo_niveis["n_bigramas_totais"]),
        ("Nível 3 — nº de padrões considerados significativos "
         f"(suporte>={MIN_SUPORTE_PADRAO}, lift>={LIFT_MINIMO})", resumo_niveis["n_padroes_significativos"]),
        ("Nível 3 — média de padrões 'significativos' encontrados ao acaso "
         f"({N_PERMUTACOES} permutações)", round(resumo_niveis["media_padroes_no_acaso"], 2)),
        ("Nível 3 — p-valor do teste de permutação (padrões observados vs. acaso)",
         round(resumo_niveis["p_valor_permutacao"], 4)),
    ]
    bloco_titulo("Resumo dos 4 níveis", linha, 6)
    linha += 1
    for label, val in resumo_txt:
        ws.cell(row=linha, column=1, value=label)
        ws.cell(row=linha, column=4, value=val)
        linha += 1
    linha += 1

    df_dist_estados = distribuicao_estados.reset_index()
    df_dist_estados.columns = ["estado", "qtde_concursos"]
    linha = escrever_df(df_dist_estados, linha, "Nível 2 — distribuição de concursos por estado")

    linha = escrever_df(
        df_hipoteses, linha,
        f"Nível 4 — hipóteses geradas automaticamente (top {TOP_HIPOTESES} padrões de estado mais fortes)",
        ate_coluna=7
    )

    linha += 1
    colunas_cache_b = ["concurso", "data", "dezenas"] + CAMPOS_NIVEL1 + ["estado"]
    df_base_export = df_base[colunas_cache_b].sort_values("concurso", ascending=False)
    linha = escrever_df_com_marcador(df_base_export, "Atributos de nível 1 por concurso (cache)",
                                      MARCADOR_ATRIBUTOS, linha)

    for c in range(1, 12):
        ws.column_dimensions[get_column_letter(c)].width = 16
    ws.column_dimensions["A"].width = 60
    for c in [ws.cell(row=1, column=1)]:
        pass

    wb.save(CHUTES_PATH)
    print(f"[OK] Aba '{ABA_NOME}' gravada com sucesso em: {CHUTES_PATH}")
    print(f"[OK] Parte A: {len(df_metricas)} palpites com métricas | "
          f"Parte B: {len(df_base)} concursos, {resumo_niveis['n_atributos_nivel1']} atributos, "
          f"{resumo_niveis['n_estados']} estados, {resumo_niveis['n_padroes_significativos']} padrões, "
          f"p={resumo_niveis['p_valor_permutacao']:.4f}.")


if __name__ == "__main__":
    main()


# [DEST-FIX] copia o CHUTES principal para o Resultado/ (mantem os dois em sincronia)
def _copiar_para_resultado():
    try:
        import shutil as _sh
        if CHUTES_PATH.exists():
            RESULTADO_PATH.parent.mkdir(parents=True, exist_ok=True)
            _sh.copy2(CHUTES_PATH, RESULTADO_PATH)
    except Exception:
        pass

try:
    _copiar_para_resultado()
except Exception:
    pass
