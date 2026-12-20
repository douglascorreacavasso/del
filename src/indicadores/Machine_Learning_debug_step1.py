#!/usr/bin/env python3
# Machine_Learning_debug_step1.py - Ultra optimized Step7 successor

from pathlib import Path
import pandas as pd
import numpy as np
import json, math, logging, time
from collections import Counter, defaultdict
from datetime import datetime
from sklearn.metrics import mutual_info_score
import openpyxl
from openpyxl.utils import get_column_letter
from openpyxl import load_workbook
import warnings
warnings.filterwarnings('ignore')

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s: %(message)s')
MIN_HISTORY = 6
TOP_K = 6

def sanitize_numeric(val, default=0.0):
    try:
        if val is None: return default
        v = float(val)
        if math.isnan(v) or math.isinf(v): return default
        if v < 0: return abs(v)
        return v
    except Exception:
        return default

def detect_number_columns(df):
    candidates = ['n1','n2','n3','n4','n5','n6', 'N1','N2','N3','N4','N5','N6']
    for i in range(0, len(candidates), 6):
        pattern = candidates[i:i+6]
        if all(p in df.columns for p in pattern):
            return pattern
    cand = []
    for c in df.columns:
        ser = pd.to_numeric(df[c], errors='coerce')
        if ser.notna().sum() > 0 and ((ser.between(1,60)).mean() > 0.6):
            cand.append(c)
    if len(cand) >= 6: return cand[:6]
    return []

def load_draws(path):
    path = Path(path)
    if not path.exists():
        logging.error('Input file not found: %s', path)
        return pd.DataFrame()
    if path.suffix.lower() in ('.xls','.xlsx','.xlsm'):
        xls = pd.ExcelFile(path)
        sheet = 'MegasenaEpreCal' if 'MegasenaEpreCal' in xls.sheet_names else xls.sheet_names[0]
        df = xls.parse(sheet)
    else:
        df = pd.read_csv(path)
    cols = detect_number_columns(df)
    if len(cols) < 6:
        logging.error('Could not auto-detect 6 number columns in input sheet.')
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
    draws = pd.DataFrame(rows).sort_values('concurso').reset_index(drop=True)
    return draws

def occurrences_matrix(draws_df):
    if draws_df is None or len(draws_df)==0: return np.zeros((0,60), dtype=np.int8)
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

def ensure_dir(p):
    p = Path(p)
    p.mkdir(parents=True, exist_ok=True)
    return p

def autosize_excel_columns(ws):
    for column_cells in ws.columns:
        length = max((len(str(cell.value)) if cell.value is not None else 0) for cell in column_cells)
        ws.column_dimensions[get_column_letter(column_cells[0].column)].width = min(max(length+2, 8), 60)

# --- A set of compact but vectorized indicators (we implement 30 unique and then create 30 ensembles) ---
def ind_freq(mat): return mat.sum(axis=0).astype(float)
def ind_recent_freq(mat, window=100): return mat[-window:].sum(axis=0).astype(float) if mat.shape[0]>0 else np.zeros(60)
def ind_gap_last(mat):
    N = mat.shape[0]
    if N==0: return np.full(60, N, dtype=float)
    gaps = np.full(60, N, dtype=float)
    for num in range(60):
        idxs = np.where(mat[:,num]==1)[0]
        if idxs.size>0: gaps[num] = N-1 - idxs[-1]
    return gaps
def ind_avg_gap(mat):
    out = np.full(60, np.nan)
    for num in range(60):
        idxs = np.where(mat[:,num]==1)[0]
        if idxs.size>=2: out[num] = np.diff(idxs).mean()
    return np.nan_to_num(out, nan=100.0)
def ind_std_gap(mat):
    out = np.zeros(60, dtype=float)
    for num in range(60):
        idxs = np.where(mat[:,num]==1)[0]
        if idxs.size>=2: out[num] = np.std(np.diff(idxs))
    return out
def ind_exp_decay(mat, decay=0.9):
    N = mat.shape[0]
    if N==0: return np.zeros(60)
    weights = np.array([decay**(N-1-i) for i in range(N)])
    return (weights[:,None]*mat).sum(axis=0)
def ind_ewm_score(mat, span=20):
    N = mat.shape[0]
    if N==0: return np.zeros(60)
    al = 2/(span+1)
    scores = np.zeros(60)
    for row in mat: scores = scores*(1-al) + row*al
    return scores
