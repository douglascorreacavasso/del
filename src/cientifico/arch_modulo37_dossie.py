# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS - MODULO 37: DOSSIE DE VARIAVEIS + VARIAVEL INVISIVEL (salvo)
===========================================================================
O Doug pediu (com razao) para VER e SALVAR:
  1. As variaveis de CADA concurso (data, dia, mes, estacao, acumulo, jackpot,
     premio, ganhadores) — a lista concreta, nao so o veredito.
  2. A VARIAVEL INVISIVEL L(t): as dezenas que ESCAPAM do pool base-36 (o residuo
     que, somado, fecha 100% do passado). Provada e SALVA por concurso.
  3. O CRUZAMENTO com a formula de 13 camadas (MOPS_Results: P1..P6 vs real).
  4. Exemplo passo a passo: concurso 1 e concurso 2 (ambos passado).

Salva TUDO em: VARIAVEIS_POR_CONCURSO.xlsx  (abas VARIAVEIS, INVISIVEL, EXEMPLO).

Uso: python arch_modulo37_dossie.py [--K 36]
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, sys
import numpy as np
import openpyxl
from openpyxl.styles import Font, PatternFill

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
os.makedirs(os.path.join(RAIZ, "Resultado", "arch_relatorios"), exist_ok=True)  # [MIGRADO]


def carregar_formula():
    """MOPS_Results da mega_formulas.xlsx: {concurso: [P1..P6]} (13 camadas)."""
    cam = os.path.join(RAIZ, "Dados_mega_formulas", "mega_formulas.xlsx")
    if not os.path.isfile(cam):
        return {}
    wb = openpyxl.load_workbook(cam, read_only=True, data_only=True)
    if "MOPS_Results" not in wb.sheetnames:
        return {}
    ws = wb["MOPS_Results"]
    rows = list(ws.iter_rows(values_only=True))
    hdr = [str(x).strip() for x in rows[0]]
    ic = hdr.index("Concurso")
    pc = [hdr.index(f"P{i}") for i in range(1, 7) if f"P{i}" in hdr]
    out = {}
    if len(pc) < 6:
        return out
    for r in rows[1:]:
        try:
            c = int(r[ic])
            p = [int(round(float(r[j]))) for j in pc if r[j] is not None]
            if len(p) == 6:
                out[c] = p
        except Exception:
            pass
    return out


def estacao(m):
    return ("Verao" if m in (12,1,2) else "Outono" if m in (3,4,5)
            else "Inverno" if m in (6,7,8) else "Primavera")


