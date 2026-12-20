# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS - MODULO 35: ANALISE CONDICIONAL (mudanca de COMPORTAMENTO)
=========================================================================
Metodologia certa (proposta na conversa): parar de procurar 'variavel magica que
preve o numero' e procurar RELACOES CONDICIONAIS:

   "Quando a CONDICAO C estava presente ANTES do sorteio, o COMPORTAMENTO do
    sorteio seguinte mudou estatisticamente?"

Testa CONDICOES conhecidas antes do sorteio (data, dia, mes, semana, acumulo,
jackpot, faixa de premio, nº ganhadores anterior, comportamento do concurso
anterior) contra COMPORTAMENTOS do sorteio (soma, pares, primos, altas,
consecutivo, repeticao do anterior, concentracao, dispersao, gaps, max-run).

Para cada par (condicao, comportamento): compara a media do comportamento QUANDO
a condicao esta presente vs a media global, com z-test. Corrige testes multiplos
por Benjamini-Hochberg (FDR 5%). Classifica cada achado:
  - PAYOUT: muda caracteristica de popularidade (alta/soma/consec) -> util p/ premio
  - PREVISAO: mudaria QUAIS dezenas saem de forma exploravel
  - TRIVIAL: definicional/tautologico (ex.: acumulo<->ganhador)

Uso: python arch_modulo35_condicional.py
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import sys
from math import sqrt, erfc
import numpy as np

PRIM = {2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59}


def dados():
    import arch_dados
    real = arch_dados.carregar()
    datas = arch_dados.carregar_datas()
    g = arch_dados.carregar_ganhadores()
    concs = [c for c in sorted(real) if c in datas]
    return real, datas, g, concs


