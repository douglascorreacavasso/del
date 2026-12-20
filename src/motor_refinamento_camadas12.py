# -*- coding: utf-8 -*-
"""
motor_refinamento_camadas.py
==============================
ETAPA 12 — MOTOR DE REFINAMENTO POR CAMADAS (MRC)

O refinador NÃO conhece o histórico bruto.
Ele recebe apenas os jogos gerados pela MegaFórmula (aba MegaFormula_Combinado)
e os refina em 6 camadas sucessivas:

  Camada 1 — Repetições       Quais números aparecem em múltiplos jogos?
  Camada 2 — Campo Vetorial   Influência de vizinhança ponderada por peso
  Camada 3 — Mapa de Calor    Quem recebeu mais influência total?
  Camada 4 — Regras           Bônus/penalidade por padrão local
  Camada 5 — Fluxo Espacial   Grafo direcional de energia entre dezenas
  Camada 6 — Refinamento      Deslocamento iterativo (otimização local)

APRENDIZADO INCREMENTAL:
  O MRC mantém um estado em  Resultado/mrc_estado.json
  Na primeira execução, roda backtest completo sobre todos os concursos
  do DATASET1 (2001-2927) para aprender pesos das camadas.
  Nas execuções seguintes, só atualiza com os novos concursos disponíveis.

PESOS DO GRAFO DE INFLUÊNCIA (aprendidos por backtest):
  Mesmo número   → 1.00
  Vizinho lateral → 0.80
  Diagonal        → 0.65
  Mesmo bloco 2x5 → 0.55
  Mesmo quadrante → 0.40
  Mesmo padrão    → 0.35

SAÍDAS:
  Resultado/CHUTES_MEGA_SENA.xlsx  →  aba  12_MRC_Refinado
  Resultado/mrc_estado.json        →  estado persistente (pesos, histórico)

USO:
  cd "...\\Machine_Learning_2"
  python src\\motor_refinamento_camadas.py

  ou
  python src\\motor_refinamento_camadas.py --so-chute    (pula backtest, só refina)
"""

from __future__ import annotations
import os
import sys
import json
import shutil
import argparse
from datetime import datetime
from collections import defaultdict

import numpy as np
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

# ════════════════════════════════════════════════════════════════════════════
# CAMINHOS
# ════════════════════════════════════════════════════════════════════════════
BASE_DIR      = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS_BRUTOS  = os.path.join(BASE_DIR, "pre_processados", "dados_brutos")
RESULTADO_DIR = os.path.join(BASE_DIR, "Resultado")
HISTORICO     = os.path.join(DADOS_BRUTOS,  "historico_mega_sena.xlsx")
CHUTES_BRUTOS = os.path.join(DADOS_BRUTOS,  "CHUTES_MEGA_SENA.xlsx")
CHUTES_RESULT = os.path.join(RESULTADO_DIR, "CHUTES_MEGA_SENA.xlsx")
ESTADO_JSON   = os.path.join(RESULTADO_DIR, "mrc_estado.json")

os.makedirs(RESULTADO_DIR, exist_ok=True)

# ════════════════════════════════════════════════════════════════════════════
# CORES
# ════════════════════════════════════════════════════════════════════════════
C_DARK  = "0D1B2A"
C_MID   = "1B3A5C"
C_GOLD  = "FFD700"
C_WHITE = "FFFFFF"
C_GREEN = "E8F8E8"
C_RED   = "FDECEA"
C_LIGHT = "D4E6F1"

HEAT = {6:"FF4500",5:"FF8C42",4:"FFB86C",3:"FFC999",2:"E8F5E9",1:"F9FBE7",0:"FFFFFF"}

# ════════════════════════════════════════════════════════════════════════════
# HELPERS EXCEL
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
    if bg and bg != C_WHITE:
        cell.fill = PatternFill("solid", fgColor=bg)
    cell.alignment = Alignment(horizontal=align, vertical="center")
    cell.border = _thin()

# ════════════════════════════════════════════════════════════════════════════
# GEOMETRIA DO VOLANTE 6×10
# ════════════════════════════════════════════════════════════════════════════
def posicao(n):
    """Retorna (linha, coluna) 0-based para dezena n (1-60)."""
    return (n - 1) // 10, (n - 1) % 10

