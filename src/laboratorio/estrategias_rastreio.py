import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
import pandas as pd
import os
import logging
import uuid # Para gerar IDs únicos para estratégias
from datetime import datetime
import re # Para realce de sintaxe
import json # Para lidar com strings JSON em pandas
import random # Para mock data em testes
from openpyxl import load_workbook, Workbook # Importa Workbook também para criar novos workbooks

# Importa as classes e constantes do novo módulo de parser
from strategy_parser import (
    PREDEFINED_SETS, BUILTINS, Token, Tokenizer, ParseError,
    StrategyAstParser, Evaluator, StrategyEngine
)

# --- Configuração de Logging ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s: %(message)s')
logger = logging.getLogger(__name__) # Usa o logger do módulo

# --- Constantes e Paths ---
# O arquivo principal do Excel onde as estratégias serão salvas em uma aba dedicada
ARQUIVO_EXCEL_PRINCIPAL = os.path.join("dados_processados", "laboratorio_palpites_esoterico.xlsx")
ABA_ESTRATEGIAS = "Estrategias"

# Certifique-se de que a pasta 'dados_processados' exista
os.makedirs("dados_processados", exist_ok=True)

# --- Templates for Strategies ---
TEMPLATES = {
    "— selecione —": ("", ""),
    "Fibonacci (>=2)": (
        "COUNT_IN_SET(FIBONACCI_SET) >= 2",
        "Aprova quando 2 ou mais números sorteados são da sequência de Fibonacci."
    ),
    "Moldura (>=4)": (
        "COUNT_IN_SET(MOLDURA_MATRIX) >= 4",
        "Aprova quando 4 ou mais números sorteados estão na borda (moldura) da matriz 6x10."
    ),
    "Sequência de 3 OU 4 primos": (
        "HAS_SEQUENCE(3) OR COUNT_IN_SET(PRIMOS_SET) >= 4",
        "Aprova se houver uma sequência de 3 números consecutivos no sorteio OU se 4 ou mais números sorteados forem primos."
    ),
    "Repete com anterior": (
        "CONTAINS_ANY(GET_PREVIOUS_CONTEST_NUMBERS(1))",
        "Aprova se houver ao menos 1 número que repete do concurso imediatamente anterior."
    ),
    "Soma dos números < 150": (
        "SUM_NUMBERS() < 150",
        "Aprova se a soma dos números sorteados for menor que 150."
    ),
    "Média dos números > 30": (
        "AVERAGE_NUMBERS() > 30",
        "Aprova se a média dos números sorteados for maior que 30."
    ),
    "Possui par consecutivo": (
        "HAS_PAIR()",
        "Aprova se o sorteio contiver pelo menos um par de números consecutivos (ex: 10, 11)."
    ),
    "Número 7 é primo": (
        "IS_PRIME(7)",
        "Verifica se o número 7 é primo. (Exemplo de uso de IS_PRIME)"
    ),
    "Número 21 é Fibonacci": (
        "IS_FIBONACCI(21)",
        "Verifica se o número 21 é Fibonacci. (Exemplo de uso de IS_FIBONACCI)"
    ),
    "Número 11 está na Moldura": (
        "IS_MOLDURA(11)",
        "Verifica se o número 11 está na moldura da matriz."
    ),
    "Número 51 está no L": (
        "IS_L_SHAPE(51)",
        "Verifica se o número 51 está no formato L da matriz."
    ),
    "Número 5 está no conjunto Fibonacci": (
        "IN_SET(5, FIBONACCI_SET)",
        "Verifica se o número 5 está no conjunto Fibonacci."
    ),
    "Contagem de Ímpares > 3": (
        "ODD_COUNT() > 3",
        "Aprova se houver mais de 3 números ímpares no sorteio."
    ),
    "Contagem de Pares < 3": (
        "EVEN_COUNT() < 3",
        "Aprova se houver menos de 3 números pares no sorteio."
    ),
    "Balanço Alto/Baixo (threshold 30)": (
        "HIGH_LOW_BALANCE(30)",
        "Aprova se o balanço de números altos (>30) e baixos (<=30) for equilibrado (diferença <= 1)."
    ),
    "Repete em 2 anteriores": (
        "ANY_REPEATS(2)",
        "Aprova se algum número repete em qualquer um dos 2 concursos anteriores."
    ),
}


