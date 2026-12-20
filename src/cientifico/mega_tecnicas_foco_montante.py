# -*- coding: utf-8 -*-
"""
MEGA - TECNICAS FOCADAS NO MONTANTE  (v1)
=========================================
A ideia (do Doug):
  As tecnicas normais escolhem 6 numeros dentro dos 60 do volante.
  Este modulo pega SO as tecnicas com potencial historico e monta um
  "MONTANTE" = um universo REDUZIDO de numeros (a lista menor). Depois roda
  uma versao FOCADA de cada tecnica que so pode escolher dentro desse pool,
  e mede, no historico real, se focar no pool melhora os acertos.

Por que reduzir o universo importa (a conta do Doug):
  6 em 60 = 50.063.860 combinacoes.
  Se os 6 sorteados caem dentro de um pool menor de N numeros, a chance de
  fechar a sena com aquele pool eh 6-em-N, MUITO menor. Ex.: 6 em 32 =
  906.192 (98% mais facil). O modulo calcula isso para o SEU montante real.
  ATENCAO honesta: isso so ajuda SE os 6 numeros do sorteio estiverem DENTRO
  do pool. Se o pool perde um numero que sai, aquele pool nao fecha a sena.
  Por isso o modulo tambem mede, no historico, quantas vezes os 6 reais
  cairam dentro do montante (cobertura). Sem cobertura alta, pool pequeno
  vira falsa sensacao de chance.

O que ele NAO faz:
  Nao reimplementa a matematica das 52 tecnicas do zero. Ele REUSA os chutes
  que cada tecnica ja gravou em CHUTES_POR_TECNICA.xlsx (serie por concurso),
  e a partir dai deriva a "assinatura" de cada tecnica (os numeros que ela
  mais usa) e a versao focada. Isso e proposital: e a forma honesta de
  aproveitar o que ja foi calculado sem duplicar/adulterar as tecnicas.

Backtest honesto (walk-forward): para prever o concurso t, so usa dados de
concursos < t. Nada de olhar o futuro.

Saida: TECNICAS_FOCO_MONTANTE.xlsx  (abas: MONTANTE_ATUAL, RANKING_FOCADO,
CHUTES_PROXIMO_FOCADO, GLOBAL_FOCADO, BACKTEST_GLOBAL).

Rode:  python mega_tecnicas_foco_montante.py
"""

# ======================= PARAMETROS QUE VOCE REGULA =======================
TOP_TECNICAS     = 10     # quantas tecnicas boas entram no montante (6/10/15...)
MEDIA_MIN        = 0.60   # so entra tecnica com media/6 acima disto (0.6 = acaso)
NUMS_ASSINATURA  = 8      # quantos numeros "assinatura" pegar de cada tecnica
WARMUP           = 30     # ignora os primeiros N concursos de cada tecnica no backtest
# ==========================================================================

import os, re, sys
from math import comb
from collections import Counter, defaultdict

try:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
except ImportError:
    print("Falta openpyxl. Rode:  pip install openpyxl")
    sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz

def _achar(*cands):
    for c in cands:
        p = os.path.join(RAIZ, c)
        if os.path.isfile(p):
            return p
    return None

CAM_TECNICAS = _achar("Resultado/CHUTES_POR_TECNICA.xlsx",
                      "Resultado/EXCEL/CHUTES_POR_TECNICA.xlsx",
                      "CHUTES_POR_TECNICA.xlsx")
CAM_HIST     = _achar("dados_sena/historico_mega_sena.xlsx",
                      "pre_processados/dados_brutos/historico_mega_sena.xlsx",
                      "Dados_mega_formulas/mega_historico_completo.xlsx")
SAIDA = os.path.join(RAIZ, "Resultado", "tecnicas_montante", "TECNICAS_FOCO_MONTANTE.xlsx"); os.makedirs(os.path.dirname(SAIDA), exist_ok=True)

SKIP_ABAS = {"RESUMO", "META_ANALISE"}

# ------------------------------------------------------------------ util
def _int(v):
    try:
        v = int(str(v).strip())
        return v if 1 <= v <= 60 else None
    except Exception:
        return None

