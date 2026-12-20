# --- IMPORTS LIMPOS E UNIFICADOS ---
from pathlib import Path
import os
import logging
import random
import re
from collections import defaultdict, Counter
from itertools import combinations

import pandas as pd
import numpy as np
import joblib
# [TF OPCIONAL] TensorFlow nao tem wheel no Python 3.13/3.14. O LSTM e opcional:
# sem ele, o gerador segue com Gerador Inteligente + Debate (o resto do codigo
# ja trata lstm_model=None). Import lazy para nao derrubar o script inteiro.
try:
    from tensorflow.keras.models import load_model
except Exception:
    load_model = None
from openpyxl import load_workbook  # apenas 1 vez

# Convenção: usar Path para caminhos e Path / str onde necessário


# Defina o ARQUIVO_BACKTEST uma vez
ARQUIVO_BACKTEST = Path("caminho/do/arquivo/backtest.xlsx")

# --- Configurações de Logging ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")

# --- Paths de Entrada (Saídas de Módulos Anteriores) ---
ARQUIVO_DADOS_PROCESSADOS = os.path.join("dados_processados", "dados_final.pkl")
ARQUIVO_HIPOTESES_META_ENSEMBLE = os.path.join("hipoteses_meta_ensemble", "hipoteses_meta_ensemble.xlsx")
ARQUIVO_TENDENCIAS_TEMPORAIS_TXT = os.path.join("relatorios_analise", "tendencias_temporais", "relatorio_tendencias_temporais.txt")

# Modelos e Scalers para inferência (precisamos do LSTM para a Soma_Total)
PASTA_MODELOS_SEQUENCIAIS = "modelos_sequenciais"
MODELO_LSTM_PATH = os.path.join(PASTA_MODELOS_SEQUENCIAIS, "lstm_model.keras")
SCALER_LSTM_PATH = os.path.join(PASTA_MODELOS_SEQUENCIAIS, "scaler_lstm.pkl")
FEATURE_COLS_LSTM_PATH = os.path.join(PASTA_MODELOS_SEQUENCIAIS, "feature_cols_lstm.pkl")

# # --- Paths de Saída (Resultados deste Módulo e Backtest) ---
# PASTA_JOGOS_SUGERIDOS = "jogos_sugeridos_ia"
# ARQUIVO_JOGOS_SUGERIDOS_EXCEL = os.path.join(PASTA_JOGOS_SUGERIDOS, "jogos_sugeridos_ia.xlsx")
# ARQUIVO_JOGOS_SUGERIDOS_TXT = os.path.join(PASTA_JOGOS_SUGERIDOS, "jogos_sugeridos_ia.txt")

# # Backtest outputs (localização solicitada: Machine_Learning_2/dados_sena/CHUTES_MEGA_SENA.xlsx)
# BACKTEST_DIR = os.path.join("Machine_Learning_2", "dados_sena")
# os.makedirs(BACKTEST_DIR, exist_ok=True)
# ARQUIVO_BACKTEST = os.path.join(BACKTEST_DIR, "CHUTES_MEGA_SENA.xlsx")
# ABA_DATASET = "DATASET1"


# --- Paths de Saída (Resultados deste Módulo e Backtest) ---
PASTA_JOGOS_SUGERIDOS = "jogos_sugeridos_ia"
ARQUIVO_JOGOS_SUGERIDOS_EXCEL = os.path.join(PASTA_JOGOS_SUGERIDOS, "jogos_sugeridos_ia.xlsx")
ARQUIVO_JOGOS_SUGERIDOS_TXT = os.path.join(PASTA_JOGOS_SUGERIDOS, "jogos_sugeridos_ia.txt")

# Backtest outputs (localização solicitada: Machine_Learning_2/dados_sena/CHUTES_MEGA_SENA.xlsx)
# AGORA AJUSTADO para ser relativo à pasta de execução 'Machine_Learning_2'
BACKTEST_DIR = "dados_sena" 

os.makedirs(BACKTEST_DIR, exist_ok=True)
ARQUIVO_BACKTEST = os.path.join(BACKTEST_DIR, "CHUTES_MEGA_SENA.xlsx")
ABA_DATASET = "DATASET1"


# Garante que a pasta de saída exista
os.makedirs(PASTA_JOGOS_SUGERIDOS, exist_ok=True)

# --- Constantes do LSTM (devem ser as mesmas usadas em aprendizado_sequencial.py) ---
TIMESTEP_LSTM = 10 # Quantos sorteios anteriores para prever o próximo
TARGET_LSTM_FEATURE = 'Soma_Total' # A coluna que o LSTM prevê

def carregar_dados_processados():
    """Carrega o DataFrame de dados processados."""
    if not os.path.exists(ARQUIVO_DADOS_PROCESSADOS):
        logging.error(f"❌ Arquivo de dados processados não encontrado: {ARQUIVO_DADOS_PROCESSADOS}")
        return None
    df = pd.read_pickle(ARQUIVO_DADOS_PROCESSADOS)
    logging.info(f"✔️ Dados processados carregados: {df.shape[0]} linhas, {df.shape[1]} colunas.")
    
    # 💡 CORREÇÃO: Reseta o índice se 'Concurso' for o nome do índice.
    # Isso move 'Concurso' de volta para uma coluna regular.
    if 'Concurso' in df.index.names:
        df = df.reset_index()
        logging.info("♻️ Índice resetado: 'Concurso' movido de volta para coluna.")
        
    # Ordenar por concurso para garantir a ordem temporal, essencial para LSTM
    if 'Concurso' in df.columns:
        df = df.sort_values(by='Concurso').reset_index(drop=True)
    else:
        logging.warning("⚠️ Coluna 'Concurso' não encontrada APÓS reset. A ordem temporal pode ser inconsistente.")
    
    return df


def carregar_dados_limite(concurso_limite):
    """
    Carrega os dados processados e retorna apenas os concursos com Concurso < concurso_limite.
    Se concurso_limite for None, retorna todo o DataFrame carregado.
    Adiciona logs para validar a origem dos dados e o maior concurso disponível.
    """
    df = carregar_dados_processados()
    if df is None:
        logging.error("❌ carregar_dados_limite: df retornou None de carregar_dados_processados().")
        return None

    # Normalizações defensivas: aceitar 'concurso' ou 'Concurso' e garantir tipo inteiro
    if 'Concurso' not in df.columns:
        if 'concurso' in df.columns:
            df = df.rename(columns={'concurso': 'Concurso'})
            logging.info("♻️ Renomeada coluna 'concurso' -> 'Concurso' para consistência.")
        else:
            # tenta resetar índice se necessário
            try:
                if df.index.name == 'Concurso' or 'Concurso' in df.index.names:
                    df = df.reset_index()
                    logging.info("♻️ Índice resetado para recuperar coluna 'Concurso'.")
            except Exception:
                pass

    if 'Concurso' not in df.columns:
        logging.error("❌ Coluna 'Concurso' não encontrada nos dados após normalização. Não é possível filtrar por concurso_limite.")
        return df

    # Forçar tipo inteiro na coluna 'Concurso' quando possível
    try:
        df['Concurso'] = df['Concurso'].astype(int)
    except Exception:
        logging.warning("⚠️ Não foi possível converter 'Concurso' para int — mantendo original (pode haver strings).")

    # Log da fonte e do maior concurso para validação
    try:
        max_conc = int(df['Concurso'].max())
        logging.info(f"🗂️ Fonte: {ARQUIVO_DADOS_PROCESSADOS}  — concurso máximo detectado: {max_conc}")
        logging.info(f"🔎 Últimos 5 concursos na fonte: {sorted(df['Concurso'].unique())[-5:]}")
    except Exception:
        logging.info("🔎 Não foi possível determinar 'Concurso' máximo para logs (dados possivelmente inconsistentes).")

    # Se não passou limite, retorna tudo (uso para previsões do próximo concurso)
    if concurso_limite is None:
        logging.info("ℹ️ concurso_limite não fornecido — retornando TODOS os dados carregados.")
        return df.reset_index(drop=True)

    # Aplica o filtro estrito: Concurso < concurso_limite
    try:
        concurso_limite_int = int(concurso_limite)
    except Exception:
        logging.error(f"❌ concurso_limite inválido: {concurso_limite}. Deve ser um inteiro ou None.")
        return df.reset_index(drop=True)

    # #df_limite = df.loc[df['Concurso'] < concurso_limite_int].copy().reset_index(drop=True)
    # df_limite = df.loc[df['Concurso'] <= concurso_limite_int].copy().reset_index(drop=True)
    # logging.info(f"✔️ Dados limitados até Concurso {concurso_limite_int - 1} carregados: {df_limite.shape[0]} linhas.")
    # return df_limite
    # Incluir o próprio concurso_limite nos dados carregados — evita pular 1 concurso (off-by-one)
    df_limite = df.loc[df['Concurso'] <= concurso_limite_int].copy().reset_index(drop=True)
    logging.info(f"✔️ Dados limitados até Concurso {concurso_limite_int} carregados: {df_limite.shape[0]} linhas.")
    if df_limite.empty:
        logging.warning(f"⚠️ carregar_dados_limite: df_limite ficou VAZIO para limite {concurso_limite_int}. Verifique source.")
    return df_limite



