# [ENCODING FIX] forca stdout/stderr em UTF-8 — sem isto, print("✅"/"❌") estoura
# com UnicodeEncodeError no cp1252 do Windows e mascara sucesso como "erro ao salvar".
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import datetime
import glob
import time
from wsgiref import headers
import pandas
import pandas as pd
import os
# [BUG-4 FIX] import condicional — sem pywin32 (fora do Windows ou Excel nao instalado),
# as funcoes que usam Excel COM ficam desabilitadas; o resto do pipeline continua.
try:
    import win32com.client as win32
    _HAS_WIN32 = True
except ImportError:
    win32 = None
    _HAS_WIN32 = False
from openpyxl import load_workbook, Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter # Para trabalhar com nomes de colunas (A, B, Z, etc.)
# (import unificado acima)
from openpyxl.utils.dataframe import dataframe_to_rows
import numpy as np #
from sklearn.linear_model import LinearRegression, Ridge, Lasso, PoissonRegressor
from sklearn.ensemble import RandomForestRegressor
import xgboost as xgb
from sklearn.preprocessing import StandardScaler # Para escalar features se necessário
import warnings
from copy import copy
import re # Adicione esta linha no início do seu script, se ainda não estiver lá
import logging # Adicione esta linha!
# (import unificado acima)
import openpyxl # Para openpyxl.load_workbook
from sklearn.metrics import mean_squared_error, r2_score 
from sklearn.model_selection import train_test_split
from openpyxl.utils import get_column_letter, column_index_from_string
import math
import datetime
from datetime import datetime
# MANTÉM TODOS OS IMPORTS ANTERIORES
from openpyxl.utils import get_column_letter
from openpyxl.styles import Alignment

# === [FIX_NAN] Helpers de conversão segura (gerado por corrigir_int_nan_supercalculos.py) ===
def _safe_int(valor, default=0):
    """Converte para int, devolvendo default se NaN/None/string vazia."""
    try:
        import math
        if valor is None:
            return default
        if isinstance(valor, float) and math.isnan(valor):
            return default
        if isinstance(valor, str) and not valor.strip():
            return default
        return int(float(valor))
    except (ValueError, TypeError):
        return default

def _safe_float(valor, default=0.0):
    """Converte para float, devolvendo default se NaN/None/string vazia."""
    try:
        import math
        if valor is None:
            return default
        if isinstance(valor, float) and math.isnan(valor):
            return default
        if isinstance(valor, str) and not valor.strip():
            return default
        return float(valor)
    except (ValueError, TypeError):
        return default
# === [FIX_NAN] fim ===




# --- Constantes (Certifique-se de que estas estão definidas globalmente no seu script) ---
CAMINHO_ARQUIVO_ORIGEM = os.path.join("dados_sena", "historico_mega_sena.xlsx")
ARQUIVO_SAIDA = os.path.join("dados_sena", "saida_tratada.xlsx")
ABA_ORIGINAL_INPUT = "Sheet1"
ABA_COPIA_PARA_SAIDA = "MegasenaEpreCal"
ABA_PROCESSADA_NOVA = "Numeros"

# Defina esta constante no início do seu script, junto com as outras constantes
ARQUIVO_ORIGEM_ANALISE_MEGA_SENA = os.path.join("dados_sena", "analise_mega_sena.xlsx")
ABA_ORIGEM_ANALISE_MEGA_SENA = "Analise_Por_Concurso"
NOVA_ABA_ANALISE_POR_CONCURSO = "Analise_Por_Concurso" # Nome da nova aba no arquivo de saída

diretorio_dados = 'dados_sena' # Mantenha seu diretório de dados

caminho_origem = ARQUIVO_ORIGEM_ANALISE_MEGA_SENA
caminho_destino = ARQUIVO_SAIDA 

dezena_probabilities = {}  # ou None se preferir inicializar vazio


# --- Classe ExcelMegaSenaProcessor ---
class ExcelMegaSenaProcessor:
    def __init__(self):
        self.caminho_entrada = os.path.join("dados_sena", "historico_mega_sena.xlsx")
        self.caminho_destino= os.path.join("dados_sena", "saida_tratada.xlsx")
        self.nome_aba_entrada = None
        self.nome_aba_saida_processada = None
        self.df_original = None
        self.df_tratado = None

    def carregar_dados(self):
        if not os.path.exists(self.caminho_entrada):
            raise FileNotFoundError(f"Arquivo não encontrado: {self.caminho_entrada}")

        if self.nome_aba_entrada is None:
            todas_abas = pd.read_excel(self.caminho_entrada, sheet_name=None)
            primeira_aba = list(todas_abas.keys())[0]
            self.df_original = todas_abas[primeira_aba]
            print(f"[✔] Arquivo carregado da aba (primeira encontrada): {primeira_aba}")
        else:
            self.df_original = pd.read_excel(self.caminho_entrada, sheet_name=self.nome_aba_entrada)
            print(f"[✔] Arquivo carregado da aba: {self.nome_aba_entrada}")

        print(f"[✔] Colunas encontradas: {list(self.df_original.columns)}")

    def processar_dados(self):
        colunas_usar = ['Concurso', 'Data Sorteio', 'Números Sorteados']
        for col in colunas_usar:
            if col not in self.df_original.columns:
                raise ValueError(f"Coluna esperada '{col}' não encontrada no arquivo de entrada.")

        df = self.df_original[colunas_usar].copy()

        numeros_separados = df['Números Sorteados'].astype(str).str.replace(' ', '').str.split(',', expand=True)
        numeros_separados.columns = [f'Número {i+1}' for i in range(numeros_separados.shape[1])]

        self.df_tratado = pd.concat([df.drop(columns=['Números Sorteados']), numeros_separados], axis=1)
        print("[✔] Dados processados: coluna 'Números Sorteados' dividida em colunas separadas.")

    def salvar_dados(self):
        if self.df_tratado is None:
            print("[❗] Nenhum dado processado para salvar.")
            return

        max_retries = 5
        for attempt in range(max_retries):
            try:
                wb = load_workbook(self.caminho_destino)

                if self.nome_aba_saida_processada in wb.sheetnames:
                    ws = wb[self.nome_aba_saida_processada]
                    for row in ws.iter_rows():
                        for cell in row:
                            cell.value = None
                    print(f"[✔] Aba '{self.nome_aba_saida_processada}' encontrada. Conteúdo será sobrescrito.")
                else:
                    ws = wb.create_sheet(self.nome_aba_saida_processada)
                    print(f"[✔] Criada nova aba para dados processados: '{self.nome_aba_saida_processada}'.")

                start_col_index = 26
                
                for col_idx_df, column_name in enumerate(self.df_tratado.columns):
                    excel_col_index = start_col_index + col_idx_df
                    cell = ws.cell(row=1, column=excel_col_index, value=column_name)
                    cell.font = Font(bold=True)
                    cell.alignment = Alignment(horizontal='center')
                
                for row_idx_df, row_data in enumerate(self.df_tratado.itertuples(index=False), 2):
                    for col_idx_df, value in enumerate(row_data):
                        excel_col_index = start_col_index + col_idx_df
                        ws.cell(row=row_idx_df, column=excel_col_index, value=value)

                wb.save(self.caminho_destino)
                print(f"[✔] Dados processados salvos na aba '{self.nome_aba_saida_processada}' do arquivo: {self.caminho_destino}")
                return

            except PermissionError as pe:
                print(f"[❌] Permissão negada ao salvar dados processados (tentativa {attempt+1}/{max_retries}): {pe}")
                if attempt < max_retries - 1:
                    time.sleep(1)
                else:
                    raise
            except FileNotFoundError:
                print(f"[❌] Erro: Arquivo de saída '{self.caminho_destino}' não encontrado. Ele deveria ter sido criado.")
                return
            except Exception as e:
                print(f"[❌] Erro inesperado ao salvar dados processados: {e}")
                raise

    def executar(self):
        try:
            self.carregar_dados()
            self.processar_dados()
            self.salvar_dados()
            print("[✅] Processamento e salvamento de dados processados completo com sucesso.")
        except Exception as e:
            print(f"[❌] Erro no processo: {e}")

# --- Função de Cópia de Aba ---
# --- Função para verificar e fechar arquivos Excel (mantida) ---
def fechar_arquivo_excel_se_aberto(caminho_arquivo: str):
    """
    Tenta fechar um arquivo Excel específico se ele estiver aberto, sem salvar.
    Usa a interface COM para isso, o que requer pywin32.
    """
    try:
        excel_app = win32com.client.Dispatch("Excel.Application")
        excel_app.Visible = False # Oculta o Excel enquanto tenta fechar

        # Tenta iterar sobre todas as pastas de trabalho abertas
        for wb in excel_app.Workbooks:
            if os.path.abspath(wb.FullName) == os.path.abspath(caminho_arquivo):
                print(f"[❗] Arquivo '{os.path.basename(caminho_arquivo)}' detectado como aberto.")
                wb.Close(SaveChanges=False) # Fecha sem salvar
                print(f"[✔] Arquivo '{os.path.basename(caminho_arquivo)}' fechado com sucesso (sem salvar).")
                return True
        return False # Arquivo não encontrado ou não estava aberto
    except Exception as e:
        # Se o Excel não estiver em execução ou ocorrer outro erro COM
        # print(f"Aviso: Não foi possível interagir com o Excel para fechar o arquivo: {e}")
        return False

# --- Função para copiar uma aba entre planilhas (CORRIGIDA NA INTERAÇÃO ANTERIOR) ---
def copiar_aba_entre_planilhas(
    caminho_origem: str,
    nome_aba_origem: str,
    caminho_destino: str,
    nome_aba_destino: str, # Embora presente, este parâmetro não é usado na lógica de criação/remoção e pode ser ignorado no contexto do nome da aba de destino
    nome_novo_aba: str # Este é o argumento que está faltando
):
    """
    Copia uma aba completa (valores, estilos, mesclagens) de uma planilha para outra.
    Se a aba de destino já existir no arquivo de destino, ela é recriada.
    """
    try:
        # Carregar pasta de trabalho e aba de origem
        wb_origem = load_workbook(caminho_origem)
        ws_origem = wb_origem[nome_aba_origem]
    except (FileNotFoundError, KeyError) as e:
        print(f"Erro: O arquivo '{caminho_origem}' ou a aba '{nome_aba_origem}' não foi encontrada. {e}")
        return False

    try:
        # Carregar pasta de trabalho de destino ou criar se não existir
        wb_destino = load_workbook(caminho_destino)
    except FileNotFoundError:
        print(f"Aviso: O arquivo de destino '{caminho_destino}' não existe. Será criado um novo.")
        wb_destino = Workbook()
        # Remove a folha padrão 'Sheet' se foi criada automaticamente
        if 'Sheet' in wb_destino.sheetnames:
            del wb_destino['Sheet']

    # Verificar se a aba de destino já existe, se sim, removê-la
    if nome_novo_aba in wb_destino.sheetnames:
        # Usar o índice para garantir que a aba correta seja removida
        idx_to_remove = wb_destino.sheetnames.index(nome_novo_aba)
        wb_destino.remove(wb_destino[nome_novo_aba])
        print(f"Aba '{nome_novo_aba}' existente removida para recriação.")
    
    # Criar a nova aba de destino na primeira posição
    ws_destino = wb_destino.create_sheet(nome_novo_aba, 0)

    # Obter as dimensões reais da aba de origem
    max_row_origem = ws_origem.max_row
    max_col_origem = ws_origem.max_column

    print(f"Copiando dados da aba '{nome_aba_origem}' (linhas: {max_row_origem}, colunas: {max_col_origem}) para '{nome_novo_aba}'...")

    # Copiar valores de células e estilos da origem para o destino
    for r_idx in range(1, max_row_origem + 1):
        for c_idx in range(1, max_col_origem + 1):
            source_cell = ws_origem.cell(row=r_idx, column=c_idx)
            target_cell = ws_destino.cell(row=r_idx, column=c_idx)
            
            target_cell.value = source_cell.value
            
            # Copiar estilos (fonte, alinhamento, borda, preenchimento, formato numérico)
            if source_cell.has_style:
                target_cell.font = copy(source_cell.font)
                target_cell.alignment = copy(source_cell.alignment)
                target_cell.border = copy(source_cell.border)
                target_cell.fill = copy(source_cell.fill)
                target_cell.number_format = copy(source_cell.number_format)
            
    # Copiar as células mescladas da origem para o destino
    for merged_range in ws_origem.merged_cells.ranges:
        ws_destino.merge_cells(str(merged_range))

    try:
        wb_destino.save(caminho_destino)
        print(f"✅ Aba '{nome_aba_origem}' copiada com sucesso para '{nome_novo_aba}' em '{caminho_destino}'.")
        return True
    except Exception as e:
        print(f"Erro ao salvar o arquivo '{caminho_destino}': {e}")
        return False

# --- Constantes para configuração ---
# (Já definidas acima, mas mantidas aqui para clareza se o script for muito longo)
# CAMINHO_ARQUIVO_ORIGEM = os.path.join("dados_sena", "historico_mega_sena.xlsx")
# ARQUIVO_SAIDA = os.path.join("dados_sena", "saida_tratada.xlsx")
# ABA_ORIGINAL_INPUT = "Sheet1"
# ABA_COPIA_PARA_SAIDA = "MegasenaEpreCal"
# ABA_PROCESSADA_NOVA = "Numeros"

# --- Funções de Controle de Excel (win32com.client) ---

def aplicar_configuracoes_excel(caminho_arquivo: str, nome_aba: str):
    """
    Aplica configurações como largura de coluna, altura de linha e formato de texto.
    Esta função precisa do Excel estar instalado e usa a biblioteca win32com.client.
    """
    print(f"\n--- Aplicando configurações de Excel na aba '{nome_aba}' de '{caminho_arquivo}' ---")
    
    max_retries = 5
    for attempt in range(max_retries):
        excel_app = None
        workbook = None
        try:
            excel_app = win32.Dispatch("Excel.Application")
            excel_app.Visible = False
            excel_app.DisplayAlerts = False

            workbook = excel_app.Workbooks.Open(os.path.abspath(caminho_arquivo))
            sheet = workbook.Sheets(nome_aba)

            if nome_aba == ABA_PROCESSADA_NOVA:
                num_cols_df_processed = 9
                for i in range(26, 26 + num_cols_df_processed):
                    col_letter = get_column_letter(i)
                    sheet.Columns(col_letter).AutoFit()
                
                for i in range(29, 29 + 6):
                    col_letter = get_column_letter(i)
                    sheet.Columns(col_letter).NumberFormat = '@'
                print(f"[✔] Largura e formato de colunas ajustados para dados processados na aba '{nome_aba}'.")

            elif nome_aba == ABA_COPIA_PARA_SAIDA:
                sheet.Columns("A:C").AutoFit()
                sheet.Columns("C").NumberFormat = '@'
                
                # AQUI É ONDE VAMOS GARANTIR A FORMATAÇÃO DA COLUNA AH NA ABA 'MegasenaEpreCal'
                col_ah_letter = get_column_letter(34) # AH é a 34ª coluna
                sheet.Columns(col_ah_letter).AutoFit()
                # sheet.Columns(col_ah_letter).HorizontalAlignment = win32.constants.xlLeft
                # sheet.Columns(col_ah_letter).HorizontalAlignment = excel_app.constants.xlLeft
                sheet.Columns(col_ah_letter).HorizontalAlignment = -4131 # Valor numérico para xlLeft
                print(f"[✔] Largura e formato de colunas ajustados na aba '{nome_aba}' (incluindo AH).")

            sheet.Rows(1).RowHeight = 25
            sheet.Rows("2:" + str(sheet.UsedRange.Rows.Count)).RowHeight = 20
            print(f"[✔] Altura de linhas ajustada na aba '{nome_aba}'.")

            workbook.Save()
            workbook.Close(False)
            excel_app.Quit()
            print(f"[✅] Configurações aplicadas com sucesso para a aba '{nome_aba}'.")
            return

        except Exception as e:
            print(f"[❌] Erro ao aplicar configurações do Excel para a aba '{nome_aba}' (tentativa {attempt+1}/{max_retries}): {e}")
            if excel_app:
                try:
                    if workbook:
                        workbook.Close(False)
                    excel_app.Quit()
                except:
                    pass
            if attempt < max_retries - 1:
                time.sleep(1)
            else:
                raise

def verificar_e_fechar_excel(caminho_arquivo: str):
    """
    Verifica se o arquivo Excel está aberto e tenta forçar o fechamento sem salvar.
    Inclui retries e tratamento de erro mais robusto.
    """
    print(f"\n--- Verificando e tentando fechar '{caminho_arquivo}' se estiver aberto ---")
    abs_path = os.path.abspath(caminho_arquivo)
    
    max_retries = 5
    for attempt in range(max_retries):
        excel_app = None
        try:
            excel_app = win32.Dispatch("Excel.Application")
            found_workbook = False
            for wb in excel_app.Workbooks:
                if wb.FullName.lower() == abs_path.lower():
                    print(f"[❗] Arquivo '{os.path.basename(caminho_arquivo)}' detectado como aberto (tentativa {attempt+1}/{max_retries}).")
                    try:
                        wb.Saved = True
                        wb.Close(False)
                        print(f"[✔] Arquivo '{os.path.basename(caminho_arquivo)}' fechado com sucesso (sem salvar).")
                        found_workbook = True
                        break 
                    except Exception as close_error:
                        print(f"[❌] Erro ao tentar fechar o arquivo: {close_error}")
                        if attempt < max_retries - 1:
                            time.sleep(1)
                            continue
                        else:
                            raise
            
            if not found_workbook:
                print(f"[i] Arquivo '{os.path.basename(caminho_arquivo)}' não está aberto pelo Excel.")
                
            excel_app.Quit()
            return

        except Exception as e:
            print(f"[i] Não foi possível interagir com o Excel (tentativa {attempt+1}/{max_retries}): {e}")
            if excel_app:
                try: excel_app.Quit()
                except: pass
            if attempt < max_retries - 1:
                time.sleep(1)
            else:
                print(f"[❌] Não foi possível fechar o arquivo '{os.path.basename(caminho_arquivo)}' automaticamente. Por favor, feche-o manualmente e execute o script novamente.")
                raise RuntimeError(f"Não foi possível fechar o arquivo Excel. Erro: {e}")
            

# --- Funções de Orquestração para o `main` ---
def preparar_ambiente():
    """Garante que a pasta e o arquivo de entrada de exemplo existam."""
    if not os.path.exists("dados_sena"):
        os.makedirs("dados_sena")
        print("[i] Pasta 'dados_sena' criada.")

    if not os.path.exists(CAMINHO_ARQUIVO_ORIGEM):
        print(f"[!] O arquivo de entrada '{CAMINHO_ARQUIVO_ORIGEM}' não existe. Criando um de exemplo...")
        ex_wb = Workbook()
        ex_ws = ex_wb.active
        ex_ws.title = ABA_ORIGINAL_INPUT
        ex_ws['A1'] = 'Concurso'
        ex_ws['B1'] = 'Data Sorteio'
        ex_ws['C1'] = 'Números Sorteados'
        ex_ws['A2'] = 2736
        ex_ws['B2'] = '10/06/2024'
        ex_ws['C2'] = '01,05,10,20,30,40'
        ex_ws['A3'] = 2737
        ex_ws['B3'] = '12/06/2024'
        ex_ws['C3'] = '02,12,22,32,42,52'
        
        # Adiciona mais alguns concursos para ter um histórico para a probabilidade condicional
        for i in range(4, 100):
            ex_ws[f'A{i}'] = 2736 + i - 1
            ex_ws[f'B{i}'] = f'{i%28+1}/{i%12+1}/2024'
            ex_ws[f'C{i}'] = f'{i%60+1},{ (i+5)%60+1},{ (i+10)%60+1},{ (i+15)%60+1},{ (i+20)%60+1},{ (i+25)%60+1}'

        ex_wb.save(CAMINHO_ARQUIVO_ORIGEM)
        print(f"[✔] Arquivo de exemplo '{CAMINHO_ARQUIVO_ORIGEM}' criado com dados de teste (maior histórico).")

def executar_copia_e_processamento():
    """Cria o arquivo de saída, copia a aba original e processa os dados."""
    if not os.path.exists(ARQUIVO_SAIDA):
        wb_initial = Workbook()
        wb_initial.save(ARQUIVO_SAIDA)
        print(f"[i] Arquivo de saída '{ARQUIVO_SAIDA}' criado vazio para iniciar.")

    print(f"\n--- Iniciando Cópia da aba '{ABA_ORIGINAL_INPUT}' para '{ABA_COPIA_PARA_SAIDA}' ---")
    copiar_aba_entre_planilhas(
        CAMINHO_ARQUIVO_ORIGEM,  # 1º: caminho_origem (ok)
        ABA_ORIGINAL_INPUT,      # 2º: nome_aba_origem (o nome da aba a ser copiada do arquivo de origem)
        ARQUIVO_SAIDA,           # 3º: caminho_destino (o caminho do arquivo onde a aba será copiada)
        ABA_COPIA_PARA_SAIDA,    # 4º: nome_aba_destino (este parâmetro é redundante na função atual, mas precisa ser preenchido, pode ser o mesmo que nome_novo_aba)
        ABA_COPIA_PARA_SAIDA     # 5º: nome_novo_aba (o nome que a nova aba terá no arquivo de destino)
    )

    print(f"\n--- Iniciando Processamento de Dados para a aba '{ABA_PROCESSADA_NOVA}' ---")
    processor = ExcelMegaSenaProcessor()
    processor.caminho_entrada = CAMINHO_ARQUIVO_ORIGEM
    processor.caminho_destino= ARQUIVO_SAIDA
    processor.nome_aba_entrada = ABA_ORIGINAL_INPUT
    processor.nome_aba_saida_processada = ABA_PROCESSADA_NOVA
    processor.executar()

    print(f"\n--- Movendo a aba '{ABA_PROCESSADA_NOVA}' para a primeira posição ---")
    max_retries = 5
    for attempt in range(max_retries):
        try:
            wb_final = load_workbook(ARQUIVO_SAIDA)
            sheet_names = wb_final.sheetnames
            current_index_of_numeros = sheet_names.index(ABA_PROCESSADA_NOVA)
            
            wb_final.move_sheet(wb_final[ABA_PROCESSADA_NOVA], offset=0 - current_index_of_numeros)

            wb_final.save(ARQUIVO_SAIDA)
            print(f"[✔] Aba '{ABA_PROCESSADA_NOVA}' movida para a primeira posição.")
            return
        except PermissionError as pe:
            print(f"[❌] Permissão negada ao mover aba (tentativa {attempt+1}/{max_retries}): {pe}")
            if attempt < max_retries - 1:
                time.sleep(1)
            else:
                raise
        except Exception as e:
            print(f"[❌] Erro ao mover a aba: {e}")
            raise


def adicionar_formatacao_manual_e_aplicar_configuracoes():
    """Adiciona dados e formatação manual e aplica configurações gerais ao Excel."""
    print(f"\n--- Adicionando dados e formatação manual na aba '{ABA_PROCESSADA_NOVA}' ---")
    try:
        wb_manual = load_workbook(ARQUIVO_SAIDA)
        ws_manual = wb_manual[ABA_PROCESSADA_NOVA]

        # Inicia a escrita manual abaixo dos dados processados (que começam em Z1)
        # ws_manual.max_row pega a última linha com dados em QUALQUER COLUNA.
        # Se os dados estão em Z, pode ser que as colunas anteriores estejam vazias e max_row seja 1.
        # Precisamos de uma lógica que considere onde os dados processados realmente terminam.
        # Os dados do DF terminam na coluna 'Z + num_cols_processadas - 1'
        # e na linha `df_tratado.shape[0] + 1` (contando cabeçalho)
        
        # Para ser seguro, vamos usar uma linha de início fixa, ou calcular baseada no df_tratado
        # do ExcelMegaSenaProcessor se for possível compartilhar essa informação.
        # Por enquanto, vou assumir uma linha de início fixa razoável ou calcular.
        
        # Determine a última linha preenchida na coluna Z ou a coluna de maior extensão do DF
        last_row_with_data_in_z_column = ws_manual.max_row # Isso pode não ser preciso se a coluna Z for vazia
                                                           # e outras colunas tiverem dados.

        # Uma forma mais robusta é encontrar a última linha com dados na coluna mais à direita do DF
        # Assumindo 9 colunas do DF tratado
        max_col_processed_data_idx = 26 + 9 -1 # Coluna Z + 8 = BH
        
        # Iterar sobre as células na coluna mais à direita do DF para encontrar a última linha real.
        actual_last_row = 0
        for r_idx in range(1, ws_manual.max_row + 1):
            if ws_manual.cell(row=r_idx, column=max_col_processed_data_idx).value is not None:
                actual_last_row = r_idx
        
        # Começa 2 linhas abaixo da última linha real com dados processados
        start_row_manual_data = actual_last_row + 2 if actual_last_row > 0 else 10 # Garante que não comece na linha 1 ou 2 se estiver vazio.

        # Exemplo: Adicionar "TESTE MANUAL" na célula Z (start_col_index) na linha calculada
        manual_cell_col = 26 # Coluna Z
        ws_manual.cell(row=start_row_manual_data, column=manual_cell_col, value="TESTE MANUAL")
        manual_cell = ws_manual.cell(row=start_row_manual_data, column=manual_cell_col)
        manual_cell.font = Font(name='Arial', size=14, bold=True, italic=True, color="FF0000") # Vermelho
        manual_cell.alignment = Alignment(horizontal='center', vertical='center')
        manual_cell.fill = PatternFill(start_color="FFFFCC", end_color="FFFFCC", fill_type="solid") # Fundo amarelo claro

        # Exemplo: Preencher 10 células da linha 'start_row_manual_data + 1' com '1' a partir da coluna Z
        for i in range(0, 10): # Começa na coluna Z (0) e vai até Z+9
            cell_to_fill = ws_manual.cell(row=start_row_manual_data + 1, column=manual_cell_col + i)
            cell_to_fill.value = 1
            cell_to_fill.font = Font(bold=True)
            cell_to_fill.alignment = Alignment(horizontal='center')
            cell_to_fill.border = Border(left=Side(style='thin'), right=Side(style='thin'), 
                                           top=Side(style='thin'), bottom=Side(style='thin'))

        # Exemplo: Adicionar uma linha com mais dados na linha 'start_row_manual_data + 3' a partir da coluna Z
        ws_manual.cell(row=start_row_manual_data + 3, column=manual_cell_col, value="NOVA ENTRADA")
        ws_manual.cell(row=start_row_manual_data + 3, column=manual_cell_col + 1, value="25/12/2025")
        ws_manual.cell(row=start_row_manual_data + 3, column=manual_cell_col + 2, value="11,22,33,44,55,60")
        for col_offset in range(3): # Colunas Z, AA, AB
            ws_manual.cell(row=start_row_manual_data + 3, column=manual_cell_col + col_offset).font = Font(color="0000FF") # Azul

        wb_manual.save(ARQUIVO_SAIDA)
        print(f"[✔] Dados e formatação adicionados manualmente na aba '{ABA_PROCESSADA_NOVA}'.")

    except Exception as e:
        print(f"[❌] Erro ao adicionar dados e formatar manualmente: {e}")
    
    # --- Aplica as configurações gerais do Excel (largura, altura, formato) ---
    aplicar_configuracoes_excel(ARQUIVO_SAIDA, ABA_PROCESSADA_NOVA)
    aplicar_configuracoes_excel(ARQUIVO_SAIDA, ABA_COPIA_PARA_SAIDA)

#-----------------------------------------------------------------------------------------------
# Corrigido: Teste probabilidade na coluna AH da ABA 'MegasenaEpreCal'
def analisar_e_escrever_probabilidades():
    """
    Lê os números sorteados da aba 'MegasenaEpreCal', calcula e escreve a probabilidade
    de cada número e a probabilidade condicional para o concurso seguinte,
    formatando os resultados na coluna AH da aba 'MegasenaEpreCal'.
    """
    print(f"\n--- Iniciando Análise e Escrita de Probabilidades ---")
    
    max_retries = 5
    for attempt in range(max_retries):
        try:
            # --- Parte 1: Ler e Processar os Dados da aba 'MegasenaEpreCal' para análise ---
            wb_data = load_workbook(ARQUIVO_SAIDA)
            if ABA_COPIA_PARA_SAIDA not in wb_data.sheetnames:
                raise ValueError(f"Aba '{ABA_COPIA_PARA_SAIDA}' não encontrada no arquivo '{ARQUIVO_SAIDA}'. "
                                 "Verifique se a cópia da aba original foi feita corretamente.")

            ws_data = wb_data[ABA_COPIA_PARA_SAIDA]

            header = [cell.value for cell in ws_data[1]]
            try:
                concurso_col_idx = header.index('Concurso') + 1
                numeros_sorteados_col_idx = header.index('Números Sorteados') + 1
            except ValueError as ve:
                raise ValueError(f"Colunas essenciais ('Concurso' ou 'Números Sorteados') não encontradas na aba '{ABA_COPIA_PARA_SAIDA}'. Detalhes: {ve}")

            data_for_analysis = []
            # Vamos armazenar também a linha original para a escrita posterior
            for row_idx in range(2, ws_data.max_row + 1):
                concurso = ws_data.cell(row=row_idx, column=concurso_col_idx).value
                numeros_str = ws_data.cell(row=row_idx, column=numeros_sorteados_col_idx).value
                
                if concurso is None or numeros_str is None:
                    continue
                
                try:
                    numeros = [int(n.strip()) for n in str(numeros_str).split(',')]
                    if len(numeros) == 6:
                        data_for_analysis.append({'Concurso': int(concurso), 'Numeros': numeros, 'Original_Row_Idx': row_idx})
                    else:
                        print(f"[⚠️] Aviso: Concurso {concurso} na aba '{ABA_COPIA_PARA_SAIDA}' tem {len(numeros)} números, esperado 6. Pulando análise para este concurso.")
                except (ValueError, TypeError) as e:
                    print(f"[⚠️] Aviso: Erro ao processar números '{numeros_str}' no concurso {concurso}. Detalhes: {e}. Pulando.")

            df_analise = pd.DataFrame(data_for_analysis)
            if df_analise.empty:
                print("[❗] Não há dados válidos de concursos e números sorteados para análise. Verifique o arquivo de origem.")
                return

            df_analise.set_index('Concurso', inplace=True)
            df_analise.sort_index(inplace=True) 

            # --- Parte 2: Calcular a Frequência Total dos Números ---
            todos_numeros_sorteados_flat = []
            for numeros_list in df_analise['Numeros']:
                todos_numeros_sorteados_flat.extend(numeros_list)
            
            frequencia_numeros = pd.Series(todos_numeros_sorteados_flat).value_counts().sort_index()
            total_sorteios_de_numeros = frequencia_numeros.sum()

            # --- Parte 3: Escrever as Probabilidades na aba 'MegasenaEpreCal' (coluna AH) ---
            # O objeto wb_data já está carregado com o arquivo de saída
            # e ws_data já é a aba 'MegasenaEpreCal'.
            ws_output = ws_data # AGORA ws_output APONTA PARA A ABA CORRETA!

            coluna_ah_index = 34 # AH é a 34ª coluna
            ws_output.cell(row=1, column=coluna_ah_index, value="Probabilidades").font = Font(bold=True)

            for concurso_num, row_data in df_analise.iterrows():
                numeros_concurso_atual = row_data['Numeros']
                # Usar a linha original salva no DataFrame
                target_row_in_sheet = row_data['Original_Row_Idx'] 

                resultados_probabilidade = []

                for numero in numeros_concurso_atual:
                    prob_individual = (frequencia_numeros.get(numero, 0) / total_sorteios_de_numeros) * 100 if total_sorteios_de_numeros > 0 else 0
                    resultados_probabilidade.append(f"{numero},{prob_individual:.2f}%")

                if concurso_num > df_analise.index.min():
                    try:
                        numeros_anterior = df_analise.loc[concurso_num - 1, 'Numeros']
                    except KeyError:
                        numeros_anterior = None

                    if numeros_anterior:
                        prob_condicional_resultados = []
                        for num_atual in numeros_concurso_atual:
                            if num_atual in numeros_anterior:
                                prob_recorrencia = (frequencia_numeros.get(num_atual, 0) / total_sorteios_de_numeros) * 100 if total_sorteios_de_numeros > 0 else 0
                                prob_condicional_resultados.append(f"{num_atual},Recorrência:{prob_recorrencia:.2f}%")
                            else:
                                prob_novo = (frequencia_numeros.get(num_atual, 0) / total_sorteios_de_numeros) * 100 if total_sorteios_de_numeros > 0 else 0
                                prob_condicional_resultados.append(f"{num_atual},Novo:{prob_novo:.2f}%")
                        
                        if prob_condicional_resultados:
                            resultados_probabilidade.append(" | Condicional: " + " ".join(prob_condicional_resultados))
                    else:
                        print(f"[❗] Aviso: Números do concurso anterior {concurso_num - 1} não encontrados no histórico para o concurso {concurso_num}. Pulando comparação condicional.")

                # Escreve na coluna AH da linha correspondente na aba 'MegasenaEpreCal'
                ws_output.cell(row=target_row_in_sheet, column=coluna_ah_index, value=f"[{' '.join(resultados_probabilidade)}]")
            
            wb_data.save(ARQUIVO_SAIDA) # Salva o workbook que contém a aba 'MegasenaEpreCal'
            print(f"[✅] Análise de probabilidades concluída e salva na coluna AH da aba '{ABA_COPIA_PARA_SAIDA}'.")
            return

        except PermissionError as pe:
            print(f"[❌] Permissão negada ao analisar e escrever probabilidades (tentativa {attempt+1}/{max_retries}): {pe}")
            if attempt < max_retries - 1:
                time.sleep(1)
            else:
                raise
        except Exception as e:
            print(f"[❌] Erro inesperado ao analisar e escrever probabilidades: {e}")
            raise

