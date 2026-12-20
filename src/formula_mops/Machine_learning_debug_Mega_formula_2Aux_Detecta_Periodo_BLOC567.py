# # ===============================================
# # BLOCO 5 - Predição Rápida de Regimes Mega-Sena
# # ===============================================
# import pandas as pd
# import numpy as np
# from sklearn.cluster import DBSCAN
# import joblib
# import os

# # -----------------------------
# # 1. Carregar dados históricos
# # -----------------------------
# print("🔹 Carregando arquivos...")
# df_sign = pd.read_csv("Dados_mega_formulas/ingest_block_01/df_signatures.csv")
# df_states = pd.read_csv("Dados_mega_formulas/ingest_block_01/df_states.csv")

# print(f" - df_signatures.csv: {df_sign.shape} linhas")
# print(f" - df_states.csv: {df_states.shape} linhas")

# # ------------------------------------------
# # 2. Garantir alinhamento entre os concursos
# # ------------------------------------------
# df_sign = df_sign.sort_values("concurso").reset_index(drop=True)
# df_states = df_states.sort_values("concurso").reset_index(drop=True)

# assert len(df_sign) == len(df_states) == 2927, "❌ Bases não estão alinhadas!"

# # -------------------------------------------------
# # 3. Recriar o modelo DBSCAN com parâmetros salvos
# # -------------------------------------------------
# print("🔹 Recriando modelo DBSCAN...")

# # Carrega o dicionário salvo
# model_dict = joblib.load("Dados_mega_formulas/ingest_block_01/dbscan_model.pkl")

# # Reconstrói um modelo DBSCAN real
# dbscan = DBSCAN(eps=model_dict['eps'], min_samples=model_dict['minpts'])
# print(f" - EPS={model_dict['eps']}, MinPts={model_dict['minpts']}")

# # -------------------------------------------------
# # 4. Preparar dados numéricos para clusterização
# # -------------------------------------------------
# features = [col for col in df_states.columns if col.startswith("w_base_") or col.startswith("r_h_")]
# X = df_states[features].values

# # Ajusta e obtém labels de cluster
# dbscan.fit(X)
# df_states["cluster_id"] = dbscan.labels_

# # -------------------------------------------------
# # 5. Calcular médias por cluster (assinatura média)
# # -------------------------------------------------
# cluster_means = df_states.groupby("cluster_id")[features].mean().round(6)
# print(f"🧩 Clusters identificados: {len(cluster_means)}")

# # -------------------------------------------------
# # 6. Estimar transição de clusters (simplificada)
# # -------------------------------------------------
# # Captura sequência de clusters ao longo do tempo
# cluster_sequence = df_states["cluster_id"].values

# # Matriz de transição: probabilidade de ir de A → B
# unique_clusters = sorted(set(cluster_sequence))
# transition_matrix = pd.DataFrame(0, index=unique_clusters, columns=unique_clusters)

# for i in range(len(cluster_sequence) - 1):
#     a, b = cluster_sequence[i], cluster_sequence[i + 1]
#     transition_matrix.loc[a, b] += 1

# transition_matrix = transition_matrix.div(transition_matrix.sum(axis=1), axis=0).fillna(0)

# # -------------------------------------------------
# # 7. Prever próximo cluster provável
# # -------------------------------------------------
# ultimo_cluster = cluster_sequence[-1]
# probs = transition_matrix.loc[ultimo_cluster]

# if probs.sum() == 0:
#     print("⚠️ Nenhuma transição registrada para o último cluster — usando fallback.")
#     proximo_cluster = cluster_means.index[0]
# else:
#     proximo_cluster = probs.idxmax()

# print(f"\n📊 Último cluster observado: {ultimo_cluster}")
# print(f"🔮 Próximo cluster mais provável: {proximo_cluster}")

# # -------------------------------------------------
# # 8. Gerar previsão de pesos médios esperados
# # -------------------------------------------------
# pred_mean = cluster_means.loc[proximo_cluster]
# print("\n🧠 Pesos médios esperados (W e R):")
# print(pred_mean)

# # -------------------------------------------------
# # 9. Salvar previsão rápida
# # -------------------------------------------------
# out = pd.DataFrame(pred_mean).T
# out["predicted_cluster"] = proximo_cluster
# out["source_cluster"] = ultimo_cluster
# out.to_csv("Dados_mega_formulas/ingest_block_01/prediction_preview.csv", index=False)

# print("\n✅ Predição rápida concluída!")
# print("Arquivo salvo em: ingest_block_01/prediction_preview.csv")































# """
# BLOCO 5 - TESTE 2
# Usa df_signatures_compact.csv (contendo cluster_id_dbscan_best,
# cluster_id_hdbscan_best, cluster_id_kmeans_best) + df_states.csv
# para:
#  - construir matrizes de transição (Markov) para cada método
#  - prever o próximo cluster por método
#  - gerar predição por consenso
#  - calcular pesos médios esperados (com df_states)
# Saídas:
#  - ingest_block_01/prediction_preview_test2.csv
#  - ingest_block_01/transition_matrices_test2.pkl (opcional)
# """

# import pandas as pd
# import numpy as np
# from pathlib import Path
# import pickle

# BASE = Path("Dados_mega_formulas/ingest_block_01")
# OUT = BASE
# # filenames
# SIG_COMPACT = BASE / "df_signatures_compact.csv"
# DF_STATES = BASE / "df_states.csv"

# def load():
#     df_sig = pd.read_csv(SIG_COMPACT)
#     df_states = pd.read_csv(DF_STATES)
#     # ensure chronological order: by 'concurso' or 'f_meta' if present
#     if "concurso" in df_sig.columns:
#         df_sig = df_sig.sort_values("concurso").reset_index(drop=True)
#     elif "f_meta" in df_sig.columns:
#         df_sig = df_sig.sort_values("f_meta").reset_index(drop=True)
#     if "concurso" in df_states.columns:
#         df_states = df_states.sort_values("concurso").reset_index(drop=True)
#     return df_sig, df_states

# def build_transition(sequence):
#     # sequence: array-like of cluster labels (int or str); preserve order
#     unique = list(pd.unique(sequence))
#     # map to indices
#     idx = {u:i for i,u in enumerate(unique)}
#     M = np.zeros((len(unique), len(unique)), dtype=float)
#     for a,b in zip(sequence[:-1], sequence[1:]):
#         M[idx[a], idx[b]] += 1
#     # normalize rows to probabilities
#     row_sums = M.sum(axis=1, keepdims=True)
#     with np.errstate(invalid='ignore', divide='ignore'):
#         P = np.divide(M, row_sums, where=row_sums!=0)
#     # wrap into DataFrame for readability
#     P_df = pd.DataFrame(P, index=unique, columns=unique)
#     return P_df

# def predict_next_from_matrix(P_df, last_label):
#     # if last_label not in P_df index, fallback to most frequent (mode)
#     if last_label not in P_df.index:
#         return P_df.columns[P_df.sum(axis=0).argmax()]
#     row = P_df.loc[last_label]
#     if row.sum()==0:
#         # no observed transitions -> fallback to most common (mode)
#         return P_df.columns[P_df.sum(axis=0).argmax()]
#     return row.idxmax()

# def main():
#     df_sig, df_states = load()

#     # columns with cluster ids (names assumed present)
#     c_db = "cluster_id_dbscan_best"
#     c_hdb = "cluster_id_hdbscan_best"
#     c_km = "cluster_id_kmeans_best"

#     for c in (c_db, c_hdb, c_km):
#         if c not in df_sig.columns:
#             raise KeyError(f"Coluna esperada não encontrada em df_signatures_compact: {c}")

#     # sequences
#     seq_db = df_sig[c_db].fillna(-999).astype(object).values
#     seq_hdb = df_sig[c_hdb].fillna(-999).astype(object).values
#     seq_km = df_sig[c_km].fillna(-999).astype(object).values

#     # build transition matrices
#     P_db = build_transition(seq_db)
#     P_hdb = build_transition(seq_hdb)
#     P_km = build_transition(seq_km)

#     # save matrices (optional)
#     with open(OUT / "transition_matrices_test2.pkl", "wb") as f:
#         pickle.dump({"dbscan":P_db, "hdbscan":P_hdb, "kmeans":P_km}, f)

#     # last observed labels (most recent concurso)
#     last_db = seq_db[-1]
#     last_hdb = seq_hdb[-1]
#     last_km = seq_km[-1]

#     pred_db = predict_next_from_matrix(P_db, last_db)
#     pred_hdb = predict_next_from_matrix(P_hdb, last_hdb)
#     pred_km = predict_next_from_matrix(P_km, last_km)

#     # consensus rule:
#     # - majority vote among the three predictions
#     # - if tie, prefer hdbscan -> kmeans -> dbscan (tiebreaker order)
#     preds = [pred_db, pred_hdb, pred_km]
#     counts = pd.Series(preds).value_counts()
#     if counts.iloc[0] >= 2:
#         consensus = counts.index[0]
#     else:
#         # tie: pick hdbscan prediction if present, else kmeans, else dbscan
#         consensus = pred_hdb if pred_hdb is not None else (pred_km if pred_km is not None else pred_db)

#     # compute weights mean for each predicted cluster using df_states
#     # map df_states rows to cluster ids -> need to join df_states with df_sig on 'concurso'
#     if "concurso" in df_sig.columns and "concurso" in df_states.columns:
#         merged = pd.merge(df_sig[["concurso", c_db, c_hdb, c_km]], df_states, on="concurso", how="left", suffixes=("","_st"))
#     else:
#         # fallback: assume same order
#         merged = pd.concat([df_sig[[c_db, c_hdb, c_km]].reset_index(drop=True), df_states.reset_index(drop=True)], axis=1)

#     # features for weights
#     weight_cols = [c for c in df_states.columns if c.startswith("w_base_") or c.startswith("r_h_")]
#     # compute mean vectors by cluster label for each method
#     means_db = merged.groupby(c_db)[weight_cols].mean()
#     means_hdb = merged.groupby(c_hdb)[weight_cols].mean()
#     means_km = merged.groupby(c_km)[weight_cols].mean()

#     # get mean vectors for predicted clusters (handle missing)
#     pred_mean_db = means_db.loc[pred_db] if pred_db in means_db.index else pd.Series({col:np.nan for col in weight_cols})
#     pred_mean_hdb = means_hdb.loc[pred_hdb] if pred_hdb in means_hdb.index else pd.Series({col:np.nan for col in weight_cols})
#     pred_mean_km = means_km.loc[pred_km] if pred_km in means_km.index else pd.Series({col:np.nan for col in weight_cols})
#     pred_mean_consensus = means_db.loc[consensus] if consensus in means_db.index else (
#                            means_hdb.loc[consensus] if consensus in means_hdb.index else (
#                            means_km.loc[consensus] if consensus in means_km.index else pd.Series({col:np.nan for col in weight_cols})))

#     # build output DataFrame
#     out = pd.DataFrame([pred_mean_db, pred_mean_hdb, pred_mean_km, pred_mean_consensus],
#                        index=["pred_db", "pred_hdb", "pred_km", "pred_consensus"])
#     out["pred_by_db"] = pred_db
#     out["pred_by_hdb"] = pred_hdb
#     out["pred_by_km"] = pred_km
#     out["consensus"] = consensus

#     # save
#     out_file = OUT / "prediction_preview_test2.csv"
#     out.to_csv(out_file)
#     print("✅ Teste 2 concluído.")
#     print(" - last labels:", {"db":last_db, "hdb":last_hdb, "km":last_km})
#     print(" - preds:", {"db":pred_db, "hdb":pred_hdb, "km":pred_km, "consensus":consensus})
#     print(" - saved:", out_file)

# if __name__ == "__main__":
#     main()
















# """
# BLOCO 5 - COMPLETO
# Funcionalidades:
#  - Carrega df_signatures_compact.csv + df_states.csv + mega_historico_completo.xlsx
#  - Compara pesos processados (df_states) vs originais (mega_historico_completo W_base_* / R_H_*)
#  - Constrói matrizes de transição para os 3 métodos (dbscan/hdbscan/kmeans)
#  - Prevê próximo cluster por método e consenso
#  - Calcula pesos médios esperados para a predição
#  - Opcional: recalcula clusters (DBSCAN/HDBSCAN/KMeans) sobre PCA+StandardScaler antes de prever
#  - Salva relatórios:
#     - prediction_full_consensus.csv
#     - weights_discrepancy_report.csv
#     - optional: recalculated_clusters.csv
# """

# import pandas as pd
# import numpy as np
# from pathlib import Path
# import pickle
# from sklearn.preprocessing import StandardScaler
# from sklearn.decomposition import PCA
# from sklearn.cluster import DBSCAN, KMeans
# # HDBSCAN is optional; if not installed, comment the import and the HDBSCAN part
# try:
#     import hdbscan
#     HDBSCAN_AVAILABLE = True
# except Exception:
#     HDBSCAN_AVAILABLE = False

# BASE = Path("Dados_mega_formulas/ingest_block_01")
# OUT = BASE
# SIG = BASE / "df_signatures_compact.csv"
# STATES = BASE / "df_states.csv"
# MEGA_XLSX = Path("Dados_mega_formulas/mega_historico_completo.xlsx")

# def compare_weights_with_original(df_states, mega_df):
#     # Normalized column names heuristics
#     orig_cols_w = [c for c in mega_df.columns if str(c).lower().strip() in {"w_base_0","w_base_1","w_base_2","w_base_3","w_base_4","w_base_5"} or str(c).lower().startswith("w_base")]
#     orig_cols_r = [c for c in mega_df.columns if str(c).lower().startswith("r_h_") or str(c).lower().startswith("r_h")]
#     orig_cols = orig_cols_w + orig_cols_r
#     # if concurso present, merge on concurso
#     if "concurso" in mega_df.columns and "concurso" in df_states.columns:
#         merged = pd.merge(df_states.reset_index(), mega_df[["concurso"]+orig_cols], on="concurso", how="left", suffixes=("_proc","_orig"))
#     else:
#         # fallback: align by index
#         merged = pd.concat([df_states.reset_index(drop=True), mega_df[orig_cols].reset_index(drop=True)], axis=1)
#     # compute difference metrics
#     diffs = {}
#     for col in orig_cols:
#         proc_col = col if col in merged.columns else None
#         # find corresponding processed column name (w_base_0 -> w_base_0)
#         if proc_col and proc_col+"_proc" in merged.columns:
#             proc = merged[proc_col+"_proc"]
#             orig = merged[col+"_orig"] if col+"_orig" in merged.columns else merged[col]
#         else:
#             # try find exact same name in df_states
#             if col in merged.columns and col in df_states.columns:
#                 proc = merged[col]
#                 orig = merged[col + "_orig"] if col + "_orig" in merged.columns else None
#             else:
#                 continue
#         if orig is None:
#             continue
#         dif = proc - orig
#         diffs[col] = {
#             "mean_diff": float(dif.mean(skipna=True)),
#             "median_diff": float(dif.median(skipna=True)),
#             "abs_mean_diff": float(dif.abs().mean(skipna=True))
#         }
#     report = pd.DataFrame.from_dict(diffs, orient="index")
#     return report

# # Reuse helper functions from test2 (build_transition, predict_next_from_matrix) - copy here
# def build_transition(sequence):
#     unique = list(pd.unique(sequence))
#     idx = {u:i for i,u in enumerate(unique)}
#     M = np.zeros((len(unique), len(unique)), dtype=float)
#     for a,b in zip(sequence[:-1], sequence[1:]):
#         M[idx[a], idx[b]] += 1
#     row_sums = M.sum(axis=1, keepdims=True)
#     with np.errstate(invalid='ignore', divide='ignore'):
#         P = np.divide(M, row_sums, where=row_sums!=0)
#     P_df = pd.DataFrame(P, index=unique, columns=unique)
#     return P_df

# def predict_next_from_matrix(P_df, last_label):
#     if last_label not in P_df.index:
#         return P_df.columns[P_df.sum(axis=0).argmax()]
#     row = P_df.loc[last_label]
#     if row.sum()==0:
#         return P_df.columns[P_df.sum(axis=0).argmax()]
#     return row.idxmax()

# def main(recalc_clusters=False):
#     df_sig = pd.read_csv(SIG)
#     df_states = pd.read_csv(STATES)
#     mega = pd.read_excel(MEGA_XLSX, sheet_name="dados_historico_simpl") if MEGA_XLSX.exists() else None

#     # compare processed vs original
#     if mega is not None:
#         print("Comparando pesos processados vs originais...")
#         discrepancy = compare_weights_with_original(df_states, mega)
#         discrepancy.to_csv(OUT / "weights_discrepancy_report.csv")
#         print(" - Relatório de discrepância salvo:", OUT / "weights_discrepancy_report.csv")
#     else:
#         print("Arquivo original mega_historico_completo.xlsx não encontrado; pulando comparação.")

#     # columns with cluster ids
#     c_db = "cluster_id_dbscan_best"
#     c_hdb = "cluster_id_hdbscan_best"
#     c_km = "cluster_id_kmeans_best"
#     for c in (c_db, c_hdb, c_km):
#         if c not in df_sig.columns:
#             raise KeyError(f"Coluna esperada não encontrada: {c}")

#     # sequences
#     seq_db = df_sig[c_db].fillna(-999).astype(object).values
#     seq_hdb = df_sig[c_hdb].fillna(-999).astype(object).values
#     seq_km = df_sig[c_km].fillna(-999).astype(object).values

#     # transitions
#     P_db = build_transition(seq_db)
#     P_hdb = build_transition(seq_hdb)
#     P_km = build_transition(seq_km)

#     last_db = seq_db[-1]; last_hdb = seq_hdb[-1]; last_km = seq_km[-1]
#     pred_db = predict_next_from_matrix(P_db, last_db)
#     pred_hdb = predict_next_from_matrix(P_hdb, last_hdb)
#     pred_km = predict_next_from_matrix(P_km, last_km)

#     # consensus (majority, tie -> prefer hdbscan then kmeans then dbscan)
#     preds = [pred_db, pred_hdb, pred_km]
#     counts = pd.Series(preds).value_counts()
#     if counts.iloc[0] >= 2:
#         consensus = counts.index[0]
#     else:
#         consensus = pred_hdb if pred_hdb is not None else (pred_km if pred_km is not None else pred_db)

#     # map df_states to cluster labels by merging on concurso if possible
#     if "concurso" in df_sig.columns and "concurso" in df_states.columns:
#         merged = pd.merge(df_sig[["concurso", c_db, c_hdb, c_km]], df_states, on="concurso", how="left")
#     else:
#         merged = pd.concat([df_sig[[c_db, c_hdb, c_km]].reset_index(drop=True), df_states.reset_index(drop=True)], axis=1)

#     weight_cols = [c for c in df_states.columns if c.startswith("w_base_") or c.startswith("r_h_")]
#     means_db = merged.groupby(c_db)[weight_cols].mean()
#     means_hdb = merged.groupby(c_hdb)[weight_cols].mean()
#     means_km = merged.groupby(c_km)[weight_cols].mean()

#     # predicted means
#     mean_db = means_db.loc[pred_db] if pred_db in means_db.index else pd.Series({col:np.nan for col in weight_cols})
#     mean_hdb = means_hdb.loc[pred_hdb] if pred_hdb in means_hdb.index else pd.Series({col:np.nan for col in weight_cols})
#     mean_km = means_km.loc[pred_km] if pred_km in means_km.index else pd.Series({col:np.nan for col in weight_cols})
#     mean_consensus = (mean_db.fillna(0) + mean_hdb.fillna(0) + mean_km.fillna(0)) / 3.0

#     # final output DataFrame
#     out = pd.DataFrame([mean_db, mean_hdb, mean_km, mean_consensus],
#                        index=["pred_db", "pred_hdb", "pred_km", "pred_consensus"])
#     out["pred_db"] = pred_db
#     out["pred_hdb"] = pred_hdb
#     out["pred_km"] = pred_km
#     out["consensus"] = consensus
#     out_file = OUT / "prediction_full_consensus.csv"
#     out.to_csv(out_file)
#     print("✅ Predição completa salva em:", out_file)

#     # Optionally recalculate clusters (retrain) on PCA + StandardScaler and save mapping
#     if recalc_clusters:
#         print("Recalculando clusters (PCA + StandardScaler + DBSCAN/KMeans[+HDBSCAN]) ...")
#         # prepare X from weight_cols
#         X = merged[weight_cols].fillna(0).values
#         scaler = StandardScaler()
#         Xs = scaler.fit_transform(X)
#         pca = PCA(n_components=min(7, Xs.shape[1]))
#         Xp = pca.fit_transform(Xs)
#         # DBSCAN (example params - use tuned values in your varredura files)
#         db = DBSCAN(eps=0.12105263157894737, min_samples=2).fit(Xp)
#         km = KMeans(n_clusters=10, random_state=42).fit(Xp)
#         rec_df = pd.DataFrame({
#             "concurso": merged["concurso"] if "concurso" in merged.columns else np.arange(len(Xp)),
#             "rec_cluster_db": db.labels_,
#             "rec_cluster_km": km.labels_
#         })
#         if HDBSCAN_AVAILABLE:
#             hdb = hdbscan.HDBSCAN(min_cluster_size=7).fit(Xp)
#             rec_df["rec_cluster_hdb"] = hdb.labels_
#         rec_df.to_csv(OUT / "recalculated_clusters.csv", index=False)
#         print(" - recalculated clusters saved:", OUT / "recalculated_clusters.csv")

# if __name__ == "__main__":
#     # change recalc_clusters to True if you want to run reclustering
#     main(recalc_clusters=False)























# # ==========================================================
# # 🧱 BLOCO 5 – FASE 3
# # Refinamento e verificação de predições usando base original
# # ==========================================================
# import pandas as pd
# import numpy as np
# from pathlib import Path

# # --- Caminhos de entrada/saída ---
# BASE_DIR = Path("Dados_mega_formulas/ingest_block_01")
# PRED_FILE = BASE_DIR / "prediction_full_consensus.csv"
# WEIGHTS_DIFF = BASE_DIR / "weights_discrepancy_report.csv"
# # HIST_FILE = Path("mega_historico_completo.xlsx")
# HIST_FILE = BASE_DIR.parent / "mega_historico_completo.xlsx"


# OUT_DEBUG_FILE = BASE_DIR / "prediction_refined_debug.csv"

# print("\n🔹 [BLOCO5-F3] Iniciando fase de refinamento das predições...")

# # ==========================================================
# # 1️⃣ Carregar arquivos necessários
# # ==========================================================
# try:
#     df_pred = pd.read_csv(PRED_FILE)
#     print(f"✅ Predições carregadas: {df_pred.shape}")
# except Exception as e:
#     print(f"❌ ERRO ao carregar predições: {e}")
#     raise

# try:
#     df_hist = pd.read_excel(HIST_FILE)
#     print(f"✅ Base histórica original carregada: {df_hist.shape}")
# except Exception as e:
#     print(f"⚠️ ERRO ao carregar mega_historico_completo.xlsx: {e}")
#     raise

# # Normaliza nomes para evitar erro de colunas diferentes
# df_hist.columns = [c.strip().replace(" ", "_") for c in df_hist.columns]
# df_pred.columns = [c.strip().replace(" ", "_") for c in df_pred.columns]

# # ==========================================================
# # 2️⃣ Identificar colunas de pesos (originais e processadas)
# # ==========================================================
# print("\n🔍 Buscando colunas de pesos relevantes...")

# col_pesos_hist = [c for c in df_hist.columns if any(x in c.lower() for x in ["w_", "r_", "rh", "base"])]
# col_pesos_pred = [c for c in df_pred.columns if any(x in c.lower() for x in ["w_", "r_", "rh", "base"])]

# print(f" - Colunas de pesos (histórico): {len(col_pesos_hist)} -> {col_pesos_hist[:10]}")
# print(f" - Colunas de pesos (predição): {len(col_pesos_pred)} -> {col_pesos_pred[:10]}")

# # ==========================================================
# # 3️⃣ Fazer merge com base histórica (por concurso)
# # ==========================================================
# chave = "Concurso" if "Concurso" in df_hist.columns else df_hist.columns[0]
# if chave not in df_pred.columns:
#     print(f"⚠️ Coluna '{chave}' não encontrada em predições — tentando alinhar pelo índice.")
#     df_pred[chave] = np.arange(1, len(df_pred) + 1)

# df_merged = pd.merge(df_pred, df_hist[[chave] + col_pesos_hist], on=chave, how="left")

# print(f"✅ Merge realizado: {df_merged.shape} linhas")
# print(df_merged.head(2))

# # ==========================================================
# # 4️⃣ Comparar pesos médios esperados vs originais
# # ==========================================================
# print("\n📊 Comparando pesos preditos vs originais...")

# comparacoes = []
# for col in col_pesos_pred:
#     if col in df_merged:
#         col_hist = next((c for c in col_pesos_hist if c.lower() == col.lower()), None)
#         if col_hist:
#             diff = df_merged[col] - df_merged[col_hist]
#             comparacoes.append({
#                 "peso": col,
#                 "media_pred": df_merged[col].mean(),
#                 "media_hist": df_merged[col_hist].mean(),
#                 "dif_abs_media": abs(df_merged[col].mean() - df_merged[col_hist].mean()),
#                 "corr": diff.corr(df_merged[col_hist])
#             })

# df_comp = pd.DataFrame(comparacoes)
# print(df_comp.head(10))

# # ==========================================================
# # 5️⃣ Calcular pesos ajustados (blend predição + histórico)
# # ==========================================================
# print("\n⚙️ Calculando pesos ajustados...")

# for _, row in df_comp.iterrows():
#     col = row["peso"]
#     col_hist = next((c for c in col_pesos_hist if c.lower() == col.lower()), None)
#     if col_hist:
#         ajuste = 0.6  # ponderação — 60% predição, 40% original
#         df_merged[f"{col}_ajust"] = (
#             df_merged[col] * ajuste + df_merged[col_hist] * (1 - ajuste)
#         )

# # ==========================================================
# # 6️⃣ Criar relatório detalhado de depuração
# # ==========================================================
# print("\n🧾 Gerando relatório de debug completo...")
# df_debug = df_merged.copy()
# df_debug["dif_total_pesos"] = df_debug[[c for c in df_debug.columns if "_ajust" in c]].sum(axis=1)
# df_debug.to_csv(OUT_DEBUG_FILE, index=False)
# print(f"✅ Arquivo de debug salvo em: {OUT_DEBUG_FILE}")

# # ==========================================================
# # 7️⃣ Mostrar resumo final no terminal
# # ==========================================================
# print("\n📈 RESUMO FINAL")
# print("--------------------------------------------------")
# print(f"Clusters (consenso): {df_pred['consensus'].unique()}")
# print(f"Linhas totais: {len(df_pred)}")
# print("Diferença média de pesos (abs):")
# print(df_comp[["peso", "dif_abs_media"]].set_index("peso").T)

# print("\n✅ Fim do BLOCO5-F3.")
# print("--------------------------------------------------")















