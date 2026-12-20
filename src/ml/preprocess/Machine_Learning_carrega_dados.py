# Machine_Learning_carrega_dados.py

import pandas as pd
import numpy as np
import logging
import os
import re

# --- Configuração de Logging (apenas uma vez, no início) ---
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')

# --- Definições de Constantes ---
CAMINHO_ARQUIVO_DADOS = os.path.join("dados_sena", "saida_tratada.xlsx")
ABA_DADOS_PRINCIPAL = "dados_AI_pro" # Aba principal com as features
ABA_DADOS_PREMIO = "MegasenaEpreCal" # Nova aba para carregar dados de prêmio
ABA_DADOS_ANALISE_CONCURSO = "Analise_Por_Concurso" # NOVA ABA A SER CARREGADA

# Lista de colunas essenciais que DEVEM estar presentes APÓS o carregamento e mesclagem.
COLUNAS_ESSENCIAIS_CARREGADAS = [
    'Concurso', 'Data', 'N1', 'N2', 'N3', 'N4', 'N5', 'N6',
    'Valor_Acumulado', # Esta é criada/mesclada do df_premio
]

# Lista de colunas essenciais que DEVEM estar presentes APÓS o pré-processamento SIMPLES.
# Estas são as colunas criadas pela função pre_processar_dados_simples.
COLUNAS_ESSENCIAIS_PRE_PROCESSADAS = [
    'Soma_Total', 'Qtd_Pares', 'Qtd_Impares', 'Media', 'Resultado' # 'Resultado' é essencial para outras etapas
]

# --- Funções de Carregamento e Pré-processamento ---

def merge_dfs_with_priority(left_df, right_df, on_column, suffixes=('_left', '_right')):
    """
    Mescla dois DataFrames, priorizando as colunas do DataFrame 'left_df'
    em caso de colunas com o mesmo nome (exceto a coluna de merge).
    Usa 'outer' para garantir que todos os registros de ambos os DFs sejam mantidos.
    """
    # Realiza o merge com sufixos
    merged_df = pd.merge(left_df, right_df, on=on_column, how='outer', suffixes=suffixes)
    
    # Identifica colunas comuns (exceto a coluna de merge)
    common_cols = [col for col in left_df.columns if col in right_df.columns and col != on_column]

    # For each common column, prioritize the '_left' version, filling NaNs from '_right'
    for col in common_cols:
        merged_df.loc[:, col] = merged_df[f'{col}{suffixes[0]}'].fillna(merged_df[f'{col}{suffixes[1]}'])
        merged_df = merged_df.drop(columns=[f'{col}{suffixes[0]}', f'{col}{suffixes[1]}'])
        
    return merged_df


