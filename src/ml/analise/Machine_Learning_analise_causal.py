# Machine_Learning_analise_causal.py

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
#from statsmodels.tsa.stattools import grangercausalitytests
from statsmodels.tsa.stattools import grangercausalitytests
import matplotlib.pyplot as plt
import seaborn as sns

# Configurações de logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")

# Paths
ARQUIVO_DADOS_PROCESSADOS = os.path.join("dados_processados", "dados_final.pkl")
PASTA_RELATORIOS_CAUSALIDADE = "relatorios_causalidade"
os.makedirs(PASTA_RELATORIOS_CAUSALIDADE, exist_ok=True)
ARQUIVO_RESULTADOS_CAUSALIDADE = os.path.join(PASTA_RELATORIOS_CAUSALIDADE, "granger_causality_results.txt")

def carregar_dados():
    """Carrega os dados pré-processados."""
    if not os.path.exists(ARQUIVO_DADOS_PROCESSADOS):
        logging.error(f"❌ Arquivo de dados processados não encontrado: {ARQUIVO_DADOS_PROCESSADOS}")
        return None
    df = pd.read_pickle(ARQUIVO_DADOS_PROCESSADOS)
    df = _normalizar_dtypes_pos_pickle(df)
    logging.info(f"✔️ Dados processados carregados: {df.shape[0]} linhas, {df.shape[1]} colunas.")
    return df

