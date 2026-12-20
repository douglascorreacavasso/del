# -*- coding: utf-8 -*-
"""
mega_chutes_historicos_universal.py
=====================================
CHUTES HISTORICOS PARA TODAS AS TECNICAS + IA COMPARADORA + ESPELHAMENTO.

O que o Doug pediu: "cada modulo deve gerar um chute para CADA jogo de forma
historica — eu deveria ver na tabela todos os sorteios que ja foram e, para
cada um, cada modulo tentando chutar; e no fim o chute futuro. Depois mais
uma coluna com a IA que comparou todos eles e chuta tambem, historica e
futura."

Este modulo implementa versoes walk-forward de TODAS as tecnicas do sistema
(cada uma so enxerga o passado) e gera, para os ultimos N concursos + o
proximo:

  TECNICAS: vizinhanca, quentes, ondulacao (interferencia), osciladores,
  linguagem geometrica (molas), particula direcional, geometria-M, caos
  modular, massas (zona fria), pendulo quente, planetaria-proxy (ancora
  temporal), e ESPELHO (a descoberta do Doug: 25<->52, 04<->40, 13<->31 —
  numeros que invertem os digitos).

  IA_COMBINADA: compara o desempenho recente (janela 30) de cada tecnica e
  gera o proprio chute por votacao ponderada — tambem historica e futura.

SAIDAS (CHUTES_MEGA_SENA.xlsx + Resultado/RESULTADOS.xlsx):
  aba 'MATRIZ_CHUTES_HISTORICA' — linha = concurso x tecnica: n1..n6,
      acertos, quase, espelhos_acertados. Inclui IA_COMBINADA. E, no topo
      (concurso alvo futuro), o chute de cada tecnica para o PROXIMO.
  aba 'MATRIZ_RESUMO' — media de acertos/quase/espelho por tecnica.
  Resultado/relatorio_matriz_historica.md

Uso:  python src/mega_chutes_historicos_universal.py [--n 120]
"""

import os as _o
_o.chdir(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))))

import os, sys, math, argparse, logging, datetime
from collections import Counter
import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [matriz-hist] %(levelname)s: %(message)s")
log = logging.getLogger("matriz")

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRUTOS = os.path.join(BASE, "pre_processados", "dados_brutos")
RES = os.path.join(BASE, "Resultado")
HIST = os.path.join(BRUTOS, "historico_mega_sena.xlsx")
CHUTES = os.path.join(BRUTOS, "CHUTES_MEGA_SENA.xlsx")
RESULT_X = os.path.join(RES, "RESULTADOS.xlsx")

N_HIST_PADRAO = 120
PRIMOS = {2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59}


def carregar():
    df = pd.read_excel(HIST, engine="openpyxl")
    hist = {}
    for _, r in df.iterrows():
        try:
            c = int(r["Concurso"])
        except Exception:
            continue
        ns = r.get("Números Sorteados", "")
        if isinstance(ns, str):
            nums = sorted({int(t) for t in ns.replace(";", ",").split(",")
                           if t.strip().isdigit() and 1 <= int(t) <= 60})
            if len(nums) == 6:
                hist[c] = nums
    return hist, sorted(hist)


# ------------------------------------------------------------------ helpers
def freq(hist, concs, idx, jan=60):
    f = Counter()
    for k in range(max(0, idx - jan), idx):
        f.update(hist[concs[k]])
    return f


def completa(chute, rank):
    for n in rank:
        if len(chute) >= 6:
            break
        if n not in chute:
            chute.append(n)
    i = 1
    while len(chute) < 6:
        if i not in chute:
            chute.append(i)
        i += 1
    return sorted(chute[:6])


def espelho(n):
    """inverte os digitos: 25->52, 13->31, 4->40, 40->4. None se sair de 1..60."""
    s = f"{n:02d}"[::-1]
    v = int(s)
    return v if 1 <= v <= 60 and v != n else None


# ------------------------------------------------------------------ tecnicas
def t_vizinhanca(hist, concs, idx):
    f = freq(hist, concs, idx)
    ult = hist[concs[idx - 1]]
    viz = {v for n in ult for v in (n - 1, n + 1) if 1 <= v <= 60}
    return completa(sorted(viz, key=lambda n: -f.get(n, 0))[:6],
                    [n for n, _ in f.most_common(20)])


