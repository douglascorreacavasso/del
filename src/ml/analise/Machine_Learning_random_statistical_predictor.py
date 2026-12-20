# Machine_Learning_random_statistical_predictor.py

import pandas as pd
import numpy as np
import os
import logging
import random

# Configurações de logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")

# Paths
ARQUIVO_DADOS_PROCESSADOS = os.path.join("dados_processados", "dados_final.pkl")

def carregar_dados():
    """Carrega os dados pré-processados."""
    if not os.path.exists(ARQUIVO_DADOS_PROCESSADOS):
        logging.error(f"❌ Arquivo de dados processados não encontrado: {ARQUIVO_DADOS_PROCESSADOS}")
        return None
    try:
        df = pd.read_pickle(ARQUIVO_DADOS_PROCESSADOS)
        logging.info(f"✔️ Dados processados carregados: {df.shape[0]} linhas, {df.shape[1]} colunas.")
        
        # Lista de colunas de dezenas
        num_cols = [f'N{i}' for i in range(1, 7)]

        # Garantir que as colunas de números (N1 a N6) são numéricas e inteiras
        for col_name in num_cols:
            if col_name in df.columns:
                # Tenta converter para numérico, coercing erros para NaN
                df[col_name] = pd.to_numeric(df[col_name], errors='coerce')
            else:
                logging.warning(f"⚠️ Coluna '{col_name}' não encontrada no DataFrame.")
                return None # Ou criar a coluna com NaNs, dependendo da necessidade

        # Remover linhas onde qualquer uma das colunas de dezenas é NaN
        df.dropna(subset=num_cols, inplace=True)
        
        # Converter para int após remover NaNs
        for col_name in num_cols:
            df[col_name] = df[col_name].astype(int)

        logging.debug(f"Debug: Dtypes das colunas N1-N6 após conversão:\n{df[num_cols].dtypes.to_string()}")
        logging.debug(f"Debug: Primeiras 5 linhas das colunas N1-N6 após conversão:\n{df[num_cols].head().to_string()}")

        # Garantir que 'Concurso' seja o índice e esteja ordenado para análises temporais
        if 'Concurso' in df.columns:
            df = df.sort_values(by='Concurso').reset_index(drop=True)
        return df
    except Exception as e:
        logging.error(f"❌ Erro ao carregar ou processar dados: {e}")
        return None

def calcular_estatisticas_historicas(df):
    """
    Calcula estatísticas históricas para guiar a geração de jogos aleatórios controlados.
    Retorna os ranges (min/max) para Soma_Total, Qtd_Pares, Qtd_Impares e Amplitude_Dezenas.
    """
    logging.info("📈 Calculando estatísticas históricas para controle de aleatoriedade...")
    
    num_cols = [f'N{i}' for i in range(1, 7)]

    # Verificação e criação das colunas se não existirem (para robustez)
    if 'Soma_Total' not in df.columns:
        df['Soma_Total'] = df[num_cols].sum(axis=1)
    
    if 'Qtd_Pares' not in df.columns:
        df['Qtd_Pares'] = df[num_cols].apply(lambda row: sum(1 for x in row if x % 2 == 0), axis=1)
    
    if 'Qtd_Impares' not in df.columns:
        df['Qtd_Impares'] = df[num_cols].apply(lambda row: sum(1 for x in row if x % 2 != 0), axis=1)

    if 'Amplitude_Dezenas' not in df.columns or (df['Amplitude_Dezenas'] == 0).all():
        # Recalcular se a coluna não existir ou se estiver toda zerada
        df['Amplitude_Dezenas'] = df[num_cols].apply(
            lambda row: np.ptp(row.values), axis=1
        )
        logging.debug(f"Debug: Amplitude_Dezenas head após cálculo:\n{df['Amplitude_Dezenas'].head().to_string()}")
        logging.debug(f"Debug: Amplitude_Dezenas unique values após cálculo:\n{df['Amplitude_Dezenas'].unique()}")
        logging.debug(f"Debug: Amplitude_Dezenas describe após cálculo:\n{df['Amplitude_Dezenas'].describe().to_string()}")
        
        if (df['Amplitude_Dezenas'] == 0).all():
            logging.error("❌ Todas as amplitudes calculadas ainda são zero. Isso indica um problema grave nos dados de N1 a N6 ou no cálculo.")
            logging.error(f"Amostra de N1-N6 que causou o problema:\n{df[num_cols].head().to_string()}")
            # Se ainda for zero, pode ser que os números em N1-N6 sejam todos iguais em cada linha, o que não deveria acontecer na Mega Sena.
            # Isso sugere um problema na origem dos dados (dados_final.pkl).
            raise ValueError("Amplitude de dezenas inválida (todos os valores são zero). Verifique os dados de entrada.")


    stats = {
        'soma_total': {'min': df['Soma_Total'].min(), 'max': df['Soma_Total'].max()},
        'qtd_pares': {'min': df['Qtd_Pares'].min(), 'max': df['Qtd_Pares'].max()},
        'qtd_impares': {'min': df['Qtd_Impares'].min(), 'max': df['Qtd_Impares'].max()},
        'amplitude_dezenas': {'min': df['Amplitude_Dezenas'].min(), 'max': df['Amplitude_Dezenas'].max()},
    }
    
    logging.info("✅ Estatísticas históricas calculadas.")
    logging.info(f"Ranges Históricos: {stats}")
    return stats

