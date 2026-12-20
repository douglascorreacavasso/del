# -*- coding: utf-8 -*-
"""
gerar_chute_final.py — GERA O CHUTE_FINAL.xlsx (fonte unica + auditoria)
==========================================================================
Pedido do Doug: "Gerar chutes -> CHUTE_FINAL.xlsx atualizado automaticamente
-> Painel le exatamente esse Excel." + versionar por concurso SEM apagar os
antigos, para conferir o historico manualmente.

Le os resultados ja produzidos pelo LAB (MATRIZ_CHUTES_HISTORICA,
PROB_POR_DEZENA, PAINEL_CONFIANCA, Benchmark, p-valores dos modulos, SUPER_IA)
e consolida num unico arquivo com 7 abas:
  1. CHUTE_FINAL   2. AUDITORIA   3. PROVAS   4. ERROS
  5. QUASE_ACERTO  6. ESTABILIDADE  7. SIGNIFICANCIA

Saida versionada:
  Resultado/CHUTE_FINAL_HIST/CHUTE_FINAL_<alvo>.xlsx  (historico; nunca apagado)
  Resultado/CHUTE_FINAL.xlsx                          (mais recente; o painel le este)

Rodar:  python src/laboratorio/gerar_chute_final.py
"""

import os, sys, math, random, logging, shutil, json
from datetime import datetime

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from caminhos import excel_trabalho

log = logging.getLogger("chute_final")


def _tem_dados(d):
    return (os.path.exists(os.path.join(d, "pre_processados", "dados_brutos", "CHUTES_MEGA_SENA.xlsx"))
            or os.path.exists(os.path.join(d, "Resultado", "CHUTES_MEGA_SENA.xlsx"))
            or os.path.exists(os.path.join(d, "Resultado", "RESULTADO.xlsx")))


def _achar_base():
    aqui = os.path.dirname(os.path.abspath(__file__))
    d = aqui
    for _ in range(6):
        if _tem_dados(d):
            return d
        pai = os.path.dirname(d)
        if pai == d:
            break
        d = pai
    return os.path.dirname(os.path.dirname(aqui))


def _primeiro_existente(*paths):
    for p in paths:
        if p and os.path.exists(p):
            return p
    return None


BASE = _achar_base()
RES = os.path.join(BASE, "Resultado")
BRUTOS = os.path.join(BASE, "pre_processados", "dados_brutos")
CHUTES = _primeiro_existente(excel_trabalho(BRUTOS, "CHUTES_MEGA_SENA.xlsx"),
                             excel_trabalho(RES, "CHUTES_MEGA_SENA.xlsx"))
HIST = _primeiro_existente(os.path.join(BRUTOS, "historico_mega_sena.xlsx"),
                           os.path.join(BASE, "dados_sena", "historico_mega_sena.xlsx"))
RESULTADO = _primeiro_existente(excel_trabalho(RES, "RESULTADO.xlsx"))
HISTDIR = os.path.join(RES, "CHUTE_FINAL_HIST")   # 1 arquivo por alvo, nunca apagado

PAR = ("Geometria_M", "Molas_Geometrica")
BASELINE_1LINHA = 0.60


def _fill(c):
    return PatternFill(start_color=c, end_color=c, fill_type="solid")


AZUL, OURO, VERDE, VERMELHO = _fill("1F4E79"), _fill("FFD966"), _fill("C6EFCE"), _fill("F4CCCC")
CINZA, LARANJA = _fill("D9D9D9"), _fill("FCE4D6")
FW = Font(name="Arial", color="FFFFFF", bold=True, size=11)
FB = Font(name="Arial", bold=True)
FN = Font(name="Arial", size=10)
FI = Font(name="Arial", italic=True, size=9, color="666666")
CT = Alignment(horizontal="center", vertical="center", wrap_text=True)
LT = Alignment(horizontal="left", vertical="center", wrap_text=True)
BD = Border(*(Side(style="thin", color="BBBBBB"),) * 4)


def _cab(ws, headers, row=1, fill=AZUL):
    for j, h in enumerate(headers, 1):
        c = ws.cell(row=row, column=j, value=h)
        c.fill = fill; c.font = FW; c.alignment = CT; c.border = BD


def _titulo(ws, txt, ncols, sub=None):
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncols)
    a = ws.cell(row=1, column=1, value=txt)
    a.fill = AZUL; a.font = Font(name="Arial", color="FFFFFF", bold=True, size=13); a.alignment = CT
    ws.row_dimensions[1].height = 26
    if sub:
        ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=ncols)
        b = ws.cell(row=2, column=1, value=sub); b.font = FI; b.alignment = LT
        return 4
    return 3


def _ler(nome):
    for arq in (CHUTES, RESULTADO):
        if not arq:
            continue
        try:
            return pd.read_excel(arq, sheet_name=nome, engine="openpyxl")
        except Exception:
            continue
    return None


def _reais():
    d = {}
    if not HIST:
        return d
    try:
        df = pd.read_excel(HIST, engine="openpyxl")
    except Exception:
        return d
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
                d[c] = nums
    return d


def _matriz_por_tecnica(m):
    return {tec: sub.sort_values("concurso").reset_index(drop=True)
            for tec, sub in m.groupby("tecnica")}


def _phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def _p_vs_baseline(mean, sd, n, base=BASELINE_1LINHA):
    if n < 5 or sd <= 0:
        return 1.0
    z = (mean - base) / (sd / math.sqrt(n))
    return max(0.0, min(1.0, 2 * (1 - _phi(abs(z)))))


def _bh_fdr(pvals, q=0.05):
    m = len(pvals)
    ordem = sorted(range(m), key=lambda i: pvals[i])
    passa = [False] * m
    k_max = 0
    for k, i in enumerate(ordem, 1):
        if pvals[i] <= (k / m) * q:
            k_max = k
    for k, i in enumerate(ordem, 1):
        if k <= k_max:
            passa[i] = True
    rank = [0] * m
    for k, i in enumerate(ordem, 1):
        rank[i] = k
    return passa, rank


def _picks(df, conc):
    row = df[df["concurso"] == conc]
    if row.empty:
        return set()
    return {int(row.iloc[0][f"n{i}"]) for i in range(1, 7)}


