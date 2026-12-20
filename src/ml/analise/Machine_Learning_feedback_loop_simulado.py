# Machine_Learning_feedback_loop_simulado.py

import pandas as pd
import numpy as np
import os
import logging
import joblib # Para carregar e salvar modelos
from tensorflow.keras.models import load_model # Para carregar o modelo LSTM
from sklearn.preprocessing import MinMaxScaler
from sklearn.metrics import accuracy_score, classification_report, mean_squared_error
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder

# --- Configurações de Logging ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")

# --- Paths ---
ARQUIVO_DADOS_PROCESSADOS = os.path.join("dados_processados", "dados_final.pkl")
PASTA_MODELOS_TREINADOS = "modelos_treinados" # Onde o meta-modelo é salvo
PASTA_MODELOS_BASE = "modelos" # Onde RF e GB são salvos
PASTA_MODELOS_SEQUENCIAIS = "modelos_sequenciais" # Onde LSTM e scaler são salvos

# Caminhos específicos dos modelos e pré-processadores
MODELO_RF_PATH = os.path.join(PASTA_MODELOS_BASE, "RandomForest.pkl")
MODELO_GB_PATH = os.path.join(PASTA_MODELOS_BASE, "GradientBoosting.pkl")
MODELO_LSTM_PATH = os.path.join(PASTA_MODELOS_SEQUENCIAIS, "lstm_model.keras")
SCALER_LSTM_PATH = os.path.join(PASTA_MODELOS_SEQUENCIAIS, "scaler_lstm.pkl")
FEATURE_COLS_LSTM_PATH = os.path.join(PASTA_MODELOS_SEQUENCIAIS, "feature_cols_lstm.pkl")
META_MODELO_PATH = os.path.join(PASTA_MODELOS_TREINADOS, "meta_modelo_selecao.pkl")
# O pré-processador do meta-modelo (se existir)
META_PREPROCESSADOR_PATH = os.path.join(PASTA_MODELOS_TREINADOS, "meta_pre_processador.pkl")


PASTA_RESULTADOS_SIMULACAO = "simulacao_feedback_results"
os.makedirs(PASTA_RESULTADOS_SIMULACAO, exist_ok=True)
ARQUIVO_RESULTADOS_SIMULACAO = os.path.join(PASTA_RESULTADOS_SIMULACAO, "simulacao_feedback_loop.xlsx")

# --- Constantes do LSTM (devem ser as mesmas usadas em aprendizado_sequencial.py) ---
TIMESTEP_LSTM = 10 # Quantos sorteios anteriores para prever o próximo

# --- Funções de Carregamento ---

def carregar_dados():
    """Carrega o DataFrame de dados processados."""
    if not os.path.exists(ARQUIVO_DADOS_PROCESSADOS):
        logging.error(f"❌ Arquivo de dados processados não encontrado: {ARQUIVO_DADOS_PROCESSADOS}")
        return None
    df = pd.read_pickle(ARQUIVO_DADOS_PROCESSADOS)
    logging.info(f"✔️ Dados processados carregados: {df.shape[0]} linhas, {df.shape[1]} colunas.")
    
    # Garantir que 'Resultado' seja uma lista de inteiros para uso posterior
    if 'Resultado' in df.columns and not df['Resultado'].apply(lambda x: isinstance(x, list)).all():
        logging.info("Transformando coluna 'Resultado' em lista de inteiros.")
        df['Resultado'] = df[['N1', 'N2', 'N3', 'N4', 'N5', 'N6']].values.tolist()
    
    # Ordenar por concurso para garantir a ordem temporal
    if 'Concurso' in df.columns:
        df = df.sort_values(by='Concurso').reset_index(drop=True)
    else:
        logging.warning("⚠️ Coluna 'Concurso' não encontrada. A simulação pode não ser temporalmente correta.")

    return df

