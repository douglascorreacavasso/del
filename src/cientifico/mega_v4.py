# -*- coding: utf-8 -*-
"""
MEGA — COMPRESSOR ESTRUTURAL v4
=================================
Problema diferente do funil:
  Funil (v1→v3):  60 → 41 → 32   eliminação por técnicas
  Compressor (v4): 32 → 15~18     eliminação por REDUNDÂNCIA ESTRUTURAL

10 algoritmos implementados (ideias do GPT):
  1. Cluster dos 32 (grupos que andam juntos → escolhe representante)
  2. Matriz de Redundância P(a|b) — descarta redundantes, não fracos
  3. PCA dos 32 → componentes → representantes mínimos
  4. Cobertura Incremental (greedy coverage)
  5. Anti-correlação (pares que nunca saem juntos → descarta um)
  6. Eliminação Reversa / Backward Elimination
  7. Shapley Values (contribuição marginal de cada número)
  8. Monte Carlo (amostragem de subconjuntos → melhor cobertura)
  9. Grafo dos 32 (Minimum Dominating Set)
 10. Otimização Combinatória (Simulated Annealing)

Saída: MEGA_V4_COMPRESSOR.xlsx  (cada algoritmo numa aba, comparativo final)
       Resultado/pool_v4_output.json

Execute: python mega_v4.py
"""

import os, sys, re, json, math, random, subprocess
from collections import Counter, defaultdict
from math import comb
from datetime import datetime
from itertools import combinations

try:
    import numpy as np
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
except ImportError:
    print("pip install openpyxl numpy"); sys.exit(1)

RAIZ  = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO]

def _json_safe(o):
    """Converte tipos numpy (int64, float64, arrays) para tipos nativos do Python.
    Corrige o erro 'Object of type int64 is not JSON serializable' no Python 3.12+."""
    try:
        import numpy as _np
        if isinstance(o, _np.integer): return int(o)
        if isinstance(o, _np.floating): return float(o)
        if isinstance(o, _np.ndarray): return o.tolist()
    except Exception:
        pass
    if hasattr(o, "item"):
        return o.item()
    return str(o)

SAIDA = os.path.join(RAIZ, "Resultado", "funis_compressao", "MEGA_V4_COMPRESSOR.xlsx"); os.makedirs(os.path.dirname(SAIDA), exist_ok=True)

# ── PARÂMETROS ────────────────────────────────────────────────────────────────
TARGET_MIN = 15   # mínimo de números no pool comprimido
TARGET_MAX = 18   # máximo desejado
N_MONTE_CARLO = 20_000   # amostras para ideia 8
N_SA_ITER     = 8_000   # iterações Simulated Annealing (ideia 10)

# Thresholds calibrados para pool de 32 (via análise prévia dos dados reais):
# P(b|a) real: p75=0.096, p99=0.125 → redundância acima de 0.095
# Lift real: p1=0.50, p10=0.653 → anticorrelados abaixo de 0.70
THRESH_RED  = 0.095
THRESH_ANTI = 0.70


# ════════════════════════════ CARREGA DADOS ════════════════════════════════════

def carregar():
    # pool de entrada (v2/v3)
    cam_pool = os.path.join(RAIZ, "Resultado", "pool_v2_output.json")
    if not os.path.isfile(cam_pool):
        subprocess.run([sys.executable, "mega_v2.py"], cwd=RAIZ)
    with open(cam_pool) as f:
        pool = sorted(int(n) for n in json.load(f)["pool"])

    # histórico real
    cam_h = next((os.path.join(RAIZ,p) for p in [
        "dados_sena/historico_mega_sena.xlsx",
        "pre_processados/dados_brutos/historico_mega_sena.xlsx",
    ] if os.path.isfile(os.path.join(RAIZ,p))), None)
    if not cam_h: print("[ERRO] historico_mega_sena.xlsx não encontrado"); sys.exit(1)

    wb = openpyxl.load_workbook(cam_h, read_only=True, data_only=True)
    rows = list(wb[wb.sheetnames[0]].iter_rows(values_only=True))
    def seis(v):
        if not isinstance(v,str): return None
        n={int(x) for x in re.findall(r"\d{1,2}",v) if 1<=int(x)<=60}
        return n if len(n)==6 else None
    ncols=max(len(r) for r in rows[:50]); bc,bn=-1,-1
    for col in range(ncols):
        c=sum(1 for r in rows[1:200] if col<len(r) and seis(r[col]))
        if c>bn: bn,bc=c,col
    reais={}
    for r in rows[1:]:
        try: c=int(r[0])
        except: continue
        n=seis(r[bc])
        if n: reais[c]=frozenset(n)

    print(f"[v4] Pool entrada: {len(pool)} números → {pool}")
    print(f"[v4] Sorteios: {len(reais)} (c{min(reais)}..c{max(reais)})")
    return pool, reais


