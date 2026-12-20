"""
Machine_learning_debug_Mega_formula_3_Regra13_Palpites.py
Versão inicial do Módulo 3 — Regra13 (Geração de palpites por período + IA)

Requisitos: pandas, numpy, scikit-learn, openpyxl
Instalação (pip): pip install pandas numpy scikit-learn openpyxl

O script assume que as pastas e arquivos já gerados pelos módulos 0,1,2 existem em Dados_mega_formulas:
 - mega_formulas.xlsx (aba MOPS_Results com colunas P1..P6 e H1..H6 / ou P1..P6 são palpites gerados)
 - mega_periodos_detectados_v2.xlsx (aba Resumo_Periodos com estatísticas por period_id)
 - Valores_P_Concurso&Datas.xlsx (abas Visual e ML)

Saída: Dados_mega_formulas/mega_palpites_regra13.xlsx  (abas Palpites_Periodo, Palpites_AI, Resumo_Acertos, Dataset_IA)
Também salva modelo simples em Dados_mega_formulas/regra13_model.npz e log CSV Regra13_Log.csv

Observação: esta é uma primeira implementação funcional, projetada para ser legível e extender depois.
"""

import os, sys, math
from copy import deepcopy
import numpy as np
import pandas as pd
# from sklearn.ensemble import RandomForestClassifier
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.model_selection import train_test_split
from openpyxl import load_workbook, Workbook
from openpyxl.styles import PatternFill

OUTPUT_FOLDER = 'Dados_mega_formulas'
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

MEGA_XLSX = os.path.join(OUTPUT_FOLDER, 'mega_formulas.xlsx')
PERIOD_XLSX = os.path.join(OUTPUT_FOLDER, 'mega_periodos_detectados_v2.xlsx')
VALORES_XLSX = os.path.join(OUTPUT_FOLDER, 'Valores_P_Concurso&Datas.xlsx')
OUT_XLSX = os.path.join(OUTPUT_FOLDER, 'mega_palpites_regra13.xlsx')
MODEL_FILE = os.path.join(OUTPUT_FOLDER, 'regra13_model.npz')
LOG_CSV = os.path.join(OUTPUT_FOLDER, 'Regra13_Log.csv')

# -----------------------------
# Helpers
# -----------------------------

def safe_read_excel(path, sheet_name=None):
    if not os.path.exists(path):
        print(f"[WARN] Arquivo não existe: {path}")
        return None
    try:
        return pd.read_excel(path, sheet_name=sheet_name, engine='openpyxl')
    except Exception as e:
        print(f"[ERROR] Falha ao ler {path}: {e}")
        try:
            return pd.read_excel(path, sheet_name=sheet_name)
        except Exception as e2:
            print(f"[ERROR] Fallback falhou: {e2}")
            return None
            

def ensure_columns(df, cols):
    for c in cols:
        if c not in df.columns:
            df[c] = np.nan
    return df

# Minimal reimplementation of predict_from_params from módulo 0 (light)
def predict_from_params(prev_nums, concurso_atual, primos_anterior, regime, params_local):
    soma_prev = np.sum(prev_nums)
    media_prev = np.mean(prev_nums)

    W_L = params_local['W_base'].copy().astype(float)
    W_L = W_L + (media_prev % 5) * params_local.get('mod_by_mean_coeff', 1.0)
    if regime == 3:
        W_L = W_L * (1.0 - params_local.get('lambda_decay', 0.01) * primos_anterior)

    R_H = params_local['R_H']
    palpite = (soma_prev + W_L - R_H) % 60 + 1
    palpite = np.round(palpite).astype(int)
    palpite = np.clip(palpite, 1, 60)
    return palpite

# -----------------------------
# Load and merge data
# -----------------------------

