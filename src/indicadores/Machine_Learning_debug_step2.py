import argparse
import json
import logging
import time
import os
from pathlib import Path
from collections import defaultdict, Counter
import numpy as np
import pandas as pd
import sys
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed
import multiprocessing
import random
import pandas as pd
import numpy as np
import time
import json
import os

import pandas as pd
import numpy as np
from typing import List, Dict, Any
import math
from typing import Dict, List, Set
import pandas as pd
import numpy as np
from typing import List, Dict, Any
import time

import math
import itertools
from collections import Counter
from openpyxl import Workbook, load_workbook
from openpyxl.styles import PatternFill


import logging
from datetime import datetime
import os


# ====================================================================
# VARIÁVEIS DE AMBIENTE E CONSTANTES (Ajuste conforme seu código)
# ====================================================================

# Define o limite de correlação para descarte de features (Indicadores)
CORRELATION_THRESHOLD = 0.05 
# Define o número de concursos seguidos sem acerto para aplicar penalidade de Saturação
# ====================================================================

# ------------------------
# VARIÁVEIS GLOBAIS DE CONTROLE
# ------------------------
TABU_LIST = {}           # {número: rodadas_restantes}
TABU_DURATION = 3        # número de concursos bloqueados após 0 acertos
COOC_MATRIX = {}         # {(n1, n2): frequência de pares sorteados}
DEZENA_COLS = list(range(1, 61))
SATURATION_LIMIT = 5     # ex: dezenas ausentes há 5 concursos
PENALIDADE_SATURACAO = 0.1
YELLOW_FILL = PatternFill(start_color="FFFF00", end_color="FFFF00", fill_type="solid")


# Mockup/Placeholder: Assuma que esta função está definida em outro lugar
# Ex: from utils import logger 
class MockLogger:
    def info(self, msg): print(f"INFO: {msg}")
    def warning(self, msg): print(f"WARNING: {msg}")
    def error(self, msg): print(f"ERROR: {msg}")
    def debug(self, msg): print(f"DEBUG: {msg}")

try:
    logger
except NameError:
    logger = MockLogger()

# Função auxiliar de exemplo: calcule os acertos (deve ser a sua versão real)
def calcular_acertos(palpite: List[int], resultado_real: List[int]) -> int:
    return len(set(palpite) & set(resultado_real))


# ------------------- CONFIG / DEFAULTS -------------------
MIN_HISTORY_DEFAULT = 60
LOG_FMT = "%(asctime)s - %(levelname)s: %(message)s"
# Logs para console durante a execução
logging.basicConfig(level=logging.INFO, format=LOG_FMT)
logger = logging.getLogger("step2_pro")

# Colunas numéricas que contêm dezenas sorteadas (assumindo N1 a N6)
DEZENA_COLS = ['N1', 'N2', 'N3', 'N4', 'N5', 'N6']
# Imputação padrão para valores de features sem histórico
IMPUTATION_NO_HISTORY = -1.0
MIN_HISTORY = 6 # Histórico mínimo para features móveis e de atraso


# Cria pasta de logs se não existir
os.makedirs("logs", exist_ok=True)

# --- Logger principal ---
logger = logging.getLogger()
logger.setLevel(logging.DEBUG)

# --- Handler para o terminal (apenas INFO, WARNING, ERROR, CRITICAL) ---
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)  # exibe tudo de INFO pra cima
console_formatter = logging.Formatter('%(asctime)s - %(levelname)s: %(message)s')
console_handler.setFormatter(console_formatter)

# --- Handler para arquivo (somente DEBUG) ---
debug_filename = f"logs/debug_iteracoes_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
debug_handler = logging.FileHandler(debug_filename, encoding='utf-8')
debug_handler.setLevel(logging.DEBUG)  # captura DEBUG
debug_formatter = logging.Formatter('%(asctime)s - %(levelname)s: %(message)s')
debug_handler.setFormatter(debug_formatter)

# --- Filtro: envia apenas DEBUG para este arquivo ---
class OnlyDebugFilter(logging.Filter):
    def filter(self, record):
        return record.levelno == logging.DEBUG

debug_handler.addFilter(OnlyDebugFilter())

# --- Aplica handlers ---
logger.handlers = [console_handler, debug_handler]

logger.info(f"🪶 Logs de DEBUG serão salvos em: {debug_filename}")
# ============================================================
# 🔧 AJUSTES INTELIGENTES DE PESOS E REPETIÇÕES
# ============================================================

# ============================================================
# FUNÇÃO: selecionar_dezenas_com_peso
# ============================================================

def selecionar_dezenas_com_peso(pesos: dict[int, float], n: int = 6) -> list[int]:
    """
    Seleciona 'n' dezenas com base nos pesos fornecidos.
    A probabilidade de uma dezena ser escolhida é proporcional ao seu peso.
    """
    if not pesos:
        raise ValueError("Dicionário de pesos vazio ou inválido.")

    dezenas = list(pesos.keys())
    valores = np.array(list(pesos.values()), dtype=float)

    # Corrige pesos negativos ou zero
    valores[valores < 0] = 0
    if valores.sum() == 0:
        valores = np.ones_like(valores)

    # Normaliza para formar uma distribuição de probabilidade
    probabilidades = valores / valores.sum()

    # Seleciona as dezenas proporcionalmente aos pesos (sem repetição)
    escolhidas = list(np.random.choice(dezenas, size=n, replace=False, p=probabilidades))

    return sorted(escolhidas)



def aplicar_bloqueio_repeticao(palpite_anterior: list[int], pesos: dict[int, float]) -> dict[int, float]:
    """
    Reduz drasticamente o peso de dezenas que acabaram de ser usadas.
    Assim evita repetir dezenas no próximo palpite.
    """
    for dezena in palpite_anterior:
        if dezena in pesos:
            pesos[dezena] *= 0.01  # penaliza fortemente
    return pesos


def manter_ou_melhorar(
    palpite_anterior: list[int],
    acertos_anteriores: int,
    palpite_atual: list[int],
    acertos_atuais: int,
    pesos: dict[int, float],
) -> dict[int, float]:
    """
    Ajusta os pesos de forma que o novo palpite nunca piore em acertos.
    """
    if acertos_atuais < acertos_anteriores:
        for dezena in palpite_atual:
            if dezena not in palpite_anterior:
                pesos[dezena] *= 1.2  # reforça novas apostas
            else:
                pesos[dezena] *= 0.8  # penaliza repetição sem acerto
    return pesos


def gerar_palpite_com_regras(
    pesos: dict[int, float],
    resultado_real: list[int],
    palpite_anterior: list[int] | None = None,
    acertos_anteriores: int | None = None,
    selecionar_dezenas_fn=None,
    calcular_acertos_fn=None,
) -> tuple[list[int], int, dict[int, float]]:
        """
        Gera um palpite respeitando regras de:
        - não repetir dezenas do anterior
        - não regredir em acertos
        - retorna pesos ajustados para próxima iteração
        """
        tentativas = 0
        while True:
            palpite = selecionar_dezenas_fn(pesos)
            acertos = calcular_acertos_fn(palpite, resultado_real)
            tentativas += 1

            # regra 1: não regredir
            if acertos_anteriores is not None and acertos < acertos_anteriores:
                pesos = manter_ou_melhorar(
                    palpite_anterior,
                    acertos_anteriores,
                    palpite,
                    acertos,
                    pesos
                )
                continue

            # regra 2: não repetir dezenas do palpite anterior
            if palpite_anterior and set(palpite) & set(palpite_anterior):
                pesos = aplicar_bloqueio_repeticao(palpite_anterior, pesos)
                continue

            break

        return palpite, acertos, pesos




def calc_entropy(palpite: list[int]) -> float:
    """Calcula a entropia (Shannon) de uma lista de números (palpite)."""
    if not palpite:
        return 0.0
    counts = Counter(palpite)
    n = len(palpite)
    ent = 0.0
    for c in counts.values():
        p = c / n
        ent -= p * math.log2(p)
    return ent

def build_cooccurrence_matrix(historico_palpites: list[list[int]]) -> Counter:
    """
    Retorna Counter para pares e trios (tuplas ordenadas) com frequências.
    Use para detectar combinações repetidas.
    """
    counter = Counter()
    for pal in historico_palpites:
        pal_sorted = sorted(pal)
        # pares
        for a, b in itertools.combinations(pal_sorted, 2):
            counter[("pair", a, b)] += 1
        # trios
        for a, b, c in itertools.combinations(pal_sorted, 3):
            counter[("tri", a, b, c)] += 1
        # subconjuntos 4+
        for r in range(4, 7):
            for comb in itertools.combinations(pal_sorted, r):
                counter[("sub",) + comb] += 1
    return counter

def penalize_recurrent_combinations(scores: dict, cooc_counter: Counter, threshold_pair:int=10, penalty:float=0.5):
    """
    Penaliza scores se pares/trios/4+ aparecem > threshold_pair.
    Modifica `scores` in-place. `scores` deve ter chaves 'Dezena_{n}_Score'.
    """
    # pares
    for key, freq in cooc_counter.items():
        if freq <= threshold_pair: 
            continue
        kind = key[0]
        if kind == "pair":
            _, a, b = key
            for n in (a, b):
                kk = f'Dezena_{n}_Score'
                if kk in scores:
                    scores[kk] *= penalty
        elif kind == "tri":
            _, a, b, c = key
            for n in (a, b, c):
                kk = f'Dezena_{n}_Score'
                if kk in scores:
                    scores[kk] *= penalty * 0.8
        elif kind == "sub":
            # r >=4
            for n in key[1:]:
                kk = f'Dezena_{n}_Score'
                if kk in scores:
                    scores[kk] *= penalty * 0.6
    return scores

def window_count_recent_occurrences(df_master, window_size:int=5):
    """
    Retorna Counter com quantas vezes cada dezena apareceu nos últimos `window_size` concursos.
    df_master: DataFrame indexado por Concurso com colunas N1..N6
    """
    recent = df_master.tail(window_size)[['N1','N2','N3','N4','N5','N6']]
    all_nums = recent.values.flatten().tolist()
    return Counter(all_nums)

def save_palpites_to_excel(file_path: Path, df_palpites: pd.DataFrame, df_master: pd.DataFrame = None):
    """
    Salva DataFrame de palpites em um Excel, marca acertos em amarelo na célula correspondente.
    Também salva colunas de peso por dezena se existirem no df_palpites.
    """
    file_path = Path(file_path)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    # Se arquivo existe, abre e escreve em aba 'DATASET2', senão cria novo.
    if file_path.exists():
        wb = load_workbook(file_path)
        if 'DATASET2' in wb.sheetnames:
            ws = wb['DATASET2']
            # limpa a aba (opcional) - aqui vamos criar nova folha para sobrescrever estrutura
            wb.remove(ws)
        ws = wb.create_sheet('DATASET2')
    else:
        wb = Workbook()
        ws = wb.active
        ws.title = 'DATASET2'

    # Escreve cabeçalho
    rows = [df_palpites.columns.tolist()] + df_palpites.fillna("").values.tolist()
    for r_idx, row in enumerate(rows, start=1):
        for c_idx, v in enumerate(row, start=1):
            ws.cell(row=r_idx, column=c_idx, value=v)

    # Marca acertos em amarelo — assume colunas N1..N6 e coluna 'Concurso'
    if df_master is not None:
        # build lookup: concurso -> set(resultado)
        resultados = {}
        for idx, row in df_master.iterrows():
            resultados[int(idx)] = set([int(row['N1']), int(row['N2']), int(row['N3']), int(row['N4']), int(row['N5']), int(row['N6'])])
        header = {col: i+1 for i, col in enumerate(df_palpites.columns)}
        start_row = 2
        for i, row in enumerate(df_palpites.itertuples(index=False), start=start_row):
            concurso = getattr(row, 'Concurso')
            if concurso not in resultados:
                continue
            real = resultados[concurso]
            # para cada N1..N6 marque se acertou
            for col in ['N1','N2','N3','N4','N5','N6']:
                if col in header:
                    val = getattr(row, col)
                    if val and int(val) in real:
                        ws.cell(row=i, column=header[col]).fill = YELLOW_FILL

    wb.save(file_path)



# ------------------- HELPERS: I/O & PRE-PROCESSAMENTO -------------------

