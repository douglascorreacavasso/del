# -*- coding: utf-8 -*-
"""
mega_vetores_matriz20.py
==========================
AS 30 ESTRATEGIAS DO VETORES-MOVIMENTO EM MATRIZES 6x20 (pedido do Doug).

Cada estrategia do mega_formula_vetores_movimento10 devolve SCORES para as
60 dezenas (nao so 6!). Aqui, para cada um dos 20 ULTIMOS concursos + o
PROXIMO, cada estrategia gera seu TOP-6 (walk-forward: contexto so com o
passado) e tudo vai para a aba 'VETORES_30_HIST' do RESULTADO.xlsx no mesmo
layout das outras matrizes: blocos 6x20 lado a lado, cor por estrategia,
acertos SEM cor (negrito) + coluna 'ac'. Tambem grava o TOP-12 do proximo
por estrategia na aba 'VETORES_30_PROX' (ja que o chute delas nao e so 6).

Roda como etapa do LAB apos o RESULTADO. Uso: python src/mega_vetores_matriz20.py
"""

import os as _o
_o.chdir(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))))

import os, sys, logging
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [vet20] %(levelname)s: %(message)s")
log = logging.getLogger("vet20")

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "src"))
RES = os.path.join(BASE, "Resultado")
SAIDA = os.path.join(RES, "RESULTADO.xlsx")

N_ULT = 20
CORES = ["FFC7CE", "BDD7EE", "C6EFCE", "FFE699", "D9C2F0",
         "F8CBAD", "C9DAF8", "D0E0E3", "EAD1DC", "FFF2CC"]


def main():
    log.info("=" * 60)
    log.info("VETORES — 30 estrategias em matrizes 6x20 (walk-forward)")
    log.info("=" * 60)
    import mega_formula_vetores_movimento10 as VM

    hist, _df = VM.carregar_historico()
    concs = sorted(hist)
    alvo = concs[-1] + 1
    janela = concs[-N_ULT:] + [alvo]

    # contexto causal: processa tudo ate ANTES da janela
    ctx = VM.Contexto(hist)
    corte = concs.index(janela[0])
    for c in concs[:corte]:
        ctx.registrar(c)

    # top-6 de cada estrategia em cada concurso da janela (sem ver o proprio)
    chutes = {}   # {(estrategia, concurso): [6 nums]}
    nomes = []
    for c in janela:
        estrategias = VM.construir_lista_estrategias(c)
        if not nomes:
            nomes = [n for n, _ in estrategias]
        for nome, fn in estrategias:
            try:
                try:
                    sc = fn(ctx, c)
                except TypeError:
                    sc = fn(ctx)
                top6 = sorted(sorted(sc, key=lambda n: -sc.get(n, 0))[:6])
            except Exception:
                top6 = list(range(1, 7))
            chutes[(nome, c)] = top6
        if c in hist:
            ctx.registrar(c)   # so DEPOIS de chutar

    # ---- grava no RESULTADO.xlsx (aba nova, layout de blocos)
    from openpyxl import load_workbook
    from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

    def fill(c):
        return PatternFill(start_color=c, end_color=c, fill_type="solid")
    AZUL = fill("1F4E79")
    FW = Font(color="FFFFFF", bold=True, size=10)
    CT = Alignment(horizontal="center", vertical="center")
    BD = Border(*(Side(style="thin", color="BBBBBB"),) * 4)

    if not os.path.exists(SAIDA):
        log.error("RESULTADO.xlsx nao existe — rode o mega_resultado_nata antes.")
        return 1
    wb = load_workbook(SAIDA)
    for aba in ("VETORES_30_HIST", "VETORES_30_PROX"):
        if aba in wb.sheetnames:
            del wb[aba]
    ws = wb.create_sheet("VETORES_30_HIST")
    ws.cell(row=1, column=1,
            value=f"30 ESTRATEGIAS DOS VETORES — 20 ultimos + alvo {alvo} "
                  "(top-6 walk-forward; certos SEM cor)").font = Font(bold=True, size=12)

    ultimos = list(reversed(janela[:-1]))   # mais recente primeiro
    LARG = 8
    for bi, nome in enumerate(nomes):
        cb = 1 + bi * (LARG + 1)
        cor = CORES[bi % len(CORES)]
        ws.merge_cells(start_row=2, start_column=cb, end_row=2, end_column=cb + LARG - 1)
        t = ws.cell(row=2, column=cb, value=nome)
        t.fill = fill(cor); t.font = Font(bold=True); t.alignment = CT
        for j, h in enumerate(["conc", "n1", "n2", "n3", "n4", "n5", "n6", "ac"]):
            cc = ws.cell(row=3, column=cb + j, value=h)
            cc.fill = AZUL; cc.font = FW; cc.alignment = CT
        # futuro no topo
        chf = chutes.get((nome, alvo), [])
        ws.cell(row=4, column=cb, value=alvo).font = Font(bold=True)
        for j, n in enumerate(chf, 1):
            cc = ws.cell(row=4, column=cb + j, value=n)
            cc.fill = fill(cor); cc.alignment = CT; cc.border = BD
        # 20 historicos
        for i, conc in enumerate(ultimos):
            rr = 5 + i
            ch = chutes.get((nome, conc), [])
            real = set(hist.get(conc, []))
            ws.cell(row=rr, column=cb, value=conc).alignment = CT
            ac = 0
            for j, n in enumerate(ch, 1):
                cc = ws.cell(row=rr, column=cb + j, value=n)
                cc.alignment = CT; cc.border = BD
                if n in real:
                    cc.font = Font(bold=True, size=12); ac += 1
                else:
                    cc.fill = fill(cor)
            a = ws.cell(row=rr, column=cb + 7, value=ac)
            a.alignment = CT; a.font = Font(bold=True)
        for j in range(LARG):
            ws.column_dimensions[get_column_letter(cb + j)].width = 6 if j else 7

    # aba do proximo com TOP-12 (o chute delas nao e so 6)
    ws2 = wb.create_sheet("VETORES_30_PROX")
    ws2.append(["estrategia"] + [f"top{i+1}" for i in range(12)])
    for cell in ws2[1]:
        cell.fill = AZUL; cell.font = FW
    for nome in nomes:
        estrategias = dict(VM.construir_lista_estrategias(alvo))
        fn = estrategias[nome]
        try:
            try:
                sc = fn(ctx, alvo)
            except TypeError:
                sc = fn(ctx)
            top12 = sorted(sc, key=lambda n: -sc.get(n, 0))[:12]
        except Exception:
            top12 = []
        ws2.append([nome] + top12)

    wb.save(SAIDA)
    log.info(f"[OK] abas VETORES_30_HIST / VETORES_30_PROX em {SAIDA} "
             f"({len(nomes)} estrategias x {len(ultimos)} concursos + alvo)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
