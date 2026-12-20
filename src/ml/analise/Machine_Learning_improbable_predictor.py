# Machine_Learning_improbable_predictor.py

import pandas as pd
import numpy as np
import os
import logging
from collections import defaultdict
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
        # Garantir que as colunas de números (N1 a N6) são numéricas
        for i in range(1, 7):
            col_name = f'N{i}'
            if col_name in df.columns:
                df[col_name] = pd.to_numeric(df[col_name], errors='coerce')
        df.dropna(subset=[f'N{i}' for i in range(1, 7)], inplace=True)
        df[[f'N{i}' for i in range(1, 7)]] = df[[f'N{i}' for i in range(1, 7)]].astype(int)
        
        # Garantir que 'Concurso' seja o índice e esteja ordenado para análises temporais
        if 'Concurso' in df.columns:
            df = df.sort_values(by='Concurso').reset_index(drop=True)
        return df
    except Exception as e:
        logging.error(f"❌ Erro ao carregar ou processar dados: {e}")
        return None

def analisar_frequencia_e_atraso(df):
    """
    Calcula a frequência e o atraso de cada dezena (1 a 60).
    Retorna dois dicionários: frequencias e atrasos.
    """
    logging.info("📊 Analisando frequência e atraso das dezenas...")
    
    # Coletar todos os números sorteados
    all_numbers = []
    for i in range(1, 7):
        all_numbers.extend(df[f'N{i}'].tolist())
    
    # Frequência
    frequencias = pd.Series(all_numbers).value_counts().sort_index()
    # Preencher com 0 para números que nunca saíram
    all_possible_numbers = pd.Series(range(1, 61))
    frequencias = frequencias.reindex(all_possible_numbers, fill_value=0)
    
    # Atraso
    atrasos = {}
    for num in range(1, 61):
        # Encontra os índices (concursos) onde o número apareceu
        concursos_com_num = df.index[df[[f'N{i}' for i in range(1, 7)]].isin([num]).any(axis=1)].tolist()
        if concursos_com_num:
            # O atraso é a diferença entre o último concurso e o concurso atual (len(df) - 1)
            # ou o número de concursos desde a última aparição
            atrasos[num] = (len(df) - 1) - max(concursos_com_num)
        else:
            atrasos[num] = len(df) # Se nunca apareceu, o atraso é o total de concursos

    logging.info("✅ Análise de frequência e atraso concluída.")
    return frequencias, atrasos

def gerar_jogo_improvavel(frequencias, atrasos, num_dezenas=6):
    """
    Gera um jogo com base em dezenas "improváveis" (baixa frequência e/ou alto atraso).
    Prioriza dezenas com menor frequência e maior atraso.
    """
    logging.info(f"🎲 Gerando jogo improvável com {num_dezenas} dezenas...")

    # Combine frequência e atraso para criar um "score de improbabilidade"
    # Quanto menor a frequência e maior o atraso, maior a improbabilidade.
    # Normalizamos para evitar que uma métrica domine a outra se as escalas forem muito diferentes.
    
    # Inverter frequências (menor frequência = maior score)
    min_freq = frequencias.min()
    max_freq = frequencias.max()
    if (max_freq - min_freq) == 0: # Evitar divisão por zero se todas as frequências forem iguais
        normalized_freq_inverted = pd.Series(0.5, index=frequencias.index)
    else:
        normalized_freq_inverted = 1 - (frequencias - min_freq) / (max_freq - min_freq)

    # Normalizar atrasos (maior atraso = maior score)
    atrasos_series = pd.Series(atrasos)
    min_atraso = atrasos_series.min()
    max_atraso = atrasos_series.max()
    if (max_atraso - min_atraso) == 0: # Evitar divisão por zero se todos os atrasos forem iguais
        normalized_atraso = pd.Series(0.5, index=atrasos_series.index)
    else:
        normalized_atraso = (atrasos_series - min_atraso) / (max_atraso - min_atraso)

    # Combine os scores (pode ser uma soma simples ou ponderada)
    improbability_score = normalized_freq_inverted + normalized_atraso
    
    # Ordene as dezenas pelo score de improbabilidade (maior score = mais improvável)
    sorted_improbable_numbers = improbability_score.sort_values(ascending=False).index.tolist()

    # Selecionar as dezenas. Podemos pegar as mais improváveis, mas com alguma aleatoriedade
    # para evitar que o jogo seja sempre o mesmo.
    
    # Estratégia: Pegar as N mais improváveis e sortear entre elas, ou adicionar um pouco de aleatoriedade
    # para não ser puramente determinístico.
    
    # Opção 1: Selecionar diretamente as N mais improváveis
    # jogo_sugerido = sorted_improbable_numbers[:num_dezenas]

    # Opção 2: Ponderar a seleção com base no score (mais chance para os mais improváveis)
    # Criar pesos baseados no score, para usar em random.choices
    weights = improbability_score[sorted_improbable_numbers].values
    # Normalizar pesos para que a soma seja 1 (necessário para random.choices)
    weights_normalized = weights / weights.sum()

    jogo_sugerido = []
    while len(jogo_sugerido) < num_dezenas:
        chosen_number = random.choices(sorted_improbable_numbers, weights=weights_normalized, k=1)[0]
        if chosen_number not in jogo_sugerido:
            jogo_sugerido.append(chosen_number)
    
    jogo_sugerido.sort() # Ordenar para melhor visualização
    logging.info(f"✅ Jogo improvável sugerido: {jogo_sugerido}")
    return jogo_sugerido

def main():
    logging.info("\n" + "="*50 + "\n🔮 Etapa: AI Contrariana (Previsor de Improbabilidades)\n" + "="*50 + "\n")

    df = carregar_dados()
    if df is None or df.empty:
        logging.error("❌ Não foi possível carregar os dados ou o DataFrame está vazio. Encerrando a AI Contrariana.")
        return

    frequencias, atrasos = analisar_frequencia_e_atraso(df)
    
    # Exibir algumas dezenas com menor frequência e maior atraso para contexto
    logging.info("\nDezenas com menor frequência:")
    logging.info(frequencias.nsmallest(10).to_string())

    logging.info("\nDezenas com maior atraso:")
    # Ordenar o dicionário de atrasos para exibir os maiores
    sorted_atrasos = sorted(atrasos.items(), key=lambda item: item[1], reverse=True)
    for num, atraso in sorted_atrasos[:10]:
        logging.info(f"Dezena {num:02d}: Atraso de {atraso} concursos")

    jogo_improvavel = gerar_jogo_improvavel(frequencias, atrasos)
    logging.info(f"\n✨ Sugestão da AI Contrariana: {jogo_improvavel}")

    logging.info("\n✅ Etapa da AI Contrariana (Previsor de Improbabilidades) concluída.")

if __name__ == "__main__":
    main()
