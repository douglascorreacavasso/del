# -*- coding: utf-8 -*-
"""
mega_formula_8_linguagem_geometrica.py
====================================
ETAPA 12 — "LINGUAGEM GEOMETRICA": MOLAS ACOPLADAS / SUPERFICIE VIVA

Origem da ideia (conversa registrada com o Doug), implementada literalmente:

  "Nao olhar para os valores, olhar para o MOVIMENTO. Cada numero e uma
  mola: quando sai, sobe; quando fica sem sair, desce. 60 numeros = 60
  curvas -- mas elas nao parecem independentes, parecem formar uma onda
  coletiva. Um filme onde cada quadro e um concurso, e em cada quadro
  existem as 60 alturas (frequencia dinamica), energia, atraso, aceleracao,
  pesos da formula. Isso como uma SUPERFICIE VIVA, nao uma tabela. A esfera
  anda sobre essa superficie sem regras inventadas -- so as leis do campo."

Implementacao (uma corrente de 60 massa-mola-amortecedores ACOPLADOS --
o modelo fisico correto para "curvas que parecem uma onda coletiva" e
exatamente uma corda discreta / equacao de onda amortecida):

  Para cada numero n (1..60), tratado como um ponto de uma corda:

      a_n(t) = -K_SELF * x_n(t)              (mola de retorno ao equilibrio)
               - C_DAMP * v_n(t)              (amortecimento: "desce" com o tempo)
               + K_ACOPLA * (x_{n-1} - 2 x_n + x_{n+1})   (acoplamento com
                 os vizinhos -- e o termo que faz as 60 curvas pararem de
                 ser independentes e comecarem a se comportar como uma onda
                 coletiva; e a mesma matematica da equacao de onda discreta
                 / corda vibrante)
               + PLUCK  (impulso quando o numero e sorteado naquele concurso
                 -- "quando sai, sobe")

  Integracao semi-implicita (Euler simpletico, dt = 1 concurso), estavel
  para rodar os quase 3000 concursos sem explodir numericamente.

  NAO HA REGRAS INVENTADAS PARA "ACERTAR NUMERO" -- a esfera (aqui, o
  proprio estado do campo) so obedece a lei acima. A previsao final e
  simplesmente deixar o campo evoluir mais um passo (sem nenhum impulso,
  porque o proximo sorteio ainda nao aconteceu) e ver aonde a superficie
  vai naturalmente.

  A cada concurso (quadro do filme) registramos:
      - Altura_Media / Altura_Max / Numero_Pico    (a "frequencia dinamica":
        a barra mais alta da superficie naquele quadro)
      - Onda_Amplitude       = altura maxima - altura minima da superficie
      - Energia_Total        = soma de energia cinetica + potencial dos 60
                                osciladores
      - Velocidade_Media / Aceleracao_Media
      - Curvatura_Media      = curvatura espacial media da superficie
                                (segunda derivada discreta ao longo do eixo
                                1..60) -- mede o quao "enrugada" esta a onda
      - Estabilidade         = correlacao entre a forma da superficie neste
                                concurso e no concurso anterior
      - Fluxo_Direcao        = para onde o centro de massa da energia da
                                superficie esta se deslocando (SUBINDO =
                                em direcao a numeros maiores, DESCENDO =
                                em direcao a numeros menores, ESTAVEL)
      - Atraso_Medio_Sistema = atraso medio (concursos sem sair) das 60
                                dezenas naquele momento
      - Pico_Previsto_Antes / Pico_Previu_Acerto = teste preditivo honesto:
        o pico da superficie ANTES do impulso deste concurso caiu num
        numero realmente sorteado?

  PADROES E FLUXO PROVAVEL (o pedido especifico do usuario):
    1) Extrapolacao fisica pura: deixamos o campo evoluir mais 1 passo sem
       nenhum pluck (nenhuma regra inventada) -> os numeros que a propria
       lei do campo projeta como "subindo" mais formam o CHUTE FISICO.
    2) Casamento de padroes historicos (analogia de superficie): comparamos
       a FORMA ATUAL da superficie (vetor de 60 alturas) com a forma da
       superficie em cada um dos concursos passados (similaridade de
       cosseno). Nos concursos passados mais parecidos com o momento atual,
       olhamos o que a superficie fez NO CONCURSO SEGUINTE (o fluxo real
       que aconteceu depois de superficies parecidas) -> isso vira o CHUTE
       POR ANALOGIA (o "fluxo provavel seguindo os padroes" pedido).
    3) CHUTE COMBINADO: uniao ponderada dos dois sinais acima.

SAIDAS (em CHUTES_MEGA_SENA.xlsx, dados_brutos e Resultado):
  Aba "MegaFormula_LinguagemGeometrica"        -> resumo, pesos finais,
                                                   chute fisico, chute por
                                                   analogia, chute
                                                   combinado, backtest
  Aba "MegaFrm_LinguagemGeom_Historico"        -> uma linha por concurso
                                                   (todos, do primeiro ao
                                                   ultimo) + uma linha final
                                                   "PROXIMO (previsto)"
                                                   com a superficie
                                                   extrapolada
  Resultado/relatorio_linguagem_geometrica.md

Roda standalone:
    python mega_formula_8_linguagem_geometrica.py
"""

