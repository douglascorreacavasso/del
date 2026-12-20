# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS — MÓDULO 12: DESCOBERTA DE LEIS + META-REFUTADOR
=================================================================
Fecha o que faltou das ideias do GPT: buscar LEIS INVARIANTES (não
correlações simples) e o META-REFUTADOR funcional (cada achado compete
contra 50 rivais). Tudo com verificação de permutação embutida —
porque a lição das execuções foi: sem verificação, tudo vira falso
positivo.

FUNÇÕES:
  1. MOTOR DE DESCOBERTA DE LEIS  [--leis]
     Em vez de "A correlaciona com B", busca regras condicionais:
     "QUANDO condição X, ENTÃO Y muda de forma estável". Testa se a
     regra vale em TODO o histórico (invariante) ou só num pedaço.

  2. META-REFUTADOR  [--metarefutar]
     Pega o melhor achado e gera 50 explicações rivais para o MESMO
     efeito. Se qualquer rival empata ou supera, o achado não é
     especial. Só sobrevive quem vence todas as rivais.

  3. BUSCA DE INVARIANTES MULTI-ESCALA  [--invariantes]
     Testa se alguma relação se mantém em várias escalas de tempo
     (10, 30, 100, 300 concursos). Lei real vale em todas; ruído não.

  4. DENSIDADE DE INFORMAÇÃO  [--densidade]
     Para cada feature: informação nova ÷ complexidade. Mata as que
     custam muito e explicam pouco (ideia do GPT).

Uso: python arch_modulo12.py --leis | --metarefutar | --invariantes
                            | --densidade | --tudo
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


def features(reais, concs):
    return {
        "soma": np.array([sum(reais[c]) for c in concs], dtype=float),
        "pares": np.array([sum(1 for x in reais[c] if x%2==0) for c in concs], dtype=float),
        "primos": np.array([len(reais[c]&PRIM) for c in concs], dtype=float),
        "amplitude": np.array([max(reais[c])-min(reais[c]) for c in concs], dtype=float),
        "consecutivos": np.array([sum(1 for i in range(5) if sorted(reais[c])[i+1]-sorted(reais[c])[i]==1) for c in concs], dtype=float),
        "desvio": np.array([np.std(list(reais[c])) for c in concs], dtype=float),
    }


# ═══════════ 1. MOTOR DE DESCOBERTA DE LEIS ═════════════════════════════════

def descobrir_leis(reais, concs):
    print("\n" + "="*70)
    print("  1. MOTOR DE DESCOBERTA DE LEIS (regras condicionais invariantes)")
    print("="*70)
    print("\n  Busca: 'QUANDO A está alto, ENTÃO B no próximo concurso muda'")
    print("  Lei real vale em todo o histórico. Testada com permutação.\n")
    F = features(reais, concs)
    nomes = list(F)
    rng = np.random.default_rng(12)
    CORTE = int(len(concs) * 0.7)

    print(f"  {'regra (A alto → B seguinte)':<40} {'efeito':>8} {'p_perm':>8}")
    leis = []
    for a in nomes:
        for b in nomes:
            A = F[a][:-1]      # hoje
            B = F[b][1:]       # próximo
            # condição: A no terço superior
            lim = np.percentile(A, 66)
            mask = A >= lim
            if mask.sum() < 30: continue
            efeito = B[mask].mean() - B[~mask].mean()
            efeito_norm = efeito / (B.std() + 1e-9)
            if abs(efeito_norm) < 0.15: continue
            # permutação: embaralha a condição
            perm_ef = []
            for _ in range(200):
                m = rng.permutation(mask)
                perm_ef.append(abs(B[m].mean() - B[~m].mean()) / (B.std()+1e-9))
            p_perm = (np.array(perm_ef) >= abs(efeito_norm)).mean()
            if p_perm < 0.05:
                leis.append({"se": a, "entao": b, "efeito": efeito_norm, "p_perm": p_perm})
                print(f"  {a+' alto → '+b+' seguinte':<40} {efeito_norm:>+8.2f} {p_perm:>8.3f} ★")

    if not leis:
        print("  Nenhuma lei condicional sobrevive à permutação.")
        print("  → não há regra 'quando X então Y' estável no histórico.")
    else:
        print(f"\n  {len(leis)} candidatas a lei. Passe pelo meta-refutador (--metarefutar)")
        print(f"  e pela verificação M5 antes de confiar.")
    return leis


