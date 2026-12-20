# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS — MÓDULO 9: CORRELAÇÕES, PROVA REAL E CHUTES FUTUROS
=====================================================================
Adiciona o que faltava para fechar o ciclo: busca de correlações
(reais e "imaginárias"/cruzadas), prova real por acerto, e geração
de chutes para o PRÓXIMO concurso a partir do que sobreviveu.

FUNÇÕES:
  1. CORRELACOES  [--correlacoes]
     Cruza variáveis ocultas com o RESULTADO e mede correlação real.
     Inclui correlações "imaginárias" (defasadas, não-lineares) que
     ninguém testou. Tudo com controle aleatório.

  2. PROVA REAL  [--prova]
     Pega o que sobreviveu (memória) e submete à prova mais dura:
     gera chutes e mede acerto real walk-forward vs aleatório.
     Só o que acerta acima do acaso de forma estável passa.

  3. CHUTE FUTURO  [--chute]
     Gera 6 dezenas para o PRÓXIMO concurso, combinando os melhores
     sinalizadores validados. Mostra a lógica de cada dezena.

  4. TUDO EM SEQUÊNCIA  [--sequencia]
     Roda a pipeline inteira: correlações → prova → chute → relatório.

Uso:
  python arch_modulo9.py --correlacoes
  python arch_modulo9.py --prova
  python arch_modulo9.py --chute
  python arch_modulo9.py --sequencia      (faz tudo, um atrás do outro)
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
MEM_DIR = os.path.join(RAIZ, "arch_memoria")
PRIM = {2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59}

# reusa as variáveis ocultas do módulo 8 se existir
try:
    sys.path.insert(0, RAIZ)
    from arch_modulo8 import VARIAVEIS, Sinalizador, carregar as _carregar8
    TEM_M8 = True
except Exception:
    TEM_M8 = False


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


# ═══════════ 1. CORRELAÇÕES (reais + imaginárias/defasadas) ═════════════════

def buscar_correlacoes(reais, concs):
    print("\n" + "="*70)
    print("  1. BUSCA DE CORRELAÇÕES (reais + defasadas/não-lineares)")
    print("="*70)
    CORTE = int(len(concs) * 0.7)
    rng = np.random.default_rng(909)

    # séries agregadas por concurso
    somas = np.array([sum(reais[c]) for c in concs], dtype=float)
    pares = np.array([sum(1 for x in reais[c] if x%2==0) for c in concs], dtype=float)
    primos = np.array([len(reais[c]&PRIM) for c in concs], dtype=float)
    amplitude = np.array([max(reais[c])-min(reais[c]) for c in concs], dtype=float)
    consec = np.array([sum(1 for i in range(5) if sorted(reais[c])[i+1]-sorted(reais[c])[i]==1)
                       for c in concs], dtype=float)
    series = {"soma": somas, "pares": pares, "primos": primos,
              "amplitude": amplitude, "consecutivos": consec}

    print("\n  Correlação de cada métrica com ela mesma DEFASADA (memória temporal):")
    print(f"  {'métrica':<14} {'lag1':>7} {'lag2':>7} {'lag3':>7} {'lag5':>7} {'controle':>9}")
    achados = []
    for nome, s in series.items():
        sz = (s - s.mean()) / (s.std() + 1e-9)
        cors = []
        for lag in [1, 2, 3, 5]:
            if len(sz) > lag+10:
                c = np.corrcoef(sz[:-lag], sz[lag:])[0, 1]
                cors.append(c)
            else:
                cors.append(0)
        # p-valor por permutação para o lag1 (mata falsa autocorrelação)
        perm_c = []
        for _ in range(300):
            sh = sz.copy(); rng.shuffle(sh)
            perm_c.append(abs(np.corrcoef(sh[:-1], sh[1:])[0,1]))
        p_perm_cor = (np.array(perm_c) >= abs(cors[0])).mean()
        # controle: série embaralhada
        ctrl_cors = []
        for _ in range(50):
            sh = sz.copy(); rng.shuffle(sh)
            ctrl_cors.append(abs(np.corrcoef(sh[:-1], sh[1:])[0, 1]))
        ctrl = np.mean(ctrl_cors)
        maxcor = max(abs(c) for c in cors)
        flag = "★ REAL" if p_perm_cor < 0.01 else ""
        print(f"  {nome:<14} {cors[0]:>+7.3f} {cors[1]:>+7.3f} {cors[2]:>+7.3f} "
              f"{cors[3]:>+7.3f} p={p_perm_cor:>.3f} {flag}")
        achados.append({"metrica": nome, "lags": cors, "controle": ctrl,
                        "p_perm": p_perm_cor,
                        "significativo": bool(p_perm_cor < 0.01)})

    # correlações CRUZADAS entre métricas diferentes (imaginárias)
    print("\n  Correlações CRUZADAS entre métricas (uma prevê a outra no futuro?):")
    print(f"  {'par':<28} {'mesmo':>8} {'defasado':>9}")
    nomes = list(series)
    for i in range(len(nomes)):
        for j in range(i+1, len(nomes)):
            a = (series[nomes[i]] - series[nomes[i]].mean())/(series[nomes[i]].std()+1e-9)
            b = (series[nomes[j]] - series[nomes[j]].mean())/(series[nomes[j]].std()+1e-9)
            mesmo = np.corrcoef(a, b)[0, 1]
            defas = np.corrcoef(a[:-1], b[1:])[0, 1]  # a de hoje prevê b de amanhã?
            flag = "★" if abs(defas) > 0.1 else ""
            if abs(mesmo) > 0.15 or abs(defas) > 0.08:
                print(f"  {nomes[i]+' × '+nomes[j]:<28} {mesmo:>+8.3f} {defas:>+9.3f} {flag}")

    sig = [a for a in achados if a["significativo"]]
    print(f"\n  Correlações temporais significativas: {len(sig)} de {len(achados)}")
    if not sig:
        print("  Nenhuma acima do controle — consistente com independência temporal.")
    return achados


