# -*- coding: utf-8 -*-
"""
mega_formula_5_quase_planetas.py
====================================
ETAPA 9 — "QUASE PLANETAS": CAMPO DE POTENCIAL + PARTICULAS

Origem da ideia (conversa registrada com o Doug):

  A proposta original comparava a Mega-Sena ao problema dos tres corpos:
  uma "esfera" percorrendo o historico de concursos como se fossem corpos
  celestes. A revisao feita aqui muda a interpretacao para algo mais correto
  fisicamente e mais honesto estatisticamente:

    - NAO existe um sistema de equacoes conhecido regendo os sorteios (ao
      contrario do three-body problem, que e determinista). Entao nao
      assumimos um "atrator oculto real" -- so investigamos se o HISTORICO,
      tratado como uma paisagem de densidade, produz regioes que se repetem
      quando exploradas por trajetorias independentes.

    - Em vez de uma esfera "prevendo" o proximo numero, cada concurso passa a
      exercer uma pequena influencia (um "campo") sobre um espaco de 60
      posicoes (grade 6x10, a mesma grade visual usada nas outras etapas).
      Concursos mais recentes pesam mais (decaimento exponencial), como
      massas "mais quentes e proximas".

    - Uma ou mais particulas se movem nesse campo por gradiente (rolando
      para dentro dos pocos de densidade) e por ruido (dinamica de Langevin:
      gradiente + choque aleatorio), revelando:
         * corredores (trajetorias que varias particulas repetem)
         * zonas atrativas (alta densidade acumulada de visitas)
         * zonas repelentes (baixa densidade, "vazios" persistentes)

  A pergunta de pesquisa nao e "qual numero vem depois". E: "se eu
  transformar o historico da Mega numa paisagem dinamica, surgem trajetorias
  recorrentes quando reamostro o processo (particulas independentes,
  metades diferentes do historico)?" Essa etapa MEDE isso (ver
  "Teste de recorrencia" no relatorio) em vez de so assumir que sim.

CINCO "PLANETAS" (particulas), cada um com uma dinamica diferente:

  PLANETA 1 — INERCIA (HOT):
      Comeca no numero mais quente (maior densidade recente) e desce o
      gradiente do campo (quase sem ruido). Testa a hipotese de inercia:
      "quente puxa para perto de quente".

  PLANETA 2 — REVERSAO (COLD):
      Comeca no numero mais frio (maior atraso) e desce o mesmo gradiente.
      Se a trajetoria dele convergir para as MESMAS regioes do Planeta 1,
      isso sugere que o campo tem atratores robustos (independem do ponto
      de partida). Se convergir para regioes diferentes, sugere que o campo
      tem varios pocos distintos.

  PLANETA 3 — CAOS (BROWNIANO):
      Ruido domina sobre o gradiente (passeio quase aleatorio, levemente
      influenciado pelo campo). Funciona como um "detector de corredores":
      onde ele passa mais nao e porque foi empurrado com forca, e porque a
      regiao e mais larga/conectada no campo.

  PLANETA 4 — CONSENSO (ENXAME):
      Nao e uma particula so: e um ENXAME de particulas independentes,
      cada uma comecando de um ponto aleatorio diferente, com dinamica de
      Langevin (gradiente + ruido moderado). O "jogo" desse planeta e onde o
      enxame, no conjunto, mais se acumula -- ou seja, o consenso estatistico
      de varias trajetorias independentes sobre a mesma paisagem.

  PLANETA 5 — PERIFERIA (ANTI-GRADIENTE):
      Sobe o gradiente (foge das massas) em vez de descer. Deliberadamente
      mapeia as zonas repelentes / pouco exploradas do campo -- o oposto dos
      outros 4. Funciona como "complemento", cobrindo o que os outros
      planetas normalmente ignoram.

TESTE DE RECORRENCIA (validacao honesta da ideia original):
  O historico e dividido em duas metades (concursos mais antigos / mais
  recentes). Um enxame independente (como o Planeta 4) roda em cada metade.
  Medimos quantos numeros do TOP-24 de uma metade tambem aparecem no TOP-24
  da outra metade (indice de Jaccard). Isso responde diretamente a pergunta
  original: "a particula comeca sempre a passar pelas mesmas regioes?" --
  com um numero, nao com uma impressao.

SAIDA:
  pre_processados/dados_brutos/CHUTES_MEGA_SENA.xlsx  aba MegaFormula_QuasePlanetas
  Resultado/CHUTES_MEGA_SENA.xlsx                       (copia)
  Resultado/relatorio_quase_planetas.md

Roda standalone:
    python mega_formula_5_quase_planetas.py
"""

