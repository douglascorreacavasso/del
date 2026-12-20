# -*- coding: utf-8 -*-
"""
abas_pipeline.py — as abas do CHUTE_FINAL.xlsx produzidas pelo pipeline único
==============================================================================
Todas as abas do escopo, alimentadas pelo RASTRO do fluxo (não recalculam nada;
apenas expõem o que cada etapa do pipeline decidiu). Reprodução total.

Abas: CHUTE_FINAL, DNA, MICROPERIODOS, ESPECIALISTAS, TOP60..TOP6,
FUNIL_DECISAO, ELIMINADAS, CONTRIBUICAO, PESOS, OTIMIZADOR_JANELA, ILP,
FECHAMENTO, APRENDIZADO, RASTRO, DECISAO_COMPLETA, REPRODUCAO.
"""
import numpy as np
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

AZUL = PatternFill("solid", fgColor="1F4E79"); OURO = PatternFill("solid", fgColor="FFD966")
VERDE = PatternFill("solid", fgColor="C6EFCE"); VERM = PatternFill("solid", fgColor="F4CCCC")
LARANJA = PatternFill("solid", fgColor="FCE4D6"); CINZA = PatternFill("solid", fgColor="EDEDED")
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


def _w(ws, cols, larguras):
    for c, w in zip(cols, larguras):
        ws.column_dimensions[c].width = w


def montar_workbook(ctx, rastro):
    wb = Workbook(); wb.remove(wb.active)
    _aba_chute_final(wb, ctx)
    _aba_todos_chutes_pipe(wb, ctx)
    _aba_dna(wb, ctx)
    _aba_microperiodos(wb, ctx)
    _aba_especialistas(wb, ctx)
    _abas_tops(wb, ctx)
    _aba_funil(wb, ctx)
    _aba_eliminadas(wb, ctx)
    _aba_contribuicao(wb, ctx)
    _aba_pesos(wb, ctx)
    _aba_otimizador(wb, ctx)
    _aba_janelas(wb, ctx)
    _aba_ilp(wb, ctx)
    _aba_compara_refinadores(wb, ctx)
    _aba_contrib_marginal(wb, ctx)
    _aba_inventario(wb, ctx)
    _aba_fechamento(wb, ctx)
    _aba_decisao_completa(wb, ctx, rastro)
    _aba_rastro(wb, rastro)
    _aba_reproducao(wb, ctx)
    # abas do Laboratório de Fusão (o que faltava para o Doug VER)
    try:
        from abas_fusao import aba_fusoes, aba_complementaridade
        labf = ctx.get("lab_fusao")
        alvo = ctx["alvo"]
        if labf:
            res2 = aba_fusoes(wb, labf, alvo, k=2, nome="FUSOES_CAMADA2", top=25)
            aba_fusoes(wb, labf, alvo, k=3, nome="FUSOES_CAMADA3", top=20)
            micro = [c for c, _ in labf.m.microperiodo(alvo, 40)]
            aba_complementaridade(wb, labf, alvo, res2, micro)
    except Exception as e:
        import logging
        logging.getLogger("abas_pipeline").warning(f"abas fusão: {e}")
    # abas da rede de técnicas guiada por DNA (equipe, grafo, comunidades)
    try:
        from abas_descobridor import aba_equipe_dna, aba_grafo, aba_comunidades, aba_papeis_dna_tecnicas, aba_dna_fusao
        aba_equipe_dna(wb, ctx)
        aba_grafo(wb, ctx)
        aba_comunidades(wb, ctx)
        aba_papeis_dna_tecnicas(wb, ctx)
        aba_dna_fusao(wb, ctx)
    except Exception as e:
        import logging
        logging.getLogger("abas_pipeline").warning(f"abas descobridor: {e}")
    return wb


