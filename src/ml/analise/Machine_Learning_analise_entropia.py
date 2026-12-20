# Machine_Learning_analise_entropia.py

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
from collections import Counter # Para contar ocorrências de números
import math # Para log2 na entropia

try:
    import nolds
    _HAS_NOLDS = True
except Exception:
    nolds = None
    _HAS_NOLDS = False
    import logging as _lg; _lg.warning('nolds ausente — parte do script sera pulada (nao critico)')
print(hasattr(nolds, "perm_entropy"))  # Deve retornar True

# Novas importações para entropias avançadas e autocorrelação
try:
    import nolds # Para Entropia de Permutação e Entropia Amostral
    from scipy.signal import welch # Para Entropia Espectral
    from scipy.stats import entropy as scipy_entropy # Para generalizar Shannon, Tsallis, Renyi
    from statsmodels.graphics.tsaplots import plot_acf # Para autocorrelação
except ImportError:
    logging.warning("⚠️ Algumas bibliotecas (nolds, scipy, statsmodels) não encontradas. Algumas análises de entropia avançadas podem não funcionar.")
    nolds = None
    welch = None
    scipy_entropy = None
    plot_acf = None

# --- Configurações de Logging ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")

# --- Paths ---
ARQUIVO_DADOS_PROCESSADOS = os.path.join("dados_processados", "dados_final.pkl")
PASTA_RELATORIOS = "relatorios_analise"
PASTA_ENTROPIA = os.path.join(PASTA_RELATORIOS, "analise_entropia")
os.makedirs(PASTA_ENTROPIA, exist_ok=True)

# --- Constantes de Análise de Entropia ---
WINDOW_SIZE_ENTROPY = 100 # Tamanho da janela para cálculo de entropia
NUM_ENTROPY_REGIMES = 10 # Número de regimes de entropia (clusters)
Q_TSALLIS = 2.0 # Parâmetro 'q' para Entropia de Tsallis
ALPHA_RENYI = 2.0 # Parâmetro 'alpha' para Entropia de Renyi

# Lista global de colunas de entropia para uso em múltiplas funções
ENTROPY_COLUMNS = [
    'Entropia_Frequencia_Janela_Shannon',
    'Entropia_Frequencia_Janela_Tsallis',
    'Entropia_Frequencia_Janela_Renyi',
    'Entropia_Permutacao_Janela',
    'Entropia_Amostral_Janela',
    'Entropia_Espectral_Janela',
    'Entropia_Diferencas_Shannon',
    'Complexidade_Lempel_Ziv',
    'Entropia_Serie_Soma_Total',
    'Entropia_Serie_Media_Sorteio',
    'Entropia_Serie_Desvio_Padrao_Sorteio',
    'Entropia_Serie_Amplitude_Sorteio'
]

def carregar_dados():
    """
    Carrega o DataFrame de dados processados.
    Garante que a coluna 'Resultado' seja uma lista de inteiros e que o DataFrame
    esteja ordenado por 'Concurso'.
    """
    if not os.path.exists(ARQUIVO_DADOS_PROCESSADOS):
        logging.error(f"❌ Arquivo de dados processados não encontrado: {ARQUIVO_DADOS_PROCESSADOS}")
        return None
    df = pd.read_pickle(ARQUIVO_DADOS_PROCESSADOS)
    df = _normalizar_dtypes_pos_pickle(df)
    logging.info(f"✔️ Dados processados carregados: {df.shape[0]} linhas, {df.shape[1]} colunas.")
    
    # Garantir que 'Resultado' seja uma lista de inteiros
    if 'Resultado' not in df.columns:
        logging.error("❌ Coluna 'Resultado' não encontrada. Necessária para análise de entropia.")
        return None
    
    # Converte 'Resultado' para lista de inteiros se ainda não for
    if not df['Resultado'].apply(lambda x: isinstance(x, list) and all(isinstance(n, int) for n in x)).all():
        logging.info("Transformando coluna 'Resultado' em lista de inteiros.")
        # Assumindo que N1 a N6 existem se 'Resultado' não for uma lista ainda
        if all(col in df.columns for col in ['N1', 'N2', 'N3', 'N4', 'N5', 'N6']):
            df['Resultado'] = df[['N1', 'N2', 'N3', 'N4', 'N5', 'N6']].values.tolist()
        else:
            logging.error("❌ Colunas N1-N6 não encontradas para recriar 'Resultado'. Abortando.")
            return None
            
    # Ordenar por concurso para garantir a ordem temporal
    if 'Concurso' in df.columns:
        df = df.sort_values(by='Concurso').reset_index(drop=True)
    else:
        logging.warning("⚠️ Coluna 'Concurso' não encontrada. A ordem temporal pode ser inconsistente, afetando a entropia de janela.")

    return df

def calcular_shannon_entropy_dist(data):
    """
    Calcula a Entropia de Shannon para uma distribuição de dados.
    """
    if not data:
        return np.nan
    counts = Counter(data)
    probabilities = [count / len(data) for count in counts.values()]
    return scipy_entropy(probabilities, base=2) if scipy_entropy else np.nan

def calcular_tsallis_entropy(data, q=Q_TSALLIS):
    """
    Calcula a Entropia de Tsallis.
    """
    if not data or q == 1: # Tsallis q=1 é Shannon
        return calcular_shannon_entropy_dist(data)
    
    counts = Counter(data)
    probs = np.array([count / len(data) for count in counts.values()])
    
    if np.any(probs <= 0): # Evita log de zero ou divisão por zero para q=1 (já tratado)
        return np.nan
    
    try:
        # Fórmula de Tsallis: (1 - sum(p^q)) / (q - 1)
        return (1 - np.sum(probs ** q)) / (q - 1)
    except Exception as e:
        logging.warning(f"⚠️ Erro ao calcular Entropia de Tsallis: {e}")
        return np.nan

