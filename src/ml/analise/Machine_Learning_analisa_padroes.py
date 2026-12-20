# Machine_Learning_analisa_padroes.py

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
from collections import Counter # Para contagem de frequências
# Indicadores tecnicos (RSI, Stochastic, SMA).
# Tenta usar a biblioteca 'ta'. Se ela nao estiver instalada (ex: falhou o pip,
# ou Python muito novo), cai num fallback em pandas puro com a MESMA API — assim
# o script roda igual, com ou sem a lib externa, sem quebrar em 'ModuleNotFoundError'.
try:
    import ta  # Biblioteca para indicadores tecnicos (RSI, Stochastic, etc.)
    _TA_REAL = True
except ImportError:
    _TA_REAL = False
    import numpy as _np_ta

    class _TaTrendFallback:
        @staticmethod
        def sma_indicator(series, window=10, fillna=False):
            mp = 0 if fillna else window
            r = series.rolling(window=window, min_periods=mp).mean()
            return r

    class _TaMomentumFallback:
        # Formulas identicas as da biblioteca 'ta' (v0.11) para bater byte-a-byte.
        @staticmethod
        def rsi(series, window=14, fillna=False):
            diff = series.diff(1)
            up = diff.where(diff > 0, 0.0)
            down = -diff.where(diff < 0, 0.0)
            mp = 0 if fillna else window
            emaup = up.ewm(alpha=1.0 / window, min_periods=mp, adjust=False).mean()
            emadn = down.ewm(alpha=1.0 / window, min_periods=mp, adjust=False).mean()
            rs = emaup / emadn
            out = pd.Series(
                _np_ta.where(emadn == 0, 100.0, 100.0 - (100.0 / (1.0 + rs))),
                index=series.index,
            )
            return out

        @staticmethod
        def stoch(high, low, close, window=14, smooth_window=3, fillna=False):
            mp = 0 if fillna else window
            smin = low.rolling(window, min_periods=mp).min()
            smax = high.rolling(window, min_periods=mp).max()
            k = 100.0 * (close - smin) / (smax - smin)
            return k.fillna(50.0) if fillna else k

        @staticmethod
        def stoch_signal(high, low, close, window=14, smooth_window=3, fillna=False):
            mp_k = 0 if fillna else window
            smin = low.rolling(window, min_periods=mp_k).min()
            smax = high.rolling(window, min_periods=mp_k).max()
            k = 100.0 * (close - smin) / (smax - smin)
            mp_d = 0 if fillna else smooth_window
            d = k.rolling(smooth_window, min_periods=mp_d).mean()
            return d.fillna(50.0) if fillna else d

    class _TaShim:
        trend = _TaTrendFallback()
        momentum = _TaMomentumFallback()

    ta = _TaShim()
    logging.warning(
        "Biblioteca 'ta' nao encontrada — usando fallback em pandas puro para os "
        "indicadores tecnicos (SMA/RSI/Stochastic). Resultado equivalente."
    )

# Configurações de logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")

# Paths
ARQUIVO_DADOS_PROCESSADOS = os.path.join("dados_processados", "dados_final.pkl")
PASTA_RELATORIOS = "relatorios_analise"
PASTA_PADROES = os.path.join(PASTA_RELATORIOS, "analise_padroes")
os.makedirs(PASTA_PADROES, exist_ok=True)

def carregar_dados():
    """Carrega os dados pré-processados."""
    if not os.path.exists(ARQUIVO_DADOS_PROCESSADOS):
        logging.error(f"❌ Arquivo de dados processados não encontrado: {ARQUIVO_DADOS_PROCESSADOS}")
        return None
    df = pd.read_pickle(ARQUIVO_DADOS_PROCESSADOS)
    df = _normalizar_dtypes_pos_pickle(df)
    logging.info(f"✔️ Dados processados carregados: {df.shape[0]} linhas, {df.shape[1]} colunas.")
    
    # Garantir que 'Concurso' seja o índice e esteja ordenado para análises temporais
    if 'Concurso' in df.columns:
        df = df.sort_values(by='Concurso').set_index('Concurso')
    else:
        logging.warning("⚠️ Coluna 'Concurso' não encontrada. A ordem temporal pode ser inconsistente.")
    
    return df

