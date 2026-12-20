# Machine_Learning_modelo_aprendizado.py

import pandas as pd
import numpy as np
import os
import logging
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report
import joblib
from sklearn.preprocessing import LabelEncoder # Import para conversão categórica

ARQUIVO_ENTRADA = os.path.join("dados_processados", "dados_final.pkl")
PASTA_MODELOS = "modelos"
os.makedirs(PASTA_MODELOS, exist_ok=True)

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")


def carregar_dados():
    """
    Carrega o DataFrame de dados processados.
    """
    if not os.path.exists(ARQUIVO_ENTRADA):
        logging.error(f"❌ Arquivo não encontrado: {ARQUIVO_ENTRADA}")
        return None
    df = pd.read_pickle(ARQUIVO_ENTRADA)
    logging.info(f"✔️ Dados carregados: {df.shape[0]} linhas, {df.shape[1]} colunas.")
    return df


def preparar_dados(df):
    """
    Prepara os dados para o treinamento dos modelos de classificação.
    Realiza a criação da coluna 'Alvo', seleção de features, tratamento de tipos de dados
    e preenchimento de valores ausentes (NaNs).
    """
    logging.info("🔧 Preparando dados para treino...")

    # Defina um rótulo artificial de exemplo: se a Soma_Total está no top 10% como "1"
    # Você pode ajustar esta lógica de 'Alvo' conforme seu objetivo de predição.
    if 'Soma_Total' in df.columns:
        # Certifica-se de que 'Soma_Total' é numérica antes de calcular o quantil
        df['Soma_Total'] = pd.to_numeric(df['Soma_Total'], errors='coerce')
        df.dropna(subset=['Soma_Total'], inplace=True) # Remove linhas onde Soma_Total é NaN
        if df.empty:
            logging.error("❌ DataFrame vazio após remover NaNs da 'Soma_Total'. Encerrando.")
            return None, None, None, None, None, None # Retorna None para todos os valores esperados

        threshold = df["Soma_Total"].quantile(0.90)
        df['Alvo'] = (df['Soma_Total'] >= threshold).astype(int)
        logging.info(f"✔️ Coluna 'Alvo' criada com base na Soma_Total (top 10% como 1).")
    else:
        logging.error("❌ Coluna 'Soma_Total' não encontrada. Não foi possível criar a coluna 'Alvo'.")
        return None, None, None, None, None, None

    # Selecionar features (todas as colunas numéricas exceto identificadores e o alvo)
    # Lista abrangente de features que esperamos ter no DataFrame
    all_potential_features = [
        'Soma_Total', 'Qtd_Pares', 'Qtd_Impares', 'Media', 'Valor_Acumulado',
        'Premio_Por_Ganhador_6_acertos', 'Premio_Por_Ganhador_5_acertos', 'Premio_Por_Ganhador_4_acertos',
        'Ano', 'Mes', 'Dia_Mes', 'Semana_Ano', 'Dia_Ano',
        'Múltiplos de 5', 'PCA_Component_1', 'PCA_Component_2',
        'Altitude (°)', 'Azimute (°)', 'Distância (km)', 'Declinação (°)', 'Ascensão Reta (°)',
        'Ecl. Longitude (°)', 'Ecl. Latitude (°)', 'Paralaxe Horizontal (°)', 'Tempo Sideral Local (°)',
        'Dist. Sol-Lua (°)', 'Vel. Angular Lua (°/h)', 'Fase (°)', 'Iluminação (%)',
        'Entropia_Frequencia_Janela', 'Regime_Entropia',
        'Pos_3D_Densidade_Media', 'Pos_3D_Variancia_Densidade', 'Pos_3D_Entropia_Posicional',
        'Grid_Num_Conexoes', 'Grid_Maior_Componente_Conectado', 'Grid_Densidade_Conexoes',
        'Qtd_Pares_Reflexivos',
        'Modo_Operacional', 'Regime_Acumulado',
        'ATR', 'Bollinger_High', 'Bollinger_Low', 'SMA_20', 'EMA_20', 'MACD', 'MACD_Signal', 'RSI', 'Stochastic_Oscillator', 'On_Balance_Volume',
        'Cluster_Padrao', 'Cluster_Padrao_PCA',
        'Números_Ant_1', 'Números_Ant_2', 'Números_Ant_3', 'Dezenas_Ausentes',
        'Qtd_Q1', 'Qtd_Q2', 'Qtd_Q3', 'Qtd_Q4',
        'Qtd_Dezenas_Coluna1', 'Qtd_Dezenas_Coluna2', 'Qtd_Dezenas_Coluna3', 'Qtd_Dezenas_Coluna4', 'Qtd_Dezenas_Coluna5', 'Qtd_Dezenas_Coluna6',
        'Probabilidades', 'Probabilidade 2 por 2', 'Probabilidade 5 por 5',
        'MMP Soma 10 Sorteios/20 Sorteios/50 Sorteios', 'MMP DP 10 Sorteios/20 Sorteios/50 Sorteios', 'MMP Amplitude 10 Sorteios/20 Sorteios/50 Sorteios',
        'AN', 'AO', 'AP', 'AQ', 'AR', 'AS', 'AT', 'AU', 'AV', 'AW', 'AX', 'AY',
        'Indicador_PI_Fibonacci', 'Proporcao_Aurea_Cluster', 'Score_PI_Phi_Harmonico',
        'X_Cruzamento_Supermassivo', 'X_EspiralDourada', 'X_Rotacao_Espiral_Local',
        'X_Salto_Fibo_Matriz', 'X_Onda_Coluna_Phi', 'X_Tensao_Harmonica_Faixas',
        'X_Propagacao_Pares_3D', 'X_Espiral_Linhas_Phi', 'X_Aceleracao_Num3D',
        'X_Gravidade_NumProb', 'X_Resiliencia_3D', 'X_Ciclo_Senoidal_Quadrantes',
        'X_ScoreEstruturaDourada', 'X_Pares_ColunaVisual', 'X_VizinhoPar_Anterior',
        'X_Pares_Quadrante', 'X_SemanaPar_BiasPares', 'X_PrimeiroNum_Par',
        'X_FinalRepetido_Pares', 'X_Paridade_Posicional', 'X_IntervaloMedio_Pares',
        'X_MaiorGap_Pares', 'X_Agrupamento_ParesFaixas', 'X_FaseLua_BiasParidade',
        'X_Entropia_Paridade', 'X_Influencia_LunarAngular', 'X_Espelhamento_Pares',
        'X_Inversao_Lua_Pares', 'X_Dispersao_Pares', 'X_Anomalia_Temporal',
        'X_Forca_Paridade', 'X_Reversao_Pares', 'X_Contexto_Tempo_Pares',
        'X_Astral_Pares', 'X_Indicadores_Pares', 'X_MMP_Paridade_20',
        'Freq_Matriz_Posicao', 'Prob_Condicional', 'Tendencia_Crescente',
        'Tendencia_Decrescente', 'Padrao_Quadrado', 'Padrao_Cruz',
        'Padrao_ZigZag', 'RepeticaoTotal', 'RepeticaoParcial',
        'Classificacao_RF', 'Classificacao_GB', 'Valida_KFold_5',
        'Treino_PenalizacaoErros', 'Resumo_Treino',
        'Par', 'Impar', 'Primo', 'Sequencia2', 'Sequencia3',
        'Diagonal2', 'Diagonal3', 'Diagonal4', 'PadraoL',
        'DivisivelPor2', 'DivisivelPor3', 'DivisivelPor4', 'DivisivelPor5',
        'ProximoDe_1', 'ProximoDe_2', 'PremioAlto',
        'X_Astral_Estrategico', 'X_Pares_Repetidos', 'X_Cluster_Zodiacal',
        'X_Orbital_Salto', 'X_Matriz_Atrativo', 'X_Fibo_Triangular',
        'X_Score_Global', 'X_Tempo_Evento', 'X_Cod_Visuais',
        'X_Estrutura_Tripla', 'X_Moldura_Primos', 'X_Repetidos_ClusterPCA',
        'X_Signo_Moldura', 'X_Tendencia_Primos', 'X_Cluster_Atracao',
        'X_Ciclo_ParImpar', 'X_Fibo_Score', 'X_Feriado_Cod',
        'X_Orbital_Lua', 'X_Surto_Num', 'X_Padrao_Segunda',
        'X_Padrao_Terca', 'X_Padrao_Quarta', 'X_Padrao_Quinta',
        'X_Padrao_Sexta', 'X_Padrao_Sabado', 'X_Padrao_Domingo',
        'X_LuaNova', 'X_LuaCrescente', 'X_LuaCheia', 'X_LuaMinguante',
        'FaseLua_Signo'
    ]
    # Adicionar as 60 features de frequência posicional 3D
    all_potential_features.extend([f'Pos_3D_Freq_{j+1:02d}' for j in range(60)])
    
    # Colunas a serem explicitamente excluídas do treinamento
    cols_to_exclude = ['Concurso', 'Data', 'Resultado', 'Alvo', 'N1', 'N2', 'N3', 'N4', 'N5', 'N6']
    
    # Filtrar as colunas que realmente existem no DataFrame e não são de exclusão
    features = [col for col in all_potential_features if col in df.columns and col not in cols_to_exclude]

    features_df = df[features].copy()

    # Lista para armazenar as colunas que serão usadas no treinamento (após o tratamento)
    final_features_for_training = []

    # Tratar tipos de dados e NaNs
    for col in features_df.columns:
        # Verificação defensiva para garantir que é uma Series
        if not isinstance(features_df[col], pd.Series):
            logging.warning(f"⚠️ Coluna '{col}' não é uma Series do Pandas. Será ignorada.")
            continue

        # Tentar converter para numérico
        if pd.api.types.is_numeric_dtype(features_df[col]):
            if features_df[col].isnull().any():
                mean_val = features_df[col].mean()
                # Preenche NaNs com a média da coluna, ou 0 se a coluna for toda NaN
                features_df[col].fillna(mean_val if not pd.isna(mean_val) else 0, inplace=True)
                logging.warning(f"⚠️ NaNs preenchidos na feature numérica '{col}' com a média/0.")
            final_features_for_training.append(col)
        elif pd.api.types.is_object_dtype(features_df[col]) or pd.api.types.is_bool_dtype(features_df[col]):
            # Se for object (string) ou bool, tentar converter para categórica e depois para int
            try:
                if pd.api.types.is_bool_dtype(features_df[col]):
                    features_df[col] = features_df[col].astype(int)
                    logging.info(f"✔️ Coluna '{col}' (originalmente booleana) convertida para numérica (0/1).")
                else: # É uma coluna de objeto/string
                    # Preencher NaNs com um placeholder antes de codificar
                    features_df[col].fillna('__MISSING__', inplace=True)
                    le = LabelEncoder()
                    features_df[col] = le.fit_transform(features_df[col])
                    logging.info(f"✔️ Coluna '{col}' (originalmente object) convertida para numérica (Label Encoding).")
                final_features_for_training.append(col)
            except Exception as e:
                logging.warning(f"⚠️ Não foi possível converter a coluna '{col}' ({features_df[col].dtype}) para numérica: {e}. Será ignorada.")
        else:
            logging.warning(f"⚠️ Coluna '{col}' tem tipo de dado não suportado ({features_df[col].dtype}). Será ignorada.")

    # Filtra features_df para incluir apenas as colunas que foram tratadas e são numéricas
    X = features_df[final_features_for_training]
    y = df['Alvo']

    # Verifica se X está vazio após o pré-processamento
    if X.empty:
        logging.error("❌ Nenhuma feature numérica válida restante após o pré-processamento. Encerrando.")
        return None, None, None, None, None, None

    # Divisão treino/teste
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    logging.info("✅ Dados preparados para treino.")
    return X_train, X_test, y_train, y_test