# # ==========================================================
# # 🧱 BLOCO 5 – FASE FINAL (F4) — VERSÃO DEBUG LINHA-A-LINHA
# # Predição consolidada com normalização, PCA e análise de transição
# # + Debug enumerado e inspeção detalhada dos dataframes usados no merge
# # ==========================================================
# import pandas as pd
# import numpy as np
# from pathlib import Path
# from sklearn.preprocessing import StandardScaler
# from sklearn.decomposition import PCA
# from collections import Counter
# import matplotlib.pyplot as plt
# import traceback
# import sys

# # ----------------------------------------------------------
# # Caminhos
# # ----------------------------------------------------------
# BASE_DIR = Path("Dados_mega_formulas/ingest_block_01")
# HIST_FILE = BASE_DIR.parent / "mega_historico_completo.xlsx"
# PRED_FILE = BASE_DIR / "prediction_full_consensus.csv"
# STATES_FILE = BASE_DIR / "df_states.csv"
# SIG_FILE = BASE_DIR / "df_signatures.csv"

# OUT_MARKOV_FILE = BASE_DIR / "prediction_markov_analysis.csv"
# OUT_FINAL_FILE = BASE_DIR / "prediction_consolidated_final.csv"
# OUT_DEBUG_MERGE = BASE_DIR / "debug_merge_inspection.csv"

# print("\n[DEBUG 0] Iniciando BLOCO5-F4 (debug detalhado)...")

# # ----------------------------------------------------------
# # 1️⃣ Carregar bases necessárias (com debug)
# # ----------------------------------------------------------
# def dbg_print(i, msg):
#     print(f"[DEBUG {i}] {msg}")

# try:
#     dbg_print(1, f"Lendo: {PRED_FILE}")
#     df_pred = pd.read_csv(PRED_FILE)
#     dbg_print(1, f" - shape df_pred: {df_pred.shape}")

#     dbg_print(2, f"Lendo: {STATES_FILE}")
#     df_states = pd.read_csv(STATES_FILE)
#     dbg_print(2, f" - shape df_states: {df_states.shape}")

#     dbg_print(3, f"Lendo: {SIG_FILE}")
#     df_sig = pd.read_csv(SIG_FILE)
#     dbg_print(3, f" - shape df_sig: {df_sig.shape}")

#     dbg_print(4, f"Lendo: {HIST_FILE}")
#     df_hist = pd.read_excel(HIST_FILE)
#     dbg_print(4, f" - shape df_hist: {df_hist.shape}")

# except Exception as e:
#     print("[ERROR] Falha ao carregar arquivos:")
#     traceback.print_exc()
#     raise

# # Normaliza nomes do histórico para facilitar buscas
# df_hist.columns = [c.strip() for c in df_hist.columns]

# # ----------------------------------------------------------
# # 2️⃣ Mostrar cabeçalhos e exemplos (inspeção leve)
# # ----------------------------------------------------------
# dbg_print("2.1", "Cabeçalhos e primeiras linhas das bases (mostrando poucas colunas para evitar poluição):")
# print("\n[ df_pred.head() ]")
# print(df_pred.head(3).T)
# print("\n[ df_states.head() ]")
# print(df_states.head(3).T)
# print("\n[ df_sig.head() ] (colunas iniciais)")
# print(df_sig.head(3).iloc[:, :40].T)   # mostra só primeiras 40 colunas para legibilidade
# print("\n[ df_hist.head() ] (colunas iniciais)")
# print(df_hist.head(3).iloc[:, :40].T)

# # ----------------------------------------------------------
# # 3️⃣ Detectar colunas de cluster disponíveis em df_sig (debug)
# # ----------------------------------------------------------
# dbg_print(3, "Detectando colunas de cluster em df_sig...")
# cluster_cols = [c for c in df_sig.columns if "cluster_id" in c.lower() or "cluster" in c.lower() and "cluster_id" in c.lower()]
# # Mais flexível: qualquer coluna com 'cluster_id' substring:
# cluster_cols = [c for c in df_sig.columns if "cluster_id" in c.lower()]
# dbg_print(3, f" - Colunas detectadas com 'cluster_id': {len(cluster_cols)}")
# for i, c in enumerate(cluster_cols[:30], start=1):
#     print(f"    {i:02d}. {c}")

# # ----------------------------------------------------------
# # 4️⃣ Mostrar últimos rótulos por método (se existirem)
# # ----------------------------------------------------------
# dbg_print(4, "Extraindo último label (ultima linha) para dbscan/hdbscan/kmeans se existir...")
# last_labels = {}
# for method in ["dbscan", "hdbscan", "kmeans"]:
#     candidates = [c for c in df_sig.columns if f"cluster_id_{method}" in c.lower() or f"{method}_best" in c.lower()]
#     if candidates:
#         col = candidates[0]
#         try:
#             last_value = df_sig[col].dropna().astype(int).iloc[-1]
#         except Exception:
#             last_value = df_sig[col].dropna().iloc[-1]
#         last_labels[method] = {"col": col, "last": last_value}
#         dbg_print(4, f" - {method}: col='{col}' last={last_value}")
#     else:
#         dbg_print(4, f" - {method}: coluna não encontrada")

# print("\n[Resumo last_labels]")
# print(pd.DataFrame(last_labels).T)

# # ----------------------------------------------------------
# # 5️⃣ Construir matrizes Markov (função com debug)
# # ----------------------------------------------------------
# def build_transition_matrix_with_debug(labels, debug_name="labels"):
#     dbg_print(5, f"Construindo matriz de transição para {debug_name} - len(labels)={len(labels)}")
#     transitions = list(zip(labels[:-1], labels[1:]))
#     counts = Counter(transitions)
#     unique = sorted(set(labels))
#     matrix = pd.DataFrame(0, index=unique, columns=unique, dtype=float)
#     for (a, b), cnt in counts.items():
#         matrix.loc[a, b] += cnt
#     # normalizar
#     with np.errstate(invalid='ignore', divide='ignore'):
#         matrix = matrix.div(matrix.sum(axis=1), axis=0).fillna(0)
#     dbg_print(5, f" - matriz shape: {matrix.shape}")
#     return matrix

# markov_results = {}
# for method in ["dbscan", "hdbscan", "kmeans"]:
#     candidates = [c for c in df_sig.columns if f"cluster_id_{method}" in c.lower() or f"{method}_best" in c.lower()]
#     if not candidates:
#         dbg_print(6, f"{method} -> sem coluna de cluster detectada, pulando Markov.")
#         continue
#     col = candidates[0]
#     labels = df_sig[col].fillna(-1).astype(int).tolist()
#     dbg_print(6, f"{method} -> usando coluna '{col}' com {len(labels)} labels (mostrando últimos 10): {labels[-10:]}")
#     matrix = build_transition_matrix_with_debug(labels, debug_name=f"{method}")
#     markov_results[method] = {"col": col, "matrix": matrix}

# # ----------------------------------------------------------
# # 6️⃣ Estimar próximo cluster provável por método (Markov)
# # ----------------------------------------------------------
# dbg_print(7, "Estimando próximo cluster provável (Markov) para cada método encontrado...")
# pred_clusters = {}
# for method, info in markov_results.items():
#     col = info["col"]
#     matrix = info["matrix"]
#     try:
#         last = df_sig[col].dropna().astype(int).iloc[-1]
#     except Exception:
#         last = df_sig[col].dropna().iloc[-1]
#     dbg_print(7, f" - {method}: last={last}, matrix_index_sample={list(matrix.index)[:6]} (size={matrix.shape})")
#     if last in matrix.index:
#         probs = matrix.loc[last].sort_values(ascending=False)
#         next_c = int(probs.index[0])
#         pred_clusters[method] = {"next": next_c, "prob": float(probs.iloc[0])}
#         dbg_print(7, f"   → {method} predicted next={next_c} prob={probs.iloc[0]:.4f}")
#     else:
#         pred_clusters[method] = {"next": -1, "prob": 0.0}
#         dbg_print(7, f"   → {method} last state {last} não presente na matriz de transição. Usando -1")

# print("\n[Predições por método]")
# print(pd.DataFrame(pred_clusters).T)

# # ----------------------------------------------------------
# # 7️⃣ Combinação ponderada (consenso)
# # ----------------------------------------------------------
# dbg_print(8, "Combinando predições em consenso (pesos padrão).")
# weights = {"dbscan": 0.3, "hdbscan": 0.4, "kmeans": 0.3}
# consensus = Counter()
# for m, info in pred_clusters.items():
#     consensus[info["next"]] += weights.get(m, 0.0)
# dbg_print(8, f" - votos ponderados: {consensus}")
# cluster_consensus = max(consensus, key=consensus.get) if consensus else -1
# dbg_print(8, f" - Consenso final: {cluster_consensus}")

# # ----------------------------------------------------------
# # 8️⃣ Debug detalhado antes do merge: localizar colunas de cluster no df_sig
# # ----------------------------------------------------------
# dbg_print(9, "Preparando seleção de concursos para o cluster_consensus.")
# dbg_print(9, f" - cluster_consensus = {cluster_consensus}")

# # Procura colunas que tenham 'cluster_id' e pegam a coluna '..._best' preferencialmente
# candidates_best = [c for c in df_sig.columns if "cluster_id" in c.lower() and "best" in c.lower()]
# dbg_print(9, f" - candidates_best (len): {len(candidates_best)} -> {candidates_best[:10]}")

# # fallback: qualquer coluna cluster_id
# candidates_any = [c for c in df_sig.columns if "cluster_id" in c.lower()]
# dbg_print(9, f" - candidates_any (len): {len(candidates_any)} -> {candidates_any[:10]}")

# # escolha preferencial
# col_id = None
# if candidates_best:
#     col_id = candidates_best[0]
#     dbg_print(9, f" - usando candidates_best[0] -> {col_id}")
# elif candidates_any:
#     col_id = candidates_any[0]
#     dbg_print(9, f" - usando candidates_any[0] -> {col_id}")
# else:
#     dbg_print(9, "⚠️ Nenhuma coluna 'cluster_id' encontrada em df_sig. Iremos inspecionar colunas disponíveis.")
#     print("\n[Colunas disponíveis em df_sig (mostrando primeiras 120):]")
#     for i, c in enumerate(df_sig.columns[:120], start=1):
#         print(f"  {i:03d}. {c}")
#     col_id = None

# # ----------------------------------------------------------
# # 9️⃣ Se col_id encontrado, inspecionar os dados que serão usados no merge (linha-a-linha)
# # ----------------------------------------------------------
# concs = pd.Series(dtype=int)
# if col_id is not None:
#     dbg_print(10, f"Selecionando concursos em df_sig onde {col_id} == {cluster_consensus}")
#     # Mostrar quantas entradas por label pra essa coluna
#     value_counts = df_sig[col_id].value_counts(dropna=False).head(20)
#     print("\n[Value counts sample for col_id]")
#     print(value_counts)

#     # Selecionar concursos
#     if "concurso" in df_sig.columns:
#         concs = df_sig.loc[df_sig[col_id] == cluster_consensus, "concurso"].astype(int)
#         dbg_print(10, f" - quantidade de concursos encontrados no cluster_consensus: {len(concs)}")
#         print("\n[Exemplo de concursos selecionados (até 20):]")
#         print(concs.head(20).tolist())
#     else:
#         dbg_print(10, "⚠️ coluna 'concurso' não encontrada em df_sig — não será possível mapear direto para df_hist")
#         concs = pd.Series(dtype=int)

#     # Mostrar as primeiras linhas do df_sig filtrado (com poucas colunas)
#     print("\n[df_sig filtered head (colunas relevantes)]")
#     if "concurso" in df_sig.columns:
#         display_cols = ["concurso", col_id] + [c for c in df_sig.columns if c.lower().startswith("w_base")][:6]
#         display_cols = [c for c in display_cols if c in df_sig.columns]
#         print(df_sig.loc[df_sig[col_id] == cluster_consensus, display_cols].head(10).to_string(index=False))
#     else:
#         print("Sem coluna 'concurso' para exibir.")

#     # ----------------------------------------------------------
# # 10️⃣ Preparar df_hist e inspecionar as colunas que serão usadas no merge
# # ----------------------------------------------------------
# dbg_print(11, "Inspecionando df_hist para colunas de pesos e coluna 'concurso'.")
# print("\n[df_hist columns sample (mostrando primeiras 120)]:")
# for i, c in enumerate(df_hist.columns[:120], start=1):
#     print(f"  {i:03d}. {c}")

# # ==========================================================
# # 🔧 AJUSTE: normalizar chaves e corrigir cluster -1
# # ==========================================================
# dbg_print(11, "Normalizando chaves de merge e corrigindo cluster consenso se necessário.")

# # Normaliza chaves no histórico e nas predições
# if "Concurso" in df_hist.columns:
#     df_hist = df_hist.rename(columns={"Concurso": "concurso"})
# if "Concurso" in df_pred.columns:
#     df_pred = df_pred.rename(columns={"Concurso": "concurso"})
# if "Concurso" in df_sig.columns:
#     df_sig = df_sig.rename(columns={"Concurso": "concurso"})

# # Corrige cluster consenso = -1 (ruído)
# if cluster_consensus == -1:
#     dbg_print(11, "⚠️ Cluster consenso = -1 (ruído). Tentando substituir pelo cluster mais provável via KMeans.")
#     if "kmeans" in pred_clusters:
#         cluster_consensus = int(pred_clusters["kmeans"]["next"])
#         dbg_print(11, f"   → Substituído por cluster {cluster_consensus}")
#     else:
#         dbg_print(11, "   ⚠️ Nenhum cluster alternativo disponível, mantendo -1.")

# # Mostrar se 'concurso' está presente
# if "concurso" in df_hist.columns:
#     dbg_print(11, "'concurso' encontrada em df_hist.")
# else:
#     dbg_print(11, "⚠️ 'concurso' NÃO encontrada em df_hist - irá falhar o merge se tentado.")

# # Mostrar head do df_hist filtrado pelos concursos selecionados (se houverem)
# if len(concs) > 0 and "concurso" in df_hist.columns:
#     dbg_print(12, f"Filtrando df_hist por {len(concs)} concursos selecionados (mostrando até 10 linhas).")
#     df_hist_sel = df_hist[df_hist["concurso"].isin(concs)]
#     dbg_print(12, f" - df_hist_sel shape: {df_hist_sel.shape}")
#     if not df_hist_sel.empty:
#         print(df_hist_sel.head(10).T)
#     else:
#         dbg_print(12, " - df_hist_sel está vazio (nenhum concurso do df_sig encontrado em df_hist).")
# else:
#     dbg_print(12, " - Não há concursos para filtrar ou 'concurso' ausente no histórico.")

# # ----------------------------------------------------------
# # 11️⃣ Tentativa de merge (com debug e proteção)
# # ----------------------------------------------------------
# dbg_print(13, "Tentando merge protetivo entre df_sig (clusters) e df_hist (histórico).")
# try:
#     if "concurso" in df_hist.columns and "concurso" in df_sig.columns:
#         merged = pd.merge(df_sig, df_hist, on="concurso", how="left")
#         dbg_print(13, f"✅ Merge concluído com sucesso: {merged.shape}")

#         print("\n[Preview do merged head (colunas selecionadas):]")
#         cols_preview = list(merged.columns[:10]) + [
#             c for c in merged.columns if "W_base" in c or "w_base" in c or "R_H" in c or "r_h" in c
#         ][:10]
#         cols_preview = [c for c in cols_preview if c in merged.columns][:20]
#         print(merged[cols_preview].head(10).T)

#         # Salvar CSV de debug
#         merged.to_csv(OUT_DEBUG_MERGE, index=False)
#         dbg_print(13, f" - Merge completo salvo em {OUT_DEBUG_MERGE}")
#     else:
#         dbg_print(13, "❌ Falha: coluna 'concurso' ausente em uma das bases — não foi possível realizar merge.")
#         merged = pd.DataFrame()
# except Exception as e:
#     dbg_print(13, "Erro durante merge:")
#     traceback.print_exc()
#     merged = pd.DataFrame()

# # ----------------------------------------------------------
# # 12️⃣ Calcular médias de pesos e salvar resultados
# # ----------------------------------------------------------
# dbg_print(14, f"Calculando médias de pesos para cluster consenso {cluster_consensus}.")
# if not merged.empty:
#     mask = (
#         merged["cluster_id_dbscan"] == cluster_consensus
#         if "cluster_id_dbscan" in merged.columns
#         else merged.index >= 0
#     )
#     cols_pesos = [c for c in merged.columns if any(x in c.lower() for x in ["w_base_", "r_h_"])]
#     mean_weights = merged.loc[mask, cols_pesos].mean(numeric_only=True)
#     dbg_print(14, f"Médias calculadas ({len(cols_pesos)} colunas):")
#     print(mean_weights)
# else:
#     dbg_print(14, "⚠️ Merge vazio — não foi possível calcular médias.")
#     mean_weights = pd.Series(dtype=float)

# # ----------------------------------------------------------
# # 13️⃣ Salvar resumo e finalizar debug
# # ----------------------------------------------------------
# dbg_print(14, "Resumo final de debug:")
# print(" - cluster_consensus:", cluster_consensus)
# print(" - last_labels (por método):")
# print(pd.DataFrame(last_labels).T if last_labels else "nenhum")
# print("\n - pred_clusters:")
# print(pd.DataFrame(pred_clusters).T if pred_clusters else "nenhum")
# print("\n - markov matrices keys:", list(markov_results.keys()))

# # Salvar resumo consolidado
# OUT_FINAL_FILE = BASE_DIR / "prediction_consolidated_final_fixed.csv"
# summary = {
#     "cluster_consensus": cluster_consensus,
#     "mean_weights": mean_weights.to_dict(),
# }
# pd.DataFrame([summary]).to_csv(OUT_FINAL_FILE, index=False)
# dbg_print(14, f"✅ Resultado final salvo em {OUT_FINAL_FILE}")

# print("\n✅ FIM do BLOCO5-F5 (versão corrigida e robusta).")
# print("--------------------------------------------------")














# # ==========================================================
# # 🧱 BLOCO 6 — GERAR PALPITE FINAL (APLICANDO PESOS CONSOLIDADOS)
# # Saída: prediction_final_candidates.csv, prediction_final_top6.csv
# # ==========================================================
# import pandas as pd
# import numpy as np
# from pathlib import Path
# from collections import Counter
# import itertools
# import math
# import traceback

# # ----------------------------------------------------------
# # Configurações / caminhos
# # ----------------------------------------------------------
# BASE_DIR = Path("Dados_mega_formulas/ingest_block_01")
# SIG_FILE = BASE_DIR / "df_signatures.csv"
# STATES_FILE = BASE_DIR / "df_states.csv"
# HIST_FILE = BASE_DIR.parent / "mega_historico_completo.xlsx"
# CONS_FILE = BASE_DIR / "prediction_consolidated_final_fixed.csv"

# OUT_CANDIDATES = BASE_DIR / "prediction_final_candidates.csv"
# OUT_TOP6 = BASE_DIR / "prediction_final_top6.csv"

# def dbg(i, msg):
#     print(f"[BLOCO6 DEBUG {i}] {msg}")

# # ----------------------------------------------------------
# # 0️⃣ Inicio
# # ----------------------------------------------------------
# dbg(0, "Iniciando BLOCO 6 — geração de palpites usando pesos consolidados...")

# # ----------------------------------------------------------
# # 1️⃣ Carregar arquivos com proteção e debug
# # ----------------------------------------------------------
# try:
#     dbg(1, f"Lendo signatures: {SIG_FILE}")
#     df_sig = pd.read_csv(SIG_FILE)
#     dbg(1, f" - shape df_sig: {df_sig.shape}")

#     dbg(2, f"Lendo states: {STATES_FILE}")
#     df_states = pd.read_csv(STATES_FILE)
#     dbg(2, f" - shape df_states: {df_states.shape}")

#     dbg(3, f"Lendo histórico: {HIST_FILE}")
#     df_hist = pd.read_excel(HIST_FILE)
#     dbg(3, f" - shape df_hist: {df_hist.shape}")

#     dbg(4, f"Lendo arquivo consolidado de pesos: {CONS_FILE}")
#     df_cons = pd.read_csv(CONS_FILE)
#     dbg(4, f" - shape df_cons: {df_cons.shape}")
# except Exception:
#     dbg(1, "Erro ao ler arquivos — traceback:")
#     traceback.print_exc()
#     raise

# # Normalizar nomes de colunas para facilitar buscas
# df_hist.columns = [c.strip() for c in df_hist.columns]

# # ----------------------------------------------------------
# # 2️⃣ Extrair cluster_consensus e mean_weights
# # ----------------------------------------------------------
# dbg(5, "Extraindo cluster_consensus e mean_weights do arquivo consolidado (ou fallback).")
# if "cluster_consensus" in df_cons.columns:
#     cluster_consensus = int(df_cons["cluster_consensus"].iloc[0])
#     dbg(5, f" - cluster_consensus encontrado: {cluster_consensus}")
# else:
#     cluster_consensus = None
#     dbg(5, " - cluster_consensus NÃO encontrado no consolidado. Usando fallback = -1")

# # mean_weights pode estar serializado como string/json no CSV — tratar ambos os casos
# mean_weights = {}
# if "mean_weights" in df_cons.columns:
#     raw = df_cons["mean_weights"].iloc[0]
#     # Se for string que representa dict, tentar avaliar de forma segura
#     if isinstance(raw, str):
#         try:
#             import ast
#             mean_weights = ast.literal_eval(raw)
#             dbg(5, f" - mean_weights recuperado (len={len(mean_weights)}).")
#         except Exception:
#             dbg(5, " - impossível interpretar mean_weights como dict string; tentando separar colunas explícitas.")
#             # fallback: tentar extrair colunas que existem no df_cons como W_base_x
#             for k in df_cons.columns:
#                 if any(x in k.lower() for x in ["w_base", "r_h", "wbase", "r-h", "w_base_"]):
#                     mean_weights[k] = df_cons[k].iloc[0]
#             dbg(5, f" - mean_weights fallback len={len(mean_weights)}")
#     elif isinstance(raw, dict):
#         mean_weights = raw
#     else:
#         # Caso o CSV tenha colunas separadas para cada peso (mais comum), coletar
#         for k in df_cons.columns:
#             if any(x in k.lower() for x in ["w_base", "wbase", "r_h", "r-h", "r_h_"]):
#                 mean_weights[k] = df_cons[k].iloc[0]
#         dbg(5, f" - mean_weights inferido a partir das colunas do consolidado (len={len(mean_weights)})")
# else:
#     # nenhum campo mean_weights no arquivo consolidado — tentar obter do pipeline: pegar médias do histórico filtrado
#     dbg(5, " - mean_weights não encontrado; iremos calcular a partir do df_hist filtrado (requer 'cluster_id' ou 'concurso' vinculado).")

# dbg(5, f" - exemplos mean_weights (até 10): {list(mean_weights.items())[:10]}")

# # ----------------------------------------------------------
# # 3️⃣ Selecionar concursos do cluster (usar df_sig como fonte)
# # ----------------------------------------------------------
# dbg(6, "Selecionando concursos pertencentes ao cluster_consensus no df_sig.")
# # normalizar nome 'concurso' se houver maiúscula
# if "Concurso" in df_sig.columns and "concurso" not in df_sig.columns:
#     df_sig = df_sig.rename(columns={"Concurso": "concurso"})

# # encontrar coluna de cluster preferencial (preferir *_best)
# candidates_best = [c for c in df_sig.columns if "cluster_id" in c.lower() and "best" in c.lower()]
# candidates_any = [c for c in df_sig.columns if "cluster_id" in c.lower()]
# col_id = None
# if candidates_best:
#     col_id = candidates_best[0]
#     dbg(6, f" - usando coluna best: {col_id}")
# elif candidates_any:
#     col_id = candidates_any[0]
#     dbg(6, f" - usando coluna any: {col_id}")
# else:
#     dbg(6, " - nenhuma coluna 'cluster_id' encontrada em df_sig; não será possível selecionar concursos por cluster.")
#     col_id = None

# concs = pd.Series(dtype=int)
# if col_id is not None and cluster_consensus is not None:
#     # Certificar que 'concurso' existe em df_sig
#     if "concurso" in df_sig.columns:
#         concs = df_sig.loc[df_sig[col_id] == cluster_consensus, "concurso"].astype(int)
#         dbg(6, f" - concursos encontrados no cluster {cluster_consensus}: {len(concs)} (mostrando até 20): {concs.head(20).tolist()}")
#     else:
#         dbg(6, " - coluna 'concurso' não encontrada em df_sig; não é possível selecionar concursos.")
# else:
#     dbg(6, " - col_id ou cluster_consensus não disponível; concs vazio.")

# # Se mean_weights não foi recuperado, calculá-lo a partir de df_hist filtrado
# if not mean_weights:
#     dbg(7, "mean_weights vazio — tentando recalcular médias a partir do histórico filtrado pelos concursos do cluster.")
#     if len(concs) > 0 and "Concurso" in df_hist.columns:
#         df_hist_sel = df_hist[df_hist["Concurso"].isin(concs)]
#         # pegar colunas de interesse (W_base_*, R_H_*, A1_RH*)
#         cols_hist_w = [c for c in df_hist_sel.columns if any(x in c.lower() for x in ["w_base", "wbase", "r_h", "r-h", "a1_rh"])]
#         dbg(7, f" - colunas históricas de pesos detectadas: {cols_hist_w[:20]} (total {len(cols_hist_w)})")
#         if len(cols_hist_w) > 0:
#             mw = df_hist_sel[cols_hist_w].mean(numeric_only=True).to_dict()
#             mean_weights = mw
#             dbg(7, f" - mean_weights recomputado com {len(mean_weights)} entradas.")
#         else:
#             dbg(7, " - Nenhuma coluna de peso encontrada no histórico; mean_weights permanece vazio.")
#     else:
#         dbg(7, " - Não há concursos para filtrar ou coluna 'Concurso' ausente no histórico; mean_weights permanece vazio.")

# dbg(7, f" - mean_weights final (exemplos): {list(mean_weights.items())[:12]}")

# # # ----------------------------------------------------------
# # # 4️⃣ Frequência por número (1..60) no histórico do cluster
# # # ----------------------------------------------------------

# MIN_SAMPLES = 50 #30        # se menos, usar combinação com frequência global
# ALPHA_CLUSTER = 0.8      # peso dado à frequência do cluster (0..1). quanto maior, mais confia no cluster
# LAPLACE = 1.0            # suavização básica


# # ----------------------------------------------------------
# # Detectar colunas de números (necessário antes do PATCH)
# # ----------------------------------------------------------
# dbg(7.9, "Detectando colunas de números (Número 1..6) no histórico.")
# cand_num_cols = []

# # tentar detectar nomes padrão
# for i in range(1, 7):
#     for name in [f"Número {i}", f"Numero {i}", f"numero {i}", f"NUMERO_{i}", f"NUMERO {i}"]:
#         if name in df_hist.columns:
#             cand_num_cols.append(name)
#             break

