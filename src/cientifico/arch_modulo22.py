# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS - MODULO 22: EMPILHADOR POR REGIME (sair do acaso)
==================================================================
A tese do Doug (fato ja testado no projeto, MAPA parte 2.6/2.5):
  - Tecnica dominante REPETE dentro de um periodo: 40% vs 1.6% (z=+9.72)
  - Tecnicas de clusters DIFERENTES cobrem +42%
  - O acaso fica tendencioso a padroes fixos em periodos especificos.

Os modulos anteriores ou mediam z abstrato (M1-3) ou provavam que a media
global e acaso (M21). Nenhum EXPLORAVA o efeito de periodo pra melhorar a
taxa. Este faz isso: escolhe o metodo certo PARA O REGIME ATUAL, em vez de
um metodo fixo pra tudo, e mede walk-forward se isso bate o metodo fixo.

REGRA DE OURO: nunca uma formula fixa pra tudo (instrucao antiga do Doug).
A Mega trabalha por regimes; aplica-se a formula certa de cada regime.

O QUE FAZ:
  1. PERSISTENCIA   [--persistencia] o metodo campeao de um periodo continua
     campeao no periodo seguinte? (o efeito z=+9.72, medido limpo)
  2. SELECAO/REGIME [--regime]  walk-forward: usa o metodo campeao recente
     de cada regime, compara com metodo fixo, aleatorio e teorico
  3. STACK CLUSTER  [--stack]   junta campeao-do-regime + metodo de cluster
     diferente num pool, mede cobertura vs aleatorio
  4. CHUTE REGIME   [--chute]   aplica ao ultimo concurso -> palpite focado
  5. TUDO           [--tudo]

Uso: python arch_modulo22.py --persistencia | --regime | --stack
                            | --chute | --tudo

HONESTIDADE: tudo walk-forward (regime e campeao vem SO do passado). Se a
selecao por regime NAO bater o metodo fixo, o relatorio diz - porque
"dominar um periodo" pode nao virar taxa preditiva (o ganho pode ser
+0.001/concurso, como o MAPA ja alertou).
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, sys, re
from math import comb
import numpy as np

try:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
except ImportError:
    print("pip install openpyxl numpy"); sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
rng = np.random.default_rng(2026)


def carregar():
    cam = os.path.join(RAIZ, "dados_sena", "saida_tratada.xlsx")
    wb = openpyxl.load_workbook(cam, read_only=True, data_only=True)
    ws = wb["MegasenaEpreCal"]
    reais = {}
    for r in list(ws.iter_rows(values_only=True))[1:]:
        try:
            c = int(r[0])
            n = set(int(x) for x in re.findall(r'\d{1,2}', str(r[2])) if 1 <= int(x) <= 60)
            if len(n) == 6:
                reais[c] = n
        except Exception:
            pass
    concs = sorted(reais)
    B = np.zeros((len(concs), 61), dtype=np.int32)
    for i, c in enumerate(concs):
        for d in reais[c]:
            B[i, d] = 1
    return reais, concs, B


# --------------------------------------- metodos limpos (picks por concurso)
def _freq(B, i, jan):
    return B[max(0, i - jan):i, 1:].sum(0)

def _atraso(B, i):
    at = np.full(60, i, dtype=float)
    for d in range(1, 61):
        idx = np.where(B[:i, d] == 1)[0]
        if len(idx):
            at[d - 1] = i - idx[-1]
    return at

METODOS = ["quentes10", "quentes20", "quentes50", "quentes100",
           "frios50", "atrasados", "momentum"]

def picks_no_concurso(B, i):
    """top-6 de cada metodo no concurso i (so passado). retorna dict->set."""
    P = {}
    for j in (10, 20, 50, 100):
        P[f"quentes{j}"] = set((np.argsort(-_freq(B, i, j))[:6] + 1).tolist())
    P["frios50"] = set((np.argsort(_freq(B, i, 50))[:6] + 1).tolist())
    P["atrasados"] = set((np.argsort(-_atraso(B, i))[:6] + 1).tolist())
    f15, f60 = _freq(B, i, 15), _freq(B, i, 60)
    P["momentum"] = set((np.argsort(-(f15 - f60 / 4.0))[:6] + 1).tolist())
    return P

