import pandas as pd
import numpy as np
import os
import logging
import joblib # Para salvar e carregar modelos
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OneHotEncoder
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer

# Configurações de logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")

# Paths
ARQUIVO_DADOS_PROCESSADOS = os.path.join("dados_processados", "dados_final.pkl")
ARQUIVO_METRICAS_AVALIACAO = os.path.join("dados_processados", "metricas_avaliacao.pkl")
PASTA_MODELOS_TREINADOS = "modelos_treinados"
os.makedirs(PASTA_MODELOS_TREINADOS, exist_ok=True)
ARQUIVO_META_MODELO = os.path.join(PASTA_MODELOS_TREINADOS, "meta_modelo_selecao.pkl")
ARQUIVO_META_PREPROCESSADOR = os.path.join(PASTA_MODELOS_TREINADOS, "meta_pre_processador.pkl")


def carregar_dados_para_meta_aprendizado():
    """
    Carrega o DataFrame de dados processados e o DataFrame de métricas de avaliação.
    """
    logging.info("⏳ Carregando dados para meta-aprendizado...")
    
    if not os.path.exists(ARQUIVO_DADOS_PROCESSADOS):
        logging.error(f"❌ Arquivo de dados processados não encontrado: {ARQUIVO_DADOS_PROCESSADOS}")
        return None, None
    df_dados = pd.read_pickle(ARQUIVO_DADOS_PROCESSADOS)
    logging.info(f"✔️ Dados processados carregados: {df_dados.shape[0]} linhas, {df_dados.shape[1]} colunas.")

    if not os.path.exists(ARQUIVO_METRICAS_AVALIACAO):
        logging.error(f"❌ Arquivo de métricas de avaliação não encontrado: {ARQUIVO_METRICAS_AVALIACAO}")
        logging.warning("⚠️ Execute 'Machine_Learning_avaliar_temporal.py' primeiro para gerar as métricas.")
        return None, None
    df_metricas = pd.read_pickle(ARQUIVO_METRICAS_AVALIACAO)
    logging.info(f"✔️ Métricas de avaliação carregadas: {df_metricas.shape[0]} linhas, {df_metricas.shape[1]} colunas.")
    
    return df_dados, df_metricas


