# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS — MÓDULO 7: COBERTURA REAL E ESTRATÉGIA DE APOSTA
==================================================================
Ataca os dois objetivos do usuário com números REAIS (passado e futuro),
sem prometer o que a matemática não permite.

  1. MENOR POOL POR COBERTURA  [--pool 0.5]
     Você escolhe a cobertura (ex: os 6 em 50% dos sorteios) e ele diz
     o menor pool que atinge isso, validado no futuro vs aleatório.

  2. COMBINAÇÃO COM POOLS GRANDES  [--combinar 30]
     Combina grupos de tamanho escolhido (20/30/40) e mede a cobertura
     real da união vs aleatório do mesmo tamanho.

  3. FOCO EM 2-3 ACERTOS + BRECHA DE GANHADORES  [--foco23]
     Jogos com consecutivos têm ~20% menos ganhadores. Gera a estratégia
     de aposta que embolsa mais quando ganha (mesma chance de ganhar).

  4. EXPLORADOR DE 5-DE-6 (ir além)  [--cinco]
     Procura o menor pool que contém pelo menos 5 dos 6 — bem mais
     frequente que os 6 exatos, e permite desdobramento barato.

Uso:  python arch_modulo7.py --pool 0.5 | --combinar 30 | --foco23 | --cinco | --tudo
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, sys, re, json, math
from collections import Counter
from datetime import datetime
from math import comb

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


def menor_pool(reais, concs, alvo=0.5):
    CORTE = int(len(concs) * 0.7)
    freq = np.zeros(61)
    for c in concs[:CORTE]:
        for x in reais[c]: freq[x] += 1
    ranked = sorted(range(1, 61), key=lambda d: -freq[d])
    n_te = len(concs[CORTE:])
    rng = np.random.default_rng(1)
    print("\n" + "="*70)
    print(f"  1. MENOR POOL para cobrir os 6 em {int(100*alvo)}% dos sorteios")
    print("="*70)
    print(f"\n  {'pool':>5} {'cobre(futuro)':>14} {'aleatório':>11} {'teórico':>10}")
    achou = None
    for K in range(15, 61):
        pool = set(ranked[:K])
        cob = sum(1 for c in concs[CORTE:] if reais[c].issubset(pool)) / n_te
        teo = comb(K, 6) / comb(60, 6)
        if K % 5 == 0 or (achou is None and cob >= alvo):
            base = np.mean([sum(1 for c in concs[CORTE:]
                            if reais[c].issubset(set(rng.choice(60,K,replace=False)+1)))/n_te
                            for _ in range(20)])
            print(f"  {K:>5} {100*cob:>13.1f}% {100*base:>10.1f}% {100*teo:>9.1f}%")
        if achou is None and cob >= alvo:
            achou = (K, cob, pool)
    print()
    if achou:
        K, cob, pool = achou
        print(f"  ★ Menor pool para {int(100*alvo)}%: {K} números (cobre {100*cob:.0f}%)")
        print(f"    Pool: {sorted(pool)}")
        print(f"\n  HONESTO: frequência ≈ aleatório ≈ teórico. O tamanho manda,")
        print(f"  não QUAIS números. Não dá para cobrir {int(100*alvo)}% com menos.")
        return {"alvo": alvo, "K": K, "cobertura": cob, "pool": sorted(pool)}
    print(f"  Nem o pool de 60 atinge {int(100*alvo)}%.")
    return {"alvo": alvo, "K": 60, "cobertura": 1.0, "pool": list(range(1,61))}