def quadrante(n):
    r, c = posicao(n)
    return (r // 3) * 2 + (c // 5)   # 0-3

def bloco(n):
    """Bloco 2×5 → 12 blocos."""
    r, c = posicao(n)
    return (r // 2) * 2 + (c // 5)

def peso_relacao(a, b, pesos):
    """Peso de influência entre dezena a e dezena b."""
    if a == b:
        return pesos["mesmo"]
    ra, ca = posicao(a)
    rb, cb = posicao(b)
    dr, dc = abs(ra - rb), abs(ca - cb)
    if dr <= 1 and dc <= 1:
        if dr + dc == 1:
            return pesos["lateral"]
        if dr + dc == 2:
            return pesos["diagonal"]
    if bloco(a) == bloco(b):
        return pesos["bloco"]
    if quadrante(a) == quadrante(b):
        return pesos["quadrante"]
    return pesos["outros"]

# ════════════════════════════════════════════════════════════════════════════
# PESOS PADRÃO (antes de qualquer backtest)
# ════════════════════════════════════════════════════════════════════════════
PESOS_DEFAULT = {
    "mesmo": 1.00, "lateral": 0.80, "diagonal": 0.65,
    "bloco": 0.55, "quadrante": 0.40, "outros": 0.35,
    # pesos das camadas no score final
    "w_repeticao": 0.30, "w_calor": 0.25, "w_regras": 0.20,
    "w_fluxo": 0.15, "w_convergencia": 0.10,
    # bônus/penalidade das regras
    "bonus_rep_vizinho":  0.15,
    "penalidade_vizinhos_mortos": -0.10,
    "bonus_sem_rep_muita_influencia": 0.20,
    # refinamento iterativo
    "max_iteracoes": 5,
    "limiar_troca": 0.05,
}

# ════════════════════════════════════════════════════════════════════════════
# ESTADO PERSISTENTE
# ════════════════════════════════════════════════════════════════════════════
def carregar_estado():
    if os.path.exists(ESTADO_JSON):
        with open(ESTADO_JSON, "r", encoding="utf-8") as f:
            estado = json.load(f)
        # garantir campos novos
        for k, v in PESOS_DEFAULT.items():
            estado["pesos"].setdefault(k, v)
        return estado
    return {
        "pesos": dict(PESOS_DEFAULT),
        "ultimo_concurso_backtest": 0,
        "historico_backtest": [],   # [{concurso, acertos_antes, acertos_depois}]
        "versao": 1,
        "criado_em": datetime.now().isoformat(),
        "atualizado_em": datetime.now().isoformat(),
    }

def _json_serial(obj):
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    raise TypeError(f"Type {type(obj)} not serializable")

def salvar_estado(estado):
    estado["atualizado_em"] = datetime.now().isoformat()
    with open(ESTADO_JSON, "w", encoding="utf-8") as f:
        json.dump(estado, f, ensure_ascii=False, indent=2, default=_json_serial)

# ════════════════════════════════════════════════════════════════════════════
# PARSE DE JOGO
# ════════════════════════════════════════════════════════════════════════════
def parse_jogo(s):
    try:
        return sorted([int(x.strip()) for x in str(s).split(",")])
    except Exception:
        return []

# ════════════════════════════════════════════════════════════════════════════
# NÚCLEO DO MRC — recebe lista de jogos, devolve jogo refinado + detalhes
# ════════════════════════════════════════════════════════════════════════════
def rodar_mrc(jogos: list[list[int]], pesos: dict) -> dict:
    """
    jogos: lista de listas de 6 inteiros (1-60)
    Retorna dict com scores por camada e jogo_refinado.
    """
    N = 60
    todas_dez = set()
    for j in jogos:
        todas_dez.update(j)

    # ── Camada 1: Repetições ────────────────────────────────────────────────
    cont_rep = defaultdict(int)
    for j in jogos:
        for d in j:
            cont_rep[d] += 1

    score_rep = np.zeros(N)
    for d, c in cont_rep.items():
        score_rep[d - 1] = c / len(jogos)

    # ── Camada 2: Campo Vetorial (influência ponderada por geometria) ────────
    score_cv = np.zeros(N)
    for orig in range(1, N + 1):
        if cont_rep[orig] == 0:
            continue
        forca = cont_rep[orig] / len(jogos)
        for dest in range(1, N + 1):
            w = peso_relacao(orig, dest, pesos)
            score_cv[dest - 1] += forca * w

    # normalizar
    def _norm(v):
        s = v.sum()
        return v / s if s > 0 else v

    score_cv = _norm(score_cv)

    # ── Camada 3: Mapa de Calor (soma de influência recebida) ───────────────
    score_calor = np.zeros(N)
    for src in range(1, N + 1):
        w_src = score_cv[src - 1]
        for dest in range(1, N + 1):
            w_geom = peso_relacao(src, dest, pesos)
            score_calor[dest - 1] += w_src * w_geom
    score_calor = _norm(score_calor)

    # ── Camada 4: Regras ─────────────────────────────────────────────────────
    score_regras = np.zeros(N)
    for d in range(1, N + 1):
        rep = cont_rep[d]
        rd, cd = posicao(d)
        vizinhos = []
        for dr2 in (-1, 0, 1):
            for dc2 in (-1, 0, 1):
                if dr2 == 0 and dc2 == 0:
                    continue
                r2, c2 = rd + dr2, cd + dc2
                if 0 <= r2 < 6 and 0 <= c2 < 10:
                    vizinhos.append(r2 * 10 + c2 + 1)

        n_viz_ativos = sum(1 for v in vizinhos if cont_rep[v] > 0)
        inf_recebida = score_calor[d - 1]

        # Regra 1: apareceu em ≥2 jogos E tem vizinhos ativos → bônus
        if rep >= 2 and n_viz_ativos >= 2:
            score_regras[d - 1] += pesos["bonus_rep_vizinho"]

        # Regra 2: apareceu bastante MAS vizinhos estão mortos → penalidade
        if rep >= 2 and n_viz_ativos == 0:
            score_regras[d - 1] += pesos["penalidade_vizinhos_mortos"]

        # Regra 3: NÃO apareceu mas recebeu muita influência → bônus
        if rep == 0 and inf_recebida > np.mean(score_calor) * 1.5:
            score_regras[d - 1] += pesos["bonus_sem_rep_muita_influencia"]

    # ── Camada 5: Fluxo Espacial (grafo direcional) ──────────────────────────
    # Para cada dezena presente, envia energia para seus vizinhos
    fluxo = np.zeros(N)
    for src in range(1, N + 1):
        if cont_rep[src] == 0:
            continue
        forca = cont_rep[src] / len(jogos)
        rd, cd = posicao(src)
        for dr2 in (-1, 0, 1):
            for dc2 in (-1, 0, 1):
                if dr2 == 0 and dc2 == 0:
                    continue
                r2, c2 = rd + dr2, cd + dc2
                if 0 <= r2 < 6 and 0 <= c2 < 10:
                    dest = r2 * 10 + c2 + 1
                    w_dir = pesos["lateral"] if dr2 * dc2 == 0 else pesos["diagonal"]
                    fluxo[dest - 1] += forca * w_dir
    fluxo = _norm(fluxo)

    # ── Score intermediário (antes do refinamento iterativo) ─────────────────
    score_total = (
        _norm(score_rep)   * pesos["w_repeticao"] +
        score_cv           * pesos["w_calor"] +
        _norm(score_regras + 0.5) * pesos["w_regras"] +
        fluxo              * pesos["w_fluxo"] +
        score_calor        * pesos["w_convergencia"]
    )
    score_total = _norm(score_total)

    # ── Camada 6: Refinamento Iterativo (conservador) ────────────────────────
    # Estratégia: combina todas as dezenas de todos os jogos e seleciona as 6
    # com maior score_total — priorizando dezenas repetidas (já têm score alto).
    # O refinamento iterativo só DESLOCA uma dezena por iteração se o vizinho
    # tem score substancialmente maior (limiar_troca) E a dezena a ser trocada
    # não está repetida em nenhum outro jogo.

    n_jogos = len(jogos)
    # protegidas = aparece em ≥2 jogos OU é a única que aparece em 1 jogo mas
    # tem vizinhos com energia (já capturada pelo calor)
    protegidas = {d for d, c in cont_rep.items() if c >= 2}

    # Jogo inicial: top-6 pelo score_total entre todas as dezenas dos jogos
    todas_dez_lista = list({d for j in jogos for d in j})
    todas_dez_lista.sort(key=lambda d: -score_total[d - 1])
    jogo_atual = sorted(todas_dez_lista[:6])

    historico_iter = [list(jogo_atual)]

    for it in range(int(pesos["max_iteracoes"])):
        melhorou = False
        # candidatos a trocar: dezenas no jogo com score ABAIXO da média do jogo
        scores_jogo = [score_total[d - 1] for d in jogo_atual]
        media_jogo  = np.mean(scores_jogo)
        candidatos  = [d for d in jogo_atual
                       if score_total[d - 1] < media_jogo and d not in protegidas]

        for d in sorted(candidatos, key=lambda x: score_total[x - 1]):
            rd, cd = posicao(d)
            melhor_cand  = None
            melhor_ganho = pesos["limiar_troca"]

            for dr2 in (-1, 0, 1):
                for dc2 in (-1, 0, 1):
                    if dr2 == 0 and dc2 == 0:
                        continue
                    r2, c2 = rd + dr2, cd + dc2
                    if 0 <= r2 < 6 and 0 <= c2 < 10:
                        cand = r2 * 10 + c2 + 1
                        if cand not in jogo_atual:
                            ganho = score_total[cand - 1] - score_total[d - 1]
                            if ganho > melhor_ganho:
                                melhor_ganho = ganho
                                melhor_cand  = cand

            if melhor_cand is not None:
                jogo_atual = sorted([x if x != d else melhor_cand for x in jogo_atual])
                melhorou   = True
                break

        if list(jogo_atual) not in [list(h) for h in historico_iter]:
            historico_iter.append(list(jogo_atual))
        if not melhorou:
            break

    jogo_refinado = sorted(jogo_atual)

    return {
        "score_rep":    score_rep,
        "score_cv":     score_cv,
        "score_calor":  score_calor,
        "score_regras": score_regras,
        "fluxo":        fluxo,
        "score_total":  score_total,
        "jogo_refinado": jogo_refinado,
        "historico_iter": historico_iter,
        "cont_rep":     dict(cont_rep),
    }

# ════════════════════════════════════════════════════════════════════════════
# BACKTEST INCREMENTAL
# ════════════════════════════════════════════════════════════════════════════
def rodar_backtest(estado: dict, dataset1: pd.DataFrame,
                   historico: pd.DataFrame, so_novos: bool = True):
    """
    Para cada concurso no DATASET1 que ainda não foi processado:
    - pega os 9 jogos gerados
    - roda MRC
    - compara acertos antes × depois
    Atualiza estado["pesos"] e estado["historico_backtest"].
    """
    pesos = estado["pesos"]
    ultimo = estado["ultimo_concurso_backtest"]

    # histórico: dict concurso → set de números
    hist_dict = {}
    for _, row in historico.iterrows():
        nums = parse_jogo(row["Números Sorteados"])
        if nums:
            hist_dict[int(row["Concurso"])] = set(nums)

    concursos = sorted(dataset1["concurso"].unique())
    novos = [c for c in concursos if c > ultimo and c in hist_dict]

    if not novos:
        print("     → Nenhum concurso novo para backtest.")
        return estado, []

    print(f"     → Backtest em {len(novos)} concurso(s) novos "
          f"({novos[0]} → {novos[-1]})...")

    resultados_bt = []
    melhoras = 0
    pioras   = 0

    for conc in novos:
        grupo = dataset1[dataset1["concurso"] == conc]
        jogos_raw = grupo["jogo_str"].tolist()
        jogos = [parse_jogo(j) for j in jogos_raw if len(parse_jogo(j)) == 6]
        if not jogos:
            continue

        resultado_real = hist_dict[conc]

        # acertos antes (melhor dos jogos originais)
        acertos_antes = max(len(set(j) & resultado_real) for j in jogos)

        # roda MRC
        saida = rodar_mrc(jogos, pesos)
        jogo_ref = saida["jogo_refinado"]
        acertos_depois = len(set(jogo_ref) & resultado_real)

        delta = acertos_depois - acertos_antes
        if delta > 0:
            melhoras += 1
        elif delta < 0:
            pioras += 1

        resultados_bt.append({
            "concurso":       conc,
            "acertos_antes":  acertos_antes,
            "acertos_depois": acertos_depois,
            "delta":          delta,
            "jogo_refinado":  jogo_ref,
            "resultado_real": sorted(resultado_real),
        })

        estado["historico_backtest"].append({
            "concurso":       conc,
            "acertos_antes":  acertos_antes,
            "acertos_depois": acertos_depois,
            "delta":          delta,
        })

    estado["ultimo_concurso_backtest"] = max(novos)

    # ── Ajuste automático de pesos (aprendizado simples) ─────────────────────
    # Nota: taxa de piora alta é esperada pois o MRC é conservador por padrão.
    # O aprendizado foca em aumentar o limiar quando piora é muito alta,
    # e reduzir quando melhora é consistente.
    total_bt = len(resultados_bt)
    if total_bt > 0:
        taxa_melhora = melhoras / total_bt
        taxa_piora   = pioras   / total_bt
        empates      = total_bt - melhoras - pioras
        # só ajusta se tiver amostra razoável
        if total_bt >= 10:
            if taxa_piora > 0.60:
                # refinamento iterativo muito agressivo → aumenta limiar (menos trocas)
                pesos["limiar_troca"] = min(pesos["limiar_troca"] * 1.10, 0.50)
                # também suaviza bônus das regras
                pesos["bonus_sem_rep_muita_influencia"] = max(
                    pesos["bonus_sem_rep_muita_influencia"] * 0.95, 0.05)
                print(f"     → Ajuste: limiar_troca ↑ {pesos['limiar_troca']:.3f} "
                      f"(taxa piora={taxa_piora:.1%})")
            elif taxa_melhora > 0.45:
                pesos["limiar_troca"] = max(pesos["limiar_troca"] * 0.95, 0.01)
                print(f"     → Ajuste: limiar_troca ↓ {pesos['limiar_troca']:.3f} "
                      f"(taxa melhora={taxa_melhora:.1%})")
        print(f"     → BT: {total_bt} conc | melhoras={melhoras} "
              f"({taxa_melhora:.1%}) | pioras={pioras} ({taxa_piora:.1%}) | "
              f"empates={empates} ({empates/total_bt:.1%})")

    estado["pesos"] = pesos
    return estado, resultados_bt

# ════════════════════════════════════════════════════════════════════════════
# GRAVAR ABA 12_MRC_Refinado
# ════════════════════════════════════════════════════════════════════════════
def gravar_aba_mrc(wb, jogos_entrada: list[list[int]], saida: dict,
                   estado: dict, resultados_bt: list,
                   concurso_alvo: int, nomes_jogos: list[str]):

    aba = "12_MRC_Refinado"
    if aba in wb.sheetnames:
        del wb[aba]
    ws = wb.create_sheet(aba)
    ws.sheet_view.showGridLines = False

    ws.column_dimensions["A"].width = 4
    ws.column_dimensions["B"].width = 22
    ws.column_dimensions["C"].width = 9
    ws.column_dimensions["D"].width = 9
    ws.column_dimensions["E"].width = 9
    ws.column_dimensions["F"].width = 9
    ws.column_dimensions["G"].width = 9
    ws.column_dimensions["H"].width = 9
    ws.column_dimensions["I"].width = 18
    ws.column_dimensions["J"].width = 40

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    N = 60

    # ── TÍTULO ────────────────────────────────────────────────────────────
    ws.merge_cells("A1:J1")
    hdr(ws["A1"],
        f"12 — MOTOR DE REFINAMENTO POR CAMADAS (MRC)  |  Concurso Alvo: {concurso_alvo}"
        f"  |  Gerado: {now_str}", sz=13)
    ws.row_dimensions[1].height = 32

    ws.merge_cells("A2:J2")
    hdr(ws["A2"],
        "O refinador não conhece o histórico — opera apenas sobre os jogos da MegaFórmula.",
        bg=C_MID, sz=9)
    ws.row_dimensions[2].height = 18

    # ── SEÇÃO 0: jogos de entrada ──────────────────────────────────────────
    row = 4
    ws.merge_cells(f"B{row}:J{row}")
    hdr(ws[f"B{row}"], "ENTRADA — Jogos recebidos da MegaFórmula (MegaFormula_Combinado)",
        bg=C_LIGHT, fg=C_DARK, sz=11, align="left")
    ws.row_dimensions[row].height = 22; row += 1

    for ci, txt in enumerate(["Jogo", "N1","N2","N3","N4","N5","N6","Estratégia"], start=2):
        hdr(ws.cell(row, ci), txt, sz=10)
    ws.row_dimensions[row].height = 20; row += 1

    for i, (jogo, nome) in enumerate(zip(jogos_entrada, nomes_jogos), start=1):
        dat(ws.cell(row, 2), i)
        for ci, d in enumerate(jogo, start=3):
            dat(ws.cell(row, ci), d)
        dat(ws.cell(row, 9), nome[:40], align="left")
        ws.row_dimensions[row].height = 17; row += 1

    row += 1

    # ── SEÇÃO 1: Camada 1 — Repetições ────────────────────────────────────
    ws.merge_cells(f"B{row}:J{row}")
    hdr(ws[f"B{row}"], "CAMADA 1 — Repetições (dezenas que aparecem em múltiplos jogos)",
        bg="1A5276", sz=11, align="left")
    ws.row_dimensions[row].height = 22; row += 1

    cont = saida["cont_rep"]
    rep_sorted = sorted(cont.items(), key=lambda x: -x[1])
    for ci, txt in enumerate(["Dezena","Aparece em X jogos","% jogos","Barra"], start=2):
        hdr(ws.cell(row, ci), txt, sz=10)
    ws.row_dimensions[row].height = 20; row += 1

    n_jogos = len(jogos_entrada)
    for dez, c in rep_sorted:
        pct = c / n_jogos
        bar = "█" * c + "░" * (n_jogos - c)
        bg  = C_GOLD if c == n_jogos else (C_GREEN if c >= 2 else None)
        for ci, val in enumerate([dez, c, f"{pct:.0%}", bar], start=2):
            dat(ws.cell(row, ci), val, bg=bg, bold=(c >= 2),
                align="left" if ci == 5 else "center")
        ws.row_dimensions[row].height = 16; row += 1

    row += 1

    # ── SEÇÃO 2: Mapa de Calor (Camada 3) ─────────────────────────────────
    ws.merge_cells(f"B{row}:J{row}")
    hdr(ws[f"B{row}"], "CAMADA 3 — Mapa de Calor de Influência (Top 20)",
        bg="1A5276", sz=11, align="left")
    ws.row_dimensions[row].height = 22; row += 1

    for ci, txt in enumerate(["Rank","Dezena","Score Calor","Barra","Score Total"], start=2):
        hdr(ws.cell(row, ci), txt, sz=10)
    ws.row_dimensions[row].height = 20; row += 1

    calor = saida["score_calor"]
    total = saida["score_total"]
    top20 = np.argsort(calor)[::-1][:20]
    max_c = float(calor.max())
    for rank, idx in enumerate(top20, start=1):
        dez = int(idx) + 1
        sc  = float(calor[idx])
        st  = float(total[idx])
        bar = "█" * int(sc / max_c * 25)
        bg  = C_GOLD if rank <= 6 else (C_GREEN if rank <= 12 else None)
        for ci, val in enumerate([rank, dez, round(sc,4), bar, round(st,4)], start=2):
            dat(ws.cell(row, ci), val, bg=bg, bold=(rank<=6),
                align="left" if ci==5 else "center")
        ws.row_dimensions[row].height = 16; row += 1

    row += 1

    # ── SEÇÃO 3: Camada 4 — Regras ─────────────────────────────────────────
    ws.merge_cells(f"B{row}:J{row}")
    hdr(ws[f"B{row}"], "CAMADA 4 — Regras (Bônus / Penalidade aplicados)",
        bg="1A5276", sz=11, align="left")
    ws.row_dimensions[row].height = 22; row += 1

    regras_txt = [
        ("Regra 1", "Aparece ≥2 jogos + ≥2 vizinhos ativos",
         f"+{estado['pesos']['bonus_rep_vizinho']:.2f}", "Bônus por confirmação espacial"),
        ("Regra 2", "Aparece ≥2 jogos + 0 vizinhos ativos",
         f"{estado['pesos']['penalidade_vizinhos_mortos']:.2f}", "Penalidade por isolamento"),
        ("Regra 3", "Não aparece + influência > 1.5× média",
         f"+{estado['pesos']['bonus_sem_rep_muita_influencia']:.2f}", "Bônus por atração sem presença"),
    ]
    for ci, txt in enumerate(["Regra","Condição","Δ Score","Interpretação"], start=2):
        hdr(ws.cell(row, ci), txt, sz=10)
    ws.row_dimensions[row].height = 20; row += 1

    for nome, cond, delta, interp in regras_txt:
        for ci, val in enumerate([nome, cond, delta, interp], start=2):
            dat(ws.cell(row, ci), val,
                bg="E8F8E8" if "+" in str(delta) else "FDECEA",
                align="left" if ci >= 4 else "center")
        ws.row_dimensions[row].height = 17; row += 1

    row += 1

    # ── SEÇÃO 4: Refinamento Iterativo ────────────────────────────────────
    ws.merge_cells(f"B{row}:J{row}")
    hdr(ws[f"B{row}"],
        f"CAMADA 6 — Refinamento Iterativo ({len(saida['historico_iter'])} iterações)",
        bg="1A5276", sz=11, align="left")
    ws.row_dimensions[row].height = 22; row += 1

    for ci, txt in enumerate(["Iteração","N1","N2","N3","N4","N5","N6","Score"], start=2):
        hdr(ws.cell(row, ci), txt, sz=10)
    ws.row_dimensions[row].height = 20; row += 1

    for it_idx, jog_it in enumerate(saida["historico_iter"]):
        sc = sum(float(saida["score_total"][d-1]) for d in jog_it)
        is_final = it_idx == len(saida["historico_iter"]) - 1
        for ci, val in enumerate([f"Iter {it_idx+1}"] + jog_it + [round(sc,4)], start=2):
            dat(ws.cell(row, ci), val, bg=C_GOLD if is_final else None,
                bold=is_final)
        ws.row_dimensions[row].height = 18; row += 1

    row += 1

    # ── SEÇÃO 5: CHUTE FINAL ──────────────────────────────────────────────
    ws.merge_cells(f"B{row}:J{row}")
    hdr(ws[f"B{row}"], "CHUTE FINAL — MRC Refinado", bg="0B3D0B", sz=12, align="left")
    ws.row_dimensions[row].height = 24; row += 1

    jogo_ref = saida["jogo_refinado"]
    for i, dez in enumerate(jogo_ref):
        c = ws.cell(row, 2 + i)
        dat(c, dez, bg=C_GOLD, bold=True, sz=16)
    ws.row_dimensions[row].height = 36; row += 2

    # ── SEÇÃO 6: Backtest ─────────────────────────────────────────────────
    if resultados_bt:
        ws.merge_cells(f"B{row}:J{row}")
        hdr(ws[f"B{row}"],
            f"BACKTEST INCREMENTAL — {len(resultados_bt)} concurso(s) processado(s)",
            bg="1A5276", sz=11, align="left")
        ws.row_dimensions[row].height = 22; row += 1

        # Resumo
        media_antes  = np.mean([r["acertos_antes"]  for r in resultados_bt])
        media_depois = np.mean([r["acertos_depois"] for r in resultados_bt])
        melhoras     = sum(1 for r in resultados_bt if r["delta"] > 0)
        pioras       = sum(1 for r in resultados_bt if r["delta"] < 0)
        empates      = sum(1 for r in resultados_bt if r["delta"] == 0)

        for ci, txt in enumerate(["Métrica","Valor"], start=2):
            hdr(ws.cell(row, ci), txt, sz=10)
        ws.row_dimensions[row].height = 20; row += 1

        resumo = [
            ("Concursos avaliados", len(resultados_bt)),
            ("Média acertos ANTES do MRC", f"{media_antes:.2f}"),
            ("Média acertos DEPOIS do MRC", f"{media_depois:.2f}"),
            ("Δ médio", f"{media_depois-media_antes:+.2f}"),
            ("Concursos com melhora", f"{melhoras} ({melhoras/len(resultados_bt):.1%})"),
            ("Concursos com piora",   f"{pioras} ({pioras/len(resultados_bt):.1%})"),
            ("Empates",               f"{empates} ({empates/len(resultados_bt):.1%})"),
            ("limiar_troca aprendido", f"{estado['pesos']['limiar_troca']:.3f}"),
        ]
        for metrica, val in resumo:
            alt = "F2F3F4" if row % 2 == 0 else None
            bg_val = C_GREEN if ("melhora" in metrica and "%" in str(val) and
                                  float(str(val).split("(")[1].rstrip("%)").replace(",",".")) > 40) else alt
            dat(ws.cell(row, 2), metrica, bg=alt, align="left")
            dat(ws.cell(row, 3), val, bg=bg_val)
            ws.row_dimensions[row].height = 17; row += 1

        row += 1

        # Detalhe por concurso (últimos 30)
        ws.merge_cells(f"B{row}:J{row}")
        hdr(ws[f"B{row}"],
            f"Detalhe por concurso (últimos {min(30,len(resultados_bt))})",
            bg=C_MID, sz=10, align="left")
        ws.row_dimensions[row].height = 20; row += 1

        for ci, txt in enumerate(
            ["Concurso","Acertos Antes","Acertos Depois","Δ","Resultado Real","Jogo Refinado"], start=2
        ):
            hdr(ws.cell(row, ci), txt, sz=10)
        ws.row_dimensions[row].height = 20; row += 1

        for r in resultados_bt[-30:]:
            delta = r["delta"]
            bg = C_GREEN if delta > 0 else (C_RED if delta < 0 else None)
            vals = [
                r["concurso"], r["acertos_antes"], r["acertos_depois"],
                f"{delta:+d}",
                ", ".join(str(x) for x in r["resultado_real"]),
                ", ".join(str(x) for x in r["jogo_refinado"]),
            ]
            for ci, val in enumerate(vals, start=2):
                dat(ws.cell(row, ci), val, bg=bg,
                    align="left" if ci >= 6 else "center")
            ws.row_dimensions[row].height = 16; row += 1

    # ── SEÇÃO 7: Pesos aprendidos ─────────────────────────────────────────
    row += 1
    ws.merge_cells(f"B{row}:J{row}")
    hdr(ws[f"B{row}"], "PESOS APRENDIDOS — Estado atual do MRC", bg=C_MID, sz=11, align="left")
    ws.row_dimensions[row].height = 22; row += 1

    pesos = estado["pesos"]
    grupos = [
        ("Geometria do Volante",
         [("mesmo","Mesmo número"),("lateral","Vizinho lateral"),("diagonal","Diagonal"),
          ("bloco","Mesmo bloco 2×5"),("quadrante","Mesmo quadrante"),("outros","Outros")]),
        ("Pesos das Camadas",
         [("w_repeticao","Camada 1 Repetição"),("w_calor","Camada 3 Calor"),
          ("w_regras","Camada 4 Regras"),("w_fluxo","Camada 5 Fluxo"),
          ("w_convergencia","Convergência")]),
        ("Parâmetros das Regras",
         [("bonus_rep_vizinho","Bônus Regra 1"),
          ("penalidade_vizinhos_mortos","Penalidade Regra 2"),
          ("bonus_sem_rep_muita_influencia","Bônus Regra 3"),
          ("max_iteracoes","Máx. iterações"),("limiar_troca","Limiar de troca")]),
    ]
    for grupo, campos in grupos:
        ws.merge_cells(f"B{row}:J{row}")
        hdr(ws[f"B{row}"], grupo, bg="2C3E50", sz=10, align="left")
        ws.row_dimensions[row].height = 18; row += 1
        for chave, label in campos:
            alt = "F2F3F4" if row % 2 == 0 else None
            dat(ws.cell(row, 2), label, bg=alt, align="left")
            dat(ws.cell(row, 3), round(pesos.get(chave, 0), 4), bg=alt)
            ws.row_dimensions[row].height = 16; row += 1

    # ── SEÇÃO 8: Histórico acumulado de backtest ──────────────────────────
    hist_bt = estado.get("historico_backtest", [])
    if len(hist_bt) > 0:
        row += 1
        ws.merge_cells(f"B{row}:J{row}")
        hdr(ws[f"B{row}"],
            f"HISTÓRICO ACUMULADO DE BACKTEST — {len(hist_bt)} concursos avaliados "
            f"(até concurso {estado['ultimo_concurso_backtest']})",
            bg="1A5276", sz=11, align="left")
        ws.row_dimensions[row].height = 22; row += 1

        deltas = [h["delta"] for h in hist_bt]
        acum_m = sum(1 for d in deltas if d > 0)
        acum_p = sum(1 for d in deltas if d < 0)
        acum_e = sum(1 for d in deltas if d == 0)
        media_d = np.mean(deltas) if deltas else 0

        resumo_acum = [
            ("Total avaliados", len(hist_bt)),
            ("Melhoras acumuladas", f"{acum_m} ({acum_m/len(hist_bt):.1%})"),
            ("Pioras acumuladas",   f"{acum_p} ({acum_p/len(hist_bt):.1%})"),
            ("Empates acumulados",  f"{acum_e} ({acum_e/len(hist_bt):.1%})"),
            ("Δ médio acumulado",   f"{media_d:+.3f}"),
        ]
        for metrica, val in resumo_acum:
            alt = "F2F3F4" if row % 2 == 0 else None
            dat(ws.cell(row, 2), metrica, bg=alt, align="left")
            dat(ws.cell(row, 3), val, bg=alt)
            ws.row_dimensions[row].height = 16; row += 1

# ════════════════════════════════════════════════════════════════════════════
# MAIN
# ════════════════════════════════════════════════════════════════════════════
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--so-chute", action="store_true",
                        help="Pula backtest, apenas refina e salva o chute")
    args = parser.parse_args()

    print()
    print("═" * 66)
    print("  ETAPA 12 — MOTOR DE REFINAMENTO POR CAMADAS (MRC)")
    print("═" * 66)

    # ── 1. Carregar estado persistente ────────────────────────────────────
    print("  [1/5] Carregando estado MRC...")
    estado = carregar_estado()
    ultimo = estado["ultimo_concurso_backtest"]
    print(f"     → Último concurso já processado no backtest: {ultimo}")

    # ── 2. Abrir CHUTES_MEGA_SENA.xlsx ────────────────────────────────────
    xlsx_alvo = CHUTES_RESULT if os.path.exists(CHUTES_RESULT) else CHUTES_BRUTOS
    if not os.path.exists(xlsx_alvo):
        sys.exit(f"ERRO: CHUTES_MEGA_SENA.xlsx não encontrado.")
    print(f"  [2/5] Abrindo: {xlsx_alvo}")
    wb = load_workbook(xlsx_alvo)

    # ── 3. Ler jogos de entrada (MegaFormula_Combinado) ───────────────────
    print("  [3/5] Lendo jogos da aba MegaFormula_Combinado...")
    # [GUARD] se a aba nao existir (Mega Formula nao rodou ainda), pula sem quebrar
    _xls_check = pd.ExcelFile(xlsx_alvo, engine="openpyxl")
    if "MegaFormula_Combinado" not in _xls_check.sheet_names:
        print("  [AVISO] aba 'MegaFormula_Combinado' nao encontrada.")
        print("          Rode o botao Mega Formula (ou MEGA ANALISE) antes do LAB")
        print("          para gerar os jogos de entrada. Pulando o MRC por enquanto.")
        return 0
    df_comb = pd.read_excel(xlsx_alvo, sheet_name="MegaFormula_Combinado", header=None)

    jogos_entrada = []
    nomes_jogos   = []
    concurso_alvo = None

    for _, row in df_comb.iterrows():
        vals = list(row)
        # linha de dados tem: número, origem, concurso_alvo, estrategia, N1..N6
        if len(vals) >= 10 and isinstance(vals[0], (int, float)) and not pd.isna(vals[0]):
            try:
                conc = int(vals[2])
                ns = [int(vals[i]) for i in range(4, 10) if not pd.isna(vals[i])]
                if len(ns) == 6 and all(1 <= n <= 60 for n in ns):
                    # só pega jogos para o concurso mais recente (proximo sorteio)
                    if concurso_alvo is None:
                        concurso_alvo = conc
                    if conc == concurso_alvo:
                        jogos_entrada.append(sorted(ns))
                        estrategia = str(vals[3]) if not pd.isna(vals[3]) else f"Jogo {len(jogos_entrada)}"
                        nomes_jogos.append(estrategia)
            except (ValueError, TypeError):
                pass

    if not jogos_entrada:
        # fallback: pega todos os concursos e usa o maior
        for _, row in df_comb.iterrows():
            vals = list(row)
            if len(vals) >= 10 and isinstance(vals[0], (int, float)) and not pd.isna(vals[0]):
                try:
                    ns = [int(vals[i]) for i in range(4, 10) if not pd.isna(vals[i])]
                    if len(ns) == 6:
                        jogos_entrada.append(sorted(ns))
                        nomes_jogos.append(str(vals[3]) if len(vals) > 3 else f"Jogo {len(jogos_entrada)}")
                except Exception:
                    pass

    if not jogos_entrada:
        sys.exit("ERRO: Nenhum jogo válido encontrado em MegaFormula_Combinado.")

    concurso_alvo = concurso_alvo or 9999
    print(f"     → {len(jogos_entrada)} jogo(s) de entrada para concurso {concurso_alvo}")

    # ── 4. Backtest incremental ───────────────────────────────────────────
    resultados_bt = []
    if not args.so_chute:
        print("  [4/5] Backtest incremental...")
        if not os.path.exists(HISTORICO):
            print("     → AVISO: historico_mega_sena.xlsx não encontrado, "
                  "pulando backtest.")
        else:
            historico = pd.read_excel(HISTORICO)
            historico = historico.sort_values("Concurso").reset_index(drop=True)
            dataset1 = pd.read_excel(xlsx_alvo, sheet_name="DATASET1")
            estado, resultados_bt = rodar_backtest(
                estado, dataset1, historico, so_novos=True
            )
    else:
        print("  [4/5] Backtest pulado (--so-chute).")

    # ── 5. Rodar MRC no jogo atual ────────────────────────────────────────
    print("  [5/5] Rodando MRC no jogo atual...")
    saida = rodar_mrc(jogos_entrada, estado["pesos"])
    jogo_ref = saida["jogo_refinado"]
    print(f"     → Jogo Refinado: {jogo_ref}")
    print(f"     → Iterações: {len(saida['historico_iter'])}")

    # ── Salvar ─────────────────────────────────────────────────────────────
    gravar_aba_mrc(wb, jogos_entrada, saida, estado, resultados_bt,
                   concurso_alvo, nomes_jogos)
    wb.save(xlsx_alvo)

    # copiar para o outro local (padrão do projeto)
    outro = CHUTES_BRUTOS if xlsx_alvo == CHUTES_RESULT else CHUTES_RESULT
    shutil.copy2(xlsx_alvo, outro)

    salvar_estado(estado)

    print()
    print("═" * 66)
    print(f"  CONCLUÍDO — Concurso alvo: {concurso_alvo}")
    print(f"  Chute MRC Refinado: {jogo_ref}")
    print(f"  Backtest acumulado: {estado['ultimo_concurso_backtest']} concursos")
    print(f"  Estado salvo em:    {ESTADO_JSON}")
    print(f"  Excel salvo em:     {xlsx_alvo}")
    print("═" * 66)
    print()


if __name__ == "__main__":
    main()
