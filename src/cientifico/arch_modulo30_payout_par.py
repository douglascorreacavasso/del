# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS - MODULO 30: PAR PAYOUT (perfil de acumulo) + GRUPO DE COBERTURA
==============================================================================
Baseado na descoberta do Doug (confirmada nos dados): sorteios que ACUMULAM
tem perfil "impopular" — mais dezenas altas (>31), mais consecutivo, soma mais
alta, menos dezenas baixas (1-12). z de +2.9 a +6.2. Jogar esse perfil = jogar
o que quase ninguem joga => se sair, voce ganha sozinho (o acumulado quase todo
seu). Nao preve as dezenas (o sorteio e aleatorio); maximiza o PREMIO se sair.

  --par     Gera o PAR de 2 jogos no PERFIL DE ACUMULO, complementares (cobrem
            faixas diferentes), rankeados por premio real esperado.
  --grupo   Monta um GRUPO DE COBERTURA: chutes que juntos formam o pool que
            contem os 6. Dimensionado ao ciclo de acumulo (curto ~4-5 sorteios
            => ~22-25 dezenas distintas => pool ~30 cabe). Lista os chutes e diz,
            com HONESTIDADE, a taxa real de cobertura vs o baseline do tamanho.

Uso: python arch_modulo30_payout_par.py --par | --grupo | --tudo
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, sys, re
from math import comb
from itertools import combinations

try:
    import numpy as np
    import openpyxl
except ImportError:
    print("pip install openpyxl numpy"); sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
PRIM = {2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59}


def _real():
    import arch_dados
    return arch_dados.carregar()


def perfil_acumulo():
    """Mede, nos dados reais, o perfil dos sorteios que acumulam."""
    import arch_dados
    real = arch_dados.carregar(); g = arch_dados.carregar_ganhadores()
    concs = [c for c in real if c in g]
    acum = [c for c in concs if g[c]["ganh6"] == 0]
    def carac(nums):
        ns = sorted(nums)
        return (sum(1 for x in ns if x > 31), sum(sorted(nums)),
                sum(1 for x in ns if x <= 12),
                int(any(ns[i+1]-ns[i] == 1 for i in range(5))))
    A = np.array([carac(real[c]) for c in acum], float)
    prof = dict(alta=A[:,0].mean(), soma=A[:,1].mean(),
                baixa12=A[:,2].mean(), consec=A[:,3].mean())
    # premio real medio por ganhador
    comg = [(g[c]["premio6"], g[c]["ganh6"]) for c in concs
            if g[c]["ganh6"] > 0 and g[c]["premio6"] > 0]
    prof["premio_medio"] = float(np.mean([p for p, _ in comg]))
    prof["ganh_medio"] = float(np.mean([n for _, n in comg]))
    return prof


def _faixas(real):
    somas = [sum(n) for n in real.values()]
    return (min(somas), max(somas))


def _pop(d):
    if d <= 12: return 1.00
    if d <= 31: return 0.85
    return 0.55


def _score_perfil(ns, prof):
    """Quao perto do PERFIL DE ACUMULO (impopular) o jogo esta. Menor pop =
    melhor payout. Score alto = melhor."""
    ns = sorted(ns)
    alta = sum(1 for x in ns if x > 31)
    soma = sum(ns)
    baixa = sum(1 for x in ns if x <= 12)
    consec = any(ns[i+1]-ns[i] == 1 for i in range(5))
    pop = np.mean([_pop(x) for x in ns])
    # distancia ao perfil de acumulo (queremos alta alto, soma alta, baixa baixo, consec sim)
    bonus = 0
    bonus += 1.0 if alta >= round(prof["alta"]) else 0
    bonus += 1.0 if soma >= prof["soma"] - 15 else 0
    bonus += 1.0 if baixa <= round(prof["baixa12"]) else 0
    bonus += 1.0 if consec else 0
    return bonus - pop, dict(alta=alta, soma=soma, baixa=baixa, consec=consec, pop=pop)