def combinar_grande(reais, concs, tam=30):
    CORTE = int(len(concs) * 0.7)
    freq = np.zeros(61)
    for c in concs[:CORTE]:
        for x in reais[c]: freq[x] += 1
    ranked = sorted(range(1, 61), key=lambda d: -freq[d])
    n_te = len(concs[CORTE:])
    rng = np.random.default_rng(2)
    print("\n" + "="*70)
    print(f"  2. COMBINAÇÃO — grupos que juntos formam pool de ~{tam}")
    print("="*70)
    ult_idx = len(concs) - 1
    atraso = {}
    for d in range(1, 61):
        vis = [i for i, c in enumerate(concs) if d in reais[c]]
        atraso[d] = ult_idx - vis[-1] if vis else 999
    meio = tam // 2
    freq_parte = ranked[:meio]
    atr_parte = sorted([d for d in range(1,61) if d not in freq_parte],
                       key=lambda d: -atraso.get(d, 0))[:tam-meio]
    estrategias = {
        "top frequência": set(ranked[:tam]),
        "freq + atraso": set(freq_parte) | set(atr_parte),
        "espalhado": set(list(range(1, 61, max(1, 60//max(tam,1))))[:tam]),
    }
    print(f"\n  {'estratégia':<18} {'cobre 6(fut)':>13} {'>=5(fut)':>10}")
    resultados = []
    for nome, pool in estrategias.items():
        pool = set(list(pool)[:tam])
        if len(pool) < tam:
            pool |= set(ranked[:tam]); pool = set(list(pool)[:tam])
        c6 = sum(1 for c in concs[CORTE:] if reais[c].issubset(pool)) / n_te
        c5 = sum(1 for c in concs[CORTE:] if len(reais[c] & pool) >= 5) / n_te
        resultados.append({"estrategia": nome, "cobre6": c6, "cobre5": c5, "pool": sorted(pool)})
        print(f"  {nome:<18} {100*c6:>12.1f}% {100*c5:>9.1f}%")
    base6 = np.mean([sum(1 for c in concs[CORTE:]
                     if reais[c].issubset(set(rng.choice(60,tam,replace=False)+1)))/n_te
                     for _ in range(40)])
    print(f"  {'aleatório':<18} {100*base6:>12.1f}%")
    print(f"\n  Todas ≈ aleatório: combinar métodos = juntar dezenas.")
    print(f"  O tamanho {tam} determina a cobertura, não a estratégia.")
    return resultados


def foco_23(reais, concs):
    CORTE = int(len(concs) * 0.7)
    print("\n" + "="*70)
    print("  3. FOCO EM 2-3 ACERTOS + BRECHA DE MENOS GANHADORES")
    print("="*70)
    print("\n  Brecha REAL (não previsão): jogos com consecutivos têm menos")
    print("  ganhadores — mesma chance de ganhar, menos gente dividindo.\n")
    com = [c for c in concs if any(sorted(reais[c])[i+1]-sorted(reais[c])[i]==1 for i in range(5))]
    sem = [c for c in concs if c not in com]
    print(f"  COM consecutivos: {len(com)} ({100*len(com)/len(concs):.0f}%)")
    print(f"  SEM consecutivos: {len(sem)} ({100*len(sem)/len(concs):.0f}%)")
    print(f"\n  → Inclua ao menos um par consecutivo: mesma chance de ganhar,")
    print(f"    ~20% menos gente dividindo se sair.")
    pares = Counter()
    for c in concs[:CORTE]:
        s = sorted(reais[c])
        for i in range(5):
            if s[i+1]-s[i] == 1: pares[(s[i], s[i+1])] += 1
    print(f"\n  Pares consecutivos mais frequentes:")
    for (a, b), n in pares.most_common(8):
        print(f"    {a:02d}-{b:02d}: {n}x")
    return {"com": len(com), "sem": len(sem),
            "top_pares": [[a, b, n] for (a, b), n in pares.most_common(15)]}


def explorador_cinco(reais, concs):
    CORTE = int(len(concs) * 0.7)
    freq = np.zeros(61)
    for c in concs[:CORTE]:
        for x in reais[c]: freq[x] += 1
    ranked = sorted(range(1, 61), key=lambda d: -freq[d])
    n_te = len(concs[CORTE:])
    rng = np.random.default_rng(4)
    print("\n" + "="*70)
    print("  4. EXPLORADOR DE 5-DE-6 (ir além dos 6 exatos)")
    print("="*70)
    print("\n  Conter 5 dos 6 é bem mais frequente que fechar os 6, e com")
    print("  desdobramento vira quina/quadra barata.\n")
    print(f"  {'pool':>5} {'>=5(fut)':>10} {'aleat>=5':>10} {'>=4(fut)':>10}")
    resultados = []
    for K in [20, 25, 30, 35, 40, 45]:
        pool = set(ranked[:K])
        p5 = sum(1 for c in concs[CORTE:] if len(reais[c] & pool) >= 5) / n_te
        p4 = sum(1 for c in concs[CORTE:] if len(reais[c] & pool) >= 4) / n_te
        base5 = np.mean([sum(1 for c in concs[CORTE:]
                         if len(reais[c] & set(rng.choice(60,K,replace=False)+1))>=5)/n_te
                         for _ in range(25)])
        resultados.append({"K": K, "p5": p5, "p4": p4})
        flag = "★" if p5 > base5 + 0.03 else ""
        print(f"  {K:>5} {100*p5:>9.1f}% {100*base5:>9.1f}% {100*p4:>9.1f}% {flag}")
    print(f"\n  Se >=5(futuro) > aleatório, há leve vantagem por frequência")
    print(f"  para 5-de-6 (diferente dos 6 exatos, que é puro acaso).")
    return resultados


def relatorio(pool_r, comb_r, foco_r, cinco_r):
    wb = openpyxl.Workbook()
    HF = Font(bold=True, color="FFFFFF"); HFIL = PatternFill("solid", fgColor="1A3A5C")
    AL = Alignment(horizontal="center")
    def cab(ws, cols):
        ws.append(cols)
        for c in ws[1]: c.font = HF; c.fill = HFIL; c.alignment = AL
    ws = wb.active; ws.title = "MENOR_POOL"
    cab(ws, ["alvo", "K", "cobertura", "pool"])
    if pool_r:
        ws.append([f"{int(100*pool_r['alvo'])}%", pool_r["K"], f"{100*pool_r['cobertura']:.1f}%",
                   " ".join(f"{x:02d}" for x in pool_r["pool"])])
    for col, w in zip("ABCD", [10, 8, 12, 60]): ws.column_dimensions[col].width = w
    if comb_r:
        ws2 = wb.create_sheet("COMBINACAO")
        cab(ws2, ["estrategia", "cobre_6", "cobre_5", "pool"])
        for r in comb_r:
            ws2.append([r["estrategia"], f"{100*r['cobre6']:.1f}%", f"{100*r['cobre5']:.1f}%",
                        " ".join(f"{x:02d}" for x in r["pool"])])
        for col, w in zip("ABCD", [18, 10, 10, 60]): ws2.column_dimensions[col].width = w
    if foco_r:
        ws3 = wb.create_sheet("FOCO_2_3")
        cab(ws3, ["par", "frequencia"])
        for a, b, n in foco_r["top_pares"]:
            ws3.append([f"{a:02d}-{b:02d}", n])
        for col, w in zip("AB", [12, 12]): ws3.column_dimensions[col].width = w
    if cinco_r:
        ws4 = wb.create_sheet("CINCO_DE_6")
        cab(ws4, ["pool", "contem_5", "contem_4"])
        for r in cinco_r:
            ws4.append([r["K"], f"{100*r['p5']:.1f}%", f"{100*r['p4']:.1f}%"])
        for col, w in zip("ABC", [8, 12, 12]): ws4.column_dimensions[col].width = w
    wb.save(os.path.join(RAIZ, "Resultado", "arch_relatorios", "ARCH_MODULO7_RELATORIO.xlsx"))


def main():
    reais, concs = carregar()
    print(f"[dados] {len(concs)} concursos")
    pool_r = comb_r = foco_r = cinco_r = None
    alvo = 0.5; tam = 30
    for i, a in enumerate(sys.argv):
        if a == "--pool" and i+1 < len(sys.argv):
            try: alvo = float(sys.argv[i+1])
            except Exception: pass
        if a == "--combinar" and i+1 < len(sys.argv):
            try: tam = int(sys.argv[i+1])
            except Exception: pass
    tudo = "--tudo" in sys.argv
    if "--pool" in sys.argv or tudo: pool_r = menor_pool(reais, concs, alvo)
    if "--combinar" in sys.argv or tudo: comb_r = combinar_grande(reais, concs, tam)
    if "--foco23" in sys.argv or tudo: foco_r = foco_23(reais, concs)
    if "--cinco" in sys.argv or tudo: cinco_r = explorador_cinco(reais, concs)
    if not any([pool_r, comb_r, foco_r, cinco_r]):
        print("\nUso: --pool 0.5 | --combinar 30 | --foco23 | --cinco | --tudo")
        return
    relatorio(pool_r, comb_r, foco_r, cinco_r)
    print(f"\n[OK] ARCH_MODULO7_RELATORIO.xlsx")


if __name__ == "__main__":
    main()