def calcular_e_escrever_prob_ultimos_2_jogos():
    """
    Calcula e escreve a probabilidade dos números com base nos últimos 2 jogos
    na coluna AI da aba 'MegasenaEpreCal'.
    """
    print(f"\n--- Iniciando Análise e Escrita de Probabilidades (Últimos 2 Jogos) ---")
    
    max_retries = 5
    for attempt in range(max_retries):
        try:
            wb_data = load_workbook(ARQUIVO_SAIDA)
            if ABA_COPIA_PARA_SAIDA not in wb_data.sheetnames:
                raise ValueError(f"Aba '{ABA_COPIA_PARA_SAIDA}' não encontrada no arquivo '{ARQUIVO_SAIDA}'.")

            ws_data = wb_data[ABA_COPIA_PARA_SAIDA]
            ws_output = ws_data # Atingir a mesma aba

            header = [cell.value for cell in ws_data[1]]
            try:
                concurso_col_idx = header.index('Concurso') + 1
                numeros_sorteados_col_idx = header.index('Números Sorteados') + 1
            except ValueError as ve:
                raise ValueError(f"Colunas essenciais ('Concurso' ou 'Números Sorteados') não encontradas na aba '{ABA_COPIA_PARA_SAIDA}'. Detalhes: {ve}")

            data_for_analysis = []
            for row_idx in range(2, ws_data.max_row + 1):
                concurso = ws_data.cell(row=row_idx, column=concurso_col_idx).value
                numeros_str = ws_data.cell(row=row_idx, column=numeros_sorteados_col_idx).value
                
                if concurso is None or numeros_str is None:
                    continue
                
                try:
                    numeros = [int(n.strip()) for n in str(numeros_str).split(',')]
                    if len(numeros) == 6:
                        data_for_analysis.append({'Concurso': int(concurso), 'Numeros': numeros, 'Original_Row_Idx': row_idx})
                    else:
                        print(f"[⚠️] Aviso: Concurso {concurso} tem {len(numeros)} números, esperado 6. Pulando para análise de 2 jogos.")
                except (ValueError, TypeError) as e:
                    print(f"[⚠️] Aviso: Erro ao processar números '{numeros_str}' no concurso {concurso}. Detalhes: {e}. Pulando para análise de 2 jogos.")

            df_analise = pd.DataFrame(data_for_analysis)
            if df_analise.empty:
                print("[❗] Não há dados válidos de concursos para análise de 2 jogos. Verifique o arquivo.")
                return

            df_analise.set_index('Concurso', inplace=True)
            df_analise.sort_index(inplace=True) 

            # Coluna AI é a 35ª coluna
            coluna_ai_index = 35 
            ws_output.cell(row=1, column=coluna_ai_index, value="Probabilidade 2 por 2").font = Font(bold=True)

            # Iterar sobre os concursos para calcular e escrever a probabilidade baseada nos 2 últimos
            for i in range(len(df_analise)):
                current_concurso_row = df_analise.iloc[i]
                concurso_num = current_concurso_row.name # Pega o índice 'Concurso'
                target_row_in_sheet = current_concurso_row['Original_Row_Idx']

                # Verificar se há 2 concursos anteriores para análise
                if i >= 1: # Se for o segundo concurso (índice 1) ou posterior
                    # Pega do penúltimo até o atual, garantindo 2
                    recent_history_df = df_analise.iloc[max(0, i-1) : i+1] 
                    
                    todos_numeros_recentes_flat = []
                    for numeros_list in recent_history_df['Numeros']:
                        todos_numeros_recentes_flat.extend(numeros_list)
                    
                    if not todos_numeros_recentes_flat: # Evitar divisão por zero se não houver números
                        resultados_probabilidade = ["N/A"]
                    else:
                        frequencia_recentes = pd.Series(todos_numeros_recentes_flat).value_counts().sort_index()
                        total_sorteios_recentes = frequencia_recentes.sum()
                        
                        resultados_probabilidade = []
                        for numero in current_concurso_row['Numeros']:
                            prob = (frequencia_recentes.get(numero, 0) / total_sorteios_recentes) * 100
                            resultados_probabilidade.append(f"{numero},{prob:.2f}%")
                else:
                    resultados_probabilidade = ["N/A"] # Não há histórico suficiente

                ws_output.cell(row=target_row_in_sheet, column=coluna_ai_index, value=f"[{' '.join(resultados_probabilidade)}]")
            
            wb_data.save(ARQUIVO_SAIDA)
            print(f"[✅] Análise de probabilidades (Últimos 2 Jogos) concluída e salva na coluna AI da aba '{ABA_COPIA_PARA_SAIDA}'.")
            return

        except PermissionError as pe:
            print(f"[❌] Permissão negada ao analisar e escrever probabilidades (2 jogos) (tentativa {attempt+1}/{max_retries}): {pe}")
            if attempt < max_retries - 1:
                time.sleep(1)
            else:
                raise
        except Exception as e:
            print(f"[❌] Erro inesperado ao analisar e escrever probabilidades (2 jogos): {e}")
            raise

def calcular_e_escrever_prob_ultimos_5_jogos():
    """
    Calcula e escreve a probabilidade dos números com base nos últimos 5 jogos
    na coluna AJ da aba 'MegasenaEpreCal'.
    """
    print(f"\n--- Iniciando Análise e Escrita de Probabilidades (Últimos 5 Jogos) ---")
    
    max_retries = 5
    for attempt in range(max_retries):
        try:
            wb_data = load_workbook(ARQUIVO_SAIDA)
            if ABA_COPIA_PARA_SAIDA not in wb_data.sheetnames:
                raise ValueError(f"Aba '{ABA_COPIA_PARA_SAIDA}' não encontrada no arquivo '{ARQUIVO_SAIDA}'.")

            ws_data = wb_data[ABA_COPIA_PARA_SAIDA]
            ws_output = ws_data # Atingir a mesma aba

            header = [cell.value for cell in ws_data[1]]
            try:
                concurso_col_idx = header.index('Concurso') + 1
                numeros_sorteados_col_idx = header.index('Números Sorteados') + 1
            except ValueError as ve:
                raise ValueError(f"Colunas essenciais ('Concurso' ou 'Números Sorteados') não encontradas na aba '{ABA_COPIA_PARA_SAIDA}'. Detalhes: {ve}")

            data_for_analysis = []
            for row_idx in range(2, ws_data.max_row + 1):
                concurso = ws_data.cell(row=row_idx, column=concurso_col_idx).value
                numeros_str = ws_data.cell(row=row_idx, column=numeros_sorteados_col_idx).value
                
                if concurso is None or numeros_str is None:
                    continue
                
                try:
                    numeros = [int(n.strip()) for n in str(numeros_str).split(',')]
                    if len(numeros) == 6:
                        data_for_analysis.append({'Concurso': int(concurso), 'Numeros': numeros, 'Original_Row_Idx': row_idx})
                    else:
                        print(f"[⚠️] Aviso: Concurso {concurso} tem {len(numeros)} números, esperado 6. Pulando para análise de 5 jogos.")
                except (ValueError, TypeError) as e:
                    print(f"[⚠️] Aviso: Erro ao processar números '{numeros_str}' no concurso {concurso}. Detalhes: {e}. Pulando para análise de 5 jogos.")

            df_analise = pd.DataFrame(data_for_analysis)
            if df_analise.empty:
                print("[❗] Não há dados válidos de concursos para análise de 5 jogos. Verifique o arquivo.")
                return

            df_analise.set_index('Concurso', inplace=True)
            df_analise.sort_index(inplace=True) 

            # Coluna AJ é a 36ª coluna
            coluna_aj_index = 36 
            ws_output.cell(row=1, column=coluna_aj_index, value="Probabilidade 5 por 5").font = Font(bold=True)

            # Iterar sobre os concursos para calcular e escrever a probabilidade baseada nos 5 últimos
            for i in range(len(df_analise)):
                current_concurso_row = df_analise.iloc[i]
                concurso_num = current_concurso_row.name
                target_row_in_sheet = current_concurso_row['Original_Row_Idx']

                # Verificar se há 5 concursos anteriores para análise
                if i >= 4: # Se for o quinto concurso (índice 4) ou posterior
                    # Pega dos 5 anteriores (incluindo o atual)
                    recent_history_df = df_analise.iloc[max(0, i-4) : i+1] 
                    
                    todos_numeros_recentes_flat = []
                    for numeros_list in recent_history_df['Numeros']:
                        todos_numeros_recentes_flat.extend(numeros_list)
                    
                    if not todos_numeros_recentes_flat:
                        resultados_probabilidade = ["N/A"]
                    else:
                        frequencia_recentes = pd.Series(todos_numeros_recentes_flat).value_counts().sort_index()
                        total_sorteios_recentes = frequencia_recentes.sum()
                        
                        resultados_probabilidade = []
                        for numero in current_concurso_row['Numeros']:
                            prob = (frequencia_recentes.get(numero, 0) / total_sorteios_recentes) * 100
                            resultados_probabilidade.append(f"{numero},{prob:.2f}%")
                else:
                    resultados_probabilidade = ["N/A"] # Não há histórico suficiente

                ws_output.cell(row=target_row_in_sheet, column=coluna_aj_index, value=f"[{' '.join(resultados_probabilidade)}]")
            
            wb_data.save(ARQUIVO_SAIDA)
            print(f"[✅] Análise de probabilidades (Últimos 5 Jogos) concluída e salva na coluna AJ da aba '{ABA_COPIA_PARA_SAIDA}'.")
            return

        except PermissionError as pe:
            print(f"[❌] Permissão negada ao analisar e escrever probabilidades (5 jogos) (tentativa {attempt+1}/{max_retries}): {pe}")
            if attempt < max_retries - 1:
                time.sleep(1)
            else:
                raise
        except Exception as e:
            print(f"[❌] Erro inesperado ao analisar e escrever probabilidades (5 jogos): {e}")
            raise      
# def copiar_colunas_especificas_para_nova_aba():
#     """
#     Copia colunas especificadas da aba 'Analise_Por_Concurso' de 'analise_mega_sena.xlsx'
#     para uma nova aba 'Analise_Por_Concurso' no arquivo de saída.
#     """
#     print(f"\n--- Iniciando Cópia de Colunas Específicas para Nova Aba ---")

#     # Lista das colunas a serem copiadas
#     colunas_para_copiar = [
#         "Concurso", # Geralmente a primeira coluna, sempre bom incluir para referência
#         "Números_Ant_1", "Números_Ant_2", "Números_Ant_3",
#         "Premio_Por_Ganhador_6_acertos", "Premio_Por_Ganhador_5_acertos", "Premio_Por_Ganhador_4_acertos",
#         "Ano", "Mes", "Dia_Semana", "Dia_Mes", "Semana_Ano", "Dia_Ano",
#         "Eh_Feriado", "Proximo_Feriado", "Fase_Lua",
#         "Dezenas_Ausentes",
#         "Qtd_Q1", "Qtd_Q2", "Qtd_Q3", "Qtd_Q4",
#         "Qtd_Dezenas_Coluna1", "Qtd_Dezenas_Coluna2", "Qtd_Dezenas_Coluna3",
#         "Qtd_Dezenas_Coluna4", "Qtd_Dezenas_Coluna5", "Qtd_Dezenas_Coluna6",
#         "Múltiplos de 5",
#         "PCA_Component_1", "PCA_Component_2", "Cluster_PCA", "Cluster_Dezenas"
#     ]

#     max_retries = 5
#     for attempt in range(max_retries):
#         try:
#             # 1. Carregar o arquivo de origem
#             print(f"[⌛] Carregando arquivo de origem '{ARQUIVO_ORIGEM_ANALISE_MEGA_SENA}'...")
#             wb_orig = load_workbook(ARQUIVO_ORIGEM_ANALISE_MEGA_SENA)
#             if ABA_ORIGEM_ANALISE_MEGA_SENA not in wb_orig.sheetnames:
#                 raise ValueError(f"Aba '{ABA_ORIGEM_ANALISE_MEGA_SENA}' não encontrada no arquivo de origem '{ARQUIVO_ORIGEM_ANALISE_MEGA_SENA}'.")
#             ws_orig = wb_orig[ABA_ORIGEM_ANALISE_MEGA_SENA]

#             # 2. Ler os dados da aba de origem para um DataFrame, incluindo o cabeçalho
#             print(f"[⌛] Lendo dados da aba '{ABA_ORIGEM_ANALISE_MEGA_SENA}'...")
#             data = ws_orig.values
#             df_orig = pd.DataFrame(data)
#             header = df_orig.iloc[0]
#             df_orig = df_orig[1:].copy() # Pegar dados a partir da segunda linha
#             df_orig.columns = header # Atribuir a primeira linha como cabeçalho

#             # 3. Selecionar apenas as colunas desejadas
#             print(f"[⌛] Selecionando colunas especificadas: {', '.join(colunas_para_copiar)}...")
#             # Verificar se todas as colunas existem antes de selecionar
#             colunas_existentes = [col for col in colunas_para_copiar if col in df_orig.columns]
#             colunas_faltantes = [col for col in colunas_para_copiar if col not in df_orig.columns]

#             if colunas_faltantes:
#                 print(f"[⚠️] Aviso: As seguintes colunas não foram encontradas no arquivo de origem e serão ignoradas: {', '.join(colunas_faltantes)}")
                
#             if not colunas_existentes:
#                 raise ValueError(f"Nenhuma das colunas especificadas foi encontrada na aba '{ABA_ORIGEM_ANALISE_MEGA_SENA}'.")

#             df_selecionado = df_orig[colunas_existentes].copy()

#             # 4. Carregar o arquivo de saída
#             print(f"[⌛] Carregando arquivo de saída '{ARQUIVO_SAIDA}' para adicionar nova aba...")
#             wb_output = load_workbook(ARQUIVO_SAIDA)

#             # 5. Criar ou selecionar a nova aba no arquivo de saída
#             if NOVA_ABA_ANALISE_POR_CONCURSO in wb_output.sheetnames:
#                 print(f"[❗] Aviso: Aba '{NOVA_ABA_ANALISE_POR_CONCURSO}' já existe. Removendo e recriando.")
#                 wb_output.remove(wb_output[NOVA_ABA_ANALISE_POR_CONCURSO])
            
#             ws_new = wb_output.create_sheet(NOVA_ABA_ANALISE_POR_CONCURSO)
#             print(f"[✔] Nova aba '{NOVA_ABA_ANALISE_POR_CONCURSO}' criada/recriada no arquivo de saída.")

#             # 6. Escrever o DataFrame na nova aba
#             print(f"[⌛] Escrevendo dados na nova aba '{NOVA_ABA_ANALISE_POR_CONCURSO}'...")
#             for r_idx, row in enumerate(dataframe_to_rows(df_selecionado, index=False, header=True)):
#                 ws_new.append(row)
                
#             # Opcional: Ajustar largura das colunas
#             for col in ws_new.columns:
#                 max_length = 0
#                 column = col[0].column_letter # Get the column letter
#                 for cell in col:
#                     try:
#                         if len(str(cell.value)) > max_length:
#                             max_length = len(str(cell.value))
#                     except:
#                         pass
#                 adjusted_width = (max_length + 2)
#                 if adjusted_width > 0: # Avoid setting width to 0 or negative
#                     ws_new.column_dimensions[column].width = adjusted_width

#             # 7. Salvar o arquivo de saída
#             wb_output.save(ARQUIVO_SAIDA)
#             print(f"[✅] Colunas especificadas copiadas com sucesso para a aba '{NOVA_ABA_ANALISE_POR_CONCURSO}' em '{ARQUIVO_SAIDA}'.")
#             return

#         except PermissionError as pe:
#             print(f"[❌] Permissão negada ao copiar colunas (tentativa {attempt+1}/{max_retries}): {pe}")
#             if attempt < max_retries - 1:
#                 time.sleep(1)
#             else:
#                 raise
#         except Exception as e:
#             print(f"[❌] Erro inesperado ao copiar colunas para nova aba: {e}")
#             raise


import os # Certifique-se de que 'import os' está no início do seu script
import time
import pandas as pd
from openpyxl import load_workbook
from openpyxl.utils.dataframe import dataframe_to_rows

# Supondo que estas variáveis estejam definidas em outro lugar no seu script
# Exemplo de como elas poderiam ser definidas (ajuste conforme a sua estrutura de pastas):
# ARQUIVO_ORIGEM_ANALISE_MEGA_SENA = os.path.join("dados_sena", "analise_mega_sena.xlsx")
# ABA_ORIGEM_ANALISE_MEGA_SENA = 'Analise_Por_Concurso'
# ARQUIVO_SAIDA = 'seu_arquivo_de_saida.xlsx' # Defina o nome do seu arquivo de saída
# NOVA_ABA_ANALISE_POR_CONCURSO = 'Analise_Por_Concurso'


def copiar_colunas_especificas_para_nova_aba():
    """
    Copia colunas especificadas da aba 'Analise_Por_Concurso' de 'analise_mega_sena.xlsx'
    para uma nova aba 'Analise_Por_Concurso' no arquivo de saída.
    """
    print(f"\n--- Iniciando Cópia de Colunas Específicas para Nova Aba ---")

    # Lista das colunas a serem copiadas
    colunas_para_copiar = [
        "Concurso", # Geralmente a primeira coluna, sempre bom incluir para referência
        "Números_Ant_1", "Números_Ant_2", "Números_Ant_3",
        "Premio_Por_Ganhador_6_acertos", "Premio_Por_Ganhador_5_acertos", "Premio_Por_Ganhador_4_acertos",
        "Ano", "Mes", "Dia_Semana", "Dia_Mes", "Semana_Ano", "Dia_Ano",
        "Eh_Feriado", "Proximo_Feriado", "Fase_Lua",
        "Dezenas_Ausentes",
        "Qtd_Q1", "Qtd_Q2", "Qtd_Q3", "Qtd_Q4",
        "Qtd_Dezenas_Coluna1", "Qtd_Dezenas_Coluna2", "Qtd_Dezenas_Coluna3",
        "Qtd_Dezenas_Coluna4", "Qtd_Dezenas_Coluna5", "Qtd_Dezenas_Coluna6",
        "Múltiplos de 5",
        "PCA_Component_1", "PCA_Component_2", "Cluster_PCA", "Cluster_Dezenas"
    ]

    max_retries = 5
    for attempt in range(max_retries):
        try:
            # Garante que os caminhos são absolutos
            caminho_origem_abs = os.path.abspath(ARQUIVO_ORIGEM_ANALISE_MEGA_SENA)
            caminho_saida_abs = os.path.abspath(ARQUIVO_SAIDA)

            # 1. Carregar o arquivo de origem
            print(f"[⌛] Carregando arquivo de origem '{caminho_origem_abs}'...")
            wb_orig = load_workbook(caminho_origem_abs)
            if ABA_ORIGEM_ANALISE_MEGA_SENA not in wb_orig.sheetnames:
                raise ValueError(f"Aba '{ABA_ORIGEM_ANALISE_MEGA_SENA}' não encontrada no arquivo de origem '{caminho_origem_abs}'.")
            ws_orig = wb_orig[ABA_ORIGEM_ANALISE_MEGA_SENA]

            # 2. Ler os dados da aba de origem para um DataFrame, incluindo o cabeçalho
            print(f"[⌛] Lendo dados da aba '{ABA_ORIGEM_ANALISE_MEGA_SENA}'...")
            data = ws_orig.values
            df_orig = pd.DataFrame(data)
            header = df_orig.iloc[0]
            df_orig = df_orig[1:].copy() # Pegar dados a partir da segunda linha
            df_orig.columns = header # Atribuir a primeira linha como cabeçalho

            # 3. Selecionar apenas as colunas desejadas
            print(f"[⌛] Selecionando colunas especificadas: {', '.join(colunas_para_copiar)}...")
            # Verificar se todas as colunas existem antes de selecionar
            colunas_existentes = [col for col in colunas_para_copiar if col in df_orig.columns]
            colunas_faltantes = [col for col in colunas_para_copiar if col not in df_orig.columns]

            if colunas_faltantes:
                print(f"[⚠️] Aviso: As seguintes colunas não foram encontradas no arquivo de origem e serão ignoradas: {', '.join(colunas_faltantes)}")
                
            if not colunas_existentes:
                raise ValueError(f"Nenhuma das colunas especificadas foi encontrada na aba '{ABA_ORIGEM_ANALISE_MEGA_SENA}'.")

            df_selecionado = df_orig[colunas_existentes].copy()

            # 4. Carregar o arquivo de saída
            print(f"[⌛] Carregando arquivo de saída '{caminho_saida_abs}' para adicionar nova aba...")
            # Verifica se o arquivo de saída existe, se não, cria um novo Workbook
            if not os.path.exists(caminho_saida_abs):
                wb_output = Workbook()
                # Remove a aba padrão 'Sheet' se ela for criada
                if 'Sheet' in wb_output.sheetnames:
                    wb_output.remove(wb_output['Sheet'])
                print(f"[ℹ️] Arquivo de saída '{caminho_saida_abs}' não encontrado. Criando um novo.")
            else:
                wb_output = load_workbook(caminho_saida_abs)

            # 5. Criar ou selecionar a nova aba no arquivo de saída
            if NOVA_ABA_ANALISE_POR_CONCURSO in wb_output.sheetnames:
                print(f"[❗] Aviso: Aba '{NOVA_ABA_ANALISE_POR_CONCURSO}' já existe. Removendo e recriando.")
                wb_output.remove(wb_output[NOVA_ABA_ANALISE_POR_CONCURSO])
            
            ws_new = wb_output.create_sheet(NOVA_ABA_ANALISE_POR_CONCURSO)
            print(f"[✔] Nova aba '{NOVA_ABA_ANALISE_POR_CONCURSO}' criada/recriada no arquivo de saída.")

            # 6. Escrever o DataFrame na nova aba
            print(f"[⌛] Escrevendo dados na nova aba '{NOVA_ABA_ANALISE_POR_CONCURSO}'...")
            for r_idx, row in enumerate(dataframe_to_rows(df_selecionado, index=False, header=True)):
                ws_new.append(row)
                
            # Opcional: Ajustar largura das colunas
            for col in ws_new.columns:
                max_length = 0
                column = col[0].column_letter # Get the column letter
                for cell in col:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                adjusted_width = (max_length + 2)
                if adjusted_width > 0: # Avoid setting width to 0 or negative
                    ws_new.column_dimensions[column].width = adjusted_width

            # 7. Salvar o arquivo de saída
            wb_output.save(caminho_saida_abs)
            print(f"[✅] Colunas especificadas copiadas com sucesso para a aba '{NOVA_ABA_ANALISE_POR_CONCURSO}' em '{caminho_saida_abs}'.")
            return

        except FileNotFoundError as fnfe:
            print(f"[❌] Erro de arquivo não encontrado (tentativa {attempt+1}/{max_retries}): {fnfe}. Verifique o caminho e o nome do arquivo.")
            if attempt < max_retries - 1:
                time.sleep(1)
            else:
                raise # Re-levanta o erro após todas as tentativas
        except PermissionError as pe:
            print(f"[❌] Permissão negada ao copiar colunas (tentativa {attempt+1}/{max_retries}): {pe}. Certifique-se de que o arquivo não está aberto em outro programa e que você tem permissão para acessá-lo.")
            if attempt < max_retries - 1:
                time.sleep(1)
            else:
                raise
        except Exception as e:
            print(f"[❌] Erro inesperado ao copiar colunas para nova aba: {e}")
            raise














# Configuração de logging e warnings
logging.basicConfig(level=logging.DEBUG, format='%(levelname)s: %(message)s')
warnings.filterwarnings('ignore', category=UserWarning, module='openpyxl')

# --- Funções Auxiliares de Salvamento do Excel (para reutilização) ---
def _salvar_excel_robusto(df_features_final, df_targets, features_sheet_name, targets_sheet_name, output_excel_path):
    """
    Função auxiliar para salvar o DataFrame final no Excel de forma robusta,
    preservando outras abas.
    """
    try:
        # 1. Carregar todas as abas do workbook existente para um dicionário de DataFrames
        excel_sheets_data = pd.read_excel(output_excel_path, sheet_name=None, header=None)
        
        # 2. Criar um ExcelWriter para salvar o arquivo completo, sobrescrevendo-o
        with pd.ExcelWriter(output_excel_path, engine='openpyxl', mode='w') as writer:
            # Salvar a aba de features atualizada (df_features_final)
            df_features_final.to_excel(writer, sheet_name=features_sheet_name, index=False, header=True)
            
            # Salvar todas as outras abas do arquivo original
            for sheet_name, df_sheet_original in excel_sheets_data.items():
                if sheet_name != features_sheet_name: # Não sobrescrevemos a aba de features novamente
                    # Para a aba de targets, usamos o df_targets original que foi carregado no início
                    if sheet_name == targets_sheet_name:
                        df_targets.to_excel(writer, sheet_name=targets_sheet_name, index=False, header=True)
                    else:
                        # Para as demais abas (não-features e não-targets), as reescrevemos como foram lidas
                        df_sheet_original.to_excel(writer, sheet_name=sheet_name, index=False, header=False)
                            
        logging.debug(f"Arquivo '{output_excel_path}' atualizado com sucesso. Outras abas preservadas.")
        print("[🎉] Processo de geração de Excel concluído com sucesso!")
        return True # Indica sucesso no salvamento

    except FileNotFoundError:
        logging.error(f"Erro: O arquivo '{output_excel_path}' não foi encontrado. Criando um novo.")
        with pd.ExcelWriter(output_excel_path, engine='openpyxl', mode='w') as writer:
            df_features_final.to_excel(writer, sheet_name=features_sheet_name, index=False, header=True)
            df_targets.to_excel(writer, sheet_name=targets_sheet_name, index=False, header=True)
        print("[🎉] Novo arquivo Excel criado com sucesso!")
        return True # Indica sucesso no salvamento
    
    except Exception as e:
        logging.critical(f"Ocorreu um erro ao tentar salvar ou atualizar o arquivo Excel: {e}")
        print(f"Ocorreu um erro ao salvar o Excel. Erro: {e}")
        logging.critical("Tentando salvar o resultado em um arquivo de backup para evitar perda de dados.")
        timestamp = pd.S
  












# Configuração de logging e warnings
logging.basicConfig(level=logging.DEBUG, format='%(levelname)s: %(message)s')
warnings.filterwarnings('ignore', category=UserWarning, module='openpyxl')

# --- Funções Auxiliares de Salvamento do Excel (para reutilização) ---
def _salvar_excel_robusto(df_features_final, df_targets, features_sheet_name, targets_sheet_name, output_excel_path):
    """
    Função auxiliar para salvar o DataFrame final no Excel de forma robusta,
    preservando outras abas.
    """
    try:
        # 1. Carregar todas as abas do workbook existente para um dicionário de DataFrames
        excel_sheets_data = pd.read_excel(output_excel_path, sheet_name=None, header=None)
        
        # 2. Criar um ExcelWriter para salvar o arquivo completo, sobrescrevendo-o
        with pd.ExcelWriter(output_excel_path, engine='openpyxl', mode='w') as writer:
            # Salvar a aba de features atualizada (df_features_final)
            df_features_final.to_excel(writer, sheet_name=features_sheet_name, index=False, header=True)
            
            # Salvar todas as outras abas do arquivo original
            for sheet_name, df_sheet_original in excel_sheets_data.items():
                if sheet_name != features_sheet_name: # Não sobrescrevemos a aba de features novamente
                    # Para a aba de targets, usamos o df_targets original que foi carregado no início
                    if sheet_name == targets_sheet_name:
                        df_targets.to_excel(writer, sheet_name=targets_sheet_name, index=False, header=True)
                    else:
                        # Para as demais abas (não-features e não-targets), as reescrevemos como foram lidas
                        df_sheet_original.to_excel(writer, sheet_name=sheet_name, index=False, header=False)
                            
        logging.debug(f"Arquivo '{output_excel_path}' atualizado com sucesso. Outras abas preservadas.")
        print("[🎉] Processo de geração de Excel concluído com sucesso!")
        return True # Indica sucesso no salvamento

    except FileNotFoundError:
        logging.error(f"Erro: O arquivo '{output_excel_path}' não foi encontrado. Criando um novo.")
        with pd.ExcelWriter(output_excel_path, engine='openpyxl', mode='w') as writer:
            df_features_final.to_excel(writer, sheet_name=features_sheet_name, index=False, header=True)
            df_targets.to_excel(writer, sheet_name=targets_sheet_name, index=False, header=True)
        print("[🎉] Novo arquivo Excel criado com sucesso!")
        return True # Indica sucesso no salvamento
    
    except Exception as e:
        logging.critical(f"Ocorreu um erro ao tentar salvar ou atualizar o arquivo Excel: {e}")
        print(f"Ocorreu um erro ao salvar o Excel. Erro: {e}")
        logging.critical("Tentando salvar o resultado em um arquivo de backup para evitar perda de dados.")
        timestamp = pd.Timestamp.now().strftime("%Y%m%d_%H%M%S")
        backup_output_path = output_excel_path.replace('.xlsx', f'_ERRO_BACKUP_{timestamp}.xlsx')
        with pd.ExcelWriter(backup_output_path, engine='openpyxl', mode='w') as writer:
            df_features_final.to_excel(writer, sheet_name=features_sheet_name, index=False, header=True)
            df_targets.to_excel(writer, sheet_name=targets_sheet_name, index=False, header=True)
        print(f"Dados salvos em um arquivo de backup: '{backup_output_path}'. Por favor, verifique.")
        return False # Indica falha no salvamento

