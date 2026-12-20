# Machine_Learning_avaliar_temporal.py



import pandas as pd

import numpy as np

import os

import logging

import matplotlib.pyplot as plt

import seaborn as sns

from sklearn.metrics import mean_squared_error, mean_absolute_error, accuracy_score



# Configurações de logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")



# Paths

ARQUIVO_DADOS_PROCESSADOS = os.path.join("dados_processados", "dados_final.pkl")

PASTA_RELATORIOS = "relatorios_analise"

os.makedirs(PASTA_RELATORIOS, exist_ok=True)





def carregar_dados():

   """

   Carrega os dados pré-processados que contêm as features e possivelmente os resultados

   originais ou simulados para comparação.

   """

   if not os.path.exists(ARQUIVO_DADOS_PROCESSADOS):

      logging.error(f"❌ Arquivo de dados processados não encontrado: {ARQUIVO_DADOS_PROCESSADOS}")

      return None

   df = pd.read_pickle(ARQUIVO_DADOS_PROCESSADOS)

   logging.info(f"✔️ Dados processados carregados: {df.shape[0]} linhas, {df.shape[1]} colunas.")

   return df





def carregar_hipoteses_avaliadas():

   """

   Carrega o arquivo de avaliação de hipóteses da Etapa 6, que contém os jogos gerados

   e seu maior número de acertos históricos.

   """

   arquivo_avaliacao = os.path.join("hipoteses", "avaliacao_hipoteses.xlsx")

   if not os.path.exists(arquivo_avaliacao):

      logging.error(f"❌ Arquivo de avaliação de hipóteses não encontrado: {arquivo_avaliacao}")

      logging.error("Certifique-se de que a Etapa 6 (avaliar_hipoteses.py) foi executada.")

      return None

   df_avaliado = pd.read_excel(arquivo_avaliacao)

   logging.info(f"✔️ Hipóteses avaliadas carregadas: {df_avaliado.shape[0]} linhas.")

  

   # Garantir que a coluna 'Jogo' seja tratada como lista de inteiros, se for string

   if df_avaliado['Jogo'].apply(lambda x: isinstance(x, str)).any():

      df_avaliado['Jogo'] = df_avaliado['Jogo'].apply(lambda s: [int(x.strip()) for x in s.split(",")] if isinstance(s, str) else s)



   return df_avaliado





