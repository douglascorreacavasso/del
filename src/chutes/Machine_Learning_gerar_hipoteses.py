import os
import logging
import pandas as pd
import numpy as np
import joblib
from itertools import combinations
from tensorflow import keras # Importar keras para carregar o modelo LSTM
from sklearn.preprocessing import MinMaxScaler # Para carregar o scaler

# --- Configurações e Paths ---
PASTA_MODELOS = "modelos" # Para RF e GB
MODELO_RF = os.path.join(PASTA_MODELOS, "RandomForest.pkl")
MODELO_GB = os.path.join(PASTA_MODELOS, "GradientBoosting.pkl")

PASTA_MODELOS_SEQUENCIAIS = "modelos_sequenciais" # Para LSTM e Scaler
MODELO_LSTM = os.path.join(PASTA_MODELOS_SEQUENCIAIS, "lstm_model.keras")
SCALER_LSTM = os.path.join(PASTA_MODELOS_SEQUENCIAIS, "scaler_lstm.pkl")
FEATURE_COLS_LSTM = os.path.join(PASTA_MODELOS_SEQUENCIAIS, "feature_cols_lstm.pkl") # Colunas usadas pelo scaler

PASTA_SAIDA = "hipoteses"
ARQUIVO_EXCEL = os.path.join(PASTA_SAIDA, "hipotese_jogos.xlsx")
ARQUIVO_TXT = os.path.join(PASTA_SAIDA, "hipotese_jogos.txt")

# Constantes do LSTM (devem ser as mesmas usadas em aprendizado_sequencial.py)
TIMESTEPS_LSTM = 10 
TARGET_FEATURE_LSTM = "Soma_Total" 

# Configuração de Logging
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")


def carregar_modelos():
    """Carrega os modelos RandomForest e GradientBoosting treinados."""
    rf, gb = None, None
    if not os.path.exists(MODELO_RF) or not os.path.exists(MODELO_GB):
        logging.warning("⚠️ Modelos RF/GB não encontrados. Execute a etapa 4 antes.")
    else:
        try:
            rf = joblib.load(MODELO_RF)
            gb = joblib.load(MODELO_GB)
            logging.info("✔️ Modelos RF e GB carregados com sucesso.")
        except Exception as e:
            logging.error(f"❌ Erro ao carregar modelos RF/GB: {e}")
    return rf, gb

def carregar_modelo_lstm_e_scaler():
    """
    Carrega o modelo LSTM, o scaler e as colunas de features usadas no scaler.
    """
    model_lstm, scaler_lstm, feature_cols = None, None, None
    
    if not os.path.exists(MODELO_LSTM) or not os.path.exists(SCALER_LSTM) or not os.path.exists(FEATURE_COLS_LSTM):
        logging.warning("⚠️ Modelo LSTM, scaler ou lista de features não encontrados. Execute 'aprendizado_sequencial.py' antes.")
    else:
        try:
            model_lstm = keras.models.load_model(MODELO_LSTM)
            scaler_lstm = joblib.load(SCALER_LSTM)
            feature_cols = joblib.load(FEATURE_COLS_LSTM)
            logging.info("✔️ Modelo LSTM, scaler e colunas de features carregados com sucesso.")
        except Exception as e:
            logging.error(f"❌ Erro ao carregar modelo LSTM, scaler ou colunas de features: {e}")
            
    return model_lstm, scaler_lstm, feature_cols

def gerar_possiveis_jogos(numeros_disponiveis=60, tamanho_jogo=6, max_amostras=10000):
    """
    Gera uma lista de jogos aleatórios ou baseados em combinações.
    Para otimização, limita o número de amostras.
    """
    logging.info(f"🎲 Gerando até {max_amostras} jogos possíveis...")
    todos_numeros = list(range(1, numeros_disponiveis + 1))
    
    if max_amostras >= 50063860: # Se pedir mais que o total de combinações, gere todas
        jogos_gerados = [list(c) for c in combinations(todos_numeros, tamanho_jogo)]
        logging.info(f"✔️ Geradas todas as {len(jogos_gerados)} combinações possíveis.")
    else:
        jogos_gerados = []
        import random
        for _ in range(max_amostras):
            jogos_gerados.append(sorted(random.sample(todos_numeros, tamanho_jogo)))
        jogos_gerados = list(set(tuple(jogo) for jogo in jogos_gerados)) # Remove duplicatas
        jogos_gerados = [list(jogo) for jogo in jogos_gerados]
        logging.info(f"✔️ Geradas {len(jogos_gerados)} amostras aleatórias de jogos.")
    
    return jogos_gerados


