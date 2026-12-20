# animation_window.py

import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
import numpy as np
import pandas as pd
import os
import logging
try:
    import tensorflow as tf
    _TEM_TF = True
except Exception:
    tf = None
    _TEM_TF = False
import sys
import time
import json
import queue
import uuid
import datetime

from animation_renderer import AnimationRenderer
import math
import matriz_extras as mx
from pattern_manager import PatternManager
from ai_interaction_animation import AIInteractionAnimation
from analysis_engine import AnalysisEngine
from data_handler import DataHandler

# Logging Configuration
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s: %(message)s',handlers=[
        logging.StreamHandler(),
    ])

# --- Mega Sena Matrix Constants (6 rows x 10 columns) ---
MATRIX_ROWS = 6
MATRIX_COLS = 10
TOTAL_NUMBERS = 60

# --- File Paths ---
def _resolver_dados_pkl():
    """acha o dados_final.pkl a partir da raiz do projeto, não do cwd.
    Isso conserta o bug de a animação abrir sem dados quando chamada de
    src/laboratorio (o caminho relativo apontava para o lugar errado)."""
    import os as _os
    aqui = _os.path.dirname(_os.path.abspath(__file__))
    candidatos = []
    d = aqui
    for _ in range(6):
        candidatos.append(_os.path.join(d, "dados_processados", "dados_final.pkl"))
        candidatos.append(_os.path.join(d, "pre_processados", "dados_processados", "dados_final.pkl"))
        d = _os.path.dirname(d)
    for c in candidatos:
        if _os.path.exists(c):
            return c
    return "dados_processados/dados_final.pkl"   # fallback

ARQUIVO_DADOS_PROCESSADOS = _resolver_dados_pkl()
PASTA_RELATORIOS_ANALISE = "relatorios_analise"
os.makedirs(PASTA_RELATORIOS_ANALISE, exist_ok=True)

# --- GPU Configuration for TensorFlow (Stage 7.1) ---
def setup_gpu_for_tensorflow():
    """Configures TensorFlow to use available GPUs."""
    if not _TEM_TF:
        logging.info("TensorFlow ausente — visualização roda em modo CPU/matplotlib puro.")
        return
    gpus = tf.config.list_physical_devices('GPU')
    if gpus:
        logging.info(f"GPUs detected: {len(gpus)}")
        for gpu in gpus:
            try:
                # Configure memory growth to avoid "out of memory" errors
                tf.config.experimental.set_memory_growth(gpu, True)
                logging.info(f"  Name: {gpu.name}, Type: {gpu.device_type}, Memory growth configured.")
            except RuntimeError as e:
                logging.error(f"Error configuring GPU memory growth for {gpu.name}: {e}")
    else:
        logging.info("No GPU detected. TensorFlow will use CPU.")

