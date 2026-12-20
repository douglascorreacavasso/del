# -*- coding: utf-8 -*-
"""
reestrutura_vetorial_campo_influencia.py
=========================================
ETAPA 11 — RE-ESTRUTURA VETORIAL + CAMPO DE INFLUÊNCIA

Implementa o pipeline proposto por Doug:

    Frequência
       ↓
    Campo Vetorial 1  (Freq × Matriz de Transição)
       ↓
    Momentum
       ↓
    Campo Vetorial 2  (Momentum × Matriz de Transição)
       ↓
    Atraso
       ↓
    Campo Vetorial 3  (Atraso × Matriz de Transição)
       ↓
    Grid (Vizinhança no volante físico)
       ↓
    Campo Vetorial 4  (Grid × Matriz de Transição)
       ↓
    Coocorrência
       ↓
    Campo Vetorial 5  (Cooc × Matriz de Transição)
       ↓
    Soma Vetorial ponderada
       ↓
    CHUTE FINAL

TABELA DE TRANSIÇÕES — aprendida automaticamente (walk-forward):
  Para cada sorteio i, conta quantas vezes o número d do sorteio (i-1)
  "levou" ao número d' no sorteio i, usando APENAS o histórico anterior.
  Peso = Prob(d' aparecer | d apareceu no sorteio anterior).
  Zero viés de look-ahead.

CAMPO DE INFLUÊNCIA VETORIAL:
  Não gera números diretamente.
  Recebe todas as 11 estratégias, cada uma elege seu Top-10.
  Conta quantos "vetores" chegaram em cada dezena e produz um mapa visual.

SAÍDA:
  Resultado/CHUTES_MEGA_SENA.xlsx  →  abas  11_ReEstruturaVetorial
                                              CampoInfluenciaVetorial
  (também copia para pre_processados/dados_brutos/CHUTES_MEGA_SENA.xlsx)

USO:
  cd "...\\Machine_Learning_2"
  python src\\reestrutura_vetorial_campo_influencia.py

  ou de dentro de src/:
  python reestrutura_vetorial_campo_influencia.py
"""

from __future__ import annotations
import os
import sys
import shutil
from collections import defaultdict
from datetime import datetime

import numpy as np
import pandas as pd

# ── openpyxl (formatação Excel) ────────────────────────────────────────────
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

# ════════════════════════════════════════════════════════════════════════════
# CAMINHOS (igual ao padrão do projeto: sobe de src/ para a raiz)
# ════════════════════════════════════════════════════════════════════════════
BASE_DIR      = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS_BRUTOS  = os.path.join(BASE_DIR, "pre_processados", "dados_brutos")
RESULTADO_DIR = os.path.join(BASE_DIR, "Resultado")
HISTORICO     = os.path.join(DADOS_BRUTOS,  "historico_mega_sena.xlsx")
CHUTES_BRUTOS = os.path.join(DADOS_BRUTOS,  "CHUTES_MEGA_SENA.xlsx")
CHUTES_RESULT = os.path.join(RESULTADO_DIR, "CHUTES_MEGA_SENA.xlsx")

ABAS_SAIDA = ["11_ReEstruturaVetorial", "CampoInfluenciaVetorial"]

os.makedirs(RESULTADO_DIR, exist_ok=True)

# ════════════════════════════════════════════════════════════════════════════
# CORES / ESTILO
# ════════════════════════════════════════════════════════════════════════════
C_DARK   = "0D1B2A"
C_MID    = "1B3A5C"
C_LIGHT  = "D4E6F1"
C_WHITE  = "FFFFFF"
C_GOLD   = "FFD700"
C_GREEN  = "E8F8E8"

# gradiente de cores para as camadas do pipeline
LAYER_COLORS = [
    "D4F1F4", "C9E8F0", "BDE0EC", "B2D8E8", "A6D0E4",
    "F4E9D4", "EDE0C4", "E6D7B4", "DFD0A8", "D8C89C", "D1C190",
]

# calor para o mapa de influência (mais vetores = mais laranja)
HEAT = {
    11: "FF4500", 10: "FF6B35", 9: "FF8C42", 8: "FFA552",
    7:  "FFB86C", 6:  "FFC999", 5: "D5E8D4", 4: "E8F5E9",
    3:  "F1F8E9", 2:  "F9FBE7", 1: "FAFAFA", 0: "FFFFFF",
}