def ind_autocorr(mat, lag=1):
    N = mat.shape[0]; res = np.zeros(60)
    if N<=lag: return res
    for num in range(60):
        s = mat[:,num]
        if s.std()==0: res[num]=0.0
        else: res[num] = np.corrcoef(s[:-lag], s[lag:])[0,1]
    return np.nan_to_num(res)
def ind_burstiness(mat):
    out = np.zeros(60)
    for num in range(60):
        idxs = np.where(mat[:,num]==1)[0]
        if idxs.size<2: continue
        gaps = np.diff(idxs).astype(float); m=gaps.mean(); s=gaps.std(); denom=s+m if s+m!=0 else 1.0; out[num]=(s-m)/denom
    return out
def ind_entropy_recent(mat, window=100):
    if mat.shape[0]==0: return np.zeros(60)
    sub = mat[-window:] if mat.shape[0]>=window else mat
    vals = sub.sum(axis=0).astype(float); total=vals.sum() if vals.sum()>0 else 1.0; p=vals/total; ent = -np.where(p>0, p*np.log2(p), 0)
    return ent

# Structural indicators
def ind_diagonal_symmetry(mat): freq = ind_freq(mat); return 1.0/(1.0+np.abs(freq - freq[::-1]))
def ind_quadrant_density(mat):
    freq = ind_freq(mat); qidx=np.zeros(60, dtype=int)
    for i in range(60): num=i+1; r=(num-1)//10; c=(num-1)%10; q=(r//3)*2 + (c//5); qidx[i]=q
    out = np.zeros(60);
    for q in np.unique(qidx): out[qidx==q]=freq[qidx==q].sum()
    return out
def ind_center_index(mat):
    center=set([13,14,15,16,21,22,23,26,27,28,29,32,33,34,38,39,43,44,45,46,47,51,52,53])
    return np.array([1.0 if i+1 in center else 0.0 for i in range(60)])
def ind_adjacent_pairs(mat, window=50):
    recent = mat[-window:] if mat.shape[0]>=window else mat; counts = recent.sum(axis=0); out=np.zeros(60)
    for num in range(60): left = counts[num-1] if num-1>=0 else 0; right = counts[num+1] if num+1<60 else 0; out[num]=left+right
    return out
def ind_reflective_symmetry_tol(mat, tol=1): freq=ind_freq(mat); return 1.0/(1.0+np.maximum(0, np.abs(freq - freq[::-1]) - tol))
def ind_consecutive_density(mat):
    counts = np.zeros(60)
    N = mat.shape[0]
    for i in range(N): nums = np.where(mat[i]==1)[0]; consec=0;
        # compute consec per draw

    for i in range(N):
        nums = np.where(mat[i]==1)[0]
        consec = 0
        for j in range(len(nums)-1):
            if nums[j+1]-nums[j]==1: consec+=1
        for n in nums: counts[n]+=consec
    return counts

# Prob/stat indicators
def ind_mutual_info(mat):
    N = mat.shape[0]; scores = np.zeros(60)
    if N==0: return scores
    for a in range(60):
        s=0.0
        for b in range(60):
            if a==b: continue
            try: s+= mutual_info_score(mat[:,a], mat[:,b])
            except Exception: pass
        scores[a]=s
    return scores
def ind_kl_divergence(mat, recent_window=100):
    hist = mat.sum(axis=0).astype(float) + 1e-9
    recent = mat[-recent_window:].sum(axis=0).astype(float) + 1e-9 if mat.shape[0]>=1 else hist
    hist_p = hist/hist.sum(); recent_p = recent/recent.sum()
    scores = np.abs(np.log(recent_p/hist_p))
    return scores
def ind_zscore(mat):
    freq = ind_freq(mat).astype(float); m=freq.mean(); s=freq.std() if freq.std()>0 else 1.0; return np.abs((freq-m)/(s))
def ind_gini(mat):
    freq = ind_freq(mat).astype(float); arr = np.sort(freq); n=len(arr); idx=np.arange(1,n+1); gini = (np.sum((2*idx-n-1)*arr))/(n*arr.sum()+1e-9); return np.full(60, abs(gini))
def ind_burst_metric(mat): return ind_burstiness(mat)
def ind_renewal_rate(mat): freq = ind_freq(mat); return np.where(freq>0, 1.0/freq, 0.0)
def ind_cooccurrence(mat, window=50):
    recent = mat[-window:] if mat.shape[0]>=window else mat
    top_recent = recent.sum(axis=0).argsort()[-10:]
    co = (mat[:, top_recent].sum(axis=1) > 0).astype(int)
    scores = (mat.T @ co).astype(float)
    return scores