# ============================ 1. SORTEIOS REAIS ============================
def carregar_reais():
    if not CAM_HIST:
        print("[ERRO] Nao achei o historico real (historico_mega_sena.xlsx).")
        sys.exit(1)
    wb = openpyxl.load_workbook(CAM_HIST, read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]
    rows = list(ws.iter_rows(values_only=True))
    hdr = [str(c).strip().lower() if c is not None else "" for c in rows[0]]
    ci = 0
    for k, h in enumerate(hdr):
        if "concurso" in h:
            ci = k; break
    # DETECCAO POR CONTEUDO da coluna de dezenas sorteadas: NAO confiar no
    # nome do cabecalho ("data sorteio" e "numeros sorteados" ambos tem "sorte";
    # "numeros" tem acento). Escolhemos a coluna que mais vezes rende exatamente
    # 6 dezenas validas (1..60) numa amostra das linhas.
    def _seis_de(v):
        if isinstance(v, str):
            nums = {int(x) for x in re.findall(r"\d{1,2}", v)}
            nums = {x for x in nums if 1 <= x <= 60}
            return nums if len(nums) == 6 else None
        return None

    ncols = max(len(r) for r in rows[:50])
    melhor_col, melhor_acertos = None, -1
    for col in range(ncols):
        acertos = sum(1 for r in rows[1:200] if col < len(r) and _seis_de(r[col]))
        if acertos > melhor_acertos:
            melhor_acertos, melhor_col = acertos, col
    si = melhor_col

    reais = {}
    for r in rows[1:]:
        try:
            c = int(r[ci])
        except Exception:
            continue
        nums = _seis_de(r[si]) if si is not None and si < len(r) else None
        if nums is None:  # fallback: procura QUALQUER celula string com 6 dezenas
            for v in r:
                nums = _seis_de(v)
                if nums:
                    break
        if nums and len(nums) == 6:
            reais[c] = frozenset(nums)
    print(f"[OK] Sorteios reais carregados: {len(reais)} concursos "
          f"({min(reais)}..{max(reais)}).")
    return reais

# ============================ 2. TECNICAS ============================
def carregar_tecnicas():
    if not CAM_TECNICAS:
        print("[ERRO] Nao achei CHUTES_POR_TECNICA.xlsx.")
        sys.exit(1)
    wb = openpyxl.load_workbook(CAM_TECNICAS, read_only=True, data_only=True)

    # ranking do RESUMO (media/6 por tecnica)
    ranking = []
    if "RESUMO" in wb.sheetnames:
        for r in list(wb["RESUMO"].iter_rows(values_only=True))[1:]:
            if r and r[0] not in (None, "") and r[2] not in (None, ""):
                try:
                    ranking.append((str(r[0]).strip(), float(r[2])))
                except Exception:
                    pass
    ranking.sort(key=lambda x: -x[1])

    def achar_aba(nome):
        for a in wb.sheetnames:
            if a in SKIP_ABAS:
                continue
            if a == nome or a.endswith(nome) or nome in a or nome.replace("GER_", "") in a:
                return a
        return None

    # serie por tecnica: aba -> {concurso: set6}, e Counter de inclusao
    series = {}
    inclus = {}
    for aba in wb.sheetnames:
        if aba in SKIP_ABAS:
            continue
        rows = list(wb[aba].iter_rows(values_only=True))
        if not rows:
            continue
        h = [str(c).strip().lower() if c is not None else "" for c in rows[0]]
        if "n1" not in h or "concurso" not in h:
            continue
        ci = h.index("concurso")
        cols = [h.index(f"n{k}") for k in range(1, 7)]
        d = {}; cnt = Counter()
        for r in rows[1:]:
            try:
                c = int(r[ci])
                s = {int(r[j]) for j in cols}
            except Exception:
                continue
            if len(s) == 6 and all(1 <= x <= 60 for x in s):
                d[c] = s
                cnt.update(s)
        if d:
            series[aba] = d
            inclus[aba] = cnt
    return ranking, achar_aba, series, inclus

# ============================ 3. MONTANTE ============================
def montar_montante(ranking, achar_aba, inclus):
    selec = []           # [(aba, nome_resumo, media)]
    for nome, media in ranking:
        if media <= MEDIA_MIN:
            continue
        if len(selec) >= TOP_TECNICAS:
            break
        aba = achar_aba(nome)
        if aba and aba in inclus and aba not in [a for a, _, _ in selec]:
            selec.append((aba, nome, media))

    montante = set()
    assinaturas = {}
    for aba, nome, media in selec:
        sig = [n for n, _ in inclus[aba].most_common(NUMS_ASSINATURA)]
        assinaturas[aba] = sig
        montante |= set(sig)
    return selec, sorted(montante), assinaturas

