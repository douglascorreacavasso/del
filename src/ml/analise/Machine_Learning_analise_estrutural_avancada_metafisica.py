# Machine_Learning_analise_estrutural_avancada_metafisica.py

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
import math
from collections import Counter, defaultdict
from itertools import combinations
import datetime
import re # Para extrair números de strings
import locale # Importar para configurar o locale

# --- Configurações de Logging ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")

# --- Paths ---
ARQUIVO_DADOS_PROCESSADOS = os.path.join("dados_processados", "dados_final.pkl")
PASTA_RELATORIOS = "relatorios_analise"
PASTA_AVANCADA_METAFISICA = os.path.join(PASTA_RELATORIOS, "analise_estrutural_avancada_metafisica")
os.makedirs(PASTA_AVANCADA_METAFISICA, exist_ok=True)

# --- Constantes da Matriz Mega Sena (6 linhas x 10 colunas) ---
MATRIX_ROWS = 6
MATRIX_COLS = 10
TOTAL_NUMBERS = 60

# --- Conjuntos de Números Especiais (Exemplos, podem ser ajustados) ---
# Números de Fibonacci até 60
FIBONACCI_NUMBERS_SET = {1, 2, 3, 5, 8, 13, 21, 34, 55}
# Números Primos até 60
PRIMES_UP_TO_60 = {2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59}

# --- Funções Auxiliares ---

def get_matrix_coords(number):
    """Converte um número da Mega-Sena (1-60) para coordenadas de matriz (linha, coluna)."""
    if not 1 <= number <= 60:
        return None
    row = (number - 1) // MATRIX_COLS
    col = (number - 1) % MATRIX_COLS
    return (row, col)

def carregar_dados():
    """
    Carrega o DataFrame de dados processados.
    Esses dados devem conter as colunas de números (N1-N6) e as features calculadas
    como 'Soma_Total', 'Qtd_Pares', 'Qtd_Impares', 'Media', e outras 'ValorCalculado'.
    Garante que a coluna 'Concurso' ou 'Data' seja usada para ordenação.
    """
    if not os.path.exists(ARQUIVO_DADOS_PROCESSADOS):
        logging.error(f"❌ Arquivo de dados processados não encontrado: {ARQUIVO_DADOS_PROCESSADOS}")
        return None
    try:
        df = pd.read_pickle(ARQUIVO_DADOS_PROCESSADOS)
        df = _normalizar_dtypes_pos_pickle(df)
        logging.info(f"✔️ Dados processados carregados: {df.shape[0]} linhas, {df.shape[1]} colunas.")

        # Tenta ordenar por 'Concurso' primeiro, depois por 'Data'
        if 'Concurso' in df.columns:
            df['Concurso'] = pd.to_numeric(df['Concurso'], errors='coerce').fillna(0).astype(int)
            df.sort_values(by='Concurso', inplace=True)
            logging.info("✅ DataFrame ordenado por 'Concurso'.")
        elif 'Data' in df.columns:
            df['Data'] = pd.to_datetime(df['Data'], errors='coerce')
            df.dropna(subset=['Data'], inplace=True) # Remove linhas com data inválida
            df.sort_values(by='Data', inplace=True)
            logging.info("✅ DataFrame ordenado por 'Data'.")
        else:
            logging.warning("⚠️ Coluna 'Concurso' ou 'Data' não encontrada para ordenação temporal. A ordem pode não ser cronológica.")
            # Se nenhuma das colunas existir, reindexa para garantir um índice numérico sequencial para uso como proxy
            df = df.reset_index(drop=True)


        # Garante que a coluna 'Resultado' seja uma lista de inteiros
        if 'Resultado' in df.columns:
            # Tenta converter strings como "[1, 2, 3]" para listas de int
            def parse_resultado(res_str):
                if isinstance(res_str, str):
                    try:
                        # Usa regex para encontrar todos os números e converter para int
                        return [int(n) for n in re.findall(r'\d+', res_str)]
                    except ValueError:
                        return []
                elif isinstance(res_str, list):
                    return [int(n) for n in res_str if pd.notna(n)] # Garante que são ints
                return [] # Retorna lista vazia para NaN ou outros tipos
            df['Resultado'] = df['Resultado'].apply(parse_resultado)
        else:
            logging.error("❌ Coluna 'Resultado' não encontrada no DataFrame. Algumas análises podem falhar.")
            return None # Retorna None se a coluna essencial 'Resultado' não estiver lá

        return df
    except Exception as e:
        logging.error(f"❌ Erro ao carregar ou processar dados: {e}")
        return None


def pre_calculate_day_of_week_stats_meta(df):
    """
    Pré-calcula estatísticas históricas por dia da semana para uso nas análises.
    Necessita da coluna 'Data' e 'Resultado' (lista de ints).
    """
    logging.info("⏳ Pré-calculando estatísticas por dia da semana para análises metafísicas...")
    
    # Inicializa um defaultdict para armazenar as estatísticas brutas por dia da semana
    # Inclui 'frequencias' como um Counter para armazenar as contagens de números
    day_stats_raw = defaultdict(lambda: {'somas': [], 'pares': [], 'impares': [], 'primos': [], 'frequencias': Counter()})

    if 'Data' not in df.columns or 'Resultado' not in df.columns:
        logging.error("❌ Colunas 'Data' ou 'Resultado' ausentes para pré-cálculo de estatísticas semanais.")
        return {}

    for index, row in df.iterrows():
        # Converte a data para o nome do dia da semana em português
        day_of_week = row['Data'].strftime('%A') # %A dá o nome completo do dia da semana (ex: 'Sunday', 'Monday')
        numbers = row['Resultado']

        if not numbers: continue # Pula se a lista de números estiver vazia

        day_stats_raw[day_of_week]['somas'].append(sum(numbers))
        day_stats_raw[day_of_week]['pares'].append(sum(1 for n in numbers if n % 2 == 0))
        day_stats_raw[day_of_week]['impares'].append(sum(1 for n in numbers if n % 2 != 0))
        day_stats_raw[day_of_week]['primos'].append(sum(1 for n in numbers if n in PRIMES_UP_TO_60))
        day_stats_raw[day_of_week]['frequencias'].update(numbers)

    # Processar as estatísticas brutas para calcular médias e top N números
    processed_stats = {}
    for day, stats_raw in day_stats_raw.items():
        total_draws = len(stats_raw['somas'])
        if total_draws == 0: continue # Pula dias sem sorteios

        processed_stats[day] = {
            'avg_soma': np.mean(stats_raw['somas']),
            'avg_pares': np.mean(stats_raw['pares']),
            'avg_impares': np.mean(stats_raw['impares']),
            'avg_primos': np.mean(stats_raw['primos']),
            'top_10_numbers': [num for num, count in stats_raw['frequencias'].most_common(10)],
            'total_draws': total_draws,
            'raw_frequencias': stats_raw['frequencias'] # <--- ESTA LINHA É CRUCIAL!
        }
    logging.info("✅ Estatísticas por dia da semana pré-calculadas.")
    return processed_stats


# --- 1. Simbolismo Numérico e Geometria Sagrada ---
def analisar_soma_digitos_total(df):
    """Calcula a soma dos dígitos de cada número sorteado e a soma total dos dígitos."""
    logging.info("⏳ Calculando Soma_Digitos_Total...")
    df['Soma_Digitos_Dezenas'] = df['Resultado'].apply(lambda nums: [sum(int(digit) for digit in str(n)) for n in nums])
    df['Soma_Digitos_Total'] = df['Soma_Digitos_Dezenas'].apply(sum)
    logging.info("✅ Soma_Digitos_Total calculada.")
    return df

def analisar_qtd_numeros_palindromicos(df):
    """Conta quantos números sorteados são palíndromos (ex: 11, 22, 33)."""
    logging.info("⏳ Contando Qtd_Numeros_Palindromicos...")
    def is_palindrome(n):
        s = str(n)
        return s == s[::-1]
    df['Qtd_Numeros_Palindromicos'] = df['Resultado'].apply(lambda nums: sum(1 for n in nums if is_palindrome(n)))
    logging.info("✅ Qtd_Numeros_Palindromicos calculada.")
    return df

def analisar_desvio_soma_fixa_37(df, target_sum=37):
    """
    Calcula o desvio absoluto da soma dos números em relação a uma 'soma fixa' (ex: 37,
    considerado um número místico/central).
    """
    logging.info(f"⏳ Calculando Desvio_Soma_Fixa_{target_sum}...")
    # Garante que 'Soma_Total' existe, caso contrário, calcula.
    if 'Soma_Total' not in df.columns:
        df['Soma_Total'] = df['Resultado'].apply(sum)
    df[f'Desvio_Soma_Fixa_{target_sum}'] = abs(df['Soma_Total'] - target_sum)
    logging.info(f"✅ Desvio_Soma_Fixa_{target_sum} calculado.")
    return df

# --- 2. Geometria da Matriz e Padrões Ocultos ---
def analisar_simetria_reflexiva_coluna_linha(df):
    """
    Analisa a simetria reflexiva dos números sorteados em relação ao centro da matriz (coluna 5.5 e linha 2.5).
    Retorna dois scores: um para simetria de coluna e outro para simetria de linha.
    """
    logging.info("⏳ Analisando Simetria_Reflexiva_Coluna / Linha...")
    def calculate_symmetry(numbers):
        col_coords = [get_matrix_coords(n)[1] for n in numbers if get_matrix_coords(n) is not None]
        row_coords = [get_matrix_coords(n)[0] for n in numbers if get_matrix_coords(n) is not None]

        if not col_coords or not row_coords:
            return 0, 0 # Retorna 0 se não houver números válidos

        # Coluna central é entre 4 e 5 (índices 0-9), então 4.5
        # Linha central é entre 2 e 3 (índices 0-5), então 2.5
        col_center = (MATRIX_COLS - 1) / 2.0
        row_center = (MATRIX_ROWS - 1) / 2.0

        col_symmetry_score = sum(abs(c - col_center) for c in col_coords)
        row_symmetry_score = sum(abs(r - row_center) for r in row_coords)

        # Normaliza o score para que valores mais próximos de 0 indiquem mais simetria
        # O desvio máximo para uma coluna é 4.5 (de 0 a 9)
        # O desvio máximo para uma linha é 2.5 (de 0 a 5)
        max_col_deviation = col_center * len(col_coords)
        max_row_deviation = row_center * len(row_coords)

        normalized_col_symmetry = 1 - (col_symmetry_score / max_col_deviation) if max_col_deviation > 0 else 0
        normalized_row_symmetry = 1 - (row_symmetry_score / max_row_deviation) if max_row_deviation > 0 else 0

        return normalized_col_symmetry, normalized_row_symmetry

    df[['Simetria_Reflexiva_Coluna', 'Simetria_Reflexiva_Linha']] = df['Resultado'].apply(lambda x: pd.Series(calculate_symmetry(x)))
    logging.info("✅ Simetria_Reflexiva_Coluna / Linha calculada.")
    return df

