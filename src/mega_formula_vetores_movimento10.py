# -*- coding: utf-8 -*-
"""
mega_formula_vetores_movimento.py
====================================
ETAPA 11 — MEGA VETORES DE MOVIMENTO (ideia "10" do Doug, completa e robusta)

A IDEIA (como o Doug descreveu, em 4 fases):

  FASE 1 — 30 ESTRATEGIAS DIFERENTES
    Vizinhos, Massas, Caos, FFT, Periodos, Frequencia, Atraso, Matriz
    Modular, Centroide, Grafos, Diagonais, Espelhos, Primos, Fibonacci,
    Triangulares, Paridade, Soma-Alvo, Repetidos, Terminacao, Quadrantes,
    Onda Senoidal, Coocorrencia-com-ultimo, Excentricidade, Frios,
    Sequencia Aritmetica, Moldura/Centro, Hash Deterministico,
    Consecutivos Historicos, Media Movel, Amplitude/Extremos.
    Cada uma gera ate 18 candidatos (um "mapa de score" sobre os 60 numeros).

  FASE 2 — CADA CANDIDATO VIRA UM VETOR
    Cada numero de cada estrategia ganha uma DIRECAO (pra onde o "mapa de
    score" daquela estrategia esta subindo) e um "footprint": a propria
    casa + os vizinhos ortogonais que NAO ficam do lado oposto da seta
    (ex.: "22 aponta pra baixo" ilumina 21, 22, 23 e 32 -- exatamente como
    o Doug descreveu -- mas nao ilumina 12, que fica atras da seta).

  FASE 3 — A IA PROCURA CONVERGENCIAS, NAO NUMEROS
    Todos os vetores de todas as 30 estrategias sao somados na mesma
    grade 6x10 (o volante real da Mega). Cada casa acumula:
      - DIVERSIDADE: quantas estrategias DIFERENTES apontaram pra ela
        (o criterio central do Doug: "nao apareceu mais vezes, recebeu
        mais vetores")
      - MAGNITUDE: soma ponderada da forca de todos os vetores que
        chegaram ali
      - CONVERGENCIA (sink): usando divergente discreto do campo
      - REDEMOINHO (vortice): usando rotacional discreto do campo
      - CORREDOR: coerencia direcional com os vizinhos (fluxo alinhado)
      - GARGALO: diversidade x magnitude (onde MUITOS caminhos diferentes
        se cruzam com forca)
    A pontuacao final de cada casa combina esses 6 sinais -- nunca a
    frequencia bruta.

  APRENDIZADO DE QUASE-ACERTO ("sempre fico em 2 ou 3 acertos")
    Cada candidato final e comparado ao sorteio real com uma nota
    ESTRUTURAL (nao binaria): acerto direto = 1.0; vizinho ortogonal ou
    +-1 na mesma linha = 0.5; vizinho diagonal = 0.35. A cada quase-acerto
    o deslocamento real (linha,coluna) entre o candidato e o numero real
    mais proximo e guardado. Quando ha deslocamento consistente ao longo
    do tempo, o sistema aplica um pequeno "empurrao" nos proximos
    candidatos na direcao aprendida (o "fluxo deslocado" que o Doug
    descreveu).

  PESOS ADAPTATIVOS / REANALISE COMPARATIVA PROFUNDA
    Cada uma das 30 estrategias tem um desempenho (EMA da nota
    estrutural) acumulado ao longo de TODO o backtest walk-forward.
    Estrategias que vem performando acima do esperado ganham mais peso
    no campo agregado; as que vem performando abaixo perdem peso. O
    CHUTE FINAL para o proximo concurso usa os pesos aprendidos com TODO
    o historico anterior -- ou seja, e literalmente uma reanalise
    comparativa de cada uma das estrategias anteriores.

  Tudo roda em WALK-FORWARD real (nunca olha o futuro) com CACHE
  INCREMENTAL, salvando os resultados de todos os concursos anteriores +
  a previsao para o proximo em uma aba nova.

SAIDA (no CHUTES_MEGA_SENA.xlsx, aba 'MegaFormula_VetoresMovimento'):
  Tipo | Concurso | N1..N6 | Acertos | Score_Estrutural | QuaseAcertos |
  Diversidade_Media | Convergencia_Media | Corredor_Detectado |
  Redemoinho_Max | Bias_dLin | Bias_dCol | Nudges_Aplicados |
  Top3_Estrategias | Timestamp
  + bloco final "RANKING COMPARATIVO DAS 30 ESTRATEGIAS" (peso aprendido,
    desempenho medio, acertos medio de cada uma, ao longo de todo o
    historico) -- a reanalise profunda pedida pelo Doug.

  Copia tambem para Resultado/CHUTES_MEGA_SENA.xlsx e gera
  Resultado/relatorio_vetores_movimento.md

Roda standalone:
    python mega_formula_vetores_movimento.py
    python mega_formula_vetores_movimento.py --desde 2500
    python mega_formula_vetores_movimento.py --rebuild
    python mega_formula_vetores_movimento.py --limite 300
"""

# [REORG] cwd-fix
import os as _os_reorg
_os_reorg.chdir(_os_reorg.path.dirname(_os_reorg.path.dirname(_os_reorg.path.abspath(__file__))))

import os
import sys
import math
import json
import logging
import argparse
import datetime
from collections import Counter, deque
from typing import Dict, List, Tuple, Optional

try:
    import pandas as pd
    import numpy as np
    from openpyxl import load_workbook, Workbook
    from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
except ImportError as e:
    print(f"[ERRO] Dependencia faltando: {e}")
    sys.exit(1)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [vetores] %(levelname)s: %(message)s")
log = logging.getLogger("mega_vetores_movimento")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS_BRUTOS = os.path.join(BASE_DIR, "pre_processados", "dados_brutos")
RESULTADO_DIR = os.path.join(BASE_DIR, "Resultado")
HISTORICO = os.path.join(DADOS_BRUTOS, "historico_mega_sena.xlsx")
CHUTES_XLSX = os.path.join(DADOS_BRUTOS, "CHUTES_MEGA_SENA.xlsx")

os.makedirs(RESULTADO_DIR, exist_ok=True)

ABA = "MegaFormula_VetoresMovimento"
ESTADO_ABA = "_VM_Estado_Interno"  # aba oculta: persiste pesos/perf/bias aprendidos entre execucoes

# ====================================================================== #
#  ESTILOS                                                               #
# ====================================================================== #
FILL_HEADER = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
FILL_BLOCO = PatternFill(start_color="305496", end_color="305496", fill_type="solid")
FILL_INFO = PatternFill(start_color="E7E6E6", end_color="E7E6E6", fill_type="solid")
FILL_V1 = PatternFill(start_color="DDEBF7", end_color="DDEBF7", fill_type="solid")
FILL_PREVISAO = PatternFill(start_color="FFD966", end_color="FFD966", fill_type="solid")
FONT_HEADER = Font(color="FFFFFF", bold=True, size=11)
FONT_TITULO = Font(color="FFFFFF", bold=True, size=12)
FONT_BLOCO = Font(color="FFFFFF", bold=True, size=11)
BORDA = Border(*(Side(style="thin", color="999999"),) * 4)

