# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS - MODULO 24: FORMULAS NOVAS DE RASTREIO
=======================================================
Foco: melhorar o MELHOR caminho ate agora (cobertura de pool), inventando
formas de rastreio que o projeto NUNCA testou - e passando cada uma no
crivo rigoroso (walk-forward vs hipergeometrico exato + Bonferroni), o
mesmo que derrubou os leads anteriores. Se alguma sobreviver, e ouro. Se
nao, pelo menos tentamos coisa nova de verdade.

TRES FORMULAS INEDITAS (nenhuma esta no MAPA):

  1. CONTAGIO DE VIZINHANCA
     Hipotese: uma dezena sorteada "contamina" as vizinhas no tabuleiro
     (d-1, d+1, d-10, d+10). Pool = vizinhas do ultimo sorteio.
     Testa se sair um numero puxa os vizinhos no proximo.

  2. RITMO PROPRIO (atraso relativo)
     Diferente do atraso cru: cada dezena tem SEU proprio intervalo medio.
     "Atrasada" = a que passou mais do PROPRIO ritmo, nao a que sumiu ha
     mais tempo em absoluto. Pool = as mais atrasadas pelo proprio relogio.

  3. AFINIDADE DE REDE (lift de co-ocorrencia)
     Hipotese: numeros que historicamente saem JUNTO com os do ultimo
     sorteio tem afinidade. Pool = os de maior co-ocorrencia com o ultimo
     sorteio (rede de parceria).

  + STACK: une as 2 melhores num pool e mede cobertura vs teorico.

Uso: python arch_modulo24.py --testar | --stack | --chute | --tudo

HONESTIDADE: baseline = hipergeometrico EXATO (nao o aleatorio barulhento).
z corrigido por Bonferroni. Sem vazamento: toda estrutura usa so o passado.
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, sys, re
from math import comb, sqrt
import numpy as np

try:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
except ImportError:
    print("pip install openpyxl numpy"); sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
rng = np.random.default_rng(2026)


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
    draws = [sorted(reais[c]) for c in concs]
    return reais, concs, draws


def _hiper(m, K):
    return sum(comb(K, k) * comb(60 - K, 6 - k) for k in range(m, 7)) / comb(60, 6)


def _vizinhos(d):
    v = set()
    for dd in (d - 1, d + 1, d - 10, d + 10):
        if 1 <= dd <= 60:
            v.add(dd)
    return v


def _preencher(pool, freq_glob, K):
    """completa o pool ate K com as mais frequentes globais."""
    pool = set(pool)
    for d in np.argsort(-freq_glob) + 1:
        if len(pool) >= K:
            break
        pool.add(int(d))
    return set(list(pool)[:K])


def avaliar(draws, Ks=(15, 18), formulas=("contagio", "ritmo", "afinidade")):
    """walk-forward: constroi estruturas incrementais e mede cobertura."""
    n = len(draws)
    warm = max(200, int(n * 0.4))
    cooc = np.zeros((61, 61), dtype=np.float64)   # co-ocorrencia
    last_seen = np.full(61, -1, dtype=np.int64)
    gap_sum = np.zeros(61); gap_cnt = np.zeros(61)
    freq = np.zeros(61)
    # acumuladores de acerto
    res = {f: {K: {"h3": 0, "h4": 0} for K in Ks} for f in formulas}
    N = 0
    for i in range(n):
        d_i = draws[i]
        # ---- PREVISAO de i+1 usando estruturas de 0..i-1 (antes de somar i)?
        # usamos 0..i (i ja observado). entao: primeiro atualiza com i, depois
        # preve i+1. Para i+1 valido, i < n-1.
        # atualiza freq/cooc/rhythm com o sorteio i
        for a_idx, a in enumerate(d_i):
            freq[a] += 1
            if last_seen[a] >= 0:
                g = i - last_seen[a]
                gap_sum[a] += g; gap_cnt[a] += 1
            last_seen[a] = i
            for b in d_i[a_idx + 1:]:
                cooc[a, b] += 1; cooc[b, a] += 1
        if i < warm or i >= n - 1:
            continue
        N += 1
        alvo = set(draws[i + 1])
        fglob = freq[1:]
        for f in formulas:
            if f == "contagio":
                base = set()
                for d in d_i:
                    base |= _vizinhos(d)
                score = base
            elif f == "ritmo":
                atraso_rel = np.full(61, -1e9)
                for d in range(1, 61):
                    if gap_cnt[d] >= 3 and last_seen[d] >= 0:
                        media = gap_sum[d] / gap_cnt[d]
                        atraso_rel[d] = (i - last_seen[d]) - media
                score = list(np.argsort(-atraso_rel[1:]) + 1)
            elif f == "afinidade":
                aff = cooc[1:, 1:][:, [d - 1 for d in d_i]].sum(axis=1)
                score = list(np.argsort(-aff) + 1)
            for K in Ks:
                if f == "contagio":
                    pool = _preencher(score, fglob, K)
                else:
                    pool = set(int(x) for x in score[:K])
                ac = len(pool & alvo)
                res[f][K]["h3"] += ac >= 3
                res[f][K]["h4"] += ac >= 4
    return res, N, Ks, formulas