def preparar_dados_para_lstm_predicao(df_historico, scaler, feature_columns_for_scaler, timesteps):
    """
    Prepara os últimos 'timesteps' do histórico para a previsão do LSTM.
    Assume que df_historico é um DataFrame já com as features necessárias.
    Inclui tratamento robusto de tipos e NaNs, consistente com o treinamento do LSTM.
    """
    if df_historico is None or df_historico.empty:
        logging.error("❌ DataFrame histórico vazio ou inválido para preparação LSTM.")
        return None

    # Seleciona e ordena as colunas de acordo com as usadas para treinar o scaler
    # Garante que o DataFrame final tenha apenas as colunas usadas pelo scaler e na ordem correta
    # Usar .copy() para evitar SettingWithCopyWarning
    data_for_scaling = df_historico[feature_columns_for_scaler].tail(timesteps).copy() 
    
    if len(data_for_scaling) < timesteps:
        logging.warning(f"⚠️ Histórico insuficiente ({len(data_for_scaling)} registros) para predição LSTM (requer {timesteps}).")
        return None

    # NOVO: Garantir que a janela de previsão seja numérica, como no treinamento
    for col in data_for_scaling.columns:
        if data_for_scaling[col].dtype == 'object':
            logging.debug(f"Convertendo coluna categórica/object '{col}' para numérica (Label Encoding) para predição LSTM.")
            data_for_scaling[col] = data_for_scaling[col].astype('category').cat.codes
            data_for_scaling[col] = data_for_scaling[col].replace(-1, np.nan) # Trata -1 de categorias ausentes
        elif data_for_scaling[col].dtype == 'bool':
            logging.debug(f"Convertendo coluna booleana '{col}' para numérica (0/1) para predição LSTM.")
            data_for_scaling[col] = data_for_scaling[col].astype(int)
        
        # Após tentar converter categóricas/booleanas, garantir que tudo seja numérico
        if not pd.api.types.is_numeric_dtype(data_for_scaling[col]):
            logging.warning(f"⚠️ Coluna '{col}' na janela de previsão contém valores não numéricos. Coercing para numérico com NaN para LSTM.")
            data_for_scaling[col] = pd.to_numeric(data_for_scaling[col], errors='coerce')


    # Preencher NaNs com a média da coluna (ou 0 se a coluna for toda NaN)
    for col in data_for_scaling.columns:
        if data_for_scaling[col].isnull().any():
            mean_val = data_for_scaling[col].mean()
            if np.isnan(mean_val):
                data_for_scaling[col] = data_for_scaling[col].fillna(0)
                logging.warning(f"⚠️ Coluna '{col}' na janela de previsão estava completamente NaN. Preenchida com 0.")
            else:
                data_for_scaling[col] = data_for_scaling[col].fillna(mean_val)
                logging.warning(f"⚠️ NaNs preenchidos na feature '{col}' com a média para predição LSTM.")

    # **NOVO: Verificação final de NaNs antes da normalização**
    if data_for_scaling.isnull().any().any():
        logging.error("❌ ERRO GRAVE: NaNs ainda presentes no DataFrame 'data_for_scaling' ANTES da normalização para predição LSTM.")
        logging.warning("⚠️ Tentando preencher todos os NaNs restantes com 0 como medida de contingência final para predição LSTM.")
        data_for_scaling = data_for_scaling.fillna(0)


    # Normaliza os dados
    scaled_data = scaler.transform(data_for_scaling)

    # Reshape para o formato esperado pelo LSTM: (1, timesteps, num_features)
    # O '1' é porque estamos prevendo uma única próxima instância
    X_pred = scaled_data.reshape(1, timesteps, len(feature_columns_for_scaler))
    
    logging.info(f"✔️ Dados para predição LSTM preparados. Shape: {X_pred.shape}")
    return X_pred

