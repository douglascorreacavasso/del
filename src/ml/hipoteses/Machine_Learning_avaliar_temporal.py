import pandas as pd
import numpy as np
import os
import logging
import joblib # Para carregar modelos pré-treinados

# Configurações de logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")

# Paths
ARQUIVO_DADOS_PROCESSADOS = os.path.join("dados_processados", "dados_final.pkl")
PASTA_MODELOS = "modelos_treinados"
ARQUIVO_METRICAS_AVALIACAO = os.path.join("dados_processados", "metricas_avaliacao.pkl")

# Nomes dos modelos que o meta-learner gerencia
MODELO_GERAL_PATH = os.path.join(PASTA_MODELOS, "modelo_geral.pkl")
MODELO_REGIME_ESPECIAL_PATH = os.path.join(PASTA_MODELOS, "modelo_regime_especial.pkl")

# NOVOS PATHS para as listas de features usadas no treinamento dos modelos
MODELO_GERAL_FEATURES_PATH = os.path.join(PASTA_MODELOS, "modelo_geral_features.pkl")
MODELO_REGIME_ESPECIAL_FEATURES_PATH = os.path.join(PASTA_MODELOS, "modelo_regime_especial_features.pkl")


def carregar_dados():
    """Carrega os dados pré-processados."""
    if not os.path.exists(ARQUIVO_DADOS_PROCESSADOS):
        logging.error(f"❌ Arquivo de dados processados não encontrado: {ARQUIVO_DADOS_PROCESSADOS}")
        return None
    df = pd.read_pickle(ARQUIVO_DADOS_PROCESSADOS)
    logging.info(f"✔️ Dados processados carregados: {df.shape[0]} linhas, {df.shape[1]} colunas.")
    return df


def carregar_modelos():
    """
    Carrega os modelos treinados (geral e regime especial) e suas respectivas listas de features.
    """
    modelos = {}
    
    # Carregar Modelo Geral
    if os.path.exists(MODELO_GERAL_PATH):
        try:
            modelos['geral'] = {'model': joblib.load(MODELO_GERAL_PATH)}
            logging.info(f"✔️ Modelo Geral carregado de {MODELO_GERAL_PATH}")
            if os.path.exists(MODELO_GERAL_FEATURES_PATH):
                modelos['geral']['features'] = joblib.load(MODELO_GERAL_FEATURES_PATH)
                logging.info(f"✔️ Features do Modelo Geral carregadas de {MODELO_GERAL_FEATURES_PATH}")
            else:
                logging.warning(f"⚠️ Arquivo de features para o Modelo Geral não encontrado: {MODELO_GERAL_FEATURES_PATH}. A avaliação pode falhar devido a incompatibilidade de features.")
                modelos['geral']['features'] = None # Definir como None se não encontrado
        except Exception as e:
            logging.error(f"❌ Erro ao carregar Modelo Geral ou suas features de {MODELO_GERAL_PATH}: {e}")
            modelos['geral'] = None
    else:
        logging.warning(f"⚠️ Modelo Geral não encontrado em {MODELO_GERAL_PATH}.")
        modelos['geral'] = None

    # Carregar Modelo de Regime Especial
    if os.path.exists(MODELO_REGIME_ESPECIAL_PATH):
        try:
            modelos['regime_especial'] = {'model': joblib.load(MODELO_REGIME_ESPECIAL_PATH)}
            logging.info(f"✔️ Modelo de Regime Especial carregado de {MODELO_REGIME_ESPECIAL_PATH}")
            if os.path.exists(MODELO_REGIME_ESPECIAL_FEATURES_PATH):
                modelos['regime_especial']['features'] = joblib.load(MODELO_REGIME_ESPECIAL_FEATURES_PATH)
                logging.info(f"✔️ Features do Modelo de Regime Especial carregadas de {MODELO_REGIME_ESPECIAL_FEATURES_PATH}")
            else:
                logging.warning(f"⚠️ Arquivo de features para o Modelo de Regime Especial não encontrado: {MODELO_REGIME_ESPECIAL_FEATURES_PATH}. A avaliação pode falhar devido a incompatibilidade de features.")
                modelos['regime_especial']['features'] = None # Definir como None se não encontrado
        except Exception as e:
            logging.error(f"❌ Erro ao carregar Modelo de Regime Especial ou suas features de {MODELO_REGIME_ESPECIAL_PATH}: {e}")
            modelos['regime_especial'] = None
    else:
        logging.warning(f"⚠️ Modelo de Regime Especial não encontrado em {MODELO_REGIME_ESPECIAL_PATH}.")
        modelos['regime_especial'] = None

    return modelos


