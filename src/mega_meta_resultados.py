# -*- coding: utf-8 -*-
"""
mega_meta_resultados.py
=========================
META 3 IAs (arquitetura do Doug) + Excel RESULTADOS.xlsx

A MATRIZ: para cada concurso, junta os chutes REAIS do sistema:
  - os 9 chutes do gerador/Debate (aba DATASET1, com nome_gerador)
  - os chutes das estrategias walk-forward (Escolta, Massas, Caos, LAB,
    Pendulo, Extras) — o lado "15"
  + features de contexto: fase do periodo (mod 240), valor acumulado,
    arrecadacao (do unificado externo).

AS 3 IAs (spec do Doug):
  IA 1 (CEGA): so olha as linhas de chutes (15+9) de cada concurso,
       considerando a fase do periodo, e aprende COMPLEMENTARIDADE:
       novelty (dezenas exclusivas que sairam), melhores duplas.
  IA 2 (CONTEXTUAL): usa fase do periodo + acumulado + arrecadacao e
       aprende, COM o resultado historico (treino), em que contexto cada
       linha performa — e preve o desempenho de cada linha no PROXIMO.
  IA 3 (REFINADORA): cruza IA1 + IA2 + os chutes originais, produz
       2 LINHAS de backtest walk-forward e 1 LINHA FINAL futura.

SAIDA — Resultado/RESULTADOS.xlsx (o Excel novo que o Doug pediu):
  aba PRINCIPAL: no topo, 3 linhas de 6 chutes (L1 refinada, L2
      complementar, L3 consenso). Nas colunas ao lado (a partir da col I),
      as 10 SERIES de chutes mais proximas/quentes para analise manual.
  aba RANKING_10_SERIES: detalhe das 10 series (origem, score, acertos hist.)
  aba META_Backtest: acertos das 2 linhas por concurso (walk-forward)
  aba DIAGNOSTICO: leitura honesta (novelty, duplas, regimes, vs aleatorio)

Tambem replica as abas no CHUTES_MEGA_SENA.xlsx (META_*).

Roda standalone:  python src/mega_meta_resultados.py
"""

# [REORG] cwd-fix
import os as _o
_o.chdir(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))))

import os, sys, logging, datetime
from collections import Counter, defaultdict
import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [meta-3ias] %(levelname)s: %(message)s")
log = logging.getLogger("meta")

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRUTOS = os.path.join(BASE, "pre_processados", "dados_brutos")
EXT = os.path.join(BASE, "pre_processados", "dados_externos")
RES_DIR = os.path.join(BASE, "Resultado")
CHUTES = os.path.join(BRUTOS, "CHUTES_MEGA_SENA.xlsx")
HIST = os.path.join(BRUTOS, "historico_mega_sena.xlsx")
UNIF = os.path.join(EXT, "megasena_externo_unificado.csv")
RESULTADOS_X = os.path.join(RES_DIR, "RESULTADOS.xlsx")
os.makedirs(RES_DIR, exist_ok=True)

PERIODO = 240          # mod do periodo (fases A-D = quartos)
DESDE_BT = 2100        # backtest das linhas META
FASES = "ABCD"


def fase_de(conc):
    return FASES[int((conc % PERIODO) / (PERIODO / 4)) % 4]


# ================================================================= dados
def carregar_historico():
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
    return hist


def carregar_contexto():
    """valor_acumulado + arrecadacao por concurso (fallback: zeros)."""
    ctx = {}
    if os.path.isfile(UNIF):
        try:
            d = pd.read_csv(UNIF)
            for _, r in d.iterrows():
                try:
                    c = int(r["concurso"])
                except Exception:
                    continue
                ctx[c] = (float(r.get("valor_acumulado") or 0),
                          float(r.get("arrecadacao_reais") or 0))
        except Exception as e:
            log.warning(f"contexto externo indisponivel: {e}")
    return ctx


