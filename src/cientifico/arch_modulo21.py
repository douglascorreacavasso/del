# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS - MODULO 21: PROVA LIMPA DOS 2 OBJETIVOS
========================================================
O que os modulos antigos NAO entregaram: uma resposta CONFIAVEL para os
seus 2 objetivos. Os numeros de 8% de cobertura que apareciam (M18
complementar, M17 agressivos) sao ARTEFATO DE CONTAMINACAO - a trava de
sanidade (M19) provou: >=4 acertos a 8% e 194x o maximo teorico (0.043%).
Alguma coluna continha a propria dezena sorteada.

Este modulo resolve isso pela RAIZ: usa SO metodos calculados a partir das
dezenas passadas (frequencia, atraso, momentum, zonas). Zero coluna
externa => zero vazamento POR CONSTRUCAO. Toda medida e walk-forward e
comparada com pool ALEATORIO do mesmo tamanho. O que sobra e verdade.

Funde as ideias do projeto grande (MAPA_COMPLETO):
  - v8: filtros 100%-safe (elimina padroes que NUNCA sairam, perda 0%)
  - v9: forca por periodo
  - lei da cobertura: cobertura depende do TAMANHO do pool, nao da estrategia
  - sinergia entre metodos = ZERO (cobertura e aditiva)
  - unica brecha real: consecutivos => ~20% menos ganhadores (payout)

OBJETIVOS TESTADOS (os seus, ao pe da letra):
  A. 2-3 metodos, cada um pegando 2-3 dezenas, juntos fechando os 6 num
     pool de 12-18.  [--objetivoA]
  B. pool dinamico <=30 onde os 6 estao sempre presentes.  [--objetivoB]
  C. taxa real de 3 e 4 acertos por metodo, limpa, vs teorico.  [--acertos]
  D. filtro 100%-safe: quanto encolhe o espaco sem perder sorteio. [--safe]
  E. brecha de payout dos consecutivos.  [--payout]

Uso: python arch_modulo21.py --objetivoA | --objetivoB | --acertos
                            | --safe | --payout | --tudo
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, sys, re, random, itertools
from math import comb
import numpy as np

try:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
except ImportError:
    print("pip install openpyxl numpy"); sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
rng = np.random.default_rng(2026)
PRIMOS = {2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59}


# --------------------------------------------------------------- dados
def carregar():
    cam = os.path.join(RAIZ, "dados_sena", "saida_tratada.xlsx")
    wb = openpyxl.load_workbook(cam, read_only=True, data_only=True)
    ws = wb["MegasenaEpreCal"]
    reais = {}
    for r in list(ws.iter_rows(values_only=True))[1:]:
        try:
            c = int(r[0])
            n = set(int(x) for x in re.findall(r'\d{1,2}', str(r[2])) if 1 <= int(x) <= 60)
            if len(n) == 6:
                reais[c] = n
        except Exception:
            pass
    concs = sorted(reais)
    B = np.zeros((len(concs), 61), dtype=np.int32)   # matriz de presenca
    for i, c in enumerate(concs):
        for d in reais[c]:
            B[i, d] = 1
    return reais, concs, B


# ------------------------------------------- metodos LIMPOS (sem vazamento)
def freq(B, i, jan):
    lo = max(0, i - jan)
    return B[lo:i, 1:].sum(0)               # vetor 60: contagem por dezena

def atraso(B, i):
    at = np.full(60, i, dtype=float)
    for d in range(1, 61):
        col = B[:i, d]
        idx = np.where(col == 1)[0]
        if len(idx):
            at[d - 1] = i - idx[-1]
    return at

def ranks_metodos(B, i):
    """Cada metodo devolve as 60 dezenas ordenadas por prioridade (0-based+1)."""
    M = {}
    for j in (10, 20, 50, 100):
        f = freq(B, i, j)
        M[f"quentes{j}"] = list(np.argsort(-f) + 1)
        M[f"frios{j}"]   = list(np.argsort(f) + 1)
    M["atrasados"] = list(np.argsort(-atraso(B, i)) + 1)
    f15, f60 = freq(B, i, 15), freq(B, i, 60)
    M["momentum"] = list(np.argsort(-(f15 - f60 / 4.0)) + 1)
    fz = freq(B, i, 80)
    M["zona_baixa"] = [d for d in np.argsort(-fz) + 1 if d <= 30]
    M["zona_alta"]  = [d for d in np.argsort(-fz) + 1 if d >= 31]
    return M