def t_quentes(hist, concs, idx):
    f = freq(hist, concs, idx, 120)
    return sorted([n for n, _ in f.most_common(6)])


def t_ondulacao(hist, concs, idx):
    """interferencia: cada sorteio recente emite onda; picos de superposicao."""
    amp = np.zeros(61)
    for k in range(max(0, idx - 40), idx):
        idade = idx - k
        for n in hist[concs[k]]:
            for m in range(1, 61):
                amp[m] += math.cos(0.55 * (m - n)) / (1 + 0.25 * idade)
    return sorted(np.argsort(amp[1:])[::-1][:6] + 1)


def t_osciladores(hist, concs, idx):
    """60 osciladores: energia sobe quando sai, decai; pega fase de subida."""
    e = np.zeros(61)
    for k in range(max(0, idx - 90), idx):
        e *= 0.93
        for n in hist[concs[k]]:
            e[n] += 1.0
    alvo = np.median(e[1:])
    return sorted(sorted(range(1, 61), key=lambda n: abs(e[n] - alvo))[:6])


def t_molas(hist, concs, idx):
    """linguagem geometrica: molas puxam para a media local dos vizinhos."""
    f = freq(hist, concs, idx, 60)
    ult = hist[concs[idx - 1]]
    tensao = {}
    for n in range(1, 61):
        vs = [f.get(v, 0) for v in (n - 2, n - 1, n + 1, n + 2) if 1 <= v <= 60]
        tensao[n] = (np.mean(vs) if vs else 0) - f.get(n, 0)   # sendo puxado
    cand = sorted(range(1, 61), key=lambda n: -tensao[n])[:12]
    perto_ult = sorted(cand, key=lambda n: min(abs(n - u) for u in ult))
    return completa(perto_ult[:6], [n for n, _ in f.most_common(20)])


def t_particula(hist, concs, idx):
    """particula direcional: drift medio das dezenas entre sorteios."""
    drifts = []
    for k in range(max(1, idx - 30), idx):
        a, b = hist[concs[k - 1]], hist[concs[k]]
        for x in a:
            drifts.append(min(b, key=lambda y: abs(y - x)) - x)
    d = int(round(np.median(drifts))) if drifts else 0
    ult = hist[concs[idx - 1]]
    f = freq(hist, concs, idx)
    chute = [max(1, min(60, n + d)) for n in ult]
    return completa(sorted(set(chute))[:6], [n for n, _ in f.most_common(20)])


def t_geometria_m(hist, concs, idx):
    """geometria-M: f(n)=(n*M)%60 alinhada com o ultimo sorteio; M do melhor fit."""
    ult = hist[concs[idx - 1]]
    f = freq(hist, concs, idx)
    melhor, mM = None, -1
    for M in range(2, 30):
        proj = {((n * M) % 60) + 1 for n in ult}
        score = sum(f.get(p, 0) for p in proj)
        if score > mM:
            mM, melhor = score, proj
    return completa(sorted(melhor, key=lambda n: -f.get(n, 0))[:6],
                    [n for n, _ in f.most_common(20)])


def t_caos_modular(hist, concs, idx):
    f = freq(hist, concs, idx, 120)
    quentes = [n for n, _ in f.most_common(8)]
    orb = {((7 * q) % 60) + 1 for q in quentes[:4]}
    return completa(list(dict.fromkeys(quentes[:3] + sorted(orb)))[:6],
                    [n for n, _ in f.most_common(20)])