# ════════════════════════════════════════════════════════════════════════════
# HELPERS DE CÉLULA
# ════════════════════════════════════════════════════════════════════════════

def _thin():
    s = Side(style="thin", color="CCCCCC")
    return Border(left=s, right=s, top=s, bottom=s)


def hdr(cell, txt, bg=C_DARK, fg=C_WHITE, bold=True, sz=11, wrap=False, align="center"):
    cell.value = txt
    cell.font  = Font(bold=bold, color=fg, size=sz, name="Arial")
    cell.fill  = PatternFill("solid", fgColor=bg)
    cell.alignment = Alignment(horizontal=align, vertical="center", wrap_text=wrap)


def dat(cell, val, bg=None, fg="000000", bold=False, sz=10, align="center"):
    cell.value = val
    cell.font  = Font(bold=bold, color=fg, size=sz, name="Arial")
    if bg:
        cell.fill = PatternFill("solid", fgColor=bg)
    cell.alignment = Alignment(horizontal=align, vertical="center")
    cell.border = _thin()


# ════════════════════════════════════════════════════════════════════════════
# 1. CARREGAR HISTÓRICO
# ════════════════════════════════════════════════════════════════════════════

def carregar_historico() -> pd.DataFrame:
    print(f"  [1/6] Carregando histórico: {HISTORICO}")
    if not os.path.exists(HISTORICO):
        sys.exit(f"ERRO: arquivo não encontrado → {HISTORICO}")
    df = pd.read_excel(HISTORICO)
    df = df.sort_values("Concurso").reset_index(drop=True)

    def parse(s):
        try:
            return [int(x.strip()) for x in str(s).split(",")]
        except Exception:
            return []

    df["nums"] = df["Números Sorteados"].apply(parse)
    ok = df["nums"].apply(len) == 6
    df = df[ok].reset_index(drop=True)
    print(f"     → {len(df)} concursos carregados (último: {int(df.iloc[-1]['Concurso'])})")
    return df


# ════════════════════════════════════════════════════════════════════════════
# 2. MATRIZ DE TRANSIÇÃO WALK-FORWARD
# ════════════════════════════════════════════════════════════════════════════

def calcular_matriz_transicao(df: pd.DataFrame):
    """
    Para cada sorteio i (i >= 1):
      Para cada número 'orig' do sorteio i-1:
        Para cada número 'dest' do sorteio i:
          trans_count[orig][dest] += 1
        trans_opp[orig] += 1          ← total de vezes que orig foi base
    Peso = trans_count[orig][dest] / trans_opp[orig]
    Walk-forward puro: usa apenas histórico anterior a cada sorteio.
    """
    print("  [2/6] Calculando matriz de transição walk-forward...")
    N = 60
    trans_count = defaultdict(lambda: defaultdict(int))
    trans_opp   = defaultdict(int)

    for i in range(1, len(df)):
        prev = set(df.loc[i - 1, "nums"])
        curr = set(df.loc[i,     "nums"])
        for p in prev:
            trans_opp[p] += 1
            for c in curr:
                trans_count[p][c] += 1

    matrix = np.zeros((N, N))
    for orig in range(1, N + 1):
        opp = trans_opp[orig]
        if opp == 0:
            continue
        for dest in range(1, N + 1):
            matrix[orig - 1][dest - 1] = trans_count[orig].get(dest, 0) / opp

    # Top-50 pares para exibição
    rows = []
    for orig in range(1, N + 1):
        for dest in range(1, N + 1):
            if orig != dest:
                w = matrix[orig - 1][dest - 1]
                if w > 0:
                    rows.append({
                        "Origem": orig,
                        "Destino": dest,
                        "Peso": round(w, 4),
                        "Contagem": trans_count[orig].get(dest, 0),
                        "Oportunidades": trans_opp[orig],
                    })
    trans_df = (pd.DataFrame(rows)
                .sort_values("Peso", ascending=False)
                .head(50)
                .reset_index(drop=True))

    print(f"     → Matriz 60×60 calculada. Top par: "
          f"{int(trans_df.iloc[0]['Origem'])}→{int(trans_df.iloc[0]['Destino'])} "
          f"(peso={trans_df.iloc[0]['Peso']})")
    return matrix, trans_df, trans_count, trans_opp