def preparar_dados_meta_modelo(df_dados, df_metricas):
    """
    Prepara o dataset para o treinamento do meta-modelo.
    O meta-modelo aprenderá a prever qual 'Modelo_Utilizado' foi o melhor
    com base nas características do concurso (features de contexto).
    """
    logging.info("⚙️ Preparando dados para o meta-modelo...")

    # Garante que 'Concurso' seja o ponto de fusão e que existam em ambos
    if 'Concurso' not in df_dados.columns or 'Concurso' not in df_metricas.columns:
        logging.error("❌ Coluna 'Concurso' ausente em um dos DataFrames. Não é possível mesclar.")
        return None, None, None

    # Mescla os DataFrames
    # Usamos o 'Concurso' do df_metricas para garantir que estamos olhando para os concursos avaliados
    # E pegamos as features de contexto do df_dados para o concurso correspondente.
    # Faz um merge completo e depois seleciona as colunas de features.
    df_meta = pd.merge(df_metricas, df_dados, on='Concurso', how='inner', suffixes=('_metricas', '_dados'))

    # Garante que a coluna crítica para o meta-aprendizado existe
    if 'Modelo_Utilizado' not in df_meta.columns:
        logging.error(f"❌ Coluna 'Modelo_Utilizado' ausente no DataFrame mesclado. Verifique os módulos anteriores.")
        return None, None, None

    # Colunas a serem excluídas do conjunto de features (X) para o meta-modelo
    # Identificadores, o alvo, e colunas com dados não numéricos que não devem ser one-hot encoded
    colunas_excluir_do_meta_modelo = [
        'Concurso', 'Modelo_Utilizado', 'Data', 'Resultado', 
        'N1', 'N2', 'N3', 'N4', 'N5', 'N6',
        # Colunas com listas ou objetos complexos que não são tratadas por OneHotEncoder
        'Dezenas_Ausentes', # Pode ser uma lista de dezenas
        # Outras colunas que podem ser strings ou objetos e não devem ser usadas diretamente ou one-hot encoded
        'Fase Nome', 'Signo Lua', 'Nodo Norte', 'Estado Orbital', 'FaseLua_Signo',
        # Colunas que podem ser de resumo ou meta-informação, não features diretas
        'Resumo_Treino', 'Classificacao_RF', 'Classificacao_GB', 'Valida_KFold_5', 'Treino_PenalizacaoErros', # Se estas forem resultados de modelos, não features de entrada
        # Colunas com "_ListaCapturada" ou "_SubItemExtra" se forem complexas
        'X_EspiralDourada_ListaCapturada', 'X_Rotacao_Espiral_Local_ListaCapturada',
        'X_Salto_Fibo_Matriz_ListaCapturada', 'X_Onda_Coluna_Phi_ListaCapturada',
        'X_Tensao_Harmonica_Faixas_ListaCapturada', 'X_Propagacao_Pares_3D_ListaCapturada',
        'X_Espiral_Linhas_Phi_ListaCapturada', 'X_Aceleracao_Num3D_ListaCapturada',
        'X_Gravidade_NumProb_ListaCapturada',
        'X_EspiralDourada_SubItemExtra', 'X_Rotacao_Espiral_Local_SubItemExtra',
        'X_Salto_Fibo_Matriz_SubItemExtra', 'X_Onda_Coluna_Phi_SubItemExtra',
        'X_Tensao_Harmonica_Faixas_SubItemExtra', 'X_Propagacao_Pares_3D_SubItemExtra',
        'X_Aceleracao_Num3D_SubItemExtra',
        'X_Gravidade_NumProb_SubItemExtra',
    ]

    # Filtrar as colunas que realmente existem no DataFrame mesclado
    features_para_X = [col for col in df_meta.columns if col not in colunas_excluir_do_meta_modelo]
    
    # Separar features numéricas e categóricas dinamicamente
    X_all = df_meta[features_para_X].copy() # Usar .copy() para evitar SettingWithCopyWarning
    
    features_numericas = X_all.select_dtypes(include=np.number).columns.tolist()
    features_categoricas = X_all.select_dtypes(exclude=np.number).columns.tolist()

    # --- Tratamento específico para features de prêmio (NaNs devem ser 0) ---
    prize_related_features = [
        'Valor_Acumulado',
        'Premio_Por_Ganhador_6_acertos',
        'Premio_Por_Ganhador_5_acertos',
        'Premio_Por_Ganhador_4_acertos',
        'Valor_Acumulado_SMA_10', 'Valor_Acumulado_SMA_20', 'Valor_Acumulado_RSI_14', 'Valor_Acumulado_Stoch_K_14', 'Valor_Acumulado_Stoch_D_3',
        'Premio_Por_Ganhador_6_acertos_SMA_10', 'Premio_Por_Ganhador_6_acertos_SMA_20', 'Premio_Por_Ganhador_6_acertos_RSI_14', 'Premio_Por_Ganhador_6_acertos_Stoch_K_14', 'Premio_Por_Ganhador_6_acertos_Stoch_D_3',
        'Premio_Por_Ganhador_5_acertos_SMA_10', 'Premio_Por_Ganhador_5_acertos_SMA_20', 'Premio_Por_Ganhador_5_acertos_RSI_14', 'Premio_Por_Ganhador_5_acertos_Stoch_K_14', 'Premio_Por_Ganhador_5_acertos_Stoch_D_3',
        'Premio_Por_Ganhador_4_acertos_SMA_10', 'Premio_Por_Ganhador_4_acertos_SMA_20', 'Premio_Por_Ganhador_4_acertos_RSI_14', 'Premio_Por_Ganhador_4_acertos_Stoch_K_14', 'Premio_Por_Ganhador_4_acertos_Stoch_D_3',
    ]

    for col in prize_related_features:
        if col in X_all.columns and X_all[col].isnull().any():
            X_all.loc[:, col] = X_all[col].fillna(0)
            logging.warning(f"⚠️ NaNs na feature de prêmio '{col}' preenchidos com 0 (zero).")
    
    # Remover as features de prêmio da lista de features numéricas para evitar duplo preenchimento
    features_numericas = [col for col in features_numericas if col not in prize_related_features]

    # --- Tratamento de valores infinitos e clipping para as *outras* features numéricas ---
    for col in features_numericas:
        # Substituir infinitos por NaN
        # O aviso "Valores infinitos na feature numérica 'Entropia_Amostral_Janela' substituídos por NaN"
        # indica que esta etapa está funcionando conforme o esperado para lidar com 'inf's.
        # A presença de 'inf's em features como entropia geralmente aponta para um problema
        # na *geração* da feature (ex: log de zero, divisão por zero em módulos anteriores como
        # Machine_Learning_analise_entropia.py). Idealmente, a causa raiz deveria ser investigada
        # e corrigida nesses módulos para evitar a geração de 'inf's.
        if np.isinf(X_all[col]).any():
            X_all.loc[:, col] = X_all[col].replace([np.inf, -np.inf], np.nan)
            logging.warning(f"⚠️ Valores infinitos na feature numérica '{col}' substituídos por NaN. (Investigar origem no módulo de geração da feature).")

        # Preencher NaNs (que agora incluem os antigos infinitos) com a média
        if X_all[col].isnull().any():
            mean_val = X_all[col].mean()
            if np.isnan(mean_val): # Se a coluna for toda NaN (ou toda inf e convertida para NaN)
                X_all.loc[:, col] = X_all[col].fillna(0) # Preenche com 0 se a média for NaN
                logging.warning(f"⚠️ Coluna numérica '{col}' estava completamente NaN. Preenchida com 0.")
            else:
                X_all.loc[:, col] = X_all[col].fillna(mean_val)
                logging.warning(f"⚠️ NaNs preenchidos na feature numérica '{col}' com a média.")
        
        # Clipping de valores extremos para evitar "value too large for float32"
        # Define limites razoáveis. Ajuste conforme a distribuição real dos seus dados.
        # Por exemplo, entre -1e10 e 1e10.
        max_val = 1e10  # Exemplo de limite superior
        min_val = -1e10 # Exemplo de limite inferior
        if (X_all[col] > max_val).any() or (X_all[col] < min_val).any():
            X_all.loc[:, col] = np.clip(X_all[col], min_val, max_val)
            logging.warning(f"⚠️ Valores extremos na feature numérica '{col}' foram clipados entre {min_val} e {max_val}.")

    # Para features categóricas, preencher NaNs com um valor 'Missing'
    for col in features_categoricas:
        if X_all[col].isnull().any():
            X_all.loc[:, col] = X_all[col].fillna('Missing') # Usar .loc para evitar SettingWithCopyWarning
            logging.warning(f"⚠️ NaNs preenchidos na feature categórica '{col}' com 'Missing'.")

    # --- NOVO: Verificação final e tratamento de NaNs/Infs para garantir que não restem ---
    # Este é um passo de segurança extra para garantir que NENHUM NaN ou Inf permaneça
    # após todo o processamento, antes de passar para o modelo.
    for col in X_all.columns:
        if pd.api.types.is_numeric_dtype(X_all[col]):
            if X_all[col].isnull().any():
                X_all.loc[:, col] = X_all[col].fillna(0)
                logging.warning(f"🚨 ATENÇÃO: NaNs persistiram na feature numérica '{col}' após processamento. Forçado a 0.")
            if np.isinf(X_all[col]).any():
                X_all.loc[:, col] = X_all[col].replace([np.inf, -np.inf], 0)
                logging.warning(f"🚨 ATENÇÃO: Infinitos persistiram na feature numérica '{col}' após processamento. Forçado a 0.")
            # Converter para float64 para maior precisão e compatibilidade com modelos
            X_all.loc[:, col] = X_all[col].astype(np.float64)


    X = X_all # X agora contém todas as features numéricas e categóricas limpas
    y = df_meta['Modelo_Utilizado'] # O modelo que foi escolhido/utilizado na avaliação temporal

    # Cria o pré-processador para as features
    preprocessor = ColumnTransformer(
        transformers=[
            ('num', 'passthrough', features_numericas), # Agora features_numericas não inclui as de prêmio
            ('cat', OneHotEncoder(handle_unknown='ignore'), features_categoricas)
        ],
        remainder='drop' # Descarta colunas não especificadas
    )
    
    logging.info(f"✔️ Dados preparados para meta-modelo: {X.shape[0]} amostras, {len(features_numericas) + len(features_categoricas)} features iniciais.")
    return X, y, preprocessor