def carregar_dados_simples():
    """
    Carrega dados de múltiplas abas do arquivo Excel e os consolida.
    Prioriza dados da aba 'dados_AI_pro' em caso de colunas duplicadas.
    """
    logging.info(f"⏳ Carregando dados do arquivo: {CAMINHO_ARQUIVO_DADOS} de múltiplas abas.")

    try:
        # 1. Carregar dados da aba principal ('dados_AI_pro')
        df_ai_pro = pd.read_excel(CAMINHO_ARQUIVO_DADOS, sheet_name=ABA_DADOS_PRINCIPAL)
        logging.info(f"✔️ Dados da aba '{ABA_DADOS_PRINCIPAL}' carregados: {df_ai_pro.shape[0]} linhas, {df_ai_pro.shape[1]} colunas.")
        
        # --- NOVO: Padronizar coluna 'Data' em df_ai_pro se existir ---
        if 'Data Sorteio' in df_ai_pro.columns:
            df_ai_pro.rename(columns={'Data Sorteio': 'Data'}, inplace=True)
            logging.info("✔️ Coluna 'Data Sorteio' da aba principal renomeada para 'Data'.")
        # Se 'Data' não existe em df_ai_pro, ela será adicionada por um dos merges posteriores
        # ou permanecerá como NaN se nenhuma aba tiver.


        # 2. Carregar dados da aba de prêmios ('MegasenaEpreCal')
        df_premio = pd.read_excel(CAMINHO_ARQUIVO_DADOS, sheet_name=ABA_DADOS_PREMIO)
        logging.info(f"✔️ Dados da aba '{ABA_DADOS_PREMIO}' carregados: {df_premio.shape[0]} linhas, {df_premio.shape[1]} colunas.")

        # Selecionar e preparar colunas de interesse do df_premio
        df_premio_selecionado = pd.DataFrame() # Inicializa vazio
        if 'Concurso' in df_premio.columns:
            cols_to_select_premio = ['Concurso']
            if 'Premio 6 acertos (R$)' in df_premio.columns:
                cols_to_select_premio.append('Premio 6 acertos (R$)')
            
            # --- NOVO: Padronizar coluna 'Data' em df_premio ---
            if 'Data Sorteio' in df_premio.columns:
                cols_to_select_premio.append('Data Sorteio')
            elif 'Data' in df_premio.columns:
                cols_to_select_premio.append('Data')

            df_premio_selecionado = df_premio[cols_to_select_premio].copy()
            
            if 'Premio 6 acertos (R$)' in df_premio_selecionado.columns:
                df_premio_selecionado.rename(columns={'Premio 6 acertos (R$)': 'Valor_Acumulado'}, inplace=True)
                df_premio_selecionado['Valor_Acumulado'] = df_premio_selecionado['Valor_Acumulado'].astype(str).str.replace('.', '', regex=False).str.replace(',', '.', regex=False)
                df_premio_selecionado['Valor_Acumulado'] = pd.to_numeric(df_premio_selecionado['Valor_Acumulado'], errors='coerce').fillna(0)
                logging.info("✔️ Coluna 'Premio 6 acertos (R$)' da aba de prêmios processada para 'Valor_Acumulado'.")
            else:
                logging.warning("⚠️ Coluna 'Premio 6 acertos (R$)' não encontrada na aba de prêmios. 'Valor_Acumulado' será 0.")
                df_premio_selecionado['Valor_Acumulado'] = 0.0

            # Renomear coluna de data para 'Data' se for 'Data Sorteio'
            if 'Data Sorteio' in df_premio_selecionado.columns:
                df_premio_selecionado.rename(columns={'Data Sorteio': 'Data'}, inplace=True)
                logging.info("✔️ Coluna 'Data Sorteio' da aba de prêmios renomeada para 'Data'.")
            
        else:
            logging.error("❌ Coluna 'Concurso' não encontrada na aba de prêmios. Não foi possível processar.")
            # Fallback for df_premio_selecionado if 'Concurso' is missing
            if not df_ai_pro.empty and 'Concurso' in df_ai_pro.columns:
                df_premio_selecionado = pd.DataFrame({'Concurso': df_ai_pro['Concurso'].unique(), 'Valor_Acumulado': 0.0, 'Data': pd.NaT})
            else:
                logging.warning("⚠️ df_ai_pro está vazio ou não tem 'Concurso'. Não foi possível criar fallback para 'Valor_Acumulado' e 'Data'.")


        # 3. Carregar dados da nova aba de análise ('Analise_Por_Concurso')
        df_analise_concurso = pd.read_excel(CAMINHO_ARQUIVO_DADOS, sheet_name=ABA_DADOS_ANALISE_CONCURSO)
        logging.info(f"✔️ Dados da aba '{ABA_DADOS_ANALISE_CONCURSO}' carregados: {df_analise_concurso.shape[0]} linhas, {df_analise_concurso.shape[1]} colunas.")

        # --- NOVO: Padronizar coluna 'Data' em df_analise_concurso ---
        if 'Data Sorteio' in df_analise_concurso.columns:
            df_analise_concurso.rename(columns={'Data Sorteio': 'Data'}, inplace=True)
            logging.info("✔️ Coluna 'Data Sorteio' da aba de análise renomeada para 'Data'.")
        # Se a coluna já se chama 'Data', não precisa renomear.

        # 4. Unir os DataFrames sequencialmente, priorizando os DFs à esquerda
        
        # Primeiro merge: dados_AI_pro com MegasenaEpreCal
        # df_ai_pro é o 'left_df', então suas colunas serão priorizadas.
        df_merged_1 = merge_dfs_with_priority(df_ai_pro, df_premio_selecionado, on_column='Concurso', suffixes=('_ai_pro', '_premio'))
        logging.info(f"✔️ Dados de '{ABA_DADOS_PRINCIPAL}' e '{ABA_DADOS_PREMIO}' unidos. Shape: {df_merged_1.shape}")

        # Segundo merge: resultado do primeiro merge com Analise_Por_Concurso
        # df_merged_1 é o 'left_df'
        df_final = merge_dfs_with_priority(df_merged_1, df_analise_concurso, on_column='Concurso', suffixes=('_merged', '_analise'))
        logging.info(f"✔️ Todos os dados de '{ABA_DADOS_PRINCIPAL}', '{ABA_DADOS_PREMIO}' e '{ABA_DADOS_ANALISE_CONCURSO}' unidos. Shape final: {df_final.shape}")

        # 5. Limpeza e Ordenação Final
        # Garante que 'Concurso' é numérico e único
        df_final['Concurso'] = pd.to_numeric(df_final['Concurso'], errors='coerce')
        df_final.dropna(subset=['Concurso'], inplace=True) # Remove linhas onde 'Concurso' não pôde ser convertido
        df_final['Concurso'] = df_final['Concurso'].astype(int)
        
        # Remove duplicatas de concurso, mantendo a primeira ocorrência (que já foi priorizada na mesclagem)
        df_final.drop_duplicates(subset=['Concurso'], inplace=True)
        
        # CORREÇÃO: Não use inplace=True e encadeie o reset_index
        df_final = df_final.sort_values(by='Concurso').reset_index(drop=True)

        logging.info("✅ Carregamento e consolidação de dados de múltiplas abas concluídos.")
        return df_final

    except FileNotFoundError:
        logging.error(f"❌ Erro: Arquivo de dados não encontrado em {CAMINHO_ARQUIVO_DADOS}")
        return pd.DataFrame()
    except Exception as e:
        logging.error(f"❌ Erro ao carregar ou unir dados: {e}")
        return pd.DataFrame()


