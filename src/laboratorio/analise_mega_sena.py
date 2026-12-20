import pandas as pd
import numpy as np
import os
from datetime import datetime
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler
from itertools import combinations
from collections import Counter
import holidays
import ephem
import warnings
import re # Importa o módulo re para expressões regulares

# Suprimir todos os avisos (usar com cautela em produção)
warnings.filterwarnings('ignore')

# Define o nome dos arquivos Excel. ATENÇÃO: Se seu arquivo for CSV, mude a extensão para '.csv'
EXCEL_HISTORICO_FILE = os.path.join('dados_sena', 'historico_mega_sena.xlsx')
EXCEL_ANALISE_FILE = os.path.join('dados_sena', 'analise_mega_sena.xlsx')

def extrair_numeros_str(numeros_str):
    """
    Extrai uma lista de inteiros de uma string de números separados por vírgula.
    Lida com valores NaN, não-string e entradas mal formatadas.
    Retorna sempre uma lista de inteiros válidos para Mega-Sena (1 a 60).
    """
    if pd.isna(numeros_str) or not isinstance(numeros_str, str):
        return []
    
    clean_numbers = []
    # Usar regex para encontrar todos os números e ignorar caracteres não numéricos
    # Isso lida com "10, 25, 28, 36, 37, 56" ou "10 25 28 36 37 56" ou "10-25-..."
    found_numbers = re.findall(r'\d+', str(numeros_str)) 
    
    for n_str in found_numbers:
        try:
            num = int(n_str)
            if 1 <= num <= 60: # Garante que os números estão no range da Mega-Sena
                clean_numbers.append(num)
        except ValueError:
            # Ignora números que não podem ser convertidos para int
            pass
            
    # Garante que a lista tem 6 números para ser considerada válida em algumas análises
    # Se não tiver 6 números, pode indicar um sorteio incompleto ou mal formatado.
    # No entanto, a lógica de remoção de linhas vazias já lida com isso.
    # Aqui apenas garantimos que a lista é retornada, mesmo que incompleta, para que
    # a remoção posterior possa agir.
    return clean_numbers

def calcular_indicador_padrao(desvio_padrao, soma_numeros, qtd_primos):
    """
    Calcula um indicador de padrão com base no desvio padrão, soma dos números e quantidade de primos.
    """
    # Condição para "Fogo"
    if pd.isna(desvio_padrao) or pd.isna(soma_numeros) or pd.isna(qtd_primos):
        return ""

    if desvio_padrao < 15 and soma_numeros > 200:
        return "Fogo"
    # Condição para "Água"
    elif desvio_padrao > 20 and soma_numeros < 180:
        return "Água"
    # Condição para "Terra"
    elif 15 <= desvio_padrao <= 20 and 180 <= soma_numeros <= 200:
        return "Terra"
    else:
        return "Diversificado"

def calcular_estatisticas_historicas(df_processado):
    """
    Calcula estatísticas históricas, como atrasos e frequências.
    """
    print("\nCalculando estatísticas históricas...")
    # Inicializa mapas para armazenar o último concurso em que cada dezena saiu e sua frequência
    ult_sort_dez_map = {}
    freq_dezenas_map = Counter()

    # Preenche os mapas iterando sobre os sorteios em ordem cronológica
    # É crucial que df_processado esteja ordenado por 'Concurso' ou 'Data Sorteio' para isso
    for index, row in df_processado.iterrows():
        concurso_atual = row['Concurso']
        numeros_sorteados = row['Números Sorteados Lista'] # Já é uma lista de int

        if isinstance(numeros_sorteados, list) and len(numeros_sorteados) == 6:
            for dezena in numeros_sorteados:
                # Atualiza a última vez que a dezena saiu
                ult_sort_dez_map[dezena] = concurso_atual
                # Incrementa a frequência da dezena
                freq_dezenas_map[dezena] += 1
        else:
            # Log de aviso se 'Números Sorteados Lista' não for uma lista válida de 6 números
            print(f"Aviso: 'Números Sorteados Lista' inválidos para o concurso {concurso_atual}. Ignorando na contagem de frequência.")
            
    # Calcula o atraso para cada dezena em cada concurso
    atrasos_por_dezena_por_concurso = {} # {concurso: {dezena: atraso}}
    for index, row in df_processado.iterrows():
        concurso_atual = row['Concurso']
        numeros_sorteados = row['Números Sorteados Lista']
        
        atrasos_para_concurso = {}
        for dezena in range(1, 61): # Para todas as 60 dezenas
            if dezena not in numeros_sorteados:
                # Se a dezena não foi sorteada, seu atraso é o último concurso em que saiu - concurso atual + 1
                # Ou 0 se nunca saiu (ou não registrado no map)
                if dezena in ult_sort_dez_map:
                    atraso = concurso_atual - ult_sort_dez_map[dezena]
                else:
                    atraso = concurso_atual # Se nunca saiu antes, o atraso é o próprio concurso (pode ser ajustado)
            else:
                atraso = 0 # Se saiu, o atraso é 0
            atrasos_para_concurso[dezena] = atraso
        atrasos_por_dezena_por_concurso[concurso_atual] = atrasos_para_concurso

    # Adiciona colunas de atraso para cada dezena (opcional, pode ser muito grande)
    # for dezena in range(1, 61):
    #     df_processado[f'Atraso_Dezena_{dezena}'] = df_processado['Concurso'].apply(
    #         lambda c: atrasos_por_dezena_por_concurso.get(c, {}).get(dezena, np.nan)
    #     )
    
    print("Estatísticas históricas calculadas.")
    return ult_sort_dez_map, freq_dezenas_map, atrasos_por_dezena_por_concurso

def calcular_analises_historicas_gerais(df_analise, freq_dezenas_map, ult_sort_dez_map):
    """
    Calcula sumários gerais e análises históricas para serem salvas em abas separadas.
    """
    print("\nCalculando análises históricas gerais...")
    sumarios = {}

    # Sumário de Frequência de Dezenas
    df_freq_dezenas = pd.DataFrame(freq_dezenas_map.items(), columns=['Dezena', 'Frequência'])
    df_freq_dezenas = df_freq_dezenas.sort_values(by='Frequência', ascending=False).reset_index(drop=True)
    sumarios['Frequencia_Dezenas'] = df_freq_dezenas

    # Sumário de Último Sorteio de Dezenas (Atraso Atual)
    concurso_mais_recente = df_analise['Concurso'].max()
    atraso_atual_dezenas = {}
    for dezena, ultimo_concurso in ult_sort_dez_map.items():
        atraso_atual_dezenas[dezena] = concurso_mais_recente - ultimo_concurso if ultimo_concurso is not None else np.nan
    df_atraso_atual = pd.DataFrame(atraso_atual_dezenas.items(), columns=['Dezena', 'Atraso_Atual'])
    df_atraso_atual = df_atraso_atual.sort_values(by='Atraso_Atual', ascending=False).reset_index(drop=True)
    sumarios['Atraso_Atual_Dezenas'] = df_atraso_atual
    
    # Adicionando um sumário de dezenas por linha da cartela (1-10, 11-20, etc.)
    bins = [0, 10, 20, 30, 40, 50, 60]
    labels = ['1-10', '11-20', '21-30', '31-40', '41-50', '51-60']
    
    # Explodir a lista de números sorteados para que cada dezena seja uma linha
    # Garantir que 'Números Sorteados Lista' contenha apenas listas válidas
    df_temp_explode = df_analise.copy()
    df_temp_explode = df_temp_explode[df_temp_explode['Números Sorteados Lista'].apply(lambda x: isinstance(x, list) and len(x) == 6)]
    
    if not df_temp_explode.empty:
        df_dezenas_exploded = df_temp_explode.explode('Números Sorteados Lista')
        df_dezenas_exploded['Faixa'] = pd.cut(df_dezenas_exploded['Números Sorteados Lista'], bins=bins, labels=labels, right=True, include_lowest=True)
        df_faixa_frequencia = df_dezenas_exploded['Faixa'].value_counts().sort_index().reset_index()
        df_faixa_frequencia.columns = ['Faixa', 'Frequência']
        sumarios['Frequencia_Por_Faixa'] = df_faixa_frequencia
    else:
        print("Aviso: DataFrame vazio ou sem 'Números Sorteados Lista' válidos para 'Frequencia_Por_Faixa'.")
        sumarios['Frequencia_Por_Faixa'] = pd.DataFrame(columns=['Faixa', 'Frequência'])


    print("Análises históricas gerais calculadas.")
    return sumarios