def analisar_centroide_posicional(df):
    """Calcula o centroide médio (x, y) dos números sorteados na matriz 6x10."""
    logging.info("⏳ Calculando Centroide_Posicional...")
    def calculate_centroid(numbers):
        coords = [get_matrix_coords(n) for n in numbers if get_matrix_coords(n) is not None]
        if not coords:
            return np.nan, np.nan
        
        avg_row = np.mean([c[0] for c in coords])
        avg_col = np.mean([c[1] for c in coords])
        return avg_row, avg_col

    df[['Centroide_Posicional_Row', 'Centroide_Posicional_Col']] = df['Resultado'].apply(lambda x: pd.Series(calculate_centroid(x)))
    logging.info("✅ Centroide_Posicional calculado.")
    return df

def analisar_rotacao_minima_para_repeticao(df, angle_degrees=180):
    """
    Avalia a 'simetria rotacional' dos números sorteados, verificando se o padrão
    se repete após uma rotação específica (e.g., 180 graus).
    Um proxy simples é verificar se há pares (x, 61-x) ou (x, 60-x+1) na matriz.
    """
    logging.info(f"⏳ Analisando Rotacao_Minima_Para_Repeticao ({angle_degrees} graus)...")
    def calculate_rotational_symmetry(numbers, total_numbers=60):
        if not numbers:
            return 0
        
        score = 0
        num_set = set(numbers)
        
        # Para 180 graus, um número 'n' seria simétrico ao número 'total_numbers + 1 - n'
        # Ex: 1 com 60, 2 com 59, etc.
        for n in numbers:
            symmetric_pair = total_numbers + 1 - n
            if symmetric_pair in num_set and symmetric_pair != n: # Não conta o próprio número se for centro
                score += 1
        
        # Normaliza pelo número de pares possíveis (6 dezenas, então 3 pares)
        # Ou, mais precisamente, pela quantidade de números sorteados.
        # Um score de 1 indica que todos os números têm um par simétrico.
        return score / len(numbers) if len(numbers) > 0 else 0

    df[f'Rotacao_Minima_Para_Repeticao_{angle_degrees}Graus'] = df['Resultado'].apply(lambda x: calculate_rotational_symmetry(x, TOTAL_NUMBERS))
    logging.info(f"✅ Rotacao_Minima_Para_Repeticao ({angle_degrees} graus) calculada.")
    return df

def analisar_simetria_mirror_diagonal(df):
    """
    Avalia a simetria dos números em relação às diagonais da matriz.
    Um proxy é verificar se números em posições espelhadas (ex: (0,0) e (5,9)) são sorteados juntos.
    """
    logging.info("⏳ Analisando Simetria_Mirror_Diagonal...")
    def calculate_diagonal_symmetry(numbers):
        if not numbers:
            return 0
        
        coords = [get_matrix_coords(n) for n in numbers if get_matrix_coords(n) is not None]
        if not coords:
            return 0
        
        coords_set = set(coords)
        symmetry_score = 0
        
        # Diagonais principais (top-left to bottom-right)
        # e anti-diagonais (top-right to bottom-left)
        
        # Exemplo simplificado: verificar se (row, col) tem (MATRIX_ROWS-1-row, MATRIX_COLS-1-col)
        # Ou seja, se (0,0) tem (5,9), (0,1) tem (5,8), etc.
        for r, c in coords:
            mirrored_r = MATRIX_ROWS - 1 - r
            mirrored_c = MATRIX_COLS - 1 - c
            if (mirrored_r, mirrored_c) in coords_set and (mirrored_r, mirrored_c) != (r, c):
                symmetry_score += 1
        
        return symmetry_score / 2 / 3 if symmetry_score > 0 else 0 # Divide por 2 porque cada par é contado duas vezes

    df['Simetria_Mirror_Diagonal'] = df['Resultado'].apply(calculate_diagonal_symmetry)
    logging.info("✅ Simetria_Mirror_Diagonal calculada.")
    return df

# --- 3. Padrões Místicos e Arquetípicos ---
def analisar_score_magic_square(df):
    """
    Calcula um 'score de quadrado mágico' para cada sorteio, baseado em se os números
    podem formar somas constantes em subconjuntos.
    Proxy: Soma dos números em grupos de 3 ou 4 que se aproximam de um 'número mágico' (ex: 15 para 1-9).
    Para Mega-Sena (1-60), um 'número mágico' não é direto. Podemos usar a soma média esperada.
    """
    logging.info("⏳ Calculando Score_Magic_Square...")
    def calculate_magic_score(numbers):
        if len(numbers) < 3: return 0 # Precisa de pelo menos 3 números para formar um grupo
        
        # A soma esperada para 6 números de 1 a 60 é (1+60)*6/2 = 183
        # A média é 30.5. Se 6 números, soma ideal é 183.
        # Podemos verificar a proximidade da soma total de subconjuntos com a média esperada.
        
        target_sum_per_subset = TOTAL_NUMBERS / 2 # Idealmente 30
        
        score = 0
        # Verifica trios
        for combo in combinations(numbers, 3):
            if abs(sum(combo) - target_sum_per_subset) < 5: # Tolerância de 5
                score += 1
        # Verifica quartetos
        for combo in combinations(numbers, 4):
            if abs(sum(combo) - target_sum_per_subset * (4/6)) < 5: # Ajusta a soma alvo para 4 números
                score += 1
        
        return score / (len(list(combinations(numbers, 3))) + len(list(combinations(numbers, 4)))) if (len(list(combinations(numbers, 3))) + len(list(combinations(numbers, 4)))) > 0 else 0

    df['Score_Magic_Square'] = df['Resultado'].apply(calculate_magic_score)
    logging.info("✅ Score_Magic_Square calculado.")
    return df

def analisar_score_arquetipo_yinyang(df):
    """
    Calcula um 'score Yin-Yang' baseado no equilíbrio entre números baixos/altos e pares/ímpares.
    Um equilíbrio perfeito seria 3 baixos/3 altos e 3 pares/3 ímpares.
    """
    logging.info("⏳ Calculando Score_Arquétipo_YinYang...")
    def calculate_yinyang_score(numbers):
        if not numbers: return 0
        
        low_numbers = [n for n in numbers if n <= TOTAL_NUMBERS / 2] # 1-30
        high_numbers = [n for n in numbers if n > TOTAL_NUMBERS / 2] # 31-60
        
        even_numbers = [n for n in numbers if n % 2 == 0]
        odd_numbers = [n for n in numbers if n % 2 != 0]
        
        # Desvio do ideal (3 baixos, 3 altos, 3 pares, 3 ímpares)
        deviation_low_high = abs(len(low_numbers) - 3) + abs(len(high_numbers) - 3)
        deviation_even_odd = abs(len(even_numbers) - 3) + abs(len(odd_numbers) - 3)
        
        # Quanto menor o desvio, maior o score Yin-Yang. Normaliza para 0-1.
        # Desvio máximo para 6 números: 6 (todos baixos ou todos altos)
        max_deviation = 6 
        
        score = (max_deviation - deviation_low_high) / max_deviation + \
                (max_deviation - deviation_even_odd) / max_deviation
        
        return score / 2 # Normaliza para que o score máximo seja 1

    df['Score_Arquétipo_YinYang'] = df['Resultado'].apply(calculate_yinyang_score)
    logging.info("✅ Score_Arquétipo_YinYang calculado.")
    return df

# --- 4. Fractalidade e Complexidade ---
def analisar_fractal_power_index(df):
    """
    Proxy para o 'Índice de Poder Fractal': mede a tendência de números sorteados
    em diferentes "escalas" (ex: dezenas 1-10, 11-20, etc.).
    Um sorteio fractal teria números distribuídos uniformemente por essas faixas.
    """
    logging.info("⏳ Calculando Fractal_Power_Index (proxy)...")
    def calculate_fractal_index(numbers, num_ranges=6): # 6 faixas de 10 números
        if not numbers: return 0
        
        range_counts = Counter()
        for n in numbers:
            if 1 <= n <= 60:
                range_idx = (n - 1) // 10
                range_counts[range_idx] += 1
        
        # Entropia da distribuição das faixas
        total_numbers = len(numbers)
        if total_numbers == 0: return 0
        
        probabilities = [count / total_numbers for count in range_counts.values()]
        entropy = -sum(p * math.log2(p) for p in probabilities if p > 0)
        
        # Normaliza a entropia pelo máximo possível para 6 números em 6 faixas
        # Max entropy for 6 items distributed in 6 bins is log2(6) if each bin has 1 item
        max_entropy = math.log2(min(total_numbers, num_ranges)) if min(total_numbers, num_ranges) > 0 else 0
        
        return entropy / max_entropy if max_entropy > 0 else 0 # Score mais alto = mais fractal/distribuído

    df['Fractal_Power_Index'] = df['Resultado'].apply(calculate_fractal_index)
    logging.info("✅ Fractal_Power_Index (proxy) calculado.")
    return df

def analisar_curva_simbolica_l_system(df):
    """
    Proxy para 'Curva Simbólica L-System': avalia a complexidade ou previsibilidade
    dos padrões de "movimento" dos números na matriz.
    Um sorteio com alta "curva L-System" teria saltos e conexões complexas.
    Proxy: Soma das distâncias euclidianas entre números adjacentes no sorteio.
    """
    logging.info("⏳ Analisando Curva_Simbolica_L-System (proxy)...")
    def calculate_l_system_score(numbers):
        if len(numbers) < 2: return 0
        
        sorted_numbers = sorted(numbers) # Analisa a sequência ordenada
        total_distance = 0
        
        for i in range(len(sorted_numbers) - 1):
            coord1 = get_matrix_coords(sorted_numbers[i])
            coord2 = get_matrix_coords(sorted_numbers[i+1])
            
            if coord1 is not None and coord2 is not None:
                dist = math.sqrt((coord1[0] - coord2[0])**2 + (coord1[1] - coord2[1])**2)
                total_distance += dist
        
        # Normaliza pela distância máxima possível (ex: 6 * diagonal máxima)
        max_possible_dist = (MATRIX_ROWS**2 + MATRIX_COLS**2)**0.5 * (len(numbers) - 1)
        return total_distance / max_possible_dist if max_possible_dist > 0 else 0

    df['Curva_Simbolica_L_System'] = df['Resultado'].apply(calculate_l_system_score)
    logging.info("✅ Curva_Simbolica_L-System (proxy) calculada.")
    return df

