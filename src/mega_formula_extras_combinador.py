# -*- coding: utf-8 -*-
"""
mega_formula_extras_combinador.py
=================================
ETAPAS EXTRAS DA MEGA FORMULA — rodam DEPOIS dos 8 scripts originais.

ETAPA 5 — combinacao de chutes:
    Le os 9 palpites do debate IA (Regra13 + DATASET1 do debate) e gera
    3 VARIACOES combinando padroes:
      Var A — Frequencia global + Momentum recente + Atraso
      Var B — Padrao por DIA DA SEMANA (terca/sabado) + faixa de ACUMULADO
      Var C — Grid espacial 6x10 + co-ocorrencia historica

ETAPA 6 — engenharia reversa pela formula:
    Usa os pesos W_base de TESTES_AGRUPAMENTO.xlsx + dados astrais do dia
    ALVO (proximo sorteio) + sorteio anterior para extrapolar 6 numeros
    candidatos. Esta e a Var D.

SAIDA:
    dados_sena/CHUTES_MEGA_SENA.xlsx — aba MegaFormula_Combinado (NOVA)
    Os 9 chutes do debate + 4 variacoes combinadas + marcacao de acertos
    em AMARELO quando o concurso ja ocorreu (backtest), VERDE quando e
    para o proximo sorteio (preditivo).

Roda standalone do diretorio raiz do projeto:
    python mega_formula_extras_combinador.py
"""

from __future__ import annotations

# [REORG] cwd-fix — sobe um nivel se rodando direto, garante cwd na raiz do projeto
import os as _os_reorg
_os_reorg.chdir(_os_reorg.path.dirname(_os_reorg.path.dirname(_os_reorg.path.abspath(__file__))))


import os
import sys
import math
import logging
import datetime
from collections import Counter
from typing import Dict, List, Set, Tuple, Optional

# ------------------------------------------------------------------ #
# Imports protegidos                                                  #
# ------------------------------------------------------------------ #
try:
    import pandas as pd
    import numpy as np
    from openpyxl import load_workbook, Workbook
    from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
except ImportError as e:
    print(f"[ERRO] Dependencia faltando: {e}")
    print("       Rode: pip install pandas numpy openpyxl")
    sys.exit(1)

# ------------------------------------------------------------------ #
# Configuracao                                                        #
# ------------------------------------------------------------------ #
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [extras] %(levelname)s: %(message)s",
)
log = logging.getLogger("mega_extras")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # [REORG] sobe de src/ p/ raiz

# entradas
DADOS_SENA_DIR     = os.path.join(BASE_DIR, "pre_processados", "dados_brutos")
DADOS_MOPS_DIR     = os.path.join(BASE_DIR, "pre_processados", "dados_formulas")
DADOS_PROC_DIR     = os.path.join(BASE_DIR, "pre_processados", "dados_processados")
HISTORICO_SIMPLES  = os.path.join(DADOS_SENA_DIR, "historico_mega_sena.xlsx")
HISTORICO_COMPLETO = os.path.join(DADOS_MOPS_DIR, "mega_historico_completo.xlsx")
PALPITES_FORMULA   = os.path.join(DADOS_MOPS_DIR, "mega_palpites_regra13.xlsx")
PESOS_AGRUPAMENTO  = os.path.join(DADOS_MOPS_DIR, "TESTES_AGRUPAMENTO.xlsx")

# saidas
RESULTADO_DIR      = os.path.join(BASE_DIR, "Resultado")
CHUTES_XLSX        = os.path.join(DADOS_SENA_DIR, "CHUTES_MEGA_SENA.xlsx")

os.makedirs(RESULTADO_DIR, exist_ok=True)
os.makedirs(DADOS_SENA_DIR, exist_ok=True)
os.makedirs(DADOS_PROC_DIR, exist_ok=True)

# estilos
FILL_AMARELO = PatternFill(start_color="FFFF00", end_color="FFFF00", fill_type="solid")
FILL_VERDE   = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
FILL_HEADER  = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
FILL_SECAO_A = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
FILL_SECAO_B = PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid")
FONT_HEADER  = Font(color="FFFFFF", bold=True, size=11)
FONT_TITULO  = Font(color="FFFFFF", bold=True, size=12)
BORDA        = Border(
    left=Side(style="thin", color="999999"),
    right=Side(style="thin", color="999999"),
    top=Side(style="thin", color="999999"),
    bottom=Side(style="thin", color="999999"),
)