def carregar_matriz():
    """Matriz {concurso: {nome_linha: set(6 dezenas)}} com 15+9 linhas reais."""
    xls = pd.ExcelFile(CHUTES, engine="openpyxl")
    matriz = defaultdict(dict)

    # os 9 do gerador (DATASET1, nome_gerador real)
    if "DATASET1" in xls.sheet_names:
        d = xls.parse("DATASET1")
        for _, r in d.iterrows():
            try:
                c = int(r["concurso"])
                nums = frozenset(int(r[f"n{i}"]) for i in range(1, 7))
                nome = f"G9_{str(r.get('nome_gerador','g'))[:18]}"
                if len(nums) == 6:
                    # se o gerador repete no mesmo concurso, numera
                    k, nm = 1, nome
                    while nm in matriz[c]:
                        k += 1
                        nm = f"{nome}#{k}"
                    matriz[c][nm] = set(nums)
            except Exception:
                continue

    # as estrategias walk-forward ("15")
    fontes = [("Backtest_Escolta_PorJogo", "E15_escolta"),
              ("MEGA_ANALISE_Massas_PorJogo", "E15_massas"),
              ("MEGA_ANALISE_Caos_PorJogo", "E15_caos"),
              ("LAB_Dinamica_Backtest", "E15_lab"),
              ("Pendulo_Triplo_Backtest", "E15_pendulo"),
              ("LAB_Extras_Backtest", "E15_extras")]
    for aba, prefixo in fontes:
        if aba not in xls.sheet_names:
            continue
        d = xls.parse(aba)
        cols = {str(c).lower(): c for c in d.columns}
        if "concurso" not in cols or "n1" not in cols:
            continue
        for _, r in d.iterrows():
            try:
                c = int(r[cols["concurso"]])
                nums = set()
                for i in range(1, 7):
                    v = r[cols.get(f"n{i}")]
                    if pd.notna(v):
                        nums.add(int(v))
                if len(nums) == 6:
                    k, nm = 1, prefixo
                    while nm in matriz[c]:
                        k += 1
                        nm = f"{prefixo}#{k}"
                    matriz[c][nm] = nums
            except Exception:
                continue
    return dict(matriz)


# ================================================================= IA 1 — CEGA
def ia1_cega(matriz, hist, concs):
    """Complementaridade: novelty por linha-base e melhores duplas, por fase."""
    novelty = Counter()      # dezena exclusiva que SAIU, por familia de linha
    aparicoes = Counter()
    duplas = Counter()       # cobertura conjunta por par de familias
    nov_fase = defaultdict(Counter)

    def familia(nome):
        return nome.split("#")[0]

    for c in concs:
        linhas = matriz.get(c)
        real = set(hist.get(c, []))
        if not linhas or not real:
            continue
        fam = defaultdict(set)
        for nome, nums in linhas.items():
            fam[familia(nome)] |= nums
        fams = list(fam)
        # novelty: dezena que so 1 familia trouxe e saiu
        for f in fams:
            aparicoes[f] += 1
            exclusivas = fam[f] - set().union(*(fam[g] for g in fams if g != f)) if len(fams) > 1 else fam[f]
            hits = exclusivas & real
            if hits:
                novelty[f] += len(hits)
                nov_fase[fase_de(c)][f] += len(hits)
        # duplas
        for i in range(len(fams)):
            for j in range(i + 1, len(fams)):
                cov = len((fam[fams[i]] | fam[fams[j]]) & real)
                duplas[(fams[i], fams[j])] += cov

    nov_rate = {f: novelty[f] / max(aparicoes[f], 1) for f in aparicoes}
    top_duplas = duplas.most_common(8)
    return {"novelty_rate": nov_rate, "top_duplas": top_duplas,
            "novelty_por_fase": {k: dict(v.most_common(3)) for k, v in nov_fase.items()}}