# --- 5. Padrões por Dia da Semana e Influências Cósmicas (Ajustado) ---
def analisar_padrao_terca_paridade(df, day_stats):
    """
    Avalia a aderência do sorteio de terça-feira a um padrão de paridade esperado
    para esse dia, baseado em dados históricos.
    """
    logging.info("⏳ Analisando Padrao_Terca_Paridade...")
    
    terca_stats = day_stats.get('Terça-feira') # Usar o nome do dia da semana em português
    
    if not terca_stats or terca_stats['total_draws'] < 10: # Mínimo de 10 sorteios para ser significativo
        logging.warning("⚠️ Dados para Terça-feira insuficientes para Padrao_Terca_Paridade.")
        df['Padrao_Terca_Paridade'] = np.nan
        return df

    avg_pares_terca = terca_stats['avg_pares']

    def calculate_terca_paridade_score(numbers):
        if not numbers: return np.nan
        current_pares = sum(1 for n in numbers if n % 2 == 0)
        # Score de proximidade: 1 - (desvio_absoluto / max_desvio_possivel)
        max_deviation = 6 # Max dezenas pares
        deviation = abs(current_pares - avg_pares_terca)
        return 1 - (deviation / max_deviation) if max_deviation > 0 else 0

    # Aplica a função apenas para sorteios de terça-feira
    df['Padrao_Terca_Paridade'] = df.apply(
        lambda row: calculate_terca_paridade_score(row['Resultado']) 
        if row['Data'].strftime('%A') == 'Terça-feira' else np.nan, axis=1
    )
    logging.info("✅ Padrao_Terca_Paridade calculada.")
    return df

def analisar_padrao_sabado_primos(df, day_stats):
    """
    Avalia a aderência do sorteio de sábado a um padrão de números primos esperado
    para esse dia, baseado em dados históricos.
    """
    logging.info("⏳ Analisando Padrao_Sabado_Primos...")
    
    sabado_stats = day_stats.get('Sábado') # Usar o nome do dia da semana em português
    
    if not sabado_stats or sabado_stats['total_draws'] < 10:
        logging.warning("⚠️ Dados para Sábado insuficientes para Padrao_Sabado_Primos.")
        df['Padrao_Sabado_Primos'] = np.nan
        return df

    avg_primos_sabado = sabado_stats['avg_primos']

    def calculate_sabado_primos_score(numbers):
        if not numbers: return np.nan
        current_primos = sum(1 for n in numbers if n in PRIMES_UP_TO_60)
        max_deviation = 6 # Max dezenas primos
        deviation = abs(current_primos - avg_primos_sabado)
        return 1 - (deviation / max_deviation) if max_deviation > 0 else 0

    # Aplica a função apenas para sorteios de sábado
    df['Padrao_Sabado_Primos'] = df.apply(
        lambda row: calculate_sabado_primos_score(row['Resultado']) 
        if row['Data'].strftime('%A') == 'Sábado' else np.nan, axis=1
    )
    logging.info("✅ Padrao_Sabado_Primos calculada.")
    return df

def analisar_padrao_dia_forte_numero_x(df, day_stats):
    """
    Identifica o 'número forte' para cada dia da semana (o mais frequente historicamente)
    e calcula a presença desses números no sorteio atual.
    """
    logging.info("⏳ Analisando Padrao_Dia_Forte_Numero_X...")
    
    df['Padrao_Dia_Forte_Numero_X'] = np.nan
    df['Numero_Forte_Dia'] = np.nan

    for i in range(len(df)): # Iterar por posição
        row_data = df.iloc[i] # Acessar a linha por posição
        day_of_week_pt = row_data['Data'].strftime('%A')
        
        day_stats_entry = day_stats.get(day_of_week_pt)

        if day_stats_entry and 'raw_frequencias' in day_stats_entry and day_stats_entry['raw_frequencias']:
            most_common_number = day_stats_entry['raw_frequencias'].most_common(1)[0][0]
            df.iloc[i, df.columns.get_loc('Numero_Forte_Dia')] = most_common_number
            
            if most_common_number in row_data['Resultado']:
                df.iloc[i, df.columns.get_loc('Padrao_Dia_Forte_Numero_X')] = 1
            else:
                df.iloc[i, df.columns.get_loc('Padrao_Dia_Forte_Numero_X')] = 0
        else:
            logging.warning(f"⚠️ Dados para o dia {day_of_week_pt} insuficientes ou chave 'raw_frequencias' não encontrada para Padrao_Dia_Forte_Numero_X.")

    logging.info("✅ Padrao_Dia_Forte_Numero_X calculada.")
    return df

# --- 6. Ressonância e Campos de Energia (Metafísica) ---
def analisar_score_ativacao_energetica(df):
    """
    Calcula um 'Score de Ativação Energética' baseado na soma das frequências
    históricas dos números sorteados. Números mais frequentes = maior ativação.
    """
    logging.info("⏳ Calculando Score_Ativacao_Energetica...")
    
    # Calcular a frequência global de cada número
    all_numbers = [num for sublist in df['Resultado'].tolist() for num in sublist]
    global_frequencies = Counter(all_numbers)
    
    def calculate_activation_score(numbers):
        if not numbers: return 0
        score = sum(global_frequencies.get(n, 0) for n in numbers)
        # Normaliza pelo máximo possível (6 * frequência do número mais frequente)
        max_possible_score = 6 * max(global_frequencies.values()) if global_frequencies else 1
        return score / max_possible_score if max_possible_score > 0 else 0

    df['Score_Ativacao_Energetica'] = df['Resultado'].apply(calculate_activation_score)
    logging.info("✅ Score_Ativacao_Energetica calculada.")
    return df

def analisar_campo_probabilistico_distorcido(df, threshold=0.75):
    """
    Proxy para 'Campo Probabilístico Distorcido': avalia se a entropia dos números
    sorteados varia significativamente em diferentes "faixas de valor acumulado".
    Uma distorção indica que a aleatoriedade não é uniforme em todos os cenários.
    """
    logging.info("⏳ Analisando Campo_Probabilistico_Distorcido (proxy - Entropia por Faixa)...")
    
    if 'Valor_Acumulado' not in df.columns:
        logging.warning("⚠️ Coluna 'Valor_Acumulado' ausente para Campo_Probabilistico_Distorcido. Pulando esta análise.")
        df['Campo_Probabilistico_Distorcido'] = np.nan
        return df

    try:
        # Tenta dividir em 3 quantis, se falhar, tenta 2
        df['Faixa_Acumulado_Entropia'] = pd.qcut(df['Valor_Acumulado'], q=3, labels=['Baixa', 'Média', 'Alta'], duplicates='drop')
        if len(df['Faixa_Acumulado_Entropia'].cat.categories) < 3:
            logging.warning("⚠️ Não foi possível criar 3 quantis distintos para 'Valor_Acumulado' com qcut: Bin labels must be one fewer than the number of bin edges. Tentando com menos quantis.")
            df['Faixa_Acumulado_Entropia'] = pd.qcut(df['Valor_Acumulado'], q=2, labels=['Baixa', 'Alta'], duplicates='drop')
    except Exception as e:
        logging.warning(f"⚠️ Erro ao criar quantis para 'Valor_Acumulado': {e}. Usando 2 quantis como fallback.")
        try:
            df['Faixa_Acumulado_Entropia'] = pd.qcut(df['Valor_Acumulado'], q=2, labels=['Baixa', 'Alta'], duplicates='drop')
        except Exception as e_fallback:
            logging.error(f"❌ Falha ao criar quantis mesmo com fallback: {e_fallback}. Campo_Probabilistico_Distorcido será NaN.")
            df['Campo_Probabilistico_Distorcido'] = np.nan
            return df

    # Calcula a entropia para cada faixa de Valor_Acumulado
    entropy_by_range = {}
    # Use .groupby(observed=False) para evitar FutureWarning se a coluna for categórica
    for faixa, group in df.groupby('Faixa_Acumulado_Entropia', observed=False):
        all_numbers_in_group = [num for sublist in group['Resultado'].tolist() for num in sublist]
        if not all_numbers_in_group:
            entropy_by_range[faixa] = 0
            continue
        
        counts = Counter(all_numbers_in_group)
        total_numbers = sum(counts.values())
        probabilities = [count / total_numbers for count in counts.values()]
        
        entropy = -sum(p * math.log2(p) for p in probabilities if p > 0)
        entropy_by_range[faixa] = entropy
        logging.info(f"    Entropia para faixa '{faixa}': {entropy:.4f}")

    # Calcula o desvio padrão da entropia entre as faixas
    if entropy_by_range:
        entropy_values = list(entropy_by_range.values())
        df['Campo_Probabilistico_Distorcido'] = np.std(entropy_values) # Desvio padrão das entropias
    else:
        df['Campo_Probabilistico_Distorcido'] = np.nan

    logging.info("✅ Campo_Probabilistico_Distorcido calculado (proxy - Entropia por Faixa).")
    return df