def pre_processar_colunas(df):
    """
    Realiza o pré-processamento robusto das colunas do DataFrame,
    convertendo tipos 'object' para numérico e tratando NaNs.
    """
    logging.info("🔧 Iniciando pré-processamento de tipos de dados para análise de padrões...")
    df_processed = df.copy()
    
    # Lista de colunas que sabemos que deveriam ser numéricas, mas podem vir como 'object'
    # Esta lista deve ser o mais abrangente possível, incluindo todas as X_..._ValorCalculado
    # e outras features que você espera que sejam numéricas.
    numeric_cols_to_check = [
        'Soma_Total', 'Qtd_Pares', 'Qtd_Impares', 'Media', 'Valor_Acumulado',
        'Premio_Por_Ganhador_6_acertos', 'Premio_Por_Ganhador_5_acertos', 'Premio_Por_Ganhador_4_acertos',
        'Ano', 'Mes', 'Dia_Mes', 'Semana_Ano', 'Dia_Ano',
        'Múltiplos de 5', 'PCA_Component_1', 'PCA_Component_2',
        'Altitude (°)', 'Azimute (°)', 'Distância (km)', 'Declinação (°)', 'Ascensão Reta (°)',
        'Ecl. Longitude (°)','Ecl. Latitude (°)', 'Paralaxe Horizontal (°)', 'Tempo Sideral Local (°)',
        'Dist. Sol-Lua (°)', 'Vel. Angular Lua (°/h)', 'Fase (°)', 'Iluminação (%)',
        'Entropia_Frequencia_Janela', 'Pos_3D_Densidade_Media', 'Pos_3D_Variancia_Densidade', 'Pos_3D_Entropia_Posicional',
        'FaseLua_Signo_FaseNum', 'FaseLua_Signo_ProbFase', 'FaseLua_Signo_SignoNum', 'FaseLua_Signo_ProbSigno',
        'Eh_Feriado', 'Proximo_Feriado', 'Qtd_Q1', 'Qtd_Q2', 'Qtd_Q3', 'Qtd_Q4',
        'Qtd_Dezenas_Coluna1', 'Qtd_Dezenas_Coluna2', 'Qtd_Dezenas_Coluna3', 'Qtd_Dezenas_Coluna4', 'Qtd_Dezenas_Coluna5', 'Qtd_Dezenas_Coluna6',
        'Cluster_PCA', 'Cluster_Dezenas', # Estes podem ser categóricos ou numéricos
        'Estado Orbital', 'Fase Nome', 'Signo Lua', 'Nodo Norte', # Estes serão convertidos de categóricos para numéricos
        # Adicionando as 60 features de frequência posicional 3D
    ]
    numeric_cols_to_check.extend([f'Pos_3D_Freq_{j+1:02d}' for j in range(60)])
    
    # Adicionando todas as colunas X_..._ValorCalculado e outras que podem ser numéricas
    for col in df_processed.columns:
        if col.startswith('X_') and col.endswith('_ValorCalculado') and col not in numeric_cols_to_check:
            numeric_cols_to_check.append(col)
        elif col.startswith('X_Signo_') and col not in numeric_cols_to_check:
            numeric_cols_to_check.append(col)
        # Adicione outras colunas genéricas que podem ter vindo como object mas são numéricas
        elif col in ['Freq_Matriz_Posicao', 'Prob_Condicional', 'Tendencia_Crescente', 'Tendencia_Decrescente',
                     'Padrao_Quadrado', 'Padrao_Cruz', 'Padrao_ZigZag', 'RepeticaoTotal', 'RepeticaoParcial',
                     'Classificacao_RF', 'Classificacao_GB', 'Valida_KFold_5', 'Treino_PenalizacaoErros',
                     'Resumo_Treino', 'Par', 'Impar', 'Primo', 'Sequencia2', 'Sequencia3', 'Diagonal2', 'Diagonal3',
                     'Diagonal4', 'PadraoL', 'DivisivelPor2', 'DivisivelPor3', 'DivisivelPor4', 'DivisivelPor5',
                     'ProximoDe_1', 'ProximoDe_2', 'PremioAlto'] and col not in numeric_cols_to_check:
            numeric_cols_to_check.append(col)


    for col in numeric_cols_to_check:
        if col in df_processed.columns:
            # Explicitamente garante que a coluna é uma Series se for um DataFrame de 1 coluna
            if isinstance(df_processed[col], pd.DataFrame) and df_processed[col].shape[1] == 1:
                df_processed[col] = df_processed[col].iloc[:, 0]
                logging.warning(f"⚠️ Coluna '{col}' foi inicialmente um DataFrame de uma coluna. Convertida para Series para processamento.")
            elif isinstance(df_processed[col], pd.DataFrame) and df_processed[col].shape[1] > 1:
                logging.error(f"❌ Erro: Coluna '{col}' é um DataFrame com múltiplas colunas. Não é esperado. Pulando processamento desta coluna.")
                continue # Pula esta coluna se for um DataFrame de múltiplas colunas inesperado

            # Obtém o dtype para o log de forma segura
            initial_dtype_info = df_processed[col].dtype if isinstance(df_processed[col], pd.Series) else type(df_processed[col]).__name__
            logging.debug(f"Processando coluna: '{col}' - Tipo atual: {type(df_processed[col])} - dtype inicial: {initial_dtype_info}")

            # NEW: More robust handling of non-scalar elements (lists, arrays, etc.)
            def value_converter(val):
                if pd.isna(val):
                    return np.nan
                if isinstance(val, (int, float, np.number)):
                    return val
                if isinstance(val, (list, np.ndarray)):
                    if len(val) == 1:
                        # Tenta converter lista de um elemento para escalar
                        try:
                            return float(val[0])
                        except (ValueError, TypeError):
                            logging.warning(f"⚠️ Erro ao converter lista de um elemento '{val[0]}' para numérico. Retornando NaN.")
                            return np.nan
                    elif len(val) > 1:
                        # Para listas com múltiplos elementos, tenta converter para numérico e tirar a média
                        try:
                            numeric_values = [float(x) for x in val if isinstance(x, (int, float, np.number)) or (isinstance(x, str) and x.replace('.', '', 1).isdigit())]
                            if numeric_values:
                                return np.mean(numeric_values)
                            else:
                                logging.warning(f"⚠️ Lista em célula não contém valores numéricos válidos. Retornando NaN. Valor: {val}")
                                return np.nan
                        except (ValueError, TypeError):
                            logging.warning(f"⚠️ Erro ao processar lista multi-elemento para numérico. Retornando NaN. Valor: {val}")
                            return np.nan
                    else: # Lista vazia
                        return np.nan
                if isinstance(val, str):
                    try:
                        return float(val)
                    except ValueError:
                        logging.warning(f"⚠️ String '{val}' não pode ser convertida para numérico. Retornando NaN.")
                        return np.nan # Não pode converter string para número
                # Para qualquer outro tipo de objeto complexo
                logging.warning(f"⚠️ Tipo de dado inesperado na célula: {type(val)}. Retornando NaN. Valor: {val}")
                return np.nan

            # Aplica o conversor robusto à coluna
            df_processed[col] = df_processed[col].apply(value_converter)
            logging.info(f"Coluna '{col}' processada com o conversor de valores robusto.")

            # Step 2: Convert 'object' type columns (which might now contain numbers as strings)
            if pd.api.types.is_object_dtype(df_processed[col]):
                logging.info(f"Convertendo coluna categórica/object '{col}' para numérica (Label Encoding ou Coerção).")
                try:
                    df_processed[col] = df_processed[col].astype('category').cat.codes
                    df_processed[col] = df_processed[col].replace(-1, np.nan) # Trata -1 para categorias ausentes
                    logging.info(f"Coluna '{col}' convertida para códigos categóricos.")
                except Exception as e:
                    logging.warning(f"⚠️ Erro ao converter coluna '{col}' para categoria/códigos: {e}. Tentando converter para numérico diretamente.")
                    df_processed[col] = pd.to_numeric(df_processed[col], errors='coerce')

            # Step 3: Convert boolean columns to integer (0 or 1)
            elif pd.api.types.is_bool_dtype(df_processed[col]):
                logging.info(f"Convertendo coluna booleana '{col}' para numérica (0/1).")
                df_processed[col] = df_processed[col].astype(int)
            
            # Step 4: Coerção final para numérico para quaisquer tipos não numéricos remanescentes
            if not pd.api.types.is_numeric_dtype(df_processed[col]):
                logging.warning(f"⚠️ Coluna '{col}' ainda contém valores não numéricos após pré-processamento inicial. Coerção final para numérico.")
                df_processed[col] = pd.to_numeric(df_processed[col], errors='coerce')
                
            # Step 5: Preencher NaNs
            if df_processed[col].isnull().any():
                mean_val = df_processed[col].mean()
                if np.isnan(mean_val):
                    df_processed[col] = df_processed[col].fillna(0)
                    logging.warning(f"⚠️ Coluna '{col}' estava completamente NaN. Preenchida com 0.")
                else:
                    df_processed[col] = df_processed[col].fillna(mean_val)
                    logging.warning(f"⚠️ NaNs preenchidos na feature '{col}' com a média.")
        else:
            logging.debug(f"Coluna '{col}' não encontrada no DataFrame para pré-processamento de tipos.")

    logging.info("✅ Pré-processamento de tipos de dados concluído.")
    return df_processed


