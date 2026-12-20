# -*- coding: utf-8 -*-
"""
abas_dna.py — abas de auditoria do sistema DNA (escopo do Doug)
================================================================
Gera, com EVIDÊNCIA, as abas:
  DNA            — o DNA do concurso alvo (todas as características ricas)
  MICROPERIODOS  — concursos geneticamente semelhantes + distância
  ESPECIALISTAS  — quais técnicas foram especialistas NAQUELE contexto (prova)
  FUNIL_DECISAO  — 60 -> ... -> 6, quem eliminou cada dezena e por quê
  CONTRIBUICAO   — de quais fontes veio cada dezena candidata
  PROVA_DNA      — DNA-contexto vs média global (walk-forward + teste t)

Nada de algoritmo novo de seleção: usa MotorDNA (orquestra fontes existentes).
"""
import numpy as np
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

AZUL = PatternFill("solid", fgColor="1F4E79")
OURO = PatternFill("solid", fgColor="FFD966")
VERDE = PatternFill("solid", fgColor="C6EFCE")
VERM = PatternFill("solid", fgColor="F4CCCC")
LARANJA = PatternFill("solid", fgColor="FCE4D6")
CINZA = PatternFill("solid", fgColor="EDEDED")
FW = Font(name="Arial", color="FFFFFF", bold=True, size=11)
FB = Font(name="Arial", bold=True)
FN = Font(name="Arial", size=10)
FI = Font(name="Arial", italic=True, size=9, color="666666")
CT = Alignment(horizontal="center", vertical="center", wrap_text=True)
LT = Alignment(horizontal="left", vertical="center", wrap_text=True)
BD = Border(*(Side(style="thin", color="BBBBBB"),)*4)


def _tit(ws, txt, n, sub=None):
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=n)
    a = ws.cell(1, 1, txt); a.fill = AZUL; a.font = Font(name="Arial", color="FFFFFF", bold=True, size=13); a.alignment = CT
    ws.row_dimensions[1].height = 24
    if sub:
        ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=n)
        b = ws.cell(2, 1, sub); b.font = FI; b.alignment = LT
        return 4
    return 3


def _cab(ws, hs, row):
    for j, h in enumerate(hs, 1):
        c = ws.cell(row, j, h); c.fill = AZUL; c.font = FW; c.alignment = CT; c.border = BD


def aba_dna(wb, m, alvo):
    ws = wb.create_sheet("DNA")
    r = _tit(ws, f"🧬 DNA — assinatura genética do contexto (alvo {alvo})", 4,
             sub="características ricas do concurso mais recente. É o CONTEXTO usado "
                 "para achar microperíodos — não seleciona dezenas.")
    base = m.concs[-1]
    d = m.dna_de(m.reais[base])
    _cab(ws, ["característica", "valor", "média histórica", "leitura"], r); r += 1
    Mall = np.array([m.dna[c] for c in m.concs])
    from motor_dna import DNA_LABELS
    med = Mall.mean(0)
    for i, k in enumerate(DNA_LABELS):
        v = d[k]; mh = round(float(med[i]), 2)
        leitura = "acima" if v > mh*1.1 else "abaixo" if v < mh*0.9 else "típico"
        vals = [k, v, mh, leitura]
        for j, x in enumerate(vals, 1):
            c = ws.cell(r, j, x); c.font = FN; c.alignment = CT if j != 4 else LT; c.border = BD
        ws.cell(r, 4).fill = LARANJA if leitura != "típico" else VERDE
        r += 1
    for col, w in zip("ABCD", [18, 12, 16, 14]):
        ws.column_dimensions[col].width = w


def aba_microperiodos(wb, m, alvo, K=25):
    ws = wb.create_sheet("MICROPERIODOS")
    r = _tit(ws, f"🔬 MICROPERÍODOS — concursos geneticamente semelhantes ao {alvo}", 5,
             sub="os K concursos do passado com DNA mais próximo (walk-forward). "
                 "Formam o 'microperíodo' de onde tiramos as técnicas especialistas.")
    micro = m.microperiodo(alvo, K)
    _cab(ws, ["#", "concurso", "distância DNA", "dezenas sorteadas", "soma"], r); r += 1
    for i, (c, dist) in enumerate(micro, 1):
        nums = m.reais.get(c, [])
        vals = [i, c, dist, " ".join(f"{n:02d}" for n in nums), sum(nums)]
        for j, x in enumerate(vals, 1):
            cc = ws.cell(r, j, x); cc.font = FN; cc.alignment = CT if j != 4 else LT; cc.border = BD
        r += 1
    for col, w in zip("ABCDE", [6, 12, 14, 26, 8]):
        ws.column_dimensions[col].width = w