def clean_data(df):
    """Limpa, padroniza e converte colunas de interesse."""
    # Mapeamento e renomeação de colunas básicas (N1, N2, etc.)
    mapping = {'Número 1': 'N1', 'Número 2': 'N2', 'Número 3': 'N3', 'Número 4': 'N4', 'Número 5': 'N5', 'Número 6': 'N6'}
    df.rename(columns=mapping, inplace=True)
    
    # Padroniza nomes de colunas esperadas
    col_mapping = {}
    for col in df.columns:
        if 'ganhadores' in col.lower() and '6' in col: col_mapping[col] = 'Ganhadores 6 acertos'
        if 'premio' in col.lower() and '6' in col: col_mapping[col] = 'Premio 6 acertos (R$)'
        if 'data' in col.lower() and 'sorteio' in col.lower(): col_mapping[col] = 'Data Sorteio'
        if 'acumulou' in col.lower(): col_mapping[col] = 'Acumulou?'
    df.rename(columns=col_mapping, inplace=True)
    
    for col in DEZENA_COLS:
        if col in df.columns:
            try:
                # Trata strings de números como "43,00" ou números com vírgula
                if df[col].dtype == object and df[col].astype(str).str.contains(',').any():
                    df[col] = df[col].astype(str).apply(lambda x: int(str(x).split(',')[0].strip()) if isinstance(x, str) and x.strip() else x)
                df[col] = pd.to_numeric(df[col], errors='coerce').astype('Int64', errors='ignore')
            except Exception:
                pass
    
    # Conversão de prêmios
    PREMIO_COL = 'Premio 6 acertos (R$)'
    if PREMIO_COL in df.columns:
        df[PREMIO_COL] = df[PREMIO_COL].astype(str).str.replace(r'[^\d,\.]', '', regex=True).str.replace(',', '.', regex=True).replace('', np.nan)
        df[PREMIO_COL] = pd.to_numeric(df[PREMIO_COL], errors='coerce')
        
    # Conversão de data
    if 'Data Sorteio' in df.columns:
        df['Data Sorteio'] = pd.to_datetime(df['Data Sorteio'], errors='coerce', dayfirst=True)
        
    # Flag de Acumulou
    if 'Acumulou?' in df.columns:
        df['Acumulou?'] = df['Acumulou?'].astype(str).str.strip().str.upper()
        df['Acumulou_Flag'] = df['Acumulou?'].apply(lambda x: 1 if x == 'SIM' else (0 if x == 'NAO' else np.nan))
    else:
        # Se a coluna 'Acumulou?' não existe, usa 'Ganhadores 6 acertos'
        if 'Ganhadores 6 acertos' in df.columns:
             df['Acumulou_Flag'] = df['Ganhadores 6 acertos'].apply(lambda x: 1 if pd.isna(x) or x == 0 else 0)
        else:
            df['Acumulou_Flag'] = 0

    return df

def load_draws_data_and_preprocess(input_file: Path, logger, min_history: int) -> tuple[pd.DataFrame | None, int]:
    
    logger.info(f"Iniciando carregamento e pré-processamento de dados de: {input_file}")
    
    df_raw = None
    
    # 1. Tenta carregar o arquivo CSV/Excel na aba/sheet correta
    try:
        if input_file.suffix.lower() == '.csv':
            # Assume que é o arquivo 'saida_tratada.xlsx - MegasenaEpreCal.csv'
            df_raw = pd.read_csv(input_file, sep=',', encoding='utf-8', on_bad_lines='skip')
            logger.info(f"Lendo CSV: '{input_file}'")

        elif input_file.suffix.lower() == '.xlsx':
            # Se for o Excel original, tenta ler a aba "MegasenaEpreCal"
            # O nome correto da aba é "MegasenaEpreCal"
            df_raw = pd.read_excel(input_file, sheet_name='MegasenaEpreCal', engine='openpyxl')
            logger.info(f"Lendo Excel: '{input_file}' (Aba 'MegasenaEpreCal')")
        
        if df_raw is None or df_raw.empty:
             raise ValueError("Não foi possível carregar o arquivo de entrada ou o DataFrame está vazio.")
        
    except Exception as e:
        logger.error(f"Falha na leitura do arquivo {input_file}: {e}")
        return None, 1 # Código 1: Erro de entrada

    # ----------------------------------------------------------------------
    # 2. PARSING DA COLUNA 'Números Sorteados' PARA N1, N2, ..., N6
    # ----------------------------------------------------------------------
    if 'Números Sorteados' in df_raw.columns:
        logger.info("Encontrada coluna 'Números Sorteados'. Iniciando parsing...")
        
        # Limpa as aspas e espaços e divide a string por vírgula (Ex: "11, 27, 34, 55, 56, 58")
        df_temp = df_raw['Números Sorteados'].astype(str).str.replace('"', '').str.strip().str.split(r',\s*', expand=True)

        # Verifica se a divisão resultou em 6 colunas ou mais
        if df_temp.shape[1] >= 6:
            # Renomeia as colunas temporárias para N1, N2, ...
            df_temp.columns = [f'N{i}' for i in range(1, df_temp.shape[1] + 1)]
            
            # Converte as 6 primeiras colunas para inteiro
            for i in range(1, 7):
                col = f'N{i}'
                # Converte para numérico (erros viram NaN) e depois para inteiro (Int64)
                df_temp[col] = pd.to_numeric(df_temp[col].astype(str).str.strip(), errors='coerce').astype('Int64')
                
            # Remove a coluna original e anexa as novas colunas N1..N6 ao DataFrame principal
            df_raw = pd.concat([df_raw.drop(columns=['Números Sorteados'], errors='ignore'), df_temp[['N1', 'N2', 'N3', 'N4', 'N5', 'N6']]], axis=1)

        else:
            logger.error("A coluna 'Números Sorteados' não pôde ser dividida em 6 números.")
            return None, 3 # Código 3: Dados insuficientes
    
    # ----------------------------------------------------------------------
    # 3. VERIFICAÇÃO E INDEXAÇÃO
    # ----------------------------------------------------------------------

    # Tratamento e Padronização de Data (Corrige o erro '.dt accessor')
    data_cols_to_check = ['Data', 'Data Sorteio', 'Data do Sorteio', 'data']

    found_data_col = None
    for col in data_cols_to_check:
        if col in df_raw.columns:
            found_data_col = col
            break

    if found_data_col:
        # Renomeia para o nome padrão 'Data' (se já não for)
        if found_data_col != 'Data':
            df_raw.rename(columns={found_data_col: 'Data'}, inplace=True)
            logger.info(f"Coluna de Data '{found_data_col}' renomeada para 'Data'.")
            
        logger.info("Convertendo coluna 'Data' para formato datetime...")
        # Converte para datetime e força 'coerce' erros para NaT (Not a Time)
        df_raw['Data'] = pd.to_datetime(df_raw['Data'], errors='coerce', dayfirst=True)
        
        # Remove linhas onde a data não pôde ser convertida
        rows_before = len(df_raw)
        df_raw.dropna(subset=['Data'], inplace=True)
        rows_after = len(df_raw)
        
        if rows_before != rows_after:
            logger.warning(f"Removidas {rows_before - rows_after} linhas com erro de formato de Data.")
            
        # Garante que o DataFrame esteja ordenado pela data
        df_raw.sort_values(by='Data', inplace=True) 

    else:
        # Se nem mesmo os nomes comuns foram encontrados
        logger.error("Coluna de Data (Data, Data Sorteio, etc.) não encontrada no arquivo de entrada. A Fábrica de Features falhará.")
        return None, 4 # Código 4: Erro de dados essenciais (Data)

    
    required_cols = [f'N{i}' for i in range(1, 7)]

    # Remove linhas onde falta o 'Concurso' e garante que é inteiro
    if 'Concurso' in df_raw.columns:
        df_raw.dropna(subset=['Concurso'], inplace=True)
        df_raw['Concurso'] = pd.to_numeric(df_raw['Concurso'], errors='coerce')
        df_raw.dropna(subset=['Concurso'], inplace=True) 
        df_raw['Concurso'] = df_raw['Concurso'].astype(int)
        df_raw.set_index('Concurso', inplace=True)
        df_raw.sort_index(inplace=True)  # [ORDEM-FIX] garante ordem crescente por concurso
        # (sem isso, df.tail(N) pegava as ultimas LINHAS fisicas, nao os concursos
        #  mais recentes, quando o arquivo estava desordenado — causava chute do
        #  concurso errado como se fosse o futuro)
        
    else:
        logger.error("Coluna 'Concurso' não encontrada no arquivo de entrada. Não é possível indexar.")
        return None, 3

    # Remove linhas onde falta alguma das dezenas
    missing_cols = set(required_cols) - set(df_raw.columns)
    if missing_cols:
        logger.error(f"Faltando colunas essenciais após parsing: {missing_cols}")
        return None, 3
    
    # A verificação final remove linhas que não têm todas as dezenas
    df_raw = df_raw.dropna(subset=required_cols, how='all')

    if len(df_raw) < min_history:
        logger.error(f"Dataset final tem menos que o histórico mínimo ({len(df_raw)} < {min_history}).")
        return None, 3

    # Remove linhas duplicadas (mantém a mais recente)
    df_raw = df_raw.loc[~df_raw.index.duplicated(keep='last')]
    
    logger.info(f"[OK] Carregamento concluído. {len(df_raw)} concursos lidos e prontos.")
    return df_raw, 0


    
def load_all_data(input_path: Path):
    """Tenta carregar o arquivo principal (Excel/CSV) e normalizar as colunas."""
    if not input_path.exists():
        logger.error("Arquivo de entrada não encontrado: %s", input_path)
        return None

    try:
        if input_path.suffix.lower() in ('.xls', '.xlsx', '.xlsm'):
            # Tenta carregar a aba 'MegasenaEpreCal' ou a primeira que tiver 'Concurso'
            sheet_name = 'MegasenaEpreCal'
            df_raw = pd.read_excel(input_path, sheet_name=sheet_name, engine='openpyxl')
            if df_raw.empty or 'Concurso' not in df_raw.columns:
                df_raw = pd.read_excel(input_path, sheet_name=None, engine='openpyxl')
                for _, df_sheet in df_raw.items():
                    if 'Concurso' in df_sheet.columns:
                        df_raw = df_sheet
                        break
                if isinstance(df_raw, dict): # Se ainda for dict, pega a primeira
                    df_raw = list(df_raw.values())[0]
        else:
            df_raw = pd.read_csv(input_path, low_memory=False)
            
    except Exception as e:
        logger.error("Erro ao ler o arquivo de entrada %s: %s", input_path.name, e)
        logger.debug(traceback.format_exc())
        return None

    df_clean = clean_data(df_raw)
    
    # Validação de colunas essenciais
    cols_check = DEZENA_COLS + ['Concurso']
    if not all(col in df_clean.columns for col in cols_check):
        logger.error(f"Faltando colunas essenciais após limpeza: {set(cols_check) - set(df_clean.columns)}")
        return None

    # Normalização final
    df_clean['Concurso'] = pd.to_numeric(df_clean['Concurso'], errors='coerce').astype('Int64', errors='ignore')
    df_master = df_clean.dropna(subset=['Concurso']).set_index('Concurso')
    df_master = df_master.dropna(subset=DEZENA_COLS, how='all').sort_index()

    logger.info(f"✅ Master DataFrame carregado com {len(df_master)} concursos ({len(df_master.columns)} colunas).")
    return df_master

def calculate_per_number_stats(df_master: pd.DataFrame):
    """FÁBRICA 1.2 - Gera indicadores de Atraso, DMAO, Frequência Móvel para cada dezena (60 dezenas)."""
    logger.info("   -> Gerando features base por dezena (Atraso/Freq/DMAO)...")
    try:
        df_base = df_master.copy()
        
        # **ROBUSTEZ 1.2.1:** Checa se as colunas de dezenas existem
        if not all(col in df_base.columns for col in DEZENA_COLS):
            logger.error(f"Colunas de dezenas esperadas ({DEZENA_COLS}) não encontradas.")
            return None

        # 1. Cria Tabela de Ocorrência (1 ou 0)
        # Explode todas as dezenas N1-N6 em uma única coluna
        all_draws = df_base[DEZENA_COLS].stack().reset_index(level=1, drop=True)
        all_draws.name = 'Dezena'

        # Cria Tabela de Ocorrência (pivot table de 1 ou 0)
        # Converte para string para o get_dummies (necessário para dezenas inteiras ou Int64)
        occurrence_table = pd.get_dummies(all_draws.astype(str)).groupby(level=0).sum().fillna(0).astype(int)
        
        new_cols = {}
        # Itera sobre todas as dezenas de 1 a 60
        for dezena in range(1, 61):
            col_name = str(dezena)
            
            # **ROBUSTEZ 1.2.2:** Se a dezena não ocorreu em NENHUM concurso, ela não estará no occurrence_table
            if col_name not in occurrence_table.columns:
                 # Cria uma série vazia para garantir que a lógica de 0 seja mantida
                 s = pd.Series(0, index=df_base.index)
            else:
                 s = occurrence_table[col_name].reindex(df_base.index).fillna(0)

            # 2. Atraso Atual
            # Cria grupos de concursos após cada ocorrência (s == 1)
            atraso_series = (s.groupby((s == 1).cumsum()).cumcount() + 1) * (s == 0)
            # Imputa o valor do último atraso para os concursos antes da primeira ocorrência (fillna ffill)
            # atraso_series = atraso_series.replace(0, np.nan).fillna(method='ffill', limit=len(df_base)).fillna(0)
            atraso_series = atraso_series.replace(0, np.nan).ffill(limit=len(df_base)).fillna(0)
            
            # 3. DMAO (Média de Atraso de Ocorrência) - Inverso da Freq Acumulada
            draw_count = s.cumsum().replace(0, np.nan) # Conta o número de vezes que saiu
            # dmao_series = df_base.index.to_series() / draw_count # Concurso / Qtd de vezes que saiu
            # 3. DMAO (Média de Atraso de Ocorrência) - Inverso da Freq Acumulada
            draw_count = s.cumsum().replace(0, np.nan) # Conta o número de vezes que saiu
            # FIX: Converte o índice (Concurso) para float antes da divisão
            dmao_series = df_base.index.astype(float).to_series() / draw_count
            # Imputa o valor do último DMAO para concursos iniciais
            # dmao_series = dmao_series.fillna(method='ffill', limit=len(df_base)).fillna(0)
            dmao_series = dmao_series.ffill(limit=len(df_base)).fillna(0)
            
            # 4. Frequência Móvel (60 concursos)
            freq_movel_60 = s.rolling(window=60, min_periods=MIN_HISTORY).mean().fillna(IMPUTATION_NO_HISTORY)

            # 5. Mapeamento das Novas Colunas
            new_cols[f'Atraso_Dezena_{dezena}'] = atraso_series
            new_cols[f'DMAO_Dezena_{dezena}'] = dmao_series
            new_cols[f'Freq_Mov_60_Dezena_{dezena}'] = freq_movel_60
            
        df_stats = pd.DataFrame(new_cols, index=df_base.index)
        
        # Merge de forma robusta
        df_base = df_base.merge(df_stats, left_index=True, right_index=True, how='left')
        
        return df_base

    except Exception as e:
        logger.error(f"Erro fatal em calculate_per_number_stats: {e}")
        # logger.debug(traceback.format_exc()) # Descomente se tiver traceback importado
        return None

