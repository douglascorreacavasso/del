import tkinter as tk
from tkinter import ttk, colorchooser, scrolledtext, messagebox
import threading
import time
import logging
import random
import re
import pandas as pd
import os
import math
import json
import platform
import subprocess
from openpyxl import load_workbook, Workbook # Importa Workbook também
from dataclasses import dataclass
import tkinter.font as tkfont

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

# --- Mock para a futura Tela_IA_psiquica.py ---
# Você precisará criar o arquivo 'Tela_IA_psiquica.py' e sua classe real
try:
    from Tela_IA_psiquica import Tela_IA_psiquica
except ImportError as e:
    logging.warning(f"Módulo 'Tela_IA_psiquica.py' não encontrado: {e}. Usando mock.")
    class Tela_IA_psiquica:
        def __init__(self, master=None):
            messagebox.showwarning("Módulo Ausente", "O módulo 'Tela_IA_psiquica.py' não foi encontrado. A funcionalidade de Análise AI será limitada.")
            self.master = master
        def lift(self): pass
        def focus_force(self): pass
        def transient(self, master): pass
        def grab_set(self): pass
        def wait_window(self, window): pass
        def winfo_exists(self): return False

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
COLUMNS_HISTORICO_JOGOS = ['Concurso', 'Data', 'Numeros', 'Soma', 'Par_Impar', 'Repetidos_Ultimo', 'Ciclo']
COLUMNS_ANALISE_AI = ['Concurso', 'Data', 'Chute_AI', 'Tecnicas_Aplicadas', 'Resultado_Analise']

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
        def append_message():
            self.text_widget.config(state='normal')
            self.text_widget.insert(tk.END, msg + '\n')
            self.text_widget.see(tk.END)
            self.text_widget.config(state='disabled')
        self.text_widget.after(0, append_message)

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

@dataclass
class Card:
    """Representa um 'card' (número) na matriz para cálculo de layout."""
    number: int
    x1: float; y1: float; x2: float; y2: float
    cx: float; cy: float