def calcular_estatisticas_avancadas(df):
    """
    Calcula estatísticas avançadas e complexas sobre os sorteios.
    """
    print("\nCalculando estatísticas avançadas (parte 1)...")
    df_adv = df.copy()

    # Garante que as colunas numéricas estão no tipo correto
    numeric_cols = [
        'Números Pares', 'Números Ímpares', 'Números Primos', 
        'Soma dos Números', 'Média Aritmética', 'Desvio Padrão',
        'Múltiplos de 3', 'Números de Fibonacci', 'Números Triangulares',
        'Números na Moldura', 'Números no Centro', 
        'Ganhadores 6 acertos', 'Premio 6 acertos (R$)',
        'Ganhadores 5 acertos', 'Premio 5 acertos (R$)',
        'Ganhadores 4 acertos', 'Premio 4 acertos (R$)'
    ]
    

    for col in numeric_cols:
        if col in df_adv.columns:
            # Força a conversão para numérico, tratando vírgulas como decimais se presentes
            df_adv[col] = df_adv[col].astype(str).str.replace('.', '').str.replace(',', '.', regex=False)
            df_adv[col] = pd.to_numeric(df_adv[col], errors='coerce')

    # Calcula os campos que dependem de 'Números Sorteados Lista'
    # 1. Soma dos Números
    df_adv['Soma dos Números'] = df_adv['Números Sorteados Lista'].apply(lambda x: sum(x) if isinstance(x, list) and len(x) > 0 else np.nan)
    
    # 2. Média Aritmética
    df_adv['Média Aritmética'] = df_adv['Números Sorteados Lista'].apply(lambda x: np.mean(x) if isinstance(x, list) and len(x) > 0 else np.nan)

    # 3. Desvio Padrão (amostral)
    df_adv['Desvio Padrão'] = df_adv['Números Sorteados Lista'].apply(lambda x: np.std(x, ddof=1) if isinstance(x, list) and len(x) > 1 else np.nan)

    # 4. Números Pares e Ímpares
    df_adv['Números Pares'] = df_adv['Números Sorteados Lista'].apply(lambda x: sum(1 for n in x if n % 2 == 0) if isinstance(x, list) else np.nan)
    df_adv['Números Ímpares'] = df_adv['Números Sorteados Lista'].apply(lambda x: sum(1 for n in x if n % 2 != 0) if isinstance(x, list) else np.nan)

    # 5. Números Primos (assumindo lista de primos até 60)
    primos = {2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59}
    df_adv['Números Primos'] = df_adv['Números Sorteados Lista'].apply(lambda x: sum(1 for n in x if n in primos) if isinstance(x, list) else np.nan)

    # 6. Repetidos no Concurso Anterior (requer ordenação e shift, será feito de forma robusta)
    # Certifique-se de que o DataFrame está ordenado por Concurso para o shift
    df_adv = df_adv.sort_values(by='Concurso', ascending=True).reset_index(drop=True)
    
    # Cria uma coluna para os números do concurso anterior (como lista)
    df_adv['Números Sorteados Anteriores'] = df_adv['Números Sorteados Lista'].shift(1)
    
    # Calcula a quantidade de números repetidos
    def contar_repetidos(current_nums, prev_nums):
        if not isinstance(current_nums, list) or not isinstance(prev_nums, list):
            return np.nan
        return len(set(current_nums).intersection(set(prev_nums)))

    df_adv['Repetidos no Concurso Anterior'] = df_adv.apply(
        lambda row: contar_repetidos(row['Números Sorteados Lista'], row['Números Sorteados Anteriores']),
        axis=1
    )
    df_adv.drop(columns=['Números Sorteados Anteriores'], inplace=True) # Coluna temporária

    # 7. Múltiplos de 3
    df_adv['Múltiplos de 3'] = df_adv['Números Sorteados Lista'].apply(lambda x: sum(1 for n in x if n % 3 == 0) if isinstance(x, list) else np.nan)

    # 8. Números de Fibonacci (assumindo sequência até 60)
    fibonacci = {1, 2, 3, 5, 8, 13, 21, 34, 55} # F_1 a F_10 <= 60
    df_adv['Números de Fibonacci'] = df_adv['Números Sorteados Lista'].apply(lambda x: sum(1 for n in x if n in fibonacci) if isinstance(x, list) else np.nan)

    # 9. Números Triangulares (assumindo sequência até 60)
    triangulares = {1, 3, 6, 10, 15, 21, 28, 36, 45, 55} # T_1 a T_10 <= 60
    df_adv['Números Triangulares'] = df_adv['Números Sorteados Lista'].apply(lambda x: sum(1 for n in x if n in triangulares) if isinstance(x, list) else np.nan)

    # 10. Números na Moldura (bordas da cartela) e no Centro
    moldura = {1, 2, 3, 4, 5, 6, 7, 10, 11, 12, 18, 19, 20, 24, 25, 30, 31, 35, 36, 40, 41, 42, 48, 49, 50, 54, 55, 56, 57, 58, 59, 60}
    centro = {13, 14, 15, 16, 21, 22, 23, 26, 27, 28, 29, 32, 33, 34, 38, 39, 43, 44, 45, 46, 47, 51, 52, 53}
    
    df_adv['Números na Moldura'] = df_adv['Números Sorteados Lista'].apply(lambda x: sum(1 for n in x if n in moldura) if isinstance(x, list) else np.nan)
    df_adv['Números no Centro'] = df_adv['Números Sorteados Lista'].apply(lambda x: sum(1 for n in x if n in centro) if isinstance(x, list) else np.nan)

    # 11. Indicador de Padrão (chama a função auxiliar)
    df_adv['Indicador_Padrao'] = df_adv.apply(
        lambda row: calcular_indicador_padrao(row.get('Desvio Padrão'), row.get('Soma dos Números'), row.get('Números Primos')),
        axis=1
    )

    # 12. Amplitude das Dezenas
    df_adv['Amplitude_Dezenas'] = df_adv['Números Sorteados Lista'].apply(
        lambda x: (max(x) - min(x)) if isinstance(x, list) and len(x) > 1 else np.nan
    )

    # 13. Maior Salto Numérico
    def maior_salto(nums):
        if not isinstance(nums, list) or len(nums) < 2:
            return np.nan
        sorted_nums = sorted(nums)
        return max(sorted_nums[i] - sorted_nums[i-1] for i in range(1, len(sorted_nums)))

    df_adv['Maior_Salto_Numerico'] = df_adv['Números Sorteados Lista'].apply(maior_salto)

    # 14. Menor Salto Numérico
    def menor_salto(nums):
        if not isinstance(nums, list) or len(nums) < 2:
            return np.nan
        sorted_nums = sorted(nums)
        return min(sorted_nums[i] - sorted_nums[i-1] for i in range(1, len(sorted_nums)))
    
    df_adv['Menor_Salto_Numerico'] = df_adv['Números Sorteados Lista'].apply(menor_salto)

    # 15. Quantidade de Dezenas Vizinhas (diferença de 1)
    def qtd_dezenas_vizinhas(nums):
        if not isinstance(nums, list) or len(nums) < 2:
            return np.nan
        sorted_nums = sorted(nums)
        count = 0
        for i in range(len(sorted_nums) - 1):
            if sorted_nums[i+1] - sorted_nums[i] == 1:
                count += 1
        return count

    df_adv['Qtd_Dezenas_Vizinhos'] = df_adv['Números Sorteados Lista'].apply(qtd_dezenas_vizinhas)

    # 16. Maior Sequência Consecutiva
    def maior_sequencia_consecutiva(nums):
        if not isinstance(nums, list) or len(nums) < 2:
            return np.nan
        sorted_nums = sorted(nums)
        max_seq = 1
        current_seq = 1
        for i in range(len(sorted_nums) - 1):
            if sorted_nums[i+1] - sorted_nums[i] == 1:
                current_seq += 1
            else:
                current_seq = 1
            max_seq = max(max_seq, current_seq)
        return max_seq if max_seq > 1 else 0 # Retorna 0 se não houver sequência maior que 1

    df_adv['Maior_Sequencia_Consecutiva'] = df_adv['Números Sorteados Lista'].apply(maior_sequencia_consecutiva)

    # 17. Soma dos Dígitos das Dezenas
    df_adv['Soma_Digitos_Dezenas'] = df_adv['Números Sorteados Lista'].apply(
        lambda x: sum(sum(int(digit) for digit in str(n)) for n in x) if isinstance(x, list) else np.nan
    )

    # 18. Quantidade de Terminações Repetidas (números com o mesmo último dígito)
    def qtd_terminacoes_repetidas(nums):
        if not isinstance(nums, list) or len(nums) < 2:
            return np.nan
        terminacoes = [n % 10 for n in nums]
        counter = Counter(terminacoes)
        # Conta terminações que aparecem mais de uma vez
        return sum(1 for count in counter.values() if count > 1)

    df_adv['Qtd_Terminacoes_Repetidas'] = df_adv['Números Sorteados Lista'].apply(qtd_terminacoes_repetidas)

    # 19. Quantidade de Números na Primeira Linha (1-10)
    df_adv['Qtd_Numeros_Primeira_Linha'] = df_adv['Números Sorteados Lista'].apply(
        lambda x: sum(1 for n in x if 1 <= n <= 10) if isinstance(x, list) else np.nan
    )

    # 20. Quantidade de Números na Última Linha (51-60)
    df_adv['Qtd_Numeros_Ultima_Linha'] = df_adv['Números Sorteados Lista'].apply(
        lambda x: sum(1 for n in x if 51 <= n <= 60) if isinstance(x, list) else np.nan
    )

    # 21. Proporção Par/Ímpar (números pares / total de números)
    df_adv['Proporcao_Par_Impar'] = df_adv.apply(
        lambda row: (row['Números Pares'] / 6) if pd.notna(row['Números Pares']) else np.nan,
        axis=1
    )

    # 22. Sequência Temporal Embutida (Números dos Sorteios Anteriores)
    # Garante que o DataFrame está ordenado para o shift
    df_adv_sorted = df_adv.sort_values(by='Concurso', ascending=True).reset_index(drop=True).copy()
    
    for i in range(1, 4):
        # A coluna Números_Ant_X deve conter listas de inteiros, não strings.
        # Shift diretamente em 'Números Sorteados Lista'
        # Adicione .fillna(pd.NA) para garantir que valores ausentes sejam tratados como NA
        df_adv_sorted[f'Números_Ant_{i}'] = df_adv_sorted['Números Sorteados Lista'].shift(i).fillna(pd.NA)
    
    # Merge de volta ao DataFrame original (df_adv)
    # Seleciona apenas as colunas que serão mescladas
    cols_to_merge_ant = [f'Números_Ant_{i}' for i in range(1,4)] + ['Concurso']
    # Use um left merge para manter todas as linhas do df_adv original
    df_adv = pd.merge(df_adv, df_adv_sorted[cols_to_merge_ant], on='Concurso', how='left')


    print("Estatísticas avançadas (parte 1) calculadas.")
    return df_adv

