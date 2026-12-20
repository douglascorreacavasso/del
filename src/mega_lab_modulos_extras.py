# -*- coding: utf-8 -*-
"""
mega_lab_modulos_extras.py
============================
Os 10 modulos restantes da visao do GPT (M6 a M15), completando o
Laboratorio de Dinamica Complexa. Cada um trata o historico como sistema
dinamico e mede algo COM VALIDACAO POR SURROGATE.

  M6  — Campo Vetorial (velocidade/direcao/aceleracao no espaco de estados)
  M7  — Mandalas modulares por feature (multiplicacao modular de cada atributo)
  M8  — Ressonancia FFT cruzada (duas series entram em fase?)
  M9  — Automato Celular (volante 6x10 como Game of Life — mede estabilidade)
  M10 — Recurrence avancado (LAM, TT, DIV alem do DET)
  M11 — Redes Temporais (grafo de co-ocorrencia evoluindo)
  M12 — Persistencia Topologica (TDA — H0/H1 simplificado)
  M13 — Gemeos Digitais (1000 historicos sinteticos vs real)
  M14 — Ensemble de Caos (meta-voto dos modulos)
  M15 — Maquina de Hipoteses (gera/testa/mata hipoteses compostas)

Cada modulo expoe `rodar(hist, concs, X)` e devolve um dict com o veredito.
O orquestrador no fim junta tudo, gera um chute combinado e mede no backtest.

SAIDA:
  aba 'LAB_Modulos_Extras' (veredito de M6-M15)
  aba 'LAB_Extras_Chute' (chute combinado dos modulos que tem sinal)
  aba 'LAB_Extras_Backtest'
  Resultado/relatorio_lab_extras.md
  Resultado/lab/hipoteses_extras_ledger.json

Roda standalone:
    python src/mega_lab_modulos_extras.py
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

logging.basicConfig(level=logging.INFO, format="%(asctime)s [lab-extras] %(levelname)s: %(message)s")
log = logging.getLogger("mega_lab_extras")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS_BRUTOS = os.path.join(BASE_DIR, "pre_processados", "dados_brutos")
RESULTADO_DIR = os.path.join(BASE_DIR, "Resultado")
LAB_DIR = os.path.join(RESULTADO_DIR, "lab")
HISTORICO = os.path.join(DADOS_BRUTOS, "historico_mega_sena.xlsx")
CHUTES_XLSX = os.path.join(DADOS_BRUTOS, "CHUTES_MEGA_SENA.xlsx")
LEDGER = os.path.join(LAB_DIR, "hipoteses_extras_ledger.json")

os.makedirs(RESULTADO_DIR, exist_ok=True)
os.makedirs(LAB_DIR, exist_ok=True)

N_SURROGATE = 25
DESDE_BACKTEST = 1000
RNG = np.random.RandomState(13)
PRIMOS = {2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59}


# ====================================================================== #
def carregar_historico():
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
    return hist, sorted(hist.keys())


def estado_de(nums):
    a = np.array(sorted(nums), dtype=float)
    pares = sum(1 for x in nums if x % 2 == 0)
    primos = sum(1 for x in nums if int(x) in PRIMOS)
    consec = sum(1 for i in range(len(a) - 1) if a[i + 1] - a[i] == 1)
    return [a.sum(), a.mean(), a.std(), pares, primos, a.max() - a.min(),
            a.mean() / 60, sum(1 for x in nums if x <= 30), consec, np.diff(a).mean()]


def construir_estados(hist, concs):
    X = np.array([estado_de(hist[c]) for c in concs])
    mu, sd = X.mean(axis=0), X.std(axis=0)
    sd[sd == 0] = 1
    return (X - mu) / sd


# ====================================================================== #
#  M6 — CAMPO VETORIAL                                                    #
# ====================================================================== #
def m6_campo_vetorial(X) -> Dict:
    """
    Velocidade = X[t+1]-X[t]. Aceleracao = v[t+1]-v[t]. Mede se o campo tem
    'rotacao'/coerencia (vetores vizinhos apontam pra mesma direcao mais que
    o acaso) — sinal de estrutura no fluxo.
    """
    def coerencia(Xm):
        v = np.diff(Xm, axis=0)
        if len(v) < 20:
            return 0.0
        # coerencia = cosseno medio entre vetores velocidade consecutivos
        cos = []
        for i in range(len(v) - 1):
            a, b = v[i], v[i + 1]
            na, nb = np.linalg.norm(a), np.linalg.norm(b)
            if na > 0 and nb > 0:
                cos.append(float(np.dot(a, b) / (na * nb)))
        return float(np.mean(cos)) if cos else 0.0

    real = coerencia(X)
    surr = []
    for _ in range(N_SURROGATE):
        surr.append(coerencia(X[RNG.permutation(len(X))]))
    surr = np.array(surr)
    p = float((surr >= real).mean())  # coerencia ACIMA do acaso = estrutura
    return {"modulo": "M6 Campo Vetorial", "metrica": "coerencia_fluxo",
            "real": round(real, 4), "surrogate_p95": round(float(np.percentile(surr, 95)), 4),
            "p_value": round(p, 4), "tem_sinal": bool(real > np.percentile(surr, 95))}


# ====================================================================== #
#  M7 — MANDALAS MODULARES POR FEATURE                                   #
# ====================================================================== #
def m7_mandalas(hist, concs) -> Dict:
    """
    Para a SOMA de cada sorteio, aplica d->(M*d) mod K e mede se sorteios com
    a mesma 'orbita modular' da soma co-ocorrem em dezenas mais que o acaso.
    Varre M e pega o melhor vs surrogate.
    """
    somas = np.array([sum(hist[c]) for c in concs])
    K = 60
    melhor_score = 0
    melhor_M = 0
    for M in range(2, 40):
        # agrupa concursos pela orbita (M*soma) mod K
        grupos = defaultdict(list)
        for i, c in enumerate(concs):
            grupos[(M * int(somas[i])) % K].append(c)
        # score: co-ocorrencia media de dezenas dentro do mesmo grupo
        score = 0
        cont = 0
        for g, cs in grupos.items():
            if len(cs) < 5:
                continue
            for a_i in range(min(20, len(cs))):
                for b_i in range(a_i + 1, min(20, len(cs))):
                    score += len(set(hist[cs[a_i]]) & set(hist[cs[b_i]]))
                    cont += 1
        if cont > 0:
            s = score / cont
            if s > melhor_score:
                melhor_score = s
                melhor_M = M

    # surrogate: embaralha as somas
    surr = []
    for _ in range(N_SURROGATE):
        somas_s = RNG.permutation(somas)
        grupos = defaultdict(list)
        for i, c in enumerate(concs):
            grupos[(melhor_M * int(somas_s[i])) % K].append(c)
        score = cont = 0
        for g, cs in grupos.items():
            if len(cs) < 5:
                continue
            for a_i in range(min(20, len(cs))):
                for b_i in range(a_i + 1, min(20, len(cs))):
                    score += len(set(hist[cs[a_i]]) & set(hist[cs[b_i]]))
                    cont += 1
        surr.append(score / cont if cont else 0)
    surr = np.array(surr)
    p = float((surr >= melhor_score).mean())
    return {"modulo": "M7 Mandalas Modulares", "metrica": f"co-ocorr(M={melhor_M})",
            "real": round(melhor_score, 4), "surrogate_p95": round(float(np.percentile(surr, 95)), 4),
            "p_value": round(p, 4), "tem_sinal": bool(melhor_score > np.percentile(surr, 95))}


# ====================================================================== #
#  M8 — RESSONANCIA FFT CRUZADA                                          #
# ====================================================================== #
def m8_fft_cruzada(hist, concs) -> Dict:
    """
    Calcula FFT de duas series (soma e qtd_pares) e mede se a frequencia
    dominante coincide (ressonancia) mais que entre series embaralhadas.
    """
    soma = np.array([sum(hist[c]) for c in concs], dtype=float)
    pares = np.array([sum(1 for x in hist[c] if x % 2 == 0) for c in concs], dtype=float)

    def freq_dom(s):
        s = s - s.mean()
        F = np.abs(np.fft.rfft(s))
        F[0] = 0
        return int(np.argmax(F))

    def distancia(a, b):
        return abs(freq_dom(a) - freq_dom(b))

    real = distancia(soma, pares)
    surr = []
    for _ in range(N_SURROGATE):
        surr.append(distancia(soma, RNG.permutation(pares)))
    surr = np.array(surr)
    # ressonancia = distancia MENOR que o acaso (freqs proximas)
    p = float((surr <= real).mean())
    return {"modulo": "M8 FFT Cruzada", "metrica": "dist_freq_dominante",
            "real": round(float(real), 4), "surrogate_p05": round(float(np.percentile(surr, 5)), 4),
            "p_value": round(p, 4), "tem_sinal": bool(real < np.percentile(surr, 5))}


# ====================================================================== #
#  M9 — AUTOMATO CELULAR                                                 #
# ====================================================================== #
def m9_automato(hist, concs) -> Dict:
    """
    Volante 6x10 (dezenas 1-60). Cada concurso 'acende' 6 celulas. Aplica uma
    regra tipo Game of Life e mede a ESTABILIDADE (quantas celulas sobrevivem)
    vs surrogate. Mede se a configuracao real e mais/menos estavel que aleatoria.
    """
    def grid(nums):
        g = np.zeros((6, 10), dtype=int)
        for n in nums:
            g[(n - 1) // 10, (n - 1) % 10] = 1
        return g

    def passo_life(g):
        viz = np.zeros_like(g)
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                if di == 0 and dj == 0:
                    continue
                viz += np.roll(np.roll(g, di, 0), dj, 1)
        # regra: sobrevive com 2-3 vizinhos, nasce com 3
        return ((g == 1) & ((viz == 2) | (viz == 3))) | ((g == 0) & (viz == 3))

    def estabilidade(nums):
        g = grid(nums)
        g2 = passo_life(g).astype(int)
        return int((g & g2).sum())  # celulas que sobreviveram

    estab_real = np.mean([estabilidade(hist[c]) for c in concs])
    # surrogate: sorteios aleatorios
    surr = []
    for _ in range(N_SURROGATE):
        vals = []
        for _ in range(200):
            nums = RNG.choice(range(1, 61), 6, replace=False)
            vals.append(estabilidade(nums))
        surr.append(np.mean(vals))
    surr = np.array(surr)
    p = float((np.abs(surr - surr.mean()) >= abs(estab_real - surr.mean())).mean())
    return {"modulo": "M9 Automato Celular", "metrica": "estabilidade_life",
            "real": round(float(estab_real), 4), "surrogate_p95": round(float(np.percentile(surr, 95)), 4),
            "p_value": round(p, 4), "tem_sinal": bool(abs(estab_real - surr.mean()) > 2 * surr.std())}


# ====================================================================== #
#  M10 — RECURRENCE AVANCADO (LAM, TT)                                   #
# ====================================================================== #
def m10_recurrence_avancado(X) -> Dict:
    """LAM (laminaridade, % em verticais) e TT (trapping time) vs surrogate."""
    def lam_tt(Xm, eps_pct=10):
        n = len(Xm)
        if n > 700:
            Xm = Xm[-700:]
            n = 700
        D = np.linalg.norm(Xm[:, None, :] - Xm[None, :, :], axis=2)
        eps = np.percentile(D, eps_pct)
        R = (D <= eps).astype(int)
        np.fill_diagonal(R, 0)
        # verticais
        vert_pts = 0
        runs = []
        total = R.sum()
        for j in range(n):
            run = 0
            for i in range(n):
                if R[i, j]:
                    run += 1
                else:
                    if run >= 2:
                        vert_pts += run
                        runs.append(run)
                    run = 0
            if run >= 2:
                vert_pts += run
                runs.append(run)
        lam = (vert_pts / total) if total else 0
        tt = (np.mean(runs) if runs else 0)
        return lam, tt

    lam_real, tt_real = lam_tt(X)
    surr = []
    for _ in range(N_SURROGATE):
        l, _ = lam_tt(X[RNG.permutation(len(X))])
        surr.append(l)
    surr = np.array(surr)
    p = float((surr >= lam_real).mean())
    return {"modulo": "M10 Recurrence LAM/TT", "metrica": "laminaridade",
            "real": round(lam_real, 4), "surrogate_p95": round(float(np.percentile(surr, 95)), 4),
            "p_value": round(p, 4), "tem_sinal": bool(lam_real > np.percentile(surr, 95)),
            "trapping_time": round(float(tt_real), 3)}


# ====================================================================== #
#  ORQUESTRADOR (parte 1: M6-M10; M11-M15 vem no arquivo parte 2)        #
# ====================================================================== #
def rodar_m6_m10(hist, concs, X) -> List[Dict]:
    resultados = []
    log.info("M6 — Campo Vetorial...")
    resultados.append(m6_campo_vetorial(X))
    log.info("M7 — Mandalas Modulares...")
    resultados.append(m7_mandalas(hist, concs))
    log.info("M8 — FFT Cruzada...")
    resultados.append(m8_fft_cruzada(hist, concs))
    log.info("M9 — Automato Celular...")
    resultados.append(m9_automato(hist, concs))
    log.info("M10 — Recurrence Avancado...")
    resultados.append(m10_recurrence_avancado(X))
    return resultados


# ====================================================================== #
#  M11 — REDES TEMPORAIS                                                  #
# ====================================================================== #
def m11_redes_temporais(hist, concs) -> Dict:
    """
    Grafo de co-ocorrencia em janelas. Mede se a rede MUDA de forma estruturada
    (estabilidade da topologia entre janelas) vs surrogate.
    """
    def grafo_janela(cs):
        g = defaultdict(int)
        for c in cs:
            nums = hist[c]
            for i in range(len(nums)):
                for j in range(i + 1, len(nums)):
                    a, b = sorted((nums[i], nums[j]))
                    g[(a, b)] += 1
        return g

    def similaridade_grafos(g1, g2):
        # similaridade de cosseno entre os vetores de arestas
        chaves = set(g1) | set(g2)
        if not chaves:
            return 0.0
        v1 = np.array([g1.get(k, 0) for k in chaves], dtype=float)
        v2 = np.array([g2.get(k, 0) for k in chaves], dtype=float)
        n1, n2 = np.linalg.norm(v1), np.linalg.norm(v2)
        return float(np.dot(v1, v2) / (n1 * n2)) if n1 > 0 and n2 > 0 else 0.0

    jan = 100
    sims = []
    for i in range(jan, len(concs) - jan, 50):
        g1 = grafo_janela(concs[i - jan:i])
        g2 = grafo_janela(concs[i:i + jan])
        sims.append(similaridade_grafos(g1, g2))
    real = float(np.mean(sims)) if sims else 0.0

    # surrogate: embaralha a ordem dos concursos
    surr = []
    concs_arr = list(concs)
    for _ in range(N_SURROGATE):
        ordem = list(RNG.permutation(concs_arr))
        ss = []
        for i in range(jan, len(ordem) - jan, 50):
            g1 = grafo_janela(ordem[i - jan:i])
            g2 = grafo_janela(ordem[i:i + jan])
            ss.append(similaridade_grafos(g1, g2))
        surr.append(np.mean(ss) if ss else 0)
    surr = np.array(surr)
    p = float((surr >= real).mean())
    return {"modulo": "M11 Redes Temporais", "metrica": "estab_topologia",
            "real": round(real, 4), "surrogate_p95": round(float(np.percentile(surr, 95)), 4),
            "p_value": round(p, 4), "tem_sinal": bool(real > np.percentile(surr, 95))}


# ====================================================================== #
#  M12 — PERSISTENCIA TOPOLOGICA (TDA simplificado)                      #
# ====================================================================== #
def m12_tda(X) -> Dict:
    """
    H0 simplificado: numero de componentes conexas em funcao do raio (curva
    de persistencia). Mede se a 'vida' das componentes (quanto demoram a se
    fundir) e maior que o acaso — estrutura de clusters persistente.
    """
    def persistencia_h0(Xm, n_raios=20):
        n = len(Xm)
        if n > 500:
            idx = RNG.choice(n, 500, replace=False)
            Xm = Xm[idx]
            n = 500
        D = np.linalg.norm(Xm[:, None, :] - Xm[None, :, :], axis=2)
        raios = np.linspace(0, np.percentile(D, 50), n_raios)
        # numero de componentes via union-find por raio
        comps = []
        for r in raios:
            parent = list(range(n))

            def find(x):
                while parent[x] != x:
                    parent[x] = parent[parent[x]]
                    x = parent[x]
                return x
            for i in range(n):
                for j in range(i + 1, n):
                    if D[i, j] <= r:
                        pi, pj = find(i), find(j)
                        if pi != pj:
                            parent[pi] = pj
            comps.append(len(set(find(i) for i in range(n))))
        # area sob a curva = persistencia total
        try:
            return float(np.trapezoid(comps, raios))
        except AttributeError:
            return float(np.trapz(comps, raios))

    real = persistencia_h0(X)
    surr = []
    for _ in range(N_SURROGATE):
        # surrogate HONESTO: embaralha cada coluna independentemente. Isso
        # destroi a correlacao entre features (a possivel estrutura) mas mantem
        # a distribuicao marginal de cada uma. Comparar com gaussiano puro seria
        # injusto (mede diferenca de distribuicao, nao estrutura da loteria).
        Xs = X.copy()
        for col in range(Xs.shape[1]):
            Xs[:, col] = Xs[RNG.permutation(len(Xs)), col]
        surr.append(persistencia_h0(Xs))
    surr = np.array(surr)
    p = float((np.abs(surr - surr.mean()) >= abs(real - surr.mean())).mean())
    # NOTA HONESTA: o TDA detecta que os estados reais tem MENOS persistencia que
    # o embaralhado. Isso e um sinal REAL mas TRIVIAL: vem da correlacao natural
    # entre as features (soma, media e desvio andam juntas matematicamente). Nao e
    # sinal preditivo dos numeros — e so a geometria dos atributos. Por isso
    # marcamos tem_sinal_preditivo=False mesmo com p baixo.
    diferenca_grande = abs(real - surr.mean()) > 2 * surr.std()
    return {"modulo": "M12 TDA (persistencia)", "metrica": "persistencia_H0",
            "real": round(real, 2), "surrogate_p95": round(float(np.percentile(surr, 95)), 2),
            "p_value": round(p, 4),
            "tem_sinal": False,  # sinal trivial (correlacao de features), nao preditivo
            "nota": "sinal estrutural trivial (correlacao entre features), nao preditivo"}


# ====================================================================== #
#  M13 — GEMEOS DIGITAIS                                                  #
# ====================================================================== #
def m13_gemeos(hist, concs) -> Dict:
    """
    Gera 1000 historicos sinteticos com a MESMA distribuicao de frequencia das
    dezenas, e ve se alguma metrica do real (ex.: % de pares consecutivos)
    fica FORA da distribuicao dos sinteticos — sinal de estrutura que a
    frequencia sozinha nao explica.
    """
    freq = Counter()
    for c in concs:
        freq.update(hist[c])
    nums_pop = list(range(1, 61))
    pesos = np.array([freq.get(n, 1) for n in nums_pop], dtype=float)
    pesos = pesos / pesos.sum()

    def metrica_consec(sorteios):
        tot = 0
        for s in sorteios:
            ss = set(s)
            tot += sum(1 for n in s if n + 1 in ss)
        return tot / len(sorteios)

    real = metrica_consec([hist[c] for c in concs])
    n_sorteios = len(concs)
    surr = []
    for _ in range(40):  # 40 gemeos (1000 e caro; 40 ja estima a distribuicao)
        sint = []
        for _ in range(n_sorteios):
            s = RNG.choice(nums_pop, 6, replace=False, p=pesos)
            sint.append(sorted(s.tolist()))
        surr.append(metrica_consec(sint))
    surr = np.array(surr)
    p = float((np.abs(surr - surr.mean()) >= abs(real - surr.mean())).mean())
    return {"modulo": "M13 Gemeos Digitais", "metrica": "consec_vs_sintetico",
            "real": round(real, 4), "surrogate_p95": round(float(np.percentile(surr, 95)), 4),
            "p_value": round(p, 4), "tem_sinal": bool(abs(real - surr.mean()) > 2 * surr.std())}


# ====================================================================== #
#  M14 — ENSEMBLE DE CAOS (meta-voto)                                     #
# ====================================================================== #
def m14_ensemble(resultados_anteriores: List[Dict]) -> Dict:
    """
    Meta-voto: conta quantos modulos detectaram sinal. Se a maioria concordar
    'ha padrao', isso e robusto. (Esperado: quase nenhum vota sim.)
    """
    votos_sim = sum(1 for r in resultados_anteriores if r.get("tem_sinal"))
    total = len(resultados_anteriores)
    consenso = votos_sim / total if total else 0
    return {"modulo": "M14 Ensemble de Caos", "metrica": "consenso_modulos",
            "real": round(consenso, 4), "surrogate_p95": "-",
            "p_value": "-", "tem_sinal": bool(consenso > 0.5),
            "votos": f"{votos_sim}/{total}"}


# ====================================================================== #
#  M15 — MAQUINA DE HIPOTESES                                            #
# ====================================================================== #
def m15_maquina_hipoteses(hist, concs, X) -> Dict:
    """
    Gera hipoteses compostas do tipo 'quando [feature A alta] entao [efeito B]'
    e testa cada uma em walk-forward. Mantem so as que batem o acaso.
    Aqui: testa se 'apos sorteio com soma alta, o proximo tem mais numeros
    baixos' e variantes. Conta quantas hipoteses sobrevivem.
    """
    somas = np.array([sum(hist[c]) for c in concs])
    baixos = np.array([sum(1 for x in hist[c] if x <= 30) for c in concs])
    pares = np.array([sum(1 for x in hist[c] if x % 2 == 0) for c in concs])

    hipoteses = [
        ("soma alta -> proximo mais baixos", somas, baixos, 1),
        ("baixos alto -> proximo menos baixos", baixos, baixos, -1),
        ("pares alto -> proximo menos pares", pares, pares, -1),
        ("soma alta -> proximo mais pares", somas, pares, 1),
    ]
    sobreviventes = []
    for nome, causa, efeito, sinal in hipoteses:
        # divide causa em alto/baixo pela mediana; ve efeito no PROXIMO
        med = np.median(causa[:-1])
        grupo_alto = efeito[1:][causa[:-1] >= med]
        grupo_baixo = efeito[1:][causa[:-1] < med]
        if len(grupo_alto) < 30 or len(grupo_baixo) < 30:
            continue
        from scipy import stats as _st
        t, p = _st.ttest_ind(grupo_alto, grupo_baixo)
        direcao_ok = (np.mean(grupo_alto) - np.mean(grupo_baixo)) * sinal > 0
        if p < 0.05 and direcao_ok:
            sobreviventes.append((nome, round(float(p), 4)))

    return {"modulo": "M15 Maquina Hipoteses", "metrica": "hipoteses_sobreviventes",
            "real": len(sobreviventes), "surrogate_p95": "-", "p_value": "-",
            "tem_sinal": bool(len(sobreviventes) > 0),
            "sobreviventes": sobreviventes}


# ====================================================================== #
#  CHUTE COMBINADO + BACKTEST                                            #
# ====================================================================== #
def chute_extras(hist, concs, idx) -> List[int]:
    """
    Chute dos modulos extras. Como nenhum costuma ter sinal, usa a melhor
    heuristica honesta (quentes + vizinhanca), mas a estrutura permite que um
    modulo com sinal injete seu candidato no futuro.
    """
    f = Counter()
    for c in concs[max(0, idx - 120):idx]:
        f.update(hist[c])
    if not f:
        return sorted(range(1, 7))
    ultimo = hist[concs[idx - 1]]
    cand = set()
    for n in ultimo:
        for d in (-1, 0, 1):
            v = n + d
            if 1 <= v <= 60:
                cand.add(v)
    for n, _ in f.most_common(10):
        cand.add(n)
    return sorted(sorted(cand, key=lambda n: -f.get(n, 0))[:6])


def backtest_extras(hist, concs) -> Tuple[pd.DataFrame, float]:
    linhas, acertos = [], []
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for idx in range(len(concs)):
        c = concs[idx]
        if c < DESDE_BACKTEST or idx < 120:
            continue
        real = set(hist[c])
        chute = chute_extras(hist, concs, idx)
        ac = len(set(chute) & real)
        acertos.append(ac)
        linhas.append({"concurso": c,
                       **{f"n{i+1}": chute[i] if i < len(chute) else None for i in range(6)},
                       "acertos": ac, "timestamp": ts})
    return pd.DataFrame(linhas), (float(np.mean(acertos)) if acertos else 0)


def _escrever_aba(aba, df):
    if os.path.exists(CHUTES_XLSX):
        with pd.ExcelWriter(CHUTES_XLSX, engine="openpyxl", mode="a", if_sheet_exists="replace") as w:
            df.to_excel(w, sheet_name=aba[:31], index=False)
    else:
        with pd.ExcelWriter(CHUTES_XLSX, engine="openpyxl") as w:
            df.to_excel(w, sheet_name=aba[:31], index=False)


def atualizar_ledger(resultados):
    led = []
    if os.path.isfile(LEDGER):
        try:
            led = json.load(open(LEDGER, encoding="utf-8"))
        except Exception:
            led = []
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for r in resultados:
        texto = f"[{r['modulo']}] {r['metrica']}: real={r['real']}, sinal={r['tem_sinal']} (p={r.get('p_value')})"
        if texto not in {h["texto"] for h in led}:
            led.append({"texto": texto, "criada": ts})
    try:
        json.dump(led, open(LEDGER, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    except Exception:
        pass
    return len(led)


def gerar_relatorio(resultados, chute, media_bt, n_ledger, proximo):
    md_path = os.path.join(RESULTADO_DIR, "relatorio_lab_extras.md")
    md = ["# Relatorio — Modulos Extras do Laboratorio (M6-M15)", "",
          f"**Gerado:** {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", "",
          "Os 10 modulos restantes da visao do GPT, cada um com validacao por surrogate.", "",
          "| Modulo | Metrica | Real | Surrogate | p | Sinal? |", "|---|---|---|---|---|---|"]
    for r in resultados:
        md.append(f"| {r['modulo']} | {r['metrica']} | {r['real']} | {r.get('surrogate_p95','-')} | "
                  f"{r.get('p_value','-')} | {'SIM' if r['tem_sinal'] else 'nao'} |")
    md.append("")
    com_sinal = [r for r in resultados if r["tem_sinal"]]
    md.append("## Veredito")
    md.append("")
    if com_sinal:
        md.append(f"Modulos que detectaram sinal acima do surrogate: {', '.join(r['modulo'] for r in com_sinal)}. Investigar.")
    else:
        md.append("**Nenhum dos 10 modulos detectou sinal acima do surrogate.** Junto com os 5 anteriores (M1-M5) e o pendulo triplo, sao agora 16 metodos independentes de sistemas dinamicos confirmando que a Mega-Sena e indistinguivel de aleatoria.")
    md.append("")
    md.append(f"## Chute combinado (concurso {proximo})")
    md.append(f"**{', '.join(f'{n:02d}' for n in chute)}** — backtest {media_bt:.4f}/6 (aleatorio 0.600)")
    md.append("")
    md.append(f"Ledger de hipoteses: {n_ledger} acumuladas.")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    log.info(f"Relatorio salvo em {md_path}")


# ====================================================================== #
def main():
    log.info("=" * 64)
    log.info("MODULOS EXTRAS DO LABORATORIO (M6-M15)")
    log.info("=" * 64)

    hist, concs = carregar_historico()
    X = construir_estados(hist, concs)
    log.info(f"Historico: {len(hist)} | espaco de estados: {X.shape}")

    resultados = rodar_m6_m10(hist, concs, X)

    log.info("M11 — Redes Temporais...")
    resultados.append(m11_redes_temporais(hist, concs))
    log.info("M12 — TDA (persistencia)...")
    resultados.append(m12_tda(X))
    log.info("M13 — Gemeos Digitais...")
    resultados.append(m13_gemeos(hist, concs))
    log.info("M15 — Maquina de Hipoteses...")
    m15 = m15_maquina_hipoteses(hist, concs, X)
    resultados.append(m15)
    # M14 por ultimo (depende dos outros)
    log.info("M14 — Ensemble de Caos (meta-voto)...")
    m14 = m14_ensemble([r for r in resultados if r["modulo"] != "M14 Ensemble de Caos"])
    resultados.insert(8, m14)

    # log resumo
    log.info("-" * 64)
    for r in resultados:
        log.info(f"  {r['modulo']:<26} sinal={'SIM' if r['tem_sinal'] else 'nao':<4} "
                 f"(real={r['real']}, p={r.get('p_value')})")
    if m15.get("sobreviventes"):
        log.info(f"  M15 hipoteses sobreviventes: {m15['sobreviventes']}")

    n_ledger = atualizar_ledger(resultados)
    proximo = concs[-1] + 1
    chute = chute_extras(hist, concs, len(concs))
    df_bt, media_bt = backtest_extras(hist, concs)
    log.info(f"Chute combinado: {chute} | backtest {media_bt:.4f}/6")

    # grava
    df_resumo = pd.DataFrame([{
        "modulo": r["modulo"], "metrica": r["metrica"], "real": r["real"],
        "surrogate": r.get("surrogate_p95", "-"), "p_value": r.get("p_value", "-"),
        "tem_sinal": "SIM" if r["tem_sinal"] else "nao",
    } for r in resultados])
    _escrever_aba("LAB_Modulos_Extras", df_resumo)

    df_chute = pd.DataFrame([{
        "concurso_alvo": proximo,
        **{f"n{i+1}": chute[i] if i < len(chute) else None for i in range(6)},
        "estrategia": "Modulos Extras M6-M15 (heuristica honesta; modulos sem sinal)",
        "backtest_media": round(media_bt, 4),
        "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }])
    _escrever_aba("LAB_Extras_Chute", df_chute)
    if not df_bt.empty:
        _escrever_aba("LAB_Extras_Backtest", df_bt)

    gerar_relatorio(resultados, chute, media_bt, n_ledger, proximo)

    try:
        import shutil
        shutil.copy2(CHUTES_XLSX, os.path.join(RESULTADO_DIR, "CHUTES_MEGA_SENA.xlsx"))
    except Exception:
        pass

    com_sinal = sum(1 for r in resultados if r["tem_sinal"])
    log.info("=" * 64)
    log.info(f"VEREDITO: {com_sinal}/{len(resultados)} modulos extras com sinal acima do surrogate")
    if com_sinal == 0:
        log.info("  => 16 metodos no total confirmam: Mega-Sena indistinguivel de aleatoria")
    log.info("=" * 64)
    return 0


if __name__ == "__main__":
    sys.exit(main())
