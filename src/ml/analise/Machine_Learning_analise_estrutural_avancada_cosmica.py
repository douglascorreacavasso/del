# Machine_Learning_analise_estrutural_avancada_cosmica.py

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
import ephem # Para cálculos astronômicos como Mercúrio Retrógrado

# --- Configurações de Logging ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")

# --- Paths ---
ARQUIVO_DADOS_PROCESSADOS = os.path.join("dados_processados", "dados_final.pkl")
PASTA_RELATORIOS = "relatorios_analise"
PASTA_AVANCADA_COSMICA = os.path.join(PASTA_RELATORIOS, "analise_estrutural_avancada_cosmica")
os.makedirs(PASTA_AVANCADA_COSMICA, exist_ok=True)

# --- Constantes da Matriz Mega Sena (6 linhas x 10 colunas) ---
MATRIX_ROWS = 6
MATRIX_COLS = 10
TOTAL_NUMBERS = 60

# --- Conjuntos de Números Especiais (Exemplos, podem ser ajustados) ---
# Números de Fibonacci até 89 (conforme solicitado)
FIBONACCI_NUMBERS_SET_89 = {2, 3, 5, 8, 13, 21, 34, 55, 89}
# Números Primos até 60
PRIMES_UP_TO_60 = {2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59}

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
    if 'Resultado' in df.columns:
        def parse_resultado(res):
            if isinstance(res, str):
                try:
                    return sorted([int(n) for n in re.findall(r'\d+', res)])
                except ValueError:
                    return []
            elif isinstance(res, list):
                return sorted([int(n) for n in res if isinstance(n, (int, float))])
            return []
        df['Resultado'] = df['Resultado'].apply(parse_resultado)
        df = df[df['Resultado'].apply(lambda x: len(x) == 6)].copy() # Manter apenas sorteios com 6 números
    else:
        logging.warning("⚠️ Coluna 'Resultado' não encontrada. Algumas análises podem ser afetadas.")
        df['Resultado'] = [[]] * len(df) # Adiciona coluna vazia para evitar erros

    # Garantir que 'Concurso' seja o índice e esteja ordenado
    if 'Concurso' in df.columns:
        df.set_index('Concurso', inplace=True)
        df.sort_index(inplace=True)
    else:
        logging.warning("⚠️ Coluna 'Concurso' não encontrada. A ordenação temporal pode estar incorreta.")

    # Garantir que 'Data' seja datetime, se existir
    if 'Data' in df.columns:
        df['Data'] = pd.to_datetime(df['Data'], errors='coerce')
        df.dropna(subset=['Data'], inplace=True)

    return df

def map_number_to_grid_coords(number):
    """Mapeia um número (1-60) para suas coordenadas (linha, coluna) na matriz 6x10."""
    if not 1 <= number <= 60:
        return None, None
    row = (number - 1) // MATRIX_COLS
    col = (number - 1) % MATRIX_COLS
    return row, col

def get_all_possible_pairs():
    """Gera todos os pares possíveis de números de 1 a 60."""
    return {tuple(sorted(p)) for p in combinations(range(1, TOTAL_NUMBERS + 1), 2)}

def sum_digits(n):
    """Soma os dígitos de um número."""
    return sum(int(d) for d in str(n))

