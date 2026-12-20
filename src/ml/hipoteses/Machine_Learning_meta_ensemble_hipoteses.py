# Machine_Learning_meta_ensemble_hipoteses.py

import pandas as pd
import numpy as np
import os
import logging
from itertools import combinations

# --- Configurações de Logging ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")

# --- Paths ---
# Arquivo de hipóteses geradas pelos modelos (RF, GB, LSTM)
# Este arquivo é a saída do Machine_Learning_gerar_hipoteses.py
ARQUIVO_HIPOTESES = os.path.join("hipoteses", "hipotese_jogos.xlsx")

# Pasta de saída para as hipóteses meta-selecionadas
PASTA_SAIDA_META_ENSEMBLE = "hipoteses_meta_ensemble"
ARQUIVO_META_ENSEMBLE_EXCEL = os.path.join(PASTA_SAIDA_META_ENSEMBLE, "hipoteses_meta_ensemble.xlsx")
ARQUIVO_META_ENSEMBLE_TXT = os.path.join(PASTA_SAIDA_META_ENSEMBLE, "hipoteses_meta_ensemble.txt")

# Garante que a pasta de saída exista
os.makedirs(PASTA_SAIDA_META_ENSEMBLE, exist_ok=True)

def carregar_hipoteses():
    """
    Carrega as hipóteses de jogos geradas na etapa anterior (Machine_Learning_gerar_hipoteses.py).
    Converte a coluna 'Jogo' (que é uma string "N1, N2, ..., N6") para um frozenset de inteiros.
    Usar frozenset garante que a ordem dos números não importa para a comparação e permite
    agrupamento por conjuntos de números únicos.
    """
    if not os.path.exists(ARQUIVO_HIPOTESES):
        logging.error(f"❌ Hipóteses não encontradas em {ARQUIVO_HIPOTESES}. Execute a etapa de geração de hipóteses primeiro.")
        return None
    
    try:
        df = pd.read_excel(ARQUIVO_HIPOTESES)
        logging.info(f"✔️ Hipóteses carregadas: {len(df)} linhas.")
        
        # Converte a coluna 'Jogo' de string para frozenset de inteiros.
        # Isso é crucial para identificar conjuntos de números idênticos, independentemente da ordem.
        df["Jogo_Set"] = df["Jogo"].apply(lambda s: frozenset(int(x.strip()) for x in s.split(",")))
        
        return df
    except Exception as e:
        logging.error(f"❌ Erro ao carregar ou processar o arquivo de hipóteses: {e}")
        return None

def meta_selecionar_hipoteses(df_hipoteses, top_n=20):
    """
    Combina e meta-seleciona as hipóteses.
    A lógica principal aqui é agrupar jogos idênticos (mesmo conjunto de 6 números)
    e somar seus 'Scores' individuais para obter um 'Score_Combinado' total.
    Em seguida, seleciona os top N jogos únicos com os maiores scores combinados.

    Args:
        df_hipoteses (pd.DataFrame): DataFrame contendo as hipóteses geradas, incluindo 'Jogo_Set' e 'Score'.
        top_n (int): O número de top hipóteses únicas a serem selecionadas.

    Returns:
        pd.DataFrame: Um DataFrame com as top N hipóteses meta-selecionadas, incluindo o 'Jogo'
                      (em formato string ordenado) e o 'Score_Combinado'.
    """
    if df_hipoteses is None or df_hipoteses.empty:
        logging.warning("⚠️ DataFrame de hipóteses vazio. Nenhuma meta-seleção a ser feita.")
        return pd.DataFrame(columns=["Jogo", "Score_Combinado"])

    logging.info("⚙️ Iniciando meta-seleção de hipóteses...")

    # Agrupar por 'Jogo_Set' (frozenset) e somar os scores.
    # Isso efetivamente "combina" as pontuações de jogos que são numericamente idênticos,
    # mesmo que tenham sido gerados por diferentes modelos ou em diferentes contextos.
    df_combinado = df_hipoteses.groupby("Jogo_Set")["Score"].sum().reset_index()
    df_combinado.rename(columns={"Score": "Score_Combinado"}, inplace=True)

    # Ordenar pelos scores combinados em ordem decrescente para encontrar os melhores.
    df_combinado = df_combinado.sort_values(by="Score_Combinado", ascending=False)

    # Selecionar os top N jogos únicos com os maiores scores combinados.
    df_top_n = df_combinado.head(top_n).copy()

    # Converter o 'Jogo_Set' de volta para uma string de números ordenados para exibição.
    # Isso torna a saída legível.
    df_top_n["Jogo"] = df_top_n["Jogo_Set"].apply(lambda s: ", ".join(map(str, sorted(list(s)))))
    
    # Reorganizar as colunas para a saída final, mostrando o jogo e seu score combinado.
    df_final = df_top_n[["Jogo", "Score_Combinado"]]

    logging.info(f"✅ Meta-seleção concluída. Top {len(df_final)} hipóteses selecionadas.")
    return df_final

def salvar_hipoteses_meta_ensemble(df_final, excel_path, txt_path):
    """
    Salva o DataFrame final de hipóteses meta-selecionadas em formato Excel e TXT.

    Args:
        df_final (pd.DataFrame): DataFrame com as hipóteses meta-selecionadas.
        excel_path (str): Caminho completo para o arquivo Excel de saída.
        txt_path (str): Caminho completo para o arquivo TXT de saída.
    """
    if df_final.empty:
        logging.warning("⚠️ DataFrame final de hipóteses meta-selecionadas está vazio. Nada para salvar.")
        return

    try:
        # Salva em formato Excel
        df_final.to_excel(excel_path, index=False)
        logging.info(f"💾 Hipóteses meta-selecionadas salvas em Excel: {excel_path}")

        # Salva em formato TXT, um jogo por linha, com o score combinado.
        with open(txt_path, "w") as f:
            for index, row in df_final.iterrows():
                f.write(f"{row['Jogo']} (Score: {row['Score_Combinado']:.4f})\n")
        logging.info(f"💾 Hipóteses meta-selecionadas salvas em TXT: {txt_path}")

    except Exception as e:
        logging.error(f"❌ Erro ao salvar as hipóteses meta-selecionadas: {e}")

def main():
    logging.info("\n" + "="*70)
    logging.info("✨ Etapa: Sistema de Meta-Ensemble/Seleção de Hipóteses")
    logging.info("="*70 + "\n")

    # 1. Carregar as hipóteses geradas pelos modelos
    df_hipoteses = carregar_hipoteses()
    if df_hipoteses is None:
        return

    # 2. Realizar a meta-seleção
    # Você pode ajustar o 'top_n' conforme a quantidade de jogos desejada na saída final.
    # Por exemplo, top_n=10 para os 10 melhores jogos combinados.
    df_meta_selecionado = meta_selecionar_hipoteses(df_hipoteses, top_n=10)

    # 3. Salvar as hipóteses meta-selecionadas
    salvar_hipoteses_meta_ensemble(df_meta_selecionado, ARQUIVO_META_ENSEMBLE_EXCEL, ARQUIVO_META_ENSEMBLE_TXT)

    logging.info("✅ Processo de Meta-Ensemble/Seleção de Hipóteses concluído!")
    if not df_meta_selecionado.empty:
        logging.info("\nPrimeiras 5 hipóteses meta-selecionadas:")
        logging.info(f"\n{df_meta_selecionado.head().to_string()}")
    else:
        logging.info("\nNenhuma hipótese foi meta-selecionada.")

if __name__ == "__main__":
    main()