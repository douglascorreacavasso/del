# -*- coding: utf-8 -*-
"""
mega_formula_5_polos_set_cover.py
==================================
EQUIPE DE PROBABILIDADE / CAOS / ASTRONOMIA — VARIACOES DE POLOS OPOSTOS

Roda DEPOIS de mega_formula_extras_combinador.py.

Implementa 5 estrategias matematicamente OPOSTAS para que, ao se jogar as 5
apostas, a UNIAO maximize a chance de cobrir os 6 numeros reais (principio
do "set-cover" descrito pelo usuario: chutes individualmente imprecisos mas
que juntos cobrem o sorteio).

Os 5 POLOS:

  POLO 1 — HOT (CONTINUIDADE)
      Hipotese fisica: lei dos grandes numeros viola a curto prazo —
      numeros quentes tendem a continuar quentes por inercia estatistica
      (clustering aleatorio).
      Formula: score = 0.55*freq_recente_60 + 0.30*(1 - atraso/50) + 0.15*freq_global
      Filosofia: APOSTA NA INERCIA.

  POLO 2 — COLD (REVERSAO A MEDIA)
      Hipotese fisica: regressao a media. Todo numero deve ser sorteado
      proporcionalmente no longo prazo — os "atrasados" devem voltar.
      Formula: score = 0.55*atraso/50 + 0.30*(1 - freq_recente/total_recente) + 0.15*(1 - freq_global)
      Filosofia: APOSTA NA REVERSAO.
      OPOSTO MATEMATICO do polo 1.

  POLO 3 — CAOS DETERMINISTICO
      Hipotese: padroes nao-lineares emergem da seed astral do dia (fasedalua,
      signo, paridades do concurso). Usa o mapeamento logistico (r=3.9, regime
      caotico) com seed derivada da assinatura astral para gerar uma trajetoria
      cujos atratores caem em [1,60].
      Filosofia: SAI DO CONSENSO — explora regioes que nem os dados nem as IAs
      apontam, mas que sao determinadas pela fisica do caos da data.

  POLO 4 — CONSENSO PESADO
      Hipotese: ensemble averaging — se as IAs do debate + Regra13 + VAR_A/B/C/D
      todas convergem num numero, ele tem chance real. Pega o top da uniao
      ponderada de todas as fontes.
      Filosofia: AGREGA INTELIGENCIA — o que muitos oraculos diferentes
      apontam dificilmente esta totalmente errado.

  POLO 5 — COMPLEMENTO SET-COVER
      Hipotese: o usuario observou que se o chute A acerta 2, B acerta 1, C
      acerta 2, D acerta 1, a UNIAO pode dar os 6 reais. Entao o polo 5 e
      desenhado para cobrir o que os polos 1-4 deixam de fora.
      Escolhe 6 numeros que (a) NAO estao em nenhum dos polos 1-4, e (b)
      historicamente co-ocorrem com os mais votados.
      Filosofia: GUARDA COSTAS — pega o complemento informacional dos outros 4.

SAIDA:
  dados_sena/CHUTES_MEGA_SENA.xlsx aba MegaFormula_5Polos
  Resultado/CHUTES_MEGA_SENA.xlsx  (copia)
  Resultado/relatorio_5polos.md    (texto explicando o raciocinio)

Roda standalone:
    python mega_formula_5_polos_set_cover.py
"""

from __future__ import annotations

# [REORG] cwd-fix — sobe um nivel se rodando direto, garante cwd na raiz do projeto
import os as _os_reorg
_os_reorg.chdir(_os_reorg.path.dirname(_os_reorg.path.dirname(_os_reorg.path.abspath(__file__))))


import os
import sys
import math
import logging
import datetime
from collections import Counter, defaultdict
from typing import Dict, List, Set, Tuple, Optional

try:
    import pandas as pd
    import numpy as np
    from openpyxl import load_workbook, Workbook
    from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
except ImportError as e:
    print(f"[ERRO] Dependencia faltando: {e}")
    sys.exit(1)


logging.basicConfig(level=logging.INFO, format="%(asctime)s [5polos] %(levelname)s: %(message)s")
log = logging.getLogger("mega_5polos")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # [REORG] sobe de src/ p/ raiz
DADOS_SENA_DIR    = os.path.join(BASE_DIR, "pre_processados", "dados_brutos")
DADOS_MOPS_DIR    = os.path.join(BASE_DIR, "pre_processados", "dados_formulas")
RESULTADO_DIR     = os.path.join(BASE_DIR, "Resultado")
HISTORICO_SIMPLES = os.path.join(DADOS_SENA_DIR, "historico_mega_sena.xlsx")
HIST_COMPLETO     = os.path.join(DADOS_MOPS_DIR, "mega_historico_completo.xlsx")
PALPITES_REGRA13  = os.path.join(DADOS_MOPS_DIR, "mega_palpites_regra13.xlsx")
CHUTES_XLSX       = os.path.join(DADOS_SENA_DIR, "CHUTES_MEGA_SENA.xlsx")