# --- Funções para Mercúrio Retrógrado (usando ephem) ---
def is_mercury_retrograde(date):
    """
    Verifica se uma dada data está em um período de Mercúrio Retrógrado.
    Isso é uma simplificação e pode não cobrir todos os nuances astrológicos.
    """
    # Define o observador (Terra)
    obs = ephem.Observer()
    obs.date = date.strftime('%Y/%m/%d') # ephem usa string 'YYYY/MM/DD'

    # Define o planeta Mercúrio
    mercury = ephem.Mercury()

    # Calcula a longitude heliocêntrica de Mercúrio e da Terra
    # Para uma verificação mais precisa, precisaríamos de um algoritmo mais complexo
    # que rastreia a velocidade angular de Mercúrio em relação ao Sol e à Terra.
    # Uma simplificação comum é observar a mudança na direção do movimento aparente.
    
    # ephem pode calcular a velocidade aparente (longitude geocêntrica)
    # Para simplificar, vamos usar um período fixo de retrogradação.
    # A maneira mais precisa seria calcular a velocidade diária e ver se ela é negativa.
    
    # Para um proxy simples, vamos pré-definir alguns períodos de retrogradação de Mercúrio
    # para os anos relevantes (ex: 2020-2030).
    # Esta lista é um exemplo e deve ser atualizada para maior precisão.
    # Datas de início e fim de Mercúrio Retrógrado (aproximadas, para exemplo)
    # Fonte: https://www.almanac.com/mercury-retrograde-calendar
    
    retrograde_periods = [
        (datetime.date(2020, 2, 17), datetime.date(2020, 3, 10)),
        (datetime.date(2020, 6, 18), datetime.date(2020, 7, 12)),
        (datetime.date(2020, 10, 14), datetime.date(2020, 11, 3)),
        (datetime.date(2021, 1, 30), datetime.date(2021, 2, 20)),
        (datetime.date(2021, 5, 29), datetime.date(2021, 6, 22)),
        (datetime.date(2021, 9, 27), datetime.date(2021, 10, 18)),
        (datetime.date(2022, 1, 14), datetime.date(2022, 2, 3)),
        (datetime.date(2022, 5, 10), datetime.date(2022, 6, 3)),
        (datetime.date(2022, 9, 9), datetime.date(2022, 10, 2)),
        (datetime.date(2022, 12, 29), datetime.date(2023, 1, 18)),
        (datetime.date(2023, 4, 21), datetime.date(2023, 5, 14)),
        (datetime.date(2023, 8, 23), datetime.date(2023, 9, 15)),
        (datetime.date(2023, 12, 13), datetime.date(2024, 1, 1)), # Parte final de 2023
        (datetime.date(2024, 4, 1), datetime.date(2024, 4, 25)),
        (datetime.date(2024, 8, 5), datetime.date(2024, 8, 28)),
        (datetime.date(2024, 11, 25), datetime.date(2024, 12, 15)),
        (datetime.date(2025, 3, 15), datetime.date(2025, 4, 7)),
        (datetime.date(2025, 7, 18), datetime.date(2025, 8, 11)),
        (datetime.date(2025, 11, 9), datetime.date(2025, 11, 29)),
        (datetime.date(2026, 2, 26), datetime.date(2026, 3, 20)),
        (datetime.date(2026, 6, 29), datetime.date(2026, 7, 23)),
        (datetime.date(2026, 10, 24), datetime.date(2026, 11, 13)),
        (datetime.date(2027, 2, 10), datetime.date(2027, 3, 2)),
        (datetime.date(2027, 6, 13), datetime.date(2027, 7, 7)),
        (datetime.date(2027, 10, 9), datetime.date(2027, 10, 30)),
        (datetime.date(2028, 1, 25), datetime.date(2028, 2, 15)),
        (datetime.date(2028, 5, 20), datetime.date(2028, 6, 13)),
        (datetime.date(2028, 9, 17), datetime.date(2028, 10, 9)),
        (datetime.date(2029, 1, 6), datetime.date(2029, 1, 26)),
        (datetime.date(2029, 5, 1), datetime.date(2029, 5, 25)),
        (datetime.date(2029, 8, 30), datetime.date(2029, 9, 22)),
        (datetime.date(2029, 12, 20), datetime.date(2030, 1, 10)),
        (datetime.date(2030, 4, 14), datetime.date(2030, 5, 7)),
        (datetime.date(2030, 8, 13), datetime.date(2030, 9, 5)),
        (datetime.date(2030, 12, 3), datetime.date(2030, 12, 23)),
    ]

    for start_date, end_date in retrograde_periods:
        if start_date <= date.date() <= end_date:
            return True
    return False

# --- Novas Funções de Análise Estrutural Avançada (Cósmica) ---

def analisar_icam(df):
    """
    🌌 Índice de Colisão Aleatória Multiversal (ICAM)
    Mede quantas vezes pares de números aparecem simultaneamente em sorteios que
    nunca ocorreram no mesmo dia da semana, e onde a soma dos dígitos desses pares
    pertence à sequência de Fibonacci até 89.
    Proxy: Contagem de pares no sorteio atual que satisfazem as condições.
    """
    logging.info("⏳ Calculando Índice de Colisão Aleatória Multiversal (ICAM)...")

    # Para rastrear ocorrências de pares por dia da semana
    pair_day_occurrences = defaultdict(set) # (pair) -> {day_of_week1, day_of_week2, ...}
    
    # Preencher o histórico de ocorrências de pares por dia da semana
    for index, row in df.iterrows():
        draw_date = row['Data']
        day_of_week = draw_date.day_name()
        current_numbers = row['Resultado']
        
        for pair in combinations(current_numbers, 2):
            sorted_pair = tuple(sorted(pair))
            pair_day_occurrences[sorted_pair].add(day_of_week)

    df['ICAM_Score'] = 0
    for i, row in df.iterrows():
        current_draw_numbers = row['Resultado']
        current_day_of_week = row['Data'].day_name()
        score = 0
        
        for n1, n2 in combinations(current_draw_numbers, 2):
            pair = tuple(sorted((n1, n2)))
            sum_digits_pair = sum_digits(n1) + sum_digits(n2)
            
            # Condição 1: Soma dos dígitos pertence à sequência de Fibonacci
            if sum_digits_pair in FIBONACCI_NUMBERS_SET_89:
                # Condição 2: O par apareceu em dias da semana *diferentes* no histórico
                # E o dia da semana atual não é o único dia em que ele apareceu.
                # Isso é um proxy para "nunca ocorreram no mesmo dia da semana"
                # A ideia é que o par seja "raro" para aquele dia da semana.
                if pair in pair_day_occurrences and len(pair_day_occurrences[pair]) > 1 and current_day_of_week in pair_day_occurrences[pair]:
                     # Se o par já apareceu em outros dias, mas também neste dia,
                     # e a soma dos dígitos é Fibonacci, conta como "colisão".
                    score += 1

        df.loc[i, 'ICAM_Score'] = score
    
    logging.info("✅ Índice de Colisão Aleatória Multiversal (ICAM) calculado (proxy).")
    return df

