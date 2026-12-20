# # # Machine_Learning_debate_ai.py

# # import logging
# # import random
# # from collections import Counter

# # # Configurações de logging
# # logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")

# # def obter_sugestao_ai_padrao():
# #     """
# #     Função placeholder para obter a sugestão da AI Padrão.
# #     Em uma implementação real, isso leria de um arquivo ou chamaria o módulo.
# #     """
# #     logging.info("🧠 Obtendo sugestão da AI Padrão (simulada)...")
# #     # Exemplo de sugestão da AI Padrão
# #     return sorted(random.sample(range(1, 61), 6))

# # def obter_sugestao_ai_contrariana():
# #     """
# #     Função placeholder para obter a sugestão da AI Contrariana.
# #     Em uma implementação real, isso leria de um arquivo ou chamaria o módulo.
# #     """
# #     logging.info("🔄 Obtendo sugestão da AI Contrariana (simulada)...")
# #     # Exemplo de sugestão da AI Contrariana
# #     return sorted(random.sample(range(1, 61), 6))

# # def obter_sugestao_ai_caotica():
# #     """
# #     Função placeholder para obter a sugestão da AI Caótica.
# #     Em uma implementação real, isso leria de um arquivo ou chamaria o módulo.
# #     """
# #     logging.info("🌀 Obtendo sugestão da AI Caótica (simulada)...")
# #     # Exemplo de sugestão da AI Caótica
# #     # Para simular o comportamento da AI Caótica que você executou,
# #     # podemos usar um conjunto de números aleatórios.
# #     return sorted(random.sample(range(1, 61), 6))

# # def debater_sugestoes(sugestoes_ais):
# #     """
# #     Debate as sugestões das diferentes AIs para chegar a um consenso.
    
# #     Args:
# #         sugestoes_ais (list of list): Uma lista de listas, onde cada sublista
# #                                       é a sugestão de 6 números de uma AI.
    
# #     Returns:
# #         list: Uma lista final de 6 números sugeridos.
# #     """
# #     logging.info("🤝 Iniciando o debate entre as AIs...")
    
# #     todos_numeros = []
# #     for sugestao in sugestoes_ais:
# #         todos_numeros.extend(sugestao)
    
# #     # Conta a frequência de cada número
# #     contagem_numeros = Counter(todos_numeros)
# #     logging.debug(f"Debug: Contagem de números: {contagem_numeros}")

# #     # Ordena os números pela frequência (decrescente) e depois pelo valor do número (crescente)
# #     numeros_ordenados = sorted(contagem_numeros.items(), key=lambda item: (-item[1], item[0]))
# #     logging.debug(f"Debug: Números ordenados por frequência: {numeros_ordenados}")

# #     sugestao_final = []
# #     numeros_ja_selecionados = set()

# #     for numero, _ in numeros_ordenados:
# #         if len(sugestao_final) < 6 and numero not in numeros_ja_selecionados:
# #             sugestao_final.append(numero)
# #             numeros_ja_selecionados.add(numero)
# #         if len(sugestao_final) == 6:
# #             break
    
# #     # Se ainda não tivermos 6 números (pode acontecer se houver poucos números comuns),
# #     # preenchemos com números aleatórios não repetidos.
# #     if len(sugestao_final) < 6:
# #         logging.warning("⚠️ Não foi possível formar 6 números com base no consenso. Preenchendo com aleatórios.")
# #         numeros_disponiveis = set(range(1, 61)) - numeros_ja_selecionados
# #         numeros_para_completar = random.sample(list(numeros_disponiveis), 6 - len(sugestao_final))
# #         sugestao_final.extend(numeros_para_completar)

# #     sugestao_final = sorted(list(set(sugestao_final))) # Garante 6 números únicos e ordenados
    
# #     logging.info("✅ Debate concluído.")
# #     return sugestao_final

# # def main():
# #     logging.info("\n" + "="*50 + "\n⚖️ Etapa: AI de Debate (Consenso entre AIs)\n" + "="*50 + "\n")

# #     # 1. Obter sugestões de cada AI (simuladas por enquanto)
# #     sugestao_padrao = obter_sugestao_ai_padrao()
# #     logging.info(f"Sugestão AI Padrão: {sugestao_padrao}")

# #     sugestao_contrariana = obter_sugestao_ai_contrariana()
# #     logging.info(f"Sugestão AI Contrariana: {sugestao_contrariana}")

# #     sugestao_caotica = obter_sugestao_ai_caotica()
# #     logging.info(f"Sugestão AI Caótica: {sugestao_caotica}")

# #     # Coleta todas as sugestões para o debate
# #     todas_as_sugestoes = [sugestao_padrao, sugestao_contrariana, sugestao_caotica]

# #     # 2. Realizar o debate
# #     sugestao_final_do_debate = debater_sugestoes(todas_as_sugestoes)
    
# #     logging.info(f"\n✨ Sugestão Final da AI de Debate: {sugestao_final_do_debate}")

# #     logging.info("\n✅ Etapa da AI de Debate (Consenso entre AIs) concluída.")