def executar_granger_causality(df, feature_cols, target_col, max_lags=5):
    """
    Executa testes de causalidade de Granger entre múltiplas features e uma coluna alvo.
    Assume que o DataFrame está ordenado temporalmente.

    Args:
        df (pd.DataFrame): DataFrame com os dados.
        feature_cols (list): Lista de nomes das colunas de features a serem testadas.
        target_col (str): Nome da coluna alvo.
        max_lags (int): Número máximo de lags a serem considerados.
    """
    logging.info(f"⏳ Iniciando testes de Causalidade de Granger para a variável alvo: '{target_col}'...")

    results_summary = [] # Para armazenar um resumo para exibição no final

    # 1. Certifica-se que as colunas existem e são numéricas
    required_cols = feature_cols + [target_col]
    missing_cols = [col for col in required_cols if col not in df.columns]
    if missing_cols:
        logging.error(f"❌ Colunas faltando no DataFrame: {missing_cols}. Não é possível prosseguir com Granger Causality.")
        return None

    # Converte todas as colunas para numérico e remove NaNs resultantes
    for col in required_cols:
        if not pd.api.types.is_numeric_dtype(df[col]):
            logging.warning(f"⚠️ Coluna '{col}' não é numérica. Tentando converter para numérico...")
            df[col] = pd.to_numeric(df[col], errors='coerce')
    df_clean = df[required_cols].dropna()

    if df_clean.empty or len(df_clean) <= max_lags: # Precisa de observações suficientes
        logging.warning(f"⚠️ DataFrame muito pequeno após limpeza para executar Granger Causality com {max_lags} lags. Mínimo necessário: mais de {max_lags} observações. Atuais: {len(df_clean)}.")
        return None

    # 2. Diferenciação para Estacionariedade (CRÍTICO para Granger Causality)
    # df.diff() calcula a diferença entre uma linha e a anterior.
    # .dropna() remove a primeira linha que será NaN após a diferenciação.
    # Se suas séries já são estacionárias, a diferenciação excessiva pode gerar problemas.
    # Uma análise mais profunda envolveria testes de raiz unitária (ex: ADF test)
    # para determinar se a diferenciação é necessária.
    df_diff = df_clean.diff().dropna()

    if df_diff.empty:
        logging.error("❌ DataFrame vazio após diferenciação. Não é possível executar Granger Causality.")
        return None

    with open(ARQUIVO_RESULTADOS_CAUSALIDADE, "w", encoding="utf-8") as f:
        f.write(f"Resultados dos Testes de Causalidade de Granger para a variável alvo: '{target_col}'\n")
        f.write("="*80 + "\n\n")

        for feature in feature_cols:
            if feature == target_col:
                continue # Não testar causalidade de uma variável em si mesma

            logging.info(f"Testando se '{feature}' Granger-causa '{target_col}'...")
            try:
                # O teste de Granger Causality espera (variável_dependente, variável_independente)
                # Queremos testar se feature (X) causa target (Y), então a ordem é (Y, X)
                # DataFrame de entrada para grangercausalitytests deve ter a variável dependente na primeira coluna e a independente na segunda.
                data_for_test = df_diff[[target_col, feature]]

                # Garante que o número de lags não excede o número de observações disponíveis - 1
                effective_max_lags = min(max_lags, len(data_for_test) // 2 - 1)
                if effective_max_lags <= 0:
                    logging.warning(f"Não há lags suficientes para testar '{feature}' -> '{target_col}'. Mínimo: {len(data_for_test) // 2 -1}. Pulando.")
                    f.write(f"  Não há lags suficientes para testar '{feature}' -> '{target_col}'. Pulando.\n\n")
                    continue

                test_result = grangercausalitytests(data_for_test, effective_max_lags, verbose=False)

                f.write(f"--- Teste: '{feature}' Granger-causa '{target_col}' ---\n")
                f.write(f"Número máximo de lags testados: {effective_max_lags}\n")

                # Analisa os resultados para cada lag
                for lag in range(1, effective_max_lags + 1):
                    # O teste_result é um dicionário onde a chave é o lag
                    # Dentro de cada lag, há uma tupla com estatísticas do teste.
                    # A estatística F-test e o p-value associado estão no primeiro elemento da tupla (índice 0),
                    # e dentro dele, no quarto elemento (índice 3) para o p-value.
                    p_value = test_result[lag][0]['ssr_ftest'][1]
                    f_statistic = test_result[lag][0]['ssr_ftest'][0]
                    significant = "SIM" if p_value < 0.05 else "NÃO" # Nível de significância comum de 5%

                    results_summary.append({
                        "Causa_Potencial": feature,
                        "Efeito_Alvo": target_col,
                        "Lag": lag,
                        "F-Statistic": f_statistic,
                        "P-Value": p_value,
                        "Significativo (p<0.05)": significant
                    })
                    f.write(f"  Lag {lag}: F-Statistic={f_statistic:.4f}, P-Value={p_value:.4f} (Significativo: {significant})\n")
                f.write("\n")

            except ValueError as ve:
                logging.error(f"❌ Erro de valor ao executar Granger Causality para '{feature}' -> '{target_col}': {ve}. Verifique se há variância suficiente nos dados.")
                f.write(f"  Erro de valor: {ve}\n\n")
            except Exception as e:
                logging.error(f"❌ Erro inesperado ao executar Granger Causality para '{feature}' -> '{target_col}': {e}")
                f.write(f"  Erro inesperado: {e}\n\n")

    logging.info(f"✅ Testes de Causalidade de Granger concluídos. Resultados detalhados salvos em: {ARQUIVO_RESULTADOS_CAUSALIDADE}")
    return pd.DataFrame(results_summary)


def main():
    logging.info("\n" + "="*70)
    logging.info("🧠 Etapa V4: Análise de Inferência Causal (Granger Causality)")
    logging.info("="*70 + "\n")

    df = carregar_dados()
    if df is None or df.empty:
        return

    # Garante que o DataFrame está ordenado por 'Concurso' para a análise temporal.
    # Isso é fundamental para testes de causalidade em séries temporais.
    if 'Concurso' in df.columns:
        df = df.sort_values(by='Concurso').reset_index(drop=True)
    else:
        logging.warning("⚠️ Coluna 'Concurso' não encontrada. A ordenação temporal pode estar incorreta, o que afeta a validade da Causalidade de Granger.")

    # Definir a coluna alvo para a qual queremos testar a causalidade.
    # Exemplo: 'Soma_Total' (se os padrões passados da soma total influenciam a soma futura)
    # Ou 'Alvo' se você tiver uma variável binária de sucesso/falha do sorteio.
    target_variable = 'Soma_Total' 

    # Definir as features que são potenciais "causas".
    # Adapte esta lista com as colunas que representam os "padrões" que você quer testar.
    # Certifique-se de que estas colunas são numéricas e relevantes para sua análise.
    candidate_features = [
        'Qtd_Pares', # Exemplo: Quantidade de números pares
        'Soma_Total', # Testar se a Soma_Total passada causa a Soma_Total futura (auto-regressivo)
        # Adicione aqui outras features que você extraiu e julga relevantes
        # Ex: 'X_EspiralDourada', 'X_Rotacao_Espiral_Local', 'X_Salto_Fibo_Matriz',
        #     'X_Onda_Coluna_Phi', 'X_Tensao_Harmonica_Faixas'
        # IMPORTANTE: Assegure-se de que estas colunas existam no seu dados_final.pkl
        # e que sejam valores numéricos.
    ]

    # Filtra as colunas candidatas para garantir que existam no DataFrame e sejam numéricas
    actual_features = [f for f in candidate_features if f in df.columns and pd.api.types.is_numeric_dtype(df[f])]
    
    # Remove a variável alvo da lista de features para evitar testar causalidade da variável em si mesma,
    # a menos que seja especificamente para modelagem auto-regressiva, o que o teste já faz implicitamente.
    if target_variable in actual_features:
        actual_features.remove(target_variable)

    if not actual_features:
        logging.error("❌ Nenhuma feature numérica válida encontrada para realizar a análise de causalidade. Verifique 'candidate_features' e seu DataFrame.")
        return

    # Executa o teste de Causalidade de Granger
    df_results = executar_granger_causality(df, actual_features, target_variable, max_lags=5)

    if df_results is not None and not df_results.empty:
        logging.info("\nSumário dos resultados de Causalidade de Granger (apenas p-values significativos < 0.05):")
        # Exibe apenas os resultados significativos
        significant_results = df_results[df_results['Significativo (p<0.05)'] == 'SIM']
        if not significant_results.empty:
            logging.info(significant_results.to_string(index=False))
            # Opcional: Salvar resultados significativos em um CSV também
            caminho_csv_significativos = os.path.join(PASTA_RELATORIOS_CAUSALIDADE, "granger_causality_significant_results.csv")
            significant_results.to_csv(caminho_csv_significativos, index=False)
            logging.info(f"✅ Resultados significativos salvos em: {caminho_csv_significativos}")
        else:
            logging.info("Nenhum resultado de causalidade de Granger foi considerado significativo (p < 0.05).")
    else:
        logging.info("Não foi possível gerar um sumário de resultados ou a execução falhou.")

if __name__ == "__main__":
    main()