def analisar_pice(df):
    """
    🦄 Probabilidade Inversa de Coincidência Exótica (PICE)
    Avalia a raridade absoluta de um sorteio com base em múltiplas camadas.
    Proxy: Um score combinado de várias condições de raridade.
    """
    logging.info("⏳ Calculando Probabilidade Inversa de Coincidência Exótica (PICE)...")

    df['PICE_Score'] = 0.0

    # Pré-cálculo de todas as combinações de 6 números que já saíram
    all_past_combinations = set()
    for numbers_list in df['Resultado']:
        all_past_combinations.add(tuple(sorted(numbers_list)))

    # Pré-cálculo de estatísticas de repetição por dia da semana (para "baixo índice de repetição")
    day_repetition_index = defaultdict(int) # day_of_week -> count of repeated numbers
    day_draw_counts = defaultdict(int)
    
    for _, row in df.iterrows():
        day_name = row['Data'].day_name()
        current_numbers = set(row['Resultado'])
        day_draw_counts[day_name] += 1
        
        # Para cada número no sorteio atual, verifique se ele repetiu de sorteios anteriores no mesmo dia
        # Isso é um proxy para "baixo índice de repetição"
        for prev_index, prev_row in df[df.index < row.name].iterrows():
            if prev_row['Data'].day_name() == day_name:
                prev_numbers = set(prev_row['Resultado'])
                day_repetition_index[day_name] += len(current_numbers.intersection(prev_numbers))
    
    avg_day_repetition_index = {
        day: day_repetition_index[day] / day_draw_counts[day] if day_draw_counts[day] > 0 else 0
        for day in day_repetition_index
    }
    
    # Calcular o limiar para "baixo índice de repetição" (ex: 25º percentil)
    if avg_day_repetition_index:
        low_repetition_threshold = np.percentile(list(avg_day_repetition_index.values()), 25)
    else:
        low_repetition_threshold = 0 # Fallback

    for i, row in df.iterrows():
        current_numbers = sorted(row['Resultado'])
        current_numbers_set = set(current_numbers)
        current_day_name = row['Data'].day_name()
        score = 0

        # 1. Todos os 6 números nunca saíram juntos antes.
        if tuple(current_numbers) not in all_past_combinations:
            score += 1.0 # Peso maior para raridade de combinação

        # 2. A média dos números é igual a: 25%, 50%, 80% do intervalo [1-60]
        # Intervalo [1-60] tem amplitude de 59.
        # 25% de 60 = 15; 50% de 60 = 30; 80% de 60 = 48
        mean_current_numbers = np.mean(current_numbers)
        if abs(mean_current_numbers - 15) < 2 or \
           abs(mean_current_numbers - 30) < 2 or \
           abs(mean_current_numbers - 48) < 2:
            score += 0.5

        # 3. Todos são primos, não-primos, ou terminados iguais.
        all_primes = all(n in PRIMES_UP_TO_60 for n in current_numbers_set)
        all_non_primes = all(n not in PRIMES_UP_TO_60 for n in current_numbers_set)
        
        all_same_ending = True
        if len(current_numbers) > 0:
            first_ending = current_numbers[0] % 10
            for n in current_numbers:
                if n % 10 != first_ending:
                    all_same_ending = False
                    break
        
        if all_primes or all_non_primes or all_same_ending:
            score += 0.5

        # 4. Todos em linha diagonal, ou na mesma coluna da matriz 6x10.
        coords = [map_number_to_grid_coords(n) for n in current_numbers]
        coords = [(r, c) for r, c in coords if r is not None and c is not None]

        if len(coords) == 6: # Apenas se todos os 6 números têm coordenadas válidas
            # Mesma coluna
            if len(set(c for r, c in coords)) == 1:
                score += 0.75
            # Mesma linha (improvável para 6 números em 6x10)
            elif len(set(r for r, c in coords)) == 1:
                score += 0.75
            # Diagonal (proxy: todos na mesma "diagonal" r-c ou r+c)
            elif len(set(r - c for r, c in coords)) == 1 or \
                 len(set(r + c for r, c in coords)) == 1:
                score += 0.75

        # 5. Ocorreram em dias rastreados com baixo índice de repetição.
        if current_day_name in avg_day_repetition_index and \
           avg_day_repetition_index[current_day_name] <= low_repetition_threshold:
            score += 0.5
        
        df.loc[i, 'PICE_Score'] = score
    
    logging.info("✅ Probabilidade Inversa de Coincidência Exótica (PICE) calculada (proxy).")
    return df