def analisar_polarizacao_estatica_numeros_frios(df):
    """
    Calcula a 'Polarização Estática de Números Frios': mede a tendência de números
    que estão 'frios' (não sorteados há muito tempo) a aparecerem juntos.
    """
    logging.info("⏳ Analisando Polarizacao_Estatica_Numeros_Frios...")
    
    # Usa o índice numérico posicional para referência temporal
    last_draw_ref = len(df) - 1 

    # Inicializa o atraso de todos os números para o concurso atual (ou último índice)
    atrasos = {num: last_draw_ref + 1 for num in range(1, TOTAL_NUMBERS + 1)}

    # Atualiza os atrasos com base nos sorteios históricos
    for i in range(len(df) - 1, -1, -1): # Itera de trás para frente por posição
        current_ref = i # Usa a posição como referência
        row_data = df.iloc[i]
        for num in row_data['Resultado']:
            if atrasos[num] > current_ref: # Se o número ainda não foi visto ou foi visto em um concurso anterior
                atrasos[num] = last_draw_ref - current_ref # Calcula o atraso

    # Identifica os números mais 'frios' (maior atraso)
    sorted_atrasos = sorted(atrasos.items(), key=lambda item: item[1], reverse=True)
    cold_numbers = [num for num, atraso in sorted_atrasos[:10]] # Top 10 números mais frios

    def calculate_cold_number_polarization(numbers):
        if not numbers: return 0
        
        # Conta quantos números sorteados estão entre os 'frios'
        count_cold_in_draw = sum(1 for n in numbers if n in cold_numbers)
        
        # Calcula a proporção de números frios no sorteio
        return count_cold_in_draw / len(numbers) if len(numbers) > 0 else 0

    df['Polarizacao_Estatica_Numeros_Frios'] = df['Resultado'].apply(calculate_cold_number_polarization)
    logging.info("✅ Polarizacao_Estatica_Numeros_Frios calculada.")
    return df

def analisar_eco_numero_x(df, lookback_window=5):
    """
    Calcula o 'Eco do Número X': verifica se números sorteados em concursos
    recentes tendem a "ecoar" (reaparecer) em concursos subsequentes dentro de uma janela.
    """
    logging.info(f"⏳ Analisando Eco_Numero_X (janela={lookback_window})...")
    df['Eco_Numero_X'] = 0.0 # Inicializa com float
    
    for i in range(len(df)):
        current_draw = set(df.iloc[i]['Resultado']) # Acessar por posição
        
        # Pega os números dos concursos anteriores dentro da janela
        past_numbers = set()
        for j in range(max(0, i - lookback_window), i):
            if j < len(df): # Garante que o índice j é válido
                past_numbers.update(df.iloc[j]['Resultado']) # Acessar por posição
        
        if not current_draw: # Se o sorteio atual não tem números, o score é 0
            df.iloc[i, df.columns.get_loc('Eco_Numero_X')] = 0.0
            continue
        
        # Se não há números passados na janela, não há eco
        if not past_numbers:
            df.iloc[i, df.columns.get_loc('Eco_Numero_X')] = 0.0
            continue

        # Conta quantos números do sorteio atual estavam nos sorteios passados
        echo_count = len(current_draw.intersection(past_numbers))
        
        # Normaliza pelo número de dezenas no sorteio atual
        df.iloc[i, df.columns.get_loc('Eco_Numero_X')] = echo_count / len(current_draw)

    logging.info("✅ Eco_Numero_X calculado.")
    return df

def analisar_reverberacao_par_ab(df, window=5):
    """
    Calcula a 'Reverberação do Par AB': mede a frequência com que pares de números
    que apareceram juntos no passado voltam a aparecer juntos em uma janela temporal.
    """
    logging.info(f"⏳ Analisando Reverberacao_Par_AB (janela={window})...")
    df['Reverberacao_Par_AB'] = 0.0

    # Pré-calcula todos os pares possíveis para cada sorteio
    all_draw_pairs = []
    for numbers in df['Resultado']:
        all_draw_pairs.append(set(frozenset(combo) for combo in combinations(numbers, 2)))

    for i in range(len(df)):
        current_pairs = all_draw_pairs[i]
        
        if not current_pairs:
            df.iloc[i, df.columns.get_loc('Reverberacao_Par_AB')] = 0.0
            continue

        # Coleta pares dos concursos anteriores na janela
        past_pairs_in_window = Counter()
        for j in range(max(0, i - window), i):
            if j < len(all_draw_pairs): # Garante que o índice j é válido
                for pair in all_draw_pairs[j]:
                    past_pairs_in_window[pair] += 1
        
        if not past_pairs_in_window:
            df.iloc[i, df.columns.get_loc('Reverberacao_Par_AB')] = 0.0
            continue

        # Soma as ocorrências dos pares atuais nos sorteios passados da janela
        reverberation_score = sum(past_pairs_in_window[pair] for pair in current_pairs)
        
        # Normaliza pelo número de pares no sorteio atual e pela janela
        df.iloc[i, df.columns.get_loc('Reverberacao_Par_AB')] = reverberation_score / len(current_pairs) / window

    logging.info("✅ Reverberacao_Par_AB calculada.")
    return df

def analisar_ondulacao_ciclica_por_grupo(df, group_size=5):
    """
    Analisa a 'Ondulação Cíclica por Grupo': verifica a tendência de grupos
    de números (ex: múltiplos de 5) a aparecerem em ciclos.
    Proxy: Variação da frequência de um grupo específico ao longo do tempo.
    """
    logging.info(f"⏳ Analisando Ondulacao_Ciclica_Por_Grupo (multiples_of_{group_size})...")
    df['Ondulacao_Ciclica_Por_Grupo'] = np.nan

    # Exemplo: Grupo de múltiplos de 5
    multiples_of_5 = set(range(group_size, TOTAL_NUMBERS + 1, group_size))

    # Calcula a proporção de números do grupo em cada sorteio
    df['Proporcao_Grupo'] = df['Resultado'].apply(
        lambda nums: sum(1 for n in nums if n in multiples_of_5) / len(nums) if len(nums) > 0 else 0
    )

    # Calcula a média móvel da proporção e o desvio
    if len(df) > 10: # Precisa de dados suficientes para média móvel
        df['Proporcao_Grupo_MA'] = df['Proporcao_Grupo'].rolling(window=10, min_periods=1).mean()
        df['Ondulacao_Ciclica_Por_Grupo'] = abs(df['Proporcao_Grupo'] - df['Proporcao_Grupo_MA'])
        df.drop(columns=['Proporcao_Grupo', 'Proporcao_Grupo_MA'], inplace=True)
    else:
        logging.warning("⚠️ Dados insuficientes para calcular Ondulacao_Ciclica_Por_Grupo.")
        if 'Proporcao_Grupo' in df.columns:
            df.drop(columns=['Proporcao_Grupo'], inplace=True) # Remove a coluna temporária

    logging.info("✅ Ondulacao_Ciclica_Por_Grupo calculada.")
    return df

# --- 7. Campos de Causalidade e Conexões Ocultas ---
def analisar_trigger_causal_map(df, lag=3):
    """
    Proxy para 'Trigger Causal Map': identifica números que, quando sorteados,
    tendem a "desencadear" o aparecimento de outros números em concursos futuros.
    Implementação: Co-ocorrência de números com um lag temporal.
    """
    logging.info(f"⏳ Analisando Trigger_Causal_Map (lag={lag})...")
    df['Trigger_Causal_Map'] = 0.0 # Inicializa com float

    # Mapa para armazenar quais números foram sorteados em concursos anteriores
    past_draws_numbers = defaultdict(list) # {index_pos: [num1, num2, ...]}

    for i in range(len(df)): # Iterar por posição
        current_numbers = set(df.iloc[i]['Resultado'])
        
        # Adiciona os números do concurso atual ao mapa de sorteios passados
        past_draws_numbers[i] = list(current_numbers)

        if i < lag: # Não há concursos anteriores suficientes para o lag
            continue

        target_ref_idx = i - lag
        if target_ref_idx < 0: continue # Garante que o índice é válido

        previous_numbers = set(past_draws_numbers.get(target_ref_idx, []))
        
        if not current_numbers: # Se o sorteio atual não tem números, o score é 0
            df.iloc[i, df.columns.get_loc('Trigger_Causal_Map')] = 0.0
            continue

        if not previous_numbers: # Se o sorteio anterior não tem números, não há trigger
            df.iloc[i, df.columns.get_loc('Trigger_Causal_Map')] = 0.0
            continue

        # Conta quantos números do sorteio atual estavam no sorteio 'lag' anterior
        triggered_count = len(current_numbers.intersection(previous_numbers))
        
        # Normaliza pelo número de dezenas no sorteio atual
        df.iloc[i, df.columns.get_loc('Trigger_Causal_Map')] = triggered_count / len(current_numbers)

    logging.info("✅ Trigger_Causal_Map calculado (proxy).")
    return df

def analisar_mapa_influencia_temporal(df, window=10):
    """
    Proxy para 'Mapa de Influência Temporal': mede a "centralidade" de cada número
    em termos de sua co-ocorrência com outros números ao longo do tempo.
    Implementação: Centralidade de co-ocorrência em uma janela deslizante.
    """
    logging.info(f"⏳ Analisando Mapa_Influencia_Temporal (proxy - centralidade na janela={window})...")
    df['Mapa_Influencia_Temporal'] = 0.0

    for i in range(len(df)):
        # Define a janela de concursos
        start_idx = max(0, i - window + 1)
        window_df = df.iloc[start_idx : i + 1] # Inclui o concurso atual

        if len(window_df) < 2: # Precisa de pelo menos 2 sorteios para co-ocorrência
            continue

        # Constrói uma matriz de co-ocorrência para a janela
        co_occurrence_matrix = np.zeros((TOTAL_NUMBERS + 1, TOTAL_NUMBERS + 1))
        
        for numbers in window_df['Resultado']:
            if not numbers: continue # Pula sorteios vazios
            for n1, n2 in combinations(numbers, 2):
                if 1 <= n1 <= TOTAL_NUMBERS and 1 <= n2 <= TOTAL_NUMBERS:
                    co_occurrence_matrix[n1, n2] += 1
                    co_occurrence_matrix[n2, n1] += 1
        
        # Calcula a centralidade (ex: soma das co-ocorrências) para os números do sorteio atual
        current_numbers = df.iloc[i]['Resultado']
        if not current_numbers: continue

        influence_score = 0
        for num in current_numbers:
            if 1 <= num <= TOTAL_NUMBERS:
                influence_score += np.sum(co_occurrence_matrix[num, :]) # Soma as co-ocorrências do número

        # Normaliza o score
        num_current_pairs = len(list(combinations(current_numbers, 2)))
        max_possible_influence = num_current_pairs * 2 * window # Ex: 5 pares * 2 (ida/volta) * 10 janelas
        
        df.iloc[i, df.columns.get_loc('Mapa_Influencia_Temporal')] = influence_score / max_possible_influence if max_possible_influence > 0 else 0

    logging.info("✅ Mapa_Influencia_Temporal calculado (proxy).")
    return df

