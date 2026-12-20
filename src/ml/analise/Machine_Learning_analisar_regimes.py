import pandas as pd
import numpy as np
import os
import logging

def _normalizar_dtypes_pos_pickle(_df):
    # [BUG-5 FIX] converte colunas StringDtype e Categorical para object puro,
    # evitando TypeError/LossySetitemError em pandas 2.x (ex.: Faixa_Acumulado_Entropia).
    try:
        import pandas as _pd_norm
        for _c in _df.columns:
            _dt = str(_df[_c].dtype)
            if _dt == 'string' or _dt.startswith('string') or _dt == 'category':
                _df[_c] = _df[_c].astype(object)
    except Exception:
        pass
    return _df
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.ensemble import IsolationForest # Para detecção de anomalias
from scipy.stats import ttest_ind # Para teste de diferença estatística

# Configurações de logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")

# Paths
ARQUIVO_DADOS_PROCESSADOS = os.path.join("dados_processados", "dados_final.pkl")
PASTA_RELATORIOS = "relatorios_analise" # Reutiliza a pasta para gráficos
os.makedirs(PASTA_RELATORIOS, exist_ok=True)


def carregar_dados():
    """Carrega os dados pré-processados, que agora devem incluir 'Valor_Acumulado'."""
    if not os.path.exists(ARQUIVO_DADOS_PROCESSADOS):
        logging.error(f"❌ Arquivo de dados processados não encontrado: {ARQUIVO_DADOS_PROCESSADOS}")
        return None
    df = pd.read_pickle(ARQUIVO_DADOS_PROCESSADOS)
    df = _normalizar_dtypes_pos_pickle(df)
    logging.info(f"✔️ Dados processados carregados: {df.shape[0]} linhas, {df.shape[1]} colunas.")
    return df


def detectar_limiares_acumulado(df, coluna_acumulado='Valor_Acumulado', n_quantiles=4):
    """
    Detecta limiares no Valor_Acumulado e categoriza os concursos em regimes.
    Agora retorna uma coluna numérica para o regime.
    """
    if coluna_acumulado not in df.columns:
        logging.error(f"❌ Coluna '{coluna_acumulado}' não encontrada no DataFrame para detecção de regimes.")
        return df, None

    logging.info(f"⏳ Detectando limiares para '{coluna_acumulado}' e categorizando regimes...")
    
    # Garante que a coluna é numérica
    df[coluna_acumulado] = pd.to_numeric(df[coluna_acumulado], errors='coerce')
    df.dropna(subset=[coluna_acumulado], inplace=True)

    if df.empty:
        logging.warning("⚠️ DataFrame vazio após remover NaNs na coluna de valor acumulado. Não é possível detectar regimes.")
        return df, None

    # Calcula os quantis para definir os limiares
    try:
        quantiles = pd.qcut(df[coluna_acumulado], q=n_quantiles, labels=False, retbins=True, duplicates='drop')
        df['Regime_Acumulado'] = quantiles[0] # Atribui os rótulos numéricos diretamente
        bins = quantiles[1]

        # Mapeamento de rótulos numéricos para descrições (opcional, para logs/relatórios)
        labels_map = {
            0: 'Muito Baixo',
            1: 'Baixo',
            2: 'Médio',
            3: 'Alto',
            4: 'Muito Alto'
        }
        # Ajusta o mapa de rótulos com base no número real de quantis gerados
        actual_n_quantiles = len(bins) - 1
        current_labels = [labels_map.get(i, f'Regime {i}') for i in range(actual_n_quantiles)]
        
        logging.info(f"✔️ Regimes de '{coluna_acumulado}' categorizados em {actual_n_quantiles} grupos numéricos.")
        logging.info(f"Limiares (bins): {bins}")
        logging.info(f"Distribuição dos regimes:\n{df['Regime_Acumulado'].value_counts().sort_index()}")

        return df, current_labels # Retorna o DataFrame e as descrições dos rótulos
    except Exception as e:
        logging.error(f"❌ Erro ao criar quantis para '{coluna_acumulado}': {e}. Não foi possível categorizar regimes.")
        return df, None


