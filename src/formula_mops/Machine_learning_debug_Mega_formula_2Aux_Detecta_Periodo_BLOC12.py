# === BLOCO 01 — INGESTÃO AJUSTADA (núcleo + contexto) COM AJUSTE DE COLUNAS CATEGÓRICAS ===
import os, re, unicodedata
from pathlib import Path
import pandas as pd
import numpy as np

# Configurações de diretório (Assumindo que esta estrutura é a correta)
BASE_DIR = Path.cwd() / 'Dados_mega_formulas'
EXCEL_PATH = BASE_DIR / 'mega_historico_completo.xlsx'
OUT_DIR = BASE_DIR / 'ingest_block_01'
OUT_DIR.mkdir(parents=True, exist_ok=True)

def norm(s):
    if not isinstance(s,str): return s
    # Normaliza, remove acentos, substitui espaços por underscores e torna minúsculas
    s = unicodedata.normalize('NFKD', s)
    s = ''.join(ch for ch in s if not unicodedata.combining(ch))
    s = re.sub(r'\s+','_',s) # Substitui espaços por '_'
    return s.strip().lower()

# === 1. DEFINIÇÃO E NORMALIZAÇÃO DAS LISTAS DE COLUNAS ===

# Colunas de Núcleo - Nomes originais
CORE_COLS_RAW = [
    'concurso','f_meta','regime',
    'w_base_0','w_base_1','w_base_2','w_base_3','w_base_4','w_base_5',
    'r_h_0','r_h_1','r_h_2','r_h_3','r_h_4','r_h_5'
]

# Indicadores de Valor / Acumulo - Nomes originais
VALUE_COLS_RAW = [
    'premio_alto','acumulou_flag','acum_3x','prev_acum','primeiro_apos_ganho',
    'Valor_Acumulado', 
    'Estimativa_Premio_Acumulado', 
    'Valor_Arrecadado' 
]

# Indicadores Temporais (36) - Nomes originais
TIME_COLS_RAW = [
    'ano','mes','dia','diadasemana','numerosemanaiso','trimestre','semestre','diadoano','finaldesemana',
    'paridadedodia','semanadomes','semanadoano','bimestre','quadrimestre','diadotrimestre','diadosemestre',
    'diasrestantesano','diaespecialano','idadedalua','fasedalua','angulolunar','distancialua_km','signosolar',
    'percentualiluminado','energialunar','elementozodiacal','polaridadezodiacal','feriadobrasil',
    'diasateproximoferiado','diaespecialmundial','feriado_nacional','diasemananum','numerodianoano',
    'dia_juliano','ano_bissexto','diaastronomico'
]

# Aplica norm() em todas as listas RAW para garantir a consistência
CORE_COLS = [norm(c) for c in CORE_COLS_RAW]
VALUE_COLS = [norm(c) for c in VALUE_COLS_RAW]
TIME_COLS = [norm(c) for c in TIME_COLS_RAW]
ALL_REQUIRED = CORE_COLS + VALUE_COLS + TIME_COLS

# Colunas de dezenas possíveis, normalizadas
POSS_DCOLS = [norm(c) for c in ['d1','d2','d3','d4','d5','d6','numero_1','numero_2','numero_3','numero_4','numero_5','numero_6']]

# Lista de colunas que são categóricas (mapeadas para numérico), também normalizadas
CATEGORICAL_COLS = [norm(c) for c in ['diadasemana', 'paridadedodia', 'finaldesemana', 'fasedalua', 'signosolar', 
                                      'elementozodiacal', 'polaridadezodiacal', 'feriadobrasil', 'feriado_nacional']]


print("\n=== BLOCO 01 — LENDO PLANILHA ===")
df = pd.read_excel(EXCEL_PATH)
original_columns = df.columns.tolist()
# Normaliza as colunas do DataFrame
df.columns = [norm(c) for c in original_columns]

# FILTRO CRÍTICO: Remoção de colunas duplicadas após a normalização (Resolve o erro 'DataFrame object has no attribute tolist')
df = df.loc[:, ~df.columns.duplicated(keep='first')].copy()

print("→ Colunas normalizadas e únicas no DF:", df.columns.tolist())

# Verificar colunas essenciais
missing = [c for c in ALL_REQUIRED if c not in df.columns]
if missing:
    log_path = OUT_DIR / "missing_columns.txt"
    with open(log_path, "w", encoding='utf8') as f:
        f.write("\n".join(missing))
    raise ValueError(f"❌ Colunas faltando no Excel. Veja {log_path} para detalhes: {missing}")