# Ensembles to reach 60 signals
INDICATOR_REGISTRY = []
INDICATOR_REGISTRY.extend([
    ('Freq', lambda m: ind_freq(m)),
    ('RecentFreq', lambda m: ind_recent_freq(m,100)),
    ('GapLast', lambda m: ind_gap_last(m)),
    ('AvgGap', lambda m: ind_avg_gap(m)),
    ('StdGap', lambda m: ind_std_gap(m)),
    ('ExpDecay95', lambda m: ind_exp_decay(m,0.95)),
    ('EWM20', lambda m: ind_ewm_score(m,20)),
    ('AutoCorr1', lambda m: ind_autocorr(m,1)),
    ('Burstiness', lambda m: ind_burstiness(m)),
    ('EntropyRecent', lambda m: ind_entropy_recent(m,100)),
    ('DiagonalSym', lambda m: ind_diagonal_symmetry(m)),
    ('QuadrantDensity', lambda m: ind_quadrant_density(m)),
    ('CenterIndex', lambda m: ind_center_index(m)),
    ('AdjacentPairs', lambda m: ind_adjacent_pairs(m,50)),
    ('ReflectiveTol', lambda m: ind_reflective_symmetry_tol(m,1)),
    ('ConsecDensity', lambda m: ind_consecutive_density(m)),
    ('MutualInfo', lambda m: ind_mutual_info(m)),
    ('KLDiv', lambda m: ind_kl_divergence(m,100)),
    ('ZScore', lambda m: ind_zscore(m)),
    ('Gini', lambda m: ind_gini(m)),
    ('BurstMetric', lambda m: ind_burst_metric(m)),
    ('Renewal', lambda m: ind_renewal_rate(m)),
    ('Cooccurrence', lambda m: ind_cooccurrence(m,50))
])
# create ensembles to fill up to 60
while len(INDICATOR_REGISTRY) < 60:
    i = len(INDICATOR_REGISTRY)
    # build simple ensemble of last few indicators
    def make_ens(sel):
        return lambda m: np.mean(np.vstack([np.array(f(m)) for f in sel]), axis=0) if len(sel)>0 else np.zeros(60)
    sel_funcs = [f for _,f in INDICATOR_REGISTRY[max(0,i-5):i]]
    INDICATOR_REGISTRY.append((f'Ensemble_{i}', make_ens(sel_funcs)))

# Dataset builder
def normalize_topk_from_scores(scores, top_k=TOP_K):
    order = np.argsort(scores)[::-1]
    top = order[:top_k] + 1
    mask = np.zeros(60, dtype=int); mask[top-1]=1
    return mask, list(top)

def build_dataset2(draws_df):
    mat = occurrences_matrix(draws_df)
    N = mat.shape[0]
    rows = []
    for t in range(MIN_HISTORY, N):
        past_mat = mat[:t]
        row = {'concurso': int(draws_df.iloc[t]['concurso']), 'date': draws_df.iloc[t].get('Data Sorteio', None)}
        for name, func in INDICATOR_REGISTRY:
            try:
                scores = func(past_mat)
                scores = np.nan_to_num(scores, nan=0.0, posinf=0.0, neginf=0.0)
                scores = np.where(scores<0, np.abs(scores), scores)
                mask, top_list = normalize_topk_from_scores(scores)
                for i in range(60): row[f'indicator_{name}_has_{i+1:02d}'] = int(mask[i])
            except Exception as e:
                logging.error('Indicator %s failed at t=%d: %s', name, t, e)
                for i in range(60): row[f'indicator_{name}_has_{i+1:02d}'] = 0
        actual = []
        for c in ['n1','n2','n3','n4','n5','n6']:
            try: actual.append(int(draws_df.iloc[t][c]))
            except: pass
        for i in range(1,61): row[f'target_{i:02d}'] = 1 if i in actual else 0
        row['meta_total_indicators'] = len(INDICATOR_REGISTRY)
        rows.append(row)
    if not rows: return pd.DataFrame()
    df2 = pd.DataFrame(rows)
    return df2