def load_and_merge():
    print('[1/5] Lendo arquivos...')
    df_mega = safe_read_excel(MEGA_XLSX, sheet_name='MOPS_Results')
    df_periods = safe_read_excel(PERIOD_XLSX, sheet_name='Resumo_Periodos')
    df_valores_ml = safe_read_excel(VALORES_XLSX, sheet_name='ML')
    df_valores_visual = safe_read_excel(VALORES_XLSX, sheet_name='Visual')

    if df_valores_ml is None and df_valores_visual is None:
        df_val_aux = None
    else:
        df_val_aux = df_valores_ml if df_valores_ml is not None else df_valores_visual

    if df_mega is None:
        raise FileNotFoundError(f'{MEGA_XLSX} não encontrado ou aba MOPS_Results ausente')
    if df_periods is None:
        raise FileNotFoundError(f'{PERIOD_XLSX} não encontrado ou aba Resumo_Periodos ausente')

    # Normalize column names
    df_mega.columns = [str(c).strip() for c in df_mega.columns]
    df_periods.columns = [str(c).strip() for c in df_periods.columns]
    if df_val_aux is not None:
        df_val_aux.columns = [str(c).strip() for c in df_val_aux.columns]

    # Ensure expected columns
    # In MOPS_Results we expect Concurso and H1..H6 (history numbers) and maybe P1..P6 (prior palpite)
    df_mega = ensure_columns(df_mega, ['Concurso','H1','H2','H3','H4','H5','H6'])
    # If N1..N6 exist instead of H1..H6, try to map
    for i in range(1,7):
        if pd.isna(df_mega[f'H{i}']).all():
            for alt in [f'N{i}', f'H{i}']:
                if alt in df_mega.columns:
                    df_mega[f'H{i}'] = df_mega[alt]

    # Merge period id into mega
    if 'period_id' in df_periods.columns:
        # period_stats likely keyed by period_id
        period_stats = df_periods.copy()
        # keep only stats we will use
        keep = [c for c in period_stats.columns if c not in ['index']]
        period_stats = period_stats[keep]
        period_stats.rename(columns={period_stats.columns[0]:'period_id'}, inplace=True)
        # We'll merge using 'period_id' present in df_mega if exists
        if 'period_id' in df_mega.columns:
            df_full = pd.merge(df_mega, period_stats, on='period_id', how='left')
        else:
            # try to map period by Concurso using df_periods which may contain Concurso column
            if 'Concurso' in period_stats.columns:
                df_full = pd.merge(df_mega, period_stats, on='Concurso', how='left')
            else:
                df_full = df_mega.copy()
    else:
        df_full = df_mega.copy()

    # Merge valores auxiliary (economic) if available
    if df_val_aux is not None and 'Concurso' in df_val_aux.columns:
        df_full = pd.merge(df_full, df_val_aux, on='Concurso', how='left', suffixes=('','_valaux'))

    # Enforce types
    df_full['Concurso'] = pd.to_numeric(df_full['Concurso'], errors='coerce').astype('Int64')
    for c in ['H1','H2','H3','H4','H5','H6']:
        if c in df_full.columns:
            df_full[c] = pd.to_numeric(df_full[c], errors='coerce').astype('Int64')

    df_full.sort_values('Concurso', inplace=True)
    df_full.reset_index(drop=True, inplace=True)
    print('[1/5] Dados carregados e mesclados. Linhas:', len(df_full))

    # --- Normalizar nomes de colunas sorteadas ---
    expected_h_cols = [f'H{i}' for i in range(1, 7)]
    alt_names = [f'N{i}' for i in range(1, 7)] + [f'n{i}' for i in range(1, 7)] + [f'num{i}' for i in range(1, 7)]

    # Detectar se há colunas equivalentes
    for i in range(1, 7):
        if f'H{i}' not in df_full.columns:
            # procura nome alternativo
            for alt in [f'N{i}', f'n{i}', f'num{i}', f'Resultado_{i}', f'Res{i}']:
                if alt in df_full.columns:
                    df_full[f'H{i}'] = df_full[alt]
                    break
            else:
                # se não achou nada, cria coluna vazia
                df_full[f'H{i}'] = np.nan

    # Converte para inteiros seguros (0 onde NA)
    for c in expected_h_cols:
        df_full[c] = pd.to_numeric(df_full[c], errors='coerce').fillna(0).astype(int)

    print(f"[DEBUG] Normalização concluída — colunas H1..H6: {df_full[expected_h_cols].head(3)}")

    return df_full, df_periods



def safe_int_from_row(row, col, default=0):
    """
    Retorna int seguro a partir de uma Series row:
    - trata pd.NA / np.nan
    - tenta converter para inteiro; senão retorna `default`
    """
    val = row.get(col, default)
    try:
        # pd.isna cuida de pd.NA, np.nan, None
        if pd.isna(val):
            return int(default)
        return int(val)
    except Exception:
        return int(default)


def parse_rh_adjustments(adj_str):
    """
    Converte uma string tipo 'RH0:+8.50, RH1:-2.00, RH2:+1.50' em array np.array([8.5, -2.0, 1.5, 0, 0, 0])
    """
    base = np.zeros(6, dtype=float)
    if not isinstance(adj_str, str) or not adj_str.strip():
        return base
    parts = adj_str.replace('RH', '').split(',')
    for p in parts:
        try:
            k, v = p.strip().split(':')
            idx = int(k)
            val = float(v)
            if 0 <= idx < 6:
                base[idx] = val
        except Exception:
            continue
    return base


# -----------------------------
# Generate Palpite_1 applying period weights
# -----------------------------

# def generate_palpite_period(df_full, df_periods, max_adjust_attempts=5):
#     print('[2/5] Gerando Palpite_1 (ajustes por período)')
#     # Default params (should mirror módulo 0 defaults)
#     default_params = {
#         'W_base': np.array([20.,15.,10.,5.,2.,0.], dtype=float),
#         'R_H': np.array([10.,8.,6.,4.,2.,1.], dtype=float),
#         'lambda_decay': 0.01,
#         'mod_by_mean_coeff': 1.0
#     }

#     rows = []
#     log_rows = []

#     # Build quick lookup for period weights: for each period_id find F_Meta_mean, Mag_Corr_mean etc.
#     period_lookup = {}
#     if 'period_id' in df_periods.columns:
#         for _, r in df_periods.iterrows():
#             #print(f"[DEBUG] df_periods columns: {list(df_periods.columns)}; sample period_id head: {df_periods.get('period_id', pd.Series([])).head()}")
#             pid = r.get('period_id')
#             if pd.isna(pid):
#                 continue
#             period_lookup[int(pid)] = r.to_dict()

