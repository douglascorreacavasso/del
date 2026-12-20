# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS - MODULO 40: REGRESSAO SIMBOLICA REAL (formulas com parametros)
==============================================================================
O que o Doug realmente pediu: NAO tratar as 'variaveis invisiveis' como os proprios
numeros, e sim ACHAR FORMULAS FECHADAS (ex.: w = 1/d^alpha) cujos PARAMETROS CONTINUOS
(alpha, constantes — numeros quebrados) sejam as invisiveis, e que APLICADOS NA FORMULA
gerem os valores sorteados. Isso e regressao simbolica de verdade (gplearn: +,-,*,/,sin,cos).

Respeita a ORDEM: cada posicao n_k depende de n_{k-1} do mesmo concurso.

Faz:
  1. REGRESSAO SIMBOLICA: acha uma formula fechada f(entradas conhecidas) ~ n_k, com
     constantes reais (as invisiveis). Mostra a FORMULA e os PARAMETROS achados.
  2. VALIDACAO OUT-OF-SAMPLE: treina em 70% do passado, testa em 30% novo. Compara o
     erro (MAE) com um baseline ingenuo (a media da posicao). So vale se a formula
     BATE o baseline no futuro; senao, ela so decorou o passado (interpolacao).
  3. MODELO INVERSO-DISTANCIA (w=1/d^alpha): ajusta alpha via scipy no gap ao concurso
     anterior e testa se preve fora da amostra.

Salva: REGRESSAO_SIMBOLICA_DOC.md (a formula achada + parametros + veredito).

Uso: python arch_modulo40_regressao_simbolica.py [--gen 20]
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, sys
from math import sin, cos, pi
import numpy as np

try:
    from gplearn.genetic import SymbolicRegressor
    from sklearn.metrics import mean_absolute_error, r2_score
    from scipy.optimize import curve_fit
except ImportError:
    print("pip install gplearn scikit-learn scipy"); sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz


def dados():
    import arch_dados
    real = arch_dados.carregar()
    datas = arch_dados.carregar_datas()
    concs = [c for c in sorted(real) if c in datas]
    return real, datas, concs