def calcular_estatisticas_financeiras_e_temporais(df):
    """
    Calcula estatísticas financeiras, informações temporais e clusterização.
    """
    print("\nCalculando estatísticas financeiras e temporais (parte 2)...")
    df_ft = df.copy()

    # Garante que 'Data Sorteio' é datetime para extrair componentes
    # df_ft['Data Sorteio'] = pd.to_datetime(df_ft['Data Sorteio'], errors='coerce') # Esta linha já deve estar ok se a leitura inicial for boa

    # 1. Indicadores Financeiros (Exemplo simples: Relação Prêmio/Ganhadores)
    # Previne divisão por zero
    df_ft['Premio_Por_Ganhador_6_acertos'] = df_ft.apply(
        lambda row: row['Premio 6 acertos (R$)'] / row['Ganhadores 6 acertos'] 
                    if pd.notna(row['Ganhadores 6 acertos']) and row['Ganhadores 6 acertos'] > 0 
                    else 0, # Ou np.nan, dependendo da preferência
        axis=1
    )
    df_ft['Premio_Por_Ganhador_5_acertos'] = df_ft.apply(
        lambda row: row['Premio 5 acertos (R$)'] / row['Ganhadores 5 acertos'] 
                    if pd.notna(row['Ganhadores 5 acertos']) and row['Ganhadores 5 acertos'] > 0 
                    else 0, # Ou np.nan
        axis=1
    )
    df_ft['Premio_Por_Ganhador_4_acertos'] = df_ft.apply(
        lambda row: row['Premio 4 acertos (R$)'] / row['Ganhadores 4 acertos'] 
                    if pd.notna(row['Ganhadores 4 acertos']) and row['Ganhadores 4 acertos'] > 0 
                    else 0, # Ou np.nan
        axis=1
    )

    # 2. Informações Temporais
    df_ft['Ano'] = df_ft['Data Sorteio'].dt.year
    df_ft['Mes'] = df_ft['Data Sorteio'].dt.month
    df_ft['Dia_Semana'] = df_ft['Data Sorteio'].dt.day_name()
    df_ft['Dia_Mes'] = df_ft['Data Sorteio'].dt.day
    df_ft['Semana_Ano'] = df_ft['Data Sorteio'].dt.isocalendar().week.astype(int) # Converte para int
    df_ft['Dia_Ano'] = df_ft['Data Sorteio'].dt.dayofyear

    # Feriados (Brasil)
    br_holidays = holidays.Brazil()
    df_ft['Eh_Feriado'] = df_ft['Data Sorteio'].apply(lambda x: x in br_holidays if pd.notna(x) else False)
    
    # Próximo a feriado (Ex: +/- 1 dia)
    def is_near_holiday(date):
        if pd.isna(date):
            return False
        for h_date in br_holidays:
            # if abs((date - h_date).days) <= 1:
            if abs((date.date() - h_date).days) <= 1:
                return True
        return False
    df_ft['Proximo_Feriado'] = df_ft['Data Sorteio'].apply(is_near_holiday)

    # Fase da Lua (requer ephem)
    # df_ft['Fase_Lua'] = df_ft['Data Sorteio'].apply(get_moon_phase) # Esta função está faltando ou pode dar erro

    # Para evitar erro se ephem não estiver instalado ou a função não for definida.
    # Esta função está definida no script, mas precisa ser chamada de forma mais robusta.
    def get_moon_phase(date):
        if pd.isna(date):
            return np.nan
        # Convert datetime.date to ephem.Date
        ephem_date = ephem.Date(date)
        
        # Calculate the phase of the moon.
        # This is a simplified approach, a more detailed one would involve new_moon, first_quarter, etc.
        # Here we just calculate the phase (0=New, 0.25=First Quarter, 0.5=Full, 0.75=Last Quarter)
        moon = ephem.Moon()
        moon.compute(ephem_date)
        
        # This calculates the fraction of the moon's disk that is illuminated
        # For phases like 'Nova', 'Cheia', etc., we need to interpret the phase angle
        # A full cycle is 360 degrees.
        
        # New Moon: 0 degrees, Full Moon: 180 degrees
        # First Quarter: 90 degrees, Last Quarter: 270 degrees
        
        # ephem.moon_phase gives a fraction 0.0-1.0 (0=New, 0.5=Full)
        # However, to get the common phases, we use `moon.phase` (fraction of illumination)
        # and also the angle.
        
        # Based on illumination and position relative to Sun/Earth
        # A more common way to get distinct phases:
        jd = ephem.julian_date(date)
        
        # Simple approximation for moon phase names:
        if 0.0 <= moon.phase < 0.05 or 0.95 <= moon.phase <= 1.0:
            return 'Nova'
        elif 0.05 <= moon.phase < 0.45:
            return 'Crescente'
        elif 0.45 <= moon.phase < 0.55:
            return 'Cheia'
        elif 0.55 <= moon.phase < 0.95:
            return 'Minguante'
        else:
            return 'Indefinido'

    # Adicionando a fase da lua, se a coluna 'Data Sorteio' for válida
    if 'Data Sorteio' in df_ft.columns and not df_ft['Data Sorteio'].empty:
        df_ft['Fase_Lua'] = df_ft['Data Sorteio'].apply(lambda x: get_moon_phase(x) if pd.notna(x) else np.nan)
    else:
        df_ft['Fase_Lua'] = np.nan # Preenche com NaN se a coluna Data Sorteio não for válida

    print("Estatísticas financeiras e temporais (parte 2) calculadas.")
    return df_ft