# ============================================================ IA 2 — CONTEXTUAL
def ia2_contextual(matriz, hist, concs, ctx):
    """
    Aprende (com o resultado, no passado) o acerto medio de cada familia por
    REGIME (fase x faixa de premio), e preve o desempenho no proximo. E um
    modelo tabular honesto (media bayesiana suavizada), treinado walk-forward.
    """
    def familia(n): return n.split("#")[0]

    def regime(c):
        acum, arrec = ctx.get(c, (0, 0))
        faixa = "gigante" if acum >= 2e7 else ("medio" if acum >= 5e6 else "baixo")
        return f"{faixa}_fase{fase_de(c)}"

    # tabela regime x familia -> (soma_acertos, n)
    tab = defaultdict(lambda: [0.0, 0])

    def treinar_ate(idx_lim):
        tab.clear()
        for c in concs[:idx_lim]:
            real = set(hist.get(c, []))
            linhas = matriz.get(c)
            if not real or not linhas:
                continue
            rg = regime(c)
            fam = defaultdict(set)
            for nome, nums in linhas.items():
                fam[familia(nome)] |= nums
            for f, nums in fam.items():
                tab[(rg, f)][0] += len(nums & real) * 6.0 / max(len(nums), 6)
                tab[(rg, f)][1] += 1

    def prever(c):
        """score esperado de cada familia no concurso c (regime dele)."""
        rg = regime(c)
        out = {}
        for (r, f), (s, n) in tab.items():
            if r == rg and n >= 3:
                out[f] = (s + 0.6 * 2) / (n + 2)   # suavizacao bayesiana p/ media 0.6
        return out, rg

    return treinar_ate, prever, regime