def calcular_acuracia_por_concurso(df_historico, df_avaliado, num_jogos_previsao=10):

   """

   Calcula uma "acurácia" ou "qualidade" da previsão concurso a concurso.

   Isso é uma simplificação, pois um modelo de ML gera pontuações/probabilidades, não um jogo único.

   Para esta métrica, vamos considerar se os "melhores jogos" hipotéticos

   teriam se saído bem em concursos reais ao longo do tempo.

   """

   logging.info("📈 Calculando métricas de acurácia por concurso...")



   # Assumimos que 'df_historico' é o DataFrame de 'dados_final.pkl'

   # e que ele contém 'Concurso' e 'Resultado' (os números sorteados).

   if 'Concurso' not in df_historico.columns or 'Resultado' not in df_historico.columns:

      logging.error("❌ 'Concurso' ou 'Resultado' não encontrados no histórico. Impossível calcular acurácia temporal.")

      return None



   # Certificar que 'Resultado' é uma lista de inteiros

   df_historico['Resultado'] = df_historico['Resultado'].apply(lambda x: [int(n) for n in x] if isinstance(x, (list, np.ndarray)) else []).apply(set)

  

   # Ordenar o histórico por concurso

   df_historico = df_historico.sort_values(by='Concurso').reset_index(drop=True)



   # Para cada concurso no histórico, vamos simular a "previsão"

   # A forma como a acurácia é calculada aqui é mais complexa e depende

   # de como as hipóteses geradas se relacionam com os concursos individuais.

   # A avaliação da Etapa 6 já nos dá o "Maior_Acertos" para cada jogo hipotético

   # sobre *todo* o histórico.

   # Para uma acurácia temporal "linha a linha", precisaríamos:

   # 1. Ter previsões específicas para CADA concurso (modelo LSTM do aprendizado_sequencial.py).

   # 2. Comparar essas previsões com o resultado real do concurso subsequente.



   # Como as hipóteses atuais são "gerais", vamos focar em métricas que podemos derivar:

   # Por exemplo, a média de "Maior_Acertos" para os jogos gerados

   # ou a frequência de jogos com X acertos.



   # Vamos criar uma métrica temporal baseada na pontuação das hipóteses ao longo do tempo.

   # Isso requer que as hipóteses sejam geradas com um "timestamp" ou "concurso de referência".

   # Como as hipóteses da etapa 5 e 6 não possuem uma ligação temporal direta com um concurso específico,

   # uma métrica de "erro de predição linha a linha" é difícil com o setup atual.



   # Proposta de métrica para este módulo:

   # Média de acertos dos TOP N jogos gerados, se aplicado a concursos recentes.

   # Isso é um indicador do "potencial" das hipóteses.



   if df_avaliado is None or df_avaliado.empty:

      logging.warning("⚠️ DataFrame de hipóteses avaliadas vazio. Não é possível calcular acurácia.")

      return None

  

   # Considerar os top N jogos hipotéticos com maior score

   df_top_hipoteses = df_avaliado.sort_values(by='Score', ascending=False).head(num_jogos_previsao)

  

   acertos_por_concurso = []

   # Itera sobre os últimos N concursos no histórico para simular uma avaliação contínua

   # Considerar apenas os 100 últimos concursos para visualização, por exemplo

   num_recent_contests = min(len(df_historico), 100)

   for i in range(len(df_historico) - num_recent_contests, len(df_historico)):

      concurso_atual = df_historico.iloc[i]['Concurso']

      resultado_atual = df_historico.iloc[i]['Resultado'] # Já é um set aqui

     

      max_acertos_neste_concurso = 0

      for _, hip_row in df_top_hipoteses.iterrows():

         jogo_hip = set(hip_row['Jogo'])

         acertos = len(jogo_hip.intersection(resultado_atual))

         if acertos > max_acertos_neste_concurso:

            max_acertos_neste_concurso = acertos

     

      acertos_por_concurso.append({

         'Concurso': concurso_atual,

         'Maior_Acertos_Top_Hipoteses': max_acertos_neste_concurso

      })

  

   df_acuracia_temporal = pd.DataFrame(acertos_por_concurso)



   # Visualização da evolução da métrica

   if not df_acuracia_temporal.empty:

      plt.figure(figsize=(12, 6))

      sns.lineplot(data=df_acuracia_temporal, x='Concurso', y='Maior_Acertos_Top_Hipoteses', marker='o')

      plt.title(f"Evolução do Maior Número de Acertos (Top {num_jogos_previsao} Hipóteses) nos Últimos Concursos")

      plt.xlabel("Número do Concurso")

      plt.ylabel("Maior Número de Acertos")

      plt.grid(True)

      caminho_grafico = os.path.join(PASTA_RELATORIOS, "acuracia_temporal_hipoteses.png")

      plt.savefig(caminho_grafico)

      plt.close()

      logging.info(f"📈 Gráfico de acurácia temporal salvo: {caminho_grafico}")

  

   return df_acuracia_temporal





def main():

   logging.info("\n" + "="*70)

   logging.info("📉 Etapa V2.4: Métricas Temporais Avançadas")

   logging.info("="*70 + "\n")



   df_historico = carregar_dados()

   if df_historico is None or df_historico.empty:

      return



   df_avaliado = carregar_hipoteses_avaliadas()

   if df_avaliado is None or df_avaliado.empty:

      return



   # Calcule e visualize a "acurácia" temporal das hipóteses

   df_acuracia = calcular_acuracia_por_concurso(df_historico, df_avaliado)

   if df_acuracia is not None and not df_acuracia.empty:

      logging.info("\nResumo da Acurácia Temporal (últimos concursos):")

      logging.info(df_acuracia.tail().to_string()) # Exibe os últimos resultados



   logging.info("✅ Etapa V2.4: Métricas Temporais Avançadas concluída!")





if __name__ == "__main__":

   main()