df = df[ALL_REQUIRED].copy()

# --- prev_d1..d6 ---
dcols = [c for c in df.columns if any(pc in c for pc in POSS_DCOLS)]
dcols = sorted(dcols)[:6]

df_sorted = df.sort_values('concurso').reset_index(drop=True)
if len(dcols)==6:
    df_sorted[['prev_d1','prev_d2','prev_d3','prev_d4','prev_d5','prev_d6']] = df_sorted[dcols].shift(1)
else:
    df_sorted[['prev_d1','prev_d2','prev_d3','prev_d4','prev_d5','prev_d6']] = np.nan

df = pd.merge(df, df_sorted[['concurso','prev_d1','prev_d2','prev_d3','prev_d4','prev_d5','prev_d6']], on='concurso', how='left')

# Round 3 casas para matching histórico
for c in CORE_COLS:
    if c.startswith('w_base_') or c.startswith('r_h_'):
        # Converte para float antes do round
        df[c + '_round3'] = pd.to_numeric(df[c], errors='coerce').round(3)


# --- Mapear colunas categóricas ---

def safe_map(series, mapping):
    # Aplica norm, garantindo que o valor é tratado como string, e mapeia.
    return series.apply(lambda x: norm(str(x)) if pd.notna(x) else np.nan).map(mapping).fillna(0)


# O mapeamento usa os nomes normalizados
df['diadasemana'] = safe_map(df['diadasemana'], {'segunda-feira': 1, 'terca-feira': 2, 'quarta-feira': 3, 'quinta-feira': 4, 'sexta-feira': 5, 'sabado': 6, 'domingo': 7})
df['paridadedodia'] = safe_map(df['paridadedodia'], {'par': 0, 'impar': 1})
df['finaldesemana'] = safe_map(df['finaldesemana'], {'sim': 1, 'nao': 0, '1': 1, '0': 0})
df['fasedalua'] = safe_map(df['fasedalua'], {'nova': 0, 'crescente': 1, 'cheia': 2, 'minguante': 3})
df['signosolar'] = safe_map(df['signosolar'], {'aries': 1, 'touro': 2, 'gemeos': 3, 'cancer': 4, 'leao': 5, 'virgem': 6, 'libra': 7, 'escorpiao': 8, 'sagitario': 9, 'capricornio': 10, 'aquario': 11, 'peixes': 12})
df['elementozodiacal'] = safe_map(df['elementozodiacal'], {'fogo': 1, 'terra': 2, 'ar': 3, 'agua': 4})
df['polaridadezodiacal'] = safe_map(df['polaridadezodiacal'], {'feminino': 0, 'masculino': 1})
df['feriadobrasil'] = safe_map(df['feriadobrasil'], {'sim': 1, 'nao': 0, '1': 1, '0': 0})
df['feriado_nacional'] = safe_map(df['feriado_nacional'], {'sim': 1, 'nao': 0, '1': 1, '0': 0})


# Identificação de Colunas para Conversão
cols_to_convert = [col for col in ALL_REQUIRED if col not in CATEGORICAL_COLS]

print("→ Colunas para conversão numérica:", cols_to_convert)

# Conversão explícita de todas as colunas restantes
for col in cols_to_convert:
    if col in df.columns:
        print(f"🔄 Tentando converter coluna: '{col}'")
        try:
            # Usando .tolist() como bypass para garantir o tipo de argumento primitivo
            df[col] = pd.to_numeric(df[col].tolist(), errors='coerce')
            print(f"✅ Coluna '{col}' convertida com sucesso para tipo: {df[col].dtype}")
        except Exception as e:
            # Log de falha (agora não deve mais ocorrer)
            print(f"❌ Falha crítica ao converter coluna '{col}': {e}")
            
# === Salvar arquivos ===
df.to_csv(OUT_DIR / "df_full.csv", index=False)

df_core_cols = CORE_COLS + ['prev_d1','prev_d2','prev_d3','prev_d4','prev_d5','prev_d6']
# Filtra as colunas do df_core para garantir que existem no df antes de salvar
df_core_cols_filtered = [col for col in df_core_cols if col in df.columns]

df[df_core_cols_filtered].to_csv(OUT_DIR / "df_core.csv", index=False)

