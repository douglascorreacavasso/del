# Machine_Learning_detectar_periodos.py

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
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
import matplotlib.pyplot as plt
import seaborn as sns

# Importar a biblioteca ruptures para detecção de pontos de mudança
try:
    import ruptures as rpt
    _HAS_RUPTURES = True
except Exception:
    rpt = None
    _HAS_RUPTURES = False
    import logging as _lg; _lg.warning('ruptures ausente — parte do script sera pulada (nao critico)')


# Configurações de logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")

# Paths
ARQUIVO_DADOS_PROCESSADOS = os.path.join("dados_processados", "dados_final.pkl")
PASTA_RELATORIOS = "relatorios_analise" # Reutiliza a pasta para gráficos
os.makedirs(PASTA_RELATORIOS, exist_ok=True)


def carregar_dados():
    """Carrega os dados pré-processados."""
    if not os.path.exists(ARQUIVO_DADOS_PROCESSADOS):
        logging.error(f"❌ Arquivo de dados processados não encontrado: {ARQUIVO_DADOS_PROCESSADOS}")
        return None
    df = pd.read_pickle(ARQUIVO_DADOS_PROCESSADOS)
    df = _normalizar_dtypes_pos_pickle(df)
    logging.info(f"✔️ Dados processados carregados: {df.shape[0]} linhas, {df.shape[1]} colunas.")
    return df


def analisar_comportamento_temporal_numeros(df):
    """
    Analisa a evolução temporal de cada número individualmente.
    Pode revelar quando certos números entram ou saem de "períodos ativos".
    """
    logging.info("📈 Analisando comportamento temporal de números individuais...")

    # Assumindo que N1 a N6 são as colunas dos números sorteados
    numeros_cols = [f'N{i}' for i in range(1, 7)]
    
    # Verificar se as colunas N1-N6 existem e são numéricas
    existing_numeros_cols = [col for col in numeros_cols if col in df.columns and pd.api.types.is_numeric_dtype(df[col])]

    if not existing_numeros_cols:
        logging.warning("⚠️ Colunas N1-N6 não encontradas ou não numéricas para análise de números individuais.")
        return

    plt.figure(figsize=(15, 10))
    for col in existing_numeros_cols:
        plt.plot(df['Concurso'], df[col], marker='o', linestyle='-', markersize=2, alpha=0.6, label=col)

    plt.title("Evolução dos Números Sorteados por Concurso")
    plt.xlabel("Concurso")
    plt.ylabel("Número")
    plt.grid(True, linestyle='--', alpha=0.7)
    plt.legend(title="Números", loc="upper left", bbox_to_anchor=(1,1))
    plt.tight_layout()
    caminho_grafico = os.path.join(PASTA_RELATORIOS, "evolucao_numeros_temporais.png")
    plt.savefig(caminho_grafico)
    plt.close()
    logging.info(f"📈 Gráfico de evolução temporal dos números salvo: {caminho_grafico}")


def detectar_ciclos_sazonais_v2(df, colunas_alvo=['Soma_Total', 'Qtd_Pares', 'Media']):
    """
    Tenta detectar ciclos em colunas específicas usando o Concurso como proxy para o tempo.
    Para a Mega-Sena, com concursos em dias irregulares, a decomposição sazonal tradicional
    (seasonal_decompose) com um 'period' fixo é desafiadora.
    Esta função se focará em tendências e possíveis ciclos mais amplos usando médias móveis.
    """
    logging.info("📊 Detectando tendências e possíveis ciclos em features (abordagem para dados irregulares)...")
    
    for col in colunas_alvo:
        if col in df.columns and pd.api.types.is_numeric_dtype(df[col]):
            ts_data = df.set_index('Concurso')[col].dropna()

            if len(ts_data) > 10: # Mínimo de dados para médias móveis
                plt.figure(figsize=(12, 6))
                plt.plot(ts_data, label='Original')
                
                # Média móvel para suavizar a tendência
                rolling_mean_period = 5 # Ex: média dos últimos 5 concursos
                if len(ts_data) >= rolling_mean_period:
                    plt.plot(ts_data.rolling(window=rolling_mean_period).mean(), label=f'Média Móvel ({rolling_mean_period} Concursos)', color='orange')
                
                plt.title(f"Comportamento Temporal de '{col}'")
                plt.xlabel("Concurso")
                plt.ylabel(col)
                plt.legend()
                plt.grid(True, linestyle='--', alpha=0.7)
                caminho_grafico = os.path.join(PASTA_RELATORIOS, f"comportamento_temporal_{col}.png")
                plt.savefig(caminho_grafico)
                plt.close()
                logging.info(f"📈 Gráfico de comportamento temporal para '{col}' salvo: {caminho_grafico}")
            else:
                logging.warning(f"⚠️ Dados insuficientes para análise de comportamento temporal em '{col}'.")
        else:
            logging.warning(f"⚠️ Coluna '{col}' não encontrada ou não numérica para análise temporal.")
    
    logging.info("✔️ Análise de tendências e ciclos concluída.")


