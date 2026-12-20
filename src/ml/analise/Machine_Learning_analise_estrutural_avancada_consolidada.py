# Machine_Learning_analise_estrutural_avancada_consolidada.py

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
import math # Para sqrt, log2
from collections import Counter
from itertools import combinations # Para gerar pares de números
from scipy.fft import fft # Para análise espectral
import re # Para tratamento da coluna 'Resultado'
from sklearn.preprocessing import StandardScaler # Importação adicionada para StandardScaler

# --- Configurações de Logging ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")

# --- Paths ---
ARQUIVO_DADOS_PROCESSADOS = os.path.join("dados_processados", "dados_final.pkl")
PASTA_RELATORIOS = "relatorios_analise"

# Única pasta para todos os relatórios estruturais avançados
PASTA_ESTRUTURAL_FINAL_UNIFICADA = os.path.join(PASTA_RELATORIOS, "analise_estrutural_avancada")

# Garante que a pasta de relatórios unificada exista
os.makedirs(PASTA_ESTRUTURAL_FINAL_UNIFICADA, exist_ok=True)

# --- Constantes da Matriz Mega Sena (6 linhas x 10 colunas) ---
MATRIX_ROWS = 6
MATRIX_COLS = 10
TOTAL_NUMBERS = 60

# --- Constantes para Fibonacci ---
FIBONACCI_NUMBERS_SET = {1, 2, 3, 5, 8, 13, 21, 34, 55} # Números de Fibonacci até 60

# --- Conjunto de "Números Sagrados" (exemplo: Primos, Fibonacci, e alguns múltiplos) ---
# Você pode expandir ou ajustar este conjunto conforme sua definição de "sagrado".
SACRED_NUMBERS_SET = {
    2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, # Primos
    1, 2, 3, 5, 8, 13, 21, 34, 55, # Fibonacci
    10, 20, 30, 40, 50, 60 # Números de fim de linha na matriz
}

# --- Funções Auxiliares Comuns (reutilizadas do arquivo anterior) ---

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
        if all(col in df.columns for col in ['N1', 'N2', 'N3', 'N4', 'N5', 'N6']):
            logging.info("Criando coluna 'Resultado' a partir de N1-N6.")
            df['Resultado'] = df[['N1', 'N2', 'N3', 'N4', 'N5', 'N6']].values.tolist()
        else:
            logging.error("❌ Coluna 'Resultado' e N1-N6 não encontradas. Necessário para análise estrutural.")
            return None
    elif not df['Resultado'].apply(lambda x: isinstance(x, list) and all(isinstance(n, int) for n in x)).all():
        logging.info("Transformando coluna 'Resultado' em lista de inteiros (garantia).")
        # Tenta converter para lista de int, lida com strings de lista ou valores únicos
        def parse_result_list(val):
            if isinstance(val, list):
                return [int(n) for n in val if pd.notna(n)]
            if isinstance(val, str):
                try:
                    # Tenta avaliar como uma lista de Python
                    parsed = eval(val)
                    if isinstance(parsed, list):
                        return [int(n) for n in parsed if pd.notna(n)]
                except (SyntaxError, NameError):
                    pass
                # Tenta extrair números de uma string formatada (ex: "1,2,3")
                nums = re.findall(r'\d+', val)
                return [int(n) for n in nums]
            if pd.isna(val):
                return None
            return [int(val)] # Se for um único número, transforma em lista

        df['Resultado'] = df['Resultado'].apply(parse_result_list)
        df.dropna(subset=['Resultado'], inplace=True)


    # Ordenar por concurso para garantir a ordem temporal
    if 'Concurso' in df.columns:
        df = df.sort_values(by='Concurso').reset_index(drop=True)
    else:
        logging.warning("⚠️ Coluna 'Concurso' não encontrada. A ordem temporal pode ser inconsistente.")

    return df

def map_number_to_grid_coords(number):
    """
    Mapeia um número de 1 a 60 para coordenadas (linha, coluna) em uma matriz 6x10.
    Linhas: 0-5, Colunas: 0-9
    """
    if not 1 <= number <= TOTAL_NUMBERS:
        return None, None # Número fora do range
    
    adjusted_number = number - 1 # Ajusta para índice base 0
    row = adjusted_number // MATRIX_COLS
    col = adjusted_number % MATRIX_COLS
    return row, col

def calculate_shannon_entropy(probabilities):
    """
    Calcula a Entropia de Shannon para uma distribuição de probabilidades.
    H(X) = - sum(p * log2(p))
    Ignora probabilidades zero (pois p * log2(p) para p=0 é 0).
    """
    entropy = 0.0
    for p in probabilities:
        if p > 0:
            entropy -= p * math.log2(p)
    return entropy

def euclidean_distance(coords1, coords2):
    """Calcula a distância Euclidiana entre dois pontos (r, c)."""
    return math.sqrt((coords2[0] - coords1[0])**2 + (coords2[1] - coords1[1])**2)

def pre_calcular_frequencias_e_co_ocorrencias(df_historico):
    """
    Pre-calcula as frequências de cada número e a matriz de co-ocorrência de pares
    para todo o histórico.
    """
    logging.info("⚙️ Pré-calculando frequências de números e co-ocorrências de pares...")
    
    # Frequência de cada número
    all_drawn_numbers = []
    for result_list in df_historico['Resultado'].dropna():
        all_drawn_numbers.extend(result_list)
    number_counts = Counter(all_drawn_numbers)
    total_numbers_drawn = len(all_drawn_numbers)
    
    # Normaliza as frequências
    normalized_frequencies = {num: count / total_numbers_drawn for num, count in number_counts.items()}
    # Garante que todos os números de 1 a 60 estejam presentes
    for i in range(1, TOTAL_NUMBERS + 1):
        if i not in normalized_frequencies:
            normalized_frequencies[i] = 0.0

    # Matriz de co-ocorrência de pares
    co_occurrence_matrix = np.zeros((TOTAL_NUMBERS + 1, TOTAL_NUMBERS + 1), dtype=int)
    for result_list in df_historico['Resultado'].dropna():
        for num1, num2 in combinations(sorted(result_list), 2):
            co_occurrence_matrix[num1][num2] += 1
            co_occurrence_matrix[num2][num1] += 1 # Simétrico

    # Normaliza a matriz de co-ocorrência para probabilidades conjuntas (necessário para Grid4)
    total_pairs = sum(co_occurrence_matrix[i][j] for i in range(1, TOTAL_NUMBERS + 1) for j in range(i + 1, TOTAL_NUMBERS + 1))
    normalized_co_occurrence_matrix = np.zeros_like(co_occurrence_matrix, dtype=float)
    if total_pairs > 0:
        for i in range(1, TOTAL_NUMBERS + 1):
            for j in range(1, TOTAL_NUMBERS + 1):
                normalized_co_occurrence_matrix[i][j] = co_occurrence_matrix[i][j] / total_pairs

    logging.info("✅ Pré-cálculos de frequências e co-ocorrências concluídos.")
    return normalized_frequencies, co_occurrence_matrix, normalized_co_occurrence_matrix

def calculate_digit_sum(number):
    """Calcula a soma dos dígitos de um número."""
    return sum(int(digit) for digit in str(number))

def pre_calculate_historical_profiles(df_historico):
    """
    Pre-calcula perfis históricos para a Ressonância Morfogenética.
    Ex: Média das features para sorteios com 'Valor_Acumulado' alto (proxy de sucesso).
    """
    logging.info("⚙️ Pré-calculando perfis históricos para ressonância morfogenética...")
    
    # Exemplo: Definir "sorteios de alto valor" como aqueles com Valor_Acumulado acima do percentil 75
    if 'Valor_Acumulado' in df_historico.columns and not df_historico['Valor_Acumulado'].isnull().all():
        high_value_threshold = df_historico['Valor_Acumulado'].quantile(0.75)
        df_high_value_draws = df_historico[df_historico['Valor_Acumulado'] >= high_value_threshold].copy()
        logging.info(f"✔️ Identificados {len(df_high_value_draws)} sorteios de alto valor (Valor_Acumulado >= {high_value_threshold:.2f}).")
    else:
        logging.warning("⚠️ Coluna 'Valor_Acumulado' não encontrada ou vazia. Usando todos os sorteios para o perfil.")
        df_high_value_draws = df_historico.copy()

    # Features para o perfil morfogenético (excluir colunas de ID/resultado direto)
    profile_features = [
        'Soma_Total', 'Qtd_Pares', 'Qtd_Impares', 'Media',
        'Entropia_Frequencia_Janela', 'Pos_3D_Densidade_Media', 'Pos_3D_Variancia_Densidade', 'Pos_3D_Entropia_Posicional',
        # Adicione outras features numéricas relevantes que você já calculou
    ]
    
    # Filtrar apenas as features que existem e são numéricas
    existing_profile_features = [f for f in profile_features if f in df_high_value_draws.columns and pd.api.types.is_numeric_dtype(df_high_value_draws[f])]

    if not existing_profile_features:
        logging.warning("⚠️ Nenhuma feature numérica válida encontrada para o perfil morfogenético. O índice será 0.")
        return {'average_profile': None, 'features_used': []}

    # Calcula a média das features para o perfil
    average_profile = df_high_value_draws[existing_profile_features].mean().to_dict()
    
    logging.info("✅ Perfis históricos pré-calculados.")
    return {'average_profile': average_profile, 'features_used': existing_profile_features}


# --- Funções de Machine_Learning_analise_estrutural_grid3.py ---

def analisar_resonance_score_fibonacci(df, co_occurrence_matrix):
    """
    Calcula um score de ressonância Fibonacci para cada sorteio.
    Score baseado em pares de números sorteados cuja diferença é um número Fibonacci,
    ponderado pela frequência de co-ocorrência histórica.
    """
    logging.info("⚙️ Analisando score de ressonância Fibonacciano...")
    df_result = df.copy()
    resonance_scores = []

    for _, row_data in df_result.iterrows():
        current_draw = sorted(list(row_data['Resultado']))
        current_resonance_score = 0.0

        if len(current_draw) < 2:
            resonance_scores.append(0.0)
            continue

        for num1, num2 in combinations(current_draw, 2):
            diff = abs(num1 - num2)
            if diff in FIBONACCI_NUMBERS_SET:
                # Pondera pela frequência de co-ocorrência
                # Adiciona 1 para evitar log(0) se a co-ocorrência for 0
                co_occurrence_freq = co_occurrence_matrix[num1][num2] 
                current_resonance_score += (co_occurrence_freq + 1) * diff # Multiplica pela diferença Fibonacci

        resonance_scores.append(current_resonance_score)

    df_result['Resonance_Score_Fibonacci'] = resonance_scores
    logging.info("✅ Score de ressonância Fibonacciano concluído.")
    return df_result