def fazer_predicao_lstm(model_lstm, data_for_prediction, scaler, feature_columns_for_scaler):
    """
    Realiza a predição com o modelo LSTM e desnormaliza o resultado.
    Retorna a previsão desnormalizada da feature alvo.
    """
    if model_lstm is None or data_for_prediction is None or scaler is None or not feature_columns_for_scaler:
        logging.error("❌ Componentes do LSTM insuficientes para fazer a predição.")
        return None

    logging.info("🔮 Realizando predição com o modelo LSTM...")
    
    # Fazer a predição
    predicted_scaled_value = model_lstm.predict(data_for_prediction, verbose=0)[0][0] # verbose=0 para não imprimir a barra de progresso

    # Para desnormalizar APENAS a feature alvo (Soma_Total), precisamos de um array
    # com o mesmo número de features que o scaler_lstm foi treinado, preenchendo
    # as outras com valores arbitrários (0 ou média) e substituindo a posição da target_feature
    # com o valor predito.
    
    # Crie um array de zeros com o número correto de features
    dummy_row = np.zeros(len(feature_columns_for_scaler))
    
    # Encontre o índice da feature alvo na lista de colunas
    try:
        target_idx = feature_columns_for_scaler.index(TARGET_FEATURE_LSTM)
    except ValueError:
        logging.error(f"❌ Feature alvo '{TARGET_FEATURE_LSTM}' não encontrada em feature_columns_for_scaler. Não é possível desnormalizar corretamente.")
        return None

    # Coloque o valor predito (escalado) na posição correta
    dummy_row[target_idx] = predicted_scaled_value
    
    # Reshape para (1, num_features) para o inverse_transform
    dummy_row = dummy_row.reshape(1, -1)
    
    # Desnormalizar
    desnormalized_data = scaler.inverse_transform(dummy_row)
    
    # Pegar o valor desnormalizado da feature alvo
    predicted_desnormalized_value = desnormalized_data[0, target_idx]
    
    logging.info(f"✔️ Predição LSTM (Soma_Total) desnormalizada: {predicted_desnormalized_value:.2f}")
    return predicted_desnormalized_value


