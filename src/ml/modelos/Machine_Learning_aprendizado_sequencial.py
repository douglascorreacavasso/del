# Machine_Learning_aprendizado_sequencial.py

import pandas as pd
import numpy as np
import os
import logging
from sklearn.preprocessing import MinMaxScaler
from tensorflow.keras.models import Sequential, load_model
from tensorflow.keras.layers import LSTM, Dense, Dropout
from tensorflow.keras.callbacks import EarlyStopping, ModelCheckpoint
from sklearn.metrics import mean_squared_error, mean_absolute_error
import joblib # Para salvar e carregar o scaler e feature_cols
from pandas.api.types import is_object_dtype, is_bool_dtype, is_numeric_dtype # Importar para clareza
import re # Importar para usar expressões regulares

# Configurações de logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")

# Paths
ARQUIVO_DADOS_PROCESSADOS = os.path.join("dados_processados", "dados_final.pkl")
PASTA_MODELOS_SEQUENCIAIS = "modelos_sequenciais"
os.makedirs(PASTA_MODELOS_SEQUENCIAIS, exist_ok=True)
MODELO_LSTM_SALVO = os.path.join(PASTA_MODELOS_SEQUENCIAIS, "lstm_model.keras") # Atualizado para o formato .keras
SCALER_LSTM_SALVO = os.path.join(PASTA_MODELOS_SEQUENCIAIS, "scaler_lstm.pkl")
FEATURE_COLS_LSTM_SALVO = os.path.join(PASTA_MODELOS_SEQUENCIAIS, "feature_cols_lstm.pkl") # Para salvar as colunas usadas pelo scaler

# Hyperparâmetros do modelo
TIMESTEP = 10  # Quantos sorteios anteriores para prever o próximo
EPOCHS = 50
BATCH_SIZE = 32
LSTM_UNITS = 100 # Número de unidades na camada LSTM
DROPOUT_RATE = 0.2 # Taxa de dropout para regularização

def carregar_dados():
    """Carrega os dados pré-processados."""
    if not os.path.exists(ARQUIVO_DADOS_PROCESSADOS):
        logging.error(f"❌ Arquivo de dados processados não encontrado: {ARQUIVO_DADOS_PROCESSADOS}")
        return None
    df = pd.read_pickle(ARQUIVO_DADOS_PROCESSADOS)
    logging.info(f"✔️ Dados processados carregados: {df.shape[0]} linhas, {df.shape[1]} colunas.")
    logging.info(f"DataFrame carregado dtypes:\n{df.dtypes.to_string()}")
    logging.info(f"DataFrame carregado head:\n{df.head().to_string()}")
    
    # Garantir que 'Resultado' seja uma lista de inteiros
    if 'Resultado' not in df.columns:
        if all(col in df.columns for col in ['N1', 'N2', 'N3', 'N4', 'N5', 'N6']):
            df['Resultado'] = df[['N1', 'N2', 'N3', 'N4', 'N5', 'N6']].values.tolist()
        else:
            logging.error("❌ Colunas N1-N6 não encontradas para criar 'Resultado'.")
            return None
    
    # Garantir que 'Soma_Total' existe, ou criá-la
    if 'Soma_Total' not in df.columns:
        logging.warning("⚠️ Coluna 'Soma_Total' não encontrada. Criando a partir de 'Resultado'.")
        df["Soma_Total"] = df['Resultado'].apply(lambda x: sum(x) if isinstance(x, list) else None)
        df.dropna(subset=['Soma_Total'], inplace=True) # Remover NaNs se a soma não puder ser calculada

    # Ordenar por concurso para garantir a ordem temporal
    if 'Concurso' in df.columns:
        df = df.sort_values(by='Concurso').reset_index(drop=True)
    else:
        logging.warning("⚠️ Coluna 'Concurso' não encontrada. A ordem temporal pode ser inconsistente.")
    
    return df

