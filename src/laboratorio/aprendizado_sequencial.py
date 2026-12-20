# aprendizado_sequencial.py

import os
import logging
import pandas as pd
import numpy as np
import joblib
from sklearn.preprocessing import MinMaxScaler
from tensorflow import keras
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import LSTM, Dense, Dropout
from tensorflow.keras.callbacks import EarlyStopping, ModelCheckpoint

# --- Constantes ---
ARQUIVO_DADOS_FINAIS = os.path.join("dados_processados", "dados_final.pkl")
PASTA_MODELOS_SEQUENCIAIS = "modelos_sequenciais"
MODELO_LSTM = os.path.join(PASTA_MODELOS_SEQUENCIAIS, "lstm_model.keras")
SCALER_LSTM = os.path.join(PASTA_MODELOS_SEQUENCIAIS, "scaler_lstm.pkl")

TIMESTEPS = 10  # Número de concursos anteriores que o LSTM usará para prever o próximo.
                # Ajuste conforme seus experimentos.
TARGET_FEATURE_NAME = "Soma_Total"  # A feature que seu LSTM tentará prever (ex: soma dos números).
                                   # Certifique-se que seja a mesma usada em gerar_hipoteses.py.

# Configurações de logging
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

def carregar_dados_pre_processados(arquivo_dados):
    """
    Carrega o DataFrame de dados pré-processados.
    """
    if not os.path.exists(arquivo_dados):
        logging.error(f"❌ Arquivo de dados não encontrado em {arquivo_dados}. Execute a etapa de pré-processamento.")
        return None
    try:
        df = pd.read_pickle(arquivo_dados)
        logging.info(f"✔️ Dados carregados com sucesso de: {arquivo_dados}")
        return df
    except Exception as e:
        logging.error(f"❌ Erro ao carregar dados: {e}")
        return None

def preparar_dados_sequenciais(df, target_feature, timesteps):
    """
    Prepara os dados para o modelo LSTM, criando sequências (janelas deslizantes)
    e normalizando as features.

    Args:
        df (pd.DataFrame): DataFrame com dados históricos e features.
        target_feature (str): Nome da feature alvo a ser prevista.
        timesteps (int): Número de passos de tempo para cada sequência de entrada.

    Returns:
        tuple: (X_scaled_reshaped, y_scaled, scaler, feature_columns_for_scaler)
            X_scaled_reshaped (np.array): Features para LSTM (amostras, timesteps, features).
            y_scaled (np.array): Valores alvo normalizados.
            scaler (MinMaxScaler): O scaler ajustado nos dados.
            feature_columns_for_scaler (list): Colunas usadas para o scaler.
    """
    logging.info("⚙️ Preparando dados para o modelo sequencial...")

    # Excluir colunas não usadas como features no LSTM
    excluded_cols = ['Concurso', 'Resultado', 'Alvo', 'N1', 'N2', 'N3', 'N4', 'N5', 'N6']
    features_df = df.drop(columns=excluded_cols, errors='ignore').select_dtypes(include=np.number).fillna(0)

    # Verifica se a feature alvo está presente
    if target_feature not in features_df.columns:
        logging.error(f"❌ A feature alvo '{target_feature}' não foi encontrada nas features do DataFrame.")
        return None, None, None, None

    # Normalização das features
    scaler = MinMaxScaler(feature_range=(0, 1))
    scaled_data = scaler.fit_transform(features_df)
    logging.info(f"✔️ Dados normalizados. Shape: {scaled_data.shape}")

    # Salva os nomes das colunas usadas
    feature_columns_for_scaler = features_df.columns.tolist()

    # Criar sequências (X) e alvo (y)
    X, y = [], []
    target_idx = feature_columns_for_scaler.index(target_feature)

    for i in range(len(scaled_data) - timesteps):
        X.append(scaled_data[i:(i + timesteps), :])
        y.append(scaled_data[i + timesteps, target_idx])

    X, y = np.array(X), np.array(y)

    logging.info(f"✔️ Sequências criadas. X shape: {X.shape}, y shape: {y.shape}")
    return X, y, scaler, feature_columns_for_scaler

def construir_modelo_lstm(input_shape):
    """
    Constrói e compila o modelo LSTM.

    Args:
        input_shape (tuple): Forma da entrada (timesteps, num_features).
    """
    logging.info(f"🏗️ Construindo modelo LSTM com input_shape: {input_shape}...")
    model = Sequential()
    model.add(LSTM(units=50, return_sequences=True, input_shape=input_shape))
    model.add(Dropout(0.2))
    model.add(LSTM(units=50))
    model.add(Dropout(0.2))
    model.add(Dense(units=1))  # Saída única para a feature alvo

    model.compile(optimizer='adam', loss='mean_squared_error')
    model.summary()
    logging.info("✔️ Modelo LSTM construído e compilado.")
    return model

def treinar_modelo_lstm(model, X_train, y_train, epochs=100, batch_size=32):
    """
    Treina o modelo LSTM e salva o melhor modelo.
    """
    logging.info("🚀 Iniciando treinamento do modelo LSTM...")
    os.makedirs(PASTA_MODELOS_SEQUENCIAIS, exist_ok=True)  # Garante que a pasta exista

    early_stopping = EarlyStopping(monitor='val_loss', patience=10, restore_best_weights=True)
    model_checkpoint = ModelCheckpoint(MODELO_LSTM, save_best_only=True, monitor='val_loss', mode='min')

    history = model.fit(
        X_train, y_train,
        epochs=epochs,
        batch_size=batch_size,
        validation_split=0.2,
        callbacks=[early_stopping, model_checkpoint],
        verbose=1
    )

    logging.info("✅ Treinamento do modelo LSTM concluído.")
    return history

def main():
    logging.info("\n" + "="*50 + "\n🔁 Etapa: Aprendizado Sequencial com Feedback\n" + "="*50)

    # 1. Carregar dados pré-processados
    df = carregar_dados_pre_processados(ARQUIVO_DADOS_FINAIS)
    if df is None:
        return

    # 2. Preparar dados para LSTM (sequências e normalização)
    X, y, scaler, feature_columns_for_scaler = preparar_dados_sequenciais(df, TARGET_FEATURE_NAME, TIMESTEPS)
    if X is None:
        return

    # Salvar scaler e colunas para uso futuro
    try:
        joblib.dump(scaler, SCALER_LSTM)
        logging.info(f"✔️ Scaler LSTM salvo em: {SCALER_LSTM}")
        joblib.dump(feature_columns_for_scaler, os.path.join(PASTA_MODELOS_SEQUENCIAIS, "feature_cols_lstm.pkl"))
        logging.info(f"✔️ Colunas de features para o scaler LSTM salvas em: {os.path.join(PASTA_MODELOS_SEQUENCIAIS, 'feature_cols_lstm.pkl')}")
    except Exception as e:
        logging.error(f"❌ Erro ao salvar o scaler LSTM: {e}")
        return

    # 3. Construir modelo LSTM
    model = construir_modelo_lstm((X.shape[1], X.shape[2]))

    # 4. Treinar o modelo
    treinar_modelo_lstm(model, X, y)

    logging.info("✅ Etapa de Aprendizado Sequencial concluída!")

if __name__ == "__main__":
    main()