def t_massas(hist, concs, idx):
    """zona fria alvo + vizinhanca (proxy da dinamica de massas)."""
    f = freq(hist, concs, idx, 50)
    zonas = [sum(f.get(n, 0) for n in range(z * 15 + 1, z * 15 + 16)) for z in range(4)]
    zfria = int(np.argmin(zonas))
    ult = hist[concs[idx - 1]]
    viz = {v for n in ult for v in (n - 1, n, n + 1) if 1 <= v <= 60}
    cand = sorted(viz, key=lambda n: (0 if (n - 1) // 15 == zfria else 1, -f.get(n, 0)))
    return completa(cand[:6], sorted(range(zfria * 15 + 1, zfria * 15 + 16),
                                     key=lambda n: -f.get(n, 0)))


def t_pendulo_quente(hist, concs, idx):
    f = freq(hist, concs, idx, 120)
    rank = [n for n, _ in f.most_common(10)]
    ult = hist[concs[idx - 1]]
    viz = sorted({v for n in ult for v in (n - 1, n + 1) if 1 <= v <= 60},
                 key=lambda n: -f.get(n, 0))
    return completa(rank[:4] + [v for v in viz if v not in rank[:4]][:2], rank)


def t_ancora_temporal(hist, concs, idx):
    """proxy planetaria: ancora ciclica por dia-do-ciclo (mod 8) + quentes do mesmo ciclo."""
    fase = idx % 8
    f = Counter()
    for k in range(max(0, idx - 240), idx):
        if k % 8 == fase:
            f.update(hist[concs[k]])
    fr = freq(hist, concs, idx)
    return completa([n for n, _ in f.most_common(6)], [n for n, _ in fr.most_common(20)])


def t_espelho(hist, concs, idx):
    """A DESCOBERTA DO DOUG: espelhos (25<->52) dos numeros recentes/quentes."""
    f = freq(hist, concs, idx, 60)
    ult = hist[concs[idx - 1]]
    cand = []
    for n in ult:                      # espelhos do ultimo sorteio
        e = espelho(n)
        if e:
            cand.append(e)
    for n, _ in f.most_common(12):     # espelhos dos quentes
        e = espelho(n)
        if e and e not in cand:
            cand.append(e)
    return completa(cand[:6], [n for n, _ in f.most_common(20)])


# ---- classes numericas (pedido do Doug: evil/odious, happy, perfeitos etc.)
def _eh_evil(n):       # qtd PAR de bits 1 no binario
    return bin(n).count("1") % 2 == 0


def _eh_happy(n):
    visto = set()
    while n != 1 and n not in visto:
        visto.add(n)
        n = sum(int(d) ** 2 for d in str(n))
    return n == 1


_HAPPY = {n for n in range(1, 61) if _eh_happy(n)}
_PERFEITOS = {6, 28}
_EVIL = {n for n in range(1, 61) if _eh_evil(n)}


def t_evil_odious(hist, concs, idx):
    """Paridade binaria (Conway): respeita a proporcao evil/odious que o
    historico recente vem sorteando e escolhe os quentes dentro dela."""
    f = freq(hist, concs, idx, 90)
    # proporcao media de evil nos ultimos 90
    lo = max(0, idx - 90)
    tot = ev = 0
    for k in range(lo, idx):
        for n in hist[concs[k]]:
            tot += 1
            ev += 1 if n in _EVIL else 0
    alvo_evil = round(6 * (ev / tot)) if tot else 3
    quentes = [n for n, _ in f.most_common(30)]
    evens = [n for n in quentes if n in _EVIL][:alvo_evil]
    odds = [n for n in quentes if n not in _EVIL][:6 - len(evens)]
    return completa(evens + odds, quentes)


def t_classes_felizes(hist, concs, idx):
    """Score por classe: happy/primo/perfeito ganham bonus proporcional ao
    quanto cada classe vem saindo acima do esperado na janela."""
    f = freq(hist, concs, idx, 120)
    lo = max(0, idx - 120)
    cont = {"happy": 0, "primo": 0, "perf": 0, "tot": 0}
    for k in range(lo, idx):
        for n in hist[concs[k]]:
            cont["tot"] += 1
            cont["happy"] += n in _HAPPY
            cont["primo"] += n in PRIMOS
            cont["perf"] += n in _PERFEITOS
    exp = {"happy": len(_HAPPY) / 60, "primo": len(PRIMOS) / 60, "perf": 2 / 60}
    bonus = {}
    for cl in ("happy", "primo", "perf"):
        obs = cont[cl] / max(cont["tot"], 1)
        bonus[cl] = max(0.0, (obs - exp[cl]) / exp[cl])   # so bonus positivo
    def score(n):
        s = f.get(n, 0)
        if n in _HAPPY:
            s *= (1 + bonus["happy"])
        if n in PRIMOS:
            s *= (1 + bonus["primo"])
        if n in _PERFEITOS:
            s *= (1 + bonus["perf"])
        return s
    return sorted(sorted(range(1, 61), key=lambda n: -score(n))[:6])


def t_laplaciano(hist, concs, idx):
    """Operador Laplaciano discreto sobre o campo de frequencia na cartela
    6x10: poços (laplaciano muito negativo = pico local) e nascentes."""
    f = freq(hist, concs, idx, 80)
    campo = np.zeros((6, 10))
    for n in range(1, 61):
        campo[(n - 1) // 10, (n - 1) % 10] = f.get(n, 0)
    lap = np.zeros_like(campo)
    for r in range(6):
        for c in range(10):
            viz = []
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                rr, cc = r + dr, c + dc
                if 0 <= rr < 6 and 0 <= cc < 10:
                    viz.append(campo[rr, cc])
            lap[r, c] = (np.mean(viz) if viz else 0) - campo[r, c]
    # laplaciano POSITIVO = celula abaixo dos vizinhos = vale sendo preenchido
    rank = sorted(range(1, 61), key=lambda n: -lap[(n - 1) // 10, (n - 1) % 10])
    return completa(rank[:6], [n for n, _ in f.most_common(20)])


def t_gradiente_campo(hist, concs, idx):
    """Gradiente do campo de frequencia: da posicao de cada dezena do ultimo
    sorteio, sobe o gradiente (na direcao do vizinho de maior frequencia)."""
    f = freq(hist, concs, idx, 60)
    ult = hist[concs[idx - 1]]
    dest = []
    for n in ult:
        r, c = (n - 1) // 10, (n - 1) % 10
        melhor, mv = n, f.get(n, 0)
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, 1), (-1, 1), (1, -1)):
            rr, cc = r + dr, c + dc
            if 0 <= rr < 6 and 0 <= cc < 10:
                m = rr * 10 + cc + 1
                if f.get(m, 0) > mv:
                    melhor, mv = m, f.get(m, 0)
        if melhor not in dest:
            dest.append(melhor)
    return completa(dest[:6], [n for n, _ in f.most_common(20)])


TECNICAS = [
    ("Vizinhanca", t_vizinhanca), ("Quentes", t_quentes),
    ("Ondulacao", t_ondulacao), ("Osciladores", t_osciladores),
    ("Molas_Geometrica", t_molas), ("Particula_Direcional", t_particula),
    ("Geometria_M", t_geometria_m), ("Caos_Modular", t_caos_modular),
    ("Massas_ZonaFria", t_massas), ("Pendulo_Quente", t_pendulo_quente),
    ("Ancora_Temporal", t_ancora_temporal), ("ESPELHO", t_espelho),
    ("EVIL_ODIOUS", t_evil_odious), ("CLASSES_FELIZES", t_classes_felizes),
    ("LAPLACIANO", t_laplaciano), ("GRADIENTE_CAMPO", t_gradiente_campo),
]


def avaliar(chute, real):
    cs = set(chute)
    ac = len(cs & real)
    quase = sum(1 for n in real if n not in cs and (n - 1 in cs or n + 1 in cs))
    esp = sum(1 for n in real if n not in cs and espelho(n) in cs)
    return ac, quase, esp


def main(n_hist=N_HIST_PADRAO):
    log.info("=" * 64)
    log.info(f"MATRIZ HISTORICA UNIVERSAL — {len(TECNICAS)} tecnicas + IA, ultimos {n_hist}")
    log.info("=" * 64)
    hist, concs = carregar()
    ultimo = concs[-1]
    proximo = ultimo + 1
    # [Doug] piso baixo: cobrir desde o inicio do historico. As tecnicas ja
    # se auto-protegem (janelas adaptativas), so precisam de um minimo curto.
    PISO = 10
    idx_ini = max(PISO, len(concs) - n_hist)

    linhas = []
    desempenho = {nome: [] for nome, _ in TECNICAS}   # acertos recentes p/ IA

    # ---- historico: cada tecnica chuta cada jogo
    for idx in range(idx_ini, len(concs)):
        c = concs[idx]
        real = set(hist[c])
        chutes_conc = {}
        for nome, fn in TECNICAS:
            try:
                ch = fn(hist, concs, idx)
            except Exception:
                ch = sorted(range(1, 7))
            ac, qu, esp = avaliar(ch, real)
            desempenho[nome].append(ac)
            chutes_conc[nome] = ch
            linhas.append({"concurso": c, "tecnica": nome,
                           **{f"n{i+1}": ch[i] for i in range(6)},
                           "acertos": ac, "quase": qu, "espelhos_certos": esp})
        # IA combinada: voto ponderado pelo acerto medio recente (janela 30)
        voto = Counter()
        for nome, ch in chutes_conc.items():
            w = np.mean(desempenho[nome][-30:]) if desempenho[nome] else 0.6
            for n in ch:
                voto[n] += w
        ia = sorted([n for n, _ in voto.most_common(6)])
        ac, qu, esp = avaliar(ia, real)
        linhas.append({"concurso": c, "tecnica": "IA_COMBINADA",
                       **{f"n{i+1}": ia[i] for i in range(6)},
                       "acertos": ac, "quase": qu, "espelhos_certos": esp})

    # ---- futuro: chute de cada tecnica + IA para o proximo
    idx_f = len(concs)
    chutes_fut = {}
    for nome, fn in TECNICAS:
        try:
            chutes_fut[nome] = fn(hist, concs, idx_f)
        except Exception:
            chutes_fut[nome] = sorted(range(1, 7))
    voto = Counter()
    for nome, ch in chutes_fut.items():
        w = np.mean(desempenho[nome][-30:]) if desempenho[nome] else 0.6
        for n in ch:
            voto[n] += w
    ia_fut = sorted([n for n, _ in voto.most_common(6)])
    fut_rows = [{"concurso": proximo, "tecnica": nome,
                 **{f"n{i+1}": ch[i] for i in range(6)},
                 "acertos": None, "quase": None, "espelhos_certos": None}
                for nome, ch in list(chutes_fut.items()) + [("IA_COMBINADA", ia_fut)]]

    df = pd.DataFrame(fut_rows + linhas)      # futuro no topo

    # resumo por tecnica
    dfh = pd.DataFrame(linhas)
    resumo = (dfh.groupby("tecnica")
              .agg(acertos_medios=("acertos", "mean"), quase=("quase", "mean"),
                   espelhos=("espelhos_certos", "mean"), n=("acertos", "size"))
              .round(4).sort_values("acertos_medios", ascending=False).reset_index())

    log.info("Resumo (acertos/6 nos ultimos %d):", len(dfh) // (len(TECNICAS) + 1))
    for _, r in resumo.iterrows():
        log.info(f"  {r['tecnica']:<22} {r['acertos_medios']:.3f} "
                 f"(quase {r['quase']:.2f}, espelhos {r['espelhos']:.2f})")
    log.info(f"IA_COMBINADA futuro ({proximo}): {ia_fut}")
    log.info(f"ESPELHO futuro: {chutes_fut['ESPELHO']}")

    # grava
    for arq in (CHUTES, RESULT_X):
        try:
            if os.path.exists(arq):
                with pd.ExcelWriter(arq, engine="openpyxl", mode="a",
                                    if_sheet_exists="replace") as w:
                    df.to_excel(w, sheet_name="MATRIZ_CHUTES_HISTORICA", index=False)
                    resumo.to_excel(w, sheet_name="MATRIZ_RESUMO", index=False)
        except Exception as e:
            log.warning(f"{os.path.basename(arq)}: {e}")
    try:
        import shutil
        shutil.copy2(CHUTES, os.path.join(RES, "CHUTES_MEGA_SENA.xlsx"))
    except Exception:
        pass

    md = ["# Matriz Historica Universal",
          f"\n**Gerado:** {datetime.datetime.now():%Y-%m-%d %H:%M} | alvo: {proximo}",
          f"\nCada uma das {len(TECNICAS)} tecnicas chutou cada um dos ultimos "
          f"{len(dfh['concurso'].unique())} concursos (so com o passado), + a IA_COMBINADA "
          "(voto ponderado pelo acerto recente). A coluna espelhos_certos mede a descoberta "
          "do Doug: numeros reais que eram o ESPELHO (25<->52) de um numero do chute.",
          "\n| Tecnica | Acertos/6 | Quase | Espelhos |", "|---|---|---|---|"]
    for _, r in resumo.iterrows():
        md.append(f"| {r['tecnica']} | {r['acertos_medios']:.3f} | {r['quase']:.2f} | {r['espelhos']:.2f} |")
    md.append(f"\n**Chutes para o {proximo}:**\n")
    for nome, ch in list(chutes_fut.items()) + [("IA_COMBINADA", ia_fut)]:
        md.append(f"- {nome}: {', '.join(f'{n:02d}' for n in ch)}")
    with open(os.path.join(RES, "relatorio_matriz_historica.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    log.info("CONCLUIDO — abas MATRIZ_CHUTES_HISTORICA e MATRIZ_RESUMO gravadas")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=N_HIST_PADRAO)
    sys.exit(main(n_hist=ap.parse_args().n))
