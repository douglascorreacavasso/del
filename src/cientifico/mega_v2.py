# -*- coding: utf-8 -*-
"""
MEGA — FÁBRICA POOL-41 v2  (período + funil direcional)
=========================================================
Diferenças da v1:
  - Cada técnica tem SEU período de melhor desempenho identificado no histórico
  - A penalidade/bônus é calculada DENTRO do contexto desse período, não geral
  - O funil é ESPECÍFICO por tipo de técnica (não substituição bruta):
      RANKING      → pula números fora do pool, avança no ranking
      DIRECIONAL   → vai na direção até encontrar o pool
      TRANSFORMACAO→ ajusta o parâmetro (M, multiplicador) até o resultado cair no pool
      ESPELHO      → busca o espelho mais próximo no pool
      ZONA         → usa a zona do pool mais próxima
  - SEM consenso final — cada técnica entrega seu próprio chute independente
  - O peso de cada técnica é calculado por período, não acumulado geral

Execute:  python mega_v2.py
"""

import os, sys, re, json, math
from collections import Counter, defaultdict
from math import comb
from datetime import datetime

try:
    import numpy as np
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
except ImportError:
    print("pip install openpyxl numpy"); sys.exit(1)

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


# ── POOL DE 41 ──────────────────────────────────────────────────────────────
POOL41 = [
    1,2,4,5,7,9,10,11,12,13,14,15,16,17,19,20,21,23,24,25,
    27,28,33,34,35,36,37,39,40,41,43,45,46,49,50,51,53,54,56,58,60
]
POOL_SET = set(POOL41)

# ── PARÂMETROS ───────────────────────────────────────────────────────────────
BLOCO          = 50    # tamanho de cada período em concursos
BLOCO_MIN_N    = 10    # mínimo de concursos num bloco para ser válido
TAXA_BASE      = 0.08  # taxa de aprendizado base por concurso
PESO_INICIAL   = 1.0
PESO_MIN       = 0.10
PESO_MAX       = 3.0
WARMUP         = 30    # concursos iniciais ignorados
JANELA_FREQ    = 120   # janela para frequências

SAIDA = os.path.join(RAIZ, "Resultado", "funis_compressao", "MEGA_V2_FUNIL.xlsx"); os.makedirs(os.path.dirname(SAIDA), exist_ok=True)


# ════════════════════════════════ DADOS ═════════════════════════════════════

def carregar_reais():
    cam = next((os.path.join(RAIZ, p) for p in [
        "dados_sena/historico_mega_sena.xlsx",
        "pre_processados/dados_brutos/historico_mega_sena.xlsx",
    ] if os.path.isfile(os.path.join(RAIZ, p))), None)
    if not cam: print("[ERRO] historico_mega_sena.xlsx não encontrado"); sys.exit(1)

    wb = openpyxl.load_workbook(cam, read_only=True, data_only=True)
    rows = list(wb[wb.sheetnames[0]].iter_rows(values_only=True))

    def seis(v):
        if not isinstance(v, str): return None
        n = {int(x) for x in re.findall(r"\d{1,2}", v) if 1 <= int(x) <= 60}
        return n if len(n) == 6 else None

    ncols = max(len(r) for r in rows[:50])
    best_col, best_n = -1, -1
    for col in range(ncols):
        c = sum(1 for r in rows[1:200] if col < len(r) and seis(r[col]))
        if c > best_n: best_n, best_col = c, col

    reais = {}
    for r in rows[1:]:
        try: c = int(r[0])
        except: continue
        n = seis(r[best_col]) if best_col < len(r) else None
        if n: reais[c] = frozenset(n)
    print(f"[OK] Sorteios reais: {len(reais)}  (c{min(reais)}..c{max(reais)})")
    return reais


# ════════════════════════════ IDENTIFICAÇÃO DE PERÍODOS ═════════════════════

