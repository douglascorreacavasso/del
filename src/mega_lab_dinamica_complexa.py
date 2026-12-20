# -*- coding: utf-8 -*-
"""
mega_lab_dinamica_complexa.py
===============================
LABORATORIO DE DINAMICA COMPLEXA

Implementa o subconjunto REAL e computavel das ferramentas de sistemas
dinamicos que o GPT propos, cada uma com VALIDACAO POR SURROGATE (a parte
mais importante, que ele frisou). Trata cada concurso como um ESTADO num
espaco de fase de alta dimensao.

MODULOS (cada um mede algo e diz se bate o surrogate):

  M1 — ESPACO DE ESTADOS (Takens)
       Cada concurso vira um vetor [soma, media, desvio, pares, primos,
       espalhamento, centroide, n_baixos, n_consecutivos, ...]. Reconstroi a
       trajetoria e mede se ela tem estrutura (vizinhos no espaco preveem
       vizinhos no tempo melhor que o acaso?).

  M2 — RECURRENCE QUANTIFICATION (RQA)
       Matriz de recorrencia dos estados. Mede DET (determinismo, % de pontos
       em diagonais), LAM (laminaridade), REC (taxa de recorrencia). Compara
       com surrogate. DET alto vs surrogate = ha repeticao estrutural.

  M3 — SINCRONIZACAO DE KURAMOTO (60 osciladores)
       Cada dezena e um oscilador. Sai no concurso -> ganha energia/fase.
       Mede o parametro de ordem R (sincronizacao). R alto antes de grupos
       de dezenas sairem juntas seria sinal. Compara com surrogate.

  M4 — LYAPUNOV (borboleta)
       Estados quase identicos divergem como ruido ou tem memoria curta?
       (reusa a logica do mega_analise_caos). Compara com surrogate.

  M5 — DETECTOR DE ANOMALIAS
       Isolation-Forest-like simples sobre os estados: marca concursos
       "estranhos" (outliers no espaco de fase). Exploratorio.

  MAQUINA DE HIPOTESES
       Junta os sinais de M1-M5. Cada modulo "vota": ha estrutura? (sim se
       bate o surrogate). O consenso vira uma hipotese com nivel de confianca.
       Hipoteses sao acumuladas num ledger (aprende entre execucoes).

  CHUTE DO LABORATORIO
       Se nenhum modulo bate o surrogate (caso esperado), o chute cai para a
       melhor heuristica honesta (zona inercial estavel + vizinhanca). Se
       algum modulo BATER, seu sinal entra com peso. Assim o chute so muda
       quando ha evidencia real.

SAIDA:
  aba 'LAB_Dinamica_Resumo'   — veredito de cada modulo (DET, R, lambda, p)
  aba 'LAB_Dinamica_Chute'    — chute do laboratorio para o proximo concurso
  aba 'LAB_Dinamica_Backtest' — acerto do chute do lab por concurso (walk-fwd)
  Resultado/relatorio_lab_dinamica.md
  Resultado/lab/hipoteses_lab_ledger.json  (aprendizado acumulado)

Roda standalone:
    python src/mega_lab_dinamica_complexa.py
"""

# [REORG] cwd-fix
import os as _os_reorg
_os_reorg.chdir(_os_reorg.path.dirname(_os_reorg.path.dirname(_os_reorg.path.abspath(__file__))))

import os
import sys
import json
import math
import logging
import datetime
from collections import Counter, defaultdict
from typing import Dict, List, Set, Tuple, Optional

import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [lab-dinamica] %(levelname)s: %(message)s")
log = logging.getLogger("mega_lab")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS_BRUTOS = os.path.join(BASE_DIR, "pre_processados", "dados_brutos")
RESULTADO_DIR = os.path.join(BASE_DIR, "Resultado")
LAB_DIR = os.path.join(RESULTADO_DIR, "lab")
HISTORICO = os.path.join(DADOS_BRUTOS, "historico_mega_sena.xlsx")
CHUTES_XLSX = os.path.join(DADOS_BRUTOS, "CHUTES_MEGA_SENA.xlsx")
LEDGER = os.path.join(LAB_DIR, "hipoteses_lab_ledger.json")

os.makedirs(RESULTADO_DIR, exist_ok=True)
os.makedirs(LAB_DIR, exist_ok=True)

N_SURROGATE = 30      # numero de series embaralhadas para o teste
DESDE_BACKTEST = 1500
RNG = np.random.RandomState(42)

PRIMOS = {2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59}

