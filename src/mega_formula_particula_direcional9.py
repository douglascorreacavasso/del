# -*- coding: utf-8 -*-
"""
mega_formula_particula_direcional.py
=====================================
ETAPA 10 — CAMPO VETORIAL / PARTICULA DIRECIONAL (ideia "9" do Doug)

A IDEIA (como o Doug descreveu):
  Em vez de uma matriz "parada" (so numero -> frequencia), cada uma das 60
  casas do volante vira uma CELULA COM VETOR: uma direcao (seta) + uma
  intensidade. Ex.: "24  intensidade 0.72" com seta apontando NE.

  A cada concurso novo esses vetores mudam (o campo "respira" com o
  historico). Empilhando essas camadas, formamos um MAPA DE VELOCIDADE
  (como um mapa de calor, mas de "para onde o numero esta indo" em vez de
  "quanto ele esta quente").

  Depois soltamos uma PARTICULA nesse campo. Ela nao escolhe nada: apenas
  segue o vetor da celula onde esta, passo a passo, com atrito (perde
  energia aos poucos). Onde ela desacelera, fica presa (vetor quase zero)
  ou entra em loop (converge/oscila em volta do mesmo ponto) -> aquele
  numero vira CANDIDATO.

  Rodamos 6 particulas de "sementes" diferentes (numero mais frio, mais
  quente, mais atrasado, centro do ultimo sorteio, oposto do ultimo
  sorteio e uma semente pseudo-aleatoria fixa pelo concurso) -> 6
  candidatos = 1 jogo.

  SEGUNDA VERSAO (proxima coluna, mesma aba): o mesmo campo, mas com um
  "fator crescente" aplicado sobre o diferencial (o quanto cada numero
  mudou de frequencia recente vs anterior). Esse fator cresce ao longo do
  ciclo de concursos, oscila com uma senoide e ainda leva em conta os
  ACERTOS REAIS da versao 1 nos concursos mais recentes (feedback real).
  Resultado: uma segunda leva de candidatos que "vibra" um pouco diferente
  da primeira, de propósito -- e assim conseguimos comparar, concurso a
  concurso, como o padrao de oscilacao se comporta quando confrontado com
  os sorteios verdadeiros.

  Tudo isso roda em WALK-FORWARD (so usa dados ATE o concurso anterior,
  nunca espia o futuro) e grava, para cada concurso, os 6 candidatos de
  cada versao + acertos + erros + diferencial (distancia media ate o
  numero real mais proximo). No final gera tambem a PREVISAO para o
  proximo concurso (ainda nao sorteado).

  Ha CACHE INCREMENTAL: na proxima execucao so calcula os concursos novos.

SAIDA (no CHUTES_MEGA_SENA.xlsx, aba 'MegaFormula_ParticulaDirecional'):
  Tipo | Concurso | Direcao_V1 | N1..N6 (V1) | Acertos_V1 | Erros_V1 |
  Diferencial_V1 | Direcao_V2 | N1..N6 (V2) | Acertos_V2 | Erros_V2 |
  Diferencial_V2 | Fator_Crescente_V2 | Timestamp
  + bloco final "MAPA DE VELOCIDADE ATUAL" (grade 10x6 com intensidade e
    seta de cada uma das 60 casas, calculado com o historico completo).

  Copia tambem para Resultado/CHUTES_MEGA_SENA.xlsx e gera
  Resultado/relatorio_particula_direcional.md

Roda standalone:
    python mega_formula_particula_direcional.py
    python mega_formula_particula_direcional.py --desde 2500   # forca inicio
    python mega_formula_particula_direcional.py --rebuild      # refaz tudo
    python mega_formula_particula_direcional.py --limite 300   # so processa
                                                                # ate 300 concursos novos nesta rodada
"""

# [REORG] cwd-fix
import os as _os_reorg
_os_reorg.chdir(_os_reorg.path.dirname(_os_reorg.path.dirname(_os_reorg.path.abspath(__file__))))

import os
import sys
import math
import random
import logging
import argparse
import datetime
from collections import Counter, deque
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

logging.basicConfig(level=logging.INFO, format="%(asctime)s [particula] %(levelname)s: %(message)s")
log = logging.getLogger("mega_particula_direcional")

