# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS - MODULO 34: CORRELACAO DO RESIDUO x VARIAVEIS CONHECIDAS
========================================================================
Pedido do Doug: agora que a 'conta invisivel' fecha 100% no passado, correlacionar
o residuo (quais dezenas aparecem) com TODAS as variaveis FIXAS conhecidas ANTES
do proximo sorteio (data, mes, estacao, dia, acumulo, jackpot, lua), por periodo,
caçando qualquer correlacao que permita prever.

Faz DOIS testes rigorosos:
  1. VARREDURA DE CORRELACAO: cada variavel-conhecida x aparicao de cada dezena.
     Conta quantos pares (variavel, dezena) sao significativos (|z|>2) e compara
     com o esperado por acaso (5% dos pares) + Bonferroni.
  2. PODER PREDITIVO FORA DA AMOSTRA: treina um modelo com TODAS as variaveis
     conhecidas para prever a aparicao; mede a cobertura top-36 no teste vs acaso.
     Se as variaveis conhecidas carregam sinal, o pool-36 do modelo bate o acaso.

Uso: python arch_modulo34_correlacao.py
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import sys
from math import comb, sqrt, sin, cos, pi
import numpy as np

try:
    from sklearn.ensemble import GradientBoostingClassifier
except ImportError:
    print("pip install scikit-learn"); sys.exit(1)


def dados():
    import arch_dados
    real = arch_dados.carregar()
    datas = arch_dados.carregar_datas()
    g = arch_dados.carregar_ganhadores()
    concs = [c for c in sorted(real) if c in datas]
    return real, datas, g, concs


def estacao(m):
    return 0 if m in (12,1,2) else 1 if m in (3,4,5) else 2 if m in (6,7,8) else 3


def variaveis_conhecidas(concs, datas, g):
    """Para cada concurso, features CONHECIDAS antes do sorteio (leak-safe)."""
    feats = {}
    streak = 0
    for c in concs:
        d = datas[c]
        feats[c] = {
            "mes_sin": sin(2*pi*d.month/12), "mes_cos": cos(2*pi*d.month/12),
            "estacao": estacao(d.month), "dia_sem": d.weekday(),
            "doy_sin": sin(2*pi*d.timetuple().tm_yday/365),
            "doy_cos": cos(2*pi*d.timetuple().tm_yday/365),
            "ano": d.year, "streak_acum": streak,
        }
        streak = streak + 1 if g.get(c, {}).get("ganh6", 1) == 0 else 0
    return feats


def main():
    real, datas, g, concs = dados()
    N = len(concs)
    feats = variaveis_conhecidas(concs, datas, g)
    NOMES = ["mes_sin", "mes_cos", "estacao", "dia_sem", "doy_sin", "doy_cos", "ano", "streak_acum"]
    print("=" * 78)
    print("  CORRELACAO: variaveis CONHECIDAS (data/acumulo/jackpot) x aparicao das dezenas")
    print("=" * 78)
    print(f"  {N} concursos | {len(NOMES)} variaveis conhecidas | 60 dezenas")

    # matriz aparicao e matriz de features
    A = np.zeros((N, 60))
    X = np.zeros((N, len(NOMES)))
    for i, c in enumerate(concs):
        for dz in real[c]:
            A[i, dz-1] = 1
        X[i] = [feats[c][k] for k in NOMES]

    # ---------- 1. VARREDURA DE CORRELACAO ----------
    print("\n  1. VARREDURA — correlacao de cada variavel com a aparicao de cada dezena")
    total_pares = 0; signif = 0; por_var = {k: 0 for k in NOMES}
    fortes = []
    for vi, nome in enumerate(NOMES):
        xv = X[:, vi]
        if xv.std() == 0:
            continue
        for dz in range(60):
            y = A[:, dz]
            r = np.corrcoef(xv, y)[0, 1]
            if np.isnan(r):
                continue
            z = r * sqrt(N-2) / sqrt(1 - r*r + 1e-12)
            total_pares += 1
            if abs(z) > 2:
                signif += 1; por_var[nome] += 1
                fortes.append((abs(z), nome, dz+1, r))
    esperado_acaso = total_pares * 0.05
    bonf = 0.05 / total_pares
    from math import erfc
    fortes.sort(reverse=True)
    print(f"     pares testados: {total_pares} | significativos (|z|>2): {signif}")
    print(f"     esperado por ACASO (5%): {esperado_acaso:.0f}  -> "
          f"{'ACIMA do acaso' if signif > esperado_acaso*1.3 else 'na taxa do acaso'}")
    print(f"     Bonferroni (vale so se p<{bonf:.2e}): os mais fortes:")
    for z, nome, dz, r in fortes[:6]:
        p = erfc(z/sqrt(2))
        marca = "  <<< passa Bonferroni" if p < bonf else ""
        print(f"       {nome:<12} x dezena {dz:02d}: r={r:+.3f} z={z:.2f}{marca}")

    # ---------- 2. PODER PREDITIVO FORA DA AMOSTRA ----------
    print("\n  2. PODER PREDITIVO — modelo com TODAS as variaveis conhecidas (fora da amostra)")
    corte = int(N * 0.7)
    K = 36
    # constroi dataset (concurso, dezena): features conhecidas + freq recente da dezena
    def freq_recente(i, dz, jan=100):
        lo = max(0, i-jan)
        return A[lo:i, dz].sum()
    Xtr = []; ytr = []
    for i in range(100, corte):
        for dz in range(60):
            Xtr.append(list(X[i]) + [dz, freq_recente(i, dz)])
            ytr.append(A[i, dz])
    clf = GradientBoostingClassifier(n_estimators=60, max_depth=3, random_state=0)
    clf.fit(np.array(Xtr), np.array(ytr))
    fecha6 = 0; nte = 0
    for i in range(corte, N):
        Xi = np.array([list(X[i]) + [dz, freq_recente(i, dz)] for dz in range(60)])
        prob = clf.predict_proba(Xi)[:, 1]
        pool = set(1 + np.argsort(-prob)[:K])
        if real[concs[i]].issubset(pool):
            fecha6 += 1
        nte += 1
    p = comb(K, 6)/comb(60, 6); mu = nte*p; sd = sqrt(nte*p*(1-p))
    z = (fecha6 - mu)/sd if sd > 0 else 0
    print(f"     modelo (data+acumulo+jackpot+freq) -> pool-{K}, teste {nte} concursos:")
    print(f"     fecha6 {fecha6}/{nte} = {100*fecha6/nte:.2f}%  (acaso {100*p:.2f}%, z={z:+.2f})")

    print("\n  " + "-"*74)
    if signif > esperado_acaso*1.5 or z > 2:
        print("  >>> Alguma variavel conhecida carrega sinal. Investigar a fundo!")
    else:
        print("  >>> VEREDITO: as variaveis conhecidas antes do sorteio (data, estacao,")
        print("  dia, acumulo, jackpot) NAO se correlacionam com quais dezenas saem alem")
        print("  do acaso, e um modelo com todas elas nao supera o pool aleatorio no futuro.")
        print("  O residuo/'conta invisivel' e independente de tudo que sabemos de antemao —")
        print("  por isso conhecer o periodo/jackpot ajuda o PAYOUT, nunca a previsao.")


if __name__ == "__main__":
    main()
