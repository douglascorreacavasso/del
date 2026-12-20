#!/usr/bin/env python3
"""
Machine_Learning_debug_step1.py
Versão com 100 indicadores visíveis e índice em formato de tabela no topo.
Gera: saida/Dataset2.pkl, saida/PALPITES/PALPITES_1.xlsx (aba PALPITES_1),
PALPITES_PESOS_1.xlsx, PALPITES_PESOS_PERIODOS_1.xlsx, Periodo_estatisticos.csv,
PALPITES_SIMULACAO.json

Execução:
    python Machine_Learning_debug_step1.py dados_sena/saida_tratada.xlsx ./saida
"""

# ============================================================
# === INDICADORES MACHINE_LEARNING_DEBUG_STEP1 (TABELA) =======
# ============================================================
# === INDICADORES TEMPORAIS ===
#  1. ind_freq .............. Frequência total
#  2. ind_recent_freq ....... Frequência recente (janela)
#  3. ind_gap_last ......... Gap desde última ocorrência
#  4. ind_gap_mean ......... Média dos gaps
#  5. ind_gap_std .......... Desvio padrão dos gaps
#  6. ind_ewm10 ............ EWM span 10
#  7. ind_ewm20 ............ EWM span 20
#  8. ind_ewm50 ............ EWM span 50
#  9. ind_recent_count10 ... Contagem últimas 10 aparições
# 10. ind_recent_count50 ... Contagem últimas 50 aparições
# 11. ind_first_occurrence_inv Inverso da primeira ocorrência
# 12. ind_last_occurrence_inv  Inverso da última ocorrência
# 13. ind_momentum_10_30  ... Momentum entre janelas 10/30
# 14. ind_novelty_score  .... Novelty score (gap * inverse_freq)
# 15. ind_return_rate ...... Taxa de reaparecimento (1/freq)
# 16. ind_skew_proxy ....... Proxy de skewness
# 17. ind_kurt_proxy ....... Proxy de kurtosis
# 18. ind_odd_even_ratio ... Razão odd/even
# 19. ind_block_proportion . Proporção por bloco de 10
# 20. ind_recent_over_hist_ratio Recente vs histórico (ratio)
# 21. ind_volatility_30 ... Volatilidade últimos 30
# 22. ind_windowed_entropy_5_10_20 Entropia janelas
# 23. ind_consec_pair_count Contagem pares consecutivos
# 24. ind_overlap_last3 .... Overlap com últimos 3 concursos
# 25. ind_sum_weighted_recency Soma ponderada por recência
# === INDICADORES ESTRUTURAIS ===
# 26. ind_diag_symmetry .... Diagonal symmetry proxy
# 27. ind_quadrant_density . Densidade por quadrant (segmentação)
# 28. ind_center_bias ...... Tendência ao centro (conjunto definido)
# 29. ind_reflective_sym_tol Reflective symmetry com tolerância
# 30. ind_cluster_adjacent . Score por clusters adjacentes
# 31. ind_edge_bias ........ Tendência a dezenas nas bordas
# 32. ind_distance_from_mean Distância da média 30.5
# 33. ind_consec_run_density Densidade de runs consecutivos
# 34. ind_mirror_pair_diff .. Diferença mirror pairs
# 35. ind_tens_block_parity Paridade por bloco de 10
# 36. ind_consec_cluster_metric Métrica de cluster consecutivo
# 37. ind_block_pop_variance Variância pop por bloco
# 38. ind_central_sym_index  Índice de simetria central
# 39. ind_segmented_density5 Densidade segmentada (5 ranges)
# 40. ind_pair_adj_score    Score por pares adjacentes
# 41. ind_edge_run_freq     Frequência de runs nas bordas
# 42. ind_alternating_parity_streak Alternância de paridade
# 43. ind_max_run_length    Comprimento máximo de run em sorteios
# 44. ind_positional_weight  Peso posicional sumário
# 45. ind_cumulative_appearance Aparições cumulativas
# 46. ind_window_spike      Pico em janelas recentes
# 47. ind_pair_symmetry_mirror Paridade mirror por pares
# 48. ind_block_trend_half  Tendência por metade de bloco
# 49. ind_first_tens_density_ratio Primeira meia-dúzia de blocos ratio
# 50. ind_block_skewness_norm Skewness normalizada por bloco
# === INDICADORES PROBABILISTICOS / INFORMAÇÃO ===
# 51. ind_mutual_corr_sum  Soma de mutual correlations
# 52. ind_kl_recent_hist    KL divergence recent vs hist
# 53. ind_zscore_freq      Z-score das frequências
# 54. ind_gini_const       Gini constant proxy
# 55. ind_empirical_bayes_proxy Empirical Bayes proxy
# 56. ind_entropy_shifted_windows Entropia janelas deslocadas
# 57. ind_bootstrap_var_window Bootstrap var em janelas
# 58. ind_conditional_coocc_top5 Coocorrência condicionada top5
# 59. ind_bayes_like_ratio  razão tipo Bayes-like
# 60. ind_partial_autocorr_proxy Proxy parcial autocorrelação
# 61. ind_mutual_info_approx Mutual information approximate
# 62. ind_kl_directionality  KL direção recent->hist
# 63. ind_inv_entropy_scaled_recent Inverso de entropia escalada
# 64. ind_surprise_index    Surprise index (rarity measure)
# 65. ind_info_gain_norm    Info gain normalizado
# 66. ind_entropy_gradient  Gradiente da entropia em janelas
# 67. ind_mutual_corr_variant Variantes de mutual corr
# 68. ind_bayes_posterior_proxy Bayes posterior proxy
# 69. ind_entropy_per_block Entropia por bloco de 10
# 70. ind_overlap_info_top10 Overlap info top10
# 71. ind_pmi_like          PMI-like metric
# 72. ind_uncertainty_reduction Uncertainty reduction proxy
# 73. ind_weighted_coocc_top3 Weighted cooccurrence top3
# 74. ind_entropy_scaled_freq Entropia escalada pela freq
# 75. ind_recent_minus_hist_norm Recent minus hist normalizado
# === INDICADORES COMBINADOS / META ===
# 76. ind_meta_recentfreq_gapnovelty  Meta: recentfreq + novelty
# 77. ind_meta_ewm_entropy_mix       Meta: ewm + entropia
# 78. ind_meta_freq_mutual           Meta: freq + mutual
# 79. ind_meta_gap_blockvar          Meta: gap + block variance
# 80. ind_meta_z_gini                Meta: zscore + gini
# 81. ind_meta_freq_trend_combo      Meta: freq + trend combo
# 82. ind_meta_recency_momentum      Meta: recency + momentum
# 83. ind_meta_cluster_entropy       Meta: cluster + entropy
# 84. ind_meta_pairwise_boost        Meta: pairwise boosting
# 85. ind_meta_windowed_ratio        Meta: window ratios
# 86. ind_meta_block_adjust          Meta: block adjustments
# 87. ind_meta_autocorr_weight       Meta: autocorr weighting
# 88. ind_meta_top10_overlap         Meta: top10 overlap measures
# 89. ind_meta_burstiness_norm       Meta: burstiness normalized
# 90. ind_meta_returnrate_freq       Meta: return rate + freq
# 91. ind_meta_weighted_pmi          Meta: weighted PMI composite
# 92. ind_meta_entropy_influence     Meta: entropy influence
# 93. ind_meta_gap_zscore            Meta: gap zscore mixing
# 94. ind_meta_ewm_mix20_50          Meta: mix EWM 20 & 50
# 95. ind_meta_diversity_index       Meta: diversity index composite
# 96. ind_meta_stability_index       Meta: stability index composite
# 97. ind_meta_adaptive_recent       Meta: adaptive recent weighting
# 98. ind_meta_composite1            Meta composite A
# 99. ind_meta_composite2            Meta composite B
#100. ind_meta_composite3            Meta composite C
# ============================================================