# # if __name__ == "__main__":
# #     main()
# # Machine_Learning_debate_ai_BACKTEST.py
# # Versão completa e compatível com BACKTEST conforme solicitado.
# # Mantém a funcionalidade original (3 AIs simuladas + debate) e a melhora para aceitar
# # dados limitados (dados_limite) por concurso, além de salvar as 4 linhas geradas no mesmo Excel
# # CHUTES_MEGA_SENA.xlsx (pasta Machine_Learning_2/dados_sena, aba DATASET1).
# #
# # Uso em conjunto com Machine_Learning_gerador_inteligente_jogos_BACKTEST.py:
# # - Após gerar as 5 linhas do gerador, chame gerar_chutes_debate_para_concurso(concurso_alvo, dados_limite, resultado_real_set)
# # - Este módulo vai gerar as 4 linhas (AI_Padrao, AI_Contrariana, AI_Caotica, AI_Ponderacao)
# #   e salvar no mesmo arquivo/aba, evitando duplicatas.

# import os
# import logging
# import random
# from collections import Counter
# from typing import List, Dict, Optional, Set, Any
# import pandas as pd
# import numpy as np

# # --- Configuração de logging ---
# logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")

# # --- Caminho do Excel de backtest (mesmo que o módulo gerador usa) ---
# BACKTEST_DIR = os.path.join("Machine_Learning_2", "dados_sena")
# os.makedirs(BACKTEST_DIR, exist_ok=True)
# ARQUIVO_BACKTEST = os.path.join(BACKTEST_DIR, "CHUTES_MEGA_SENA.xlsx")
# ABA_DATASET = "DATASET1"

# def _criar_df_inicial_backtest() -> pd.DataFrame:
#     cols = ["concurso", "n1","n2","n3","n4","n5","n6","numero_acertos","nome_gerador","estatistica_comparada_ao_todo","AI_Score_Final","Origem"]
#     return pd.DataFrame(columns=cols)

# # -------------------- Funções de geração de sugestões --------------------
# def _extrair_numeros_de_df(df: pd.DataFrame) -> List[int]:
#     """
#     Retorna uma lista com todos os números sorteados presentes em df,
#     procurando pela coluna 'Resultado' (lista) ou colunas n1..n6.
#     """
#     nums = []
#     if df is None or df.empty:
#         return nums
#     if 'Resultado' in df.columns:
#         for v in df['Resultado']:
#             if isinstance(v, (list, tuple, set)):
#                 nums.extend(list(v))
#     # também pega colunas n1..n6 se existirem
#     for c in ['n1','n2','n3','n4','n5','n6']:
#         if c in df.columns:
#             nums.extend(df[c].dropna().astype(int).tolist())
#     return nums

# def obter_sugestao_ai_padrao(dados_limite: Optional[pd.DataFrame]=None) -> List[int]:
#     """
#     Gera sugestão da AI Padrão.
#     - Se dados_limite fornecido: utiliza frequência de números para escolher os 6 mais prováveis,
#       com alguma aleatoriedade ponderada pela frequência (mantendo comportamento 'inteligente').
#     - Se dados_limite for None ou vazio: comportamento de fallback (aleatório) preservando o original.
#     """
#     logging.info("🧠 Gerando sugestão AI Padrão...")

#     if dados_limite is None or dados_limite.empty:
#         # Comportamento original simplificado: amostra aleatória ordenada
#         suggestion = sorted(random.sample(range(1, 61), 6))
#         logging.info(f"🔸 (Fallback aleatório) Sugestão AI Padrão: {suggestion}")
#         return suggestion

#     # Extrai números históricos e calcula frequências
#     numeros = _extrair_numeros_de_df(dados_limite)
#     if not numeros:
#         suggestion = sorted(random.sample(range(1, 61), 6))
#         logging.info(f"⚠️ Dados_limitados não continham números válidos. Fallback aleatório: {suggestion}")
#         return suggestion

#     counts = Counter(numeros)
#     # Garante que todos os números de 1 a 60 existam no dicionário
#     freqs = np.array([counts.get(i, 0) for i in range(1,61)], dtype=float)
#     # Se todas frequências zero, fallback
#     if freqs.sum() == 0:
#         suggestion = sorted(random.sample(range(1, 61), 6))
#         logging.info(f"⚠️ Frequências todas zero. Fallback aleatório: {suggestion}")
#         return suggestion

#     # Probabilidades proporcionais à frequência (com suavização)
#     probs = freqs + 1e-6
#     probs = probs / probs.sum()

#     # Seleciona 6 números sem reposição com probabilidade proporcional
#     try:
#         chosen = np.random.choice(np.arange(1,61), size=6, replace=False, p=probs)
#         suggestion = sorted(int(x) for x in chosen.tolist())
#         logging.info(f"✔️ Sugestão AI Padrão (ponderada por frequência): {suggestion}")
#         return suggestion
#     except Exception as e:
#         logging.warning(f"⚠️ Erro ao escolher por probabilidade: {e}. Fallback aleatório.")
#         suggestion = sorted(random.sample(range(1, 61), 6))
#         return suggestion

# def obter_sugestao_ai_contrariana(dados_limite: Optional[pd.DataFrame]=None) -> List[int]:
#     """
#     Gera sugestão Contrariana.
#     - Se dados_limite fornecido: escolhe números com menor frequência (contrarian),
#       mas ainda com alguma aleatoriedade entre os menos frequentes.
#     - Se dados_limite for None: comportamento aleatório (preservando original).
#     """
#     logging.info("🔄 Gerando sugestão AI Contrariana...")

#     if dados_limite is None or dados_limite.empty:
#         suggestion = sorted(random.sample(range(1, 61), 6))
#         logging.info(f"🔸 (Fallback aleatório) Sugestão AI Contrariana: {suggestion}")
#         return suggestion