# # fallback: detectar colunas que contenham 'numero' no nome
# if not cand_num_cols:
#     cand_num_cols = [c for c in df_hist.columns if "numero" in c.lower() or "número" in c.lower()]

# dbg(7.91, f" - colunas de número detectadas: {cand_num_cols}")
# if not cand_num_cols:
#     dbg(7.92, "❌ Nenhuma coluna de número encontrada em df_hist! Abortando BLOCO6.")
#     raise RuntimeError("Colunas 'Número 1..6' não encontradas em df_hist.")




# dbg(8, f"[PATCH] Aplicando fallback/suavização: MIN_SAMPLES={MIN_SAMPLES}, ALPHA={ALPHA_CLUSTER}")

# # localizar colunas de número como antes (cand_num_cols)
# # construir df_hist_sel (já existente no bloco)
# if len(concs) > 0 and "Concurso" in df_hist.columns:
#     df_hist_sel = df_hist[df_hist["Concurso"].isin(concs)]
# else:
#     df_hist_sel = pd.DataFrame()

# # Frequência global (toda a base), por número
# global_counter = Counter()
# for col in cand_num_cols:
#     vals = pd.to_numeric(df_hist[col], errors="coerce").dropna().astype(int).tolist()
#     global_counter.update(vals)
# global_freq = {n: global_counter.get(n, 0) for n in range(1,61)}
# global_max = max(global_freq.values()) or 1
# global_freq_norm = {n: global_freq[n] / global_max for n in range(1,61)}

# # Frequência do cluster (pode ser vazia)
# cluster_counter = Counter()
# cluster_total_values = 0
# if not df_hist_sel.empty:
#     for col in cand_num_cols:
#         vals = pd.to_numeric(df_hist_sel[col], errors="coerce").dropna().astype(int).tolist()
#         cluster_counter.update(vals)
#         cluster_total_values += len(vals)

# cluster_freq = {n: cluster_counter.get(n, 0) for n in range(1,61)}
# cluster_max = max(cluster_freq.values()) if any(cluster_freq.values()) else 1
# cluster_freq_norm = {n: cluster_freq[n] / cluster_max for n in range(1,61)} if cluster_max>0 else {n:0 for n in range(1,61)}

# dbg(8, f"[PATCH] cluster_total_values={cluster_total_values}; top global freq ex: {[global_freq[n] for n in range(1,11)]}")

# # Se amostra do cluster for muito pequena, combinar com global
# if cluster_total_values < MIN_SAMPLES:
#     dbg(8, f"[PATCH] Cluster pequeno (<{MIN_SAMPLES}) — combinando freq_cluster e freq_global.")
#     freq_combined_norm = {}
#     for n in range(1,61):
#         freq_c = cluster_freq_norm.get(n, 0.0)
#         freq_g = global_freq_norm.get(n, 0.0)
#         freq_combined_norm[n] = ALPHA_CLUSTER * freq_c + (1.0 - ALPHA_CLUSTER) * freq_g
# else:
#     freq_combined_norm = cluster_freq_norm

# # Laplace smoothing on raw counts (for tie-breaking stability)
# # Build smoothed raw counts (for potential weighting with W_base per position)
# smoothed_raw = {}
# for n in range(1,61):
#     smoothed_raw[n] = LAPLACE + (cluster_freq.get(n,0) if cluster_total_values>0 else global_freq.get(n,0)* (1.0-ALPHA_CLUSTER))
# # normalize smoothed (not strictly necessary but keeps scale)
# max_sm = max(smoothed_raw.values()) or 1
# smoothed_norm = {n: smoothed_raw[n]/max_sm for n in range(1,61)}

# dbg(8, f"[PATCH] exemplo freq_combined_norm 1..10: {[round(freq_combined_norm[n],4) for n in range(1,11)]}")
# dbg(8, f"[PATCH] exemplo smoothed_norm 1..10: {[round(smoothed_norm[n],4) for n in range(1,11)]}")

# # Agora, construir global_weight_factor como antes (mantendo compatibilidade)
# # (usar mean_weights calculado antes)
# w_keys = sorted([k for k in mean_weights.keys() if "w_base" in k.lower() or k.lower().startswith("w_base") or k.lower().startswith("wbase")])
# r_keys = sorted([k for k in mean_weights.keys() if "r_h" in k.lower() or k.lower().startswith("r_h") or "r_h" in k.lower()])

# weight_values = []
# for k in w_keys + r_keys:
#     try:
#         weight_values.append(float(mean_weights[k]))
#     except Exception:
#         continue

# if weight_values:
#     max_abs = max(abs(v) for v in weight_values) or 1.0
#     weight_norm = [v / max_abs for v in weight_values]
#     global_weight_factor = float(np.mean(weight_norm))
# else:
#     global_weight_factor = 0.0

# # Caso você queira usar W_base por posição para ajustar per-posição:
# use_position_weights = True
# pos_weights = {}
# if use_position_weights:
#     # mapear W_base_0..W_base_5 para posições 1..6 (se existirem)
#     for i in range(6):
#         key = next((k for k in mean_weights.keys() if f"w_base_{i}" in k.lower() or f"w_base{ i }" in k.lower()), None)
#         pos_weights[i+1] = float(mean_weights.get(key,0.0)) if key else 0.0

# # Construir number_factor usando freq_combined_norm e global_weight_factor
# number_factor = {}
# for n in range(1,61):
#     base = freq_combined_norm.get(n,0.0)
#     adj = 1.0 + global_weight_factor * (base - 0.5) * 2.0
#     # aplicar leve ajuste posicional: adicionar média das pos_weights (opcional)
#     if use_position_weights:
#         pos_adj = 1.0 + (np.mean(list(pos_weights.values())) / (max_abs or 1.0)) * 0.05  # escala pequena para posicoes
#         adj *= pos_adj
#     number_factor[n] = float(adj)

# # Substituir freq_norm por freq_combined_norm no resto do fluxo
# freq_norm = freq_combined_norm
# # smoothed_norm pode ser utilizado para desempates se desejar
# # --------------------------------------------------------------------------



# # Redefinir freq para manter compatibilidade com o bloco de scoring
# freq = {n: (cluster_freq.get(n, global_freq.get(n, 0))) for n in range(1, 61)}



# # ----------------------------------------------------------
# # 6️⃣ Calcular score final por número
# # ----------------------------------------------------------
# dbg(10, "Calculando score final por número: score = freq_norm * number_factor")

# scores = {n: freq_norm[n] * number_factor[n] for n in range(1, 61)}

# # Normalizar scores para 0..1 para facilitar interpretação
# max_score = max(scores.values()) or 1.0
# scores_norm = {n: scores[n] / max_score for n in scores}

# # Montar DataFrame de resultados
# df_scores = pd.DataFrame({
#     "number": list(scores_norm.keys()),
#     "freq": [freq[n] for n in range(1,61)],
#     "freq_norm": [round(freq_norm[n],6) for n in range(1,61)],
#     "factor": [round(number_factor[n],6) for n in range(1,61)],
#     "score": [round(scores_norm[n],6) for n in range(1,61)]
# }).sort_values(by="score", ascending=False).reset_index(drop=True)

# dbg(10, " - Top 15 números por score:")
# print(df_scores.head(15).to_string(index=False))

# # ----------------------------------------------------------
# # 7️⃣ Gerar palpite final (Top-6) e variações candidatas
# # ----------------------------------------------------------
# dbg(11, "Gerando palpite final (top-6 por score) e 10 candidatos adicionais (greedy com pequenas variações).")

# # Top-6 direto
# top6 = df_scores["number"].iloc[:6].astype(int).tolist()
# dbg(11, f" - Palpite TOP6 (direto): {top6}")

# # Gerar candidatos: combinação greedy que evita repetir exatas sequências anteriores
# # Estratégia simples: gerar candidatos trocando 1,2,3 elementos entre top positions e próximas posições
# candidates = []
# seen_sets = set()

# # função auxiliar para registrar candidato
# def register_candidate(nums):
#     s = tuple(sorted(int(x) for x in nums))
#     if s in seen_sets:
#         return False
#     seen_sets.add(s)
#     candidates.append({"numbers": list(s), "raw": list(nums)})
#     return True

# # registrar top6
# register_candidate(top6)

# # tentar variações: trocar 1 elemento do top6 por itens das posições 7..20
# alt_pool = df_scores["number"].iloc[6:20].astype(int).tolist()
# for a in range(len(top6)):
#     for b in alt_pool[:8]:
#         cand = top6.copy()
#         cand[a] = int(b)
#         register_candidate(cand)
#         if len(candidates) >= 30:
#             break
#     if len(candidates) >= 30:
#         break

# # ordenar candidatos por soma de scores (maior primeiro) — usar a soma dos scores_norm originais
# def candidate_score(nums):
#     return sum(scores_norm[int(x)] for x in nums)

# for c in candidates:
#     c["score_sum"] = candidate_score(c["numbers"])

# candidates = sorted(candidates, key=lambda x: x["score_sum"], reverse=True)

# # salvar candidatos top 20
# df_cand = pd.DataFrame([{"numbers": ",".join(map(str,c["numbers"])), "score_sum": c["score_sum"]} for c in candidates])
# df_cand.to_csv(OUT_CANDIDATES, index=False)
# dbg(11, f" - {len(candidates)} candidatos gerados e salvos em {OUT_CANDIDATES}")

# # salvar top6 como arquivo
# df_top6 = pd.DataFrame([{"numbers": ",".join(map(str,top6)), "method":"top_score", "cluster_consensus": cluster_consensus}])
# df_top6.to_csv(OUT_TOP6, index=False)
# dbg(11, f" - Palpite TOP6 salvo em {OUT_TOP6}")

# # ----------------------------------------------------------
# # 8️⃣ Resumo final e explicações detalhadas (debug)
# # ----------------------------------------------------------
# dbg(12, "Resumo explicativo do cálculo (para conferência):")
# print(f" - cluster_consensus used: {cluster_consensus}")
# print(f" - total concursos usados na frequência: {len(df_hist_sel)}")
# print(f" - top6 numbers: {top6}")
# print("\n - como o score foi calculado (resumo):")
# print("   * freq = contagem absoluta de aparições do número (positions 1..6) dentro do cluster histórico")
# print("   * freq_norm = freq / max_freq (normalizado entre 0..1)")
# print("   * mean_weights -> global_weight_factor: média normalizada dos pesos consolidados (W/R) (escala -1..1)")
# print("   * number_factor[n] = 1 + global_weight_factor * (freq_norm[n] - 0.5) * 2 (ajusta para reforçar números acima da mediana)")
# print("   * score_raw = freq_norm * number_factor")
# print("   * score_norm = score_raw / max(score_raw) (0..1)")

# dbg(13, "Arquivos gerados:")
# print(f" - Candidates CSV: {OUT_CANDIDATES} (lista de combinações candidatas ordenadas por soma de scores)")
# print(f" - Top6 CSV: {OUT_TOP6} (palpite oficial top6)")

# dbg(14, "Fim do BLOCO 6 — palpites gerados com debug detalhado.")





















# # ----------------------------------------------------------
# # 9/6B — Validação determinística focada (usando fórmula mod 0)
# # Teste expandido: prever o concurso 2927 com base no 2926 e testar múltiplas hipóteses de pesos.
# # ----------------------------------------------------------
# import re, math, traceback
# from pathlib import Path
# from collections import Counter

# DBG = dbg

# try:
#     alvo_concurso = 2927
#     prev_concurso = alvo_concurso - 1
#     DBG(15, f"🧩 Iniciando validação determinística — prevendo {alvo_concurso} com base em {prev_concurso}.")

#     # 1️⃣ Colunas e base/alvo
#     cand_num_cols = [c for c in df_hist.columns if "número" in c.lower() or "numero" in c.lower()]
#     cand_num_cols = cand_num_cols[:6]
#     row_prev = df_hist[df_hist["Concurso"] == prev_concurso].iloc[0]
#     row_target = df_hist[df_hist["Concurso"] == alvo_concurso].iloc[0]
#     prev_nums = [int(row_prev[c]) for c in cand_num_cols]
#     target_nums = [int(row_target[c]) for c in cand_num_cols]

#     DBG(15, f" - BASE {prev_concurso}: {prev_nums}")
#     DBG(15, f" - ALVO {alvo_concurso}: {target_nums}")

#     # 2️⃣ Funções auxiliares e fórmula
#     def apply_period_permutation(arr, concurso, p):
#         period_idx = int(np.floor(concurso / p["period_length"]))
#         matrix = p["perm_matrices"].get(period_idx, p["perm_matrices"].get(0))
#         if isinstance(matrix, (list, tuple, np.ndarray)) and len(matrix) == len(arr):
#             return arr[matrix]
#         return arr

#     def fator_drift_temporal(concurso, drift_per_10):
#         return 1.0 + drift_per_10 * np.floor(concurso / 10.0)

#     def fator_decaimento_exp(primos_anterior, ativo, lambda_decay):
#         if not ativo:
#             return 1.0
#         expoente = -lambda_decay * primos_anterior
#         return math.exp(expoente) if expoente > -700 else 0.0

#     def meta_formula_decisao(amp, med, qtd_pares, maior_salto, menor_salto):
#         menor_safe = menor_salto if menor_salto > 0 else 1.0
#         S_RAZAO = maior_salto / menor_safe
#         QTD_PARES_MOD = int(qtd_pares) % 4
#         media_safe = med if med != 0 else 1.0
#         return (amp / media_safe) * QTD_PARES_MOD * S_RAZAO

#     def get_regime_from_fmeta(f_meta, p):
#         if f_meta < p["limite_1_2"]: return 1
#         if f_meta <= p["limite_2_3"]: return 2
#         return 3

#     def predict_from_params(prev_nums, concurso_atual, primos_anterior, regime, params_local):
#         soma_prev = np.sum(prev_nums)
#         media_prev = np.mean(prev_nums)
#         W_L = params_local["W_base"].copy()
#         W_L += fator_drift_temporal(concurso_atual, params_local["drift_per_10"])
#         W_L += (media_prev % 5) * params_local["mod_by_mean_coeff"]
#         if regime == 3:
#             W_L *= fator_decaimento_exp(primos_anterior, True, params_local["lambda_decay"])
#         R_H = params_local["R_H"]
#         palpite = (soma_prev + W_L - R_H) % 60 + 1
#         palpite = np.round(palpite).astype(int)
#         palpite = np.clip(palpite, 1, 60)
#         palpite = apply_period_permutation(palpite - 1, int(concurso_atual), params_local) + 1
#         return palpite.astype(int)

#     # 3️⃣ Detectar colunas de pesos
#     peso_cols_w = sorted([c for c in df_hist.columns if re.search(r'(?i)^w[_\-\s]?base[_\-\s]?\d', c)])
#     peso_cols_r = sorted([c for c in df_hist.columns if re.search(r'(?i)^r[_\-\s]?h[_\-\s]?\d', c)])
#     DBG(15, f" - peso_cols_w: {peso_cols_w}")
#     DBG(15, f" - peso_cols_r: {peso_cols_r}")

#     # 4️⃣ Encontrar candidatos equivalentes
#     df_prev = df_hist.loc[df_hist["Concurso"] < alvo_concurso].copy()
#     mask_valid = ~df_prev[peso_cols_w + peso_cols_r].isna().any(axis=1)
#     df_valid = df_prev[mask_valid].copy()

#     row_alvo = df_hist.loc[df_hist["Concurso"] == alvo_concurso].iloc[0]
#     target_w_vals = [float(row_alvo.get(col, 0)) for col in peso_cols_w[:6]]
#     target_r_vals = [float(row_alvo.get(col, 0)) for col in peso_cols_r[:6]]

#     matches_by_pos, counter = {}, Counter()
#     for i in range(6):
#         w_col, r_col = peso_cols_w[i], peso_cols_r[i]
#         mw = df_valid.loc[df_valid[w_col] == target_w_vals[i], "Concurso"].astype(int).tolist()
#         mr = df_valid.loc[df_valid[r_col] == target_r_vals[i], "Concurso"].astype(int).tolist()
#         matches_by_pos[i] = {"w": mw, "r": mr}
#         counter.update(mw); counter.update(mr)

#     heavy_candidates = [c for c, cnt in counter.items() if cnt >= 2]
#     DBG(15, f" - {len(heavy_candidates)} candidatos com >=2 coincidências: {heavy_candidates[:10]}...")

#     # 5️⃣ Teste expandido de hipóteses
#     resultados_teste = []
#     if heavy_candidates:
#         DBG(15, f"🧪 Testando {len(heavy_candidates)} hipóteses de pesos...")
#         for ctest in heavy_candidates:
#             pesos_w_ctest = [float(df_hist.loc[df_hist["Concurso"]==ctest, col].iloc[0]) for col in peso_cols_w[:6]]
#             pesos_r_ctest = [float(df_hist.loc[df_hist["Concurso"]==ctest, col].iloc[0]) for col in peso_cols_r[:6]]
#             params_local_ctest = {
#                 "W_base": np.array(pesos_w_ctest),
#                 "R_H": np.array(pesos_r_ctest),
#                 "lambda_decay": 0.01,
#                 "mod_by_mean_coeff": 1.0,
#                 "drift_per_10": 0.02,
#                 "limite_1_2": 2.5,
#                 "limite_2_3": 5.0,
#                 "period_length": 100,
#                 "perm_matrices": {0: np.array([0,1,2,3,4,5])}
#             }

#             amp = float(row_prev.get("Amplitude_Dezenas", 0))
#             med = float(row_prev.get("Média Aritmética", 0))
#             qpares = int(row_prev.get("Números Pares", 0))
#             max_salto = float(row_prev.get("Maior_Salto_Numerico", 1))
#             min_salto = float(row_prev.get("Menor_Salto_Numerico", 1))
#             primos_prev = int(row_prev.get("Números Primos", 0))
#             f_meta = meta_formula_decisao(amp, med, qpares, max_salto, min_salto)
#             regime = get_regime_from_fmeta(f_meta, params_local_ctest)

#             palpite_ctest = predict_from_params(np.array(prev_nums), alvo_concurso, primos_prev, regime, params_local_ctest)
#             acertos_ctest = np.sum(np.isin(palpite_ctest, target_nums))
#             resultados_teste.append({
#                 "Concurso_Base": ctest,
#                 "Acertos": int(acertos_ctest),
#                 "Palpite": palpite_ctest.tolist()
#             })
#             DBG(15, f"   > {ctest}: {palpite_ctest.tolist()} -> {acertos_ctest}/6")

#         df_tests = pd.DataFrame(resultados_teste).sort_values("Acertos", ascending=False)
#         OUT_TESTS = BASE_DIR / "prediction_formula_all_candidates.csv"
#         df_tests.to_csv(OUT_TESTS, index=False)
#         DBG(15, f"🧾 Resultados salvos em {OUT_TESTS}")



#         # ============================================================
#         # 🧮 Agrupamento por desempenho e posição (Etapa 2)
#         # ============================================================
#         try:
#             DBG(15, "📊 Iniciando agrupamento por desempenho e posição...")

#             # Carrega o arquivo salvo (garantia)
#             df_tests = pd.read_csv(OUT_TESTS)

#             # Expande posições acertadas
#             pos_hits = []
#             for _, row in df_tests.iterrows():
#                 palpite = np.array(eval(row["Palpite"]))
#                 hits = [i+1 for i, p in enumerate(palpite) if p in target_nums]
#                 pos_hits.append(hits)
#             df_tests["Posicoes_Certas"] = pos_hits

#             # Agrupa por número de acertos
#             grupos = df_tests.groupby("Acertos")

#             DBG(15, "📈 Resumo geral de acertos:")
#             for ac, grp in grupos:
#                 DBG(15, f"   {ac} acertos -> {len(grp)} concursos")
#                 # Subagrupamento por posição
#                 pos_counter = Counter()
#                 for hits in grp["Posicoes_Certas"]:
#                     for pos in hits:
#                         pos_counter[pos] += 1
#                 if pos_counter:
#                     pos_summary = ", ".join([f"pos{p}: {c}" for p, c in sorted(pos_counter.items())])
#                     DBG(15, f"      ▶ Distribuição de posições: {pos_summary}")
#                 else:
#                     DBG(15, "      ▶ Nenhuma posição correta neste grupo.")

#             # Salva o agrupamento
#             OUT_GRP = BASE_DIR / "prediction_formula_grouped.csv"
#             df_tests.to_csv(OUT_GRP, index=False)
#             DBG(15, f"💾 Agrupamento completo salvo em {OUT_GRP}")

#         except Exception:
#             DBG(99, "❌ Erro durante agrupamento por desempenho:")
#             traceback.print_exc()



#         # Escolhe o melhor
#         best_row = df_tests.iloc[0]
#         chosen_candidate = int(best_row["Concurso_Base"])

#         # Pesos do melhor candidato
#         pesos_w = [float(df_hist.loc[df_hist["Concurso"]==chosen_candidate, c].iloc[0]) for c in peso_cols_w[:6]]
#         pesos_r = [float(df_hist.loc[df_hist["Concurso"]==chosen_candidate, c].iloc[0]) for c in peso_cols_r[:6]]

#         # Pesos do concurso alvo (2927)
#         alvo_w = [float(row_alvo.get(c, 0)) for c in peso_cols_w[:6]]
#         alvo_r = [float(row_alvo.get(c, 0)) for c in peso_cols_r[:6]]

#         origem_pesos = f"pesos do concurso {chosen_candidate} (melhor de {len(heavy_candidates)})"
#         DBG(15, f"🏆 Melhor candidato: {chosen_candidate} -> {best_row['Acertos']}/6")
#         DBG(15, f"✅ Escolhido exato: {chosen_candidate}")
#         DBG(15, f" - Origem dos pesos: {origem_pesos}")
#         DBG(15, f" - Comparação de pesos W e R (Base {chosen_candidate} | Alvo {alvo_concurso}):")

#         # Mostrar comparação lado a lado e status IGUAL/DIFERENTE
#         for i, (w_base, w_alvo, r_base, r_alvo) in enumerate(zip(pesos_w, alvo_w, pesos_r, alvo_r)):
#             status_w = "IGUAL" if w_base == w_alvo else "DIFERENTE"
#             status_r = "IGUAL" if r_base == r_alvo else "DIFERENTE"
#             DBG(15, f"   W{i}: {w_base:.6f} | {w_alvo:.6f} -> {status_w}    "
#                     f"R{i}: {r_base:.6f} | {r_alvo:.6f} -> {status_r}")

#         # Criar params_local usando os pesos do melhor candidato
#         params_local = {
#             "W_base": np.array(pesos_w),
#             "R_H": np.array(pesos_r),
#             "lambda_decay": 0.01,
#             "mod_by_mean_coeff": 1.0,
#             "drift_per_10": 0.02,
#             "limite_1_2": 2.5,
#             "limite_2_3": 5.0,
#             "period_length": 100,
#             "perm_matrices": {0: np.array([0,1,2,3,4,5])}
#         }

#         # Recalcular f_meta e regime
#         amp = float(row_prev.get("Amplitude_Dezenas", 0))
#         med = float(row_prev.get("Média Aritmética", 0))
#         qpares = int(row_prev.get("Números Pares", 0))
#         max_salto = float(row_prev.get("Maior_Salto_Numerico", 1))
#         min_salto = float(row_prev.get("Menor_Salto_Numerico", 1))
#         f_meta = meta_formula_decisao(amp, med, qpares, max_salto, min_salto)
#         regime = get_regime_from_fmeta(f_meta, params_local)

#         DBG(15, f" - f_meta={f_meta:.4f}, regime={regime}")

#         # Previsão final
#         palpite = predict_from_params(np.array(prev_nums), alvo_concurso, primos_prev, regime, params_local)
#         acertos = np.sum(np.isin(palpite, target_nums))

#         DBG(17, f"🎯 Palpite final com melhor candidato ({chosen_candidate}): {palpite.tolist()} -> {acertos}/6")
#         DBG(18, "✅ Validação completa concluída.")

# except Exception:
#     DBG(99, "❌ Erro durante validação determinística:")
#     traceback.print_exc()





# #aki pra cima ta certop


































































# # ============================================================
# # 🧭 BLOCO 6-C — Comparativo temporal e correlação entre grupos (debug detalhado)
# # ============================================================
# try:
#     DBG(17, "🕰️ [BLOCO6-C] Iniciando comparação temporal e de padrões determinísticos...")

#     # Caminhos e carregamento de dados
#     OUT_GROUPED = BASE_DIR / "prediction_formula_grouped.csv"
#     df_grouped = pd.read_csv(OUT_GROUPED)
#     DBG(17, f"[BLOCO6-C] df_grouped carregado com {len(df_grouped)} linhas")

#     # Como historico.xlsx não existe, continuamos com o CSV gerado anteriormente
#     df_hist = df_grouped.copy()
#     DBG(17, f"[BLOCO6-C] df_hist copiado de df_grouped com {len(df_hist)} linhas")

#     # ============================================================
#     # 🔧 Normalizar nomes de colunas para minúsculas
#     # ============================================================
#     df_hist.columns = [c.strip().lower() for c in df_hist.columns]
#     df_grouped.columns = [c.strip().lower() for c in df_grouped.columns]
#     DBG(17, f"[BLOCO6-C] Colunas df_hist: {df_hist.columns.tolist()}")
#     DBG(17, f"[BLOCO6-C] Colunas df_grouped: {df_grouped.columns.tolist()}")

#     # ============================================================
#     # 🔎 1. Definir colunas fixas para comparação
#     # ============================================================
#     VALUE_COLS_RAW = [
#         "premio_alto","acumulou_flag","acum_3x","prev_acum","primeiro_apos_ganho",
#         "valor_acumulado","estimativa_premio_acumulado","valor_arrecadado"
#     ]

#     TIME_COLS_RAW = [
#         "ano","mes","dia","diadasemana","numerosemanaiso","trimestre","semestre","diadoano","finaldesemana",
#         "paridadedodia","semanadomes","semanadoano","bimestre","quadrimestre","diadotrimestre","diadosemestre",
#         "diasrestantesano","diaespecialano","idadedalua","fasedalua","angulolunar","distancialua_km","signosolar",
#         "percentualiluminado","energialunar","elementozodiacal","polaridadezodiacal","feriadobrasil",
#         "diasateproximoferiado","diaespecialmundial","feriado_nacional","diasemananum","numerodianoano",
#         "dia_juliano","ano_bissexto","diaastronomico"
#     ]

#     time_cols = [c for c in TIME_COLS_RAW if c in df_hist.columns]
#     val_cols = [c for c in VALUE_COLS_RAW if c in df_hist.columns]

#     DBG(17, f"[BLOCO6-C] Colunas temporais detectadas ({len(time_cols)}): {time_cols[:8]}{'...' if len(time_cols)>8 else ''}")
#     DBG(17, f"[BLOCO6-C] Colunas de valor detectadas ({len(val_cols)}): {val_cols}")

#     # ============================================================
#     # ⚙️ 2. Preparar dados para análise
#     # ============================================================
#     from sklearn.preprocessing import MinMaxScaler
#     scaler = MinMaxScaler()
#     df_norm = df_hist.copy()

