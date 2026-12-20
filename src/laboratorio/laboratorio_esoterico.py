import cmd
import datetime
import tkinter as tk
from tkinter import ttk, colorchooser, scrolledtext, messagebox
import threading
import time
import logging
import random
import re
from tkinter import filedialog
import pandas as pd
import math
import json
import platform
import subprocess
from openpyxl import load_workbook, Workbook # Importa Workbook também
from dataclasses import dataclass
import tkinter.font as tkfont
from packaging import version
from openpyxl.utils import get_column_letter
from openpyxl.styles import Font, Alignment
import sys, os
import time, contextlib
from zipfile import BadZipFile
from pathlib import Path
from tempfile import NamedTemporaryFile
import shutil
from pandas import Timestamp
sys.path.append(os.path.dirname(__file__))
# from analise_modular import App as AnaliseModularApp


# ======= SINCRONIZAÇÃO DO EXCEL (lock + espera) =======

ARQUIVO_EXCEL_PRINCIPAL = Path("dados_processados/laboratorio_palpites_esoterico.xlsx")
EXCEL_LOCK_FILE = str(ARQUIVO_EXCEL_PRINCIPAL) + ".lock"
_GLOBAL_EXCEL_MUTEX = threading.Lock()

def _acquire_excel_lock(timeout=60):
    """Lock cross-process via arquivo .lock"""
    t0 = time.time()
    while True:
        try:
            fd = os.open(EXCEL_LOCK_FILE, os.O_CREAT | os.O_EXCL | os.O_RDWR)
            os.write(fd, str(os.getpid()).encode())
            return fd
        except FileExistsError:
            if time.time() - t0 > timeout:
                raise TimeoutError("Timeout aguardando lock do Excel.")
            time.sleep(0.2)

def _release_excel_lock(fd):
    try:
        os.close(fd)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.remove(EXCEL_LOCK_FILE)

def _wait_file_stable(path, checks=3, interval=0.4, timeout=30):
    """Espera tamanho do arquivo estabilizar (evita abrir durante escrita)."""
    t0 = time.time()
    last = None
    ok = 0
    while True:
        try:
            size = os.path.getsize(path)
        except FileNotFoundError:
            size = None
        if size is not None and size == last:
            ok += 1
            if ok >= checks:
                return True
        else:
            ok = 0
        last = size
        if time.time() - t0 > timeout:
            return False
        time.sleep(interval)

# topo do arquivo (junto dos outros try/except de import)
try:
    from analise_modular import App as AnaliseModularApp
except ImportError as e:
    logging.error(f"Erro ao importar 'analise_modular.py': {e}")
    class AnaliseModularApp(tk.Toplevel):
        def __init__(self, master=None):
            super().__init__(master)
            messagebox.showerror("Erro", "Não foi possível carregar a tela de Análise AI.")


# Importa a nova classe da tela de estratégias e as constantes de arquivo/aba
try:
    from estrategias_rastreio import EstrategiasRastreioApp, ARQUIVO_EXCEL_PRINCIPAL, ABA_ESTRATEGIAS
except ImportError as e:
    logging.error(f"Erro ao importar 'estrategias_rastreio.py': {e}. Certifique-se de que o arquivo existe e está acessível.")
    # Define valores padrão para evitar erros, mas a funcionalidade será limitada
    class EstrategiasRastreioApp:
        def __init__(self, master=None):
            messagebox.showerror("Erro de Importação", "Não foi possível carregar a tela de Estratégias de Rastreio. Verifique o arquivo 'estrategias_rastreio.py'.")
            logging.error("Classe EstrategiasRastreioApp não pôde ser importada. Criando stub.")
            self.master = master
            # Garante que strategy_engine exista e tenha historical_data
            self.strategy_engine = type('obj', (object,), {'historical_data': None})()
        def lift(self): pass
        def focus_force(self): pass
        def transient(self, master): pass
        def grab_set(self): pass
        def wait_window(self, window): pass
        def winfo_exists(self): return False
    ARQUIVO_EXCEL_PRINCIPAL = os.path.join("dados_processados", "laboratorio_palpites_esoterico.xlsx")
    ABA_ESTRATEGIAS = "Estrategias"

# --- Importa a tela de Histórico de Jogos ---
try:
    from historico_jogos_app import HistoricoJogosApp
except ImportError as e:
    logging.error(f"Erro ao importar 'historico_jogos_app.py': {e}. Certifique-se de que o arquivo existe e está acessível.")
    class HistoricoJogosApp: # Mock para evitar quebra total
        def __init__(self, master=None, df_historico=None):
            messagebox.showerror("Erro de Importação", "Não foi possível carregar a tela de Histórico de Jogos. Verifique o arquivo 'historico_jogos_app.py'.")
            logging.error("Classe HistoricoJogosApp não pôde ser importada. Criando stub.")
            self.master = master
            self.df_historico = df_historico if df_historico is not None else pd.DataFrame()
        def lift(self): pass
        def focus_force(self): pass
        def transient(self, master): pass
        def grab_set(self): pass
        def wait_window(self, window): pass
        def winfo_exists(self): return False


def ensure_excel_sheet(excel_file_path, sheet_name, cols):
    """Garante que o arquivo/aba exista, compatível com versões antigas e novas do pandas."""
    
    pandas_ver = version.parse(pd.__version__)

    # Caso o arquivo ainda não exista, cria com a aba inicial
    if not os.path.exists(excel_file_path):
        df_empty = pd.DataFrame(columns=cols)
        df_empty.to_excel(excel_file_path, sheet_name=sheet_name, index=False)
        return

    if pandas_ver < version.parse("2.1.0"):
        # Método antigo (pandas aceita 'book')
        book = load_workbook(excel_file_path)
        if sheet_name not in book.sheetnames:
            df_empty = pd.DataFrame(columns=cols)
            # with pd.ExcelWriter(excel_file_path, engine='openpyxl', mode='a', if_sheet_exists='overlay', book=book) as writer:
            #     df_empty.to_excel(writer, sheet_name=sheet_name, index=False)
            ensure_excel_sheet(excel_file_path, sheet_name, cols)

    else:
        # Método novo (openpyxl puro)
        book = load_workbook(excel_file_path)
        if sheet_name not in book.sheetnames:
            ws = book.create_sheet(title=sheet_name)
            for col_index, col_name in enumerate(cols, 1):
                ws.cell(row=1, column=col_index, value=col_name)
            book.save(excel_file_path)



# --- Mock para a futura Tela_IA_psiquica.py ---
# Você precisará criar o arquivo 'Tela_IA_psiquica.py' e sua classe real
# try:
#     from Tela_IA_psiquica import Tela_IA_psiquica
# except ImportError as e:
#     logging.warning(f"Módulo 'Tela_IA_psiquica.py' não encontrado: {e}. Usando mock.")
#     class Tela_IA_psiquica:
#         def __init__(self, master=None):
#             messagebox.showwarning("Módulo Ausente", "O módulo 'Tela_IA_psiquica.py' não foi encontrado. A funcionalidade de Análise AI será limitada.")
#             self.master = master
#         def lift(self): pass
#         def focus_force(self): pass
#         def transient(self, master): pass
#         def grab_set(self): pass
#         def wait_window(self, window): pass
#         def winfo_exists(self): return False

# --- Constantes de Arquivo e Aba (consistente com data_manager.py) ---
ABA_MINHAS_VISOES = "MinhasVisoes"
ABA_HISTORICO_JOGOS = "HistoricoJogos"
ABA_ANALISE_AI = "AnaliseAI"

# --- Colunas esperadas para cada aba (consistente com data_manager.py) ---
COLUMNS_MINHAS_VISOES = [
    'Data Alvo', 'Concurso', 'Numeros Sorteados', 'Meu Chute', 'Meus Numeros', 'Chute AI',
    'Taxa Acerto', 'Taxa Precisao', 'Acertos', 'Probabilidade', 'PI', 'Distancia',
    'Nome Tecnica', 'Data Feito', 'Descricao Tecnica',
    'Ordem Tecnicas Aplicadas', 'Detalhes Numeros Marcados', 'Detalhes Sequencia Cliques', 'Detalhes Linhas Desenhadas', 'Formato Matriz'
]
COLUMNS_ESTRATEGIAS = ['ID_Estrategia', 'Nome_Estrategia', 'Descricao_Estrategia', 'Logica_Calculo', 'Ativa', 'Taxa_Deteccao', 'Confianca', 'Data_Criacao', 'Data_Ultima_Edicao']
#COLUMNS_HISTORICO_JOGOS = ['Concurso', 'Data Sorteio', 'Números Sorteados', 'Soma', 'Par_Impar', 'Repetidos_Ultimo', 'Ciclo']
COLUMNS_HISTORICO_JOGOS = ['Concurso','Data Sorteio','Números Sorteados','Números Pares','Números Ímpares','Números Primos','Repetidos no Concurso Anterior','Soma dos Números','Média Aritmética','Desvio Padrão','Múltiplos de 3','Números de Fibonacci','Números Triangulares','Números na Moldura','Números no Centro']
COLUMNS_ANALISE_AI = ['Concurso', 'Data Sorteio', 'Chute_AI', 'Tecnicas_Aplicadas', 'Resultado_Analise']

# --- Configuração de Logging ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s: %(message)s')

class TextHandler(logging.Handler):
    """Classe para redirecionar logs para um widget de texto do Tkinter."""
    def __init__(self, text_widget):
        super().__init__()
        self.text_widget = text_widget
        self.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s: %(message)s'))

    def emit(self, record):
        msg = self.format(record)
        # def append_message():
        #     self.text_widget.config(state='normal')
        #     self.text_widget.insert(tk.END, msg + '\n')
        #     self.text_widget.see(tk.END)
        #     self.text_widget.config(state='disabled')
        # self.text_widget.after(0, append_message).

    def append_message(self, msg: str):
        try:
            if not hasattr(self, "text_widget") or not self.text_widget.winfo_exists():
                # widget já foi destruído → ignora chamadas
                return
            self.text_widget.config(state='normal')
            self.text_widget.insert('end', msg + "\n")
            self.text_widget.config(state='disabled')
            self.text_widget.see('end')
        except Exception as e:
            import logging
            logging.debug(f"Ignorando append_message após destruição do widget: {e}")


# --- FUNÇÕES AUXILIARES INDEPENDENTES ---
def _calculate_luminance_standalone(hex_color):
    """Calcula a luminância aproximada de uma cor hexadecimal."""
    hex_color = hex_color.lstrip("#")
    try:
        r,g,b = [int(hex_color[i:i+2],16)/255.0 for i in (0,2,4)]
        return 0.2126*r + 0.7152*g + 0.0722*b
    except ValueError:
        logging.warning(f"Cor hexadecimal inválida para cálculo de luminância: {hex_color}. Retornando luminância padrão.")
        return 0.5

def _get_text_color_for_background_standalone(bg_hex):
    """Retorna 'white' ou 'black' para garantir contraste com a cor de fundo."""
    return "white" if _calculate_luminance_standalone(bg_hex) < 0.5 else "black"

# --- FIM DAS FUNÇÕES AUXILIARES INDEPENDENTES ---


# def ajustar_formatacao_excel(excel_path: str):
#     """
#     Ajusta larguras e formatação do Excel com proteção contra concorrência:
#     - aplica larguras fixas e cabeçalho em negrito nas abas MinhasVisoes e HistoricoJogos
#     - nas demais abas, só aplica cabeçalho em negrito e wrap_text (sem autosize pesado)
#     """
#     bold_font = Font(bold=True)
#     wrap_alignment = Alignment(wrap_text=True, vertical='top')

#     mv_widths = {
#         "Data Alvo": 10,
#         "Concurso": 8.43,
#         "Numeros Sorteados": 18,
#         "Meu Chute": 16.86,
#         "Meus Numeros": 71.86,
#         "Chute AI": 7.86,
#         "Taxa Acerto": 10.57,
#         "Taxa Precisao": 12.14,
#         "Acertos": 7,
#         "Probabilidade": 12.86,
#         "PI": 2,
#         "Distancia": 8.29,
#         "Nome Tecnica": 14.14,
#         "Data Feito": 10,
#         "Descricao Tecnica": 43.43,
#         "Ordem Tecnicas Aplicadas": 23.57,
#         "Detalhes Numeros Marcados": 255,
#         "Detalhes Sequencia Cliques": 25.29,
#         "Detalhes Linhas Desenhadas": 25.86,
#         "Formato Matriz": 14,
#         "Tecnica_Luz": 17.29
#     }

#     hist_widths = {
#         "Concurso": 8.43,
#         "Data Sorteio": 9.71,
#         "Números Sorteados": 18.29,
#         "Soma": 18.29,
#         "Par_Impar": 15.14,
#         "Repetidos_Ultimo": 17.57,
#         "Ciclo": 8.43
#     }

#     # não roda concorrente em múltiplas threads
#     with _GLOBAL_EXCEL_MUTEX:
#         lock_fd = None
#         try:
#             lock_fd = _acquire_excel_lock(timeout=60)
#             _wait_file_stable(excel_path, checks=3, interval=0.5, timeout=30)

#             # abrir com retries para driblar ZIP ainda em uso
#             wb = None
#             for attempt in range(8):
#                 try:
#                     wb = load_workbook(excel_path)
#                     break
#                 except (BadZipFile, EOFError, PermissionError) as e:
#                     if attempt == 7:
#                         logging.exception("Não foi possível abrir o Excel para ajustar formato: ")
#                         return
#                     time.sleep(0.6)
#             if wb is None:
#                 return

#             # Helper para comparar header
#             def _match_header(cell_value, target_name):
#                 if cell_value is None:
#                     return False
#                 return str(cell_value).strip().lower() == str(target_name).strip().lower()

#             # MinhasVisoes
#             if "MinhasVisoes" in wb.sheetnames:
#                 ws = wb["MinhasVisoes"]
#                 for header_cell in ws[1]:
#                     if header_cell.value is None:
#                         continue
#                     header_cell.font = bold_font
#                     header_cell.alignment = wrap_alignment
#                     for target_name, width in mv_widths.items():
#                         if _match_header(header_cell.value, target_name):
#                             ws.column_dimensions[get_column_letter(header_cell.column)].width = float(width)
#                             break
#                 for row in ws.iter_rows():
#                     for cell in row:
#                         if cell.value is not None:
#                             cell.alignment = wrap_alignment

#             # HistoricoJogos
#             if "HistoricoJogos" in wb.sheetnames:
#                 ws = wb["HistoricoJogos"]
#                 for header_cell in ws[1]:
#                     if header_cell.value is None:
#                         continue
#                     header_cell.font = bold_font
#                     header_cell.alignment = wrap_alignment
#                     for target_name, width in hist_widths.items():
#                         if _match_header(header_cell.value, target_name):
#                             ws.column_dimensions[get_column_letter(header_cell.column)].width = float(width)
#                             break
#                 for row in ws.iter_rows():
#                     for cell in row:
#                         if cell.value is not None:
#                             cell.alignment = wrap_alignment

#             # Outras abas: só cabeçalho bold + wrap
#             for ws in wb.worksheets:
#                 if ws.title in ("MinhasVisoes", "HistoricoJogos"):
#                     continue
#                 if ws.max_row < 1:
#                     continue
#                 for header_cell in ws[1]:
#                     if header_cell.value is not None:
#                         header_cell.font = bold_font
#                         header_cell.alignment = wrap_alignment
#                 for row in ws.iter_rows():
#                     for cell in row:
#                         if cell.value is not None:
#                             cell.alignment = wrap_alignment

#             wb.save(excel_path)
#             logging.info("Formatação do Excel ajustada e salva com sucesso.")

#         finally:
#             if lock_fd is not None:
#                 _release_excel_lock(lock_fd).

def ajustar_formatacao_excel(excel_path: str):
    """
    Ajusta larguras e formatação do Excel com proteção contra concorrência:
    - aplica larguras fixas e cabeçalho em negrito nas abas MinhasVisoes e HistoricoJogos
    - nas demais abas, só aplica cabeçalho em negrito e wrap_text (sem autosize pesado)
    - normaliza coluna Concurso para remover '.0'
    - autoajusta largura da coluna Data Alvo
    """
    bold_font = Font(bold=True)
    wrap_alignment = Alignment(wrap_text=True, vertical='top')

    mv_widths = {
        "Data Alvo": 10,  # será substituída por autoajuste
        "Concurso": 8.43,
        "Numeros Sorteados": 18,
        "Meu Chute": 16.86,
        "Meus Numeros": 71.86,
        "Chute AI": 7.86,
        "Taxa Acerto": 10.57,
        "Taxa Precisao": 12.14,
        "Acertos": 7,
        "Probabilidade": 12.86,
        "PI": 2,
        "Distancia": 8.29,
        "Nome Tecnica": 14.14,
        "Data Feito": 10,
        "Descricao Tecnica": 43.43,
        "Ordem Tecnicas Aplicadas": 23.57,
        "Detalhes Numeros Marcados": 255,
        "Detalhes Sequencia Cliques": 25.29,
        "Detalhes Linhas Desenhadas": 25.86,
        "Formato Matriz": 14,
        "Tecnica_Luz": 17.29
    }

    hist_widths = {
        "Concurso": 8.43,
        "Data Sorteio": 9.71,
        "Números Sorteados": 18.29,
        "Soma": 18.29,
        "Par_Impar": 15.14,
        "Repetidos_Ultimo": 17.57,
        "Ciclo": 8.43
    }

    # não roda concorrente em múltiplas threads
    with _GLOBAL_EXCEL_MUTEX:
        lock_fd = None
        try:
            lock_fd = _acquire_excel_lock(timeout=60)
            _wait_file_stable(excel_path, checks=3, interval=0.5, timeout=30)

            # abrir com retries para driblar ZIP ainda em uso
            wb = None
            for attempt in range(8):
                try:
                    wb = load_workbook(excel_path)
                    break
                except (BadZipFile, EOFError, PermissionError):
                    if attempt == 7:
                        logging.exception("Não foi possível abrir o Excel para ajustar formato: ")
                        return
                    time.sleep(0.6)
            if wb is None:
                return

            # Helper para comparar header
            def _match_header(cell_value, target_name):
                if cell_value is None:
                    return False
                return str(cell_value).strip().lower() == str(target_name).strip().lower()

            # MinhasVisoes
            if "MinhasVisoes" in wb.sheetnames:
                ws = wb["MinhasVisoes"]
                col_data_alvo = None
                col_concurso = None
                for header_cell in ws[1]:
                    if header_cell.value is None:
                        continue
                    header_text = str(header_cell.value).strip()
                    header_cell.font = bold_font
                    header_cell.alignment = wrap_alignment
                    for target_name, width in mv_widths.items():
                        if _match_header(header_cell.value, target_name):
                            # Guardar referências
                            if target_name.lower() == "data alvo":
                                col_data_alvo = header_cell.column
                            if target_name.lower() == "concurso":
                                col_concurso = header_cell.column
                            ws.column_dimensions[get_column_letter(header_cell.column)].width = float(width)
                            break

                # Normalizar coluna Concurso -> remover ".0"
                if col_concurso:
                    for row in ws.iter_rows(min_row=2, min_col=col_concurso, max_col=col_concurso):
                        cell = row[0]
                        if cell.value is not None:
                            try:
                                val = str(int(float(cell.value)))
                                cell.value = val
                            except Exception:
                                cell.value = str(cell.value)

                # Autoajuste da coluna Data Alvo
                if col_data_alvo:
                    max_len = 0
                    for row in ws.iter_rows(min_row=2, min_col=col_data_alvo, max_col=col_data_alvo):
                        cell = row[0]
                        if cell.value is not None:
                            max_len = max(max_len, len(str(cell.value)))
                    if max_len > 0:
                        ws.column_dimensions[get_column_letter(col_data_alvo)].width = max_len + 2

                # Aplicar alinhamento geral
                for row in ws.iter_rows():
                    for cell in row:
                        if cell.value is not None:
                            cell.alignment = wrap_alignment

            # HistoricoJogos
            if "HistoricoJogos" in wb.sheetnames:
                ws = wb["HistoricoJogos"]
                col_concurso = None
                for header_cell in ws[1]:
                    if header_cell.value is None:
                        continue
                    header_text = str(header_cell.value).strip()
                    header_cell.font = bold_font
                    header_cell.alignment = wrap_alignment
                    for target_name, width in hist_widths.items():
                        if _match_header(header_cell.value, target_name):
                            if target_name.lower() == "concurso":
                                col_concurso = header_cell.column
                            ws.column_dimensions[get_column_letter(header_cell.column)].width = float(width)
                            break
#logging.debug("Executado arquivo de analises extra após _update_selected_numbers_display")

                # Normalizar coluna Concurso
                if col_concurso:
                    for row in ws.iter_rows(min_row=2, min_col=col_concurso, max_col=col_concurso):
                        cell = row[0]
                        if cell.value is not None:
                            try:
                                val = str(int(float(cell.value)))
                                cell.value = val
                            except Exception:
                                cell.value = str(cell.value)

                for row in ws.iter_rows():
                    for cell in row:
                        if cell.value is not None:
                            cell.alignment = wrap_alignment

            # Outras abas: só cabeçalho bold + wrap
            for ws in wb.worksheets:
                if ws.title in ("MinhasVisoes", "HistoricoJogos"):
                    continue
                if ws.max_row < 1:
                    continue
                for header_cell in ws[1]:
                    if header_cell.value is not None:
                        header_cell.font = bold_font
                        header_cell.alignment = wrap_alignment
                for row in ws.iter_rows():
                    for cell in row:
                        if cell.value is not None:
                            cell.alignment = wrap_alignment

            wb.save(excel_path)
            logging.info("Formatação do Excel ajustada e salva com sucesso.")

        finally:
            if lock_fd is not None:
                _release_excel_lock(lock_fd)


@dataclass
class Card:
    """Representa um 'card' (número) na matriz para cálculo de layout."""
    number: int
    x1: float; y1: float; x2: float; y2: float
    cx: float; cy: float