# [REORG] BASE_DIR sobe de src/ para a raiz
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS_BRUTOS = os.path.join(BASE_DIR, "pre_processados", "dados_brutos")
RESULTADO_DIR = os.path.join(BASE_DIR, "Resultado")
HISTORICO = os.path.join(DADOS_BRUTOS, "historico_mega_sena.xlsx")
CHUTES_XLSX = os.path.join(DADOS_BRUTOS, "CHUTES_MEGA_SENA.xlsx")

os.makedirs(RESULTADO_DIR, exist_ok=True)

ABA = "MegaFormula_ParticulaDirecional"

# ====================================================================== #
#  ESTILOS (mesma paleta usada no resto do projeto)                      #
# ====================================================================== #
FILL_HEADER = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
FILL_BLOCO = PatternFill(start_color="305496", end_color="305496", fill_type="solid")
FILL_INFO = PatternFill(start_color="E7E6E6", end_color="E7E6E6", fill_type="solid")
FILL_AMARELO = PatternFill(start_color="FFFF00", end_color="FFFF00", fill_type="solid")
FILL_VERDE = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
FILL_V1 = PatternFill(start_color="DDEBF7", end_color="DDEBF7", fill_type="solid")  # azul claro
FILL_V2 = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")  # amarelo claro
FILL_PREVISAO = PatternFill(start_color="FFD966", end_color="FFD966", fill_type="solid")  # dourado
FONT_HEADER = Font(color="FFFFFF", bold=True, size=11)
FONT_TITULO = Font(color="FFFFFF", bold=True, size=12)
FONT_BLOCO = Font(color="FFFFFF", bold=True, size=11)
BORDA = Border(*(Side(style="thin", color="999999"),) * 4)

# ====================================================================== #
#  GRADE 10x6 (o "volante"): numero 1..60 -> (linha, coluna)             #
# ====================================================================== #
N_LINHAS, N_COLS = 10, 6


def pos_da_celula(n: int) -> Tuple[int, int]:
    return (n - 1) // N_COLS, (n - 1) % N_COLS


def numero_da_pos(lin: int, col: int) -> int:
    lin = max(0, min(N_LINHAS - 1, lin))
    col = max(0, min(N_COLS - 1, col))
    return lin * N_COLS + col + 1


def vizinhos_grade(n: int) -> List[int]:
    """8 vizinhos validos (N,S,L,O + diagonais) respeitando a borda da grade."""
    lin, col = pos_da_celula(n)
    viz = []
    for dl in (-1, 0, 1):
        for dc in (-1, 0, 1):
            if dl == 0 and dc == 0:
                continue
            nl, nc = lin + dl, col + dc
            if 0 <= nl < N_LINHAS and 0 <= nc < N_COLS:
                viz.append(numero_da_pos(nl, nc))
    return viz


SETAS = ["→", "↗", "↑", "↖", "←", "↙", "↓", "↘"]  # 8 direcoes, indice = angulo // 45


def seta_da_direcao(dx: float, dy: float) -> str:
    """dx = deslocamento em coluna (direita+), dy = deslocamento em linha (baixo+).
    Convertido para orientacao "de tela normal" (cima = y negativo)."""
    if abs(dx) < 1e-6 and abs(dy) < 1e-6:
        return "•"
    ang = math.degrees(math.atan2(-dy, dx)) % 360  # -dy pq linha cresce p/ baixo
    idx = int(((ang + 22.5) % 360) // 45)
    return SETAS[idx]


# ====================================================================== #
#  LEITURA DO HISTORICO                                                  #
# ====================================================================== #
def carregar_historico() -> Tuple[Dict[int, List[int]], pd.DataFrame]:
    if not os.path.exists(HISTORICO):
        log.error(f"Historico nao encontrado em {HISTORICO}")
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
                           if t.strip().isdigit() and 1 <= int(t.strip()) <= 60})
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


# ====================================================================== #
#  CAMPO VETORIAL                                                        #
# ====================================================================== #
JANELA_RECENTE = 20
JANELA_ANTERIOR = 20
LIMIAR_CONVERGENCIA = 0.12
MAX_STEPS = 40
DT_INICIAL = 0.65
DT_DECAY = 0.965


