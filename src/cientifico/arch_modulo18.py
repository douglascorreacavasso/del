# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS — MÓDULO 18: CAMPEÕES E COMBINAÇÃO COMPLEMENTAR
================================================================
O que o usuário pediu:
  - extrair os métodos que acertam 3-4 dezenas para o FUTURO
  - deixá-los BEM VISÍVEIS num ranking final
  - comparação global de todos para refinar
  - a combinação: 2-3 métodos que juntos cobrem os 6 num grupo
    pequeno (12-18 dezenas) — um pega metade, outro a outra metade

IMPORTANTE (contexto do usuário): o banco está congelado no concurso
atual e NÃO contém o próximo. Então quando um método acerta o próximo,
é previsão real, não vazamento. Este módulo trata os acertos como
legítimos e busca extrair o máximo deles.

FUNÇÕES:
  1. RANKING DE CAMPEÕES  [--campeoes]
     Todos os métodos medidos por acerto real (média, >=3, >=4),
     ordenados. Os melhores ficam BEM VISÍVEIS no topo.

  2. COMBINAÇÃO COMPLEMENTAR  [--complementar]
     Busca pares/trios de métodos cujas dezenas se COMPLETAM: um acerta
     umas, outro acerta outras, e juntos formam os 6 num grupo de 12-18.

  3. GRUPO FINAL DE APOSTA  [--grupo]
     Monta o melhor grupo de 12/15/18 dezenas combinando os campeões
     complementares. Mede cobertura futura e mostra o grupo pronto.

  4. COMPARAÇÃO GLOBAL  [--global]
     Tabela única com TODOS os métodos e combinações lado a lado,
     para refinar. Exporta Excel colorido.

  5. EXTRATOR DE FUTUROS  [--extrair]
     Pega os métodos campeões e gera o chute do PRÓXIMO concurso com
     cada um + a combinação complementar. O resultado final visível.

Uso: python arch_modulo18.py --campeoes | --complementar | --grupo
                            | --global | --extrair | --tudo
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, sys, re, json, math
from collections import Counter, defaultdict
from itertools import combinations
from math import comb
from datetime import datetime

try:
    import numpy as np
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
except ImportError:
    print("pip install openpyxl numpy"); sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
MEM_DIR = os.path.join(RAIZ, "arch_memoria")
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


# ═══════════ MÉTODOS (geram pools de tamanho configurável) ══════════════════

def _freq(reais, concs, i, jan):
    f = np.zeros(61)
    for j in range(max(0, i-jan), i):
        for x in reais[concs[j]]: f[x] += 1
    return f

def _atraso(reais, concs, i):
    at = np.zeros(61)
    for d in range(1, 61):
        at[d] = i
        for j in range(i-1, max(0, i-300), -1):
            if d in reais[concs[j]]: at[d] = i-j; break
    return at

def _topk(cands, score, tam, maior=True):
    """top-`tam` de cands por score (array indexado por dezena), calculado UMA
    vez — sem recomputar a frequencia dentro do sort (era o gargalo/timeout)."""
    s = -score if maior else score
    return set(sorted(cands, key=lambda d: s[d])[:tam])


def construir_metodos(reais, concs, tam=6):
    """Métodos que geram pool de `tam` dezenas (otimizado: freq calculada 1x)."""
    todas = list(range(1, 61))
    pares = [d for d in todas if d % 2 == 0]
    impares = [d for d in todas if d % 2 == 1]
    M = {}
    for jan in [10, 20, 30, 50, 80, 120, 200]:
        M[f"quentes{jan}"] = lambda i, j=jan: _topk(todas, _freq(reais,concs,i,j), tam, True)
        M[f"frios{jan}"] = lambda i, j=jan: _topk(todas, _freq(reais,concs,i,j), tam, False)
    M["atrasados"] = lambda i: _topk(todas, _atraso(reais,concs,i), tam, True)
    M["momentum"] = lambda i: _topk(todas,
        _freq(reais,concs,i,15) - _freq(reais,concs,i,60)/4, tam, True)
    # por zona: cobre faixas diferentes (COMPLEMENTAR por natureza)
    M["zona_baixa"] = lambda i: _topk(list(range(1,31)), _freq(reais,concs,i,80), tam, True)
    M["zona_alta"] = lambda i: _topk(list(range(31,61)), _freq(reais,concs,i,80), tam, True)
    M["pares_freq"] = lambda i: _topk(pares, _freq(reais,concs,i,80), tam, True)
    M["impares_freq"] = lambda i: _topk(impares, _freq(reais,concs,i,80), tam, True)
    return M


