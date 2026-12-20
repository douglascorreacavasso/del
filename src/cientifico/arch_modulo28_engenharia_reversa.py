# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS - MODULO 28: VALIDACAO + ENGENHARIA REVERSA DAS VITORIAS
=======================================================================
O que o Doug pediu:
  1) VALIDAR os acertos POR GRUPO (uniao dos chutes fecha os 6?) e POR 6
     (o melhor chute unico de cada concurso), em todo o historico.
  2) ENGENHARIA REVERSA: pegar os concursos em que o gerador VENCEU (uniao
     fechou os 6, ex.: 2927, 3005) e compara-los com os que NAO venceram,
     procurando QUAL VARIAVEL distingue a vitoria — inclusive por PERIODO
     (mes/estacao/dia), testando a hipotese "periodo X usa conta Y".

Honestidade: se nenhuma variavel separa vitoria de derrota (alem do tamanho
do pool), a "vitoria" e coincidencia de cobertura — nao ha formula faltante.
O modulo diz isso com numero. Se ALGUMA variavel separar (alem do acaso),
ela aparece aqui — e ai sim vale investir.

Fontes: dados_sena/CHUTES_MEGA_SENA.xlsx (DATASET1 = chutes do gerador),
saida_tratada.xlsx (verdade), arch_dados (contexto: data/periodo/premio).

Uso: python arch_modulo28_engenharia_reversa.py --validar | --reverso | --tudo
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, sys, re
from math import comb, sqrt
from collections import defaultdict, Counter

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


def carregar_chutes():
    """{concurso: [chute(set6), ...]} do DATASET1 (gerador Combinado)."""
    cam = os.path.join(RAIZ, "dados_sena", "CHUTES_MEGA_SENA.xlsx")
    wb = openpyxl.load_workbook(cam, read_only=True, data_only=True)
    ws = wb["DATASET1"]
    rows = list(ws.iter_rows(values_only=True))
    h = [str(x).strip().lower() for x in rows[0]]
    ic = h.index("concurso"); ns = [h.index(f"n{i}") for i in range(1, 7)]
    porc = defaultdict(list)
    for r in rows[1:]:
        try:
            c = int(r[ic]); g = set(int(r[j]) for j in ns if r[j] is not None)
            if len(g) == 6:
                porc[c].append(g)
        except Exception:
            pass
    return porc


# ----------------------------------------------------------- 1. VALIDAR
def validar(real, porc):
    print("\n" + "=" * 76)
    print("  1. VALIDACAO — acertos POR GRUPO (uniao) e POR 6 (melhor chute unico)")
    print("=" * 76)
    concs = [c for c in sorted(porc) if c in real]
    grupo_hist = Counter(); melhor_hist = Counter()
    base_g6 = 0; tams = []
    for c in concs:
        uni = set().union(*porc[c])
        tams.append(len(uni))
        inter = len(uni & real[c])
        grupo_hist[inter] += 1
        base_g6 += comb(len(uni), 6) / comb(60, 6)
        melhor = max(len(g & real[c]) for g in porc[c])
        melhor_hist[melhor] += 1
    n = len(concs); tam_m = np.mean(tams)
    print(f"\n  {n} concursos ({concs[0]}-{concs[-1]}) | pool medio da uniao: {tam_m:.1f} dezenas")
    print(f"\n  POR GRUPO (a uniao dos ~{tam_m:.0f} chutes contem quantos dos 6?):")
    for k in range(6, -1, -1):
        if grupo_hist.get(k):
            print(f"    {k} de 6: {grupo_hist[k]:>4}  ({100*grupo_hist[k]/n:.2f}%)")
    print(f"    >>> FECHA OS 6: {grupo_hist.get(6,0)}  vs esperado no acaso "
          f"{base_g6:.1f}  ({'acima' if grupo_hist.get(6,0)>base_g6+2 else '~acaso/abaixo'})")
    print(f"\n  POR 6 (melhor chute UNICO de cada concurso):")
    for k in range(6, -1, -1):
        if melhor_hist.get(k):
            teor = n * (comb(6,k)*comb(54,6-k)/comb(60,6))
            print(f"    {k} acertos: {melhor_hist[k]:>4}  ({100*melhor_hist[k]/n:.2f}%)"
                  f"   [~9 chutes/concurso; 1 chute no acaso daria {teor:.1f}x {k}]")
    vit = [c for c in concs if len(set().union(*porc[c]) & real[c]) == 6]
    print(f"\n  Concursos de VITORIA (uniao fechou os 6): {vit if vit else 'nenhum'}")
    return concs, vit


# ----------------------------------------------------------- 2. ENGENHARIA REVERSA
def _estacao(m):
    return ("Verao" if m in (12, 1, 2) else "Outono" if m in (3, 4, 5)
            else "Inverno" if m in (6, 7, 8) else "Primavera")


def _carac_sorteio(nums):
    ns = sorted(nums)
    soma = sum(ns)
    pares = sum(1 for x in ns if x % 2 == 0)
    consec = any(ns[i+1]-ns[i] == 1 for i in range(5))
    amplitude = ns[-1] - ns[0]
    alta = sum(1 for x in ns if x > 30)
    return dict(soma=soma, pares=pares, consec=int(consec),
                amplitude=amplitude, alta=alta)