def construir_campo(concursos_ordenados_desc: List[int], hist: Dict[int, List[int]],
                     fator_diferencial: float = 1.0) -> Dict[int, Dict]:
    """Constroi o campo vetorial usando SOMENTE concursos anteriores ao alvo
    (walk-forward). 'concursos_ordenados_desc' ja deve vir filtrado (mais
    recente primeiro) e conter apenas o passado permitido.

    Retorna, para cada numero 1..60:
      intensidade (0..1), vx, vy (direcao normalizada), diferencial cru,
      atraso (concursos desde a ultima vez que saiu).
    """
    recentes = concursos_ordenados_desc[:JANELA_RECENTE]
    anteriores = concursos_ordenados_desc[JANELA_RECENTE:JANELA_RECENTE + JANELA_ANTERIOR]

    freq_recente = Counter()
    for c in recentes:
        freq_recente.update(hist[c])
    freq_anterior = Counter()
    for c in anteriores:
        freq_anterior.update(hist[c])

    # atraso: quantos concursos (dos disponiveis, mais recente = 0) desde a ultima aparicao
    atraso: Dict[int, int] = {n: len(concursos_ordenados_desc) for n in range(1, 61)}
    for idx, c in enumerate(concursos_ordenados_desc):
        for n in hist[c]:
            if atraso[n] == len(concursos_ordenados_desc):
                atraso[n] = idx

    diferencial_raw: Dict[int, float] = {}
    for n in range(1, 61):
        dif = (freq_recente.get(n, 0) - freq_anterior.get(n, 0)) * fator_diferencial
        # atraso empurra levemente o numero pra "querer voltar" (favorece atrasados)
        dif += 0.04 * min(atraso[n], 60)
        diferencial_raw[n] = dif

    # normaliza intensidade para 0..1 via tanh (mantem sinal fora, so usa como base p/ magnitude)
    intensidade: Dict[int, float] = {}
    for n in range(1, 61):
        intensidade[n] = (math.tanh(diferencial_raw[n] / 6.0) + 1) / 2  # 0..1

    # direcao: soma vetorial apontando para os vizinhos "mais intensos" que o proprio
    campo: Dict[int, Dict] = {}
    for n in range(1, 61):
        lin0, col0 = pos_da_celula(n)
        acc_dx, acc_dy, peso_total = 0.0, 0.0, 0.0
        for viz in vizinhos_grade(n):
            lin1, col1 = pos_da_celula(viz)
            peso = intensidade[viz] - intensidade[n]
            if peso > 0:  # so "puxa" na direcao de vizinhos mais intensos
                acc_dx += (col1 - col0) * peso
                acc_dy += (lin1 - lin0) * peso
                peso_total += peso
        if peso_total > 1e-9:
            dx, dy = acc_dx / peso_total, acc_dy / peso_total
            norma = math.hypot(dx, dy) or 1.0
            dx, dy = dx / norma, dy / norma
        else:
            dx, dy = 0.0, 0.0
        campo[n] = {
            "vx": dx, "vy": dy,
            "intensidade": intensidade[n],
            "diferencial": diferencial_raw[n],
            "atraso": atraso[n],
            "seta": seta_da_direcao(dx, dy),
        }
    return campo


# ====================================================================== #
#  PARTICULA                                                             #
# ====================================================================== #
def simular_particula(campo: Dict[int, Dict], semente: int, rng: random.Random) -> Tuple[int, float]:
    """Solta uma particula na celula 'semente' e deixa ela seguir o campo,
    com atrito (dt decai a cada passo). Para quando a intensidade da celula
    atual fica abaixo do limiar (ficou 'presa'/convergiu), quando entra em
    loop curto (oscila entre as mesmas 2-3 casas) ou apos MAX_STEPS.
    Retorna (numero_final, menor_intensidade_observada)."""
    lin, col = pos_da_celula(semente)
    dt = DT_INICIAL
    historico_celulas = deque(maxlen=5)
    menor_intensidade = campo[semente]["intensidade"]

    for _ in range(MAX_STEPS):
        atual = numero_da_pos(round(lin), round(col))
        v = campo[atual]
        menor_intensidade = min(menor_intensidade, v["intensidade"])
        historico_celulas.append(atual)

        # ficou presa (campo quase parado aqui)
        if v["intensidade"] < LIMIAR_CONVERGENCIA:
            break
        # oscilando em loop curto (bate nas mesmas 2 casas repetidamente) = convergiu
        if len(historico_celulas) == 5 and len(set(list(historico_celulas)[-4:])) <= 2:
            break

        # pequeno chacoalhao aleatorio deterministico (a particula "nao escolhe", mas o
        # campo tem ruido natural de borda) -- mantem reprodutibilidade via rng seedado
        jitter = (rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05))

        lin += (v["vy"] + jitter[1]) * dt
        col += (v["vx"] + jitter[0]) * dt
        lin = max(0.0, min(N_LINHAS - 1, lin))
        col = max(0.0, min(N_COLS - 1, col))
        dt *= DT_DECAY

    final = numero_da_pos(round(lin), round(col))
    return final, menor_intensidade