def meta_selecionar_modelo_historico(row, modelos):
    """
    Simula a seleção do modelo com base nas características de uma linha histórica.
    Esta é uma versão simplificada da lógica de meta-aprendizado.
    Retorna o dicionário completo do modelo (com 'model' e 'features').
    """
    if 'Regime_Acumulado' in row and 'alta_dispersao' in str(row['Regime_Acumulado']).lower():
        return modelos.get('regime_especial')
    else:
        return modelos.get('geral')


def avaliar_desempenho_temporal(df_historico, modelos):
    """
    Avalia o desempenho dos modelos ao longo do tempo, fazendo predições
    para cada concurso e comparando com o resultado real.
    """
    logging.info("📈 Avaliando desempenho temporal dos modelos...")

    # Definir a coluna alvo para a previsão. Pode ser 'Soma_Total' ou um dos 'N'
    target_col = 'Soma_Total' # Alterado para Soma_Total para ser mais genérico e alinhado com o LSTM

    # Verifica se a coluna alvo existe
    if target_col not in df_historico.columns:
        logging.error(f"❌ Coluna alvo '{target_col}' ausente no DataFrame histórico. Encerrando avaliação.")
        return None

    # DataFrame para armazenar as métricas de avaliação
    metricas_avaliacao = pd.DataFrame(columns=[
        'Concurso', 'Data', f'{target_col}_Real', f'{target_col}_Previsto', f'Erro_Absoluto_{target_col}',
        'Modelo_Utilizado' # Para saber qual modelo foi selecionado para cada predição
    ])

    # Percorre o DataFrame histórico para simular predições e avaliar
    # Começa do 1 para ter um concurso anterior para pegar as features
    for i in range(1, len(df_historico)):
        concurso_atual = df_historico.iloc[i] # Mantém o original para pegar 'Concurso' e 'Data'
        concurso_anterior = df_historico.iloc[i-1] # Features do concurso anterior

        # Seleciona o modelo e suas features com base no concurso anterior
        modelo_info_selecionado = meta_selecionar_modelo_historico(concurso_atual, modelos)
        
        if modelo_info_selecionado is None or modelo_info_selecionado['model'] is None:
            logging.warning(f"⚠️ Nenhum modelo disponível para o concurso {concurso_atual['Concurso']}. Pulando avaliação.")
            continue

        modelo_selecionado = modelo_info_selecionado['model']
        model_feature_names = modelo_info_selecionado['features']

        if model_feature_names is None:
            logging.error(f"❌ Nomes das features para o modelo selecionado (Concurso {concurso_atual['Concurso']}) não foram carregados. Não é possível fazer a predição. Certifique-se de que os arquivos de features existem.")
            continue # Pula este concurso se as features não estão disponíveis

        # Prepara as features para a predição:
        # 1. Seleciona apenas as colunas que o modelo espera.
        # 2. Garante que a ordem das colunas seja a mesma que o modelo foi treinado.
        features_para_predicao_df = concurso_anterior[model_feature_names].to_frame().T # Transforma em DataFrame de 1 linha
        
        # NOVO: Pré-processamento de tipos e NaNs para as features antes de passar para os modelos
        # Aplica o pré-processamento APENAS nas colunas que serão passadas para o modelo
        for col in features_para_predicao_df.columns:
            if pd.api.types.is_object_dtype(features_para_predicao_df[col]):
                features_para_predicao_df[col] = features_para_predicao_df[col].astype('category').cat.codes
                features_para_predicao_df[col] = features_para_predicao_df[col].replace(-1, np.nan)
            elif pd.api.types.is_bool_dtype(features_para_predicao_df[col]):
                features_para_predicao_df[col] = features_para_predicao_df[col].astype(int)
            
            # Bloco try-except para a conversão numérica
            if not pd.api.types.is_numeric_dtype(features_para_predicao_df[col]):
                logging.warning(f"⚠️ Coluna '{col}' contém valores não numéricos. Tentando converter para numérico (com NaN)...")
                try:
                    features_para_predicao_df[col] = pd.to_numeric(features_para_predicao_df[col], errors='coerce')
                except Exception as e:
                    logging.error(f"❌ Erro ao converter a coluna '{col}' para numérico. Tipo da variável: {type(features_para_predicao_df[col])}. Erro: {e}")
                    # Se falhar, preenche com 0 ou a média para evitar quebrar o pipeline,
                    # mas é um sinal de que o pré-processamento original pode precisar de revisão.
                    features_para_predicao_df[col] = features_para_predicao_df[col].fillna(0)
                    continue  
            
            if features_para_predicao_df[col].isnull().any():
                mean_val = features_para_predicao_df[col].mean()
                if np.isnan(mean_val):
                    features_para_predicao_df[col] = features_para_predicao_df[col].fillna(0)
                    logging.warning(f"⚠️ Coluna '{col}' estava completamente NaN. Preenchida com 0 para avaliação temporal.")
                else:
                    features_para_predicao_df[col] = features_para_predicao_df[col].fillna(mean_val)
                    logging.warning(f"⚠️ NaNs preenchidos na feature '{col}' com a média para avaliação temporal.")

        try:
            # Faz a predição
            predicao = modelo_selecionado.predict(features_para_predicao_df)
            
            # Se o modelo retorna um array de um único elemento, extraia o valor escalar
            if isinstance(predicao, np.ndarray) and predicao.size == 1:
                valor_previsto = predicao.item()
            else:
                valor_previsto = predicao[0] # Assume que é o primeiro elemento se for uma lista/array maior

            valor_real = concurso_atual[target_col]

            erro_abs = abs(valor_previsto - valor_real)

            # Adiciona ao DataFrame de métricas
            metricas_avaliacao = pd.concat([metricas_avaliacao, pd.DataFrame([{
                'Concurso': concurso_atual['Concurso'],
                'Data': concurso_atual['Data'] if 'Data' in concurso_atual else None,
                f'{target_col}_Real': valor_real,
                f'{target_col}_Previsto': valor_previsto,
                f'Erro_Absoluto_{target_col}': erro_abs,
                'Modelo_Utilizado': 'geral' if modelo_selecionado == modelos.get('geral', {}).get('model') else 'regime_especial'
            }])], ignore_index=True)
        except Exception as e:
            logging.error(f"❌ Erro ao predizer ou avaliar concurso {concurso_atual['Concurso']}: {e}")
            logging.error(f"Detalhes do erro: {e}")
            logging.error(f"Features passadas para o modelo: {features_para_predicao_df.columns.tolist()}")
            # Opcional: logging.error(f"Primeira linha das features: {features_para_predicao_df.iloc[0].to_dict()}")
            continue

    # Calcular métricas acumuladas/móveis
    if not metricas_avaliacao.empty:
        if target_col == 'Soma_Total':
            error_threshold = 10 
            metricas_avaliacao[f'Acerto_{target_col}'] = (metricas_avaliacao[f'Erro_Absoluto_{target_col}'] <= error_threshold).astype(int)
            metricas_avaliacao[f'Acuracia_Media_50_Concursos_{target_col}'] = metricas_avaliacao[f'Acerto_{target_col}'].rolling(window=50, min_periods=1).mean()
        
        metricas_avaliacao[f'Erro_Medio_50_Concursos_{target_col}'] = metricas_avaliacao[f'Erro_Absoluto_{target_col}'].rolling(window=50, min_periods=1).mean()
        
        if not df_historico[target_col].empty:
            max_target_val = df_historico[target_col].max()
            if max_target_val > 0:
                metricas_avaliacao[f'Score_Ajustado_{target_col}'] = 1 - (metricas_avaliacao[f'Erro_Absoluto_{target_col}'] / max_target_val)
                metricas_avaliacao[f'Score_Ajustado_{target_col}_Media_50_Concursos'] = metricas_avaliacao[f'Score_Ajustado_{target_col}'].rolling(window=50, min_periods=1).mean()
            else:
                logging.warning(f"⚠️ Valor máximo da coluna '{target_col}' é zero, não é possível normalizar o score ajustado.")
                metricas_avaliacao[f'Score_Ajustado_{target_col}'] = np.nan
                metricas_avaliacao[f'Score_Ajustado_{target_col}_Media_50_Concursos'] = np.nan
        else:
            logging.warning(f"⚠️ Coluna '{target_col}' vazia, não é possível normalizar o score ajustado.")
            metricas_avaliacao[f'Score_Ajustado_{target_col}'] = np.nan
            metricas_avaliacao[f'Score_Ajustado_{target_col}_Media_50_Concursos'] = np.nan


        # Salva as métricas de avaliação
        try:
            metricas_avaliacao.to_pickle(ARQUIVO_METRICAS_AVALIACAO)
            logging.info(f"✔️ Métricas de avaliação salvas em {ARQUIVO_METRICAS_AVALIACAO}")
        except Exception as e:
            logging.error(f"❌ Erro ao salvar o arquivo de métricas de avaliação: {e}")
    else:
        logging.warning("⚠️ DataFrame de métricas de avaliação vazio. Nada para salvar.")

    return metricas_avaliacao


