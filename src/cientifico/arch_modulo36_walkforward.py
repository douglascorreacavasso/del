# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS - MODULO 36: WALK-FORWARD OUT-OF-SAMPLE COM VARIAVEIS EXOGENAS
============================================================================
O teste DEFINITIVO pedido: regressao com variaveis exogenas X(t) validada por
JANELA DESLIZANTE (expanding window), estritamente out-of-sample, focando no
GRUPO de ~30 dezenas que contem os 6 (nao nos 6 isolados).

  X(t) exogenas (CONHECIDAS antes do sorteio): dia, mes, dia-da-semana, dia-do-ano,
       streak de acumulo, jackpot (proxy), premio/ganhador anterior, prev_ganhador.
  + por dezena: frequencia recente (as 'tecnicas mais provaveis por periodo') e atraso.

  Validacao cega: treina em 1..k, preve o pool-K do concurso k+1 (out-of-sample),
  avanca a janela e repete por todo o historico (re-treino periodico p/ ser viavel).

  Metrica: taxa media fora da amostra do pool-K conter os 6, vs acaso C(K,6)/C(60,6):
       K=30 -> 1.19% | K=36 -> 3.89% | K=40 -> 7.67%
  Se superar o acaso estatisticamente (z>2), registra sinal; senao, confirma ausencia.

Uso: python arch_modulo36_walkforward.py [--refit 100]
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
    from sklearn.linear_model import LogisticRegression
except ImportError:
    print("pip install scikit-learn"); sys.exit(1)


def dados():
    import arch_dados
    real = arch_dados.carregar()
    datas = arch_dados.carregar_datas()
    g = arch_dados.carregar_ganhadores()
    concs = [c for c in sorted(real) if c in datas]
    return real, datas, g, concs


def main():
    real, datas, g, concs = dados()
    N = len(concs)
    refit = 100
    if "--refit" in sys.argv:
        refit = int(sys.argv[sys.argv.index("--refit")+1])
    print("=" * 80)
    print("  WALK-FORWARD OUT-OF-SAMPLE — regressao exogena, foco no grupo de 30/36")
    print("=" * 80)

    # matriz de aparicao
    A = np.zeros((N, 60), dtype=float)
    for i, c in enumerate(concs):
        for d in real[c]:
            A[i, d-1] = 1.0

    # exogenas por concurso (conhecidas ANTES do sorteio i)
    Xexo = np.zeros((N, 9))
    streak = 0
    for i, c in enumerate(concs):
        d = datas[c]
        doy = d.timetuple().tm_yday
        prem_ant = g.get(concs[i-1], {}).get("premio6", 0.0) if i > 0 else 0.0
        pg = 1.0 if (i > 0 and g.get(concs[i-1], {}).get("ganh6", 0) > 0) else 0.0
        Xexo[i] = [sin(2*pi*d.month/12), cos(2*pi*d.month/12), d.weekday(), d.day,
                   sin(2*pi*doy/365), cos(2*pi*doy/365), streak,
                   np.log1p(prem_ant), pg]
        streak = streak + 1 if g.get(c, {}).get("ganh6", 1) == 0 else 0

    # frequencia recente e atraso por dezena, no tempo i (usa so passado)
    def freq(i, jan):
        lo = max(0, i-jan)
        return A[lo:i].sum(axis=0)
    def atraso(i):
        at = np.full(60, i, dtype=float)
        for d in range(60):
            col = A[:i, d]
            nz = np.nonzero(col)[0]
            if len(nz):
                at[d] = i - nz[-1]
        return at

    # constroi linha de features para (concurso i, dezena d)
    def features_concurso(i):
        f100 = freq(i, 100); f300 = freq(i, 300); at = atraso(i)
        rows = np.zeros((60, 9 + 4))
        rows[:, :9] = Xexo[i]
        rows[:, 9] = np.arange(1, 61)          # identidade da dezena
        rows[:, 10] = f100
        rows[:, 11] = f300
        rows[:, 12] = at
        return rows

    start = 500
    Ks = [30, 36, 40]
    fecha = {k: 0 for k in Ks}
    nte = 0
    clf = None
    # cache incremental de treino
    for i in range(start, N):
        # re-treino periodico: usa TODO o passado (1..i-1), estritamente out-of-sample
        if (i - start) % refit == 0:
            Xtr = []; ytr = []
            # amostra concursos passados para treino (todos, mas subamostra p/ velocidade)
            passo = max(1, (i-1)//1200)   # limita ~1200 concursos no treino
            for j in range(100, i, passo):
                Xtr.append(features_concurso(j)); ytr.append(A[j])
            Xtr = np.vstack(Xtr); ytr = np.concatenate(ytr)
            Xtr = np.nan_to_num(Xtr, nan=0.0, posinf=0.0, neginf=0.0)
            # padroniza (media/desvio do treino) p/ a logistica convergir bem
            _mu = Xtr.mean(axis=0); _sd = Xtr.std(axis=0); _sd[_sd == 0] = 1.0
            Xtr = (Xtr - _mu) / _sd
            clf = LogisticRegression(max_iter=500, C=1.0)
            clf.fit(Xtr, ytr)
        # previsao out-of-sample do concurso i
        Xi = np.nan_to_num(features_concurso(i), nan=0.0, posinf=0.0, neginf=0.0)
        Xi = (Xi - _mu) / _sd
        prob = clf.predict_proba(Xi)[:, 1]
        ordem = np.argsort(-prob)
        real_i = real[concs[i]]
        for k in Ks:
            pool = set(1 + ordem[:k])
            if real_i.issubset(pool):
                fecha[k] += 1
        nte += 1

    print(f"\n  Testados {nte} concursos out-of-sample ({concs[start]}-{concs[-1]}), "
          f"re-treino a cada {refit}.\n")
    print(f"  {'K':>4}{'fecha6 modelo':>16}{'%':>9}{'acaso%':>9}{'z':>8}  veredito")
    print("  " + "-" * 60)
    for k in Ks:
        base = comb(k, 6) / comb(60, 6)
        mu = nte * base; sd = sqrt(nte * base * (1 - base))
        z = (fecha[k] - mu) / sd if sd > 0 else 0
        vd = "SINAL (z>2)!" if z > 2 else "sem sinal (acaso)"
        print(f"  {k:>4}{fecha[k]:>16}{100*fecha[k]/nte:>8.2f}%{100*base:>8.2f}%{z:>+8.2f}  {vd}")

    print("\n  " + "-" * 76)
    if any((fecha[k] - nte*comb(k,6)/comb(60,6)) / sqrt(nte*comb(k,6)/comb(60,6)) > 2 for k in Ks):
        print("  >>> Ha configuracao com SINAL out-of-sample. Registrar e aprofundar!")
    else:
        print("  >>> VEREDITO DEFINITIVO: no walk-forward cego, o pool-30/36/40 montado por")
        print("  regressao com as variaveis exogenas conhecidas (data/premio/acumulo) +")
        print("  frequencia recente NAO supera o acaso. Confirmada a ausencia de sinal")
        print("  preditivo nessas variaveis — a cobertura vem do TAMANHO do pool, so.")


if __name__ == "__main__":
    main()