def _aba_todos_chutes_pipe(wb, ctx):
    """TODOS_CHUTES logo após o CHUTE_FINAL — visão global das fontes."""
    ws = wb.create_sheet("TODOS_CHUTES")
    m = ctx["motor"]; alvo = ctx["alvo"]
    fontes = sorted(m.picks.keys())
    r = _tit(ws, f"📋 TODOS OS CHUTES — {len(fontes)} fontes para o {alvo}", 8,
             sub="o palpite de cada técnica/vetor/gerador num lugar só (visão global).")
    _cab(ws, ["fonte", "conc.", "d1", "d2", "d3", "d4", "d5", "d6"], r); r += 1
    ultimo = m.concs[-1]
    for f in fontes:
        pk = m.picks[f]
        c_uso = alvo if alvo in pk else (ultimo if ultimo in pk else None)
        if c_uso is None:
            continue
        ws.cell(r, 1, f).font = FN; ws.cell(r, 1).alignment = LT; ws.cell(r, 1).border = BD
        ws.cell(r, 2, c_uso).font = FI; ws.cell(r, 2).alignment = CT
        for j, d in enumerate(sorted(pk[c_uso])[:6], 3):
            c = ws.cell(r, j, int(d)); c.font = FN; c.alignment = CT; c.border = BD
        r += 1
    _w(ws, "ABCDEFGH", [26, 7, 5, 5, 5, 5, 5, 5])


def _aba_chute_final(wb, ctx):
    ws = wb.create_sheet("CHUTE_FINAL")
    r = _tit(ws, f"🎯 CHUTE FINAL — alvo {ctx['alvo']}", 8,
             sub="produzido pelo pipeline único (DNA→microperíodos→especialistas→"
                 "pesos→funil→refino). Veja as abas para a decisão completa.")
    _cab(ws, ["linha", "d1", "d2", "d3", "d4", "d5", "d6", "origem"], r); r += 1
    cores = [OURO, PatternFill("solid", fgColor="7EC8E3"), VERDE]
    for i, (nome, nums) in enumerate(ctx["linhas"]):
        ws.cell(r, 1, nome).font = FB
        for j, n in enumerate(nums[:6], 2):
            c = ws.cell(r, j, int(n)); c.fill = cores[i % 3]
            c.font = Font(name="Arial", bold=True, size=13); c.alignment = CT; c.border = BD
        ws.cell(r, 8, "voto contextual" if i == 0 else "par campeão").font = FN
        r += 1
    _w(ws, "ABCDEFGH", [26, 5, 5, 5, 5, 5, 5, 20])


def _aba_dna(wb, ctx):
    ws = wb.create_sheet("DNA")
    r = _tit(ws, f"🧬 DNA — contexto do concurso {ctx['alvo']}", 2,
             sub="assinatura genética (contexto, não previsão de dezenas).")
    _cab(ws, ["característica", "valor"], r); r += 1
    for k, v in ctx["dna_alvo"].items():
        ws.cell(r, 1, k).font = FN; ws.cell(r, 1).border = BD
        c = ws.cell(r, 2, v); c.font = FN; c.alignment = CT; c.border = BD
        r += 1
    _w(ws, "AB", [22, 14])


def _aba_microperiodos(wb, ctx):
    ws = wb.create_sheet("MICROPERIODOS")
    r = _tit(ws, f"🔬 MICROPERÍODOS semelhantes ao alvo {ctx['alvo']}", 4,
             sub="concursos do passado com DNA mais próximo (walk-forward).")
    _cab(ws, ["#", "concurso", "distância DNA", "dezenas"], r); r += 1
    m = ctx["motor"]
    for i, (c, d) in enumerate(ctx["micro"], 1):
        nums = m.reais.get(c, [])
        vals = [i, c, d, " ".join(f"{n:02d}" for n in nums)]
        for j, x in enumerate(vals, 1):
            cc = ws.cell(r, j, x); cc.font = FN; cc.alignment = CT if j != 4 else LT; cc.border = BD
        r += 1
    _w(ws, "ABCD", [6, 12, 14, 28])