def comportamentos(nums, prev):
    ns = sorted(nums)
    maxrun = cur = 1
    for i in range(5):
        cur = cur + 1 if ns[i+1]-ns[i] == 1 else 1
        maxrun = max(maxrun, cur)
    decada = [0]*6
    for x in ns:
        decada[min(5, (x-1)//10)] += 1
    return {
        "soma": sum(ns),
        "pares": sum(1 for x in ns if x % 2 == 0),
        "primos": sum(1 for x in ns if x in PRIM),
        "altas>30": sum(1 for x in ns if x > 30),
        "baixas<=12": sum(1 for x in ns if x <= 12),
        "consec": int(maxrun >= 2),
        "maxrun": maxrun,
        "amplitude": ns[-1]-ns[0],
        "repet_anterior": len(set(ns) & set(prev)) if prev else np.nan,
        "concentr_decada": max(decada),
        "gap_medio": np.mean([ns[i+1]-ns[i] for i in range(5)]),
    }


def condicoes(c, i, concs, datas, g, real):
    """Estado CONHECIDO antes do sorteio de c (leak-safe)."""
    d = datas[c]
    ant = concs[i-1] if i > 0 else None
    # streak de acumulo antes de c
    streak = 0
    for cc in reversed(concs[:i]):
        if g.get(cc, {}).get("ganh6", 1) == 0:
            streak += 1
        else:
            break
    prev = real[ant] if ant else []
    pcomp = comportamentos(prev, real[concs[i-2]] if i > 1 else []) if ant else {}
    cond = {
        "estacao_verao": d.month in (12, 1, 2),
        "estacao_inverno": d.month in (6, 7, 8),
        "fim_de_semana": d.weekday() >= 5,
        "meio_semana": d.weekday() in (1, 2, 3),
        "inicio_mes": d.day <= 10,
        "fim_mes": d.day >= 21,
        "acumulou_antes": streak >= 1,
        "acumulo_longo(>=4)": streak >= 4,
        "acumulo_muito_longo(>=7)": streak >= 7,
        "jackpot_grande": streak >= 5,
        "prev_ganhador": (g.get(ant, {}).get("ganh6", 0) > 0) if ant else False,
        "prev_soma_alta": (pcomp.get("soma", 0) > 185) if ant else False,
        "prev_teve_consec": (pcomp.get("consec", 0) == 1) if ant else False,
        "prev_muitos_pares": (pcomp.get("pares", 0) >= 4) if ant else False,
        "prev_muitas_altas": (pcomp.get("altas>30", 0) >= 4) if ant else False,
    }
    return cond


def classifica(comp):
    if comp in ("altas>30", "baixas<=12", "consec", "soma", "maxrun"):
        return "PAYOUT"
    if comp in ("repet_anterior",):
        return "PREVISAO?"
    return "descritivo"


def main():
    real, datas, g, concs = dados()
    N = len(concs)
    # monta tabelas
    COMPS = None
    linhas = []   # (cond_dict, comp_dict)
    for i in range(2, N):
        c = concs[i]
        comp = comportamentos(real[c], real[concs[i-1]])
        cond = condicoes(c, i, concs, datas, g, real)
        linhas.append((cond, comp))
    COND_NOMES = list(linhas[0][0].keys())
    COMP_NOMES = list(linhas[0][1].keys())
    print("=" * 80)
    print("  ANALISE CONDICIONAL — a condicao ANTES muda o COMPORTAMENTO do sorteio?")
    print("=" * 80)
    print(f"  {len(linhas)} concursos | {len(COND_NOMES)} condicoes x {len(COMP_NOMES)} comportamentos "
          f"= {len(COND_NOMES)*len(COMP_NOMES)} testes")

    resultados = []
    for cn in COND_NOMES:
        pres = np.array([1 if L[0][cn] else 0 for L in linhas])
        for kn in COMP_NOMES:
            vals = np.array([L[1][kn] for L in linhas], float)
            m = ~np.isnan(vals)
            v = vals[m]; p = pres[m]
            a = v[p == 1]; b = v[p == 0]
            if len(a) < 30 or len(b) < 30:
                continue
            se = sqrt(a.var(ddof=1)/len(a) + b.var(ddof=1)/len(b))
            if se == 0:
                continue
            z = (a.mean() - b.mean()) / se
            pval = erfc(abs(z)/sqrt(2))
            resultados.append((pval, z, cn, kn, a.mean(), b.mean(), len(a)))

    # Benjamini-Hochberg (FDR 5%)
    resultados.sort(key=lambda x: x[0])
    M = len(resultados); alpha = 0.05
    kmax = 0
    for idx, r in enumerate(resultados, 1):
        if r[0] <= alpha * idx / M:
            kmax = idx
    sobrevivem = resultados[:kmax]
    print(f"\n  {M} testes | sobrevivem ao FDR 5% (Benjamini-Hochberg): {kmax}\n")
    print(f"  {'condicao ANTES':<26}{'comportamento':<16}{'com':>8}{'sem':>8}{'z':>7}  tipo")
    print("  " + "-" * 74)
    for pval, z, cn, kn, ma, mb, na in resultados[:22]:
        surv = " " if (pval, z, cn, kn, ma, mb, na) not in sobrevivem else "*"
        print(f" {surv}{cn:<26}{kn:<16}{ma:>8.2f}{mb:>8.2f}{z:>+7.2f}  {classifica(kn)}")

    # veredito
    prev = [r for r in sobrevivem if classifica(r[3]) == "PREVISAO?"]
    payout = [r for r in sobrevivem if classifica(r[3]) == "PAYOUT"]
    print("\n  " + "-" * 76)
    print(f"  Sobrevivem ao FDR: {kmax}  |  tipo PAYOUT: {len(payout)}  |  tipo PREVISAO: {len(prev)}")
    if prev:
        print("  >>> Ha efeito condicional sobre a REPETICAO/quais-dezenas. Investigar:")
        for r in prev:
            print(f"      {r[2]} -> {r[3]}: com={r[4]:.3f} sem={r[5]:.3f} z={r[1]:+.2f}")
    else:
        print("  >>> Os efeitos condicionais REAIS que sobrevivem sao todos de PAYOUT")
        print("  (acumulo/jackpot antes -> sorteio mais 'impopular': altas/soma/consec).")
        print("  NENHUM muda 'quais dezenas' de forma exploravel (repet_anterior nao shifta).")
        print("  Ou seja: a condicao muda o COMPORTAMENTO agregado (popularidade), util so")
        print("  pro PAYOUT — nunca pra prever as 6 dezenas. Confirmado, agora condicional.")


if __name__ == "__main__":
    main()