# --- Função Original Modificada para Apenas Calcular e Retornar ---
def calcular_e_escrever_regressoes():
    # Parâmetros hardcoded conforme sua solicitação
    input_file_path = r'dados_sena\saida_tratada.xlsx'
    features_sheet_name = 'MegasenaEpreCal'
    targets_sheet_name = 'Numeros'

    logging.debug(f"Tentando carregar o arquivo '{input_file_path}' para regressão.")
    try:
        df_features = pd.read_excel(input_file_path, sheet_name=features_sheet_name, header=0)
        df_targets = pd.read_excel(input_file_path, sheet_name=targets_sheet_name, header=0)

        df_features.columns = [str(col).replace('\n', ' ').strip() for col in df_features.columns]
        df_targets.columns = [str(col).strip() for col in df_targets.columns]

        logging.debug(f"Colunas carregadas da aba '{features_sheet_name}': {df_features.columns.tolist()}")
        logging.debug(f"Colunas carregadas da aba '{targets_sheet_name}': {df_targets.columns.tolist()}")

        if 'Concurso' not in df_features.columns:
            logging.critical(f"Aviso Crítico: Coluna 'Concurso' esperada não encontrada no DataFrame processado da aba '{features_sheet_name}'.")
            raise KeyError(f"Coluna 'Concurso' não encontrada na aba '{features_sheet_name}'.")
        if 'Concurso' not in df_targets.columns:
            logging.critical(f"Aviso Crítico: Coluna 'Concurso' esperada não encontrada no DataFrame processado da aba '{targets_sheet_name}'.")
            raise KeyError(f"Coluna 'Concurso' não encontrada na aba '{targets_sheet_name}'.")

        df_features['Concurso'] = pd.to_numeric(df_features['Concurso'], errors='coerce')
        df_targets['Concurso'] = pd.to_numeric(df_targets['Concurso'], errors='coerce')
        df_features.dropna(subset=['Concurso'], inplace=True)
        df_targets.dropna(subset=['Concurso'], inplace=True)

        df_merged = pd.merge(df_features, df_targets, on='Concurso', how='inner', suffixes=('_features', '_targets'))
        
        if df_merged.empty:
            logging.error("O DataFrame mesclado está vazio. Verifique se as colunas 'Concurso' correspondem em ambas as abas e se há dados suficientes.")
            return None, None, None, None, None, None # Retorna None para indicar falha

        features_cols = [
            'Soma dos Números', 'Desvio Padrão', 'Amplitude_Dezenas',
            'MMP Soma 10 Sorteios/20 Sorteios/50 Sorteios', 
            'MMP DP 10 Sorteios/20 Sorteios/50 Sorteios',    
            'MMP Amplitude 10 Sorteios/20 Sorteios/50 Sorteios', 
            'Números Pares', 'Números Ímpares', 'Números Primos',
            'Repetidos no Concurso Anterior', 'Média Aritmética',
            'Múltiplos de 3', 'Números de Fibonacci', 'Números Triangulares',
            'Números na Moldura', 'Acumulou?',                 
            'Indicador_Padrao',                                
            'Maior_Salto_Numerico', 'Menor_Salto_Numerico', 'Qtd_Dezenas_Vizinhos',
            'Maior_Sequencia_Consecutiva', 'Soma_Digitos_Dezenas',
            'Qtd_Terminacoes_Repetidas', 'Qtd_Numeros_Primeira_Linha',
            'Qtd_Numeros_Ultima_Linha', 'Proporcao_Par_Impar',
        ]
        
        target_cols = ['Número 1', 'Número 2', 'Número 3', 'Número 4', 'Número 5', 'Número 6']

        currency_cols = [
            'Premio 6 acertos (R$)', 'Premio 5 acertos (R$)', 'Premio 4 acertos (R$)'
        ]
        
        for col in currency_cols:
            if col in df_merged.columns and col not in features_cols:
                features_cols.append(col)

        missing_features = [col for col in features_cols if col not in df_merged.columns]
        missing_targets = [col for col in target_cols if col not in df_merged.columns]

        if missing_features:
            logging.error(f"Colunas de features ausentes: {missing_features}")
            raise ValueError(f"As seguintes colunas de features não foram encontradas: {missing_features}")
        if missing_targets:
            logging.error(f"Colunas alvo ausentes: {missing_targets}")
            raise ValueError(f"As seguintes colunas alvo não foram encontradas: {missing_targets}")

        string_cols_to_skip_conversion = [
            'Acumulou?', 
            'Indicador_Padrao', 
            'MMP Soma 10 Sorteios/20 Sorteios/50 Sorteios', 
            'MMP DP 10 Sorteios/20 Sorteios/50 Sorteios',    
            'MMP Amplitude 10 Sorteios/20 Sorteios/50 Sorteios', 
        ]

        if 'Acumulou?' in df_merged.columns:
            df_merged['Acumulou?'] = df_merged['Acumulou?'].map({'Sim': 1, 'Não': 0}).fillna(0)
            df_merged['Acumulou?'] = pd.to_numeric(df_merged['Acumulou?'], errors='coerce') 

        if 'Indicador_Padrao' in df_merged.columns:
            mapa_indicador = {'↑': 1, '↓': -1, '→': 0}
            df_merged['Indicador_Padrao'] = df_merged['Indicador_Padrao'].map(mapa_indicador).fillna(0)
            df_merged['Indicador_Padrao'] = pd.to_numeric(df_merged['Indicador_Padrao'], errors='coerce') 
        
        for col in features_cols:
            if col in string_cols_to_skip_conversion:
                continue

            if col in currency_cols:
                df_merged[col] = df_merged[col].astype(str).str.replace('R$', '', regex=False).str.replace('.', '', regex=False).str.replace(',', '.').str.strip()
            
            df_merged[col] = pd.to_numeric(df_merged[col], errors='coerce')
        
        for col in target_cols:
            df_merged[col] = pd.to_numeric(df_merged[col], errors='coerce')

        print("\n--- DEPURANDO NaNs ANTES DA REMOÇÃO DE LINHAS ---")
        print("Quantidade de NaNs por coluna nas features (antes de dropna):")
        print(df_merged[features_cols].isna().sum().sort_values(ascending=False))
        print("\nQuantidade de NaNs por coluna nos targets (antes de dropna):")
        print(df_merged[target_cols].isna().sum().sort_values(ascending=False))
        print("Total de linhas antes de dropna:", len(df_merged))
        print("--------------------------------------------------\n")

        df_model_data = df_merged.dropna(subset=features_cols + target_cols).copy()
        
        print("\n--- DEPURANDO NaNs APÓS REMOÇÃO DE LINHAS ---")
        print("Total de linhas APÓS dropna:", len(df_model_data))
        if len(df_merged) != len(df_model_data):
            logging.debug(f"Foram removidas {len(df_merged) - len(df_model_data)} linhas devido a valores NaN.")
        print("----------------------------------------------\n")

        if df_model_data.empty:
            logging.error("O DataFrame para o modelo está vazio após a limpeza de dados. Verifique a qualidade dos dados ou o log de NaNs acima.")
            return None, None, None, None, None, None # Retorna None para indicar falha

        X = df_model_data[features_cols]
        y = df_model_data[target_cols]

        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

        model = LinearRegression()
        model.fit(X_train, y_train)

        y_pred_test = model.predict(X_test)

        mse = mean_squared_error(y_test, y_pred_test)
        r2 = r2_score(y_test, y_pred_test)
        
        logging.debug(f"Mean Squared Error: {mse}")
        logging.debug(f"R-squared: {r2}")

        y_pred_all = model.predict(X) 

        predicted_data_for_merge = pd.DataFrame({
            'Concurso': df_model_data['Concurso']
        })

        for i, target_col in enumerate(target_cols):
            predicted_data_for_merge[f'Prev_{target_col}'] = y_pred_all[:, i]

        for target_col in target_cols:
            predicted_data_for_merge[f'Actual_{target_col}'] = y[target_col]

        df_features_with_preds = pd.merge(df_features, predicted_data_for_merge, on='Concurso', how='left')

        # --- Geração de Log de Depuração Detalhado (Coeficientes e NaNs em Previsões) ---
        logging.debug("\n--- Coeficientes e Intercepto do Modelo de Regressão ---")
        debug_log_path_model = 'regressao_modelo_detalhes.txt'
        with open(debug_log_path_model, 'w') as f_model:
            f_model.write(f"--- Detalhes do Modelo de Regressão ---\n")
            f_model.write(f"Data/Hora: {pd.Timestamp.now()}\n\n")
            
            for i, target_col in enumerate(target_cols):
                logging.debug(f"Para '{target_col}':")
                logging.debug(f"  Intercepto: {model.intercept_[i]}")
                logging.debug(f"  Coeficientes: {dict(zip(features_cols, model.coef_[i]))}")
                
                f_model.write(f"Para '{target_col}':\n")
                f_model.write(f"  Intercepto: {model.intercept_[i]}\n")
                f_model.write(f"  Coeficientes:\n")
                for feature, coef in zip(features_cols, model.coef_[i]):
                    f_model.write(f"    {feature}: {coef}\n")
                f_model.write("\n")
        logging.debug(f"Detalhes do modelo salvos em '{debug_log_path_model}'.")


        predicted_cols_names = [f'Prev_{col}' for col in target_cols]
        concursos_com_dados_validos = df_model_data['Concurso'].unique()
        df_final_com_preds_e_atuais = df_features_with_preds[df_features_with_preds['Concurso'].isin(concursos_com_dados_validos)].copy()
        
        debug_log_path_nan = 'regressao_debug_nan_preds.txt'
        nan_found = False
        with open(debug_log_path_nan, 'w') as f_nan:
            f_nan.write(f"--- Log de Depuração para Previsões NaN Inesperadas ---\n")
            f_nan.write(f"Data/Hora: {pd.Timestamp.now()}\n\n")

            for p_col in predicted_cols_names:
                nan_preds_in_processed_rows = df_final_com_preds_e_atuais[df_final_com_preds_e_atuais[p_col].isna()]
                
                if not nan_preds_in_processed_rows.empty:
                    nan_found = True
                    logging.warning(f"\n--- ATENÇÃO: Células de previsão vazias (NaN) encontradas na coluna '{p_col}' ---")
                    logging.warning("Isso é inesperado para linhas que deveriam ter sido processadas pelo modelo.")
                    logging.warning("Concursos com previsão NaN para esta coluna (e seus inputs correspondentes):")
                    
                    f_nan.write(f"Coluna de Previsão: '{p_col}'\n")
                    for index, row_nan in nan_preds_in_processed_rows.iterrows():
                        concurso_nan = row_nan['Concurso']
                        logging.warning(f"  Concurso: {int(concurso_nan)}")
                        f_nan.write(f"  Concurso: {int(concurso_nan)}\n")
                        
                        input_features_for_nan = df_model_data[df_model_data['Concurso'] == concurso_nan][features_cols].iloc[0]
                        f_nan.write("  Valores de entrada (Features):\n")
                        for feature_name, value in input_features_for_nan.items():
                            logging.warning(f"    {feature_name}: {value}")
                            f_nan.write(f"    {feature_name}: {value}\n")
                        f_nan.write("\n")
        
        if nan_found:
            logging.warning(f"Detalhes de previsões NaN salvas em '{debug_log_path_nan}'.")
        else:
            logging.debug("Nenhuma previsão NaN inesperada encontrada para as linhas processadas pelo modelo.")
            if os.path.exists(debug_log_path_nan):
                os.remove(debug_log_path_nan)

        # --- PREVISÃO PARA O PRÓXIMO CONCURSO ---
        # Este bloco usa as features do último concurso disponível para prever os números do próximo.
        last_contest_features = df_model_data[features_cols].iloc[-1].to_frame().T 
        last_contest_number = df_model_data['Concurso'].iloc[-1]
        next_contest_number = int(last_contest_number) + 1

        prediction_next_contest_raw = model.predict(last_contest_features)
        # Arredonda os números previstos para o inteiro mais próximo.
        predicted_numbers_next_contest_rounded = [round(num) for num in prediction_next_contest_raw[0]]
        
        logging.debug(f"\n--- Previsão para o Concurso {next_contest_number} ---")
        logging.debug(f"Números previstos (bruto): {prediction_next_contest_raw[0]}")
        logging.debug(f"Números previstos (arredondado): {predicted_numbers_next_contest_rounded}")
        print(f"\n[✨] Previsão para o próximo concurso ({next_contest_number}): {predicted_numbers_next_contest_rounded}")

        # Reordenar colunas para o DataFrame final que será retornado
        new_output_cols = []
        for col in target_cols:
            new_output_cols.append(f'Prev_{col}')
            new_output_cols.append(f'Actual_{col}') 

        all_current_cols = df_features_with_preds.columns.tolist()

        existing_non_special_cols = [col for col in all_current_cols 
                                     if col not in new_output_cols 
                                     and not col.startswith("VAZIA_") 
                                     and not col.startswith("Unnamed:") 
                                     and col not in target_cols 
                                    ]
        
        coluna_inicio_regressoes = 46 # Coluna AT (1-based) -> índice 45 (0-based)
        insert_idx = coluna_inicio_regressoes - 1 

        final_ordered_cols = []
        final_ordered_cols.extend(existing_non_special_cols[:insert_idx])

        while len(final_ordered_cols) < insert_idx:
            final_ordered_cols.append(f"VAZIA_{len(final_ordered_cols) + 1}")
        
        final_ordered_cols.extend(new_output_cols)
        final_ordered_cols.extend(existing_non_special_cols[insert_idx:])
        final_ordered_cols = list(dict.fromkeys(final_ordered_cols))

        df_features_final_ordered = df_features_with_preds.reindex(columns=final_ordered_cols)

        for col in df_features_final_ordered.columns:
            if col.startswith("VAZIA_"):
                df_features_final_ordered[col] = np.nan

        logging.debug("Processo de cálculo e preparação das regressões concluído.")
        
        # Retorna o DataFrame com históricos e previsões, e a previsão do próximo concurso.
        return df_features_final_ordered, prediction_next_contest_raw[0], next_contest_number, df_targets, features_sheet_name, input_file_path

    except KeyError as e:
        logging.critical(f"A operação de cálculo e escrita das regressões falhou: {e}")
        print(f"A operação de cálculo e escrita das regressões falhou. Erro de coluna: {e}")
        return None, None, None, None, None, None
    except ValueError as e:
        logging.critical(f"Erro nos dados ou colunas: {e}")
        print(f"A operação de cálculo e escrita das regressões falhou. Erro de valor: {e}")
        return None, None, None, None, None, None
    except Exception as e:
        logging.critical(f"Ocorreu um erro inesperado durante a regressão: {e}")
        print(f"A operação de cálculo e escrita das regressões falhou. Erro inesperado: {e}")
        return None, None, None, None, None, None


# --- NOVA FUNÇÃO: Gerenciador de Previsões e Salvamento Final ---
def gerenciar_previsoes_e_salvamento_final():
    """
    Orquestra o cálculo das regressões, adiciona a previsão do próximo concurso ao Excel
    e realiza o salvamento final robusto, além da limpeza de backups.
    """
    print("\n--- Iniciando o gerenciamento de previsões e salvamento final ---")
    
    # 1. Chamar a função de cálculo de regressões
    df_features_history_preds, prediction_next_contest_raw, next_contest_number, df_targets_original, features_sheet_name, output_excel_path = \
        calcular_e_escrever_regressoes()

    if df_features_history_preds is None:
        print("Erro: O cálculo das regressões falhou. Não é possível prosseguir com o salvamento.")
        return

    # 2. Adicionar a previsão do próximo concurso como uma nova linha
    logging.debug(f"Adicionando previsão para o concurso {next_contest_number} ao DataFrame.")
    
    # Criar um dicionário para a nova linha
    new_row_data = {'Concurso': next_contest_number}
    target_cols = ['Número 1', 'Número 2', 'Número 3', 'Número 4', 'Número 5', 'Número 6'] # Definir novamente aqui

    for i, col in enumerate(target_cols):
        # Usamos o valor bruto da previsão e a coluna Prev_
        new_row_data[f'Prev_{col}'] = prediction_next_contest_raw[i] 
        new_row_data[f'Actual_{col}'] = np.nan # Deixa vazio para 'Actual_'

    # Preencher outras colunas com NaN para a nova linha
    # Garantir que todas as colunas do df_features_history_preds estejam presentes na nova linha
    # preenchendo com NaN onde não há dado específico.
    for col in df_features_history_preds.columns:
        if col not in new_row_data:
            new_row_data[col] = np.nan
    
    # Adicionar a nova linha como um DataFrame e concatenar
    df_new_row = pd.DataFrame([new_row_data], columns=df_features_history_preds.columns)
    df_features_final_with_next_pred = pd.concat([df_features_history_preds, df_new_row], ignore_index=True)

    print(f"Previsão para o Concurso {next_contest_number} adicionada ao DataFrame para salvamento.")

    # 3. Realizar o salvamento final robusto do Excel
    print("\n--- Salvando o arquivo Excel com a previsão do próximo concurso ---")
    salvamento_bem_sucedido = _salvar_excel_robusto(
        df_features_final_with_next_pred, 
        df_targets_original, # Usar o df_targets original que foi passado
        features_sheet_name, 
        'Numeros', # Hardcoded o nome da aba 'Numeros'
        output_excel_path
    )

    # 4. Limpar arquivos de backup (com aviso)
    if salvamento_bem_sucedido:
        print("\n--- Verificando e limpando arquivos de backup ---")
        backup_files_pattern = os.path.join(os.path.dirname(output_excel_path), '*_ERRO_BACKUP_*.xlsx')
        backup_files = glob.glob(backup_files_pattern)

        if backup_files:
            print("AVISO: Detectados arquivos de backup. Apagá-los pode resultar em perda de dados se o arquivo principal (saida_tratada.xlsx) não estiver íntegro.")
            confirm = input("Deseja realmente apagar os arquivos de backup? (s/n): ").lower()
            if confirm == 's':
                for f in backup_files:
                    try:
                        os.remove(f)
                        print(f"Arquivo de backup apagado: {f}")
                    except OSError as e:
                        print(f"Erro ao apagar arquivo de backup {f}: {e}")
            else:
                print("Arquivos de backup não foram apagados.")
        else:
            print("Nenhum arquivo de backup encontrado para limpeza.")
    else:
        print("O salvamento do arquivo principal falhou, portanto, os arquivos de backup não serão apagados automaticamente.")

    print("\n--- Gerenciamento de previsões e salvamento final concluído ---")


# --- Exemplo de como você chamaria a nova função principal no seu script ---
# No seu arquivo TESTE.py, você chamaria a função principal assim:
# if __name__ == "__main__":
#     # Outras funções de preparação de dados aqui, se houver
#     # ...
#     gerenciar_previsoes_e_salvamento_final()









def ajustar_datas_numeros_simples():
    caminho_arquivo = 'dados_sena/saida_tratada.xlsx'
    wb = openpyxl.load_workbook(caminho_arquivo)
    ws_numeros = wb['Numeros']
    
    for row in range(2, ws_numeros.max_row + 1):
        cell = ws_numeros.cell(row=row, column=27) # Coluna AA
        if isinstance(cell.value, datetime):
            cell.value = cell.value.strftime("%d/%m/%Y")
        elif isinstance(cell.value, str):
            try:
                data_obj = None
                if '/' in cell.value and len(cell.value) == 10:
                    data_obj = datetime.strptime(cell.value, "%d/%m/%Y")
                elif '-' in cell.value and len(cell.value) == 10:
                    data_obj = datetime.strptime(cell.value, "%Y-%m-%d")
                if data_obj:
                    cell.value = data_obj.strftime("%d/%m/%Y")
            except ValueError:
                pass
    wb.save(caminho_arquivo)












def salvar_log_depuracao_mmp(
    df_dados_completos: pd.DataFrame, 
    caminho_log: str, 
    colunas_interesse: list, 
    periodos: list,
    limite_linhas: int = 120 # Salva log até esta linha do DataFrame
):
    """
    Salva um arquivo de texto com um log detalhado dos dados de entrada,
    das janelas rolantes e dos resultados de MMP para depuração.

    Args:
        df_dados_completos (pd.DataFrame): O DataFrame completo com os dados originais e as MMPs calculadas.
        caminho_log (str): Caminho completo para o arquivo de log (.txt).
        colunas_interesse (list): Lista de nomes das colunas de onde os dados são lidos (ex: 'Soma dos Números').
        periodos (list): Lista de períodos da MMP (ex: [10, 20, 50]).
        limite_linhas (int): Número máximo de linhas do DataFrame para incluir no log.
    """
    with open(caminho_log, 'w', encoding='utf-8') as f:
        f.write(f"--- LOG DE DEBURAÇÃO DA MMP ({os.path.basename(caminho_log)}) ---\n")
        f.write(f"Data/Hora: {pd.Timestamp.now()}\n")
        f.write(f"Colunas de Interesse para cálculo da MMP: {colunas_interesse}\n")
        f.write(f"Períodos de MMP: {periodos}\n\n")

        # Cabeçalho das colunas de entrada e de saída (MMP)
        header_line = ["Concurso"] + colunas_interesse
        mmp_output_cols = []
        for indicador in colunas_interesse:
            for p in periodos:
                mmp_output_cols.append(f'MMP_{indicador.replace(" ", "_").replace("ç", "c").replace("ã", "a")}_{p}Sorteios')
        header_line += mmp_output_cols
        f.write(f"Cabeçalhos do DataFrame: {', '.join(header_line)}\n\n")

        f.write("--- Detalhes por Linha ---\n")
        
        # Itera sobre as linhas do DataFrame até o limite
        for i in range(min(limite_linhas, len(df_dados_completos))):
            row = df_dados_completos.iloc[i]
            concurso = row['Concurso']
            f.write(f"\n===== LINHA DO DATAFRAME: {i} (Concurso: {concurso}) =====\n")

            # Valores das colunas de entrada para esta linha
            input_values = ", ".join([f"{col}: {row[col]}" for col in colunas_interesse])
            f.write(f"Valores de ENTRADA para esta linha: {input_values}\n")

            # Valores das colunas MMP calculadas para esta linha
            output_values = ", ".join([f"{col}: {row[col]}" for col in mmp_output_cols])
            f.write(f"Valores de SAÍDA (MMP) para esta linha: {output_values}\n")

            f.write("\n--- Detalhes da Janela de Cálculo ---\n")
            # Para cada indicador e período, mostra a janela que foi usada para calcular a MMP da linha ATUAL
            # e o resultado da MMP para essa janela
            for indicador in colunas_interesse:
                for p in periodos:
                    f.write(f"  > Calculando MMP para '{indicador}' com período {p}:\n")
                    
                    # A janela para a linha 'i' são os 'p' elementos ANTES ou ATÉ 'i' (dependendo de como rolling se comporta)
                    # No pandas, .rolling().apply() com 'i' como ponto final inclui 'i' na janela
                    # Se queremos os "sorteios anteriores", precisaríamos de i-1, mas o rolling cuida da janela
                    
                    # A janela real para o cálculo do elemento 'i' é df[indicador].iloc[max(0, i-p+1) : i+1]
                    window_data = df_dados_completos[indicador].iloc[max(0, i - p + 1) : i + 1]
                    
                    # Convert to list for display, handle NaNs
                    window_list = [val if not pd.isna(val) else 'NaN' for val in window_data.tolist()]
                    f.write(f"    Janela de dados brutos ({len(window_data)} elementos): {window_list}\n")
                    
                    valid_window_data = window_data.dropna()
                    valid_window_list = [val if not pd.isna(val) else 'NaN' for val in valid_window_data.tolist()]
                    f.write(f"    Janela de dados VÁLIDOS ({len(valid_window_data)} elementos após dropna): {valid_window_list}\n")

                    if valid_window_data.empty:
                        f.write(f"    MMP ({p} - {indicador}): N/A (janela vazia)\n")
                    elif (len(valid_window_data) < p * 0.7 and p > 0): # Reaplicar a condição de 70%
                         f.write(f"    MMP ({p} - {indicador}): N/A (dados insuficientes na janela - < 70%)\n")
                    else:
                        # Reaplicar o cálculo da MMP para este log, para termos certeza
                        weights = pd.Series(range(1, len(valid_window_data) + 1)).iloc[::-1].reset_index(drop=True)
                        weighted_sum = (valid_window_data * weights).sum()
                        sum_of_weights = weights.sum()
                        
                        calculated_mmp = weighted_sum / sum_of_weights if sum_of_weights > 0 else None
                        f.write(f"    MMP CALCULADA (neste log): {round(calculated_mmp, 2) if calculated_mmp is not None else 'N/A'}\n")
                        f.write(f"    (Soma Ponderada: {weighted_sum}, Soma Pesos: {sum_of_weights})\n")

    print(f"✅ Log de depuração da MMP salvo em '{caminho_log}'.")




# --- NOVA FUNÇÃO PARA SALVAR LOG DE DEBURAÇÃO ---
# Esta função é para depuração interna e não faz parte da lógica principal de cálculo da MMP
# mas é essencial para rastrear o erro.
def salvar_log_depuracao_mmp(
    df_dados_completos: pd.DataFrame,
    caminho_log: str,
    colunas_interesse: list,
    periodos: list,
    limite_linhas: int = 120
):
    with open(caminho_log, 'w', encoding='utf-8') as f:
        f.write(f"--- LOG DE DEBURAÇÃO DA MMP ({os.path.basename(caminho_log)}) ---\n")
        f.write(f"Data/Hora: {pd.Timestamp.now()}\n")
        f.write(f"Colunas de Interesse para cálculo da MMP: {colunas_interesse}\n")
        f.write(f"Períodos de MMP: {periodos}\n\n")

        header_line = ["Concurso"] + colunas_interesse
        mmp_output_cols = []
        for indicador in colunas_interesse:
            for p in periodos:
                mmp_output_cols.append(f'MMP_{indicador.replace(" ", "_").replace("ç", "c").replace("ã", "a")}_{p}Sorteios')
        header_line += mmp_output_cols
        f.write(f"Cabeçalhos do DataFrame: {', '.join(header_line)}\n\n")

        f.write("--- Detalhes por Linha ---\n")

        for i in range(min(limite_linhas, len(df_dados_completos))):
            row = df_dados_completos.iloc[i]
            concurso = row['Concurso']
            f.write(f"\n===== LINHA DO DATAFRAME: {i} (Concurso: {concurso}) =====\n")

            input_values = ", ".join([f"{col}: {row[col]}" for col in colunas_interesse])
            f.write(f"Valores de ENTRADA para esta linha: {input_values}\n")

            output_values = ", ".join([f"{col}: {row[col]}" for col in mmp_output_cols])
            f.write(f"Valores de SAÍDA (MMP) para esta linha: {output_values}\n")

            f.write("\n--- Detalhes da Janela de Cálculo ---\n")
            for indicador in colunas_interesse:
                for p in periodos:
                    f.write(f"   > Calculando MMP para '{indicador}' com período {p}:\n")

                    window_data = df_dados_completos[indicador].iloc[max(0, i - p + 1) : i + 1]

                    window_list = [val if not pd.isna(val) else 'NaN' for val in window_data.tolist()]
                    f.write(f"    Janela de dados brutos ({len(window_data)} elementos): {window_list}\n")

                    valid_window_data = window_data.dropna()
                    valid_window_list = [val if not pd.isna(val) else 'NaN' for val in valid_window_data.tolist()]
                    f.write(f"    Janela de dados VÁLIDOS ({len(valid_window_data)} elementos após dropna): {valid_window_list}\n")

                    if valid_window_data.empty:
                        f.write(f"    MMP ({p} - {indicador}): N/A (janela vazia)\n")
                    elif (len(valid_window_data) < p * 0.7 and p > 0):
                        f.write(f"    MMP ({p} - {indicador}): N/A (dados insuficientes na janela - < 70%)\n")
                    else:
                        # Reaplicar o cálculo da MMP para este log, para termos certeza
                        # Weights should be in ascending order for standard WMA (most recent highest weight)
                        weights_for_log = np.arange(1, len(valid_window_data) + 1)
                        # Usar .values para garantir que a multiplicação seja posicional, sem alinhamento de índice
                        weighted_sum_for_log = (valid_window_data.values * weights_for_log).sum()
                        sum_of_weights_for_log = weights_for_log.sum()

                        calculated_mmp_for_log = weighted_sum_for_log / sum_of_weights_for_log if sum_of_weights_for_log > 0 else None
                        f.write(f"    MMP CALCULADA (neste log): {round(calculated_mmp_for_log, 2) if calculated_mmp_for_log is not None else 'N/A'}\n")
                        f.write(f"    (Soma Ponderada: {weighted_sum_for_log}, Soma Pesos: {sum_of_weights_for_log})\n")

    print(f"✅ Log de depuração da MMP salvo em '{caminho_log}'.")


# --- FUNÇÃO PRINCIPAL: CALCULAR MMP E ESCREVER NA COLUNA AK (COM CABEÇALHOS MELHORADOS + AJUSTE DE LINHAS) --- 
def calcular_e_escrever_mmp_em_coluna_ak(
    caminho_arquivo_excel: str,
    nome_aba_dados: str = 'MegasenaEpreCal',
    coluna_inicio_mmp: int = 37, # Coluna AK
    periodos_mmp: list = None
):
    if periodos_mmp is None:
        periodos_mmp = [10, 20, 50]

    try:
        wb = load_workbook(caminho_arquivo_excel)
        ws = wb[nome_aba_dados]
    except (FileNotFoundError, KeyError) as e:
        print(f"Erro: O arquivo '{caminho_arquivo_excel}' ou a aba '{nome_aba_dados}' não foi encontrada. {e}")
        return False

    data_rows = []
    headers = []
    for row_idx, row in enumerate(ws.iter_rows(min_row=1, values_only=True)):
        if row_idx == 0:
            headers = list(row)
        else:
            data_rows.append(list(row))

    if not headers or not data_rows:
        print(f"Aviso: A aba '{nome_aba_dados}' está vazia ou não contém cabeçalhos/dados.")
        return False

    df = pd.DataFrame(data_rows, columns=headers)

    numeric_cols = ['Soma dos Números', 'Desvio Padrão', 'Amplitude_Dezenas', 'Concurso']
    for col in numeric_cols:
        if col in df.columns:
            df[col] = df[col].replace(['', ' '], np.nan)
            df[col] = pd.to_numeric(df[col], errors='coerce')
        else:
            print(f"Aviso: Coluna '{col}' não encontrada no DataFrame. Verifique os cabeçalhos da aba '{nome_aba_dados}'.")
            return False

    df = df.dropna(subset=['Concurso']).sort_values(by='Concurso', ascending=True).reset_index(drop=True)

    indicadores_chave = ['Soma dos Números', 'Desvio Padrão', 'Amplitude_Dezenas']

    def apply_weighted_mean(series_window):
        valid_values = series_window.dropna()
        if valid_values.empty or (len(valid_values) < len(series_window) * 0.7 and len(series_window) > 0):
            return None
        weights = np.arange(1, len(valid_values) + 1)
        weighted_sum = (valid_values.values * weights).sum()
        sum_of_weights = weights.sum()
        return weighted_sum / sum_of_weights if sum_of_weights > 0 else None

    for indicador in indicadores_chave:
        for p in periodos_mmp:
            col_name_mmp = f'MMP_{indicador.replace(" ", "_").replace("ç", "c").replace("ã", "a")}_{p}Sorteios'
            df[col_name_mmp] = df[indicador].rolling(window=p, min_periods=1).apply(
                lambda x: apply_weighted_mean(x), raw=False
            ).round(2)

    # --- LOG OPCIONAL ---
    log_file_path = os.path.join(os.path.dirname(caminho_arquivo_excel), 'mmp_depuracao_log.txt')
    salvar_log_depuracao_mmp(
        df_dados_completos=df,
        caminho_log=log_file_path,
        colunas_interesse=indicadores_chave,
        periodos=periodos_mmp,
        limite_linhas=120
    )

    num_total_colunas_mmp_resultados = len(indicadores_chave) * len(periodos_mmp)
    col_fim_mmp = coluna_inicio_mmp + num_total_colunas_mmp_resultados - 1

    for merged_range_coord in list(ws.merged_cells.ranges):
        mc_range = pd.io.excel._util.range_boundaries(merged_range_coord.coord)
        if (mc_range[2] >= coluna_inicio_mmp and mc_range[0] <= col_fim_mmp and
            mc_range[3] >= 1 and mc_range[1] <= ws.max_row + 20):
            ws.unmerge_cells(str(merged_range_coord))

    for r_idx in range(1, ws.max_row + 20):
        for c_idx in range(coluna_inicio_mmp, col_fim_mmp + 1):
            ws.cell(row=r_idx, column=c_idx).value = None

    current_col_header_start = coluna_inicio_mmp
    for indicador in indicadores_chave:
        header_main_text = f'MMP {indicador.replace("Soma dos Números", "Soma").replace("Desvio Padrão", "DP").replace("_Dezenas", "")}'
        sub_headers_text = '/'.join([f'{p} Sorteios' for p in periodos_mmp])
        combined_header_text = f"        {header_main_text}\n{sub_headers_text}"
        merge_range_indicador = f'{get_column_letter(current_col_header_start)}1:{get_column_letter(current_col_header_start + len(periodos_mmp) - 1)}1'
        ws.merge_cells(merge_range_indicador)
        merged_cell = ws.cell(row=1, column=current_col_header_start)
        merged_cell.value = combined_header_text
        merged_cell.alignment = Alignment(horizontal='center', vertical='center', wrapText=True)
        current_col_header_start += len(periodos_mmp)

    ws.row_dimensions[1].height = 40

    # ✅ 1. Escreve todos os valores da MMP no Excel A PARTIR DA LINHA 2
    for index, row_df in df.iterrows():
        excel_row_idx = index + 2  # agora começa na linha 2
        current_excel_col = coluna_inicio_mmp
        for indicador in indicadores_chave:
            for p in periodos_mmp:
                col_mmp = f'MMP_{indicador.replace(" ", "_").replace("ç", "c").replace("ã", "a")}_{p}Sorteios'
                valor = row_df[col_mmp]
                ws.cell(row=excel_row_idx, column=current_excel_col).value = None if pd.isna(valor) else valor
                current_excel_col += 1

    # ✅ 2. Após inserir os valores da MMP, mover TODAS AS LINHAS da aba (linha 2 em diante) para BAIXO
    for row_idx in range(ws.max_row, 1, -1):  # da última até a linha 2
        for col_idx in range(1, ws.max_column + 1):
            origem = ws.cell(row=row_idx, column=col_idx)
            destino = ws.cell(row=row_idx + 1, column=col_idx)
            destino.value = origem.value
            origem.value = None


    # 🔁 ESCREVE RESTANTE dos dados MMP a partir da linha 3 (começando da linha 1 do df em diante)
    for index, row_df in df.iloc[1:].iterrows():
        excel_row_idx = index + 3  # index+1 começa da linha 2, +1 vira linha 3
        current_excel_col = coluna_inicio_mmp
        for indicador in indicadores_chave:
            for p in periodos_mmp:
                col_name_mmp = f'MMP_{indicador.replace(" ", "_").replace("ç", "c").replace("ã", "a")}_{p}Sorteios'
                value_to_write = row_df[col_name_mmp]
                ws.cell(row=excel_row_idx, column=current_excel_col).value = None if pd.isna(value_to_write) else value_to_write
                current_excel_col += 1

    try:
        wb.save(caminho_arquivo_excel)
        print(f"✅ Médias Móveis Ponderadas calculadas e escritas na aba '{nome_aba_dados}' em '{caminho_arquivo_excel}'.")
        return True
    except Exception as e:
        print(f"Erro ao salvar o arquivo '{caminho_arquivo_excel}': {e}")
        return False