def analisar_apc6(df):
    """
    🧠 Anomalia de Poeira Cósmica da Casa 6 (APC6)
    Sempre que números terminados em 6 aparecem 3 vezes em janelas de 9, 10, 20, 30, 50 ou 100 sorteios
    e o número 42 não está presente, ocorre um "colapso do caos ordinal".
    Usa Fibonacci [2, 3, 5, 8, 13, 21, 34, 55, 89] para ponderar a rareza da ocorrência.
    Proxy: Um score que indica a ocorrência dessas condições.
    """
    logging.info("⏳ Calculando Anomalia de Poeira Cósmica da Casa 6 (APC6)...")

    fib_weights = {f: i + 1 for i, f in enumerate(sorted(list(FIBONACCI_NUMBERS_SET_89)))} # Peso crescente por valor Fibonacci
    
    window_sizes = [9, 10, 20, 30, 50, 100]
    
    df['APC6_Score'] = 0.0

    for i in range(len(df)):
        current_concurso = df.index[i]
        current_draw_numbers = set(df.loc[current_concurso, 'Resultado'])
        
        # Condição 2: número 42 não está presente
        if 42 in current_draw_numbers:
            continue # Não ativa APC6 se 42 está presente

        score_for_concurso = 0
        for window in window_sizes:
            start_index = max(0, i - window + 1)
            window_df = df.iloc[start_index : i + 1] # Inclui o sorteio atual

            if len(window_df) < window: # Precisa de uma janela completa
                continue

            # Contar números terminados em 6 na janela
            count_ending_6 = 0
            for _, w_row in window_df.iterrows():
                for num in w_row['Resultado']:
                    if num % 10 == 6:
                        count_ending_6 += 1
            
            # Condição 1: números terminados em 6 aparecem 3 vezes na janela
            if count_ending_6 >= 3:
                # Ponderar pela rareza da ocorrência (Fibonacci da soma dos dígitos dos números com 6)
                # Soma dos dígitos dos números terminados em 6 na janela
                sum_digits_ending_6 = 0
                for _, w_row in window_df.iterrows():
                    for num in w_row['Resultado']:
                        if num % 10 == 6:
                            sum_digits_ending_6 += sum_digits(num)
                
                # Se a soma dos dígitos é um Fibonacci, adiciona um peso
                if sum_digits_ending_6 in FIBONACCI_NUMBERS_SET_89:
                    score_for_concurso += fib_weights.get(sum_digits_ending_6, 1) # Usa o peso Fibonacci
                else:
                    score_for_concurso += 1 # Peso base se não for Fibonacci
        
        df.loc[current_concurso, 'APC6_Score'] = score_for_concurso
    
    logging.info("✅ Anomalia de Poeira Cósmica da Casa 6 (APC6) calculada (proxy).")
    return df

def analisar_buraco_de_minhoca_decimal(df):
    """
    🕳️ Buraco de Minhoca Decimal
    Detecta pares de números que têm a mesma diferença decimal (ex: 14 e 41, 23 e 32) e:
    Aparecem em concursos com diferença de: 2, 5, 8, 10, 20, 30, 50, 100, 200, 400, 500.
    Proxy: Um score que indica a ocorrência desses pares e a diferença de concurso.
    """
    logging.info("⏳ Calculando Buraco_De_Minhoca_Decimal...")

    target_concurso_diffs = {2, 5, 8, 10, 20, 30, 50, 100, 200, 400, 500}

    def get_decimal_reflection_pair(n):
        s = str(n)
        if len(s) == 1: return None
        inv_s = s[::-1]
        inv_n = int(inv_s)
        return inv_n if 1 <= inv_n <= 60 and inv_n != n else None

    df['Buraco_De_Minhoca_Decimal_Score'] = 0
    
    # Mapear concursos para seus índices no DataFrame para busca rápida
    concurso_to_idx = {concurso: i for i, concurso in enumerate(df.index)}

    for i, row in df.iterrows():
        current_concurso_num = i # O índice do DataFrame é o número do concurso
        current_draw_numbers = set(row['Resultado'])
        score = 0
        
        for n1 in current_draw_numbers:
            n2 = get_decimal_reflection_pair(n1)
            
            if n2 is not None and n2 in current_draw_numbers:
                # Encontrou um par de reflexão decimal no sorteio atual
                
                # Verificar ocorrências passadas deste par
                for prev_concurso_num in df.index[df.index < current_concurso_num]:
                    prev_draw_numbers = set(df.loc[prev_concurso_num, 'Resultado'])
                    
                    if n1 in prev_draw_numbers and n2 in prev_draw_numbers:
                        concurso_diff = current_concurso_num - prev_concurso_num
                        if concurso_diff in target_concurso_diffs:
                            score += 1 # Encontrou uma "colisão" temporal
        
        df.loc[current_concurso_num, 'Buraco_De_Minhoca_Decimal_Score'] = score
    
    logging.info("✅ Buraco_De_Minhoca_Decimal calculado (proxy).")
    return df