os.makedirs(RESULTADO_DIR, exist_ok=True)

# estilos
FILL_AMARELO    = PatternFill(start_color="FFFF00", end_color="FFFF00", fill_type="solid")
FILL_VERDE      = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
FILL_VERMELHO   = PatternFill(start_color="F8CBAD", end_color="F8CBAD", fill_type="solid")
FILL_AZUL       = PatternFill(start_color="BDD7EE", end_color="BDD7EE", fill_type="solid")
FILL_ROXO       = PatternFill(start_color="D9C2E9", end_color="D9C2E9", fill_type="solid")
FILL_LARANJA    = PatternFill(start_color="FFE699", end_color="FFE699", fill_type="solid")
FILL_HEADER     = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
FILL_BLOCO_TIT  = PatternFill(start_color="305496", end_color="305496", fill_type="solid")
FILL_INFO       = PatternFill(start_color="E7E6E6", end_color="E7E6E6", fill_type="solid")
FONT_HEADER     = Font(color="FFFFFF", bold=True, size=11)
FONT_TITULO     = Font(color="FFFFFF", bold=True, size=12)
FONT_BLOCO      = Font(color="FFFFFF", bold=True, size=11)
BORDA = Border(*(Side(style="thin", color="999999"),)*4)

# cores por polo (para colunas dos numeros)
COR_POLO = {
    1: FILL_VERMELHO,   # HOT = vermelho (quente)
    2: FILL_AZUL,       # COLD = azul (frio)
    3: FILL_ROXO,       # CAOS = roxo (misterio)
    4: FILL_VERDE,      # CONSENSO = verde (confianca)
    5: FILL_LARANJA,    # COMPLEMENTO = laranja (cobertura)
}


# ====================================================================== #
#  LEITURA DE DADOS (compartilha logica com o combinador)                #
# ====================================================================== #
def carregar_historico() -> Tuple[Dict[int, Set[int]], pd.DataFrame, Dict[int, bool]]:
    if not os.path.exists(HISTORICO_SIMPLES):
        return {}, pd.DataFrame(), {}

    df = pd.read_excel(HISTORICO_SIMPLES, engine="openpyxl")
    hist: Dict[int, Set[int]] = {}
    acum: Dict[int, bool] = {}

    for _, r in df.iterrows():
        try:
            conc = int(r["Concurso"])
        except Exception:
            continue
        nums: Set[int] = set()
        ns = r.get("Números Sorteados", "")
        if isinstance(ns, str):
            nums = {int(t.strip()) for t in ns.replace(";", ",").split(",") if t.strip().isdigit() and 1 <= int(t.strip()) <= 60}
        if len(nums) == 6:
            hist[conc] = nums
            g6 = r.get("Ganhadores 6 acertos", None)
            try:
                acum[conc] = (int(g6) == 0) if pd.notna(g6) else False
            except Exception:
                acum[conc] = False
    return hist, df, acum


def carregar_chutes_disponiveis() -> List[Tuple[int, List[int], str]]:
    """Le todos os chutes recentes do debate IA + Regra13."""
    chutes: List[Tuple[int, List[int], str]] = []

    # debate IA
    if os.path.exists(CHUTES_XLSX):
        try:
            xls = pd.ExcelFile(CHUTES_XLSX, engine="openpyxl")
            if "DATASET1" in xls.sheet_names:
                df_d = xls.parse("DATASET1").sort_values("concurso", ascending=False).head(500)
                for _, r in df_d.iterrows():
                    try:
                        conc = int(r["concurso"])
                        nums = sorted({int(r[f"n{i}"]) for i in range(1, 7) if pd.notna(r[f"n{i}"])})
                        if len(nums) == 6:
                            chutes.append((conc, nums, f"Debate_{r.get('nome_gerador','?')}"))
                    except Exception:
                        pass
        except Exception as e:
            log.warning(f"Erro lendo debate IA: {e}")

    # Regra13
    if os.path.exists(PALPITES_REGRA13):
        try:
            xls = pd.ExcelFile(PALPITES_REGRA13, engine="openpyxl")
            for aba, prefixo in [("Palpites_Periodo", "Palpite1_P"), ("Palpites_AI", "Palpite2_P")]:
                if aba in xls.sheet_names:
                    df_r = xls.parse(aba)
                    pcols = [f"{prefixo}{i}" for i in range(1, 7)]
                    if all(c in df_r.columns for c in pcols):
                        for _, r in df_r.iterrows():
                            try:
                                conc = int(r["Concurso"])
                                nums = sorted({int(r[c]) for c in pcols if pd.notna(r[c])})
                                if len(nums) == 6:
                                    chutes.append((conc, nums, aba))
                            except Exception:
                                pass
        except Exception as e:
            log.warning(f"Erro lendo Regra13: {e}")

    return chutes