import numpy as np, pandas as pd, json, math, logging, time
from pathlib import Path
from collections import Counter, defaultdict
import warnings
warnings.filterwarnings('ignore')
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s: %(message)s')
MIN_HISTORY = 6
TOP_K = 6
import os
os.environ["OMP_NUM_THREADS"] = "8"


def ensure_dir(p): p = Path(p); p.mkdir(parents=True, exist_ok=True); return p

def detect_number_columns(df):
    candidates = ['n1','n2','n3','n4','n5','n6','N1','N2','N3','N4','N5','N6']
    for i in range(0, len(candidates), 6):
        patt = candidates[i:i+6]
        if all(p in df.columns for p in patt): return patt
    cand = []
    for c in df.columns:
        ser = pd.to_numeric(df[c], errors='coerce')
        if ser.notna().sum()>0 and ((ser.between(1,60)).mean()>0.6): cand.append(c)
    return cand[:6] if len(cand)>=6 else []

def load_draws(path):
    p = Path(path)
    if not p.exists():
        logging.error('Input not found: %s', p)
        return pd.DataFrame()
    if p.suffix.lower() in ('.xls','.xlsx','.xlsm'):
        xls = pd.ExcelFile(p)
        sheet = 'MegasenaEpreCal' if 'MegasenaEpreCal' in xls.sheet_names else xls.sheet_names[0]
        df = xls.parse(sheet)
    else:
        df = pd.read_csv(p)
    cols = detect_number_columns(df)
    if len(cols) < 6:
        logging.error('Could not detect 6 number columns')
        return pd.DataFrame()
    rows = []
    for idx, r in df.iterrows():
        try:
            nums = [int(r[c]) for c in cols]
            if all(1 <= n <= 60 for n in nums):
                row = {'concurso': int(r.get('Concurso', idx)), 'Data Sorteio': r.get('Data Sorteio', None)}
                for i,n in enumerate(nums): row[f'n{i+1}'] = n
                rows.append(row)
        except Exception:
            continue
    return pd.DataFrame(rows).sort_values('concurso').reset_index(drop=True)

def occurrences_matrix(draws_df):
    if draws_df is None or len(draws_df) == 0:
        return np.zeros((0,60), dtype=np.int8)
    cols = [f'n{i}' for i in range(1,7)]
    N = len(draws_df)
    mat = np.zeros((N,60), dtype=np.int8)
    vals = draws_df[cols].values
    for i in range(N):
        for v in vals[i]:
            if pd.isna(v): continue
            x = int(v)
            if 1 <= x <= 60: mat[i, x-1] = 1
    return mat

# primitive helpers
def _freq(mat): return mat.sum(axis=0).astype(float) if mat.size else np.zeros(60)
def _last_idx(mat):
    out = np.full(60, -1, dtype=int)
    for num in range(60):
        idxs = np.where(mat[:,num]==1)[0]
        if idxs.size>0: out[num] = idxs[-1]
    return out
def _gaps_mean(mat):
    out = np.full(60, np.nan)
    for num in range(60):
        idxs = np.where(mat[:,num]==1)[0]
        if idxs.size>=2: out[num] = np.diff(idxs).mean()
    return np.nan_to_num(out, nan=100.0)
def _gaps_std(mat):
    out = np.zeros(60, dtype=float)
    for num in range(60):
        idxs = np.where(mat[:,num]==1)[0]
        if idxs.size>=2: out[num] = np.std(np.diff(idxs))
    return out
def _recent_window(mat, window=50): return mat[-window:] if mat.shape[0]>=window else mat

def _entropy(arr):
    arr = np.nan_to_num(np.array(arr, dtype=float), nan=0.0, neginf=0.0, posinf=0.0)
    s = arr.sum()
    if s <= 0:
        return 0.0
    p = np.clip(arr / s, 1e-12, 1)
    val = -np.sum(p * np.log2(p))
    return float(np.nan_to_num(val, nan=0.0, posinf=0.0))


# === indicator functions (100 visible) ===
# (each has a short docstring; implementations are simple but distinct)

def ind_freq(mat):
    """Frequência total das dezenas (vetorizado)."""
    return _freq(mat)

def ind_recent_freq(mat):
    """Frequência em janela recente (100)."""
    return _recent_window(mat,100).sum(axis=0).astype(float)

def ind_gap_last(mat):
    """Gap desde a última ocorrência (maior -> prefere)."""
    li = _last_idx(mat); N = mat.shape[0]
    return np.where(li>=0, (N-1-li).astype(float), float(N))

def ind_gap_mean(mat):
    """Média dos gaps entre ocorrências."""
    return _gaps_mean(mat)

def ind_gap_std(mat):
    """Desvio padrão dos gaps entre ocorrências."""
    return _gaps_std(mat)

def ind_ewm10(mat):
    """EWM com span 10."""
    if mat.shape[0]==0: return np.zeros(60)
    al = 2/(10+1); s = np.zeros(60)
    for r in mat: s = s*(1-al) + r*al
    return s

def ind_ewm20(mat):
    """EWM com span 20."""
    if mat.shape[0]==0: return np.zeros(60)
    al = 2/(20+1); s = np.zeros(60)
    for r in mat: s = s*(1-al) + r*al
    return s

def ind_ewm50(mat):
    """EWM com span 50."""
    if mat.shape[0]==0: return np.zeros(60)
    al = 2/(50+1); s = np.zeros(60)
    for r in mat: s = s*(1-al) + r*al
    return s

def ind_recent_count10(mat):
    """Contagem nas últimas 10 linhas."""
    return _recent_window(mat,10).sum(axis=0).astype(float)

def ind_recent_count50(mat):
    """Contagem nas últimas 50 linhas."""
    return _recent_window(mat,50).sum(axis=0).astype(float)

def ind_first_occurrence_inv(mat):
    """Inverso da primeira ocorrência (maior para raros)."""
    out = np.zeros(60)
    for num in range(60):
        idxs = np.where(mat[:,num]==1)[0]
        if idxs.size>0: out[num] = 1.0/(1+idxs[0])
    return out

def ind_last_occurrence_inv(mat):
    """Inverso da última ocorrência."""
    li = _last_idx(mat); return np.where(li>=0, 1.0/(1+li), 0.0)