def detectar_anomalias_regime(df, coluna_alvo_anomalia='Soma_Total', contamination=0.05):
    """
    Detecta anomalias nos dados para identificar um 'Modo_Operacional' (Normal/Anormal).
    Retorna uma coluna numérica para o modo operacional (0=Normal, 1=Anormal).
    """
    logging.info(f"⏳ Detectando anomalias na coluna '{coluna_alvo_anomalia}' para definir o Modo_Operacional...")

    if df.empty or coluna_alvo_anomalia not in df.columns:
        logging.warning(f"⚠️ DataFrame vazio ou coluna '{coluna_alvo_anomalia}' ausente. Não é possível detectar anomalias.")
        df['Modo_Operacional'] = np.nan # Garante a coluna, mesmo que vazia
        return df

    # Seleciona features numéricas para a detecção de anomalias
    # Exclui colunas que são IDs ou já são resultados de categorização
    features_para_anomalia = df.select_dtypes(include=np.number).columns.tolist()
    excluded_features = ['Concurso', 'Regime_Acumulado', 'Regime_Entropia_Numerico'] # Excluir colunas de ID ou já categorizadas
    features_para_anomalia = [f for f in features_para_anomalia if f not in excluded_features]

    if not features_para_anomalia:
        logging.warning("⚠️ Nenhuma feature numérica adequada encontrada para detecção de anomalias. Coluna 'Modo_Operacional' será preenchida com 0 (Normal).")
        df['Modo_Operacional'] = 0 # Assume tudo como Normal
        return df

    X = df[features_para_anomalia].copy()
    X.fillna(X.median(numeric_only=True), inplace=True) # Preenche NaNs com a mediana
    
    if X.isnull().any().any():
        logging.warning("⚠️ Ainda existem NaNs nas features após preenchimento. Isso pode afetar a detecção de anomalias.")

    try:
        model = IsolationForest(contamination=contamination, random_state=42)
        # O fit_predict retorna -1 para anomalias e 1 para inliers
        df['Modo_Operacional'] = model.fit_predict(X)
        # Mapeia para 0 (Normal) e 1 (Anormal)
        df['Modo_Operacional'] = df['Modo_Operacional'].map({1: 0, -1: 1}) # 1 (inlier) -> 0 (Normal), -1 (outlier) -> 1 (Anormal)
        
        logging.info(f"✔️ Detecção de anomalias concluída. Distribuição do Modo_Operacional:\n{df['Modo_Operacional'].value_counts()}")
        return df
    except Exception as e:
        logging.error(f"❌ Erro ao executar IsolationForest para detecção de anomalias: {e}. Coluna 'Modo_Operacional' será preenchida com 0 (Normal).")
        df['Modo_Operacional'] = 0 # Fallback para tudo como Normal
        return df