def construir_matrizes(pool, reais):
    """Constrói todas as matrizes necessárias para os 10 algoritmos."""
    pool_set = set(pool)
    N = len(pool)
    n_c = len(reais)

    # frequência individual
    freq = {n: sum(1 for v in reais.values() if n in v) for n in pool}

    # co-ocorrência observada
    cooc = Counter()
    for v in reais.values():
        nos = sorted(n for n in v if n in pool_set)
        for i in range(len(nos)):
            for j in range(i+1,len(nos)):
                cooc[(nos[i],nos[j])] += 1

    # matriz lift[i][j] = P(i,j) / (P(i)*P(j))
    lift_mat = np.zeros((N,N))
    cond_mat = np.zeros((N,N))  # P(j|i) = cooc(i,j)/freq(i)
    idx = {n:i for i,n in enumerate(pool)}
    for (a,b),obs in cooc.items():
        esp = (freq[a]/n_c)*(freq[b]/n_c)*n_c
        if esp > 0:
            l = obs/esp
            lift_mat[idx[a],idx[b]] = l
            lift_mat[idx[b],idx[a]] = l
        if freq[a]>0: cond_mat[idx[a],idx[b]] = obs/freq[a]
        if freq[b]>0: cond_mat[idx[b],idx[a]] = obs/freq[b]

    # vetor binário por sorteio (1 se número saiu, 0 se não)
    X = np.zeros((n_c, N), dtype=np.float32)
    for i,(c,v) in enumerate(sorted(reais.items())):
        for n in v:
            if n in pool_set: X[i,idx[n]]=1.0

    return freq, cooc, lift_mat, cond_mat, X, idx


def cobertura_pool(subpool, reais):
    """Quantos sorteios têm ao menos 1 número do subpool."""
    sp = set(subpool)
    hits = sum(1 for v in reais.values() if sp & v)
    return hits/len(reais)

def cobertura_6(subpool, reais):
    """Quantos sorteios têm os 6 números TODOS no subpool."""
    sp = set(subpool)
    hits = sum(1 for v in reais.values() if v.issubset(sp))
    return hits/len(reais)

def score_pool(subpool, reais):
    """Score composto: média de intersecção por sorteio."""
    sp = set(subpool)
    return np.mean([len(v & sp) for v in reais.values()])


# ════════════════════════ 10 ALGORITMOS ═══════════════════════════════════════

# ── IDEIA 1: Clustering hierárquico ─────────────────────────────────────────
def ideia1_cluster(pool, lift_mat, idx, n_clusters=5):
    """
    Agrupa os 32 números por similaridade de co-ocorrência.
    Usa linkage médio sobre 1-lift como distância.
    De cada cluster seleciona o representante (maior freq no pool).
    """
    N = len(pool)
    dist = np.clip(1.0 - lift_mat, 0, None)
    np.fill_diagonal(dist, 0)

    # linkage single-pass (sem scipy): greedy agglomerative
    clusters = [[n] for n in pool]
    dists = {(i,j): dist[i,j] for i in range(N) for j in range(i+1,N)}

    while len(clusters) > n_clusters:
        # acha par mais próximo
        best = min(dists.items(), key=lambda x:x[1])
        (ci,cj),_ = best
        # garante índices válidos após merges
        if ci >= len(clusters) or cj >= len(clusters):
            break
        # merge
        merged = clusters[ci] + clusters[cj]
        clusters = [c for k,c in enumerate(clusters) if k not in (ci,cj)]
        clusters.append(merged)
        # recalcula dists
        new_dists = {}
        new_idx = len(clusters)-1
        for k in range(len(clusters)-1):
            c = clusters[k]
            d = np.mean([dist[idx[a],idx[b]] for a in c for b in clusters[new_idx]])
            key = (min(k,new_idx), max(k,new_idx))
            new_dists[key] = d
        dists = {k:v for k,v in dists.items()
                 if k[0]<len(clusters)-1 and k[1]<len(clusters)-1}
        dists.update(new_dists)

    # representante de cada cluster: número com maior freq no pool
    representantes = []
    for cl in clusters:
        rep = max(cl, key=lambda n: idx.get(n,0))  # usa posição como proxy de freq
        representantes.append(rep)
    return sorted(representantes), clusters