def calcular_renyi_entropy(data, alpha=ALPHA_RENYI):
    """
    Calcula a Entropia de Renyi.
    """
    if not data or alpha == 1: # Renyi alpha=1 é Shannon
        return calcular_shannon_entropy_dist(data)
    
    counts = Counter(data)
    probs = np.array([count / len(data) for data_point, count in counts.items()])
    
    if np.any(probs <= 0):
        return np.nan
    
    try:
        # Fórmula de Renyi: (1 / (1 - alpha)) * log2(sum(p^alpha))
        sum_probs_alpha = np.sum(probs ** alpha)
        if sum_probs_alpha <= 0: # Evita log de zero ou negativo
            return np.nan
        return (1 / (1 - alpha)) * math.log2(sum_probs_alpha)
    except Exception as e:
        logging.warning(f"⚠️ Erro ao calcular Entropia de Renyi: {e}")
        return np.nan

def calcular_permutation_entropy(data, order=3, delay=1):
    """
    Calcula a Entropia de Permutação de uma série temporal.
    Requer a biblioteca 'nolds'.
    """
    if nolds is None or len(data) < order * delay:
        return np.nan
    try:
        # Converte para array numpy para nolds
        data_array = np.array(data)
        # Verifica se a função existe antes de chamar
        if hasattr(nolds, 'perm_entropy'):
            return nolds.perm_entropy(data_array, order=order, delay=delay)
        else:
            logging.warning("⚠️ nolds.perm_entropy não encontrado. Verifique a instalação/versão do nolds.")
            return np.nan
    except Exception as e:
        logging.warning(f"⚠️ Erro ao calcular Entropia de Permutação: {e}")
        return np.nan

def calcular_sample_entropy(data, dim=2, r=0.2):
    """
    Calcula a Entropia Amostral de uma série temporal.
    Requer a biblioteca 'nolds'.
    'r' é o raio de similaridade (geralmente 0.2 * desvio padrão).
    """
    if nolds is None or len(data) < dim + 1:
        return np.nan
    try:
        data_series = pd.Series(data)
        if data_series.std() == 0:
            return 0.0 # Série constante tem entropia amostral zero

        r_scaled = r * data_series.std()
        # Verifica se a função existe e tenta passar dim como argumento posicional
        if hasattr(nolds, 'sampen'):
            # Algumas versões antigas do nolds.sampen podem não aceitar 'dim' como kwarg
            # Tentar passar posicionalmente. Se falhar, o try-except pegará.
            return nolds.sampen(data_series.values, dim, r_scaled)
        else:
            logging.warning("⚠️ nolds.sampen não encontrado. Verifique a instalação/versão do nolds.")
            return np.nan
    except Exception as e:
        logging.warning(f"⚠️ Erro ao calcular Entropia Amostral: {e}")
        return np.nan

def calcular_spectral_entropy(data):
    """
    Calcula a Entropia Espectral de uma série temporal.
    Requer a biblioteca 'scipy'.
    """
    if welch is None or len(data) < 2:
        return np.nan
    try:
        # Ajusta nperseg para ser <= len(data) para evitar o UserWarning
        # nperseg deve ser uma potência de 2 para FFTs eficientes, mas não é estritamente necessário para welch
        nperseg_val = min(len(data), 256) 
        if nperseg_val < 1: # Garante que nperseg é pelo menos 1
            return np.nan
        
        freqs, psd = welch(data, nperseg=nperseg_val)
        psd_normalized = psd / np.sum(psd)
        return scipy_entropy(psd_normalized, base=2) if scipy_entropy else np.nan
    except Exception as e:
        logging.warning(f"⚠️ Erro ao calcular Entropia Espectral: {e}")
        return np.nan

def calcular_shannon_entropy_of_differences(numbers):
    """
    Calcula a Entropia de Shannon das diferenças entre números consecutivos.
    """
    if len(numbers) < 2:
        return np.nan
    
    sorted_numbers = sorted(numbers)
    differences = [sorted_numbers[i] - sorted_numbers[i-1] for i in range(1, len(sorted_numbers))]
    
    if not differences:
        return np.nan
    
    counts = Counter(differences)
    probabilities = [count / len(differences) for count in counts.values()]
    return scipy_entropy(probabilities, base=2) if scipy_entropy else np.nan

def calcular_lempel_ziv_complexity(sequence):
    """
    Calcula a Complexidade de Lempel-Ziv para uma sequência binária.
    Para dados numéricos, a sequência é binarizada (ex: acima/abaixo da média).
    """
    if not sequence or len(sequence) < 2:
        return np.nan
    
    # Binariza a sequência (ex: 1 se > média, 0 se <= média)
    if not all(x in [0, 1] for x in sequence):
        mean_val = np.mean(sequence)
        binary_sequence = [1 if x > mean_val else 0 for x in sequence]
    else:
        binary_sequence = sequence

    s = ''.join(map(str, binary_sequence))
    
    n = len(s)
    if n == 0:
        return 0.0

    # Algoritmo Lempel-Ziv
    i = 0
    j = 1
    k = 1
    l = 1
    c = 1
    d = {}

    while j <= n:
        if s[i:j] in d:
            j += 1
        else:
            d[s[i:j]] = 1
            i = j
            j += 1
            c += 1
    
    # Normalização (opcional, mas comum para comparação)
    # LZ_complexity / (n / log2(n))
    if n > 1:
        normalized_complexity = c / (n / math.log2(n))
    else:
        normalized_complexity = c
    
    return normalized_complexity

def calcular_desvio_padrao_sorteio(numbers_list):
    """Calcula o desvio padrão dos números em um único sorteio."""
    if not numbers_list or len(numbers_list) < 2:
        return np.nan
    return np.std(numbers_list)

def calcular_amplitude_sorteio(numbers_list):
    """Calcula a amplitude (max - min) dos números em um único sorteio."""
    if not numbers_list:
        return np.nan
    return max(numbers_list) - min(numbers_list)