# --- 8. Dinâmica Quântica e Flutuações ---
def analisar_score_salto_quantico(df, window=20):
    """
    Calcula o 'Score de Salto Quântico': mede a magnitude de mudanças abruptas
    nas características do sorteio (ex: soma total) em relação a um histórico recente.
    Um salto alto indica uma mudança inesperada.
    """
    logging.info(f"⏳ Analisando Score_Salto_Quantico (janela={window})...")
    df['Score_Salto_Quantico'] = 0.0

    # Garante que 'Soma_Total' existe
    if 'Soma_Total' not in df.columns:
        df['Soma_Total'] = df['Resultado'].apply(sum)

    for i in range(len(df)):
        if i < window:
            continue # Não há histórico suficiente

        current_soma = df.iloc[i]['Soma_Total']
        past_somas = df.iloc[max(0, i - window):i]['Soma_Total'] # Somas da janela anterior, acessar por posição

        if len(past_somas) == 0: continue

        mean_past_soma = np.mean(past_somas)
        std_past_soma = np.std(past_somas)

        if std_past_soma == 0: # Evita divisão por zero se todas as somas passadas forem iguais
            df.iloc[i, df.columns.get_loc('Score_Salto_Quantico')] = 0.0
        else:
            # Calcula o Z-score: quão longe a soma atual está da média histórica em termos de desvio padrão
            z_score = abs(current_soma - mean_past_soma) / std_past_soma
            # Quanto maior o Z-score, maior o "salto quântico"
            df.iloc[i, df.columns.get_loc('Score_Salto_Quantico')] = z_score
            
    # Preenche NaNs (para os primeiros 'window' concursos) com 0 ou média
    df['Score_Salto_Quantico'].fillna(0, inplace=True)
    
    logging.info("✅ Score_Salto_Quantico calculado.")
    return df

def analisar_entangled_trigger_field_xy(df, lag=(2, 4)):
    """
    Proxy para 'Entangled Trigger Field XY': avalia a correlação cruzada entre
    pares de números em diferentes lags temporais, sugerindo um "entrelaçamento"
    probabilístico.
    """
    logging.info(f"⏳ Analisando Entangled_Trigger_Field_XY (lag={lag})...")
    df['Entangled_Trigger_Field_XY'] = 0.0

    # Cria uma representação binária dos números sorteados para cada concurso
    binary_matrix = np.zeros((len(df), TOTAL_NUMBERS + 1))
    for i in range(len(df)):
        numbers = df.iloc[i]['Resultado']
        for num in numbers:
            if 1 <= num <= TOTAL_NUMBERS:
                binary_matrix[i, num] = 1

    for i in range(len(df)):
        current_draw_vector = binary_matrix[i, 1:] # Ignora o 0
        
        if np.sum(current_draw_vector) == 0: continue # Pula sorteios sem números

        field_score = 0
        for l in lag:
            if i - l >= 0:
                past_draw_vector = binary_matrix[i - l, 1:]
                
                # Correlação de Pearson entre os vetores binários (simplificado)
                # Ou simplesmente a contagem de co-ocorrências em diferentes lags
                # Aqui, vamos usar a contagem de números que apareceram no sorteio atual E no sorteio com lag 'l'
                co_occurrence_at_lag = np.sum(current_draw_vector * past_draw_vector)
                field_score += co_occurrence_at_lag
        
        # Normaliza pelo número de dezenas no sorteio atual e pelo número de lags
        df.iloc[i, df.columns.get_loc('Entangled_Trigger_Field_XY')] = field_score / (np.sum(current_draw_vector) * len(lag)) if np.sum(current_draw_vector) * len(lag) > 0 else 0

    logging.info("✅ Entangled_Trigger_Field_XY calculado.")
    return df

def analisar_oscilador_bell_cascata(df, lag=2):
    """
    Proxy para 'Oscilador Bell Cascata': mede a tendência de um número
    a seguir outro em uma sequência de sorteios, como um efeito dominó.
    Implementação: Contagem de sequências diretas (A -> B) com um lag.
    """
    logging.info(f"⏳ Analisando Oscilador_Bell_Cascata (lag={lag})...")
    df['Oscilador_Bell_Cascata'] = 0.0

    # Dicionário para armazenar as transições observadas
    transitions = defaultdict(lambda: defaultdict(int)) # (num_origem -> num_destino -> count)

    for i in range(len(df) - lag): # Iterar por posição
        current_draw = df.iloc[i]['Resultado'] 
        future_draw = df.iloc[i + lag]['Resultado'] 

        for num_origem in current_draw:
            for num_destino in future_draw:
                transitions[num_origem][num_destino] += 1

    # Calcula o score para cada sorteio
    for i in range(len(df)): # Iterar por posição
        current_numbers = df.iloc[i]['Resultado'] 
        if not current_numbers: 
            df.iloc[i, df.columns.get_loc('Oscilador_Bell_Cascata')] = 0.0
            continue

        score = 0
        for num in current_numbers:
            # Soma as contagens de transições que este número 'origem' desencadeou
            score += sum(transitions[num].values())

        # Normaliza pelo número de dezenas no sorteio atual
        df.iloc[i, df.columns.get_loc('Oscilador_Bell_Cascata')] = score / len(current_numbers) if len(current_numbers) > 0 else 0

    logging.info("✅ Oscilador_Bell_Cascata calculado.")
    return df

def analisar_score_coerencia_padrao_lunar(df):
    """
    Calcula o 'Score de Coerência do Padrão Lunar': avalia a aderência dos
    sorteios aos padrões esperados de acordo com as fases e posições lunares.
    Requer dados lunares (assumindo que já estão no df ou podem ser mesclados).
    """
    logging.info("⏳ Analisando Score_Coerencia_Padrao_Lunar...")
    
    # Assumindo que o DataFrame já tem colunas como 'Fase Nome', 'Signo Lua', 'Iluminação (%)'
    # Se não tiver, este módulo precisaria de um passo para carregar/mesclar dados lunares.
    
    # Exemplo de lógica de coerência:
    # 1. Média de números pares/ímpares por fase lunar
    # 2. Frequência de números por signo lunar
    # 3. Proximidade da soma total à média da fase/signo
    
    # Para simplificar, vamos usar uma heurística:
    # Um sorteio é mais coerente se a sua Soma_Total estiver próxima da média da Soma_Total
    # para a sua Fase Lunar histórica.
    
    if 'Fase Nome' not in df.columns or 'Soma_Total' not in df.columns:
        logging.warning("⚠️ Colunas 'Fase Nome' ou 'Soma_Total' ausentes para Score_Coerencia_Padrao_Lunar. Pulando esta análise.")
        df['Score_Coerencia_Padrao_Lunar'] = np.nan
        return df

    # Calcula a média da Soma_Total para cada Fase Nome
    avg_soma_by_fase = df.groupby('Fase Nome')['Soma_Total'].mean().to_dict()

    df['Score_Coerencia_Padrao_Lunar'] = df.apply(
        lambda row: 1 - (abs(row['Soma_Total'] - avg_soma_by_fase.get(row['Fase Nome'], row['Soma_Total'])) / 
                         (row['Soma_Total'] if row['Soma_Total'] != 0 else 1))
        if row['Fase Nome'] in avg_soma_by_fase else np.nan, axis=1
    )
    # Garante que o score esteja entre 0 e 1
    df['Score_Coerencia_Padrao_Lunar'] = df['Score_Coerencia_Padrao_Lunar'].clip(0, 1)

    logging.info("✅ Score_Coerencia_Padrao_Lunar calculado.")
    return df

# --- 9. Espaço-Tempo e Atração Temporal ---
def analisar_campo_magnetico_local(df, lags=3):
    """
    Simula um 'Campo Magnético Local': números que foram sorteados juntos
    no passado recente criam um "campo de atração" para si mesmos.
    Implementação: Soma da frequência de co-ocorrência de pares em lags recentes.
    """
    logging.info(f"⏳ Analisando Campo_Magnetico_Local (lags={lags})...")
    df['Campo_Magnetico_Local'] = 0.0

    # Pré-calcula a co-ocorrência de pares para cada sorteio
    all_draw_pairs = []
    for numbers in df['Resultado']:
        all_draw_pairs.append(set(frozenset(combo) for combo in combinations(numbers, 2)))

    for i in range(len(df)): # Iterar por posição
        current_numbers = set(df.iloc[i]['Resultado'])
        if not current_numbers: 
            df.iloc[i, df.columns.get_loc('Campo_Magnetico_Local')] = 0.0
            continue

        magnetic_pull_score = 0
        # Considera os 'lags' concursos anteriores
        for l in range(1, lags + 1):
            if i - l >= 0:
                past_pairs = all_draw_pairs[i - l]
                # Para cada número no sorteio atual, verifica quantos pares ele forma
                # que já apareceram no sorteio com lag 'l'
                for num in current_numbers:
                    for other_num in current_numbers:
                        if num != other_num:
                            if frozenset({num, other_num}) in past_pairs:
                                magnetic_pull_score += 1
        
        # Normaliza pelo número de pares no sorteio atual e pelo número de lags
        num_current_pairs = len(list(combinations(current_numbers, 2)))
        df.iloc[i, df.columns.get_loc('Campo_Magnetico_Local')] = magnetic_pull_score / (num_current_pairs * lags) if (num_current_pairs * lags) > 0 else 0

    logging.info("✅ Campo_Magnetico_Local calculado.")
    return df