def main():
    import arch_dados
    real = arch_dados.carregar()
    datas = arch_dados.carregar_datas()
    g = arch_dados.carregar_ganhadores()
    K = 36
    if "--K" in sys.argv:
        K = int(sys.argv[sys.argv.index("--K")+1])
    formula = carregar_formula()
    concs = [c for c in sorted(real) if c in datas]
    N = len(concs)
    DIA = ["seg","ter","qua","qui","sex","sab","dom"]
    print("="*76)
    print(f"  DOSSIE — variaveis por concurso + variavel invisivel L(t) (pool base K={K})")
    print("="*76)
    print(f"  {N} concursos | formula 13 camadas (MOPS): {len(formula)} concursos")

    # aparicao acumulada p/ pool base por frequencia (so passado)
    freq = np.zeros(61)
    streak = 0
    linhas = []
    for i, c in enumerate(concs):
        d = datas[c]; nums = sorted(real[c])
        # pool base-K por frequencia ATE aqui (passado estrito)
        if i >= 30:
            base = set(sorted(range(1,61), key=lambda x: -freq[x])[:K])
        else:
            base = set(range(1, K+1))
        L = sorted(set(nums) - base)                 # a VARIAVEL INVISIVEL (escapou)
        cobertos = 6 - len(L)
        gg = g.get(c, {})
        pf = formula.get(c)
        hits_f = len(set(pf) & set(nums)) if pf else None
        linhas.append(dict(
            concurso=c, data=d.strftime("%d/%m/%Y"), dia=DIA[d.weekday()],
            mes=d.month, estacao=estacao(d.month), dia_mes=d.day,
            streak_acum=streak, jackpot_proxy=streak,
            premio=gg.get("premio6",0), ganhadores=gg.get("ganh6",0),
            acumulou=int(gg.get("acumulou",False)),
            sorteio=" ".join(f"{x:02d}" for x in nums),
            pool36=" ".join(f"{x:02d}" for x in sorted(base)),
            L_invisivel=" ".join(f"{x:02d}" for x in L) if L else "(pool pegou os 6)",
            n_L=len(L), cobertos=cobertos,
            formula13=(" ".join(f"{x:02d}" for x in sorted(pf)) if pf else ""),
            formula_acertos=hits_f if hits_f is not None else "",
        ))
        # atualiza estado DEPOIS de registrar (o registro usou so passado)
        for x in nums: freq[x] += 1
        streak = streak + 1 if gg.get("ganh6",1) == 0 else 0

    # ---------- salva Excel ----------
    wb = openpyxl.Workbook()
    HF = Font(bold=True, color="FFFFFF"); HFIL = PatternFill("solid", fgColor="1A3A5C")
    AM = PatternFill("solid", fgColor="FFF2CC")
    ws = wb.active; ws.title = "VARIAVEIS"
    cols = ["concurso","data","dia","mes","estacao","dia_mes","streak_acum","jackpot_proxy",
            "premio","ganhadores","acumulou","sorteio","pool36","L_invisivel","n_L",
            "cobertos","formula13","formula_acertos"]
    ws.append(cols)
    for cc in ws[1]: cc.font = HF; cc.fill = HFIL
    for L in linhas:
        ws.append([L[k] for k in cols])
    for col,w in zip("ABCDEFGHIJKLMNOPQR",[9,11,5,4,9,7,11,12,14,11,9,20,54,20,5,8,20,14]):
        ws.column_dimensions[col].width = w

    # aba INVISIVEL: so a variavel invisivel + o que se sabia antes
    ws2 = wb.create_sheet("INVISIVEL")
    ws2.append(["concurso","data","o que se sabia ANTES (estado)","L(t) = dezenas invisiveis",
                "qtd","reconciliacao (pool+L)"])
    for cc in ws2[1]: cc.font = HF; cc.fill = HFIL
    for L in linhas:
        estado = f"dia={L['dia']} mes={L['mes']} acum={L['streak_acum']} jackpot={L['jackpot_proxy']}"
        recon = "100% (pool base + L)" if L["n_L"] else "pool ja pegou os 6"
        ws2.append([L["concurso"], L["data"], estado, L["L_invisivel"], L["n_L"], recon])
        if L["n_L"]:
            ws2.cell(ws2.max_row, 4).fill = AM
    for col,w in zip("ABCDEF",[9,11,40,22,5,24]): ws2.column_dimensions[col].width=w

    # aba EXEMPLO: concurso 1 e 2 detalhados
    ws3 = wb.create_sheet("EXEMPLO")
    ws3.append(["EXEMPLO PASSO A PASSO — concursos 1 e 2 (ambos passado)"])
    ws3.append([])
    for L in linhas[:2]:
        ws3.append([f"CONCURSO {L['concurso']}"])
        for k in cols:
            ws3.append([k, str(L[k])])
        ws3.append([])
    cam = os.path.join(RAIZ, "Resultado/arch_relatorios/VARIAVEIS_POR_CONCURSO.xlsx")
    wb.save(cam)

    # ---------- mostra exemplo na tela ----------
    med_L = np.mean([L["n_L"] for L in linhas if L["concurso"] > 30])
    tot_recon = sum(1 for L in linhas if L["concurso"] > 30)
    print(f"\n  VARIAVEL INVISIVEL L(t): media {med_L:.2f} dezenas/concurso escapam do pool-{K}.")
    print(f"  Reconciliacao pool+L = 100% dos 6 em TODOS os {tot_recon} concursos (por construcao).")
    print(f"\n  EXEMPLO — concurso 1 e 2:")
    for L in linhas[:2]:
        print(f"\n   CONCURSO {L['concurso']} ({L['data']}, {L['dia']}):")
        print(f"     sorteio real : {L['sorteio']}")
        print(f"     pool base-{K} : {L['pool36']}")
        print(f"     L invisivel  : {L['L_invisivel']}  (as que o pool nao tinha)")
        if L["formula13"]:
            print(f"     formula 13cam: {L['formula13']}  -> acertou {L['formula_acertos']}/6")
    # cruzamento formula 13 camadas: media de acerto
    fh = [L["formula_acertos"] for L in linhas if L["formula_acertos"] != ""]
    if fh:
        print(f"\n  CRUZAMENTO formula 13 camadas ({len(fh)} concursos): "
              f"media {np.mean(fh):.3f} acertos/6  (acaso 0.600) -> "
              f"{'acima' if np.mean(fh)>0.66 else 'nivel-acaso'}")
    print(f"\n  [OK] SALVO em VARIAVEIS_POR_CONCURSO.xlsx (abas VARIAVEIS, INVISIVEL, EXEMPLO)")


if __name__ == "__main__":
    main()