# ====================================================================== #
#  GRADE 6x10 = VOLANTE REAL DA MEGA-SENA (6 linhas de 10 dezenas)       #
# ====================================================================== #
N_LINHAS, N_COLS = 6, 10


def pos(n: int) -> Tuple[int, int]:
    return (n - 1) // N_COLS, (n - 1) % N_COLS


def numero(lin: int, col: int) -> int:
    lin = max(0, min(N_LINHAS - 1, lin))
    col = max(0, min(N_COLS - 1, col))
    return lin * N_COLS + col + 1


def vizinhos_direcionados(n: int) -> List[Tuple[int, float, float]]:
    """Retorna ate 8 vizinhos validos como (numero_vizinho, dx, dy),
    dx = deslocamento em coluna (direita+), dy = deslocamento em linha (baixo+)."""
    lin, col = pos(n)
    out = []
    for dl in (-1, 0, 1):
        for dc in (-1, 0, 1):
            if dl == 0 and dc == 0:
                continue
            nl, nc = lin + dl, col + dc
            if 0 <= nl < N_LINHAS and 0 <= nc < N_COLS:
                norma = math.hypot(dc, dl)
                out.append((numero(nl, nc), dc / norma, dl / norma))
    return out


def vizinhos_simples(n: int) -> List[int]:
    return [v for v, _, _ in vizinhos_direcionados(n)]


SETAS = ["→", "↗", "↑", "↖", "←", "↙", "↓", "↘"]