def aba_especialistas(wb, m, alvo, K=25):
    ws = wb.create_sheet("ESPECIALISTAS")
    r = _tit(ws, f"🎯 ESPECIALISTAS — técnicas que dominaram este contexto", 6,
             sub="desempenho de CADA fonte NO microperíodo vs média global. "
                 "Prova qual técnica é especialista neste tipo de concurso.")
    micro = [c for c, _ in m.microperiodo(alvo, K)]
    esp = m.especialistas(micro)
    mg = m.media_global()
    _cab(ws, ["rank", "fonte", "média no micro /6", "n", "média global /6",
              "ganho contextual"], r); r += 1
    for i, f in enumerate(list(esp)[:25], 1):
        gctx = round(esp[f]["media"] - mg.get(f, 0.6), 3)
        vals = [i, f, esp[f]["media"], esp[f]["n"], round(mg.get(f, 0), 3), f"{gctx:+.3f}"]
        for j, x in enumerate(vals, 1):
            c = ws.cell(r, j, x); c.font = FN; c.alignment = CT if j != 2 else LT; c.border = BD
        if i <= 8:
            ws.cell(r, 2).fill = OURO
        ws.cell(r, 6).fill = VERDE if gctx > 0 else VERM
        r += 1
    for col, w in zip("ABCDEF", [6, 28, 16, 6, 16, 16]):
        ws.column_dimensions[col].width = w


def aba_funil(wb, m, alvo, K=25, top=8):
    ws = wb.create_sheet("FUNIL_DECISAO")
    r = _tit(ws, f"🌀 FUNIL — de 60 até as candidatas (alvo {alvo})", 5,
             sub="a UNIÃO das técnicas especialistas forma o campo; as demais dezenas "
                 "vão sendo eliminadas por falta de aval das especialistas do contexto.")
    grupo, contrib, micro, esp, pesos = m.grupo_por_dna(alvo, K, top)
    # votos ponderados por dezena
    votos = {}
    for d, fs in contrib.items():
        votos[d] = sum(pesos.get(f, 0) for f in fs)
    ranked = sorted(range(1, 61), key=lambda d: -votos.get(d, 0))
    _cab(ws, ["etapa", "dezenas mantidas", "qtd", "corte", "critério"], r); r += 1
    etapas = [60, 52, 46, 38, 31, 22, 14, 9, 6]
    for e in etapas:
        mantidas = sorted(ranked[:e])
        vals = [f"TOP{e}", " ".join(f"{n:02d}" for n in mantidas), e,
                "—" if e == 60 else f"cortou {etapas[etapas.index(e)-1]-e}",
                "voto ponderado das especialistas do microperíodo"]
        for j, x in enumerate(vals, 1):
            c = ws.cell(r, j, x); c.font = FN; c.alignment = CT if j != 2 else LT; c.border = BD
        if e == 6:
            for j in range(1, 6):
                ws.cell(r, j).fill = OURO
        elif e == 30 or e == 31:
            for j in range(1, 6):
                ws.cell(r, j).fill = VERDE
        r += 1
    for col, w in zip("ABCDE", [8, 44, 6, 12, 30]):
        ws.column_dimensions[col].width = w


def aba_eliminadas(wb, m, alvo, K=25, top=8):
    ws = wb.create_sheet("ELIMINADAS")
    r = _tit(ws, "🗑️ ELIMINADAS — quem saiu e por quê", 4,
             sub="dezenas que nenhuma especialista do contexto avalizou (voto baixo).")
    grupo, contrib, micro, esp, pesos = m.grupo_por_dna(alvo, K, top)
    votos = {}
    for d, fs in contrib.items():
        votos[d] = sum(pesos.get(f, 0) for f in fs)
    _cab(ws, ["dezena", "voto ponderado", "nº especialistas", "motivo"], r); r += 1
    for d in range(1, 61):
        v = votos.get(d, 0); n = len(contrib.get(d, []))
        if v < 0.02:
            motivo = ("nenhuma especialista apontou" if n == 0
                      else "aval fraco de poucas especialistas")
            vals = [d, round(v, 4), n, motivo]
            for j, x in enumerate(vals, 1):
                c = ws.cell(r, j, x); c.font = FN; c.alignment = CT if j != 4 else LT; c.border = BD
            ws.cell(r, 1).fill = VERM
            r += 1
    for col, w in zip("ABCD", [10, 16, 16, 34]):
        ws.column_dimensions[col].width = w