def analisar_gravitational_pull_score(df, normalized_frequencies):
    """
    Calcula um score de "atração gravitacional" para cada sorteio.
    Baseado na soma das frequências históricas dos números sorteados.
    """
    logging.info("⚙️ Analisando score de atração gravitacional...")
    df_result = df.copy()
    gravitational_pull_scores = []

    for _, row_data in df_result.iterrows():
        current_draw = sorted(list(row_data['Resultado']))
        current_pull_score = 0.0

        for num in current_draw:
            current_pull_score += normalized_frequencies.get(num, 0.0) # Soma as frequências dos números sorteados

        gravitational_pull_scores.append(current_pull_score)

    df_result['Gravitational_Pull_Score'] = gravitational_pull_scores
    logging.info("✅ Score de atração gravitacional concluído.")
    return df_result

def analisar_pattern_distortion_score(df):
    """
    Calcula um score de distorção de padrão para cada sorteio.
    Mede o desvio da distribuição dos números sorteados nas linhas e colunas
    em relação à distribuição uniforme esperada.
    """
    logging.info("⚙️ Analisando score de distorção de padrão...")
    df_result = df.copy()
    distortion_scores = []

    # Calcular a distribuição histórica média de números por linha e coluna
    all_rows = []
    all_cols = []
    for _, row_data in df_result.iterrows():
        for num in row_data['Resultado']:
            r, c = map_number_to_grid_coords(num)
            if r is not None and c is not None:
                all_rows.append(r)
                all_cols.append(c)
    
    # Distribuição esperada (uniforme)
    expected_row_dist = np.full(MATRIX_ROWS, len(all_rows) / MATRIX_ROWS) if len(all_rows) > 0 else np.zeros(MATRIX_ROWS)
    expected_col_dist = np.full(MATRIX_COLS, len(all_cols) / MATRIX_COLS) if len(all_cols) > 0 else np.zeros(MATRIX_COLS)

    for _, row_data in df_result.iterrows():
        current_draw = sorted(list(row_data['Resultado']))
        
        current_row_counts = Counter()
        current_col_counts = Counter()
        for num in current_draw:
            r, c = map_number_to_grid_coords(num)
            if r is not None and c is not None:
                current_row_counts[r] += 1
                current_col_counts[c] += 1
        
        # Converte contagens para arrays para comparação
        actual_row_dist = np.array([current_row_counts.get(r, 0) for r in range(MATRIX_ROWS)])
        actual_col_dist = np.array([current_col_counts.get(c, 0) for c in range(MATRIX_COLS)])

        # Calcula a distância Euclidiana (ou outra métrica de dissimilaridade)
        # Normaliza pelo número de dezenas no sorteio (6) para ter um desvio relativo
        row_deviation = np.linalg.norm(actual_row_dist - (expected_row_dist / (len(df_result) / 6))) if len(df_result) > 0 else 0
        col_deviation = np.linalg.norm(actual_col_dist - (expected_col_dist / (len(df_result) / 6))) if len(df_result) > 0 else 0
        
        # O score de distorção é a soma das deviações
        distortion_scores.append(row_deviation + col_deviation)

    df_result['Pattern_Distortion_Score'] = distortion_scores
    logging.info("✅ Score de distorção de padrão concluído.")
    return df_result