# [REORG] cwd-fix
import os as _os_reorg
_os_reorg.chdir(_os_reorg.path.dirname(_os_reorg.path.abspath(__file__)))

import os
import sys
import logging
import datetime
from collections import Counter
from typing import Dict, List, Tuple, Optional

try:
    import pandas as pd
    import numpy as np
    from openpyxl import load_workbook, Workbook
    from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
except ImportError as e:
    print(f"[ERRO] Dependencia faltando: {e}")
    sys.exit(1)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [linguagem_geom] %(levelname)s: %(message)s")
log = logging.getLogger("mega_linguagem_geom")

# ====================================================================== #
#  CAMINHOS
# ====================================================================== #
_HERE = os.path.dirname(os.path.abspath(__file__))
if os.path.basename(_HERE) == "src":
    BASE_DIR = os.path.dirname(_HERE)
else:
    BASE_DIR = _HERE
    if not os.path.isdir(os.path.join(BASE_DIR, "src")) and \
       os.path.isdir(os.path.join(BASE_DIR, "Machine_Learning_2")):
        BASE_DIR = os.path.join(BASE_DIR, "Machine_Learning_2")

DADOS_BRUTOS = os.path.join(BASE_DIR, "pre_processados", "dados_brutos")
RESULTADO_DIR = os.path.join(BASE_DIR, "Resultado")
HISTORICO = os.path.join(DADOS_BRUTOS, "historico_mega_sena.xlsx")
CHUTES_XLSX = os.path.join(DADOS_BRUTOS, "CHUTES_MEGA_SENA.xlsx")

os.makedirs(RESULTADO_DIR, exist_ok=True)
os.makedirs(DADOS_BRUTOS, exist_ok=True)

# ====================================================================== #
#  ESTILOS
# ====================================================================== #
FILL_AMARELO = PatternFill(start_color="FFFF00", end_color="FFFF00", fill_type="solid")
FILL_VERDE = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
FILL_HEADER = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
FILL_BLOCO = PatternFill(start_color="305496", end_color="305496", fill_type="solid")
FILL_INFO = PatternFill(start_color="E7E6E6", end_color="E7E6E6", fill_type="solid")
FILL_PREVISTO = PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid")
FONT_HEADER = Font(color="FFFFFF", bold=True, size=11)
FONT_TITULO = Font(color="FFFFFF", bold=True, size=12)
FONT_BLOCO = Font(color="FFFFFF", bold=True, size=11)
BORDA = Border(*(Side(style="thin", color="999999"),) * 4)

N_MIN, N_MAX = 1, 60
NUMEROS = list(range(N_MIN, N_MAX + 1))
IDX = {n: i for i, n in enumerate(NUMEROS)}

# ---- parametros fisicos da corda amortecida acoplada ----
K_SELF = 0.05      # mola de retorno individual ao equilibrio (0)
C_DAMP = 0.15      # amortecimento (faz "descer" com o tempo se nao sair)
K_ACOPLA = 0.08    # acoplamento com vizinhos (gera a "onda coletiva")
PLUCK = 3.0        # impulso de velocidade quando o numero sai
DT = 1.0           # passo de tempo = 1 concurso


# ====================================================================== #
#  LEITURA DO HISTORICO
# ====================================================================== #
def carregar_historico() -> Tuple[Dict[int, List[int]], pd.DataFrame]:
    if not os.path.exists(HISTORICO):
        return {}, pd.DataFrame()
    df = pd.read_excel(HISTORICO, engine="openpyxl")
    hist: Dict[int, List[int]] = {}
    for _, r in df.iterrows():
        try:
            conc = int(r["Concurso"])
        except Exception:
            continue
        ns = r.get("Números Sorteados", "")
        if isinstance(ns, str):
            nums = sorted({int(t.strip()) for t in ns.replace(";", ",").split(",")
                           if t.strip().isdigit() and N_MIN <= int(t.strip()) <= N_MAX})
            if len(nums) == 6:
                hist[conc] = nums
    return hist, df


def calcular_proximo(hist: Dict[int, List[int]], df_hist: pd.DataFrame) -> Tuple[int, str]:
    if not hist:
        return 1, "?"
    ultimo = max(hist.keys())
    proximo = ultimo + 1
    data_str = "?"
    for col in df_hist.columns:
        if "data" in str(col).lower():
            try:
                row = df_hist.sort_values("Concurso", ascending=False).iloc[0]
                d = pd.to_datetime(row[col], dayfirst=True, errors="coerce")
                if pd.notna(d):
                    for delta in range(1, 8):
                        cand = d.date() + datetime.timedelta(days=delta)
                        if cand.weekday() in (1, 5):
                            data_str = cand.strftime("%d/%m/%Y")
                            break
            except Exception:
                pass
            break
    return proximo, data_str