def analisar_frequencia_e_atraso(df, num_min=1, num_max=60):
    """
    Calcula a frequência e o atraso (número de concursos desde a última aparição)
    para cada número individual.
    """
    logging.info("📊 Analisando frequência e atraso dos números...")
    
    if 'Resultado' not in df.columns:
        logging.warning("⚠️ Coluna 'Resultado' não encontrada. Pulando análise de frequência e atraso.")
        return df, {}, {} # Retorna dicionários vazios para frequencias e atrasos

    # Certificar que 'Resultado' é uma lista de inteiros
    # Adicionando tratamento para strings que podem ser listas (ex: "[1, 2, 3]")
    def safe_parse_list(val):
        if isinstance(val, str):
            try:
                # Tenta avaliar a string como uma lista Python
                return [int(n) for n in eval(val) if isinstance(n, (int, float))]
            except (SyntaxError, NameError):
                # Se não for uma string de lista, tenta splitar por vírgula
                return [int(s.strip()) for s in val.split(',') if s.strip().isdigit()]
        elif isinstance(val, (list, np.ndarray)):
            return [int(n) for n in val if isinstance(n, (int, float))]
        return []

    df['Resultado_List'] = df['Resultado'].apply(safe_parse_list)

    # Frequência
    all_numbers = [num for sublist in df['Resultado_List'] for num in sublist]
    freq_counts = Counter(all_numbers)
    total_sorteios = len(df)
    
    # Frequência relativa por número (total de vezes que o número apareceu / total de números sorteados em todos os concursos)
    frequencias = {num: freq_counts.get(num, 0) / (total_sorteios * 6) for num in range(num_min, num_max + 1)}
    
    # Atraso
    atrasos = {}
    last_appearance = {num: -1 for num in range(num_min, num_max + 1)} # -1 indica nunca apareceu
    
    # Iterar de forma reversa para calcular o atraso corretamente
    for idx in reversed(df.index): # Use df.index para iterar sobre o índice do DataFrame
        current_concurso_numbers = df.loc[idx, 'Resultado_List']
        
        for num in range(num_min, num_max + 1):
            if num in current_concurso_numbers:
                last_appearance[num] = idx # Atualiza o último concurso de aparição
            
            if last_appearance[num] != -1:
                # O atraso é a diferença entre o concurso atual e o último que apareceu
                atrasos[num] = df.index.get_loc(idx) - df.index.get_loc(last_appearance[num])
            else:
                # Se nunca apareceu, o atraso é o número de concursos até agora + 1 (ou um valor alto)
                atrasos[num] = len(df) - df.index.get_loc(idx) # Atraso relativo ao início do dataset

    # Adicionar novas features ao DataFrame
    df['Media_Frequencia_Numeros_Sorteados'] = df['Resultado_List'].apply(lambda nums: np.mean([frequencias.get(n, 0) for n in nums]) if nums else np.nan)
    df['Media_Atraso_Numeros_Sorteados'] = df['Resultado_List'].apply(lambda nums: np.mean([atrasos.get(n, 0) for n in nums]) if nums else np.nan)

    logging.info("✅ Análise de frequência e atraso concluída.")
    return df, frequencias, atrasos