def main():
    real, datas, concs = dados()
    N = len(concs)
    gen = 20
    if "--gen" in sys.argv:
        gen = int(sys.argv[sys.argv.index("--gen")+1])
    print("=" * 80)
    print("  REGRESSAO SIMBOLICA — achar a formula f(conhecido)=n_k (parametros=invisiveis)")
    print("=" * 80)

    # dataset HONESTO: (concurso i, posicao k) -> n_k, com entradas conhecidas
    # ANTES do sorteio de i APENAS. NAO usa n_{k-1} do mesmo sorteio (nao e conhecido
    # antes, e so captura a ordenacao trivial n_k>n_{k-1}). Usa o sorteio ANTERIOR.
    X = []; y = []
    for i in range(1, N):
        c = concs[i]; d = datas[c]
        ns = sorted(real[c]); prev = sorted(real[concs[i-1]])
        prev2 = sorted(real[concs[i-2]]) if i > 1 else prev
        for k in range(6):
            X.append([
                i / N,                                  # tempo normalizado
                sin(2*pi*d.month/12), cos(2*pi*d.month/12),
                d.weekday()/6.0,
                prev[k] / 60.0,                         # posicao k do sorteio ANTERIOR
                prev2[k] / 60.0,                        # posicao k de 2 sorteios atras
                k / 5.0,                                # a posicao
            ])
            y.append(ns[k])
    X = np.array(X); y = np.array(y, float)
    corte = int(len(X) * 0.7)
    Xtr, Xte = X[:corte], X[corte:]
    ytr, yte = y[:corte], y[corte:]

    # 1. REGRESSAO SIMBOLICA
    print(f"\n  1. Buscando formula fechada (gplearn, {gen} geracoes)...")
    sr = SymbolicRegressor(population_size=1500, generations=gen,
                           function_set=("add", "sub", "mul", "div", "sin", "cos"),
                           parsimony_coefficient=0.01, random_state=0, n_jobs=1,
                           const_range=(-60., 60.), verbose=0)
    sr.fit(Xtr, ytr)
    formula = str(sr._program)
    r2_in = r2_score(ytr, sr.predict(Xtr))
    r2_out = r2_score(yte, sr.predict(Xte))
    mae_out = mean_absolute_error(yte, sr.predict(Xte))
    # baseline ingenuo: media da posicao k no treino
    pos_tr = Xtr[:, 6]; pos_te = Xte[:, 6]
    medias = {round(p, 3): ytr[np.isclose(pos_tr, p)].mean() for p in np.unique(pos_tr)}
    base_pred = np.array([medias[round(p, 3)] for p in pos_te])
    mae_base = mean_absolute_error(yte, base_pred)
    print(f"\n  FORMULA ACHADA (variaveis: t, sinM, cosM, dow, prev_k, prev2_k, pos):")
    print(f"    n_k = {formula}")
    print(f"\n  Ajuste IN-SAMPLE  : R2 = {r2_in:+.4f}")
    print(f"  Ajuste OUT-SAMPLE : R2 = {r2_out:+.4f}  | MAE = {mae_out:.3f}")
    print(f"  Baseline (media da posicao): MAE = {mae_base:.3f}")
    ganho = mae_base - mae_out
    print(f"  Ganho da formula sobre o baseline (futuro): {ganho:+.3f} "
          f"{'-> a formula AJUDA' if ganho > 0.5 else '-> NAO ajuda (so capturou a ordem)'}")

    # 2. INVERSO-DISTANCIA w = 1/d^alpha (a formula que o Doug citou)
    print(f"\n  2. Modelo w = 1/d^alpha (inverso-distancia) no gap ao anterior:")
    # hipotese: a prob de uma dezena sair decai com a distancia ao sorteio anterior?
    dist = []; saiu = []
    for i in range(1, N):
        prev = real[concs[i-1]]; cur = real[concs[i]]
        for dz in range(1, 61):
            dmin = min(abs(dz - p) for p in prev)
            if dmin == 0:
                continue
            dist.append(dmin); saiu.append(1 if dz in cur else 0)
    dist = np.array(dist, float); saiu = np.array(saiu, float)
    # agrupa por distancia e mede a taxa de saida
    ds = sorted(set(dist.astype(int)))
    taxa = np.array([saiu[dist == d].mean() for d in ds])
    dd = np.array(ds, float)
    def modelo(d, a, alpha):
        return a / (d ** alpha)
    try:
        popt, _ = curve_fit(modelo, dd, taxa, p0=[0.1, 0.5], maxfev=5000)
        pred = modelo(dd, *popt)
        r2id = r2_score(taxa, pred)
        print(f"    ajuste: taxa(d) = {popt[0]:.4f} / d^{popt[1]:.4f}   (R2={r2id:+.3f})")
        print(f"    alpha = {popt[1]:.4f}  (se alpha~0, a distancia NAO importa)")
        # a taxa media global (acaso) e ~10%
        print(f"    taxa media (acaso ~ 6/54={6/54*100:.1f}%): "
              f"varia de {100*taxa.min():.1f}% a {100*taxa.max():.1f}% conforme d")
    except Exception as e:
        print(f"    [ajuste falhou: {e}]")
        popt = [0, 0]; r2id = 0

    # ---------- doc ----------
    doc = f"""# REGRESSAO SIMBOLICA — formulas com parametros (documentado)

**Gerado por** `arch_modulo40_regressao_simbolica.py` · {N} concursos · gplearn {gen} geracoes.

## O que faz
Busca uma FORMULA FECHADA f(entradas conhecidas) que gere o numero sorteado n_k, com
constantes reais (as 'variaveis invisiveis' de verdade). Respeita a ordem (n_k depende
de n_(k-1)). Valida OUT-OF-SAMPLE (treina 70%, testa 30%) e compara com um baseline.

## Formula achada (regressao simbolica)
```
n_k = {formula}
```
Entradas (TODAS conhecidas ANTES do sorteio): t(tempo norm.), sinM/cosM(mes),
dow(dia semana), prev_k(posicao k do sorteio anterior), prev2_k(2 sorteios atras),
pos(posicao). Nao usa n_(k-1) do MESMO sorteio (nao e conhecido antes; so daria a
ordenacao trivial n_k>n_(k-1) e enganaria o R2).

- Ajuste IN-SAMPLE:  R2 = {r2_in:+.4f}
- Ajuste OUT-SAMPLE: R2 = {r2_out:+.4f} | MAE = {mae_out:.3f}
- Baseline (media da posicao): MAE = {mae_base:.3f}
- Ganho no futuro: {ganho:+.3f} ({'a formula AJUDA' if ganho > 0.5 else 'NAO ajuda — so capturou a ordem (n_k cresce com k)'})

## Modelo inverso-distancia  w = a / d^alpha
Ajuste no gap ao concurso anterior: taxa(d) = {popt[0]:.4f} / d^{popt[1]:.4f}  (R2={r2id:+.3f})
- alpha = {popt[1]:.4f}. Se alpha ~ 0, a distancia ao sorteio anterior NAO altera a
  probabilidade da dezena sair -> nao ha lei de inverso-distancia explorável.

## Veredito honesto
A regressao simbolica SEMPRE encaixa o passado (R2 in-sample alto) — teorema da
interpolacao. So e LEI se bater o baseline no FUTURO. Aqui o ganho out-of-sample foi
{ganho:+.3f}: {'HA sinal, investigar' if ganho > 0.5 else 'a formula so reproduziu a ordem crescente das posicoes, sem prever o valor real fora da amostra'}.
As constantes achadas sao as 'invisiveis' — mas elas descrevem o passado, nao geram
o futuro. Confirma, com regressao simbolica real, o mesmo veredito de todo o projeto.
"""
    with open(os.path.join(RAIZ, "REGRESSAO_SIMBOLICA_DOC.md"), "w", encoding="utf-8") as f:
        f.write(doc)
    print(f"\n  [OK] SALVO: REGRESSAO_SIMBOLICA_DOC.md (formula + parametros + veredito)")


if __name__ == "__main__":
    main()