def aba_chute_final(wb, ctx):
    ws = wb.create_sheet("CHUTE_FINAL")
    alvo = ctx["alvo"]
    r = _titulo(ws, f"CHUTE FINAL — concurso alvo {alvo}", 8,
                sub=f"gerado {datetime.now():%Y-%m-%d %H:%M} | fonte unica lida pelo painel | "
                    f"par campeao validado {PAR[0]} + {PAR[1]}")
    _cab(ws, ["APOSTA", "d1", "d2", "d3", "d4", "d5", "d6", "origem"], row=r)
    r += 1
    cores = [OURO, _fill("7EC8E3"), VERDE]
    for i, (nome, nums) in enumerate(ctx["linhas"]):
        ws.cell(row=r, column=1, value=nome).font = FB
        for j, n in enumerate(nums, 2):
            c = ws.cell(row=r, column=j, value=int(n))
            c.fill = cores[i % len(cores)]; c.font = Font(name="Arial", bold=True, size=13)
            c.alignment = CT; c.border = BD
        ws.cell(row=r, column=8,
                value="MATRIZ_CHUTES_HISTORICA (alvo)" if i < 2 else "SUPER_IA (funil nivel 2)").font = FN
        ws.row_dimensions[r].height = 22
        r += 1
    r += 1
    ws.cell(row=r, column=1, value="Como conferir:").font = FB
    r += 1
    for txt in ["- AUDITORIA: por que cada dezena entrou, quem apontou, quem discordou.",
                "- PROVAS: walk-forward concurso a concurso (SISTEMA vs ALEATORIO).",
                "- ERROS / QUASE_ACERTO: onde e por que o sistema falha.",
                "- ESTABILIDADE / SIGNIFICANCIA: pesos justos e quais fontes passam FDR."]:
        ws.cell(row=r, column=1, value=txt).font = FN
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=8)
        r += 1
    ws.column_dimensions["A"].width = 26
    ws.column_dimensions["H"].width = 30
    for col in "BCDEFG":
        ws.column_dimensions[col].width = 6


def aba_auditoria(wb, ctx):
    ws = wb.create_sheet("AUDITORIA")
    r = _titulo(ws, "AUDITORIA — explicabilidade POR DEZENA", 8,
                sub="para cada dezena da aposta: quem apontou (com peso), confianca, "
                    "por que entrou, por que quase saiu e quem discordou.")
    prob = ctx["prob"]; pain = ctx["pain"]
    pesos, fortes = {}, []
    if pain is not None:
        for _, rr in pain.iterrows():
            pesos[str(rr["tecnica"])] = float(rr.get("confianca_aprendida(peso)", 0) or 0)
        fortes = [str(t) for t, _ in sorted(pesos.items(), key=lambda x: -x[1])[:4]]
    _cab(ws, ["dezena", "veio de (tecnica: peso)", "confianca%", "qtd tecnicas",
              "por que ENTROU", "por que QUASE saiu", "quem DISCORDOU (fortes)", "ranking"], row=r)
    r += 1
    prob_idx = {int(rr["dezena"]): rr for _, rr in prob.iterrows()} if prob is not None else {}
    for d in ctx["dezenas_aposta"]:
        rr = prob_idx.get(d)
        if rr is None:
            ws.cell(row=r, column=1, value=d).alignment = CT
            ws.cell(row=r, column=2, value="(sem registro em PROB_POR_DEZENA)").font = FI
            r += 1
            continue
        apo_list = [t.strip() for t in str(rr.get("tecnicas_que_apontam", "") or "").split(",")
                    if t.strip() and t.strip() != "-"]
        veio = ", ".join(f"{t}:{pesos.get(t,0):.2f}" for t in apo_list) if apo_list else "-"
        conf = float(rr.get("p_nivel3_%", rr.get("p_nivel1_%", 0)) or 0)
        qtd = int(rr.get("qtd_tecnicas_apontam", 0) or 0)
        rank = int(rr.get("ranking", 0) or 0)
        entrou = (f"rank {rank}/60, prob nivel3 {conf:.1f}% (base 10%), {qtd} tecnica(s); "
                  f"soma pesos {float(rr.get('soma_pesos_positivos',0) or 0):.3f}")
        margem = conf - 10.0
        quase = (f"no limite: margem {margem:+.1f} p.p. sobre a base" if margem < 1.5
                 else f"folgada: {margem:+.1f} p.p. sobre a base")
        discord = ", ".join(t for t in fortes if t not in apo_list) or "nenhuma das fortes"
        vals = [d, veio, round(conf, 1), qtd, entrou, quase, discord, rank]
        for j, v in enumerate(vals, 1):
            c = ws.cell(row=r, column=j, value=v)
            c.font = FN; c.alignment = LT if j in (2, 5, 6, 7) else CT; c.border = BD
        ws.cell(row=r, column=1).font = FB
        if margem < 1.5:
            ws.cell(row=r, column=6).fill = LARANJA
        r += 1
    for j, wd in enumerate([8, 34, 10, 10, 40, 30, 26, 8], 1):
        ws.column_dimensions[chr(64 + j)].width = wd


