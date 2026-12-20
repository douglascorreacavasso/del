# Machine_Learning_analise_estrutural_consolidada.py

from collections import Counter
import locale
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
import networkx as nx # Para análise de grafos (redes)
import math # Para log2 na entropia e sqrt na distância euclidiana
from itertools import combinations # Para gerar pares de números
import re # Para tratamento da coluna 'Resultado'

from collections import Counter
from itertools import combinations # Para gerar pares de números
from scipy.fft import fft # Para análise espectral
import re # Para tratamento da coluna 'Resultado'

# --- Configurações de Logging ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")

# --- Paths ---
ARQUIVO_DADOS_PROCESSADOS = os.path.join("dados_processados", "dados_final.pkl")
PASTA_RELATORIOS = "relatorios_analise"

# Única pasta para todos os relatórios estruturais
PASTA_ESTRUTURAL_UNIFICADA = os.path.join(PASTA_RELATORIOS, "analise_estrutural_grid")

# Garante que a pasta de relatórios unificada exista
os.makedirs(PASTA_ESTRUTURAL_UNIFICADA, exist_ok=True)

# --- Constantes da Matriz Mega Sena (6 linhas x 10 colunas) ---
MATRIX_ROWS = 6
MATRIX_COLS = 10
TOTAL_NUMBERS = 60

# Constantes para Fibonacci e Razão Áurea
FIBONACCI_NUMBERS = {1, 2, 3, 5, 8, 13, 21, 34, 55} # Números de Fibonacci até 60
GOLDEN_RATIO_PHI = (1 + math.sqrt(5)) / 2 # Aproximadamente 1.6180339887
GOLDEN_RATIO_TOLERANCE = 0.05 # Tolerância para considerar uma razão próxima de Phi

# Constantes para Pi e Phi (primeiros 100 dígitos)
PI_DIGITS = {int(d) for d in "31415926535897932384626433832795028841971693993751058209749445923078164062862089986280348253421170679"}
PHI_DIGITS = {int(d) for d in "16180339887498948482045868343656381177203091798057628621354486227052604628189024497072072041893911374"}
COMBINED_PI_PHI_DIGITS = PI_DIGITS.union(PHI_DIGITS)

# Caminho aproximado da Espiral Dourada na matriz (números correspondentes às células)
GOLDEN_SPIRAL_NUMBERS_SET = {10, 9, 8, 18, 19, 29, 28, 27, 37, 38, 39, 49, 48, 47, 57, 58, 59, 60, 50, 40, 30, 20}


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
    number_frequencies = Counter(all_drawn_numbers)
    total_numbers_drawn = len(all_drawn_numbers)
    
    # Normaliza as frequências
    normalized_frequencies = {num: count / total_numbers_drawn for num, count in number_frequencies.items()}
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

    # Normaliza a matriz de co-ocorrência
    normalized_co_occurrence_matrix = co_occurrence_matrix / np.sum(co_occurrence_matrix)
    # Tratar NaNs ou infs se houver divisão por zero (por exemplo, se a matriz for toda zero)
    normalized_co_occurrence_matrix = np.nan_to_num(normalized_co_occurrence_matrix, nan=0.0, posinf=0.0, neginf=0.0)


    logging.info("✅ Pré-cálculos de frequências e co-ocorrências concluídos.")
    return normalized_frequencies, co_occurrence_matrix, normalized_co_occurrence_matrix


# --- Funções de Machine_Learning_analise_estrutural_grid.py ---

def get_adjacent_numbers(number):
    """
    Retorna uma lista de números adjacentes (horizontal, vertical, diagonal)
    a um dado número na matriz 6x10.
    """
    row, col = map_number_to_grid_coords(number)
    if row is None or col is None:
        return []

    adjacents = set()
    for dr in [-1, 0, 1]:
        for dc in [-1, 0, 1]:
            if dr == 0 and dc == 0:
                continue # Não incluir o próprio número

            n_row, n_col = row + dr, col + dc
            if 0 <= n_row < MATRIX_ROWS and 0 <= n_col < MATRIX_COLS:
                adj_number = n_row * MATRIX_COLS + n_col + 1
                adjacents.add(adj_number)
    return sorted(list(adjacents))

def analisar_pares_reflexivos(df):
    """
    Identifica e quantifica padrões de "pares reflexivos" (digit reversal) nos sorteios.
    Ex: 14 e 41, 23 e 32, 24 e 42.
    Cria uma feature 'Qtd_Pares_Reflexivos' para cada sorteio.
    """
    logging.info("⚙️ Analisando padrões de pares reflexivos (inversão de dígitos)...")
    
    df_result = df.copy()
    num_reflective_pairs = []

    for _, row_data in df_result.iterrows():
        current_draw = set(row_data['Resultado'])
        count = 0
        pairs_found = set() # Para evitar contar o mesmo par duas vezes (ex: (14,41) e (41,14))

        for num in current_draw:
            if 10 <= num <= 60 and num % 10 != 0: # Números com dois dígitos e não terminados em 0 (ex: 10, 20, 30...)
                # Converte para string, inverte e tenta converter de volta
                s_num = str(num)
                if len(s_num) == 2:
                    reflected_s_num = s_num[::-1] # Inverte a string (ex: "14" -> "41")
                    try:
                        reflected_num = int(reflected_s_num)
                    except ValueError: # Caso a inversão resulte em algo não numérico (ex: "01" -> "10", mas "10" -> "01" que é 1)
                        reflected_num = int(reflected_s_num) if reflected_s_num.isdigit() else -1 # Usar -1 para inválidos
                    
                    # Verifica se o número refletido está no sorteio atual e se é um número válido da Mega Sena
                    if reflected_num in current_draw and 1 <= reflected_num <= TOTAL_NUMBERS:
                        # Garante que não estamos contando o mesmo número refletido em si (ex: 11, 22)
                        # E que o par (A,B) não seja contado como (B,A) novamente
                        if num != reflected_num and frozenset({num, reflected_num}) not in pairs_found:
                            count += 1
                            pairs_found.add(frozenset({num, reflected_num}))
        num_reflective_pairs.append(count)
    
    df_result['Qtd_Pares_Reflexivos'] = num_reflective_pairs
    logging.info("✅ Análise de pares reflexivos concluída.")
    return df_result

def analisar_conectividade_grid(df):
    """
    Calcula métricas de conectividade dos números sorteados na matriz 6x10.
    Cria features como 'Grid_Num_Conexoes' e 'Grid_Maior_Componente_Conectado'.
    """
    logging.info("⚙️ Analisando conectividade da rede no grid da Mega Sena...")
    
    df_result = df.copy()
    num_conexoes_list = []
    maior_componente_list = []
    densidade_conexoes_list = []

    # Pré-calcular todas as adjacências possíveis para otimização
    all_adjacencies = {num: get_adjacent_numbers(num) for num in range(1, TOTAL_NUMBERS + 1)}

    for _, row_data in df_result.iterrows():
        current_draw = sorted(list(row_data['Resultado']))
        
        # Criar um grafo para o sorteio atual
        G = nx.Graph()
        G.add_nodes_from(current_draw)

        current_connections = 0
        for i in range(len(current_draw)):
            for j in range(i + 1, len(current_draw)):
                num1, num2 = current_draw[i], current_draw[j]
                # Verifica se num2 é adjacente a num1 (e vice-versa)
                if num2 in all_adjacencies.get(num1, []):
                    G.add_edge(num1, num2)
                    current_connections += 1
        
        num_conexoes_list.append(current_connections)

        # Calcular o tamanho do maior componente conectado
        if G.nodes: # Se houver números no sorteio
            largest_cc = max(nx.connected_components(G), key=len)
            maior_componente_list.append(len(largest_cc))
        else:
            maior_componente_list.append(0)

        # Calcular densidade de conexões: (conexões reais) / (conexões máximas possíveis)
        # Para 6 números, o número máximo de arestas em um grafo completo é 6 * (6-1) / 2 = 15
        max_possible_connections_in_draw = len(current_draw) * (len(current_draw) - 1) / 2
        if max_possible_connections_in_draw > 0:
            densidade_conexoes_list.append(current_connections / max_possible_connections_in_draw)
        else:
            densidade_conexoes_list.append(0.0) # Se não há números, não há conexões

    df_result['Grid_Num_Conexoes'] = num_conexoes_list
    df_result['Grid_Maior_Componente_Conectado'] = maior_componente_list
    df_result['Grid_Densidade_Conexoes'] = densidade_conexoes_list

    logging.info("✅ Análise de conectividade do grid concluída.")
    return df_result

def calculate_fibonacci_golden_ratio_features(df):
    """
    Calcula features relacionadas à sequência de Fibonacci e à Razão Áurea.
    - Qtd_Numeros_Fibonacci: Quantidade de números sorteados que são Fibonacci.
    - Qtd_Pares_Razao_Aurea: Quantidade de pares de números sorteados cuja razão se aproxima de Phi.
    """
    logging.info("⚙️ Calculando features de Fibonacci e Razão Áurea...")
    df_result = df.copy()
    
    fib_counts = []
    golden_ratio_pair_counts = []

    for _, row_data in df_result.iterrows():
        current_draw = sorted(list(row_data['Resultado']))
        
        # Qtd_Numeros_Fibonacci
        fib_count = sum(1 for num in current_draw if num in FIBONACCI_NUMBERS)
        fib_counts.append(fib_count)

        # Qtd_Pares_Razao_Aurea
        golden_pair_count = 0
        pairs_checked = set()
        for i in range(len(current_draw)):
            for j in range(i + 1, len(current_draw)):
                num1, num2 = current_draw[i], current_draw[j]
                
                # Para evitar divisão por zero
                if num1 == 0 or num2 == 0:
                    continue

                # Garantir que a razão seja sempre >= 1
                ratio = max(num1, num2) / min(num1, num2)
                
                if abs(ratio - GOLDEN_RATIO_PHI) <= GOLDEN_RATIO_TOLERANCE:
                    # Usar frozenset para garantir que (num1, num2) e (num2, num1) são o mesmo par
                    if frozenset({num1, num2}) not in pairs_checked:
                        golden_pair_count += 1
                        pairs_checked.add(frozenset({num1, num2}))
        golden_ratio_pair_counts.append(golden_pair_count)

    df_result['Qtd_Numeros_Fibonacci'] = fib_counts
    df_result['Qtd_Pares_Razao_Aurea'] = golden_ratio_pair_counts
    logging.info("✅ Features de Fibonacci e Razão Áurea concluídas.")
    return df_result

def calculate_euclidean_distance_features(df):
    """
    Calcula a distância Euclidiana média e a variância entre os números sorteados no grid.
    """
    logging.info("⚙️ Calculando features de distância Euclidiana no grid...")
    df_result = df.copy()
    
    mean_distances = []
    variance_distances = []

    for _, row_data in df_result.iterrows():
        current_draw = list(row_data['Resultado'])
        coords = [map_number_to_grid_coords(num) for num in current_draw if map_number_to_grid_coords(num)[0] is not None]
        
        distances = []
        if len(coords) > 1:
            for i in range(len(coords)):
                for j in range(i + 1, len(coords)):
                    x1, y1 = coords[i]
                    x2, y2 = coords[j]
                    dist = math.sqrt((x2 - x1)**2 + (y2 - y1)**2)
                    distances.append(dist)
        
        if distances:
            mean_distances.append(np.mean(distances))
            variance_distances.append(np.var(distances))
        else:
            mean_distances.append(np.nan)
            variance_distances.append(np.nan)

    df_result['Media_Distancia_Euclidiana_Grid'] = mean_distances
    df_result['Variancia_Distancia_Euclidiana_Grid'] = variance_distances
    logging.info("✅ Features de distância Euclidiana no grid concluídas.")
    return df_result

def calculate_rotational_symmetry_score(df):
    """
    Calcula um score de simetria rotacional para cada sorteio na matriz.
    Um score mais alto indica maior simetria.
    """
    logging.info("⚙️ Calculando score de simetria rotacional...")
    df_result = df.copy()
    
    symmetry_scores = []

    for _, row_data in df_result.iterrows():
        current_draw = set(row_data['Resultado'])
        
        # Cria uma matriz binária do sorteio
        draw_matrix = np.zeros((MATRIX_ROWS, MATRIX_COLS), dtype=int)
        for num in current_draw:
            r, c = map_number_to_grid_coords(num)
            if r is not None and c is not None:
                draw_matrix[r, c] = 1
        
        score = 0
        # Check 180 degree rotation (most common for grid symmetry)
        rotated_180 = np.rot90(draw_matrix, k=2) # Rotate 180 degrees
        score += np.sum(draw_matrix == rotated_180) # Count matching positions

        # Normalize score by total possible matches (MATRIX_ROWS * MATRIX_COLS)
        normalized_score = score / (MATRIX_ROWS * MATRIX_COLS)
        symmetry_scores.append(normalized_score)

    df_result['Score_Simetria_Rotacional'] = symmetry_scores
    logging.info("✅ Score de simetria rotacional concluído.")
    return df_result

def calculate_shannon_entropy_of_differences(numbers):
    """
    Calcula a Entropia de Shannon das diferenças entre números consecutivos em uma lista ordenada.
    """
    if len(numbers) < 2:
        return 0.0 # Não há diferenças para calcular

    sorted_numbers = sorted(numbers)
    differences = [sorted_numbers[i] - sorted_numbers[i-1] for i in range(1, len(sorted_numbers))]
    
    # Contar a frequência de cada diferença
    diff_counts = Counter(differences)
    total_diffs = len(differences)
    
    probabilities = [count / total_diffs for count in diff_counts.values()]
    
    entropy = 0.0
    for p in probabilities:
        if p > 0:
            entropy -= p * math.log2(p)
    return entropy

def calculate_draw_complexity_features(df):
    """
    Calcula features relacionadas à complexidade e aleatoriedade do sorteio.
    - Entropia_Diferencas_Numeros: Entropia das diferenças entre números sorteados.
    """
    logging.info("⚙️ Calculando features de complexidade do sorteio (entropia das diferenças)...")
    df_result = df.copy()
    
    entropy_diff_scores = []

    for _, row_data in df_result.iterrows():
        current_draw = list(row_data['Resultado'])
        entropy_diff = calculate_shannon_entropy_of_differences(current_draw)
        entropy_diff_scores.append(entropy_diff)

    df_result['Entropia_Diferencas_Numeros'] = entropy_diff_scores
    logging.info("✅ Features de complexidade do sorteio concluídas.")
    return df_result