def analisar_spectral_features(df):
    """
    Calcula features espectrais (magnitude da frequência dominante, entropia espectral)
    tratando os números sorteados como um sinal.
    """
    logging.info("⚙️ Analisando features espectrais (Prisma das 9 Frequências)...")
    df_result = df.copy()
    dominant_freq_magnitudes = []
    spectral_entropies = []

    for _, row_data in df_result.iterrows():
        current_draw = sorted(list(row_data['Resultado']))
        
        if len(current_draw) < 2: # Mínimo para FFT
            dominant_freq_magnitudes.append(0.0)
            spectral_entropies.append(0.0)
            continue

        # Trata os números sorteados como um sinal discreto
        signal = np.array(current_draw)
        
        # Aplica a Transformada Rápida de Fourier
        fft_result = fft(signal)
        
        # Calcula a magnitude do espectro (ignora a parte simétrica e o componente DC)
        magnitude_spectrum = np.abs(fft_result[1:len(fft_result)//2]) # Ignora DC e metade simétrica
        
        if len(magnitude_spectrum) == 0:
            dominant_freq_magnitudes.append(0.0)
            spectral_entropies.append(0.0)
            continue

        # Magnitude da frequência dominante
        dominant_magnitude = np.max(magnitude_spectrum)
        dominant_freq_magnitudes.append(dominant_magnitude)

        # Entropia Espectral
        # Normaliza o espectro para que a soma seja 1 (probabilidades)
        normalized_spectrum = magnitude_spectrum / np.sum(magnitude_spectrum)
        spectral_entropy = -np.sum(normalized_spectrum * np.log2(normalized_spectrum + 1e-9)) # Adiciona epsilon para evitar log(0)
        spectral_entropies.append(spectral_entropy)

    df_result['Dominant_Frequency_Magnitude'] = dominant_freq_magnitudes
    df_result['Spectral_Entropy'] = spectral_entropies
    logging.info("✅ Features espectrais concluídas.")
    return df_result

def analisar_sacred_geometry_activation(df):
    """
    Calcula a contagem de ativação da geometria sagrada.
    Conta quantos números sorteados estão no conjunto de "números sagrados".
    """
    logging.info("⚙️ Analisando ativação da geometria sagrada (Catedral Fractal)...")
    df_result = df.copy()
    sacred_counts = []

    for _, row_data in df_result.iterrows():
        current_draw = set(row_data['Resultado'])
        count = sum(1 for num in current_draw if num in SACRED_NUMBERS_SET)
        sacred_counts.append(count)

    df_result['Sacred_Geometry_Activation_Count'] = sacred_counts
    logging.info("✅ Contagem de ativação da geometria sagrada concluída.")
    return df_result

def gerar_relatorios_grid3(df_com_features, output_dir):
    """
    Gera relatórios textuais e visuais das novas features "caóticas" do Grid3.
    """
    logging.info("⚙️ Gerando relatórios de análise estrutural do grid 3 (caos avançado)...")

    if df_com_features.empty:
        logging.warning("⚠️ DataFrame vazio para gerar relatórios de caos.")
        return

    # Gráfico de evolução do Score de Ressonância Fibonacci
    if 'Resonance_Score_Fibonacci' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Resonance_Score_Fibonacci', marker='o', markersize=4, linewidth=1, color='darkcyan')
        plt.title('Evolução do Score de Ressonância Fibonacciano por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Score de Ressonância')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico = os.path.join(output_dir, "evolucao_resonance_score_fibonacci.png")
        plt.savefig(caminho_grafico)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do score de ressonância Fibonacci salvo: {caminho_grafico}")

    # Gráfico de evolução do Score de Atração Gravitacional
    if 'Gravitational_Pull_Score' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Gravitational_Pull_Score', marker='o', markersize=4, linewidth=1, color='olive')
        plt.title('Evolução do Score de Atração Gravitacional por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Score de Atração')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico = os.path.join(output_dir, "evolucao_gravitational_pull_score.png")
        plt.savefig(caminho_grafico)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do score de atração gravitacional salvo: {caminho_grafico}")

    # Gráfico de evolução do Score de Distorção de Padrão
    if 'Pattern_Distortion_Score' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Pattern_Distortion_Score', marker='o', markersize=4, linewidth=1, color='teal')
        plt.title('Evolução do Score de Distorção de Padrão por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Score de Distorção')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico = os.path.join(output_dir, "evolucao_pattern_distortion_score.png")
        plt.savefig(caminho_grafico)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do score de distorção de padrão salvo: {caminho_grafico}")

    # Gráfico de evolução da Magnitude da Frequência Dominante
    if 'Dominant_Frequency_Magnitude' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Dominant_Frequency_Magnitude', marker='o', markersize=4, linewidth=1, color='darkgreen')
        plt.title('Evolução da Magnitude da Frequência Dominante por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Magnitude')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico = os.path.join(output_dir, "evolucao_dominant_frequency_magnitude.png")
        plt.savefig(caminho_grafico)
        plt.close()
        logging.info(f"📈 Gráfico de evolução da magnitude da frequência dominante salvo: {caminho_grafico}")

    # Gráfico de evolução da Entropia Espectral
    if 'Spectral_Entropy' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Spectral_Entropy', marker='o', markersize=4, linewidth=1, color='darkviolet')
        plt.title('Evolução da Entropia Espectral por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Entropia Espectral')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico = os.path.join(output_dir, "evolucao_spectral_entropy.png")
        plt.savefig(caminho_grafico)
        plt.close()
        logging.info(f"📈 Gráfico de evolução da entropia espectral salvo: {caminho_grafico}")

    # Gráfico de evolução da Contagem de Ativação da Geometria Sagrada
    if 'Sacred_Geometry_Activation_Count' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Sacred_Geometry_Activation_Count', marker='o', markersize=4, linewidth=1, color='gold')
        plt.title('Evolução da Contagem de Ativação da Geometria Sagrada por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Contagem de Ativação')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico = os.path.join(output_dir, "evolucao_sacred_geometry_activation_count.png")
        plt.savefig(caminho_grafico)
        plt.close()
        logging.info(f"📈 Gráfico de evolução da contagem de ativação da geometria sagrada salvo: {caminho_grafico}")


    # Relatório textual
    relatorio_txt_path = os.path.join(output_dir, "relatorio_analise_estrutural_grid3.txt")
    with open(relatorio_txt_path, "w", encoding="utf-8") as f:
        f.write("--- Relatório de Análise Estrutural da Matriz da Mega-Sena (Caos e Misticismo) ---\n\n")
        f.write(f"Data de Geração: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        
        f.write("Sumário das Novas Features 'Caóticas' e 'Místicas':\n")
        features_sumario = [
            'Resonance_Score_Fibonacci', 'Gravitational_Pull_Score', 'Pattern_Distortion_Score',
            'Dominant_Frequency_Magnitude', 'Spectral_Entropy', 'Sacred_Geometry_Activation_Count'
        ]
        features_sumario_exist = [f for f in features_sumario if f in df_com_features.columns]
        if features_sumario_exist:
            f.write(df_com_features[features_sumario_exist].describe().to_string() + "\n\n")
        else:
            f.write("Nenhuma feature 'caótica' ou 'mística' avançada disponível para sumário.\n\n")

        f.write("Interpretação das Métricas:\n"),
        f.write("- **Resonance_Score_Fibonacci**: Indica o quão 'ressonante' um sorteio é com base em relações Fibonacci entre seus números e sua co-ocorrência histórica. Valores altos sugerem um alinhamento com padrões Fibonacci.\n")
        f.write("- **Gravitational_Pull_Score**: Mede a 'atração gravitacional' de um sorteio, refletindo o quanto seus números estão alinhados com os números historicamente mais frequentes. Um score alto indica que o sorteio é composto por números 'populares'.\n")
        f.write("- **Pattern_Distortion_Score**: Quantifica o desvio do sorteio em relação aos padrões de distribuição esperados nas linhas e colunas da matriz. Um score alto sugere um sorteio 'distorcido' ou 'anômalo' espacialmente.\n")
        f.write("- **Dominant_Frequency_Magnitude**: Representa a força do padrão 'sonoro' mais proeminente dentro da sequência ordenada dos números sorteados. Um valor alto indica um padrão repetitivo forte.\n")
        f.write("- **Spectral_Entropy**: Mede a aleatoriedade ou 'desordem' do espectro de frequências dos números sorteados. Alta entropia = espectro mais plano (mais aleatório); Baixa entropia = picos no espectro (padrões mais definidos).\n")
        f.write("- **Sacred_Geometry_Activation_Count**: Conta quantos números sorteados pertencem a um conjunto predefinido de 'números sagrados' ou com significado geométrico/matemático. Um valor alto pode sugerir um sorteio 'alinhado' com esses conceitos.\n")

    logging.info(f"📄 Relatório de análise estrutural do grid 3 (caos avançado) salvo: {relatorio_txt_path}")
    logging.info("✅ Geração de relatórios de caos avançado concluída.")


# --- Funções de Machine_Learning_analise_estrutural_grid4.py ---

def analisar_quantum_entanglement_score(df, co_occurrence_matrix):
    """
    Calcula um score de "entrelaçamento quântico" (proxy).
    Combina proximidade espacial no grid com co-ocorrência histórica.
    """
    logging.info("⚙️ Analisando score de entrelaçamento quântico...")
    df_result = df.copy()
    entanglement_scores = []

    for _, row_data in df_result.iterrows():
        current_draw = sorted(list(row_data['Resultado']))
        current_entanglement_score = 0.0

        if len(current_draw) < 2:
            entanglement_scores.append(0.0)
            continue

        draw_coords = {num: map_number_to_grid_coords(num) for num in current_draw}

        for num1, num2 in combinations(current_draw, 2):
            coords1, coords2 = draw_coords[num1], draw_coords[num2]

            if None in coords1 or None in coords2:
                continue
            
            dist = euclidean_distance(coords1, coords2)
            
            # Pondera pela distância (inversamente) e frequência de co-ocorrência
            # Adiciona 1 à distância para evitar divisão por zero e suavizar o efeito
            if dist == 0: # Mesma posição (improvável para números diferentes)
                spatial_factor = 10.0 # Grande peso se estiverem na mesma "célula" (conceitual)
            else:
                spatial_factor = 1.0 / (dist + 1)
            
            # A co-ocorrência pode ser zero, então adicionamos 1 para o log ou para evitar zero
            co_occurrence_factor = co_occurrence_matrix[num1][num2] + 1 
            
            current_entanglement_score += spatial_factor * co_occurrence_factor
        
        entanglement_scores.append(current_entanglement_score)

    df_result['Quantum_Entanglement_Score'] = entanglement_scores
    logging.info("✅ Score de entrelaçamento quântico concluído.")
    return df_result

def analisar_harmonic_deviation_score(df):
    """
    Mede o desvio dos números sorteados de uma progressão harmônica ideal.
    Considera os números sorteados em ordem crescente.
    """
    logging.info("⚙️ Analisando desvio da série harmônica...")
    df_result = df.copy()
    harmonic_deviations = []

    for _, row_data in df_result.iterrows():
        current_draw = sorted(list(row_data['Resultado']))
        current_deviation = 0.0

        if len(current_draw) < 2:
            harmonic_deviations.append(0.0)
            continue

        # Razões dos números sorteados: N2/N1, N3/N2, N4/N3, N5/N4, N6/N5
        draw_ratios = []
        for i in range(len(current_draw) - 1):
            if current_draw[i] != 0: # Evita divisão por zero
                draw_ratios.append(current_draw[i+1] / current_draw[i])
            else:
                draw_ratios.append(np.nan) # Se o primeiro for 0, a razão é indefinida
        
        ideal_ratios = [1.5, 1.4, 1.3, 1.2, 1.1] # Exemplo de "harmonia" de progressão

        for i, ratio in enumerate(draw_ratios):
            if not np.isnan(ratio) and i < len(ideal_ratios):
                current_deviation += abs(ratio - ideal_ratios[i]) # Soma as diferenças absolutas

        harmonic_deviations.append(current_deviation)

    df_result['Harmonic_Deviation_Score'] = harmonic_deviations
    logging.info("✅ Desvio da série harmônica concluído.")
    return df_result

def calculate_lyapunov_proxy_draw(numbers):
    """
    Calcula um proxy para o expoente de Lyapunov para uma sequência de números.
    Mede a taxa de divergência de "trajetórias" próximas.
    Aqui, aplicado às diferenças consecutivas dos números sorteados.
    """
    if len(numbers) < 3: # Precisa de pelo menos 3 números para 2 diferenças
        return 0.0

    sorted_numbers = sorted(numbers)
    differences = [sorted_numbers[i] - sorted_numbers[i-1] for i in range(1, len(sorted_numbers))]

    if len(differences) < 2:
        return 0.0

    lyapunov_terms = []
    for i in range(1, len(differences)):
        if differences[i-1] != 0: # Evita divisão por zero
            term = math.log(abs(differences[i] / differences[i-1]))
            lyapunov_terms.append(term)
        else:
            lyapunov_terms.append(0.0) # Se a diferença anterior for 0, não contribui para divergência

    if lyapunov_terms:
        return np.mean(lyapunov_terms)
    return 0.0

def analisar_lyapunov_proxy(df):
    """
    Aplica o cálculo do proxy do expoente de Lyapunov para cada sorteio.
    """
    logging.info("⚙️ Analisando proxy do expoente de Lyapunov...")
    df_result = df.copy()
    lyapunov_proxies = []

    for _, row_data in df_result.iterrows():
        current_draw = list(row_data['Resultado'])
        lyapunov_proxies.append(calculate_lyapunov_proxy_draw(current_draw))

    df_result['Lyapunov_Proxy_Draw'] = lyapunov_proxies
    logging.info("✅ Proxy do expoente de Lyapunov concluído.")
    return df_result

def calculate_information_content_draw(numbers, normalized_frequencies, normalized_co_occurrence_matrix):
    """
    Calcula o conteúdo de informação (surpresa) de um sorteio.
    Baseado na probabilidade individual dos números e na probabilidade conjunta dos pares.
    """
    if len(numbers) == 0:
        return 0.0

    info_content = 0.0
    
    # Informação dos números individuais: -log2(P(num))
    for num in numbers:
        prob_num = normalized_frequencies.get(num, 1e-9) # Adiciona epsilon para evitar log(0)
        info_content += -math.log2(prob_num)

    # Informação dos pares: -log2(P(num1, num2))
    for num1, num2 in combinations(sorted(numbers), 2):
        co_occurrence_prob = normalized_co_occurrence_matrix[num1][num2]
        if co_occurrence_prob > 0:
            info_content += -math.log2(co_occurrence_prob)
        else:
            info_content += -math.log2(1e-9) # Grande surpresa para par nunca visto

    return info_content

def analisar_information_content(df, normalized_frequencies, normalized_co_occurrence_matrix):
    """
    Aplica o cálculo do conteúdo de informação para cada sorteio.
    """
    logging.info("⚙️ Analisando conteúdo de informação do sorteio...")
    df_result = df.copy()
    information_contents = []

    for _, row_data in df_result.iterrows():
        current_draw = list(row_data['Resultado'])
        information_contents.append(calculate_information_content_draw(current_draw, normalized_frequencies, normalized_co_occurrence_matrix))

    df_result['Information_Content_Draw'] = information_contents
    logging.info("✅ Conteúdo de informação do sorteio concluído.")
    return df_result

def calculate_lempel_ziv_complexity_parity(numbers):
    """
    Calcula a complexidade de Lempel-Ziv (LZ76) da sequência de paridade.
    Converte os números em uma sequência binária (par/ímpar) e mede a complexidade.
    """
    if len(numbers) == 0:
        return 0.0

    # Converte a sequência de números para uma sequência binária de paridade
    # '0' para par, '1' para ímpar
    binary_sequence = "".join(['0' if n % 2 == 0 else '1' for n in sorted(numbers)])

    # Implementação do algoritmo Lempel-Ziv (LZ76)
    n = len(binary_sequence)
    if n == 0:
        return 0.0

    dictionary = set()
    c = 0
    i = 0
    k = 1

    while k <= n:
        current_substring = binary_sequence[i:k]
        if current_substring in dictionary:
            k += 1
        else:
            dictionary.add(current_substring)
            c += 1
            i = k - 1 # Início do próximo padrão é o final do padrão atual
            k = i + 1 # Começa a buscar o próximo padrão a partir do novo 'i'

    # Normaliza a complexidade de Lempel-Ziv
    # A complexidade teórica máxima é n / log2(n)
    if n > 0 and math.log2(n) > 0:
        return c / (n / math.log2(n))
    return 0.0

def analisar_lempel_ziv_complexity(df):
    """
    Aplica o cálculo da complexidade de Lempel-Ziv para cada sorteio.
    """
    logging.info("⚙️ Analisando complexidade de Lempel-Ziv (paridade)...")
    df_result = df.copy()
    lz_complexities = []

    for _, row_data in df_result.iterrows():
        current_draw = list(row_data['Resultado'])
        lz_complexities.append(calculate_lempel_ziv_complexity_parity(current_draw))

    df_result['Lempel_Ziv_Complexity_Parity'] = lz_complexities
    logging.info("✅ Complexidade de Lempel-Ziv (paridade) concluída.")
    return df_result


def gerar_relatorios_grid4(df_com_features, output_dir):
    """
    Gera relatórios textuais e visuais das novas features "caóticas" do Grid4.
    """
    logging.info("⚙️ Gerando relatórios de análise estrutural do grid 4 (caos avançado)...")

    if df_com_features.empty:
        logging.warning("⚠️ DataFrame vazio para gerar relatórios de caos.")
        return

    # Gráfico de evolução do Score de Entrelaçamento Quântico
    if 'Quantum_Entanglement_Score' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Quantum_Entanglement_Score', marker='o', markersize=4, linewidth=1, color='darkmagenta')
        plt.title('Evolução do Score de Entrelaçamento Quântico por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Score de Entrelaçamento')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico = os.path.join(output_dir, "evolucao_quantum_entanglement_score.png")
        plt.savefig(caminho_grafico)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do score de entrelaçamento quântico salvo: {caminho_grafico}")

    # Gráfico de evolução do Desvio da Série Harmônica
    if 'Harmonic_Deviation_Score' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Harmonic_Deviation_Score', marker='o', markersize=4, linewidth=1, color='darkgoldenrod')
        plt.title('Evolução do Desvio da Série Harmônica por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Desvio Harmônico')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico = os.path.join(output_dir, "evolucao_harmonic_deviation_score.png")
        plt.savefig(caminho_grafico)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do desvio harmônico salvo: {caminho_grafico}")

    # Gráfico de evolução do Proxy do Expoente de Lyapunov
    if 'Lyapunov_Proxy_Draw' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Lyapunov_Proxy_Draw', marker='o', markersize=4, linewidth=1, color='firebrick')
        plt.title('Evolução do Proxy do Expoente de Lyapunov por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Proxy Lyapunov')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico = os.path.join(output_dir, "evolucao_lyapunov_proxy_draw.png")
        plt.savefig(caminho_grafico)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do proxy de Lyapunov salvo: {caminho_grafico}")

    # Gráfico de evolução do Conteúdo de Informação do Sorteio
    if 'Information_Content_Draw' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Information_Content_Draw', marker='o', markersize=4, linewidth=1, color='darkslateblue')
        plt.title('Evolução do Conteúdo de Informação do Sorteio por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Conteúdo de Informação')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico = os.path.join(output_dir, "evolucao_information_content_draw.png")
        plt.savefig(caminho_grafico)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do conteúdo de informação salvo: {caminho_grafico}")

    # Gráfico de evolução da Complexidade de Lempel-Ziv (Paridade)
    if 'Lempel_Ziv_Complexity_Parity' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Lempel_Ziv_Complexity_Parity', marker='o', markersize=4, linewidth=1, color='forestgreen')
        plt.title('Evolução da Complexidade de Lempel-Ziv (Paridade) por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Complexidade LZ')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico = os.path.join(output_dir, "evolucao_lempel_ziv_complexity_parity.png")
        plt.savefig(caminho_grafico)
        plt.close()
        logging.info(f"📈 Gráfico de evolução da complexidade de Lempel-Ziv salvo: {caminho_grafico}")


    # Relatório textual
    relatorio_txt_path = os.path.join(output_dir, "relatorio_analise_estrutural_grid4.txt")
    with open(relatorio_txt_path, "w", encoding="utf-8") as f:
        f.write("--- Relatório de Análise Estrutural da Matriz da Mega-Sena (Teoria do Caos e Informação) ---\n\n")
        f.write(f"Data de Geração: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        
        f.write("Sumário das Novas Features 'Caóticas' e de 'Informação':\n")
        features_sumario = [
            'Quantum_Entanglement_Score', 'Harmonic_Deviation_Score', 'Lyapunov_Proxy_Draw',
            'Information_Content_Draw', 'Lempel_Ziv_Complexity_Parity'
        ]
        features_sumario_exist = [f for f in features_sumario if f in df_com_features.columns]
        if features_sumario_exist:
            f.write(df_com_features[features_sumario_exist].describe().to_string() + "\n\n")
        else:
            f.write("Nenhuma feature 'caótica' ou de 'informação' avançada disponível para sumário.\n\n")

        f.write("Interpretação das Métricas:\n")
        f.write("- **Quantum_Entanglement_Score**: Um proxy para o \"entrelaçamento\" dos números sorteados, combinando sua proximidade espacial e co-ocorrência histórica. Valores altos sugerem uma forte \"ligação\" entre os números do sorteio.\n")
        f.write("- **Harmonic_Deviation_Score**: Mede o quanto a sequência ordenada dos números sorteados se desvia de uma progressão harmônica ideal. Um score baixo indica maior \"harmonia\" ou \"ordem\" na sequência.\n")
        f.write("- **Lyapunov_Proxy_Draw**: Um proxy para o expoente de Lyapunov, indicando a taxa de divergência das diferenças entre números consecutivos. Valores mais altos sugerem um comportamento mais \"caótico\" ou imprevisível dentro do sorteio.\n")
        f.write("- **Information_Content_Draw**: Quantifica a \"surpresa\" ou a quantidade de informação contida em um sorteio. Sorteios com números ou pares raros terão um conteúdo de informação mais alto.\n")
        f.write("- **Lempel_Ziv_Complexity_Parity**: Mede a complexidade algorítmica da sequência de paridade (par/ímpar) dos números sorteados. Um valor alto indica uma sequência mais complexa e menos previsível.\n")

    logging.info(f"📄 Relatório de análise estrutural do grid 4 (caos avançado) salvo: {relatorio_txt_path}")
    logging.info("✅ Geração de relatórios de caos avançado concluída.")


# --- Funções de Machine_Learning_analise_estrutural_grid5.py ---

def analisar_synchronicity_score(df):
    """
    Calcula um score de sincronicidade numérica para cada sorteio.
    Baseado em:
    1. Pares de números com soma de dígitos específica (ex: 7, 11, 22).
    2. Números que formam uma linha ou coluna perfeita na matriz (mesma linha/coluna).
    """
    logging.info("⚙️ Analisando score de sincronicidade numérica...")
    df_result = df.copy()
    synchronicity_scores = []

    for _, row_data in df_result.iterrows():
        current_draw = sorted(list(row_data['Resultado']))
        current_sync_score = 0
        
        if len(current_draw) < 2:
            synchronicity_scores.append(0)
            continue

        # 1. Somas de dígitos específicas
        for num in current_draw:
            digit_sum = calculate_digit_sum(num)
            if digit_sum in [7, 11, 22]: # Números "mestres" ou significativos
                current_sync_score += 1 # Cada número com soma de dígitos "sincronizada"

        # 2. Pares na mesma linha ou coluna da matriz
        draw_coords = {num: map_number_to_grid_coords(num) for num in current_draw}
        for num1, num2 in combinations(current_draw, 2):
            coords1, coords2 = draw_coords[num1], draw_coords[num2]
            if None in coords1 or None in coords2:
                continue
            if coords1[0] == coords2[0] or coords1[1] == coords2[1]: # Mesma linha ou mesma coluna
                current_sync_score += 1 # Cada par alinhado contribui

        synchronicity_scores.append(current_sync_score)

    df_result['Synchronicity_Score'] = synchronicity_scores
    logging.info("✅ Score de sincronicidade numérica concluído.")
    return df_result

def analisar_morphic_resonance_index(df, historical_profile):
    """
    Calcula um índice de ressonância morfogenética.
    Mede a similaridade do sorteio atual com o perfil médio de sorteios "bem-sucedidos" históricos.
    """
    logging.info("⚙️ Analisando índice de ressonância morfogenética...")
    df_result = df.copy()
    morphic_resonance_indices = []

    avg_profile = historical_profile['average_profile']
    features_used = historical_profile['features_used']

    if avg_profile is None or not features_used:
        logging.warning("⚠️ Perfil histórico não disponível ou sem features. Índice de ressonância morfogenética será 0.")
        df_result['Morphic_Resonance_Index'] = 0.0
        return df_result

    for _, row_data in df_result.iterrows():
        current_resonance = 0.0
        for feature in features_used:
            if feature in row_data and feature in avg_profile:
                current_value = row_data[feature]
                avg_value = avg_profile[feature]
                
                if pd.isna(current_value) or pd.isna(avg_value):
                    continue # Ignora se algum valor for NaN

                # Calcula a diferença absoluta e inverte (menor diferença = maior ressonância)
                # Adiciona 1 para evitar divisão por zero se a diferença for 0
                diff = abs(current_value - avg_value)
                if avg_value != 0: # Normaliza pela média para tornar comparável entre features
                    current_resonance += 1.0 / (diff / abs(avg_value) + 1e-9) # Adiciona epsilon para evitar divisão por zero
                else: # Se a média histórica for 0, e o valor atual também for 0, é uma ressonância perfeita
                    if current_value == 0:
                        current_resonance += 1000 # Valor alto para ressonância perfeita com zero
                    else:
                        current_resonance += 0 # Nenhuma ressonância se a média é 0 e o valor atual não

        morphic_resonance_indices.append(current_resonance)

    df_result['Morphic_Resonance_Index'] = morphic_resonance_indices
    logging.info("✅ Índice de ressonância morfogenética concluído.")
    return df_result

def analisar_cosmic_asymmetry_index(df):
    """
    Calcula um índice de assimetria cósmica.
    Mede o desequilíbrio na distribuição dos números sorteados em metades da grade.
    Ex: Números 1-30 vs 31-60, ou linhas 0-2 vs 3-5.
    """
    logging.info("⚙️ Analisando índice de assimetria cósmica...")
    df_result = df.copy()
    asymmetry_indices = []

    for _, row_data in df_result.iterrows():
        current_draw = list(row_data['Resultado'])
        
        count_low_half = sum(1 for num in current_draw if 1 <= num <= 30)
        count_high_half = sum(1 for num in current_draw if 31 <= num <= 60)
        
        count_top_rows = 0
        count_bottom_rows = 0
        for num in current_draw:
            r, _ = map_number_to_grid_coords(num)
            if r is not None:
                if 0 <= r <= 2: # Linhas 0, 1, 2
                    count_top_rows += 1
                elif 3 <= r <= 5: # Linhas 3, 4, 5
                    count_bottom_rows += 1
        
        # Assimetria por valor (metades)
        total_half = count_low_half + count_high_half
        asymmetry_half = abs(count_low_half - count_high_half) / total_half if total_half > 0 else 0

        # Assimetria por posição na grade (linhas)
        total_rows = count_top_rows + count_bottom_rows
        asymmetry_rows = abs(count_top_rows - count_bottom_rows) / total_rows if total_rows > 0 else 0

        # Combina as assimetrias
        asymmetry_indices.append(asymmetry_half + asymmetry_rows)

    df_result['Cosmic_Asymmetry_Index'] = asymmetry_indices
    logging.info("✅ Índice de assimetria cósmica concluído.")
    return df_result

def analisar_standing_wave_pattern_score(df):
    """
    Calcula um score de padrão de ondas estacionárias.
    Analisa a distribuição dos intervalos entre os números sorteados.
    Um score alto indica que os intervalos tendem a ser múltiplos de um valor comum ou seguir um padrão rítmico.
    """
    logging.info("⚙️ Analisando score de padrão de ondas estacionárias...")
    df_result = df.copy()
    standing_wave_scores = []

    for _, row_data in df_result.iterrows():
        current_draw = sorted(list(row_data['Resultado']))
        current_wave_score = 0.0

        if len(current_draw) < 2:
            standing_wave_scores.append(0.0)
            continue

        gaps = [current_draw[i+1] - current_draw[i] for i in range(len(current_draw) - 1)]
        
        if not gaps:
            standing_wave_scores.append(0.0)
            continue

        # Encontrar o MDC (Maior Divisor Comum) de todos os gaps para ver se há um "ritmo"
        def gcd(a, b):
            while b:
                a, b = b, a % b
            return a

        current_gcd = gaps[0]
        for i in range(1, len(gaps)):
            current_gcd = gcd(current_gcd, gaps[i])
        
        # Se o MDC for alto, sugere um padrão rítmico
        current_wave_score += current_gcd # Contribuição do MDC

        # Contar a frequência de gaps repetidos (sugere "harmonia")
        gap_counts = Counter(gaps)
        for gap_val, count in gap_counts.items():
            if count > 1:
                current_wave_score += (count - 1) * gap_val # Mais pontos para gaps repetidos e maiores

        standing_wave_scores.append(current_wave_score)

    df_result['Standing_Wave_Pattern_Score'] = standing_wave_scores
    logging.info("✅ Score de padrão de ondas estacionárias concluído.")
    return df_result


def gerar_relatorios_grid5(df_com_features, output_dir):
    """
    Gera relatórios textuais e visuais das novas features "cósmicas" do Grid5.
    """
    logging.info("⚙️ Gerando relatórios de análise estrutural do grid 5 (cósmica)...")

    if df_com_features.empty:
        logging.warning("⚠️ DataFrame vazio para gerar relatórios de caos.")
        return

    # Gráfico de evolução do Score de Sincronicidade Numérica
    if 'Synchronicity_Score' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Synchronicity_Score', marker='o', markersize=4, linewidth=1, color='darkred')
        plt.title('Evolução do Score de Sincronicidade Numérica por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Score de Sincronicidade')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico = os.path.join(output_dir, "evolucao_synchronicity_score.png")
        plt.savefig(caminho_grafico)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do score de sincronicidade numérica salvo: {caminho_grafico}")

    # Gráfico de evolução do Índice de Ressonância Morfogenética
    if 'Morphic_Resonance_Index' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Morphic_Resonance_Index', marker='o', markersize=4, linewidth=1, color='darkblue')
        plt.title('Evolução do Índice de Ressonância Morfogenética por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Índice de Ressonância')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico = os.path.join(output_dir, "evolucao_morphic_resonance_index.png")
        plt.savefig(caminho_grafico)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do índice de ressonância morfogenética salvo: {caminho_grafico}")

    # Gráfico de evolução do Índice de Assimetria Cósmica
    if 'Cosmic_Asymmetry_Index' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Cosmic_Asymmetry_Index', marker='o', markersize=4, linewidth=1, color='darkgreen')
        plt.title('Evolução do Índice de Assimetria Cósmica por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Índice de Assimetria')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico = os.path.join(output_dir, "evolucao_cosmic_asymmetry_index.png")
        plt.savefig(caminho_grafico)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do índice de assimetria cósmica salvo: {caminho_grafico}")

    # Gráfico de evolução do Score de Padrão de Ondas Estacionárias
    if 'Standing_Wave_Pattern_Score' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Standing_Wave_Pattern_Score', marker='o', markersize=4, linewidth=1, color='darkorange')
        plt.title('Evolução do Score de Padrão de Ondas Estacionárias por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Score de Ondas Estacionárias')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico = os.path.join(output_dir, "evolucao_standing_wave_pattern_score.png")
        plt.savefig(caminho_grafico)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do score de padrão de ondas estacionárias salvo: {caminho_grafico}")


    # Relatório textual
    relatorio_txt_path = os.path.join(output_dir, "relatorio_analise_estrutural_grid5.txt")
    with open(relatorio_txt_path, "w", encoding="utf-8") as f:
        f.write("--- Relatório de Análise Estrutural da Matriz da Mega-Sena (Cósmica e Metafísica) ---\n\n")
        f.write(f"Data de Geração: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        
        f.write("Sumário das Novas Features 'Cósmicas' e 'Metafísicas':\n")
        features_sumario = [
            'Synchronicity_Score', 'Morphic_Resonance_Index', 'Cosmic_Asymmetry_Index',
            'Standing_Wave_Pattern_Score'
        ]
        features_sumario_exist = [f for f in features_sumario if f in df_com_features.columns]
        if features_sumario_exist:
            f.write(df_com_features[features_sumario_exist].describe().to_string() + "\n\n")
        else:
            f.write("Nenhuma feature 'cósmica' ou 'metafísica' avançada disponível para sumário.\n\n")

        f.write("Interpretação das Métricas:\n")
        f.write("- **Synchronicity_Score**: Indica a presença de \"coincidências significativas\" dentro de um sorteio, como somas de dígitos específicas ou alinhamentos na matriz. Um score alto sugere um sorteio com padrões ocultos e incomuns.\n")
        f.write("- **Morphic_Resonance_Index**: Mede o quão \"ressonante\" o sorteio atual é com o perfil médio de sorteios historicamente \"bem-sucedidos\" ou \"anômalos\". Um índice alto pode indicar uma \"atração\" a esses padrões.\n")
        f.write("- **Cosmic_Asymmetry_Index**: Quantifica o desequilíbrio na distribuição dos números sorteados em diferentes seções da grade (ex: metades, quadrantes). Um índice alto sugere uma \"assimetria fundamental\" no sorteio.\n")
        f.write("- **Standing_Wave_Pattern_Score**: Analisa os intervalos entre os números sorteados para identificar \"ondas estacionárias\" ou padrões rítmicos. Um score alto sugere que os intervalos seguem um ritmo ou múltiplo comum.\n")

    logging.info(f"📄 Relatório de análise estrutural do grid 5 (cósmica) salvo: {relatorio_txt_path}")
    logging.info("✅ Geração de relatórios de caos avançado concluída.")



# --- Constantes da Matriz Mega Sena (6 linhas x 10 colunas) ---
MATRIX_ROWS = 6
MATRIX_COLS = 10
TOTAL_NUMBERS = 60

# --- Conjunto de Números Primos até 60 ---
PRIMES_UP_TO_60 = {2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59}

# Mapeamento de dias da semana para numérico (0=Segunda-feira, 6=Domingo)
DIA_SEMANA_MAP = {
    'Segunda-feira': 0,
    'Terça-feira': 1,
    'Quarta-feira': 2,
    'Quinta-feira': 3,
    'Sexta-feira': 4,
    'Sábado': 5,
    'Domingo': 6
}
NUMERIC_DIA_SEMANA_MAP = {v: k for k, v in DIA_SEMANA_MAP.items()} # Inverso para relatórios

# --- Funções Auxiliares Comuns ---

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
        if all(col in df.columns for col in ['N1', 'N2', 'N3', 'N4', 'N5', 'N6']):
            logging.info("Criando coluna 'Resultado' a partir de N1-N6.")
            df['Resultado'] = df[['N1', 'N2', 'N3', 'N4', 'N5', 'N6']].values.tolist()
        else:
            logging.error("❌ Coluna 'Resultado' e N1-N6 não encontradas. Necessário para análise estrutural.")
            return None
    elif not df['Resultado'].apply(lambda x: isinstance(x, list) and all(isinstance(n, int) for n in x)).all():
        logging.info("Transformando coluna 'Resultado' em lista de inteiros (garantia).")
        # Tenta converter para lista de int, lida com strings de lista ou valores únicos
        def parse_result_list(val):
            if isinstance(val, list):
                return [int(n) for n in val if pd.notna(n)]
            if isinstance(val, str):
                try:
                    # Tenta avaliar como uma lista de Python
                    parsed = eval(val)
                    if isinstance(parsed, list):
                        return [int(n) for n in parsed if pd.notna(n)]
                except (SyntaxError, NameError):
                    pass
                # Tenta extrair números de uma string formatada (ex: "1,2,3")
                nums = re.findall(r'\d+', val)
                return [int(n) for n in nums]
            if pd.isna(val):
                return None
            return [int(val)] # Se for um único número, transforma em lista

        df['Resultado'] = df['Resultado'].apply(parse_result_list)
        df.dropna(subset=['Resultado'], inplace=True)


    # Garantir que 'Data' é datetime e derivar 'Dia_Semana' se necessário
    if 'Data' in df.columns:
        df['Data'] = pd.to_datetime(df['Data'], errors='coerce')
        df = df.dropna(subset=['Data']) # Use atribuição direta
        
        # PRIORIDADE: Derivar Dia_Semana_Numeric diretamente de dt.dayofweek
        logging.info("Derivando 'Dia_Semana_Numeric' da coluna 'Data.dt.dayofweek'.")
        df['Dia_Semana_Numeric'] = df['Data'].dt.dayofweek # Retorna 0=Seg, 1=Ter, ..., 6=Dom
        df['Dia_Semana_Numeric'] = df['Dia_Semana_Numeric'].fillna(-1).astype(int) # Preenche NaNs e garante int

        # Se 'Dia_Semana' (string) não existe, cria a partir de Dia_Semana_Numeric
        if 'Dia_Semana' not in df.columns:
            logging.info("Criando coluna 'Dia_Semana' (string) a partir de 'Dia_Semana_Numeric'.")
            df['Dia_Semana'] = df['Dia_Semana_Numeric'].map(NUMERIC_DIA_SEMANA_MAP).fillna('Desconhecido')
        else: # Se 'Dia_Semana' já existe, garante que está consistente com o numérico
            if df['Dia_Semana'].dtype == 'object': # Se for string, apenas loga
                logging.info("Coluna 'Dia_Semana' (string) já existe.")
            elif pd.api.types.is_numeric_dtype(df['Dia_Semana']): # Se for numérico, pode ser redundante ou inconsistente
                logging.warning("⚠️ Coluna 'Dia_Semana' existe e é numérica, o que pode ser redundante com 'Dia_Semana_Numeric'.")
                df['Dia_Semana'] = df['Dia_Semana'].map(NUMERIC_DIA_SEMANA_MAP).fillna('Desconhecido')
            else:
                logging.warning("⚠️ Coluna 'Dia_Semana' existe mas não é string ou numérica. Não será usada.")
                df['Dia_Semana'] = 'Desconhecido' # Fallback para string

    else:
        logging.warning("⚠️ Coluna 'Data' não encontrada. Não será possível derivar 'Dia_Semana'.")
        df['Dia_Semana_Numeric'] = -1 # Default para não mapeado
        df['Dia_Semana'] = 'Desconhecido' # Default para string


    # Ordenar por concurso para garantir a ordem temporal
    if 'Concurso' in df.columns:
        df = df.sort_values(by='Concurso').reset_index(drop=True)
    else:
        logging.warning("⚠️ Coluna 'Concurso' não encontrada. A ordem temporal pode ser inconsistente.")

    return df

def map_number_to_grid_coords(number):
    """
    Mapeia um número de 1 a 60 para coordenadas (linha, coluna) em uma matriz 6x10.
    Linhas: 0-5, Colunas: 0-9
    """
    if not 1 <= number <= TOTAL_NUMBERS:
        return None, None # Número fora do range
    
    adjusted_number = number - 1 # Ajusta para índice base 0
    row = adjusted_number // MATRIX_COLS
    col = adjusted_number % MATRIX_COLS
    return row, col

def calculate_digit_sum(number):
    """Calcula a soma dos dígitos de um número."""
    return sum(int(digit) for digit in str(number))

def euclidean_distance(coords1, coords2):
    """Calcula a distância Euclidiana entre dois pontos (r, c)."""
    return math.sqrt((coords2[0] - coords1[0])**2 + (coords2[1] - coords1[1])**2)

def calculate_shannon_entropy(probabilities):
    """
    Calcula a Entropia de Shannon para uma distribuição de probabilidades.
    H(X) = - sum(p * log2(p))
    Ignora probabilidades zero (pois p * log2(p) para p=0 é 0).
    """
    entropy = 0.0
    for p in probabilities:
        if p > 0:
            entropy -= p * math.log2(p)
    return entropy

def pre_calculate_historical_stats(df_historico):
    """
    Pre-calcula estatísticas históricas (média, desvio padrão) para features numéricas
    que serão usadas na análise de flutuação quântica e eco temporal.
    """
    logging.info("⚙️ Pré-calculando estatísticas históricas para features numéricas...")
    
    # Features que serão usadas para calcular o perfil histórico
    features_for_profile = [
        'Soma_Total', 'Qtd_Pares', 'Qtd_Impares', 'Media', 'Valor_Acumulado',
        'Entropia_Frequencia_Janela', 'Pos_3D_Densidade_Media', 'Pos_3D_Variancia_Densidade', 'Pos_3D_Entropia_Posicional',
        'Quantum_Entanglement_Score', 'Harmonic_Deviation_Score', 'Lyapunov_Proxy_Draw',
        'Information_Content_Draw', 'Lempel_Ziv_Complexity_Parity',
        'Synchronicity_Score', 'Morphic_Resonance_Index', 'Cosmic_Asymmetry_Index',
        'Standing_Wave_Pattern_Score'
    ]
    # Adiciona as 60 features de frequência posicional 3D se existirem
    features_for_profile.extend([f'Pos_3D_Freq_{j+1:02d}' for j in range(60)])

    # Filtrar apenas as features que existem e são numéricas
    existing_numeric_features = [f for f in features_for_profile if f in df_historico.columns and pd.api.types.is_numeric_dtype(df_historico[f])]

    if not existing_numeric_features:
        logging.warning("⚠️ Nenhuma feature numérica válida encontrada para o perfil histórico. Retornando perfis vazios.")
        return {'mean': {}, 'std': {}, 'features_used': []}

    # Preencher NaNs para o cálculo das estatísticas
    df_numeric_filled = df_historico[existing_numeric_features].fillna(df_historico[existing_numeric_features].mean())
    
    historical_means = df_numeric_filled.mean().to_dict()
    historical_stds = df_numeric_filled.std().to_dict()
    
    # Tratar caso de desvio padrão zero para evitar divisão por zero
    for key, value in historical_stds.items():
        if value == 0:
            historical_stds[key] = 1e-9 # Pequeno valor para evitar divisão por zero

    logging.info("✅ Estatísticas históricas pré-calculadas.")
    return {
        'mean': historical_means,
        'std': historical_stds,
        'features_used': existing_numeric_features
    }

def pre_calculate_day_of_week_stats(df_historico):
    """
    Pre-calcula estatísticas históricas por dia da semana.
    Inclui: média de Soma_Total, Qtd_Pares, Qtd_Impares, top N números, entropia.
    """
    logging.info("⚙️ Pré-calculando estatísticas históricas por Dia da Semana...")
    
    day_stats = {}
    
    # Certificar-se de que as colunas necessárias existem
    required_cols = ['Dia_Semana_Numeric', 'Soma_Total', 'Qtd_Pares', 'Qtd_Impares', 'Resultado']
    if not all(col in df_historico.columns for col in required_cols):
        logging.error(f"❌ Colunas essenciais para estatísticas por dia da semana ausentes: {set(required_cols) - set(df_historico.columns)}")
        return {}

    # Filtrar dados válidos para cálculo (onde 'Resultado' é lista e 'Dia_Semana_Numeric' é válido)
    df_valid = df_historico[
        df_historico['Resultado'].apply(lambda x: isinstance(x, list) and len(x) == 6) &
        (df_historico['Dia_Semana_Numeric'] != -1)
    ].copy()

    logging.info(f"Tamanho do DataFrame df_valid após filtro: {len(df_valid)} linhas.")

    if df_valid.empty:
        logging.warning("⚠️ Nenhum dado válido para calcular estatísticas por dia da semana.")
        return {}

    for day_num, day_name in NUMERIC_DIA_SEMANA_MAP.items():
        df_day = df_valid[df_valid['Dia_Semana_Numeric'] == day_num]
        
        if df_day.empty:
            logging.warning(f"⚠️ Nenhum sorteio encontrado para {day_name}. Pulando estatísticas para este dia.")
            day_stats[day_num] = {
                'Avg_Soma_Total': np.nan,
                'Avg_Qtd_Pares': np.nan,
                'Avg_Qtd_Impares': np.nan,
                'Top_N_Numbers': [],
                'Entropy_Numbers': np.nan,
                'Avg_Pos_3D_Densidade_Media': np.nan # Adiciona também
            }
            continue

        # Médias
        avg_soma = df_day['Soma_Total'].mean()
        avg_pares = df_day['Qtd_Pares'].mean()
        avg_impares = df_day['Qtd_Impares'].mean()

        # Frequência de números e Top N
        all_numbers_for_day = []
        for result_list in df_day['Resultado']:
            all_numbers_for_day.extend(result_list)
        
        number_counts = Counter(all_numbers_for_day)
        total_numbers_drawn_day = len(all_numbers_for_day)
        
        # Normaliza as frequências para entropia
        probabilities = [number_counts.get(num, 0) / total_numbers_drawn_day for num in range(1, TOTAL_NUMBERS + 1)]
        entropy_numbers = calculate_shannon_entropy(probabilities)

        # Top N números (ex: top 10)
        top_n_numbers = [num for num, count in number_counts.most_common(10)] # Top 10 mais frequentes

        # Média da Densidade Posicional 3D (se a coluna existir)
        avg_pos_3d_density = np.nan
        if 'Pos_3D_Densidade_Media' in df_day.columns and pd.api.types.is_numeric_dtype(df_day['Pos_3D_Densidade_Media']):
            avg_pos_3d_density = df_day['Pos_3D_Densidade_Media'].mean()

        day_stats[day_num] = {
            'Avg_Soma_Total': avg_soma,
            'Avg_Qtd_Pares': avg_pares,
            'Avg_Qtd_Impares': avg_impares,
            'Top_N_Numbers': top_n_numbers,
            'Entropy_Numbers': entropy_numbers,
            'Avg_Pos_3D_Densidade_Media': avg_pos_3d_density
        }
    
    logging.info("✅ Estatísticas por Dia da Semana pré-calculadas.")
    return day_stats

# --- Funções de Machine_Learning_analise_estrutural_grid6.py ---

def analisar_fractal_dimension_score(df):
    """
    Calcula um score de dimensão fractal (proxy) para cada sorteio.
    Baseado na dispersão dos números sorteados em termos de linhas e colunas únicas.
    Um score mais alto indica que o sorteio "preenche" mais o espaço da matriz.
    """
    logging.info("⚙️ Analisando score de dimensão fractal (proxy)...")
    df_result = df.copy()
    fractal_scores = []

    for _, row_data in df_result.iterrows():
        current_draw = list(row_data['Resultado'])
        
        if not current_draw:
            fractal_scores.append(0.0)
            continue

        unique_rows = set()
        unique_cols = set()
        
        for num in current_draw:
            r, c = map_number_to_grid_coords(num)
            if r is not None and c is not None:
                unique_rows.add(r)
                unique_cols.add(c)
        
        # Score baseado na proporção de linhas e colunas únicas atingidas
        # e na densidade total (números sorteados / total de números na matriz)
        prop_rows = len(unique_rows) / MATRIX_ROWS
        prop_cols = len(unique_cols) / MATRIX_COLS
        
        # Considera também a dispersão dos números (média da distância entre pares)
        avg_pair_distance = 0.0
        pair_count = 0
        for num1, num2 in combinations(current_draw, 2):
            coords1, coords2 = map_number_to_grid_coords(num1), map_number_to_grid_coords(num2)
            if None not in coords1 and None not in coords2:
                avg_pair_distance += euclidean_distance(coords1, coords2)
                pair_count += 1
        
        if pair_count > 0:
            avg_pair_distance /= pair_count
            # Inverte a distância para que menor distância (mais agrupado) signifique menor fractalidade
            # e maior distância (mais disperso) signifique maior fractalidade
            distance_factor = avg_pair_distance / (MATRIX_ROWS * MATRIX_COLS) # Normaliza pela diagonal máxima
        else:
            distance_factor = 0.0

        # Combina os fatores. O score aumenta com a dispersão e a cobertura de linhas/colunas
        current_fractal_score = (prop_rows + prop_cols) / 2.0 + distance_factor
        
        fractal_scores.append(current_fractal_score)

    df_result['Fractal_Dimension_Score'] = fractal_scores
    logging.info("✅ Score de dimensão fractal (proxy) concluído.")
    return df_result

def analisar_quantum_fluctuation_index(df, historical_stats):
    """
    Calcula um índice de flutuação quântica (proxy).
    Mede o quão "anômalo" um sorteio é em relação às médias históricas de suas features chave,
    ponderando pelo desvio padrão histórico.
    """
    logging.info("⚙️ Analisando índice de flutuação quântica...")
    df_result = df.copy()
    fluctuation_indices = []

    # As chaves esperadas são 'mean' e 'std', conforme retornado por pre_calculate_historical_stats
    avg_profile = historical_stats.get('mean', {}) # Usar .get() para evitar KeyError se a chave não existir
    std_profile = historical_stats.get('std', {})   # Usar .get() para evitar KeyError se a chave não existir
    features_used = historical_stats.get('features_used', [])

    if not features_used:
        logging.warning("⚠️ Nenhuma feature numérica válida no perfil histórico. Índice de flutuação quântica será 0.")
        df_result['Quantum_Fluctuation_Index'] = 0.0
        return df_result

    for _, row_data in df_result.iterrows():
        current_fluctuation = 0.0
        for feature in features_used:
            # Verifica se a feature existe na linha atual e nos perfis históricos
            if feature in row_data and feature in avg_profile and feature in std_profile:
                current_value = row_data[feature]
                avg_value = avg_profile[feature]
                std_value = std_profile[feature]
                
                if pd.isna(current_value):
                    current_value = avg_value # Se o valor atual for NaN, usa a média histórica

                # Calcula o Z-score ao quadrado (contribuição para a flutuação)
                if std_value > 1e-9: # Evita divisão por zero
                    current_fluctuation += ((current_value - avg_value) / std_value)**2
                else:
                    current_fluctuation += 0 # Não contribui se o desvio padrão é zero

        fluctuation_indices.append(current_fluctuation)

    df_result['Quantum_Fluctuation_Index'] = fluctuation_indices
    logging.info("✅ Índice de flutuação quântica concluído.")
    return df_result

def analisar_cosmic_alignment_score(df):
    """
    Calcula um score de alinhamento cósmico.
    Baseado na presença de números primos, somas de dígitos específicas e proximidade ao centro do grid.
    """
    logging.info("⚙️ Analisando score de alinhamento cósmico...")
    df_result = df.copy()
    alignment_scores = []

    for _, row_data in df_result.iterrows():
        current_draw = list(row_data['Resultado'])
        current_alignment_score = 0.0

        if not current_draw:
            alignment_scores.append(0.0)
            continue

        # 1. Contagem de números primos
        prime_count = sum(1 for num in current_draw if num in PRIMES_UP_TO_60)
        current_alignment_score += prime_count * 0.5 # Pondera a contribuição dos primos

        # 2. Somas de dígitos "cósmicas" (ex: 7, 9, 11, 22)
        for num in current_draw:
            digit_sum = calculate_digit_sum(num)
            if digit_sum in [7, 9, 11, 22]:
                current_alignment_score += 1.0 # Cada número com soma de dígitos alinhada

        # 3. Proximidade ao centro do grid
        center_row = (MATRIX_ROWS - 1) / 2.0
        center_col = (MATRIX_COLS - 1) / 2.0
        center_coords = (center_row, center_col)
        
        total_distance_from_center = 0.0
        num_coords = 0
        for num in current_draw:
            r, c = map_number_to_grid_coords(num)
            if r is not None and c is not None:
                total_distance_from_center += euclidean_distance((r, c), center_coords)
                num_coords += 1
        
        if num_coords > 0:
            avg_distance_from_center = total_distance_from_center / num_coords
            # Quanto menor a distância, maior o alinhamento. Normaliza e inverte.
            # Adiciona 1 para evitar divisão por zero se a distância for 0
            distance_alignment_factor = 1.0 / (avg_distance_from_center + 1)
            current_alignment_score += distance_alignment_factor * 2.0 # Pondera mais a proximidade
        
        alignment_scores.append(current_alignment_score)

    df_result['Cosmic_Alignment_Score'] = alignment_scores
    logging.info("✅ Score de alinhamento cósmico concluído.")
    return df_result

def analisar_temporal_echo_score(df, historical_stats, num_similar_draws=5):
    """
    Calcula um score de eco temporal.
    Mede a similaridade de um sorteio atual com os N sorteios mais "significativos" do passado.
    "Significativos" podem ser definidos por features chave.
    """
    logging.info("⚙️ Analisando score de eco temporal...")
    df_result = df.copy()
    echo_scores = []

    features_for_similarity = historical_stats['features_used'] # Usa as mesmas features do perfil histórico
    
    if not features_for_similarity:
        logging.warning("⚠️ Nenhuma feature válida para calcular similaridade. Score de eco temporal será 0.")
        df_result['Temporal_Echo_Score'] = 0.0
        return df_result

    # Normalizar as features para cálculo de distância
    df_normalized = df_result[features_for_similarity].copy()
    for col in df_normalized.columns:
        if df_normalized[col].isnull().any():
            mean_val = df_normalized[col].mean()
            df_normalized[col].fillna(mean_val, inplace=True)
            
    # Usar o scaler do perfil histórico ou um novo scaler (melhor um novo para esta função)
    temp_scaler = StandardScaler()
    scaled_data = temp_scaler.fit_transform(df_normalized)
    df_scaled = pd.DataFrame(scaled_data, columns=features_for_similarity, index=df_result.index)

    for i in range(len(df_result)):
        current_draw_features = df_scaled.iloc[i].values
        
        # Considera apenas sorteios anteriores para encontrar "ecos"
        past_draws_features = df_scaled.iloc[:i].values
        
        if len(past_draws_features) == 0:
            echo_scores.append(0.0)
            continue

        # Calcula a distância Euclidiana para todos os sorteios passados
        distances = np.linalg.norm(past_draws_features - current_draw_features, axis=1)
        
        # Encontra as N menores distâncias (mais similares)
        # Adiciona 1e-9 para evitar divisão por zero
        min_distances = np.partition(distances, min(num_similar_draws, len(distances) - 1))[:num_similar_draws] + 1e-9
        
        # O score de eco é a média do inverso das distâncias (maior similaridade = menor distância = maior score)
        current_echo_score = np.mean(1.0 / min_distances)
        echo_scores.append(current_echo_score)

    df_result['Temporal_Echo_Score'] = echo_scores
    logging.info("✅ Score de eco temporal concluído.")
    return df_result

def gerar_relatorios_grid6(df_com_features, output_dir):
    """
    Gera relatórios textuais e visuais das novas features "metafísicas" do Grid6.
    """
    logging.info("⚙️ Gerando relatórios de análise estrutural do grid 6 (metafísica)...")

    if df_com_features.empty:
        logging.warning("⚠️ DataFrame vazio para gerar relatórios.")
        return

    # Gráfico de evolução do Fractal Dimension Score
    if 'Fractal_Dimension_Score' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Fractal_Dimension_Score', marker='o', markersize=4, linewidth=1, color='darkcyan')
        plt.title('Evolução do Score de Dimensão Fractal por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Score Fractal')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico = os.path.join(output_dir, "evolucao_fractal_dimension_score.png")
        plt.savefig(caminho_grafico)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do score de dimensão fractal salvo: {caminho_grafico}")

    # Gráfico de evolução do Quantum Fluctuation Index
    if 'Quantum_Fluctuation_Index' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Quantum_Fluctuation_Index', marker='o', markersize=4, linewidth=1, color='purple')
        plt.title('Evolução do Índice de Flutuação Quântica por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Índice de Flutuação')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico = os.path.join(output_dir, "evolucao_quantum_fluctuation_index.png")
        plt.savefig(caminho_grafico)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do índice de flutuação quântica salvo: {caminho_grafico}")

    # Gráfico de evolução do Cosmic Alignment Score
    if 'Cosmic_Alignment_Score' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Cosmic_Alignment_Score', marker='o', markersize=4, linewidth=1, color='darkgreen')
        plt.title('Evolução do Score de Alinhamento Cósmico por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Score de Alinhamento')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico = os.path.join(output_dir, "evolucao_cosmic_alignment_score.png")
        plt.savefig(caminho_grafico)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do score de alinhamento cósmico salvo: {caminho_grafico}")

    # Gráfico de evolução do Temporal Echo Score
    if 'Temporal_Echo_Score' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Temporal_Echo_Score', marker='o', markersize=4, linewidth=1, color='darkorange')
        plt.title('Evolução do Score de Eco Temporal por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Score de Eco Temporal')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico = os.path.join(output_dir, "evolucao_temporal_echo_score.png")
        plt.savefig(caminho_grafico)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do score de eco temporal salvo: {caminho_grafico}")


    # Relatório textual
    relatorio_txt_path = os.path.join(output_dir, "relatorio_analise_estrutural_grid6.txt")
    with open(relatorio_txt_path, "w", encoding="utf-8") as f:
        f.write("--- Relatório de Análise Estrutural da Matriz da Mega-Sena (Metafísica e Cósmica) ---\n\n")
        f.write(f"Data de Geração: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        
        f.write("Sumário das Novas Features 'Metafísicas' e 'Cósmicas':\n")
        features_sumario = [
            'Fractal_Dimension_Score', 'Quantum_Fluctuation_Index', 'Cosmic_Alignment_Score',
            'Temporal_Echo_Score'
        ]
        features_sumario_exist = [f for f in features_sumario if f in df_com_features.columns]
        if features_sumario_exist:
            f.write(df_com_features[features_sumario_exist].describe().to_string() + "\n\n")
        else:
            f.write("Nenhuma feature 'metafísica' ou 'cósmica' avançada disponível para sumário.\n\n")

        f.write("Interpretação das Métricas:\n")
        f.write("- **Fractal_Dimension_Score**: Um proxy para a \"dimensão fractal\" do sorteio na grade. Valores mais altos indicam que os números sorteados estão mais dispersos e preenchem o espaço de forma mais complexa, sugerindo um padrão mais \"fractal\".\n")
        f.write("- **Quantum_Fluctuation_Index**: Mede o quão \"anômalo\" um sorteio é em relação às médias históricas de suas features chave, ponderando pelo desvio padrão. Um índice alto sugere uma \"flutuação\" ou imprevisibilidade maior.\n")
        f.write("- **Cosmic_Alignment_Score**: Avalia o alinhamento dos números sorteados com padrões considerados \"cósmicos\" ou \"sagrados\", como a presença de números primos, somas de dígitos específicas ou proximidade ao centro da grade. Um score alto indica um sorteio com maior \"alinhamento cósmico\".\n")
        f.write("- **Temporal_Echo_Score**: Quantifica o \"eco\" ou a \"repetição\" de padrões de sorteios passados significativos no sorteio atual. Um score alto sugere que o sorteio atual tem uma forte similaridade com eventos históricos notáveis.\n")

    logging.info(f"📄 Relatório de análise estrutural do grid 6 (metafísica) salvo: {relatorio_txt_path}")
    logging.info("✅ Geração de relatórios de caos avançado concluída.")


# --- Funções de Machine_Learning_analise_estrutural_grid7.py ---

def aplicar_features_dia_semana(df, day_stats):
    """
    Aplica as features baseadas no dia da semana para cada concurso no DataFrame.
    """
    logging.info("⚙️ Aplicando features baseadas no Dia da Semana...")
    
    df_result = df.copy()
    
    # Inicializa as novas colunas com NaN
    df_result['Avg_Soma_Dia_Semana'] = np.nan
    df_result['Avg_Qtd_Pares_Dia_Semana'] = np.nan
    df_result['Avg_Qtd_Impares_Dia_Semana'] = np.nan
    df_result['Top_N_Numbers_Match_Count_Dia_Semana'] = 0
    df_result['Entropy_Dia_Semana'] = np.nan
    df_result['Avg_Pos_3D_Densidade_Media_Dia_Semana'] = np.nan
    df_result['Deviation_from_Avg_Soma_Dia_Semana'] = np.nan

    for index, row in df_result.iterrows():
        day_num = row['Dia_Semana_Numeric']
        
        if day_num in day_stats:
            stats = day_stats[day_num]
            
            # Atribui as médias históricas do dia da semana
            df_result.loc[index, 'Avg_Soma_Dia_Semana'] = stats['Avg_Soma_Total']
            df_result.loc[index, 'Avg_Qtd_Pares_Dia_Semana'] = stats['Avg_Qtd_Pares']
            df_result.loc[index, 'Avg_Qtd_Impares_Dia_Semana'] = stats['Avg_Qtd_Impares']
            df_result.loc[index, 'Entropy_Dia_Semana'] = stats['Entropy_Numbers']
            df_result.loc[index, 'Avg_Pos_3D_Densidade_Media_Dia_Semana'] = stats['Avg_Pos_3D_Densidade_Media']

            # Calcula a quantidade de números do sorteio atual que estão no Top N do dia
            current_draw_numbers = set(row['Resultado'])
            top_n_for_day = set(stats['Top_N_Numbers'])
            match_count = len(current_draw_numbers.intersection(top_n_for_day))
            df_result.loc[index, 'Top_N_Numbers_Match_Count_Dia_Semana'] = match_count

            # Calcula o desvio da Soma_Total atual em relação à média histórica do dia
            if not pd.isna(row['Soma_Total']) and not pd.isna(stats['Avg_Soma_Total']):
                deviation = abs(row['Soma_Total'] - stats['Avg_Soma_Total'])
                df_result.loc[index, 'Deviation_from_Avg_Soma_Dia_Semana'] = deviation

    logging.info("✅ Features baseadas no Dia da Semana aplicadas.")
    return df_result

def gerar_relatorios_grid7(df_com_features, day_stats, output_dir):
    """
    Gera relatórios textuais e visuais das novas features relacionadas ao dia da semana.
    """
    logging.info("⚙️ Gerando relatórios de análise estrutural do grid 7 (dia da semana)...")

    if df_com_features.empty:
        logging.warning("⚠️ DataFrame vazio para gerar relatórios.")
        return

    # Gráficos de evolução das novas features
    features_to_plot = [
        'Avg_Soma_Dia_Semana', 'Avg_Qtd_Pares_Dia_Semana', 'Avg_Qtd_Impares_Dia_Semana',
        'Top_N_Numbers_Match_Count_Dia_Semana', 'Entropy_Dia_Semana',
        'Avg_Pos_3D_Densidade_Media_Dia_Semana', 'Deviation_from_Avg_Soma_Dia_Semana'
    ]
    
    for feature in features_to_plot:
        if feature in df_com_features.columns and not df_com_features[feature].isnull().all():
            plt.figure(figsize=(15, 7))
            sns.lineplot(data=df_com_features, x='Concurso', y=feature, marker='o', markersize=4, linewidth=1, color='darkviolet')
            plt.title(f'Evolução de {feature} por Concurso')
            plt.xlabel('Concurso')
            plt.ylabel(feature)
            plt.grid(True, linestyle='--', alpha=0.7)
            plt.tight_layout()
            caminho_grafico = os.path.join(output_dir, f"evolucao_{feature.lower()}.png")
            plt.savefig(caminho_grafico)
            plt.close()
            logging.info(f"📈 Gráfico de evolução de '{feature}' salvo: {caminho_grafico}")
        else:
            logging.warning(f"⚠️ Coluna '{feature}' não encontrada ou contém apenas NaNs. Pulando plotagem.")

    # Relatório textual
    relatorio_txt_path = os.path.join(output_dir, "relatorio_analise_estrutural_grid7.txt")
    with open(relatorio_txt_path, "w", encoding="utf-8") as f:
        f.write("--- Relatório de Análise Estrutural da Matriz da Mega-Sena (Padrões por Dia da Semana) ---\n\n")
        f.write(f"Data de Geração: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        
        f.write("Sumário das Novas Features de Dia da Semana:\n")
        features_sumario = [f for f in features_to_plot if f in df_com_features.columns]
        if features_sumario:
            f.write(df_com_features[features_sumario].describe().to_string() + "\n\n")
        else:
            f.write("Nenhuma feature de dia da semana adicionada ou disponível para sumário.\n\n")

        f.write("Estatísticas Históricas Detalhadas por Dia da Semana:\n")
        for day_num, stats in day_stats.items():
            day_name = NUMERIC_DIA_SEMANA_MAP.get(day_num, 'Dia Desconhecido')
            f.write(f"\n--- {day_name} ({day_num}) ---\n")
            for key, value in stats.items():
                if isinstance(value, list):
                    f.write(f"  {key}: {', '.join(map(str, value))}\n")
                elif isinstance(value, (int, float)):
                    f.write(f"  {key}: {value:.2f}\n")
                else:
                    f.write(f"  {key}: {value}\n")
        f.write("\n")

        f.write("Interpretação das Métricas:\n")
        f.write("- **Dia_Semana_Numeric**: Representação numérica do dia da semana (0-6).\n")
        f.write("- **Avg_Soma_Dia_Semana**: Média histórica da Soma Total para sorteios neste dia da semana. Pode indicar se certos dias tendem a ter somas mais altas ou mais baixas.\n")
        f.write("- **Avg_Qtd_Pares_Dia_Semana / Avg_Qtd_Impares_Dia_Semana**: Médias históricas de números pares/ímpares para sorteios neste dia. Pode revelar um viés de paridade.\n")
        f.write("- **Top_N_Numbers_Match_Count_Dia_Semana**: Quantidade de números do sorteio atual que estão entre os 10 mais frequentes historicamente para este dia. Um valor alto sugere que o sorteio atual segue o padrão de números \"quentes\" daquele dia.\n")
        f.write("- **Entropy_Dia_Semana**: Entropia de Shannon da distribuição de frequência dos números sorteados HISTORICAMENTE para este dia da semana. Alta entropia = distribuição mais uniforme; Baixa entropia = alguns números aparecem com muito mais frequência.\n")
        f.write("- **Avg_Pos_3D_Densidade_Media_Dia_Semana**: Média histórica da densidade posicional 3D para sorteios neste dia. Indica onde os números tendem a se agrupar na matriz 6x10 para aquele dia.\n")
        f.write("- **Deviation_from_Avg_Soma_Dia_Semana**: Desvio absoluto da Soma Total do sorteio atual em relação à média histórica daquele dia da semana. Valores altos indicam sorteios atípicos para o dia.\n")

    logging.info(f"📄 Relatório de análise estrutural do grid 7 (dia da semana) salvo: {relatorio_txt_path}")
    logging.info("✅ Geração de relatórios concluída.")




# --- Função Principal Consolidada para Análises Avançadas ---

def main():
    logging.info("\n" + "="*70)
    logging.info("✨ Etapa: Análise Estrutural Avançada Consolidada da Matriz da Mega-Sena")
    logging.info("="*70 + "\n")

    # 1. Carregar dados processados (uma única vez)
    df = carregar_dados()
    if df is None or df.empty:
        logging.error("❌ Não foi possível carregar os dados. Encerrando a análise estrutural avançada consolidada.")
        return

    # Pré-calcular frequências e matriz de co-ocorrência uma vez para as funções que precisam
    # O retorno agora inclui normalized_co_occurrence_matrix, necessário para Grid4
    normalized_frequencies, co_occurrence_matrix, normalized_co_occurrence_matrix = pre_calcular_frequencias_e_co_ocorrencias(df.copy()) 

    # Pré-calcular estatísticas por dia da semana (Grid7)
    day_stats = pre_calculate_day_of_week_stats(df.copy())
    if not day_stats:
        logging.error("❌ Não foi possível pré-calcular estatísticas por dia da semana. Encerrando a análise de padrões por dia da semana.")
        return
    
    # Pré-calcular perfis históricos para ressonância morfogenética (Grid5)
    historical_profile = pre_calculate_historical_profiles(df.copy())

    # --- Executar Análises do Machine_Learning_analise_estrutural_grid3.py ---
    logging.info("\n--- Iniciando Análises de Caos e Misticismo (Grid3) ---")
    df = analisar_resonance_score_fibonacci(df, co_occurrence_matrix)
    df = analisar_gravitational_pull_score(df, normalized_frequencies)
    df = analisar_pattern_distortion_score(df)
    df = analisar_spectral_features(df)
    df = analisar_sacred_geometry_activation(df)
    gerar_relatorios_grid3(df, PASTA_ESTRUTURAL_FINAL_UNIFICADA) # Aponta para a pasta unificada
    logging.info("--- Análises de Caos e Misticismo (Grid3) Concluídas ---")

    # --- Executar Análises do Machine_Learning_analise_estrutural_grid4.py ---
    logging.info("\n--- Iniciando Análises de Teoria do Caos e Informação (Grid4) ---")
    df = analisar_quantum_entanglement_score(df, co_occurrence_matrix)
    df = analisar_harmonic_deviation_score(df)
    df = analisar_lyapunov_proxy(df)
    df = analisar_information_content(df, normalized_frequencies, normalized_co_occurrence_matrix)
    df = analisar_lempel_ziv_complexity(df)
    gerar_relatorios_grid4(df, PASTA_ESTRUTURAL_FINAL_UNIFICADA) # Aponta para a pasta unificada
    logging.info("--- Análises de Teoria do Caos e Informação (Grid4) Concluídas ---")

    # --- Executar Análises do Machine_Learning_analise_estrutural_grid5.py ---
    logging.info("\n--- Iniciando Análises Cósmicas e Metafísicas (Grid5) ---")
    df = analisar_synchronicity_score(df)
    df = analisar_morphic_resonance_index(df, historical_profile)
    df = analisar_cosmic_asymmetry_index(df)
    df = analisar_standing_wave_pattern_score(df)
    gerar_relatorios_grid5(df, PASTA_ESTRUTURAL_FINAL_UNIFICADA) # Aponta para a pasta unificada
    logging.info("--- Análises Cósmicas e Metafísicas (Grid5) Concluídas ---")


# --- Executar Análises do Machine_Learning_analise_estrutural_grid6.py ---
    logging.info("\n--- Iniciando Análises Metafísicas e Cósmicas (Grid6) ---")
    df = analisar_fractal_dimension_score(df)
    df = analisar_quantum_fluctuation_index(df, historical_profile)
    df = analisar_cosmic_alignment_score(df)
    df = analisar_temporal_echo_score(df, historical_profile)
    gerar_relatorios_grid6(df, PASTA_ESTRUTURAL_FINAL_UNIFICADA) # Aponta para a pasta unificada
    logging.info("--- Análises Metafísicas e Cósmicas (Grid6) Concluídas ---")

    # --- Executar Análises do Machine_Learning_analise_estrutural_grid7.py ---
    logging.info("\n--- Iniciando Análises de Padrões por Dia da Semana (Grid7) ---")
    df = aplicar_features_dia_semana(df, day_stats)
    gerar_relatorios_grid7(df, day_stats, PASTA_ESTRUTURAL_FINAL_UNIFICADA) # Aponta para a pasta unificada
    logging.info("--- Análises de Padrões por Dia da Semana (Grid7) Concluídas ---")

    # 2. Salvar o DataFrame final atualizado com TODAS as novas features
    logging.info(f"💾 Salvando DataFrame final com todas as features estruturais avançadas em: {ARQUIVO_DADOS_PROCESSADOS}")
    try:
        df.to_pickle(ARQUIVO_DADOS_PROCESSADOS)
        logging.info("✔️ DataFrame final salvo com sucesso.")
    except Exception as e:
        logging.error(f"❌ Erro ao salvar o DataFrame final atualizado: {e}")

    logging.info("✅ Análise Estrutural Avançada Consolidada da Matriz da Mega-Sena concluída!")

if __name__ == "__main__":
    main()