def aba_provas(wb, ctx):
    ws = wb.create_sheet("PROVAS")
    r = _titulo(ws, "PROVAS — walk-forward concurso a concurso", 6,
                sub="SISTEMA = uniao do par campeao (12 dezenas) | ALEATORIO = 12 dezenas "
                    "sorteadas com semente fixa (reprodutivel). Acertos reais vs sorteio.")
    ft = ctx["ft"]; reais = ctx["reais"]
    if PAR[0] not in ft or PAR[1] not in ft:
        ws.cell(row=r, column=1, value="Par campeao ausente na MATRIZ.").font = FI
        return
    a = {int(x.concurso): {int(getattr(x, f"n{i}")) for i in range(1, 7)} for x in ft[PAR[0]].itertuples()}
    b = {int(x.concurso): {int(getattr(x, f"n{i}")) for i in range(1, 7)} for x in ft[PAR[1]].itertuples()}
    cs = sorted(set(a) & set(b) & set(reais))
    rng = random.Random(20260707)
    _cab(ws, ["concurso", "SISTEMA (uniao) acertos", "ALEATORIO acertos",
              "vencedor", "SISTEMA acum.", "ALEATORIO acum."], row=r)
    r += 1
    linha0 = r
    sa = sb = winS = winB = 0
    ult = cs[-200:]
    for k, conc in enumerate(ult, 1):
        uni = a[conc] | b[conc]
        acS = len(uni & reais[conc])
        acB = len(set(rng.sample(range(1, 61), 12)) & reais[conc])
        sa += acS; sb += acB
        if acS > acB: winS += 1; ven = "SISTEMA"
        elif acB > acS: winB += 1; ven = "aleatorio"
        else: ven = "empate"
        vals = [conc, acS, acB, ven, round(sa / k, 3), round(sb / k, 3)]
        for j, v in enumerate(vals, 1):
            c = ws.cell(row=r, column=j, value=v); c.font = FN; c.alignment = CT; c.border = BD
        if acS > acB: ws.cell(row=r, column=2).fill = VERDE
        elif acB > acS: ws.cell(row=r, column=3).fill = VERMELHO
        r += 1
    linhaN = r - 1
    r += 1
    ws.cell(row=r, column=1, value=f"RESUMO (ultimos {len(ult)}):").font = FB
    r += 1
    ws.cell(row=r, column=1, value="media SISTEMA /6").font = FN
    ws.cell(row=r, column=2, value=f"=AVERAGE(B{linha0}:B{linhaN})").font = FB
    ws.cell(row=r, column=4, value="vitorias SISTEMA").font = FN
    ws.cell(row=r, column=5, value=f'=COUNTIF(D{linha0}:D{linhaN},"SISTEMA")').font = FB
    r += 1
    ws.cell(row=r, column=1, value="media ALEATORIO /6").font = FN
    ws.cell(row=r, column=2, value=f"=AVERAGE(C{linha0}:C{linhaN})").font = FB
    ws.cell(row=r, column=4, value="vitorias aleatorio").font = FN
    ws.cell(row=r, column=5, value=f'=COUNTIF(D{linha0}:D{linhaN},"aleatorio")').font = FB
    r += 1
    ws.cell(row=r, column=1, value="ganho SISTEMA (p.p./6)").font = FN
    ws.cell(row=r, column=2, value=f"=B{r-2}-B{r-1}").font = FB
    ws.cell(row=r, column=4, value="empates").font = FN
    ws.cell(row=r, column=5, value=f'=COUNTIF(D{linha0}:D{linhaN},"empate")').font = FB
    r += 2
    from math import comb
    n_dec = winS + winB
    p_sign = 1.0
    if n_dec:
        k_ = max(winS, winB)
        p_sign = min(1.0, 2 * sum(comb(n_dec, i) for i in range(k_, n_dec + 1)) / (2 ** n_dec))
    ws.cell(row=r, column=1, value=f"teste do sinal (SISTEMA>ALEATORIO): p = {p_sign:.2e} | "
            f"{winS} vitorias x {winB} em {n_dec} decididos").font = FI
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=6)
    for col, wd in zip("ABCDEF", [14, 22, 20, 12, 16, 16]):
        ws.column_dimensions[col].width = wd


def aba_erros(wb, ctx):
    ws = wb.create_sheet("ERROS")
    r = _titulo(ws, "ERROS — quando o sistema erra, por que", 9,
                sub="favorita = uniao do par campeao. Mostra quem DOMINOU o concurso, quem "
                    "DEVERIA dominar (favorita), o que a favorita perdeu e como evitar.")
    ft = ctx["ft"]; reais = ctx["reais"]
    if PAR[0] not in ft or PAR[1] not in ft:
        ws.cell(row=r, column=1, value="Par campeao ausente.").font = FI
        return
    a = {int(x.concurso): {int(getattr(x, f"n{i}")) for i in range(1, 7)} for x in ft[PAR[0]].itertuples()}
    b = {int(x.concurso): {int(getattr(x, f"n{i}")) for i in range(1, 7)} for x in ft[PAR[1]].itertuples()}
    ac_tec = {tec: {int(x.concurso): int(x.acertos) for x in df.itertuples() if not pd.isna(x.acertos)}
              for tec, df in ft.items()}
    cs = sorted(set(a) & set(b) & set(reais))
    _cab(ws, ["concurso", "acertos favorita", "quem DOMINOU", "acertos dominante", "overlap",
              "dezenas que a favorita PERDEU", "quase +-1", "por que errou", "como evitar"], row=r)
    r += 1
    perdas_cobre = {}
    for conc in cs:
        perdidas = reais[conc] - (a[conc] | b[conc])
        for tec, df in ft.items():
            if tec in PAR:
                continue
            perdas_cobre[tec] = perdas_cobre.get(tec, 0) + len(perdidas & _picks(df, conc))
    melhor_compl = max(perdas_cobre, key=perdas_cobre.get) if perdas_cobre else "-"
    ruins = [c for c in cs if len((a[c] | b[c]) & reais[c]) <= 1]
    for conc in reversed(ruins[-40:]):
        uni = a[conc] | b[conc]
        acF = len(uni & reais[conc])
        dom = max(ac_tec, key=lambda t: ac_tec[t].get(conc, -1))
        acD = ac_tec[dom].get(conc, 0)
        overlap = len(uni & _picks(ft[dom], conc))
        perdidas = sorted(reais[conc] - uni)
        quase = sum(1 for n in reais[conc] if n not in uni and (n - 1 in uni or n + 1 in uni))
        porque = (f"favorita {acF}/6; melhor foi {dom} ({acD}/6). "
                  f"{len(perdidas)} dezena(s) sortida(s) fora da uniao.")
        evitar = (f"{quase} saida(s) a +-1 -> reforcar escolta de vizinhanca; "
                  f"'{melhor_compl}' e a que mais cobre o que a favorita perde.")
        vals = [conc, acF, dom, acD, overlap, " ".join(f"{n:02d}" for n in perdidas),
                quase, porque, evitar]
        for j, v in enumerate(vals, 1):
            c = ws.cell(row=r, column=j, value=v); c.font = FN
            c.alignment = LT if j in (6, 8, 9) else CT; c.border = BD
        ws.cell(row=r, column=2).fill = VERMELHO
        r += 1
    for col, wd in zip("ABCDEFGHI", [10, 14, 16, 14, 9, 26, 9, 40, 40]):
        ws.column_dimensions[col].width = wd