def aplicar_analise_entropia(df, window_size=WINDOW_SIZE_ENTROPY):
    """
    Calcula várias métricas de entropia em uma janela deslizante,
    incluindo entropias generalizadas e de séries derivadas.
    """
    logging.info(f"⚙️ Calculando múltiplas métricas de entropia em janela deslizante de {window_size} concursos...")
    
    df_result = df.copy()
    
    # Inicializa listas para as novas colunas
    shannon_entropy_scores = []
    tsallis_entropy_scores = []
    renyi_entropy_scores = []
    permutation_entropy_scores = []
    sample_entropy_scores = []
    spectral_entropy_scores = []
    shannon_diff_entropy_scores = []
    lempel_ziv_complexity_scores = []

    for i in range(len(df_result)):
        start_index = max(0, i - window_size + 1)
        window_df = df_result.iloc[start_index : i + 1]

        all_numbers_in_window = []
        for _, row in window_df.iterrows():
            if 'Resultado' in row and isinstance(row['Resultado'], list):
                all_numbers_in_window.extend(row['Resultado'])

        # Para entropias que precisam de uma série temporal (e.g., Permutation, Sample, Spectral, Lempel-Ziv)
        # Usaremos a Soma_Total como proxy de série temporal.
        # Garante que 'Soma_Total' existe no DataFrame da janela
        if 'Soma_Total' not in window_df.columns:
            window_df = window_df.copy() # Evita SettingWithCopyWarning
            window_df['Soma_Total'] = window_df['Resultado'].apply(lambda x: sum(x) if isinstance(x, list) else np.nan)
        
        # Filtra NaNs na série temporal para entropia
        time_series_data = window_df['Soma_Total'].dropna().tolist()

        # Calcula as entropias baseadas em frequência/distribuição na janela
        shannon_entropy_scores.append(calcular_shannon_entropy_dist(all_numbers_in_window))
        tsallis_entropy_scores.append(calcular_tsallis_entropy(all_numbers_in_window))
        renyi_entropy_scores.append(calcular_renyi_entropy(all_numbers_in_window))
        shannon_diff_entropy_scores.append(calcular_shannon_entropy_of_differences(all_numbers_in_window))

        # Calcula as entropias baseadas na série temporal (Soma_Total)
        permutation_entropy_scores.append(calcular_permutation_entropy(time_series_data))
        sample_entropy_scores.append(calcular_sample_entropy(time_series_data))
        spectral_entropy_scores.append(calcular_spectral_entropy(time_series_data))
        lempel_ziv_complexity_scores.append(calcular_lempel_ziv_complexity(time_series_data))


    df_result['Entropia_Frequencia_Janela_Shannon'] = shannon_entropy_scores
    df_result['Entropia_Frequencia_Janela_Tsallis'] = tsallis_entropy_scores
    df_result['Entropia_Frequencia_Janela_Renyi'] = renyi_entropy_scores
    df_result['Entropia_Permutacao_Janela'] = permutation_entropy_scores
    df_result['Entropia_Amostral_Janela'] = sample_entropy_scores
    df_result['Entropia_Espectral_Janela'] = spectral_entropy_scores
    df_result['Entropia_Diferencas_Shannon'] = shannon_diff_entropy_scores
    df_result['Complexidade_Lempel_Ziv'] = lempel_ziv_complexity_scores

    # --- Cálculo de Entropias de Séries Derivadas (para o DataFrame COMPLETO) ---
    # Garante que 'Media' existe ou calcula
    if 'Media' not in df_result.columns:
        df_result['Media'] = df_result['Resultado'].apply(lambda x: np.mean(x) if isinstance(x, list) else np.nan)
    
    # Calcula Desvio_Padrao_Sorteio e Amplitude_Sorteio por concurso
    df_result['Desvio_Padrao_Sorteio'] = df_result['Resultado'].apply(calcular_desvio_padrao_sorteio)
    df_result['Amplitude_Sorteio'] = df_result['Resultado'].apply(calcular_amplitude_sorteio)

    # Calcula a entropia da série temporal de cada uma dessas novas features
    # Usando uma janela deslizante para estas também
    df_result['Entropia_Serie_Soma_Total'] = df_result['Soma_Total'].rolling(window=window_size, min_periods=1).apply(
        lambda x: calcular_shannon_entropy_dist(x.dropna().tolist()), raw=False
    )
    df_result['Entropia_Serie_Media_Sorteio'] = df_result['Media'].rolling(window=window_size, min_periods=1).apply(
        lambda x: calcular_shannon_entropy_dist(x.dropna().tolist()), raw=False
    )
    df_result['Entropia_Serie_Desvio_Padrao_Sorteio'] = df_result['Desvio_Padrao_Sorteio'].rolling(window=window_size, min_periods=1).apply(
        lambda x: calcular_shannon_entropy_dist(x.dropna().tolist()), raw=False
    )
    df_result['Entropia_Serie_Amplitude_Sorteio'] = df_result['Amplitude_Sorteio'].rolling(window=window_size, min_periods=1).apply(
        lambda x: calcular_shannon_entropy_dist(x.dropna().tolist()), raw=False
    )

    logging.info("✅ Cálculo de múltiplas métricas de entropia concluído.")
    return df_result

