# -*- coding: utf-8 -*-
"""
mega_resultado_nata.py  (v2 — layout do Doug)
===============================================
Excel RESULTADO.xlsx, aba unica 'RESULTADO':

  COLUNAS A-H  : CHUTES FINAIS pro proximo — as tecnicas que MAIS acertaram
                 historicamente. CADA TECNICA TEM UMA COR; se a tecnica tem
                 mais de uma linha, todas as linhas dela usam a mesma cor.
  COLUNA J+    : matrizes historicas 6x20 LADO A LADO, uma por tecnica, na
                 COR da tecnica. Ordem: mais recente -> mais velho (20, 19,
                 18...). Os numeros CERTOS ficam SEM COR (fundo branco,
                 negrito) — destacam por contraste. Ultima coluna do bloco:
                 numero de acertos. Uma coluna de espaco entre blocos.

Le a MATRIZ_CHUTES_HISTORICA. Roda como etapa do LAB (antes do pintor).
Uso:  python src/mega_resultado_nata.py
"""

import os as _o
_o.chdir(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))))

import os, sys, logging
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [resultado] %(levelname)s: %(message)s")
log = logging.getLogger("nata")

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRUTOS = os.path.join(BASE, "pre_processados", "dados_brutos")
RES = os.path.join(BASE, "Resultado")
CHUTES = os.path.join(BRUTOS, "CHUTES_MEGA_SENA.xlsx")
HIST = os.path.join(BRUTOS, "historico_mega_sena.xlsx")
SAIDA = os.path.join(RES, "RESULTADO.xlsx")

N_HISTORICOS = 20
MAX_FONTES = 5