def bloco_de(concurso):
    return ((concurso - 1) // BLOCO) * BLOCO + 1


def mapear_periodos(reais, series_tec):
    """
    Para cada técnica: calcula a média de acertos em cada bloco de 50 concursos.
    Casa os nomes da fábrica com os nomes das abas do CHUTES_POR_TECNICA.
    Retorna um dict: nome_fabrica -> {bloco_inicio: media_acertos}
    """
    # mapa de casamento: nome curto da fábrica -> prefixos possíveis nas abas
    ALIAS = {
        "Vizinhanca":       ["VET_Vizinhos","TEC_Vizinhanca"],
        "Quentes":          ["VET_Frequencia","TEC_Quentes"],
        "Ondulacao":        ["TEC_Ondulacao"],
        "Osciladores":      ["TEC_Osciladores"],
        "Molas_Geometrica": ["TEC_Molas"],
        "Particula":        ["TEC_Particula"],
        "Geometria_M":      ["TEC_Geometria_M"],
        "Caos_Modular":     ["TEC_Caos_Modular"],
        "Massas_ZonaFria":  ["TEC_Massas","VET_Massas"],
        "Pendulo_Quente":   ["TEC_Pendulo_Quente"],
        "Ancora_Temporal":  ["TEC_Ancora"],
        "ESPELHO":          ["TEC_ESPELHO","VET_Espelhos"],
        "EVIL_ODIOUS":      ["TEC_EVIL"],
        "CLASSES_FELIZES":  ["TEC_CLASSES"],
        "LAPLACIANO":       ["TEC_LAPLACIANO"],
        "GRADIENTE_CAMPO":  ["TEC_GRADIENTE"],
    }

    def encontrar_serie(nome_fab):
        candidatos = ALIAS.get(nome_fab, [nome_fab])
        for prefix in candidatos:
            for aba, serie in series_tec.items():
                if aba.startswith(prefix) or prefix in aba or aba == prefix:
                    return serie
        # fallback: qualquer aba que contenha parte do nome
        partes = nome_fab.replace("_"," ").lower().split()
        for aba, serie in series_tec.items():
            if any(p in aba.lower() for p in partes if len(p)>3):
                return serie
        return None

    mapa = {}
    for nome, _, _ in [("Vizinhanca",None,None),("Quentes",None,None),
                        ("Ondulacao",None,None),("Osciladores",None,None),
                        ("Molas_Geometrica",None,None),("Particula",None,None),
                        ("Geometria_M",None,None),("Caos_Modular",None,None),
                        ("Massas_ZonaFria",None,None),("Pendulo_Quente",None,None),
                        ("Ancora_Temporal",None,None),("ESPELHO",None,None),
                        ("EVIL_ODIOUS",None,None),("CLASSES_FELIZES",None,None),
                        ("LAPLACIANO",None,None),("GRADIENTE_CAMPO",None,None)]:
        serie = encontrar_serie(nome)
        if not serie:
            mapa[nome] = {}
            continue
        blocos = defaultdict(lambda: [0, 0])
        for c, chute in serie.items():
            real = reais.get(c)
            if real is None: continue
            b = bloco_de(c)
            blocos[b][0] += len(chute & real)
            blocos[b][1] += 1
        meds = {b: soma/n for b, (soma, n) in blocos.items() if n >= BLOCO_MIN_N}
        mapa[nome] = meds
    return mapa


def periodo_atual_e_peso(tec, concurso_alvo, mapa_periodos):
    """
    Identifica o período (bloco) do concurso_alvo e calcula o peso
    histórico dessa técnica naquele período.

    Lógica do peso de período:
      - pega a média histórica da técnica naquele bloco (ou no bloco anterior se novo)
      - normaliza: média 0.6 (acaso) → peso 1.0; acima → >1.0; abaixo → <1.0
      - usa exponencial: peso = exp(k * (media - 0.6)) onde k controla sensibilidade
    """
    meds = mapa_periodos.get(tec, {})
    bloco_alvo = bloco_de(concurso_alvo)

    # tenta o bloco do concurso; se não há histórico, usa o bloco anterior
    media = None
    for offset in [0, -BLOCO, -2*BLOCO, -3*BLOCO]:
        b = bloco_alvo + offset
        if b in meds:
            media = meds[b]
            break

    if media is None:
        # sem histórico: usa a média geral de todos os períodos
        if meds:
            media = sum(meds.values()) / len(meds)
        else:
            media = 0.6  # acaso

    # peso de período: sensibilidade k=5 (0.7 → peso≈1.65; 0.5 → peso≈0.61)
    k = 5.0
    peso_periodo = math.exp(k * (media - 0.6))
    return (
        bloco_alvo,
        max(PESO_MIN, min(PESO_MAX, round(peso_periodo, 4))),
        round(media, 4)
    )


# ════════════════════════════ FUNÇÕES AUXILIARES ════════════════════════════

def freq(reais, concs, idx, janela=None):
    lo = max(0, idx - janela) if janela else 0
    c = Counter()
    for k in range(lo, idx): c.update(reais[concs[k]])
    return c


def espelho(n):
    s = f"{n:02d}"[::-1]
    v = int(s)
    return v if 1 <= v <= 60 and v != n else None


def _eh_happy(n):
    visto = set()
    while n != 1 and n not in visto:
        visto.add(n)
        n = sum(int(d)**2 for d in str(n))
    return n == 1

_HAPPY   = {n for n in range(1, 61) if _eh_happy(n)}
_EVIL    = {n for n in range(1, 61) if bin(n).count("1") % 2 == 0}
PRIMOS   = {2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59}
_PERFEITOS = {6, 28}


# ════════════════════ FUNÇÕES DE FUNIL POR TIPO ═════════════════════════════

def funil_ranking(candidatos_score, pool_set, n=6):
    """
    RANKING: percorre o ranking de candidatos (ordenado por score desc),
    pula os que estão fora do pool, retorna os N primeiros que estão dentro.
    """
    return sorted([c for c in candidatos_score if c in pool_set][:n])


def funil_direcional(ponto_de_origem, pool_set, pool_list, direcoes=None):
    """
    DIRECIONAL: a partir de um ponto de origem, vai na direção até encontrar
    o número mais próximo dentro do pool. Testa ±1, ±2, ... até achar.
    Se direcoes=[1] vai só pra cima; [-1] só pra baixo; None vai nos dois.
    Retorna o número do pool encontrado (ou o mais próximo absoluto).
    """
    if ponto_de_origem in pool_set:
        return ponto_de_origem
    dirs = direcoes if direcoes else [-1, 1]
    melhor = None
    melhor_dist = 999
    for d in dirs:
        for step in range(1, 30):
            cand = ponto_de_origem + d * step
            if 1 <= cand <= 60 and cand in pool_set:
                if step < melhor_dist:
                    melhor_dist = step
                    melhor = cand
                break
    # fallback: mais próximo absoluto no pool
    if melhor is None:
        melhor = min(pool_list, key=lambda p: abs(p - ponto_de_origem))
    return melhor


def funil_transformacao_geometria(ult, pool_set, pool_list, f):
    """
    Geometria_M: (n*M)%60+1 para M em 2..30.
    Escolhe o M cujo conjunto projetado tem mais elementos NO POOL.
    """
    melhor_proj, melhor_score = None, -1
    for M in range(2, 30):
        proj = {((n * M) % 60) + 1 for n in ult}
        proj_no_pool = {p for p in proj if p in pool_set}
        score = sum(f.get(p, 0) for p in proj_no_pool)
        if len(proj_no_pool) > 0 and score > melhor_score:
            melhor_score, melhor_proj = score, proj_no_pool
    if not melhor_proj:
        return sorted(pool_list, key=lambda n: -f.get(n, 0))[:6]
    result = sorted(melhor_proj, key=lambda n: -f.get(n, 0))
    while len(result) < 6:
        for n in sorted(pool_list, key=lambda n: -f.get(n, 0)):
            if n not in result: result.append(n)
            if len(result) == 6: break
    return sorted(result[:6])


def funil_transformacao_caos(quentes, pool_set, pool_list, f):
    """
    Caos_Modular: (7*q)%60+1. Se resultado fora do pool, tenta multiplicadores
    próximos de 7 (5,6,7,8,9,11,13) até o resultado cair no pool.
    """
    result = set()
    for q in quentes[:4]:
        for mult in [7, 5, 6, 8, 9, 11, 13, 3, 17, 19]:
            cand = ((mult * q) % 60) + 1
            if cand in pool_set:
                result.add(cand)
                break
    # completa com quentes do pool
    for n in quentes:
        if len(result) >= 6: break
        if n in pool_set: result.add(n)
    result = sorted(result)
    while len(result) < 6:
        for n in sorted(pool_list, key=lambda p: -f.get(p, 0)):
            if n not in result: result.append(n)
            if len(result) == 6: break
    return sorted(result[:6])


def funil_espelho(ult, f, pool_set, pool_list):
    """
    ESPELHO: n->inverso dos dígitos. Se espelho não está no pool,
    busca o espelho dos vizinhos (n±1, n±2) ou o número do pool
    com menor distância ao espelho original.
    """
    cand = []
    for n in list(ult) + [nx for nx, _ in f.most_common(12)]:
        e = espelho(n)
        if e and e in pool_set and e not in cand:
            cand.append(e)
        elif e:
            # espelho fora do pool: busca número do pool mais próximo ao espelho
            prox = min((p for p in pool_list if p not in cand),
                       key=lambda p: abs(p - e), default=None)
            if prox and prox not in cand:
                cand.append(prox)
    result = cand[:6]
    while len(result) < 6:
        for n in sorted(pool_list, key=lambda p: -f.get(p, 0)):
            if n not in result: result.append(n)
            if len(result) == 6: break
    return sorted(result[:6])


def funil_zona(reais_hist, concs, idx, pool_set, pool_list, f):
    """
    ZONA: identifica zona fria nos últimos 50 concursos. Se a zona fria
    não tem números no pool, usa a zona do pool com menor contagem histórica.
    """
    f50 = freq(reais_hist, concs, min(idx, len(concs)), 50)
    zonas = [sum(f50.get(n, 0) for n in range(z*15+1, z*15+16)) for z in range(4)]
    # tenta zona mais fria que tenha números no pool
    for zfria in sorted(range(4), key=lambda z: zonas[z]):
        zona_pool = [n for n in pool_list if (n-1)//15 == zfria]
        if zona_pool:
            ult = reais_hist.get(concs[idx-1], set())
            viz = {v for n in ult for v in (n-1, n, n+1) if v in pool_set}
            cand = sorted(viz, key=lambda n: (0 if (n-1)//15==zfria else 1, -f.get(n,0)))
            result = cand[:6]
            while len(result) < 6:
                for n in sorted(pool_list, key=lambda p: -f.get(p, 0)):
                    if n not in result: result.append(n)
                    if len(result) == 6: break
            return sorted(result[:6])
    return sorted(pool_list, key=lambda n: -f.get(n, 0))[:6]


# ════════════════════ 16 TÉCNICAS COM FUNIL ESPECÍFICO ══════════════════════

def tec_vizinhanca(reais, concs, idx, pool_set, pool_list, f):
    ult = reais[concs[idx-1]]
    result = set()
    for n in ult:
        for dir_ in [-1, 1]:
            p = funil_direcional(n + dir_, pool_set, pool_list, direcoes=[dir_])
            if p not in result:
                result.add(p)
    r = sorted(result)
    while len(r) < 6:
        for n in sorted(pool_list, key=lambda p: -f.get(p, 0)):
            if n not in r: r.append(n)
            if len(r) == 6: break
    return sorted(r[:6])


def tec_quentes(reais, concs, idx, pool_set, pool_list, f):
    rank = [n for n, _ in f.most_common(60)]
    return funil_ranking(rank, pool_set, 6)


def tec_ondulacao(reais, concs, idx, pool_set, pool_list, f):
    amp = np.zeros(61)
    for k in range(max(0, idx-40), idx):
        idade = idx - k
        for n in reais[concs[k]]:
            for m in range(1, 61):
                amp[m] += math.cos(0.55*(m-n)) / (1 + 0.25*idade)
    rank = list(np.argsort(amp[1:])[::-1] + 1)
    return funil_ranking(rank, pool_set, 6)


def tec_osciladores(reais, concs, idx, pool_set, pool_list, f):
    e = np.zeros(61)
    for k in range(max(0, idx-90), idx):
        e *= 0.93
        for n in reais[concs[k]]: e[n] += 1.0
    alvo = np.median(e[1:])
    rank = sorted(range(1, 61), key=lambda n: abs(e[n]-alvo))
    return funil_ranking(rank, pool_set, 6)


def tec_molas(reais, concs, idx, pool_set, pool_list, f):
    tensao = {}
    for n in range(1, 61):
        vs = [f.get(v, 0) for v in (n-2,n-1,n+1,n+2) if 1<=v<=60]
        tensao[n] = (np.mean(vs) if vs else 0) - f.get(n, 0)
    # pontos de maior tensão, redirecionados ao pool
    top = sorted(range(1, 61), key=lambda n: -tensao[n])[:12]
    result = set()
    for n in top:
        p = funil_direcional(n, pool_set, pool_list)
        if p not in result: result.add(p)
        if len(result) >= 6: break
    r = sorted(result)
    while len(r) < 6:
        for n in sorted(pool_list, key=lambda p: -f.get(p, 0)):
            if n not in r: r.append(n)
            if len(r) == 6: break
    return sorted(r[:6])


def tec_particula(reais, concs, idx, pool_set, pool_list, f):
    drifts = []
    for k in range(max(1, idx-30), idx):
        a, b = reais[concs[k-1]], reais[concs[k]]
        for x in a:
            drifts.append(min(b, key=lambda y: abs(y-x)) - x)
    d = int(round(np.median(drifts))) if drifts else 0
    ult = reais[concs[idx-1]]
    result = set()
    for n in ult:
        destino = max(1, min(60, n + d))
        # vai na direção do drift até cair no pool
        dir_ = [1 if d >= 0 else -1]
        p = funil_direcional(destino, pool_set, pool_list, direcoes=dir_)
        result.add(p)
    r = sorted(result)
    while len(r) < 6:
        for n in sorted(pool_list, key=lambda p: -f.get(p, 0)):
            if n not in r: r.append(n)
            if len(r) == 6: break
    return sorted(r[:6])


def tec_geometria_m(reais, concs, idx, pool_set, pool_list, f):
    ult = reais[concs[idx-1]]
    return funil_transformacao_geometria(ult, pool_set, pool_list, f)


def tec_caos_modular(reais, concs, idx, pool_set, pool_list, f):
    quentes = [n for n, _ in f.most_common(8)]
    return funil_transformacao_caos(quentes, pool_set, pool_list, f)


def tec_massas_zona(reais, concs, idx, pool_set, pool_list, f):
    return funil_zona(reais, concs, idx, pool_set, pool_list, f)


def tec_pendulo_quente(reais, concs, idx, pool_set, pool_list, f):
    rank_quentes = [n for n, _ in f.most_common(30)]
    ult = reais[concs[idx-1]]
    viz = sorted({v for n in ult for v in (n-1,n+1) if 1<=v<=60},
                 key=lambda n: -f.get(n,0))
    combinado = list(dict.fromkeys(rank_quentes[:6] + viz))
    return funil_ranking(combinado, pool_set, 6)


def tec_ancora_temporal(reais, concs, idx, pool_set, pool_list, f):
    fase = idx % 8
    f_fase = Counter()
    for k in range(max(0, idx-240), idx):
        if k % 8 == fase: f_fase.update(reais[concs[k]])
    rank = [n for n, _ in f_fase.most_common(60)]
    if len(rank) < 6:
        rank += [n for n, _ in f.most_common(60) if n not in rank]
    return funil_ranking(rank, pool_set, 6)


def tec_espelho(reais, concs, idx, pool_set, pool_list, f):
    ult = reais[concs[idx-1]]
    return funil_espelho(ult, f, pool_set, pool_list)


def tec_evil_odious(reais, concs, idx, pool_set, pool_list, f):
    lo = max(0, idx-90)
    tot = ev = 0
    for k in range(lo, idx):
        for n in reais[concs[k]]: tot+=1; ev+=(n in _EVIL)
    alvo_evil = round(6*(ev/tot)) if tot else 3
    quentes = [n for n, _ in f.most_common(60)]
    evil_pool  = [n for n in quentes if n in _EVIL and n in pool_set]
    odios_pool = [n for n in quentes if n not in _EVIL and n in pool_set]
    result = evil_pool[:alvo_evil] + odios_pool[:6-alvo_evil]
    while len(result) < 6:
        for n in quentes:
            if n in pool_set and n not in result: result.append(n)
            if len(result) == 6: break
    return sorted(result[:6])


def tec_classes_felizes(reais, concs, idx, pool_set, pool_list, f):
    lo = max(0, idx-JANELA_FREQ)
    cont = {"happy":0,"primo":0,"perf":0,"tot":0}
    for k in range(lo, idx):
        for n in reais[concs[k]]:
            cont["tot"]+=1; cont["happy"]+=(n in _HAPPY)
            cont["primo"]+=(n in PRIMOS); cont["perf"]+=(n in _PERFEITOS)
    exp = {"happy":len(_HAPPY)/60,"primo":len(PRIMOS)/60,"perf":2/60}
    bonus = {cl: max(0.0,(cont[cl]/max(cont["tot"],1)-exp[cl])/exp[cl])
             for cl in ("happy","primo","perf")}
    def score(n):
        s = f.get(n,0)
        if n in _HAPPY: s *= (1+bonus["happy"])
        if n in PRIMOS: s *= (1+bonus["primo"])
        if n in _PERFEITOS: s *= (1+bonus["perf"])
        return s
    rank = sorted(pool_list, key=lambda n: -score(n))
    return sorted(rank[:6])


def tec_laplaciano(reais, concs, idx, pool_set, pool_list, f):
    campo = np.zeros((6,10))
    for n in range(1,61): campo[(n-1)//10,(n-1)%10] = f.get(n,0)
    lap = np.zeros_like(campo)
    for r in range(6):
        for c in range(10):
            viz = [campo[r+dr,c+dc] for dr,dc in ((-1,0),(1,0),(0,-1),(0,1))
                   if 0<=r+dr<6 and 0<=c+dc<10]
            lap[r,c] = (np.mean(viz) if viz else 0) - campo[r,c]
    rank = sorted(range(1,61), key=lambda n: -lap[(n-1)//10,(n-1)%10])
    return funil_ranking(rank, pool_set, 6)


def tec_gradiente_campo(reais, concs, idx, pool_set, pool_list, f):
    ult = reais[concs[idx-1]]
    result = set()
    for n in ult:
        r,c = (n-1)//10,(n-1)%10
        melhor,mv = n,f.get(n,0)
        for dr,dc in ((-1,0),(1,0),(0,-1),(0,1),(-1,-1),(1,1),(-1,1),(1,-1)):
            rr,cc = r+dr,c+dc
            if 0<=rr<6 and 0<=cc<10:
                m=rr*10+cc+1
                if f.get(m,0)>mv: melhor,mv=m,f.get(m,0)
        # melhor pode estar fora do pool: redireciona
        p = funil_direcional(melhor, pool_set, POOL41)
        if p not in result: result.add(p)
    r = sorted(result)
    while len(r) < 6:
        for n in sorted(POOL41, key=lambda p: -f.get(p,0)):
            if n not in r: r.append(n)
            if len(r) == 6: break
    return sorted(r[:6])


TECNICAS = [
    ("Vizinhanca",       tec_vizinhanca,       "DIRECIONAL"),
    ("Quentes",          tec_quentes,          "RANKING"),
    ("Ondulacao",        tec_ondulacao,        "RANKING"),
    ("Osciladores",      tec_osciladores,      "RANKING"),
    ("Molas_Geometrica", tec_molas,            "DIRECIONAL"),
    ("Particula",        tec_particula,        "DIRECIONAL"),
    ("Geometria_M",      tec_geometria_m,      "TRANSFORMACAO"),
    ("Caos_Modular",     tec_caos_modular,     "TRANSFORMACAO"),
    ("Massas_ZonaFria",  tec_massas_zona,      "ZONA"),
    ("Pendulo_Quente",   tec_pendulo_quente,   "RANKING"),
    ("Ancora_Temporal",  tec_ancora_temporal,  "RANKING"),
    ("ESPELHO",          tec_espelho,          "ESPELHO"),
    ("EVIL_ODIOUS",      tec_evil_odious,      "RANKING"),
    ("CLASSES_FELIZES",  tec_classes_felizes,  "RANKING"),
    ("LAPLACIANO",       tec_laplaciano,       "RANKING"),
    ("GRADIENTE_CAMPO",  tec_gradiente_campo,  "DIRECIONAL"),
]


# ════════════════════ MOTOR: backtest por período ════════════════════════════

def rodar(reais, mapa_periodos):
    concs = sorted(reais.keys())
    # resultado por tecnica
    resultado = {nome: {
        "chutes": [],           # (concurso, chute_foc, ac, peso_periodo, bloco)
        "por_bloco": defaultdict(lambda: [0,0]),  # bloco -> [soma_ac, n]
        "tipo": tipo,
    } for nome, _, tipo in TECNICAS}

    print(f"\n{'='*60}")
    print(f"  FÁBRICA v2 — {len(POOL41)} números | {len(TECNICAS)} técnicas")
    print(f"  Backtest c{concs[0]}..c{concs[-1]}")
    print(f"{'='*60}\n")

    for i, c in enumerate(concs):
        if i < WARMUP: continue
        real = reais[c]
        bloco = bloco_de(c)
        f = freq(reais, concs, i, JANELA_FREQ)

        for nome, fn, tipo in TECNICAS:
            try:
                chute = fn(reais, concs, i, POOL_SET, POOL41, f)
            except Exception as e:
                chute = sorted(POOL41, key=lambda n: -f.get(n,0))[:6]

            # garante 6 dentro do pool
            chute = [x for x in chute if x in POOL_SET][:6]
            while len(chute) < 6:
                for n in sorted(POOL41, key=lambda p: -f.get(p,0)):
                    if n not in chute: chute.append(n)
                    if len(chute) == 6: break
            chute = sorted(chute)

            ac = len(set(chute) & set(real))
            _, peso_periodo, media_periodo = periodo_atual_e_peso(
                nome, c, mapa_periodos
            )

            resultado[nome]["chutes"].append({
                "concurso": c,
                "bloco": bloco,
                "chute": chute,
                "acertos": ac,
                "peso_periodo": peso_periodo,
                "media_periodo": media_periodo,
            })
            resultado[nome]["por_bloco"][bloco][0] += ac
            resultado[nome]["por_bloco"][bloco][1] += 1

        if i % 500 == 0:
            print(f"  c{c}...")

    return resultado


# ════════════════════ CHUTE DO PRÓXIMO CONCURSO ══════════════════════════════

def chutes_proximo(reais, mapa_periodos):
    concs = sorted(reais.keys())
    idx = len(concs)
    proximo_concurso = concs[-1] + 1
    f = freq(reais, concs, idx, JANELA_FREQ)
    out = []
    for nome, fn, tipo in TECNICAS:
        try:
            chute = fn(reais, concs, idx, POOL_SET, POOL41, f)
        except Exception:
            chute = sorted(POOL41, key=lambda n: -f.get(n,0))[:6]
        chute = [x for x in chute if x in POOL_SET][:6]
        while len(chute) < 6:
            for n in sorted(POOL41, key=lambda p: -f.get(p,0)):
                if n not in chute: chute.append(n)
                if len(chute) == 6: break
        _, peso, media = periodo_atual_e_peso(nome, proximo_concurso, mapa_periodos)
        out.append({"nome": nome, "tipo": tipo, "chute": sorted(chute),
                    "peso_periodo": peso, "media_periodo": media})
    return out, proximo_concurso


# ════════════════════ ESCRITA XLSX ═══════════════════════════════════════════

def escrever(resultado, proximo_data, proximo_concurso, reais):
    wb = openpyxl.Workbook()
    HF = Font(bold=True, color="FFFFFF")
    HFILL = PatternFill("solid", fgColor="1A3A5C")
    OKF   = PatternFill("solid", fgColor="D4EDDA")
    BADF  = PatternFill("solid", fgColor="F8D7DA")
    GOLDF = PatternFill("solid", fgColor="FFE066")
    ALTF  = PatternFill("solid", fgColor="EEF2F7")

    def cab(ws, cols):
        ws.append(cols)
        for cell in ws[1]:
            cell.font = HF; cell.fill = HFILL
            cell.alignment = Alignment(horizontal="center")

    # ── ABA PRINCIPAL: CHUTES_PROXIMO ────────────────────────────────────
    ws = wb.active; ws.title = "CHUTES_PROXIMO"
    cab(ws, ["pos","tecnica","tipo_funil","peso_periodo","media_periodo",
             "d1","d2","d3","d4","d5","d6","observacao"])

    # ordena pelo peso de período (melhor período atual primeiro)
    prox_ord = sorted(proximo_data, key=lambda x: -x["peso_periodo"])
    for pos, p in enumerate(prox_ord, 1):
        obs = ("▲ PERÍODO FORTE" if p["media_periodo"] >= 0.70
               else ("▼ período fraco" if p["media_periodo"] <= 0.52 else "período normal"))
        row = [pos, p["nome"], p["tipo"], round(p["peso_periodo"],3),
               round(p["media_periodo"],3)] + p["chute"] + [obs]
        ws.append(row)
        r = ws.max_row
        if p["media_periodo"] >= 0.70:
            for col in range(1,13): ws.cell(r,col).fill = OKF
        elif p["media_periodo"] <= 0.52:
            for col in range(1,13): ws.cell(r,col).fill = BADF

    ws.append([])
    ws.append(["Concurso alvo:", proximo_concurso,
                "Pool de 41 números — cada técnica com seu funil específico"])
    ws.append(["NÃO há consenso final — cada técnica é uma opinião independente"])
    ws.append(["Peso de período: exp(5*(media_período - 0.6)); acaso=1.0, 0.70→1.65, 0.50→0.61"])
    for col,w in zip("ABCDE",[4,22,14,12,14]): ws.column_dimensions[col].width=w
    for col in "FGHIJK": ws.column_dimensions[col].width=5
    ws.column_dimensions["L"].width=22

    # ── ABA: BACKTEST_RESUMO ─────────────────────────────────────────────
    ws2 = wb.create_sheet("BACKTEST_RESUMO")
    cab(ws2, ["tecnica","tipo","media_geral_foc","melhor_periodo",
              "melhor_media","pior_periodo","pior_media","n_total"])
    for nome, _, tipo in TECNICAS:
        info = resultado[nome]
        pb = info["por_bloco"]
        if not pb: continue
        meds = {b: s/n for b,(s,n) in pb.items() if n>=10}
        if not meds: continue
        mg = round(sum(s for s,n in pb.values()) / max(sum(n for s,n in pb.values()),1), 3)
        melhor_b = max(meds, key=meds.get)
        pior_b   = min(meds, key=meds.get)
        ws2.append([nome, tipo, mg,
                    f"c{melhor_b}-{melhor_b+49}", round(meds[melhor_b],3),
                    f"c{pior_b}-{pior_b+49}", round(meds[pior_b],3),
                    sum(n for s,n in pb.values())])
        r = ws2.max_row
        ws2.cell(r,3).fill = OKF if mg>0.65 else (BADF if mg<0.58 else ALTF)
        ws2.cell(r,5).fill = OKF if meds[melhor_b]>=0.70 else ALTF
    for col,w in zip("ABCDEFGH",[22,14,14,16,12,16,12,8]):
        ws2.column_dimensions[col].width=w

    # ── ABA: PERIODOS_POR_TECNICA ────────────────────────────────────────
    ws3 = wb.create_sheet("PERIODOS_POR_TECNICA")
    cab(ws3, ["tecnica","bloco_inicio","bloco_fim","media_acertos","n","classificacao"])
    for nome, _, _ in TECNICAS:
        info = resultado[nome]
        for b,(soma,n) in sorted(info["por_bloco"].items()):
            if n < 10: continue
            m = round(soma/n, 3)
            cls = ("FORTE ▲" if m>=0.70 else ("fraco ▼" if m<=0.52 else "normal"))
            ws3.append([nome, b, b+BLOCO-1, m, n, cls])
            r = ws3.max_row
            if m>=0.70: ws3.cell(r,4).fill=OKF; ws3.cell(r,6).fill=OKF
            elif m<=0.52: ws3.cell(r,4).fill=BADF; ws3.cell(r,6).fill=BADF
    for col,w in zip("ABCDEF",[22,12,10,12,6,12]):
        ws3.column_dimensions[col].width=w

    # ── ABA: POOL41 ──────────────────────────────────────────────────────
    ws4 = wb.create_sheet("POOL41")
    cab(ws4, ["numero","freq_historica","n_tecnicas_que_chutam"])
    from collections import Counter as Cnt
    fh = Cnt()
    for v in reais.values(): fh.update(v)
    votos = Cnt()
    for p in proximo_data:
        for n in p["chute"]: votos[n]+=1
    for n in POOL41:
        ws4.append([n, fh.get(n,0), votos.get(n,0)])
        if votos.get(n,0)>=8:
            for col in range(1,4): ws4.cell(ws4.max_row,col).fill=GOLDF
    ws4.append([])
    ws4.append([f"Pool: {len(POOL41)} números | 6 em {len(POOL41)} = {comb(len(POOL41),6):,}"])

    wb.save(SAIDA)
    print(f"\n[OK] Gerado: {SAIDA}")


# ════════════════════════════════ MAIN ══════════════════════════════════════

def main():
    print(f"\n{'='*60}")
    print("  MEGA — FÁBRICA POOL-41 v2")
    print(f"  Pool de {len(POOL41)} números | {len(TECNICAS)} técnicas com funil próprio")
    print(f"{'='*60}\n")

    reais = carregar_reais()

    # séries históricas para mapear períodos (usa o CHUTES_POR_TECNICA)
    cam_tec = os.path.join(RAIZ, "Resultado", "CHUTES_POR_TECNICA.xlsx")
    series_tec = {}
    if os.path.isfile(cam_tec):
        wb2 = openpyxl.load_workbook(cam_tec, read_only=True, data_only=True)
        for aba in wb2.sheetnames:
            if aba in {"RESUMO","META_ANALISE"}: continue
            rows = list(wb2[aba].iter_rows(values_only=True))
            if not rows: continue
            h = [str(c).strip().lower() if c is not None else "" for c in rows[0]]
            if "n1" not in h or "concurso" not in h: continue
            ci = h.index("concurso")
            cols = [h.index(f"n{k}") for k in range(1,7)]
            d = {}
            for r in rows[1:]:
                try:
                    c = int(r[ci]); s = frozenset(int(r[j]) for j in cols)
                    if len(s)==6 and all(1<=x<=60 for x in s): d[c]=s
                except: pass
            if d: series_tec[aba]=d
        print(f"[OK] Séries históricas: {len(series_tec)} técnicas")

    mapa_periodos = mapear_periodos(reais, series_tec)
    print(f"[OK] Períodos mapeados: {len(mapa_periodos)} técnicas\n")

    resultado = rodar(reais, mapa_periodos)

    # resumo no terminal
    print("\nRESUMO BACKTEST:")
    print(f"  {'tecnica':<24} {'media_geral':>11}  {'melhor_período':>16}  {'tipo_funil'}")
    for nome, _, tipo in TECNICAS:
        info = resultado[nome]
        pb = info["por_bloco"]
        if not pb: continue
        meds = {b: s/n for b,(s,n) in pb.items() if n>=10}
        if not meds: continue
        mg = sum(s for s,n in pb.values()) / max(sum(n for s,n in pb.values()),1)
        melhor_b = max(meds, key=meds.get)
        print(f"  {nome:<24} {round(mg,3):>11}  c{melhor_b}-{melhor_b+49} ({round(meds[melhor_b],3)})  {tipo}")

    proximo_data, proximo_concurso = chutes_proximo(reais, mapa_periodos)

    print(f"\nCHUTES PARA c{proximo_concurso} (por peso de período, decrescente):")
    print(f"  {'tecnica':<24} {'peso':>6}  {'média_per':>9}  {'chute'}")
    for p in sorted(proximo_data, key=lambda x: -x["peso_periodo"]):
        ch = " ".join(f"{x:02d}" for x in p["chute"])
        flag = "▲" if p["media_periodo"]>=0.70 else ("▼" if p["media_periodo"]<=0.52 else " ")
        print(f"  {p['nome']:<24} {p['peso_periodo']:>6.3f}  {p['media_periodo']:>9.3f} {flag}  {ch}")

    escrever(resultado, proximo_data, proximo_concurso, reais)

    # salva estado
    estado = {
        "gerado": datetime.now().isoformat(),
        "ultimo_concurso": max(reais.keys()),
        "proximo_concurso": proximo_concurso,
        "pool": POOL41,
        "chutes_proximo": [
            {"tecnica": p["nome"], "tipo": p["tipo"],
             "peso_periodo": p["peso_periodo"],
             "media_periodo": p["media_periodo"],
             "chute": p["chute"]}
            for p in sorted(proximo_data, key=lambda x: -x["peso_periodo"])
        ]
    }
    out_json = os.path.join(RAIZ, "Resultado", "fabrica_pool41_v2_estado.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(estado, f, ensure_ascii=False, indent=2, default=_json_safe)
    print(f"[OK] Estado: {out_json}")

    # [CADEIA v2->v3/v4/v5] Salva também o pool_v2_output.json que as versões
    # seguintes consomem. O pool de saída do funil = união dos chutes de todas
    # as técnicas (o conjunto compacto que passa adiante).
    pool_saida = sorted(set(int(n) for p in proximo_data for n in p["chute"]))
    estado_cadeia = {
        "gerado": datetime.now().isoformat(),
        "ultimo_concurso": int(max(reais.keys())),
        "proximo_concurso": int(proximo_concurso),
        "pool": pool_saida,
        "chutes": [
            {"nome": p["nome"], "tipo": p["tipo"],
             "peso_periodo": float(p["peso_periodo"]),
             "media_periodo": float(p["media_periodo"]),
             "chute": [int(x) for x in p["chute"]]}
            for p in sorted(proximo_data, key=lambda x: -x["peso_periodo"])
        ],
    }
    cam_cadeia = os.path.join(RAIZ, "Resultado", "pool_v2_output.json")
    with open(cam_cadeia, "w", encoding="utf-8") as f:
        json.dump(estado_cadeia, f, ensure_ascii=False, indent=2, default=_json_safe)
    print(f"[OK] Pool de saída (para v3/v4/v5): {cam_cadeia} — {len(pool_saida)} números")
    print(f"\n{'='*60}\n")


if __name__ == "__main__":
    main()