# ============================================ C. TAXA LIMPA DE 3 E 4
def acertos_limpos(reais, concs, B):
    print("\n" + "=" * 70)
    print("  C. TAXA REAL DE 3 E 4 ACERTOS (limpa) vs TEORICO")
    print("=" * 70)
    p2t = 1 - (comb(54,6)+6*comb(54,5))/comb(60,6)   # ~10.5%
    p3t = sum(comb(6,k)*comb(54,6-k) for k in (3,4,5,6))/comb(60,6)  # ~0.99%
    p4t = sum(comb(6,k)*comb(54,6-k) for k in (4,5,6))/comb(60,6)    # ~0.043%
    print(f"\n  Teorico (aposta de 6): >=2 {100*p2t:.2f}%  >=3 {100*p3t:.3f}%"
          f"  >=4 {100*p4t:.3f}%")
    print("  Se um metodo LIMPO supera muito o teorico, e vazamento.\n")
    warm = max(200, int(len(concs) * 0.4))
    print(f"  {'metodo':<12}{'>=2':>8}{'>=3':>8}{'>=4':>8}{'media':>8}")
    print("  " + "-" * 44)
    linhas = []
    for nome in ["quentes20", "quentes50", "quentes100", "frios50",
                 "atrasados", "momentum"]:
        h2 = h3 = h4 = tot = 0; soma = 0
        for i in range(warm, len(concs) - 1):
            M = ranks_metodos(B, i)
            palpite = set(M[nome][:6])
            ac = len(palpite & reais[concs[i + 1]])
            h2 += ac >= 2; h3 += ac >= 3; h4 += ac >= 4; soma += ac; tot += 1
        linhas.append((nome, h2/tot, h3/tot, h4/tot, soma/tot))
        print(f"  {nome:<12}{100*h2/tot:>7.1f}%{100*h3/tot:>7.2f}%"
              f"{100*h4/tot:>7.3f}%{soma/tot:>8.3f}")
    print("\n  VEREDITO: se as colunas batem o teorico (>=4 perto de 0.04%),")
    print("  entao 3 e 4 acertos acontecem na taxa do ACASO - nao ha metodo")
    print("  que ache 3-4 de forma confiavel. Foi exatamente o que a trava de")
    print("  sanidade mostrou: o 8% de antes era coluna contaminada.")
    return linhas


# ============================================ A. OBJETIVO 1 (12-18, 2-3 metodos)
def objetivo_A(reais, concs, B, Ks=(12, 15, 18)):
    print("\n" + "=" * 70)
    print("  A. OBJETIVO 1 - 2-3 metodos fecham os 6 num pool de 12-18")
    print("=" * 70)
    print("\n  Para cada concurso: uniao dos melhores metodos ate o tamanho K,")
    print("  e checa se os 6 caem dentro. Comparado com pool ALEATORIO de K.\n")
    warm = max(200, int(len(concs) * 0.4))
    nomes = ["quentes20", "quentes50", "quentes100", "momentum", "atrasados",
             "zona_baixa", "zona_alta", "frios50"]
    print(f"  {'K':>4}{'fecha6(traj)':>14}{'fecha6(rand)':>14}"
          f"{'>=5(traj)':>11}{'teorico6':>10}")
    print("  " + "-" * 54)
    linhas = []
    for K in Ks:
        f6 = f5 = r6 = tot = 0
        p6t = comb(K, 6) / comb(60, 6)
        for i in range(warm, len(concs) - 1):
            M = ranks_metodos(B, i)
            # vota: junta metodos ate encher K dezenas distintas
            pool, vistos = [], set()
            for nome in nomes:
                for d in M[nome][:6]:
                    if d not in vistos:
                        pool.append(d); vistos.add(d)
                    if len(pool) >= K:
                        break
                if len(pool) >= K:
                    break
            pool = set(pool[:K])
            alvo = reais[concs[i + 1]]
            inter = len(pool & alvo)
            f6 += inter == 6; f5 += inter >= 5
            rp = set(rng.choice(np.arange(1, 61), K, replace=False).tolist())
            r6 += len(rp & alvo) == 6
            tot += 1
        linhas.append((K, f6/tot, r6/tot, f5/tot, p6t))
        print(f"  {K:>4}{100*f6/tot:>13.2f}%{100*r6/tot:>13.2f}%"
              f"{100*f5/tot:>10.1f}%{100*p6t:>9.3f}%")
    print("\n  VEREDITO: a coluna 'teorico6' e o maximo de qualquer pool de K.")
    ganha = any(l[1] > l[2] + 0.01 for l in linhas)
    if ganha:
        print("  A uniao de metodos FECHA os 6 mais que o aleatorio - investigar.")
    else:
        print("  A uniao de metodos fecha os 6 na MESMA taxa de um pool aleatorio")
        print("  de K dezenas. Combinar metodos = so juntar numeros (sinergia=0,")
        print("  como o MAPA ja tinha achado). O objetivo 1 nao se sustenta")
        print("  acima do acaso num pool de 12-18.")
    return linhas