# ════════════════════════════════════════════════════════════════════════════
# 3. PIPELINE VETORIAL
# ════════════════════════════════════════════════════════════════════════════

def _norm(v: np.ndarray) -> np.ndarray:
    s = v.sum()
    return v / s if s > 0 else v


def _campo_vetorial(base_vec: np.ndarray, matrix: np.ndarray) -> np.ndarray:
    """Propaga base_vec pela matriz de transição → novo vetor de influência."""
    N = len(base_vec)
    cv = np.zeros(N)
    for i in range(N):
        cv += base_vec[i] * matrix[i]
    return _norm(cv)


def calcular_pipeline(df: pd.DataFrame, matrix: np.ndarray):
    print("  [3/6] Calculando pipeline vetorial...")
    N = 60
    last_nums = set(df.iloc[-1]["nums"])

    # ── Frequência (últimos 100 sorteios) ──────────────────────────────────
    freq_c = defaultdict(int)
    for nums in df.tail(100)["nums"]:
        for n in nums:
            freq_c[n] += 1
    freq_vec = _norm(np.array([freq_c.get(n, 0) for n in range(1, N + 1)], float))

    # ── Campo Vetorial 1 ───────────────────────────────────────────────────
    cv1 = _campo_vetorial(freq_vec, matrix)

    # ── Momentum (crescimento últimos 20 vs 100) ───────────────────────────
    freq20 = defaultdict(int)
    for nums in df.tail(20)["nums"]:
        for n in nums:
            freq20[n] += 1
    freq20_vec = _norm(np.array([freq20.get(n, 0) for n in range(1, N + 1)], float))
    mom_vec = _norm(np.clip(freq20_vec - freq_vec + 1 / N, 0, None))

    # ── Campo Vetorial 2 ───────────────────────────────────────────────────
    cv2 = _campo_vetorial(_norm(cv1 + mom_vec), matrix)

    # ── Atraso ────────────────────────────────────────────────────────────
    atraso = np.zeros(N)
    total = len(df)
    for i, n in enumerate(range(1, N + 1)):
        for j in range(total - 1, -1, -1):
            if n in df.iloc[j]["nums"]:
                atraso[i] = total - 1 - j
                break
        else:
            atraso[i] = total
    atraso_vec = _norm(atraso)

    # ── Campo Vetorial 3 ───────────────────────────────────────────────────
    cv3 = _campo_vetorial(_norm(cv2 + atraso_vec * 0.3), matrix)

    # ── Grid (vizinhança no volante físico 6×10) ───────────────────────────
    def grid_nbrs(n):
        row, col = (n - 1) // 10, (n - 1) % 10
        nbrs = []
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue
                r2, c2 = row + dr, col + dc
                if 0 <= r2 < 6 and 0 <= c2 < 10:
                    nbrs.append(r2 * 10 + c2 + 1)
        return nbrs

    grid_vec = np.zeros(N)
    for n in last_nums:
        for nbr in grid_nbrs(n):
            grid_vec[nbr - 1] += 1
    grid_vec = _norm(grid_vec)

    # ── Campo Vetorial 4 ───────────────────────────────────────────────────
    cv4 = _campo_vetorial(_norm(cv3 + grid_vec * 0.5), matrix)

    # ── Coocorrência ──────────────────────────────────────────────────────
    cooc = np.zeros((N, N))
    for nums in df["nums"]:
        for a in range(len(nums)):
            for b in range(a + 1, len(nums)):
                ia, ib = nums[a] - 1, nums[b] - 1
                cooc[ia][ib] += 1
                cooc[ib][ia] += 1
    cooc_norm = cooc / (cooc.sum(axis=1, keepdims=True) + 1e-9)
    cooc_vec = np.zeros(N)
    for n in last_nums:
        cooc_vec += cooc_norm[n - 1]
    cooc_vec = _norm(cooc_vec)

    # ── Campo Vetorial 5 ───────────────────────────────────────────────────
    cv5 = _campo_vetorial(_norm(cv4 + cooc_vec * 0.4), matrix)

    # ── Soma Vetorial Final ────────────────────────────────────────────────
    soma = _norm(
        cv5       * 0.35 +
        cv4       * 0.20 +
        cv3       * 0.15 +
        cv2       * 0.15 +
        cv1       * 0.10 +
        freq_vec  * 0.05
    )

    camadas = {
        "freq_vec":  freq_vec,
        "cv1":       cv1,
        "mom_vec":   mom_vec,
        "cv2":       cv2,
        "atraso_vec": atraso_vec,
        "cv3":       cv3,
        "grid_vec":  grid_vec,
        "cv4":       cv4,
        "cooc_vec":  cooc_vec,
        "cv5":       cv5,
        "soma":      soma,
    }

    top6 = sorted([int(i + 1) for i in np.argsort(soma)[::-1][:6]])
    print(f"     → Chute ReEstruturaVetorial: {top6}")
    return camadas, top6


