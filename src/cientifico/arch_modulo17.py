# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS — MÓDULO 17: MÉTODOS AGRESSIVOS E ADAPTATIVOS
==============================================================
Métodos de busca mais inteligentes e agressivos que ainda não foram
tentados — que se adaptam, votam, e aprendem qual estratégia usar.
Registram acertos (filosofia do M16), não só refutam.

MÉTODOS NOVOS:
  1. META-CAMPEÃO ADAPTATIVO  [--meta]
     A cada concurso, usa o método que MAIS acertou nos últimos N.
     O sistema troca de estratégia sozinho conforme o que vem
     funcionando. (aprendizado online)

  2. VOTAÇÃO / CONSENSO  [--votacao]
     Dezenas que aparecem no topo de VÁRIAS janelas ao mesmo tempo.
     O consenso entre métodos independentes.

  3. ANTI-REPETIÇÃO  [--anti]
     Aposta em dezenas quentes que NÃO saíram nos últimos concursos
     (a ideia de que uma dezena "descansa" e volta).

  4. MOMENTUM  [--momentum]
     Dezenas cuja frequência está ACELERANDO (saindo cada vez mais).
     Aposta na tendência de curto prazo.

  5. ENSEMBLE PONDERADO  [--ensemble]
     Combina todos os métodos com pesos proporcionais ao acerto
     histórico de cada um. Os bons pesam mais.

  6. BUSCA GENÉTICA DE PESOS  [--genetico]
     Evolui os pesos de combinação dos métodos para maximizar
     acerto no treino. Mede overfitting no teste (honesto).

Uso: python arch_modulo17.py --meta | --votacao | --anti | --momentum
                            | --ensemble | --genetico | --tudo
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, sys, re, json, math
from collections import Counter, defaultdict
from datetime import datetime

try:
    import numpy as np
    import openpyxl
    from openpyxl.styles import Font, PatternFill
except ImportError:
    print("pip install openpyxl numpy"); sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
PRIM = {2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59}


def carregar():
    cam = os.path.join(RAIZ, "dados_sena", "saida_tratada.xlsx")
    if not os.path.isfile(cam) or os.path.getsize(cam) < 500000:
        cam = os.path.join(RAIZ, "dados_sena", "saida_tratada.xlsx")
    wb = openpyxl.load_workbook(cam, read_only=True, data_only=True)
    ws = wb["MegasenaEpreCal"]
    reais = {}
    for r in list(ws.iter_rows(values_only=True))[1:]:
        try:
            c = int(r[0])
            n = set(int(x) for x in re.findall(r'\d{1,2}', str(r[2])) if 1 <= int(x) <= 60)
            if len(n) == 6: reais[c] = n
        except Exception: pass
    return reais, sorted(reais)


def freq_jan(reais, concs, i, jan):
    f = np.zeros(61)
    for j in range(max(0, i-jan), i):
        for x in reais[concs[j]]: f[x] += 1
    return f


def base_metodos(reais, concs):
    def quentes(jan):
        return lambda i: set(sorted(range(1,61), key=lambda d:-freq_jan(reais,concs,i,jan)[d])[:6])
    return {"q20": quentes(20), "q50": quentes(50), "q80": quentes(80), "q120": quentes(120)}


def avaliar(gerar, reais, concs, lo, hi):
    ac = []
    for i in range(lo, hi):
        try: ac.append(len(gerar(i) & reais[concs[i]]))
        except Exception: pass
    return np.array(ac) if ac else np.array([0])


def linha_resultado(nome, a, acaso=0.60):
    marca = "+" if a.mean() > acaso else " "
    return (f"  {nome:<20} média={a.mean():.3f}{marca} "
            f">=2:{100*(a>=2).mean():.1f}% >=3:{100*(a>=3).mean():.1f}% "
            f">=4:{100*(a>=4).mean():.1f}% melhor:{a.max()}")


# ═══════════ 1. META-CAMPEÃO ADAPTATIVO ═════════════════════════════════════