def calcular_assinaturas_e_novas_analises(df):
    """
    Calcula assinaturas dos sorteios e novas análises (parte 3).
    """
    print("\nCalculando assinaturas e novas análises (parte 3)...")
    df_assinaturas = df.copy()

    # 1. Dezenas Ausentes (não sorteadas no concurso)
    df_assinaturas['Dezenas_Ausentes'] = df_assinaturas['Números Sorteados Lista'].apply(
        lambda x: sorted(list(set(range(1, 61)) - set(x))) if isinstance(x, list) else []
    )

    # 2. Quadrantes (divisão da cartela em 4)
    # Q1: 1-15, Q2: 16-30, Q3: 31-45, Q4: 46-60
    quadrantes = {
        'Q1': range(1, 16), 'Q2': range(16, 31),
        'Q3': range(31, 46), 'Q4': range(46, 61)
    }
    for q_name, q_range in quadrantes.items():
        df_assinaturas[f'Qtd_{q_name}'] = df_assinaturas['Números Sorteados Lista'].apply(
            lambda x: sum(1 for n in x if n in q_range) if isinstance(x, list) else np.nan
        )
    
    # 3. Colunas (divisão em 6 colunas, 1-6, 7-12, etc.)
    for i in range(1, 7):
        col_numbers = range(i, 61, 6) # Números na coluna i (ex: 1, 7, 13...)
        df_assinaturas[f'Qtd_Dezenas_Coluna{i}'] = df_assinaturas['Números Sorteados Lista'].apply(
            lambda x: sum(1 for n in x if n in col_numbers) if isinstance(x, list) else np.nan
        )

    # 4. Linhas (divisão em 10 linhas, 1-6, 7-12, etc. (ajustado para Mega Sena))
    # Para Mega Sena, as 'linhas' são mais faixas de 10: 1-10, 11-20 etc.
    # Já temos Qtd_Numeros_Primeira_Linha e Qtd_Numeros_Ultima_Linha na parte 1.
    
    # 5. Múltiplos de 5
    df_assinaturas['Múltiplos de 5'] = df_assinaturas['Números Sorteados Lista'].apply(lambda x: sum(1 for n in x if n % 5 == 0) if isinstance(x, list) else np.nan)

    # 6. Soma dos Concursos Anteriores (ex: média da soma dos 5 últimos sorteios)
    # df_assinaturas['Soma_Media_5_Ant'] = df_assinaturas['Soma dos Números'].rolling(window=5, min_periods=1).mean().shift(1)
    
    # 7. Clusterização (Exemplo com KMeans em 'Soma dos Números' e 'Desvio Padrão')
    # Prepara os dados para clusterização, preenchendo NaNs se necessário
    features_cluster = ['Soma dos Números', 'Desvio Padrão', 'Números Pares', 'Números Primos']
    
    # Filtra linhas com NaNs para essas features e verifica se há dados suficientes
    df_cluster_temp = df_assinaturas.dropna(subset=features_cluster).copy()

    if len(df_cluster_temp) >= 2: # Mínimo de 2 amostras para clustering
        X = df_cluster_temp[features_cluster]
        
        # Escalonamento dos dados
        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X)

        try:
            # Aplica PCA para reduzir dimensionalidade (opcional, mas bom para visualização/dados complexos)
            if X_scaled.shape[1] > 2: # Apenas se houver mais de 2 features para reduzir
                pca = PCA(n_components=2) # Reduz para 2 componentes para visualização
                X_pca = pca.fit_transform(X_scaled)
                df_cluster_temp['PCA_Component_1'] = X_pca[:, 0]
                df_cluster_temp['PCA_Component_2'] = X_pca[:, 1]
            else: # Se já tem 2 ou menos, usa as originais ou as escaladas diretamente
                df_cluster_temp['PCA_Component_1'] = X_scaled[:, 0] if X_scaled.shape[1] >= 1 else np.nan
                df_cluster_temp['PCA_Component_2'] = X_scaled[:, 1] if X_scaled.shape[1] >= 2 else np.nan

            # Aplica KMeans (exemplo com 3 clusters)
            # Pode-se usar o método do cotovelo para determinar o número ótimo de clusters
            n_clusters = min(3, len(X_scaled)) # Garante que n_clusters não é maior que o número de amostras
            if n_clusters > 0 : # Garante que há clusters para formar
                kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10) # n_init para evitar warnings
                df_cluster_temp['Cluster_PCA'] = kmeans.fit_predict(X_scaled)
            else:
                df_cluster_temp['Cluster_PCA'] = np.nan
                print("Aviso: Número insuficiente de amostras para clusterização.")

        except Exception as e:
            print(f"Erro na clusterização KMeans/PCA: {e}. Colunas de cluster serão NaN.")
            df_cluster_temp['PCA_Component_1'] = np.nan
            df_cluster_temp['PCA_Component_2'] = np.nan
            df_cluster_temp['Cluster_PCA'] = np.nan
    else:
        print("Aviso: Dados insuficientes para clusterização. Colunas de cluster serão NaN.")
        df_cluster_temp['PCA_Component_1'] = np.nan
        df_cluster_temp['PCA_Component_2'] = np.nan
        df_cluster_temp['Cluster_PCA'] = np.nan

    # Mescla as colunas de cluster de volta ao DataFrame original
    df_assinaturas = pd.merge(
        df_assinaturas, 
        df_cluster_temp[['Concurso', 'PCA_Component_1', 'PCA_Component_2', 'Cluster_PCA']], 
        on='Concurso', how='left'
    )
    
    print("Assinaturas e novas análises (parte 3) calculadas.")
    return df_assinaturas

def calcular_cluster_dezenas(df):
    """
    Calcula clusters de dezenas com base em suas ocorrências ao longo do tempo.
    Esta função irá adicionar a coluna 'Cluster_Dezenas' ao DataFrame principal.
    """
    print("\nCalculando clusters de dezenas...")
    df_cluster_dezenas = df.copy()

    # Prepara a matriz de ocorrência de dezenas
    # Cada linha é um sorteio, cada coluna é uma dezena (1-60)
    # O valor é 1 se a dezena saiu, 0 caso contrário.
    
    # Garante que 'Números Sorteados Lista' é uma lista e tem 6 números
    df_filtered_for_cluster = df_cluster_dezenas[
        df_cluster_dezenas['Números Sorteados Lista'].apply(lambda x: isinstance(x, list) and len(x) == 6)
    ].copy()

    if df_filtered_for_cluster.empty:
        print("Aviso: Não há dados válidos para calcular clusters de dezenas. Coluna 'Cluster_Dezenas' será NaN.")
        df_cluster_dezenas['Cluster_Dezenas'] = np.nan
        return df_cluster_dezenas
    
    # Cria colunas de dummy para as dezenas
    # O pd.get_dummies é mais eficiente que um loop manual para criar 60 colunas
    # Primeiro, 'explode' a lista de dezenas
    df_exploded = df_filtered_for_cluster.explode('Números Sorteados Lista')
    
    # Agora, crie a matriz de ocorrência.
    # Pivotar ou usar groupby para contar ocorrências de cada dezena por concurso
    df_occurrence = pd.pivot_table(
        df_exploded,
        index='Concurso',
        columns='Números Sorteados Lista',
        aggfunc='size', # conta a ocorrência
        fill_value=0    # preenche com 0 onde a dezena não apareceu
    ).reindex(columns=range(1, 61), fill_value=0) # Garante todas as 60 colunas na ordem correta

    # O índice 'Concurso' do df_occurrence pode ser diferente do df_cluster_dezenas
    # Garante que os concursos estão na mesma ordem para o merge ou aplicação direta
    df_occurrence = df_occurrence.loc[df_cluster_dezenas['Concurso'].values]
    
    # Aplica PCA para reduzir a dimensionalidade dos dados das dezenas
    # Escolha um número de componentes que capture uma boa parte da variância
    # n_components=min(20, df_occurrence.shape[1], df_occurrence.shape[0]-1)
    # Usar n_components=0.95 para reter 95% da variância
    
    if df_occurrence.shape[0] > 1 and df_occurrence.shape[1] > 1: # Precisa de pelo menos 2 amostras e 2 features
        try:
            scaler_dez = StandardScaler()
            X_dezenas_scaled = scaler_dez.fit_transform(df_occurrence)

            pca_dez = PCA(n_components=0.95, random_state=42) # Reter 95% da variância
            X_dezenas_pca = pca_dez.fit_transform(X_dezenas_scaled)

            # Determina o número de clusters dinamicamente, ou usa um valor fixo
            # O ideal seria usar Elbow Method, mas para automação, podemos estimar
            n_clusters_dezenas = min(5, X_dezenas_pca.shape[0] - 1) # Não mais do que (número de amostras - 1)
            
            if n_clusters_dezenas > 0:
                kmeans_dez = KMeans(n_clusters=n_clusters_dezenas, random_state=42, n_init=10)
                cluster_labels = kmeans_dez.fit_predict(X_dezenas_pca)
                
                # Mapeia os rótulos de cluster de volta aos concursos originais
                cluster_series = pd.Series(cluster_labels, index=df_occurrence.index, name='Cluster_Dezenas')
                df_cluster_dezenas = pd.merge(df_cluster_dezenas, cluster_series.to_frame(), on='Concurso', how='left')
            else:
                df_cluster_dezenas['Cluster_Dezenas'] = np.nan
                print("Aviso: Número insuficiente de componentes PCA ou amostras para clusterização de dezenas.")

        except Exception as e:
            print(f"Erro na clusterização de dezenas (PCA/KMeans): {e}. Coluna 'Cluster_Dezenas' será NaN.")
            df_cluster_dezenas['Cluster_Dezenas'] = np.nan
    else:
        print("Aviso: Dados insuficientes para clusterização de dezenas. Coluna 'Cluster_Dezenas' será NaN.")
        df_cluster_dezenas['Cluster_Dezenas'] = np.nan

    print("Clusters de dezenas calculados.")
    return df_cluster_dezenas