print("✅ BLOCO 01 finalizado")
print(f"→ df_full.csv (contexto + indicadores)")
print(f"→ df_core.csv (núcleo determinístico + prev)")













# # mod_find_cycles.py
# # MÓDULO 02: VETOR DE ESTADO S(n) - CONSUMIDOR
# # OBJETIVO: Lê o arquivo df_full.csv (saída do BLOCO 01), cria e padroniza o Vetor de Estado S(n).
# # -----------------------------------------------------------------------------------------------

# import os
# from pathlib import Path
# import pandas as pd
# import numpy as np
# import pickle
# from sklearn.preprocessing import StandardScaler

# # ==============================================================================
# # CONFIGURAÇÕES GLOBAIS
# # ==============================================================================
# # Define o diretório base e o diretório de saída/consumo
# BASE_DIR = Path.cwd() / 'Dados_mega_formulas'
# OUT_DIR = BASE_DIR / 'ingest_block_01'
# # Garante que o diretório de saída (que é também o de consumo) existe
# OUT_DIR.mkdir(parents=True, exist_ok=True)


# # ==============================================================================
# # === BLOCO 02 — VETOR DE ESTADO S(n) (CONSUMIDOR) ===
# # ==============================================================================
# def run_block_02():
#     """
#     Lê o CSV limpo (df_full.csv), seleciona as features, padroniza (StandardScaler)
#     e salva o vetor de estado S(n), o Scaler e o DataFrame resultante.
#     """
#     print(f"\n✅ EXECUTANDO O BLOCO 02 — VETOR DE ESTADO S(n) (CONSUMINDO DF_FULL.CSV)")
#     BASE = OUT_DIR
    
#     # === 1. Carregar Dados Brutos ===
#     INPUT_FILE = BASE / "df_full.csv"
#     print(f"\n[DEBUG 2.1 - O QUE VAI ABRIR] Procurando arquivo de entrada do BLOCO 01 em: {INPUT_FILE.resolve()}")
    
#     # Carrega a saída LIMPA e NUMÉRICA do BLOCO 01
#     try:
#         df = pd.read_csv(INPUT_FILE)
#         print(f"→ df_full.csv carregado com sucesso. Linhas: {len(df)}")
#     except FileNotFoundError:
#         print(f"❌ Erro: O arquivo df_full.csv não foi encontrado. Execute o BLOCO 01 primeiro.")
#         return
        
#     # --- DEBUG: O QUE TEM NO LUGAR ---
#     print(f"[DEBUG 2.2 - DADOS CARREGADOS] Shape do DataFrame (df): {df.shape}")
#     print(f"   Colunas disponíveis (df.columns): {df.columns.tolist()}")
#     print("-" * 80)
        
#     # === 1. DEFINIÇÃO DAS FEATURES PARA O VETOR DE ESTADO ===
#     # Colunas de Peso (W) e Residual Histórico (R)
#     W = [f"w_base_{i}" for i in range(6)]
#     R = [f"r_h_{i}" for i in range(6)]
#     CORE12 = W + R
    
#     # Colunas Temporais (36) - Nomes normalizados em minúsculas
#     TEMP = [
#         'ano','mes','dia','diadasemana','numerosemanaiso','trimestre','semestre','diadoano','finaldesemana',
#         'paridadedodia','semanadomes','semanadoano','bimestre','quadrimestre','diadotrimestre','diadosemestre',
#         'diasrestantesano','diaespecialano','idadedalua','fasedalua','angulolunar','distancialua_km','signosolar',
#         'percentualiluminado','energialunar','elementozodiacal','polaridadezodiacal','feriadobrasil',
#         'diasateproximoferiado','diaespecialmundial','feriado_nacional','diasemananum','numerodianoano',
#         'dia_juliano','ano_bissexto','diaastronomico'
#     ]
    
#     ALL_FEATURES_EXPECTED = CORE12 + TEMP
    
#     # Filtra colunas que realmente existem no df_full
#     ALL_FEATURES = [c for c in ALL_FEATURES_EXPECTED if c in df.columns]
    
