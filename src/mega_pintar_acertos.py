# -*- coding: utf-8 -*-
"""
mega_pintar_acertos.py
========================
PINTA DE AMARELO, EM TODOS OS EXCELS DE SAIDA, os numeros dos chutes
historicos que estavam CORRETOS (bateram com o sorteio real do concurso).

Cobre qualquer aba que tenha coluna de concurso + colunas n1..n6 (ou N1..N6)
nos arquivos:
  - pre_processados/dados_brutos/CHUTES_MEGA_SENA.xlsx
  - Resultado/CHUTES_MEGA_SENA.xlsx (copia)
  - Resultado/RESULTADOS.xlsx

Por desempenho, pinta os ultimos N concursos de cada aba (padrao 100 — o que
se analisa no dia a dia). O RESULTADO.xlsx ja nasce pintado pelo proprio
gerador (mega_resultado_nata).

Roda como etapa final do LAB DINAMICA (depois do RESULTADO.xlsx).
Uso:  python src/mega_pintar_acertos.py [--n 100]
"""

import os as _o
_o.chdir(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))))

import os, sys, argparse, logging
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import PatternFill, Font

logging.basicConfig(level=logging.INFO, format="%(asctime)s [pintor] %(levelname)s: %(message)s")
log = logging.getLogger("pintor")

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRUTOS = os.path.join(BASE, "pre_processados", "dados_brutos")
RES = os.path.join(BASE, "Resultado")
HIST = os.path.join(BRUTOS, "historico_mega_sena.xlsx")

AMARELO = PatternFill(start_color="FFFF00", end_color="FFFF00", fill_type="solid")
NEGRITO = Font(bold=True)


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


def pintar_arquivo(path, reais, n_ult):
    if not os.path.isfile(path):
        return
    try:
        wb = load_workbook(path)
    except Exception as e:
        log.warning(f"{os.path.basename(path)}: nao abriu ({e})")
        return
    mudou = False
    resumo = []
    for ws in wb.worksheets:
        # localiza cabecalho: coluna concurso + n1..n6 (case-insensitive)
        hdr = {}
        for j, cell in enumerate(ws[1], 1):
            v = str(cell.value).strip().lower() if cell.value is not None else ""
            hdr[v] = j
        col_c = next((hdr[k] for k in ("concurso", "concurso_alvo", "conc") if k in hdr), None)
        cols_n = [hdr.get(f"n{i}") for i in range(1, 7)]
        if col_c is None or any(c is None for c in cols_n):
            continue
        # concursos presentes -> pinta so os ultimos n_ult que tem resultado real
        pintadas = 0
        linhas = list(range(2, ws.max_row + 1))
        # coleta (linha, concurso) validos
        lc = []
        for r in linhas:
            v = ws.cell(row=r, column=col_c).value
            try:
                c = int(v)
            except Exception:
                continue
            if c in reais:
                lc.append((r, c))
        # [GUARD] abas que sao o RESULTADO REAL (nao chutes) teriam 6/6 em
        # toda linha -> pintariam tudo. Amostra 25 linhas; se >=90% batem 6/6, pula.
        amostra = lc[-25:] if len(lc) >= 5 else []
        if amostra:
            full = 0
            for r, c in amostra:
                real = reais[c]
                ok6 = 0
                for col in cols_n:
                    try:
                        if int(ws.cell(row=r, column=col).value) in real:
                            ok6 += 1
                    except Exception:
                        pass
                if ok6 == 6:
                    full += 1
            if full / len(amostra) >= 0.9:
                continue   # dado real, nao chute
        # ultimos n_ult concursos distintos
        concs_ord = sorted({c for _, c in lc})[-n_ult:]
        alvo = set(concs_ord)
        for r, c in lc:
            if c not in alvo:
                continue
            real = reais[c]
            for col in cols_n:
                cell = ws.cell(row=r, column=col)
                try:
                    n = int(cell.value)
                except Exception:
                    continue
                if n in real:
                    cell.fill = AMARELO
                    cell.font = NEGRITO
                    pintadas += 1
        if pintadas:
            mudou = True
            resumo.append(f"{ws.title}({pintadas})")
    if mudou:
        wb.save(path)
        log.info(f"[OK] {os.path.basename(path)}: {', '.join(resumo[:8])}"
                 + (" ..." if len(resumo) > 8 else ""))
    else:
        log.info(f"[.] {os.path.basename(path)}: nada a pintar")


def main(n_ult=100):
    log.info("=" * 58)
    log.info(f"PINTOR DE ACERTOS — amarelo nos ultimos {n_ult} concursos")
    log.info("=" * 58)
    reais = carregar_reais()
    # [TODOS] varre TODOS os .xlsx do projeto (nao so CHUTES/RESULTADOS):
    # qualquer aba com concurso + n1..n6 recebe amarelo nos acertos.
    import glob
    alvos = []
    for pat in (os.path.join(BRUTOS, "*.xlsx"),
                os.path.join(RES, "**", "*.xlsx"),
                os.path.join(BASE, "pre_processados", "dados_formulas", "*.xlsx")):
        alvos += glob.glob(pat, recursive=True)
    alvos = sorted({a for a in alvos if ".bak" not in a and "~$" not in a})
    log.info(f"{len(alvos)} arquivos .xlsx no alvo")
    for a in alvos:
        pintar_arquivo(a, reais, n_ult)
    # sincroniza a copia do Resultado
    try:
        import shutil
        shutil.copy2(os.path.join(BRUTOS, "CHUTES_MEGA_SENA.xlsx"),
                     os.path.join(RES, "CHUTES_MEGA_SENA.xlsx"))
    except Exception:
        pass
    log.info("CONCLUIDO")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=100)
    sys.exit(main(n_ult=ap.parse_args().n))