def detectar_pontos_mudanca(df, colunas_alvo=['Soma_Total', 'Media', 'Qtd_Pares'], n_bkps=3):
    """
    Detecta pontos de mudança em séries temporais de colunas alvo usando o algoritmo Pelt.
    Estes pontos indicam onde as propriedades estatísticas da série mudaram.
    """
    logging.info(f"🔍 Detectando pontos de mudança em features chave (o algoritmo Pelt determinará o número ótimo)...")
    
    for col in colunas_alvo:
        if col in df.columns and pd.api.types.is_numeric_dtype(df[col]):
            signal = df[col].dropna().values
            if len(signal) > 2: # Mínimo de dados para detecção (Pelt precisa de pelo menos 2 pontos para 1 breakpoint)
                try:
                    # Usamos o algoritmo Pelt com custo L2 para detecção de pontos de mudança
                    # O número de pontos de mudança é determinado automaticamente pelo algoritmo Pelt
                    # com base em um critério de penalidade interno.
                    # O argumento 'n_bkps' foi removido da chamada de predict para evitar o erro.
                    if not _HAS_RUPTURES:
                        logging.warning("ruptures ausente — pulando pontos de mudanca desta feature.")
                        continue
                    algo = rpt.Pelt(model="l2", jump=1, min_size=1).fit(signal)
                    bkps = algo.predict(pen=10)  # FIX: ruptures exige pen= # REMOVIDO: n_bkps=n_bkps
                    
                    # Os pontos de mudança são os índices dos dados.
                    # Convertemos para os valores de 'Concurso' para plotagem.
                    bkps_concurso_indices = []
                    for b in bkps:
                        if b > 0 and b <= len(df): # Garante que o índice é válido para o DataFrame original
                            bkps_concurso_indices.append(df.iloc[b-1]['Concurso'])
                        elif b == 0 and not df.empty: # Caso o ponto de mudança seja no início da série
                            bkps_concurso_indices.append(df.iloc[0]['Concurso'])
                    
                    if not bkps_concurso_indices:
                        logging.warning(f"⚠️ Nenhum ponto de mudança detectado para '{col}' com o algoritmo Pelt.")
                        continue # Pula a plotagem se não houver breakpoints

                    logging.info(f"✔️ Pontos de mudança detectados para '{col}': {bkps_concurso_indices} (Total: {len(bkps)}).")

                    plt.figure(figsize=(14, 7))
                    plt.plot(df['Concurso'], df[col], label=f'{col} Original')
                    plt.title(f"Detecção de Pontos de Mudança em '{col}' (Pelt)")
                    plt.xlabel("Concurso")
                    plt.ylabel(col)
                    plt.grid(True, linestyle='--', alpha=0.7)

                    # Plotar linhas verticais nos pontos de mudança detectados
                    for i, bkp_concurso in enumerate(bkps_concurso_indices):
                        plt.axvline(x=bkp_concurso, color='red', linestyle='--', lw=2, label='Ponto de Mudança' if i == 0 else "")
                    
                    plt.legend()
                    caminho_grafico = os.path.join(PASTA_RELATORIOS, f"pontos_mudanca_{col}.png")
                    plt.savefig(caminho_grafico)
                    plt.close()
                    logging.info(f"📈 Gráfico de pontos de mudança para '{col}' salvo: {caminho_grafico}")
                except Exception as e:
                    logging.warning(f"⚠️ Não foi possível detectar pontos de mudança para '{col}': {e}")
            else:
                logging.warning(f"⚠️ Dados insuficientes para detecção de pontos de mudança em '{col}'. Mínimo necessário: 3 dados.")
        else:
            logging.warning(f"⚠️ Coluna '{col}' não encontrada ou não numérica para detecção de pontos de mudança.")

    logging.info("✔️ Detecção de pontos de mudança concluída.")