# [REORG] cwd-fix (mesmo padrao dos outros modulos da etapa)
import os as _os_reorg
_os_reorg.chdir(_os_reorg.path.dirname(_os_reorg.path.abspath(__file__)))

import os
import sys
import math
import random
import logging
import datetime
from collections import Counter, defaultdict
from typing import Dict, List, Set, Tuple, Optional

try:
    import pandas as pd
    import numpy as np
    from openpyxl import load_workbook, Workbook
    from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
except ImportError as e:
    print(f"[ERRO] Dependencia faltando: {e}")
    sys.exit(1)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [quase_planetas] %(levelname)s: %(message)s")
log = logging.getLogger("mega_quase_planetas")

random.seed(42)
np.random.seed(42)

# ====================================================================== #
#  CAMINHOS (mesmo layout do projeto — ajuste automatico se rodar de src/
#  ou da raiz do projeto)
# ====================================================================== #
_HERE = os.path.dirname(os.path.abspath(__file__))
if os.path.basename(_HERE) == "src":
    BASE_DIR = os.path.dirname(_HERE)
else:
    BASE_DIR = _HERE
    if os.path.isdir(os.path.join(BASE_DIR, "src")) is False and \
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
FILL_HEADER = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
FILL_BLOCO = PatternFill(start_color="305496", end_color="305496", fill_type="solid")
FILL_INFO = PatternFill(start_color="E7E6E6", end_color="E7E6E6", fill_type="solid")
FONT_HEADER = Font(color="FFFFFF", bold=True, size=11)
FONT_TITULO = Font(color="FFFFFF", bold=True, size=12)
FONT_BLOCO = Font(color="FFFFFF", bold=True, size=11)
BORDA = Border(*(Side(style="thin", color="999999"),) * 4)

COR_PLANETA = {
    1: PatternFill(start_color="F8CBAD", end_color="F8CBAD", fill_type="solid"),  # vermelho = INERCIA/HOT
    2: PatternFill(start_color="BDD7EE", end_color="BDD7EE", fill_type="solid"),  # azul = REVERSAO/COLD
    3: PatternFill(start_color="D9C2E9", end_color="D9C2E9", fill_type="solid"),  # roxo = CAOS
    4: PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid"),  # verde = CONSENSO
    5: PatternFill(start_color="FFE699", end_color="FFE699", fill_type="solid"),  # laranja = PERIFERIA
}
NOME_PLANETA = {
    1: "INERCIA (HOT)",
    2: "REVERSAO (COLD)",
    3: "CAOS (BROWNIANO)",
    4: "CONSENSO (ENXAME)",
    5: "PERIFERIA (ANTI-GRADIENTE)",
}

N_MIN, N_MAX = 1, 60
GRID_COLS = 10
GRID_ROWS = 6  # 60 numeros = 6 linhas x 10 colunas (mesma grade visual do projeto)


# ====================================================================== #
#  GRADE (mapa numero <-> posicao)
# ====================================================================== #
def numero_para_pos(n: int) -> Tuple[float, float]:
    idx = n - 1
    row = idx // GRID_COLS
    col = idx % GRID_COLS
    return float(col), float(row)


def pos_para_numero_mais_proximo(x: float, y: float) -> int:
    col = int(round(x))
    row = int(round(y))
    col = min(max(col, 0), GRID_COLS - 1)
    row = min(max(row, 0), GRID_ROWS - 1)
    return row * GRID_COLS + col + 1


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
                        if cand.weekday() in (1, 5):  # ter/sab
                            data_str = cand.strftime("%d/%m/%Y")
                            break
            except Exception:
                pass
            break
    return proximo, data_str