def treinar_e_avaliar_modelo(modelo, nome_modelo, X_train, X_test, y_train, y_test):
    """
    Treina e avalia um modelo de classificação.
    """
    logging.info(f"🏋️ Treinando {nome_modelo}...")
    try:
        modelo.fit(X_train, y_train)
        logging.info(f"✅ {nome_modelo} treinado.")

        logging.info(f"📊 Avaliando {nome_modelo}...")
        y_pred = modelo.predict(X_test)
        logging.info(f"\nRelatório de Classificação para {nome_modelo}:\n")
        logging.info(classification_report(y_test, y_pred))
        logging.info(f"Acurácia {nome_modelo}: {modelo.score(X_test, y_test):.4f}")

        # Salvar o modelo treinado
        caminho_modelo = os.path.join(PASTA_MODELOS, f"{nome_modelo}.pkl")
        joblib.dump(modelo, caminho_modelo)
        logging.info(f"💾 Modelo salvo: {caminho_modelo}")
    except Exception as e:
        logging.error(f"❌ Erro ao treinar ou avaliar {nome_modelo}: {e}")


def analisar_importancia(modelo, X):
    """
    Analisa e loga a importância das features para modelos que a possuem.
    """
    if hasattr(modelo, 'feature_importances_'):
        importancia = modelo.feature_importances_
        colunas = X.columns
        importancias = sorted(zip(colunas, importancia), key=lambda x: x[1], reverse=True)

        logging.info("\n🌟 Top 20 features mais importantes:")
        for nome, valor in importancias[:20]:
            logging.info(f"{nome}: {valor:.4f}")
    else:
        logging.info(f"Modelo {type(modelo).__name__} não possui feature_importances_.")


def main():
    """
    Função principal para orquestrar o aprendizado de máquina.
    """
    logging.info("\n" + "=" * 50 + "\n🤖 Etapa 4: Aprendizado de Máquina\n" + "=" * 50)

    df = carregar_dados()
    if df is None:
        return

    # Preparar dados para treino
    X_train, X_test, y_train, y_test = preparar_dados(df)
    
    # Verifica se a preparação dos dados foi bem-sucedida
    if X_train is None:
        logging.error("❌ Falha na preparação dos dados. Encerrando o aprendizado de máquina.")
        return

    # Treinar Random Forest
    rf_model = RandomForestClassifier(n_estimators=100, random_state=42)
    treinar_e_avaliar_modelo(rf_model, "RandomForest", X_train, X_test, y_train, y_test)
    analisar_importancia(rf_model, X_train)

    # Treinar Gradient Boosting
    gb_model = GradientBoostingClassifier(n_estimators=100, random_state=42)
    treinar_e_avaliar_modelo(gb_model, "GradientBoosting", X_train, X_test, y_train, y_test)
    analisar_importancia(gb_model, X_train)

    logging.info("✅ Aprendizado de Máquina concluído!")


if __name__ == "__main__":
    main()
