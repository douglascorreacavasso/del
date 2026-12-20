# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS - MODULO 20: RASTREADOR DE TRAJETORIA
=====================================================
A ideia do Doug (imagens do "sorting" que converge): tratar cada sorteio
como uma NUVEM de 6 pontos num mapa e seguir o MOVIMENTO dessa nuvem no
tempo. Em vez de prever quais dezenas saem (o projeto ja provou que nao
da), a gente pergunta: a nuvem se MOVE de um jeito previsivel? E, se move,
da pra empurrar o palpite pra onde ela esta indo?

POR QUE ISSO NAO E CHUTE CEGO:
  O modulo 19 ja achou UM sinal real e reproduzivel: a autocorrelacao do
  movimento do centro de massa e ~ -0.48 (p-permutacao = 0). Isso e
  REVERSAO A MEDIA (anti-persistencia): se a nuvem foi pra um lado num
  concurso, ela TENDE a voltar no proximo. Este modulo pega esse sinal e
  testa, walk-forward e contra controle aleatorio, se ele vira vantagem
  real de cobertura.

AS "COLUNAS QUE NAO TEMOS" (a sua sacada):
  Alem das variaveis que existem (soma, pares, centro de massa...), o PCA
  do estado revela dimensoes LATENTES - direcoes de movimento que nenhuma
  feature nomeia, mas que a trajetoria "sente". O modulo mede se essas
  colunas ocultas tambem se movem com estrutura (--latentes).

FUNCOES:
  1. RASTREAR TRAJETORIA   [--trajetoria] reproduz e mede o movimento
  2. COLUNAS LATENTES      [--latentes]   as dimensoes que nao nomeamos
  3. PREVER MOVIMENTO      [--prever]     walk-forward vs aleatorio
  4. CHUTE PELA TRAJETORIA [--chute]      pool para o proximo concurso
  5. TUDO                  [--tudo]

Uso: python arch_modulo20.py --trajetoria | --latentes | --prever
                            | --chute | --tudo

HONESTIDADE: todo teste e walk-forward (rho estimado so no passado, sem
vazamento) e sempre comparado com pool ALEATORIO do mesmo tamanho. Se nao
bater o acaso, o relatorio diz isso na cara.
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, sys, re, math
import numpy as np

try:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
except ImportError:
    print("pip install openpyxl numpy"); sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
rng = np.random.default_rng(20260804)


# ---------------------------------------------------------------- dados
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
            if len(n) == 6:
                reais[c] = n
        except Exception:
            pass
    concs = sorted(reais)
    return reais, concs