# ================================================================== #
#  1. LEITURA DO HISTORICO REAL                                       #
# ================================================================== #
def carregar_historico() -> Tuple[Dict[int, Set[int]], pd.DataFrame, Dict[int, bool], Dict[int, float]]:
    """
    Le o historico_mega_sena.xlsx e retorna:
      - historico_nums[concurso] = set dos 6 numeros sorteados
      - df_hist (DataFrame completo)
      - acumulado_flag[concurso] = True/False se acumulou
      - valor_acumulado[concurso] = valor estimado do premio acumulado
    """
    if not os.path.exists(HISTORICO_SIMPLES):
        log.error(f"Historico nao encontrado: {HISTORICO_SIMPLES}")
        return {}, pd.DataFrame(), {}, {}

    try:
        df = pd.read_excel(HISTORICO_SIMPLES, engine="openpyxl")
        # [ORDEM-FIX] ordena por concurso p/ iloc[-1] pegar o mais recente
        _cc = next((c for c in df.columns if str(c).lower() == 'concurso'), None)
        if _cc is not None:
            df = df.assign(_o=pd.to_numeric(df[_cc], errors='coerce')).sort_values('_o').drop(columns='_o').reset_index(drop=True)
    except Exception as e:
        log.error(f"Erro lendo historico: {e}")
        return {}, pd.DataFrame(), {}, {}

    historico_nums: Dict[int, Set[int]] = {}
    acum_flag: Dict[int, bool] = {}
    valor_acum: Dict[int, float] = {}

    for _, row in df.iterrows():
        try:
            conc = int(row.get("Concurso", 0))
        except Exception:
            continue
        if conc <= 0:
            continue

        nums: Set[int] = set()

        # coluna "Numeros Sorteados" no formato "01, 02, 03, 04, 05, 06"
        ns = row.get("Números Sorteados", row.get("Numeros Sorteados", None))
        if ns and isinstance(ns, str):
            for tok in ns.replace(";", ",").split(","):
                tok = tok.strip()
                if tok.isdigit():
                    n = int(tok)
                    if 1 <= n <= 60:
                        nums.add(n)

        # fallback colunas N1..N6
        if not nums:
            for col in ["N1", "N2", "N3", "N4", "N5", "N6"]:
                v = row.get(col, None)
                if pd.notna(v):
                    try:
                        n = int(v)
                        if 1 <= n <= 60:
                            nums.add(n)
                    except Exception:
                        pass

        if len(nums) == 6:
            historico_nums[conc] = nums

            # Acumulou?
            g6 = row.get("Ganhadores 6 acertos", None)
            try:
                g6_int = int(g6) if pd.notna(g6) else None
                acum_flag[conc] = (g6_int == 0)
            except Exception:
                acum_flag[conc] = False

            # Valor acumulado proximo concurso
            v_acum = row.get("Valor Acumulado Proximo Concurso", row.get("Valor Acumulado", None))
            try:
                valor_acum[conc] = float(v_acum) if pd.notna(v_acum) else 0.0
            except Exception:
                valor_acum[conc] = 0.0

    log.info(f"Historico carregado: {len(historico_nums)} concursos validos")
    return historico_nums, df, acum_flag, valor_acum


# ================================================================== #
#  2. LEITURA DOS PALPITES JA GERADOS                                  #
# ================================================================== #
def carregar_chutes_existentes() -> Dict[str, List[Tuple[int, List[int], str]]]:
    """
    Le todos os palpites disponiveis das fontes:
      - mega_palpites_regra13.xlsx (Palpites_Periodo + Palpites_AI)
      - CHUTES_MEGA_SENA.xlsx (DATASET1 do debate IA)

    Retorna dict[origem] -> lista de (concurso_alvo, [6 nums], etiqueta).
    """
    resultado: Dict[str, List[Tuple[int, List[int], str]]] = {
        "Regra13_Periodo": [],
        "Regra13_AI": [],
        "Debate_IA": [],
    }

    # ---- Regra13 ---------------------------------------------------
    if os.path.exists(PALPITES_FORMULA):
        try:
            xls = pd.ExcelFile(PALPITES_FORMULA, engine="openpyxl")

            for aba, prefixo, chave in [
                ("Palpites_Periodo", "Palpite1_P", "Regra13_Periodo"),
                ("Palpites_AI", "Palpite2_P", "Regra13_AI"),
            ]:
                if aba in xls.sheet_names:
                    df_p = xls.parse(aba)
                    pcols = [f"{prefixo}{i}" for i in range(1, 7)]
                    if all(c in df_p.columns for c in pcols):
                        for _, row in df_p.iterrows():
                            try:
                                conc = int(row.get("Concurso", 0))
                                nums = sorted({int(row[c]) for c in pcols if pd.notna(row[c]) and 1 <= int(row[c]) <= 60})
                                if len(nums) == 6:
                                    resultado[chave].append((conc, nums, f"{chave}_C{conc}"))
                            except Exception:
                                pass
            log.info(f"Regra13 carregada: Periodo={len(resultado['Regra13_Periodo'])} AI={len(resultado['Regra13_AI'])}")
        except Exception as e:
            log.warning(f"Falha lendo {PALPITES_FORMULA}: {e}")
    else:
        log.warning(f"{PALPITES_FORMULA} nao existe (Regra13 nao rodou ainda?)")

    # ---- Debate IA -------------------------------------------------
    if os.path.exists(CHUTES_XLSX):
        try:
            xls = pd.ExcelFile(CHUTES_XLSX, engine="openpyxl")
            if "DATASET1" in xls.sheet_names:
                df_d = xls.parse("DATASET1")
                if all(c in df_d.columns for c in ["concurso", "n1", "n2", "n3", "n4", "n5", "n6"]):
                    # pega apenas os ultimos 50 registros (chutes recentes do debate)
                    df_d = df_d.sort_values("concurso", ascending=False).head(200)
                    for _, row in df_d.iterrows():
                        try:
                            conc = int(row["concurso"])
                            nums = sorted({int(row[f"n{i}"]) for i in range(1, 7) if pd.notna(row[f"n{i}"])})
                            if len(nums) == 6 and all(1 <= n <= 60 for n in nums):
                                gerador = str(row.get("nome_gerador", "Debate"))
                                resultado["Debate_IA"].append((conc, nums, f"Debate_{gerador}_C{conc}"))
                        except Exception:
                            pass
            log.info(f"Debate_IA carregado: {len(resultado['Debate_IA'])} chutes")
        except Exception as e:
            log.warning(f"Falha lendo {CHUTES_XLSX}: {e}")

    return resultado