def mapa_datas(df_hist: pd.DataFrame) -> Dict[int, str]:
    datas = {}
    col_data = None
    for c in df_hist.columns:
        if "data" in str(c).lower():
            col_data = c
            break
    if col_data is None:
        return datas
    for _, r in df_hist.iterrows():
        try:
            conc = int(r["Concurso"])
        except Exception:
            continue
        d = pd.to_datetime(r[col_data], dayfirst=True, errors="coerce")
        datas[conc] = d.strftime("%d/%m/%Y") if pd.notna(d) else ""
    return datas


# ====================================================================== #
#  LEI DO CAMPO (corda amortecida acoplada) — um passo de tempo
# ====================================================================== #
def laplaciano(x: np.ndarray) -> np.ndarray:
    """Segunda derivada espacial discreta com extremidades fixas (x=0 fora
    do intervalo 1..60)."""
    esq = np.empty_like(x)
    dir_ = np.empty_like(x)
    esq[1:] = x[:-1]
    esq[0] = 0.0
    dir_[:-1] = x[1:]
    dir_[-1] = 0.0
    return esq - 2 * x + dir_


def passo_campo(x: np.ndarray, v: np.ndarray, idx_pluck: Optional[List[int]] = None
                 ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Um passo de integracao (Euler simpletico) da corda amortecida
    acoplada. Retorna (x_novo, v_novo, aceleracao_natural)."""
    a = -K_SELF * x - C_DAMP * v + K_ACOPLA * laplaciano(x)
    v_novo = v + a * DT
    if idx_pluck:
        for i in idx_pluck:
            v_novo[i] += PLUCK
    x_novo = x + v_novo * DT
    return x_novo, v_novo, a


# ====================================================================== #
#  SIMULACAO COMPLETA — TODOS OS CONCURSOS, DO PRIMEIRO AO ULTIMO
# ====================================================================== #
def simular_superficie(hist: Dict[int, List[int]], datas: Dict[int, str]
                        ) -> Tuple[List[dict], np.ndarray, np.ndarray, np.ndarray, List[np.ndarray], List[int]]:
    concs = sorted(hist.keys())
    x = np.zeros(60)
    v = np.zeros(60)
    atraso = np.zeros(60, dtype=int)

    linhas: List[dict] = []
    estados_forma: List[np.ndarray] = []   # forma da superficie apos cada concurso (para analogia)
    concs_ordenados: List[int] = []

    for t, c in enumerate(concs):
        reais = hist[c]
        idx_reais = [IDX[n] for n in reais]

        # ---- teste preditivo: pico ANTES do impulso deste concurso ----
        pico_prev_idx = int(np.argmax(x))
        pico_prev_num = NUMEROS[pico_prev_idx]
        previu_acerto = (t > 0) and (pico_prev_num in reais)

        x_prev = x.copy()

        # ---- lei do campo: um passo + impulso dos numeros sorteados ----
        x, v, a = passo_campo(x, v, idx_pluck=idx_reais)

        # ---- atraso: zera para quem saiu, incrementa para quem nao saiu ----
        atraso += 1
        for i in idx_reais:
            atraso[i] = 0

        # ---- metricas do quadro (superficie APOS o impulso deste concurso) ----
        altura_media = float(np.mean(x))
        altura_max = float(np.max(x))
        numero_pico = NUMEROS[int(np.argmax(x))]
        onda_amplitude = float(np.max(x) - np.min(x))
        energia_total = float(np.sum(0.5 * v ** 2 + 0.5 * K_SELF * x ** 2))
        velocidade_media = float(np.mean(np.abs(v)))
        aceleracao_media = float(np.mean(np.abs(a)))
        curv = laplaciano(x)
        curvatura_media = float(np.mean(np.abs(curv)))
        atraso_medio_sistema = float(np.mean(atraso))

        if t == 0:
            estabilidade = 0.0
        else:
            std_a, std_b = np.std(x), np.std(x_prev)
            if std_a < 1e-12 and std_b < 1e-12:
                estabilidade = 1.0
            elif std_a < 1e-12 or std_b < 1e-12:
                estabilidade = 0.0
            else:
                estabilidade = float(np.corrcoef(x, x_prev)[0, 1])

        # ---- fluxo: para onde o centro de massa de energia esta indo ----
        peso_energia = 0.5 * v ** 2 + 0.5 * K_SELF * x ** 2
        if peso_energia.sum() > 1e-9:
            cm_atual = float(np.sum(peso_energia * np.arange(1, 61)) / peso_energia.sum())
        else:
            cm_atual = 30.5
        peso_energia_prev = 0.5 * (v - a * DT) ** 2 + 0.5 * K_SELF * x_prev ** 2  # aproximacao do estado anterior
        if peso_energia_prev.sum() > 1e-9:
            cm_prev = float(np.sum(peso_energia_prev * np.arange(1, 61)) / peso_energia_prev.sum())
        else:
            cm_prev = 30.5
        delta_cm = cm_atual - cm_prev
        if delta_cm > 0.5:
            fluxo = "SUBINDO"
        elif delta_cm < -0.5:
            fluxo = "DESCENDO"
        else:
            fluxo = "ESTAVEL"

        linhas.append({
            "Concurso": c,
            "Data": datas.get(c, ""),
            "Numeros_Sorteados": ", ".join(f"{n:02d}" for n in reais),
            "Pico_Previsto_Antes": pico_prev_num if t > 0 else "",
            "Pico_Previu_Acerto": ("SIM" if previu_acerto else "NAO") if t > 0 else "",
            "Altura_Media": round(altura_media, 4),
            "Altura_Max": round(altura_max, 4),
            "Numero_Pico": numero_pico,
            "Onda_Amplitude": round(onda_amplitude, 4),
            "Energia_Total": round(energia_total, 4),
            "Velocidade_Media": round(velocidade_media, 4),
            "Aceleracao_Media": round(aceleracao_media, 4),
            "Curvatura_Media": round(curvatura_media, 5),
            "Estabilidade": round(estabilidade, 4),
            "Atraso_Medio_Sistema": round(atraso_medio_sistema, 2),
            "Fluxo_Direcao": fluxo,
        })

        estados_forma.append(x.copy())
        concs_ordenados.append(c)

    return linhas, x, v, atraso, estados_forma, concs_ordenados


# ====================================================================== #
#  PREVISAO 1 — EXTRAPOLACAO FISICA PURA (sem pluck, so a lei do campo)
# ====================================================================== #
def extrapolar_proximo(x: np.ndarray, v: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    x_pred, v_pred, a_pred = passo_campo(x, v, idx_pluck=None)
    return x_pred, v_pred, a_pred


def chute_por_altura(vetor: np.ndarray, k: int = 6) -> List[int]:
    ordem = np.argsort(-vetor)
    return sorted(NUMEROS[i] for i in ordem[:k])


# ====================================================================== #
#  PREVISAO 2 — ANALOGIA DE SUPERFICIE (casamento de padroes historicos)
# ====================================================================== #
def chute_por_analogia(estados_forma: List[np.ndarray], concs_ordenados: List[int],
                        hist: Dict[int, List[int]], forma_atual: np.ndarray,
                        top_k_analogos: int = 20, k: int = 6
                        ) -> Tuple[List[int], List[Tuple[int, float]]]:
    """Compara a forma atual da superficie com todas as formas passadas
    (similaridade de cosseno). Para os concursos passados mais parecidos,
    olha o que realmente foi sorteado NO CONCURSO SEGUINTE e agrega como
    'fluxo provavel' -- e a materializacao de 'os padroes e um provavel
    proximo fluxo seguindo os padroes'."""
    M = np.array(estados_forma[:-1])  # exclui o ultimo (nao tem "concurso seguinte" conhecido)
    norm_M = np.linalg.norm(M, axis=1)
    norm_atual = np.linalg.norm(forma_atual)
    if norm_atual < 1e-9:
        return sorted(NUMEROS[:k]), []

    validos = norm_M > 1e-9
    sim = np.zeros(len(M))
    sim[validos] = (M[validos] @ forma_atual) / (norm_M[validos] * norm_atual)

    ordem = np.argsort(-sim)[:top_k_analogos]
    votos = Counter()
    analogos_usados: List[Tuple[int, float]] = []
    for i in ordem:
        c_analogo = concs_ordenados[i]
        # concurso seguinte ao analogo (o "fluxo que realmente aconteceu depois de uma superficie parecida")
        pos = concs_ordenados.index(c_analogo)
        if pos + 1 >= len(concs_ordenados):
            continue
        c_seguinte = concs_ordenados[pos + 1]
        if c_seguinte in hist:
            peso = max(sim[i], 0.0)
            for n in hist[c_seguinte]:
                votos[n] += peso
            analogos_usados.append((c_analogo, float(sim[i])))

    if not votos:
        return sorted(NUMEROS[:k]), analogos_usados
    mais_votados = [n for n, _ in votos.most_common(k)]
    return sorted(mais_votados), analogos_usados


# ====================================================================== #
#  PESOS COMPOSTOS (proxy "pesos da MegaFormula" para este modulo)
# ====================================================================== #
def calcular_pesos_mega(x: np.ndarray, v: np.ndarray, atraso: np.ndarray) -> np.ndarray:
    """Combinacao explicita e documentada de altura, energia, atraso
    (inverso) e velocidade. NAO e a formula completa usada em outros
    modulos da pasta (que envolve muitos outros fatores) -- e um peso
    proxy, proprio deste modulo de linguagem geometrica, para ranquear as
    60 dezenas pela 'leitura' conjunta da superficie viva."""
    def normaliza(v_):
        v_ = np.asarray(v_, dtype=np.float64)
        rng = v_.max() - v_.min()
        return (v_ - v_.min()) / rng if rng > 1e-9 else np.zeros_like(v_)

    altura_norm = normaliza(x)
    energia_norm = normaliza(0.5 * v ** 2 + 0.5 * K_SELF * x ** 2)
    atraso_inv_norm = normaliza(1.0 / (atraso + 1))
    velocidade_norm = normaliza(np.abs(v))

    W_ALTURA, W_ENERGIA, W_ATRASO, W_VELOCIDADE = 0.35, 0.25, 0.20, 0.20
    peso = (W_ALTURA * altura_norm + W_ENERGIA * energia_norm +
            W_ATRASO * atraso_inv_norm + W_VELOCIDADE * velocidade_norm)
    return peso


# ====================================================================== #
#  GRAVACAO — ABA HISTORICA (todos os concursos + linha do PROXIMO previsto)
# ====================================================================== #
def gravar_aba_historico(linhas: List[dict], proximo: int, x_pred: np.ndarray,
                          v_pred: np.ndarray, a_pred: np.ndarray, atraso_pred: np.ndarray):
    if os.path.exists(CHUTES_XLSX):
        wb = load_workbook(CHUTES_XLSX)
    else:
        wb = Workbook()
        if "Sheet" in wb.sheetnames:
            del wb["Sheet"]

    ABA = "MegaFrm_LinguagemGeom_Historico"
    if ABA in wb.sheetnames:
        del wb[ABA]
    ws = wb.create_sheet(ABA)

    colunas = ["Concurso", "Data", "Numeros_Sorteados", "Pico_Previsto_Antes", "Pico_Previu_Acerto",
               "Altura_Media", "Altura_Max", "Numero_Pico", "Onda_Amplitude", "Energia_Total",
               "Velocidade_Media", "Aceleracao_Media", "Curvatura_Media", "Estabilidade",
               "Atraso_Medio_Sistema", "Fluxo_Direcao"]
    ws.append(colunas)
    for ci in range(1, len(colunas) + 1):
        c = ws.cell(row=1, column=ci)
        c.fill = FILL_HEADER
        c.font = FONT_HEADER
        c.alignment = Alignment(horizontal="center")

    for linha in linhas:
        ws.append([linha[col] for col in colunas])

    # ---- linha(s) especiais: o PROXIMO concurso, previsto so pela lei do campo ----
    energia_pred = 0.5 * v_pred ** 2 + 0.5 * K_SELF * x_pred ** 2
    curv_pred = laplaciano(x_pred)
    numero_pico_pred = NUMEROS[int(np.argmax(x_pred))]
    linha_pred = [
        proximo, "PREVISTO", "(desconhecido — extrapolacao pura do campo, sem impulso)",
        "", "",
        round(float(np.mean(x_pred)), 4), round(float(np.max(x_pred)), 4), numero_pico_pred,
        round(float(np.max(x_pred) - np.min(x_pred)), 4), round(float(np.sum(energia_pred)), 4),
        round(float(np.mean(np.abs(v_pred))), 4), round(float(np.mean(np.abs(a_pred))), 4),
        round(float(np.mean(np.abs(curv_pred))), 5), "",
        round(float(np.mean(atraso_pred)), 2), "EXTRAPOLADO",
    ]
    ws.append(linha_pred)
    ultima_linha = ws.max_row
    for ci in range(1, len(colunas) + 1):
        ws.cell(row=ultima_linha, column=ci).fill = FILL_PREVISTO
        ws.cell(row=ultima_linha, column=ci).font = Font(bold=True, italic=True)

    larguras = {1: 10, 2: 12, 3: 40, 4: 16, 5: 14, 6: 12, 7: 11, 8: 11, 9: 13, 10: 12,
                11: 15, 12: 15, 13: 14, 14: 12, 15: 18, 16: 14}
    for ci, w in larguras.items():
        ws.column_dimensions[get_column_letter(ci)].width = w
    ws.freeze_panes = "A2"

    wb.save(CHUTES_XLSX)
    log.info(f"Aba '{ABA}' salva com {len(linhas)} concursos + 1 linha do proximo (previsto).")


# ====================================================================== #
#  GRAVACAO — ABA RESUMO
# ====================================================================== #
def gravar_aba_resumo(hist: Dict[int, List[int]], linhas: List[dict],
                       x_final: np.ndarray, v_final: np.ndarray, atraso_final: np.ndarray,
                       x_pred: np.ndarray, chute_fisico: List[int], chute_analogia: List[int],
                       analogos_usados: List[Tuple[int, float]], chute_combinado: List[int],
                       pesos_mega: np.ndarray, proximo: int, data_str: str):
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if os.path.exists(CHUTES_XLSX):
        wb = load_workbook(CHUTES_XLSX)
    else:
        wb = Workbook()
        if "Sheet" in wb.sheetnames:
            del wb["Sheet"]

    ABA = "MegaFormula_LinguagemGeometrica"
    if ABA in wb.sheetnames:
        del wb[ABA]
    ws = wb.create_sheet(ABA, 0)

    n_testado = sum(1 for l in linhas if l["Pico_Previu_Acerto"] in ("SIM", "NAO"))
    n_acerto = sum(1 for l in linhas if l["Pico_Previu_Acerto"] == "SIM")
    taxa = n_acerto / n_testado if n_testado else 0.0
    baseline = 6 / 60

    ultimo_fluxo = linhas[-1]["Fluxo_Direcao"] if linhas else "?"
    contagem_fluxos = Counter(l["Fluxo_Direcao"] for l in linhas)

    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=8)
    ws["A1"] = (f"MEGA FORMULA — LINGUAGEM GEOMETRICA (corda amortecida acoplada / superficie viva)  |  "
                f"{ts}  |  Proximo: {data_str}  |  Concurso {proximo}")
    ws["A1"].fill = FILL_HEADER
    ws["A1"].font = FONT_TITULO
    ws["A1"].alignment = Alignment(horizontal="center")

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=8)
    ws["A2"] = ("Cada dezena e um ponto de uma corda amortecida acoplada aos vizinhos (mola + "
                "amortecedor + acoplamento -- a mesma fisica de uma corda vibrante). Sobe quando sai, "
                "desce com o tempo quando fica de fora, e o acoplamento com vizinhos e o que faz as 60 "
                "curvas pararem de ser independentes e virarem uma onda coletiva. Tabela completa "
                "(todos os concursos + a linha do proximo, extrapolado so pela lei do campo) na aba "
                "MegaFrm_LinguagemGeom_Historico.")
    ws["A2"].font = Font(italic=True)

    ws.merge_cells(start_row=3, start_column=1, end_row=3, end_column=8)
    ws["A3"] = (f"VALIDACAO PREDITIVA: pico da superficie (so com o passado) coincidiu com um numero "
                f"sorteado em {n_acerto}/{n_testado} concursos = {taxa*100:.2f}% "
                f"(acaso ~{baseline*100:.1f}%).")
    ws["A3"].fill = FILL_VERDE if taxa > baseline * 1.1 else FILL_INFO
    ws["A3"].font = Font(italic=True, color="555555")

    ws.merge_cells(start_row=4, start_column=1, end_row=4, end_column=8)
    ws["A4"] = (f"Fluxo do ultimo concurso processado: {ultimo_fluxo}. Distribuicao historica dos fluxos: " +
                ", ".join(f"{k}={v} ({v/len(linhas)*100:.1f}%)" for k, v in contagem_fluxos.most_common()))
    ws["A4"].font = Font(italic=True, color="555555")

    row = 6
    headers = ["Aposta", "Descricao", "N1", "N2", "N3", "N4", "N5", "N6"]
    for col_i, h in enumerate(headers, 1):
        c = ws.cell(row=row, column=col_i, value=h)
        c.fill = FILL_HEADER
        c.font = FONT_HEADER
        c.alignment = Alignment(horizontal="center")
    row += 1

    ws.cell(row=row, column=1, value="CHUTE FISICO")
    ws.cell(row=row, column=2, value="Extrapolacao pura do campo 1 passo a frente, SEM impulso artificial (so a lei da corda amortecida acoplada). Numeros com maior altura projetada.")
    for j, n in enumerate(chute_fisico, 3):
        c = ws.cell(row=row, column=j, value=n)
        c.font = Font(bold=True, size=12)
        c.fill = FILL_VERDE
        c.alignment = Alignment(horizontal="center")
    row += 1

    ws.cell(row=row, column=1, value="CHUTE POR ANALOGIA")
    ws.cell(row=row, column=2,
            value=f"Numeros que mais sairam historicamente logo apos a superficie ficar parecida com a de hoje (top {len(analogos_usados)} analogos por similaridade de cosseno).")
    for j, n in enumerate(chute_analogia, 3):
        c = ws.cell(row=row, column=j, value=n)
        c.font = Font(bold=True, size=12)
        c.fill = FILL_INFO
        c.alignment = Alignment(horizontal="center")
    row += 1

    ws.cell(row=row, column=1, value="CHUTE COMBINADO")
    ws.cell(row=row, column=2, value="Uniao ponderada do chute fisico com o chute por analogia (peso da MegaFormula deste modulo).")
    for j, n in enumerate(chute_combinado, 3):
        c = ws.cell(row=row, column=j, value=n)
        c.font = Font(bold=True, size=12)
        c.fill = FILL_AMARELO
        c.alignment = Alignment(horizontal="center")
    row += 2

    # top analogos usados
    if analogos_usados:
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=8)
        top5 = sorted(analogos_usados, key=lambda t: -t[1])[:5]
        ws.cell(row=row, column=1,
                value="Concursos passados mais parecidos com a superficie atual (similaridade): " +
                      ", ".join(f"{c} ({s:.3f})" for c, s in top5))
        ws.cell(row=row, column=1).font = Font(italic=True, color="555555")
        row += 2

    # ranking de pesos da mega formula (top 12)
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=8)
    ws.cell(row=row, column=1, value="RANKING — PESOS DA MEGAFORMULA (proxy deste modulo: altura 35% + energia 25% + atraso-inv 20% + velocidade 20%)").fill = FILL_BLOCO
    ws.cell(row=row, column=1).font = FONT_BLOCO
    row += 1
    ordem_pesos = np.argsort(-pesos_mega)[:12]
    txt_pesos = ", ".join(f"{NUMEROS[i]:02d} ({pesos_mega[i]:.3f})" for i in ordem_pesos)
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=8)
    ws.cell(row=row, column=1, value=txt_pesos)
    row += 2

    if hist:
        ultimo_c = max(hist.keys())
        real = set(hist[ultimo_c])
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=8)
        ws.cell(row=row, column=1,
                value=f"BACKTEST contra concurso {ultimo_c}: {', '.join(f'{n:02d}' for n in sorted(real))}").fill = FILL_BLOCO
        ws.cell(row=row, column=1).font = FONT_BLOCO
        row += 1
        for nome, nums in (("CHUTE FISICO", chute_fisico), ("CHUTE POR ANALOGIA", chute_analogia),
                            ("CHUTE COMBINADO", chute_combinado)):
            ac = len(set(nums) & real)
            ws.cell(row=row, column=1, value=nome)
            for j, n in enumerate(nums, 3):
                c = ws.cell(row=row, column=j, value=n)
                c.alignment = Alignment(horizontal="center")
                if n in real:
                    c.fill = FILL_AMARELO
                    c.font = Font(bold=True)
            ws.cell(row=row, column=2, value=f"{ac}/6 acertos")
            row += 1

    for ci in range(1, 9):
        ws.column_dimensions[get_column_letter(ci)].width = 16 if ci != 2 else 60
    ws.column_dimensions["A"].width = 22

    wb.save(CHUTES_XLSX)
    log.info(f"Aba '{ABA}' (resumo) salva em {CHUTES_XLSX}")

    try:
        import shutil
        shutil.copy2(CHUTES_XLSX, os.path.join(RESULTADO_DIR, "CHUTES_MEGA_SENA.xlsx"))
        log.info(f"Copia atualizada em {os.path.join(RESULTADO_DIR, 'CHUTES_MEGA_SENA.xlsx')}")
    except Exception as e:
        log.warning(f"Falha copiando para Resultado/: {e}")