def identificar_regimes_entropia(df, num_regimes=NUM_ENTROPY_REGIMES):
    """
    Identifica regimes de entropia usando KMeans na coluna 'Entropia_Frequencia_Janela_Shannon'.
    Cria uma coluna numérica para o regime.
    """
    logging.info(f"⚙️ Identificando {num_regimes} regimes de entropia usando KMeans na Entropia de Shannon...")
    
    if 'Entropia_Frequencia_Janela_Shannon' not in df.columns or df['Entropia_Frequencia_Janela_Shannon'].isnull().all():
        logging.error("❌ Coluna 'Entropia_Frequencia_Janela_Shannon' não encontrada ou está vazia. Não é possível identificar regimes.")
        df['Regime_Entropia_Numerico'] = np.nan
        return df

    df_clean = df.dropna(subset=['Entropia_Frequencia_Janela_Shannon']).copy()
    
    if df_clean.empty:
        logging.warning("⚠️ DataFrame vazio após remover NaNs na entropia. Não é possível identificar regimes.")
        df['Regime_Entropia_Numerico'] = np.nan
        return df

    X = df_clean[['Entropia_Frequencia_Janela_Shannon']]

    try:
        from sklearn.cluster import KMeans
        kmeans = KMeans(n_clusters=num_regimes, random_state=42, n_init=10)
        df_clean['Regime_Entropia_Numerico'] = kmeans.fit_predict(X)
        
        # Mapear rótulos do KMeans para uma ordem lógica (0=menor entropia, N-1=maior entropia)
        cluster_means = df_clean.groupby('Regime_Entropia_Numerico')['Entropia_Frequencia_Janela_Shannon'].mean().sort_values()
        mapping = {old_label: new_label for new_label, old_label in enumerate(cluster_means.index)}
        df_clean['Regime_Entropia_Numerico'] = df_clean['Regime_Entropia_Numerico'].map(mapping)

        # Garante que 'Concurso' esteja presente em df_clean como coluna antes do merge
        if 'Concurso' not in df_clean.columns:
            # Se 'Concurso' for o índice, resete-o para se tornar uma coluna
            if 'Concurso' in df_clean.index.names:
                df_clean = df_clean.reset_index()
            else: # Se não estiver nem como índice nem como coluna, algo está errado
                logging.error("❌ Coluna 'Concurso' não encontrada em df_clean para merge. Abortando identificação de regimes.")
                df['Regime_Entropia_Numerico'] = np.nan
                return df

        # Realiza o merge. Se 'Concurso' já for uma coluna em ambos, 'on' é suficiente.
        # Se houver colunas com o mesmo nome que não são a chave de merge, 'suffixes' pode ajudar.
        # Mas aqui, como estamos pegando apenas 'Concurso' e 'Regime_Entropia_Numerico' de df_clean,
        # não deve haver conflito de nomes.
        df = df.merge(df_clean[['Concurso', 'Regime_Entropia_Numerico']], on='Concurso', how='left')
        
        logging.info(f"✔️ Regimes de entropia identificados. Distribuição:\n{df['Regime_Entropia_Numerico'].value_counts().sort_index()}")

        # Plotar a distribuição da entropia com os regimes identificados
        plt.figure(figsize=(10, 6))
        sns.histplot(df_clean, x='Entropia_Frequencia_Janela_Shannon', hue='Regime_Entropia_Numerico', kde=True, palette='viridis', bins=20)
        plt.title('Distribuição da Entropia de Frequência por Regime')
        plt.xlabel('Entropia de Frequência (Shannon)')
        plt.ylabel('Contagem')
        plt.grid(True, linestyle='--', alpha=0.7)
        caminho_grafico = os.path.join(PASTA_ENTROPIA, "distribuicao_entropia_shannon_regimes.png")
        plt.savefig(caminho_grafico)
        plt.close()
        logging.info(f"📈 Gráfico de distribuição de entropia por regimes salvo: {caminho_grafico}")

        return df
    except ImportError:
        logging.error("❌ A biblioteca 'scikit-learn' não está instalada. Não é possível identificar regimes de entropia.")
        df['Regime_Entropia_Numerico'] = np.nan
        return df
    except Exception as e:
        logging.error(f"❌ Erro ao executar KMeans para regimes de entropia: {e}")
        df['Regime_Entropia_Numerico'] = np.nan
        return df