# ================================================================== #
#  3. CALCULO DE FEATURES DE PADRAO                                    #
# ================================================================== #
def calcular_features(
    historico_nums: Dict[int, Set[int]],
    df_hist: pd.DataFrame,
    acum_flag: Dict[int, bool],
    valor_acum: Dict[int, float],
) -> Dict:
    """Calcula todas as features de padrao usadas pelas 3 variacoes."""
    feats: Dict = {}

    # frequencia global de cada numero
    freq_global: Counter = Counter()
    for nums in historico_nums.values():
        freq_global.update(nums)
    feats["freq_global"] = freq_global
    feats["total_sorteios"] = len(historico_nums)

    # frequencia recente (ultimos 60 concursos)
    concs_ord = sorted(historico_nums.keys(), reverse=True)
    ultimos = concs_ord[:60]
    freq_recente: Counter = Counter()
    for c in ultimos:
        freq_recente.update(historico_nums[c])
    feats["freq_recente"] = freq_recente
    feats["concs_recentes"] = len(ultimos)

    # atraso: quantos concursos desde a ultima aparicao
    atraso: Dict[int, int] = {}
    for n in range(1, 61):
        atraso[n] = 999
        for i, c in enumerate(concs_ord):
            if n in historico_nums[c]:
                atraso[n] = i
                break
    feats["atraso"] = atraso

    # padroes por dia da semana (0=segunda ... 6=domingo)
    freq_por_dia: Dict[int, Counter] = {d: Counter() for d in range(7)}
    data_por_conc: Dict[int, datetime.date] = {}
    if not df_hist.empty and "Data Sorteio" in df_hist.columns:
        for _, row in df_hist.iterrows():
            try:
                conc = int(row["Concurso"])
                d_raw = row["Data Sorteio"]
                if isinstance(d_raw, str):
                    d = pd.to_datetime(d_raw, dayfirst=True, errors="coerce")
                else:
                    d = pd.to_datetime(d_raw, errors="coerce")
                if pd.notna(d):
                    dia = d.weekday()
                    data_por_conc[conc] = d.date() if hasattr(d, "date") else d
                    if conc in historico_nums:
                        freq_por_dia[dia].update(historico_nums[conc])
            except Exception:
                pass
    feats["freq_por_dia"] = freq_por_dia
    feats["data_por_conc"] = data_por_conc

    # frequencia em concursos que acumularam
    freq_acum: Counter = Counter()
    freq_pos_acum: Counter = Counter()  # apos um concurso que acumulou
    for c, nums in historico_nums.items():
        if acum_flag.get(c, False):
            freq_acum.update(nums)
        # numero c+1: se c acumulou, c+1 e "primeiro pos acumulado"
        if acum_flag.get(c - 1, False) and c in historico_nums:
            freq_pos_acum.update(nums)
    feats["freq_acum"] = freq_acum
    feats["freq_pos_acum"] = freq_pos_acum

    # matriz de co-ocorrencia (quantos sorteios cada par apareceu junto)
    coocor: Dict[Tuple[int, int], int] = {}
    for nums in historico_nums.values():
        nl = sorted(nums)
        for i in range(len(nl)):
            for j in range(i + 1, len(nl)):
                k = (nl[i], nl[j])
                coocor[k] = coocor.get(k, 0) + 1
    feats["coocor"] = coocor

    return feats


# ================================================================== #
#  4. ESTRATEGIAS DE COMBINACAO (3 VARIACOES)                         #
# ================================================================== #
def score_freq_momentum_atraso(n: int, feats: Dict) -> float:
    """Var A — frequencia + momentum + atraso ponderado."""
    fg = feats["freq_global"].get(n, 0) / max(feats["total_sorteios"], 1)
    fr = feats["freq_recente"].get(n, 0) / max(feats["concs_recentes"], 1)
    at = min(feats["atraso"].get(n, 99), 50) / 50.0  # atraso alto = pressao para sair
    return 0.45 * fg + 0.35 * fr + 0.20 * at