# --- EXPLICACÃO DO TEMPLATE (ATUALIZADO) ---
# Você pode copiar este bloco de função e colar para criar novas funções.
# Apenas certifique-se de:
# 1. Renomear a função (ex: copiar_e_colar_NomeDaSuaNovaSecao)
# 2. Ajustar os parâmetros (nomes das abas, colunas de destino, LINHA DE INÍCIO, etc.)

def template_copiar_secao_para_agrupamentos(
    caminho_origem: str,  # AGORA É SEMPRE caminho_origem
    caminho_destino: str, # AGORA É SEMPRE caminho_destino
    nome_aba_origem: str,
    texto_cabecalho_mesclado: str,
    linha_inicio_cabecalho_mesclado: int,
    coluna_inicio_mesclagem_cabecalho: int,
    coluna_fim_mesclagem_cabecalho: int,
    linha_inicio_dados_destino: int,
    mapeamento_colunas_destino: dict      # {col_origem_idx: col_destino_idx, ...}
):
    """
    Função template para copiar dados de uma aba específica do arquivo de origem
    para a aba 'Agrupamentos' do arquivo de destino, com um cabeçalho mesclado.

    Args:
        caminho_origem (str): O caminho para o arquivo de origem (analise_mega_sena.xlsx).
        caminho_destino (str): O caminho para o arquivo de destino (saida_tratada.xlsx).
        nome_aba_origem (str): O nome da aba de onde os dados serão copiados.
        texto_cabecalho_mesclado (str): O texto a ser exibido no cabeçalho mesclado.
        linha_inicio_cabecalho_mesclado (int): A linha onde o cabeçalho mesclado será colocado.
        coluna_inicio_mesclagem_cabecalho (int): O índice numérico da primeira coluna do cabeçalho mesclado.
        coluna_fim_mesclagem_cabecalho (int): O índice numérico da última coluna do bloco mesclado do cabeçalho.
        linha_inicio_dados_destino (int): A linha onde os dados (incluindo o cabeçalho da origem)
                                            começarão a ser colados na aba de destino.
        mapeamento_colunas_destino (dict): Um dicionário mapeando o índice da coluna da ORIGEM
                                           para o índice da coluna de DESTINO (ex: {1: 5, 2: 6} para A->E, B->F).
                                           Todas as colunas listadas aqui serão copiadas.
    """
    # --- 1. Abrir o arquivo de ORIGEM ---
    try:
        wb_origem = load_workbook(caminho_origem)
        aba_origem = wb_origem[nome_aba_origem]
    except FileNotFoundError:
        print(f"Erro: O arquivo de origem '{caminho_origem}' não foi encontrado.")
        return
    except KeyError:
        print(f"Erro: A aba '{nome_aba_origem}' não foi encontrada no arquivo '{caminho_origem}'.")
        return

    # --- 2. Abrir o arquivo de DESTINO ---
    try:
        wb_destino = load_workbook(caminho_destino)
    except FileNotFoundError:
        print(f"Erro: O arquivo de destino '{caminho_destino}' não foi encontrado. "
              "Por favor, execute a função que cria o arquivo e a aba 'Agrupamentos' primeiro.")
        return

    # --- 3. Selecionar a ABA DE DESTINO ('Agrupamentos') ---
    if 'Agrupamentos' not in wb_destino.sheetnames:
        print(f"Erro: A aba 'Agrupamentos' não foi encontrada em '{caminho_destino}'. "
              "Por favor, execute a função que cria a aba 'Agrupamentos' primeiro.")
        return
    aba_destino_agrupamentos = wb_destino['Agrupamentos']

    # --- 4. Encontrar a última linha com dados na ORIGEM ---
    colunas_origem_a_verificar = list(mapeamento_colunas_destino.keys())
    max_row_origem = 0
    for r in range(aba_origem.max_row, 0, -1):
        if any(aba_origem.cell(row=r, column=col_idx).value is not None for col_idx in colunas_origem_a_verificar):
            max_row_origem = r
            break
    
    if max_row_origem == 0:
        print(f"A aba '{nome_aba_origem}' parece estar vazia ou não contém dados nas colunas especificadas para copiar.")
        pass

    # --- 5. Mesclar células no DESTINO e colocar o Cabeçalho ---
    col_inicio_letra_cabecalho = get_column_letter(coluna_inicio_mesclagem_cabecalho)
    col_fim_letra_cabecalho = get_column_letter(coluna_fim_mesclagem_cabecalho)
    
    merge_range_cabecalho = f'{col_inicio_letra_cabecalho}{linha_inicio_cabecalho_mesclado}:{col_fim_letra_cabecalho}{linha_inicio_cabecalho_mesclado}'

    if merge_range_cabecalho in [mc.coord for mc in aba_destino_agrupamentos.merged_cells.ranges]:
        aba_destino_agrupamentos.unmerge_cells(merge_range_cabecalho)
    
    aba_destino_agrupamentos.merge_cells(merge_range_cabecalho)
    aba_destino_agrupamentos[f'{col_inicio_letra_cabecalho}{linha_inicio_cabecalho_mesclado}'] = texto_cabecalho_mesclado
    aba_destino_agrupamentos[f'{col_inicio_letra_cabecalho}{linha_inicio_cabecalho_mesclado}'].alignment = Alignment(horizontal='center', vertical='center')

    # --- 6. Limpar a Área de Colagem no DESTINO ---
    colunas_para_limpar_destino = range(coluna_inicio_mesclagem_cabecalho, coluna_fim_mesclagem_cabecalho + 1)
    
    # Limpamos do início dos dados (linha_inicio_dados_destino) até uma margem segura abaixo da última linha atual da planilha.
    # O +10 é uma margem generosa para garantir que limpa dados antigos que eram mais longos.
    for r_idx in range(linha_inicio_dados_destino, aba_destino_agrupamentos.max_row + 10):
        for col_idx_destino in colunas_para_limpar_destino:
            aba_destino_agrupamentos.cell(row=r_idx, column=col_idx_destino).value = None

    # --- 7. Copiar e Colar os Dados ---
    if max_row_origem > 0:
        for row_idx_origem in range(1, max_row_origem + 1):
            row_destino = linha_inicio_dados_destino + (row_idx_origem - 1)

            for col_origem_idx, col_destino_idx in mapeamento_colunas_destino.items():
                valor_celula = aba_origem.cell(row=row_idx_origem, column=col_origem_idx).value
                aba_destino_agrupamentos.cell(row=row_destino, column=col_destino_idx).value = valor_celula

    # --- 8. Salvar o arquivo de DESTINO ---
    try:
        wb_destino.save(caminho_destino)
        print(f"✅ Dados de '{nome_aba_origem}' copiados para 'Agrupamentos' "
              f"(Cabeçalho: {col_inicio_letra_cabecalho}{linha_inicio_cabecalho_mesclado}:{col_fim_letra_cabecalho}{linha_inicio_cabecalho_mesclado}, "
              f"Dados a partir da linha {linha_inicio_dados_destino}, colunas mapeadas: {mapeamento_colunas_destino}) em '{caminho_destino}'.")
    except Exception as e:
        print(f"Erro ao salvar o arquivo '{caminho_destino}': {e}")


# --- FUNÇÃO copiar_e_agrupar_mapa_temporal (ADAPTADA AOS NOVOS NOMES) ---
def copiar_e_agrupar_mapa_temporal(caminho_origem, caminho_destino): # Usando caminho_origem, caminho_destino
    """
    Copia as colunas A, B e C da aba 'Mapa_Temporal_Ocorrencia' do arquivo de origem,
    cria/seleciona a aba 'Agrupamentos' no arquivo de destino,
    e cola os dados, adicionando um cabeçalho mesclado.
    """
    try:
        wb_origem = load_workbook(caminho_origem)
        aba_origem = wb_origem['Mapa_Temporal_Ocorrencia']
    except FileNotFoundError:
        print(f"Erro: O arquivo de origem '{caminho_origem}' não foi encontrado.")
        return
    except KeyError:
        print(f"Erro: A aba 'Mapa_Temporal_Ocorrencia' não foi encontrada no arquivo '{caminho_origem}'.")
        return

    try:
        wb_destino = load_workbook(caminho_destino)
        # Limpeza inicial de sheets padrão se for um novo workbook
        if 'Sheet' in wb_destino.sheetnames and len(wb_destino.sheetnames) > 1:
            del wb_destino['Sheet']
        elif len(wb_destino.sheetnames) == 0:
            wb_destino = Workbook() # Recria se não existe, mas sem sheets padrao
            if 'Sheet' in wb_destino.sheetnames:
                del wb_destino['Sheet']
    except FileNotFoundError:
        wb_destino = Workbook()
        if 'Sheet' in wb_destino.sheetnames:
            del wb_destino['Sheet']

    if 'Agrupamentos' not in wb_destino.sheetnames:
        aba_destino = wb_destino.create_sheet('Agrupamentos')
    else:
        aba_destino = wb_destino['Agrupamentos']
        # Desmesclar A2:C2 se existir
        if 'A2:C2' in [mc.coord for mc in aba_destino.merged_cells.ranges]:
            aba_destino.unmerge_cells('A2:C2')
        # Limpar área de dados abaixo do cabeçalho
        for row in range(3, aba_destino.max_row + 1):
            for col_idx in range(1, 4): # Colunas A, B, C
                aba_destino.cell(row=row, column=col_idx).value = None

    aba_destino.merge_cells('A2:C2')
    aba_destino['A2'] = 'Mapa_Temporal_Ocorrencia'
    aba_destino['A2'].alignment = Alignment(horizontal='center', vertical='center')

    for row_idx, row in enumerate(aba_origem.iter_rows(min_row=1, max_col=3, values_only=False), start=1):
        if row_idx == 1: # Cabeçalhos da origem (linha 1)
            for col_idx, cell in enumerate(row):
                aba_destino.cell(row=3, column=col_idx + 1, value=cell.value) # Destino: linha 3
        else: # Dados da origem (a partir da linha 2)
            for col_idx, cell in enumerate(row):
                aba_destino.cell(row=row_idx + 2, column=col_idx + 1, value=cell.value) # Destino: linha 4 em diante

    try:
        wb_destino.save(caminho_destino)
        print(f"✅ Dados de 'Mapa_Temporal_Ocorrencia' copiados para 'Agrupamentos' em '{caminho_destino}'.")
    except Exception as e:
        print(f"Erro ao salvar o arquivo '{caminho_destino}': {e}")





# Configurações iniciais de logging e warnings
logging.basicConfig(level=logging.DEBUG, format='%(levelname)s: %(message)s')
warnings.filterwarnings('ignore', category=UserWarning, module='openpyxl')


# --- Funções Auxiliares (Coloque estas no início do seu script, logo após as importações) ---

def is_prime(n):
    """Verifica se um número é primo."""
    if n < 2: return False
    for i in range(2, int(n**0.5) + 1):
        if n % i == 0: return False
    return True

def is_fibonacci(n):
    """Verifica se um número é da sequência de Fibonacci."""
    # Um número N é Fibonacci se (5*N^2 + 4) ou (5*N^2 - 4) for um quadrado perfeito
    if n < 0: return False
    val1 = 5 * n * n + 4
    val2 = 5 * n * n - 4
    return int(val1**0.5)**2 == val1 or int(val2**0.5)**2 == val2

def is_triangular(n):
    """Verifica se um número é triangular."""
    # Um número N é triangular se 8N + 1 for um quadrado perfeito
    if n < 1: return False
    val = 8 * n + 1
    return int(val**0.5)**2 == val

def is_multiple_of_3(n):
    """Verifica se um número é múltiplo de 3."""
    return n % 3 == 0

def get_dezena_row(n):
    """Retorna a linha (1-6) de uma dezena no volante da Mega Sena (1-60)."""
    if not (1 <= n <= 60): return None
    return (n - 1) // 10 + 1

def is_in_moldura(n):
    """Verifica se uma dezena está na 'moldura' do volante (bordas)."""
    # Linha 1 (1-10), Linha 6 (51-60), ou dezenas que terminam em 1 ou 0
    if 1 <= n <= 10 or 51 <= n <= 60: return True
    if n % 10 == 1 or n % 10 == 0: return True
    return False

def is_in_center(n):
    """Verifica se uma dezena está na região 'central' do volante."""
    # Assumindo o centro como linhas 2-5 e colunas 2-9
    row = get_dezena_row(n)
    col_in_row = (n - 1) % 10 + 1 # Coluna 1-baseada na sua linha
    return (2 <= row <= 5) and (2 <= col_in_row <= 9)

def calculate_soma(numbers):
    """Calcula a soma de uma lista de números."""
    return sum(numbers)

def calculate_std_dev(numbers):
    """Calcula o desvio padrão de uma lista de números."""
    return np.std(numbers) if len(numbers) > 1 else 0

def calculate_amplitude(numbers):
    """Calcula a amplitude de uma lista de números (Máx - Mín)."""
    return max(numbers) - min(numbers)

def calculate_maior_sequencia_consecutiva(numbers):
    """Calcula a maior sequência de números consecutivos em uma lista."""
    if not numbers: return 0
    sorted_nums = sorted(list(set(numbers)))
    max_seq = 0
    current_seq = 0
    for i in range(len(sorted_nums)):
        if i > 0 and sorted_nums[i] == sorted_nums[i-1] + 1:
            current_seq += 1
        else:
            current_seq = 1
        max_seq = max(max_seq, current_seq)
    return max_seq

def calculate_soma_digitos_dezenas(numbers):
    """Calcula a soma dos dígitos de todas as dezenas em uma lista."""
    return sum(int(d) for num in numbers for d in str(num))

def count_number_types(numbers):
    """Conta tipos específicos de números em uma lista (par/ímpar, primo, etc.)."""
    counts = {
        'pares': 0, 'impares': 0, 'primos': 0, 'multiplos_de_3': 0,
        'fibonacci': 0, 'triangulares': 0, 'moldura': 0, 'centro': 0,
        'primeira_linha': 0, 'ultima_linha': 0
    }
    for num in numbers:
        if num % 2 == 0: counts['pares'] += 1
        else: counts['impares'] += 1
        if is_prime(num): counts['primos'] += 1
        if is_multiple_of_3(num): counts['multiplos_de_3'] += 1
        if is_fibonacci(num): counts['fibonacci'] += 1
        if is_triangular(num): counts['triangulares'] += 1
        if is_in_moldura(num): counts['moldura'] += 1
        if is_in_center(num): counts['centro'] += 1
        if get_dezena_row(num) == 1: counts['primeira_linha'] += 1
        if get_dezena_row(num) == 6: counts['ultima_linha'] += 1
    return counts

def get_historical_dezena_probabilities(df_numeros):
    """
    Calcula a probabilidade histórica de cada dezena com base nos sorteios passados.
    Retorna um dicionário {dezena: probabilidade}.
    """
    all_drawn_numbers = []
    for col_num in range(1, 7): # De 'Número 1' a 'Número 6'
        col_name = f'Número {col_num}'
        if col_name in df_numeros.columns:
            all_drawn_numbers.extend(df_numeros[col_name].dropna().astype(int).tolist())
    
    if not all_drawn_numbers:
        return {i: 0.0 for i in range(1, 61)} # Retorna 0 para todos se não houver dados
        
    dezena_counts = pd.Series(all_drawn_numbers).value_counts().sort_index()
    total_occurrences = sum(dezena_counts.values) # Total de vezes que dezenas apareceram
    
    probabilities = {i: (dezena_counts.get(i, 0) / total_occurrences) for i in range(1, 61)}
    return probabilities

# --- Funções de Geração de Sugestão e Prova Real ---

def generate_sugestao_fut_A(current_row_data, dezena_probabilities, current_actual_numbers):
    """
    Gera a Sugestão Futura A com base nos dados da linha atual e probabilidades.
    """
    sugestao_a = []
    
    # Parâmetros da linha atual
    try:
        mmp_soma_str = str(current_row_data['MMP Soma 10 Sorteios/20 Sorteios/50 Sorteios']).split('/')[0]
        target_soma_avg = float(mmp_soma_str) if mmp_soma_str else 195.0 # Valor padrão se vazio
    except (AttributeError, IndexError, ValueError):
        target_soma_avg = 195.0 # Valor padrão em caso de erro de leitura
    
    target_pares = int(current_row_data['Números Pares']) if pd.notna(current_row_data['Números Pares']) else 3
    target_impares = int(current_row_data['Números Ímpares']) if pd.notna(current_row_data['Números Ímpares']) else 3
    
    # 1. Escolher 2-3 dezenas com alta probabilidade
    sorted_probs = sorted(dezena_probabilities.items(), key=lambda item: item[1], reverse=True)
    
    high_prob_candidates = []
    for num, prob in sorted_probs:
        if num not in current_actual_numbers: # Evitar números do sorteio atual
            high_prob_candidates.append(num)
        if len(high_prob_candidates) >= 10: break # Pega um pouco mais para ter opções

    # Seleciona as primeiras 3 que são válidas e não estão na sugestao_a
    for num in high_prob_candidates:
        if len(sugestao_a) < 3 and num not in sugestao_a:
            sugestao_a.append(num)

    # 2. Garantir pelo menos uma dezena de cada faixa matemática (primo, múltiplo de 3, Fibonacci)
    required_prime = any(is_prime(n) for n in sugestao_a)
    required_multiple_3 = any(is_multiple_of_3(n) for n in sugestao_a)
    required_fibonacci = any(is_fibonacci(n) for n in sugestao_a)

    all_numbers_shuffled = np.random.permutation(range(1, 61)).tolist() # Shuffled para adicionar variedade

    for num in all_numbers_shuffled:
        if len(sugestao_a) >= 6: break
        if num in sugestao_a or num in current_actual_numbers: continue

        if not required_prime and is_prime(num):
            sugestao_a.append(num)
            required_prime = True
        elif not required_multiple_3 and is_multiple_of_3(num):
            sugestao_a.append(num)
            required_multiple_3 = True
        elif not required_fibonacci and is_fibonacci(num):
            sugestao_a.append(num)
            required_fibonacci = True
            
    # 3. Preencher os slots restantes, tentando balancear par/ímpar e distribuição no volante
    # (Este é um algoritmo simplificado. Um modelo mais complexo usaria um otimizador.)
    while len(sugestao_a) < 6:
        current_counts = count_number_types(sugestao_a)
        
        # Priorizar par/ímpar
        if current_counts['pares'] < target_pares:
            potential_num = next((n for n in all_numbers_shuffled if n % 2 == 0 and n not in sugestao_a and n not in current_actual_numbers and 1 <= n <= 60), None)
            if potential_num: sugestao_a.append(potential_num)
        elif current_counts['impares'] < target_impares:
            potential_num = next((n for n in all_numbers_shuffled if n % 2 != 0 and n not in sugestao_a and n not in current_actual_numbers and 1 <= n <= 60), None)
            if potential_num: sugestao_a.append(potential_num)
        else: # Se a paridade estiver ok, ou se não encontrou, pega o próximo disponível
            potential_num = next((n for n in all_numbers_shuffled if n not in sugestao_a and n not in current_actual_numbers and 1 <= n <= 60), None)
            if potential_num: sugestao_a.append(potential_num)
            else: break # Não há mais números válidos para adicionar

    # Garantir que temos 6 números únicos e dentro do range [1, 60]
    sugestao_a = sorted(list(set([n for n in sugestao_a if 1 <= n <= 60])))
    
    # Se ainda não tiver 6, preencher com números aleatórios válidos
    while len(sugestao_a) < 6:
        rand_num = np.random.randint(1, 61)
        if rand_num not in sugestao_a and rand_num not in current_actual_numbers:
            sugestao_a.append(rand_num)
    
    return sorted(sugestao_a)[:6] # Retorna os 6 primeiros, ordenados

def apply_correction_fut_B(sugestao_A, next_actual_numbers, current_row_data, next_row_data):
    """
    Aplica correções à Sugestão Futura A para gerar a Sugestão Futura B,
    com base nos números reais do próximo sorteio.
    """
    sugestao_b = list(sugestao_A) # Começa com a Sugestão A

    # 1. Cálculo do vetor de correção
    soma_actual_next = calculate_soma(next_actual_numbers)
    soma_sugestao_A = calculate_soma(sugestao_A)
    
    tendencia_soma = soma_actual_next - soma_sugestao_A
    ajuste_por_numero_bruto = tendencia_soma / 6.0

    # 2. Avaliação de acertos e substituição
    common_numbers = set(sugestao_A).intersection(set(next_actual_numbers))
    
    # Números em Sugestão A que não acertaram
    non_common_sugestao_A = sorted([n for n in sugestao_A if n not in common_numbers])
    # Números em Sorteio Real próximo que não foram acertados pela Sugestão A
    non_common_actual_next = sorted([n for n in next_actual_numbers if n not in common_numbers])

    sugestao_b_temp = list(common_numbers) # Começa com os números que acertaram

    # Tentar substituir os números errados com os números reais que faltaram
    # ou seus vizinhos, priorizando proximidade.
    for num_actual in non_common_actual_next:
        if len(sugestao_b_temp) < 6:
            if num_actual not in sugestao_b_temp:
                sugestao_b_temp.append(num_actual)
    
    # Se ainda faltam números, tentar preencher com vizinhos dos acertos ou de números reais próximos
    if len(sugestao_b_temp) < 6:
        potential_neighbors = set()
        for num in list(common_numbers) + list(non_common_actual_next):
            for offset in [-1, 1]:
                neighbor = num + offset
                if 1 <= neighbor <= 60 and neighbor not in sugestao_b_temp:
                    potential_neighbors.add(neighbor)
        
        for neighbor in sorted(list(potential_neighbors), key=lambda x: dezena_probabilities.get(x, 0), reverse=True):
            if len(sugestao_b_temp) < 6 and neighbor not in sugestao_b_temp:
                sugestao_b_temp.append(neighbor)
                
    # Se ainda faltam, usar os números de Sugestão A que não acertaram,
    # talvez com um pequeno ajuste (arredondando o ajuste_por_numero_bruto)
    if len(sugestao_b_temp) < 6:
        for num_A_error in non_common_sugestao_A:
            if len(sugestao_b_temp) < 6:
                adjusted_num = int(round(num_A_error + ajuste_por_numero_bruto))
                # Garante que o número está entre 1 e 60 e não é duplicado
                if 1 <= adjusted_num <= 60 and adjusted_num not in sugestao_b_temp:
                    sugestao_b_temp.append(adjusted_num)
                else: # Se o ajuste não funcionou, tente o número original se for válido
                    if num_A_error not in sugestao_b_temp and 1 <= num_A_error <= 60:
                        sugestao_b_temp.append(num_A_error)

    # 3. Corrigir proporção par/ímpar (simplificado)
    # Apenas como um exemplo básico, sem alterar muito a seleção acima
    # current_counts_b = count_number_types(sugestao_b_temp)
    # target_pares_next = next_row_data['Números Pares'] # Ou basear na Sugestão A
    # target_impares_next = next_row_data['Números Ímpares']

    # Finalizar a sugestão B
    sugestao_b_final = sorted(list(set([n for n in sugestao_b_temp if 1 <= n <= 60])))

    while len(sugestao_b_final) < 6:
        rand_num = np.random.randint(1, 61)
        if rand_num not in sugestao_b_final:
            sugestao_b_final.append(rand_num)

    return sorted(sugestao_b_final)[:6]

# --- Sub Def para Prova Real ---
def _prova_real_sugestoes(current_row_data, sugestao_A, next_actual_numbers, sugestao_B):
    """
    Realiza uma prova real dos cálculos da Sugestão Fut A e B, imprimindo verificações.
    """
    logging.info("\n--- PROVA REAL DOS CÁLCULOS ---")
    logging.info(f"Concurso Atual: {int(current_row_data['Concurso'])}")
    logging.info(f"Sugestão Fut A: {sugestao_A} (Soma: {calculate_soma(sugestao_A)})")
    
    if next_actual_numbers is not None and len(next_actual_numbers) == 6:
        logging.info(f"Números Reais Próximo Concurso: {next_actual_numbers} (Soma: {calculate_soma(next_actual_numbers)})")
        
        acertos_A = set(sugestao_A).intersection(set(next_actual_numbers))
        logging.info(f"Acertos da Sugestão A com reais: {len(acertos_A)} ({sorted(list(acertos_A))})")

        soma_real_next = calculate_soma(next_actual_numbers)
        soma_sugestao_A = calculate_soma(sugestao_A)
        tendencia_soma_calculada = soma_real_next - soma_sugestao_A
        logging.info(f"Tendência de Soma (Real Próx - Sugestão A): {tendencia_soma_calculada}")
        
        logging.info(f"Sugestão Fut B: {sugestao_B} (Soma: {calculate_soma(sugestao_B)})")
        acertos_B = set(sugestao_B).intersection(set(next_actual_numbers))
        logging.info(f"Acertos da Sugestão B com reais: {len(acertos_B)} ({sorted(list(acertos_B))})")
        
        if len(acertos_B) >= len(acertos_A):
            logging.info("Resultado: Sugestão B tem igual ou mais acertos que Sugestão A (indicando ajuste).")
        else:
            logging.warning("Aviso: Sugestão B tem menos acertos que Sugestão A. Revise a lógica de correção.")
            
        # Verificação da proporção Par/Ímpar (simplificada)
        counts_A = count_number_types(sugestao_A)
        counts_B = count_number_types(sugestao_B)
        counts_Real_Next = count_number_types(next_actual_numbers)
        
        logging.info(f"Par/Ímpar A: {counts_A['pares']}/{counts_A['impares']} | B: {counts_B['pares']}/{counts_B['impares']} | Real Próx: {counts_Real_Next['pares']}/{counts_Real_Next['impares']}")

    else:
        logging.info("Dados do próximo sorteio não disponíveis para prova real completa de Sugestão B.")
        
    logging.info("--- FIM DA PROVA REAL ---")


# --- Função Principal para Cálculos e Escrita no Excel ---
def calcular_sugestoes_e_prova_real_em_az():
    """
    Calcula Sugestão Fut A e B, escreve na aba 'MegasenaEpreCal' a partir da coluna 'AZ',
    e executa uma prova real dos cálculos para cada linha.
    """
    excel_path = r'dados_sena\saida_tratada.xlsx'
    features_sheet_name = 'MegasenaEpreCal'
    targets_sheet_name = 'Numeros'

    logging.info(f"\n--- Iniciando cálculo de Sugestões Fut A e B e escrita em '{features_sheet_name}' (AZ em diante) ---")

    try:
        df_megasena = pd.read_excel(excel_path, sheet_name=features_sheet_name, header=0)
        df_numeros = pd.read_excel(excel_path, sheet_name=targets_sheet_name, header=0)

        # Garantir que a coluna 'Concurso' seja numérica para merge
        df_megasena['Concurso'] = pd.to_numeric(df_megasena['Concurso'], errors='coerce')
        df_numeros['Concurso'] = pd.to_numeric(df_numeros['Concurso'], errors='coerce')
        
        # Remover linhas com 'Concurso' nulo após a conversão
        df_megasena.dropna(subset=['Concurso'], inplace=True)
        df_numeros.dropna(subset=['Concurso'], inplace=True)
        
        # Ordenar para garantir que os concursos estejam em ordem crescente
        df_megasena.sort_values(by='Concurso', inplace=True)
        df_numeros.sort_values(by='Concurso', inplace=True)
        
        # Merge df_megasena com df_numeros para ter os números sorteados reais
        # junto com as features, facilitando acesso ao 'próximo sorteio'.
        # Se 'MegasenaEpreCal' não tem colunas 'Número 1'...'Número 6',
        # o sufixo '_actual' não será aplicado. O acesso deve ser direto.
        df_merged = pd.merge(df_megasena, df_numeros[['Concurso', 'Número 1', 'Número 2', 'Número 3', 'Número 4', 'Número 5', 'Número 6']],
                             on='Concurso', how='left') # Removido suffixes=('', '_actual') pois não é necessário e causou o erro

        # Calcular probabilidades históricas uma vez
        dezena_probabilities = get_historical_dezena_probabilities(df_numeros)

        # Preparar nomes das novas colunas para Sugestão Fut A e Fut B
        fut_a_cols = [f'Sugestao Fut A - Num {i+1}' for i in range(6)]
        fut_b_cols = [f'Sugestao Fut B - Num {i+1}' for i in range(6)]
        
        # Adicionar estas colunas ao DataFrame, se não existirem
        for col in fut_a_cols + fut_b_cols:
            if col not in df_merged.columns:
                df_merged[col] = pd.NA # Usar pd.NA para compatibilidade com inteiros e NaNs

        # Loop através das linhas para calcular Sugestão Fut A e B
        # Iterar até a penúltima linha para garantir que haja um 'próximo sorteio' para Fut B
        for i in range(len(df_merged)):
            current_row_data = df_merged.iloc[i]
            
            # Extrair números atuais para evitar repetição exata
            # CORREÇÃO AQUI: Acessar diretamente 'Número {j+1}' sem '_actual'
            current_actual_numbers = [current_row_data[f'Número {j+1}'] for j in range(6) if pd.notna(current_row_data[f'Número {j+1}'])]
            current_actual_numbers = [int(n) for n in current_actual_numbers]

            # Calcular Sugestão Fut A
            sugestao_A = generate_sugestao_fut_A(current_row_data, dezena_probabilities, current_actual_numbers)
            
            # Escrever Sugestão Fut A no DataFrame
            for j, num in enumerate(sugestao_A):
                df_merged.loc[i, fut_a_cols[j]] = num
            
            # Para Sugestão Fut B e Prova Real, precisamos da próxima linha
            if i + 1 < len(df_merged):
                next_row_data = df_merged.iloc[i+1]
                # CORREÇÃO AQUI: Acessar diretamente 'Número {j+1}' sem '_actual'
                next_actual_numbers = [next_row_data[f'Número {j+1}'] for j in range(6) if pd.notna(next_row_data[f'Número {j+1}'])]
                next_actual_numbers = [int(n) for n in next_actual_numbers]

                if len(next_actual_numbers) == 6:
                    sugestao_B = apply_correction_fut_B(sugestao_A, next_actual_numbers, current_row_data, next_row_data)
                    # Escrever Sugestão Fut B no DataFrame
                    for j, num in enumerate(sugestao_B):
                        df_merged.loc[i, fut_b_cols[j]] = num
                    
                    # Chamar a prova real para esta linha
                    _prova_real_sugestoes(current_row_data, sugestao_A, next_actual_numbers, sugestao_B)
                else:
                    logging.info(f"Skipping Sugestão Fut B and Prova Real for Concurso {int(current_row_data['Concurso'])}: Próximo sorteio real não disponível ou incompleto.")
            else:
                logging.info(f"Skipping Sugestão Fut B and Prova Real for Concurso {int(current_row_data['Concurso'])}: Não há próximo sorteio para comparação.")

        # --- Salvar o DataFrame atualizado de volta para a aba 'MegasenaEpreCal' ---
        # Remova as colunas 'Número X' que vieram do df_numeros, se não quiser que elas fiquem no Excel final
        # Estas colunas foram adicionadas via merge, e agora podem ser removidas se o sheet MegasenaEpreCal original não as tiver.
        # Se você quiser que as colunas 'Número 1' a 'Número 6' permaneçam no 'MegasenaEpreCal', então ajuste esta linha.
        columns_to_drop = [f'Número {j+1}' for j in range(6)]
        df_megasena_final = df_merged.drop(columns=columns_to_drop, errors='ignore')

        logging.info(f"\nSalvando resultados na aba '{features_sheet_name}'...")
        
        with pd.ExcelWriter(excel_path, engine='openpyxl', mode='a', if_sheet_exists='replace') as writer:
            df_megasena_final.to_excel(writer, sheet_name=features_sheet_name, index=False, header=True)
            
        logging.info(f"Sugestões Fut A e B salvas com sucesso em '{features_sheet_name}'.")

    except FileNotFoundError:
        logging.error(f"Erro: O arquivo '{excel_path}' não foi encontrado. Certifique-se de que ele existe no diretório 'dados_sena'.")
    except Exception as e:
        logging.error(f"Ocorreu um erro inesperado: {e}")
        import traceback
        traceback.print_exc() # Imprime o stack trace para depuração

    logging.info("--- Cálculo de Sugestões Fut A e B concluído ---")