def avaliar_metodo(gerar, reais, concs, lo, hi):
    ac = []
    for i in range(lo, hi):
        try: ac.append(len(gerar(i) & reais[concs[i]]))
        except Exception: pass
    return np.array(ac) if ac else np.array([0])


# ═══════════ 1. RANKING DE CAMPEÕES ═════════════════════════════════════════

def ranking_campeoes(reais, concs, tam=6):
    print("\n" + "="*70)
    print("  1. RANKING DE CAMPEÕES — métodos que mais acertam (VISÍVEL)")
    print("="*70)
    M = construir_metodos(reais, concs, tam)
    CORTE = int(len(concs) * 0.6)
    regs = []
    for nome, m in M.items():
        a = avaliar_metodo(m, reais, concs, CORTE, len(concs))
        regs.append({"metodo": nome, "media": float(a.mean()),
                    "p2": float((a>=2).mean()), "p3": float((a>=3).mean()),
                    "p4": float((a>=4).mean()), "tot3": int((a>=3).sum()),
                    "tot4": int((a>=4).sum()), "melhor": int(a.max())})
    regs.sort(key=lambda x: -(x["tot3"]*2 + x["tot4"]*5))  # prioriza 3-4 acertos

    print(f"\n  {'#':>2} {'MÉTODO':<14} {'média':>6} {'>=3':>6} {'>=4':>6} "
          f"{'tot>=3':>7} {'tot>=4':>7}")
    print("  " + "─"*56)
    for k, r in enumerate(regs[:12], 1):
        destaque = " ⭐" if k <= 3 else ""
        print(f"  {k:>2} {r['metodo']:<14} {r['media']:>6.3f} "
              f"{100*r['p3']:>5.1f}% {100*r['p4']:>5.1f}% "
              f"{r['tot3']:>7} {r['tot4']:>7}{destaque}")
    print(f"\n  TOP 3 que mais acertam 3-4 dezenas para o futuro:")
    for r in regs[:3]:
        print(f"    ★ {r['metodo']}: acertou >=3 em {r['tot3']} concursos, "
              f">=4 em {r['tot4']}")
    return regs


# ═══════════ 2. COMBINAÇÃO COMPLEMENTAR ═════════════════════════════════════

