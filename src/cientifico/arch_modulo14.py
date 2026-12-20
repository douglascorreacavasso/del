# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS — MÓDULO 14: VALIDAÇÕES OUSADAS E GANANCIOSAS
==============================================================
Ataca os 2 objetivos com estratégias mais agressivas de cruzamento
e validação, todas com controle anti-ilusão embutido.

OBJETIVO 1 (grupos que formam os 6) — estratégias novas:
  1. POOL HÍBRIDO  [--hibrido]
     Combina quentes + atrasadas + vizinhança num pool dinâmico.
     Testa vários pesos, mede cobertura futura vs aleatório.

  2. ENSEMBLE MULTI-JANELA  [--ensemble]
     6 chutes de janelas diferentes; mede se a UNIÃO cobre os 6
     e o tamanho real da união (elas se sobrepõem?).

OBJETIVO 2 (pool pequeno com os 6) — mais agressivo:
  3. POOL ADAPTATIVO POR REGIME  [--regime]
     Muda o pool conforme o "regime" do momento (alta/baixa
     repetição). Testa se pool específico por regime supera fixo.

  4. OTIMIZAÇÃO GANANCIOSA DO POOL  [--ganancioso]
     Constrói o pool dezena a dezena, cada uma escolhida para
     maximizar cobertura no treino. Mede overfitting no teste.

VALIDAÇÃO CRUZADA PESADA:
  5. VALIDAÇÃO TOTAL  [--validar]
     Pega qualquer pool candidato e roda: walk-forward, k-fold,
     bootstrap, permutação, controle aleatório — tudo de uma vez,
     com veredito na escala de evidência.

Uso: python arch_modulo14.py --hibrido | --ensemble | --regime
                            | --ganancioso | --validar | --tudo
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, sys, re, json, math
from collections import Counter
from math import comb
from datetime import datetime

try:
    import numpy as np
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
except ImportError:
    print("pip install openpyxl numpy"); sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
PRIM = {2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59}


def carregar():
    cam = os.path.join(RAIZ, "dados_sena", "saida_tratada.xlsx")
    if not os.path.isfile(cam):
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


def freq_passado(reais, concs, i, jan):
    f = np.zeros(61)
    for j in range(max(0, i-jan), i):
        for x in reais[concs[j]]: f[x] += 1
    return f


# ═══════════ 1. POOL HÍBRIDO ════════════════════════════════════════════════

def pool_hibrido(reais, concs):
    print("\n" + "="*70)
    print("  1. POOL HÍBRIDO — quentes + atrasadas + vizinhança (objetivo 1)")
    print("="*70)
    CORTE = int(len(concs) * 0.7)
    n_te = len(concs) - CORTE
    rng = np.random.default_rng(14)

    def montar(i, K, w_freq, w_atraso):
        freq = freq_passado(reais, concs, i, 100)
        atraso = np.zeros(61)
        for d in range(1, 61):
            for j in range(i-1, max(0, i-150), -1):
                if d in reais[concs[j]]: atraso[d] = i-j; break
        fz = (freq-freq.mean())/(freq.std()+1e-9)
        az = (atraso-atraso.mean())/(atraso.std()+1e-9)
        score = w_freq*fz + w_atraso*az
        return set(sorted(range(1, 61), key=lambda d: -score[d])[:K])

    print(f"\n  {'pesos (freq/atraso)':<22} {'pool':>5} {'cobre6':>8} {'vs acaso':>9}")
    for wf, wa in [(1.0, 0.0), (0.7, 0.3), (0.5, 0.5), (0.3, 0.7), (0.0, 1.0)]:
        for K in [30, 40]:
            fecha = sum(1 for i in range(CORTE, len(concs))
                        if reais[concs[i]].issubset(montar(i, K, wf, wa)))
            cob = fecha/n_te
            base = comb(K,6)/comb(60,6)
            flag = "★" if cob > base*1.5 else ""
            print(f"  freq={wf} atraso={wa} K={K:<3} {K:>5} {100*cob:>7.2f}% {100*base:>8.2f}% {flag}")
    print(f"\n  Se nenhum ★: misturar quentes e atrasadas não supera o acaso.")
    print(f"  A cobertura depende do tamanho K, não da mistura (limite mat.).")


# ═══════════ 2. ENSEMBLE MULTI-JANELA ═══════════════════════════════════════