def reorganiza():
    """
    Função que pega as colunas AT até BE e move para as colunas AN até AY
    na aba 'MegasenaEpreCal' do Excel 'saida_tratada.xlsx',
    e depois reorganiza a ordem das abas para que 'Numeros' venha antes de 'MegasenaEpreCal'.
    """
    excel_path = r'dados_sena\saida_tratada.xlsx'
    features_sheet_name = 'MegasenaEpreCal'
    targets_sheet_name = 'Numeros' # Esta é a aba 'Numeros' que você quer mover para a frente
    
    print(f"\n--- Iniciando a reorganização no arquivo: {excel_path} ---")

    try:
        # --- PARTE 1: Mover colunas AT-BE para AN-AY na aba 'MegasenaEpreCal' ---
        print(f"Movendo colunas de '{features_sheet_name}': AT-BE para AN-AY...")

        # Carregar o arquivo Excel
        # Usamos load_workbook para garantir que o arquivo não está sendo usado
        workbook = openpyxl.load_workbook(excel_path)
        
        if features_sheet_name not in workbook.sheetnames:
            print(f"Erro: Aba '{features_sheet_name}' não encontrada. Abortando reorganização de colunas.")
            return

        # Carregar a aba MegasenaEpreCal para um DataFrame
        df_megasena = pd.read_excel(excel_path, sheet_name=features_sheet_name, header=0)

        # Mapeamento de índices de coluna (0-based)
        start_col_source_idx = column_index_from_string('AT') - 1 # 45
        end_col_source_idx = column_index_from_string('BE') - 1   # 56
        num_cols_to_move = (end_col_source_idx - start_col_source_idx) + 1 # 12 colunas

        start_col_target_idx = column_index_from_string('AN') - 1 # 39
        end_col_target_idx = column_index_from_string('AY') - 1   # 50

        # Verificar se o DataFrame tem colunas suficientes
        if len(df_megasena.columns) <= end_col_source_idx:
            print(f"Aviso: O DataFrame não tem colunas suficientes até BE ({get_column_letter(end_col_source_idx + 1)}). A movimentação pode não ser completa.")
            # Continuar, mas com aviso

        # Obter os nomes das colunas a serem movidas (AT-BE)
        cols_to_move_names = df_megasena.columns[start_col_source_idx : start_col_source_idx + num_cols_to_move].tolist()
        
        # Cria um novo DataFrame com a ordem desejada e preenche com os dados
        df_new_order = pd.DataFrame(index=df_megasena.index)

        # Preenche as colunas antes de AN
        for col_name in df_megasena.columns[:start_col_target_idx]:
            df_new_order[col_name] = df_megasena[col_name]

        # Preenche as colunas de AN a AY com os dados de AT a BE
        # Cria nomes de colunas alvo para as 12 colunas de AT-BE
        target_col_names_for_moved_data = [get_column_letter(start_col_target_idx + 1 + i) for i in range(num_cols_to_move)]

        for i, col_source in enumerate(cols_to_move_names):
            if i < len(target_col_names_for_moved_data): # Garante que não exceda o limite de AY
                df_new_order[target_col_names_for_moved_data[i]] = df_megasena[col_source]
            else:
                # Este caso só ocorreria se num_cols_to_move fosse maior que o espaço AN-AY
                # o que não é o caso aqui (12 colunas para 12 espaços)
                pass 

        # Preenche as colunas depois de AY, pulando as originais de AT-BE
        # Percorre todas as colunas do DF original após AY
        for col_name in df_megasena.columns[end_col_target_idx + 1:]:
            # Só adiciona a coluna se ela NÃO FOR uma das colunas que foram movidas de AT-BE
            if col_name not in cols_to_move_names:
                df_new_order[col_name] = df_megasena[col_name]

        # Salvar o DataFrame reorganizado de volta para a aba 'MegasenaEpreCal'
        # Usamos ExcelWriter para preservar outras abas
        with pd.ExcelWriter(excel_path, engine='openpyxl', mode='a', if_sheet_exists='replace') as writer:
             df_new_order.to_excel(writer, sheet_name=features_sheet_name, index=False, header=True)
        print(f"Colunas de '{features_sheet_name}' movidas e salvas com sucesso.")

        # --- PARTE 2: Reorganizar a ordem das abas ('Numeros' antes de 'MegasenaEpreCal') ---
        print(f"Reorganizando a ordem das abas: '{targets_sheet_name}' para antes de '{features_sheet_name}'...")
        
        # Recarregar o workbook para garantir que as alterações da parte 1 foram salvas
        workbook = openpyxl.load_workbook(excel_path)
        
        if features_sheet_name not in workbook.sheetnames:
            print(f"Erro: Aba '{features_sheet_name}' não encontrada para reorganizar a ordem.")
            return
        if targets_sheet_name not in workbook.sheetnames:
            print(f"Erro: Aba '{targets_sheet_name}' não encontrada para reorganizar a ordem.")
            return

        # Obter a lista de nomes das abas na ordem atual
        sheet_names = workbook.sheetnames
        
        # Encontrar os índices das abas
        try:
            idx_megasena = sheet_names.index(features_sheet_name)
            idx_numeros = sheet_names.index(targets_sheet_name)
        except ValueError as e:
            print(f"Erro: Uma das abas não foi encontrada ao tentar reorganizar a ordem. {e}")
            return
            
        # Mover a aba 'Numeros' para a primeira posição (índice 0)
        # e 'MegasenaEpreCal' para a segunda (índice 1) para garantir a ordem exata.
        workbook.move_sheet(workbook[targets_sheet_name], offset=-idx_numeros) # Move Numeros para o início
        
        # Agora que Numeros está no início, MegasenaEpreCal pode estar em idx_megasena ou idx_megasena-1
        # Se MegasenaEpreCal já estava após Numeros, seu índice pode ter diminuído em 1
        # Se MegasenaEpreCal estava antes de Numeros, seu índice pode ter permanecido o mesmo
        
        # Para ser seguro, vamos obter o novo índice de MegasenaEpreCal
        new_sheet_names = workbook.sheetnames
        idx_megasena_after_move = new_sheet_names.index(features_sheet_name)
        
        # Move MegasenaEpreCal para a segunda posição (índice 1)
        # Offset = 1 - current_index
        workbook.move_sheet(workbook[features_sheet_name], offset=(1 - idx_megasena_after_move))


        workbook.save(excel_path)
        print(f"Ordem das abas reorganizada com sucesso: '{targets_sheet_name}' agora vem antes de '{features_sheet_name}'.")

    except FileNotFoundError:
        print(f"Erro: O arquivo '{excel_path}' não foi encontrado. Certifique-se de que ele existe no diretório correto.")
    except Exception as e:
        print(f"Ocorreu um erro durante a reorganização: {e}")

    print("--- Processo de reorganização concluído ---")



#Configurações iniciais de logging e warnings (se não estiverem já no seu TESTE.py)
logging.basicConfig(level=logging.DEBUG, format='%(levelname)s: %(message)s')
warnings.filterwarnings('ignore', category=UserWarning, module='openpyxl')

def remover_coluna_fase_lua_e_ajustar():
    """
    Remove a coluna 'Fase_Lua' da aba 'Analise_Por_Concurso' no arquivo Excel
    e ajusta as colunas restantes para a esquerda, eliminando o espaço vazio.
    """
    excel_path = r'dados_sena\saida_tratada.xlsx'
    sheet_name = 'Analise_Por_Concurso'

    logging.info(f"\n--- Iniciando a remoção da coluna 'Fase_Lua' na aba '{sheet_name}' ---")

    try:
        # Carregar a aba 'Analise_Por_Concurso'
        df_analise = pd.read_excel(excel_path, sheet_name=sheet_name, header=0)

        if 'Fase_Lua' in df_analise.columns:
            logging.info("Coluna 'Fase_Lua' encontrada. Removendo...")
            # Remover a coluna 'Fase_Lua'
            df_analise = df_analise.drop(columns=['Fase_Lua'])
            logging.info("Coluna 'Fase_Lua' removida com sucesso.")

            # Salvar o DataFrame modificado de volta para a aba 'Analise_Por_Concurso'
            # Usamos pd.ExcelWriter com engine='openpyxl' e if_sheet_exists='replace'
            # para sobrescrever a aba e garantir que o Pandas reorganize as colunas.
            logging.info(f"Salvando o DataFrame atualizado na aba '{sheet_name}'...")
            with pd.ExcelWriter(excel_path, engine='openpyxl', mode='a', if_sheet_exists='replace') as writer:
                df_analise.to_excel(writer, sheet_name=sheet_name, index=False, header=True)
            logging.info(f"Aba '{sheet_name}' atualizada e colunas ajustadas com sucesso.")
        else:
            logging.warning("Coluna 'Fase_Lua' não encontrada na aba 'Analise_Por_Concurso'. Nenhuma ação necessária.")

    except FileNotFoundError:
        logging.error(f"Erro: O arquivo '{excel_path}' não foi encontrado. Certifique-se de que ele existe no diretório 'dados_sena'.")
    except Exception as e:
        logging.error(f"Ocorreu um erro inesperado ao remover a coluna: {e}")
        import traceback
        traceback.print_exc() # Imprime o stack trace para depuração

    logging.info("--- Processo de remoção da coluna 'Fase_Lua' concluído ---")







# Configurações iniciais de logging e warnings (se não estiverem já no seu TESTE.py)
logging.basicConfig(level=logging.DEBUG, format='%(levelname)s: %(message)s')
warnings.filterwarnings('ignore', category=UserWarning, module='openpyxl')

def parse_mixed_dates(series):
    """
    Tenta parsear uma série de strings de data usando múltiplos formatos comuns.
    Primeiro tenta 'DD/MM/YYYY', e para os que falham, tenta inferir o formato
    (útil para 'YYYY-MM-DD HH:MM:SS').
    """
    # Tenta parsear com DD/MM/YYYY (comum no Brasil)
    parsed_dates = pd.to_datetime(series, format='%d/%m/%Y', errors='coerce')
    
    # Identifica as datas que falharam na primeira tentativa (resultaram em NaT)
    nan_dates_mask = parsed_dates.isna()
    
    if nan_dates_mask.any():
        logging.debug(f"Tentando inferir formato para {nan_dates_mask.sum()} datas que falharam com '%d/%m/%Y'.")
        # Para as datas que falharam, tenta inferir o formato (ex: para YYYY-MM-DD HH:MM:SS)
        # Aplica a inferência apenas às strings originais que falharam
        re_parsed_dates = pd.to_datetime(series[nan_dates_mask], errors='coerce', infer_datetime_format=True)
        
        # Atualiza a série original de datas parseadas com os resultados da segunda tentativa
        parsed_dates.loc[nan_dates_mask] = re_parsed_dates
        
    return parsed_dates

def mesclar_dados_lua_e_analise_por_etapas():
    """
    Executa a mesclagem de dados da lua na aba 'Analise_Por_Concurso' seguindo etapas:
    1. Coleta datas e concursos da aba 'Numeros', padronizando as datas e removendo espaços invisíveis.
    2. Pesquisa e mescla registros correspondentes do arquivo de dados da lua, padronizando as datas e removendo espaços invisíveis.
    3. Alinha os dados da lua com a aba 'Analise_Por_Concurso' e prepara a lista de colunas.
    4. Grava os dados na aba de destino a partir da coluna 'AF'.
    Inclui verificação extra no final para garantir que todos os registros foram pegos.
    """
    excel_path_saida = r'dados_sena\saida_tratada.xlsx'
    excel_path_lua = r'dados_lua\lua_sp_completa_1996-2030.xlsx'
    sheet_numeros = 'Numeros'
    sheet_analise = 'Analise_Por_Concurso'

    logging.info(f"\n--- Iniciando mesclagem de dados da lua na aba '{sheet_analise}' por etapas ---")

    try:
        # ETAPA 1: Pegar as datas dos jogos da aba 'Numeros'
        logging.info(f"ETAPA 1: Carregando 'Concurso' e 'Data Sorteio' da aba '{sheet_numeros}'...")
        df_numeros_datas = pd.read_excel(excel_path_saida, sheet_name=sheet_numeros, usecols=['Concurso', 'Data Sorteio'])
        
        initial_rows_numeros = len(df_numeros_datas)
        
        # Remover espaços invisíveis e converter para datetime usando a função robusta
        df_numeros_datas['Data Sorteio'] = df_numeros_datas['Data Sorteio'].astype(str).str.strip()
        df_numeros_datas['Data Sorteio'] = parse_mixed_dates(df_numeros_datas['Data Sorteio'])
        
        df_numeros_datas.dropna(subset=['Concurso', 'Data Sorteio'], inplace=True)
        logging.info(f"Linhas descartadas de '{sheet_numeros}' por Concurso/Data Sorteio inválido: {initial_rows_numeros - len(df_numeros_datas)}")
        
        # NORMALIZAR DATAS PARA APENAS A PARTE DA DATA E CONVERTER PARA STRING 'YYYY-MM-DD' PARA MERGE EXATO
        df_numeros_datas['Data_Sorteio_Normalized_Str'] = df_numeros_datas['Data Sorteio'].dt.normalize().dt.strftime('%Y-%m-%d')
        logging.info(f"Total de datas de sorteio carregadas e padronizadas para merge: {len(df_numeros_datas)}")

        # ETAPA 2: Pesquisar registros no outro documento (dados da lua)
        logging.info(f"ETAPA 2: Carregando dados da lua do arquivo '{excel_path_lua}'...")
        df_lua = pd.read_excel(excel_path_lua)
        
        # Encontrar a coluna de data no arquivo da lua de forma mais robusta
        lua_date_col = None
        possible_date_cols = ['Data', 'Date', 'data', 'date', 'Dia', 'dia'] # Tentando nomes comuns primeiro
        for col in possible_date_cols:
            if col in df_lua.columns:
                lua_date_col = col
                break
        
        if lua_date_col is None: # Se não encontrar nos nomes comuns, tenta busca genérica
            for col in df_lua.columns:
                if 'data' in str(col).lower() or 'date' in str(col).lower():
                    lua_date_col = col
                    break
        
        if lua_date_col is None:
            logging.error("Não foi possível encontrar a coluna de data no arquivo de dados da lua. Por favor, verifique o nome da coluna de data.")
            return

        initial_rows_lua = len(df_lua)
        
        # Remover espaços invisíveis e converter para datetime usando a função robusta
        df_lua[lua_date_col] = df_lua[lua_date_col].astype(str).str.strip()
        df_lua[lua_date_col] = parse_mixed_dates(df_lua[lua_date_col])
        
        df_lua.dropna(subset=[lua_date_col], inplace=True)
        logging.info(f"Linhas descartadas de dados da lua por data inválida: {initial_rows_lua - len(df_lua)}")

        # NORMALIZAR DATAS DA LUA PARA APENAS A PARTE DA DATA E CONVERTER PARA STRING 'YYYY-MM-DD' PARA MERGE EXATO
        df_lua['Data_Lua_Merge_Normalized_Str'] = df_lua[lua_date_col].dt.normalize().dt.strftime('%Y-%m-%d')
        logging.info(f"Total de registros de lua carregados e padronizados para merge: {len(df_lua)}")

        # Mesclar as datas de sorteio com os dados da lua usando as colunas normalizadas em string
        logging.info("Mesclando datas de sorteio com dados da lua (df_numeros_datas LEFT JOIN df_lua) usando strings de data normalizadas...")
        df_merged_lua_data = pd.merge(
            df_numeros_datas,
            df_lua.drop(columns=[lua_date_col], errors='ignore'), # Dropar a coluna original da data lua, manter apenas a normalizada string
            left_on='Data_Sorteio_Normalized_Str',
            right_on='Data_Lua_Merge_Normalized_Str',
            how='left'
        )
        df_merged_lua_data.drop(columns=['Data_Lua_Merge_Normalized_Str'], errors='ignore', inplace=True) # Remover coluna de merge duplicada
        logging.info(f"Linhas após merge de datas de sorteio e dados da lua: {len(df_merged_lua_data)}")
        
        # ETAPA 3: Alinhar os dados da lua com a aba 'Analise_Por_Concurso' e preparar a lista de colunas.
        logging.info(f"ETAPA 3: Carregando a aba '{sheet_analise}' para mesclagem final e alinhamento...")
        df_analise = pd.read_excel(excel_path_saida, sheet_name=sheet_analise, header=0)
        
        # Garantir que 'Concurso' é numérico e limpar NaNs
        initial_rows_analise = len(df_analise)
        df_analise['Concurso'] = pd.to_numeric(df_analise['Concurso'], errors='coerce')
        df_analise.dropna(subset=['Concurso'], inplace=True)
        logging.info(f"Linhas descartadas de '{sheet_analise}' por Concurso ausente: {initial_rows_analise - len(df_analise)}")

        if 'Concurso' not in df_analise.columns:
            logging.error(f"Erro: A aba '{sheet_analise}' não contém a coluna 'Concurso'. Impossível prosseguir com a mesclagem.")
            return

        # Alinhar os dados da lua com df_analise usando 'Concurso'
        logging.info("Mesclando dados da lua com 'Analise_Por_Concurso' pelo Concurso para alinhamento final...")
        df_final_analise = pd.merge(
            df_analise,
            df_merged_lua_data.drop(columns=['Data Sorteio', 'Data_Sorteio_Normalized_Str'], errors='ignore'), # Remover colunas de data do df_merged_lua_data
            on='Concurso',
            how='left',
            suffixes=('_analise', '_lua') # Para gerenciar colunas com nomes iguais
        )
        logging.info(f"Linhas após merge final com 'Analise_Por_Concurso': {len(df_final_analise)}")

        # Identificar as colunas de dados da lua a serem transferidas
        relevant_lua_cols_from_source = [col for col in df_lua.columns if col not in [lua_date_col, 'Data_Lua_Merge_Normalized_Str']]

        cols_to_transfer = []
        for original_col_name in relevant_lua_cols_from_source:
            if original_col_name in df_final_analise.columns:
                cols_to_transfer.append(original_col_name)
            elif f"{original_col_name}_lua" in df_final_analise.columns:
                cols_to_transfer.append(f"{original_col_name}_lua")
            else:
                logging.debug(f"Colunha '{original_col_name}' do arquivo lua não encontrada no DataFrame mesclado final.")

        # Filtrar colunas que podem conter informações de tempo (ex: 'hora', 'time')
        cols_to_transfer_final = []
        for col in cols_to_transfer:
            final_col_name_for_check = col.replace('_lua', '') 
            if 'hora' not in final_col_name_for_check.lower() and 'time' not in final_col_name_for_check.lower():
                cols_to_transfer_final.append(col)
            else:
                logging.debug(f"Colunha '{col}' (original: '{final_col_name_for_check}') filtrada por conter 'hora' ou 'time'.")

        cols_to_transfer = cols_to_transfer_final
        if not cols_to_transfer:
            logging.warning("Nenhuma coluna de dados da lua válida para transferência foi identificada após a filtragem. Nada será gravado na coluna AF em diante.")
            return

        # ETAPA 4: A ordem já está correta devido ao merge com df_analise. Não é necessária uma inversão explícita.

        # ETAPA 5: Colocar a lista (DataFrame) na aba e Excel de destino
        logging.info(f"ETAPA 5: Escrevendo dados da lua na aba '{sheet_analise}' a partir da coluna 'AF'...")
        
        wb = openpyxl.load_workbook(excel_path_saida)
        ws = wb[sheet_analise]

        af_col_idx = column_index_from_string('AF')

        # Escrever cabeçalhos das novas colunas a partir de 'AF'
        for i, col_name_full in enumerate(cols_to_transfer):
            header_name = col_name_full.replace('_lua', '')
            ws.cell(row=1, column=af_col_idx + i, value=header_name)

        # Escrever os dados para cada linha
        for r_idx, row_data in df_final_analise.iterrows():
            excel_row = r_idx + 2  # Linha 2 no Excel corresponde ao índice 0 do DataFrame
            for c_idx, col_name_full in enumerate(cols_to_transfer):
                value = row_data.get(col_name_full)
                
                # Tratar valores NaN para que apareçam vazios no Excel
                if pd.isna(value):
                    value = None 
                
                ws.cell(row=excel_row, column=af_col_idx + c_idx, value=value)
        
        # Salvar o workbook
        wb.save(excel_path_saida)
            
        logging.info(f"Dados da lua mesclados e salvos com sucesso em '{sheet_analise}' a partir da coluna 'AF'.")

        # --- VERIFICAÇÃO EXTRA FINAL ---
        logging.info("\n--- INICIANDO VERIFICAÇÃO EXTRA FINAL ---")
        
        if cols_to_transfer:
            ref_col_for_check_in_df = cols_to_transfer[0] 
            
            # Contar faltantes no DataFrame final ANTES de escrever (já foi feito no logging acima)
            # Agora, vamos verificar o resultado após a escrita no arquivo.
            df_check_after_write = pd.read_excel(excel_path_saida, sheet_name=sheet_analise, header=0)

            ref_col_excel_name = ref_col_for_check_in_df.replace('_lua', '')
            
            if ref_col_excel_name in df_check_after_write.columns:
                missing_after_write_count = df_check_after_write[ref_col_excel_name].isna().sum()
                total_rows_in_analise = len(df_check_after_write)

                logging.info(f"Total de linhas na aba '{sheet_analise}' (após gravação): {total_rows_in_analise}")
                logging.info(f"Número de registros 'esburacados' (dados da lua ausentes na coluna '{ref_col_excel_name}' após gravação): {missing_after_write_count}")
                
                if missing_after_write_count > 0:
                    logging.warning("Foram encontrados buracos na aba do Excel. Detalhes dos registros sem dados da lua:")
                    missing_data_rows = df_check_after_write[df_check_after_write[ref_col_excel_name].isna()]
                    
                    if not missing_data_rows.empty and 'Concurso' in missing_data_rows.columns:
                         # Merge para obter a Data Sorteio original para os concursos que estão faltando dados
                        missing_info = pd.merge(
                            missing_data_rows[['Concurso']], 
                            df_numeros_datas[['Concurso', 'Data Sorteio']], # Data Sorteio original (datetime)
                            on='Concurso',
                            how='left'
                        )
                        for _, row in missing_info.iterrows():
                            # Verificar se 'Data Sorteio' não é NaT antes de formatar
                            data_sorteio_str = row['Data Sorteio'].strftime('%Y-%m-%d') if pd.notna(row['Data Sorteio']) else 'N/A'
                            logging.warning(f"  Concurso: {int(row['Concurso']) if pd.notna(row['Concurso']) else 'N/A'}, Data Sorteio Original: {data_sorteio_str}")
                    else:
                        logging.warning("Não foi possível detalhar todos os registros 'esburacados' (colunas Concurso/Data Sorteio podem estar faltando ou vazias na aba 'Analise_Por_Concurso').")
                else:
                    logging.info("Todos os registros na aba 'Analise_Por_Concurso' parecem ter dados da lua preenchidos com sucesso após a gravação!")
            else:
                logging.warning(f"Não foi possível verificar os buracos na verificação final: a coluna '{ref_col_excel_name}' não foi encontrada na aba '{sheet_analise}' após a gravação.")
        else:
            logging.warning("Verificação final não realizada completamente, pois nenhuma coluna de dados da lua pôde ser identificada para verificação.")

        logging.info("--- VERIFICAÇÃO EXTRA FINAL CONCLUÍDA ---")

    except FileNotFoundError as e:
        logging.error(f"Erro: Um dos arquivos não foi encontrado: {e}. Verifique os caminhos.")
    except KeyError as e:
        logging.error(f"Erro de coluna: A coluna esperada não foi encontrada. {e}. Verifique os nomes das colunas nos arquivos Excel.")
    except Exception as e:
        logging.error(f"Ocorreu um erro inesperado: {e}")
        import traceback
        traceback.print_exc() # Imprime o stack trace para depuração

    logging.info("--- Processo de mesclagem de dados da lua concluído ---")








# Configurações iniciais de logging e warnings (se não estiverem já no seu TESTE.py)
logging.basicConfig(level=logging.DEBUG, format='%(levelname)s: %(message)s')
warnings.filterwarnings('ignore', category=UserWarning, module='openpyxl')

# --- Funções Auxiliares (reforçando a existência ou adição no seu script) ---

# Adicione esta constante para a Proporção Áurea
PHI = (1 + math.sqrt(5)) / 2 # Aproximadamente 1.618033988749895

# Sequência de Fibonacci até 60
FIBONACCI_SEQ_60 = {1, 2, 3, 5, 8, 13, 21, 34, 55} # Conjunto para busca rápida

def soma_digitos_single_number(numero):
    """Calcula a soma dos dígitos de um único número."""
    return sum(int(digito) for digito in str(numero))

def is_fibonacci_num(n):
    """Verifica se um número é da sequência de Fibonacci definida globalmente."""
    return n in FIBONACCI_SEQ_60

# --- Prova Real dos Indicadores Matemáticos ---
def _verificar_prova_real_indicadores_matematicos(df_to_check: pd.DataFrame):
    """
    Realiza uma prova real dos indicadores matemáticos calculados,
    imprimindo exemplos e verificações, adaptado para as colunas 'Número 1' a 'Número 6'.
    """
    logging.info("\n[🔍] Prova Real dos Cálculos Matemáticos Universais (BL)")
    erros = 0
    # Selecionar algumas linhas para demonstração (ex: 3 primeiras e 3 últimas)
    # Certifique-se de que a coluna 'Concurso' existe para logging
    df_sample = pd.concat([df_to_check.head(3), df_to_check.tail(3)]).drop_duplicates()

    for idx, row in df_sample.iterrows():
        try:
            # Reconstituir os números sorteados das colunas separadas
            dezenas = []
            for i in range(1, 7):
                col_name = f'Número {i}'
                if col_name in row and pd.notna(row[col_name]):
                    dezenas.append(int(row[col_name]))
                else:
                    logging.warning(f"Concurso {row.get('Concurso', 'N/A')}: Coluna '{col_name}' ausente ou vazia. Não será possível recalcular completamente.")
                    dezenas = [] # Reset para evitar cálculos com dados incompletos
                    break # Sai do loop interno se um número estiver faltando
            
            if not dezenas or len(dezenas) != 6:
                logging.warning(f"Concurso {row.get('Concurso', 'N/A')}: Não foi possível extrair 6 dezenas válidas para prova real.")
                continue

            logging.info(f"\nConcurso: {int(row.get('Concurso', idx))}") # Usa idx se 'Concurso' não existir
            logging.info(f"  Números Sorteados (extraídos): {sorted(dezenas)}")
            logging.info(f"  Indicador_PI_Fibonacci (DF): {row['Indicador_PI_Fibonacci']}")
            logging.info(f"  Proporcao_Aurea_Cluster (DF): {row['Proporcao_Aurea_Cluster']}")
            logging.info(f"  Score_PI_Phi_Harmonico (DF): {row['Score_PI_Phi_Harmonico']}")

            # --- Recalcular para verificação ---
            
            # 1. Indicador_PI_Fibonacci
            soma_total_digitos_recalc = sum(soma_digitos_single_number(n) for n in dezenas)
            resultado_pi_recalc = round((soma_total_digitos_recalc * math.pi) % 60)
            pi_fib_valor_recalc = str(resultado_pi_recalc) if is_fibonacci_num(resultado_pi_recalc) else "--"

            # 2. Proporcao_Aurea_Cluster
            pares_harmoniosos_recalc = 0
            sorted_dezenas = sorted(dezenas) # A outra IA não ordenava explicitamente, mas é bom para pares consecutivos
            for i in range(len(sorted_dezenas) - 1):
                maior = sorted_dezenas[i+1] # Já estão ordenados, então o próximo é sempre maior ou igual
                menor = sorted_dezenas[i]
                if menor == 0: continue
                razao = maior / menor
                if 1.610 <= razao <= 1.620:
                    pares_harmoniosos_recalc += 1
            resultado_cluster_recalc = "Sim" if pares_harmoniosos_recalc >= 2 else "Não"

            # 3. Score_PI_Phi_Harmonico
            soma_dezenas_recalc = sum(dezenas)
            score_pi_recalc = soma_dezenas_recalc / math.pi
            score_phi_recalc = soma_dezenas_recalc / PHI # Use a constante PHI
            score_final_recalc = round((score_pi_recalc + score_phi_recalc) / 2, 2)

            logging.info(f"  --- Recálculo para Comparação ---")
            logging.info(f"  Indicador_PI_Fibonacci (Recalc): {pi_fib_valor_recalc} {'✅' if str(pi_fib_valor_recalc) == str(row['Indicador_PI_Fibonacci']) else '❌'}")
            logging.info(f"  Proporcao_Aurea_Cluster (Recalc): {resultado_cluster_recalc} {'✅' if str(resultado_cluster_recalc) == str(row['Proporcao_Aurea_Cluster']) else '❌'}")
            logging.info(f"  Score_PI_Phi_Harmonico (Recalc): {score_final_recalc} {'✅' if round(score_final_recalc,2) == round(row['Score_PI_Phi_Harmonico'],2) else '❌'}")

            # Contar erros
            if not (str(pi_fib_valor_recalc) == str(row['Indicador_PI_Fibonacci']) and \
                    str(resultado_cluster_recalc) == str(row['Proporcao_Aurea_Cluster']) and \
                    round(score_final_recalc,2) == round(row['Score_PI_Phi_Harmonico'],2)):
                logging.warning(f"[⚠️] Linha {idx+2}: Discrepância detectada. Verifique os valores.")
                erros += 1

        except KeyError as ke:
            logging.error(f"Erro de coluna ao tentar prova real para Concurso {row.get('Concurso', 'N/A')}: {ke}. Verifique os nomes das colunas.")
            erros += 1
        except Exception as e:
            logging.error(f"Erro inesperado na prova real para Concurso {row.get('Concurso', 'N/A')}: {e}")
            erros += 1
            
    if erros == 0:
        logging.info("[✅] Todos os cálculos de prova real batem!")
    else:
        logging.error(f"[❌] Total de linhas com discrepância na prova real: {erros}")
    logging.info("\n--- FIM DA PROVA REAL DOS CÁLCULOS MATEMÁTICOS UNIVERSAIS (BL) ---")