def main():
    logging.info("\n" + "="*70)
    logging.info("📉 Etapa V3.3: Métricas Temporais Avançadas (avaliar_temporal.py)")
    logging.info("="*70 + "\n")

    df_historico = carregar_dados()
    if df_historico is None or df_historico.empty:
        logging.error("❌ Não foi possível carregar os dados históricos. Encerrando a avaliação temporal.")
        return

    # Garante que a coluna 'Data' seja datetime
    if 'Data' in df_historico.columns:
        df_historico['Data'] = pd.to_datetime(df_historico['Data'], errors='coerce')
        df_historico.dropna(subset=['Data'], inplace=True) # Remove linhas com data inválida
        df_historico.sort_values(by='Data', inplace=True) # Garante ordem cronológica
    else:
        logging.warning("⚠️ Coluna 'Data' não encontrada. Usando 'Concurso' para ordenação.")
        df_historico.sort_values(by='Concurso', inplace=True)


    modelos = carregar_modelos()
    # Verifica se os modelos foram carregados com sucesso e se têm as features
    if not modelos or any(m is None or m.get('model') is None or m.get('features') is None for m in modelos.values()):
        logging.error("❌ Modelos ou suas listas de features não carregados corretamente. Certifique-se de que os modelos foram treinados e salvos (ex: por Machine_Learning_meta_aprendizado.py) E que as listas de features foram salvas junto com eles (ex: modelo_geral_features.pkl). Tente novamente.")
        return

    # Executa a avaliação temporal
    metricas_df = avaliar_desempenho_temporal(df_historico, modelos)

    if metricas_df is not None and not metricas_df.empty:
        logging.info("✅ Avaliação Temporal concluída. As métricas foram salvas e podem ser usadas para relatórios.")
        logging.info("\nExemplo das últimas 5 linhas das métricas geradas:")
        logging.info(metricas_df.tail().to_string())
    else:
        logging.error("❌ Nenhuma métrica temporal pôde ser gerada.")

    logging.info("✅ Etapa V3.3: Métricas Temporais Avançadas concluída!")


if __name__ == "__main__":
    main()