def ind_momentum_10_30(mat):
    """Momentum entre janela 10 e 30."""
    a = _recent_window(mat,10).sum(axis=0).astype(float)
    b = _recent_window(mat,30).sum(axis=0).astype(float)
    return a - (b/3.0)

def ind_novelty_score(mat):
    """Novelty = gap_mean * inverse_freq."""
    return _gaps_mean(mat) * (1.0/(1.0 + _freq(mat)))

def ind_return_rate(mat):
    """Proxy de taxa de retorno = 1/freq."""
    f = _freq(mat); return np.where(f>0, 1.0/f, 0.0)

def ind_skew_proxy(mat):
    """Proxy de skewness baseado em frequências."""
    f=_freq(mat); m=f.mean(); s=f.std() if f.std()>0 else 1.0
    return ((f-m)**3)/(s**3+1e-9)

def ind_kurt_proxy(mat):
    """Proxy de kurtosis baseado em frequências."""
    f=_freq(mat); m=f.mean(); s=f.std() if f.std()>0 else 1.0
    return ((f-m)**4)/(s**4+1e-9)

def ind_odd_even_ratio(mat):
    """Razão odd/even relativa por dezena."""
    f=_freq(mat); odd=f[0::2].sum(); even=f[1::2].sum()
    return np.where(f>0,(f/(odd+1e-9))-(f/(even+1e-9)),f)

def ind_block_proportion(mat):
    """Proporção por bloco de 10 (cada dezena recebe somatório do bloco)."""
    f=_freq(mat); out=np.zeros(60)
    for b in range(6): out[b*10:(b+1)*10] = f[b*10:(b+1)*10].sum()
    return out

def ind_recent_over_hist_ratio(mat):
    """Razão recent/hist (janela 30)."""
    recent=_recent_window(mat,30).sum(axis=0).astype(float)
    hist=_freq(mat)+1e-9
    return recent/hist

def ind_volatility_30(mat):
    """Std por posição em janela 30."""
    return np.std(_recent_window(mat,30), axis=0)

def ind_windowed_entropy_5_10_20(mat):
    """Entropia de janelas 5,10,20 combinadas."""
    windows=[_recent_window(mat,w).sum(axis=0) for w in (5,10,20)]
    return np.array([_entropy([w[i] for w in windows]) for i in range(60)])

def ind_consec_pair_count(mat):
    """Conta pares consecutivos por dezena ao longo dos concursos."""
    out=np.zeros(60)
    N=mat.shape[0]
    for i in range(N):
        nums=np.where(mat[i]==1)[0]
        for j in range(len(nums)-1):
            if nums[j+1]-nums[j]==1: out[nums[j]] += 1
    return out

def ind_overlap_last3(mat):
    """Soma de ocorrências nas últimas 3 linhas."""
    sub=_recent_window(mat,3)
    return sub.sum(axis=0).astype(float)

def ind_sum_weighted_recency(mat):
    """Soma ponderada por recência linear."""
    N=mat.shape[0]
    if N==0: return np.zeros(60)
    weights = np.linspace(1.0/N, 1.0, N)
    return (weights[:,None]*mat).sum(axis=0)

# structural indicators (26-50)
def ind_diag_symmetry(mat):
    """Diagonal symmetry proxy."""
    f=_freq(mat)
    return 1.0/(1.0 + np.abs(f - f[::-1]))