#     numeros = _extrair_numeros_de_df(dados_limite)
#     if not numeros:
#         suggestion = sorted(random.sample(range(1, 61), 6))
#         logging.info(f"⚠️ Dados_limite sem números válidos. Fallback aleatório: {suggestion}")
#         return suggestion

#     counts = Counter(numeros)
#     # Lista de (numero, count) ordenada por contagem ascendente (menos frequentes primeiro)
#     numero_counts = [(i, counts.get(i, 0)) for i in range(1,61)]
#     numero_counts_sorted = sorted(numero_counts, key=lambda x: (x[1], x[0]))
#     # Seleciona um pool dos 18 menos frequentes (ajustável) e sorteia 6 sem repetição
#     pool = [num for num, _ in numero_counts_sorted[:18]]
#     # Se pool < 6, pega random do restante
#     if len(pool) < 6:
#         pool = list(range(1,61))
#     chosen = random.sample(pool, 6)
#     suggestion = sorted(chosen)
#     logging.info(f"✔️ Sugestão AI Contrariana: {suggestion}")
#     return suggestion

# def obter_sugestao_ai_caotica(dados_limite: Optional[pd.DataFrame]=None, seed: Optional[int]=None) -> List[int]:
#     """
#     Gera sugestão Caótica.
#     - Se dados_limite fornecido: aplica uma mistura de aleatoriedade pura com um leve viés baseado
#       em concursos muito recentes (ex: últimos 5 concursos) para simular "caos informado".
#     - Se dados_limite for None: puro aleatório, preservando o comportamento original.
#     """
#     logging.info("🌀 Gerando sugestão AI Caótica...")

#     if seed is not None:
#         random.seed(seed)
#         np.random.seed(seed)

#     if dados_limite is None or dados_limite.empty:
#         suggestion = sorted(random.sample(range(1, 61), 6))
#         logging.info(f"🔸 (Fallback aleatório) Sugestão AI Caótica: {suggestion}")
#         return suggestion

#     # Tenta extrair dos últimos N concursos um viés
#     N = 5
#     bias_nums = []
#     if 'Concurso' in dados_limite.columns:
#         try:
#             df_recent = dados_limite.sort_values(by='Concurso').tail(N)
#             bias_nums = _extrair_numeros_de_df(df_recent)
#         except Exception:
#             bias_nums = []
#     if bias_nums:
#         counts = Counter(bias_nums)
#         # construir prob de seleção onde números que apareceram recentemente têm leve aumento
#         probs = np.array([counts.get(i,0) for i in range(1,61)], dtype=float)
#         probs = probs + 0.5 # suavização para permitir escolha de outros números
#         probs = probs / probs.sum()
#         try:
#             chosen = np.random.choice(np.arange(1,61), size=6, replace=False, p=probs)
#             suggestion = sorted(int(x) for x in chosen.tolist())
#             logging.info(f"✔️ Sugestão AI Caótica (viés recente): {suggestion}")
#             return suggestion
#         except Exception as e:
#             logging.warning(f"⚠️ Falha ao amostrar com viés: {e}. Usando aleatório.")
#             suggestion = sorted(random.sample(range(1, 61), 6))
#             return suggestion
#     else:
#         suggestion = sorted(random.sample(range(1, 61), 6))
#         logging.info(f"✔️ Sugestão AI Caótica (aleatória): {suggestion}")
#         return suggestion

# # -------------------- Função de debate / ponderação --------------------
# def debater_sugestoes(sugestoes_ais: List[List[int]]) -> List[int]:
#     """
#     Debate as sugestões das diferentes AIs para chegar a uma sugestão ponderada.
#     Lógica:
#       - Conta frequências dos números nas sugestões
#       - Ordena por frequência desc e número asc
#       - Preenche com números aleatórios se necessário
#     Retorna lista de 6 inteiros ordenados.
#     """
#     logging.info("🤝 Iniciando debate entre AIs...")
#     todos_numeros = []
#     for sugestao in sugestoes_ais:
#         if isinstance(sugestao, str):
#             # se uma sugestão for passada como string "1, 2, 3,...", converte
#             numeros = [int(x.strip()) for x in sugestao.split(",") if x.strip()]
#             todos_numeros.extend(numeros)
#         elif isinstance(sugestao, (list, tuple, set)):
#             todos_numeros.extend(list(sugestao))
#         else:
#             logging.warning(f"⚠️ Sugestão em formato desconhecido: {sugestao}")

#     contagem_numeros = Counter(todos_numeros)
#     numeros_ordenados = sorted(contagem_numeros.items(), key=lambda item: (-item[1], item[0]))
#     sugestao_final = []
#     numeros_ja_selecionados = set()

#     for numero, _ in numeros_ordenados:
#         if len(sugestao_final) < 6 and numero not in numeros_ja_selecionados:
#             sugestao_final.append(numero)
#             numeros_ja_selecionados.add(numero)
#         if len(sugestao_final) == 6:
#             break

#     if len(sugestao_final) < 6:
#         numeros_disponiveis = list(set(range(1,61)) - numeros_ja_selecionados)
#         faltantes = 6 - len(sugestao_final)
#         adicionais = random.sample(numeros_disponiveis, faltantes)
#         sugestao_final.extend(adicionais)

#     sugestao_final = sorted(sugestao_final)
#     logging.info(f"✅ Sugestão ponderada final do debate: {sugestao_final}")
#     return sugestao_final