# Palpites simulation
def simulate_palpites(draws_df):
    mat = occurrences_matrix(draws_df)
    concursos = draws_df['concurso'].tolist()
    historico = []
    for idx, concurso_alvo in enumerate(concursos):
        if idx < MIN_HISTORY: continue
        hist_mat = mat[:idx]
        rec = {'Concurso': int(concurso_alvo)}
        combined_votes = Counter()
        pesos = {}
        for name, func in INDICATOR_REGISTRY:
            try:
                scores = func(hist_mat)
                scores = np.nan_to_num(scores, nan=0.0, posinf=0.0, neginf=0.0)
                scores = np.where(scores<0, np.abs(scores), scores)
                top_idx = np.argsort(scores)[::-1][:6]
                pal = (top_idx+1).tolist()
                pesos[name] = {str(i+1): float(scores[i]) for i in range(60)}
                rec[f'palpite_{name}'] = pal
                for p in pal: combined_votes[p]+=1
            except Exception as e: logging.error('Sim indicator %s failed at concurso %s: %s', name, concurso_alvo, e); pesos[name] = {str(i+1):0.0 for i in range(60)}; rec[f'palpite_{name}'] = []
        chosen = [n for n,_ in combined_votes.most_common(6)]
        if len(chosen) < 6:
            freq = ind_freq(mat[:idx])
            freq_order = (np.argsort(freq)[::-1] + 1).tolist()
            for n in freq_order:
                if n not in chosen: chosen.append(int(n))
                if len(chosen)>=6: break
        rec['palpite_combined'] = chosen[:6]
        actual = [int(x) for x in draws_df.iloc[idx][['n1','n2','n3','n4','n5','n6']].tolist()]
        rec['acertos'] = len(set(chosen).intersection(set(actual)))
        occ = defaultdict(list)
        for i,row in draws_df.iloc[:idx][['n1','n2','n3','n4','n5','n6']].iterrows():
            for v in row: occ[int(v)].append(i)
        freq_sum = sum([len(occ.get(d,[])) for d in chosen])
        gaps = [np.mean(np.diff(occ.get(d,[]))) if len(occ.get(d,[]))>=2 else 0.0 for d in chosen]
        gap_mean = float(np.mean(gaps)) if gaps else 0.0
        recent_vals = draws_df.iloc[:idx].tail(50)[['n1','n2','n3','n4','n5','n6']].values.flatten().tolist()
        recent_vals = [int(x) for x in recent_vals if not pd.isna(x)]
        freqr = Counter(recent_vals); total = sum(freqr.values()) if freqr else 1
        entropy = -sum((freqr.get(v,0)/total)*math.log2(freqr.get(v,0)/total) if freqr.get(v,0)>0 else 0 for v in freqr)
        rec['stat_freq_sum'] = float(freq_sum); rec['stat_gap_mean'] = float(gap_mean); rec['stat_entropy_recent'] = float(entropy)
        rec['pesos'] = pesos
        historico.append(rec)
    return historico

# Periodo builder
def build_periodo_estatisticos(saida_tratada_path):
    p = Path(saida_tratada_path)
    if not p.exists(): logging.error('saida_tratada not found at %s', p); return pd.DataFrame()
    try: df = pd.read_excel(p, sheet_name='MegasenaEpreCal')
    except Exception: df = pd.read_excel(p)
    if 'Data Sorteio' in df.columns: df['Data Sorteio'] = pd.to_datetime(df['Data Sorteio'], errors='coerce', dayfirst=True)
    else: df['Data Sorteio'] = pd.NaT
    df['weekday'] = df['Data Sorteio'].dt.day_name().fillna('Unknown')
    prize_col = 'Premio 6 acertos (R$)'
    if prize_col in df.columns: df[prize_col] = pd.to_numeric(df[prize_col].astype(str).str.replace('.','').str.replace(',','.'), errors='coerce').fillna(0.0)
    else: df[prize_col] = 0.0
    df['prize_over_40k'] = df[prize_col] >= 40000.0
    df['Acumulou?'] = df.get('Acumulou?', '').astype(str)
    df['acumulou_flag'] = df['Acumulou?'].str.lower().str.contains('sim')
    df = df.sort_values('Concurso').reset_index(drop=True)
    df['three_accum_seq'] = False
    for i in range(len(df)-2):
        if df.loc[i,'acumulou_flag'] and df.loc[i+1,'acumulou_flag'] and df.loc[i+2,'acumulou_flag']:
            df.loc[i,'three_accum_seq']=True; df.loc[i+1,'three_accum_seq']=True; df.loc[i+2,'three_accum_seq']=True
    df['prev_6_win'] = False
    if 'Ganhadores 6 acertos' in df.columns:
        df['Ganhadores 6 acertos'] = pd.to_numeric(df['Ganhadores 6 acertos'], errors='coerce').fillna(0).astype(int)
        df['prev_6_win'] = df['Ganhadores 6 acertos'].shift(1) > 0
    return df[['Concurso','Data Sorteio','weekday','prize_over_40k','three_accum_seq','prev_6_win']]