def carregar_modelo(path, model_type="joblib"):
    """Função auxiliar para carregar modelos."""
    if not os.path.exists(path):
        logging.warning(f"⚠️ Modelo não encontrado em: {path}. Retornando None.")
        return None
    try:
        if model_type == "keras":
            model = load_model(path)
        else:
            model = joblib.load(path)
        logging.info(f"✔️ Modelo carregado de: {path}")
        return model
    except Exception as e:
        logging.error(f"❌ Erro ao carregar modelo de {path}: {e}")
        return None

def carregar_todos_os_modelos():
    """Carrega todos os modelos necessários para a simulação."""
    logging.info("⏳ Carregando todos os modelos base e meta-modelo...")
    models = {
        'rf': carregar_modelo(MODELO_RF_PATH),
        'gb': carregar_modelo(MODELO_GB_PATH),
        'lstm': carregar_modelo(MODELO_LSTM_PATH, model_type="keras"),
        'scaler_lstm': carregar_modelo(SCALER_LSTM_PATH),
        'feature_cols_lstm': carregar_modelo(FEATURE_COLS_LSTM_PATH),
        'meta_model_pipeline': carregar_modelo(META_MODELO_PATH),
        'meta_preprocessor': carregar_modelo(META_PREPROCESSADOR_PATH) # Carrega o pré-processador do meta-modelo
    }
    # Verifica se todos os modelos essenciais foram carregados
    if any(models[key] is None for key in ['rf', 'gb', 'lstm', 'scaler_lstm', 'meta_model_pipeline', 'meta_preprocessor']):
        logging.error("❌ Um ou mais modelos essenciais não foram carregados. Verifique os logs acima.")
        return None
    return models

# --- Funções de Preparação de Dados para Predição ---

def preparar_features_para_classificacao(df_historico_treino, df_concurso_atual):
    """
    Prepara as features para os modelos de classificação (RF, GB).
    Assume que o 'Alvo' está no df_historico_treino para treinamento, mas não no df_concurso_atual.
    """
    # Colunas a serem ignoradas (resultados e identificadores)
    cols_to_ignore = ["Resultado", "Alvo", "Concurso", "N1", "N2", "N3", "N4", "N5", "N6", "Data"]
    
    # Seleciona apenas colunas numéricas que seriam usadas como features.
    # Garante que as colunas de treino e do concurso atual são as mesmas.
    train_features = df_historico_treino.drop(columns=cols_to_ignore, errors="ignore").select_dtypes(include=np.number).columns
    current_features = df_concurso_atual.drop(columns=cols_to_ignore, errors="ignore").select_dtypes(include=np.number).columns

    # Garante que as features do concurso atual correspondem às de treino
    common_features = list(set(train_features) & set(current_features))
    
    X_train = df_historico_treino[common_features]
    y_train = df_historico_treino['Alvo'] if 'Alvo' in df_historico_treino.columns else None # Alvo para treinamento
    
    X_predict = df_concurso_atual[common_features]

    # Preencher NaNs com a média das colunas de treino para as features de previsão
    for col in common_features:
        if X_train[col].isnull().any():
            mean_val = X_train[col].mean()
            X_train[col].fillna(mean_val, inplace=True)
            X_predict[col].fillna(mean_val, inplace=True) # Aplica a mesma média para o dado de previsão
        elif X_predict[col].isnull().any(): # Se só o dado de previsão tem NaN
             X_predict[col].fillna(X_train[col].mean(), inplace=True) # Preenche com a média do treino

    return X_train, y_train, X_predict