def create_periodo_estatiscos(df_master: pd.DataFrame, outdir: Path):
    """FÁBRICA 1.1 - Cria os Periodos Estatísticos e as features derivadas."""
    logger.info("   -> Gerando features de Períodos Estatísticos (Fábrica 1.1)...")
    try:
        df = df_master.copy()

        # 1. Período Semana (One-Hot Encoding)
        # Usamos 'Data' (padronizada no load_draws_data_and_preprocess)
        if 'Data' in df.columns and pd.api.types.is_datetime64_any_dtype(df['Data']):
            df['Dia_Semana'] = df['Data'].dt.day_name(locale='pt_BR')
            df = pd.get_dummies(df, columns=['Dia_Semana'], prefix='Periodo_Semana', drop_first=False)
            logger.info("   -> Criadas features de Dia da Semana.")
            
        else:
             logger.warning("Coluna 'Data' não é datetime. Features de Período Semana não criadas.")
        
        # 2. Período Prêmio > 40 mil (Premio acumulado é maior que 40k)
        PREMIO_COL = 'Premio 6 acertos (R$)'
        if PREMIO_COL in df.columns and 'Acumulou_Flag' in df.columns:
            # Cria uma série com o prêmio para o próximo concurso
            next_prize = pd.to_numeric(df[PREMIO_COL], errors='coerce').shift(-1) 
            
            # Periodo_Premio_Gt40k: Flag se o PRÓXIMO prêmio será >= 40k E acumulou neste
            # O uso de 'Acumulou_Flag' agora é seguro, pois foi criada na feature_factory
            df['Periodo_Premio_Gt40k'] = (df['Acumulou_Flag'] == 1) & (next_prize >= 40000.0)
            df['Periodo_Premio_Gt40k'] = df['Periodo_Premio_Gt40k'].astype(int).fillna(0)
            logger.info("   -> Criada feature de Período Prêmio > 40k.")
        
        # 3. Período de Acumulação 3x Seguidas
        if 'Acumulou_Flag' in df.columns:
            # Calcula rolling de 3 acúmulos seguidos
            df['Acumulou_3x_Seguidas'] = df['Acumulou_Flag'].rolling(window=3, min_periods=3).apply(
                lambda x: 1 if all(x == 1) else 0, raw=False).fillna(0)
            # Periodo: 1º jogo após o 3º acúmulo (o jogo que viria, ou seja, o shift é 1 para frente)
            df['Periodo_Acum_3x'] = df['Acumulou_3x_Seguidas'].shift(1).fillna(0).astype(int)
            logger.info("   -> Criada feature de Período Acumulação 3x Seguidas.")

        # 4. Período de 1º Jogo após ter Saído (Pós-Ganho)
        if 'Acumulou_Flag' in df.columns:
            # Se o jogo atual não acumulou (Acumulou_Flag == 0), o próximo é o Pós-Ganho.
            df['Periodo_Pos_Ganho'] = (df['Acumulou_Flag'] == 0).shift(1).fillna(0).astype(int)
            logger.info("   -> Criada feature de Período Pós-Ganho.")
        
        # 5. Salva o arquivo Periodo_estatiscos.csv
        periodo_cols = [c for c in df.columns if c.startswith('Periodo_')]
        df_periodos = df[periodo_cols].copy()
        
        # Remove a coluna auxiliar intermediária
        df_periodos = df_periodos.drop(columns=[c for c in df_periodos.columns if 'Acumulou_3x_Seguidas' in c], errors='ignore')
        
        outdir_path = Path(outdir)
        outdir_path.mkdir(parents=True, exist_ok=True)
        periodo_path = outdir_path / 'Periodo_estatiscos.csv'
        df_periodos.to_csv(periodo_path, index=True)
        logger.info(f"✅ Arquivo de Períodos Estatísticos salvo em: {periodo_path}")

        return df
    
    except Exception as e:
        logger.error(f"Erro fatal em create_periodo_estatiscos: {e}")
        # logger.debug(traceback.format_exc()) # Descomente se tiver traceback importado
        return None

# *************************************************************************************
# ASSUMÇÕES DE VARIÁVEIS GLOBAIS (Você deve tê-las definidas no escopo global/main)
# logger (objeto de logging), DEZENA_COLS (ex: ['N1', 'N2', ..., 'N6']), 
# IMPUTATION_NO_HISTORY (valor de imputação) e MIN_HISTORY (default)
# *************************************************************************************