# ====================================================================== #
#  ANALISE EMPIRICA DO SET-COVER HISTORICO                                #
# ====================================================================== #
def analise_set_cover_historica(
    hist: Dict[int, Set[int]],
    chutes: List[Tuple[int, List[int], str]],
) -> Dict:
    """
    Para cada concurso passado com chutes disponiveis:
      1) calcula greedy set-cover (subset minimo que cobre os 6 reais)
      2) acumula estatisticas sobre as caracteristicas dos chutes do cover
    """
    log.info("Analisando set-cover historico...")

    chutes_por_conc: Dict[int, List[Set[int]]] = defaultdict(list)
    for conc, nums, _ in chutes:
        if conc in hist:
            chutes_por_conc[conc].append(set(nums))

    coberturas = []
    n_chutes_p_cover = []
    cobertura_por_n: Counter = Counter()   # quantas vezes cada numero foi "coberto"
    aparicao_nos_covers: Counter = Counter()  # frequencia de cada n no set-cover greedy
    estats_chutes_cover: List[Dict] = []

    for conc, chutes_lista in chutes_por_conc.items():
        real = hist[conc]
        nao_cob = set(real)
        chutes_loc = list(chutes_lista)
        cover_atual: List[Set[int]] = []

        while nao_cob and chutes_loc:
            melhor = max(chutes_loc, key=lambda c: len(c & nao_cob))
            ganho = melhor & nao_cob
            if not ganho:
                break
            cover_atual.append(melhor)
            for n in ganho:
                cobertura_por_n[n] += 1
            nao_cob -= ganho
            chutes_loc.remove(melhor)

        coberturas.append(6 - len(nao_cob))
        n_chutes_p_cover.append(len(cover_atual))

        # caracteriza cada chute do cover: soma, paridade, espalhamento
        for chute in cover_atual:
            nl = sorted(chute)
            estats_chutes_cover.append({
                "soma": sum(nl),
                "pares": sum(1 for n in nl if n % 2 == 0),
                "amplitude": max(nl) - min(nl),
                "media_zonas": len({((n - 1) // 10) for n in nl}),
            })
            for n in nl:
                aparicao_nos_covers[n] += 1

    return {
        "total_concursos": len(chutes_por_conc),
        "cobertura_media": (sum(coberturas) / len(coberturas)) if coberturas else 0,
        "mediana_n_chutes_cover": sorted(n_chutes_p_cover)[len(n_chutes_p_cover) // 2] if n_chutes_p_cover else 0,
        "max_n_chutes_cover": max(n_chutes_p_cover) if n_chutes_p_cover else 0,
        "cobertura_por_n": cobertura_por_n,
        "aparicao_nos_covers": aparicao_nos_covers,
        "estats_chutes_cover": estats_chutes_cover,
    }


# ====================================================================== #
#  FEATURES DE PADRAO                                                     #
# ====================================================================== #
def calcular_features(hist: Dict[int, Set[int]], df_hist_completo: Optional[pd.DataFrame]) -> Dict:
    freq_global: Counter = Counter()
    for nums in hist.values():
        freq_global.update(nums)

    concs_ord = sorted(hist.keys(), reverse=True)
    ultimos60 = concs_ord[:60]
    freq_recente: Counter = Counter()
    for c in ultimos60:
        freq_recente.update(hist[c])

    atraso: Dict[int, int] = {n: 999 for n in range(1, 61)}
    for n in range(1, 61):
        for i, c in enumerate(concs_ord):
            if n in hist[c]:
                atraso[n] = i
                break

    coocor: Dict[Tuple[int, int], int] = {}
    for nums in hist.values():
        nl = sorted(nums)
        for i in range(len(nl)):
            for j in range(i + 1, len(nl)):
                k = (nl[i], nl[j])
                coocor[k] = coocor.get(k, 0) + 1

    # assinatura astral do ULTIMO concurso (para seed do caos)
    assinatura_astral = None
    if df_hist_completo is not None and not df_hist_completo.empty:
        try:
            ultimo = df_hist_completo.sort_values("Concurso", ascending=False).iloc[0]
            valores = []
            for col in ["fasedalua", "percentualiluminado", "energialunar", "angulolunar", "idadedalua", "signosolar"]:
                if col in df_hist_completo.columns:
                    try:
                        v = float(ultimo[col])
                        if not math.isnan(v):
                            valores.append(v)
                    except Exception:
                        pass
            if valores:
                assinatura_astral = valores
        except Exception:
            pass

    return {
        "freq_global": freq_global,
        "freq_recente": freq_recente,
        "atraso": atraso,
        "coocor": coocor,
        "total_sorteios": len(hist),
        "concs_recentes": len(ultimos60),
        "assinatura_astral": assinatura_astral,
    }


# ====================================================================== #
#  POLO 1 — HOT (CONTINUIDADE)                                            #
# ====================================================================== #
def polo_1_hot(feats: Dict) -> List[int]:
    scores: Dict[int, float] = {}
    fr_max = max(feats["freq_recente"].values(), default=1) or 1
    fg_max = max(feats["freq_global"].values(), default=1) or 1
    for n in range(1, 61):
        fr = feats["freq_recente"].get(n, 0) / fr_max
        at = 1.0 - min(feats["atraso"].get(n, 99), 50) / 50.0  # atraso baixo => 1
        fg = feats["freq_global"].get(n, 0) / fg_max
        scores[n] = 0.55 * fr + 0.30 * at + 0.15 * fg
    top = sorted(range(1, 61), key=lambda n: -scores[n])[:6]
    return sorted(top)


# ====================================================================== #
#  POLO 2 — COLD (REVERSAO A MEDIA)                                       #
# ====================================================================== #
def polo_2_cold(feats: Dict) -> List[int]:
    scores: Dict[int, float] = {}
    fr_max = max(feats["freq_recente"].values(), default=1) or 1
    fg_max = max(feats["freq_global"].values(), default=1) or 1
    for n in range(1, 61):
        at = min(feats["atraso"].get(n, 99), 50) / 50.0  # atraso alto => 1
        fr_inv = 1.0 - (feats["freq_recente"].get(n, 0) / fr_max)
        fg_inv = 1.0 - (feats["freq_global"].get(n, 0) / fg_max)
        scores[n] = 0.55 * at + 0.30 * fr_inv + 0.15 * fg_inv
    top = sorted(range(1, 61), key=lambda n: -scores[n])[:6]
    return sorted(top)


# ====================================================================== #
#  POLO 3 — CAOS DETERMINISTICO (mapa logistico)                          #
# ====================================================================== #
def polo_3_caos(feats: Dict, dia_alvo: int, proximo_concurso: int) -> List[int]:
    """
    Mapa logistico x_{n+1} = r * x_n * (1 - x_n)  com r=3.9 (regime caotico).
    Seed: derivada da assinatura astral + dia + concurso.
    Atratores convertidos para [1,60].
    """
    sinais = list(feats.get("assinatura_astral") or [])
    sinais += [proximo_concurso % 7, proximo_concurso % 14, proximo_concurso % 28, dia_alvo]

    seed = sum(abs(float(x)) for x in sinais) % 1.0
    if seed == 0:
        seed = 0.314159

    r = 3.9
    x = seed
    # descarta transiente
    for _ in range(200):
        x = r * x * (1.0 - x)

    candidatos: List[int] = []
    vistos: Set[int] = set()
    while len(candidatos) < 6:
        x = r * x * (1.0 - x)
        n = int(x * 60) + 1
        n = max(1, min(60, n))
        if n not in vistos:
            candidatos.append(n)
            vistos.add(n)
        # safety
        if len(vistos) >= 60:
            break

    return sorted(candidatos)


# ====================================================================== #
#  POLO 4 — CONSENSO PESADO (ensemble averaging)                          #
# ====================================================================== #
def polo_4_consenso(
    chutes: List[Tuple[int, List[int], str]],
    feats: Dict,
    set_cover_aparicao: Counter,
) -> List[int]:
    """
    Pondera 3 fontes:
      - votos do debate IA (freq nos chutes recentes)
      - aparicao no set-cover historico (numeros que historicamente APARECEM
        nos chutes minimos que cobrem o real — sao "uteis")
      - freq global (consistencia de longo prazo)
    """
    fg_max = max(feats["freq_global"].values(), default=1) or 1
    sc_max = max(set_cover_aparicao.values(), default=1) or 1

    # votos do debate (top 200 chutes mais recentes ja vem por carregar_chutes)
    votos: Counter = Counter()
    for _, nums, _ in chutes[:300]:
        votos.update(nums)
    v_max = max(votos.values(), default=1) or 1

    scores: Dict[int, float] = {}
    for n in range(1, 61):
        v = votos.get(n, 0) / v_max
        sc = set_cover_aparicao.get(n, 0) / sc_max
        fg = feats["freq_global"].get(n, 0) / fg_max
        scores[n] = 0.50 * v + 0.30 * sc + 0.20 * fg

    top = sorted(range(1, 61), key=lambda n: -scores[n])[:6]
    return sorted(top)


# ====================================================================== #
#  POLO 5 — COMPLEMENTO SET-COVER                                         #
# ====================================================================== #
def polo_5_complemento(
    polos_1_a_4: List[List[int]],
    feats: Dict,
    set_cover_aparicao: Counter,
) -> List[int]:
    """
    Estrategia da union maximization:
      1) pega o complemento de tudo que ja foi escolhido pelos polos 1-4
      2) entre os ausentes, escolhe 6 que (a) tenham aparicao alta no set-cover
         historico, (b) tenham co-ocorrencia alta com os ja escolhidos
    """
    ja_escolhidos: Set[int] = set()
    for polo in polos_1_a_4:
        ja_escolhidos.update(polo)

    ausentes = [n for n in range(1, 61) if n not in ja_escolhidos]

    if len(ausentes) < 6:
        # caso degenerado: completa com qualquer
        return sorted(ausentes + [n for n in range(1, 61) if n not in ausentes][:6 - len(ausentes)])[:6]

    sc_max = max(set_cover_aparicao.values(), default=1) or 1

    scores: Dict[int, float] = {}
    for n in ausentes:
        sc = set_cover_aparicao.get(n, 0) / sc_max
        # media de co-ocorrencia com os ja escolhidos
        soma_co = 0
        for m in ja_escolhidos:
            par = (min(n, m), max(n, m))
            soma_co += feats["coocor"].get(par, 0)
        co_norm = soma_co / max(len(ja_escolhidos), 1) / max(feats["total_sorteios"], 1)
        scores[n] = 0.60 * sc + 0.40 * co_norm

    top = sorted(ausentes, key=lambda n: -scores[n])[:6]
    return sorted(top)


# ====================================================================== #
#  CALCULO DO PROXIMO SORTEIO                                              #
# ====================================================================== #
def calcular_proximo(hist: Dict[int, Set[int]], df_hist: pd.DataFrame, acum: Dict[int, bool]) -> Tuple[int, datetime.date, int, bool]:
    if not hist:
        hoje = datetime.date.today()
        return 1, hoje, 5, False
    ultimo = max(hist.keys())
    proximo = ultimo + 1

    data_ultima = None
    if "Data Sorteio" in df_hist.columns:
        try:
            row = df_hist.sort_values("Concurso", ascending=False).iloc[0]
            d = pd.to_datetime(row["Data Sorteio"], dayfirst=True, errors="coerce")
            if pd.notna(d):
                data_ultima = d.date() if hasattr(d, "date") else d
        except Exception:
            pass
    if data_ultima is None:
        data_ultima = datetime.date.today()

    data_proxima = data_ultima
    for delta in range(1, 8):
        d = data_ultima + datetime.timedelta(days=delta)
        if d.weekday() in (1, 5):
            data_proxima = d
            break

    return proximo, data_proxima, data_proxima.weekday(), bool(acum.get(ultimo, False))


# ====================================================================== #
#  GRAVACAO NO EXCEL                                                      #
# ====================================================================== #
def gravar_aba_5polos(
    polos: List[Tuple[str, List[int], str, str]],
    cobertura_uniao: int,
    set_cover_stats: Dict,
    hist: Dict[int, Set[int]],
    proximo: int,
    data_proxima: datetime.date,
    dia_alvo: int,
    eh_pos_acum: bool,
):
    """Cria a aba MegaFormula_5Polos."""
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    dias_nome = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sab", "Dom"]

    if os.path.exists(CHUTES_XLSX):
        wb = load_workbook(CHUTES_XLSX)
    else:
        wb = Workbook()
        if "Sheet" in wb.sheetnames:
            del wb["Sheet"]

    ABA = "MegaFormula_5Polos"
    if ABA in wb.sheetnames:
        del wb[ABA]
    ws = wb.create_sheet(ABA, 0)

    # --- titulo ---
    ws.merge_cells("A1:L1")
    ws["A1"] = (f"MEGA FORMULA — 5 POLOS OPOSTOS  |  {ts}  |  "
                f"Proximo: {dias_nome[dia_alvo]} {data_proxima.strftime('%d/%m/%Y')}  |  "
                f"Concurso {proximo}  |  Pos-acum: {'SIM' if eh_pos_acum else 'NAO'}")
    ws["A1"].font = FONT_TITULO
    ws["A1"].fill = FILL_HEADER
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 28

    # --- linha 2: explicacao das cores ---
    ws.merge_cells("A2:L2")
    ws["A2"] = (
        "Cores por polo: VERMELHO=HOT(quente)  AZUL=COLD(frio)  ROXO=CAOS  VERDE=CONSENSO  LARANJA=COMPLEMENTO. "
        "AMARELO no backtest = numero que ja saiu. "
        f"Cobertura empirica da uniao (5 polos): {cobertura_uniao} numeros distintos cobertos."
    )
    ws["A2"].font = Font(italic=True)
    ws["A2"].fill = FILL_INFO
    ws["A2"].alignment = Alignment(horizontal="center", wrap_text=True)
    ws.row_dimensions[2].height = 32

    # --- linha 3: estats do set-cover historico ---
    ws.merge_cells("A3:L3")
    ws["A3"] = (
        f"Set-cover historico — {set_cover_stats['total_concursos']} concursos analisados: "
        f"cobertura media {set_cover_stats['cobertura_media']:.2f}/6 numeros reais; "
        f"mediana de {set_cover_stats['mediana_n_chutes_cover']} chutes para cobrir tudo que e cobrivel "
        f"(max {set_cover_stats['max_n_chutes_cover']})."
    )
    ws["A3"].font = Font(italic=True, color="555555")
    ws["A3"].fill = FILL_INFO
    ws["A3"].alignment = Alignment(horizontal="center", wrap_text=True)
    ws.row_dimensions[3].height = 28

    # --- linha 4: cabecalho ---
    headers = ["Polo", "Codinome", "Filosofia", "N1", "N2", "N3", "N4", "N5", "N6", "Concurso Alvo", "Pos-acum", "Timestamp"]
    for col_i, h in enumerate(headers, 1):
        c = ws.cell(row=4, column=col_i, value=h)
        c.fill = FILL_HEADER
        c.font = FONT_HEADER
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = BORDA
    ws.row_dimensions[4].height = 32

    # --- linhas 5 a 9: os 5 polos ---
    row = 5
    for i, (codinome, nums, filosofia, polo_num) in enumerate(polos, 1):
        ws.cell(row=row, column=1, value=f"POLO {i}")
        ws.cell(row=row, column=2, value=codinome)
        ws.cell(row=row, column=3, value=filosofia)
        for j, n in enumerate(nums, 4):
            c = ws.cell(row=row, column=j, value=n)
            c.fill = COR_POLO.get(i, FILL_VERDE)
            c.font = Font(bold=True, size=12)
        ws.cell(row=row, column=10, value=proximo)
        ws.cell(row=row, column=11, value="SIM" if eh_pos_acum else "NAO")
        ws.cell(row=row, column=12, value=ts)
        for col_i in range(1, 13):
            ws.cell(row=row, column=col_i).border = BORDA
            ws.cell(row=row, column=col_i).alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.row_dimensions[row].height = 28
        row += 1

    # --- linha 10: separador ---
    row += 1

    # --- BLOCO UNIAO ---
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=12)
    ws.cell(row=row, column=1, value=f"UNIAO DOS 5 POLOS — {cobertura_uniao} numeros distintos cobertos no proximo sorteio").fill = FILL_BLOCO_TIT
    ws.cell(row=row, column=1).font = FONT_BLOCO
    ws.cell(row=row, column=1).alignment = Alignment(horizontal="center")
    row += 1

    todos_nums: Set[int] = set()
    cor_de_origem: Dict[int, int] = {}
    for i, (_, nums, _, _) in enumerate(polos, 1):
        for n in nums:
            if n not in cor_de_origem:
                cor_de_origem[n] = i
            todos_nums.add(n)

    nums_ord = sorted(todos_nums)
    ws.cell(row=row, column=1, value="Todos numeros distintos:").font = Font(bold=True)
    ws.cell(row=row, column=2, value=", ".join(str(n) for n in nums_ord))
    ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=12)
    row += 1

    ws.cell(row=row, column=1, value="Grid visual:").font = Font(bold=True)
    row += 1

    # grid 6x10 visual
    for linha_g in range(6):
        for col_g in range(10):
            n = linha_g * 10 + col_g + 1
            c = ws.cell(row=row + linha_g, column=col_g + 2, value=n)
            c.alignment = Alignment(horizontal="center")
            c.border = BORDA
            if n in cor_de_origem:
                c.fill = COR_POLO[cor_de_origem[n]]
                c.font = Font(bold=True)

    row += 7

    # --- BACKTEST: se um dos polos cobrir bem o ultimo sorteio ---
    if hist:
        ultimo = max(hist.keys())
        real = hist[ultimo]
        ws.cell(row=row, column=1, value=f"BACKTEST contra concurso {ultimo} (ultimo conhecido)").font = Font(bold=True)
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=12)
        ws.cell(row=row, column=1).fill = FILL_BLOCO_TIT
        ws.cell(row=row, column=1).font = FONT_BLOCO
        ws.cell(row=row, column=1).alignment = Alignment(horizontal="center")
        row += 1

        ws.cell(row=row, column=1, value=f"Sorteio real ({ultimo}):").font = Font(bold=True)
        ws.cell(row=row, column=2, value=", ".join(f"{n:02d}" for n in sorted(real)))
        row += 1

        for i, (codinome, nums, _, _) in enumerate(polos, 1):
            acertos = len(set(nums) & real)
            ws.cell(row=row, column=1, value=f"POLO {i} ({codinome}):")
            for j, n in enumerate(nums, 2):
                c = ws.cell(row=row, column=j, value=n)
                c.alignment = Alignment(horizontal="center")
                c.border = BORDA
                if n in real:
                    c.fill = FILL_AMARELO
                    c.font = Font(bold=True)
            ws.cell(row=row, column=8, value=f"{acertos}/6 acertos")
            row += 1

        uniao = set()
        for _, nums, _, _ in polos:
            uniao.update(nums)
        acertos_uniao = len(uniao & real)
        ws.cell(row=row, column=1, value="UNIAO dos 5 polos:").font = Font(bold=True)
        ws.cell(row=row, column=2, value=f"{acertos_uniao}/6 numeros reais cobertos pela uniao das 5 apostas")
        if acertos_uniao == 6:
            ws.cell(row=row, column=2).fill = FILL_VERDE
            ws.cell(row=row, column=2).font = Font(bold=True, color="00B050")

    # --- larguras ---
    larguras = {1: 8, 2: 14, 3: 38, 4: 6, 5: 6, 6: 6, 7: 6, 8: 6, 9: 6, 10: 14, 11: 10, 12: 20}
    for col_i, w in larguras.items():
        ws.column_dimensions[get_column_letter(col_i)].width = w

    ws.freeze_panes = "A5"
    wb.save(CHUTES_XLSX)
    log.info(f"Aba '{ABA}' salva em {CHUTES_XLSX}")

    try:
        import shutil
        destino = os.path.join(RESULTADO_DIR, "CHUTES_MEGA_SENA.xlsx")
        shutil.copy2(CHUTES_XLSX, destino)
        log.info(f"Copia salva em {destino}")
    except Exception as e:
        log.warning(f"Falha copiando: {e}")


def gerar_relatorio_markdown(polos, set_cover_stats, proximo, dia_alvo, data_proxima, eh_pos_acum, hist):
    """Gera Resultado/relatorio_5polos.md com o raciocinio completo."""
    dias_nome = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sab", "Dom"]
    md_path = os.path.join(RESULTADO_DIR, "relatorio_5polos.md")
    uniao = set()
    for _, nums, _, _ in polos:
        uniao.update(nums)

    md = []
    md.append("# Relatorio Mega Formula — 5 Polos Opostos")
    md.append("")
    md.append(f"**Gerado:** {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    md.append(f"**Proximo sorteio:** {dias_nome[dia_alvo]} {data_proxima.strftime('%d/%m/%Y')} — concurso {proximo}")
    md.append(f"**Pos-acumulado:** {'SIM' if eh_pos_acum else 'NAO'}")
    md.append("")
    md.append("## Set-cover historico (validacao empirica)")
    md.append("")
    md.append(f"- Concursos analisados: **{set_cover_stats['total_concursos']}**")
    md.append(f"- Cobertura media do sorteio real pela uniao dos chutes existentes: **{set_cover_stats['cobertura_media']:.2f}/6** numeros")
    md.append(f"- Mediana de chutes necessarios para cobrir tudo cobrivel: **{set_cover_stats['mediana_n_chutes_cover']}**")
    md.append(f"- Maximo de chutes no set-cover de um concurso: **{set_cover_stats['max_n_chutes_cover']}**")
    md.append("")
    md.append("Interpretacao: quando os chutes tem diversidade suficiente (caso de alguns concursos onde 4 chutes cobriram os 6 reais), o principio set-cover funciona. Por isso a estrategia de 5 polos opostos: garantir diversidade maxima.")
    md.append("")
    md.append("## Os 5 polos")
    md.append("")
    for i, (codinome, nums, filosofia, _) in enumerate(polos, 1):
        md.append(f"### POLO {i} — {codinome}")
        md.append("")
        md.append(f"**Filosofia:** {filosofia}")
        md.append("")
        md.append(f"**Numeros:** {', '.join(f'{n:02d}' for n in nums)}")
        md.append("")

    md.append("## Uniao dos 5 polos")
    md.append("")
    md.append(f"**{len(uniao)} numeros distintos cobertos:** {', '.join(f'{n:02d}' for n in sorted(uniao))}")
    md.append("")
    md.append("Cada uma das 5 apostas e um jogo valido de 6 numeros. Jogadas em conjunto, esses 5 jogos espalham apostas em diferentes filosofias para maximizar a chance de cobertura dos 6 reais via set-cover.")
    md.append("")

    if hist:
        ultimo = max(hist.keys())
        real = hist[ultimo]
        acertos_uniao = len(uniao & real)
        md.append(f"## Backtest contra concurso {ultimo}")
        md.append("")
        md.append(f"Sorteio real: {', '.join(f'{n:02d}' for n in sorted(real))}")
        md.append("")
        md.append("| Polo | Codinome | Acertos | Numeros do polo |")
        md.append("|---|---|---|---|")
        for i, (codinome, nums, _, _) in enumerate(polos, 1):
            acertos = len(set(nums) & real)
            md.append(f"| {i} | {codinome} | **{acertos}/6** | {', '.join(f'{n:02d}' for n in nums)} |")
        md.append(f"\n**Cobertura pela UNIAO dos 5 polos:** {acertos_uniao}/6 numeros reais")

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    log.info(f"Relatorio salvo em {md_path}")


# ====================================================================== #
#  MAIN                                                                   #
# ====================================================================== #
def main() -> int:
    log.info("=" * 64)
    log.info("MEGA FORMULA — 5 POLOS OPOSTOS + SET-COVER")
    log.info("=" * 64)

    hist, df_hist, acum = carregar_historico()
    if not hist:
        log.error("Sem historico — abortando")
        return 1

    df_hc = None
    if os.path.exists(HIST_COMPLETO):
        try:
            df_hc = pd.read_excel(HIST_COMPLETO, sheet_name=0, engine="openpyxl")
        except Exception:
            df_hc = None

    proximo, data_proxima, dia_alvo, eh_pos_acum = calcular_proximo(hist, df_hist, acum)
    log.info(f"Proximo: concurso {proximo}, dia {dia_alvo}, pos-acum: {eh_pos_acum}")

    chutes = carregar_chutes_disponiveis()
    log.info(f"Chutes carregados: {len(chutes)}")

    set_cover_stats = analise_set_cover_historica(hist, chutes)
    log.info(f"Set-cover historico: {set_cover_stats['cobertura_media']:.2f}/6 cobertura media em {set_cover_stats['total_concursos']} concursos")

    feats = calcular_features(hist, df_hc)

    # gera os 5 polos
    p1 = polo_1_hot(feats)
    p2 = polo_2_cold(feats)
    p3 = polo_3_caos(feats, dia_alvo, proximo)
    p4 = polo_4_consenso(chutes, feats, set_cover_stats["aparicao_nos_covers"])
    p5 = polo_5_complemento([p1, p2, p3, p4], feats, set_cover_stats["aparicao_nos_covers"])

    log.info(f"POLO 1 HOT:         {p1}")
    log.info(f"POLO 2 COLD:        {p2}")
    log.info(f"POLO 3 CAOS:        {p3}")
    log.info(f"POLO 4 CONSENSO:    {p4}")
    log.info(f"POLO 5 COMPLEMENTO: {p5}")

    uniao = set(p1) | set(p2) | set(p3) | set(p4) | set(p5)
    log.info(f"UNIAO: {len(uniao)} numeros distintos: {sorted(uniao)}")

    polos = [
        ("HOT",         p1, "Aposta na inercia: quente continua quente. Top freq recente + atraso baixo + freq global.", 1),
        ("COLD",        p2, "Aposta na reversao a media: o que esta esquecido tende a voltar. Top atraso + inv freq recente.", 2),
        ("CAOS",        p3, "Mapa logistico (r=3.9) seeded pela assinatura astral. Sai do consenso.", 3),
        ("CONSENSO",    p4, "Ensemble averaging: votos do debate IA + aparicao set-cover historico + freq global.", 4),
        ("COMPLEMENTO", p5, "Cobre o que polos 1-4 deixam de fora, priorizando co-ocorrencia e aparicao set-cover.", 5),
    ]

    gravar_aba_5polos(polos, len(uniao), set_cover_stats, hist, proximo, data_proxima, dia_alvo, eh_pos_acum)
    gerar_relatorio_markdown(polos, set_cover_stats, proximo, dia_alvo, data_proxima, eh_pos_acum, hist)

    log.info("=" * 64)
    log.info("5 POLOS — CONCLUIDO")
    log.info("=" * 64)
    return 0


if __name__ == "__main__":
    sys.exit(main())