def carregar_hipoteses_meta_ensemble():
    """
    Carrega as hipóteses combinadas do módulo de meta-ensemble.
    Produz DataFrame com coluna adicional 'Jogo_Set' (frozenset de ints) para comparações rápidas.
    Robustez:
      - aceita linhas onde 'Jogo' é string "1, 2, 3, 4, 5, 6" ou lista/int iterável
      - ignora/filtra entradas inválidas com log
    """
    if not os.path.exists(ARQUIVO_HIPOTESES_META_ENSEMBLE):
        logging.warning(f"⚠️ Arquivo de hipóteses meta-ensemble não encontrado: {ARQUIVO_HIPOTESES_META_ENSEMBLE}. Gerando DataFrame vazio.")
        empty = pd.DataFrame(columns=["Jogo", "Score_Combinado", "Jogo_Set"])
        return empty

    try:
        df = pd.read_excel(ARQUIVO_HIPOTESES_META_ENSEMBLE)
        logging.info(f"✔️ Hipóteses meta-ensemble carregadas do arquivo: {ARQUIVO_HIPOTESES_META_ENSEMBLE} (linhas: {len(df)})")
    except Exception as e:
        logging.error(f"❌ Erro ao ler {ARQUIVO_HIPOTESES_META_ENSEMBLE}: {e}")
        return pd.DataFrame(columns=["Jogo", "Score_Combinado", "Jogo_Set"])

    # Garante colunas mínimas
    if "Jogo" not in df.columns:
        logging.warning("⚠️ Coluna 'Jogo' não encontrada no arquivo de hipóteses. Retornando DataFrame vazio.")
        return pd.DataFrame(columns=["Jogo", "Score_Combinado", "Jogo_Set"])

    # Função auxiliar de parsing robusto
    def parse_jogo_to_frozenset(val):
        try:
            if pd.isna(val):
                return frozenset()
            # Se já for um frozenset ou set
            if isinstance(val, frozenset):
                return val
            if isinstance(val, set):
                return frozenset(int(x) for x in val)
            # Se for lista/tupla de números
            if isinstance(val, (list, tuple, np.ndarray)):
                nums = [int(x) for x in val]
                return frozenset(nums)
            # Se for string "1,2,3,4,5,6" ou "1, 2, 3"
            if isinstance(val, str):
                parts = [p.strip() for p in val.split(",") if p.strip()]
                nums = [int(p) for p in parts if p.isdigit() or re.match(r'^\d+$', p)]
                return frozenset(nums)
        except Exception as e:
            logging.warning(f"⚠️ Falha ao converter entrada de 'Jogo' -> Jogo_Set ({val}): {e}")
        return frozenset()

    # Aplica parsing e cria coluna Jogo_Set
    df = df.copy()
    df["Jogo_Set"] = df["Jogo"].apply(parse_jogo_to_frozenset)

    # Filtra linhas inúteis (Jogo_Set vazio) mas mantendo log para auditoria
    invalid_mask = df["Jogo_Set"].apply(lambda s: len(s) != 6)
    if invalid_mask.any():
        count_invalid = invalid_mask.sum()
        logging.warning(f"⚠️ {count_invalid} hipóteses com 'Jogo' inválido/<>6 números foram carregadas e serão mantidas, mas 'Jogo_Set' está incompleto.")
        # opcional: remover essas linhas. Por enquanto mantemos (compatível com sua pipeline).
        # df = df.loc[~invalid_mask].reset_index(drop=True)

    logging.info(f"✔️ Hipóteses processadas: {len(df)} (coluna 'Jogo_Set' criada).")
    return df


def carregar_tendencias_temporais():
    """
    Lê o arquivo de relatório de tendências temporais e extrai os números
    em ascensão, queda e estáveis.
    Regras:
      - aceita variações no texto (acentos, espaços)
      - valida números no intervalo 1..60
      - remove duplicatas e ordena
    """
    tendencias = {"ascensao": [], "queda": [], "estaveis": []}
    if not os.path.exists(ARQUIVO_TENDENCIAS_TEMPORAIS_TXT):
        logging.warning(f"⚠️ Arquivo de tendências temporais não encontrado: {ARQUIVO_TENDENCIAS_TEMPORAIS_TXT}. As tendências não serão consideradas.")
        return tendencias

    try:
        with open(ARQUIVO_TENDENCIAS_TEMPORAIS_TXT, 'r', encoding='utf-8') as f:
            content = f.read()

            # Regex tolerante (aceita variações como "Números em Ascensão" / "Numeros em Ascensao")
            ascensao_match = re.search(r"[Nn]umeros(?: em)? [Ee]m? ?[Aa]scen[sš]ão[:]? \[?(.*?)\]?(?:\n|$)", content, flags=re.UNICODE)
            if not ascensao_match:
                ascensao_match = re.search(r"N[úu]meros em Ascensão: \[(.*?)\]", content, flags=re.UNICODE)

            queda_match = re.search(r"[Nn]umeros(?: em)? [Qq]ueda[:]? \[?(.*?)\]?(?:\n|$)", content, flags=re.UNICODE)
            estaveis_match = re.search(r"[Nn]umeros(?: )?[Ee]st[aá]veis[:]? \[?(.*?)\]?(?:\n|$)", content, flags=re.UNICODE)

            def parse_numbers_from_match(match):
                if not match:
                    return []
                raw = match.group(1)
                # Extrai todos os números inteiros encontrados
                found = re.findall(r"\d{1,2}", raw)
                nums = []
                for s in found:
                    try:
                        n = int(s)
                        if 1 <= n <= 60:
                            nums.append(n)
                    except Exception:
                        continue
                # Remove duplicatas e ordena
                return sorted(list(set(nums)))

            tendencias["ascensao"] = parse_numbers_from_match(ascensao_match)
            tendencias["queda"] = parse_numbers_from_match(queda_match)
            tendencias["estaveis"] = parse_numbers_from_match(estaveis_match)

            logging.info(f"✔️ Tendências temporais carregadas de: {ARQUIVO_TENDENCIAS_TEMPORAIS_TXT}")
            logging.info(f"   - Ascensão ({len(tendencias['ascensao'])}): {tendencias['ascensao']}")
            logging.info(f"   - Queda   ({len(tendencias['queda'])}): {tendencias['queda']}")
            logging.info(f"   - Estáveis ({len(tendencias['estaveis'])}): {tendencias['estaveis']}")

    except Exception as e:
        logging.error(f"❌ Erro ao carregar tendências temporais: {e}")

    return tendencias