def calcular_indicadores_tecnicos(df, features_para_indicadores=None):
    """
    Calcula indicadores técnicos (MA, RSI, Stochastic) para features numéricas selecionadas.
    """
    logging.info("📈 Calculando indicadores técnicos (MA, RSI, Stochastic)...")
    
    if features_para_indicadores is None:
        features_para_indicadores = [
            'Soma_Total', 'Media', 'Qtd_Pares', 'Valor_Acumulado',
            'Premio_Por_Ganhador_6_acertos', 'Premio_Por_Ganhador_5_acertos', 'Premio_Por_Ganhador_4_acertos',
            'Entropia_Frequencia_Janela', 'Pos_3D_Densidade_Media'
        ]
    
    df_result = df.copy()

    for feature in features_para_indicadores:
        if feature in df_result.columns and pd.api.types.is_numeric_dtype(df_result[feature]):
            # Média Móvel Simples (SMA)
            df_result[f'{feature}_SMA_10'] = ta.trend.sma_indicator(df_result[feature], window=10)
            df_result[f'{feature}_SMA_20'] = ta.trend.sma_indicator(df_result[feature], window=20)
            
            # RSI (Índice de Força Relativa)
            # O RSI precisa de uma série de "fechamento" (close), aqui usamos a própria feature
            df_result[f'{feature}_RSI_14'] = ta.momentum.rsi(df_result[feature], window=14)
            
            # Stochastic Oscillator (requer high, low, close)
            # Para simplificar, podemos usar a própria feature como high, low e close
            # Ou usar min/max da janela se a feature for uma "soma" ou "valor"
            # Vamos usar a feature como 'close' e min/max da janela como 'low'/'high'
            # Isso é uma simplificação, mas permite calcular o indicador.
            df_result[f'{feature}_Stoch_K_14'] = ta.momentum.stoch(
                high=df_result[feature].rolling(window=14).max(),
                low=df_result[feature].rolling(window=14).min(),
                close=df_result[feature],
                window=14,
                fillna=True 
            )
            df_result[f'{feature}_Stoch_D_3'] = ta.momentum.stoch_signal(
                high=df_result[feature].rolling(window=14).max(),
                low=df_result[feature].rolling(window=14).min(),
                close=df_result[feature],
                window=14,
                fillna=True
            )
        else:
            logging.warning(f"⚠️ Feature '{feature}' não encontrada ou não é numérica. Indicadores não calculados para ela.")
            
    logging.info("✅ Cálculo de indicadores técnicos concluído.")
    return df_result