def validar_jogo(jogo, stats):
    """
    Valida um jogo gerado aleatoriamente contra as estatísticas históricas.
    Retorna True se o jogo for válido, False caso contrário.
    """
    soma = sum(jogo)
    qtd_pares = sum(1 for x in jogo if x % 2 == 0)
    qtd_impares = sum(1 for x in jogo if x % 2 != 0)
    amplitude = max(jogo) - min(jogo)

    is_valid = (
        stats['soma_total']['min'] <= soma <= stats['soma_total']['max'] and
        stats['qtd_pares']['min'] <= qtd_pares <= stats['qtd_pares']['max'] and
        stats['qtd_impares']['min'] <= qtd_impares <= stats['qtd_impares']['max'] and
        stats['amplitude_dezenas']['min'] <= amplitude <= stats['amplitude_dezenas']['max']
    )
    return is_valid

def gerar_jogo_aleatorio_controlado(stats, num_dezenas=6, max_attempts=1000):
    """
    Gera um jogo aleatório de 6 dezenas, mas que respeita os ranges estatísticos históricos.
    Tenta gerar até max_attempts vezes para encontrar um jogo válido.
    """
    logging.info(f"🎲 Gerando jogo aleatório controlado com {num_dezenas} dezenas...")
    
    for attempt in range(max_attempts):
        jogo = sorted(random.sample(range(1, 61), num_dezenas))
        if validar_jogo(jogo, stats):
            logging.info(f"✅ Jogo aleatório controlado sugerido (tentativa {attempt + 1}): {jogo}")
            return jogo
    
    logging.warning(f"⚠️ Não foi possível gerar um jogo aleatório válido após {max_attempts} tentativas. Retornando um jogo aleatório puro.")
    return sorted(random.sample(range(1, 61), num_dezenas)) # Fallback para um jogo puramente aleatório

def main():
    logging.info("\n" + "="*50 + "\n🌀 Etapa: AI Caótica (Previsor Aleatório Controlado)\n" + "="*50 + "\n")

    df = carregar_dados()
    if df is None or df.empty:
        logging.error("❌ Não foi possível carregar os dados ou o DataFrame está vazio. Encerrando a AI Caótica.")
        return

    try:
        stats = calcular_estatisticas_historicas(df)
    except ValueError as e:
        logging.critical(f"🛑 Erro crítico ao calcular estatísticas históricas: {e}. Verifique a integridade dos dados em 'dados_final.pkl'.")
        return
    
    jogo_aleatorio_controlado = gerar_jogo_aleatorio_controlado(stats)
    logging.info(f"\n✨ Sugestão da AI Caótica: {jogo_aleatorio_controlado}")

    logging.info("\n✅ Etapa da AI Caótica (Previsor Aleatório Controlado) concluída.")

if __name__ == "__main__":
    main()