# ════════════════════════════════════════════════════════════════════════════
# 4. CAMPO DE INFLUÊNCIA
# ════════════════════════════════════════════════════════════════════════════

def calcular_influencia(camadas: dict):
    print("  [4/6] Calculando campo de influência vetorial...")
    N = 60
    strats = [
        ("Frequencia",      camadas["freq_vec"]),
        ("CV1_Freq_Trans",  camadas["cv1"]),
        ("Momentum",        camadas["mom_vec"]),
        ("CV2_Mom_Trans",   camadas["cv2"]),
        ("Atraso",          camadas["atraso_vec"]),
        ("CV3_Atraso_Trans",camadas["cv3"]),
        ("Grid",            camadas["grid_vec"]),
        ("CV4_Grid_Trans",  camadas["cv4"]),
        ("Coocorrencia",    camadas["cooc_vec"]),
        ("CV5_Cooc_Trans",  camadas["cv5"]),
        ("SomaVetorial",    camadas["soma"]),
    ]

    inf_count   = defaultdict(int)
    inf_strats  = defaultdict(list)

    for nome, vec in strats:
        norm = _norm(vec)
        top10 = np.argsort(norm)[::-1][:10]
        for idx in top10:
            dez = int(idx) + 1
            inf_count[dez]  += 1
            inf_strats[dez].append(nome)

    inf_df = pd.DataFrame([
        {
            "Dezena":           d,
            "Vetores_Chegando": inf_count[d],
            "Estrategias":      ", ".join(inf_strats[d]),
        }
        for d in range(1, N + 1)
    ]).sort_values("Vetores_Chegando", ascending=False).reset_index(drop=True)

    top6_inf = sorted(inf_df.head(6)["Dezena"].tolist())
    print(f"     → Chute CampoInfluencia:     {top6_inf}")
    return inf_df, top6_inf, strats


# ════════════════════════════════════════════════════════════════════════════
# 5. GRAVAR ABA  11_ReEstruturaVetorial
# ════════════════════════════════════════════════════════════════════════════

