# -*- coding: utf-8 -*-
"""
MEGA — FÁBRICA AUTOMÁTICA POOL-41  (v1)
=========================================
O que faz:
  Roda as 16 técnicas originais do projeto DENTRO do pool de 41 números.
  Qualquer número fora do pool = erro detectado na hora → ajuste automático.
  A cada concurso real processado, o sistema aprende:
    1. Quais técnicas produzem menos erros de pool (ranqueamento automático)
    2. Quais números do pool são mais acertados por cada técnica
    3. O peso de cada técnica cresce quando acerta, cai quando erra fora do pool

Resultado:
  MEGA_V1_FABRICA.xlsx  —  abas:
    CHUTES_FABRICA   : histórico de chutes (walk-forward) de cada técnica focada
    APRENDIZADO      : evolução dos pesos por técnica concurso a concurso
    RANKING_ATUAL    : quem está melhor agora e seu chute para o próximo
    ERROS_LOG        : log de cada vez que uma técnica tentou sair do pool
    POOL41           : o pool de 41 números com estatísticas de cobertura

Execute:  python mega_v1.py
"""

import os, sys, math, json, re
from collections import Counter, defaultdict
from math import comb
from datetime import datetime

try:
    import numpy as np
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
except ImportError:
    print("Instale dependências:  pip install openpyxl numpy")
    sys.exit(1)

# ═══════════════════════════ CONFIGURAÇÃO ════════════════════════════════════
RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz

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


# Pool de 41 números — calculado das top-10 técnicas com média > 0.60
# (recalculado automaticamente abaixo; este valor é o fallback)
POOL41_FALLBACK = [
    1,2,4,5,7,9,10,11,12,13,14,15,16,17,19,20,21,23,24,25,
    27,28,33,34,35,36,37,39,40,41,43,45,46,49,50,51,53,54,56,58,60
]

TAXA_APRENDIZADO = 0.12   # quanto o peso sobe/desce a cada acerto/erro
PESO_INICIAL     = 1.0    # peso inicial de cada técnica
PESO_MINIMO      = 0.05   # nunca vai a zero (técnica nunca é eliminada)
PESO_MAXIMO      = 3.0    # teto para evitar dominância total
WARMUP           = 20     # concursos iniciais ignorados no backtest
JANELA_FREQ      = 120    # janela para calcular frequências

SAIDA = os.path.join(RAIZ, "Resultado", "funis_compressao", "MEGA_V1_FABRICA.xlsx"); os.makedirs(os.path.dirname(SAIDA), exist_ok=True)
# ═════════════════════════════════════════════════════════════════════════════


# ─────────────────────────── utilidades ──────────────────────────────────────
def _achar(*cands):
    for c in cands:
        p = os.path.join(RAIZ, c)
        if os.path.isfile(p):
            return p
    return None


def carregar_reais():
    cam = _achar(
        "dados_sena/historico_mega_sena.xlsx",
        "pre_processados/dados_brutos/historico_mega_sena.xlsx",
    )
    if not cam:
        print("[ERRO] Não achei historico_mega_sena.xlsx")
        sys.exit(1)
    wb = openpyxl.load_workbook(cam, read_only=True, data_only=True)
    rows = list(wb[wb.sheetnames[0]].iter_rows(values_only=True))

    def seis(v):
        if not isinstance(v, str):
            return None
        n = {int(x) for x in re.findall(r"\d{1,2}", v) if 1 <= int(x) <= 60}
        return n if len(n) == 6 else None

    ncols = max(len(r) for r in rows[:50])
    best_col, best_n = -1, -1
    for col in range(ncols):
        c = sum(1 for r in rows[1:200] if col < len(r) and seis(r[col]))
        if c > best_n:
            best_n, best_col = c, col

    reais = {}
    for r in rows[1:]:
        try:
            c = int(r[0])
        except Exception:
            continue
        n = seis(r[best_col]) if best_col < len(r) else None
        if n:
            reais[c] = frozenset(n)
    print(f"[OK] Sorteios reais: {len(reais)}  (c{min(reais)}..c{max(reais)})")
    return reais