# ============================================================ IA 3 — REFINADORA
def ia3_refinadora(matriz, hist, concs, ctx, ia1, treinar_ate, prever):
    """
    Produz, walk-forward, 2 linhas por concurso e mede. No fim, gera a LINHA
    FINAL futura + a L2 complementar + L3 consenso, e as 10 series.
    """
    def familia(n): return n.split("#")[0]
    nov = ia1["novelty_rate"]

    def compor_linhas(linhas_conc, scores_ctx):
        """Escolhe 2 linhas: L1 = melhor voto ponderado; L2 = complementar."""
        fam = defaultdict(set)
        for nome, nums in linhas_conc.items():
            fam[familia(nome)] |= nums
        # peso de cada familia = contexto (IA2) x (1 + novelty IA1)
        peso = {f: scores_ctx.get(f, 0.55) * (1.0 + nov.get(f, 0)) for f in fam}
        # votacao por dezena
        voto = Counter()
        for f, nums in fam.items():
            for n in nums:
                voto[n] += peso.get(f, 0.5)
        L1 = sorted([n for n, _ in voto.most_common(6)])
        # L2 complementar: re-vota excluindo as dezenas de L1, com bonus novelty
        voto2 = Counter()
        for f, nums in fam.items():
            for n in nums:
                if n not in L1:
                    voto2[n] += peso.get(f, 0.5) * (1.5 if nov.get(f, 0) > 0.02 else 1.0)
        L2 = sorted([n for n, _ in voto2.most_common(6)])
        # completa L2 se faltou
        i = 1
        while len(L2) < 6 and i <= 60:
            if i not in L1 and i not in L2:
                L2.append(i)
            i += 1
        return L1, sorted(L2)

    # -------- backtest walk-forward (re-treina IA2 a cada bloco de 50)
    linhas_bt, ac1, ac2, acU = [], [], [], []
    ultimo_treino = -1
    for idx, c in enumerate(concs):
        if c < DESDE_BT:
            continue
        real = set(hist.get(c, []))
        linhas_conc = matriz.get(c)
        if not real or not linhas_conc:
            continue
        if idx - ultimo_treino >= 50:
            treinar_ate(idx)          # so passado
            ultimo_treino = idx
        scores, rg = prever(c)
        L1, L2 = compor_linhas(linhas_conc, scores)
        a1, a2 = len(set(L1) & real), len(set(L2) & real)
        au = len((set(L1) | set(L2)) & real)
        ac1.append(a1); ac2.append(a2); acU.append(au)
        linhas_bt.append({"concurso": c, "regime": rg,
                          **{f"L1_n{i+1}": L1[i] for i in range(6)},
                          **{f"L2_n{i+1}": L2[i] for i in range(6)},
                          "acertos_L1": a1, "acertos_L2": a2, "acertos_uniao": au})
    df_bt = pd.DataFrame(linhas_bt)
    stats = {"L1": float(np.mean(ac1)) if ac1 else 0,
             "L2": float(np.mean(ac2)) if ac2 else 0,
             "uniao": float(np.mean(acU)) if acU else 0,
             "n": len(ac1)}

    # -------- LINHA FINAL futura (usa TODO o historico da matriz)
    treinar_ate(len(concs))
    ultimo_c = concs[-1]
    proximo = max(hist.keys()) + 1
    scores_f, rg_f = prever(proximo)
    linhas_ult = matriz.get(ultimo_c, {})
    if not linhas_ult:          # fallback: usa o ultimo concurso com linhas
        for c in reversed(concs):
            if matriz.get(c):
                linhas_ult = matriz[c]
                break
    L1f, L2f = compor_linhas(linhas_ult, scores_f)

    # L3 consenso geral: dezenas mais votadas em TODOS os chutes finais recentes
    voto_g = Counter()
    for c in concs[-10:]:
        for nums in matriz.get(c, {}).values():
            voto_g.update(nums)
    L3f = sorted([n for n, _ in voto_g.most_common(6)])

    # -------- 10 SERIES mais proximas (linhas historicas recentes rankeadas)
    series = []
    for c in reversed(concs[-30:]):
        real = set(hist.get(c, []))
        for nome, nums in matriz.get(c, {}).items():
            ac = len(nums & real) if real else 0
            quase = sum(1 for n in real if n not in nums and (n-1 in nums or n+1 in nums)) if real else 0
            series.append({"origem": nome, "concurso": c,
                           "nums": sorted(nums), "acertos": ac, "quase": quase,
                           "score": ac + 0.5 * quase + nov.get(nome.split('#')[0], 0)})
    series.sort(key=lambda s: -s["score"])
    top10 = series[:10]

    return df_bt, stats, (L1f, L2f, L3f), rg_f, top10, proximo