def reverso(real, porc, concs, vit):
    print("\n" + "=" * 76)
    print("  2. ENGENHARIA REVERSA — o que distingue a VITORIA das demais?")
    print("=" * 76)
    if not vit:
        print("  Nenhuma vitoria (uniao=6) no historico do gerador — nada a reverter.")
        return
    try:
        import arch_dados
        datas = arch_dados.carregar_datas()
    except Exception:
        datas = {}
    naovit = [c for c in concs if c not in set(vit)]
    print(f"\n  Vitorias: {len(vit)}  |  Nao-vitorias: {len(naovit)}")
    print(f"  Vitorias em: {vit}")

    # --- (a) PERIODO: mes / estacao / dia da semana ---
    print("\n  (a) PERIODO — a vitoria se concentra em algum periodo?")
    def dist(cs, keyf):
        c2 = Counter(keyf(c) for c in cs if c in datas)
        return c2
    for nome, keyf in [("mes", lambda c: datas[c].month),
                       ("estacao", lambda c: _estacao(datas[c].month)),
                       ("dia_semana", lambda c: datas[c].weekday())]:
        dv = dist(vit, keyf); dn = dist(naovit, keyf)
        tv = sum(dv.values()); tn = sum(dn.values())
        if tv == 0:
            continue
        # procura categoria onde a taxa de vitoria supera a base
        base_rate = tv / (tv + tn) if (tv+tn) else 0
        achou = []
        for k in dv:
            nk = dv[k] + dn.get(k, 0)
            if nk >= 8:
                rate = dv[k] / nk
                # z aproximado vs base
                se = sqrt(base_rate*(1-base_rate)/nk) if base_rate>0 else 1
                z = (rate - base_rate)/se if se>0 else 0
                if z > 2:
                    achou.append(f"{k}(z=+{z:.1f}, {dv[k]}/{nk})")
        print(f"    {nome:<12}: " + ("SUSPEITO -> " + ", ".join(achou) if achou
              else "nenhuma categoria acima do acaso (vitoria espalhada)"))

    # --- (b) CARACTERISTICAS DO SORTEIO vitorioso ---
    print("\n  (b) O SORTEIO vitorioso tem caracteristica especial? (media vit vs resto)")
    cv = [_carac_sorteio(real[c]) for c in vit]
    cn = [_carac_sorteio(real[c]) for c in naovit]
    print(f"    {'variavel':<12}{'vitoria':>10}{'resto':>10}{'z':>8}")
    print("    " + "-"*40)
    for var in ["soma", "pares", "consec", "amplitude", "alta"]:
        av = np.array([d[var] for d in cv], float)
        an = np.array([d[var] for d in cn], float)
        z = (av.mean()-an.mean()) / (an.std(ddof=1)/sqrt(len(av))+1e-9)
        flag = "  <<<" if abs(z) > 2 else ""
        print(f"    {var:<12}{av.mean():>10.2f}{an.mean():>10.2f}{z:>+8.2f}{flag}")

    # --- (c) O QUE FALTOU: nos quase-vitorias (uniao pegou 5), qual dezena escapou? ---
    print("\n  (c) QUASE-VITORIAS (uniao pegou 5/6) — qual dezena escapou do pool?")
    quase = [c for c in concs if len(set().union(*porc[c]) & real[c]) == 5]
    escaparam = []
    for c in quase:
        uni = set().union(*porc[c])
        fora = real[c] - uni
        escaparam.extend(fora)
    if escaparam:
        cnt = Counter(escaparam)
        print(f"    {len(quase)} quase-vitorias. Dezenas que mais escaparam do pool:")
        print(f"    {[f'{d:02d}({n}x)' for d,n in cnt.most_common(10)]}")
        esp = len(escaparam)/60
        maxd, maxn = cnt.most_common(1)[0]
        print(f"    (esperado ~{esp:.1f}x cada se aleatorio; a mais escapou {maxn}x)")
    else:
        print("    nenhuma quase-vitoria registrada.")

    # --- veredito ---
    print("\n  " + "-"*72)
    print("  VEREDITO: se (a) nao achou periodo e (b) nao achou caracteristica")
    print("  (todos |z|<2), a vitoria e COBERTURA (pool grande pega os 6 as vezes),")
    print("  nao uma formula por periodo. Nao ha 'variavel faltante' a recuperar —")
    print("  a diferenca entre vencer e nao vencer e sorte de quais 31 sairam.")
    print("  Se algo passou (|z|>2 e sobrevive a mais concursos), vale investigar.")


def main():
    real = carregar_real()
    porc = carregar_chutes()
    print(f"[dados] {len(real)} concursos reais | gerador cobre {len(porc)} concursos")
    tudo = "--tudo" in sys.argv
    concs = vit = None
    if "--validar" in sys.argv or tudo:
        concs, vit = validar(real, porc)
    if "--reverso" in sys.argv or tudo:
        if concs is None:
            concs = [c for c in sorted(porc) if c in real]
            vit = [c for c in concs if len(set().union(*porc[c]) & real[c]) == 6]
        reverso(real, porc, concs, vit)
    if not tudo and not any(x in sys.argv for x in ["--validar", "--reverso"]):
        print("\nUso: --validar | --reverso | --tudo")


if __name__ == "__main__":
    main()