#     # --- DEBUG: O QUE VAI COMPARAR COM O QUE ---
#     missing_features = [c for c in ALL_FEATURES_EXPECTED if c not in df.columns]
#     print(f"[DEBUG 2.3 - SELEÇÃO DE FEATURES] Features ESPERADAS ({len(ALL_FEATURES_EXPECTED)}): {ALL_FEATURES_EXPECTED[:5]}... ({len(ALL_FEATURES_EXPECTED)} total)")
#     print(f"   Features ENCONTRADAS/SELECIONADAS ({len(ALL_FEATURES)}): {ALL_FEATURES[:5]}... ({len(ALL_FEATURES)} total)")
#     if missing_features:
#         print(f"   Aviso: {len(missing_features)} features esperadas ({missing_features[:3]}...) não foram encontradas no 'df_full.csv'.")
#     print(f"→ {len(ALL_FEATURES)} colunas selecionadas para o Vetor de Estado S(n).")

#     # === 2. CRIAÇÃO DO VETOR DE ESTADO (PADRONIZAÇÃO) ===
    
#     # Cria a matriz X com os dados numéricos (float ou int)
#     X = df[ALL_FEATURES].astype(float).fillna(0).values

#     # Padronização (Scaler)
#     scaler = StandardScaler()
#     Xs = scaler.fit_transform(X)
    
#     # --- DEBUG: O QUE VAI MUDAR PARA O QUE ---
#     print(f"\n[DEBUG 2.4 - TRANSFORMAÇÃO (PADRONIZAÇÃO)]")
#     print(f"   Shape da Matriz de Entrada (X): {X.shape}")
#     # Mostra os primeiros 5 valores da primeira linha (índice 0)
#     print(f"   Primeira Linha de X (Valores Originais): {X[0, :5]}") 
#     print(f"   Primeira Linha de Xs (Valores Padronizados): {Xs[0, :5]}")
#     print(f"   Scaler.mean_ (Média de cada feature usada na padronização - 5 primeiras): {scaler.mean_[:5]}")
#     print("-" * 80)
    
#     # === 3. SALVAR COMPONENTES DO ESTADO ===
    
#     # --- DEBUG: O QUE VAI SALVAR ONDE (states.npy) ---
#     NPY_PATH = BASE / "states.npy"
#     # Salva o array de estados numéricos padronizados
#     np.save(NPY_PATH, Xs)
#     print(f"[DEBUG 2.5 - SALVANDO ARRAY] Array padronizado (Xs, shape {Xs.shape}) salvo em: {NPY_PATH.resolve()}")

#     # --- DEBUG: O QUE VAI SALVAR ONDE (scaler.pkl) ---
#     SCALER_PATH = BASE / "scaler.pkl"
#     # Salva o objeto Scaler (necessário para reverter ou aplicar em novos dados)
#     pickle.dump(scaler, open(SCALER_PATH,"wb"))
#     print(f"[DEBUG 2.6 - SALVANDO SCALER] Objeto StandardScaler salvo em: {SCALER_PATH.resolve()}")
    
#     # === 4. CRIAR DATAFRAME FINAL DO ESTADO ===
    
#     # Cria nomes das colunas S1, S2, ...
#     S_cols = [f"S{i+1}" for i in range(Xs.shape[1])]
#     dfS = pd.DataFrame(Xs, columns=S_cols)
    
#     # Inserir dados de controle (não padronizados: concurso, f_meta, etc.)
#     control_cols = ["concurso","f_meta","regime","prev_d1","prev_d2","prev_d3","prev_d4","prev_d5","prev_d6"]
    
#     # --- DEBUG: Inserção de Colunas de Controle ---
#     print(f"[DEBUG 2.7 - COLUNAS DE CONTROLE] Inserindo colunas não-padronizadas no início de dfS: {control_cols}")
    
#     for col in control_cols:
#         if col in df.columns:
#             # Insere as colunas de controle no início do DataFrame de Estados
#             dfS.insert(0, col, df[col].values)

#     # --- DEBUG: Amostra Final ---
#     print("\n[DEBUG 2.8 - AMOSTRA FINAL] Primeiras 5 linhas do DataFrame de Saída (df_states.csv):")
#     print(dfS.head())
#     print(f"   Colunas FINAIS do df_states.csv: {dfS.columns.tolist()}")

#     # Salva o DataFrame final
#     DF_STATES_PATH = BASE / "df_states.csv"
#     dfS.to_csv(DF_STATES_PATH, index=False)

#     print(f"✅ BLOCO 02 concluído — {len(dfS)} registros, {len(S_cols)} features padronizadas")
#     print(f"→ [DEBUG 2.9 - SAÍDA FINAL CSV] df_states.csv (Vetor S(n)) salvo em: {DF_STATES_PATH.resolve()}")


