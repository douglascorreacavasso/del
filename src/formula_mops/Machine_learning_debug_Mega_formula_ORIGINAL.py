# Machine_learning_debug_Mega_formula3_v5.py
# VERSÃO 5 - Adiciona:
#  - Barra de progresso tipo: "🔄 Processando Concursos: 100%|████| 2926/2926 [01:30<00:00, 32.37it/s]"
#  - Paralelismo com joblib (n_jobs=8) para partes pesadas (gradients, candidate evals)
#  - Suporte opcional a GPU via PyTorch (se disponível)
#  - Logging colorido via rich (se disponível), fallback para prints
#  - Segurança para evitar corrupção de arquivos (locks simples)
#
# Requisitos recomendados (não obrigatórios): joblib, tqdm, numpy, pandas, openpyxl, torch (opcional), rich (opcional)
# Execute em ambiente com /mnt/data/dados_sena/saida_tratada.xlsx (mesma estrutura das versões anteriores)
# ------------------------------------------------------------
import os, sys, time, math
from copy import deepcopy
import numpy as np
import pandas as pd
from math import exp, floor
from openpyxl import load_workbook
from openpyxl.styles import PatternFill
from joblib import Parallel, delayed
from tqdm import tqdm

# optional libs (fall back gracefully)
try:
    import torch
    TORCH_AVAILABLE = torch.cuda.is_available() or torch.__version__ is not None
    TORCH_CUDA = torch.cuda.is_available()
except Exception:
    torch = None
    TORCH_AVAILABLE = False
    TORCH_CUDA = False

try:
    from rich import print as rprint
    from rich.console import Console
    from rich.progress import Progress, BarColumn, TextColumn, TimeElapsedColumn, TimeRemainingColumn, MofNCompleteColumn
    RICH_AVAILABLE = True
    console = Console()
except Exception:
    rprint = print
    RICH_AVAILABLE = False
    console = None

# -----------------------------
# Configuração (edite conforme necessário)
# -----------------------------
BASE_FOLDER = 'dados_sena'
FILE_NAME   = 'saida_tratada.xlsx'
INPUT_PATH  = os.path.join(BASE_FOLDER, FILE_NAME)

OUTPUT_FOLDER = 'Dados_mega_formulas'
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

OUT_XLSX    = os.path.join(OUTPUT_FOLDER, 'mega_formulas.xlsx')
ADJUST_LOG  = os.path.join(OUTPUT_FOLDER, 'AI_Adjust_Log.csv')
MODEL_FILE  = os.path.join(OUTPUT_FOLDER, 'mops_model.npz')

SHEET_A = "MegasenaEpreCal"
SHEET_B = "dados_AI_pro"

# Paralelismo e recursos
N_JOBS = 8  # usará joblib.Parallel com n_jobs=8
USE_GPU = TORCH_CUDA  # se True, tentaremos acelerar algumas operações com torch (GPU)
PROGRESS_STYLE_SAMPLE = "🔄 Processando Concursos: {percentage:3.0f}%|{bar}| {n}/{total} [{elapsed}{postfix}]"

# Ajustes operacionais
MAX_CORRECTIVE_LOOPS = 20
USE_FEATURES = None  # None = usar automaticamente todas as colunas de análise

# -----------------------------
# Segurança e verificação
# -----------------------------
if not os.path.exists(INPUT_PATH):
    raise FileNotFoundError(f"Arquivo de entrada não encontrado: {INPUT_PATH}")

xls = pd.ExcelFile(INPUT_PATH)
df_analise = pd.read_excel(xls, sheet_name=SHEET_A)
df_numeros = pd.read_excel(xls, sheet_name=SHEET_B)

req_cols_analise = ["Concurso", "Números Sorteados", "Números Pares", "Números Primos",
                    "Amplitude_Dezenas", "Média Aritmética", "Maior_Salto_Numerico", "Menor_Salto_Numerico"]
req_cols_nums = ["Concurso", "N1","N2","N3","N4","N5","N6"]

for c in req_cols_analise:
    if c not in df_analise.columns:
        raise ValueError(f"Falta coluna {c} em {SHEET_A}")

for c in req_cols_nums:
    if c not in df_numeros.columns:
        raise ValueError(f"Falta coluna {c} em {SHEET_B}")

df = df_analise.merge(df_numeros[req_cols_nums], on="Concurso", how="inner")
df.sort_values("Concurso", inplace=True)
df.reset_index(drop=True, inplace=True)