def treinar_meta_modelo(X, y, preprocessor):
    """
    Treina e salva o meta-modelo de seleção.
    """
    logging.info("🧠 Treinando meta-modelo...")
    
    # Divide os dados em treino e teste
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
    
    # Cria o pipeline: pré-processamento + classificador
    meta_model_pipeline = Pipeline(steps=[
        ('preprocessor', preprocessor),
        ('classifier', RandomForestClassifier(n_estimators=100, random_state=42, class_weight='balanced')) # Usar class_weight para lidar com possível desequilíbrio
    ])
    
    meta_model_pipeline.fit(X_train, y_train)
    
    # Avalia o modelo
    y_pred = meta_model_pipeline.predict(X_test)
    accuracy = accuracy_score(y_test, y_pred)
    report = classification_report(y_test, y_pred)
    
    logging.info(f"✔️ Meta-modelo treinado com acurácia de {accuracy:.4f}")
    logging.info("\nRelatório de Classificação do Meta-modelo:\n" + report)
    
    # Salva o pipeline completo (pré-processador + modelo)
    try:
        joblib.dump(meta_model_pipeline, ARQUIVO_META_MODELO)
        logging.info(f"✔️ Meta-modelo salvo em: {ARQUIVO_META_MODELO}")
        joblib.dump(preprocessor, ARQUIVO_META_PREPROCESSADOR) # Salva o preprocessor separadamente
        logging.info(f"✔️ Pré-processador do meta-modelo salvo em: {ARQUIVO_META_PREPROCESSADOR}")
    except Exception as e:
        logging.error(f"❌ Erro ao salvar o meta-modelo ou o pré-processador: {e}")
        return None

    return meta_model_pipeline