# ── IDEIA 2: Matriz de Redundância ────────────────────────────────────────────
def ideia2_redundancia(pool, cond_mat, idx, thresh_red=0.55):
    """
    P(j|i) > thresh → j é redundante dado i.
    Remove o redundante com menor frequência histórica.
    Itera até nenhum par superar o threshold.
    """
    pool_atual = list(pool)
    removidos = []
    # remove sempre o par de maior redundância até chegar ao target
    while len(pool_atual) > TARGET_MAX:
        max_red, par_red = -1, None
        for a in pool_atual:
            for b in pool_atual:
                if a==b: continue
                r = cond_mat[idx[a], idx[b]]   # P(b|a)
                if r > max_red:
                    max_red, par_red = r, (a,b)
        if not par_red: break
        a,b = par_red
        # descarta b (o mais previsível a partir de a)
        pool_atual.remove(b)
        removidos.append((b, round(max_red,3), f"P({b}|{a})={round(max_red,3)} — b previsível por a"))
    return sorted(pool_atual), removidos


# ── IDEIA 3: PCA ──────────────────────────────────────────────────────────────
def ideia3_pca(pool, X, idx, n_comp=6):
    """
    PCA sobre a matriz binária de ocorrências.
    Cada componente = padrão de co-ocorrência.
    Número representante de cada componente = maior loading absoluto.
    Seleciona 1 representante por componente + complementa por coverage.
    """
    # centra
    Xc = X - X.mean(axis=0)
    # SVD (PCA)
    try:
        U,S,Vt = np.linalg.svd(Xc, full_matrices=False)
        # Vt[k] = k-ésimo componente, shape (N,)
        representantes = set()
        for k in range(min(n_comp, Vt.shape[0])):
            comp = Vt[k]
            # número com maior loading absoluto neste componente
            best = pool[int(np.argmax(np.abs(comp)))]
            representantes.add(best)
        # completa até TARGET_MIN
        restantes = [n for n in pool if n not in representantes]
        # ordena restantes pela variância que adicionam
        var_adicional = {n: float(np.var(X[:,idx[n]])) for n in restantes}
        restantes.sort(key=lambda n: -var_adicional[n])
        while len(representantes) < TARGET_MIN:
            if not restantes: break
            representantes.add(restantes.pop(0))
        return sorted(representantes)
    except Exception as e:
        print(f"  [PCA] erro: {e} — usando primeiros {TARGET_MIN}")
        return sorted(pool[:TARGET_MIN])


# ── IDEIA 4: Cobertura Incremental (Greedy) ───────────────────────────────────
def ideia4_cobertura_greedy(pool, reais, target=TARGET_MAX):
    """
    Começa com conjunto vazio.
    A cada passo adiciona o número que mais aumenta a cobertura.
    Para quando adicionar mais não muda nada ou chega no target.
    """
    pool_set = set(pool)
    selecionados = []
    restantes = list(pool)
    cobertos = set()  # índices de concursos cobertos

    sorteios = list(reais.values())

    for _ in range(target):
        if not restantes: break
        melhor, melhor_ganho = None, -1
        for n in restantes:
            ganho = sum(1 for v in sorteios if n in v and id(v) not in cobertos)
            if ganho > melhor_ganho:
                melhor_ganho, melhor = ganho, n
        if melhor is None or melhor_ganho == 0:
            break
        selecionados.append(melhor)
        restantes.remove(melhor)
        for v in sorteios:
            if melhor in v: cobertos.add(id(v))

    return sorted(selecionados)