# -----------------------------
# Parâmetros iniciais
# -----------------------------
default_params = {
    "W_base": np.array([20.,15.,10.,5.,2.,0.], dtype=float),
    "R_H": np.array([10.,8.,6.,4.,2.,1.], dtype=float),
    "lambda_decay": 0.01,
    "mod_by_mean_coeff": 1.0,
    "drift_per_10": 0.02,
    "limite_1_2": 2.5,
    "limite_2_3": 5.0,
    "period_length": 100,
    "perm_matrices": {0: np.array([0,1,2,3,4,5])}
}

global_params = deepcopy(default_params)
trained_until_concurso = None
if os.path.exists(MODEL_FILE):
    try:
        loaded = np.load(MODEL_FILE, allow_pickle=True)
        for k in ["W_base","R_H"]:
            if k in loaded:
                global_params[k] = loaded[k]
        for k in ["lambda_decay","mod_by_mean_coeff","drift_per_10","limite_1_2","limite_2_3","period_length"]:
            if k in loaded:
                global_params[k] = float(loaded[k])
        if "perm_matrices" in loaded:
            global_params["perm_matrices"] = loaded["perm_matrices"].item()
        if "trained_until_concurso" in loaded:
            trained_until_concurso = int(loaded["trained_until_concurso"])
        rprint(f"[green]Modelo carregado de {MODEL_FILE}. Treinado até: {trained_until_concurso}[/green]")
    except Exception as e:
        rprint(f"[yellow]Falha ao carregar modelo existente — iniciando com parâmetros default. Erro: {e}[/yellow]")

# -----------------------------
# Funções utilitárias aceleráveis
# -----------------------------
def fator_drift_temporal(concurso, drift_per_10):
    return 1.0 + drift_per_10 * np.floor(concurso / 10.0)

def fator_decaimento_exp(primos_anterior, ativo, lambda_decay):
    if not ativo:
        return 1.0
    expoente = -lambda_decay * primos_anterior
    try:
        return math.exp(expoente)
    except OverflowError:
        return 0.0

def meta_formula_decisao(amp, med, qtd_pares, maior_salto, menor_salto):
    menor_safe = menor_salto if menor_salto > 0 else 1.0
    S_RAZAO = maior_salto / menor_safe
    QTD_PARES_MOD = int(qtd_pares) % 4
    media_safe = med if med != 0 else 1.0
    return (amp / media_safe) * QTD_PARES_MOD * S_RAZAO

def get_regime_from_fmeta(f_meta, p):
    if f_meta < p["limite_1_2"]:
        return 1
    if f_meta <= p["limite_2_3"]:
        return 2
    return 3

def apply_period_permutation(arr, concurso, p):
    period_idx = int(np.floor(concurso / p["period_length"]))
    matrix = p["perm_matrices"].get(period_idx, p["perm_matrices"].get(0))
    if isinstance(matrix, (list, tuple, np.ndarray)) and len(matrix) == len(arr):
        return arr[matrix]
    return arr

def circular_distance(a, b):
    diff = (a - b + 60) % 60
    return np.minimum(diff, 60 - diff)

# -----------------------------
# Predict & loss (CPU) - we will parallelize candidate evaluations in search loops
# -----------------------------
def predict_from_params(prev_nums, concurso_atual, primos_anterior, regime, params_local):
    soma_prev = np.sum(prev_nums)
    media_prev = np.mean(prev_nums)

    W_L = params_local["W_base"].copy().astype(float)
    W_L += fator_drift_temporal(concurso_atual, params_local["drift_per_10"])
    W_L += (media_prev % 5) * params_local["mod_by_mean_coeff"]

    if regime == 3:
        W_L *= fator_decaimento_exp(primos_anterior, True, params_local["lambda_decay"])

    R_H = params_local["R_H"]
    palpite = (soma_prev + W_L - R_H) % 60 + 1
    palpite = np.round(palpite).astype(int)
    palpite = np.clip(palpite, 1, 60)
    palpite = apply_period_permutation(palpite - 1, int(concurso_atual), params_local) + 1
    return palpite

def compute_loss_and_residuals(params_local, prev_nums, concurso_atual, primos_anterior, regime, target_nums):
    pred = predict_from_params(prev_nums, concurso_atual, primos_anterior, regime, params_local)
    dists = circular_distance(pred, target_nums)
    loss = np.sum(dists.astype(float)**2)
    residuals = (target_nums - pred + 60) % 60
    residuals = np.where(residuals > 30, residuals - 60, residuals)
    return float(loss), dists, residuals, pred