def coerce_to_scalar(item):
    """
    Tenta converter um item para um valor escalar.
    Lida com Series, listas, tuplas, arrays NumPy e dicionários.
    Registra avisos para casos inesperados.
    """
    # Prioridade 1: Já é um tipo numérico ou NaN
    if isinstance(item, (int, float, np.number)):
        return item
    if pd.isna(item):
        return np.nan

    # Prioridade 2: É uma Series ou NumPy array (extrair escalar se possível)
    if isinstance(item, (pd.Series, np.ndarray)):
        if item.size == 1:
            try:
                return coerce_to_scalar(item.item()) # Recurse with the scalar item
            except ValueError:
                logging.warning(f"⚠️ Não foi possível extrair item escalar de {type(item)}. Retornando NaN. Item: {repr(item)}")
                return np.nan
        elif item.size > 1:
            logging.warning(f"⚠️ Encontrada Series/ndarray com múltiplos elementos. Pegando o primeiro. Item: {repr(item)}")
            # Use .iloc[0] for Series, [0] for ndarray
            first_element = item.iloc[0] if isinstance(item, pd.Series) else item[0]
            return coerce_to_scalar(first_element) # Recurse with first element
        else: # Empty Series/ndarray
            return np.nan

    # Prioridade 3: É uma lista ou tupla (extrair primeiro elemento se possível)
    if isinstance(item, (list, tuple)):
        if len(item) > 0:
            logging.warning(f"⚠️ Encontrada lista/tupla. Pegando o primeiro elemento. Item: {repr(item)}")
            return coerce_to_scalar(item[0]) # Recurse with first element
        else: # Empty list/tuple
            return np.nan
    
    # Prioridade 4: É um dicionário (converter para string)
    elif isinstance(item, dict):
        return str(item) # Dictionaries become string representations

    # Prioridade 5: É uma string (tentar converter para float)
    if isinstance(item, str):
        s_stripped = item.strip()
        # Replace comma with dot for decimal conversion if necessary
        s_cleaned = s_stripped.replace(",", ".")
        try:
            return float(s_cleaned)
        except ValueError:
            # Check for common non-numeric strings that should be NaN
            if s_cleaned.lower() in ["00000", "nan", "none", "regime_1", "regime_2", "outro", "–", "-"]:
                return np.nan
            logging.warning(f"⚠️ String '{item}' não pôde ser convertida para numérico. Retornando NaN.")
            return np.nan

    # Prioridade 6: Outros tipos complexos (dicionários, etc.)
    logging.warning(f"⚠️ Tipo de dado inesperado na célula: {type(item)}. Convertendo para NaN. Valor: {repr(item)}")
    return np.nan

def tratar_coluna_problemática(dataframe: pd.DataFrame, col: str) -> pd.Series:
    """
    Tenta tratar colunas com valores não numéricos, listas ou objetos inesperados
    que a função coerce_to_scalar pode ter tido dificuldade.
    Retorna a coluna tratada como Series com valores coerced para float ou NaN.
    Esta versão é mais robusta para lidar com Series, listas e arrays dentro de células.
    """
    logging.warning(f"⚠️ Tentando tratamento especial da coluna '{col}'.")

    # Trabalha em uma cópia da série original para evitar SettingWithCopyWarning
    original_series = dataframe[col].copy()

    def tratar_valor_interno_especial(x):
        # Prioridade 1: Já é um tipo numérico ou NaN
        if isinstance(x, (int, float, np.number)):
            return x
        if pd.isna(x):
            return np.nan

        # Prioridade 2: É uma Series ou NumPy array (extrair escalar se possível)
        if isinstance(x, (pd.Series, np.ndarray)):
            if x.size == 1:
                try:
                    return tratar_valor_interno_especial(x.item()) # Recurse with the scalar item
                except ValueError:
                    logging.warning(f"⚠️ Não foi possível extrair item escalar de {type(x)} no tratamento especial. Retornando NaN. Item: {repr(x)}")
                    return np.nan
            elif x.size > 1:
                logging.warning(f"⚠️ Encontrada Series/ndarray com múltiplos elementos em '{col}' no tratamento especial. Pegando o primeiro. Valor: {repr(x)}")
                first_element = x.iloc[0] if isinstance(x, pd.Series) else x[0]
                return tratar_valor_interno_especial(first_element) # Recurse with first element
            else: # Empty Series/ndarray
                return np.nan

        # Prioridade 3: É uma lista ou tupla (extrair primeiro elemento se possível)
        if isinstance(x, (list, tuple)):
            if len(x) > 0:
                logging.warning(f"⚠️ Encontrada lista/tupla em '{col}' no tratamento especial. Pegando o primeiro elemento. Valor: {repr(x)}")
                return tratar_valor_interno_especial(x[0]) # Recurse with first element
            else: # Empty list/tuple
                return np.nan
        
        # Prioridade 4: É uma string (tentar converter para float)
        if isinstance(x, str):
            s_stripped = x.strip()
            # Replace comma with dot for decimal conversion if necessary
            s_cleaned = s_stripped.replace(",", ".")
            try:
                return float(s_cleaned)
            except ValueError:
                # Check for common non-numeric strings that should be NaN
                # Usar regex para 'Regime_X' para ser mais flexível
                if re.match(r"Regime_\d+", s_cleaned, re.IGNORECASE) or \
                   s_cleaned.lower() in ["00000", "nan", "none", "outro", "–", "-"]:
                    return np.nan
                logging.warning(f"⚠️ String '{x}' não pôde ser convertida para numérico no tratamento especial. Retornando NaN.")
                return np.nan

        # Prioridade 5: Outros tipos complexos (dicionários, etc.)
        logging.warning(f"⚠️ Tipo de dado inesperado na célula '{col}' no tratamento especial: {type(x)}. Convertendo para NaN. Valor: {repr(x)}")
        return np.nan

    coerced_series = original_series.apply(tratar_valor_interno_especial)

    if coerced_series.isnull().all():
        logging.error(f"❌ Todos os valores em '{col}' continuam inválidos após tratamento especial. Coluna pode ser inútil.")
    else:
        # Log uma amostra de valores não NaN após o tratamento especial
        logging.info(f"✅ Tratamento especial aplicou correção em '{col}' com sucesso parcial ou total. Amostra (não NaN): {coerced_series.dropna().head().to_string()}")

    return coerced_series