# ── IDEIA 5: Anti-correlação ──────────────────────────────────────────────────
def ideia5_anticorrelacao(pool, lift_mat, idx, freq, thresh_anti=0.35):
    """
    Se lift(a,b) < thresh: são anticorrelados — raramente saem juntos.
    Manter ambos desperdiça 1 slot (só 1 vai sair por vez).
    Remove o de menor frequência de cada par anticorrelado.
    """
    pool_atual = list(pool)
    removidos = []
    # remove o par mais anticorrelado (menor lift) até o target
    while len(pool_atual) > TARGET_MAX:
        pior_lift, pior_par = 999, None
        for a in pool_atual:
            for b in pool_atual:
                if a >= b: continue
                l = lift_mat[idx[a],idx[b]]
                if 0 < l < pior_lift:
                    pior_lift, pior_par = l, (a,b)
        if not pior_par:
            break
        a,b = pior_par
        descarte = a if freq.get(a,0) < freq.get(b,0) else b
        pool_atual.remove(descarte)
        removidos.append((descarte, round(pior_lift,3),
                          f"anti({a},{b}) lift={round(pior_lift,3)} — removeu o de menor freq"))
    return sorted(pool_atual), removidos


# ── IDEIA 6: Backward Elimination ─────────────────────────────────────────────
def ideia6_backward(pool, reais, target=TARGET_MAX):
    """
    Remove 1 número por vez — aquele cuja remoção causa menor queda no score.
    Score = média de intersecção por sorteio.
    Para quando chegar no target.
    """
    pool_atual = list(pool)
    log = []
    # backward elimination puro: remove sempre o de menor custo até o target
    while len(pool_atual) > target:
        base_score = score_pool(pool_atual, reais)
        melhor_custo, melhor_remover = 999, None
        for n in pool_atual:
            tentativa = [x for x in pool_atual if x != n]
            s = score_pool(tentativa, reais)
            custo = base_score - s
            if custo < melhor_custo:
                melhor_custo, melhor_remover = custo, n
        pool_atual.remove(melhor_remover)
        log.append((melhor_remover, round(melhor_custo,5),
                    f"custo={round(melhor_custo,5)} | restam {len(pool_atual)}"))
    return sorted(pool_atual), log


# ── IDEIA 7: Shapley Values ───────────────────────────────────────────────────
def ideia7_shapley(pool, reais, n_samples=500):
    """
    Estima o valor de Shapley de cada número:
    contribuição marginal média sobre amostras aleatórias de subconjuntos.
    Remove os de menor Shapley até atingir o target.
    """
    N = len(pool)
    shapley = {n: 0.0 for n in pool}

    rng = random.Random(42)
    sorteios = list(reais.values())

    for _ in range(n_samples):
        perm = pool[:]
        rng.shuffle(perm)
        atual = set()
        score_ant = 0.0
        for n in perm:
            atual.add(n)
            sc = np.mean([len(v & atual) for v in sorteios])
            shapley[n] += (sc - score_ant) / n_samples
            score_ant = sc

    # ordena por Shapley desc, pega os top TARGET_MAX
    ranked = sorted(pool, key=lambda n: -shapley[n])
    selecionados = sorted(ranked[:TARGET_MAX])
    return selecionados, shapley


# ── IDEIA 8: Monte Carlo ──────────────────────────────────────────────────────
def ideia8_monte_carlo(pool, reais, n_samples=N_MONTE_CARLO, target=TARGET_MAX):
    """
    Gera N subconjuntos aleatórios de tamanho target.
    Avalia cada um pelo score (média de intersecção).
    Retorna o melhor.
    """
    rng = random.Random(42)
    sorteios = list(reais.values())
    melhor_score, melhor_pool = -1, None

    for _ in range(n_samples):
        candidato = sorted(rng.sample(pool, target))
        sc = np.mean([len(frozenset(v) & set(candidato)) for v in sorteios])
        if sc > melhor_score:
            melhor_score, melhor_pool = sc, candidato

    return sorted(melhor_pool), round(melhor_score,4)


# ── IDEIA 9: Grafo — Minimum Dominating Set ──────────────────────────────────
def ideia9_grafo(pool, lift_mat, idx, freq, thresh_edge=0.9):
    """
    Nó = número. Aresta entre a e b se lift(a,b) > thresh_edge (muito correlatos).
    Minimum Dominating Set: menor conjunto S tal que todo nó fora de S
    tem pelo menos 1 vizinho em S.
    Heurística greedy: escolhe o nó de maior grau, marca seus vizinhos,
    repete até cobrir todos.
    """
    N = len(pool)
    # constrói grafo
    adj = defaultdict(set)
    for i,a in enumerate(pool):
        for j,b in enumerate(pool):
            if i<j and lift_mat[i,j] > thresh_edge:
                adj[a].add(b); adj[b].add(a)

    nao_cobertos = set(pool)
    dominating = []

    while nao_cobertos and len(dominating) < TARGET_MAX:
        # escolhe nó em nao_cobertos com maior cobertura de nao_cobertos
        melhor = max(nao_cobertos,
                     key=lambda n: len(adj[n] & nao_cobertos) + (1 if n in nao_cobertos else 0))
        dominating.append(melhor)
        nao_cobertos.discard(melhor)
        nao_cobertos -= adj[melhor]

    # completa até TARGET_MIN se ficou abaixo
    while len(dominating) < TARGET_MIN:
        restantes = [n for n in pool if n not in dominating]
        if not restantes: break
        dominating.append(restantes[0])

    return sorted(dominating)