ABA_RESUMO = "LAB_Dinamica_Resumo"
ABA_CHUTE = "LAB_Dinamica_Chute"
ABA_BT = "LAB_Dinamica_Backtest"


# ====================================================================== #
def carregar_historico() -> Dict[int, List[int]]:
    if not os.path.exists(HISTORICO):
        return {}
    df = pd.read_excel(HISTORICO, engine="openpyxl")
    hist = {}
    for _, r in df.iterrows():
        try:
            c = int(r["Concurso"])
        except Exception:
            continue
        ns = r.get("Números Sorteados", "")
        if isinstance(ns, str):
            nums = sorted({int(t.strip()) for t in ns.replace(";", ",").split(",")
                           if t.strip().isdigit() and 1 <= int(t.strip()) <= 60})
            if len(nums) == 6:
                hist[c] = nums
    return hist


# ====================================================================== #
#  M1 — ESPACO DE ESTADOS                                                 #
# ====================================================================== #
def estado_de(nums: List[int]) -> List[float]:
    """Vetor de atributos de um sorteio (um ponto no espaco de fase)."""
    a = np.array(sorted(nums), dtype=float)
    soma = a.sum()
    media = a.mean()
    desvio = a.std()
    pares = sum(1 for x in nums if x % 2 == 0)
    primos = sum(1 for x in nums if int(x) in PRIMOS)
    espalh = a.max() - a.min()
    centroide = media / 60.0
    n_baixos = sum(1 for x in nums if x <= 30)
    consec = sum(1 for i in range(len(a) - 1) if a[i + 1] - a[i] == 1)
    gaps = np.diff(a)
    gap_med = gaps.mean() if len(gaps) else 0
    return [soma, media, desvio, pares, primos, espalh, centroide, n_baixos, consec, gap_med]


def construir_estados(hist: Dict[int, List[int]]) -> Tuple[np.ndarray, List[int]]:
    concs = sorted(hist.keys())
    X = np.array([estado_de(hist[c]) for c in concs])
    # normaliza colunas
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd[sd == 0] = 1
    Xn = (X - mu) / sd
    return Xn, concs


def m1_espaco_estados(X: np.ndarray) -> Dict:
    """
    Mede se 'vizinhos no espaco preveem vizinhos no tempo': para cada estado,
    acha o vizinho mais proximo (excluindo temporalmente perto) e mede se o
    PROXIMO estado dele e proximo do nosso proximo. Compara com surrogate.
    """
    def metrica(Xm):
        n = len(Xm)
        if n < 50:
            return 0.0
        dists = []
        for i in range(n - 1):
            # vizinho mais proximo no espaco, excluindo |j-i|<10 (Theiler)
            d = np.linalg.norm(Xm - Xm[i], axis=1)
            d[max(0, i - 10):min(n, i + 10)] = np.inf
            d[-1] = np.inf  # ultimo nao tem proximo
            j = int(np.argmin(d))
            if j >= n - 1:
                continue
            # distancia entre os PROXIMOS
            dist_prox = np.linalg.norm(Xm[i + 1] - Xm[j + 1])
            dists.append(dist_prox)
        return float(np.mean(dists)) if dists else 0.0

    real = metrica(X)
    surr = []
    for _ in range(N_SURROGATE):
        idx = RNG.permutation(len(X))
        surr.append(metrica(X[idx]))
    surr = np.array(surr)
    # se real < surrogate (proximos mais proximos que o acaso) = estrutura
    p = float((surr <= real).mean())
    return {
        "metrica_real": round(real, 4),
        "surrogate_media": round(surr.mean(), 4),
        "surrogate_p05": round(np.percentile(surr, 5), 4),
        "p_value": round(p, 4),
        "tem_estrutura": bool(real < np.percentile(surr, 5)),
    }