# if __name__ == "__main__":
#     run_block_02()
















# # mod_find_cycles.py
# # MÓDULO 02: VETOR DE ESTADO S(n) - CONSUMIDOR
# # OBJETIVO: Lê o arquivo df_full.csv (saída do BLOCO 01), cria e padroniza o Vetor de Estado S(n).
# # -----------------------------------------------------------------------------------------------

# import os
# from pathlib import Path
# import pandas as pd
# import numpy as np
# import pickle
# from sklearn.preprocessing import StandardScaler

# # ==============================================================================
# # CONFIGURAÇÕES GLOBAIS
# # ==============================================================================
# # Define o diretório base e o diretório de saída/consumo
# BASE_DIR = Path.cwd() / 'Dados_mega_formulas'
# OUT_DIR = BASE_DIR / 'ingest_block_01'
# # Garante que o diretório de saída (que é também o de consumo) existe
# OUT_DIR.mkdir(parents=True, exist_ok=True)


# # ==============================================================================
# # === BLOCO 02 — VETOR DE ESTADO S(n) (CONSUMIDOR) ===
# # ==============================================================================
# def run_block_02():
#     """
#     Lê o CSV limpo (df_full.csv), seleciona as features, padroniza (StandardScaler)
#     e salva o vetor de estado S(n), o Scaler e o DataFrame resultante.
#     """
#     print(f"\n✅ EXECUTANDO O BLOCO 02 — VETOR DE ESTADO S(n) (CONSUMINDO DF_FULL.CSV)")
#     BASE = OUT_DIR
    
#     # === 1. Carregar Dados Brutos ===
#     INPUT_FILE = BASE / "df_full.csv"
#     print(f"\n[DEBUG 2.1 - O QUE VAI ABRIR] Procurando arquivo de entrada do BLOCO 01 em: {INPUT_FILE.resolve()}")
    
#     # Carrega a saída LIMPA e NUMÉRICA do BLOCO 01
#     try:
#         df = pd.read_csv(INPUT_FILE)
#         print(f"→ df_full.csv carregado com sucesso. Linhas: {len(df)}")
#     except FileNotFoundError:
#         print(f"❌ Erro: O arquivo df_full.csv não foi encontrado. Execute o BLOCO 01 primeiro.")
#         return
        
#     # --- DEBUG: O QUE TEM NO LUGAR ---
#     print(f"[DEBUG 2.2 - DADOS CARREGADOS] Shape do DataFrame (df): {df.shape}")
#     print(f"   Colunas disponíveis (df.columns): {df.columns.tolist()}")
#     print("-" * 80)
        
#     # === 1. DEFINIÇÃO DAS FEATURES PARA O VETOR DE ESTADO ===
#     # Colunas de Peso (W) e Residual Histórico (R)
#     W = [f"w_base_{i}" for i in range(6)]
#     R = [f"r_h_{i}" for i in range(6)]
#     CORE12 = W + R
    
#     # Colunas Temporais (36) - Nomes normalizados em minúsculas
#     TEMP = [
#         'ano','mes','dia','diadasemana','numerosemanaiso','trimestre','semestre','diadoano','finaldesemana',
#         'paridadedodia','semanadomes','semanadoano','bimestre','quadrimestre','diadotrimestre','diadosemestre',
#         'diasrestantesano','diaespecialano','idadedalua','fasedalua','angulolunar','distancialua_km','signosolar',
#         'percentualiluminado','energialunar','elementozodiacal','polaridadezodiacal','feriadobrasil',
#         'diasateproximoferiado','diaespecialmundial','feriado_nacional','diasemananum','numerodianoano',
#         'dia_juliano','ano_bissexto','diaastronomico'
#     ]
    
#     ALL_FEATURES_EXPECTED = CORE12 + TEMP
    
#     # Filtra colunas que realmente existem no df_full
#     ALL_FEATURES = [c for c in ALL_FEATURES_EXPECTED if c in df.columns]
    