#     for col in time_cols + val_cols:
#         try:
#             if pd.api.types.is_numeric_dtype(df_hist[col]):
#                 df_norm[col] = scaler.fit_transform(df_hist[[col]])
#             else:
#                 df_norm[col] = pd.factorize(df_hist[col])[0] / max(1, len(df_hist))
#         except Exception as e:
#             DBG(99, f"[BLOCO6-C] ⚠️ Falha ao normalizar coluna {col}: {e}")
#             df_norm[col] = 0.0

#     DBG(17, f"[BLOCO6-C] df_norm preparado")

#     # ============================================================
#     # 🎯 3. Selecionar concursos com bom desempenho (≥2 acertos)
#     # ============================================================
#     acertos_col = "acertos" if "acertos" in df_grouped.columns else df_grouped.columns[0]
#     DBG(17, f"[BLOCO6-C] Usando coluna de acertos: {acertos_col}")

#     df_validos = df_grouped[df_grouped[acertos_col] >= 2].copy()
#     DBG(17, f"[BLOCO6-C] df_validos possui {len(df_validos)} concursos com ≥2 acertos")

#     if df_validos.empty:
#         DBG(17, "[BLOCO6-C] Nenhum concurso válido. Encerrando bloco.")
#     else:
#         resultados_temporais = []

#         # ============================================================
#         # 🧮 4. Calcular similaridades entre contextos temporais
#         # ============================================================
#         concurso_col = next((c for c in df_hist.columns if "concurso" in c), None)
#         if concurso_col is None:
#             DBG(99, "[BLOCO6-C] ❌ Nenhuma coluna 'concurso' encontrada em df_hist")
#             raise KeyError("Coluna 'concurso' não encontrada!")

#         DBG(17, f"[BLOCO6-C] Coluna usada para concurso: {concurso_col}")

#         for idx, row in df_validos.iterrows():
#             concurso_id = row.get(concurso_col)
#             DBG(17, f"[BLOCO6-C] Processando linha {idx}, concurso_id={concurso_id}")

#             if concurso_id not in df_hist[concurso_col].values:
#                 DBG(17, f"[BLOCO6-C] Concurso {concurso_id} não encontrado em df_hist, pulando")
#                 continue

#             # Vetor base
#             try:
#                 base_vec = df_norm.loc[df_norm[concurso_col] == concurso_id, time_cols + val_cols].values[0]
#             except Exception as e:
#                 DBG(99, f"[BLOCO6-C] Erro ao criar base_vec para concurso {concurso_id}: {e}")
#                 continue

#             distancias = []

#             for _, cand in df_norm.iterrows():
#                 if cand[concurso_col] == concurso_id:
#                     continue
#                 cand_vec = cand[time_cols + val_cols].values
#                 dist = np.linalg.norm(base_vec - cand_vec)
#                 distancias.append((cand[concurso_col], dist))

#             distancias.sort(key=lambda x: x[1])
#             proximos = distancias[:5]

#             DBG(17, f"[BLOCO6-C] Concurso {concurso_id} — 5 mais próximos:")
#             for c, d in proximos:
#                 DBG(17, f"      • {c} → distância={d:.4f}")
#                 resultados_temporais.append({
#                     "concurso": concurso_id,
#                     "conc_prox": c,
#                     "dist": round(d, 6)
#                 })

#         # ============================================================
#         # 💾 5. Salvar resultados
#         # ============================================================
#         if resultados_temporais:
#             OUT_TEMP = BASE_DIR / "prediction_formula_temporal_similarity.csv"
#             pd.DataFrame(resultados_temporais).to_csv(OUT_TEMP, index=False)
#             DBG(17, f"[BLOCO6-C] Similaridades salvas em {OUT_TEMP}")




#             # ============================================================
#             # 🌕 BLOCO 6-D — Análise determinística explicativa (Etapa 3)
#             # ============================================================
#             try:
#                 DBG(17, "🔍 [BLOCO6-D] Iniciando análise determinística explicativa...")

#                 OUT_TEMP = BASE_DIR / "prediction_formula_temporal_similarity.csv"
#                 if not OUT_TEMP.exists():
#                     DBG(99, f"[BLOCO6-D] ❌ Arquivo {OUT_TEMP.name} não encontrado. Abortando Etapa 3.")
#                 else:
#                     df_sim = pd.read_csv(OUT_TEMP)
#                     DBG(17, f"[BLOCO6-D] df_sim carregado com {len(df_sim)} pares de similaridade.")

#                     # Normaliza colunas do histórico
#                     df_hist.columns = [c.strip().lower() for c in df_hist.columns]
#                     concurso_col = next((c for c in df_hist.columns if "concurso" in c), None)

#                     # =============================
#                     # ⚙️ 1. Preparar colunas relevantes
#                     # =============================
#                     analise_cols = [c for c in VALUE_COLS_RAW + TIME_COLS_RAW if c in df_hist.columns]
#                     DBG(17, f"[BLOCO6-D] {len(analise_cols)} colunas de análise detectadas.")

#                     # =============================
#                     # 🧩 2. Montar pares e calcular correlações
#                     # =============================
#                     resultados_exp = []
#                     for idx, row in df_sim.iterrows():
#                         c1 = row["concurso"]
#                         c2 = row["conc_prox"]
#                         dist = row["dist"]

#                         try:
#                             base = df_hist.loc[df_hist[concurso_col] == c1, analise_cols].iloc[0]
#                             prox = df_hist.loc[df_hist[concurso_col] == c2, analise_cols].iloc[0]
#                         except Exception as e:
#                             DBG(99, f"[BLOCO6-D] Falha ao acessar pares {c1} e {c2}: {e}")
#                             continue

#                         iguais = []
#                         similares = []
#                         difs = []

#                         for col in analise_cols:
#                             v1, v2 = base[col], prox[col]

#                             # Igual exato
#                             if pd.isna(v1) or pd.isna(v2):
#                                 continue
#                             elif v1 == v2:
#                                 iguais.append(col)
#                             elif isinstance(v1, (int, float)) and isinstance(v2, (int, float)):
#                                 diff = abs(v1 - v2)
#                                 if diff < 0.05:  # margem de 5% de diferença
#                                     similares.append(col)
#                                 else:
#                                     difs.append(col)
#                             else:
#                                 difs.append(col)

#                         resultados_exp.append({
#                             "concurso": c1,
#                             "conc_prox": c2,
#                             "dist": round(dist, 6),
#                             "iguais": ", ".join(iguais),
#                             "similares": ", ".join(similares),
#                             "diferentes": ", ".join(difs)
#                         })

#                         DBG(17, f"[BLOCO6-D] Comparado {c1} ↔ {c2} | iguais={len(iguais)} similares={len(similares)} difs={len(difs)}")

#                     # =============================
#                     # 🧮 3. Análise agregada e padrões comuns
#                     # =============================
#                     df_exp = pd.DataFrame(resultados_exp)
#                     DBG(17, f"[BLOCO6-D] Total de comparações analisadas: {len(df_exp)}")

#                     # Identificar padrões repetidos (colunas que aparecem frequentemente como iguais)
#                     all_cols = []
#                     for lista in df_exp["iguais"]:
#                         all_cols.extend(lista.split(", "))
#                     freq = pd.Series(all_cols).value_counts().reset_index()
#                     freq.columns = ["coluna", "ocorrencias"]

#                     DBG(17, f"[BLOCO6-D] Top 10 colunas mais frequentemente idênticas:")
#                     for _, r in freq.head(10).iterrows():
#                         DBG(17, f"      • {r['coluna']:<30} {r['ocorrencias']}x")

#                     # =============================
#                     # 💾 4. Salvar relatórios
#                     # =============================
#                     OUT_EXP = BASE_DIR / "prediction_formula_deterministic_explained.csv"
#                     df_exp.to_csv(OUT_EXP, index=False)
#                     DBG(17, f"[BLOCO6-D] Relatório detalhado salvo em {OUT_EXP}")

#                     OUT_FREQ = BASE_DIR / "prediction_formula_feature_frequency.csv"
#                     freq.to_csv(OUT_FREQ, index=False)
#                     DBG(17, f"[BLOCO6-D] Frequências salvas em {OUT_FREQ}")

#                     # =============================
#                     # 🌙 5. Comparação final com base/alvo
#                     # =============================
#                     alvo_base_ids = [2926, 2927]
#                     df_alvo = df_hist[df_hist[concurso_col].isin(alvo_base_ids)].copy()

#                     if not df_alvo.empty:
#                         DBG(17, f"[BLOCO6-D] Comparando padrões com concursos base/alvo {alvo_base_ids}...")
#                         for _, row in df_alvo.iterrows():
#                             c_id = row[concurso_col]
#                             matches = df_exp[(df_exp["conc_prox"] == c_id) | (df_exp["concurso"] == c_id)]
#                             DBG(17, f"   • Concurso {c_id} tem {len(matches)} correlações diretas encontradas.")
#                     else:
#                         DBG(17, f"[BLOCO6-D] Nenhum dado encontrado para base/alvo {alvo_base_ids}.")

#             except Exception as e:
#                 DBG(99, f"❌ [BLOCO6-D] Erro durante análise determinística: {e}")
#                 traceback.print_exc()




# except Exception as e:
#     DBG(99, f"❌ [BLOCO6-C] Erro durante comparação temporal: {e}")
#     traceback.print_exc()














# # ==========================================================
# # [BLOCO6-C] ETAPA A — ANÁLISE DETALHADA DAS COLUNAS HISTÓRICAS
# # ==========================================================
# print("[BLOCO6 DEBUG 16] [BLOCO6-C] 📘 Iniciando leitura detalhada do histórico determinístico...")

# import pandas as pd
# import os

# caminho_hist = os.path.join("Dados_mega_formulas", "mega_historico_completo.xlsx")

# if os.path.exists(caminho_hist):
#     try:
#         df_hist = pd.read_excel(caminho_hist)
#         print(f"[BLOCO6 DEBUG 16] [BLOCO6-C] mega_historico_completo.xlsx carregado com {len(df_hist)} linhas e {len(df_hist.columns)} colunas.")
#         print(f"[BLOCO6 DEBUG 16] [BLOCO6-C] 🔍 Colunas disponíveis: {list(df_hist.columns)}")
#     except Exception as e:
#         print(f"[BLOCO6 DEBUG 16] [BLOCO6-C] ❌ Erro ao ler mega_historico_completo.xlsx: {e}")
#         df_hist = pd.DataFrame()
# else:
#     print(f"[BLOCO6 DEBUG 16] [BLOCO6-C] ⚠️ mega_historico_completo.xlsx não encontrado — seguiremos com fallback.")
#     df_hist = pd.DataFrame()

# # ==========================================================
# # Mapeamento de categorias de colunas
# # ==========================================================
# if not df_hist.empty:
#     print("[BLOCO6 DEBUG 16] [BLOCO6-C] 🔎 Mapeando categorias de colunas...")

#     # Colunas temporais / astronômicas (determinísticas)
#     time_cols = [c for c in df_hist.columns if any(k in c.lower() for k in [
#         "data", "dia", "mes", "ano", "semana", "trimestre", "semestre",
#         "fasedalua", "signo", "elemento", "polaridade", "feriado",
#         "idade_lua", "energia", "juliano"
#     ])]

#     # Colunas de valores numéricos
#     val_cols = [c for c in df_hist.columns if any(k in c.lower() for k in [
#         "valor", "premio", "acum", "arrecadacao", "estimativa"
#     ])]

#     # Colunas de pesos e relações históricas
#     weight_cols = [c for c in df_hist.columns if any(k in c.lower() for k in [
#         "peso", "w_base", "rh_", "coef", "corr", "media", "desvio"
#     ])]

#     # Exibir resumos de detecção
#     print(f"[BLOCO6 DEBUG 16] [BLOCO6-C] time_cols detected ({len(time_cols)}): {time_cols}")
#     print(f"[BLOCO6 DEBUG 16] [BLOCO6-C] val_cols detected ({len(val_cols)}): {val_cols}")
#     print(f"[BLOCO6 DEBUG 16] [BLOCO6-C] weight_cols detected ({len(weight_cols)}): {weight_cols}")

#     # Consolidar colunas para análise final
#     analise_cols = list(set(
#         ["palpite", "posicoes_certas", "concurso_base", "acertos"] +
#         time_cols + val_cols + weight_cols
#     ))

#     print(f"[BLOCO6 DEBUG 16] [BLOCO6-C] analise_cols final ({len(analise_cols)}): {analise_cols}")
# else:
#     print("[BLOCO6 DEBUG 16] [BLOCO6-C] ⚠️ DataFrame vazio — nenhuma coluna detectada.")















# # ============================================================
# # 🧭 BLOCO 6-C — Comparativo temporal e correlação entre grupos
# # Versão consolidada com pré-processamento Etapa A
# # ============================================================
# try:
#     import os
#     import re
#     import numpy as np
#     import pandas as pd
#     import traceback
#     from pathlib import Path

#     DBG(17, "🕰️ [BLOCO6-C] Iniciando comparação temporal e de padrões determinísticos (versão consolidada)...")

#     LAST_N_PRINTS = 5      # mostrar apenas as últimas N linhas por grupo no terminal
#     MAX_ANALYSE_COLS = 120 # limite defensivo

#     # ==========================================================
#     # 📘 ETAPA A — Leitura detalhada do histórico determinístico
#     # ==========================================================
#     caminho_hist = os.path.join("Dados_mega_formulas", "mega_historico_completo.xlsx")
#     if os.path.exists(caminho_hist):
#         try:
#             df_hist = pd.read_excel(caminho_hist)
#             DBG(17, f"[BLOCO6-C] mega_historico_completo.xlsx carregado com {len(df_hist)} linhas e {len(df_hist.columns)} colunas.")
#             DBG(17, f"[BLOCO6-C] 🔍 Colunas disponíveis: {list(df_hist.columns)}")
#         except Exception as e:
#             DBG(99, f"[BLOCO6-C] ❌ Erro ao ler mega_historico_completo.xlsx: {e}")
#             df_hist = pd.DataFrame()
#     else:
#         DBG(17, f"[BLOCO6-C] ⚠️ mega_historico_completo.xlsx não encontrado — seguiremos com fallback.")
#         df_hist = pd.DataFrame()

#     # ==========================================================
#     # 🔎 Mapeamento de categorias de colunas
#     # ==========================================================
#     if not df_hist.empty:
#         # time_cols = [c for c in df_hist.columns if any(k in c.lower() for k in [
#         #     "data", "dia", "mes", "ano", "semana", "trimestre", "semestre",
#         #     "fasedalua", "signo", "elemento", "polaridade", "feriado",
#         #     "idade_lua", "energia", "juliano"
#         # ])]

#         # val_cols = [c for c in df_hist.columns if any(k in c.lower() for k in [
#         #     "valor", "premio", "acum", "arrecadacao", "estimativa"
#         # ])]

#         # weight_cols = [c for c in df_hist.columns if any(k in c.lower() for k in [
#         #     "peso", "w_base", "rh_", "coef", "corr", "media", "desvio"
#         # ])]

#         # DBG(17, f"[BLOCO6-C] time_cols detected ({len(time_cols)}): {time_cols}")
#         # DBG(17, f"[BLOCO6-C] val_cols detected ({len(val_cols)}): {val_cols}")
#         # DBG(17, f"[BLOCO6-C] weight_cols detected ({len(weight_cols)}): {weight_cols}")

#         # analise_cols = list(set(
#         #     ["palpite", "posicoes_certas", "concurso_base", "acertos"] +
#         #     time_cols + val_cols + weight_cols
#         # ))

#         # DBG(17, f"[BLOCO6-C] analise_cols final ({len(analise_cols)}): {analise_cols}")

#             # --- Seleção das colunas determinísticas (ajustada: ignora pesos do alvo) ---
#         time_cols = [c for c in df_hist.columns if any(k in c.lower() for k in [
#             "data", "dia", "mes", "ano", "semana", "trimestre", "semestre",
#             "fasedalua", "signo", "elemento", "polaridade", "feriado",
#             "idade_lua", "energia", "juliano", "tempo"
#         ])]

#         val_cols = [c for c in df_hist.columns if any(k in c.lower() for k in [
#             "valor", "premio", "acum", "arrecadacao", "estimativa"
#         ])]

#         weight_cols = [c for c in df_hist.columns if c.lower().startswith("w_base_")]

#         # Remover pesos (não comparar W_base_* no alvo)
#         ignore_cols = set(weight_cols)

#         # Colunas principais + determinísticas, sem pesos
#         analise_cols = sorted(set(
#             ["palpite", "posicoes_certas", "concurso_base", "acertos"] +
#             time_cols + val_cols
#         ) - ignore_cols)

#         DBG(17, f"[BLOCO6-C] Campos determinísticos para comparação (sem pesos): {len(analise_cols)} colunas")
#         DBG(17, f"[BLOCO6-C] Exemplo de colunas: {analise_cols[:10]}")

#     else:
#         DBG(17, "[BLOCO6-C] ⚠️ DataFrame vazio — nenhuma coluna detectada.")
#         raise RuntimeError("Histórico determinístico vazio")

#     # ==========================================================
#     # 📂 Leitura do arquivo de grupos (mantém caminho original)
#     # ==========================================================
#     OUT_GROUPED = BASE_DIR / "prediction_formula_grouped.csv"
#     if not OUT_GROUPED.exists():
#         DBG(99, f"[BLOCO6-C] ❌ Arquivo {OUT_GROUPED} não encontrado. Abortando bloco.")
#         raise FileNotFoundError(OUT_GROUPED)

#     df_grouped = pd.read_csv(OUT_GROUPED)
#     DBG(17, f"[BLOCO6-C] df_grouped carregado com {len(df_grouped)} linhas")

#     # ==========================================================
#     # 🧩 Comparação determinística entre concursos
#     # ==========================================================
#     concurso_col = next((c for c in df_hist.columns if "concurso" in c.lower()), None)
#     if not concurso_col:
#         concurso_col = "concurso_base"

#     acertos_col = next((c for c in df_grouped.columns if "acert" in c.lower()), None) or "acertos"

#     DBG(17, f"[BLOCO6-C] usando concurso_col='{concurso_col}' e acertos_col='{acertos_col}'")

#     # Função de comparação: 1 igual já conta como similaridade
#     def compare_vals(a, b):
#         if pd.isna(a) and pd.isna(b):
#             return "igual", 0.0
#         if pd.isna(a) or pd.isna(b):
#             return "dif", None
#         try:
#             a_num = float(a); b_num = float(b)
#             if np.isclose(a_num, b_num, rtol=1e-9, atol=1e-12):
#                 return "igual", 0.0
#             denom = max(abs(a_num), abs(b_num), 1.0)
#             diff_rel = abs(a_num - b_num) / denom
#             if diff_rel < 0.05:
#                 return "similar", diff_rel
#             return "dif", diff_rel
#         except Exception:
#             a_s = str(a).strip().lower()
#             b_s = str(b).strip().lower()
#             if a_s == b_s:
#                 return "igual", 0.0
#             a_tok = a_s.split()[0] if a_s else ""
#             b_tok = b_s.split()[0] if b_s else ""
#             if a_tok and a_tok == b_tok:
#                 return "similar", None
#             return "dif", None

#     # Containers
#     details_rows, summary_rows, full_log_lines = [], [], []

#     acerto_values = sorted([v for v in df_grouped[acertos_col].unique() if pd.notna(v)])
#     groups_to_process = [int(v) for v in acerto_values if int(v) >= 1]

#     if not groups_to_process:
#         DBG(17, "[BLOCO6-C] Nenhum grupo com acertos >=1 encontrado. Encerrando bloco.")
#     else:
#         for ac in groups_to_process:
#             df_grp = df_grouped[df_grouped[acertos_col] == ac].copy()
#             DBG(17, f"[BLOCO6-C] → Processando grupo com {ac} acerto(s): {len(df_grp)} concursos")
#             if df_grp.empty:
#                 continue

#             # extrai concursos
#             if 'concurso' in df_grp.columns:
#                 concurso_ids = [int(x) for x in df_grp['concurso'].dropna().tolist()]
#             elif 'concurso_base' in df_grp.columns:
#                 concurso_ids = [int(x) for x in df_grp['concurso_base'].dropna().tolist()]
#             else:
#                 continue

#             group_print_lines = []
#             for a_id in concurso_ids:
#                 row_a = df_hist.loc[df_hist[concurso_col] == a_id]
#                 if row_a.empty: continue
#                 row_a = row_a.iloc[0]

#                 for b_id in concurso_ids:
#                     if b_id == a_id: continue
#                     row_b = df_hist.loc[df_hist[concurso_col] == b_id]
#                     if row_b.empty: continue
#                     row_b = row_b.iloc[0]

#                     header = f"[BLOCO6-C] Comparando {a_id} ↔ {b_id} (grupo {ac} acertos)"
#                     group_print_lines.append(header)
#                     full_log_lines.append(header)

#                     iguais = similares = difs = total_cols = 0
#                     for col in analise_cols:
#                         val_a = row_a.get(col, None)
#                         val_b = row_b.get(col, None)
#                         cmp_type, diff = compare_vals(val_a, val_b)
#                         total_cols += 1
#                         if cmp_type == "igual": iguais += 1
#                         elif cmp_type == "similar": similares += 1
#                         else: difs += 1

#                         line = f"A: {col} : {val_a} | B: {col} : {val_b}  => {cmp_type.upper()}"
#                         if isinstance(diff, float): line += f" (diff={diff:.6f})"
#                         full_log_lines.append(line)
#                         group_print_lines.append(line)

#                         details_rows.append({
#                             "grupo_acertos": ac,
#                             "concurso_a": a_id,
#                             "concurso_b": b_id,
#                             "coluna": col,
#                             "val_a": val_a,
#                             "val_b": val_b,
#                             "cmp": cmp_type,
#                             "diff": diff
#                         })

#                     summary_rows.append({
#                         "grupo_acertos": ac,
#                         "concurso_a": a_id,
#                         "concurso_b": b_id,
#                         "iguais": iguais,
#                         "similares": similares,
#                         "diferentes": difs,
#                         "total_colunas": total_cols
#                     })

#             if group_print_lines:
#                 DBG(17, f"[BLOCO6-C] (mostrar apenas últimos {LAST_N_PRINTS} linhas do grupo {ac})")
#                 for ln in group_print_lines[-LAST_N_PRINTS:]:
#                     DBG(17, ln)

#     # ==========================================================
#     # 💾 Saída: CSVs e Log completo
#     # ==========================================================
#     if details_rows:
#         pd.DataFrame(details_rows).to_csv(BASE_DIR / "prediction_formula_deterministic_pairs_detailed.csv", index=False, encoding="utf-8-sig")
#         DBG(17, "[BLOCO6-C] 💾 Detalhes completos salvos.")
#     if summary_rows:
#         pd.DataFrame(summary_rows).to_csv(BASE_DIR / "prediction_formula_deterministic_pairs_summary.csv", index=False, encoding="utf-8-sig")
#         DBG(17, "[BLOCO6-C] 💾 Resumo por par salvo.")
#     if full_log_lines:
#         with open(BASE_DIR / "prediction_formula_deterministic_full_log.txt", "w", encoding="utf-8") as f:
#             f.write("\n".join(full_log_lines))
#         DBG(17, "[BLOCO6-C] 💾 Log completo salvo.")

#     DBG(17, "[BLOCO6-C] ✅ Comparação determinística finalizada.")

# except Exception as e:
#     DBG(99, f"❌ [BLOCO6-C] Erro durante comparação temporal/determinística: {e}")
#     traceback.print_exc()














# # ==========================================================
# # 🧠 BLOCO6-D — Similaridade Determinística (Etapa B1 — Revisada)
# # ==========================================================
# try:
#     DBG(18, "\n" + "=" * 80)
#     DBG(18, f"BLOCO6-D  - Etapa B1 ] 🔮 INICIANDO Etapa B1 — Similaridade Determinística (alvo={alvo_concurso})")
#     DBG(18, "=" * 80)

#     # --- 1️⃣ Verificação de pré-condições ---
#     if 'df_hist' not in locals() or df_hist.empty:
#         raise RuntimeError("BLOCO6-D  - Etapa B1 ] ❌ df_hist inexistente ou vazio! Verifique a Etapa A.")
#     if 'alvo_concurso' not in locals():
#         raise RuntimeError("BLOCO6-D  - Etapa B1 ] ❌ Variável 'alvo_concurso' não definida antes da Etapa B1.")
#     if alvo_concurso not in df_hist["Concurso"].values:
#         raise RuntimeError(f"BLOCO6-D  - Etapa B1 ] ❌ Concurso alvo {alvo_concurso} não encontrado no histórico!")

#     # --- 2️⃣ Lista de campos determinísticos válidos ---
#     campos_deterministicos = [
#         "Ano", "Mes", "Dia", "DiaDaSemana", "NumeroSemanaISO", "Trimestre", "Semestre",
#         "AnoBissexto", "DiaDoAno", "FinalDeSemana", "ParidadeDoDia", "DiaDoMes",
#         "SemanaDoMes", "FeriadoBrasil", "DiasAteProximoFeriado", "DiaEspecialMundial",
#         "IdadeDaLua", "FaseDaLua", "SignoSolar", "EnergiaLunar", "ElementoZodiacal",
#         "PolaridadeZodiacal", "DiaAstronomico", "SemanaDoAno", "NumeroDiaNoAno",
#         "Bimestre", "Quadrimestre", "DiaDoTrimestre", "DiaDoSemestre", "DiasRestantesAno",
#         "ParidadeDaSemana", "Dia_Juliano", "FaseDaLua_code", "SignoSolar_code",
#         "Ano_Bissexto", "ΔDias", "Feriado_Nacional"
#     ]
#     campos_deterministicos = [c for c in campos_deterministicos if c in df_hist.columns]
#     n_campos = len(campos_deterministicos)

#     DBG(18, f"BLOCO6-D  - Etapa B1 ] Campos determinísticos válidos: {n_campos}")
#     DBG(18, f"BLOCO6-D  - Etapa B1 ] Lista de campos: {campos_deterministicos}")

#     print(f"\n✅ Campos determinísticos identificados: {n_campos}")
#     print(f"Comparando atributos temporais e simbólicos do concurso alvo {alvo_concurso} com anteriores.\n")

#     # --- 3️⃣ Extrai o registro do concurso alvo ---
#     alvo = df_hist.loc[df_hist["Concurso"] == alvo_concurso, campos_deterministicos].iloc[0]

#     DBG(18, f"BLOCO6-D  - Etapa B1 ] Perfil determinístico do alvo extraído com sucesso.")
#     DBG(18, f"BLOCO6-D  - Etapa B1 ] Exemplo (8 primeiros campos): {dict(list(alvo.to_dict().items())[:8])}")

