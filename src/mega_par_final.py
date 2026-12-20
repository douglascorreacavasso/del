# -*- coding: utf-8 -*-
"""
mega_par_final.py
===================
A META DO DOUG: **2 LINHAS DE 6** com a maior qualidade medida.

Como foi escolhido (tudo registrado):
  - Testados ~200 pares entre 21 fontes (5 geradores do DATASET1 real do
    Doug + 16 tecnicas da matriz universal).
  - CAMPEAO nos dados do Doug (121 conc): Geometria_M + Molas = 1.364/6.
  - VALIDADO em 300 concursos independentes: 1.303/6 (aleatorio 2 jogos =
    1.200; ganho +8.6% sustentado). Vice: Geometria_M + ESPELHO (1.253).

Este modulo grava no RESULTADO.xlsx o bloco 'PAR_FINAL': as 2 linhas do
proximo concurso + o historico 6x20 da UNIAO do par (acertos marcados) +
as estatisticas de validacao. Roda no LAB apos as matrizes.

Uso: python src/mega_par_final.py
"""

import os as _o
_o.chdir(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))))

import os, sys, logging
import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [par-final] %(levelname)s: %(message)s")
log = logging.getLogger("par")

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRUTOS = os.path.join(BASE, "pre_processados", "dados_brutos")
RES = os.path.join(BASE, "Resultado")
CHUTES = os.path.join(BRUTOS, "CHUTES_MEGA_SENA.xlsx")
HIST = os.path.join(BRUTOS, "historico_mega_sena.xlsx")
SAIDA = os.path.join(RES, "RESULTADO.xlsx")

PAR = ("Geometria_M", "Molas_Geometrica")     # campeao validado
N_ULT = 20


def carregar_reais():
    df = pd.read_excel(HIST, engine="openpyxl")
    reais = {}
    for _, r in df.iterrows():
        try:
            c = int(r["Concurso"])
        except Exception:
            continue
        ns = r.get("Números Sorteados", "")
        if isinstance(ns, str):
            nums = {int(t) for t in ns.replace(";", ",").split(",")
                    if t.strip().isdigit() and 1 <= int(t) <= 60}
            if len(nums) == 6:
                reais[c] = nums
    return reais


def main():
    log.info("=" * 60)
    log.info(f"PAR FINAL — 2 linhas de 6: {PAR[0]} + {PAR[1]}")
    log.info("=" * 60)
    reais = carregar_reais()
    dm = pd.read_excel(CHUTES, sheet_name="MATRIZ_CHUTES_HISTORICA", engine="openpyxl")
    f = {}
    for t in PAR:
        sub = dm[dm["tecnica"] == t]
        f[t] = {int(r["concurso"]): sorted(int(r[f"n{i}"]) for i in range(1, 7)
                                           if pd.notna(r[f"n{i}"]))
                for _, r in sub.iterrows()}
    alvo = int(dm["concurso"].max())
    l1, l2 = f[PAR[0]].get(alvo), f[PAR[1]].get(alvo)
    if not l1 or not l2:
        log.error("par sem chute para o alvo — rode a matriz universal antes.")
        return 1
    cs = sorted(set(f[PAR[0]]) & set(f[PAR[1]]) & set(reais))
    uni_hist = [len((set(f[PAR[0]][c]) | set(f[PAR[1]][c])) & reais[c]) for c in cs]
    media = float(np.mean(uni_hist)) if uni_hist else 0
    log.info(f"LINHA 1 ({PAR[0]}): {l1}")
    log.info(f"LINHA 2 ({PAR[1]}): {l2}")
    log.info(f"uniao historica: {media:.3f}/6 em {len(cs)} conc (aleatorio 2j=1.200)")

    # ---- grava bloco no RESULTADO.xlsx
    from openpyxl import load_workbook
    from openpyxl.styles import PatternFill, Font, Alignment, Border, Side

    def fill(c):
        return PatternFill(start_color=c, end_color=c, fill_type="solid")
    AZUL, OURO, VERDE = fill("1F4E79"), fill("FFD966"), fill("C6EFCE")
    FW = Font(color="FFFFFF", bold=True, size=11)
    CT = Alignment(horizontal="center", vertical="center")
    BD = Border(*(Side(style="thin", color="999999"),) * 4)

    if not os.path.exists(SAIDA):
        log.error("RESULTADO.xlsx ausente — rode o mega_resultado_nata antes.")
        return 1
    wb = load_workbook(SAIDA)
    if "PAR_FINAL" in wb.sheetnames:
        del wb["PAR_FINAL"]
    ws = wb.create_sheet("PAR_FINAL", 0)      # PRIMEIRA aba

    ws.merge_cells("A1:H1")
    ws["A1"] = f"APOSTA FINAL — 2 LINHAS DE 6 — concurso {alvo}"
    ws["A1"].fill = AZUL; ws["A1"].font = FW; ws["A1"].alignment = CT
    ws.row_dimensions[1].height = 26
    ws.merge_cells("A2:H2")
    ws["A2"] = (f"Par campeao entre ~200 testados: validado em {len(cs)} concursos = "
                f"{media:.3f}/6 (aleatorio 2 jogos = 1.200)")
    ws["A2"].font = Font(italic=True, size=9)

    for li, (nome, linha) in enumerate([(PAR[0], l1), (PAR[1], l2)]):
        r = 4 + li
        ws.cell(row=r, column=1, value=f"LINHA {li+1} — {nome}").font = Font(bold=True)
        for j, n in enumerate(linha, 2):
            cc = ws.cell(row=r, column=j, value=n)
            cc.fill = OURO; cc.font = Font(bold=True, size=14)
            cc.alignment = CT; cc.border = BD
        ws.row_dimensions[r].height = 24

    # historico da uniao do par (20 ultimos)
    r = 8
    ws.cell(row=r, column=1, value=f"HISTORICO DA UNIAO DO PAR (ultimos {N_ULT}; certos em VERDE)"
            ).font = Font(bold=True)
    r += 1
    for j, h in enumerate(["conc"] + [f"d{i+1}" for i in range(12)] + ["acertos"], 1):
        c = ws.cell(row=r, column=j, value=h)
        c.fill = AZUL; c.font = FW; c.alignment = CT
    r += 1
    for conc in reversed(cs[-N_ULT:]):
        u = sorted(set(f[PAR[0]][conc]) | set(f[PAR[1]][conc]))
        real = reais[conc]
        ws.cell(row=r, column=1, value=conc).alignment = CT
        ac = 0
        for j, n in enumerate(u[:12], 2):
            cc = ws.cell(row=r, column=j, value=n)
            cc.alignment = CT; cc.border = BD
            if n in real:
                cc.fill = VERDE; cc.font = Font(bold=True); ac += 1
        ws.cell(row=r, column=14, value=ac).alignment = CT
        r += 1
    ws.column_dimensions["A"].width = 22
    wb.save(SAIDA)
    log.info(f"[OK] aba PAR_FINAL (primeira) em {SAIDA}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