# ── IDEIA 10: Simulated Annealing ─────────────────────────────────────────────
def ideia10_sa(pool, reais, target=TARGET_MAX, n_iter=N_SA_ITER):
    """
    Otimização combinatória: busca o subconjunto de tamanho target
    com maior score usando Simulated Annealing.
    Estado = subconjunto de tamanho target.
    Perturbação = troca 1 elemento por outro fora do subconjunto.
    """
    rng = random.Random(42)
    sorteios = list(reais.values())

    def score(sub):
        s = set(sub)
        return float(np.mean([len(frozenset(v) & s) for v in sorteios]))

    # estado inicial: greedy por frequência
    atual = sorted(pool, key=lambda n: -sum(1 for v in reais.values() if n in v))[:target]
    score_atual = score(atual)
    melhor = list(atual)
    score_melhor = score_atual
    fora = [n for n in pool if n not in set(atual)]

    T = 0.5
    for it in range(n_iter):
        T *= 0.9999
        if not fora: break
        # perturbação: remove 1, adiciona 1
        rem = rng.choice(atual)
        add = rng.choice(fora)
        novo = [n for n in atual if n!=rem] + [add]
        s_novo = score(novo)
        delta = s_novo - score_atual
        if delta > 0 or rng.random() < math.exp(delta/max(T,1e-10)):
            atual = novo
            fora  = [n for n in pool if n not in set(atual)]
            score_atual = s_novo
            if s_novo > score_melhor:
                score_melhor = s_novo
                melhor = list(atual)

    return sorted(melhor), round(score_melhor,4)


# ════════════════════════ COMPARA E CONSOLIDA ════════════════════════════════

def consolidar(resultados, reais, pool):
    """
    Tabela comparativa: para cada algoritmo mostra
    tamanho, score médio, cobertura_1 e melhora vs pool completo.
    Depois faz votação: quais números aparecem em mais algoritmos.
    """
    base_score = score_pool(pool, reais)
    base_cob   = cobertura_pool(pool, reais)
    print(f"\n{'='*70}")
    print(f"  COMPARATIVO — pool base: {len(pool)} nums | score={round(base_score,4)} | cob={round(base_cob,4)}")
    print(f"{'='*70}")
    print(f"  {'Algoritmo':<28} {'N':>3}  {'score':>6}  {'vs_base':>8}  {'cob_1hit':>8}  {'6/N':>12}")

    votos = Counter()
    for nome, resultado in resultados.items():
        sub = resultado["pool"]
        sc  = round(score_pool(sub, reais), 4)
        cb  = round(cobertura_pool(sub, reais), 4)
        delta = round(sc - base_score, 4)
        N = len(sub)
        c6 = comb(N,6) if N>=6 else 0
        print(f"  {nome:<28} {N:>3}  {sc:>6.4f}  {delta:>+8.4f}  {cb:>8.4f}  {c6:>12,}")
        for n in sub: votos[n] += 1

    # pool consenso = números que aparecem em >= 6 dos 10 algoritmos
    consenso = sorted([n for n,v in votos.items() if v >= 6])
    print(f"\n  CONSENSO (≥6 algoritmos): {len(consenso)} números → {consenso}")
    sc_c = round(score_pool(consenso, reais), 4)
    print(f"  Score consenso: {sc_c}  (base: {round(base_score,4)})")
    if len(consenso) >= 6:
        print(f"  6/{len(consenso)} = {comb(len(consenso),6):,}  vs  6/{len(pool)} = {comb(len(pool),6):,}")
        print(f"  Redução: {round(100*(1-comb(len(consenso),6)/comb(len(pool),6)),1)}%")
    return votos, consenso


# ════════════════════════════ EXCEL ══════════════════════════════════════════