# --- Função Principal para Adicionar Indicadores a partir da BL ---
def calcular_indicadores_matematicos_universais_em_bl():
    """
    Calcula e adiciona as colunas 'Indicador_PI_Fibonacci',
    'Proporcao_Aurea_Cluster' e 'Score_PI_Phi_Harmonico'
    ao DataFrame da aba 'MegasenaEpreCal' no arquivo Excel,
    posicionando-as a partir da coluna 'BL'.
    """
    excel_path = r'dados_sena\saida_tratada.xlsx'
    sheet_name = 'MegasenaEpreCal' # As novas colunas vão para esta aba

    logging.info(f"\n--- Iniciando cálculo dos Indicadores Matemáticos Universais na aba '{sheet_name}' (a partir de BL) ---")

    try:
        # Carregar a aba 'MegasenaEpreCal'
        df_mega = pd.read_excel(excel_path, sheet_name=sheet_name, header=0)

        # Garantir que a coluna 'Concurso' seja numérica
        df_mega['Concurso'] = pd.to_numeric(df_mega['Concurso'], errors='coerce')
        df_mega.dropna(subset=['Concurso'], inplace=True)
        df_mega.sort_values(by='Concurso', inplace=True)
        
        # Precisamos dos números sorteados. Se eles não estão na MegasenaEpreCal,
        # precisaremos carregá-los da aba 'Numeros' e fazer um merge.
        # No entanto, a instrução diz "DataFrame com pelo menos a coluna 'Números Sorteados'
        # contendo uma string com os 6 números do sorteio separados por vírgula"
        # e o exemplo da outra AI usa `df.iterrows()` com `row['Números Sorteados']`.
        # Se 'Números Sorteados' não existir na 'MegasenaEpreCal', faremos um merge com 'Numeros'.

        # VERIFICAÇÃO IMPORTANTE: A ABA `MegasenaEpreCal` TEM AS COLUNAS `Número 1` a `Número 6`?
        # Ou ela tem uma única coluna `Números Sorteados` como string?
        # A instrução inicial para a função anterior (`calcular_sugestoes_e_prova_real_em_az`)
        # implica que 'MegasenaEpreCal' tem features e 'Numeros' tem os números sorteados.
        # Para ser consistente com a correção anterior e com a maioria das suas funções,
        # vou assumir que você tem 'Número 1' a 'Número 6' na aba 'Numeros' e precisará
        # fazer um merge para trazer esses dados para 'MegasenaEpreCal' antes dos cálculos.

        # Carregar 'Numeros' e mesclar com 'MegasenaEpreCal'
        df_numeros_raw = pd.read_excel(excel_path, sheet_name='Numeros', header=0)
        df_numeros_raw['Concurso'] = pd.to_numeric(df_numeros_raw['Concurso'], errors='coerce')
        df_numeros_raw.dropna(subset=['Concurso'], inplace=True)

        # Seleciona apenas as colunas de números da aba 'Numeros' para o merge
        cols_to_merge = ['Concurso'] + [f'Número {i}' for i in range(1, 7)]
        df_numeros_selected = df_numeros_raw[cols_to_merge]
        
        # Realiza o merge. Se 'MegasenaEpreCal' já tiver colunas com os mesmos nomes,
        # o Pandas adicionará sufixos (e isso foi a causa do erro anterior).
        # Aqui, vamos garantir que estamos mesclando os números REAIS para calculos.
        # Não adicionaremos sufixos, esperando que 'MegasenaEpreCal' não tenha essas colunas.
        # Se a 'MegasenaEpreCal' *já tiver* essas colunas e você quiser usar as dela,
        # então o merge abaixo não seria necessário, e você precisaria ajustar a extração de dezenas.
        
        df_combined = pd.merge(df_mega, df_numeros_selected, on='Concurso', how='left')

        # Listas para armazenar os resultados dos cálculos
        resultados_pi_fib = []
        resultados_phi_cluster = []
        resultados_score = []

        for index, row in df_combined.iterrows():
            dezenas = []
            for i in range(1, 7):
                col_name = f'Número {i}'
                if col_name in row and pd.notna(row[col_name]):
                    dezenas.append(int(row[col_name]))
            
            if not dezenas or len(dezenas) != 6:
                logging.warning(f"Concurso {row.get('Concurso', 'N/A')}: Não foi possível extrair 6 dezenas válidas. Preenchendo com NA.")
                resultados_pi_fib.append("--")
                resultados_phi_cluster.append("Não")
                resultados_score.append(np.nan)
                continue # Pula para a próxima linha

            # -----------------------------------
            # 1. Indicador_PI_Fibonacci
            soma_total_digitos = sum(soma_digitos_single_number(n) for n in dezenas)
            resultado_pi = round((soma_total_digitos * math.pi) % 60)
            pi_fib_valor = str(resultado_pi) if is_fibonacci_num(resultado_pi) else "--"
            resultados_pi_fib.append(pi_fib_valor)

            # -----------------------------------
            # 2. Proporcao_Aurea_Cluster
            pares_harmoniosos = 0
            sorted_dezenas = sorted(dezenas) # Ordenar para pares consecutivos
            for i in range(len(sorted_dezenas) - 1):
                maior = sorted_dezenas[i+1]
                menor = sorted_dezenas[i]
                if menor == 0: continue  # evitar divisão por zero
                razao = maior / menor
                if 1.610 <= razao <= 1.620:
                    pares_harmoniosos += 1
            resultado_cluster = "Sim" if pares_harmoniosos >= 2 else "Não"
            resultados_phi_cluster.append(resultado_cluster)

            # -----------------------------------
            # 3. Score_PI_Phi_Harmonico
            soma_dezenas = sum(dezenas)
            score_pi = soma_dezenas / math.pi
            score_phi = soma_dezenas / PHI # Usando a constante PHI
            score_final = round((score_pi + score_phi) / 2, 2)
            resultados_score.append(score_final)

        # Adiciona as colunas ao DataFrame combinado
        df_combined['Indicador_PI_Fibonacci'] = resultados_pi_fib
        df_combined['Proporcao_Aurea_Cluster'] = resultados_phi_cluster
        df_combined['Score_PI_Phi_Harmonico'] = resultados_score

        # --- Realizar a Prova Real com o DataFrame combinado ---
        _verificar_prova_real_indicadores_matematicos(df_combined)

        # --- Salvar o DataFrame atualizado de volta para a aba 'MegasenaEpreCal' ---
        # Primeiramente, vamos remover as colunas 'Número 1' a 'Número 6' que foram
        # mescladas temporariamente do df_numeros, se a aba MegasenaEpreCal original não as tiver.
        # Isso evita duplicação de dados se MegasenaEpreCal não precisar delas.
        cols_to_drop_from_merge = [f'Número {i}' for i in range(1, 7)]
        df_final = df_combined.drop(columns=cols_to_drop_from_merge, errors='ignore')

        logging.info(f"\nSalvando resultados na aba '{sheet_name}' a partir da coluna 'BL'...")
        
        # Para escrever a partir de uma coluna específica, precisamos do openpyxl puro
        # e determinar o índice da coluna 'BL'.
        
        # Carregar o workbook existente
        wb = openpyxl.load_workbook(excel_path)
        
        # Se a aba já existe, remova-a para reescrever
        if sheet_name in wb.sheetnames:
            std = wb[sheet_name]
            wb.remove(std)
        
        # Crie uma nova aba com o mesmo nome
        ws = wb.create_sheet(sheet_name)
        
        # Escrever o cabeçalho original e os dados
        for r_idx, r in enumerate(dataframe_to_rows(df_final, index=False, header=True)):
            # Determinar a coluna de início ('A' para as colunas existentes, 'BL' para as novas)
            start_col_idx = 1 # Coluna A
            
            # Cabeçalhos
            if r_idx == 0:
                for c_idx, value in enumerate(r):
                    ws.cell(row=1, column=start_col_idx + c_idx, value=value)
            else:
                for c_idx, value in enumerate(r):
                    ws.cell(row=r_idx + 1, column=start_col_idx + c_idx, value=value)

        # Mover as colunas 'Indicador_PI_Fibonacci', 'Proporcao_Aurea_Cluster', 'Score_PI_Phi_Harmonico'
        # para a posição correta, a partir de 'BL'.
        # Primeiro, obtenha os índices das colunas que queremos mover
        col_names_to_move = ['Indicador_PI_Fibonacci', 'Proporcao_Aurea_Cluster', 'Score_PI_Phi_Harmonico']
        
        # Posição de início para 'BL' (coluna 64)
        target_start_col_index = column_index_from_string('BL')
        
        # Criar uma cópia do DataFrame com as colunas na ordem desejada para salvar
        # Isso é mais fácil do que manipular células com openpyxl diretamente
        # Vamos reconstruir o DataFrame para que a ordem das colunas esteja correta
        
        # Colunas originais (excluindo as novas)
        original_cols = [col for col in df_final.columns if col not in col_names_to_move]
        
        # Reordenar o DataFrame para que as novas colunas apareçam no final
        # e depois usar o to_excel diretamente com o column_start=get_column_letter(target_start_col_index)
        # NÃO, isso não funciona com to_excel diretamente para especificar a coluna inicial de escrita.
        # A maneira mais robusta é reescrever o DataFrame completo.
        
        # Alternativa: Escrever o DataFrame completo e depois reordenar/ajustar
        # a posição das colunas no Pandas antes de salvar.
        # Para forçar o posicionamento em 'BL', é mais fácil fazer um drop/insert no Pandas
        # e depois salvar o DF já organizado.
        
        # Colunas que serão movidas
        cols_data_to_move = df_final[col_names_to_move]
        
        # Remover as colunas que serão movidas da sua posição atual
        df_final = df_final.drop(columns=col_names_to_move)

        # Inserir as colunas na posição 'BL' (que é a coluna 64, índice 63)
        # O índice para insert é 0-based.
        # O número de colunas antes de BL é 63 (A=0, ..., BK=62).
        # Então, as novas colunas devem começar no índice 63.
        
        # Primeiro, certifique-se de que o DataFrame tem pelo menos o número de colunas necessárias
        # para que o índice de inserção não seja maior que o tamanho atual.
        # Se o dataframe tiver menos de 63 colunas, o insert no índice 63 falhará.
        # Para evitar isso, podemos simplesmente concatenar no final e renomear.
        
        # Criar um novo DataFrame com as colunas na ordem correta
        new_df_columns_ordered = original_cols + col_names_to_move
        
        # Reordenar o DataFrame
        df_final_reordered = df_combined[new_df_columns_ordered]
        
        # Remover colunas mescladas do df_numeros se MegasenaEpreCal não as tiver originalmente
        df_final_reordered = df_final_reordered.drop(columns=cols_to_drop_from_merge, errors='ignore')

        # Agora, para garantir a escrita a partir de 'BL', precisamos de uma abordagem de baixo nível
        # ou aceitar que o pandas escreverá as colunas em sequência.
        # Para garantir 'BL', as colunas anteriores ('A' até 'BK') devem estar preenchidas com dados
        # válidos ou com NaN para ocupar o espaço.

        # A forma mais limpa é:
        # 1. Obter o índice da coluna BL.
        # 2. Criar um novo DataFrame vazio com o número certo de colunas até BL-1.
        # 3. Copiar os dados existentes da MegasenaEpreCal para esse novo DF.
        # 4. Inserir as novas colunas a partir de BL.
        
        # Simplificando a estratégia de escrita para garantir a posição 'BL':
        # Escrever o DataFrame original (df_mega) primeiro.
        # Depois, adicionar as novas colunas explicitamente ao workbook/worksheet em 'BL'.

        # Método 1: Escrever o DF completo e depois "mover" visualmente as colunas no Excel (não ideal).
        # df_final.to_excel(writer, sheet_name=sheet_name, index=False, header=True)

        # Método 2 (Melhor para posicionamento em coluna BL): Usar openpyxl diretamente
        # Carregar o workbook para manipulação de células
        wb = openpyxl.load_workbook(excel_path)
        
        if sheet_name not in wb.sheetnames:
            # Isso não deve acontecer se você carregou df_mega com sucesso, mas para robustez.
            ws = wb.create_sheet(sheet_name)
        else:
            ws = wb[sheet_name]
            
        # Obter o índice da coluna 'BL'
        bl_col_idx = column_index_from_string('BL')
        
        # Escrever os cabeçalhos das novas colunas a partir de 'BL'
        for i, col_name in enumerate(col_names_to_move):
            ws.cell(row=1, column=bl_col_idx + i, value=col_name)

        # Escrever os dados das novas colunas
        for r_idx, row_data in df_combined.iterrows():
            # A linha 2 no Excel corresponde ao índice 0 do DataFrame
            excel_row = r_idx + 2 
            for c_idx, col_name in enumerate(col_names_to_move):
                ws.cell(row=excel_row, column=bl_col_idx + c_idx, value=row_data[col_name])

        # Salvar o workbook
        wb.save(excel_path)
            
        logging.info(f"Indicadores Matemáticos Universais salvos com sucesso em '{sheet_name}' a partir da coluna 'BL'.")

    except FileNotFoundError:
        logging.error(f"Erro: O arquivo '{excel_path}' não foi encontrado. Certifique-se de que ele existe no diretório 'dados_sena'.")
    except Exception as e:
        logging.error(f"Ocorreu um erro inesperado: {e}")
        import traceback
        traceback.print_exc() # Imprime o stack trace para depuração

    logging.info("--- Cálculo dos Indicadores Matemáticos Universais concluído ---")




# --- FUNÇÕES QUE CHAMAM O TEMPLATE (AGORA PASSAM caminho_origem e caminho_destino) ---

def copiar_e_colar_trios_frequentes(caminho_origem, caminho_destino): # Usando caminho_origem, caminho_destino
    """Copia Combinacoes_Trios_Mais_Freq para E:F de Agrupamentos."""
    template_copiar_secao_para_agrupamentos(
        caminho_origem=caminho_origem, # CORRIGIDO AQUI
        caminho_destino=caminho_destino, # CORRIGIDO AQUI
        nome_aba_origem='Combinacoes_Trios_Mais_Freq',
        texto_cabecalho_mesclado='Combinacoes_Trios_Mais_Freq',
        linha_inicio_cabecalho_mesclado=1,
        coluna_inicio_mesclagem_cabecalho=5,
        coluna_fim_mesclagem_cabecalho=6,
        linha_inicio_dados_destino=2,
        mapeamento_colunas_destino={
            1: 5, # Coluna 1 (A) da origem vai para coluna 5 (E) do destino
            2: 6  # Coluna 2 (B) da origem vai para coluna 6 (F) do destino
        }
    )

def copiar_e_colar_combinacoes_pares_frequentes(caminho_origem, caminho_destino): # Usando caminho_origem, caminho_destino
    """Copia Combinacoes_Pares_Mais_Freq para H:I de Agrupamentos."""
    template_copiar_secao_para_agrupamentos(
        caminho_origem=caminho_origem, # CORRIGIDO AQUI
        caminho_destino=caminho_destino, # CORRIGIDO AQUI
        nome_aba_origem='Combinacoes_Pares_Mais_Freq',
        texto_cabecalho_mesclado='Combinacoes_Pares_Mais_Freq',
        linha_inicio_cabecalho_mesclado=1,
        coluna_inicio_mesclagem_cabecalho=8,
        coluna_fim_mesclagem_cabecalho=9,
        linha_inicio_dados_destino=2,
        mapeamento_colunas_destino={
            1: 8,
            2: 9
        }
    )

def copiar_e_colar_ritmo_numerico(caminho_origem, caminho_destino): # Usando caminho_origem, caminho_destino
    """Copia Ritmo_Numerico para K:N de Agrupamentos."""
    template_copiar_secao_para_agrupamentos(
        caminho_origem=caminho_origem, # CORRIGIDO AQUI
        caminho_destino=caminho_destino, # CORRIGIDO AQUI
        nome_aba_origem='Ritmo_Numerico',
        texto_cabecalho_mesclado='Ritmo_Numerico',
        linha_inicio_cabecalho_mesclado=1,
        coluna_inicio_mesclagem_cabecalho=11, # K
        coluna_fim_mesclagem_cabecalho=14,    # N (K, L, M, N)
        linha_inicio_dados_destino=2,
        mapeamento_colunas_destino={
            1: 11, # Coluna 1 (A) da origem ('Dezena') vai para coluna K (11) do destino
            2: 12, # Coluna 2 (B) da origem ('Ritmo_Ultimos_100_Conc') vai para coluna L (12) do destino
            3: 13, # Coluna 3 (C) da origem ('Ritmo_Ultimos_200_Conc') vai para coluna M (13) do destino
            4: 14  # Coluna 4 (D) da origem ('Ritmo_Todos_Conc') vai para coluna N (14) do destino
        }
    )

# Sua nova função, AGORA CORRETAMENTE CHAMANDO O TEMPLATE com os parâmetros certos:
def copiar_e_colar_Atraso_Atual_Dezenas(caminho_origem, caminho_destino): # Usando caminho_origem, caminho_destino
    """Copia dados de 'Atraso_Atual_Dezenas' para Agrupamentos."""
    template_copiar_secao_para_agrupamentos(
        caminho_origem=caminho_origem, # CORRIGIDO AQUI
        caminho_destino=caminho_destino, # CORRIGIDO AQUI
        nome_aba_origem='Atraso_Atual_Dezenas',
        texto_cabecalho_mesclado='Atraso_Atual_Dezenas',
        linha_inicio_cabecalho_mesclado=1, # Cabeçalho na linha 1
        coluna_inicio_mesclagem_cabecalho=16,  # Coluna P (16) para mesclagem
        coluna_fim_mesclagem_cabecalho=18,     # Coluna R (18) para mesclagem (mescla P, Q, R)
        linha_inicio_dados_destino=2,          # Dados a partir da linha 2
        mapeamento_colunas_destino={
            1: 16, # Coluna 1 (A) da origem vai para coluna 16 (P) do destino
            2: 17, # Coluna 2 (B) da origem vai para coluna 17 (Q) do destino
            3: 18  # Coluna 3 (C) da origem vai para coluna 18 (R) do destino
        }
    )
def copiar_e_colar_Frequencia_Dezenas(caminho_origem, caminho_destino):
    """Copia dados de 'Outra_Aba' para A:B de Agrupamentos, a partir da linha 5."""
    template_copiar_secao_para_agrupamentos(
        caminho_origem=caminho_origem, # CORRIGIDO AQUI
        caminho_destino=caminho_destino, # CORRIGIDO AQUI
        nome_aba_origem='Frequencia_Dezenas', # Supondo que você tenha esta aba no analise_mega_sena.xlsx
        texto_cabecalho_mesclado='Frequencia_Dezenas',
        linha_inicio_cabecalho_mesclado=1, # Cabeçalho na linha 5
        coluna_inicio_mesclagem_cabecalho=20,  # Coluna A para mesclagem
        coluna_fim_mesclagem_cabecalho=21,     # Coluna B para mesclagem
        linha_inicio_dados_destino=2,      # Dados a partir da linha 6 (imediatamente abaixo do cabeçalho da linha 5)
        mapeamento_colunas_destino={1: 20,2: 21 }
    )



# # --- Exemplo de uma NOVA FUNÇÃO que cola a partir da linha 5 ---
# def copiar_e_colar_nova_secao_exemplo(caminho_origem, caminho_destino):
#     """Copia dados de 'Outra_Aba' para A:B de Agrupamentos, a partir da linha 5."""
#     template_copiar_secao_para_agrupamentos(
        #   caminho_origem=caminho_origem, # CORRIGIDO AQUI
        #   caminho_destino=caminho_destino, # CORRIGIDO AQUI
#         nome_aba_origem='Outra_Aba_Com_Dados', # Supondo que você tenha esta aba no analise_mega_sena.xlsx
#         texto_cabecalho_mesclado='Minha Nova Seção a Partir da Linha 5',
#         linha_inicio_cabecalho_mesclado=5, # Cabeçalho na linha 5
#         coluna_inicio_mesclagem_cabecalho=1,  # Coluna A para mesclagem
#         coluna_fim_mesclagem_cabecalho=2,     # Coluna B para mesclagem
#         linha_inicio_dados_destino=6,      # Dados a partir da linha 6 (imediatamente abaixo do cabeçalho da linha 5)
#         mapeamento_colunas_destino={
#             1: 1, # Coluna 1 (A) da origem vai para coluna 1 (A) do destino
#             2: 2  # Coluna 2 (B) da origem vai para coluna 2 (B) do destino
#         }
#     )

def apagar_linha_megasena_simples():
    wb = openpyxl.load_workbook(caminho_destino)
    ws_megasena = wb['MegasenaEpreCal']
    
    if ws_megasena.max_row >= 3:
        ws_megasena.delete_rows(3, 1)
    wb.save(caminho_destino)

def ajustar_datas_todas_abas_simples():
    wb = openpyxl.load_workbook(caminho_destino)
    
    # Itera sobre todas as abas na pasta de trabalho
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        
        # Itera sobre todas as linhas da aba (a partir da segunda, assumindo cabeçalhos)
        # e sobre todas as colunas
        for row_index in range(2, ws.max_row + 1):
            for col_index in range(1, ws.max_column + 1): # Itera por todas as colunas
                cell = ws.cell(row=row_index, column=col_index)
                
                if isinstance(cell.value, datetime):
                    # Se já é um objeto datetime, formata para dd/mm/aaaa
                    cell.value = cell.value.strftime("%d/%m/%Y")
                elif isinstance(cell.value, str):
                    try:
                        data_obj = None
                        # Tenta parsear formatos comuns de string de data
                        if '/' in cell.value and len(cell.value) == 10: # Ex: 01/01/2023
                            data_obj = datetime.strptime(cell.value, "%d/%m/%Y")
                        elif '-' in cell.value and len(cell.value) == 10: # Ex: 2023-01-01
                            data_obj = datetime.strptime(cell.value, "%Y-%m-%d")
                        elif '.' in cell.value and len(cell.value) == 10: # Ex: 01.01.2023
                            data_obj = datetime.strptime(cell.value, "%d.%m.%Y")
                        
                        if data_obj:
                            # Se a string foi parseada com sucesso, atualiza a célula para o formato padrão
                            cell.value = data_obj.strftime("%d/%m/%Y")
                    except ValueError:
                        # Se a string não for uma data válida, ignora
                        pass
                # Se não for string nem datetime, ignora (números, booleanos, etc.)
                
    wb.save(caminho_destino)


def aguardar_confirmacao(mensagem="Deseja continuar? (Y/N): "):
    while True:
        resposta = input(mensagem).strip().upper()
        if resposta == "Y":
            break
        else:
            print("Aguardando confirmação positiva para continuar...")

def apagar_ultima_linha_com_valor_2():
    wb = load_workbook(caminho_destino)
    ws = wb['MegasenaEpreCal']

    ultima_linha_com_2 = None
    for row in range(ws.max_row, 0, -1):
        celula = ws[f'A{row}']
        if celula.value == 2:
            ultima_linha_com_2 = row
            break

    if ultima_linha_com_2:
        ws.delete_rows(ultima_linha_com_2, 1)
        wb.save(caminho_destino)
        print(f'✅ Linha {ultima_linha_com_2} com valor 2 na coluna A foi apagada com sucesso.')
    else:
        print('⚠️ Nenhuma linha com valor 2 encontrada na coluna A.')





 # 1. Pares
def preencher_par(linha):
    numeros = str(linha.get('Números Sorteados', ''))
    pares = [int(n) for n in numeros.split(',') if int(n) % 2 == 0]
    return f"{1 if pares else 0},[{','.join(map(str, pares))}]"

# 2. Ímpares
def preencher_impar(linha):
    numeros = str(linha.get('Números Sorteados', ''))
    impares = [int(n) for n in numeros.split(',') if int(n) % 2 != 0]
    return f"{1 if impares else 0},[{','.join(map(str, impares))}]"

# 3. Primos
def preencher_primo(linha):
    def eh_primo(n):
        return n > 1 and all(n % i != 0 for i in range(2, int(n**0.5) + 1))
    numeros = str(linha.get('Números Sorteados', ''))
    primos = [int(n) for n in numeros.split(',') if eh_primo(int(n))]
    return f"{1 if primos else 0},[{','.join(map(str, primos))}]"

# 4. Sequência de 2
def preencher_sequencia2(linha):
    nums = sorted([int(n) for n in linha.get('Números Sorteados', '').split(',')])
    sequencias = [[nums[i], nums[i+1]] for i in range(len(nums)-1) if nums[i+1] - nums[i] == 1]
    primeira = sequencias[0] if sequencias else []
    prob = 0.19 if primeira else 0.00
    return f"{1 if primeira else 0},[{','.join(map(str, primeira))}],{prob:.2f}"

# 5. Sequência de 3
def preencher_sequencia3(linha):
    nums = sorted([int(n) for n in linha.get('Números Sorteados', '').split(',')])
    sequencias = [[nums[i], nums[i+1], nums[i+2]] for i in range(len(nums)-2)
                  if nums[i+1] - nums[i] == 1 and nums[i+2] - nums[i+1] == 1]
    primeira = sequencias[0] if sequencias else []
    prob = 0.14 if primeira else 0.00
    return f"{1 if primeira else 0},[{','.join(map(str, primeira))}],{prob:.2f}"

# 6. Divisíveis
def preencher_divisivel(linha, divisor):
    nums = [int(n) for n in linha.get('Números Sorteados', '').split(',')]
    filtrados = [n for n in nums if n % divisor == 0]
    return f"{1 if filtrados else 0},[{','.join(map(str, filtrados))}]"

# 7. Proximidade com número fixo
def preencher_proximidade(linha, base):
    nums = [int(n) for n in linha.get('Números Sorteados', '').split(',')]
    vizinhos = [n for n in nums if abs(n - base) <= 1]
    prob_passada = 0.07 if vizinhos else 0.00
    prob_futura = 0.03 if vizinhos else 0.00
    return f"{1 if vizinhos else 0},[{','.join(map(str, vizinhos))}],{prob_passada:.2f},{prob_futura:.2f}"

# 8. Prêmio Alto
def preencher_premio_alto(linha):
    premio = linha.get('Premio 6 acertos (R$)', 0)
    nums = str(linha.get('Números Sorteados', ''))
    selecionados = [int(n) for n in nums.split(',')] if premio > 1000000 else []
    prob = 0.21 if selecionados else 0.00
    return f"{1 if selecionados else 0},[{','.join(map(str, selecionados))}],{prob:.2f}"

# 9. Fase da Lua + Signo
def preencher_fase_lua_signo(linha):
    fases = {'Nova': 1, 'Crescente': 2, 'Minguante': 3, 'Cheia': 4}
    signos = {
        'Áries': 1, 'Touro': 2, 'Gêmeos': 3, 'Câncer': 4,
        'Leão': 5, 'Virgem': 6, 'Libra': 7, 'Escorpião': 8,
        'Sagitário': 9, 'Capricórnio': 10, 'Aquário': 11, 'Peixes': 12
    }
    fase_nome = str(linha.get('Fase Nome', 'Indefinido'))
    signo_nome = str(linha.get('Signo Lua', 'Indefinido'))

    fase_num = fases.get(fase_nome.strip(), 0)
    signo_num = signos.get(signo_nome.strip(), 0)
    prob_fase = 0.12 if fase_num > 0 else 0.00
    prob_signo = 0.18 if signo_num > 0 else 0.00
    return f"1,{fase_num},{prob_fase:.2f},{signo_num},{prob_signo:.2f}"

#1. Função para montar a matriz Mega-Sena (6 linhas × 10 colunas)
def construir_matriz():
    return [[i + j * 10 + 1 for i in range(10)] for j in range(6)]  # 1 a 60


#🟦 2. Detectar números sorteados em diagonal
def detectar_diagonais(linha):
    matriz = construir_matriz()
    nums = [int(n) for n in linha.get('Números Sorteados', '').split(',')]
    
    # Mapear posições (r, c) dos números sorteados
    posicoes = {}
    for r in range(6):
        for c in range(10):
            valor = matriz[r][c]
            if valor in nums:
                posicoes[valor] = (r, c)

    diagonais = []

    for num in posicoes:
        r, c = posicoes[num]
        sequencia = [num]

        # Diagonal ↘
        for i in range(1, 4):
            r2 = r + i
            c2 = c + i
            if r2 < 6 and c2 < 10:
                valor = matriz[r2][c2]
                if valor in nums:
                    sequencia.append(valor)
                else:
                    break

        if len(sequencia) >= 2:
            diagonais.append(sequencia)

    # Escolher maior diagonal encontrada
    if diagonais:
        maior = max(diagonais, key=len)
        prob = 0.05 + 0.02 * (len(maior) - 2)
        return f"1,[{','.join(map(str, maior))}],{prob:.2f}"
    else:
        return "0,[],0.00"
    

def detectar_diagonal_n(linha, tamanho):
    resultado = detectar_diagonais(linha)
    partes = resultado.split(',')
    nums = partes[1].strip('[]').split(',')

    if len(nums) == tamanho:
        return resultado
    else:
        return "0,[],0.00"




#⬅️ 3. Detectar padrão em “L”
def detectar_padrao_L(linha):
    matriz = construir_matriz()  # Deve retornar uma matriz 6x10 com os números sorteáveis
    try:
        nums = [int(n) for n in linha.get('Números Sorteados', '').split(',')]
    except (ValueError, AttributeError):
        return "0,[],0,0"  # Nenhum padrão detectado

    tipos_encontrados = []

    for r in range(6):
        for c in range(10):
            base = matriz[r][c]

            # L normal (vertical com pé à direita)
            if r + 1 < 6 and c + 1 < 10:
                cima = base
                baixo = matriz[r + 1][c]
                lado = matriz[r + 1][c + 1]
                if all(n in nums for n in [cima, baixo, lado]):
                    tipos_encontrados.append((1, [cima, baixo, lado], r * 10 + c))

            # L deitado (horizontal com pé pra baixo)
            if r + 1 < 6 and c + 2 < 10:
                esq = base
                dir = matriz[r][c + 1]
                perna = matriz[r + 1][c + 1]
                if all(n in nums for n in [esq, dir, perna]):
                    tipos_encontrados.append((2, [esq, dir, perna], r * 10 + c))

            # L invertido (vertical com pé à esquerda)
            if r + 1 < 6 and c - 1 >= 0:
                cima = base
                baixo = matriz[r + 1][c]
                lado = matriz[r + 1][c - 1]
                if all(n in nums for n in [cima, baixo, lado]):
                    tipos_encontrados.append((3, [cima, baixo, lado], r * 10 + c))

            # L invertido deitado (horizontal com pé pra cima)
            if r - 1 >= 0 and c + 2 < 10:
                esq = base
                dir = matriz[r][c + 1]
                perna = matriz[r - 1][c + 1]
                if all(n in nums for n in [esq, dir, perna]):
                    tipos_encontrados.append((4, [esq, dir, perna], r * 10 + c))

    if tipos_encontrados:
        tipo, pos, origem = tipos_encontrados[0]
        return f"1,[{','.join(map(str, pos))}],{origem},{tipo}"
    else:
        return "0,[],0,0"
    
# 📋 Exemplos de retorno:
# - 1,[11,21,22],P11L1 → L normal
# - 1,[12,13,23],P12L2 → L deitado
# - 1,[14,24,23],P14L3 → L invertido
# - 1,[15,16,6],P15L4  → L invertido deitado

#  Novo Formato de Retorno
# | Campo | Descrição | 
# | 1 ou 0 | Indica se padrão foi encontrado | 
# | [n1,n2,n3] | Números que formam o padrão | 
# | origem | Índice base da matriz onde o padrão foi detectado | 
# | tipo | Tipo do L detectado (1 a 4) | 

            




# 1. Frequência de posições na matriz
def freq_matriz_posicao(linha, mapa_ausencias_hist):
    try:
        ausentes = eval(linha['Dezenas_Ausentes'])
    except:
        ausentes = []

    frequentes = [n for n in ausentes if mapa_ausencias_hist.get(n, 0) >= 3]
    prob = sum(mapa_ausencias_hist.get(n, 0) for n in frequentes) / max(1, len(mapa_ausencias_hist)) / 10
    status = 1 if frequentes else 0
    return f"{status},[{','.join(map(str, frequentes))}],{prob:.2f}"

# 2. Probabilidade condicional (base fictícia)
def prob_condicional(linha):
    condicoes = linha.get('Probabilidades_Condicionais', {})
    alvos = [int(n) for n in condicoes.get('Gatilho', [])]
    prob = float(condicoes.get('Valor', 0.0))
    return f"{1 if alvos else 0},[{','.join(map(str, alvos))}],{prob:.2f}"

# 3. Tendência crescente
def tendencia_crescente(linha):
    crescentes = linha.get('Numeros_Esquentando', [])
    prob = len(crescentes) / 60
    return f"{1 if crescentes else 0},[{','.join(map(str, crescentes))}],{prob:.2f}"

# 4. Tendência decrescente
def tendencia_decrescente(linha):
    frios = linha.get('Numeros_Esfriando', [])
    prob = len(frios) / 60
    return f"{1 if frios else 0},[{','.join(map(str, frios))}],{prob:.2f}"

# 5. Padrão quadrado
def padrao_quadrado(linha):
    quad = linha.get('Padroes_Geometricos', {}).get('quadrado', [])
    prob = 0.12 if quad else 0.00
    return f"{1 if quad else 0},[{','.join(map(str, quad))}],{prob:.2f}"

# 6. Padrão cruz
def padrao_cruz(linha):
    cruz = linha.get('Padroes_Geometricos', {}).get('cruz', [])
    prob = 0.15 if cruz else 0.00
    return f"{1 if cruz else 0},[{','.join(map(str, cruz))}],{prob:.2f}"

# 7. Padrão zig-zag
def padrao_zigzag(linha):
    zz = linha.get('Padroes_Geometricos', {}).get('zigzag', [])
    prob = 0.10 if zz else 0.00
    return f"{1 if zz else 0},[{','.join(map(str, zz))}],{prob:.2f}"

# 8. Repetição total
def repeticao_total(linha):
    repetidos = linha.get('Repeticao_Exata', [])
    prob = len(repetidos) / 60
    return f"{1 if repetidos else 0},[{','.join(map(str, repetidos))}],{prob:.2f}"

# 9. Repetição parcial
def repeticao_parcial(linha):
    parciais = linha.get('Repeticao_Parcial', [])
    prob = len(parciais) / 60
    return f"{1 if parciais else 0},[{','.join(map(str, parciais))}],{prob:.2f}"

# 10. Classificação Random Forest
def classificacao_rf(linha):
    rf = linha.get('RF_Recomendados', [])
    prob = linha.get('RF_Prob', 0.29)
    return f"{1 if rf else 0},[{','.join(map(str, rf))}],{prob:.2f}"

# 11. Classificação Gradient Boosting
def classificacao_gb(linha):
    gb = linha.get('GB_Recomendados', [])
    prob = linha.get('GB_Prob', 0.33)
    return f"{1 if gb else 0},[{','.join(map(str, gb))}],{prob:.2f}"

# 12. Validação K-Fold (5 divisões)
def valida_kfold_5(linha):
    validados = linha.get('KFold_5_Validados', [])
    prob = len(validados) / 60
    return f"{1 if validados else 0},[{','.join(map(str, validados))}],{prob:.2f}"

# 13. Penalização por erro / reforço
def treino_penalizacao_erros(linha):
    reforcados = linha.get('Numeros_Reforcados', [])
    prob = len(reforcados) / 60
    return f"{1 if reforcados else 0},[{','.join(map(str, reforcados))}],{prob:.2f}"