def analisar_correlacao_entre_features(df, top_n_features=20):
    """
    Calcula e visualiza a matriz de correlação entre as principais features numéricas.
    """
    logging.info("🔗 Analisando correlação entre features...")
    
    # Selecionar apenas as colunas numéricas para a correlação
    numeric_df = df.select_dtypes(include=np.number)
    
    # Remover colunas com muitos NaNs ou variância zero que podem causar problemas
    numeric_df = numeric_df.dropna(axis=1, how='all') # Remove colunas totalmente NaN
    numeric_df = numeric_df.loc[:, numeric_df.std() > 0] # Remove colunas com variância zero
    
    if numeric_df.empty:
        logging.warning("⚠️ Nenhum dado numérico válido para análise de correlação.")
        return

    # Se houver muitas colunas, selecione um subconjunto para o heatmap para melhor visualização
    if numeric_df.shape[1] > top_n_features:
        # Selecionar as top N features mais correlacionadas com 'Soma_Total' (se existir)
        if 'Soma_Total' in numeric_df.columns:
            correlations = numeric_df.corr()['Soma_Total'].abs().sort_values(ascending=False)
            top_features = correlations.index[:top_n_features].tolist()
            corr_matrix = numeric_df[top_features].corr()
            logging.info(f"Calculando correlação para as top {top_n_features} features mais correlacionadas com 'Soma_Total'.")
        else:
            # Se 'Soma_Total' não existir, apenas pegue as primeiras N colunas
            top_features = numeric_df.columns[:top_n_features].tolist()
            corr_matrix = numeric_df[top_features].corr()
            logging.info(f"Calculando correlação para as primeiras {top_n_features} features numéricas.")
    else:
        corr_matrix = numeric_df.corr()
        logging.info("Calculando correlação para todas as features numéricas.")

    plt.figure(figsize=(14, 12))
    sns.heatmap(corr_matrix, annot=True, cmap='coolwarm', fmt=".2f", linewidths=.5)
    plt.title("Matriz de Correlação entre Features Selecionadas")
    plt.tight_layout()
    caminho_grafico = os.path.join(PASTA_PADROES, "matriz_correlacao_avancada.png")
    plt.savefig(caminho_grafico)
    plt.close()
    logging.info(f"📈 Matriz de correlação salva: {caminho_grafico}")
    
    # Opcional: Salvar a matriz de correlação completa em um CSV
    corr_matrix_full = numeric_df.corr()
    caminho_csv = os.path.join(PASTA_PADROES, "matriz_correlacao_completa.csv")
    corr_matrix_full.to_csv(caminho_csv)
    logging.info(f"📄 Matriz de correlação completa salva em: {caminho_csv}")


