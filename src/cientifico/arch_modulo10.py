# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS — MÓDULO 10: POSIÇÕES TRAVADAS + MELHORIAS REAIS
=================================================================
Implementa a ideia do usuário (6 linhas travando 6 posições) + as
propostas do GPT que são REAIS e testáveis (não as impossíveis).

DA IDEIA DO USUÁRIO:
  POSIÇÕES TRAVADAS  [--posicoes]
  Cada sorteio ordenado tem 6 posições (menor->maior). Em vez de
  procurar hipóteses que acertam "qualquer 2-3 dos 6", procura 6
  hipóteses onde cada uma prevê UMA posição específica. Juntando as
  6 previsões (cada uma um pool pequeno), forma um grupo que contém
  os 6. Validado walk-forward.

DO GPT (as reais):
  GERADOR DE FEATURES  [--features]
    Gera features novas automaticamente (A+B, A-B, A/B, A², log, etc)
    a partir das colunas existentes. Mede quais adicionam informação.

  DETECTOR DE REGIMES  [--regimes]
    Detecta estados latentes do histórico (alta/baixa repetição,
    diversidade) e testa se as métricas mudam entre regimes.

  RASTREADOR DE INFORMAÇÃO  [--informacao]
    Mede redundância entre variáveis. Mata as que só repetem outras.
    (Evita o erro de gerar 100 mil features quase idênticas.)

  EXECUTAR TUDO  [--tudo]
    Roda os 4 em sequência.

NOTA HONESTA: o GPT propôs "1 bilhão de hipóteses" e "100 mil features".
Isso NÃO foi implementado de propósito: num processo aleatório, mais
testes = mais falsos positivos, não mais descoberta. Este módulo gera
o que é testável com controle estatístico, não escala cega.

Uso: python arch_modulo10.py --posicoes | --features | --regimes
                             | --informacao | --tudo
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
    from openpyxl.styles import Font, PatternFill, Alignment
except ImportError:
    print("pip install openpyxl numpy"); sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
PRIM = {2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59}


def _js(o):
    if hasattr(o, "item"): return o.item()
    if isinstance(o, (set, frozenset)): return sorted(o)
    if isinstance(o, np.ndarray): return o.tolist()
    return str(o)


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


# ═══════════ IDEIA DO USUÁRIO: POSIÇÕES TRAVADAS ════════════════════════════

def posicoes_travadas(reais, concs):
    print("\n" + "="*70)
    print("  POSIÇÕES TRAVADAS (ideia do usuário: 6 linhas, 1 por posição)")
    print("="*70)
    CORTE = int(len(concs) * 0.7)
    print("\n  Cada sorteio ordenado tem 6 posições (menor->maior).")
    print("  Testando: prever cada posição DINAMICAMENTE reduz o pool total?\n")

    # para cada posição, um preditor dinâmico: média móvel + desvio da posição
    def prever_posicao(pos, i, jan=50):
        """prevê um intervalo [lo,hi] para a posição pos no concurso i."""
        lo_i = max(0, i-jan)
        vals = [sorted(reais[concs[j]])[pos] for j in range(lo_i, i)]
        if not vals: return set(range(1, 61))
        m, s = np.mean(vals), np.std(vals)
        # pool = dezenas dentro de ±1.5 desvios
        lo = max(1, int(m - 1.5*s)); hi = min(60, int(m + 1.5*s) + 1)
        return set(range(lo, hi+1))

    # testa: a união dos 6 pools dinâmicos cobre os 6? qual o tamanho?
    print(f"  {'janela':>7} {'pool_médio':>11} {'cobre_6':>9} {'vs freq':>9}")
    freq = np.zeros(61)
    for c in concs[:CORTE]:
        for x in reais[c]: freq[x] += 1
    resultados = []
    for jan in [30, 50, 100]:
        tam_pools = []; fecha = 0; n = 0
        for i in range(CORTE, len(concs)):
            pool = set()
            for pos in range(6):
                pool |= prever_posicao(pos, i, jan)
            tam_pools.append(len(pool))
            n += 1
            if reais[concs[i]].issubset(pool): fecha += 1
        pool_medio = np.mean(tam_pools)
        cob = fecha / n
        # pool de frequência do mesmo tamanho
        poolf = set(sorted(range(1,61), key=lambda d:-freq[d])[:int(pool_medio)])
        cobf = sum(1 for i in range(CORTE, len(concs))
                   if reais[concs[i]].issubset(poolf)) / n
        resultados.append({"janela": jan, "pool_medio": pool_medio,
                          "cobre6": cob, "cobre6_freq": cobf})
        flag = "★" if cob > cobf + 0.03 else ""
        print(f"  {jan:>7} {pool_medio:>11.1f} {100*cob:>8.1f}% {100*cobf:>8.1f}% {flag}")

    melhor = max(resultados, key=lambda x: x["cobre6"] - 0.001*x["pool_medio"])
    print(f"\n  Melhor: janela {melhor['janela']}, pool ~{melhor['pool_medio']:.0f}, "
          f"cobre {100*melhor['cobre6']:.0f}%")
    if melhor["cobre6"] > melhor["cobre6_freq"] + 0.03:
        print(f"  ★ POR POSIÇÃO supera frequência! A ideia funciona.")
    else:
        print(f"  Por posição ≈ frequência. O pool dinâmico por posição não")
        print(f"  reduz abaixo do limite matemático — cada posição tem cauda longa.")
    return resultados


