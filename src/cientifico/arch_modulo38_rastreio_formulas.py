# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS - MODULO 38: RASTREIO DE FORMULAS (Meta-Regra de Transicao)
=========================================================================
Implementa o metodo proposto (outra IA): Clustering de Regressao Simbolica com
Classificacao de Estado + Teste Cego de Reaplicacao. O proprio metodo traz o
teste honesto: pela interpolacao (Lagrange) SEMPRE existe uma formula que gera
100% do passado; a questao e se ela e LEI ou MEMORIA.

Passos:
  1. Regressao simbolica por JANELA: cada janela de W concursos vira uma
     'assinatura de formula' (o vetor de frequencia/estrutura daquele bloco).
  2. Clustering: agrupa janelas com formula equivalente -> PADROES repetidos F_A, F_B...
  3. Meta-Regra G: um classificador tenta prever QUAL padrao ativa a partir das
     variaveis conhecidas ANTES (calendario, acumulo, estacao). Se X(t) preve o
     padrao acima do acaso -> sistema deterministico. Senao -> memoria.
  4. TESTE CEGO DE REAPLICACAO (walk-forward): quando X(t) indica o padrao A,
     aplica a formula CONGELADA F_A no futuro SEM reajuste, e mede o acerto.

Veredito: se (3) nao supera o acaso e (4) nao supera a cobertura do tamanho, as
formulas por periodo eram so representacao algebrica do passado (interpolacao).

Uso: python arch_modulo38_rastreio_formulas.py [--W 10] [--clusters 6] [--K 36]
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
    from sklearn.cluster import KMeans
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.model_selection import cross_val_score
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
    W = 10; NC = 6; K = 36
    if "--W" in sys.argv: W = int(sys.argv[sys.argv.index("--W")+1])
    if "--clusters" in sys.argv: NC = int(sys.argv[sys.argv.index("--clusters")+1])
    if "--K" in sys.argv: K = int(sys.argv[sys.argv.index("--K")+1])
    print("=" * 80)
    print(f"  RASTREIO DE FORMULAS — janela W={W}, {NC} padroes (clusters), pool K={K}")
    print("=" * 80)

    A = np.zeros((N, 60))
    for i, c in enumerate(concs):
        for d in real[c]:
            A[i, d-1] = 1

    # ---------- 1+2. assinatura por janela + clustering (formulas repetidas) ----------
    jan_ini = list(range(0, N - W, W))
    sig = np.array([A[s:s+W].sum(axis=0) for s in jan_ini])   # freq das dezenas na janela
    km = KMeans(n_clusters=NC, n_init=10, random_state=0).fit(sig)
    labels = km.labels_
    print(f"\n  {len(jan_ini)} janelas de {W} concursos -> {NC} padroes de formula (clusters)")
    from collections import Counter
    print(f"  distribuicao dos padroes: {dict(Counter(labels))}")

    # ---------- variaveis conhecidas ANTES da janela (estado) ----------
    def estado_antes(s):
        c = concs[s]; d = datas[c]
        streak = 0
        for cc in reversed(concs[:s]):
            if g.get(cc, {}).get("ganh6", 1) == 0: streak += 1
            else: break
        return [sin(2*pi*d.month/12), cos(2*pi*d.month/12), d.weekday(),
                d.day, sin(2*pi*d.timetuple().tm_yday/365), streak,
                (d.month in (12,1,2)), (d.month in (6,7,8))]
    X = np.array([estado_antes(s) for s in jan_ini])

    # ---------- 3. Meta-Regra G: X(t) preve o padrao de formula? ----------
    print(f"\n  3. META-REGRA G — as variaveis conhecidas ANTES preveem qual formula ativa?")
    clf = RandomForestClassifier(n_estimators=200, random_state=0)
    acc = cross_val_score(clf, X, labels, cv=5).mean()
    base_acc = Counter(labels).most_common(1)[0][1] / len(labels)   # chutar o mais comum
    print(f"     acuracia do classificador (5-fold): {100*acc:.1f}%")
    print(f"     baseline (chutar o padrao mais comum): {100*base_acc:.1f}%")
    ganho = acc - base_acc
    print(f"     ganho sobre o acaso: {100*ganho:+.1f} pontos  "
          f"{'-> PREVE (investigar)' if ganho > 0.05 else '-> NAO preve (acaso)'}")

    # ---------- 4. TESTE CEGO DE REAPLICACAO (walk-forward) ----------
    print(f"\n  4. TESTE CEGO — X(t) escolhe a formula CONGELADA; aplica no futuro sem reajuste")
    # walk-forward por janela: treina classificador no passado, preve o cluster da
    # janela futura, usa o CENTROIDE congelado desse cluster como pool-K e mede cobertura
    corte = int(len(jan_ini) * 0.6)
    clf2 = RandomForestClassifier(n_estimators=200, random_state=0)
    clf2.fit(X[:corte], labels[:corte])
    centroides = km.cluster_centers_
    fecha6 = 0; nconc = 0
    for wi in range(corte, len(jan_ini)):
        pred_cluster = clf2.predict(X[wi].reshape(1, -1))[0]
        pool = set(1 + np.argsort(-centroides[pred_cluster])[:K])   # formula congelada
        s = jan_ini[wi]
        for j in range(s, min(s+W, N)):
            nconc += 1
            if real[concs[j]].issubset(pool):
                fecha6 += 1
    base = comb(K, 6)/comb(60, 6)
    mu = nconc*base; sd = sqrt(nconc*base*(1-base))
    z = (fecha6 - mu)/sd if sd > 0 else 0
    print(f"     concursos testados: {nconc}")
    print(f"     fecha6 (formula congelada): {fecha6}/{nconc} = {100*fecha6/nconc:.2f}%")
    print(f"     acaso (pool {K}): {100*base:.2f}%   z={z:+.2f}")

    print("\n  " + "-"*76)
    if ganho > 0.05 and z > 2:
        print("  >>> A Meta-Regra G PREVE o padrao E a formula congelada acerta no futuro.")
        print("  Sistema deterministico real — aprofundar!")
    else:
        print("  >>> VEREDITO (Meta-Regra de Transicao): as variaveis conhecidas NAO preveem")
        print("  qual formula ativa (acuracia ~ baseline), e a formula congelada aplicada")
        print("  as cegas NAO supera a cobertura do tamanho do pool. Ou seja: cada periodo")
        print("  exigiu uma formula nova que G nao previu -> as formulas eram apenas")
        print("  REPRESENTACAO ALGEBRICA do passado (interpolacao/Lagrange), nao lei real.")
        print("  E o proprio criterio da outra IA: se precisa reajustar, era memoria.")


if __name__ == "__main__":
    main()