def detectar_padroes_especificos(df):
    """
    Detecta e gera features para padrões específicos como:
    - Sequências de números (ex: 1,2,3)
    - Padrões de pares/ímpares consecutivos
    - Números primos, Fibonacci
    - Terminações de números
    """
    logging.info("🔍 Detectando padrões específicos e gerando novas features...")
    df_result = df.copy()

    if 'Resultado' not in df_result.columns:
        logging.warning("⚠️ Coluna 'Resultado' não encontrada. Pulando detecção de padrões específicos.")
        return df_result

    # Certificar que 'Resultado' é uma lista de inteiros
    # Adicionando tratamento para strings que podem ser listas (ex: "[1, 2, 3]")
    def safe_parse_list(val):
        if isinstance(val, str):
            try:
                # Tenta avaliar a string como uma lista Python
                return [int(n) for n in eval(val) if isinstance(n, (int, float))]
            except (SyntaxError, NameError):
                # Se não for uma string de lista, tenta splitar por vírgula
                return [int(s.strip()) for s in val.split(',') if s.strip().isdigit()]
        elif isinstance(val, (list, np.ndarray)):
            return [int(n) for n in val if isinstance(n, (int, float))]
        return []

    df_result['Resultado_List'] = df_result['Resultado'].apply(safe_parse_list)

    # --- Padrões de Sequência ---
    def count_consecutive(numbers):
        count = 0
        max_consecutive = 0
        if not numbers: return 0
        for i in range(len(numbers) - 1):
            if numbers[i+1] - numbers[i] == 1:
                count += 1
            else:
                max_consecutive = max(max_consecutive, count)
                count = 0
        max_consecutive = max(max_consecutive, count)
        return max_consecutive + 1 if max_consecutive > 0 else 0 # +1 para incluir o primeiro número da sequência

    df_result['Qtd_Sequencias_2'] = df_result['Resultado_List'].apply(lambda x: 1 if count_consecutive(x) >= 2 else 0)
    df_result['Qtd_Sequencias_3'] = df_result['Resultado_List'].apply(lambda x: 1 if count_consecutive(x) >= 3 else 0)
    
    # --- Padrões de Pares/Ímpares Consecutivos ---
    def count_consecutive_parity(numbers):
        if not numbers: return {'even': 0, 'odd': 0}
        parities = [(n % 2 == 0) for n in numbers] # True for even, False for odd
        max_consecutive_even = 0
        max_consecutive_odd = 0
        current_consecutive_even = 0
        current_consecutive_odd = 0

        for i in range(len(parities)):
            if parities[i]: # Even
                current_consecutive_even += 1
                max_consecutive_odd = max(max_consecutive_odd, current_consecutive_odd)
                current_consecutive_odd = 0
            else: # Odd
                current_consecutive_odd += 1
                max_consecutive_even = max(max_consecutive_even, current_consecutive_even)
                current_consecutive_even = 0
        
        max_consecutive_even = max(max_consecutive_even, current_consecutive_even)
        max_consecutive_odd = max(max_consecutive_odd, current_consecutive_odd)
        return {'even': max_consecutive_even, 'odd': max_consecutive_odd}

    df_result['Max_Consec_Pares'] = df_result['Resultado_List'].apply(lambda x: count_consecutive_parity(x)['even'])
    df_result['Max_Consec_Impares'] = df_result['Resultado_List'].apply(lambda x: count_consecutive_parity(x)['odd'])

    # --- Números Primos e Fibonacci ---
    def is_prime(n):
        if n < 2: return False
        for i in range(2, int(n**0.5) + 1):
            if n % i == 0: return False
        return True

    fib_sequence = {0, 1, 1, 2, 3, 5, 8, 13, 21, 34, 55} # Fibonacci numbers up to 60

    df_result['Qtd_Primos'] = df_result['Resultado_List'].apply(lambda x: sum(1 for n in x if is_prime(n)))
    df_result['Qtd_Fibonacci'] = df_result['Resultado_List'].apply(lambda x: sum(1 for n in x if n in fib_sequence))

    # --- Padrões de Terminação ---
    # Contar a frequência de cada dígito final (0-9) nos números sorteados
    for i in range(10):
        df_result[f'Qtd_Terminacao_{i}'] = df_result['Resultado_List'].apply(lambda x: sum(1 for n in x if n % 10 == i))

    logging.info("✅ Detecção de padrões específicos concluída.")
    return df_result.drop(columns=['Resultado_List']) # Remove a coluna auxiliar