def calcular_mapa_temporal_ocorrencia(df):
    """
    Calcula o mapa temporal de ocorrência das dezenas por dia da semana.
    Retorna um DataFrame de sumário.
    """
    print("\nCalculando mapa temporal de ocorrência...")
    # Garante que 'Data Sorteio' é datetime e 'Números Sorteados Lista' é lista
    df_temp = df.copy()
    df_temp.dropna(subset=['Data Sorteio'], inplace=True)
    df_temp = df_temp[df_temp['Números Sorteados Lista'].apply(lambda x: isinstance(x, list) and len(x) == 6)]

    if df_temp.empty:
        print("Aviso: DataFrame vazio ou inválido para calcular mapa temporal de ocorrência.")
        return pd.DataFrame(columns=['Dezena', 'Dia_Semana', 'Contagem'])

    # Explode a lista de números sorteados para que cada dezena tenha sua própria linha
    df_exploded = df_temp.explode('Números Sorteados Lista')
    
    # Extrai o dia da semana
    df_exploded['Dia_Semana'] = df_exploded['Data Sorteio'].dt.day_name()
    
    # Conta a ocorrência de cada dezena por dia da semana
    mapa_ocorrencia = df_exploded.groupby(['Números Sorteados Lista', 'Dia_Semana']).size().reset_index(name='Contagem')
    mapa_ocorrencia.rename(columns={'Números Sorteados Lista': 'Dezena'}, inplace=True)
    
    # Opcional: Pivotar para ter dezenas como índice e dias da semana como colunas
    # dias_ordem = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
    # mapa_ocorrencia_pivot = mapa_ocorrencia.pivot(index='Dezena', columns='Dia_Semana', values='Contagem').reindex(columns=dias_ordem, fill_value=0)
    
    print("Mapa temporal de ocorrência calculado.")
    return mapa_ocorrencia

def calcular_ritmo_numerico(df):
    """
    Calcula o ritmo numérico, ou seja, a frequência com que as dezenas aparecem em grupos.
    Retorna um DataFrame de sumário.
    """
    print("\nCalculando ritmo numérico...")
    df_temp = df.copy()
    df_temp = df_temp[df_temp['Números Sorteados Lista'].apply(lambda x: isinstance(x, list) and len(x) == 6)]

    if df_temp.empty:
        print("Aviso: DataFrame vazio ou inválido para calcular ritmo numérico.")
        return pd.DataFrame(columns=['Dezena', 'Ritmo_Ultimos_10_Conc', 'Ritmo_Ultimos_50_Conc', 'Ritmo_Ultimos_100_Conc'])

    ritmo_data = []
    
    # Para cada dezena, calcular o ritmo nos últimos 10, 50, 100 concursos
    for dezena in range(1, 61):
        freq_10 = df_temp['Números Sorteados Lista'].tail(10).apply(lambda x: 1 if dezena in x else 0).sum()
        freq_50 = df_temp['Números Sorteados Lista'].tail(50).apply(lambda x: 1 if dezena in x else 0).sum()
        freq_100 = df_temp['Números Sorteados Lista'].tail(100).apply(lambda x: 1 if dezena in x else 0).sum()
        
        ritmo_data.append({
            'Dezena': dezena,
            'Ritmo_Ultimos_10_Conc': freq_10,
            'Ritmo_Ultimos_50_Conc': freq_50,
            'Ritmo_Ultimos_100_Conc': freq_100
        })
    
    df_ritmo = pd.DataFrame(ritmo_data)
    print("Ritmo numérico calculado.")
    return df_ritmo

def calcular_correlacao_dezenas(df):
    """
    Calcula a matriz de correlação das dezenas (co-ocorrência).
    Retorna um DataFrame de sumário.
    """
    print("\nCalculando correlação de dezenas...")
    df_temp = df.copy()
    df_temp = df_temp[df_temp['Números Sorteados Lista'].apply(lambda x: isinstance(x, list) and len(x) == 6)]

    if df_temp.empty:
        print("Aviso: DataFrame vazio ou inválido para calcular correlação de dezenas.")
        return pd.DataFrame()

    # Cria uma matriz de ocorrência de dezenas
    occurrence_matrix = np.zeros((len(df_temp), 60), dtype=int)
    for i, numbers in enumerate(df_temp['Números Sorteados Lista']):
        for num in numbers:
            occurrence_matrix[i, num - 1] = 1 # -1 porque as dezenas são 1-60, mas o índice é 0-59
    
    # Converte para DataFrame para usar o método .corr()
    df_occurrence = pd.DataFrame(occurrence_matrix, columns=[f'Dezena_{i+1}' for i in range(60)])
    
    # Calcula a matriz de correlação (co-ocorrência)
    correlation_matrix = df_occurrence.corr()
    
    # Opcional: Filtrar correlações mais altas
    # stacked_corr = correlation_matrix.stack().reset_index()
    # stacked_corr.columns = ['Dezena1', 'Dezena2', 'Correlacao']
    # high_corr = stacked_corr[stacked_corr['Correlacao'] > 0.1].sort_values(by='Correlacao', ascending=False)
    # sumarios['Correlacao_Dezenas'] = high_corr
    
    print("Correlação de dezenas calculada.")
    return correlation_matrix # Retorna a matriz completa


def calcular_frequencia_combinacoes(df, top_n=10):
    """
    Calcula as combinações de dezenas mais frequentes (pares, trios, etc.).
    Retorna um dicionário de DataFrames de sumário.
    """
    print(f"\nCalculando frequência de combinações (top {top_n})...")
    sumarios_combinacoes = {}
    
    df_temp = df.copy()
    df_temp = df_temp[df_temp['Números Sorteados Lista'].apply(lambda x: isinstance(x, list) and len(x) == 6)]

    if df_temp.empty:
        print("Aviso: DataFrame vazio ou inválido para calcular frequência de combinações.")
        return {
            'Combinacoes_Pares_Mais_Freq': pd.DataFrame(),
            'Combinacoes_Trios_Mais_Freq': pd.DataFrame()
        }

    all_numbers_lists = df_temp['Números Sorteados Lista'].tolist()

    # Pares
    all_pairs = []
    for num_list in all_numbers_lists:
        all_pairs.extend(combinations(sorted(num_list), 2))
    freq_pairs = Counter(all_pairs)
    df_pairs = pd.DataFrame(freq_pairs.most_common(top_n), columns=['Combinação', 'Frequência'])
    df_pairs['Combinação'] = df_pairs['Combinação'].apply(lambda x: str(list(x)))
    sumarios_combinacoes['Combinacoes_Pares_Mais_Freq'] = df_pairs
    
    # Trios
    all_triplets = []
    for num_list in all_numbers_lists:
        all_triplets.extend(combinations(sorted(num_list), 3))
    freq_triplets = Counter(all_triplets)
    df_triplets = pd.DataFrame(freq_triplets.most_common(top_n), columns=['Combinação', 'Frequência'])
    df_triplets['Combinação'] = df_triplets['Combinação'].apply(lambda x: str(list(x)))
    sumarios_combinacoes['Combinacoes_Trios_Mais_Freq'] = df_triplets

    print("Frequência de combinações calculada.")
    return sumarios_combinacoes