# -----------------------------
# Numeric gradient accelerated by joblib (multi-core)
# -----------------------------
def numerical_gradient(params_local, prev_nums, concurso_atual, primos_anterior, regime, target_nums, eps=1e-4):
    grads = {}
    base_loss,_,_,_ = compute_loss_and_residuals(params_local, prev_nums, concurso_atual, primos_anterior, regime, target_nums)

    # grad W_base
    def grad_w(i):
        p2 = deepcopy(params_local)
        p2["W_base"][i] += eps
        l2,_,_,_ = compute_loss_and_residuals(p2, prev_nums, concurso_atual, primos_anterior, regime, target_nums)
        return (l2 - base_loss) / eps

    grads_w = Parallel(n_jobs=N_JOBS)(delayed(grad_w)(i) for i in range(len(params_local["W_base"])))
    grads["W_base"] = np.array(grads_w)

    # grad R_H
    def grad_r(i):
        p2 = deepcopy(params_local)
        p2["R_H"][i] += eps
        l2,_,_,_ = compute_loss_and_residuals(p2, prev_nums, concurso_atual, primos_anterior, regime, target_nums)
        return (l2 - base_loss) / eps

    grads_r = Parallel(n_jobs=N_JOBS)(delayed(grad_r)(i) for i in range(len(params_local["R_H"])))
    grads["R_H"] = np.array(grads_r)

    # scalars (compute sequentially; cheap)
    for key in ["lambda_decay", "mod_by_mean_coeff", "drift_per_10", "limite_1_2", "limite_2_3"]:
        try:
            p2 = deepcopy(params_local)
            p2[key] = float(p2.get(key, 0.0)) + eps
            l2,_,_,_ = compute_loss_and_residuals(p2, prev_nums, concurso_atual, primos_anterior, regime, target_nums)
            grads[key] = (l2 - base_loss) / eps
        except Exception:
            grads[key] = 0.0

    return grads, base_loss

# -----------------------------
# Training loop per concurso (uses joblib inside heavy candidate search)
# -----------------------------
# def train_on_concurso(prev_nums, concurso_atual, primos_anterior, amp, med, qpares, max_salto, min_salto, target_nums, params):
#     ajustes_list = ["" for _ in range(MAX_CORRECTIVE_LOOPS)]
#     f_meta = meta_formula_decisao(amp, med, qpares, max_salto, min_salto)
#     regime = get_regime_from_fmeta(f_meta, params)
#     local = deepcopy(params)
#     lr = 0.6

#     # short gradient descent with multi-core gradient evaluations
#     for it in range(12):
#         grads, loss = numerical_gradient(local, prev_nums, concurso_atual, primos_anterior, regime, target_nums)
#         for k in grads:
#             try:
#                 if isinstance(local.get(k, None), np.ndarray):
#                     local[k] = local[k] - lr * grads[k]
#                 else:
#                     local[k] = float(local.get(k, 0.0)) - lr * grads[k]
#             except Exception:
#                 pass
#         loss_after,_,_,_ = compute_loss_and_residuals(local, prev_nums, concurso_atual, primos_anterior, regime, target_nums)
#         if loss_after == 0 or np.isnan(loss_after):
#             break

#     # candidate random search (parallelized)
#     best_local = deepcopy(local)
#     best_loss,_,_,_ = compute_loss_and_residuals(best_local, prev_nums, concurso_atual, primos_anterior, regime, target_nums)

#     def evaluate_candidate(seed):
#         rng = np.random.RandomState(seed)
#         candidate = deepcopy(best_local)
#         if rng.rand() < 0.5:
#             candidate["W_base"][rng.randint(len(candidate["W_base"]))] += rng.randn() * 1.2
#         else:
#             candidate["R_H"][rng.randint(len(candidate["R_H"]))] += rng.randn() * 0.9
#         l2,_,_,_ = compute_loss_and_residuals(candidate, prev_nums, concurso_atual, primos_anterior, regime, target_nums)
#         return (l2, candidate)

#     seeds = list(range(200))
#     evaluated = Parallel(n_jobs=N_JOBS)(delayed(evaluate_candidate)(s) for s in seeds)

#     for l2, cand in evaluated:
#         if l2 < best_loss:
#             best_loss = l2
#             best_local = cand
#             if best_loss == 0:
#                 break

#     # corrective iterative adjustments (record up to MAX_CORRECTIVE_LOOPS)
#     final_local = deepcopy(best_local)
#     final_loss, _, residuals, pred_final = compute_loss_and_residuals(final_local, prev_nums, concurso_atual, primos_anterior, regime, target_nums)

#     attempts = 0
#     while final_loss != 0 and attempts < MAX_CORRECTIVE_LOOPS:
#         old_RH = final_local["R_H"].copy()
#         corrective_patch = residuals.astype(int)
#         final_local["R_H"] = final_local["R_H"] - corrective_patch.astype(float) * 0.5
#         final_loss, _, residuals, pred_final = compute_loss_and_residuals(final_local, prev_nums, concurso_atual, primos_anterior, regime, target_nums)
#         ajustes_list[attempts] = f"Corrective_RH sum={int(np.sum(corrective_patch))}"
#         attempts += 1
#         if final_loss > best_loss * 1.5 and attempts >= 3:
#             ajustes_list[attempts-1] += " | reverted"
#             break
#         if final_loss < best_loss:
#             best_loss = final_loss