#     for idx, row in df_full.iterrows():
#         concurso = int(row['Concurso'])
#         prev_nums = []
#         try:
#             # prev_nums = np.array([int(row.get(f'H{i}', np.nan)) for i in range(1,7)])
#             prev_nums = np.array([ safe_int_from_row(row, f'H{i}', 0) for i in range(1,7) ], dtype=int)
#         except Exception:
#             # fallback: try reading from N1..N6
#             prev_nums = np.array([int(row.get(f'N{i}', 0)) for i in range(1,7)])

#         # Determine period stats for this row (if available)
#         pid = None
#         if 'period_id' in row.index:
#             pid = row.get('period_id')
#         # fallback: try mapping using df_periods if it contains Concurso
#         if (pd.isna(pid) or pid is None) and 'Concurso' in df_periods.columns:
#             match = df_periods[df_periods['Concurso'] == concurso]
#             if not match.empty:
#                 pid = int(match.iloc[0]['period_id']) if 'period_id' in match.columns else None

#         # Start with default params and adjust with period-level multipliers
#         # params_local = deepcopy(default_params)
#         if 'last_params' not in globals():
#             last_params = deepcopy(default_params)
#         # params_local = deepcopy(last_params)
#         # last_params = deepcopy(params_local)

#         ajuste_aplicado = 0
#         ajuste_details = ''
#                 # --- Preferir parâmetros do Módulo 0 (Ajuste_1..Ajuste_7) ---
#         params_local = deepcopy(default_params)
#         ajustes = []
#         for aj_col in [f'Ajuste_{i}' for i in range(1,8)]:
#             if aj_col in row and isinstance(row[aj_col], str) and len(str(row[aj_col]).strip()) > 0:
#                 ajustes.append(parse_rh_adjustments(row[aj_col]))

#         if ajustes:
#             # Combina (média ponderada decrescente) para gerar vetor de RH
#             weights = np.linspace(1.0, 0.3, len(ajustes))  # peso decrescente para ajustes tardios
#             stack = np.vstack(ajustes)
#             rh_combined = np.average(stack, axis=0, weights=weights[:len(stack)])
#             params_local['R_H'] = rh_combined

#         # Também ajustar W_base conforme F_Meta e Regime
#         if 'F_Meta' in row:
#             fmeta = float(str(row['F_Meta']).replace(',', '.') or 0)
#             scale = 1.0 + (fmeta / (abs(fmeta) + 100.0))
#             params_local['W_base'] = params_local['W_base'] * scale

#         if 'Regime' in row:
#             regime_val = int(row['Regime'])
#             if regime_val == 3:
#                 params_local['W_base'] *= 0.95

#         # --- Correção adicional por período detectado ---
#         pid = row.get('period_id', None)
#         if pid is not None and pid in df_periods['period_id'].values:
#             pinfo = df_periods[df_periods['period_id'] == pid].iloc[0]
#             mag = float(pinfo.get('Mag_Corr_mean', 0) or 0)
#             fmeta = float(pinfo.get('F_Meta_mean', 0) or 0)
#             # normalização estável
#             sf_w = 1.0 + (mag / (abs(mag) + 50.0))
#             sf_r = 1.0 - (fmeta / (abs(fmeta) + 10.0))
#             params_local['W_base'] *= sf_w
#             params_local['R_H'] *= sf_r




#         # If we have period info, adjust W_base and R_H by simple heuristic using Mag_Corr_mean / F_Meta_mean
#         if pid is not None and int(pid) in period_lookup:
#             pinfo = period_lookup[int(pid)]
#             # heuristics: stronger Mag_Corr_mean -> amplify W_base; larger F_Meta_mean -> increase lambda_decay
#             mag = float(pinfo.get('Mag_Corr_mean', 0) or 0)
#             fmeta = float(pinfo.get('F_Meta_mean', 0) or 0)
#             # scale factors (tuned conservatively)
#             # sf_w = 1.0 + (mag / (mag + 1000.0))
#             # sf_r = 1.0 - (fmeta / (fmeta + 100.0))
#             # 🔧 Normalização aprimorada dos pesos — evita saturação e ruído
#             sf_w = 1.0 + (mag / (abs(mag) + 50.0))
#             sf_r = 1.0 - (fmeta / (abs(fmeta) + 10.0))

#             params_local['W_base'] = params_local['W_base'] * sf_w
#             params_local['R_H'] = params_local['R_H'] * sf_r
#             params_local['lambda_decay'] = params_local.get('lambda_decay',0.01) * (1.0 + fmeta/200.0)
#             ajuste_aplicado = 1
#             ajuste_details = f'pid={pid} sf_w={sf_w:.3f} sf_r={sf_r:.3f} fmeta={fmeta:.2f} mag={mag:.2f}'

#         # Generate initial palpite
#         # palpite = predict_from_params(prev_nums, concurso, int(row.get('Números Primos', 0) or 0), int(row.get('Regime', 1) or 1), params_local)
#         primos_val = safe_int_from_row(row, 'Números Primos', 0)
#         regime_val = safe_int_from_row(row, 'Regime', 1)
#         palpite = predict_from_params(prev_nums, concurso, int(primos_val), int(regime_val), params_local)