def gerar_par(real, prof):
    print("\n" + "=" * 74)
    print("  PAR PAYOUT — 2 jogos no PERFIL DE ACUMULO (ganhar sozinho se sair)")
    print("=" * 74)
    print(f"  Perfil de acumulo medido: alta≈{prof['alta']:.1f} soma≈{prof['soma']:.0f} "
          f"baixa(≤12)≈{prof['baixa12']:.1f} consec≈{prof['consec']:.0%}")
    smin, smax = _faixas(real)
    def maxseq(ns):
        m = c = 1
        for i in range(5):
            c = c + 1 if ns[i+1]-ns[i] == 1 else 1
            m = max(m, c)
        return m
    # pool de candidatos: favorece dezenas altas + algumas medias, evita 1-12
    pool = [d for d in range(9, 61)]     # tira 1-8 (muito populares/aniversario)
    cand = []
    for combo in combinations(pool, 6):
        ns = sorted(combo)
        s = sum(ns)
        if not (170 <= s <= 210):        # janela do perfil de acumulo
            continue
        if sum(1 for x in ns if x <= 12) > 1:
            continue
        ms = maxseq(ns)
        if ms < 2 or ms > 3:             # UM par consecutivo (edge), sem run longo
            continue
        if sum(1 for x in ns if x > 31) < 3:
            continue                     # exige perfil alto
        if ns[-1]-ns[0] < 28:            # espalhado no volante (nao aglomerado)
            continue
        difs = {ns[i+1]-ns[i] for i in range(5)}
        if len(difs) == 1:               # nao pode ser PA (sequencia)
            continue
        sc, det = _score_perfil(ns, prof)
        cand.append((sc, ns, det))
    cand.sort(key=lambda x: -x[0])
    # escolhe 2 COMPLEMENTARES (pouca sobreposicao) entre os melhores
    if not cand:
        print("  [aviso] nenhum jogo no perfil."); return []
    jogo1 = cand[0][1]; det1 = cand[0][2]
    jogo2 = det2 = None
    for ov in (0, 1):                     # 1o tenta 0 sobreposicao, depois <=1
        for sc, ns, det in cand[1:]:
            if len(set(ns) & set(jogo1)) == ov:
                jogo2 = ns; det2 = det; break
        if jogo2:
            break
    if jogo2 is None:
        jogo2 = cand[1][1]; det2 = cand[1][2]
    fator = 0.754     # -24.6% co-ganhadores com consecutivo (medido)
    premio_esp = prof["premio_medio"] * prof["ganh_medio"] / max(1.0, prof["ganh_medio"]*fator)
    for i, (jg, dt) in enumerate([(jogo1, det1), (jogo2, det2)], 1):
        print(f"\n  JOGO {i}: {' '.join(f'{x:02d}' for x in jg)}")
        print(f"    altas={dt['alta']} soma={dt['soma']} baixas(≤12)={dt['baixa']} "
              f"consec={'sim' if dt['consec'] else 'nao'} popularidade={dt['pop']:.2f}")
    juntos = sorted(set(jogo1) | set(jogo2))
    print(f"\n  OS 2 JUNTOS cobrem {len(juntos)} dezenas: "
          f"{' '.join(f'{x:02d}' for x in juntos)}")
    print(f"\n  Premio esperado SE sair (perfil impopular): ~R$ {premio_esp:,.0f} "
          f"(vs R$ {prof['premio_medio']:,.0f} de jogo comum)")
    print(f"  Mesma chance de acertar; MUITO menos gente dividindo. Vantagem REAL.")
    return [jogo1, jogo2]


def carregar_tecnicas():
    cam = os.path.join(RAIZ, "Resultado", "CHUTES_POR_TECNICA.xlsx")
    wb = openpyxl.load_workbook(cam, read_only=True, data_only=True)
    tec = {}
    for s in wb.sheetnames:
        if not s.startswith(("VET_", "TEC_", "GER_")):
            continue
        ws = wb[s]; rows = list(ws.iter_rows(values_only=True))
        if not rows or str(rows[0][0]).strip().lower() != "concurso":
            continue
        d = {}
        for r in rows[1:]:
            try:
                c = int(r[0]); g = frozenset(int(x) for x in r[1:7] if x and 1 <= int(x) <= 60)
                if len(g) == 6: d[c] = g
            except Exception:
                pass
        if d: tec[s] = d
    return tec