class AnimationWindow(tk.Toplevel):
    """
    Main window of the Mega Sena visualization and analysis application.
    Manages the user interface, animation, and interaction between modules.
    """
    def __init__(self, master=None, parent_app=None):
        super().__init__(master)
        self.master = master
        self.parent_app = parent_app
        
        self.title("Mega Sena AI: Visualização Abstrata e Análise de Padrões")
        self.geometry("1400x900")
        
        self.log_queue = queue.Queue()
        
        class QueueHandler(logging.Handler):
            """Log handler that sends messages to a queue."""
            def __init__(self, log_queue):
                super().__init__()
                self.log_queue = log_queue
                self.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s: %(message)s'))

            def emit(self, record):
                self.log_queue.put(self.format(record))
        
        self.log_handler = QueueHandler(self.log_queue)
        logging.getLogger().addHandler(self.log_handler)

        logging.info("Iniciando a aplicação Mega Sena AI...")

        self.data_handler = DataHandler(processed_data_path=ARQUIVO_DADOS_PROCESSADOS)
        full_df_raw = self.data_handler.load_processed_data()
        
        self._full_df = full_df_raw.reset_index(drop=True)
        self._full_df['Concurso'] = self._full_df.index + 1
        self._full_df.columns = [col.strip().capitalize() for col in self._full_df.columns]

        self.df = self._full_df.copy()

        logging.info(f"Colunas carregadas: {self.df.columns.tolist()}")
        logging.info(f"Primeiras 5 linhas do DataFrame:\n{self.df.head()}")

        self.fig = Figure(figsize=(10, 6), dpi=100)
        self.ax = self.fig.add_subplot(111)
        self.canvas_widget = FigureCanvasTkAgg(self.fig, master=self)
        self.canvas_widget.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=1)
        self.canvas = self.canvas_widget.get_tk_widget()

        self.toolbar = NavigationToolbar2Tk(self.canvas_widget, self)
        self.toolbar.update()
        self.canvas_widget._tkcanvas.pack(side=tk.TOP, fill=tk.BOTH, expand=1)

        self.animation_renderer = AnimationRenderer(self.ax, self.canvas_widget)
        self.mv_emissor = mx.Ondas()          # ondulações da Matriz Viva
        self.mv_ultimo_idx = -1
        self._mv_tick_id = None
        self.after(400, self._mv_tick)        # mantém as ondas respirando
        self.pattern_manager = PatternManager(self.ax, self.canvas_widget)
        self.drawing_tools = self.pattern_manager.drawing_tools
        self.ai_interaction = AIInteractionAnimation(self.pattern_manager)
        self.analysis_engine = AnalysisEngine()

        self.drawing_tools.set_canvas(self.canvas_widget)
        self.pattern_manager.set_canvas(self.canvas_widget)

        self.current_contest_index = 0
        self.animation_running = False
        self.animation_speed_ms = 200
        self._last_ai_suggested_pattern_id = None

        self.show_inner_ring_var = tk.BooleanVar(value=True)
        self.show_outer_ring_var = tk.BooleanVar(value=True)
        self.show_trajectory_var = tk.BooleanVar(value=True)
        self.color_by_freq_var = tk.BooleanVar(value=True)
        self.show_ia_markings_var = tk.BooleanVar(value=True)
        self.show_psychedelic_background_var = tk.BooleanVar(value=False)
        self.show_ripple_effect_var = tk.BooleanVar(value=False)
        self.number_size_var = tk.DoubleVar(value=1.0)

        self.marking_mode_var = tk.StringVar(value="none")
        self.confidence_level_var = tk.IntVar(value=3)
        self.start_contest_var = tk.IntVar()
        self.end_contest_var = tk.IntVar()
        self.after_id = None

        self._create_widgets()
        self._initialize_animation_state()
        self._render_current_frame_sync()

        self.after(100, self._poll_log_queue)

        logging.info("Janela de animação inicializada com sucesso.")
            
    def _create_widgets(self):
        """Cria e posiciona os widgets da interface gráfica."""
        control_frame = ttk.Frame(self, padding="10")
        control_frame.pack(side=tk.BOTTOM, fill=tk.X)

        animation_control_frame = ttk.LabelFrame(control_frame, text="Controle da Animação", padding="10")
        animation_control_frame.pack(side=tk.LEFT, padx=10, pady=5, fill=tk.Y)

        ttk.Button(animation_control_frame, text="Iniciar Animação", command=self._start_animation).pack(pady=2)
        ttk.Button(animation_control_frame, text="Parar Animação", command=self._stop_animation).pack(pady=2)
        ttk.Button(animation_control_frame, text="Próximo Concurso", command=self._next_contest).pack(pady=2)
        ttk.Button(animation_control_frame, text="Concurso Anterior", command=self._previous_contest).pack(pady=2)

        ttk.Label(animation_control_frame, text="Velocidade (ms/frame):").pack(pady=2)
        self.speed_slider = ttk.Scale(animation_control_frame, from_=50, to=1000, orient=tk.HORIZONTAL,
                                      variable=self.animation_speed_ms, command=self._update_speed)
        self.speed_slider.set(200)
        self.speed_slider.pack(pady=2)

        self.contest_label = ttk.Label(animation_control_frame, text="Concurso: 0/0")
        self.contest_label.pack(pady=5)
        self.contest_slider = ttk.Scale(animation_control_frame, from_=0, to=0, orient=tk.HORIZONTAL,
                                        command=self._on_contest_slider_move)
        self.contest_slider.pack(fill=tk.X, pady=5)

        visual_options_frame = ttk.LabelFrame(control_frame, text="Opções Visuais Abstratas", padding="10")
        visual_options_frame.pack(side=tk.LEFT, padx=10, pady=5, fill=tk.Y)

        ttk.Checkbutton(visual_options_frame, text="Anel Interno (Energia)", variable=self.show_inner_ring_var,
                        command=self._update_visual_options).pack(anchor=tk.W, pady=2)
        ttk.Checkbutton(visual_options_frame, text="Anel Externo (Vibração)", variable=self.show_outer_ring_var,
                        command=self._update_visual_options).pack(anchor=tk.W, pady=2)
        ttk.Checkbutton(visual_options_frame, text="Trajetórias (Fluxo)", variable=self.show_trajectory_var,
                        command=self._update_visual_options).pack(anchor=tk.W, pady=2)
        ttk.Checkbutton(visual_options_frame, text="Cor por Frequência", variable=self.color_by_freq_var,
                        command=self._update_visual_options).pack(anchor=tk.W, pady=2)
        ttk.Checkbutton(visual_options_frame, text="Marcações de IA (Anomalias)", variable=self.show_ia_markings_var,
                        command=self._update_visual_options).pack(anchor=tk.W, pady=2)
        ttk.Checkbutton(visual_options_frame, text="Fundo Psicodélico", variable=self.show_psychedelic_background_var,
                        command=self._update_visual_options).pack(anchor=tk.W, pady=2)
        ttk.Checkbutton(visual_options_frame, text="Ondulações (Ressonância)", variable=self.show_ripple_effect_var,
                        command=self._update_visual_options).pack(anchor=tk.W, pady=2)

        # ─────────── MATRIZ VIVA (somado: formatos, ordens, ondas, jogos) ───────────
        mv = ttk.LabelFrame(control_frame, text="Matriz Viva (novo)", padding="10")
        mv.pack(side=tk.LEFT, padx=10, pady=5, fill=tk.Y)

        # LIGA/DESLIGA: quando ligado, a Matriz Viva ASSUME o desenho da tela
        self.mv_modo = tk.BooleanVar(value=False)
        ttk.Checkbutton(mv, text="🌊 MODO MATRIZ VIVA",
                        variable=self.mv_modo,
                        command=self._render_current_frame).pack(anchor=tk.W, pady=(0, 6))

        ttk.Label(mv, text="Formato:").pack(anchor=tk.W)
        self.mv_formato = tk.StringVar(value=mx.FORMATOS[0])
        ttk.Combobox(mv, textvariable=self.mv_formato, values=mx.FORMATOS,
                     state="readonly", width=22).pack(anchor=tk.W, pady=1)

        ttk.Label(mv, text="Ordem das dezenas:").pack(anchor=tk.W, pady=(6, 0))
        self.mv_ordem = tk.StringVar(value=mx.ORDENS[0])
        ttk.Combobox(mv, textvariable=self.mv_ordem, values=mx.ORDENS,
                     state="readonly", width=22).pack(anchor=tk.W, pady=1)

        self.mv_ondas = tk.BooleanVar(value=False)
        ttk.Checkbutton(mv, text="Ondulações que se cruzam",
                        variable=self.mv_ondas).pack(anchor=tk.W, pady=(6, 1))
        self.mv_nos = tk.BooleanVar(value=False)
        ttk.Checkbutton(mv, text="Marcar nós (encontros)",
                        variable=self.mv_nos).pack(anchor=tk.W)

        ttk.Label(mv, text="Jogos simultâneos:").pack(anchor=tk.W, pady=(6, 0))
        self.mv_njogos = tk.IntVar(value=1)
        ttk.Scale(mv, from_=1, to=6, orient=tk.HORIZONTAL, variable=self.mv_njogos,
                  length=150).pack(anchor=tk.W)

        ttk.Label(mv, text="Memória (jogos que ecoam):").pack(anchor=tk.W, pady=(4, 0))
        self.mv_memoria = tk.IntVar(value=10)
        ttk.Scale(mv, from_=1, to=30, orient=tk.HORIZONTAL, variable=self.mv_memoria,
                  length=150).pack(anchor=tk.W)

        ttk.Label(mv, text="Ecos por dezena:").pack(anchor=tk.W, pady=(4, 0))
        self.mv_ecos = tk.IntVar(value=3)
        ttk.Scale(mv, from_=1, to=8, orient=tk.HORIZONTAL, variable=self.mv_ecos,
                  length=150).pack(anchor=tk.W)

        ttk.Label(mv, text="Forma da onda:").pack(anchor=tk.W, pady=(4, 0))
        self.mv_forma = tk.StringVar(value=mx.FORMAS_ONDA[0])
        ttk.Combobox(mv, textvariable=self.mv_forma, values=mx.FORMAS_ONDA,
                     state="readonly", width=22).pack(anchor=tk.W, pady=1)

        marking_tools_frame = ttk.LabelFrame(control_frame, text="Ferramentas de Marcação Abstratas", padding="10")
        marking_tools_frame.pack(side=tk.LEFT, padx=10, pady=5, fill=tk.Y)

        ttk.Radiobutton(marking_tools_frame, text="Nenhum", variable=self.marking_mode_var, value="none",
                        command=lambda: self.pattern_manager.set_marking_mode("none")).pack(anchor=tk.W, pady=2)
        ttk.Radiobutton(marking_tools_frame, text="Linha (Feixe)", variable=self.marking_mode_var, value="line",
                        command=lambda: self.pattern_manager.set_marking_mode("line")).pack(anchor=tk.W, pady=2)
        ttk.Radiobutton(marking_tools_frame, text="Área (Zona)", variable=self.marking_mode_var, value="area",
                        command=lambda: self.pattern_manager.set_marking_mode("area")).pack(anchor=tk.W, pady=2)
        ttk.Radiobutton(marking_tools_frame, text="Círculo (Halo)", variable=self.marking_mode_var, value="circle",
                        command=lambda: self.pattern_manager.set_marking_mode("circle")).pack(anchor=tk.W, pady=2)
        ttk.Radiobutton(marking_tools_frame, text="Livre (Fluxo Orgânico)", variable=self.marking_mode_var, value="free",
                        command=lambda: self.pattern_manager.set_marking_mode("free")).pack(anchor=tk.W, pady=2)
        
        ttk.Button(marking_tools_frame, text="Inserir Hipótese", command=lambda: self.pattern_manager.insert_hypothesis_ui(self)).pack(pady=5)
        ttk.Button(marking_tools_frame, text="Adicionar Tags", command=lambda: self.pattern_manager.add_tags_ui(self)).pack(pady=5)
        
        ttk.Label(marking_tools_frame, text="Confiança (1-5):").pack(pady=2)
        self.confidence_slider = ttk.Scale(marking_tools_frame, from_=1, to=5, orient=tk.HORIZONTAL,
                                           variable=self.confidence_level_var,
                                           command=lambda val: self.pattern_manager.set_current_confidence(int(float(val))))
        self.confidence_slider.set(3)
        self.confidence_slider.pack(pady=2)

        ttk.Button(marking_tools_frame, text="Salvar Padrão", command=self._save_pattern).pack(pady=5)
        ttk.Button(marking_tools_frame, text="Ver Padrões Salvos", command=self._view_saved_patterns).pack(pady=5)

        contest_range_frame = ttk.LabelFrame(control_frame, text="Intervalo de Concursos", padding="10")
        contest_range_frame.pack(side=tk.LEFT, padx=10, pady=5, fill=tk.Y)

        ttk.Label(contest_range_frame, text="Início:").pack(anchor=tk.W)
        ttk.Entry(contest_range_frame, textvariable=self.start_contest_var, width=10).pack(anchor=tk.W)
        ttk.Label(contest_range_frame, text="Fim:").pack(anchor=tk.W)
        ttk.Entry(contest_range_frame, textvariable=self.end_contest_var, width=10).pack(anchor=tk.W)
        ttk.Button(contest_range_frame, text="Aplicar Intervalo", command=self._update_contest_range).pack(pady=5)

        ai_analysis_frame = ttk.LabelFrame(control_frame, text="IA e Análise", padding="10")
        ai_analysis_frame.pack(side=tk.LEFT, padx=10, pady=5, fill=tk.Y)

        ttk.Button(ai_analysis_frame, text="Exportar para Treinamento da IA", command=self._export_for_ai_training).pack(pady=2)
        ttk.Button(ai_analysis_frame, text="Sugerir Padrões com IA", command=self._suggest_patterns_with_ai).pack(pady=2)
        ttk.Button(ai_analysis_frame, text="Avaliar Padrões", command=self._evaluate_patterns).pack(pady=2)
        ttk.Button(ai_analysis_frame, text="Reaplicar em Novos Concursos", command=self._reapply_on_new_contests).pack(pady=2)
        ttk.Button(ai_analysis_frame, text="Gerar Relatório HTML", command=self._generate_html_report).pack(pady=2)
        
        ttk.Label(ai_analysis_frame, text="Feedback da IA:").pack(pady=2)
        ttk.Button(ai_analysis_frame, text="👍 Gostei", command=lambda: self._record_ai_feedback('like')).pack(side=tk.LEFT, padx=2)
        ttk.Button(ai_analysis_frame, text="👎 Não Gostei", command=lambda: self._record_ai_feedback('dislike')).pack(side=tk.LEFT, padx=2)

        log_frame = ttk.LabelFrame(control_frame, text="Log da Aplicação", padding="10")
        log_frame.pack(side=tk.LEFT, padx=10, pady=5, fill=tk.BOTH, expand=True)

        self.log_text = tk.Text(log_frame, height=10, state='disabled', wrap='word', bg='#2e2e2e', fg='#00ff00', font=('Consolas', 9))
        self.log_text.pack(fill=tk.BOTH, expand=True)
        self.log_text_scroll = ttk.Scrollbar(log_frame, command=self.log_text.yview)
        self.log_text_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.log_text.config(yscrollcommand=self.log_text_scroll.set)

    def _poll_log_queue(self):
        """Checks the log queue and updates the Text widget."""
        while not self.log_queue.empty():
            message = self.log_queue.get_nowait()
            self.log_text.config(state='normal')
            self.log_text.insert(tk.END, message + '\n')
            self.log_text.see(tk.END)
            self.log_text.config(state='disabled')
        self.after(100, self._poll_log_queue)

    def insert_log(self, msg):
        """Inserts a log message into the Text widget."""
        self.log_text.config(state='normal')
        self.log_text.insert(tk.END, msg + '\n')
        self.log_text.see(tk.END)
        self.log_text.config(state='disabled')

    def _initialize_animation_state(self):
        """Inicializa o estado da animação com base nos dados carregados."""
        if not self.df.empty:
            self.contest_slider.config(from_=0, to=len(self.df) - 1)
            self.current_contest_index = 0
            self.contest_slider.set(self.current_contest_index)
            
            concurso_atual = self.df.iloc[self.current_contest_index]['Concurso']
            concurso_max = self.df['Concurso'].max()
            
            self.contest_label.config(text=f"Concurso: {concurso_atual}/{concurso_max}")
            self.start_contest_var.set(self.df['Concurso'].min())
            self.end_contest_var.set(concurso_max)
            logging.info(f"Estado da animação inicializado com sucesso. Intervalo de concursos: {self.df['Concurso'].min()} a {concurso_max}.")
        else:
            self.contest_slider.config(from_=0, to=0)
            self.current_contest_index = 0
            self.contest_slider.set(0)
            self.contest_label.config(text="Concurso: 0/0")
            self.start_contest_var.set(0)
            self.end_contest_var.set(0)
            logging.warning("DataFrame vazio. Nenhuma animação será executada.")

    def _create_psychedelic_background(self):
        """
        Gera e exibe uma imagem de fundo psicodélica baseada na frequência dos números.
        """
        past_results_df = self.df.iloc[:self.current_contest_index + 1]
        
        all_numbers = np.concatenate(past_results_df['Resultado'].values)
        number_counts = np.bincount(all_numbers, minlength=TOTAL_NUMBERS + 1)
        
        max_freq = number_counts.max()
        if max_freq > 0:
            normalized_freqs = number_counts[1:] / max_freq
        else:
            normalized_freqs = np.zeros(TOTAL_NUMBERS)

        psychedelic_matrix = np.zeros((MATRIX_ROWS, MATRIX_COLS))
        for i in range(TOTAL_NUMBERS):
            row = i // MATRIX_COLS
            col = i % MATRIX_COLS
            if row < MATRIX_ROWS and col < MATRIX_COLS:
                psychedelic_matrix[row, col] = normalized_freqs[i]

        self.ax.imshow(psychedelic_matrix, cmap='prism', aspect='auto', 
                       extent=[0, MATRIX_COLS, MATRIX_ROWS, 0], alpha=0.5, zorder=0)
        logging.info("Fundo psicodélico renderizado com sucesso.")
    
    def _render_current_frame_sync(self):
        """ 
        Renderiza o quadro de animação atual de forma síncrona na thread principal.
        """
        if not self.df.empty:
            
            self.ax.clear()

            if self.show_psychedelic_background_var.get():
                self._create_psychedelic_background()

            display_options = {
                'show_inner_ring': self.show_inner_ring_var.get(),
                'show_outer_ring': self.show_outer_ring_var.get(),
                'show_trajectory': self.show_trajectory_var.get(),
                'color_by_frequency': self.color_by_freq_var.get(),
                'show_ia_markings': self.show_ia_markings_var.get(),
                'animation_speed_ms': self.animation_speed_ms,
                'number_size_factor': int(self.number_size_var.get() if hasattr(self, 'number_size_var') else 1),
                'show_human_patterns': True,
                'show_ai_patterns': True,
                'show_heatmap': False,
                'show_ripple_effect': self.show_ripple_effect_var.get(),
            }
            if getattr(self, "mv_modo", None) is not None and self.mv_modo.get():
                # MODO MATRIZ VIVA: assume o desenho inteiro (fusão com o site)
                try:
                    self._mv_render_completo(
                        self.pattern_manager.load_patterns_from_db())
                except Exception as _e:
                    import traceback; traceback.print_exc()
                    logging.debug(f"matriz viva: {_e}")
            else:
                self.animation_renderer.render_frame(
                    self.current_contest_index,
                    self.df,
                    display_options,
                    self.pattern_manager.load_patterns_from_db()
                )
            current_contest_data = self.df.iloc[self.current_contest_index]
            self.contest_label.config(text=f"Concurso: {current_contest_data['Concurso']}/{self.df['Concurso'].max()}")
            logging.info(f"Quadro do concurso {current_contest_data['Concurso']} renderizado (síncrono).")
        else:
            self.ax.clear()
            self.ax.set_title("Nenhum dado disponível para renderizar.")
            self.canvas_widget.draw_idle()

    def _start_animation(self):
        """Inicia a animação contínua."""
        if self.df.empty:
            messagebox.showwarning("Aviso", "Nenhum dado para iniciar a animação.")
            logging.warning("Tentativa de iniciar animação sem dados.")
            return

        if not self.animation_running:
            self.animation_running = True
            logging.info("Animação iniciada.")
            if self.after_id:
                self.after_cancel(self.after_id)
            self.after_id = None
            self._animate_loop()

    def _stop_animation(self):
        """Para a animação contínua."""
        if self.animation_running:
            self.animation_running = False
            if self.after_id:
                self.after_cancel(self.after_id)
            self.after_id = None
            logging.info("Animação parada.")

    def _animate_loop(self):
        """ 
        Loop principal da animação, executado na thread principal da GUI.
        """
        if not self.animation_running:
            logging.debug("Animação parada, encerrando o loop.")
            self.after_id = None
            return

        self._render_current_frame_sync()

        self.current_contest_index = (self.current_contest_index + 1) % len(self.df)
        self.contest_slider.set(self.current_contest_index)

        self.after_id = self.after(self.animation_speed_ms, self._animate_loop)
        logging.debug(f"Próximo quadro ({self.current_contest_index + 1}) agendado.")

    def _next_contest(self):
        """Avança para o próximo concurso (apenas um passo)."""
        if not self.df.empty:
            self.current_contest_index = (self.current_contest_index + 1) % len(self.df)
            self.contest_slider.set(self.current_contest_index)
            self._render_current_frame_sync()
            logging.info(f"Avançando para o concurso {self.df.iloc[self.current_contest_index]['Concurso']}.")


    def _previous_contest(self):
        """Volta para o concurso anterior (apenas um passo)."""
        if not self.df.empty:
            self.current_contest_index = (self.current_contest_index - 1 + len(self.df)) % len(self.df)
            self.contest_slider.set(self.current_contest_index)
            self._render_current_frame_sync()
            logging.info(f"Voltando para o concurso {self.df.iloc[self.current_contest_index]['Concurso']}.")


    def _on_contest_slider_move(self, value):
        """Atualiza a animação quando o slider de concurso é movido."""
        self.current_contest_index = int(float(value))
        self._render_current_frame_sync()
        logging.info(f"Slider movido para o concurso {self.df.iloc[self.current_contest_index]['Concurso']}.")

    def _update_speed(self, value):
        """Atualiza a velocidade da animação."""
        self.animation_speed_ms = int(float(value))
        logging.info(f"Velocidade da animação atualizada para {self.animation_speed_ms} ms/quadro.")
        if self.animation_running:
            self._start_animation()

    # ══════════════════════════════════════════════════════════════════
    #  MATRIZ VIVA — somado à tela original (formatos, ordens, ondas, jogos)
    # ══════════════════════════════════════════════════════════════════
    def _mv_num_do_concurso(self, i):
        """as 6 dezenas do concurso no índice i."""
        try:
            r = self.df.iloc[i]
            return [int(r[f"N{k}"]) for k in range(1, 7)]
        except Exception:
            return []

    def _mv_freq_atraso(self, i):
        freq = [0] * 61
        atraso = [999] * 61
        ini = max(0, i - 120)
        for k in range(ini, i + 1):
            for n in self._mv_num_do_concurso(k):
                freq[n] += 1
        for n in range(1, 61):
            for k in range(i, -1, -1):
                if n in self._mv_num_do_concurso(k):
                    atraso[n] = i - k
                    break
        return freq, atraso

    def _mv_desenhar(self):
        import matplotlib.patches as mpatches
        fmt = self.mv_formato.get()
        ordem = self.mv_ordem.get()
        usa_layout = not (fmt.startswith("Grade") and ordem.startswith("Natural"))
        if not (usa_layout or self.mv_ondas.get() or self.mv_njogos.get() > 1):
            return                      # nada novo ligado: deixa o render original

        i = self.current_contest_index
        freq = atraso = None
        if "frequência" in ordem or "atraso" in ordem:
            freq, atraso = self._mv_freq_atraso(i)

        t = getattr(self, "_mv_t", 0.0) + 0.12
        self._mv_t = t
        pos = mx.posicoes(fmt, ordem, freq, atraso, t)

        nj = max(1, int(self.mv_njogos.get()))

        # --- reposiciona as dezenas quando o formato/ordem não é o padrão
        if usa_layout:
            for n in range(1, 61):
                if n not in pos:
                    continue
                x, y = pos[n]
                self.ax.text(x, y, f"{n:02d}", color="#8b93b8", ha="center",
                             va="center", fontsize=7, zorder=4, alpha=0.55)

        # --- jogos simultâneos, cada um numa cor
        for k in range(nj):
            j = i - k
            if j < 0:
                continue
            cor = mx.CORES_JOGOS[k % len(mx.CORES_JOGOS)]
            for n in self._mv_num_do_concurso(j):
                if n not in pos:
                    continue
                x, y = pos[n]
                self.ax.add_patch(mpatches.Circle((x, y), 0.30 + k * 0.10,
                                                  fill=False, edgecolor=cor,
                                                  linewidth=1.8, alpha=0.9, zorder=6))
                if usa_layout:
                    self.ax.text(x, y, f"{n:02d}", color=cor, ha="center", va="center",
                                 fontsize=9, weight="bold", zorder=7)

        # --- ONDULAÇÕES que se cruzam
        if self.mv_ondas.get():
            jogos = {j: self._mv_num_do_concurso(j)
                     for j in range(max(0, i - int(self.mv_memoria.get()) - nj), i + 1)}
            if i != self.mv_ultimo_idx:
                self.mv_emissor.emitir(i, jogos, nj, int(self.mv_ecos.get()),
                                       0.6, int(self.mv_memoria.get()))
                self.mv_ultimo_idx = i
            self.mv_emissor.t = t
            ativas = self.mv_emissor.ativas(i, alcance=5.0, velocidade=1.1,
                                            decaimento=0.75)
            forma = self.mv_forma.get()
            for n, r, a, ck in ativas:
                if n not in pos:
                    continue
                x, y = pos[n]
                cor = mx.CORES_JOGOS[ck % len(mx.CORES_JOGOS)]
                verts = mx.vertices_forma(x, y, r, forma)
                if verts is None:
                    self.ax.add_patch(mpatches.Circle((x, y), r, fill=False,
                                                      edgecolor=cor, linewidth=1.2,
                                                      alpha=a * 0.75, zorder=2))
                else:
                    self.ax.add_patch(mpatches.Polygon(verts, closed=True, fill=False,
                                                       edgecolor=cor, linewidth=1.2,
                                                       alpha=a * 0.75, zorder=2))
            # nós: onde duas ondas se cruzam
            if self.mv_nos.get():
                for (nx, ny, na) in mx.Ondas.nos(ativas, pos):
                    self.ax.plot(nx, ny, marker="o", markersize=3.4,
                                 color="#ffe27a", alpha=min(1.0, na), zorder=8)

    def _mv_tick(self):
        """redesenha continuamente enquanto o MODO MATRIZ VIVA estiver ligado,
        para as ondulações crescerem mesmo com a animação pausada."""
        try:
            if (getattr(self, "mv_modo", None) is not None and self.mv_modo.get()
                    and self.mv_ondas.get() and not self.is_animating):
                self._render_current_frame()
        except Exception:
            pass
        try:
            self._mv_tick_id = self.after(120, self._mv_tick)
        except Exception:
            pass

    def _mv_render_completo(self, patterns_to_draw=None):
        """MODO MATRIZ VIVA — desenha a cena inteira (fusão fiel do site):
        formato + ordem escolhidos, ondulações que crescem e se cruzam,
        nós de encontro, mapa de calor, conexões e N concursos em cores.
        As ferramentas de marcação continuam funcionando no mesmo eixo."""
        import matplotlib.patches as mpatches

        i = self.current_contest_index
        fmt = self.mv_formato.get()
        ordem = self.mv_ordem.get()
        nj = max(1, int(self.mv_njogos.get()))

        # tempo próprio da animação (as ondas crescem com ele)
        t = getattr(self, "_mv_t", 0.0) + 0.10
        self._mv_t = t

        freq = atraso = None
        if "frequência" in ordem or "atraso" in ordem or self.color_by_freq_var.get():
            freq, atraso = self._mv_freq_atraso(i)

        pos = mx.posicoes(fmt, ordem, freq, atraso, t)

        # ---------- palco
        self.ax.clear()
        self.ax.set_facecolor("#04050c")
        self.figure.patch.set_facecolor("#04050c")
        self.ax.set_xlim(-1.2, mx.MATRIX_COLS + 1.2)
        self.ax.set_ylim(-1.2, mx.MATRIX_ROWS + 1.2)
        self.ax.set_aspect("equal")
        self.ax.axis("off")
        self.ax.invert_yaxis()

        # ---------- fundo psicodélico (opção original, respeitada)
        if self.show_psychedelic_background_var.get():
            try:
                self._create_psychedelic_background(i, self.df)
            except Exception:
                pass

        # ---------- mapa de calor (frequência)
        if freq and self.color_by_freq_var.get():
            fmax = max(freq[1:]) or 1
            for n in range(1, 61):
                if n not in pos:
                    continue
                x, y = pos[n]
                self.ax.add_patch(mpatches.Circle(
                    (x, y), 0.42, color="#ffcf5c",
                    alpha=0.05 + (freq[n] / fmax) * 0.20, zorder=1))

        # ---------- ONDULAÇÕES (o coração da tela)
        ativas = []
        if self.mv_ondas.get():
            jogos = {j: self._mv_num_do_concurso(j)
                     for j in range(max(0, i - int(self.mv_memoria.get()) - nj), i + 1)}
            if i != self.mv_ultimo_idx:
                self.mv_emissor.emitir(i, jogos, nj, int(self.mv_ecos.get()),
                                       0.6, int(self.mv_memoria.get()))
                self.mv_ultimo_idx = i
            self.mv_emissor.t = t
            ativas = self.mv_emissor.ativas(i, alcance=5.0, velocidade=1.1,
                                            decaimento=0.75)
            forma = self.mv_forma.get()
            for n, r, a, ck in ativas:
                if n not in pos:
                    continue
                x, y = pos[n]
                cor = mx.CORES_JOGOS[ck % len(mx.CORES_JOGOS)]
                verts = mx.vertices_forma(x, y, r, forma)
                # sobreposição de alphas ≈ soma de luz onde as ondas se cruzam
                if verts is None:
                    self.ax.add_patch(mpatches.Circle(
                        (x, y), r, fill=False, edgecolor=cor,
                        linewidth=1.4, alpha=min(0.85, a * 0.8), zorder=2))
                else:
                    self.ax.add_patch(mpatches.Polygon(
                        verts, closed=True, fill=False, edgecolor=cor,
                        linewidth=1.4, alpha=min(0.85, a * 0.8), zorder=2))

            # nós: onde duas ondas realmente se tocam
            if self.mv_nos.get() and ativas:
                nos = mx.Ondas.nos(ativas, pos)
                if nos:
                    xs = [p[0] for p in nos]
                    ys = [p[1] for p in nos]
                    al = [min(1.0, p[2]) for p in nos]
                    self.ax.scatter(xs, ys, s=14, c="#ffe27a",
                                    alpha=sum(al) / len(al), zorder=8,
                                    edgecolors="none")

        # ---------- jogos simultâneos, cada um numa cor
        por_jogo = []
        for k in range(nj):
            j = i - k
            if j < 0:
                continue
            por_jogo.append((k, set(self._mv_num_do_concurso(j)), j))

        # conexões entre as dezenas de cada jogo (trajetórias)
        if self.show_trajectory_var.get():
            for k, s_nums, _ in por_jogo:
                cor = mx.CORES_JOGOS[k % len(mx.CORES_JOGOS)]
                pts = [pos[n] for n in s_nums if n in pos]
                for a_i in range(len(pts)):
                    for b_i in range(a_i + 1, len(pts)):
                        self.ax.plot([pts[a_i][0], pts[b_i][0]],
                                     [pts[a_i][1], pts[b_i][1]],
                                     color=cor, alpha=0.25, linewidth=0.8, zorder=3)

        # ---------- as 60 dezenas
        for n in range(1, 61):
            if n not in pos:
                continue
            x, y = pos[n]
            hits = [k for k, s_nums, _ in por_jogo if n in s_nums]
            if hits:
                cor = mx.CORES_JOGOS[hits[0] % len(mx.CORES_JOGOS)]
                # anéis de energia (opção original)
                if self.show_inner_ring_var.get():
                    self.ax.add_patch(mpatches.Circle(
                        (x, y), 0.34, fill=False, edgecolor=cor,
                        linewidth=1.8, alpha=0.95, zorder=6))
                if self.show_outer_ring_var.get():
                    pulso = 0.46 + 0.05 * math.sin(t * 3 + n)
                    self.ax.add_patch(mpatches.Circle(
                        (x, y), pulso, fill=False, edgecolor=cor,
                        linewidth=1.0, alpha=0.45, zorder=5))
                # se saiu em mais de um concurso: um anel por jogo
                for ki, k in enumerate(hits[1:], start=1):
                    c2 = mx.CORES_JOGOS[k % len(mx.CORES_JOGOS)]
                    self.ax.add_patch(mpatches.Circle(
                        (x, y), 0.34 + ki * 0.16, fill=False, edgecolor=c2,
                        linewidth=1.6, alpha=0.85, zorder=6))
                self.ax.text(x, y, f"{n:02d}", color=cor, ha="center", va="center",
                             fontsize=10, weight="bold", zorder=7)
            else:
                self.ax.text(x, y, f"{n:02d}", color="#7e88ad", ha="center",
                             va="center", fontsize=7, alpha=0.55, zorder=4)

        # ---------- marcações de IA (opção original)
        if self.show_ia_markings_var.get():
            try:
                self.ai_interaction.draw_ai_markings(self.ax, i, self.df)
            except Exception:
                pass

        # ---------- padrões salvos continuam sendo desenhados
        if patterns_to_draw:
            try:
                self.pattern_manager.draw_patterns(patterns_to_draw)
            except Exception:
                pass

        # ---------- legenda dos concursos (cada cor = um jogo)
        partes = []
        for k, _, j in por_jogo:
            try:
                c = int(self.df.iloc[j]["Concurso"])
            except Exception:
                c = j
            partes.append((mx.CORES_JOGOS[k % len(mx.CORES_JOGOS)], str(c)))
        for xi, (cor, txt) in enumerate(partes):
            self.ax.text(-0.9 + xi * 1.55, -0.75, txt, color=cor,
                         fontsize=9, weight="bold", zorder=9)
        self.ax.text(mx.MATRIX_COLS - 1.0, -0.75,
                     f"{fmt.split('(')[0].strip()} · {ordem.split('(')[0].strip()}",
                     color="#5d6685", fontsize=7,
                     ha="right", zorder=9)

        self.canvas_widget.draw_idle()

    def _update_visual_options(self):
        """Atualiza as opções visuais e redesenha o quadro."""
        logging.info("Opções visuais atualizadas.")
        self._render_current_frame_sync()

    def _save_pattern(self):
        """Salva o padrão atual desenhado pelo usuário."""
        pattern_data = self.pattern_manager.get_current_pattern()
        if pattern_data:
            pattern_id = str(uuid.uuid4())
            pattern_data['id'] = pattern_id
            pattern_data['contest_index'] = self.current_contest_index
            pattern_data['timestamp'] = datetime.datetime.now().isoformat()
            
            self.pattern_manager.save_pattern_to_db(pattern_data)
            messagebox.showinfo("Sucesso", f"Padrão '{pattern_id}' salvo com sucesso!")
            logging.info(f"Padrão '{pattern_id}' salvo pelo usuário.")
        else:
            messagebox.showwarning("Aviso", "Nenhum padrão desenhado para salvar.")
            logging.warning("Tentativa de salvar um padrão vazio.")

    def _view_saved_patterns(self):
        """Exibe os padrões salvos em uma nova janela ou painel."""
        patterns = self.pattern_manager.load_patterns_from_db()
        if not patterns:
            messagebox.showinfo("Padrões Salvos", "Nenhum padrão salvo encontrado.")
            logging.info("Visualização de padrões solicitada, mas nenhum padrão encontrado.")
            return

        pattern_window = tk.Toplevel(self)
        pattern_window.title("Padrões Salvos")
        pattern_window.geometry("600x400")

        frame = ttk.Frame(pattern_window, padding=10)
        frame.pack(fill=tk.BOTH, expand=True)

        list_frame = ttk.Frame(frame)
        list_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(list_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        pattern_listbox = tk.Listbox(list_frame, yscrollcommand=scrollbar.set)
        pattern_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=pattern_listbox.yview)

        for p in patterns:
            pattern_listbox.insert(tk.END, f"ID: {p['id'][:8]}... | Tipo: {p.get('type', 'N/A')} | Concurso: {p.get('contest_index', 'N/A') + 1} | Tags: {', '.join(p.get('tags', []))}")

        def show_pattern_details(event):
            selection = pattern_listbox.curselection()
            if selection:
                index = selection[0]
                selected_pattern = patterns[index]
                details_text.config(state='normal')
                details_text.delete('1.0', tk.END)
                details_text.insert(tk.END, json.dumps(selected_pattern, indent=2))
                details_text.config(state='disabled')
                logging.info(f"Detalhes do padrão {selected_pattern['id'][:8]}... visualizados.")

        pattern_listbox.bind('<<ListboxSelect>>', show_pattern_details)

        details_text = tk.Text(frame, state='disabled', wrap='word', height=10)
        details_text.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=10)

    def _update_contest_range(self):
        """Updates the DataFrame to the selected contest range."""
        try:
            start = self.start_contest_var.get()
            end = self.end_contest_var.get()
            logging.info(f"Solicitada atualização do intervalo de concursos: {start} a {end}.")

            if start > end:
                messagebox.showerror("Erro de Intervalo", "O concurso de início deve ser menor ou igual ao de fim.")
                logging.error(f"Erro: Intervalo de concursos inválido ({start} > {end}).")
                return

            filtered_df = self._full_df[self._full_df['Concurso'].between(start, end)]

            if filtered_df.empty:
                messagebox.showwarning("Aviso", "Nenhum dado encontrado para o intervalo de concursos selecionado.")
                logging.warning(f"Nenhum dado encontrado para o intervalo {start}-{end}.")
                return

            self.df = filtered_df.reset_index(drop=True)
            self._initialize_animation_state()
            self._render_current_frame_sync()
            logging.info(f"DataFrame atualizado para o intervalo {start}-{end}.")

        except tk.TclError:
            messagebox.showerror("Erro de Entrada", "Por favor, insira números válidos para o intervalo.")
            logging.error("Erro de Tcl: entrada de intervalo de concursos inválida.")
        except Exception as e:
            messagebox.showerror("Erro", f"Ocorreu um erro: {e}")
            logging.error(f"Ocorreu um erro inesperado ao atualizar o intervalo de concursos: {e}")

    def _export_for_ai_training(self):
        """Exports saved pattern data for AI training."""
        try:
            patterns = self.pattern_manager.load_patterns_from_db()
            if not patterns:
                messagebox.showwarning("Aviso", "Nenhum padrão salvo para exportar.")
                logging.warning("Tentativa de exportar padrões sem dados.")
                return
            
            file_path = filedialog.asksaveasfilename(defaultextension=".json",
                                                     filetypes=[("JSON files", "*.json"), ("All Files", "*.*")])
            if file_path:
                with open(file_path, 'w') as f:
                    json.dump(patterns, f, indent=4)
                messagebox.showinfo("Sucesso", f"Padrões exportados com sucesso para {file_path}")
                logging.info(f"Padrões exportados com sucesso para {file_path}.")
        except Exception as e:
            messagebox.showerror("Erro", f"Ocorreu um erro ao exportar: {e}")
            logging.error(f"Erro ao exportar padrões para treinamento de IA: {e}")

    def _suggest_patterns_with_ai(self):
        """Simulates the suggestion of patterns by an AI and displays them."""
        logging.info("Solicitando sugestão de padrão à IA (simulado)...")
        ai_suggestion_id = self.ai_interaction.simulate_ai_suggestion()
        self._last_ai_suggested_pattern_id = ai_suggestion_id
        if ai_suggestion_id:
            messagebox.showinfo("Sugestão de IA", f"A IA sugeriu um padrão com o ID: {ai_suggestion_id[:8]}...")
            logging.info(f"Padrão de IA sugerido: {ai_suggestion_id}")
            self._render_current_frame_sync()
        else:
            messagebox.showinfo("Sugestão de IA", "A IA não conseguiu sugerir um novo padrão neste momento.")
            logging.info("A IA não sugeriu novos padrões.")

    def _evaluate_patterns(self):
        """Evaluates saved patterns against future contests."""
        try:
            logging.info("Iniciando avaliação de padrões...")
            patterns = self.pattern_manager.load_patterns_from_db()
            if not patterns:
                messagebox.showwarning("Aviso", "Nenhum padrão salvo para avaliar.")
                logging.warning("Avaliação de padrões: Nenhum padrão para avaliar.")
                return

            results = self.analysis_engine.evaluate_patterns(patterns, self.df)
            if not results:
                messagebox.showinfo("Avaliação de Padrões", "Nenhum padrão para avaliar ou dados insuficientes.")
                logging.info("Avaliação de padrões: Nenhum padrão para avaliar.")
                return
            
            evaluation_window = tk.Toplevel(self)
            evaluation_window.title("Resultados da Avaliação de Padrões")
            evaluation_window.geometry("800x600")
            
            text_widget = tk.Text(evaluation_window, wrap='word')
            text_widget.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
            text_widget.insert(tk.END, "Resultados da Avaliação:\n\n")
            text_widget.insert(tk.END, json.dumps(results, indent=2))
            text_widget.config(state='disabled')
            
            logging.info("Avaliação de padrões concluída e resultados exibidos.")
        except Exception as e:
            messagebox.showerror("Erro", f"Erro ao avaliar padrões: {e}")
            logging.error(f"Erro ao avaliar padrões: {e}")

    def _reapply_on_new_contests(self):
        """Reapplies patterns on new contests to test their effectiveness."""
        messagebox.showinfo("Reaplicar Padrões", "Simulando a reaplicação de padrões em novos concursos...")
        logging.info("Iniciando a reaplicação de padrões em novos concursos (simulado).")
        messagebox.showinfo("Reaplicar Padrões", "Reaplicação de padrões concluída (simulado).")
        logging.info("Reaplicação de padrões concluída (simulado).")

    def _generate_html_report(self):
        """Generates an HTML report with saved patterns and analysis."""
        try:
            logging.info("Iniciando a geração do relatório HTML...")
            patterns = self.pattern_manager.load_patterns_from_db()
            report_path = self.analysis_engine.generate_html_report(patterns, self.df)
            if report_path:
                messagebox.showinfo("Relatório Gerado", f"Relatório HTML gerado em: {report_path}")
                logging.info(f"Relatório HTML gerado em: {report_path}")
            else:
                messagebox.showwarning("Aviso", "Não foi possível gerar o relatório. Verifique os logs.")
                logging.warning("Falha ao gerar o relatório HTML.")
        except Exception as e:
            messagebox.showerror("Erro", f"Erro ao gerar o relatório HTML: {e}")
            logging.error(f"Erro ao gerar o relatório: {e}")

    def _record_ai_feedback(self, feedback_type):
        """Records user feedback on the last AI suggestion."""
        if self._last_ai_suggested_pattern_id:
            messagebox.showinfo("Feedback Registrado", f"Feedback de '{feedback_type}' registrado para o padrão da IA ID: {self._last_ai_suggested_pattern_id[:8]}...")
            logging.info(f"Feedback de IA registrado: {feedback_type} para o padrão {self._last_ai_suggested_pattern_id}")
            self._last_ai_suggested_pattern_id = None
        else:
            messagebox.showwarning("Aviso", "Nenhuma sugestão de IA recente para dar feedback.")
            logging.warning("Tentativa de registrar feedback sem uma sugestão de IA recente.")

    def _on_closing(self):
        """
        Handles the window closing event, ensuring the animation stops and
        the application exits cleanly.
        """
        logging.info("Closing animation window...")
        if self.after_id is not None:
            self.after_cancel(self.after_id)
        if hasattr(self, 'log_handler'):
            logging.getLogger().removeHandler(self.log_handler)
        self.destroy()
        if self.master:
            self.master.quit()