# ═══════════ GPT: GERADOR DE FEATURES ═══════════════════════════════════════

def gerar_features(reais, concs):
    print("\n" + "="*70)
    print("  GERADOR DE FEATURES (GPT) — cria e mede quais têm informação")
    print("="*70)
    CORTE = int(len(concs) * 0.7)
    # features base por concurso
    base = {
        "soma": [sum(reais[c]) for c in concs],
        "pares": [sum(1 for x in reais[c] if x%2==0) for c in concs],
        "primos": [len(reais[c]&PRIM) for c in concs],
        "amplitude": [max(reais[c])-min(reais[c]) for c in concs],
        "media": [np.mean(list(reais[c])) for c in concs],
        "desvio": [np.std(list(reais[c])) for c in concs],
    }
    base = {k: np.array(v, dtype=float) for k, v in base.items()}
    nomes = list(base)
    print(f"\n  {len(nomes)} features base → gerando derivadas...")

    # gera derivadas: transformações unárias e binárias
    novas = {}
    for n in nomes:
        x = base[n]
        novas[f"log({n})"] = np.log(np.abs(x)+1)
        novas[f"{n}²"] = x**2
        novas[f"zscore({n})"] = (x-x.mean())/(x.std()+1e-9)
        novas[f"dif({n})"] = np.concatenate([[0], np.diff(x)])
    for i in range(len(nomes)):
        for j in range(i+1, len(nomes)):
            a, b = base[nomes[i]], base[nomes[j]]
            novas[f"{nomes[i]}+{nomes[j]}"] = a+b
            novas[f"{nomes[i]}-{nomes[j]}"] = a-b
            novas[f"{nomes[i]}/{nomes[j]}"] = a/(np.abs(b)+1e-9)
    print(f"  {len(novas)} features derivadas geradas")

    # mede quais têm AUTOCORRELAÇÃO (informação temporal) acima do acaso
    rng = np.random.default_rng(10)
    uteis = []
    for nome, x in novas.items():
        if x.std() < 1e-9: continue
        xz = (x-x.mean())/x.std()
        ac = abs(np.corrcoef(xz[:-1], xz[1:])[0,1])
        # controle
        ctrl = []
        for _ in range(20):
            sh = xz.copy(); rng.shuffle(sh)
            ctrl.append(abs(np.corrcoef(sh[:-1], sh[1:])[0,1]))
        if ac > np.mean(ctrl) + 3*np.std(ctrl):
            uteis.append((nome, ac))
    uteis.sort(key=lambda x: -x[1])
    print(f"\n  Features com autocorrelação acima do acaso: {len(uteis)}")
    for nome, ac in uteis[:10]:
        print(f"    {nome:<24} autocorr={ac:.3f}")
    if not uteis:
        print(f"    Nenhuma — as features derivadas não têm memória temporal real.")
    return uteis


# ═══════════ GPT: DETECTOR DE REGIMES ═══════════════════════════════════════

def detectar_regimes(reais, concs):
    print("\n" + "="*70)
    print("  DETECTOR DE REGIMES (GPT) — estados latentes do histórico")
    print("="*70)
    # define regime por repetição: quantas dezenas do concurso anterior repetem
    repet = []
    for i in range(1, len(concs)):
        repet.append(len(reais[concs[i]] & reais[concs[i-1]]))
    repet = np.array(repet)
    print(f"\n  Repetição com concurso anterior: média {repet.mean():.2f}")
    alta = repet >= 2
    baixa = repet == 0
    print(f"  Regime ALTA repetição (>=2): {alta.sum()} concursos ({100*alta.mean():.0f}%)")
    print(f"  Regime BAIXA repetição (0):  {baixa.sum()} concursos ({100*baixa.mean():.0f}%)")

    # as métricas mudam entre regimes?
    print(f"\n  {'métrica':<14} {'alta_rep':>9} {'baixa_rep':>10} {'z':>7}")
    idx_alta = [i+1 for i in range(len(repet)) if alta[i]]
    idx_baixa = [i+1 for i in range(len(repet)) if baixa[i]]
    achou = False
    for nome, f in [("soma", lambda c: sum(reais[c])),
                    ("pares", lambda c: sum(1 for x in reais[c] if x%2==0)),
                    ("amplitude", lambda c: max(reais[c])-min(reais[c])),
                    ("primos", lambda c: len(reais[c]&PRIM))]:
        va = [f(concs[i]) for i in idx_alta]
        vb = [f(concs[i]) for i in idx_baixa]
        se = math.sqrt(np.var(va)/len(va) + np.var(vb)/len(vb))
        z = (np.mean(va)-np.mean(vb))/se if se > 0 else 0
        flag = "★" if abs(z) > 2 else ""
        if abs(z) > 2: achou = True
        print(f"  {nome:<14} {np.mean(va):>9.2f} {np.mean(vb):>10.2f} {z:>+7.2f} {flag}")
    print(f"\n  {'★ regimes têm estatística diferente' if achou else 'regimes ≈ iguais (sem estados latentes úteis)'}")
    return {"alta": int(alta.sum()), "baixa": int(baixa.sum())}