#     # --- 4️⃣ Cálculo de similaridade detalhada ---
#     DBG(18, f"BLOCO6-D  - Etapa B1 ] Calculando similaridade determinística entre o alvo e concursos anteriores...")
#     similaridades = []
#     total_rows = len(df_hist)

#     print("🔹 Iniciando cálculo de similaridade determinística...\n")

#     for idx, row in df_hist.iterrows():
#         concurso_atual = row["Concurso"]
#         if concurso_atual >= alvo_concurso:
#             continue  # ignora concursos futuros

#         score = 0
#         total = 0
#         iguais = []

#         for c in campos_deterministicos:
#             if pd.isna(alvo[c]) or pd.isna(row[c]):
#                 continue
#             total += 1
#             if row[c] == alvo[c]:
#                 score += 1
#                 iguais.append(c)

#         if total > 0:
#             similaridades.append({
#                 "Concurso": concurso_atual,
#                 "Similaridade": score / total,
#                 "CamposIguais": score,
#                 "TotalCampos": total,
#                 "ListaCamposIguais": iguais
#             })

#     if not similaridades:
#         raise RuntimeError("BLOCO6-D  - Etapa B1 ] ❌ Nenhuma similaridade calculada — verifique os campos determinísticos!")

#     # --- 5️⃣ Cria DataFrame com resultados ---
#     df_sim = pd.DataFrame(similaridades)
#     df_sim.sort_values(by=["CamposIguais", "Similaridade"], ascending=[False, False], inplace=True)

#     # --- 6️⃣ Agrupamento por campos iguais ---
#     grupos = df_sim.groupby("CamposIguais")
#     print(f"\n✅ Foram criados {len(grupos)} grupos de similaridade.\n")
#     for g, sub in grupos:
#         print(f"   Grupo {g} campos iguais → {len(sub)} concursos")

#     # --- 7️⃣ Seleciona o mais similar ---
#     top = df_sim.iloc[0]
#     concurso_base = int(top["Concurso"])
#     DBG(18, f"BLOCO6-D  - Etapa B1 ] 🎯 Concurso mais similar: {concurso_base} ({top['CamposIguais']} campos iguais)")
#     print(f"\n🎯 Concurso mais similar ao {alvo_concurso}: {concurso_base} ({top['CamposIguais']} campos idênticos)\n")

#     # --- 8️⃣ Comparativo visual A vs B ---
#     alvo_dados = df_hist.loc[df_hist["Concurso"] == alvo_concurso, campos_deterministicos].iloc[0]
#     base_dados = df_hist.loc[df_hist["Concurso"] == concurso_base, campos_deterministicos].iloc[0]

#     comparacoes = []
#     for c in campos_deterministicos:
#         comparacoes.append({
#             "Campo": c,
#             "A_Alvo": alvo_dados[c],
#             "B_Similar": base_dados[c],
#             "Igual": "✅" if alvo_dados[c] == base_dados[c] else "❌"
#         })

#     df_comparativo = pd.DataFrame(comparacoes)
#     print("🔹 Comparação detalhada entre o alvo e o mais similar:\n")
#     print(df_comparativo.to_string(index=False))

#     # --- 9️⃣ Gera comparação completa de todos os similares ---
#     all_comparisons = []
#     for _, row in df_sim.iterrows():
#         conc = int(row["Concurso"])
#         base = df_hist.loc[df_hist["Concurso"] == conc, campos_deterministicos].iloc[0]
#         for c in campos_deterministicos:
#             all_comparisons.append({
#                 "ConcursoAlvo": alvo_concurso,
#                 "ConcursoSimilar": conc,
#                 "Campo": c,
#                 "A_Alvo": alvo_dados[c],
#                 "B_Similar": base[c],
#                 "Igual": "✅" if alvo_dados[c] == base[c] else "❌"
#             })

#     df_all = pd.DataFrame(all_comparisons)
#     out_excel = f"similaridade_deterministica_{alvo_concurso}.xlsx"
#     df_all.to_excel(out_excel, index=False)
#     DBG(18, f"BLOCO6-D  - Etapa B1 ] 💾 Comparações salvas em: {out_excel}")

#     # --- 🔟 Herança de pesos do mais similar ---
#     peso_cols = [f"W_base_{i}" for i in range(6) if f"W_base_{i}" in df_hist.columns]
#     rh_cols   = [f"R_H_{i}" for i in range(6) if f"R_H_{i}" in df_hist.columns]

#     pesos_base = df_hist.loc[df_hist["Concurso"] == concurso_base, peso_cols].iloc[0].to_list() if peso_cols else []
#     rh_base    = df_hist.loc[df_hist["Concurso"] == concurso_base, rh_cols].iloc[0].to_list() if rh_cols else []

#     DBG(18, f"BLOCO6-D  - Etapa B1 ] Pesos herdados do concurso {concurso_base}")
#     DBG(18, f"BLOCO6-D  - Etapa B1 ] W_base ({len(pesos_base)}): {pesos_base}")
#     DBG(18, f"BLOCO6-D  - Etapa B1 ] R_H ({len(rh_base)}): {rh_base}")

#     print(f"\n🔹 Herança de pesos determinísticos concluída.")
#     print(f"Foram herdados {len(pesos_base)} pesos W_base e {len(rh_base)} pesos R_H do concurso {concurso_base}.")
#     print("Esses coeficientes serão usados nas próximas etapas (BLOCO 6-E/F).")

#     DBG(18, "BLOCO6-D  - Etapa B1 ] ✅ Etapa B1 concluída com sucesso.\n")

# # --- ⛑️ Tratamento de erro seguro ---
# except Exception as e:
#     DBG(18.99, f"BLOCO6-D  - Etapa B1 ] ⚠️ ERRO DETECTADO: {e}")
#     print(f"\n⚠️ ERRO durante a Etapa B1: {e}\n")
#     raise





# # ==========================================================
# # 🧠 BLOCO6-D — Similaridade Determinística (Etapa B2 — Grupos × Determinísticos)
# # Versão robusta: comparação campo-a-campo com Alvo (último concurso)
# # e Base (Alvo-1). Inclui números sorteados + pesos (W_base_*, R_H_*).
# # Gera Excel com múltiplas abas (resumo + comparações por grupo).
# # ==========================================================
# try:
#     import os
#     import math
#     import numpy as np
#     import pandas as pd
#     from pathlib import Path
#     from collections import Counter, OrderedDict

#     # --- logging helper (usa sua DBG se disponível) ---
#     def _dbg(level, msg):
#         try:
#             DBG(level, msg)
#         except Exception:
#             print(f"[BLOCO6-D  - Etapa B2 ][DBG{level}] {msg}")

#     _dbg(19, "\n" + "=" * 80)
#     _dbg(19, "[BLOCO6-D  - Etapa B2 ] 🔮 INICIANDO Etapa B2 — Correlação Grupos × Determinísticos (REFATORADO)")
#     _dbg(19, "=" * 80)

#     # ==========================================================
#     # Diretório base (heurística igual à versão anterior)
#     # ==========================================================
#     try:
#         base_path = Path(BASE_DIR)
#     except Exception:
#         base_path = Path.cwd()

#     path_segments = base_path.parts
#     if len(path_segments) >= 2 and path_segments[-1] == "ingest_block_01" and path_segments[-2] == "Dados_mega_formulas":
#         base_path = base_path.parent.parent
#         _dbg(19, f"[BLOCO6-D  - Etapa B2 ] base_path AJUSTADO (Subiu 2 níveis): {base_path.resolve()}")
#     elif len(path_segments) >= 1 and path_segments[-1] == "Dados_mega_formulas":
#         base_path = base_path.parent
#         _dbg(19, f"[BLOCO6-D  - Etapa B2 ] base_path AJUSTADO (Subiu 1 nível): {base_path.resolve()}")

#     _dbg(19, f"[BLOCO6-D  - Etapa B2 ] base_path FINAL para cálculos: {base_path.resolve()}")

#     # ==========================================================
#     # Caminhos de entrada
#     # ==========================================================
#     path_hist = base_path / "Dados_mega_formulas" / "mega_historico_completo.xlsx"
#     path_grouped = base_path / "Dados_mega_formulas" / "ingest_block_01" / "prediction_formula_grouped.csv"

#     _dbg(19, f"[BLOCO6-D  - Etapa B2 ] Caminho histórico DEFINIDO: {path_hist}")
#     _dbg(19, f"[BLOCO6-D  - Etapa B2 ] Caminho grouped DEFINIDO: {path_grouped}")

#     if not path_hist.exists():
#         _dbg(99, f"[BLOCO6-D  - Etapa B2 ] ❌ Arquivo histórico não encontrado: {path_hist}")
#         raise FileNotFoundError(path_hist)
#     if not path_grouped.exists():
#         _dbg(99, f"[BLOCO6-D  - Etapa B2 ] ❌ Arquivo grouped não encontrado: {path_grouped}")
#         raise FileNotFoundError(path_grouped)

#     # ==========================================================
#     # Leitura de dados
#     # ==========================================================
#     _dbg(19, "[BLOCO6-D  - Etapa B2 ] 📚 Lendo histórico...")
#     df_hist = pd.read_excel(path_hist)
#     _dbg(19, f"[BLOCO6-D  - Etapa B2 ] 📊 Histórico lido ({df_hist.shape[0]} linhas, {df_hist.shape[1]} colunas)")

#     _dbg(19, "[BLOCO6-D  - Etapa B2 ] 📚 Lendo grouped...")
#     df_groups = pd.read_csv(path_grouped)
#     _dbg(19, f"[BLOCO6-D  - Etapa B2 ] 📁 grouped lido ({df_groups.shape[0]} linhas, {df_groups.shape[1]} colunas)")

#     # ==========================================================
#     # Detectar coluna 'Concurso' no histórico e no grouped
#     # ==========================================================
#     concurso_col_hist = next((c for c in df_hist.columns if "concurso" in str(c).lower()), None)
#     if concurso_col_hist is None:
#         raise KeyError("Coluna 'concurso' não encontrada no histórico.")
#     if concurso_col_hist != "Concurso":
#         df_hist = df_hist.rename(columns={concurso_col_hist: "Concurso"})

#     possible_conc = next((c for c in df_groups.columns if "concurso" in str(c).lower()), None)
#     conc_col_groups = possible_conc if possible_conc else df_groups.columns[0]
#     _dbg(19, f"[BLOCO6-D  - Etapa B2 ] Usando coluna de concurso no grouped: {conc_col_groups}")

#     # ==========================================================
#     # Detectar automaticamente colunas relevantes:
#     # - determinísticas (como antes)
#     # - números sorteados (ex.: "Numero1", "Número 1", "dezena1", heurística)
#     # - pesos (w_base_*, r_h_*, variantes)
#     # ==========================================================
#     # 1) determinísticos (lista proposta, mas aceita qualquer coluna presente)
#     campos_deterministicos_propostos = [
#         "Ano","Mes","Dia","DiaDaSemana","NumeroSemanaISO","Trimestre","Semestre",
#         "AnoBissexto","DiaDoAno","FinalDeSemana","ParidadeDoDia","DiaDoMes",
#         "SemanaDoMes","FeriadoBrasil","DiasAteProximoFeriado","DiaEspecialMundial",
#         "IdadeDaLua","FaseDaLua","SignoSolar","EnergiaLunar","ElementoZodiacal",
#         "PolaridadeZodiacal","DiaAstronomico","SemanaDoAno","NumeroDiaNoAno",
#         "Bimestre","Quadrimestre","DiaDoTrimestre","DiaDoSemestre","DiasRestantesAno",
#         "ParidadeDaSemana","Dia_Juliano","FaseDaLua_code","SignoSolar_code",
#         "Ano_Bissexto","ΔDias","Feriado_Nacional"
#     ]
#     campos_deterministicos = [c for c in campos_deterministicos_propostos if c in df_hist.columns]

#     # 2) colunas de números sorteados (heurística)
#     num_candidates = [c for c in df_hist.columns if any(k in c.lower() for k in ["número", "numero", "dezena", "num", "n_"]) ]
#     # refine to first 6 unique numeric-ish columns by position
#     num_cols = []
#     for c in num_candidates:
#         # ensure numeric dtype or convertible
#         try:
#             sample = pd.to_numeric(df_hist[c].dropna().iloc[:5], errors='coerce')
#             if not sample.dropna().empty:
#                 num_cols.append(c)
#         except Exception:
#             continue
#     # keep up to 6, prefer columns with '1','2' etc in name
#     if len(num_cols) > 6:
#         # try to sort by trailing digit
#         def trailing_digit(name):
#             import re
#             m = re.search(r'(\d+)(?!.*\d)', name)
#             return int(m.group(1)) if m else 999
#         num_cols = sorted(num_cols, key=lambda x: trailing_digit(x))[:6]
#     num_cols = num_cols[:6]

#     # 3) colunas de pesos (heurística)
#     peso_cols = sorted([c for c in df_hist.columns if c.lower().startswith("w_base") or c.lower().startswith("w_base_") or c.lower().startswith("wbase")])
#     peso_cols += sorted([c for c in df_hist.columns if c.lower().startswith("r_h") or c.lower().startswith("r_h_") or c.lower().startswith("rh")])
#     # dedupe
#     peso_cols = list(OrderedDict.fromkeys(peso_cols))

#     # 4) fallback: if peso_cols empty, try contains 'w_' or 'r_'
#     if not peso_cols:
#         peso_cols = sorted([c for c in df_hist.columns if (c.lower().startswith("w_") or c.lower().startswith("r_"))])

#     _dbg(19, f"[BLOCO6-D  - Etapa B2 ] Campos determinísticos detectados: {campos_deterministicos}")
#     _dbg(19, f"[BLOCO6-D  - Etapa B2 ] Colunas de números detectadas (6): {num_cols}")
#     _dbg(19, f"[BLOCO6-D  - Etapa B2 ] Colunas de pesos detectadas: {peso_cols}")

#     # ==========================================================
#     # Definir Alvo e Base:
#     # - Alvo = maior concurso existente (último)
#     # - Base = Alvo - 1 (se existir); se não existir, tentamos inferir do grouped
#     # ==========================================================
#     target_concurso = int(df_hist["Concurso"].max())
#     base_concurso = int(target_concurso - 1) if (target_concurso - 1) in df_hist["Concurso"].values else None

#     # tentativa alternativa: se grouped contém campo 'Concurso_Alvo' ou similar, respeita
#     if "Alvo" in df_groups.columns:
#         try:
#             tgt = int(pd.to_numeric(df_groups["Alvo"].dropna().iloc[0]))
#             target_concurso = tgt
#         except Exception:
#             pass

#     _dbg(19, f"[BLOCO6-D  - Etapa B2 ] Alvo detectado: {target_concurso}")
#     _dbg(19, f"[BLOCO6-D  - Etapa B2 ] Base detectada: {base_concurso if base_concurso else 'N/A (não encontrado em histórico)'}")

#     # extrai linhas do alvo e base
#     row_target = df_hist.loc[df_hist["Concurso"] == target_concurso]
#     if row_target.empty:
#         _dbg(99, f"[BLOCO6-D  - Etapa B2 ] ❌ Alvo {target_concurso} não encontrado no histórico. Abortando.")
#         raise KeyError(f"Alvo {target_concurso} não encontrado.")
#     row_target = row_target.iloc[0]

#     row_base = None
#     if base_concurso:
#         rb = df_hist.loc[df_hist["Concurso"] == base_concurso]
#         if not rb.empty:
#             row_base = rb.iloc[0]

#     # ==========================================================
#     # Preparar output
#     # ==========================================================
#     out_dir = base_path / "Dados_mega_formulas" / "ingest_block_01"
#     out_dir.mkdir(parents=True, exist_ok=True)
#     out_excel = out_dir / f"prediction_formula_deterministic_analysis_alvo_{target_concurso}.xlsx"

#     # estrutura para escrever: resumo + detalhes + per-group comparisons
#     summary_results, group_details, group_categorical = [], [], []
#     comparisons_per_group = {}  # cada chave = grupo -> DataFrame com comparações detalhadas

#     # ==========================================================
#     # Construir mapeamento de grupos para concursos
#     # ==========================================================
#     # procura por coluna 'acertos' ou 'CamposIguais' para agrupar, caso exista
#     if "acertos" in df_groups.columns:
#         group_key = "acertos"
#     elif "CamposIguais" in df_groups.columns:
#         group_key = "CamposIguais"
#     else:
#         group_key = None
#         _dbg(19, "[BLOCO6-D  - Etapa B2 ] ⚠️ Nenhuma coluna 'acertos' ou 'CamposIguais' encontrada. Tratando todos os concursos como grupo 'ALL'.")

#     per_group_concursos = {}
#     if group_key:
#         for g, sub in df_groups.groupby(group_key):
#             concursos = pd.to_numeric(sub[conc_col_groups], errors='coerce').dropna().astype(int).tolist()
#             per_group_concursos[g] = concursos
#     else:
#         concursos = pd.to_numeric(df_groups[conc_col_groups], errors='coerce').dropna().astype(int).tolist()
#         per_group_concursos["ALL"] = concursos

#     _dbg(19, f"[BLOCO6-D  - Etapa B2 ] Mapeamento grupos -> quantidades: { {k: len(v) for k, v in per_group_concursos.items()} }")

#     # tiny helper para comparar floats com tolerância
#     def float_eq(a, b, rel_tol=1e-6, abs_tol=1e-9):
#         try:
#             return bool(np.isclose(float(a), float(b), rtol=rel_tol, atol=abs_tol))
#         except Exception:
#             return a == b

#     # função que compara dois registros (pandas Series) e retorna dict de comparações
#     def compare_records(recA, recB, fields, numeric_tol=1e-6):
#         # recA = target/base, recB = candidate
#         comp = []
#         for f in fields:
#             a_val = recA.get(f, np.nan) if hasattr(recA, "get") else recA[f] if f in recA.index else np.nan
#             b_val = recB.get(f, np.nan) if hasattr(recB, "get") else recB[f] if f in recB.index else np.nan

#             equal = False
#             # both nan -> mark as NaN (treat as not equal)
#             if pd.isna(a_val) and pd.isna(b_val):
#                 equal = False
#             elif pd.isna(a_val) or pd.isna(b_val):
#                 equal = False
#             else:
#                 # numeric?
#                 if isinstance(a_val, (int, float, np.number)) or isinstance(b_val, (int, float, np.number)):
#                     try:
#                         equal = float_eq(a_val, b_val, rel_tol=numeric_tol)
#                     except Exception:
#                         equal = a_val == b_val
#                 else:
#                     equal = str(a_val).strip() == str(b_val).strip()

#             comp.append({"Campo": f, "A_val": a_val, "B_val": b_val, "Igual": bool(equal)})
#         return comp

#     # ==========================================================
#     # Para cada grupo: gerar estatísticas e comparações detalhadas
#     # ==========================================================
#     for g, concursos in per_group_concursos.items():
#         _dbg(19, f"[BLOCO6-D  - Etapa B2 ] 🔍 Analisando grupo '{g}' ({len(concursos)} concursos)...")
#         subset = df_hist[df_hist["Concurso"].isin(concursos)].copy()
#         if subset.empty:
#             _dbg(19, f"[BLOCO6-D  - Etapa B2 ] ⚠️ Grupo {g} vazio no histórico (ignorado).")
#             continue

#         # resumir campos numéricos determinísticos
#         numeric_det = [c for c in campos_deterministicos if c in subset.columns and pd.api.types.is_numeric_dtype(subset[c])]
#         cat_det = [c for c in campos_deterministicos if c in subset.columns and c not in numeric_det]

#         stats_num = subset[numeric_det].agg(['count', 'mean', 'std', 'min', 'median', 'max']).to_dict() if numeric_det else {}
#         flat_num = {f"{col}_{m}": v for col, d in stats_num.items() for m, v in d.items()} if stats_num else {}

#         # categoricals
#         cat_summary = {}
#         for col in cat_det:
#             vals = subset[col].dropna().tolist()
#             missing = subset[col].isna().sum()
#             total = len(subset)
#             if vals:
#                 counter = Counter(vals)
#                 top_counts = counter.most_common(5)
#                 mode_val, mode_count = top_counts[0]
#                 cat_summary[col] = {
#                     "mode": mode_val, "mode_count": mode_count,
#                     "top_counts": str(top_counts),
#                     "missing_pct": missing / total if total else 0,
#                     "unique": len(counter)
#                 }
#             else:
#                 cat_summary[col] = {"mode": None, "mode_count": 0, "top_counts": "[]", "missing_pct": 1.0, "unique": 0}

#         summary = {"Grupo": g, "Qtd_Concursos": len(subset)}
#         summary.update(flat_num)
#         summary_results.append(summary)

#         # detalhes por campo
#         for col in numeric_det:
#             col_vals = subset[col].dropna().astype(float)
#             group_details.append({
#                 "Grupo": g, "Campo": col,
#                 "mean": col_vals.mean() if not col_vals.empty else np.nan,
#                 "std": col_vals.std() if not col_vals.empty else np.nan,
#                 "min": col_vals.min() if not col_vals.empty else np.nan,
#                 "median": col_vals.median() if not col_vals.empty else np.nan,
#                 "max": col_vals.max() if not col_vals.empty else np.nan,
#                 "pct_missing": subset[col].isna().sum() / len(subset)
#             })

#         for col, info in cat_summary.items():
#             group_categorical.append({"Grupo": g, "Campo": col, **info})

#         # ==========================================================
#         # Comparações detalhadas: para cada concurso do grupo comparar
#         # com (A) alvo e (B) base (se houver).
#         # Campos a comparar = determinísticos + números + pesos
#         # ==========================================================
#         compare_fields = []
#         compare_fields += campos_deterministicos
#         compare_fields += num_cols
#         compare_fields += peso_cols
#         # dedupe while preserving order
#         seen = set()
#         compare_fields = [x for x in compare_fields if x not in seen and not seen.add(x)]

#         rows_comp = []
#         for cand_conc in concursos:
#             cand_row = df_hist.loc[df_hist["Concurso"] == cand_conc]
#             if cand_row.empty:
#                 _dbg(19, f"[BLOCO6-D  - Etapa B2 ]  - Concurso {cand_conc} não encontrado no histórico (pulando).")
#                 continue
#             cand_row = cand_row.iloc[0]

#             # comparar com alvo
#             comp_target = compare_records(row_target, cand_row, compare_fields)
#             # contar iguais
#             n_equal_target = sum(1 for x in comp_target if x["Igual"])
#             pct_equal_target = n_equal_target / max(1, len(compare_fields))

#             # comparar com base (se houver)
#             comp_base = []
#             n_equal_base = None; pct_equal_base = None
#             if row_base is not None:
#                 comp_base = compare_records(row_base, cand_row, compare_fields)
#                 n_equal_base = sum(1 for x in comp_base if x["Igual"])
#                 pct_equal_base = n_equal_base / max(1, len(compare_fields))

#             # formar linha resumida
#             row_summary = {
#                 "Grupo": g,
#                 "Concurso_Candidato": int(cand_conc),
#                 "N_Iguais_Alvo": int(n_equal_target),
#                 "Pct_Iguais_Alvo": float(round(pct_equal_target, 6)),
#                 "N_Iguais_Base": int(n_equal_base) if n_equal_base is not None else np.nan,
#                 "Pct_Iguais_Base": float(round(pct_equal_base, 6)) if pct_equal_base is not None else np.nan
#             }
#             rows_comp.append(row_summary)

#             # criar detalhe por campo para arquivo (flat)
#             detail_rows = []
#             for t in comp_target:
#                 detail_rows.append({
#                     "Grupo": g,
#                     "Concurso_Candidato": int(cand_conc),
#                     "ComparadoCom": f"Alvo_{target_concurso}",
#                     "Campo": t["Campo"],
#                     "A_val": t["A_val"],
#                     "B_val": t["B_val"],
#                     "Igual": t["Igual"]
#                 })
#             if comp_base:
#                 for t in comp_base:
#                     detail_rows.append({
#                         "Grupo": g,
#                         "Concurso_Candidato": int(cand_conc),
#                         "ComparadoCom": f"Base_{base_concurso}",
#                         "Campo": t["Campo"],
#                         "A_val": t["A_val"],
#                         "B_val": t["B_val"],
#                         "Igual": t["Igual"]
#                     })

#             # anexa detalhes (por grupo) numa lista que vamos transformar em DF depois
#             comparisons_per_group.setdefault(g, []).extend(detail_rows)

#             # log rápido no terminal
#             _dbg(19, f"[BLOCO6-D  - Etapa B2 ]   ▶ candidato {cand_conc}: iguais vs Alvo={n_equal_target}/{len(compare_fields)} ({pct_equal_target:.3%})" +
#                         (f" | vs Base={n_equal_base}/{len(compare_fields)} ({pct_equal_base:.3%})" if n_equal_base is not None else ""))

#         # salvar resumo do grupo (linhas resumidas)
#         comparisons_summary_df = pd.DataFrame(rows_comp)
#         comparisons_per_group[f"{g}_summary"] = comparisons_summary_df

#     # ==========================================================
#     # Escrita dos relatórios (Excel com múltiplas abas + CSVs)
#     # ==========================================================
#     df_summary = pd.DataFrame(summary_results)
#     df_details = pd.DataFrame(group_details)
#     df_cat = pd.DataFrame(group_categorical)
#     df_map = pd.DataFrame([{"Grupo": k, "Concursos": ",".join(map(str, v))} for k, v in per_group_concursos.items()])

#     # Abas por grupo (detalhes):
#     # - sheet "<grupo>_summary" com resumo numerico de comparações
#     # - sheet "<grupo>_details" com campo-a-campo (ComparadoCom=Alvo/Base)
#     with pd.ExcelWriter(out_excel, engine="openpyxl") as writer:
#         # abas fixas
#         if not df_summary.empty:
#             df_summary.to_excel(writer, sheet_name="summary_by_group", index=False)
#         if not df_details.empty:
#             df_details.to_excel(writer, sheet_name="numeric_by_field", index=False)
#         if not df_cat.empty:
#             df_cat.to_excel(writer, sheet_name="categorical_by_field", index=False)
#         df_map.to_excel(writer, sheet_name="groups_mapping", index=False)

#         # abas de comparação por grupo
#         for k, v in comparisons_per_group.items():
#             # avoid sheet name too long
#             sheet_name = str(k)[:30]
#             try:
#                 if isinstance(v, list):
#                     df_v = pd.DataFrame(v)
#                 else:
#                     df_v = v
#                 # if empty, create minimal
#                 if df_v.empty:
#                     df_v = pd.DataFrame([{"Info": "sem dados"}])
#                 # make unique sheet names
#                 base_sheet = sheet_name
#                 sname = base_sheet
#                 i = 1
#                 while sname in writer.sheets:
#                     sname = f"{base_sheet[:25]}_{i}"
#                     i += 1
#                 df_v.to_excel(writer, sheet_name=sname, index=False)
#             except Exception as e:
#                 _dbg(99, f"[BLOCO6-D  - Etapa B2 ] ⚠️ Falha ao escrever aba {sheet_name}: {e}")