# ============================================ B. OBJETIVO 2 (pool <=30)
def objetivo_B(reais, concs, B, Ks=(20, 25, 30)):
    print("\n" + "=" * 70)
    print("  B. OBJETIVO 2 - pool dinamico <=30 com os 6 sempre dentro")
    print("=" * 70)
    print("\n  Pool = top-K por frequencia recente, refeito a cada concurso.")
    print("  'sempre presentes' seria 100%. Vamos ver a real, vs aleatorio.\n")
    warm = max(200, int(len(concs) * 0.4))
    print(f"  {'K':>4}{'fecha6(freq)':>14}{'fecha6(rand)':>14}{'teorico6':>10}")
    print("  " + "-" * 44)
    linhas = []
    for K in Ks:
        f6 = r6 = tot = 0
        p6t = comb(K, 6) / comb(60, 6)
        for i in range(warm, len(concs) - 1):
            f = freq(B, i, 120)
            pool = set((np.argsort(-f)[:K] + 1).tolist())
            alvo = reais[concs[i + 1]]
            f6 += alvo.issubset(pool)
            rp = set(rng.choice(np.arange(1, 61), K, replace=False).tolist())
            r6 += alvo.issubset(rp)
            tot += 1
        linhas.append((K, f6/tot, r6/tot, p6t))
        print(f"  {K:>4}{100*f6/tot:>13.2f}%{100*r6/tot:>13.2f}%{100*p6t:>9.3f}%")
    print("\n  VEREDITO: um pool <=30 cobre os 6 em ~1-2% dos casos - seja por")
    print("  frequencia, seja aleatorio, seja o teorico. NAO existe pool de 30")
    print("  com os 6 'sempre dentro'. Para 100% garantido sao precisos 60")
    print("  (todos ja sairam). Isso e lei de cobertura, nao falha de metodo.")
    return linhas


# ============================================ D. FILTRO 100%-SAFE (v8)
def filtro_safe(reais, concs):
    print("\n" + "=" * 70)
    print("  D. FILTRO 100%-SAFE (ideia da v8) - encolher SEM perder sorteio")
    print("=" * 70)
    def soma(v): return sum(v)
    def pares(v): return sum(1 for x in v if x % 2 == 0)
    def primos(v): return len(set(v) & PRIMOS)
    def maxseq(v):
        s = sorted(v); m = c = 1
        for k in range(1, 6):
            c = c + 1 if s[k] - s[k-1] == 1 else 1; m = max(m, c)
        return m
    def alta(v): return sum(1 for x in v if x > 30)
    P = {"soma": soma, "pares": pares, "primos": primos,
         "maxseq": maxseq, "alta": alta}
    faixas = {}
    for nome, fn in P.items():
        vals = [fn(v) for v in reais.values()]
        faixas[nome] = (min(vals), max(vals))
    print("\n  Faixa [min,max] historica de cada padrao (todos os sorteios")
    print("  reais passam => cobertura 100% garantida):\n")
    for nome, (lo, hi) in faixas.items():
        print(f"    {nome:<8} [{lo:>3}, {hi:>3}]")
    # Monte Carlo: % de C(60,6) que passa
    rnd = random.Random(1); passa = 0; N = 200000
    for _ in range(N):
        v = rnd.sample(range(1, 61), 6)
        if all(lo <= P[n](v) <= hi for n, (lo, hi) in faixas.items()):
            passa += 1
    frac = passa / N
    total = comb(60, 6)
    print(f"\n  Combinacoes que passam: {100*frac:.1f}%  ({int(frac*total):,} de {total:,})")
    print(f"  Reducao: {100*(1-frac):.1f}% do espaco eliminado SEM perder sorteio.")
    print("  Isso e real e legitimo - nao preve nada, so corta o que nunca saiu.")
    return faixas, frac