def gerar_relatorios_estruturais(df_com_features, output_dir):
    """
    Gera relatórios textuais e visuais das novas features estruturais.
    """
    logging.info("⚙️ Gerando relatórios de análise estrutural do grid...")

    if df_com_features.empty:
        logging.warning("⚠️ DataFrame vazio para gerar relatórios estruturais.")
        return

    # Gráfico de evolução da Quantidade de Pares Reflexivos
    if 'Qtd_Pares_Reflexivos' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Qtd_Pares_Reflexivos', marker='o', markersize=4, linewidth=1, color='blue')
        plt.title('Evolução da Quantidade de Pares Reflexivos por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Quantidade de Pares Reflexivos')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_reflexivos = os.path.join(output_dir, "evolucao_pares_reflexivos.png")
        plt.savefig(caminho_grafico_reflexivos)
        plt.close()
        logging.info(f"📈 Gráfico de evolução de pares reflexivos salvo: {caminho_grafico_reflexivos}")

    # Gráfico de evolução da Conectividade do Grid
    if 'Grid_Num_Conexoes' in df_com_features.columns and 'Grid_Densidade_Conexoes' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Grid_Num_Conexoes', marker='o', markersize=4, linewidth=1, color='green', label='Número de Conexões')
        sns.lineplot(data=df_com_features, x='Concurso', y='Grid_Densidade_Conexoes', marker='x', markersize=4, linewidth=1, color='purple', label='Densidade de Conexões')
        plt.title('Evolução das Métricas de Conectividade do Grid por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Valor')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.legend()
        plt.tight_layout()
        caminho_grafico_conectividade = os.path.join(output_dir, "evolucao_conectividade_grid.png")
        plt.savefig(caminho_grafico_conectividade)
        plt.close()
        logging.info(f"📈 Gráfico de evolução da conectividade do grid salvo: {caminho_grafico_conectividade}")

    # Gráfico de evolução das features de Fibonacci/Razão Áurea
    if 'Qtd_Numeros_Fibonacci' in df_com_features.columns and 'Qtd_Pares_Razao_Aurea' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Qtd_Numeros_Fibonacci', marker='o', markersize=4, linewidth=1, color='darkorange', label='Números Fibonacci')
        sns.lineplot(data=df_com_features, x='Concurso', y='Qtd_Pares_Razao_Aurea', marker='x', markersize=4, linewidth=1, color='red', label='Pares Razão Áurea')
        plt.title('Evolução das Features de Fibonacci e Razão Áurea por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Quantidade')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.legend()
        plt.tight_layout()
        caminho_grafico_fibonacci = os.path.join(output_dir, "evolucao_fibonacci_razao_aurea.png")
        plt.savefig(caminho_grafico_fibonacci)
        plt.close()
        logging.info(f"📈 Gráfico de evolução de Fibonacci/Razão Áurea salvo: {caminho_grafico_fibonacci}")

    # Gráfico de evolução das distâncias Euclidianas
    if 'Media_Distancia_Euclidiana_Grid' in df_com_features.columns and 'Variancia_Distancia_Euclidiana_Grid' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Media_Distancia_Euclidiana_Grid', marker='o', markersize=4, linewidth=1, color='teal', label='Média Distância Euclidiana')
        sns.lineplot(data=df_com_features, x='Concurso', y='Variancia_Distancia_Euclidiana_Grid', marker='x', markersize=4, linewidth=1, color='brown', label='Variância Distância Euclidiana')
        plt.title('Evolução das Distâncias Euclidianas no Grid por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Valor')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.legend()
        plt.tight_layout()
        caminho_grafico_euclidiana = os.path.join(output_dir, "evolucao_distancia_euclidiana.png")
        plt.savefig(caminho_grafico_euclidiana)
        plt.close()
        logging.info(f"📈 Gráfico de evolução da distância Euclidiana salvo: {caminho_grafico_euclidiana}")

    # Gráfico de evolução do Score de Simetria Rotacional
    if 'Score_Simetria_Rotacional' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Score_Simetria_Rotacional', marker='o', markersize=4, linewidth=1, color='darkviolet')
        plt.title('Evolução do Score de Simetria Rotacional por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Score de Simetria')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_simetria = os.path.join(output_dir, "evolucao_simetria_rotacional.png")
        plt.savefig(caminho_grafico_simetria)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do score de simetria rotacional salvo: {caminho_grafico_simetria}")

    # Gráfico de evolução da Entropia das Diferenças
    if 'Entropia_Diferencas_Numeros' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Entropia_Diferencas_Numeros', marker='o', markersize=4, linewidth=1, color='navy')
        plt.title('Evolução da Entropia das Diferenças entre Números Sorteados')
        plt.xlabel('Concurso')
        plt.ylabel('Entropia de Shannon (Diferenças)')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_entropia_diff = os.path.join(output_dir, "evolucao_entropia_diferencas.png")
        plt.savefig(caminho_grafico_entropia_diff)
        plt.close()
        logging.info(f"📈 Gráfico de evolução da entropia das diferenças salvo: {caminho_grafico_entropia_diff}")

    # Relatório textual
    relatorio_txt_path = os.path.join(output_dir, "relatorio_analise_estrutural_grid.txt")
    with open(relatorio_txt_path, "w", encoding="utf-8") as f:
        f.write("--- Relatório de Análise Estrutural da Matriz da Mega-Sena ---\n\n")
        f.write(f"Data de Geração: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        f.write("Sumário das Novas Features Estruturais:\n")
        features_sumario = [
            'Qtd_Pares_Reflexivos',
            'Grid_Num_Conexoes',
            'Grid_Maior_Componente_Conectado',
            'Grid_Densidade_Conexoes',
            'Qtd_Numeros_Fibonacci',
            'Qtd_Pares_Razao_Aurea',
            'Media_Distancia_Euclidiana_Grid',
            'Variancia_Distancia_Euclidiana_Grid',
            'Score_Simetria_Rotacional',
            'Entropia_Diferencas_Numeros'
        ]
        features_sumario_exist = [f for f in features_sumario if f in df_com_features.columns]
        if features_sumario_exist:
            f.write(df_com_features[features_sumario_exist].describe().to_string() + "\n\n")
        else:
            f.write("Nenhuma feature estrutural disponível para sumário.\n\n")

        f.write("Interpretação das Métricas:\n")
        f.write("- **Qtd_Pares_Reflexivos**: Conta quantos pares de números (ex: 14 e 41) apareceram em um sorteio. Um número alto pode indicar um padrão de 'simetria'.\n")
        f.write("- **Grid_Num_Conexoes**: O número total de pares de números sorteados que são adjacentes (horizontal, vertical ou diagonal) na matriz 6x10. Indica o quão 'agrupados' os números estão no grid.\n")
        f.write("- **Grid_Maior_Componente_Conectado**: O tamanho do maior grupo de números sorteados que estão conectados entre si no grid. Um valor alto sugere um 'bloco' de números sorteados.\n")
        f.write("- **Grid_Densidade_Conexoes**: A proporção de conexões reais em relação ao máximo de conexões possíveis entre os números sorteados. Um valor alto indica que os números sorteados formam uma rede densa no grid.\n")
        f.write("- **Qtd_Numeros_Fibonacci**: Contagem de números da sequência de Fibonacci presentes no sorteio. Pode indicar uma 'preferência' por esses números.\n")
        f.write("- **Qtd_Pares_Razao_Aurea**: Contagem de pares de números cuja razão se aproxima da Razão Áurea. Sugere uma 'harmonia' ou proporção nos números sorteados.\n")
        f.write("- **Media_Distancia_Euclidiana_Grid**: Média da distância espacial entre os números no grid. Baixa média = números mais próximos; Alta média = números mais dispersos.\n")
        f.write("- **Variancia_Distancia_Euclidiana_Grid**: Variabilidade das distâncias. Baixa variância = dispersão consistente; Alta variância = dispersão irregular.\n")
        f.write("- **Score_Simetria_Rotacional**: Mede o grau de simetria rotacional dos números no grid. Um score alto indica que o padrão se repete após rotação.\n")
        f.write("- **Entropia_Diferencas_Numeros**: Entropia das diferenças entre números sorteados. Um valor alto sugere maior 'aleatoriedade' ou 'complexidade' na sequência das diferenças.\n")

    logging.info(f"📄 Relatório de análise estrutural do grid salvo: {relatorio_txt_path}")
    logging.info("✅ Geração de relatórios estruturais concluída.")

# --- Funções de Machine_Learning_analise_estrutural_grid_cao.py ---

def analisar_entropia_dist_linhas(df):
    """
    Calcula a Entropia da Distribuição de Números por Linhas da Matriz.
    """
    logging.info("⚙️ Analisando Entropia da Distribuição por Linhas...")
    df_result = df.copy()
    entropy_scores = []
    for _, row_data in df_result.iterrows():
        current_draw = list(row_data['Resultado'])
        # Contar quantos números caem em cada linha (0-5)
        row_counts = Counter()
        for num in current_draw:
            row, _ = map_number_to_grid_coords(num)
            if row is not None:
                row_counts[row] += 1
        # Criar distribuição de probabilidades para as 6 linhas
        probabilities = [row_counts[r] / len(current_draw) for r in range(MATRIX_ROWS)]
        entropy = calculate_shannon_entropy(probabilities)
        entropy_scores.append(entropy)
    df_result['Entropia_Dist_Linhas'] = entropy_scores
    logging.info("✅ Entropia da Distribuição por Linhas concluída.")
    return df_result

def analisar_golden_spiral_path(df):
    """
    Conta quantos números sorteados caem em um caminho pré-definido de Espiral Dourada.
    """
    logging.info("⚙️ Analisando contagem de números na Espiral Dourada...")
    df_result = df.copy()
    spiral_counts = []
    for _, row_data in df_result.iterrows():
        current_draw = set(row_data['Resultado'])
        count = sum(1 for num in current_draw if num in GOLDEN_SPIRAL_NUMBERS_SET)
        spiral_counts.append(count)
    df_result['Qtd_No_Espiral_Dourada'] = spiral_counts
    logging.info("✅ Contagem de números na Espiral Dourada concluída.")
    return df_result

def analisar_pi_phi_digit_presence(df):
    """
    Conta quantos dígitos únicos dos números sorteados estão presentes nos dígitos de Pi/Phi.
    """
    logging.info("⚙️ Analisando presença de dígitos de Pi/Phi nos números sorteados...")
    df_result = df.copy()
    pi_phi_digit_counts = []
    for _, row_data in df_result.iterrows():
        current_draw = list(row_data['Resultado'])
        
        drawn_digits = set()
        for num in current_draw:
            for digit in str(num):
                drawn_digits.add(int(digit))
        
        count = sum(1 for digit in drawn_digits if digit in COMBINED_PI_PHI_DIGITS)
        pi_phi_digit_counts.append(count)
    df_result['Qtd_Digitos_Pi_Phi'] = pi_phi_digit_counts
    logging.info("✅ Presença de dígitos de Pi/Phi concluída.")
    return df_result

def get_quadrant(number):
    """
    Determina em qual quadrante da matriz 6x10 um número se encontra.
    Quadrantes:
    1 | 2
    --+--
    3 | 4
    """
    r, c = map_number_to_grid_coords(number)
    if r is None or c is None:
        return None

    mid_row = MATRIX_ROWS / 2
    mid_col = MATRIX_COLS / 2

    if r < mid_row and c < mid_col:
        return 1
    elif r < mid_row and c >= mid_col:
        return 2
    elif r >= mid_row and c < mid_col:
        return 3
    elif r >= mid_row and c >= mid_col:
        return 4
    return None

def analisar_quadrant_concentration(df):
    """
    Calcula o score de concentração de números por quadrante da matriz.
    O score é o número máximo de dezenas em um único quadrante.
    """
    logging.info("⚙️ Analisando score de concentração por quadrante...")
    df_result = df.copy()
    concentration_scores = []

    for _, row_data in df_result.iterrows():
        current_draw = list(row_data['Resultado'])
        quadrant_counts = Counter()
        for num in current_draw:
            quad = get_quadrant(num)
            if quad is not None:
                quadrant_counts[quad] += 1
        
        if quadrant_counts:
            concentration_scores.append(max(quadrant_counts.values()))
        else:
            concentration_scores.append(0) # Nenhum número no sorteio ou todos fora do grid

    df_result['Score_Concentracao_Quadrante'] = concentration_scores
    logging.info("✅ Score de concentração por quadrante concluído.")
    return df_result

def gerar_relatorios_grid_cao(df_com_features, output_dir):
    """
    Gera relatórios textuais e visuais das novas features de caos (grid_cao).
    """
    logging.info("⚙️ Gerando relatórios de análise estrutural do grid (caos)...")

    if df_com_features.empty:
        logging.warning("⚠️ DataFrame vazio para gerar relatórios de caos.")
        return

    # Gráfico de evolução da Entropia da Distribuição por Linhas
    if 'Entropia_Dist_Linhas' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Entropia_Dist_Linhas', marker='o', markersize=4, linewidth=1, color='darkgreen')
        plt.title('Evolução da Entropia da Distribuição por Linhas do Grid')
        plt.xlabel('Concurso')
        plt.ylabel('Entropia por Linha')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_entropia_linhas = os.path.join(output_dir, "evolucao_entropia_linhas_caos.png")
        plt.savefig(caminho_grafico_entropia_linhas)
        plt.close()
        logging.info(f"📈 Gráfico de evolução da entropia por linhas salvo: {caminho_grafico_entropia_linhas}")

    # Gráfico de evolução da Quantidade de Números na Espiral Dourada
    if 'Qtd_No_Espiral_Dourada' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Qtd_No_Espiral_Dourada', marker='o', markersize=4, linewidth=1, color='goldenrod')
        plt.title('Evolução da Quantidade de Números na Espiral Dourada')
        plt.xlabel('Concurso')
        plt.ylabel('Quantidade de Números')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_espiral_dourada = os.path.join(output_dir, "evolucao_espiral_dourada_caos.png")
        plt.savefig(caminho_grafico_espiral_dourada)
        plt.close()
        logging.info(f"📈 Gráfico de evolução da espiral dourada salvo: {caminho_grafico_espiral_dourada}")

    # Gráfico de evolução da Quantidade de Dígitos de Pi/Phi
    if 'Qtd_Digitos_Pi_Phi' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Qtd_Digitos_Pi_Phi', marker='o', markersize=4, linewidth=1, color='darkcyan')
        plt.title('Evolução da Quantidade de Dígitos de Pi/Phi nos Números Sorteados')
        plt.xlabel('Concurso')
        plt.ylabel('Quantidade de Dígitos')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_pi_phi = os.path.join(output_dir, "evolucao_pi_phi_digitos_caos.png")
        plt.savefig(caminho_grafico_pi_phi)
        plt.close()
        logging.info(f"📈 Gráfico de evolução da presença de dígitos Pi/Phi salvo: {caminho_grafico_pi_phi}")

    # Gráfico de evolução do Score de Concentração por Quadrante
    if 'Score_Concentracao_Quadrante' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Score_Concentracao_Quadrante', marker='o', markersize=4, linewidth=1, color='firebrick')
        plt.title('Evolução do Score de Concentração por Quadrante')
        plt.xlabel('Concurso')
        plt.ylabel('Score de Concentração')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_concentracao_quadrante = os.path.join(output_dir, "evolucao_concentracao_quadrante_caos.png")
        plt.savefig(caminho_grafico_concentracao_quadrante)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do score de concentração por quadrante salvo: {caminho_grafico_concentracao_quadrante}")

    # Relatório textual
    relatorio_txt_path = os.path.join(output_dir, "relatorio_analise_estrutural_grid_cao.txt")
    with open(relatorio_txt_path, "w", encoding="utf-8") as f:
        f.write("--- Relatório de Análise Estrutural da Matriz da Mega-Sena (Caos) ---\n\n")
        f.write(f"Data de Geração: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        f.write("Sumário das Novas Features de Caos:\n")
        features_sumario = [
            'Entropia_Dist_Linhas',
            'Qtd_No_Espiral_Dourada',
            'Qtd_Digitos_Pi_Phi',
            'Score_Concentracao_Quadrante'
        ]
        features_sumario_exist = [f for f in features_sumario if f in df_com_features.columns]
        if features_sumario_exist:
            f.write(df_com_features[features_sumario_exist].describe().to_string() + "\n\n")
        else:
            f.write("Nenhuma feature de caos disponível para sumário.\n\n")

        f.write("Interpretação das Métricas:\n")
        f.write("- **Entropia_Dist_Linhas**: Mede a aleatoriedade na distribuição dos números sorteados pelas linhas da matriz. Um valor alto indica uma distribuição mais uniforme entre as linhas.\n")
        f.write("- **Qtd_No_Espiral_Dourada**: Conta quantos números do sorteio caem no caminho pré-definido da Espiral Dourada. Pode indicar padrões de 'design' ou 'harmonia' nos sorteios.\n")
        f.write("- **Qtd_Digitos_Pi_Phi**: Quantidade de dígitos únicos presentes nos números sorteados que também aparecem nos primeiros dígitos de Pi ou Phi. Uma métrica mais 'mística' ou curiosa.\n")
        f.write("- **Score_Concentracao_Quadrante**: Representa o número máximo de dezenas sorteadas em um único quadrante da matriz. Um score alto indica uma forte concentração espacial.\n")

    logging.info(f"📄 Relatório de análise estrutural do grid (caos) salvo: {relatorio_txt_path}")
    logging.info("✅ Geração de relatórios de caos concluída.")


# --- Funções de Machine_Learning_analise_estrutural_grid2.py ---

def get_number_coords(number):
    """Retorna as coordenadas (linha, coluna) de um número na matriz 6x10."""
    if 1 <= number <= TOTAL_NUMBERS:
        row = (number - 1) // MATRIX_COLS
        col = (number - 1) % MATRIX_COLS
        return (row, col)
    return None

def pre_calcular_frequencias_e_co_ocorrencias_grid2(df_historico):
    """
    Pre-calcula as frequências de cada número e a matriz de co-ocorrência de pares
    para todo o histórico. Retorna também a matriz de co-ocorrência normalizada.
    """
    logging.info("⚙️ Pré-calculando frequências de números e co-ocorrências de pares...")
    
    # Frequência de cada número
    all_drawn_numbers = []
    for result_list in df_historico['Resultado'].dropna():
        all_drawn_numbers.extend(result_list)
    number_frequencies = Counter(all_drawn_numbers)
    total_numbers_drawn = len(all_drawn_numbers)
    
    # Normaliza as frequências
    normalized_frequencies = {num: count / total_numbers_drawn for num, count in number_frequencies.items()}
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

    # Normaliza a matriz de co-ocorrência (para probabilidades)
    # Evita divisão por zero se não houver co-ocorrências
    sum_co_occurrences = np.sum(co_occurrence_matrix)
    normalized_co_occurrence_matrix = co_occurrence_matrix / sum_co_occurrences if sum_co_occurrences > 0 else np.zeros_like(co_occurrence_matrix, dtype=float)
    
    logging.info("✅ Pré-cálculos de frequências e co-ocorrências concluídos.")
    return normalized_frequencies, co_occurrence_matrix, normalized_co_occurrence_matrix


def analisar_qtd_pares_repelidos(df, co_occurrence_matrix, repulsion_threshold=1):
    """
    Calcula a quantidade de pares de números sorteados que raramente (ou nunca) co-ocorrem.
    'repulsion_threshold': Se a co-ocorrência for <= a este limiar, o par é considerado repelido.
    """
    logging.info(f"⚙️ Analisando quantidade de pares repelidos (limiar de co-ocorrência <= {repulsion_threshold})...")
    df_result = df.copy()
    repelled_pairs_counts = []

    for _, row_data in df_result.iterrows():
        current_draw = sorted(list(row_data['Resultado']))
        count = 0
        for num1, num2 in combinations(current_draw, 2):
            if co_occurrence_matrix[num1][num2] <= repulsion_threshold:
                count += 1
        repelled_pairs_counts.append(count)

    df_result['Qtd_Pares_Repelidos'] = repelled_pairs_counts
    logging.info("✅ Análise de pares repelidos concluída.")
    return df_result

def analisar_gradiente_espacial_medio(df):
    """
    Calcula o "gradiente espacial médio" dos números sorteados.
    Isso mede a média das diferenças nas coordenadas (linha, coluna) entre pares de números.
    Um gradiente alto indica números mais dispersos no grid.
    """
    logging.info("⚙️ Analisando gradiente espacial médio...")
    df_result = df.copy()
    mean_gradients = []

    for _, row_data in df_result.iterrows():
        current_draw = list(row_data['Resultado'])
        coords = [get_number_coords(num) for num in current_draw if get_number_coords(num) is not None]
        
        gradients = []
        if len(coords) > 1:
            for i in range(len(coords)):
                for j in range(i + 1, len(coords)):
                    r1, c1 = coords[i]
                    r2, c2 = coords[j]
                    # Diferença absoluta nas coordenadas
                    grad_r = abs(r2 - r1)
                    grad_c = abs(c2 - c1)
                    # Usamos a soma das diferenças absolutas como uma medida simples de "gradiente"
                    gradients.append(grad_r + grad_c)
        
        if gradients:
            mean_gradients.append(np.mean(gradients))
        else:
            mean_gradients.append(np.nan)

    df_result['Gradiente_Espacial_Medio'] = mean_gradients
    logging.info("✅ Análise de gradiente espacial médio concluída.")
    return df_result

def analisar_indice_agrupamento_fractal(df, proximity_threshold=1.5):
    """
    Calcula um índice de agrupamento fractal.
    Mede a tendência dos números sorteados de formarem "clusters" ou "agrupamentos"
    no grid, com base na proximidade.
    `proximity_threshold`: Distância Euclidiana máxima para considerar dois números "próximos".
    """
    logging.info(f"⚙️ Analisando índice de agrupamento fractal (limiar de proximidade: {proximity_threshold})...")
    df_result = df.copy()
    fractal_clustering_indices = []

    for _, row_data in df_result.iterrows():
        current_draw = list(row_data['Resultado'])
        coords = [get_number_coords(num) for num in current_draw if get_number_coords(num) is not None]
        
        num_proximate_pairs = 0
        total_possible_pairs = 0
        
        if len(coords) > 1:
            for i in range(len(coords)):
                for j in range(i + 1, len(coords)):
                    total_possible_pairs += 1
                    dist = euclidean_distance(coords[i], coords[j])
                    if dist <= proximity_threshold:
                        num_proximate_pairs += 1
        
        if total_possible_pairs > 0:
            # Índice simples: proporção de pares próximos
            index = num_proximate_pairs / total_possible_pairs
        else:
            index = np.nan # Não há pares para calcular

        fractal_clustering_indices.append(index)

    df_result['Indice_Agrupamento_Fractal'] = fractal_clustering_indices
    logging.info("✅ Análise de índice de agrupamento fractal concluída.")
    return df_result

def analisar_num_transicoes_caoticas(df):
    """
    Calcula o número de "transições caóticas" em um sorteio.
    Uma transição caótica ocorre quando a paridade (par/ímpar) ou a dezena (1-10, 11-20, etc.)
    muda drasticamente entre números consecutivos (após ordenação).
    """
    logging.info("⚙️ Analisando número de transições caóticas...")
    df_result = df.copy()
    chaotic_transitions_counts = []

    for _, row_data in df_result.iterrows():
        current_draw = sorted(list(row_data['Resultado']))
        
        transitions = 0
        if len(current_draw) > 1:
            for i in range(1, len(current_draw)):
                num1 = current_draw[i-1]
                num2 = current_draw[i]

                # Transição de paridade
                if (num1 % 2 != num2 % 2):
                    transitions += 1
                
                # Transição de dezena (ex: 9 para 11)
                if (num1 - 1) // 10 != (num2 - 1) // 10:
                    transitions += 1
        
        chaotic_transitions_counts.append(transitions)

    df_result['Num_Transicoes_Caoticas'] = chaotic_transitions_counts
    logging.info("✅ Análise de número de transições caóticas concluída.")
    return df_result

def analisar_energia_potencial_grid(df, normalized_frequencies, distance_decay_factor=1.5):
    """
    Calcula a "energia potencial" dos números sorteados no grid.
    A energia é maior para números mais frequentes e para números mais próximos
    de outros números frequentes.
    `distance_decay_factor`: Controla o quão rápido a "energia" decai com a distância.
    """
    logging.info(f"⚙️ Analisando energia potencial do grid (fator de decaimento: {distance_decay_factor})...")
    df_result = df.copy()
    potential_energies = []

    # Pré-calcular todas as coordenadas
    all_coords = {num: get_number_coords(num) for num in range(1, TOTAL_NUMBERS + 1)}

    for _, row_data in df_result.iterrows():
        current_draw = list(row_data['Resultado'])
        
        total_potential_energy = 0.0
        
        for num1 in current_draw:
            coord1 = all_coords.get(num1)
            if coord1 is None:
                continue
            
            # Energia base do número (frequência normalizada)
            energy_from_num1 = normalized_frequencies.get(num1, 0.0)
            
            # Adiciona energia de interação com outros números sorteados
            for num2 in current_draw:
                if num1 == num2:
                    continue
                
                coord2 = all_coords.get(num2)
                if coord2 is None:
                    continue
                
                dist = euclidean_distance(coord1, coord2)
                if dist > 0: # Evita divisão por zero
                    # A energia decai com a distância
                    energy_from_num1 += (normalized_frequencies.get(num2, 0.0) / (dist ** distance_decay_factor))
            
            total_potential_energy += energy_from_num1
        
        potential_energies.append(total_potential_energy)

    df_result['Energia_Potencial_Grid'] = potential_energies
    logging.info("✅ Análise de energia potencial do grid concluída.")
    return df_result

def gerar_relatorios_grid2(df_com_features, output_dir):
    """
    Gera relatórios textuais e visuais das novas features de caos (grid2).
    """
    logging.info("⚙️ Gerando relatórios de análise estrutural do grid 2 (caos)...")

    if df_com_features.empty:
        logging.warning("⚠️ DataFrame vazio para gerar relatórios estruturais do grid 2.")
        return

    # Gráfico de evolução da Quantidade de Pares Repelidos
    if 'Qtd_Pares_Repelidos' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Qtd_Pares_Repelidos', marker='o', markersize=4, linewidth=1, color='darkred')
        plt.title('Evolução da Quantidade de Pares Repelidos por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Quantidade de Pares Repelidos')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_repelidos = os.path.join(output_dir, "evolucao_pares_repelidos.png")
        plt.savefig(caminho_grafico_repelidos)
        plt.close()
        logging.info(f"📈 Gráfico de evolução de pares repelidos salvo: {caminho_grafico_repelidos}")

    # Gráfico de evolução do Gradiente Espacial Médio
    if 'Gradiente_Espacial_Medio' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Gradiente_Espacial_Medio', marker='o', markersize=4, linewidth=1, color='darkblue')
        plt.title('Evolução do Gradiente Espacial Médio por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Gradiente Espacial Médio')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_gradiente = os.path.join(output_dir, "evolucao_gradiente_espacial_medio.png")
        plt.savefig(caminho_grafico_gradiente)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do gradiente espacial médio salvo: {caminho_grafico_gradiente}")

    # Gráfico de evolução do Índice de Agrupamento Fractal
    if 'Indice_Agrupamento_Fractal' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Indice_Agrupamento_Fractal', marker='o', markersize=4, linewidth=1, color='darkgreen')
        plt.title('Evolução do Índice de Agrupamento Fractal por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Índice de Agrupamento Fractal')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_agrupamento = os.path.join(output_dir, "evolucao_indice_agrupamento_fractal.png")
        plt.savefig(caminho_grafico_agrupamento)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do índice de agrupamento fractal salvo: {caminho_grafico_agrupamento}")

    # Gráfico de evolução do Número de Transições Caóticas
    if 'Num_Transicoes_Caoticas' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Num_Transicoes_Caoticas', marker='o', markersize=4, linewidth=1, color='darkorange')
        plt.title('Evolução do Número de Transições Caóticas por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Número de Transições Caóticas')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_transicoes = os.path.join(output_dir, "evolucao_num_transicoes_caoticas.png")
        plt.savefig(caminho_grafico_transicoes)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do número de transições caóticas salvo: {caminho_grafico_transicoes}")

    # Gráfico de evolução da Energia Potencial do Grid
    if 'Energia_Potencial_Grid' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Energia_Potencial_Grid', marker='o', markersize=4, linewidth=1, color='darkviolet')
        plt.title('Evolução da Energia Potencial do Grid por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Energia Potencial do Grid')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_energia_potencial = os.path.join(output_dir, "evolucao_energia_potencial_grid.png")
        plt.savefig(caminho_grafico_energia_potencial)
        plt.close()
        logging.info(f"📈 Gráfico de evolução da energia potencial do grid salvo: {caminho_grafico_energia_potencial}")

    # Relatório textual
    relatorio_txt_path = os.path.join(output_dir, "relatorio_analise_estrutural_grid2.txt")
    with open(relatorio_txt_path, "w", encoding="utf-8") as f:
        f.write("--- Relatório de Análise Estrutural da Matriz da Mega-Sena (Caos Avançado) ---\n\n")
        f.write(f"Data de Geração: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        f.write("Sumário das Novas Features de Caos (Avançado):\n")
        features_sumario = [
            'Qtd_Pares_Repelidos',
            'Gradiente_Espacial_Medio',
            'Indice_Agrupamento_Fractal',
            'Num_Transicoes_Caoticas',
            'Energia_Potencial_Grid'
        ]
        features_sumario_exist = [f for f in features_sumario if f in df_com_features.columns]
        if features_sumario_exist:
            f.write(df_com_features[features_sumario_exist].describe().to_string() + "\n\n")
        else:
            f.write("Nenhuma feature de caos avançado disponível para sumário.\n\n")

        f.write("Interpretação das Métricas:\n")
        f.write("- **Qtd_Pares_Repelidos**: Quantidade de pares de números sorteados que raramente (ou nunca) apareceram juntos no histórico. Um valor alto pode indicar uma tendência a 'quebrar' padrões comuns.\n")
        f.write("- **Gradiente_Espacial_Medio**: Média das diferenças de coordenadas (linha, coluna) entre os números sorteados. Um gradiente alto sugere que os números estão mais dispersos no grid.\n")
        f.write("- **Indice_Agrupamento_Fractal**: Mede a tendência dos números sorteados de formarem agrupamentos no grid. Um índice alto indica maior agrupamento.\n")
        f.write("- **Num_Transicoes_Caoticas**: Número de mudanças abruptas (paridade, dezena) entre números consecutivos no sorteio. Um valor alto pode indicar maior 'aleatoriedade' ou 'caos' no padrão do sorteio.\n")
        f.write("- **Energia_Potencial_Grid**: Métrica que combina a frequência dos números com a proximidade no grid. Números mais frequentes e próximos geram maior 'energia'.\n")
    
    logging.info(f"📄 Relatório de análise estrutural do grid 2 (caos) salvo: {relatorio_txt_path}")
    logging.info("✅ Geração de relatórios de caos avançado concluída.")


# --- Funções de Machine_Learning_analise_estrutural_grid3.py ---

def analisar_resonance_score_fibonacci(df, co_occurrence_matrix):
    """
    Calcula um 'Prisma de Penrose Fibonacciano' ou Score de Ressonância Fibonacci.
    Mede a frequência de co-ocorrência de pares de números de Fibonacci.
    """
    logging.info("⚙️ Analisando Prisma de Penrose Fibonacciano (Score de Ressonância Fibonacci)...")
    df_result = df.copy()
    resonance_scores = []

    for _, row_data in df_result.iterrows():
        current_draw = sorted(list(row_data['Resultado']))
        score = 0
        fib_numbers_in_draw = [n for n in current_draw if n in FIBONACCI_NUMBERS]

        if len(fib_numbers_in_draw) >= 2:
            for num1, num2 in combinations(fib_numbers_in_draw, 2):
                # Soma a co-ocorrência dos pares de Fibonacci
                score += co_occurrence_matrix[num1][num2]
        
        resonance_scores.append(score)

    df_result['Score_Ressonancia_Fibonacci'] = resonance_scores
    logging.info("✅ Análise de Prisma de Penrose Fibonacciano concluída.")
    return df_result

def analisar_gravitational_pull_score(df, normalized_frequencies):
    """
    Calcula um 'Fractal-Loop de Curvatura Espaciotemporal' ou Score de Atração Gravitacional.
    Mede a "atração" entre números sorteados, ponderada pela sua frequência histórica e distância no grid.
    """
    logging.info("⚙️ Analisando Fractal-Loop de Curvatura Espaciotemporal (Score de Atração Gravitacional)...")
    df_result = df.copy()
    gravitational_pull_scores = []

    # Pré-calcular todas as coordenadas
    all_coords = {num: get_number_coords(num) for num in range(1, TOTAL_NUMBERS + 1)}

    for _, row_data in df_result.iterrows():
        current_draw = list(row_data['Resultado'])
        pull_score = 0.0

        if len(current_draw) >= 2:
            for num1, num2 in combinations(current_draw, 2):
                coord1 = all_coords.get(num1)
                coord2 = all_coords.get(num2)
                
                if coord1 is None or coord2 is None:
                    continue

                dist = euclidean_distance(coord1, coord2)
                
                if dist > 0:
                    # Atração é proporcional ao produto das frequências e inversamente proporcional à distância
                    freq1 = normalized_frequencies.get(num1, 0.0)
                    freq2 = normalized_frequencies.get(num2, 0.0)
                    pull_score += (freq1 * freq2) / dist
        
        gravitational_pull_scores.append(pull_score)

    df_result['Score_Atracao_Gravitacional'] = gravitational_pull_scores
    logging.info("✅ Análise de Fractal-Loop de Curvatura Espaciotemporal concluída.")
    return df_result

def analisar_pattern_distortion_score(df):
    """
    Calcula um 'Prisma-Cubo Estocástico' ou Score de Distorção de Padrão.
    Mede o quão "distorcido" um sorteio está em relação a um padrão ideal (ex: distribuição uniforme).
    Pode ser baseado na variância das frequências relativas dos números sorteados em um sorteio.
    """
    logging.info("⚙️ Analisando Prisma-Cubo Estocástico (Score de Distorção de Padrão)...")
    df_result = df.copy()
    distortion_scores = []

    for _, row_data in df_result.iterrows():
        current_draw = list(row_data['Resultado'])
        
        if not current_draw:
            distortion_scores.append(np.nan)
            continue
            
        # Frequência de cada número no sorteio atual
        draw_counts = Counter(current_draw)
        
        # Probabilidade esperada para uma distribuição uniforme (1/60 para cada número)
        expected_prob = 1.0 / TOTAL_NUMBERS
        
        # Calcula a soma dos quadrados das diferenças entre a frequência observada e a esperada
        # Para cada número no sorteio, sua frequência é 1/6. Para os não sorteados, 0.
        # Uma abordagem mais robusta seria comparar a distribuição do sorteio com a distribuição histórica uniforme.
        # Aqui, vamos simplificar para a variância das frequências relativas dos números sorteados.
        
        # Frequências relativas dos números sorteados no sorteio atual
        relative_frequencies = [count / len(current_draw) for count in draw_counts.values()]
        
        if len(relative_frequencies) > 1:
            distortion = np.var(relative_frequencies)
        else:
            distortion = 0.0 # Se há apenas um número ou nenhum, variância é 0
            
        distortion_scores.append(distortion)

    df_result['Score_Distorcao_Padrao'] = distortion_scores
    logging.info("✅ Análise de Prisma-Cubo Estocástico concluída.")
    return df_result

def analisar_spectral_features(df):
    """
    Calcula 'O Prisma das 9 Frequências' ou features espectrais.
    Usa a Transformada Rápida de Fourier (FFT) na série de somas dos sorteios
    para identificar frequências dominantes (ciclos).
    """
    logging.info("⚙️ Analisando O Prisma das 9 Frequências (Features Espectrais)...")
    df_result = df.copy()
    
    # Certifica-se que 'Soma_Total' está disponível
    if 'Soma_Total' not in df_result.columns:
        df_result['Soma_Total'] = df_result['Resultado'].apply(lambda x: sum(x) if isinstance(x, list) else np.nan)

    # Remove NaNs da série antes de aplicar FFT
    soma_total_series = df_result['Soma_Total'].dropna().values
    
    # Precisamos de pelo menos 2 pontos para FFT
    if len(soma_total_series) < 2:
        logging.warning("⚠️ Série 'Soma_Total' muito curta para análise espectral. Retornando NaNs.")
        df_result['Componente_Espectral_Dominante'] = np.nan
        df_result['Amplitude_Espectral_Dominante'] = np.nan
        return df_result

    try:
        # Aplica FFT
        yf = fft(soma_total_series)
        N = len(soma_total_series)
        xf = np.fft.fftfreq(N, 1) # Frequências correspondentes

        # Ignora a componente DC (frequência 0) e a parte simétrica
        idx = np.argsort(np.abs(yf[1:N//2]))[::-1] # Índices das maiores amplitudes
        
        # Pega a frequência dominante e sua amplitude
        dominant_freq_idx = idx[0] + 1 # +1 para compensar o fatiamento [1:N//2]
        dominant_frequency = xf[dominant_freq_idx]
        dominant_amplitude = np.abs(yf[dominant_freq_idx])
        
        # Adiciona as features ao DataFrame
        # Para alinhar com o DataFrame original, precisamos de NaNs para os valores não calculados
        # e então preencher os valores calculados
        
        # Cria colunas com NaNs
        df_result['Componente_Espectral_Dominante'] = np.nan
        df_result['Amplitude_Espectral_Dominante'] = np.nan

        # Preenche os valores calculados apenas para as linhas que tinham dados
        # A forma mais simples é criar um Series com o mesmo índice da série original
        # e depois usar .update() ou merge.
        # Como a FFT é para a série inteira, o valor será o mesmo para todos os concursos.
        # Ou, se quisermos uma janela deslizante, teríamos que adaptar a FFT para isso.
        # Por simplicidade, assumimos que esta é uma característica geral da série.
        df_result['Componente_Espectral_Dominante'] = dominant_frequency
        df_result['Amplitude_Espectral_Dominante'] = dominant_amplitude

    except Exception as e:
        logging.error(f"❌ Erro ao calcular features espectrais: {e}")
        df_result['Componente_Espectral_Dominante'] = np.nan
        df_result['Amplitude_Espectral_Dominante'] = np.nan

    logging.info("✅ Análise de O Prisma das 9 Frequências concluída.")
    return df_result


def analisar_sacred_geometry_score(df):
    """
    Calcula uma 'Catedral Fractal' ou Score de Geometria Sagrada.
    Mede a presença de números que formam padrões geométricos específicos (ex: triângulos, quadrados)
    na matriz 6x10. Isso é mais conceitual e pode ser simplificado.
    Por exemplo, contar a quantidade de números primos ou números com propriedades especiais.
    """
    logging.info("⚙️ Analisando Catedral Fractal (Score de Geometria Sagrada)...")
    df_result = df.copy()
    sacred_geometry_scores = []

    # Exemplo simplificado: Contar números primos no sorteio
    # (Pode ser expandido para incluir outros padrões geométricos ou numerológicos)
    PRIMES_UP_TO_60 = {2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59}

    for _, row_data in df_result.iterrows():
        current_draw = set(row_data['Resultado'])
        
        # Score baseado na quantidade de números primos
        score = sum(1 for num in current_draw if num in PRIMES_UP_TO_60)
        
        sacred_geometry_scores.append(score)

    df_result['Score_Geometria_Sagrada'] = sacred_geometry_scores
    logging.info("✅ Análise de Catedral Fractal concluída.")
    return df_result


def gerar_relatorios_grid3(df_com_features, output_dir):
    """
    Gera relatórios textuais e visuais das novas features de caos e misticismo (grid3).
    """
    logging.info("⚙️ Gerando relatórios de análise estrutural do grid 3 (caos e misticismo)...")

    if df_com_features.empty:
        logging.warning("⚠️ DataFrame vazio para gerar relatórios estruturais do grid 3.")
        return

    # Gráfico de evolução do Score de Ressonância Fibonacci
    if 'Score_Ressonancia_Fibonacci' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Score_Ressonancia_Fibonacci', marker='o', markersize=4, linewidth=1, color='darkviolet')
        plt.title('Evolução do Score de Ressonância Fibonacci por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Score de Ressonância Fibonacci')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_fibonacci_res = os.path.join(output_dir, "evolucao_ressonancia_fibonacci.png")
        plt.savefig(caminho_grafico_fibonacci_res)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do score de ressonância Fibonacci salvo: {caminho_grafico_fibonacci_res}")

    # Gráfico de evolução do Score de Atração Gravitacional
    if 'Score_Atracao_Gravitacional' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Score_Atracao_Gravitacional', marker='o', markersize=4, linewidth=1, color='indigo')
        plt.title('Evolução do Score de Atração Gravitacional por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Score de Atração Gravitacional')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_atracao_grav = os.path.join(output_dir, "evolucao_atracao_gravitacional.png")
        plt.savefig(caminho_grafico_atracao_grav)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do score de atração gravitacional salvo: {caminho_grafico_atracao_grav}")

    # Gráfico de evolução do Score de Distorção de Padrão
    if 'Score_Distorcao_Padrao' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Score_Distorcao_Padrao', marker='o', markersize=4, linewidth=1, color='darkorange')
        plt.title('Evolução do Score de Distorção de Padrão por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Score de Distorção de Padrão')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_distorcao = os.path.join(output_dir, "evolucao_distorcao_padrao.png")
        plt.savefig(caminho_grafico_distorcao)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do score de distorção de padrão salvo: {caminho_grafico_distorcao}")

    # Gráfico de evolução da Componente Espectral Dominante
    if 'Componente_Espectral_Dominante' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Componente_Espectral_Dominante', marker='o', markersize=4, linewidth=1, color='blue')
        plt.title('Evolução da Componente Espectral Dominante (Frequência)')
        plt.xlabel('Concurso')
        plt.ylabel('Frequência Dominante')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_espectral_freq = os.path.join(output_dir, "evolucao_componente_espectral_dominante.png")
        plt.savefig(caminho_grafico_espectral_freq)
        plt.close()
        logging.info(f"📈 Gráfico de evolução da componente espectral dominante (frequência) salvo: {caminho_grafico_espectral_freq}")

    # Gráfico de evolução da Amplitude Espectral Dominante
    if 'Amplitude_Espectral_Dominante' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Amplitude_Espectral_Dominante', marker='o', markersize=4, linewidth=1, color='green')
        plt.title('Evolução da Amplitude Espectral Dominante')
        plt.xlabel('Concurso')
        plt.ylabel('Amplitude Dominante')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_espectral_amp = os.path.join(output_dir, "evolucao_amplitude_espectral_dominante.png")
        plt.savefig(caminho_grafico_espectral_amp)
        plt.close()
        logging.info(f"📈 Gráfico de evolução da amplitude espectral dominante salvo: {caminho_grafico_espectral_amp}")

    # Gráfico de evolução do Score de Geometria Sagrada
    if 'Score_Geometria_Sagrada' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Score_Geometria_Sagrada', marker='o', markersize=4, linewidth=1, color='purple')
        plt.title('Evolução do Score de Geometria Sagrada por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Score de Geometria Sagrada')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_geometria_sagrada = os.path.join(output_dir, "evolucao_geometria_sagrada.png")
        plt.savefig(caminho_grafico_geometria_sagrada)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do score de geometria sagrada salvo: {caminho_grafico_geometria_sagrada}")


    # Relatório textual
    relatorio_txt_path = os.path.join(output_dir, "relatorio_analise_estrutural_grid3.txt")
    with open(relatorio_txt_path, "w", encoding="utf-8") as f:
        f.write("--- Relatório de Análise Estrutural da Matriz da Mega-Sena (Caos e Misticismo) ---\n\n")
        f.write(f"Data de Geração: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        f.write("Sumário das Novas Features de Caos e Misticismo:\n")
        features_sumario = [
            'Score_Ressonancia_Fibonacci',
            'Score_Atracao_Gravitacional',
            'Score_Distorcao_Padrao',
            'Componente_Espectral_Dominante',
            'Amplitude_Espectral_Dominante',
            'Score_Geometria_Sagrada'
        ]
        features_sumario_exist = [f for f in features_sumario if f in df_com_features.columns]
        if features_sumario_exist:
            f.write(df_com_features[features_sumario_exist].describe().to_string() + "\n\n")
        else:
            f.write("Nenhuma feature de caos e misticismo disponível para sumário.\n\n")

        f.write("Interpretação das Métricas:\n")
        f.write("- **Score_Ressonancia_Fibonacci**: Mede a frequência de co-ocorrência de pares de números de Fibonacci. Um score alto pode sugerir uma 'ressonância' com padrões Fibonacci.\n")
        f.write("- **Score_Atracao_Gravitacional**: Quantifica a 'atração' entre números sorteados, ponderada pela frequência e proximidade no grid. Valores mais altos indicam maior tendência de números frequentes estarem próximos.\n")
        f.write("- **Score_Distorcao_Padrao**: Avalia o quão 'distorcido' um sorteio está em relação a uma distribuição ideal. Um score alto sugere um sorteio menos 'padrão'.\n")
        f.write("- **Componente_Espectral_Dominante**: A frequência mais proeminente na série de 'Soma_Total' dos sorteios. Pode indicar ciclos ou periodicidades ocultas.\n")
        f.write("- **Amplitude_Espectral_Dominante**: A força da frequência dominante. Uma amplitude alta para uma frequência específica sugere um ciclo mais pronunciado.\n")
        f.write("- **Score_Geometria_Sagrada**: Um score baseado na presença de números primos (ou outros padrões 'sagrados') no sorteio. Uma métrica mais simbólica.\n")

    logging.info(f"📄 Relatório de análise estrutural do grid 3 (caos e misticismo) salvo: {relatorio_txt_path}")
    logging.info("✅ Geração de relatórios de caos e misticismo concluída.")


# --- Funções de Machine_Learning_analise_estrutural_grid4.py ---

def analisar_quantum_entanglement_score(df, co_occurrence_matrix):
    """
    Calcula um 'Score de Entrelaçamento Quântico'.
    Baseia-se na co-ocorrência de números "distantes" no grid, mas que aparecem juntos
    com frequência, sugerindo uma "conexão não-local".
    """
    logging.info("⚙️ Analisando Score de Entrelaçamento Quântico...")
    df_result = df.copy()
    entanglement_scores = []

    # Pré-calcular todas as coordenadas
    all_coords = {num: get_number_coords(num) for num in range(1, TOTAL_NUMBERS + 1)}

    for _, row_data in df_result.iterrows():
        current_draw = sorted(list(row_data['Resultado']))
        score = 0.0
        
        if len(current_draw) >= 2:
            for num1, num2 in combinations(current_draw, 2):
                coord1 = all_coords.get(num1)
                coord2 = all_coords.get(num2)
                
                if coord1 is None or coord2 is None:
                    continue

                dist = euclidean_distance(coord1, coord2)
                
                # Considera "distante" se a distância for maior que a média ou mediana das distâncias.
                # Para simplificar, vamos usar um limiar fixo, por exemplo, > 3.0 unidades de distância.
                if dist > 3.0: 
                    # O score aumenta com a frequência de co-ocorrência de pares distantes
                    score += co_occurrence_matrix[num1][num2]
        
        entanglement_scores.append(score)

    df_result['Score_Entrelaçamento_Quantico'] = entanglement_scores
    logging.info("✅ Análise de Score de Entrelaçamento Quântico concluída.")
    return df_result

def analisar_harmonic_deviation_score(df):
    """
    Calcula o 'Desvio da Série Harmônica'.
    Mede o quão distante a distribuição dos números sorteados está de uma progressão harmônica ideal.
    Pode ser a soma dos desvios absolutos da posição esperada em uma série harmônica.
    """
    logging.info("⚙️ Analisando Desvio da Série Harmônica...")
    df_result = df.copy()
    harmonic_deviations = []

    for _, row_data in df_result.iterrows():
        current_draw = sorted(list(row_data['Resultado']))
        deviation = 0.0
        
        if len(current_draw) > 0:
            # A série harmônica para 6 números seria 1/1, 1/2, 1/3, 1/4, 1/5, 1/6
            # Ou, mais aplicável, a proporção esperada de cada número em uma distribuição uniforme.
            # Vamos simplificar para a soma dos inversos dos números, e ver o desvio da média.
            
            # Soma harmônica esperada (para 60 números)
            # harmonic_sum_total = sum(1/i for i in range(1, TOTAL_NUMBERS + 1))
            
            # Soma harmônica dos números sorteados
            if all(num != 0 for num in current_draw):
                draw_harmonic_sum = sum(1/num for num in current_draw)
            else:
                draw_harmonic_sum = 0.0 # Evita divisão por zero

            # Comparar com uma média esperada ou um valor de referência
            # Para simplificar, vamos usar a variância dos inversos dos números sorteados.
            if len(current_draw) > 1 and all(num != 0 for num in current_draw):
                inverses = [1/num for num in current_draw]
                deviation = np.var(inverses)
            else:
                deviation = np.nan # Não há dados suficientes ou números inválidos

        harmonic_deviations.append(deviation)

    df_result['Desvio_Serie_Harmonica'] = harmonic_deviations
    logging.info("✅ Análise de Desvio da Série Harmônica concluída.")
    return df_result

def analisar_lyapunov_proxy(df):
    """
    Calcula um 'Proxy do Expoente de Lyapunov'.
    Mede a taxa de divergência de trajetórias próximas no espaço de fase.
    Para dados de loteria, pode ser a taxa de mudança nas diferenças entre números.
    Um valor alto sugere comportamento caótico.
    """
    logging.info("⚙️ Analisando Proxy do Expoente de Lyapunov...")
    df_result = df.copy()
    lyapunov_proxies = []

    # Certifica-se que 'Soma_Total' está disponível
    if 'Soma_Total' not in df_result.columns:
        df_result['Soma_Total'] = df_result['Resultado'].apply(lambda x: sum(x) if isinstance(x, list) else np.nan)


    # Iterar a partir do segundo elemento (índice 1) para sempre ter um anterior
    for idx in range(len(df_result)):
        if idx == 0: # Para o primeiro sorteio, não há sorteio anterior para comparar
            lyapunov_proxies.append(np.nan)
            continue

        # Pega a soma total do sorteio atual e do sorteio anterior usando .iloc para indexação posicional
        current_sum = df_result.iloc[idx]['Soma_Total']
        previous_sum = df_result.iloc[idx-1]['Soma_Total']

        if pd.isna(current_sum) or pd.isna(previous_sum) or previous_sum == 0:
            lyapunov_proxies.append(np.nan)
            continue
        
        # Uma medida simplificada do "expoente de Lyapunov"
        # É a taxa de crescimento da diferença entre duas "trajetórias" (somas)
        # abs(log(current_sum / previous_sum))
        try:
            proxy = abs(math.log(current_sum / previous_sum))
        except (ValueError, ZeroDivisionError):
            proxy = np.nan
        
        lyapunov_proxies.append(proxy)

    df_result['Proxy_Expoente_Lyapunov'] = lyapunov_proxies
    logging.info("✅ Análise de Proxy do Expoente de Lyapunov concluída.")
    return df_result



def analisar_information_content(df, normalized_frequencies, normalized_co_occurrence_matrix):
    """
    Calcula o 'Conteúdo de Informação do Sorteio'.
    Mede a surpresa de um sorteio, com base na probabilidade de ocorrência dos números
    e seus pares. Sorteios com números raros ou pares raros têm alto conteúdo de informação.
    """
    logging.info("⚙️ Analisando Conteúdo de Informação do Sorteio...")
    df_result = df.copy()
    information_contents = []

    for _, row_data in df_result.iterrows():
        current_draw = sorted(list(row_data['Resultado']))
        info_content = 0.0
        
        # Informação dos números individuais
        for num in current_draw:
            prob = normalized_frequencies.get(num, 0.0)
            if prob > 0:
                info_content -= math.log2(prob) # -log2(P) é a informação

        # Informação dos pares (co-ocorrência)
        if len(current_draw) >= 2:
            for num1, num2 in combinations(current_draw, 2):
                prob_pair = normalized_co_occurrence_matrix[num1][num2]
                if prob_pair > 0:
                    info_content -= math.log2(prob_pair)
        
        information_contents.append(info_content)

    df_result['Conteudo_Informacao_Sorteio'] = information_contents
    logging.info("✅ Análise de Conteúdo de Informação do Sorteio concluída.")
    return df_result

def _lempel_ziv_complexity_binary(s):
    """Função auxiliar para Lempel-Ziv em uma string binária."""
    n = len(s)
    if n == 0:
        return 0.0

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
    
    if n > 1:
        normalized_complexity = c / (n / math.log2(n))
    else:
        normalized_complexity = c
    
    return normalized_complexity

def analisar_lempel_ziv_complexity(df):
    """
    Calcula a 'Complexidade de Lempel-Ziv (Paridade)'.
    Binariza a sequência de sorteios (ex: 0 para par, 1 para ímpar na Soma_Total)
    e mede a complexidade da sequência binária.
    """
    logging.info("⚙️ Analisando Complexidade de Lempel-Ziv (Paridade)...")
    df_result = df.copy()
    lz_complexities = []

    # Certifica-se que 'Soma_Total' está disponível
    if 'Soma_Total' not in df_result.columns:
        df_result['Soma_Total'] = df_result['Resultado'].apply(lambda x: sum(x) if isinstance(x, list) else np.nan)

    # Cria uma sequência binária baseada na paridade da Soma_Total
    # 0 para par, 1 para ímpar
    binary_sequence = df_result['Soma_Total'].dropna().apply(lambda x: 1 if x % 2 != 0 else 0).tolist()
    
    if not binary_sequence:
        logging.warning("⚠️ Série binária de Soma_Total vazia para Complexidade de Lempel-Ziv. Retornando NaNs.")
        df_result['Complexidade_Lempel_Ziv_Paridade'] = np.nan
        return df_result

    # Calcula a complexidade Lempel-Ziv para a sequência binária completa
    # Como LZ é para a série inteira, o valor será o mesmo para todos os concursos.
    # Se quisermos uma janela deslizante, teríamos que adaptar isso.
    lz_score = _lempel_ziv_complexity_binary(''.join(map(str, binary_sequence)))
    
    df_result['Complexidade_Lempel_Ziv_Paridade'] = lz_score
    logging.info("✅ Análise de Complexidade de Lempel-Ziv (Paridade) concluída.")
    return df_result


def gerar_relatorios_grid4(df_com_features, output_dir):
    """
    Gera relatórios textuais e visuais das novas features de teoria do caos e informação (grid4).
    """
    logging.info("⚙️ Gerando relatórios de análise estrutural do grid 4 (teoria do caos e informação)...")

    if df_com_features.empty:
        logging.warning("⚠️ DataFrame vazio para gerar relatórios estruturais do grid 4.")
        return

    # Gráfico de evolução do Score de Entrelaçamento Quântico
    if 'Score_Entrelaçamento_Quantico' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Score_Entrelaçamento_Quantico', marker='o', markersize=4, linewidth=1, color='magenta')
        plt.title('Evolução do Score de Entrelaçamento Quântico por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Score de Entrelaçamento Quântico')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_entanglement = os.path.join(output_dir, "evolucao_entrelaçamento_quantico.png")
        plt.savefig(caminho_grafico_entanglement)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do score de entrelaçamento quântico salvo: {caminho_grafico_entanglement}")

    # Gráfico de evolução do Desvio da Série Harmônica
    if 'Desvio_Serie_Harmonica' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Desvio_Serie_Harmonica', marker='o', markersize=4, linewidth=1, color='lime')
        plt.title('Evolução do Desvio da Série Harmônica por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Desvio da Série Harmônica')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_harmonic = os.path.join(output_dir, "evolucao_desvio_serie_harmonica.png")
        plt.savefig(caminho_grafico_harmonic)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do desvio da série harmônica salvo: {caminho_grafico_harmonic}")

    # Gráfico de evolução do Proxy do Expoente de Lyapunov
    if 'Proxy_Expoente_Lyapunov' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Proxy_Expoente_Lyapunov', marker='o', markersize=4, linewidth=1, color='gold')
        plt.title('Evolução do Proxy do Expoente de Lyapunov por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Proxy do Expoente de Lyapunov')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_lyapunov = os.path.join(output_dir, "evolucao_lyapunov_proxy.png")
        plt.savefig(caminho_grafico_lyapunov)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do proxy do expoente de Lyapunov salvo: {caminho_grafico_lyapunov}")

    # Gráfico de evolução do Conteúdo de Informação do Sorteio
    if 'Conteudo_Informacao_Sorteio' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Conteudo_Informacao_Sorteio', marker='o', markersize=4, linewidth=1, color='darkcyan')
        plt.title('Evolução do Conteúdo de Informação do Sorteio por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Conteúdo de Informação')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_info_content = os.path.join(output_dir, "evolucao_conteudo_informacao.png")
        plt.savefig(caminho_grafico_info_content)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do conteúdo de informação do sorteio salvo: {caminho_grafico_info_content}")

    # Gráfico de evolução da Complexidade de Lempel-Ziv (Paridade)
    if 'Complexidade_Lempel_Ziv_Paridade' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Complexidade_Lempel_Ziv_Paridade', marker='o', markersize=4, linewidth=1, color='saddlebrown')
        plt.title('Evolução da Complexidade de Lempel-Ziv (Paridade da Soma Total)')
        plt.xlabel('Concurso')
        plt.ylabel('Complexidade Lempel-Ziv')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_lz_paridade = os.path.join(output_dir, "evolucao_lempel_ziv_paridade.png")
        plt.savefig(caminho_grafico_lz_paridade)
        plt.close()
        logging.info(f"📈 Gráfico de evolução da complexidade de Lempel-Ziv (paridade) salvo: {caminho_grafico_lz_paridade}")


    # Relatório textual
    relatorio_txt_path = os.path.join(output_dir, "relatorio_analise_estrutural_grid4.txt")
    with open(relatorio_txt_path, "w", encoding="utf-8") as f:
        f.write("--- Relatório de Análise Estrutural da Matriz da Mega-Sena (Teoria do Caos e Informação) ---\n\n")
        f.write(f"Data de Geração: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        f.write("Sumário das Novas Features de Teoria do Caos e Informação:\n")
        features_sumario = [
            'Score_Entrelaçamento_Quantico',
            'Desvio_Serie_Harmonica',
            'Proxy_Expoente_Lyapunov',
            'Conteudo_Informacao_Sorteio',
            'Complexidade_Lempel_Ziv_Paridade'
        ]
        features_sumario_exist = [f for f in features_sumario if f in df_com_features.columns]
        if features_sumario_exist:
            f.write(df_com_features[features_sumario_exist].describe().to_string() + "\n\n")
        else:
            f.write("Nenhuma feature de teoria do caos e informação disponível para sumário.\n\n")

        f.write("Interpretação das Métricas:\n")
        f.write("- **Score_Entrelaçamento_Quantico**: Mede a tendência de números distantes no grid co-ocorrerem. Um score alto sugere 'conexões ocultas' ou padrões não-locais.\n")
        f.write("- **Desvio_Serie_Harmonica**: Indica o quão a distribuição dos números sorteados se desvia de uma progressão harmônica ideal. Valores altos sugerem desvio do 'equilíbrio' harmônico.\n")
        f.write("- **Proxy_Expoente_Lyapunov**: Um indicador da taxa de divergência de trajetórias. Valores altos podem sugerir um comportamento mais caótico e imprevisível nos sorteios.\n")
        f.write("- **Conteudo_Informacao_Sorteio**: Quantifica a 'surpresa' de um sorteio. Sorteios com números raros ou combinações incomuns terão um conteúdo de informação mais alto.\n")
        f.write("- **Complexidade_Lempel_Ziv_Paridade**: Mede a complexidade de novos padrões na sequência de paridade dos sorteios. Um valor alto indica maior aleatoriedade e menos repetições na sequência par/ímpar.\n")

    logging.info(f"📄 Relatório de análise estrutural do grid 4 (teoria do caos e informação) salvo: {relatorio_txt_path}")
    logging.info("✅ Geração de relatórios de caos e informação concluída.")


# --- Funções de Machine_Learning_analise_estrutural_grid5.py ---

def pre_calculate_historical_profiles(df_historico):
    """
    Pré-calcula perfis históricos de frequência de números e padrões de co-ocorrência.
    Isso é usado para a Ressonância Morfogenética.
    """
    logging.info("⚙️ Pré-calculando perfis históricos para ressonância morfogenética...")
    
    # Frequência de cada número
    all_drawn_numbers = []
    for result_list in df_historico['Resultado'].dropna():
        all_drawn_numbers.extend(result_list)
    number_frequencies = Counter(all_drawn_numbers)
    total_numbers_drawn = len(all_drawn_numbers)
    
    normalized_frequencies = {num: count / total_numbers_drawn for num, count in number_frequencies.items()}
    for i in range(1, TOTAL_NUMBERS + 1):
        if i not in normalized_frequencies:
            normalized_frequencies[i] = 0.0

    # Matriz de co-ocorrência de pares
    co_occurrence_matrix = np.zeros((TOTAL_NUMBERS + 1, TOTAL_NUMBERS + 1), dtype=int)
    for result_list in df_historico['Resultado'].dropna():
        for num1, num2 in combinations(sorted(result_list), 2):
            co_occurrence_matrix[num1][num2] += 1
            co_occurrence_matrix[num2][num1] += 1 # Simétrico

    logging.info("✅ Pré-cálculos de perfis históricos concluídos.")
    return {
        'normalized_frequencies': normalized_frequencies,
        'co_occurrence_matrix': co_occurrence_matrix
    }

def analisar_synchronicity_score(df):
    """
    Calcula um 'Score de Sincronicidade Numérica'.
    Mede a ocorrência de números que, embora não relacionados por padrões óbvios,
    aparecem juntos com uma frequência maior do que o esperado aleatoriamente.
    Pode ser baseado na repetição de números de sorteios anteriores recentes.
    """
    logging.info("⚙️ Analisando Sincronicidade Numérica...")
    df_result = df.copy()
    synchronicity_scores = []

    if df_result.empty:
        logging.warning("⚠️ DataFrame vazio recebido em analisar_synchronicity_score. Retornando DataFrame com coluna NaN.")
        # Retorna o DataFrame com a coluna adicionada, mas preenchida com NaN, se estiver vazio
        return df_result.assign(Score_Sincronicidade_Numerica=np.nan) 

    # Para simplificar, vamos definir sincronicidade como a quantidade de números
    # que se repetem do sorteio imediatamente anterior.
    # Isso pode ser expandido para incluir repetições de N sorteios anteriores.
    
    for i in range(len(df_result)):
        if i == 0: # Para o primeiro sorteio, não há sorteio anterior para comparar
            synchronicity_scores.append(0)
            continue

        # Pega os resultados do sorteio atual e do sorteio anterior usando .iloc
        # Isso garante o acesso posicional, independentemente do rótulo do índice.
        current_draw = set(df_result.iloc[i]['Resultado'])
        previous_draw = set(df_result.iloc[i-1]['Resultado'])
        
        # Números que se repetem do sorteio anterior
        common_numbers = len(current_draw.intersection(previous_draw))
        synchronicity_scores.append(common_numbers)

    df_result['Score_Sincronicidade_Numerica'] = synchronicity_scores
    logging.info("✅ Análise de Sincronicidade Numérica concluída.")
    return df_result


def analisar_morphic_resonance_index(df, historical_profile):
    """
    Calcula um 'Índice de Ressonância Morfogenética'.
    Mede o quão "alinhado" um sorteio está com os padrões históricos de frequência
    e co-ocorrência. Um sorteio com alta ressonância morfogenética é aquele
    cujos números e pares são muito comuns historicamente.
    """
    logging.info("⚙️ Analisando Ressonância Morfogenética...")
    df_result = df.copy()
    morphic_resonance_indices = []

    normalized_frequencies = historical_profile['normalized_frequencies']
    co_occurrence_matrix = historical_profile['co_occurrence_matrix']

    for _, row_data in df_result.iterrows():
        current_draw = sorted(list(row_data['Resultado']))
        resonance_index = 0.0
        
        # Soma das frequências dos números individuais
        for num in current_draw:
            resonance_index += normalized_frequencies.get(num, 0.0)

        # Soma das co-ocorrências dos pares
        if len(current_draw) >= 2:
            for num1, num2 in combinations(current_draw, 2):
                resonance_index += co_occurrence_matrix[num1][num2] # Usamos a contagem bruta aqui, ou normalizada se preferir
        
        morphic_resonance_indices.append(resonance_index)

    df_result['Indice_Ressonancia_Morfogenetica'] = morphic_resonance_indices
    logging.info("✅ Análise de Ressonância Morfogenética concluída.")
    return df_result

def analisar_cosmic_asymmetry_index(df):
    """
    Calcula um 'Índice de Assimetria Cósmica'.
    Mede o desequilíbrio entre números pares/ímpares, primos/não-primos, etc.,
    em um sorteio, comparado a uma distribuição esperada.
    """
    logging.info("⚙️ Analisando Assimetria Cósmica...")
    df_result = df.copy()
    asymmetry_indices = []

    PRIMES_UP_TO_60 = {2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59}

    for _, row_data in df_result.iterrows():
        current_draw = list(row_data['Resultado'])
        
        if not current_draw:
            asymmetry_indices.append(np.nan)
            continue

        # Assimetria Par/Ímpar
        num_pares = sum(1 for num in current_draw if num % 2 == 0)
        num_impares = len(current_draw) - num_pares
        asymmetry_parity = abs(num_pares - num_impares) / len(current_draw)

        # Assimetria Primo/Não-Primo
        num_primos = sum(1 for num in current_draw if num in PRIMES_UP_TO_60)
        num_nao_primos = len(current_draw) - num_primos
        asymmetry_prime = abs(num_primos - num_nao_primos) / len(current_draw)
        
        # Combina as assimetrias (ex: soma ou média)
        total_asymmetry = asymmetry_parity + asymmetry_prime # Ou np.mean([asymmetry_parity, asymmetry_prime])
        asymmetry_indices.append(total_asymmetry)

    df_result['Indice_Assimetria_Cosmica'] = asymmetry_indices
    logging.info("✅ Análise de Assimetria Cósmica concluída.")
    return df_result

def analisar_standing_wave_pattern_score(df):
    """
    Calcula um 'Padrão de Ondas Estacionárias'.
    Mede a repetição de padrões de distância entre números em sorteios consecutivos.
    Se a sequência de distâncias se repete, sugere uma "onda estacionária".
    """
    logging.info("⚙️ Analisando Padrão de Ondas Estacionárias...")
    df_result = df.copy()
    standing_wave_scores = []

    # Para simplificar, vamos analisar a sequência de diferenças entre números consecutivos
    # e ver o quão frequentemente essa sequência se repete nos últimos N sorteios.
    
    # Função auxiliar para obter a sequência de diferenças de um sorteio
    def get_diff_sequence(draw_numbers):
        if len(draw_numbers) < 2:
            return []
        sorted_draw = sorted(draw_numbers)
        return tuple(sorted_draw[i] - sorted_draw[i-1] for i in range(1, len(sorted_draw)))

    # Histórico de sequências de diferenças
    diff_sequences_history = [get_diff_sequence(row['Resultado']) for _, row in df_result.iterrows()]

    # Janela para buscar repetições (ex: nos últimos 10 sorteios)
    window_for_patterns = 10 

    for i in range(len(df_result)):
        current_diff_sequence = diff_sequences_history[i]
        if not current_diff_sequence:
            standing_wave_scores.append(np.nan)
            continue
        
        # Contar quantas vezes o padrão atual se repetiu na janela anterior
        start_idx = max(0, i - window_for_patterns)
        count_repetitions = 0
        for j in range(start_idx, i):
            if diff_sequences_history[j] == current_diff_sequence:
                count_repetitions += 1
        
        # O score é a proporção de repetições na janela
        score = count_repetitions / window_for_patterns if window_for_patterns > 0 else 0.0
        standing_wave_scores.append(score)

    df_result['Score_Ondas_Estacionarias'] = standing_wave_scores
    logging.info("✅ Análise de Padrão de Ondas Estacionárias concluída.")
    return df_result


def gerar_relatorios_grid5(df_com_features, output_dir):
    """
    Gera relatórios textuais e visuais das novas features cósmicas e metafísicas (grid5).
    """
    logging.info("⚙️ Gerando relatórios de análise estrutural do grid 5 (cósmica)...")

    if df_com_features.empty:
        logging.warning("⚠️ DataFrame vazio para gerar relatórios estruturais do grid 5.")
        return

    # Gráfico de evolução do Score de Sincronicidade Numérica
    if 'Score_Sincronicidade_Numerica' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Score_Sincronicidade_Numerica', marker='o', markersize=4, linewidth=1, color='darkblue')
        plt.title('Evolução do Score de Sincronicidade Numérica por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Score de Sincronicidade Numérica')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_sincronicidade = os.path.join(output_dir, "evolucao_sincronicidade_numerica.png")
        plt.savefig(caminho_grafico_sincronicidade)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do score de sincronicidade numérica salvo: {caminho_grafico_sincronicidade}")

    # Gráfico de evolução do Índice de Ressonância Morfogenética
    if 'Indice_Ressonancia_Morfogenetica' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Indice_Ressonancia_Morfogenetica', marker='o', markersize=4, linewidth=1, color='darkgreen')
        plt.title('Evolução do Índice de Ressonância Morfogenética por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Índice de Ressonância Morfogenética')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_morfogenetica = os.path.join(output_dir, "evolucao_ressonancia_morfogenetica.png")
        plt.savefig(caminho_grafico_morfogenetica)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do índice de ressonância morfogenética salvo: {caminho_grafico_morfogenetica}")

    # Gráfico de evolução do Índice de Assimetria Cósmica
    if 'Indice_Assimetria_Cosmica' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Indice_Assimetria_Cosmica', marker='o', markersize=4, linewidth=1, color='darkred')
        plt.title('Evolução do Índice de Assimetria Cósmica por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Índice de Assimetria Cósmica')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_assimetria = os.path.join(output_dir, "evolucao_assimetria_cosmica.png")
        plt.savefig(caminho_grafico_assimetria)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do índice de assimetria cósmica salvo: {caminho_grafico_assimetria}")

    # Gráfico de evolução do Score de Padrão de Ondas Estacionárias
    if 'Score_Ondas_Estacionarias' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Score_Ondas_Estacionarias', marker='o', markersize=4, linewidth=1, color='darkorange')
        plt.title('Evolução do Score de Padrão de Ondas Estacionárias por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Score de Ondas Estacionárias')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_ondas_estacionarias = os.path.join(output_dir, "evolucao_ondas_estacionarias.png")
        plt.savefig(caminho_grafico_ondas_estacionarias)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do score de padrão de ondas estacionárias salvo: {caminho_grafico_ondas_estacionarias}")

    # Relatório textual
    relatorio_txt_path = os.path.join(output_dir, "relatorio_analise_estrutural_grid5.txt")
    with open(relatorio_txt_path, "w", encoding="utf-8") as f:
        f.write("--- Relatório de Análise Estrutural da Matriz da Mega-Sena (Cósmica e Metafísica) ---\n\n")
        f.write(f"Data de Geração: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        f.write("Sumário das Novas Features Cósmicas e Metafísicas:\n")
        features_sumario = [
            'Score_Sincronicidade_Numerica',
            'Indice_Ressonancia_Morfogenetica',
            'Indice_Assimetria_Cosmica',
            'Score_Ondas_Estacionarias'
        ]
        features_sumario_exist = [f for f in features_sumario if f in df_com_features.columns]
        if features_sumario_exist:
            f.write(df_com_features[features_sumario_exist].describe().to_string() + "\n\n")
        else:
            f.write("Nenhuma feature cósmica e metafísica disponível para sumário.\n\n")

        f.write("Interpretação das Métricas:\n")
        f.write("- **Score_Sincronicidade_Numerica**: Mede a repetição de números de sorteios anteriores. Um score alto sugere uma 'sincronicidade' ou persistência de números.\n")
        f.write("- **Indice_Ressonancia_Morfogenetica**: Indica o quão 'alinhado' um sorteio está com os padrões históricos de frequência e co-ocorrência. Um índice alto sugere um sorteio 'comum' ou 'ressonante'.\n")
        f.write("- **Indice_Assimetria_Cosmica**: Quantifica o desequilíbrio em relação a distribuições esperadas (ex: par/ímpar, primo/não-primo). Um índice alto indica maior assimetria.\n")
        f.write("- **Score_Ondas_Estacionarias**: Mede a repetição de padrões de distância entre números em sorteios consecutivos. Um score alto indica que a 'estrutura' do sorteio se repete, como uma onda estacionária.\n")

    logging.info(f"📄 Relatório de análise estrutural do grid 5 (cósmica) salvo: {relatorio_txt_path}")
    logging.info("✅ Geração de relatórios de caos avançado concluída.")


# --- Funções de Machine_Learning_analise_estrutural_grid6.py ---

def pre_calculate_historical_stats(df_historico):
    """
    Pré-calcula estatísticas históricas para uso nas novas features.
    """
    logging.info("⚙️ Pré-calculando estatísticas históricas para análises metafísicas...")
    
    # Média e desvio padrão da Soma_Total
    mean_soma_total = df_historico['Soma_Total'].mean()
    std_soma_total = df_historico['Soma_Total'].std()

    # Média e desvio padrão das distâncias euclidianas (se já calculadas)
    mean_euclidean_dist = df_historico['Media_Distancia_Euclidiana_Grid'].mean() if 'Media_Distancia_Euclidiana_Grid' in df_historico.columns else np.nan
    std_euclidean_dist = df_historico['Media_Distancia_Euclidiana_Grid'].std() if 'Media_Distancia_Euclidiana_Grid' in df_historico.columns else np.nan

    # Frequência de cada número
    all_drawn_numbers = []
    for result_list in df_historico['Resultado'].dropna():
        all_drawn_numbers.extend(result_list)
    number_frequencies = Counter(all_drawn_numbers)
    total_numbers_drawn = len(all_drawn_numbers)
    normalized_frequencies = {num: count / total_numbers_drawn for num, count in number_frequencies.items()}
    for i in range(1, TOTAL_NUMBERS + 1):
        if i not in normalized_frequencies:
            normalized_frequencies[i] = 0.0

    logging.info("✅ Pré-cálculos de estatísticas históricas concluídos.")
    return {
        'mean_soma_total': mean_soma_total,
        'std_soma_total': std_soma_total,
        'mean_euclidean_dist': mean_euclidean_dist,
        'std_euclidean_dist': std_euclidean_dist,
        'normalized_frequencies': normalized_frequencies
    }

def analisar_fractal_dimension_score(df):
    """
    Calcula um 'Score de Dimensão Fractal'.
    Mede o quão "preenchido" o espaço da matriz está pelos números sorteados.
    Pode ser aproximado pela relação entre o número de células ocupadas e a área total,
    ou pela complexidade dos padrões formados.
    """
    logging.info("⚙️ Analisando Score de Dimensão Fractal...")
    df_result = df.copy()
    fractal_dimension_scores = []

    for _, row_data in df_result.iterrows():
        current_draw = set(row_data['Resultado'])
        
        # Simplificação: Box-counting dimension proxy
        # Divide o grid em caixas e conta quantas contêm um número.
        # Para um sorteio de 6 números em um grid de 60, a dimensão fractal será baixa.
        # Uma métrica mais robusta seria a proporção de células ocupadas.
        
        occupied_cells = len(current_draw)
        total_cells = MATRIX_ROWS * MATRIX_COLS # 60
        
        if total_cells > 0:
            score = occupied_cells / total_cells
        else:
            score = np.nan
        
        fractal_dimension_scores.append(score)

    df_result['Score_Dimensao_Fractal'] = fractal_dimension_scores
    logging.info("✅ Análise de Score de Dimensão Fractal concluída.")
    return df_result

def analisar_quantum_fluctuation_index(df, historical_stats):
    """
    Calcula um 'Índice de Flutuação Quântica'.
    Mede o desvio de um sorteio em relação às médias históricas (frequência, soma, etc.),
    indicando o quão "incomum" ou "flutuante" ele é.
    """
    logging.info("⚙️ Analisando Índice de Flutuação Quântica...")
    df_result = df.copy()
    fluctuation_indices = []

    mean_soma_total = historical_stats['mean_soma_total']
    std_soma_total = historical_stats['std_soma_total']

    for _, row_data in df_result.iterrows():
        current_soma_total = row_data['Soma_Total'] if 'Soma_Total' in row_data else np.nan
        
        if pd.isna(current_soma_total) or pd.isna(mean_soma_total) or pd.isna(std_soma_total) or std_soma_total == 0:
            fluctuation_indices.append(np.nan)
            continue
        
        # Z-score da Soma_Total como proxy de flutuação
        z_score_soma_total = (current_soma_total - mean_soma_total) / std_soma_total
        fluctuation_indices.append(abs(z_score_soma_total)) # Magnitude da flutuação

    df_result['Indice_Flutuacao_Quantica'] = fluctuation_indices
    logging.info("✅ Análise de Índice de Flutuação Quântica concluída.")
    return df_result

def analisar_cosmic_alignment_score(df):
    """
    Calcula um 'Score de Alinhamento Cósmico'.
    Mede a presença de números que são considerados "especiais" ou "alinhados"
    com base em propriedades numerológicas ou astrológicas (ex: números do zodíaco, números de sorte).
    """
    logging.info("⚙️ Analisando Score de Alinhamento Cósmico...")
    df_result = df.copy()
    alignment_scores = []

    # Exemplo: Números "cósmicos" (pode ser ajustado)
    # Estes são apenas exemplos, a definição real dependeria de pesquisa numerológica/astrológica
    COSMIC_NUMBERS = {1, 7, 9, 11, 22, 33, 44, 55} # Números mestres, etc.

    for _, row_data in df_result.iterrows():
        current_draw = set(row_data['Resultado'])
        
        score = sum(1 for num in current_draw if num in COSMIC_NUMBERS)
        alignment_scores.append(score)

    df_result['Score_Alinhamento_Cosmico'] = alignment_scores
    logging.info("✅ Análise de Score de Alinhamento Cósmico concluída.")
    return df_result

def analisar_temporal_echo_score(df, historical_stats):
    """
    Calcula um 'Score de Eco Temporal'.
    Mede a recorrência de padrões ou números de sorteios muito antigos,
    sugerindo que o "passado ecoa no presente".
    """
    logging.info("⚙️ Analisando Score de Eco Temporal...")
    df_result = df.copy()
    temporal_echo_scores = []

    # Para simplificar, vamos verificar se algum número do sorteio atual
    # apareceu em um sorteio muito antigo (ex: nos primeiros 100 sorteios)
    # e comparar com a frequência geral.

    # Pega os primeiros 100 sorteios como referência do "passado distante"
    ancient_history_df = df.head(100)
    ancient_numbers = Counter([num for sublist in ancient_history_df['Resultado'].dropna() for num in sublist])
    total_ancient_numbers = sum(ancient_numbers.values())
    
    # Frequências normalizadas dos números na "história antiga"
    ancient_normalized_frequencies = {num: count / total_ancient_numbers for num, count in ancient_numbers.items()} if total_ancient_numbers > 0 else {}

    # Frequências normalizadas gerais (do histórico completo)
    general_normalized_frequencies = historical_stats['normalized_frequencies']

    for _, row_data in df_result.iterrows():
        current_draw = set(row_data['Resultado'])
        echo_score = 0.0
        
        for num in current_draw:
            prob_ancient = ancient_normalized_frequencies.get(num, 0.0)
            prob_general = general_normalized_frequencies.get(num, 0.0)
            
            # Se um número é significativamente mais frequente na história antiga do que no geral
            # e aparece no sorteio atual, ele contribui para o eco temporal.
            if prob_general > 0 and prob_ancient / prob_general > 1.5: # Exemplo: 50% mais frequente no passado
                echo_score += 1 # Conta como um "eco"

        temporal_echo_scores.append(echo_score)

    df_result['Score_Eco_Temporal'] = temporal_echo_scores
    logging.info("✅ Análise de Score de Eco Temporal concluída.")
    return df_result


def gerar_relatorios_grid6(df_com_features, output_dir):
    """
    Gera relatórios textuais e visuais das novas features metafísicas e cósmicas (grid6).
    """
    logging.info("⚙️ Gerando relatórios de análise estrutural do grid 6 (metafísica)...")

    if df_com_features.empty:
        logging.warning("⚠️ DataFrame vazio para gerar relatórios estruturais do grid 6.")
        return

    # Gráfico de evolução do Score de Dimensão Fractal
    if 'Score_Dimensao_Fractal' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Score_Dimensao_Fractal', marker='o', markersize=4, linewidth=1, color='teal')
        plt.title('Evolução do Score de Dimensão Fractal por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Score de Dimensão Fractal')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_dimensao_fractal = os.path.join(output_dir, "evolucao_dimensao_fractal.png")
        plt.savefig(caminho_grafico_dimensao_fractal)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do score de dimensão fractal salvo: {caminho_grafico_dimensao_fractal}")

    # Gráfico de evolução do Índice de Flutuação Quântica
    if 'Indice_Flutuacao_Quantica' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Indice_Flutuacao_Quantica', marker='o', markersize=4, linewidth=1, color='olive')
        plt.title('Evolução do Índice de Flutuação Quântica por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Índice de Flutuação Quântica')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_flutuacao_quantica = os.path.join(output_dir, "evolucao_flutuacao_quantica.png")
        plt.savefig(caminho_grafico_flutuacao_quantica)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do índice de flutuação quântica salvo: {caminho_grafico_flutuacao_quantica}")

    # Gráfico de evolução do Score de Alinhamento Cósmico
    if 'Score_Alinhamento_Cosmico' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Score_Alinhamento_Cosmico', marker='o', markersize=4, linewidth=1, color='darkgoldenrod')
        plt.title('Evolução do Score de Alinhamento Cósmico por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Score de Alinhamento Cósmico')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_alinhamento_cosmico = os.path.join(output_dir, "evolucao_alinhamento_cosmico.png")
        plt.savefig(caminho_grafico_alinhamento_cosmico)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do score de alinhamento cósmico salvo: {caminho_grafico_alinhamento_cosmico}")

    # Gráfico de evolução do Score de Eco Temporal
    if 'Score_Eco_Temporal' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Score_Eco_Temporal', marker='o', markersize=4, linewidth=1, color='darkmagenta')
        plt.title('Evolução do Score de Eco Temporal por Concurso')
        plt.xlabel('Concurso')
        plt.ylabel('Score de Eco Temporal')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_eco_temporal = os.path.join(output_dir, "evolucao_eco_temporal.png")
        plt.savefig(caminho_grafico_eco_temporal)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do score de eco temporal salvo: {caminho_grafico_eco_temporal}")

    # Relatório textual
    relatorio_txt_path = os.path.join(output_dir, "relatorio_analise_estrutural_grid6.txt")
    with open(relatorio_txt_path, "w", encoding="utf-8") as f:
        f.write("--- Relatório de Análise Estrutural da Matriz da Mega-Sena (Metafísica e Cósmica) ---\n\n")
        f.write(f"Data de Geração: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        f.write("Sumário das Novas Features Metafísicas e Cósmicas:\n")
        features_sumario = [
            'Score_Dimensao_Fractal',
            'Indice_Flutuacao_Quantica',
            'Score_Alinhamento_Cosmico',
            'Score_Eco_Temporal'
        ]
        features_sumario_exist = [f for f in features_sumario if f in df_com_features.columns]
        if features_sumario_exist:
            f.write(df_com_features[features_sumario_exist].describe().to_string() + "\n\n")
        else:
            f.write("Nenhuma feature metafísica e cósmica disponível para sumário.\n\n")

        f.write("Interpretação das Métricas:\n")
        f.write("- **Score_Dimensao_Fractal**: Mede o quão 'preenchido' o espaço da matriz está pelos números sorteados. Um score alto sugere uma distribuição mais densa.\n")
        f.write("- **Indice_Flutuacao_Quantica**: Quantifica o desvio de um sorteio em relação às médias históricas, indicando o quão 'incomum' ou 'flutuante' ele é em termos de características principais.\n")
        f.write("- **Score_Alinhamento_Cosmico**: Mede a presença de números considerados 'especiais' ou 'alinhados' com base em numerologia ou astrologia. Um score alto indica maior alinhamento.\n")
        f.write("- **Score_Eco_Temporal**: Indica a recorrência de padrões ou números de sorteios muito antigos. Um score alto sugere que o 'passado ecoa no presente' nos sorteios.\n")

    logging.info(f"📄 Relatório de análise estrutural do grid 6 (metafísica) salvo: {relatorio_txt_path}")
    logging.info("✅ Geração de relatórios de caos avançado concluída.")


# --- Funções de Machine_Learning_analise_estrutural_grid7.py ---


# [BUG-3 FIX v2] helper para gerar nome do dia da semana em pt_BR sem depender de locale
_DIAS_PT = {0: "Segunda-feira", 1: "Terça-feira", 2: "Quarta-feira",
            3: "Quinta-feira", 4: "Sexta-feira", 5: "Sábado", 6: "Domingo"}

def _day_name_pt(data):
    """Retorna o nome do dia da semana em portugues sem depender da locale do SO.
    Aceita Timestamp, datetime ou Series de datetimes."""
    import pandas as _pd
    if hasattr(data, "dt"):
        return data.dt.weekday.map(_DIAS_PT)
    if data is None or (hasattr(_pd, "isna") and _pd.isna(data)):
        return None
    try:
        return _DIAS_PT.get(int(data.weekday()), "")
    except Exception:
        return ""

def pre_calculate_day_of_week_stats(df_historico):
    """
    Pré-calcula estatísticas (média da Soma_Total, etc.) por dia da semana.
    """
    logging.info("⚙️ Pré-calculando estatísticas por dia da semana...")
    
    # Certifica-se que 'Data' é datetime e 'Soma_Total' existe
    if 'Data' not in df_historico.columns:
        logging.error("❌ Coluna 'Data' não encontrada para pré-cálculo por dia da semana.")
        return {}
    if not pd.api.types.is_datetime64_any_dtype(df_historico['Data']):
        df_historico['Data'] = pd.to_datetime(df_historico['Data'], errors='coerce')
    df_historico.dropna(subset=['Data'], inplace=True)

    if 'Soma_Total' not in df_historico.columns:
        df_historico['Soma_Total'] = df_historico['Resultado'].apply(lambda x: sum(x) if isinstance(x, list) else np.nan)
        
    df_temp = df_historico.copy()
    df_temp['Dia_Semana'] = _day_name_pt(df_temp['Data'])  # [BUG-3 FIX v2] # Nome do dia da semana em português

    # Calcula a média da Soma_Total por dia da semana
    day_stats = df_temp.groupby('Dia_Semana')['Soma_Total'].agg(['mean', 'std']).to_dict(orient='index')
    
    logging.info("✅ Pré-cálculos de estatísticas por dia da semana concluídos.")
    return day_stats

def aplicar_features_dia_semana(df, day_stats):
    """
    Aplica features baseadas nos padrões por dia da semana.
    - Desvio_Soma_Dia_Semana: Desvio da Soma_Total em relação à média do dia.
    """
    logging.info("⚙️ Aplicando features baseadas nos padrões por dia da semana...")
    df_result = df.copy()

    if 'Data' not in df_result.columns:
        logging.error("❌ Coluna 'Data' não encontrada para aplicar features de dia da semana.")
        return df_result
    if not pd.api.types.is_datetime64_any_dtype(df_result['Data']):
        df_result['Data'] = pd.to_datetime(df_result['Data'], errors='coerce')
    df_result.dropna(subset=['Data'], inplace=True)

    if 'Soma_Total' not in df_result.columns:
        df_result['Soma_Total'] = df_result['Resultado'].apply(lambda x: sum(x) if isinstance(x, list) else np.nan)

    desvio_soma_dia_semana = []

    for _, row_data in df_result.iterrows():
        current_date = row_data['Data']
        current_soma = row_data['Soma_Total']

        if pd.isna(current_date) or pd.isna(current_soma):
            desvio_soma_dia_semana.append(np.nan)
            continue
        
        day_name = _day_name_pt(current_date)  # [BUG-3 FIX v2]
        
        if day_name in day_stats and 'mean' in day_stats[day_name]:
            mean_soma_for_day = day_stats[day_name]['mean']
            desvio = abs(current_soma - mean_soma_for_day)
            desvio_soma_dia_semana.append(desvio)
        else:
            desvio_soma_dia_semana.append(np.nan) # Não há estatísticas para este dia da semana

    df_result['Desvio_Soma_Dia_Semana'] = desvio_soma_dia_semana
    logging.info("✅ Features baseadas nos padrões por dia da semana aplicadas.")
    return df_result

def gerar_relatorios_grid7(df_com_features, day_stats, output_dir):
    """
    Gera relatórios textuais e visuais das novas features por dia da semana (grid7).
    """
    logging.info("⚙️ Gerando relatórios de análise estrutural do grid 7 (dia da semana)...")

    if df_com_features.empty:
        logging.warning("⚠️ DataFrame vazio para gerar relatórios estruturais do grid 7.")
        return

    # Gráfico de evolução do Desvio da Soma Total por Dia da Semana
    if 'Desvio_Soma_Dia_Semana' in df_com_features.columns:
        plt.figure(figsize=(15, 7))
        sns.lineplot(data=df_com_features, x='Concurso', y='Desvio_Soma_Dia_Semana', marker='o', markersize=4, linewidth=1, color='darkslateblue')
        plt.title('Evolução do Desvio da Soma Total por Dia da Semana')
        plt.xlabel('Concurso')
        plt.ylabel('Desvio da Soma Total (Dia da Semana)')
        plt.grid(True, linestyle='--', alpha=0.7)
        plt.tight_layout()
        caminho_grafico_desvio_dia_semana = os.path.join(output_dir, "evolucao_desvio_soma_dia_semana.png")
        plt.savefig(caminho_grafico_desvio_dia_semana)
        plt.close()
        logging.info(f"📈 Gráfico de evolução do desvio da soma total por dia da semana salvo: {caminho_grafico_desvio_dia_semana}")

    # Relatório textual
    relatorio_txt_path = os.path.join(output_dir, "relatorio_analise_estrutural_grid7.txt")
    with open(relatorio_txt_path, "w", encoding="utf-8") as f:
        f.write("--- Relatório de Análise Estrutural da Matriz da Mega-Sena (Padrões por Dia da Semana) ---\n\n")
        f.write(f"Data de Geração: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        f.write("Sumário das Novas Features por Dia da Semana:\n")
        features_sumario = [
            'Desvio_Soma_Dia_Semana'
        ]
        features_sumario_exist = [f for f in features_sumario if f in df_com_features.columns]
        if features_sumario_exist:
            f.write(df_com_features[features_sumario_exist].describe().to_string() + "\n\n")
        else:
            f.write("Nenhuma feature por dia da semana disponível para sumário.\n\n")

        f.write("Estatísticas Históricas por Dia da Semana (Média da Soma Total):\n")
        if day_stats:
            for day, stats in day_stats.items():
                f.write(f"- {day}: Média da Soma Total = {stats['mean']:.2f}, Desvio Padrão = {stats['std']:.2f}\n")
            f.write("\n")
        else:
            f.write("Estatísticas por dia da semana não disponíveis.\n\n")

        f.write("Interpretação das Métricas:\n")
        f.write("- **Desvio_Soma_Dia_Semana**: Desvio absoluto da Soma Total do sorteio atual em relação à média histórica daquele dia da semana. Valores altos indicam sorteios atípicos para o dia.\n")

    logging.info(f"📄 Relatório de análise estrutural do grid 7 (dia da semana) salvo: {relatorio_txt_path}")
    logging.info("✅ Geração de relatórios concluída.")


def main():
    logging.info("\n" + "="*70)
    logging.info("✨ Etapa: Análise Estrutural Consolidada da Matriz da Mega-Sena")
    logging.info("="*70 + "\n")

    # 1. Carregar Dados
    df = carregar_dados()
    if df is None or df.empty:
        logging.error("❌ Não foi possível carregar os dados. Encerrando a análise estrutural consolidada.")
        return

    # Criar uma cópia do DataFrame original para usar em pré-cálculos que não modificam df
    df_original_copy = df.copy()

    # Pré-calcular frequências e matriz de co-ocorrência uma vez para os módulos que precisam
    # Esta função agora retorna 3 valores
    normalized_frequencies, co_occurrence_matrix, normalized_co_occurrence_matrix = pre_calcular_frequencias_e_co_ocorrencias(df_original_copy)

    # Pré-calcular perfis históricos para ressonância morfogenética (Grid5)
    historical_profile = pre_calculate_historical_profiles(df_original_copy)

    # Pré-calcular estatísticas históricas para Grid6
    historical_stats = pre_calculate_historical_stats(df_original_copy)

    # Pré-calcular estatísticas por dia da semana para Grid7
    day_stats = pre_calculate_day_of_week_stats(df_original_copy)

    # --- Executar Análises do Machine_Learning_analise_estrutural_grid.py ---
    logging.info("\n--- Iniciando Análises Estruturais Básicas ---")
    df = analisar_pares_reflexivos(df)
    df = analisar_conectividade_grid(df)
    df = calculate_fibonacci_golden_ratio_features(df)
    df = calculate_euclidean_distance_features(df)
    df = calculate_rotational_symmetry_score(df)
    df = calculate_draw_complexity_features(df)
    gerar_relatorios_estruturais(df, PASTA_ESTRUTURAL_UNIFICADA)
    logging.info("--- Análises Estruturais Básicas Concluídas ---")

    # --- Executar Análises do Machine_Learning_analise_estrutural_grid_cao.py ---
    logging.info("\n--- Iniciando Análises de Caos (Básicas) ---")
    df = analisar_entropia_dist_linhas(df)
    df = analisar_golden_spiral_path(df)
    df = analisar_pi_phi_digit_presence(df)
    df = analisar_quadrant_concentration(df)
    gerar_relatorios_grid_cao(df, PASTA_ESTRUTURAL_UNIFICADA)
    logging.info("--- Análises de Caos (Básicas) Concluídas ---")

    # --- Executar Análises do Machine_Learning_analise_estrutural_grid2.py ---
    logging.info("\n--- Iniciando Análises de Caos (Avançadas) ---")
    # Passa a matriz de co-ocorrência completa para a função
    df = analisar_qtd_pares_repelidos(df, co_occurrence_matrix) 
    df = analisar_gradiente_espacial_medio(df)
    df = analisar_indice_agrupamento_fractal(df)
    df = analisar_num_transicoes_caoticas(df)
    df = analisar_energia_potencial_grid(df, normalized_frequencies)
    gerar_relatorios_grid2(df, PASTA_ESTRUTURAL_UNIFICADA)
    logging.info("--- Análises de Caos (Avançadas) Concluídas ---")

    # --- Executar Análises do Machine_Learning_analise_estrutural_grid3.py ---
    logging.info("\n--- Iniciando Análises de Caos e Misticismo ---")
    df = analisar_resonance_score_fibonacci(df, co_occurrence_matrix)
    df = analisar_gravitational_pull_score(df, normalized_frequencies)
    df = analisar_pattern_distortion_score(df)
    df = analisar_spectral_features(df)
    df = analisar_sacred_geometry_score(df)
    gerar_relatorios_grid3(df, PASTA_ESTRUTURAL_UNIFICADA)
    logging.info("--- Análises de Caos e Misticismo Concluídas ---")

    # --- Executar Análises do Machine_Learning_analise_estrutural_grid4.py ---
    logging.info("\n--- Iniciando Análises de Teoria do Caos e Informação (Grid4) ---")
    df = analisar_quantum_entanglement_score(df, co_occurrence_matrix)
    df = analisar_harmonic_deviation_score(df)
    df = analisar_lyapunov_proxy(df)
    df = analisar_information_content(df, normalized_frequencies, normalized_co_occurrence_matrix)
    df = analisar_lempel_ziv_complexity(df)
    gerar_relatorios_grid4(df, PASTA_ESTRUTURAL_UNIFICADA) # Aponta para a pasta unificada
    logging.info("--- Análises de Teoria do Caos e Informação (Grid4) Concluídas ---")

    # --- Executar Análises do Machine_Learning_analise_estrutural_grid5.py ---
    logging.info("\n--- Iniciando Análises Cósmicas e Metafísicas (Grid5) ---")
    df = analisar_synchronicity_score(df)
    df = analisar_morphic_resonance_index(df, historical_profile)
    df = analisar_cosmic_asymmetry_index(df)
    df = analisar_standing_wave_pattern_score(df)
    gerar_relatorios_grid5(df, PASTA_ESTRUTURAL_UNIFICADA) # Aponta para a pasta unificada
    logging.info("--- Análises Cósmicas e Metafísicas (Grid5) Concluídas ---")

    # --- Executar Análises do Machine_Learning_analise_estrutural_grid6.py ---
    logging.info("\n--- Iniciando Análises Metafísicas e Cósmicas (Grid6) ---")
    df = analisar_fractal_dimension_score(df)
    df = analisar_quantum_fluctuation_index(df, historical_stats)
    df = analisar_cosmic_alignment_score(df)
    df = analisar_temporal_echo_score(df, historical_stats)
    gerar_relatorios_grid6(df, PASTA_ESTRUTURAL_UNIFICADA) # Aponta para a pasta unificada
    logging.info("--- Análises Metafísicas e Cósmicas (Grid6) Concluídas ---")

    # --- Executar Análises do Machine_Learning_analise_estrutural_grid7.py ---
    logging.info("\n--- Iniciando Análises de Padrões por Dia da Semana (Grid7) ---")
    df = aplicar_features_dia_semana(df, day_stats)
    gerar_relatorios_grid7(df, day_stats, PASTA_ESTRUTURAL_UNIFICADA) # Aponta para a pasta unificada
    logging.info("--- Análises de Padrões por Dia da Semana (Grid7) Concluídas ---")


    # 2. Salvar o DataFrame final atualizado com TODAS as novas features
    logging.info(f"💾 Salvando DataFrame final com todas as features estruturais avançadas em: {ARQUIVO_DADOS_PROCESSADOS}")
    try:
        df.to_pickle(ARQUIVO_DADOS_PROCESSADOS)
        logging.info("✅ DataFrame final salvo com sucesso.")
    except Exception as e:
        logging.error(f"❌ Erro ao salvar o DataFrame final: {e}")

    logging.info("\n" + "="*70)
    logging.info("✅ Análise Estrutural Consolidada da Matriz da Mega-Sena CONCLUÍDA!")
    logging.info("="*70 + "\n")


if __name__ == "__main__":
    main()