def calcular_pool(reais):
    """Recalcula o pool de 41 a partir das top-10 técnicas do CHUTES_POR_TECNICA."""
    cam = _achar("Resultado/CHUTES_POR_TECNICA.xlsx")
    if not cam:
        print("[AVISO] CHUTES_POR_TECNICA não encontrado — usando pool fallback")
        return sorted(POOL41_FALLBACK)

    wb = openpyxl.load_workbook(cam, read_only=True, data_only=True)
    SKIP = {"RESUMO", "META_ANALISE"}

    # ranking do RESUMO
    ranking = []
    if "RESUMO" in wb.sheetnames:
        for r in list(wb["RESUMO"].iter_rows(values_only=True))[1:]:
            if r and r[0] not in (None, "") and r[2] not in (None, ""):
                try:
                    ranking.append((str(r[0]).strip(), float(r[2])))
                except Exception:
                    pass
    ranking.sort(key=lambda x: -x[1])

    inclus = {}
    for aba in wb.sheetnames:
        if aba in SKIP:
            continue
        rows = list(wb[aba].iter_rows(values_only=True))
        if not rows:
            continue
        h = [str(c).strip().lower() if c is not None else "" for c in rows[0]]
        if "n1" not in h or "concurso" not in h:
            continue
        ci = h.index("concurso")
        cols = [h.index(f"n{k}") for k in range(1, 7)]
        cnt = Counter()
        for r in rows[1:]:
            try:
                c = int(r[ci])
                s = frozenset(int(r[j]) for j in cols)
                if len(s) == 6 and all(1 <= x <= 60 for x in s):
                    cnt.update(s)
            except Exception:
                pass
        if cnt:
            inclus[aba] = cnt

    def achar_aba(nome):
        for a in wb.sheetnames:
            if a == nome or a.endswith(nome) or nome in a:
                return a
        return None

    pool = set()
    selecionadas = 0
    for nome, media in ranking:
        if media <= 0.60:
            continue
        if selecionadas >= 10:
            break
        aba = achar_aba(nome)
        if aba and aba in inclus:
            sig = [n for n, _ in inclus[aba].most_common(8)]
            pool |= set(sig)
            selecionadas += 1

    if len(pool) < 20:
        print("[AVISO] Pool calculado muito pequeno — usando fallback")
        return sorted(POOL41_FALLBACK)

    resultado = sorted(pool)
    print(f"[OK] Pool recalculado: {len(resultado)} números  {resultado}")
    return resultado


# ─────────────────────── funções auxiliares das técnicas ─────────────────────
def freq(hist, concs, idx, janela=None):
    lo = max(0, idx - janela) if janela else 0
    c = Counter()
    for k in range(lo, idx):
        c.update(hist[concs[k]])
    return c


def espelho(n):
    s = f"{n:02d}"[::-1]
    v = int(s)
    return v if 1 <= v <= 60 and v != n else None


_HAPPY = set()
_EVIL  = set()
PRIMOS = {2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59}
_PERFEITOS = {6, 28}
for _n in range(1, 61):
    _visto, _k = set(), _n
    while _k != 1 and _k not in _visto:
        _visto.add(_k); _k = sum(int(d)**2 for d in str(_k))
    if _k == 1: _HAPPY.add(_n)
    if bin(_n).count("1") % 2 == 0: _EVIL.add(_n)


# ═══════════════════════ NÚCLEO: técnica + projeção no pool ══════════════════

def projetar_no_pool(chute_original, pool_set, rank_pool):
    """
    Garante que os 6 números estejam DENTRO do pool.
    Algoritmo:
      1. Mantém os que já estão no pool.
      2. Para cada número fora do pool, substitui pelo vizinho mais próximo
         dentro do pool (distância mínima), desempate pelo rank de frequência.
      3. Se ainda faltar, completa pelo rank do pool.
    Retorna (chute_final, n_erros, detalhes_substituições)
    """
    pool = list(pool_set)
    pool_ord = sorted(pool_set, key=lambda n: rank_pool.get(n, 999))
    dentro  = [n for n in chute_original if n in pool_set]
    fora    = [n for n in chute_original if n not in pool_set]
    subs    = []

    for n in fora:
        # vizinho mais próximo no pool ainda não usado
        usados = set(dentro)
        candidatos = sorted(
            [p for p in pool if p not in usados],
            key=lambda p: (abs(p - n), rank_pool.get(p, 999))
        )
        if candidatos:
            sub = candidatos[0]
            dentro.append(sub)
            subs.append((n, sub, abs(sub - n)))

    # completa se faltar
    usados = set(dentro)
    for n in pool_ord:
        if len(dentro) >= 6:
            break
        if n not in usados:
            dentro.append(n)

    return sorted(dentro[:6]), len(fora), subs