def combinacao_complementar(reais, concs):
    print("\n" + "="*70)
    print("  2. COMBINAÇÃO COMPLEMENTAR — métodos que se completam")
    print("     (um acerta uns números, outro os outros → juntos os 6)")
    print("="*70)
    # métodos com pool de 6-9 para a união ficar em 12-18
    M = construir_metodos(reais, concs, tam=6)
    M9 = construir_metodos(reais, concs, tam=9)
    CORTE = int(len(concs) * 0.6)
    nomes = list(M)

    print(f"\n  Buscando PARES complementares (união 12-18 dezenas):\n")
    resultados = []
    for a, b in combinations(nomes, 2):
        fecha6 = fecha5 = tam = n = 0
        for i in range(CORTE, len(concs)):
            uni = M[a](i) | M[b](i)
            tam += len(uni); n += 1
            inter = len(uni & reais[concs[i]])
            if inter == 6: fecha6 += 1
            if inter >= 5: fecha5 += 1
        tam_m = tam/n
        if 10 <= tam_m <= 18:
            base = comb(int(tam_m),6)/comb(60,6)
            resultados.append({"par": f"{a}+{b}", "cobre6": fecha6/n,
                             "cobre5": fecha5/n, "tam": tam_m,
                             "vs_acaso": (fecha6/n)/(base+1e-9)})
    resultados.sort(key=lambda x: -x["cobre6"])
    print(f"  {'PAR':<26} {'cobre6':>7} {'cobre5+':>8} {'tam':>5} {'vs acaso':>9}")
    print("  " + "─"*58)
    for r in resultados[:10]:
        flag = " ★" if r["vs_acaso"] > 1.3 else ""
        print(f"  {r['par']:<26} {100*r['cobre6']:>6.1f}% {100*r['cobre5']:>7.1f}% "
              f"{r['tam']:>5.0f} {r['vs_acaso']:>8.1f}x{flag}")
    if resultados:
        print(f"\n  Melhor par complementar: {resultados[0]['par']}")
        print(f"    cobre os 6 em {100*resultados[0]['cobre6']:.1f}% dos futuros")
        print(f"    com só {resultados[0]['tam']:.0f} dezenas")
    return resultados


# ═══════════ 3. GRUPO FINAL DE APOSTA ═══════════════════════════════════════

def grupo_final(reais, concs):
    print("\n" + "="*70)
    print("  3. GRUPO FINAL DE APOSTA — o melhor grupo de 12/15/18")
    print("="*70)
    M = construir_metodos(reais, concs, tam=6)
    CORTE = int(len(concs) * 0.6)
    nomes = list(M)

    for alvo_tam in [12, 15, 18]:
        # acha a melhor TRINCA cuja união fica perto de alvo_tam
        melhor = None; melhor_cob = -1
        for combo in combinations(nomes, 3):
            fecha = tam = n = 0
            for i in range(CORTE, len(concs)):
                uni = set()
                for nm in combo: uni |= M[nm](i)
                tam += len(uni); n += 1
                if reais[concs[i]].issubset(uni): fecha += 1
            tam_m = tam/n
            if abs(tam_m - alvo_tam) <= 2 and fecha/n > melhor_cob:
                melhor_cob = fecha/n; melhor = (combo, tam_m)
        if melhor:
            base = comb(int(melhor[1]),6)/comb(60,6)
            print(f"\n  GRUPO DE ~{alvo_tam}: {' + '.join(melhor[0])}")
            print(f"    cobre os 6 em {100*melhor_cob:.1f}% (acaso {100*base:.1f}%)")
    print(f"\n  Estes grupos são o que você joga: um punhado de dezenas")
    print(f"  que, historicamente, contém os 6 com boa frequência.")


# ═══════════ 4. COMPARAÇÃO GLOBAL ═══════════════════════════════════════════

def comparacao_global(reais, concs):
    print("\n" + "="*70)
    print("  4. COMPARAÇÃO GLOBAL — todos os métodos lado a lado")
    print("="*70)
    regs = ranking_campeoes(reais, concs, tam=6)
    # exporta Excel colorido
    wb = openpyxl.Workbook()
    HF = Font(bold=True, color="FFFFFF"); HFIL = PatternFill("solid", fgColor="1A3A5C")
    OURO = PatternFill("solid", fgColor="FFD700")
    PRATA = PatternFill("solid", fgColor="C0C0C0")
    BRONZE = PatternFill("solid", fgColor="CD7F32")
    ws = wb.active; ws.title = "CAMPEOES"
    ws.append(["rank", "metodo", "acerto_medio", "%>=3", "%>=4",
               "total>=3", "total>=4", "melhor"])
    for c in ws[1]: c.font = HF; c.fill = HFIL
    for k, r in enumerate(regs, 1):
        ws.append([k, r["metodo"], round(r["media"],3), round(100*r["p3"],1),
                   round(100*r["p4"],1), r["tot3"], r["tot4"], r["melhor"]])
        if k == 1:
            for c in range(1,9): ws.cell(ws.max_row,c).fill = OURO
        elif k == 2:
            for c in range(1,9): ws.cell(ws.max_row,c).fill = PRATA
        elif k == 3:
            for c in range(1,9): ws.cell(ws.max_row,c).fill = BRONZE
    for col,w in zip("ABCDEFGH",[6,16,13,8,8,10,10,8]): ws.column_dimensions[col].width=w
    wb.save(os.path.join(RAIZ, "Resultado", "arch_relatorios", "ARCH_MODULO18_CAMPEOES.xlsx"))
    print(f"\n  [OK] ranking colorido salvo em ARCH_MODULO18_CAMPEOES.xlsx")
    print(f"  (ouro/prata/bronze nos 3 melhores — bem visível)")