# # -------------------- Salvamento / Verificação no Excel --------------------
# def salvar_chutes_debate(concurso_alvo: int, chutes_debate: List[Dict[str, Any]], resultado_real_set: Optional[Set[int]]=None) -> int:
#     """
#     Salva as linhas de debate no mesmo Excel/aba usado pelo gerador.
#     - Evita duplicatas (mesmo concurso + mesmo nome_gerador + mesmos n1..n6)
#     - Retorna número de linhas salvas
#     """
#     if os.path.exists(ARQUIVO_BACKTEST):
#         try:
#             df_existente = pd.read_excel(ARQUIVO_BACKTEST, sheet_name=ABA_DATASET)
#         except Exception as e:
#             logging.warning(f"Arquivo existe mas aba '{ABA_DATASET}' não pôde ser lida: {e}")
#             df_existente = _criar_df_inicial_backtest()
#     else:
#         df_existente = _criar_df_inicial_backtest()

#     novas_linhas = []
#     for chute in chutes_debate:
#         jogo = chute.get("jogo")
#         if jogo is None:
#             logging.warning("⚠️ Chute sem campo 'jogo' ignorado.")
#             continue
#         # Normalizar para string "n1, n2, n3, n4, n5, n6"
#         if isinstance(jogo, (list, tuple, set)):
#             nums_sorted = sorted(int(x) for x in jogo)
#             jogo_str = ", ".join(map(str, nums_sorted))
#         elif isinstance(jogo, str):
#             jogo_str = ", ".join([s.strip() for s in jogo.split(",")])
#             nums_sorted = [int(x.strip()) for x in jogo_str.split(",")]
#         else:
#             logging.warning(f"Formato de 'jogo' não reconhecido: {jogo}. Pulando.")
#             continue

#         if len(nums_sorted) != 6:
#             logging.warning(f"Chute com quantidade de números != 6: {nums_sorted}. Pulando.")
#             continue

#         n1,n2,n3,n4,n5,n6 = nums_sorted[0],nums_sorted[1],nums_sorted[2],nums_sorted[3],nums_sorted[4],nums_sorted[5]
#         numero_acertos = None
#         if resultado_real_set is not None:
#             numero_acertos = len(set(nums_sorted) & set(resultado_real_set))

#         nome_gerador = chute.get("nome_gerador", "AI_Debate")
#         estatistica = chute.get("estatistica_comparada_ao_todo", f"debate_{nome_gerador}")

#         # Verifica duplicata
#         existe = False
#         if not df_existente.empty:
#             existe = ((df_existente['concurso'] == concurso_alvo) &
#                       (df_existente['nome_gerador'] == nome_gerador) &
#                       (df_existente['n1'].astype(str) + ", " + df_existente['n2'].astype(str) + ", " +
#                        df_existente['n3'].astype(str) + ", " + df_existente['n4'].astype(str) + ", " +
#                        df_existente['n5'].astype(str) + ", " + df_existente['n6'].astype(str) == jogo_str)
#                      ).any()
#         if existe:
#             logging.info(f"✔️ Chute de debate já existe: concurso {concurso_alvo}, gerador {nome_gerador}, jogo {jogo_str}. Pulando.")
#             continue

#         linha = {
#             "concurso": concurso_alvo,
#             "n1": n1,
#             "n2": n2,
#             "n3": n3,
#             "n4": n4,
#             "n5": n5,
#             "n6": n6,
#             "numero_acertos": numero_acertos,
#             "nome_gerador": nome_gerador,
#             "estatistica_comparada_ao_todo": estatistica,
#             "AI_Score_Final": chute.get("AI_Score_Final", None),
#             "Origem": chute.get("Origem", "Debate")
#         }
#         novas_linhas.append(linha)

#     if not novas_linhas:
#         logging.info("Nenhuma linha nova de debate para salvar.")
#         return 0

#     df_novo = pd.DataFrame(novas_linhas)
#     df_final = pd.concat([df_existente, df_novo], ignore_index=True)

#     try:
#         # Grava substituindo a aba existente (mesma estratégia do outro módulo)
#         with pd.ExcelWriter(ARQUIVO_BACKTEST, engine='openpyxl', mode='a', if_sheet_exists='replace') as writer:
#             df_final.to_excel(writer, sheet_name=ABA_DATASET, index=False)
#         logging.info(f"💾 Salvas {len(novas_linhas)} linhas de debate para concurso {concurso_alvo} em {ARQUIVO_BACKTEST} (aba {ABA_DATASET}).")
#         return len(novas_linhas)
#     except Exception as e:
#         logging.error(f"❌ Erro ao salvar chutes de debate no Excel: {e}")
#         return 0

# # -------------------- Função pública a ser usada pelo backtest --------------------
# def gerar_chutes_debate_para_concurso(concurso_alvo: int, dados_limite: Optional[pd.DataFrame], resultado_real_set: Optional[Set[int]]=None, salvar: bool=True) -> List[Dict[str, Any]]:
#     """
#     Gera as 4 sugestões (Padrão, Contrariana, Caótica, Ponderada) para concurso_alvo
#     usando apenas dados_limite (histórico até concurso_alvo-1).
#     Retorna lista de dicionários com chutes prontos.
#     Se salvar=True, também salva no Excel (evitando duplicatas).
#     """
#     logging.info(f"\n--- Gerando chutes de debate para Concurso {concurso_alvo} ---")
#     # Obter sugestões com base nos dados_limitados (se existirem)
#     sugestao_padrao = obter_sugestao_ai_padrao(dados_limite)
#     sugestao_contrariana = obter_sugestao_ai_contrariana(dados_limite)
#     sugestao_caotica = obter_sugestao_ai_caotica(dados_limite)
#     sugestao_ponderada = debater_sugestoes([sugestao_padrao, sugestao_contrariana, sugestao_caotica])

