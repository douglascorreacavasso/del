# -*- coding: utf-8 -*-
"""
abas_descobridor.py — abas da rede de técnicas guiada por DNA
==============================================================
  EQUIPE_DNA      — a equipe de técnicas que o DNA escolheu p/ o contexto
  GRAFO_TECNICAS  — as arestas mais fortes (pares que se complementam)
  COMUNIDADES     — grupos de técnicas que trabalham juntas
"""
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

AZUL = PatternFill("solid", fgColor="1F4E79"); OURO = PatternFill("solid", fgColor="FFD966")
VERDE = PatternFill("solid", fgColor="C6EFCE"); CINZA = PatternFill("solid", fgColor="EDEDED")
FW = Font(name="Arial", color="FFFFFF", bold=True, size=11); FB = Font(name="Arial", bold=True)
FN = Font(name="Arial", size=10); FI = Font(name="Arial", italic=True, size=9, color="666666")
CT = Alignment(horizontal="center", vertical="center", wrap_text=True)
LT = Alignment(horizontal="left", vertical="center", wrap_text=True)
BD = Border(*(Side(style="thin", color="BBBBBB"),)*4)


def _tit(ws, txt, n, sub=None):
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=n)
    a = ws.cell(1, 1, txt); a.fill = AZUL; a.alignment = CT
    a.font = Font(name="Arial", color="FFFFFF", bold=True, size=13)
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


def aba_papeis_dna_tecnicas(wb, ctx):
    """DNA das técnicas + papéis (os pontos do GPT)."""
    genr = ctx.get("grafo_enr")
    if not genr:
        return
    m = ctx["motor"]
    ws = wb.create_sheet("DNA_TECNICAS")
    r = _tit(ws, "🧬 DNA DAS TÉCNICAS — 'eu funciono quando...' + papel", 7,
             sub="cada técnica aprende em que contexto acerta mais e que tipo de "
                 "dezena tende a apontar (papel na equipe).")
    _cab(ws, ["técnica", "papel", "soma ideal", "pares", "primos", "%baixo", "%alto"], r); r += 1
    fontes = sorted(m.picks.keys())
    for f in fontes:
        dna = genr.dna_da_tecnica(f)
        papel = genr.papel_da_tecnica(f)
        if not dna or not papel:
            continue
        fq = dna["funciona_quando"]
        vals = [f.replace("TEC_", "").replace("VET_", "").replace("GER_", ""),
                papel["papel"], fq["soma~"], fq["pares~"], fq["primos~"],
                papel["%baixo"], papel["%alto"]]
        for j, v in enumerate(vals, 1):
            c = ws.cell(r, j, v); c.font = FN; c.alignment = CT if j != 1 else LT; c.border = BD
        r += 1
    _w(ws, "ABCDEFG", [24, 16, 11, 8, 8, 9, 9])


def aba_dna_fusao(wb, ctx):
    """DNA das fusões: interseção, exclusivos, redundância, épocas (GPT)."""
    genr = ctx.get("grafo_enr")
    labf = ctx.get("lab_fusao")
    if not genr or not labf:
        return
    m = ctx["motor"]; alvo = ctx["alvo"]
    ws = wb.create_sheet("DNA_FUSAO")
    r = _tit(ws, "⚛️ DNA DAS FUSÕES — cada fusão é uma entidade viva", 8,
             sub="não só união: interseção, exclusivos de cada técnica, redundância, "
                 "tipo (complementar/redundante) e ciclos (melhor/pior época).")
    _cab(ws, ["fusão", "tipo", "excl. A", "excl. B", "interseção",
              "redundância", "melhor época", "pior época"], r); r += 1
    # usa as top fusões de 2 já calculadas
    res2, _ = labf.camada_contextual(2, alvo, K=40, top=15)
    concs = m.concs[-300:]
    for x in res2:
        a, b = x["tecnicas"]
        d = genr.dna_da_fusao(a, b, concs)
        if not d:
            continue
        nome = f"{a.split('_')[-1][:8]}+{b.split('_')[-1][:8]}"
        vals = [nome, d["tipo"], d["acerto_exclusivo_A"], d["acerto_exclusivo_B"],
                d["acerto_intersecao"], d["redundancia"], d["melhor_epoca"], d["pior_epoca"]]
        for j, v in enumerate(vals, 1):
            c = ws.cell(r, j, v); c.font = FN; c.alignment = CT if j != 1 else LT; c.border = BD
        ws.cell(r, 2).fill = VERDE if d["tipo"] == "complementar" else CINZA
        r += 1
    _w(ws, "ABCDEFGH", [22, 14, 9, 9, 11, 12, 13, 11])