def criar_mapa_ausencias(df):
    mapa = {}
    for i, linha in df.iterrows():
        try:
            ausentes = eval(str(linha.get('Dezenas_Ausentes', '[]')))
            for dezena in ausentes:
                mapa[dezena] = mapa.get(dezena, 0) + 1
        except:
            continue
    return mapa


# Extra: resumo geral do treino
def resumo_treino(linha):
    ativo = linha.get('Treino_Ativo', True)
    total = linha.get('Treinos_Realizados', 0)
    precisao = linha.get('Media_Precisao', 0.00)
    return f"{1 if ativo else 0},{total},{precisao:.2f}"


def carregar_dados():
    # Caminho até o arquivo
    caminho_arquivo = os.path.join("dados_sena", "saida_tratada.xlsx")
    # Leitura da aba específica
    df_jogos = pd.read_excel(caminho_arquivo, sheet_name='Analise_Por_Concurso')
    df_stats = pd.read_excel(caminho_arquivo, sheet_name='MegasenaEpreCal')
    # Mesclando os dados pelas colunas de referência (ex: Concurso)
    df = pd.merge(df_jogos, df_stats, on='Concurso', how='outer')
    return df

def detectar_diagonal_n(linha, tamanho):
    resultado = detectar_diagonais(linha)
    partes = resultado.split(',')
    nums = partes[1].strip('[]').split(',')

    if len(nums) == tamanho:
        return resultado
    else:
        return "0,[],0.00"



# 🧩 1. Agrupamento Estratégico Astral + Estatístico
def cruzamento_astral_estatistico(linha):
    fase = str(linha.get('Fase Nome', '')).strip()
    acumulou = str(linha.get('Acumulou?', '')).lower() == 'sim'
    primos = preencher_primo(linha)

    try:
        primos_str = str(primos.split(',')[1]).strip('[]')
        qtd_primos = len([n for n in primos_str.split(',') if n.strip().isdigit()])
    except:
        primos_str = ''
        qtd_primos = 0

    if fase == 'Minguante' and acumulou and qtd_primos <= 2:
        prob = 0.17
        return f"1,[{primos_str}],{prob:.2f}"
    return "0,[],0.00"


# 🔁 2. Pares Repetidos Comuns
def pares_repetidos_comuns(linha):
    repetidos_raw = linha.get('Repetidos no Concurso Anterior', '')
    repetidos_str = str(repetidos_raw) if not isinstance(repetidos_raw, str) else repetidos_raw
    nums = [int(n) for n in repetidos_str.split(',') if n.strip().isdigit()]
    pares = [(nums[i], nums[i+1]) for i in range(len(nums)-1) if abs(nums[i] - nums[i+1]) <= 2]

    if pares:
        lista = ','.join(f"({a},{b})" for a, b in pares)
        return f"1,[{lista}],0.21"
    return "0,[],0.00"


# ♐ 3. Cluster Zodiacal Preditivo
def cluster_zodiacal_preditivo(linha):
    signo = str(linha.get('Signo Lua', '')).strip()
    fase = str(linha.get('Fase Nome', '')).strip()
    try:
        premio = float(linha.get('Premio 6 acertos (R$)', 0))
    except:
        premio = 0.0

    nums = linha.get('Números Sorteados', '')
    if signo == 'Sagitário' and premio > 500_000 and fase == 'Crescente':
        return f"1,[{nums}],0.12"
    return "0,[],0.00"


# 🌘 4. Correlação Orbital com Salto
def correlacao_orbital_salto(linha):
    estado = str(linha.get('Estado Orbital', '')).strip()
    try:
        salto = _safe_int(linha.get('Maior_Salto_Numerico', 0))
    except:
        salto = 0

    # Codificação: Perigeu = 1, Apogeu = 2, outros = 0
    cod_orbital = 1 if estado == 'Perigeu' else 2 if estado == 'Apogeu' else 0

    if cod_orbital == 1 and salto < 10:
        return f"1,[{salto}],{cod_orbital:.2f}"
    return "0,[],0.00"



# 🔲 5. Ponto Atrativo na Matriz
def ponto_matriz_atrativo(linha):
    moldura_raw = linha.get('Números na Moldura', '')
    moldura_str = str(moldura_raw) if not isinstance(moldura_raw, str) else moldura_raw
    l_padrao = detectar_padrao_L(linha)

    if str(l_padrao).startswith("1"):
        nums = [n for n in moldura_str.split(',') if n.strip().isdigit()][:3]
        score = len(nums)
        return f"1,[{','.join(nums)}],{score}"
    return "0,[],0"

# 🧮 6. Sequência Fibo + Triangular
def sequencia_fibo_triangular(linha):
    fibo_str = str(linha.get('Números de Fibonacci', ''))
    triang_str = str(linha.get('Números Triangulares', ''))

    fibo_list = [int(n) for n in fibo_str.split(',') if n.strip().isdigit()]
    triang_list = [int(n) for n in triang_str.split(',') if n.strip().isdigit()]

    if len(fibo_list) >= 2 and triang_list:
        nums = fibo_list[:2] + triang_list[:1]
        return f"1,[{','.join(map(str, nums))}],0.11"
    return "0,[],0.00"


# 🧠 7. Score Estratégico Global
def score_estrategico_global(linha):
    primos = preencher_primo(linha)
    moldura_str = str(linha.get('Números na Moldura', ''))
    sequencia = preencher_sequencia3(linha)
    astro = preencher_fase_lua_signo(linha)

    try:
        qtd_primos = len([n for n in primos.split(',')[1].strip('[]').split(',') if n.strip().isdigit()])
    except:
        qtd_primos = 0

    fatores = [
        qtd_primos,
        len([n for n in moldura_str.split(',') if n.strip().isdigit()]),
        float(sequencia.split(',')[-1]),
        float(astro.split(',')[-1])
    ]

    score = sum(fatores) / max(1, len(fatores))
    return f"{score:.2f}"


# 📆 8. Correlação Tempo vs Evento
def correlacao_tempo_evento(linha):
    try:
        semana = _safe_int(linha.get('Semana_Ano', 0))
        feriado = linha.get('Eh_Feriado', False)
        qtd_q4 = _safe_int(linha.get('Qtd_Q4', 0))
    except (ValueError, TypeError):
        semana = 0
        feriado = False
        qtd_q4 = 0

    if semana >= 50 and feriado and qtd_q4 >= 3:
        origem = linha.get('index', 0)  # ou outro identificador numérico
        tipo = 1  # tipo 1 = correlação positiva tempo/evento
        return f"1,[{qtd_q4}],{origem},{tipo}"
    else:
        return "0,[],0,0"
#     📌 Novo Formato de Retorno
# | Campo | Descrição | 
# | 1 ou 0 | Indica se padrão foi detectado | 
# | [valor] | Valor relevante (ex: quantidade de Q4) | 
# | origem | Índice ou posição da linha | 
# | tipo | Tipo do padrão (1 = correlação positiva, 0 = nenhum) | 


# 📐 9. Codificação Padrão Visual
def codificacao_padroes_visuais(linha):
    try:
        s_val = float(preencher_sequencia2(linha).split(',')[-1])
        s_cod = 1 if s_val > 0 else 0
    except:
        s_cod = 0

    z_cod = 1 if str(linha.get('Padrao_ZigZag', '')).startswith("1") else 0
    l_cod = 1 if detectar_padrao_L(linha).startswith("1") else 0

    return f"{s_cod},{z_cod},{l_cod}"



# 🔡 10. Tripla Estrutura Padronizada
def estrutura_tripla_padrao(linha):
    primos = preencher_primo(linha)
    try:
        primo_score = int(primos.split(',')[1])
    except:
        primo_score = 0

    estado_cod = {
        "Perigeu": 1, "Apogeu": 2, "Estável": 3,
        "Oscilante": 4, "N/A": 0
    }
    estado = str(linha.get('Estado Orbital', 'N/A'))
    estado_num = estado_cod.get(estado, 0)

    try:
        prob = float(linha.get('Score_PI_Phi_Harmonico', 0.00))
    except:
        prob = 0.0

    return f"1,[{primo_score}],{estado_num},{prob:.2f}"



# 🧩 1. Cluster por Moldura + Primos
def cluster_moldura_primos(linha):
    moldura_raw = linha.get('Números na Moldura', '')
    primos = preencher_primo(linha)

    moldura_str = str(moldura_raw) if not isinstance(moldura_raw, str) else moldura_raw
    moldura_list = [int(n) for n in moldura_str.split(',') if n.strip().isdigit()]

    primos_str = str(primos.split(',')[1]).strip('[]')
    primos_list = [int(n) for n in primos_str.split(',') if n.strip().isdigit()]

    intersecao = list(set(moldura_list) & set(primos_list))
    prob = 0.15 if intersecao else 0.00
    return f"{1 if intersecao else 0},[{','.join(map(str, intersecao))}],{prob:.2f}"


# 🔁 2. Repetições por Cluster de PCA
def cluster_pca_repetidos(linha):
    cluster = linha.get('Cluster_PCA', '')
    repetidos_raw = linha.get('Repetidos no Concurso Anterior', '')
    repetidos_str = str(repetidos_raw) if not isinstance(repetidos_raw, str) else repetidos_raw
    lista = [int(n) for n in repetidos_str.split(',') if n.strip().isdigit()]

    if cluster and lista:
        return f"1,[{','.join(map(str, lista))}],{cluster:.2f}"
    return "0,[],0.00"



# 🔮 3. Correlação Signo + Moldura
def correlacao_signo_moldura(linha):
    signo = str(linha.get('Signo Lua', '')).strip()
    moldura_raw = linha.get('Números na Moldura', '')
    moldura_str = str(moldura_raw) if not isinstance(moldura_raw, str) else moldura_raw
    lista = [int(n) for n in moldura_str.split(',') if n.strip().isdigit()]

    if signo == 'Leão' and len(lista) >= 3:
        return f"1,[{','.join(map(str, lista[:3]))}],0.16"
    return "0,[],0.00"


# 📉 4. Tendência Primos ↓ nos últimos 3 concursos
def tendencia_primos_decrescente(linha):
    primos = preencher_primo(linha)
    primos_str = str(primos.split(',')[1]).strip('[]')
    lista = [n.strip() for n in primos_str.split(',') if n.strip().isdigit()]
    qnt = len(lista)

    if qnt <= 2:
        return f"1,[{','.join(lista)}],-1"  # -1 = tendência de queda
    return "0,[],0"


# 🧲 5. Cluster de Atração Numérica
def cluster_atracao_numerica(linha):
    soma = int(linha.get('Soma dos Números', 0))
    moldura_raw = linha.get('Números na Moldura', '')
    moldura_str = str(moldura_raw) if not isinstance(moldura_raw, str) else moldura_raw
    lista = [int(n) for n in moldura_str.split(',') if n.strip().isdigit()]

    if 180 <= soma <= 210 and lista:
        prob = round(soma / 300, 2)
        return f"1,[{','.join(map(str, lista[:4]))}],{prob:.2f}"
    return "0,[],0.00"


# ♻️ 6. Ciclo Par-Impar Harmônico
def ciclo_par_impar_harmonico(linha):
    try:
        proporcao = float(linha.get('Proporcao_Par_Impar', ''))
        numeros = linha.get('Números Sorteados', '')
        if abs(proporcao - 1.0) <= 0.15:
            origem = linha.get('index', 0)  # ou outro identificador numérico
            tipo = 1  # tipo 1 = harmônico
            return f"1,[{numeros}],{origem},{tipo}"
    except (ValueError, TypeError):
        pass
    return "0,[],0,0"
# 📌 Novo Formato de Retorno
# | Campo | Descrição | 
# | 1 ou 0 | Indica se padrão harmônico foi detectado | 
# | [n1,n2,...] | Números sorteados | 
# | origem | Índice ou posição da linha | 
# | tipo | Tipo do padrão (1 = harmônico, 0 = nenhum) | 


# 🧪 7. Ponto Fibonacci Combinado
def ponto_fibonacci_combinado(linha):
    fibo_raw = linha.get('Números de Fibonacci', '')
    fibo_str = str(fibo_raw) if not isinstance(fibo_raw, str) else fibo_raw
    lista = [int(n) for n in fibo_str.split(',') if n.strip().isdigit()]

    try:
        score = float(linha.get('Score_PI_Phi_Harmonico', 0.00))
    except:
        score = 0.00

    if lista and score > 0.5:
        return f"1,[{','.join(map(str, lista))}],{score:.2f}"
    return "0,[],0.00"


# 🔍 8. Codificação Feriado Estratégico
def cod_feriado_estrategico(linha):
    feriado = linha.get('Eh_Feriado', False)
    semana = _safe_int(linha.get('Semana_Ano', 0))

    if feriado and semana in [1, 52]:
        return f"1,[{semana}],1"
    return "0,[],0"



# 🛸 9. Orbital-Lua Correlação Harmônica
def orbital_lua_harmonico(linha):
    fases = {'Nova': 1, 'Crescente': 2, 'Cheia': 3, 'Minguante': 4}
    orbitais = {'Perigeu': 1, 'Apogeu': 2}

    fase = fases.get(str(linha.get('Fase Nome', '')).strip(), 0)
    estado = orbitais.get(str(linha.get('Estado Orbital', '')).strip(), 0)

    if fase == 3 and estado == 2:  # Cheia + Apogeu
        return f"1,[{fase},{estado}],0.28"
    return "0,[],0.00"



# 📈 10. Surto Numérico Ascendente
def surto_numerico_ascendente(linha):
    try:
        maior_salto = _safe_int(linha.get('Maior_Salto_Numerico', 0))
        amplitude = _safe_int(linha.get('Amplitude_Dezenas', 0))
    except:
        maior_salto = 0
        amplitude = 0

    if maior_salto >= 20 and amplitude >= 35:
        return f"1,[{maior_salto},{amplitude}],2"  # 2 = surto forte
    return "0,[],0"



#🧩 1. Força por posição dominante na matriz
def posicao_dominante_matriz(linha):
    nums = [int(n) for n in linha.get('Números Sorteados', '').split(',')]
    posicoes_fortes = [n for n in nums if n in [3, 14, 24]]  # posições dominantes
    prob = 0.19 if posicoes_fortes else 0.00
    return f"{1 if posicoes_fortes else 0},[{','.join(map(str, posicoes_fortes))}],{prob:.2f}"


#Legenda: posições 3, 14 e 24 são recorrentes nas regiões estratégicas da matriz.

#🕳️ 2. Detecção de lacuna numérica entre faixas
def detectar_lacuna_numerica(linha):
    nums = [int(n) for n in linha.get('Números Sorteados', '').split(',')]
    faixa = list(range(11, 20))
    ausentes = [n for n in faixa if n not in nums]
    presente = len(ausentes) == len(faixa)
    return f"{1 if presente else 0},[{','.join(map(str, faixa))}],{0.06 if presente else 0.00}"


#Legenda: verifica ausência completa na faixa 11–19.

#🎯 3. Comparação com sugestões anteriores (base A)
def acerto_previsao_baseA(linha):
    sugestao = [int(linha.get(f'Sugestao Fut A - Num {i}', 0)) for i in range(1, 7)]
    sorteados = [int(n) for n in linha.get('Números Sorteados', '').split(',')]
    acertos = list(set(sugestao) & set(sorteados))
    return f"{1 if acertos else 0},[{','.join(map(str, acertos))}],{len(acertos)}"


#Legenda: contagem de acertos entre sugestão A e sorteio.

#🔄 4. Sorteio estruturalmente reverso ao anterior
def padrao_reverso_concurso(linha):
    ant = linha.get('Números_Ant_1', '')
    atual = linha.get('Números Sorteados', '')
    if ant and atual:
        ant_list = [int(n) for n in str(ant).split(',')]
        atual_list = [int(n) for n in str(atual).split(',')]
        rev = ant_list[::-1]
        comum = list(set(rev) & set(atual_list))
        return f"{1 if comum else 0},[{','.join(map(str, comum))}],{len(comum)}"
    return "0,[],0.00"

#
##Legenda: compara sorteio com reverso do anterior.

#🧮 5. Cluster estatístico multiponto
def cluster_estatistico(linha):
    c_dezenas = _safe_int(linha.get('Cluster_Dezenas', 0))
    pca1 = _safe_float(linha.get('PCA_Component_1', 0))
    dp = float(linha.get('Desvio Padrão', 0))
    amplitude = _safe_float(linha.get('Amplitude_Dezenas', 0))
    media = round((c_dezenas + pca1 + dp + amplitude) / 4, 2)
    return f"1,[{c_dezenas}],{media:.2f}"


#Legenda: cluster combinado por média de 4 métricas.

#🌗 6. Performance astral com premiação
def fase_premiada(linha):
    fase = linha.get('Fase Nome', '')
    premio = linha.get('Premio 6 acertos (R$)', 0)
    fase_cod = {'Nova': 1, 'Crescente': 2, 'Cheia': 3, 'Minguante': 4}.get(fase, 0)
    prob = round(premio / 1000000, 2) if premio > 0 else 0.00
    return f"{1 if fase_cod else 0},[{fase_cod}],{prob:.2f}"

#
#Legenda: fase lunar codificada + média de prêmio em milhões.

#🔬 7. Classificador simbólico codificado
def classificador_simbolico(linha):
    cluster = _safe_int(linha.get('Cluster_Dezenas', 0))
    qtd_moldura = len(str(linha.get('Números na Moldura', '')).split(',')) if linha.get('Números na Moldura', '') else 0
    seq3_prob = float(preencher_sequencia3(linha).split(',')[-1])
    return f"1,[{cluster},{qtd_moldura}],{seq3_prob:.2f}"


#Legenda: Cluster, Moldura, Probabilidade de Sequência 3

#💣 8. Disruptivo numérico (padrões quebrados)
def padrao_disruptivo(linha):
    numeros = [int(n) for n in linha.get('Números Sorteados', '').split(',')]
    saltos = [abs(numeros[i+1] - numeros[i]) for i in range(5)]
    if max(saltos) >= 25:
        return f"1,[{','.join(map(str, numeros))}],0.09"
    return "0,[],0.00"

#Legenda: sorteios com salto extremo entre dezenas.

#📈 9. Crescimento estatístico semana-a-semana
def variacao_semanal(linha):
    semana = _safe_int(linha.get('Semana_Ano', 0))
    soma = int(linha.get('Soma dos Números', 0))
    delta = soma - 180  # referência média
    return f"{1 if delta > 0 else 0},[{semana}],{delta}"


#Legenda: semana do ano, variação da soma em relação a 180.

#🎯 10. Compatibilidade com previsão tipo B
def match_previsaoB(linha):
    sugestao = [int(linha.get(f'Sugestao Fut B - Num {i}', 0)) for i in range(1, 6)]
    sorteados = [int(n) for n in linha.get('Números Sorteados', '').split(',')]
    acertos = list(set(sugestao) & set(sorteados))
    taxa = round(len(acertos) / len(sugestao), 2)
    return f"{1 if acertos else 0},[{','.join(map(str, acertos))}],{taxa:.2f}"


#Legenda: taxa de acerto entre sugestão B e sorteio.

#🧩 1. Função por dia da semana
def padrao_por_dia_semana(linha, dia_nome):
    dia_sorteio = str(linha.get("Dia_Semana", "")).strip()
    numeros = [int(n) for n in linha.get("Números Sorteados", "").split(",")]
    
    if dia_sorteio == dia_nome and numeros:
        # Exemplo simples: somatório normalizado como probabilidade
        soma = sum(numeros)
        prob = round(soma / 300, 2)  # valor entre 0.00 e ~0.20
        return f"1,[{','.join(map(str, numeros[:3]))}],{prob:.2f}"
    
    return "0,[],0.00"



#🌙 2. Função por fase da lua
def padrao_por_fase_lua(linha, fase_nome):
    fase = str(linha.get("Fase Nome", "")).strip()
    numeros = [int(n) for n in linha.get("Números Sorteados", "").split(",")]
    
    if fase == fase_nome and numeros:
        media = round(sum(numeros) / len(numeros), 2)
        return f"1,[{','.join(map(str, numeros[:3]))}],{media:.2f}"
    
    return "0,[],0.00"



#♐ 3. Função por signo lunar
def padrao_por_signo_lua(linha, signo_nome):
    signo = str(linha.get("Signo Lua", "")).strip()
    numeros = [int(n) for n in linha.get("Números Sorteados", "").split(",")]
    
    if signo == signo_nome and numeros:
        var = max(numeros) - min(numeros)  # amplitude básica
        prob = round(var / 60, 2)  # normalizado
        return f"1,[{','.join(map(str, numeros[:3]))}],{prob:.2f}"
    
    return "0,[],0.00"



#📦 4. Função de padrões combinados agregados
def padroes_combinados_agregados(linha):
    padrao_l = detectar_padrao_L(linha)
    diagonal = detectar_diagonais(linha)
    sequencia = preencher_sequencia3(linha)
    moldura_raw = linha.get("Números na Moldura", "")
    
    try:
        moldura = [int(n) for n in str(moldura_raw).split(",") if n]
    except:
        moldura = []

    padroes_detectados = []
    peso_total = 0.0

    for padrao_str in [padrao_l, diagonal, sequencia]:
        partes = padrao_str.split(",")
        if partes[0] == "1":
            padroes_detectados += partes[1].strip("[]").split(",")
            try:
                peso_total += float(partes[-1])
            except ValueError:
                # ignora identificadores como "P9L3"
                pass

    # Moldura contribui como peso fixo
    if moldura:
        padroes_detectados += [str(n) for n in moldura[:2]]
        peso_total += 0.07

    padroes_detectados = list(set(padroes_detectados))
    return f"{1 if padroes_detectados else 0},[{','.join(padroes_detectados)}],{peso_total:.2f}"


#🧩 1. Premiação × Dia da Semana + Fase Lunar × Score PI × Fibonacci
def cruzamento_premio_lua_fibo(linha):
    premio = float(linha.get("Premio 6 acertos (R$)", 0))
    dia = str(linha.get("Dia_Semana", "")).strip()
    fase = str(linha.get("Fase Nome", "")).strip()
    score_phi = _safe_float(linha.get("Score_PI_Phi_Harmonico", 0))
    fibo_raw = linha.get("Números de Fibonacci", "")
    fibo = [int(n) for n in str(fibo_raw).split(",") if n]

    # Mapeia dia para português se vier em inglês
    dias_map = {
        'Monday': 'Segunda',
        'Tuesday': 'Terça',
        'Wednesday': 'Quarta',
        'Thursday': 'Quinta',
        'Friday': 'Sexta',
        'Saturday': 'Sábado',
        'Sunday': 'Domingo'
    }
    dia = dias_map.get(dia, dia)

    if premio >= 1000000 and dia and fase and score_phi > 0 and fibo:
        try:
            cod_dia = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"].index(dia) + 1
        except ValueError:
            cod_dia = 0

        cod_fase = {"Nova": 1, "Crescente": 2, "Cheia": 3, "Minguante": 4}.get(fase, 0)
        valor = round((premio/1e6 + score_phi + len(fibo)) / 3, 2)
        return f"1,[{cod_dia},{cod_fase},{len(fibo)}],{valor:.2f}"
    return "0,[],0.00"



#💰 2. Premiação × Qtd_Terminacoes_Repetidas
def cruzamento_premio_terminacoes(linha):
    premio = float(linha.get("Premio 6 acertos (R$)", 0))
    term = _safe_int(linha.get("Qtd_Terminacoes_Repetidas", 0))
    if premio > 0 and term > 0:
        valor = round((premio / 1e6) * term / 6, 2)
        return f"1,[{term}],{valor:.2f}"
    return "0,[],0.00"



#📆 3. Semana do Ano × Soma × Dia Mês + Números Primos × Moldura × Cluster Dezenas
def cruzamento_tempo_primos_moldura_cluster(linha):
    semana = _safe_int(linha.get("Semana_Ano", 0))
    dia_mes = _safe_int(linha.get("Dia_Mes", 0))
    soma = int(linha.get("Soma dos Números", 0))
    cluster = _safe_int(linha.get("Cluster_Dezenas", 0))

    primos = preencher_primo(linha).split(",")[1].strip("[]").split(",")
    moldura_raw = linha.get("Números na Moldura", "")
    moldura = [int(n) for n in str(moldura_raw).split(",") if n]

    total = len(primos) + len(moldura)
    valor = round((soma + total + cluster + semana + dia_mes) / 5, 2)
    return f"{1 if total else 0},[{semana},{dia_mes},{cluster}],{valor:.2f}"



#🧬 4. Números Primos × Moldura × Cluster Dezenas (triplo cruzado)
def cruzamento_primos_moldura_cluster_triplo(linha):
    primos = preencher_primo(linha).split(",")[1].strip("[]").split(",")
    moldura_raw = linha.get("Números na Moldura", "")
    moldura = [int(n) for n in str(moldura_raw).split(",") if n]
    cluster = _safe_int(linha.get("Cluster_Dezenas", 0))

    total = len(primos) + len(moldura)
    valor = round((total + cluster) / 3, 2)
    return f"{1 if total else 0},[{cluster},{len(primos)},{len(moldura)}],{valor:.2f}"


#🌌 5. Repetidos × Moldura × Par/Ímpar + Astral + Score PI + Indicadores
def cruzamento_supermassivo(linha):
    repetidos_raw = linha.get("Repetidos no Concurso Anterior", "")
    repetidos = [int(n) for n in str(repetidos_raw).split(",") if n]
    moldura_raw = linha.get("Números na Moldura", "")
    moldura = [int(n) for n in str(moldura_raw).split(",") if n]

    par_impar_ratio = _safe_float(linha.get("Proporcao_Par_Impar", 0))
    score_phi = _safe_float(linha.get("Score_PI_Phi_Harmonico", 0))
    indicador_phi = _safe_float(linha.get("Indicador_PI_Fibonacci", 0))
    proporcao_aurea = _safe_float(linha.get("Proporcao_Aurea_Cluster", 0))
    prob = _safe_float(linha.get("Probabilidades", 0))

    total = len(repetidos) + len(moldura)
    valor = round((total + par_impar_ratio + score_phi + indicador_phi + proporcao_aurea + prob) / 6, 2)
    return f"{1 if total else 0},[{total},{round(par_impar_ratio,2)}],{valor:.2f}"




def cruzamento_supermassivo(linha):
    repetidos_raw = linha.get("Repetidos no Concurso Anterior", "")
    repetidos = [int(n) for n in str(repetidos_raw).split(",") if n]

    moldura_raw = linha.get("Números na Moldura", "")
    moldura = [int(n) for n in str(moldura_raw).split(",") if n]

    try:
        par_impar_ratio = _safe_float(linha.get("Proporcao_Par_Impar", 0))
    except:
        par_impar_ratio = 0.00

    try:
        score_phi = _safe_float(linha.get("Score_PI_Phi_Harmonico", 0))
    except:
        score_phi = 0.00

    try:
        indicador_phi = _safe_float(linha.get("Indicador_PI_Fibonacci", 0))
    except:
        indicador_phi = 0.00

    try:
        proporcao_aurea = _safe_float(linha.get("Proporcao_Aurea_Cluster", 0))
    except:
        proporcao_aurea = 0.00

    try:
        prob = _safe_float(linha.get("Probabilidades", 0))
    except:
        prob = 0.00

    total = len(repetidos) + len(moldura)
    valor = round((total + par_impar_ratio + score_phi + indicador_phi + proporcao_aurea + prob) / 6, 2)
    return f"{1 if total else 0},[{total},{round(par_impar_ratio,2)}],{valor:.2f}"

def preencher_numeros_individuais(linha):
    raw = linha.get("Números Sorteados", "")
    try:
        nums = [int(n) for n in str(raw).split(",") if n]
    except:
        nums = []

    # Garante sempre 6 posições (com 0 se faltar)
    while len(nums) < 6:
        nums.append(0)

    return {
        'N1': nums[0],
        'N2': nums[1],
        'N3': nums[2],
        'N4': nums[3],
        'N5': nums[4],
        'N6': nums[5]
    }

#🧠 1. Força Paridade Global
def analise_forca_paridade(linha):
    try:
        proporcao = _safe_float(linha.get('Proporcao_Par_Impar', 0))
    except:
        proporcao = 0.00
    flag = 1 if proporcao > 1.1 else 0
    return f"{flag},[{round(proporcao,2)}],{proporcao:.2f}"


#Se >1.1, favorece pares.

#⏪ 2. Reversão Pós-sorteio Fraco em Pares
def reversao_pos_sorteio_fraco(linha):
    nums_ant_raw = linha.get('Números_Ant_1', '')
    try:
        nums = [int(n) for n in str(nums_ant_raw).split(',') if n]
    except:
        nums = []
    pares = [n for n in nums if n % 2 == 0]
    flag = 1 if len(pares) <= 2 else 0
    return f"{flag},[{','.join(map(str, pares))}],{len(pares)}"


#Sorteio anterior teve poucos pares → possível retorno.

#📅 3. Contexto Temporal Favorável
def contexto_temporal_pares(linha):
    semana = _safe_int(linha.get("Semana_Ano", 0))
    feriado = bool(linha.get("Eh_Feriado", False))
    flag = 1 if feriado or semana in [1,52] else 0
    return f"{flag},[{semana}],{1.00 if flag else 0.00}"


#Semana especial ou feriado.

#🌕 4. Cenário Astral Favorável
def astral_favoravel_pares(linha):
    fase = str(linha.get("Fase Nome", "")).strip()
    signo = str(linha.get("Signo Lua", "")).strip()

    fase_favoravel = fase in ['Nova', 'Cheia']
    signo_favoravel = signo in ['Touro', 'Capricórnio', 'Libra']
    flag = 1 if fase_favoravel and signo_favoravel else 0
    cod_fase = {"Nova": 1, "Crescente": 2, "Cheia": 3, "Minguante": 4}.get(fase, 0)
    cod_signo = {'Touro':2,'Capricórnio':10,'Libra':7}.get(signo,0)

    return f"{flag},[{cod_fase},{cod_signo}],{0.28 if flag else 0.00}"


#Lua + Signos que favorecem pares.

#📊 5. Indicadores Numéricos Favoráveis
def indicadores_numericos_pares(linha):
    try:
        score = _safe_float(linha.get("Score_PI_Phi_Harmonico", 0))
        padrao = _safe_int(linha.get("Indicador_Padrao", 0))
        cluster = _safe_int(linha.get("Cluster_PCA", 0))
    except:
        score, padrao, cluster = 0.00, 0, 0

    flag = 1 if score > 0.5 and padrao == 1 and cluster == 2 else 0
    return f"{flag},[{cluster},{padrao}],{score:.2f}"


#PCA cluster + padrão astral + score alto.

#♻️ 6. MMP Paridade média recente
def mmp_paridade_pares(linha):
    try:
        mmp_valor = _safe_float(linha.get("MMP_Paridade_20_Sorteios", 0))  # ajuste o nome se necessário
    except:
        mmp_valor = 0.00
    flag = 1 if mmp_valor > 1.0 else 0
    return f"{flag},[{round(mmp_valor,2)}],{mmp_valor:.2f}"


#Se média histórica recente favorece pares.


#🧠 padrao_paridade_posicional(linha)
def padrao_paridade_posicional(linha):
    try:
        raw = linha.get('Números Sorteados', '')
        nums = [int(n) for n in str(raw).split(',') if n]
        nums.sort()
        binarios = [1 if n % 2 == 0 else 0 for n in nums]
        agrupamentos = sum(1 for i in range(len(binarios)-1) if binarios[i] == binarios[i+1])
        score = agrupamentos / max(1, len(binarios)-1)
        return f"{1 if score >= 0.4 else 0},[{','.join(map(str, binarios))}],{score:.2f}"
    except:
        return "0,[],0.00"



#🌐 influencia_lua_angulos(linha)
def influencia_lua_angulos(linha):
    try:
        decl = float(str(linha.get('Declinação (°)', 0)).replace(',', '.'))
        asc = float(str(linha.get('Ascensão Reta (°)', 0)).replace(',', '.'))
        ecl_lon = float(str(linha.get('Ecl. Longitude (°)', 0)).replace(',', '.'))
        valor = (abs(decl - asc) + abs(asc - ecl_lon)) / 180
        return f"{1 if valor < 0.3 else 0},[],{1 - valor:.2f}"
    except:
        return "0,[],0.00"



#🔁 espelhamento_pares(linha)
def espelhamento_pares(linha):
    try:
        raw = linha.get('Números Sorteados', '')
        nums = [int(n) for n in str(raw).split(',') if n]
        refletores = [61 - n for n in nums if n % 2 == 0]
        refletidos = list(set(nums) & set(refletores))
        score = round(len(refletidos) / 6, 2)
        return f"{1 if refletidos else 0},[{','.join(map(str, refletidos))}],{score:.2f}"
    except:
        return "0,[],0.00"