def carregar_meta_modelo():
    """Carrega o meta-modelo de seleção previamente treinado."""
    if not os.path.exists(ARQUIVO_META_MODELO):
        logging.error(f"❌ Meta-modelo não encontrado: {ARQUIVO_META_MODELO}. Treine-o primeiro.")
        return None
    try:
        meta_model_pipeline = joblib.load(ARQUIVO_META_MODELO)
        logging.info("✔️ Meta-modelo carregado com sucesso.")
        return meta_model_pipeline
    except Exception as e:
        logging.error(f"❌ Erro ao carregar o meta-modelo: {e}")
        return None


def prever_modelo_para_novo_concurso(dados_novo_concurso: dict, meta_model_pipeline, meta_preprocessor) -> str:
    """
    Usa o meta-modelo treinado para prever qual modelo base deve ser utilizado
    para um novo concurso, baseado nas suas características.

    Args:
        dados_novo_concurso (dict): Dicionário contendo as features do novo concurso,
                                   ex: {'Valor_Acumulado': 50000000, 'Soma_Total': 180,
                                        'Regime_Acumulado': 'Regime_2', 'Modo_Operacional': 'Normal', ...}
        meta_model_pipeline: O pipeline do meta-modelo treinado.
        meta_preprocessor: O pré-processador treinado do meta-modelo.

    Returns:
        str: O nome do modelo base recomendado ('geral' ou 'regime_especial').
    """
    if meta_model_pipeline is None or meta_preprocessor is None:
        logging.error("❌ Meta-modelo ou pré-processador não carregados. Não é possível prever.")
        return "geral" # Fallback para o modelo geral

    logging.info("🔮 Predizendo o melhor modelo base para o novo concurso...")

    # Cria um DataFrame a partir do dicionário de entrada para o pré-processador
    # Garante que as colunas estejam na ordem esperada pelo pré-processador
    # e que colunas ausentes sejam tratadas como NaN (preenchidas pelo preprocessor)
    features_input = pd.DataFrame([dados_novo_concurso])

    # O pipeline já cuida do pré-processamento e da predição
    try:
        modelo_recomendado = meta_model_pipeline.predict(features_input)[0]
        logging.info(f"✔️ Meta-modelo recomenda usar o modelo: '{modelo_recomendado}'")
        return modelo_recomendado
    except Exception as e:
        logging.error(f"❌ Erro ao prever modelo para novo concurso: {e}. Usando 'geral' como fallback.")
        return "geral" # Fallback


def main():
    logging.info("\n" + "="*70)
    logging.info("🧬 Etapa V3.5: Meta-Aprendizado e Seleção Dinâmica de Modelos")
    logging.info("="*70 + "\n")

    # 1. Carregar Dados
    df_dados, df_metricas = carregar_dados_para_meta_aprendizado()
    if df_dados is None or df_metricas is None:
        logging.error("❌ Não foi possível carregar os dados necessários para o meta-aprendizado. Encerrando.")
        return

    # 2. Preparar Dados para o Meta-modelo
    X, y, preprocessor = preparar_dados_meta_modelo(df_dados, df_metricas)
    if X is None or y is None or preprocessor is None:
        logging.error("❌ Não foi possível preparar os dados para o meta-modelo. Encerrando.")
        return

    # 3. Treinar e Salvar o Meta-modelo
    meta_model_pipeline = treinar_meta_modelo(X, y, preprocessor)
    if meta_model_pipeline is None:
        logging.error("❌ O meta-modelo não foi treinado com sucesso. Encerrando.")
        return

    logging.info("✅ Etapa V3.5: Meta-Aprendizado e Seleção Dinâmica de Modelos concluída!")


if __name__ == "__main__":
    main()