def analisar_frequencia_salto_temporizado(df, max_k=10):
    """
    Calcula a 'Frequência de Salto Temporizado': mede a tendência de números
    a "saltarem" para posições específicas na sequência de sorteios (ex: aparecer
    a cada 3, 5, 7 concursos).
    Proxy: Contagem de números que aparecem em intervalos múltiplos de 'k'.
    """
    logging.info(f"⏳ Analisando Frequencia_Salto_Temporizado (max_k={max_k})...")
    df['Frequencia_Salto_Temporizado'] = 0.0

    # Cria um mapa de ocorrências de cada número por índice do concurso
    number_occurrences = defaultdict(list) # {number: [index_pos1, index_pos2, ...]}
    for i in range(len(df)): # Iterar por posição
        numbers = df.iloc[i]['Resultado']
        for num in numbers:
            number_occurrences[num].append(i)

    for i in range(len(df)): # Iterar por posição
        current_numbers = df.iloc[i]['Resultado']
        if not current_numbers: 
            df.iloc[i, df.columns.get_loc('Frequencia_Salto_Temporizado')] = 0.0
            continue

        timed_jump_score = 0
        for num in current_numbers:
            occurrences = number_occurrences[num]
            current_idx_in_occurrences = [idx for idx, val in enumerate(occurrences) if val == i]
            if not current_idx_in_occurrences: continue # Should not happen if num is in current_numbers

            current_idx_in_occurrences = current_idx_in_occurrences[0] # Get the first (and only) index

            # Verifica os intervalos para ocorrências passadas
            for j in range(current_idx_in_occurrences):
                interval = i - occurrences[j]
                # Se o intervalo for um múltiplo de algum 'k' interessante (1 a max_k)
                for k in range(1, max_k + 1):
                    if interval > 0 and interval % k == 0:
                        timed_jump_score += 1 # Conta como um "salto temporizado"

        # Normaliza pelo número de dezenas no sorteio atual e pelo número máximo de intervalos verificados
        # Max possible jumps is approximately len(current_numbers) * i * max_k
        max_possible_jumps = len(current_numbers) * (i) * max_k 
        df.iloc[i, df.columns.get_loc('Frequencia_Salto_Temporizado')] = timed_jump_score / max_possible_jumps if max_possible_jumps > 0 else 0

    logging.info("✅ Frequencia_Salto_Temporizado calculada.")
    return df

def analisar_linha_tempo_causal_fractal(df, window=13):
    """
    Proxy para 'Linha do Tempo Causal Fractal': avalia a persistência de padrões
    ou a repetição de "eventos" (sorteios com certas características) em diferentes
    escalas de tempo (janelas).
    Implementação: Similaridade de padrões de sorteio em janelas deslizantes.
    """
    logging.info(f"⏳ Analisando Linha_Tempo_Causal_Fractal (janela={window})...")
    df['Linha_Tempo_Causal_Fractal'] = 0.0

    # Para simplificar, vamos usar a similaridade da Soma_Total em janelas
    if 'Soma_Total' not in df.columns:
        df['Soma_Total'] = df['Resultado'].apply(sum)

    for i in range(len(df)): # Iterar por posição
        if i < window:
            continue # Não há histórico suficiente

        current_soma = df.iloc[i]['Soma_Total']
        
        # Somas na janela anterior
        past_somas_window = df.iloc[max(0, i - window) : i]['Soma_Total'].values # Acessar por posição
        
        if len(past_somas_window) == 0: 
            df.iloc[i, df.columns.get_loc('Linha_Tempo_Causal_Fractal')] = 0.0
            continue

        # Calcula a similaridade da soma atual com as somas na janela
        similarity_score = 0
        for past_soma in past_somas_window:
            if past_soma == current_soma:
                similarity_score += 1
            else:
                similarity_score += 1 / (1 + abs(current_soma - past_soma)) # Quanto menor a diferença, maior o score

        # Normaliza pelo tamanho da janela
        df.iloc[i, df.columns.get_loc('Linha_Tempo_Causal_Fractal')] = similarity_score / window

    logging.info("✅ Linha_Tempo_Causal_Fractal calculado.")
    return df

# --- 10. Efeito Reverso / Inversão de Potenciais ---
def analisar_inversao_energetica_reflexiva(df, lags=3):
    """
    Calcula a 'Inversão Energética Reflexiva': mede a tendência de números
    "frios" (não sorteados há muito tempo) ou "quentes" (frequentes) a terem seu status invertido
    em um curto período.
    """
    logging.info(f"⏳ Analisando Inversao_Energetica_Reflexiva (lags={lags})...")
    df['Inversao_Energetica_Reflexiva'] = 0.0

    # Calcula as frequências e atrasos globais
    all_numbers = [num for sublist in df['Resultado'].tolist() for num in sublist]
    global_frequencies = Counter(all_numbers)
    
    # Usa o índice numérico posicional para referência temporal
    last_draw_ref = len(df) - 1 

    atrasos_globais = {num: last_draw_ref + 1 for num in range(1, TOTAL_NUMBERS + 1)}
    
    # Itera de trás para frente usando os índices posicionais
    for i in range(len(df) - 1, -1, -1):
        row_data = df.iloc[i] 
        current_ref_val = i # Usa a posição como referência
        for num in row_data['Resultado']:
            if atrasos_globais[num] > current_ref_val:
                atrasos_globais[num] = last_draw_ref - current_ref_val

    # Classifica números como quentes ou frios (simplificado)
    # Top 10% mais frequentes = quentes; Top 10% mais atrasados = frios
    num_hot_cold = int(TOTAL_NUMBERS * 0.1) # 6 números
    
    sorted_freq = global_frequencies.most_common()
    hot_numbers = {num for num, freq in sorted_freq[:num_hot_cold]}

    sorted_atrasos = sorted(atrasos_globais.items(), key=lambda item: item[1], reverse=True)
    cold_numbers = {num for num, atraso in sorted_atrasos[:num_hot_cold]}

    for i in range(len(df)): # Iterar por posição
        current_draw = set(df.iloc[i]['Resultado'])
        
        inversion_score = 0
        
        if i - 1 >= 0:
            previous_draw = set(df.iloc[i-1]['Resultado'])
            
            # Números que eram quentes no sorteio anterior mas não estão no atual
            hot_to_cold_transition = len(hot_numbers.intersection(previous_draw) - current_draw)
            
            # Números que eram frios no sorteio anterior e estão no atual
            cold_to_hot_transition = len(cold_numbers.intersection(current_draw) - previous_draw)

            inversion_score = hot_to_cold_transition + cold_to_hot_transition
        
        df.iloc[i, df.columns.get_loc('Inversao_Energetica_Reflexiva')] = inversion_score / 6 # Normaliza por 6 dezenas

    logging.info("✅ Inversao_Energetica_Reflexiva calculada.")
    return df

def analisar_ponto_de_colapso_psi(df, window=10):
    """
    Proxy para 'Ponto de Colapso PSI': identifica momentos em que a previsibilidade
    dos padrões parece "colapsar", levando a sorteios altamente imprevisíveis.
    Implementação: Alta variância ou baixa entropia em uma janela curta.
    """
    logging.info(f"⏳ Analisando Ponto_De_Colapso_Psi (janela={window})...")
    df['Ponto_De_Colapso_Psi'] = 0.0

    # Garante que 'Soma_Total' existe
    if 'Soma_Total' not in df.columns:
        df['Soma_Total'] = df['Resultado'].apply(sum)

    for i in range(len(df)): # Iterar por posição
        if i < window:
            continue

        current_soma = df.iloc[i]['Soma_Total']
        
        window_somas = df.iloc[max(0, i - window + 1):i+1]['Soma_Total'] # Inclui o sorteio atual na janela
        
        if len(window_somas) < 2: continue

        variance_soma = np.var(window_somas)
        
        all_numbers_in_window = [num for sublist in df.iloc[max(0, i - window + 1):i+1]['Resultado'].tolist() for num in sublist]
        if not all_numbers_in_window:
            entropy_window = 0
        else:
            counts = Counter(all_numbers_in_window)
            total_numbers = sum(counts.values())
            probabilities = [count / total_numbers for count in counts.values()]
            entropy_window = -sum(p * math.log2(p) for p in probabilities if p > 0)

        max_possible_variance = (60 - 1)**2 # Um valor máximo teórico
        normalized_variance = variance_soma / max_possible_variance if max_possible_variance > 0 else 0
        
        max_entropy_for_window = math.log2(min(TOTAL_NUMBERS, len(all_numbers_in_window))) if len(all_numbers_in_window) > 0 else 0
        normalized_entropy = entropy_window / max_entropy_for_window if max_entropy_for_window > 0 else 0
        
        df.iloc[i, df.columns.get_loc('Ponto_De_Colapso_Psi')] = normalized_variance + (1 - normalized_entropy)

    df['Ponto_De_Colapso_Psi'].fillna(0, inplace=True)

    logging.info("✅ Ponto_De_Colapso_Psi calculado.")
    return df

# --- 11. Dinâmica Energética do Prêmio ---
def analisar_frequencia_energetica_acelerada(df, threshold=0.75):
    """
    Calcula a 'Frequência Energética Acelerada': mede a frequência de sorteios
    com 'Valor_Acumulado' acima de um certo percentil (ex: 75º percentil),
    indicando períodos de "alta energia" no prêmio.
    """
    logging.info(f"⏳ Analisando Frequencia_Energetica_Acelerada (limiar={threshold})...")
    if 'Valor_Acumulado' not in df.columns:
        logging.warning("⚠️ Coluna 'Valor_Acumulado' ausente para Frequencia_Energetica_Acelerada. Pulando esta análise.")
        df['Frequencia_Energetica_Acelerada'] = np.nan
        return df

    # Calcula o limiar (ex: 75º percentil do Valor_Acumulado)
    if len(df['Valor_Acumulado'].dropna()) == 0:
        logging.warning("⚠️ Nenhum valor válido em 'Valor_Acumulado' para calcular o limiar. Frequencia_Energetica_Acelerada será NaN.")
        df['Frequencia_Energetica_Acelerada'] = np.nan
        return df

    try:
        accumulated_threshold = df['Valor_Acumulado'].quantile(threshold)
    except Exception as e:
        logging.warning(f"⚠️ Erro ao calcular o quantil para 'Valor_Acumulado': {e}. Definindo limiar como 0.")
        accumulated_threshold = 0

    # Marca os sorteios com alta energia
    df['Alta_Energia'] = (df['Valor_Acumulado'] > accumulated_threshold).astype(int)

    # Calcula a média móvel da 'Alta_Energia' para obter a frequência acelerada
    # Usar uma janela razoável, ex: 10 concursos
    if len(df) > 10:
        df['Frequencia_Energetica_Acelerada'] = df['Alta_Energia'].rolling(window=10, min_periods=1).mean()
    else:
        df['Frequencia_Energetica_Acelerada'] = df['Alta_Energia'] # Se não há janela, é a própria flag

    df.drop(columns=['Alta_Energia'], inplace=True)
    logging.info("✅ Frequencia_Energetica_Acelerada calculada.")
    return df