#     # --- DEBUG: O QUE VAI COMPARAR COM O QUE ---
#     missing_features = [c for c in ALL_FEATURES_EXPECTED if c not in df.columns]
#     print(f"[DEBUG 2.3 - SELEÇÃO DE FEATURES] Features ESPERADAS ({len(ALL_FEATURES_EXPECTED)}): {ALL_FEATURES_EXPECTED[:5]}... ({len(ALL_FEATURES_EXPECTED)} total)")
#     print(f"   Features ENCONTRADAS/SELECIONADAS ({len(ALL_FEATURES)}): {ALL_FEATURES[:5]}... ({len(ALL_FEATURES)} total)")
#     if missing_features:
#         print(f"   Aviso: {len(missing_features)} features esperadas ({missing_features[:3]}...) não foram encontradas no 'df_full.csv'.")
#     print(f"→ {len(ALL_FEATURES)} colunas selecionadas para o Vetor de Estado S(n).")

#     # === 2. CRIAÇÃO DO VETOR DE ESTADO (PADRONIZAÇÃO) ===
    
#     # Cria a matriz X com os dados numéricos (float ou int)
#     X = df[ALL_FEATURES].astype(float).fillna(0).values

#     # Padronização (Scaler)
#     # scaler = StandardScaler()
#     # Xs = scaler.fit_transform(X)
#     # 1️⃣ Colunas que não devem ser padronizadas
#     NON_SCALE = W + R  # ['w_base_0'...'r_h_5']

#     # 2️⃣ Colunas que vão ser padronizadas
#     SCALE_FEATURES = [c for c in ALL_FEATURES if c not in NON_SCALE]

#     # 3️⃣ Criar matrizes separadas
#     X_non_scale = df[NON_SCALE].astype(float).fillna(0).values
#     X_scale = df[SCALE_FEATURES].astype(float).fillna(0).values

#     # 4️⃣ Padronização apenas das features que devem ser padronizadas
#     scaler = StandardScaler()
#     X_scale_s = scaler.fit_transform(X_scale)

#     # 5️⃣ Reunir novamente
#     # Primeiro as não padronizadas, depois as padronizadas
#     Xs_combined = np.concatenate([X_non_scale, X_scale_s], axis=1)

#     # Atualiza a lista de colunas na ordem correta
#     ALL_FEATURES_FINAL = NON_SCALE + SCALE_FEATURES

#     # Criar DataFrame final do vetor de estado
#     dfS = pd.DataFrame(Xs_combined, columns=ALL_FEATURES_FINAL)

#     # Inserir colunas de controle no início
#     control_cols = ["concurso","f_meta","regime"]
#     for col in control_cols:
#         if col in df.columns:
#             dfS.insert(0, col, df[col].values)

    
#     # --- DEBUG: O QUE VAI MUDAR PARA O QUE ---
#     print(f"\n[DEBUG 2.4 - TRANSFORMAÇÃO (PADRONIZAÇÃO)]")
#     print(f"   Shape da Matriz de Entrada (X): {X.shape}")
#     # Mostra os primeiros 5 valores da primeira linha (índice 0)
#     print(f"   Primeira Linha de X (Valores Originais): {X[0, :5]}") 
#     # print(f"   Primeira Linha de Xs (Valores Padronizados): {Xs[0, :5]}")
#     print(f"   Primeira Linha de Xs_combined (Valores Finais do Vetor de Estado): {Xs_combined[0, :5]}")
#     print(f"   Scaler.mean_ (Média de cada feature usada na padronização - 5 primeiras): {scaler.mean_[:5]}")
#     print("-" * 80)
    
#     # === 3. SALVAR COMPONENTES DO ESTADO ===
    
#     # --- DEBUG: O QUE VAI SALVAR ONDE (states.npy) ---
#     NPY_PATH = BASE / "states.npy"
#     # Salva o array de estados numéricos padronizados
#     # np.save(NPY_PATH, Xs)
#     np.save(NPY_PATH, Xs_combined)
#     # print(f"[DEBUG 2.5 - SALVANDO ARRAY] Array padronizado (Xs, shape {Xs.shape}) salvo em: {NPY_PATH.resolve()}")
#     print(f"[DEBUG 2.5 - SALVANDO ARRAY] Array padronizado (Xs_combined, shape {Xs_combined.shape}) salvo em: {NPY_PATH.resolve()}")


#     # --- DEBUG: O QUE VAI SALVAR ONDE (scaler.pkl) ---
#     SCALER_PATH = BASE / "scaler.pkl"
#     # Salva o objeto Scaler (necessário para reverter ou aplicar em novos dados)
#     pickle.dump(scaler, open(SCALER_PATH,"wb"))
#     print(f"[DEBUG 2.6 - SALVANDO SCALER] Objeto StandardScaler salvo em: {SCALER_PATH.resolve()}")
    
