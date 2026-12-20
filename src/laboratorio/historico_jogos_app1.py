import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import pandas as pd
import math
import logging
from pathlib import Path

# ===============================
# Configurações e Constantes
# ===============================
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

ARQUIVO_EXCEL_PRINCIPAL = Path("dados_processados/laboratorio_palpites_esoterico.xlsx")
ABA_MINHAS_VISOES = "MinhasVisoes"
ABA_HISTORICO_JOGOS = "HistoricoJogos"

BG = "#f5f5f5"
GRID_LINE = "#777777"
COLOR_SORTEIO = "#2d6cdf"
COLOR_CHUTE   = "#25a18e"
COLOR_MEUS    = "#c97b00"
LEGEND_BOX_SIZE = 14

# ===============================
# Utilidades matemáticas e datas
# ===============================
def is_prime(n: int) -> bool:
    if n < 2:
        return False
    if n in (2, 3):
        return True
    if n % 2 == 0 or n % 3 == 0:
        return False
    r = int(math.sqrt(n))
    f = 5
    while f <= r:
        if n % f == 0 or n % (f + 2) == 0:
            return False
        f += 6
    return True

def is_perfect_square(x: int) -> bool:
    if x < 0:
        return False
    r = int(math.isqrt(x))
    return r * r == x

def is_fibonacci(n: int) -> bool:
    return is_perfect_square(5 * n * n + 4) or is_perfect_square(5 * n * n - 4)

def is_triangular(n: int) -> bool:
    return is_perfect_square(8 * n + 1)

def parse_num_list(s):
    if s is None or (isinstance(s, float) and pd.isna(s)):
        return []
    if not isinstance(s, str):
        s = str(s)
    tokens = s.replace(";", ",").split(",")
    out = []
    for t in tokens:
        t = t.strip()
        if t.isdigit():
            v = int(t)
            if 1 <= v <= 60:
                out.append(v)
    return sorted(set(out))

def str_or_none(v):
    return "" if (isinstance(v, float) and pd.isna(v)) else ("" if v is None else str(v))

# ===============================
# MatrixRenderer
# ===============================
class MatrixRenderer:
    DEFAULT_COLORS = {
        "sorteio": COLOR_SORTEIO,
        "meu_chute": COLOR_CHUTE,
        "meus_numeros": COLOR_MEUS,
        "marcado_usuario": "#ff00ff",
        "default_tecnica": "#6c757d",
    }

    def draw_marked_numbers(self, canvas: tk.Canvas, number: int, marks, center_coords, cell_side: float):
        canvas.delete(f"mark_{number}")
        if not center_coords or not cell_side:
            return
        cx, cy = center_coords
        max_radius = max(2, cell_side * 0.45)
        n = max(1, len(marks))
        step = max(2, int(max_radius / (n + 1)))
        current = max_radius
        priority = ["sorteio", "meus_numeros", "meu_chute", "marcado_usuario"]
        marks_sorted = sorted(marks, key=lambda x: priority.index(x[1]) if x[1] in priority else len(priority))
        for color, mtype in marks_sorted:
            if current <= 1:
                break
            x1 = cx - current; y1 = cy - current
            x2 = cx + current; y2 = cy + current
            canvas.create_oval(x1, y1, x2, y2, outline=color, width=2, tags=f"mark_{number}")
            current -= step

matrix_renderer = MatrixRenderer()