def gerar_sementes(campo: Dict[int, Dict], ultimo_sorteio: List[int], concurso_alvo: int) -> List[int]:
    """6 sementes diversas: mais frio, mais quente, mais atrasado, centro do
    ultimo sorteio, oposto do ultimo sorteio, pseudo-aleatoria fixa pelo concurso."""
    por_intensidade = sorted(range(1, 61), key=lambda n: campo[n]["intensidade"])
    mais_frio = por_intensidade[0]
    mais_quente = por_intensidade[-1]
    mais_atrasado = max(range(1, 61), key=lambda n: campo[n]["atraso"])

    if ultimo_sorteio:
        lin_c = sum(pos_da_celula(n)[0] for n in ultimo_sorteio) / len(ultimo_sorteio)
        col_c = sum(pos_da_celula(n)[1] for n in ultimo_sorteio) / len(ultimo_sorteio)
        centro = numero_da_pos(round(lin_c), round(col_c))
        oposto = numero_da_pos(round(N_LINHAS - 1 - lin_c), round(N_COLS - 1 - col_c))
    else:
        centro, oposto = 30, 31

    rng_semente = random.Random(concurso_alvo * 7919)
    pseudo = rng_semente.randint(1, 60)

    return [mais_frio, mais_quente, mais_atrasado, centro, oposto, pseudo]


def gerar_candidatos(campo: Dict[int, Dict], ultimo_sorteio: List[int], concurso_alvo: int) -> Tuple[List[int], str]:
    """Roda as 6 particulas e devolve 6 candidatos unicos (com fallback pra
    completar caso duas particulas convirjam no mesmo numero)."""
    rng = random.Random(concurso_alvo * 104729)
    sementes = gerar_sementes(campo, ultimo_sorteio, concurso_alvo)

    escolhidos: List[int] = []
    setas: List[str] = []
    for s in sementes:
        n_final, _ = simular_particula(campo, s, rng)
        setas.append(campo[s]["seta"])
        tentativa = n_final
        # se ja escolhido, procura na vizinhanca a proxima celula de menor intensidade livre
        tentativas_extra = sorted(vizinhos_grade(tentativa) + [tentativa],
                                   key=lambda x: campo[x]["intensidade"])
        idx = 0
        while tentativa in escolhidos and idx < len(tentativas_extra):
            tentativa = tentativas_extra[idx]
            idx += 1
        if tentativa in escolhidos:
            # ultimo recurso: qualquer numero livre mais frio
            for n in sorted(range(1, 61), key=lambda x: campo[x]["intensidade"]):
                if n not in escolhidos:
                    tentativa = n
                    break
        escolhidos.append(tentativa)

    direcao_resumo = "".join(setas)
    return sorted(escolhidos[:6]), direcao_resumo


def diferencial_medio(candidatos: List[int], reais: List[int]) -> float:
    """Distancia media de cada candidato ate o numero real mais proximo
    (0 = acerto direto; quanto maior, mais 'longe' o padrao ficou)."""
    if not reais:
        return 0.0
    dists = [min(abs(c - r) for r in reais) for c in candidatos]
    return round(sum(dists) / len(dists), 2)


# ====================================================================== #
#  CACHE INCREMENTAL                                                     #
# ====================================================================== #
def ler_cache() -> Tuple[Optional[int], List[List]]:
    """Le a aba existente e devolve (ultimo_concurso_ja_processado, linhas_ja_gravadas).
    Ignora a linha de PREVISAO (ela e sempre recalculada no final)."""
    if not os.path.exists(CHUTES_XLSX):
        return None, []
    try:
        xls = pd.ExcelFile(CHUTES_XLSX, engine="openpyxl")
        if ABA not in xls.sheet_names:
            return None, []
        df = xls.parse(ABA, header=2)  # cabecalho esta na linha 3 (1-indexed)
        df = df[df["Tipo"] == "BACKTEST"]
        if df.empty:
            return None, []
        ultimo = int(df["Concurso"].max())
        linhas = df.values.tolist()
        return ultimo, linhas
    except Exception as e:
        log.warning(f"Nao foi possivel ler cache ({e}); recomecando do zero.")
        return None, []