# ═══════════ 2. PROVA REAL (acerto walk-forward) ════════════════════════════

def prova_real(reais, concs):
    print("\n" + "="*70)
    print("  2. PROVA REAL — gera chutes e mede acerto vs aleatório")
    print("="*70)
    if not TEM_M8:
        print("  [aviso] módulo 8 não encontrado; usando sinalizadores básicos.")
        return []
    CORTE = int(len(concs) * 0.7)
    from math import comb
    # baseline P(>=2) teórico
    p_ge2 = 1 - comb(54,6)/comb(60,6) - comb(6,1)*comb(54,5)/comb(60,6)
    print(f"\n  Baseline aleatório P(>=2): {100*p_ge2:.1f}%\n")

    # testa cada variável isolada como gerador de chute (pool de 6)
    print(f"  {'sinalizador':<26} {'P(>=2)fut':>10} {'P(>=3)fut':>10} {'vs acaso':>9}")
    resultados = []
    passo = 5   # acelera; no PC pode ser 1
    rng = np.random.default_rng(99)
    print("  (coluna 'p_perm' = teste de permutação; so vale se < 0.05)")
    for vn in VARIAVEIS:
        for direcao in ["alto", "baixo"]:
            sin = Sinalizador([vn], "soma", direcao)
            acertos = []
            for i in range(CORTE, len(concs), passo):
                pool = sin.pool(i, reais, concs, 6)   # só 6 dezenas = chute
                acertos.append(len(reais[concs[i]] & pool))
            if not acertos: continue
            acertos = np.array(acertos)
            n = len(acertos)
            p2 = (acertos >= 2).mean()
            p3 = (acertos >= 3).mean()
            z = (p2 - p_ge2) / math.sqrt(p_ge2*(1-p_ge2)/n) if n > 0 else 0
            # VERIFICAÇÃO EMBUTIDA: permuta os alvos e re-mede (mata in-sample)
            p_perm = 1.0
            if z > 1.5:   # só testa os candidatos, para economizar
                perm_p2 = []
                alvos = [reais[concs[i]] for i in range(CORTE, len(concs), passo)]
                pools = [sin.pool(i, reais, concs, 6) for i in range(CORTE, len(concs), passo)]
                for _ in range(200):
                    idx = rng.permutation(len(alvos))
                    pp = np.mean([len(pools[k] & alvos[idx[k]]) >= 2 for k in range(len(alvos))])
                    perm_p2.append(pp)
                p_perm = (np.array(perm_p2) >= p2).mean()
            resultados.append({"nome": sin.nome, "p_ge2": p2, "p_ge3": p3,
                             "z": z, "p_perm": p_perm})
            # SÓ marca estrela se passa a permutação também
            flag = "★ REAL" if (z > 2 and p_perm < 0.05) else ("~ suspeito" if z > 2 else "")
            print(f"  {sin.nome:<26} {100*p2:>8.1f}% {100*p3:>8.1f}% {z:>+7.2f} "
                  f"{p_perm:>7.3f} {flag}")
    resultados.sort(key=lambda x: -x["z"])
    reais_sig = [r for r in resultados if r["z"] > 2 and r.get("p_perm",1) < 0.05]
    aparentes = [r for r in resultados if r["z"] > 2]
    print(f"\n  Aparentam superar o acaso (z>2): {len(aparentes)}")
    print(f"  SOBREVIVEM à permutação (z>2 E p_perm<0.05): {len(reais_sig)}")
    if reais_sig:
        print(f"  ★ REAL: {reais_sig[0]['nome']} (z={reais_sig[0]['z']:+.2f}, p={reais_sig[0]['p_perm']:.3f})")
        print(f"    → agora sim vale a verificação M5 completa")
    else:
        print(f"  Nenhum sobrevive à permutação — os z>2 sao in-sample/acaso.")
        print(f"  (é o esperado se a Mega for aleatória)")
    return resultados


# ═══════════ 3. CHUTE FUTURO ════════════════════════════════════════════════