#     # === 4. CRIAR DATAFRAME FINAL DO ESTADO ===
    
#     # CORREÇÃO: Usar ALL_FEATURES como nome das colunas para compatibilidade com o BLOCO 03.
#     # dfS = pd.DataFrame(Xs, columns=ALL_FEATURES)
#     dfS = pd.DataFrame(Xs_combined, columns=ALL_FEATURES_FINAL)  # ✅ usar Xs_combined e ALL_FEATURES_FINAL

    
#     # Inserir dados de controle (não padronizados: concurso, f_meta, etc.)
#     # CORREÇÃO: Remover colunas 'prev_d1' a 'prev_d6'
#     control_cols = ["concurso","f_meta","regime"]
    
#     # --- DEBUG: Inserção de Colunas de Controle ---
#     print(f"[DEBUG 2.7 - COLUNAS DE CONTROLE] Inserindo colunas não-padronizadas no início de dfS: {control_cols}")
    
#     for col in control_cols:
#         if col in df.columns:
#             # Insere as colunas de controle no início do DataFrame de Estados
#             dfS.insert(0, col, df[col].values)

#     # --- DEBUG: Amostra Final ---
#     print("\n[DEBUG 2.8 - AMOSTRA FINAL] Primeiras 5 linhas do DataFrame de Saída (df_states.csv):")
#     print(dfS.head())
#     print(f"   Colunas FINAIS do df_states.csv: {dfS.columns.tolist()}")

#     # Salva o DataFrame final
#     DF_STATES_PATH = BASE / "df_states.csv"
#     dfS.to_csv(DF_STATES_PATH, index=False)

#     print(f"✅ BLOCO 02 concluído — {len(dfS)} registros, {Xs_combined.shape[1]} features padronizadas")
#     print(f"→ [DEBUG 2.9 - SAÍDA FINAL CSV] df_states.csv (Vetor S(n)) salvo em: {DF_STATES_PATH.resolve()}")
#     print(f"✅ BLOCO 02 concluído — {len(dfS)} registros, {len(SCALE_FEATURES)} features padronizadas")


# if __name__ == "__main__":
#     run_block_02()

















# ==========================================================================================
# Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC12.py
# BLOCO 02 — VETOR DE ESTADO S(n)
# ------------------------------------------------------------------------------------------
# OBJETIVO:
#   - Ler o arquivo df_full.csv (saída do BLOCO 01)
#   - Manter intactos os dados principais (pesos e correções)
#   - Padronizar somente as variáveis temporais e derivadas
#   - Gerar e salvar o vetor de estado S(n), o Scaler e o DataFrame final
# ==========================================================================================

import os
from pathlib import Path
import pandas as pd
import numpy as np
import pickle
from sklearn.preprocessing import StandardScaler

# ==============================================================================
# CONFIGURAÇÕES GLOBAIS
# ==============================================================================
BASE_DIR = Path.cwd() / "Dados_mega_formulas"
OUT_DIR = BASE_DIR / "ingest_block_01"
OUT_DIR.mkdir(parents=True, exist_ok=True)