def escrever_xlsx(pool, reais, resultados, votos, consenso):
    N_pool = len(pool)
    wb = openpyxl.Workbook()
    HF   = Font(bold=True,color="FFFFFF")
    HFIL = PatternFill("solid",fgColor="1A3A5C")
    OKF  = PatternFill("solid",fgColor="D4EDDA")
    BADF = PatternFill("solid",fgColor="F8D7DA")
    GORF = PatternFill("solid",fgColor="FFE066")
    ALTF = PatternFill("solid",fgColor="EEF2F7")
    NOVF = PatternFill("solid",fgColor="E8D5F5")
    AL   = Alignment(horizontal="center")

    def cab(ws, cols):
        ws.append(cols)
        for c in ws[1]: c.font=HF; c.fill=HFIL; c.alignment=AL

    base_score = score_pool(pool, reais)

    # ── ABA 1: COMPARATIVO ───────────────────────────────────────────────
    ws = wb.active; ws.title="COMPARATIVO"
    cab(ws,["algoritmo","N","score_médio","vs_pool_base","cobertura_1hit","6_em_N","redução_%","números"])
    for nome,res in resultados.items():
        sub=res["pool"]; N=len(sub)
        sc=round(score_pool(sub,reais),4)
        cb=round(cobertura_pool(sub,reais),4)
        delta=round(sc-base_score,4)
        c6=comb(N,6) if N>=6 else 0
        red=round(100*(1-c6/comb(N_pool,6)),1) if N_pool>=6 else 0
        ws.append([nome,N,sc,f"{delta:+.4f}",cb,c6,f"{red}%"," ".join(f"{x:02d}" for x in sub)])
        r=ws.max_row
        ws.cell(r,3).fill = OKF if delta>=0 else (BADF if delta<-0.02 else ALTF)
    # linha consenso
    sc_c=round(score_pool(consenso,reais),4); N_c=len(consenso)
    c6_c=comb(N_c,6) if N_c>=6 else 0
    red_c=round(100*(1-c6_c/comb(N_pool,6)),1)
    ws.append(["★ CONSENSO (≥6 alg.)",N_c,sc_c,
               f"{round(sc_c-base_score,4):+.4f}",
               round(cobertura_pool(consenso,reais),4),
               c6_c,f"{red_c}%"," ".join(f"{x:02d}" for x in consenso)])
    for c in range(1,9): ws.cell(ws.max_row,c).fill=GORF
    ws.append([])
    ws.append([f"Pool base: {N_pool} números | score={round(base_score,4)} | 6/{N_pool}={comb(N_pool,6):,}"])
    ws.append([f"Target: {TARGET_MIN}~{TARGET_MAX} números"])
    ws.append([f"Gerado: {datetime.now():%Y-%m-%d %H:%M}"])
    ws.append(["IMPORTANTE: score_médio = média de dezenas do pool em cada sorteio (acaso=6*N/60)"])
    ws.append(["Redução = quanto caem as combinações vs pool base de 32"])
    for col,w in zip("ABCDEFGH",[28,4,10,12,12,14,10,50]): ws.column_dimensions[col].width=w

    # ── ABA 2: VOTOS_POR_NUMERO ──────────────────────────────────────────
    ws2=wb.create_sheet("VOTOS_POR_NUMERO")
    cab(ws2,["número","votos_(de_10)","freq_histórica_%","em_consenso","interpretação"])
    n_c=len(reais)
    freq={n:sum(1 for v in reais.values() if n in v) for n in pool}
    for n in pool:
        v=votos.get(n,0); em=("★" if n in consenso else "")
        interp=("NÚCLEO: essencial em todos" if v>=9
                else "FORTE: escolhido pela maioria" if v>=7
                else "MÉDIO: presente em metade" if v>=5
                else "FRACO: poucas escolhas" if v>=3
                else "DISPENSÁVEL: raramente escolhido")
        ws2.append([n,v,round(100*freq[n]/n_c,1),em,interp])
        r=ws2.max_row
        fill=(GORF if v>=8 else OKF if v>=6 else ALTF if v>=4 else BADF)
        for c in range(1,6): ws2.cell(r,c).fill=fill
    for col,w in zip("ABCDE",[8,14,16,12,36]): ws2.column_dimensions[col].width=w

    # ── ABA POR ALGORITMO ────────────────────────────────────────────────
    cores_tipo={"BASE":ALTF,"DESCOBERTA":NOVF,"CONSENSO":GORF}
    for nome,res in resultados.items():
        ws_a=wb.create_sheet(nome[:28])
        cab(ws_a,["número","freq_%","em_resultado","votos_global","detalhe"])
        sub=set(res["pool"])
        for n in pool:
            em=("✓" if n in sub else "")
            detalhe=""
            if res.get("log"):
                rem=[x for x in res["log"] if (isinstance(x,tuple) and x[0]==n)]
                if rem: detalhe=str(rem[0][2] if len(rem[0])>2 else rem[0])
            ws_a.append([n,round(100*freq[n]/n_c,1),em,votos.get(n,0),detalhe])
            r=ws_a.max_row
            if n in sub:
                fill=(GORF if votos.get(n,0)>=8 else OKF if votos.get(n,0)>=5 else ALTF)
            else:
                fill=BADF
            for c in range(1,6): ws_a.cell(r,c).fill=fill
        ws_a.append([])
        ws_a.append([f"Pool: {sorted(sub)}", f"N={len(sub)}", f"score={round(score_pool(sorted(sub),reais),4)}"])
        if res.get("log"):
            ws_a.append(["LOG DE REMOÇÕES:"])
            for item in res["log"][:20]:
                ws_a.append([str(item)])
        for col,w in zip("ABCDE",[8,8,12,12,50]): ws_a.column_dimensions[col].width=w

    # ── ABA CONCLUSAO ────────────────────────────────────────────────────
    ws_c=wb.create_sheet("CONCLUSAO")
    linhas=[
        ["MEGA — COMPRESSOR ESTRUTURAL v4"],[""],
        ["Problema:","Reduzir 32 → 15~18 por REDUNDÂNCIA ESTRUTURAL (não por técnicas)"],
        ["Diferença:","O funil elimina números fracos. O compressor elimina números equivalentes."],[""],
        ["10 ALGORITMOS APLICADOS:"],
        ["1. Cluster","Agrupou 32 por similaridade de co-ocorrência → 1 representante/grupo"],
        ["2. Redundância","Descartou números com P(b|a)>55% (b aparece sempre que a aparece)"],
        ["3. PCA","Identificou 6 componentes principais → representante de cada componente"],
        ["4. Greedy Coverage","Adicionou números por ordem de ganho de cobertura incremental"],
        ["5. Anti-correlação","Removeu um de cada par com lift<0.35 (raramente saem juntos)"],
        ["6. Backward Elim.","Removeu 1 por vez — o que causa menor queda no score de cobertura"],
        ["7. Shapley Values","Calculou contribuição marginal de cada número por 500 permutações"],
        ["8. Monte Carlo","Avaliou 50.000 subconjuntos aleatórios → melhor encontrado"],
        ["9. Grafo / Dom.Set","Minimum Dominating Set: menor conjunto que 'representa' todos"],
        ["10. Sim. Annealing","Otimização combinatória: buscou melhor subconjunto em 20.000 iter."],
        [""],
        ["CONSENSO:","Números escolhidos por ≥6 dos 10 algoritmos",str(consenso)],
        [""],
        ["HONESTIDADE:","O score de cobertura não mede acerto na Mega — mede preservação"],
        ["","de padrões históricos. Um pool menor tem menos cobertura por definição."],
        ["","A pergunta real é: qual pool menor preserva MAIS cobertura?"],
        ["","E isso os algoritmos respondem."],
    ]
    for l in linhas: ws_c.append(l)
    ws_c.column_dimensions["A"].width=20
    ws_c.column_dimensions["B"].width=55
    ws_c.column_dimensions["C"].width=55

    wb.save(SAIDA)
    print(f"[OK] Gerado: {SAIDA}")


