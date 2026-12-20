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
    """Verifica se um número é primo."""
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
    """Verifica se um número é um quadrado perfeito."""
    if x < 0:
        return False
    r = int(math.isqrt(x))
    return r * r == x

def is_fibonacci(n: int) -> bool:
    """Verifica se um número é da sequência de Fibonacci."""
    return is_perfect_square(5 * n * n + 4) or is_perfect_square(5 * n * n - 4)

def is_triangular(n: int) -> bool:
    """Verifica se um número é triangular."""
    return is_perfect_square(8 * n + 1)

def parse_num_list(s):
    """Transforma '1, 2; 03' -> [1,2,3] (1..60)."""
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
    """Converte um valor para string, tratando None e NaN."""
    return "" if (isinstance(v, float) and pd.isna(v)) else ("" if v is None else str(v))

def smart_get(row, keys, default=None):
    """Busca um valor em uma linha de DataFrame com chaves alternativas."""
    for k in keys:
        if k in row and not (isinstance(row[k], float) and pd.isna(row[k])):
            return row[k]
    return default

def fmt_date(value) -> str:
    """Formata valores de data no padrão dd/mm/yyyy usando dayfirst=True (sem warnings)."""
    try:
        dt = pd.to_datetime(value, errors="coerce", dayfirst=True)
        if pd.isna(dt):
            return str_or_none(value)
        return dt.strftime("%d/%m/%Y")
    except Exception:
        return str_or_none(value)