def score_dia_acumulado(n: int, dia_alvo: int, eh_acumulado: bool, feats: Dict) -> float:
    """Var B — dia da semana (terca/sabado) + regra de acumulado."""
    fd = feats["freq_por_dia"][dia_alvo].get(n, 0)
    total_dia = sum(feats["freq_por_dia"][dia_alvo].values()) or 1
    fd_norm = fd / total_dia

    if eh_acumulado:
        fa = feats["freq_pos_acum"].get(n, 0)
        total_pos = sum(feats["freq_pos_acum"].values()) or 1
        fa_norm = fa / total_pos
        # quando o concurso anterior acumulou: o sorteio seguinte tem dinamica
        # diferente, o premio maior atrai mais apostas — peso forte no padrao pos-acum
        return 0.50 * fd_norm + 0.40 * fa_norm + 0.10 * (feats["freq_global"].get(n, 0) / max(feats["total_sorteios"], 1))
    else:
        return 0.70 * fd_norm + 0.30 * (feats["freq_global"].get(n, 0) / max(feats["total_sorteios"], 1))


def gerar_var_grid_espacial(votos_debate: Counter, feats: Dict, k: int = 6) -> List[int]:
    """
    Var C — grid 6x10 (Mega-Sena = 60 numeros) + co-ocorrencia.
    Estrategia iterativa:
      1) comeca pelos 2 numeros mais votados pelo debate
      2) escolhe os 4 restantes maximizando:
         (freq + bonus_zona_nova + media_coocorrencia_com_ja_escolhidos)
    """
    base_jogo: List[int] = [n for n, _ in votos_debate.most_common(2)]
    if len(base_jogo) < 2:
        # fallback: top 2 frequencias historicas
        base_jogo = [n for n, _ in feats["freq_global"].most_common(2)]

    while len(base_jogo) < k:
        zonas_ocupadas: Set[Tuple[int, int]] = set()
        for m in base_jogo:
            linha = (m - 1) // 10
            col = (m - 1) % 10
            zonas_ocupadas.add((linha // 2, col // 5))  # 3x2 zonas

        melhor_score = -1.0
        melhor_n = None
        for n in range(1, 61):
            if n in base_jogo:
                continue
            linha = (n - 1) // 10
            col = (n - 1) % 10
            zona = (linha // 2, col // 5)
            bonus_zona = 0.3 if zona not in zonas_ocupadas else 0.0

            fg = feats["freq_global"].get(n, 0) / max(feats["total_sorteios"], 1)

            # co-ocorrencia media com os ja escolhidos
            soma_co = 0
            for m in base_jogo:
                par = (min(n, m), max(n, m))
                soma_co += feats["coocor"].get(par, 0)
            co_norm = soma_co / (len(base_jogo) * max(feats["total_sorteios"], 1))

            score = 0.45 * fg + 0.30 * co_norm + 0.25 * bonus_zona
            if score > melhor_score:
                melhor_score = score
                melhor_n = n

        if melhor_n is None:
            break
        base_jogo.append(melhor_n)

    return sorted(base_jogo)


def combinar_com_debate(estrategia_top: List[int], votos_debate: Counter, n_debate: int = 3, k: int = 6) -> List[int]:
    """Combina os top N do debate com os top da estrategia, sem repeticao."""
    resultado: List[int] = []

    # primeiros n_debate: os mais votados pelo debate
    for n, _ in votos_debate.most_common(20):
        if n not in resultado:
            resultado.append(n)
        if len(resultado) >= n_debate:
            break

    # restante: top da estrategia
    for n in estrategia_top:
        if n not in resultado:
            resultado.append(n)
        if len(resultado) >= k:
            break

    # garante 6 sem nenhum buraco
    if len(resultado) < k:
        for n in range(1, 61):
            if n not in resultado:
                resultado.append(n)
                if len(resultado) >= k:
                    break

    return sorted(resultado[:k])


# ================================================================== #
#  5. ETAPA 6 — ENGENHARIA REVERSA PELA FORMULA                       #
# ================================================================== #
def gerar_var_engenharia_reversa(
    historico_nums: Dict[int, Set[int]],
    df_hist_completo: Optional[pd.DataFrame],
    proximo_concurso: int,
    dia_alvo: int,
    eh_acumulado: bool,
    feats: Dict,
) -> Tuple[List[int], str]:
    """
    Var D — engenharia reversa.

    Usa W_base (6 pesos por coluna RH) de TESTES_AGRUPAMENTO.xlsx + assinatura
    astral do dia ALVO para extrapolar 6 valores candidatos.

    Logica:
      1) Carrega W_base (vetor de 6 pesos, um por posicao)
      2) Le a linha do mega_historico_completo do ULTIMO sorteio realizado
         para pegar os valores astrais do dia anterior (fasedalua, signo,
         angulolunar, percentualiluminado, energialunar, etc)
      3) Calcula um "vetor de assinatura" combinando esses sinais astrais
         com a paridade do proximo concurso (concurso_mod7, mod14, mod28)
      4) Aplica W_base ao vetor → 6 numeros candidatos (clip [1,60])
      5) Se a assinatura for fraca/indisponivel, gera um vetor a partir
         das 6 posicoes preferidas no historico (n na posicao k)

    Retorna: (lista de 6 numeros, descricao do metodo aplicado)
    """
    metodo_usado = "fallback_posicional"

    # tenta carregar pesos
    w_base: Optional[List[float]] = None
    if os.path.exists(PESOS_AGRUPAMENTO):
        try:
            df_pesos = pd.read_excel(PESOS_AGRUPAMENTO, sheet_name=0, engine="openpyxl")
            for col_set in [
                ["A1_RH0", "A1_RH1", "A1_RH2", "A1_RH3", "A1_RH4", "A1_RH5"],
                ["w_base_0", "w_base_1", "w_base_2", "w_base_3", "w_base_4", "w_base_5"],
            ]:
                if all(c in df_pesos.columns for c in col_set):
                    valores = []
                    for c in col_set:
                        try:
                            v = float(pd.to_numeric(df_pesos[c].iloc[-1], errors="coerce"))
                            if not math.isnan(v):
                                valores.append(v)
                        except Exception:
                            pass
                    if len(valores) == 6:
                        w_base = valores
                        metodo_usado = f"reversa_pesos({col_set[0][:7]}...)"
                        break
        except Exception as e:
            log.warning(f"Falha lendo {PESOS_AGRUPAMENTO}: {e}")

    # tenta extrair assinatura astral do ultimo concurso conhecido
    assinatura: Optional[np.ndarray] = None
    if df_hist_completo is not None and not df_hist_completo.empty:
        try:
            df_ord = df_hist_completo.sort_values("Concurso", ascending=False)
            ultima = df_ord.iloc[0]

            sinais = []
            for col in [
                "fasedalua",
                "percentualiluminado",
                "energialunar",
                "angulolunar",
                "idadedalua",
                "signosolar",
            ]:
                if col in df_hist_completo.columns:
                    try:
                        v = float(ultima[col])
                        if not math.isnan(v):
                            sinais.append(v)
                    except Exception:
                        pass

            # paridades do PROXIMO concurso
            sinais.append(float(proximo_concurso % 7))
            sinais.append(float(proximo_concurso % 14))
            sinais.append(float(proximo_concurso % 28))
            sinais.append(float(dia_alvo))  # 1=terca, 5=sabado

            if len(sinais) >= 4:
                assinatura = np.array(sinais, dtype=float)
                # normaliza para [0,1]
                vmax = float(np.max(np.abs(assinatura))) or 1.0
                assinatura = (assinatura / vmax) * 0.5 + 0.5
        except Exception as e:
            log.warning(f"Falha extraindo assinatura astral: {e}")

    # ---- caminho 1: pesos + assinatura disponiveis -----------------
    candidatos: List[int] = []

    if w_base is not None and assinatura is not None:
        try:
            # 6 valores numericos: cada posicao recebe peso * media_assinatura + offset
            media_ass = float(np.mean(assinatura))
            std_ass = float(np.std(assinatura)) or 1.0

            base_pos = []
            for i, w in enumerate(w_base):
                # mapeia w (que pode ser negativo/grande) para [1,60]
                signal = (w * media_ass) + (i + 1) * (60.0 / 6.0)
                # adiciona perturbacao senoidal pelo std (mantem deterministico)
                signal += std_ass * math.sin((i + 1) * media_ass * math.pi)
                # clip
                val = int(round(signal))
                val = max(1, min(60, abs(val) % 60 or 60))
                base_pos.append(val)

            candidatos = sorted(set(base_pos))
            metodo_usado = "reversa_W_base + assinatura_astral"
        except Exception as e:
            log.warning(f"Engenharia reversa falhou ({e}), usando fallback")
            candidatos = []

    # ---- fallback 1: top por posicao no historico ------------------
    if len(candidatos) < 6:
        # numeros mais frequentes em CADA posicao (1a, 2a, 3a, etc) ordenada
        freq_por_pos: List[Counter] = [Counter() for _ in range(6)]
        for c in sorted(historico_nums.keys()):
            nl = sorted(historico_nums[c])
            for i, n in enumerate(nl):
                freq_por_pos[i].update([n])

        for i in range(6):
            if len(candidatos) >= 6:
                break
            for n, _ in freq_por_pos[i].most_common(10):
                if n not in candidatos:
                    candidatos.append(n)
                    break

    # garante 6 unicos
    while len(candidatos) < 6:
        for n in range(1, 61):
            if n not in candidatos:
                candidatos.append(n)
                break

    return sorted(candidatos[:6]), metodo_usado


# ================================================================== #
#  6. CALCULO DO PROXIMO SORTEIO (terca/sabado)                       #
# ================================================================== #
def calcular_proximo_sorteio(
    historico_nums: Dict[int, Set[int]],
    df_hist: pd.DataFrame,
    acum_flag: Dict[int, bool],
) -> Tuple[int, datetime.date, int, bool]:
    """Retorna (concurso_alvo, data, dia_semana, eh_pos_acumulado)."""
    if not historico_nums:
        hoje = datetime.date.today()
        # proxima terca ou sabado
        for delta in range(1, 8):
            d = hoje + datetime.timedelta(days=delta)
            if d.weekday() in (1, 5):
                return 1, d, d.weekday(), False
        return 1, hoje, 5, False

    ultimo = max(historico_nums.keys())
    proximo = ultimo + 1

    # data do ultimo sorteio
    data_ultima = None
    if not df_hist.empty and "Data Sorteio" in df_hist.columns:
        try:
            df_ord = df_hist.sort_values("Concurso", ascending=False)
            d_raw = df_ord.iloc[0]["Data Sorteio"]
            if isinstance(d_raw, str):
                data_ultima = pd.to_datetime(d_raw, dayfirst=True, errors="coerce")
            else:
                data_ultima = pd.to_datetime(d_raw, errors="coerce")
            if pd.notna(data_ultima):
                data_ultima = data_ultima.date() if hasattr(data_ultima, "date") else data_ultima
        except Exception:
            data_ultima = None

    if data_ultima is None:
        data_ultima = datetime.date.today()

    # acha o proximo dia de sorteio (terca=1 ou sabado=5) DEPOIS da data do ultimo
    data_proxima = data_ultima
    for delta in range(1, 8):
        d = data_ultima + datetime.timedelta(days=delta)
        if d.weekday() in (1, 5):
            data_proxima = d
            break

    eh_pos_acum = bool(acum_flag.get(ultimo, False))
    return proximo, data_proxima, data_proxima.weekday(), eh_pos_acum


# ================================================================== #
#  7. GRAVACAO NO EXCEL                                                #
# ================================================================== #
def gravar_aba_combinada(
    chutes_origens: Dict[str, List[Tuple[int, List[int], str]]],
    variacoes: List[Tuple[str, List[int], str]],
    historico_nums: Dict[int, Set[int]],
    proximo_concurso: int,
    data_proxima: datetime.date,
    dia_alvo: int,
    eh_pos_acumulado: bool,
):
    """
    Cria/atualiza dados_sena/CHUTES_MEGA_SENA.xlsx adicionando UMA aba
    chamada 'MegaFormula_Combinado' com:
      - bloco 1: chutes da formula (Regra13)
      - bloco 2: 4 variacoes combinadas (incluindo eng. reversa)
      - amarelo nos numeros que ja sairam (backtest)
      - verde nas variacoes preditivas para o proximo sorteio
    Tambem copia o mesmo conteudo para Resultado/CHUTES_MEGA_SENA.xlsx.
    """
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    dias_nome = ["Segunda", "Terca", "Quarta", "Quinta", "Sexta", "Sabado", "Domingo"]
    dia_nome = dias_nome[dia_alvo]

    # carrega o workbook existente (do debate IA) ou cria novo
    if os.path.exists(CHUTES_XLSX):
        try:
            wb = load_workbook(CHUTES_XLSX)
        except Exception as e:
            log.warning(f"Workbook corrompido, recriando: {e}")
            wb = Workbook()
            if "Sheet" in wb.sheetnames:
                del wb["Sheet"]
    else:
        wb = Workbook()
        if "Sheet" in wb.sheetnames:
            del wb["Sheet"]

    ABA = "MegaFormula_Combinado"
    if ABA in wb.sheetnames:
        del wb[ABA]
    ws = wb.create_sheet(ABA, 0)

    # ---- linha 1: titulo ------------------------------------------
    ws.merge_cells("A1:N1")
    ws["A1"] = (
        f"MEGA FORMULA — RESULTADO COMBINADO  |  Gerado: {timestamp}  |  "
        f"Proximo sorteio: {dia_nome} {data_proxima.strftime('%d/%m/%Y')}  |  "
        f"Concurso alvo: {proximo_concurso}  |  Pos-acumulado: {'SIM' if eh_pos_acumulado else 'NAO'}"
    )
    ws["A1"].font = FONT_TITULO
    ws["A1"].fill = FILL_HEADER
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 28

    # ---- linha 2: legenda -----------------------------------------
    ws.merge_cells("A2:N2")
    ws["A2"] = (
        "AMARELO = numero que ja saiu no concurso real (backtest)  "
        "|  VERDE = chute preditivo para o proximo sorteio"
    )
    ws["A2"].font = Font(italic=True, color="555555")
    ws["A2"].alignment = Alignment(horizontal="center")

    # ---- linha 3: cabecalhos --------------------------------------
    headers = [
        "#", "Origem", "Concurso Alvo", "Estrategia / Detalhe",
        "N1", "N2", "N3", "N4", "N5", "N6",
        "Acertos (backtest)", "Resultado Real", "Pos-acum", "Timestamp",
    ]
    for col_i, h in enumerate(headers, 1):
        c = ws.cell(row=3, column=col_i, value=h)
        c.fill = FILL_HEADER
        c.font = FONT_HEADER
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = BORDA
    ws.row_dimensions[3].height = 30

    # ---- BLOCO 1: chutes da formula Regra13 ------------------------
    row = 4
    bloco_inicio = row

    # cabecalho de bloco
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=14)
    ws.cell(row=row, column=1, value="BLOCO 1 — Chutes ORIGINAIS da Mega Formula (Regra13)").fill = FILL_SECAO_A
    ws.cell(row=row, column=1).font = Font(bold=True)
    row += 1

    contador = 1
    for chave in ["Regra13_Periodo", "Regra13_AI"]:
        lista = chutes_origens.get(chave, [])
        # pega os 5 ultimos chutes para cada origem (= os mais recentes)
        lista_ord = sorted(lista, key=lambda x: -x[0])[:5]
        for conc, nums, etiqueta in lista_ord:
            ws.cell(row=row, column=1, value=contador)
            ws.cell(row=row, column=2, value=chave)
            ws.cell(row=row, column=3, value=conc)
            ws.cell(row=row, column=4, value=etiqueta)
            for i, n in enumerate(nums, 5):
                ws.cell(row=row, column=i, value=n)
            ws.cell(row=row, column=14, value=timestamp)
            for col_i in range(1, 15):
                ws.cell(row=row, column=col_i).border = BORDA
                ws.cell(row=row, column=col_i).alignment = Alignment(horizontal="center")
            row += 1
            contador += 1

    if contador == 1:
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=14)
        ws.cell(
            row=row,
            column=1,
            value="(nenhum chute da Regra13 disponivel — rode primeiro a Mega Formula completa)",
        ).font = Font(italic=True, color="888888")
        row += 1

    # ---- BLOCO 2: chutes selecionados do debate IA ----------------
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=14)
    ws.cell(row=row, column=1, value="BLOCO 2 — Chutes do Debate IA (selecao top 9)").fill = FILL_SECAO_A
    ws.cell(row=row, column=1).font = Font(bold=True)
    row += 1

    lista_debate = sorted(chutes_origens.get("Debate_IA", []), key=lambda x: -x[0])[:9]
    for conc, nums, etiqueta in lista_debate:
        ws.cell(row=row, column=1, value=contador)
        ws.cell(row=row, column=2, value="Debate_IA")
        ws.cell(row=row, column=3, value=conc)
        ws.cell(row=row, column=4, value=etiqueta)
        for i, n in enumerate(nums, 5):
            ws.cell(row=row, column=i, value=n)
        ws.cell(row=row, column=14, value=timestamp)
        for col_i in range(1, 15):
            ws.cell(row=row, column=col_i).border = BORDA
            ws.cell(row=row, column=col_i).alignment = Alignment(horizontal="center")
        row += 1
        contador += 1

    if not lista_debate:
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=14)
        ws.cell(
            row=row,
            column=1,
            value="(nenhum chute do debate IA — execute 'Debate entre IAs' antes)",
        ).font = Font(italic=True, color="888888")
        row += 1

    # ---- BLOCO 3: variacoes combinadas (etapas 5 e 6) -------------
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=14)
    ws.cell(
        row=row,
        column=1,
        value=f"BLOCO 3 — VARIACOES COMBINADAS para o concurso {proximo_concurso} (proximo sorteio)",
    ).fill = FILL_SECAO_B
    ws.cell(row=row, column=1).font = Font(bold=True)
    row += 1

    for nome_var, nums, detalhe in variacoes:
        ws.cell(row=row, column=1, value=contador)
        ws.cell(row=row, column=2, value=nome_var)
        ws.cell(row=row, column=3, value=proximo_concurso)
        ws.cell(row=row, column=4, value=detalhe)
        for i, n in enumerate(nums, 5):
            cell = ws.cell(row=row, column=i, value=n)
            cell.fill = FILL_VERDE  # verde = preditivo (nao saiu ainda)
        ws.cell(row=row, column=13, value="SIM" if eh_pos_acumulado else "NAO")
        ws.cell(row=row, column=14, value=timestamp)
        for col_i in range(1, 15):
            ws.cell(row=row, column=col_i).border = BORDA
            ws.cell(row=row, column=col_i).alignment = Alignment(horizontal="center")
        row += 1
        contador += 1

    # ---- marca acertos AMARELO no backtest (BLOCO 1 e 2) ----------
    for r in range(bloco_inicio, row):
        conc_alvo_cell = ws.cell(row=r, column=3).value
        if not conc_alvo_cell:
            continue
        try:
            conc_alvo = int(conc_alvo_cell)
        except Exception:
            continue
        if conc_alvo == proximo_concurso:
            continue  # preditivo, ja esta verde

        if conc_alvo in historico_nums:
            real = historico_nums[conc_alvo]
            acertos = 0
            for col_i in range(5, 11):
                cell = ws.cell(row=r, column=col_i)
                v = cell.value
                if v is None:
                    continue
                try:
                    n = int(v)
                    if n in real:
                        cell.fill = FILL_AMARELO
                        acertos += 1
                except Exception:
                    pass
            ws.cell(row=r, column=11, value=acertos)
            ws.cell(row=r, column=12, value=", ".join(f"{n:02d}" for n in sorted(real)))

    # ---- ajusta larguras ------------------------------------------
    larguras = {
        1: 5, 2: 18, 3: 14, 4: 38,
        5: 6, 6: 6, 7: 6, 8: 6, 9: 6, 10: 6,
        11: 16, 12: 24, 13: 10, 14: 20,
    }
    for col_i, w in larguras.items():
        ws.column_dimensions[get_column_letter(col_i)].width = w

    ws.freeze_panes = "A4"

    # salva
    wb.save(CHUTES_XLSX)
    log.info(f"Aba '{ABA}' salva em {CHUTES_XLSX}")

    # copia para Resultado/
    try:
        import shutil
        destino = os.path.join(RESULTADO_DIR, "CHUTES_MEGA_SENA.xlsx")
        shutil.copy2(CHUTES_XLSX, destino)
        log.info(f"Copia salva em {destino}")
    except Exception as e:
        log.warning(f"Nao foi possivel copiar para Resultado/: {e}")