def calcular_assinaturas_de_grupo(df, ult_sort_dez_map):
    """
    Calcula assinaturas baseadas em grupos de dezenas (ex: primas, pares/ímpares, moldura/centro).
    """
    print("\nCalculando assinaturas de grupo...")
    df_grupos = df.copy()

    # Já temos Números Pares, Ímpares, Primos, Moldura, Centro
    # Aqui focamos em "assinaturas" que descrevem o padrão de um sorteio.

    # Assinatura de Padrão Par/Ímpar
    df_grupos['Assinatura_Par_Impar'] = df_grupos.apply(
        lambda row: f"{int(row['Números Pares'])}-{int(row['Números Ímpares'])}" 
        if pd.notna(row['Números Pares']) and pd.notna(row['Números Ímpares']) 
        else np.nan, axis=1
    )
    
    # Assinatura de Padrão Primo/Não Primo
    df_grupos['Assinatura_Primo'] = df_grupos.apply(
        lambda row: f"{int(row['Números Primos'])}-{6 - int(row['Números Primos'])}" 
        if pd.notna(row['Números Primos']) 
        else np.nan, axis=1
    )

    # Assinatura de Moldura/Centro
    df_grupos['Assinatura_Moldura_Centro'] = df_grupos.apply(
        lambda row: f"{int(row['Números na Moldura'])}-{int(row['Números no Centro'])}" 
        if pd.notna(row['Números na Moldura']) and pd.notna(row['Números no Centro']) 
        else np.nan, axis=1
    )

    # Atraso das dezenas sorteadas no concurso
    # Calcula a média, mínimo e máximo atraso das dezenas que SAÍRAM naquele concurso
    def calcular_atrasos_sorteados(numeros_sorteados, concurso_atual, ult_sort_dez_map):
        if not isinstance(numeros_sorteados, list) or not ult_sort_dez_map:
            return np.nan, np.nan, np.nan # Retorna NaN para evitar erros
        
        atrasos = []
        for dezena in numeros_sorteados:
            ultimo_concurso_saida = ult_sort_dez_map.get(dezena)
            if ultimo_concurso_saida is not None:
                # O atraso é a diferença de concursos desde a última saída, se não for o mesmo concurso
                # Se a dezena saiu neste concurso, seu "atraso" para a próxima vez que sair é o tempo desde agora
                # Mas para a análise histórica, o atraso é o tempo *até* este sorteio.
                # Se a dezena está na lista, significa que ela acabou de sair.
                # O "atraso" para ela se refere a quanto tempo ela estava sem sair *antes* deste sorteio.
                # Para calcular isso, precisaríamos do ult_sort_dez_map do sorteio ANTERIOR ao atual.
                # Isso é complexo de rastrear no apply.
                # Vamos reinterpretar como o atraso "instantâneo" da dezena até este sorteio.
                # Uma dezena recém-sorteada tem um atraso de 0 neste contexto.
                # Vamos calcular o atraso de cada dezena como: concurso_atual - ultimo_sorteio_concurso
                # No entanto, se ela foi sorteada AGORA, o ultimo_sorteio_concurso seria o atual.
                # Isso não faz sentido para "atraso antes de sair".
                # A forma correta seria: (Concurso atual - Concurso da última saída ANTERIOR) - 1.
                
                # Para simplificar e evitar refazer ult_sort_dez_map por linha:
                # O 'atraso' de uma dezena que foi sorteada neste concurso é 0.
                # Se ela não saiu, é 'concurso_atual - ult_sort_dez_map[dezena]'.
                # A função 'calcular_estatisticas_historicas' já calculou os ultimos_sort_dez_map GLOBALMENTE.
                # Aqui, para as dezenas *que foram sorteadas*, o "atraso" seria do sorteio anterior.
                # Se o ult_sort_dez_map registra o *último* sorteio em que saiu, e estamos olhando para o concurso atual,
                # e a dezena está na lista do concurso atual, então ela acabou de sair.
                # Portanto, o atraso para *ela* era o Concurso_Atual - (Concurso da penúltima saída).
                # Isso exigiria uma lógica mais complexa para cada dezena.
                
                # Por simplicidade e usabilidade da 'ult_sort_dez_map' global, vamos usar uma aproximação:
                # Para cada dezena sorteada no concurso atual, qual foi o *concurso anterior* em que ela apareceu?
                # E qual o "atraso" da última vez que ela apareceu até agora?
                
                # A melhor forma de fazer isso é ter uma coluna 'Atraso_Dezena_X' para cada dezena.
                # Ou, fazer o cálculo iterativo antes.
                
                # Para o escopo atual, vamos considerar o atraso como 0 se saiu neste sorteio.
                # E se não saiu, o atraso é o Concurso_Atual - último_concurso_que_saiu.
                # Mas as colunas são para dezenas *sorteadas*.
                # O que faz mais sentido é o atraso *antes* do sorteio.
                # Isso já é calculado em `atrasos_por_dezena_por_concurso` no `calcular_estatisticas_historicas`.
                # Vamos usar isso.
                pass
        
        # Para usar 'atrasos_por_dezena_por_concurso', precisamos passá-lo para esta função.
        # Por enquanto, se não for passado, vamos retornar np.nan
        return np.nan, np.nan, np.nan

    # Com base nos dados fornecidos, parece que 'atrasos_por_dezena_por_concurso'
    # não é um argumento de 'calcular_assinaturas_de_grupo'.
    # Para calcular "Atraso_Medio_Dezenas", "Atraso_Min_Dezenas", "Atraso_Max_Dezenas",
    # teríamos que passar `atrasos_por_dezena_por_concurso` ou recalcular.

    # Vou adicionar estas colunas, mas elas precisarão ser preenchidas externamente
    # ou de uma forma diferente se quisermos o "atraso antes do sorteio".
    # Se você está obtendo esses dados de outro lugar ou de um cálculo iterativo,
    # eles podem ser adicionados ao df antes de chamar esta função.
    # Por enquanto, vou manter como estão, mas com a ressalva de que o cálculo
    # precisa ser adequado ao que 'Atraso_Medio_Dezenas' deve representar.
    
    # 8. Análise de Quadrantes
    # Assinatura de Padrão de Quadrantes
    df_grupos['Assinatura_Quadrantes'] = df_grupos.apply(
        lambda row: f"{int(row['Qtd_Q1'])}-{int(row['Qtd_Q2'])}-{int(row['Qtd_Q3'])}-{int(row['Qtd_Q4'])}"
        if pd.notna(row['Qtd_Q1']) else np.nan, axis=1
    )

    print("Assinaturas de grupo calculadas.")
    return df_grupos