def preparar_features_para_lstm(df_historico_treino, df_concurso_atual, scaler, feature_cols_lstm):
    """
    Prepara os dados para o modelo LSTM, usando o scaler e as feature_cols_lstm.
    Retorna X para previsão do próximo sorteio.
    """
    if scaler is None or feature_cols_lstm is None:
        logging.error("❌ Scaler ou lista de features LSTM não carregados.")
        return None, None # Retorna None para X_predict_lstm também

    # Seleciona as colunas usadas pelo scaler e LSTM
    df_lstm_features_train = df_historico_treino[feature_cols_lstm].copy()

    # Preencher NaNs antes de escalar (usando média da janela de treino)
    for col in feature_cols_lstm:
        if df_lstm_features_train[col].isnull().any():
            df_lstm_features_train[col].fillna(df_lstm_features_train[col].mean(), inplace=True)

    # Escala os dados de treino para ajustar o scaler se necessário (não retreina o scaler aqui)
    scaled_data_train = scaler.transform(df_lstm_features_train)

    # Pega os últimos TIMESTEP_LSTM concursos para prever o próximo
    X_predict_lstm_sequence = []
    if len(scaled_data_train) >= TIMESTEP_LSTM:
        X_predict_lstm_sequence.append(scaled_data_train[-TIMESTEP_LSTM:])
    else:
        logging.warning(f"⚠️ Dados insuficientes para LSTM (precisa de {TIMESTEP_LSTM} concursos).")
        return None, None
    
    return np.array(X_predict_lstm_sequence), df_lstm_features_train.columns.tolist()


def preparar_features_para_meta_modelo(df_concurso_atual_row, meta_preprocessor):
    """
    Prepara as features de contexto para o meta-modelo, para ele decidir qual modelo usar.
    Recebe uma Series (linha de um concurso) e a converte para o DataFrame esperado.
    """
    # As features que o meta-modelo espera devem ser as mesmas usadas no treinamento
    # do Machine_Learning_meta_aprendizado.py.
    # Exemplo (ajuste conforme seu meta-modelo real):
    features_numericas_meta = ['Soma_Total', 'Qtd_Impares', 'Qtd_Pares', 'Media', 'Valor_Acumulado', 'Entropia_Frequencia_Janela']
    features_categoricas_meta = ['Regime_Acumulado', 'Modo_Operacional', 'Regime_Entropia']

    # Crie um dicionário com todas as features e seus valores, preenchendo com NaN se a feature não existir na linha.
    data_for_df = {}
    all_expected_features = features_numericas_meta + features_categoricas_meta
    for feature in all_expected_features:
        data_for_df[feature] = [df_concurso_atual_row.get(feature, np.nan)] 

    features_input_raw = pd.DataFrame(data_for_df)

    # Aplica o pré-processador do meta-modelo
    if meta_preprocessor:
        try:
            # O pré-processador deve ser capaz de lidar com NaNs ou valores ausentes
            features_input_processed = meta_preprocessor.transform(features_input_raw)
            # Se o preprocessor retorna um array numpy, converte de volta para DataFrame
            if isinstance(features_input_processed, np.ndarray):
                # O ColumnTransformer pode alterar a ordem e nome das colunas.
                # Para garantir a compatibilidade com o modelo, é melhor que o preprocessor
                # tenha um método para obter os nomes das colunas de saída, ou que o modelo
                # seja treinado com base na saída do preprocessor diretamente.
                # Por simplicidade aqui, assumimos que o modelo pode lidar com a ordem.
                return pd.DataFrame(features_input_processed, columns=meta_preprocessor.get_feature_names_out())
            return features_input_processed # Se já for um DataFrame
        except Exception as e:
            logging.error(f"❌ Erro ao pré-processar features para meta-modelo: {e}. Retornando raw data.")
            # Fallback: retorna as features_input_raw e deixa o modelo lidar com isso (pode falhar)
            return features_input_raw
    else:
        logging.warning("⚠️ Pré-processador do meta-modelo não disponível. Usando features raw.")
        return features_input_raw


# --- Funções de Retreinamento ---