def pontuar_jogos(jogos, modelos, df_ref_features, df_historico_completo, lstm_components):
    """
    Pontua cada jogo usando os modelos de ML e agora também a predição LSTM.
    """
    rf_model, gb_model = modelos
    model_lstm, scaler_lstm, feature_cols_lstm = lstm_components

    resultados = []
    
    logging.info("📊 Pontuando jogos com modelos de ML...")

    # --- Previsão LSTM (feita apenas uma vez para o próximo concurso) ---
    predicao_lstm_soma_total = None
    if model_lstm and scaler_lstm and feature_cols_lstm and not df_historico_completo.empty:
        X_lstm_pred = preparar_dados_para_lstm_predicao(df_historico_completo, scaler_lstm, feature_cols_lstm, TIMESTEPS_LSTM)
        if X_lstm_pred is not None:
            predicao_lstm_soma_total = fazer_predicao_lstm(model_lstm, X_lstm_pred, scaler_lstm, feature_cols_lstm)
            if predicao_lstm_soma_total is not None:
                logging.info(f"Predição da Soma_Total para o próximo concurso via LSTM: {predicao_lstm_soma_total:.2f}")
            else:
                logging.warning("Não foi possível obter a previsão da Soma_Total via LSTM.")
        else:
             logging.warning("Não foi possível preparar dados para predição LSTM.")
    else:
        logging.warning("Componentes LSTM incompletos ou histórico vazio. Predição LSTM não será utilizada.")


    # Itere sobre cada jogo gerado para criar features e pontuar
    for i, jogo in enumerate(jogos): # Adicionado 'i' para contar o progresso
        # Log de progresso a cada 1000 jogos
        if (i + 1) % 1000 == 0:
            logging.info(f"Processando jogo {i + 1}/{len(jogos)}...")

        # Crie um dicionário para as features do jogo atual.
        current_game_features = {}
        
        # Obtenha o último registro do histórico para features contextuais
        # [ORDEM-FIX] usa o concurso de MAIOR numero, nao a ultima linha fisica
        # (o arquivo pode estar desordenado; ordena defensivamente)
        if not df_historico_completo.empty:
            _cc = next((c for c in df_historico_completo.columns if str(c).lower() == "concurso"), None)
            if _cc is not None:
                _idx_max = pd.to_numeric(df_historico_completo[_cc], errors="coerce").idxmax()
                last_historic_row = df_historico_completo.loc[_idx_max]
            else:
                last_historic_row = df_historico_completo.iloc[-1]
        else:
            last_historic_row = pd.Series()

        # Preencha as features para o jogo hipotético
        for col in df_ref_features.columns: # df_ref_features contém as colunas que RF/GB esperam
            if col == 'Soma_Total':
                current_game_features[col] = sum(jogo)
            elif col == 'Qtd_Pares':
                current_game_features[col] = sum(1 for n in jogo if n % 2 == 0)
            elif col == 'Qtd_Impares':
                current_game_features[col] = sum(1 for n in jogo if n % 2 != 0)
            elif col == 'Media':
                current_game_features[col] = round(sum(jogo)/len(jogo), 2)
            # Para outras features, use o valor do último registro histórico
            elif col in last_historic_row:
                val = last_historic_row[col]
                # Aplicar a mesma lógica de coerção de tipo aqui para valores individuais
                if pd.api.types.is_object_dtype(val):
                    val = pd.to_numeric(val, errors='coerce')
                    if np.isnan(val):
                        val = 0 # Fallback para 0 se a coerção falhar
                elif pd.api.types.is_bool_dtype(val):
                    val = int(val)
                current_game_features[col] = val
            else:
                # Fallback para a média da coluna de referência se não houver histórico ou coluna
                if col in df_ref_features.columns:
                    current_game_features[col] = df_ref_features[col].mean()
                else:
                    current_game_features[col] = 0 # Último recurso se a coluna não existe nem no ref_features


        # Converta para DataFrame na ordem correta
        # Garante que as colunas do df_ref_features estejam presentes e na ordem correta
        features_df_single_game = pd.DataFrame([current_game_features])[df_ref_features.columns]

        # Aplicar o mesmo tratamento de NaNs e tipos para features_df_single_game
        for col in features_df_single_game.columns:
            if features_df_single_game[col].dtype == 'object':
                features_df_single_game[col] = features_df_single_game[col].astype('category').cat.codes
                features_df_single_game[col] = features_df_single_game[col].replace(-1, np.nan)
            elif features_df_single_game[col].dtype == 'bool':
                features_df_single_game[col] = features_df_single_game[col].astype(int)
            
            if not pd.api.types.is_numeric_dtype(features_df_single_game[col]):
                logging.warning(f"⚠️ Coluna '{col}' em features_df_single_game contém valores não numéricos. Coercing para numérico com NaN.")
                features_df_single_game[col] = pd.to_numeric(features_df_single_game[col], errors='coerce')

        # Preencher NaNs com a média da coluna (ou 0 se a coluna for toda NaN)
        for col in features_df_single_game.columns:
            if features_df_single_game[col].isnull().any():
                mean_val = features_df_single_game[col].mean()
                if np.isnan(mean_val):
                    features_df_single_game[col] = features_df_single_game[col].fillna(0)
                    logging.warning(f"⚠️ Coluna '{col}' em features_df_single_game estava completamente NaN. Preenchida com 0.")
                else:
                    features_df_single_game[col] = features_df_single_game[col].fillna(mean_val)
                    logging.warning(f"⚠️ NaNs preenchidos na feature '{col}' em features_df_single_game com a média.")

        score_rf, score_gb = 0, 0
        if rf_model:
            try:
                # Certifique-se de que as colunas de entrada para RF/GB sejam as mesmas usadas no treinamento
                score_rf = rf_model.predict_proba(features_df_single_game)[0][1] # Probabilidade da classe positiva (1)
            except Exception as e:
                logging.error(f"❌ Erro ao prever com Random Forest para jogo {jogo}: {e}")
                score_rf = 0 # Define score como 0 em caso de erro

        if gb_model:
            try:
                score_gb = gb_model.predict_proba(features_df_single_game)[0][1] # Probabilidade da classe positiva (1)
            except Exception as e:
                logging.error(f"❌ Erro ao prever com Gradient Boosting para jogo {jogo}: {e}")
                score_gb = 0 # Define score como 0 em caso de erro


        # Combine os scores (exemplo: média ponderada, ou apenas a média)
        score_combinado = (score_rf + score_gb) / 2.0
        
        # --- Incorporação da Predição LSTM ---
        if predicao_lstm_soma_total is not None:
            soma_jogo_atual = sum(jogo)
            diferenca_soma = abs(soma_jogo_atual - predicao_lstm_soma_total)
            
            # Use a amplitude da Soma_Total do df_historico_completo para normalizar a diferença
            soma_total_min = df_historico_completo['Soma_Total'].min()
            soma_total_max = df_historico_completo['Soma_Total'].max()
            max_diferenca_esperada = soma_total_max - soma_total_min
            
            if max_diferenca_esperada > 0:
                bonus_lstm = (1 - (diferenca_soma / max_diferenca_esperada)) * 0.2 # Bônus máximo de 0.2 (20%)
                bonus_lstm = max(0, bonus_lstm) # Garante que o bônus não seja negativo
                score_combinado += bonus_lstm
                logging.debug(f"Jogo: {jogo}, Soma: {soma_jogo_atual}, Predição LSTM: {predicao_lstm_soma_total:.2f}, Diferença: {diferenca_soma:.2f}, Bônus LSTM: {bonus_lstm:.4f}")
            else:
                logging.warning("Não foi possível calcular o bônus LSTM devido à baixa variação da Soma_Total nos dados de referência.")
        
        resultados.append({"Jogo": jogo, "Score": score_combinado})

    df_resultados = pd.DataFrame(resultados)
    return df_resultados.sort_values(by="Score", ascending=False)