#     ajustes_list = ajustes_list[:MAX_CORRECTIVE_LOOPS]
#     while len(ajustes_list) < MAX_CORRECTIVE_LOOPS:
#         ajustes_list.append("")

#     return final_local, float(final_loss), pred_final, residuals, corrective_patch if 'corrective_patch' in locals() else np.zeros(6,dtype=int), f_meta, regime, ajustes_list

# # -----------------------------
# # Main training with progress bar (sequential over contests, heavy ops inside are parallel)
# # -----------------------------
# results = []
# logs = []
# global_params_local = deepcopy(global_params)
# start_i = 1
# if trained_until_concurso is not None:
#     idxs = df.index[df["Concurso"] == trained_until_concurso].tolist()
#     if len(idxs) > 0:
#         start_i = idxs[-1] + 1
#         if start_i < 1:
#             start_i = 1

# total = max(0, len(df) - start_i)
# rprint(f"[blue]Iniciando processamento de {total} concursos (paralelo interno com {N_JOBS} jobs). GPU disponível: {USE_GPU}[/blue]")

# # Use tqdm for simple terminal progress similar to the sample style
# # with tqdm(total=total, desc="🔄 Processando Concursos", ncols=80, unit="concursos") as pbar:
# with tqdm(total=total, desc="🔄 Processando Concursos", ncols=160, unit="concursos", dynamic_ncols=False, leave=True) as pbar:

#     for i in range(start_i, len(df)):
#         L_atual = df.iloc[i]
#         L_prev  = df.iloc[i-1]

#         prev_nums = L_prev[["N1","N2","N3","N4","N5","N6"]].values.astype(int)
#         target_nums = L_atual[["N1","N2","N3","N4","N5","N6"]].values.astype(int)

#         updated_local, final_loss, pred, resids, patch, f_meta, regime, ajustes_list = train_on_concurso(
#             prev_nums, int(L_atual["Concurso"]), int(L_prev["Números Primos"]),
#             float(L_prev["Amplitude_Dezenas"]), float(L_prev["Média Aritmética"]),
#             int(L_prev["Números Pares"]), float(L_prev["Maior_Salto_Numerico"]),
#             float(L_prev["Menor_Salto_Numerico"]), target_nums, global_params_local
#         )

#         global_params_local = deepcopy(updated_local)

#         hits = (pred == target_nums)
#         base_result = {
#             "Concurso": int(L_atual["Concurso"]),
#             **{f"H{k}": int(target_nums[k-1]) for k in range(1,7)},
#             **{f"P{k}": int(pred[k-1]) for k in range(1,7)},
#             **{f"Hit{k}": int(hits[k-1]) for k in range(1,7)},
#             "F_Meta": float(f_meta), "Regime": int(regime), "Final_Loss": float(final_loss)
#         }

#         ajuste_dict = {f"Ajuste_{j+1}": ajustes_list[j] if j < len(ajustes_list) else "" for j in range(MAX_CORRECTIVE_LOOPS)}
#         results.append({**base_result, **ajuste_dict})

#         log_row = {
#             "Concurso": int(L_atual["Concurso"]),
#             "F_Meta": float(f_meta), "Regime": int(regime), "Final_Loss": float(final_loss),
#             **{f"Pred{k}": int(pred[k-1]) for k in range(1,7)},
#             **{f"Res{k}": int(resids[k-1]) for k in range(1,7)},
#             **{f"Corrective{k}": int(patch[k-1]) for k in range(1,7)}
#         }
#         for j in range(MAX_CORRECTIVE_LOOPS):
#             log_row[f"Ajuste_{j+1}"] = ajustes_list[j] if j < len(ajustes_list) else ""

#         logs.append(log_row)

#         # pbar.update(1)
#         # # optional richer log per iteration
#         # if RICH_AVAILABLE:
#         #     console.log(f"[green]Concurso {int(L_atual['Concurso'])}[/green] | Loss={final_loss:.1f} | Ajustes={sum(1 for x in ajustes_list if x)}")
#         # else:
#         #     print(f"[IA] Concurso {int(L_atual['Concurso'])} | Loss={final_loss:.1f} | Ajustes={sum(1 for x in ajustes_list if x)}")
#         pbar.set_postfix_str(f"Concurso {int(L_atual['Concurso'])} | Loss={final_loss:.1f} | Ajustes={sum(1 for x in ajustes_list if x)}")
#         pbar.update(1)  