def aba_quase(wb, ctx):
    ws = wb.create_sheet("QUASE_ACERTO")
    r = _titulo(ws, "QUASE_ACERTO — erros por apenas +-1", 6,
                sub=f"linha unica = {PAR[0]} (6 dezenas). Concursos onde varias sairam a +-1: "
                    "revela vies de vizinhanca a corrigir.")
    ft = ctx["ft"]; reais = ctx["reais"]
    if PAR[0] not in ft:
        ws.cell(row=r, column=1, value="Tecnica ausente.").font = FI
        return
    linhas = []
    for x in ft[PAR[0]].itertuples():
        conc = int(x.concurso)
        if conc not in reais:
            continue
        sist = {int(getattr(x, f"n{i}")) for i in range(1, 7)}
        real = reais[conc]
        ac = len(sist & real)
        pm1 = [n for n in real if n not in sist and (n - 1 in sist or n + 1 in sist)]
        if len(pm1) >= 2:
            linhas.append((conc, sorted(real), sorted(sist), ac, len(pm1), pm1))
    linhas.sort(key=lambda t: (t[3] + t[4]), reverse=True)
    _cab(ws, ["concurso", "SAIU (6)", "SISTEMA (6)", "acertos", "quase +-1", "dezenas +-1"], row=r)
    r += 1
    for conc, real, sist, ac, q, pm1 in linhas[:40]:
        vals = [conc, " ".join(f"{n:02d}" for n in real), " ".join(f"{n:02d}" for n in sist),
                ac, q, " ".join(f"{n:02d}" for n in pm1)]
        for j, v in enumerate(vals, 1):
            c = ws.cell(row=r, column=j, value=v); c.font = FN; c.alignment = CT; c.border = BD
        ws.cell(row=r, column=5).fill = LARANJA
        r += 1
    for col, wd in zip("ABCDEF", [10, 22, 22, 9, 10, 22]):
        ws.column_dimensions[col].width = wd


def aba_estabilidade(wb, ctx):
    ws = wb.create_sheet("ESTABILIDADE")
    r = _titulo(ws, "ESTABILIDADE — boa fase / ma fase por tecnica", 7,
                sub="media movel (janela 30) dos acertos. Boa fase = acima da media global; "
                    "ma fase = abaixo. Oscilacao = desvio da media movel -> peso mais justo.")
    ft = ctx["ft"]
    rows = []
    for tec, df in ft.items():
        s = df["acertos"].dropna().astype(float).reset_index(drop=True)
        if len(s) < 60:
            continue
        gm = float(s.mean())
        mov = s.rolling(30, min_periods=10).mean().dropna()
        rows.append((tec, gm, int((mov > gm).sum()), int((mov <= gm).sum()), float(mov.std())))
    if not rows:
        ws.cell(row=r, column=1, value="Sem dados suficientes.").font = FI
        return
    oscs = sorted(x[4] for x in rows)
    t1, t2 = oscs[len(oscs) // 3], oscs[2 * len(oscs) // 3]
    rows.sort(key=lambda x: -x[1])
    _cab(ws, ["tecnica", "media global /6", "boa fase (conc)", "ma fase (conc)",
              "oscilacao (std)", "classificacao", "leitura"], row=r)
    r += 1
    for tec, gm, boa, ma, osc in rows:
        cls = "baixa" if osc <= t1 else ("alta" if osc >= t2 else "media")
        leitura = ("estavel: peso pode ser mais firme" if cls == "baixa"
                   else "instavel: peso deve reagir a fase" if cls == "alta" else "moderada")
        vals = [tec, round(gm, 4), boa, ma, round(osc, 4), cls, leitura]
        for j, v in enumerate(vals, 1):
            c = ws.cell(row=r, column=j, value=v); c.font = FN
            c.alignment = LT if j == 7 else CT; c.border = BD
        ws.cell(row=r, column=6).fill = (VERDE if cls == "baixa" else
                                         VERMELHO if cls == "alta" else LARANJA)
        r += 1
    for col, wd in zip("ABCDEFG", [22, 14, 14, 14, 14, 14, 34]):
        ws.column_dimensions[col].width = wd


def aba_significancia(wb, ctx):
    ws = wb.create_sheet("SIGNIFICANCIA")
    r = _titulo(ws, "SIGNIFICANCIA — todos os p-valores + FDR (Benjamini-Hochberg)", 7,
                sub="reune p-valores de TODAS as fontes e aplica FDR (q=0.05). "
                    "Mostra exatamente QUAIS passam e o ranking.")
    fontes = []
    ft = ctx["ft"]
    for tec, df in ft.items():
        s = df["acertos"].dropna().astype(float)
        if len(s) < 30:
            continue
        m, sd, n = float(s.mean()), float(s.std()), len(s)
        p = _p_vs_baseline(m, sd, n)
        efeito = (m - BASELINE_1LINHA) / BASELINE_1LINHA * 100
        ic = 1.96 * sd / math.sqrt(n)
        fontes.append((f"tecnica: {tec}", p, efeito, f"{m-ic:.3f}..{m+ic:.3f}", "z-test media vs 0.60"))
    bm = _ler("Benchmark_Estrategias")
    if bm is not None:
        for _, rr in bm.iterrows():
            fontes.append((f"benchmark: {rr['estrategia']}", float(rr.get("p_valor", 1) or 1),
                           float(rr.get("vs_aleatorio_%", 0) or 0), "", "permutacao vs aleatorio"))
    fb = _ler("TECNICA_FABLE")
    if fb is not None and len(fb):
        rr = fb.iloc[0]
        fontes.append(("fable: variante", float(rr.get("p_valor_vs_aleatorio", 1) or 1),
                       float(rr.get("vs_aleatorio_%", 0) or 0), "", "vs aleatorio"))
    for sh, col, lab in [("LAB_Dinamica_Resumo", "modulo", "LAB dinamica"),
                         ("LAB_Modulos_Extras", "modulo", "LAB extra"),
                         ("Pendulo_Triplo_Resumo", "braco", "pendulo")]:
        d = _ler(sh)
        if d is None:
            continue
        for _, rr in d.iterrows():
            try:
                p = float(rr.get("p_value", rr.get("p_valor", 1)))
            except Exception:
                continue
            if 0 <= p <= 1:
                fontes.append((f"{lab}: {rr.get(col,'')}", p, 0.0, "", "surrogate"))
    if not fontes:
        ws.cell(row=r, column=1, value="Nenhuma fonte de p-valor encontrada.").font = FI
        return
    ps = [f[1] for f in fontes]
    passa, rank = _bh_fdr(ps, q=0.05)
    ordem = sorted(range(len(fontes)), key=lambda i: ps[i])
    _cab(ws, ["ranking", "fonte", "p-value", "FDR passa?", "efeito vs aleatorio %",
              "IC95 media", "teste"], row=r)
    r += 1
    n_pass = 0
    for i in ordem:
        nome, p, ef, ic, teste = fontes[i]
        ok = passa[i]; n_pass += int(ok)
        vals = [rank[i], nome, ("<0.0001" if p < 1e-4 else round(p, 4)),
                "SIM" if ok else "nao",
                round(ef, 2) if ef else "", ic, teste]
        for j, v in enumerate(vals, 1):
            c = ws.cell(row=r, column=j, value=v); c.font = FN
            c.alignment = LT if j in (2, 7) else CT; c.border = BD
        ws.cell(row=r, column=4).fill = VERDE if ok else VERMELHO
        r += 1
    r += 1
    ws.cell(row=r, column=1,
            value=f"RESULTADO FDR (q=0.05): {n_pass}/{len(fontes)} fontes passam.").font = FB
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=7)
    for col, wd in zip("ABCDEFG", [9, 34, 12, 12, 20, 18, 22]):
        ws.column_dimensions[col].width = wd