#         # Evaluate against actual numbers if available (H1..H6) and attempt corrective loops up to max_adjust_attempts
#         # actual = np.array([int(row.get(f'H{i}', 0) or 0) for i in range(1,7)])
#         actual = np.array([ safe_int_from_row(row, f'H{i}', 0) for i in range(1,7) ], dtype=int)

#         hits = (palpite == actual)
#         attempts = 0
#         best_palpite = palpite.copy()
#         best_hits = hits.sum()

#         while attempts < max_adjust_attempts and best_hits < 6 and actual.sum() > 0:
#             # apply small corrective tweak to R_H based on residuals
#             residual = actual - palpite
#             # simple corrective: shift R_H by residual scaled
#             tweak = (residual.astype(float) * 0.2)
#             params_local['R_H'] = params_local['R_H'] - tweak
#             palpite2 = predict_from_params(prev_nums, concurso, int(row.get('Números Primos', 0) or 0), int(row.get('Regime', 1) or 1), params_local)
#             hits2 = (palpite2 == actual).sum()
#             if hits2 > best_hits:
#                 best_hits = hits2
#                 best_palpite = palpite2.copy()
#             attempts += 1

#         # Record results (keep first palpite as Palpite_1_reference and store adjustments separately)
#         record = {
#             'Concurso': concurso,
#             **{f'H{i}': int(actual[i-1]) for i in range(1,7)},
#             **{f'Palpite1_P{i}': int(palpite[i-1]) for i in range(1,7)},
#             'Palpite1_BestHits': int(best_hits),
#             'Ajuste_Aplicado': int(ajuste_aplicado),
#             'Tentativas_Ajuste': int(attempts),
#             'Ajustes_Detalhe': ajuste_details
#         }
#         rows.append(record)
#         log_rows.append({'Concurso':concurso,'Ajuste_Aplicado':ajuste_aplicado,'Tentativas':attempts,'BestHits':best_hits,'Detail':ajuste_details})

#     df_palpite1 = pd.DataFrame(rows)
#     df_log = pd.DataFrame(log_rows)
#     df_palpite1.sort_values('Concurso', inplace=True)
#     print('[2/5] Palpite_1 gerados para', len(df_palpite1), 'concursos')
#     return df_palpite1, df_log