def aba_equipe_dna(wb, ctx):
    """a EQUIPE de técnicas que o DNA montou (não vota em dezenas — monta o time)."""
    eq = ctx.get("equipe_dna")
    if not eq:
        return
    ws = wb.create_sheet("EQUIPE_DNA")
    r = _tit(ws, f"🧬🤝 EQUIPE POR DNA — o time de técnicas do contexto {ctx['alvo']}", 4,
             sub="o DNA não prevê dezenas: prevê QUAIS técnicas trabalham melhor juntas "
                 "neste tipo de concurso. As dezenas saem da união do time.")
    _cab(ws, ["papel", "técnica", "cobertura no micro", "dezenas"], r); r += 1
    for i, f in enumerate(eq["equipe"], 1):
        vals = [f"membro {i}", f, eq["info"].get("acerto_uniao", "—") if i == 1 else "",
                eq["info"].get("n_dezenas", "—") if i == 1 else ""]
        for j, v in enumerate(vals, 1):
            c = ws.cell(r, j, v); c.font = FN; c.alignment = CT if j != 2 else LT; c.border = BD
        ws.cell(r, 2).fill = OURO
        r += 1
    r += 1
    ws.cell(r, 1, "União do time (dezenas candidatas):").font = FB; r += 1
    ws.cell(r, 1, " ".join(f"{n:02d}" for n in eq["uniao"])).font = FN
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=4)
    r += 2
    ws.cell(r, 1, f"Microperíodo: {', '.join(str(c) for c in eq['microperiodo'])}").font = FI
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=4)
    _w(ws, "ABCD", [12, 26, 16, 30])


def aba_grafo(wb, ctx):
    grafo = ctx.get("grafo")
    if not grafo or not grafo.arestas:
        return
    ws = wb.create_sheet("GRAFO_TECNICAS")
    r = _tit(ws, "🕸️ GRAFO DE TÉCNICAS — as ligações mais fortes", 5,
             sub="cada aresta = par de técnicas + sua sinergia medida. Base da rede.")
    _cab(ws, ["técnica A", "técnica B", "acerto união", "complementaridade", "dezenas"], r); r += 1
    top = sorted(grafo.arestas.items(), key=lambda x: -x[1]["complementaridade"])[:30]
    for (a, b), mt in top:
        vals = [a.replace("TEC_", "").replace("VET_", ""), b.replace("TEC_", "").replace("VET_", ""),
                mt["acerto_uniao"], mt["complementaridade"], mt["n_dezenas"]]
        for j, v in enumerate(vals, 1):
            c = ws.cell(r, j, v); c.font = FN; c.alignment = CT if j > 2 else LT; c.border = BD
        ws.cell(r, 4).fill = VERDE if mt["complementaridade"] > 1.0 else CINZA
        r += 1
    _w(ws, "ABCDE", [22, 22, 12, 16, 9])


def aba_comunidades(wb, ctx):
    coms = ctx.get("comunidades")
    if not coms:
        return
    ws = wb.create_sheet("COMUNIDADES")
    r = _tit(ws, "👥 COMUNIDADES DE TÉCNICAS — grupos que trabalham juntos", 3,
             sub="famílias de técnicas com alta sinergia mútua, detectadas no grafo.")
    _cab(ws, ["comunidade", "nº técnicas", "técnicas"], r); r += 1
    for i, com in enumerate(coms, 1):
        vals = [f"#{i}", len(com), ", ".join(t.replace("TEC_", "").replace("VET_", "").replace("GER_", "")
                                             for t in com)]
        for j, v in enumerate(vals, 1):
            c = ws.cell(r, j, v); c.font = FN; c.alignment = CT if j != 3 else LT; c.border = BD
        ws.cell(r, 1).fill = OURO
        r += 1
    _w(ws, "ABC", [12, 12, 80])