def comparar_regimes_estatisticos(df):
    """
    Compara estatísticas chave entre os diferentes regimes de Valor_Acumulado
    e modos operacionais (Normal/Anormal).
    """
    logging.info("⏳ Comparando estatísticas entre regimes e modos operacionais...")

    features_para_comparacao = [
        'Soma_Total', 'Media', 'Qtd_Pares', 'Qtd_Impares',
        'Valor_Acumulado', 'Premio_Por_Ganhador_6_acertos',
        'Entropia_Frequencia_Janela', 'Pos_3D_Densidade_Media',
        'Score_Simetria_Rotacional', 'Score_Entrelaçamento_Quantico',
        'Score_Dimensao_Fractal', 'Score_Coerencia_Padrao_Lunar'
    ]
    
    # Filtra as features que realmente existem no DataFrame e são numéricas
    existing_numeric_features = [
        f for f in features_para_comparacao 
        if f in df.columns and pd.api.types.is_numeric_dtype(df[f])
    ]

    if 'Regime_Acumulado' in df.columns and not df['Regime_Acumulado'].isnull().all():
        logging.info("\n--- Estatísticas por Regime de Valor Acumulado ---")
        for regime_num in sorted(df['Regime_Acumulado'].unique()):
            subset = df[df['Regime_Acumulado'] == regime_num]
            if not subset.empty:
                logging.info(f"\nRegime Numérico: {regime_num}")
                for feature in existing_numeric_features:
                    logging.info(f"  {feature}: Média={subset[feature].mean():.2f}, Mediana={subset[feature].median():.2f}, Std={subset[feature].std():.2f}")
            else:
                logging.info(f"\nRegime Numérico: {regime_num} - Sem dados.")
    else:
        logging.warning("⚠️ Coluna 'Regime_Acumulado' não encontrada ou vazia para comparação de regimes.")

    if 'Modo_Operacional' in df.columns and not df['Modo_Operacional'].isnull().all():
        logging.info("\n--- Estatísticas por Modo Operacional (0=Normal, 1=Anormal) ---")
        
        normal_data = df[df['Modo_Operacional'] == 0]
        anormal_data = df[df['Modo_Operacional'] == 1]

        if not normal_data.empty:
            logging.info("\nModo Operacional: Normal (0)")
            for feature in existing_numeric_features:
                logging.info(f"  {feature}: Média={normal_data[feature].mean():.2f}, Mediana={normal_data[feature].median():.2f}, Std={normal_data[feature].std():.2f}")
        else:
            logging.warning("⚠️ Sem dados para 'Modo_Operacional' == Normal.")

        if not anormal_data.empty:
            logging.info("\nModo Operacional: Anormal (1)")
            for feature in existing_numeric_features:
                logging.info(f"  {feature}: Média={anormal_data[feature].mean():.2f}, Mediana={anormal_data[feature].median():.2f}, Std={anormal_data[feature].std():.2f}")
        else:
            logging.warning("⚠️ Sem dados para 'Modo_Operacional' == Anormal.")

        # Teste t de Student para comparar médias (exemplo para Soma_Total)
        if not normal_data.empty and not anormal_data.empty and 'Soma_Total' in existing_numeric_features:
            try:
                ttest_result = ttest_ind(normal_data['Soma_Total'].dropna(), anormal_data['Soma_Total'].dropna(), equal_var=False)
                logging.info(f"\nTeste t (Soma_Total) entre Normal e Anormal: p-value={ttest_result.pvalue:.4f}")
                if ttest_result.pvalue < 0.05:
                    logging.info("  (Diferença estatisticamente significativa na Soma_Total entre modos)")
                else:
                    logging.info("  (Nenhuma diferença estatisticamente significativa na Soma_Total entre modos)")
            except ValueError as e:
                logging.warning(f"⚠️ Não foi possível realizar o teste t para Soma_Total: {e}. Verifique se há valores suficientes para comparação.")
        else:
            logging.warning("⚠️ Dados 'Normal' ou 'Anormal' insuficientes ou ausentes para comparação estatística.")
    else:
        logging.warning("⚠️ Coluna 'Modo_Operacional' não encontrada para comparação de modos.")


def main():
    logging.info("\n" + "="*70)
    logging.info("💰 Etapa V3.4: Análise de Regimes Estatísticos por Valor Acumulado") # Atualiza para V3.4
    logging.info("="*70 + "\n")

    df = carregar_dados()
    if df is None or df.empty:
        return

    # 1. Detectar Limiares e Categorizar Regimes (baseado em Valor_Acumulado)
    df_com_regimes, labels_regimes = detectar_limiares_acumulado(df)
    if df_com_regimes is None:
        return

    # 2. Detectar Anomalias para identificar Modo Operacional (Normal/Anormal)
    df_final_regimes = detectar_anomalias_regime(df_com_regimes)

    # 3. Comparar Estatísticas entre Regimes e Modos Operacionais
    comparar_regimes_estatisticos(df_final_regimes)

    # Opcional: Salvar o DataFrame atualizado com 'Regime_Acumulado' e 'Modo_Operacional'
    # para que o meta-aprendizado e outros módulos possam usá-lo.
    try:
        df_final_regimes.to_pickle(ARQUIVO_DADOS_PROCESSADOS)
        logging.info(f"💾 DataFrame atualizado com 'Regime_Acumulado' e 'Modo_Operacional' salvo em: {ARQUIVO_DADOS_PROCESSADOS}")
    except Exception as e:
        logging.error(f"❌ Erro ao salvar o DataFrame após análise de regimes: {e}")

    logging.info("\n" + "="*70)
    logging.info("✅ Análise de Regimes Estatísticos CONCLUÍDA!")
    logging.info("="*70 + "\n")


if __name__ == "__main__":
    main()