# ====================================================================== #
#  CAMPO DE POTENCIAL
#  Cada concurso deixa uma "marca" (bump gaussiano) na grade, ponderada
#  por recencia. A densidade acumulada e a "massa" do campo; o potencial
#  usado pelas particulas e o negativo da densidade (poco = muita massa).
# ====================================================================== #
def construir_campo(hist: Dict[int, List[int]], half_life: float = 300.0,
                     sigma: float = 1.35) -> np.ndarray:
    """Retorna uma matriz de densidade (GRID_ROWS x GRID_COLS)."""
    densidade = np.zeros((GRID_ROWS, GRID_COLS), dtype=np.float64)
    concs = sorted(hist.keys(), reverse=True)  # 0 = mais recente

    # pre-computa grade de coordenadas
    ys, xs = np.mgrid[0:GRID_ROWS, 0:GRID_COLS]
    ys = ys.astype(np.float64)
    xs = xs.astype(np.float64)

    for age, c in enumerate(concs):
        peso = 0.5 ** (age / half_life)
        for n in hist[c]:
            cx, cy = numero_para_pos(n)
            bump = peso * np.exp(-(((xs - cx) ** 2 + (ys - cy) ** 2) / (2 * sigma ** 2)))
            densidade += bump

    # normaliza para 0..1 (facilita leitura/relatorio)
    if densidade.max() > 0:
        densidade = densidade / densidade.max()
    return densidade


def gradiente(campo: np.ndarray, x: float, y: float) -> Tuple[float, float]:
    """Gradiente numerico (diferencas finitas) da densidade em (x,y), com
    interpolacao bilinear simples e bordas espelhadas."""
    def amostra(xx, yy):
        xx = min(max(xx, 0.0), GRID_COLS - 1.0)
        yy = min(max(yy, 0.0), GRID_ROWS - 1.0)
        x0, y0 = int(math.floor(xx)), int(math.floor(yy))
        x1, y1 = min(x0 + 1, GRID_COLS - 1), min(y0 + 1, GRID_ROWS - 1)
        fx, fy = xx - x0, yy - y0
        v00, v10 = campo[y0, x0], campo[y0, x1]
        v01, v11 = campo[y1, x0], campo[y1, x1]
        return (v00 * (1 - fx) * (1 - fy) + v10 * fx * (1 - fy) +
                v01 * (1 - fx) * fy + v11 * fx * fy)

    eps = 0.35
    dx = (amostra(x + eps, y) - amostra(x - eps, y)) / (2 * eps)
    dy = (amostra(x, y + eps) - amostra(x, y - eps)) / (2 * eps)
    return dx, dy


# ====================================================================== #
#  DINAMICA DA PARTICULA (Langevin: gradiente + ruido, com reflexao na
#  borda da grade)
# ====================================================================== #
def simular_particula(campo: np.ndarray, x0: float, y0: float,
                       passos: int, forca_gradiente: float, ruido: float,
                       sentido: int = 1, passo_max: float = 0.9,
                       rng: Optional[np.random.RandomState] = None) -> List[Tuple[float, float]]:
    """sentido=+1 desce o gradiente (vai para densidade alta),
       sentido=-1 sobe o gradiente (foge da densidade / periferia)."""
    if rng is None:
        rng = np.random.RandomState(0)
    x, y = x0, y0
    trajetoria = [(x, y)]
    for _ in range(passos):
        gx, gy = gradiente(campo, x, y)
        norm = math.hypot(gx, gy) + 1e-9
        gx, gy = gx / norm, gy / norm
        ruido_x = rng.normal(0, ruido)
        ruido_y = rng.normal(0, ruido)
        dx = sentido * forca_gradiente * gx + ruido_x
        dy = sentido * forca_gradiente * gy + ruido_y
        # limita o passo
        step_norm = math.hypot(dx, dy)
        if step_norm > passo_max:
            dx = dx / step_norm * passo_max
            dy = dy / step_norm * passo_max
        x = x + dx
        y = y + dy
        # reflexao nas bordas da grade
        if x < 0:
            x = -x
        if x > GRID_COLS - 1:
            x = 2 * (GRID_COLS - 1) - x
        if y < 0:
            y = -y
        if y > GRID_ROWS - 1:
            y = 2 * (GRID_ROWS - 1) - y
        x = min(max(x, 0.0), GRID_COLS - 1.0)
        y = min(max(y, 0.0), GRID_ROWS - 1.0)
        trajetoria.append((x, y))
    return trajetoria