def encontrar_agrupamentos_kmeans(df, n_clusters=3):
    """
    Usa KMeans para encontrar agrupamentos em features numéricas.
    Isso pode revelar "clusters" ou "regimes" estatísticos distintos nos dados.
    """
    logging.info(f"📊 Encontrando agrupamentos com KMeans (k={n_clusters})...")
    
    # Selecionar features numéricas para clustering
    # Excluir 'Concurso', 'Data_Sorteio', 'Resultado' e 'Alvo' que não são features para clustering de padrões
    features_for_clustering = df.select_dtypes(include=np.number).columns.tolist()
    
    cols_to_exclude_from_clustering = ['Concurso', 'Alvo'] 
    if 'Data' in df.columns: # Usar 'Data' agora que padronizamos
        cols_to_exclude_from_clustering.append('Data')
    
    features_for_clustering = [col for col in features_for_clustering if col not in cols_to_exclude_from_clustering]

    if not features_for_clustering:
        logging.error("❌ Nenhuma coluna numérica válida encontrada para clustering.")
        return None

    X_clustering = df[features_for_clustering].dropna()
    
    if X_clustering.empty:
        logging.warning("⚠️ DataFrame para clustering está vazio após remover NaNs.")
        return None

    # Escalonar os dados antes do clustering
    scaler = StandardScaler()
    scaled_features = scaler.fit_transform(X_clustering)

    try:
        kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10) # n_init para evitar warning
        # FIX: dropna() em X_clustering reduz tamanho. Cluster_Padrao precisa

        #      ser atribuido somente nos indices presentes em X_clustering.

        df['Cluster_Padrao'] = np.nan

        df.loc[X_clustering.index, 'Cluster_Padrao'] = kmeans.fit_predict(scaled_features) # Renomeado para evitar conflito
        logging.info("✔️ Agrupamentos KMeans encontrados e adicionados ao DataFrame.")

        # Visualizar os clusters em um gráfico de dispersão 2D ou 3D se tiver poucas features
        # Para muitas features, pairplot ou TSNE/PCA para reduzir dimensão e plotar
        num_features_to_plot = min(len(features_for_clustering), 2) # Plotar 2 features para visualização simples
        if num_features_to_plot == 2:
            plt.figure(figsize=(10, 8))
            sns.scatterplot(x=features_for_clustering[0], y=features_for_clustering[1], hue='Cluster_Padrao', palette='viridis', data=df)
            plt.title(f"Clusters de Jogos (KMeans, k={n_clusters})")
            caminho_grafico = os.path.join(PASTA_RELATORIOS, "clusters_kmeans_2d.png")
            plt.savefig(caminho_grafico)
            plt.close()
            logging.info(f"📈 Gráfico de clusters 2D salvo: {caminho_grafico}")
        elif num_features_to_plot > 2:
            # Para mais de 2 features, um pairplot ainda é útil para uma amostra
            # Limitar o número de variáveis para o pairplot para evitar sobrecarga visual
            sns.pairplot(df.sample(min(500, len(df))), vars=features_for_clustering[:min(len(features_for_clustering), 5)], hue='Cluster_Padrao', palette='viridis')
            plt.suptitle(f"Clusters de Jogos (KMeans, k={n_clusters}) - Amostra", y=1.02)
            caminho_grafico = os.path.join(PASTA_RELATORIOS, "clusters_kmeans_pairplot.png")
            plt.savefig(caminho_grafico)
            plt.close()
            logging.info(f"📈 Gráfico de clusters (pairplot) salvo: {caminho_grafico}")

        # Contar a distribuição dos clusters
        logging.info("\nDistribuição dos clusters de padrão:")
        logging.info(df['Cluster_Padrao'].value_counts().sort_index().to_string())

        return df # Retorna o DataFrame com a nova coluna de cluster

    except Exception as e:
        logging.error(f"❌ Erro ao executar KMeans: {e}")
        return None


def main():
    logging.info("\n" + "="*70)
    logging.info("🔬 Etapa V2.2: Detecção de Períodos Ocultos e Padrões Temporais")
    logging.info("="*70 + "\n")

    df = carregar_dados()
    if df is None or df.empty:
        return

    # 1. Análise de Comportamento Temporal de Números Individuais
    analisar_comportamento_temporal_numeros(df)

    # 2. Detecção de Tendências e Possíveis Ciclos em Features (ajustado para dados irregulares)
    detectar_ciclos_sazonais_v2(df)

    # 3. Detecção de Pontos de Mudança (Change Point Detection)
    # n_bkps = número de pontos de mudança a serem encontrados
    detectar_pontos_mudanca(df, n_bkps=3) 

    # 4. Encontrar Agrupamentos (Clusters de Padrão)
    df_com_clusters = encontrar_agrupamentos_kmeans(df, n_clusters=3)
    # Você pode optar por salvar este df_com_clusters para uso futuro,
    # por exemplo, para que 'analisar_regimes.py' possa usar os clusters detectados.


    logging.info("✅ Etapa V2.2: Detecção de Períodos e Padrões Concluída!")


if __name__ == "__main__":
    main()