def carregar_modelo_lstm_e_scaler():
    """Carrega o modelo LSTM, o scaler e as colunas de features para a previsão da Soma_Total."""
    lstm_model = None
    scaler = None
    feature_cols = None
    
    # 1. Carregar Modelo (so se o TensorFlow estiver disponivel)
    if load_model is not None and os.path.exists(MODELO_LSTM_PATH):
        try:
            lstm_model = load_model(MODELO_LSTM_PATH)
            logging.info("✔️ Modelo LSTM carregado com sucesso.")
        except Exception as e:
            logging.error(f"❌ Erro ao carregar o modelo LSTM: {e}")

    # 2. Carregar Scaler
    if os.path.exists(SCALER_LSTM_PATH):
        try:
            scaler = joblib.load(SCALER_LSTM_PATH)
            logging.info("✔️ Scaler (MinMaxScaler) carregado com sucesso.")
        except Exception as e:
            logging.error(f"❌ Erro ao carregar o scaler: {e}")

    # 3. Carregar Colunas de Features
    if os.path.exists(FEATURE_COLS_LSTM_PATH):
        try:
            feature_cols = joblib.load(FEATURE_COLS_LSTM_PATH)
            logging.info(f"✔️ Colunas de features (Total: {len(feature_cols)}) carregadas com sucesso.")
        except Exception as e:
            logging.error(f"❌ Erro ao carregar as colunas de features: {e}")
            
    if lstm_model is None or scaler is None or feature_cols is None:
        if lstm_model is None or scaler is None or feature_cols is None:
            logging.warning("⚠️ Modelo, Scaler ou Feature Columns ausentes/inválidos. A previsão da Soma_Total não será utilizada.")
        return None, None, None
        
    return lstm_model, scaler, feature_cols

def criar_sequencia_lstm(df_scaled, target_feature_index, timestep=TIMESTEP_LSTM):
    """
    Cria a sequência (X) e o alvo (y) para a previsão LSTM.
    Usado aqui apenas para o último 'timestep' de dados para a previsão.
    """
    # X_previsao: A última janela de dados (TIMESTEP_LSTM) para fazer a previsão
    X_previsao = df_scaled.tail(timestep).values
    
    # O reshape é crucial: (1, timestep, num_features)
    X_previsao = X_previsao.reshape(1, timestep, X_previsao.shape[1])
    
    return X_previsao

def prever_soma_total(df_input, model, scaler, feature_cols, TIMESTEP_LSTM):
    """
    Usa o modelo LSTM treinado para prever a 'Soma_Total' do próximo concurso.
    Agora valida tamanho e mantém nomes de features no scaler.
    """
    try:
        if df_input is None or df_input.empty:
            logging.warning("⚠️ DataFrame de entrada vazio para previsão.")
            return None

        # Garantir colunas compatíveis
        missing_cols = [c for c in feature_cols if c not in df_input.columns]
        if missing_cols:
            logging.warning(f"⚠️ Colunas ausentes na entrada: {missing_cols}")
            return None

        if len(df_input) < TIMESTEP_LSTM:
            logging.warning(f"⚠️ Dados insuficientes ({len(df_input)}) para previsão LSTM. Necessário {TIMESTEP_LSTM}.")
            return None



        if df_input[feature_cols].shape[1] != len(feature_cols):
            logging.error("❌ Dimensão incorreta nas features — scaler incompatível.")
            return None

        # Escala com DataFrame (mantém nomes de features)
        df_scaled_array = scaler.transform(df_input[feature_cols])
        df_scaled = pd.DataFrame(df_scaled_array, columns=feature_cols)

        # Criar sequência de entrada
        X_input = df_scaled.tail(TIMESTEP_LSTM).values.reshape(1, TIMESTEP_LSTM, len(feature_cols))
        y_pred = model.predict(X_input, verbose=0)
        soma_prevista = float(y_pred[0][0])

        logging.info(f"✔️ Previsão da Soma_Total (LSTM) para o próximo concurso: {soma_prevista:.2f}")
        return soma_prevista

    except Exception as e:
        logging.error(f"❌ Erro ao prever soma total: {e}")
        return None