def _aba_especialistas(wb, ctx):
    ws = wb.create_sheet("ESPECIALISTAS")
    r = _tit(ws, "🎯 ESPECIALISTAS do contexto (prova por microperíodo)", 6,
             sub="desempenho de cada fonte NO microperíodo vs média global. Ganho>0 = "
                 "especialista neste DNA. É isso que define o peso.")
    _cab(ws, ["rank", "fonte", "média micro /6", "n", "média global /6", "ganho"], r); r += 1
    for i, (f, d) in enumerate(ctx["esp_rastro"].items(), 1):
        vals = [i, f, d["micro"], d["n"], d["global"], f"{d['ganho']:+.3f}"]
        for j, x in enumerate(vals, 1):
            c = ws.cell(r, j, x); c.font = FN; c.alignment = CT if j != 2 else LT; c.border = BD
        if f in ctx["pesos"]:
            ws.cell(r, 2).fill = OURO
        ws.cell(r, 6).fill = VERDE if d["ganho"] > 0 else VERM
        r += 1
    _w(ws, "ABCDEF", [6, 28, 15, 6, 15, 12])


def _abas_tops(wb, ctx):
    for e in [60, 50, 40, 30, 20, 10, 6]:
        ws = wb.create_sheet(f"TOP{e}")
        r = _tit(ws, f"🏅 TOP{e} — fotografia do funil", 6,
                 sub="posição, voto, técnicas que apontaram (rastro completo).")
        _cab(ws, ["rank", "dezena", "voto", "nº técnicas", "técnicas", "no TOP6?"], r); r += 1
        dz = ctx["funil"][e]
        votos = ctx["votos"]; contrib = ctx["contrib"]; top6 = set(ctx["funil"][6])
        for rank, d in enumerate(sorted(dz, key=lambda x: -votos.get(x, 0)), 1):
            fs = contrib.get(d, [])
            vals = [rank, d, round(votos.get(d, 0), 4), len(fs),
                    ", ".join(f.replace("TEC_", "").replace("VET_", "").replace("GER_", "")
                              for f in fs[:6]), "SIM" if d in top6 else ""]
            for j, x in enumerate(vals, 1):
                c = ws.cell(r, j, x); c.font = FN; c.alignment = CT if j != 5 else LT; c.border = BD
            if d in top6:
                ws.cell(r, 2).fill = OURO
            r += 1
        _w(ws, "ABCDEF", [6, 8, 10, 10, 44, 9])


def _aba_funil(wb, ctx):
    ws = wb.create_sheet("FUNIL_DECISAO")
    r = _tit(ws, "🌀 FUNIL — evolução 60→6 (cada etapa registrada)", 4,
             sub="quais permaneceram, quantas cortou e o critério (voto ponderado das "
                 "especialistas do microperíodo).")
    _cab(ws, ["etapa", "qtd", "cortou", "dezenas mantidas"], r); r += 1
    etapas = [60, 50, 40, 30, 20, 10, 6]
    for idx, e in enumerate(etapas):
        cortou = "—" if idx == 0 else f"{etapas[idx-1]-e}"
        vals = [f"TOP{e}", e, cortou, " ".join(f"{n:02d}" for n in ctx["funil"][e])]
        for j, x in enumerate(vals, 1):
            c = ws.cell(r, j, x); c.font = FN; c.alignment = CT if j != 4 else LT; c.border = BD
        if e == 6:
            for j in range(1, 5):
                ws.cell(r, j).fill = OURO
        elif e == 30:
            for j in range(1, 5):
                ws.cell(r, j).fill = VERDE
        r += 1
    _w(ws, "ABCD", [8, 6, 8, 60])


def _aba_eliminadas(wb, ctx):
    ws = wb.create_sheet("ELIMINADAS")
    r = _tit(ws, "🗑️ ELIMINADAS — quem saiu em cada etapa e por quê", 4,
             sub="por etapa do funil: dezenas cortadas e o motivo (voto insuficiente).")
    _cab(ws, ["etapa", "dezenas eliminadas", "qtd", "motivo"], r); r += 1
    votos = ctx["votos"]
    for e in [50, 40, 30, 20, 10, 6]:
        elim = ctx["elim"][e]
        vals = [f"→TOP{e}", " ".join(f"{n:02d}" for n in elim), len(elim),
                "voto ponderado abaixo do corte no contexto atual"]
        for j, x in enumerate(vals, 1):
            c = ws.cell(r, j, x); c.font = FN; c.alignment = CT if j != 4 else LT; c.border = BD
        r += 1
    _w(ws, "ABCD", [8, 44, 6, 40])