#     chutes = [
#         {"jogo": sugestao_padrao, "nome_gerador": "AI_Padrao", "AI_Score_Final": None, "Origem": "Debate"},
#         {"jogo": sugestao_contrariana, "nome_gerador": "AI_Contrariana", "AI_Score_Final": None, "Origem": "Debate"},
#         {"jogo": sugestao_caotica, "nome_gerador": "AI_Caotica", "AI_Score_Final": None, "Origem": "Debate"},
#         {"jogo": sugestao_ponderada, "nome_gerador": "AI_Ponderacao", "AI_Score_Final": None, "Origem": "Debate_Ponderado"},
#     ]

#     if salvar:
#         saved_count = salvar_chutes_debate(concurso_alvo, chutes, resultado_real_set=resultado_real_set)
#         logging.info(f"🔸 Total de linhas de debate salvas para concurso {concurso_alvo}: {saved_count}")

#     return chutes

# # -------------------- Maintém o main original (para execução isolada) --------------------
# def main():
#     """
#     Execução isolada (comportamento compatível com versão original).
#     Se executado diretamente, gera 3 sugestões simuladas + debate e imprime no log.
#     """
#     logging.info("\n" + "="*60 + "\n⚖️ Etapa: AI de Debate (modo isolado)\n" + "="*60 + "\n")
#     # Gera usando fallback aleatório (comportamento atual do arquivo original)
#     sugestao_padrao = obter_sugestao_ai_padrao(None)
#     logging.info(f"Sugestão AI Padrão: {sugestao_padrao}")

#     sugestao_contrariana = obter_sugestao_ai_contrariana(None)
#     logging.info(f"Sugestão AI Contrariana: {sugestao_contrariana}")

#     sugestao_caotica = obter_sugestao_ai_caotica(None)
#     logging.info(f"Sugestão AI Caótica: {sugestao_caotica}")

#     todas_as_sugestoes = [sugestao_padrao, sugestao_contrariana, sugestao_caotica]
#     sugestao_final = debater_sugestoes(todas_as_sugestoes)
#     logging.info(f"\n✨ Sugestão Final da AI de Debate: {sugestao_final}")

#     logging.info("\n✅ Etapa da AI de Debate (modo isolado) concluída.")

# if __name__ == "__main__":
#     main()
# Machine_Learning_debate_ai.py
import os
import logging
import random
from collections import Counter
from typing import List, Dict, Optional, Set, Any
import pandas as pd
import numpy as np

# --- Configuração de logging ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")

# --- Caminho do Excel de backtest (mesmo que o módulo gerador usa) ---
# AJUSTADO: O caminho foi simplificado para ser relativo à pasta de execução 'Machine_Learning_2'
BACKTEST_DIR = "dados_sena" 
os.makedirs(BACKTEST_DIR, exist_ok=True)
ARQUIVO_BACKTEST = os.path.join(BACKTEST_DIR, "CHUTES_MEGA_SENA.xlsx")
ABA_DATASET = "DATASET1"


def _criar_df_inicial_backtest() -> pd.DataFrame:
    cols = ["concurso", "n1","n2","n3","n4","n5","n6","numero_acertos","nome_gerador","estatistica_comparada_ao_todo","AI_Score_Final","Origem"]
    return pd.DataFrame(columns=cols)

# -------------------- Funções de Geração (Omitidas por brevidade, mas mantidas) --------------------
# Nota: As funções _extrair_numeros_de_df, obter_sugestao_ai_padrao, obter_sugestao_ai_contrariana,
# obter_sugestao_ai_caotica e debater_sugestoes continuam aqui, sem alterações.

def _extrair_numeros_de_df(df: pd.DataFrame) -> List[int]:
    """
    Retorna uma lista com todos os números sorteados presentes em df,
    procurando pela coluna 'Resultado' (lista) ou colunas n1..n6.
    """
    nums = []
    if df is None or df.empty:
        return nums
    if 'Resultado' in df.columns:
        for v in df['Resultado']:
            if isinstance(v, (list, tuple, set)):
                nums.extend(list(v))
    # também pega colunas n1..n6 se existirem
    for c in ['n1','n2','n3','n4','n5','n6']:
        if c in df.columns:
            nums.extend(df[c].dropna().astype(int).tolist())
    return nums