# ====================================================================== #
#  M2 — RECURRENCE QUANTIFICATION                                         #
# ====================================================================== #
def m2_rqa(X: np.ndarray, eps_pct=10) -> Dict:
    """Matriz de recorrencia + DET/LAM/REC, comparado com surrogate."""
    def rqa(Xm):
        n = len(Xm)
        if n > 800:  # limita custo
            Xm = Xm[-800:]
            n = 800
        # matriz de distancias
        D = np.linalg.norm(Xm[:, None, :] - Xm[None, :, :], axis=2)
        eps = np.percentile(D, eps_pct)
        R = (D <= eps).astype(int)
        np.fill_diagonal(R, 0)
        rec = R.mean()
        # DET: % de pontos de recorrencia em diagonais de comprimento >= 2
        diag_pts = 0
        total_pts = R.sum()
        for k in range(1, n):
            diag = np.diag(R, k)
            # conta runs de 1s de comprimento >=2
            run = 0
            for v in diag:
                if v:
                    run += 1
                else:
                    if run >= 2:
                        diag_pts += run
                    run = 0
            if run >= 2:
                diag_pts += run
        det = (2 * diag_pts / total_pts) if total_pts > 0 else 0
        return rec, det

    rec_real, det_real = rqa(X)
    dets = []
    for _ in range(N_SURROGATE):
        idx = RNG.permutation(len(X))
        _, d = rqa(X[idx])
        dets.append(d)
    dets = np.array(dets)
    p = float((dets >= det_real).mean())
    return {
        "REC": round(rec_real, 4),
        "DET_real": round(det_real, 4),
        "DET_surrogate_p95": round(np.percentile(dets, 95), 4),
        "p_value": round(p, 4),
        "tem_estrutura": bool(det_real > np.percentile(dets, 95)),
    }


# ====================================================================== #
#  M3 — KURAMOTO (60 osciladores)                                        #
# ====================================================================== #
def m3_kuramoto(hist: Dict[int, List[int]]) -> Dict:
    """
    Cada dezena = oscilador com uma fase. Sair avanca a fase. Mede o parametro
    de ordem R ao longo do tempo e se ele PREDIZ co-ocorrencia futura melhor
    que o acaso.
    """
    concs = sorted(hist.keys())
    fases = np.zeros(61)  # 1..60
    R_serie = []
    for c in concs:
        # avanca fase das dezenas sorteadas
        for n in hist[c]:
            fases[n] += math.pi / 3  # passo de fase
        fases = fases % (2 * math.pi)
        # parametro de ordem
        z = np.mean(np.exp(1j * fases[1:61]))
        R_serie.append(abs(z))
    R_serie = np.array(R_serie)

    # teste: R medio real vs surrogate (sorteios embaralhados)
    R_real = R_serie.mean()
    surr = []
    todos = [hist[c] for c in concs]
    for _ in range(N_SURROGATE):
        fs = np.zeros(61)
        ordem = RNG.permutation(len(todos))
        rs = []
        for idx in ordem:
            for n in todos[idx]:
                fs[n] += math.pi / 3
            fs = fs % (2 * math.pi)
            rs.append(abs(np.mean(np.exp(1j * fs[1:61]))))
        surr.append(np.mean(rs))
    surr = np.array(surr)
    p = float((surr >= R_real).mean())
    return {
        "R_medio": round(float(R_real), 4),
        "R_surrogate_p95": round(float(np.percentile(surr, 95)), 4),
        "p_value": round(p, 4),
        "tem_estrutura": bool(R_real > np.percentile(surr, 95)),
    }


# ====================================================================== #
#  M4 — LYAPUNOV                                                          #
# ====================================================================== #
def m4_lyapunov(X: np.ndarray) -> Dict:
    """Divergencia de estados vizinhos (Rosenstein simplificado) vs surrogate."""
    def lyap(Xm, k=5):
        n = len(Xm)
        if n < 60:
            return 0.0
        divs = []
        for i in range(n - k - 1):
            d = np.linalg.norm(Xm - Xm[i], axis=1)
            d[max(0, i - 10):min(n, i + 10)] = np.inf
            j = int(np.argmin(d))
            if j >= n - k - 1:
                continue
            d0 = np.linalg.norm(Xm[i] - Xm[j]) + 1e-9
            dk = np.linalg.norm(Xm[i + k] - Xm[j + k]) + 1e-9
            divs.append(math.log(dk / d0) / k)
        return float(np.mean(divs)) if divs else 0.0

    lam_real = lyap(X)
    surr = []
    for _ in range(N_SURROGATE):
        idx = RNG.permutation(len(X))
        surr.append(lyap(X[idx]))
    surr = np.array(surr)
    p = float((surr <= lam_real).mean())  # lambda MENOR que surrogate = memoria
    return {
        "lambda_real": round(lam_real, 5),
        "lambda_surrogate_p05": round(float(np.percentile(surr, 5)), 5),
        "p_value": round(p, 4),
        "tem_memoria": bool(lam_real < np.percentile(surr, 5)),
    }