def ensemble_multijanela(reais, concs):
    print("\n" + "="*70)
    print("  2. ENSEMBLE MULTI-JANELA — 6 chutes, a UNIÃO cobre os 6? (obj 1)")
    print("="*70)
    CORTE = int(len(concs) * 0.7)
    n_te = len(concs) - CORTE

    def chute(i, jan, k=6):
        f = freq_passado(reais, concs, i, jan)
        return set(sorted(range(1, 61), key=lambda d: -f[d])[:k])

    print(f"\n  Testando uniões de janelas diferentes:\n")
    print(f"  {'janelas':<28} {'k/janela':>9} {'união~':>7} {'cobre6':>8}")
    for janelas, k in [([20,40,60,80,100,150], 6), ([20,50,100,200,400,800], 6),
                       ([10,30,50], 10), ([50,150,300], 12)]:
        tam = 0; fecha = 0
        for i in range(CORTE, len(concs)):
            uni = set()
            for jan in janelas: uni |= chute(i, jan, k)
            tam += len(uni)
            if reais[concs[i]].issubset(uni): fecha += 1
        tam_m = tam/n_te
        cob = fecha/n_te
        base = comb(int(tam_m),6)/comb(60,6) if tam_m >= 6 else 0
        flag = "★" if cob > base*1.5 else ""
        print(f"  {str(janelas)[:26]:<28} {k:>9} {tam_m:>7.0f} {100*cob:>7.1f}% {flag}")
    print(f"\n  Problema: janelas parecidas geram chutes parecidos (união pequena).")
    print(f"  Janelas MUITO diferentes → união grande → cobre mais, mas = acaso.")


# ═══════════ 3. POOL ADAPTATIVO POR REGIME ══════════════════════════════════

def pool_por_regime(reais, concs):
    print("\n" + "="*70)
    print("  3. POOL ADAPTATIVO POR REGIME — pool muda com o momento (obj 2)")
    print("="*70)
    CORTE = int(len(concs) * 0.7)

    # regime = repetição com concurso anterior
    def regime(i):
        if i == 0: return "neutro"
        rep = len(reais[concs[i]] & reais[concs[i-1]])
        return "alta" if rep >= 2 else ("baixa" if rep == 0 else "neutro")

    # aprende pool ideal por regime NO TREINO
    freq_regime = {"alta": np.zeros(61), "baixa": np.zeros(61), "neutro": np.zeros(61)}
    for i in range(1, CORTE):
        r = regime(i-1)  # regime do concurso ANTERIOR prevê o atual
        for x in reais[concs[i]]: freq_regime[r][x] += 1
    pools = {r: set(sorted(range(1,61), key=lambda d:-freq_regime[r][d])[:30])
             for r in freq_regime}

    # testa no futuro
    fecha = n = 0
    for i in range(CORTE, len(concs)):
        r = regime(i-1)
        if reais[concs[i]].issubset(pools[r]): fecha += 1
        n += 1
    cob = fecha/n
    base = comb(30,6)/comb(60,6)
    # VERIFICAÇÃO EMBUTIDA: permuta os regimes (mata falso positivo)
    rng = np.random.default_rng(1)
    perm = []
    regs_te = [regime(i-1) for i in range(CORTE, len(concs))]
    for _ in range(300):
        rr = regs_te.copy(); rng.shuffle(rr)
        f = sum(1 for k, i in enumerate(range(CORTE, len(concs)))
                if reais[concs[i]].issubset(pools[rr[k]]))
        perm.append(f/n)
    p_perm = (np.array(perm) >= cob).mean()
    print(f"\n  Pool de 30 específico por regime: {100*cob:.2f}%")
    print(f"  Pool fixo de 30: {100*base:.2f}%")
    print(f"  Permutação dos regimes: p={p_perm:.3f}")
    if cob > base*1.3 and p_perm < 0.05:
        print(f"  ★ REAL: regime carrega informação (passa permutação!)")
    elif cob > base*1.3:
        print(f"  ~ REFUTADO: parece melhor mas o ganho some ao embaralhar")
        print(f"    os regimes (p={p_perm:.2f}). É ilusão, não sinal.")
    else:
        print(f"  Regime não melhora — a repetição passada não prevê o pool.")


# ═══════════ 4. OTIMIZAÇÃO GANANCIOSA ═══════════════════════════════════════

