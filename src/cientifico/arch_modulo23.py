# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS - MODULO 23: CACA AO VIES REAL + CACADOR DE CONTAMINACAO
=======================================================================
O que a ultima execucao revelou (dados reais, 3032/3034 concursos):

  1. O CAMINHO CERTO: pools montados por estrutura recente (trajetoria do
     M20, frequencia) cobrem o sorteio ACIMA do teorico, de forma
     CONSISTENTE em todo tamanho de pool. Ex (M20 --prever): pool 15,
     >=3 acertos = 20.5% contra ~16% teorico. E o unico lead que inclina
     positivo contra a linha do acaso - nao contra o baseline barulhento.

  2. O PROBLEMA QUE SOBROU: a trava de sanidade AINDA acusa 8.3% de quadra
     nos modulos antigos (194x o teorico) porque eles leem o
     saida_tratada_COMPLETO.xlsx, que tem uma coluna com a dezena do
     proprio sorteio. ~20 modulos ainda comem esse veneno.

Este modulo ataca os dois:
  A. CACADOR DE CONTAMINACAO [--cacar]  varre as colunas do COMPLETO e
     aponta QUAL contem a dezena sorteada (a fonte do 8.3%). Resolve na
     raiz - depois e so apagar a coluna.
  B. VIES REAL PERSISTE?     [--vies]   a frequencia das dezenas e nao
     uniforme E se repete entre 1a e 2a metade? (se sim, ha vies de bola
     real, e pool quente cobre mais de verdade)
  C. POOL LIMPO RIGOROSO     [--pool]   re-testa o lead do M20 no arquivo
     LIMPO, com baseline teorico exato + correcao de Bonferroni. Se
     sobreviver, e sinal; se sumir, era artefato do COMPLETO.
  D. MELHOR POOL             [--melhor] monta o melhor pool + par
     consecutivo (payout) pro proximo concurso.

Uso: python arch_modulo23.py --cacar | --vies | --pool | --melhor | --tudo
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, sys, re
from math import comb, sqrt
import numpy as np

try:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
except ImportError:
    print("pip install openpyxl numpy"); sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
rng = np.random.default_rng(2026)

def _limpo():
    return os.path.join(RAIZ, "dados_sena", "saida_tratada.xlsx")
def _completo():
    return os.path.join(RAIZ, "dados_sena", "saida_tratada_COMPLETO.xlsx")


def carregar(path=None):
    cam = path or _limpo()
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


def _hiper(m, K):
    """P(>=m acertos) com um pool fixo de K dezenas (sorteio uniforme)."""
    return sum(comb(K, k) * comb(60 - K, 6 - k) for k in range(m, 7)) / comb(60, 6)


# ============================================ A. CACADOR DE CONTAMINACAO
def cacar_contaminacao():
    print("\n" + "=" * 70)
    print("  A. CACADOR DE CONTAMINACAO - qual coluna contem a dezena sorteada?")
    print("=" * 70)
    if not os.path.isfile(_completo()):
        print("\n  saida_tratada_COMPLETO.xlsx nao encontrado - nada a varrer.")
        print("  (Os modulos limpos ja usam saida_tratada.xlsx.)")
        return []
    wb = openpyxl.load_workbook(_completo(), read_only=True, data_only=True)
    ws = wb["MegasenaEpreCal"]
    rows = list(ws.iter_rows(values_only=True))
    header = [str(c) if c is not None else f"col{j}" for j, c in enumerate(rows[0])]
    ncol = len(header)
    # dezenas sorteadas por linha (coluna indice 2)
    draws = []
    for r in rows[1:]:
        n = set(int(x) for x in re.findall(r'\d{1,2}', str(r[2])) if 1 <= int(x) <= 60)
        draws.append(n if len(n) == 6 else None)
    print(f"\n  Varrendo {ncol} colunas x {len(draws)} linhas...")
    print("  (uma coluna aleatoria bate a dezena em ~10% das linhas; a")
    print("   contaminada bate em quase 100%)\n")
    suspeitas = []
    for j in range(3, ncol):          # pula concurso/data/sorteadas
        bate = tot = 0
        for r, dr in zip(rows[1:], draws):
            if dr is None or j >= len(r):
                continue
            v = r[j]
            try:
                vi = int(float(v))
            except (TypeError, ValueError):
                continue
            tot += 1
            if vi in dr:
                bate += 1
        if tot >= 100:
            taxa = bate / tot
            if taxa > 0.30:
                suspeitas.append((header[j], j, taxa))
    suspeitas.sort(key=lambda x: -x[2])
    if suspeitas:
        print(f"  {'coluna':<28}{'indice':>7}{'bate_dezena':>13}")
        print("  " + "-" * 48)
        for nome, j, taxa in suspeitas[:15]:
            flag = "  <== VAZAMENTO" if taxa > 0.6 else "  suspeita"
            print(f"  {nome[:26]:<28}{j:>7}{100*taxa:>12.1f}%{flag}")
        print(f"\n  ACAO: apague as colunas marcadas VAZAMENTO do COMPLETO (ou")
        print("  aponte os modulos antigos para saida_tratada.xlsx). Isso mata")
        print("  o 8.3% artefato de uma vez em todos os modulos.")
    else:
        print("  Nenhuma coluna com taxa suspeita (>30%). O COMPLETO parece limpo")
        print("  nesta varredura - a contaminacao pode estar em outra aba.")
    return suspeitas


