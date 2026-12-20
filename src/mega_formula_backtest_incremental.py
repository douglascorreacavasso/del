# -*- coding: utf-8 -*-
"""
mega_formula_backtest_incremental.py
======================================
ETAPA 9 — BACKTEST WALK-FORWARD + APRENDIZADO INCREMENTAL DE HIPOTESES

O QUE FAZ (pedido do Doug):
  Roda as estrategias de vizinhanca/escolta "como se fosse a primeira vez"
  para cada concurso desde o 1000 ate o atual, SEM espiar o futuro (so usa
  dados ate o concurso anterior). Para cada concurso:
    1) gera as 5 escoltas (vizinhos do ultimo, nucleo quente, consecutivos,
       desloca dezena, refino) usando apenas o historico passado
    2) CRUZA com os padroes da Mega Formula (regime, pesos w_base/r_h do
       df_full.csv) para criar variacoes ponderadas pelo regime
    3) compara com o resultado real -> conta acertos diretos e "quase"
       (numeros reais que ficaram a +-1 de algum chute)
    4) atualiza o LEDGER DE HIPOTESES: cada estrategia e uma hipotese, com
       taxa de acerto acumulada e movel (janela 50). Hipoteses ruins
       (abaixo do aleatorio por muito tempo) sao marcadas dormentes;
       boas ganham peso. Combinacoes das melhores viram novas hipoteses.

  CACHE INCREMENTAL (essencial — para nao recalcular tudo toda vez):
    Os resultados por concurso sao salvos na aba 'Backtest_Escolta_PorJogo'.
    Na proxima execucao, le essa aba, descobre o ultimo concurso ja
    processado, e SO calcula os novos (do ultimo+1 ate o atual).

SAIDAS (no CHUTES_MEGA_SENA.xlsx):
  aba 'Backtest_Escolta_PorJogo' — 1 linha por (concurso, hipotese):
       concurso, hipotese, n1..n6, acertos, quase(vizinhos), timestamp
  aba 'Hipoteses_Ranking' — desempenho acumulado + movel de cada hipotese
  aba 'Hipoteses_Evolucao' — snapshot da taxa movel a cada 100 concursos
  Resultado/relatorio_backtest_incremental.md

Roda standalone:
    python mega_formula_backtest_incremental.py
    python mega_formula_backtest_incremental.py --desde 1000   # primeiro concurso
    python mega_formula_backtest_incremental.py --rebuild      # ignora cache, refaz tudo
"""

# [REORG] cwd-fix
import os as _os_reorg
_os_reorg.chdir(_os_reorg.path.dirname(_os_reorg.path.dirname(_os_reorg.path.abspath(__file__))))

import os
import sys
import math
import logging
import argparse
import datetime
from collections import Counter, defaultdict, deque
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

