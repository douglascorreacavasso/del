# Machine_Learning_modelo_padrao.py

import pandas as pd
import numpy as np
import os
import logging
import random

# Configurações de logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")

# Paths
ARQUIVO_DADOS_PROCESSADOS = os.path.join("dados_processados", "dados_final.pkl")
PASTA_SUGESTOES = "sugestoes_ais"
ARQUIVO_SUGESTAO_PADRAO = os.path.join(PASTA_SUGESTOES, "sugestao_ai_padrao.txt")

# Garante que a pasta de sugestões exista
os.makedirs(PASTA_SUGESTOES, exist_ok=True)

def carregar_dados():
    """Carrega os dados pré-processados."""
    if not os.path.exists(ARQUIVO_DADOS_PROCESSADOS):
        logging.error(f"❌ Arquivo de dados processados não encontrado: {ARQUIVO_DADOS_PROCESSADOS}")
        return None
    df = pd.read_pickle(ARQUIVO_DADOS_PROCESSADOS)
    logging.info(f"✔️ Dados processados carregados para AI Padrão: {df.shape[0]} linhas, {df.shape[1]} colunas.")
    return df

def analisar_frequencia_dezenas(df):
    """
    Analisa a frequência de cada dezena nos resultados históricos.
    Retorna um dicionário com as dezenas e suas contagens.
    """
    logging.info("📊 Analisando frequência das dezenas...")
    dezenas_sorteadas = []
    for i in range(1, 7): # N1 a N6
        dezenas_sorteadas.extend(df[f'N{i}'].tolist())
    
    frequencias = pd.Series(dezenas_sorteadas).value_counts().sort_index()
    logging.info("✅ Análise de frequência concluída.")
    return frequencias

def gerar_sugestao_padrao(frequencias):
    """
    Gera uma sugestão de 6 dezenas com base na frequência.
    Esta é uma abordagem inicial: seleciona as 6 dezenas mais frequentes.
    Pode ser refinada para incluir outras lógicas (ex: dezenas quentes/frias, atrasos).
    """
    logging.info("✨ Gerando sugestão da AI Padrão...")
    
    # Seleciona as dezenas mais frequentes
    # Pega as 10 dezenas mais frequentes para ter uma base maior
    top_dezenas = frequencias.nlargest(10).index.tolist()
    
    # Se tivermos menos de 6 dezenas no top_dezenas (improvável, mas para segurança)
    if len(top_dezenas) < 6:
        logging.warning("⚠️ Não há dezenas suficientes no top 10. Selecionando aleatoriamente.")
        sugestao = random.sample(range(1, 61), 6)
    else:
        # Seleciona 6 dezenas aleatoriamente das top 10 para introduzir alguma variação
        sugestao = random.sample(top_dezenas, 6)
    
    sugestao = sorted(sugestao)
    logging.info(f"✅ Sugestão da AI Padrão gerada: {sugestao}")
    return sugestao

def salvar_sugestao(sugestao, arquivo_saida):
    """Salva a sugestão em um arquivo de texto."""
    try:
        with open(arquivo_saida, 'w') as f:
            f.write(','.join(map(str, sugestao)))
        logging.info(f"💾 Sugestão da AI Padrão salva em: {arquivo_saida}")
        return True
    except Exception as e:
        logging.error(f"❌ Erro ao salvar a sugestão da AI Padrão: {e}")
        return False

def main():
    logging.info("\n" + "="*50 + "\n🧠 Etapa: AI Padrão (Modelo Estatístico Tradicional)\n" + "="*50 + "\n")

    df = carregar_dados()
    if df is None:
        logging.error("❌ Não foi possível carregar os dados para a AI Padrão. Encerrando.")
        return

    frequencias = analisar_frequencia_dezenas(df)
    sugestao = gerar_sugestao_padrao(frequencias)
    
    if salvar_sugestao(sugestao, ARQUIVO_SUGESTAO_PADRAO):
        logging.info("✅ Etapa da AI Padrão concluída com sucesso.")
    else:
        logging.error("❌ Etapa da AI Padrão falhou ao salvar a sugestão.")

if __name__ == "__main__":
    main()