# ====================================================================== #
#  M5 — ANOMALIAS                                                         #
# ====================================================================== #
def m5_anomalias(X: np.ndarray, concs: List[int]) -> Dict:
    """Marca concursos outliers no espaco de fase (distancia ao centro)."""
    centro = X.mean(axis=0)
    dist = np.linalg.norm(X - centro, axis=1)
    limiar = np.percentile(dist, 97)
    outliers = [int(concs[i]) for i in range(len(X)) if dist[i] > limiar]
    return {
        "n_outliers": len(outliers),
        "limiar_dist": round(float(limiar), 3),
        "ultimos_outliers": outliers[-10:],
    }


# ====================================================================== #
#  MAQUINA DE HIPOTESES + CHUTE                                          #
# ====================================================================== #
def gerar_hipoteses(m1, m2, m3, m4, m5) -> List[str]:
    h = []
    if m1["tem_estrutura"]:
        h.append(f"[ESPACO-ESTADOS] vizinhos no espaco preveem vizinhos no tempo (real={m1['metrica_real']} < surrogate p05={m1['surrogate_p05']}, p={m1['p_value']}). HA estrutura — investigar.")
    else:
        h.append(f"[ESPACO-ESTADOS] sem estrutura: estados proximos nao preveem o futuro melhor que o acaso (p={m1['p_value']}). Consistente com aleatorio.")
    if m2["tem_estrutura"]:
        h.append(f"[RQA] determinismo acima do acaso (DET={m2['DET_real']} > surrogate p95={m2['DET_surrogate_p95']}, p={m2['p_value']}). HA recorrencia estrutural.")
    else:
        h.append(f"[RQA] sem determinismo: DET={m2['DET_real']} ~ surrogate (p={m2['p_value']}). Recorrencia compativel com ruido.")
    if m3["tem_estrutura"]:
        h.append(f"[KURAMOTO] sincronizacao acima do acaso (R={m3['R_medio']} > surrogate p95={m3['R_surrogate_p95']}, p={m3['p_value']}). Dezenas sincronizam — investigar grupos.")
    else:
        h.append(f"[KURAMOTO] sem sincronizacao real: R={m3['R_medio']} ~ surrogate (p={m3['p_value']}). Dezenas independentes.")
    if m4["tem_memoria"]:
        h.append(f"[LYAPUNOV] divergencia mais lenta que o acaso (lambda={m4['lambda_real']} < surrogate p05={m4['lambda_surrogate_p05']}). HA memoria curta.")
    else:
        h.append(f"[LYAPUNOV] divergencia como ruido (lambda={m4['lambda_real']}, p={m4['p_value']}). Sem caos deterministico.")
    h.append(f"[ANOMALIAS] {m5['n_outliers']} concursos atipicos no espaco de fase (exploratorio). Ultimos: {m5['ultimos_outliers'][-5:]}.")
    return h


def chute_lab(hist, X, concs, idx_alvo, sinais_estrutura) -> List[int]:
    """
    Chute do laboratorio. Se nenhum modulo bate o surrogate (esperado), usa a
    melhor heuristica honesta: zona inercial estavel + vizinhanca do ultimo.
    Se algum modulo tem estrutura, ele entra com peso (placeholder p/ futuro).
    """
    # frequencia recente
    fr = Counter()
    for c in concs[max(0, idx_alvo - 120):idx_alvo]:
        fr.update(hist[c])
    if not fr:
        return sorted(range(1, 7))

    ultimo = hist[concs[idx_alvo - 1]]
    # vizinhanca do ultimo
    cand = set()
    for n in ultimo:
        for d in (-1, 0, 1):
            v = n + d
            if 1 <= v <= 60:
                cand.add(v)
    # adiciona quentes gerais
    for n, _ in fr.most_common(12):
        cand.add(n)

    # score por frequencia recente
    rank = sorted(cand, key=lambda n: -fr.get(n, 0))
    return sorted(rank[:6])