def gravar_aba_11(wb, camadas: dict, top6: list,
                  trans_df: pd.DataFrame, concurso_alvo: int):
    print("  [5/6] Gravando aba 11_ReEstruturaVetorial...")

    if "11_ReEstruturaVetorial" in wb.sheetnames:
        del wb["11_ReEstruturaVetorial"]

    ws = wb.create_sheet("11_ReEstruturaVetorial")
    ws.sheet_view.showGridLines = False

    # larguras
    ws.column_dimensions["A"].width = 4
    ws.column_dimensions["B"].width = 6
    ws.column_dimensions["C"].width = 24
    ws.column_dimensions["D"].width = 22
    for col in "EFGHIJKLMNO":
        ws.column_dimensions[col].width = 8

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # ── TÍTULO ─────────────────────────────────────────────────────────────
    ws.merge_cells("A1:O1")
    hdr(ws["A1"],
        f"11 — RE-ESTRUTURA VETORIAL  |  Concurso Alvo: {concurso_alvo}  |  Gerado: {now_str}",
        sz=13)
    ws.row_dimensions[1].height = 32

    ws.merge_cells("A2:O2")
    hdr(ws["A2"],
        "Pipeline: Frequência → CV1 → Momentum → CV2 → Atraso → CV3 → "
        "Grid → CV4 → Coocorrência → CV5 → Soma Vetorial → Chute",
        bg=C_MID, sz=9)
    ws.row_dimensions[2].height = 20

    # ── SEÇÃO A: pipeline ──────────────────────────────────────────────────
    row = 4
    ws.merge_cells(f"B{row}:O{row}")
    hdr(ws[f"B{row}"],
        "SEÇÃO A — Camadas do Pipeline (Top 10 dezenas por camada)",
        bg=C_LIGHT, fg=C_DARK, sz=11, align="left")
    ws.row_dimensions[row].height = 22
    row += 1

    # cabeçalho sub
    cabecalhos = ["#", "Camada", "Descrição"] + [f"D{i}" for i in range(1, 11)]
    for ci, txt in enumerate(cabecalhos, start=2):
        hdr(ws.cell(row, ci), txt, sz=10)
    ws.row_dimensions[row].height = 20
    row += 1

    layer_info = [
        ("1",  "Frequência",        "Freq últimos 100",        camadas["freq_vec"]),
        ("2",  "Campo Vetorial 1",  "Freq × Transição",        camadas["cv1"]),
        ("3",  "Momentum",          "Δ freq (20 vs 100)",       camadas["mom_vec"]),
        ("4",  "Campo Vetorial 2",  "Momentum × Transição",    camadas["cv2"]),
        ("5",  "Atraso",            "Dezenas paradas",          camadas["atraso_vec"]),
        ("6",  "Campo Vetorial 3",  "Atraso × Transição",      camadas["cv3"]),
        ("7",  "Grid",              "Vizinhança volante",       camadas["grid_vec"]),
        ("8",  "Campo Vetorial 4",  "Grid × Transição",        camadas["cv4"]),
        ("9",  "Coocorrência",      "Pares frequentes",        camadas["cooc_vec"]),
        ("10", "Campo Vetorial 5",  "Cooc × Transição",        camadas["cv5"]),
        ("11", "Soma Vetorial",     "Score final ponderado",   camadas["soma"]),
    ]

    for idx_l, (num, nome, desc, vec) in enumerate(layer_info):
        norm = _norm(vec)
        top10 = [int(i) + 1 for i in np.argsort(norm)[::-1][:10]]
        is_final = num == "11"
        bg = C_GOLD if is_final else LAYER_COLORS[idx_l]

        for ci, val in enumerate([num, nome, desc] + top10, start=2):
            c = ws.cell(row, ci)
            dat(c, val, bg=bg, bold=is_final)
        ws.row_dimensions[row].height = 19
        row += 1

    row += 1

    # ── SEÇÃO B: chute final ───────────────────────────────────────────────
    ws.merge_cells(f"B{row}:O{row}")
    hdr(ws[f"B{row}"], "SEÇÃO B — Chute Final (Top 6 da Soma Vetorial)",
        bg="1A5276", sz=11, align="left")
    ws.row_dimensions[row].height = 22
    row += 1

    soma = camadas["soma"]
    for i, dez in enumerate(top6):
        score = round(float(soma[dez - 1]), 4)
        c = ws.cell(row, 2 + i)
        dat(c, dez, bg=C_GOLD, bold=True, sz=14)
        c2 = ws.cell(row + 1, 2 + i)
        dat(c2, score, bg="FFF9C4", sz=9)
    ws.row_dimensions[row].height = 28
    ws.row_dimensions[row + 1].height = 16
    row += 3

    # ── Score top-20 ───────────────────────────────────────────────────────
    ws.merge_cells(f"B{row}:O{row}")
    hdr(ws[f"B{row}"], "Score completo — Top 20 dezenas", bg=C_MID, sz=11, align="left")
    ws.row_dimensions[row].height = 22
    row += 1

    for ci, txt in enumerate(["Rank", "Dezena", "Score", "Barra"], start=2):
        hdr(ws.cell(row, ci), txt, sz=10)
    ws.row_dimensions[row].height = 20
    row += 1

    max_sc = float(soma.max())
    for rank, idx in enumerate(np.argsort(soma)[::-1][:20], start=1):
        dez = int(idx) + 1
        sc  = float(soma[idx])
        bar = "█" * int(sc / max_sc * 28)
        bg  = C_GOLD if rank <= 6 else (C_GREEN if rank <= 12 else None)
        for ci, val in enumerate([rank, dez, round(sc, 4), bar], start=2):
            dat(ws.cell(row, ci), val, bg=bg, bold=(rank <= 6),
                align="left" if ci == 5 else "center")
        ws.row_dimensions[row].height = 17
        row += 1

    row += 1

    # ── SEÇÃO C: tabela de transições ─────────────────────────────────────
    ws.merge_cells(f"B{row}:O{row}")
    hdr(ws[f"B{row}"],
        "SEÇÃO C — Tabela de Transições Walk-Forward (Top 50 pares — calculada automaticamente)",
        bg="1A5276", sz=11, align="left")
    ws.row_dimensions[row].height = 22
    row += 1

    ws.merge_cells(f"B{row}:O{row}")
    hdr(ws[f"B{row}"],
        "Peso = P(Destino | Origem apareceu no sorteio anterior). "
        "Apenas histórico anterior a cada sorteio (zero look-ahead).",
        bg="F2F3F4", fg="444444", bold=False, sz=9, wrap=True, align="left")
    ws.row_dimensions[row].height = 28
    row += 1

    for ci, txt in enumerate(["Origem", "Destino", "Peso", "Contagem", "Oportunidades"], start=2):
        hdr(ws.cell(row, ci), txt, sz=10)
    ws.row_dimensions[row].height = 20
    row += 1

    for i, r in trans_df.iterrows():
        alt = "F2F3F4" if row % 2 == 0 else None
        for ci, val in enumerate([
            int(r["Origem"]), int(r["Destino"]),
            round(r["Peso"], 4), int(r["Contagem"]), int(r["Oportunidades"])
        ], start=2):
            dat(ws.cell(row, ci), val, bg=alt)
        ws.row_dimensions[row].height = 16
        row += 1