def aba_contribuicao(wb, m, alvo, K=25, top=8):
    ws = wb.create_sheet("CONTRIBUICAO")
    r = _tit(ws, "🧩 CONTRIBUIÇÃO — de qual técnica veio cada dezena candidata", 4,
             sub="rastro completo: para cada dezena do campo, quais especialistas a "
                 "apontaram e com que peso.")
    grupo, contrib, micro, esp, pesos = m.grupo_por_dna(alvo, K, top)
    votos = {d: sum(pesos.get(f, 0) for f in fs) for d, fs in contrib.items()}
    _cab(ws, ["dezena", "voto", "técnicas que apontaram (peso)", "nº"], r); r += 1
    for d in sorted(contrib, key=lambda x: -votos[x]):
        fs = contrib[d]
        txt = ", ".join(f"{f}({pesos.get(f,0):.2f})" for f in fs)
        vals = [d, round(votos[d], 4), txt, len(fs)]
        for j, x in enumerate(vals, 1):
            c = ws.cell(r, j, x); c.font = FN; c.alignment = CT if j != 3 else LT; c.border = BD
        ws.cell(r, 1).fill = OURO if votos[d] > 0.15 else VERDE
        r += 1
    for col, w in zip("ABCD", [10, 10, 60, 6]):
        ws.column_dimensions[col].width = w


def aba_prova_dna(wb, m, K=25, n_teste=400):
    ws = wb.create_sheet("PROVA_DNA")
    r = _tit(ws, "📊 PROVA — DNA-contexto vs média global (walk-forward)", 5,
             sub="evidência estatística de que escolher a técnica pelo microperíodo "
                 "supera usar a melhor técnica fixa do histórico inteiro.")
    concs = m.concs
    mg = m.media_global()
    melhor_global = max(mg, key=mg.get)
    ult = concs[-n_teste:]
    ac_dna, ac_glb, linhas = [], [], []
    for alvo in ult:
        micro = [c for c, _ in m.microperiodo(alvo, K)]
        if len(micro) < 10:
            continue
        esp = m.especialistas(micro)
        if not esp:
            continue
        top_esp = list(esp)[0]
        a = len(m.picks[top_esp].get(alvo, set()) & set(m.reais.get(alvo, []))) \
            if alvo in m.picks.get(top_esp, {}) else None
        b = len(m.picks[melhor_global].get(alvo, set()) & set(m.reais.get(alvo, []))) \
            if alvo in m.picks.get(melhor_global, {}) else None
        if a is None or b is None:
            continue
        ac_dna.append(a); ac_glb.append(b)
        linhas.append((alvo, top_esp, a, b))
    _cab(ws, ["concurso", "especialista escolhida (DNA)", "acertos DNA",
              f"acertos {melhor_global}", "vencedor"], r); r += 1
    for alvo, tec, a, b in linhas[-60:][::-1]:
        ven = "DNA" if a > b else ("global" if b > a else "empate")
        vals = [alvo, tec, a, b, ven]
        for j, x in enumerate(vals, 1):
            c = ws.cell(r, j, x); c.font = FN; c.alignment = CT if j != 2 else LT; c.border = BD
        if a > b:
            ws.cell(r, 3).fill = VERDE
        elif b > a:
            ws.cell(r, 4).fill = VERM
        r += 1
    # resumo estatístico
    r += 1
    a = np.array(ac_dna, dtype=float); b = np.array(ac_glb, dtype=float)
    n = len(a)
    dif = a - b
    t = float(dif.mean()/(dif.std()/np.sqrt(n))) if dif.std() > 0 else 0
    resumo = [
        ("concursos testados", n),
        ("média DNA-contexto /6", round(float(a.mean()), 4)),
        (f"média {melhor_global} (global) /6", round(float(b.mean()), 4)),
        ("baseline aleatório /6", 0.6),
        ("ganho DNA", f"{float(a.mean()-b.mean()):+.4f}"),
        ("teste t pareado", f"t={t:.2f} ({'significativo' if abs(t) > 1.96 else 'tendência'})"),
    ]
    for k, v in resumo:
        ws.cell(r, 1, k).font = FB
        ws.cell(r, 2, v).font = FN
        r += 1
    for col, w in zip("ABCDE", [12, 28, 14, 18, 12]):
        ws.column_dimensions[col].width = w