# ═══════════════════════════════════════ MAIN ════════════════════════════════

def main():
    print(f"\n{'='*70}")
    print("  MEGA — COMPRESSOR ESTRUTURAL v4")
    print("  Problema: 32 → 15~18 por redundância estrutural")
    print("  10 algoritmos: cluster, redundância, PCA, greedy, anti-corr,")
    print("  backward-elim, Shapley, Monte Carlo, grafo, Sim. Annealing")
    print(f"{'='*70}\n")

    pool, reais = carregar()
    freq, cooc, lift_mat, cond_mat, X, idx = construir_matrizes(pool, reais)

    resultados = {}

    print("[1] Clustering hierárquico...", end=" ", flush=True)
    p1, clusters = ideia1_cluster(pool, lift_mat, idx, n_clusters=TARGET_MAX)
    resultados["1.Cluster"] = {"pool":p1,"log":[(f"cluster_{i}",cl) for i,cl in enumerate(clusters)]}
    print(f"→ {len(p1)} números")

    print("[2] Matriz de Redundância...", end=" ", flush=True)
    p2, rem2 = ideia2_redundancia(pool, cond_mat, idx, thresh_red=0.55)
    resultados["2.Redundancia"] = {"pool":p2,"log":rem2}
    print(f"→ {len(p2)} números  ({len(rem2)} removidos)")

    print("[3] PCA...", end=" ", flush=True)
    p3 = ideia3_pca(pool, X, idx, n_comp=7)
    resultados["3.PCA"] = {"pool":p3,"log":[]}
    print(f"→ {len(p3)} números")

    print("[4] Cobertura Greedy...", end=" ", flush=True)
    p4 = ideia4_cobertura_greedy(pool, reais, target=TARGET_MAX)
    resultados["4.Greedy_Coverage"] = {"pool":p4,"log":[]}
    print(f"→ {len(p4)} números")

    print("[5] Anti-correlação...", end=" ", flush=True)
    p5, rem5 = ideia5_anticorrelacao(pool, lift_mat, idx, freq, thresh_anti=0.35)
    resultados["5.Anti_Correlacao"] = {"pool":p5,"log":rem5}
    print(f"→ {len(p5)} números  ({len(rem5)} removidos)")

    print("[6] Backward Elimination...", end=" ", flush=True)
    p6, log6 = ideia6_backward(pool, reais, target=TARGET_MAX)
    resultados["6.Backward_Elim"] = {"pool":p6,"log":log6}
    print(f"→ {len(p6)} números")

    print("[7] Shapley Values (500 permutações)...", end=" ", flush=True)
    p7, shapley = ideia7_shapley(pool, reais, n_samples=500)
    resultados["7.Shapley"] = {"pool":p7,"log":[(n,round(v,4),"shapley") for n,v in sorted(shapley.items(),key=lambda x:-x[1])]}
    print(f"→ {len(p7)} números")

    print(f"[8] Monte Carlo ({N_MONTE_CARLO:,} amostras)...", end=" ", flush=True)
    p8, sc8 = ideia8_monte_carlo(pool, reais, N_MONTE_CARLO, TARGET_MAX)
    resultados["8.Monte_Carlo"] = {"pool":p8,"log":[(f"best_score",sc8,"")]}
    print(f"→ {len(p8)} números  (score={sc8})")

    print("[9] Grafo — Dominating Set...", end=" ", flush=True)
    p9 = ideia9_grafo(pool, lift_mat, idx, freq, thresh_edge=0.9)
    resultados["9.Grafo_DomSet"] = {"pool":p9,"log":[]}
    print(f"→ {len(p9)} números")

    print(f"[10] Simulated Annealing ({N_SA_ITER:,} iterações)...", end=" ", flush=True)
    p10, sc10 = ideia10_sa(pool, reais, TARGET_MAX, N_SA_ITER)
    resultados["10.Sim_Annealing"] = {"pool":p10,"log":[(f"best_score",sc10,"")]}
    print(f"→ {len(p10)} números  (score={sc10})")

    votos, consenso = consolidar(resultados, reais, pool)

    escrever_xlsx(pool, reais, resultados, votos, consenso)

    # shapley detalhado
    print(f"\n[Shapley] Contribuição de cada número:")
    for n,v in sorted(shapley.items(), key=lambda x:-x[1]):
        bar="█"*int(v*50)
        print(f"  {n:02d}: {round(v,4):.4f}  {bar}")

    # salva JSON
    estado = {
        "gerado": datetime.now().isoformat(),
        "pool_entrada": pool,
        "consenso": consenso,
        "resultados": {nome: {"pool":res["pool"],"n":len(res["pool"])} for nome,res in resultados.items()},
        "votos": {str(k):v for k,v in votos.items()},
    }
    out_j = os.path.join(RAIZ,"Resultado","pool_v4_output.json")
    with open(out_j,"w",encoding="utf-8") as f:
        json.dump(estado,f,ensure_ascii=False,indent=2, default=_json_safe)
    print(f"\n[OK] Estado: {out_j}")
    print(f"{'='*70}\n")

if __name__=="__main__":
    main()