# ═══════════ GPT: RASTREADOR DE INFORMAÇÃO ══════════════════════════════════

def rastrear_informacao(reais, concs):
    print("\n" + "="*70)
    print("  RASTREADOR DE INFORMAÇÃO (GPT) — mata features redundantes")
    print("="*70)
    feats = {
        "soma": [sum(reais[c]) for c in concs],
        "pares": [sum(1 for x in reais[c] if x%2==0) for c in concs],
        "primos": [len(reais[c]&PRIM) for c in concs],
        "amplitude": [max(reais[c])-min(reais[c]) for c in concs],
        "media": [np.mean(list(reais[c])) for c in concs],
        "impares": [sum(1 for x in reais[c] if x%2==1) for c in concs],
        "baixas": [sum(1 for x in reais[c] if x<=30) for c in concs],
    }
    nomes = list(feats)
    M = np.array([feats[n] for n in nomes], dtype=float)
    C = np.corrcoef(M)
    print(f"\n  Pares de features MUITO redundantes (|corr|>0.8):")
    redund = []
    for i in range(len(nomes)):
        for j in range(i+1, len(nomes)):
            if abs(C[i,j]) > 0.8:
                print(f"    {nomes[i]} × {nomes[j]}: corr={C[i,j]:+.2f}  → uma é dispensável")
                redund.append((nomes[i], nomes[j], C[i,j]))
    if not redund:
        print(f"    Nenhum par altamente redundante entre as features base.")
    print(f"\n  Regra: features com |corr|>0.8 carregam a mesma informação.")
    print(f"  Manter as duas só infla o espaço com ruído — o rastreador as marca.")
    return redund


# ═══════════ RELATÓRIO ══════════════════════════════════════════════════════

def relatorio(pos, feat, reg, info):
    wb = openpyxl.Workbook()
    HF = Font(bold=True, color="FFFFFF"); HFIL = PatternFill("solid", fgColor="1A3A5C")
    AL = Alignment(horizontal="center")
    def cab(ws, cols):
        ws.append(cols)
        for c in ws[1]: c.font = HF; c.fill = HFIL; c.alignment = AL
    ws = wb.active; ws.title = "POSICOES_TRAVADAS"
    cab(ws, ["janela", "pool_medio", "cobre6_%", "cobre6_freq_%"])
    for r in (pos or []):
        ws.append([r["janela"], round(r["pool_medio"],1),
                   round(100*r["cobre6"],1), round(100*r["cobre6_freq"],1)])
    for col,w in zip("ABCD",[10,12,12,15]): ws.column_dimensions[col].width=w
    if feat:
        ws2 = wb.create_sheet("FEATURES_UTEIS")
        cab(ws2, ["feature", "autocorr"])
        for nome, ac in feat[:50]:
            ws2.append([nome, round(ac,3)])
        for col,w in zip("AB",[26,12]): ws2.column_dimensions[col].width=w
    wb.save(os.path.join(RAIZ, "Resultado", "arch_relatorios", "ARCH_MODULO10_RELATORIO.xlsx"))


def main():
    reais, concs = carregar()
    print(f"[dados] {len(concs)} concursos")
    pos = feat = reg = info = None
    tudo = "--tudo" in sys.argv
    if "--posicoes" in sys.argv or tudo: pos = posicoes_travadas(reais, concs)
    if "--features" in sys.argv or tudo: feat = gerar_features(reais, concs)
    if "--regimes" in sys.argv or tudo: reg = detectar_regimes(reais, concs)
    if "--informacao" in sys.argv or tudo: info = rastrear_informacao(reais, concs)
    if not any([pos, feat, reg, info]):
        print("\nUso: --posicoes | --features | --regimes | --informacao | --tudo")
        return
    relatorio(pos, feat, reg, info)
    print(f"\n[OK] ARCH_MODULO10_RELATORIO.xlsx")


if __name__ == "__main__":
    main()