def retrain_classification_models(df_train_data, current_rf_model, current_gb_model):
    """
    Retreina os modelos de classificação (Random Forest e Gradient Boosting)
    com os dados de treinamento mais recentes.
    """
    logging.info("🔄 Retreinando modelos de classificação (RF, GB)...")

    # Para RF/GB, precisamos de um 'Alvo'. Criamos um dummy se não existir.
    if 'Alvo' not in df_train_data.columns or df_train_data['Alvo'].nunique() < 2:
        logging.warning("⚠️ 'Alvo' não disponível ou sem variação para retreinamento de RF/GB. Criando dummy.")
        # Exemplo de Alvo dummy: se a Soma_Total está no top 50%
        df_train_data['Alvo'] = (df_train_data['Soma_Total'] > df_train_data['Soma_Total'].median()).astype(int)
    
    X_train_base, y_train_base, _ = preparar_features_para_classificacao(df_train_data, df_train_data.iloc[0:1]) # dummy df_concurso_atual
    
    if y_train_base is None or y_train_base.nunique() < 2:
        logging.warning("⚠️ Não foi possível retreinar RF/GB: Alvo inválido ou sem variação para treinamento.")
        return current_rf_model, current_gb_model

    try:
        # Retreinar RF
        new_rf_model = RandomForestClassifier(n_estimators=100, random_state=42, class_weight='balanced')
        new_rf_model.fit(X_train_base, y_train_base)
        logging.info("✔️ RF retreinado.")
    except Exception as e:
        logging.error(f"❌ Erro ao retreinar Random Forest: {e}")
        new_rf_model = current_rf_model # Mantém o modelo antigo em caso de erro

    try:
        # Retreinar GB
        new_gb_model = GradientBoostingClassifier(n_estimators=100, random_state=42)
        new_gb_model.fit(X_train_base, y_train_base)
        logging.info("✔️ GB retreinado.")
    except Exception as e:
        logging.error(f"❌ Erro ao retreinar Gradient Boosting: {e}")
        new_gb_model = current_gb_model # Mantém o modelo antigo em caso de erro

    return new_rf_model, new_gb_model

# --- Funções de Simulação do Feedback Loop ---