def regime_de(B, i):
    """assinatura do regime a partir do PASSADO recente (sem ver o alvo)."""
    if i < 6:
        return (0, 0)
    ult = B[i - 1, 1:]
    dez = np.where(ult == 1)[0] + 1
    soma = int(dez.sum())
    pares = int(sum(1 for x in dez if x % 2 == 0))
    tsoma = 0 if soma < 160 else (1 if soma < 200 else 2)   # tercil de soma
    tpar = 0 if pares <= 2 else 1                            # paridade
    return (tsoma, tpar)


def _precompute(B, concs):
    """picks e regime por concurso, uma vez (custa caro, faz so 1x)."""
    picks = [None] * len(concs)
    regs = [None] * len(concs)
    warm = max(200, int(len(concs) * 0.4))
    for i in range(1, len(concs)):
        if i >= warm - 1:
            picks[i] = picks_no_concurso(B, i)
        regs[i] = regime_de(B, i)
    return picks, regs, warm


# ================================================ 1. PERSISTENCIA
def persistencia(reais, concs, B, P=100):
    print("\n" + "=" * 70)
    print(f"  1. PERSISTENCIA - o campeao de um bloco repete no seguinte? (P={P})")
    print("=" * 70)
    n = len(concs)
    blocos = []
    for ini in range(1, n - 1, P):
        fim = min(ini + P, n - 1)
        acc = {m: [] for m in METODOS}
        for i in range(max(ini, 1), fim):
            pk = picks_no_concurso(B, i)
            alvo = reais[concs[i + 1]]
            for m in METODOS:
                acc[m].append(len(pk[m] & alvo))
        med = {m: float(np.mean(v)) for m, v in acc.items() if v}
        if med:
            camp = max(med, key=med.get)
            blocos.append(camp)
    # taxa de repeticao campeao->campeao vs esperado (1/n_metodos)
    rep = sum(1 for a, b in zip(blocos, blocos[1:]) if a == b)
    tot = len(blocos) - 1
    esp = 1.0 / len(METODOS)
    taxa = rep / tot if tot else 0
    print(f"\n  Blocos avaliados: {len(blocos)}")
    print(f"  Campeao repete no bloco seguinte: {rep}/{tot} = {100*taxa:.1f}%")
    print(f"  Esperado por acaso (1/{len(METODOS)} metodos): {100*esp:.1f}%")
    if taxa > esp * 1.5:
        print("  -> PERSISTE acima do acaso (o efeito que o Doug apontou existe).")
    else:
        print("  -> No conjunto de metodos LIMPOS, o campeao nao persiste muito")
        print("     acima do acaso. (O z=+9.72 do projeto era sobre as 63")
        print("     tecnicas externas, nao sobre estes 7 metodos internos.)")
    return taxa, esp