def analisar_campo_entropico_resistente(df, threshold=0.75):
    """
    Calcula o 'Campo Entrópico Resistente': mede a capacidade de um sorteio
    de manter um padrão de baixa entropia (mais previsível) mesmo em períodos
    de alta energia (grandes acumulados).
    """
    logging.info(f"⏳ Analisando Campo_Entropico_Resistente (limiar={threshold})...")
    
    # Requer 'Valor_Acumulado' e uma medida de entropia (ex: Entropia_Frequencia_Janela de analise_entropia.py)
    # Se Entropia_Frequencia_Janela não estiver no df, calculamos uma entropia simples aqui.
    if 'Entropia_Frequencia_Janela' not in df.columns:
        logging.warning("⚠️ Coluna 'Entropia_Frequencia_Janela' ausente. Calculando entropia simples para Campo_Entropico_Resistente.")
        def calculate_simple_entropy(numbers):
            if not numbers: return 0
            counts = Counter(numbers)
            total = sum(counts.values())
            probabilities = [count / total for count in counts.values()]
            return -sum(p * math.log2(p) for p in probabilities if p > 0)
        df['Entropia_Simples'] = df['Resultado'].apply(calculate_simple_entropy)
        entropy_col = 'Entropia_Simples'
    else:
        entropy_col = 'Entropia_Frequencia_Janela'

    if 'Valor_Acumulado' not in df.columns:
        logging.warning("⚠️ Coluna 'Valor_Acumulado' ausente para Campo_Entropico_Resistente. Pulando esta análise.")
        df['Campo_Entropico_Resistente'] = np.nan
        return df

    # Limiar para "alta energia" (mesmo do anterior)
    if len(df['Valor_Acumulado'].dropna()) == 0:
        logging.warning("⚠️ Nenhum valor válido em 'Valor_Acumulado' para calcular o limiar. Campo_Entropico_Resistente será NaN.")
        df['Campo_Entropico_Resistente'] = np.nan
        return df
    
    try:
        accumulated_threshold = df['Valor_Acumulado'].quantile(threshold)
    except Exception as e:
        logging.warning(f"⚠️ Erro ao calcular o quantil para 'Valor_Acumulado': {e}. Definindo limiar como 0.")
        accumulated_threshold = 0

    # Define "baixa entropia" (ex: abaixo do 25º percentil da entropia)
    if len(df[entropy_col].dropna()) == 0:
        logging.warning(f"⚠️ Nenhuma entropia válida para calcular o limiar. Campo_Entropico_Resistente será NaN.")
        df['Campo_Entropico_Resistente'] = np.nan
        return df

    try:
        low_entropy_threshold = df[entropy_col].quantile(0.25)
    except Exception as e:
        logging.warning(f"⚠️ Erro ao calcular o quantil para '{entropy_col}': {e}. Definindo limiar como 0.")
        low_entropy_threshold = 0

    # Um sorteio tem "Campo Entrópico Resistente" se tem alta energia E baixa entropia
    df['Campo_Entropico_Resistente'] = ((df['Valor_Acumulado'] > accumulated_threshold) & 
                                       (df[entropy_col] < low_entropy_threshold)).astype(int)

    if entropy_col == 'Entropia_Simples' and 'Entropia_Simples' in df.columns:
        df.drop(columns=['Entropia_Simples'], inplace=True) # Remove a coluna temporária

    logging.info("✅ Campo_Entropico_Resistente calculado.")
    return df

# --- 12. Simbolismo Espelhado e Oculto ---
def analisar_reflexo_digital_mistico(df):
    """
    Calcula o 'Reflexo Digital Místico': mede a presença de números "espelhados"
    (ex: 12 e 21, 05 e 50) no sorteio.
    """
    logging.info("⏳ Analisando Reflexo_Digital_Mistico...")
    def calculate_mirror_numbers(numbers):
        if not numbers: return 0
        
        count = 0
        num_set = set(numbers)
        for n in numbers:
            s_n = str(n)
            reversed_s_n = s_n[::-1]
            
            # Se o número tem apenas um dígito, não tem espelho diferente
            if len(s_n) == 1:
                continue
            
            # Se o número espelhado é diferente e está no sorteio
            if s_n != reversed_s_n: # Não é um palíndromo
                try:
                    mirror_n = int(reversed_s_n)
                    if mirror_n in num_set:
                        count += 1
                except ValueError: # Ex: se "01" vira "1", int("1") é 1.
                    pass
        
        return count / 2 # Cada par é contado duas vezes (12 -> 21, 21 -> 12)

    df['Reflexo_Digital_Mistico'] = df['Resultado'].apply(calculate_mirror_numbers)
    logging.info("✅ Reflexo_Digital_Mistico calculado.")
    return df

def analisar_cruzamento_phi_espacial(df):
    """
    Proxy para 'Cruzamento Phi Espacial': avalia a proximidade dos números
    sorteados com múltiplos ou sequências relacionadas à Razão Áurea (Phi)
    na matriz.
    """
    logging.info("⏳ Analisando Cruzamento_Phi_Espacial (proxy)...")
    
    GOLDEN_RATIO_PHI = (1 + math.sqrt(5)) / 2
    
    def calculate_phi_crossing_score(numbers):
        if not numbers: return 0
        
        score = 0
        for n in numbers:
            # Verifica se o número é um Fibonacci (já consideramos Fibonacci como relacionado a Phi)
            if n in FIBONACCI_NUMBERS_SET:
                score += 1
            
            # Verifica se o número está próximo de um múltiplo de Phi ou Phi^2 (que é Phi + 1)
            # Ex: n / Phi ou n * Phi
            # Aproxime para um número inteiro e veja se a diferença é pequena
            phi_multiples = [GOLDEN_RATIO_PHI * k for k in range(1, 61)] # Multiplos até 60
            if any(abs(n - round(pm)) < 0.5 for pm in phi_multiples): # Proximidade de 0.5
                score += 0.5 # Dá um peso menor para proximidade com múltiplos
        
        return score / len(numbers) if len(numbers) > 0 else 0

    df['Cruzamento_Phi_Espacial'] = df['Resultado'].apply(calculate_phi_crossing_score)
    logging.info("✅ Cruzamento_Phi_Espacial (proxy) calculado.")
    return df

# --- 13. Métrica “Espelho Temporal” NIE Style ---
def analisar_efeito_espelho_concurso(df, N=5):
    """
    Calcula o 'Efeito Espelho Concurso': mede a similaridade entre o sorteio atual
    e um sorteio que ocorreu N concursos atrás.
    """
    logging.info(f"⏳ Analisando Efeito_Espelho_Concurso (N={N})...")
    df['Efeito_Espelho_Concurso'] = 0.0

    for i in range(len(df)): # Iterar por posição
        if i < N: # Não há concurso N posições atrás
            continue

        current_draw = set(df.iloc[i]['Resultado'])
        past_draw = set(df.iloc[i - N]['Resultado'])
        
        if not current_draw or not past_draw:
            df.iloc[i, df.columns.get_loc('Efeito_Espelho_Concurso')] = 0.0
            continue

        # Calcula a similaridade Jaccard
        intersection = len(current_draw.intersection(past_draw))
        union = len(current_draw.union(past_draw))
        
        jaccard_similarity = intersection / union if union > 0 else 0
        
        df.iloc[i, df.columns.get_loc('Efeito_Espelho_Concurso')] = jaccard_similarity

    # Preenche NaNs (para os primeiros N concursos) com 0
    df['Efeito_Espelho_Concurso'].fillna(0, inplace=True)
    
    logging.info("✅ Efeito_Espelho_Concurso calculado.")
    return df