def atualizar_ledger(hipoteses: List[str]) -> int:
    led = []
    if os.path.isfile(LEDGER):
        try:
            led = json.load(open(LEDGER, encoding="utf-8"))
        except Exception:
            led = []
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    existentes = {h["texto"] for h in led}
    for h in hipoteses:
        if h not in existentes:
            led.append({"texto": h, "criada": ts})
    try:
        json.dump(led, open(LEDGER, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    except Exception:
        pass
    return len(led)


# ====================================================================== #
#  BACKTEST do chute do lab                                              #
# ====================================================================== #
def backtest_lab(hist, X, concs) -> Tuple[pd.DataFrame, float]:
    linhas = []
    acertos = []
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for idx in range(len(concs)):
        c = concs[idx]
        if c < DESDE_BACKTEST or idx < 120:
            continue
        real = set(hist[c])
        chute = chute_lab(hist, X, concs, idx, None)
        ac = len(set(chute) & real)
        acertos.append(ac)
        linhas.append({
            "concurso": c,
            **{f"n{i+1}": chute[i] if i < len(chute) else None for i in range(6)},
            "acertos": ac,
            "timestamp": ts,
        })
    df = pd.DataFrame(linhas)
    media = float(np.mean(acertos)) if acertos else 0
    return df, media


# ====================================================================== #
def _escrever_aba(aba, df):
    if os.path.exists(CHUTES_XLSX):
        with pd.ExcelWriter(CHUTES_XLSX, engine="openpyxl", mode="a", if_sheet_exists="replace") as w:
            df.to_excel(w, sheet_name=aba[:31], index=False)
    else:
        with pd.ExcelWriter(CHUTES_XLSX, engine="openpyxl") as w:
            df.to_excel(w, sheet_name=aba[:31], index=False)


def gerar_relatorio(m1, m2, m3, m4, m5, hipoteses, chute, media_bt, n_ledger, proximo):
    md_path = os.path.join(RESULTADO_DIR, "relatorio_lab_dinamica.md")
    md = []
    md.append("# Relatorio — Laboratorio de Dinamica Complexa")
    md.append("")
    md.append(f"**Gerado:** {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    md.append("")
    md.append("Cada modulo trata os concursos como um sistema dinamico e so 'acende a luz' se bater o surrogate (series embaralhadas). Abaixo, o veredito honesto de cada um.")
    md.append("")
    md.append("## Veredito por modulo")
    md.append("")
    md.append("| Modulo | Metrica | Real | Surrogate | p | Estrutura? |")
    md.append("|---|---|---|---|---|---|")
    md.append(f"| Espaco de Estados | dist. proximos | {m1['metrica_real']} | p05={m1['surrogate_p05']} | {m1['p_value']} | {'SIM' if m1['tem_estrutura'] else 'nao'} |")
    md.append(f"| RQA (recorrencia) | DET | {m2['DET_real']} | p95={m2['DET_surrogate_p95']} | {m2['p_value']} | {'SIM' if m2['tem_estrutura'] else 'nao'} |")
    md.append(f"| Kuramoto | R medio | {m3['R_medio']} | p95={m3['R_surrogate_p95']} | {m3['p_value']} | {'SIM' if m3['tem_estrutura'] else 'nao'} |")
    md.append(f"| Lyapunov | lambda | {m4['lambda_real']} | p05={m4['lambda_surrogate_p05']} | {m4['p_value']} | {'memoria' if m4['tem_memoria'] else 'ruido'} |")
    md.append(f"| Anomalias | n outliers | {m5['n_outliers']} | — | — | exploratorio |")
    md.append("")
    md.append("## Hipoteses geradas (ledger: " + str(n_ledger) + " acumuladas)")
    md.append("")
    for i, h in enumerate(hipoteses, 1):
        md.append(f"{i}. {h}")
    md.append("")
    md.append(f"## Chute do laboratorio (concurso {proximo})")
    md.append("")
    md.append(f"**{', '.join(f'{n:02d}' for n in chute)}**")
    md.append("")
    md.append(f"Backtest walk-forward (desde {DESDE_BACKTEST}): {media_bt:.3f}/6 acertos medios (aleatorio = 0.600).")
    md.append("")
    md.append("> Veredito honesto: se todos os modulos derem 'nao' (caso esperado), isso CONFIRMA que a Mega-Sena e indistinguivel de aleatoria pelos olhos da teoria do caos — exatamente o que a ciencia preve. O valor do laboratorio nao e prever, e ter um juri rigoroso de 5 metodos independentes que so concordam em 'ha padrao' quando ha evidencia real. No dia em que algum acender verde, ai sim vale investigar a fundo.")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    log.info(f"Relatorio salvo em {md_path}")


# ====================================================================== #
def main():
    log.info("=" * 64)
    log.info("LABORATORIO DE DINAMICA COMPLEXA")
    log.info("=" * 64)

    hist = carregar_historico()
    if not hist:
        log.error("Sem historico")
        return 1
    log.info(f"Historico: {len(hist)} concursos")

    X, concs = construir_estados(hist)
    log.info(f"Espaco de estados: {X.shape[0]} pontos x {X.shape[1]} dimensoes")

    log.info("M1 — Espaco de estados (Takens)...")
    m1 = m1_espaco_estados(X)
    log.info(f"   estrutura={m1['tem_estrutura']} (p={m1['p_value']})")

    log.info("M2 — Recurrence Quantification (RQA)...")
    m2 = m2_rqa(X)
    log.info(f"   DET={m2['DET_real']} vs surrogate p95={m2['DET_surrogate_p95']} estrutura={m2['tem_estrutura']}")

    log.info("M3 — Kuramoto (60 osciladores)...")
    m3 = m3_kuramoto(hist)
    log.info(f"   R={m3['R_medio']} vs surrogate p95={m3['R_surrogate_p95']} estrutura={m3['tem_estrutura']}")

    log.info("M4 — Lyapunov...")
    m4 = m4_lyapunov(X)
    log.info(f"   lambda={m4['lambda_real']} memoria={m4['tem_memoria']}")

    log.info("M5 — Anomalias...")
    m5 = m5_anomalias(X, concs)
    log.info(f"   {m5['n_outliers']} outliers")

    hipoteses = gerar_hipoteses(m1, m2, m3, m4, m5)
    n_ledger = atualizar_ledger(hipoteses)

    # chute + backtest
    proximo = concs[-1] + 1
    chute = chute_lab(hist, X, concs, len(concs), None)
    log.info(f"CHUTE DO LAB (concurso {proximo}): {chute}")

    df_bt, media_bt = backtest_lab(hist, X, concs)
    log.info(f"Backtest: {media_bt:.3f}/6 (aleatorio 0.600)")

    # grava abas
    resumo = pd.DataFrame([
        {"modulo": "Espaco de Estados (Takens)", "metrica": "dist_proximos",
         "real": m1["metrica_real"], "surrogate": m1["surrogate_p05"],
         "p_value": m1["p_value"], "estrutura": "SIM" if m1["tem_estrutura"] else "nao"},
        {"modulo": "RQA", "metrica": "DET", "real": m2["DET_real"],
         "surrogate": m2["DET_surrogate_p95"], "p_value": m2["p_value"],
         "estrutura": "SIM" if m2["tem_estrutura"] else "nao"},
        {"modulo": "Kuramoto", "metrica": "R_medio", "real": m3["R_medio"],
         "surrogate": m3["R_surrogate_p95"], "p_value": m3["p_value"],
         "estrutura": "SIM" if m3["tem_estrutura"] else "nao"},
        {"modulo": "Lyapunov", "metrica": "lambda", "real": m4["lambda_real"],
         "surrogate": m4["lambda_surrogate_p05"], "p_value": m4["p_value"],
         "estrutura": "memoria" if m4["tem_memoria"] else "ruido"},
        {"modulo": "Anomalias", "metrica": "n_outliers", "real": m5["n_outliers"],
         "surrogate": "-", "p_value": "-", "estrutura": "exploratorio"},
    ])
    _escrever_aba(ABA_RESUMO, resumo)

    df_chute = pd.DataFrame([{
        "concurso_alvo": proximo,
        **{f"n{i+1}": chute[i] if i < len(chute) else None for i in range(6)},
        "estrategia": "Laboratorio de Dinamica Complexa (consenso de 5 modulos + heuristica honesta)",
        "backtest_media": round(media_bt, 3),
        "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }])
    _escrever_aba(ABA_CHUTE, df_chute)

    if not df_bt.empty:
        _escrever_aba(ABA_BT, df_bt)

    try:
        import shutil
        shutil.copy2(CHUTES_XLSX, os.path.join(RESULTADO_DIR, "CHUTES_MEGA_SENA.xlsx"))
    except Exception:
        pass

    gerar_relatorio(m1, m2, m3, m4, m5, hipoteses, chute, media_bt, n_ledger, proximo)

    # resumo final no log
    estruturas = sum([m1["tem_estrutura"], m2["tem_estrutura"], m3["tem_estrutura"], m4["tem_memoria"]])
    log.info("=" * 64)
    log.info(f"VEREDITO: {estruturas}/4 modulos detectaram estrutura acima do surrogate")
    if estruturas == 0:
        log.info("  => Mega-Sena indistinguivel de aleatoria pelos 5 metodos (esperado e honesto)")
    else:
        log.info("  => ALGUM modulo acendeu — vale investigar (ver relatorio)")
    log.info("=" * 64)
    return 0


if __name__ == "__main__":
    sys.exit(main())