def chute_futuro(reais, concs, prova_res=None):
    print("\n" + "="*70)
    print("  3. CHUTE PARA O PRÓXIMO CONCURSO")
    print("="*70)
    prox = concs[-1] + 1
    i = len(concs)   # posição do próximo

    if TEM_M8 and prova_res:
        # usa os melhores sinalizadores da prova real
        bons = [r for r in prova_res if r["z"] > 0][:5]
        if not bons:
            bons = prova_res[:3]
        score = np.zeros(61)
        for r in bons:
            nome_var = r["nome"].split(" ")[0].split("×")[0]
            direcao = "alto" if "alto" in r["nome"] else "baixo"
            if nome_var in VARIAVEIS:
                sin = Sinalizador([nome_var], "soma", direcao)
                pool = sin.pool(i, reais, concs, 12)
                peso = max(r["z"], 0.1)
                for d in pool: score[d] += peso
        if score[1:].std() > 0:
            chute = sorted(sorted(range(1,61), key=lambda d:-score[d])[:6])
            print(f"\n  Chute para o concurso {prox}: "
                  f"{' '.join(f'{x:02d}' for x in chute)}")
            print(f"\n  Baseado nos {len(bons)} melhores sinalizadores da prova real.")
            print(f"  Score por dezena escolhida:")
            for d in chute:
                print(f"    {d:02d}: score {score[d]:.2f}")
        else:
            chute = sorted(np.random.default_rng().choice(range(1,61),6,replace=False))
            print(f"\n  Sem sinalizador com sinal → chute por frequência.")
    else:
        # fallback: frequência recente
        freq = np.zeros(61)
        for c in concs[-100:]:
            for x in reais[c]: freq[x] += 1
        chute = sorted(sorted(range(1,61), key=lambda d:-freq[d])[:6])
        print(f"\n  Chute para {prox} (frequência recente): "
              f"{' '.join(f'{x:02d}' for x in chute)}")

    print(f"\n  AVISO: nenhum método passou na verificação estatística até agora.")
    print(f"  Este chute NÃO tem vantagem comprovada sobre escolha aleatória.")
    return chute, prox


# ═══════════ RELATÓRIO ══════════════════════════════════════════════════════

def relatorio(correl, prova, chute_info):
    wb = openpyxl.Workbook()
    HF = Font(bold=True, color="FFFFFF"); HFIL = PatternFill("solid", fgColor="1A3A5C")
    OK = PatternFill("solid", fgColor="D4EDDA"); GOR = PatternFill("solid", fgColor="FFE066")
    AL = Alignment(horizontal="center")
    def cab(ws, cols):
        ws.append(cols)
        for c in ws[1]: c.font = HF; c.fill = HFIL; c.alignment = AL

    ws = wb.active; ws.title = "CHUTE_FUTURO"
    if chute_info:
        chute, prox = chute_info
        cab(ws, ["concurso", "d1","d2","d3","d4","d5","d6"])
        ws.append([prox]+list(chute))
        for c in range(1,8): ws.cell(2,c).fill = GOR
    for col,w in zip("ABCDEFG",[10,6,6,6,6,6,6]): ws.column_dimensions[col].width=w

    if prova:
        ws2 = wb.create_sheet("PROVA_REAL")
        cab(ws2, ["sinalizador","P_ge2_%","P_ge3_%","z"])
        for r in prova[:40]:
            ws2.append([r["nome"], round(100*r["p_ge2"],1), round(100*r["p_ge3"],1),
                        round(r["z"],2)])
            if r["z"]>2:
                for c in range(1,5): ws2.cell(ws2.max_row,c).fill=OK
        for col,w in zip("ABCD",[26,10,10,8]): ws2.column_dimensions[col].width=w

    if correl:
        ws3 = wb.create_sheet("CORRELACOES")
        cab(ws3, ["metrica","lag1","lag2","lag3","lag5","controle","significativo"])
        for a in correl:
            ws3.append([a["metrica"]]+[round(x,3) for x in a["lags"]]+
                       [round(a["controle"],3), "SIM" if a["significativo"] else "nao"])
        for col,w in zip("ABCDEFG",[14,8,8,8,8,9,12]): ws3.column_dimensions[col].width=w

    wb.save(os.path.join(RAIZ, "Resultado", "arch_relatorios", "ARCH_MODULO9_RELATORIO.xlsx"))


# ═══════════ PRINCIPAL ══════════════════════════════════════════════════════

def main():
    reais, concs = carregar()
    print(f"[dados] {len(concs)} concursos")

    correl = prova = chute_info = None

    if "--correlacoes" in sys.argv or "--sequencia" in sys.argv:
        correl = buscar_correlacoes(reais, concs)
    if "--prova" in sys.argv or "--sequencia" in sys.argv:
        prova = prova_real(reais, concs)
    if "--chute" in sys.argv or "--sequencia" in sys.argv:
        chute_info = chute_futuro(reais, concs, prova)

    if not any([correl, prova, chute_info]):
        print("\nUso: --correlacoes | --prova | --chute | --sequencia")
        print("  --sequencia faz tudo, um atrás do outro.")
        return

    relatorio(correl, prova, chute_info)
    print(f"\n[OK] ARCH_MODULO9_RELATORIO.xlsx")


if __name__ == "__main__":
    main()