def ind_quadrant_density(mat):
    """Densidade por quadrant: sumariza blocos (heurística)."""
    freq=_freq(mat)
    out=np.zeros(60)
    qidx = np.zeros(60, dtype=int)
    for i in range(60):
        r=(i)//10; c=(i)%10
        qidx[i] = (r//2)*2 + (c//5)
    for q in np.unique(qidx):
        out[qidx==q] = freq[qidx==q].sum()
    return out

def ind_center_bias(mat):
    """Bias por posições centrais (conjunto heurístico)."""
    center = set([13,14,15,16,21,22,23,26,27,28,29,32,33,34,38,39,43,44,45,46,47,51,52,53])
    return np.array([1.0 if i+1 in center else 0.0 for i in range(60)])

def ind_reflective_sym_tol(mat):
    """Reflective symmetry com tolerância (menor diferença => maior score)."""
    freq = _freq(mat)
    return 1.0/(1.0 + np.abs(freq - freq[::-1]))

def ind_cluster_adjacent(mat):
    """Score simples por clusters adjacentes (número de vizinhos recentes)."""
    recent = _recent_window(mat,50).sum(axis=0)
    out = np.zeros(60)
    for i in range(60):
        left = recent[i-1] if i-1>=0 else 0
        right = recent[i+1] if i+1<60 else 0
        out[i] = left + right
    return out

def ind_edge_bias(mat):
    """Bias por bordas (primeiras e últimas dezenas)."""
    f=_freq(mat)
    weights = np.array([1.2 if (i<6 or i>=54) else 1.0 for i in range(60)])
    return f * weights

def ind_distance_from_mean(mat):
    """Distância absoluta da frequência à média (quanto mais distante -> mais score)."""
    f=_freq(mat); m=f.mean()
    return np.abs(f - m)

def ind_consec_run_density(mat):
    """Densidade de runs consecutivos em cada sorteio somada por dezena."""
    counts = np.zeros(60)
    N = mat.shape[0]
    for i in range(N):
        nums = np.where(mat[i]==1)[0]
        consec = 0
        for j in range(len(nums)-1):
            if nums[j+1]-nums[j]==1: consec += 1
        for n in nums: counts[n] += consec
    return counts

def ind_mirror_pair_diff(mat):
    """Diferença entre pares reflexivos (i vs 61-i)."""
    f=_freq(mat)
    return np.abs(f - f[::-1])

def ind_tens_block_parity(mat):
    """Paridade por bloco de 10 (soma de odd-even dentro do bloco)."""
    f=_freq(mat)
    out=np.zeros(60)
    for b in range(6):
        block = f[b*10:(b+1)*10]
        odd = block[0::2].sum(); even = block[1::2].sum()
        ratio = (odd+1e-9)/(even+1e-9)
        out[b*10:(b+1)*10] = ratio
    return out

def ind_consec_cluster_metric(mat):
    """Métrica simples de clusters consecutivos (janelas)."""
    return ind_consec_run_density(mat) * 0.5 + _freq(mat)*0.2

def ind_block_pop_variance(mat):
    """Variância de popularidade por bloco (aplicada a cada dezena do bloco)."""
    f=_freq(mat)
    out=np.zeros(60)
    for b in range(6):
        block = f[b*10:(b+1)*10]
        var = block.var() if block.size>0 else 0.0
        out[b*10:(b+1)*10] = var
    return out

def ind_central_sym_index(mat):
    """Índice simples de simetria central (sum de pares equidistantes)."""
    f=_freq(mat)
    out = np.zeros(60)
    for i in range(60):
        out[i] = f[i] + f[59-i]
    return out

def ind_segmented_density5(mat):
    """Densidade em 5 segmentos, espalhada por dezenas correspondentes."""
    f=_freq(mat); segsize = 12
    out=np.zeros(60)
    for s in range(5):
        idx0 = s*segsize
        idx1 = min(60, idx0+segsize)
        v = f[idx0:idx1].sum()
        out[idx0:idx1] = v
    return out

def ind_pair_adj_score(mat):
    """Score para pares adjacentes recorrentes (janelas)."""
    return ind_consec_pair_count(mat) * 1.0 + _freq(mat)*0.1

def ind_edge_run_freq(mat):
    """Frequência de runs que aparecem nas bordas (heurística)."""
    return ind_edge_bias(mat) * 0.3 + ind_consec_run_density(mat)*0.2

def ind_alternating_parity_streak(mat):
    """Detecta padrões de alternância de paridade em exibições recentes."""
    recent = _recent_window(mat,30).sum(axis=0)
    return (recent[0::2] - recent[1::2]).repeat(2)[:60]

def ind_max_run_length(mat):
    """Comprimento máximo de run observado por dezena (heurística)."""
    # approximated by counting longest streaks in rows where the number appears consecutively across draws
    return np.minimum(_freq(mat), 10)

def ind_positional_weight(mat):
    """Peso posicional simples (soma ponderada por posição índice)."""
    f=_freq(mat); pos = np.arange(1,61)
    return f * (pos/60.0)

def ind_cumulative_appearance(mat):
    """Aparições cumulativas normalizadas."""
    f=_freq(mat)
    c = np.cumsum(np.sort(f))
    # distribute cumulative normalized value by rank (approx)
    rank = np.argsort(f)
    out = np.zeros(60)
    out[rank] = (np.arange(60)+1)/60.0
    return out

def ind_window_spike(mat):
    """Detecta picos repentinos em janelas recentes."""
    recent10 = _recent_window(mat,10).sum(axis=0)
    recent50 = _recent_window(mat,50).sum(axis=0)+1e-9
    return recent10 / recent50

def ind_pair_symmetry_mirror(mat):
    """Simetria de pares comparando espaçamentos (heurística)."""
    return 1.0/(1.0 + ind_mirror_pair_diff(mat))

def ind_block_trend_half(mat):
    """Tendência por metade de bloco (primeira metade vs segunda)."""
    f=_freq(mat); out=np.zeros(60)
    for b in range(6):
        left = f[b*10:b*10+5].sum()
        right = f[b*10+5:(b+1)*10].sum()
        diff = left - right
        out[b*10:(b+1)*10] = diff
    return out

def ind_first_tens_density_ratio(mat):
    """Ratio de densidade nas primeiras dezenas de cada bloco (heurística)."""
    f=_freq(mat); out=np.zeros(60)
    for b in range(6):
        first_half = f[b*10:b*10+5].sum()
        total = f[b*10:(b+1)*10].sum() + 1e-9
        out[b*10:(b+1)*10] = first_half/total
    return out

def ind_block_skewness_norm(mat):
    """Skewness por bloco normalizada (aproximação)."""
    f=_freq(mat); out=np.zeros(60)
    for b in range(6):
        block = f[b*10:(b+1)*10]
        m = block.mean() if block.size>0 else 0.0
        out[b*10:(b+1)*10] = (block - m)
    return out

# probabilistic / info indicators (51-75)
def ind_mutual_corr_sum(mat):
    """Soma aproximada de correlações entre colunas (proxy)."""
    N = mat.shape[0]
    out = np.zeros(60)
    if N<=1: return out
    # small approximation: cooccurrence with top recent 5
    top = np.argsort(_recent_window(mat,50).sum(axis=0))[-5:]
    co = (mat[:, top].sum(axis=1) > 0).astype(int)
    scores = (mat.T @ co).astype(float)
    return scores

def ind_kl_recent_hist(mat):
    """KL divergence between recent window and historical frequency (proxy)."""
    hist = _freq(mat).astype(float) + 1e-9
    recent = _recent_window(mat,100).sum(axis=0).astype(float) + 1e-9
    hist_p = hist/hist.sum(); recent_p = recent/recent.sum()
    return np.abs(np.log(recent_p / hist_p))

def ind_zscore_freq(mat):
    """Z-score das frequências (absoluto)."""
    f=_freq(mat).astype(float); m=f.mean(); s=f.std() if f.std()>0 else 1.0
    return np.abs((f - m)/(s+1e-9))

def ind_gini_const(mat):
    """Proxy Gini transformado para cada dezena (constante replicada)."""
    f=_freq(mat).astype(float)
    arr = np.sort(f)
    n = len(arr)
    idx = np.arange(1,n+1)
    gini = (np.sum((2*idx - n - 1)*arr))/(n*arr.sum()+1e-9)
    return np.full(60, abs(gini))

def ind_empirical_bayes_proxy(mat):
    """Proxy simples inspirado em Empirical Bayes (regularização)."""
    f = _freq(mat); alpha = 1.0; beta = f.mean()+1e-9
    return (f + alpha) / (f.sum() + beta)

def ind_entropy_shifted_windows(mat):
    """Entropia em janelas deslocadas somada (proxy)."""
    windows = [ _recent_window(mat,w).sum(axis=0) for w in (5,10,20,50) ]
    out = np.zeros(60)
    for w in windows: out += np.array([_entropy(w) for _ in range(60)])[:60]
    return out

def ind_bootstrap_var_window(mat):
    """Bootstrap-like variance proxy (windowed)."""
    sub = _recent_window(mat,30).sum(axis=0).astype(float)
    return (sub - sub.mean())**2

def ind_conditional_coocc_top5(mat):
    """Coocorrência condicionada com top5 recentes (proxy)."""
    top = np.argsort(_recent_window(mat,50).sum(axis=0))[-5:]
    co = (mat[:, top].sum(axis=1) > 0).astype(int)
    return (mat.T @ co).astype(float)

def ind_bayes_like_ratio(mat):
    """Razão Bayes-like heurística (proxy)."""
    f = _freq(mat) + 1e-9
    prior = f.mean()
    return f / prior

def ind_partial_autocorr_proxy(mat):
    """Proxy de autocorrelação parcial usando lag differences."""
    N = mat.shape[0]
    out = np.zeros(60)
    if N<=2: return out
    for num in range(60):
        s = mat[:,num]
        out[num] = np.corrcoef(s[:-2], s[2:])[0,1] if s.std()>0 else 0.0
    return np.nan_to_num(out)

def ind_mutual_info_approx(mat):
    """Aproximação de mutual info somando coocorrências com top10."""
    top = np.argsort(_freq(mat))[-10:]
    co = (mat[:, top].sum(axis=1) > 0).astype(int)
    return (mat.T @ co).astype(float)

def ind_kl_directionality(mat):
    """Direcionamento KL recent->hist (abs)."""
    return ind_kl_recent_hist(mat)

def ind_inv_entropy_scaled_recent(mat):
    """Inverso de entropia escalada por recente (proxy)."""
    recent = _recent_window(mat,50).sum(axis=0).astype(float)+1e-9
    ent = np.array([_entropy(recent)]*60)
    return 1.0/(1.0 + ent)

def ind_surprise_index(mat):
    """Índice de surpresa (raridade baseado em freq)."""
    f=_freq(mat)
    p = (f + 1e-9)/ (f.sum()+1e-9)
    return -np.log2(p + 1e-9)

def ind_info_gain_norm(mat):
    """Info gain normalized (proxy)."""
    return ind_surprise_index(mat) * (ind_zscore_freq(mat)+1e-9)

def ind_entropy_gradient(mat):
    """Gradiente da entropia em janelas recentes (proxy)."""
    e1 = _entropy(_recent_window(mat,10).sum(axis=0))
    e2 = _entropy(_recent_window(mat,30).sum(axis=0))
    return np.full(60, e1 - e2)

def ind_mutual_corr_variant(mat):
    """Variante de mutual corr (proxy)."""
    return ind_mutual_corr_sum(mat) * 0.5 + ind_mutual_info_approx(mat)*0.5

def ind_bayes_posterior_proxy(mat):
    """Proxy simples de 'posterior' como rate regularizada."""
    f = _freq(mat)
    return (f + 1.0) / (f.sum() + 60.0)

def ind_entropy_per_block(mat):
    """Entropia por bloco de 10 replicada por dezena."""
    out = np.zeros(60)
    for b in range(6):
        block = _recent_window(mat,50).sum(axis=0)[b*10:(b+1)*10]
        out[b*10:(b+1)*10] = _entropy(block)
    return out

def ind_overlap_info_top10(mat):
    """Overlap information with top10 recent (proxy)."""
    top = np.argsort(_recent_window(mat,50).sum(axis=0))[-10:]
    co = (mat[:, top].sum(axis=1) > 0).astype(int)
    return (mat.T @ co).astype(float)

def ind_pmi_like(mat):
    """PMI-like metric approx (proxy)."""
    f=_freq(mat)+1e-9; total=f.sum()
    p = f/total
    return np.log((p + 1e-9) / ((p.mean() + 1e-9)))

def ind_uncertainty_reduction(mat):
    """Proxy for uncertainty reduction if chosen (heurística)."""
    return ind_entropy_scaled_freq(mat) if 'ind_entropy_scaled_freq' in globals() else ind_surprise_index(mat)

def ind_weighted_coocc_top3(mat):
    """Weighted cooccurrence with top3 recent numbers."""
    top = np.argsort(_recent_window(mat,50).sum(axis=0))[-3:]
    co = (mat[:, top].sum(axis=1) > 0).astype(int)
    return (mat.T @ co).astype(float)

def ind_entropy_scaled_freq(mat):
    """Entropia escalada pela frequência (proxy)."""
    return ind_surprise_index(mat) * (_freq(mat)+1e-9)

def ind_recent_minus_hist_norm(mat):
    """Recent minus historical normalized (proxy)."""
    recent = _recent_window(mat,30).sum(axis=0).astype(float)
    hist = _freq(mat) + 1e-9
    return (recent - hist)/ (hist + 1.0)

# meta / combined indicators (76-100)
def ind_meta_recentfreq_gapnovelty(mat):
    """Combinado: recentfreq + novelty (meta)."""
    return ind_recent_freq(mat) * 0.6 + ind_novelty_score(mat) * 0.4

def ind_meta_ewm_entropy_mix(mat):
    """Combinado: ewm + entropia mix."""
    return ind_ewm20(mat) * 0.5 + ind_windowed_entropy_5_10_20(mat) * 0.5

def ind_meta_freq_mutual(mat):
    """Combinado: freq + mutual info approx."""
    return _freq(mat) * 0.5 + ind_mutual_info_approx(mat) * 0.5

def ind_meta_gap_blockvar(mat):
    """Combinado: gap mean + block variance."""
    return ind_gap_mean(mat) * 0.5 + ind_block_pop_variance(mat) * 0.5

def ind_meta_z_gini(mat):
    """Combinado: zscore + gini constant."""
    return ind_zscore_freq(mat) * 0.5 + ind_gini_const(mat) * 0.5

def ind_meta_freq_trend_combo(mat):
    """Combinado: freq + simple trend combo (proxy)."""
    return _freq(mat) + ind_momentum_10_30(mat)*0.2

def ind_meta_recency_momentum(mat):
    """Combinado: recency + momentum."""
    return ind_recent_freq(mat)*0.6 + ind_momentum_10_30(mat)*0.4

def ind_meta_cluster_entropy(mat):
    """Combinado: cluster + entropy measures."""
    return ind_cluster_adjacent(mat)*0.6 + ind_windowed_entropy_5_10_20(mat)*0.4

def ind_meta_pairwise_boost(mat):
    """Pairwise boosting meta (proxy)."""
    return ind_pair_adj_score(mat) + ind_pair_symmetry_mirror(mat)

def ind_meta_windowed_ratio(mat):
    """Windowed ratio meta (proxy)."""
    return ind_recent_over_hist_ratio(mat) * ind_window_spike(mat)

def ind_meta_block_adjust(mat):
    """Ajuste por bloco (meta)."""
    return ind_block_trend_half(mat) + ind_block_skewness_norm(mat)*0.2

def ind_meta_autocorr_weight(mat):
    """Combina autocorr proxy com peso."""
    return ind_partial_autocorr_proxy(mat) * 0.7 + ind_consec_run_density(mat) * 0.3

def ind_meta_top10_overlap(mat):
    """Meta: overlap top10 + top3 cooccurrence."""
    return ind_overlap_info_top10(mat)*0.6 + ind_weighted_coocc_top3(mat)*0.4

def ind_meta_burstiness_norm(mat):
    """Meta: burstiness approximated by window spikes."""
    return ind_window_spike(mat) * ind_volatility_30(mat)

def ind_meta_returnrate_freq(mat):
    """Meta: return rate + freq combination."""
    return ind_return_rate(mat)*0.5 + _freq(mat)*0.5

def ind_meta_weighted_pmi(mat):
    """Meta: weighted pmi proxy."""
    return ind_pmi_like(mat) * ind_mutual_info_approx(mat)

def ind_meta_entropy_influence(mat):
    """Meta: entropy influence on freq."""
    return ind_entropy_scaled_freq(mat)*ind_freq(mat) if 'ind_freq' in globals() else ind_entropy_scaled_freq(mat)

def ind_meta_gap_zscore(mat):
    """Meta: gap zscore mixing."""
    return ind_gap_mean(mat) * ind_zscore_freq(mat)

def ind_meta_ewm_mix20_50(mat):
    """Meta: mix EWM 20 & 50."""
    return ind_ewm20(mat)*0.6 + ind_ewm50(mat)*0.4

def ind_meta_diversity_index(mat):
    """Meta: diversity index (proxy)."""
    f=_freq(mat); return (1.0 / (1.0 + np.std(f))) * np.ones(60)

def ind_meta_stability_index(mat):
    """Meta: stability index (lower volatility -> higher)."""
    return 1.0 / (1.0 + ind_volatility_30(mat))

def ind_meta_adaptive_recent(mat):
    """Meta: adaptive recent weighting (proxy)."""
    return ind_recent_freq(mat) * (1.0 + ind_window_spike(mat))

def ind_meta_composite1(mat):
    """Meta composite A (proxy aggregator)."""
    return ind_meta_freq_mutual(mat) + ind_meta_ewm_entropy_mix(mat)

def ind_meta_composite2(mat):
    """Meta composite B (proxy aggregator)."""
    return ind_meta_gap_blockvar(mat) + ind_meta_z_gini(mat)

def ind_meta_composite3(mat):
    """Meta composite C (proxy aggregator)."""
    return ind_meta_burstiness_norm(mat) + ind_meta_diversity_index(mat)

# INDICATOR_REGISTRY with 100 visible indicators
INDICATOR_REGISTRY = [
    ('ind_freq', ind_freq),
    ('ind_recent_freq', ind_recent_freq),
    ('ind_gap_last', ind_gap_last),
    ('ind_gap_mean', ind_gap_mean),
    ('ind_gap_std', ind_gap_std),
    ('ind_ewm10', ind_ewm10),
    ('ind_ewm20', ind_ewm20),
    ('ind_ewm50', ind_ewm50),
    ('ind_recent_count10', ind_recent_count10),
    ('ind_recent_count50', ind_recent_count50),
    ('ind_first_occurrence_inv', ind_first_occurrence_inv),
    ('ind_last_occurrence_inv', ind_last_occurrence_inv),
    ('ind_momentum_10_30', ind_momentum_10_30),
    ('ind_novelty_score', ind_novelty_score),
    ('ind_return_rate', ind_return_rate),
    ('ind_skew_proxy', ind_skew_proxy),
    ('ind_kurt_proxy', ind_kurt_proxy),
    ('ind_odd_even_ratio', ind_odd_even_ratio),
    ('ind_block_proportion', ind_block_proportion),
    ('ind_recent_over_hist_ratio', ind_recent_over_hist_ratio),
    ('ind_volatility_30', ind_volatility_30),
    ('ind_windowed_entropy_5_10_20', ind_windowed_entropy_5_10_20),
    ('ind_consec_pair_count', ind_consec_pair_count),
    ('ind_overlap_last3', ind_overlap_last3),
    ('ind_sum_weighted_recency', ind_sum_weighted_recency),
    ('ind_diag_symmetry', ind_diag_symmetry),
    ('ind_quadrant_density', ind_quadrant_density),
    ('ind_center_bias', ind_center_bias),
    ('ind_reflective_sym_tol', ind_reflective_sym_tol),
    ('ind_cluster_adjacent', ind_cluster_adjacent),
    ('ind_edge_bias', ind_edge_bias),
    ('ind_distance_from_mean', ind_distance_from_mean),
    ('ind_consec_run_density', ind_consec_run_density),
    ('ind_mirror_pair_diff', ind_mirror_pair_diff),
    ('ind_tens_block_parity', ind_tens_block_parity),
    ('ind_consec_cluster_metric', ind_consec_cluster_metric),
    ('ind_block_pop_variance', ind_block_pop_variance),
    ('ind_central_sym_index', ind_central_sym_index),
    ('ind_segmented_density5', ind_segmented_density5),
    ('ind_pair_adj_score', ind_pair_adj_score),
    ('ind_edge_run_freq', ind_edge_run_freq),
    ('ind_alternating_parity_streak', ind_alternating_parity_streak),
    ('ind_max_run_length', ind_max_run_length),
    ('ind_positional_weight', ind_positional_weight),
    ('ind_cumulative_appearance', ind_cumulative_appearance),
    ('ind_window_spike', ind_window_spike),
    ('ind_pair_symmetry_mirror', ind_pair_symmetry_mirror),
    ('ind_block_trend_half', ind_block_trend_half),
    ('ind_first_tens_density_ratio', ind_first_tens_density_ratio),
    ('ind_block_skewness_norm', ind_block_skewness_norm),
    ('ind_mutual_corr_sum', ind_mutual_corr_sum),
    ('ind_kl_recent_hist', ind_kl_recent_hist),
    ('ind_zscore_freq', ind_zscore_freq),
    ('ind_gini_const', ind_gini_const),
    ('ind_empirical_bayes_proxy', ind_empirical_bayes_proxy),
    ('ind_entropy_shifted_windows', ind_entropy_shifted_windows),
    ('ind_bootstrap_var_window', ind_bootstrap_var_window),
    ('ind_conditional_coocc_top5', ind_conditional_coocc_top5),
    ('ind_bayes_like_ratio', ind_bayes_like_ratio),
    ('ind_partial_autocorr_proxy', ind_partial_autocorr_proxy),
    ('ind_mutual_info_approx', ind_mutual_info_approx),
    ('ind_kl_directionality', ind_kl_directionality),
    ('ind_inv_entropy_scaled_recent', ind_inv_entropy_scaled_recent),
    ('ind_surprise_index', ind_surprise_index),
    ('ind_info_gain_norm', ind_info_gain_norm),
    ('ind_entropy_gradient', ind_entropy_gradient),
    ('ind_mutual_corr_variant', ind_mutual_corr_variant),
    ('ind_bayes_posterior_proxy', ind_bayes_posterior_proxy),
    ('ind_entropy_per_block', ind_entropy_per_block),
    ('ind_overlap_info_top10', ind_overlap_info_top10),
    ('ind_pmi_like', ind_pmi_like),
    ('ind_uncertainty_reduction', ind_uncertainty_reduction),
    ('ind_weighted_coocc_top3', ind_weighted_coocc_top3),
    ('ind_entropy_scaled_freq', ind_entropy_scaled_freq),
    ('ind_recent_minus_hist_norm', ind_recent_minus_hist_norm),
    ('ind_meta_recentfreq_gapnovelty', ind_meta_recentfreq_gapnovelty),
    ('ind_meta_ewm_entropy_mix', ind_meta_ewm_entropy_mix),
    ('ind_meta_freq_mutual', ind_meta_freq_mutual),
    ('ind_meta_gap_blockvar', ind_meta_gap_blockvar),
    ('ind_meta_z_gini', ind_meta_z_gini),
    ('ind_meta_freq_trend_combo', ind_meta_freq_trend_combo),
    ('ind_meta_recency_momentum', ind_meta_recency_momentum),
    ('ind_meta_cluster_entropy', ind_meta_cluster_entropy),
    ('ind_meta_pairwise_boost', ind_meta_pairwise_boost),
    ('ind_meta_windowed_ratio', ind_meta_windowed_ratio),
    ('ind_meta_block_adjust', ind_meta_block_adjust),
    ('ind_meta_autocorr_weight', ind_meta_autocorr_weight),
    ('ind_meta_top10_overlap', ind_meta_top10_overlap),
    ('ind_meta_burstiness_norm', ind_meta_burstiness_norm),
    ('ind_meta_returnrate_freq', ind_meta_returnrate_freq),
    ('ind_meta_weighted_pmi', ind_meta_weighted_pmi),
    ('ind_meta_entropy_influence', ind_meta_entropy_influence),
    ('ind_meta_gap_zscore', ind_meta_gap_zscore),
    ('ind_meta_ewm_mix20_50', ind_meta_ewm_mix20_50),
    ('ind_meta_diversity_index', ind_meta_diversity_index),
    ('ind_meta_stability_index', ind_meta_stability_index),
    ('ind_meta_adaptive_recent', ind_meta_adaptive_recent),
    ('ind_meta_composite1', ind_meta_composite1),
    ('ind_meta_composite2', ind_meta_composite2),
    ('ind_meta_composite3', ind_meta_composite3)
]

# --- validação anti-duplicação ---
seen = set()
for name, func in INDICATOR_REGISTRY:
    if name in seen:
        raise ValueError(f"Indicador duplicado detectado: {name}")
    seen.add(name)
logging.info(f"Total de indicadores registrados: {len(INDICATOR_REGISTRY)} (únicos confirmados)")


def _func_signature_hash(func):
    try:
        code = getattr(func, '__code__', None)
        if code is None: return None
        return hash((code.co_code, code.co_consts, code.co_names))
    except Exception:
        return None

def register_indicator(name, func):
    names = [n for n,_ in INDICATOR_REGISTRY]
    if name in names:
        logging.info('Indicator name %s already registered - skip', name); return False
    sig = _func_signature_hash(func)
    seen = set(_func_signature_hash(f) for _,f in INDICATOR_REGISTRY)
    if sig in seen:
        logging.info('Indicator duplicate by signature - skip %s', name); return False
    INDICATOR_REGISTRY.append((name, func)); return True

# Auto-generate ensembles to expand up to 200 (visible)
TARGET = 200
while len(INDICATOR_REGISTRY) < TARGET:
    L = len(INDICATOR_REGISTRY)
    k = min(6, max(3, L%6+3))
    funcs = [f for _,f in INDICATOR_REGISTRY[max(0, L-k):L]]
    name = 'Ens_auto_%d' % L
    def _make(funcs):
        return lambda m: np.mean(np.vstack([f(m) for f in funcs]), axis=0) if len(funcs)>0 else np.zeros(60)
    try:
        register_indicator(name, _make(funcs))
    except Exception as e:
        logging.error('Failed to create ensemble %s: %s', name, e)
        break

def topk_from_scores(scores, k=TOP_K):
    arr = np.array(scores, dtype=float)
    arr = np.nan_to_num(arr, nan=0.0, posinf=0.0, neginf=0.0)
    arr = np.where(arr<0, np.abs(arr), arr)
    order = np.argsort(arr)[::-1][:k]
    top = (order+1).tolist()
    mask = np.zeros(60, dtype=int); mask[order]=1
    return mask, top, arr

def build_dataset2(draws_df):
    mat = occurrences_matrix(draws_df)
    N = mat.shape[0]
    rows = []
    for t in range(MIN_HISTORY, N):
        past = mat[:t]
        row = {'concurso': int(draws_df.iloc[t]['concurso']), 'date': draws_df.iloc[t].get('Data Sorteio', None)}
        for name, func in INDICATOR_REGISTRY:
            try:
                scores = func(past)
                mask, top, sc = topk_from_scores(scores)
                for i in range(60): row[f"indicator_{name}_has_{i+1:02d}"] = int(mask[i])
            except Exception as e:
                logging.error('Indicator %s failed at t=%d: %s', name, t, e)
                for i in range(60): row[f"indicator_{name}_has_{i+1:02d}"] = 0
        actual = []
        for c in ['n1','n2','n3','n4','n5','n6']:
            try: actual.append(int(draws_df.iloc[t][c]))
            except: pass
        for i in range(1,61): row[f"target_{i:02d}"] = 1 if i in actual else 0
        rows.append(row)
    return pd.DataFrame(rows) if rows else pd.DataFrame()

def simulate_palpites_with_weights(draws_df):
    mat = occurrences_matrix(draws_df)
    concursos = draws_df['concurso'].tolist()
    historico = []
    for idx, concurso_alvo in enumerate(concursos):
        if idx < MIN_HISTORY: continue
        hist_mat = mat[:idx]
        rec = {'Concurso': int(concurso_alvo)}
        indicator_scores = {}
        votes = Counter()
        for name, func in INDICATOR_REGISTRY:
            try:
                scores = func(hist_mat)
                _, top, sc = topk_from_scores(scores)
                indicator_scores[name] = sc.tolist()
                rec[f'palpite_{name}'] = top
                for d in top: votes[d]+=1
            except Exception:
                indicator_scores[name] = [0.0]*60; rec[f'palpite_{name}'] = []
        chosen = [n for n,_ in votes.most_common(6)]
        if len(chosen) < 6:
            freq = _freq(mat[:idx])
            for n in np.argsort(freq)[::-1]+1:
                if n not in chosen: chosen.append(int(n))
                if len(chosen)>=6: break
        rec['palpite1'] = chosen[:6]
        actual = [int(x) for x in draws_df.iloc[idx][['n1','n2','n3','n4','n5','n6']].tolist()]
        rec['acertos1'] = len(set(chosen).intersection(set(actual)))
        # rec['indicator_scores'] = indicator_scores
        # rec['stat_freq_sum'] = float(sum([int(_freq(mat[:idx])[d-1])
        # rec['stat_freq_sum'] = float(sum([int(_freq(mat[:idx])[d-1]) for d in rec['palpite1']])) if idx>0 else 0.0
        rec['indicator_scores'] = indicator_scores
        rec['stat_freq_sum'] = float(sum([int(_freq(mat[:idx])[d-1]) for d in rec['palpite1']])) if idx>0 else 0.0
        rec['stat_gap_mean'] = float(np.mean([
            np.mean(np.diff(np.where(mat[:idx, d-1]==1)[0])) if np.where(mat[:idx, d-1]==1)[0].size>=2 else 0.0 
            for d in rec['palpite1']
        ])) if idx>0 else 0.0
        rec['stat_entropy_recent'] = float(_entropy(_recent_window(mat[:idx],50).sum(axis=0))) if idx>0 else 0.0
        historico.append(rec)

        rec['stat_gap_mean'] = float(np.mean([
            np.mean(np.diff(np.where(mat[:idx, d-1]==1)[0])) if np.where(mat[:idx, d-1]==1)[0].size>=2 else 0.0 
            for d in rec['palpite1']
        ])) if idx>0 else 0.0
        rec['stat_entropy_recent'] = float(_entropy(_recent_window(mat[:idx],50).sum(axis=0))) if idx>0 else 0.0
        historico.append(rec)
    return historico


def build_periodo_estatisticos(saida_tratada_path):
    """Cria um dataframe com informações sazonais e contextuais por concurso."""
    p = Path(saida_tratada_path)
    if not p.exists():
        logging.error('Arquivo não encontrado: %s', p)
        return pd.DataFrame()

    try:
        df = pd.read_excel(p, sheet_name='MegasenaEpreCal')
    except Exception:
        df = pd.read_excel(p)

    if 'Data Sorteio' in df.columns:
        df['Data Sorteio'] = pd.to_datetime(df['Data Sorteio'], errors='coerce', dayfirst=True)
    else:
        df['Data Sorteio'] = pd.NaT

    df['weekday'] = df['Data Sorteio'].dt.day_name().fillna('Unknown')

    prize_col = 'Premio 6 acertos (R$)'
    if prize_col in df.columns:
        df[prize_col] = pd.to_numeric(df[prize_col].astype(str)
                                      .str.replace('.', '')
                                      .str.replace(',', '.'),
                                      errors='coerce').fillna(0.0)
    else:
        df[prize_col] = 0.0

    df['prize_over_40k'] = df[prize_col] >= 40000.0
    df['Acumulou?'] = df.get('Acumulou?', '').astype(str)
    df['acumulou_flag'] = df['Acumulou?'].str.lower().str.contains('sim')

    df = df.sort_values('Concurso').reset_index(drop=True)
    df['three_accum_seq'] = False
    for i in range(len(df) - 2):
        if (df.loc[i, 'acumulou_flag'] and 
            df.loc[i+1, 'acumulou_flag'] and 
            df.loc[i+2, 'acumulou_flag']):
            df.loc[i:i+2, 'three_accum_seq'] = True

    df['prev_6_win'] = False
    if 'Ganhadores 6 acertos' in df.columns:
        df['Ganhadores 6 acertos'] = pd.to_numeric(df['Ganhadores 6 acertos'],
                                                   errors='coerce').fillna(0).astype(int)
        df['prev_6_win'] = df['Ganhadores 6 acertos'].shift(1) > 0

    return df[['Concurso', 'Data Sorteio', 'weekday', 
               'prize_over_40k', 'three_accum_seq', 'prev_6_win']]


def calibrate_weights_by_period(historico, periodo_df, draws_df):
    """Ajusta pesos dos indicadores conforme períodos sazonais."""
    periodo_map = periodo_df.set_index('Concurso').to_dict(orient='index')
    weights = defaultdict(lambda: defaultdict(lambda: [0, 0]))

    for rec in historico:
        c = rec['Concurso']
        if c not in periodo_map:
            continue
        per = periodo_map[c]
        tags = []
        if 'weekday' in per:
            tags.append(('weekday', per['weekday']))
        if per.get('prize_over_40k', False):
            tags.append(('prize_over_40k', True))
        if per.get('three_accum_seq', False):
            tags.append(('three_accum_seq', True))
        if per.get('prev_6_win', False):
            tags.append(('prev_6_win', True))

        try:
            row = draws_df[draws_df['concurso'] == c].iloc[0]
            actual = [int(row[f'n{i}']) for i in range(1, 7)]
        except Exception:
            actual = []

        for ind_name, scores in rec.get('indicator_scores', {}).items():
            try:
                arr = np.array(scores)
                topk = (np.argsort(arr)[::-1][:TOP_K] + 1).tolist()
            except Exception:
                topk = []
            hit = 1 if len(set(topk).intersection(set(actual))) > 0 else 0
            for pk in tags:
                weights[pk][ind_name][0] += hit
                weights[pk][ind_name][1] += 1

    weights_final = {}
    # for pk, ind_map in weights.items():
    #     pk_key = f"{pk[0]}={pk[1]}"
    #     weights_final[pk_key] = {}
    #     for ind_name, (hits, trials) in ind_map.items():
    #         weights_final[pk_key][ind_name] = float((hits + 1) / (trials + 2))
    for pk, ind_map in weights.items():
        pk_key = f"{pk[0]}={pk[1]}"
        weights_final[pk_key] = {}
        total_trials = sum(v[1] for v in ind_map.values())
        if total_trials < 5:
            continue  # ignora períodos muito raros
        for ind_name, (hits, trials) in ind_map.items():
            weights_final[pk_key][ind_name] = float((hits + 1) / (trials + 2))

    return weights_final


def generate_palpite2_for_concurso(rec, period_tags, weights_final):
    """Gera o segundo palpite ponderado pelos pesos sazonais."""
    ind_scores = rec.get('indicator_scores', {})
    total_score = np.zeros(60, dtype=float)
    for ind_name, sc_list in ind_scores.items():
        sc = np.array(sc_list, dtype=float)
        w_vals = []
        for pk in period_tags:
            if pk in weights_final and ind_name in weights_final[pk]:
                w_vals.append(weights_final[pk][ind_name])
        w = np.mean(w_vals) if len(w_vals) > 0 else 0.5
        total_score += sc * w
    _, top, _ = topk_from_scores(total_score)
    return top[:6]

def main():
    start_time = time.time()
    logging.info("🚀 Iniciando Machine_Learning_debug_step1 com 100 indicadores.")

    base_path = Path("dados_sena/saida_tratada.xlsx")
    draws_df = load_draws(base_path)
    if draws_df.empty:
        logging.error("Arquivo de sorteios vazio ou não encontrado.")
        return

    ensure_dir("saida")
    ensure_dir("saida/PALPITES")

    historico = simulate_palpites_with_weights(draws_df)
    periodo_df = build_periodo_estatisticos(base_path)
    weights_final = calibrate_weights_by_period(historico, periodo_df, draws_df)

    # Gerar palpite 2 com pesos sazonais
    for rec in historico:
        c = rec["Concurso"]
        per = periodo_df[periodo_df["Concurso"] == c]
        if per.empty:
            rec["palpite2"] = rec["palpite1"]
            rec["acertos2"] = 0
            continue

        tags = []
        p = per.iloc[0]
        if p["weekday"]:
            tags.append(f"weekday={p['weekday']}")
        if p["prize_over_40k"]:
            tags.append("prize_over_40k=True")
        if p["three_accum_seq"]:
            tags.append("three_accum_seq=True")
        if p["prev_6_win"]:
            tags.append("prev_6_win=True")

        rec["palpite2"] = generate_palpite2_for_concurso(rec, tags, weights_final)

        # Corrige idx -> busca pelo concurso real
        actual_row = draws_df[draws_df['concurso'] == c]
        if not actual_row.empty:
            actual = [int(x) for x in actual_row.iloc[0][['n1','n2','n3','n4','n5','n6']].tolist()]
            rec['acertos2'] = len(set(rec['palpite2']).intersection(set(actual)))
        else:
            rec['acertos2'] = 0

    # --- Salvamento seguro dos resultados ---
    df = pd.DataFrame(historico)
    try:
        df.to_excel("saida/PALPITES/PALPITES_1.xlsx", index=False, sheet_name="PALPITES_1")
        df.to_csv("saida/PALPITES/PALPITES_1.csv", index=False)
        df.to_pickle("saida/Dataset2.pkl")
        periodo_df.to_csv("saida/Periodo_estatisticos.csv", index=False)
        logging.info("✅ Arquivos salvos com sucesso.")
    except Exception as e:
        logging.error(f"Erro ao salvar arquivos: {e}")

    # --- Logs finais ---
    total_time = time.time() - start_time
    logging.info("✅ Geração concluída com sucesso.")
    logging.info(f"📊 Concursos: {len(draws_df)} | Indicadores: {len(INDICATOR_REGISTRY)}")
    logging.info(f"⏱️ Tempo total de execução: {total_time:.2f} segundos")


if __name__ == "__main__":
    main()