def generate_palpite_period(df_full, df_periods, max_adjust_attempts=2):
    print('[2/5] Gerando Palpite_1 (ajustes por período)')

    # Default params (should mirror módulo 0 defaults)
    default_params = {
        'W_base': np.array([20.,15.,10.,5.,2.,0.], dtype=float),
        'R_H': np.array([10.,8.,6.,4.,2.,1.], dtype=float),
        'lambda_decay': 0.01,
        'mod_by_mean_coeff': 1.0
    }

    rows = []
    log_rows = []

    # Build lookup for period weights
    period_lookup = {}
    if 'period_id' in df_periods.columns:
        for _, r in df_periods.iterrows():
            pid = r.get('period_id')
            if pd.isna(pid):
                continue
            period_lookup[int(pid)] = r.to_dict()

    for idx, row in df_full.iterrows():
        concurso = int(row['Concurso'])
        prev_nums = np.array([safe_int_from_row(row, f'H{i}', 0) for i in range(1,7)], dtype=int)

        # # Determine period id
        # pid = row.get('period_id', None)
        # if (pd.isna(pid) or pid is None) and 'Concurso' in df_periods.columns:
        #     match = df_periods[df_periods['Concurso'] == concurso]
        #     if not match.empty:
        #         pid = int(match.iloc[0]['period_id']) if 'period_id' in match.columns else None

        # # Initialize local params
        # params_local = deepcopy(default_params)

        # # --- NOVO BLOCO: aplicar pesos vindos diretamente do módulo 2 (ou módulo 0) ---
        # # Se o DataFrame de períodos tem colunas W0..W5 / R0..R5, aplicar médias do período
        # peso_cols_W = [c for c in df_periods.columns if c.startswith('W')]
        # peso_cols_R = [c for c in df_periods.columns if c.startswith('R')]

        # if pid is not None and pid in df_periods['period_id'].values:
        #     pinfo = df_periods[df_periods['period_id'] == pid].iloc[0]
        #     if peso_cols_W and all(c in pinfo for c in peso_cols_W):
        #         params_local['W_base'] = np.array([float(pinfo[c]) for c in peso_cols_W])
        #     if peso_cols_R and all(c in pinfo for c in peso_cols_R):
        #         params_local['R_H'] = np.array([float(pinfo[c]) for c in peso_cols_R])



        # ajuste_aplicado = 0
        # ajuste_details = ''

        # # --- Aplicar ajustes do Módulo 0 ---
        # ajustes = []
        # for aj_col in [f'Ajuste_{i}' for i in range(1,8)]:
        #     if aj_col in row and isinstance(row[aj_col], str) and len(str(row[aj_col]).strip()) > 0:
        #         ajustes.append(parse_rh_adjustments(row[aj_col]))
        # if ajustes:
        #     weights = np.linspace(1.0, 0.3, len(ajustes))
        #     stack = np.vstack(ajustes)
        #     rh_combined = np.average(stack, axis=0, weights=weights[:len(stack)])
        #     params_local['R_H'] = rh_combined

        # # Ajuste W_base conforme F_Meta e Regime
        # if 'F_Meta' in row:
        #     fmeta = float(str(row['F_Meta']).replace(',', '.') or 0)
        #     params_local['W_base'] *= 1.0 + (fmeta / (abs(fmeta) + 100.0))
        # if 'Regime' in row:
        #     regime_val = safe_int_from_row(row, 'Regime', 1)
        #     if regime_val == 3:
        #         params_local['W_base'] *= 0.95

        # # --- Correção adicional por período detectado (aplicada uma vez) ---
        # if pid is not None and pid in df_periods['period_id'].values:
        #     pinfo = df_periods[df_periods['period_id'] == pid].iloc[0]
        #     mag = float(pinfo.get('Mag_Corr_mean', 0) or 0)
        #     fmeta = float(pinfo.get('F_Meta_mean', 0) or 0)
        #     sf_w = 1.0 + (mag / (abs(mag) + 50.0))
        #     sf_r = 1.0 - (fmeta / (abs(fmeta) + 10.0))
        #     params_local['W_base'] *= sf_w
        #     params_local['R_H'] *= sf_r

        # # Generate initial palpite
        # primos_val = safe_int_from_row(row, 'Números Primos', 0)
        # regime_val = safe_int_from_row(row, 'Regime', 1)
        # palpite = predict_from_params(prev_nums, concurso, int(primos_val), int(regime_val), params_local)

        # # Avaliar hits e aplicar loop corretivo (opcional)
        # actual = np.array([safe_int_from_row(row, f'H{i}', 0) for i in range(1,7)], dtype=int)
        # hits = (palpite == actual)
        # attempts = 0
        # best_palpite = palpite.copy()
        # best_hits = hits.sum()

                # Determine period id
        pid = row.get('period_id', None)
        if (pd.isna(pid) or pid is None) and 'Concurso' in df_periods.columns:
            match = df_periods[df_periods['Concurso'] == concurso]
            if not match.empty:
                pid = int(match.iloc[0]['period_id']) if 'period_id' in match.columns else None

        # Initialize local params
        params_local = deepcopy(default_params)
        ajuste_aplicado = 0
        ajuste_details = ''

        # --- [1] Aplicar pesos específicos do concurso (vindos do Módulo 0) ---
        # Se o df_full tem colunas W0..W5 / R0..R5, usa diretamente esses pesos
        if all(f"W{i}" in row.index for i in range(6)) and all(f"R{i}" in row.index for i in range(6)):
            try:
                params_local['W_base'] = np.array([float(row[f"W{i}"]) for i in range(6)], dtype=float)
                params_local['R_H']   = np.array([float(row[f"R{i}"]) for i in range(6)], dtype=float)
                ajuste_details += "[M0]"
            except Exception:
                pass

        # --- [2] Aplicar pesos médios do período (vindos do Módulo 2) ---
        peso_cols_W = [c for c in df_periods.columns if c.startswith('W')]
        peso_cols_R = [c for c in df_periods.columns if c.startswith('R')]
        if pid is not None and pid in df_periods['period_id'].values:
            pinfo = df_periods[df_periods['period_id'] == pid].iloc[0]
            if peso_cols_W and all(c in pinfo for c in peso_cols_W):
                try:
                    params_local['W_base'] = np.array([float(pinfo[c]) for c in peso_cols_W])
                    ajuste_details += "[M2W]"
                except Exception:
                    pass
            if peso_cols_R and all(c in pinfo for c in peso_cols_R):
                try:
                    params_local['R_H'] = np.array([float(pinfo[c]) for c in peso_cols_R])
                    ajuste_details += "[M2R]"
                except Exception:
                    pass

        # --- [3] Aplicar ajustes textuais do Módulo 0 (Ajuste_1..Ajuste_7) ---
        ajustes = []
        for aj_col in [f"Ajuste_{i}" for i in range(1, 8)]:
            if aj_col in row and isinstance(row[aj_col], str) and len(str(row[aj_col]).strip()) > 0:
                ajustes.append(parse_rh_adjustments(row[aj_col]))
        if ajustes:
            weights = np.linspace(1.0, 0.3, len(ajustes))
            stack = np.vstack(ajustes)
            rh_combined = np.average(stack, axis=0, weights=weights[:len(stack)])
            params_local['R_H'] = rh_combined
            ajuste_details += "[Adj]"

        # --- [4] Ajustes finos por F_Meta e Regime ---
        if 'F_Meta' in row:
            try:
                fmeta = float(str(row['F_Meta']).replace(',', '.') or 0)
                params_local['W_base'] *= 1.0 + (fmeta / (abs(fmeta) + 100.0))
            except Exception:
                pass
        if 'Regime' in row:
            regime_val = safe_int_from_row(row, 'Regime', 1)
            if regime_val == 3:
                params_local['W_base'] *= 0.95

        # --- [5] Correção adicional com estatísticas de período ---
        if pid is not None and pid in df_periods['period_id'].values:
            pinfo = df_periods[df_periods['period_id'] == pid].iloc[0]
            mag = float(pinfo.get('Mag_Corr_mean', 0) or 0)
            fmeta = float(pinfo.get('F_Meta_mean', 0) or 0)
            sf_w = 1.0 + (mag / (abs(mag) + 50.0))
            sf_r = 1.0 - (fmeta / (abs(fmeta) + 10.0))
            params_local['W_base'] *= sf_w
            params_local['R_H'] *= sf_r
            ajuste_details += f"[Stat pid={pid}]"

        # --- [6] Geração do palpite final ---
        primos_val = safe_int_from_row(row, 'Números Primos', 0)
        regime_val = safe_int_from_row(row, 'Regime', 1)
        palpite = predict_from_params(prev_nums, concurso, int(primos_val), int(regime_val), params_local)

        # Avaliar hits e aplicar loop corretivo (opcional)
        actual = np.array([safe_int_from_row(row, f'H{i}', 0) for i in range(1,7)], dtype=int)
        hits = (palpite == actual)
        attempts = 0
        best_palpite = palpite.copy()
        best_hits = hits.sum()



        while attempts < max_adjust_attempts and best_hits < 6 and actual.sum() > 0:
            residual = actual - palpite
            tweak = residual.astype(float) * 0.05  # suavizar
            params_local['R_H'] = params_local['R_H'] - tweak
            palpite2 = predict_from_params(prev_nums, concurso, int(primos_val), int(regime_val), params_local)
            hits2 = (palpite2 == actual).sum()
            if hits2 > best_hits:
                best_hits = hits2
                best_palpite = palpite2.copy()
            attempts += 1

        # Registrar resultados
        record = {
            'Concurso': concurso,
            **{f'H{i}': int(actual[i-1]) for i in range(1,7)},
            **{f'Palpite1_P{i}': int(palpite[i-1]) for i in range(1,7)},
            'Palpite1_BestHits': int(best_hits),
            'Ajuste_Aplicado': int(ajuste_aplicado),
            'Tentativas_Ajuste': int(attempts),
            'Ajustes_Detalhe': ajuste_details
        }
        rows.append(record)
        log_rows.append({'Concurso': concurso, 'Ajuste_Aplicado': ajuste_aplicado, 'Tentativas': attempts, 'BestHits': best_hits, 'Detail': ajuste_details})

    df_palpite1 = pd.DataFrame(rows)
    df_log = pd.DataFrame(log_rows)
    df_palpite1.sort_values('Concurso', inplace=True)
    print('[2/5] Palpite_1 gerados para', len(df_palpite1), 'concursos')
    return df_palpite1, df_log


