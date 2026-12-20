# data_handler.py

import logging
import pandas as pd
import os
import numpy as np # Importado para np.random.choice em simulações
import re # NOVO: Importado para expressões regulares

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s: %(message)s')

class DataHandler:
    """
    Gerencia o carregamento, salvamento e processamento de dados de concursos.
    """
    def __init__(self, processed_data_path="dados_processados/dados_final.pkl",
                 saida_tratada_path="dados_originais/saida_tratada.xlsx",
                 historico_mega_sena_path="dados_originais/historico_mega_sena.xlsx"):
        self.processed_data_path = processed_data_path
        self.saida_tratada_path = saida_tratada_path
        self.historico_mega_sena_path = historico_mega_sena_path
        logging.info("📁 DataHandler inicializado.")

    # def debug_print_dataframe_info(self):
    #         """
    #         Imprime no terminal informações sobre o DataFrame carregado:
    #         colunas, tipos, e as primeiras linhas.
    #         """
    #         try:
    #             df = self.load_processed_data()
    #             print("\n📊 DEBUG: Informações do DataFrame carregado:")
    #             print("➡️  Colunas:", df.columns.tolist())
    #             print("➡️  Tipos:\n", df.dtypes)
    #             print("➡️  Primeiras linhas:")
    #             print(df.head())
    #             print(f"➡️  Total de linhas: {len(df)}\n")
    #         except Exception as e:
    #             print(f"❌ Erro ao carregar ou imprimir o DataFrame: {e}")

    def load_processed_data(self):
        """
        Carrega o DataFrame de dados processados.
        """
        try:
            if os.path.exists(self.processed_data_path):
                df = pd.read_pickle(self.processed_data_path)
                logging.info(f"Dados processados carregados de: {self.processed_data_path}")
                return df
            else:
                logging.warning(f"Arquivo de dados processados não encontrado: {self.processed_data_path}. Tentando carregar do Excel.")
                # Se o arquivo processado não existe, tenta carregar do Excel e salvar
                df_excel = self.load_raw_excel_data()
                if not df_excel.empty:
                    self.save_processed_data(df_excel)
                    return df_excel
                return pd.DataFrame()
        except Exception as e:
            logging.error(f"❌ Erro ao carregar dados processados: {e}")
            return pd.DataFrame()

    def save_processed_data(self, df):
        """
        Salva o DataFrame de dados processados.
        """
        try:
            os.makedirs(os.path.dirname(self.processed_data_path), exist_ok=True)
            df.to_pickle(self.processed_data_path)
            logging.info(f"Dados processados salvos em: {self.processed_data_path}")
        except Exception as e:
            logging.error(f"❌ Erro ao salvar dados processados: {e}")

    def load_raw_excel_data(self):
        """
        Carrega e processa dados brutos dos arquivos Excel.
        Retorna um DataFrame combinado dos concursos.
        """
        combined_df = pd.DataFrame()
        
        # Load from saida_tratada.xlsx (MegasenaEpreCal sheet)
        if os.path.exists(self.saida_tratada_path):
            try:
                df_saida = pd.read_excel(self.saida_tratada_path, sheet_name='MegasenaEpreCal')
                df_saida = df_saida.rename(columns={'Concurso': 'Concurso', 'Data Sorteio': 'Data', 'Números Sorteados': 'Resultado'})
                
                # Convert 'Data' column to datetime
                df_saida['Data'] = pd.to_datetime(df_saida['Data'], errors='coerce')

                # Clean up 'Resultado' column: use regex to find all numbers, convert to int list, then sort
                df_saida['Resultado'] = df_saida['Resultado'].astype(str).apply(
                    lambda x: sorted([int(n) for n in re.findall(r'\d+', x) if n.strip()])
                )
                combined_df = pd.concat([combined_df, df_saida], ignore_index=True)
                logging.info(f"Carregados {len(df_saida)} concursos da aba 'MegasenaEpreCal' de '{self.saida_tratada_path}'.")
            except Exception as e:
                logging.error(f"❌ Erro ao carregar dados da aba 'MegasenaEpreCal' de '{self.saida_tratada_path}': {e}")
        else:
            logging.warning(f"Arquivo '{self.saida_tratada_path}' não encontrado.")

        # Load from historico_mega_sena.xlsx (assuming it has similar structure)
        if os.path.exists(self.historico_mega_sena_path):
            try:
                df_historico = pd.read_excel(self.historico_mega_sena_path)
                df_historico = df_historico.rename(columns={'Concurso': 'Concurso', 'Data Sorteio': 'Data', 'Números Sorteados': 'Resultado'})
                
                # Convert 'Data' column to datetime
                df_historico['Data'] = pd.to_datetime(df_historico['Data'], errors='coerce')

                # Clean up 'Resultado' column: use regex to find all numbers, convert to int list, then sort
                df_historico['Resultado'] = df_historico['Resultado'].astype(str).apply(
                    lambda x: sorted([int(n) for n in re.findall(r'\d+', x) if n.strip()])
                )
                combined_df = pd.concat([combined_df, df_historico], ignore_index=True)
                logging.info(f"Carregados {len(df_historico)} concursos de '{self.historico_mega_sena_path}'.")
            except Exception as e:
                logging.error(f"❌ Erro ao carregar dados de '{self.historico_mega_sena_path}': {e}")
        else:
            logging.warning(f"Arquivo '{self.historico_mega_sena_path}' não encontrado.")

        # Remove duplicates based on 'Concurso' and sort
        if not combined_df.empty:
            combined_df = combined_df.drop_duplicates(subset=['Concurso'], keep='last')
            # Sort by 'Data' first, then 'Concurso' for consistent chronological order
            combined_df = combined_df.sort_values(by=['Data', 'Concurso']).reset_index(drop=True)
            
            # Ensure 'Resultado' is always a list of 6 integers and filter out invalid rows
            initial_len = len(combined_df)
            combined_df['Resultado'] = combined_df['Resultado'].apply(
                lambda x: x if isinstance(x, list) and len(x) == 6 and all(isinstance(i, (int, np.integer)) for i in x) else []
            )
            combined_df = combined_df[combined_df['Resultado'].apply(lambda x: len(x) == 6)].copy() # .copy() para evitar SettingWithCopyWarning
            
            if len(combined_df) < initial_len:
                logging.warning(f"Foram removidas {initial_len - len(combined_df)} linhas com formato de 'Resultado' inválido após o carregamento do Excel.")
            
            logging.debug(f"Concursos carregados e processados: {combined_df['Concurso'].tolist()}")


        logging.info(f"Processamento de dados brutos do Excel concluído. Total de concursos combinados: {len(combined_df)}.")
        return combined_df

    def check_for_new_contests(self, current_df):
        """
        Verifica se há novos concursos disponíveis nos arquivos Excel em comparação com o DataFrame atual.
        """
        logging.info("Verificando novos concursos nos arquivos Excel...")
        raw_excel_df = self.load_raw_excel_data() # Load all raw data from Excel
        
        if current_df.empty:
            logging.info(f"DataFrame atual vazio. Todos os {len(raw_excel_df)} concursos do Excel são novos.")
            return raw_excel_df
        
        if raw_excel_df.empty:
            logging.info("Nenhum dado encontrado nos arquivos Excel.")
            return pd.DataFrame() # Return empty if no new data in Excel

        last_processed_contest_num = current_df['Concurso'].max()
        new_contests = raw_excel_df[raw_excel_df['Concurso'] > last_processed_contest_num].copy()
        
        if not new_contests.empty:
            logging.info(f"Detectados {len(new_contests)} novos concursos nos arquivos Excel.")
        else:
            logging.info("Nenhum novo concurso detectado nos arquivos Excel.")
        
        return new_contests

    def integrate_new_data(self, current_df, new_df):
        """
        Integra novos dados ao DataFrame existente.
        """
        if new_df.empty:
            return current_df
        
        combined_df = pd.concat([current_df, new_df], ignore_index=True)
        # Remove duplicatas com base na coluna 'Concurso' e mantém a última ocorrência (a mais recente)
        combined_df = combined_df.drop_duplicates(subset=['Concurso'], keep='last')
        
        # Ordena por 'Data' e 'Concurso' para garantir a ordem cronológica
        combined_df = combined_df.sort_values(by=['Data', 'Concurso']).reset_index(drop=True)

        # Garante que a coluna 'Resultado' seja uma lista de inteiros
        # Aplica a função apenas se a coluna existir e não for já do tipo lista de inteiros
        if 'Resultado' in combined_df.columns:
            combined_df['Resultado'] = combined_df['Resultado'].apply(
                lambda x: sorted([int(n) for n in re.findall(r'\d+', str(x)) if n.strip()]) if isinstance(x, (list, str)) else x
            )
            # Filtra linhas onde 'Resultado' não pôde ser convertido para lista de 6 inteiros
            initial_len = len(combined_df)
            combined_df = combined_df[combined_df['Resultado'].apply(lambda x: isinstance(x, list) and len(x) == 6 and all(isinstance(i, int) for i in x))].copy() # .copy() para evitar SettingWithCopyWarning
            if len(combined_df) < initial_len:
                logging.warning(f"Foram removidas {initial_len - len(combined_df)} linhas com formato de 'Resultado' inválido durante a integração.")
        
        logging.info(f"Novos dados integrados. Tamanho total do DataFrame: {len(combined_df)}.")
        return combined_df