def _aba_contribuicao(wb, ctx):
    ws = wb.create_sheet("CONTRIBUICAO")
    r = _tit(ws, "🧩 CONTRIBUIÇÃO — de qual técnica veio cada dezena", 4,
             sub="rastro por dezena: técnicas que apontaram e voto acumulado.")
    _cab(ws, ["dezena", "voto", "nº", "técnicas que apontaram"], r); r += 1
    votos = ctx["votos"]; contrib = ctx["contrib"]
    for d in sorted(contrib, key=lambda x: -votos.get(x, 0)):
        fs = contrib[d]
        vals = [d, round(votos.get(d, 0), 4), len(fs), ", ".join(fs)]
        for j, x in enumerate(vals, 1):
            c = ws.cell(r, j, x); c.font = FN; c.alignment = CT if j != 4 else LT; c.border = BD
        ws.cell(r, 1).fill = OURO if d in set(ctx["funil"][6]) else CINZA
        r += 1
    _w(ws, "ABCD", [8, 10, 6, 70])


def _aba_pesos(wb, ctx):
    ws = wb.create_sheet("PESOS")
    r = _tit(ws, "⚖️ PESOS DINÂMICOS — por que cada técnica ganhou/perdeu peso", 3,
             sub="peso contextual (não média global). Motivo explícito por fonte.")
    _cab(ws, ["fonte", "peso", "motivo"], r); r += 1
    pesos = ctx["pesos"]; motivos = ctx["motivo_peso"]
    for f in sorted(motivos, key=lambda x: -pesos.get(x, 0)):
        vals = [f, round(pesos.get(f, 0), 4), motivos[f]]
        for j, x in enumerate(vals, 1):
            c = ws.cell(r, j, x); c.font = FN; c.alignment = CT if j != 3 else LT; c.border = BD
        ws.cell(r, 2).fill = VERDE if pesos.get(f, 0) > 0 else VERM
        r += 1
    _w(ws, "ABC", [28, 10, 50])


def _aba_otimizador(wb, ctx):
    ws = wb.create_sheet("OTIMIZADOR_JANELA")
    r = _tit(ws, "🔭 OTIMIZADOR DE JANELA (refina K no fluxo)", 3,
             sub="qual tamanho de microperíodo dá melhor acerto da especialista.")
    j = ctx["janela"]
    _cab(ws, ["janela K", "acerto médio /6", "escolhida?"], r); r += 1
    for K, sc in sorted(j.get("scores", {}).items()):
        vals = [K, sc, "★" if K == j["K"] else ""]
        for c, x in enumerate(vals, 1):
            cc = ws.cell(r, c, x); cc.font = FN; cc.alignment = CT; cc.border = BD
        if K == j["K"]:
            for c in range(1, 4):
                ws.cell(r, c).fill = OURO
        r += 1
    r += 1
    ws.cell(r, 1, j.get("leitura", "")).font = FI
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=3)
    _w(ws, "ABC", [12, 16, 12])


def _aba_janelas(wb, ctx):
    ws = wb.create_sheet("JANELAS")
    r = _tit(ws, "🔭 JANELAS — otimizador parametrizável (config JSON)", 3,
             sub="acerto médio por janela testada. A janela é uma variável aprendida.")
    j = ctx["janela"]
    _cab(ws, ["janela", "acerto médio /6", "melhor?"], r); r += 1
    for J, sc in sorted(j.get("scores", {}).items()):
        vals = [J, sc, "★" if J == j.get("melhor") else ""]
        for c, x in enumerate(vals, 1):
            cc = ws.cell(r, c, x); cc.font = FN; cc.alignment = CT; cc.border = BD
        if J == j.get("melhor"):
            for c in range(1, 4):
                ws.cell(r, c).fill = OURO
        r += 1
    _w(ws, "ABC", [12, 16, 10])