# ================================================ 2. SELECAO POR REGIME
def selecao_regime(reais, concs, B):
    print("\n" + "=" * 70)
    print("  2. SELECAO POR REGIME - metodo certo pra cada regime (walk-forward)")
    print("=" * 70)
    picks, regs, warm = _precompute(B, concs)
    n = len(concs)
    # historico por regime: acerto de cada metodo, so passado
    hist = {}   # regime -> {metodo: [acertos]}
    reg_ac = flat_ac = rand_ac = 0
    reg2 = flat2 = 0
    tot = 0
    # metodo fixo global = quentes50 (referencia)
    fixo = "quentes50"
    print(f"\n  Compara 3 estrategias no futuro:")
    print(f"    REGIME = usa o campeao historico DO REGIME atual")
    print(f"    FIXO   = usa sempre {fixo}")
    print(f"    ACASO  = 6 dezenas aleatorias\n")
    for i in range(1, n - 1):
        r = regs[i]
        # atualiza historico com o resultado de i (agora ja e passado p/ i+1)
        if i >= 1 and picks[i] is not None:
            pass
        if i >= warm:
            # escolhe campeao do regime a partir do historico acumulado
            h = hist.get(r, {})
            if h and all(len(v) >= 3 for v in h.values()):
                camp = max(h, key=lambda m: np.mean(h[m]))
            else:
                camp = fixo
            alvo = reais[concs[i + 1]]
            ar = len(picks[i][camp] & alvo)
            af = len(picks[i][fixo] & alvo)
            rp = set(rng.choice(np.arange(1, 61), 6, replace=False).tolist())
            arr = len(rp & alvo)
            reg_ac += ar; flat_ac += af; rand_ac += arr
            reg2 += ar >= 2; flat2 += af >= 2
            tot += 1
        # registra acerto observado de cada metodo neste regime (vira passado)
        if picks[i] is not None:
            alvo = reais[concs[i + 1]]
            h = hist.setdefault(r, {m: [] for m in METODOS})
            for m in METODOS:
                h[m].append(len(picks[i][m] & alvo))
    print(f"  {'estrategia':<10}{'media_acerto':>14}{'P(>=2)':>10}")
    print("  " + "-" * 34)
    print(f"  {'REGIME':<10}{reg_ac/tot:>14.4f}{100*reg2/tot:>9.1f}%")
    print(f"  {'FIXO':<10}{flat_ac/tot:>14.4f}{100*flat2/tot:>9.1f}%")
    print(f"  {'ACASO':<10}{rand_ac/tot:>14.4f}{'-':>10}")
    print()
    if reg_ac > flat_ac + 0.02 * tot / tot and reg_ac / tot > flat_ac / tot + 0.01:
        print("  -> SELECAO POR REGIME bate o metodo fixo. Vale levar pro M5")
        print("     (Bonferroni) e testar em outras janelas antes de confiar.")
    else:
        print("  -> Selecionar por regime NAO bateu o metodo fixo de forma clara.")
        print("     Saber qual metodo domina um regime nao virou taxa preditiva")
        print("     maior - o ganho, se existe, e pequeno demais pra separar do")
        print("     ruido com estes metodos. Precisa das tecnicas externas fortes")
        print("     (as 63) plugadas aqui pra testar a versao com mais potencial.")
    return reg_ac/tot, flat_ac/tot, rand_ac/tot


# ================================================ 3. STACK CLUSTER
def stack_cluster(reais, concs, B, Ks=(12, 15, 18)):
    print("\n" + "=" * 70)
    print("  3. STACK CLUSTER - campeao + metodo DIFERENTE, cobertura do pool")
    print("=" * 70)
    picks, regs, warm = _precompute(B, concs)
    n = len(concs)
    print("\n  Junta 2 metodos que cobrem dezenas diferentes (ideia dos clusters")
    print("  +42%). Mede se o pool fecha os 6 acima de um pool aleatorio.\n")
    print(f"  {'K':>4}{'fecha6(stack)':>15}{'fecha6(rand)':>14}{'>=5':>8}")
    print("  " + "-" * 41)
    linhas = []
    for K in Ks:
        f6 = f5 = r6 = tot = 0
        for i in range(warm, n - 1):
            pk = picks[i]
            # par mais complementar: quentes50 + frios50 (opostos por construcao)
            pool = set(pk["quentes50"]) | set(pk["frios50"]) | set(pk["atrasados"])
            pool = set(list(pool)[:K])
            # completa com quentes100 se faltou
            for d in pk["quentes100"]:
                if len(pool) >= K: break
                pool.add(d)
            alvo = reais[concs[i + 1]]
            inter = len(pool & alvo)
            f6 += inter == 6; f5 += inter >= 5
            rp = set(rng.choice(np.arange(1, 61), len(pool), replace=False).tolist())
            r6 += len(rp & alvo) == 6
            tot += 1
        linhas.append((K, f6/tot, r6/tot, f5/tot))
        print(f"  {K:>4}{100*f6/tot:>14.2f}%{100*r6/tot:>13.2f}%{100*f5/tot:>7.1f}%")
    print("\n  Se 'stack' nao supera 'rand', a cobertura e so tamanho de pool")
    print("  (sinergia=0, lei do MAPA). Se superar, achou complementaridade real.")
    return linhas