#🌕 inversao_lua_pares(linha, linha_anterior)
def inversao_lua_pares(linha, linha_anterior):
    fases = {'Nova': 1, 'Crescente': 2, 'Cheia': 3, 'Minguante': 4}
    try:
        f1 = fases.get(str(linha.get('Fase Nome', '')).strip(), 0)
        f0 = fases.get(str(linha_anterior.get('Fase Nome', '')).strip(), 0)
        inverso = abs(f1 - f0) >= 2
        return f"{1 if inverso else 0},[{f0},{f1}],{abs(f1 - f0)/4:.2f}"
    except:
        return "0,[],0.00"



#🧩 dispersao_pares(linha)
def dispersao_pares(linha):
    try:
        raw = linha.get('Números Sorteados', '')
        nums = sorted([int(n) for n in str(raw).split(',') if n])
        pares = [n for n in nums if n % 2 == 0]
        if len(pares) < 2:
            return "0,[],0.00"
        distancias = [pares[i+1] - pares[i] for i in range(len(pares)-1)]
        media = round(sum(distancias) / len(distancias), 2)
        return f"{1 if media > 10 else 0},[{','.join(map(str, pares))}],{media:.2f}"
    except:
        return "0,[],0.00"



#📈 anomalia_temporal(linha, df_historico)
def anomalia_temporal(linha, df_historico):
    try:
        chave = str(linha.get('Números Sorteados', '')).strip()
        ocorrencias = df_historico['Números Sorteados'].value_counts().get(chave, 0)
        score = round(1 / (1 + ocorrencias), 2)
        return f"{1 if score > 0.5 else 0},[],{score:.2f}"
    except:
        return "0,[],0.00"


#🧩 Features ainda não implementadas — criei pra você agora:
#1. Intervalos entre números pares
def intervalo_medio_pares(linha):
    try:
        nums = sorted(int(n) for n in str(linha.get('Números Sorteados', '')).split(',') if n)
        pares = [n for n in nums if n % 2 == 0]
        gaps = [pares[i+1] - pares[i] for i in range(len(pares)-1)]
        media = round(sum(gaps)/len(gaps), 2) if gaps else 0.00
        return f"{1 if media > 6 else 0},[{','.join(map(str, pares))}],{media:.2f}"
    except:
        return "0,[],0.00"



#2. Maior gap entre pares
def maior_gap_pares(linha):
    try:
        nums = sorted(int(n) for n in str(linha.get('Números Sorteados', '')).split(',') if n)
        pares = [n for n in nums if n % 2 == 0]
        gaps = [pares[i+1] - pares[i] for i in range(len(pares)-1)]
        maior = max(gaps) if gaps else 0
        return f"{1 if maior > 10 else 0},[{','.join(map(str, pares))}],{maior:.2f}"
    except:
        return "0,[],0.00"



#3. Agrupamento regional por faixa
def agrupamento_pares_faixas(linha):
    try:
        nums = [int(n) for n in str(linha.get('Números Sorteados', '')).split(',') if n]
        pares = [n for n in nums if n % 2 == 0]
        faixas = [(1,10), (11,20), (21,30), (31,40), (41,50), (51,60)]
        contagem = [sum(1 for p in pares if f[0] <= p <= f[1]) for f in faixas]
        total = sum(contagem)
        score = round(max(contagem)/max(1,total), 2)
        return f"{1 if total else 0},[{','.join(map(str, contagem))}],{score:.2f}"
    except:
        return "0,[],0.00"



#4. Proporção média de pares por fase lunar
def fase_lua_bias_paridade(linha):
    try:
        fase = str(linha.get('Fase Nome', '')).strip()
        nums = [int(n) for n in str(linha.get('Números Sorteados', '')).split(',') if n]
        pares = [n for n in nums if n % 2 == 0]
        proporcao = round(len(pares) / len(nums), 2) if nums else 0.00
        cod_fase = {'Nova':1,'Crescente':2,'Cheia':3,'Minguante':4}.get(fase,0)
        return f"{1 if proporcao >= 0.5 else 0},[{cod_fase}],{proporcao:.2f}"
    except:
        return "0,[],0.00"



#5. Entropia da paridade
def entropia_paridade(linha):
    try:
        nums = [int(n) for n in str(linha.get('Números Sorteados', '')).split(',') if n]
        pares = [n for n in nums if n % 2 == 0]
        p = len(pares)/len(nums) if nums else 0
        import math
        entropia = -(p*math.log2(p) + (1-p)*math.log2(1-p)) if 0 < p < 1 else 0.0
        return f"{1 if entropia > 0.90 else 0},[],{entropia:.2f}"
    except:
        return "0,[],0.00"


#🧮 1. Pares por Coluna Visual
def pares_por_coluna_visual(linha):
    # Conta quantos números pares caem em cada coluna da matriz Mega-Sena (colunas: 1 a 10)
    try:
        nums = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n]
        pares = [n for n in nums if n % 2 == 0]
        colunas = [((n - 1) % 10) + 1 for n in pares]  # coluna visual
        frequencia = [colunas.count(i) for i in range(1, 11)]
        maior_coluna = max(frequencia)
        return f"{1 if maior_coluna >= 2 else 0},[{','.join(map(str, frequencia))}],{maior_coluna:.2f}"
    except:
        return "0,[],0.00"



#👥 2. Pares com vizinho no concurso anterior
def vizinho_par_antecedente(linha, linha_ant):
    # Verifica se algum número par atual tem vizinho (±1) que era par no concurso anterior
    try:
        atual = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n]
        pares_atual = [n for n in atual if n % 2 == 0]
        anterior = [int(n) for n in str(linha_ant.get("Números Sorteados", "")).split(",") if n]
        pares_ant = [n for n in anterior if n % 2 == 0]
        vizinhos = [p for p in pares_atual if (p - 1) in pares_ant or (p + 1) in pares_ant]
        taxa = round(len(vizinhos) / max(1, len(pares_atual)), 2)
        return f"{1 if vizinhos else 0},[{','.join(map(str, vizinhos))}],{taxa:.2f}"
    except:
        return "0,[],0.00"



#📐 3. Pares por quadrante visual da cartela
def pares_por_quadrante(linha):
    # Divide matriz 6x10 em 4 quadrantes (superior/esquerdo etc) e conta pares em cada um
    try:
        nums = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n]
        pares = [n for n in nums if n % 2 == 0]
        quadrantes = {
            'Q1': range(1, 31),     # Esquerdo superior
            'Q2': range(31, 61),    # Direito inferior
            'Q3': range(1, 16)+range(31,46),  # Diagonal cruzada
            'Q4': range(16, 31)+range(46,61)  # Oposta
        }
        qcount = [sum(1 for p in pares if p in quadrantes[q]) for q in ['Q1','Q2','Q3','Q4']]
        score = round(max(qcount) / max(1, len(pares)), 2)
        return f"{1 if score > 0.5 else 0},[{','.join(map(str, qcount))}],{score:.2f}"
    except:
        return "0,[],0.00"



#📆 4. Semana do ano par favorece pares?
def semana_par_bias_pares(linha):
    # Verifica se concursos em semanas pares têm mais números pares sorteados
    try:
        semana = _safe_int(linha.get("Semana_Ano", 0))
        nums = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n]
        pares = [n for n in nums if n % 2 == 0]
        score = round(len(pares) / len(nums), 2) if nums else 0.00
        return f"{1 if semana % 2 == 0 else 0},[{semana}],{score:.2f}"
    except:
        return "0,[],0.00"



#🚪 5. Número inicial é par
def primeiro_numero_par(linha):
    # Detecta se o primeiro número sorteado é par, possível indicador de abertura pareada
    try:
        nums = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n]
        primeiro = nums[0] if nums else 0
        return f"{1 if primeiro % 2 == 0 else 0},[{primeiro}],{1.00 if primeiro % 2 == 0 else 0.00}"
    except:
        return "0,[],0.00"



#🔢 6. Pares com final repetido (terminações iguais)
def finais_repetidos_pares(linha):
    # Analisa se os números pares têm final igual (ex: 12, 22, 32 → final 2)
    try:
        nums = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n]
        pares = [n for n in nums if n % 2 == 0]
        finais = [str(n)[-1] for n in pares]
        repetidos = [f for f in set(finais) if finais.count(f) > 1]
        taxa = round(len(repetidos) / max(1,len(set(finais))), 2)
        return f"{1 if repetidos else 0},[{','.join(repetidos)}],{taxa:.2f}"
    except:
        return "0,[],0.00"

#🧱 1. Simulador de Cubo 3D de Frequência
def simular_matriz_3d(df, sorteios=50):
    # Gera cubo 6x10xN com frequência de ocorrência por sorteio
    cubo = np.zeros((min(sorteios, len(df)), 6, 10), dtype=int)
    for i in range(min(sorteios, len(df))):
        linha = df.iloc[i]
        try:
            numeros = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n.strip().isdigit()]
            for n in numeros:
                l = (n - 1) // 10
                c = (n - 1) % 10
                cubo[i][l][c] += 1
        except:
            continue
    return cubo

#🔍 Use isso para identificar picos de concentração por camada.


#🌀 2. Detecção de Movimento com Proporção Áurea
def detecta_espiral_aurea(linha, linha_ant):
    try:
        atual = sorted(int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n.strip().isdigit())
        anterior = sorted(int(n) for n in str(linha_ant.get("Números Sorteados", "")).split(",") if n.strip().isdigit())
        deslocamentos = [abs(atual[i] - anterior[i]) for i in range(min(len(atual), len(anterior)))]

        if len(deslocamentos) < 2:
            return "0,[],0.00"

        proporcoes = [deslocamentos[i+1]/deslocamentos[i] for i in range(len(deslocamentos)-1) if deslocamentos[i] != 0]
        if not proporcoes:
            return "0,[],0.00"

        score = sum(1 for p in proporcoes if 1.5 <= p <= 1.7) / len(proporcoes)
        return f"{1 if score >= 0.3 else 0},[{','.join(map(str, deslocamentos))}],{score:.2f}"
    except:
        return "0,[],0.00"



#⚖️ Analisa se a progressão segue o ritmo de espiral dourada.


#🧠 3. Score de Estrutura Dourada Global
def score_estrutura_dourada(linha):
    try:
        nums = sorted(int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n.strip().isdigit())
        gaps = [nums[i+1] - nums[i] for i in range(len(nums)-1)]
        proporcoes = [gaps[i+1]/gaps[i] for i in range(len(gaps)-1) if gaps[i] != 0]

        if not proporcoes:
            return "0,[],0.00"

        score_phi = sum(1 for p in proporcoes if 1.5 <= p <= 1.7) / len(proporcoes)
        return f"{1 if score_phi >= 0.5 else 0},[],{score_phi:.2f}"
    except:
        return "0,[],0.00"



#🧮 Mede se os intervalos entre dezenas formam ritmo áureo harmônico.




#🌀 1. Rotação Espiral Localizada
def rotacao_espiral_local(linha, linha_ant):
    # Verifica se os números giraram em sentido horário (Δ posição crescente) ou anti-horário
    try:
        atual = sorted(int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n)
        anterior = sorted(int(n) for n in str(linha_ant.get("Números Sorteados", "")).split(",") if n)
        deltas = [atual[i] - anterior[i] for i in range(len(atual))]
        sentido = sum(1 if d > 0 else -1 for d in deltas)
        score = abs(sentido) / len(deltas)
        return f"{1 if score > 0.5 else 0},[{sentido}],{score:.2f}"
    except:
        return "0,[],0.00"



#🧬 2. Salto Fibonacci Inter-sorteio
def salto_fibonacci_matriz(linha, linha_ant):
    # Verifica se os deltas entre números simulam sequência Fibonacci (Δs próximos a 5, 8, 13...)
    try:
        fibo_set = {1,2,3,5,8,13,21,34,55}
        atual = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n]
        anterior = [int(n) for n in str(linha_ant.get("Números Sorteados", "")).split(",") if n]
        deltas = [abs(atual[i] - anterior[i]) for i in range(len(atual))]
        fibo_hits = sum(1 for d in deltas if d in fibo_set)
        score = round(fibo_hits / len(deltas), 2)
        return f"{1 if score > 0.3 else 0},[{fibo_hits}],{score:.2f}"
    except:
        return "0,[],0.00"



#📈 3. Onda Colunar Dourada
def onda_coluna_phi(linha):
    # Verifica se pares seguem distribuição ondulada em colunas com razão próxima a 1.6
    try:
        nums = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n]
        colunas = [((n - 1) % 10) + 1 for n in nums]
        col_freq = [colunas.count(i) for i in range(1, 11)]
        ratios = [col_freq[i+1]/col_freq[i] for i in range(9) if col_freq[i] != 0]
        phi_hits = sum(1 for r in ratios if 1.5 <= r <= 1.7)
        score = round(phi_hits / len(ratios), 2)
        return f"{1 if score >= 0.3 else 0},[{phi_hits}],{score:.2f}"
    except:
        return "0,[],0.00"



#🎼 4. Tensão Harmônica entre Faixas
def tensao_harmonica_faixas(linha):
    # Divide em faixas 01-10, 11–20 etc. Verifica se soma de pares por faixa gera tensão (diferenças abruptas)
    try:
        nums = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n]
        pares = [n for n in nums if n % 2 == 0]
        faixas = [range(i, i+10) for i in range(1, 61, 10)]
        contagem = [sum(1 for p in pares if p in faixa) for faixa in faixas]
        gaps = [abs(contagem[i+1] - contagem[i]) for i in range(len(contagem)-1)]
        score = round(sum(gaps)/len(gaps), 2)
        return f"{1 if score > 1.5 else 0},[{','.join(map(str, contagem))}],{score:.2f}"
    except:
        return "0,[],0.00"



#🌊 5. Propagação Paritária 3D
def propagacao_pares_3d(linha, linha_ant):
    # Verifica se pares continuam "viajando" entre quadrantes consecutivos
    try:
        atual = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n]
        anterior = [int(n) for n in str(linha_ant.get("Números Sorteados", "")).split(",") if n]
        pares_atual = [n for n in atual if n % 2 == 0]
        pares_ant = [n for n in anterior if n % 2 == 0]
        migrados = [p for p in pares_atual if abs(p - min(pares_ant, key=lambda x: abs(x - p))) <= 5]
        score = round(len(migrados) / max(1, len(pares_atual)), 2)
        return f"{1 if score >= 0.4 else 0},[{','.join(map(str, migrados))}],{score:.2f}"
    except:
        return "0,[],0.00"



#🔁 6. Espiral por Linhas Visuais
def espiral_linhas_phi(linha):
    # Verifica se pares sobem ou descem linha a linha em padrão espiralado (raiz visual)
    try:
        nums = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n]
        pares = [n for n in nums if n % 2 == 0]
        linhas = [(n - 1) // 10 + 1 for n in pares]
        movimentos = [linhas[i+1] - linhas[i] for i in range(len(linhas)-1)]
        hits = sum(1 for m in movimentos if abs(m) == 1 or abs(m) == 2)
        score = round(hits / max(1, len(movimentos)), 2)
        return f"{1 if score >= 0.5 else 0},[{','.join(map(str, linhas))}],{score:.2f}"
    except:
        return "0,[],0.00"



#🧭 7. Vetor de Aceleração Numérica
def aceleracao_num3d(linha, linha_ant, linha_ant2):
    # Calcula a aceleração de sorteio → variação de deslocamento entre três concursos consecutivos
    try:
        atual = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n]
        ant = [int(n) for n in str(linha_ant.get("Números Sorteados", "")).split(",") if n]
        ant2 = [int(n) for n in str(linha_ant2.get("Números Sorteados", "")).split(",") if n]
        delta1 = [atual[i] - ant[i] for i in range(len(atual))]
        delta2 = [ant[i] - ant2[i] for i in range(len(ant))]
        aceleracoes = [delta1[i] - delta2[i] for i in range(len(delta1))]
        score = round(sum(abs(a) for a in aceleracoes)/len(aceleracoes), 2)
        return f"{1 if score >= 3 else 0},[{','.join(map(str, aceleracoes))}],{score:.2f}"
    except:
        return "0,[],0.00"



#🌌 8. Gravidade Numérica Simulada
def gravidade_numprob(linha):
    # Simula peso estatístico de cada número como "massa probabilística"
    try:
        nums = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n]
        pesos = [(61 - n) * 0.02 for n in nums]  # números baixos têm mais "gravidade"
        score = round(sum(pesos)/len(pesos), 2)
        return f"{1 if score > 0.65 else 0},[{','.join(map(str, nums))}],{score:.2f}"
    except:
        return "0,[],0.00"



#🛡️ 9. Resiliência Matricial
def resiliencia_3d(linha, linha_ant):
    # Mede se os números sorteados mantêm posições parecidas entre concursos consecutivos
    try:
        atual = sorted(int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n)
        anterior = sorted(int(n) for n in str(linha_ant.get("Números Sorteados", "")).split(",") if n)
        diferencas = [abs(atual[i] - anterior[i]) for i in range(len(atual))]
        resistencia = sum(1 for d in diferencas if d <= 2)
        score = round(resistencia / len(diferencas), 2)
        return f"{1 if score > 0.4 else 0},[{','.join(map(str, diferencas))}],{score:.2f}"
    except:
        return "0,[],0.00"



#📐 10. Ciclo Senoidal por Quadrantes
def ciclo_senoidal_quadrantes(linha):
    # Simula variação cíclica entre quadrantes com padrão senoidal (para pares)
    import math
    try:
        nums = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n]
        pares = [n for n in nums if n % 2 == 0]
        quadrantes = [(n - 1) // 15 + 1 for n in pares]  # divide cartela em 4 quadrantes de 15 números
        senoides = [round(math.sin(q * math.pi / 2), 2) for q in quadrantes]
        score = round(sum(abs(s) for s in senoides) / len(senoides), 2) if senoides else 0.00
        return f"{1 if score > 0.9 else 0},[{','.join(map(str, senoides))}],{score:.2f}"
    except:
        return "0,[],0.00"








def gerar_dados_AI_pro(df, mapa_ausencias_hist):
    registros = []

    for i, linha in df.iterrows():
        linha_anterior = df.iloc[i - 1] if i > 0 else df.iloc[0]
        linha_2antes = df.iloc[i-2] if i > 1 else df.iloc[0]


        registro = {           
            'Concurso': linha['Concurso'],
            **preencher_numeros_individuais(linha),
            'X_Cruzamento_Supermassivo': cruzamento_supermassivo(linha),
            'X_EspiralDourada': detecta_espiral_aurea(linha, linha_anterior),
            'X_Rotacao_Espiral_Local': rotacao_espiral_local(linha, linha_anterior),
            'X_Salto_Fibo_Matriz': salto_fibonacci_matriz(linha, linha_anterior),
            'X_Onda_Coluna_Phi': onda_coluna_phi(linha),
            'X_Tensao_Harmonica_Faixas': tensao_harmonica_faixas(linha),
            'X_Propagacao_Pares_3D': propagacao_pares_3d(linha, linha_anterior),
            'X_Espiral_Linhas_Phi': espiral_linhas_phi(linha),
            'X_Aceleracao_Num3D': aceleracao_num3d(linha, linha_anterior, linha_2antes),
            'X_Gravidade_NumProb': gravidade_numprob(linha),
            'X_Resiliencia_3D': resiliencia_3d(linha, linha_anterior),
            'X_Ciclo_Senoidal_Quadrantes': ciclo_senoidal_quadrantes(linha),
            'X_ScoreEstruturaDourada': score_estrutura_dourada(linha),
            'X_Pares_ColunaVisual': pares_por_coluna_visual(linha),
            'X_VizinhoPar_Anterior': vizinho_par_antecedente(linha, linha_anterior),
            'X_Pares_Quadrante': pares_por_quadrante(linha),
            'X_SemanaPar_BiasPares': semana_par_bias_pares(linha),
            'X_PrimeiroNum_Par': primeiro_numero_par(linha),
            'X_FinalRepetido_Pares': finais_repetidos_pares(linha),
            'X_Paridade_Posicional': padrao_paridade_posicional(linha),
            'X_IntervaloMedio_Pares': intervalo_medio_pares(linha),
            'X_MaiorGap_Pares': maior_gap_pares(linha),
            'X_Agrupamento_ParesFaixas': agrupamento_pares_faixas(linha),
            'X_FaseLua_BiasParidade': fase_lua_bias_paridade(linha),
            'X_Entropia_Paridade': entropia_paridade(linha),
            'X_Influencia_LunarAngular': influencia_lua_angulos(linha),

            'X_Espelhamento_Pares': espelhamento_pares(linha),
            'X_Inversao_Lua_Pares': inversao_lua_pares(linha, linha_anterior),
            'X_Dispersao_Pares': dispersao_pares(linha),
            'X_Anomalia_Temporal': anomalia_temporal(linha, df),
            'X_Forca_Paridade': analise_forca_paridade(linha),
            'X_Reversao_Pares': reversao_pos_sorteio_fraco(linha),
            'X_Contexto_Tempo_Pares': contexto_temporal_pares(linha),
            'X_Astral_Pares': astral_favoravel_pares(linha),
            'X_Indicadores_Pares': indicadores_numericos_pares(linha),
            'X_MMP_Paridade_20': mmp_paridade_pares(linha),
            'Freq_Matriz_Posicao': freq_matriz_posicao(linha, mapa_ausencias_hist),
            'Prob_Condicional': prob_condicional(linha),
            'Tendencia_Crescente': tendencia_crescente(linha),
            'Tendencia_Decrescente': tendencia_decrescente(linha),
            'Padrao_Quadrado': padrao_quadrado(linha),
            'Padrao_Cruz': padrao_cruz(linha),
            'Padrao_ZigZag': padrao_zigzag(linha),
            'RepeticaoTotal': repeticao_total(linha),
            'RepeticaoParcial': repeticao_parcial(linha),
            'Classificacao_RF': classificacao_rf(linha),
            'Classificacao_GB': classificacao_gb(linha),
            'Valida_KFold_5': valida_kfold_5(linha),
            'Treino_PenalizacaoErros': treino_penalizacao_erros(linha),
            'Resumo_Treino': resumo_treino(linha),
            'Par': preencher_par(linha),
            'Impar': preencher_impar(linha),
            'Primo': preencher_primo(linha),
            'Sequencia2': preencher_sequencia2(linha),
            'Sequencia3': preencher_sequencia3(linha),
            'Diagonal2': detectar_diagonal_n(linha,2),  # detecta até 2 em sequência
            'Diagonal3': detectar_diagonal_n(linha,3),  # mesmo função, ajusta pelo comprimento
            'Diagonal4': detectar_diagonal_n(linha,4),  # idem
            'PadraoL': detectar_padrao_L(linha),
            'DivisivelPor2': preencher_divisivel(linha, 2),
            'DivisivelPor3': preencher_divisivel(linha, 3),
            'DivisivelPor4': preencher_divisivel(linha, 4),
            'DivisivelPor5': preencher_divisivel(linha, 5),
            'ProximoDe_1': preencher_proximidade(linha, 1),
            'ProximoDe_2': preencher_proximidade(linha, 2),
            'PremioAlto': preencher_premio_alto(linha),
            'X_Astral_Estrategico': cruzamento_astral_estatistico(linha),
            'X_Pares_Repetidos': pares_repetidos_comuns(linha),
            'X_Cluster_Zodiacal': cluster_zodiacal_preditivo(linha),
            'X_Orbital_Salto': correlacao_orbital_salto(linha),
            'X_Matriz_Atrativo': ponto_matriz_atrativo(linha),
            'X_Fibo_Triangular': sequencia_fibo_triangular(linha),
            'X_Score_Global': score_estrategico_global(linha),
            'X_Tempo_Evento': correlacao_tempo_evento(linha),
            'X_Cod_Visuais': codificacao_padroes_visuais(linha),
            'X_Estrutura_Tripla': estrutura_tripla_padrao(linha),

            
            'X_Moldura_Primos' : cluster_moldura_primos(linha),
            'X_Repetidos_ClusterPCA' : cluster_pca_repetidos(linha),
            'X_Signo_Moldura' : correlacao_signo_moldura(linha),
            'X_Tendencia_Primos' : tendencia_primos_decrescente(linha),
            'X_Cluster_Atracao' : cluster_atracao_numerica(linha),
            'X_Ciclo_ParImpar' : ciclo_par_impar_harmonico(linha),
            'X_Fibo_Score' : ponto_fibonacci_combinado(linha),
            'X_Feriado_Cod' : cod_feriado_estrategico(linha),
            'X_Orbital_Lua' : orbital_lua_harmonico(linha),
            'X_Surto_Num' : surto_numerico_ascendente(linha),
            'X_Padrao_Segunda': padrao_por_dia_semana(linha, 'Segunda'),
            'X_Padrao_Terca': padrao_por_dia_semana(linha, 'Terça'),
            'X_Padrao_Quarta': padrao_por_dia_semana(linha, 'Quarta'),
            'X_Padrao_Quinta': padrao_por_dia_semana(linha, 'Quinta'),
            'X_Padrao_Sexta': padrao_por_dia_semana(linha, 'Sexta'),
            'X_Padrao_Sabado': padrao_por_dia_semana(linha, 'Sábado'),
            'X_Padrao_Domingo': padrao_por_dia_semana(linha, 'Domingo'),
            'X_LuaNova': padrao_por_fase_lua(linha, 'Nova'),
            'X_LuaCrescente': padrao_por_fase_lua(linha, 'Crescente'),
            'X_LuaCheia': padrao_por_fase_lua(linha, 'Cheia'),
            'X_LuaMinguante': padrao_por_fase_lua(linha, 'Minguante'),
            'X_Signo_Áries': padrao_por_signo_lua(linha, 'Áries'),
            'X_Signo_Touro': padrao_por_signo_lua(linha, 'Touro'),
            'X_Signo_Gêmeos': padrao_por_signo_lua(linha, 'Gêmeos'),
            'X_Signo_Câncer': padrao_por_signo_lua(linha, 'Câncer'),
            'X_Signo_Leão': padrao_por_signo_lua(linha, 'Leão'),
            'X_Signo_Virgem': padrao_por_signo_lua(linha, 'Virgem'),
            'X_Signo_Libra': padrao_por_signo_lua(linha, 'Libra'),
            'X_Signo_Escorpião': padrao_por_signo_lua(linha, 'Escorpião'),
            'X_Signo_Sagitário': padrao_por_signo_lua(linha, 'Sagitário'),
            'X_Signo_Capricórnio': padrao_por_signo_lua(linha, 'Capricórnio'),
            'X_Signo_Aquário': padrao_por_signo_lua(linha, 'Aquário'),
            'X_Signo_Peixes': padrao_por_signo_lua(linha, 'Peixes'),
            'X_Padroes_Agregados': padroes_combinados_agregados(linha),
            'X_Premio_Lua_Fibo': cruzamento_premio_lua_fibo(linha),
            'X_Premio_Terminacoes': cruzamento_premio_terminacoes(linha),
            'X_Tempo_Primos_Moldura_Cluster': cruzamento_tempo_primos_moldura_cluster(linha),
            'X_Triplo_Primo_Moldura_Cluster': cruzamento_primos_moldura_cluster_triplo(linha),
            'X_Cruzamento_Supermassivo': cruzamento_supermassivo(linha),
            'FaseLua_Signo': preencher_fase_lua_signo(linha)

        }

        registros.append(registro)

    # Salvar resultado final
    df_ai = pd.DataFrame(registros)
    caminho_saida = os.path.join("dados_sena", "saida_tratada.xlsx")
    with pd.ExcelWriter(caminho_saida, engine='openpyxl', mode='a', if_sheet_exists='replace') as writer:
        df_ai.to_excel(writer, sheet_name='dados_AI_pro', index=False)

    print("✅ Aba 'dados_AI_pro' atualizada com todos os padrões!")


# --- Função Principal de Execução ---
def main():
    """Função principal que orquestra as etapas do processamento do Excel."""
    # 1. Verifica e fecha o arquivo de saída se estiver aberto
    verificar_e_fechar_excel(ARQUIVO_SAIDA) 
    
    # 2. Prepara o ambiente (cria pasta e arquivo de entrada de exemplo)
    preparar_ambiente()
    
    # 3. Executa a cópia da aba original e o processamento dos dados
    executar_copia_e_processamento() 
    ajustar_datas_todas_abas_simples()
    #aguardar_confirmacao()
    
    # 4. Analisa e escreve as probabilidades (AGORA NA ABA CORRETA)
    analisar_e_escrever_probabilidades() 
   # aguardar_confirmacao()

    calcular_e_escrever_prob_ultimos_2_jogos() # Nova função (probabilidade dos últimos 2 jogos)
   # aguardar_confirmacao()

    calcular_e_escrever_prob_ultimos_5_jogos() # Nova função (probabilidade dos últimos 5 jogos)
    #aguardar_confirmacao()

    copiar_colunas_especificas_para_nova_aba()#copia nova aba 
    #aguardar_confirmacao()

    copiar_e_agrupar_mapa_temporal(caminho_origem, caminho_destino)
    #aguardar_confirmacao()
    # 5. Adiciona formatação manual e aplica configurações gerais ao Excel
    # Importante: A formatação da coluna AH é feita DENTRO de aplicar_configuracoes_excel
    # quando ela é chamada para ABA_COPIA_PARA_SAIDA
    print("\n--- Executando copiar_e_agrupar_mapa_temporal ---")
    copiar_e_agrupar_mapa_temporal(caminho_origem, caminho_destino)
    #aguardar_confirmacao()

    # As funções abaixo usam o template
    print("\n--- Executando copiar_e_colar_trios_frequentes ---")
    copiar_e_colar_trios_frequentes(caminho_origem, caminho_destino)
    #aguardar_confirmacao()

    print("\n--- Executando copiar_e_colar_combinacoes_pares_frequentes ---")
    copiar_e_colar_combinacoes_pares_frequentes(caminho_origem, caminho_destino)
    #aguardar_confirmacao()

    print("\n--- Executando copiar_e_colar_ritmo_numerico ---")
    copiar_e_colar_ritmo_numerico(caminho_origem, caminho_destino)
    #aguardar_confirmacao()

    print("\n--- Executando copiar_e_colar_Atraso_Atual_Dezenas ---")
    copiar_e_colar_Atraso_Atual_Dezenas(caminho_origem, caminho_destino)
    #aguardar_confirmacao()

    print("\n--- Executando copiar_e_colar_Frequencia_Dezenas ---")
    copiar_e_colar_Frequencia_Dezenas(caminho_origem, caminho_destino)
    #aguardar_confirmacao()

    #ajustar_datas_todas_abas_simples()  #ajustas datas erradas para calculos
    #aguardar_confirmacao()

    print("\n--- Calculando e escrevendo Médias Móveis Ponderadas por linha na aba MegasenaEpreCal ---")
    sucesso_calculo = calcular_e_escrever_mmp_em_coluna_ak(
        caminho_arquivo_excel=caminho_destino,
        nome_aba_dados='MegasenaEpreCal',
        coluna_inicio_mmp=37, # AK
        periodos_mmp=[10, 20, 50]
    )

    if not sucesso_calculo:
        print("A operação de cálculo e escrita da MMP falhou.")
    else:
        print("A operação de cálculo e escrita da MMP foi concluída com sucesso.")
    #aguardar_confirmacao()

    print("\n--- Calculando e escrevendo Regressões de Dezenas ---")
    calcular_e_escrever_regressoes()
    #yaguardar_confirmacao()

    gerenciar_previsoes_e_salvamento_final()
    apagar_ultima_linha_com_valor_2()
    #aguardar_confirmacao()

    reorganiza()

    print("\n--- Iniciando o cálculo das sugestões e prova real ---")
    calcular_sugestoes_e_prova_real_em_az()
    #aguardar_confirmacao()

    print("--- Cálculo das sugestões e prova real concluído ---")
    logging.info("\n--- Iniciando o cálculo dos Indicadores Matemáticos Universais em BL ---")
    calcular_indicadores_matematicos_universais_em_bl()
    #aguardar_confirmacao()

    logging.info("--- Cálculo dos Indicadores Matemáticos Universais concluído ---")
    remover_coluna_fase_lua_e_ajustar()
    mesclar_dados_lua_e_analise_por_etapas()
    #aguardar_confirmacao()

    # 1. Carregue os dados
    df = carregar_dados()

    # 2. Crie o mapa de ausências históricas
    mapa_ausencias_hist = criar_mapa_ausencias(df)

    # 3. Gere a aba 'dados_AI_pro' com todos os padrões
    gerar_dados_AI_pro(df, mapa_ausencias_hist)

    #apagar_linha_megasena_simples()
    print("\n[🎉] Processo de geração de Excel concluído com sucesso!")

# --- Ponto de Entrada do Script ---
if __name__ == "__main__":
    main()