def preparar_dados(df):
    """
    Prepara os dados para o modelo LSTM.
    Inclui as novas features de entropia e posicionamento 3D.
    """
    logging.info("🔧 Preparando dados para LSTM, incluindo novas features...")

    # Definir as features que serão usadas pelo LSTM
    features_to_use = [
        'Soma_Total', 'Qtd_Pares', 'Qtd_Impares', 'Media', 'Valor_Acumulado',
        'X_EspiralDourada_ValorCalculado', 'X_Rotacao_Espiral_Local_ValorCalculado',
        'X_Salto_Fibo_Matriz_ValorCalculado', 'X_Onda_Coluna_Phi_ValorCalculado',
        'X_Tensao_Harmonica_Faixas_ValorCalculado', 'X_Propagacao_Pares_3D_ValorCalculado',
        'X_Espiral_Linhas_Phi_ValorCalculado', 'X_Aceleracao_Num3D_ValorCalculado',
        'X_Gravidade_NumProb_ValorCalculado', 'X_Resiliencia_3D_ValorCalculado',
        'X_Ciclo_Senoidal_Quadrantes_ValorCalculado', 'X_ScoreEstruturaDourada_ValorCalculado',
        'X_Pares_ColunaVisual_ValorCalculado', 'X_VizinhoPar_Anterior_ValorCalculado',
        'X_Pares_Quadrante_ValorCalculado', 'X_SemanaPar_BiasPares_ValorCalculado',
        'X_PrimeiroNum_Par_ValorCalculado', 'X_FinalRepetido_Pares_ValorCalculado',
        'X_Paridade_Posicional_ValorCalculado', 'X_IntervaloMedio_Pares_ValorCalculado',
        'X_MaiorGap_Pares_ValorCalculado', 'X_Agrupamento_ParesFaixas_ValorCalculado',
        'X_FaseLua_BiasParidade_ValorCalculado', 'X_Entropia_Paridade_ValorCalculado',
        'X_Influencia_LunarAngular_ValorCalculado',

        'Premio_Por_Ganhador_6_acertos', 'Premio_Por_Ganhador_5_acertos', 'Premio_Por_Ganhador_4_acertos',
        'Ano', 'Mes', 'Dia_Mes', 'Semana_Ano', 'Dia_Ano',
        'Múltiplos de 5', 'PCA_Component_1', 'PCA_Component_2',
        'Altitude (°)', 'Azimute (°)', 'Distância (km)', 'Declinação (°)', 'Ascensão Reta (°)',
        'Ecl. Longitude (°)', 'Ecl. Latitude (°)', 'Paralaxe Horizontal (°)', 'Tempo Sideral Local (°)',
        'Dist. Sol-Lua (°)', 'Vel. Angular Lua (°/h)', 'Fase (°)', 'Iluminação (%)',
        
        'X_Cruzamento_Supermassivo_ValorCalculado', 
        'FaseLua_Signo_FaseNum', 'FaseLua_Signo_ProbFase', 'FaseLua_Signo_SignoNum', 'FaseLua_Signo_ProbSigno',
        'Entropia_Frequencia_Janela', 
        'Pos_3D_Densidade_Media', 'Pos_3D_Variancia_Densidade', 'Pos_3D_Entropia_Posicional', 
        'Regime_Entropia_Numerico', # <--- ALTERADO AQUI: Usar a coluna numérica
        'Modo_Operacional', 
        'Regime_Acumulado', 
    ]
    features_to_use.extend([f'Pos_3D_Freq_{j+1:02d}' for j in range(60)])
    
    for signo in ['Áries', 'Touro', 'Gêmeos', 'Câncer', 'Leão', 'Virgem', 'Libra', 'Escorpião', 'Sagitário', 'Capricórnio', 'Aquário', 'Peixes']:
        col_name = f'X_Signo_{signo}_ValorCalculado'
        if col_name in df.columns:
            features_to_use.append(col_name)

    other_x_val_cols = [
        'X_Padroes_Agregados_ValorCalculado', 'X_Premio_Lua_Fibo_ValorCalculado', 'X_Premio_Terminacoes_ValorCalculado',
        'X_Tempo_Primos_Moldura_Cluster_ValorCalculado', 'X_Triplo_Primo_Moldura_Cluster_ValorCalculado',
        'X_Repetidos_ClusterPCA_ValorCalculado', 'X_Signo_Moldura_ValorCalculado', 'X_Tendencia_Primos_ValorCalculado',
        'X_Cluster_Atracao_ValorCalculado', 'X_Ciclo_ParImpar_ValorCalculado', 'X_Fibo_Score_ValorCalculado',
        'X_Feriado_Cod_ValorCalculado', 'X_Orbital_Lua_ValorCalculado', 'X_Surto_Num_ValorCalculado',
        'X_Moldura_Primos_ValorCalculado', 'X_Padrao_Segunda_ValorCalculado', 'X_Padrao_Terca_ValorCalculado',
        'X_Padrao_Quarta_ValorCalculado', 'X_Padrao_Quinta_ValorCalculado', 'X_Padrao_Sexta_ValorCalculado',
        'X_Padrao_Sabado_ValorCalculado', 'X_Padrao_Domingo_ValorCalculado', 'X_LuaNova_ValorCalculado',
        'X_LuaCrescente_ValorCalculado', 'X_LuaCheia_ValorCalculado', 'X_LuaMinguante_ValorCalculado',
        'X_Espelhamento_Pares_ValorCalculado', 'X_Inversao_Lua_Pares_ValorCalculado', 'X_Dispersao_Pares_ValorCalculado',
        'X_Anomalia_Temporal_ValorCalculado', 'X_Forca_Paridade_ValorCalculado', 'X_Reversao_Pares_ValorCalculado',
        'X_Contexto_Tempo_Pares_ValorCalculado', 'X_Astral_Pares_ValorCalculado', 'X_Indicadores_Pares_ValorCalculado',
        'X_MMP_Paridade_20_ValorCalculado', 'Freq_Matriz_Posicao_ValorCalculado', 'Prob_Condicional_ValorCalculado',
        'Tendencia_Crescente_ValorCalculado', 'Tendencia_Decrescente_ValorCalculado', 'Padrao_Quadrado_ValorCalculado',
        'Padrao_Cruz_ValorCalculado', 'Padrao_ZigZag_ValorCalculado', 'RepeticaoTotal_ValorCalculado',
        'RepeticaoParcial_ValorCalculado', 'Classificacao_RF_ValorCalculado', 'Classificacao_GB_ValorCalculado',
        'Valida_KFold_5_ValorCalculado', 'Treino_PenalizacaoErros_ValorCalculado', 'Resumo_Treino_ValorCalculado',
        'Par_ValorCalculado', 'Impar_ValorCalculado', 'Primo_ValorCalculado', 'Sequencia2_ValorCalculado',
        'Sequencia3_ValorCalculado', 'Diagonal2_ValorCalculado', 'Diagonal3_ValorCalculado', 'Diagonal4_ValorCalculado',
        'PadraoL_ValorCalculado', 'DivisivelPor2_ValorCalculado', 'DivisivelPor3_ValorCalculado',
        'DivisivelPor4_ValorCalculado', 'DivisivelPor5_ValorCalculado', 'ProximoDe_1_ValorCalculado',
        'ProximoDe_2_ValorCalculado', 'PremioAlto_ValorCalculado', 'X_Astral_Estrategico_ValorCalculado',
        'X_Pares_Repetidos_ValorCalculado', 'X_Cluster_Zodiacal_ValorCalculado', 'X_Orbital_Salto_ValorCalculado',
        'X_Matriz_Atrativo_ValorCalculado', 'X_Fibo_Triangular_ValorCalculado', 'X_Score_Global_ValorCalculado',
        'X_Tempo_Evento_ValorCalculado', 'X_Cod_Visuais_ValorCalculado', 'X_Estrutura_Tripla_ValorCalculado'
    ]
    # Remover duplicatas da lista de features, mantendo a ordem
    features_to_use = list(dict.fromkeys(features_to_use))

    # Filtrar apenas as features que realmente existem no DataFrame
    existing_features = [f for f in features_to_use if f in df.columns]
    logging.info(f"✔️ {len(existing_features)} features selecionadas para o LSTM.")
    logging.info(f"Features selecionadas: {existing_features}")

    # Criar uma cópia explícita para evitar SettingWithCopyWarning e modificações indesejadas
    # Isso é CRUCIAL para garantir que as operações neste script não afetem o DataFrame original
    # que pode ser usado por outros módulos ou em execuções subsequentes.
    data = df[existing_features].copy(deep=True)

    # --- NOVO: Etapa de Validação e Coerção Universal de Elementos ---
    logging.info("🔍 Verificando e coercindo elementos não escalares no DataFrame...")
    
    # Esta função é para ser usada no .apply() e deve ser robusta a qualquer tipo de 'x'
    def is_problematic_element_for_log(x):
        # Se x for uma Series ou ndarray, já é problemático para uma célula escalar
        if isinstance(x, (pd.Series, np.ndarray)):
            return True
        # Caso contrário, verifica se não é um tipo escalar básico e não é NaN
        return not (isinstance(x, (int, float, bool, np.number)) or pd.isna(x) or isinstance(x, str))


    for col in data.columns:
        try:
            # Tenta a coerção padrão para escalar
            data[col] = data[col].apply(coerce_to_scalar)
            
            # Após a coerção inicial, verifica se a coluna ainda não é numérica
            # Isso pode acontecer se coerce_to_scalar retornou strings ou outros objetos
            # que pd.to_numeric não consegue converter sem errors='coerce'.
            if not is_numeric_dtype(data[col]):
                logging.warning(f"⚠️ Coluna '{col}' ainda não é numérica após coerce_to_scalar. Tentando tratamento especial.")
                data[col] = tratar_coluna_problemática(data, col)

        except Exception as e:
            # Se coerce_to_scalar falhar por alguma razão inesperada, tenta o tratamento especial
            logging.error(f"❌ Falha inesperada ao aplicar coerce_to_scalar em '{col}': {e}. Tentando tratamento especial.")
            data[col] = tratar_coluna_problemática(data, col)

        # Log uma amostra após a coerção para verificar (sem indexação complexa)
        # Coleta os primeiros 5 elementos que não são numéricos e não são NaN
        problematic_elements_sample = []
        # Usar .values para evitar problemas de indexação com Series
        for item in data[col].head(10).values: # Iterar sobre os primeiros 10 elementos para uma amostra
            if is_problematic_element_for_log(item):
                problematic_elements_sample.append(repr(item))
            if len(problematic_elements_sample) >= 5: # Limita a amostra a 5
                break

        if problematic_elements_sample:
            logging.warning(f"⚠️ Coluna '{col}' ainda contém elementos inesperados após todas as coerções. Amostra: {', '.join(problematic_elements_sample)}")
        else:
            logging.info(f"✔️ Elementos em '{col}' processados (se houver). Amostra: {data[col].head().to_string()}")


    # Step 1: Handle categorical/object and boolean columns, coercing to numeric
    # Este bloco é mantido, mas agora deve ser mais robusto devido às etapas anteriores de coerção
    for col in existing_features:
        if col not in data.columns:
            logging.warning(f"⚠️ Coluna '{col}' não encontrada no DataFrame 'data' para pré-processamento. Pulando.")
            continue

        # Convert object/categorical columns to numeric using Label Encoding
        if is_object_dtype(data[col]):
            logging.info(f"Convertendo coluna categórica/object '{col}' para numérica (Label Encoding) no LSTM prep.")
            unique_values = data[col].unique()
            # Filter out NaN from unique_values for mapping, map NaN explicitly later
            clean_unique_values = [v for v in unique_values if pd.notna(v)]
            mapping = {value: i for i, value in enumerate(clean_unique_values)}
            data[col] = data[col].map(mapping)
            # Map NaN values if they exist
            data[col] = data[col].fillna(np.nan)

        # Convert boolean columns to integer (0 or 1)
        elif is_bool_dtype(data[col]):
            logging.info(f"Convertendo coluna booleana '{col}' para numérica (0/1) no LSTM prep.")
            data[col] = data[col].astype(int)

        # Coerce all columns to numeric, converting non-numeric values to NaN
        # Este é o ponto crítico. Adicionamos um try-except para diagnóstico.
        if not is_numeric_dtype(data[col]):
            logging.warning(f"⚠️ Coluna '{col}' ainda não é numérica após coerção inicial. Tentando pd.to_numeric com 'coerce'.")
            try:
                data[col] = pd.to_numeric(data[col], errors='coerce')
            except TypeError as e:
                logging.critical(f"❌ ERRO CRÍTICO: TypeError ao converter coluna '{col}' para numérica. Detalhes: {e}")
                logging.critical(f"Amostra de valores problemáticos em '{col}' (não numéricos e não NaN):")
                # Tenta isolar os valores que não são numéricos e não são NaN
                problematic_values = data[col][~data[col].apply(lambda x: isinstance(x, (int, float, np.number)) or pd.isna(x))]
                logging.critical(f"{problematic_values.head(10).to_string()}")
                logging.critical(f"dtype atual de '{col}': {data[col].dtype}")
                # Retorna None para parar a execução e permitir a depuração
                return None, None, None, None, None, None, None
            except Exception as e:
                logging.critical(f"❌ ERRO INESPERADO ao converter coluna '{col}' para numérica: {e}")
                return None, None, None, None, None, None, None

    # Step 2: Handle NaNs after all type conversions
    logging.info("Filling remaining NaNs...")
    for col in data.columns:
        if data[col].isnull().any():
            if is_numeric_dtype(data[col]):
                mean_val = data[col].mean()
                if np.isnan(mean_val) and data[col].count() == 0: # Se a coluna está completamente NaN
                    data[col] = data[col].fillna(0)
                    logging.warning(f"⚠️ Coluna '{col}' estava completamente NaN. Preenchida com 0.")
                else:
                    data[col] = data[col].fillna(mean_val)
                    logging.info(f"Preenchidos NaNs da coluna '{col}' com a média ({mean_val:.2f}).")
            else:
                mode_val = data[col].mode()
                if not mode_val.empty:
                    data[col] = data[col].fillna(mode_val.iloc[0]) # Use .iloc[0] for FutureWarning
                    logging.warning(f"Preenchidos NaNs da coluna '{col}' não numérica com a moda ('{mode_val.iloc[0]}').")
                else:
                    data[col] = data[col].fillna('UNKNOWN_FILLED')
                    logging.warning(f"Preenchidos NaNs da coluna '{col}' não numérica com 'UNKNOWN_FILLED' (sem moda).")

    # Final check for any remaining NaNs before scaling
    if data.isnull().any().any():
        logging.error("❌ ERRO GRAVE: NaNs ainda presentes no DataFrame 'data' ANTES da normalização. Isso causará falha no modelo. Tentando preencher com 0.")
        data = data.fillna(0) # Final fallback

    logging.info("✅ Pré-processamento de tipos e NaNs concluído.")
    logging.info(f"DataFrame 'data' dtypes após pré-processamento:\n{data.dtypes.to_string()}")
    logging.info(f"DataFrame 'data' head após pré-processamento:\n{data.head().to_string()}")

    # Normalização dos dados
    scaler = MinMaxScaler(feature_range=(0, 1))
    data_scaled = scaler.fit_transform(data)
    data_scaled = pd.DataFrame(data_scaled, columns=existing_features) # Manter nomes das colunas
    
    # Salvar o scaler e as feature_cols para uso posterior na previsão
    joblib.dump(scaler, SCALER_LSTM_SALVO)
    joblib.dump(existing_features, FEATURE_COLS_LSTM_SALVO)
    logging.info(f"✔️ Scaler e lista de features salvas em {PASTA_MODELOS_SEQUENCIAIS}.")

    # Encontrar o índice da coluna alvo ('Soma_Total') no conjunto de features escalado
    try:
        target_feature_index_for_lstm = existing_features.index('Soma_Total')
    except ValueError:
        logging.error("❌ A coluna 'Soma_Total' não foi encontrada nas features selecionadas. Não é possível prosseguir.")
        return None, None, None, None, None, None, None


    # Criar sequências para LSTM
    X, y = [], []
    for i in range(len(data_scaled) - TIMESTEP):
        X.append(data_scaled.iloc[i:(i + TIMESTEP)].values)
        y.append(data_scaled.iloc[i + TIMESTEP, target_feature_index_for_lstm]) # Prever a Soma_Total do próximo sorteio

    X = np.array(X)
    y = np.array(y)

    # Dividir em treino e teste
    split_ratio = 0.8
    split_index = int(len(X) * split_ratio)

    X_train, X_test = X[:split_index], X[split_index:]
    y_train, y_test = y[:split_index], y[split_index:]

    logging.info(f"✔️ Dados preparados para LSTM. X_train: {X_train.shape}, y_train: {y_train.shape}, X_test: {X_test.shape}, y_test: {y_test.shape}")
    
    return X_train, y_train, X_test, y_test, scaler, target_feature_index_for_lstm, existing_features # Passar existing_features como features_used_by_scaler