def pre_processar_dados_simples(df):
    """
    Realiza o pré-processamento inicial dos dados, como conversão de tipos
    e criação da coluna 'Resultado' e 'Soma_Total'.
    """
    logging.info("🚧 Pré-processando dados simples...")

    # Converter 'Data' para datetime, se existir
    if 'Data' in df.columns:
        df['Data'] = pd.to_datetime(df['Data'], errors='coerce')
        df.dropna(subset=['Data'], inplace=True)
    else:
        logging.warning("⚠️ Coluna 'Data' não encontrada para conversão de tipo. Verifique o carregamento.")

    # Garantir que N1 a N6 são numéricos e criar a coluna 'Resultado' como lista de inteiros
    for col in ['N1', 'N2', 'N3', 'N4', 'N5', 'N6']:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0).astype(int)
        else:
            logging.warning(f"⚠️ Coluna '{col}' não encontrada no DataFrame. 'Resultado' pode ser afetado.")

    # Cria a coluna 'Resultado' combinando N1 a N6 em uma lista de inteiros
    # Verifica se as colunas N1-N6 existem antes de tentar combiná-las
    if all(col in df.columns for col in ['N1', 'N2', 'N3', 'N4', 'N5', 'N6']):
        df['Resultado'] = df[['N1', 'N2', 'N3', 'N4', 'N5', 'N6']].values.tolist()
    else:
        logging.error("❌ Não foi possível criar a coluna 'Resultado': N1-N6 ausentes.")
        df['Resultado'] = None # Define como None para que a validação possa detectar

    # Criar a coluna 'Soma_Total'
    df["Soma_Total"] = df['Resultado'].apply(lambda x: sum(x) if isinstance(x, list) else None)
    
    # Criar 'Qtd_Pares', 'Qtd_Impares', 'Media' se 'Resultado' for uma lista
    df["Qtd_Pares"] = df['Resultado'].apply(lambda x: sum(1 for n in x if n % 2 == 0) if isinstance(x, list) else None)
    df["Qtd_Impares"] = df['Resultado'].apply(lambda x: sum(1 for n in x if n % 2 != 0) if isinstance(x, list) else None)
    df["Media"] = df['Resultado'].apply(lambda x: np.mean(x) if isinstance(x, list) and len(x) > 0 else None)


    logging.info("✅ Pré-processamento simples concluído.")
    return df