def simular_feedback_loop(df_completo, models, initial_train_size=1000, retraining_interval=50):
    """
    Simula o ciclo de feedback recorrente ao longo do histórico de dados.
    Em cada passo, faz uma previsão, avalia e decide se retreina modelos.

    Args:
        df_completo (pd.DataFrame): O DataFrame completo com todos os dados históricos.
        models (dict): Dicionário com os modelos RF, GB, LSTM, scaler, meta-modelo, preprocessor.
        initial_train_size (int): Número inicial de concursos para o primeiro treinamento.
        retraining_interval (int): Intervalo de concursos para simular o retreinamento dos modelos.

    Returns:
        pd.DataFrame: DataFrame com os resultados da simulação (previsões, acertos, etc.).
    """
    logging.info(f"🚀 Iniciando simulação de feedback loop com {len(df_completo)} concursos.")
    logging.info(f"Tamanho inicial de treinamento: {initial_train_size} concursos.")
    logging.info(f"Intervalo de retreinamento simulado: {retraining_interval} concursos.")

    simulacao_results = []
    
    # Extrai os modelos do dicionário (estes serão atualizados se retreinados)
    rf_model = models['rf']
    gb_model = models['gb']
    lstm_model = models['lstm']
    scaler_lstm = models['scaler_lstm']
    feature_cols_lstm = models['feature_cols_lstm']
    meta_model_pipeline = models['meta_model_pipeline']
    meta_preprocessor = models['meta_preprocessor']

    # --- Loop de Simulação ---
    # Começa a simular a partir do concurso 'initial_train_size'
    # pois os concursos anteriores são usados para o treinamento inicial.
    for i in range(initial_train_size, len(df_completo)):
        concurso_atual_idx = i
        concurso_atual_data = df_completo.iloc[concurso_atual_idx]
        concurso_real_numeros = sorted(list(concurso_atual_data['Resultado'])) # Números reais do sorteio atual

        logging.info(f"\n--- Simulando Concurso {concurso_atual_data['Concurso']} (Índice: {concurso_atual_idx}) ---")

        # 1. Definir a janela de dados para treinamento e previsão
        # df_historico_treino: Todos os dados ANTES do concurso atual
        df_historico_treino = df_completo.iloc[:concurso_atual_idx].copy()

        # 2. Simular Retreinamento (se for o intervalo)
        if (concurso_atual_idx - initial_train_size) % retraining_interval == 0 and concurso_atual_idx > initial_train_size:
            logging.info(f"🔄 Simulação: Retreinando modelos no concurso {concurso_atual_data['Concurso']}...")
            
            # Retreina os modelos de classificação e atualiza as referências
            rf_model, gb_model = retrain_classification_models(df_historico_treino, rf_model, gb_model)
            
            # --- Retreinamento Simulados do Modelo LSTM ---
            logging.info("ℹ️ Retreinamento de LSTM simulado (usando modelo inicial). Retreinamento completo é custoso.")

            # --- Retreinamento Simulados do Meta-Modelo ---
            logging.info("ℹ️ Retreinamento de Meta-Modelo simulado (usando modelo inicial).")


        # 3. Preparar dados para previsão do concurso atual
        # Para RF/GB:
        _, _, X_predict_base = preparar_features_para_classificacao(df_historico_treino, concurso_atual_data.to_frame().T)
        
        # Para LSTM:
        X_predict_lstm, _ = preparar_features_para_lstm(df_historico_treino, concurso_atual_data.to_frame().T, scaler_lstm, feature_cols_lstm)
        
        # Para Meta-Modelo:
        features_meta_predict = preparar_features_para_meta_modelo(concurso_atual_data, meta_preprocessor)

        # 4. Previsão do Meta-Modelo: Qual modelo base usar?
        modelo_recomendado = "geral" # Fallback
        if meta_model_pipeline and meta_preprocessor: # Verifica se o preprocessor também está disponível
            try:
                # O meta-modelo espera um DataFrame com as mesmas colunas usadas no treinamento
                # O `preparar_features_para_meta_modelo` já tenta formatar corretamente.
                modelo_recomendado = meta_model_pipeline.predict(features_meta_predict)[0]
                logging.info(f"🔮 Meta-modelo recomenda: '{modelo_recomendado}'")
            except Exception as e:
                logging.warning(f"⚠️ Erro na predição do meta-modelo: {e}. Usando 'geral' como fallback.")
                modelo_recomendado = "geral"
        else:
            logging.warning("⚠️ Meta-modelo ou pré-processador do meta-modelo não disponíveis. Usando 'geral' como fallback.")


        # 5. Previsão dos Modelos Base (usando o modelo recomendado pelo meta-modelo)
        predicao_soma_total = None
        # predicao_numeros_prob = [] # Lista de números mais prováveis (ex: top 10) - fora do escopo atual

        # Exemplo simplificado: se o meta-modelo recomenda 'geral', usa RF. Se 'regime_especial', usa GB.
        if modelo_recomendado == 'geral' and rf_model:
            if not X_predict_base.empty:
                try:
                    pred_alvo = rf_model.predict(X_predict_base)[0]
                    logging.info(f"🤖 Modelo RF ('geral') prevê Alvo: {pred_alvo}")
                except Exception as e:
                    logging.error(f"❌ Erro na predição do RF: {e}")
            else:
                logging.warning("⚠️ Dados de previsão para RF vazios.")
        elif modelo_recomendado == 'regime_especial' and gb_model:
            if not X_predict_base.empty:
                try:
                    pred_alvo = gb_model.predict(X_predict_base)[0]
                    logging.info(f"🤖 Modelo GB ('regime_especial') prevê Alvo: {pred_alvo}")
                except Exception as e:
                    logging.error(f"❌ Erro na predição do GB: {e}")
            else:
                logging.warning("⚠️ Dados de previsão para GB vazios.")
        else:
            logging.warning("⚠️ Nenhum modelo base recomendado ou disponível para previsão de Alvo.")

        # Predição de Soma_Total com LSTM (se disponível)
        if lstm_model and X_predict_lstm is not None and X_predict_lstm.shape[0] > 0 and X_predict_lstm.shape[1] == TIMESTEP_LSTM:
            try:
                predicao_soma_total_scaled = lstm_model.predict(X_predict_lstm, verbose=0)[0][0] 
                
                dummy_input = np.zeros((1, len(feature_cols_lstm)))
                try:
                    soma_total_idx = feature_cols_lstm.index('Soma_Total')
                except ValueError:
                    logging.warning("Não foi possível encontrar 'Soma_Total' no índice de features para o scaler. Usando o índice 0.")
                    soma_total_idx = 0 
                
                dummy_input[0, soma_total_idx] = predicao_soma_total_scaled
                predicao_soma_total = scaler_lstm.inverse_transform(dummy_input)[0, soma_total_idx]
                logging.info(f"🤖 Modelo LSTM prevê Soma_Total: {predicao_soma_total:.2f}")
            except Exception as e:
                logging.error(f"❌ Erro na predição do LSTM: {e}")
                predicao_soma_total = None
        else:
            logging.warning(f"⚠️ Modelo LSTM ou dados de previsão LSTM não disponíveis ou com formato incorreto. Shape: {X_predict_lstm.shape if X_predict_lstm is not None else 'None'}. Necessário: (1, {TIMESTEP_LSTM}, num_features).")
            predicao_soma_total = None 

        # 6. Avaliação da Previsão (Exemplo: Acurácia da Soma_Total)
        acerto_soma = False
        if predicao_soma_total is not None:
            soma_real = sum(concurso_real_numeros)
            if abs(predicao_soma_total - soma_real) <= 10: # Margem de +/- 10 na soma
                acerto_soma = True
            logging.info(f"📊 Soma Real: {soma_real}, Soma Prevista: {predicao_soma_total:.2f}, Acerto na Soma (margem +/-10): {acerto_soma}")
        else:
            logging.warning("⚠️ Não foi possível avaliar a soma total (previsão não disponível).")

        # 7. Armazenar Resultados da Simulação
        result_entry = {
            'Concurso': concurso_atual_data['Concurso'],
            'Data_Concurso': concurso_atual_data.get('Data', 'N/A'), # Se tiver coluna 'Data'
            'Soma_Real': sum(concurso_real_numeros),
            'Soma_Prevista_LSTM': predicao_soma_total,
            'Acerto_Soma_Margem_10': acerto_soma,
            'Modelo_Recomendado': modelo_recomendado,
            'Numeros_Reais': str(concurso_real_numeros), # Salvar como string para Excel
        }

        # --- Adicionar Features Relevantes do Concurso Atual ---
        features_to_add = [
            'Valor_Acumulado',
            'Qtd_Pares',
            'Qtd_Impares',
            'Media',
            'X_EspiralDourada_ValorCalculado',
            'X_Rotacao_Espiral_Local_ValorCalculado',
            'X_Salto_Fibo_Matriz_ValorCalculado',
            'X_Onda_Coluna_Phi_ValorCalculado',
            'X_Tensao_Harmonica_Faixas_ValorCalculado',
            'X_Propagacao_Pares_3D_ValorCalculado',
            'X_Espiral_Linhas_Phi_ValorCalculado',
            'X_Aceleracao_Num3D_ValorCalculado',
            'X_Gravidade_NumProb_ValorCalculado',
            'X_Resiliencia_3D_ValorCalculado',
            'X_Ciclo_Senoidal_Quadrantes_ValorCalculado',
            'X_ScoreEstruturaDourada_ValorCalculado',
            'X_Pares_ColunaVisual_ValorCalculado',
            'X_VizinhoPar_Anterior_ValorCalculado',
            'X_Pares_Quadrante_ValorCalculado',
            'X_SemanaPar_BiasPares_ValorCalculado',
            'X_PrimeiroNum_Par_ValorCalculado',
            'X_FinalRepetido_Pares_ValorCalculado',
            'X_Paridade_Posicional_ValorCalculado',
            'X_IntervaloMedio_Pares_ValorCalculado',
            'X_MaiorGap_Pares_ValorCalculado',
            'X_Agrupamento_ParesFaixas_ValorCalculado',
            'X_FaseLua_BiasParidade_ValorCalculado',
            'X_Entropia_Paridade_ValorCalculado',
            'X_Influencia_LunarAngular_ValorCalculado',
            'X_Cruzamento_Supermassivo_ValorCalculado',
            'X_Padroes_Agregados_ValorCalculado',
            'X_Premio_Lua_Fibo_ValorCalculado',
            'X_Premio_Terminacoes_ValorCalculado',
            'X_Tempo_Primos_Moldura_Cluster_ValorCalculado',
            'X_Triplo_Primo_Moldura_Cluster_ValorCalculado',
            'X_Repetidos_ClusterPCA_ValorCalculado',
            'X_Signo_Moldura_ValorCalculado',
            'X_Tendencia_Primos_ValorCalculado',
            'X_Cluster_Atracao_ValorCalculado',
            'X_Ciclo_ParImpar_ValorCalculado',
            'X_Fibo_Score_ValorCalculado',
            'X_Feriado_Cod_ValorCalculado',
            'X_Orbital_Lua_ValorCalculado',
            'X_Surto_Num_ValorCalculado',
            'X_Moldura_Primos_ValorCalculado',
            'X_Padrao_Segunda_ValorCalculado',
            'X_Padrao_Terca_ValorCalculado',
            'X_Padrao_Quarta_ValorCalculado',
            'X_Padrao_Quinta_ValorCalculado',
            'X_Padrao_Sexta_ValorCalculado',
            'X_Padrao_Sabado_ValorCalculado',
            'X_Padrao_Domingo_ValorCalculado',
            'X_LuaNova_ValorCalculado',
            'X_LuaCrescente_ValorCalculado',
            'X_LuaCheia_ValorCalculado',
            'X_LuaMinguante_ValorCalculado',
            'X_Espelhamento_Pares_ValorCalculado',
            'X_Inversao_Lua_Pares_ValorCalculado',
            'X_Dispersao_Pares_ValorCalculado',
            'X_Anomalia_Temporal_ValorCalculado',
            'X_Forca_Paridade_ValorCalculado',
            'X_Reversao_Pares_ValorCalculado',
            'X_Contexto_Tempo_Pares_ValorCalculado',
            'X_Astral_Pares_ValorCalculado',
            'X_Indicadores_Pares_ValorCalculado',
            'X_MMP_Paridade_20_ValorCalculado',
            'Freq_Matriz_Posicao_ValorCalculado',
            'Prob_Condicional_ValorCalculado',
            'Tendencia_Crescente_ValorCalculado',
            'Tendencia_Decrescente_ValorCalculado',
            'Padrao_Quadrado_ValorCalculado',
            'Padrao_Cruz_ValorCalculado',
            'Padrao_ZigZag_ValorCalculado',
            'RepeticaoTotal_ValorCalculado',
            'RepeticaoParcial_ValorCalculado',
            'Classificacao_RF_ValorCalculado',
            'Classificacao_GB_ValorCalculado',
            'Valida_KFold_5_ValorCalculado',
            'Treino_PenalizacaoErros_ValorCalculado',
            'Resumo_Treino_ValorCalculado',
            'Par_ValorCalculado',
            'Impar_ValorCalculado',
            'Primo_ValorCalculado',
            'Sequencia2_ValorCalculado',
            'Sequencia3_ValorCalculado',
            'Diagonal2_ValorCalculado',
            'Diagonal3_ValorCalculado',
            'Diagonal4_ValorCalculado',
            'PadraoL_ValorCalculado',
            'DivisivelPor2_ValorCalculado',
            'DivisivelPor3_ValorCalculado',
            'DivisivelPor4_ValorCalculado',
            'DivisivelPor5_ValorCalculado',
            'ProximoDe_1_ValorCalculado',
            'ProximoDe_2_ValorCalculado',
            'PremioAlto_ValorCalculado',
            'X_Astral_Estrategico_ValorCalculado',
            'X_Pares_Repetidos_ValorCalculado',
            'X_Cluster_Zodiacal_ValorCalculado',
            'X_Orbital_Salto_ValorCalculado',
            'X_Matriz_Atrativo_ValorCalculado',
            'X_Fibo_Triangular_ValorCalculado',
            'X_Score_Global_ValorCalculado',
            'X_Tempo_Evento_ValorCalculado',
            'X_Cod_Visuais_ValorCalculado',
            'X_Estrutura_Tripla_ValorCalculado',
            'FaseLua_Signo_ProbFase',
            'FaseLua_Signo_ProbSigno',
            'Regime_Acumulado', # Categórica, mas útil para análise
            'Modo_Operacional', # Categórica, mas útil para análise
            'Entropia_Frequencia_Janela', # Nova feature de entropia
            'Regime_Entropia' # Nova feature de regime de entropia
        ]

        for feature in features_to_add:
            if feature in concurso_atual_data:
                result_entry[feature] = concurso_atual_data[feature]
            else:
                result_entry[feature] = np.nan # Ou outro valor padrão, se preferir

        simulacao_results.append(result_entry)

    # Retorna os modelos atualizados junto com os resultados da simulação
    return pd.DataFrame(simulacao_results), rf_model, gb_model, lstm_model, scaler_lstm, feature_cols_lstm, meta_model_pipeline, meta_preprocessor