def construir_modelo_lstm(input_shape):
    """Constrói o modelo LSTM."""
    logging.info(f"🏗️ Construindo modelo LSTM com input_shape: {input_shape}")
    model = Sequential([
        LSTM(LSTM_UNITS, activation='relu', input_shape=input_shape, return_sequences=True),
        Dropout(DROPOUT_RATE),
        LSTM(LSTM_UNITS // 2, activation='relu', return_sequences=False),
        Dropout(DROPOUT_RATE),
        Dense(LSTM_UNITS // 4, activation='relu'),
        Dense(1) # Saída única para a soma total
    ])
    model.compile(optimizer='adam', loss='mse')
    model.summary(print_fn=logging.info)
    return model

def treinar_modelo_lstm(model, X_train, y_train, X_test, y_test):
    """Treina o modelo LSTM."""
    logging.info("🚀 Iniciando treinamento do modelo LSTM...")
    early_stopping = EarlyStopping(monitor='val_loss', patience=10, restore_best_weights=True)
    model_checkpoint = ModelCheckpoint(MODELO_LSTM_SALVO, save_best_only=True, monitor='val_loss', mode='min')
    
    history = model.fit(
        X_train, y_train,
        epochs=EPOCHS,
        batch_size=BATCH_SIZE,
        validation_data=(X_test, y_test),
        callbacks=[early_stopping, model_checkpoint],
        verbose=1 # Mostra a barra de progresso
    )
    logging.info("✅ Treinamento do modelo LSTM concluído.")

def avaliar_modelo_lstm(model, X_test, y_test, scaler, target_feature_index):
    """Avalia o modelo LSTM e desnormaliza os resultados."""
    logging.info("📊 Avaliando modelo LSTM...")
    y_pred_scaled = model.predict(X_test)

    # Para desnormalizar, precisamos de um array que tenha o mesmo número de features que o scaler foi treinado
    # Vamos criar um array de zeros com o formato original e preencher apenas a coluna da 'Soma_Total'
    # com os valores previstos (escalados).
    dummy_array_pred = np.zeros((len(y_pred_scaled), scaler.n_features_in_))
    dummy_array_pred[:, target_feature_index] = y_pred_scaled.flatten()
    y_pred = scaler.inverse_transform(dummy_array_pred)[:, target_feature_index]

    dummy_array_true = np.zeros((len(y_test), scaler.n_features_in_))
    dummy_array_true[:, target_feature_index] = y_test.flatten()
    y_true = scaler.inverse_transform(dummy_array_true)[:, target_feature_index]

    mse = mean_squared_error(y_true, y_pred)
    mae = mean_absolute_error(y_true, y_pred)
    rmse = np.sqrt(mse)

    logging.info(f"Resultados da Avaliação do Modelo (desnormalizados):")
    logging.info(f"  MSE: {mse:.2f}")
    logging.info(f"  MAE: {mae:.2f}")
    logging.info(f"  RMSE: {rmse:.2f}")

    # Exemplo de algumas previsões vs. valores reais
    logging.info("\nPrimeiras 5 Previsões vs. Valores Reais:")
    for i in range(min(5, len(y_true))):
        logging.info(f"  Real: {y_true[i]:.0f}, Previsto: {y_pred[i]:.0f}")

def prever_proximo_sorteio(model, df, scaler, target_feature_index, features_used_by_scaler):
    """
    Faz a previsão da Soma_Total para o próximo sorteio.
    Recebe as features que o scaler foi treinado para garantir a compatibilidade.
    """
    logging.info("🔮 Fazendo previsão para o próximo sorteio...")
    
    # Pegar os últimos 'TIMESTEP' sorteios do DataFrame original
    # Certificar que df está ordenado temporalmente
    df_last_sequence = df[features_used_by_scaler].tail(TIMESTEP).copy(deep=True) # Deep copy here too

    if len(df_last_sequence) < TIMESTEP:
        logging.warning(f"⚠️ Não há dados suficientes ({len(df_last_sequence)} registros) para formar a sequência de previsão ({TIMESTEP} registros).")
        return None

    # Garantir que as colunas na sequência final são numéricas e sem NaNs
    for col in df_last_sequence.columns:
        # Aplica a mesma lógica de coerção de escalar para a sequência de previsão
        try:
            df_last_sequence[col] = df_last_sequence[col].apply(coerce_to_scalar)
            if not is_numeric_dtype(df_last_sequence[col]):
                df_last_sequence[col] = tratar_coluna_problemática(df_last_sequence, col)
        except Exception as e:
            logging.error(f"❌ Falha ao pré-processar coluna '{col}' para previsão: {e}. Tentando tratamento especial.")
            df_last_sequence[col] = tratar_coluna_problemática(df_last_sequence, col)

        if df_last_sequence[col].isnull().any():
            if is_numeric_dtype(df_last_sequence[col]):
                mean_val = df_last_sequence[col].mean()
                if np.isnan(mean_val) and df_last_sequence[col].count() == 0:
                    df_last_sequence[col] = df_last_sequence[col].fillna(0)
                    logging.warning(f"Preenchidos NaNs na sequência final da coluna '{col}' com 0 (coluna completamente NaN).")
                else:
                    df_last_sequence[col] = df_last_sequence[col].fillna(mean_val)
                    logging.warning(f"Preenchidos NaNs na sequência final da coluna '{col}' com a média.")
            else:
                mode_val = df_last_sequence[col].mode()
                if not mode_val.empty:
                    df_last_sequence[col] = df_last_sequence[col].fillna(mode_val.iloc[0]) # Use .iloc[0]
                    logging.warning(f"Preenchidos NaNs na sequência final da coluna '{col}' não numérica com a moda.")
                else:
                    df_last_sequence[col] = df_last_sequence[col].fillna('UNKNOWN_FILLED_PRED')
                    logging.warning(f"Preenchidos NaNs na sequência final da coluna '{col}' não numérica com 'UNKNOWN_FILLED_PRED'.")
            
        if not is_numeric_dtype(df_last_sequence[col]):
            logging.error(f"❌ Coluna '{col}' na sequência final não é numérica após pré-processamento. Impossível prever. Amostra: {df_last_sequence[col].head().to_string()}")
            return None

    # Escalar a sequência
    last_sequence_scaled = scaler.transform(df_last_sequence)
    last_sequence_scaled = last_sequence_scaled.reshape(1, TIMESTEP, -1) # Reshape para (1, TIMESTEP, num_features)

    # Fazer a previsão (escalada)
    predicted_sum_scaled = model.predict(last_sequence_scaled)

    # Desnormalizar a previsão
    dummy_array_pred = np.zeros((1, scaler.n_features_in_))
    dummy_array_pred[0, target_feature_index] = predicted_sum_scaled.flatten()[0]
    predicted_sum = scaler.inverse_transform(dummy_array_pred)[:, target_feature_index][0]

    logging.info(f"✔️ Previsão da Soma_Total para o próximo concurso (desnormalizada): {predicted_sum:.2f}")
    return predicted_sum


def main():
    logging.info("\n" + "="*50 + "\n🧠 Etapa: Aprendizado Sequencial (Modelos LSTM)\n" + "="*50 + "\n")

    df = carregar_dados()
    if df is None or df.empty:
        logging.error("❌ Não foi possível carregar os dados ou o DataFrame está vazio. Encerrando o aprendizado sequencial.")
        return

    # Preparar os dados para o LSTM
    X_train, y_train, X_test, y_test, scaler, target_feature_index_for_lstm, features_used_by_scaler = preparar_dados(df)

    if X_train is None: # Se preparar_dados retornou None devido a um erro crítico
        logging.error("❌ Falha na preparação dos dados para o LSTM. Encerrando.")
        return

    model = None
    # Tenta carregar o modelo existente
    if os.path.exists(MODELO_LSTM_SALVO):
        try:
            logging.info(f"Attempting to load existing LSTM model from: {MODELO_LSTM_SALVO}")
            loaded_model = load_model(MODELO_LSTM_SALVO)
            # Verificar se o input_shape do modelo carregado é compatível com os dados atuais
            expected_num_features = X_train.shape[2]
            if loaded_model.input_shape[2] == expected_num_features:
                model = loaded_model
                logging.info(f"✅ Modelo LSTM carregado de: {MODELO_LSTM_SALVO}. Input shape ({loaded_model.input_shape[2]} features) corresponde aos dados atuais.")
                model.summary(print_fn=logging.info)
            else:
                logging.warning(f"⚠️ Input shape do modelo LSTM carregado ({loaded_model.input_shape[2]} features) NÃO corresponde aos dados atuais ({expected_num_features} features). Reconstruindo e treinando o modelo.")
        except Exception as e:
            logging.warning(f"⚠️ Erro ao carregar o modelo LSTM existente: {e}. Construindo e treinando um novo modelo.")
            model = None # Força a criação de um novo modelo

    if model is None:
        model = construir_modelo_lstm(input_shape=(X_train.shape[1], X_train.shape[2]))
        treinar_modelo_lstm(model, X_train, y_train, X_test, y_test)
        
    # Avaliar o modelo (seja recém-treinado ou carregado)
    avaliar_modelo_lstm(model, X_test, y_test, scaler, target_feature_index_for_lstm)

    # Fazer uma previsão para o próximo sorteio
    previsao_proximo = prever_proximo_sorteio(model, df, scaler, target_feature_index_for_lstm, features_used_by_scaler)
    
    if previsao_proximo is not None:
        logging.info(f"\nPrevisão da Soma_Total para o próximo concurso: {previsao_proximo:.2f}")
    else:
        logging.warning("Não foi possível gerar a previsão para o próximo concurso.")

    logging.info("\n✅ Etapa de Aprendizado Sequencial (Modelos LSTM) concluída.")

if __name__ == "__main__":
    main()