def calcular_score_por_padrao(jogo_set, tendencias, soma_prevista=None):
    """
    Calcula um score para um jogo baseado em padrões, frequência, atraso,
    e proximidade da Soma_Total prevista pelo LSTM.
    
    Args:
        jogo_set (frozenset): O conjunto de 6 números do jogo.
        tendencias (dict): Dicionário com listas de números em 'ascensao', 'queda', 'estaveis'.
        soma_prevista (float): A Soma_Total prevista pelo LSTM (se disponível).
        
    Returns:
        float: O score combinado do jogo.
    """
    
    # --- Componente 1: Padrões de Tendência (Peso Alto) ---
    score_tendencia = 0.0
    
    # Contabiliza quantos números estão em ascensão (positivo) e queda (negativo)
    for num in jogo_set:
        if num in tendencias["ascensao"]:
            score_tendencia += 2.0 # Alto peso para ascensão
        elif num in tendencias["estaveis"]:
            score_tendencia += 0.5 # Peso neutro/baixo para estáveis
        elif num in tendencias["queda"]:
            score_tendencia -= 1.0 # Penalidade para números em queda

    # Garante que pelo menos 1 número seja ímpar e 1 seja par (penalidade se 0)
    num_impares = sum(1 for n in jogo_set if n % 2 != 0)
    num_pares = 6 - num_impares
    if num_impares == 0 or num_pares == 0:
        score_tendencia -= 0.5 # Leve penalidade por desequilíbrio

    # --- Componente 2: Proximidade da Soma_Total (Peso Médio/Alto) ---
    score_soma = 0.0
    if soma_prevista is not None:
        soma_atual = sum(jogo_set)
        # Distância em relação à previsão
        distancia = abs(soma_atual - soma_prevista)
        
        # Penalidade baseada na distância (normalizada pela faixa típica de Soma_Total, ~50 a ~300)
        # Assumindo a faixa de desvio aceitável (ex: 30 pontos)
        faixa_aceitavel = 30.0
        
        if distancia <= 5.0:
             score_soma += 5.0 # Bônus alto para proximidade extrema
        elif distancia <= faixa_aceitavel:
            # Score decrescente, de 5.0 até 0.0
            score_soma += (1 - (distancia / faixa_aceitavel)) * 5.0
        else:
            score_soma -= 2.0 # Penalidade por estar muito longe

    # --- Componente 3: Padrões de Distribuição (Peso Médio) ---
    score_distribuicao = 0.0
    
    # Check de números sequenciais (penalidade)
    jogo_list = sorted(list(jogo_set))
    sequencias = 0
    for i in range(len(jogo_list) - 1):
        if jogo_list[i+1] == jogo_list[i] + 1:
            sequencias += 1
            
    if sequencias >= 3: # 3 ou mais em sequência (ex: 1, 2, 3, 10, 15, 20)
        score_distribuicao -= 1.5
    elif sequencias >= 2: # 2 em sequência (ex: 1, 2, 5, 10, 15, 20)
        score_distribuicao -= 0.5

    # Check de números da mesma dezena (penalidade)
    dezenas = [n // 10 for n in jogo_set]
    contagem_dezenas = Counter(dezenas)
    for count in contagem_dezenas.values():
        if count >= 4: # 4 ou mais na mesma dezena (ex: 11, 12, 13, 14, 20, 30)
            score_distribuicao -= 2.0
        elif count == 0:
            score_distribuicao -= 0.5 # Leve penalidade se faltar uma dezena importante

    # --- Componente 4: Score do Meta-Ensemble (Se aplicável) ---
    # Este componente será adicionado na função principal 'gerar_combinacoes_e_score'
    
    # Score Final (Combinação Ponderada - pesos ajustados)
    score_final = (score_tendencia * 0.4) + (score_soma * 0.3) + (score_distribuicao * 0.3)
    
    return score_final

def gerar_combinacoes_e_score(df_limite, soma_prevista):
    """
    Gera as combinações candidatas, calcula o score combinado
    (Tendência + Soma_Total), e adiciona o score do Meta-Ensemble.
    """
    logging.info("🧠 Gerando combinações candidatas e aplicando score (Regras Inteligentes)...")
    
    # 1. Carregar tendências e hipóteses
    tendencias = carregar_tendencias_temporais()
    df_hipoteses = carregar_hipoteses_meta_ensemble() # Carrega hipóteses pre-geradas

    # 2. Gerar Jogos Baseados em Números Quentes/Frios/Estáveis (Pool de 10.000)
    # Pool de números: 
    # - 60% dos Números em Ascensão
    # - 30% dos Números Estáveis
    # - 10% de um pool misto (incluindo queda)
    
    pool_ascensao = tendencias["ascensao"]
    pool_estaveis = tendencias["estaveis"]
    pool_todos = list(range(1, 61))
    
    jogos_candidatos = set()
    num_combinacoes_gerar = 10000 # Número de jogos a gerar por simulação
    
    # Tentativa 1: Foco em ascensão + estáveis
    for _ in range(num_combinacoes_gerar // 2):
        # Seleção de 4 de Ascensão, 2 de Estáveis OU 3 de Ascensão, 3 de Estáveis
        if len(pool_ascensao) >= 4 and len(pool_estaveis) >= 2 and random.random() < 0.6:
            jogo = random.sample(pool_ascensao, 4) + random.sample(pool_estaveis, 2)
        elif len(pool_ascensao) >= 3 and len(pool_estaveis) >= 3 and random.random() < 0.8:
            jogo = random.sample(pool_ascensao, 3) + random.sample(pool_estaveis, 3)
        else:
            # Fallback para random do pool de todos
            jogo = random.sample(pool_todos, 6) 
            
        jogos_candidatos.add(frozenset(jogo))
        
    # Tentativa 2: Foco em diversidade e números pouco sorteados (baseado no pool_todos)
    for _ in range(num_combinacoes_gerar // 2):
        jogo = random.sample(pool_todos, 6)
        jogos_candidatos.add(frozenset(jogo))

    logging.info(f"✔️ {len(jogos_candidatos)} combinações únicas geradas para pontuação.")
    
    # 3. Calcular Score para cada jogo
    resultados_jogos = []
    
    for jogo_set in jogos_candidatos:
        # Calcular score primário (Padrão + Soma)
        score_ia = calcular_score_por_padrao(jogo_set, tendencias, soma_prevista)
        
        # Adicionar Score do Meta-Ensemble (se a hipótese existir)
        score_meta_ensemble = 0.0
        origem = "IA_Padrao" # Origem padrão

        if not df_hipoteses.empty:
            match = df_hipoteses.loc[df_hipoteses["Jogo_Set"] == jogo_set]
            if not match.empty:
                score_meta_ensemble = match["Score_Combinado"].iloc[0]
                # Este jogo foi reforçado por Meta-Ensemble
                origem = "IA_MetaEnsemble" 
        
        # Score Final Combinado (ponderação ajustada: 60% IA, 40% Meta-Ensemble)
        ai_score_final = (score_ia * 0.6) + (score_meta_ensemble * 0.4)

        resultados_jogos.append({
            "Jogo": ", ".join(map(str, sorted(list(jogo_set)))),
            "Jogo_Set": jogo_set,
            "AI_Score_Final": ai_score_final,
            "Origem": origem
        })
        
    df_jogos_sugeridos_finais = pd.DataFrame(resultados_jogos)
    
    # 4. Ordenar e Selecionar os Melhores
    df_jogos_sugeridos_finais = df_jogos_sugeridos_finais.sort_values(
        by=["AI_Score_Final", "Jogo"], ascending=[False, True]
    ).reset_index(drop=True)
    
    logging.info(f"✅ Geração de jogos finalizada. Total de jogos pontuados: {len(df_jogos_sugeridos_finais)}")
    
    return df_jogos_sugeridos_finais


def rodar_atualizacao_de_acertos(concurso_inicio, concurso_fim):
    """
    Atualiza (ou cria) os registros de acertos e scores no Excel CHUTES_MEGA_SENA.xlsx
    para todos os concursos entre concurso_inicio e concurso_fim (inclusive).
    Compatível com Path e pandas modernos.
    """
    from pathlib import Path

    caminho_backtest = Path(ARQUIVO_BACKTEST)

    if not caminho_backtest.exists():
        logging.error(f"❌ Arquivo de backtest não encontrado: {caminho_backtest}")
        return

    # 🧩 Carrega o Excel principal (DATASET1)
    try:
        df = pd.read_excel(caminho_backtest, sheet_name="DATASET1")
    except Exception as e:
        logging.error(f"❌ Erro ao ler Excel: {e}")
        return

    # ✅ Normaliza imediatamente
    df = _normalize_backtest_df_columns(df)
    if 'concurso' not in df.columns and 'Concurso' in df.columns:
        df['concurso'] = df['Concurso']

    logging.info(f"🔁 Atualizando acertos para concursos {concurso_inicio}–{concurso_fim}...")

    # 🧠 Carrega base de resultados oficiais
    try:
        df_resultados = pd.read_pickle("dados_processados/dados_final.pkl")
    except Exception as e:
        logging.error(f"❌ Erro ao carregar dados de resultados oficiais: {e}")
        return

    # 🔧 Normaliza nomes básicos
    if 'Concurso' not in df_resultados.columns:
        if 'concurso' in df_resultados.columns:
            df_resultados = df_resultados.rename(columns={'concurso': 'Concurso'})
        else:
            try:
                if df_resultados.index.name == 'Concurso' or 'Concurso' in df_resultados.index.names:
                    df_resultados = df_resultados.reset_index()
            except Exception:
                pass

    if 'Concurso' not in df_resultados.columns:
        logging.error("❌ Coluna 'Concurso' ausente em dados_processados.")
        return

    # Garante colunas n1..n6
    for i in range(1, 7):
        if f'n{i}' not in df_resultados.columns and f'N{i}' in df_resultados.columns:
            df_resultados[f'n{i}'] = df_resultados[f'N{i}']

    # 🔄 Loop de atualização
    for concurso in range(concurso_inicio, concurso_fim + 1):
        linha_resultado = df_resultados.loc[df_resultados['Concurso'] == concurso]
        if linha_resultado.empty:
            continue

        resultado = set()
        for c in ['n1', 'n2', 'n3', 'n4', 'n5', 'n6']:
            if c in linha_resultado.columns and not pd.isna(linha_resultado.iloc[0][c]):
                resultado.add(int(linha_resultado.iloc[0][c]))
        if not resultado:
            continue

        # 🔹 Garante colunas necessárias
        for col, default in [
            ('AI_Score_Final', pd.NA),
            ('numero_acertos', 0),
            ('estatistica_comparada_ao_todo', '')
        ]:
            if col not in df.columns:
                df[col] = default

        # 🔹 Atualiza cada linha correspondente
        mask = df['concurso'] == concurso
        for idx in df[mask].index:
            jog = {df.loc[idx, f'n{i}'] for i in range(1, 7) if not pd.isna(df.loc[idx, f'n{i}'])}
            df.loc[idx, 'numero_acertos'] = len(jog & resultado)
            df.loc[idx, 'estatistica_comparada_ao_todo'] = f"acertos_{int(df.loc[idx, 'numero_acertos'])}_de_6"
            if pd.isna(df.loc[idx, 'AI_Score_Final']):
                df.loc[idx, 'AI_Score_Final'] = 0.0

    # 💾 Salva de forma segura
    salvar_dataframe_em_excel_seguro(df, caminho_backtest, sheet_name="DATASET1")
    logging.info("✅ Atualização de acertos concluída com sucesso.")


# -------------------------
# Helper: normaliza colunas do backtest entre diferentes convenções
# -------------------------
def _normalize_backtest_df_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Normaliza colunas de DataFrames relacionados ao backtest/gerador:
    - Garante 'Concurso' (maiúscula) existe (a partir de 'concurso' ou do índice).
    - Garante colunas de números 'n1'..'n6' existam (a partir de 'N1'..'N6' se necessário).
    - Retorna cópia do DataFrame com colunas normalizadas.
    """
    if df is None or df.empty:
        return df

    df = df.copy()

    # 1) Garantir 'Concurso' como coluna (vindo de 'concurso' ou do índice)
    if 'Concurso' not in df.columns:
        if 'concurso' in df.columns:
            df = df.rename(columns={'concurso': 'Concurso'})
        else:
            # tenta resetar índice se o índice armazenava o concurso
            try:
                if df.index.name == 'Concurso' or 'Concurso' in df.index.names:
                    df = df.reset_index()
                else:
                    # olha se um índice numérico parece ser 'concurso' (não ideal)
                    pass
            except Exception:
                pass

    # 2) Garantir colunas de números em minúsculas 'n1'..'n6'
    for i in range(1, 7):
        lower = f'n{i}'
        upper = f'N{i}'
        if lower not in df.columns and upper in df.columns:
            df[lower] = df[upper]
        # se houver coluna com outro nome (ex: 'n_1'), não mexemos aqui

    return df



def salvar_ou_verificar_chute(df_novo, dados=None, nome_aba="Gerador_Inteligente"):
    if dados is None:
        dados = {}

    """
    Salva ou atualiza chutes no Excel principal, evitando duplicação.
    Faz concat segura (filtra frames vazios) e chama atualização do módulo de debate (lazy import).
    """
    try:
        from openpyxl import load_workbook
        import os

        caminho_arquivo = ARQUIVO_BACKTEST
        aba = nome_aba

        # Carregar existente (se houver)
        # Carregar existente (se houver) e normalizar colunas
        if os.path.exists(caminho_arquivo):
            try:
                df_existente = pd.read_excel(caminho_arquivo, sheet_name=aba)
                df_existente = _normalize_backtest_df_columns(df_existente)
            except Exception:
                df_existente = pd.DataFrame()
        else:
            df_existente = pd.DataFrame()


        # Concatenar de forma segura
        frames_validos = [p for p in [df_existente, df_novo] if p is not None and not p.empty]
        if frames_validos:
            df_final = pd.concat(frames_validos, ignore_index=True, sort=False)
        else:
            df_final = df_novo.copy()

        # Salvar no Excel (modo seguro)
        try:
            if os.path.exists(caminho_arquivo):
                salvar_dataframe_em_excel_seguro(df_final, caminho_arquivo, sheet_name=aba)
            else:
                salvar_dataframe_em_excel_seguro(df_final, caminho_arquivo, sheet_name=aba)
        except PermissionError:
            logging.warning(f"⚠️ Arquivo Excel '{caminho_arquivo}' está aberto. Feche-o para salvar.")
        except Exception as e:
            logging.error(f"❌ Erro ao salvar no Excel: {e}")

        logging.info(f"✅ {len(df_novo)} linhas do Gerador Inteligente salvas para concurso {dados.get('concurso')}.")


    
        try:
            concurso = int(dados.get('concurso', 0))
            rodar_atualizacao_de_acertos(concurso, concurso)
        except Exception as e:
            logging.warning(f"⚠️ Erro ao rodar atualização de acertos do debate (Concurso {dados.get('concurso')}): {e}")

    except Exception as e:
        logging.error(f"❌ Falha geral ao salvar/verificar chute: {e}")

    return True

# ==============================================================================
#           FUNÇÕES DA AI DE DEBATE (INTEGRAÇÃO DE Machine_Learning_debate_ai.py)
# ==============================================================================

# Funções simuladas para as diferentes AIs
def obter_sugestao_ai_padrao(df_limite):
    """Retorna uma sugestão simulada da AI Padrão."""
    # Simula a AI Padrão que foca em números quentes (do último ano)
    if df_limite is not None and not df_limite.empty:
        ultimos_concursos = df_limite.tail(300) # Últimos 300 sorteios (~2 anos)
        todos_numeros = []
        for col in [f'N{i}' for i in range(1, 7)]:
            todos_numeros.extend(ultimos_concursos[col].tolist())
        contagem = Counter(todos_numeros)
        numeros_quentes = [n for n, c in contagem.most_common(20)]
        
        if len(numeros_quentes) >= 6:
            return sorted(random.sample(numeros_quentes, 6))
    
    # Fallback aleatório
    return sorted(random.sample(range(1, 61), 6))

def obter_sugestao_ai_contrariana(df_limite):
    """Retorna uma sugestão simulada da AI Contrariana (foco em números frios)."""
    # Simula a AI Contrariana que foca em números frios (menos sorteados)
    if df_limite is not None and not df_limite.empty:
        todos_numeros = []
        for col in [f'N{i}' for i in range(1, 7)]:
            todos_numeros.extend(df_limite[col].tolist())
        contagem = Counter(todos_numeros)
        # Números frios (os 20 menos frequentes)
        numeros_frios = [n for n, c in contagem.most_common()[-20:]]
        
        if len(numeros_frios) >= 6:
            return sorted(random.sample(numeros_frios, 6))

    # Fallback aleatório
    return sorted(random.sample(range(1, 61), 6))

def obter_sugestao_ai_caotica(df_limite):
    """Retorna uma sugestão simulada da AI Caótica (foco em aleatoriedade extrema)."""
    # A Caótica simplesmente ignora o histórico e gera um jogo aleatório puro
    return sorted(random.sample(range(1, 61), 6))

def debater_sugestoes(sugestoes_ais):
    """
    Debate as sugestões das diferentes AIs para chegar a um consenso.
    Retorna uma lista final de 6 números sugeridos.
    """
    todos_numeros = []
    for sugestao in sugestoes_ais:
        todos_numeros.extend(sugestao)
    
    # Conta a frequência de cada número
    contagem_numeros = Counter(todos_numeros)

    # Ordena os números pela frequência (decrescente) e depois pelo valor do número (crescente)
    numeros_ordenados = sorted(contagem_numeros.items(), key=lambda item: (-item[1], item[0]))

    sugestao_final = []
    numeros_ja_selecionados = set()

    # Seleciona os 6 números mais votados
    for numero, _ in numeros_ordenados:
        if len(sugestao_final) < 6 and numero not in numeros_ja_selecionados:
            sugestao_final.append(numero)
            numeros_ja_selecionados.add(numero)
        if len(sugestao_final) == 6:
            break
    
    # Preenche com números aleatórios não repetidos se for preciso (raro)
    if len(sugestao_final) < 6:
        numeros_disponiveis = set(range(1, 61)) - numeros_ja_selecionados
        numeros_para_completar = random.sample(list(numeros_disponiveis), 6 - len(sugestao_final))
        sugestao_final.extend(numeros_para_completar)

    sugestao_final = sorted(list(set(sugestao_final))) # Garante 6 números únicos e ordenados
    
    return sugestao_final

def salvar_chutes_debate(concurso_alvo, chutes, resultado_real_set=None):
    """
    Salva os 4 chutes gerados pelo módulo de Debate (3 AIs + 1 Ponderada)
    usando a função salvar_ou_verificar_chute do módulo principal.
    Evita duplicações automáticas e calcula acertos se resultado_real_set for fornecido.
    """
    saved_count = 0

    for chute in chutes:
        # Extrai e formata os números do jogo
        # jogo_list = chute.get("Jogo")
        jogo_list = chute.get("Jogo") or chute.get("jogo") or chute.get("JOGO")
        if not jogo_list or len(jogo_list) != 6:
            logging.warning(f"⚠️ Jogo inválido em chute: {chute}")
            continue

        jogo_str = ", ".join(map(str, jogo_list))

        # Calcula acertos, se resultados reais foram fornecidos
        acertos = None
        if resultado_real_set is not None:
            acertos = len(set(jogo_list) & set(resultado_real_set))

        # Monta o dicionário de dados compatível com o formato do Excel
        dados = {
            "concurso": concurso_alvo,
            "jogo_str": jogo_str,
            "n1": jogo_list[0],
            "n2": jogo_list[1],
            "n3": jogo_list[2],
            "n4": jogo_list[3],
            "n5": jogo_list[4],
            "n6": jogo_list[5],
            "numero_acertos": acertos,
            "nome_gerador": chute.get("nome_gerador", "AI_Debate"),
            "estatistica_comparada_ao_todo": chute.get("Estatistica", ""),
            "AI_Score_Final": chute.get("AI_Score_Final", None),
            "Origem": chute.get("Origem", "Debate")
        }

        # --- Verificação de duplicatas antes de salvar ---
        if os.path.exists(ARQUIVO_BACKTEST):
            try:
                df_existente = pd.read_excel(ARQUIVO_BACKTEST, sheet_name="DATASET1")
                df_existente = _normalize_backtest_df_columns(df_existente)
            except Exception:
                df_existente = pd.DataFrame()
        else:
            df_existente = pd.DataFrame()


        existe = False
        if not df_existente.empty:
            df_jogo_col = (
                df_existente["n1"].astype(str) + ", " +
                df_existente["n2"].astype(str) + ", " +
                df_existente["n3"].astype(str) + ", " +
                df_existente["n4"].astype(str) + ", " +
                df_existente["n5"].astype(str) + ", " +
                df_existente["n6"].astype(str)
            )

            existe = (
                (df_existente["concurso"] == concurso_alvo) &
                (df_existente["nome_gerador"] == dados["nome_gerador"]) &
                (df_jogo_col == jogo_str)
            ).any()

        if existe:
            logging.info(f"✔️ Chute já existente: concurso {concurso_alvo}, gerador {dados['nome_gerador']}, jogo {jogo_str}. Ignorando.")
            continue

        # --- Salva o chute ---
        df_tmp = pd.DataFrame([dados])
        if salvar_ou_verificar_chute(df_tmp, {"concurso": concurso_alvo}):
            saved_count += 1

    logging.info(f"💾 Total de novos chutes de debate salvos: {saved_count}")
    return saved_count


def salvar_dataframe_em_excel_seguro(df, caminho, sheet_name="DATASET1"):
    """
    Salva DataFrame em Excel de forma segura e tolerante a corrupção.
    Corrigido para compatibilidade com pandas>=2.1 e openpyxl>=3.1.
    """
    from openpyxl import load_workbook
    from pathlib import Path

    caminho = Path(caminho)

    try:
        # 1️⃣ Se não existir, cria do zero
        if not caminho.exists() or caminho.stat().st_size < 1000:
            df.to_excel(caminho, sheet_name=sheet_name, index=False)
            logging.info(f"📄 Novo arquivo Excel criado: {caminho}")
            return True

        # 2️⃣ Tenta abrir o arquivo
        try:
            book = load_workbook(caminho)
        except Exception as e:
            logging.warning(f"⚠️ Arquivo Excel corrompido ({e}), recriando do zero...")
            df.to_excel(caminho, sheet_name=sheet_name, index=False)
            return True

        # 3️⃣ Remove a aba antiga se existir
        if sheet_name in book.sheetnames:
            std = book[sheet_name]
            book.remove(std)

        # 4️⃣ Salva a nova aba corretamente
        with pd.ExcelWriter(caminho, engine='openpyxl', mode='a') as writer:
            # não tente setar writer.book
            writer.sheets = {ws.title: ws for ws in book.worksheets}
            df.to_excel(writer, sheet_name=sheet_name, index=False)
            writer.save()

        logging.info(f"💾 Dados salvos com sucesso na aba '{sheet_name}'.")
        return True

    except PermissionError:
        logging.warning(f"⚠️ Arquivo Excel '{caminho}' está aberto. Feche-o para salvar.")
        return False
    except Exception as e:
        logging.error(f"❌ Erro ao salvar Excel '{caminho}': {e}")
        return False






def gerar_chutes_debate_para_concurso(concurso_alvo, df_limite, resultado_real_set=None, salvar=True):
    """
    Gera as 4 sugestões do módulo de Debate (3 AIs + 1 consenso ponderado).
    Pode salvar no Excel (via salvar_chutes_debate) e retorna os chutes gerados.
    """
    logging.info(f"\n🤝 Gerando sugestões da AI de Debate para concurso {concurso_alvo}...")

    # 1️⃣ Gerar sugestões de cada AI
    sugestao_padrao = obter_sugestao_ai_padrao(df_limite)
    sugestao_contrariana = obter_sugestao_ai_contrariana(df_limite)
    sugestao_caotica = obter_sugestao_ai_caotica(df_limite)

    todas_as_sugestoes = [sugestao_padrao, sugestao_contrariana, sugestao_caotica]

    # 2️⃣ Gerar sugestão ponderada (consenso entre as 3 AIs)
    sugestao_consenso = debater_sugestoes(todas_as_sugestoes)

    # 3️⃣ Montar os 4 chutes
    chutes = [
        {
            "Jogo": sugestao_padrao,
            "nome_gerador": "AI_Padrao",
            "Estatistica": "foco_quente",
            "AI_Score_Final": None,
            "Origem": "Debate_Padrao"
        },
        {
            "Jogo": sugestao_contrariana,
            "nome_gerador": "AI_Contrariana",
            "Estatistica": "foco_frio",
            "AI_Score_Final": None,
            "Origem": "Debate_Contrariana"
        },
        {
            "Jogo": sugestao_caotica,
            "nome_gerador": "AI_Caotica",
            "Estatistica": "aleatorio_puro",
            "AI_Score_Final": None,
            "Origem": "Debate_Caotica"
        },
        {
            "Jogo": sugestao_consenso,
            "nome_gerador": "AI_Ponderacao",
            "Estatistica": "consenso_3_ais",
            "AI_Score_Final": None,
            "Origem": "Debate_Ponderado"
        }
    ]

    # 4️⃣ Salvar os chutes, se solicitado
    if salvar:
        try:
            saved_count = salvar_chutes_debate(concurso_alvo, chutes, resultado_real_set=resultado_real_set)
        except Exception as e:
            logging.error(f"❌ Erro ao salvar chutes de debate: {e}")
            saved_count = 0
        logging.info(f"🔸 Total de linhas de debate salvas para concurso {concurso_alvo}: {saved_count}")

    logging.info(f"✅ Debate concluído para concurso {concurso_alvo}.")
    return chutes


def salvar_em_excel_unico(df_final, caminho, sheet_name="DATASET1"):
    """
    Salva todos os resultados de uma só vez no Excel.
    Cria o arquivo se não existir e cria a aba se necessário.
    """
    from openpyxl import Workbook, load_workbook
    from pathlib import Path

    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)

    try:
        if not caminho.exists():
            wb = Workbook()
            ws = wb.active
            ws.title = sheet_name
            wb.save(caminho)
            logging.info(f"📄 Novo Excel criado: {caminho}")

        with pd.ExcelWriter(caminho, engine='openpyxl', mode='a', if_sheet_exists='replace') as writer:
            df_final.to_excel(writer, sheet_name=sheet_name, index=False)

        logging.info(f"💾 {len(df_final)} linhas salvas em uma única operação no arquivo '{caminho}'.")
        return True

    except Exception as e:
        logging.error(f"❌ Erro ao salvar arquivo Excel único: {e}")
        return False



# ==============================================================================
#                 FUNÇÃO PRINCIPAL DE BACKTEST (GERADOR INTELIGENTE)
# ==============================================================================

def executar_backtest(inicio=2000, fim=None):
    """
    Executa o processo de backtest do Gerador Inteligente + Debate AI,
    acumulando todos os resultados e salvando em uma única operação no Excel.
    """
    logging.info(f"\n" + "=" * 70)
    logging.info(f"⏳ INICIANDO BACKTEST (Gerador Inteligente + Debate AI) do Concurso {inicio}")
    logging.info("=" * 70 + "\n")

    df_full = carregar_dados_processados()
    logging.info(f"DEBUG CHECK — df_full.tail(5):\n{df_full[['Concurso','N1','N2','N3','N4','N5','N6']].tail(5)}")


    # --- Validação da fonte de dados (imprima / logue para checar) ---
    logging.info(f"🗂️ ARQUIVO_DADOS_PROCESSADOS path: {ARQUIVO_DADOS_PROCESSADOS}")
    if os.path.exists(ARQUIVO_DADOS_PROCESSADOS):
        logging.info("✔️ ARQUIVO_DADOS_PROCESSADOS existe no disco.")
    else:
        logging.warning("⚠️ ARQUIVO_DADOS_PROCESSADOS NÃO encontrado no caminho acima.")

    # Mostra o topo/últimos concursos para validação
    if 'Concurso' in df_full.columns:
        logging.info(f"🔎 Número de linhas em df_full: {len(df_full)}")
        logging.info(f"🔢 Últimos 5 concursos (fonte oficial): {df_full['Concurso'].sort_values().tail(5).tolist()}")
        logging.info(f"🏁 Concurso máximo disponível em df_full: {int(df_full['Concurso'].max())}")
    else:
        logging.warning("⚠️ Coluna 'Concurso' AUSENTE em df_full. Verifique o pickle / origem dos dados.")



#     if df_full is None or df_full.empty:
#         logging.warning("⚠️ Dados processados não encontrados ou vazios. Backtest abortado.")
#         return

#     # O backtest só pode rodar para concursos que já têm resultado
#     # concursos_disponiveis = df_full['Concurso'].sort_values().unique()

#     # # Determina o concurso de fim (um antes do último disponível)
#     # # if fim is None:
#     # #     concurso_max = concursos_disponiveis.max()
#     # #     idx_max = df_full.index[df_full['Concurso'] == concurso_max].tolist()[0]
#     # #     fim = concursos_disponiveis[idx_max - 1] if idx_max > 0 else concurso_max
#     # if fim is None:
#     #     concurso_max = int(concursos_disponiveis.max())
#     #     fim = concurso_max + 1  # gera também o próximo concurso (previsão)
#     #     logging.info(f"ℹ️ fim não informado — definido como próximo concurso para previsão: {fim}")

#     # concursos_para_backtest = [c for c in concursos_disponiveis if inicio <= c <= fim]

#         # --- Ajuste do intervalo de concursos para backtest ---
#     if 'Concurso' not in df_full.columns:
#         df_full['Concurso'] = range(1, len(df_full) + 1)
#         logging.warning("⚠️ Coluna 'Concurso' ausente — criada com base no índice sequencial.")

#     concursos_disponiveis = sorted(df_full['Concurso'].unique())
#     total_concursos = len(concursos_disponiveis)

#     # O dataset ignora o 1º concurso (usado como base para cálculos)
#     # Então o backtest começa do 3º em diante.
#     inicio_real = max(inicio or 3, 3)

#     # # Se fim não for informado, gera também o próximo concurso (previsão futura)
#     # if fim is None:
#     #     concurso_max = int(concursos_disponiveis[-1])
#     #     fim_real = concurso_max + 1
#     #     logging.info(f"ℹ️ fim não informado — definido como próximo concurso para previsão: {fim_real}")
#     # else:
#     #     fim_real = fim
#     # Se fim não for informado, gera também o próximo concurso (previsão futura)
#     if fim is None:
#         concurso_max = int(concursos_disponiveis[-1])
#         fim_real = concurso_max + 1
#         logging.info(f"ℹ️ fim não informado — definido como próximo concurso para previsão: {fim_real}")
#     else:
#         fim_real = fim

#     # Ajuste para garantir que o range seja coerente
#     if fim_real <= inicio_real:
#         fim_real = inicio_real + 1

#     # concursos_para_backtest = [
#     #     c for c in concursos_disponiveis if inicio_real <= c <= fim_real
#     # ]
#     # Ajuste para incluir também o concurso de previsão (mesmo que ainda não exista no dataset)
#     concursos_para_backtest = [
#         c for c in concursos_disponiveis if inicio_real <= c <= fim_real
#     ]

#     logging.info(f"📈 Backtest ajustado: iniciando no concurso {inicio_real}, "
#                  f"finalizando no {fim_real} (total detectado: {len(concursos_para_backtest)})")

#     if not concursos_para_backtest:
#         logging.warning(f"⚠️ Não há concursos disponíveis entre {inicio_real} e {fim_real} para backtest.")
#         return

#     logging.info(f"✅ Serão backtestados {len(concursos_para_backtest)} concursos, "
#                  f"de {concursos_para_backtest[0]} a {concursos_para_backtest[-1]}.")

#     # Carrega modelos/scalers uma vez
#     lstm_model, scaler, feature_cols = carregar_modelo_lstm_e_scaler()

#     # 🧩 Acumuladores de resultados
#     df_acumulado_inteligente = []
#     df_acumulado_debate = []

#     # for concurso_alvo in concursos_para_backtest:
#     #     concurso_foco = concurso_alvo + 1
#     #     logging.info(f"\n--- Backtesting Concurso {concurso_alvo} ---")


#  # --- Loop de backtesting com ajuste de defasagem temporal ---
#     for concurso_alvo in concursos_para_backtest:
#         concurso_foco = concurso_alvo + 1  # O dataset já ignora o primeiro concurso
#         logging.info(f"\n--- Backtesting Concurso {concurso_foco} ---")

#         # 1️⃣ Dados limite até o concurso anterior ao foco
#         df_limite = carregar_dados_limite(concurso_alvo)
#         if df_limite is None or df_limite.empty:
#             logging.error(f"❌ Dados insuficientes para backtest no concurso {concurso_foco}.")
#             continue


#         # 1️⃣ Dados limite
#         df_limite = carregar_dados_limite(concurso_alvo)
#         if df_limite is None or df_limite.empty:
#             logging.error(f"❌ Dados insuficientes para backtest no concurso {concurso_alvo}.")
#             continue

#         # 2️⃣ Previsão de soma total
#         if lstm_model is None or scaler is None or feature_cols is None:
#             soma_prevista = None
#             logging.warning("⚠️ Modelo LSTM ou scaler ausentes — previsão de soma desativada neste concurso.")
#         else:
#             soma_prevista = prever_soma_total(df_limite, lstm_model, scaler, feature_cols, TIMESTEP_LSTM)

#         # 3️⃣ Gerar sugestões
#         df_sugestoes = gerar_combinacoes_e_score(df_limite, soma_prevista)

    if df_full is None or df_full.empty:
        logging.warning("⚠️ Dados processados não encontrados ou vazios. Backtest abortado.")
        return

    # --- Ajuste de integridade da coluna 'Concurso' ---
    if 'Concurso' not in df_full.columns:
        df_full['Concurso'] = range(1, len(df_full) + 1)
        logging.warning("⚠️ Coluna 'Concurso' ausente — criada com base no índice sequencial.")

    concursos_disponiveis = sorted(df_full['Concurso'].unique())
    total_concursos = len(concursos_disponiveis)

    # O dataset ignora o 1º concurso (base para cálculos), então começa no 3º
    inicio_real = max(inicio or 3, 3)

    # --- Determina o fim automático ---
    concurso_max = int(concursos_disponiveis[-1])
    fim_real = (fim if fim is not None else concurso_max + 1)  # prevê 1 além do último
    logging.info(f"ℹ️ Fim ajustado automaticamente para previsão até o concurso {fim_real}.")

    # --- Cria o intervalo para backtest ---
    # Inclui todos os concursos reais e o futuro (fim_real), mesmo que não exista no dataset
    concursos_para_backtest = [c for c in concursos_disponiveis if inicio_real <= c <= concurso_max]
    concursos_para_backtest.append(fim_real)

    logging.info(
        f"📈 Backtest ajustado: iniciando no concurso {inicio_real}, "
        f"finalizando no {fim_real} (total detectado: {len(concursos_para_backtest)})"
    )

    if not concursos_para_backtest:
        logging.warning(f"⚠️ Não há concursos disponíveis entre {inicio_real} e {fim_real} para backtest.")
        return

    logging.info(
        f"✅ Serão backtestados {len(concursos_para_backtest)} concursos, "
        f"de {concursos_para_backtest[0]} a {concursos_para_backtest[-1]}."
    )

    # Carrega modelos/scalers uma vez
    lstm_model, scaler, feature_cols = carregar_modelo_lstm_e_scaler()

    # 🧩 Acumuladores
    df_acumulado_inteligente = []
    df_acumulado_debate = []

    # --- Loop principal (com foco temporal correto) ---
    for concurso_alvo in concursos_para_backtest:
        concurso_foco = concurso_alvo + 1 if concurso_alvo <= concurso_max else concurso_alvo
        logging.info(f"\n--- Backtesting Concurso {concurso_foco} ---")

        df_limite = carregar_dados_limite(concurso_alvo)
        if df_limite is None or df_limite.empty:
            logging.error(f"❌ Dados insuficientes para backtest no concurso {concurso_alvo}.")
            continue

        # 2️⃣ Previsão da soma total
        if lstm_model is None or scaler is None or feature_cols is None:
            soma_prevista = None
            logging.warning("⚠️ Modelo LSTM ou scaler ausentes — previsão desativada neste concurso.")
        else:
            soma_prevista = prever_soma_total(df_limite, lstm_model, scaler, feature_cols, TIMESTEP_LSTM)

        # 3️⃣ Gera as sugestões
        df_sugestoes = gerar_combinacoes_e_score(df_limite, soma_prevista)




        # Resultado real
        resultado_real = df_full.loc[df_full['Concurso'] == concurso_alvo]
        if not resultado_real.empty:
            real_nums = frozenset(resultado_real[[f'N{i}' for i in range(1, 7)]].values[0])
            logging.info(f"Resultado Real (Concurso {concurso_alvo}): {sorted(list(real_nums))}")
        else:
            real_nums = None
            logging.warning(f"⚠️ Resultado real para concurso {concurso_alvo} não encontrado.")

        # 4️⃣ Seleciona top 5 sugestões
        df_sugs_top = df_sugestoes.head(5).copy()
        registros_inteligente = []
        for idx, r in df_sugs_top.iterrows():
            try:
                nums = [int(x.strip()) for x in r["Jogo"].split(",")]
                acertos = len(set(nums) & real_nums) if real_nums else None
                est = f"rank_{idx + 1}_de_{len(df_sugestoes)}_acertos_{acertos or 0}_de_6"

                registros_inteligente.append({
                    "concurso": concurso_alvo,
                    "jogo_str": ", ".join(map(str, nums)),
                    "n1": nums[0], "n2": nums[1], "n3": nums[2],
                    "n4": nums[3], "n5": nums[4], "n6": nums[5],
                    "numero_acertos": acertos,
                    "nome_gerador": "Gerador_5_Inteligente",
                    "estatistica_comparada_ao_todo": est,
                    "AI_Score_Final": float(r["AI_Score_Final"]),
                    "Origem": r["Origem"]
                })
            except Exception as e_geral:
                logging.error(f"❌ Erro ao processar sugestão do concurso {concurso_alvo}: {e_geral}")
                continue

        if registros_inteligente:
            df_acumulado_inteligente.append(pd.DataFrame(registros_inteligente))
        logging.info(f"✅ 5 linhas do Gerador Inteligente acumuladas para concurso {concurso_alvo}.")


        # 5️⃣ Debate AI (gera e acumula)
        try:
            chutes_debate = gerar_chutes_debate_para_concurso(
                concurso_alvo, df_limite, resultado_real_set=real_nums, salvar=False
            )

            registros_debate = []  # ← acumula os 4 chutes antes de adicionar

            for chute in chutes_debate:
                jogo = chute.get("Jogo", [])
                if len(jogo) == 6:
                    registros_debate.append({
                        "concurso": concurso_alvo,
                        "jogo_str": ", ".join(map(str, jogo)),
                        "n1": jogo[0], "n2": jogo[1], "n3": jogo[2],
                        "n4": jogo[3], "n5": jogo[4], "n6": jogo[5],
                        "numero_acertos": len(set(jogo) & real_nums) if real_nums else None,
                        "nome_gerador": chute.get("nome_gerador"),
                        "estatistica_comparada_ao_todo": chute.get("Estatistica", ""),
                        "AI_Score_Final": chute.get("AI_Score_Final", None),
                        "Origem": chute.get("Origem", "Debate")
                    })

            if registros_debate:
                df_acumulado_debate.append(pd.DataFrame(registros_debate))  # ← adiciona as 4 linhas juntas

            logging.info(f"✅ {len(registros_debate)} linhas de Debate AI acumuladas para concurso {concurso_alvo}.")

        except Exception as e:
            logging.error(f"❌ Erro ao gerar debate para concurso {concurso_alvo}: {e}")

    # 6️⃣ Finaliza — concatena e salva tudo de uma só vez
    if df_acumulado_inteligente or df_acumulado_debate:
        # df_final = pd.concat(df_acumulado_inteligente + df_acumulado_debate, ignore_index=True)
        # 🔄 Intercala os blocos por concurso (mantém 5 linhas do Gerador + 4 do Debate em sequência)
        df_final = pd.DataFrame()

        for df_g, df_d in zip(df_acumulado_inteligente, df_acumulado_debate):
            df_tmp = pd.concat([df_g, df_d], ignore_index=True)
            df_final = pd.concat([df_final, df_tmp], ignore_index=True)

        # Caso haja diferença de tamanho (ex: faltou um dos dois), concatena o restante
        if len(df_acumulado_inteligente) > len(df_acumulado_debate):
            df_restante = pd.concat(df_acumulado_inteligente[len(df_acumulado_debate):], ignore_index=True)
            df_final = pd.concat([df_final, df_restante], ignore_index=True)
        elif len(df_acumulado_debate) > len(df_acumulado_inteligente):
            df_restante = pd.concat(df_acumulado_debate[len(df_acumulado_inteligente):], ignore_index=True)
            df_final = pd.concat([df_final, df_restante], ignore_index=True)


        salvar_em_excel_unico(df_final, ARQUIVO_BACKTEST, sheet_name="DATASET1")
    else:
        logging.warning("⚠️ Nenhum dado acumulado para salvar.")

    logging.info("\n" + "=" * 70)
    logging.info("✅ BACKTEST COMPLETO — todos os resultados salvos em uma única operação.")
    logging.info("=" * 70 + "\n")

# ==============================================================================
#                             EXECUÇÃO PRINCIPAL
# ==============================================================================

if __name__ == "__main__":
    # Inicia o Backtest conforme a regra solicitada
    # Para rodar uma simulação de jogo simples, comente a linha abaixo e descomente a 'main_geracao_simples'.
    executar_backtest(inicio=2000)
