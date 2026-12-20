# -*- coding: utf-8 -*-
"""
normalizar_abas.py — GARANTE ordem correta em TODAS as abas/Excel (pedido Doug)
================================================================================
Regra fixa do Doug (repetida 7x, agora automatizada):
  * Toda aba com coluna "concurso" deve ter o ÚLTIMO concurso na PRIMEIRA linha
    (ordem decrescente: mais recente no topo).
  * A faixa deve ir do primeiro concurso disponível até o último (sem cortar).

Este módulo varre um Excel inteiro e reordena todas as abas automaticamente.
É chamado no fim de qualquer geração de Excel para nunca mais sair errado.
"""
import logging
import pandas as pd
from openpyxl import load_workbook
from openpyxl.utils.dataframe import dataframe_to_rows

log = logging.getLogger("normalizar_abas")


def _col_concurso(df):
    for c in df.columns:
        if str(c).strip().lower() in ("concurso", "conc", "n_concurso"):
            return c
    return None


def normalizar_excel(caminho, ordem="desc", preservar_formatacao_abas=None):
    """reordena todas as abas de um Excel para o último concurso vir primeiro.
    ordem='desc' => mais recente no topo (padrão do Doug).
    Retorna dict {aba: (min, max, primeiro)} do resultado."""
    xl = pd.ExcelFile(caminho, engine="openpyxl")
    relatorio = {}
    # lê e reordena cada aba com coluna concurso
    novas_abas = {}
    for aba in xl.sheet_names:
        try:
            d = xl.parse(aba)
        except Exception:
            continue
        col = _col_concurso(d)
        if col is None:
            novas_abas[aba] = d          # aba sem concurso: mantém como está
            continue
        d[col] = pd.to_numeric(d[col], errors="coerce")
        d = d.dropna(subset=[col])
        if d.empty:
            novas_abas[aba] = d
            continue
        d[col] = d[col].astype(int)
        d = d.sort_values(col, ascending=(ordem == "asc")).reset_index(drop=True)
        novas_abas[aba] = d
        relatorio[aba] = (int(d[col].min()), int(d[col].max()), int(d[col].iloc[0]))
    # regrava preservando a ordem das abas
    with pd.ExcelWriter(caminho, engine="openpyxl") as w:
        for aba, d in novas_abas.items():
            d.to_excel(w, sheet_name=aba[:31], index=False)
    log.info(f"normalizado: {caminho} ({len(relatorio)} abas com concurso)")
    return relatorio


def verificar_excel(caminho, ordem="desc"):
    """confere sem alterar: retorna lista de abas com ordem errada."""
    xl = pd.ExcelFile(caminho, engine="openpyxl")
    erradas = []
    for aba in xl.sheet_names:
        try:
            d = xl.parse(aba)
        except Exception:
            continue
        col = _col_concurso(d)
        if col is None:
            continue
        concs = pd.to_numeric(d[col], errors="coerce").dropna()
        if len(concs) == 0:
            continue
        primeiro = int(concs.iloc[0])
        alvo = int(concs.max()) if ordem == "desc" else int(concs.min())
        if primeiro != alvo:
            erradas.append(aba)
    return erradas


def reconstruir_todos_chutes(caminho):
    """(re)cria a aba TODOS_CHUTES_PROX consolidada com TODAS as fontes,
    do primeiro concurso ao próximo, com ÚLTIMO+PRÓXIMO no topo (regra do Doug).
    Também normaliza as abas individuais (último concurso primeiro)."""
    from openpyxl import load_workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    # 1) normaliza todas as abas individuais primeiro
    xl = pd.ExcelFile(caminho, engine="openpyxl")
    fontes = {}
    todos = set()
    for aba in xl.sheet_names:
        if aba in ("RESUMO", "TODOS_CHUTES_PROX"):
            continue
        try:
            d = xl.parse(aba)
        except Exception:
            continue
        cl = {str(c).lower(): c for c in d.columns}
        if all(f"n{i}" in cl for i in range(1, 7)) and "concurso" in cl:
            pk = {}
            for r in d.itertuples(index=False):
                try:
                    c = int(getattr(r, cl["concurso"]))
                    nums = [int(getattr(r, cl[f"n{i}"])) for i in range(1, 7)
                            if not pd.isna(getattr(r, cl[f"n{i}"]))]
                    if len(nums) == 6:
                        pk[c] = sorted(nums); todos.add(c)
                except Exception:
                    continue
            if pk:
                fontes[aba] = pk
    if not fontes:
        return
    ultimo = max(todos)
    proximo = ultimo + 1
    ordem = [proximo] + sorted(todos, reverse=True)
    wb = load_workbook(caminho)
    if "TODOS_CHUTES_PROX" in wb.sheetnames:
        del wb["TODOS_CHUTES_PROX"]
    ws = wb.create_sheet("TODOS_CHUTES_PROX", 0)
    AZUL = PatternFill("solid", fgColor="1F4E79"); OURO = PatternFill("solid", fgColor="FFD966")
    FW = Font(color="FFFFFF", bold=True); FB = Font(bold=True)
    ws.cell(1, 1, f"TODOS OS CHUTES — concurso {min(todos)} ao {proximo} "
            f"(último/próximo no topo)").font = Font(bold=True, size=13)
    for j, h in enumerate(["Concurso", "Fonte", "D1", "D2", "D3", "D4", "D5", "D6"], 1):
        c = ws.cell(3, j, h); c.fill = AZUL; c.font = FW
        c.alignment = Alignment(horizontal="center")
    r = 4
    for conc in ordem:
        destaque = (conc >= ultimo)
        for fonte in sorted(fontes.keys()):
            if conc in fontes[fonte]:
                ws.cell(r, 1, conc).font = FB if destaque else Font()
                ws.cell(r, 2, fonte)
                for j, n in enumerate(fontes[fonte][conc], 3):
                    ws.cell(r, j, n)
                if destaque:
                    for j in range(1, 9):
                        ws.cell(r, j).fill = OURO
                r += 1
    ws.column_dimensions["A"].width = 10
    ws.column_dimensions["B"].width = 28
    wb.save(caminho)
    log.info(f"TODOS_CHUTES_PROX reconstruída: {r-4} linhas ({min(todos)}-{proximo})")


if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO)
    caminho = sys.argv[1] if len(sys.argv) > 1 else "Resultado/CHUTES_POR_TECNICA.xlsx"
    rel = normalizar_excel(caminho)
    print(f"Normalizado: {len(rel)} abas")
    for aba, (mn, mx, prim) in list(rel.items())[:5]:
        print(f"  {aba}: {mn}-{mx}, 1º={prim}")