def validar_dados_carregados(df):
    """
    Valida a integridade dos dados APÓS o carregamento e mesclagem,
    verificando a presença de colunas essenciais carregadas.
    """
    logging.info("🔍 Validando dados carregados...")
    erros = []

    if df.empty:
        erros.append("❌ O DataFrame está vazio após o carregamento.")
    
    for col in COLUNAS_ESSENCIAIS_CARREGADAS:
        if col not in df.columns:
            erros.append(f"❌ Erro de validação: Coluna essencial '{col}' ausente após carregamento/mesclagem.")

    # Verificar duplicatas de 'Concurso'
    if 'Concurso' in df.columns and df['Concurso'].duplicated().any():
        erros.append("⚠️ Aviso de validação: Duplicatas encontradas na coluna 'Concurso'.")
    
    if erros:
        for erro in erros:
            logging.error(erro)
        raise ValueError("Falha na validação dos dados carregados.")
    else:
        logging.info("✅ Dados carregados validados com sucesso.")

def validar_dados_pre_processados(df):
    """
    Valida a integridade dos dados APÓS o pré-processamento,
    verificando a presença de colunas essenciais derivadas e tipos de dados.
    """
    logging.info("🔍 Validando dados pré-processados...")
    erros = []

    if df.empty:
        erros.append("❌ O DataFrame está vazio após o pré-processamento.")
    
    for col in COLUNAS_ESSENCIAIS_PRE_PROCESSADAS:
        if col not in df.columns or df[col].isnull().any():
            erros.append(f"❌ Erro de validação: Coluna essencial pré-processada '{col}' ausente ou com valores nulos.")

    # Checar se 'Resultado' é uma lista de 6 inteiros e se os números estão entre 1 e 60
    if 'Resultado' in df.columns:
        invalid_resultado = df['Resultado'].apply(lambda x: not (
            isinstance(x, list) and
            len(x) == 6 and
            all(isinstance(n, int) and 1 <= n <= 60 for n in x)
        ))
        if invalid_resultado.any():
            erros.append("⚠️ Coluna 'Resultado' contém valores inválidos (esperado lista de 6 inteiros entre 1 e 60).")
    
    # Verificar linhas duplicadas (excluindo colunas que são listas ou objetos complexos)
    # Crie uma cópia para evitar SettingWithCopyWarning
    df_temp = df.copy()
    
    # Identifica colunas que são listas ou objetos complexos
    cols_to_exclude_from_dup_check = [col for col in df_temp.columns if df_temp[col].apply(lambda x: isinstance(x, (list, tuple))).any()]
    
    # Tenta remover colunas que podem ser problemáticas para duplicated()
    df_for_dup_check = df_temp.drop(columns=cols_to_exclude_from_dup_check, errors='ignore')

    if not df_for_dup_check.empty and df_for_dup_check.duplicated().any():
        logging.warning("⚠️ Linhas duplicadas encontradas no DataFrame (excluindo colunas com listas/objetos).")

    if erros:
        for erro in erros:
            logging.error(erro)
        raise ValueError("Falha na validação dos dados pré-processados.")
    else:
        logging.info("✅ Dados pré-processados validados com sucesso.")


def main():
    """
    Função principal para orquestrar o carregamento, pré-processamento e validação dos dados.
    """
    logging.info("\n" + "="*50 + f"\n🌀 Iniciando Execução Principal - Modelo Simples\n" + "="*50 + "\n")

    try:
        # 1. Carregar Dados de múltiplas abas
        df = carregar_dados_simples()
        if df.empty:
            logging.error("❌ DataFrame vazio após o carregamento. Encerrando.")
            return

        # 2. Validar dados recém-carregados/mesclados
        validar_dados_carregados(df)

        # 3. Pré-processar Dados (cria 'Resultado', 'Soma_Total' etc.)
        df = pre_processar_dados_simples(df)

        # 4. Validar dados após o pré-processamento
        validar_dados_pre_processados(df)

        logging.info("\nDataFrame final após pré-processamento e validação (primeiras 5 linhas):")
        logging.info(f"\n{df.head().to_string()}")
        logging.info(f"\nTipos de dados (dtypes) do DataFrame final:\n{df.dtypes.to_string()}")
        logging.info(f"\nShape final do DataFrame: {df.shape}")

    except ValueError as ve:
        logging.error(f"Erro de execução: {ve}")
    except Exception as e:
        logging.error(f"Ocorreu um erro inesperado: {e}")

    logging.info("\n" + "="*50 + "\n✅ Execução Principal - Modelo Simples Concluída!\n" + "="*50 + "\n")

if __name__ == "__main__":
    main()