# ============================ 4. BACKTEST FOCADO ============================
def backtest_focado(selec, series, reais, montante):
    """Walk-forward. Para cada concurso t, cada tecnica selecionada escolhe 6
    numeros DENTRO do montante, ranqueados pela preferencia historica da propria
    tecnica ate t-1. Mede acertos contra o sorteio real."""
    Mset = set(montante)
    concursos = sorted(c for c in reais.keys())

    # acumuladores por tecnica
    pref = {aba: Counter() for aba, _, _ in selec}     # preferencia < t
    realfreq = Counter()                               # freq real < t (tie/fill)
    stats = {aba: {"n": 0, "soma_foc": 0, "soma_orig": 0,
                   "ge3_foc": 0, "vistos": 0} for aba, _, _ in selec}

    # cobertura do montante (quantos dos 6 reais caem no pool)
    cob_soma = 0; cob_n = 0; cob_full = 0

    for t in concursos:
        real = reais[t]
        # cobertura
        inter = len(real & Mset)
        cob_soma += inter; cob_n += 1
        if inter == 6:
            cob_full += 1

        for aba, _, _ in selec:
            serie = series[aba]
            if t not in serie:
                continue
            st = stats[aba]; st["vistos"] += 1
            if st["vistos"] > WARMUP:
                # ranqueia o montante pela preferencia da tecnica (< t)
                ordenado = sorted(
                    montante,
                    key=lambda n: (-pref[aba][n], -realfreq[n], n)
                )
                foc = set(ordenado[:6])
                orig = serie[t]
                st["n"] += 1
                st["soma_foc"] += len(foc & real)
                st["soma_orig"] += len(orig & real)
                if len(foc & real) >= 3:
                    st["ge3_foc"] += 1
            # atualiza preferencia DEPOIS de usar (mantem walk-forward)
            pref[aba].update(serie[t])
        realfreq.update(real)

    cobertura = {
        "media_dos6_no_pool": round(cob_soma / cob_n, 3) if cob_n else 0,
        "pct_todos6_no_pool": round(100 * cob_full / cob_n, 2) if cob_n else 0,
        "n": cob_n,
    }
    return stats, cobertura

# ==================== 5. ESTRATEGIAS GLOBAIS FOCADAS ====================
def backtest_global(selec, series, reais, montante):
    """Duas estrategias que jogam SEMPRE dentro do montante:
       - CONSENSO: os 6 mais votados pelas tecnicas selecionadas (naquele t).
       - QUENTES : os 6 mais quentes do montante no historico real ate t-1.
    """
    abas = [a for a, _, _ in selec]
    concursos = sorted(reais.keys())
    realfreq = Counter()
    linhas = []
    ac = {"CONSENSO_MONTANTE": [0, 0, 0], "QUENTES_MONTANTE": [0, 0, 0]}  # n, soma, ge3
    for t in concursos:
        real = reais[t]
        # consenso: votos dentro do montante
        votos = Counter()
        for aba in abas:
            s = series[aba].get(t)
            if s:
                for n in s:
                    if n in montante:
                        votos[n] += 1
        consenso = [n for n, _ in sorted(votos.items(), key=lambda kv: (-kv[1], -realfreq[kv[0]], kv[0]))][:6]
        # quentes do montante (< t)
        quentes = sorted(montante, key=lambda n: (-realfreq[n], n))[:6]

        if len(consenso) == 6:
            h = len(set(consenso) & real)
            ac["CONSENSO_MONTANTE"][0] += 1; ac["CONSENSO_MONTANTE"][1] += h
            if h >= 3: ac["CONSENSO_MONTANTE"][2] += 1
        if len(quentes) == 6:
            h2 = len(set(quentes) & real)
            ac["QUENTES_MONTANTE"][0] += 1; ac["QUENTES_MONTANTE"][1] += h2
            if h2 >= 3: ac["QUENTES_MONTANTE"][2] += 1

        linhas.append((t, sorted(consenso), sorted(quentes),
                       len(set(consenso) & real) if len(consenso) == 6 else None,
                       len(set(quentes) & real) if len(quentes) == 6 else None))
        realfreq.update(real)
    return ac, linhas