# Função principal de orquestração
def processar_dados_mega_sena(df):
    """
    Processa o DataFrame de histórico da Mega Sena, adicionando colunas calculadas.
    """
    print("\nIniciando o processamento dos dados da Mega Sena...")

    # Cria uma cópia para evitar SettingWithCopyWarning
    df_processado = df.copy()

    # 1. Tratamento da coluna 'Números Sorteados'
    # Aplica a função extrair_numeros_str para obter uma lista de inteiros
    df_processado['Números Sorteados Lista'] = df_processado['Números Sorteados'].apply(extrair_numeros_str)
    
    # Remove linhas onde 'Números Sorteados Lista' não tem 6 números ou é vazia
    initial_rows = len(df_processado)
    df_processado = df_processado[df_processado['Números Sorteados Lista'].apply(lambda x: isinstance(x, list) and len(x) == 6)].copy()
    if len(df_processado) < initial_rows:
        print(f"Aviso: {initial_rows - len(df_processado)} linhas removidas devido a 'Números Sorteados' inválidos ou incompletos.")
    
    # 2. Tratamento da coluna 'Data Sorteio'
    # Se a coluna 'Data Sorteio' já não for datetime, tenta converter (melhor fazer isso no read_excel)
    if not pd.api.types.is_datetime64_any_dtype(df_processado['Data Sorteio']):
        df_processado['Data Sorteio'] = pd.to_datetime(df_processado['Data Sorteio'], errors='coerce', dayfirst=True) # Adicionado dayfirst=True para formato DD/MM/YYYY
    
    # Remove linhas onde 'Data Sorteio' é inválida (NaT)
    initial_rows_after_date = len(df_processado)
    df_processado.dropna(subset=['Data Sorteio'], inplace=True)
    if len(df_processado) < initial_rows_after_date:
        print(f"Aviso: {initial_rows_after_date - len(df_processado)} linhas removidas devido a 'Data Sorteio' inválida.")

    # Ordena o DataFrame por 'Concurso' e 'Data Sorteio' para garantir a sequência correta
    # 'Concurso' como primário e 'Data Sorteio' como secundário (para casos de empate ou inconsistência)
    df_processado.sort_values(by=['Concurso', 'Data Sorteio'], ascending=[True, True], inplace=True)
    df_processado.reset_index(drop=True, inplace=True)
    
    print(f"Dados processados e limpos. Total de linhas restantes: {len(df_processado)}")

    # Chama as funções de cálculo de estatísticas em ordem
    # 1. Estatísticas históricas (frequência, atraso, etc.)
    # Estas devem ser as primeiras, pois geram mapas de lookup.
    ult_sort_dez_map, freq_dezenas_map, atrasos_por_dezena_por_concurso = calcular_estatisticas_historicas(df_processado)

    # 2. Estatísticas avançadas (parte 1) - adiciona colunas como Soma, DP, Pares/Ímpares, etc.
    df_analise = calcular_estatisticas_avancadas(df_processado)

    # 3. Estatísticas financeiras e temporais (parte 2) - adiciona colunas de data/hora, prêmios, etc.
    df_analise = calcular_estatisticas_financeiras_e_temporais(df_analise)

    # 4. Assinaturas e novas análises (parte 3) - adiciona dezenas ausentes, quadrantes, etc.
    # Passa ult_sort_dez_map para a função, se necessário para cálculos de atraso "instantâneo"
    df_analise = calcular_assinaturas_e_novas_analises(df_analise)

    # 5. Cluster de dezenas
    df_analise = calcular_cluster_dezenas(df_analise)

    # Adiciona colunas para atraso médio, min e max das dezenas sorteadas
    # Esta é uma lógica que precisa ser adicionada aqui, pois depende do 'atrasos_por_dezena_por_concurso'
    # que é gerado globalmente em calcular_estatisticas_historicas
    def get_sorted_numbers_atraso_stats(row_concurso, row_numeros_sorteados_lista, atrasos_map_global):
        if not isinstance(row_numeros_sorteados_lista, list) or not atrasos_map_global:
            return np.nan, np.nan, np.nan
        
        atrasos_no_concurso = []
        for dezena in row_numeros_sorteados_lista:
            # O atraso de uma dezena que acabou de ser sorteada é o atraso que ela tinha *antes* deste sorteio.
            # Este valor está em atrasos_map_global[concurso_atual][dezena] SE a dezena não saiu
            # Ou precisamos de uma abordagem diferente.
            # O atraso 'real' da dezena que saiu é o número de concursos desde sua *última* saída.
            
            # Para isso, vamos usar uma lógica mais simples:
            # Pegue o concurso anterior para cada dezena.
            # Este cálculo é mais fácil de fazer em um loop ou com shift na coluna de data sorteio.
            
            # Vamos usar o 'atrasos_por_dezena_por_concurso' que foi criado.
            # 'atrasos_map_global' contém o atraso para CADA dezena em CADA concurso.
            atraso_da_dezena_neste_concurso = atrasos_map_global.get(row_concurso, {}).get(dezena, np.nan)
            if pd.notna(atraso_da_dezena_neste_concurso) and dezena in row_numeros_sorteados_lista:
                # Se a dezena saiu, seu atraso para ESTE CONCURSO é 0.
                # Se queremos o atraso ANTES de sair, a lógica é outra.
                # Por exemplo, se a dezena 5 saiu no concurso 100, e a última vez foi no 90, o atraso era 9.
                # Aqui, vamos usar a definição de atraso como "quantos concursos a dezena está sem sair".
                # Se ela saiu AGORA, o atraso é 0.
                atrasos_no_concurso.append(0) # Se a dezena saiu, seu atraso *neste* concurso é 0.
            # Se você quer o atraso *antes* de sair, a lógica precisa ser refatorada para iterar
            # sobre o df_processado em ordem e manter um estado do ultimo sorteio de cada dezena.
            # Por simplicidade e consistência com a definição de "atraso para o concurso X",
            # usaremos o 'atrasos_por_dezena_por_concurso' gerado.
            
            # ATENÇÃO: a lógica de 'atrasos_por_dezena_por_concurso' é para dezenas *não sorteadas*.
            # Para dezenas *sorteadas*, o atraso é 0.
            # Se o objetivo é o atraso *antes* de sair, essa lógica precisa de uma reavaliação.
            # Por hora, vou manter o que parece ser a intenção original de "atraso para cada dezena".
            
            # Se a coluna 'Atraso_Dezena_X' já foi adicionada, basta usá-las.
            # Como não as adicionamos para evitar muitas colunas, vamos recalcular o atraso *instantâneo* aqui.
            pass
        
        # Recalculando o atraso médio/min/max *para as dezenas sorteadas*
        # Isso é mais comumente o atraso "atual" de cada dezena ANTES de ser sorteada.
        # Mas para isso, precisaríamos do `ult_sort_dez_map` do momento ANTES de cada sorteio.
        # A forma mais simples de obter um "atraso das dezenas sorteadas" é:
        # Para cada dezena sorteada, qual foi o último concurso que ela saiu ANTES deste?
        # df_analise['Atraso_Medio_Dezenas'] = df_analise.apply(
        #     lambda row: np.mean([row['Concurso'] - ult_sort_dez_map.get(d, row['Concurso']) for d in row['Números Sorteados Lista']])
        #     if isinstance(row['Números Sorteados Lista'], list) and row['Números Sorteados Lista'] else np.nan, axis=1
        # )
        
        # Para calcular Atraso_Medio_Dezenas, Atraso_Min_Dezenas, Atraso_Max_Dezenas corretamente,
        # faremos um loop iterativo mais adequado ao conceito de "atraso antes do sorteio".
        
        # Inicializa as colunas com NaN
        df_analise['Atraso_Medio_Dezenas'] = np.nan
        df_analise['Atraso_Min_Dezenas'] = np.nan
        df_analise['Atraso_Max_Dezenas'] = np.nan
        
        # Dicionário para rastrear o último concurso de cada dezena para cálculo de atraso "antes do sorteio"
        # Este é um rastreador dinâmico, diferente do ult_sort_dez_map global.
        last_appearance_before_current = {dezena: 0 for dezena in range(1, 61)} # 0 significa que nunca saiu ou saiu no concurso 0
        
        for index, row in df_analise.iterrows():
            current_concurso = row['Concurso']
            sorted_numbers = row['Números Sorteados Lista']
            
            if isinstance(sorted_numbers, list) and len(sorted_numbers) == 6:
                current_atrasos = []
                for dezena in sorted_numbers:
                    # Atraso = (Concurso atual - Última aparição da dezena) - 1 (se a dezena saiu)
                    # Se a dezena nunca saiu (last_appearance_before_current[dezena] == 0),
                    # então seu atraso é o próprio número do concurso - 1 (ou algum valor alto inicial)
                    
                    # Se a dezena apareceu, seu atraso ANTES deste sorteio é:
                    if last_appearance_before_current.get(dezena, 0) == 0:
                        # Se nunca saiu ou saiu no concurso 0, o atraso é alto (ou Nan)
                        # Depende da sua convenção para dezenas "virgens".
                        # Aqui, vamos considerar um atraso como 'current_concurso - 1' para simplicidade.
                        current_atrasos.append(current_concurso - 1)
                    else:
                        current_atrasos.append(current_concurso - last_appearance_before_current[dezena] - 1)
                
                # Se não houver números sorteados válidos ou se os atrasos forem vazios
                if current_atrasos:
                    df_analise.loc[index, 'Atraso_Medio_Dezenas'] = np.mean(current_atrasos)
                    df_analise.loc[index, 'Atraso_Min_Dezenas'] = np.min(current_atrasos)
                    df_analise.loc[index, 'Atraso_Max_Dezenas'] = np.max(current_atrasos)
            
                # Atualiza a última aparição para as dezenas que acabaram de sair
                for dezena in sorted_numbers:
                    last_appearance_before_current[dezena] = current_concurso
            else:
                df_analise.loc[index, 'Atraso_Medio_Dezenas'] = np.nan
                df_analise.loc[index, 'Atraso_Min_Dezenas'] = np.nan
                df_analise.loc[index, 'Atraso_Max_Dezenas'] = np.nan

    # Sumários que precisam de df_analise completo
    mapa_temporal_ocorrencia = calcular_mapa_temporal_ocorrencia(df_analise)
    ritmo_numerico = calcular_ritmo_numerico(df_analise)
    correlacao_dezenas = calcular_correlacao_dezenas(df_analise)
    sumarios_combinacoes = calcular_frequencia_combinacoes(df_analise)

    # Agrupa todos os sumários para serem salvos
    sumarios_avancados_parte1 = {
        'Frequencia_Dezenas': freq_dezenas_map, # Este é um dicionário, precisa ser DataFrame
        'Atraso_Atual_Dezenas': ult_sort_dez_map # Este é um dicionário, precisa ser DataFrame
    }
    # Reformatando para DataFrame, pois as funções retornam dicionários/listas
    sumarios_avancados_parte1['Frequencia_Dezenas'] = pd.DataFrame(freq_dezenas_map.items(), columns=['Dezena', 'Frequência']).sort_values(by='Frequência', ascending=False)
    sumarios_avancados_parte1['Atraso_Atual_Dezenas'] = pd.DataFrame(ult_sort_dez_map.items(), columns=['Dezena', 'Ultimo_Concurso_Saida']).sort_values(by='Dezena')
    # Adicionando o cálculo de atraso real (concurso atual - ultimo_concurso_saida)
    sumarios_avancados_parte1['Atraso_Atual_Dezenas']['Atraso_Real'] = df_analise['Concurso'].max() - sumarios_avancados_parte1['Atraso_Atual_Dezenas']['Ultimo_Concurso_Saida']


    sumarios_avancados_parte2 = {
        'Mapa_Temporal_Ocorrencia': mapa_temporal_ocorrencia,
        'Ritmo_Numerico': ritmo_numerico,
        'Correlacao_Dezenas': correlacao_dezenas
    }
    sumarios_assinaturas_parte3 = sumarios_combinacoes # Já é um dicionário de DFs

    # Adicione a reordenação das colunas conforme o seu layout desejado
    # Mantenha as colunas originais na frente
    original_columns = df.columns.tolist() # Captura as colunas originais do DataFrame de entrada
    
    # Lista de novas colunas que serão adicionadas e devem ir no final
    new_analysis_columns = [
        # Colunas de processamento básico
        'Números Sorteados Lista',
        # Colunas da Parte 1 (calcular_estatisticas_avancadas)
        'Soma dos Números', 'Média Aritmética', 'Desvio Padrão',
        'Números Pares', 'Números Ímpares', 'Números Primos',
        'Repetidos no Concurso Anterior', 'Múltiplos de 3', 
        'Números de Fibonacci', 'Números Triangulares',
        'Números na Moldura', 'Números no Centro',
        'Indicador_Padrao', 'Amplitude_Dezenas', 'Maior_Salto_Numerico',
        'Menor_Salto_Numerico', 'Qtd_Dezenas_Vizinhos', 'Maior_Sequencia_Consecutiva',
        'Soma_Digitos_Dezenas', 'Qtd_Terminacoes_Repetidas', 
        'Qtd_Numeros_Primeira_Linha', 'Qtd_Numeros_Ultima_Linha', 'Proporcao_Par_Impar',
        'Números_Ant_1', 'Números_Ant_2', 'Números_Ant_3', # Adicionadas aqui
        # Colunas da Parte 2 (calcular_estatisticas_financeiras_e_temporais)
        'Premio_Por_Ganhador_6_acertos', 'Premio_Por_Ganhador_5_acertos', 'Premio_Por_Ganhador_4_acertos',
        'Ano', 'Mes', 'Dia_Semana', 'Dia_Mes', 'Semana_Ano', 'Dia_Ano', 
        'Eh_Feriado', 'Proximo_Feriado', 'Fase_Lua',
        # Colunas da Parte 3 (calcular_assinaturas_e_novas_analises)
        'Dezenas_Ausentes', 'Qtd_Q1', 'Qtd_Q2', 'Qtd_Q3', 'Qtd_Q4',
        'Qtd_Dezenas_Coluna1', 'Qtd_Dezenas_Coluna2', 'Qtd_Dezenas_Coluna3',
        'Qtd_Dezenas_Coluna4', 'Qtd_Dezenas_Coluna5', 'Qtd_Dezenas_Coluna6',
        'Múltiplos de 5', 'PCA_Component_1', 'PCA_Component_2', 'Cluster_PCA',
        'Assinatura_Par_Impar', 'Assinatura_Primo', 'Assinatura_Moldura_Centro',
        'Assinatura_Quadrantes',
        # Colunas adicionais de atraso médio/min/max
        "Atraso_Medio_Dezenas", "Atraso_Min_Dezenas", "Atraso_Max_Dezenas",
        # Cluster de Dezenas
        "Cluster_Dezenas"
    ]

    # Cria a ordem final das colunas, garantindo que todas as colunas existem
    # e que as novas colunas são adicionadas ao final, se existirem
    final_column_order = [col for col in original_columns + new_analysis_columns if col in df_analise.columns]
    df_analise = df_analise[final_column_order]

    # Retorna o DataFrame final e os sumários
    return df_analise, sumarios_avancados_parte1, sumarios_avancados_parte2, sumarios_assinaturas_parte3