# ─────────────────────── as 16 técnicas (lógica original) ────────────────────

def t_vizinhanca(hist, concs, idx):
    f = freq(hist, concs, idx)
    ult = hist[concs[idx - 1]]
    viz = {v for n in ult for v in (n-1, n+1) if 1 <= v <= 60}
    return sorted(viz, key=lambda n: -f.get(n, 0))[:6] or \
           [n for n, _ in f.most_common(6)]

def t_quentes(hist, concs, idx):
    f = freq(hist, concs, idx, JANELA_FREQ)
    return [n for n, _ in f.most_common(6)]

def t_ondulacao(hist, concs, idx):
    amp = np.zeros(61)
    for k in range(max(0, idx-40), idx):
        idade = idx - k
        for n in hist[concs[k]]:
            for m in range(1, 61):
                amp[m] += math.cos(0.55*(m-n)) / (1 + 0.25*idade)
    return sorted(int(i) for i in np.argsort(amp[1:])[::-1][:6]+1)

def t_osciladores(hist, concs, idx):
    e = np.zeros(61)
    for k in range(max(0, idx-90), idx):
        e *= 0.93
        for n in hist[concs[k]]:
            e[n] += 1.0
    alvo = np.median(e[1:])
    return sorted(sorted(range(1,61), key=lambda n: abs(e[n]-alvo))[:6])

def t_molas(hist, concs, idx):
    f = freq(hist, concs, idx, 60)
    ult = hist[concs[idx-1]]
    tensao = {}
    for n in range(1, 61):
        vs = [f.get(v, 0) for v in (n-2,n-1,n+1,n+2) if 1 <= v <= 60]
        tensao[n] = (np.mean(vs) if vs else 0) - f.get(n, 0)
    cand = sorted(range(1,61), key=lambda n: -tensao[n])[:12]
    return sorted(sorted(cand, key=lambda n: min(abs(n-u) for u in ult))[:6])

def t_particula(hist, concs, idx):
    drifts = []
    for k in range(max(1, idx-30), idx):
        a, b = hist[concs[k-1]], hist[concs[k]]
        for x in a:
            drifts.append(min(b, key=lambda y: abs(y-x)) - x)
    d = int(round(np.median(drifts))) if drifts else 0
    ult = hist[concs[idx-1]]
    return sorted(set(max(1, min(60, n+d)) for n in ult))[:6]

def t_geometria_m(hist, concs, idx):
    ult = hist[concs[idx-1]]
    f = freq(hist, concs, idx)
    melhor, mM = None, -1
    for M in range(2, 30):
        proj = {((n*M) % 60)+1 for n in ult}
        score = sum(f.get(p, 0) for p in proj)
        if score > mM:
            mM, melhor = score, proj
    return sorted(sorted(melhor, key=lambda n: -f.get(n, 0))[:6])

def t_caos_modular(hist, concs, idx):
    f = freq(hist, concs, idx, JANELA_FREQ)
    quentes = [n for n, _ in f.most_common(8)]
    orb = {((7*q) % 60)+1 for q in quentes[:4]}
    cand = list(dict.fromkeys(quentes[:3] + sorted(orb)))
    return sorted(cand[:6])

def t_massas(hist, concs, idx):
    f = freq(hist, concs, idx, 50)
    zonas = [sum(f.get(n,0) for n in range(z*15+1, z*15+16)) for z in range(4)]
    zfria = int(np.argmin(zonas))
    ult = hist[concs[idx-1]]
    viz = {v for n in ult for v in (n-1, n, n+1) if 1 <= v <= 60}
    return sorted(sorted(viz, key=lambda n: (0 if (n-1)//15==zfria else 1,
                                              -f.get(n,0)))[:6])

def t_pendulo_quente(hist, concs, idx):
    f = freq(hist, concs, idx, JANELA_FREQ)
    rank = [n for n, _ in f.most_common(10)]
    ult = hist[concs[idx-1]]
    viz = sorted({v for n in ult for v in (n-1,n+1) if 1<=v<=60},
                 key=lambda n: -f.get(n,0))
    cand = rank[:4] + [v for v in viz if v not in rank[:4]][:2]
    return sorted(cand[:6])