def _aba_compara_refinadores(wb, ctx):
    ws = wb.create_sheet("COMPARA_REFINADORES")
    r = _tit(ws, "⚔️ GREEDY vs ILP — comparação automática (coexistem)", 2,
             sub="os dois refinadores rodam juntos; o sistema registra tudo p/ aprender.")
    comp = ctx.get("comp_ref", {})
    g = comp.get("greedy", {}); i = comp.get("ilp", {})
    linhas = [
        ("método greedy — saída", " ".join(f"{n:02d}" for n in g.get("saida", []))),
        ("método ILP — saída", " ".join(f"{n:02d}" for n in i.get("saida", []))),
        ("concordância (dezenas)", comp.get("concordancia", "")),
        ("diferença", " ".join(f"{n:02d}" for n in comp.get("diferenca_dezenas", []))),
        ("ganho ILP sobre greedy", comp.get("ganho_ilp_sobre_greedy", "")),
        ("vencedor", comp.get("vencedor", "")),
        ("tempo greedy (ms)", g.get("tempo_ms", "")),
        ("tempo ILP (ms)", i.get("tempo_ms", "")),
        ("status ILP", i.get("status", "")),
    ]
    for k, v in linhas:
        ws.cell(r, 1, k).font = FB
        c = ws.cell(r, 2, v); c.font = FN; c.alignment = LT
        r += 1
    _w(ws, "AB", [26, 70])


def _aba_contrib_marginal(wb, ctx):
    ws = wb.create_sheet("CONTRIB_MARGINAL")
    r = _tit(ws, "💎 CONTRIBUIÇÃO MARGINAL — exclusividade de cada fonte", 2,
             sub="mede quanto cada fonte contribui de forma ÚNICA (não só quantos acertou). "
                 "Entra no cálculo dos pesos.")
    _cab(ws, ["fonte", "contribuição exclusiva"], r); r += 1
    for f, v in ctx.get("marginal", {}).items():
        ws.cell(r, 1, f).font = FN; ws.cell(r, 1).border = BD
        c = ws.cell(r, 2, v); c.font = FN; c.alignment = CT; c.border = BD
        ws.cell(r, 2).fill = VERDE if v > 0.3 else CINZA
        r += 1
    _w(ws, "AB", [28, 22])


def _aba_inventario(wb, ctx):
    ws = wb.create_sheet("INVENTARIO_FONTES")
    r = _tit(ws, "📋 INVENTÁRIO — todas as fontes descobertas (automático)", 7,
             sub="nada contado à mão: nome, tipo, arquivo, intervalo, qtd, atualização, situação.")
    _cab(ws, ["nome", "tipo", "arquivo", "intervalo", "n concursos",
              "atualização", "situação"], r); r += 1
    for it in ctx.get("inventario", []):
        vals = [it["nome"], it["tipo"], it["arquivo"], it["intervalo"],
                it["n_concursos"], it["ultima_atualizacao"], it["situacao"]]
        for j, x in enumerate(vals, 1):
            c = ws.cell(r, j, x); c.font = FN; c.alignment = CT if j != 1 else LT; c.border = BD
        ws.cell(r, 7).fill = VERDE if it["situacao"] == "ativa" else LARANJA
        r += 1
    _w(ws, "ABCDEFG", [26, 16, 22, 14, 12, 16, 12])


