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
TIMESTEP = 10  # Quantos sorteios anteriores usar para prever o próximo
EPOCHS = 100
BATCH_SIZE = 32
PATIENCE = 10 # Para EarlyStopping

def carregar_dados():
    """Carrega os dados processados."""
    if not os.path.exists(ARQUIVO_DADOS_PROCESSADOS):
        logging.error(f"❌ Arquivo de dados processados não encontrado: {ARQUIVO_DADOS_PROCESSADOS}")
        return None
    df = pd.read_pickle(ARQUIVO_DADOS_PROCESSADOS)
    logging.info(f"✔️ Dados processados carregados: {df.shape[0]} linhas, {df.shape[1]} colunas.")
    
    # Garantir que 'Concurso' seja o índice e esteja ordenado para análises temporais
    if 'Concurso' in df.columns:
        df = df.sort_values(by='Concurso').set_index('Concurso')
    else:
        logging.warning("⚠️ Coluna 'Concurso' não encontrada. A ordem temporal pode ser inconsistente.")
    
    # Remover colunas que não são relevantes ou que podem causar problemas
    # Ex: colunas de strings que não são convertidas, IDs duplicados, etc.
    cols_to_drop = ['Data', 'Resultado', 'Numeros_Sorteados_Str', 'Soma_Dezenas_Ausentes', 'Dezenas_Ausentes_Str', 'Media_Atraso_Dezenas_Ausentes']
    df = df.drop(columns=[col for col in cols_to_drop if col in df.columns], errors='ignore')

    return df

def preparar_dados_para_lstm(df, target_column='Soma_Total'):
    """
    Prepara os dados para o modelo LSTM.
    Identifica features numéricas, lida com NaNs e escala os dados.
    """
    logging.info(f"⚙️ Preparando dados para LSTM com target: '{target_column}'...")

    # Identificar colunas numéricas que serão usadas como features
    # Excluir a coluna alvo da lista de features
    feature_cols = [col for col in df.columns if is_numeric_dtype(df[col]) and col != target_column]
    
    if target_column not in df.columns:
        logging.error(f"❌ Coluna alvo '{target_column}' não encontrada no DataFrame.")
        return None, None, None, None, None

    if not feature_cols:
        logging.error("❌ Nenhuma coluna numérica adequada encontrada para features.")
        return None, None, None, None, None

    logging.info(f"✔️ Colunas de features selecionadas ({len(feature_cols)}): {feature_cols}")

    # Certificar-se de que todas as colunas de features são numéricas e tratar NaNs
    # Usar .apply(pd.to_numeric, errors='coerce') para forçar a conversão e transformar não-numéricos em NaN
    df_features = df[feature_cols].apply(pd.to_numeric, errors='coerce')
    
    # Preencher NaNs nas colunas de features. Média é uma boa estratégia para dados numéricos.
    # Evitar o erro "The truth value of a Series is ambiguous"
    # A verificação de NaNs deve ser feita por coluna.
    for col in df_features.columns:
        if df_features[col].isna().any(): # Check if there are ANY NaNs in the series
            fill_value = df_features[col].mean()
            df_features[col] = df_features[col].fillna(fill_value)
            logging.warning(f"⚠️ NaNs preenchidos na coluna '{col}' com a média ({fill_value:.2f}).")
    
    # Verificar se ainda há NaNs após o preenchimento (para depuração)
    if df_features.isnull().any().any():
        logging.error("❌ Ainda existem NaNs nas features após o preenchimento. Verifique o pré-processamento.")
        logging.error(df_features.isnull().sum()[df_features.isnull().sum() > 0])
        return None, None, None, None, None

    # Separar features (X) e target (y)
    X = df_features.values
    y = df[target_column].values

    # Escalar os dados
    scaler = MinMaxScaler(feature_range=(0, 1))
    X_scaled = scaler.fit_transform(X)
    
    # Salvar o scaler e as colunas de features
    joblib.dump(scaler, SCALER_LSTM_SALVO)
    joblib.dump(feature_cols, FEATURE_COLS_LSTM_SALVO)
    logging.info(f"✔️ Scaler e lista de features salvas em '{PASTA_MODELOS_SEQUENCIAIS}'.")

    # Criar sequências para o LSTM
    X_sequences, y_sequences = build_sequences(X_scaled, y, TIMESTEP)

    if X_sequences.size == 0 or y_sequences.size == 0:
        logging.error("❌ Nenhuma sequência criada. Verifique o TIMESTEP e o tamanho dos dados.")
        return None, None, None, None, None

    # Dividir em conjuntos de treino e teste (mantendo a ordem temporal)
    train_size = int(len(X_sequences) * 0.8)
    X_train, X_test = X_sequences[0:train_size], X_sequences[train_size:len(X_sequences)]
    y_train, y_test = y_sequences[0:train_size], y_sequences[train_size:len(y_sequences)]

    logging.info(f"✅ Dados preparados. X_train shape: {X_train.shape}, y_train shape: {y_train.shape}")
    logging.info(f"X_test shape: {X_test.shape}, y_test shape: {y_test.shape}")

    return X_train, y_train, X_test, y_test, scaler, feature_cols