# Bloco principal de execução
if __name__ == "__main__":
    print("Iniciando a análise da Mega Sena...")
    if not os.path.exists('dados_sena'):
        os.makedirs('dados_sena')
        print(f"Diretório '{os.path.join(os.getcwd(), 'dados_sena')}' criado.")

    try:
        print(f"Tentando ler o arquivo de histórico: '{EXCEL_HISTORICO_FILE}'")

        # Define os converters para colunas financeiras e a data
        # ATENÇÃO: É CRÍTICO que o formato da data aqui corresponda ao seu Excel.
        # Se for 'YYYY-MM-DD', remova dayfirst=True. Se for 'DD/MM/YYYY', mantenha.
        # Se for 'DD-MM-YYYY', ajuste o format.
        # Ex: '2025-08-07 00:00:00' sugere um formato que o pandas geralmente detecta
        # mas pode haver inconsistências no meio.
        
        # O parse_dates é a melhor abordagem para datas.
        # O converters_map é para as colunas financeiras com vírgula como separador decimal.
        converters_map = {
            'Premio 6 acertos (R$)': lambda x: str(x).replace('.', '').replace(',', '.'),
            'Premio 5 acertos (R$)': lambda x: str(x).replace('.', '').replace(',', '.'),
            'Premio 4 acertos (R$)': lambda x: str(x).replace('.', '').replace(',', '.'),
            'Média Aritmética': lambda x: str(x).replace('.', '').replace(',', '.'),
            'Desvio Padrão': lambda x: str(x).replace('.', '').replace(',', '.')
        }
        
        # Tenta ler o arquivo com parse_dates e converters.
        # A ordem de leitura é importante: se o parse_dates for bem sucedido, o pd.to_datetime dentro da função
        # processar_dados_mega_sena não precisará de 'coerce' para essas linhas.
        try:
            # PRINCIPAL CORREÇÃO PARA A DATA AQUI:
            # pd.read_excel tenta inferir a data. Se falhar para algumas linhas, o 'coerce' no processar_dados_mega_sena vai atuar.
            # Se seu Excel usa um formato específico como DD/MM/YYYY, adicione date_format='%d/%m/%Y'
            # Se for '2025-08-07', o pandas geralmente detecta automaticamente.
            # Verifique se o nome da coluna 'Data Sorteio' está exato no seu Excel.
            df_historico = pd.read_excel(
                EXCEL_HISTORICO_FILE, 
                converters=converters_map, 
                parse_dates=['Data Sorteio'], # Adiciona esta linha
                dayfirst=True # Tenta DD/MM/YYYY primeiro. Remova se seu formato for YYYY-MM-DD
            )
            print("Leitura do Excel com parse_dates e converters concluída.")
            
            # Converte colunas para numérico após a leitura, se os converters foram usados
            for col in converters_map.keys():
                if col in df_historico.columns:
                    df_historico[col] = pd.to_numeric(df_historico[col], errors='coerce')

        except Exception as e:
            print(f"Aviso: Erro ao ler Excel com configurações avançadas (parse_dates/converters): {e}")
            print("Tentando ler sem configs e fazendo conversão manual posteriormente.")
            # Fallback: tenta ler sem as configurações de data/conversores.
            # A conversão manual da data e dos prêmios ocorrerá dentro de processar_dados_mega_sena.
            df_historico = pd.read_excel(EXCEL_HISTORICO_FILE)
            print("Leitura do Excel sem configurações avançadas concluída.")

        # Verifica se o DataFrame histórico está vazio após a leitura
        if df_historico.empty:
            print("Erro: O DataFrame de histórico está vazio após a leitura. Verifique o arquivo Excel.")
        else:
            # Agora, passe o DataFrame lido para a função de processamento
            df_final_output, sumarios_p1, sumarios_p2, sumarios_p3 = processar_dados_mega_sena(df_historico.copy())

            # Salva todos os DataFrames em diferentes abas do mesmo arquivo Excel
            with pd.ExcelWriter(EXCEL_ANALISE_FILE, engine='xlsxwriter') as writer:
                # Renomeia a aba principal para Analise_Por_Concurso
                df_final_output.to_excel(writer, sheet_name='Analise_Por_Concurso', index=False)
                
                # Salva os sumários de parte 1
                for name, df_summary in sumarios_p1.items():
                    if not df_summary.empty:
                        df_summary.to_excel(writer, sheet_name=name, index=False)
                
                # Salva os sumários de parte 2
                for name, df_summary in sumarios_p2.items():
                    if not df_summary.empty:
                        # Correlacao_Dezenas é uma matriz, não um dataframe simples.
                        # Para salvar em Excel, pode ser necessário resetar o índice
                        if name == 'Correlacao_Dezenas':
                            df_summary.index.name = 'Dezena_Origem' # Define um nome para o índice
                            df_summary.to_excel(writer, sheet_name=name, index=True) # Salva o índice
                        else:
                            df_summary.to_excel(writer, sheet_name=name, index=False)
                
                # Salva os sumários de parte 3 (assinaturas e outros)
                for name, df_summary in sumarios_p3.items():
                    if not df_summary.empty:
                        df_summary.to_excel(writer, sheet_name=name, index=False)

            print(f"\nAnálise concluída! Dados com cálculos adicionais salvos em '{EXCEL_ANALISE_FILE}'")

    except FileNotFoundError:
        print(f"\nErro: Certifique-se de que o arquivo '{EXCEL_HISTORICO_FILE}' está no diretório correto.")
        print(f"Esperado em: {os.path.abspath(EXCEL_HISTORICO_FILE)}")
    except Exception as e:
        import traceback
        print(f"\nOcorreu um erro inesperado durante a análise: {e}")
        traceback.print_exc() # Imprime o traceback completo para depuração