# ============================================ B. VIES REAL PERSISTE?
def vies_real(reais, concs, B):
    print("\n" + "=" * 70)
    print("  B. VIES REAL - a frequencia das dezenas e nao uniforme e persiste?")
    print("=" * 70)
    freq = B[:, 1:].sum(0).astype(float)
    n = len(concs)
    esp = n * 6 / 60.0
    chi2 = float(((freq - esp) ** 2 / esp).sum())
    # qui-quadrado 59 gl: critico ~77.9 (p=0.05), ~88.4 (p=0.01)
    print(f"\n  Qui-quadrado de uniformidade (59 gl): {chi2:.1f}")
    print(f"    critico 0.05 = 77.9 | 0.01 = 88.4")
    unif = "NAO uniforme (p<0.05)" if chi2 > 77.9 else "compativel com uniforme"
    print(f"    -> {unif}")
    # persistencia: freq 1a metade vs 2a metade
    meio = n // 2
    f1 = B[:meio, 1:].sum(0).astype(float)
    f2 = B[meio:, 1:].sum(0).astype(float)
    r = float(np.corrcoef(f1, f2)[0, 1])
    # controle: mesma correlacao em dados embaralhados no tempo
    ctrl = []
    for _ in range(200):
        perm = rng.permutation(n)
        Bp = B[perm]
        c = np.corrcoef(Bp[:meio, 1:].sum(0), Bp[meio:, 1:].sum(0))[0, 1]
        ctrl.append(c)
    mu, sd = float(np.mean(ctrl)), float(np.std(ctrl))
    z = (r - mu) / (sd + 1e-9)
    print(f"\n  Correlacao freq(1a metade) x freq(2a metade): r = {r:+.3f}")
    print(f"    controle embaralhado: {mu:+.3f} +- {sd:.3f}  -> z = {z:+.1f}")
    if z > 2.5 and r > 0:
        print("    -> VIES PERSISTE: dezenas quentes tendem a seguir quentes.")
        print("       Pool quente cobre mais de verdade (nao e so tamanho).")
    else:
        print("    -> NAO persiste: a nao-uniformidade e flutuacao amostral, nao")
        print("       vies de bola. Freq passada nao preve freq futura.")
    return chi2, r, z


# ============================================ C. POOL LIMPO RIGOROSO
def _freq(B, i, jan):
    return B[max(0, i - jan):i, 1:].sum(0)