def grupo_cobertura(real, jogos=None):
    print("\n" + "=" * 74)
    print("  GRUPO DE COBERTURA — chutes que juntos formam o pool com os 6")
    print("=" * 74)
    tec = carregar_tecnicas()
    # familia VET (maior historico) para medir cobertura honesta
    vet = {k: v for k, v in tec.items() if k.startswith("VET_")}
    comuns = set(real)
    for d in vet.values(): comuns &= set(d)
    comuns = sorted(comuns)
    # ciclo de acumulo e curto -> alvo de pool ~30
    K = 30
    # greedy: escolhe tecnicas complementares ate uniao ~K, medindo cobertura media
    escolhidas = []; disp = list(vet)
    while disp:
        best = None; best_f6 = -1; best_tam = 0
        for t in disp:
            grp = escolhidas + [t]
            f6 = tam = 0
            for c in comuns:
                uni = set().union(*[vet[x][c] for x in grp if c in vet[x]])
                tam += len(uni)
                if real[c].issubset(uni): f6 += 1
            tm = tam/len(comuns)
            if tm > K + 3: continue
            if f6 > best_f6: best_f6 = f6; best = t; best_tam = tm
        if best is None: break
        escolhidas.append(best); disp.remove(best)
        if best_tam >= K: break
    # mede IN-SAMPLE (mesma base da escolha = otimista) e OUT-OF-SAMPLE (metade nova)
    def med(cs):
        f = 0; tm = []
        for c in cs:
            uni = set().union(*[vet[x][c] for x in escolhidas if c in vet[x]])
            tm.append(len(uni))
            if real[c].issubset(uni): f += 1
        return f, float(np.mean(tm))
    corte = int(len(comuns)*0.6)
    f6, tam_m = med(comuns)
    f6_te, tam_te = med(comuns[corte:])
    base = comb(int(round(tam_m)), 6)/comb(60, 6)
    base_te = comb(int(round(tam_te)), 6)/comb(60, 6)
    print(f"\n  Grupo de {len(escolhidas)} tecnicas (pool medio {tam_m:.0f} dezenas):")
    print(f"    {escolhidas}")
    print(f"\n  IN-SAMPLE (mesma base da escolha — OTIMISTA/viesado):")
    print(f"    fecha6 {f6}/{len(comuns)} = {100*f6/len(comuns):.2f}%  (baseline {100*base:.2f}%)")
    print(f"  OUT-OF-SAMPLE (40% mais novo, honesto):")
    print(f"    fecha6 {f6_te}/{len(comuns)-corte} = {100*f6_te/(len(comuns)-corte):.2f}%  "
          f"(baseline {100*base_te:.2f}%)")
    print(f"    -> {'ACIMA (investigar)' if f6_te/(len(comuns)-corte) > base_te*1.3 else 'na taxa do acaso (cobertura = tamanho)'}")
    # o chute do proximo: uniao das tecnicas no ultimo concurso
    ult = max(comuns)
    pool_prox = sorted(set().union(*[vet[x][max(vet[x])] for x in escolhidas]))
    print(f"\n  GRUPO DE CHUTE PARA O PROXIMO ({len(pool_prox)} dezenas):")
    print(f"    {' '.join(f'{x:02d}' for x in pool_prox)}")
    if jogos:
        allj = set().union(*[set(j) for j in jogos])
        dentro = allj & set(pool_prox)
        print(f"\n  Os 2 jogos payout ({len(allj)} dezenas) estao neste grupo? "
              f"{len(dentro)}/{len(allj)} dentro")
    print(f"\n  HONESTO: o ciclo de acumulo e curto (~4-5 sorteios, ~22-25 dezenas),")
    print(f"  por isso um pool ~30 as vezes cobre uma janela curta. Mas prever QUAIS")
    print(f"  30 antes fecha os 6 na taxa do tamanho do pool — nao ha combinacao que")
    print(f"  bata isso de forma estavel (ja testado, z oscila). Cobrir 100% de um")
    print(f"  periodo LONGO exige ~60 dezenas (todas ja saem). E cobertura, nao previsao.")


def main():
    real = _real()
    prof = perfil_acumulo()
    tudo = "--tudo" in sys.argv
    jogos = None
    if "--par" in sys.argv or tudo:
        jogos = gerar_par(real, prof)
    if "--grupo" in sys.argv or tudo:
        grupo_cobertura(real, jogos)
    if not tudo and not any(x in sys.argv for x in ["--par", "--grupo"]):
        print("Uso: --par | --grupo | --tudo")


if __name__ == "__main__":
    main()