# ================================================ 4. CHUTE POR REGIME
def chute_regime(reais, concs, B):
    print("\n" + "=" * 70)
    print("  4. CHUTE POR REGIME - palpite focado pro proximo concurso")
    print("=" * 70)
    picks, regs, warm = _precompute(B, concs)
    n = len(concs)
    # reconstroi historico por regime ate o fim
    hist = {}
    for i in range(1, n - 1):
        if picks[i] is None: continue
        alvo = reais[concs[i + 1]]
        h = hist.setdefault(regs[i], {m: [] for m in METODOS})
        for m in METODOS:
            h[m].append(len(picks[i][m] & alvo))
    i = n - 1
    r = regs[i]
    pk = picks_no_concurso(B, i)
    h = hist.get(r, {})
    camp = max(h, key=lambda m: np.mean(h[m])) if h else "quentes50"
    prox = concs[-1] + 1
    palpite = sorted(pk[camp])
    outro = "frios50" if "quentes" in camp else "quentes50"
    pool = sorted(set(pk[camp]) | set(pk[outro]) | set(pk["atrasados"]))
    print(f"\n  Regime atual (do ultimo concurso): {r}")
    print(f"  Metodo campeao historico deste regime: {camp}")
    print(f"\n  Palpite de 6 (metodo do regime) p/ concurso {prox}:")
    print("    " + " ".join(f"{d:02d}" for d in palpite))
    print(f"\n  Pool focado ({len(pool)} dezenas, stack de 3 metodos):")
    print("    " + " ".join(f"{d:02d}" for d in pool))
    print("\n  AVISO: ver --regime antes de confiar. Se a selecao por regime nao")
    print("  bateu o fixo no walk-forward, este palpite vale como pool de")
    print("  trabalho, nao como vantagem comprovada.")
    return palpite, pool, prox, camp


def salvar(per, sel, stk):
    HF = Font(bold=True, color="FFFFFF"); HFIL = PatternFill("solid", fgColor="1E2A3F")
    AL = Alignment(horizontal="center")
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "REGIME"
    ws.append(["estrategia", "media_acerto"])
    for c in ws[1]: c.font = HF; c.fill = HFIL; c.alignment = AL
    if sel:
        ws.append(["regime", round(sel[0], 4)])
        ws.append(["fixo", round(sel[1], 4)])
        ws.append(["acaso", round(sel[2], 4)])
    if stk:
        ws2 = wb.create_sheet("STACK")
        ws2.append(["K", "fecha6", "fecha6_rand", "p>=5"])
        for l in stk: ws2.append([l[0], round(l[1], 4), round(l[2], 4), round(l[3], 4)])
    wb.save(os.path.join(RAIZ, "Resultado", "arch_relatorios", "ARCH_MODULO22_RELATORIO.xlsx"))


def main():
    reais, concs, B = carregar()
    print(f"[dados] {len(concs)} concursos")
    tudo = "--tudo" in sys.argv
    per = sel = stk = ch = None
    if "--persistencia" in sys.argv or tudo: per = persistencia(reais, concs, B)
    if "--regime" in sys.argv or tudo:       sel = selecao_regime(reais, concs, B)
    if "--stack" in sys.argv or tudo:        stk = stack_cluster(reais, concs, B)
    if "--chute" in sys.argv or tudo:        ch = chute_regime(reais, concs, B)
    if not any([per, sel, stk, ch]) and not tudo:
        print("\nUso: --persistencia | --regime | --stack | --chute | --tudo")
        return
    salvar(per, sel, stk)
    print("\n[OK] ARCH_MODULO22_RELATORIO.xlsx")


if __name__ == "__main__":
    main()