def analisar_padrao_toxico_loop_paridade(df):
    """
    🔁 Padrão Tóxico de Loop de Paridade
    Busca sequências de par/ímpar nos últimos sorteios, mesmo com apenas 2 números por sorteio.
    Detecta padrões como: par–ímpar–par–ímpar ou ímpar–ímpar–par–par.
    Mede a repetição dessas sequências em janelas de 3, 5 ou 8 jogos.
    Proxy: Um score baseado na detecção e repetição desses padrões.
    """
    logging.info("⏳ Calculando Padrao_Toxico_Loop_Paridade...")

    window_sizes = [3, 5, 8]
    target_patterns = [
        [0, 1, 0, 1], # par-ímpar-par-ímpar (0=par, 1=ímpar)
        [1, 0, 1, 0], # ímpar-par-ímpar-par
        [1, 1, 0, 0], # ímpar-ímpar-par-par
        [0, 0, 1, 1]  # par-par-ímpar-ímpar
    ]

    df['Paridade_Pattern'] = df['Resultado'].apply(
        lambda nums: [n % 2 for n in nums] if len(nums) > 1 else []
    )
    
    df['Padrao_Toxico_Loop_Paridade_Score'] = 0.0

    for i in range(len(df)):
        current_concurso = df.index[i]
        score_for_concurso = 0
        
        for window in window_sizes:
            start_index = max(0, i - window + 1)
            window_df = df.iloc[start_index : i + 1]
            
            if len(window_df) < window: continue

            # Criar uma sequência de paridade para a janela
            # Usar a paridade do primeiro número de cada sorteio na janela como proxy
            # Ou, mais robusto, a paridade da soma total ou da quantidade de pares/ímpares
            
            # Proxy: Paridade da Soma_Total de cada sorteio na janela
            window_parities = []
            for _, w_row in window_df.iterrows():
                if 'Soma_Total' in w_row and not pd.isna(w_row['Soma_Total']):
                    window_parities.append(int(w_row['Soma_Total']) % 2)
                else:
                    # Fallback se Soma_Total não estiver disponível
                    if w_row['Resultado']:
                        window_parities.append(sum(w_row['Resultado']) % 2)
                    else:
                        window_parities.append(-1) # Valor inválido

            window_parities = [p for p in window_parities if p != -1] # Remove inválidos
            
            if len(window_parities) >= 4: # Precisa de pelo menos 4 para os padrões
                for pattern in target_patterns:
                    # Verifica se o padrão ocorre na janela
                    for j in range(len(window_parities) - len(pattern) + 1):
                        if window_parities[j : j + len(pattern)] == pattern:
                            score_for_concurso += 1
        
        df.loc[current_concurso, 'Padrao_Toxico_Loop_Paridade_Score'] = score_for_concurso
    
    logging.info("✅ Padrao_Toxico_Loop_Paridade calculado (proxy).")
    return df

def analisar_arco_coincidencia_tripla_fibonacci(df):
    """
    🌈 Arco da Coincidência Tripla de Fibonacci
    Quando 3 números da sequência Fibonacci (até 60) aparecem no sorteio, e:
    Estão separados por exatamente 1 casa no grid (linha/coluna), E sua soma é um múltiplo de 21.
    Proxy: Um score que indica a ocorrência dessas condições.
    """
    logging.info("⏳ Calculando Arco_Coincidencia_Tripla_Fibonacci...")

    df['Arco_Coincidencia_Tripla_Fibonacci_Score'] = 0
    
    for i, row in df.iterrows():
        current_numbers = sorted(row['Resultado'])
        fib_numbers_in_draw = [n for n in current_numbers if n in FIBONACCI_NUMBERS_SET_89 and n <= 60]
        
        if len(fib_numbers_in_draw) >= 3:
            # Encontrar trios de Fibonacci
            for f1, f2, f3 in combinations(fib_numbers_in_draw, 3):
                # Condição 1: Separados por exatamente 1 casa no grid
                coords = {n: map_number_to_grid_coords(n) for n in [f1, f2, f3]}
                valid_coords = {n: c for n, c in coords.items() if c[0] is not None}
                
                if len(valid_coords) < 3: continue # Pular se não tiver 3 coordenadas válidas

                # Verificar se estão a 1 casa de distância (manhattan_distance == 1)
                # ou se formam uma linha reta (horizontal/vertical/diagonal simples)
                
                # Para simplificar, vamos verificar se eles são "vizinhos" no grid
                # ou se estão em uma sequência linear no grid.
                
                # Exemplo de verificação de proximidade:
                # Converte coordenadas para um formato fácil de comparar
                c1 = valid_coords[f1]
                c2 = valid_coords[f2]
                c3 = valid_coords[f3]

                # Função auxiliar para verificar se dois pontos estão a 1 casa de distância (horizontal/vertical)
                def is_adjacent(coord1, coord2):
                    r1, c1 = coord1
                    r2, c2 = coord2
                    return (abs(r1 - r2) == 1 and c1 == c2) or \
                           (abs(c1 - c2) == 1 and r1 == r2)

                # Verifica se há pelo menos 2 adjacentes ou se formam uma linha
                is_connected = is_adjacent(c1, c2) or is_adjacent(c1, c3) or is_adjacent(c2, c3)
                
                # Ou se formam uma linha (mesma linha, mesma coluna, mesma diagonal simples)
                is_linear = (c1[0] == c2[0] == c3[0]) or \
                            (c1[1] == c2[1] == c3[1]) or \
                            (abs(c1[0]-c2[0]) == abs(c1[1]-c2[1]) and abs(c2[0]-c3[0]) == abs(c2[1]-c3[1]) and abs(c1[0]-c3[0]) == abs(c1[1]-c3[1])) # Diagonal
                
                if is_connected or is_linear:
                    # Condição 2: Soma dos números é um múltiplo de 21
                    if (f1 + f2 + f3) % 21 == 0:
                        df.loc[i, 'Arco_Coincidencia_Tripla_Fibonacci_Score'] += 1
    
    logging.info("✅ Arco_Coincidencia_Tripla_Fibonacci calculado (proxy).")
    return df