# -----------------------------
# Build dataset e treinar IA para Palpite_2
# -----------------------------

def build_dataset_and_train(df_full, df_palpite1, df_periods):
    # --- Validação opcional de colunas ---
    
    for c in ['H1','H2','H3','H4','H5','H6']:
        if c not in df_full.columns:
            print(f"[WARN] Coluna ausente no dataset de treino: {c}")

    print('[3/5] Construindo dataset para IA (palpite2)')
    # Merge palpite1 and period stats into training set
    df = pd.merge(df_full, df_palpite1, on='Concurso', how='left')
    # ---------- PATCH 1: garantir que o próximo concurso tenha features válidas ----------
    # O último concurso (próximo) costuma ficar com H1..H6 vazios — vamos preencher com os números do último real
    if df['H1'].isna().any() or (df['H1'] == 0).any():
        try:
            last_real = df[df['H1'] > 0].iloc[-1]
            next_mask = df['H1'].isna() | (df['H1'] == 0)
            for i in range(1, 7):
                df.loc[next_mask, f'H{i}'] = int(last_real[f'H{i}'])
            print(f"[INFO] Features do próximo concurso preenchidas com base no concurso {int(last_real['Concurso'])}.")
        except Exception as e:
            print("[WARN] Falha ao preencher features do próximo concurso:", e)

    df = pd.merge(df, df_periods, on='period_id', how='left') if 'period_id' in df_full.columns and 'period_id' in df_periods.columns else df

    # --- Ajuste de colunas duplicadas H1..H6 (vindas de df_full e df_palpite1) ---
    rename_map = {}
    for i in range(1, 7):
        for suffix in ['_x', '_y']:
            old = f'H{i}{suffix}'
            if old in df.columns:
                rename_map[old] = f'H{i}'
    if rename_map:
        df.rename(columns=rename_map, inplace=True)

    # 🔧 Remover colunas duplicadas pós-merge
    df = df.loc[:, ~df.columns.duplicated()]


    # Garantir que colunas H1..H6 existam após merge
    for i in range(1, 7):
        if f'H{i}' not in df.columns:
            print(f"[WARN] Criando coluna ausente H{i} como 0 após merge")
            df[f'H{i}'] = 0


    # features candidate: previous numbers (H1..H6), period stats like F_Meta_mean, Mag_Corr_mean, Regime_Mode
    feature_cols = []
    for i in range(1,7):
        if f'H{i}' in df.columns:
            feature_cols.append(f'H{i}')
    for c in ['F_Meta_mean','Mag_Corr_mean','Mag_Corr_std','Regime_Mode']:
        if c in df.columns:
            feature_cols.append(c)

    # drop rows where actual numbers absent
    target_cols = [f'H{i}' for i in range(1,7)]
    df_train = df.dropna(subset=target_cols)
    # df_train_shifted[target_cols] = df_train[target_cols].shift(-1)
    # df_train_shifted.dropna(subset=target_cols, inplace=True)
    # df_train = df_train_shifted
    df_train_shifted = df_train.copy()
    df_train_shifted[target_cols] = df_train[target_cols].shift(-1)
    df_train_shifted.dropna(subset=target_cols, inplace=True)
    df_train = df_train_shifted
    
    print("DEBUG SHAPES:", [(f'H{i}', df_train[f'H{i}'].shape) for i in range(1,7)])

    # Prepare X and y for each position k: predict number at position k using features
    models = {}
    preds_all = {}

    for k in range(1,7):
        y = df_train[f'H{k}'].astype(int)
        X = df_train[feature_cols].fillna(0)
        # if len(X) < 50:
        #     # too few samples -> fallback: predict using simple mode
        #     from collections import Counter
        #     mode_val = int(y.mode().iloc[0]) if not y.mode().empty else 1
        #     models[f'mode_{k}'] = mode_val
        #     preds_all[k] = np.array([mode_val]*len(df))
        #     continue
        if len(X) < 30:
            print(f"[WARN] Poucos dados para treinar posição {k} (n={len(X)}). Usando fallback inteligente.")
            # Preferir usar Palpite1 como fallback, se existir
            if f'Palpite1_P{k}' in df.columns:
                preds_all[k] = df[f'Palpite1_P{k}'].fillna(method='ffill').astype(int).to_numpy()
                models[f'mode_{k}'] = 'palpite1_fallback'
            else:
                # fallback pelo valor mais frequente, mas evitar 1 repetitivo
                mode_val = int(y.mode().iloc[0]) if not y.mode().empty else np.random.randint(1, 61)
                preds_all[k] = np.random.choice(range(1,61), size=len(df))  # adiciona diversidade
                models[f'mode_{k}'] = f'mode_random_{mode_val}'
            continue

        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
        # clf = RandomForestClassifier(n_estimators=200, random_state=42)
        clf = GradientBoostingRegressor(n_estimators=400, learning_rate=0.05, max_depth=3, random_state=42)

        clf.fit(X_train, y_train)
        models[f'model_{k}'] = clf
        # predict for all rows
        X_all = df[feature_cols].fillna(0)
        preds_all[k] = clf.predict(X_all)

    # assemble palpite2 dataframe
    # pal2_rows = []
    # for idx, r in df.iterrows():
    #     concurso = int(r['Concurso'])
    #     pred_nums = [int(preds_all[k][idx]) if isinstance(preds_all[k], np.ndarray) else int(models.get(f'mode_{k}',1)) for k in range(1,7)]
    #     pal2_rows.append({'Concurso':concurso, **{f'Palpite2_P{i}':pred_nums[i-1] for i in range(1,7)}})

        # ---------- PATCH 3: normalizar predições ----------
    for k in range(1,7):
        if k in preds_all:
            arr = np.array(preds_all[k], dtype=float)
            arr = np.round(arr).astype(int)
            arr = np.clip(arr, 1, 60)
            preds_all[k] = arr

    pal2_rows = []
    # Garante indexação consistente
    df_reset = df.reset_index(drop=True)

    for i, r in df_reset.iterrows():
        concurso = int(r['Concurso'])
        pred_nums = []
        for k in range(1, 7):
            preds = preds_all.get(k)
            if isinstance(preds, np.ndarray) and i < len(preds):
                try:
                    pred_val = int(preds[i])
                except Exception:
                    pred_val = int(models.get(f'mode_{k}', 1))
            else:
                pred_val = int(models.get(f'mode_{k}', 1))
            pred_nums.append(pred_val)

        pal2_rows.append({'Concurso': concurso, **{f'Palpite2_P{n+1}': pred_nums[n] for n in range(6)}})

    # 🔧 Suavização residual — corrige desvios médios de predição
    residual_means = {}
    # obter índices das linhas usadas para treino
    train_idx = df_train.index.tolist()

    for k in range(1, 7):
        # segurança: se preds_all não tem a chave k, pule
        preds = preds_all.get(k)
        if preds is None or len(preds) == 0:
            residual_means[k] = 0.0
            continue

        # extrai as predições correspondentes às linhas de treino (pode ser não-consecutivo)
        try:
            # preds foi calculado para todo df (mesmo índice)
            pred_for_train = np.array([preds[i] for i in train_idx if i < len(preds)])
            real_for_train = df_train[f'H{k}'].values[:len(pred_for_train)]
            if len(pred_for_train) == 0 or len(real_for_train) == 0:
                residual_means[k] = 0.0
            else:
                residual_means[k] = float(np.mean(real_for_train - pred_for_train))
        except Exception:
            residual_means[k] = 0.0

    # Aplica compensação média (suavizada) aos palpites gerados (pal2_rows)
    for row in pal2_rows:
        for k in range(1, 7):
            try:
                old = int(row.get(f'Palpite2_P{k}', 0) or 0)
                corr = residual_means.get(k, 0.0)
                newv = int(np.round(old + corr))
                # clip para [1,60]
                newv = max(1, min(60, newv))
                row[f'Palpite2_P{k}'] = newv
            except Exception:
                # fallback: manter valor
                row[f'Palpite2_P{k}'] = int(row.get(f'Palpite2_P{k}', 1) or 1)


    df_palpite2 = pd.DataFrame(pal2_rows)
    print('[3/5] Palpite_2 gerados (IA)')
    # save models to npz placeholder
    # Note: sklearn models are not np.save friendly; we will save basic metadata and rely on retraining next run
    np.savez(MODEL_FILE, feature_cols=np.array(feature_cols, dtype=object))
    return df_palpite2, models