#     # salvar CSVs resumidos também
#     df_summary.to_csv(out_dir / f"prediction_formula_deterministic_summary_alvo_{target_concurso}.csv", index=False, encoding="utf-8-sig")
#     df_details.to_csv(out_dir / f"prediction_formula_deterministic_field_details_alvo_{target_concurso}.csv", index=False, encoding="utf-8-sig")
#     df_cat.to_csv(out_dir / f"prediction_formula_deterministic_categorical_alvo_{target_concurso}.csv", index=False, encoding="utf-8-sig")

#     _dbg(19, f"[BLOCO6-D  - Etapa B2 ] 💾 Relatórios salvos em: {out_excel}")
#     _dbg(19, "[BLOCO6-D  - Etapa B2 ] ✅ Etapa B2 concluída com sucesso.\n")

# except Exception as e:
#     import traceback as _tb
#     _dbg(19.99, f"[BLOCO6-D  - Etapa B2 ] ⚠️ ERRO DETECTADO NA ETAPA B2: {e}")
#     _tb.print_exc()
#     raise














# # ==========================================================================================
# # 🧠 BLOCO 6-D — Etapa B2 (Cruzamento Grupos A × B)
# # ------------------------------------------------------------------------------------------
# # OBJETIVO:
# #   - Cruzar os grupos gerados por similaridade de Pesos (A) e Determinísticos (B)
# #   - Calcular interseções de campos determinísticos entre os dois grupos
# #   - Avaliar correlação entre Alvo, Base, Grupo A e Grupo B
# #   - Herdar pesos históricos mais coerentes para o modo preditivo
# #   - Gerar relatórios detalhados campo-a-campo e ranking final
# # ==========================================================================================
# import os
# import pandas as pd
# import numpy as np
# from pathlib import Path

# # ============================================================
# # 🔧 Funções auxiliares
# # ============================================================
# def _dbg(level, msg):
#     """Helper para logs padronizados."""
#     try:
#         DBG(level, msg)
#     except Exception:
#         print(f"BLOCO6-D  - Etapa B2.2 ][DBG{level}] {msg}")

# def calcular_intersecao(row):
#     """Conta quantos campos determinísticos aparecem em ambos os grupos."""
#     try:
#         campos_a = set(str(row.get("CamposIguais_A", "")).split(","))
#         campos_b = set(str(row.get("CamposIguais_B", "")).split(","))
#         intersecao = campos_a.intersection(campos_b)
#         return len(intersecao)
#     except Exception as e:
#         _dbg(99, f"[ERRO] calcular_intersecao: {e}")
#         return 0

# def comparar_campos_deterministicos(concurso_base, df_full, concurso_alvo):
#     """Compara 43 campos determinísticos entre o concurso alvo e o base."""
#     campos = [
#         'ano','mes','dia','diadasemana','numerosemanaiso','trimestre','semestre','diadoano',
#         'finaldesemana','paridadedodia','semanadomes','semanadoano','bimestre','quadrimestre',
#         'diadotrimestre','diadosemestre','diasrestantesano','diaespecialano','idadedalua',
#         'fasedalua','angulolunar','distancialua_km','signosolar','percentualiluminado',
#         'energialunar','elementozodiacal','polaridadezodiacal','feriadobrasil',
#         'diasateproximoferiado','diaespecialmundial','feriado_nacional','diasemananum',
#         'numerodianoano','dia_juliano','ano_bissexto','diaastronomico','premio_alto',
#         'acumulou_flag','acum_3x','prev_acum','primeiro_apos_ganho','Valor_Acumulado',
#         'Estimativa_Premio_Acumulado','Valor_Arrecadado'
#     ]
#     linha_alvo = df_full[df_full["concurso"] == concurso_alvo].iloc[0]
#     linha_base = df_full[df_full["concurso"] == concurso_base].iloc[0]
#     comp = []
#     for c in campos:
#         vA, vB = linha_alvo.get(c, np.nan), linha_base.get(c, np.nan)
#         igual = "✅" if vA == vB else "❌"
#         comp.append({"Campo": c, "A_Alvo": vA, "B_Similar": vB, "Igual": igual})
#     return pd.DataFrame(comp)

# # ============================================================
# # 🚀 Função principal — BLOCO 6-D Etapa B2
# # ============================================================
# def run_block_06D_B2(base_dir=None, concurso_alvo=None, concurso_base=None):
#     _dbg(19.2, "\n" + "=" * 80)
#     _dbg(19.2, "BLOCO6-D  - Etapa B2.2 ] 🔮 INICIANDO Etapa B2.2 — Correlação Cruzada Grupos A × B")
#     _dbg(19.2, "=" * 80)

#     # base_path = Path(base_dir or Path.cwd())
#     # dados_dir = base_path / "Dados_mega_formulas" / "ingest_block_01"

#     # # === Arquivos de entrada ===
#     # file_pesos = dados_dir / "prediction_formula_grouped_pesos.csv"
#     # file_det = dados_dir / "prediction_formula_grouped.csv"  # determinístico
#     # file_hist = base_path / "Dados_mega_formulas" / "mega_historico_completo.xlsx"

#     # Caminhos ajustados conforme estrutura real detectada
#     base_path = Path(base_dir or Path.cwd())
#     dados_dir = base_path / "Dados_mega_formulas"
#     ingest_dir = dados_dir / "ingest_block_01"

#     # Arquivos efetivamente existentes
#     file_hist = dados_dir / "mega_historico_completo.xlsx"
#     file_det = ingest_dir / "prediction_formula_grouped.csv"

#     # O arquivo de pesos não existe – usar o mesmo agrupado
#     file_pesos = file_det  # placeholder; mantém compatibilidade de função



#     for f in [file_pesos, file_det, file_hist]:
#         if not f.exists():
#             raise FileNotFoundError(f"❌ Arquivo não encontrado: {f}")

#     # === Leitura ===
#     dfA = pd.read_csv(file_pesos)
#     dfB = pd.read_csv(file_det)
#     df_full = pd.read_excel(file_hist)
#     _dbg(19.2, f"[DEBUG 6B2.1] dfA={len(dfA)} | dfB={len(dfB)} | hist={len(df_full)}")

#     # === Normalização ===
#     dfA.columns = [c.strip() for c in dfA.columns]
#     dfB.columns = [c.strip() for c in dfB.columns]
#     df_full.columns = [c.strip().lower() for c in df_full.columns]

#     if concurso_alvo is None:
#         concurso_alvo = int(df_full["concurso"].max())
#     if concurso_base is None:
#         concurso_base = concurso_alvo - 1

#     _dbg(19.2, f"[DEBUG 6B2.2] Alvo={concurso_alvo} | Base={concurso_base}")

#     # === Merge A×B ===
#     # merge_col = "Concurso_Base" if "Concurso_Base" in dfA.columns else dfA.columns[0]
#     # merged = pd.merge(dfA, dfB, on=merge_col, how="inner", suffixes=("_A", "_B"))
#     # _dbg(19.2, f"[DEBUG 6B2.3] Interseção de concursos: {len(merged)}")
#     # === Padronização e criação de colunas obrigatórias ===
#     def normalizar_colunas(df, origem):
#         cols = [c.lower().strip() for c in df.columns]
#         rename_map = {}
#         # Normalizar nomes conhecidos
#         for c in df.columns:
#             lc = c.lower().strip()
#             if "acertos" in lc or "iguais" in lc:
#                 rename_map[c] = "CamposIguais"
#             elif "concurso" in lc and "base" in lc:
#                 rename_map[c] = "Concurso_Base"
#         df = df.rename(columns=rename_map)

#         # Criar colunas que faltam
#         if "CamposIguais" not in df.columns:
#             _dbg(19.2, f"BLOCO6-D  - Etapa B2.2 ] ⚠️ {origem}: adicionando coluna faltante 'CamposIguais' (zeros).")
#             df["CamposIguais"] = 0
#         if "Concurso_Base" not in df.columns:
#             _dbg(19.2, f"BLOCO6-D  - Etapa B2.2 ] ⚠️ {origem}: adicionando coluna faltante 'Concurso_Base' (sequência incremental).")
#             df["Concurso_Base"] = np.arange(1, len(df) + 1)
#         if "Palpite" not in df.columns:
#             df["Palpite"] = ""
#         if "Posicoes_Certas" not in df.columns:
#             df["Posicoes_Certas"] = 0
#         return df

#     dfA = normalizar_colunas(dfA, "Grupo A (Pesos)")
#     dfB = normalizar_colunas(dfB, "Grupo B (Determinístico)")

#     # === Merge A×B ===
#     merge_col = "Concurso_Base"
#     _dbg(19.2, f"[DEBUG 6B2.2.8] Usando coluna de merge '{merge_col}'")
#     merged = pd.merge(dfA, dfB, on=merge_col, how="inner", suffixes=("_A", "_B"))
#     _dbg(19.2, f"[DEBUG 6B2.3] Interseção de concursos: {len(merged)}")




#     # 🚨 DEBUG: Mostrar colunas dos dois DataFrames antes do merge
#     _dbg(19.2, "[DEBUG 6B2.2.5] Colunas dfA (Pesos):")
#     for col in dfA.columns:
#         _dbg(19.2, f"   - {col}")

#     _dbg(19.2, "[DEBUG 6B2.2.6] Colunas dfB (Determinístico):")
#     for col in dfB.columns:
#         _dbg(19.2, f"   - {col}")

#     _dbg(19.2, f"[DEBUG 6B2.2.7] Coluna usada no merge: {merge_col}")





#     if merged.empty:
#         _dbg(99, "BLOCO6-D  - Etapa B2.2 ] ⚠️ Nenhum concurso comum entre A e B.")
#         return

#     # === Cálculo de interseção ===
#     merged["Interseção_AB"] = merged.apply(calcular_intersecao, axis=1)

#     # === Score ponderado ===
#     def safe_float(x): 
#         try: return float(x)
#         except: return 0


#     merged["CamposIguais_A"] = merged["CamposIguais_A"].apply(safe_float)
#     merged["CamposIguais_B"] = merged["CamposIguais_B"].apply(safe_float)
#     merged["Score_Total"] = (
#         0.4 * merged["CamposIguais_A"] +
#         0.4 * merged["CamposIguais_B"] +
#         0.2 * merged["Interseção_AB"]
#     )
#     merged.sort_values("Score_Total", ascending=False, inplace=True)

#     _dbg(19.2, f"[DEBUG 6B2.4] Média Score_Total={merged['Score_Total'].mean():.2f}")

#     # === Seleção do melhor candidato ===
#     best = merged.iloc[0]
#     melhor_concurso = int(best[merge_col])
#     _dbg(19.2, f"BLOCO6-D  - Etapa B2.2 ] 🏆 Melhor candidato: {melhor_concurso} "
#               f"(Score={best['Score_Total']:.3f}, Interseção={best['Interseção_AB']})")

#     # === Comparação detalhada campo a campo ===
#     df_comp = comparar_campos_deterministicos(melhor_concurso, df_full, concurso_alvo)

#     # === Impressão detalhada no terminal ===
#     _dbg(19.2, "\nBLOCO6-D  - Etapa B2.2 ] 🔎 Comparação detalhada entre o alvo e o mais similar:\n")
#     # limitar largura das colunas para melhor leitura
#     pd.set_option("display.max_rows", None)
#     pd.set_option("display.max_colwidth", 30)

#     # imprime formatado tipo tabela
#     print(df_comp.to_string(index=False))




#     out_det = dados_dir / f"similaridade_deterministica_{concurso_alvo}_vs_{melhor_concurso}.xlsx"
#     df_comp.to_excel(out_det, index=False)

#     # === Exporta ranking completo ===
#     out_rank = dados_dir / f"cruzamento_grupos_AB_alvo_{concurso_alvo}.xlsx"
#     merged.to_excel(out_rank, index=False)

#     _dbg(19.2, f"BLOCO6-D  - Etapa B2.2 ] 💾 Comparação detalhada: {out_det.name}")
#     _dbg(19.2, f"BLOCO6-D  - Etapa B2.2 ] 💾 Ranking cruzado: {out_rank.name}")
#     _dbg(19.2, "BLOCO6-D  - Etapa B2.2 ] ✅ Etapa B2 (Cruzamento A×B) concluída com sucesso.\n")

# # ============================================================
# # Execução direta (teste isolado)
# # ============================================================
# if __name__ == "__main__":
#     run_block_06D_B2()
















# ==========================================================================================
# 🧩 BLOCO 6-E — Etapa A (versão ampliada)
# Gera ~43 campos determinísticos do concurso alvo (ex.: 2927)
# Salva: Dados_mega_formulas/outputs/deterministic_future_<concurso>.xlsx
# ==========================================================================================

import os
import math
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime, date, timedelta

def _dbg(level, msg):
    """Log padronizado com prefixo de debug BLOCO6-E."""
    print(f"[BLOCO6-E Etapa A  DEBUG {level}] {msg}")

# --- util: fase da lua aproximada ---
def fase_lua_simplificada(dt):
    # aproximação simples (não-ephemeris)
    ref = datetime(2000,1,6)  # referência conhecida
    dias = (dt - ref).days
    ciclo = 29.53058867
    idade = dias % ciclo
    fase_frac = idade / ciclo
    if fase_frac < 0.03 or fase_frac > 0.97:
        nome = "Lua Nova"
        code = 0
    elif fase_frac < 0.25:
        nome = "Quarto Crescente"
        code = 1
    elif fase_frac < 0.5:
        nome = "Lua Cheia"
        code = 2
    elif fase_frac < 0.75:
        nome = "Quarto Minguante"
        code = 3
    else:
        nome = "Lua Nova"
        code = 0
    perc = round(fase_frac * 100, 2)
    return round(idade, 3), nome, perc, code

# --- util: signo solar approximado + code ---
def signo_solar_e_code(dia, mes):
    signos = [
        (120, "Capricórnio", 10), (218, "Aquário", 11), (320, "Peixes", 12), (420, "Áries", 1),
        (521, "Touro", 2), (621, "Gêmeos", 3), (722, "Câncer", 4), (823, "Leão", 5),
        (923, "Virgem", 6), (1023, "Libra", 7), (1122, "Escorpião", 8), (1222, "Sagitário", 9),
        (1231, "Capricórnio", 10)
    ]
    md = mes * 100 + dia
    for limite, signo, code in signos:
        if md <= limite:
            return signo, code
    return "Capricórnio", 10

# --- util: elemento e polaridade por signo ---
_elemento = {
    "Áries":"Fogo","Touro":"Terra","Gêmeos":"Ar","Câncer":"Água",
    "Leão":"Fogo","Virgem":"Terra","Libra":"Ar","Escorpião":"Água",
    "Sagitário":"Fogo","Capricórnio":"Terra","Aquário":"Ar","Peixes":"Água"
}
_polaridade = {
    "Áries":"Masculino","Touro":"Feminino","Gêmeos":"Masculino","Câncer":"Feminino",
    "Leão":"Masculino","Virgem":"Feminino","Libra":"Masculino","Escorpião":"Feminino",
    "Sagitário":"Masculino","Capricórnio":"Feminino","Aquário":"Masculino","Peixes":"Feminino"
}

# --- util: feriados nacionais simples (Brasil) ---
def is_feriado_brasil(dt):
    # Retorna (bool, nome) para feriados nacionais simples, calcula Páscoa móvel via algoritmo
    y = dt.year
    # algoritmo para páscoa (Meeus)
    a = y % 19
    b = y // 100
    c = y % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19*a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2*e + 2*i - h - k) % 7
    m = (a + 11*h + 22*l) // 451
    mes_pas = (h + l - 7*m + 114) // 31
    dia_pas = ((h + l - 7*m + 114) % 31) + 1
    pascoa = date(y, mes_pas, dia_pas)
    feriados = {
        (1,1): "Confraternização",
        (4,pascoa.day) if pascoa.month==4 else None: None, # placeholder handled below
        (4,21): "Tiradentes",
        (5,1): "Dia do Trabalhador",
        (9,7): "Independência",
        (10,12): "Nossa Sra Aparecida",
        (11,2): "Finados (observado)", # simplificado
        (11,15): "Proclamação da República",
        (12,25): "Natal"
    }
    # special: carnaval (47 dias antes da páscoa), sexta-feira santa (2 days before), corpus christi (60 after)
    carnaval = pascoa - timedelta(days=47)
    sexta_santa = pascoa - timedelta(days=2)
    corpus = pascoa + timedelta(days=60)
    if dt.date() == pascoa:
        return True, "Páscoa"
    if dt.date() == carnaval:
        return True, "Carnaval"
    if dt.date() == sexta_santa:
        return True, "Sexta-feira Santa"
    if dt.date() == corpus:
        return True, "Corpus Christi"
    key = (dt.month, dt.day)
    if key in [(1,1),(4,21),(5,1),(9,7),(10,12),(11,2),(11,15),(12,25)]:
        return True, feriados[key]
    return False, None

def calcular_campos_deterministicos(data_obj, concurso_alvo=None, concurso_base=None):
    """Gera uma linha dict com ~43 campos determinísticos (valores, flags, placeholders)."""
    dt = pd.to_datetime(data_obj).to_pydatetime()
    ano = dt.year; mes = dt.month; dia = dt.day
    dia_da_semana = dt.strftime("%A")
    numero_semana_iso = int(dt.strftime("%V"))
    trimestre = math.ceil(mes/3)
    semestre = 1 if mes <= 6 else 2
    ano_bissexto = int((ano%4==0 and ano%100!=0) or (ano%400==0))
    dia_do_ano = int(dt.strftime("%j"))
    final_de_semana = int(dia_da_semana in ["Saturday","Sunday","Sábado","Domingo"])
    paridade_do_dia = "Par" if dia%2==0 else "Ímpar"
    semana_do_mes = math.ceil(dia/7)
    semana_do_ano = int(dt.strftime("%U"))  # alternativa
    numero_dia_no_ano = dia_do_ano
    dia_juliano = dt.toordinal() + 1721424.5
    idade_lua, fase_da_lua, perc_ilum, fase_code = fase_lua_simplificada(dt)
    signo, signo_code = signo_solar_e_code(dia, mes)
    energia = round(perc_ilum/100.0, 4)
    elemento = _elemento.get(signo, "Desconhecido")
    polaridade = _polaridade.get(signo, "Desconhecido")
    dias_restantes_ano = (date(ano,12,31) - dt.date()).days
    paridade_da_semana = int(dia_da_semana in ["Monday","Wednesday","Friday","Terça-feira","Quarta-feira","Sexta-feira"])
    # ΔDias: se concurso_base for passado, calc diferença; senão NaN
    delta_dias = np.nan
    if concurso_base is not None:
        # cannot infer date of base here, caller may pass (we leave NaN)
        delta_dias = np.nan

    # feriado nacional simplificado
    is_feriado, feriado_nome = is_feriado_brasil(dt)
    feriado_nacional = 1 if is_feriado else 0

    # placeholders que requerem fontes externas/ephemeris/dados financeiros
    distancia_lua_km = np.nan
    horas_de_luz_solar = np.nan
    premio_alto = np.nan
    valor_acumulado = np.nan
    estimativa_premio_acumulado = np.nan
    valor_arrecadado = np.nan
    acumulou_flag = np.nan
    acum_3x = np.nan
    prev_acum = np.nan
    primeiro_apos_ganho = np.nan

    dados = {
        "Concurso": concurso_alvo if concurso_alvo is not None else np.nan,
        "Data": dt.strftime("%Y-%m-%d"),
        "Ano": ano,
        "Mes": mes,
        "Dia": dia,
        "DiaDaSemana": dia_da_semana,
        "NumeroSemanaISO": numero_semana_iso,
        "Trimestre": trimestre,
        "Semestre": semestre,
        "AnoBissexto": ano_bissexto,
        "DiaDoAno": dia_do_ano,
        "FinalDeSemana": final_de_semana,
        "ParidadeDoDia": paridade_do_dia,
        "DiaDoMes": dia,
        "SemanaDoMes": semana_do_mes,
        "SemanaDoAno": semana_do_ano,
        "NumeroDiaNoAno": numero_dia_no_ano,
        "Dia_Juliano": dia_juliano,
        "IdadeDaLua": idade_lua,
        "FaseDaLua": fase_da_lua,
        "FaseDaLua_code": fase_code,
        "PercentualIluminado": perc_ilum,
        "EnergiaLunar": energia,
        "SignoSolar": signo,
        "SignoSolar_code": signo_code,
        "ElementoZodiacal": elemento,
        "PolaridadeZodiacal": polaridade,
        "DiaAstronomico": f"Dia {dia_do_ano} do ano {ano}",
        "Bimestre": math.ceil(mes/2),
        "Quadrimestre": math.ceil(mes/4),
        "DiaDoTrimestre": ((dia_do_ano-1) % 90) + 1,
        "DiaDoSemestre": ((dia_do_ano-1) % 182) + 1,
        "DiasRestantesAno": dias_restantes_ano,
        "ParidadeDaSemana": paridade_da_semana,
        "ΔDias": delta_dias,
        "Feriado_Nacional": feriado_nacional,
        # placeholders / externos
        "DistanciaLua_km": distancia_lua_km,
        "HorasDeLuzSolar": horas_de_luz_solar,
        "Premio_Alto": premio_alto,
        "Acumulou_flag": acumulou_flag,
        "Acum_3x": acum_3x,
        "Prev_Acum": prev_acum,
        "Primeiro_Apos_Ganho": primeiro_apos_ganho,
        "Valor_Acumulado": valor_acumulado,
        "Estimativa_Premio_Acumulado": estimativa_premio_acumulado,
        "Valor_Arrecadado": valor_arrecadado
    }
    return dados

def generate_deterministic_fields(concurso_alvo=2927, base_dir=None, data_alvo=None, concurso_base=None, out_dir=None):
    _dbg(20, f"Gerando campos determinísticos para concurso {concurso_alvo}...")
    base_path = Path(base_dir or Path.cwd())
    dados_dir = base_path / "Dados_mega_formulas"
    hist_path = dados_dir / "mega_historico_completo.xlsx"

    # inferir data se não informada
    if not data_alvo:
        if hist_path.exists():
            try:
                df_hist = pd.read_excel(hist_path)
                col_conc = next(c for c in df_hist.columns if "concurso" in str(c).lower())
                col_data = next(c for c in df_hist.columns if "data" in str(c).lower())
                mask = df_hist[col_conc] == concurso_alvo
                if mask.any():
                    data_str = df_hist.loc[mask, col_data].iloc[0]
                    data_alvo = pd.to_datetime(data_str).strftime("%Y-%m-%d")
                    _dbg(20, f"Data inferida do histórico: {data_alvo}")
                else:
                    _dbg(20, "Concurso alvo não encontrado no histórico; exija data_alvo manual.")
                    raise FileNotFoundError("Concurso alvo não encontrado no histórico. Informe data_alvo.")
            except Exception as e:
                _dbg(99, f"Falha ao inferir data do histórico: {e}")
                raise
        else:
            raise FileNotFoundError("Histórico não encontrado e nenhuma data manual informada.")

    data_obj = pd.to_datetime(data_alvo)
    campos = calcular_campos_deterministicos(data_obj, concurso_alvo=concurso_alvo, concurso_base=concurso_base)
    df = pd.DataFrame([campos])

    out_path = Path(out_dir or dados_dir / "outputs")
    out_path.mkdir(parents=True, exist_ok=True)
    excel_file = out_path / f"deterministic_future_{concurso_alvo}.xlsx"
    df.to_excel(excel_file, index=False)
    _dbg(20, f"Arquivo salvo: {excel_file.resolve()}")
    _dbg(20, f"Total de campos gerados: {len(df.columns)}")
    return df

# Execução direta (demo)
if __name__ == "__main__":
    # Exemplo com data que você usou anteriormente
    generate_deterministic_fields(concurso_alvo=2927, data_alvo="2025-10-14")

























# ==========================================================================================
# BLOCO 6-E — Etapa C + D
#  - C: montar df_hist (pesos A + determinísticos B) e calcular similaridade com df_alvo
#  - D: herdar pesos futuros (W_future_*, R_future_*) via média ponderada por similaridade
#
# Saídas:
#  - Dados_mega_formulas/outputs/mega_hist_weights_deterministics.csv  (base histórica unida)
#  - Dados_mega_formulas/outputs/similarity_ranking_alvo_<concurso>.xlsx (ranking + detalhes)
#  - Dados_mega_formulas/outputs/top_similars_alvo_<concurso>.xlsx (top-K)
#  - Dados_mega_formulas/outputs/weights_inferred_alvo_<concurso>.csv (W_future, R_future)
#
# Logs com prefixo [BLOCO6 DEBUG 21]
# ==========================================================================================

import os
import math
import pandas as pd
import numpy as np
from pathlib import Path

def _dbg(msg):
    print(f"[BLOCO6-E — Etapa C + D DEBUG 21] {msg}")

# --------------------------
# Configurações principais
# --------------------------
# [BLOCO567-FIX] alvo dinamico: ultimo concurso do historico + 1 (em vez de 2927 fixo)
def _detectar_concurso_alvo():
    try:
        import pandas as _pd
        from pathlib import Path as _P
        _hist = _P.cwd() / "Dados_mega_formulas" / "mega_historico_completo.xlsx"
        if _hist.exists():
            _df = _pd.read_excel(_hist)
            for _c in _df.columns:
                if "concurso" in str(_c).lower():
                    return int(_df[_c].max()) + 1
    except Exception:
        pass
    return 2927
DEFAULT_CONCURSO_ALVO = _detectar_concurso_alvo()
TOP_K = 10  # número de históricos a usar para ponderar pesos futuros
BASE_DIR = Path.cwd()
DADOS_DIR = BASE_DIR / "Dados_mega_formulas"
INGEST_DIR = DADOS_DIR / "ingest_block_01"
OUT_DIR = DADOS_DIR / "outputs"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Arquivos esperados (tentativas robustas)
CANDIDATES_FILE = INGEST_DIR / "prediction_formula_grouped.csv"   # grupo A (pesos/palpites)
HIST_FILE = DADOS_DIR / "mega_historico_completo.xlsx"
ALVO_FILE_TEMPLATE = OUT_DIR / "deterministic_future_{}.xlsx"

# Campos determinísticos que queremos comparar (ordem/importância configurável)
# Ajuste conforme seu uso — combine com o que BLOCO6 usa.
DETERMINISTIC_FIELDS = [
    "Ano","Mes","Dia","DiaDaSemana","NumeroSemanaISO","Trimestre","Semestre",
    "AnoBissexto","DiaDoAno","FinalDeSemana","ParidadeDoDia","DiaDoMes","SemanaDoMes",
    "FeriadoBrasil","DiasAteProximoFeriado","DiaEspecialMundial","IdadeDaLua","FaseDaLua",
    "SignoSolar","PercentualIluminado","EnergiaLunar","ElementoZodiacal","PolaridadeZodiacal",
    "DiaAstronomico","SemanaDoAno","NumeroDiaNoAno","Bimestre","Quadrimestre","DiaDoTrimestre",
    "DiaDoSemestre","DiasRestantesAno","ParidadeDaSemana","Dia_Juliano","FaseDaLua_code",
    "SignoSolar_code","Ano_Bissexto","ΔDias","Feriado_Nacional"
]
# Se no seu histórico os nomes differirem por caixa, o código tentará casar ignorando caixa.