def trajetoria_para_numeros_top(trajetoria: List[Tuple[float, float]], k: int = 6) -> List[int]:
    contagem = Counter()
    for (x, y) in trajetoria:
        contagem[pos_para_numero_mais_proximo(x, y)] += 1
    mais_comuns = [n for n, _ in contagem.most_common(k)]
    if len(mais_comuns) < k:
        # completa com vizinhos do ultimo ponto visitado, evitando repetir
        ultimo_n = pos_para_numero_mais_proximo(*trajetoria[-1])
        for delta in range(1, N_MAX):
            for cand in (ultimo_n - delta, ultimo_n + delta):
                if N_MIN <= cand <= N_MAX and cand not in mais_comuns:
                    mais_comuns.append(cand)
                if len(mais_comuns) >= k:
                    break
            if len(mais_comuns) >= k:
                break
    return sorted(mais_comuns[:k])


# ====================================================================== #
#  OS 5 PLANETAS
# ====================================================================== #
def planeta_1_inercia(campo: np.ndarray, freq_recente: Counter) -> Tuple[List[int], List[Tuple[float, float]]]:
    n_quente = freq_recente.most_common(1)[0][0] if freq_recente else 1
    x0, y0 = numero_para_pos(n_quente)
    traj = simular_particula(campo, x0, y0, passos=250, forca_gradiente=0.55, ruido=0.12,
                              sentido=1, rng=np.random.RandomState(1))
    return trajetoria_para_numeros_top(traj), traj


def planeta_2_reversao(campo: np.ndarray, freq_global: Counter, hist_len: int) -> Tuple[List[int], List[Tuple[float, float]]]:
    # numero mais "atrasado" (menor frequencia global, proxy simples de atraso)
    todos = {n: freq_global.get(n, 0) for n in range(N_MIN, N_MAX + 1)}
    n_frio = min(todos, key=todos.get)
    x0, y0 = numero_para_pos(n_frio)
    traj = simular_particula(campo, x0, y0, passos=250, forca_gradiente=0.55, ruido=0.12,
                              sentido=1, rng=np.random.RandomState(2))
    return trajetoria_para_numeros_top(traj), traj


def planeta_3_caos(campo: np.ndarray) -> Tuple[List[int], List[Tuple[float, float]]]:
    x0, y0 = (GRID_COLS - 1) / 2.0, (GRID_ROWS - 1) / 2.0  # centro da grade
    traj = simular_particula(campo, x0, y0, passos=400, forca_gradiente=0.10, ruido=0.55,
                              sentido=1, rng=np.random.RandomState(3))
    return trajetoria_para_numeros_top(traj), traj