# ════════════════════════════════════════════════════════════════════════════
# 6. GRAVAR ABA  CampoInfluenciaVetorial
# ════════════════════════════════════════════════════════════════════════════

def gravar_aba_influencia(wb, inf_df: pd.DataFrame, top6_inf: list,
                          strats: list, concurso_alvo: int):
    print("  [6/6] Gravando aba CampoInfluenciaVetorial...")

    if "CampoInfluenciaVetorial" in wb.sheetnames:
        del wb["CampoInfluenciaVetorial"]

    ws = wb.create_sheet("CampoInfluenciaVetorial")
    ws.sheet_view.showGridLines = False

    ws.column_dimensions["A"].width = 4
    ws.column_dimensions["B"].width = 8
    ws.column_dimensions["C"].width = 16
    ws.column_dimensions["D"].width = 40
    ws.column_dimensions["E"].width = 60

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # TÍTULO
    ws.merge_cells("A1:E1")
    hdr(ws["A1"],
        f"CAMPO DE INFLUÊNCIA VETORIAL  |  Concurso Alvo: {concurso_alvo}  |  {now_str}",
        sz=13)
    ws.row_dimensions[1].height = 32

    ws.merge_cells("A2:E2")
    hdr(ws["A2"],
        "11 estratégias votam em seu Top-10. "
        "O mapa conta quantos vetores chegaram em cada dezena.",
        bg=C_MID, sz=9, wrap=True)
    ws.row_dimensions[2].height = 22

    # MAPA
    row = 4
    ws.merge_cells(f"B{row}:E{row}")
    hdr(ws[f"B{row}"],
        "MAPA DE INFLUÊNCIA — Dezenas ordenadas por vetores recebidos",
        bg="1A5276", sz=11, align="left")
    ws.row_dimensions[row].height = 22
    row += 1

    for ci, txt in enumerate(["Rank", "Dezena", "Vetores", "Barra de Influência", "Estratégias"], start=2):
        hdr(ws.cell(row, ci), txt, sz=10)
    ws.row_dimensions[row].height = 20
    row += 1

    max_inf = int(inf_df.iloc[0]["Vetores_Chegando"])
    for rank, r in inf_df.iterrows():
        dez  = int(r["Dezena"])
        vets = int(r["Vetores_Chegando"])
        bar  = "█" * vets + "░" * (11 - vets)
        bg   = HEAT.get(vets, "FFFFFF") if vets > 0 else None
        is6  = rank < 6
        for ci, val in enumerate([rank + 1, dez, vets, bar, r["Estrategias"]], start=2):
            dat(ws.cell(row, ci), val, bg=bg, bold=is6,
                align="left" if ci >= 5 else "center")
        ws.row_dimensions[row].height = 17
        row += 1

    row += 1

    # CHUTE FINAL
    ws.merge_cells(f"B{row}:E{row}")
    hdr(ws[f"B{row}"],
        "CHUTE FINAL — Top 6 do Campo de Influência Vetorial",
        bg="1A5276", sz=11, align="left")
    ws.row_dimensions[row].height = 22
    row += 1

    for i, dez in enumerate(sorted(top6_inf)):
        c = ws.cell(row, 2 + i)
        dat(c, dez, bg=C_GOLD, bold=True, sz=16)
    ws.row_dimensions[row].height = 34
    row += 2

    # LEGENDA ESTRATÉGIAS
    ws.merge_cells(f"B{row}:E{row}")
    hdr(ws[f"B{row}"], "LEGENDA — 11 estratégias incluídas", bg=C_MID, sz=11, align="left")
    ws.row_dimensions[row].height = 22
    row += 1

    descs = {
        "Frequencia":       "Dezenas mais frequentes nos últimos 100 sorteios",
        "CV1_Freq_Trans":   "Campo Vetorial 1: Frequência propagada pela Matriz de Transição",
        "Momentum":         "Dezenas ganhando frequência (últimos 20 vs 100 sorteios)",
        "CV2_Mom_Trans":    "Campo Vetorial 2: Momentum propagado pela Matriz de Transição",
        "Atraso":           "Dezenas há mais sorteios consecutivos sem aparecer",
        "CV3_Atraso_Trans": "Campo Vetorial 3: Atraso propagado pela Matriz de Transição",
        "Grid":             "Vizinhança no volante físico ±1 linha/coluna do último sorteio",
        "CV4_Grid_Trans":   "Campo Vetorial 4: Grid propagado pela Matriz de Transição",
        "Coocorrencia":     "Pares de dezenas que mais saem juntos no histórico",
        "CV5_Cooc_Trans":   "Campo Vetorial 5: Coocorrência propagada pela Matriz de Transição",
        "SomaVetorial":     "Combinação ponderada de todos os Campos Vetoriais",
    }

    for i, (nome, _) in enumerate(strats):
        alt = "F2F3F4" if i % 2 == 0 else None
        dat(ws.cell(row, 2), nome, bg=alt, bold=True)
        ws.merge_cells(f"C{row}:E{row}")
        dat(ws.cell(row, 3), descs.get(nome, ""), bg=alt, align="left")
        ws.row_dimensions[row].height = 17
        row += 1