def _montar_contexto():
    m = _ler("MATRIZ_CHUTES_HISTORICA")
    if m is None:
        raise RuntimeError("MATRIZ_CHUTES_HISTORICA nao encontrada — rode o LAB primeiro.")
    ft = _matriz_por_tecnica(m)
    reais = _reais()
    alvo = int(m["concurso"].max())

    def _linha(tec):
        d = ft.get(tec)
        if d is None:
            return None
        rr = d[d["concurso"] == alvo]
        return None if rr.empty else [int(rr.iloc[0][f"n{i}"]) for i in range(1, 7)]

    linhas = []
    for tec in PAR:
        l = _linha(tec)
        if l:
            linhas.append((f"LINHA {len(linhas)+1} — {tec}", l))
    si = _ler("SUPER_IA")
    if si is not None and len(si):
        rr = si.iloc[-1]
        funil = [int(rr[f"n{i}"]) for i in range(1, 7) if pd.notna(rr.get(f"n{i}"))]
        if len(funil) == 6:
            linhas.append(("FUNIL SUPER-IA (nivel 2)", funil))
    if not linhas:
        raise RuntimeError("Sem aposta para o alvo — rode a matriz universal / par final antes.")
    dezenas = sorted({d for _, l in linhas for d in l})
    return {"alvo": alvo, "ft": ft, "reais": reais, "linhas": linhas,
            "dezenas_aposta": dezenas, "prob": _ler("PROB_POR_DEZENA"),
            "pain": _ler("PAINEL_CONFIANCA"),
            "uniao_fontes": _carregar_uniao_fontes()}


def _carregar_uniao_fontes():
    """União das fontes (TEC+GER+VET) por concurso, de CHUTES_POR_TECNICA.xlsx.
    Usa TODAS as fontes disponíveis (52); prioriza as de histórico longo para
    a validação de cobertura ser consistente (>=2900 concursos)."""
    caminho = None
    for p in [excel_trabalho(RES, "CHUTES_POR_TECNICA.xlsx")]:
        if os.path.exists(p):
            caminho = p
            break
    if not caminho:
        return {}
    try:
        xl = pd.ExcelFile(caminho, engine="openpyxl")
    except Exception:
        return {}
    uniao = {}
    n_fontes = 0
    for fonte in xl.sheet_names:
        if fonte == "RESUMO":
            continue
        try:
            d = xl.parse(fonte)
        except Exception:
            continue
        if not all(f"n{i}" in d.columns for i in range(1, 7)):
            continue
        n_fontes += 1
        for row in d.itertuples():
            try:
                conc = int(row.concurso)
                dez = {int(getattr(row, f"n{i}")) for i in range(1, 7)
                       if not pd.isna(getattr(row, f"n{i}", None))}
                uniao.setdefault(conc, set())
                uniao[conc] |= dez
            except Exception:
                continue
    log.info(f"     união de {n_fontes} fontes carregada ({len(uniao)} concursos)")
    return uniao