def t_ancora_temporal(hist, concs, idx):
    fase = idx % 8
    f_fase = Counter()
    for k in range(max(0, idx-240), idx):
        if k % 8 == fase:
            f_fase.update(hist[concs[k]])
    fr = freq(hist, concs, idx)
    cand = [n for n, _ in f_fase.most_common(6)]
    if len(cand) < 6:
        for n, _ in fr.most_common(20):
            if n not in cand: cand.append(n)
            if len(cand) >= 6: break
    return sorted(cand[:6])

def t_espelho(hist, concs, idx):
    f = freq(hist, concs, idx, 60)
    ult = hist[concs[idx-1]]
    cand = []
    for n in ult:
        e = espelho(n)
        if e: cand.append(e)
    for n, _ in f.most_common(12):
        e = espelho(n)
        if e and e not in cand: cand.append(e)
    fr_cand = sorted(cand, key=lambda n: -f.get(n,0))[:6]
    if len(fr_cand) < 6:
        for n, _ in f.most_common(20):
            if n not in fr_cand: fr_cand.append(n)
            if len(fr_cand) >= 6: break
    return sorted(fr_cand[:6])

def t_evil_odious(hist, concs, idx):
    f = freq(hist, concs, idx, 90)
    lo = max(0, idx-90)
    tot = ev = 0
    for k in range(lo, idx):
        for n in hist[concs[k]]:
            tot += 1; ev += (n in _EVIL)
    alvo_evil = round(6*(ev/tot)) if tot else 3
    quentes = [n for n, _ in f.most_common(30)]
    evens = [n for n in quentes if n in _EVIL][:alvo_evil]
    odds  = [n for n in quentes if n not in _EVIL][:6-len(evens)]
    cand = evens + odds
    if len(cand) < 6:
        for n in quentes:
            if n not in cand: cand.append(n)
            if len(cand) >= 6: break
    return sorted(cand[:6])

def t_classes_felizes(hist, concs, idx):
    f = freq(hist, concs, idx, JANELA_FREQ)
    lo = max(0, idx-JANELA_FREQ)
    cont = {"happy":0,"primo":0,"perf":0,"tot":0}
    for k in range(lo, idx):
        for n in hist[concs[k]]:
            cont["tot"] += 1
            cont["happy"] += (n in _HAPPY)
            cont["primo"] += (n in PRIMOS)
            cont["perf"]  += (n in _PERFEITOS)
    exp = {"happy":len(_HAPPY)/60,"primo":len(PRIMOS)/60,"perf":2/60}
    bonus = {cl: max(0.0,(cont[cl]/max(cont["tot"],1)-exp[cl])/exp[cl])
             for cl in ("happy","primo","perf")}
    def score(n):
        s = f.get(n,0)
        if n in _HAPPY: s *= (1+bonus["happy"])
        if n in PRIMOS: s *= (1+bonus["primo"])
        if n in _PERFEITOS: s *= (1+bonus["perf"])
        return s
    return sorted(sorted(range(1,61), key=lambda n: -score(n))[:6])