def feature_factory(df_master: pd.DataFrame, min_history: int, outdir: str):
    """
    Fábrica Mestra de Features OTIMIZADA: Combina Cálculos BASE (Fase 1) e Gera Derivados (Fase 2).

    Resolve o 'PerformanceWarning' do Pandas usando pd.concat para criar as features derivadas 
    em um único passo, em vez de inserções em loop.

    Args:
        df_master (pd.DataFrame): DataFrame principal com os concursos, indexado por 'Concurso', 
                                  e colunas de dezenas (N1-N6) e 'Data' (em formato datetime).
        min_history (int): Mínimo de concursos necessários para calcular features móveis.
        outdir (str): Diretório de saída para salvar arquivos auxiliares.

    Returns:
        pd.DataFrame: DataFrame final com todas as features calculadas, ou None em caso de falha.
    """
    logger.info("--- Iniciando Fábrica de Features (Indicadores Contínuos) ---")
    
    # 0. VALIDAÇÃO INICIAL
    if df_master is None or df_master.empty:
        logger.error("df_master vazio ou inválido na feature_factory. Abortando.")
        return None
    
    # Garante que as funções subsequentes não alterem o original
    df_base = df_master.copy()
    
    # *******************************************************************
    # * CORREÇÃO CRÍTICA: CRIAÇÃO DA FLAG DE ACUMULAÇÃO ANTES DO USO *
    # *******************************************************************
    if 'Acumulou_Flag' not in df_base.columns:
        if 'Acumulou?' in df_base.columns:
            # Converte 'SIM'/'NAO' para 1/0
            df_base['Acumulou_Flag'] = (
                df_base['Acumulou?']
                .astype(str)
                .str.strip()
                .str.upper()
                .map({'SIM': 1, 'NAO': 0})
                .fillna(0)
                .astype(int)
            )
            logger.info("Coluna 'Acumulou_Flag' criada a partir de 'Acumulou?'.")
        elif 'Acumulou' in df_base.columns:
            df_base['Acumulou_Flag'] = pd.to_numeric(df_base['Acumulou'], errors='coerce').fillna(0).astype(int)
            logger.info("Coluna 'Acumulou_Flag' criada a partir de 'Acumulou'.")
        elif 'Acumulado' in df_base.columns: 
            df_base['Acumulou_Flag'] = pd.to_numeric(df_base['Acumulado'], errors='coerce').fillna(0).astype(int)
            logger.info("Coluna 'Acumulou_Flag' criada a partir de 'Acumulado'.")
        else:
            logger.warning("Nenhuma coluna de acúmulo (Acumulou?/Acumulou/Acumulado) encontrada. 'Acumulou_Flag' será definida como zero.")
            df_base['Acumulou_Flag'] = 0


            
    if 'Data' not in df_base.columns or not pd.api.types.is_datetime64_any_dtype(df_base['Data']):
        logger.error("Coluna 'Data' não está presente ou não é datetime. Faltou pré-processamento. Abortando.")
        return None 

    try:
        # FASE 1: Geração/Mapeamento dos Indicadores BASE (~360+)
        
        # 1.1. Períodos Estatísticos (Fábrica 1.1)
        logger.info("   -> Gerando features de Períodos Estatísticos (Fábrica 1.1)...")
        # ASSUME que a função create_periodo_estatiscos está definida e não tem o warning.
        df_base = create_periodo_estatiscos(df_base, outdir) 
        if df_base is None:
            logger.error("Falha ao gerar indicadores de Períodos Estatísticos. Abortando.")
            return None

        # 1.2. Estatísticas por Dezena (Fábrica 1.2)
        logger.info("   -> Gerando features Estatísticas por Dezena (Fábrica 1.2)...")
        # ASSUME que a função calculate_per_number_stats está definida e não tem o warning.
        df_base = calculate_per_number_stats(df_base) 
        if df_base is None:
            logger.error("Falha ao gerar indicadores por Dezena. Abortando.")
            return None

        # 1.3. Mapeamento das Colunas BASE (Filtragem)
        features_base_names = [
            col for col in df_base.columns 
            if pd.api.types.is_numeric_dtype(df_base[col]) and 
               not df_base[col].isnull().all() and 
               col not in DEZENA_COLS and 
               col not in ['Concurso', 'Data'] and 
               not col.startswith('Data') 
        ]
        
        if not features_base_names:
            logger.error("Nenhuma Feature BASE numérica válida foi encontrada. Retornando apenas o df_base.")
            return df_base
            
        logger.info(f"   -> Total de Indicadores BASE (mapeados + calculados): {len(features_base_names)}")
        
        # FASE 2: Geração de Derivados (Ensembles e Transformações)
        
        df_base_features = df_base[features_base_names].copy()
        df_base_features = df_base_features.fillna(IMPUTATION_NO_HISTORY)

        logger.info("   -> Gerando Derivados (Transformações + Ensembles)...")
        random.seed(42)
        
        # LISTA para coletar TODAS as novas séries (COLUNAS)
        new_derived_features_list = []
        
        # FÁBRICA 2.1: Transformações Univariadas (EMA, Z-Score, Delta)
        for col in features_base_names:
            try:
                s = df_base_features[col]
                
                # Média Móvel Exponencial (EMA-10 e EMA-60)
                s_ema10 = s.ewm(span=10, adjust=False, min_periods=min_history).mean()
                s_ema60 = s.ewm(span=60, adjust=False, min_periods=min_history).mean()
                
                s_ema10.name = f'{col}_EMA10'
                s_ema60.name = f'{col}_EMA60'
                
                new_derived_features_list.append(s_ema10)
                new_derived_features_list.append(s_ema60)
                
                # Z-Score (Padronização) - Janela móvel de 100
                mean = s.rolling(window=100, min_periods=min_history).mean()
                std = s.rolling(window=100, min_periods=min_history).std()
                
                # Tratamento de divisão por zero: std=0 resulta em NaN, que será imputado depois
                s_zscore = (s - mean) / std.replace(0, np.nan) 
                s_zscore.name = f'{col}_ZSCORE'
                new_derived_features_list.append(s_zscore)
                
                # Delta (Taxa de Variação)
                s_delta1 = s.diff(periods=1)
                s_delta1.name = f'{col}_DELTA1'
                new_derived_features_list.append(s_delta1)
                
            except Exception as e:
                logger.warning(f"Erro ao gerar derivados para a coluna {col}: {e}")
                
        # FÁBRICA 2.2: Combinações (Ensembles) Simples
        base_sample = features_base_names
        
        if len(base_sample) < 3:
            num_ensembles = 0
            logger.warning("Menos de 3 features base disponíveis. Ensembles não serão criados.")
        else:
            # Garante que não tente amostrar mais do que o permitido
            num_ensembles = min(50, len(base_sample) // 3) 
        
        for i in range(num_ensembles): 
            try:
                ensemble_cols = random.sample(base_sample, 3)
                ensemble_name = f'ENSEMBLE_MEAN_{i+1}'
                s_mean = df_base_features[ensemble_cols].mean(axis=1)
                
                # Z-Score do Ensemble
                mean_z = s_mean.rolling(window=100, min_periods=min_history).mean()
                std_z = s_mean.rolling(window=100, min_periods=min_history).std()
                
                # Linha otimizada: Cria a Series e Adiciona à lista
                s_zscore_ensemble = (s_mean - mean_z) / std_z.replace(0, np.nan)
                s_zscore_ensemble.name = f'{ensemble_name}_ZSCORE' # Linha 3322 corrigida
                
                new_derived_features_list.append(s_zscore_ensemble)
                
            except ValueError:
                break # Sai do loop se o random.sample falhar por falta de dados
            except Exception as e:
                logger.error(f"Erro inesperado no Ensemble {i+1}: {e}")
                continue

        # 3. CONCATENAÇÃO ÚNICA E LIMPEZA FINAL
        
        df_final = df_base.copy() # Inicia com o DF base
        
        if new_derived_features_list:
            # Concatenação OTIMIZADA (Resolve o PerformanceWarning)
            # Cria o DataFrame de features derivadas de uma só vez
            df_derived_features = pd.concat(new_derived_features_list, axis=1)
            
            # Junta o DataFrame principal (Base) com as novas colunas
            df_final = pd.concat([df_final, df_derived_features], axis=1)
        else:
            logger.warning("Nenhuma feature derivada criada. Retornando apenas o DataFrame base.")
        
        # Garante que o index é o 'Concurso'
        # if 'Concurso' in df_final.columns:
        #     # O reset_index/set_index é necessário se o índice foi perdido, mas 
        #     # se df_base já estava indexado, a concatenação preserva. 
        #     # Usaremos a lógica de setar o index pelo nome se ele existir como coluna.
        #     if 'Concurso' in df_final.columns:
        #          # Remove duplicatas baseadas no Concurso e usa o Concurso como índice
        #         df_final = df_final.reset_index(drop=True).drop_duplicates(subset=['Concurso']).set_index('Concurso')
        # elif df_final.index.name != 'Concurso':
        #      logger.error("Coluna 'Concurso' não encontrada ou o index não é 'Concurso'. O DataFrame final pode estar mal formatado.")
        #      return None

        # Garante que o index é o 'Concurso' e é int

        # if 'Concurso' in df_final.columns:
        #     try:
        #         # Converte a coluna 'Concurso' para inteiro
        #         df_final['Concurso'] = pd.to_numeric(df_final['Concurso'], errors='coerce').astype(int)
        #         # Remove duplicatas e define como índice
        #         df_final = df_final.drop_duplicates(subset=['Concurso']).set_index('Concurso')
        #     except Exception as e:
        #         logger.error(f"Erro ao configurar índice 'Concurso': {e}")
        #         return None
        # elif df_final.index.name != 'Concurso':
        #     logger.error("Coluna 'Concurso' não encontrada ou o index não é 'Concurso'. O DataFrame final pode estar mal formatado.")
        #     return None

        # 🔧 Correção final do índice após concatenação
        df_final = pd.concat([df_base, df_derived_features], axis=1)

        # 🔧 Restaura a coluna 'Concurso' se ela foi perdida
        if 'Concurso' not in df_final.columns:
            df_final['Concurso'] = df_base.index

        # 🔧 Corrige o índice para ser o número do concurso
        if 'Concurso' in df_final.columns:
            try:
                df_final['Concurso'] = pd.to_numeric(df_final['Concurso'], errors='coerce').astype(int)
                df_final = df_final.drop_duplicates(subset=['Concurso']).set_index('Concurso')
            except Exception as e:
                logger.error(f"Erro ao configurar índice 'Concurso': {e}")
                return None
        else:
            logger.error("Coluna 'Concurso' não encontrada no DataFrame final.")
            return None

        # Preenche os NaN das Features Derivadas restantes (após cálculos)
        # O preenchimento deve ocorrer APENAS nas colunas numéricas que não existiam no df_master original
        cols_to_fill = [
            col for col in df_final.columns 
            if col not in df_master.columns and 
               pd.api.types.is_numeric_dtype(df_final[col]) and
               df_final[col].isnull().any() # Apenas se houver NaNs para preencher
        ]
        
        if cols_to_fill:
            # Fillna apenas nas colunas que precisam
            df_final[cols_to_fill] = df_final[cols_to_fill].fillna(IMPUTATION_NO_HISTORY)
        
        df_final = df_final.sort_index()

        logger.info(f"✅ Fábrica de Features Concluída. Dataset final tem {len(df_final.columns)} colunas.")
        return df_final
    
    except Exception as e:
        logger.error(f"Erro fatal não tratado na feature_factory: {e}")
        return None

# ------------------- FUNÇÕES DE ML (PLACEHOLDERS) -------------------

def get_real_result(df, concurso):
    """Retorna o resultado real (dezenas) do concurso."""
    row = df.loc[df.index == concurso]
    if not row.empty:
        return sorted([row[f'N{i}'].iloc[0] for i in range(1, 7)])
    return []

def calcular_acertos(palpite, resultado_real):
    """Calcula a quantidade de acertos."""
    if not palpite or not resultado_real:
        return 0
    
    # Converte para set para comparação eficiente
    palpite_set = set(palpite)
    real_set = set(resultado_real)
    
    return len(palpite_set.intersection(real_set))

# ================================================================
# FUNÇÕES DE MACHINE LEARNING ITERATIVO (LÓGICA FUNCIONAL ML/AJUSTE)
# ================================================================

def _calculate_base_scores(df_treino):
    """
    Cálculo do Score Base (Simulação de um Modelo de ML Simples):
    Combina Frequência (Z-Score) e Recência (Atraso) como indicadores.
    """
    
    # 1. Frequência (Maior = Mais joga, Z-Score)
    dezenas_sorteadas = df_treino[[f'N{i}' for i in range(1, 7)]].values.flatten()
    frequencia_counts = pd.Series(dezenas_sorteadas).value_counts().reindex(range(1, 61), fill_value=0)
    
    # 2. Recência/Atraso (Atraso de 10 concursos)
    # Assumindo que a última linha é o histórico mais recente antes do concurso atual
    ultimos_numeros = set(dezenas_sorteadas[-60:]) 
    
    scores = {}
    for d in range(1, 61):
        # Normalização simples da frequência para Z-Score (proxy)
        freq_zscore = (frequencia_counts[d] - frequencia_counts.mean()) / frequencia_counts.std() if frequencia_counts.std() != 0 else 0
        
        # Recência: Score maior se não saiu recentemente (Exploração de atrasados)
        recencia_score = 0.5 if d not in ultimos_numeros else 0
        
        # Base Score (Isto simula o resultado da primeira camada do seu modelo)
        # Random.uniform é para garantir uma pequena variação e evitar palpites idênticos
        #scores[d] = (freq_zscore * 0.4) + (recencia_score * 0.3) + (random.uniform(-0.01, 0.01)) 
        scores[d] = (freq_zscore * 0.4) + (recencia_score * 0.3)

        
    return scores


# OBS: Adicione a constante SATURATION_LIMIT (ex: SATURATION_LIMIT = 5) no cabeçalho do seu arquivo.
import re

# def gerar_palpite(
#     df_treino=None,
#     iteracao=None,
#     scores_ajustados=None,
#     feedback_anterior=None,
#     limit_minimo: float = 0.00001,
#     banned_numbers: list[int] | None = None,
#     max_regens: int = 6,
#     **kwargs
# ):
#     """
#     Gera palpite determinístico a partir de scores_ajustados.
#     - Não usa random.
#     - Suporta banned_numbers: lista de dezenas que NÃO devem aparecer no palpite.
#     - Tenta regenerar (max_regens) penalizando números repetidos/misses até atingir melhoria ou esgotar tentativas.
#     """
#     # Segurança
#     if scores_ajustados is None:
#         raise ValueError("scores_ajustados não fornecido.")

#     # 1) Extrai scores numéricos de chaves como 'Dezena_1_Score' ou 'Dezena_N1_Score'
#     scores_only: dict[int, float] = {}
#     for k, v in scores_ajustados.items():
#         if k.startswith("Dezena_") or k.startswith("D"):
#             # pega o primeiro número que aparecer na chave
#             m = re.search(r'(\d{1,2})', k)
#             if m:
#                 num = int(m.group(1))
#                 try:
#                     scores_only[num] = float(v)
#                 except Exception:
#                     try:
#                         # fallback: se v for pd.NA etc.
#                         scores_only[num] = float(pd.to_numeric(v, errors='coerce') or 0.0)
#                     except Exception:
#                         scores_only[num] = 0.0

#     # Filtra por limit mínimo
#     for n in list(scores_only.keys()):
#         if scores_only[n] <= limit_minimo:
#             # mantém, mas muito baixo
#             pass

#     banned = set(banned_numbers or [])

#     # função auxiliar para construir palpite com given scores (aplica penalidade aos banned)
#     def build_palpite_from_scores(scores_map, banned_set):
#         # penaliza fortemente os banned (coloca score muito baixo)
#         adjusted = {n: (-1e9 if n in banned_set else s) for n, s in scores_map.items()}
#         # ordena por score desc, tiebreaker por número asc (determinístico)
#         ordered = sorted(adjusted.items(), key=lambda x: (-x[1], x[0]))
#         pal = [int(x[0]) for x in ordered[:6]]
#         pal.sort()
#         return pal

#     # Regenerations loop: penaliza repetidos/misses conforme instruções do usuário
#     last_palpite = None
#     tries = 0
#     current_banned = set(banned)  # pode crescer durante regenerations

#     while tries < max_regens:
#         palpite = build_palpite_from_scores(scores_only, current_banned)

#         # se esta é a primeira tentativa, OK: retorna diretamente
#         if feedback_anterior is None or tries == 0:
#             return palpite, 0.0  # peso_global fica 0.0 (ou ajuste conforme sua versão)

#         # se há feedback anterior, aplicamos regras de melhoria
#         prev_pal = feedback_anterior.get('palpite') if isinstance(feedback_anterior, dict) else None
#         prev_acertos = feedback_anterior.get('acertos') if isinstance(feedback_anterior, dict) else None

#         if prev_pal is None or prev_acertos is None:
#             return palpite, 0.0

#         # calcula overlap e acerto mínimo desejado
#         overlap = len(set(palpite) & set(prev_pal))

#         # caso prev_acertos == 0: não queremos repetir NENHUM número da aposta anterior
#         if prev_acertos == 0:
#             if overlap == 0:
#                 return palpite, 0.0
#             else:
#                 # penaliza os números repetidos e tenta de novo
#                 current_banned.update(set(prev_pal))
#                 tries += 1
#                 continue

#         # caso prev_acertos > 0: exigimos que nova aposta tenha pelo menos prev_acertos (ou > ?)
#         # Você pediu: "se deu 1 acerto o proximo nao pode dar 0 ... se deu 2 nao pode dar menos que 2"
#         # Então exigimos: acertos_nova >= prev_acertos
#         # OBS: não temos o resultado real aqui; só simulamos pela heurística: evitar reduzir acertos
#         # Podemos forçar diversidade mantendo ao menos prev_acertos dos números que deram acerto anteriormente.
#         # Se feedback_anterior não fornece quais foram os acertos reais, exigimos ao menos manter prev_acertos dos números em prev_pal.
#         # Simples heurística: tenta evitar trocar mais de (6 - prev_acertos) números que possivelmente eram corretos.
#         # Implementação prática: garante que pelo menos prev_acertos dos elementos de prev_pal sejam *mantidos*.
#         # Se palpite atual mantém < prev_acertos elementos de prev_pal, então força manter alguns.
#         kept = len(set(palpite) & set(prev_pal))
#         if kept >= prev_acertos:
#             return palpite, 0.0
#         else:
#             # força manter os prev_acertos mais bem pontuados entre prev_pal
#             # identifica prev_pal ordenados por score (maior pra menor) e libera-os (remove da ban)
#             # mas, para não repetir indiscriminadamente (se prev_acertos==0 já tratado acima), aqui adicionamos como regra:
#             # tornar obrigatório manter os melhores prev_acertos de prev_pal
#             prev_scores = {n: scores_only.get(n, -1e9) for n in prev_pal}
#             sorted_prev = sorted(prev_scores.items(), key=lambda x: (-x[1], x[0]))
#             must_keep = set([n for n,_ in sorted_prev[:max(1, prev_acertos)]])
#             # remove must_keep de banned (garante estarem elegíveis)
#             current_banned.difference_update(must_keep)
#             # e penaliza fortemente outros números de prev_pal para provocar substituição se necessário
#             to_penalize = set(prev_pal) - must_keep
#             current_banned.update(to_penalize)
#             tries += 1
#             continue

#     # se esgotou tentativas, retorna o melhor que encontrou
#     return palpite, 0.0
# ===============================================================
#  GERAÇÃO DE PALPITES DETERMINÍSTICA (SEM ALEATORIEDADE)
# ===============================================================
def gerar_palpite(
    df_treino=None,
    iteracao=None,
    scores_ajustados=None,
    feedback_anterior=None,
    banned_numbers=None,
    limit_minimo: float = 0.00001,
    max_regens: int = 6,
    df_master: pd.DataFrame | None = None,
    historico_palpites_list: list[list[int]] | None = None
):
    """
    Gera palpite respeitando pesos por dezena. Retorna (palpite:list[int], peso_global:float)
    Aplica controles de entropia, simetria, espelhamento e memória curta.
    """
    if scores_ajustados is None:
        raise ValueError("scores_ajustados não fornecido.")

    # extrai scores por número (1..60)
    scores_only = {}
    for k, v in scores_ajustados.items():
        m = re.search(r'(\d{1,2})', k)
        if m:
            n = int(m.group(1))
            scores_only[n] = float(v)

    # ensure full coverage
    for n in range(1,61):
        scores_only.setdefault(n, 0.0)

    # base banned set
    banned = set(banned_numbers or []) | set(TABU_LIST.keys())

    # função builder com penalizações locais (simetria, entropia)
    def build_from_scores(local_scores, banned_set):
        adjusted = {n: (-1e9 if n in banned_set else s) for n, s in local_scores.items()}
        # penaliza simetria: se muitos pares/ímpares/ mult3, aplica leve penalidade
        # (Será checado apenas no palpite final)
        ordered = sorted(adjusted.items(), key=lambda x: (-x[1], x[0]))
        pal = [int(x[0]) for x in ordered[:6]]
        pal.sort()
        return pal

    tries = 0
    last_pal = None
    while tries < max_regens:
        pal = build_from_scores(scores_only, banned)

        # verifica entropia
        ent = calc_entropy(pal)
        if ent < 1.5:  # threshold experimental (ajuste conforme)
            # força diversificar: aumenta score de números pouco usados
            for n in range(1,61):
                if n not in pal:
                    scores_only[n] += 0.005 * (1.0 + tries)
            tries += 1
            continue

        # evita simetria extrema (todos pares/ímpares/mult3)
        pares = sum(1 for x in pal if x % 2 == 0)
        impares = 6 - pares
        mult3 = sum(1 for x in pal if x % 3 == 0)
        if pares == 6 or impares == 6 or mult3 >= 5:
            # penaliza os candidatos homogeneos e tenta again
            for n in pal:
                scores_only[n] *= 0.6
            tries += 1
            continue

        # filtro de espelhamento: se pal está muito parecido com pal anterior (>=4 iguais) e não queremos isso
        if feedback_anterior and feedback_anterior.get('palpite'):
            prev = feedback_anterior['palpite']
            overlap = len(set(pal) & set(prev))
            if overlap >= 4:
                # penaliza os números repetidos e tenta novamente
                for n in set(pal) & set(prev):
                    scores_only[n] *= 0.4
                tries += 1
                continue

        # janela de memória curta: se um número apareceu >3 vezes nos últimos 5 concursos, evite
        if df_master is not None:
            recent_counts = window_count_recent_occurrences(df_master, window_size=5)
            for n, cnt in recent_counts.items():
                if cnt > 3 and n in pal:
                    # força troca
                    for m in pal:
                        scores_only[m] *= 0.6
                    tries += 1
                    break
            else:
                # se não quebrou, aceitável
                return pal, sum(scores_only[n] for n in pal)
        else:
            return pal, sum(scores_only[n] for n in pal)

    # fallback: retorna o melhor que encontrou
    pal = sorted(list(set([n for n, _ in sorted(scores_only.items(), key=lambda x: -x[1])[:6]])))
    return pal, sum(scores_only[n] for n in pal)






# # ------------------- FUNÇÕES DE SAÍDA -------------------

# def save_palpites_pesos_json(historico_pesos, outdir):
#     """Salva os pesos e scores de cada iteração no formato JSON."""
#     outdir_path = Path(outdir) / 'PALPITES'
#     outdir_path.mkdir(parents=True, exist_ok=True)
#     path_json = outdir_path / "PALPITES_PESOS_2.json"

#     try:
#         # Transforma o histórico de pesos (dicionário aninhado) em lista de dicionários
#         list_of_weights = []
#         for concurso, data in historico_pesos.items():
#             entry = {'Concurso': concurso}
#             for key, weights in data.items():
#                 # key será 'Iteracao_1', 'Iteracao_2', 'Iteracao_3'
#                 entry.update({f"{k}_{key.split('_')[1]}": v for k, v in weights.items()})
#             list_of_weights.append(entry)

#         with open(path_json, "w", encoding="utf-8") as f:
#             json.dump(list_of_weights, f, ensure_ascii=False, indent=2)
#         logger.info(f"✅ Pesos e Scores salvos em: {path_json}")
#     except Exception as e:
#         logger.error(f"Falha ao salvar JSON de pesos: {e}")
#         return 2
#     return 0

def save_palpites_pesos_json(historico_pesos_dict, outdir, historico_motivos=None, historico_acertos=None):
    """
    🔹 Versão aprimorada para salvar pesos, scores e contextos detalhados por concurso.
    
    Estrutura esperada:
    historico_pesos_dict = {
        1234: {
            'Iteracao_1': {'Dezena_1_Score': 0.0123, ..., 'Dezena_60_Score': 0.0081},
            'Iteracao_2': {...},
            'Iteracao_3': {...}
        },
        1235: { ... },
        ...
    }

    historico_motivos (opcional) pode ter:
        { 1234: { 'Iteracao_1': ['zona_morta','entropia_baixa'], ... } }

    historico_acertos (opcional) pode ter:
        { 1234: { 'Iteracao_1': 2, 'Iteracao_2': 3, 'Iteracao_3': 1 } }

    🔸 Estrutura do JSON final:
    [
        {
            "Concurso": 1234,
            "Iteracoes": [
                {
                    "Iteracao": 1,
                    "Resumo": {
                        "Media_Peso": 0.0018,
                        "Max_Peso": 0.0081,
                        "Min_Peso": 0.0002,
                        "Acertos": 2,
                        "Motivos": ["zona_morta", "entropia_baixa"]
                    },
                    "Pesos": {
                        "1": 0.0012,
                        "2": 0.0010,
                        ...
                    }
                },
                ...
            ]
        },
        ...
    ]
    """
    outdir_path = Path(outdir) / "PALPITES"
    outdir_path.mkdir(parents=True, exist_ok=True)
    path_json = outdir_path / "PALPITES_PESOS_3_ANALITICO.json"

    lista_saida = []
    try:
        for concurso, iteracoes_dict in historico_pesos_dict.items():
            concurso_entry = {"Concurso": int(concurso), "Iteracoes": []}

            for it_key, pesos_dict in sorted(iteracoes_dict.items()):
                it_num = int(it_key.split("_")[-1])
                # converte pesos 'Dezena_X_Score' -> dict simples {"X": valor}
                pesos_simplificados = {
                    str(k).replace("Dezena_", "").replace("_Score", ""): round(float(v), 8)
                    for k, v in pesos_dict.items()
                    if isinstance(v, (int, float))
                }

                # resumo estatístico
                valores = list(pesos_simplificados.values())
                resumo = {
                    "Media_Peso": round(sum(valores) / len(valores), 8) if valores else 0.0,
                    "Max_Peso": round(max(valores), 8) if valores else 0.0,
                    "Min_Peso": round(min(valores), 8) if valores else 0.0,
                }

                # adiciona acertos se houver
                if historico_acertos and concurso in historico_acertos:
                    resumo["Acertos"] = historico_acertos[concurso].get(it_key, None)

                # adiciona motivos se houver
                if historico_motivos and concurso in historico_motivos:
                    resumo["Motivos"] = historico_motivos[concurso].get(it_key, [])

                concurso_entry["Iteracoes"].append(
                    {
                        "Iteracao": it_num,
                        "Resumo": resumo,
                        "Pesos": pesos_simplificados,
                    }
                )

            lista_saida.append(concurso_entry)

        with open(path_json, "w", encoding="utf-8") as f:
            json.dump(lista_saida, f, ensure_ascii=False, indent=2)

        logger.info(f"✅ JSON analítico salvo em: {path_json}")

    except Exception as e:
        logger.error(f"❌ Erro ao salvar JSON detalhado: {e}")
        return 2

    return 0





def generate_dataset_3_pkl(df_features, outdir):
    """Salva o DataFrame de features no formato PKL."""
    outdir_path = Path(outdir)
    outdir_path.mkdir(parents=True, exist_ok=True)
    path_pkl = outdir_path / "Dataset3.pkl"
    try:
        # Salva o DataFrame final (incluindo N1-N6)
        df_features.to_pickle(path_pkl)
        logger.info(f"✅ Dataset3 (Features + Dezenas) salvo em: {path_pkl}")
    except Exception as e:
        logger.error(f"Falha ao salvar Dataset3.pkl: {e}")
        return 2
    return 0
    

import pandas as pd
import numpy as np
from typing import List, Dict, Any

# MOCKUPS/PLACEHOLDERS para a função ser executável isoladamente. 
# Remova no seu código principal se já estiverem definidos.
# ===================================================================
import time

try:
    from utils import logger, get_real_result, calcular_acertos, save_palpites_pesos_json, adjust_weights, gerar_palpite
except ImportError:
    # MOCKUP para as funções que não estão na definição
    class MockLogger:
        def info(self, msg): print(f"{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime())} - INFO: {msg}")
        def warning(self, msg): print(f"{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime())} - WARNING: {msg}")
        def error(self, msg): print(f"{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime())} - ERROR: {msg}")
        def debug(self, msg): print(f"{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime())} - DEBUG: {msg}")
    logger = MockLogger()
    
    # Adicione aqui os MOCKUPS de suas CONSTANTES globais se elas não estiverem definidas
    MAX_REGEN_TRIES = 5
    
    def get_real_result(df_master, concurso_atual):
        # Implementação de exemplo, ajustada para o índice ser o Concurso
        try:
            # Assume que a linha tem colunas N1, N2, N3, N4, N5, N6
            row = df_master.loc[concurso_atual]
            return [row[f'N{i}'] for i in range(1, 7)]
        except:
            return None

    def calcular_acertos(palpite, resultado_real):
        return len(set(palpite) & set(resultado_real))
        


    def save_palpites_pesos_json(historico_pesos_dict, outdir):
        # MOCKUP para a função de salvamento
        os.makedirs(os.path.join(outdir, 'PALPITES'), exist_ok=True)
        with open(os.path.join(outdir, 'PALPITES', 'PALPITES_PESOS_2.json'), 'w') as f:
            json.dump(historico_pesos_dict, f, indent=4)
# ===================================================================

# --- START PATCH: garantir índice numérico robusto ------------------
def _ensure_concurso_index(df, name_hint="df"):
    """
    Garante que o DataFrame terá índice inteiro representando 'Concurso'.
    Retorna DataFrame e boolean success.
    """
    # Se já for inteiro, OK
    if pd.api.types.is_integer_dtype(df.index):
        return df, True

    # 1) Se existir coluna 'Concurso', use-a (mais confiável)
    if 'Concurso' in df.columns:
        try:
            df = df.copy()
            df['Concurso'] = pd.to_numeric(df['Concurso'], errors='coerce')
            df = df.dropna(subset=['Concurso'])
            df['Concurso'] = df['Concurso'].astype(int)
            df = df.drop_duplicates(subset=['Concurso']).set_index('Concurso')
            df.index.name = None
            return df, True
        except Exception as e:
            logger.warning(f"Falha ao reindexar {name_hint} pela coluna 'Concurso': {e}")

    # 2) Se o índice é datetime, converta para uma sequência numérica baseada em ordem
    if pd.api.types.is_datetime64_any_dtype(df.index):
        try:
            df = df.copy().sort_index()
            # criar um índice inteiro que corresponde à posição ordinal do concurso
            new_index = list(range(1, len(df) + 1))
            df = df.reset_index(drop=True)
            df.index = new_index
            df.index.name = None
            logger.warning(f"{name_hint}: índice datetime convertido para índice sequencial inteiro (1..N).")
            return df, True
        except Exception as e:
            logger.warning(f"Falha ao converter índice datetime em {name_hint}: {e}")

    # 3) Tentar converter índice diretamente para numérico, se possível
    try:
        new_idx = pd.to_numeric(df.index, errors='coerce')
        if not new_idx.isna().all():
            df = df.copy()
            df.index = new_idx.fillna(method='ffill').astype(int)
            df.index.name = None
            logger.warning(f"{name_hint}: índice convertido para numérico via pd.to_numeric.")
            return df, True
    except Exception:
        pass

    # Se chegou aqui, não foi possível garantir índice inteiro
    logger.error(f"{name_hint}: não foi possível garantir índice inteiro (Concurso).")
    return df, False

    # --- use assim dentro do process_iterative_palpites ---
    df_features, ok_feat = _ensure_concurso_index(df_features, name_hint="df_features")
    df_master, ok_master = _ensure_concurso_index(df_master, name_hint="df_master")
    if not (ok_feat and ok_master):
        raise ValueError("Índices não puderam ser normalizados para inteiro. Verifique dados de entrada.")
    # --- END PATCH -------------------------------------------------------


def process_iterative_palpites(
    df_features: pd.DataFrame,
    df_master: pd.DataFrame,
    outdir: str,
    min_history: int,
    only_list: list[int] | None = None
) -> int:
    """
    PROCESSO ITERATIVO DE PALPITES - STEP 2 (VERSÃO AJUSTADA E INTELIGENTE)
    🔹 Evita repetição de dezenas entre palpites
    🔹 Impede regressão (não gera menos acertos que o anterior)
    🔹 Ajusta pesos iterativamente com base nos resultados reais
    🔹 Salva comparativos de pesos antes/depois para análise
    """

    logger.info("===================================================================")
    logger.info("🧩 Iniciando processamento de palpites iterativos (Step 2) — versão ajustada")
    logger.info("===================================================================")

    try:
        df_features = df_features.copy()
        df_master = df_master.copy()

        # --------------------------- Normalização ---------------------------
        if 'Data' in df_features.columns:
            df_features['Data'] = pd.to_datetime(df_features['Data'], errors='coerce')
            df_features_no_data = df_features.drop(columns=['Data']).copy()
        else:
            df_features_no_data = df_features.copy()

        if 'Data' in df_master.columns:
            df_master['Data'] = pd.to_datetime(df_master['Data'], errors='coerce')
            df_master_no_data = df_master.drop(columns=['Data']).copy()
        else:
            df_master_no_data = df_master.copy()

        df_features, ok_feat = _ensure_concurso_index(df_features, name_hint="df_features")
        df_master, ok_master = _ensure_concurso_index(df_master, name_hint="df_master")

        if not (ok_feat and ok_master):
            logger.error("Índices não puderam ser normalizados para inteiro. Abortando processamento.")
            return 1

        logger.info(f"Depois do pré-processamento: df_features.index.dtype={df_features.index.dtype}, df_master.index.dtype={df_master.index.dtype}")
        logger.info(f"Tamanho df_features={len(df_features)}, df_master={len(df_master)}")

        concursos_disponiveis = sorted(df_features.index.tolist())
        if not concursos_disponiveis:
            logger.error("Nenhum concurso encontrado em df_features.")
            return 1

        start_index = next((i for i, c in enumerate(concursos_disponiveis) if c > min_history), 0)
        concursos_a_simular = concursos_disponiveis[start_index:]

        if only_list:
            concursos_a_simular = [c for c in concursos_a_simular if c in only_list]
            logger.info(f"Executando apenas {len(concursos_a_simular)} concursos (via filtro only_list).")

        if not concursos_a_simular:
            logger.warning("Nenhum concurso elegível após min_history/only_list.")
            return 0

        last_concurso_pred = concursos_disponiveis[-1]
        concursos_hist = [c for c in concursos_a_simular if c < last_concurso_pred]
        is_final_pred = last_concurso_pred in concursos_a_simular

        logger.info(f"Concursos históricos a simular: {len(concursos_hist)} | Próximo PRED: {last_concurso_pred}")

        # --------------------------- Funções auxiliares ---------------------------
        def aplicar_bloqueio_repeticao(palpite_anterior, pesos):
            for dezena in palpite_anterior:
                if dezena in pesos:
                    pesos[dezena] *= 0.01
            return pesos

        def manter_ou_melhorar(palpite_anterior, acertos_anteriores, palpite_atual, acertos_atuais, pesos):
            if acertos_atuais < acertos_anteriores:
                for dezena in palpite_atual:
                    if dezena not in palpite_anterior:
                        pesos[dezena] *= 1.2
                    else:
                        pesos[dezena] *= 0.8
            return pesos

        # --------------------------- Loop principal ---------------------------
        start_time = time.time()
        colunas_palpite = [f'N{i}' for i in range(1, 7)]
        historico_final, historico_pesos_json_list = [], []

    #     for concurso_atual in concursos_hist:
    #         try:
    #             dados_treino = df_features_no_data.loc[df_features_no_data.index < concurso_atual].copy()
    #             resultado_real = get_real_result(df_master_no_data, concurso_atual)

    #             if dados_treino.empty or not resultado_real or len(dados_treino) < min_history:
    #                 logger.warning(f"⏩ Ignorando Concurso {concurso_atual}: dados insuficientes.")
    #                 continue

    #             iteracoes_concurso = {'Concurso': concurso_atual}
    #             pesos_base = adjust_weights(dados_treino, None, 0, iteracao=1)
    #             palpite_anterior = None
    #             acertos_anteriores = None

    #         #     # ---------- Iteração 1 ----------
    #         #     palpite_1, acertos_1, pesos_ajustados_1 = gerar_palpite_com_regras(
    #         #         pesos_base, resultado_real,
    #         #         selecionar_dezenas_fn=selecionar_dezenas_com_peso,
    #         #         calcular_acertos_fn=calcular_acertos
    #         #     )

    #         #     # 🔁 Feedback: ajuste de pesos após Iteração 1
    #         #     for dezena in range(1, 61):
    #         #         if dezena in resultado_real and dezena in palpite_1:
    #         #             pesos_ajustados_1[dezena] *= 1.1  # reforço
    #         #         elif dezena in palpite_1 and dezena not in resultado_real:
    #         #             pesos_ajustados_1[dezena] *= 0.95  # penaliza erro
    #         #         else:
    #         #             # pesos_ajustados_1[dezena] *= 0.99  # leve decaimento
    #         #             chave = f"Dezena_{dezena}_Score"
    #         #             if chave in pesos_ajustados_1:
    #         #                 pesos_ajustados_1[chave] *= 0.99

    #         #     soma = sum(pesos_ajustados_1.values())
    #         #     if soma > 0:
    #         #         for d in pesos_ajustados_1:
    #         #             pesos_ajustados_1[d] /= soma

    #         #     iteracoes_concurso.update({
    #         #         **dict(zip(colunas_palpite, palpite_1)),
    #         #         'Acertos': acertos_1
    #         #     })
    #         #     historico_pesos_json_list.append({**pesos_ajustados_1, 'Concurso': concurso_atual, 'Iteracao': 1})

    #         #     # ---------- Iteração 2 ----------
    #         #     palpite_2, acertos_2, pesos_ajustados_2 = gerar_palpite_com_regras(
    #         #         pesos_ajustados_1, resultado_real, palpite_1, acertos_1,
    #         #         selecionar_dezenas_fn=selecionar_dezenas_com_peso,
    #         #         calcular_acertos_fn=calcular_acertos
    #         #     )

    #         #     # 🔁 Feedback: ajuste de pesos após Iteração 2
    #         #     for dezena in range(1, 61):
    #         #         if dezena in resultado_real and dezena in palpite_2:
    #         #             pesos_ajustados_2[dezena] *= 1.1
    #         #         elif dezena in palpite_2 and dezena not in resultado_real:
    #         #             pesos_ajustados_2[dezena] *= 0.95
    #         #         else:
    #         #             pesos_ajustados_2[dezena] *= 0.99
    #         #     soma = sum(pesos_ajustados_2.values())
    #         #     if soma > 0:
    #         #         for d in pesos_ajustados_2:
    #         #             pesos_ajustados_2[d] /= soma

    #         #     iteracoes_concurso.update({
    #         #         **dict(zip([f'{c}_2' for c in colunas_palpite], palpite_2)),
    #         #         'Acertos_2': acertos_2
    #         #     })
    #         #     historico_pesos_json_list.append({**pesos_ajustados_2, 'Concurso': concurso_atual, 'Iteracao': 2})

    #         #     # ---------- Iteração 3 ----------
    #         #     palpite_3, acertos_3, pesos_ajustados_3 = gerar_palpite_com_regras(
    #         #         pesos_ajustados_2, resultado_real, palpite_2, acertos_2,
    #         #         selecionar_dezenas_fn=selecionar_dezenas_com_peso,
    #         #         calcular_acertos_fn=calcular_acertos
    #         #     )

    #         #     # 🔁 Feedback: ajuste de pesos após Iteração 3
    #         #     for dezena in range(1, 61):
    #         #         if dezena in resultado_real and dezena in palpite_3:
    #         #             pesos_ajustados_3[dezena] *= 1.1
    #         #         elif dezena in palpite_3 and dezena not in resultado_real:
    #         #             pesos_ajustados_3[dezena] *= 0.95
    #         #         else:
    #         #             pesos_ajustados_3[dezena] *= 0.99
    #         #     soma = sum(pesos_ajustados_3.values())
    #         #     if soma > 0:
    #         #         for d in pesos_ajustados_3:
    #         #             pesos_ajustados_3[d] /= soma

    #         #     iteracoes_concurso.update({
    #         #         **dict(zip([f'{c}_3' for c in colunas_palpite], palpite_3)),
    #         #         'Acertos_3': acertos_3
    #         #     })
    #         #     historico_pesos_json_list.append({**pesos_ajustados_3, 'Concurso': concurso_atual, 'Iteracao': 3})
    #         #     historico_final.append(iteracoes_concurso)

    #         # except Exception as e:
    #         #     logger.error(f"Erro ao processar Concurso {concurso_atual}: {e}")
    #         #     logger.debug(traceback.format_exc())
    #         #     continue

    #         # ---------- Iteração 1 ----------
    #         palpite_1, acertos_1, pesos_ajustados_1 = gerar_palpite_com_regras(
    #             pesos_base, resultado_real,
    #             selecionar_dezenas_fn=selecionar_dezenas_com_peso,
    #             calcular_acertos_fn=calcular_acertos
    #         )

    #         # 🔁 Feedback: ajuste de pesos após Iteração 1 (compatível com chaves 'Dezena_X_Score')
    #         for dezena in range(1, 61):
    #             chave = f"Dezena_{dezena}_Score"
    #             try:
    #                 if dezena in resultado_real and dezena in palpite_1:
    #                     if chave in pesos_ajustados_1:
    #                         pesos_ajustados_1[chave] *= 1.1  # reforço
    #                 elif dezena in palpite_1 and dezena not in resultado_real:
    #                     if chave in pesos_ajustados_1:
    #                         pesos_ajustados_1[chave] *= 0.95  # penaliza erro
    #                 else:
    #                     if chave in pesos_ajustados_1:
    #                         pesos_ajustados_1[chave] *= 0.99  # leve decaimento
    #             except Exception:
    #                 continue

    #         soma = sum(v for v in pesos_ajustados_1.values() if isinstance(v, (int, float)))
    #         if soma > 0:
    #             for k in list(pesos_ajustados_1.keys()):
    #                 pesos_ajustados_1[k] = pesos_ajustados_1[k] / soma

    #         iteracoes_concurso.update({
    #             **dict(zip(colunas_palpite, palpite_1)),
    #             'Acertos': acertos_1
    #         })
    #         historico_pesos_json_list.append({**pesos_ajustados_1, 'Concurso': concurso_atual, 'Iteracao': 1})

    #         # ---------- Iteração 2 ----------
    #         palpite_2, acertos_2, pesos_ajustados_2 = gerar_palpite_com_regras(
    #             pesos_ajustados_1, resultado_real, palpite_1, acertos_1,
    #             selecionar_dezenas_fn=selecionar_dezenas_com_peso,
    #             calcular_acertos_fn=calcular_acertos
    #         )

    #         # 🔁 Feedback: ajuste de pesos após Iteração 2 (compatível com chaves 'Dezena_X_Score')
    #         for dezena in range(1, 61):
    #             chave = f"Dezena_{dezena}_Score"
    #             try:
    #                 if dezena in resultado_real and dezena in palpite_2:
    #                     if chave in pesos_ajustados_2:
    #                         pesos_ajustados_2[chave] *= 1.1
    #                 elif dezena in palpite_2 and dezena not in resultado_real:
    #                     if chave in pesos_ajustados_2:
    #                         pesos_ajustados_2[chave] *= 0.95
    #                 else:
    #                     if chave in pesos_ajustados_2:
    #                         pesos_ajustados_2[chave] *= 0.99
    #             except Exception:
    #                 continue

    #         soma = sum(v for v in pesos_ajustados_2.values() if isinstance(v, (int, float)))
    #         if soma > 0:
    #             for k in list(pesos_ajustados_2.keys()):
    #                 pesos_ajustados_2[k] = pesos_ajustados_2[k] / soma

    #         iteracoes_concurso.update({
    #             **dict(zip([f'{c}_2' for c in colunas_palpite], palpite_2)),
    #             'Acertos_2': acertos_2
    #         })
    #         historico_pesos_json_list.append({**pesos_ajustados_2, 'Concurso': concurso_atual, 'Iteracao': 2})

    #         # ---------- Iteração 3 ----------
    #         palpite_3, acertos_3, pesos_ajustados_3 = gerar_palpite_com_regras(
    #             pesos_ajustados_2, resultado_real, palpite_2, acertos_2,
    #             selecionar_dezenas_fn=selecionar_dezenas_com_peso,
    #             calcular_acertos_fn=calcular_acertos
    #         )

    #         # 🔁 Feedback: ajuste de pesos após Iteração 3 (compatível com chaves 'Dezena_X_Score')
    #         for dezena in range(1, 61):
    #             chave = f"Dezena_{dezena}_Score"
    #             try:
    #                 if dezena in resultado_real and dezena in palpite_3:
    #                     if chave in pesos_ajustados_3:
    #                         pesos_ajustados_3[chave] *= 1.1
    #                 elif dezena in palpite_3 and dezena not in resultado_real:
    #                     if chave in pesos_ajustados_3:
    #                         pesos_ajustados_3[chave] *= 0.95
    #                 else:
    #                     if chave in pesos_ajustados_3:
    #                         pesos_ajustados_3[chave] *= 0.99
    #             except Exception:
    #                 continue

    #         soma = sum(v for v in pesos_ajustados_3.values() if isinstance(v, (int, float)))
    #         if soma > 0:
    #             for k in list(pesos_ajustados_3.keys()):
    #                 pesos_ajustados_3[k] = pesos_ajustados_3[k] / soma

    #         iteracoes_concurso.update({
    #             **dict(zip([f'{c}_3' for c in colunas_palpite], palpite_3)),
    #             'Acertos_3': acertos_3
    #         })
    #         historico_pesos_json_list.append({**pesos_ajustados_3, 'Concurso': concurso_atual, 'Iteracao': 3})
    #         historico_final.append(iteracoes_concurso)



    #     # ---------- Salvamento ----------
    #     logger.info("💾 Iniciando salvamento dos palpites...")

    #     df_palpites = pd.DataFrame(historico_final)

    #     historico_pesos_dict = {}
    #     for item in historico_pesos_json_list:
    #         item_copy = item.copy()
    #         concurso = item_copy.pop("Concurso", None)
    #         iteracao = item_copy.pop("Iteracao", None)
    #         if concurso is None or iteracao is None:
    #             continue
    #         historico_pesos_dict.setdefault(concurso, {})[f"Iteracao_{iteracao}"] = item_copy

    #     path_excel = Path(outdir) / "PALPITES" / "PALPITES_2.xlsx"
    #     path_excel.parent.mkdir(parents=True, exist_ok=True)

    #     rows = []
    #     for row in historico_final:
    #         c = row["Concurso"]
    #         entry = row.copy()
    #         iter1 = historico_pesos_dict.get(c, {}).get("Iteracao_1", {})
    #         for d in range(1, 61):
    #             entry[f"Peso_Dez_{d}"] = iter1.get(f"Dezena_{d}_Score", None)
    #         rows.append(entry)

    #     df_out = pd.DataFrame(rows)
    #     save_palpites_to_excel(path_excel, df_out, df_master=df_master)

    #     elapsed = time.time() - start_time
    #     logger.info("===================================================================")
    #     logger.info("✅ Step 2 concluído com sucesso.")
    #     logger.info(f"📊 Concursos simulados: {len(concursos_hist)}")
    #     logger.info(f"⏱️ Tempo total: {elapsed:.1f}s")
    #     logger.info(f"📁 Arquivo salvo em: {path_excel}")
    #     logger.info("===================================================================")
    #     return 0

    # except Exception as e:
    #     logger.error(f"Erro inesperado em process_iterative_palpites: {e}")
    #     logger.debug(traceback.format_exc())
    #     return 3
        for concurso_atual in concursos_hist:
            try:
                dados_treino = df_features_no_data.loc[df_features_no_data.index < concurso_atual].copy()
                resultado_real = get_real_result(df_master_no_data, concurso_atual)

                if dados_treino.empty or not resultado_real or len(dados_treino) < min_history:
                    logger.warning(f"⏩ Ignorando Concurso {concurso_atual}: dados insuficientes.")
                    continue

                iteracoes_concurso = {'Concurso': concurso_atual}
                pesos_base = adjust_weights(dados_treino, None, 0, iteracao=1)
                palpite_anterior = None
                acertos_anteriores = None

                # ---------- Iteração 1 ----------
                palpite_1, acertos_1, pesos_ajustados_1 = gerar_palpite_com_regras(
                    pesos_base, resultado_real,
                    selecionar_dezenas_fn=selecionar_dezenas_com_peso,
                    calcular_acertos_fn=calcular_acertos
                )

                # 🔁 Feedback: ajuste de pesos após Iteração 1
                for dezena in range(1, 61):
                    chave = f"Dezena_{dezena}_Score"
                    try:
                        if dezena in resultado_real and dezena in palpite_1:
                            if chave in pesos_ajustados_1:
                                pesos_ajustados_1[chave] *= 1.1  # reforço
                        elif dezena in palpite_1 and dezena not in resultado_real:
                            if chave in pesos_ajustados_1:
                                pesos_ajustados_1[chave] *= 0.95  # penaliza erro
                        else:
                            if chave in pesos_ajustados_1:
                                pesos_ajustados_1[chave] *= 0.99  # leve decaimento
                    except Exception:
                        continue

                soma = sum(v for v in pesos_ajustados_1.values() if isinstance(v, (int, float)))
                if soma > 0:
                    for k in list(pesos_ajustados_1.keys()):
                        pesos_ajustados_1[k] = pesos_ajustados_1[k] / soma

                iteracoes_concurso.update({
                    **dict(zip(colunas_palpite, palpite_1)),
                    'Acertos': acertos_1
                })
                historico_pesos_json_list.append({**pesos_ajustados_1, 'Concurso': concurso_atual, 'Iteracao': 1})

                # ---------- Iteração 2 ----------
                palpite_2, acertos_2, pesos_ajustados_2 = gerar_palpite_com_regras(
                    pesos_ajustados_1, resultado_real, palpite_1, acertos_1,
                    selecionar_dezenas_fn=selecionar_dezenas_com_peso,
                    calcular_acertos_fn=calcular_acertos
                )

                # 🔁 Feedback: ajuste de pesos após Iteração 2
                for dezena in range(1, 61):
                    chave = f"Dezena_{dezena}_Score"
                    try:
                        if dezena in resultado_real and dezena in palpite_2:
                            if chave in pesos_ajustados_2:
                                pesos_ajustados_2[chave] *= 1.1
                        elif dezena in palpite_2 and dezena not in resultado_real:
                            if chave in pesos_ajustados_2:
                                pesos_ajustados_2[chave] *= 0.95
                        else:
                            if chave in pesos_ajustados_2:
                                pesos_ajustados_2[chave] *= 0.99
                    except Exception:
                        continue

                soma = sum(v for v in pesos_ajustados_2.values() if isinstance(v, (int, float)))
                if soma > 0:
                    for k in list(pesos_ajustados_2.keys()):
                        pesos_ajustados_2[k] = pesos_ajustados_2[k] / soma

                iteracoes_concurso.update({
                    **dict(zip([f'{c}_2' for c in colunas_palpite], palpite_2)),
                    'Acertos_2': acertos_2
                })
                historico_pesos_json_list.append({**pesos_ajustados_2, 'Concurso': concurso_atual, 'Iteracao': 2})

                # ---------- Iteração 3 ----------
                palpite_3, acertos_3, pesos_ajustados_3 = gerar_palpite_com_regras(
                    pesos_ajustados_2, resultado_real, palpite_2, acertos_2,
                    selecionar_dezenas_fn=selecionar_dezenas_com_peso,
                    calcular_acertos_fn=calcular_acertos
                )

                # 🔁 Feedback: ajuste de pesos após Iteração 3
                for dezena in range(1, 61):
                    chave = f"Dezena_{dezena}_Score"
                    try:
                        if dezena in resultado_real and dezena in palpite_3:
                            if chave in pesos_ajustados_3:
                                pesos_ajustados_3[chave] *= 1.1
                        elif dezena in palpite_3 and dezena not in resultado_real:
                            if chave in pesos_ajustados_3:
                                pesos_ajustados_3[chave] *= 0.95
                        else:
                            if chave in pesos_ajustados_3:
                                pesos_ajustados_3[chave] *= 0.99
                    except Exception:
                        continue

                soma = sum(v for v in pesos_ajustados_3.values() if isinstance(v, (int, float)))
                if soma > 0:
                    for k in list(pesos_ajustados_3.keys()):
                        pesos_ajustados_3[k] = pesos_ajustados_3[k] / soma

                iteracoes_concurso.update({
                    **dict(zip([f'{c}_3' for c in colunas_palpite], palpite_3)),
                    'Acertos_3': acertos_3
                })
                historico_pesos_json_list.append({**pesos_ajustados_3, 'Concurso': concurso_atual, 'Iteracao': 3})
                historico_final.append(iteracoes_concurso)

            except Exception as e:
                logger.error(f"Erro ao processar Concurso {concurso_atual}: {e}")
                logger.debug(traceback.format_exc())
                continue

        # ---------- Salvamento ----------
        logger.info("💾 Iniciando salvamento dos palpites...")

        df_palpites = pd.DataFrame(historico_final)

        historico_pesos_dict = {}
        for item in historico_pesos_json_list:
            item_copy = item.copy()
            concurso = item_copy.pop("Concurso", None)
            iteracao = item_copy.pop("Iteracao", None)
            if concurso is None or iteracao is None:
                continue
            historico_pesos_dict.setdefault(concurso, {})[f"Iteracao_{iteracao}"] = item_copy

        path_excel = Path(outdir) / "PALPITES" / "PALPITES_2.xlsx"
        path_excel.parent.mkdir(parents=True, exist_ok=True)

        rows = []
        for row in historico_final:
            c = row["Concurso"]
            entry = row.copy()
            iter1 = historico_pesos_dict.get(c, {}).get("Iteracao_1", {})
            for d in range(1, 61):
                entry[f"Peso_Dez_{d}"] = iter1.get(f"Dezena_{d}_Score", None)
            rows.append(entry)

        df_out = pd.DataFrame(rows)
        # ---------- Realce visual dos acertos (Palpite 2 e 3) ---------
        # Salva o DataFrame normalmente
        save_palpites_to_excel(path_excel, df_out, df_master=df_master)

        # Reabre o arquivo para aplicar formatação
        wb = load_workbook(path_excel)
        ws = wb.active

        # Cria estilos de destaque
        fill_acerto_2 = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")  # verde claro
        fill_acerto_3 = PatternFill(start_color="BDD7EE", end_color="BDD7EE", fill_type="solid")  # azul claro

        # Detecta colunas de dezenas do palpite 2 e 3
        cols_palpite2 = [c for c in ws[1] if "_2" in (c.value or "") and "Palpite" in (c.value or "")]
        cols_palpite3 = [c for c in ws[1] if "_3" in (c.value or "") and "Palpite" in (c.value or "")]

        # Pinta as células cujos valores coincidem com as dezenas sorteadas
        for row in ws.iter_rows(min_row=2):
            valores = {cell.column_letter: cell.value for cell in row}
            # Extrai as dezenas sorteadas reais, se existirem
            sorteadas = [valores.get(f"Dez_{i}") for i in range(1, 7) if f"Dez_{i}" in valores]

            # Itera sobre os palpites
            for c in cols_palpite2:
                if c.column_letter in valores and valores[c.column_letter] in sorteadas:
                    ws[f"{c.column_letter}{row[0].row}"].fill = fill_acerto_2
            for c in cols_palpite3:
                if c.column_letter in valores and valores[c.column_letter] in sorteadas:
                    ws[f"{c.column_letter}{row[0].row}"].fill = fill_acerto_3

        # Salva de volta com o destaque
        wb.save(path_excel)
        logger.info("🎨 Formatação aplicada: dezenas acertadas dos palpites 2 e 3 destacadas no Excel.")




        elapsed = time.time() - start_time
        logger.info("===================================================================")
        logger.info("✅ Step 2 concluído com sucesso.")
        logger.info(f"📊 Concursos simulados: {len(concursos_hist)}")
        logger.info(f"⏱️ Tempo total: {elapsed:.1f}s")
        logger.info(f"📁 Arquivo salvo em: {path_excel}")
        logger.info("===================================================================")
        return 0

    except Exception as e:
        logger.error(f"Erro inesperado em process_iterative_palpites: {e}")
        logger.debug(traceback.format_exc())
        return 3




def simulate_cv(historico_palpites_list, df_master, scores_map, k=10):
    """
    Simula os últimos k concursos usando os scores_map e retorna média de acertos.
    historico_palpites_list: lista dos últimos k palpites (os últimos gerados por seu sistema)
    df_master: dataframe com resultados reais
    """
    if k <= 0: return 0.0
    if len(historico_palpites_list) < k: k = len(historico_palpites_list)
    total_acertos = 0
    for i in range(-k, 0):
        pal = historico_palpites_list[i]
        concurso = None
        # se tiver mapeamento concurso->palpite, pegue concurso correspondente; se não, pulamos
        # aqui fazemos avaliação simples: compara pal com resultado conhecido no mesmo índice (assumindo alinhamento)
        # então você deve manter historico_palpites_list e lista de concursos paralela na mesma ordem
        # Exemplo simples:
        # real = df_master.iloc[i][['N1','N2','N3','N4','N5','N6']].tolist()
        try:
            real = df_master.iloc[i][['N1','N2','N3','N4','N5','N6']].tolist()
            total_acertos += calcular_acertos(pal, real)
        except Exception:
            continue
    return total_acertos / (k if k>0 else 1)



def calcular_correlacao(df_features: pd.DataFrame, df_master: pd.DataFrame) -> Dict[str, float]:
    """
    Calcula o coeficiente de correlação (Pearson) entre cada indicador (Feature) 
    e a ocorrência real da dezena no concurso.
    
    Retorna um dicionário com a correlação absoluta média para cada coluna/indicador.
    """
    logger.info("Iniciando cálculo de Correlação para filtragem de indicadores...")
    
    # DataFrame para rastrear a ocorrência real (TARGET)
    df_target = pd.DataFrame(index=df_master.index)
    
    # Cria colunas 'D_XX_OCORRENCIA' (1 se a dezena XX saiu, 0 caso contrário)
    for dezena in DEZENA_COLS:
        col_dezena = f'D{dezena}'
        df_target[f'D_{dezena}_OCORRENCIA'] = df_master.apply(
            lambda row: 1 if dezena in row[['D1', 'D2', 'D3', 'D4', 'D5', 'D6']].tolist() else 0,
            axis=1
        )
        
    # Remove colunas não-numéricas do df_features para o cálculo
    df_numeric_features = df_features.select_dtypes(include=np.number).fillna(0)
    
    feature_correlations = {}
    
    # Calcula a correlação para cada feature (coluna) contra todas as 60 dezenas
    for feature in df_numeric_features.columns:
        if feature.startswith('D_'): # Ignora indicadores de ocorrência que podem ter sido criados
            continue
            
        correlations = []
        for dezena in DEZENA_COLS:
            target_col = f'D_{dezena}_OCORRENCIA'
            if target_col in df_target.columns:
                # Calcula a correlação entre o indicador e a ocorrência daquela dezena
                corr = df_numeric_features[feature].corr(df_target[target_col])
                if not pd.isna(corr):
                    correlations.append(abs(corr))
        
        if correlations:
            # Usa a correlação absoluta média como medida de relevância do indicador
            feature_correlations[feature] = np.mean(correlations)
            
    logger.info(f"Correlação calculada para {len(feature_correlations)} indicadores.")
    return feature_correlations


def filtrar_e_ponderar_indicadores(feature_correlations: Dict[str, float], threshold: float) -> Dict[str, float]:
    """
    Filtra indicadores com correlação abaixo do limit e gera um mapa de pesos.
    Os indicadores restantes recebem um peso proporcional à sua correlação.
    """
    logger.info(f"Filtrando indicadores com correlação média abaixo de {threshold}...")
    
    indicator_weights = {}
    features_mantidas = 0
    
    for feature, corr_value in feature_correlations.items():
        if corr_value >= threshold:
            # Normaliza o peso entre 0 e 1 ou usa a correlação diretamente como peso
            indicator_weights[feature] = corr_value 
            features_mantidas += 1
        else:
            indicator_weights[feature] = 0.0 # Zera o peso se for irrelevante

    logger.info(f"Resultado: {features_mantidas} indicadores mantidos (peso > 0). {len(feature_correlations) - features_mantidas} descartados/zerados.")
    return indicator_weights

def filtrar_numeros_saturados(
    dados_treino: pd.DataFrame,
    limit: int = SATURATION_LIMIT,
    log_debug: bool = False
) -> List[int]:

    """
    Identifica dezenas que NÃO apareceram nos últimos `limit` concursos.
    Retorna uma lista de dezenas 'saturadas', que serão penalizadas.

    ⚙️ Regras de Robustez:
    - Garante que há colunas D1..D6.
    - Evita iterrows (performance otimizada com lógica vetorizada).
    - Protegido contra datasets pequenos ou com dados faltantes.
    """

    # --- VALIDAÇÕES BÁSICAS ---
    if dados_treino is None or dados_treino.empty:
        if log_debug:
            logger.debug("filtrar_numeros_saturados: dados_treino vazio → nenhum saturado.")
        return []

    # Garante a presença das colunas necessárias
    required_cols = ['D1', 'D2', 'D3', 'D4', 'D5', 'D6']
    for col in required_cols:
        if col not in dados_treino.columns:
            if log_debug:
                logger.debug(f"filtrar_numeros_saturados: coluna {col} ausente → ignorando saturação.")
            return []

    # Se há menos concursos que o limite, não há saturação ainda
    if len(dados_treino) < limit:
        if log_debug:
            logger.debug(f"filtrar_numeros_saturados: apenas {len(dados_treino)} concursos < limite {limit}.")
        return []

    # --- SELECIONA OS ÚLTIMOS 'limit' CONCURSOS ---
    recent_history = dados_treino.tail(limit)[required_cols].astype(int)

    # --- LÓGICA VETORIZADA EFICIENTE ---
    # Coleta todos os números sorteados no período
    numeros_que_sairam = set(recent_history.values.flatten())

    saturados = []
    for dezena in DEZENA_COLS:
        if dezena not in numeros_que_sairam:
            saturados.append(dezena)

    if log_debug and saturados:
        logger.debug(f"Saturados detectados (nenhuma aparição em {limit} concursos): {len(saturados)} dezenas")
    elif log_debug:
        logger.debug("Nenhuma dezena saturada detectada.")

    return saturados

#     return scores
def adjust_weights(
    dados_treino: pd.DataFrame,
    palpite_anterior: list[int] | None,
    acertos_anterior: int,
    iteracao: int,
    peso_global_anterior: float | None = None,
    indicator_weights_map: dict[str, float] | None = None,
    historico_sem_acerto: dict[int, int] | None = None,
    df_master: pd.DataFrame | None = None,
    historico_palpites_list: list[list[int]] | None = None
) -> dict[str, float]:
    """
    Retorna dicionário de scores por dezena: 'Dezena_{n}_Score': float.
    Aplica:
     - score base por indicadores (se houver)
     - penalidade por saturação (zona morta)
     - penalidade por combos repetidos via co-ocorrência
     - penalidade pela memória curta (janela)
     - reforço por quase-acerto
     - regularização (overfitting)
    """
    # inicial
    scores = {f'Dezena_{d}_Score': 0.0 for d in range(1, 61)}
    # 1) Score base simples: frequência histórica (fallback) ou usando indicator_weights_map
    try:
        # fallback: contagem nos dados de treino (N1..N6)
        flat = dados_treino[[f'N{i}' for i in range(1,7)]].values.flatten()
        freq = Counter(flat)
        total = sum(freq.values()) if freq else 1
        for d in range(1,61):
            # base: frequência relativa + recência inversa
            base_freq = freq.get(d, 0) / total
            scores[f'Dezena_{d}_Score'] = base_freq + 0.001  # evita zeros absolutos
    except Exception:
        pass

    # 2) Zona morta / saturação forte (atraso extremo)
    if df_master is not None:
        # calc atraso por dezena (quantos concursos desde última aparição)
        atrasos = {}
        for d in range(1,61):
            # encontar índices onde saiu
            mask = df_master[[f'N{i}' for i in range(1,7)]].isin([d]).any(axis=1)
            if mask.any():
                last_idx = mask[::-1].idxmax() if hasattr(mask, 'idxmax') else None
                # simpler: compute distance from last row
                try:
                    pos = df_master.index.get_loc(df_master[mask].index[-1])
                    atraso = len(df_master) - pos - 1
                except Exception:
                    atraso = 0
            else:
                atraso = len(df_master)
            atrasos[d] = atraso
        # penaliza se atraso > threshold (zona morta)
        ZONA_MORTA_LIM = 30
        for d, atraso in atrasos.items():
            if atraso >= ZONA_MORTA_LIM:
                key = f'Dezena_{d}_Score'
                scores[key] *= 0.1  # forte penalidade
            elif atraso >= (ZONA_MORTA_LIM//2):
                key = f'Dezena_{d}_Score'
                scores[key] *= 0.6

    # 3) Penalidade por saturação de combinação (histórico de palpites)
    if historico_palpites_list and len(historico_palpites_list) > 0:
        cooc = build_cooccurrence_matrix(historico_palpites_list)
        penalize_recurrent_combinations(scores, cooc, threshold_pair=6, penalty=0.5)

    # 4) Memória curta: evita que dezena apareça > max_times em last window_size
    if df_master is not None:
        wsize = 5
        max_times = 3
        recent_counts = window_count_recent_occurrences(df_master, window_size=wsize)
        for d, cnt in recent_counts.items():
            if cnt > max_times:
                key = f'Dezena_{d}_Score'
                if key in scores:
                    scores[key] *= 0.3

    # 5) Reforço por quase-acerto: se historico_palpites_list e você tem estatísticas por dezena com 1-2 acertos
    # Aqui é uma heurística: se um número aparece frequentemente em palpites que tiveram 1-2 acertos => leve reforço
    if historico_palpites_list:
        # precisa de contexto de acertos por palpite — se você tiver, inclua; aqui aplicamos um reforço leve por frequência
        freq_in_palpites = Counter([n for pal in historico_palpites_list for n in pal])
        for d, cnt in freq_in_palpites.items():
            if cnt >= 8: # apareceu muito nos ultimos palpites
                key = f'Dezena_{d}_Score'
                if key in scores:
                    scores[key] *= 1.05

    # 6) Penalidade por tabu (TABU_LIST)
    for n in TABU_LIST.keys():
        key = f'Dezena_{n}_Score'
        if key in scores:
            scores[key] *= 0.2

    # 7) Reforço / penalidade por palpite anterior (ajuste por acertos)
    if palpite_anterior:
        for n in palpite_anterior:
            key = f'Dezena_{n}_Score'
            if key not in scores: continue
            if acertos_anterior == 0:
                scores[key] *= 0.05
            elif acertos_anterior == 1:
                scores[key] *= 1.10
            elif acertos_anterior >= 2:
                scores[key] *= (1.0 + 0.1 * acertos_anterior)

    # 8) Regularização: se algum score for extremamente alto mas sem histórico de acertos, reduz
    # Normaliza e aplica L2-like shrink
    vals = list(scores.values())
    ssum = sum(vals) if sum(vals) != 0 else 1.0
    for k in list(scores.keys()):
        scores[k] = scores[k] / ssum

    # apply a lightweight shrink toward mean to avoid overfitting estatístico
    meanv = 1.0 / 60.0
    for k in list(scores.keys()):
        scores[k] = 0.85 * scores[k] + 0.15 * meanv

    return scores




def calcular_correlacao(indicadores: Dict[str, List[float]],
                        historico_resultados: List[int]) -> Dict[str, float]:
    """
    Calcula o coeficiente de Pearson para cada indicador em relação ao número de acertos.
    Usa essa correlação para filtrar indicadores irrelevantes.
    
    :param indicadores: dicionário {nome_indicador: [valores ao longo dos concursos]}
    :param historico_resultados: lista de inteiros com número de acertos em cada concurso
    :return: dicionário {nome_indicador: coeficiente_de_pearson}
    """
    if not indicadores:
        raise ValueError("Indicadores não podem ser vazios.")
    n_draws = len(historico_resultados)
    
    # Para cada indicador, devemos ter a mesma quantidade de pontos que o histórico
    for name, series in indicadores.items():
        if len(series) != n_draws:
            raise ValueError(f"Indicador '{name}' tem {len(series)} pontos; esperado {n_draws}.")

    correlacoes: Dict[str, float] = {}
    mean_result = sum(historico_resultados) / n_draws

    # Função auxiliar para média e desvio-padrão
    def stats(xs: List[float]):
        m = sum(xs) / n_draws
        var = sum((x - m) ** 2 for x in xs) / n_draws
        return m, math.sqrt(var)

    # Pré-calcula média e desvio do histórico de resultados
    _, std_result = stats(historico_resultados)
    if std_result == 0:
        raise ValueError("Desvio-padrão do histórico de resultados é zero; não é possível calcular correlação.")

    # Calcula Pearson para cada indicador
    for name, series in indicadores.items():
        mean_ind, std_ind = stats(series)
        if std_ind == 0:
            correlacoes[name] = 0.0  # sem variância não há correlação útil
            continue

        cov = sum((series[i] - mean_ind) * (historico_resultados[i] - mean_result)
                  for i in range(n_draws)) / n_draws
        correlacoes[name] = cov / (std_ind * std_result)

    return correlacoes

def reforco_progressivo(pesos: Dict[int, float],
                        ultima_aposta: List[int],
                        acertos: int) -> Dict[int, float]:
    """
    Ajusta os pesos visando progresso mínimo de acertos no próximo concurso.
    - Se 0 acertos: remove influência dos números falhados.
    - Se 1 acerto: reforça levemente para manter consistência.
    - Se >=2 acertos: reforço maior (progresso garantido).
    """
    novos = pesos.copy()

    if acertos == 0:
        for n in ultima_aposta:
            novos[n] = novos.get(n, 0) * 0.05  # penalização drástica
    elif acertos == 1:
        for n in ultima_aposta:
            novos[n] = novos.get(n, 0) * 1.1
    elif acertos >= 2:
        fator = 1.0 + (acertos * 0.1)
        for n in ultima_aposta:
            novos[n] = novos.get(n, 0) * fator

    soma = sum(novos.values())
    if soma == 0:
        raise ZeroDivisionError("Soma dos pesos zerada após reforço.")
    novos = {n: v / soma for n, v in novos.items()}
    return novos



# ------------------- MAIN -------------------

def main(input_path, outdir, min_history, only_list=None):
    """Função principal que orquestra o carregamento, feature engineering e predição."""
    
    # 1. Carregamento dos Dados
    # ALTERADO: Chamando a função correta de pré-processamento (load_draws_data_and_preprocess)
    # que inclui a lógica de parsing da coluna 'Números Sorteados'.
    df_master, exit_code = load_draws_data_and_preprocess(
        input_file=Path(input_path), 
        logger=logger, 
        min_history=min_history
    )
    
    if df_master is None or df_master.empty or exit_code != 0:
        logger.error(f"Nenhum sorteio válido encontrado. Abortando (exit {exit_code}).")
        return exit_code
        
    # 2. Fábrica de Features (Gera Dataset3 e Periodo_estatiscos.csv)
    df_features = feature_factory(df_master, min_history, outdir)
    logger.info(f"Depois do pré-processamento: df_features.index.dtype={df_features.index.dtype}, df_master.index.dtype={df_master.index.dtype}")

    # 3. Geração do Dataset3.pkl
    code_pkl = generate_dataset_3_pkl(df_features, outdir)
    if code_pkl != 0:
        return code_pkl
        
    # 4. Geração dos Palpites Iterativos (Gera PALPITES_2.xlsx e PALPITES_PESOS_2.json)
    code_palpites = process_iterative_palpites(df_features, df_master, outdir, min_history, only_list)
    
    return code_palpites



if __name__ == "__main__":
    try:
        parser = argparse.ArgumentParser(description="Step 2 PRO: Fábrica de Features e Palpites Iterativos.")
        parser.add_argument("--input", "-i", default="dados_sena/saida_tratada.xlsx", help="Arquivo de entrada (saida_tratada.xlsx ou similar).")
        parser.add_argument("--outdir", "-o", default="saida", help="Diretório de saída para Dataset3.pkl, Periodo_estatiscos.csv e PALPITES/.")
        parser.add_argument("--only", help="Lista de concursos separados por vírgula (ex: 2800,2801). Calcula apenas estes (e faz o último como PRED se for o caso).", default=None)
        parser.add_argument("--min_history", type=int, default=MIN_HISTORY_DEFAULT, help=f"Mínimo de concursos para iniciar a simulação (Default: {MIN_HISTORY_DEFAULT}).")
        
        args = parser.parse_args()
        
        only_list = None
        if args.only:
            try:
                only_list = [int(x.strip()) for x in args.only.split(",") if x.strip()]
            except Exception:
                logger.error("Parâmetro --only com formato inválido. Deve ser: 2800,2801,...")
                only_list = None
        
        # A chamada da main original já utiliza args.input, args.outdir, args.min_history
        code = main(args.input, args.outdir, args.min_history, only_list=only_list)
        sys.exit(code)
        
    except Exception as e:
        logger.error(f"Erro fatal no script: {e}")
        logger.debug(traceback.format_exc())
        sys.exit(4)