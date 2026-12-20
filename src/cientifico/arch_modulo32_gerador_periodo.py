# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS - MODULO 32: GERADOR CONDICIONADO AO PERIODO FUTURO (ideia do Doug)
=================================================================================
Ponto valido do Doug: o PERIODO do proximo concurso E conhecido de antemao pela
DATA dele (mes/estacao/dia-da-semana) e pelo ESTADO DE ACUMULO atual. Tudo isso
e leak-safe (conhecido antes do sorteio). Entao da pra gerar o 6 e o grupo de 36
usando SO os concursos passados do MESMO periodo do alvo.

Este modulo faz e VALIDA walk-forward (honesto):
  - Para cada concurso alvo c, descobre seu periodo (estacao pela data + faixa
    de acumulo atual). Usa SO concursos anteriores do mesmo periodo para montar:
      * pool6  = 6 dezenas mais frequentes daquele periodo
      * pool36 = 36 dezenas mais frequentes daquele periodo
  - Mede: acertos do pool6 e se o pool36 contem os 6.
  - Compara com o baseline (acaso) E com a versao GLOBAL (sem periodo), para ver
    se conhecer o periodo futuro AJUDA de verdade.

Uso: python arch_modulo32_gerador_periodo.py [--periodo estacao|mes|dia|acumulo|combo]
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import sys
from math import comb, sqrt
from collections import defaultdict
import numpy as np


def dados():
    import arch_dados
    real = arch_dados.carregar()
    datas = arch_dados.carregar_datas()
    g = arch_dados.carregar_ganhadores()
    concs = [c for c in sorted(real) if c in datas]   # precisa de data (periodo)
    return real, datas, g, concs


def estacao(m):
    return ("Verao" if m in (12, 1, 2) else "Outono" if m in (3, 4, 5)
            else "Inverno" if m in (6, 7, 8) else "Primavera")


def faixa_acum(streak):
    return "0-1" if streak <= 1 else "2-3" if streak <= 3 else "4-6" if streak <= 6 else "7+"


def periodo_de(c, datas, g, concs_ant, tipo):
    d = datas[c]
    if tipo == "estacao":
        return estacao(d.month)
    if tipo == "mes":
        return d.month
    if tipo == "dia":
        return d.weekday()
    if tipo == "acumulo":
        # streak de acumulo ANTES de c (leak-safe: resultado de c-1 ja conhecido)
        streak = 0
        for cc in reversed(concs_ant):
            if g.get(cc, {}).get("ganh6", 1) == 0:
                streak += 1
            else:
                break
        return faixa_acum(streak)
    if tipo == "combo":
        streak = 0
        for cc in reversed(concs_ant):
            if g.get(cc, {}).get("ganh6", 1) == 0:
                streak += 1
            else:
                break
        return (estacao(d.month), faixa_acum(streak))
    return "todos"


def freq_pool(real, cs, K):
    f = np.zeros(61)
    for c in cs:
        for x in real[c]:
            f[x] += 1
    return sorted(range(1, 61), key=lambda d: -f[d])[:K]


def main():
    real, datas, g, concs = dados()
    tipo = "estacao"
    if "--periodo" in sys.argv:
        tipo = sys.argv[sys.argv.index("--periodo") + 1]
    print("=" * 78)
    print(f"  GERADOR CONDICIONADO AO PERIODO FUTURO — periodo por '{tipo}' (walk-forward)")
    print("=" * 78)
    print(f"  {len(concs)} concursos com data ({concs[0]}-{concs[-1]})")

    MIN_HIST = 25            # min de concursos-do-mesmo-periodo p/ montar a conta
    start = 400              # comeca depois de acumular historico
    reg = {"periodo": {"h6": [], "c36": 0, "n": 0},
           "global":  {"h6": [], "c36": 0, "n": 0}}
    for i in range(start, len(concs)):
        c = concs[i]
        ant = concs[:i]
        # --- versao PERIODO (so mesmo periodo do alvo, conhecido pela data) ---
        per = periodo_de(c, datas, g, ant, tipo)
        mesmo = [cc for cc in ant if periodo_de(cc, datas, g, ant, tipo) == per]
        if len(mesmo) >= MIN_HIST:
            p6 = freq_pool(real, mesmo, 6); p36 = freq_pool(real, mesmo, 36)
            reg["periodo"]["h6"].append(len(set(p6) & real[c]))
            reg["periodo"]["c36"] += 1 if real[c].issubset(set(p36)) else 0
            reg["periodo"]["n"] += 1
        # --- versao GLOBAL (todo o passado, sem periodo) ---
        p6g = freq_pool(real, ant, 6); p36g = freq_pool(real, ant, 36)
        reg["global"]["h6"].append(len(set(p6g) & real[c]))
        reg["global"]["c36"] += 1 if real[c].issubset(set(p36g)) else 0
        reg["global"]["n"] += 1

    base6 = 0.6
    base36 = comb(36, 6) / comb(60, 6)
    print(f"\n  baseline acaso: pool6 media={base6:.3f} acertos | pool36 fecha6={100*base36:.2f}%\n")
    print(f"  {'versao':<10}{'n':>6}{'pool6 media':>13}{'pool36 fecha6':>15}{'z(fecha6)':>11}")
    print("  " + "-" * 56)
    for k in ["periodo", "global"]:
        r = reg[k]
        if r["n"] == 0:
            continue
        m6 = np.mean(r["h6"]); rate = r["c36"] / r["n"]
        mu = r["n"] * base36; sd = sqrt(r["n"] * base36 * (1 - base36))
        z = (r["c36"] - mu) / sd if sd > 0 else 0
        print(f"  {k:<10}{r['n']:>6}{m6:>13.3f}{100*rate:>14.2f}%{z:>+11.2f}")

    print("\n  " + "-" * 72)
    rp = reg["periodo"]; rg = reg["global"]
    if rp["n"]:
        dz = np.mean(rp["h6"]) - np.mean(rg["h6"])
        print(f"  Ganho do PERIODO vs GLOBAL no pool6: {dz:+.4f} acerto/concurso")
        print(f"  Ganho do PERIODO vs GLOBAL no fecha6: "
              f"{100*(rp['c36']/rp['n'] - rg['c36']/rg['n']):+.2f} pontos%")
        if np.mean(rp["h6"]) > base6 + 0.05 or (rp["c36"]/rp["n"]) > base36 * 1.3:
            print("  >>> Conhecer o periodo futuro AJUDOU acima do acaso. Investigar!")
        else:
            print("  >>> Conhecer o periodo futuro NAO ajudou: pool6 e pool36 ficam na")
            print("      taxa do acaso, e igual/pior que a versao global. A data do")
            print("      proximo e conhecida, mas os NUMEROS nao dependem dela — por isso")
            print("      condicionar ao periodo nao melhora a previsao (so o payout).")


if __name__ == "__main__":
    main()