def obter_sugestao_ai_padrao(dados_limite: Optional[pd.DataFrame]=None) -> List[int]:
    """
    Gera sugestão da AI Padrão.
    - Se dados_limite fornecido: utiliza frequência de números para escolher os 6 mais prováveis,
      com alguma aleatoriedade ponderada pela frequência (mantendo comportamento 'inteligente').
    - Se dados_limite for None ou vazio: comportamento de fallback (aleatório) preservando o original.
    """
    logging.info("🧠 Gerando sugestão AI Padrão...")

    if dados_limite is None or dados_limite.empty:
        # Comportamento original simplificado: amostra aleatória ordenada
        suggestion = sorted(random.sample(range(1, 61), 6))
        logging.info(f"🔸 (Fallback aleatório) Sugestão AI Padrão: {suggestion}")
        return suggestion

    # Extrai números históricos e calcula frequências
    numeros = _extrair_numeros_de_df(dados_limite)
    if not numeros:
        suggestion = sorted(random.sample(range(1, 61), 6))
        logging.info(f"⚠️ Dados_limitados não continham números válidos. Fallback aleatório: {suggestion}")
        return suggestion

    counts = Counter(numeros)
    # Garante que todos os números de 1 a 60 existam no dicionário
    freqs = np.array([counts.get(i, 0) for i in range(1,61)], dtype=float)
    # Se todas frequências zero, fallback
    if freqs.sum() == 0:
        suggestion = sorted(random.sample(range(1, 61), 6))
        logging.info(f"⚠️ Frequências todas zero. Fallback aleatório: {suggestion}")
        return suggestion

    # Probabilidades proporcionais à frequência (com suavização)
    probs = freqs + 1e-6
    probs = probs / probs.sum()

    # Seleciona 6 números sem reposição com probabilidade proporcional
    try:
        chosen = np.random.choice(np.arange(1,61), size=6, replace=False, p=probs)
        suggestion = sorted(int(x) for x in chosen.tolist())
        logging.info(f"✔️ Sugestão AI Padrão (ponderada por frequência): {suggestion}")
        return suggestion
    except Exception as e:
        logging.warning(f"⚠️ Erro ao escolher por probabilidade: {e}. Fallback aleatório.")
        suggestion = sorted(random.sample(range(1, 61), 6))
        return suggestion

def obter_sugestao_ai_contrariana(dados_limite: Optional[pd.DataFrame]=None) -> List[int]:
    """
    Gera sugestão Contrariana.
    - Se dados_limite fornecido: escolhe números com menor frequência (contrarian),
      mas ainda com alguma aleatoriedade entre os menos frequentes.
    - Se dados_limite for None: comportamento aleatório (preservando original).
    """
    logging.info("🔄 Gerando sugestão AI Contrariana...")

    if dados_limite is None or dados_limite.empty:
        suggestion = sorted(random.sample(range(1, 61), 6))
        logging.info(f"🔸 (Fallback aleatório) Sugestão AI Contrariana: {suggestion}")
        return suggestion

    numeros = _extrair_numeros_de_df(dados_limite)
    if not numeros:
        suggestion = sorted(random.sample(range(1, 61), 6))
        logging.info(f"⚠️ Dados_limite sem números válidos. Fallback aleatório: {suggestion}")
        return suggestion

    counts = Counter(numeros)
    # Lista de (numero, count) ordenada por contagem ascendente (menos frequentes primeiro)
    numero_counts = [(i, counts.get(i, 0)) for i in range(1,61)]
    numero_counts_sorted = sorted(numero_counts, key=lambda x: (x[1], x[0]))
    # Seleciona um pool dos 18 menos frequentes (ajustável) e sorteia 6 sem repetição
    pool = [num for num, _ in numero_counts_sorted[:18]]
    # Se pool < 6, pega random do restante
    if len(pool) < 6:
        pool = list(range(1,61))
    chosen = random.sample(pool, 6)
    suggestion = sorted(chosen)
    logging.info(f"✔️ Sugestão AI Contrariana: {suggestion}")
    return suggestion

def obter_sugestao_ai_caotica(dados_limite: Optional[pd.DataFrame]=None, seed: Optional[int]=None) -> List[int]:
    """
    Gera sugestão Caótica.
    - Se dados_limite fornecido: aplica uma mistura de aleatoriedade pura com um leve viés baseado
      em concursos muito recentes (ex: últimos 5 concursos) para simular "caos informado".
    - Se dados_limite for None: puro aleatório, preservando o comportamento original.
    """
    logging.info("🌀 Gerando sugestão AI Caótica...")

    if seed is not None:
        random.seed(seed)
        np.random.seed(seed)

    if dados_limite is None or dados_limite.empty:
        suggestion = sorted(random.sample(range(1, 61), 6))
        logging.info(f"🔸 (Fallback aleatório) Sugestão AI Caótica: {suggestion}")
        return suggestion

    # Tenta extrair dos últimos N concursos um viés
    N = 5
    bias_nums = []
    if 'Concurso' in dados_limite.columns:
        try:
            df_recent = dados_limite.sort_values(by='Concurso').tail(N)
            bias_nums = _extrair_numeros_de_df(df_recent)
        except Exception:
            bias_nums = []
    if bias_nums:
        counts = Counter(bias_nums)
        # construir prob de seleção onde números que apareceram recentemente têm leve aumento
        probs = np.array([counts.get(i,0) for i in range(1,61)], dtype=float)
        probs = probs + 0.5 # suavização para permitir escolha de outros números
        probs = probs / probs.sum()
        try:
            chosen = np.random.choice(np.arange(1,61), size=6, replace=False, p=probs)
            suggestion = sorted(int(x) for x in chosen.tolist())
            logging.info(f"✔️ Sugestão AI Caótica (viés recente): {suggestion}")
            return suggestion
        except Exception as e:
            logging.warning(f"⚠️ Falha ao amostrar com viés: {e}. Usando aleatório.")
            suggestion = sorted(random.sample(range(1, 61), 6))
            return suggestion
    else:
        suggestion = sorted(random.sample(range(1, 61), 6))
        logging.info(f"✔️ Sugestão AI Caótica (aleatória): {suggestion}")
        return suggestion