def seta_da_direcao(dx: float, dy: float) -> str:
    if abs(dx) < 1e-6 and abs(dy) < 1e-6:
        return "•"
    ang = math.degrees(math.atan2(-dy, dx)) % 360
    idx = int(((ang + 22.5) % 360) // 45)
    return SETAS[idx]


def dist_grade(a: int, b: int) -> float:
    (l1, c1), (l2, c2) = pos(a), pos(b)
    return math.hypot(l1 - l2, c1 - c2)


# conjuntos estaticos
def _primos_ate(lim: int):
    s = set()
    for x in range(2, lim + 1):
        if all(x % p != 0 for p in range(2, int(math.sqrt(x)) + 1)):
            s.add(x)
    return s


PRIMOS = _primos_ate(60)
FIBONACCI = {1, 2, 3, 5, 8, 13, 21, 34, 55}
TRIANGULARES = {1, 3, 6, 10, 15, 21, 28, 36, 45, 55}
QUADRADOS = {1, 4, 9, 16, 25, 36, 49}


# ====================================================================== #
#  LEITURA DO HISTORICO                                                  #
# ====================================================================== #
def carregar_historico() -> Tuple[Dict[int, List[int]], pd.DataFrame]:
    if not os.path.exists(HISTORICO):
        log.error(f"Historico nao encontrado em {HISTORICO}")
        return {}, pd.DataFrame()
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
    return hist, df


def calcular_proximo(hist: Dict[int, List[int]], df_hist: pd.DataFrame) -> Tuple[int, str]:
    if not hist:
        return 1, "?"
    ultimo = max(hist.keys())
    proximo = ultimo + 1
    data_str = "?"
    for col in df_hist.columns:
        if "data" in str(col).lower():
            try:
                row = df_hist.sort_values("Concurso", ascending=False).iloc[0]
                d = pd.to_datetime(row[col], dayfirst=True, errors="coerce")
                if pd.notna(d):
                    for delta in range(1, 8):
                        cand = d.date() + datetime.timedelta(days=delta)
                        if cand.weekday() in (1, 5):
                            data_str = cand.strftime("%d/%m/%Y")
                            break
            except Exception:
                pass
            break
    return proximo, data_str


# ====================================================================== #
#  CONTEXTO CAUSAL (mantido de forma incremental durante o walk-forward)  #
# ====================================================================== #
class Contexto:
    """Guarda o estado 'ate agora' (causal) enquanto avancamos concurso a
    concurso. Nada aqui olha o futuro."""

    def __init__(self, hist: Dict[int, List[int]]):
        self.hist = hist
        self.processed_asc: List[int] = []   # concursos ja processados, em ordem
        self.freq_global = Counter()
        self.last_seen_idx: Dict[int, int] = {n: -1 for n in range(1, 61)}
        self.ultimas_aparicoes: Dict[int, deque] = {n: deque(maxlen=6) for n in range(1, 61)}

    def janela(self, w: int) -> List[int]:
        """Ultimos w concursos processados, em ordem ASCENDENTE (mais antigo primeiro)."""
        if w <= 0:
            return []
        return self.processed_asc[-w:]

    def contagem_janela(self, w: int) -> Counter:
        c = Counter()
        for conc in self.janela(w):
            c.update(self.hist[conc])
        return c

    def ultimo_sorteio(self) -> List[int]:
        if not self.processed_asc:
            return []
        return self.hist[self.processed_asc[-1]]

    def atraso(self, n: int) -> int:
        idx = self.last_seen_idx[n]
        if idx < 0:
            return len(self.processed_asc) + 1
        return len(self.processed_asc) - 1 - idx

    def registrar(self, concurso: int):
        """Chamado DEPOIS de usar o concurso para gerar candidatos -- atualiza o
        estado causal para o proximo passo."""
        idx = len(self.processed_asc)
        self.processed_asc.append(concurso)
        for n in self.hist[concurso]:
            self.freq_global[n] += 1
            self.last_seen_idx[n] = idx
            self.ultimas_aparicoes[n].append(idx)


def centroide(numeros: List[int]) -> Tuple[float, float]:
    if not numeros:
        return (N_LINHAS - 1) / 2, (N_COLS - 1) / 2
    ls = [pos(n)[0] for n in numeros]
    cs = [pos(n)[1] for n in numeros]
    return sum(ls) / len(ls), sum(cs) / len(cs)


# ====================================================================== #
#  FASE 1 — 30 ESTRATEGIAS (cada uma devolve Dict[numero, score>=0])     #
# ====================================================================== #
def est_vizinhos(ctx: Contexto) -> Dict[int, float]:
    ult = ctx.ultimo_sorteio()
    freq_r = ctx.contagem_janela(20)
    out = {}
    for n in ult:
        for v in vizinhos_simples(n):
            out[v] = out.get(v, 0) + 1 + 0.1 * freq_r.get(v, 0)
    return out


def est_massas(ctx: Contexto) -> Dict[int, float]:
    return dict(ctx.freq_global)


def est_caos(ctx: Contexto, concurso_alvo: int) -> Dict[int, float]:
    x = ((concurso_alvo * 2654435761) % 2 ** 32) / 2 ** 32
    if x in (0.0,):
        x = 0.1234
    out = {}
    for i in range(40):
        x = 3.9999 * x * (1 - x)  # mapa logistico caotico
        n = int(x * 60) + 1
        n = max(1, min(60, n))
        out[n] = out.get(n, 0) + (40 - i)
    return out


def est_fft(ctx: Contexto) -> Dict[int, float]:
    W = 64
    janela = ctx.janela(W)
    if len(janela) < 16:
        return {}
    series = {n: np.zeros(len(janela)) for n in range(1, 61)}
    for i, conc in enumerate(janela):
        for n in ctx.hist[conc]:
            series[n][i] = 1.0
    out = {}
    for n in range(1, 61):
        s = series[n]
        if s.sum() < 2:
            continue
        espectro = np.abs(np.fft.rfft(s - s.mean()))
        if len(espectro) > 1:
            out[n] = float(espectro[1:].max())
    return out


def est_periodos(ctx: Contexto) -> Dict[int, float]:
    out = {}
    idx_atual = len(ctx.processed_asc)
    for n in range(1, 61):
        aps = list(ctx.ultimas_aparicoes[n])
        if len(aps) < 2:
            continue
        gaps = [aps[i + 1] - aps[i] for i in range(len(aps) - 1)]
        media_gap = sum(gaps) / len(gaps)
        atraso_atual = idx_atual - aps[-1]
        out[n] = 1.0 / (1.0 + abs(atraso_atual - media_gap))
    return out


def est_frequencia(ctx: Contexto) -> Dict[int, float]:
    return dict(ctx.contagem_janela(20))


def est_atraso(ctx: Contexto) -> Dict[int, float]:
    return {n: float(ctx.atraso(n)) for n in range(1, 61)}


def est_matriz_modular(ctx: Contexto) -> Dict[int, float]:
    freq = ctx.contagem_janela(50)
    out = {}
    for k in (3, 7, 10):
        grp = Counter()
        for n in range(1, 61):
            grp[n % k] += freq.get(n, 0)
        for n in range(1, 61):
            out[n] = out.get(n, 0) + grp[n % k]
    return out


def est_centroide(ctx: Contexto) -> Dict[int, float]:
    ult10 = ctx.janela(10)
    todos = [n for c in ult10 for n in ctx.hist[c]]
    cl, cc = centroide(todos)
    out = {}
    for n in range(1, 61):
        l, c = pos(n)
        d = math.hypot(l - cl, c - cc)
        out[n] = 1.0 / (1.0 + d)
    return out


def est_grafos(ctx: Contexto) -> Dict[int, float]:
    W = 150
    janela = ctx.janela(W)
    grau = Counter()
    for conc in janela:
        nums = ctx.hist[conc]
        for i in range(len(nums)):
            for j in range(i + 1, len(nums)):
                grau[nums[i]] += 1
                grau[nums[j]] += 1
    return dict(grau)


def est_diagonais(ctx: Contexto) -> Dict[int, float]:
    freq = ctx.contagem_janela(50)
    diag_score = Counter()
    for n in range(1, 61):
        l, c = pos(n)
        diag_score[(l - c)] += freq.get(n, 0)
        diag_score[(l + c, "b")] += freq.get(n, 0)
    out = {}
    for n in range(1, 61):
        l, c = pos(n)
        out[n] = diag_score[(l - c)] + diag_score[(l + c, "b")]
    return out


def est_espelhos(ctx: Contexto) -> Dict[int, float]:
    freq_r = ctx.contagem_janela(20)
    return {n: float(freq_r.get(61 - n, 0)) for n in range(1, 61)}


def est_primos(ctx: Contexto) -> Dict[int, float]:
    freq_r = ctx.contagem_janela(30)
    return {n: float(freq_r.get(n, 0) + 1) for n in PRIMOS}


def est_fibonacci(ctx: Contexto) -> Dict[int, float]:
    freq_r = ctx.contagem_janela(30)
    return {n: float(freq_r.get(n, 0) + 1) for n in FIBONACCI}


def est_triangulares(ctx: Contexto) -> Dict[int, float]:
    freq_r = ctx.contagem_janela(30)
    return {n: float(freq_r.get(n, 0) + 1) for n in TRIANGULARES}


def est_paridade(ctx: Contexto) -> Dict[int, float]:
    freq_r = ctx.contagem_janela(20)
    pares = sum(1 for c in ctx.janela(20) for n in ctx.hist[c] if n % 2 == 0)
    total = sum(len(ctx.hist[c]) for c in ctx.janela(20)) or 1
    razao_par = pares / total
    out = {}
    for n in range(1, 61):
        alvo = razao_par if n % 2 == 0 else (1 - razao_par)
        out[n] = alvo * (1 + 0.2 * freq_r.get(n, 0))
    return out


def est_soma_alvo(ctx: Contexto) -> Dict[int, float]:
    somas = [sum(ctx.hist[c]) for c in ctx.janela(30)]
    alvo = (sum(somas) / len(somas)) if somas else 183.0
    media_num = alvo / 6.0
    freq_r = ctx.contagem_janela(20)
    out = {}
    for n in range(1, 61):
        out[n] = (1.0 / (1.0 + abs(n - media_num))) * (1 + 0.15 * freq_r.get(n, 0))
    return out


def est_repetidos(ctx: Contexto) -> Dict[int, float]:
    ult = ctx.ultimo_sorteio()
    return {n: 1.0 for n in ult}


def est_terminacao(ctx: Contexto) -> Dict[int, float]:
    freq_r = ctx.contagem_janela(30)
    term = Counter()
    for n in range(1, 61):
        term[n % 10] += freq_r.get(n, 0)
    return {n: float(term[n % 10]) for n in range(1, 61)}


def est_quadrantes(ctx: Contexto) -> Dict[int, float]:
    freq_r = ctx.contagem_janela(40)
    quad = Counter()
    for n in range(1, 61):
        l, c = pos(n)
        quad[(l // 3, c // 5)] += freq_r.get(n, 0)
    return {n: float(quad[(pos(n)[0] // 3, pos(n)[1] // 5)]) for n in range(1, 61)}


def est_onda_senoidal(ctx: Contexto) -> Dict[int, float]:
    idx_atual = len(ctx.processed_asc)
    out = {}
    for n in range(1, 61):
        aps = list(ctx.ultimas_aparicoes[n])
        if len(aps) < 2:
            continue
        periodo = max(2.0, (aps[-1] - aps[0]) / max(1, len(aps) - 1))
        fase = 2 * math.pi * (idx_atual - aps[-1]) / periodo
        out[n] = max(0.0, math.sin(fase))
    return out


def est_coocorrencia_ultimo(ctx: Contexto) -> Dict[int, float]:
    ult = ctx.ultimo_sorteio()
    W = 200
    out = Counter()
    for conc in ctx.janela(W):
        nums = set(ctx.hist[conc])
        inter = nums & set(ult)
        if inter:
            for n in nums - set(ult):
                out[n] += len(inter)
    return dict(out)


def est_excentricidade(ctx: Contexto) -> Dict[int, float]:
    ult10 = ctx.janela(10)
    todos = [n for c in ult10 for n in ctx.hist[c]]
    cl, cc = centroide(todos)
    out = {}
    for n in range(1, 61):
        l, c = pos(n)
        out[n] = math.hypot(l - cl, c - cc)
    return out


def est_frios(ctx: Contexto) -> Dict[int, float]:
    freq_r = ctx.contagem_janela(30)
    maxf = max(freq_r.values()) if freq_r else 1
    return {n: float(maxf - freq_r.get(n, 0)) for n in range(1, 61)}


def est_sequencia_aritmetica(ctx: Contexto) -> Dict[int, float]:
    ult = sorted(ctx.ultimo_sorteio())
    out = {}
    for i in range(len(ult)):
        for j in range(i + 1, len(ult)):
            d = ult[j] - ult[i]
            if 0 < d <= 15:
                prox = ult[j] + d
                ant = ult[i] - d
                if 1 <= prox <= 60:
                    out[prox] = out.get(prox, 0) + 1
                if 1 <= ant <= 60:
                    out[ant] = out.get(ant, 0) + 1
    return out


def est_moldura_centro(ctx: Contexto) -> Dict[int, float]:
    freq_r = ctx.contagem_janela(30)
    out = {}
    for n in range(1, 61):
        l, c = pos(n)
        borda = (l in (0, N_LINHAS - 1)) or (c in (0, N_COLS - 1))
        out[n] = freq_r.get(n, 0) * (1.3 if borda else 0.9)
    return out


def est_hash_deterministico(ctx: Contexto, concurso_alvo: int) -> Dict[int, float]:
    out = {}
    for n in range(1, 61):
        h = (concurso_alvo * 2654435761 + n * 40503) % 104729
        out[n] = h % 37
    return out


def est_consecutivos_historicos(ctx: Contexto) -> Dict[int, float]:
    W = 300
    pares = Counter()
    for conc in ctx.janela(W):
        s = set(ctx.hist[conc])
        for n in s:
            if n + 1 in s:
                pares[(n, n + 1)] += 1
    out = {}
    for (a, b), cnt in pares.items():
        out[a] = out.get(a, 0) + cnt
        out[b] = out.get(b, 0) + cnt
    return out


def est_media_movel(ctx: Contexto) -> Dict[int, float]:
    janela = ctx.janela(15)
    if not janela:
        return {}
    medias = [sum(ctx.hist[c]) / 6.0 for c in janela]
    mm = sum(medias) / len(medias)
    return {n: 1.0 / (1.0 + abs(n - mm)) for n in range(1, 61)}


def est_amplitude_extremos(ctx: Contexto) -> Dict[int, float]:
    janela = ctx.janela(30)
    if not janela:
        return {}
    mins = [min(ctx.hist[c]) for c in janela]
    maxs = [max(ctx.hist[c]) for c in janela]
    media_min = sum(mins) / len(mins)
    media_max = sum(maxs) / len(maxs)
    out = {}
    for n in range(1, 61):
        out[n] = 1.0 / (1.0 + min(abs(n - media_min), abs(n - media_max)))
    return out


# lista final das 30 estrategias (nome, funcao). Algumas precisam do numero do
# concurso-alvo (para seed deterministica) e sao chamadas com lambda.
def construir_lista_estrategias(concurso_alvo: int):
    return [
        ("Vizinhos", est_vizinhos),
        ("Massas", est_massas),
        ("Caos", lambda ctx: est_caos(ctx, concurso_alvo)),
        ("FFT", est_fft),
        ("Periodos", est_periodos),
        ("Frequencia", est_frequencia),
        ("Atraso", est_atraso),
        ("Matriz_Modular", est_matriz_modular),
        ("Centroide", est_centroide),
        ("Grafos", est_grafos),
        ("Diagonais", est_diagonais),
        ("Espelhos", est_espelhos),
        ("Primos", est_primos),
        ("Fibonacci", est_fibonacci),
        ("Triangulares", est_triangulares),
        ("Paridade", est_paridade),
        ("Soma_Alvo", est_soma_alvo),
        ("Repetidos", est_repetidos),
        ("Terminacao", est_terminacao),
        ("Quadrantes", est_quadrantes),
        ("Onda_Senoidal", est_onda_senoidal),
        ("Coocorrencia_Ultimo", est_coocorrencia_ultimo),
        ("Excentricidade", est_excentricidade),
        ("Frios", est_frios),
        ("Sequencia_Aritmetica", est_sequencia_aritmetica),
        ("Moldura_Centro", est_moldura_centro),
        ("Hash_Deterministico", lambda ctx: est_hash_deterministico(ctx, concurso_alvo)),
        ("Consecutivos_Historicos", est_consecutivos_historicos),
        ("Media_Movel", est_media_movel),
        ("Amplitude_Extremos", est_amplitude_extremos),
    ]


N_ESTRATEGIAS = 30
TOP_K_POR_ESTRATEGIA = 18

# ====================================================================== #
#  FASE 2/3 — VETORES, FOOTPRINT, CAMPO AGREGADO, CONVERGENCIA           #
# ====================================================================== #
def normalizar(scores: Dict[int, float]) -> Dict[int, float]:
    completo = {n: scores.get(n, 0.0) for n in range(1, 61)}
    vals = list(completo.values())
    lo, hi = min(vals), max(vals)
    if hi - lo < 1e-9:
        return {n: 0.0 for n in completo}
    return {n: (v - lo) / (hi - lo) for n, v in completo.items()}


def direcoes_de_scores(norm: Dict[int, float]) -> Dict[int, Tuple[float, float]]:
    """Para cada casa, direcao = soma vetorial na direcao dos vizinhos com
    score MAIOR que o proprio (mesma logica de gradiente da etapa 10)."""
    out = {}
    for n in range(1, 61):
        acc_dx, acc_dy, peso_total = 0.0, 0.0, 0.0
        for viz, dx, dy in vizinhos_direcionados(n):
            peso = norm[viz] - norm[n]
            if peso > 0:
                acc_dx += dx * peso
                acc_dy += dy * peso
                peso_total += peso
        if peso_total > 1e-9:
            dx, dy = acc_dx / peso_total, acc_dy / peso_total
            nrm = math.hypot(dx, dy) or 1.0
            out[n] = (dx / nrm, dy / nrm)
        else:
            out[n] = (0.0, 0.0)
    return out


def footprint(n: int, dx: float, dy: float) -> List[Tuple[int, float]]:
    """A propria casa (peso 1.0) + vizinhos ortogonais cujo produto escalar
    com a direcao NAO e fortemente oposto (exclui so o lado 'atras' da seta).
    Reproduz o exemplo do Doug: 22 (seta pra baixo) ilumina 21,22,23,32."""
    out = [(n, 1.0)]
    if abs(dx) < 1e-6 and abs(dy) < 1e-6:
        return out
    lin, col = pos(n)
    ortogonais = []
    if lin - 1 >= 0:
        ortogonais.append((numero(lin - 1, col), 0.0, -1.0))
    if lin + 1 < N_LINHAS:
        ortogonais.append((numero(lin + 1, col), 0.0, 1.0))
    if col - 1 >= 0:
        ortogonais.append((numero(lin, col - 1), -1.0, 0.0))
    if col + 1 < N_COLS:
        ortogonais.append((numero(lin, col + 1), 1.0, 0.0))
    for viz, vdx, vdy in ortogonais:
        dot = dx * vdx + dy * vdy
        if dot >= -0.1:
            peso = 0.4 + 0.6 * max(0.0, dot)
            out.append((viz, peso))
    return out


def campo_derivadas(vx: Dict[int, float], vy: Dict[int, float]) -> Tuple[Dict[int, float], Dict[int, float]]:
    """Divergente e rotacional discretos do campo agregado."""
    div, curl = {}, {}
    for n in range(1, 61):
        lin, col = pos(n)
        direita = numero(lin, min(col + 1, N_COLS - 1))
        esquerda = numero(lin, max(col - 1, 0))
        baixo = numero(min(lin + 1, N_LINHAS - 1), col)
        cima = numero(max(lin - 1, 0), col)
        div[n] = (vx[direita] - vx[esquerda]) / 2.0 + (vy[baixo] - vy[cima]) / 2.0
        curl[n] = (vy[direita] - vy[esquerda]) / 2.0 - (vx[baixo] - vx[cima]) / 2.0
    return div, curl


def gerar_candidatos_ensemble(ctx: Contexto, concurso_alvo: int,
                               pesos_estrategia: Dict[str, float],
                               bias_atual: Optional[Tuple[float, float]]) -> Dict:
    """Roda as 30 estrategias, projeta vetores, agrega no campo 6x10,
    calcula convergencia/redemoinho/corredor/gargalo e devolve os 6
    candidatos finais + diagnosticos."""
    estrategias = construir_lista_estrategias(concurso_alvo)

    acc_mag: Dict[int, float] = {n: 0.0 for n in range(1, 61)}
    acc_diversidade: Dict[int, set] = {n: set() for n in range(1, 61)}
    acc_vx: Dict[int, float] = {n: 0.0 for n in range(1, 61)}
    acc_vy: Dict[int, float] = {n: 0.0 for n in range(1, 61)}
    top6_por_estrategia: Dict[str, List[int]] = {}

    for nome, fn in estrategias:
        try:
            scores_raw = fn(ctx)
        except Exception as e:
            log.warning(f"Estrategia {nome} falhou no concurso {concurso_alvo}: {e}")
            scores_raw = {}
        norm = normalizar(scores_raw)
        direcoes = direcoes_de_scores(norm)
        peso_estrat = pesos_estrategia.get(nome, 1.0)

        candidatos_ordenados = sorted(range(1, 61), key=lambda n: -norm[n])
        top6_por_estrategia[nome] = candidatos_ordenados[:6]
        top_k = [n for n in candidatos_ordenados[:TOP_K_POR_ESTRATEGIA] if norm[n] > 0]

        for n in top_k:
            score = norm[n] * peso_estrat
            dx, dy = direcoes[n]
            for alvo, peso_fp in footprint(n, dx, dy):
                w = score * peso_fp
                acc_mag[alvo] += w
                acc_diversidade[alvo].add(nome)
                acc_vx[alvo] += dx * w
                acc_vy[alvo] += dy * w

    # normaliza o campo vetorial agregado (direcao unitaria + magnitude separada)
    mag_vetor: Dict[int, float] = {}
    vx_norm: Dict[int, float] = {}
    vy_norm: Dict[int, float] = {}
    for n in range(1, 61):
        m = math.hypot(acc_vx[n], acc_vy[n])
        mag_vetor[n] = m
        if m > 1e-9:
            vx_norm[n] = acc_vx[n] / m
            vy_norm[n] = acc_vy[n] / m
        else:
            vx_norm[n] = vy_norm[n] = 0.0

    div, curl = campo_derivadas(vx_norm, vy_norm)

    diversidade = {n: len(acc_diversidade[n]) for n in range(1, 61)}
    convergencia = {n: max(0.0, -div[n]) for n in range(1, 61)}
    redemoinho = {n: abs(curl[n]) for n in range(1, 61)}
    gargalo = {n: diversidade[n] * acc_mag[n] for n in range(1, 61)}

    corredor: Dict[int, float] = {}
    for n in range(1, 61):
        if mag_vetor[n] < 1e-9:
            corredor[n] = 0.0
            continue
        dots = []
        for viz in vizinhos_simples(n):
            if mag_vetor[viz] > 1e-9:
                dots.append(vx_norm[n] * vx_norm[viz] + vy_norm[n] * vy_norm[viz])
        corredor[n] = (sum(dots) / len(dots)) * mag_vetor[n] if dots else 0.0

    n_div = normalizar(diversidade)
    n_mag = normalizar(acc_mag)
    n_conv = normalizar(convergencia)
    n_garg = normalizar(gargalo)
    n_corr = normalizar({n: max(0.0, corredor[n]) for n in range(1, 61)})
    n_vort = normalizar(redemoinho)

    score_final = {}
    for n in range(1, 61):
        score_final[n] = (0.30 * n_div[n] + 0.20 * n_mag[n] + 0.20 * n_conv[n] +
                           0.15 * n_garg[n] + 0.10 * n_corr[n] + 0.05 * n_vort[n])

    ranking = sorted(range(1, 61), key=lambda n: -score_final[n])
    candidatos = ranking[:6]

    # aplica o "empurrao" aprendido dos quase-acertos (bias estrutural)
    nudges = 0
    if bias_atual is not None:
        bdl, bdc = bias_atual
        if math.hypot(bdl, bdc) > 0.35:
            novos = []
            usados = set(candidatos)
            for c in candidatos:
                lin, col = pos(c)
                alvo = numero(round(lin + bdl), round(col + bdc))
                if (alvo != c and alvo not in usados and
                        score_final[alvo] >= 0.70 * score_final[c]):
                    novos.append(alvo)
                    usados.add(alvo)
                    nudges += 1
                else:
                    novos.append(c)
                    usados.add(c)
            candidatos = novos

    candidatos = sorted(set(candidatos))
    # garante 6 unicos (fallback se colisao no nudge)
    idx = 0
    while len(candidatos) < 6 and idx < len(ranking):
        if ranking[idx] not in candidatos:
            candidatos.append(ranking[idx])
        idx += 1
    candidatos = sorted(candidatos[:6])

    diversidade_media = sum(diversidade[c] for c in candidatos) / 6.0
    convergencia_media = sum(convergencia[c] for c in candidatos) / 6.0
    redemoinho_max = max(redemoinho[c] for c in candidatos)
    corredor_detectado = any(corredor[c] > 0.15 for c in candidatos)

    return {
        "candidatos": candidatos,
        "diversidade_media": round(diversidade_media, 2),
        "convergencia_media": round(convergencia_media, 3),
        "redemoinho_max": round(redemoinho_max, 3),
        "corredor_detectado": corredor_detectado,
        "nudges": nudges,
        "top6_por_estrategia": top6_por_estrategia,
    }


# ====================================================================== #
#  NOTA ESTRUTURAL / QUASE-ACERTO                                        #
# ====================================================================== #
def nota_estrutural_candidato(cand: int, reais: List[int]) -> Tuple[float, Optional[Tuple[int, int]]]:
    """Devolve (credito, deslocamento) onde deslocamento = (dlin,dcol) do
    candidato ate o numero real mais proximo, SE for um quase-acerto
    (nao acerto direto, mas vizinho ortogonal/diagonal/+-1 na grade)."""
    if cand in reais:
        return 1.0, None
    melhor_credito = 0.0
    melhor_desloc = None
    for r in reais:
        d = dist_grade(cand, r)
        if d <= 1.001:  # ortogonal (dist 1.0)
            credito = 0.5
        elif d <= 1.5:  # diagonal (dist ~1.414)
            credito = 0.35
        else:
            continue
        if credito > melhor_credito:
            melhor_credito = credito
            (lc, cc), (lr, cr) = pos(cand), pos(r)
            melhor_desloc = (lr - lc, cr - cc)
    return melhor_credito, melhor_desloc


def avaliar_candidatos(candidatos: List[int], reais: List[int]) -> Dict:
    creditos = []
    deslocamentos = []
    acertos_diretos = 0
    quase = 0
    for c in candidatos:
        credito, desloc = nota_estrutural_candidato(c, reais)
        creditos.append(credito)
        if credito == 1.0:
            acertos_diretos += 1
        elif credito > 0:
            quase += 1
            deslocamentos.append(desloc)
    return {
        "acertos": acertos_diretos,
        "quase_acertos": quase,
        "score_estrutural": round(sum(creditos) / len(creditos), 3) if creditos else 0.0,
        "deslocamentos": deslocamentos,
    }


# ====================================================================== #
#  CACHE INCREMENTAL                                                     #
# ====================================================================== #
def ler_cache() -> Tuple[Optional[int], List[List], Dict[str, float]]:
    if not os.path.exists(CHUTES_XLSX):
        return None, [], {}
    try:
        xls = pd.ExcelFile(CHUTES_XLSX, engine="openpyxl")
        if ABA not in xls.sheet_names:
            return None, [], {}
        df = xls.parse(ABA, header=2)
        df_bt = df[df["Tipo"] == "BACKTEST"]
        pesos = {}
        if df_bt.empty:
            return None, [], {}
        ultimo = int(df_bt["Concurso"].max())
        linhas = df_bt.values.tolist()
        return ultimo, linhas, pesos
    except Exception as e:
        log.warning(f"Nao foi possivel ler cache ({e}); recomecando do zero.")
        return None, [], {}


def carregar_estado_aprendido() -> Optional[Tuple[Dict[str, float], Dict[str, float], Dict[str, int], deque]]:
    """Le a aba oculta com os pesos/desempenho/bias aprendidos na ultima execucao
    (sem isso, uma execucao com 0 concursos novos reiniciaria os pesos do zero e
    apagaria todo o aprendizado acumulado no backtest anterior)."""
    if not os.path.exists(CHUTES_XLSX):
        return None
    try:
        wb = load_workbook(CHUTES_XLSX, read_only=True)
        if ESTADO_ABA not in wb.sheetnames:
            return None
        ws = wb[ESTADO_ABA]
        linhas = list(ws.iter_rows(values_only=True))
        pesos, perf, acertos_tot = {}, {}, {}
        bias_deque = deque(maxlen=150)
        for r in linhas[1:]:
            if not r or r[0] is None:
                continue
            if r[0] == "__BIAS_DEQUE__":
                try:
                    itens = json.loads(r[1])
                    bias_deque = deque((tuple(x) for x in itens), maxlen=150)
                except Exception:
                    pass
                continue
            nome, peso, p, ac = r[0], r[1], r[2], r[3]
            pesos[nome] = float(peso)
            perf[nome] = float(p)
            acertos_tot[nome] = int(ac)
        if not pesos:
            return None
        return pesos, perf, acertos_tot, bias_deque
    except Exception as e:
        log.warning(f"Nao foi possivel ler estado aprendido ({e}); pesos reiniciados do zero.")
        return None


def _gravar_estado_aprendido(wb, pesos: Dict[str, float], perf: Dict[str, float],
                              acertos_tot: Dict[str, int], bias_deque: deque):
    if ESTADO_ABA in wb.sheetnames:
        del wb[ESTADO_ABA]
    ws = wb.create_sheet(ESTADO_ABA)
    ws.sheet_state = "hidden"
    ws.append(["Estrategia", "Peso", "Perf_EMA", "Acertos_Totais"])
    for nome in pesos:
        ws.append([nome, pesos[nome], perf[nome], acertos_tot[nome]])
    ws.append(["__BIAS_DEQUE__", json.dumps([list(d) for d in bias_deque]), None, None])


# ====================================================================== #
#  GRAVACAO NO EXCEL                                                     #
# ====================================================================== #
COLUNAS = [
    "Tipo", "Concurso", "N1", "N2", "N3", "N4", "N5", "N6",
    "Acertos", "Erros", "Score_Estrutural", "QuaseAcertos",
    "Diversidade_Media", "Convergencia_Media", "Corredor_Detectado", "Redemoinho_Max",
    "Bias_dLin", "Bias_dCol", "Nudges_Aplicados", "Top3_Estrategias", "Timestamp",
]


def gravar_aba(linhas: List[List], ranking_estrategias: List[Tuple[str, float, float, int]],
               proximo: int, data_str: str,
               pesos_estrategia: Dict[str, float], perf_estrategia: Dict[str, float],
               acertos_totais_estrategia: Dict[str, int], bias_deque: deque):
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if os.path.exists(CHUTES_XLSX):
        wb = load_workbook(CHUTES_XLSX)
    else:
        wb = Workbook()
        if "Sheet" in wb.sheetnames:
            del wb["Sheet"]

    if ABA in wb.sheetnames:
        del wb[ABA]
    ws = wb.create_sheet(ABA, 0)

    n_col = len(COLUNAS)
    ultima_letra = get_column_letter(n_col)

    ws.merge_cells(f"A1:{ultima_letra}1")
    ws["A1"] = (f"MEGA VETORES DE MOVIMENTO — 30 ESTRATEGIAS / CONVERGENCIA  |  {ts}  |  "
                f"Proximo: concurso {proximo} ({data_str})")
    ws["A1"].font = FONT_TITULO
    ws["A1"].fill = FILL_HEADER
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 28

    ws.merge_cells(f"A2:{ultima_letra}2")
    ws["A2"] = ("30 estrategias diferentes (vizinhos, massas, caos, FFT, periodos, frequencia, atraso, "
                "matriz modular, centroide, grafos, diagonais, espelhos, primos, fibonacci, triangulares, "
                "paridade, soma-alvo, repetidos, terminacao, quadrantes, onda senoidal, coocorrencia, "
                "excentricidade, frios, sequencia aritmetica, moldura/centro, hash, consecutivos, media "
                "movel, amplitude) geram candidatos que viram vetores na grade 6x10 do volante. A IA "
                "procura CONVERGENCIAS (diversidade de estrategias apontando pra mesma casa + magnitude + "
                "sinais de sink/vortice/corredor/gargalo), nao frequencia bruta. Score_Estrutural credita "
                "quase-acertos (vizinho na grade) alem do acerto direto; o deslocamento desses quase-acertos "
                "vira um 'empurrao' aprendido (Bias) aplicado nos proximos candidatos. Os pesos de cada "
                "estrategia sao reajustados ao longo de todo o backtest (reanalise comparativa) e usados no "
                "chute final.")
    ws["A2"].font = Font(italic=True)
    ws["A2"].fill = FILL_INFO
    ws["A2"].alignment = Alignment(horizontal="center", wrap_text=True)
    ws.row_dimensions[2].height = 70

    for ci, h in enumerate(COLUNAS, 1):
        c = ws.cell(row=3, column=ci, value=h)
        c.fill = FILL_HEADER
        c.font = FONT_HEADER
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = BORDA
    ws.row_dimensions[3].height = 30

    idx_tipo = COLUNAS.index("Tipo")
    idx_n1 = COLUNAS.index("N1")

    row = 4
    for linha in linhas:
        for ci, valor in enumerate(linha, 1):
            c = ws.cell(row=row, column=ci, value=valor)
            c.border = BORDA
            c.alignment = Alignment(horizontal="center", wrap_text=(ci == COLUNAS.index("Top3_Estrategias") + 1))
            if ci in range(idx_n1 + 1, idx_n1 + 7):
                c.fill = FILL_V1
                c.font = Font(bold=True)
        if str(linha[idx_tipo]) == "PREVISAO":
            for ci in range(1, n_col + 1):
                ws.cell(row=row, column=ci).fill = FILL_PREVISAO
        row += 1

    backtest_rows = [l for l in linhas if str(l[idx_tipo]) == "BACKTEST"]
    if backtest_rows:
        idx_ac = COLUNAS.index("Acertos")
        idx_score = COLUNAS.index("Score_Estrutural")
        media_ac = sum(l[idx_ac] for l in backtest_rows) / len(backtest_rows)
        media_score = sum(l[idx_score] for l in backtest_rows) / len(backtest_rows)
        row += 1
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=n_col)
        ws.cell(row=row, column=1,
                value=(f"RESUMO ({len(backtest_rows)} concursos em backtest)  |  "
                       f"Media acertos diretos: {media_ac:.2f}/6  |  "
                       f"Media score estrutural: {media_score:.3f} (1.0 = 6 acertos diretos)"))
        ws.cell(row=row, column=1).fill = FILL_BLOCO
        ws.cell(row=row, column=1).font = FONT_BLOCO
        ws.cell(row=row, column=1).alignment = Alignment(horizontal="center")
        row += 2

    # ---- RANKING COMPARATIVO DAS 30 ESTRATEGIAS (reanalise profunda) ----
    row += 1
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=n_col)
    ws.cell(row=row, column=1, value="RANKING COMPARATIVO DAS 30 ESTRATEGIAS (aprendido em todo o backtest)")
    ws.cell(row=row, column=1).fill = FILL_BLOCO
    ws.cell(row=row, column=1).font = FONT_BLOCO
    ws.cell(row=row, column=1).alignment = Alignment(horizontal="center")
    row += 1
    cab2 = ["Estrategia", "Peso_Final", "Desempenho_Medio(EMA)", "Acertos_Diretos_Totais"]
    for ci, h in enumerate(cab2, 1):
        c = ws.cell(row=row, column=ci, value=h)
        c.fill = FILL_HEADER
        c.font = FONT_HEADER
        c.border = BORDA
        c.alignment = Alignment(horizontal="center")
    row += 1
    for nome, peso, desemp, acertos_tot in sorted(ranking_estrategias, key=lambda x: -x[1]):
        ws.cell(row=row, column=1, value=nome).border = BORDA
        ws.cell(row=row, column=2, value=round(peso, 3)).border = BORDA
        ws.cell(row=row, column=3, value=round(desemp, 3)).border = BORDA
        ws.cell(row=row, column=4, value=acertos_tot).border = BORDA
        for ci in range(1, 5):
            ws.cell(row=row, column=ci).alignment = Alignment(horizontal="center")
        row += 1

    ws.column_dimensions["A"].width = 14
    for ci in range(2, n_col + 1):
        letra = get_column_letter(ci)
        larg = 26 if ci == COLUNAS.index("Top3_Estrategias") + 1 else 13
        ws.column_dimensions[letra].width = larg

    ws.freeze_panes = "A4"

    _gravar_estado_aprendido(wb, pesos_estrategia, perf_estrategia, acertos_totais_estrategia, bias_deque)

    wb.save(CHUTES_XLSX)
    log.info(f"Aba '{ABA}' salva em {CHUTES_XLSX}")

    try:
        import shutil
        shutil.copy2(CHUTES_XLSX, os.path.join(RESULTADO_DIR, "CHUTES_MEGA_SENA.xlsx"))
    except Exception as e:
        log.warning(f"Falha copiando para Resultado/: {e}")


def gerar_relatorio(linhas: List[List], ranking_estrategias: List[Tuple[str, float, float, int]],
                     proximo: int, data_str: str):
    idx_tipo = COLUNAS.index("Tipo")
    backtest_rows = [l for l in linhas if str(l[idx_tipo]) == "BACKTEST"]
    previsao_rows = [l for l in linhas if str(l[idx_tipo]) == "PREVISAO"]

    md = ["# Relatorio — Mega Vetores de Movimento (30 estrategias / convergencia)", ""]
    md.append(f"**Gerado:** {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    md.append(f"**Proximo sorteio:** concurso {proximo} ({data_str})")
    md.append("")
    if backtest_rows:
        idx_ac = COLUNAS.index("Acertos")
        idx_score = COLUNAS.index("Score_Estrutural")
        media_ac = sum(l[idx_ac] for l in backtest_rows) / len(backtest_rows)
        media_score = sum(l[idx_score] for l in backtest_rows) / len(backtest_rows)
        md.append(f"## Backtest walk-forward ({len(backtest_rows)} concursos)")
        md.append("")
        md.append(f"- Media de acertos diretos: **{media_ac:.2f}/6**")
        md.append(f"- Media de score estrutural: **{media_score:.3f}**")
        md.append("")
    md.append("## Top 10 estrategias (peso final aprendido)")
    md.append("")
    for nome, peso, desemp, acertos_tot in sorted(ranking_estrategias, key=lambda x: -x[1])[:10]:
        md.append(f"- **{nome}**: peso {peso:.3f} | desempenho medio {desemp:.3f} | "
                   f"{acertos_tot} acertos diretos no backtest")
    md.append("")
    if previsao_rows:
        p = previsao_rows[-1]
        idx_n1 = COLUNAS.index("N1")
        nums = p[idx_n1:idx_n1 + 6]
        md.append(f"## Previsao para o concurso {proximo}")
        md.append("")
        md.append(f"- **Numeros:** {', '.join(f'{int(n):02d}' for n in nums)}")
        md.append("")

    md_path = os.path.join(RESULTADO_DIR, "relatorio_vetores_movimento.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    log.info(f"Relatorio salvo em {md_path}")


# ====================================================================== #
#  MAIN / WALK-FORWARD                                                   #
# ====================================================================== #
BASELINE_ESPERADO = 6 * 6 / 60.0  # expectativa de acertos diretos para 6 chutes ao acaso = 0.6


def main():
    parser = argparse.ArgumentParser(description="Mega vetores de movimento - 30 estrategias / convergencia")
    parser.add_argument("--desde", type=int, default=None)
    parser.add_argument("--rebuild", action="store_true")
    parser.add_argument("--limite", type=int, default=None)
    args = parser.parse_args()

    hist, df_hist = carregar_historico()
    if not hist:
        log.error("Sem historico disponivel. Abortando.")
        return 1

    concursos_asc = sorted(hist.keys())
    MIN_HIST = 60

    ultimo_cache, linhas_cache, _ = (None, [], {}) if args.rebuild else ler_cache()

    if args.desde is not None:
        inicio = args.desde
        linhas_cache = [l for l in linhas_cache if int(l[COLUNAS.index("Concurso")]) < inicio]
    elif ultimo_cache is not None:
        inicio = ultimo_cache + 1
    else:
        inicio = concursos_asc[MIN_HIST] if len(concursos_asc) > MIN_HIST else concursos_asc[-1]

    alvo_concursos = [c for c in concursos_asc if c >= inicio]
    if args.limite is not None:
        alvo_concursos = alvo_concursos[:args.limite]

    log.info(f"Total historico: {len(concursos_asc)} | Ja em cache: {len(linhas_cache)} | "
             f"Novos a processar agora: {len(alvo_concursos)}")

    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # ---- estado incremental que atravessa TODO o walk-forward ----
    ctx = Contexto(hist)
    for c in concursos_asc:
        if c < inicio:
            ctx.registrar(c)
        else:
            break

    nomes_estrategias = [nome for nome, _ in construir_lista_estrategias(0)]

    estado_prev = None if (args.rebuild or ultimo_cache is None) else carregar_estado_aprendido()
    if estado_prev is not None:
        pesos_estrategia, perf_estrategia, acertos_totais_estrategia, bias_deque = estado_prev
        # garante que todas as 30 estrategias existem (protege contra versoes antigas)
        for nome in nomes_estrategias:
            perf_estrategia.setdefault(nome, BASELINE_ESPERADO)
            pesos_estrategia.setdefault(nome, 1.0)
            acertos_totais_estrategia.setdefault(nome, 0)
        log.info(f"Estado aprendido carregado (pesos/perf/bias de execucoes anteriores). "
                 f"Bias em memoria: {len(bias_deque)} quase-acertos.")
    else:
        pesos_estrategia = {n: 1.0 for n in nomes_estrategias}
        perf_estrategia = {n: BASELINE_ESPERADO for n in nomes_estrategias}
        acertos_totais_estrategia = {n: 0 for n in nomes_estrategias}
        bias_deque = deque(maxlen=150)

    novas_linhas: List[List] = []
    total = len(alvo_concursos)
    for i, concurso in enumerate(alvo_concursos):
        if len(ctx.processed_asc) < MIN_HIST:
            ctx.registrar(concurso)
            continue

        reais = hist[concurso]

        bias_atual = None
        if len(bias_deque) >= 20:
            bias_atual = (sum(d[0] for d in bias_deque) / len(bias_deque),
                          sum(d[1] for d in bias_deque) / len(bias_deque))

        resultado = gerar_candidatos_ensemble(ctx, concurso, pesos_estrategia, bias_atual)
        candidatos = resultado["candidatos"]

        avaliacao = avaliar_candidatos(candidatos, reais)
        for desloc in avaliacao["deslocamentos"]:
            bias_deque.append(desloc)

        # atualiza desempenho de cada estrategia (causal: usa o top-6 que ELA MESMA
        # geraria, comparado ao resultado real deste concurso)
        for nome, top6 in resultado["top6_por_estrategia"].items():
            aval_estrat = avaliar_candidatos(top6, reais)
            perf_estrategia[nome] = 0.95 * perf_estrategia[nome] + 0.05 * aval_estrat["score_estrutural"] * 6
            acertos_totais_estrategia[nome] += aval_estrat["acertos"]

        # peso relativo a media da POPULACAO de estrategias (nao a uma constante fixa) --
        # assim o peso reflete quem esta performando ACIMA/ABAIXO das outras 29, em vez de
        # saturar todo mundo no teto quando o score estrutural (que credita quase-acerto)
        # fica sistematicamente acima do baseline teorico de acerto direto puro.
        media_populacao = sum(perf_estrategia.values()) / len(perf_estrategia)
        if media_populacao < 1e-6:
            media_populacao = BASELINE_ESPERADO
        for nome in perf_estrategia:
            pesos_estrategia[nome] = max(0.3, min(2.5, perf_estrategia[nome] / media_populacao))

        top3 = sorted(pesos_estrategia.items(), key=lambda x: -x[1])[:3]
        top3_str = ", ".join(f"{n}({p:.2f})" for n, p in top3)

        bias_dl, bias_dc = bias_atual if bias_atual else (0.0, 0.0)

        novas_linhas.append([
            "BACKTEST", concurso, *candidatos,
            avaliacao["acertos"], 6 - avaliacao["acertos"], avaliacao["score_estrutural"],
            avaliacao["quase_acertos"], resultado["diversidade_media"], resultado["convergencia_media"],
            resultado["corredor_detectado"], resultado["redemoinho_max"],
            round(bias_dl, 3), round(bias_dc, 3), resultado["nudges"], top3_str, ts,
        ])

        ctx.registrar(concurso)

        if (i + 1) % 200 == 0 or (i + 1) == total:
            log.info(f"Progresso: {i + 1}/{total} concursos processados (ultimo: {concurso})")

    todas_linhas = linhas_cache + novas_linhas
    todas_linhas.sort(key=lambda l: int(l[COLUNAS.index("Concurso")]))

    # ---- PREVISAO para o proximo concurso, usando os pesos MATUROS (todo o historico) ----
    proximo, data_str = calcular_proximo(hist, df_hist)
    bias_final = None
    if len(bias_deque) >= 20:
        bias_final = (sum(d[0] for d in bias_deque) / len(bias_deque),
                      sum(d[1] for d in bias_deque) / len(bias_deque))

    resultado_prev = gerar_candidatos_ensemble(ctx, proximo, pesos_estrategia, bias_final)
    cand_prev = resultado_prev["candidatos"]
    top3_prev = sorted(pesos_estrategia.items(), key=lambda x: -x[1])[:3]
    top3_prev_str = ", ".join(f"{n}({p:.2f})" for n, p in top3_prev)
    bdl, bdc = bias_final if bias_final else (0.0, 0.0)

    linha_previsao = [
        "PREVISAO", proximo, *cand_prev, "-", "-", "-", "-",
        resultado_prev["diversidade_media"], resultado_prev["convergencia_media"],
        resultado_prev["corredor_detectado"], resultado_prev["redemoinho_max"],
        round(bdl, 3), round(bdc, 3), resultado_prev["nudges"], top3_prev_str, ts,
    ]
    todas_linhas.append(linha_previsao)

    log.info(f"PREVISAO concurso {proximo}: {cand_prev}")
    log.info(f"Top 3 estrategias (peso final): {top3_prev_str}")

    ranking_estrategias = [
        (nome, pesos_estrategia[nome], perf_estrategia[nome], acertos_totais_estrategia[nome])
        for nome in nomes_estrategias
    ]

    gravar_aba(todas_linhas, ranking_estrategias, proximo, data_str,
               pesos_estrategia, perf_estrategia, acertos_totais_estrategia, bias_deque)
    gerar_relatorio(todas_linhas, ranking_estrategias, proximo, data_str)

    log.info("=" * 64)
    log.info("MEGA VETORES DE MOVIMENTO — CONCLUIDO")
    log.info("=" * 64)
    return 0


if __name__ == "__main__":
    sys.exit(main())