# ================================================ TESTAR
def testar(draws):
    print("\n" + "=" * 70)
    print("  FORMULAS NOVAS - cobertura walk-forward vs teorico + Bonferroni")
    print("=" * 70)
    res, N, Ks, formulas = avaliar(draws)
    ntests = len(formulas) * len(Ks) * 2
    zcrit = 2.94   # ~ Bonferroni 0.05/12 aprox
    print(f"\n  Testa {N} concursos. Baseline hipergeometrico exato.")
    print(f"  Corte Bonferroni ({ntests} testes): |z| > {zcrit:.2f}\n")
    print(f"  {'formula':<12}{'K':>4}{'>=3 obt':>10}{'>=3 teo':>10}{'z3':>7}"
          f"{'>=4 obt':>10}{'z4':>7}")
    print("  " + "-" * 55)
    achou = []
    for f in formulas:
        for K in Ks:
            o3 = res[f][K]["h3"] / N; o4 = res[f][K]["h4"] / N
            p3, p4 = _hiper(3, K), _hiper(4, K)
            z3 = (o3 - p3) / sqrt(p3 * (1 - p3) / N)
            z4 = (o4 - p4) / sqrt(p4 * (1 - p4) / N)
            if z3 > zcrit or z4 > zcrit:
                achou.append((f, K, max(z3, z4)))
            print(f"  {f:<12}{K:>4}{100*o3:>9.1f}%{100*p3:>9.2f}%{z3:>7.1f}"
                  f"{100*o4:>9.2f}%{z4:>7.1f}")
        print("  " + "-" * 55)
    if achou:
        print("  >> SOBREVIVEU a Bonferroni:")
        for f, K, z in achou:
            print(f"     {f} (K={K}): z={z:.1f}  -- investigar no M5!")
    else:
        print("  Nenhuma formula bate o teorico apos Bonferroni. Contagio, ritmo")
        print("  proprio e afinidade de rede: cobertura = tamanho do pool, como")
        print("  tudo ate agora. Testamos 3 rastreios ineditos - todos limpos.")
    return res, N, Ks, formulas, achou