def planeta_4_consenso(campo: np.ndarray, n_particulas: int = 300, passos: int = 120
                        ) -> Tuple[List[int], Counter]:
    rng = np.random.RandomState(4)
    visitas = Counter()
    for i in range(n_particulas):
        x0 = rng.uniform(0, GRID_COLS - 1)
        y0 = rng.uniform(0, GRID_ROWS - 1)
        traj = simular_particula(campo, x0, y0, passos=passos, forca_gradiente=0.35, ruido=0.30,
                                  sentido=1, rng=np.random.RandomState(1000 + i))
        # so conta a segunda metade da trajetoria (regime "estacionario",
        # depois que a particula ja migrou do ponto de partida aleatorio)
        for (x, y) in traj[len(traj) // 2:]:
            visitas[pos_para_numero_mais_proximo(x, y)] += 1
    top6 = sorted([n for n, _ in visitas.most_common(6)])
    return top6, visitas


def planeta_5_periferia(campo: np.ndarray, visitas_consenso: Counter) -> Tuple[List[int], List[Tuple[float, float]]]:
    # comeca no ponto de maior densidade (o "centro de massa" do campo) e
    # sobe o gradiente para fugir dele -> mapeia a periferia/zonas frias
    idx = np.unravel_index(np.argmax(campo), campo.shape)
    y0, x0 = float(idx[0]), float(idx[1])
    traj = simular_particula(campo, x0, y0, passos=250, forca_gradiente=0.45, ruido=0.15,
                              sentido=-1, rng=np.random.RandomState(5))
    numeros = trajetoria_para_numeros_top(traj, k=12)
    # prioriza os que quase nunca aparecem no enxame de consenso (planeta 4)
    numeros.sort(key=lambda n: visitas_consenso.get(n, 0))
    return sorted(numeros[:6]), traj


# ====================================================================== #
#  TESTE DE RECORRENCIA (valida a pergunta de pesquisa original)
# ====================================================================== #
def teste_recorrencia(hist: Dict[int, List[int]], top_n: int = 24) -> Dict:
    concs = sorted(hist.keys())
    meio = len(concs) // 2
    metade_antiga = {c: hist[c] for c in concs[:meio]}
    metade_nova = {c: hist[c] for c in concs[meio:]}

    if len(metade_antiga) < 20 or len(metade_nova) < 20:
        return {"valido": False}

    campo_a = construir_campo(metade_antiga)
    campo_b = construir_campo(metade_nova)

    _, visitas_a = planeta_4_consenso(campo_a, n_particulas=200, passos=120)
    _, visitas_b = planeta_4_consenso(campo_b, n_particulas=200, passos=120)

    top_a = set(n for n, _ in visitas_a.most_common(top_n))
    top_b = set(n for n, _ in visitas_b.most_common(top_n))

    inter = top_a & top_b
    uniao = top_a | top_b
    jaccard = len(inter) / len(uniao) if uniao else 0.0
    esperado_acaso = top_n / N_MAX  # fracao esperada de sobreposicao ao acaso

    return {
        "valido": True,
        "n_antiga": len(metade_antiga),
        "n_nova": len(metade_nova),
        "top_a": sorted(top_a),
        "top_b": sorted(top_b),
        "intersecao": sorted(inter),
        "jaccard": jaccard,
        "overlap_pct": len(inter) / top_n if top_n else 0.0,
        "esperado_acaso_pct": esperado_acaso,
    }


# ====================================================================== #
#  GRAVACAO NO EXCEL
# ====================================================================== #
def gravar_aba(planetas: List[Tuple[int, List[int]]], campo: np.ndarray,
               hist: Dict[int, List[int]], proximo: int, data_str: str,
               teste_rec: Dict):
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if os.path.exists(CHUTES_XLSX):
        wb = load_workbook(CHUTES_XLSX)
    else:
        wb = Workbook()
        if "Sheet" in wb.sheetnames:
            del wb["Sheet"]

    ABA = "MegaFormula_QuasePlanetas"
    if ABA in wb.sheetnames:
        del wb[ABA]
    ws = wb.create_sheet(ABA)

    n_concursos = len(hist)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=12)
    ws["A1"] = (f"MEGA FORMULA — QUASE PLANETAS (campo de potencial + particulas)  |  {ts}  |  "
                f"Proximo: {data_str}  |  Concurso {proximo}")
    ws["A1"].fill = FILL_HEADER
    ws["A1"].font = FONT_TITULO
    ws["A1"].alignment = Alignment(horizontal="center")

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=12)
    ws["A2"] = (f"Campo construido com {n_concursos} concursos (peso por recencia, meia-vida 300 "
                f"concursos). Cada 'planeta' e uma particula com dinamica propria (gradiente + ruido) "
                f"sobre a grade 6x10 (mesma grade visual do projeto).")
    ws["A2"].font = Font(italic=True)

    ws.merge_cells(start_row=3, start_column=1, end_row=3, end_column=12)
    if teste_rec.get("valido"):
        ws["A3"] = (f"Teste de recorrencia (metade antiga vs metade nova do historico): "
                    f"sobreposicao do TOP-24 = {teste_rec['overlap_pct']*100:.1f}% "
                    f"(indice de Jaccard = {teste_rec['jaccard']:.3f}; acaso esperaria ~"
                    f"{teste_rec['esperado_acaso_pct']*100:.1f}%).")
    else:
        ws["A3"] = "Teste de recorrencia: historico insuficiente para dividir em duas metades."
    ws["A3"].font = Font(italic=True, color="555555")

    headers = ["Planeta", "Codinome", "Dinamica", "N1", "N2", "N3", "N4", "N5", "N6",
               "Concurso Alvo", "Data Prevista", "Timestamp"]
    for col_i, h in enumerate(headers, 1):
        c = ws.cell(row=4, column=col_i, value=h)
        c.fill = FILL_HEADER
        c.font = FONT_HEADER
        c.alignment = Alignment(horizontal="center", vertical="center")

    filosofias = {
        1: "Comeca no numero mais quente e desce o gradiente do campo (inercia: quente puxa quente).",
        2: "Comeca no numero mais frio e desce o mesmo gradiente (testa reversao a media via campo).",
        3: "Ruido domina o gradiente (passeio quase browniano): mapeia corredores largos do campo.",
        4: "Enxame de 300 particulas independentes, pontos de partida aleatorios: consenso estatistico.",
        5: "Sobe o gradiente a partir do centro de massa do campo: mapeia as zonas repelentes/perifericas.",
    }

    row = 5
    for planeta_id, nums in planetas:
        ws.cell(row=row, column=1, value=f"PLANETA {planeta_id}")
        ws.cell(row=row, column=2, value=NOME_PLANETA[planeta_id])
        ws.cell(row=row, column=3, value=filosofias[planeta_id])
        for j, n in enumerate(nums, 4):
            c = ws.cell(row=row, column=j, value=n)
            c.alignment = Alignment(horizontal="center", vertical="center")
            c.font = Font(bold=True, size=12)
            c.fill = COR_PLANETA.get(planeta_id, FILL_INFO)
        ws.cell(row=row, column=10, value=proximo)
        ws.cell(row=row, column=11, value=data_str)
        ws.cell(row=row, column=12, value=ts)
        for ci in range(1, 13):
            ws.cell(row=row, column=ci).border = BORDA
            if ci in (1, 2, 3):
                ws.cell(row=row, column=ci).alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        ws.row_dimensions[row].height = 30
        row += 1

    # uniao
    row += 1
    todos = set()
    for _, nums in planetas:
        todos.update(nums)
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=12)
    ws.cell(row=row, column=1, value=f"UNIAO DOS 5 PLANETAS — {len(todos)} numeros distintos").fill = FILL_BLOCO
    ws.cell(row=row, column=1).font = FONT_BLOCO
    ws.cell(row=row, column=1).alignment = Alignment(horizontal="center")
    row += 1
    ws.cell(row=row, column=1, value="Numeros:").font = Font(bold=True)
    ws.cell(row=row, column=2, value=", ".join(f"{n:02d}" for n in sorted(todos)))
    ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=12)
    row += 2

    # grade visual de densidade (mapa de calor textual: valores 0..1 do campo)
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=12)
    ws.cell(row=row, column=1, value="Grade de densidade do campo (0 = frio/repelente, 1 = pico de massa):").fill = FILL_BLOCO
    ws.cell(row=row, column=1).font = FONT_BLOCO
    row += 1
    for r_idx in range(GRID_ROWS):
        for c_idx in range(GRID_COLS):
            n = r_idx * GRID_COLS + c_idx + 1
            val = campo[r_idx, c_idx]
            cell = ws.cell(row=row, column=c_idx + 2, value=f"{n:02d} ({val:.2f})")
            cell.alignment = Alignment(horizontal="center")
            cell.border = BORDA
            # gradiente de cor manual do azul (frio) ao vermelho (quente)
            r_ch = int(255 * val)
            b_ch = int(255 * (1 - val))
            hexcolor = f"{r_ch:02X}88{b_ch:02X}"
            cell.fill = PatternFill(start_color=hexcolor, end_color=hexcolor, fill_type="solid")
            if n in todos:
                cell.font = Font(bold=True)
        row += 1
    row += 1

    # backtest contra ultimo concurso conhecido
    if hist:
        ultimo_c = max(hist.keys())
        real = set(hist[ultimo_c])
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=12)
        ws.cell(row=row, column=1,
                value=f"BACKTEST contra concurso {ultimo_c}: {', '.join(f'{n:02d}' for n in sorted(real))}").fill = FILL_BLOCO
        ws.cell(row=row, column=1).font = FONT_BLOCO
        ws.cell(row=row, column=1).alignment = Alignment(horizontal="center")
        row += 1
        for planeta_id, nums in planetas:
            acertos = len(set(nums) & real)
            ws.cell(row=row, column=1, value=f"PLANETA {planeta_id} ({NOME_PLANETA[planeta_id]}):")
            for j, n in enumerate(nums, 4):
                c = ws.cell(row=row, column=j, value=n)
                c.alignment = Alignment(horizontal="center")
                c.border = BORDA
                if n in real:
                    c.fill = FILL_AMARELO
                    c.font = Font(bold=True)
            ws.cell(row=row, column=10, value=f"{acertos}/6")
            row += 1
        acertos_uniao = len(todos & real)
        ws.cell(row=row, column=1, value="UNIAO:").font = Font(bold=True)
        ws.cell(row=row, column=2, value=f"{acertos_uniao}/6 numeros reais cobertos")
        row += 1

    larguras = {1: 14, 2: 24, 3: 46, 4: 8, 5: 8, 6: 8, 7: 8, 8: 8, 9: 8, 10: 12, 11: 12, 12: 20}
    for ci, w in larguras.items():
        ws.column_dimensions[get_column_letter(ci)].width = w

    ws.freeze_panes = "A5"
    wb.save(CHUTES_XLSX)
    log.info(f"Aba '{ABA}' salva em {CHUTES_XLSX}")

    try:
        import shutil
        shutil.copy2(CHUTES_XLSX, os.path.join(RESULTADO_DIR, "CHUTES_MEGA_SENA.xlsx"))
        log.info(f"Copia atualizada em {os.path.join(RESULTADO_DIR, 'CHUTES_MEGA_SENA.xlsx')}")
    except Exception as e:
        log.warning(f"Falha copiando para Resultado/: {e}")


