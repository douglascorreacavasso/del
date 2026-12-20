# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS - MODULO 27: DETECTOR DE LEAK (gabarito escondido)
==================================================================
Por que existe
--------------
A aba `dados_AI_pro` de `saida_tratada.xlsx` tem N1..N6 = o PROPRIO sorteio
(100% em 2931/2931). Por isso ela "acertava 6/6" no ranking de periodo (z=7.68)
- era gabarito lendo a si mesmo, nao padrao. Este modulo varre os arquivos e
sinaliza QUALQUER aba/coluna que contenha o resultado sorteado, para o scoring
poder EXCLUIR essas fontes (nao confundir vazamento com previsao).

Dois testes:
  1. NIVEL DE ABA: aba com concurso + n1..n6 cujas 6 dezenas == sorteio real
     em >90% das linhas => LEAK (gabarito).
  2. NIVEL DE COLUNA: coluna cujo valor pertence ao sorteio da propria linha
     em >50% (acaso ~10%) => coluna vazada (tipo o COMPLETO).

Uso: python arch_modulo27_leak_detector.py [--colunas]
     (--colunas tambem varre leak de coluna, mais lento)
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, re, sys
import openpyxl

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz

# arquivos VIVOS (o COMPLETO e descartavel; incluido so no modo --colunas)
ARQS_ABA = [
    "dados_sena/saida_tratada.xlsx",
    "dados_sena/CHUTES_MEGA_SENA.xlsx",
    "Resultado/CHUTES_MEGA_SENA.xlsx",
    "Resultado/CHUTES_POR_TECNICA.xlsx",
]
# abas que sabemos serem gabarito legitimo (o proprio banco) — nao sao "leak"
# no sentido de contaminar chute; sao a fonte da verdade.
FONTE_VERDADE = {"MegasenaEpreCal", "Numeros", "Sheet1", "Analise_Por_Concurso"}


def carregar_real():
    wb = openpyxl.load_workbook(os.path.join(RAIZ, "dados_sena", "saida_tratada.xlsx"),
                               read_only=True, data_only=True)
    ws = wb["MegasenaEpreCal"]
    real = {}
    for r in list(ws.iter_rows(values_only=True))[1:]:
        try:
            c = int(r[0])
            n = frozenset(int(x) for x in re.findall(r"\d{1,2}", str(r[2])) if 1 <= int(x) <= 60)
            if len(n) == 6:
                real[c] = n
        except Exception:
            pass
    return real


def scan_abas(real):
    print("\n" + "=" * 74)
    print("  1. LEAK NIVEL-ABA — abas cujos n1..n6 == sorteio real (gabarito)")
    print("=" * 74)
    leaks = []
    print(f"\n  {'arquivo::aba':<52}{'n':>6}{'=real%':>8}  veredito")
    print("  " + "-" * 70)
    for arq in ARQS_ABA:
        cam = os.path.join(RAIZ, arq)
        if not os.path.isfile(cam):
            continue
        try:
            w = openpyxl.load_workbook(cam, read_only=True, data_only=True)
        except Exception:
            continue
        for ab in w.sheetnames:
            s = w[ab]
            hdr = None
            for rr in s.iter_rows(min_row=1, max_row=6, values_only=True):
                if rr and any(str(x).strip().lower() == "concurso" for x in rr if x):
                    hdr = [str(x).strip().lower() if x else "" for x in rr]
                    break
            if not hdr or "concurso" not in hdr:
                continue
            ic = hdr.index("concurso")
            ncols = [i for i, h in enumerate(hdr) if re.fullmatch(r"n[1-6]", h)][:6]
            if len(ncols) < 6:
                continue
            it = ig = 0
            for rr in s.iter_rows(min_row=2, values_only=True):
                try:
                    c = int(rr[ic]); g = frozenset(int(rr[j]) for j in ncols if rr[j] is not None)
                    if len(g) != 6 or c not in real:
                        continue
                    it += 1
                    if g == real[c]:
                        ig += 1
                except Exception:
                    pass
            if it >= 20:
                pct = 100 * ig / it
                if pct > 90 and ab not in FONTE_VERDADE:
                    ver = "<<< LEAK (gabarito) — EXCLUIR do scoring"
                    leaks.append(f"{os.path.basename(arq)}::{ab}")
                elif ab in FONTE_VERDADE:
                    ver = "fonte da verdade (ok)"
                elif pct > 20:
                    ver = "suspeito"
                else:
                    ver = "ok (chutes legitimos)"
                if pct > 20 or ab in FONTE_VERDADE:
                    print(f"  {os.path.basename(arq)+'::'+ab:<52}{it:>6}{pct:>7.1f}%  {ver}")
    print("\n  " + "-" * 70)
    if leaks:
        print(f"  LEAKS ENCONTRADAS ({len(leaks)}): {leaks}")
        print("  Acao: NAO pontuar essas abas como 'tecnica' — sao o gabarito.")
    else:
        print("  Nenhuma leak de aba nos chutes (so as fontes da verdade).")
    return leaks


def scan_colunas(real):
    print("\n" + "=" * 74)
    print("  2. LEAK NIVEL-COLUNA — colunas cujo valor pertence ao sorteio da linha")
    print("=" * 74)
    alvo = os.path.join(RAIZ, "dados_sena", "saida_tratada_COMPLETO.xlsx")
    if not os.path.isfile(alvo):
        print("  (saida_tratada_COMPLETO.xlsx nao encontrado — nada a varrer)")
        return
    w = openpyxl.load_workbook(alvo, read_only=True, data_only=True)
    for ab in w.sheetnames:
        s = w[ab]
        rows = list(s.iter_rows(min_row=1, values_only=True))
        if len(rows) < 50:
            continue
        hdr = rows[0]
        ic = None
        for i, h in enumerate(hdr):
            if h and "concurso" in str(h).lower():
                ic = i; break
        if ic is None:
            continue
        susp = []
        ncol = len(hdr)
        for j in range(ncol):
            if j == ic:
                continue
            hit = tot = 0
            for r in rows[1:]:
                try:
                    c = int(r[ic]); v = int(r[j])
                    if c in real and 1 <= v <= 60:
                        tot += 1
                        if v in real[c]:
                            hit += 1
                except Exception:
                    pass
            if tot >= 200 and hit / tot > 0.5:
                susp.append((str(hdr[j])[:34], j, round(100 * hit / tot, 1)))
        if susp:
            print(f"\n  {ab}: {len(susp)} coluna(s) vazada(s) (acaso ~10%):")
            for nome, j, pct in sorted(susp, key=lambda x: -x[2])[:12]:
                print(f"    col{j:<5} {nome:<34} {pct}%")
    print("\n  Colunas assim devem ser APAGADAS do COMPLETO (ele e descartavel).")


def main():
    real = carregar_real()
    print(f"[dados] banco real: {len(real)} concursos")
    leaks = scan_abas(real)
    if "--colunas" in sys.argv:
        scan_colunas(real)
    else:
        print("\n  (rode com --colunas para varrer tambem leak de coluna no COMPLETO)")


if __name__ == "__main__":
    main()