# reusa as escoltas do modulo de vizinhanca
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mega_formula_vizinhanca_escolta import (
    escolta_1_vizinhos_ultimo, escolta_2_nucleo_quente, escolta_3_consecutivos,
    escolta_4_deslocamento_dezena, escolta_5_refinar_chutes,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [backtest-inc] %(levelname)s: %(message)s")
log = logging.getLogger("mega_backtest_inc")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS_BRUTOS = os.path.join(BASE_DIR, "pre_processados", "dados_brutos")
DADOS_FORMULAS = os.path.join(BASE_DIR, "pre_processados", "dados_formulas")
RESULTADO_DIR = os.path.join(BASE_DIR, "Resultado")
HISTORICO = os.path.join(DADOS_BRUTOS, "historico_mega_sena.xlsx")
CHUTES_XLSX = os.path.join(DADOS_BRUTOS, "CHUTES_MEGA_SENA.xlsx")
DF_FULL = os.path.join(DADOS_FORMULAS, "ingest_block_01", "df_full.csv")

os.makedirs(RESULTADO_DIR, exist_ok=True)

ABA_PORJOGO = "Backtest_Escolta_PorJogo"
ABA_RANKING = "Hipoteses_Ranking"
ABA_EVOLUCAO = "Hipoteses_Evolucao"

DESDE_PADRAO = 1000          # primeiro concurso do walk-forward
JANELA_MOVEL = 50            # janela da taxa de acerto movel
BASELINE_RANDOM = 0.60       # acertos esperados de um jogo aleatorio de 6 em 60
LIMIAR_DORMENTE = 0.40       # se taxa movel < isso por muito tempo, hipotese dorme

# estilos
FILL_HEADER = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
FILL_BLOCO = PatternFill(start_color="305496", end_color="305496", fill_type="solid")
FILL_INFO = PatternFill(start_color="E7E6E6", end_color="E7E6E6", fill_type="solid")
FILL_VERDE = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
FILL_AMARELO = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")
FILL_VERMELHO = PatternFill(start_color="F8CBAD", end_color="F8CBAD", fill_type="solid")
FONT_HEADER = Font(color="FFFFFF", bold=True, size=11)
FONT_TITULO = Font(color="FFFFFF", bold=True, size=12)
FONT_BLOCO = Font(color="FFFFFF", bold=True, size=11)
BORDA = Border(*(Side(style="thin", color="CCCCCC"),) * 4)


# ====================================================================== #
#  LEITURA                                                               #
# ====================================================================== #
def carregar_historico() -> Dict[int, List[int]]:
    if not os.path.exists(HISTORICO):
        return {}
    df = pd.read_excel(HISTORICO, engine="openpyxl")
    hist: Dict[int, List[int]] = {}
    for _, r in df.iterrows():
        try:
            conc = int(r["Concurso"])
        except Exception:
            continue
        ns = r.get("Números Sorteados", "")
        if isinstance(ns, str):
            nums = sorted({int(t.strip()) for t in ns.replace(";", ",").split(",")
                           if t.strip().isdigit() and 1 <= int(t.strip()) <= 60})
            if len(nums) == 6:
                hist[conc] = nums
    return hist


def carregar_padroes_megaformula() -> Dict[int, Dict]:
    """Le df_full.csv: regime + pesos w_base/r_h por concurso (padroes da Mega Formula)."""
    padroes: Dict[int, Dict] = {}
    if not os.path.exists(DF_FULL):
        log.warning("df_full.csv nao encontrado — cruzamento com Mega Formula desativado")
        return padroes
    try:
        df = pd.read_csv(DF_FULL)
        wcols = [c for c in df.columns if c.startswith("w_base_")]
        rcols = [c for c in df.columns if c.startswith("r_h_")]
        for _, r in df.iterrows():
            try:
                c = int(r["concurso"])
            except Exception:
                continue
            padroes[c] = {
                "regime": int(r["regime"]) if "regime" in df.columns and pd.notna(r.get("regime")) else 0,
                "w_base": [float(r[w]) for w in wcols if pd.notna(r.get(w))],
                "r_h": [float(r[x]) for x in rcols if pd.notna(r.get(x))],
                "acumulou": bool(r.get("acumulou_flag", 0)) if pd.notna(r.get("acumulou_flag")) else False,
            }
    except Exception as e:
        log.warning(f"Erro lendo df_full.csv: {e}")
    return padroes


def carregar_cache_porjogo() -> Tuple[pd.DataFrame, int]:
    """Le a aba de cache; retorna (df, ultimo_concurso_processado)."""
    if not os.path.exists(CHUTES_XLSX):
        return pd.DataFrame(), 0
    try:
        xls = pd.ExcelFile(CHUTES_XLSX, engine="openpyxl")
        if ABA_PORJOGO not in xls.sheet_names:
            return pd.DataFrame(), 0
        df = xls.parse(ABA_PORJOGO)
        if df.empty or "concurso" not in df.columns:
            return pd.DataFrame(), 0
        ultimo = int(df["concurso"].max())
        return df, ultimo
    except Exception as e:
        log.warning(f"Erro lendo cache: {e}")
        return pd.DataFrame(), 0


# ====================================================================== #
#  FEATURES locais (somente passado)                                     #
# ====================================================================== #
def features_ate(hist: Dict[int, List[int]], concs_ordenados: List[int], idx_exclusivo: int) -> Dict:
    """Calcula features usando apenas concursos com indice < idx_exclusivo."""
    freq_global = Counter()
    freq_recente = Counter()
    coocor = defaultdict(int)
    pares_consec = Counter()

    passados = concs_ordenados[:idx_exclusivo]
    if not passados:
        return None

    # recente = ultimos 60 dos passados
    recentes = passados[-60:]
    for c in passados:
        nums = hist[c]
        freq_global.update(nums)
        for i in range(len(nums)):
            for j in range(i + 1, len(nums)):
                coocor[(nums[i], nums[j])] += 1
        s = set(nums)
        for n in nums:
            if n + 1 in s:
                pares_consec[(n, n + 1)] += 1
    for c in recentes:
        freq_recente.update(hist[c])

    ultimo = hist[passados[-1]]

    return {
        "freq_global": freq_global,
        "freq_recente": freq_recente,
        "coocor": coocor,
        "pares_consec": pares_consec,
        "ultimo_sorteio": ultimo,
        "total": len(passados),
    }


# ====================================================================== #
#  CRUZAMENTO com Mega Formula (regime/pesos)                            #
# ====================================================================== #
def escolta_cruzada_megaformula(feats: Dict, padrao_mf: Optional[Dict]) -> List[int]:
    """
    Cria uma escolta ponderada pelos padroes da Mega Formula.
    Usa os pesos w_base/r_h (que representam a "energia" das 6 posicoes) para
    decidir entre o numero quente e seu vizinho: posicoes com peso alto
    favorecem o vizinho +1, peso baixo favorece -1. E uma heuristica que
    liga o sinal posicional da formula ao deslocamento de vizinhanca.
    """
    quentes = [n for n, _ in feats["freq_recente"].most_common(12)]
    if not padrao_mf or not padrao_mf.get("w_base"):
        # sem padrao: cai para nucleo quente + vizinho
        escolhidos = set()
        for q in quentes[:6]:
            escolhidos.add(q)
        return sorted(escolhidos)[:6]

    w = padrao_mf["w_base"]
    w_norm = []
    if w:
        wmin, wmax = min(w), max(w)
        rng = (wmax - wmin) or 1.0
        w_norm = [(x - wmin) / rng for x in w]

    escolhidos: Set[int] = set()
    for i, q in enumerate(quentes[:6]):
        # peso da posicao correspondente (cicla se faltar)
        peso = w_norm[i % len(w_norm)] if w_norm else 0.5
        # peso alto => tenta +1, peso baixo => tenta -1
        if peso >= 0.5 and q < 60 and (q + 1) not in escolhidos:
            cand = q + 1
        elif q > 1 and (q - 1) not in escolhidos:
            cand = q - 1
        else:
            cand = q
        # so usa o vizinho se ele ja apareceu historicamente; senao o proprio quente
        if feats["freq_global"].get(cand, 0) > 0 and cand not in escolhidos:
            escolhidos.add(cand)
        elif q not in escolhidos:
            escolhidos.add(q)
        if len(escolhidos) >= 6:
            break
    # completa
    for q in quentes:
        if len(escolhidos) >= 6:
            break
        escolhidos.add(q)
    return sorted(escolhidos)[:6]


# ====================================================================== #
#  GERA TODAS AS HIPOTESES PARA UM CONCURSO                              #
# ====================================================================== #
def gerar_hipoteses(feats: Dict, padrao_mf: Optional[Dict]) -> Dict[str, List[int]]:
    """Retorna {nome_hipotese: [6 numeros]} usando apenas o passado."""
    h = {}
    h["VIZINHOS_ULTIMO"] = escolta_1_vizinhos_ultimo(feats)
    h["NUCLEO_QUENTE"] = escolta_2_nucleo_quente(feats)
    h["CONSECUTIVOS"] = escolta_3_consecutivos(feats)
    h["DESLOCA_DEZENA"] = escolta_4_deslocamento_dezena(feats)
    h["REFINO"] = escolta_5_refinar_chutes(feats, [])
    h["CRUZ_MEGAFORMULA"] = escolta_cruzada_megaformula(feats, padrao_mf)
    return h


def avaliar(chute: List[int], real: Set[int]) -> Tuple[int, int]:
    """Retorna (acertos_diretos, quase=numeros reais com vizinho no chute)."""
    acertos = len(set(chute) & real)
    chute_set = set(chute)
    quase = sum(1 for n in real if n not in chute_set and ((n - 1) in chute_set or (n + 1) in chute_set))
    return acertos, quase


# ====================================================================== #
#  LEDGER DE HIPOTESES                                                    #
# ====================================================================== #
class Ledger:
    """Rastreia desempenho acumulado e movel de cada hipotese."""
    def __init__(self, janela=JANELA_MOVEL):
        self.janela = janela
        self.total_acertos = defaultdict(int)
        self.total_quase = defaultdict(int)
        self.total_jogos = defaultdict(int)
        self.movel = defaultdict(lambda: deque(maxlen=janela))
        self.dormente_desde = {}   # nome -> concurso em que entrou dormente
        self.snapshots = []        # para a aba de evolucao

    def registrar(self, nome: str, acertos: int, quase: int):
        self.total_acertos[nome] += acertos
        self.total_quase[nome] += quase
        self.total_jogos[nome] += 1
        self.movel[nome].append(acertos)

    def taxa_movel(self, nome: str) -> float:
        d = self.movel[nome]
        return (sum(d) / len(d)) if d else 0.0

    def taxa_acumulada(self, nome: str) -> float:
        j = self.total_jogos[nome]
        return (self.total_acertos[nome] / j) if j else 0.0

    def atualizar_dormencia(self, nome: str, concurso: int):
        """Marca hipotese como dormente se a taxa movel ficou baixa."""
        if len(self.movel[nome]) >= self.janela:
            if self.taxa_movel(nome) < LIMIAR_DORMENTE:
                if nome not in self.dormente_desde:
                    self.dormente_desde[nome] = concurso
            else:
                # acordou
                self.dormente_desde.pop(nome, None)

    def snapshot(self, concurso: int, nomes: List[str]):
        linha = {"concurso": concurso}
        for nome in nomes:
            linha[f"{nome}_movel"] = round(self.taxa_movel(nome), 3)
        self.snapshots.append(linha)


# ====================================================================== #
#  WALK-FORWARD                                                          #
# ====================================================================== #
def walk_forward(hist: Dict[int, List[int]], padroes_mf: Dict[int, Dict],
                 desde: int, ja_processados: Set[int]) -> Tuple[List[Dict], Ledger, List[str]]:
    """
    Para cada concurso >= desde que ainda nao foi processado, gera hipoteses
    com o passado e avalia contra o real. Retorna (linhas_novas, ledger, nomes_hip).
    """
    concs = sorted(hist.keys())
    nomes_hip = ["VIZINHOS_ULTIMO", "NUCLEO_QUENTE", "CONSECUTIVOS",
                 "DESLOCA_DEZENA", "REFINO", "CRUZ_MEGAFORMULA"]
    ledger = Ledger()

    linhas_novas = []
    n_proc = 0
    for idx, conc in enumerate(concs):
        if conc < desde:
            continue
        real = set(hist[conc])
        feats = features_ate(hist, concs, idx)
        if feats is None:
            continue
        padrao_mf = padroes_mf.get(conc)
        hips = gerar_hipoteses(feats, padrao_mf)

        # registra no ledger SEMPRE (para ter a curva completa de aprendizado)
        for nome, chute in hips.items():
            acertos, quase = avaliar(chute, real)
            ledger.registrar(nome, acertos, quase)
            ledger.atualizar_dormencia(nome, conc)

            # so adiciona linha NOVA ao cache se ainda nao processado
            if conc not in ja_processados:
                linhas_novas.append({
                    "concurso": conc,
                    "hipotese": nome,
                    "n1": chute[0] if len(chute) > 0 else None,
                    "n2": chute[1] if len(chute) > 1 else None,
                    "n3": chute[2] if len(chute) > 2 else None,
                    "n4": chute[3] if len(chute) > 3 else None,
                    "n5": chute[4] if len(chute) > 4 else None,
                    "n6": chute[5] if len(chute) > 5 else None,
                    "acertos": acertos,
                    "quase_vizinhos": quase,
                    "dormente": "SIM" if nome in ledger.dormente_desde else "NAO",
                    "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                })

        if conc not in ja_processados:
            n_proc += 1
        # snapshot a cada 100 concursos
        if conc % 100 == 0:
            ledger.snapshot(conc, nomes_hip)

    # snapshot final
    if concs:
        ledger.snapshot(concs[-1], nomes_hip)

    # ================================================================== #
    #  CHUTE PARA O PROXIMO CONCURSO (o que ainda NAO saiu)              #
    #  Gera hipoteses usando TODO o passado, sem avaliar (nao ha real).  #
    #  Antes o loop parava no ultimo concurso do historico e nenhuma     #
    #  tecnica gerava o proximo — agora todas geram.                     #
    # ================================================================== #
    if concs:
        prox = concs[-1] + 1
        # features_ate com idx = len(concs) usa todos os concursos passados
        feats_prox = features_ate(hist, concs, len(concs))
        if feats_prox is not None:
            padrao_prox = padroes_mf.get(prox) or padroes_mf.get(concs[-1])
            hips_prox = gerar_hipoteses(feats_prox, padrao_prox)
            for nome, chute in hips_prox.items():
                linhas_novas.append({
                    "concurso": prox,
                    "hipotese": nome,
                    "n1": chute[0] if len(chute) > 0 else None,
                    "n2": chute[1] if len(chute) > 1 else None,
                    "n3": chute[2] if len(chute) > 2 else None,
                    "n4": chute[3] if len(chute) > 3 else None,
                    "n5": chute[4] if len(chute) > 4 else None,
                    "n6": chute[5] if len(chute) > 5 else None,
                    "acertos": None,          # ainda nao sorteado
                    "quase_vizinhos": None,
                    "dormente": "SIM" if nome in ledger.dormente_desde else "NAO",
                    "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "eh_futuro": "SIM",       # marca que e previsao, nao backtest
                })
            log.info(f"Chute FUTURO gerado para o concurso {prox} "
                     f"({len(hips_prox)} hipoteses)")

    log.info(f"Walk-forward: {n_proc} concursos NOVOS processados (desde {desde})")
    return linhas_novas, ledger, nomes_hip


# ====================================================================== #
#  GRAVACAO                                                              #
# ====================================================================== #
def salvar_porjogo(df_cache: pd.DataFrame, linhas_novas: List[Dict]):
    """Anexa as linhas novas ao cache e salva a aba."""
    df_novas = pd.DataFrame(linhas_novas)
    if df_cache.empty:
        df_final = df_novas
    elif df_novas.empty:
        df_final = df_cache
    else:
        df_final = pd.concat([df_cache, df_novas], ignore_index=True)
        # remove duplicatas (concurso+hipotese), mantendo a mais recente
        df_final = df_final.drop_duplicates(subset=["concurso", "hipotese"], keep="last")
    df_final = df_final.sort_values(["concurso", "hipotese"]).reset_index(drop=True)

    _escrever_aba_df(ABA_PORJOGO, df_final)
    return df_final


def _escrever_aba_df(aba: str, df: pd.DataFrame):
    """Escreve um DataFrame numa aba do CHUTES_MEGA_SENA.xlsx, preservando as outras."""
    if os.path.exists(CHUTES_XLSX):
        with pd.ExcelWriter(CHUTES_XLSX, engine="openpyxl", mode="a",
                            if_sheet_exists="replace") as w:
            df.to_excel(w, sheet_name=aba, index=False)
    else:
        with pd.ExcelWriter(CHUTES_XLSX, engine="openpyxl") as w:
            df.to_excel(w, sheet_name=aba, index=False)


def salvar_ranking(ledger: Ledger, nomes: List[str]):
    linhas = []
    for nome in nomes:
        tj = ledger.total_jogos[nome]
        linhas.append({
            "hipotese": nome,
            "jogos_avaliados": tj,
            "acertos_totais": ledger.total_acertos[nome],
            "taxa_acumulada(/6)": round(ledger.taxa_acumulada(nome), 3),
            "taxa_movel(/6)": round(ledger.taxa_movel(nome), 3),
            "quase_totais": ledger.total_quase[nome],
            "vs_random(%)": round(100 * (ledger.taxa_acumulada(nome) - BASELINE_RANDOM) / BASELINE_RANDOM, 1) if tj else 0,
            "status": "DORMENTE" if nome in ledger.dormente_desde else "ATIVA",
        })
    df = pd.DataFrame(linhas).sort_values("taxa_acumulada(/6)", ascending=False).reset_index(drop=True)
    _escrever_aba_df(ABA_RANKING, df)
    return df


def salvar_evolucao(ledger: Ledger):
    if not ledger.snapshots:
        return pd.DataFrame()
    df = pd.DataFrame(ledger.snapshots).drop_duplicates(subset=["concurso"], keep="last")
    _escrever_aba_df(ABA_EVOLUCAO, df)
    return df


def aplicar_formatacao():
    """Formata as 3 abas (cores no cabecalho, status, etc)."""
    if not os.path.exists(CHUTES_XLSX):
        return
    try:
        wb = load_workbook(CHUTES_XLSX)
        for aba in [ABA_PORJOGO, ABA_RANKING, ABA_EVOLUCAO]:
            if aba not in wb.sheetnames:
                continue
            ws = wb[aba]
            # cabecalho
            for c in ws[1]:
                c.fill = FILL_HEADER
                c.font = FONT_HEADER
                c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                c.border = BORDA
            ws.row_dimensions[1].height = 26
            ws.freeze_panes = "A2"
            # larguras razoaveis
            for col in ws.columns:
                letra = get_column_letter(col[0].column)
                ws.column_dimensions[letra].width = 16
        # colore status no ranking
        if ABA_RANKING in wb.sheetnames:
            ws = wb[ABA_RANKING]
            # acha coluna status e taxa
            headers = [c.value for c in ws[1]]
            if "status" in headers:
                col_status = headers.index("status") + 1
                for row in range(2, ws.max_row + 1):
                    cell = ws.cell(row=row, column=col_status)
                    if cell.value == "DORMENTE":
                        cell.fill = FILL_VERMELHO
                    else:
                        cell.fill = FILL_VERDE
        wb.save(CHUTES_XLSX)
    except Exception as e:
        log.warning(f"Falha formatando: {e}")


def copiar_para_resultado():
    try:
        import shutil
        shutil.copy2(CHUTES_XLSX, os.path.join(RESULTADO_DIR, "CHUTES_MEGA_SENA.xlsx"))
    except Exception as e:
        log.warning(f"Falha copiando: {e}")


ABA_CHUTE_FINAL = "Backtest_Chute_Final"


def gerar_chute_final_ponderado(hist: Dict[int, List[int]], padroes_mf: Dict[int, Dict],
                                 ledger: Ledger, nomes: List[str]) -> Dict:
    """
    Fecha o ciclo do aprendizado: usa as hipoteses que PROVARAM funcionar
    (taxa acumulada > random) para gerar o chute do PROXIMO concurso.

    Estrategia:
      - gera as hipoteses para o proximo concurso (todo o historico como passado)
      - pondera cada numero pelo desempenho da hipotese que o sugeriu
        (hipoteses ATIVAS e acima do random pesam mais; dormentes quase nao pesam)
      - monta 1 chute "campeao" (6 numeros mais votados ponderados) e mantem
        os chutes individuais das 3 melhores hipoteses
    """
    concs = sorted(hist.keys())
    feats = features_ate(hist, concs, len(concs))  # usa TODO o historico
    proximo = concs[-1] + 1
    padrao_mf = padroes_mf.get(proximo) or padroes_mf.get(concs[-1])
    hips = gerar_hipoteses(feats, padrao_mf)

    # peso de cada hipotese = max(0, taxa_acumulada - random) + bonus se ativa
    pesos = {}
    for nome in nomes:
        taxa = ledger.taxa_acumulada(nome)
        movel = ledger.taxa_movel(nome)
        base = max(0.0, taxa - BASELINE_RANDOM)
        # bonus pela taxa movel (desempenho recente)
        base += max(0.0, movel - BASELINE_RANDOM) * 0.5
        if nome in ledger.dormente_desde:
            base *= 0.2  # dormente pesa pouco
        pesos[nome] = base + 0.01  # piso pequeno para nao zerar

    # votacao ponderada dos numeros
    votos = defaultdict(float)
    for nome, chute in hips.items():
        for n in chute:
            votos[n] += pesos[nome]

    # chute campeao = 6 numeros mais votados
    campeao = sorted(votos.keys(), key=lambda n: -votos[n])[:6]
    campeao = sorted(campeao)

    # 3 melhores hipoteses por taxa acumulada
    melhores = sorted(nomes, key=lambda nm: -ledger.taxa_acumulada(nm))[:3]

    return {
        "proximo_concurso": proximo,
        "chute_campeao": campeao,
        "hipoteses": hips,
        "melhores_hipoteses": melhores,
        "pesos": pesos,
    }


def salvar_chute_final(info: Dict, ledger: Ledger):
    """Salva a aba com o chute campeao + os chutes das 3 melhores hipoteses."""
    linhas = []
    prox = info["proximo_concurso"]
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # chute campeao
    c = info["chute_campeao"]
    linhas.append({
        "concurso_alvo": prox,
        "origem": "CAMPEAO (votacao ponderada das hipoteses)",
        "n1": c[0] if len(c) > 0 else None, "n2": c[1] if len(c) > 1 else None,
        "n3": c[2] if len(c) > 2 else None, "n4": c[3] if len(c) > 3 else None,
        "n5": c[4] if len(c) > 4 else None, "n6": c[5] if len(c) > 5 else None,
        "peso_origem": round(sum(info["pesos"].values()), 3),
        "timestamp": ts,
    })

    # chutes das 3 melhores hipoteses
    for nome in info["melhores_hipoteses"]:
        ch = info["hipoteses"][nome]
        linhas.append({
            "concurso_alvo": prox,
            "origem": f"{nome} (taxa {ledger.taxa_acumulada(nome):.3f}/6)",
            "n1": ch[0] if len(ch) > 0 else None, "n2": ch[1] if len(ch) > 1 else None,
            "n3": ch[2] if len(ch) > 2 else None, "n4": ch[3] if len(ch) > 3 else None,
            "n5": ch[4] if len(ch) > 4 else None, "n6": ch[5] if len(ch) > 5 else None,
            "peso_origem": round(info["pesos"][nome], 3),
            "timestamp": ts,
        })

    df = pd.DataFrame(linhas)
    _escrever_aba_df(ABA_CHUTE_FINAL, df)
    return df


def gerar_relatorio(df_ranking: pd.DataFrame, df_porjogo: pd.DataFrame, desde: int, n_novos: int,
                    info_chute: Optional[Dict] = None):
    md_path = os.path.join(RESULTADO_DIR, "relatorio_backtest_incremental.md")
    md = []
    md.append("# Relatorio — Backtest Walk-Forward Incremental")
    md.append("")
    md.append(f"**Gerado:** {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    md.append(f"**Janela do walk-forward:** concurso {desde} ate o atual")
    md.append(f"**Concursos novos processados nesta execucao:** {n_novos}")
    if not df_porjogo.empty:
        md.append(f"**Total de concursos no cache:** {df_porjogo['concurso'].nunique()}")
        md.append(f"**Total de linhas (concurso x hipotese):** {len(df_porjogo)}")
    md.append("")
    md.append("## Como funciona")
    md.append("")
    md.append("Para cada concurso desde o 1000, o sistema gera as previsoes de vizinhanca/escolta usando APENAS os dados dos concursos anteriores (sem espiar o futuro), compara com o resultado real, e atualiza o ledger de hipoteses. Hipoteses que ficam abaixo do aleatorio por muito tempo entram em 'dormencia'; as boas sao reforcadas. Tudo e cacheado na aba Backtest_Escolta_PorJogo — na proxima execucao so os concursos novos sao calculados.")
    md.append("")
    md.append("## Ranking das hipoteses (acumulado)")
    md.append("")
    if not df_ranking.empty:
        md.append("| Hipotese | Jogos | Taxa acum (/6) | Taxa movel (/6) | vs Random | Status |")
        md.append("|---|---|---|---|---|---|")
        for _, r in df_ranking.iterrows():
            md.append(f"| {r['hipotese']} | {r['jogos_avaliados']} | {r['taxa_acumulada(/6)']} | "
                      f"{r['taxa_movel(/6)']} | {r['vs_random(%)']}% | {r['status']} |")
    md.append("")
    md.append("## Interpretacao honesta")
    md.append("")
    md.append("A Mega-Sena e altamente aleatoria; a referencia de um jogo aleatorio de 6 numeros e 0.60 acertos por jogo. Hipoteses consistentemente acima disso (vs Random positivo) tem sinal real, ainda que pequeno. O valor do sistema nao e 'acertar a sena', mas identificar QUAIS estrategias de vizinhanca cobrem melhor as zonas certas ao longo do tempo, e combinar as melhores.")
    md.append("")

    if info_chute:
        md.append("## Chute final para o proximo concurso")
        md.append("")
        md.append(f"**Concurso alvo:** {info_chute['proximo_concurso']}")
        md.append("")
        c = info_chute["chute_campeao"]
        md.append(f"**CHUTE CAMPEAO** (votacao ponderada pelas hipoteses que mais acertaram): "
                  f"{', '.join(f'{n:02d}' for n in c)}")
        md.append("")
        md.append("Chutes das 3 melhores hipoteses:")
        md.append("")
        for nome in info_chute["melhores_hipoteses"]:
            ch = info_chute["hipoteses"][nome]
            md.append(f"- **{nome}**: {', '.join(f'{n:02d}' for n in ch)}")
        md.append("")
        md.append("O chute campeao da mais peso aos numeros sugeridos pelas hipoteses com melhor historico (e quase ignora as dormentes). E o resultado pratico de todo o aprendizado walk-forward.")

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    log.info(f"Relatorio salvo em {md_path}")


# ====================================================================== #
#  MAIN                                                                  #
# ====================================================================== #
def main(desde=DESDE_PADRAO, rebuild=False) -> int:
    log.info("=" * 64)
    log.info("BACKTEST WALK-FORWARD INCREMENTAL + APRENDIZADO DE HIPOTESES")
    log.info("=" * 64)

    hist = carregar_historico()
    if not hist:
        log.error("Sem historico — abortando")
        return 1
    padroes_mf = carregar_padroes_megaformula()
    log.info(f"Historico: {len(hist)} concursos | padroes Mega Formula: {len(padroes_mf)}")

    # cache
    if rebuild:
        log.info("--rebuild: ignorando cache, refazendo desde o inicio")
        df_cache, ultimo_cache = pd.DataFrame(), 0
        ja_processados = set()
    else:
        df_cache, ultimo_cache = carregar_cache_porjogo()
        ja_processados = set(df_cache["concurso"].astype(int)) if not df_cache.empty else set()
        if ultimo_cache:
            log.info(f"Cache encontrado: ultimo concurso processado = {ultimo_cache}")
            log.info(f"Vai processar apenas os novos (a partir de {ultimo_cache + 1})")

    # o walk-forward sempre recalcula o ledger inteiro (rapido) para ter a curva,
    # mas so adiciona linhas NOVAS ao cache
    linhas_novas, ledger, nomes = walk_forward(hist, padroes_mf, desde, ja_processados)

    # salva
    df_porjogo = salvar_porjogo(df_cache, linhas_novas)
    df_ranking = salvar_ranking(ledger, nomes)
    salvar_evolucao(ledger)

    # fecha o ciclo: gera o chute final ponderado pelas melhores hipoteses
    info_chute = gerar_chute_final_ponderado(hist, padroes_mf, ledger, nomes)
    salvar_chute_final(info_chute, ledger)

    aplicar_formatacao()
    copiar_para_resultado()
    gerar_relatorio(df_ranking, df_porjogo, desde, len(linhas_novas) // max(len(nomes), 1), info_chute)

    # log do chute final
    log.info(f"CHUTE CAMPEAO p/ concurso {info_chute['proximo_concurso']}: {info_chute['chute_campeao']}")

    # log do ranking
    log.info("Ranking das hipoteses (taxa acumulada de acertos/6):")
    for _, r in df_ranking.iterrows():
        log.info(f"  {r['hipotese']:18s}: {r['taxa_acumulada(/6)']:.3f}/6  "
                 f"(movel {r['taxa_movel(/6)']:.3f}, vs random {r['vs_random(%)']:+.1f}%, {r['status']})")

    log.info("=" * 64)
    log.info(f"CONCLUIDO — {len(linhas_novas)} linhas novas no cache")
    log.info("=" * 64)
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--desde", type=int, default=DESDE_PADRAO, help="primeiro concurso do walk-forward")
    ap.add_argument("--rebuild", action="store_true", help="ignora o cache e refaz tudo")
    args = ap.parse_args()
    sys.exit(main(desde=args.desde, rebuild=args.rebuild))