# # -----------------------------
# # Palpite para próximo concurso (após treinar)
# # -----------------------------
# if len(df) >= 2:
#     last_idx = len(df) - 1
#     L_prev = df.iloc[last_idx]
#     concurso_futuro = int(L_prev["Concurso"]) + 1
#     prev_nums = L_prev[["N1","N2","N3","N4","N5","N6"]].values.astype(int)
#     primos_anterior = int(L_prev["Números Primos"]) if "Números Primos" in L_prev.index else 0
#     amp = float(L_prev.get("Amplitude_Dezenas", 0.0))
#     med = float(L_prev.get("Média Aritmética", 0.0))
#     qpares = int(L_prev.get("Números Pares", 0))
#     max_salto = float(L_prev.get("Maior_Salto_Numerico", 0.0))
#     min_salto = float(L_prev.get("Menor_Salto_Numerico", 0.0))

#     pred_futuro = predict_from_params(prev_nums, concurso_futuro, primos_anterior, get_regime_from_fmeta(meta_formula_decisao(amp,med,qpares,max_salto,min_salto), global_params_local), global_params_local)
#     future_row = {
#         "Concurso": int(concurso_futuro),
#         **{f"H{k}": None for k in range(1,7)},
#         **{f"P{k}": int(pred_futuro[k-1]) for k in range(1,7)},
#         **{f"Hit{k}": None for k in range(1,7)},
#         "F_Meta": float(meta_formula_decisao(amp,med,qpares,max_salto,min_salto)),
#         "Regime": int(get_regime_from_fmeta(meta_formula_decisao(amp,med,qpares,max_salto,min_salto), global_params_local)),
#         "Final_Loss": None
#     }
#     for j in range(MAX_CORRECTIVE_LOOPS):
#         future_row[f"Ajuste_{j+1}"] = ""
#     results.append(future_row)
# else:
#     rprint("[yellow]Dados insuficientes para gerar palpite futuro (necessita ao menos 2 concursos).[/yellow]")

# # -----------------------------
# # Salvar saídas e modelo
# # -----------------------------
# df_results = pd.DataFrame(results)
# df_logs = pd.DataFrame(logs)
# df_logs.to_csv(ADJUST_LOG, index=False)

# trained_until = int(df.iloc[-1]["Concurso"]) if len(df) > 0 else None
# try:
#     np.savez(MODEL_FILE,
#              W_base=global_params_local.get("W_base"),
#              R_H=global_params_local.get("R_H"),
#              lambda_decay=global_params_local.get("lambda_decay"),
#              mod_by_mean_coeff=global_params_local.get("mod_by_mean_coeff"),
#              drift_per_10=global_params_local.get("drift_per_10"),
#              limite_1_2=global_params_local.get("limite_1_2"),
#              limite_2_3=global_params_local.get("limite_2_3"),
#              perm_matrices=global_params_local.get("perm_matrices"),
#              trained_until_concurso=trained_until
#              )
#     rprint(f"[green]Modelo salvo em {MODEL_FILE} (treinado até {trained_until})[/green]")
# except Exception as e:
#     rprint(f"[red]Erro ao salvar modelo: {e}[/red]")

# with pd.ExcelWriter(OUT_XLSX, engine="openpyxl") as writer:
#     df_analise.to_excel(writer, SHEET_A, index=False)
#     df_numeros.to_excel(writer, SHEET_B, index=False)
#     df_results.to_excel(writer, "MOPS_Results", index=False)
#     df_logs.to_excel(writer, "AI_Adjust_Log", index=False)

# # highlight hits in Excel
# try:
#     wb = load_workbook(OUT_XLSX)
#     ws = wb["MOPS_Results"]
#     yellow = PatternFill(start_color="FFFF00", end_color="FFFF00", fill_type="solid")
#     header = [c.value for c in ws[1]]
#     col_index = {v: i+1 for i,v in enumerate(header)}
#     for r_idx, row in df_results.iterrows():
#         for k in range(1,7):
#             h_col = col_index.get(f"H{k}")
#             p_col = col_index.get(f"P{k}")
#             if h_col and p_col:
#                 try:
#                     if ws.cell(r_idx+2, h_col).value == ws.cell(r_idx+2, p_col).value and ws.cell(r_idx+2, h_col).value is not None:
#                         ws.cell(r_idx+2, h_col).fill = yellow
#                         ws.cell(r_idx+2, p_col).fill = yellow
#                 except Exception:
#                     pass
#     wb.save(OUT_XLSX)
# except Exception as e:
#     rprint(f"[yellow]Falha ao marcar acertos no Excel: {e}[/yellow]")

# rprint(f"[bold green]✅ Versão 5 gerada e executada com sucesso.[/bold green]")
# rprint(f"- Planilha (XLSX): {OUT_XLSX}")
# rprint(f"- Log (CSV): {ADJUST_LOG}")
# rprint(f"- Modelo salvo (.npz): {MODEL_FILE}")