def meta_campeao(reais, concs):
    print("\n" + "="*70)
    print("  1. META-CAMPEÃO — troca de estratégia conforme o que funciona")
    print("="*70)
    metodos = base_metodos(reais, concs)
    CORTE = int(len(concs) * 0.6)
    hist = {k: [] for k in metodos}
    acertos = []
    trocas = Counter()
    for i in range(CORTE, len(concs)):
        if i > CORTE + 15:
            medias = {k: np.mean(hist[k][-15:]) for k in metodos}
            melhor = max(medias, key=medias.get)
        else:
            melhor = "q50"
        trocas[melhor] += 1
        acertos.append(len(metodos[melhor](i) & reais[concs[i]]))
        for k in metodos:
            hist[k].append(len(metodos[k](i) & reais[concs[i]]))
    a = np.array(acertos)
    print(f"\n{linha_resultado('meta-campeão', a)}")
    print(f"\n  Método escolhido ao longo do tempo:")
    for k, n in trocas.most_common():
        print(f"    {k}: usado {n}x ({100*n/len(acertos):.0f}%)")
    print(f"\n  O sistema ADAPTA a estratégia. Se a média supera o melhor")
    print(f"  método fixo, a adaptação agrega valor.")


# ═══════════ 2. VOTAÇÃO / CONSENSO ══════════════════════════════════════════

def votacao(reais, concs):
    print("\n" + "="*70)
    print("  2. VOTAÇÃO — dezenas no consenso de várias janelas")
    print("="*70)
    CORTE = int(len(concs) * 0.6)
    def gerar(i):
        votos = np.zeros(61)
        for jan in [10, 20, 30, 50, 80, 120]:
            f = freq_jan(reais, concs, i, jan)
            for d in sorted(range(1,61), key=lambda x:-f[x])[:10]:
                votos[d] += 1
        return set(sorted(range(1,61), key=lambda d:-votos[d])[:6])
    a = avaliar(gerar, reais, concs, CORTE, len(concs))
    print(f"\n{linha_resultado('votação', a)}")
    print(f"\n  Dezenas que várias janelas concordam = consenso robusto.")


# ═══════════ 3. ANTI-REPETIÇÃO ══════════════════════════════════════════════

def anti_repeticao(reais, concs):
    print("\n" + "="*70)
    print("  3. ANTI-REPETIÇÃO — quentes que 'descansaram'")
    print("="*70)
    CORTE = int(len(concs) * 0.6)
    print(f"\n  {'gap':<8} {'resultado'}")
    for gap in [2, 3, 5]:
        def gerar(i, g=gap):
            recentes = set()
            for j in range(max(0, i-g), i): recentes |= reais[concs[j]]
            f = freq_jan(reais, concs, i, 100)
            cand = [d for d in sorted(range(1,61), key=lambda x:-f[x]) if d not in recentes]
            return set(cand[:6])
        a = avaliar(gerar, reais, concs, CORTE, len(concs))
        print(f" {linha_resultado('gap='+str(gap), a)}")
    print(f"\n  Ideia: dezena quente que não saiu há N concursos 'volta'.")


# ═══════════ 4. MOMENTUM ════════════════════════════════════════════════════

def momentum(reais, concs):
    print("\n" + "="*70)
    print("  4. MOMENTUM — dezenas com frequência ACELERANDO")
    print("="*70)
    CORTE = int(len(concs) * 0.6)
    def gerar(i):
        f_curto = freq_jan(reais, concs, i, 15)
        f_longo = freq_jan(reais, concs, i, 60) / 4  # normaliza
        momentum = f_curto - f_longo  # positivo = acelerando
        return set(sorted(range(1,61), key=lambda d:-momentum[d])[:6])
    a = avaliar(gerar, reais, concs, CORTE, len(concs))
    print(f"\n{linha_resultado('momentum', a)}")
    print(f"\n  Aposta na tendência: dezenas saindo cada vez mais.")


# ═══════════ 5. ENSEMBLE PONDERADO ══════════════════════════════════════════