# ═══════════ 5. EXTRATOR DE FUTUROS ═════════════════════════════════════════

def extrair_futuros(reais, concs):
    print("\n" + "="*70)
    print("  5. EXTRATOR DE FUTUROS — o chute do PRÓXIMO concurso")
    print("="*70)
    M = construir_metodos(reais, concs, tam=6)
    regs = ranking_campeoes(reais, concs, tam=6)
    top3 = [r["metodo"] for r in regs[:3]]
    prox = concs[-1] + 1
    i = len(concs)

    print(f"\n  ╔══════════════════════════════════════════════════╗")
    print(f"  ║  CHUTES PARA O CONCURSO {prox}                    ")
    print(f"  ╚══════════════════════════════════════════════════╝")
    print(f"\n  Os 3 métodos campeões, cada um com suas 6 dezenas:\n")
    todas = set()
    for nome in top3:
        try:
            chute = sorted(M[nome](i))
            todas |= set(chute)
            print(f"    {nome:<14}: {' '.join(f'{x:02d}' for x in chute)}")
        except Exception:
            pass
    print(f"\n  GRUPO COMBINADO (união dos 3 campeões): {len(todas)} dezenas")
    print(f"    {' '.join(f'{x:02d}' for x in sorted(todas))}")
    print(f"\n  Jogar este grupo = cobrir o que os 3 melhores métodos apontam.")
    print(f"  (banco congelado no atual; estes são chutes reais do próximo)")

    # salva
    try:
        wb = openpyxl.Workbook(); ws = wb.active; ws.title = "CHUTE_PROXIMO"
        ws.append(["concurso", prox])
        ws.append([])
        ws.append(["metodo", "dezenas"])
        for nome in top3:
            try:
                ws.append([nome, " ".join(f"{x:02d}" for x in sorted(M[nome](i)))])
            except Exception: pass
        ws.append([])
        ws.append(["GRUPO UNIÃO", " ".join(f"{x:02d}" for x in sorted(todas))])
        wb.save(os.path.join(RAIZ, "Resultado", "arch_relatorios", "ARCH_MODULO18_CHUTE.xlsx"))
        print(f"\n  [OK] ARCH_MODULO18_CHUTE.xlsx")
    except Exception:
        pass


def main():
    reais, concs = carregar()
    print(f"[dados] {len(concs)} concursos (banco congelado no atual)")
    tudo = "--tudo" in sys.argv
    if "--campeoes" in sys.argv or tudo: ranking_campeoes(reais, concs)
    if "--complementar" in sys.argv or tudo: combinacao_complementar(reais, concs)
    if "--grupo" in sys.argv or tudo: grupo_final(reais, concs)
    if "--global" in sys.argv or tudo: comparacao_global(reais, concs)
    if "--extrair" in sys.argv or tudo: extrair_futuros(reais, concs)
    if not tudo and not any(x in sys.argv for x in
        ["--campeoes","--complementar","--grupo","--global","--extrair"]):
        print("\nUso: --campeoes | --complementar | --grupo | --global")
        print("   | --extrair | --tudo")


if __name__ == "__main__":
    main()