def debater_sugestoes(sugestoes_ais: List[List[int]]) -> List[int]:
    """
    Debate as sugestões das diferentes AIs para chegar a uma sugestão ponderada.
    Lógica:
      - Conta frequências dos números nas sugestões
      - Ordena por frequência desc e número asc
      - Preenche com números aleatórios se necessário
    Retorna lista de 6 inteiros ordenados.
    """
    logging.info("🤝 Iniciando debate entre AIs...")
    todos_numeros = []
    for sugestao in sugestoes_ais:
        if isinstance(sugestao, str):
            # se uma sugestão for passada como string "1, 2, 3,...", converte
            numeros = [int(x.strip()) for x in sugestao.split(",") if x.strip()]
            todos_numeros.extend(numeros)
        elif isinstance(sugestao, (list, tuple, set)):
            todos_numeros.extend(list(sugestao))
        else:
            logging.warning(f"⚠️ Sugestão em formato desconhecido: {sugestao}")

    contagem_numeros = Counter(todos_numeros)
    numeros_ordenados = sorted(contagem_numeros.items(), key=lambda item: (-item[1], item[0]))
    sugestao_final = []
    numeros_ja_selecionados = set()

    for numero, _ in numeros_ordenados:
        if len(sugestao_final) < 6 and numero not in numeros_ja_selecionados:
            sugestao_final.append(numero)
            numeros_ja_selecionados.add(numero)
        if len(sugestao_final) == 6:
            break

    if len(sugestao_final) < 6:
        numeros_disponiveis = list(set(range(1,61)) - numeros_ja_selecionados)
        faltantes = 6 - len(sugestao_final)
        adicionais = random.sample(numeros_disponiveis, faltantes)
        sugestao_final.extend(adicionais)

    sugestao_final = sorted(sugestao_final)
    logging.info(f"✅ Sugestão ponderada final do debate: {sugestao_final}")
    return sugestao_final

# -------------------- Funções de Checagem de Existência (NOVO) --------------------

def _carregar_df_backtest_existente() -> pd.DataFrame:
    """Carrega o DataFrame de backtest existente ou um DataFrame vazio."""
    if os.path.exists(ARQUIVO_BACKTEST):
        try:
            return pd.read_excel(ARQUIVO_BACKTEST, sheet_name=ABA_DATASET)
        except Exception:
            # Arquivo existe, mas a aba está com problema ou o arquivo é inválido.
            return _criar_df_inicial_backtest()
    return _criar_df_inicial_backtest()

def _verificar_debate_existente(concurso_alvo: int) -> bool:
    """
    Verifica se os 4 chutes de debate (Padrão, Contrariana, Caótica, Ponderacao)
    já foram salvos para o concurso.
    """
    NOMES_DEBATE = {"AI_Padrao", "AI_Contrariana", "AI_Caotica", "AI_Ponderacao"}
    df_existente = _carregar_df_backtest_existente()
    if df_existente.empty:
        return False

    df_concurso = df_existente[
        (df_existente['concurso'] == concurso_alvo) &
        (df_existente['nome_gerador'].isin(NOMES_DEBATE))
    ]
    geradores_presentes = set(df_concurso['nome_gerador'])
    if len(geradores_presentes) == len(NOMES_DEBATE):
        logging.info(f"🎉 Todos os 4 chutes de debate já existem para o Concurso {concurso_alvo}.")
        return True

    if geradores_presentes:
        logging.warning(f"⚠️ Apenas {len(geradores_presentes)}/4 chutes de debate encontrados para o Concurso {concurso_alvo}. Recalculando.")
    return False


# -------------------- Salvamento / Verificação no Excel --------------------

def salvar_chutes_debate(concurso_alvo: int, chutes_debate: List[Dict[str, Any]], resultado_real_set: Optional[Set[int]]=None) -> int:
    """
    Salva as linhas de debate no mesmo Excel/aba usado pelo gerador.
    - Evita duplicatas (mesmo concurso + mesmo nome_gerador + mesmos n1..n6)
    - Retorna número de linhas salvas
    """
    
    # Usa a função auxiliar para carregar o DF existente
    df_existente = _carregar_df_backtest_existente()

    novas_linhas = []
    for chute in chutes_debate:
        jogo = chute.get("jogo")
        if jogo is None:
            logging.warning("⚠️ Chute sem campo 'jogo' ignorado.")
            continue
            
        # Normalizar para string "n1, n2, n3, n4, n5, n6"
        if isinstance(jogo, (list, tuple, set)):
            nums_sorted = sorted(int(x) for x in jogo)
            jogo_str = ", ".join(map(str, nums_sorted))
        elif isinstance(jogo, str):
            jogo_str = ", ".join([s.strip() for s in jogo.split(",")])
            nums_sorted = [int(x.strip()) for x in jogo_str.split(",")]
        else:
            logging.warning(f"Formato de 'jogo' não reconhecido: {jogo}. Pulando.")
            continue

        if len(nums_sorted) != 6:
            logging.warning(f"Chute com quantidade de números != 6: {nums_sorted}. Pulando.")
            continue

        n1,n2,n3,n4,n5,n6 = nums_sorted[0],nums_sorted[1],nums_sorted[2],nums_sorted[3],nums_sorted[4],nums_sorted[5]
        numero_acertos = None
        if resultado_real_set is not None:
            numero_acertos = len(set(nums_sorted) & set(resultado_real_set))

        nome_gerador = chute.get("nome_gerador", "AI_Debate")
        estatistica = chute.get("estatistica_comparada_ao_todo", f"debate_{nome_gerador}")

        # Verifica duplicata
        existe = False
        if not df_existente.empty:
            # Cria a string de jogo (n1, n2, n3, n4, n5, n6) para comparação com jogo_str
            df_jogo_col = (df_existente['n1'].astype(str) + ", " + df_existente['n2'].astype(str) + ", " +
                           df_existente['n3'].astype(str) + ", " + df_existente['n4'].astype(str) + ", " +
                           df_existente['n5'].astype(str) + ", " + df_existente['n6'].astype(str))
                           
            existe = ((df_existente['concurso'] == concurso_alvo) &
                      (df_existente['nome_gerador'] == nome_gerador) &
                      (df_jogo_col == jogo_str)
                     ).any()
                     
        if existe:
            # Esta verificação evita a duplicação na mesma execução
            logging.info(f"✔️ Chute de debate já existe (evitando duplicação interna): concurso {concurso_alvo}, gerador {nome_gerador}. Pulando.")
            continue

        linha = {
            "concurso": concurso_alvo,
            "n1": n1,
            "n2": n2,
            "n3": n3,
            "n4": n4,
            "n5": n5,
            "n6": n6,
            "numero_acertos": numero_acertos,
            "nome_gerador": nome_gerador,
            "estatistica_comparada_ao_todo": estatistica,
            "AI_Score_Final": chute.get("AI_Score_Final", None),
            "Origem": chute.get("Origem", "Debate")
        }
        novas_linhas.append(linha)

    if not novas_linhas:
        logging.info("Nenhuma linha nova de debate para salvar.")
        return 0

    df_novo = pd.DataFrame(novas_linhas)
    df_final = pd.concat([df_existente, df_novo], ignore_index=True)

    try:
        # Grava substituindo a aba existente (mesma estratégia do outro módulo)
        # É importante usar 'a' (append) e 'replace' (substituir a aba) para garantir que
        # o arquivo não seja corrompido e que os dados anteriores permaneçam.
        with pd.ExcelWriter(ARQUIVO_BACKTEST, engine='openpyxl', mode='a', if_sheet_exists='replace') as writer:
            df_final.to_excel(writer, sheet_name=ABA_DATASET, index=False)
        logging.info(f"💾 Salvas {len(novas_linhas)} linhas de debate para concurso {concurso_alvo} em {ARQUIVO_BACKTEST} (aba {ABA_DATASET}).")
        return len(novas_linhas)
    except Exception as e:
        logging.error(f"❌ Erro ao salvar chutes de debate no Excel: {e}")
        return 0


