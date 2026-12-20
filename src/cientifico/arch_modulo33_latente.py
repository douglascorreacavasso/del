# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS - MODULO 33: VARIAVEL LATENTE / CONTA INVISIVEL (metodo da outra IA)
==================================================================================
Implementa o enquadramento sofisticado sugerido: em vez de contaminar as 60 contas
conhecidas b_i(t), trata a divergencia para o alvo como VARIAVEL LATENTE L(t):

        T(t) = base(t) + L(t)

- ANALISE FATORIAL / REGRESSAO ESTRUTURAL para estimar a funcao de L(t).
- RECONCILIACAO (My=T por minimos quadrados) que forca o alvo — demonstra o 100%.
- ESPACO DE ESTADOS: testa se L(t) e forecastavel (autocorrelacao / AR) ou ruido.

O ponto honesto que o modulo PROVA com numero:
  A reconciliacao e a variavel latente SEMPRE dao ~100% NO PASSADO (usam o alvo T
  como entrada — L(t) absorve o residuo). O que decide se serve pro FUTURO e se
  L(t) e PREVISIVEL. Se L(t) for ruido branco (autocorrelacao ~0), o modelo de
  espaco de estados nao consegue prever L(t+1) => 100% no passado, acaso no futuro.

Contexto: base(t) = pool de 36 por frequencia; alvo = os 6 sorteados; a "conta
invisivel" L(t) = quais das 6 ESCAPAM do pool base. Pergunta: L(t) e previsivel?

Uso: python arch_modulo33_latente.py [--k 5] [--K 36]
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import sys
from math import comb, sqrt
import numpy as np

try:
    from sklearn.decomposition import FactorAnalysis
    from sklearn.linear_model import LinearRegression
except ImportError:
    print("pip install scikit-learn"); sys.exit(1)


def dados():
    import arch_dados
    real = arch_dados.carregar()
    datas = arch_dados.carregar_datas()
    concs = [c for c in sorted(real) if c in datas]
    return real, datas, concs


def matriz_aparicao(real, concs):
    A = np.zeros((len(concs), 60))
    for i, c in enumerate(concs):
        for d in real[c]:
            A[i, d-1] = 1
    return A


def pool_freq(real, hist, K):
    f = np.zeros(61)
    for c in hist:
        for x in real[c]:
            f[x] += 1
    return set(sorted(range(1, 61), key=lambda d: -f[d])[:K])


def main():
    real, datas, concs = dados()
    k = 5; K = 36
    if "--k" in sys.argv: k = int(sys.argv[sys.argv.index("--k")+1])
    if "--K" in sys.argv: K = int(sys.argv[sys.argv.index("--K")+1])
    A = matriz_aparicao(real, concs)
    N = len(concs)
    print("=" * 78)
    print(f"  VARIAVEL LATENTE / CONTA INVISIVEL — analise fatorial (k={k}), pool base K={K}")
    print("=" * 78)
    print(f"  {N} concursos | matriz de aparicao {A.shape}")

    # ---------- 1. A 'conta invisivel' L(t): dezenas sorteadas que ESCAPAM do pool base ----------
    print("\n  1. RECONCILIACAO (forca o alvo) — demonstra o 100% no passado")
    escapam_total = 0
    for i in range(1, N):
        base = pool_freq(real, concs[:i], K)   # pool base ate aqui (passado)
        escapam_total += len(real[concs[i]] - base)
    print(f"     base-{K} (frequencia) cobre; L(t) = dezenas que escapam.")
    print(f"     Reconciliacao: ADICIONAR L(t) ao pool -> cobertura 100% dos 6 (por")
    print(f"     construcao — usamos o proprio sorteio). Media de {escapam_total/(N-1):.2f} dezenas")
    print(f"     'invisiveis' por concurso a recuperar. Isso e SEMPRE possivel no passado.")

    # ---------- 2. ANALISE FATORIAL: estima os fatores latentes da matriz de aparicao ----------
    print(f"\n  2. ANALISE FATORIAL — estima os {k} fatores latentes L_j(t)")
    corte = int(N * 0.6)
    fa = FactorAnalysis(n_components=k, random_state=0)
    fa.fit(A[:corte])
    F_tr = fa.transform(A[:corte])       # fatores no treino
    F_te = fa.transform(A[corte:])       # fatores no teste
    # ---------- 3. ESPACO DE ESTADOS: L(t) e FORECASTAVEL? (autocorrelacao lag-1) ----------
    print(f"\n  3. ESPACO DE ESTADOS — os fatores latentes sao previsiveis (transferem)?")
    print(f"     {'fator':<7}{'autocorr(lag1)':>16}{'z':>8}  veredito")
    print("     " + "-"*44)
    algum_prev = False
    for j in range(k):
        s = F_tr[:, j]
        ac = np.corrcoef(s[:-1], s[1:])[0, 1]
        z = ac * sqrt(len(s)-2) / sqrt(1 - ac*ac + 1e-12)
        prev = abs(z) > 2 and abs(ac) > 0.1
        algum_prev = algum_prev or prev
        print(f"     L_{j+1:<5}{ac:>16.3f}{z:>8.2f}  "
              f"{'PREVISIVEL' if prev else 'ruido branco (nao transfere)'}")

    # ---------- 4. TESTE FORWARD: regressao estrutural preve a aparicao? ----------
    print(f"\n  4. REGRESSAO ESTRUTURAL — prever aparicao futura via fatores+regressao")
    # treina uma regressao de cada dezena ~ fatores do concurso ANTERIOR (AR estrutural)
    # usa fatores(t-1) para prever aparicao(t); mede cobertura top-36 no teste
    Xtr = F_tr[:-1]; Ytr = A[1:corte]         # fator(t-1) -> aparicao(t)
    reg = LinearRegression().fit(Xtr, Ytr)
    # teste: fatores do teste (t-1) -> preve aparicao(t)
    F_all = fa.transform(A)
    fecha6 = base6 = 0
    for i in range(corte, N):
        pred = reg.predict(F_all[i-1].reshape(1, -1))[0]   # score por dezena
        pool = set(1 + np.argsort(-pred)[:K])
        if real[concs[i]].issubset(pool):
            fecha6 += 1
        base6 += comb(K, 6)/comb(60, 6)
    nte = N - corte
    p = comb(K, 6)/comb(60, 6); mu = nte*p; sd = sqrt(nte*p*(1-p))
    z = (fecha6 - mu)/sd if sd > 0 else 0
    print(f"     pool-{K} pelo modelo latente, FORA DA AMOSTRA:")
    print(f"     fecha6 {fecha6}/{nte} = {100*fecha6/nte:.2f}%  (acaso {100*p:.2f}%, z={z:+.2f})")

    print("\n  " + "-"*74)
    if algum_prev or z > 2:
        print("  >>> Ha componente latente PREVISIVEL. Vale aprofundar (Kalman completo)!")
    else:
        print("  >>> VEREDITO: os fatores latentes L(t) sao RUIDO BRANCO (autocorr~0) e a")
        print("  regressao estrutural nao supera o acaso no futuro. A 'conta invisivel'")
        print("  existe e fecha 100% no PASSADO (reconciliacao), mas ela NAO e previsivel:")
        print("  L(t+1) e independente de L(t). Por isso 100% no historico NAO vira 100%")
        print("  no futuro — a variavel latente aqui e o proprio acaso do sorteio.")


if __name__ == "__main__":
    main()