# Campos de pesos esperados (12)
W_COLS = ["W_base_0","W_base_1","W_base_2","W_base_3","W_base_4","W_base_5"]
R_COLS = ["R_H_0","R_H_1","R_H_2","R_H_3","R_H_4","R_H_5"]
EXPECTED_WEIGHT_COLS = W_COLS + R_COLS

# Tolerâncias para "parcial" (0.5) para alguns campos numéricos — ajuste se quiser
NUMERIC_TOLERANCES = {
    # campo: tolerance absolute or relative rule (absolute here)
    "IdadeDaLua": 2.0,
    "PercentualIluminado": 5.0,   # percent points
    "EnergiaLunar": 0.05,
    "Dia_Juliano": 10.0,
    "DiasAteProximoFeriado": 7.0,
    "DiaDoAno": 3.0
}

# --------------------------
# Helpers
# --------------------------
def find_file_candidates():
    """Retorna os paths dos arquivos detectados (pesos / history / alvo)."""
    # [BLOCO567-FIX] busca robusta do arquivo de pesos.
    # O 'prediction_formula_grouped.csv' nunca e gerado pelo fluxo atual,
    # entao caimos para df_full.csv (tem w_base_0..5 e r_h_0..5 por concurso),
    # depois df_core.csv. Qualquer um serve como fonte de pesos no merge.
    candidate_paths = []
    if CANDIDATES_FILE.exists():
        candidate_paths.append(CANDIDATES_FILE)
    else:
        for f in INGEST_DIR.glob("*group*.csv"):
            candidate_paths.append(f)
    if not candidate_paths:
        # fallback 1: df_full.csv (pesos por concurso)
        _df_full = INGEST_DIR / "df_full.csv"
        if _df_full.exists():
            candidate_paths.append(_df_full)
            print(f"[BLOCO567-FIX] usando df_full.csv como fonte de pesos: {_df_full}")
    if not candidate_paths:
        # fallback 2: df_core.csv
        _df_core = INGEST_DIR / "df_core.csv"
        if _df_core.exists():
            candidate_paths.append(_df_core)
            print(f"[BLOCO567-FIX] usando df_core.csv como fonte de pesos: {_df_core}")
    if not candidate_paths:
        raise FileNotFoundError(f"Arquivo de grupos/pesos não encontrado em {INGEST_DIR}")
    hist_path = HIST_FILE if HIST_FILE.exists() else None
    if hist_path is None:
        raise FileNotFoundError(f"Histórico não encontrado: {HIST_FILE}")
    return candidate_paths[0], hist_path

def normalizar_colnames(df):
    """Mapeia colnames para forma mais amigável (strip e lower)."""
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    return df

def find_concurso_col(df):
    """Tenta descobrir a coluna que contém o número do concurso."""
    cols = [c for c in df.columns if "concurso" in str(c).lower()]
    if cols:
        return cols[0]
    # fallback: coluna 'Concurso_Base' ou 'concurso_base'
    for c in df.columns:
        if "base" in str(c).lower() and "concurso" in str(c).lower():
            return c
    # última alternativa: primeira coluna int-ish
    for c in df.columns:
        if pd.api.types.is_integer_dtype(df[c]) or df[c].apply(lambda x: isinstance(x,int)).any():
            return c
    raise KeyError("Não foi possível detectar coluna de 'concurso' automaticamente.")

def harmonize_names(df):
    """Retorna df com colunas padronizadas: strip, lower onde aplicável e copia."""
    df = df.copy()
    mapping = {}
    for c in df.columns:
        mapping[c] = str(c).strip()
    df.rename(columns=mapping, inplace=True)
    return df

# --------------------------
# Similaridade por campo
# --------------------------
def score_field(val_a, val_b, field):
    """Retorna 1.0 (igual), 0.5 (parcial similar), 0.0 (diferente)."""
    # tratar NaNs: se ambos NaN => igual? No pipeline preferimos 0 (não informativo).
    if pd.isna(val_a) and pd.isna(val_b):
        return 0.0
    if pd.isna(val_a) or pd.isna(val_b):
        return 0.0

    # try numeric comparison
    try:
        va = float(val_a)
        vb = float(val_b)
        if np.isclose(va, vb, atol=1e-9):
            return 1.0
        tol = NUMERIC_TOLERANCES.get(field, None)
        if tol is not None:
            if abs(va - vb) <= tol:
                return 0.5
        # for many numeric fields, equality is required; else 0
        return 0.0
    except Exception:
        # string / categorical
        sa = str(val_a).strip().lower()
        sb = str(val_b).strip().lower()
        if sa == sb:
            return 1.0
        # tentativa de similaridade simples (prefix/sufix or substring) => parcial
        if sa in sb or sb in sa:
            return 0.5
        return 0.0

def calc_similarity_row(row, alvo_row, fields):
    """Calcula sim_det entre uma linha histórica e o alvo (soma normalizada 0..1)."""
    total = 0.0
    max_score = float(len(fields))  # sum of 1s
    for f in fields:
        # tentar casar nome de coluna ignorando caixa
        variants = [f, f.lower(), f.capitalize(), f.upper()]
        found = None
        for v in variants:
            if v in row.index:
                found = v; break
        if found is None:
            # fallback: procurar coluna com substring
            for col in row.index:
                if str(col).strip().lower() == str(f).strip().lower():
                    found = col; break
        if found is None:
            # campo não presente → conta 0 (não penaliza demais)
            continue
        score = score_field(row[found], alvo_row.get(found, np.nan), f)
        total += score
    # normaliza para 0..1
    if max_score == 0:
        return 0.0
    return total / max_score

# --------------------------
# Pipeline principal
# --------------------------
def run_etapa_C_D(concurso_alvo=DEFAULT_CONCURSO_ALVO, top_k=TOP_K, base_dir=BASE_DIR):
    _dbg(f"Iniciando Etapa C + D para alvo={concurso_alvo} (top_k={top_k})")

    # localizar arquivos
    try:
        pesos_file, hist_file = find_file_candidates()
        _dbg(f"Lendo file pesos/grouped: {pesos_file}")
        _dbg(f"Lendo histórico: {hist_file}")
    except Exception as e:
        _dbg(f"ERRO localizando arquivos: {e}")
        raise

    df_pesos = pd.read_csv(pesos_file)
    df_hist = pd.read_excel(hist_file)

    df_pesos = normalizar_colnames(df_pesos)
    df_hist = normalizar_colnames(df_hist)

    # leitura do df_alvo gerado pelo BLOCO6-E Etapa A
    alvo_file = ALVO_FILE_TEMPLATE.with_name(f"deterministic_future_{concurso_alvo}.xlsx")
    if not alvo_file.exists():
        # também tenta caminho relativo no outputs
        alvo_file = OUT_DIR / f"deterministic_future_{concurso_alvo}.xlsx"
    if not alvo_file.exists():
        # [BLOCO567-FIX] gera o deterministic_future automaticamente (Etapa A)
        # em vez de abortar. Usa o historico para inferir a data do alvo.
        _dbg(f"[BLOCO567-FIX] deterministic_future_{concurso_alvo}.xlsx nao existe — gerando via Etapa A...")
        try:
            generate_deterministic_fields(concurso_alvo=concurso_alvo, base_dir=str(BASE_DIR))
        except Exception as _e_gen:
            _dbg(f"[BLOCO567-FIX] falha gerando deterministic_future: {_e_gen}")
        # tenta de novo apos gerar
        alvo_file = OUT_DIR / f"deterministic_future_{concurso_alvo}.xlsx"
        if not alvo_file.exists():
            raise FileNotFoundError(f"Arquivo do ALVO não encontrado e nao pode ser gerado: deterministic_future_{concurso_alvo}.xlsx")
    _dbg(f"Lendo df_alvo de: {alvo_file}")
    df_alvo = pd.read_excel(alvo_file)
    # garantir colnames padronizados
    df_alvo = normalizar_colnames(df_alvo)
    alvo_row = df_alvo.iloc[0].to_dict()

    # detectar coluna de concurso em df_pesos e df_hist
    conc_col_pesos = find_concurso_col(df_pesos)
    conc_col_hist = find_concurso_col(df_hist)
    _dbg(f"Coluna concurso em pesos: {conc_col_pesos} | em histórico: {conc_col_hist}")

    # padronizar nome da coluna de merge para 'Concurso' nos dois DFs
    df_pesos = df_pesos.rename(columns={conc_col_pesos: "Concurso"})
    df_hist = df_hist.rename(columns={conc_col_hist: "Concurso"})

    # Se df_pesos contém vetores de pesos (W/R) por concurso, use diretamente.
    # Caso contrário, se df_pesos já é agrupado por 'Concurso_Base', ela contém os palpites; mas esperamos W/R nas colunas do histórico.
    # Tentamos unir: primeiro, se df_pesos tem W/R colunas, mantemos; se não, dependemos de W/R no df_hist.
    # Normalizar nomes de colunas de pesos no df_hist (se presentes)
    existing_weight_cols = [c for c in EXPECTED_WEIGHT_COLS if c in df_pesos.columns or c in df_hist.columns]
    _dbg(f"Colunas de peso detectadas (existentes): {existing_weight_cols}")

    # Criar df_hist_full: preferir colunas de pesos em df_pesos, mas completar com df_hist se faltar
    # 1) merge df_pesos x df_hist sobre 'Concurso' (inner join)
    df_hist_full = pd.merge(df_pesos, df_hist, on="Concurso", how="inner", suffixes=("_A","_B"))
    _dbg(f"Interseção após merge (pesos x histórico): {len(df_hist_full)} linhas")

    if df_hist_full.empty:
        _dbg("⚠️ Merge resultou em DataFrame vazio — verifique colunas de 'Concurso' e conteúdos.")
        return

    # Padronizar colnames (strip)
    df_hist_full.columns = [str(c).strip() for c in df_hist_full.columns]

    # Salvar base completa para inspeção
    hist_full_path = OUT_DIR / "mega_hist_weights_deterministics.csv"
    df_hist_full.to_csv(hist_full_path, index=False)
    _dbg(f"Base histórica unida salva em: {hist_full_path}")

    # Determinar lista final de campos determinísticos a comparar,
    # mapeando nomes ignorando caixa para as colunas presentes em df_hist_full or df_alvo.
    present_fields = []
    for f in DETERMINISTIC_FIELDS:
        # procurar coluna exata (case-insensitive)
        found = None
        for col in df_hist_full.columns:
            if str(col).strip().lower() == str(f).strip().lower():
                found = col; break
        # se não encontrou, procurar em df_alvo
        if found is None:
            for col in df_alvo.columns:
                if str(col).strip().lower() == str(f).strip().lower():
                    found = col; break
        if found:
            present_fields.append(found)
    _dbg(f"Campos determinísticos considerados para similaridade ({len(present_fields)}): {present_fields}")

    # Calcular similaridade entre df_alvo e cada linha de df_hist_full
    _dbg("Calculando similaridade determinística (sim_det) por linha...")
    sim_list = []
    for idx, row in df_hist_full.iterrows():
        sim = calc_similarity_row(row, alvo_row, present_fields)
        sim_list.append(sim)
    df_hist_full["sim_det_raw"] = sim_list
    # normalizar (ja em 0..1), mas proteger caso variância zero
    max_sim = df_hist_full["sim_det_raw"].max() if len(df_hist_full) > 0 else 1.0
    if max_sim <= 0:
        df_hist_full["sim_det"] = df_hist_full["sim_det_raw"]
    else:
        df_hist_full["sim_det"] = df_hist_full["sim_det_raw"]  # já está 0..1 pela implementação

    # Ordernar por sim_det desc
    df_hist_full.sort_values("sim_det", ascending=False, inplace=True)

    # Salvar ranking completo em Excel
    ranking_path = OUT_DIR / f"similarity_ranking_alvo_{concurso_alvo}.xlsx"
    try:
        df_hist_full.to_excel(ranking_path, index=False)
        _dbg(f"Ranking completo salvo: {ranking_path}")
    except Exception as e:
        _dbg(f"Falha ao salvar ranking Excel: {e}; salvando CSV.")
        csv_ranking = OUT_DIR / f"similarity_ranking_alvo_{concurso_alvo}.csv"
        df_hist_full.to_csv(csv_ranking, index=False)
        _dbg(f"Ranking salvo em CSV: {csv_ranking}")

    # Selecionar top-K (filtrar sim_det > 0)
    df_topk = df_hist_full[df_hist_full["sim_det"] > 0].head(top_k)
    if df_topk.empty:
        _dbg("⚠️ Top-K vazio (nenhum histórico com similaridade > 0). Não será possível inferir pesos.")
    else:
        topk_path = OUT_DIR / f"top_similars_alvo_{concurso_alvo}.xlsx"
        df_topk.to_excel(topk_path, index=False)
        _dbg(f"Top-{top_k} candidatos salvos: {topk_path}")
        _dbg("Top-K (sim_det, Concurso):")
        for i, r in df_topk.head(top_k).iterrows():
            _dbg(f"  - concurso {r.get('Concurso')} -> sim_det={r.get('sim_det'):.4f}")

    # --------------------------
    # Herdagem ponderada dos pesos (W_base_* e R_H_*)
    # --------------------------
    _dbg("Calculando pesos futuros (W_future_*, R_future_*) via média ponderada por sim_det dos top-K")

    # descobrir colunas de W e R no df_hist_full
    weight_cols_found = [c for c in EXPECTED_WEIGHT_COLS if c in df_hist_full.columns]
    _dbg(f"Colunas de pesos detectadas no histórico unido: {weight_cols_found}")

    inferred = {}
    if df_topk.empty or not weight_cols_found:
        _dbg("Aviso: não há dados suficientes (topk ou colunas de pesos ausentes) para inferir pesos.")
        # preencher com zeros ou NaN para consistência
        for c in W_COLS + R_COLS:
            inferred[c] = np.nan
    else:
        weights = df_topk["sim_det"].values
        # se todos zero, fallback para pesos iguais
        if np.allclose(weights, 0):
            weights = np.ones_like(weights)
        weight_sum = np.nansum(weights)
        for col in W_COLS + R_COLS:
            if col in df_topk.columns:
                vals = df_topk[col].astype(float).values
                # média ponderada defensiva
                val = np.nansum(vals * weights) / (weight_sum if weight_sum!=0 else len(vals))
                inferred[col] = float(val)
            else:
                inferred[col] = np.nan

    # salvar inferred weights
    inferred_path = OUT_DIR / f"weights_inferred_alvo_{concurso_alvo}.csv"
    pd.DataFrame([inferred]).to_csv(inferred_path, index=False)
    _dbg(f"Pesos inferidos salvos: {inferred_path}")

    # Exibir resumo no terminal
    _dbg("Pesos inferidos (resumo):")
    for col in W_COLS + R_COLS:
        _dbg(f"  {col}: {inferred.get(col)}")

    # Relatório explicativo breve
    _dbg("Relatório: como inferimos os pesos")
    _dbg(f"  - Concurso alvo: {concurso_alvo}")
    _dbg(f"  - Campos usados (N): {len(present_fields)}")
    _dbg(f"  - Top-K usados para média ponderada: {len(df_topk)} (K={top_k})")
    _dbg("  - Método: média ponderada por sim_det (similaridade determinística normalizada).")

    _dbg("Etapa C + D concluída com sucesso.")
    return {
        "df_hist_full_path": str(hist_full_path),
        "ranking_path": str(ranking_path),
        "topk_path": str(topk_path) if not df_topk.empty else None,
        "inferred_weights_path": str(inferred_path),
        "inferred_weights": inferred
    }

# --------------------------
# Execução direta
# --------------------------
if __name__ == "__main__":
    resultado = run_etapa_C_D(concurso_alvo=DEFAULT_CONCURSO_ALVO, top_k=TOP_K)
    _dbg(f"Resultado resumo: {resultado}")





















# ==========================================================================================
# 🧩 BLOCO 6-E — Etapa E
# ------------------------------------------------------------------------------------------
# Gera o palpite determinístico usando os pesos inferidos (W_future_* e R_future_*)
# e as informações dos top-similares (top_similars_alvo_<concurso>.xlsx).
#
# Saídas:
#  - Dados_mega_formulas/outputs/prediction_final_top6_<concurso>.csv
#  - Dados_mega_formulas/outputs/prediction_final_candidates_<concurso>.csv
#
# Log prefix: [BLOCO6 DEBUG 22]
# ==========================================================================================
import os
import math
import random
from pathlib import Path
from itertools import combinations
import numpy as np
import pandas as pd

# -------------------------
def _dbg(msg):
    print(f"[BLOCO 6-E — Etapa E DEBUG 22] {msg}")

# -------------------------
def safe_read_csv(path):
    try:
        return pd.read_csv(path)
    except Exception as e:
        _dbg(f"Falha ao ler CSV {path}: {e}")
        return None

def safe_read_excel(path):
    try:
        return pd.read_excel(path)
    except Exception as e:
        _dbg(f"Falha ao ler Excel {path}: {e}")
        return None

# -------------------------
def normalize_weights_dict(weights_dict, method="tanh"):
    """Normaliza o dicionário de pesos para um fator agregável.
       method: 'tanh' | 'minmax' | None
    """
    vals = np.array(list(weights_dict.values()), dtype=float)
    if method == "tanh":
        norm = np.tanh(vals / (np.nanstd(vals) + 1e-9))  # escala robusta
    elif method == "minmax":
        mn, mx = np.nanmin(vals), np.nanmax(vals)
        if mx == mn:
            norm = np.zeros_like(vals)
        else:
            norm = (vals - mn) / (mx - mn)
    else:
        norm = vals
    out = dict(zip(weights_dict.keys(), norm))
    return out

# -------------------------
def compute_number_freq(df_hist, contests_list):
    """
    Conta frequência dos números (colunas 'Número 1'..'Número 6') 
    apenas nos concursos especificados em contests_list.
    Retorna: counts (dict número->contagem), freq_norm (dict número->0..1)
    """
    # Detectar colunas que contêm os números sorteados
    cols = [c for c in df_hist.columns if str(c).strip().lower().startswith(("número", "numero"))]
    if not cols:
        # tenta alguns nomes comuns alternativos
        possible = ["bola 1","bola 2","bola 3","bola 4","bola 5","bola 6"]
        cols = [c for c in df_hist.columns if any(p in c.lower() for p in possible)]
    if not cols:
        raise ValueError("❌ Não foi possível detectar colunas de números no histórico.")

    # Seleciona concursos alvo (ou todos, se contests_list vazio)
    if contests_list and len(contests_list) > 0:
        concurso_col = next((c for c in df_hist.columns if "concurso" in c.lower()), df_hist.columns[0])
        df_top = df_hist[df_hist[concurso_col].astype(str).isin([str(c) for c in contests_list])]
    else:
        df_top = df_hist.copy()

    counts = {i: 0 for i in range(1, 61)}
    for c in cols:
        vals = df_top[c].dropna().astype(float).astype(int).tolist()
        for v in vals:
            if 1 <= v <= 60:
                counts[v] += 1

    total = sum(counts.values())
    if total == 0:
        freq_norm = {n: 0.0 for n in counts}
    else:
        maxc = max(counts.values()) or 1
        freq_norm = {n: counts[n] / maxc for n in counts}

    return counts, freq_norm


# -------------------------
def generate_candidates_greedy(top6, n_candidates=30, allow_duplicates=False):
    """Gera variações greedy a partir do top6:
       - troca 1-2 números por números próximos em ranking
       - mistura por permutações aleatórias
    """
    candidates = set()
    base = tuple(sorted(int(x) for x in top6))
    candidates.add(base)
    rng = random.Random(42)
    numbers = list(range(1,61))
    attempts = 0
    while len(candidates) < n_candidates and attempts < n_candidates*10:
        attempts += 1
        # escolhe quantas trocar: 1 ou 2
        k = rng.choice([1,1,2])
        to_replace = rng.sample(list(base), k)
        pool = [n for n in numbers if n not in base]
        new_nums = base[:]
        for tr in to_replace:
            # pick replacement from pool biased randomly
            if not pool:
                break
            repl = rng.choice(pool)
            new_nums = list(new_nums)
            new_nums.remove(tr)
            new_nums.append(repl)
        cand = tuple(sorted(new_nums))
        if allow_duplicates:
            candidates.add(cand)
        else:
            if cand not in candidates:
                candidates.add(cand)
    # ensure top6 at beginning
    cand_list = [list(c) for c in sorted(candidates, key=lambda x: (-len(set(x)&set(base)), x))][:n_candidates]
    return cand_list

# -------------------------
def compute_number_scores(freq_norm, global_weight_factor):
    """score = freq_norm * number_factor, where number_factor = 1 + global_weight_factor * (freq_norm - 0.5) * 2"""
    scores = {}
    for n, f in freq_norm.items():
        factor = 1.0 + global_weight_factor * ((f - 0.5) * 2.0)
        scores[n] = f * factor
    # normalize to 0..1
    arr = np.array(list(scores.values()), dtype=float)
    if arr.max() > 0:
        mm = arr.max()
        for k in scores:
            scores[k] = scores[k] / mm
    return scores

# -------------------------
def pick_top6_from_scores(scores):
    sorted_nums = sorted(scores.items(), key=lambda x: (-x[1], x[0]))
    top6 = [int(n) for n, s in sorted_nums[:6]]
    return sorted(top6), dict(sorted_nums[:15])  # top6 and top15 preview