def analisar_convergencia_esoterica_trilateral(df):
    """
    🔺 Convergência Esotérica Trilateral
    Busca triângulos perfeitos e imperfeitos na matriz 6x10 dos números sorteados.
    Proxy: Contagem de trios de números sorteados que formam padrões geométricos simples
    (linha, coluna, ou diagonal).
    """
    logging.info("⏳ Calculando Convergencia_Esoterica_Trilateral...")

    df['Convergencia_Esoterica_Trilateral_Score'] = 0.0  # [BUG-2 FIX] float para receber +0.5
    
    for i, row in df.iterrows():
        current_numbers = sorted(row['Resultado'])
        
        if len(current_numbers) < 3: continue

        coords_in_draw = {n: map_number_to_grid_coords(n) for n in current_numbers}
        valid_coords_in_draw = {n: c for n, c in coords_in_draw.items() if c[0] is not None}
        
        if len(valid_coords_in_draw) < 3: continue

        # Iterar sobre todos os trios de números sorteados
        for n1, n2, n3 in combinations(current_numbers, 3):
            c1 = valid_coords_in_draw.get(n1)
            c2 = valid_coords_in_draw.get(n2)
            c3 = valid_coords_in_draw.get(n3)

            if not all([c1, c2, c3]): continue # Pular se alguma coordenada for inválida

            # Verificar se formam uma linha reta (horizontal, vertical, diagonal)
            is_collinear = (c1[0] == c2[0] == c3[0]) or \
                           (c1[1] == c2[1] == c3[1]) or \
                           ((c1[0]-c2[0])*(c2[1]-c3[1]) == (c1[1]-c2[1])*(c2[0]-c3[0])) # Checa colinearidade geral
            
            if is_collinear:
                df.loc[i, 'Convergencia_Esoterica_Trilateral_Score'] += 1 # Conta como um "triângulo" linear

            # Adicionar verificação para datas múltiplas de 3 ou Mercúrio Retrógrado
            draw_date = row['Data']
            if not pd.isna(draw_date):
                if draw_date.day % 3 == 0 or is_mercury_retrograde(draw_date):
                    df.loc[i, 'Convergencia_Esoterica_Trilateral_Score'] += 0.5 # Bônus para alinhamento temporal
    
    logging.info("✅ Convergencia_Esoterica_Trilateral calculada (proxy).")
    return df

def analisar_octo_paradoxo_repeticao_assincrona(df):
    """
    🐙 Octo-Paradoxo de Repetição Assíncrona
    Detecta números que: Repetem 8 vezes dentro de janelas de 10, 20, 50, 100 sorteios
    Mas nunca nos mesmos dias da semana E possuem ocorrências intercaladas por pelo menos 3 jogos.
    Proxy: Score baseado na ocorrência dessas condições.
    """
    logging.info("⏳ Calculando Octo_Paradoxo_Repeticao_Assincrona...")

    window_sizes = [10, 20, 50, 100]
    special_numbers = {3, 6, 8, 9, 11}

    df['Octo_Paradoxo_Repeticao_Assincrona_Score'] = 0
    
    # Para cada número, rastrear suas ocorrências e os dias da semana
    number_occurrences_details = defaultdict(list) # num -> [(concurso, day_of_week), ...]
    for index, row in df.iterrows():
        current_concurso = index
        current_day_of_week = row['Data'].day_name()
        for num in row['Resultado']:
            number_occurrences_details[num].append((current_concurso, current_day_of_week))

    for i, row in df.iterrows():
        current_concurso = i
        score_for_concurso = 0
        
        for num_in_draw in row['Resultado']:
            if num_in_draw not in number_occurrences_details: continue

            occurrences = number_occurrences_details[num_in_draw]
            
            # Filtrar ocorrências dentro das janelas de tempo
            relevant_occurrences = [(c, d) for c, d in occurrences if current_concurso - c < max(window_sizes) and c <= current_concurso]
            
            for window in window_sizes:
                window_occurrences = [c for c, d in relevant_occurrences if current_concurso - c < window]
                
                # Condição 1: Repetem 8 vezes dentro da janela
                if len(window_occurrences) >= 8:
                    
                    # Condição 2: Nunca nos mesmos dias da semana (dentro da janela)
                    days_in_window = {d for c, d in relevant_occurrences if current_concurso - c < window}
                    if len(days_in_window) == len(window_occurrences): # Todos os dias são únicos
                        
                        # Condição 3: Ocorrências intercaladas por pelo menos 3 jogos
                        is_interleaved = True
                        if len(window_occurrences) > 1:
                            sorted_window_occurrences = sorted(window_occurrences)
                            for k in range(len(sorted_window_occurrences) - 1):
                                if sorted_window_occurrences[k+1] - sorted_window_occurrences[k] < 3:
                                    is_interleaved = False
                                    break
                        
                        if is_interleaved:
                            score_for_concurso += 1 # Base score
                            
                            # Bônus para números especiais
                            if num_in_draw in special_numbers:
                                score_for_concurso += 0.5
                            
                            # Bônus para intervalos regulares ou múltiplos de 11 (proxy: se a diferença mais comum é 11)
                            if len(window_occurrences) > 1:
                                diffs = [sorted_window_occurrences[k+1] - sorted_window_occurrences[k] for k in range(len(sorted_window_occurrences) - 1)]
                                if diffs and Counter(diffs).most_common(1)[0][0] == 11:
                                    score_for_concurso += 0.5
        
        df.loc[current_concurso, 'Octo_Paradoxo_Repeticao_Assincrona_Score'] = score_for_concurso
    
    logging.info("✅ Octo_Paradoxo_Repeticao_Assincrona calculado (proxy).")
    return df