# ================================================================== #
#  8. MAIN                                                             #
# ================================================================== #
def main() -> int:
    log.info("=" * 62)
    log.info("MEGA FORMULA — ETAPAS EXTRAS (5 e 6)")
    log.info("=" * 62)

    # 1) carrega historico
    historico_nums, df_hist, acum_flag, valor_acum = carregar_historico()
    if not historico_nums:
        log.error("Sem historico — abortando")
        return 1

    # 2) tenta carregar histo completo (para assinatura astral)
    df_hist_completo: Optional[pd.DataFrame] = None
    if os.path.exists(HISTORICO_COMPLETO):
        try:
            df_hist_completo = pd.read_excel(HISTORICO_COMPLETO, sheet_name=0, engine="openpyxl")
            log.info(f"Historico completo carregado: {len(df_hist_completo)} linhas, {len(df_hist_completo.columns)} colunas")
        except Exception as e:
            log.warning(f"Nao foi possivel ler historico completo: {e}")

    # 3) calcula proximo sorteio
    proximo_conc, data_proxima, dia_alvo, eh_pos_acum = calcular_proximo_sorteio(
        historico_nums, df_hist, acum_flag
    )
    log.info(
        f"Proximo sorteio: concurso {proximo_conc}, "
        f"data {data_proxima.strftime('%d/%m/%Y')}, "
        f"dia da semana {dia_alvo} ({'terca' if dia_alvo == 1 else 'sabado' if dia_alvo == 5 else f'd{dia_alvo}'}), "
        f"pos-acumulado: {eh_pos_acum}"
    )

    # 4) carrega chutes existentes
    chutes_origens = carregar_chutes_existentes()

    # 5) calcula features
    feats = calcular_features(historico_nums, df_hist, acum_flag, valor_acum)

    # 6) monta votos do debate IA (counter de quais numeros mais aparecem nos chutes recentes)
    votos_debate: Counter = Counter()
    for chave in ["Debate_IA", "Regra13_AI", "Regra13_Periodo"]:
        for _, nums, _ in chutes_origens.get(chave, []):
            votos_debate.update(nums)

    log.info(f"Numeros mais votados pelas IAs: {[n for n, _ in votos_debate.most_common(8)]}")

    # 7) gera as 4 variacoes
    scores_a = {n: score_freq_momentum_atraso(n, feats) for n in range(1, 61)}
    top_a = sorted(range(1, 61), key=lambda n: -scores_a[n])
    var_a_nums = combinar_com_debate(top_a, votos_debate, n_debate=3, k=6)

    scores_b = {n: score_dia_acumulado(n, dia_alvo, eh_pos_acum, feats) for n in range(1, 61)}
    top_b = sorted(range(1, 61), key=lambda n: -scores_b[n])
    var_b_nums = combinar_com_debate(top_b, votos_debate, n_debate=3, k=6)

    var_c_nums = gerar_var_grid_espacial(votos_debate, feats, k=6)

    var_d_nums, metodo_d = gerar_var_engenharia_reversa(
        historico_nums, df_hist_completo, proximo_conc, dia_alvo, eh_pos_acum, feats
    )

    variacoes = [
        ("VAR_A_Combinado", var_a_nums, "Frequencia + Momentum (60) + Atraso  | 3 do debate + 3 do score"),
        ("VAR_B_Combinado", var_b_nums, f"Dia da semana ({['seg','ter','qua','qui','sex','sab','dom'][dia_alvo]}) + Acumulado | 3 do debate + 3 do score"),
        ("VAR_C_Combinado", var_c_nums, "Grid 6x10 espacial + co-ocorrencia | 2 do debate + 4 iterativos"),
        ("VAR_D_Reversa",   var_d_nums, f"Engenharia reversa: {metodo_d}"),
    ]

    for nome, nums, detalhe in variacoes:
        log.info(f"  {nome}: {nums}  ({detalhe})")

    # 8) grava no Excel
    gravar_aba_combinada(
        chutes_origens,
        variacoes,
        historico_nums,
        proximo_conc,
        data_proxima,
        dia_alvo,
        eh_pos_acum,
    )

    log.info("=" * 62)
    log.info("ETAPAS EXTRAS — CONCLUIDAS")
    log.info("=" * 62)
    return 0


if __name__ == "__main__":
    sys.exit(main())