def main():
    logging.info("\n" + "="*70)
    logging.info("🔄 Etapa: Sistema de Feedback Recorrente Simulado")
    logging.info("="*70 + "\n")

    # 1. Carregar dados processados
    df_completo = carregar_dados()
    if df_completo is None or df_completo.empty:
        logging.error("❌ Não foi possível carregar os dados completos para a simulação. Encerrando.")
        return

    # 2. Carregar todos os modelos necessários
    models = carregar_todos_os_modelos()
    if models is None:
        logging.error("❌ Não foi possível carregar todos os modelos. Encerrando a simulação.")
        return

    # 3. Executar a simulação do feedback loop
    # initial_train_size: Número de concursos para o treinamento inicial dos modelos.
    # retraining_interval: A cada quantos concursos os modelos serão "retreinados" na simulação.
    # Ajuste esses valores conforme a performance e a granularidade desejada.
    initial_train_size = 500 # Ex: Usar os primeiros 500 concursos para o treino inicial
    retraining_interval = 50 # Ex: Retreinar a cada 50 concursos simulados

    # Desempacota os resultados da simulação e os modelos atualizados
    df_simulacao_results, updated_rf, updated_gb, updated_lstm, updated_scaler_lstm, updated_feature_cols_lstm, updated_meta_model, updated_meta_preprocessor = \
        simular_feedback_loop(df_completo, models, initial_train_size, retraining_interval)
    
    # Atualiza os modelos no dicionário 'models' para que possam ser salvos ou usados posteriormente
    models['rf'] = updated_rf
    models['gb'] = updated_gb
    models['lstm'] = updated_lstm
    models['scaler_lstm'] = updated_scaler_lstm
    models['feature_cols_lstm'] = updated_feature_cols_lstm
    models['meta_model_pipeline'] = updated_meta_model
    models['meta_preprocessor'] = updated_meta_preprocessor


    # 4. Salvar os resultados da simulação
    if df_simulacao_results is not None and not df_simulacao_results.empty:
        try:
            df_simulacao_results.to_excel(ARQUIVO_RESULTADOS_SIMULACAO, index=False)
            logging.info(f"💾 Resultados da simulação salvos em: {ARQUIVO_RESULTS_SIMULACAO}")
            logging.info("\n--- Exemplo dos resultados da simulação (primeiras 5 linhas) ---")
            logging.info(f"\n{df_simulacao_results.head().to_string()}")
        except Exception as e:
            logging.error(f"❌ Erro ao salvar os resultados da simulação: {e}")
    else:
        logging.warning("⚠️ Nenhum resultado de simulação para salvar.")

    logging.info("✅ Sistema de Feedback Recorrente Simulado concluído!")

if __name__ == "__main__":
    main()