# class EsotericLabApp(tk.Tk):
class EsotericLabApp(tk.Toplevel):
    """
    Classe principal da aplicação "Laboratório ade Palpites Esotérico".
    Gerencia a interface do usuário, interações e orchestra as chamadas para
    outras telas e módulos de lógica.
    """
    def __init__(self, master=None):
        super().__init__(master)
        self.title("Laboratório de Palpites Esotérico")
        self.geometry("1000x1020")
        self.resizable(True, True)
        self.master = master
        self.protocol("WM_DELETE_WINDOW", self._on_close)


    # def __init__(self):
    #     super().__init__()
    #     self.title("Laboratório de Palpites Esotérico")
    #     self.geometry("1000x1020")
    #     self.resizable(True, True)
    #     #self.protocol("WM_DELETE_WINDOW", self._on_closing)
    #     self.protocol("WM_DELETE_WINDOW", self.on_closing)

        self.is_matrix_maximized = False        

        # --- Atributos de Estado da Aplicação ---
        self.current_marking_color = "#90EE90"
        self.current_line_color = "#0000FF"
        self.current_bg_color = "#F0F0F0"

        self.default_button_bg = self.current_bg_color
        
        # self.selected_numbers_ordered agora é uma LISTA de dicionários para PRESERVAR A ORDEM
        self.selected_numbers_ordered = [] # [{'number': N, 'color': C, 'time_elapsed': T}]
        self.number_canvas_items = {}

        self.stop_animation_flag = threading.Event()
        self.animation_thread = None
        self.reproduction_speed = 0.5

        self.last_data_feito = pd.Timestamp.now().strftime('%d/%m/%Y')

        self.tecnicas_checkboxes = {}
        self.chute_text_var = tk.StringVar()
        self.chute_text_var.trace_add("write", self._check_guess_button_state)
        self.selected_nomes_tecnicas_count_var = tk.IntVar(value=0)
        self.selected_nomes_tecnicas_count_var.trace_add("write", self._check_guess_button_state)

        self.number_size_var = tk.StringVar(value="medium")
        self.matrix_format_var = tk.StringVar(value="square")

        self.drawing_canvas = None
        self.current_layout_format = "square"

        self.line_mode = False
        self.line_start_x = None
        self.line_start_y = None
        self.current_drawing_line_id = None
        self.line_data = []

        self.last_click_time = None
        self.click_sequence_details = []

        self._resize_job = None

        self.selected_numbers_entry = None
        self.save_guess_button = None
        self.log_text_widget = None

        # Instâncias das telas filhas (inicializadas como None)
        self.historico_jogos_window = None
        self.analise_ai_window = None
        self.estrategias_window = None


         # Cria uma StringVar para monitorar as mudanças no campo de entrada
        self.selected_numbers_entry_var = tk.StringVar()
        self._suppress_verification = False

        # Vincula a StringVar à nossa nova função de validação
        self.selected_numbers_entry_var.trace_add("write", self._verificar_e_marcar_numeros)
        self.session_nomes_tecnicas = []  # fallback legacy; mantido só p/ compatibilidade



        self._setup_ui()
        logging.info("Aplicação Laboratório de Palpites Esotérico iniciada.")
        # NOVO: Chamar a função para garantir o arquivo Excel e as abas
        self.garantir_arquivo_excel_e_abas_existem()
        # Em seguida, importamos os dados para a aba de histórico
        self.importar_dados_historico()
        try:
            ajustar_formatacao_excel(ARQUIVO_EXCEL_PRINCIPAL)
        except Exception as e:
            logging.exception("Falha ao ajustar formatação do Excel na inicialização: %s", e)


    def _auto_sync_on_save(self, new_row_index=None):
        """
        Sincroniza MinhasVisoes com HistoricoJogos após salvamento.
        - Procura por linhas em MinhasVisoes que tenham 'Data Alvo' mas estejam sem 'Concurso' ou 'Numeros Sorteados'
        e tenta preencher a partir de HistoricoJogos (comparando datas normalizadas).
        - Se new_row_index for fornecido, tenta atualizar primeiro essa linha (mais eficiente).
        - Retorna número de linhas atualizadas.
        """
        import logging, pandas as pd, os
        try:
            path = ARQUIVO_EXCEL_PRINCIPAL
            if not path or not os.path.exists(path):
                logging.info("_auto_sync_on_save: arquivo Excel não encontrado; nada a sincronizar.")
                return 0

            # Lê as duas abas em DataFrame (read only)
            try:
                xls = pd.ExcelFile(path, engine='openpyxl')
            except Exception as e:
                logging.warning(f"_auto_sync_on_save: falha ao abrir Excel ({e}); abortando.")
                return 0

            if ABA_MINHAS_VISOES not in xls.sheet_names or ABA_HISTORICO_JOGOS not in xls.sheet_names:
                logging.debug("_auto_sync_on_save: uma das abas necessárias não existe.")
                return 0

            df_mv = pd.read_excel(xls, sheet_name=ABA_MINHAS_VISOES, engine='openpyxl', dtype=str)
            df_hist = pd.read_excel(xls, sheet_name=ABA_HISTORICO_JOGOS, engine='openpyxl', dtype=str)

            # Normaliza colunas de data para formato YYYY-MM-DD para comparação robusta
            def norm_date_str(val):
                try:
                    if pd.isna(val): return ""
                except Exception:
                    pass
                s = str(val).strip()
                if not s: return ""
                try:
                    ts = pd.to_datetime(s, dayfirst=True, errors='coerce')
                    if pd.isna(ts): return s
                    return ts.strftime("%Y-%m-%d")
                except Exception:
                    return s

            # cria mapa de lookup: data_normalizada -> (Concurso, Números)
            hist_map = {}
            for _, row in df_hist.iterrows():
                d = norm_date_str(row.get('Data Sorteio') or row.get('Data') or "")
                if not d:
                    continue
                conc = row.get('Concurso') if 'Concurso' in row.index else row.get('Concurso', "")
                nums = row.get('Números Sorteados') if 'Números Sorteados' in row.index else row.get('Numeros') if 'Numeros' in row.index else ""
                hist_map[d] = (conc, nums)

            updated = 0

            # Define as colunas alvo no DataFrame (se não existirem, cria)
            for c in ('Concurso', 'Numeros Sorteados'):
                if c not in df_mv.columns:
                    df_mv[c] = ""

            # prioridade: se new_row_index informado, tenta atualizá-la primeiro
            indices = []
            if new_row_index is not None and isinstance(new_row_index, int) and 1 <= new_row_index <= len(df_mv):
                indices.append(new_row_index - 1)  # converte para 0-based
            # depois varre todas as linhas
            indices.extend([i for i in range(len(df_mv)) if i not in indices])

            for i in indices:
                row = df_mv.iloc[i]
                data_alvo = row.get('Data Alvo') or row.get('Data') or ""
                data_norm = norm_date_str(data_alvo)
                if not data_norm:
                    continue
                # só atualiza se vier vazio em concurso ou numeros
                if (not row.get('Concurso') or str(row.get('Concurso')).strip() == "") or (not row.get('Numeros Sorteados') or str(row.get('Numeros Sorteados')).strip() == ""):
                    if data_norm in hist_map:
                        conc, nums = hist_map[data_norm]
                        df_mv.at[i, 'Concurso'] = conc
                        df_mv.at[i, 'Numeros Sorteados'] = nums
                        # recalcula métricas básicas (se tiver a função)
                        try:
                            metrics = self._compute_basic_metrics(df_mv.at[i, 'Meus Numeros'] if 'Meus Numeros' in df_mv.columns else df_mv.at[i, 'Meu Chute'], nums)
                            for k, v in metrics.items():
                                if k in df_mv.columns:
                                    df_mv.at[i, k] = v
                        except Exception:
                            pass
                        updated += 1

            # Se atualizou algo, salva a aba MinhasVisoes (usando helper atômico se existir)
            if updated > 0:
                try:
                    # usa helper de salvar aba se disponível
                    try:
                        self._save_sheet(path, ABA_MINHAS_VISOES, df_mv)
                    except Exception:
                        # fallback: escreve somente a aba (cuidado, mas normalmente funciona)
                        with pd.ExcelWriter(path, engine='openpyxl', mode='a', if_sheet_exists='replace') as writer:
                            df_mv.to_excel(writer, sheet_name=ABA_MINHAS_VISOES, index=False)
                    logging.info(f"_auto_sync_on_save: atualizei {updated} linhas em MinhasVisoes a partir do HistoricoJogos.")
                except Exception as e:
                    logging.warning(f"_auto_sync_on_save: falha ao salvar MinhasVisoes após sincronização: {e}")

            return updated

        except Exception as e:
            logging.exception("_auto_sync_on_save: erro inesperado: %s", e)
            return 0




    # def on_closing(self):
    #     self.destroy()
    #     if self.master:
    #         self.master._restore_parent_window()

    # def _on_close(self):
    #     self.destroy()
    #     if self.master:
    #         self.master.deiconify()
    # def _on_close(self):
    #     try:
    #         if self.master:
    #             if hasattr(self.master, "_restore_parent_window"):
    #                 self.master._restore_parent_window()
    #             else:
    #                 self.master.deiconify()
    #         self.destroy()
    #     except Exception as e:
    #         logging.error(f"Erro ao fechar janela: {e}")

    def _on_close(self):
        """
        Fecha esta janela de forma segura.
        
        - Se houver master (janela pai), restaura ou re-exibe.
        - Se não houver master, apenas destrói a janela atual.
        - Loga e captura exceções para não quebrar a aplicação.
        """
        # try:
        #     if self.master is not None:  # 🔒 proteção contra None
        #         if hasattr(self.master, "_restore_parent_window"):
        #             # Se o master tiver método para restaurar → usa
        #             self.master._restore_parent_window()
        #         else:
        #             # Caso contrário, apenas reexibe
        #             try:
        #                 self.master.deiconify()
        #             except Exception as e:
        #                 logging.warning(f"⚠️ Não consegui reexibir master: {e}")
        #     else:
        #         logging.info("Janela não possui master. Fechando apenas esta instância.")

        #     # 🔧 Fecha a janela atual
        #     self.destroy()

        # except Exception as e:
        #     logging.error(f"Erro ao fechar janela: {e}", exc_info=True)
        try:
            # Cancela todos os afters associados à janela
            if hasattr(self, "after_id"):
                try:
                    self.after_cancel(self.after_id)
                except Exception:
                    pass
            # Cancela todos os afters filhos
            for child in self.winfo_children():
                try:
                    child.after_cancel(child)
                except Exception:
                    pass
        except Exception:
            pass

        # Agora continue o fechamento normal
        try:
            self.master._restore_parent_window()
        except Exception:
            pass
        self.destroy()



    # def report_callback_exception(self, exc, val, tb):
    #     logging.error("Exceção capturada no Tkinter", exc_info=(exc, val, tb))
    #     messagebox.showerror("Erro", f"Ocorreu um erro: {val}")

    def report_callback_exception(self, exc, val, tb):
        """
        Captura exceções globais do Tkinter que ocorrerem em callbacks.
        - Loga traceback completo.
        - Mostra popup amigável para o usuário.
        - Nunca deixa a aplicação quebrar silenciosamente.
        """
        import traceback

        # 🔒 Gera traceback detalhado em string
        err_msg = "".join(traceback.format_exception(exc, val, tb))

        # 📜 Loga o erro completo
        logging.error("❌ Exceção capturada no Tkinter:\n%s", err_msg)

        # 💬 Mostra popup para o usuário (proteção caso messagebox falhe)
        try:
            messagebox.showerror("Erro", f"Ocorreu um erro inesperado:\n{val}")
        except Exception as e:
            logging.warning(f"Falha ao mostrar messagebox de erro: {e}")
            




    def _setup_ui(self):
        """
        Configura todos os elementos da interface do usuário principal,
        seguindo estritamente o layout e a ordem do desenho fornecido.
        """
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=3)
        
        self.grid_rowconfigure(0, weight=0)
        self.grid_rowconfigure(1, weight=1)
        self.grid_rowconfigure(2, weight=0)
        self.grid_rowconfigure(3, weight=0)

        top_bar_frame = ttk.Frame(self)
        top_bar_frame.grid(row=0, column=0, columnspan=2, pady=10, sticky="ew")
        top_bar_frame.grid_columnconfigure(0, weight=1)
        ttk.Label(top_bar_frame, text="Laboratório de Palpites Esotérico", font=("Arial", 16, "bold")).grid(row=0, column=0, sticky="w", padx=10)
        top_bar_frame.grid_columnconfigure(1, weight=0)
        ttk.Button(top_bar_frame, text="Sair", command=self._on_closing).grid(row=0, column=1, padx=5, sticky="e")

        color_control_frame = ttk.LabelFrame(self, text="Cores", padding="2")
        color_control_frame.grid(row=1, column=0, sticky="ns", padx=5, pady=5)
        
        color_selectors_vertical_frame = ttk.Frame(color_control_frame)
        color_selectors_vertical_frame.pack(expand=True, fill=tk.BOTH, padx=5, pady=5)
        
        self.marking_color_button = tk.Button(
            color_selectors_vertical_frame,
            text="M\nA\nR\nC\nA\nÇ\nÃ\nO",
            command=self._choose_marking_color,
            bg=self.current_marking_color,
            width=2,
            height=8,
            wraplength=1,
            justify=tk.CENTER,
            relief="raised",
            font=("Arial", 7)
        )
        self.marking_color_button.pack(side=tk.TOP, pady=1, padx=1, fill=tk.X)
        self.marking_color_button.config(state=tk.NORMAL)

        self.line_color_button = tk.Button(
            color_selectors_vertical_frame,
            text="L\nI\nN\nH\nA",
            command=self._toggle_line_mode,
            bg=self.current_line_color,
            width=2,
            height=5,
            wraplength=1,
            justify=tk.CENTER,
            relief="raised",
            font=("Arial", 7)
        )
        self.line_color_button.pack(side=tk.TOP, pady=1, padx=1, fill=tk.X)
        self.line_color_button.bind("<Button-3>", lambda e: self._choose_line_color())
        
        self.bg_color_button = tk.Button(
            color_selectors_vertical_frame,
            text="M\nA\nT\nR\nI\nZ",
            command=self._choose_bg_color,
            bg=self.current_bg_color,
            width=2,
            height=6,
            wraplength=1,
            justify=tk.CENTER,
            relief="raised",
            font=("Arial", 7)
        )
        self.bg_color_button.pack(side=tk.TOP, pady=1, padx=1, fill=tk.X)

        ttk.Separator(color_selectors_vertical_frame, orient="horizontal").pack(side=tk.TOP, fill=tk.X, pady=3)

        ttk.Button(
            color_selectors_vertical_frame,
            text="L\nI\nM\nP\nA\nR",
            command=self._clear_markings,
            width=2,
        ).pack(side=tk.TOP, pady=1, padx=1, fill=tk.X)

        main_content_frame = ttk.Frame(self)
        main_content_frame.grid(row=1, column=1, sticky="nsew", padx=5, pady=5)
        main_content_frame.grid_columnconfigure(0, weight=1)
        main_content_frame.grid_rowconfigure(0, weight=1)
        main_content_frame.grid_rowconfigure(1, weight=0)
        main_content_frame.grid_rowconfigure(2, weight=0)
        main_content_frame.grid_rowconfigure(3, weight=0)

        matrix_section_frame = ttk.Frame(main_content_frame)
        matrix_section_frame.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        matrix_section_frame.grid_rowconfigure(0, weight=1)
        matrix_section_frame.grid_columnconfigure(0, weight=1)

        self.matrix_container_frame = ttk.LabelFrame(matrix_section_frame, text="Matriz de Números")
        self.matrix_container_frame.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        self.matrix_container_frame.grid_rowconfigure(0, weight=1)
        self.matrix_container_frame.grid_columnconfigure(0, weight=1)

        self.drawing_canvas = tk.Canvas(self.matrix_container_frame, bg=self.current_bg_color, highlightthickness=0, relief="flat")
        self.drawing_canvas.grid(row=0, column=0, sticky="nsew")

        self.drawing_canvas.bind("<Button-1>", self._on_canvas_click)
        self.drawing_canvas.bind("<Control-Button-1>", lambda e: self._choose_marking_color())
        self.drawing_canvas.bind("<Configure>", self._on_canvas_resize)

        self._set_square_layout()
        
        format_control_frame = ttk.Frame(matrix_section_frame)
        format_control_frame.grid(row=1, column=0, sticky="ew", pady=5)
        #format_control_frame.grid(row=2, column=0, sticky="ew", padx=5, pady=2)
        format_control_frame.grid_columnconfigure(0, weight=1)
        format_control_frame.grid_columnconfigure(1, weight=0)
        format_control_frame.grid_columnconfigure(2, weight=0)
        format_control_frame.grid_columnconfigure(3, weight=0)
        format_control_frame.grid_columnconfigure(4, weight=0)
        format_control_frame.grid_columnconfigure(5, weight=0)
        format_control_frame.grid_columnconfigure(6, weight=0)
        format_control_frame.grid_columnconfigure(7, weight=1)


        self.is_matrix_maximized = False  # FLAG DE ESTADO


        ttk.Radiobutton(format_control_frame, text="⬛ Quadrado", value="square", variable=self.matrix_format_var, command=lambda: self._change_matrix_format("square")).grid(row=0, column=1, padx=5, pady=2)
        ttk.Radiobutton(format_control_frame, text="▬ Retângulo", value="rectangle", variable=self.matrix_format_var, command=lambda: self._change_matrix_format("rectangle")).grid(row=0, column=2, padx=5, pady=2)
        ttk.Radiobutton(format_control_frame, text="⚫ Círculo", value="circle", variable=self.matrix_format_var, command=lambda: self._change_matrix_format("circle")).grid(row=0, column=3, padx=5, pady=2)
        ttk.Radiobutton(format_control_frame, text="⬢ Hexágono", value="hexagon", variable=self.matrix_format_var, command=lambda: self._change_matrix_format("hexagon")).grid(row=0, column=4, padx=5, pady=2)
        ttk.Radiobutton(format_control_frame, text="⬟ Pentágono", value="pentagon", variable=self.matrix_format_var, command=lambda: self._change_matrix_format("pentagon")).grid(row=0, column=5, padx=5, pady=2)
        ttk.Radiobutton(format_control_frame, text="Quadrado Fixo", value="strict_square", variable=self.matrix_format_var, command=lambda: self._change_matrix_format("strict_square")).grid(row=0, column=6, padx=5, pady=2)
        #ttk.Button(format_control_frame, text="🖵 Max", command=self._toggle_matrix_maximize).grid(row=0, column=5, padx=5, pady=2)



        size_reproduce_frame = ttk.Frame(matrix_section_frame)
        size_reproduce_frame.grid(row=2, column=0, sticky="ew", pady=5)
        size_reproduce_frame.grid_columnconfigure(0, weight=0)
        size_reproduce_frame.grid_columnconfigure(1, weight=0)
        size_reproduce_frame.grid_columnconfigure(2, weight=0)
        size_reproduce_frame.grid_columnconfigure(3, weight=0)
        size_reproduce_frame.grid_columnconfigure(4, weight=1)
        size_reproduce_frame.grid_columnconfigure(5, weight=0)
        size_reproduce_frame.grid_columnconfigure(6, weight=1)
        size_reproduce_frame.grid_columnconfigure(7, weight=0)
        size_reproduce_frame.grid_columnconfigure(8, weight=0)

        ttk.Label(size_reproduce_frame, text="Tamanho números:").grid(row=0, column=0, sticky="w", padx=2, pady=2)
        ttk.Radiobutton(size_reproduce_frame, text="P", value="small", variable=self.number_size_var, command=lambda: self._change_number_size("small")).grid(row=0, column=1, sticky="w")
        ttk.Radiobutton(size_reproduce_frame, text="M", value="medium", variable=self.number_size_var, command=lambda: self._change_number_size("medium")).grid(row=0, column=2, sticky="w")
        ttk.Radiobutton(size_reproduce_frame, text="G", value="large", variable=self.number_size_var, command=lambda: self._change_number_size("large")).grid(row=0, column=3, sticky="w")

        ttk.Label(size_reproduce_frame, text="Reproduzir 10 jogos").grid(row=0, column=5, sticky="e", padx=2, pady=2)
        self.speed_slider = ttk.Scale(size_reproduce_frame, from_=0.1, to_=2.0, orient=tk.HORIZONTAL, command=self._update_reproduction_speed)
        self.speed_slider.set(0.5)
        self.speed_slider.grid(row=0, column=6, sticky="ew", padx=2, pady=2)
        ttk.Label(size_reproduce_frame, text="2s").grid(row=0, column=7, sticky="w")

        ttk.Button(size_reproduce_frame, text="▶", command=lambda: self._reproduce_games(10)).grid(row=0, column=8, sticky="e", padx=2, pady=2)

        technique_details_frame = ttk.LabelFrame(main_content_frame, text="Detalhes da Técnica")
        technique_details_frame.grid(row=1, column=0, sticky="ew", padx=5, pady=5)
        
        technique_details_frame.grid_columnconfigure(0, weight=0)
        technique_details_frame.grid_columnconfigure(1, weight=1)
        technique_details_frame.grid_columnconfigure(2, weight=0)
        technique_details_frame.grid_columnconfigure(3, weight=1)

        ttk.Label(technique_details_frame, text="Números selecionados:").grid(row=0, column=0, sticky="w", padx=2, pady=2)
        # self.selected_numbers_entry = ttk.Entry(technique_details_frame, state="readonly", font=("Inter", 10))
        # self.selected_numbers_entry = ttk.Entry(technique_details_frame, state="normal", font=("Inter", 10))
        self.selected_numbers_entry = ttk.Entry(technique_details_frame,state="normal",font=("Inter", 10),textvariable=self.selected_numbers_entry_var )
        self.selected_numbers_entry.grid(row=0, column=1, columnspan=2, sticky="ew", padx=2, pady=2)
        #ttk.Button(technique_details_frame, text="Salvar Números", command=self._save_selected_numbers).grid(row=0, column=3, sticky="e", padx=2, pady=2)
        ttk.Button(technique_details_frame, text="Salvar Números", command=self._on_save_selected_numbers).grid(row=0, column=3, sticky="e", padx=2, pady=2)
        

        ttk.Label(technique_details_frame, text="Nome técnica:").grid(row=1, column=0, sticky="w", padx=2, pady=2)
        self.nome_tecnica_entry = ttk.Entry(technique_details_frame, font=("Inter", 10))
        self.nome_tecnica_entry.grid(row=1, column=1, columnspan=3, sticky="ew", padx=2, pady=2)

        ttk.Label(technique_details_frame, text="Data alvo:").grid(row=2, column=0, sticky="w", padx=2, pady=2)
        self.data_alvo_entry = ttk.Entry(technique_details_frame, font=("Inter", 10), width=10)
        self.data_alvo_entry.grid(row=2, column=1, sticky="w", padx=2, pady=2)

        ttk.Label(technique_details_frame, text="Data feito:").grid(row=2, column=2, sticky="w", padx=2, pady=2)
        self.data_feito_entry = ttk.Entry(technique_details_frame, font=("Inter", 10), width=10)
        self.data_feito_entry.grid(row=2, column=3, sticky="w", padx=2, pady=2)
        self.data_feito_entry.insert(0, self.last_data_feito)

        ttk.Label(technique_details_frame, text="Descrição técnica:").grid(row=3, column=0, sticky="nw", padx=2, pady=2)
        self.descricao_tecnica_text = scrolledtext.ScrolledText(technique_details_frame, wrap=tk.WORD, height=3, font=("Inter", 10))
        self.descricao_tecnica_text.grid(row=3, column=1, columnspan=3, sticky="ew", padx=2, pady=2)

        bottom_cadastro_frame = ttk.Frame(main_content_frame)
        bottom_cadastro_frame.grid(row=2, column=0, sticky="nsew", padx=5, pady=5)
        
        bottom_cadastro_frame.grid_columnconfigure(0, weight=1)
        bottom_cadastro_frame.grid_columnconfigure(1, weight=1)
        bottom_cadastro_frame.grid_rowconfigure(0, weight=1)

        self.lista_tecnicas_frame = ttk.LabelFrame(bottom_cadastro_frame, text="Lista Técnicas")
        self.lista_tecnicas_frame.grid(row=0, column=0, sticky="nsew", padx=5, pady=(5, 0))
        self.lista_tecnicas_frame.config(height=100) # Adiciona altura fixa para o frame
        self.lista_tecnicas_frame.grid_propagate(False) # Garante que a altura seja respeitada

        tech_canvas = tk.Canvas(self.lista_tecnicas_frame)
        tech_canvas.grid(row=0, column=0, sticky="nsew")
        tech_scrollbar = ttk.Scrollbar(self.lista_tecnicas_frame, orient="vertical", command=tech_canvas.yview)
        tech_scrollbar.grid(row=0, column=1, sticky="ns")
        tech_canvas.configure(yscrollcommand=tech_scrollbar.set)
        tech_canvas.bind('<Configure>', lambda e: tech_canvas.configure(scrollregion = tech_canvas.bbox("all")))

        self.tech_frame_inner = ttk.Frame(tech_canvas)
        tech_canvas.create_window((0, 0), window=self.tech_frame_inner, anchor="nw")
        self.tech_frame_inner.grid_columnconfigure(0, weight=1)

        self.refresh_strategies_list()

        my_guesses_frame = ttk.LabelFrame(bottom_cadastro_frame, text="Meus Chutes")
        my_guesses_frame.grid(row=0, column=1, sticky="nsew", padx=5, pady=(5, 0))
        my_guesses_frame.grid_rowconfigure(1, weight=1)
        my_guesses_frame.grid_columnconfigure(0, weight=1)
        my_guesses_frame.grid_columnconfigure(1, weight=1)

        ttk.Label(my_guesses_frame, text="Chute (ex: 1,10,20,30,40,50):").grid(row=0, column=0, columnspan=2, sticky="w", padx=2, pady=2)
        self.chute_entry = ttk.Entry(my_guesses_frame, font=("Inter", 10), textvariable=self.chute_text_var)
        self.chute_entry.grid(row=1, column=0, columnspan=2, sticky="ew", padx=2, pady=2)
        # NOVO: Bind para validação e vírgula automática
        self.chute_entry.bind("<KeyRelease>", self._on_chute_key_release)
        
        ttk.Button(my_guesses_frame, text="Gerar Chute AI", command=self._generate_ai_guess).grid(row=2, column=0, sticky="w", padx=2, pady=2)
        #ttk.Button(my_guesses_frame,text="Importar Massivo",command=self._importar_massivo).grid(row=2, column=2, sticky="e", padx=2, pady=2)
        self.save_guess_button = ttk.Button(my_guesses_frame, text="Salvar Chute", command=self._save_my_guess, state=tk.DISABLED)
        self.save_guess_button.grid(row=2, column=1, sticky="e", padx=2, pady=2)

        navigation_buttons_frame = ttk.Frame(self)
        navigation_buttons_frame.grid(row=2, column=0, columnspan=2, pady=5, sticky="ew")
        navigation_buttons_frame.config(height=40)
        navigation_buttons_frame.grid_propagate(False)

        navigation_buttons_frame.grid_columnconfigure(0, weight=1)
        navigation_buttons_frame.grid_columnconfigure(1, weight=0)
        navigation_buttons_frame.grid_columnconfigure(2, weight=0)
        navigation_buttons_frame.grid_columnconfigure(3, weight=0)
        navigation_buttons_frame.grid_columnconfigure(4, weight=0)
        navigation_buttons_frame.grid_columnconfigure(5, weight=1)

        # [REMOVIDO a pedido do Doug] Estrategias Rastreio (lixo) — coluna 1 agora e a MANDALA
        ttk.Button(navigation_buttons_frame, text="Análise AI (cruza meus chutes)", command=self._open_analise_cruzamento).grid(row=0, column=2, padx=2, pady=2, sticky="ew")
        # [REMOVIDO a pedido do Doug] Historico Jogos (lixo) — coluna 3 livre
        ttk.Button(navigation_buttons_frame, text="Abrir Excel", command=self._open_excel).grid(row=0, column=4, padx=2, pady=2, sticky="ew")
        # btn_analise_todos = tk.Button(frame, text="Analisar Todos", command=lambda: self.executar_analises_completas(modo=1))
        # btn_analise_todos.pack(side=tk.LEFT, padx=5)
        btn_analise_todos = tk.Button(navigation_buttons_frame,text="Analisar Todos",command=lambda: self._executar_analise_padroes(modo=1))
        btn_analise_todos.grid(row=0, column=6, padx=5, pady=2)

        # [PAINEL CENTRAL do Doug] chute final + rastro de origem
        ttk.Button(navigation_buttons_frame, text="\U0001F3AF CHUTE FINAL",
                   command=self._open_chute_final).grid(row=0, column=5, padx=5, pady=2)

        # [AJUSTE FINAL] MANDALA NOVA na linha principal (row=0), sem botoes escondidos
        ttk.Button(navigation_buttons_frame, text="\U0001F300 MANDALA",
                   command=self._open_mandala_nova).grid(row=0, column=1, padx=2, pady=2, sticky="ew")

        # ═══════════════════════════════════════════════════════════════════
        # SEÇÃO PIPELINE MEGA SENA — botões na ORDEM DE EXECUÇÃO (pedido do Doug)
        # Esta seção é separada de "Meus Chutes". Cada botão depende do anterior.
        # ═══════════════════════════════════════════════════════════════════
        pipeline_frame = ttk.LabelFrame(self, text="⚙️ PIPELINE MEGA SENA (siga a ordem)")
        pipeline_frame.grid(row=3, column=0, columnspan=2, pady=5, sticky="ew", padx=5)
        for i in range(4):
            pipeline_frame.grid_columnconfigure(i, weight=1)

        # ordem 1: gerar os chutes de todas as fontes (base de tudo)
        ttk.Button(pipeline_frame, text="1️⃣ GERAR CHUTES (Pipeline)",
                   command=self._run_pipeline_completo).grid(row=0, column=0, padx=3, pady=4, sticky="ew")
        # ordem 2: chute final (usa o que o pipeline gerou)
        ttk.Button(pipeline_frame, text="2️⃣ CHUTE FINAL",
                   command=self._open_chute_final).grid(row=0, column=1, padx=3, pady=4, sticky="ew")
        # ordem 3: visualização/animação (analisa o que foi gerado)
        ttk.Button(pipeline_frame, text="3️⃣ VISUALIZAÇÃO / ANIMAÇÃO",
                   command=self._open_animation_window).grid(row=0, column=2, padx=3, pady=4, sticky="ew")
        # laboratório de evolução — independente, fica no fim (pesquisa)
        ttk.Button(pipeline_frame, text="🧪 LAB DE EVOLUÇÃO (pesquisa)",
                   command=self._open_lab_evolucao).grid(row=0, column=3, padx=3, pady=4, sticky="ew")

        # ── TELAS VISUAIS (web) — análise visual de padrões
        ttk.Button(pipeline_frame, text="🌊 MATRIZ VIVA (ondulações)",
                   command=self._open_matriz_viva).grid(row=1, column=0, columnspan=2,
                                                        padx=3, pady=(0, 5), sticky="ew")
        ttk.Button(pipeline_frame, text="🌀 MANDALA HIPNÓTICA",
                   command=self._open_mandala_web).grid(row=1, column=2, columnspan=2,
                                                        padx=3, pady=(0, 5), sticky="ew")

        # ── O ARQUIVO QUE IMPORTA
        ttk.Button(pipeline_frame, text="📗 ABRIR SAIDA_FINAL.xlsx  (o único que você olha)",
                   command=self._abrir_saida_final).grid(row=2, column=0, columnspan=4,
                                                         padx=3, pady=(0, 6), sticky="ew")



        #ttk.Button(technique_details_frame, text="Importar Massivo", command=self._importar_massivo).grid(row=0, column=4, sticky="ew", padx=2, pady=2)
        #ttk.Button(technique_details_frame, text="Importar Massivo", command=self._importar_massivo).grid(row=0, column=4, padx=2, pady=2, sticky="ew")


        log_frame = ttk.LabelFrame(self, text="Logs da Aplicação", padding="5")
        log_frame.grid(row=3, column=0, columnspan=2, sticky="ew", padx=10, pady=(5, 10))
        log_frame.config(height=80)
        log_frame.grid_propagate(False)

        log_frame.grid_rowconfigure(0, weight=1)
        log_frame.grid_columnconfigure(0, weight=1)

        self.log_text_widget = scrolledtext.ScrolledText(log_frame, wrap=tk.WORD, height=2, state='disabled', font=("Inter", 8))
        self.log_text_widget.grid(row=0, column=0, sticky="nsew")

        handler = TextHandler(self.log_text_widget)
        logging.getLogger().addHandler(handler)
        logging.info("Logging para a interface do usuário configurado.")



    def open_historico(self):
        if not self.historico_jogos_window or not self.historico_jogos_window.winfo_exists():
            self.withdraw()
            self.historico_jogos_window = HistoricoJogosApp(master=self)
        else:
            self.historico_jogos_window.lift()
            self.historico_jogos_window.focus_force()

    def open_estrategias(self):
        if not self.estrategias_window or not self.estrategias_window.winfo_exists():
            self.withdraw()
            self.estrategias_window = EstrategiasRastreioApp(master=self)
        else:
            self.estrategias_window.lift()
            self.estrategias_window.focus_force()

    def open_analise_ai(self):
        if not self.analise_ai_window or not self.analise_ai_window.winfo_exists():
            self.withdraw()
            self.analise_ai_window = AnaliseModularApp(master=self)
        else:
            self.analise_ai_window.lift()
            self.analise_ai_window.focus_force()


    def _ensure_excel_sheets_exist():
        """
        Garante que todas as abas necessárias existam no arquivo Excel principal.
        Cria o arquivo se não existir e adiciona abas faltantes em arquivos existentes.
        Nunca recria/apaga um arquivo existente (mesmo que esteja vazio).
        Faz backup automático antes de qualquer alteração. 
        Se ocorrer erro, restaura o backup e avisa.
        """

        sheets_to_ensure = {
            ABA_MINHAS_VISOES: COLUMNS_MINHAS_VISOES,
            ABA_ESTRATEGIAS: COLUMNS_ESTRATEGIAS,
            ABA_HISTORICO_JOGOS: COLUMNS_HISTORICO_JOGOS,
            ABA_ANALISE_AI: COLUMNS_ANALISE_AI
        }

        excel_file_path = ARQUIVO_EXCEL_PRINCIPAL

        # Caso o arquivo ainda não exista → cria novo com todas as abas
        if not os.path.exists(excel_file_path):
            logging.info(f"Criando novo arquivo Excel '{excel_file_path}' com todas as abas iniciais.")
            try:
                book = Workbook()
                # Remove a aba padrão "Sheet" criada automaticamente
                if 'Sheet' in book.sheetnames:
                    book.remove(book['Sheet'])

                # Cria cada aba necessária com os cabeçalhos definidos
                for sheet_name, cols in sheets_to_ensure.items():
                    ws = book.create_sheet(sheet_name)
                    ws.append(cols)

                book.save(excel_file_path)
                logging.info(f"Arquivo Excel principal '{excel_file_path}' criado com sucesso.")
            except Exception as e:
                logging.error(f"Erro ao criar Excel principal '{excel_file_path}': {e}")
            return

        # Se o arquivo já existe → apenas adiciona abas que estiverem faltando
        try:
            # Cria um backup antes de qualquer modificação
            backup = excel_file_path + ".ensure.bak"
            try:
                shutil.copy2(excel_file_path, backup)
                logging.info(f"Backup de segurança criado: {backup}")
            except Exception as e:
                logging.warning(f"Não foi possível criar backup antes de modificar '{excel_file_path}': {e}")

            # Carrega o workbook existente
            book = load_workbook(excel_file_path)
            existing_sheets = set(book.sheetnames)
            changed = False

            # Garante que todas as abas necessárias existam
            for sheet_name, cols in sheets_to_ensure.items():
                if sheet_name not in existing_sheets:
                    ws = book.create_sheet(sheet_name)
                    ws.append(cols)
                    changed = True
                    logging.info(f"Aba '{sheet_name}' adicionada ao arquivo Excel '{excel_file_path}'.")

            # Se adicionou alguma aba, salva novamente
            if changed:
                book.save(excel_file_path)
                logging.info(f"Excel principal '{excel_file_path}' atualizado com abas faltantes.")
            else:
                logging.info(f"Todas as abas já existem em '{excel_file_path}'. Nenhuma modificação necessária.")

        except Exception as e:
            logging.error(f"Erro ao verificar/adicionar abas no Excel '{excel_file_path}': {e}")
            # Restaura backup em caso de falha
            if os.path.exists(backup):
                try:
                    shutil.copy2(backup, excel_file_path)
                    logging.warning(f"Arquivo corrompido foi restaurado a partir do backup '{backup}'.")
                except Exception as restore_err:
                    logging.critical(f"Falha ao restaurar backup '{backup}': {restore_err}")





    def _compute_basic_metrics(self, chute_str, sorteados_str):
        # ambos no formato "1, 2, 3, 4, 5, 6"
        try:
            to_set = {"Acertos": "", "Taxa Acerto": "", "Taxa Precisao": ""}
            if not chute_str or not sorteados_str:
                return to_set
            chute = {int(x) for x in str(chute_str).replace(";", ",").split(",") if x.strip().isdigit()}
            sorteados = {int(x) for x in str(sorteados_str).replace(";", ",").split(",") if x.strip().isdigit()}
            acertos = len(chute & sorteados)
            taxa = round((acertos/6)*100, 2)
            # por enquanto considerar Precisão = Taxa (até definirmos outra métrica)
            to_set["Acertos"] = acertos
            to_set["Taxa Acerto"] = f"{taxa}%"
            to_set["Taxa Precisao"] = f"{taxa}%"
            return to_set
        except Exception:
            return {"Acertos": "", "Taxa Acerto": "", "Taxa Precisao": ""}
        



    def _executar_analise_padroes(self, payload=None, modo=0):
        """
        Executa o script de análise em background e mostra stdout/stderr no log.
        - modo=0: executa apenas para o chute atual (usa payload).
        - modo=1: executa a análise completa para todos os registros.
        """
        base_dir = os.path.dirname(__file__)
        # Tenta primeiro o v6; se não existir, cai para o padrão
        cand = [os.path.join(base_dir, "analise_padroes_excel.py")]
                
        script_path = next((p for p in cand if os.path.exists(p)), None)

        if not script_path:
            self.after(0, lambda: self.update_log("[ANALISE] Script não encontrado (analise_padroes_excel*.py)."))
            return

        # Monta comando de execução dependendo do modo
        cmd = [sys.executable, script_path]
        if modo == 0:
            # Passa data_alvo e chute como argumentos extras
            if not payload or "data_alvo" not in payload or "chute" not in payload:
                self.after(0, lambda: self.update_log("[ANALISE] Payload inválido para modo=0."))
                return
            cmd.extend(["--modo", "0", "--data_alvo", str(payload["data_alvo"]), "--chute", ",".join(map(str, payload["chute"]))])
        elif modo == 1:
            cmd.extend(["--modo", "1"])
        else:
            self.after(0, lambda: self.update_log(f"[ANALISE] Modo inválido: {modo}"))
            return

        def worker():
            try:
                env = os.environ.copy()
                env["PYTHONIOENCODING"] = "utf-8"
                env.setdefault("PYTHONUTF8", "1")
                proc = subprocess.run(
                    cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env
                )
                out = (proc.stdout or "").strip()
                err = (proc.stderr or "").strip()

                if modo == 0:
                    header = f"[ANALISE - CHUTE ATUAL data_alvo={payload['data_alvo']}]"
                else:
                    header = "[ANALISE - TODOS OS REGISTROS]"

                if out:
                    self.after(0, lambda: self.update_log(f"{header}\n[stdout]\n{out}"))
                if err:
                    self.after(0, lambda: self.update_log(f"{header}\n[stderr]\n{err}"))

            except Exception as e:
                self.after(0, lambda: self.update_log(f"[ANALISE] Erro: {e}"))

        threading.Thread(target=worker, daemon=True).start()






    def _get_size_multiplier(self):
        """
        Retorna um multiplicador de tamanho para a fonte e o botão
        com base na seleção P/M/G, com maior contraste.
        """
        mapping = {"small": 0.90, "medium": 1.25, "large": 1.60}
        return mapping.get(self.number_size_var.get(), 1.25)


    def _get_circle_gap_px(self):
        """
        Espaço extra entre 'cards' do círculo.
        No G abrimos mais para não encobrir número.
        """
        return {"small": 2, "medium": 6, "large": 12}[self.number_size_var.get()]

    def _ellipse_circumference(self, a, b):
        """Aproximação de Ramanujan para circunferência de elipse."""
        a = max(1e-6, float(a))
        b = max(1e-6, float(b))
        h = ((a - b) ** 2) / ((a + b) ** 2)
        return math.pi * (a + b) * (1 + (3*h) / (10 + math.sqrt(4 - 3*h)))

    def _text_font_that_fits(self, canvas, text, max_w, max_h, base_family="Arial", max_size=60, min_size=7):
        """Escolhe o maior tamanho de fonte que caiba dentro do card."""
        size = max_size
        font = tkfont.Font(family=base_family, size=size, weight="bold")
        while size >= min_size:
            w = font.measure(text)
            h = font.metrics("linespace")
            if w <= max_w * 0.9 and h <= max_h * 0.9:
                return (base_family, size, "bold")
            size -= 1
            font.configure(size=size)
        return (base_family, min_size, "bold")

    def _plan_rings(self, total_items, cw, ch, min_rings=3, max_rings=6, inner_ratio=0.30, outer_ratio=0.92):
        """
        Decide dinamicamente quantos anéis usar (3..6) e distribui itens por anel
        proporcionalmente à circunferência (elíptica se canvas for bem retangular).
        Retorna (ring_radii_a, ring_radii_b, items_per_ring).
        """
        cx, cy = cw/2, ch/2
        a_max = cx * outer_ratio
        b_max = cy * outer_ratio

        best = None
        num_rings_to_try = 3

        for rings in [num_rings_to_try]:
            a_inner = cx * inner_ratio
            b_inner = cy * inner_ratio

            if rings == 1:
                a_list = [a_max]
                b_list = [b_max]
            else:
                a_list = [a_inner + (a_max - a_inner) * (i / (rings - 1)) for i in range(rings)]
                b_list = [b_inner + (b_max - b_inner) * (i / (rings - 1)) for i in range(rings)]

            circ = [self._ellipse_circumference(a_list[i], b_list[i]) for i in range(rings)]
            total_circ = sum(circ)
            if total_circ <= 0:
                continue

            base = [max(1, round(total_items * (c / total_circ))) for c in circ]
            diff = total_items - sum(base)
            if diff != 0:
                order = sorted(range(rings), key=lambda i: circ[i], reverse=True)
                idx = 0
                while diff != 0 and idx < rings * 3:
                    i = order[idx % rings]
                    if diff > 0:
                        base[i] += 1; diff -= 1
                    else:
                        if base[i] > 1:
                            base[i] -= 1; diff += 1
                    idx += 1

            penalty = 0
            for i in range(rings-1):
                penalty += abs(base[i+1] - base[i])
            penalty += base[0] * 0.5

            candidate = (penalty, a_list, b_list, base)
            if best is None or candidate < best:
                best = candidate

        if best is None:
            return ([cx*0.4, cx*0.65, cx*0.9], [cy*0.4, cy*0.65, cy*0.9], [6, 18, 36])

        _, a_list, b_list, base = best
        return a_list, b_list, base

    def _cap_button_d_by_arc(self, a, b, items_in_ring, desired_d, gap_px):
        """
        Para um anel (elipse a,b), limita o diâmetro do card pelo arco disponível.
        Usa 0.72 do passo para folga (texto, gaps). Retorna d_efetivo.
        """
        if items_in_ring <= 0:
            return 0
        circ = self._ellipse_circumference(a, b)
        step = circ / items_in_ring
        return max(12, min(desired_d, step * 0.72 - gap_px))

    def _theta0_for_ring(self, m, ring_index):
        """Fase alternada por anel para intercalar (efeito 'angulado')."""
        if m <= 0:
            return 0.0
        return (math.pi / m) if (ring_index % 2 == 1) else 0.0

    def _on_canvas_resize(self, _evt):
        """
        Redesenha a matriz com o layout atual quando o canvas é redimensionado,
        com um debounce para evitar flicker.
        """
        if hasattr(self, "_resize_job") and self._resize_job:
            self.after_cancel(self._resize_job)
        self._resize_job = self.after(90, self._redraw_current_layout)

    def _redraw_current_layout(self):
        """
        Redesenha o layout da matriz atualmente selecionado, ajustando-o ao tamanho atual do canvas.
        Preserva as cores dos números já marcados.
        """
        if self.current_layout_format == "square":
            self._set_square_layout()
        elif self.current_layout_format == "rectangle":
            self._set_rectangle_layout()
        elif self.current_layout_format == "circle":
            self._set_circular_layout()
        elif self.current_layout_format == "hexagon":
            self._set_hexagonal_layout()
        elif self.current_layout_format == "pentagon":
            self._set_pentagonal_layout()
        elif self.current_layout_format == "strict_square":
            self._set_strict_square_layout()
        
        self._redraw_lines()

    def _redraw_lines(self):
        """Redesenha todas as linhas salvas no canvas, ajustando-as ao novo tamanho."""
        self.drawing_canvas.delete("line_tag")
        
        cw = self.drawing_canvas.winfo_width()
        ch = self.drawing_canvas.winfo_height()

        for line_detail in self.line_data:
            x1_rel, y1_rel, x2_rel, y2_rel = line_detail['points_rel']
            self.drawing_canvas.create_line(
                x1_rel * cw, y1_rel * ch, x2_rel * cw, y2_rel * ch,
                fill=line_detail['color'], width=2, tags="line_tag"
            )
            
    def _set_square_layout(self):
        """
        Aplica o layout quadrado padrão (6x10) aos números no canvas.
        Os botões são quadrados e próximos, com uma pequena separação visível.
        """
        self.drawing_canvas.delete("all")
        self.number_canvas_items.clear()
        self.drawing_canvas.update_idletasks()

        cw = self.drawing_canvas.winfo_width()
        ch = self.drawing_canvas.winfo_height()

        rows, cols = 6, 10
        
        cell_side = min(cw / cols, ch / rows)
        
        padding = 2
        
        font_size_base = cell_side * 0.46
        font_size_multiplier = self._get_size_multiplier()
        self.number_font_size = max(7, int(font_size_base * font_size_multiplier))
        self.number_font = ("Arial", self.number_font_size, "bold")

        grid_width = cols * cell_side
        grid_height = rows * cell_side
        start_x = (cw - grid_width) / 2
        start_y = (ch - grid_height) / 2

        number = 1
        for i in range(rows):
            for j in range(cols):
                if number > 60: break

                x1 = start_x + j * cell_side + padding
                y1 = start_y + i * cell_side + padding
                x2 = start_x + (j + 1) * cell_side - padding
                y2 = start_y + (i + 1) * cell_side - padding

                cx = (x1 + x2) / 2
                cy = (y1 + y2) / 2

                current_color = self.default_button_bg
                for item in self.selected_numbers_ordered:
                    if item['number'] == number:
                        current_color = item['color']
                        break

                text_color = _get_text_color_for_background_standalone(current_color)

                rect_id = self.drawing_canvas.create_rectangle(
                    x1, y1, x2, y2,
                    fill=current_color, outline="gray", width=1
                )
                text_id = self.drawing_canvas.create_text(
                    cx, cy, text=str(number), font=self.number_font, fill=text_color
                )
                self.number_canvas_items[number] = {'rect_id': rect_id, 'text_id': text_id}
                number += 1

        self.update_log(f"Layout da matriz ajustado para formato Quadrado (6x10, com separação visível).")
        self.current_layout_format = "square"


    def _set_rectangle_layout(self):
        """
        Aplica um layout retangular aos números no canvas.
        Os botões são retangulares (mais largos que altos) e próximos.
        """
        self.drawing_canvas.delete("all")
        self.number_canvas_items.clear()

        self.drawing_canvas.update_idletasks()
        canvas_width = self.drawing_canvas.winfo_width()
        canvas_height = self.drawing_canvas.winfo_height()

        rows, cols = 6, 10
        
        cell_width = canvas_width / cols
        cell_height = canvas_height / rows

        padding = 1

        font_size_base = min(cell_width, cell_height) * 0.4
        font_size_multiplier = self._get_size_multiplier()
        self.number_font_size = int(font_size_base * font_size_multiplier)
        if self.number_font_size < 7: self.number_font_size = 7
        self.number_font = ("Arial", self.number_font_size, "bold")

        for i in range(rows):
            for j in range(cols):
                number = i * cols + j + 1
                if number > 60:
                    break
                
                x1 = j * cell_width + padding
                y1 = i * cell_height + padding
                x2 = (j + 1) * cell_width - padding
                y2 = (i + 1) * cell_height - padding

                x_center = (x1 + x2) / 2
                y_center = (y1 + y2) / 2

                current_color = self.default_button_bg
                for item in self.selected_numbers_ordered:
                    if item['number'] == number:
                        current_color = item['color']
                        break

                text_color = _get_text_color_for_background_standalone(current_color)

                rect_id = self.drawing_canvas.create_rectangle(
                    x1, y1, x2, y2,
                    fill=current_color, outline="gray", width=1
                )
                text_id = self.drawing_canvas.create_text(
                    x_center, y_center,
                    text=str(number), font=self.number_font, fill=text_color
                )
                self.number_canvas_items[number] = {'rect_id': rect_id, 'text_id': text_id}
        
        self.update_log(f"Layout da matriz ajustado para formato Retângulo ({rows}x{cols}).")
        self.current_layout_format = "rectangle"

    def _set_circular_layout(self):
        """
        Layout circular/elíptico ADAPTATIVO ou REMODELADO com tamanhos reconfigurados:
        - Tamanho 'P' => layout remodelado com 3 anéis fixos
        - Tamanhos 'M' e 'G' => layout adaptativo com anéis dinâmicos
        """
        self.drawing_canvas.delete("all")
        self.number_canvas_items.clear()
        self.drawing_canvas.update_idletasks()

        cw = self.drawing_canvas.winfo_width()
        ch = self.drawing_canvas.winfo_height()
        cx, cy = cw / 2, ch / 2

        font_mult = self._get_size_multiplier()
        size_label = self.number_size_var.get()

        if size_label == "small":
            self.update_log("Aplicando layout circular remodelado para tamanho 'P'.")

            min_dim = min(cx, cy)
            ring_radii = [min_dim * 0.35, min_dim * 0.65, min_dim * 0.95]
            items_per_ring = [15, 20, 25]

            for r_val in ring_radii:
                self.drawing_canvas.create_oval(
                    cx - r_val, cy - r_val, cx + r_val, cy + r_val,
                    outline="black", width=2, tags="circle_ring"
                )

            n = 1
            for r_idx, (radius, m) in enumerate(zip(ring_radii, items_per_ring)):
                if m <= 0: continue

                circ_arc_length = (2 * math.pi * radius) / m
                button_d = min(circ_arc_length * 0.8, min_dim * 0.12 * font_mult)

                font_for_number = self._text_font_that_fits(
                    self.drawing_canvas, "60", max_w=button_d, max_h=button_d,
                    base_family="Arial", max_size=int(button_d * 0.5), min_size=8
                )

                theta0 = (math.pi / m) if (r_idx % 2 == 1) else 0.0

                for i in range(m):
                    if n > 60: break
                    ang = theta0 + (i / m) * 2 * math.pi

                    x = cx + radius * math.cos(ang)
                    y = cy + radius * math.sin(ang)

                    current_color = self.default_button_bg
                    for item in self.selected_numbers_ordered:
                        if item['number'] == n:
                            current_color = item['color']
                            break

                    text_color = _get_text_color_for_background_standalone(current_color)

                    rect_id = self.drawing_canvas.create_rectangle(
                        x - button_d/2, y - button_d/2, x + button_d/2, y + button_d/2,
                        fill=current_color, outline=""
                    )
                    text_id = self.drawing_canvas.create_text(
                        x, y, text=str(n), font=font_for_number, fill=text_color
                    )
                    self.number_canvas_items[n] = {'rect_id': rect_id, 'text_id': text_id}
                    n += 1

            self.current_layout_format = "circle"
            self.update_log("Layout Circular para 'P' aplicado com 3 anéis visíveis.")

        else:
            label_log = {"medium": "M", "large": "G"}.get(size_label, "M/G")
            self.update_log(f"Aplicando layout circular adaptativo para tamanho '{label_log}'.")

            base_font_from_canvas = max(8, int(min(cx, cy) * 0.11 * font_mult))
            bias = {"small": 0.95, "medium": 1.05, "large": 1.20}.get(size_label, 1.05)
            desired_button_d = base_font_from_canvas * 2.6 * bias
            gap_px = {"small": 2, "medium": 6, "large": 12}.get(size_label, 6)

            a_list, b_list, items_per_ring = self._plan_rings(
                total_items=60, cw=cw, ch=ch,
                min_rings=3, max_rings=3,
                inner_ratio=0.30, outer_ratio=0.92
            )

            n = 1
            for r_idx, (a, b, m) in enumerate(zip(a_list, b_list, items_per_ring)):
                if m <= 0:
                    continue

                d_eff = self._cap_button_d_by_arc(a, b, m, desired_button_d, gap_px)
                font_for_number = self._text_font_that_fits(
                    self.drawing_canvas, "60",
                    max_w=d_eff, max_h=d_eff,
                    base_family="Arial", max_size=base_font_from_canvas, min_size=8
                )

                theta0 = self._theta0_for_ring(m, r_idx)

                for i in range(m):
                    if n > 60: break
                    ang = theta0 + (i / m) * 2 * math.pi

                    x = cx + a * math.cos(ang)
                    y = cy + b * math.sin(ang)

                    current_color = self.default_button_bg
                    for item in self.selected_numbers_ordered:
                        if item['number'] == n:
                            current_color = item['color']
                            break

                    text_color = _get_text_color_for_background_standalone(current_color)

                    rect_id = self.drawing_canvas.create_rectangle(
                        x - d_eff/2, y - d_eff/2, x + d_eff/2, y + d_eff/2,
                        fill=current_color, outline=""
                    )
                    text_id = self.drawing_canvas.create_text(
                        x, y, text=str(n), font=font_for_number, fill=text_color
                    )
                    self.number_canvas_items[n] = {'rect_id': rect_id, 'text_id': text_id}
                    n += 1

            self.current_layout_format = "circle"
            self.update_log(f"Layout Circular/Elíptico adaptativo aplicado para '{label_log}' (anéis dinâmicos).")



    def _set_hexagonal_layout(self):
        """
        Layout hexagonal "clássico": linhas 5,6,7,8,9,8,7,6,5 (lado s=5),
        centralizadas, com passo vertical ~sqrt(3)/2 para dar aparência de colmeia.
        """
        self.drawing_canvas.delete("all")
        self.number_canvas_items.clear()
        self.drawing_canvas.update_idletasks()

        canvas_width = self.drawing_canvas.winfo_width()
        canvas_height = self.drawing_canvas.winfo_height()

        base_ref = min(canvas_width, canvas_height) / 18
        font_size_base = base_ref * 0.9
        font_size_multiplier = self._get_size_multiplier()
        self.number_font_size = max(8, int(font_size_base * font_size_multiplier))
        self.number_font = ("Arial", self.number_font_size, "bold")

        cell = self.number_font_size * 2.4
        h_step = cell
        v_step = cell * 0.866

        row_counts = [5, 6, 7, 8, 9, 8, 7, 6, 5]

        total_height = v_step * (len(row_counts) - 1) + cell
        y0 = (canvas_height - total_height) / 2

        current_num = 1
        for r, count in enumerate(row_counts):
            row_width_px = count * h_step
            x_start = (canvas_width - row_width_px) / 2 + h_step/2
            y_center = y0 + r * v_step + cell/2

            for c in range(count):
                if current_num > 60:
                    break

                x_center = x_start + c * h_step

                current_color = self.default_button_bg
                for item in self.selected_numbers_ordered:
                    if item['number'] == current_num:
                        current_color = item['color']
                        break

                text_color = _get_text_color_for_background_standalone(current_color)

                half = cell / 2 * 0.92
                rect_id = self.drawing_canvas.create_rectangle(
                    x_center - half, y_center - half,
                    x_center + half, y_center + half,
                    fill=current_color, outline=""
                )
                text_id = self.drawing_canvas.create_text(
                    x_center, y_center,
                    text=str(current_num), font=self.number_font, fill=text_color
                )
                self.number_canvas_items[current_num] = {'rect_id': rect_id, 'text_id': text_id}
                current_num += 1

        self.update_log("Layout da matriz ajustado para formato Hexagonal (lado 5).")
        self.current_layout_format = "hexagon"

    def _set_pentagonal_layout(self):
        """
        Simula um layout pentagonal distribuindo blocos de linhas com largura decrescente.
        """
        self.drawing_canvas.delete("all")
        self.number_canvas_items.clear()

        self.drawing_canvas.update_idletasks()
        canvas_width = self.drawing_canvas.winfo_width()
        canvas_height = self.drawing_canvas.winfo_height()

        total_numbers = 60
        widths = [6, 8, 10, 12, 14, 10]
        max_width_cells = max(widths)
        
        cell_size_base = min(canvas_width / (max_width_cells + 2), canvas_height / (len(widths) + 2))
        
        font_size_base = cell_size_base * 0.4
        font_size_multiplier = self._get_size_multiplier()
        self.number_font_size = int(font_size_base * font_size_multiplier)
        if self.number_font_size < 7: self.number_font_size = 7
        self.number_font = ("Arial", self.number_font_size, "bold")

        self.number_size_px = self.number_font_size * 2.5

        current_num = 1
        y_offset = self.number_size_px
        
        for r, num_in_row in enumerate(widths):
            if current_num > 60: break
            
            row_width_px = num_in_row * self.number_size_px
            start_x = (canvas_width - row_width_px) / 2
            
            for c in range(num_in_row):
                if current_num > 60: break
                
                x = start_x + c * self.number_size_px + self.number_size_px / 2
                y = y_offset + self.number_size_px / 2
                
                current_color = self.default_button_bg
                for item in self.selected_numbers_ordered:
                    if item['number'] == current_num:
                        current_color = item['color']
                        break

                text_color = _get_text_color_for_background_standalone(current_color)

                rect_id = self.drawing_canvas.create_rectangle(
                    x - self.number_size_px / 2,
                    y - self.number_size_px / 2,
                    x + self.number_size_px / 2,
                    y + self.number_size_px / 2,
                    fill=current_color, outline="gray", width=1
                )
                text_id = self.drawing_canvas.create_text(
                    x, y,
                    text=str(current_num), font=self.number_font, fill=text_color
                )
                self.number_canvas_items[current_num] = {'rect_id': rect_id, 'text_id': text_id}
                current_num += 1
            y_offset += self.number_size_px

        self.update_log("Layout da matriz ajustado para formato Pentagonal.")
        self.current_layout_format = "pentagon"



    # def _trigger_analysis(self, payload=None, modo=0):
    #     """
    #     Dispara a análise em background.
    #     modo=0 -> analisar apenas o chute atual (payload necessário)
    #     modo=1 -> analisar todos os registros (ignora payload)
    #     """
    #     if modo == 0 and not payload:
    #         logging.warning("Modo=0 exige payload válido, abortando análise.")
    #         return
    #     try:
    #         import threading
    #         self.after(0, lambda: threading.Thread(
    #             target=lambda: self._executar_analise_padroes(payload=payload, modo=modo),
    #             daemon=True
    #         ).start())
    #     except Exception as e:
    #         import logging
    #         logging.error(f"Erro ao iniciar análise: {e}")
    def _trigger_analysis(self, payload=None, modo=0):
        """Dispara a análise em background após o fluxo do botão."""
        try:
            import threading
            self.after(0, lambda: threading.Thread(
                target=lambda: self._executar_analise_padroes(payload=payload, modo=modo),
                daemon=True
            ).start())
        except Exception as e:
            import logging
            logging.error(f"Erro ao iniciar análise: {e}")




    def _toggle_matrix_maximize(self):
        if not hasattr(self, "is_matrix_maximized"):
            self.is_matrix_maximized = False

        if not self.is_matrix_maximized:
            # Oculta laterais
            self.left_frame.grid_remove()
            self.right_frame.grid_remove()
            self.grid_columnconfigure(0, weight=0)
            self.grid_columnconfigure(1, weight=1)
            self.grid_columnconfigure(2, weight=0)
            self.is_matrix_maximized = True
            self.update_log("Matriz maximizada.")
        else:
            # Restaura layout original
            self.left_frame.grid()
            self.right_frame.grid()
            self.grid_columnconfigure(0, weight=1)
            self.grid_columnconfigure(1, weight=3)
            self.grid_columnconfigure(2, weight=1)
            self.is_matrix_maximized = False
            self.update_log("Matriz restaurada.")




    def _set_strict_square_layout(self):
        """
        Desenha um grid estritamente quadrado (k x k), centralizado no canvas,
        sem padding e sem outline, preenchendo as 60 primeiras células.
        """
        self.current_layout_format = "strict_square"

        self.drawing_canvas.delete("all")
        self.number_canvas_items.clear()

        width = int(self.drawing_canvas.winfo_width())
        height = int(self.drawing_canvas.winfo_height())

        side = min(width, height)

        k = 8
        cell = max(1, side // k)

        grid_w = cell * k
        grid_h = cell * k
        x0 = (width - grid_w) // 2
        y0 = (height - grid_h) // 2

        font_mult = self._get_size_multiplier()
        self.number_font_size = max(8, int(cell * 0.45 * font_mult))
        self.number_font = ("Arial", self.number_font_size, "bold")

        number = 1
        for i in range(k):
            for j in range(k):
                if number > 60:
                    break

                x1 = x0 + j * cell
                y1 = y0 + i * cell
                x2 = x1 + cell
                y2 = y1 + cell
                x_center = (x1 + x2) // 2
                y_center = (y1 + y2) // 2

                current_color = self.default_button_bg
                for item in self.selected_numbers_ordered:
                    if item['number'] == number:
                        current_color = item['color']
                        break

                text_color = _get_text_color_for_background_standalone(current_color)

                rect_id = self.drawing_canvas.create_rectangle(
                    x1, y1, x2, y2,
                    fill=current_color,
                    outline="gray", width=1
                )
                text_id = self.drawing_canvas.create_text(
                    x_center, y_center,
                    text=str(number),
                    font=self.number_font,
                    fill=text_color
                )

                self.number_canvas_items[number] = {'rect_id': rect_id, 'text_id': text_id}
                number += 1

        self._redraw_lines()
        self.update_log("Layout da matriz ajustado para formato Quadrado Fixo.")

    def _change_matrix_format(self, format_type):
        """
        Altera o formato visual da matriz de números.
        """
        logging.info(f"Tentando alterar formato da matriz para: {format_type}.")
        message_suffix = ""

        if format_type == "square":
            self._set_square_layout()
            message_suffix = " (Padrão 6x10)"
        elif format_type == "rectangle":
            self._set_rectangle_layout()
            message_suffix = " (Retangular)"
        elif format_type == "circle":
            self._set_circular_layout()
            message_suffix = ". Formato Circular (simulado)."
        elif format_type == "hexagon":
            self._set_hexagonal_layout()
            message_suffix = ". Formato Hexagonal (simulado)."
        elif format_type == "pentagon":
            self._set_pentagonal_layout()
            message_suffix = ". Formato Pentagonal (simulado)."
        elif format_type == "strict_square":
            self._set_strict_square_layout()
            message_suffix = ". Formato Quadrado Fixo (8x8, sem espaçamento)."
        
        self._redraw_lines()

        self.update_log(f"Formato da matriz alterado para: {format_type}{message_suffix}.")
        logging.info(f"Matriz reconfigurada para o formato '{format_type}'.")

    def _toggle_line_mode(self):
        """
        Alterna o modo de desenho de linha.
        Quando ativo, permite desenhar linhas no canvas.
        """
        self.line_mode = not self.line_mode
        if self.line_mode:
            self.line_color_button.config(relief="sunken", text="L\nI\nN\nH\nA\n (ATIVO)")
            self.drawing_canvas.config(cursor="crosshair")
            self.drawing_canvas.bind("<Button-1>", self._start_line_drawing)
            self.drawing_canvas.bind("<B1-Motion>", self._draw_line_motion)
            self.drawing_canvas.bind("<ButtonRelease-1>", self._end_line_drawing)
            self.update_log("Modo de desenho de linha ativado.")
            messagebox.showinfo("Modo Linha", "Modo de desenho de linha ATIVADO. Clique e arraste na matriz para desenhar linhas.")
        else:
            self.line_color_button.config(relief="raised", text="L\nI\nM\nH\nA")
            self.drawing_canvas.config(cursor="")
            self.drawing_canvas.unbind("<Button-1>")
            self.drawing_canvas.unbind("<B1-Motion>")
            self.drawing_canvas.unbind("<ButtonRelease-1>")
            self.drawing_canvas.bind("<Button-1>", self._on_canvas_click)
            self.update_log("Modo de desenho de linha desativado.")
            messagebox.showinfo("Modo Linha", "Modo de desenho de linha DESATIVADO.")

    def _start_line_drawing(self, event):
        """Inicia o desenho de uma linha no canvas."""
        self.line_start_x = event.x
        self.line_start_y = event.y
        self.current_drawing_line_id = self.drawing_canvas.create_line(
            self.line_start_x, self.line_start_y, self.line_start_x, self.line_start_y,
            fill=self.current_line_color, width=2, tags="line_tag"
        )

    def _draw_line_motion(self, event):
        """Atualiza a linha enquanto o mouse é arrastado."""
        if self.current_drawing_line_id:
            self.drawing_canvas.coords(
                self.current_drawing_line_id,
                self.line_start_x, self.line_start_y, event.x, event.y
            )

    def _end_line_drawing(self, event):
        """Finaliza o desenho da linha e a armazena com coordenadas relativas."""
        if self.current_drawing_line_id:
            final_coords = self.drawing_canvas.coords(self.current_drawing_line_id)
            
            cw = self.drawing_canvas.winfo_width()
            ch = self.drawing_canvas.winfo_height()
            
            points_rel = [coord / cw if i % 2 == 0 else coord / ch for i, coord in enumerate(final_coords)]

            self.line_data.append({
                'points_rel': points_rel,
                'color': self.current_line_color,
            })
            self.current_drawing_line_id = None
            self.line_start_x = None
            self.line_start_y = None
            self.update_log(f"Linha desenhada e salva (coordenadas relativas): {points_rel}, Cor: {self.current_line_color}")

    def _on_canvas_click(self, event):
        """
        Manipula o clique no canvas para detectar qual número foi clicado.
        Esta função é chamada APENAS quando o modo de linha está desativado.
        """
        item_id = self.drawing_canvas.find_closest(event.x, event.y)[0]
        
        if "line_tag" in self.drawing_canvas.gettags(item_id):
            logging.info("Clique ignorado: item clicado é uma linha.")
            return

        for number, items in self.number_canvas_items.items():
            if item_id == items['rect_id'] or item_id == items['text_id']:
                self._on_number_click(number)
                return

    def _on_number_click(self, number):
        """
        Manipula o clique em um número da matriz (no canvas).
        Marca/desmarca o número, atualiza a lista de números selecionados
        e registra o tempo de clique.
        """
        current_time = time.time()
        time_elapsed = 0
        if self.last_click_time is not None:
            time_elapsed = current_time - self.last_click_time
        self.last_click_time = current_time

        found_index = -1
        for i, item in enumerate(self.selected_numbers_ordered):
            if item['number'] == number:
                found_index = i
                break

        if found_index != -1:
            # Número já selecionado, então desmarca
            removed_item_data = self.selected_numbers_ordered.pop(found_index)
            self.click_sequence_details.append({
                'action': 'desmarcar',
                'number': number,
                'color_before': removed_item_data['color'],
                'time_since_last_click': time_elapsed
            })
            self.update_log(f"Número {number} desmarcado. Tempo desde o último clique: {time_elapsed:.2f}s.")
        else:
            # Número não selecionado, então marca
            self.selected_numbers_ordered.append({'number': number, 'color': self.current_marking_color, 'time_elapsed': time_elapsed})
            self.click_sequence_details.append({
                'action': 'marcar',
                'number': number,
                'color_used': self.current_marking_color,
                'time_since_last_click': time_elapsed
            })
            self.update_log(f"Número {number} marcado com cor {self.current_marking_color}. Tempo desde o último clique: {time_elapsed:.2f}s.")

        self._update_number_display_on_canvas(number) # Atualiza a exibição do número
        self._update_selected_numbers_display()

    def _update_selected_numbers_display(self):
        """Atualiza o campo de texto 'Números selecionados' com os números marcados.
        Permite colar/editar números e aplica-los automaticamente (Enter / FocusOut / paste)."""
        if not self.selected_numbers_entry:
            logging.warning("selected_numbers_entry não está inicializado. Não foi possível atualizar o display.")
            return

        # Preenche o campo com os números atualmente selecionados (formato normalizado)
        display_numbers = [str(item['number']) for item in self.selected_numbers_ordered]
        normalized_text = ", ".join(display_numbers)
        self.selected_numbers_entry.config(state='normal')
        self.selected_numbers_entry.delete(0, tk.END)
        self.selected_numbers_entry.insert(0, normalized_text)

        # NOVO: Executar análise de padrões automaticamente após salvar chute
        # try:
        #     self._executar_analise_padroes()
        # except Exception as e:
        #     logging.error("Erro ao executar análise de padrões: %s", e)
        # messagebox.showwarning("Aviso"," Executado arquivo de analises extra! apos executar _update_selected_numbers_display")

        # Função que converte o texto do entry em lista de inteiros válidos (1..60), sem repetição
        def _parse_entry_text_to_numbers():
            s = self.selected_numbers_entry.get().strip()
            if not s:
                return []
            parts = re.split(r'[,\s;]+', s)
            nums = []
            for p in parts:
                if not p:
                    continue
                try:
                    n = int(p)
                except Exception:
                    continue
                if 1 <= n <= 60 and n not in nums:
                    nums.append(n)
            return nums

        # Aplica os números do entry na matriz (atualiza selected_numbers_ordered, canvas e log)
        def _apply_entry_numbers():
            try:
                prev_numbers = [item['number'] for item in self.selected_numbers_ordered]
                new_numbers = _parse_entry_text_to_numbers()

                # Normaliza o texto do entry (formato com vírgulas)
                self.selected_numbers_entry.delete(0, tk.END)
                self.selected_numbers_entry.insert(0, ", ".join(map(str, new_numbers)))

                if new_numbers == prev_numbers:
                    return  # nada a mudar

                prev_set = set(prev_numbers)
                new_set = set(new_numbers)

                # Registra ações de marcar/desmarcar (mantém histórico)
                for n in (prev_set - new_set):
                    self.click_sequence_details.append({
                        'action': 'desmarcar',
                        'number': n,
                        'color_before': '', 
                        'time_since_last_click': 0
                    })
                for n in (new_set - prev_set):
                    self.click_sequence_details.append({
                        'action': 'marcar',
                        'number': n,
                        'color_used': self.current_marking_color,
                        'time_since_last_click': 0
                    })

                # Atualiza lista interna preservando a ordem do texto colado/ digitado
                self.selected_numbers_ordered = [
                    {'number': n, 'color': self.current_marking_color, 'time_elapsed': 0}
                    for n in new_numbers
                ]

                # Atualiza visual de todos os números no canvas (1..60)
                for num in range(1, 61):
                    try:
                        self._update_number_display_on_canvas(num)
                    except Exception:
                        pass

                self.update_log(f"Números aplicados manualmente: {', '.join(map(str, new_numbers))}")
            except Exception as e:
                logging.exception(f"Erro ao aplicar números do campo manual: {e}")

        # Handler que agenda a aplicação (usado para capturar paste corretamente)
        def _on_entry_event(event=None):
            # espera um pouco para que o paste/edição do sistema conclua, depois aplica
            try:
                self.after(60, _apply_entry_numbers)
            except Exception:
                _apply_entry_numbers()

        # Bind dos eventos — garante que seja feito apenas uma vez
        if not getattr(self, "_sel_nums_entry_listeners_bound", False):
            self.selected_numbers_entry.bind("<Return>", _on_entry_event)
            self.selected_numbers_entry.bind("<FocusOut>", _on_entry_event)
            # tenta cobrir colagem via Ctrl/Command+V (o after garante que o conteúdo já tenha sido inserido)
            self.selected_numbers_entry.bind("<Control-v>", _on_entry_event)
            self.selected_numbers_entry.bind("<Command-v>", _on_entry_event)
            self._sel_nums_entry_listeners_bound = True


    def _update_number_display_on_canvas(self, number):
        """
        Atualiza a cor de um número específico no canvas.
        Pega a cor da lista `selected_numbers_ordered`.
        """
        items = self.number_canvas_items.get(number)
        if items:
            rect_id = items['rect_id']
            text_id = items['text_id']
            
            target_color = self.default_button_bg
            for item in self.selected_numbers_ordered:
                if item['number'] == number:
                    target_color = item['color']
                    break
            
            text_color = _get_text_color_for_background_standalone(target_color)

            self.drawing_canvas.itemconfig(rect_id, fill=target_color)
            self.drawing_canvas.itemconfig(text_id, fill=text_color)
            self.drawing_canvas.tag_raise(text_id)

    def _choose_marking_color(self):
        """Abre o seletor de cores e atualiza a cor de marcação."""
        color_code = colorchooser.askcolor(title="Escolha a cor de marcação", initialcolor=self.current_marking_color)[1]
        if color_code:
            self.current_marking_color = color_code
            self.marking_color_button.config(bg=self.current_marking_color)
            self.update_log(f"Cor de marcação alterada para: {self.current_marking_color}")

    def _choose_line_color(self):
        """Abre o seletor de cores e atualiza a cor da linha."""
        color_code = colorchooser.askcolor(title="Escolha a cor da linha", initialcolor=self.current_line_color)[1]
        if color_code:
            self.current_line_color = color_code
            self.line_color_button.config(bg=self.current_line_color)
            for line in self.line_data:
                line['color'] = self.current_line_color
            self._redraw_lines() # Redesenha as linhas com a nova cor
            self.update_log(f"Cor da linha alterada para: {self.current_line_color}")

    def _choose_bg_color(self):
        """Abre o seletor de cores e atualiza a cor de fundo da matriz."""
        color_code = colorchooser.askcolor(title="Escolha a cor de fundo da matriz", initialcolor=self.current_bg_color)[1]
        if color_code:
            self.current_bg_color = color_code
            self.bg_color_button.config(bg=self.current_bg_color)
            
            self.default_button_bg = self.current_bg_color
            self.drawing_canvas.config(bg=self.current_bg_color)
            
            self._redraw_current_layout()
            
            self.update_log(f"Cor de fundo da matriz alterada para: {self.current_bg_color}")

    def _clear_markings(self):
        """Remove todas as marcações da matriz de números e as linhas desenhadas."""
        self.selected_numbers_ordered.clear()
        self.click_sequence_details.clear()
        self.last_click_time = None

        self.drawing_canvas.delete("line_tag")
        self.line_data.clear()
        
        self._redraw_current_layout()

        # self._update_selected_numbers_display()
        # self.update_log("Todas as marcações da matriz e linhas foram limpas.")
        # messagebox.showinfo("Limpar Marcações", "Todas as marcações e linhas foram removidas da matriz.")
                
        # evita que a atualização do Entry dispare o trace recursivamente
        prev = getattr(self, "_suppress_verification", False)
        self._suppress_verification = True
        try:
            self._update_selected_numbers_display()
        finally:
            self._suppress_verification = prev

        self.update_log("Todas as marcações da matriz e linhas foram limpas.")
        messagebox.showinfo("Limpar Marcações", "Todas as marcações e linhas foram removidas da matriz.")


    def _change_number_size(self, size_type):
        """
        Altera o tamanho da fonte dos números na matriz.
        """
        self.number_size_var.set(size_type)
        self._redraw_current_layout()
        self.update_log(f"Tamanho dos números alterado para: {size_type} (fonte: {self.number_font_size}).")

    def _reproduce_games(self, num_games_to_reproduce=10):
        """
        Inicia a animação de reprodução dos últimos X jogos.
        Usa self.after para não bloquear a UI.
        """
        if hasattr(self, '_animation_job_id') and self._animation_job_id is not None:
            messagebox.showwarning("Animação em Andamento", "A reprodução de jogos já está em andamento.")
            return

        self.stop_animation_flag.clear()
        
        self.games_to_animate = self._generate_sample_historical_games(num_games_to_reproduce)
        self.current_game_index = 0
        self.current_number_index = 0
        self.current_marked_for_animation = []
        self._animation_job_id = None

        self.update_log(f"Iniciando reprodução dos últimos {num_games_to_reproduce} jogos.")
        self._start_single_game_animation()


    def _start_single_game_animation(self):
        """Inicia a animação para um único jogo."""
        if self.stop_animation_flag.is_set():
            self.update_log("Animação interrompida.")
            self.stop_animation_flag.clear()
            self._animation_job_id = None
            return
        
        if self.current_game_index >= len(self.games_to_animate):
            self.update_log("Reprodução de jogos concluída.")
            self.stop_animation_flag.clear()
            self._animation_job_id = None
            self._redraw_current_layout()
            return

        game = self.games_to_animate[self.current_game_index]
        self.update_log(f"Reproduzindo Concurso {game['concurso']}: {game['numbers']}")
        self.current_number_index = 0
        self.current_marked_for_animation = []
        self._highlight_next_number_in_game()

    def _highlight_next_number_in_game(self):
        """Destaca o próximo número no jogo atual."""
        if self.stop_animation_flag.is_set():
            self.update_log("Animação interrompida.")
            self.stop_animation_flag.clear()
            self._animation_job_id = None
            return

        game = self.games_to_animate[self.current_game_index]
        
        if self.current_number_index < len(game['numbers']):
            num = game['numbers'][self.current_number_index]
            items = self.number_canvas_items.get(num)
            if items:
                rect_id = items['rect_id']
                current_color = self.drawing_canvas.itemcget(rect_id, "fill")
                self.drawing_canvas.itemconfig(rect_id, fill="yellow")
                self.current_marked_for_animation.append({'number': num, 'original_color': current_color})
            
            self.current_number_index += 1
            self._animation_job_id = self.after(int(self.reproduction_speed * 1000), self._highlight_next_number_in_game)
        else:
            self._animation_job_id = self.after(int(self.reproduction_speed * 3000), self._unhighlight_numbers_in_game)

    def _unhighlight_numbers_in_game(self):
        """Desmarca os números do jogo atual e avança para o próximo jogo."""
        if self.stop_animation_flag.is_set():
            self.update_log("Animação interrompida.")
            self.stop_animation_flag.clear()
            self._animation_job_id = None
            return

        for item in self.current_marked_for_animation:
            num = item['number']
            items = self.number_canvas_items.get(num)
            if items:
                rect_id = items['rect_id']
                # Verifica se o número está na lista selected_numbers_ordered
                is_selected_by_user = False
                for user_selected_item in self.selected_numbers_ordered:
                    if user_selected_item['number'] == num:
                        self.drawing_canvas.itemconfig(rect_id, fill=user_selected_item['color'])
                        is_selected_by_user = True
                        break
                if not is_selected_by_user:
                    self.drawing_canvas.itemconfig(rect_id, fill=self.default_button_bg)
        
        self.current_game_index += 1
        self._animation_job_id = self.after(int(self.reproduction_speed * 1000), self._start_single_game_animation)

    def _generate_sample_historical_games(self, num_games):
        """Gera dados de jogos históricos de exemplo para demonstração."""
        self.update_log(f"Gerando {num_games} jogos históricos de exemplo...")
        sample_games = []
        start_concurso = 2000
        for i in range(num_games):
            numbers = sorted(random.sample(range(1, 61), 6))
            sample_games.append({'concurso': start_concurso + i, 'numbers': numbers})
        self.update_log("Jogos históricos de exemplo gerados.")
        return sample_games

    def _update_reproduction_speed(self, value):
        """Atualiza a velocidade da reprodução com base no slider."""
        self.reproduction_speed = float(value)
        self.update_log(f"Velocidade de reprodução ajustada para: {self.reproduction_speed:.1f}s")

    def _colname_for(self, tech_name: str) -> str:
        """Normaliza o nome da técnica para uso como nome de coluna no Excel."""
        safe = re.sub(r'[^A-Za-z0-9_]+', '_', tech_name).strip('_')
        return f'Tecnica_{safe}' if safe else 'Tecnica_sem_nome'
    


    def _save_sheet(self, path, sheet_name, df):
        """
        Salva/atualiza uma única aba de forma atômica, com lock cross-process.
        Faz backup antes de salvar e sanitiza os dados para evitar corrupção de XML.
        Se ocorrer falha, restaura backup automaticamente.
        """
        lock_fd = None
        backup = None
        try:
            # Adquire lock para evitar escrita concorrente
            lock_fd = _acquire_excel_lock(timeout=60)
            _wait_file_stable(path, checks=3, interval=0.5, timeout=30)

            # Cria backup de segurança
            if os.path.exists(path) and os.path.getsize(path) > 0:
                backup = f"{path}.save.bak"
                try:
                    shutil.copy2(path, backup)
                    logging.info(f"Backup criado: {backup}")
                except Exception as e:
                    logging.warning(f"Não foi possível criar backup antes de salvar '{path}': {e}")

            # Ler todas as abas existentes (com retries)
            existing = {}
            if os.path.exists(path) and os.path.getsize(path) > 0:
                for attempt in range(8):
                    try:
                        with pd.ExcelFile(path, engine="openpyxl") as xf:
                            for nm in xf.sheet_names:
                                existing[nm] = xf.parse(nm)
                        break
                    except (BadZipFile, EOFError, PermissionError) as e:
                        if attempt == 7:
                            logging.error(f"Falha ao abrir Excel '{path}' após várias tentativas: {e}")
                            # Se não conseguiu abrir → aborta (não recria arquivo em branco)
                            raise
                        time.sleep(0.6)

            # Sanitiza o DataFrame alvo antes de salvar
            df_clean = df.copy()
            try:
                for col in df_clean.columns:
                    df_clean[col] = (
                        df_clean[col]
                        .astype(str)
                        .str.replace(r"[^\x09\x0A\x0D\x20-\uD7FF\uE000-\uFFFD]", "", regex=True)
                    )
            except Exception as e:
                logging.warning(f"Falha ao sanitizar dados da aba '{sheet_name}': {e}")

            # Substitui/insere a aba alvo
            existing[sheet_name] = df_clean

            # Grava tudo num .tmp e troca (atômico)
            tmp = f"{path}.tmp"
            try:
                with pd.ExcelWriter(tmp, engine="openpyxl", mode="w") as writer:
                    for nm, sdf in existing.items():
                        sdf.to_excel(writer, sheet_name=nm, index=False)
                os.replace(tmp, path)
                logging.info(f"Aba '{sheet_name}' atualizada/salva em '{path}'.")
            except Exception as e:
                logging.error(f"Erro ao salvar aba '{sheet_name}' em '{path}': {e}")
                # restaura backup em caso de falha
                if backup and os.path.exists(backup):
                    shutil.copy2(backup, path)
                    logging.warning(f"Arquivo Excel restaurado a partir do backup '{backup}'.")
                raise

        finally:
            if lock_fd is not None:
                _release_excel_lock(lock_fd)

       

    def _save_selected_numbers(self, excel_path, new_row: dict):
        """
        Salva/atualiza uma linha em 'MinhasVisoes' com os números selecionados e detalhes
        da técnica. Após inserir a linha, preenche 'Concurso' e 'Numeros Sorteados'
        cruzando 'Data Alvo' com a aba 'HistoricoJogos'.

        Retorna o índice da linha inserida (1-based, como no Excel) ou None em caso de falha.
        """
        import re
        import os
        import shutil
        import datetime
        import logging
        from pathlib import Path
        from tempfile import NamedTemporaryFile

        # helpers locais
        def _sanitize_for_excel(val):
            """Remove caracteres de controle inválidos e normaliza valores para Excel."""
            try:
                if val is None:
                    return ""
                if isinstance(val, (int, float)):
                    return val
                s = str(val)
                # remove caracteres de controle inválidos no XML (Excel)
                s = re.sub(r'[\x00-\x08\x0B-\x0C\x0E-\x1F]', '', s)
                return s.strip()
            except Exception:
                return str(val)

        def _normalize_date(val):
            """
            Converte várias formas de data para 'YYYY-MM-DD' (string) ou retorna None.
            Aceita pandas.Timestamp, datetime, strings com ruído, formatos dd/mm/yyyy, yyyy-mm-dd, etc.
            """
            if val is None:
                return None
            try:
                # pandas Timestamp?
                import pandas as _pd
                if isinstance(val, (_pd.Timestamp, )):
                    return val.strftime("%Y-%m-%d")
            except Exception:
                pass
            try:
                if isinstance(val, (datetime.datetime, datetime.date)):
                    return val.strftime("%Y-%m-%d")
            except Exception:
                pass
            s = str(val).strip()
            if not s:
                return None
            # remove caracteres estranhos (mantém números, / e -)
            s_clean = re.sub(r'[^0-9/\-]', '', s)
            # tenta vários formatos
            for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%Y/%m/%d"):
                try:
                    return datetime.datetime.strptime(s_clean, fmt).strftime("%Y-%m-%d")
                except Exception:
                    continue
            # Tenta inferência com pandas (mais tolerante)
            try:
                import pandas as _pd
                ts = _pd.to_datetime(s, dayfirst=True, errors='coerce')
                if not _pd.isna(ts):
                    return ts.strftime("%Y-%m-%d")
            except Exception:
                pass
            # fallback: se restou algo, devolve a string limpa (caso especial)
            return s_clean if s_clean else None

        # garante caminho .xlsx
        try:
            path = Path(excel_path)
        except Exception:
            path = Path(str(excel_path))
        if path.suffix.lower() != ".xlsx":
            path = path.with_suffix(".xlsx")

        # lista de cabeçalho esperada (mantive seu layout)
        headers = [
            "Data Alvo", "Concurso", "Numeros Sorteados", "Meu Chute", "Meus Numeros",
            "Chute AI", "Taxa Acerto", "Taxa Precisao", "Acertos", "Probabilidade",
            "PI", "Distancia", "Nome Tecnica", "Data Feito", "Descricao Tecnica",
            "Ordem Tecnicas Aplicadas", "Detalhes Numeros Marcados",
            "Detalhes Sequencia Cliques", "Detalhes Linhas Desenhadas", "Formato Matriz",
            "Tecnica_Luz"
        ]

        # --- Abre workbook com fallback (tratamento para arquivos problemáticos) ---
        wb = None
        try:
            from openpyxl import load_workbook, Workbook
        except Exception as e:
            logging.exception("_save_selected_numbers: openpyxl não disponível: %s", e)
            try:
                messagebox.showerror("Erro", "Biblioteca openpyxl não encontrada.")
            except Exception:
                pass
            return None

        try:
            if path.exists():
                try:
                    wb = load_workbook(path)
                except Exception as e_load:
                    # fallback: tenta ler com pandas e recriar workbook (tenta recuperar de arquivos problemáticos)
                    logging.warning("_save_selected_numbers: load_workbook falhou (%s). Tentando recuperar via pandas.", e_load)
                    try:
                        import pandas as pd
                        sheets = pd.read_excel(path, sheet_name=None, engine='openpyxl', dtype=str)
                        # cria workbook novo e escreve as abas lidas
                        wb = Workbook()
                        # remove sheet default se existir e vazio
                        if "Sheet" in wb.sheetnames and len(wb.sheetnames) == 1:
                            wb.remove(wb["Sheet"])
                        from openpyxl.utils.dataframe import dataframe_to_rows
                        for sheet_name, df in sheets.items():
                            ws_tmp = wb.create_sheet(title=sheet_name)
                            for r in dataframe_to_rows(df.fillna(""), index=False, header=True):
                                ws_tmp.append(r)
                    except Exception as e_pd:
                        logging.exception("_save_selected_numbers: fallback pandas também falhou: %s", e_pd)
                        # última tentativa: cria workbook vazio (evita crash)
                        wb = Workbook()
            else:
                wb = Workbook()
        except Exception as e:
            logging.exception("_save_selected_numbers: erro ao abrir/criar workbook: %s", e)
            try:
                messagebox.showerror("Erro", f"Erro ao abrir/criar arquivo Excel: {e}")
            except Exception:
                pass
            return None

        # garante aba MinhasVisoes com cabeçalho
        if "MinhasVisoes" not in wb.sheetnames:
            ws_mv = wb.create_sheet("MinhasVisoes")
            ws_mv.append(headers)
        else:
            ws_mv = wb["MinhasVisoes"]

        # reconstrói/valida header atual
        try:
            existing_header = [c.value for c in ws_mv[1]] if ws_mv.max_row >= 1 else []
        except Exception:
            existing_header = []
        if not any(existing_header):
            # escreve cabeçalho esperado
            for j, h in enumerate(headers, start=1):
                ws_mv.cell(row=1, column=j, value=h)
            col_idx = {h: i + 1 for i, h in enumerate(headers)}
        else:
            # constrói mapa flexível (se faltar alguma coluna, acrescenta)
            max_len = max(len(existing_header), len(headers))
            col_idx = {}
            for i in range(max_len):
                key = None
                if i < len(existing_header) and existing_header[i] is not None:
                    key = existing_header[i]
                else:
                    key = headers[i] if i < len(headers) else f"col_{i+1}"
                col_idx[str(key)] = i + 1
            # garante colunas esperadas existirem (coloca se ausentes)
            for idx, h in enumerate(headers, start=1):
                if h not in col_idx:
                    ws_mv.cell(row=1, column=idx, value=h)
                    col_idx[h] = idx

        # --- Insere a nova linha de forma segura ---
        new_row_idx = ws_mv.max_row + 1
        try:
            if isinstance(new_row, dict):
                for key, val in new_row.items():
                    if key in col_idx:
                        ws_mv.cell(row=new_row_idx, column=col_idx[key], value=_sanitize_for_excel(val))
            elif isinstance(new_row, (list, tuple)):
                # escreve em ordem do header
                for j, h in enumerate(headers, start=1):
                    value = new_row[j-1] if j-1 < len(new_row) else ""
                    ws_mv.cell(row=new_row_idx, column=j, value=_sanitize_for_excel(value))
            else:
                # fallback: escreve como "Meu Chute"
                ws_mv.cell(row=new_row_idx, column=col_idx.get("Meu Chute", 4), value=_sanitize_for_excel(new_row))
        except Exception as e:
            logging.exception("_save_selected_numbers: erro ao inserir nova linha: %s", e)

        # --- Monta mapa de HistoricoJogos: data_normalizada -> (concurso, numeros) ---
        hist_map = {}
        try:
            if "HistoricoJogos" in wb.sheetnames:
                ws_hist = wb["HistoricoJogos"]
                try:
                    hist_headers = [c.value for c in ws_hist[1]] if ws_hist.max_row >= 1 else []
                except Exception:
                    hist_headers = []
                # tenta localizar colunas por nomes conhecidos (tolerante a variações)
                def _find_col_index(candidates):
                    for cand in candidates:
                        if cand in hist_headers:
                            return hist_headers.index(cand) + 1
                    # fallbacks heurísticos
                    if hist_headers:
                        return 1 if len(hist_headers) >= 1 else None
                    return None

                c_concurso = _find_col_index(["Concurso", "concurso", "CONCURSO"])
                c_data = _find_col_index(["Data Sorteio", "Data_Sorteio", "Data", "DataSorteio", "data sorteio"])
                c_numeros = _find_col_index(["Números Sorteados", "Numeros Sorteados", "Numeros", "Números", "Numeros_Sorteados"])

                # percorre linhas do histórico e popula mapa (usa a primeira ocorrência por data)
                for r in ws_hist.iter_rows(min_row=2, values_only=True):
                    try:
                        if not r:
                            continue
                        conc = r[c_concurso - 1] if (c_concurso and len(r) >= c_concurso) else None
                        data = r[c_data - 1] if (c_data and len(r) >= c_data) else None
                        nums = r[c_numeros - 1] if (c_numeros and len(r) >= c_numeros) else None
                        data_str = _normalize_date(data)
                        if data_str:
                            # se já houver para a mesma data, não sobrescreve (mantém o primeiro)
                            if data_str not in hist_map:
                                hist_map[data_str] = (conc, _sanitize_for_excel(nums))
                    except Exception:
                        # pula linhas problemáticas
                        continue
        except Exception as e:
            logging.warning("_save_selected_numbers: falha ao ler HistoricoJogos (ignorando): %s", e)
            hist_map = {}

        # --- Atualiza imediatamente a linha nova com concurso/números se encontrar data correspondente ---
        try:
            data_alvo_val = ws_mv.cell(row=new_row_idx, column=col_idx.get("Data Alvo", 1)).value
            alvo_str = _normalize_date(data_alvo_val)
            if alvo_str and alvo_str in hist_map:
                conc, nums = hist_map[alvo_str]
                if conc is not None:
                    try:
                        ws_mv.cell(row=new_row_idx, column=col_idx.get("Concurso", 2), value=_sanitize_for_excel(conc))
                    except Exception:
                        pass
                if nums is not None:
                    try:
                        ws_mv.cell(row=new_row_idx, column=col_idx.get("Numeros Sorteados", 3), value=_sanitize_for_excel(nums))
                    except Exception:
                        pass

                # tenta calcular métricas (Acertos, Taxa) se aplicável
                try:
                    meuschutes = ws_mv.cell(row=new_row_idx, column=col_idx.get("Meus Numeros", 5)).value
                    metrics = {}
                    try:
                        metrics = self._compute_basic_metrics(meuschutes, nums)
                    except Exception:
                        # fallback simples de cálculo
                        try:
                            chute_set = {int(x) for x in str(meuschutes).replace(";", ",").split(",") if x.strip().isdigit()} if meuschutes else set()
                            sorteados_set = {int(x) for x in str(nums).replace(";", ",").split(",") if x.strip().isdigit()} if nums else set()
                            acertos = len(chute_set & sorteados_set)
                            taxa = round((acertos / 6) * 100, 2) if chute_set else ""
                            metrics = {"Acertos": acertos, "Taxa Acerto": f"{taxa}%", "Taxa Precisao": f"{taxa}%"} if chute_set else {}
                        except Exception:
                            metrics = {}
                    for k, v in metrics.items():
                        if k in col_idx:
                            try:
                                ws_mv.cell(row=new_row_idx, column=col_idx[k], value=_sanitize_for_excel(v))
                            except Exception:
                                pass
                except Exception as _e:
                    logging.warning("_save_selected_numbers: falha ao calcular métricas da linha nova: %s", _e)
        except Exception as e:
            logging.warning("_save_selected_numbers: erro ao tentar preencher dados da linha nova: %s", e)

        # --- Pós-processa linhas antigas que estiverem sem Concurso/Números mas tenham Data Alvo ---
        try:
            if hist_map:
                for r in range(2, ws_mv.max_row + 1):
                    try:
                        data_alvo_r = ws_mv.cell(row=r, column=col_idx.get("Data Alvo")).value
                        conc_r = ws_mv.cell(row=r, column=col_idx.get("Concurso")).value
                        nums_r = ws_mv.cell(row=r, column=col_idx.get("Numeros Sorteados")).value
                        if data_alvo_r and (not conc_r or not nums_r):
                            alvo_r_str = _normalize_date(data_alvo_r)
                            if alvo_r_str and alvo_r_str in hist_map:
                                conc_hist, nums_hist = hist_map[alvo_r_str]
                                try:
                                    ws_mv.cell(row=r, column=col_idx.get("Concurso"), value=_sanitize_for_excel(conc_hist))
                                    ws_mv.cell(row=r, column=col_idx.get("Numeros Sorteados"), value=_sanitize_for_excel(nums_hist))
                                except Exception:
                                    pass
                                # recalcula métricas da linha
                                try:
                                    meuschutes = ws_mv.cell(row=r, column=col_idx.get("Meus Numeros")).value
                                    metrics = {}
                                    try:
                                        metrics = self._compute_basic_metrics(meuschutes, nums_hist)
                                    except Exception:
                                        try:
                                            chute_set = {int(x) for x in str(meuschutes).replace(";", ",").split(",") if x.strip().isdigit()} if meuschutes else set()
                                            sorteados_set = {int(x) for x in str(nums_hist).replace(";", ",").split(",") if x.strip().isdigit()} if nums_hist else set()
                                            acertos = len(chute_set & sorteados_set)
                                            taxa = round((acertos / 6) * 100, 2) if chute_set else ""
                                            metrics = {"Acertos": acertos, "Taxa Acerto": f"{taxa}%", "Taxa Precisao": f"{taxa}%"} if chute_set else {}
                                        except Exception:
                                            metrics = {}
                                    for k, v in metrics.items():
                                        if k in col_idx:
                                            try:
                                                ws_mv.cell(row=r, column=col_idx[k], value=_sanitize_for_excel(v))
                                            except Exception:
                                                pass
                                except Exception:
                                    pass
                    except Exception:
                        # pula linha problemática
                        continue
        except Exception as e:
            logging.warning("_save_selected_numbers: erro no pós-processamento das linhas antigas: %s", e)

        # --- grava de forma atômica (tmp file then replace) ---
        try:
            with NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
                tmp_name = tmp.name
            wb.save(tmp_name)
            src_drive = os.path.splitdrive(tmp_name)[0].lower()
            dst_drive = os.path.splitdrive(str(path))[0].lower()
            if src_drive != dst_drive:
                shutil.copy2(tmp_name, str(path))
                os.remove(tmp_name)
            else:
                os.replace(tmp_name, str(path))
        except PermissionError:
            try:
                messagebox.showerror(
                    "Arquivo em uso",
                    f"O arquivo Excel '{excel_path}' está em uso. Feche-o e tente novamente."
                )
            except Exception:
                pass
            logging.error("_save_selected_numbers: arquivo em uso ao salvar.")
            return new_row_idx
        except Exception as e:
            logging.exception("_save_selected_numbers: erro ao salvar Excel: %s", e)
            try:
                messagebox.showerror("Erro ao Salvar", f"Ocorreu um erro ao salvar no Excel: {e}")
            except Exception:
                pass
            return new_row_idx

        # tenta ajustar formatação no final (se a sua função existir)
        try:
            ajustar_formatacao_excel(str(path))
        except Exception:
            pass

        logging.info("MinhasVisoes atualizado. Concurso/Numeros Sorteados preenchidos quando encontrados.")
        try:
            messagebox.showinfo("Sucesso", "Números selecionados e detalhes salvos no Excel!")
        except Exception:
            pass

        # limpeza/atualização UI local
        try:
            self._clear_markings()
        except Exception:
            pass
        try:
            self._update_selected_numbers_display()
        except Exception:
            pass

        # devolve índice da linha inserida (útil para atualizações pontuais)
        return new_row_idx




    def refresh_strategies_list(self):
        """
        Recria a lista de técnicas na UI (frame self.lista_tecnicas_frame).
        - Garante que cada Checkbutton tenha seu próprio BooleanVar.
        - Preenche self.tecnicas_checkboxes (nome usado em _save_my_guess e outras funções).
        - Preserva estado anterior quando possível.
        - Atualiza self.selected_nomes_tecnicas_count_var via trace para manter o estado do botão.
        """
        import os
        import logging
        import tkinter as tk

        # --- garante estruturas básicas ---
        if not hasattr(self, "session_nomes_tecnicas"):
            self.session_nomes_tecnicas = []

        # coleta nomes da sessão (limpos)
        session_names = [
            n.strip() for n in self.session_nomes_tecnicas
            if isinstance(n, str) and n.strip()
        ]

        # tenta ler nomes do Excel (opcional). Não é crítico: falhas apenas são logadas.
        excel_names = []
        try:
            excel_path = globals().get("ARQUIVO_EXCEL_PRINCIPAL", None)
            if excel_path and os.path.exists(excel_path):
                try:
                    from openpyxl import load_workbook
                    wb = load_workbook(excel_path, read_only=True, data_only=True)
                    # procura abas possíveis que contenham estratégias
                    for sheet_name in ("Estrategias Rastreio", "Estrategias", "EstrategiasRastreio", "ABA_ESTRATEGIAS"):
                        if sheet_name in wb.sheetnames:
                            ws = wb[sheet_name]
                            header = [c.value for c in ws[1]] if ws.max_row >= 1 else []
                            # tenta achar a coluna de nome por candidatos comuns
                            idx_name = None
                            for cand in ("Nome_Estrategia", "Nome", "Nome_Tecnica", "Nome_Técnica", "Nome_Estratégia"):
                                if cand in header:
                                    idx_name = header.index(cand) + 1
                                    break
                            if not idx_name and len(header) >= 1:
                                idx_name = 1
                            if idx_name:
                                for r in ws.iter_rows(min_row=2, values_only=True):
                                    try:
                                        val = r[idx_name - 1] if len(r) >= idx_name else None
                                        if val and isinstance(val, str):
                                            excel_names.append(val.strip())
                                    except Exception:
                                        continue
                            break
                    try:
                        wb.close()
                    except Exception:
                        pass
                except Exception as e:
                    logging.debug(f"refresh_strategies_list: falha ao ler Excel: {e}")
        except Exception:
            pass

        # --- combina e deduplica (case-insensitive), preservando ordem ---
        combined = session_names + excel_names
        seen = set()
        nomes_unicos = []
        for n in combined:
            if not n:
                continue
            key = n.strip()
            low = key.lower()
            if low not in seen:
                seen.add(low)
                nomes_unicos.append(key)

        # --- local do frame onde estarão os Checkbuttons ---
        parent = getattr(self, "lista_tecnicas_frame", None)
        if parent is None:
            # tenta um fallback (nomes alternativos de frames)
            parent = getattr(self, "tech_frame_inner", None)
        if parent is None:
            logging.warning("refresh_strategies_list: nenhum frame encontrado para mostrar as técnicas.")
            return

        # limpa widgets antigos (evita duplicações visuais)
        for widget in parent.winfo_children():
            try:
                widget.destroy()
            except Exception:
                pass

        # --- preserva estado anterior se houver ---
        prev_state = getattr(self, "tecnicas_checkboxes", {}) or {}

        # cria/limpa estruturas principais (nome que o restante do app espera)
        self.tecnicas_checkboxes = {}
        self.tecnicas_check_buttons = {}
        # também deixa aliases por compatibilidade (caso exista código usando outros nomes)
        self.tecnicas_check_vars = self.tecnicas_checkboxes

        # garante que exista a variável que conta técnicas selecionadas
        if not hasattr(self, "selected_nomes_tecnicas_count_var") or not isinstance(getattr(self, "selected_nomes_tecnicas_count_var"), tk.Variable):
            self.selected_nomes_tecnicas_count_var = tk.IntVar(value=0)

        # Helper: será chamado quando qualquer BooleanVar mudar (trace)
        def _on_any_tech_var_change(*args):
            try:
                # atualiza contagem e o botão
                count = sum(1 for v in self.tecnicas_checkboxes.values() if v.get())
                self.selected_nomes_tecnicas_count_var.set(count)
                # chama lógica que habilita/desabilita botão
                try:
                    self._check_guess_button_state()
                except Exception:
                    pass
            except Exception:
                pass

        # --- cria os Checkbuttons ---
        for nome in nomes_unicos:
            # tenta preservar valor anterior (True/False). Default: True (comportamento antigo)
            initial = True
            if nome in prev_state:
                try:
                    initial = bool(prev_state[nome].get())
                except Exception:
                    initial = True

            var = tk.BooleanVar(value=initial)
            chk = tk.Checkbutton(parent, text=nome, variable=var, anchor="w")
            chk.pack(anchor="w", fill="x", padx=2, pady=1)

            # adiciona trace para atualizar contagem sempre que o usuário marcar/desmarcar
            try:
                var.trace_add("write", lambda *a: _on_any_tech_var_change())
            except Exception:
                try:
                    var.trace("w", lambda *a: _on_any_tech_var_change())
                except Exception:
                    pass

            # guarda as referências no formato que o resto do app usa
            self.tecnicas_checkboxes[nome] = var
            self.tecnicas_check_buttons[nome] = chk

        # atualiza contagem inicial
        try:
            _on_any_tech_var_change()
        except Exception:
            pass

        logging.info(f"Lista de técnicas atualizada ({len(nomes_unicos)}): {nomes_unicos}")








      

    def _add_technique_to_session_and_ui(self, technique_name):
        """
        Adiciona técnica à sessão e à UI sem duplicação.
        - Normaliza nome.
        - Adiciona a self.session_nomes_tecnicas se não existir.
        - Cria checkbox (chama refresh apenas para o item novo; evita refresh global redundante).
        - Persiste/garante coluna no Excel MinhasVisoes (Tecnica_<nome>).
        """
        import logging, pandas as pd, os, shutil
        from openpyxl import load_workbook
        try:
            if not technique_name:
                return
            # normaliza
            if hasattr(technique_name, "get"):
                try:
                    technique_name = technique_name.get()
                except Exception:
                    pass
            technique_name = str(technique_name).strip()
            if not technique_name:
                return

            # adiciona à sessão (sem duplicar)
            if not hasattr(self, "session_nomes_tecnicas") or self.session_nomes_tecnicas is None:
                self.session_nomes_tecnicas = []
            if technique_name not in self.session_nomes_tecnicas:
                self.session_nomes_tecnicas.append(technique_name)

            # cria checkbox apenas se não existir
            if technique_name not in self.tecnicas_checkboxes:
                var = tk.BooleanVar(value=False)
                try:
                    var.trace_add("write", self._update_selected_nomes_tecnicas_count)
                except Exception:
                    try:
                        var.trace("w", lambda *a: self._update_selected_nomes_tecnicas_count())
                    except Exception:
                        pass
                chk = ttk.Checkbutton(self.tech_frame_inner, text=technique_name, variable=var)
                chk.pack(anchor="w", padx=5, pady=2)
                self.tecnicas_checkboxes[technique_name] = var
                try:
                    canvas = self.lista_tecnicas_frame.winfo_children()[0]
                    canvas.configure(scrollregion=canvas.bbox("all"))
                except Exception:
                    pass

            # persiste coluna no Excel MinhasVisoes (Tecnica_<nome>) de maneira segura
            try:
                excel_file_path = ARQUIVO_EXCEL_PRINCIPAL
                if excel_file_path and os.path.exists(excel_file_path):
                    try:
                        df = pd.read_excel(excel_file_path, sheet_name=ABA_MINHAS_VISOES, engine='openpyxl', dtype=str)
                    except Exception:
                        df = pd.DataFrame(columns=COLUMNS_MINHAS_VISOES)
                else:
                    df = pd.DataFrame(columns=COLUMNS_MINHAS_VISOES)

                col_name = self._colname_for(technique_name)
                if col_name not in df.columns:
                    df[col_name] = False
                    # salva usando helper que escreve a aba (se existir _save_sheet)
                    try:
                        self._save_sheet(excel_file_path, ABA_MINHAS_VISOES, df)
                    except Exception:
                        # fallback simples: sobrescreve o arquivo inteiro (atenção: cria se não existir)
                        df.to_excel(excel_file_path, sheet_name=ABA_MINHAS_VISOES, index=False, engine='openpyxl')
                logging.info(f"Técnica '{technique_name}' garantida na sessão e no Excel.")
            except Exception as e:
                logging.warning(f"_add_technique_to_session_and_ui: falha ao persistir técnica no Excel: {e}")

        except Exception as e:
            logging.exception("_add_technique_to_session_and_ui: erro inesperado: %s", e)











    def _save_sheet(self, excel_path, sheet_name, df):
        """
        Salva/substitui UMA aba com segurança máxima (superset do seu método).
        - Mantém o fluxo openpyxl → temp .xlsx → os.replace (atômico);
        - Cria BACKUP antes de salvar;
        - Normaliza datas para dd/mm/YYYY quando houver colunas de data;
        - Remove caracteres inválidos para XML (evita corrupção);
        - Em erro: restaura o backup e informa qual tarefa falhou.

        Observações:
        - Assume que `self._norm_date_to_str` existe e retorna "" para entradas inválidas.
        - Usa load_workbook/Workbook do openpyxl.
        """
        from pathlib import Path
        from openpyxl import load_workbook, Workbook
        from tempfile import NamedTemporaryFile
        from tkinter import messagebox
        import shutil, datetime, os, re, logging, unicodedata

        backup_path = None
        tmp_name = None
        try:
            path = Path(excel_path)
            if path.suffix.lower() != ".xlsx":
                path = path.with_suffix(".xlsx")

            # ---------------------------
            # 1) Criar backup antes de tudo (se existir)
            # ---------------------------
            if path.exists():
                try:
                    ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
                    backup_path = path.with_suffix(f".{ts}.bak.xlsx")
                    shutil.copy2(path, backup_path)
                    logging.info(f"Backup criado: {backup_path}")
                except Exception as be:
                    logging.warning(f"Não foi possível criar backup antes de salvar: {be}")

            # ---------------------------
            # 2) Trabalhar em cópia do DataFrame (não mutar origem)
            # ---------------------------
            df = df.copy()

            # 2a) Normaliza colunas de data conhecidas
            for data_col in ("Data Alvo", "Data Feito", "Data Sorteio"):
                if data_col in df.columns:
                    try:
                        df[data_col] = df[data_col].apply(lambda v: self._norm_date_to_str(v))
                    except Exception as e:
                        logging.warning(f"Falha ao normalizar coluna '{data_col}': {e}")
                        df[data_col] = df[data_col].astype(str).apply(lambda v: self._norm_date_to_str(v))

            # 2b) Substitui NaN/None por string vazia
            try:
                import pandas as _pd
                if isinstance(df, _pd.DataFrame):
                    df = df.fillna("")
            except Exception:
                pass

            # 2c) Sanitiza todas as células removendo chars inválidos para XML
            inv_pat = re.compile(r"[^\x09\x0A\x0D\x20-\uD7FF\uE000-\uFFFD]")

            def _clean_cell(v):
                try:
                    s = "" if v is None else str(v)
                except Exception:
                    s = ""
                # remove caracteres de controle invisíveis (categoria C no Unicode)
                s = "".join(ch for ch in s if unicodedata.category(ch)[0] != "C")
                # remove caracteres proibidos pelo XML
                s = inv_pat.sub("", s)
                return s

            try:
                # 🔄 Usa map (substitui applymap, que está depreciado)
                for col in df.columns:
                    df[col] = df[col].map(_clean_cell)
            except Exception:
                # fallback seguro coluna-a-coluna
                for col in df.columns:
                    try:
                        df[col] = df[col].astype(str).map(lambda v: inv_pat.sub("", v))
                    except Exception:
                        df[col] = df[col].astype(str)

            # ---------------------------
            # 3) Abre workbook (ou cria) — tenta abrir backup se o original estiver corrompido
            # ---------------------------
            if path.exists():
                try:
                    wb = load_workbook(path)
                except Exception as e:
                    logging.error(f"Arquivo '{path}' inválido ao abrir: {e}")
                    if backup_path and Path(backup_path).exists():
                        logging.warning(f"Tentando abrir backup: {backup_path}")
                        wb = load_workbook(backup_path)
                    else:
                        raise
            else:
                wb = Workbook()
                if "Sheet" in wb.sheetnames and len(wb.sheetnames) == 1 and sheet_name != "Sheet":
                    wb.remove(wb["Sheet"])

            # ---------------------------
            # 4) Substitui a aba alvo
            # ---------------------------
            if sheet_name in wb.sheetnames:
                try:
                    wb.remove(wb[sheet_name])
                except Exception as e:
                    logging.warning(f"Falha ao remover aba existente '{sheet_name}': {e}")

            ws = wb.create_sheet(sheet_name)

            # Escreve cabeçalho
            cols = [str(c) for c in df.columns]
            ws.append(cols)

            # Escreve linhas convertendo tudo para string seguro
            for row in df.itertuples(index=False, name=None):
                safe_row = []
                for v in row:
                    if v is None:
                        safe_row.append("")
                    else:
                        try:
                            safe_row.append(str(v))
                        except Exception:
                            safe_row.append("")
                ws.append(safe_row)

            # ---------------------------
            # 5) Salva em arquivo temporário e troca (mecânica atômica)
            # ---------------------------
            with NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
                tmp_name = tmp.name

            try:
                wb.save(tmp_name)
            except PermissionError:
                logging.exception("PermissionError ao salvar temporário. O arquivo pode estar aberto no Excel.")
                if backup_path and Path(backup_path).exists():
                    try:
                        shutil.copy2(backup_path, path)
                        logging.warning(f"Restaurei backup {backup_path} após PermissionError.")
                    except Exception as reserr:
                        logging.error(f"Falha ao restaurar backup: {reserr}")
                try:
                    messagebox.showerror("Arquivo em uso", "Feche o arquivo Excel antes de salvar.")
                except Exception:
                    pass
                raise

            try:
                src_drive = os.path.splitdrive(tmp_name)[0].lower()
                dst_drive = os.path.splitdrive(str(path))[0].lower()
                if src_drive != dst_drive:
                    shutil.copy2(tmp_name, str(path))
                    os.remove(tmp_name)
                else:
                    os.replace(tmp_name, str(path))
            except Exception as e:
                logging.exception("Erro ao mover arquivo temporário para destino: %s", e)
                if backup_path and Path(backup_path).exists():
                    try:
                        shutil.copy2(backup_path, path)
                        logging.warning(f"Restaurei backup {backup_path} após falha ao mover arquivo.")
                    except Exception as reserr:
                        logging.error(f"Falha ao restaurar o backup: {reserr}")
                raise

            # ---------------------------
            # 6) Validação pós-salvamento: tenta abrir o arquivo com openpyxl
            # ---------------------------
            try:
                load_workbook(path)
            except Exception as e:
                logging.error(f"Arquivo salvo ficou corrompido (validação): {e}")
                if backup_path and Path(backup_path).exists():
                    try:
                        shutil.copy2(backup_path, path)
                        logging.warning(f"Restaurei backup {backup_path} após validação falha.")
                        try:
                            messagebox.showerror(
                                "Erro Crítico",
                                f"A tarefa '{sheet_name}' corrompeu o Excel e foi DESFEITA. O backup foi restaurado."
                            )
                        except Exception:
                            pass
                    except Exception as reserr:
                        logging.error(f"Falha ao restaurar o backup: {reserr}")
                raise

            logging.info(f"Aba '{sheet_name}' salva com segurança em '{path}'.")

        except Exception:
            logging.exception("Falha ao salvar planilha '%s' em '%s'", sheet_name, excel_path)
            try:
                if backup_path and Path(backup_path).exists():
                    shutil.copy2(backup_path, path)
                    logging.warning(f"Restaurei o backup: {backup_path}")
                    try:
                        messagebox.showerror(
                            "Erro Crítico",
                            f"A tarefa '{sheet_name}' corrompeu o Excel e foi DESFEITA. O backup foi restaurado."
                        )
                    except Exception:
                        pass
            except Exception as reserr:
                logging.error(f"Falha ao restaurar o backup: {reserr}")
            raise







    def _add_technique_to_list(self, technique_name):
        """
        Adiciona a técnica ao painel (checkbox) e PERSISTE no Excel:
        - cria/garante coluna Tecnica_<nome> em MinhasVisoes
        - insere/ativa a linha em 'Estrategias Rastreio' (lida por refresh_strategies_list)
        Depois faz refresh da lista para não sumir.
        """
        # 1) Normaliza o nome recebido (aceita widget .get() ou string)
        try:
            if hasattr(technique_name, "get"):
                technique_name = technique_name.get()
        except Exception:
            pass
        technique_name = (str(technique_name) if technique_name is not None else "").strip()

        if not technique_name:
            self.update_log("Nome da técnica vazio. Nada a adicionar.")
            return

        # 2) Se ainda não existe no painel, cria o checkbox em tempo real
        # Este é o ponto crucial para evitar a duplicação na interface
        if technique_name not in self.tecnicas_checkboxes:
            var = tk.BooleanVar(value=False)
            # A chamada a _update_selected_nomes_tecnicas_count aqui é a forma correta
            # de garantir que o estado do botão de salvar será verificado
            # toda vez que uma técnica for marcada ou desmarcada.
            var.trace_add("write", self._update_selected_nomes_tecnicas_count)
            self.tecnicas_checkboxes[technique_name] = var

            chk = ttk.Checkbutton(self.tech_frame_inner, text=technique_name, variable=var)
            chk.pack(anchor="w", padx=5, pady=2)

            self.update_log(f"Técnica '{technique_name}' adicionada à lista de seleção em tempo real.")
            self.tech_frame_inner.update_idletasks()
            # Atualiza a região de rolagem
            try:
                canvas = self.lista_tecnicas_frame.winfo_children()[0]
                canvas.config(scrollregion=canvas.bbox("all"))
            except Exception:
                pass
            
            # Não é necessário chamar _check_guess_button_state aqui, pois
            # a trace da variável `var` já fará isso indiretamente através de `_update_selected_nomes_tecnicas_count`.

        # 3) Persiste no Excel (MinhasVisoes + Estrategias Rastreio)
        excel_file_path = ARQUIVO_EXCEL_PRINCIPAL
        col_name = self._colname_for(technique_name)

        try:
            # ----- MinhasVisoes: garante a coluna Tecnica_<nome> -----
            try:
                df_mv = pd.read_excel(excel_file_path, sheet_name=ABA_MINHAS_VISOES, engine='openpyxl')
                # Garante colunas base, se existirem como constante no projeto
                try:
                    for col in COLUMNS_MINHAS_VISOES:
                        if col not in df_mv.columns:
                            df_mv[col] = ""
                except Exception:
                    pass
            except (FileNotFoundError, ValueError):
                # Se não existir, cria DF mínimo com colunas padrão
                base_cols = [
                    "Data Alvo", "Concurso", "Numeros Sorteados", "Meu Chute", "Meus Numeros",
                    "Chute AI", "Taxa Acerto", "Taxa Precisao", "Acertos", "Probabilidade",
                    "PI", "Distancia", "Nome Tecnica", "Data Feito", "Descricao Tecnica",
                    "Ordem Tecnicas Aplicadas", "Detalhes Numeros Marcados",
                    "Detalhes Sequencia Cliques", "Detalhes Linhas Desenhadas", "Formato Matriz",
                    "Tecnica_Luz"
                ]
                try:
                    # se seu projeto define COLUMNS_MINHAS_VISOES, usa-o
                    base_cols = COLUMNS_MINHAS_VISOES
                except Exception:
                    pass
                df_mv = pd.DataFrame(columns=base_cols)

            if col_name not in df_mv.columns:
                df_mv[col_name] = ""  # cria a nova coluna no fim
                self._save_sheet(excel_file_path, ABA_MINHAS_VISOES, df_mv)
                self.update_log(f"Coluna '{col_name}' adicionada/garantida em '{ABA_MINHAS_VISOES}'.")

            # ----- Estrategias Rastreio: insere/ativa a técnica -----
            try:
                df_es = pd.read_excel(excel_file_path, sheet_name=ABA_ESTRATEGIAS, engine='openpyxl')
            except (FileNotFoundError, ValueError):
                df_es = pd.DataFrame(columns=["Nome_Estrategia", "Descricao", "Ativa"])

            # normaliza nomes de colunas que o refresh_strategies_list espera
            if "Nome_Estrategia" not in df_es.columns:
                if "Nome" in df_es.columns:
                    df_es.rename(columns={"Nome": "Nome_Estrategia"}, inplace=True)
                else:
                    df_es["Nome_Estrategia"] = ""

            if "Ativa" not in df_es.columns:
                df_es["Ativa"] = True

            # existe? (case-insensitive, trim)
            exists_mask = df_es["Nome_Estrategia"].astype(str).str.strip().str.lower().eq(technique_name.lower())
            if not exists_mask.any():
                df_es = pd.concat(
                    [df_es, pd.DataFrame([{"Nome_Estrategia": technique_name, "Descricao": "", "Ativa": True}])],
                    ignore_index=True
                )
                self.update_log(f"Técnica '{technique_name}' adicionada à aba '{ABA_ESTRATEGIAS}' (Ativa=True).")
            else:
                # garante Ativa=True se já existia
                df_es.loc[exists_mask, "Ativa"] = True
                self.update_log(f"Técnica '{technique_name}' já existia; marcada como Ativa na aba '{ABA_ESTRATEGIAS}'.")

            self._save_sheet(excel_file_path, ABA_ESTRATEGIAS, df_es)

        except PermissionError:
            messagebox.showerror(
                "Arquivo em uso",
                f"O arquivo Excel '{excel_file_path}' está em uso. Feche-o e tente novamente."
            )
            logging.error("Excel bloqueado ao adicionar/ativar técnica.")
            return
        except Exception as e:
            logging.error(f"Erro ao persistir técnica '{technique_name}' no Excel: {e}")
            return

        # 4) Recarrega a lista a partir do Excel (agora a técnica está lá e não some)
        try:
            self.refresh_strategies_list()
        except Exception as e:
            logging.warning("Não consegui recarregar a lista de estratégias: %s", e)





    
    # def _update_selected_nomes_tecnicas_count(self, *args):
    #     """Atualiza a contagem de técnicas selecionadas e notifica a variável de controle."""
    #     count = sum(1 for var in self.tecnicas_checkboxes.values() if var.get())
    #     self.selected_nomes_tecnicas_count_var.set(count)

    def _update_selected_nomes_tecnicas_count(self, *args):
        """
        Atualiza a contagem de técnicas selecionadas e notifica a variável de controle.
        """
        # Conta a quantidade de Checkbuttons que estão marcados (valor True)
        count = sum(1 for var in self.tecnicas_checkboxes.values() if var.get())
        
        # Atualiza a variável de controle com a nova contagem
        self.selected_nomes_tecnicas_count_var.set(count)
        
        # 💡 AJUSTE:
        # A função `_check_guess_button_state` deve ser chamada aqui.
        # Isso garante que sempre que um Checkbutton for marcado ou desmarcado,
        # o estado do botão "Salvar" será verificado e atualizado.
        self._check_guess_button_state()



    def _check_guess_button_state(self, *args):
        """
        Habilita/desabilita o botão 'Salvar Chute' com base em:
        1. Exatamente 6 números válidos no campo de chute (1-60, sem repetição).
        2. Pelo menos uma técnica selecionada.
        """
        if not self.save_guess_button:
            return

        chute_str = self.chute_text_var.get().strip()
        is_chute_valid = False
        if chute_str:
            try:
                # Remove caracteres não numéricos ou vírgulas, depois divide
                cleaned_chute_str = re.sub(r'[^\d,]', '', chute_str)
                chute_numbers = [int(n.strip()) for n in cleaned_chute_str.split(',') if n.strip().isdigit()]
                
                # Validação de números repetidos
                if len(chute_numbers) != len(set(chute_numbers)):
                    logging.warning("Chute inválido: números repetidos.")
                    is_chute_valid = False
                elif len(chute_numbers) == 6 and all(1 <= n <= 60 for n in chute_numbers):
                    is_chute_valid = True
                else:
                    is_chute_valid = False
            except ValueError:
                is_chute_valid = False
        
        nomes_tecnicas_selected = self.selected_nomes_tecnicas_count_var.get() > 0

        if is_chute_valid and nomes_tecnicas_selected:
            self.save_guess_button.config(state=tk.NORMAL)
        else:
            self.save_guess_button.config(state=tk.DISABLED)

    def _on_chute_key_release(self, event):
        """
        Valida e formata o campo de chute ao digitar.
        Permite apenas números e vírgulas, adiciona vírgula automaticamente.
        """
        current_text = self.chute_entry.get()
        cursor_pos = self.chute_entry.index(tk.INSERT)

        # 1. Limpa o input: permite apenas dígitos e vírgulas
        cleaned_text = "".join(char for char in current_text if char.isdigit() or char == ',')

        # 2. Substitui múltiplas vírgulas por uma única
        cleaned_text = re.sub(r',+', ',', cleaned_text)

        # 3. Trata espaços: substitui espaço por vírgula
        if ' ' in cleaned_text: # Verifica se há espaços após a limpeza inicial
            cleaned_text = cleaned_text.replace(' ', ',')
            cleaned_text = re.sub(r',+', ',', cleaned_text) # Limpa vírgulas duplicadas após a substituição

        # 4. Adiciona vírgula automaticamente após um número de 2 dígitos,
        #    se não for o último número (máximo 6 números) e não houver vírgula em seguida.
        numbers_str_list = [n.strip() for n in cleaned_text.split(',') if n.strip().isdigit()]
        if len(numbers_str_list) > 0 and len(numbers_str_list) < 6:
            last_num_str = numbers_str_list[-1]
            if len(last_num_str) == 2 and not cleaned_text.endswith(','):
                cleaned_text += ','

        # 5. Remove vírgulas no início/fim
        cleaned_text = cleaned_text.strip(',')

        if cleaned_text != current_text:
            self.chute_entry.delete(0, tk.END)
            self.chute_entry.insert(0, cleaned_text)
            
            # Ajusta a posição do cursor
            # Tenta manter a posição relativa do cursor
            new_cursor_pos = cursor_pos
            if len(cleaned_text) < len(current_text):
                new_cursor_pos = max(0, cursor_pos - (len(current_text) - len(cleaned_text)))
            elif len(cleaned_text) > len(current_text):
                new_cursor_pos = cursor_pos + (len(cleaned_text) - len(current_text))
            
            self.chute_entry.icursor(new_cursor_pos)
        
        self._check_guess_button_state() # Força a checagem do estado do botão

        # threading.Thread(target=lambda: ajustar_formatacao_excel(ARQUIVO_EXCEL_PRINCIPAL), daemon=True).start()
        # self.update_log("Disparada rotina de ajuste de formatação do Excel (background).")      



    def _save_my_guess(self):
        """
        Salva o chute do usuário, associando-o às técnicas selecionadas,
        incluindo Data Alvo (da tela), Concurso correspondente, Números Sorteados (quando encontrados),
        Data do Chute e marcando corretamente True/False para todas as técnicas.
        Também corrige retroativamente linhas antigas com colunas de técnica em branco.
        """
        import time
        chute_str = self.chute_text_var.get().strip()

        # --- Validação de entrada ---
        try:
            cleaned_chute_str = re.sub(r'[^\d,]', '', chute_str)
            chute_numbers_raw = [int(n.strip()) for n in cleaned_chute_str.split(',') if n.strip().isdigit()]

            if len(chute_numbers_raw) != 6:
                messagebox.showwarning("Chute Inválido", "O chute deve conter exatamente 6 números.")
                logging.warning(f"Chute inválido: '{chute_str}' - Quantidade de números incorreta.")
                return

            if len(chute_numbers_raw) != len(set(chute_numbers_raw)):
                messagebox.showwarning("Chute Inválido", "O chute contém números repetidos.")
                logging.warning(f"Chute inválido: '{chute_str}' - Números repetidos.")
                return

            if not all(1 <= n <= 60 for n in chute_numbers_raw):
                messagebox.showwarning("Chute Inválido", "Os números devem estar entre 1 e 60.")
                logging.warning(f"Chute inválido: '{chute_str}' - Números fora do intervalo.")
                return

            chute_numbers = sorted(chute_numbers_raw)

        except ValueError as ve:
            messagebox.showwarning(
                "Chute Inválido",
                f"Formato de chute inválido: {ve}. Use 6 números separados por vírgula (ex: 1,10,20,30,40,50)."
            )
            logging.warning(f"Chute inválido: '{chute_str}' - {ve}")
            return

        selected_nomes_tecnicas = [name for name, var in self.tecnicas_checkboxes.items() if var.get()]

        if not selected_nomes_tecnicas:
            messagebox.showwarning(
                "Seleção Necessária",
                "Selecione ao menos uma técnica na 'Lista Técnicas'."
            )
            logging.warning("Tentativa de salvar chute sem técnicas selecionadas.")
            return

        excel_file_path = ARQUIVO_EXCEL_PRINCIPAL

        try:
            # --- Carrega ou cria DataFrame ---
            try:
                df = pd.read_excel(excel_file_path, sheet_name=ABA_MINHAS_VISOES, engine='openpyxl')
            except (FileNotFoundError, ValueError):
                self.update_log(
                    f"Arquivo '{excel_file_path}' ou aba '{ABA_MINHAS_VISOES}' não encontrados. Criando novo arquivo."
                )
                df = pd.DataFrame(columns=COLUMNS_MINHAS_VISOES)

            # Garante que colunas existam (estrutura base)
            for col in COLUMNS_MINHAS_VISOES:
                if col not in df.columns:
                    df[col] = ''

            # Garante que TODAS as colunas de técnicas existam
            for tech_name in self.tecnicas_checkboxes.keys():
                col_name = self._colname_for(tech_name)
                if col_name not in df.columns:
                    df[col_name] = False

            # --- CORREÇÃO RETROATIVA: preencher True/False nas linhas antigas em branco ---
            try:
                tecnicas_cols = [c for c in df.columns if c.startswith("Tecnica_")]
                def _norm(s):
                    s = str(s if s is not None else "").strip().lower()
                    return s.replace("tecnica_", "").replace("_", "").replace(" ", "")
                for idx, row in df.iterrows():
                    nome_tec_norm = _norm(row.get("Nome Tecnica", ""))
                    ordem_raw = str(row.get("Ordem Tecnicas Aplicadas", "") or "")
                    ordem_list_norm = [_norm(x) for x in ordem_raw.split(",") if str(x).strip() != ""]
                    for col in tecnicas_cols:
                        val = row.get(col, None)
                        if isinstance(val, bool):
                            continue
                        if isinstance(val, str) and val.strip().lower() in ("true", "false"):
                            continue
                        if pd.isna(val) or str(val).strip() == "":
                            col_norm = _norm(col)
                            should_true = (col_norm == nome_tec_norm) or (col_norm in ordem_list_norm)
                            df.at[idx, col] = int(should_true)
            except Exception as _e:
                logging.warning("Falha na correção retroativa de técnicas: %s", _e)

            # --- Pega Data Alvo da tela + timestamp do chute ---
            data_alvo_str = self.data_alvo_entry.get().strip()
            data_chute = pd.Timestamp.today().strftime("%d/%m/%Y %H:%M")

            # --- Usa função existente para obter Concurso + Numeros Sorteados (robusta) ---
            try:
                concurso_alvo, numeros_sorteados_alvo = self._get_concurso_e_numeros_sorteados(data_alvo_str)
            except Exception as _e:
                logging.warning("Falha ao obter concurso/numeros via _get_concurso_e_numeros_sorteados: %s", _e)
                concurso_alvo = ""
                numeros_sorteados_alvo = ""

            # Normaliza espaçamento da string de números (se necessário)
            if isinstance(numeros_sorteados_alvo, str) and numeros_sorteados_alvo:
                numeros_sorteados_alvo = ", ".join([n.strip() for n in re.split(r'[;,]\s*|,\s*', numeros_sorteados_alvo) if n.strip().isdigit()])
            else:
                numeros_sorteados_alvo = ""

            # --- Nova linha a ser anexada (AGORA INCLUINDO Numeros Sorteados) ---
            new_row_data = {
                'Data Alvo': data_alvo_str,
                'Concurso': str(concurso_alvo) if concurso_alvo is not None else '',
                'Numeros Sorteados': numeros_sorteados_alvo,
                'Meu Chute': ", ".join(map(str, chute_numbers)),
                'Ordem Tecnicas Aplicadas': ", ".join(selected_nomes_tecnicas),
                'Data Feito': data_chute
            }

            # Preenche técnicas da NOVA linha como True/False (todas)
            for tech_name in self.tecnicas_checkboxes.keys():
                col_name = self._colname_for(tech_name)
                new_row_data[col_name] = (tech_name in selected_nomes_tecnicas)

            # Garante que todas as colunas do df existam na nova linha
            for col in df.columns:
                if col not in new_row_data:
                    new_row_data[col] = ''

            # Concatena a nova linha já com colunas técnicas corretas
            df = pd.concat([df, pd.DataFrame([new_row_data])], ignore_index=True)

            # Salva a aba (atômico)
            self._save_sheet(excel_file_path, ABA_MINHAS_VISOES, df)

            # --- Após salvar, tenta sincronizar pontualmente apenas a linha inserida ---
            try:
                # pega índice da nova linha e pede auto-sync pontual
                wb = load_workbook(excel_file_path)
                ws_mv = wb[ABA_MINHAS_VISOES]
                new_row_idx = ws_mv.max_row
                wb.close()
                # chama o auto-sync passando o índice (se ocorrer, otimiza atualização)
                try:
                    self._auto_sync_on_save(new_row_index=new_row_idx)
                except Exception as _e:
                    logging.debug("_save_my_guess: auto_sync_on_save falhou (ignorado): %s", _e)
            except Exception as _e:
                logging.debug("_save_my_guess: não foi possível determinar new_row_idx para auto-sync: %s", _e)
                new_row_idx = None

            # --- Reabre e preenche métricas básicas (usa agora os Numeros Sorteados já preenchidos) ---
            try:
                wb = load_workbook(excel_file_path)
                ws_mv = wb[ABA_MINHAS_VISOES]

                new_row_idx = new_row_idx or ws_mv.max_row
                col_idx = {cell.value: idx+1 for idx, cell in enumerate(ws_mv[1])}

                chute_cell = ws_mv.cell(row=new_row_idx, column=col_idx.get("Meu Chute")).value
                sorteados_cell = ws_mv.cell(row=new_row_idx, column=col_idx.get("Numeros Sorteados")).value

                metrics = self._compute_basic_metrics(chute_cell, sorteados_cell)
                for k, v in metrics.items():
                    if k in col_idx:
                        ws_mv.cell(row=new_row_idx, column=col_idx[k], value=v)

                wb.save(excel_file_path)
                wb.close()
            except Exception as _e:
                logging.warning("Falha ao calcular métricas básicas no chute: %s", _e)

            messagebox.showinfo("Sucesso", "Seu chute foi salvo com sucesso no Excel!")
            self.update_log(f"Chute '{chute_str}' salvo com técnicas: {', '.join(selected_nomes_tecnicas)} no Excel.")

            # --- Ajusta formatação Excel (em background leve) ---
            threading.Thread(
                target=lambda: (time.sleep(0.5), ajustar_formatacao_excel(ARQUIVO_EXCEL_PRINCIPAL)),
                daemon=True
            ).start()

            # --- Dispara análise ---
            try:
                payload = {'data_alvo': data_alvo_str, 'chute': chute_numbers}
                self._trigger_analysis(payload=payload, modo=0)
            except Exception as e:
                logging.exception("Erro ao iniciar thread de análise: %s", e)

        except Exception as e:
            logging.exception("Erro ao salvar chute: %s", e)
            try:
                messagebox.showerror("Erro", f"Ocorreu um erro ao salvar o chute: {e}")
            except Exception:
                pass






    def _generate_ai_guess(self):
        """
        Gera um chute 'AI' de 6 números únicos (1..60).
        Regra: aproveita até 3 números já selecionados na matriz, se existirem.
        Preenche o campo de chute e aciona a validação automaticamente.
        """
        try:
            base = set(range(1, 61))
            pick = []

            if self.selected_numbers_ordered:
                current_selected_nums = [item['number'] for item in self.selected_numbers_ordered]
                take = min(3, len(current_selected_nums))
                if take > 0:
                    pick.extend(random.sample(current_selected_nums, take))
                    base -= set(pick)

            remaining = 6 - len(pick)
            if remaining > 0:
                pick.extend(random.sample(sorted(list(base)), remaining))

            guess_numbers = sorted(pick)
            guess_str = ", ".join(map(str, guess_numbers))

            if hasattr(self, "chute_text_var"):
                self.chute_text_var.set(guess_str)
            elif hasattr(self, "chute_entry"):
                self.chute_entry.delete(0, tk.END)
                self.chute_entry.insert(0, guess_str)

            if hasattr(self, "update_log"):
                self.update_log(f"Chute AI gerado: {guess_str}")
            try:
                messagebox.showinfo("Chute AI", f"Chute sugerido: {guess_str}")
            except Exception:
                pass

        except Exception as e:
            logging.error(f"Erro ao gerar chute AI: {e}")
            try:
                messagebox.showerror("Erro", f"Não foi possível gerar o chute AI: {e}")
            except Exception:
                pass

    def _center_child(self, child: tk.Toplevel):
        """Centraliza a janela filha em relação à janela principal."""
        child.update_idletasks()
        x = self.winfo_x() + (self.winfo_width() // 2) - (child.winfo_width() // 2)
        y = self.winfo_y() + (self.winfo_height() // 2) - (child.winfo_height() // 2)
        child.geometry(f"+{x}+{y}")

    def _open_estrategias_rastreio(self):
        """Abre a tela de Gerenciamento de Estratégias de Rastreio como modal, centralizada."""
        self.update_log("Abrindo tela de Gerenciamento de Estratégias de Rastreio...")

        if hasattr(self, "estrategias_rastreio_window"):
            try:
                if self.estrategias_rastreio_window.winfo_exists():
                    self.estrategias_rastreio_window.lift()
                    self.estrategias_rastreio_window.focus_force()
                    self.update_log("Tela de Estratégias já aberta, focando nela.")
                    return
            except Exception as e:
                logging.warning(f"Erro ao verificar janela de estratégias existente: {e}. Tentando recriar.")
                self.estrategias_rastreio_window = None

        try:
            historical_data_for_parser = None
            saida_tratada_path = os.path.join("dados_processados", "saida_tratada.xlsx")
            if os.path.exists(saida_tratada_path) and os.path.getsize(saida_tratada_path) > 0:
                try:
                    historical_data_for_parser = pd.read_excel(saida_tratada_path, engine='openpyxl')
                    if 'numbers' in historical_data_for_parser.columns:
                        historical_data_for_parser['numbers'] = historical_data_for_parser['numbers'].apply(
                            lambda x: json.loads(x) if isinstance(x, str) else x
                        )
                    self.update_log("Dados históricos carregados para a tela de Estratégias.")
                except Exception as e:
                    logging.error(f"Erro ao carregar saida_tratada.xlsx para parser na tela de Estratégias: {e}")
                    historical_data_for_parser = None

            self.estrategias_rastreio_window = EstrategiasRastreioApp(master=self)
            self.estrategias_rastreio_window.transient(self)

            self._center_child(self.estrategias_rastreio_window)

            if hasattr(self.estrategias_rastreio_window, 'strategy_engine'):
                self.estrategias_rastreio_window.strategy_engine.historical_data = historical_data_for_parser
                self.update_log("Dados históricos passados para o StrategyEngine da tela de Estratégias.")
            else:
                logging.warning("A instância de EstrategiasRastreioApp não possui 'strategy_engine'. Dados históricos não foram passados.")

            self.estrategias_rastreio_window.grab_set()
            self.wait_window(self.estrategias_rastreio_window)

            self.update_log("Tela de Estratégias fechada. Recarregando lista de técnicas ativas...")
            self.refresh_strategies_list()

        except Exception as e:
            logging.exception("Falha ao abrir a tela de Estratégias. Verifique o console para mais detalhes.")
            messagebox.showerror("Erro", f"Não foi possível abrir a tela de Estratégias:\n{e}")

    def _open_analise_ai(self):
        """Abre a tela de Análise AI como modal, centralizada."""
        self.update_log("Abrindo tela de Análise AI...")

        if hasattr(self, "analise_ai_window"):
            try:
                if self.analise_ai_window.winfo_exists():
                    self.analise_ai_window.lift()
                    self.analise_ai_window.focus_force()
                    self.update_log("Tela de Análise AI já aberta, focando nela.")
                    return
            except Exception as e:
                logging.warning(f"Erro ao verificar janela de Análise AI existente: {e}. Tentando recriar.")
                self.analise_ai_window = None
        
            try:
                self.analise_ai_window = AnaliseModularApp(master=self)   # era Tela_IA_psiquica(...)
                self.analise_ai_window.transient(self)
                self._center_child(self.analise_ai_window)                 # já existe na classe
                self.analise_ai_window.grab_set()
                self.wait_window(self.analise_ai_window)
                self.update_log("Tela de Análise AI fechada.")
            except Exception as e:
                logging.exception("Falha ao abrir a tela de Análise AI.")
                messagebox.showerror("Erro", f"Não foi possível abrir a tela de Análise AI:\n{e}")
   



    def _open_historico_jogos(self):
        """Abre a tela de Histórico de Jogos como modal, centralizada."""
        self.update_log("Abrindo tela de Histórico de Jogos...")

        if hasattr(self, "historico_jogos_window"):
            try:
                if self.historico_jogos_window.winfo_exists():
                    self.historico_jogos_window.lift()
                    self.historico_jogos_window.focus_force()
                    self.update_log("Tela de Histórico de Jogos já aberta, focando nela.")
                    return
            except Exception as e:
                logging.warning(f"Erro ao verificar janela de histórico de jogos existente: {e}. Tentando recriar.")
                self.historico_jogos_window = None

        try:
            # Carregar os dados do Excel para passar para a tela de histórico
            excel_file_path = ARQUIVO_EXCEL_PRINCIPAL

            df_visoes_data = pd.DataFrame()
            df_hist_data = pd.DataFrame()

            if os.path.exists(excel_file_path) and os.path.getsize(excel_file_path) > 0:
                try:
                    df_visoes_data = pd.read_excel(
                        excel_file_path,
                        sheet_name=ABA_MINHAS_VISOES,
                        engine="openpyxl"
                    )
                    self.update_log(f"Dados da aba '{ABA_MINHAS_VISOES}' carregados para a tela de Histórico de Jogos.")
                except Exception as e:
                    logging.error(f"Erro ao carregar dados da aba '{ABA_MINHAS_VISOES}': {e}")

                try:
                    df_hist_data = pd.read_excel(
                        excel_file_path,
                        sheet_name=ABA_HISTORICO_JOGOS,
                        engine="openpyxl"
                    )
                    self.update_log(f"Dados da aba '{ABA_HISTORICO_JOGOS}' carregados para a tela de Histórico de Jogos.")
                except Exception as e:
                    logging.warning(f"Aba '{ABA_HISTORICO_JOGOS}' indisponível: {e}")

            # Criar a janela de histórico passando os dois DataFrames corretos
            self.historico_jogos_window = HistoricoJogosApp(
                master=self,
                df_visoes=df_visoes_data,
                df_hist=df_hist_data
            )
            self.historico_jogos_window.transient(self)
            self._center_child(self.historico_jogos_window)
            self.historico_jogos_window.grab_set()
            self.wait_window(self.historico_jogos_window)
            self.update_log("Tela de Histórico de Jogos fechada.")

        except Exception as e:
            logging.exception("Falha ao abrir a tela de Histórico de Jogos. Verifique o console para mais detalhes.")
            messagebox.showerror("Erro", f"Não foi possível abrir a tela de Histórico de Jogos:\n{e}")








    def _verificar_e_marcar_numeros(self, *args):
        """
        Verifica o conteúdo do campo 'Números selecionados' e atualiza a matriz.
        - Valida se são números entre 1 e 60.
        - Aceita separadores variados.
        - Marca os números válidos na matriz.
        - Desmarca os números que não estão mais na lista.
        """
        #altere o início de _verificar_e_marcar_numeros para retornar imediatamente quando a flag estiver ativa:
        if getattr(self, "_suppress_verification", False):
            return

    

        raw_text = self.selected_numbers_entry_var.get()
        
        # # Se o campo estiver vazio, desmarca tudo
        # if not raw_text:
        #     self._clear_markings()
        #     return
            
        # Regex para encontrar números, permitindo vários separadores
        numbers_found = re.findall(r'\b\d+\b', raw_text)
        
        valid_numbers_from_input = set()
        
        for num_str in numbers_found:
            try:
                num = int(num_str)
                if 1 <= num <= 60:
                    valid_numbers_from_input.add(num)
            except ValueError:
                continue
                
        # Identifica os números que DEVEM ser marcados e os que DEVEM ser desmarcados
        current_selected = {item['number'] for item in self.selected_numbers_ordered}
        
        numbers_to_mark = valid_numbers_from_input - current_selected
        numbers_to_unmark = current_selected - valid_numbers_from_input

        # Desmarca os números que não estão mais no campo de entrada
        for num in numbers_to_unmark:
            self.selected_numbers_ordered = [item for item in self.selected_numbers_ordered if item['number'] != num]
            self._update_number_display_on_canvas(num)

        # Marca os novos números
        for num in numbers_to_mark:
            self.selected_numbers_ordered.append({'number': num, 'color': self.current_marking_color, 'time_elapsed': 0})
            self._update_number_display_on_canvas(num)
            
        # Re-ordena a lista para manter a consistência
        self.selected_numbers_ordered.sort(key=lambda x: x['number'])

    
    def importar_dados_historico(self):
        """
        Importa dados da planilha 'saida_tratada.xlsx' para a aba 'HistoricoJogos',
        adicionando apenas novos registros para evitar duplicidade.

        Depois da importação:
        - Preenche buracos (concursos apagados no destino) com dados da origem.
        - Corrige divergências de Concurso+Data (linha inteira substituída pela origem).
        - Remove duplicados e linhas vazias.
        - Ordena os concursos.
        - Garante data formatada como dd/mm/yyyy no Excel.
        - Ajusta automaticamente a largura das colunas.
        """
        import os
        import logging
        import pandas as pd
        from openpyxl import load_workbook
        from openpyxl.utils import get_column_letter

        try:
            caminho_fonte = os.path.join("dados_sena", "saida_tratada.xlsx")
            caminho_destino = ARQUIVO_EXCEL_PRINCIPAL

            if not os.path.exists(caminho_fonte):
                logging.warning(f"Arquivo de origem '{caminho_fonte}' não encontrado. A importação de dados não será realizada.")
                return

            if not os.path.exists(caminho_destino):
                logging.error(f"Arquivo de destino '{caminho_destino}' não encontrado. Ele deveria ter sido criado antes.")
                return

            # --- PARTE 1: Importação "original" (append novos concursos) ---
            wb_destino = load_workbook(caminho_destino)
            ws_destino = wb_destino[ABA_HISTORICO_JOGOS]

            logging.info("Iniciando a importação de novos dados para 'HistoricoJogos'...")

            concursos_existentes = set()
            for row in ws_destino.iter_rows(min_row=2, min_col=1, max_col=1, values_only=True):
                val = row[0]
                if val is None:
                    continue
                try:
                    concursos_existentes.add(int(val))
                except Exception:
                    continue

            wb_origem = load_workbook(caminho_fonte, read_only=True)
            ws_origem = wb_origem['MegasenaEpreCal']

            colunas_interesse = [
                "Concurso", "Data Sorteio", "Números Sorteados", "Números Pares",
                "Números Ímpares", "Números Primos", "Repetidos no Concurso Anterior",
                "Soma dos Números", "Média Aritmética", "Desvio Padrão", "Múltiplos de 3",
                "Números de Fibonacci", "Números Triangulares", "Números na Moldura", "Números no Centro"
            ]
            cabecalhos = [cell.value for cell in ws_origem[1]]
            indices_colunas = {coluna: cabecalhos.index(coluna) + 1 for coluna in colunas_interesse}

            novos_adicionados = 0
            for linha in ws_origem.iter_rows(min_row=2):
                raw = linha[indices_colunas['Concurso'] - 1].value
                if raw is None:
                    continue
                try:
                    concurso_novo = int(raw)
                except Exception:
                    try:
                        concurso_novo = int(float(raw))
                    except Exception:
                        continue

                if concurso_novo not in concursos_existentes:
                    dados_linha = [linha[indices_colunas[coluna]-1].value for coluna in colunas_interesse]
                    ws_destino.append(dados_linha)
                    concursos_existentes.add(concurso_novo)
                    novos_adicionados += 1

            if novos_adicionados > 0:
                wb_destino.save(caminho_destino)
                logging.info(f"{novos_adicionados} novos concursos adicionados.")
            else:
                logging.info("Nenhum novo concurso encontrado. Nada a importar.")

            # --- PARTE 2: Correção/sincronização robusta ---
            logging.info("Rodando fase de correção/sincronização...")

            colunas = colunas_interesse

            def ensure_cols(df):
                for c in colunas:
                    if c not in df.columns:
                        df[c] = pd.NA
                return df[colunas].copy()

            def norm_concurso(s):
                return pd.to_numeric(s, errors="coerce").astype("Int64")

            def norm_data(s):
                return pd.to_datetime(s, errors="coerce", dayfirst=True)

            # origem
            df_ori = pd.read_excel(caminho_fonte, sheet_name="MegasenaEpreCal", engine="openpyxl")
            df_ori = ensure_cols(df_ori)
            df_ori["Concurso"] = norm_concurso(df_ori["Concurso"])
            df_ori["Data Sorteio"] = norm_data(df_ori["Data Sorteio"])
            df_ori = df_ori.dropna(subset=["Concurso"])
            df_ori = df_ori.drop_duplicates(subset=["Concurso"], keep="first")
            df_ori = df_ori.sort_values("Concurso").reset_index(drop=True)
            ori_rows = {int(r["Concurso"]): r for _, r in df_ori.iterrows()}

            # destino
            df_dst = pd.read_excel(caminho_destino, sheet_name=ABA_HISTORICO_JOGOS, engine="openpyxl")
            df_dst = ensure_cols(df_dst)
            df_dst["Concurso"] = norm_concurso(df_dst["Concurso"])
            df_dst["Data Sorteio"] = norm_data(df_dst["Data Sorteio"])
            df_dst = df_dst.dropna(subset=["Concurso"])
            df_dst = df_dst.drop_duplicates(subset=["Concurso"], keep="first")
            dst_rows = {int(r["Concurso"]): r for _, r in df_dst.iterrows() if pd.notna(r["Concurso"])}

            linhas = []
            mantidos = 0
            inseridos = 0
            corrigidos = 0
            for conc in df_ori["Concurso"].dropna().astype(int).tolist():
                row_ori = ori_rows[conc]
                if conc in dst_rows:
                    row_dst = dst_rows[conc]
                    d_ori = pd.to_datetime(row_ori["Data Sorteio"], errors="coerce", dayfirst=True)
                    d_dst = pd.to_datetime(row_dst["Data Sorteio"], errors="coerce", dayfirst=True)
                    if pd.isna(d_ori) or pd.isna(d_dst) or d_ori.normalize() != d_dst.normalize():
                        linhas.append(row_ori)
                        corrigidos += 1
                    else:
                        linhas.append(row_dst)
                        mantidos += 1
                else:
                    linhas.append(row_ori)
                    inseridos += 1

            df_final = pd.DataFrame(linhas, columns=colunas)
            df_final["Concurso"] = norm_concurso(df_final["Concurso"])
            df_final["Data Sorteio"] = norm_data(df_final["Data Sorteio"])
            df_final = df_final.dropna(subset=["Concurso"])
            df_final = df_final.drop_duplicates(subset=["Concurso"], keep="first")
            df_final = df_final.sort_values("Concurso").reset_index(drop=True)

            # --- salvar e formatar ---
            with pd.ExcelWriter(caminho_destino, engine="openpyxl", mode="a", if_sheet_exists="replace") as writer:
                df_final.to_excel(writer, sheet_name=ABA_HISTORICO_JOGOS, index=False)
                ws = writer.sheets[ABA_HISTORICO_JOGOS]

                # formata data
                col_idx = df_final.columns.get_loc("Data Sorteio") + 1
                for cell in ws.iter_rows(min_row=2, max_row=ws.max_row, min_col=col_idx, max_col=col_idx):
                    cell[0].number_format = "dd/mm/yyyy"

                # autoajuste largura colunas
                for col_idx, col_name in enumerate(df_final.columns, 1):
                    max_len = max(
                        (len(str(cell[0].value)) if cell[0].value is not None else 0)
                        for cell in ws.iter_rows(min_row=1, max_row=ws.max_row, min_col=col_idx, max_col=col_idx)
                    )
                    adjusted = max(max_len + 2, len(col_name) + 2)
                    ws.column_dimensions[get_column_letter(col_idx)].width = adjusted

            # autoajuste largura colunas considerando sempre o cabeçalho
            for col_idx, col_name in enumerate(df_final.columns, 1):
                max_len = len(str(col_name))  # começa pelo cabeçalho
                for cell in ws.iter_rows(min_row=2, max_row=ws.max_row, min_col=col_idx, max_col=col_idx):
                    val = cell[0].value
                    if val is None:
                        continue
                    if isinstance(val, (int, float)):
                        length = len(str(val))
                    elif isinstance(val, pd.Timestamp):  # datas
                        length = 10  # dd/mm/yyyy
                    else:
                        length = len(str(val))
                    if length > max_len:
                        max_len = length
                ws.column_dimensions[get_column_letter(col_idx)].width = max_len + 2

            logging.info(
                f"Correção concluída. Mantidos: {mantidos} | Inseridos: {inseridos} | Corrigidos: {corrigidos} | Total final: {len(df_final)}"
            )

        except Exception as e:
            logging.error(f"Ocorreu um erro durante a importação de dados: {e}")










    def garantir_arquivo_excel_e_abas_existem(self):
        """
        Verifica se o arquivo Excel principal existe e cria as abas necessárias se não existirem.
        As abas já definidas no código do usuário serão utilizadas.
        """
        excel_file_path = ARQUIVO_EXCEL_PRINCIPAL
        os.makedirs(os.path.dirname(excel_file_path), exist_ok=True)
        
        sheets_to_create = {
            ABA_MINHAS_VISOES: COLUMNS_MINHAS_VISOES,
            ABA_HISTORICO_JOGOS: COLUMNS_HISTORICO_JOGOS,
            "Formulas": COLUMNS_ESTRATEGIAS,  # Use o nome que o usuário solicitou e a constante de colunas
            ABA_ANALISE_AI: COLUMNS_ANALISE_AI,
            "LogicasAI": ['Nome_Logica', 'Descricao_Logica', 'Regra_Calculo', 'Ativa']
        }

        # Carrega o arquivo se ele existir, caso contrário cria um novo.
        if os.path.exists(excel_file_path):
            try:
                workbook = load_workbook(excel_file_path)
                logging.info(f"Arquivo Excel encontrado: {excel_file_path}. Verificando as abas...")
            except Exception as e:
                logging.error(f"Erro ao abrir o arquivo Excel existente: {e}. Criando novo arquivo.")
                workbook = Workbook()
                if 'Sheet' in workbook.sheetnames:
                    workbook.remove(workbook['Sheet'])
        else:
            logging.info(f"Arquivo Excel não encontrado: {excel_file_path}. Criando novo arquivo...")
            workbook = Workbook()
            if 'Sheet' in workbook.sheetnames:
                workbook.remove(workbook['Sheet'])

        for sheet_name, columns in sheets_to_create.items():
            if sheet_name not in workbook.sheetnames:
                logging.info(f"Aba '{sheet_name}' não encontrada. Criando e adicionando cabeçalhos.")
                sheet = workbook.create_sheet(title=sheet_name)
                sheet.append(columns)
                
        try:
            workbook.save(excel_file_path)
            logging.info(f"Arquivo Excel '{excel_file_path}' criado/atualizado com sucesso.")
        except Exception as e:
            logging.error(f"Erro ao salvar o arquivo Excel: {e}")


    def _open_excel(self):
        excel_file_path = ARQUIVO_EXCEL_PRINCIPAL
        if not os.path.exists(excel_file_path):
            # [AJUSTE definido com o Doug] em vez de so avisar, CRIA o Excel
            # base desta tela (onde os chutes sao salvos) e abre em seguida.
            try:
                os.makedirs(os.path.dirname(excel_file_path) or ".", exist_ok=True)
                from openpyxl import Workbook
                _wb = Workbook(); _ws = _wb.active; _ws.title = "Chutes"
                _ws.append(["data", "concurso_alvo", "tecnica", "numeros", "descricao"])
                _wb.save(excel_file_path)
                self.update_log(f"Excel base criado: {excel_file_path}")
            except Exception as _e:
                messagebox.showwarning("Arquivo Não Encontrado",
                    f"O arquivo Excel '{excel_file_path}' não existe e não pude criar: {_e}")
                return

        try:
            if platform.system() == "Windows":
                os.startfile(excel_file_path)
            elif platform.system() == "Darwin":
                subprocess.Popen(["open", excel_file_path])
            else:
                subprocess.Popen(["xdg-open", excel_file_path])
            self.update_log(f"Tentando abrir Excel: {excel_file_path}")
        except Exception as e:
            messagebox.showerror("Erro ao Abrir Excel", f"Não foi possível abrir o arquivo Excel. Erro: {e}")
            logging.error(f"Erro ao tentar abrir Excel: {e}")

    def _open_analise_cruzamento(self):
        """[NOVO] Analise AI de verdade: cruza MEUS chutes com as 16
        tecnicas do projeto (abre o v2 direto na aba ANALISE IA)."""
        try:
            import sys as _s, os as _os
            _lab = _os.path.dirname(_os.path.abspath(__file__))
            if _lab not in _s.path:
                _s.path.insert(0, _lab)
            from lab_esoterico_v2 import LabEsotericoV2
            w = LabEsotericoV2(self)
            try:
                for ch in w.winfo_children():
                    if ch.winfo_class() == 'TNotebook':
                        ch.select(1)
                        break
            except Exception:
                pass
            self.update_log("Analise AI (cruzamento) aberta.")
        except Exception as e:
            messagebox.showerror("Analise AI", f"Indisponivel: {e}")

    def _open_chute_final(self):
        try:
            import sys as _s, os as _os
            _lab = _os.path.dirname(_os.path.abspath(__file__))
            if _lab not in _s.path:
                _s.path.insert(0, _lab)
            from painel_chute_final import PainelChuteFinal
            PainelChuteFinal(self)
            self.update_log("Painel CHUTE FINAL aberto.")
        except Exception as e:
            messagebox.showerror("CHUTE FINAL", f"Indisponivel: {e}")

    def _run_pipeline_completo(self):
        """PIPELINE ÚNICO (DNA→micro→especialistas→pesos→funil→Otimizador→ILP→
        Fechamento→SUPER IA→PAR→CHUTE_FINAL.xlsx→painel). Thread p/ não travar UI."""
        import threading

        def _worker():
            try:
                import sys as _s, os as _os
                _lab = _os.path.dirname(_os.path.abspath(__file__))
                if _lab not in _s.path:
                    _s.path.insert(0, _lab)
                from pipeline_lab import PipelineLAB
                self.update_log("🚀 Pipeline iniciado — fluxo único automático…")
                pipe = PipelineLAB(log_fn=self.update_log)
                caminho = pipe.gerar_chutes()
                self.update_log(f"✓ CHUTE_FINAL gerado: {_os.path.basename(caminho)}")
                try:
                    from painel_chute_final import PainelChuteFinal
                    self.after(0, lambda: PainelChuteFinal(self))
                except Exception:
                    pass
                self.after(0, lambda: messagebox.showinfo(
                    "Pipeline", f"Pipeline completo!\n\n{_os.path.basename(caminho)}"))
            except Exception as e:
                import traceback
                traceback.print_exc()
                self.after(0, lambda: messagebox.showerror("Pipeline", f"Falhou: {e}"))

        threading.Thread(target=_worker, daemon=True).start()

    def _open_lab_evolucao(self):
        """LABORATÓRIO DE EVOLUÇÃO — ambiente de pesquisa (8 agentes). Separado
        do pipeline principal; não substitui técnicas oficiais."""
        import threading

        def _worker():
            try:
                import sys as _s, os as _os
                _lab = _os.path.dirname(_os.path.abspath(__file__))
                if _lab not in _s.path:
                    _s.path.insert(0, _lab)
                import dna_core
                from laboratorio_evolucao import LaboratorioEvolucao
                self.update_log("🧪 Laboratório de Evolução — rodando ciclo…")
                m = dna_core.MotorDNA()
                lab = LaboratorioEvolucao(dna_core.BASE, m, log_fn=self.update_log)
                r = lab.rodar_ciclo()
                msg = (f"Ciclo completo!\n\nInventadas: {r['inventadas']}\n"
                       f"Aprovadas: {r['aprovadas']}\nRejeitadas: {r['rejeitadas']}\n"
                       f"Descendentes: {r['descendentes']} (geração {r['geracao']})\n"
                       f"Museu: {r['total_museu']} técnicas (nada apagado)")
                self.after(0, lambda: messagebox.showinfo("Laboratório de Evolução", msg))
            except Exception as e:
                import traceback
                traceback.print_exc()
                self.after(0, lambda: messagebox.showerror("Lab Evolução", f"Falhou: {e}"))

        threading.Thread(target=_worker, daemon=True).start()

    def _carregar_jogos_reais(self, limite=400):
        """dados reais do histórico para as telas visuais."""
        import sys as _s, os as _os
        _lab = _os.path.dirname(_os.path.abspath(__file__))
        if _lab not in _s.path:
            _s.path.insert(0, _lab)
        from telas_web import carregar_jogos
        return carregar_jogos(limite)

    def _open_animation_window(self):
        """3️⃣ VISUALIZAÇÃO / ANIMAÇÃO — a tela original COMPLETA (opções visuais,
        ferramentas de marcação, hipóteses/tags, salvar padrões, exportar p/ IA,
        relatório HTML, feedback) + o painel MATRIZ VIVA somado: 14 formatos,
        11 ordens das dezenas, ondulações que se cruzam com nós de encontro,
        memória de até 30 jogos e até 6 concursos simultâneos em cores."""
        try:
            import sys as _s, os as _os
            _lab = _os.path.dirname(_os.path.abspath(__file__))
            if _lab not in _s.path:
                _s.path.insert(0, _lab)
            from animation_window import AnimationWindow
            if hasattr(self, "_anim_win"):
                try:
                    if self._anim_win.winfo_exists():
                        self._anim_win.lift(); self._anim_win.focus_force()
                        return
                except Exception:
                    pass
            self._anim_win = AnimationWindow(master=self, parent_app=self)
            self.update_log("Animação aberta (tela original + Matriz Viva).")
        except Exception as e:
            import traceback
            traceback.print_exc()
            messagebox.showerror("Visualização", f"Não foi possível abrir: {e}")

    def _open_matriz_viva_full(self):
        """tela Matriz Viva em tela cheia (a versão do site, PIL) — alternativa."""
        try:
            import sys as _s, os as _os
            _lab = _os.path.dirname(_os.path.abspath(__file__))
            if _lab not in _s.path:
                _s.path.insert(0, _lab)
            import matriz_viva_tela
            if not matriz_viva_tela.TEM_PIL:
                messagebox.showwarning("Matriz Viva", "Precisa do Pillow:\n\npip install pillow")
                return
            jogos = self._carregar_jogos_reais(400)
            matriz_viva_tela.abrir(self, jogos=jogos)
        except Exception as e:
            messagebox.showerror("Matriz Viva", f"Não foi possível abrir: {e}")

    def _abrir_saida_final(self):
        """Gera (se preciso) e abre o SAIDA_FINAL.xlsx — o único arquivo que importa."""
        import threading

        def _worker():
            try:
                import sys as _s, os as _os, subprocess, platform
                _lab = _os.path.dirname(_os.path.abspath(__file__))
                if _lab not in _s.path:
                    _s.path.insert(0, _lab)
                from saida_final import gerar as gerar_saida
                base = _os.path.dirname(_os.path.dirname(_lab))
                self.update_log("Montando SAIDA_FINAL.xlsx…")
                info = gerar_saida(base)
                p = info["saida"]
                self.update_log(f"✓ SAIDA_FINAL: {info['jogos']} jogos (alvo {info['alvo']}) "
                                f"| {info['arquivados']} Excel arquivados em Resultado/EXCEL/")
                if not info.get("valido"):
                    self.update_log("⚠ o alvo já saiu — rode 1️⃣ GERAR CHUTES p/ o próximo")
                # abre no programa padrão
                if platform.system() == "Windows":
                    _os.startfile(p)
                elif platform.system() == "Darwin":
                    subprocess.call(["open", p])
                else:
                    subprocess.call(["xdg-open", p])
            except Exception as e:
                import traceback
                traceback.print_exc()
                self.after(0, lambda: messagebox.showerror("Saída final", f"Erro: {e}"))

        threading.Thread(target=_worker, daemon=True).start()

    def _open_matriz_viva(self):
        """MATRIZ VIVA — ondulações que se cruzam, formatos (hexagonal, pirâmide),
        ordem alterável, N jogos simultâneos em cores. Abre no navegador."""
        self._abrir_tela_web("matriz", "Matriz Viva")

    def _open_mandala_web(self):
        """MANDALA HIPNÓTICA — mandala central + números + fundo caleidoscópico,
        indução theta/BPM, presets de transe. Abre no navegador."""
        self._abrir_tela_web("mandala", "Mandala Hipnótica")

    def _abrir_tela_web(self, tela, nome):
        import threading

        def _worker():
            try:
                import sys as _s, os as _os
                _lab = _os.path.dirname(_os.path.abspath(__file__))
                if _lab not in _s.path:
                    _s.path.insert(0, _lab)
                import telas_web
                self.update_log(f"Gerando {nome} com os dados reais…")
                caminho = telas_web.gerar(tela, limite=500, abrir=True)
                self.update_log(f"✓ {nome} aberta no navegador: {_os.path.basename(caminho)}")
            except Exception as e:
                import traceback
                traceback.print_exc()
                self.after(0, lambda: messagebox.showerror(nome, f"Não foi possível abrir: {e}"))

        threading.Thread(target=_worker, daemon=True).start()

    def _open_mandala_nova(self):
        """🌀 MANDALA HIPNÓTICA — a tela que aprovamos no site, agora nativa:
        anéis independentes (desenho, giro, sentido, distorção e ❄ congelar por
        camada), 36 estilos prontos, caleidoscópio real (cunha de espelhos) com
        o fundo REFLETINDO a mandala central, sucção/túnel, indução theta + BPM,
        presets de transe e números do concurso. Painel recolhível (☰ / Tab)."""
        try:
            import sys as _s, os as _os
            _lab = _os.path.dirname(_os.path.abspath(__file__))
            if _lab not in _s.path:
                _s.path.insert(0, _lab)
            import mandala_tela
            if not mandala_tela.TEM_PIL:
                messagebox.showwarning(
                    "Mandala",
                    "Esta tela precisa do Pillow.\n\npip install pillow")
                return
            try:
                jogos = self._carregar_jogos_reais(300)
            except Exception:
                jogos = []
            mandala_tela.abrir(self, jogos=jogos)
            self.update_log("Mandala Hipnótica aberta (anéis + caleidoscópio).")
        except Exception as e:
            import traceback
            traceback.print_exc()
            messagebox.showerror("MANDALA", f"Indisponível: {e}")

    def _open_mandala_antiga(self):
        """a mandala tkinter original (fica disponível como alternativa)."""
        try:
            import sys as _s, os as _os
            _lab = _os.path.dirname(_os.path.abspath(__file__))
            if _lab not in _s.path:
                _s.path.insert(0, _lab)
            from mandala_transe import MandalaTranse
            MandalaTranse(self)
        except Exception as e:
            messagebox.showerror("MANDALA", f"Indisponivel: {e}")

    def _open_treino_v2(self):
        """[NOVO] Treino v2 (flash/grupos/ordem) + Analise IA (zonas, lua, cruzamento)."""
        try:
            import sys as _s, os as _os
            _lab = _os.path.dirname(_os.path.abspath(__file__))
            if _lab not in _s.path:
                _s.path.insert(0, _lab)
            from lab_esoterico_v2 import LabEsotericoV2
            LabEsotericoV2(self)
            self.update_log("Treino/Analise v2 aberto.")
        except Exception as e:
            messagebox.showerror("LAB v2", f"Indisponivel: {e}")

    def update_log(self, text: str):
        """
        Adiciona uma linha no painel de logs (se existir), além de logar pelo logging.
        """
        logging.info(text)
        if self.log_text_widget:
            try:
                self.log_text_widget.config(state='normal')
                self.log_text_widget.insert(tk.END, text + '\n')
                self.log_text_widget.see(tk.END)
                self.log_text_widget.config(state='disabled')
            except Exception:
                pass

  
    def _on_closing(self):
        """
        Finalização segura da aplicação principal.
        
        - Cancela animações pendentes.
        - Interrompe threads de animação ativas.
        - Usa self.quit() para fechar a janela sem causar AttributeError.
        """
        try:
            # 🔄 Cancela animações pendentes
            # Esta parte do código é crucial para evitar que o Tkinter
            # tente executar comandos em uma janela que já está fechando.
            if hasattr(self, '_animation_job_id') and self._animation_job_id is not None:
                try:
                    self.after_cancel(self._animation_job_id)
                    logging.info("✅ Animação pendente cancelada com sucesso.")
                except Exception as e:
                    logging.warning(f"⚠️ Falha ao cancelar animação pendente: {e}")
                finally:
                    self._animation_job_id = None

            # 🔄 Finaliza thread de animação, se existir
            # Garante que as threads secundárias sejam encerradas corretamente
            # antes do programa principal fechar. Isso previne erros ou processos zumbis.
            if hasattr(self, "animation_thread") and self.animation_thread:
                if self.animation_thread.is_alive():
                    self.stop_animation_flag.set()
                    try:
                        self.animation_thread.join(timeout=2)
                        if self.animation_thread.is_alive():
                            logging.warning("⚠️ Thread de animação ainda ativa após join().")
                    except Exception as e:
                        logging.warning(f"⚠️ Erro ao finalizar thread de animação: {e}")

            # 🔧 Atualiza o log e encerra a aplicação de forma segura
            self.update_log("Aplicação Laboratório de Palpites Esotérico encerrada com segurança.")
            
            # 💡 CORREÇÃO PRINCIPAL:
            # Substitui self.destroy() por self.quit().
            # self.quit() encerra o loop principal da aplicação de forma limpa,
            # o que evita o erro `AttributeError: 'NoneType'`.
            # [FIX] self.quit() matava o mainloop INTEIRO (fechava o projeto!).
            # Agora: fecha SO esta janela e restaura a principal.
            try:
                if self.master is not None:
                    self.master.deiconify()
                    self.master.lift()
            except Exception:
                pass
            self.destroy()

        except Exception as e:
            logging.error(f"Erro no fechamento da aplicação: {e}", exc_info=True)
            





    def _on_save_selected_numbers(self):
        """
        Handler do botão "Salvar Números".

        - Monta um dicionário (new_row) com os dados da tela.
        - Normaliza as datas para formato 'YYYY-MM-DD'.
        - Salva em 'MinhasVisoes' do Excel principal (usando _save_selected_numbers).
        - Preenche automaticamente Concurso/Numeros Sorteados se achar a data em HistoricoJogos.
        - Adiciona a técnica usada na sessão atual (sem duplicados).
        - Executa sincronização automática após salvar.
        """
        import logging
        import tkinter as tk
        from tkinter import messagebox

        try:
            # 1) Monta a linha com os dados atuais da tela
            new_row = {
                "Data Alvo": self.data_alvo_entry.get(),
                "Meu Chute": self.chute_entry.get(),
                "Meus Numeros": self.selected_numbers_entry.get(),
                "Nome Tecnica": self.nome_tecnica_entry.get(),
                "Data Feito": self.data_feito_entry.get(),
                "Descricao Tecnica": self.descricao_tecnica_text.get("1.0", tk.END).strip(),
                "Ordem Tecnicas Aplicadas": "",
                "Detalhes Numeros Marcados": str(getattr(self, "selected_numbers_ordered", [])),
                "Formato Matriz": self.matrix_format_var.get() if hasattr(self, "matrix_format_var") else "",
            }

            # 2) Normaliza as datas antes de persistir
            for k in ("Data Alvo", "Data Feito"):
                if k in new_row and new_row[k]:
                    normed = self._norm_date_to_str(new_row[k])
                    if normed:
                        new_row[k] = normed
                    else:
                        logging.warning(f"Data inválida descartada no campo '{k}'. Valor original: {new_row[k]}")

            # 3) Salva no Excel (aba MinhasVisoes)
            self.excel_path = ARQUIVO_EXCEL_PRINCIPAL
            new_row_index = self._save_selected_numbers(self.excel_path, new_row)
            logging.info(f"[OK] Jogo salvo em MinhasVisoes (linha {new_row_index}): {new_row}")

            # 4) Adiciona a técnica na sessão e atualiza lista (sem duplicar)
            nome_tecnica = new_row.get("Nome Tecnica", "").strip()
            if nome_tecnica:
                if not hasattr(self, "session_nomes_tecnicas"):
                    self.session_nomes_tecnicas = []
                if nome_tecnica not in self.session_nomes_tecnicas:
                    self.session_nomes_tecnicas.append(nome_tecnica)
                    logging.info(f"Técnica adicionada à sessão: {nome_tecnica}")
                else:
                    logging.debug(f"Técnica '{nome_tecnica}' já estava na sessão, não duplicada.")

                # Atualiza lista da interface
                self._add_technique_to_session_and_ui(nome_tecnica)
            else:
                logging.warning("Nenhum nome de técnica informado ao salvar o jogo.")

            # 5) Sincroniza Histórico (se falhar, apenas loga)
            try:
                self._sync_historico_with_dados_sena()
            except Exception as e:
                logging.error(f"Falha ao sincronizar HistoricoJogos após salvar jogo: {e}")

            # 6) Auto-sync (se soubermos o índice, prioriza atualização rápida)
            try:
                if new_row_index:
                    self._auto_sync_on_save(new_row_index=new_row_index)
                else:
                    self._auto_sync_on_save()
            except Exception:
                pass

        except Exception as e:
            logging.error(f"Erro ao salvar números selecionados: {e}", exc_info=True)
            try:
                messagebox.showerror("Erro", f"Ocorreu um erro ao salvar o jogo: {e}")
            except Exception:
                pass









    def _update_historico_from_megasenaEpreCal(self):
        """
        Atualiza a aba 'HistoricoJogos' do ARQUIVO_EXCEL_PRINCIPAL usando os dados
        da aba 'MegasenaEpreCal' do arquivo 'saida_tratada.xlsx'.

        Colunas usadas:
        - fonte: ['Concurso', 'Data Sorteio', 'Números Sorteados']
        - destino HistoricoJogos: ['Concurso', 'Data Sorteio', 'Números Sorteados']

        Regras:
        - Apenas concursos ainda não existentes são inseridos.
        - Datas são normalizadas para 'dd/mm/YYYY'.
        """
        try:
            fonte_path = "saida_tratada.xlsx"
            sheet_fonte = "MegasenaEpreCal"

            if not os.path.exists(fonte_path):
                logging.info("[INFO] Arquivo 'saida_tratada.xlsx' não encontrado; pular atualização do HistoricoJogos.")
                return

            # ---- Lê fonte com retries (caso o arquivo esteja momentaneamente em uso)
            df_fonte = None
            for attempt in range(6):
                try:
                    df_fonte = pd.read_excel(fonte_path, sheet_name=sheet_fonte)
                    break
                except Exception as e:
                    if attempt == 5:
                        raise
                    time.sleep(0.5)

            # ---- Valida colunas mínimas
            cols_src_min = ["Concurso", "Data Sorteio", "Números Sorteados"]
            faltando = [c for c in cols_src_min if c not in df_fonte.columns]
            if faltando:
                logging.error(f"[ERRO] Faltam colunas na fonte ({sheet_fonte}): {faltando}")
                return

            # ---- Seleciona e renomeia para o layout da aba destino
            df_src = df_fonte[["Concurso", "Data Sorteio", "Números Sorteados"]].copy()
            # Normaliza data para string dd/mm/YYYY
            # df_src["Data Sorteio"] = pd.to_datetime(df_src["Data Sorteio"], errors="coerce").dt.strftime("%d/%m/%Y")
            df_hist["Data Sorteio"] = df_hist["Data Sorteio"].apply(self._norm_date_to_str)

            df_src["Concurso"] = df_src["Concurso"].astype(str)
            df_src["Números Sorteados"] = df_src["Números Sorteados"].astype(str)
            df_src = df_src[["Concurso", "Data Sorteio", "Números Sorteados"]]

            # ---- Carrega HistoricoJogos atual (ou cria vazio)
            with _GLOBAL_EXCEL_MUTEX:
                lock_fd = _acquire_excel_lock(timeout=60)
                try:
                    _wait_file_stable(ARQUIVO_EXCEL_PRINCIPAL, checks=3, interval=0.5, timeout=30)

                    if os.path.exists(ARQUIVO_EXCEL_PRINCIPAL) and os.path.getsize(ARQUIVO_EXCEL_PRINCIPAL) > 0:
                        with pd.ExcelFile(ARQUIVO_EXCEL_PRINCIPAL, engine="openpyxl") as xf:
                            if "HistoricoJogos" in xf.sheet_names:
                                df_hist = xf.parse("HistoricoJogos")
                            else:
                                df_hist = pd.DataFrame(columns=["Concurso", "Data Sorteio", "Números Sorteados"])
                    else:
                        df_hist = pd.DataFrame(columns=["Concurso", "Data Sorteio", "Números Sorteados"])

                    # Garante tipos
                    if "Concurso" in df_hist.columns:
                        df_hist["Concurso"] = df_hist["Concurso"].astype(str)
                    else:
                        df_hist = pd.DataFrame(columns=["Concurso", "Data Sorteio", "Números Sorteados"])

                    # ---- Descobre o que é novo por 'Concurso'
                    concursos_existentes = set(df_hist["Concurso"].dropna().astype(str)) if not df_hist.empty else set()
                    df_novos = df_src[~df_src["Concurso"].isin(concursos_existentes)].copy()

                    if df_novos.empty:
                        logging.info("[INFO] Nenhum concurso novo para atualizar em HistoricoJogos.")
                        return

                    # ---- Concatena e remove duplicatas por segurança (mantém primeira ocorrência)
                    df_final = pd.concat([df_hist, df_novos], ignore_index=True)
                    df_final.drop_duplicates(subset=["Concurso"], keep="first", inplace=True)

                    # ---- Salva de forma atômica
                    tmp = f"{ARQUIVO_EXCEL_PRINCIPAL}.tmp"
                    with pd.ExcelWriter(tmp, engine="openpyxl", mode="w") as writer:
                        # mantém outras abas já existentes
                        if os.path.exists(ARQUIVO_EXCEL_PRINCIPAL) and os.path.getsize(ARQUIVO_EXCEL_PRINCIPAL) > 0:
                            with pd.ExcelFile(ARQUIVO_EXCEL_PRINCIPAL, engine="openpyxl") as xf:
                                for nm in xf.sheet_names:
                                    if nm == "HistoricoJogos":
                                        continue
                                    sdf = xf.parse(nm)
                                    sdf.to_excel(writer, sheet_name=nm, index=False)
                        # escreve HistoricoJogos atualizado
                        df_final.to_excel(writer, sheet_name="HistoricoJogos", index=False)
                    os.replace(tmp, ARQUIVO_EXCEL_PRINCIPAL)

                    logging.info(f"[OK] {len(df_novos)} concursos adicionados em HistoricoJogos.")
                finally:
                    _release_excel_lock(lock_fd)

            # Opcional: ajustar formatação
            try:
                ajustar_formatacao_excel(ARQUIVO_EXCEL_PRINCIPAL)
            except Exception as e:
                logging.debug(f"[DEBUG] Ajuste de formatação falhou (ignorado): {e}")

        except Exception as e:
            logging.error(f"[ERRO] Falha em _update_historico_from_megasenaEpreCal: {e}")


    # def _get_concurso_e_numeros_sorteados(self, data_alvo: str):
    #     """
    #     Busca 'Concurso' e 'Números Sorteados' na aba 'HistoricoJogos' por correspondência exata de data.
    #     Usa apenas as colunas: 'Concurso', 'Data Sorteio', 'Números Sorteados'.

    #     Retorna: (concurso:str, numeros_sorteados:str) ou ("","") se não encontrar.
    #     """
    #     concurso = ""
    #     numeros_sorteados = ""

    #     # Normaliza a data alvo para dd/mm/YYYY
    #     try:
    #         data_alvo_norm = pd.to_datetime(data_alvo, dayfirst=True, errors="coerce")
    #         if pd.isna(data_alvo_norm):
    #             logging.warning(f"[WARN] Data Alvo inválida para busca: '{data_alvo}'")
    #             return "", ""
    #         data_alvo_str = data_alvo_norm.strftime("%d/%m/%Y")
    #     except Exception:
    #         data_alvo_str = str(data_alvo).strip()

    #     lock_fd = None
    #     try:
    #         with _GLOBAL_EXCEL_MUTEX:
    #             lock_fd = _acquire_excel_lock(timeout=60)
    #             _wait_file_stable(ARQUIVO_EXCEL_PRINCIPAL, checks=3, interval=0.5, timeout=30)

    #             if not os.path.exists(ARQUIVO_EXCEL_PRINCIPAL) or os.path.getsize(ARQUIVO_EXCEL_PRINCIPAL) == 0:
    #                 logging.info("[INFO] ARQUIVO_EXCEL_PRINCIPAL não existe ou está vazio.")
    #                 return "", ""

    #             # Abre com retries
    #             df_hist = None
    #             for attempt in range(8):
    #                 try:
    #                     with pd.ExcelFile(ARQUIVO_EXCEL_PRINCIPAL, engine="openpyxl") as xf:
    #                         if "HistoricoJogos" not in xf.sheet_names:
    #                             logging.info("[INFO] Aba 'HistoricoJogos' não encontrada.")
    #                             return "", ""
    #                         df_hist = xf.parse("HistoricoJogos")
    #                     break
    #                 except (BadZipFile, EOFError, PermissionError):
    #                     if attempt == 7:
    #                         logging.exception("[ERRO] Não foi possível abrir o Excel para buscar dados.")
    #                         return "", ""
    #                     time.sleep(0.6)

    #             # Garante colunas mínimas
    #             for col in ["Concurso", "Data Sorteio", "Números Sorteados"]:
    #                 if col not in df_hist.columns:
    #                     logging.error(f"[ERRO] Coluna '{col}' não existe em 'HistoricoJogos'.")
    #                     return "", ""

    #             # Normaliza a coluna Data do histórico
    #             df_hist = df_hist.copy()
    #             # df_hist["Data Sorteio"] = pd.to_datetime(df_hist["Data Sorteio"], dayfirst=True, errors="coerce").dt.strftime("%d/%m/%Y")
    #             df_hist["Data Sorteio"] = df_hist["Data Sorteio"].apply(self._norm_date_to_str)


    #             linha = df_hist[df_hist["Data Sorteio"] == data_alvo_str]
    #             if linha.empty:
    #                 logging.info(f"[INFO] Nenhum registro em 'HistoricoJogos' para Data='{data_alvo_str}'.")
    #                 return "", ""

    #             concurso = str(linha.iloc[0]["Concurso"])
    #             numeros_sorteados = str(linha.iloc[0]["Números Sorteados"])
    #             logging.info(f"[OK] Encontrado em HistoricoJogos: Data={data_alvo_str}, Concurso={concurso}, Numeros={numeros_sorteados}")

    #     finally:
    #         if lock_fd is not None:
    #             _release_excel_lock(lock_fd)

    #     return concurso, numeros_sorteados

    def _get_concurso_e_numeros_sorteados(self, data_alvo: str):
        """
        Busca 'Concurso' e 'Números Sorteados' na aba 'HistoricoJogos' por data.
        Tolerante: se não existir coluna única 'Números Sorteados', tenta montar a partir
        de colunas candidatas (colunas com dezenas separadas) ou escaneando a linha.
        Retorna (concurso_str, numeros_sorteados_str) ou ("","").
        """
        import re, time, logging
        concurso = ""
        numeros_sorteados = ""

        # Normaliza a data alvo para dd/mm/YYYY (string)
        try:
            data_alvo_norm = pd.to_datetime(data_alvo, dayfirst=True, errors="coerce")
            if pd.isna(data_alvo_norm):
                data_alvo_str = str(data_alvo).strip()
            else:
                data_alvo_str = data_alvo_norm.strftime("%d/%m/%Y")
        except Exception:
            data_alvo_str = str(data_alvo).strip()

        lock_fd = None
        try:
            with _GLOBAL_EXCEL_MUTEX:
                lock_fd = _acquire_excel_lock(timeout=60)
                _wait_file_stable(ARQUIVO_EXCEL_PRINCIPAL, checks=3, interval=0.5, timeout=30)

                if not os.path.exists(ARQUIVO_EXCEL_PRINCIPAL) or os.path.getsize(ARQUIVO_EXCEL_PRINCIPAL) == 0:
                    logging.info("[INFO] ARQUIVO_EXCEL_PRINCIPAL não existe ou está vazio.")
                    return "", ""

                # Abre com retries
                df_hist = None
                for attempt in range(6):
                    try:
                        with pd.ExcelFile(ARQUIVO_EXCEL_PRINCIPAL, engine='openpyxl') as xf:
                            if "HistoricoJogos" not in xf.sheet_names:
                                logging.info("[INFO] Nenhuma aba 'HistoricoJogos'.")
                                return "", ""
                            df_hist = xf.parse("HistoricoJogos")
                        break
                    except (BadZipFile, EOFError, PermissionError):
                        if attempt == 5:
                            logging.exception("[ERRO] Não foi possível abrir o Excel para buscar dados.")
                            return "", ""
                        time.sleep(0.5)

                if df_hist is None or df_hist.empty:
                    return "", ""

                # garante colunas essenciais
                if "Concurso" not in df_hist.columns or "Data Sorteio" not in df_hist.columns:
                    logging.error("[ERRO] As colunas mínimas 'Concurso'/'Data Sorteio' não existêm em HistoricoJogos.")
                    return "", ""

                # --------- Se não existir 'Números Sorteados', tenta criar uma coluna montada ----------
                if "Números Sorteados" not in df_hist.columns:
                    import numpy as np
                    # 1) procura por colunas que tenham strings combinadas do tipo '1, 2, 3, 4, 5, 6'
                    candidatas = [c for c in df_hist.columns if re.search(r'num|números|dezenas|dezen|sortead|bola', str(c), re.I)]
                    created = False
                    for c in candidatas:
                        s = df_hist[c].astype(str).fillna("")
                        if s.str.contains(r'\d{1,2}\s*[,;]\s*\d{1,2}').any():
                            df_hist["Números Sorteados"] = s.str.replace(r'\s*[,;]\s*', ', ', regex=True)
                            created = True
                            break

                    # 2) se ainda não criou, procura por colunas separadas com dezenas (ex.: col1..col6)
                    if not created:
                        num_cols = []
                        for c in df_hist.columns:
                            sample = df_hist[c].dropna().astype(str).head(40)
                            if sample.apply(lambda v: bool(re.fullmatch(r'\s*\d{1,2}\s*$', v) and 1 <= int(v.strip()) <= 60)).any():
                                num_cols.append(c)
                        if num_cols:
                            df_hist["Números Sorteados"] = df_hist[num_cols].apply(
                                lambda row: ', '.join([str(int(x)) for x in row if pd.notna(x) and str(x).strip()!='']), axis=1
                            )
                            created = True

                    # 3) fallback: varre linha inteira e extrai todos os dígitos plausíveis
                    if not created:
                        def _row_to_nums(row):
                            nums = []
                            for v in row:
                                if pd.isna(v):
                                    continue
                                if isinstance(v, (int, float)):
                                    n = int(v)
                                    if 1 <= n <= 60:
                                        nums.append(n)
                                    continue
                                for m in re.findall(r'\d{1,2}', str(v)):
                                    try:
                                        n = int(m)
                                        if 1 <= n <= 60:
                                            nums.append(n)
                                    except Exception:
                                        pass
                            # remove duplicados mantendo ordem
                            seen = set(); out = []
                            for n in nums:
                                if n not in seen:
                                    seen.add(n); out.append(n)
                            return ', '.join(map(str, out))
                        df_hist["Números Sorteados"] = df_hist.apply(_row_to_nums, axis=1)

                # --------- busca pelo Data Sorteio normalizado ----------
                # Normaliza coluna Data Sorteio para dd/mm/YYYY
                try:
                    df_hist["__DataKey__"] = df_hist["Data Sorteio"].apply(lambda v: pd.to_datetime(v, dayfirst=True, errors='coerce')).dt.strftime("%d/%m/%Y")
                except Exception:
                    df_hist["__DataKey__"] = df_hist["Data Sorteio"].apply(lambda v: str(v).strip())

                linha = df_hist[df_hist["__DataKey__"] == data_alvo_str]
                if linha.empty:
                    logging.info(f"[INFO] Nenhum registro em 'HistoricoJogos' para Data='{data_alvo_str}'.")
                    return "", ""

                concurso = str(linha.iloc[0].get("Concurso", "") or "")
                numeros_sorteados = str(linha.iloc[0].get("Números Sorteados", "") or "")
                logging.info(f"[OK] Encontrado em HistoricoJogos: Data={data_alvo_str}, Concurso={concurso}, Numeros={numeros_sorteados}")

        finally:
            if lock_fd is not None:
                _release_excel_lock(lock_fd)

        return concurso, numeros_sorteados




    def _update_historico_with_data_alvo(self):
        """
        Varre TODA a aba 'MinhasVisoes' e preenche 'Concurso' e 'Numeros Sorteados'
        a partir da aba 'HistoricoJogos', casando por data ('Data Alvo' == 'Data Sorteio').

        - Só preenche linhas onde 'Concurso' e/ou 'Numeros Sorteados' estão vazios.
        - Normaliza datas para 'dd/mm/YYYY' (corrige casos como '18/08/2025d').
        - Salva de forma atômica preservando as outras abas.
        """
        import os, time
        import pandas as pd

        try:
            with _GLOBAL_EXCEL_MUTEX:
                lock_fd = _acquire_excel_lock(timeout=60)
                try:
                    _wait_file_stable(ARQUIVO_EXCEL_PRINCIPAL, checks=3, interval=0.5, timeout=30)

                    if not os.path.exists(ARQUIVO_EXCEL_PRINCIPAL) or os.path.getsize(ARQUIVO_EXCEL_PRINCIPAL) == 0:
                        logging.error("[ERRO] Excel principal não existe ou está vazio.")
                        return

                    # Carrega abas
                    with pd.ExcelFile(ARQUIVO_EXCEL_PRINCIPAL, engine="openpyxl") as xf:
                        sheet_names = set(xf.sheet_names)
                        if "MinhasVisoes" not in sheet_names or "HistoricoJogos" not in sheet_names:
                            logging.warning("[WARN] 'MinhasVisoes' ou 'HistoricoJogos' não encontrada(s).")
                            return
                        df_vis = xf.parse("MinhasVisoes")
                        df_hist = xf.parse("HistoricoJogos")

                    # Valida colunas
                    need_vis = ["Data Alvo", "Concurso", "Numeros Sorteados"]
                    need_hist = ["Concurso", "Data Sorteio", "Números Sorteados"]
                    for c in need_vis:
                        if c not in df_vis.columns:
                            logging.error(f"[ERRO] Falta coluna em MinhasVisoes: '{c}'")
                            return
                    for c in need_hist:
                        if c not in df_hist.columns:
                            logging.error(f"[ERRO] Falta coluna em HistoricoJogos: '{c}'")
                            return

                    # Normaliza chave de data nas duas tabelas
                    df_vis = df_vis.copy()
                    df_hist = df_hist.copy()

                    df_vis["__DataKey__"] = df_vis["Data Alvo"].apply(self._norm_date_to_str)
                    df_hist["__DataKey__"] = df_hist["Data Sorteio"].apply(self._norm_date_to_str)

                    # Mapa único por data (se houver vários concursos no mesmo dia, fica o primeiro)
                    df_map = df_hist.dropna(subset=["__DataKey__"])[["__DataKey__", "Concurso", "Números Sorteados"]].copy()
                    df_map = df_map.drop_duplicates(subset=["__DataKey__"], keep="first")

                    # Merge para obter valores candidatos
                    merged = df_vis.merge(df_map, on="__DataKey__", how="left", suffixes=("", "__hist"))

                    # Máscaras de preenchimento (só onde está vazio em MinhasVisoes e existe dado no hist)
                    def _is_empty(s):
                        return s.isna() | s.astype(str).str.strip().eq("")

                    m_fill_conc = _is_empty(merged["Concurso"]) & (~_is_empty(merged["Concurso__hist"]))
                    m_fill_num = _is_empty(merged["Numeros Sorteados"]) & (~_is_empty(merged["Números Sorteados"]))

                    total_updates = int(m_fill_conc.sum() | m_fill_num.sum())

                    if total_updates == 0:
                        logging.info("[INFO] Nenhuma linha de MinhasVisoes precisou ser atualizada.")
                        return

                    # Aplica preenchimentos
                    merged.loc[m_fill_conc, "Concurso"] = merged.loc[m_fill_conc, "Concurso__hist"].astype(str)
                    merged.loc[m_fill_num, "Numeros Sorteados"] = merged.loc[m_fill_num, "Números Sorteados"].astype(str)

                    # Remove colunas auxiliares e salva
                    df_final = merged.drop(columns=[c for c in ["__DataKey__", "Concurso__hist", "Números Sorteados"] if c in merged.columns])

                    tmp = f"{ARQUIVO_EXCEL_PRINCIPAL}.tmp"
                    with pd.ExcelWriter(tmp, engine="openpyxl", mode="w") as writer:
                        with pd.ExcelFile(ARQUIVO_EXCEL_PRINCIPAL, engine="openpyxl") as xf:
                            for nm in xf.sheet_names:
                                sdf = xf.parse(nm)
                                if nm == "MinhasVisoes":
                                    df_final.to_excel(writer, sheet_name=nm, index=False)
                                else:
                                    sdf.to_excel(writer, sheet_name=nm, index=False)
                    os.replace(tmp, ARQUIVO_EXCEL_PRINCIPAL)

                    logging.info(f"[OK] MinhasVisoes atualizado: {int(m_fill_conc.sum())} concursos e {int(m_fill_num.sum())} números preenchidos.")
                finally:
                    _release_excel_lock(lock_fd)

            # Ajuste visual opcional
            try:
                ajustar_formatacao_excel(ARQUIVO_EXCEL_PRINCIPAL)
            except Exception as e:
                logging.debug(f"[DEBUG] Ajuste de formatação falhou (ignorado): {e}")

        except Exception as e:
            logging.error(f"[ERRO] Falha em _update_historico_with_data_alvo: {e}")


   






    def _sync_historico_with_dados_sena(self):
        """
        Atualiza a aba 'HistoricoJogos' no arquivo principal com base nos dados de
        'dados_sena/saida_tratada.xlsx' (aba 'MegasenaEpreCal').

        Regras:
        - Usa as colunas esperadas (15 colunas definidas).
        - Compara concurso a concurso.
        - Para concursos já existentes: valida célula a célula e corrige se estiver em branco ou divergente.
        - Para concursos novos: adiciona linha inteira.
        - Sempre normaliza a coluna "Data Sorteio" para 'dd/mm/YYYY'.
        - Não salva linhas sem data válida.
        """

        origem_path = os.path.join("dados_sena", "saida_tratada.xlsx")
        aba_origem = "MegasenaEpreCal"

        if not os.path.exists(origem_path):
            self.update_log(f"[ERRO] Arquivo origem não encontrado: {origem_path}")
            return

        try:
            df_origem = pd.read_excel(origem_path, sheet_name=aba_origem, engine="openpyxl")
        except Exception as e:
            self.update_log(f"[ERRO] Falha ao ler {origem_path}: {e}")
            return

        colunas_necessarias = [
            "Concurso", "Data Sorteio", "Números Sorteados", "Números Pares",
            "Números Ímpares", "Números Primos", "Repetidos no Concurso Anterior",
            "Soma dos Números", "Média Aritmética", "Desvio Padrão", "Múltiplos de 3",
            "Números de Fibonacci", "Números Triangulares", "Números na Moldura", "Números no Centro"
        ]

        # Garante apenas as colunas necessárias
        try:
            df_origem = df_origem[colunas_necessarias].copy()
        except Exception as e:
            self.update_log(f"[ERRO] Estrutura inesperada em {origem_path}: {e}")
            return

        # Normaliza Concurso para string
        df_origem["Concurso"] = df_origem["Concurso"].astype(str)

        # Normaliza todas as datas da origem
        if "Data Sorteio" in df_origem.columns:
            df_origem["Data Sorteio"] = df_origem["Data Sorteio"].apply(self._norm_date_to_str)
        else:
            self.update_log("[ERRO] Coluna 'Data Sorteio' ausente na origem.")
            return

        # Remove linhas sem data válida
        df_origem = df_origem[df_origem["Data Sorteio"].notna() & (df_origem["Data Sorteio"].astype(str).str.strip() != "")]
        if df_origem.empty:
            self.update_log("[ERRO] Nenhum registro válido com data encontrada na origem.")
            return

        # Ler HistoricoJogos existente (se houver)
        historico = None
        if os.path.exists(ARQUIVO_EXCEL_PRINCIPAL):
            try:
                with pd.ExcelFile(ARQUIVO_EXCEL_PRINCIPAL, engine="openpyxl") as xf:
                    if "HistoricoJogos" in xf.sheet_names:
                        historico = xf.parse("HistoricoJogos")
            except Exception as e:
                self.update_log(f"[ERRO] Falha ao abrir HistoricoJogos existente: {e}")

        if historico is None:
            historico = pd.DataFrame(columns=colunas_necessarias)

        # Normaliza Concurso e Data no historico
        historico["Concurso"] = historico["Concurso"].astype(str)
        if "Data Sorteio" in historico.columns:
            historico["Data Sorteio"] = historico["Data Sorteio"].apply(self._norm_date_to_str)

        # Mapa concurso → índice no historico
        idx_map = {str(c): i for i, c in historico["Concurso"].items() if pd.notna(c)}

        inseridos, atualizados = 0, 0

        # Percorre origem
        for _, row in df_origem.iterrows():
            concurso = str(row["Concurso"])
            if not concurso or concurso.lower() == "nan":
                continue  # ignora concursos inválidos

            if concurso in idx_map:
                # Já existe → validar célula a célula
                idx = idx_map[concurso]
                for col in colunas_necessarias:
                    val_origem = row[col]
                    val_dest = historico.at[idx, col] if col in historico.columns else None
                    if pd.isna(val_dest) or val_dest != val_origem:
                        historico.at[idx, col] = val_origem
                        atualizados += 1
            else:
                # Novo concurso → append
                historico = pd.concat([historico, pd.DataFrame([row])], ignore_index=True)
                inseridos += 1

        # Normaliza novamente datas do historico antes de salvar
        if "Data Sorteio" in historico.columns:
            historico["Data Sorteio"] = historico["Data Sorteio"].apply(self._norm_date_to_str)
            # Remove linhas sem data válida
            historico = historico[historico["Data Sorteio"].notna() & (historico["Data Sorteio"].astype(str).str.strip() != "")]

        # Salva de forma segura
        try:
            self._save_sheet(ARQUIVO_EXCEL_PRINCIPAL, "HistoricoJogos", historico[colunas_necessarias])
            self.update_log(f"[OK] HistoricoJogos sincronizado. Inseridos: {inseridos}, Atualizados: {atualizados} células.")
        except Exception as e:
            self.update_log(f"[ERRO] Falha ao salvar HistoricoJogos: {e}")









    def _norm_date_to_str(self, val):
        """
        Normaliza qualquer valor de data para 'dd/mm/YYYY'.
        
        Aceita:
        - datetime, Timestamp
        - número serial do Excel (ex.: 45000 → '15/03/2023')
        - strings em formatos variados ('18/08/2025', '18-08-2025', até '18/08/2025d' etc.)

        Retorna:
        - String 'dd/mm/YYYY' se conseguir parsear.
        - String vazia "" se não conseguir interpretar.
        """

        if val is None or (isinstance(val, float) and pd.isna(val)):
            return ""

        try:
            # Caso 1: Timestamp/datetime
            if isinstance(val, (datetime.date, datetime.datetime, pd.Timestamp)):
                return pd.to_datetime(val).strftime("%d/%m/%Y")

            # Caso 2: Excel serial (número inteiro ou float)
            if isinstance(val, (int, float)) and not pd.isna(val):
                try:
                    ts = pd.to_datetime("1899-12-30") + pd.to_timedelta(int(val), unit="D")
                    return ts.strftime("%d/%m/%Y")
                except Exception:
                    # se não conseguir converter, continua para os próximos testes
                    pass

            # Caso 3: String com sujeira → tenta regex dd-mm-yyyy / dd/mm/yy etc.
            s = str(val).strip()
            m = re.search(r'(\d{1,2})[^\d]?(\d{1,2})[^\d]?(\d{2,4})', s)
            if m:
                d, mth, y = m.groups()
                try:
                    if len(y) == 2:  # ano com 2 dígitos → heurística
                        y = "20" + y if int(y) < 50 else "19" + y
                    dt = datetime.datetime(int(y), int(mth), int(d))
                    return dt.strftime("%d/%m/%Y")
                except Exception:
                    # se falhar no parse manual, continua para fallback
                    pass

            # Caso 4: Fallback com pandas (dayfirst garante dd/mm/aaaa)
            ts = pd.to_datetime(s, dayfirst=True, errors="coerce")
            if pd.isna(ts):
                return ""
            return ts.strftime("%d/%m/%Y")

        except Exception as e:
            logging.warning(f"Falha ao normalizar data '{val}': {e}")
            return ""





    def salvar_chute_no_excel(chute_data, excel_path):
        """
        Salva um chute na aba MinhasVisoes (arquivo excel_path).
        Também cruza com a aba HistoricoJogos para preencher Concurso e Numeros Sorteados,
        e calcula métricas básicas (Acertos, Taxa).
        Retorna o índice da linha inserida (1-based).
        """
        import re, os, shutil, datetime, logging, unicodedata
        from tempfile import NamedTemporaryFile
        try:
            from openpyxl import load_workbook, Workbook
        except Exception as e:
            logging.exception("salvar_chute_no_excel: openpyxl não disponível: %s", e)
            raise

        # headers esperados
        headers = [
            "Data Alvo", "Concurso", "Numeros Sorteados", "Meu Chute", "Meus Numeros",
            "Chute AI", "Taxa Acerto", "Taxa Precisao", "Acertos", "Probabilidade",
            "PI", "Distancia", "Nome Tecnica", "Data Feito", "Descricao Tecnica",
            "Ordem Tecnicas Aplicadas", "Detalhes Numeros Marcados",
            "Detalhes Sequencia Cliques", "Detalhes Linhas Desenhadas", "Formato Matriz",
            "Tecnica_Luz"
        ]

        # 🔹 normalizador para nomes de colunas
        def _normalize_header_name(name: str) -> str:
            if not name:
                return ""
            # remove acentos, converte para minúsculas e troca underscores por espaço
            name = str(name).strip().replace("_", " ")
            name = unicodedata.normalize("NFD", name)
            name = "".join(ch for ch in name if unicodedata.category(ch) != "Mn")
            return name.lower()

        def _sanitize_for_excel(val):
            try:
                if val is None:
                    return ""
                if isinstance(val, (int, float)):
                    return val
                s = str(val)
                s = re.sub(r'[\x00-\x08\x0B-\x0C\x0E-\x1F]', '', s)
                return s.strip()
            except Exception:
                return str(val)

        def _normalize_date(val):
            if val is None:
                return None
            try:
                if isinstance(val, (datetime.datetime, datetime.date)):
                    return val.strftime("%Y-%m-%d")
            except Exception:
                pass
            s = str(val).strip()
            s = re.sub(r'[^0-9/\-]', '', s)
            for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%Y/%m/%d"):
                try:
                    return datetime.datetime.strptime(s, fmt).strftime("%Y-%m-%d")
                except Exception:
                    continue
            return None if s == "" else s

        # abre/cria workbook
        try:
            if os.path.exists(excel_path):
                try:
                    wb = load_workbook(excel_path)
                except Exception:
                    wb = Workbook()
            else:
                wb = Workbook()
        except Exception as e:
            logging.exception("salvar_chute_no_excel: erro ao abrir/criar workbook: %s", e)
            raise

        if "MinhasVisoes" not in wb.sheetnames:
            ws_mv = wb.create_sheet("MinhasVisoes")
            ws_mv.append(headers)
        else:
            ws_mv = wb["MinhasVisoes"]

        # garante header
        if ws_mv.max_row < 1 or not any([c.value for c in ws_mv[1]]):
            ws_mv.append(headers)
        col_idx = { (ws_mv[1][i].value if i < len(ws_mv[1]) and ws_mv[1][i].value is not None else headers[i]): i+1 for i in range(len(headers))}

        # insere chute_data
        last_row_idx = ws_mv.max_row + 1
        try:
            if isinstance(chute_data, dict):
                for key, val in chute_data.items():
                    if key in col_idx:
                        ws_mv.cell(row=last_row_idx, column=col_idx[key], value=_sanitize_for_excel(val))
            elif isinstance(chute_data, (list, tuple)):
                row_values = [_sanitize_for_excel(x) for x in chute_data]
                if len(row_values) < len(headers):
                    row_values += [""] * (len(headers) - len(row_values))
                ws_mv.append(row_values[:len(headers)])
                last_row_idx = ws_mv.max_row
            else:
                ws_mv.append(["", "", "", _sanitize_for_excel(chute_data)] + [""] * (len(headers) - 4))
                last_row_idx = ws_mv.max_row
        except Exception:
            # fallback simples
            ws_mv.append([""] * len(headers))
            last_row_idx = ws_mv.max_row

        # tenta cruzar com HistoricoJogos
        try:
            if "HistoricoJogos" in wb.sheetnames:
                ws_hist = wb["HistoricoJogos"]
                hist_headers = [c.value for c in ws_hist[1]] if ws_hist.max_row >= 1 else []

                # 🔹 normaliza cabeçalhos
                normalized_headers = { _normalize_header_name(h): i+1 for i,h in enumerate(hist_headers) if h }

                # busca colunas alvo ignorando acentos/underscores
                idx_concurso = normalized_headers.get("concurso", 1)
                idx_data = normalized_headers.get("data sorteio", 2)
                idx_numeros = normalized_headers.get("numeros sorteados", 3)

                hist_map = {}
                for r in ws_hist.iter_rows(min_row=2, values_only=True):
                    try:
                        conc = r[idx_concurso - 1] if len(r) >= idx_concurso else None
                        data = r[idx_data - 1] if len(r) >= idx_data else None
                        nums = r[idx_numeros - 1] if len(r) >= idx_numeros else None
                        data_str = _normalize_date(data)
                        if data_str:
                            hist_map[data_str] = (conc, _sanitize_for_excel(nums))
                    except Exception:
                        continue

                # preenche a linha nova se Data Alvo bater
                data_alvo = ws_mv.cell(row=last_row_idx, column=col_idx.get("Data Alvo", 1)).value
                alvo_str = _normalize_date(data_alvo)
                if alvo_str and alvo_str in hist_map:
                    conc, nums = hist_map[alvo_str]
                    ws_mv.cell(row=last_row_idx, column=col_idx.get("Concurso"), value=_sanitize_for_excel(conc))
                    ws_mv.cell(row=last_row_idx, column=col_idx.get("Numeros Sorteados"), value=_sanitize_for_excel(nums))

                    # calcula métricas básicas
                    try:
                        meuschutes = ws_mv.cell(row=last_row_idx, column=col_idx.get("Meu Chute")).value
                        chute_set = {int(x) for x in str(meuschutes).replace(";", ",").split(",") if x.strip().isdigit()} if meuschutes else set()
                        sorteados_set = {int(x) for x in str(nums).replace(";", ",").split(",") if x.strip().isdigit()} if nums else set()
                        acertos = len(chute_set & sorteados_set)
                        taxa = round((acertos / 6) * 100, 2) if chute_set else ""
                        ws_mv.cell(row=last_row_idx, column=col_idx.get("Acertos"), value=acertos)
                        ws_mv.cell(row=last_row_idx, column=col_idx.get("Taxa Acerto"), value=f"{taxa}%")
                        ws_mv.cell(row=last_row_idx, column=col_idx.get("Taxa Precisao"), value=f"{taxa}%")
                    except Exception as e:
                        logging.warning(f"salvar_chute_no_excel: falha ao calcular métricas: {e}")
        except Exception as e:
            logging.warning("salvar_chute_no_excel: falha ao cruzar com HistoricoJogos: %s", e)

        # salva atomico
        try:
            with NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
                tmp_name = tmp.name
            wb.save(tmp_name)
            try:
                os.replace(tmp_name, excel_path)
            except Exception:
                shutil.copy2(tmp_name, excel_path)
                os.remove(tmp_name)
        except Exception as e:
            logging.exception("salvar_chute_no_excel: erro ao salvar Excel: %s", e)
            raise

        return last_row_idx











    def atualizar_historico_jogos(excel_path):
        """
        Calcula e preenche colunas auxiliares da aba HistoricoJogos:
        Soma, Par_Impar, Repetidos_Ultimo e Ciclo.
        """
        try:
            wb = load_workbook(excel_path)
        except FileNotFoundError:
            return

        if "HistoricoJogos" not in wb.sheetnames:
            return

        ws = wb["HistoricoJogos"]

        for row_idx in range(2, ws.max_row + 1):
            numeros_str = ws.cell(row=row_idx, column=3).value
            if not numeros_str:
                continue

            numeros = [int(x) for x in str(numeros_str).replace(",", " ").split() if x.isdigit()]

            # Soma
            ws.cell(row=row_idx, column=4, value=sum(numeros))

            # Par_Impar
            pares = len([n for n in numeros if n % 2 == 0])
            impares = len(numeros) - pares
            ws.cell(row=row_idx, column=5, value=f"{pares}P-{impares}I")

            # Repetidos_Ultimo
            if row_idx > 2:
                numeros_anteriores_str = ws.cell(row=row_idx - 1, column=3).value
                numeros_anteriores = [int(x) for x in str(numeros_anteriores_str).replace(",", " ").split() if x.isdigit()]
                repetidos = len(set(numeros) & set(numeros_anteriores))
                ws.cell(row=row_idx, column=6, value=repetidos)
            else:
                ws.cell(row=row_idx, column=6, value=0)

            # Ciclo
            todos_ate_agora = set()
            ciclo_num = 1
            for i in range(2, row_idx + 1):
                nums = [int(x) for x in str(ws.cell(row=i, column=3).value).replace(",", " ").split() if x.isdigit()]
                todos_ate_agora.update(nums)
                if len(todos_ate_agora) == 60:
                    ciclo_num += 1
                    todos_ate_agora.clear()
            ws.cell(row=row_idx, column=7, value=ciclo_num)

        wb.save(excel_path)

# ---------- Execução direta ----------
if __name__ == "__main__":
    os.makedirs("dados_processados", exist_ok=True)
    
    # Chama a função de garantia de abas no início da execução
    EsotericLabApp._ensure_excel_sheets_exist()

    app = EsotericLabApp()
    app.mainloop()
