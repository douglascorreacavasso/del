# -*- coding: utf-8 -*-
"""
abas_fusao.py — abas do Laboratório de Fusão (o que faltava para o Doug VER)
=============================================================================
  TODOS_CHUTES     — todas as 52 fontes e seu chute p/ o alvo (visão global)
  FUSOES_CAMADA2   — todas as fusões de 2 técnicas no contexto, rankeadas
  FUSOES_CAMADA3   — fusões de 3 técnicas (as que mais cobrem)
  COMPLEMENTARIDADE— pares que se complementam (o que a votação esconde)
"""
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

AZUL = PatternFill("solid", fgColor="1F4E79"); OURO = PatternFill("solid", fgColor="FFD966")
VERDE = PatternFill("solid", fgColor="C6EFCE"); VERM = PatternFill("solid", fgColor="F4CCCC")
CINZA = PatternFill("solid", fgColor="EDEDED")
FW = Font(name="Arial", color="FFFFFF", bold=True, size=11); FB = Font(name="Arial", bold=True)
FN = Font(name="Arial", size=10); FI = Font(name="Arial", italic=True, size=9, color="666666")
CT = Alignment(horizontal="center", vertical="center", wrap_text=True)
LT = Alignment(horizontal="left", vertical="center", wrap_text=True)
BD = Border(*(Side(style="thin", color="BBBBBB"),)*4)


def _tit(ws, txt, n, sub=None):
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=n)
    a = ws.cell(1, 1, txt); a.fill = AZUL; a.alignment = CT
    a.font = Font(name="Arial", color="FFFFFF", bold=True, size=13)
    ws.row_dimensions[1].height = 24
    if sub:
        ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=n)
        b = ws.cell(2, 1, sub); b.font = FI; b.alignment = LT
        return 4
    return 3


def _cab(ws, hs, row):
    for j, h in enumerate(hs, 1):
        c = ws.cell(row, j, h); c.fill = AZUL; c.font = FW; c.alignment = CT; c.border = BD


def _w(ws, cols, larg):
    for c, w in zip(cols, larg):
        ws.column_dimensions[c].width = w


def aba_todos_chutes(wb, lab, alvo):
    """a aba que faltava: TODAS as fontes e seu chute p/ o próximo concurso."""
    ws = wb.create_sheet("TODOS_CHUTES")
    r = _tit(ws, f"📋 TODOS OS CHUTES — as {len(lab.fontes)} fontes para o {alvo}", 8,
             sub="visão global: o palpite de cada técnica/vetor/gerador num lugar só. "
                 "Base para qualquer análise de fusão.")
    _cab(ws, ["fonte", "conc.", "d1", "d2", "d3", "d4", "d5", "d6"], r); r += 1
    for linha in lab.todos_chutes(alvo):
        ws.cell(r, 1, linha["fonte"]).font = FN
        ws.cell(r, 1).alignment = LT; ws.cell(r, 1).border = BD
        ws.cell(r, 2, linha["concurso_usado"]).font = FI
        ws.cell(r, 2).alignment = CT
        for j, d in enumerate(linha["dezenas"][:6], 3):
            c = ws.cell(r, j, int(d)); c.font = FN; c.alignment = CT; c.border = BD
        r += 1
    _w(ws, "ABCDEFGH", [26, 7, 5, 5, 5, 5, 5, 5])


def aba_fusoes(wb, lab, alvo, k=2, nome="FUSOES_CAMADA2", K=40, top=25):
    ws = wb.create_sheet(nome)
    r = _tit(ws, f"⚗️ FUSÕES DE {k} — no contexto do {alvo} (microperíodo)", 6,
             sub=f"todas as combinações de {k} técnicas avaliadas SÓ no microperíodo "
                 f"genético. Descobre quais se complementam NAQUELE contexto.")
    res, micro = lab.camada_contextual(k, alvo, K=K, top=top)
    _cab(ws, ["#", "técnicas fundidas", "acerto união", "dezenas",
              "acerto interseção", "eficiência"], r); r += 1
    for i, x in enumerate(res, 1):
        techs = " + ".join(t.replace("TEC_", "").replace("VET_", "").replace("GER_", "")
                           for t in x["tecnicas"])
        vals = [i, techs, x["acerto_uniao"], x["n_dezenas"],
                x["acerto_intersecao"], f"{x['eficiencia']:.1%}"]
        for j, v in enumerate(vals, 1):
            c = ws.cell(r, j, v); c.font = FN; c.alignment = CT if j != 2 else LT; c.border = BD
        if i <= 3:
            ws.cell(r, 2).fill = OURO
        elif i <= 8:
            ws.cell(r, 2).fill = VERDE
        r += 1
    # nota do microperíodo
    r += 1
    ws.cell(r, 1, f"Microperíodo usado: {', '.join(str(c) for c in micro[:12])}").font = FI
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=6)
    _w(ws, "ABCDEF", [5, 40, 12, 9, 14, 11])
    return res


def aba_complementaridade(wb, lab, alvo, res_fusao2, concursos):
    """os pares que MAIS se complementam (acertam dezenas diferentes)."""
    ws = wb.create_sheet("COMPLEMENTARIDADE")
    r = _tit(ws, "🧬 COMPLEMENTARIDADE — pares que acertam dezenas DIFERENTES", 5,
             sub="o que a votação esconde: técnicas que acertam números distintos "
                 "somam mais na união do que no consenso.")
    _cab(ws, ["técnica A", "técnica B", "só A", "só B", "complementaridade"], r); r += 1
    # usa os top pares da camada 2
    vistos = set()
    linhas = []
    for x in res_fusao2[:20]:
        a, b = x["tecnicas"][0], x["tecnicas"][1]
        comp = lab.complementaridade(a, b, concursos)
        if comp:
            linhas.append((a, b, comp))
    linhas.sort(key=lambda t: -t[2]["complementaridade"])
    for a, b, comp in linhas[:15]:
        vals = [a.replace("TEC_", "").replace("VET_", ""), b.replace("TEC_", "").replace("VET_", ""),
                comp["acertos_so_A"], comp["acertos_so_B"], comp["complementaridade"]]
        for j, v in enumerate(vals, 1):
            c = ws.cell(r, j, v); c.font = FN; c.alignment = CT if j > 2 else LT; c.border = BD
        ws.cell(r, 5).fill = VERDE if comp["complementaridade"] > 1.0 else CINZA
        r += 1
    _w(ws, "ABCDE", [24, 24, 8, 8, 16])