# ================================================================= RESULTADOS.xlsx
def gravar_resultados(L123, top10, df_bt, stats, ia1, rg_f, proximo):
    from openpyxl import Workbook
    from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

    L1, L2, L3 = L123
    H = PatternFill("solid", start_color="1F4E79")
    G = PatternFill("solid", start_color="C6EFCE")
    Y = PatternFill("solid", start_color="FFF2CC")
    FW = Font(color="FFFFFF", bold=True, size=12)
    FB = Font(bold=True, size=14)
    CT = Alignment(horizontal="center", vertical="center")
    BD = Border(*(Side(style="thin", color="999999"),) * 4)

    wb = Workbook(); ws = wb.active; ws.title = "PRINCIPAL"

    ws.merge_cells("A1:G1")
    ws["A1"] = f"RESULTADOS — concurso alvo {proximo}  (regime previsto: {rg_f})"
    ws["A1"].fill = H; ws["A1"].font = FW; ws["A1"].alignment = CT
    ws.row_dimensions[1].height = 26

    # 3 linhas principais
    rot = [("L1 — REFINADA (META 3 IAs)", L1, G),
           ("L2 — COMPLEMENTAR (peças-chave)", L2, Y),
           ("L3 — CONSENSO GERAL", L3, PatternFill("solid", start_color="DDEBF7"))]
    for k, (nome, linha, fill) in enumerate(rot):
        r = 3 + k
        ws.cell(row=r, column=1, value=nome).font = Font(bold=True)
        for j, n in enumerate(linha, 2):
            cc = ws.cell(row=r, column=j, value=n)
            cc.fill = fill; cc.font = FB; cc.alignment = CT; cc.border = BD
        ws.row_dimensions[r].height = 24
    ws.cell(row=7, column=1,
            value=f"Backtest walk-forward ({stats['n']} concursos): L1={stats['L1']:.3f}/6  "
                  f"L2={stats['L2']:.3f}/6  Uniao={stats['uniao']:.3f}/6  (aleatorio 2 jogos ~ 1.20)"
            ).font = Font(italic=True, size=9)

    # 10 series ao lado (col I em diante)
    ws.cell(row=2, column=9, value="10 SERIES MAIS PROXIMAS (analise manual)").font = Font(bold=True)
    hdr = ["#", "origem", "conc", "n1", "n2", "n3", "n4", "n5", "n6", "ac", "quase", "score"]
    for j, h in enumerate(hdr):
        c = ws.cell(row=3, column=9 + j, value=h); c.fill = H; c.font = FW; c.alignment = CT
    for i, s in enumerate(top10, 1):
        r = 3 + i
        vals = [i, s["origem"], s["concurso"], *s["nums"], s["acertos"], s["quase"], round(s["score"], 2)]
        for j, v in enumerate(vals):
            c = ws.cell(row=r, column=9 + j, value=v); c.border = BD; c.alignment = CT
    for col, w in {1: 34, 9: 4, 10: 22, 11: 6}.items():
        ws.column_dimensions[get_column_letter(col)].width = w
    for col in range(2, 8):
        ws.column_dimensions[get_column_letter(col)].width = 6
    for col in range(12, 21):
        ws.column_dimensions[get_column_letter(col)].width = 5

    # aba ranking detalhado
    ws2 = wb.create_sheet("RANKING_10_SERIES")
    pd_rows = [{"rank": i + 1, "origem": s["origem"], "concurso": s["concurso"],
                **{f"n{k+1}": s["nums"][k] for k in range(6)},
                "acertos": s["acertos"], "quase": s["quase"], "score": round(s["score"], 3)}
               for i, s in enumerate(top10)]
    for j, h in enumerate(pd_rows[0].keys(), 1):
        ws2.cell(row=1, column=j, value=h).font = Font(bold=True)
    for i, row in enumerate(pd_rows, 2):
        for j, v in enumerate(row.values(), 1):
            ws2.cell(row=i, column=j, value=v)

    # aba backtest
    ws3 = wb.create_sheet("META_Backtest")
    if not df_bt.empty:
        for j, h in enumerate(df_bt.columns, 1):
            ws3.cell(row=1, column=j, value=h).font = Font(bold=True)
        for i, (_, row) in enumerate(df_bt.iterrows(), 2):
            for j, v in enumerate(row, 1):
                ws3.cell(row=i, column=j, value=v)

    # aba diagnostico honesto
    ws4 = wb.create_sheet("DIAGNOSTICO")
    linhas = [
        f"Gerado: {datetime.datetime.now():%Y-%m-%d %H:%M}",
        f"Concurso alvo: {proximo} | regime previsto: {rg_f}",
        "",
        "NOVELTY (dezenas exclusivas que sairam, por familia — IA Cega):",
    ]
    for f, v in sorted(ia1["novelty_rate"].items(), key=lambda kv: -kv[1])[:10]:
        linhas.append(f"  {f}: {v:.3f}/concurso")
    linhas += ["", "TOP DUPLAS COMPLEMENTARES (cobertura conjunta — IA Cega):"]
    for (a, b), v in ia1["top_duplas"][:6]:
        linhas.append(f"  {a} + {b}: {v}")
    linhas += ["", f"BACKTEST ({stats['n']} concursos desde {DESDE_BT}):",
               f"  L1={stats['L1']:.3f}/6  L2={stats['L2']:.3f}/6  Uniao={stats['uniao']:.3f}/6",
               "  Referencia aleatoria: 1 jogo=0.600, 2 jogos=1.200",
               "",
               "LEITURA HONESTA: a META amplifica o que os geradores reais trazem.",
               "Se a uniao ficar acima de 1.20 de forma consistente, ha sinal;",
               "se empatar, os ganhos sao de organizacao (funil 24->2), nao de previsao."]
    for i, t in enumerate(linhas, 1):
        ws4.cell(row=i, column=1, value=t)
    ws4.column_dimensions["A"].width = 90

    wb.save(RESULTADOS_X)
    log.info(f"RESULTADOS.xlsx salvo: {RESULTADOS_X}")

    # replica no CHUTES principal
    try:
        with pd.ExcelWriter(CHUTES, engine="openpyxl", mode="a", if_sheet_exists="replace") as w:
            pd.DataFrame([{"concurso_alvo": proximo, "linha": "L1_refinada",
                           **{f"n{i+1}": L1[i] for i in range(6)}},
                          {"concurso_alvo": proximo, "linha": "L2_complementar",
                           **{f"n{i+1}": L2[i] for i in range(6)}},
                          {"concurso_alvo": proximo, "linha": "L3_consenso",
                           **{f"n{i+1}": L3[i] for i in range(6)}}]).to_excel(
                w, sheet_name="META_3IAS_Final", index=False)
            if not df_bt.empty:
                df_bt.to_excel(w, sheet_name="META_3IAS_Backtest", index=False)
        import shutil
        shutil.copy2(CHUTES, os.path.join(RES_DIR, "CHUTES_MEGA_SENA.xlsx"))
    except Exception as e:
        log.warning(f"replicacao no CHUTES falhou: {e}")