# ===============================
# App Principal
# ===============================
class HistoricoJogosApp(tk.Toplevel):
    def __init__(self, master=None, df_visoes=None, df_hist=None):
        super().__init__(master)
        self.title("Histórico Jogos V9.6 - Ajustado com Marcações")
        self.configure(bg=BG)
        self.geometry("1040x820")
        self.minsize(960, 700)
        self.protocol("WM_DELETE_WINDOW", self._on_closing)

        self.df_visoes = df_visoes
        self.df_hist = df_hist
        self.df_final = None

        # Checkboxes agora começam desmarcados
        self.show_sorteio = tk.BooleanVar(value=False)
        self.show_chute   = tk.BooleanVar(value=False)
        self.show_meus    = tk.BooleanVar(value=False)

        self.detalhes_avancados = tk.BooleanVar(value=True)
        self.status_var   = tk.StringVar(value="Pronto.")

        self.cell_centers = {}
        self.cell_side = None

        # Atributos de desenho de linha
        self.line_mode = False
        self.line_start_x = None
        self.line_start_y = None
        self.current_drawing_line_id = None
        self.line_data = []

        self._build_top()
        self._build_body()
        self._bind_events()
        self._load_dataframes()

    # ---------- UI ----------
    def _build_top(self):
        top = ttk.Frame(self)
        top.grid(row=0, column=0, sticky="ew", padx=10, pady=8)
        top.grid_columnconfigure(0, weight=1)
        ttk.Label(top, text="Histórico Jogos", font=("Arial", 18, "bold")).grid(row=0, column=0, sticky="n")
        ttk.Button(top, text="Recarregar", command=self._load_dataframes).grid(row=0, column=1, sticky="e", padx=(10, 0))
        ttk.Button(top, text="Voltar", command=self._on_closing).grid(row=0, column=2, sticky="e", padx=(6, 0))

    def _build_body(self):
        root = ttk.Frame(self)
        root.grid(row=1, column=0, sticky="nsew", padx=10)
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        right = ttk.Frame(root)
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_rowconfigure(0, weight=1)
        right.grid_columnconfigure(0, weight=1)

        self.grid_frame = ttk.Frame(right)
        self.grid_frame.grid(row=0, column=0, sticky="nsew", pady=(0, 10))
        self.grid_frame.grid_rowconfigure(0, weight=1)
        self.grid_frame.grid_columnconfigure(0, weight=1)

        self.canvas = tk.Canvas(self.grid_frame, bg="white", highlightthickness=1, highlightbackground=GRID_LINE)
        self.canvas.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        # Botão de marcar linha
        ttk.Button(right, text="✏️ Marcar Linha", command=self._toggle_line_mode).grid(row=1, column=0, sticky="ew", pady=5)

        lf_det = ttk.LabelFrame(self, text="Detalhes")
        lf_det.grid(row=2, column=0, sticky="ew", padx=10)
        self.txt_detalhes = scrolledtext.ScrolledText(lf_det, height=12, wrap="word", state="disabled")
        self.txt_detalhes.pack(fill="both", expand=True, padx=6, pady=6)

        status = ttk.Frame(self)
        status.grid(row=4, column=0, sticky="ew", padx=10, pady=(0, 10))
        status.grid_columnconfigure(0, weight=1)
        ttk.Label(status, textvariable=self.status_var, anchor="w").grid(row=0, column=0, sticky="ew")

    # ---------- Lógica de marcação de linhas ----------
    def _toggle_line_mode(self):
        self.line_mode = not self.line_mode
        self.status_var.set("Modo linha ativo" if self.line_mode else "Modo normal")
        if self.line_mode:
            self.canvas.bind("<Button-1>", self._on_canvas_click)
            self.canvas.bind("<B1-Motion>", self._on_canvas_drag)
            self.canvas.bind("<ButtonRelease-1>", self._on_canvas_release)
        else:
            self.canvas.unbind("<Button-1>")
            self.canvas.unbind("<B1-Motion>")
            self.canvas.unbind("<ButtonRelease-1>")

    def _on_canvas_click(self, event):
        if self.line_mode:
            self.line_start_x, self.line_start_y = event.x, event.y
            self.current_drawing_line_id = self.canvas.create_line(event.x, event.y, event.x, event.y, fill="blue", width=2)

    def _on_canvas_drag(self, event):
        if self.line_mode and self.current_drawing_line_id:
            self.canvas.coords(self.current_drawing_line_id, self.line_start_x, self.line_start_y, event.x, event.y)

    def _on_canvas_release(self, event):
        if self.line_mode and self.current_drawing_line_id:
            self.line_data.append(((self.line_start_x, self.line_start_y), (event.x, event.y)))
            self.current_drawing_line_id = None

    # ---------- Dados ----------
    def _load_dataframes(self):
        try:
            if self.df_visoes is None or self.df_hist is None:
                if ARQUIVO_EXCEL_PRINCIPAL.exists():
                    xls = pd.ExcelFile(ARQUIVO_EXCEL_PRINCIPAL)
                    if self.df_visoes is None and ABA_MINHAS_VISOES in xls.sheet_names:
                        self.df_visoes = pd.read_excel(xls, sheet_name=ABA_MINHAS_VISOES)
                    if self.df_hist is None and ABA_HISTORICO_JOGOS in xls.sheet_names:
                        self.df_hist = pd.read_excel(xls, sheet_name=ABA_HISTORICO_JOGOS)
                else:
                    logger.warning(f"Arquivo não encontrado: {ARQUIVO_EXCEL_PRINCIPAL}")

        except Exception as e:
            logger.error(f"Erro ao carregar dataframes: {e}")

    # ---------- Eventos ----------
    def _bind_events(self):
        pass

    def _on_closing(self):
        self.destroy()