# --- Geração de Relatórios ---
def gerar_relatorios_metafisicos(df, output_folder):
    """Gera um relatório textual com um resumo das novas features metafísicas."""
    logging.info("📄 Gerando relatórios de análises estruturais avançadas (metafísicas)...")
    
    if not os.path.exists(output_folder):
        os.makedirs(output_folder)

    relatorio_txt_path = os.path.join(output_folder, "relatorio_analise_metafisica.txt")

    with open(relatorio_txt_path, "w", encoding="utf-8") as f:
        f.write("Relatório de Análise Estrutural Avançada e Metafísica da Mega-Sena\n")
        f.write("Data da Análise: {}\n\n".format(datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
        f.write("Este relatório apresenta uma análise aprofundada das características metafísicas e padrões ocultos nos sorteios da Mega-Sena.\n\n")
        f.write("--- Sumário das Features Geradas ---\n\n")
        
        f.write("- **Soma_Digitos_Total**: Soma de todos os dígitos dos números sorteados. Pode revelar padrões numerológicos.\n")
        f.write("- **Qtd_Numeros_Palindromicos**: Quantidade de números sorteados que são palíndromos (ex: 11, 22).\n")
        f.write("- **Desvio_Soma_Fixa_37**: Desvio absoluto da Soma_Total em relação ao número 37 (considerado místico).\n")
        f.write("- **Simetria_Reflexiva_Coluna**: Score de simetria dos números em relação ao eixo vertical da matriz.\n")
        f.write("- **Simetria_Reflexiva_Linha**: Score de simetria dos números em relação ao eixo horizontal da matriz.\n")
        f.write("- **Centroide_Posicional_Row/Col**: Coordenadas médias (linha, coluna) dos números sorteados na matriz.\n")
        f.write("- **Rotacao_Minima_Para_Repeticao_180Graus**: Score de simetria rotacional (padrões que se repetem após 180 graus).\n")
        f.write("- **Simetria_Mirror_Diagonal**: Score de simetria dos números em relação às diagonais da matriz.\n")
        f.write("- **Score_Magic_Square**: Mede a tendência dos números a formarem subconjuntos com somas \"mágicas\".\n")
        f.write("- **Score_Arquétipo_YinYang**: Avalia o equilíbrio entre números baixos/altos e pares/ímpares.\n")
        f.write("- **Fractal_Power_Index**: Proxy para o poder fractal, distribuição dos números em diferentes escalas.\n")
        f.write("- **Curva_Simbolica_L_System**: Proxy para a complexidade dos \"movimentos\" dos números na matriz.\n")
        f.write("- **Padrao_Terca_Paridade**: Aderência do sorteio de terça a um padrão de paridade esperado.\n")
        f.write("- **Padrao_Sabado_Primos**: Aderência do sorteio de sábado a um padrão de números primos esperado.\n")
        f.write("- **Padrao_Dia_Forte_Numero_X**: Presença do número mais frequente historicamente para o dia do sorteio.\n")
        f.write("- **Score_Ativacao_Energetica**: Soma das frequências históricas dos números sorteados, indicando \"ativação\".\n")
        f.write("- **Campo_Probabilistico_Distorcido**: Variação da entropia em diferentes faixas de valor acumulado.\n")
        f.write("- **Polarizacao_Estatica_Numeros_Frios**: Tendência de números \"frios\" (atrasados) a aparecerem juntos.\n")
        f.write("- **Eco_Numero_X**: Reaparecimento de números sorteados recentemente em concursos subsequentes.\n")
        f.write("- **Reverberacao_Par_AB**: Frequência com que pares de números se repetem em janelas temporais.\n")
        f.write("- **Ondulacao_Ciclica_Por_Grupo**: Variação da frequência de grupos de números (ex: múltiplos de 5) em ciclos.\n")
        f.write("- **Trigger_Causal_Map**: Números que \"desencadeiam\" o aparecimento de outros em concursos futuros.\n")
        f.write("- **Mapa_Influencia_Temporal**: Centralidade de cada número em termos de co-ocorrência ao longo do tempo.\n")
        f.write("- **Score_Salto_Quantico**: Magnitude de mudanças abruptas nas características do sorteio (ex: soma total).\n")
        f.write("- **Entangled_Trigger_Field_XY**: Correlação cruzada entre pares de números em diferentes lags temporais.\n")
        f.write("- **Oscilador_Bell_Cascata**: Tendência de um número a seguir outro em uma sequência de sorteios.\n")
        f.write("- **Score_Coerencia_Padrao_Lunar**: Aderência dos sorteios aos padrões esperados de acordo com as fases lunares.\n")
        f.write("- **Campo_Magnetico_Local**: Números sorteados juntos no passado recente criam um \"campo de atração\".\n")
        f.write("- **Frequencia_Salto_Temporizado**: Tendência de números a \"saltarem\" para posições específicas em intervalos.\n")
        f.write("- **Linha_Tempo_Causal_Fractal**: Persistência de padrões ou repetição de \"eventos\" em diferentes escalas de tempo.\n")
        f.write("- **Inversao_Energetica_Reflexiva**: Tendência de números \"frios\" ou \"quentes\" a terem seu status invertido.\n")
        f.write("- **Ponto_De_Colapso_Psi**: Momentos em que a previsibilidade dos padrões parece \"colapsar\".\n")
        f.write("- **Frequencia_Energetica_Acelerada**: Frequência de sorteios com \"Valor_Acumulado\" acima de um certo percentil.\n")
        f.write("- **Campo_Entropico_Resistente**: Capacidade de um sorteio de manter baixa entropia em alta energia.\n")
        f.write("- **Reflexo_Digital_Mistico**: Presença de números \"espelhados\" (ex: 12 e 21) no sorteio.\n")
        f.write("- **Cruzamento_Phi_Espacial**: Proximidade dos números sorteados com múltiplos ou sequências da Razão Áurea.\n")
        f.write("- **Efeito_Espelho_Concurso**: Similaridade entre o sorteio atual e um sorteio N concursos atrás.\n")

        f.write("\n--- Estatísticas Descritivas das Novas Features (Últimos 5 Concursos) ---\n")
        # Seleciona as novas colunas para o relatório
        new_features = [
            'Soma_Digitos_Total', 'Qtd_Numeros_Palindromicos', 'Desvio_Soma_Fixa_37',
            'Simetria_Reflexiva_Coluna', 'Simetria_Reflexiva_Linha',
            'Centroide_Posicional_Row', 'Centroide_Posicional_Col',
            'Rotacao_Minima_Para_Repeticao_180Graus', 'Simetria_Mirror_Diagonal',
            'Score_Magic_Square', 'Score_Arquétipo_YinYang', 'Fractal_Power_Index',
            'Curva_Simbolica_L_System', 'Padrao_Terca_Paridade', 'Padrao_Sabado_Primos',
            'Padrao_Dia_Forte_Numero_X', 'Score_Ativacao_Energetica',
            'Campo_Probabilistico_Distorcido', 'Polarizacao_Estatica_Numeros_Frios',
            'Eco_Numero_X', 'Reverberacao_Par_AB', 'Ondulacao_Ciclica_Por_Grupo',
            'Trigger_Causal_Map', 'Mapa_Influencia_Temporal', 'Score_Salto_Quantico',
            'Entangled_Trigger_Field_XY', 'Oscilador_Bell_Cascata',
            'Score_Coerencia_Padrao_Lunar', 'Campo_Magnetico_Local',
            'Frequencia_Salto_Temporizado', 'Linha_Tempo_Causal_Fractal',
            'Inversao_Energetica_Reflexiva', 'Ponto_De_Colapso_Psi',
            'Frequencia_Energetica_Acelerada', 'Campo_Entropico_Resistente',
            'Reflexo_Digital_Mistico', 'Cruzamento_Phi_Espacial', 'Efeito_Espelho_Concurso'
        ]
        
        # Filtra apenas as colunas que realmente existem no DataFrame
        existing_new_features = [col for col in new_features if col in df.columns]

        if not df.empty and not df[existing_new_features].empty:
            f.write(df[existing_new_features].tail(5).to_string())
            f.write("\n\n")
            f.write("Média das novas features (últimos 5 concursos):\n")
            f.write(df[existing_new_features].tail(5).mean(numeric_only=True).to_string())
            f.write("\n\n")
        else:
            f.write("Nenhum dado disponível para as novas features ou DataFrame vazio.\n\n")

    logging.info(f"📄 Relatório de análises estruturais avançadas (metafísicas) salvo: {relatorio_txt_path}")

# --- Função Principal ---
def main():
    logging.info("\n" + "="*70)
    logging.info("✨ Etapa: Análise Estrutural Avançada e Metafísica da Mega-Sena")
    logging.info("="*70 + "\n")

    # Configura o locale para português do Brasil para nomes de dias da semana
    try:
        locale.setlocale(locale.LC_ALL, 'pt_BR.utf8') # Para sistemas Unix/Linux/macOS
    except locale.Error:
        try:
            locale.setlocale(locale.LC_ALL, 'Portuguese_Brazil.1252') # Para Windows
        except locale.Error:
            logging.warning("⚠️ Não foi possível definir o locale para português. Nomes dos dias da semana podem não estar em português.")

    # 1. Carregar Dados
    df = carregar_dados()
    if df is None or df.empty:
        logging.error("❌ Não foi possível carregar os dados. Encerrando a análise estrutural avançada e metafísica.")
        return

    # Pré-calcular estatísticas por dia da semana (necessário para algumas análises)
    day_stats = pre_calculate_day_of_week_stats_meta(df)
    if not day_stats:
        logging.warning("⚠️ Não foi possível pré-calcular estatísticas por dia da semana. Algumas análises podem ser afetadas.")
    
    # --- 1. Simbolismo Numérico e Geometria Sagrada ---
    df = analisar_soma_digitos_total(df)
    df = analisar_qtd_numeros_palindromicos(df)
    df = analisar_desvio_soma_fixa_37(df)

    # --- 2. Geometria da Matriz e Padrões Ocultos ---
    df = analisar_simetria_reflexiva_coluna_linha(df)
    df = analisar_centroide_posicional(df)
    df = analisar_rotacao_minima_para_repeticao(df)
    df = analisar_simetria_mirror_diagonal(df)

    # --- 3. Padrões Místicos e Arquetípicos ---
    df = analisar_score_magic_square(df)
    df = analisar_score_arquetipo_yinyang(df)

    # --- 4. Fractalidade e Complexidade ---
    df = analisar_fractal_power_index(df)
    df = analisar_curva_simbolica_l_system(df) # Chamada com 'l' minúsculo

    # --- 5. Padrões por Dia da Semana e Influências Cósmicas (Ajustado) ---
    # Passa day_stats para as funções que precisam
    df = analisar_padrao_terca_paridade(df, day_stats)
    df = analisar_padrao_sabado_primos(df, day_stats)
    df = analisar_padrao_dia_forte_numero_x(df, day_stats)

    # --- 6. Ressonância e Campos de Energia (Metafísica) ---
    df = analisar_score_ativacao_energetica(df)
    df = analisar_campo_probabilistico_distorcido(df)
    df = analisar_polarizacao_estatica_numeros_frios(df)
    df = analisar_eco_numero_x(df)
    df = analisar_reverberacao_par_ab(df)
    df = analisar_ondulacao_ciclica_por_grupo(df)

    # --- 7. Campos de Causalidade e Conexões Ocultas ---
    df = analisar_trigger_causal_map(df)
    df = analisar_mapa_influencia_temporal(df)

    # --- 8. Dinâmica Quântica e Flutuações ---
    df = analisar_score_salto_quantico(df)
    df = analisar_entangled_trigger_field_xy(df)
    df = analisar_oscilador_bell_cascata(df)
    df = analisar_score_coerencia_padrao_lunar(df) # Requer dados lunares no DF

    # --- 9. Espaço-Tempo e Atração Temporal ---
    df = analisar_campo_magnetico_local(df)
    df = analisar_frequencia_salto_temporizado(df)
    df = analisar_linha_tempo_causal_fractal(df)

    # --- 10. Efeito Reverso / Inversão de Potenciais ---
    df = analisar_inversao_energetica_reflexiva(df)
    df = analisar_ponto_de_colapso_psi(df)

    # --- 11. Dinâmica Energética do Prêmio ---
    df = analisar_frequencia_energetica_acelerada(df)
    df = analisar_campo_entropico_resistente(df)

    # --- 12. Simbolismo Espelhado e Oculto ---
    df = analisar_reflexo_digital_mistico(df)
    df = analisar_cruzamento_phi_espacial(df)

    # --- 13. Métrica “Espelho Temporal” NIE Style ---
    df = analisar_efeito_espelho_concurso(df)

    # Salvar o DataFrame final atualizado com TODAS as novas features
    logging.info(f"💾 Salvando DataFrame final com todas as features avançadas/metafísicas em: {ARQUIVO_DADOS_PROCESSADOS}")
    try:
        df.to_pickle(ARQUIVO_DADOS_PROCESSADOS)
        logging.info("✅ DataFrame final salvo com sucesso.")
    except Exception as e:
        logging.error(f"❌ Erro ao salvar o DataFrame final: {e}")

    # Gerar relatórios
    gerar_relatorios_metafisicos(df, PASTA_AVANCADA_METAFISICA)

    logging.info("\n" + "="*70)
    logging.info("🎉 Análise Estrutural Avançada e Metafísica CONCLUÍDA!")
    logging.info("="*70 + "\n")

if __name__ == "__main__":
    main()