# Excel save helpers
def save_palpites_excel(historico, pal_dir):
    pal_dir = ensure_dir(pal_dir)
    pal_file = pal_dir / 'PALPITES_1.xlsx'
    pal_pesos_file = pal_dir / 'PALPITES_PESOS_1.xlsx'
    rows = []; pesos_rows = []
    for rec in historico:
        row = {'Concurso': rec['Concurso']}
        comb = rec.get('palpite_combined', [])
        for i in range(6): row[f'n{i+1}'] = int(comb[i]) if i < len(comb) else 0
        row['acertos'] = int(rec.get('acertos',0))
        row['stat_freq_sum'] = sanitize_numeric(rec.get('stat_freq_sum',0.0))
        row['stat_gap_mean'] = sanitize_numeric(rec.get('stat_gap_mean',0.0))
        row['stat_entropy_recent'] = sanitize_numeric(rec.get('stat_entropy_recent',0.0))
        rows.append(row)
        peso_entry = {'Concurso': rec['Concurso']}
        for name in rec.get('pesos', {}): peso_entry[name] = json.dumps(rec['pesos'][name], ensure_ascii=False)
        pesos_rows.append(peso_entry)
    df_pal = pd.DataFrame(rows); df_pesos = pd.DataFrame(pesos_rows)
    df_pal = df_pal.replace([np.inf, -np.inf], 0).fillna(0); df_pesos = df_pesos.fillna('')
    with pd.ExcelWriter(pal_file, engine='openpyxl') as writer: df_pal.to_excel(writer, sheet_name='PALPITES_1', index=False)
    with pd.ExcelWriter(pal_pesos_file, engine='openpyxl') as writer: df_pesos.to_excel(writer, sheet_name='PALPITES_PESOS_1', index=False)
    wb = load_workbook(pal_file); ws = wb['PALPITES_1']; autosize_excel_columns(ws); wb.save(pal_file)
    wb2 = load_workbook(pal_pesos_file); ws2 = wb2['PALPITES_PESOS_1']; autosize_excel_columns(ws2); wb2.save(pal_pesos_file)
    return pal_file, pal_pesos_file

# Main runner
def run(input_path='dados_sena/saida_tratada.xlsx', outdir='./saida'):
    start_time = time.time()
    outdir = ensure_dir(outdir)
    pal_dir = ensure_dir(Path(outdir) / 'PALPITES')
    draws = load_draws(input_path)
    if draws.empty: logging.error('No valid draws loaded. Aborting.'); return 1
    logging.info('Loaded %d draws.', len(draws))
    mat = occurrences_matrix(draws)
    t0 = time.time(); logging.info('Building Dataset2...')
    df2 = build_dataset2(draws)
    df2 = df2.replace([np.inf, -np.inf], 0).fillna(0)
    pkl_path = Path(outdir) / 'Dataset2.pkl'; df2.to_pickle(pkl_path)
    logging.info('Saved Dataset2.pkl at %s (rows=%d, cols=%d).', pkl_path, df2.shape[0], df2.shape[1])
    t1 = time.time(); logging.info('Dataset2 build time: %.2f s', t1 - t0)
    logging.info('Simulating historical palpites...')
    historico = simulate_palpites(draws)
    pal_file, pal_pesos_file = save_palpites_excel(historico, pal_dir)
    logging.info('Saved palpites Excel at %s and pesos at %s', pal_file, pal_pesos_file)
    periodo_df = build_periodo_estatisticos(input_path)
    periodo_file = Path(outdir) / 'Periodo_estatisticos.csv'; periodo_df.to_csv(periodo_file, index=False)
    logging.info('Saved Periodo_estatisticos at %s (rows=%d).', periodo_file, periodo_df.shape[0])
    sim_json = Path(outdir) / 'PALPITES_SIMULACAO.json'
    with open(sim_json, 'w', encoding='utf-8') as f: json.dump(historico, f, ensure_ascii=False, indent=2)
    logging.info('Saved simulation JSON at %s', sim_json)
    total_time = time.time() - start_time; logging.info('ALL DONE. Total time: %.2f s', total_time)
    return 0

if __name__ == '__main__':
    import sys
    inp = sys.argv[1] if len(sys.argv)>1 else 'dados_sena/saida_tratada.xlsx'
    out = sys.argv[2] if len(sys.argv)>2 else './saida'
    code = run(inp, out)
    sys.exit(int(code) if isinstance(code, int) else 0)