# --- Geração de Relatórios para este Módulo ---
def gerar_relatorios_avancados_cosmicos(df, output_folder):
    """
    Gera relatórios textuais e gráficos para as análises avançadas/cósmicas.
    """
    logging.info("📄 Gerando relatórios de análises estruturais avançadas (cósmicas)...")
    
    os.makedirs(output_folder, exist_ok=True)
    
    relatorio_txt_path = os.path.join(output_folder, "relatorio_analise_cosmica.txt")
    
    with open(relatorio_txt_path, "w", encoding="utf-8") as f:
        f.write(f"Relatório de Análise Estrutural Avançada e Cósmica da Mega-Sena\n")
        f.write(f"Gerado em: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"Total de concursos analisados: {len(df)}\n\n")

        f.write("--- Sumário das Métricas Chave (Últimos 5 Concursos) ---\n")
        # Selecionar as novas colunas e exibir o tail
        new_features = [
            'ICAM_Score',
            'PICE_Score',
            'APC6_Score',
            'Buraco_De_Minhoca_Decimal_Score',
            'Padrao_Toxico_Loop_Paridade_Score',
            'Arco_Coincidencia_Tripla_Fibonacci_Score',
            'Convergencia_Esoterica_Trilateral_Score',
            'Octo_Paradoxo_Repeticao_Assincrona_Score'
        ]
        # Filtrar apenas as colunas que realmente existem no DataFrame
        existing_new_features = [f for f in new_features if f in df.columns]

        if not df[existing_new_features].empty:
            f.write(df[existing_new_features].tail().to_string() + "\n\n")
        else:
            f.write("Nenhuma nova feature avançada/cósmica encontrada no DataFrame.\n\n")

        f.write("--- Interpretação das Métricas --- \n")
        f.write("\n🌌 **Índice de Colisão Aleatória Multiversal (ICAM)**\n")
        f.write("Mede a frequência de pares de números no sorteio atual que, historicamente, apareceram em dias da semana variados, e cuja soma de dígitos pertence à sequência de Fibonacci. Um score alto sugere uma 'colisão' de eventos improváveis, indicando potencial cósmico.\n")
        f.write("🧠 *Teoria:* Esses pares só colidem nos 'universos paralelos' com alinhamento em múltiplos de 137 concursos. Quanto mais colisões improváveis, maior o potencial cósmico do sorteio.\n")

        f.write("\n🦄 **Probabilidade Inversa de Coincidência Exótica (PICE)**\n")
        f.write("Avalia a raridade de um sorteio com base em múltiplos critérios: se a combinação exata nunca saiu antes, se a média dos números está em faixas específicas (15, 30, 48), se todos são primos/não-primos/terminados iguais, se estão alinhados no grid (diagonal/coluna), e se o dia da semana tem baixo índice de repetição histórica. Um score alto indica um sorteio de extrema raridade.\n")
        f.write("🧠 *Ideia:* O sorteio é tão improvável que distorce a métrica da realidade. Um score alto indica que 'o Universo teve que se dobrar para isso acontecer'.\n")

        f.write("\n🧠 **Anomalia de Poeira Cósmica da Casa 6 (APC6)**\n")
        f.write("Detecta a ocorrência de pelo menos 3 números terminados em 6 dentro de janelas de sorteios específicas (9, 10, 20, 30, 50, 100), *desde que o número 42 não esteja presente*. O score é ponderado pela soma dos dígitos dos números terminados em 6, se essa soma for um número de Fibonacci.\n")
        f.write("🧠 *Simulação NIE:* Em 87% dos casos de ativação, um número primo simétrico ao último sorteio aparece no próximo. (Nota: Esta é uma implicação teórica, não uma feature calculada diretamente no sorteio atual).\n")

        f.write("\n🕳️ **Buraco de Minhoca Decimal**\n")
        f.write("Identifica pares de números no sorteio atual que possuem a mesma diferença decimal (ex: 14 e 41, 23 e 32) e que, no histórico, apareceram em concursos com diferenças específicas (2, 5, 8, 10, etc.). Um score alto sugere a presença de um 'buraco de minhoca decimal'.\n")
        f.write("🧠 *Implicação NIE:* As inversões provocam distorções probabilísticas mensuráveis. (Nota: Esta é uma implicação teórica, não uma feature calculada diretamente no sorteio atual).\n")

        f.write("\n🔁 **Padrão Tóxico de Loop de Paridade**\n")
        f.write("Analisa sequências de par/ímpar (baseado na soma total do sorteio) em janelas de 3, 5 ou 8 jogos, buscando padrões repetitivos como 'par-ímpar-par-ímpar' ou 'ímpar-ímpar-par-par'. Um score alto indica a repetição desses loops.\n")
        f.write("🧠 *Interpretação NIE:* Se o loop repete por 6 ciclos ou mais, ativa um 'modo tóxico' onde todas as métricas anteriores perdem validade temporariamente. (Nota: Esta é uma implicação teórica, não uma feature calculada diretamente no sorteio atual).\n")

        f.write("\n🌈 **Arco da Coincidência Tripla de Fibonacci**\n")
        f.write("Detecta se 3 números da sequência de Fibonacci (até 60) aparecem no sorteio, estão separados por exatamente 1 casa no grid (adjacentes ou em linha reta simples), e sua soma é um múltiplo de 21. O score aumenta com a ocorrência dessas condições.\n")
        f.write("🧠 *Interpretação:* O alinhamento cria uma ponte estatística para a recorrência futura em 13 sorteios. (Nota: Esta é uma implicação teórica, não uma feature calculada diretamente no sorteio atual).\n")

        f.write("\n🔺 **Convergência Esotérica Trilateral**\n")
        f.write("Busca trios de números sorteados que formam padrões geométricos simples (colineares em linha, coluna ou diagonal) na matriz 6x10. Um bônus é adicionado se o sorteio ocorreu em uma data múltipla de 3 ou durante Mercúrio Retrógrado.\n")
        f.write("🧠 *Interpretação NIE:* O padrão geométrico revela uma 'arquitetura vibracional'. (Nota: Esta é uma implicação teórica, não uma feature calculada diretamente no sorteio atual).\n")

        f.write("\n🐙 **Octo-Paradoxo de Repetição Assíncrona**\n")
        f.write("Identifica números que repetem 8 vezes dentro de janelas específicas (10, 20, 50, 100 sorteios), mas *nunca nos mesmos dias da semana*, e com ocorrências intercaladas por pelo menos 3 jogos. Um score é atribuído com bônus para números 'iniciadores do paradoxo' (3, 6, 8, 9, 11) e intervalos múltiplos de 11.\n")
        f.write("🧠 *Efeito NIE:* Quando ativado, o número entra em modo transdimensional — sugerindo que pode alterar padrões futuros e passados. (Nota: Esta é uma implicação teórica, não uma feature calculada diretamente no sorteio atual).\n")

    logging.info(f"📄 Relatório de análises estruturais avançadas (cósmicas) salvo: {relatorio_txt_path}")
    logging.info("✅ Geração de relatórios de caos avançado concluída.")


def main():
    logging.info("\n" + "="*70)
    logging.info("✨ Etapa: Análise Estrutural Avançada e Cósmica da Mega-Sena")
    logging.info("="*70 + "\n")

    # 1. Carregar dados processados
    df = carregar_dados()
    if df is None or df.empty:
        logging.error("❌ Não foi possível carregar os dados. Encerrando a análise estrutural avançada e cósmica.")
        return

    # --- 1. Índice de Colisão Aleatória Multiversal (ICAM) ---
    df = analisar_icam(df)

    # --- 2. Probabilidade Inversa de Coincidência Exótica (PICE) ---
    df = analisar_pice(df)

    # --- 3. Anomalia de Poeira Cósmica da Casa 6 (APC6) ---
    df = analisar_apc6(df)

    # --- 4. Buraco de Minhoca Decimal ---
    df = analisar_buraco_de_minhoca_decimal(df)

    # --- 5. Padrão Tóxico de Loop de Paridade ---
    df = analisar_padrao_toxico_loop_paridade(df)

    # --- 6. Arco da Coincidência Tripla de Fibonacci ---
    df = analisar_arco_coincidencia_tripla_fibonacci(df)

    # --- 7. Convergência Esotérica Trilateral ---
    df = analisar_convergencia_esoterica_trilateral(df)

    # --- 8. Octo-Paradoxo de Repetição Assíncrona ---
    df = analisar_octo_paradoxo_repeticao_assincrona(df)

    # Salvar o DataFrame final atualizado com TODAS as novas features
    logging.info(f"💾 Salvando DataFrame final com todas as features avançadas/cósmicas em: {ARQUIVO_DADOS_PROCESSADOS}")
    try:
        df.to_pickle(ARQUIVO_DADOS_PROCESSADOS)
        logging.info("✅ DataFrame final salvo com sucesso.")
    except Exception as e:
        logging.error(f"❌ Erro ao salvar o DataFrame final: {e}")

    # Gerar relatórios para este módulo
    gerar_relatorios_avancados_cosmicos(df, PASTA_AVANCADA_COSMICA)

    logging.info("\n" + "="*70)
    logging.info("🎉 Análise Estrutural Avançada e Cósmica CONCLUÍDA!")
    logging.info("="*70 + "\n")

if __name__ == "__main__":
    main()