def salvar_dados_atualizados(df_final):
    """
    Salva o DataFrame atualizado com todas as novas features de padrões
    de volta para dados_final.pkl.
    """
    logging.info(f"💾 Salvando dados atualizados com novas features de padrões em: {ARQUIVO_DADOS_PROCESSADOS}")
    try:
        # Resetar o índice 'Concurso' antes de salvar se ele foi definido como índice
        if 'Concurso' in df_final.index.names:
            df_final = df_final.reset_index()
        df_final.to_pickle(ARQUIVO_DADOS_PROCESSADOS)
        logging.info("✔️ Dados atualizados salvos com sucesso.")
    except Exception as e:
        logging.error(f"❌ Erro ao salvar dados atualizados: {e}")


def gerar_relatorios_padroes(df, frequencias, atrasos, output_dir):
    """
    Gera gráficos e um relatório textual da análise de padrões.
    """
    logging.info("⚙️ Gerando relatórios de padrões...")

    # --- Relatório de Frequência e Atraso ---
    relatorio_freq_atraso_path = os.path.join(output_dir, "relatorio_frequencia_atraso.txt")
    with open(relatorio_freq_atraso_path, "w", encoding="utf-8") as f:
        f.write("--- Relatório de Frequência e Atraso dos Números ---\n\n")
        f.write(f"Data de Geração: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        f.write("Frequência dos Números (Relativa):\n")
        f.write(pd.Series(frequencias).sort_values(ascending=False).to_string() + "\n\n")
        f.write("Atraso dos Números (Concursos desde a última aparição):\n")
        f.write(pd.Series(atrasos).sort_values(ascending=False).to_string() + "\n\n")
    logging.info(f"📄 Relatório de frequência e atraso salvo: {relatorio_freq_atraso_path}")

    # --- Gráficos de Frequência e Atraso (Top N) ---
    top_n_plot = 20
    freq_series = pd.Series(frequencias).sort_values(ascending=False).head(top_n_plot)
    atraso_series = pd.Series(atrasos).sort_values(ascending=False).head(top_n_plot)

    plt.figure(figsize=(12, 6))
    sns.barplot(x=freq_series.index, y=freq_series.values, palette='viridis')
    plt.title(f'Top {top_n_plot} Números Mais Frequentes')
    plt.xlabel('Número')
    plt.ylabel('Frequência Relativa')
    plt.grid(axis='y', linestyle='--', alpha=0.7)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "top_frequentes.png"))
    plt.close()
    logging.info(f"📈 Gráfico de top frequentes salvo: {os.path.join(output_dir, 'top_frequentes.png')}")

    plt.figure(figsize=(12, 6))
    sns.barplot(x=atraso_series.index, y=atraso_series.values, palette='magma')
    plt.title(f'Top {top_n_plot} Números Mais Atrasados')
    plt.xlabel('Número')
    plt.ylabel('Atraso (Concursos)')
    plt.grid(axis='y', linestyle='--', alpha=0.7)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "top_atrasados.png"))
    plt.close()
    logging.info(f"📈 Gráfico de top atrasados salvo: {os.path.join(output_dir, 'top_atrasados.png')}")

    # --- Gráficos de Indicadores Técnicos (Exemplos) ---
    # Selecionar algumas features para plotar os indicadores
    features_to_plot_indicators = ['Soma_Total', 'Media']
    for feature in features_to_plot_indicators:
        if f'{feature}_SMA_10' in df.columns:
            plt.figure(figsize=(15, 7))
            plt.plot(df.index, df[feature], label=f'{feature} Original', alpha=0.7)
            plt.plot(df.index, df[f'{feature}_SMA_10'], label=f'{feature} SMA 10', linestyle='--')
            plt.plot(df.index, df[f'{feature}_SMA_20'], label=f'{feature} SMA 20', linestyle=':')
            plt.title(f'Evolução de {feature} com Médias Móveis')
            plt.xlabel('Concurso')
            plt.ylabel(feature)
            plt.legend()
            plt.grid(True, linestyle='--', alpha=0.7)
            plt.tight_layout()
            plt.savefig(os.path.join(output_dir, f'{feature}_com_SMA.png'))
            plt.close()
            logging.info(f"📈 Gráfico de {feature} com SMA salvo.")

        if f'{feature}_RSI_14' in df.columns:
            plt.figure(figsize=(15, 5))
            plt.plot(df.index, df[f'{feature}_RSI_14'], label=f'{feature} RSI 14', color='purple')
            plt.axhline(70, linestyle='--', color='red', label='Sobrecompra (70)')
            plt.axhline(30, linestyle='--', color='green', label='Sobrevenda (30)')
            plt.title(f'Evolução do RSI de {feature}')
            plt.xlabel('Concurso')
            plt.ylabel('RSI')
            plt.legend()
            plt.grid(True, linestyle='--', alpha=0.7)
            plt.tight_layout()
            plt.savefig(os.path.join(output_dir, f'{feature}_RSI.png'))
            plt.close()
            logging.info(f"📈 Gráfico de {feature} com RSI salvo.")
            
    logging.info("✅ Geração de relatórios de padrões concluída.")