# ===============================
# MatrixRenderer para marcação correta
# ===============================
class MatrixRenderer:
    """Classe para renderizar o grid de números com as marcações."""
    DEFAULT_COLORS = {
        "sorteio": COLOR_SORTEIO,
        "meu_chute": COLOR_CHUTE,
        "meus_numeros": COLOR_MEUS,
        "marcado_usuario": "#ff00ff",
        "default_tecnica": "#6c757d",
    }

    def draw_marked_numbers(self, canvas: tk.Canvas, number: int, marks, center_coords, cell_side: float):
        """Desenha as marcações (círculos) para um número no grid."""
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
    """A janela principal da aplicação de histórico de jogos."""
    def __init__(self, master=None, df_visoes=None, df_hist=None):
        super().__init__(master)
        self.title("Histórico Jogos V9.5.1 (Final Ajustado)")
        self.configure(bg=BG)
        self.geometry("1040x820")
        self.minsize(960, 700)
        self.protocol("WM_DELETE_WINDOW", self._on_closing)

        self.df_visoes = df_visoes
        self.df_hist = df_hist
        self.df_final = None
        self.selected_date = None
        self.selected_row_idx = None

        self.show_sorteio = tk.BooleanVar(value=True)
        self.show_chute   = tk.BooleanVar(value=True)
        self.show_meus    = tk.BooleanVar(value=True)

        self.detalhes_avancados = tk.BooleanVar(value=True)
        self.status_var   = tk.StringVar(value="Pronto.")

        self.cell_centers = {}
        self.cell_side = None
        self.current_sorteio = []
        self.current_meus = []
        self.current_chute = []

        self._build_top()
        self._build_body()
        self._bind_events()
        self._load_dataframes()

    # ---------- UI ----------
    def _build_top(self):
        """Cria o frame superior da interface."""
        top = ttk.Frame(self)
        top.grid(row=0, column=0, sticky="ew", padx=10, pady=8)
        top.grid_columnconfigure(0, weight=1)
        ttk.Label(top, text="Histórico Jogos", font=("Arial", 18, "bold")).grid(row=0, column=0, sticky="n")
        ttk.Button(top, text="Recarregar", command=self._load_dataframes).grid(row=0, column=1, sticky="e", padx=(10, 0))
        ttk.Button(top, text="Voltar", command=self._on_closing).grid(row=0, column=2, sticky="e", padx=(6, 0))

    def _build_body(self):
        """Cria o corpo principal da interface, com listas e o grid de números."""
        root = ttk.Frame(self)
        root.grid(row=1, column=0, sticky="nsew", padx=10)
        self.grid_rowconfigure(1, weight=1)
        self.grid_rowconfigure(2, weight=0)
        self.grid_rowconfigure(3, weight=0)
        self.grid_rowconfigure(4, weight=0)
        self.grid_columnconfigure(0, weight=1)

        root.grid_columnconfigure(0, weight=1)
        root.grid_columnconfigure(1, weight=1)
        root.grid_rowconfigure(0, weight=1)

        left = ttk.Frame(root)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        left.grid_rowconfigure(0, weight=1)
        left.grid_rowconfigure(1, weight=1)
        left.grid_columnconfigure(0, weight=1)

        lf_lista = ttk.LabelFrame(left, text='Lista Jogos (por data)')
        lf_lista.grid(row=0, column=0, sticky="nsew", pady=(0, 8))
        lf_lista.grid_columnconfigure(0, weight=1)
        lf_lista.grid_rowconfigure(0, weight=1)
        self.list_canvas = tk.Canvas(lf_lista, highlightthickness=0)
        self.list_canvas.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(lf_lista, orient="vertical", command=self.list_canvas.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.list_canvas.configure(yscrollcommand=sb.set)
        self.list_inner = ttk.Frame(self.list_canvas)
        self.list_canvas.create_window((0, 0), window=self.list_inner, anchor="nw")
        self.list_inner.bind("<Configure>", lambda e: self.list_canvas.configure(scrollregion=self.list_canvas.bbox("all")))

        lf_meus = ttk.LabelFrame(left, text="Lista Meus Números")
        lf_meus.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
        lf_meus.grid_columnconfigure(0, weight=1)
        lf_meus.grid_rowconfigure(0, weight=1)
        self.meus_canvas = tk.Canvas(lf_meus, highlightthickness=0)
        self.meus_canvas.grid(row=0, column=0, sticky="nsew")
        sb2 = ttk.Scrollbar(lf_meus, orient="vertical", command=self.meus_canvas.yview)
        sb2.grid(row=0, column=1, sticky="ns")
        self.meus_canvas.configure(yscrollcommand=sb2.set)
        self.meus_inner = ttk.Frame(self.meus_canvas)
        self.meus_canvas.create_window((0, 0), window=self.meus_inner, anchor="nw")
        self.meus_inner.bind("<Configure>", lambda e: self.meus_canvas.configure(scrollregion=self.meus_canvas.bbox("all")))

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

        legend = ttk.Frame(right)
        legend.grid(row=0, column=1, sticky="n", padx=(0, 6))
        self._legend_row(legend, 0, "Sorteio", COLOR_SORTEIO, self.show_sorteio, self._redraw_highlights)
        self._legend_row(legend, 1, "Meu chute", COLOR_CHUTE, self.show_chute, self._redraw_highlights)
        self._legend_row(legend, 2, "Meus números", COLOR_MEUS, self.show_meus, self._redraw_highlights)

        ttk.Label(legend, text="Taxa Acerto").grid(row=3, column=0, sticky="w", padx=(0,6), pady=2)
        self.entry_taxa_acerto = ttk.Entry(legend, width=8)
        self.entry_taxa_acerto.grid(row=3, column=1, sticky="w")

        ttk.Label(legend, text="Taxa Precisão").grid(row=4, column=0, sticky="w", padx=(0,6), pady=2)
        self.entry_taxa_precisao = ttk.Entry(legend, width=8)
        self.entry_taxa_precisao.grid(row=4, column=1, sticky="w")

        ttk.Separator(legend, orient="horizontal").grid(row=5, column=0, columnspan=2, sticky="ew", pady=(8,4))
        ttk.Checkbutton(legend, text="Detalhes avançados", variable=self.detalhes_avancados, command=self._refresh_details).grid(row=6, column=0, columnspan=2, sticky="w")

        lf_det = ttk.LabelFrame(self, text="Detalhes")
        lf_det.grid(row=2, column=0, sticky="ew", padx=10)
        self.txt_detalhes = scrolledtext.ScrolledText(lf_det, height=12, wrap="word", state="disabled")
        self.txt_detalhes.pack(fill="both", expand=True, padx=6, pady=6)

        lf_stats = ttk.LabelFrame(self, text="Estatísticas")
        lf_stats.grid(row=3, column=0, sticky="nsew", padx=10, pady=(0, 6))
        lf_stats.grid_columnconfigure(1, weight=1)
        ttk.Label(lf_stats, text="Acertos").grid(row=0, column=0, sticky="w", padx=6, pady=4)
        ttk.Label(lf_stats, text="Precisão (sobre sorteio)").grid(row=1, column=0, sticky="w", padx=6, pady=4)
        ttk.Label(lf_stats, text="Cobertura (sobre base)").grid(row=2, column=0, sticky="w", padx=6, pady=4)
        self.stat_acertos = ttk.Label(lf_stats, text="—"); self.stat_acertos.grid(row=0, column=1, sticky="w")
        self.stat_precisao = ttk.Label(lf_stats, text="—"); self.stat_precisao.grid(row=1, column=1, sticky="w")
        self.stat_cobertura = ttk.Label(lf_stats, text="—"); self.stat_cobertura.grid(row=2, column=1, sticky="w")

        status = ttk.Frame(self)
        status.grid(row=4, column=0, sticky="ew", padx=10, pady=(0, 10))
        status.grid_columnconfigure(0, weight=1)
        ttk.Label(status, textvariable=self.status_var, anchor="w").grid(row=0, column=0, sticky="ew")

    def _legend_row(self, parent, r, text, color, boolvar, cmd):
        """Cria uma linha na legenda da interface."""
        box = tk.Canvas(parent, width=LEGEND_BOX_SIZE, height=LEGEND_BOX_SIZE, highlightthickness=1, highlightbackground="#444")
        box.create_rectangle(2, 2, LEGEND_BOX_SIZE-2, LEGEND_BOX_SIZE-2, fill=color, outline="")
        box.grid(row=r, column=0, sticky="w", padx=(0, 6), pady=4)
        ttk.Checkbutton(parent, text=text, variable=boolvar, command=cmd).grid(row=r, column=1, sticky="w")

    # ---------- Cálculos principais (corrigidos) ----------
    def _calcular_stats(self, sorteio, meus, chute_nums):
        try:
            set_s = set(sorteio)
            base_total = set(meus) | set(chute_nums)
            acertos = set_s & base_total
            qtd_acertos = len(acertos)
            precisao = (qtd_acertos / max(1, len(set_s))) * 100.0
            cobertura = (qtd_acertos / max(1, len(base_total))) * 100.0 if base_total else 0.0
            return qtd_acertos, precisao, cobertura, sorted(acertos), sorted(base_total - set_s)
        except Exception as e:
            logger.error("Erro em _calcular_stats: %s", e)
            return 0, 0.0, 0.0, [], []
        except Exception as e:
            logger.error("Erro em _calcular_stats: %s", e)
            return 0, 0.0, 0.0, [], []

    def _calc_proximos(self, sorteio, base_nao_sorteio):
        """Calcula os números próximos ao sorteio na base não sorteada."""
        out = set()
        sset = set(sorteio)
        for n in base_nao_sorteio:
            if any(abs(n - s) == 1 for s in sset):
                out.add(n)
        return sorted(out)

    def _calc_estatisticas_sorteio(self, numeros):
        """Calcula estatísticas sobre um conjunto de números sorteados."""
        pares = sum(1 for n in numeros if n % 2 == 0)
        impares = len(numeros) - pares
        primos = sum(1 for n in numeros if is_prime(n))
        mult3 = sum(1 for n in numeros if n % 3 == 0)
        fib = sum(1 for n in numeros if is_fibonacci(n))
        triang = sum(1 for n in numeros if is_triangular(n))
        soma = sum(numeros)
        media = soma / max(1, len(numeros))
        var = sum((n - media) ** 2 for n in numeros) / max(1, len(numeros))
        desvio = math.sqrt(var)
        return {
            "pares": pares, "impares": impares, "primos": primos, "mult3": mult3,
            "fibonacci": fib, "triangulares": triang, "soma": soma,
            "media": media, "desvio": desvio
        }

    def _repetidos_concurso_anterior(self, data_alvo, numeros_sorteados):
        """Conta quantos números sorteados foram repetidos do concurso anterior."""
        try:
            if self.df_hist is None or self.df_hist.empty:
                return 0
            hist = self.df_hist.copy()
            if "Data Sorteio" in hist.columns:
                hist["Data Sorteio"] = pd.to_datetime(hist["Data Sorteio"], errors="coerce", dayfirst=True)
            else:
                return 0
            cur_date = pd.to_datetime(data_alvo, errors="coerce", dayfirst=True)
            if pd.isna(cur_date):
                return 0
            hist_sorted = hist.sort_values("Data Sorteio").reset_index(drop=True)
            idx = hist_sorted.index[hist_sorted["Data Sorteio"].dt.date == cur_date.date()].tolist()
            if not idx:
                return 0
            i = idx[0]
            if i == 0:
                return 0
            prev_nums = parse_num_list(hist_sorted.loc[i - 1].get("Números Sorteados", ""))
            return len(set(numeros_sorteados) & set(prev_nums))
        except Exception as e:
            logger.error("Erro repetidos concurso anterior: %s", e)
            return 0

    def _repetidos_meus_anteriores(self, data_alvo, meus):
        """Conta quantos números repetidos com os jogos anteriores."""
        try:
            if self.df_final is None or self.df_final.empty:
                return 0
            df_prev = self.df_final.copy()
            df_prev["Data Alvo"] = pd.to_datetime(df_prev["Data Alvo"], errors="coerce", dayfirst=True)
            cur_date = pd.to_datetime(data_alvo, errors="coerce", dayfirst=True)
            if pd.isna(cur_date):
                return 0
            prev_rows = df_prev[df_prev["Data Alvo"] < cur_date]
            conj_prev = set()
            for _, r in prev_rows.iterrows():
                conj_prev |= set(parse_num_list(r.get("Meus Numeros", "")))
            return len(set(meus) & conj_prev)
        except Exception as e:
            logger.error("Erro repetidos meus anteriores: %s", e)
            return 0

    # ---------- Data ----------
    def _load_dataframes(self):
        """Carrega os dados dos arquivos Excel ou dados de mock."""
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
                    self.df_visoes, self.df_hist = self._mock_dados()

            vis = self.df_visoes.copy() if self.df_visoes is not None else pd.DataFrame()
            if "Concurso" not in vis.columns:
                vis["Concurso"] = pd.NA
            vis["Data Alvo"] = pd.to_datetime(vis.get("Data Alvo"), errors="coerce", dayfirst=True).dt.date
            vis = vis.dropna(subset=["Data Alvo"])

            if self.df_hist is not None and not self.df_hist.empty:
                hist = self.df_hist.copy()
                if "Data Sorteio" in hist.columns:
                    hist["Data Sorteio"] = pd.to_datetime(hist["Data Sorteio"], errors="coerce", dayfirst=True).dt.date
                if "Números Sorteados" in hist.columns:
                    sorteios_map = hist.set_index("Data Sorteio")["Números Sorteados"]
                    vis["Numeros Sorteados"] = vis.apply(
                        lambda r: sorteios_map.get(r["Data Alvo"], r.get("Numeros Sorteados")),
                        axis=1
                    )
            
            # Unir "Meu Chute" com o chute associado
            if "Chute Associado" in vis.columns and "Meu Chute" in vis.columns:
                vis["Meu Chute"] = vis.apply(
                    lambda row: str_or_none(row["Meu Chute"]) + ", " + str_or_none(row["Chute Associado"]) if not pd.isna(row.get("Chute Associado")) else str_or_none(row["Meu Chute"]),
                    axis=1
                )
            
            self.df_final = vis.sort_values("Data Alvo", ascending=False).reset_index(drop=True)
            self._populate_date_list()
            self.status_var.set("Dados carregados.")
        except Exception as e:
            logger.exception(f"Erro ao carregar dataframes: {e}")
            self.df_final = pd.DataFrame()
            self._populate_date_list()
            self.status_var.set("Falha ao carregar dados.")

    # ---------- Listas (datas e jogos) ----------
    def _populate_date_list(self):
        """Popula a lista de datas de jogos na interface."""
        for w in self.list_inner.winfo_children():
            w.destroy()
        self._date_vars = []
        if self.df_final is None or self.df_final.empty:
            ttk.Label(self.list_inner, text="Nenhum dado disponível.").pack(padx=10, pady=10)
            return
        datas_unicas = sorted(self.df_final["Data Alvo"].dropna().unique(), reverse=True)
        self._date_values = datas_unicas
        for i, d in enumerate(datas_unicas):
            data_str = fmt_date(d)
            var = tk.BooleanVar(value=False)
            frm = ttk.Frame(self.list_inner)
            frm.grid(row=i, column=0, sticky="ew", padx=6, pady=4)
            ttk.Checkbutton(frm, variable=var, command=lambda i=i: self._on_date_clicked_index(i)).grid(row=0, column=0, padx=(0, 6))
            ttk.Label(frm, text=f"Data {data_str}").grid(row=0, column=1, sticky="w")
            self._date_vars.append(var)

    def _on_date_clicked_index(self, idx):
        """Lida com o clique em uma data na lista, atualizando a exibição."""
        try:
            is_checked = self._date_vars[idx].get() if 0 <= idx < len(self._date_vars) else False
            if not is_checked:
                for v in self._date_vars:
                    v.set(False)
                self.selected_date = None
                self.selected_row_idx = None
                for w in self.meus_inner.winfo_children():
                    w.destroy()
                self._clear_details()
                self._clear_canvas()
                self.status_var.set("Nenhum jogo selecionado.")
                return

            for i, v in enumerate(self._date_vars):
                if i != idx:
                    v.set(False)
            self.selected_row_idx = None
            self.selected_date = self._date_values[idx]
            
            self._populate_meus_list(self.selected_date)
            self._clear_details()
            self._clear_canvas()
            self._clear_stats()
            self.status_var.set(f"Jogos de {fmt_date(self.selected_date)} prontos para seleção.")

        except Exception as e:
            logger.error("Erro ao selecionar data: %s", e)
            self.status_var.set("Erro ao selecionar data.")

    def _populate_meus_list(self, data):
        """Popula a lista de 'Meus Números' para a data selecionada."""
        for w in self.meus_inner.winfo_children():
            w.destroy()
        
        df_for_date = self.df_final[self.df_final["Data Alvo"] == data].reset_index(drop=True)
        
        self.list_meus_data = []
        for i, row in df_for_date.iterrows():
            chute = parse_num_list(smart_get(row, ["Meu Chute", "Chute"]))
            meus = parse_num_list(smart_get(row, ["Meus Numeros"]))
            sorteio = parse_num_list(smart_get(row, ["Numeros Sorteados", "Sorteio"]))
            
            qtd_acertos, precisao, cobertura, _, _ = self._calcular_stats(sorteio, meus, chute)
            
            nome = str_or_none(row.get("Nome Tecnica")) or "N/A"
            if not nome.strip():
                nome = "N/A"
            
            btn = ttk.Button(self.meus_inner, text=f"Tecnica: {nome} ({qtd_acertos} acertos)", 
                             command=lambda i=i: self._on_meus_clicked(i))
            btn.pack(fill="x", padx=6, pady=2)
            self.list_meus_data.append(row)

    def _on_meus_clicked(self, idx):
        """Lida com o clique em um jogo de 'Meus Números'."""
        self.selected_row_idx = idx
        self.status_var.set(f"Jogo {idx + 1} selecionado. Processando...")
        self._refresh_details()
        self.after(100, self._draw_grid_and_highlights)

    # ---------- Grid e Destaques ----------
    def _bind_events(self):
        """Associa eventos do Tkinter."""
        self.canvas.bind("<Configure>", self._resize_canvas)
        self.canvas.bind("<Button-1>", self._on_canvas_click)

    def _resize_canvas(self, event=None):
        """Redesenha o grid ao redimensionar a janela."""
        self._draw_grid()
        self._draw_grid_numbers()
        self._draw_grid_and_highlights()

    def _draw_grid(self):
        """Desenha as linhas do grid."""
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        self.canvas.delete("grid_line")
        num_cols = 10
        num_rows = 6
        cell_side_w = w / num_cols
        cell_side_h = h / num_rows
        self.cell_side = min(cell_side_w, cell_side_h)
        x_offset = (w - self.cell_side * num_cols) / 2
        y_offset = (h - self.cell_side * num_rows) / 2

        for i in range(num_rows + 1):
            y = i * self.cell_side + y_offset
            self.canvas.create_line(x_offset, y, x_offset + num_cols * self.cell_side, y, fill=GRID_LINE, tags="grid_line")
        for i in range(num_cols + 1):
            x = i * self.cell_side + x_offset
            self.canvas.create_line(x, y_offset, x, y_offset + num_rows * self.cell_side, fill=GRID_LINE, tags="grid_line")

    def _draw_grid_numbers(self):
        """Desenha os números dentro do grid."""
        self.canvas.delete("grid_number")
        self.cell_centers = {}
        num_cols = 10
        num_rows = 6
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        x_offset = (w - self.cell_side * num_cols) / 2
        y_offset = (h - self.cell_side * num_rows) / 2

        for i in range(1, 61):
            row = (i - 1) // num_cols
            col = (i - 1) % num_cols
            cx = x_offset + (col + 0.5) * self.cell_side
            cy = y_offset + (row + 0.5) * self.cell_side
            self.canvas.create_text(cx, cy, text=str(i), font=("Arial", max(8, int(self.cell_side * 0.3))), tags="grid_number")
            self.cell_centers[i] = (cx, cy)

    def _clear_canvas(self):
        """Limpa as marcações do canvas."""
        self.canvas.delete("mark")
        for i in range(1, 61):
            self.canvas.delete(f"mark_{i}")

    def _draw_grid_and_highlights(self):
        """Redesenha o grid e os destaques dos números."""
        if self.selected_row_idx is None:
            return
        
        self._clear_canvas()
        self._draw_grid()
        self._draw_grid_numbers()
        
        row_data = self.list_meus_data[self.selected_row_idx]
        
        sorteio_nums = parse_num_list(smart_get(row_data, ["Numeros Sorteados", "Sorteio"]))
        chute_nums = parse_num_list(smart_get(row_data, ["Meu Chute", "Chute"]))
        meus_nums = parse_num_list(smart_get(row_data, ["Meus Numeros"]))

        self.current_sorteio = sorteio_nums
        self.current_chute = chute_nums
        self.current_meus = meus_nums

        self._redraw_highlights()

    def _redraw_highlights(self):
        """Redesenha as marcações com base nas caixas de seleção."""
        self._clear_canvas_highlights()
        
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        
        marks_by_number = {}
        for i in range(1, 61):
            marks_by_number[i] = []

        if self.show_sorteio.get():
            for n in self.current_sorteio:
                marks_by_number[n].append((COLOR_SORTEIO, "sorteio"))
        if self.show_chute.get():
            for n in self.current_chute:
                marks_by_number[n].append((COLOR_CHUTE, "meu_chute"))
        if self.show_meus.get():
            for n in self.current_meus:
                marks_by_number[n].append((COLOR_MEUS, "meus_numeros"))

        for n, marks in marks_by_number.items():
            if marks:
                matrix_renderer.draw_marked_numbers(self.canvas, n, marks, self.cell_centers.get(n), self.cell_side)

    def _clear_canvas_highlights(self):
        """Remove apenas as marcações (sem tocar nas linhas do grid e números)."""
        for i in range(1, 61):
            self.canvas.delete(f"mark_{i}")

    def _on_canvas_click(self, event):
        """Lida com o clique no canvas para exibir detalhes do número."""
        for num, (cx, cy) in self.cell_centers.items():
            dist = ((event.x - cx)**2 + (event.y - cy)**2)**0.5
            if dist < self.cell_side * 0.4:
                self._show_number_details(num)
                break
    
    def _show_number_details(self, num):
        """Exibe detalhes do número clicado na área de detalhes."""
        row_data = self.list_meus_data[self.selected_row_idx]
        det = "Detalhes do Número:\n\n"
        det += f"Número: {num}\n"
        det += f"É primo? {'Sim' if is_prime(num) else 'Não'}\n"
        det += f"É Fibonacci? {'Sim' if is_fibonacci(num) else 'Não'}\n"
        det += f"É triangular? {'Sim' if is_triangular(num) else 'Não'}\n"
        det += f"É par? {'Sim' if num % 2 == 0 else 'Não'}\n"
        det += f"É múltiplo de 3? {'Sim' if num % 3 == 0 else 'Não'}\n"

        if num in self.current_sorteio:
            det += "\nEste número foi sorteado.\n"
        if num in self.current_chute:
            det += "Este número estava no 'Meu Chute'.\n"
        if num in self.current_meus:
            det += "Este número estava em 'Meus Números'.\n"

        self._update_text_details(det)

    # ---------- Detalhes e Estatísticas ----------
    def _refresh_details(self):
        """Atualiza a área de detalhes com base na seleção e nos detalhes avançados."""
        if self.selected_row_idx is None:
            self._clear_details()
            self._clear_stats()
            return
        
        row_data = self.list_meus_data[self.selected_row_idx]
        sorteio_nums = parse_num_list(smart_get(row_data, ["Numeros Sorteados", "Sorteio"]))
        meus_nums = parse_num_list(smart_get(row_data, ["Meus Numeros"]))
        chute_nums = parse_num_list(smart_get(row_data, ["Meu Chute", "Chute"]))

        qtd_acertos, precisao, cobertura, acertos, base_nao_s = self._calcular_stats(sorteio_nums, meus_nums, chute_nums)
        proximos = self._calc_proximos(sorteio_nums, base_nao_s)
        
        self.stat_acertos.config(text=str(qtd_acertos))
        self.stat_precisao.config(text=f"{precisao:.2f}%")
        self.stat_cobertura.config(text=f"{cobertura:.2f}%")
        
        self.entry_taxa_acerto.delete(0, tk.END)
        self.entry_taxa_acerto.insert(0, f"{precisao:.2f}%")
        self.entry_taxa_precisao.delete(0, tk.END)
        self.entry_taxa_precisao.insert(0, f"{cobertura:.2f}%")

        details_text = self._generate_details_text(row_data, sorteio_nums, chute_nums, meus_nums, acertos, proximos)
        self._update_text_details(details_text)

    def _generate_details_text(self, row_data, sorteio_nums, chute_nums, meus_nums, acertos, proximos):
        """Gera o texto completo para a área de detalhes."""
        details = []
        
        details.append(f"Data Alvo: {fmt_date(row_data['Data Alvo'])}")
        details.append(f"Concurso: {str_or_none(row_data['Concurso'])}")
        details.append(f"Nome Técnica: {str_or_none(row_data.get('Nome Tecnica', 'N/A'))}")
        details.append(f"Descrição: {str_or_none(row_data.get('Descricao', 'N/A'))}")
        details.append(f"Pipeline: {str_or_none(row_data.get('Pipeline', 'N/A'))}")
        
        details.append("\n--- Análise dos números ---\n")
        details.append(f"Números Sorteados: {', '.join(map(str, sorted(sorteio_nums)))}")
        details.append(f"Meus Números: {', '.join(map(str, sorted(meus_nums)))}")
        details.append(f"Meu Chute: {', '.join(map(str, sorted(chute_nums)))}")
        details.append(f"Acertos: {', '.join(map(str, acertos))}")
        
        if self.detalhes_avancados.get():
            details.append("\n--- Detalhes Avançados ---\n")
            details.append(f"Números próximos (acertou 1 para cima ou para baixo): {', '.join(map(str, proximos))}")
            
            estats_sorteio = self._calc_estatisticas_sorteio(sorteio_nums)
            estats_chute = self._calc_estatisticas_sorteio(chute_nums)
            
            details.append("\n-- Estatísticas do Sorteio --")
            for k, v in estats_sorteio.items():
                details.append(f"  {k.capitalize()}: {v:.2f}" if isinstance(v, float) else f"  {k.capitalize()}: {v}")
            details.append(f"  Repetidos do concurso anterior: {self._repetidos_concurso_anterior(row_data['Data Alvo'], sorteio_nums)}")

            details.append("\n-- Estatísticas do Chute --")
            for k, v in estats_chute.items():
                details.append(f"  {k.capitalize()}: {v:.2f}" if isinstance(v, float) else f"  {k.capitalize()}: {v}")
            details.append(f"  Repetidos de jogos anteriores: {self._repetidos_meus_anteriores(row_data['Data Alvo'], meus_nums)}")

        return "\n".join(details)

    def _update_text_details(self, text):
        """Atualiza o conteúdo da área de detalhes."""
        self.txt_detalhes.config(state="normal")
        self.txt_detalhes.delete("1.0", tk.END)
        self.txt_detalhes.insert("1.0", text)
        self.txt_detalhes.config(state="disabled")

    def _clear_details(self):
        """Limpa a área de detalhes."""
        self._update_text_details("Nenhum jogo selecionado. Selecione um na lista à esquerda.")

    def _clear_stats(self):
        """Limpa os campos de estatísticas."""
        self.stat_acertos.config(text="—")
        self.stat_precisao.config(text="—")
        self.stat_cobertura.config(text="—")
        self.entry_taxa_acerto.delete(0, tk.END)
        self.entry_taxa_precisao.delete(0, tk.END)

    # ---------- Mock Data (para testes) ----------
    def _mock_dados(self):
        """Cria dados de mock para demonstração."""
        data = []
        for i in range(5):
            data.append({
                "Data Alvo": f"28/10/2020",
                "Concurso": 2313,
                "Numeros Sorteados": "1, 9, 10, 27, 44, 60",
                "Meu Chute": "5, 7, 10, 27, 43, 60",
                "Meus Numeros": f"1, 10, 27, 44, 50, {51 + i}",
                "Nome Tecnica": f"Técnica Z{i + 1}",
                "Descricao": "Varredura por diagonais",
                "Pipeline": "Diagonal -> AI Filter",
                "Formato da Matriz": "cross",
                "Probabilidade": 3.2,
                "Data Feito": "28/10/2020"
            })
        df_vis = pd.DataFrame(data)
        df_hist = pd.DataFrame({
            "Data Sorteio": ["28/10/2020", "29/10/2020"],
            "Concurso": [2313, 2314],
            "Números Sorteados": ["2, 4, 6, 14, 18, 20", "1, 9, 10, 27, 44, 60"]
        })
        return df_vis, df_hist

    def _on_closing(self):
        """Lida com o fechamento da janela."""
        try:
            self.destroy()
        except Exception:
            pass

# ---------- Launcher ----------
def main():
    root = tk.Tk()
    root.title("Launcher - Histórico Jogos V9.5.1 (Final Ajustado)")
    

    def on_app_launch():
        app = HistoricoJogosApp(root)
        root.wait_window(app)

    main_frame = ttk.Frame(root, padding=20)
    main_frame.pack()
    

    ttk.Label(main_frame, text="Lançar Histórico Jogos App", font=("Arial", 14, "bold")).pack(pady=10)
    ttk.Button(main_frame, text="Lançar App", command=on_app_launch).pack()

    root.mainloop()

if __name__ == "__main__":
    main()

    def _on_meus_numeros_changed(self):
        import random
        selecionados = [n for n,v in self.var_meus_numeros.items() if v.get()]
        cores = {}
        if len(selecionados) > 1:
            base_cores = ["red","blue","green","purple","orange","brown","teal","magenta"]
            random.shuffle(base_cores)
            for i,n in enumerate(selecionados):
                cores[n] = base_cores[i % len(base_cores)]
        for n,cb in self.check_meus_numeros.items():
            if n in cores:
                cb.config(fg=cores[n])
            else:
                cb.config(fg="black")