def _aba_ilp(wb, ctx):
    ws = wb.create_sheet("ILP")
    r = _tit(ws, "🧮 ILP — refinador de grupo reduzido (NÃO decide sozinho)", 2,
             sub="entra DEPOIS do funil, só refina. Nunca substitui o processo.")
    ilp = ctx["ilp"]
    ws.cell(r, 1, "critério").font = FB; ws.cell(r, 2, ilp["criterio"]).font = FN; r += 1
    ws.cell(r, 1, "entrada (funil)").font = FB
    ws.cell(r, 2, " ".join(f"{n:02d}" for n in ilp["entrada"])).font = FN; r += 1
    ws.cell(r, 1, "grupo refinado").font = FB
    c = ws.cell(r, 2, " ".join(f"{n:02d}" for n in ilp["grupo_refinado"])); c.font = FB
    c.fill = VERDE; r += 1
    _w(ws, "AB", [18, 60])


def _aba_fechamento(wb, ctx):
    ws = wb.create_sheet("FECHAMENTO")
    r = _tit(ws, "🎟️ FECHAMENTO — cartelas sobre o TOP30 (complementar)", 7,
             sub="cartelas de 6 cobrindo as dezenas de maior voto. Aplicável quando "
                 "você quer jogar múltiplas linhas.")
    _cab(ws, ["cartela", "d1", "d2", "d3", "d4", "d5", "d6"], r); r += 1
    for i, cart in enumerate(ctx["fechamento"], 1):
        ws.cell(r, 1, f"#{i}").font = FB
        for j, n in enumerate(cart[:6], 2):
            c = ws.cell(r, j, int(n)); c.font = FN; c.alignment = CT; c.border = BD
        r += 1
    _w(ws, "ABCDEFG", [10, 6, 6, 6, 6, 6, 6])


def _aba_decisao_completa(wb, ctx, rastro):
    ws = wb.create_sheet("DECISAO_COMPLETA")
    r = _tit(ws, "📖 DECISÃO COMPLETA — a história do fluxo, etapa por etapa", 3,
             sub="narrativa auditável: cada passo do pipeline e o que decidiu.")
    _cab(ws, ["passo", "etapa", "o que decidiu"], r); r += 1
    for e in rastro.etapas:
        vals = [e["passo"], e["nome"], e["detalhe"]]
        for j, x in enumerate(vals, 1):
            c = ws.cell(r, j, x); c.font = FN; c.alignment = CT if j != 3 else LT; c.border = BD
        r += 1
    _w(ws, "ABC", [8, 20, 66])


def _aba_rastro(wb, rastro):
    ws = wb.create_sheet("RASTRO")
    r = _tit(ws, "🔍 RASTRO — tempos e dados de cada etapa", 3,
             sub="para reprodução técnica exata do pipeline.")
    _cab(ws, ["passo", "etapa", "t(s)"], r); r += 1
    for e in rastro.etapas:
        for j, x in enumerate([e["passo"], e["nome"], e["t"]], 1):
            c = ws.cell(r, j, x); c.font = FN; c.alignment = CT; c.border = BD
        r += 1
    _w(ws, "ABC", [8, 22, 10])


def _aba_reproducao(wb, ctx):
    ws = wb.create_sheet("REPRODUCAO")
    r = _tit(ws, f"♻️ REPRODUÇÃO — como reproduzir a decisão do alvo {ctx['alvo']}", 2,
             sub="sequência exata para reproduzir: DNA→micro→especialistas→pesos→funil.")
    passos = [
        ("1. DNA do contexto", str(ctx["dna_alvo"])),
        ("2. Microperíodo (concursos)", ", ".join(str(c) for c, _ in ctx["micro"])),
        ("3. Especialistas (top)", ", ".join(list(ctx["esp_rastro"])[:8])),
        ("4. Pesos", str(ctx["pesos"])),
        ("5. TOP30", " ".join(f"{n:02d}" for n in ctx["funil"][30])),
        ("6. TOP6 final", " ".join(f"{n:02d}" for n in ctx["funil"][6])),
        ("7. Janela usada", f"K={ctx['janela']['K']}"),
    ]
    for k, v in passos:
        ws.cell(r, 1, k).font = FB; ws.cell(r, 1).alignment = LT
        c = ws.cell(r, 2, v); c.font = FN; c.alignment = LT
        r += 1
    _w(ws, "AB", [26, 90])
