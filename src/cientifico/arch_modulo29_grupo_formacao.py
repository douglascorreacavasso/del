# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS - MODULO 29: PADRAO DE FORMACAO DO GRUPO ~36 QUE CONTEM OS 6
===========================================================================
Hipotese exata do Doug:
  Juntar varias tecnicas (cada uma acerta ~1-2), tirar repetidos -> sobra um
  grupo de ~36 dezenas, e DENTRO dele estao os 6 do sorteio. Ele quer o PADRAO
  DE FORMACAO desse grupo (qual combinacao de tecnicas, talvez por periodo).

Teste honesto (sem auto-engano):
  - Baseline: um pool ALEATORIO de tamanho K contem os 6 em C(K,6)/C(60,6).
    (K=30 -> 1.19% ; K=36 -> 3.89% ; K=40 -> 6.60%)
  - A combinacao de tecnicas so "vale" se o grupo ~36 contiver os 6 ACIMA
    do baseline do MESMO tamanho, e FORA DA AMOSTRA (grupo escolhido no
    treino, medido no teste). Senao, e cobertura por tamanho (sinergia zero).
  - Otimizacao GULOSA: escolhe, no treino, as tecnicas que mais aumentam a
    cobertura dos 6 por dezena adicionada (set-cover), ate ~K dezenas.
  - Quebra por PERIODO (estacao) para testar "periodo X usa grupo Y".

Fonte: Resultado/CHUTES_POR_TECNICA.xlsx (as 63 tecnicas).

Uso: python arch_modulo29_grupo_formacao.py [--K 36] [--familia VET|TEC|GER|TODAS]
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, sys, re
from math import comb, sqrt

try:
    import numpy as np
    import openpyxl
except ImportError:
    print("pip install openpyxl numpy"); sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz


def carregar_real():
    wb = openpyxl.load_workbook(os.path.join(RAIZ, "dados_sena", "saida_tratada.xlsx"),
                               read_only=True, data_only=True)
    ws = wb["MegasenaEpreCal"]
    real = {}
    for r in list(ws.iter_rows(values_only=True))[1:]:
        try:
            c = int(r[0])
            n = set(int(x) for x in re.findall(r"\d{1,2}", str(r[2])) if 1 <= int(x) <= 60)
            if len(n) == 6:
                real[c] = n
        except Exception:
            pass
    return real


def carregar_tecnicas(familia="TODAS"):
    cam = os.path.join(RAIZ, "Resultado", "CHUTES_POR_TECNICA.xlsx")
    wb = openpyxl.load_workbook(cam, read_only=True, data_only=True)
    pref = {"VET": ("VET_",), "TEC": ("TEC_",), "GER": ("GER_",),
            "TODAS": ("VET_", "TEC_", "GER_")}[familia]
    tec = {}
    for s in wb.sheetnames:
        if not s.startswith(pref):
            continue
        ws = wb[s]
        rows = list(ws.iter_rows(values_only=True))
        if not rows or str(rows[0][0]).strip().lower() != "concurso":
            continue
        d = {}
        for r in rows[1:]:
            try:
                c = int(r[0]); g = frozenset(int(x) for x in r[1:7] if x and 1 <= int(x) <= 60)
                if len(g) == 6:
                    d[c] = g
            except Exception:
                pass
        if d:
            tec[s] = d
    return tec


def hyper(k):
    return comb(k, 6) / comb(60, 6) if k >= 6 else 0.0


def baseline_tabela():
    print("  Baseline (pool ALEATORIO contem os 6):")
    for k in [24, 30, 36, 40, 45]:
        print(f"    K={k}: {100*hyper(k):.2f}%")


def guloso(tec, concs, real, K):
    """Escolhe (no TREINO) tecnicas que maximizam cobertura dos 6, ate uniao~K.
    Retorna a lista de tecnicas escolhidas."""
    escolhidas = []
    disp = list(tec)
    while disp:
        melhor = None; melhor_ganho = -1
        for t in disp:
            grupo = escolhidas + [t]
            # cobertura media e tamanho medio com esse grupo
            f6 = tam = 0
            for c in concs:
                uni = set()
                for tt in grupo:
                    if c in tec[tt]:
                        uni |= tec[tt][c]
                tam += len(uni)
                if real[c].issubset(uni):
                    f6 += 1
            tam_m = tam / len(concs)
            if tam_m > K + 3:            # nao deixa o grupo passar muito de K
                continue
            ganho = f6                    # maximiza nº de concursos que fecham 6
            if ganho > melhor_ganho:
                melhor_ganho = ganho; melhor = t; melhor_tam = tam_m
        if melhor is None:
            break
        escolhidas.append(melhor); disp.remove(melhor)
        if melhor_tam >= K:
            break
    return escolhidas