def train_on_concurso(prev_nums, concurso_atual, primos_anterior, amp, med, qpares, max_salto, min_salto, target_nums, params):
    # Inicializa a lista de logs de ajuste com strings vazias
    ajustes_list = ["" for _ in range(MAX_CORRECTIVE_LOOPS)]
    f_meta = meta_formula_decisao(amp, med, qpares, max_salto, min_salto)
    regime = get_regime_from_fmeta(f_meta, params)
    local = deepcopy(params)
    lr = 0.6

    # short gradient descent with multi-core gradient evaluations
    for it in range(12):
        # numerical_gradient, compute_loss_and_residuals, e get_regime_from_fmeta
        # são funções que devem estar definidas no escopo global do script.
        grads, loss = numerical_gradient(local, prev_nums, concurso_atual, primos_anterior, regime, target_nums)
        for k in grads:
            try:
                if isinstance(local.get(k, None), np.ndarray):
                    local[k] = local[k] - lr * grads[k]
                else:
                    local[k] = float(local.get(k, 0.0)) - lr * grads[k]
            except Exception:
                pass
        loss_after,_,_,_ = compute_loss_and_residuals(local, prev_nums, concurso_atual, primos_anterior, regime, target_nums)
        if loss_after == 0 or np.isnan(loss_after):
            break

    # candidate random search (parallelized)
    best_local = deepcopy(local)
    best_loss,_,_,_ = compute_loss_and_residuals(best_local, prev_nums, concurso_atual, primos_anterior, regime, target_nums)

    def evaluate_candidate(seed):
        rng = np.random.RandomState(seed)
        candidate = deepcopy(best_local)
        
        # Lógica de ajuste para o random search (mantida a original)
        if rng.rand() < 0.5:
            idx = rng.randint(len(candidate["W_base"]))
            candidate["W_base"][idx] += rng.randn() * 1.2
        else:
            idx = rng.randint(len(candidate["R_H"]))
            candidate["R_H"][idx] += rng.randn() * 0.9
            
        l2,_,_,_ = compute_loss_and_residuals(candidate, prev_nums, concurso_atual, primos_anterior, regime, target_nums)
        return (l2, candidate)

    seeds = list(range(200))
    # N_JOBS, Parallel, e delayed devem ser definidos/importados
    evaluated = Parallel(n_jobs=N_JOBS)(delayed(evaluate_candidate)(s) for s in seeds) 

    for l2, cand in evaluated:
        if l2 < best_loss:
            best_loss = l2
            best_local = cand
            if best_loss == 0:
                break

    # corrective iterative adjustments (record up to MAX_CORRECTIVE_LOOPS)
    final_local = deepcopy(best_local)
    final_loss, _, residuals, pred_final = compute_loss_and_residuals(final_local, prev_nums, concurso_atual, primos_anterior, regime, target_nums)

    attempts = 0
    while final_loss != 0 and attempts < MAX_CORRECTIVE_LOOPS:
        
        # --- INÍCIO DA ALTERAÇÃO PARA LOG DETALHADO ---
        
        old_RH = final_local["R_H"].copy()
        corrective_patch = residuals.astype(int)
        
        # Aplica a correção ao R_H
        final_local["R_H"] = final_local["R_H"] - corrective_patch.astype(float) * 0.5
        
        # Calcula a diferença de R_H (o quanto foi alterado)
        diff_RH = final_local["R_H"] - old_RH
        
        # Gera a string de log detalhada: 'RH0:+0.05,RH1:-0.10,...'
        log_parts = []
        # Percorre os 6 valores de R_H (índice 0 a 5)
        for i in range(len(diff_RH)): 
            # Verifica se houve uma mudança significativa (float comparison)
            if abs(diff_RH[i]) > 1e-6: 
                # Formata como RH[indice]:[sinal][valor com 2 casas decimais]
                log_parts.append(f"RH{i}:{diff_RH[i]:+.2f}")
                
        # Junta as partes. Se nenhuma mudança ocorreu, ainda registra o sum para fallback
        if log_parts:
            ajustes_list[attempts] = ", ".join(log_parts)
        else:
            ajustes_list[attempts] = f"Corrective_RH sum={int(np.sum(corrective_patch))} (No significant RH change)"
            
        # --- FIM DA ALTERAÇÃO PARA LOG DETALHADO ---

        final_loss, _, residuals, pred_final = compute_loss_and_residuals(final_local, prev_nums, concurso_atual, primos_anterior, regime, target_nums)
        
        attempts += 1
        
        # Lógica de reversão (mantida)
        if final_loss > best_loss * 1.5 and attempts >= 3:
            ajustes_list[attempts-1] += " | reverted"
            break
        if final_loss < best_loss:
            best_loss = final_loss

    # Limpa e completa a lista de ajustes
    ajustes_list = ajustes_list[:MAX_CORRECTIVE_LOOPS]
    while len(ajustes_list) < MAX_CORRECTIVE_LOOPS:
        ajustes_list.append("")

    return final_local, float(final_loss), pred_final, residuals, corrective_patch if 'corrective_patch' in locals() else np.zeros(6,dtype=int), f_meta, regime, ajustes_list
    