def pool_limpo(reais, concs, B, Ks=(12, 15, 18, 20)):
    print("\n" + "=" * 70)
    print("  C. POOL LIMPO RIGOROSO - o lead do M20 sobrevive no arquivo limpo?")
    print("=" * 70)
    warm = max(200, int(len(concs) * 0.4))
    N = len(concs) - 1 - warm
    print(f"\n  Testa 2 construcoes de pool contra o HIPERGEOMETRICO exato (o")
    print(f"  baseline certo, nao o aleatorio barulhento do M20), com Bonferroni.")
    print(f"  FREQ = top-K por frequencia | TRAJ = K mais perto do centro previsto\n")
    # centro de massa (mesmo mapa do M20)
    POS = np.array([((d - 1) // 10, (d - 1) % 10) for d in range(1, 61)], dtype=float)
    def cm(dez):
        return POS[[d - 1 for d in dez]].mean(0)
    CM = np.array([cm(sorted(np.where(B[i, 1:] == 1)[0] + 1)) for i in range(len(concs))])
    print(f"  {'pool':>6}{'K':>4}{'>=3 obt':>10}{'>=3 teo':>10}{'z3':>7}"
          f"{'>=4 obt':>10}{'z4':>7}")
    print("  " + "-" * 54)
    linhas = []
    zcrit = 2.807
    achou = False
    for etiqueta in ("FREQ", "TRAJ"):
        for K in Ks:
            h3 = h4 = 0
            for i in range(warm, len(concs) - 1):
                if etiqueta == "FREQ":
                    f = _freq(B, i, 200)
                    pool = set((np.argsort(-f)[:K] + 1).tolist())
                else:
                    mov = np.diff(CM[:i + 1], axis=0)
                    rho0 = np.corrcoef(mov[:-1, 0], mov[1:, 0])[0, 1] if len(mov) > 3 else 0
                    rho1 = np.corrcoef(mov[:-1, 1], mov[1:, 1])[0, 1] if len(mov) > 3 else 0
                    prev = CM[i] + np.array([-rho0 * mov[-1, 0], -rho1 * mov[-1, 1]])
                    dist = np.linalg.norm(POS - prev, axis=1)
                    pool = set((np.argsort(dist)[:K] + 1).tolist())
                ac = len(pool & reais[concs[i + 1]])
                h3 += ac >= 3; h4 += ac >= 4
            p3, p4 = _hiper(3, K), _hiper(4, K)
            o3, o4 = h3 / N, h4 / N
            z3 = (o3 - p3) / sqrt(p3 * (1 - p3) / N)
            z4 = (o4 - p4) / sqrt(p4 * (1 - p4) / N)
            if z3 > zcrit or z4 > zcrit:
                achou = True
            linhas.append((etiqueta, K, o3, p3, z3, o4, p4, z4))
            print(f"  {etiqueta:>6}{K:>4}{100*o3:>9.1f}%{100*p3:>9.2f}%{z3:>7.1f}"
                  f"{100*o4:>9.2f}%{z4:>7.1f}")
        print("  " + "-" * 54)
    print(f"  Corte Bonferroni: |z| > {zcrit:.2f}  ({2*len(Ks)*2} testes)")
    if achou:
        print("  -> SOBREVIVE limpo e corrigido: pool cobre acima do teorico de")
        print("     forma significativa. Achado mais forte do projeto p/ COBERTURA.")
    else:
        print("  -> NAO sobrevive a Bonferroni no arquivo limpo. O 20.5% vs 16%")
        print("     do M20 era o baseline aleatorio barulhento (que ficou ABAIXO")
        print("     do teorico). Contra o teorico exato nao ha ganho: cobertura")
        print("     = tamanho do pool. O 'caminho' era miragem do baseline.")
    return linhas, achou


# ============================================ D. MELHOR POOL
def melhor_pool(reais, concs, B, K=18):
    print("\n" + "=" * 70)
    print("  D. MELHOR POOL - quente + par consecutivo (payout) p/ proximo")
    print("=" * 70)
    i = len(concs) - 1
    f = _freq(B, i, 200)
    pool = sorted((np.argsort(-f)[:K] + 1).tolist())
    # garante um par consecutivo (brecha de payout)
    tem_par = any(b - a == 1 for a, b in zip(pool, pool[1:]))
    if not tem_par and len(pool) >= 2:
        pool[-1] = pool[-2] + 1 if pool[-2] + 1 <= 60 else pool[-2] - 1
        pool = sorted(set(pool))
    prox = concs[-1] + 1
    print(f"\n  Pool de {len(pool)} dezenas (frequencia janela 200) p/ concurso {prox}:")
    print("    " + " ".join(f"{d:02d}" for d in pool))
    print("  Contem par consecutivo (menos gente dividindo se sair).")
    print("\n  AVISO: cobertura ~ tamanho do pool. A vantagem defensavel aqui e")
    print("  de PAYOUT (consecutivo), nao de prever a dezena.")
    return pool, prox


def salvar(cac, vies, pool, melhor):
    HF = Font(bold=True, color="FFFFFF"); HFIL = PatternFill("solid", fgColor="24303F")
    AL = Alignment(horizontal="center")
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "POOL_LIMPO"
    ws.append(["pool", "K", ">=3_obt", ">=3_teo", "z3", ">=4_obt", ">=4_teo", "z4"])
    for c in ws[1]: c.font = HF; c.fill = HFIL; c.alignment = AL
    if pool:
        for l in pool[0]:
            ws.append([l[0], l[1], round(l[2],4), round(l[3],4), round(l[4],2),
                       round(l[5],4), round(l[6],5), round(l[7],2)])
    if cac:
        ws2 = wb.create_sheet("CONTAMINACAO")
        ws2.append(["coluna", "indice", "bate_dezena"])
        for nome, j, taxa in cac[:20]:
            ws2.append([nome, j, round(taxa, 3)])
    wb.save(os.path.join(RAIZ, "Resultado", "arch_relatorios", "ARCH_MODULO23_RELATORIO.xlsx"))


def main():
    tudo = "--tudo" in sys.argv
    reais, concs, B = carregar()
    print(f"[dados] {len(concs)} concursos (arquivo LIMPO)")
    cac = vies = pool = melhor = None
    if "--cacar" in sys.argv or tudo:  cac = cacar_contaminacao()
    if "--vies" in sys.argv or tudo:   vies = vies_real(reais, concs, B)
    if "--pool" in sys.argv or tudo:   pool = pool_limpo(reais, concs, B)
    if "--melhor" in sys.argv or tudo: melhor = melhor_pool(reais, concs, B)
    if not any([cac, vies, pool, melhor]) and not tudo:
        print("\nUso: --cacar | --vies | --pool | --melhor | --tudo")
        return
    salvar(cac, vies, pool, melhor)
    print("\n[OK] ARCH_MODULO23_RELATORIO.xlsx")


if __name__ == "__main__":
    main()