def ensemble_ponderado(reais, concs):
    print("\n" + "="*70)
    print("  5. ENSEMBLE PONDERADO — bons métodos pesam mais")
    print("="*70)
    metodos = base_metodos(reais, concs)
    CORTE = int(len(concs) * 0.6)
    meio = (CORTE + len(concs)) // 2
    # aprende pesos na 1a metade do teste
    pesos = {}
    for k, m in metodos.items():
        a = avaliar(m, reais, concs, CORTE, meio)
        pesos[k] = max(0.01, a.mean())
    tot = sum(pesos.values())
    pesos = {k: v/tot for k, v in pesos.items()}
    print(f"\n  Pesos aprendidos: " + ", ".join(f"{k}={v:.2f}" for k,v in pesos.items()))
    # aplica na 2a metade
    def gerar(i):
        score = np.zeros(61)
        for k, m in metodos.items():
            for d in m(i): score[d] += pesos[k]
        return set(sorted(range(1,61), key=lambda d:-score[d])[:6])
    a = avaliar(gerar, reais, concs, meio, len(concs))
    print(f"\n{linha_resultado('ensemble', a)}")
    print(f"  (testado em dados que NÃO foram usados para aprender os pesos)")


# ═══════════ 6. BUSCA GENÉTICA DE PESOS ═════════════════════════════════════

def genetico(reais, concs):
    print("\n" + "="*70)
    print("  6. BUSCA GENÉTICA — evolui pesos para maximizar acerto")
    print("="*70)
    metodos = base_metodos(reais, concs)
    nomes = list(metodos)
    CORTE = int(len(concs) * 0.6)
    meio = (CORTE + len(concs)) // 2
    rng = np.random.default_rng(17)

    def fitness(pesos, lo, hi):
        def gerar(i):
            score = np.zeros(61)
            for k, w in zip(nomes, pesos):
                for d in metodos[k](i): score[d] += w
            return set(sorted(range(1,61), key=lambda d:-score[d])[:6])
        return avaliar(gerar, reais, concs, lo, hi).mean()

    # evolução simples
    pop = [rng.random(len(nomes)) for _ in range(20)]
    print(f"\n  Evoluindo pesos (10 gerações)...")
    for ger in range(10):
        fits = [(fitness(p, CORTE, meio), p) for p in pop]
        fits.sort(key=lambda x: -x[0])
        pop = [p for _, p in fits[:10]]
        # reprodução
        while len(pop) < 20:
            a, b = rng.choice(len(pop[:10]), 2)
            filho = (pop[a] + pop[b])/2 + rng.normal(0, 0.1, len(nomes))
            pop.append(np.clip(filho, 0, 2))
    melhor = fits[0][1]
    fit_treino = fits[0][0]
    fit_teste = fitness(melhor, meio, len(concs))
    print(f"\n  Melhores pesos: " + ", ".join(f"{n}={w:.2f}" for n,w in zip(nomes,melhor)))
    print(f"  Fitness TREINO: {fit_treino:.3f}")
    print(f"  Fitness TESTE:  {fit_teste:.3f}")
    if fit_teste >= fit_treino * 0.95:
        print(f"  Generaliza! os pesos funcionam fora do treino.")
    else:
        print(f"  Overfitting: {fit_treino:.3f}→{fit_teste:.3f}. Os pesos")
        print(f"  decoraram o treino. (honesto: a evolução não achou sinal real)")


def main():
    reais, concs = carregar()
    print(f"[dados] {len(concs)} concursos | acaso ~0.60 acerto médio")
    tudo = "--tudo" in sys.argv
    if "--meta" in sys.argv or tudo: meta_campeao(reais, concs)
    if "--votacao" in sys.argv or tudo: votacao(reais, concs)
    if "--anti" in sys.argv or tudo: anti_repeticao(reais, concs)
    if "--momentum" in sys.argv or tudo: momentum(reais, concs)
    if "--ensemble" in sys.argv or tudo: ensemble_ponderado(reais, concs)
    if "--genetico" in sys.argv or tudo: genetico(reais, concs)
    if not tudo and not any(x in sys.argv for x in
        ["--meta","--votacao","--anti","--momentum","--ensemble","--genetico"]):
        print("\nUso: --meta | --votacao | --anti | --momentum | --ensemble")
        print("   | --genetico | --tudo")


if __name__ == "__main__":
    main()