# -------------------------
def run_block_06F_generate_prediction(concurso_alvo=2927, base_dir=None,
                                      inferred_weights_file=None,
                                      top_similars_file=None,
                                      df_hist_weights_det_file=None,
                                      df_hist_full_file=None,
                                      top_k=10, n_candidates=30,
                                      normalize_method="tanh",
                                      out_dir=None):
    _dbg(f"Iniciando BLOCO 6-F — geração do palpite determinístico para alvo={concurso_alvo}")

    base_path = Path(base_dir or Path.cwd())
    dados_dir = base_path / "Dados_mega_formulas"
    out_path = Path(out_dir or dados_dir / "outputs")
    out_path.mkdir(parents=True, exist_ok=True)

    # Default file detection
    inferred_weights_file = Path(inferred_weights_file or out_path / f"weights_inferred_alvo_{concurso_alvo}.csv")
    top_similars_file = Path(top_similars_file or out_path / f"top_similars_alvo_{concurso_alvo}.xlsx")
    df_hist_weights_det_file = Path(df_hist_weights_det_file or out_path / "mega_hist_weights_deterministics.csv")
    df_hist_full_file = Path(df_hist_full_file or (dados_dir / "mega_historico_completo.xlsx"))

    _dbg(f"Lendo pesos inferidos: {inferred_weights_file}")
    if not inferred_weights_file.exists():
        _dbg("Arquivo de pesos inferidos não encontrado. Abortando.")
        return None
    df_w = safe_read_csv(inferred_weights_file)
    if df_w is None:
        _dbg("Erro ao carregar pesos inferidos.")
        return None
    # support two formats: single-row with columns or two-col key/value
    if df_w.shape[0] == 1 and df_w.shape[1] >= 12:
        weights_dict = df_w.iloc[0].to_dict()
    else:
        # try key,value
        if 'key' in df_w.columns and 'value' in df_w.columns:
            weights_dict = dict(zip(df_w['key'].astype(str), df_w['value'].astype(float)))
        else:
            # fallback: first two columns
            weights_dict = dict(zip(df_w.iloc[:,0].astype(str), df_w.iloc[:,1].astype(float)))

    # Normalize weights to compute a single global_weight_factor
    w_norm = normalize_weights_dict(weights_dict, method=normalize_method)
    # global_weight_factor: mean of normalized W_base_* and R_H_* (if present)
    keys_w = [k for k in w_norm.keys() if str(k).lower().startswith("w_base") or str(k).lower().startswith("r_h") or str(k).lower().startswith("r_h_")]
    if not keys_w:
        # fallback: take all values
        keys_w = list(w_norm.keys())
    global_weight_factor = float(np.nanmean([w_norm[k] for k in keys_w]))
    _dbg(f"Global weight factor (norm method={normalize_method}): {global_weight_factor:.6f}")

    # Read top_similars to get top-K contests; if absent, fallback to similarity ranking
    contests_topk = []
    if top_similars_file.exists():
        df_topk = safe_read_excel(top_similars_file)
        if df_topk is not None:
            # try column names
            possible_cols = [c for c in df_topk.columns if 'concurso' in str(c).lower()]
            if possible_cols:
                contests_topk = df_topk[possible_cols[0]].dropna().astype(int).tolist()[:top_k]
            else:
                contests_topk = df_topk.iloc[:,0].dropna().astype(int).tolist()[:top_k]
    else:
        _dbg(f"Top similars file not found: {top_similars_file}. Will attempt to use full histogram for freq.")

    # Read historical file for number frequencies
    df_hist = None
    if df_hist_weights_det_file.exists():
        _dbg(f"Lendo base histórica unida (pesos+determinísticos): {df_hist_weights_det_file}")
        try:
            df_hist = pd.read_csv(df_hist_weights_det_file)
        except Exception as e:
            _dbg(f"Falha ao ler {df_hist_weights_det_file}: {e}")
            df_hist = None

    if df_hist is None:
        if df_hist_full_file.exists():
            _dbg(f"Lendo histórico completo: {df_hist_full_file}")
            df_hist = safe_read_excel(df_hist_full_file)
        else:
            _dbg("Nenhuma base histórica disponível. Abortando.")
            return None

    # Compute number frequencies using contests_topk (if present) else use full history
    counts, freq_norm = compute_number_freq(df_hist, contests_topk)
    _dbg("Frequências calculadas (exemplo top 10 por contagem):")
    top_counts = sorted(counts.items(), key=lambda x: -x[1])[:10]
    _dbg("   " + ", ".join([f"{n}:{c}" for n,c in top_counts]))

    # compute final scores for numbers
    scores = compute_number_scores(freq_norm, global_weight_factor)
    top6, top15_preview = pick_top6_from_scores(scores)
    _dbg(f"Palpite TOP6 (por score): {top6}")
    _dbg("Top-15 preview (num:score): " + ", ".join([f"{k}:{round(v,3)}" for k,v in top15_preview.items()]))

    # Generate candidate combinations
    candidates = generate_candidates_greedy(top6, n_candidates=n_candidates)
    # Ensure unique & sorted rows
    candidates_sorted = [sorted(map(int, cand)) for cand in candidates]
    df_candidates = pd.DataFrame(candidates_sorted, columns=[f"num{i+1}" for i in range(6)])
    top6_df = pd.DataFrame([sorted(top6)], columns=[f"num{i+1}" for i in range(6)])

    # Save outputs
    top6_file = out_path / f"prediction_final_top6_{concurso_alvo}.csv"
    cand_file = out_path / f"prediction_final_candidates_{concurso_alvo}.csv"
    df_candidates.to_csv(cand_file, index=False)
    top6_df.to_csv(top6_file, index=False)
    _dbg(f"Palpite TOP6 salvo: {top6_file}")
    _dbg(f"{len(df_candidates)} candidatos salvos: {cand_file}")

    # Save diagnostic summary
    summary = {
        "alvo": concurso_alvo,
        "top_k_used": top_k,
        "n_candidates": len(df_candidates),
        "top6": top6,
        "global_weight_factor": global_weight_factor,
        "weights_file": str(inferred_weights_file.resolve()),
    }
    summary_file = out_path / f"prediction_summary_{concurso_alvo}.json"
    try:
        import json
        with open(summary_file, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
        _dbg(f"Resumo salvo: {summary_file}")
    except Exception as e:
        _dbg(f"Falha ao salvar resumo: {e}")

    return {
        "top6_file": str(top6_file.resolve()),
        "candidates_file": str(cand_file.resolve()),
        "summary_file": str(summary_file.resolve()),
        "top6": top6,
        "scores_preview": top15_preview
    }

# -------------------------
if __name__ == "__main__":
    # Execução demo (ajuste caminhos se necessário)
    run_block_06F_generate_prediction(concurso_alvo=2927,
                                      base_dir=None,
                                      inferred_weights_file=None,
                                      top_similars_file=None,
                                      df_hist_weights_det_file=None,
                                      df_hist_full_file=None,
                                      top_k=10,
                                      n_candidates=30,
                                      normalize_method="tanh")
























# ==========================================================================================
# 🧩 BLOCO 6-E — Etapa E
# ------------------------------------------------------------------------------------------
# Gera o palpite determinístico usando os pesos inferidos (W_future_* e R_future_*)
# e as informações dos top-similares (top_similars_alvo_<concurso>.xlsx).
#
# Saídas:
#  - Dados_mega_formulas/outputs/prediction_final_top6_<concurso>.csv
#  - Dados_mega_formulas/outputs/prediction_final_candidates_<concurso>.csv
#  - Dados_mega_formulas/outputs/prediction_combinations_<concurso>.csv
#  - Dados_mega_formulas/outputs/prediction_summary_<concurso>.json
#
# Log prefix: [BLOCO 6-E — Etapa E DEBUG 23]
# ==========================================================================================
import os
import math
import json
import random
from pathlib import Path
from itertools import combinations
import numpy as np
import pandas as pd


# ------------------------- FUNÇÕES DE SUPORTE -------------------------
def _dbg(msg):
    print(f"[BLOCO 6-E — Etapa E DEBUG 23] {msg}")


def safe_read_csv(path):
    try:
        return pd.read_csv(path)
    except Exception as e:
        _dbg(f"Falha ao ler CSV {path}: {e}")
        return None


def safe_read_excel(path):
    try:
        return pd.read_excel(path)
    except Exception as e:
        _dbg(f"Falha ao ler Excel {path}: {e}")
        return None


def normalize_weights_dict(weights_dict, method="tanh"):
    """Normaliza o dicionário de pesos para gerar um fator global de influência."""
    vals = np.array(list(weights_dict.values()), dtype=float)
    if method == "tanh":
        norm = np.tanh(vals / (np.nanstd(vals) + 1e-9))
    elif method == "minmax":
        mn, mx = np.nanmin(vals), np.nanmax(vals)
        norm = np.zeros_like(vals) if mx == mn else (vals - mn) / (mx - mn)
    else:
        norm = vals
    return dict(zip(weights_dict.keys(), norm))


def compute_number_freq(df_hist, contests_list):
    """Conta frequência dos números sorteados nos concursos indicados."""
    cols = [c for c in df_hist.columns if str(c).lower().startswith(("número", "numero", "bola"))]
    if not cols:
        raise ValueError("❌ Não foi possível detectar colunas de números no histórico.")

    if contests_list and len(contests_list) > 0:
        concurso_col = next((c for c in df_hist.columns if "concurso" in c.lower()), df_hist.columns[0])
        df_top = df_hist[df_hist[concurso_col].astype(str).isin([str(c) for c in contests_list])]
    else:
        df_top = df_hist.copy()

    counts = {i: 0 for i in range(1, 61)}
    for c in cols:
        vals = df_top[c].dropna().astype(float).astype(int).tolist()
        for v in vals:
            if 1 <= v <= 60:
                counts[v] += 1

    maxc = max(counts.values()) or 1
    freq_norm = {n: counts[n] / maxc for n in counts}
    return counts, freq_norm


def compute_number_scores(freq_norm, global_weight_factor):
    """Score final de cada número com ajuste do peso global."""
    scores = {}
    for n, f in freq_norm.items():
        factor = 1.0 + global_weight_factor * ((f - 0.5) * 2.0)
        scores[n] = f * factor

    arr = np.array(list(scores.values()), dtype=float)
    if arr.max() > 0:
        mm = arr.max()
        for k in scores:
            scores[k] /= mm
    return scores


def pick_top6_from_scores(scores):
    """Seleciona top6 e gera prévia top15."""
    sorted_nums = sorted(scores.items(), key=lambda x: (-x[1], x[0]))
    top6 = [int(n) for n, _ in sorted_nums[:6]]
    top15 = dict(sorted_nums[:15])
    return sorted(top6), top15


def generate_candidates_balanced(top6, scores, n_candidates=30):
    """Gera candidatos únicos e realistas com pequenas variações no top6."""
    rng = random.Random(42)
    all_nums = list(scores.keys())
    sorted_by_score = sorted(all_nums, key=lambda x: -scores[x])
    base = sorted(top6)
    candidates = {tuple(base)}

    while len(candidates) < n_candidates:
        cand = base.copy()
        to_swap = rng.sample(base, rng.choice([1, 2]))
        swap_pool = sorted_by_score[rng.randint(5, 25):rng.randint(26, 45)]
        for n in to_swap:
            cand.remove(n)
            cand.append(rng.choice(swap_pool))
        cand = tuple(sorted(set(cand)))
        if len(cand) == 6:
            candidates.add(cand)
    return [list(c) for c in candidates]


# ------------------------- BLOCO PRINCIPAL -------------------------
def run_block_06E_generate_prediction(concurso_alvo=2927, base_dir=None, top_k=10,
                                      n_candidates=30, normalize_method="tanh"):
    _dbg(f"Iniciando BLOCO 6-E — Etapa E para alvo={concurso_alvo}")

    base_path = Path(base_dir or Path.cwd())
    dados_dir = base_path / "Dados_mega_formulas"
    out_path = dados_dir / "outputs"
    out_path.mkdir(parents=True, exist_ok=True)

    inferred_weights_file = out_path / f"weights_inferred_alvo_{concurso_alvo}.csv"
    top_similars_file = out_path / f"top_similars_alvo_{concurso_alvo}.xlsx"
    df_hist_weights_det_file = out_path / "mega_hist_weights_deterministics.csv"
    df_hist_full_file = dados_dir / "mega_historico_completo.xlsx"

    # === LEITURA DOS PESOS INFERIDOS ===
    _dbg(f"Lendo pesos inferidos: {inferred_weights_file}")
    df_w = safe_read_csv(inferred_weights_file)
    if df_w is None:
        _dbg("❌ Não foi possível carregar pesos inferidos.")
        return None

    if df_w.shape[0] == 1 and df_w.shape[1] >= 12:
        weights_dict = df_w.iloc[0].to_dict()
    else:
        weights_dict = dict(zip(df_w.iloc[:, 0], df_w.iloc[:, 1]))

    # Normalização dos pesos
    w_norm = normalize_weights_dict(weights_dict, method=normalize_method)
    relevant_keys = [k for k in w_norm.keys() if "w_base" in k.lower() or "r_h" in k.lower()]
    global_weight_factor = float(np.nanmean([w_norm[k] for k in relevant_keys]))
    _dbg(f"Global weight factor (norm={normalize_method}): {global_weight_factor:.6f}")

    # === TOP SIMILARS ===
    contests_topk = []
    if top_similars_file.exists():
        df_topk = safe_read_excel(top_similars_file)
        if df_topk is not None:
            col_c = next((c for c in df_topk.columns if "concurso" in c.lower()), df_topk.columns[0])
            contests_topk = df_topk[col_c].dropna().astype(int).tolist()[:top_k]

    # === HISTÓRICO ===
    if df_hist_weights_det_file.exists():
        df_hist = safe_read_csv(df_hist_weights_det_file)
    else:
        df_hist = safe_read_excel(df_hist_full_file)
    if df_hist is None:
        _dbg("❌ Histórico indisponível. Abortando.")
        return None

    # === FREQUÊNCIAS E SCORES ===
    counts, freq_norm = compute_number_freq(df_hist, contests_topk)
    _dbg("Frequências top10: " + ", ".join([f"{n}:{c}" for n, c in sorted(counts.items(), key=lambda x: -x[1])[:10]]))
    scores = compute_number_scores(freq_norm, global_weight_factor)
    top6, top15_preview = pick_top6_from_scores(scores)
    _dbg(f"Top6: {top6}")
    _dbg("Top15 preview: " + ", ".join([f"{k}:{round(v,3)}" for k, v in top15_preview.items()]))

    # === CANDIDATOS ===
    candidates = generate_candidates_balanced(top6, scores, n_candidates=n_candidates)
    df_candidates = pd.DataFrame(candidates, columns=[f"num{i+1}" for i in range(6)])
    df_candidates["score"] = [
        np.mean([scores[n] for n in cand]) for cand in candidates
    ]
    df_candidates = df_candidates.sort_values("score", ascending=False)
    top6_df = pd.DataFrame([top6], columns=[f"num{i+1}" for i in range(6)])

    top6_file = out_path / f"prediction_final_top6_{concurso_alvo}.csv"
    cand_file = out_path / f"prediction_final_candidates_{concurso_alvo}.csv"
    df_candidates.to_csv(cand_file, index=False)
    top6_df.to_csv(top6_file, index=False)
    _dbg(f"Salvo top6: {top6_file}")
    _dbg(f"Salvo candidatos ({len(df_candidates)}): {cand_file}")

    # === COMBINAÇÕES ===
    _dbg("Gerando combinações possíveis (20 principais)...")
    comb_list = []
    for comb in combinations(df_candidates.head(12).index, 6):
        nums = sorted({n for idx in comb for n in df_candidates.loc[idx, df_candidates.columns[:6]].tolist()})
        if len(nums) == 6:
            sc = np.mean([scores[n] for n in nums])
            comb_list.append((nums, sc))
    df_combos = pd.DataFrame(comb_list, columns=["Palpite", "Score"])
    df_combos = df_combos.sort_values("Score", ascending=False).head(20)
    for i, r in df_combos.iterrows():
        _dbg(f"Palpite #{i+1}: {r['Palpite']} -> Score={r['Score']:.4f}")

    combo_file = out_path / f"prediction_combinations_{concurso_alvo}.csv"
    df_combos.to_csv(combo_file, index=False)

    # === RESUMO FINAL ===
    summary = {
        "alvo": concurso_alvo,
        "global_weight_factor": global_weight_factor,
        "top6": top6,
        "top15_preview": top15_preview,
        "n_candidates": len(df_candidates),
        "files": {
            "weights": str(inferred_weights_file),
            "top6": str(top6_file),
            "candidates": str(cand_file),
            "combinations": str(combo_file),
        },
    }

    summary_file = out_path / f"prediction_summary_{concurso_alvo}.json"
    with open(summary_file, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    _dbg(f"Resumo salvo: {summary_file}")

    _dbg("✅ BLOCO 6-E — Etapa E concluído com sucesso.")
    return summary


# ------------------------- EXECUÇÃO DIRETA -------------------------
if __name__ == "__main__":
    run_block_06E_generate_prediction(
        concurso_alvo=2927,
        base_dir="D:\\PROGRAMAS\\MY_AI\\AI LIVROS\\MEGA SENA\\Machine_Learning_MEGA\\Machine_Learning_2",
        top_k=10,
        n_candidates=30,
        normalize_method="tanh"
    )


















#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BLOCO 6-E / Etapa F — Validação e Análise dos Palpites Determinísticos

Entradas (padrão):
 - Dados_mega_formulas/outputs/prediction_final_candidates_<concurso>.csv
 - Dados_mega_formulas/outputs/prediction_final_top6_<concurso>.csv
 - Dados_mega_formulas/outputs/prediction_combinations_<concurso>.csv (opcional)
 - Dados_mega_formulas/outputs/weights_inferred_alvo_<concurso>.csv (opcional, para relatórios)
 - Dados_mega_formulas/mega_historico_completo.xlsx (para obter números reais)

Saídas:
 - Dados_mega_formulas/outputs/prediction_validation_<concurso>.csv
 - Dados_mega_formulas/outputs/prediction_validation_summary_<concurso>.json
 - Dados_mega_formulas/outputs/prediction_audit_<concurso>.zip

Log prefix: [BLOCO 6-E / Etapa F DEBUG 24]
"""
import os
import json
import csv
import zipfile
from pathlib import Path
from datetime import datetime
import pandas as pd
import numpy as np

LOG_PREFIX = "[BLOCO 6-E / Etapa F DEBUG 24]"

def _dbg(msg):
    print(f"{LOG_PREFIX} {msg}")

# ------------------------
# Helpers: leitura tolerante
# ------------------------
def safe_read_csv(path):
    try:
        return pd.read_csv(path)
    except Exception as e:
        _dbg(f"Falha ao ler CSV {path}: {e}")
        return None

def safe_read_excel(path):
    try:
        return pd.read_excel(path)
    except Exception as e:
        _dbg(f"Falha ao ler Excel {path}: {e}")
        return None

def detect_number_columns(df):
    """Detecta colunas que parecem conter os números sorteados (6 colunas)."""
    if df is None:
        return []
    cols = list(df.columns)
    # prediletos: 'Número 1'..'Número 6', 'Numero 1'.., 'num1'.., 'bola 1'..
    candidates = []
    lowered = [c.lower() for c in cols]
    for i in range(1, 7):
        for pattern in (f"número {i}", f"numero {i}", f"num{i}", f"num_{i}", f"bola {i}", f"bola_{i}", f"numero{i}", f"n{i}"):
            for j, lc in enumerate(lowered):
                if pattern in lc:
                    candidates.append(cols[j])
                    break
            if len(candidates) >= i:
                break
    # fallback: try first 6 numeric-like columns
    if len(candidates) < 6:
        numeric_cols = [c for c in cols if pd.api.types.is_numeric_dtype(df[c])]
        for c in numeric_cols:
            if c not in candidates:
                candidates.append(c)
            if len(candidates) >= 6:
                break
    return candidates[:6]

def extract_numbers_from_row(row):
    """Dado uma Series/iterable, extrai valores inteiros entre 1 e 60."""
    nums = []
    for v in row:
        try:
            if pd.isna(v):
                continue
            iv = int(float(v))
            if 1 <= iv <= 60:
                nums.append(iv)
        except Exception:
            # tentar parse em string
            try:
                s = str(v).strip()
                if s.isdigit():
                    iv = int(s)
                    if 1 <= iv <= 60:
                        nums.append(iv)
            except Exception:
                continue
    # dedupe e ordena
    nums = sorted(list(dict.fromkeys(nums)))
    return nums

# ------------------------
# Métricas & validação
# ------------------------
def evaluate_candidates_against_real(candidates_df, real_numbers, num_cols=None):
    """Retorna df com colunas: candidate_index, candidate (list), score(optional), hits (int), hits_list"""
    rows = []
    if candidates_df is None:
        return pd.DataFrame(rows)
    # if candidate rows are 6 numeric columns, take them; else if single column with list-like string, parse
    for idx, row in candidates_df.iterrows():
        if num_cols:
            vals = [row.get(c, np.nan) for c in num_cols]
            cand = extract_numbers_from_row(vals)
        else:
            # try first 6 columns
            cand = extract_numbers_from_row(row.tolist()[:6])
        # score column if exists
        sc = None
        for possible in ("score","Score","score_norm"):
            if possible in candidates_df.columns:
                sc = float(row[possible]) if not pd.isna(row[possible]) else None
                break
        hits = len(set(cand) & set(real_numbers))
        hits_list = sorted(list(set(cand) & set(real_numbers)))
        rows.append({
            "index": idx,
            "candidate": cand,
            "score": sc,
            "hits": hits,
            "hits_list": hits_list
        })
    return pd.DataFrame(rows)

def summarize_validation(df_eval):
    if df_eval is None or df_eval.empty:
        return {
            "n_candidates": 0,
            "mean_hits": 0,
            "max_hits": 0,
            "hits_distribution": {}
        }
    n = len(df_eval)
    mean_hits = float(df_eval["hits"].mean())
    max_hits = int(df_eval["hits"].max())
    dist = df_eval["hits"].value_counts().sort_index().to_dict()
    # convert keys to str for JSON friendliness
    dist = {str(k): int(v) for k, v in dist.items()}
    return {
        "n_candidates": int(n),
        "mean_hits": mean_hits,
        "max_hits": max_hits,
        "hits_distribution": dist
    }

# ------------------------
# Main function
# ------------------------
def run_block6e_etapaF_validation(
    concurso_alvo=2927,
    base_dir=None,
    candidates_file=None,
    top6_file=None,
    combos_file=None,
    weights_file=None,
    hist_file=None,
    out_dir=None,
    audit_zip=True
):
    base = Path(base_dir or Path.cwd())
    dados_dir = base / "Dados_mega_formulas"
    out = Path(out_dir or dados_dir / "outputs")
    out.mkdir(parents=True, exist_ok=True)

    # resolve default paths
    candidates_file = Path(candidates_file or out / f"prediction_final_candidates_{concurso_alvo}.csv")
    top6_file      = Path(top6_file or out / f"prediction_final_top6_{concurso_alvo}.csv")
    combos_file    = Path(combos_file or out / f"prediction_combinations_{concurso_alvo}.csv")
    weights_file   = Path(weights_file or out / f"weights_inferred_alvo_{concurso_alvo}.csv")
    hist_file      = Path(hist_file or (dados_dir / "mega_historico_completo.xlsx"))
    validation_out = out / f"prediction_validation_{concurso_alvo}.csv"
    summary_out    = out / f"prediction_validation_summary_{concurso_alvo}.json"
    audit_out_zip  = out / f"prediction_audit_{concurso_alvo}.zip"

    _dbg(f"Iniciando BLOCO 6-E / Etapa F — validação para alvo={concurso_alvo}")

    # 1) Ler histórico e obter números reais
    df_hist = None
    if hist_file.exists():
        _dbg(f"Lendo histórico: {hist_file}")
        df_hist = safe_read_excel(hist_file)
    else:
        _dbg(f"Aviso: histórico não encontrado em {hist_file}. Não será possível buscar números reais.")

    real_numbers = []
    if df_hist is not None:
        # detectar coluna concurso com tolerância
        cols_lower = [c.lower() for c in df_hist.columns]
        if "concurso" in cols_lower:
            conc_col = df_hist.columns[cols_lower.index("concurso")]
        else:
            # heurística
            conc_col = next((c for c in df_hist.columns if "concurso" in str(c).lower()), None)
        if conc_col is None:
            _dbg("⚠️ Não foi possível detectar coluna 'concurso' no histórico.")
        else:
            # localizar linha do concurso_alvo
            mask = df_hist[conc_col].astype(str).astype(str) == str(concurso_alvo)
            if mask.any():
                row = df_hist.loc[mask].iloc[0]
                # extrair números sorteados
                num_cols = detect_number_columns(df_hist)
                if num_cols:
                    real_numbers = extract_numbers_from_row(row[num_cols].tolist())
                else:
                    # tentar extrair dos campos restantes
                    real_numbers = extract_numbers_from_row(row.tolist())
                _dbg(f"Números reais do concurso {concurso_alvo}: {real_numbers}")
            else:
                _dbg(f"Concurso {concurso_alvo} não encontrado no histórico.")
    else:
        _dbg("Histórico ausente — real_numbers permanecerá vazio.")

    # 2) Ler candidatos e top6
    df_candidates = None
    if candidates_file.exists():
        _dbg(f"Lendo candidatos: {candidates_file}")
        df_candidates = safe_read_csv(candidates_file)
    else:
        _dbg(f"Aviso: arquivo de candidatos não encontrado: {candidates_file}")

    df_top6 = None
    if top6_file.exists():
        _dbg(f"Lendo top6: {top6_file}")
        df_top6 = safe_read_csv(top6_file)
    else:
        _dbg(f"Aviso: arquivo top6 não encontrado: {top6_file}")

    # 3) Avaliar candidatos contra números reais
    if df_candidates is not None:
        num_cols = detect_number_columns(df_candidates)
        if not num_cols and df_candidates.shape[1] >= 6:
            num_cols = list(df_candidates.columns[:6])
        _dbg(f"Colunas usadas para extrair números (candidatos): {num_cols}")
        df_eval = evaluate_candidates_against_real(df_candidates, real_numbers, num_cols=num_cols)
    else:
        df_eval = pd.DataFrame()

    # 4) Avaliar top6 (se existir)
    top6_eval = None
    if df_top6 is not None and not df_top6.empty:
        nc = detect_number_columns(df_top6)
        if not nc and df_top6.shape[1] >= 6:
            nc = list(df_top6.columns[:6])
        top6_eval = evaluate_candidates_against_real(df_top6, real_numbers, num_cols=nc)
    else:
        top6_eval = pd.DataFrame()

    # 5) Avaliar combos_file if exists
    combos_eval = None
    if Path(combos_file).exists():
        _dbg(f"Lendo combinações geradas (se houver): {combos_file}")
        df_combos = safe_read_csv(combos_file)
        if df_combos is not None and not df_combos.empty:
            # try to extract 'Palpite' column which can be list-like
            if 'Palpite' in df_combos.columns:
                # Palpite may be stored as string representation of list -> eval safe
                def parse_palpite(x):
                    try:
                        if isinstance(x, (list, tuple)):
                            return list(map(int, x))
                        s = str(x)
                        # attempt to parse forms like "[1, 2, 3, 4, 5, 6]"
                        s2 = s.strip()
                        if s2.startswith('[') and s2.endswith(']'):
                            s2 = s2[1:-1]
                        parts = [p.strip() for p in s2.split(',') if p.strip()]
                        nums = []
                        for p in parts:
                            try:
                                iv = int(float(p))
                                if 1 <= iv <= 60:
                                    nums.append(iv)
                            except:
                                continue
                        return nums
                    except Exception:
                        return []
                df_combos['candidate'] = df_combos['Palpite'].apply(parse_palpite)
                # compute hits
                combos_res = []
                for idx, r in df_combos.iterrows():
                    cand = r.get('candidate', [])
                    hits = len(set(cand) & set(real_numbers))
                    combos_res.append({"index": idx, "candidate": cand, "score": r.get('Score') if 'Score' in r else r.get('score'), "hits": hits})
                combos_eval = pd.DataFrame(combos_res)
            else:
                combos_eval = evaluate_candidates_against_real(df_combos, real_numbers, num_cols=detect_number_columns(df_combos))
        else:
            combos_eval = pd.DataFrame()
    else:
        _dbg("Arquivo de combinações não encontrado; pulando avaliação de combos.")
        combos_eval = pd.DataFrame()

    # 6) Summaries
    candidates_summary = summarize_validation(df_eval)
    top6_summary = summarize_validation(top6_eval)
    combos_summary = summarize_validation(combos_eval)

    # 7) Save validation details
    try:
        if not df_eval.empty:
            # expand candidate column as string for CSV
            df_eval_out = df_eval.copy()
            df_eval_out['candidate_str'] = df_eval_out['candidate'].apply(lambda x: ",".join(map(str,x)) if isinstance(x,(list,tuple)) else "")
            df_eval_out.to_csv(validation_out, index=False)
            _dbg(f"Validation details salvo: {validation_out}")
        else:
            _dbg("Nenhuma avaliação de candidatos para salvar.")
    except Exception as e:
        _dbg(f"Falha ao salvar validation CSV: {e}")

    # 8) Compose final summary
    summary = {
        "alvo": int(concurso_alvo),
        "real_numbers": real_numbers,
        "candidates_summary": candidates_summary,
        "top6_summary": top6_summary,
        "combos_summary": combos_summary,
        "files": {
            "candidates_file": str(candidates_file) if candidates_file.exists() else None,
            "top6_file": str(top6_file) if top6_file.exists() else None,
            "combos_file": str(combos_file) if Path(combos_file).exists() else None,
            "weights_file": str(weights_file) if weights_file.exists() else None,
            "hist_file": str(hist_file) if hist_file.exists() else None,
            "validation_csv": str(validation_out) if validation_out.exists() else None
        },
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }

    # if weights file available, try to include some metrics
    if weights_file.exists():
        try:
            df_w = safe_read_csv(weights_file)
            if df_w is not None and not df_w.empty:
                # flatten first row if exists
                first = df_w.iloc[0].to_dict()
                # keep only numeric keys
                numeric = {k: float(v) for k,v in first.items() if _is_number_like(v)}
                summary["inferred_weights_sample"] = numeric
        except Exception:
            pass

    # save summary json
    try:
        with open(summary_out, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
        _dbg(f"Resumo salvo: {summary_out}")
    except Exception as e:
        _dbg(f"Falha ao salvar resumo JSON: {e}")

    # 9) Create audit zip (optional)
    if audit_zip:
        try:
            _dbg("Construindo arquivo de auditoria (zip)...")
            with zipfile.ZipFile(audit_out_zip, "w", compression=zipfile.ZIP_DEFLATED) as z:
                # include produced outputs if they exist
                for p in [validation_out, summary_out, candidates_file, top6_file, combos_file, weights_file, hist_file]:
                    if p and Path(p).exists():
                        z.write(Path(p), arcname=Path(p).name)
                # include small readme
                readme = {
                    "alvo": concurso_alvo,
                    "note": "Audit package for BLOCO 6-E / Etapa F",
                    "generated_at": datetime.utcnow().isoformat() + "Z"
                }
                z.writestr("audit_readme.json", json.dumps(readme, ensure_ascii=False, indent=2))
            _dbg(f"Audit ZIP salvo: {audit_out_zip}")
        except Exception as e:
            _dbg(f"Falha ao gerar audit zip: {e}")

    _dbg("Validação concluída. Resumo disponível no arquivo JSON.")
    return summary

# small helper to detect numeric-likeness
def _is_number_like(x):
    try:
        float(x)
        return True
    except:
        return False

# ------------------------
# CLI-like execution
# ------------------------
if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="BLOCO 6-E / Etapa F — Validação dos palpites")
    parser.add_argument("--concurso", type=int, default=2927, help="Número do concurso alvo")
    parser.add_argument("--base_dir", type=str, default=None, help="Pasta base (contendo Dados_mega_formulas)")
    parser.add_argument("--no_zip", action="store_true", help="Não gerar audit zip")
    args = parser.parse_args()

    run_block6e_etapaF_validation(
        concurso_alvo=args.concurso,
        base_dir=args.base_dir,
        audit_zip=(not args.no_zip)
    )