# ====================================================================== #
#  GRAVACAO NO EXCEL                                                     #
# ====================================================================== #
COLUNAS = [
    "Tipo", "Concurso", "Direcao_V1", "N1_V1", "N2_V1", "N3_V1", "N4_V1", "N5_V1", "N6_V1",
    "Acertos_V1", "Erros_V1", "Diferencial_V1",
    "Direcao_V2", "N1_V2", "N2_V2", "N3_V2", "N4_V2", "N5_V2", "N6_V2",
    "Acertos_V2", "Erros_V2", "Diferencial_V2", "Fator_Crescente_V2", "Timestamp",
]


def gravar_aba(linhas: List[List], campo_atual: Dict[int, Dict], ultimo_sorteio: List[int],
               proximo: int, data_str: str):
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if os.path.exists(CHUTES_XLSX):
        wb = load_workbook(CHUTES_XLSX)
    else:
        wb = Workbook()
        if "Sheet" in wb.sheetnames:
            del wb["Sheet"]

    if ABA in wb.sheetnames:
        del wb[ABA]
    ws = wb.create_sheet(ABA, 0)

    n_col = len(COLUNAS)
    ultima_letra = get_column_letter(n_col)

    # titulo
    ws.merge_cells(f"A1:{ultima_letra}1")
    ws["A1"] = (f"MEGA FORMULA — CAMPO VETORIAL / PARTICULA DIRECIONAL  |  {ts}  |  "
                f"Proximo: concurso {proximo} ({data_str})")
    ws["A1"].font = FONT_TITULO
    ws["A1"].fill = FILL_HEADER
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 28

    # explicacao
    ws.merge_cells(f"A2:{ultima_letra}2")
    ws["A2"] = ("Cada casa do volante (1-60) vira uma celula com vetor (direcao + intensidade). "
                "6 particulas (semente fria, quente, atrasada, centro/oposto do ultimo sorteio e "
                "pseudo-aleatoria) seguem o campo ate desacelerar, ficar presas ou convergir em loop "
                "-- esses pontos finais viram os 6 candidatos (V1). A V2 usa o mesmo campo com um "
                "fator crescente/oscilante aplicado ao diferencial (realimentado pelos acertos reais "
                "recentes), gerando uma segunda leva que 'vibra' naturalmente diferente da primeira. "
                "Diferencial = distancia media de cada candidato ate o numero real mais proximo "
                "(0 = acerto direto).")
    ws["A2"].font = Font(italic=True)
    ws["A2"].fill = FILL_INFO
    ws["A2"].alignment = Alignment(horizontal="center", wrap_text=True)
    ws.row_dimensions[2].height = 58

    # cabecalho
    for ci, h in enumerate(COLUNAS, 1):
        c = ws.cell(row=3, column=ci, value=h)
        c.fill = FILL_HEADER
        c.font = FONT_HEADER
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = BORDA
    ws.row_dimensions[3].height = 30

    idx_n1_v1 = COLUNAS.index("N1_V1") + 1
    idx_n1_v2 = COLUNAS.index("N1_V2") + 1
    idx_tipo = COLUNAS.index("Tipo") + 1

    row = 4
    for linha in linhas:
        for ci, valor in enumerate(linha, 1):
            c = ws.cell(row=row, column=ci, value=valor)
            c.border = BORDA
            c.alignment = Alignment(horizontal="center")
            if ci in range(idx_n1_v1, idx_n1_v1 + 6):
                c.fill = FILL_V1
                c.font = Font(bold=True)
            elif ci in range(idx_n1_v2, idx_n1_v2 + 6):
                c.fill = FILL_V2
                c.font = Font(bold=True)
        if str(linha[idx_tipo - 1]) == "PREVISAO":
            for ci in range(1, n_col + 1):
                ws.cell(row=row, column=ci).fill = FILL_PREVISAO
        row += 1

    # resumo estatistico (medias)
    backtest_rows = [l for l in linhas if str(l[idx_tipo - 1]) == "BACKTEST"]
    if backtest_rows:
        idx_ac_v1 = COLUNAS.index("Acertos_V1")
        idx_ac_v2 = COLUNAS.index("Acertos_V2")
        idx_dif_v1 = COLUNAS.index("Diferencial_V1")
        idx_dif_v2 = COLUNAS.index("Diferencial_V2")
        media_ac_v1 = sum(l[idx_ac_v1] for l in backtest_rows) / len(backtest_rows)
        media_ac_v2 = sum(l[idx_ac_v2] for l in backtest_rows) / len(backtest_rows)
        media_dif_v1 = sum(l[idx_dif_v1] for l in backtest_rows) / len(backtest_rows)
        media_dif_v2 = sum(l[idx_dif_v2] for l in backtest_rows) / len(backtest_rows)

        row += 1
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=n_col)
        ws.cell(row=row, column=1,
                value=(f"RESUMO ({len(backtest_rows)} concursos em backtest)  |  "
                       f"Media acertos V1: {media_ac_v1:.2f}/6  |  Media acertos V2: {media_ac_v2:.2f}/6  |  "
                       f"Media diferencial V1: {media_dif_v1:.2f}  |  Media diferencial V2: {media_dif_v2:.2f}"))
        ws.cell(row=row, column=1).fill = FILL_BLOCO
        ws.cell(row=row, column=1).font = FONT_BLOCO
        ws.cell(row=row, column=1).alignment = Alignment(horizontal="center")
        row += 2

    # ---------------------------------------------------------------- #
    #  MAPA DE VELOCIDADE ATUAL (grade 10x6, com base no historico todo) #
    # ---------------------------------------------------------------- #
    row += 1
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=n_col)
    ws.cell(row=row, column=1, value="MAPA DE VELOCIDADE ATUAL (campo calculado com o historico completo)")
    ws.cell(row=row, column=1).fill = FILL_BLOCO
    ws.cell(row=row, column=1).font = FONT_BLOCO
    ws.cell(row=row, column=1).alignment = Alignment(horizontal="center")
    row += 1
    mapa_inicio = row
    for lin in range(N_LINHAS):
        for col in range(N_COLS):
            n = numero_da_pos(lin, col)
            v = campo_atual[n]
            cel = ws.cell(row=mapa_inicio + lin, column=1 + col,
                           value=f"{n:02d} {v['seta']} {v['intensidade']:.2f}")
            cel.border = BORDA
            cel.alignment = Alignment(horizontal="center")
            # heatmap simples: intensidade 0(azul)->1(vermelho)
            r_ = int(255 * v["intensidade"])
            b_ = int(255 * (1 - v["intensidade"]))
            cel.fill = PatternFill(start_color=f"{r_:02X}{80:02X}{b_:02X}",
                                    end_color=f"{r_:02X}{80:02X}{b_:02X}", fill_type="solid")
            cel.font = Font(color="FFFFFF", bold=True, size=9)
        ws.row_dimensions[mapa_inicio + lin].height = 22

    # larguras
    ws.column_dimensions["A"].width = 12
    ws.column_dimensions["B"].width = 12
    for ci in range(3, n_col + 1):
        letra = get_column_letter(ci)
        atual = ws.column_dimensions[letra].width or 0
        ws.column_dimensions[letra].width = max(atual, 12)

    ws.freeze_panes = "A4"
    wb.save(CHUTES_XLSX)
    log.info(f"Aba '{ABA}' salva em {CHUTES_XLSX}")

    try:
        import shutil
        shutil.copy2(CHUTES_XLSX, os.path.join(RESULTADO_DIR, "CHUTES_MEGA_SENA.xlsx"))
    except Exception as e:
        log.warning(f"Falha copiando para Resultado/: {e}")