# ════════════════════════════════════════════════════════════════════════════
# MAIN
# ════════════════════════════════════════════════════════════════════════════

def main():
    print()
    print("═" * 66)
    print("  ETAPA 11 — RE-ESTRUTURA VETORIAL + CAMPO DE INFLUÊNCIA")
    print("═" * 66)

    # 1. histórico
    df = carregar_historico()
    concurso_base  = int(df.iloc[-1]["Concurso"])
    concurso_alvo  = concurso_base + 1

    # 2. matriz de transição
    matrix, trans_df, trans_count, trans_opp = calcular_matriz_transicao(df)

    # 3. pipeline vetorial
    camadas, top6 = calcular_pipeline(df, matrix)

    # 4. campo de influência
    inf_df, top6_inf, strats = calcular_influencia(camadas)

    # 5. abrir workbook destino
    xlsx_alvo = CHUTES_RESULT if os.path.exists(CHUTES_RESULT) else CHUTES_BRUTOS
    if not os.path.exists(xlsx_alvo):
        sys.exit(f"ERRO: CHUTES_MEGA_SENA.xlsx não encontrado em:\n"
                 f"  {CHUTES_RESULT}\n  {CHUTES_BRUTOS}")

    print(f"  Abrindo: {xlsx_alvo}")
    wb = load_workbook(xlsx_alvo)

    # 6. gravar as duas abas
    gravar_aba_11(wb, camadas, top6, trans_df, concurso_alvo)
    gravar_aba_influencia(wb, inf_df, top6_inf, strats, concurso_alvo)

    # salvar nos dois locais (igual padrão do projeto)
    wb.save(CHUTES_RESULT)
    shutil.copy2(CHUTES_RESULT, CHUTES_BRUTOS)

    print()
    print("═" * 66)
    print(f"  CONCLUÍDO — Concurso alvo: {concurso_alvo}")
    print(f"  Chute ReEstruturaVetorial  → {top6}")
    print(f"  Chute CampoInfluencia      → {sorted(top6_inf)}")
    print(f"  Abas salvas em: {CHUTES_RESULT}")
    print("═" * 66)
    print()


if __name__ == "__main__":
    main()