def build_sequences(data, target, timestep):
    """
    Cria sequências de dados para o modelo LSTM.
    data: array 2D de features escaladas
    target: array 1D do valor alvo
    timestep: número de passos de tempo (sorteios anteriores)
    """
    X, y = [], []
    for i in range(len(data) - timestep):
        X.append(data[i:(i + timestep), :])
        y.append(target[i + timestep])
    return np.array(X), np.array(y)

def construir_modelo_lstm(input_shape):
    """Constrói o modelo LSTM."""
    logging.info(f"⚙️ Construindo modelo LSTM com input_shape: {input_shape}...")
    model = Sequential()
    model.add(LSTM(units=100, return_sequences=True, input_shape=input_shape))
    model.add(Dropout(0.2))
    model.add(LSTM(units=100, return_sequences=False))
    model.add(Dropout(0.2))
    model.add(Dense(units=1)) # Saída única para a Soma_Total
    model.compile(optimizer='adam', loss='mean_squared_error')
    logging.info("✅ Modelo LSTM construído.")
    model.summary(print_fn=logging.info)
    return model

def treinar_modelo_lstm(model, X_train, y_train, X_test, y_test):
    """Treina o modelo LSTM."""
    logging.info("⚙️ Treinando modelo LSTM...")
    early_stopping = EarlyStopping(monitor='val_loss', patience=PATIENCE, restore_best_weights=True)
    model_checkpoint = ModelCheckpoint(MODELO_LSTM_SALVO, save_best_only=True, monitor='val_loss', mode='min')
    
    history = model.fit(X_train, y_train, epochs=EPOCHS, batch_size=BATCH_SIZE, 
                        validation_data=(X_test, y_test), callbacks=[early_stopping, model_checkpoint], verbose=0)
    
    logging.info("✅ Treinamento do modelo LSTM concluído.")
    # O modelo salvo é o que tem o melhor val_loss
    
def avaliar_modelo_lstm(model, X_test, y_test, scaler, target_feature_index):
    """
    Avalia o modelo LSTM e desnormaliza as previsões para comparação.
    target_feature_index: O índice da coluna alvo no scaler para desnormalização.
    """
    logging.info("📊 Avaliando modelo LSTM...")
    predictions_scaled = model.predict(X_test, verbose=0)
    
    # Para desnormalizar, precisamos criar um array com as dimensões corretas para o scaler.
    # O scaler foi treinado em todas as features. Precisamos "recriar" as outras features
    # para desnormalizar apenas a coluna alvo.
    
    # Criar um array de zeros com as dimensões de X_test para desnormalização
    dummy_array_scaled = np.zeros((len(predictions_scaled), scaler.n_features_in_))
    
    # Colocar as previsões (que são da Soma_Total) na posição correta da coluna alvo
    # É crucial que target_feature_index seja o índice CORRETO da Soma_Total nas features originais.
    dummy_array_scaled[:, target_feature_index] = predictions_scaled.flatten()
    
    # Desnormalizar o array completo
    predictions_denormalized = scaler.inverse_transform(dummy_array_scaled)[:, target_feature_index]
    
    # Desnormalizar os valores reais de y_test
    dummy_y_test_scaled = np.zeros((len(y_test), scaler.n_features_in_))
    dummy_y_test_scaled[:, target_feature_index] = y_test.flatten()
    y_test_denormalized = scaler.inverse_transform(dummy_y_test_scaled)[:, target_feature_index]

    mse = mean_squared_error(y_test_denormalized, predictions_denormalized)
    mae = mean_absolute_error(y_test_denormalized, predictions_denormalized)
    rmse = np.sqrt(mse)

    logging.info("Resultados da Avaliação do Modelo (desnormalizados):")
    logging.info(f"  MSE: {mse:.2f}")
    logging.info(f"  MAE: {mae:.2f}")
    logging.info(f"  RMSE: {rmse:.2f}")

    logging.info("\nPrimeiras 5 Previsões vs. Valores Reais:")
    for i in range(5):
        logging.info(f"  Real: {int(y_test_denormalized[i])}, Previsto: {int(predictions_denormalized[i])}")