# -------------------- Função pública a ser usada pelo backtest (MODIFICADA) --------------------
def gerar_chutes_debate_para_concurso(concurso_alvo: int, dados_limite: Optional[pd.DataFrame],
                                      resultado_real_set: Optional[Set[int]]=None, salvar: bool=True) -> List[Dict[str, Any]]:
    """
    Gera as 4 sugestões (Padrão, Contrariana, Caótica, Ponderada) para o concurso informado.
    Retorna lista de dicionários com chutes prontos.
    Se salvar=True, salva no Excel evitando duplicatas.
    """
    logging.info(f"\n--- Gerando chutes de debate para Concurso {concurso_alvo} ---")

    # Evita recalcular se já existem
    if salvar and _verificar_debate_existente(concurso_alvo):
        return []

    sugestao_padrao = obter_sugestao_ai_padrao(dados_limite)
    sugestao_contrariana = obter_sugestao_ai_contrariana(dados_limite)
    sugestao_caotica = obter_sugestao_ai_caotica(dados_limite)
    sugestao_ponderada = debater_sugestoes([sugestao_padrao, sugestao_contrariana, sugestao_caotica])

    chutes = [
        {"jogo": sugestao_padrao, "nome_gerador": "AI_Padrao", "AI_Score_Final": None, "Origem": "Debate"},
        {"jogo": sugestao_contrariana, "nome_gerador": "AI_Contrariana", "AI_Score_Final": None, "Origem": "Debate"},
        {"jogo": sugestao_caotica, "nome_gerador": "AI_Caotica", "AI_Score_Final": None, "Origem": "Debate"},
        {"jogo": sugestao_ponderada, "nome_gerador": "AI_Ponderacao", "AI_Score_Final": None, "Origem": "Debate_Ponderado"},
    ]

    if salvar:
        saved_count = salvar_chutes_debate(concurso_alvo, chutes, resultado_real_set=resultado_real_set)
        logging.info(f"🔸 Total de linhas de debate salvas para concurso {concurso_alvo}: {saved_count}")

    return chutes



# -------------------- Maintém o main original (para execução isolada) --------------------
def main():
    """
    Execução isolada (comportamento compatível com versão original).
    Se executado diretamente, gera 3 sugestões simuladas + debate e imprime no log.
    """
    logging.info("\n" + "="*60 + "\n⚖️ Etapa: AI de Debate (modo isolado)\n" + "="*60 + "\n")
    # Gera usando fallback aleatório (comportamento atual do arquivo original)
    sugestao_padrao = obter_sugestao_ai_padrao(None)
    logging.info(f"Sugestão AI Padrão: {sugestao_padrao}")

    sugestao_contrariana = obter_sugestao_ai_contrariana(None)
    logging.info(f"Sugestão AI Contrariana: {sugestao_contrariana}")

    sugestao_caotica = obter_sugestao_ai_caotica(None)
    logging.info(f"Sugestão AI Caótica: {sugestao_caotica}")

    todas_as_sugestoes = [sugestao_padrao, sugestao_contrariana, sugestao_caotica]
    sugestao_final = debater_sugestoes(todas_as_sugestoes)
    logging.info(f"\n✨ Sugestão Final da AI de Debate: {sugestao_final}")

    logging.info("\n✅ Etapa da AI de Debate (modo isolado) concluída.")


if __name__ == "__main__":
    main()