# uma cor por tecnica (fundos claros p/ leitura)
CORES = ["FFC7CE",   # vermelho claro
         "BDD7EE",   # azul claro
         "C6EFCE",   # verde claro
         "FFE699",   # laranja/ambar claro
         "D9C2F0"]   # roxo claro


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
    log.info("RESULTADO.xlsx v2 — cores por tecnica + matrizes 6x20 lado a lado")
    xls = pd.ExcelFile(CHUTES, engine="openpyxl")
    if "MATRIZ_CHUTES_HISTORICA" not in xls.sheet_names:
        log.error("MATRIZ_CHUTES_HISTORICA ausente — rode a matriz universal antes.")
        return 1
    dm = xls.parse("MATRIZ_CHUTES_HISTORICA")
    resumo = xls.parse("MATRIZ_RESUMO") if "MATRIZ_RESUMO" in xls.sheet_names else None
    reais = carregar_reais()

    # nata = IA_COMBINADA + top do ranking historico
    if resumo is not None:
        rank = [t for t in resumo.sort_values("acertos_medios", ascending=False)["tecnica"]
                if t != "IA_COMBINADA"]
    else:
        rank = [t for t in dm["tecnica"].unique() if t != "IA_COMBINADA"]
    fontes = (["IA_COMBINADA"] + rank)[:MAX_FONTES]
    cor_de = {f: CORES[i % len(CORES)] for i, f in enumerate(fontes)}
    log.info(f"Nata: {fontes}")

    concs_hist = sorted(c for c in dm["concurso"].unique() if c in reais)
    ultimos = list(reversed(concs_hist[-N_HISTORICOS:]))   # mais recente primeiro
    alvo = int(dm["concurso"].max())

    def chute_de(fonte, conc):
        row = dm[(dm["tecnica"] == fonte) & (dm["concurso"] == conc)]
        if not len(row):
            return None
        r0 = row.iloc[0]
        try:
            return [int(r0[f"n{i}"]) for i in range(1, 7)]
        except Exception:
            return None

    from openpyxl import Workbook
    from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

    def fill(cor):
        return PatternFill(start_color=cor, end_color=cor, fill_type="solid")

    AZUL = fill("1F4E79")
    FW = Font(color="FFFFFF", bold=True, size=11)
    FB = Font(bold=True, size=12)
    CT = Alignment(horizontal="center", vertical="center")
    BD = Border(*(Side(style="thin", color="BBBBBB"),) * 4)

    wb = Workbook(); ws = wb.active; ws.title = "RESULTADO"

    ws.merge_cells("A1:H1")
    ws["A1"] = f"RESULTADO — nata da nata — concurso alvo {alvo}"
    ws["A1"].fill = AZUL; ws["A1"].font = FW; ws["A1"].alignment = CT
    ws.row_dimensions[1].height = 24

    # ---------- bloco esquerdo: chutes finais, cor por tecnica ----------
    r = 3
    ws.cell(row=r, column=1, value="CHUTES FINAIS (cor = tecnica)").font = Font(bold=True)
    r += 1
    for j, h in enumerate(["tecnica", "n1", "n2", "n3", "n4", "n5", "n6"], 1):
        c = ws.cell(row=r, column=j, value=h); c.fill = AZUL; c.font = FW; c.alignment = CT
    r += 1
    for fonte in fontes:
        ch = chute_de(fonte, alvo)
        cc = ws.cell(row=r, column=1, value=fonte)
        cc.fill = fill(cor_de[fonte]); cc.font = Font(bold=True)
        if ch:
            for j, n in enumerate(ch, 2):
                cel = ws.cell(row=r, column=j, value=n)
                cel.fill = fill(cor_de[fonte]); cel.font = FB
                cel.alignment = CT; cel.border = BD
        ws.row_dimensions[r].height = 20
        r += 1

    # ---------- blocos historicos 6x20 lado a lado (a partir da coluna J) ----------
    col0 = 10   # coluna J
    LARG = 8    # concurso + n1..n6 + acertos
    for bi, fonte in enumerate(fontes):
        cb = col0 + bi * (LARG + 1)          # 1 coluna de espaco entre blocos
        cor = cor_de[fonte]
        ws.merge_cells(start_row=2, start_column=cb, end_row=2, end_column=cb + LARG - 1)
        t = ws.cell(row=2, column=cb, value=f"{fonte} — 20 ultimos (certos SEM cor)")
        t.fill = fill(cor); t.font = Font(bold=True); t.alignment = CT
        for j, h in enumerate(["conc", "n1", "n2", "n3", "n4", "n5", "n6", "ac"]):
            c = ws.cell(row=3, column=cb + j, value=h)
            c.fill = AZUL; c.font = FW; c.alignment = CT
        for i, conc in enumerate(ultimos):
            rr = 4 + i
            ch = chute_de(fonte, conc)
            real = reais.get(conc, set())
            ws.cell(row=rr, column=cb, value=conc).alignment = CT
            ac = 0
            if ch:
                for j, n in enumerate(ch, 1):
                    cel = ws.cell(row=rr, column=cb + j, value=n)
                    cel.alignment = CT; cel.border = BD
                    if n in real:
                        # CERTO: sem cor (fundo branco) + negrito = destaque
                        cel.font = Font(bold=True, size=12)
                        ac += 1
                    else:
                        cel.fill = fill(cor)
            a = ws.cell(row=rr, column=cb + 7, value=ac)
            a.alignment = CT; a.font = Font(bold=True)
        for j in range(LARG):
            ws.column_dimensions[get_column_letter(cb + j)].width = 6 if j else 7

    ws.column_dimensions["A"].width = 20
    for col in "BCDEFG":
        ws.column_dimensions[col].width = 6

    wb.save(SAIDA)
    log.info(f"[OK] {SAIDA}")

    # replica lista da nata no CHUTES
    try:
        rows = []
        for fonte in fontes:
            ch = chute_de(fonte, alvo) or [None] * 6
            rows.append({"fonte": fonte, "concurso_alvo": alvo,
                         **{f"n{i+1}": ch[i] for i in range(6)}})
        with pd.ExcelWriter(CHUTES, engine="openpyxl", mode="a",
                            if_sheet_exists="replace") as w:
            pd.DataFrame(rows).to_excel(w, sheet_name="RESULTADO_NATA", index=False)
        import shutil
        shutil.copy2(CHUTES, os.path.join(RES, "CHUTES_MEGA_SENA.xlsx"))
    except Exception as e:
        log.warning(f"replicacao: {e}")
    log.info("CONCLUIDO")
    return 0


if __name__ == "__main__":
    sys.exit(main())