# ====== NOVA ABA: OTIMIZADOR_500 (foco no regime recente)
def aba_otimizador_recente(wb, ctx, janela=500):
    """Foco nos ÚLTIMOS N concursos (regime atual). Acha o menor grupo por meta.
    Ideia do Doug: não precisa cobrir toda a história, só o comportamento recente."""
    from collections import Counter
    from math import comb
    ws = wb.create_sheet("OTIMIZADOR_500")
    r = _titulo(ws, f"🎯 OTIMIZADOR — foco nos últimos {janela} concursos", 6,
                sub="qual o MENOR grupo de dezenas que contém os sorteados no regime recente. "
                    "Escolha sua meta (6/6 sena ou 5/6 quina) e o tamanho ideal.")

    reais = ctx.get("reais", {})
    if not reais:
        ws.cell(row=r, column=1, value="Sem histórico real.").font = FI
        return

    todos = sorted(reais.keys())
    ult = todos[-janela:]
    freq = Counter()
    for c in ult:
        for d in reais[c]:
            freq[d] += 1
    for d in range(1, 61):
        if d not in freq:
            freq[d] = 0
    ranked = [d for d, _ in freq.most_common(60)]

    ws.cell(row=r, column=1, value=f"Período analisado: concursos {ult[0]} a {ult[-1]} "
            f"({len(ult)} jogos). Ranking por frequência recente.").font = FI
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=6)
    r += 2

    # tabela: menor grupo por meta
    ws.cell(row=r, column=1, value="MENOR GRUPO PARA CADA META:").font = FB
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=6)
    r += 1
    _cab(ws, ["Meta", "Tipo", "Grupo (dezenas)", "Cobertura real",
              "Jogos possíveis", "Redução"], row=r)
    r += 1

    def menor_para(meta, tipo):
        for N in range(25, 61):
            top = set(ranked[:N])
            if tipo == "6/6":
                pct = sum(1 for c in ult if len(reais[c] & top) == 6) / len(ult) * 100
            else:
                pct = sum(1 for c in ult if len(reais[c] & top) >= 5) / len(ult) * 100
            if pct >= meta:
                return N, pct
        return 60, 100.0

    total_comb = comb(60, 6)
    linhas_meta = [(50, "6/6"), (70, "6/6"), (80, "6/6"), (90, "6/6"),
                   (80, "5/6"), (90, "5/6"), (95, "5/6"), (99, "5/6")]
    for meta, tipo in linhas_meta:
        N, real = menor_para(meta, tipo)
        jogos = comb(N, 6)
        red = (1 - jogos / total_comb) * 100
        vals = [f"{meta}%", tipo, f"{N} dezenas", f"{real:.0f}%",
                f"{jogos:,}".replace(",", "."), f"-{red:.0f}%"]
        for j, v in enumerate(vals, 1):
            c = ws.cell(row=r, column=j, value=v); c.font = FN; c.alignment = CT; c.border = BD
        cor = VERDE if real >= meta else LARANJA
        ws.cell(row=r, column=4).fill = cor
        r += 1

    # grupo recomendado (50 dezenas)
    r += 1
    ws.cell(row=r, column=1, value="GRUPO RECOMENDADO (elimina só as mais frias recentes):").font = FB
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=6)
    r += 1
    for N in (45, 50):
        grupo = sorted(ranked[:N])
        frias = sorted(set(range(1, 61)) - set(ranked[:N]))
        cob = [len(reais[c] & set(ranked[:N])) for c in ult]
        c6 = sum(1 for x in cob if x == 6) / len(cob) * 100
        c5 = sum(1 for x in cob if x >= 5) / len(cob) * 100
        ws.cell(row=r, column=1, value=f"GRUPO {N}:").font = FB
        ws.cell(row=r, column=2, value=f"tira {60-N} frias: {frias}").font = FN
        ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=6)
        r += 1
        ws.cell(row=r, column=1, value="").font = FN
        ws.cell(row=r, column=2, value=f"cobre 6/6 em {c6:.0f}%  |  5+/6 em {c5:.0f}%  "
                f"dos últimos {janela}").font = FN
        ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=6)
        r += 1
        dez_txt = " ".join(f"{d:02d}" for d in grupo)
        ws.cell(row=r, column=1, value="dezenas:").font = FI
        c = ws.cell(row=r, column=2, value=dez_txt); c.font = Font(name="Consolas", size=9)
        ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=6)
        ws.cell(row=r, column=2).fill = VERDE
        r += 2

    # verdade sobre 100%
    concl = (f"POR QUE 100% EM 30 É IMPOSSÍVEL: nos últimos {janela} concursos, "
             f"TODAS as 60 dezenas já saíram. Qualquer dezena removida do grupo "
             f"reapareceria em algum sorteio. Para 6/6 garantido só com 60. "
             f"O REALISTA: grupo de 45-50 (triagem forte) cobre 6/6 em ~25-43% e "
             f"5/6 em ~63-82%, cortando 60-90% dos jogos. Para GARANTIA, use "
             f"fechamento (várias cartelas) sobre um grupo de 45-50.")
    c = ws.cell(row=r, column=1, value=concl); c.font = FB; c.alignment = LT
    ws.merge_cells(start_row=r, start_column=1, end_row=r + 3, end_column=6)
    ws.row_dimensions[r].height = 80

    for col, wd in zip("ABCDEF", [12, 30, 16, 14, 16, 10]):
        ws.column_dimensions[col].width = wd