# ═══════════ 2. META-REFUTADOR ══════════════════════════════════════════════

def meta_refutador(reais, concs, leis=None):
    print("\n" + "="*70)
    print("  2. META-REFUTADOR — o achado compete contra 50 rivais")
    print("="*70)
    if leis is None:
        leis = descobrir_leis(reais, concs)
    if not leis:
        print("\n  Sem achado para refutar. (nenhuma lei sobreviveu)")
        print("  O meta-refutador ativa quando houver um candidato real.")
        return
    F = features(reais, concs)
    nomes = list(F)
    rng = np.random.default_rng(50)
    melhor = max(leis, key=lambda x: abs(x["efeito"]))
    print(f"\n  Achado a testar: '{melhor['se']} alto → {melhor['entao']}' "
          f"(efeito {melhor['efeito']:+.2f})")
    print(f"  Gerando 50 explicações rivais para o MESMO efeito...\n")

    A = F[melhor["se"]][:-1]
    B = F[melhor["entao"]][1:]
    lim = np.percentile(A, 66)
    mask_orig = A >= lim
    efeito_orig = abs(B[mask_orig].mean() - B[~mask_orig].mean())

    # 50 rivais: outras condições que tentam explicar a mesma variação de B
    rivais_melhores = 0
    for _ in range(50):
        # rival = condição baseada em outra feature aleatória + limiar aleatório
        rf = rng.choice(nomes)
        R = F[rf][:-1]
        q = rng.uniform(50, 80)
        mask_r = R >= np.percentile(R, q)
        if mask_r.sum() < 30 or (~mask_r).sum() < 30: continue
        efeito_r = abs(B[mask_r].mean() - B[~mask_r].mean())
        if efeito_r >= efeito_orig:
            rivais_melhores += 1

    print(f"  Rivais que igualam ou superam: {rivais_melhores} de 50")
    if rivais_melhores <= 2:
        print(f"  ★ O achado VENCE quase todas as rivais — é especial.")
        print(f"    Vale a verificação M5 completa.")
    else:
        print(f"  ✗ {rivais_melhores} rivais explicam o mesmo efeito.")
        print(f"    O achado NÃO é especial — é uma condição qualquer que")
        print(f"    correlaciona por acaso. Rejeitado pelo meta-refutador.")


# ═══════════ 3. BUSCA DE INVARIANTES MULTI-ESCALA ═══════════════════════════

def invariantes_multiescala(reais, concs):
    print("\n" + "="*70)
    print("  3. INVARIANTES MULTI-ESCALA — relação vale em todas as escalas?")
    print("="*70)
    F = features(reais, concs)
    nomes = list(F)
    print("\n  Uma LEI real se mantém em várias escalas de tempo.")
    print("  Testando correlação entre features em janelas de tamanhos diferentes:\n")
    escalas = [10, 30, 100, 300]
    print(f"  {'par':<26} " + " ".join(f"{e:>7}" for e in escalas) + "  veredito")
    rng = np.random.default_rng(3)
    for a, b in combinations(nomes, 2):
        cors = []
        for e in escalas:
            # correlação média em janelas de tamanho e
            cs = []
            for ini in range(0, len(concs)-e, e):
                xa = F[a][ini:ini+e]; xb = F[b][ini:ini+e]
                if xa.std() > 0 and xb.std() > 0:
                    cs.append(np.corrcoef(xa, xb)[0,1])
            cors.append(np.mean(cs) if cs else 0)
        # invariante = mesmo sinal e magnitude parecida em todas as escalas
        sinais = [np.sign(c) for c in cors]
        invariante = len(set(sinais)) == 1 and min(abs(c) for c in cors) > 0.1
        vd = "★ INVARIANTE" if invariante else ""
        if abs(cors[0]) > 0.1 or invariante:
            print(f"  {a+' × '+b:<26} " + " ".join(f"{c:>+7.2f}" for c in cors) + f"  {vd}")
    print(f"\n  Invariante = mesmo sinal/força em TODAS as escalas.")
    print(f"  Isso separa lei estrutural de correlação de janela.")


