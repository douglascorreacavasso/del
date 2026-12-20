import os
import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from sklearn.cluster import DBSCAN, KMeans
import hdbscan
import hashlib
import joblib
from sklearn.metrics import silhouette_score
from tqdm import tqdm
from sklearn.metrics import silhouette_score
import hdbscan

print("="*80)
print("🔑 INICIANDO BLOCO 03 — ASSINATURA E INDEXAÇÃO G(n) (DBSCAN + PCA + HDBSCAN + KMeans)")
print("="*80)

# ==========================
# 1️⃣ Carregar CSV de estados
# ==========================
input_csv = r"D:\PROGRAMAS\MY_AI\AI LIVROS\MEGA SENA\Machine_Learning_MEGA\Machine_Learning_2\Dados_mega_formulas\ingest_block_01\df_states.csv"
print(f"[ETAPA 1/8] Carregando arquivo df_states.csv de: {input_csv}")
df = pd.read_csv(input_csv)
print(f"✅ df_states.csv carregado com sucesso. Total de registros: {df.shape[0]}")

# ==========================
# 2️⃣ Preencher NaNs e separar campos base
# ==========================
df.fillna(0, inplace=True)
print("[ETAPA 2/8] Valores ausentes preenchidos com 0.")

essential_cols = ['w_base_0','w_base_1','w_base_2','w_base_3','w_base_4','w_base_5',
                  'r_h_0','r_h_1','r_h_2','r_h_3','r_h_4','r_h_5']

for col in essential_cols:
    if col not in df.columns:
        raise ValueError(f"Coluna essencial {col} não encontrada!")

df_base = df[essential_cols].copy()
print(f"[DEBUG] Shape da matriz base S(n): {df_base.shape}")
print(df_base.head(5))
print("-"*80)

# ==========================
# 3️⃣ Duplicar campos e aplicar PCA nos duplicados corretamente
# ==========================
print("[ETAPA 3/8] Duplicando campos e aplicando PCA nos duplicados...")

# Criar duplicatas e renomear
df_dup = df_base.copy()
df_dup.columns = [c + 'PCA' for c in df_dup.columns]

# Aplicar StandardScaler + PCA apenas nas duplicadas
scaler = StandardScaler()
X_scaled = scaler.fit_transform(df_dup)
pca = PCA(n_components=0.99, svd_solver='full')
X_pca = pca.fit_transform(X_scaled)
print(f"[DEBUG] PCA aplicado: {X_pca.shape[1]} componentes, Variância total: {pca.explained_variance_ratio_.sum()*100:.2f}%")

# Criar nomes compatíveis com o número de componentes do PCA
pca_cols = [f'PCA_{i}' for i in range(X_pca.shape[1])]
df_pca = pd.DataFrame(X_pca, columns=pca_cols, index=df.index)

# Combinar originais + PCA
df_combined = pd.concat([df_base, df_pca], axis=1)
print(f"[DEBUG] Shape final para clustering: {df_combined.shape}")
print(df_combined.head(5))
print("-"*80)



# ==========================
# 4️⃣ DBSCAN varredura automática
# ==========================
print("\n[ETAPA 4/8] Testando DBSCAN dinamicamente...")

# Normalização (mantém df_combined pois já contém colunas filtradas)
X_dbscan_scaled = StandardScaler().fit_transform(df_combined)

best_score = -1
best_labels = np.full(df_combined.shape[0], -1)
best_eps = None
best_minpts = None
dbscan_results = []