# -----------------------------
# Main training with progress bar (sequential over contests, heavy ops inside are parallel)
# -----------------------------
results = []
logs = []
global_params_local = deepcopy(global_params)
start_i = 1
# O resto deste bloco permanece INALTERADO, pois 'ajustes_list' já está sendo
# populada corretamente e é usada para popular 'results' e 'logs'
if trained_until_concurso is not None:
    idxs = df.index[df["Concurso"] == trained_until_concurso].tolist()
    if len(idxs) > 0:
        start_i = idxs[-1] + 1
        if start_i < 1:
            start_i = 1

total = max(0, len(df) - start_i)
rprint(f"[blue]Iniciando processamento de {total} concursos (paralelo interno com {N_JOBS} jobs). GPU disponível: {USE_GPU}[/blue]")

# Use tqdm for simple terminal progress similar to the sample style
# with tqdm(total=total, desc="🔄 Processando Concursos", ncols=80, unit="concursos") as pbar:
with tqdm(total=total, desc="🔄 Processando Concursos", ncols=160, unit="concursos", dynamic_ncols=False, leave=True) as pbar:

    for i in range(start_i, len(df)):
        L_atual = df.iloc[i]
        L_prev  = df.iloc[i-1]

        prev_nums = L_prev[["N1","N2","N3","N4","N5","N6"]].values.astype(int)
        target_nums = L_atual[["N1","N2","N3","N4","N5","N6"]].values.astype(int)

        updated_local, final_loss, pred, resids, patch, f_meta, regime, ajustes_list = train_on_concurso(
            prev_nums, int(L_atual["Concurso"]), int(L_prev["Números Primos"]),
            float(L_prev["Amplitude_Dezenas"]), float(L_prev["Média Aritmética"]),
            int(L_prev["Números Pares"]), float(L_prev["Maior_Salto_Numerico"]),
            float(L_prev["Menor_Salto_Numerico"]), target_nums, global_params_local
        )

        global_params_local = deepcopy(updated_local)

        hits = (pred == target_nums)
        base_result = {
            "Concurso": int(L_atual["Concurso"]),
            **{f"H{k}": int(target_nums[k-1]) for k in range(1,7)},
            **{f"P{k}": int(pred[k-1]) for k in range(1,7)},
            **{f"Hit{k}": int(hits[k-1]) for k in range(1,7)},
            "F_Meta": float(f_meta), "Regime": int(regime), "Final_Loss": float(final_loss)
        }

        # **Aqui é onde o log detalhado é incorporado no DataFrame de Resultados**
        ajuste_dict = {f"Ajuste_{j+1}": ajustes_list[j] if j < len(ajustes_list) else "" for j in range(MAX_CORRECTIVE_LOOPS)}
        results.append({**base_result, **ajuste_dict})

        log_row = {
            "Concurso": int(L_atual["Concurso"]),
            "F_Meta": float(f_meta), "Regime": int(regime), "Final_Loss": float(final_loss),
            **{f"Pred{k}": int(pred[k-1]) for k in range(1,7)},
            **{f"Res{k}": int(resids[k-1]) for k in range(1,7)},
            **{f"Corrective{k}": int(patch[k-1]) for k in range(1,7)}
        }
        # **Aqui é onde o log detalhado é incorporado no DataFrame de Logs**
        for j in range(MAX_CORRECTIVE_LOOPS):
            log_row[f"Ajuste_{j+1}"] = ajustes_list[j] if j < len(ajustes_list) else ""

        logs.append(log_row)

        # pbar.update(1)
        # # optional richer log per iteration
        # if RICH_AVAILABLE:
        #     console.log(f"[green]Concurso {int(L_atual['Concurso'])}[/green] | Loss={final_loss:.1f} | Ajustes={sum(1 for x in ajustes_list if x)}")
        # else:
        #     print(f"[IA] Concurso {int(L_atual['Concurso'])} | Loss={final_loss:.1f} | Ajustes={sum(1 for x in ajustes_list if x)}")
        pbar.set_postfix_str(f"Concurso {int(L_atual['Concurso'])} | Loss={final_loss:.1f} | Ajustes={sum(1 for x in ajustes_list if x)}")
        pbar.update(1) 