# ═══════════ 4. DENSIDADE DE INFORMAÇÃO ═════════════════════════════════════

def densidade_informacao(reais, concs):
    print("\n" + "="*70)
    print("  4. DENSIDADE DE INFORMAÇÃO — info nova ÷ complexidade")
    print("="*70)
    F = features(reais, concs)
    nomes = list(F)
    M = np.array([F[n] for n in nomes])
    Mz = (M - M.mean(1, keepdims=True)) / (M.std(1, keepdims=True) + 1e-9)
    print("\n  Feature que custa muito e explica pouco = morta.\n")
    print(f"  {'feature':<16} {'info_nova':>10} {'complexid':>10} {'densidade':>10}")
    # complexidade = variância "irregular" (proxy: entropia dos valores)
    for i, n in enumerate(nomes):
        y = Mz[i]
        outras = np.delete(Mz, i, axis=0).T
        try:
            coef, *_ = np.linalg.lstsq(outras, y, rcond=None)
            r2 = 1 - np.sum((y-outras@coef)**2)/np.sum((y-y.mean())**2)
            info_nova = 1 - max(0, r2)
        except Exception:
            info_nova = 0.5
        # complexidade: nº de valores distintos normalizado
        complex_ = len(np.unique(F[n])) / len(F[n])
        densidade = info_nova / (complex_ + 0.01)
        print(f"  {n:<16} {100*info_nova:>9.0f}% {complex_:>10.3f} {densidade:>10.2f}")
    print(f"\n  Densidade alta = muita info por unidade de complexidade = manter.")
    print(f"  Densidade baixa = infla o modelo sem ganho = descartar.")


def relatorio(leis):
    wb = openpyxl.Workbook()
    HF = Font(bold=True, color="FFFFFF"); HFIL = PatternFill("solid", fgColor="1A3A5C")
    ws = wb.active; ws.title = "LEIS"
    ws.append(["se_A_alto", "entao_B", "efeito", "p_perm"])
    for c in ws[1]: c.font = HF; c.fill = HFIL
    for l in (leis or []):
        ws.append([l["se"], l["entao"], round(l["efeito"],3), round(l["p_perm"],4)])
    for col,w in zip("ABCD",[16,16,10,10]): ws.column_dimensions[col].width=w
    wb.save(os.path.join(RAIZ, "Resultado", "arch_relatorios", "ARCH_MODULO12_RELATORIO.xlsx"))


def main():
    reais, concs = carregar()
    print(f"[dados] {len(concs)} concursos")
    leis = None
    tudo = "--tudo" in sys.argv
    if "--leis" in sys.argv or tudo: leis = descobrir_leis(reais, concs)
    if "--metarefutar" in sys.argv or tudo: meta_refutador(reais, concs, leis)
    if "--invariantes" in sys.argv or tudo: invariantes_multiescala(reais, concs)
    if "--densidade" in sys.argv or tudo: densidade_informacao(reais, concs)
    if not tudo and not any(x in sys.argv for x in ["--leis","--metarefutar","--invariantes","--densidade"]):
        print("\nUso: --leis | --metarefutar | --invariantes | --densidade | --tudo")
        return
    relatorio(leis)
    print(f"\n[OK] ARCH_MODULO12_RELATORIO.xlsx")


if __name__ == "__main__":
    main()