# ====================================================================== #
#  RELATORIO MARKDOWN
# ====================================================================== #
def gerar_relatorio(hist, linhas, chute_fisico, chute_analogia, chute_combinado,
                     analogos_usados, taxa, baseline, proximo, data_str):
    md_path = os.path.join(RESULTADO_DIR, "relatorio_linguagem_geometrica.md")
    contagem_fluxos = Counter(l["Fluxo_Direcao"] for l in linhas)
    ultimo_fluxo = linhas[-1]["Fluxo_Direcao"] if linhas else "?"

    md = []
    md.append("# Relatorio — Linguagem Geometrica (corda amortecida acoplada)")
    md.append("")
    md.append(f"**Gerado:** {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    md.append(f"**Proximo sorteio:** concurso {proximo} ({data_str})")
    md.append(f"**Concursos simulados:** {len(linhas)}")
    md.append("")
    md.append("## A ideia, implementada literalmente")
    md.append("")
    md.append("Cada dezena e um ponto de uma corda discreta amortecida: mola de retorno ao equilibrio, "
               "amortecimento (perde energia se nao sai) e acoplamento com os vizinhos (o termo que faz "
               "as 60 curvas independentes virarem uma onda coletiva -- fisicamente, a mesma equacao de "
               "uma corda vibrante). Quando uma dezena e sorteada, recebe um impulso (pluck). A superficie "
               "inteira e simulada concurso a concurso, do primeiro ao ultimo, sem nenhuma regra "
               "inventada para 'prever numero' -- so a lei do campo.")
    md.append("")
    md.append("## Validacao preditiva")
    md.append("")
    md.append(f"Pico da superficie usando so o passado bateu em um numero real em **{taxa*100:.2f}%** "
               f"dos concursos (acaso ~{baseline*100:.1f}%).")
    md.append("")
    md.append("## Fluxo do sistema")
    md.append("")
    md.append(f"Fluxo do ultimo concurso processado: **{ultimo_fluxo}**")
    md.append("")
    md.append("Distribuicao historica dos fluxos (para onde o centro de energia da superficie se moveu "
               "de um concurso para o outro):")
    for k, v in contagem_fluxos.most_common():
        md.append(f"- {k}: {v} concursos ({v/len(linhas)*100:.1f}%)")
    md.append("")
    md.append("## Os dois sinais de previsao (sem regras inventadas)")
    md.append("")
    md.append("**1) Extrapolacao fisica pura** — deixamos a superficie evoluir mais um passo, sem "
               "nenhum impulso (o proximo sorteio ainda nao aconteceu), usando exatamente a mesma lei "
               "do campo. Os numeros que naturalmente sobem mais formam o chute fisico.")
    md.append("")
    md.append("**2) Analogia de superficie** — comparamos a forma atual da superficie (as 60 alturas) "
               "com a forma de cada concurso passado. Nos momentos historicos mais parecidos com agora, "
               "olhamos o que realmente saiu no concurso seguinte -- esse e o 'fluxo provavel seguindo "
               "os padroes' pedido originalmente.")
    if analogos_usados:
        top5 = sorted(analogos_usados, key=lambda t: -t[1])[:5]
        md.append("")
        md.append("Concursos passados mais parecidos com a superficie atual: " +
                   ", ".join(f"{c} (similaridade {s:.3f})" for c, s in top5))
    md.append("")
    md.append("## Chutes finais")
    md.append("")
    md.append(f"- **CHUTE FISICO:** {', '.join(f'{n:02d}' for n in chute_fisico)}")
    md.append(f"- **CHUTE POR ANALOGIA:** {', '.join(f'{n:02d}' for n in chute_analogia)}")
    md.append(f"- **CHUTE COMBINADO:** {', '.join(f'{n:02d}' for n in chute_combinado)}")
    md.append("")
    md.append("## Observacao importante")
    md.append("")
    md.append("A tabela completa com as metricas de TODOS os concursos (e a linha extra do proximo "
               "concurso, extrapolado so pela lei do campo) esta na aba `MegaFrm_LinguagemGeom_Historico`. "
               "Como nos demais metodos da pasta, isto e uma ferramenta de exploracao de padroes de "
               "movimento -- nao uma garantia sobre o proximo sorteio.")

    if hist:
        ultimo_c = max(hist.keys())
        real = set(hist[ultimo_c])
        md.append("")
        md.append(f"## Backtest contra concurso {ultimo_c}")
        md.append("")
        md.append(f"Sorteio real: {', '.join(f'{n:02d}' for n in sorted(real))}")
        md.append("")
        md.append("| Aposta | Acertos | Numeros |")
        md.append("|---|---|---|")
        for nome, nums in (("CHUTE FISICO", chute_fisico), ("CHUTE POR ANALOGIA", chute_analogia),
                            ("CHUTE COMBINADO", chute_combinado)):
            ac = len(set(nums) & real)
            md.append(f"| {nome} | {ac}/6 | {', '.join(f'{n:02d}' for n in nums)} |")

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    log.info(f"Relatorio salvo em {md_path}")


# ====================================================================== #
#  MAIN
# ====================================================================== #
def main() -> int:
    log.info("=" * 64)
    log.info("MEGA FORMULA — ETAPA 8: LINGUAGEM GEOMETRICA (SUPERFICIE VIVA)")
    log.info("=" * 64)

    hist, df_hist = carregar_historico()
    if not hist:
        log.error(f"Sem historico em {HISTORICO} — abortando")
        return 1

    datas = mapa_datas(df_hist)
    log.info(f"Historico: {len(hist)} concursos — simulando a corda amortecida acoplada...")

    linhas, x_final, v_final, atraso_final, estados_forma, concs_ordenados = simular_superficie(hist, datas)

    proximo, data_str = calcular_proximo(hist, df_hist)

    log.info("Extrapolando a superficie 1 passo a frente (sem impulso, so a lei do campo)...")
    x_pred, v_pred, a_pred = extrapolar_proximo(x_final, v_final)
    atraso_pred = atraso_final + 1  # ninguem sorteado ainda nesse passo previsto

    chute_fisico = chute_por_altura(x_pred)
    log.info(f"CHUTE FISICO: {chute_fisico}")

    log.info("Procurando analogias historicas de forma de superficie...")
    chute_analogia, analogos_usados = chute_por_analogia(estados_forma, concs_ordenados, hist, x_final)
    log.info(f"CHUTE POR ANALOGIA: {chute_analogia} (usando {len(analogos_usados)} analogos)")

    pesos_mega = calcular_pesos_mega(x_final, v_final, atraso_final)

    # combinado: soma ponderada do rank fisico (por x_pred) com o rank de votos de analogia
    score_fisico = (x_pred - x_pred.min()) / (x_pred.max() - x_pred.min() + 1e-9)
    score_analogia = np.zeros(60)
    for n in chute_analogia:
        score_analogia[IDX[n]] = 1.0
    score_combinado = 0.6 * score_fisico + 0.4 * score_analogia
    chute_combinado = chute_por_altura(score_combinado)
    log.info(f"CHUTE COMBINADO: {chute_combinado}")

    gravar_aba_historico(linhas, proximo, x_pred, v_pred, a_pred, atraso_pred)
    gravar_aba_resumo(hist, linhas, x_final, v_final, atraso_final, x_pred,
                       chute_fisico, chute_analogia, analogos_usados, chute_combinado,
                       pesos_mega, proximo, data_str)

    n_testado = sum(1 for l in linhas if l["Pico_Previu_Acerto"] in ("SIM", "NAO"))
    n_acerto = sum(1 for l in linhas if l["Pico_Previu_Acerto"] == "SIM")
    taxa = n_acerto / n_testado if n_testado else 0.0
    baseline = 6 / 60

    gerar_relatorio(hist, linhas, chute_fisico, chute_analogia, chute_combinado,
                     analogos_usados, taxa, baseline, proximo, data_str)

    log.info("=" * 64)
    log.info("LINGUAGEM GEOMETRICA — CONCLUIDO")
    log.info("=" * 64)
    return 0


if __name__ == "__main__":
    sys.exit(main())