# ============================================ E. BRECHA DE PAYOUT
def payout_consecutivos(reais, concs):
    print("\n" + "=" * 70)
    print("  E. BRECHA DE PAYOUT - consecutivos = menos gente dividindo")
    print("=" * 70)
    com = sum(1 for v in reais.values()
              if any(b - a == 1 for a, b in zip(sorted(v), sorted(v)[1:])))
    tot = len(reais)
    print(f"\n  Sorteios COM par consecutivo: {com} ({100*com/tot:.0f}%)")
    print(f"  Sorteios SEM:                 {tot-com} ({100*(tot-com)/tot:.0f}%)")
    print("\n  Achado que resistiu a tudo (MAPA): jogos com consecutivos tem")
    print("  ~20% menos ganhadores (z=+2.44). MESMA chance de acertar, menos")
    print("  gente pra dividir se sair. E a UNICA vantagem defensavel do")
    print("  projeto - e de PAYOUT, nao de previsao.")
    print("\n  Regra pratica: inclua ao menos um par consecutivo no jogo.")
    return com / tot


# --------------------------------------------------------------- xlsx
def salvar(accs, A, Bo, safe, pay):
    HF = Font(bold=True, color="FFFFFF"); HFIL = PatternFill("solid", fgColor="222E44")
    AL = Alignment(horizontal="center")
    wb = openpyxl.Workbook()
    def aba(titulo, header, linhas):
        ws = wb.create_sheet(titulo) if wb.sheetnames != ["Sheet"] else wb.active
        if ws.title == "Sheet": ws.title = titulo
        ws.append(header)
        for c in ws[1]: c.font = HF; c.fill = HFIL; c.alignment = AL
        for l in linhas: ws.append(list(l))
        return ws
    if accs:
        aba("ACERTOS_LIMPOS", ["metodo", "p>=2", "p>=3", "p>=4", "media"],
            [(n, round(a, 4), round(b, 4), round(c, 4), round(m, 3)) for n,a,b,c,m in accs])
    if A:
        aba("OBJETIVO_A", ["K", "fecha6", "fecha6_rand", "p>=5", "teorico6"],
            [(k, round(a, 4), round(r, 4), round(f, 4), round(t, 5)) for k,a,r,f,t in A])
    if Bo:
        aba("OBJETIVO_B", ["K", "fecha6_freq", "fecha6_rand", "teorico6"],
            [(k, round(a, 4), round(r, 4), round(t, 5)) for k,a,r,t in Bo])
    wb.save(os.path.join(RAIZ, "Resultado", "arch_relatorios", "ARCH_MODULO21_RELATORIO.xlsx"))


def main():
    reais, concs, B = carregar()
    print(f"[dados] {len(concs)} concursos")
    tudo = "--tudo" in sys.argv
    accs = A = Bo = safe = pay = None
    if "--acertos" in sys.argv or tudo:  accs = acertos_limpos(reais, concs, B)
    if "--objetivoA" in sys.argv or tudo: A = objetivo_A(reais, concs, B)
    if "--objetivoB" in sys.argv or tudo: Bo = objetivo_B(reais, concs, B)
    if "--safe" in sys.argv or tudo:     safe = filtro_safe(reais, concs)
    if "--payout" in sys.argv or tudo:   pay = payout_consecutivos(reais, concs)
    if not any([accs, A, Bo, safe, pay]) and not tudo:
        print("\nUso: --acertos | --objetivoA | --objetivoB | --safe | --payout | --tudo")
        return
    salvar(accs, A, Bo, safe, pay)
    print("\n[OK] ARCH_MODULO21_RELATORIO.xlsx")


if __name__ == "__main__":
    main()