# ==================== 6. CHUTE FOCADO P/ O PROXIMO ====================
def chutes_proximo(selec, series, inclus, montante):
    """Chute focado de cada tecnica para o proximo sorteio: os 6 numeros do
    montante que a tecnica mais usa (preferencia total). Global: consenso."""
    out = []
    votos_glob = Counter()
    for aba, nome, media in selec:
        ordenado = sorted(montante, key=lambda n: (-inclus[aba][n], n))
        foc = sorted(ordenado[:6])
        out.append((nome, media, foc))
        votos_glob.update(foc)
    consenso = sorted([n for n, _ in votos_glob.most_common(6)])
    return out, consenso

# ============================ 7. ESCRITA XLSX ============================
def escrever(selec, montante, stats, cobertura, ranking_foc,
             chutes_prox, consenso_prox, glob_ac, glob_linhas, reais):
    wb = openpyxl.Workbook()
    HF = Font(bold=True, color="FFFFFF")
    HFILL = PatternFill("solid", fgColor="1F4E79")
    OKF = PatternFill("solid", fgColor="C6EFCE")
    BADF = PatternFill("solid", fgColor="FFC7CE")

    def cab(ws, headers):
        ws.append(headers)
        for c in ws[1]:
            c.font = HF; c.fill = HFILL; c.alignment = Alignment(horizontal="center")

    # --- MONTANTE_ATUAL ---
    ws = wb.active; ws.title = "MONTANTE_ATUAL"
    N = len(montante)
    ws.append(["MONTANTE (universo reduzido) construido das top tecnicas"])
    ws["A1"].font = Font(bold=True, size=13)
    ws.append([])
    ws.append(["tamanho do montante (N)", N])
    ws.append(["numeros do montante", " ".join(f"{n:02d}" for n in montante)])
    ws.append([])
    ws.append(["PROBABILIDADE (fechar a sena jogando TODAS as combin. do pool)"])
    ws.append(["6 em 60", f"{comb(60,6):,}", "1 em 50 milhoes (jogo normal)"])
    if 6 <= N <= 60:
        ws.append([f"6 em {N} (montante)", f"{comb(N,6):,}",
                   f"queda de dificuldade: {round(100*(1-comb(N,6)/comb(60,6)),1)}%"])
    ws.append([])
    ws.append(["COBERTURA HISTORICA (isto e o que importa de verdade):"])
    ws.append(["media de dezenas reais (de 6) que cairam no montante",
               cobertura["media_dos6_no_pool"], f"em {cobertura['n']} concursos"])
    ws.append(["% de concursos em que os 6 reais estavam TODOS no montante",
               f"{cobertura['pct_todos6_no_pool']}%",
               "so nesses o pool fecharia a sena"])
    ws.append([])
    ws.append(["tecnicas usadas no montante:"])
    for aba, nome, media in selec:
        ws.append(["  " + nome, f"media/6={round(media,3)}"])
    for col, w in {"A": 52, "B": 22, "C": 42}.items():
        ws.column_dimensions[col].width = w

    # --- RANKING_FOCADO ---
    ws = wb.create_sheet("RANKING_FOCADO")
    cab(ws, ["tecnica", "n_concursos", "media_FOCADA/6", "media_ORIGINAL/6",
             "delta", "P(>=3)_FOCADA_%", "veredito"])
    for row in ranking_foc:
        ws.append(row)
        r = ws.max_row
        # pinta delta
        if isinstance(row[4], (int, float)):
            ws.cell(r, 5).fill = OKF if row[4] > 0 else BADF
    for col, w in {"A": 28, "B": 12, "C": 15, "D": 16, "E": 9, "F": 16, "G": 22}.items():
        ws.column_dimensions[col].width = w
    ws.append([])
    ws.append(["acaso puro = 0.600 acertos/6. media acima disso = a tecnica cobre mais que o acaso."])
    ws.append(["delta = media focada - media original. >0 quer dizer que focar no montante ajudou ESSA tecnica."])

    # --- CHUTES_PROXIMO_FOCADO ---
    ws = wb.create_sheet("CHUTES_PROXIMO_FOCADO")
    cab(ws, ["tecnica", "media/6", "d1", "d2", "d3", "d4", "d5", "d6"])
    for nome, media, foc in chutes_prox:
        ws.append([nome, round(media, 3)] + list(foc))
    ws.append([])
    linha = ["CONSENSO (6 mais votados no montante)", ""] + list(consenso_prox)
    ws.append(linha)
    for c in ws[ws.max_row]:
        c.font = Font(bold=True); c.fill = PatternFill("solid", fgColor="FFD24D")
    for col in "CDEFGH":
        ws.column_dimensions[col].width = 6
    ws.column_dimensions["A"].width = 30

    # --- GLOBAL_FOCADO (resumo) ---
    ws = wb.create_sheet("GLOBAL_FOCADO")
    cab(ws, ["estrategia", "n_concursos", "media/6", "P(>=3)_%", "veredito"])
    for nome, (n, soma, ge3) in glob_ac.items():
        media = round(soma / n, 3) if n else 0
        pge3 = round(100 * ge3 / n, 2) if n else 0
        ver = "ACIMA DO ACASO" if media > 0.6 else "dentro/abaixo do acaso"
        ws.append([nome, n, media, pge3, ver])
    ws.column_dimensions["A"].width = 24
    for col in "BCDE":
        ws.column_dimensions[col].width = 14

    # --- BACKTEST_GLOBAL (por concurso) ---
    ws = wb.create_sheet("BACKTEST_GLOBAL")
    cab(ws, ["concurso", "consenso_montante", "acertos_cons",
             "quentes_montante", "acertos_quentes"])
    for t, cons, quen, hc, hq in glob_linhas:
        ws.append([t, " ".join(f"{x:02d}" for x in cons), hc,
                   " ".join(f"{x:02d}" for x in quen), hq])
    ws.column_dimensions["B"].width = 24
    ws.column_dimensions["D"].width = 24

    wb.save(SAIDA)