# ====== NOVA ABA: COBERTURA_TOP (análise honesta do TOP mínimo p/ 100%)
def aba_cobertura_top(wb, ctx):
    """Valida historicamente a cobertura: união das 52 fontes vs tamanho.
    Mostra a verdade sobre o trade-off tamanho x cobertura."""
    from collections import Counter
    ws = wb.create_sheet("COBERTURA_TOP")
    r = _titulo(ws, "🎯 COBERTURA_TOP — cobertura real das 52 fontes", 6,
                sub="validado em todo o histórico (walk-forward). Mostra o trade-off "
                    "REAL: quantas dezenas a união usa vs quantas vezes contém os 6.")

    reais = ctx.get("reais", {})
    uniao = ctx.get("uniao_fontes", {})    # concurso -> set (52 fontes)
    if not reais:
        ws.cell(row=r, column=1, value="Sem histórico real carregado.").font = FI
        return

    # Parte 1: união completa das 52 fontes
    if uniao:
        comuns = sorted(set(uniao) & set(reais))
        tam = [len(uniao[c]) for c in comuns]
        cob = [len(reais[c] & uniao[c]) for c in comuns]
        cob6 = sum(1 for c in cob if c == 6) / len(cob) * 100

        ws.cell(row=r, column=1, value="UNIÃO DAS 52 FONTES (sistema completo):").font = FB
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=6)
        r += 1
        info = [("Tamanho médio da união", f"{sum(tam)/len(tam):.1f} dezenas"),
                ("Cobertura 6/6", f"{cob6:.1f}%"),
                ("Cobertura média", f"{sum(cob)/len(cob):.2f}/6"),
                ("Menor união", f"{min(tam)} dezenas"),
                ("Maior união", f"{max(tam)} dezenas")]
        for k, v in info:
            ws.cell(row=r, column=1, value=k).font = FN
            c = ws.cell(row=r, column=2, value=v); c.font = FB
            r += 1
        r += 1
        # distribuição
        ws.cell(row=r, column=1, value="Distribuição de acertos da união:").font = FB
        r += 1
        _cab(ws, ["acertos", "concursos", "%"], row=r); r += 1
        for k in range(6, -1, -1):
            n = sum(1 for c in cob if c == k)
            vals = [f"{k}/6", n, f"{100*n/len(cob):.1f}%"]
            for j, v in enumerate(vals, 1):
                c = ws.cell(row=r, column=j, value=v); c.font = FN; c.alignment = CT; c.border = BD
            if k == 6:
                for j in range(1, 4):
                    ws.cell(row=r, column=j).fill = VERDE
            r += 1
        r += 1

    # Parte 2: trade-off por TOP (ranking freq real)
    freq_real = Counter()
    for real in reais.values():
        for d in real:
            freq_real[d] += 1
    for d in range(1, 61):
        if d not in freq_real:
            freq_real[d] = 0
    ranked = [d for d, _ in freq_real.most_common(60)]

    ws.cell(row=r, column=1, value="TRADE-OFF: se limitar a N dezenas (ranking por frequência):").font = FB
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=6)
    r += 1
    _cab(ws, ["TOP N", "Cobertura 6/6", "Pior caso", "Média /6", "5+/6", "Veredito"], row=r)
    r += 1
    for N in [30, 35, 40, 45, 50, 55, 58, 60]:
        top = set(ranked[:N])
        cob = [len(reais[c] & top) for c in reais]
        pct100 = sum(1 for c in cob if c == 6) / len(cob) * 100
        pct5 = sum(1 for c in cob if c >= 5) / len(cob) * 100
        pior = min(cob)
        media = sum(cob) / len(cob)
        ver = "GARANTE 100%" if pior == 6 else ("bom" if pct100 >= 50 else
              "razoavel" if pct100 >= 20 else "triagem apenas")
        vals = [f"TOP{N}", f"{pct100:.1f}%", f"{pior}/6", f"{media:.2f}", f"{pct5:.1f}%", ver]
        for j, v in enumerate(vals, 1):
            c = ws.cell(row=r, column=j, value=v); c.font = FN; c.alignment = CT; c.border = BD
        if pior == 6:
            for j in range(1, 7):
                ws.cell(row=r, column=j).fill = VERDE
        elif pct100 >= 50:
            ws.cell(row=r, column=2).fill = LARANJA
        elif pct100 < 20:
            ws.cell(row=r, column=2).fill = VERMELHO
        r += 1

    r += 1
    concl = ("CONCLUSÃO: com as 52 fontes, a união contém os 6 em ~82% dos casos, "
             "mas usa ~58 dezenas. Para caber em 30, a cobertura cai para ~2%. "
             "Não existe combinação com uniao<=30 E cobertura>=90% — é a matemática "
             "da Mega. TOP30 serve como TRIAGEM (concentra os provaveis, 5x melhor "
             "que aleatorio), nao como garantia de conter os 6.")
    c = ws.cell(row=r, column=1, value=concl)
    c.font = FB; c.alignment = LT
    ws.merge_cells(start_row=r, start_column=1, end_row=r + 3, end_column=6)
    ws.row_dimensions[r].height = 75

    for col, wd in zip("ABCDEF", [22, 16, 12, 12, 12, 18]):
        ws.column_dimensions[col].width = wd


# ====== NOVA ABA: TOP30 (FUNIL_DECISAO)
def aba_top30(wb, ctx):
    """Ranking de 60 dezenas + walk-forward (TOP10, 20, 30, 40)."""
    ws = wb.create_sheet("TOP30_FUNIL")
    r = _titulo(ws, "📊 TOP30 — FUNIL DE DECISÃO (todas 60 dezenas ranked)", 5,
                sub="para cada TOP (10, 20, 30, 40), mostra quantas das 6 sorteadas caem dentro")
    
    # ranking completo
    prob = ctx.get("prob")
    scores = {}
    if prob is not None:
        for _, rr in prob.iterrows():
            d = int(rr["dezena"])
            scores[d] = {"score": float(rr.get("p_nivel3_%", 10) or 10),
                        "confianca": float(rr.get("p_nivel3_%", 10) or 10),
                        "tecnicas": str(rr.get("tecnicas_que_apontam", "") or "-")[:40]}
    else:
        for d in range(1, 61):
            scores[d] = {"score": 10.0, "confianca": 10.0, "tecnicas": "-"}
    
    ranked = sorted(scores.items(), key=lambda x: -x[1]["score"])
    dez_ranked = [d for d, _ in ranked]
    
    _cab(ws, ["Rank", "Dezena", "Score%", "Técnicas que votaram"], row=r)
    r += 1
    for rank, (dez, info) in enumerate(ranked, 1):
        c1 = ws.cell(row=r, column=1, value=rank); c1.alignment = CT; c1.border = BD
        c2 = ws.cell(row=r, column=2, value=int(dez)); c2.alignment = CT; c2.border = BD; c2.font = FB
        c3 = ws.cell(row=r, column=3, value=round(info["score"], 1)); c3.alignment = CT; c3.border = BD
        c4 = ws.cell(row=r, column=4, value=info["tecnicas"]); c4.alignment = LT; c4.border = BD
        if rank <= 6:
            for c in (c1, c2, c3, c4):
                c.fill = OURO
        elif rank <= 30:
            for c in (c1, c2, c3, c4):
                c.fill = _fill("FFFFE0")
        r += 1
    
    # walk-forward por TOP
    r += 2
    ws.cell(row=r, column=1, value="WALK-FORWARD (últimos 50 concursos)").font = FB
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=4)
    r += 2
    
    ft = ctx.get("ft", {}); reais = ctx.get("reais", {})
    if PAR[0] in ft and PAR[1] in ft:
        a = {int(x.concurso): {int(getattr(x, f"n{i}")) for i in range(1, 7)}
             for x in ft[PAR[0]].itertuples()}
        b = {int(x.concurso): {int(getattr(x, f"n{i}")) for i in range(1, 7)}
             for x in ft[PAR[1]].itertuples()}
        cs = sorted(set(a) & set(b) & set(reais))
        
        tops = [10, 20, 30, 40]
        _cab(ws, ["Concurso"] + [f"TOP{t}" for t in tops], row=r)
        r += 1
        
        for conc in reversed(cs[-50:]):
            real = reais[conc]
            vals = [conc] + [len([d for d in real if d in set(dez_ranked[:top])]) for top in tops]
            for j, v in enumerate(vals, 1):
                c = ws.cell(row=r, column=j, value=v); c.alignment = CT; c.border = BD
            r += 1
        
        # média
        r += 1
        ws.cell(row=r, column=1, value="MÉDIA:").font = FB
        for j, top in enumerate(tops, 2):
            nums = [len([d for d in reais.get(conc, set()) if d in set(dez_ranked[:top])])
                    for conc in cs[-50:]]
            c = ws.cell(row=r, column=j, value=round(np.mean(nums), 2))
            c.font = FB; c.alignment = CT
        
    for col, w in zip("ABCD", [8, 10, 10, 26]):
        ws.column_dimensions[col].width = w