def medir(grupo, tec, concs, real):
    f6 = 0; tams = []
    for c in concs:
        uni = set()
        for t in grupo:
            if c in tec[t]:
                uni |= tec[t][c]
        tams.append(len(uni))
        if real[c].issubset(uni):
            f6 += 1
    tam_m = float(np.mean(tams)) if tams else 0
    return f6, tam_m


def main():
    real = carregar_real()
    K = 36
    fam = "VET"
    if "--K" in sys.argv:
        K = int(sys.argv[sys.argv.index("--K") + 1])
    if "--familia" in sys.argv:
        fam = sys.argv[sys.argv.index("--familia") + 1].upper()
    tec = carregar_tecnicas(fam)
    # concursos comuns a TODAS as tecnicas dessa familia (para uniao justa)
    comuns = set(real)
    for d in tec.values():
        comuns &= set(d)
    comuns = sorted(comuns)
    print("=" * 76)
    print(f"  PADRAO DE FORMACAO DO GRUPO ~{K} — familia {fam} "
          f"({len(tec)} tecnicas, {len(comuns)} concursos)")
    print("=" * 76)
    baseline_tabela()
    if len(comuns) < 100:
        print("  [aviso] poucos concursos comuns nessa familia.");
    # split treino/teste (walk-forward: treino = 60% mais antigo)
    corte = int(len(comuns) * 0.6)
    treino, teste = comuns[:corte], comuns[corte:]
    print(f"\n  Treino: {len(treino)} concursos ({treino[0]}-{treino[-1]})")
    print(f"  Teste:  {len(teste)} concursos ({teste[0]}-{teste[-1]})")

    grupo = guloso(tec, treino, real, K)
    f6_tr, tam_tr = medir(grupo, tec, treino, real)
    f6_te, tam_te = medir(grupo, tec, teste, real)
    base_te = hyper(int(round(tam_te))) * len(teste)

    print(f"\n  GRUPO otimizado no treino ({len(grupo)} tecnicas): {grupo}")
    print(f"\n  {'':12}{'pool medio':>11}{'fecha6':>8}{'%':>8}{'esperado acaso':>16}")
    print("  " + "-" * 56)
    print(f"  {'TREINO':<12}{tam_tr:>11.1f}{f6_tr:>8}{100*f6_tr/len(treino):>7.2f}%"
          f"{hyper(int(round(tam_tr)))*len(treino):>16.1f}")
    print(f"  {'TESTE':<12}{tam_te:>11.1f}{f6_te:>8}{100*f6_te/len(teste):>7.2f}%"
          f"{base_te:>16.1f}")
    # teste estatistico no TESTE
    p = hyper(int(round(tam_te))); n = len(teste)
    mu = n * p; sd = sqrt(n * p * (1 - p)) if p > 0 else 1
    z = (f6_te - mu) / sd if sd > 0 else 0
    print(f"\n  z do TESTE (grupo vs pool aleatorio do mesmo tamanho): {z:+.2f}")
    if z > 2:
        print("  >>> O grupo fecha os 6 ACIMA do acaso FORA DA AMOSTRA. Vale investigar!")
    else:
        print("  >>> Fora da amostra, o grupo fecha os 6 na MESMA taxa de um pool")
        print("      aleatorio do mesmo tamanho. A cobertura vem do TAMANHO (~36),")
        print("      nao da combinacao de tecnicas (sinergia zero, como o MAPA achou).")

    # por periodo (estacao) — usa datas via arch_dados
    try:
        import arch_dados
        datas = arch_dados.carregar_datas()
        est = lambda m: ("Verao" if m in (12,1,2) else "Outono" if m in (3,4,5)
                         else "Inverno" if m in (6,7,8) else "Primavera")
        print(f"\n  POR ESTACAO (no teste, mesmo grupo):")
        from collections import defaultdict
        buck = defaultdict(list)
        for c in teste:
            if c in datas:
                buck[est(datas[c].month)].append(c)
        for e in ["Verao", "Outono", "Inverno", "Primavera"]:
            cs = buck.get(e, [])
            if cs:
                f, tm = medir(grupo, tec, cs, real)
                b = hyper(int(round(tm))) * len(cs)
                print(f"    {e:<10} n={len(cs):>4} fecha6={f} esperado={b:.2f} "
                      f"{'ACIMA' if f > b + 2 else '~acaso'}")
    except Exception as e:
        print(f"  [periodo indisponivel: {e}]")


if __name__ == "__main__":
    main()