def prever_proximo_sorteio(model, df_original, scaler, target_feature_index, features_used_by_scaler):
    """
    Faz a previsão para o próximo sorteio usando os últimos TIMESTEP dados.
    df_original: DataFrame original (não escalado, mas com todas as features)
    scaler: o scaler treinado
    target_feature_index: o índice da coluna alvo no scaler
    features_used_by_scaler: lista das colunas que o scaler usou
    """
    logging.info("🔮 Fazendo previsão para o próximo sorteio...")
    
    if len(df_original) < TIMESTEP:
        logging.warning(f"⚠️ Dados insuficientes para previsão. Necessário pelo menos {TIMESTEP} concursos.")
        return None

    # Pegar os últimos 'TIMESTEP' concursos do DataFrame original (já com as features corretas)
    last_timestep_data = df_original[features_used_by_scaler].tail(TIMESTEP)
    
    # Certificar-se de que os dados são numéricos e tratar NaNs antes de escalar
    last_timestep_data = last_timestep_data.apply(pd.to_numeric, errors='coerce')
    for col in last_timestep_data.columns:
        if last_timestep_data[col].isna().any():
            fill_value = last_timestep_data[col].mean() # Usar a média da própria janela ou do dataset completo se preferir
            last_timestep_data[col] = last_timestep_data[col].fillna(fill_value)
            logging.warning(f"⚠️ NaNs preenchidos na coluna '{col}' dos dados de previsão com a média ({fill_value:.2f}).")

    # Escalar os dados
    last_timestep_scaled = scaler.transform(last_timestep_data.values)
    
    # Reshape para o formato do LSTM (1, TIMESTEP, num_features)
    X_predict = last_timestep_scaled.reshape(1, TIMESTEP, last_timestep_scaled.shape[1])
    
    # Fazer a previsão
    prediction_scaled = model.predict(X_predict, verbose=0)
    
    # Desnormalizar a previsão
    dummy_array_scaled = np.zeros((1, scaler.n_features_in_))
    dummy_array_scaled[:, target_feature_index] = prediction_scaled.flatten()
    prediction_denormalized = scaler.inverse_transform(dummy_array_scaled)[:, target_feature_index][0]

    return prediction_denormalized

def main():
    logging.info("\n" + "="*70)
    logging.info("🧠 Etapa: Aprendizado Sequencial (Modelos LSTM)")
    logging.info("="*70 + "\n")

    # 1. Carregar dados
    df = carregar_dados()
    if df is None or df.empty:
        logging.error("❌ Não foi possível carregar os dados ou DataFrame vazio. Encerrando o aprendizado sequencial.")
        return

    # Definir a coluna alvo para a previsão (Soma_Total)
    target_column = 'Soma_Total'

    # Obter o índice da coluna alvo para desnormalização
    # Isso é importante porque o scaler opera em todas as features.
    # Precisamos saber qual índice corresponde à 'Soma_Total' no array de features.
    all_numeric_cols = [col for col in df.columns if is_numeric_dtype(df[col])]
    if target_column in all_numeric_cols:
        target_feature_index_for_lstm = all_numeric_cols.index(target_column)
    else:
        logging.error(f"❌ Coluna alvo '{target_column}' não é numérica ou não encontrada para determinar o índice.")
        return
    
    # 2. Preparar dados para LSTM
    # Retorna X_train, y_train, X_test, y_test, scaler, feature_cols
    prepared_data = preparar_dados_para_lstm(df, target_column=target_column)
    
    if prepared_data[0] is None: # Se X_train é None, algo deu errado na preparação
        logging.error("❌ Falha na preparação dos dados para o LSTM. Encerrando.")
        return

    X_train, y_train, X_test, y_test, scaler, features_used_by_scaler = prepared_data

    # 3. Construir ou carregar modelo LSTM
    model = None
    if os.path.exists(MODELO_LSTM_SALVO):
        try:
            loaded_model = load_model(MODELO_LSTM_SALVO)
            # Verificar se o input_shape do modelo carregado corresponde aos dados atuais
            expected_num_features = X_train.shape[2]
            if loaded_model.input_shape[2] == expected_num_features:
                model = loaded_model
                logging.info(f"✔️ Modelo LSTM carregado de: {MODELO_LSTM_SALVO}. Input shape ({loaded_model.input_shape[2]} features) corresponde aos dados atuais.")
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
        logging.info(f"\nPrevisão da Soma_Total para o próximo concurso (desnormalizada): {previsao_proximo:.2f}")
        logging.info(f"\nPrevisão da Soma_Total para o próximo concurso: {previsao_proximo:.2f}")
    else:
        logging.info("⚠️ Não foi possível gerar a previsão para o próximo sorteio.")

    logging.info("✅ Etapa de Aprendizado Sequencial (Modelos LSTM) concluída.")

if __name__ == "__main__":
    main()