def main():
    logging.info("\n" + "="*70)
    logging.info("🔍 Etapa 2.1: Análise de Padrões e Tracking de Tendências Avançado")
    logging.info("="*70 + "\n")

    df = carregar_dados()
    if df is None:
        logging.error("❌ Não foi possível carregar os dados. Certifique-se de que as etapas anteriores foram executadas.")
        return

    # Pré-processar colunas para garantir tipos numéricos e tratar NaNs
    df_processed = pre_processar_colunas(df)

    # 1. Análise de Frequência e Atraso
    df_with_freq_atraso, frequencias, atrasos = analisar_frequencia_e_atraso(df_processed)

    # 2. Cálculo de Indicadores Técnicos
    df_with_indicators = calcular_indicadores_tecnicos(df_with_freq_atraso)

    # 3. Detecção de Padrões Específicos (Sequências, Primos, Fibonacci, Terminações)
    df_with_patterns = detectar_padroes_especificos(df_with_indicators)

    # 4. Análise de Correlação entre Features
    analisar_correlacao_entre_features(df_with_patterns) # Esta função gera gráficos e CSV, não retorna DF modificado

    # Salvar o DataFrame final com todas as novas features
    salvar_dados_atualizados(df_with_patterns)

    # Gerar relatórios visuais e textuais
    # Passamos df_with_patterns para os relatórios, pois ele contém as features e resultados para plotagem
    gerar_relatorios_padroes(df_with_patterns, frequencias, atrasos, PASTA_PADROES)

    logging.info("✅ Análise de Padrões e Tracking de Tendências Avançado concluída!")

if __name__ == "__main__":
    main()