# ================================================================= main
def main():
    log.info("=" * 60)
    log.info("META 3 IAs (15+9) + RESULTADOS.xlsx")
    log.info("=" * 60)
    hist = carregar_historico()
    ctx = carregar_contexto()
    matriz = carregar_matriz()
    concs = sorted(set(matriz) & set(hist))
    if len(concs) < 100:
        log.error(f"matriz insuficiente ({len(concs)} concursos). Rode MEGA ANALISE + LAB antes.")
        return 1
    n_linhas = int(np.mean([len(matriz[c]) for c in concs[-50:]]))
    log.info(f"Matriz: {len(concs)} concursos | ~{n_linhas} linhas/concurso (15+9)")

    log.info("IA 1 (Cega) — complementaridade/novelty...")
    ia1 = ia1_cega(matriz, hist, concs)
    top_nov = sorted(ia1["novelty_rate"].items(), key=lambda kv: -kv[1])[:3]
    log.info(f"  top novelty: {top_nov}")

    log.info("IA 2 (Contextual) — regimes (fase x premio)...")
    treinar_ate, prever, _ = ia2_contextual(matriz, hist, concs, ctx)

    log.info("IA 3 (Refinadora) — backtest + linha final...")
    df_bt, stats, L123, rg_f, top10, proximo = ia3_refinadora(
        matriz, hist, concs, ctx, ia1, treinar_ate, prever)
    log.info(f"  backtest: L1={stats['L1']:.3f} L2={stats['L2']:.3f} "
             f"uniao={stats['uniao']:.3f}/6 ({stats['n']} concursos; aleatorio 2 jogos=1.20)")
    log.info(f"  L1 FINAL ({proximo}): {L123[0]}")
    log.info(f"  L2 FINAL: {L123[1]}  |  L3 consenso: {L123[2]}")

    gravar_resultados(L123, top10, df_bt, stats, ia1, rg_f, proximo)
    log.info("CONCLUIDO — veja Resultado/RESULTADOS.xlsx")
    return 0


if __name__ == "__main__":
    sys.exit(main())