# --- EstrategiasRastreioApp Class ---
class EstrategiasRastreioApp(tk.Toplevel):
    def __init__(self, master=None):
        super().__init__(master)
        self.master = master
        self.title("Gerenciamento de Estratégias de Rastreio")
        self.geometry("1000x750") # Aumentado para melhor visualização
        self.resizable(True, True)
        self.protocol("WM_DELETE_WINDOW", self._on_closing)

        # Dicionário para armazenar estratégias em memória (ID_Estrategia -> dados)
        self.strategies = {}
        self.selected_strategy_id = None # ID da estratégia atualmente selecionada/editada
        self._listbox_ids = [] # Lista paralela de IDs para a Listbox

        # Inicializa o StrategyEngine (o historical_data será passado nos métodos de teste/execução)
        self.strategy_engine = StrategyEngine(PREDEFINED_SETS, BUILTINS)

        self._setup_ui()
        self._load_strategies_from_excel() # Esta função agora lida com a criação da aba se necessário
        self._populate_strategy_listbox()
        self._update_button_states() # Atualiza estados iniciais dos botões
        logger.info("Tela de Gerenciamento de Estratégias de Rastreio iniciada.")

    def _setup_ui(self):
        """Configura a interface do usuário da tela de estratégias."""
        self.grid_columnconfigure(0, weight=1) # Painel esquerdo (lista)
        self.grid_columnconfigure(1, weight=2) # Painel direito (detalhes)
        self.grid_rowconfigure(1, weight=1) # Linha principal de conteúdo

        # Topo da Janela
        top_frame = ttk.Frame(self)
        top_frame.grid(row=0, column=0, columnspan=2, pady=10, sticky="ew")
        top_frame.grid_columnconfigure(0, weight=1)
        top_frame.grid_columnconfigure(1, weight=0)
        top_frame.grid_columnconfigure(2, weight=0)

        ttk.Label(top_frame, text="Gerenciamento de Estratégias de Rastreio", font=("Inter", 16, "bold")).grid(row=0, column=0, sticky="w", padx=10)
        
        # Botões de Exportar/Importar
        ttk.Button(top_frame, text="Exportar JSON", command=self._export_strategies_to_json).grid(row=0, column=1, padx=5, sticky="e")
        ttk.Button(top_frame, text="Importar JSON", command=self._import_strategies_from_json).grid(row=0, column=2, padx=5, sticky="e")
        ttk.Button(top_frame, text="Voltar", command=self._on_closing).grid(row=0, column=3, padx=10, sticky="e")


        # Painel de Gerenciamento de Estratégias (Esquerda)
        left_panel = ttk.LabelFrame(self, text="Listas Estratégias", padding="10")
        left_panel.grid(row=1, column=0, sticky="nsew", padx=10, pady=10)
        left_panel.grid_rowconfigure(0, weight=1) # Listbox
        left_panel.grid_columnconfigure(0, weight=1)

        self.strategy_listbox = tk.Listbox(left_panel, height=15, selectmode=tk.SINGLE, font=("Inter", 10))
        self.strategy_listbox.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        self.strategy_listbox.bind("<<ListboxSelect>>", self._on_strategy_select)

        list_scrollbar = ttk.Scrollbar(left_panel, orient="vertical", command=self.strategy_listbox.yview)
        list_scrollbar.grid(row=0, column=1, sticky="ns")
        self.strategy_listbox.config(yscrollcommand=list_scrollbar.set)

        button_frame_left = ttk.Frame(left_panel)
        button_frame_left.grid(row=1, column=0, columnspan=2, pady=5)
        ttk.Button(button_frame_left, text="Adicionar Nova", command=self._add_new_strategy).pack(side="left", padx=5)
        self.edit_strategy_btn = ttk.Button(button_frame_left, text="Editar Selecionada", command=self._edit_selected_strategy, state=tk.DISABLED)
        self.edit_strategy_btn.pack(side="left", padx=5)
        self.delete_strategy_btn = ttk.Button(button_frame_left, text="Excluir Selecionada", command=self._delete_selected_strategy, state=tk.DISABLED)
        self.delete_strategy_btn.pack(side="left", padx=5)

        # Painel de Detalhes e Edição da Estratégia (Direita)
        right_panel = ttk.LabelFrame(self, text="Detalhes e Edição da Estratégia", padding="10")
        right_panel.grid(row=1, column=1, sticky="nsew", padx=10, pady=10)
        right_panel.grid_columnconfigure(1, weight=1) # Campos de entrada
        right_panel.grid_rowconfigure(5, weight=1) # Lógica de Cálculo (ScrolledText)

        current_row = 0

        # Nome da Estratégia
        ttk.Label(right_panel, text="Nome da Estratégia:").grid(row=current_row, column=0, sticky="w", padx=5, pady=2)
        self.name_entry = ttk.Entry(right_panel, font=("Inter", 10), state=tk.DISABLED)
        self.name_entry.grid(row=current_row, column=1, sticky="ew", padx=5, pady=2)
        
        # Checkbutton "Ativa"
        self.active_var = tk.BooleanVar(value=False)
        self.active_chk = ttk.Checkbutton(right_panel, text="Ativa", variable=self.active_var, state=tk.DISABLED)
        self.active_chk.grid(row=current_row, column=2, sticky="w", padx=5)
        current_row += 1

        # Descrição da Estratégia
        ttk.Label(right_panel, text="Descrição:").grid(row=current_row, column=0, sticky="nw", padx=5, pady=2)
        self.description_text = scrolledtext.ScrolledText(right_panel, height=4, font=("Inter", 10), state=tk.DISABLED, wrap=tk.WORD)
        self.description_text.grid(row=current_row, column=1, columnspan=2, sticky="ew", padx=5, pady=2)
        current_row += 1

        # Template Combobox
        template_row_frame = ttk.Frame(right_panel)
        template_row_frame.grid(row=current_row, column=0, columnspan=3, sticky="ew", pady=(0,4))
        ttk.Label(template_row_frame, text="Template:").pack(side="left", padx=5)
        self.template_cb = ttk.Combobox(template_row_frame, state="readonly", values=list(TEMPLATES.keys()), width=40) # Aumentei a largura
        self.template_cb.current(0)
        self.template_cb.pack(side="left", padx=6, fill=tk.X, expand=True)
        self.template_cb.bind("<<ComboboxSelected>>", self._apply_template)
        current_row += 1

        # --- Builder de Blocos (Nova Seção) ---
        builder_frame = ttk.LabelFrame(right_panel, text="Construtor de Lógica", padding="5")
        builder_frame.grid(row=current_row, column=0, columnspan=3, sticky="ew", padx=5, pady=5)
        builder_frame.grid_columnconfigure(0, weight=1) # Para combobox de funções
        builder_frame.grid_columnconfigure(1, weight=1) # Para combobox de conjuntos
        builder_frame.grid_columnconfigure(2, weight=0) # Para campo de número

        # Linha 1 do Builder: Funções e Conjuntos
        builder_row1 = ttk.Frame(builder_frame)
        builder_row1.grid(row=0, column=0, columnspan=3, sticky="ew", pady=2)
        
        ttk.Label(builder_row1, text="Função:").pack(side="left", padx=2)
        self.builder_func_cb = ttk.Combobox(builder_row1, state="readonly", values=sorted(list(BUILTINS.keys())))
        self.builder_func_cb.pack(side="left", padx=2, fill=tk.X, expand=True)
        
        ttk.Label(builder_row1, text="Conjunto:").pack(side="left", padx=2)
        self.builder_set_cb = ttk.Combobox(builder_row1, state="readonly", values=sorted(list(PREDEFINED_SETS.keys())))
        self.builder_set_cb.pack(side="left", padx=2, fill=tk.X, expand=True)
        
        ttk.Label(builder_row1, text="Valor/N:").pack(side="left", padx=2)
        self.builder_num_entry = ttk.Entry(builder_row1, width=8)
        self.builder_num_entry.pack(side="left", padx=2)

        # Linha 2 do Builder: Botões de Inserção
        builder_row2 = ttk.Frame(builder_frame)
        builder_row2.grid(row=1, column=0, columnspan=3, sticky="ew", pady=2)
        
        ttk.Button(builder_row2, text="Inserir Função", command=self._insert_function_from_builder).pack(side="left", padx=2)
        ttk.Button(builder_row2, text="Inserir Conjunto", command=self._insert_set_from_builder).pack(side="left", padx=2)
        ttk.Button(builder_row2, text="Inserir Número", command=self._insert_number_from_builder).pack(side="left", padx=2)
        
        # Linha 3 do Builder: Operadores
        builder_row3 = ttk.Frame(builder_frame)
        builder_row3.grid(row=2, column=0, columnspan=3, sticky="ew", pady=2)
        
        ttk.Button(builder_row3, text="AND", command=lambda: self._insert_text("AND")).pack(side="left", padx=2)
        ttk.Button(builder_row3, text="OR", command=lambda: self._insert_text("OR")).pack(side="left", padx=2)
        ttk.Button(builder_row3, text="NOT", command=lambda: self._insert_text("NOT")).pack(side="left", padx=2)
        ttk.Button(builder_row3, text="==", command=lambda: self._insert_text("==")).pack(side="left", padx=2)
        ttk.Button(builder_row3, text="!=", command=lambda: self._insert_text("!=")).pack(side="left", padx=2)
        ttk.Button(builder_row3, text=">", command=lambda: self._insert_text(">")).pack(side="left", padx=2)
        ttk.Button(builder_row3, text="<", command=lambda: self._insert_text("<")).pack(side="left", padx=2)
        ttk.Button(builder_row3, text=">=", command=lambda: self._insert_text(">=")).pack(side="left", padx=2)
        ttk.Button(builder_row3, text="<=", command=lambda: self._insert_text("<=")).pack(side="left", padx=2)
        ttk.Button(builder_row3, text="(", command=lambda: self._insert_text("(")).pack(side="left", padx=2)
        ttk.Button(builder_row3, text=")", command=lambda: self._insert_text(")")).pack(side="left", padx=2)
        ttk.Button(builder_row3, text=",", command=lambda: self._insert_text(",")).pack(side="left", padx=2)
        current_row += 1 # Incrementa após o builder_frame

        # Lógica de Cálculo
        ttk.Label(right_panel, text="Lógica de Cálculo (Mini-linguagem):").grid(row=current_row, column=0, sticky="nw", padx=5, pady=2)
        
        # Ajuda da Mini-Linguagem (Tooltip/Label)
        self.help_label = ttk.Label(right_panel, text="ⓘ Ajuda", foreground="blue", cursor="hand2") # Alterado de "hand" para "hand2"
        self.help_label.grid(row=current_row, column=2, sticky="e", padx=5, pady=2)
        self.help_label.bind("<Button-1>", self._show_mini_language_help)
        current_row += 1

        self.logic_text = scrolledtext.ScrolledText(right_panel, height=8, font=("Inter", 10), state=tk.DISABLED, wrap=tk.WORD)
        self.logic_text.grid(row=current_row, column=0, columnspan=3, sticky="nsew", padx=5, pady=2)
        self.logic_text.bind("<KeyRelease>", self._on_logic_key) # Bind para realce de sintaxe
        self._setup_syntax_highlighting_tags() # Configura as tags de realce
        current_row += 1

        button_frame_right = ttk.Frame(right_panel)
        button_frame_right.grid(row=current_row, column=0, columnspan=3, pady=5)
        self.test_logic_btn = ttk.Button(button_frame_right, text="Testar Cálculo", command=self._test_strategy_logic, state=tk.DISABLED)
        self.test_logic_btn.pack(side="left", padx=5)
        self.save_strategy_btn = ttk.Button(button_frame_right, text="Salvar Estratégia", command=self._save_current_strategy, state=tk.DISABLED)
        self.save_strategy_btn.pack(side="left", padx=5)
        current_row += 1

        # Painel de Métricas
        metrics_panel = ttk.LabelFrame(right_panel, text="Métricas da Estratégia", padding="10")
        metrics_panel.grid(row=current_row, column=0, columnspan=3, sticky="ew", padx=5, pady=5)
        metrics_panel.grid_columnconfigure(1, weight=1)

        ttk.Label(metrics_panel, text="Taxa de Detecção:").grid(row=0, column=0, sticky="w", padx=5, pady=2)
        self.detection_rate_entry = ttk.Entry(metrics_panel, font=("Inter", 10), state="readonly")
        self.detection_rate_entry.grid(row=0, column=1, sticky="ew", padx=5, pady=2)

        ttk.Label(metrics_panel, text="Confiança:").grid(row=1, column=0, sticky="w", padx=5, pady=2)
        self.confidence_entry = ttk.Entry(metrics_panel, font=("Inter", 10), state="readonly")
        self.confidence_entry.grid(row=1, column=1, sticky="ew", padx=5, pady=2)
        current_row += 1 # Incrementa após o metrics_panel

        # Painel de Trace (Explicabilidade)
        trace_panel = ttk.LabelFrame(right_panel, text="Log de Avaliação (Trace)", padding="5")
        trace_panel.grid(row=current_row, column=0, columnspan=3, sticky="nsew", padx=5, pady=5)
        trace_panel.grid_rowconfigure(0, weight=1)
        trace_panel.grid_columnconfigure(0, weight=1)

        self.trace_output_text = scrolledtext.ScrolledText(trace_panel, height=6, font=("Inter", 9), state='disabled', wrap=tk.WORD)
        self.trace_output_text.grid(row=0, column=0, sticky="nsew")
        current_row += 1
        
        # Realiza o realce inicial
        self._highlight_logic()

    def _insert_text(self, text_to_insert):
        """Insere o texto no ScrolledText da lógica e foca nele."""
        self.logic_text.insert(tk.INSERT, text_to_insert + " ")
        self.logic_text.focus_set()
        self._on_logic_key() # Trigger highlighting

    def _insert_function_from_builder(self):
        func_name = self.builder_func_cb.get()
        if func_name:
            # Tenta inferir a assinatura para adicionar parênteses e vírgulas
            func = BUILTINS.get(func_name)
            # A função BUILTINS agora é um dicionário de lambdas, não de funções com __signature__
            # Então, vamos usar uma heurística simples para os argumentos
            # A maioria das funções built-in tem 0, 1 ou 2 argumentos.
            # Poderíamos mapear as assinaturas esperadas aqui.
            if func_name == "CONTAINS_ANY" or func_name == "COUNT_IN_SET" or func_name == "IN_SET":
                self._insert_text(f"{func_name}(CONJUNTO_OU_LISTA)")
            elif func_name == "GET_PREVIOUS_CONTEST_NUMBERS" or func_name == "HAS_SEQUENCE" or func_name == "HIGH_LOW_BALANCE" or func_name == "ANY_REPEATS":
                self._insert_text(f"{func_name}(N)")
            elif func_name == "IS_PRIME" or func_name == "IS_FIBONACCI" or func_name == "IS_MOLDURA" or func_name == "IS_L_SHAPE":
                self._insert_text(f"{func_name}(NUMERO)")
            else: # Funções sem argumentos
                self._insert_text(f"{func_name}()")
            self.builder_func_cb.set("") # Clear combobox
        
    def _insert_set_from_builder(self):
        set_name = self.builder_set_cb.get()
        if set_name:
            self._insert_text(set_name)
            self.builder_set_cb.set("") # Clear combobox

    def _insert_number_from_builder(self):
        num_str = self.builder_num_entry.get().strip()
        if num_str.isdigit():
            self._insert_text(num_str)
            self.builder_num_entry.delete(0, tk.END) # Clear entry

    def _show_mini_language_help(self, event=None):
        """Exibe uma messagebox com a ajuda da mini-linguagem."""
        help_text = """
        Mini-linguagem de Estratégias:

        Operadores Lógicos:
        AND, OR, NOT

        Operadores de Comparação:
        ==, !=, >, <, >=, <=

        Números:
        Literais numéricos (ex: 10, 55)

        Conjuntos Pré-definidos:
        FIBONACCI_SET, PRIMOS_SET, MOLDURA_MATRIX, L_SHAPE_MATRIX

        Funções Built-in (use com parênteses e argumentos):
        - CONTAINS_ANY(CONJUNTO_OU_LISTA): Verifica se os números atuais contêm algum do conjunto/lista.
        - COUNT_IN_SET(CONJUNTO_OU_LISTA): Conta números atuais no conjunto/lista.
        - SUM_NUMBERS(): Soma os números atuais.
        - AVERAGE_NUMBERS(): Média dos números atuais.
        - HAS_PAIR(): Verifica se há par consecutivo.
        - HAS_SEQUENCE(LENGTH): Verifica sequência de 'LENGTH' números.
        - GET_PREVIOUS_CONTEST_NUMBERS(OFFSET): Números de concurso anterior (OFFSET).
        - IS_PRIME(N): N é primo?
        - IS_FIBONACCI(N): N é Fibonacci?
        - IS_MOLDURA(N): N está na moldura 6x10?
        - IS_L_SHAPE(N): N está no L 6x10?
        - IN_SET(N, CONJUNTO_OU_LISTA): N pertence ao conjunto/lista?
        - ODD_COUNT(): Conta números ímpares atuais.
        - EVEN_COUNT(): Conta números pares atuais.
        - HIGH_LOW_BALANCE(THRESHOLD): Balanço de altos/baixos (threshold).
        - ANY_REPEATS(OFFSET_COUNT): Repete em 'OFFSET_COUNT' anteriores?

        Exemplos:
        COUNT_IN_SET(PRIMOS_SET) >= 3 AND HAS_SEQUENCE(2)
        NOT IS_PRIME(1)
        SUM_NUMBERS() < 200 OR ODD_COUNT() == 3
        """
        messagebox.showinfo("Ajuda da Mini-Linguagem", help_text)

    def _setup_syntax_highlighting_tags(self):
        """Configures the tags for syntax highlighting."""
        self._syn_tags = {
            "kw":  {"foreground":"#8040ff"},   # AND, OR, NOT
            "fn":  {"foreground":"#0066cc"},   # CONTAINS_ANY, COUNT_IN_SET...
            "id":  {"foreground":"#006400"},   # FIBONACCI_SET etc.
            "num": {"foreground":"#aa0000"},
            "op":  {"foreground":"#888888"},   # ==, >=, (, ), ,
            "err": {"background":"#ffefef"}, # Light red background for errors
        }
        for name, cfg in self._syn_tags.items():
            self.logic_text.tag_configure(name, **cfg)

    def _on_logic_key(self, _evt=None):
        """Schedules syntax highlighting after a key release."""
        if hasattr(self, "_hl_job"): 
            self.after_cancel(self._hl_job)
        self._hl_job = self.after(120, self._highlight_logic)

    def _highlight_logic(self):
        """Applies syntax highlighting to the logic text."""
        text = self.logic_text.get("1.0", "end-1c")
        
        # Remove all existing tags
        for tag in self._syn_tags.keys():
            self.logic_text.tag_remove(tag, "1.0", "end")

        # Define regex patterns for different token types
        fn_names = set(BUILTINS.keys())
        kw_names = {"AND", "OR", "NOT"}
        set_names = set(PREDEFINED_SETS.keys())

        kw_pat  = re.compile(r"\b(AND|OR|NOT)\b", re.IGNORECASE)
        fn_pat  = re.compile(r"\b(" + "|".join(re.escape(f) for f in fn_names) + r")\b")
        id_pat  = re.compile(r"\b[A-Z_][A-Z0-9_]*\b") # General identifiers (for sets)
        num_pat = re.compile(r"\b\d+\b")
        op_pat  = re.compile(r"==|!=|>=|<=|>|<|\(|\)|,")

        lines = text.split("\n")
        for idx, line in enumerate(lines):
            line_num = idx + 1
            start_index = f"{line_num}.0"

            # Apply keyword highlighting (AND, OR, NOT)
            for m in kw_pat.finditer(line):
                self._tag_range("kw", start_index, m.start(), m.end())

            # Apply function highlighting
            for m in fn_pat.finditer(line):
                self._tag_range("fn", start_index, m.start(), m.end())

            # Apply identifier (set names) highlighting
            for m in id_pat.finditer(line):
                name_up = m.group(0).upper()
                # Only tag as 'id' if it's a predefined set name and not already a function or keyword
                if name_up in set_names and name_up not in fn_names and name_up not in kw_names: 
                    self._tag_range("id", start_index, m.start(), m.end())
            
            # Apply number highlighting
            for m in num_pat.finditer(line):
                self._tag_range("num", start_index, m.start(), m.end())

            # Apply operator highlighting
            for m in op_pat.finditer(line):
                self._tag_range("op", start_index, m.start(), m.end())
            
        # Global parenthesis balance check for error highlighting
        bal = 0
        for i,ch in enumerate(text):
            if ch == '(': bal += 1
            elif ch == ')': bal -= 1
            if bal < 0:
                # Highlight from this point to the end as error
                self.logic_text.tag_add("err", f"1.0+{i}c", "end")
                break
        if bal != 0:
            # If balance is not zero at the end, highlight the whole text
            self.logic_text.tag_add("err", "1.0", "end")


    def _tag_range(self, tag, line_start_index, char_start, char_end):
        """Applies a tag to a specific range within a line."""
        self.logic_text.tag_add(tag, f"{line_start_index}+{char_start}c", f"{line_start_index}+{char_end}c")

    def _load_strategies_from_excel(self):
        """Carrega as estratégias da aba 'Estrategias' do arquivo Excel principal."""
        try:
            if not os.path.exists(ARQUIVO_EXCEL_PRINCIPAL):
                # Se o arquivo principal não existe, cria-o com a aba Estrategias vazia
                logger.info(f"Arquivo Excel principal '{ARQUIVO_EXCEL_PRINCIPAL}' não encontrado. Criando novo arquivo com aba '{ABA_ESTRATEGIAS}'.")
                df_empty = pd.DataFrame(columns=[
                    'ID_Estrategia', 'Nome_Estrategia', 'Descricao_Estrategia', 'Logica_Calculo',
                    'Ativa', 'Taxa_Deteccao', 'Confianca', 'Data_Criacao', 'Data_Ultima_Edicao'
                ])
                # Cria um novo workbook e salva a aba
                with pd.ExcelWriter(ARQUIVO_EXCEL_PRINCIPAL, engine="openpyxl") as writer:
                    df_empty.to_excel(writer, sheet_name=ABA_ESTRATEGIAS, index=False)
                self.strategies = {}
                return

            # Tenta ler a aba específica
            try:
                df = pd.read_excel(ARQUIVO_EXCEL_PRINCIPAL, sheet_name=ABA_ESTRATEGIAS, dtype={'ID_Estrategia': str})
                # Garante que colunas booleanas sejam tratadas corretamente
                if 'Ativa' in df.columns:
                    df['Ativa'] = df['Ativa'].astype(bool)
                self.strategies = df.set_index('ID_Estrategia').to_dict(orient='index')
                logger.info(f"Estratégias carregadas da aba '{ABA_ESTRATEGIAS}': {len(self.strategies)} estratégias.")
            except ValueError: # Aba não encontrada
                logger.warning(f"Aba '{ABA_ESTRATEGIAS}' não encontrada em '{ARQUIVO_EXCEL_PRINCIPAL}'. Criando nova aba.")
                self._create_empty_strategies_sheet() # Chama a função para criar a aba
                self.strategies = {} # Garante que o dicionário esteja vazio após a criação da aba
        except Exception as e:
            # Substituído messagebox.showerror por logger.error
            logger.error(f"Erro ao carregar estratégias do Excel: {e}")
            self.strategies = {} # Garante que o dicionário esteja vazio em caso de erro

    def _create_empty_strategies_sheet(self):
        """Cria uma aba vazia para estratégias no arquivo Excel principal."""
        df_empty = pd.DataFrame(columns=[
            'ID_Estrategia', 'Nome_Estrategia', 'Descricao_Estrategia', 'Logica_Calculo',
            'Ativa', 'Taxa_Deteccao', 'Confianca', 'Data_Criacao', 'Data_Ultima_Edicao'
        ])
        
        # Carrega o workbook existente ou cria um novo se não existir
        try:
            if os.path.exists(ARQUIVO_EXCEL_PRINCIPAL) and os.path.getsize(ARQUIVO_EXCEL_PRINCIPAL) > 0:
                wb = load_workbook(ARQUIVO_EXCEL_PRINCIPAL)
            else:
                # Se o arquivo não existe, cria um workbook vazio em memória
                wb = Workbook() # Cria um novo workbook
                # Remove a aba padrão criada automaticamente pelo Workbook()
                if 'Sheet' in wb.sheetnames:
                    wb.remove(wb['Sheet'])
        except Exception as e:
            # Substituído messagebox.showerror por logger.error
            logger.error(f"Erro ao carregar/criar workbook para criar aba vazia: {e}")
            return

        # Salva na aba específica, substituindo se já existir
        # Usamos mode='a' e if_sheet_exists='replace' para garantir que a aba seja criada ou substituída
        with pd.ExcelWriter(ARQUIVO_EXCEL_PRINCIPAL, engine='openpyxl', mode='a', if_sheet_exists='replace') as writer:
            writer.book = wb # Passa o workbook carregado/criado para o writer
            df_empty.to_excel(writer, sheet_name=ABA_ESTRATEGIAS, index=False)
        logger.info(f"Aba '{ABA_ESTRATEGIAS}' criada/atualizada em '{ARQUIVO_EXCEL_PRINCIPAL}'.")


    def _save_strategies_to_excel(self):
        """Salva as estratégias na aba 'Estrategias' do arquivo Excel principal, preservando outras abas."""
        try:
            if not self.strategies:
                df = pd.DataFrame(columns=[
                    'ID_Estrategia', 'Nome_Estrategia', 'Descricao_Estrategia', 'Logica_Calculo',
                    'Ativa', 'Taxa_Deteccao', 'Confianca', 'Data_Criacao', 'Data_Ultima_Edicao'
                ])
            else:
                df = pd.DataFrame.from_dict(self.strategies, orient='index')
                df.index.name = 'ID_Estrategia'
                df = df.reset_index()
                # Garante que a coluna 'Ativa' seja booleana para salvar corretamente
                if 'Ativa' in df.columns:
                    df['Ativa'] = df['Ativa'].astype(bool)

            # Carrega o workbook existente para preservar outras abas
            if os.path.exists(ARQUIVO_EXCEL_PRINCIPAL) and os.path.getsize(ARQUIVO_EXCEL_PRINCIPAL) > 0:
                wb = load_workbook(ARQUIVO_EXCEL_PRINCIPAL)
            else:
                # Se o arquivo não existe, cria um novo workbook em memória
                wb = Workbook()
                if 'Sheet' in wb.sheetnames:
                    wb.remove(wb['Sheet']) # Remove a aba padrão
            
            # Salva o DataFrame na aba específica, substituindo se já existir
            with pd.ExcelWriter(ARQUIVO_EXCEL_PRINCIPAL, engine='openpyxl', mode='a', if_sheet_exists='replace') as writer:
                writer.book = wb # Passa o workbook carregado para o writer
                df.to_excel(writer, sheet_name=ABA_ESTRATEGIAS, index=False)
            
            logger.info(f"Estratégias salvas na aba '{ABA_ESTRATEGIAS}': {len(self.strategies)} estratégias.")
        except Exception as e:
            # Substituído messagebox.showerror por logger.error
            logger.error(f"Não foi possível salvar as estratégias no Excel: {e}")

    def _populate_strategy_listbox(self):
        """Preenche a Listbox com os nomes das estratégias, usando IDs para seleção."""
        self.strategy_listbox.delete(0, tk.END)
        self._listbox_ids = [] # Limpa a lista de IDs

        # Ordena por Data_Ultima_Edicao (decrescente) ou por Nome
        ordered_strategies = sorted(
            self.strategies.items(), 
            key=lambda kv: kv[1].get('Data_Ultima_Edicao', '') or kv[1].get('Nome_Estrategia', ''), 
            reverse=True
        )

        for s_id, data in ordered_strategies:
            self.strategy_listbox.insert(tk.END, data.get('Nome_Estrategia', '(sem nome)'))
            self._listbox_ids.append(s_id)
        logger.info("Listbox de estratégias populada.")

    def _on_strategy_select(self, _evt=None):
        """Carrega os detalhes da estratégia selecionada na Listbox usando o ID."""
        selected_indices = self.strategy_listbox.curselection()
        if not selected_indices:
            self.selected_strategy_id = None
            self._clear_fields()
            self._update_button_states()
            return

        idx = selected_indices[0]
        self.selected_strategy_id = self._listbox_ids[idx] # Obtém o ID da lista paralela
        
        if self.selected_strategy_id in self.strategies:
            strategy_data = self.strategies[self.selected_strategy_id]
            self._fill_fields(strategy_data)
        else:
            self.selected_strategy_id = None
            self._clear_fields()
            logger.warning(f"Estratégia com ID '{self.selected_strategy_id}' não encontrada no dicionário interno.")
        self._update_button_states()

    def _clear_fields(self):
        """Limpa todos os campos de detalhes da estratégia."""
        self.name_entry.config(state='normal')
        self.name_entry.delete(0, tk.END)
        self.description_text.config(state='normal')
        self.description_text.delete(1.0, tk.END)
        self.logic_text.config(state='normal')
        self.logic_text.delete(1.0, tk.END)
        self.detection_rate_entry.config(state='normal')
        self.detection_rate_entry.delete(0, tk.END)
        self.detection_rate_entry.config(state='readonly')
        self.confidence_entry.config(state='normal')
        self.confidence_entry.delete(0, tk.END)
        self.confidence_entry.config(state='readonly')
        self.active_var.set(False) # Clear active checkbox
        self._set_fields_state(tk.DISABLED)
        self.template_cb.current(0) # Reset template combobox
        
        # Limpa o trace output
        self.trace_output_text.config(state='normal')
        self.trace_output_text.delete(1.0, tk.END)
        self.trace_output_text.config(state='disabled')

        logger.info("Campos de detalhes da estratégia limpos.")

    def _fill_fields(self, data):
        """Preenche os campos de detalhes com os dados da estratégia."""
        self._clear_fields() # Limpa antes de preencher
        self.name_entry.config(state='normal')
        self.name_entry.insert(0, data.get('Nome_Estrategia', ''))
        self.description_text.config(state='normal')
        self.description_text.insert(1.0, data.get('Descricao_Estrategia', ''))
        self.logic_text.config(state='normal')
        self.logic_text.insert(1.0, data.get('Logica_Calculo', ''))
        
        # Métricas são somente leitura
        self.detection_rate_entry.config(state='normal')
        self.detection_rate_entry.insert(0, str(data.get('Taxa_Deteccao', '0.0')))
        self.detection_rate_entry.config(state='readonly')
        self.confidence_entry.config(state='normal')
        self.confidence_entry.delete(0, tk.END)
        self.confidence_entry.config(state='readonly')
        
        self.active_var.set(bool(data.get('Ativa', False))) # Set active checkbox
        
        self._set_fields_state(tk.DISABLED) # Desabilita após preencher, espera "Editar"
        self._highlight_logic() # Apply highlighting after filling logic text
        logger.info(f"Campos preenchidos com dados da estratégia: {data.get('Nome_Estrategia', '')}")

    def _set_fields_state(self, state):
        """Define o estado (normal/disabled) dos campos de edição."""
        self.name_entry.config(state=state)
        self.description_text.config(state=state)
        self.logic_text.config(state=state)
        self.test_logic_btn.config(state=state)
        self.save_strategy_btn.config(state=state)
        self.active_chk.config(state=state)

    def _update_button_states(self):
        """Atualiza o estado dos botões de ação com base na seleção e conteúdo."""
        is_selected = self.selected_strategy_id is not None
        self.edit_strategy_btn.config(state=tk.NORMAL if is_selected else tk.DISABLED)
        self.delete_strategy_btn.config(state=tk.NORMAL if is_selected else tk.DISABLED)
        
        logic_content_present = bool(self.logic_text.get("1.0", tk.END).strip())

        # Se não há estratégia selecionada (modo "Adicionar Nova")
        if self.selected_strategy_id is None:
            self._set_fields_state(tk.NORMAL) # Habilita todos os campos para nova entrada
            self.test_logic_btn.config(state=tk.NORMAL if logic_content_present else tk.DISABLED)
            self.save_strategy_btn.config(state=tk.NORMAL if logic_content_present and self.name_entry.get().strip() else tk.DISABLED)
        else: # Se há uma estratégia selecionada (modo "Visualizar/Editar")
            # Os campos de edição são desabilitados por padrão ao selecionar,
            # e só são habilitados quando "Editar Selecionada" é clicado.
            # A lógica de habilitação para Testar/Salvar é feita dentro de _edit_selected_strategy
            pass

    def _add_new_strategy(self):
        """Prepara a UI para adicionar uma nova estratégia."""
        self.selected_strategy_id = None
        self._clear_fields()
        self._set_fields_state(tk.NORMAL)
        self.name_entry.focus_set() # Coloca o foco no campo nome
        self.strategy_listbox.selection_clear(0, tk.END) # Desseleciona qualquer item na lista
        self._update_button_states() # Atualiza estados dos botões
        self._highlight_logic() # Initial highlight for empty text
        logger.info("Preparado para adicionar nova estratégia.")

    def _edit_selected_strategy(self):
        """Habilita a edição da estratégia atualmente selecionada."""
        if self.selected_strategy_id:
            self._set_fields_state(tk.NORMAL)
            self.name_entry.focus_set() # Coloca o foco no campo nome
            # Re-evaluate button states based on current content
            logic_content_present = bool(self.logic_text.get("1.0", tk.END).strip())
            self.test_logic_btn.config(state=tk.NORMAL if logic_content_present else tk.DISABLED)
            self.save_strategy_btn.config(state=tk.NORMAL if logic_content_present and self.name_entry.get().strip() else tk.DISABLED)
            logger.info(f"Habilitada edição para estratégia ID: {self.selected_strategy_id}")
        else:
            messagebox.showwarning("Nenhuma Seleção", "Por favor, selecione uma estratégia para editar.")
            logger.warning("Tentativa de editar sem seleção.")

    def _delete_selected_strategy(self):
        """Exclui a estratégia atualmente selecionada."""
        if self.selected_strategy_id:
            confirm = messagebox.askyesno(
                "Confirmar Exclusão",
                f"Tem certeza que deseja excluir a estratégia '{self.strategies[self.selected_strategy_id]['Nome_Estrategia']}'?"
            )
            if confirm:
                del self.strategies[self.selected_strategy_id]
                self.selected_strategy_id = None
                self._save_strategies_to_excel()
                self._populate_strategy_listbox()
                self._clear_fields()
                self._update_button_states()
                messagebox.showinfo("Exclusão Concluída", "Estratégia excluída com sucesso.")
                logger.info("Estratégia excluída.")
                # Notifica a janela pai para recarregar as estratégias
                if self.master and hasattr(self.master, 'refresh_strategies_list'):
                    self.master.refresh_strategies_list()
            else:
                logger.info("Exclusão de estratégia cancelada.")
        else:
            messagebox.showwarning("Nenhuma Seleção", "Por favor, selecione uma estratégia para excluir.")
            logger.warning("Tentativa de excluir sem seleção.")

    def _test_strategy_logic(self):
        """Realiza um pré-teste da lógica de cálculo da estratégia e exibe o trace."""
        logic_string = self.logic_text.get("1.0", tk.END).strip()
        if not logic_string:
            messagebox.showwarning("Lógica Vazia", "Por favor, insira a lógica de cálculo para testar.")
            return

        # Limpa o trace output antes de cada teste
        self.trace_output_text.config(state='normal')
        self.trace_output_text.delete(1.0, tk.END)
        self.trace_output_text.config(state='disabled')

        # Gerar dados de exemplo para teste
        mock_numbers = sorted(random.sample(range(1, 61), 6))
        mock_contest_id = 9999 # ID fictício para testes
        
        # Mock de dados históricos para o teste de GET_PREVIOUS_CONTEST_NUMBERS
        mock_historical_data = pd.DataFrame({
            'concurso': [9997, 9998, 9999, 10000],
            'numbers': [[1,2,3,4,5,6], [10,11,12,13,14,15], [20,21,22,23,24,25], [30,31,32,33,34,35]]
        })
        # Converte a coluna 'numbers' para strings JSON se ainda não for
        mock_historical_data['numbers'] = mock_historical_data['numbers'].apply(json.dumps)
        
        # Atualiza o historical_data no engine para o teste
        self.strategy_engine.historical_data = mock_historical_data

        try:
            result, trace_log = self.strategy_engine.run(logic_string, mock_numbers, contest_id=mock_contest_id, trace=True)
            
            # Exibe o log de trace
            self.trace_output_text.config(state='normal')
            self.trace_output_text.insert(tk.END, "--- Log de Avaliação (Trace) ---\n")
            self.trace_output_text.insert(tk.END, f"Números de Exemplo: {mock_numbers}\n\n")
            for node_repr, val in trace_log:
                self.trace_output_text.insert(tk.END, f"{node_repr} -> {val}\n")
            self.trace_output_text.insert(tk.END, f"\nResultado Final: {result}\n")
            self.trace_output_text.config(state='disabled')

            messagebox.showinfo(
                "Teste de Lógica - Sucesso",
                f"Teste de lógica bem-sucedido!\n\n"
                f"Resultado: {result}\n\n"
                f"Detalhes da avaliação no painel 'Log de Avaliação (Trace)'."
            )
            logger.info(f"Teste de lógica bem-sucedido. Resultado: {result}. Trace gerado.")
        except (ParseError, ValueError, SyntaxError) as e:
            messagebox.showerror(
                "Teste de Lógica - Erro",
                f"Erro no teste da lógica:\n\n{e}\n\n"
                f"Por favor, verifique a sintaxe e as palavras-chave da mini-linguagem."
            )
            logger.error(f"Erro no teste de lógica: {e}")
            # Highlight the error in the logic_text widget
            if isinstance(e, ParseError) and e.line is not None and e.col is not None:
                error_start = f"{e.line}.{e.col}"
                error_end = f"{e.line}.{e.col + 1}" # Highlight just one character for simplicity
                self.logic_text.tag_add("err", error_start, error_end)
                self.logic_text.see(error_start) # Scroll to error
        except Exception as e:
             messagebox.showerror(
                "Teste de Lógica - Erro Inesperado",
                f"Ocorreu um erro inesperado durante o teste:\n\n{e}\n\n"
                f"Consulte os logs para mais detalhes."
            )
             logger.critical(f"Erro inesperado durante o teste de lógica: {e}", exc_info=True)
        finally:
            self.strategy_engine.historical_data = None # Limpa após o teste


    def _save_current_strategy(self):
        """Salva a estratégia atual (nova ou editada)."""
        name = self.name_entry.get().strip()
        description = self.description_text.get(1.0, tk.END).strip()
        logic = self.logic_text.get(1.0, tk.END).strip()
        is_active = self.active_var.get()

        if not name or not logic:
            messagebox.showwarning("Campos Obrigatórios", "Nome da Estratégia e Lógica de Cálculo são obrigatórios.")
            return

        # Validação de nome duplicado
        for s_id, s_data in self.strategies.items():
            if s_data['Nome_Estrategia'] == name and s_id != self.selected_strategy_id:
                messagebox.showwarning("Nome Duplicado", f"Já existe uma estratégia com o nome '{name}'. Por favor, escolha um nome diferente.")
                return

        # Pré-teste obrigatório da lógica antes de salvar
        try:
            mock_numbers = sorted(random.sample(range(1, 61), 6))
            mock_contest_id = 9999 
            mock_historical_data = pd.DataFrame({
                'concurso': [9997, 9998, 9999, 10000],
                'numbers': [[1,2,3,4,5,6], [10,11,12,13,14,15], [20,21,22,23,24,25], [30,31,32,33,34,35]]
            })
            mock_historical_data['numbers'] = mock_historical_data['numbers'].apply(json.dumps)
            self.strategy_engine.historical_data = mock_historical_data 

            self.strategy_engine.run(logic, mock_numbers, contest_id=mock_contest_id)
            self.strategy_engine.historical_data = None 
        except (ParseError, ValueError, SyntaxError) as e:
            messagebox.showerror("Erro de Lógica", f"A lógica de cálculo contém erros e não pode ser salva:\n\n{e}\n\nPor favor, corrija antes de salvar.")
            logger.error(f"Tentativa de salvar lógica inválida: {e}")
            return
        except Exception as e:
            messagebox.showerror("Erro Inesperado", f"Ocorreu um erro inesperado ao validar a lógica: {e}")
            logger.critical(f"Erro inesperado ao validar lógica antes de salvar: {e}", exc_info=True)
            return

        current_time = datetime.now().isoformat()

        if self.selected_strategy_id:
            # Atualiza estratégia existente
            strategy_id = self.selected_strategy_id
            self.strategies[strategy_id].update({
                'Nome_Estrategia': name,
                'Descricao_Estrategia': description,
                'Logica_Calculo': logic,
                'Ativa': is_active,
                'Taxa_Deteccao': 0.0, # Manter como 0.0, será atualizado externamente
                'Confianca': 0.0,     # Manter como 0.0, será atualizado externamente
                'Data_Ultima_Edicao': current_time
            })
            message = "Estratégia atualizada com sucesso!"
            logger.info(f"Estratégia '{name}' (ID: {strategy_id}) atualizada.")
        else:
            # Adiciona nova estratégia
            strategy_id = str(uuid.uuid4())
            self.strategies[strategy_id] = {
                'ID_Estrategia': strategy_id,
                'Nome_Estrategia': name,
                'Descricao_Estrategia': description,
                'Logica_Calculo': logic,
                'Ativa': is_active, # Padrão para nova estratégia
                'Taxa_Deteccao': 0.0,
                'Confianca': 0.0,
                'Data_Criacao': current_time,
                'Data_Ultima_Edicao': current_time
            }
            self.selected_strategy_id = strategy_id # Seleciona a nova estratégia
            message = "Nova estratégia adicionada com sucesso!"
            logger.info(f"Nova estratégia '{name}' (ID: {strategy_id}) adicionada.")

        self._save_strategies_to_excel()
        self._populate_strategy_listbox()
        
        # Re-seleciona a estratégia salva na lista
        try:
            idx = self._listbox_ids.index(strategy_id)
            self.strategy_listbox.selection_clear(0, tk.END)
            self.strategy_listbox.selection_set(idx)
            self.strategy_listbox.see(idx)
        except ValueError:
            logger.warning(f"ID {strategy_id} não encontrado na listbox após salvar. Não foi possível re-selecionar.")
        
        self._update_button_states() # Desabilita campos após salvar
        messagebox.showinfo("Sucesso", message) # Mantém esta mensagem, pois é uma ação do usuário

        # Notifica a janela pai para recarregar as estratégias
        if self.master and hasattr(self.master, 'refresh_strategies_list'):
            self.master.refresh_strategies_list()

    def _apply_template(self, _e=None):
        """Applies the selected template to the logic and description fields."""
        key = self.template_cb.get()
        logic, desc = TEMPLATES.get(key, ("", ""))
        
        if not logic and not desc: # If "-- selecione --" or empty template
            self.logic_text.config(state="normal")
            self.logic_text.delete("1.0", "end")
            self.description_text.config(state="normal")
            self.description_text.delete("1.0", "end")
            self._highlight_logic() # Clear highlighting
            self._update_button_states() # Update button states
            return

        self.logic_text.config(state="normal")
        self.logic_text.delete("1.0", "end")
        self.logic_text.insert("1.0", logic)
        
        # Only fill description if it's currently empty
        if not self.description_text.get("1.0","end-1c").strip() and desc:
            self.description_text.config(state="normal")
            self.description_text.delete("1.0", "end")
            self.description_text.insert("1.0", desc)
        
        self._highlight_logic() # Apply highlighting
        self._update_button_states() # Update button states

    def _export_strategies_to_json(self):
        """Exporta todas as estratégias para um arquivo JSON."""
        if not self.strategies:
            messagebox.showinfo("Exportar JSON", "Não há estratégias para exportar.")
            return

        file_path = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            title="Exportar Estratégias para JSON"
        )
        if not file_path:
            return

        try:
            df = pd.DataFrame.from_dict(self.strategies, orient='index')
            df.index.name = 'ID_Estrategia'
            df = df.reset_index()
            # Converte booleanos para int (0 ou 1) para consistência no JSON se necessário
            if 'Ativa' in df.columns:
                df['Ativa'] = df['Ativa'].astype(int)
            df.to_json(file_path, orient='records', force_ascii=False, indent=2)
            messagebox.showinfo("Exportar JSON", f"Estratégias exportadas com sucesso para:\n{file_path}")
            logger.info(f"Estratégias exportadas para JSON: {file_path}")
        except Exception as e:
            messagebox.showerror("Erro de Exportação", f"Erro ao exportar estratégias para JSON: {e}")
            logger.error(f"Erro ao exportar estratégias para JSON: {e}")

    def _import_strategies_from_json(self):
        """Importa estratégias de um arquivo JSON."""
        file_path = filedialog.askopenfilename(
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            title="Importar Estratégias de JSON"
        )
        if not file_path:
            return

        try:
            imported_df = pd.read_json(file_path)
            if 'ID_Estrategia' not in imported_df.columns:
                messagebox.showerror("Erro de Importação", "O arquivo JSON não contém a coluna 'ID_Estrategia' e não pode ser importado.")
                return

            new_strategies_count = 0
            updated_strategies_count = 0

            for _, row in imported_df.iterrows():
                strategy_id = str(row['ID_Estrategia']) # Garante que seja string
                strategy_data = row.to_dict()
                
                # Garante que 'Ativa' seja booleano
                if 'Ativa' in strategy_data:
                    strategy_data['Ativa'] = bool(strategy_data['Ativa'])

                # Remove o ID_Estrategia do dicionário interno para evitar duplicação de chave
                if 'ID_Estrategia' in strategy_data:
                    del strategy_data['ID_Estrategia']

                if strategy_id in self.strategies:
                    self.strategies[strategy_id].update(strategy_data)
                    updated_strategies_count += 1
                else:
                    self.strategies[strategy_id] = strategy_data
                    new_strategies_count += 1
            
            self._save_strategies_to_excel()
            self._populate_strategy_listbox()
            self._clear_fields()
            self._update_button_states()
            messagebox.showinfo(
                "Importar JSON", 
                f"Estratégias importadas com sucesso!\n"
                f"Novas: {new_strategies_count}\n"
                f"Atualizadas: {updated_strategies_count}"
            )
            logger.info(f"Estratégias importadas de JSON: {file_path}. Novas: {new_strategies_count}, Atualizadas: {updated_strategies_count}.")
            
            if self.master and hasattr(self.master, 'refresh_strategies_list'):
                self.master.refresh_strategies_list()

        except Exception as e:
            messagebox.showerror("Erro de Importação", f"Erro ao importar estratégias de JSON: {e}")
            logger.error(f"Erro ao importar estratégias de JSON: {e}")

    def _on_closing(self):
        """Gerencia o fechamento da janela Toplevel."""
        logger.info("Fechando tela de Gerenciamento de Estratégias de Rastreio.")
        self.destroy() # Apenas destrói a janela Toplevel

# Exemplo de uso (apenas para testar este módulo individualmente)
if __name__ == "__main__":
    root = tk.Tk()
    root.withdraw() # Esconde a janela principal para mostrar apenas a Toplevel

    class MockMaster(tk.Tk):
        def refresh_strategies_list(self):
            print("MockMaster: Lista de estratégias atualizada!")
            logger.info("MockMaster: refresh_strategies_list chamado.")

    mock_master_app = MockMaster()
    app = EstrategiasRastreioApp(master=mock_master_app)
    app.mainloop()