def otimizacao_gananciosa(reais, concs):
    print("\n" + "="*70)
    print("  4. OTIMIZAÇÃO GANANCIOSA — pool construído dezena a dezena (obj 2)")
    print("="*70)
    CORTE = int(len(concs) * 0.7)

    # gulosa: escolhe dezenas que maximizam cobertura NO TREINO
    treino = [reais[concs[i]] for i in range(CORTE)]
    pool = set()
    print(f"\n  Construindo pool guloso (maximiza cobertura no treino)...")
    for _ in range(30):
        melhor_d = None; melhor_ganho = -1
        for d in range(1, 61):
            if d in pool: continue
            teste = pool | {d}
            cob = sum(1 for jogo in treino if jogo.issubset(teste))
            if cob > melhor_ganho:
                melhor_ganho = cob; melhor_d = d
        pool.add(melhor_d)

    # cobertura treino vs teste (mede overfitting)
    cob_tr = sum(1 for i in range(CORTE) if reais[concs[i]].issubset(pool))/CORTE
    cob_te = sum(1 for i in range(CORTE, len(concs)) if reais[concs[i]].issubset(pool))/(len(concs)-CORTE)
    base = comb(30,6)/comb(60,6)
    print(f"\n  Pool guloso de 30: {sorted(pool)}")
    print(f"  Cobertura TREINO: {100*cob_tr:.2f}%")
    print(f"  Cobertura TESTE:  {100*cob_te:.2f}%")
    print(f"  Baseline fixo:    {100*base:.2f}%")
    if cob_te > cob_tr * 0.8:
        print(f"  Generaliza! (teste perto do treino)")
    else:
        print(f"  ✗ OVERFITTING: treino {100*cob_tr:.1f}% mas teste {100*cob_te:.1f}%.")
        print(f"    O pool guloso decora o passado, não prevê o futuro.")


# ═══════════ 5. VALIDAÇÃO TOTAL ═════════════════════════════════════════════

def validacao_total(reais, concs):
    print("\n" + "="*70)
    print("  5. VALIDAÇÃO TOTAL — todos os testes num pool candidato")
    print("="*70)
    CORTE = int(len(concs) * 0.7)
    # candidato: pool de 30 mais frequentes
    freq = np.zeros(61)
    for c in concs[:CORTE]:
        for x in reais[c]: freq[x] += 1
    pool = set(sorted(range(1,61), key=lambda d:-freq[d])[:30])
    n_te = len(concs) - CORTE
    rng = np.random.default_rng(14)

    print(f"\n  Candidato: pool de 30 mais frequentes")
    # walk-forward
    wf = sum(1 for i in range(CORTE, len(concs)) if reais[concs[i]].issubset(pool))/n_te
    # k-fold
    folds = []
    K = 8; bloco = len(concs)//K
    for k in range(K):
        seg = range(k*bloco, min((k+1)*bloco, len(concs)))
        c = sum(1 for i in seg if reais[concs[i]].issubset(pool))/len(list(seg))
        folds.append(c)
    # bootstrap
    boot = []
    idx_te = list(range(CORTE, len(concs)))
    for _ in range(500):
        s = rng.choice(idx_te, len(idx_te), replace=True)
        boot.append(np.mean([reais[concs[i]].issubset(pool) for i in s]))
    ic = (np.percentile(boot,2.5), np.percentile(boot,97.5))
    # aleatório
    rand = []
    for _ in range(500):
        pa = set(rng.choice(range(1,61),30,replace=False))
        rand.append(sum(1 for i in range(CORTE,len(concs)) if reais[concs[i]].issubset(pa))/n_te)
    z = (wf-np.mean(rand))/(np.std(rand)+1e-9)

    print(f"\n  Walk-forward:  {100*wf:.2f}%")
    print(f"  K-fold (8):    {100*np.mean(folds):.2f}% ± {100*np.std(folds):.2f}")
    print(f"  Bootstrap IC95: [{100*ic[0]:.2f}%, {100*ic[1]:.2f}%]")
    print(f"  vs aleatório:  {100*np.mean(rand):.2f}% (z={z:+.2f})")
    print(f"\n  VEREDITO (escala de evidência):")
    if abs(z) < 1:
        print(f"    INCONCLUSIVO/nulo — pool de 30 = aleatório de 30 (esperado)")
    elif z > 2:
        print(f"    ROBUSTO — supera o acaso (investigar!)")
    else:
        print(f"    INCONCLUSIVO — sinal fraco")


def main():
    reais, concs = carregar()
    print(f"[dados] {len(concs)} concursos")
    tudo = "--tudo" in sys.argv
    if "--hibrido" in sys.argv or tudo: pool_hibrido(reais, concs)
    if "--ensemble" in sys.argv or tudo: ensemble_multijanela(reais, concs)
    if "--regime" in sys.argv or tudo: pool_por_regime(reais, concs)
    if "--ganancioso" in sys.argv or tudo: otimizacao_gananciosa(reais, concs)
    if "--validar" in sys.argv or tudo: validacao_total(reais, concs)
    if not tudo and not any(x in sys.argv for x in
        ["--hibrido","--ensemble","--regime","--ganancioso","--validar"]):
        print("\nUso: --hibrido | --ensemble | --regime | --ganancioso | --validar | --tudo")


if __name__ == "__main__":
    main()