def gerar_relatorio(linhas: List[List], proximo: int, data_str: str):
    idx_tipo = COLUNAS.index("Tipo")
    backtest_rows = [l for l in linhas if str(l[idx_tipo]) == "BACKTEST"]
    previsao_rows = [l for l in linhas if str(l[idx_tipo]) == "PREVISAO"]

    md = []
    md.append("# Relatorio — Campo Vetorial / Particula Direcional")
    md.append("")
    md.append(f"**Gerado:** {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    md.append(f"**Proximo sorteio:** concurso {proximo} ({data_str})")
    md.append("")
    md.append("## A ideia")
    md.append("")
    md.append("Cada numero do volante vira uma celula com vetor (direcao + intensidade), "
               "formando um campo que muda a cada concurso. Uma particula e solta em 6 "
               "sementes diferentes e segue o campo ate desacelerar/convergir; os pontos "
               "finais viram os 6 candidatos. Uma segunda versao aplica um fator crescente "
               "e oscilante sobre o diferencial, realimentado pelos acertos reais recentes.")
    md.append("")
    if backtest_rows:
        idx_ac_v1 = COLUNAS.index("Acertos_V1")
        idx_ac_v2 = COLUNAS.index("Acertos_V2")
        idx_dif_v1 = COLUNAS.index("Diferencial_V1")
        idx_dif_v2 = COLUNAS.index("Diferencial_V2")
        media_ac_v1 = sum(l[idx_ac_v1] for l in backtest_rows) / len(backtest_rows)
        media_ac_v2 = sum(l[idx_ac_v2] for l in backtest_rows) / len(backtest_rows)
        media_dif_v1 = sum(l[idx_dif_v1] for l in backtest_rows) / len(backtest_rows)
        media_dif_v2 = sum(l[idx_dif_v2] for l in backtest_rows) / len(backtest_rows)
        md.append(f"## Backtest walk-forward ({len(backtest_rows)} concursos)")
        md.append("")
        md.append(f"- Media de acertos V1: **{media_ac_v1:.2f}/6**")
        md.append(f"- Media de acertos V2: **{media_ac_v2:.2f}/6**")
        md.append(f"- Diferencial medio V1: **{media_dif_v1:.2f}**")
        md.append(f"- Diferencial medio V2: **{media_dif_v2:.2f}**")
        md.append("")
    if previsao_rows:
        p = previsao_rows[-1]
        idx_n1v1 = COLUNAS.index("N1_V1")
        idx_n1v2 = COLUNAS.index("N1_V2")
        nums_v1 = p[idx_n1v1:idx_n1v1 + 6]
        nums_v2 = p[idx_n1v2:idx_n1v2 + 6]
        md.append(f"## Previsao para o concurso {proximo}")
        md.append("")
        md.append(f"- **V1:** {', '.join(f'{int(n):02d}' for n in nums_v1)}")
        md.append(f"- **V2:** {', '.join(f'{int(n):02d}' for n in nums_v2)}")
        md.append("")

    md_path = os.path.join(RESULTADO_DIR, "relatorio_particula_direcional.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    log.info(f"Relatorio salvo em {md_path}")


# ====================================================================== #
#  MAIN / WALK-FORWARD                                                   #
# ====================================================================== #
def main():
    parser = argparse.ArgumentParser(description="Campo vetorial / particula direcional - Mega Sena")
    parser.add_argument("--desde", type=int, default=None,
                         help="Forca reprocessar a partir deste concurso (ignora cache)")
    parser.add_argument("--rebuild", action="store_true", help="Ignora cache e refaz tudo")
    parser.add_argument("--limite", type=int, default=None,
                         help="Processa no maximo N concursos novos nesta rodada")
    args = parser.parse_args()

    hist, df_hist = carregar_historico()
    if not hist:
        log.error("Sem historico disponivel. Abortando.")
        return 1

    concursos_asc = sorted(hist.keys())
    minimo_necessario = JANELA_RECENTE + JANELA_ANTERIOR + 1  # precisa de historico suficiente

    ultimo_cache, linhas_cache = (None, []) if args.rebuild else ler_cache()

    if args.desde is not None:
        inicio = args.desde
        linhas_cache = [l for l in linhas_cache if int(l[COLUNAS.index("Concurso")]) < inicio]
    elif ultimo_cache is not None:
        inicio = ultimo_cache + 1
    else:
        inicio = concursos_asc[minimo_necessario] if len(concursos_asc) > minimo_necessario else concursos_asc[-1]

    alvo_concursos = [c for c in concursos_asc if c >= inicio]
    if args.limite is not None:
        alvo_concursos = alvo_concursos[:args.limite]

    log.info(f"Total historico: {len(concursos_asc)} | Ja em cache: {len(linhas_cache)} | "
             f"Novos a processar agora: {len(alvo_concursos)}")

    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    novas_linhas: List[List] = []

    # feedback real: guarda os ultimos acertos da V1 para influenciar o fator crescente da V2
    feedback_acertos_v1 = deque(maxlen=10)
    ciclo_v2 = 0

    for concurso in alvo_concursos:
        passado_desc = [c for c in concursos_asc if c < concurso][::-1]
        if len(passado_desc) < minimo_necessario:
            continue  # historico insuficiente pra montar as janelas

        reais = hist[concurso]
        idx_no_historico_ate_aqui = concursos_asc.index(concurso)
        ultimo_sorteio = hist[passado_desc[0]] if passado_desc else []

        # ---- V1: campo "cru" ----
        campo_v1 = construir_campo(passado_desc, hist, fator_diferencial=1.0)
        cand_v1, dir_v1 = gerar_candidatos(campo_v1, ultimo_sorteio, concurso)
        acertos_v1 = len(set(cand_v1) & set(reais))
        dif_v1 = diferencial_medio(cand_v1, reais)

        # ---- V2: fator crescente + oscilante + feedback dos acertos reais recentes ----
        ciclo_v2 += 1
        base_cresc = 1.0 + 0.5 * ((ciclo_v2 % 50) / 50.0)          # cresce e reseta a cada 50 concursos
        oscilacao = 1.0 + 0.12 * math.sin(ciclo_v2 * 0.3)          # oscila naturalmente
        media_feedback = (sum(feedback_acertos_v1) / len(feedback_acertos_v1)
                           if feedback_acertos_v1 else 0.0)
        fator_feedback = 1.0 + 0.05 * media_feedback                # afetado pelos sorteios reais
        fator_v2 = round(base_cresc * oscilacao * fator_feedback, 4)

        campo_v2 = construir_campo(passado_desc, hist, fator_diferencial=fator_v2)
        cand_v2, dir_v2 = gerar_candidatos(campo_v2, ultimo_sorteio, concurso + 500000)  # semente distinta da V1
        acertos_v2 = len(set(cand_v2) & set(reais))
        dif_v2 = diferencial_medio(cand_v2, reais)

        feedback_acertos_v1.append(acertos_v1)

        novas_linhas.append([
            "BACKTEST", concurso, dir_v1, *cand_v1, acertos_v1, 6 - acertos_v1, dif_v1,
            dir_v2, *cand_v2, acertos_v2, 6 - acertos_v2, dif_v2, fator_v2, ts,
        ])

    todas_linhas = linhas_cache + novas_linhas
    todas_linhas.sort(key=lambda l: int(l[COLUNAS.index("Concurso")]))

    # ---- PREVISAO para o proximo concurso (nunca sorteado) ----
    proximo, data_str = calcular_proximo(hist, df_hist)
    passado_completo_desc = concursos_asc[::-1]
    ultimo_sorteio = hist[concursos_asc[-1]]

    campo_previsao_v1 = construir_campo(passado_completo_desc, hist, fator_diferencial=1.0)
    cand_prev_v1, dir_prev_v1 = gerar_candidatos(campo_previsao_v1, ultimo_sorteio, proximo)

    ciclo_final = ciclo_v2 + 1
    base_cresc = 1.0 + 0.5 * ((ciclo_final % 50) / 50.0)
    oscilacao = 1.0 + 0.12 * math.sin(ciclo_final * 0.3)
    media_feedback = (sum(feedback_acertos_v1) / len(feedback_acertos_v1)) if feedback_acertos_v1 else 0.0
    fator_prev_v2 = round(base_cresc * oscilacao * (1.0 + 0.05 * media_feedback), 4)
    campo_previsao_v2 = construir_campo(passado_completo_desc, hist, fator_diferencial=fator_prev_v2)
    cand_prev_v2, dir_prev_v2 = gerar_candidatos(campo_previsao_v2, ultimo_sorteio, proximo + 500000)

    linha_previsao = [
        "PREVISAO", proximo, dir_prev_v1, *cand_prev_v1, "-", "-", "-",
        dir_prev_v2, *cand_prev_v2, "-", "-", "-", fator_prev_v2, ts,
    ]
    todas_linhas.append(linha_previsao)

    log.info(f"PREVISAO concurso {proximo}: V1={cand_prev_v1}  V2={cand_prev_v2}")

    gravar_aba(todas_linhas, campo_previsao_v1, ultimo_sorteio, proximo, data_str)
    gerar_relatorio(todas_linhas, proximo, data_str)

    log.info("=" * 64)
    log.info("CAMPO VETORIAL / PARTICULA DIRECIONAL — CONCLUIDO")
    log.info("=" * 64)
    return 0


if __name__ == "__main__":
    sys.exit(main())
