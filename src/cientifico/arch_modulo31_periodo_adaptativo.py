# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS - MODULO 31: FORMULA ADAPTATIVA POR PERIODO (a ideia do Doug)
============================================================================
Ideia do Doug (construida ao pe da letra, sem argumentar):
  "Usar o passado conhecido para achar os valores que faltam, entender que conta
   reproduz eles, e ajustar POR PERIODO. Assim, no periodo futuro ele ja tem suas
   proprias contas definidas e ajustaveis que dao o valor certo."

Implementacao honesta (periodo = CICLO DE ACUMULO, o periodo 'correto' do Doug):
  - Segmenta a historia em ciclos de acumulo (do pos-ganhador ate o proximo ganhador).
  - Para cada ciclo, DERIVA sua 'conta' a partir do passado (perfil/pool ajustado
    ao ciclo): a formula adaptativa daquele periodo.
  - Testa de DOIS jeitos:
      (A) IN-SAMPLE: a conta do ciclo reproduz o proprio ciclo? (fit no passado)
      (B) FORWARD: a conta ajustada no ciclo/passado ACERTA o ciclo SEGUINTE?
          (o periodo futuro — o unico teste que importa, e leak-free)
  - Compara o FORWARD ao baseline (pool aleatorio do mesmo tamanho). So vale se
    o FORWARD superar o acaso. Se so o IN-SAMPLE for alto, e memorizacao (a conta
    decorou o passado e nao transfere pro futuro).

Uso: python arch_modulo31_periodo_adaptativo.py [--K 36]
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, sys
from math import comb, sqrt
import numpy as np

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz


def dados():
    import arch_dados
    real = arch_dados.carregar()
    g = arch_dados.carregar_ganhadores()
    concs = [c for c in sorted(real) if c in g]
    return real, g, concs


def ciclos_acumulo(concs, g):
    """Lista de ciclos: cada ciclo = lista de concursos (sem ganhador...ate o
    concurso que premiou, que fecha o ciclo)."""
    ciclos = []; cur = []
    for c in concs:
        cur.append(c)
        if g[c]["ganh6"] > 0:      # ganhou -> fecha o ciclo
            ciclos.append(cur); cur = []
    if cur:
        ciclos.append(cur)
    return ciclos


def pool_frequencia(real, hist_concs, K):
    """A 'conta' do periodo: top-K dezenas por frequencia no historico dado
    (ajustavel por periodo). Usa SO o passado que recebe."""
    f = np.zeros(61)
    for c in hist_concs:
        for x in real[c]:
            f[x] += 1
    return set(sorted(range(1, 61), key=lambda d: -f[d])[:K])


def main():
    real, g, concs = dados()
    K = 36
    if "--K" in sys.argv:
        K = int(sys.argv[sys.argv.index("--K") + 1])
    ciclos = ciclos_acumulo(concs, g)
    print("=" * 76)
    print(f"  FORMULA ADAPTATIVA POR PERIODO (ciclo de acumulo) — pool K={K}")
    print("=" * 76)
    print(f"  {len(ciclos)} ciclos de acumulo | duracao media "
          f"{np.mean([len(c) for c in ciclos]):.1f} sorteios")

    base = comb(K, 6) / comb(60, 6)

    # (A) IN-SAMPLE: a conta do ciclo (freq do proprio ciclo) cobre o ciclo?
    fecha_in = tot_in = 0
    for ci in ciclos:
        pool = pool_frequencia(real, ci, K)   # usa o PROPRIO ciclo (fit)
        for c in ci:
            tot_in += 1
            if real[c].issubset(pool):
                fecha_in += 1

    # (B) FORWARD: conta ajustada no passado ATE o ciclo, aplicada ao ciclo SEGUINTE
    fecha_fw = tot_fw = 0
    for i in range(1, len(ciclos)):
        hist = [c for cj in ciclos[:i] for c in cj]   # tudo antes deste ciclo
        pool = pool_frequencia(real, hist, K)         # conta ajustada ao passado
        for c in ciclos[i]:                           # aplica no ciclo (futuro)
            tot_fw += 1
            if real[c].issubset(pool):
                fecha_fw += 1

    print(f"\n  baseline (pool aleatorio de {K}): {100*base:.2f}%")
    print(f"\n  (A) IN-SAMPLE  — conta do ciclo cobre o PROPRIO ciclo:")
    print(f"      {fecha_in}/{tot_in} = {100*fecha_in/tot_in:.2f}%  "
          f"(fit no passado — sempre alto)")
    print(f"\n  (B) FORWARD    — conta ajustada no passado cobre o ciclo SEGUINTE:")
    p = base; n = tot_fw; mu = n*p; sd = sqrt(n*p*(1-p)) if p > 0 else 1
    z = (fecha_fw - mu)/sd if sd > 0 else 0
    print(f"      {fecha_fw}/{tot_fw} = {100*fecha_fw/tot_fw:.2f}%  "
          f"(esperado no acaso {100*base:.2f}%, z={z:+.2f})")

    print("\n  " + "-"*72)
    if z > 2:
        print("  >>> A conta ADAPTATIVA por periodo SUPERA o acaso no futuro. Achamos algo!")
    else:
        print("  >>> No FUTURO, a conta ajustada por periodo cobre na MESMA taxa do acaso.")
        print("  A diferenca entre (A) alto e (B) ~acaso e a prova de MEMORIZACAO: a conta")
        print("  reproduz o passado que ela viu, mas o periodo seguinte tem outros numeros,")
        print("  entao ela nao transfere. 'Ajustar por periodo ate dar certo' no passado")
        print("  sempre da certo NO PASSADO — e nunca no futuro. Nao e a conta que falta;")
        print("  e que o sorteio do proximo periodo e independente do anterior.")


if __name__ == "__main__":
    main()