class EsotericLabApp(tk.Tk):
    """
    Classe principal da aplicação "Laboratório de Palpites Esotérico".
    Gerencia a interface do usuário, interações e orchestra as chamadas para
    outras telas e módulos de lógica.
    """
    def __init__(self):
        super().__init__()
        self.title("Laboratório de Palpites Esotérico")
        self.geometry("1000x1020")
        self.resizable(True, True)
        #self.protocol("WM_DELETE_WINDOW", self._on_closing)
        self.protocol("WM_DELETE_WINDOW", self.on_closing)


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
        self.selected_techniques_count_var = tk.IntVar(value=0)
        self.selected_techniques_count_var.trace_add("write", self._check_guess_button_state)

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

        self._setup_ui()
        logging.info("Aplicação Laboratório de Palpites Esotérico iniciada.")

    def on_closing(self):
        self.destroy()
        if self.master:
            self.master._restore_parent_window()

    def _setup_ui(self):
        """
        Configura todos os elementos da interface do usuário principal,
        seguindo estritamente o layout e a ordem do desenho fornecido.
        """
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        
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
        format_control_frame.grid_columnconfigure(0, weight=1)
        format_control_frame.grid_columnconfigure(1, weight=0)
        format_control_frame.grid_columnconfigure(2, weight=0)
        format_control_frame.grid_columnconfigure(3, weight=0)
        format_control_frame.grid_columnconfigure(4, weight=0)
        format_control_frame.grid_columnconfigure(5, weight=0)
        format_control_frame.grid_columnconfigure(6, weight=0)
        format_control_frame.grid_columnconfigure(7, weight=1)

        ttk.Radiobutton(format_control_frame, text="⬛ Quadrado", value="square", variable=self.matrix_format_var, command=lambda: self._change_matrix_format("square")).grid(row=0, column=1, padx=5, pady=2)
        ttk.Radiobutton(format_control_frame, text="▬ Retângulo", value="rectangle", variable=self.matrix_format_var, command=lambda: self._change_matrix_format("rectangle")).grid(row=0, column=2, padx=5, pady=2)
        ttk.Radiobutton(format_control_frame, text="⚫ Círculo", value="circle", variable=self.matrix_format_var, command=lambda: self._change_matrix_format("circle")).grid(row=0, column=3, padx=5, pady=2)
        ttk.Radiobutton(format_control_frame, text="⬢ Hexágono", value="hexagon", variable=self.matrix_format_var, command=lambda: self._change_matrix_format("hexagon")).grid(row=0, column=4, padx=5, pady=2)
        ttk.Radiobutton(format_control_frame, text="⬟ Pentágono", value="pentagon", variable=self.matrix_format_var, command=lambda: self._change_matrix_format("pentagon")).grid(row=0, column=5, padx=5, pady=2)
        ttk.Radiobutton(format_control_frame, text="Quadrado Fixo", value="strict_square", variable=self.matrix_format_var, command=lambda: self._change_matrix_format("strict_square")).grid(row=0, column=6, padx=5, pady=2)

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
        self.selected_numbers_entry = ttk.Entry(technique_details_frame, state="readonly", font=("Inter", 10))
        self.selected_numbers_entry.grid(row=0, column=1, columnspan=2, sticky="ew", padx=2, pady=2)
        ttk.Button(technique_details_frame, text="Salvar Números", command=self._save_selected_numbers).grid(row=0, column=3, sticky="e", padx=2, pady=2)
        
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
        self.lista_tecnicas_frame.grid_rowconfigure(0, weight=1)
        self.lista_tecnicas_frame.grid_columnconfigure(0, weight=1)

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

        ttk.Button(navigation_buttons_frame, text="Estratégias Rastreio", command=self._open_estrategias_rastreio).grid(row=0, column=1, padx=2, pady=2, sticky="ew")
        ttk.Button(navigation_buttons_frame, text="Análise AI", command=self._open_analise_ai).grid(row=0, column=2, padx=2, pady=2, sticky="ew")
        ttk.Button(navigation_buttons_frame, text="Histórico Jogos", command=self._open_historico_jogos).grid(row=0, column=3, padx=2, pady=2, sticky="ew")
        ttk.Button(navigation_buttons_frame, text="Abrir Excel", command=self._open_excel).grid(row=0, column=4, padx=2, pady=2, sticky="ew")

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
        Layout circular/elíptico ADAPTATIVO ou REMODELADO para tamanho 'G'.
        - Se tamanho 'G', desenha 3 anéis fixos como na imagem.
        - Caso contrário, ajusta nº de anéis (3..6) dinamicamente.
        """
        self.drawing_canvas.delete("all")
        self.number_canvas_items.clear()
        self.drawing_canvas.update_idletasks()

        cw = self.drawing_canvas.winfo_width()
        ch = self.drawing_canvas.winfo_height()
        cx, cy = cw / 2, ch / 2

        font_mult = self._get_size_multiplier()
        
        if self.number_size_var.get() == "large":
            self.update_log("Aplicando layout circular remodelado para tamanho 'G'.")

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
            self.update_log("Layout Circular para 'G' aplicado com 3 anéis visíveis.")

        else:
            self.update_log("Aplicando layout circular adaptativo para tamanhos 'P' ou 'M'.")

            base_font_from_canvas = max(8, int(min(cx, cy) * 0.11 * font_mult))
            size_label = self.number_size_var.get()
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
                        x - button_d/2, y - button_d/2, x + button_d/2, y + button_d/2,
                        fill=current_color, outline=""
                    )
                    text_id = self.drawing_canvas.create_text(
                        x, y, text=str(n), font=font_for_number, fill=text_color
                    )
                    self.number_canvas_items[n] = {'rect_id': rect_id, 'text_id': text_id}
                    n += 1
            self.current_layout_format = "circle"
            self.update_log("Layout Circular/Elíptico adaptativo aplicado (anéis dinâmicos, sem encavalamento).")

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
        """Atualiza o campo de texto 'Números selecionados' com os números marcados."""
        if self.selected_numbers_entry:
            self.selected_numbers_entry.config(state='normal')
            self.selected_numbers_entry.delete(0, tk.END)
            # Exibe os números na ordem em que foram clicados
            display_numbers = [str(item['number']) for item in self.selected_numbers_ordered]
            self.selected_numbers_entry.insert(0, ", ".join(display_numbers))
            self.selected_numbers_entry.config(state='readonly')
        else:
            logging.warning("selected_numbers_entry não está inicializado. Não foi possível atualizar o display.")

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

        self._update_selected_numbers_display()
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
        Salva um DataFrame em uma aba específica de um arquivo Excel.
        Lê todas as abas existentes, atualiza a aba alvo e reescreve o arquivo completo.
        """
        os.makedirs(os.path.dirname(path), exist_ok=True)
        
        try:
            # Carrega todas as abas existentes no arquivo
            existing_sheets = {}
            if os.path.exists(path) and os.path.getsize(path) > 0:
                try:
                    # Usamos pd.ExcelFile para ler todas as abas
                    xls = pd.ExcelFile(path, engine='openpyxl')
                    for s_name in xls.sheet_names:
                        # Lê apenas as abas que não são a que estamos atualizando,
                        # para evitar problemas de leitura/escrita da mesma aba.
                        if s_name != sheet_name:
                            existing_sheets[s_name] = pd.read_excel(xls, sheet_name=s_name, engine='openpyxl', dtype=str)
                except Exception as e:
                    logging.warning(f"Não foi possível ler todas as abas existentes antes de salvar (possível corrupção ou arquivo novo): {e}")
                    # Se houver erro ao ler as abas existentes, continuaremos apenas com a aba alvo.
                    # Isso pode resultar na perda de outras abas se o arquivo estava parcialmente válido.
                    # Para cenários de dados críticos, considere um backup ou um aviso ao usuário.

            # Adiciona/Atualiza o DataFrame da aba alvo
            existing_sheets[sheet_name] = df

            # Reescreve o arquivo Excel completo com todas as abas
            # O modo 'w' garante que o arquivo seja sobrescrito.
            with pd.ExcelWriter(path, engine='openpyxl', mode='w') as writer:
                for s_name, s_df in existing_sheets.items():
                    s_df.to_excel(writer, sheet_name=s_name, index=False)
            
            self.update_log(f"Aba '{sheet_name}' atualizada/salva em '{path}'.")

        except Exception as e:
            if "PermissionError" in str(e) or "acesso negado" in str(e).lower():
                raise PermissionError(f"O arquivo Excel '{path}' está em uso. Por favor, feche-o e tente novamente.")
            else:
                logging.error(f"Erro inesperado ao salvar aba '{sheet_name}' no Excel: {e}", exc_info=True)
                raise e

    def _save_selected_numbers(self):
        """
        Salva os números selecionados na matriz junto com os detalhes da técnica.
        Inclui a cor de marcação e o tempo de clique.
        """
        selected_numbers_json = json.dumps(self.selected_numbers_ordered)
        click_sequence_json = json.dumps(self.click_sequence_details)
        line_data_json = json.dumps(self.line_data)

        nome_tecnica = self.nome_tecnica_entry.get().strip()
        data_alvo = self.data_alvo_entry.get().strip()
        data_feito = self.data_feito_entry.get().strip()
        descricao_tecnica = self.descricao_tecnica_text.get(1.0, tk.END).strip()

        if not nome_tecnica or not data_alvo or not data_feito:
            messagebox.showwarning("Campos Obrigatórios", "Nome da técnica, Data alvo e Data feito são obrigatórios para salvar os números selecionados.")
            logging.warning("Tentativa de salvar números selecionados com campos obrigatórios vazios.")
            return

        if not self.selected_numbers_ordered and not self.line_data:
            messagebox.showwarning("Erro de Validação", "Nenhum número foi selecionado na matriz e nenhuma linha foi desenhada para esta técnica.")
            logging.warning("Tentativa de salvar técnica sem números selecionados ou linhas desenhadas.")
            return

        self.last_data_feito = data_feito
        self._add_technique_to_list(nome_tecnica)
        
        try:
            excel_file_path = ARQUIVO_EXCEL_PRINCIPAL
            
            # Carrega o DataFrame existente ou cria um novo com as colunas corretas
            try:
                df = pd.read_excel(excel_file_path, sheet_name=ABA_MINHAS_VISOES, engine='openpyxl')
                # Garante que todas as colunas esperadas existam
                for col in COLUMNS_MINHAS_VISOES:
                    if col not in df.columns:
                        df[col] = '' # Adiciona colunas ausentes
            except (FileNotFoundError, ValueError):
                self.update_log(f"Arquivo '{excel_file_path}' ou aba '{ABA_MINHAS_VISOES}' não encontrados. Criando novo DataFrame com colunas padrão.")
                df = pd.DataFrame(columns=COLUMNS_MINHAS_VISOES)

            # Garante que as colunas 'Tecnica_X' existam para todas as técnicas conhecidas
            for tech_name in self.tecnicas_checkboxes.keys():
                col_name = self._colname_for(tech_name)
                if col_name not in df.columns:
                    df[col_name] = False

            new_row = {
                'Data Alvo': data_alvo,
                'Concurso': '',
                'Numeros Sorteados': '',
                'Meu Chute': '',
                'Meus Numeros': json.dumps([item['number'] for item in self.selected_numbers_ordered]), # Apenas os números para esta coluna
                'Chute AI': '',
                'Taxa Acerto': '', 'Taxa Precisao': '', 'Acertos': '', 'Probabilidade': '', 'PI': '', 'Distancia': '',
                'Nome Tecnica': nome_tecnica,
                'Data Feito': data_feito,
                'Descricao Tecnica': descricao_tecnica,
                'Ordem Tecnicas Aplicadas': '',
                'Detalhes Numeros Marcados': selected_numbers_json,
                'Detalhes Sequencia Cliques': click_sequence_json,
                'Detalhes Linhas Desenhadas': line_data_json,
                'Formato Matriz': self.current_layout_format
            }
            # Preenche as colunas de técnica com False por padrão
            for tech_name in self.tecnicas_checkboxes.keys():
                new_row[self._colname_for(tech_name)] = False

            df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
            
            self._save_sheet(excel_file_path, ABA_MINHAS_VISOES, df)

            messagebox.showinfo("Sucesso", "Números selecionados e detalhes da técnica salvos com sucesso no Excel!")
            self.update_log(f"Dados salvos no Excel: {nome_tecnica}, Números: {selected_numbers_json}, Linhas: {line_data_json}, Formato: {self.current_layout_format}.")

            self._clear_markings()
            self.nome_tecnica_entry.delete(0, tk.END)
            self.data_alvo_entry.delete(0, tk.END)
            self.descricao_tecnica_text.delete(1.0, tk.END)
            self.data_feito_entry.delete(0, tk.END)
            self.data_feito_entry.insert(0, pd.Timestamp.now().strftime('%d/%m/%Y'))
            self._update_selected_numbers_display()

        except PermissionError:
            messagebox.showerror(
                "Arquivo em uso",
                f"O arquivo Excel '{excel_file_path}' está em uso. Por favor, feche-o e tente novamente."
            )
            logging.error("Excel bloqueado por outro processo ao salvar números selecionados.")
        except Exception as e:
            messagebox.showerror("Erro ao Salvar", f"Ocorreu um erro ao salvar os dados no Excel: {e}")
            logging.error(f"Erro ao salvar números selecionados e detalhes da técnica no Excel: {e}")

    def refresh_strategies_list(self):
        """Recarrega a lista de técnicas (checkboxes) a partir do Excel (apenas as 'Ativa' == True)."""
        try:
            if not os.path.exists(ARQUIVO_EXCEL_PRINCIPAL) or os.path.getsize(ARQUIVO_EXCEL_PRINCIPAL) == 0:
                self.update_log("Excel principal não encontrado ou vazio. Limpando lista de técnicas.")
                for w in self.tech_frame_inner.winfo_children():
                    w.destroy()
                self.tecnicas_checkboxes.clear()
                self._check_guess_button_state()
                return

            # Lê a aba de estratégias
            df = pd.read_excel(ARQUIVO_EXCEL_PRINCIPAL, sheet_name=ABA_ESTRATEGIAS, dtype=str, engine='openpyxl')
            if df.empty:
                self.update_log("Aba de estratégias vazia. Limpando lista de técnicas.")
                for w in self.tech_frame_inner.winfo_children():
                    w.destroy()
                self.tecnicas_checkboxes.clear()
                self._check_guess_button_state()
                return

            # Normaliza colunas importantes
            cols_lower = {c.lower(): c for c in df.columns}
            nome_col = cols_lower.get('nome_estrategia') or cols_lower.get('nome') or 'Nome_Estrategia'
            ativa_col = cols_lower.get('ativa') or 'Ativa'

            # Converte 'Ativa' para booleano e filtra
            if ativa_col not in df.columns:
                df[ativa_col] = False
            # Verifica valores que representam True (case-insensitive)
            active_df = df[df[ativa_col].astype(str).str.lower().isin(['true', '1', 'sim', 'yes'])]

            # Reconstroi os checkboxes
            for w in self.tech_frame_inner.winfo_children():
                w.destroy()
            self.tecnicas_checkboxes.clear()

            for _, row in active_df.iterrows():
                nome = str(row.get(nome_col, "")).strip()
                if not nome:
                    continue
                var = tk.BooleanVar(value=False)
                var.trace_add("write", self._update_selected_techniques_count)
                self.tecnicas_checkboxes[nome] = var
                chk = ttk.Checkbutton(self.tech_frame_inner, text=nome, variable=var)
                chk.pack(anchor="w", padx=5, pady=2)

            self._check_guess_button_state()
            self.update_log("Lista de técnicas (ativas) recarregada com sucesso.")

        except FileNotFoundError:
            self.update_log("Excel principal não encontrado ao recarregar técnicas. A lista de técnicas permanecerá vazia.")
            for w in self.tech_frame_inner.winfo_children(): # Garante que a UI esteja limpa
                w.destroy()
            self.tecnicas_checkboxes.clear()
            self._check_guess_button_state()
        except ValueError: # Aba não encontrada ou problema de leitura
            self.update_log(f"Aba '{ABA_ESTRATEGIAS}' não encontrada ou formato inválido ao carregar técnicas. A lista de técnicas permanecerá vazia.")
            for w in self.tech_frame_inner.winfo_children(): # Garante que a UI esteja limpa
                w.destroy()
            self.tecnicas_checkboxes.clear()
            self._check_guess_button_state()
        except Exception as e:
            logging.exception("Erro ao recarregar lista de técnicas.")
            messagebox.showerror("Erro", f"Não foi possível recarregar as técnicas:\n{e}")
    
    def _add_technique_to_list(self, technique_name):
        """
        Adiciona uma nova técnica à lista de checkboxes se ela não existir.
        Esta função é chamada quando o usuário salva uma nova técnica na tela principal.
        """
        if technique_name not in self.tecnicas_checkboxes:
            var = tk.BooleanVar(value=False)
            var.trace_add("write", self._update_selected_techniques_count)
            self.tecnicas_checkboxes[technique_name] = var
            
            next_row = len(self.tecnicas_checkboxes) - 1
            chk = ttk.Checkbutton(self.tech_frame_inner, text=technique_name, variable=var)
            chk.pack(anchor="w", padx=5, pady=2)
            
            self.update_log(f"Técnica '{technique_name}' adicionada à lista de seleção em tempo real.")
            self.tech_frame_inner.update_idletasks()
            self.lista_tecnicas_frame.winfo_children()[0].config(scrollregion=self.lista_tecnicas_frame.winfo_children()[0].bbox("all"))
            self._check_guess_button_state()

            excel_file_path = ARQUIVO_EXCEL_PRINCIPAL
            try:
                # Tenta carregar o DataFrame existente ou cria um novo
                try:
                    df = pd.read_excel(excel_file_path, sheet_name=ABA_MINHAS_VISOES, engine='openpyxl')
                except (FileNotFoundError, ValueError):
                    df = pd.DataFrame(columns=COLUMNS_MINHAS_VISOES)
                
                col_name = self._colname_for(technique_name)
                if col_name not in df.columns:
                    df[col_name] = ''
                    # Agora, apenas salva a aba com a nova coluna
                    self._save_sheet(excel_file_path, ABA_MINHAS_VISOES, df)
                    self.update_log(f"Coluna '{col_name}' adicionada ao Excel para nova técnica.")

            except PermissionError:
                messagebox.showerror(
                    "Arquivo em uso",
                    f"O arquivo Excel '{excel_file_path}' está em uso. Por favor, feche-o e tente novamente."
                )
                logging.error("Excel bloqueado por outro processo ao adicionar técnica.")
            except Exception as e:
                logging.error(f"Erro ao adicionar nova técnica '{technique_name}' ao Excel: {e}")
    
    def _update_selected_techniques_count(self, *args):
        """Atualiza a contagem de técnicas selecionadas e notifica a variável de controle."""
        count = sum(1 for var in self.tecnicas_checkboxes.values() if var.get())
        self.selected_techniques_count_var.set(count)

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
        
        techniques_selected = self.selected_techniques_count_var.get() > 0

        if is_chute_valid and techniques_selected:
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

    def _save_my_guess(self):
        """
        Salva o chute do usuário, associando-o às técnicas selecionadas.
        """
        chute_str = self.chute_text_var.get().strip()
        
        chute_numbers = []
        try:
            cleaned_chute_str = re.sub(r'[^\d,]', '', chute_str)
            chute_numbers_raw = [int(n.strip()) for n in cleaned_chute_str.split(',') if n.strip().isdigit()]

            if len(chute_numbers_raw) != 6:
                messagebox.showwarning("Chute Inválido", "O chute deve conter exatamente 6 números.")
                logging.warning(f"Chute inválido: '{chute_str}' - Quantidade de números incorreta.")
                return
            
            # Verifica números repetidos
            if len(chute_numbers_raw) != len(set(chute_numbers_raw)):
                messagebox.showwarning("Chute Inválido", "O chute contém números repetidos. Por favor, insira números únicos.")
                logging.warning(f"Chute inválido: '{chute_str}' - Números repetidos.")
                return

            if not all(1 <= n <= 60 for n in chute_numbers_raw):
                messagebox.showwarning("Chute Inválido", "Os números do chute devem estar entre 1 e 60.")
                logging.warning(f"Chute inválido: '{chute_str}' - Números fora do intervalo.")
                return
            
            chute_numbers = sorted(chute_numbers_raw) # Ordena para consistência no salvamento

        except ValueError as ve:
            messagebox.showwarning("Chute Inválido", f"Formato de chute inválido: {ve}. Insira 6 números separados por vírgula (ex: 1,10,20,30,40,50).")
            logging.warning(f"Chute inválido: '{chute_str}' - {ve}")
            return

        selected_techniques = [name for name, var in self.tecnicas_checkboxes.items() if var.get()]

        if not selected_techniques:
            messagebox.showwarning("Seleção Necessária", "Por favor, selecione ao menos uma técnica na 'Lista Técnicas' para associar ao seu chute.")
            logging.warning("Tentativa de salvar chute sem técnicas selecionadas.")
            return

        try:
            excel_file_path = ARQUIVO_EXCEL_PRINCIPAL
            
            df = pd.DataFrame()
            try:
                df = pd.read_excel(excel_file_path, sheet_name=ABA_MINHAS_VISOES, engine='openpyxl')
                # Garante que todas as colunas esperadas existam
                for col in COLUMNS_MINHAS_VISOES:
                    if col not in df.columns:
                        df[col] = '' # Adiciona colunas ausentes
            except (FileNotFoundError, ValueError):
                self.update_log(f"Arquivo '{excel_file_path}' ou aba '{ABA_MINHAS_VISOES}' não encontrados. Criando novo DataFrame com colunas padrão.")
                df = pd.DataFrame(columns=COLUMNS_MINHAS_VISOES)
            
            for tech_name in self.tecnicas_checkboxes.keys():
                col_name = self._colname_for(tech_name)
                if col_name not in df.columns:
                    df[col_name] = False

            new_row_data= {
                'Meu Chute': ", ".join(map(str, chute_numbers)),
                'Ordem Tecnicas Aplicadas': ", ".join(selected_techniques)
            }
            for col in df.columns: # Preenche todas as colunas existentes, mesmo as não usadas diretamente no new_row_data
                if col not in new_row_data:
                    new_row_data[col] = ''
            for tech in selected_techniques: # Garante que as técnicas selecionadas estejam marcadas como True
                new_row_data[self._colname_for(tech)] = True

            df = pd.concat([df, pd.DataFrame([new_row_data])], ignore_index=True)
            
            self._save_sheet(excel_file_path, ABA_MINHAS_VISOES, df)

            messagebox.showinfo("Sucesso", "Seu chute foi salvo com sucesso no Excel!")
            self.update_log(f"Chute '{chute_str}' salvo com técnicas: {', '.join(selected_techniques)} no Excel.")
            
            self.chute_entry.delete(0, tk.END)
            for name, var in self.tecnicas_checkboxes.items():
                var.set(False)
            self._update_selected_techniques_count()

        except PermissionError:
            messagebox.showerror(
                "Arquivo em uso",
                f"O arquivo Excel '{excel_file_path}' está em uso. Por favor, feche-o e tente novamente."
            )
            logging.error("Excel bloqueado por outro processo ao salvar chute.")
        except Exception as e:
            messagebox.showerror("Erro ao Salvar Chute", f"Ocorreu um erro ao salvar o chute no Excel: {e}")
            logging.error(f"Erro ao salvar chute no Excel: {e}")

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
            self.analise_ai_window = Tela_IA_psiquica(master=self) # Instancia a Tela_IA_psiquica
            self.analise_ai_window.transient(self)
            self._center_child(self.analise_ai_window)
            self.analise_ai_window.grab_set()
            self.wait_window(self.analise_ai_window)
            self.update_log("Tela de Análise AI fechada.")
        except Exception as e:
            logging.exception("Falha ao abrir a tela de Análise AI. Verifique o console para mais detalhes.")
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
            df_historico_data = pd.DataFrame()
            if os.path.exists(excel_file_path) and os.path.getsize(excel_file_path) > 0:
                try:
                    df_historico_data = pd.read_excel(excel_file_path, sheet_name=ABA_MINHAS_VISOES, engine='openpyxl')
                    self.update_log(f"Dados da aba '{ABA_MINHAS_VISOES}' carregados para a tela de Histórico de Jogos.")
                except Exception as e:
                    logging.error(f"Erro ao carregar dados da aba '{ABA_MINHAS_VISOES}' para Histórico de Jogos: {e}")
                    messagebox.showerror("Erro de Leitura", f"Não foi possível ler os dados do Excel para o Histórico de Jogos: {e}")

            self.historico_jogos_window = HistoricoJogosApp(master=self, df_historico=df_historico_data)
            self.historico_jogos_window.transient(self)
            self._center_child(self.historico_jogos_window)
            self.historico_jogos_window.grab_set()
            self.wait_window(self.historico_jogos_window)
            self.update_log("Tela de Histórico de Jogos fechada.")
        except Exception as e:
            logging.exception("Falha ao abrir a tela de Histórico de Jogos. Verifique o console para mais detalhes.")
            messagebox.showerror("Erro", f"Não foi possível abrir a tela de Histórico de Jogos:\n{e}")


    def _open_excel(self):
        excel_file_path = ARQUIVO_EXCEL_PRINCIPAL
        if not os.path.exists(excel_file_path):
            messagebox.showwarning("Arquivo Não Encontrado", f"O arquivo Excel '{excel_file_path}' não foi encontrado.")
            self.update_log(f"Tentativa de abrir Excel falhou: arquivo '{excel_file_path}' não existe.")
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
        Finalização segura da aplicação.
        """
        if hasattr(self, '_animation_job_id') and self._animation_job_id is not None:
            self.after_cancel(self._animation_job_id)
            self._animation_job_id = None
            self.update_log("Animação pendente cancelada.")

        if self.animation_thread and self.animation_thread.is_alive():
            self.stop_animation_flag.set()
            try:
                self.animation_thread.join(timeout=2)
                if self.animation_thread.is_alive():
                    logging.warning("⚠️ Thread de animação pode não ter terminado. Forçando fechamento.")
            except Exception:
                pass
        self.update_log("Aplicação Laboratório de Palpites Esotérico encerrada.")
        self.destroy()

    @staticmethod
    def _ensure_excel_sheets_exist():
        """
        Garantes que todas as abas necessárias existam no arquivo Excel principal.
        Cria o arquivo e/ou as abas se não existirem.
        Esta é uma função estática para ser chamada antes da inicialização da app.
        """
        sheets_to_ensure = {
            ABA_MINHAS_VISOES: COLUMNS_MINHAS_VISOES,
            ABA_ESTRATEGIAS: COLUMNS_ESTRATEGIAS,
            ABA_HISTORICO_JOGOS: COLUMNS_HISTORICO_JOGOS,
            ABA_ANALISE_AI: COLUMNS_ANALISE_AI
        }

        excel_file_path = ARQUIVO_EXCEL_PRINCIPAL

        if not os.path.exists(excel_file_path) or os.path.getsize(excel_file_path) == 0:
            logging.info(f"Arquivo Excel principal '{excel_file_path}' não encontrado ou vazio. Criando novo arquivo com todas as abas.")
            try:
                # Cria um novo workbook openpyxl
                book = Workbook()
                # Remove a aba padrão 'Sheet' se ela foi criada automaticamente
                if 'Sheet' in book.sheetnames:
                    book.remove(book['Sheet'])

                for sheet_name, cols in sheets_to_ensure.items():
                    # Cria uma nova aba e escreve os cabeçalhos
                    ws = book.create_sheet(sheet_name)
                    ws.append(cols) # Adiciona os nomes das colunas como a primeira linha

                book.save(excel_file_path)
                logging.info(f"Arquivo Excel principal '{excel_file_path}' e abas iniciais criados com sucesso.")
            except Exception as e:
                logging.error(f"Erro ao criar arquivo Excel principal com abas: {e}")
        else:
            try:
                book = load_workbook(excel_file_path)
                existing_sheets = book.sheetnames
                
                for sheet_name, cols in sheets_to_ensure.items():
                    if sheet_name not in existing_sheets:
                        # Para adicionar uma nova aba a um workbook existente,
                        # o pandas ExcelWriter precisa do workbook já carregado e o modo 'a'
                        # com if_sheet_exists='overlay' é o correto para adicionar novas abas.
                        df_empty = pd.DataFrame(columns=cols)
                        with pd.ExcelWriter(excel_file_path, engine='openpyxl', mode='a', if_sheet_exists='overlay', book=book) as writer:
                            df_empty.to_excel(writer, sheet_name=sheet_name, index=False)
                        logging.info(f"Aba '{sheet_name}' adicionada ao arquivo Excel existente '{excel_file_path}'.")
                    else:
                        logging.info(f"Aba '{sheet_name}' já existe no arquivo Excel '{excel_file_path}'.")
            except Exception as e:
                logging.error(f"Erro ao verificar/adicionar abas ao Excel existente: {e}")


# ---------- Execução direta ----------
if __name__ == "__main__":
    os.makedirs("dados_processados", exist_ok=True)
    
    # Chama a função de garantia de abas no início da execução
    EsotericLabApp._ensure_excel_sheets_exist()

    app = EsotericLabApp()
    app.mainloop()