# ================================================ STACK
def stack(draws, Ks=(15, 18)):
    print("\n" + "=" * 70)
    print("  STACK - une as 2 formulas mais complementares, cobertura vs teorico")
    print("=" * 70)
    n = len(draws)
    warm = max(200, int(n * 0.4))
    cooc = np.zeros((61, 61)); last_seen = np.full(61, -1, dtype=np.int64)
    gap_sum = np.zeros(61); gap_cnt = np.zeros(61); freq = np.zeros(61)
    N = 0
    hit = {K: 0 for K in Ks}
    for i in range(n):
        d_i = draws[i]
        for a_idx, a in enumerate(d_i):
            freq[a] += 1
            if last_seen[a] >= 0:
                gap_sum[a] += i - last_seen[a]; gap_cnt[a] += 1
            last_seen[a] = i
            for b in d_i[a_idx + 1:]:
                cooc[a, b] += 1; cooc[b, a] += 1
        if i < warm or i >= n - 1: continue
        N += 1
        alvo = set(draws[i + 1])
        aff = list(np.argsort(-cooc[1:, 1:][:, [d - 1 for d in d_i]].sum(axis=1)) + 1)
        atraso_rel = np.full(61, -1e9)
        for d in range(1, 61):
            if gap_cnt[d] >= 3:
                atraso_rel[d] = (i - last_seen[d]) - gap_sum[d] / gap_cnt[d]
        rit = list(np.argsort(-atraso_rel[1:]) + 1)
        for K in Ks:
            pool = set(int(x) for x in aff[:K//2]) | set(int(x) for x in rit[:K])
            pool = set(list(pool)[:K])
            hit[K] += len(pool & alvo) == 6
    print(f"\n  {'K':>4}{'fecha6(stack)':>15}{'teorico6':>12}")
    print("  " + "-" * 31)
    for K in Ks:
        print(f"  {K:>4}{100*hit[K]/N:>14.3f}%{100*_hiper(6,K):>11.3f}%")
    print("\n  Se stack nao supera teorico6, nao ha complementaridade real")
    print("  (sinergia=0, lei do MAPA confirmada mais uma vez).")
    return hit, N


# ================================================ CHUTE
def chute(draws):
    print("\n" + "=" * 70)
    print("  CHUTE - pool das formulas novas p/ o proximo concurso")
    print("=" * 70)
    n = len(draws)
    cooc = np.zeros((61, 61)); last_seen = np.full(61, -1, dtype=np.int64)
    gap_sum = np.zeros(61); gap_cnt = np.zeros(61); freq = np.zeros(61)
    for i in range(n):
        d_i = draws[i]
        for a_idx, a in enumerate(d_i):
            freq[a] += 1
            if last_seen[a] >= 0:
                gap_sum[a] += i - last_seen[a]; gap_cnt[a] += 1
            last_seen[a] = i
            for b in d_i[a_idx + 1:]:
                cooc[a, b] += 1; cooc[b, a] += 1
    d_last = draws[-1]
    aff = list(np.argsort(-cooc[1:, 1:][:, [d - 1 for d in d_last]].sum(axis=1)) + 1)
    atraso_rel = np.full(61, -1e9)
    for d in range(1, 61):
        if gap_cnt[d] >= 3:
            atraso_rel[d] = (n - 1 - last_seen[d]) - gap_sum[d] / gap_cnt[d]
    rit = list(np.argsort(-atraso_rel[1:]) + 1)
    pool = sorted(set(int(x) for x in aff[:9]) | set(int(x) for x in rit[:9]))
    # garante par consecutivo (payout)
    if not any(b - a == 1 for a, b in zip(pool, pool[1:])) and len(pool) >= 2:
        pool.append(pool[0] + 1 if pool[0] + 1 <= 60 else pool[0] - 1)
        pool = sorted(set(pool))
    print(f"\n  Ultimo sorteio: {' '.join(f'{d:02d}' for d in d_last)}")
    print(f"\n  Pool ({len(pool)}) = afinidade + ritmo proprio + par consecutivo:")
    print("    " + " ".join(f"{d:02d}" for d in pool))
    print("\n  AVISO: cobertura sem vantagem provada (ver --testar). Vantagem")
    print("  real = payout do consecutivo, nao previsao.")
    return pool


def salvar(testar_res):
    HF = Font(bold=True, color="FFFFFF"); HFIL = PatternFill("solid", fgColor="2A2440")
    AL = Alignment(horizontal="center")
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "FORMULAS_NOVAS"
    ws.append(["formula", "K", ">=3_obt", ">=3_teo", "z3", ">=4_obt", "z4"])
    for c in ws[1]: c.font = HF; c.fill = HFIL; c.alignment = AL
    if testar_res:
        res, N, Ks, formulas, _ = testar_res
        for f in formulas:
            for K in Ks:
                o3 = res[f][K]["h3"]/N; o4 = res[f][K]["h4"]/N
                p3, p4 = _hiper(3, K), _hiper(4, K)
                z3 = (o3-p3)/sqrt(p3*(1-p3)/N); z4 = (o4-p4)/sqrt(p4*(1-p4)/N)
                ws.append([f, K, round(o3,4), round(p3,4), round(z3,2),
                           round(o4,4), round(z4,2)])
    wb.save(os.path.join(RAIZ, "Resultado", "arch_relatorios", "ARCH_MODULO24_RELATORIO.xlsx"))


def main():
    reais, concs, draws = carregar()
    print(f"[dados] {len(concs)} concursos (arquivo LIMPO)")
    tudo = "--tudo" in sys.argv
    tr = None
    if "--testar" in sys.argv or tudo: tr = testar(draws)
    if "--stack" in sys.argv or tudo:  stack(draws)
    if "--chute" in sys.argv or tudo:  chute(draws)
    if not any(["--testar" in sys.argv, "--stack" in sys.argv,
                "--chute" in sys.argv, tudo]):
        print("\nUso: --testar | --stack | --chute | --tudo")
        return
    salvar(tr)
    print("\n[OK] ARCH_MODULO24_RELATORIO.xlsx")


if __name__ == "__main__":
    main()