def salvar_hipoteses(df_top):
    """Salva as top hipóteses em arquivos Excel e TXT."""
    os.makedirs(PASTA_SAIDA, exist_ok=True) # Garante que a pasta exista

    # Converter a lista de números em string para salvar no Excel/TXT
    df_top_display = df_top.copy()
    df_top_display["Jogo"] = df_top_display["Jogo"].apply(lambda x: ", ".join(map(str, x)))

    # Salvar Excel
    df_top_display.to_excel(ARQUIVO_EXCEL, index=False)
    logging.info(f"✔️ Hipóteses salvas em Excel: {ARQUIVO_EXCEL}")

    # Salvar TXT
    with open(ARQUIVO_TXT, "w") as f:
        for idx, row in df_top_display.iterrows():
            f.write(f"Jogo {idx+1}: {row['Jogo']} | Score: {row['Score']:.4f}\n") # Corrigido para \n
    logging.info(f"✔️ Hipóteses salvas em TXT: {ARQUIVO_TXT}")


def main():
    logging.info("\n" + "="*50 + "\n🎯 Etapa 5: Gerar Hipóteses Preditivas\n" + "="*50)

    # Carregar modelos treinados (RF/GB)
    rf, gb = carregar_modelos()
    # Não retornar se os modelos RF/GB não carregarem, pois podemos continuar com o LSTM.

    # Carregar o modelo LSTM, scaler e colunas de features
    model_lstm, scaler_lstm, feature_cols_lstm = carregar_modelo_lstm_e_scaler()

    # Carregar dataset referência (para estrutura de features e histórico para LSTM)
    ARQUIVO_DADOS_FINAIS = os.path.join("dados_processados", "dados_final.pkl")
    if not os.path.exists(ARQUIVO_DADOS_FINAIS):
        logging.error(f"❌ Arquivo de dados final não encontrado em {ARQUIVO_DADOS_FINAIS}. Execute as etapas de pré-processamento.")
        return
    df_ref_completo = pd.read_pickle(ARQUIVO_DADOS_FINAIS)
    
    # Preparar df_ref_features para RF/GB (excluir Resultado e Alvo)
    # Selecione apenas colunas numéricas que seriam usadas como features.
    # É CRÍTICO que df_ref_features tenha as mesmas colunas (e na mesma ordem) que foram usadas para treinar RF/GB.
    # Se 'Regime_Acumulado' ou 'Alta_Entropia' são features para RF/GB, elas devem estar aqui.
    df_ref_features = df_ref_completo.drop(columns=["Resultado", "Alvo", "Concurso", "N1", "N2", "N3", "N4", "N5", "N6", "Data"], errors="ignore").select_dtypes(include=np.number)

    # **NOVO: Garantir que df_ref_features também esteja limpo de NaNs e tipos incorretos**
    # Isso é importante para a seção `pontuar_jogos` ao pegar a média de colunas.
    for col in df_ref_features.columns:
        if df_ref_features[col].dtype == 'object':
            df_ref_features[col] = df_ref_features[col].astype('category').cat.codes
            df_ref_features[col] = df_ref_features[col].replace(-1, np.nan)
        elif df_ref_features[col].dtype == 'bool':
            df_ref_features[col] = df_ref_features[col].astype(int)
        
        if not pd.api.types.is_numeric_dtype(df_ref_features[col]):
            df_ref_features[col] = pd.to_numeric(df_ref_features[col], errors='coerce')
    
    df_ref_features = df_ref_features.fillna(df_ref_features.mean(numeric_only=True)) # Preenche NaNs com a média das colunas numéricas
    df_ref_features = df_ref_features.fillna(0) # Último recurso para qualquer NaN remanescente (ex: coluna toda NaN)


    # Gerar jogos simulados
    jogos = gerar_possiveis_jogos()

    # Pontuar jogos com os modelos e a previsão LSTM
    # Passando df_ref_completo como argumento
    df_resultados = pontuar_jogos(jogos, (rf, gb), df_ref_features, df_ref_completo, 
                                  (model_lstm, scaler_lstm, feature_cols_lstm))

    # Selecionar as top N hipóteses (ex: 100 melhores)
    NUM_TOP_HIPOTESES = 100 
    df_top_hipoteses = df_resultados.head(NUM_TOP_HIPOTESES)
    logging.info(f"✨ Geradas e selecionadas as top {NUM_TOP_HIPOTESES} hipóteses.")

    # Salvar hipóteses
    salvar_hipoteses(df_top_hipoteses)

    logging.info("✅ Etapa de Geração de Hipóteses Preditivas concluída!")


if __name__ == "__main__":
    main()