# -------------------------------
# 🔹 Geração automática de parâmetros
# -------------------------------
eps_values = np.linspace(0.05, 0.5, 20)
minpts_values = range(2, max(5, len(df_combined) // 500))  # evita valores extremos

total_iter = len(eps_values) * len(minpts_values)
print(f"🔍 DBSCAN varrendo {total_iter} combinações de parâmetros:")

# -------------------------------
# 🔹 Loop principal com tqdm
# -------------------------------
with tqdm(total=total_iter, ncols=80) as pbar:
    for minpts in minpts_values:
        for eps in eps_values:
            try:
                db = DBSCAN(eps=eps, min_samples=minpts)
                labels = db.fit_predict(X_dbscan_scaled)

                n_clusters = len(set(labels)) - (1 if -1 in labels else 0)
                n_outliers = np.sum(labels == -1)
                score = n_clusters - 0.5 * n_outliers / len(labels)
                dbscan_results.append((minpts, eps, n_clusters, n_outliers, score))

                # Atualiza barra e status
                pbar.set_description(f"MinPts={minpts} EPS={eps:.3f}")
                pbar.update(1)

                # Atualiza melhor configuração
                if score > best_score:
                    best_score = score
                    best_labels = labels
                    best_eps = eps
                    best_minpts = minpts

            except Exception as e:
                pbar.write(f"[ERROR] DBSCAN falhou com MinPts={minpts}, EPS={eps:.4f}: {e}")
                pbar.update(1)

# -------------------------------
# 🔹 Resultados finais
# -------------------------------
n_clusters_final = len(set(best_labels)) - (1 if -1 in best_labels else 0)
n_outliers_final = np.sum(best_labels == -1)

print("\n✅ DBSCAN finalizado!")
print(f"→ Melhor configuração encontrada:")
print(f"   MinPts={best_minpts}, EPS={best_eps:.4f}, Clusters={n_clusters_final}, Outliers={n_outliers_final}, Score={best_score:.3f}")

print("="*80)
print(f"✅ DBSCAN final escolhido: MinPts={best_minpts}, EPS={best_eps:.4f}")
print(f"Clusters: {n_clusters_final}, Outliers: {n_outliers_final} ({n_outliers_final/len(best_labels)*100:.2f}%)")
print("="*80)

db_model_path = os.path.join(os.path.dirname(input_csv), "dbscan_model.pkl")
joblib.dump({'labels': best_labels, 'eps': best_eps, 'minpts': best_minpts}, db_model_path)
print(f"🗂️ Modelo DBSCAN salvo em: {db_model_path}")

# Salvar CSV da varredura DBSCAN
pd.DataFrame(dbscan_results, columns=["minpts","eps","clusters","outliers","score"])\
    .to_csv(os.path.join(os.path.dirname(input_csv), "dbscan_varredura.csv"), index=False)
print("[INFO] CSV de varredura DBSCAN salvo.")

# ==========================
# 5️⃣ HDBSCAN varredura automática (com barra de progresso + correção de fragmentação)
# ==========================
print("[ETAPA 5/8] Aplicando HDBSCAN varredura automática com otimização de memória e barra de progresso...")

from tqdm import tqdm
import warnings

# ==========================
# 🔇 Suprimir warnings do sklearn e hdbscan durante a varredura
# ==========================
warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=UserWarning)
warnings.filterwarnings("ignore", category=RuntimeWarning)

# ==========================
# 🔢 Preparação dos dados
# ==========================
# X_scaled_hdb = StandardScaler().fit_transform(X_combined)
X_scaled_hdb = StandardScaler().fit_transform(df_combined)

hdbscan_results = []

min_cluster = 2
max_cluster = min(500, len(df)//2)  # ajustável até 2000 se desejar

print("🔍 HDBSCAN varrendo clusters:")
for mcs in tqdm(
    range(min_cluster, max_cluster + 1),
    ncols=80,
    bar_format='{l_bar}{bar}| {n_fmt}/{total_fmt}'
):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            hdb = hdbscan.HDBSCAN(min_cluster_size=mcs)
            labels_hdb = hdb.fit_predict(X_scaled_hdb)

        n_clusters = len(set(labels_hdb)) - (1 if -1 in labels_hdb else 0)
        n_outliers = list(labels_hdb).count(-1)
        sil_score = silhouette_score(X_scaled_hdb, labels_hdb) if n_clusters > 1 else -1

        hdbscan_results.append({
            'min_cluster_size': mcs,
            'labels': labels_hdb,
            'n_clusters': n_clusters,
            'n_outliers': n_outliers,
            'silhouette': sil_score
        })

    except Exception:
        pass  # silenciosamente ignora erros pontuais

# ==========================
# 🧮 Selecionar o melhor HDBSCAN (maior silhouette)
# ==========================
if len(hdbscan_results) > 0:
    best_hdb = max(hdbscan_results, key=lambda x: x['silhouette'])
    print(f"✅ HDBSCAN melhor encontrado: min_cluster_size={best_hdb['min_cluster_size']}, silhouette={best_hdb['silhouette']:.4f}")
else:
    print("⚠️ Nenhum resultado válido encontrado na varredura HDBSCAN.")
    best_hdb = None

# ============================================================
# 🔧 Correção de fragmentação: gerar colunas via dicionário
# ============================================================
if best_hdb:
    print("[INFO] Gerando colunas de assinaturas HDBSCAN sem fragmentar DataFrame...")

    def hash_row(row, cols, cluster_col):
        """Gera um hash único baseado nas colunas essenciais + valor do cluster."""
        s = '|'.join([str(row[c]) for c in cols] + [str(row[cluster_col])])
        return hashlib.sha256(s.encode()).hexdigest()

    new_cols = {}
    for res in tqdm(hdbscan_results, desc="🧩 Gerando colunas de assinatura", ncols=80):
        col_name = f'cluster_id_hdbscan_{res["min_cluster_size"]}'
        gname_col = f'g_n_hdbscan_{res["min_cluster_size"]}'
        new_cols[col_name] = res['labels']

        new_cols[gname_col] = [
            hashlib.sha256(
                '|'.join([str(r[c]) for c in essential_cols] + [str(lbl)]).encode()
            ).hexdigest()
            for r, lbl in zip(df.to_dict('records'), res['labels'])
        ]

    df_signatures = pd.concat([df, pd.DataFrame(new_cols)], axis=1)
    print(f"[OK] {len(new_cols)} novas colunas adicionadas ao df_signatures sem fragmentação.")

    # ==========================
    # 💾 Salvar resultados
    # ==========================
    output_dir = os.path.join(os.path.dirname(input_csv), "Resultados")
    os.makedirs(output_dir, exist_ok=True)

    # CSV detalhado com todas as varreduras
    pd.DataFrame(hdbscan_results).to_csv(
        os.path.join(output_dir, "HDBSCAN_varredura.csv"),
        index=False
    )

    # Apenas o melhor resultado
    best_df = pd.DataFrame({
        'cluster_id': best_hdb['labels'],
        'min_cluster_size': best_hdb['min_cluster_size']
    })
    best_df.to_csv(os.path.join(output_dir, "HDBSCAN_melhor.csv"), index=False)

    print("[INFO] CSVs da varredura HDBSCAN salvos em /Resultados/")
else:
    print("⛔ Nenhum dado gerado — pulando salvamento HDBSCAN.")



# ==========================
# 6️⃣ KMeans varredura automática (com barra de progresso)
# ==========================
print("[ETAPA 6/8] Aplicando KMeans varredura automática com barra de progresso...")

from tqdm import tqdm
import warnings

warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=UserWarning)
warnings.filterwarnings("ignore", category=RuntimeWarning)

kmeans_results = []
min_k = 2
max_k = min(50, len(df)//2)  # ajustável

for k in tqdm(range(min_k, max_k+1), ncols=80, bar_format='{l_bar}{bar}| {n_fmt}/{total_fmt}', desc="🔍 KMeans varrendo clusters"):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            km = KMeans(n_clusters=k, random_state=42, n_init=10)
            labels_km = km.fit_predict(X_scaled_hdb)
            sil_score = silhouette_score(X_scaled_hdb, labels_km)
            kmeans_results.append({
                'k': k,
                'labels': labels_km,
                'n_clusters': k,
                'silhouette': sil_score
            })
    except Exception:
        pass  # ignora erros pontuais

# Salvar CSV da varredura KMeans
output_dir = os.path.join(os.path.dirname(input_csv), "Resultados")
os.makedirs(output_dir, exist_ok=True)
pd.DataFrame(kmeans_results).to_csv(os.path.join(output_dir, "KMeans_varredura.csv"), index=False)
print("[INFO] CSV de varredura KMeans salvo em /Resultados/")


# ==========================
# 7️⃣ Gerar assinaturas G(n) finais compactas e limpas
# ==========================
print("[ETAPA 7/8] Gerando assinaturas G(n) compactas (DBSCAN, HDBSCAN e KMeans)...")

def hash_row(row, cols, cluster_col):
    """Gera um hash único baseado nas colunas essenciais + valor do cluster."""
    s = '|'.join([str(row[c]) for c in cols] + [str(row[cluster_col])])
    return hashlib.sha256(s.encode()).hexdigest()

# Base
df_signatures = df.copy()

# 1️⃣ DBSCAN — melhor combinação já selecionada
df_signatures['cluster_id_dbscan_best'] = best_labels
df_signatures['g_n_dbscan_best'] = df_signatures.apply(
    lambda r: hash_row(r, essential_cols, 'cluster_id_dbscan_best'), axis=1
)

# 2️⃣ HDBSCAN — escolher o melhor pelo maior silhouette
best_hdb = max(hdbscan_results, key=lambda x: x['silhouette'])
df_signatures['cluster_id_hdbscan_best'] = best_hdb['labels']
df_signatures['g_n_hdbscan_best'] = df_signatures.apply(
    lambda r: hash_row(r, essential_cols, 'cluster_id_hdbscan_best'), axis=1
)

# 3️⃣ KMeans — escolher o melhor pelo maior silhouette
best_kmeans = max(kmeans_results, key=lambda x: x['silhouette'])
df_signatures['cluster_id_kmeans_best'] = best_kmeans['labels']
df_signatures['g_n_kmeans_best'] = df_signatures.apply(
    lambda r: hash_row(r, essential_cols, 'cluster_id_kmeans_best'), axis=1
)

# ==========================
# 8️⃣ Salvar CSV final compacto
# ==========================
output_csv = os.path.join(os.path.dirname(input_csv), "df_signatures_compact.csv")
df_signatures.to_csv(output_csv, index=False)

print(f"✅ Assinaturas G(n) salvas em: {output_csv}")
print("Colunas finais mantidas:")
print(list(df_signatures.columns))
print("="*80)
print("BLOCO 3 — FINALIZADO ✅ (compacto e otimizado)")






















 





import os
import pickle
from pathlib import Path
import pandas as pd
import numpy as np
from sklearn.cluster import DBSCAN
from sklearn.neighbors import NearestNeighbors
from sklearn.decomposition import PCA
import time

# --- Configurações ---
start_time = time.time()
DBSCAN_MIN_SAMPLES = 5
PCA_VARIANCE_THRESHOLD = 0.95  # Retém 95% da variância dos pesos

BASE_DIR = Path.cwd() / 'Dados_mega_formulas'
IN_DIR = BASE_DIR / 'ingest_block_01'
OUT_DIR = IN_DIR

INPUT_CSV = OUT_DIR / 'df_signatures.csv'
OUTPUT_CSV = OUT_DIR / 'df_weight_patterns.csv'
DBSCAN_MODEL_FILE = OUT_DIR / 'dbscan_weights_model.pkl'
PCA_MODEL_FILE = OUT_DIR / 'pca_weights_model.pkl'
REPORT_FILE = OUT_DIR / 'pattern_report.txt'

W_BASE_COLS = [f'w_base_{i}' for i in range(6)]
R_H_COLS = [f'r_h_{i}' for i in range(6)]
WEIGHT_FEATURES = W_BASE_COLS + R_H_COLS

print('=' * 80)
print('🔑 EXECUTANDO BLOCO 04 — CLUSTERIZAÇÃO DO PADRÃO DE PESOS (WEIGHT PATTERN ID)')
print('================================================================================')

# === 1. Carregar Dados de Entrada ===
print(f"[DEBUG 1.1] Procurando arquivo de entrada: {INPUT_CSV}")
if not INPUT_CSV.exists():
    raise FileNotFoundError(f"❌ Arquivo '{INPUT_CSV.name}' não encontrado. Execute o Bloco 03 primeiro.")

df_data = pd.read_csv(INPUT_CSV)
print(f"→ {INPUT_CSV.name} carregado com sucesso ({len(df_data)} registros).")
print(f"[DEBUG 1.2] Colunas carregadas: {list(df_data.columns)}")

# =============================================================
# === 2. Importar Números Sorteados do mega_historico_completo.xlsx ===
# =============================================================

# Define as colunas de números alvo (Número 1 até Número 6)
NUM_COLS_TARGET = [f'Número {i}' for i in range(1, 7)]  # Cria lista ['Número 1', 'Número 2', ..., 'Número 6']
print("[BREAK 1] NUM_COLS_TARGET definido:", NUM_COLS_TARGET)

# Define caminho completo do arquivo base Excel
BASE_FILE = BASE_DIR / 'mega_historico_completo.xlsx'
print("[BREAK 2] BASE_FILE definido:", BASE_FILE)

# Define a aba que será lida do Excel
SHEET_NAME = 'dados_historico_simpl'
print("[BREAK 3] SHEET_NAME definido:", SHEET_NAME)

# Importa função para normalizar strings removendo acentos
from unidecode import unidecode
print("[BREAK 4] unidecode importado")

# Verifica se o arquivo existe
print("[BREAK 5] Verificando se BASE_FILE existe:", BASE_FILE.exists())
if BASE_FILE.exists():
    print(f"[INFO] Carregando números sorteados de: {BASE_FILE.name} (aba: {SHEET_NAME}) [BREAK 6]")

    try:
        # Lê o Excel na aba especificada
        df_base = pd.read_excel(BASE_FILE, sheet_name=SHEET_NAME)
        print("[BREAK 7] Excel carregado com sucesso, df_base criado")

        # 🔍 DEBUG: inspeção da coluna 'concurso'
        print("[BREAK 8] Início inspeção 'concurso'")

        # 1️⃣ Mostrar todas as colunas carregadas
        print(f"[DEBUG] Colunas originais do Excel [BREAK 9]: {list(df_base.columns)}")

        # 2️⃣ Normalizar nomes de colunas: remove acento, strip, lower
        df_base.columns = [unidecode(str(c)).strip().lower() for c in df_base.columns]
        print(f"[BREAK 10] Colunas normalizadas:", list(df_base.columns))

        # AQUI: aplicar ajuste de num_cols
        num_cols = ['numero 1', 'numero 2', 'numero 3', 'numero 4', 'numero 5', 'numero 6']
        df_nums = df_base[['concurso'] + num_cols].copy()
        print("[BREAK 11] df_nums inicial criado com colunas 'concurso' + num_cols")

        # 3️⃣ Verificar presença de 'concurso'
        if 'concurso' in df_base.columns:
            print("[BREAK 12] Coluna 'concurso' encontrada!")
        else:
            print("[BREAK 13] Coluna 'concurso' NÃO encontrada. Tentando encontrar similar...")
            poss = [c for c in df_base.columns if 'concurso' in c]
            print(f"[BREAK 14] Colunas contendo 'concurso': {poss}")
            from difflib import get_close_matches
            close = get_close_matches('concurso', df_base.columns, n=1, cutoff=0.5)
            print(f"[BREAK 15] Coluna mais próxima encontrada por similaridade: {close}")

        # 4️⃣ Conferir tipo e valores da coluna
        if 'concurso' in df_base.columns:
            print(f"[BREAK 16] Tipo de dados coluna 'concurso': {df_base['concurso'].dtype}")
            print(f"[BREAK 17] Primeiras 10 linhas coluna 'concurso':\n{df_base['concurso'].head(10)}")
            print(f"[BREAK 18] Quantidade de valores nulos: {df_base['concurso'].isna().sum()}")
            print(f"[BREAK 19] Quantidade de duplicados: {df_base['concurso'].duplicated().sum()}")
        else:
            print("[BREAK 20] Pulando inspeção de valores, coluna 'concurso' não existe")

        # 5️⃣ Conferir colunas de números
        num_cols = ['numero 1', 'numero 2', 'numero 3', 'numero 4', 'numero 5', 'numero 6']
        df_nums = df_base[['concurso'] + num_cols].copy()
        df_nums.rename(columns={f'numero {i}': f'Número {i}' for i in range(1, 7)}, inplace=True)
        print("[BREAK 21] Colunas de números renomeadas para padrão 'Número X'")

        for i, c in enumerate(num_cols):
            print(f"[BREAK 22] Coluna '{c}' — Tipo: {df_base[c].dtype}, nulos: {df_base[c].isna().sum()}, primeiras 5: {df_base[c].head().tolist()}")

        print("[BREAK 23] Fim da inspeção 'concurso' e números")

        # Função robusta para encontrar coluna 'concurso'
        def find_concurso_column(cols):
            """Procura a coluna equivalente a 'concurso', ignorando case e acento."""
            print("[BREAK 24] find_concurso_column chamada")
            for c in cols:
                if 'concurso' in unidecode(str(c)).lower():
                    print("[BREAK 25] Coluna equivalente a 'concurso' encontrada:", c)
                    return c
            print("[BREAK 26] Nenhuma coluna equivalente a 'concurso' encontrada")
            return None

        # Normaliza os nomes das colunas novamente
        df_base.columns = [unidecode(str(c)).strip().lower() for c in df_base.columns]
        print("[BREAK 27] Colunas normalizadas novamente")

        # Procura a coluna concurso de forma robusta
        col_concurso = find_concurso_column(df_base.columns)
        if not col_concurso:
            raise KeyError("❌ Coluna equivalente a 'concurso' não encontrada no Excel base! [BREAK 28]")

        # Normaliza valores da coluna concurso
        df_base[col_concurso] = df_base[col_concurso].astype(str).map(lambda x: unidecode(x).lower().strip())
        print("[BREAK 29] Valores da coluna 'concurso' normalizados")

        print(f"[BREAK 30] Colunas encontradas no Excel (normalizadas): {list(df_base.columns[:15])} ...")

        # Localiza coluna equivalente a 'concurso'
        col_concurso = None
        for c in df_base.columns:
            if 'concurso' in c:
                col_concurso = c
                break
        if not col_concurso:
            raise KeyError("❌ Coluna equivalente a 'concurso' não encontrada no Excel base! [BREAK 31]")

        # Normaliza dados da coluna concurso novamente
        df_base[col_concurso] = df_base[col_concurso].astype(str).map(lambda x: unidecode(x).lower().strip())
        print("[BREAK 32] Coluna 'concurso' final normalizada")

        # Detecta colunas de número
        possible_num_cols = [c for c in df_base.columns if 'numero' in unidecode(c).lower()]
        print("[BREAK 33] Colunas numéricas detectadas:", possible_num_cols)

        # Completa até 6 números caso falte
        num_cols_final = [c for c in possible_num_cols[:6]]
        while len(num_cols_final) < 6:
            col_name = f'numero {len(num_cols_final)+1}'
            import numpy as np
            df_base[col_name] = np.nan
            num_cols_final.append(col_name)
            print(f"[BREAK 34] Coluna '{col_name}' adicionada com NaN para completar 6 números")

        df_nums = df_base[[col_concurso] + num_cols_final].copy()
        print("[BREAK 35] df_nums final criado com concurso + 6 números")

        # Renomeia colunas concurso + números para padrão uniforme
        new_names = {col_concurso: 'concurso'}
        for i, c in enumerate(num_cols_final):
            new_names[c] = f'Número {i+1}'
        df_nums.rename(columns=new_names, inplace=True)
        print("[BREAK 36] Colunas df_nums renomeadas para padrão final:", list(df_nums.columns))

        print(f"[BREAK 37] Total de registros em df_nums: {len(df_nums)}")

        # Remove colunas duplicadas antes do merge
        cols_em_comum = df_nums.columns.intersection(df_data.columns)
        df_data = df_data.drop(columns=cols_em_comum, errors='ignore')
        print("[BREAK 38.1] Colunas duplicadas removidas de df_data")

        # Normaliza nomes de coluna para lowercase
        df_data.columns = df_data.columns.str.lower().str.strip()
        df_nums.columns = df_nums.columns.str.lower().str.strip()
        print("[BREAK 38.2] Normaliza nomes de coluna para lowercase")

        # Merge df_nums no df_data
        # df_data['concurso'] = df_data['concurso'].astype(str).map(lambda x: unidecode(x).lower().strip())
        # df_nums['concurso'] = df_nums['concurso'].astype(str).map(lambda x: unidecode(x).lower().strip())
        # print("[BREAK 39] Valores de 'concurso' preparados para merge")

        # Isso vai te mostrar exatamente qual coluna ou linha está quebrando antes do merge.
        try:
            df_data['concurso'] = df_data['concurso'].astype(str).map(lambda x: unidecode(x).lower().strip())
            print("[BREAK 39a] df_data preparado")
        except Exception as e:
            print("[BREAK 39a] ERRO em df_data:", e)

        try:
            df_nums['concurso'] = df_nums['concurso'].astype(str).map(lambda x: unidecode(x).lower().strip())
            print("[BREAK 39b] df_nums preparado")
        except Exception as e:
            print("[BREAK 39b] ERRO em df_nums:", e)



        # df_data = df_data.merge(df_nums, on='concurso', how='left')
        print("✅ Merge concluído — df_data agora possui {} colunas e {} linhas. [BREAK 40]".format(len(df_data.columns), len(df_data)))
       # print(f"[BREAK 41] Colunas pós-merge: {list(df_data.columns)}")
        print(f"[BREAK 41] Colunas pós-merge - ok")

    except Exception as e:
        print(f"❌ Erro ao ler '{BASE_FILE.name}' -> {e} [BREAK 42]")
        for col in NUM_COLS_TARGET:
            df_data[col] = np.nan
            print(f"[BREAK 43] Coluna '{col}' preenchida com NaN devido a erro")

else:
    print(f"⚠️ Arquivo base '{BASE_FILE.name}' não encontrado em {BASE_FILE.parent}. Números ficarão vazios. [BREAK 44]")
    for col in NUM_COLS_TARGET:
        df_data[col] = np.nan
        print(f"[BREAK 45] Coluna '{col}' preenchida com NaN pois arquivo não existe")









# === 3. PCA — Redução dos 12 Pesos ===
print('\n--------------------------------------------------------------------------------')
print(f"⚙️ PCA — Redução dos 12 pesos (variância alvo: {PCA_VARIANCE_THRESHOLD*100:.0f}%)")

df_weights = df_data[WEIGHT_FEATURES].copy()
S_double_prime_n_raw = df_weights.values

pca_weights = PCA(n_components=PCA_VARIANCE_THRESHOLD)
S_double_prime_n_pca = pca_weights.fit_transform(S_double_prime_n_raw)
n_components_used = pca_weights.n_components_
explained_variance = np.sum(pca_weights.explained_variance_ratio_)

PCA_W_COLS = [f'PC_W{i+1}' for i in range(n_components_used)]
df_pca_weights = pd.DataFrame(S_double_prime_n_pca, columns=PCA_W_COLS)
print(f"✅ PCA concluído — {n_components_used} componentes, variância explicada {explained_variance*100:.2f}%")
print(f"[DEBUG 3.1] Colunas PCA_W geradas: {PCA_W_COLS}")

with open(PCA_MODEL_FILE, 'wb') as f:
    pickle.dump(pca_weights, f)
print(f"🗂️ Modelo PCA salvo: {PCA_MODEL_FILE.name}")

# === 4. DBSCAN — Clusterização dos Padrões de Peso ===
k = DBSCAN_MIN_SAMPLES * 2
nbrs = NearestNeighbors(n_neighbors=k).fit(S_double_prime_n_pca)
distances, _ = nbrs.kneighbors(S_double_prime_n_pca)
k_distances = np.sort(distances[:, k-1], axis=0)
DBSCAN_EPS = (np.median(k_distances[-500:]) if len(k_distances) > 500 else np.median(k_distances)) * 1.5

print(f"⚙️ DBSCAN — EPS calculado automaticamente: {DBSCAN_EPS:.4f}")
dbscan = DBSCAN(eps=DBSCAN_EPS, min_samples=DBSCAN_MIN_SAMPLES)
weight_pattern_ids = dbscan.fit_predict(S_double_prime_n_pca)

df_data['Weight_Pattern_ID'] = weight_pattern_ids
n_clusters = len(set(weight_pattern_ids)) - (1 if -1 in weight_pattern_ids else 0)
n_outliers = np.sum(weight_pattern_ids == -1)
outlier_ratio = n_outliers / len(df_data) * 100

print(f"✅ DBSCAN concluído — {n_clusters} clusters, {n_outliers} outliers ({outlier_ratio:.2f}%)")
with open(DBSCAN_MODEL_FILE, 'wb') as f:
    pickle.dump(dbscan, f)
print(f"[DEBUG 4.1] Modelo DBSCAN salvo: {DBSCAN_MODEL_FILE}")
# === 5. Combinar e Salvar Saída Completa ===

# Captura colunas PCA herdadas do bloco 3 (PC1..PC20), ignorando PC_W
pca_cols_prev = [
    c for c in df_data.columns
    if c.lower().startswith('pc') and not c.lower().startswith('pc_w')
]

print(f"[DEBUG 5.1] Colunas PCA herdadas do bloco 3: {pca_cols_prev}")

# Adiciona as novas colunas PCA_W geradas pelo PCA de pesos
df_data = pd.concat([df_data.reset_index(drop=True), df_pca_weights.reset_index(drop=True)], axis=1)

# Monta lista final de colunas que serão mantidas
keep_cols = ['concurso'] + pca_cols_prev + PCA_W_COLS + ['Weight_Pattern_ID'] + NUM_COLS_TARGET

# Garante que todas as colunas existam (preenche ausentes com NaN, se necessário)
for col in keep_cols:
    if col not in df_data.columns:
        print(f"[DEBUG 5.2] Adicionando coluna ausente: {col}")
        df_data[col] = np.nan

# Filtra e salva saída final
df_output = df_data[keep_cols]
#df_output.to_csv(OUTPUT_CSV, index=False)

print(f"✅ Arquivo final salvo: {OUTPUT_CSV.name}")
print(f"[DEBUG 5.3] Total de colunas salvas: {len(df_output.columns)}")
print(f"[DEBUG 5.4] Amostra de colunas salvas: {df_output.columns.tolist()[:15]} ...")


def anexar_atributos_codificados(
    df_weights_path=str(OUT_DIR / "df_weight_patterns.csv"),
    excel_base_path=str(BASE_DIR / "mega_historico_completo.xlsx"),
    sheet_name="dados_historico_simpl",
    output_json_path=str(OUT_DIR / "encoding_indices.json"),
    max_atributos=36,
    verbose=True
):
    """
    Lê df_weight_patterns.csv e adiciona:
      - até `max_atributos` colunas categóricas codificadas (mapeadas para índices)
      - colunas de valores do Excel base (valor_cols)
    Gera um JSON com os mapeamentos.

    A função é robusta: para cada coluna `col` tenta várias formas de extrair uma Series
    de df_base (com debug detalhado). Se todas falharem, a coluna é preenchida com 'NULO'
    e avisos são impressos.

    Retorna: df_encoded (DataFrame) e mapa_indices (dict)
    """


    import os
    import pandas as pd
    import json
    from unidecode import unidecode
    from difflib import get_close_matches
    import traceback

    def dbg(msg):
        if verbose:
            print(msg)

    dbg("------------------------------------------------------------")
    dbg("🔧 Iniciando codificação automática das variáveis de atributos (robusta)...")

    pd.options.mode.chained_assignment = None  # evita avisos

    # 0) Verifica arquivos
    if not os.path.exists(df_weights_path):
        dbg(f"❌ Arquivo base não encontrado: {df_weights_path}")
        return None

    if not os.path.exists(excel_base_path):
        dbg(f"❌ Arquivo Excel base não encontrado: {excel_base_path}")
        return None

    # 1) Carregamento inicial
    try:
        dbg(f"[I/O] Lendo df_weights: {df_weights_path}")
        df_target = pd.read_csv(df_weights_path, dtype=object)  # ler como object para preservar tipos
        dbg(f"[I/O] df_weights lido ({df_target.shape[0]} linhas, {df_target.shape[1]} colunas).")
    except Exception as e:
        dbg(f"❌ Erro ao ler df_weights_path -> {e}")
        dbg(traceback.format_exc())
        return None

    try:
        dbg(f"[I/O] Lendo Excel base: {excel_base_path} (sheet: {sheet_name})")
        df_base = pd.read_excel(excel_base_path, sheet_name=sheet_name, engine=None)
        dbg(f"[I/O] Excel lido ({df_base.shape[0]} linhas, {df_base.shape[1]} colunas).")
    except Exception as e:
        dbg(f"❌ Erro ao ler excel_base_path -> {e}")
        dbg(traceback.format_exc())
        return None

    # 2) Normaliza nomes de colunas do excel (lower, strip, sem acento)
    original_columns = list(df_base.columns)
    df_base.columns = [unidecode(str(c).strip().lower()) for c in df_base.columns]
    dbg(f"[DEBUG] Colunas Excel (normalizadas): {df_base.columns.tolist()}")

    # 🔍 Adiciona função auxiliar para comparação sem case/acento
    import unicodedata

    def normalize_column_name(name: str) -> str:
        """Remove acentos e converte para minúsculas para comparação robusta."""
        if not isinstance(name, str):
            return ""
        name = ''.join(
            c for c in unicodedata.normalize('NFD', name)
            if unicodedata.category(c) != 'Mn'
        )
        return name.lower().strip()

    def get_column_case_insensitive(df, target_col):
        """Retorna o nome real da coluna, ignorando acentos e maiúsculas."""
        target_norm = normalize_column_name(target_col)
        for col in df.columns:
            if normalize_column_name(col) == target_norm:
                return col
        return None



    # 3) Garante coluna 'concurso' (procura similar se não tiver)
    if 'concurso' not in df_base.columns:
        poss = [c for c in df_base.columns if 'concurso' in c]
        if poss:
            df_base.rename(columns={poss[0]: 'concurso'}, inplace=True)
            dbg(f"[INFO] Renomeada coluna '{poss[0]}' para 'concurso'.")
        else:
            # tenta aproximação por similaridade
            close = get_close_matches('concurso', df_base.columns, n=1, cutoff=0.6)
            if close:
                df_base.rename(columns={close[0]: 'concurso'}, inplace=True)
                dbg(f"[INFO] Renomeada coluna similar '{close[0]}' para 'concurso' (match aproximado).")
            else:
                dbg("❌ Coluna 'concurso' não encontrada e nenhum similar confiável. Abortando.")
                return None

    # 4) Detecta colunas candidatas a atributos (exclui controles/numéricos/valor_cols)
    numeros_cols = [f'numero {i}' for i in range(1, 7)]
    valor_cols = [
        'premio_alto','acumulou_flag','acum_3x','prev_acum','primeiro_apos_ganho',
        'valor_acumulado','estimativa_premio_acumulado','valor_arrecadado'
    ]
    excluidas = ['concurso', 'data', 'f_meta', 'regime'] + numeros_cols + valor_cols

    atributos_cols = [c for c in df_base.columns if c not in excluidas]
    atributos_cols = atributos_cols[:max_atributos]
    dbg(f"[INFO] Atributos detectados ({len(atributos_cols)}): {atributos_cols}")

    # 5) Preparar saída e mapa
    df_encoded = df_target.copy()
    mapa_indices = {}

    # 6) Função utilitária para extrair Series de forma robusta com várias tentativas
    def extrair_serie_robusta(df, col_name):
        """
        Tenta várias estratégias para retornar uma pd.Series com os dados da coluna.
        Retorna tuple (serie, metodo_usado, detalhe) — se falhar, retorna (None, None, motivo).
        """
        attempts = []

        # strategy 1: acesso direto por nome (já normalizado)
        try:
            s = df[col_name]
            if isinstance(s, pd.Series):
                return s, "direct_df[col]", None
        except Exception as e:
            attempts.append(("direct_df[col]", str(e)))

        # strategy 2: df[[col]].squeeze() — para quando for DataFrame com um único col
        try:
            s = df[[col_name]].squeeze()
            if isinstance(s, pd.Series):
                return s, "df[[col]].squeeze()", None
            # squeeze pode retornar scalar if 1x1; handle below
        except Exception as e:
            attempts.append(("df[[col]].squeeze()", str(e)))

        # strategy 3: df.loc[:, col_name]
        try:
            s = df.loc[:, col_name]
            if isinstance(s, pd.Series):
                return s, "df.loc[:, col]", None
        except Exception as e:
            attempts.append(("df.loc[:, col]", str(e)))

        # strategy 4: procura por colunas que contenham o nome (substring)
        try:
            matches = [c for c in df.columns if col_name in c]
            if matches:
                s = df[matches[0]].squeeze()
                if isinstance(s, pd.Series):
                    return s, "substring_match", f"matched_column:{matches[0]}"
        except Exception as e:
            attempts.append(("substring_match", str(e)))

        # strategy 5: aproximação por difflib (closest match)
        try:
            close = get_close_matches(col_name, df.columns, n=1, cutoff=0.6)
            if close:
                s = df[close[0]].squeeze()
                if isinstance(s, pd.Series):
                    return s, "difflib_close_match", f"matched_column:{close[0]}"
        except Exception as e:
            attempts.append(("difflib_close_match", str(e)))

        # strategy 6: acessar por posição se existir um column index equivalente (não ideal)
        try:
            idx = None
            # tenta converter col_name para número (ex: 'col_3' -> 3) — aqui apenas tentativa defensiva
            # (normalmente não aplicável, mas não custa tentar)
            # se falhar, ignora
            # pass
        except Exception as e:
            attempts.append(("position_access", str(e)))

        # Todas falharam: retorna detalhe com tentativas
        detalhe = {"attempts": attempts, "available_columns_sample": list(df.columns[:10])}
        return None, None, detalhe

    # 7) Itera e codifica cada atributo detectado
    for col in atributos_cols:
        dbg("--------------------------------------------------")
        dbg(f"[COL] Iniciando processamento da coluna detectada: '{col}'")

        # 7.1: Verifica presença exata
        if col not in df_base.columns:
            dbg(f"[WARN] Coluna '{col}' não encontrada com nome exato no Excel. Tentaremos estratégias de recuperação...")

        serie, metodo, detalhe = extrair_serie_robusta(df_base, col)

        if serie is None:
            dbg(f"[ERROR] Não foi possível extrair a coluna '{col}'. Detalhes das tentativas:")
            dbg(json.dumps(detalhe, default=str, indent=2, ensure_ascii=False))
            # cria Series fallback com 'NULO' para manter alinhamento
            fallback = pd.Series(["NULO"] * len(df_base), index=df_base.index)
            serie_final = fallback
            metodo_usado = "fallback_NULO"
            dbg(f"[FALLBACK] Coluna '{col}' preenchida com 'NULO' (tamanho {len(fallback)}).")
        else:
            metodo_usado = metodo
            serie_final = serie

            # se for DataFrame ou scalar por acidente, converte
            if isinstance(serie_final, pd.DataFrame):
                dbg(f"[WARN] Extração retornou DataFrame para '{col}'. Squeeze usado para obter Series.")
                serie_final = serie_final.squeeze()

            # Caso a squeeze devolva um scalar, transforma em Series repetida
            if not isinstance(serie_final, pd.Series):
                dbg(f"[WARN] Extração devolveu tipo {type(serie_final)}; convertendo para Series repetida.")
                serie_final = pd.Series([serie_final] * len(df_base), index=df_base.index)

        # 7.2 Debug: tipo e amostra
        dbg(f"[DEBUG] Coluna '{col}' — método usado: {metodo_usado}")
        try:
            dbg(f"[DEBUG] Tipo after extraction: {serie_final.dtype}; primeiras 5: {serie_final.head(5).tolist()}")
        except Exception as e:
            dbg(f"[DEBUG] Erro ao mostrar amostra: {e}")

        # 7.3 Normaliza strings: fillna, to string, strip, remove acentos
        try:
            # preserva NA original para numeric? Vamos transformar em string para mapear valores únicos coerentemente
            serie_proc = serie_final.fillna("NULO").astype(str).str.strip().apply(unidecode)
        except Exception as e:
            dbg(f"[WARN] Falha ao normalizar coluna '{col}': {e}")
            serie_proc = pd.Series(["NULO"] * len(df_base), index=df_base.index)

        # 7.4 Cria mapeamento e mapeia
        try:
            valores_unicos = sorted(serie_proc.unique().tolist())
            mapa_coluna = {v: i + 1 for i, v in enumerate(valores_unicos)}
            mapa_indices[col] = mapa_coluna
            df_encoded[col] = serie_proc.map(mapa_coluna)
            dbg(f"[ENCODE] Coluna '{col}' — {len(valores_unicos)} valores únicos mapeados. (método: {metodo_usado})")
        except Exception as e:
            dbg(f"[ERROR] Falha ao criar mapa para '{col}': {e}")
            dbg(traceback.format_exc())
            # fallback: preenche com NA
            df_encoded[col] = pd.NA
            mapa_indices[col] = {}

    dbg("✅ Codificação concluída para atributos detectados.")
    dbg("------------------------------------------------------------")

    # 8) Adiciona colunas de valores do Excel base (valor_cols)
    for col in valor_cols:
        col_lower = col.lower()
        if col_lower in df_base.columns:
            try:
                df_encoded[col] = df_base[col_lower].values
                dbg(f"[VAL] Coluna de valor '{col}' adicionada a partir de '{col_lower}'.")
            except Exception as e:
                dbg(f"[WARN] Falha ao anexar valor '{col_lower}': {e}")
                df_encoded[col] = pd.NA
        else:
            # tenta encontrar similar
            close = get_close_matches(col_lower, df_base.columns, n=1, cutoff=0.6)
            if close:
                try:
                    df_encoded[col] = df_base[close[0]].values
                    dbg(f"[VAL] Coluna de valor '{col}' adicionada a partir de similar '{close[0]}'.")
                except Exception as e:
                    dbg(f"[WARN] Falha ao anexar similar '{close[0]}' para '{col}': {e}")
                    df_encoded[col] = pd.NA
            else:
                df_encoded[col] = pd.NA
                dbg(f"[WARN] Coluna de valor '{col}' não encontrada; preenchida com NA.")

    # 9) Salva mapa de índices JSON (tenta salvar com várias estratégias)
    try:
        with open(output_json_path, "w", encoding="utf-8") as f:
            json.dump(mapa_indices, f, ensure_ascii=False, indent=4)
        dbg(f"✅ Arquivo de índices salvo em: {output_json_path}")
    except Exception as e:
        dbg(f"[ERROR] Falha ao salvar JSON em '{output_json_path}': {e}")
        try:
            alt_path = os.path.splitext(output_json_path)[0] + "_alt.json"
            with open(alt_path, "w", encoding="utf-8") as f:
                json.dump(mapa_indices, f, ensure_ascii=False, indent=4)
            dbg(f"[RECOVERY] Mapa salvo em caminho alternativo: {alt_path}")
        except Exception as e2:
            dbg(f"[FATAL] Não foi possível salvar mapa de índices: {e2}")

    # 10) Salva dataset final
    output_path_final = df_weights_path.replace(".csv", "_full.csv")
    try:
        df_encoded.to_csv(output_path_final, index=False)
        dbg(f"✅ Dataset final salvo em: {output_path_final}")
    except Exception as e:
        dbg(f"[ERROR] Falha ao salvar '{output_path_final}': {e}")
        try:
            alt_out = df_weights_path.replace(".csv", "_full_backup.csv")
            df_encoded.to_csv(alt_out, index=False)
            dbg(f"[RECOVERY] Dataset salvo em backup: {alt_out}")
        except Exception as e2:
            dbg(f"[FATAL] Não foi possível salvar dataset final: {e2}")

    dbg(f"🔢 Total de colunas agora: {len(df_encoded.columns)}")
    dbg("------------------------------------------------------------")

    return df_encoded, mapa_indices








df_output = pd.concat(
    [df_data.drop(columns=PCA_W_COLS, errors='ignore'), df_pca_weights, df_data['Weight_Pattern_ID']],
    axis=1
)

for col in keep_cols:
    if col not in df_output.columns:
        print(f"[DEBUG 5.3] Adicionando coluna ausente: {col}")
        df_output[col] = np.nan

df_output = df_output[keep_cols]
df_output.to_csv(OUTPUT_CSV, index=False)

print(f"✅ Arquivo final salvo: {OUTPUT_CSV.name}")
print(f"[DEBUG 5.4] Total de colunas salvas: {len(df_output.columns)}")
print(f"[DEBUG 5.5] Amostra final das colunas: {df_output.columns.tolist()[:15]} ...")


# === 6. Anexar as 36 variáveis categóricas codificadas ===
# df_encoded = anexar_atributos_codificados()
df_encoded, *_ = anexar_atributos_codificados()

def save_full_weight_pattern(df_data, df_enc, output_path):
    """
    Combina dados de clusterização, atributos e valores de sorteio em um único dataset numérico,
    garantindo consistência de tipos, remoção de duplicatas e merge eficiente.
    """
    import os
    import pandas as pd
    from pathlib import Path

    print("[DEBUG] Salvando conjunto completo (df_full)...")

    # 🔹 1️⃣ Padronizar nomes e tipos (sem acentos / maiúsculas)
    from unidecode import unidecode

    def normalize_str(x):
        """Remove acentos, converte para minúsculo e remove espaços extras."""
        if isinstance(x, str):
            return unidecode(x).lower().strip()
        return str(x).strip()

    # Normaliza colunas
    df_data.columns = [normalize_str(c) for c in df_data.columns]
    df_enc.columns = [normalize_str(c) for c in df_enc.columns]

    # Garante existência da chave
    if "concurso" not in df_data.columns or "concurso" not in df_enc.columns:
        raise KeyError("❌ Coluna 'concurso' não encontrada em uma das bases!")

    # 🔸 Normaliza valores da chave (remove acentos e case-sensitive)
    df_data["concurso"] = df_data["concurso"].astype(str).map(normalize_str)
    df_enc["concurso"] = df_enc["concurso"].astype(str).map(normalize_str)

    # 🔸 Remove duplicatas de forma segura (antes do merge)
    dupe_enc = df_enc["concurso"].duplicated().sum()
    dupe_data = df_data["concurso"].duplicated().sum()

    if dupe_enc > 0:
        print(f"[WARN] df_enc contém {dupe_enc} concursos duplicados — removendo duplicatas com base em 'concurso'.")
        df_enc = df_enc.drop_duplicates(subset=["concurso"], keep="first")

    if dupe_data > 0:
        print(f"[WARN] df_data contém {dupe_data} concursos duplicados — mantendo apenas o primeiro.")
        df_data = df_data.drop_duplicates(subset=["concurso"], keep="first")


    # 🔹 2️⃣ Remover colunas duplicadas antes do merge
    cols_em_comum = [c for c in df_enc.columns if c in df_data.columns and c != "concurso"]
    if cols_em_comum:
        print(f"[WARN] Removendo {len(cols_em_comum)} colunas duplicadas em df_data: {cols_em_comum[:10]} ...")
        df_data = df_data.drop(columns=cols_em_comum, errors="ignore")

    # 🔹 3️⃣ Remover duplicatas de chave para evitar explosão no merge
    dupe_count = df_enc["concurso"].duplicated().sum()
    if dupe_count > 0:
        print(f"[WARN] df_enc contém {dupe_count} concursos duplicados — removendo duplicatas...")
        df_enc = df_enc.drop_duplicates(subset=["concurso"], keep="first")

    dupe_data = df_data["concurso"].duplicated().sum()
    if dupe_data > 0:
        print(f"[WARN] df_data contém {dupe_data} concursos duplicados — mantendo apenas o primeiro...")
        df_data = df_data.drop_duplicates(subset=["concurso"], keep="first")

    # 🔹 4️⃣ Merge seguro e validado
    try:
        df_full = pd.merge(df_data, df_enc, on="concurso", how="left", validate="1:1")
    except Exception as e:
        print(f"[FALLBACK] Merge padrão falhou ({e}), aplicando merge sem validação...")
        df_full = pd.merge(df_data, df_enc, on="concurso", how="left")

    # 🔹 5️⃣ Limpar colunas duplicadas (ex: _x, _y, repetições)
    df_full = df_full.loc[:, ~df_full.columns.duplicated()]
    df_full = df_full[[c for c in df_full.columns if not c.endswith(("_x", "_y"))]]

    # 🔹 6️⃣ Converter colunas numéricas onde possível
    for col in df_full.columns:
        if df_full[col].dtype == object:
            try:
                if df_full[col].dropna().astype(str).str.replace(".", "", 1).str.isnumeric().all():
                    df_full[col] = pd.to_numeric(df_full[col], errors="coerce")
            except Exception:
                pass

    # 🔹 7️⃣ Preencher NaN com 0
    df_full = df_full.fillna(0)

    # 🔹 8️⃣ Detectar colunas principais
    expected_pcas = [f"pc{i}" for i in range(1, 21)]
    value_cols = [
        "premio_alto", "acumulou_flag", "acum_3x", "prev_acum",
        "primeiro_apos_ganho", "valor_acumulado",
        "estimativa_premio_acumulado", "valor_arrecadado"
    ]
    base_cols = [
        "concurso", "regime", "f_meta", "cluster_id", "g_n",
        *[f"w_base_{i}" for i in range(6)],
        *[f"r_h_{i}" for i in range(6)]
    ]

    # 🔹 9️⃣ Atributos de data e contexto detectados dinamicamente
    attr_cols = [c for c in df_full.columns if c not in base_cols + value_cols + expected_pcas]

    # 🔹 🔟 Reorganizar ordem de colunas
    ordered_cols = base_cols + attr_cols + expected_pcas + value_cols
    ordered_cols = [c for c in ordered_cols if c in df_full.columns]
    df_full = df_full[ordered_cols]

    # 🔹 11️⃣ Salvar CSV final completo
    final_path = Path(output_path) / "df_weight_patterns_full.csv"
    df_full.to_csv(final_path, index=False, sep=";")

    print(f"✅ Dataset final salvo em: {final_path}")
    print(f"🔢 Total de colunas agora: {len(df_full.columns)}")
    print(f"[DEBUG] Colunas amostra: {df_full.columns[:15].tolist()} ...")

    return df_full


# 🔧 Execução
df_full = save_full_weight_pattern(df_data, df_encoded, str(OUT_DIR))


elapsed_time = time.time() - start_time
with open(REPORT_FILE, 'w', encoding='utf8') as f:
    f.write('Relatório de Clusterização de Padrão de Pesos — BLOCO 04\n\n')
    f.write(f'Data: {pd.Timestamp.now()}\n')
    f.write(f'Tempo de Execução: {elapsed_time:.2f}s\n\n')
    f.write('--- PCA ---\n')
    f.write(f'Features: {len(WEIGHT_FEATURES)}\n')
    f.write(f'Componentes: {n_components_used}\n')
    f.write(f'Variância Explicada: {explained_variance*100:.2f}%\n\n')
    f.write('--- DBSCAN ---\n')
    f.write(f'eps: {DBSCAN_EPS:.4f}\n')
    f.write(f'min_samples: {DBSCAN_MIN_SAMPLES}\n')
    f.write(f'Clusters: {n_clusters}\n')
    f.write(f'Outliers: {n_outliers} ({outlier_ratio:.2f}%)\n\n')
    f.write('--- Saídas ---\n')
    f.write(f'{OUTPUT_CSV.name}\n')
    f.write(f'{PCA_MODEL_FILE.name}\n')
    f.write(f'{DBSCAN_MODEL_FILE.name}\n')

print(f'🗂️ Relatório salvo em: {REPORT_FILE.name}')
print('================================================================================')
print(f"BLOCO 04 FINALIZADO ✅ Tempo total: {elapsed_time:.2f}s")