# ------------------------------------------------------ mapa geometrico
# dezena 1..60 -> (linha, coluna) num tabuleiro 6x10. Cada sorteio vira
# uma nuvem de 6 pontos; o "centro de massa" e a media desses pontos.
def _rc(d):
    return ((d - 1) // 10, (d - 1) % 10)   # linha 0..5, coluna 0..9

_POS = {d: _rc(d) for d in range(1, 61)}
_POS_ARR = np.array([_POS[d] for d in range(1, 61)], dtype=float)  # (60,2)


def centro_massa(dezenas):
    p = np.array([_POS[d] for d in dezenas], dtype=float)
    return p.mean(axis=0)   # (linha_media, coluna_media)


def estado(reais, concs):
    """Vetor de estado por concurso: features nomeadas + centro de massa."""
    S, CM = [], []
    for c in concs:
        d = sorted(reais[c])
        soma = sum(d)
        pares = sum(1 for x in d if x % 2 == 0)
        primos = sum(1 for x in d if x in {2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59})
        consec = sum(1 for a, b in zip(d, d[1:]) if b - a == 1)
        ampl = d[-1] - d[0]
        desv = float(np.std(d))
        cm = centro_massa(d)
        S.append([soma, pares, primos, consec, ampl, desv, cm[0], cm[1]])
        CM.append(cm)
    return np.array(S, dtype=float), np.array(CM, dtype=float)


def _autocorr_lag1(x):
    x = np.asarray(x, dtype=float)
    if len(x) < 3:
        return 0.0
    a, b = x[:-1], x[1:]
    if a.std() < 1e-9 or b.std() < 1e-9:
        return 0.0
    return float(np.corrcoef(a, b)[0, 1])


def _perm_p(valor, serie, n=2000):
    """p de permutacao: prob de ver |autocorr| >= observado embaralhando."""
    obs = abs(valor)
    cnt = 0
    for _ in range(n):
        s = rng.permutation(serie)
        if abs(_autocorr_lag1(s)) >= obs:
            cnt += 1
    return (cnt + 1) / (n + 1)


# ============================================ 1. RASTREAR TRAJETORIA
def rastrear_trajetoria(reais, concs):
    print("\n" + "=" * 70)
    print("  1. RASTREAR TRAJETORIA - a nuvem de sorteados se move?")
    print("=" * 70)
    S, CM = estado(reais, concs)
    mov = np.diff(CM, axis=0)              # movimento do centro de massa
    n = len(concs)
    # CONTROLE CORRETO: diferenciar uma serie independente JA gera autocorr
    # ~ -0.5 (diff de ruido = MA(1)). O null certo nao e permutacao: e o
    # proprio sorteio aleatorio passando pelo mesmo pipeline.
    ctrl0, ctrl1 = [], []
    for _ in range(120):
        seq = np.array([centro_massa(rng.choice(np.arange(1, 61), 6, replace=False))
                        for _ in range(n)])
        m = np.diff(seq, axis=0)
        ctrl0.append(_autocorr_lag1(m[:, 0]))
        ctrl1.append(_autocorr_lag1(m[:, 1]))
    banda = {"linha": (float(np.mean(ctrl0)), float(np.std(ctrl0))),
             "coluna": (float(np.mean(ctrl1)), float(np.std(ctrl1)))}
    print("\n  O centro de massa dos 6 sorteados desenha uma trajetoria.")
    print("  Medimos a autocorrelacao lag-1 do MOVIMENTO (nao da posicao).")
    print("  ATENCAO: diferenciar QUALQUER serie independente ja da ~ -0.5")
    print("  (diff de ruido = MA(1)). Por isso comparamos com o sorteio")
    print("  aleatorio no MESMO pipeline, nao com permutacao.\n")
    print(f"  {'eixo':<9}{'real':>8}{'aleatorio(media+-dp)':>24}  veredito")
    print("  " + "-" * 58)
    achou = []
    for eixo, idx in [("linha", 0), ("coluna", 1)]:
        r = _autocorr_lag1(mov[:, idx])
        mu, sd = banda[eixo]
        z = (r - mu) / (sd + 1e-9)
        if r < mu - 2.5 * sd:
            vd = f"* reverte ALEM do artefato (z={z:+.1f})"
            achou.append((eixo, r, z))
        elif r > mu + 2.5 * sd:
            vd = f"* persiste ALEM do artefato (z={z:+.1f})"
            achou.append((eixo, r, z))
        else:
            vd = f"= artefato de diff (z={z:+.1f})"
        print(f"  {eixo:<9}{r:>8.3f}{mu:>14.3f} +-{sd:>5.3f}  {vd}")
    print("\n  Se 'real' cai DENTRO da banda do aleatorio, a reversao e so o")
    print("  artefato matematico - nao ha memoria real para explorar.")
    if not achou:
        print("  >> Foi o caso aqui: o -0.5 e artefato. (Corrige o M19, que")
        print("     tinha lido isso como sinal real.)")
    return achou


# ============================================ 2. COLUNAS LATENTES
def colunas_latentes(reais, concs):
    print("\n" + "=" * 70)
    print("  2. COLUNAS LATENTES - as dimensoes que nao nomeamos")
    print("=" * 70)
    def escores_de(reais_d, concs_d):
        Sx, _ = estado(reais_d, concs_d)
        Zx = (Sx - Sx.mean(0)) / (Sx.std(0) + 1e-9)
        Ux, svx, _ = np.linalg.svd(Zx, full_matrices=False)
        return Ux * svx, svx ** 2 / (svx ** 2).sum()

    escores, var = escores_de(reais, concs)
    n = len(concs)
    K = min(6, escores.shape[1])
    # banda de controle por rank: mesma pipeline em sorteios aleatorios
    ctrl = [[] for _ in range(K)]
    for _ in range(40):
        rd = {c: set(rng.choice(np.arange(1, 61), 6, replace=False).tolist())
              for c in concs}
        ec, _ = escores_de(rd, concs)
        for k in range(K):
            ctrl[k].append(_autocorr_lag1(np.diff(ec[:, k])))
    print("\n  Sua ideia: existem 'colunas' que nao temos, mas sentimos pelo")
    print("  movimento. O PCA acha essas direcoes latentes. Testamos cada uma")
    print("  contra o MESMO pipeline em sorteios aleatorios (o null certo):\n")
    print(f"  {'latente':<9}{'var':>7}{'real':>8}{'aleatorio+-dp':>18}  veredito")
    print("  " + "-" * 55)
    reais_lat = []
    for k in range(K):
        r = _autocorr_lag1(np.diff(escores[:, k]))
        mu, sd = float(np.mean(ctrl[k])), float(np.std(ctrl[k]))
        z = (r - mu) / (sd + 1e-9)
        if abs(r - mu) > 2.5 * sd:
            vd = f"* alem do acaso (z={z:+.1f})"
            reais_lat.append(k + 1)
        else:
            vd = "= artefato de diff"
        print(f"  lat {k+1:<5}{100*var[k]:>6.1f}%{r:>8.3f}"
              f"{mu:>10.3f} +-{sd:>4.3f}  {vd}")
    print("\n  '*' = coluna oculta cujo movimento supera o do sorteio aleatorio")
    print("        no mesmo pipeline (a trajetoria 'bate em algo' de verdade).")
    if reais_lat:
        print(f"  Dimensoes ocultas com movimento REAL: {reais_lat}")
    else:
        print("  Nenhuma passou: todo o movimento latente e o artefato de diff.")
    return reais_lat


# ============================================ 3. PREVER MOVIMENTO
def _pool_perto(centro, k):
    """as k dezenas cujo (linha,coluna) esta mais perto do centro previsto."""
    dist = np.linalg.norm(_POS_ARR - centro, axis=1)
    idx = np.argsort(dist)[:k]
    return set((idx + 1).tolist())


def prever_movimento(reais, concs, ks=(12, 15, 18, 20)):
    print("\n" + "=" * 70)
    print("  3. PREVER MOVIMENTO - walk-forward vs aleatorio")
    print("=" * 70)
    S, CM = estado(reais, concs)
    n = len(concs)
    warm = max(200, int(n * 0.4))
    print(f"\n  Modelo: prev_mov = -rho * ultimo_mov (reversao). rho vem SO do")
    print(f"  passado (sem vazamento). Warmup {warm}, testa {n-warm-1} concursos.\n")
    print(f"  {'pool':>5}{'traj>=2':>9}{'rand>=2':>9}{'traj>=3':>9}"
          f"{'rand>=3':>9}{'cob_media':>11}{'rand_cob':>10}")
    print("  " + "-" * 62)
    linhas = []
    for k in ks:
        h2 = h3 = cob = 0
        r2 = r3 = rcob = 0
        tot = 0
        for i in range(warm, n - 1):
            mov = np.diff(CM[:i + 1], axis=0)            # movimentos ate i
            rho0 = _autocorr_lag1(mov[:, 0])
            rho1 = _autocorr_lag1(mov[:, 1])
            ult = mov[-1]
            prev = CM[i] + np.array([-rho0 * ult[0], -rho1 * ult[1]])
            pool = _pool_perto(prev, k)
            alvo = reais[concs[i + 1]]
            acer = len(pool & alvo)
            h2 += acer >= 2; h3 += acer >= 3; cob += acer
            # controle aleatorio: pool de k dezenas ao acaso
            rp = set(rng.choice(np.arange(1, 61), k, replace=False).tolist())
            ra = len(rp & alvo)
            r2 += ra >= 2; r3 += ra >= 3; rcob += ra
            tot += 1
        linhas.append((k, h2/tot, r2/tot, h3/tot, r3/tot, cob/tot, rcob/tot))
        print(f"  {k:>5}{100*h2/tot:>8.1f}%{100*r2/tot:>8.1f}%"
              f"{100*h3/tot:>8.1f}%{100*r3/tot:>8.1f}%"
              f"{cob/tot:>11.3f}{rcob/tot:>10.3f}")
    # veredito honesto
    print("\n  VEREDITO:")
    ganhou = any(l[1] > l[2] + 0.02 or l[5] > l[6] + 0.15 for l in linhas)
    if ganhou:
        print("  A trajetoria cobre MAIS que o aleatorio em alguma faixa.")
        print("  Vale a verificacao M5 (Bonferroni) antes de confiar.")
    else:
        print("  A trajetoria NAO bate o aleatorio de forma clara. O movimento")
        print("  do centro reverte (isso e real), mas empurrar o pool pra la")
        print("  nao aumenta a cobertura alem do que o tamanho do pool ja da.")
    return linhas


# ============================================ 4. CHUTE PELA TRAJETORIA
def chute_trajetoria(reais, concs, k=15):
    print("\n" + "=" * 70)
    print("  4. CHUTE PELA TRAJETORIA - pool para o proximo concurso")
    print("=" * 70)
    S, CM = estado(reais, concs)
    mov = np.diff(CM, axis=0)
    rho0 = _autocorr_lag1(mov[:, 0])
    rho1 = _autocorr_lag1(mov[:, 1])
    ult = mov[-1]
    prev = CM[-1] + np.array([-rho0 * ult[0], -rho1 * ult[1]])
    pool = sorted(_pool_perto(prev, k))
    prox = concs[-1] + 1
    # 6 dezenas mais centrais do pool
    dist = {d: np.linalg.norm(_POS_ARR[d-1] - prev) for d in pool}
    seis = sorted(sorted(pool, key=lambda d: dist[d])[:6])
    print(f"\n  Centro de massa atual : linha {CM[-1][0]:.2f}, coluna {CM[-1][1]:.2f}")
    print(f"  Movimento previsto    : reverte para linha {prev[0]:.2f}, "
          f"coluna {prev[1]:.2f}")
    print(f"\n  POOL sugerido ({k} dezenas) p/ concurso {prox}:")
    print("    " + " ".join(f"{d:02d}" for d in pool))
    print(f"\n  Se for jogar so 6 (mais centrais): "
          f"{' '.join(f'{d:02d}' for d in seis)}")
    print("\n  AVISO: cobertura sem vantagem comprovada sobre o acaso (ver")
    print("  --prever). Use como pool de trabalho, nao como previsao garantida.")
    return pool, seis, prox


# ------------------------------------------------------------- relatorio
def salvar_xlsx(traj, lat, prev, chute):
    HF = Font(bold=True, color="FFFFFF")
    HFIL = PatternFill("solid", fgColor="2F3B52")
    AL = Alignment(horizontal="center")
    wb = openpyxl.Workbook()
    ws = wb.active; ws.title = "PREVER_MOV"
    ws.append(["pool", "traj>=2", "rand>=2", "traj>=3", "rand>=3", "cob", "rand_cob"])
    for c in ws[1]:
        c.font = HF; c.fill = HFIL; c.alignment = AL
    for l in (prev or []):
        ws.append([l[0], round(l[1], 4), round(l[2], 4), round(l[3], 4),
                   round(l[4], 4), round(l[5], 3), round(l[6], 3)])
    for col, w in zip("ABCDEFG", [8, 10, 10, 10, 10, 8, 10]):
        ws.column_dimensions[col].width = w
    if chute:
        pool, seis, prox = chute
        ws2 = wb.create_sheet("CHUTE")
        ws2.append([f"concurso {prox}"])
        ws2.append(["pool"] + pool)
        ws2.append(["seis"] + seis)
    wb.save(os.path.join(RAIZ, "Resultado", "arch_relatorios", "ARCH_MODULO20_RELATORIO.xlsx"))


def main():
    reais, concs = carregar()
    print(f"[dados] {len(concs)} concursos")
    if len(concs) < 300:
        print("  poucos concursos para trajetoria confiavel.")
    tudo = "--tudo" in sys.argv
    traj = lat = prev = chute = None
    if "--trajetoria" in sys.argv or tudo:
        traj = rastrear_trajetoria(reais, concs)
    if "--latentes" in sys.argv or tudo:
        lat = colunas_latentes(reais, concs)
    if "--prever" in sys.argv or tudo:
        prev = prever_movimento(reais, concs)
    if "--chute" in sys.argv or tudo:
        chute = chute_trajetoria(reais, concs)
    if not any([traj, lat, prev, chute]) and not tudo:
        print("\nUso: --trajetoria | --latentes | --prever | --chute | --tudo")
        return
    salvar_xlsx(traj, lat, prev, chute)
    print("\n[OK] ARCH_MODULO20_RELATORIO.xlsx")


if __name__ == "__main__":
    main()