class AIInteractionAnimation:
    """
    Simulates AI interaction within the animation.
    """
    def __init__(self, pattern_manager):
        self.pattern_manager = pattern_manager

    def simulate_ai_suggestion(self):
        """
        Generates a simulated AI pattern.
        """
        logging.info("Simulating AI pattern suggestion...")
        ai_pattern = {
            'id': str(uuid.uuid4()),
            'type': 'circle',
            'confidence': 5,
            'tags': ['AI_SUGGESTION'],
            'contest_index': 0,
            'coords': [
                (np.random.uniform(0, 10), np.random.uniform(0, 6)),
                np.random.uniform(0.5, 2.0)
            ]
        }
        self.pattern_manager.save_pattern_to_db(ai_pattern)
        logging.info(f"Simulated AI pattern successfully generated: {ai_pattern['id']}")
        return ai_pattern['id']

if __name__ == "__main__":
    os.makedirs(os.path.dirname(ARQUIVO_DADOS_PROCESSADOS), exist_ok=True)

    if not os.path.exists(ARQUIVO_DADOS_PROCESSADOS):
        logging.info("Criando dados de exemplo para teste da janela de animação...")
        sample_data = {
            'Concurso': list(range(1, 201)),
            'Data': [f'2022-01-{i:02d}' for i in range(1, 201)],
            'Resultado': [
                sorted(np.random.choice(range(1, 61), 6, replace=False).tolist())
                for _ in range(200)
            ]
        }
        sample_df = pd.DataFrame(sample_data)
        sample_df.to_pickle(ARQUIVO_DADOS_PROCESSADOS)
        logging.info(f"Dados de exemplo criados em '{ARQUIVO_DADOS_PROCESSADOS}'.")
        
    setup_gpu_for_tensorflow()

    root = tk.Tk()
    root.withdraw()
    app = AnimationWindow(master=root)
    app.protocol("WM_DELETE_WINDOW", app._on_closing)
    root.mainloop()