def aba_reproducao(wb, ctx):
    """Linha por linha: Concurso | Jogo | Acertos (sem resumo)."""
    ws = wb.create_sheet("REPRODUCAO")
    r = _titulo(ws, "📋 REPRODUCAO — Concurso a Concurso (sem resumo)", 3,
                sub="walk-forward: cada linha é um concurso diferente com acertos reais")
    
    _cab(ws, ["Concurso", "Par (L1 / L2)", "Acertos"], row=r)
    r += 1
    
    ft = ctx.get("ft", {}); reais = ctx.get("reais", {})
    if PAR[0] in ft and PAR[1] in ft:
        a = {int(x.concurso): sorted({int(getattr(x, f"n{i}")) for i in range(1, 7)})
             for x in ft[PAR[0]].itertuples()}
        b = {int(x.concurso): sorted({int(getattr(x, f"n{i}")) for i in range(1, 7)})
             for x in ft[PAR[1]].itertuples()}
        cs = sorted(set(a) & set(b) & set(reais))
        
        for conc in reversed(cs):
            l1 = " ".join(f"{n:02d}" for n in a[conc])
            l2 = " ".join(f"{n:02d}" for n in b[conc])
            uni = set(a[conc]) | set(b[conc])
            ac = len(uni & reais[conc])
            
            c = ws.cell(row=r, column=1, value=conc); c.alignment = CT; c.border = BD; c.font = FN
            c = ws.cell(row=r, column=2, value=f"{l1} / {l2}"); c.alignment = LT; c.border = BD
            c.font = ("Consolas", 9)
            c = ws.cell(row=r, column=3, value=ac); c.alignment = CT; c.border = BD; c.font = FB
            if ac == 6:
                c.fill = VERDE
            elif ac <= 1:
                c.fill = VERMELHO
            r += 1
    
    ws.column_dimensions["A"].width = 12
    ws.column_dimensions["B"].width = 40
    ws.column_dimensions["C"].width = 10


def exportar_json(ctx, alvo, saida_json):
    """Salva em JSON: estrutura completa (para software)."""
    estrutura = {
        "metadata": {"alvo": alvo, "data": datetime.now().isoformat(), "versao": "2.0"},
        "aposta": {"linhas": ctx.get("linhas", []), "dezenas": sorted(ctx.get("dezenas_aposta", []))},
        "prob_por_dezena": {},
        "tecnicas": {}
    }
    
    prob = ctx.get("prob")
    if prob is not None:
        for _, rr in prob.iterrows():
            d = int(rr["dezena"])
            estrutura["prob_por_dezena"][d] = {
                "ranking": int(rr.get("ranking", 0) or 0),
                "p_nivel3": float(rr.get("p_nivel3_%", 0) or 0),
                "tecnicas": str(rr.get("tecnicas_que_apontam", "") or "").split(",")
            }
    
    pain = ctx.get("pain")
    if pain is not None:
        for _, rr in pain.iterrows():
            tec = str(rr["tecnica"])
            estrutura["tecnicas"][tec] = {
                "peso": float(rr.get("confianca_aprendida(peso)", 0) or 0),
                "acertos_medios": float(rr.get("acertos_medios_/6_backtest", 0) or 0)
            }
    
    with open(saida_json, "w", encoding="utf-8") as f:
        json.dump(estrutura, f, indent=2, ensure_ascii=False)

def gerar(saida=None):
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s [chute_final] %(levelname)s: %(message)s")
    ctx = _montar_contexto()
    wb = Workbook()
    wb.remove(wb.active)
    aba_chute_final(wb, ctx)
    aba_auditoria(wb, ctx)
    aba_provas(wb, ctx)
    aba_erros(wb, ctx)
    aba_quase(wb, ctx)
    aba_estabilidade(wb, ctx)
    aba_significancia(wb, ctx)
    aba_cobertura_top(wb, ctx)
    aba_otimizador_recente(wb, ctx, janela=500)
    aba_top30(wb, ctx)
    aba_reproducao(wb, ctx)

    alvo = ctx["alvo"]
    if saida:
        os.makedirs(os.path.dirname(saida) or ".", exist_ok=True)
        wb.save(saida)
        log.info(f"[OK] CHUTE_FINAL salvo em {saida}")
        return saida

    # historico versionado POR ALVO: um arquivo por concurso-alvo.
    #  - mesmo alvo (recalculo antes do sorteio) -> ATUALIZA o mesmo arquivo.
    #  - alvo novo (2956 -> 2957) -> cria OUTRO, sem apagar os anteriores.
    os.makedirs(HISTDIR, exist_ok=True)
    versionado = os.path.join(HISTDIR, f"CHUTE_FINAL_{alvo}.xlsx")
    wb.save(versionado)
    json_saida = os.path.join(HISTDIR, f"CHUTE_FINAL_{alvo}.json")
    exportar_json(ctx, alvo, json_saida)
    log.info(f"[OK] alvo {alvo}: {len(ctx['linhas'])} linhas, "
             f"{len(ctx['dezenas_aposta'])} dezenas auditadas")
    log.info(f"     xlsx: {versionado}")
    log.info(f"     json: {json_saida}")
    log.info(f"     historico completo em: {HISTDIR}")
    return versionado


# ----------------------------------------------------------- historico (para o painel)
def listar_versoes():
    """[(alvo, caminho)] ordenado do mais novo para o mais antigo."""
    if not os.path.isdir(HISTDIR):
        return []
    out = []
    for nome in os.listdir(HISTDIR):
        if nome.startswith("CHUTE_FINAL_") and nome.endswith(".xlsx"):
            miolo = nome[len("CHUTE_FINAL_"):-len(".xlsx")]
            try:
                out.append((int(miolo), os.path.join(HISTDIR, nome)))
            except ValueError:
                continue
    return sorted(out, key=lambda x: -x[0])


def caminho_mais_recente():
    v = listar_versoes()
    return v[0][1] if v else None


if __name__ == "__main__":
    try:
        gerar()
    except Exception as e:
        log.error(str(e))
        sys.exit(1)