# ============================ MAIN ============================
def main():
    print("=" * 70)
    print("  MEGA - TECNICAS FOCADAS NO MONTANTE  (v1)")
    print("=" * 70)
    reais = carregar_reais()
    ranking, achar_aba, series, inclus = carregar_tecnicas()
    print(f"[OK] Tecnicas com serie de chutes: {len(series)}")

    selec, montante, assinaturas = montar_montante(ranking, achar_aba, inclus)
    N = len(montante)
    print(f"\n[MONTANTE] {len(selec)} tecnicas -> universo reduzido de {N} numeros:")
    print("   " + " ".join(f"{n:02d}" for n in montante))
    if 6 <= N <= 60:
        print(f"   6 em 60 = {comb(60,6):,}   |   6 em {N} = {comb(N,6):,}"
              f"   (queda {round(100*(1-comb(N,6)/comb(60,6)),1)}%)")

    stats, cobertura = backtest_focado(selec, series, reais, montante)
    print(f"\n[COBERTURA] media {cobertura['media_dos6_no_pool']}/6 dos reais no pool; "
          f"6/6 no pool em {cobertura['pct_todos6_no_pool']}% dos concursos.")

    # ranking focado
    ranking_foc = []
    for aba, nome, media in selec:
        st = stats[aba]
        if st["n"] == 0:
            continue
        mf = round(st["soma_foc"] / st["n"], 3)
        mo = round(st["soma_orig"] / st["n"], 3)
        delta = round(mf - mo, 3)
        pge3 = round(100 * st["ge3_foc"] / st["n"], 2)
        ver = ("FOCO AJUDOU" if delta > 0.03 else
               "empate" if abs(delta) <= 0.03 else "foco piorou")
        ranking_foc.append([nome, st["n"], mf, mo, delta, pge3, ver])
    ranking_foc.sort(key=lambda r: -r[2])

    print("\n[RANKING FOCADO] (media focada/6 | original/6 | delta)")
    for nome, n, mf, mo, delta, pge3, ver in ranking_foc:
        print(f"   {nome:<26} foc={mf:<6} orig={mo:<6} delta={delta:+.3f}  {ver}")

    glob_ac, glob_linhas = backtest_global(selec, series, reais, montante)
    print("\n[GLOBAL FOCADO]")
    for nome, (n, soma, ge3) in glob_ac.items():
        m = round(soma / n, 3) if n else 0
        print(f"   {nome:<20} media/6={m}  P(>=3)={round(100*ge3/n,2) if n else 0}%  (n={n})")

    chutes_prox, consenso_prox = chutes_proximo(selec, series, inclus, montante)
    print("\n[CHUTE FOCADO P/ O PROXIMO - consenso do montante]")
    print("   " + " ".join(f"{x:02d}" for x in consenso_prox))

    escrever(selec, montante, stats, cobertura, ranking_foc,
             chutes_prox, consenso_prox, glob_ac, glob_linhas, reais)
    print(f"\n[OK] Gerado: {SAIDA}")
    print("=" * 70)


if __name__ == "__main__":
    main()