# ==============================================================================
# BLOCO 02 — EXECUÇÃO
# ==============================================================================
def run_block_02():
    print("\n====================================================")
    print("⚙️ BLOCO 02 — VETOR DE ESTADO S(n)")
    print("====================================================\n")

    # === 1️⃣ LOCALIZAÇÃO DO ARQUIVO ===
    INPUT_FILE = OUT_DIR / "df_full.csv"
    if not INPUT_FILE.exists():
        print(f"❌ ERRO: O arquivo {INPUT_FILE} não foi encontrado. Execute o BLOCO 01 primeiro.")
        return

    print(f"[DEBUG 2.1] Lendo df_full.csv de: {INPUT_FILE.resolve()}")
    df = pd.read_csv(INPUT_FILE)
    print(f"→ Linhas: {len(df)} | Colunas: {len(df.columns)}")
    print(f"→ Colunas detectadas: {df.columns[:10].tolist()} ...\n")

    # === 2️⃣ DEFINIÇÃO DAS COLUNAS BASE (WHITELIST) ===
    cols_core = [
        "concurso", "f_meta", "regime",
        *[f"w_base_{i}" for i in range(6)],
        *[f"r_h_{i}" for i in range(6)],
        "ano","mes","dia","diadasemana","numerosemanaiso","trimestre","semestre","diadoano",
        "finaldesemana","paridadedodia","semanadomes","semanadoano","bimestre","quadrimestre",
        "diadotrimestre","diadosemestre","diasrestantesano","idadedalua","fasedalua","angulolunar",
        "distancialua_km","signosolar","percentualiluminado","energialunar","elementozodiacal",
        "polaridadezodiacal"
    ]

    # filtra apenas colunas existentes
    df = df[[c for c in cols_core if c in df.columns]].copy()
    print(f"[DEBUG 2.2] Colunas mantidas após whitelist: {len(df.columns)}\n")

    # === 3️⃣ DEFINIÇÃO DAS FEATURES ===
    W = [f"w_base_{i}" for i in range(6)]
    R = [f"r_h_{i}" for i in range(6)]
    NON_SCALE = ["f_meta", "regime"] + W + R
    SCALE_FEATURES = [c for c in df.columns if c not in NON_SCALE + ["concurso"]]

    print(f"[DEBUG 2.3] Variáveis NÃO padronizadas: {NON_SCALE}")
    print(f"[DEBUG 2.4] Variáveis padronizadas ({len(SCALE_FEATURES)}): {SCALE_FEATURES[:5]} ...\n")

    # === 4️⃣ CONVERSÃO DE TIPOS E PREPARAÇÃO ===
    for col in NON_SCALE + SCALE_FEATURES:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

    # === 5️⃣ PADRONIZAÇÃO SOMENTE DAS FEATURES SECUNDÁRIAS ===
    X_non_scale = df[NON_SCALE].values
    X_scale = df[SCALE_FEATURES].values

    scaler = StandardScaler()
    X_scale_std = scaler.fit_transform(X_scale)

    # === 6️⃣ RECONSTRUÇÃO DA MATRIZ FINAL ===
    Xs_combined = np.concatenate([X_non_scale, X_scale_std], axis=1)
    ALL_FEATURES_FINAL = NON_SCALE + SCALE_FEATURES

    dfS = pd.DataFrame(Xs_combined, columns=ALL_FEATURES_FINAL)
    dfS.insert(0, "concurso", df["concurso"].values)

    # === 7️⃣ DEBUG DE AVALIAÇÃO ===
    print("[DEBUG 2.5] Exemplo de linha do vetor de estado:")
    print(dfS.head(1).to_string(index=False))
    print(f"\nScaler.mean_ (primeiras 5): {np.round(scaler.mean_[:5],4)}")
    print(f"Scaler.var_ (primeiras 5): {np.round(scaler.var_[:5],4)}")
    print("-----------------------------------------------------")

    # === 8️⃣ SALVAMENTO DOS ARTEFATOS ===
    NPY_PATH = OUT_DIR / "states.npy"
    np.save(NPY_PATH, Xs_combined)
    print(f"[DEBUG 2.6] states.npy salvo com shape {Xs_combined.shape}")

    SCALER_PATH = OUT_DIR / "scaler.pkl"
    with open(SCALER_PATH, "wb") as f:
        pickle.dump(scaler, f)
    print(f"[DEBUG 2.7] scaler.pkl salvo ({len(SCALE_FEATURES)} variáveis padronizadas)")

    DF_STATES_PATH = OUT_DIR / "df_states.csv"
    dfS.to_csv(DF_STATES_PATH, index=False)
    print(f"[DEBUG 2.8] df_states.csv salvo ({len(dfS)} linhas, {len(dfS.columns)} colunas)\n")

    # === 9️⃣ CHECAGEM DE NORMALIZAÇÃO ===
    df_check = pd.DataFrame(X_scale_std, columns=SCALE_FEATURES)
    means = df_check.mean().mean()
    stds = df_check.std().mean()
    print(f"[CHECK] Média média (esperado ≈ 0): {means:.4f}")
    print(f"[CHECK] Desvio médio (esperado ≈ 1): {stds:.4f}")
    print("-----------------------------------------------------")

    print(f"✅ BLOCO 02 concluído com sucesso — {len(dfS)} registros, {len(SCALE_FEATURES)} features padronizadas")
    print(f"📁 Saídas: {DF_STATES_PATH.name}, {NPY_PATH.name}, {SCALER_PATH.name}\n")


# ==============================================================================
if __name__ == "__main__":
    run_block_02()