# ====================================================================== #
#  RELATORIO MARKDOWN
# ====================================================================== #
def gerar_relatorio(planetas: List[Tuple[int, List[int]]], hist: Dict[int, List[int]],
                     proximo: int, data_str: str, teste_rec: Dict):
    md_path = os.path.join(RESULTADO_DIR, "relatorio_quase_planetas.md")
    todos = set()
    for _, nums in planetas:
        todos.update(nums)

    md = []
    md.append("# Relatorio — Quase Planetas (campo de potencial + particulas)")
    md.append("")
    md.append(f"**Gerado:** {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    md.append(f"**Proximo sorteio:** concurso {proximo} ({data_str})")
    md.append(f"**Concursos no historico usados:** {len(hist)}")
    md.append("")
    md.append("## A ideia (revisada)")
    md.append("")
    md.append("A proposta original comparava o sistema ao problema dos tres corpos. Aqui a interpretacao "
               "foi ajustada: nao existe um sistema de equacoes conhecido regendo os sorteios (diferente "
               "do three-body problem, que e determinista), entao nao assumimos um atrator oculto real. "
               "Em vez disso, cada concurso deixa uma pequena marca (campo gaussiano, ponderado por "
               "recencia) sobre uma grade de 60 posicoes, e particulas com dinamicas diferentes (gradiente "
               "+ ruido) percorrem esse campo. A pergunta que este script tenta responder e: essa paisagem "
               "produz regioes recorrentes quando exploradas de formas independentes?")
    md.append("")
    md.append("## Os 5 planetas")
    md.append("")
    for planeta_id, nums in planetas:
        md.append(f"### PLANETA {planeta_id} — {NOME_PLANETA[planeta_id]}")
        md.append(f"**Numeros:** {', '.join(f'{n:02d}' for n in nums)}")
        md.append("")
    md.append("## Uniao dos 5 planetas")
    md.append("")
    md.append(f"**{len(todos)} numeros distintos:** {', '.join(f'{n:02d}' for n in sorted(todos))}")
    md.append("")
    md.append("## Teste de recorrencia (validacao honesta da hipotese original)")
    md.append("")
    if teste_rec.get("valido"):
        md.append(f"Historico dividido em metade antiga ({teste_rec['n_antiga']} concursos) e metade "
                   f"nova ({teste_rec['n_nova']} concursos). Um enxame de particulas independente rodou "
                   f"em cada metade; comparamos o TOP-24 de regioes mais visitadas de cada metade.")
        md.append("")
        md.append(f"- TOP-24 metade antiga: {', '.join(f'{n:02d}' for n in teste_rec['top_a'])}")
        md.append(f"- TOP-24 metade nova: {', '.join(f'{n:02d}' for n in teste_rec['top_b'])}")
        md.append(f"- Intersecao: {', '.join(f'{n:02d}' for n in teste_rec['intersecao'])} "
                   f"({len(teste_rec['intersecao'])} numeros)")
        md.append(f"- **Sobreposicao: {teste_rec['overlap_pct']*100:.1f}%** "
                   f"(indice de Jaccard = {teste_rec['jaccard']:.3f})")
        md.append(f"- Sobreposicao esperada so por acaso (24 de 60 numeros, aleatorio): "
                   f"~{teste_rec['esperado_acaso_pct']*100:.1f}%")
        md.append("")
        if teste_rec['overlap_pct'] > teste_rec['esperado_acaso_pct'] * 1.15:
            md.append("A sobreposicao observada ficou acima do esperado por puro acaso. Isso e "
                       "consistente com a existencia de regioes que o campo favorece de forma "
                       "persistente ao longo do historico -- mas nao prova causalidade nem garante "
                       "poder preditivo; pode refletir vies estrutural dos proprios numeros (ex.: "
                       "numeros baixos aparecem mais em bilhetes de aposta manual) em vez de um "
                       "padrao fisico do sorteio.")
        else:
            md.append("A sobreposicao observada ficou proxima (ou abaixo) do esperado por puro acaso. "
                       "Isso enfraquece a hipotese de que existam corredores/atratores robustos e "
                       "persistentes no campo -- o resultado e mais compativel com um historico que se "
                       "comporta, nessa metrica, como ruido.")
    else:
        md.append("Historico insuficiente para dividir em duas metades com significancia razoavel.")
    md.append("")
    md.append("## Observacao importante")
    md.append("")
    md.append("Este metodo, como os demais desta pasta, e uma ferramenta de exploracao de padroes "
               "espaciais no historico -- nao uma previsao. A Mega-Sena e um sorteio com numeros "
               "equiprovaveis por desenho; qualquer 'regiao atrativa' encontrada aqui e uma propriedade "
               "do HISTORICO OBSERVADO, nao uma garantia sobre o proximo sorteio.")

    if hist:
        ultimo_c = max(hist.keys())
        real = set(hist[ultimo_c])
        md.append("")
        md.append(f"## Backtest contra concurso {ultimo_c}")
        md.append("")
        md.append(f"Sorteio real: {', '.join(f'{n:02d}' for n in sorted(real))}")
        md.append("")
        md.append("| Planeta | Acertos | Numeros |")
        md.append("|---|---|---|")
        for planeta_id, nums in planetas:
            ac = len(set(nums) & real)
            md.append(f"| {planeta_id} {NOME_PLANETA[planeta_id]} | {ac}/6 | {', '.join(f'{n:02d}' for n in nums)} |")
        md.append(f"\n**Uniao:** {len(todos & real)}/6 numeros reais cobertos")

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    log.info(f"Relatorio salvo em {md_path}")


# ====================================================================== #
#  MAIN
# ====================================================================== #
def main() -> int:
    log.info("=" * 64)
    log.info("MEGA FORMULA — ETAPA 5: QUASE PLANETAS (CAMPO + PARTICULAS)")
    log.info("=" * 64)

    hist, df_hist = carregar_historico()
    if not hist:
        log.error(f"Sem historico em {HISTORICO} — abortando")
        return 1

    freq_global = Counter()
    for nums in hist.values():
        freq_global.update(nums)
    concs = sorted(hist.keys(), reverse=True)
    freq_recente = Counter()
    for c in concs[:60]:
        freq_recente.update(hist[c])

    log.info(f"Historico: {len(hist)} concursos")
    campo = construir_campo(hist)
    log.info("Campo de potencial construido (grade 6x10).")

    proximo, data_str = calcular_proximo(hist, df_hist)

    p1, _ = planeta_1_inercia(campo, freq_recente)
    p2, _ = planeta_2_reversao(campo, freq_global, len(hist))
    p3, _ = planeta_3_caos(campo)
    p4, visitas_consenso = planeta_4_consenso(campo)
    p5, _ = planeta_5_periferia(campo, visitas_consenso)

    log.info(f"PLANETA 1 (inercia/hot):        {p1}")
    log.info(f"PLANETA 2 (reversao/cold):      {p2}")
    log.info(f"PLANETA 3 (caos/browniano):     {p3}")
    log.info(f"PLANETA 4 (consenso/enxame):    {p4}")
    log.info(f"PLANETA 5 (periferia):          {p5}")

    planetas = [(1, p1), (2, p2), (3, p3), (4, p4), (5, p5)]
    uniao = set()
    for _, nums in planetas:
        uniao.update(nums)
    log.info(f"UNIAO: {len(uniao)} numeros distintos: {sorted(uniao)}")

    log.info("Rodando teste de recorrencia (metade antiga vs metade nova)...")
    teste_rec = teste_recorrencia(hist)
    if teste_rec.get("valido"):
        log.info(f"Sobreposicao TOP-24: {teste_rec['overlap_pct']*100:.1f}% "
                 f"(acaso esperaria ~{teste_rec['esperado_acaso_pct']*100:.1f}%)")

    gravar_aba(planetas, campo, hist, proximo, data_str, teste_rec)
    gerar_relatorio(planetas, hist, proximo, data_str, teste_rec)

    log.info("=" * 64)
    log.info("QUASE PLANETAS — CONCLUIDO")
    log.info("=" * 64)
    return 0


if __name__ == "__main__":
    sys.exit(main())