# -----------------------------
# Write Excel with color formatting
# -----------------------------

def write_output_excel(df_palpite1, df_palpite2, df_full):
    print('[4/5] Salvando Excel de resultados...')
    wb = Workbook()
    ws1 = wb.active
    ws1.title = 'Palpites_Periodo'

    # write headers
    df_palpite1.to_excel(OUT_XLSX, sheet_name='Palpites_Periodo', index=False)
    with pd.ExcelWriter(OUT_XLSX, engine='openpyxl', mode='a', if_sheet_exists='replace') as writer:
        df_palpite2.to_excel(writer, sheet_name='Palpites_AI', index=False)
        # resumo de acertos (compare palpite1/palpite2 com H1..H6)
        # build Resumo_Acertos
        resumo = []
        merged = pd.merge(df_palpite1, df_palpite2, on='Concurso', how='outer')
        merged = pd.merge(merged, df_full[['Concurso','H1','H2','H3','H4','H5','H6']], on='Concurso', how='left')
        for _, r in merged.iterrows():
            actual = [int(r.get(f'H{i}',0) or 0) for i in range(1,7)]
            p1 = [int(r.get(f'Palpite1_P{i}',0) or 0) for i in range(1,7)]
            p2 = [int(r.get(f'Palpite2_P{i}',0) or 0) for i in range(1,7)]
            hits1 = sum([1 for a,b in zip(actual,p1) if a==b])
            hits2 = sum([1 for a,b in zip(actual,p2) if a==b])
            resumo.append({'Concurso':int(r['Concurso']),'Hits_P1':hits1,'Hits_P2':hits2})
        df_resumo = pd.DataFrame(resumo)
        df_resumo.to_excel(writer, sheet_name='Resumo_Acertos', index=False)

    # Apply coloring: load workbook and color cells
    wb = load_workbook(OUT_XLSX)
    ws1 = wb['Palpites_Periodo']
    ws2 = wb['Palpites_AI']
    # yellow fill for actual numbers, green for correct guesses
    yellow = PatternFill(start_color='FFFF00', end_color='FFFF00', fill_type='solid')
    green = PatternFill(start_color='C6EFCE', end_color='C6EFCE', fill_type='solid')

    # Color in Palpites_Periodo: for each row, highlight H1..H6 (actual) yellow and Palpite1_P* green if matches
    header = [c.value for c in ws1[1]]
    col_idx = {v:i+1 for i,v in enumerate(header)}
    for row in range(2, ws1.max_row+1):
        try:
            for i in range(1,7):
                hcol = col_idx.get(f'H{i}')
                pcol = col_idx.get(f'Palpite1_P{i}')
                if hcol:
                    ws1.cell(row=row, column=hcol).fill = yellow
                if hcol and pcol:
                    if ws1.cell(row=row, column=hcol).value == ws1.cell(row=row, column=pcol).value:
                        ws1.cell(row=row, column=pcol).fill = green
        except Exception:
            continue

    # Color Palpites_AI similarly
    header2 = [c.value for c in ws2[1]]
    col_idx2 = {v:i+1 for i,v in enumerate(header2)}
    for row in range(2, ws2.max_row+1):
        try:
            # find actual row by Concurso in df_full
            concurso = ws2.cell(row=row, column=col_idx2['Concurso']).value
            act_row = df_full[df_full['Concurso']==concurso]
            if act_row.empty:
                continue
            for i in range(1,7):
                pcol = col_idx2.get(f'Palpite2_P{i}')
                actual_val = int(act_row.iloc[0].get(f'H{i}',0) or 0)
                if pcol and ws2.cell(row=row, column=pcol).value == actual_val:
                    ws2.cell(row=row, column=pcol).fill = green
        except Exception:
            continue

    wb.save(OUT_XLSX)
    print('[4/5] Excel salvo em', OUT_XLSX)

# -----------------------------
# Main
# -----------------------------

def main():
    df_full, df_periods = load_and_merge()
    #print(f"[DEBUG] df_periods columns: {list(df_periods.columns)}; sample period_id head: {df_periods.get('period_id', pd.Series([])).head()}")
    df_palpite1, df_log = generate_palpite_period(df_full, df_periods)
    df_palpite2, models = build_dataset_and_train(df_full, df_palpite1, df_periods)
    write_output_excel(df_palpite1, df_palpite2, df_full)
    # save log
    try:
        df_log.to_csv(LOG_CSV, index=False)
        print('[5/5] Log salvo em', LOG_CSV)
    except Exception as e:
        print('Falha ao salvar log:', e)

if __name__ == '__main__':
    main()