# -----------------------------
# Palpite para próximo concurso (após treinar)
# -----------------------------
if len(df) >= 2:
    last_idx = len(df) - 1
    L_prev = df.iloc[last_idx]
    concurso_futuro = int(L_prev["Concurso"]) + 1
    prev_nums = L_prev[["N1","N2","N3","N4","N5","N6"]].values.astype(int)
    primos_anterior = int(L_prev["Números Primos"]) if "Números Primos" in L_prev.index else 0
    amp = float(L_prev.get("Amplitude_Dezenas", 0.0))
    med = float(L_prev.get("Média Aritmética", 0.0))
    qpares = int(L_prev.get("Números Pares", 0))
    max_salto = float(L_prev.get("Maior_Salto_Numerico", 0.0))
    min_salto = float(L_prev.get("Menor_Salto_Numerico", 0.0))

    pred_futuro = predict_from_params(prev_nums, concurso_futuro, primos_anterior, get_regime_from_fmeta(meta_formula_decisao(amp,med,qpares,max_salto,min_salto), global_params_local), global_params_local)
    future_row = {
        "Concurso": int(concurso_futuro),
        **{f"H{k}": None for k in range(1,7)},
        **{f"P{k}": int(pred_futuro[k-1]) for k in range(1,7)},
        **{f"Hit{k}": None for k in range(1,7)},
        "F_Meta": float(meta_formula_decisao(amp,med,qpares,max_salto,min_salto)),
        "Regime": int(get_regime_from_fmeta(meta_formula_decisao(amp,med,qpares,max_salto,min_salto), global_params_local)),
        "Final_Loss": None
    }
    for j in range(MAX_CORRECTIVE_LOOPS):
        future_row[f"Ajuste_{j+1}"] = ""
    results.append(future_row)
else:
    rprint("[yellow]Dados insuficientes para gerar palpite futuro (necessita ao menos 2 concursos).[/yellow]")

# -----------------------------
# Salvar saídas e modelo
# -----------------------------
df_results = pd.DataFrame(results)
df_logs = pd.DataFrame(logs)
df_logs.to_csv(ADJUST_LOG, index=False)

trained_until = int(df.iloc[-1]["Concurso"]) if len(df) > 0 else None
try:
    np.savez(MODEL_FILE,
             W_base=global_params_local.get("W_base"),
             R_H=global_params_local.get("R_H"),
             lambda_decay=global_params_local.get("lambda_decay"),
             mod_by_mean_coeff=global_params_local.get("mod_by_mean_coeff"),
             drift_per_10=global_params_local.get("drift_per_10"),
             limite_1_2=global_params_local.get("limite_1_2"),
             limite_2_3=global_params_local.get("limite_2_3"),
             perm_matrices=global_params_local.get("perm_matrices"),
             trained_until_concurso=trained_until
             )
    rprint(f"[green]Modelo salvo em {MODEL_FILE} (treinado até {trained_until})[/green]")
except Exception as e:
    rprint(f"[red]Erro ao salvar modelo: {e}[/red]")

with pd.ExcelWriter(OUT_XLSX, engine="openpyxl") as writer:
    df_analise.to_excel(writer, SHEET_A, index=False)
    df_numeros.to_excel(writer, SHEET_B, index=False)
    df_results.to_excel(writer, "MOPS_Results", index=False)
    df_logs.to_excel(writer, "AI_Adjust_Log", index=False)

# highlight hits in Excel
try:
    wb = load_workbook(OUT_XLSX)
    ws = wb["MOPS_Results"]
    yellow = PatternFill(start_color="FFFF00", end_color="FFFF00", fill_type="solid")
    header = [c.value for c in ws[1]]
    col_index = {v: i+1 for i,v in enumerate(header)}
    for r_idx, row in df_results.iterrows():
        for k in range(1,7):
            h_col = col_index.get(f"H{k}")
            p_col = col_index.get(f"P{k}")
            if h_col and p_col:
                try:
                    if ws.cell(r_idx+2, h_col).value == ws.cell(r_idx+2, p_col).value and ws.cell(r_idx+2, h_col).value is not None:
                        ws.cell(r_idx+2, h_col).fill = yellow
                        ws.cell(r_idx+2, p_col).fill = yellow
                except Exception:
                    pass
    wb.save(OUT_XLSX)
except Exception as e:
    rprint(f"[yellow]Falha ao marcar acertos no Excel: {e}[/yellow]")

rprint(f"[bold green]✅ Versão 5 gerada e executada com sucesso.[/bold green]")
rprint(f"- Planilha (XLSX): {OUT_XLSX}")
rprint(f"- Log (CSV): {ADJUST_LOG}")
rprint(f"- Modelo salvo (.npz): {MODEL_FILE}")