def analisar_autocorrelacao_entropia(df, pasta_saida):
    """
    Analisa a autocorrelação de diferentes séries de entropia e gera gráficos.
    """
    logging.info("📈 Analisando autocorrelação das séries de entropia...")
    if plot_acf is None:
        logging.warning("⚠️ statsmodels.graphics.tsaplots.plot_acf não disponível. Não é possível gerar gráficos de autocorrelação.")
        return

    # Usa a constante global ENTROPY_COLUMNS
    for col in ENTROPY_COLUMNS:
        if col in df.columns and not df[col].isnull().all():
            series_data = df[col].dropna()
            if len(series_data) > 1:
                plt.figure(figsize=(12, 6))
                # Ajuste o número de lags para ser no máximo metade do tamanho da série
                lags_to_plot = min(40, len(series_data) // 2 - 1)
                if lags_to_plot > 0:
                    plot_acf(series_data, lags=lags_to_plot, title=f'Autocorrelação da {col}')
                    plt.xlabel('Lag')
                    plt.ylabel('Autocorrelação')
                    plt.grid(True, linestyle='--', alpha=0.7)
                    caminho_grafico = os.path.join(pasta_saida, f"autocorrelacao_{col}.png")
                    plt.savefig(caminho_grafico)
                    plt.close()
                    logging.info(f"📈 Gráfico de autocorrelação para {col} salvo: {caminho_grafico}")
                else:
                    logging.warning(f"⚠️ Série '{col}' muito curta para calcular autocorrelação com lags significativos.")
            else:
                logging.warning(f"⚠️ Série '{col}' muito curta para calcular autocorrelação.")
        else:
            logging.warning(f"⚠️ Coluna '{col}' não encontrada ou vazia para análise de autocorrelação.")

def analisar_entropia_por_posicao(df, pasta_saida):
    """
    Calcula a entropia de Shannon para a distribuição de números em cada posição (N1 a N6).
    """
    logging.info("⚙️ Calculando entropia por posição dos números sorteados (N1 a N6)...")
    
    posicao_entropies = {}
    for i in range(1, 7):
        col_name = f'N{i}'
        if col_name in df.columns and not df[col_name].isnull().all():
            # Converte para int para garantir que Counter funcione corretamente
            numbers_in_position = df[col_name].dropna().astype(int).tolist()
            if numbers_in_position:
                posicao_entropies[col_name] = calcular_shannon_entropy_dist(numbers_in_position)
            else:
                posicao_entropies[col_name] = np.nan
        else:
            posicao_entropies[col_name] = np.nan
            logging.warning(f"⚠️ Coluna '{col_name}' não encontrada ou vazia para entropia por posição.")

    df_entropia_posicao = pd.DataFrame([posicao_entropies])
    logging.info("Entropia por Posição:\n" + df_entropia_posicao.to_string())

    # Plotar heatmap
    plt.figure(figsize=(10, 4))
    sns.heatmap(df_entropia_posicao, annot=True, cmap='viridis', fmt=".2f", cbar_kws={'label': 'Entropia de Shannon'})
    plt.title('Entropia de Shannon por Posição dos Números (N1-N6)')
    plt.xlabel('Posição do Número')
    plt.ylabel('')
    plt.yticks([]) # Remove o label do eixo Y
    caminho_grafico = os.path.join(pasta_saida, "heatmap_entropia_por_posicao.png")
    plt.savefig(caminho_grafico)
    plt.close()
    logging.info(f"📈 Heatmap de entropia por posição salvo: {caminho_grafico}")

def analisar_entropia_por_categoria_numerica(df, pasta_saida, num_categorias=6):
    """
    Classifica os números em categorias (ex: 1-10, 11-20, etc.) e calcula a entropia da distribuição.
    """
    logging.info(f"⚙️ Calculando entropia por categoria numérica ({num_categorias} categorias)...")
    
    if 'Resultado' not in df.columns:
        logging.error("❌ Coluna 'Resultado' não encontrada. Não é possível analisar entropia por categoria.")
        return

    # Acha todos os números únicos sorteados em todo o histórico
    all_numbers = [num for sublist in df['Resultado'].dropna() for num in sublist]
    if not all_numbers:
        logging.warning("⚠️ Nenhum número encontrado para análise de entropia por categoria.")
        return

    # Define as categorias (faixas de 10 em 10, por exemplo)
    bins = np.linspace(1, 61, num_categorias + 1, dtype=int) # 1-10, 11-20, ..., 51-60
    labels = [f'{bins[i]}-{bins[i+1]-1}' for i in range(num_categorias)]
    
    # Atribui cada número à sua categoria
    categorized_numbers = pd.cut(all_numbers, bins=bins, labels=labels, right=False, include_lowest=True)
    
    # Verifica se categorized_numbers está vazio usando len()
    if len(categorized_numbers) == 0:
        logging.warning("⚠️ Nenhuma categoria numérica formada. Verifique as faixas.")
        return

    # Calcula a entropia da distribuição de categorias
    # Converte para lista antes de passar para Counter para evitar problemas com Categorical
    entropy_categoria = calcular_shannon_entropy_dist(list(categorized_numbers))

    logging.info(f"Entropia de Shannon por Categoria Numérica: {entropy_categoria:.4f}")
    logging.info("Distribuição por Categoria:\n" + pd.Series(categorized_numbers).value_counts().sort_index().to_string())

    # Plotar a distribuição das categorias
    plt.figure(figsize=(12, 6))
    # Correção para FutureWarning: passar `palette` sem `hue`
    sns.countplot(x=categorized_numbers, hue=categorized_numbers, palette='coolwarm', order=labels, legend=False)
    plt.title('Distribuição de Números por Categoria Numérica')
    plt.xlabel('Faixa de Números')
    plt.ylabel('Contagem')
    plt.xticks(rotation=45, ha='right')
    plt.tight_layout()
    caminho_grafico = os.path.join(pasta_saida, "distribuicao_entropia_por_categoria.png")
    plt.savefig(caminho_grafico)
    plt.close()
    logging.info(f"📈 Gráfico de distribuição por categoria salvo: {caminho_grafico}")


def gerar_relatorios_entropia(df, pasta_saida):
    """
    Gera relatórios textuais e visuais da análise de entropia, incluindo as novas métricas.
    """
    logging.info("📄 Gerando relatórios de entropia...")
    
    relatorio_txt_path = os.path.join(pasta_saida, "relatorio_analise_entropia_avancada.txt")
    
    with open(relatorio_txt_path, "w", encoding="utf-8") as f:
        f.write("--- Relatório de Análise de Entropia e Aleatoriedade AVANÇADA ---\n\n")
        f.write("Este relatório detalha diversas métricas de entropia dos sorteios da Mega-Sena,\n")
        f.write("indicando o nível de aleatoriedade e complexidade dos padrões.\n\n")
        f.write(f"Data de Geração: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        
        # --- Entropia de Shannon (Frequência de Números) ---
        if 'Entropia_Frequencia_Janela_Shannon' in df.columns:
            f.write("### 1. Entropia de Shannon (Frequência de Números)\n")
            f.write(f"Média: {df['Entropia_Frequencia_Janela_Shannon'].mean():.4f}\n")
            f.write(f"Desvio Padrão: {df['Entropia_Frequencia_Janela_Shannon'].std():.4f}\n")
            f.write(f"Mínima: {df['Entropia_Frequencia_Janela_Shannon'].min():.4f}\n")
            f.write(f"Máxima: {df['Entropia_Frequencia_Janela_Shannon'].max():.4f}\n\n")
            f.write("Mede a imprevisibilidade da distribuição de frequência dos números em cada janela.\n\n")
            
            plt.figure(figsize=(15, 7))
            sns.lineplot(data=df, x='Concurso', y='Entropia_Frequencia_Janela_Shannon', marker='o', markersize=3, alpha=0.7)
            plt.title('Evolução da Entropia de Shannon (Frequência de Números)')
            plt.xlabel('Concurso')
            plt.ylabel('Entropia de Shannon')
            plt.grid(True, linestyle='--', alpha=0.7)
            caminho_grafico_evolucao_shannon = os.path.join(pasta_saida, "evolucao_entropia_shannon.png")
            plt.savefig(caminho_grafico_evolucao_shannon)
            plt.close()
            f.write(f"![Evolução da Entropia de Shannon]({os.path.basename(caminho_grafico_evolucao_shannon)})\n\n")

        # --- Entropia de Tsallis ---
        if 'Entropia_Frequencia_Janela_Tsallis' in df.columns and not df['Entropia_Frequencia_Janela_Tsallis'].isnull().all():
            f.write(f"### 2. Entropia de Tsallis (q={Q_TSALLIS})\n")
            f.write(f"Média: {df['Entropia_Frequencia_Janela_Tsallis'].mean():.4f}\n")
            f.write(f"Desvio Padrão: {df['Entropia_Frequencia_Janela_Tsallis'].std():.4f}\n")
            f.write(f"Mínima: {df['Entropia_Frequencia_Janela_Tsallis'].min():.4f}\n")
            f.write(f"Máxima: {df['Entropia_Frequencia_Janela_Tsallis'].max():.4f}\n\n")
            f.write("Uma generalização da entropia de Shannon, sensível a eventos raros ou extremos. Pode destacar características de regimes que Shannon não detecta bem.\n\n")
            
            plt.figure(figsize=(15, 7))
            sns.lineplot(data=df, x='Concurso', y='Entropia_Frequencia_Janela_Tsallis', marker='o', markersize=3, alpha=0.7, color='brown')
            plt.title(f'Evolução da Entropia de Tsallis (q={Q_TSALLIS})')
            plt.xlabel('Concurso')
            plt.ylabel('Entropia de Tsallis')
            plt.grid(True, linestyle='--', alpha=0.7)
            caminho_grafico_evolucao_tsallis = os.path.join(pasta_saida, "evolucao_entropia_tsallis.png")
            plt.savefig(caminho_grafico_evolucao_tsallis)
            plt.close()
            f.write(f"![Evolução da Entropia de Tsallis]({os.path.basename(caminho_grafico_evolucao_tsallis)})\n\n")

        # --- Entropia de Renyi ---
        if 'Entropia_Frequencia_Janela_Renyi' in df.columns and not df['Entropia_Frequencia_Janela_Renyi'].isnull().all():
            f.write(f"### 3. Entropia de Renyi (alpha={ALPHA_RENYI})\n")
            f.write(f"Média: {df['Entropia_Frequencia_Janela_Renyi'].mean():.4f}\n")
            f.write(f"Desvio Padrão: {df['Entropia_Frequencia_Janela_Renyi'].std():.4f}\n")
            f.write(f"Mínima: {df['Entropia_Frequencia_Janela_Renyi'].min():.4f}\n")
            f.write(f"Máxima: {df['Entropia_Frequencia_Janela_Renyi'].max():.4f}\n\n")
            f.write("Outra generalização da entropia de Shannon, que enfatiza diferentes aspectos da distribuição dependendo do parâmetro alpha.\n\n")
            
            plt.figure(figsize=(15, 7))
            sns.lineplot(data=df, x='Concurso', y='Entropia_Frequencia_Janela_Renyi', marker='o', markersize=3, alpha=0.7, color='cyan')
            plt.title(f'Evolução da Entropia de Renyi (alpha={ALPHA_RENYI})')
            plt.xlabel('Concurso')
            plt.ylabel('Entropia de Renyi')
            plt.grid(True, linestyle='--', alpha=0.7)
            caminho_grafico_evolucao_renyi = os.path.join(pasta_saida, "evolucao_entropia_renyi.png")
            plt.savefig(caminho_grafico_evolucao_renyi)
            plt.close()
            f.write(f"![Evolução da Entropia de Renyi]({os.path.basename(caminho_grafico_evolucao_renyi)})\n\n")

        # --- Entropia de Permutação ---
        if 'Entropia_Permutacao_Janela' in df.columns and not df['Entropia_Permutacao_Janela'].isnull().all():
            f.write("### 4. Entropia de Permutação\n")
            f.write(f"Média: {df['Entropia_Permutacao_Janela'].mean():.4f}\n")
            f.write(f"Desvio Padrão: {df['Entropia_Permutacao_Janela'].std():.4f}\n")
            f.write(f"Mínima: {df['Entropia_Permutacao_Janela'].min():.4f}\n")
            f.write(f"Máxima: {df['Entropia_Permutacao_Janela'].max():.4f}\n\n")
            f.write("Mede a complexidade da ordem dos valores na série temporal da 'Soma_Total'.\n")
            f.write("Valores mais altos indicam maior imprevisibilidade na sequência dos sorteios.\n\n")

            plt.figure(figsize=(15, 7))
            sns.lineplot(data=df, x='Concurso', y='Entropia_Permutacao_Janela', marker='o', markersize=3, alpha=0.7, color='green')
            plt.title('Evolução da Entropia de Permutação (Soma Total)')
            plt.xlabel('Concurso')
            plt.ylabel('Entropia de Permutação')
            plt.grid(True, linestyle='--', alpha=0.7)
            caminho_grafico_evolucao_perm = os.path.join(pasta_saida, "evolucao_entropia_permutacao.png")
            plt.savefig(caminho_grafico_evolucao_perm)
            plt.close()
            f.write(f"![Evolução da Entropia de Permutação]({os.path.basename(caminho_grafico_evolucao_perm)})\n\n")

        # --- Entropia Amostral ---
        if 'Entropia_Amostral_Janela' in df.columns and not df['Entropia_Amostral_Janela'].isnull().all():
            f.write("### 5. Entropia Amostral\n")
            f.write(f"Média: {df['Entropia_Amostral_Janela'].mean():.4f}\n")
            f.write(f"Desvio Padrão: {df['Entropia_Amostral_Janela'].std():.4f}\n")
            f.write(f"Mínima: {df['Entropia_Amostral_Janela'].min():.4f}\n")
            f.write(f"Máxima: {df['Entropia_Amostral_Janela'].max():.4f}\n\n")
            f.write("Mede a complexidade de uma série temporal pela probabilidade de novos padrões.\n")
            f.write("Valores mais altos indicam maior complexidade e menos padrões repetitivos.\n\n")

            plt.figure(figsize=(15, 7))
            sns.lineplot(data=df, x='Concurso', y='Entropia_Amostral_Janela', marker='o', markersize=3, alpha=0.7, color='purple')
            plt.title('Evolução da Entropia Amostral (Soma Total)')
            plt.xlabel('Concurso')
            plt.ylabel('Entropia Amostral')
            plt.grid(True, linestyle='--', alpha=0.7)
            caminho_grafico_evolucao_samp = os.path.join(pasta_saida, "evolucao_entropia_amostral.png")
            plt.savefig(caminho_grafico_evolucao_samp)
            plt.close()
            f.write(f"![Evolução da Entropia Amostral]({os.path.basename(caminho_grafico_evolucao_samp)})\n\n")

        # --- Entropia Espectral ---
        if 'Entropia_Espectral_Janela' in df.columns and not df['Entropia_Espectral_Janela'].isnull().all():
            f.write("### 6. Entropia Espectral\n")
            f.write(f"Média: {df['Entropia_Espectral_Janela'].mean():.4f}\n")
            f.write(f"Desvio Padrão: {df['Entropia_Espectral_Janela'].std():.4f}\n")
            f.write(f"Mínima: {df['Entropia_Espectral_Janela'].min():.4f}\n")
            f.write(f"Máxima: {df['Entropia_Espectral_Janela'].max():.4f}\n\n")
            f.write("Mede a uniformidade da distribuição de frequência no domínio espectral.\n")
            f.write("Valores mais altos indicam que a energia está distribuída de forma mais uniforme entre as frequências, sugerindo maior aleatoriedade.\n\n")

            plt.figure(figsize=(15, 7))
            sns.lineplot(data=df, x='Concurso', y='Entropia_Espectral_Janela', marker='o', markersize=3, alpha=0.7, color='orange')
            plt.title('Evolução da Entropia Espectral (Soma Total)')
            plt.xlabel('Concurso')
            plt.ylabel('Entropia Espectral')
            plt.grid(True, linestyle='--', alpha=0.7)
            caminho_grafico_evolucao_spec = os.path.join(pasta_saida, "evolucao_entropia_espectral.png")
            plt.savefig(caminho_grafico_evolucao_spec)
            plt.close()
            f.write(f"![Evolução da Entropia Espectral]({os.path.basename(caminho_grafico_evolucao_spec)})\n\n")

        # --- Entropia de Shannon das Diferenças ---
        if 'Entropia_Diferencas_Shannon' in df.columns and not df['Entropia_Diferencas_Shannon'].isnull().all():
            f.write("### 7. Entropia de Shannon das Diferenças\n")
            f.write(f"Média: {df['Entropia_Diferencas_Shannon'].mean():.4f}\n")
            f.write(f"Desvio Padrão: {df['Entropia_Diferencas_Shannon'].std():.4f}\n")
            f.write(f"Mínima: {df['Entropia_Diferencas_Shannon'].min():.4f}\n")
            f.write(f"Máxima: {df['Entropia_Diferencas_Shannon'].max():.4f}\n\n")
            f.write("Mede a imprevisibilidade das diferenças entre os números sorteados (após ordenação).\n")
            f.write("Valores mais altos sugerem que os espaçamentos entre os números são mais variados e menos previsíveis.\n\n")

            plt.figure(figsize=(15, 7))
            sns.lineplot(data=df, x='Concurso', y='Entropia_Diferencas_Shannon', marker='o', markersize=3, alpha=0.7, color='red')
            plt.title('Evolução da Entropia de Shannon das Diferenças')
            plt.xlabel('Concurso')
            plt.ylabel('Entropia das Diferenças')
            plt.grid(True, linestyle='--', alpha=0.7)
            caminho_grafico_evolucao_diff = os.path.join(pasta_saida, "evolucao_entropia_diferencas.png")
            plt.savefig(caminho_grafico_evolucao_diff)
            plt.close()
            f.write(f"![Evolução da Entropia das Diferenças]({os.path.basename(caminho_grafico_evolucao_diff)})\n\n")

        # --- Complexidade de Lempel-Ziv ---
        if 'Complexidade_Lempel_Ziv' in df.columns and not df['Complexidade_Lempel_Ziv'].isnull().all():
            f.write("### 8. Complexidade de Lempel-Ziv\n")
            f.write(f"Média: {df['Complexidade_Lempel_Ziv'].mean():.4f}\n")
            f.write(f"Desvio Padrão: {df['Complexidade_Lempel_Ziv'].std():.4f}\n")
            f.write(f"Mínima: {df['Complexidade_Lempel_Ziv'].min():.4f}\n")
            f.write(f"Máxima: {df['Complexidade_Lempel_Ziv'].max():.4f}\n\n")
            f.write("Mede a taxa de surgimento de novos padrões em uma sequência. Valores mais altos indicam maior complexidade e menos repetitividade.\n\n")

            plt.figure(figsize=(15, 7))
            sns.lineplot(data=df, x='Concurso', y='Complexidade_Lempel_Ziv', marker='o', markersize=3, alpha=0.7, color='darkblue')
            plt.title('Evolução da Complexidade de Lempel-Ziv (Soma Total Binarizada)')
            plt.xlabel('Concurso')
            plt.ylabel('Complexidade Lempel-Ziv')
            plt.grid(True, linestyle='--', alpha=0.7)
            caminho_grafico_evolucao_lz = os.path.join(pasta_saida, "evolucao_complexidade_lempel_ziv.png")
            plt.savefig(caminho_grafico_evolucao_lz)
            plt.close()
            f.write(f"![Evolução da Complexidade de Lempel-Ziv]({os.path.basename(caminho_grafico_evolucao_lz)})\n\n")

        # --- Entropias de Séries Derivadas ---
        f.write("### 9. Entropia de Shannon em Séries Derivadas (Janela Deslizante)\n")
        f.write("A entropia de Shannon também foi calculada para séries temporais de características dos sorteios, como Soma Total, Média, Desvio Padrão e Amplitude.\n\n")
        
        derived_series_entropies = {
            'Entropia_Serie_Soma_Total': 'Soma Total',
            'Entropia_Serie_Media_Sorteio': 'Média do Sorteio',
            'Entropia_Serie_Desvio_Padrao_Sorteio': 'Desvio Padrão do Sorteio',
            'Entropia_Serie_Amplitude_Sorteio': 'Amplitude do Sorteio'
        }
        for col_name, display_name in derived_series_entropies.items():
            if col_name in df.columns and not df[col_name].isnull().all():
                f.write(f"#### {display_name}\n")
                f.write(f"Média: {df[col_name].mean():.4f}\n")
                f.write(f"Desvio Padrão: {df[col_name].std():.4f}\n")
                f.write(f"Mínima: {df[col_name].min():.4f}\n")
                f.write(f"Máxima: {df[col_name].max():.4f}\n\n")

                plt.figure(figsize=(15, 7))
                sns.lineplot(data=df, x='Concurso', y=col_name, marker='o', markersize=3, alpha=0.7)
                plt.title(f'Evolução da Entropia de Shannon da Série: {display_name}')
                plt.xlabel('Concurso')
                plt.ylabel(f'Entropia ({display_name})')
                plt.grid(True, linestyle='--', alpha=0.7)
                caminho_grafico = os.path.join(pasta_saida, f"evolucao_{col_name.lower()}.png")
                plt.savefig(caminho_grafico)
                plt.close()
                f.write(f"![Evolução da Entropia da Série {display_name}]({os.path.basename(caminho_grafico)})\n\n")


        # --- Regimes de Entropia ---
        if 'Regime_Entropia_Numerico' in df.columns:
            f.write(f"### 10. Regimes de Entropia (Numérico - {NUM_ENTROPY_REGIMES} Clusters)\n")
            f.write("Os concursos foram agrupados em regimes de entropia (0 a {NUM_ENTROPY_REGIMES-1}).\n")
            f.write("Isso ajuda a identificar períodos de maior ou menor aleatoriedade nos sorteios.\n\n")
            f.write("Distribuição dos Regimes de Entropia:\n")
            f.write(df['Regime_Entropia_Numerico'].value_counts().sort_index().to_string() + "\n\n")
            f.write(f"![Distribuição por Regime]({os.path.basename(os.path.join(PASTA_ENTROPIA, 'distribuicao_entropia_shannon_regimes.png'))})\n\n")

            f.write("#### Estatísticas por Regime de Entropia (Shannon):\n")
            for regime_num in sorted(df['Regime_Entropia_Numerico'].unique()):
                subset = df[df['Regime_Entropia_Numerico'] == regime_num]
                if not subset.empty:
                    f.write(f"\nRegime Numérico {regime_num}:\n")
                    f.write(f"  Média da Entropia (Shannon): {subset['Entropia_Frequencia_Janela_Shannon'].mean():.4f}\n")
                    if 'Soma_Total' in subset.columns:
                        f.write(f"  Média da Soma Total: {subset['Soma_Total'].mean():.2f}\n")
                    if 'Qtd_Pares' in subset.columns:
                        f.write(f"  Média de Pares: {subset['Qtd_Pares'].mean():.2f}\n")
                    if 'Qtd_Impares' in subset.columns:
                        f.write(f"  Média de Ímpares: {subset['Qtd_Impares'].mean():.2f}\n")
                else:
                    f.write(f"\nRegime Numérico {regime_num}: Sem dados.\n")
        
        # --- Autocorrelação das Entropias ---
        f.write("### 11. Autocorrelação das Séries de Entropia\n")
        f.write("Gráficos de autocorrelação mostram a dependência temporal das séries de entropia. Picos significativos indicam padrões repetitivos nos níveis de aleatoriedade.\n\n")
        for col in ENTROPY_COLUMNS: # Usa a constante global
            # Verifica se o arquivo do gráfico existe antes de referenciá-lo
            if os.path.exists(os.path.join(pasta_saida, f"autocorrelacao_{col}.png")):
                f.write(f"![Autocorrelação da {col}]({os.path.basename(os.path.join(pasta_saida, f'autocorrelacao_{col}.png'))})\n\n")

        # --- Entropia por Posição ---
        if os.path.exists(os.path.join(pasta_saida, "heatmap_entropia_por_posicao.png")):
            f.write("### 12. Entropia de Shannon por Posição dos Números\n")
            f.write("Este heatmap mostra a entropia da distribuição de números para cada uma das seis posições sorteadas (N1 a N6). Diferenças podem indicar que algumas posições são mais ou menos aleatórias que outras.\n\n")
            f.write(f"![Entropia por Posição]({os.path.basename(os.path.join(pasta_saida, 'heatmap_entropia_por_posicao.png'))})\n\n")

        # --- Entropia por Categoria Numérica ---
        if os.path.exists(os.path.join(pasta_saida, "distribuicao_entropia_por_categoria.png")):
            f.write("### 13. Entropia de Shannon por Categoria Numérica\n")
            f.write("A distribuição dos números foi analisada por faixas (ex: 1-10, 11-20, etc.), e a entropia dessa distribuição foi calculada. Isso pode revelar se certos grupos de números tendem a ser mais ou menos aleatórios em sua ocorrência.\n\n")
            f.write(f"![Distribuição por Categoria]({os.path.basename(os.path.join(pasta_saida, 'distribuicao_entropia_por_categoria.png'))})\n\n")


        f.write("\n--- Fim do Relatório ---\n")
    
    logging.info(f"📄 Relatório de análise de entropia salvo: {relatorio_txt_path}")
    logging.info("✅ Geração de relatórios de entropia concluída.")


def main():
    logging.info("\n" + "="*70)
    logging.info("💥 Etapa: Análise de Entropia e Aleatoriedade AVANÇADA")
    logging.info("="*70 + "\n")

    # 1. Carregar dados processados
    df = carregar_dados()
    if df is None or df.empty:
        logging.error("❌ Não foi possível carregar os dados. Encerrando a análise de entropia.")
        return

    # 2. Calcular Múltiplas Métricas de Entropia em janela deslizante
    df_com_entropia = aplicar_analise_entropia(df, window_size=WINDOW_SIZE_ENTROPY)
    
    # Verifica se as colunas de entropia foram criadas
    # Usa a constante global ENTROPY_COLUMNS
    if not all(col in df_com_entropia.columns for col in ENTROPY_COLUMNS):
        logging.error("❌ Algumas colunas de entropia esperadas não foram criadas. Encerrando.")
        return

    # 3. Identificar Regimes de Entropia (baseado na Entropia de Shannon principal)
    df_final = identificar_regimes_entropia(df_com_entropia, num_regimes=NUM_ENTROPY_REGIMES)
    
    if df_final is None:
        logging.error("❌ Não foi possível identificar os regimes de entropia. Encerrando.")
        return

    # Opcional: Salvar o DataFrame atualizado com as novas features de entropia
    try:
        df_final.to_pickle(ARQUIVO_DADOS_PROCESSADOS)
        logging.info(f"💾 DataFrame atualizado com novas métricas de entropia e 'Regime_Entropia_Numerico' salvo em: {ARQUIVO_DADOS_PROCESSADOS}")
    except Exception as e:
        logging.error(f"❌ Erro ao salvar o DataFrame após análise de entropia: {e}")

    # 4. Gerar análises adicionais e relatórios visuais
    analisar_autocorrelacao_entropia(df_final, PASTA_ENTROPIA)
    analisar_entropia_por_posicao(df_final, PASTA_ENTROPIA)
    analisar_entropia_por_categoria_numerica(df_final, PASTA_ENTROPIA)

    # 5. Gerar o relatório final
    gerar_relatorios_entropia(df_final, PASTA_ENTROPIA)

    logging.info("\n" + "="*70)
    logging.info("✅ Análise de Entropia e Aleatoriedade AVANÇADA CONCLUÍDA!")
    logging.info("="*70 + "\n")


if __name__ == "__main__":
    main()