def t_laplaciano(hist, concs, idx):
    f = freq(hist, concs, idx, 80)
    campo = np.zeros((6,10))
    for n in range(1,61):
        campo[(n-1)//10, (n-1)%10] = f.get(n,0)
    lap = np.zeros_like(campo)
    for r in range(6):
        for c in range(10):
            viz = [campo[r+dr,c+dc]
                   for dr,dc in ((-1,0),(1,0),(0,-1),(0,1))
                   if 0<=r+dr<6 and 0<=c+dc<10]
            lap[r,c] = (np.mean(viz) if viz else 0) - campo[r,c]
    return sorted(sorted(range(1,61),
                         key=lambda n: -lap[(n-1)//10,(n-1)%10])[:6])

def t_gradiente_campo(hist, concs, idx):
    f = freq(hist, concs, idx, 60)
    ult = hist[concs[idx-1]]
    dest = []
    for n in ult:
        r,c = (n-1)//10, (n-1)%10
        melhor,mv = n, f.get(n,0)
        for dr,dc in ((-1,0),(1,0),(0,-1),(0,1),(-1,-1),(1,1),(-1,1),(1,-1)):
            rr,cc = r+dr, c+dc
            if 0<=rr<6 and 0<=cc<10:
                m = rr*10+cc+1
                if f.get(m,0) > mv:
                    melhor,mv = m,f.get(m,0)
        if melhor not in dest:
            dest.append(melhor)
    if len(dest) < 6:
        for n,_ in f.most_common(20):
            if n not in dest: dest.append(n)
            if len(dest) >= 6: break
    return sorted(dest[:6])


TECNICAS = [
    ("Vizinhanca",        t_vizinhanca),
    ("Quentes",           t_quentes),
    ("Ondulacao",         t_ondulacao),
    ("Osciladores",       t_osciladores),
    ("Molas_Geometrica",  t_molas),
    ("Particula",         t_particula),
    ("Geometria_M",       t_geometria_m),
    ("Caos_Modular",      t_caos_modular),
    ("Massas_ZonaFria",   t_massas),
    ("Pendulo_Quente",    t_pendulo_quente),
    ("Ancora_Temporal",   t_ancora_temporal),
    ("ESPELHO",           t_espelho),
    ("EVIL_ODIOUS",       t_evil_odious),
    ("CLASSES_FELIZES",   t_classes_felizes),
    ("LAPLACIANO",        t_laplaciano),
    ("GRADIENTE_CAMPO",   t_gradiente_campo),
]


# ═══════════════════════════ MOTOR DA FÁBRICA ═════════════════════════════════

def rodar_fabrica(reais, pool):
    pool_set = set(pool)
    concs    = sorted(reais.keys())
    hist     = reais            # concurso -> frozenset

    # pesos adaptativos por técnica
    pesos = {nome: PESO_INICIAL for nome, _ in TECNICAS}

    # acumuladores para saída
    log_chutes  = []   # (concurso, tecnica, chute_orig, chute_foc, n_erros, acertos_orig, acertos_foc)
    log_erros   = []   # (concurso, tecnica, numero_errado, substituto, distancia)
    log_pesos   = []   # (concurso, {tecnica: peso})
    acum        = {nome: {"n":0,"soma_orig":0,"soma_foc":0,"erros":0,"ge3_foc":0}
                   for nome,_ in TECNICAS}

    print(f"\n{'='*65}")
    print(f"  FÁBRICA POOL-41  |  {len(pool)} números  |  {len(TECNICAS)} técnicas")
    print(f"  Backtest walk-forward: c{concs[0]} .. c{concs[-1]}")
    print(f"{'='*65}")

    for i, c in enumerate(concs):
        if i < WARMUP:
            continue
        real = reais[c]

        # rank de frequência do pool até i-1 (usado para escolha do substituto)
        f_total = freq(hist, concs, i, JANELA_FREQ)
        rank_pool = {n: pos for pos, n in
                     enumerate(sorted(pool, key=lambda n: -f_total.get(n,0)))}

        snap_pesos = {}
        for nome, fn in TECNICAS:
            # 1. executa a técnica original (60 números)
            try:
                chute_orig = list(fn(hist, concs, i))
            except Exception as e:
                chute_orig = sorted(list(pool_set))[:6]  # fallback seguro

            # garante 6 números válidos 1..60
            chute_orig = [x for x in chute_orig if 1 <= x <= 60][:6]
            while len(chute_orig) < 6:
                for n in pool:
                    if n not in chute_orig: chute_orig.append(n)
                    if len(chute_orig) == 6: break

            # 2. projeta no pool → detecta e corrige erros automaticamente
            chute_foc, n_erros, subs = projetar_no_pool(
                chute_orig, pool_set, rank_pool
            )

            # 3. mede acertos
            real_set    = set(real)
            ac_orig     = len(set(chute_orig) & real_set)
            ac_foc      = len(set(chute_foc)  & real_set)

            # 4. APRENDIZADO — fábrica de erro
            # n_erros é 0..6 (quantos dos 6 números originais saíram do pool)
            # taxa_erro = n_erros / 6  → penalidade proporcional
            # bônus/malus só afeta quando há sinal real de acerto
            p = pesos[nome]
            taxa_erro = n_erros / 6.0          # 0.0 (perfeito) a 1.0 (todos errados)
            delta_foc = ac_foc - 0.6           # quanto acima/abaixo do acaso no pool
            # peso cresce com acerto e encolhe com erros de pool
            ajuste = (delta_foc * TAXA_APRENDIZADO) - (taxa_erro * TAXA_APRENDIZADO * 0.5)
            pesos[nome] = max(PESO_MINIMO, min(PESO_MAXIMO, p + ajuste))

            snap_pesos[nome] = round(pesos[nome], 4)

            # 5. acumula estatísticas
            st = acum[nome]
            st["n"]        += 1
            st["soma_orig"] += ac_orig
            st["soma_foc"]  += ac_foc
            st["erros"]     += n_erros
            if ac_foc >= 3:
                st["ge3_foc"] += 1

            # 6. logs
            log_chutes.append({
                "concurso": c,
                "tecnica":  nome,
                "chute_orig": " ".join(f"{x:02d}" for x in sorted(chute_orig)),
                "chute_foc":  " ".join(f"{x:02d}" for x in chute_foc),
                "n_erros_pool": n_erros,
                "ac_orig":  ac_orig,
                "ac_foc":   ac_foc,
                "peso_atual": round(pesos[nome], 4),
            })
            for n_err, sub, dist in subs:
                log_erros.append({
                    "concurso": c,
                    "tecnica":  nome,
                    "numero_errado": n_err,
                    "substituto":    sub,
                    "distancia":     dist,
                })

        log_pesos.append({"concurso": c, **snap_pesos})

        if i % 200 == 0:
            melhor = max(pesos, key=pesos.get)
            print(f"  c{c:5d}  melhor_peso: {melhor} ({pesos[melhor]:.3f})")

    return log_chutes, log_erros, log_pesos, acum, pesos


# ══════════════════════════ CHUTE DO PRÓXIMO ══════════════════════════════════

def chute_proximo(reais, pool, pesos):
    """Gera o chute focado de cada técnica para o próximo concurso,
    com consenso ponderado pelo peso atual."""
    pool_set = set(pool)
    concs    = sorted(reais.keys())
    hist     = reais
    idx      = len(concs)        # posição = após o último

    f_total  = freq(hist, concs, idx, JANELA_FREQ)
    rank_pool = {n: pos for pos, n in
                 enumerate(sorted(pool, key=lambda n: -f_total.get(n,0)))}

    chutes_prox = []
    votos = Counter()

    for nome, fn in TECNICAS:
        try:
            chute_orig = list(fn(hist, concs, idx))
        except Exception:
            chute_orig = sorted(list(pool_set))[:6]
        chute_orig = [x for x in chute_orig if 1 <= x <= 60][:6]
        while len(chute_orig) < 6:
            for n in pool:
                if n not in chute_orig: chute_orig.append(n)
                if len(chute_orig) == 6: break
        chute_foc, n_erros, _ = projetar_no_pool(chute_orig, pool_set, rank_pool)
        chutes_prox.append((nome, pesos.get(nome, 1.0), chute_foc, n_erros))
        # voto ponderado pelo peso
        for n in chute_foc:
            votos[n] += pesos.get(nome, 1.0)

    # consenso: top-6 mais votados (ponderados)
    consenso = [n for n, _ in votos.most_common(6)]
    consenso_sorted = sorted(consenso)
    return chutes_prox, consenso_sorted, votos


# ═══════════════════════════ ESCRITA XLSX ════════════════════════════════════

def escrever_xlsx(pool, log_chutes, log_erros, log_pesos, acum, pesos,
                  chutes_prox, consenso, votos, reais):
    wb = openpyxl.Workbook()
    HFONT  = Font(bold=True, color="FFFFFF")
    HFILL  = PatternFill("solid", fgColor="1A3A5C")
    OKFILL = PatternFill("solid", fgColor="D4EDDA")
    BADFILL= PatternFill("solid", fgColor="F8D7DA")
    GOLDFILL=PatternFill("solid", fgColor="FFD700")
    ALT    = PatternFill("solid", fgColor="EEF2F7")

    def cabecalho(ws, cols):
        ws.append(cols)
        for cell in ws[1]:
            cell.font = HFONT
            cell.fill = HFILL
            cell.alignment = Alignment(horizontal="center")

    # ── ABA: RANKING_ATUAL ───────────────────────────────────────────────────
    ws_rank = wb.active
    ws_rank.title = "RANKING_ATUAL"
    cabecalho(ws_rank, ["pos","tecnica","peso_atual","media_foc/6",
                         "media_orig/6","delta_foc","erros_pool_total",
                         "P(>=3)_%","n_backt","chute_proximo"])
    ranking_ord = sorted(
        [(nome, pesos.get(nome,1.0), acum[nome]) for nome,_ in TECNICAS],
        key=lambda x: -x[1]
    )
    for pos, (nome, peso, st) in enumerate(ranking_ord, 1):
        n  = st["n"]
        mf = round(st["soma_foc"]/n, 3) if n else 0
        mo = round(st["soma_orig"]/n, 3) if n else 0
        d  = round(mf - mo, 3)
        pg = round(100*st["ge3_foc"]/n, 1) if n else 0
        # chute do próximo
        ch = next((c for nm,p,c,_ in chutes_prox if nm==nome), [])
        ch_str = " ".join(f"{x:02d}" for x in ch)
        row = [pos, nome, round(peso,3), mf, mo, d, st["erros"], pg, n, ch_str]
        ws_rank.append(row)
        r = ws_rank.max_row
        ws_rank.cell(r,3).fill = OKFILL if peso > 1.0 else (BADFILL if peso < 0.8 else ALT)
        ws_rank.cell(r,6).fill = OKFILL if d > 0 else (BADFILL if d < -0.05 else ALT)
        if pos % 2 == 0:
            for col in range(1,11):
                if ws_rank.cell(r,col).fill.fgColor.rgb == "00000000":
                    ws_rank.cell(r,col).fill = ALT

    # linha consenso
    ws_rank.append([])
    ws_rank.append(["★", "CONSENSO PONDERADO", "", "", "", "", "", "", "",
                    " ".join(f"{x:02d}" for x in consenso)])
    for cell in ws_rank[ws_rank.max_row]:
        cell.font = Font(bold=True)
        cell.fill = GOLDFILL

    widths = [4,24,11,13,13,11,16,10,8,22]
    for i, w in enumerate(widths, 1):
        ws_rank.column_dimensions[
            openpyxl.utils.get_column_letter(i)].width = w

    ws_rank.append([])
    ws_rank.append(["Regra: erro de pool = técnica tentou número fora dos 41 → substituído automaticamente"])
    ws_rank.append(["delta_foc = media_foc - media_orig  → positivo = focar no pool AJUDOU"])
    ws_rank.append([f"Gerado: {datetime.now():%Y-%m-%d %H:%M}  |  Pool: {len(pool)} números  |  "
                    f"Backtest: c{min(r['concurso'] for r in log_chutes) if log_chutes else '?'}"
                    f"..c{max(r['concurso'] for r in log_chutes) if log_chutes else '?'}"])

    # ── ABA: CHUTES_FABRICA ──────────────────────────────────────────────────
    # Histórico COMPLETO de todos os concursos (sem formatação por célula, que
    # deixa lento em 48 mil linhas). Os dados ficam todos aqui.
    ws_ch = wb.create_sheet("CHUTES_FABRICA")
    cabecalho(ws_ch, ["concurso","tecnica","chute_original","chute_focado",
                       "erros_pool","ac_orig","ac_foc","peso"])
    for r in log_chutes:
        ws_ch.append([r["concurso"], r["tecnica"], r["chute_orig"],
                      r["chute_foc"], r["n_erros_pool"],
                      r["ac_orig"], r["ac_foc"], r["peso_atual"]])

    for col, w in zip("ABCDEFGH",[9,22,22,22,10,8,8,9]):
        ws_ch.column_dimensions[col].width = w

    # ── ABA: APRENDIZADO ────────────────────────────────────────────────────
    ws_ap = wb.create_sheet("APRENDIZADO")
    nomes = [n for n,_ in TECNICAS]
    cabecalho(ws_ap, ["concurso"] + nomes)
    for snap in log_pesos[::5]:   # amostra 1 a cada 5 para não explodir o arquivo
        ws_ap.append([snap["concurso"]] + [round(snap.get(n, 1.0),3) for n in nomes])

    ws_ap.column_dimensions["A"].width = 10
    for i in range(2, len(nomes)+2):
        ws_ap.column_dimensions[openpyxl.utils.get_column_letter(i)].width = 11

    # ── ABA: ERROS_LOG ──────────────────────────────────────────────────────
    ws_er = wb.create_sheet("ERROS_LOG")
    cabecalho(ws_er, ["concurso","tecnica","numero_errado","substituto","distancia"])
    for r in log_erros:
        ws_er.append([r["concurso"], r["tecnica"],
                      r["numero_errado"], r["substituto"], r["distancia"]])

    # resumo de erros por técnica
    ws_er.append([])
    ws_er.append(["=== RESUMO DE ERROS POR TÉCNICA ==="])
    err_cnt = Counter(r["tecnica"] for r in log_erros)
    for nome, cnt in err_cnt.most_common():
        ws_er.append(["", nome, cnt, "erros de pool no backtest total"])

    for col, w in zip("ABCDE",[9,22,14,12,10]):
        ws_er.column_dimensions[col].width = w

    # ── ABA: POOL41 ─────────────────────────────────────────────────────────
    ws_p = wb.create_sheet("POOL41")
    cabecalho(ws_p, ["numero","frequencia_historica",
                      "votos_ponderados_proximo","em_consenso"])
    # frequências no histórico completo
    f_hist = Counter()
    for v in reais.values():
        f_hist.update(v)
    f_pool = {n: f_hist.get(n,0) for n in pool}
    for n in pool:
        em_cons = "SIM ★" if n in consenso else ""
        ws_p.append([n, f_pool.get(n,0), round(votos.get(n,0),2), em_cons])
        row = ws_p.max_row
        if em_cons:
            for col in range(1,5):
                ws_p.cell(row, col).fill = GOLDFILL

    ws_p.append([])
    ws_p.append([f"Pool de {len(pool)} números | 6 em {len(pool)} = {comb(len(pool),6):,} combinações"])
    ws_p.append([f"vs 6 em 60 = {comb(60,6):,} | redução: {round(100*(1-comb(len(pool),6)/comb(60,6)),1)}%"])
    for col, w in zip("ABCD",[8,20,22,12]):
        ws_p.column_dimensions[col].width = w

    wb.save(SAIDA)
    print(f"\n[OK] Gerado: {SAIDA}")


# ═══════════════════════════════ MAIN ════════════════════════════════════════

def main():
    print(f"\n{'='*65}")
    print("  MEGA — FÁBRICA AUTOMÁTICA POOL-41  (v1)")
    print(f"{'='*65}\n")

    reais = carregar_reais()
    pool  = calcular_pool(reais)

    print(f"\n[POOL] {len(pool)} números: {pool}")
    N = len(pool)
    print(f"[PROB] 6 em {N} = {comb(N,6):,}  (vs 6/60 = {comb(60,6):,}  | "
          f"redução {round(100*(1-comb(N,6)/comb(60,6)),1)}%)")

    log_chutes, log_erros, log_pesos, acum, pesos = rodar_fabrica(reais, pool)

    print(f"\n[BACKTEST] {len(log_chutes)} registros  |  "
          f"{len(log_erros)} erros de pool corrigidos\n")

    print("RANKING FINAL (por peso aprendido):")
    print(f"  {'tecnica':<24} {'peso':>6}  {'media_foc':>9}  {'erros':>6}  {'P(≥3)%':>7}")
    for nome, p in sorted(pesos.items(), key=lambda x: -x[1]):
        st = acum[nome]
        n  = st["n"]
        mf = round(st["soma_foc"]/n, 3) if n else 0
        pg = round(100*st["ge3_foc"]/n, 1) if n else 0
        print(f"  {nome:<24} {p:>6.3f}  {mf:>9}  {st['erros']:>6}  {pg:>7}")

    chutes_prox, consenso, votos = chute_proximo(reais, pool, pesos)

    print(f"\n[PRÓXIMO SORTEIO — CONSENSO PONDERADO]")
    print(f"  {' '.join(f'{x:02d}' for x in consenso)}")
    print(f"\n[POR TÉCNICA]")
    for nome, peso, ch, n_err in sorted(chutes_prox, key=lambda x: -x[1]):
        print(f"  {nome:<24} (peso={peso:.3f}) → "
              f"{' '.join(f'{x:02d}' for x in ch)}"
              + (f"  [{n_err} correc.]" if n_err else ""))

    escrever_xlsx(pool, log_chutes, log_erros, log_pesos, acum, pesos,
                  chutes_prox, consenso, votos, reais)

    # salva o estado de pesos para reuso incremental
    estado = {
        "gerado": datetime.now().isoformat(),
        "ultimo_concurso": max(reais.keys()),
        "pool": pool,
        "pesos": {k: round(v, 4) for k, v in pesos.items()},
        "consenso_proximo": consenso,
    }
    estado_path = os.path.join(RAIZ, "Resultado", "fabrica_pool41_estado.json")
    with open(estado_path, "w", encoding="utf-8") as f:
        json.dump(estado, f, ensure_ascii=False, indent=2, default=_json_safe)
    print(f"[OK] Estado salvo: {estado_path}")
    print(f"\n{'='*65}")


if __name__ == "__main__":
    main()
