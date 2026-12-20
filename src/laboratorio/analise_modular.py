# analiseV62_modular.py
import os, json, pickle, re
from datetime import datetime
from collections import Counter
import tkinter as tk
from tkinter import ttk, messagebox
import pandas as pd

# caminhos
DATA_DIR  = "dados_processados"
XLSX_NAME = "laboratorio_palpites_esoterico.xlsx"
XLSX_PATH = os.path.join(DATA_DIR, XLSX_NAME)
CACHE_PKL  = os.path.join(DATA_DIR, "dataset_unificado.pkl")
CACHE_META = os.path.join(DATA_DIR, "dataset_unificado.meta.json")
PADROES_DIR = os.path.join(DATA_DIR, "padroes")

# ==== helpers de parse (v6.2) ====
def _clean_str(v):
    if v is None: return ""
    s = str(v).strip()
    return "" if s.lower() in {"nan","nat","none"} else s

def _parse_dezenas(val):
    s = _clean_str(val)
    if not s: return []
    parts = [p for p in re.split(r"[\s,;]+", s) if p.isdigit()]
    out = [int(p) for p in parts if 1 <= int(p) <= 60]
    return out[:6]

def _try_parse_date(v):
    try:
        return str(pd.to_datetime(v, dayfirst=True).date())
    except Exception:
        return _clean_str(v)[:10]

def _first_col(df, names):
    for n in names:
        if n in df.columns: return n
    return None

def _find_num_columns(df):
    cols = []
    for c in df.columns:
        if re.search(r"\d", str(c)) or "Dezena" in str(c):
            cols.append(c)
    return cols

# ==== leitura das fontes e long-form ====
def _read_excel_sources():
    dfs = {}
    try:
        dfs["MinhasVisoes"] = pd.read_excel(XLSX_PATH, sheet_name="MinhasVisoes")
    except: pass
    try:
        dfs["HistoricoJogos"] = pd.read_excel(XLSX_PATH, sheet_name="HistoricoJogos")
    except: pass
    try:
        dfs["Resultados_Consenso_Final"] = pd.read_excel(XLSX_PATH, sheet_name="Resultados_Consenso_Final")
    except: pass
    return dfs

def _long_from_minhasvisoes(df):
    if df is None or df.empty: return pd.DataFrame()
    concurso_col = _first_col(df, ["Concurso"])
    data_col = _first_col(df, ["Data Alvo","Data Sorteio","Data"])
    dezenas_cols = _find_num_columns(df)
    rows=[]
    for _,row in df.iterrows():
        for c in dezenas_cols:
            dez = _parse_dezenas(row.get(c))
            if dez:
                rows.append({
                    "Concurso": _clean_str(row.get(concurso_col)),
                    "Data": _try_parse_date(row.get(data_col)),
                    "Fonte":"MinhasVisoes","Tipo":"Meus_Numeros","Entrada":f"[{c}]",
                    "Dezenas": dez
                })
    return pd.DataFrame(rows)

def _long_from_historico(df):
    if df is None or df.empty: return pd.DataFrame()
    concurso_col = _first_col(df, ["Concurso","Concurso Nº"])
    data_col = _first_col(df, ["Data Sorteio","Data"])
    dezenas_cols = _find_num_columns(df)
    rows=[]
    for _,row in df.iterrows():
        for c in dezenas_cols:
            dez = _parse_dezenas(row.get(c))
            if dez:
                rows.append({
                    "Concurso": _clean_str(row.get(concurso_col)),
                    "Data": _try_parse_date(row.get(data_col)),
                    "Fonte":"HistoricoJogos","Tipo":"Numeros_Sorteados","Entrada":f"[{c}]",
                    "Dezenas": dez
                })
    return pd.DataFrame(rows)

def _long_from_consenso(df):
    if df is None or df.empty: return pd.DataFrame()
    concurso_col = _first_col(df, ["Concurso","Concurso Nº","Nº do Concurso"])
    data_col = _first_col(df, ["Data Sorteio","Data","Data do Sorteio"])
    dezenas_cols = _find_num_columns(df)
    rows=[]
    for _,row in df.iterrows():
        for c in dezenas_cols:
            dez = _parse_dezenas(row.get(c))
            if dez:
                rows.append({
                    "Concurso": _clean_str(row.get(concurso_col)),
                    "Data": _try_parse_date(row.get(data_col)),
                    "Fonte":"Resultados_Consenso_Final","Tipo":"Consenso_Final","Entrada":f"[{c}]",
                    "Dezenas": dez
                })
    return pd.DataFrame(rows)

def _build_unificado():
    sources = _read_excel_sources()
    parts = [
        _long_from_minhasvisoes(sources.get("MinhasVisoes")),
        _long_from_historico(sources.get("HistoricoJogos")),
        _long_from_consenso(sources.get("Resultados_Consenso_Final")),
    ]
    dfU = pd.concat([p for p in parts if p is not None and not p.empty], ignore_index=True)
    if not dfU.empty:
        dfU["Concurso"]=dfU["Concurso"].astype(str).str.strip()
        dfU["Data"]=dfU["Data"].astype(str).str[:10]
        dfU["Tipo"]=dfU["Tipo"].astype(str)
        dfU["Entrada"]=dfU["Entrada"].astype(str)
    with open(CACHE_PKL,"wb") as f: pickle.dump(dfU, f)
    meta = {"linhas":int(len(dfU)),"gerado_em":datetime.now().isoformat()}
    with open(CACHE_META,"w",encoding="utf-8") as f: json.dump(meta, f, ensure_ascii=False, indent=2)
    return dfU, meta

def _load_unificado_from_cache():
    if not os.path.exists(CACHE_PKL): return None, None
    try:
        with open(CACHE_PKL,"rb") as f: dfU = pickle.load(f)
        with open(CACHE_META,"r",encoding="utf-8") as f: meta = json.load(f)
        return dfU, meta
    except: return None, None

# ==== UI ====
import analise_padroes
import gerar_chute_AI
import analise_AI

# class App(tk.Tk):
#     def __init__(self):
#         super().__init__()
#         self.title("Análise v6.2 – Modular")
#         self.geometry("1100x650")
#         self.dfU = None
#         self.meta = {}
#         self.concursos_ord = []
#         self.mapa_concurso_to_rows = {}
#         self._build_ui()
#         self._log("Clique em 'Analisar / Carregar' (1º clique carrega; 2º clique analisa seus números).")

#     def _build_ui(self):
#         main = ttk.PanedWindow(self, orient=tk.HORIZONTAL); main.pack(fill=tk.BOTH, expand=True)
#         left = ttk.Frame(main, width=380); main.add(left, weight=1)
#         right = ttk.Frame(main); right.columnconfigure(0, weight=1); right.rowconfigure(1, weight=1); main.add(right, weight=3)

#         ttk.Label(left, text="Concursos (de MinhasVisoes)").pack(anchor="w", padx=6, pady=(6,0))
#         self.lb_concursos = tk.Listbox(left, height=14, exportselection=False)
#         self.lb_concursos.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
#         self.lb_concursos.bind("<<ListboxSelect>>", self.on_select_concurso)

#         ttk.Label(left, text="Itens do concurso (Meus/AI/Oficiais)").pack(anchor="w", padx=6)
#         self.lb_numeros = tk.Listbox(left, height=16, selectmode=tk.EXTENDED, exportselection=False)
#         self.lb_numeros.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)

#         top = ttk.Frame(right); top.grid(row=0, column=0, sticky="we", pady=6)
#         ttk.Button(top, text="Analisar / Carregar", command=self.on_analisar_carregar).pack(side=tk.LEFT, padx=4)
#         ttk.Button(top, text="Gerar chute", command=self.on_gerar_chute).pack(side=tk.LEFT, padx=4)
#         ttk.Button(top, text="Gerar relatório", command=self.on_relatorio).pack(side=tk.LEFT, padx=4)
#         ttk.Button(top, text="Sair", command=self.destroy).pack(side=tk.RIGHT, padx=4)

#         self.txt = tk.Text(right, bg="#111", fg="#eee", insertbackground="#eee"); self.txt.grid(row=1, column=0, sticky="nsew")

#     def _log(self, msg):
#         self.txt.insert(tk.END, f"[{datetime.now().strftime('%H:%M:%S')}] {msg}\n"); self.txt.see(tk.END)

class App(tk.Toplevel):
    def __init__(self, master=None):
        super().__init__(master)
        self.master = master
        self.title("Análise v6.2 – Modular (Tela AI)")
        self.geometry("1100x650")
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        # estado
        self.dfU = None
        self.meta = {}
        self.concursos_ord = []
        self.mapa_concurso_to_rows = {}

        # ui
        self._build_ui()
        self._log("Clique em 'Analisar / Carregar' (1º clique carrega; 2º clique analisa seus números).")

    def _build_ui(self):
        main = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        main.pack(fill=tk.BOTH, expand=True)

        left = ttk.Frame(main, width=380)
        main.add(left, weight=1)

        right = ttk.Frame(main)
        right.columnconfigure(0, weight=1)
        right.rowconfigure(1, weight=1)
        main.add(right, weight=3)

        ttk.Label(left, text="Concursos (de MinhasVisoes)").pack(anchor="w", padx=6, pady=(6,0))
        self.lb_concursos = tk.Listbox(left, height=14, exportselection=False)
        self.lb_concursos.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        self.lb_concursos.bind("<<ListboxSelect>>", self.on_select_concurso)

        ttk.Label(left, text="Itens do concurso (Meus/AI/Oficiais)").pack(anchor="w", padx=6)
        self.lb_numeros = tk.Listbox(left, height=16, selectmode=tk.EXTENDED, exportselection=False)
        self.lb_numeros.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)

        top = ttk.Frame(right)
        top.grid(row=0, column=0, sticky="we", pady=6)

        ttk.Button(top, text="Analisar / Carregar", command=self.on_analisar_carregar).pack(side=tk.LEFT, padx=4)
        ttk.Button(top, text="Gerar chute", command=self.on_gerar_chute).pack(side=tk.LEFT, padx=4)
        ttk.Button(top, text="Gerar relatório", command=self.on_relatorio).pack(side=tk.LEFT, padx=4)
        ttk.Button(top, text="Fechar", command=self._on_close).pack(side=tk.RIGHT, padx=4)

        self.txt = tk.Text(right, bg="#111", fg="#eee", insertbackground="#eee")
        self.txt.grid(row=1, column=0, sticky="nsew")

    def _log(self, msg):
        self.txt.insert(tk.END, f"[{datetime.now().strftime('%H:%M:%S')}] {msg}\n")
        self.txt.see(tk.END)

    def _on_close(self):
        """Fecha a janela e reexibe o pai (se existir)."""
        try:
            self.destroy()
        finally:
            if self.master:
                try:
                    self.master.deiconify()
                except Exception:
                    pass



    # --- dados / UI ---
    def _load_or_build(self):
        self._log("Carregando/Consolidando do Excel...")
        dfU, meta = _load_unificado_from_cache()
        if dfU is None or dfU.empty:
            self._log("Cache ausente/ruim. Recriando a partir do Excel...")
            dfU, meta = _build_unificado()
        if dfU is None or dfU.empty:
            raise RuntimeError("Não foi possível construir o dataset unificado.")
        self.dfU, self.meta = dfU, meta

    def _populate_concursos(self):
        # igual v6.3: somente concursos presentes em MinhasVisoes
        self.lb_concursos.delete(0, tk.END)
        df_mv = self.dfU[self.dfU["Fonte"]=="MinhasVisoes"].copy()
        df_sorted = (df_mv.drop_duplicates(subset=["Concurso"])
                        .sort_values(by=["Data"], key=lambda s: pd.to_datetime(s, errors="coerce"))
                        .fillna(""))
        self.concursos_ord=[]
        for _, r in df_sorted.iterrows():
            label = f"{r['Concurso']} | {r['Data'] or ''}".strip()
            self.lb_concursos.insert(tk.END, label)
            self.concursos_ord.append((str(r["Concurso"]), r["Data"]))
        # mapa rápido
        self.mapa_concurso_to_rows = {str(k):g.copy() for k,g in self.dfU.groupby("Concurso")}
        self._log("Lista de sorteios carregada a partir de MinhasVisoes.")

    def on_select_concurso(self, _evt=None):
        self.lb_numeros.delete(0, tk.END)
        sel = self.lb_concursos.curselection()
        if not sel or not self.concursos_ord: return
        conc = self.concursos_ord[sel[0]][0]
        dfC = self.mapa_concurso_to_rows.get(conc)
        if dfC is None or dfC.empty: return
        tipo_ord = {"Meu_Chute":0,"Meus_Numeros":1,"Chute_AI":2,"Numeros_Sorteados":3,"Consenso_Final":4}
        dfC = dfC.copy(); dfC["ord"]=dfC["Tipo"].map(lambda t: tipo_ord.get(t,9))
        dfC = dfC.sort_values(["ord","Entrada"]).reset_index(drop=True)
        for _, r in dfC.iterrows():
            nums = ", ".join(map(str, r["Dezenas"]))
            self.lb_numeros.insert(tk.END, f"[{r['Tipo']}] {nums}")

    # --- Botões ---
    # def on_analisar_carregar(self):
    #     try:
    #         if self.dfU is None:
    #             self._load_or_build()
    #             self._populate_concursos()
    #             self._log(f"Consolidado pronto. Linhas: {len(self.dfU)}; fontes: {sorted(set(self.dfU['Fonte']))}")
    #             self._log("Selecione um concurso e clique novamente para analisar seus números.")
    #             return
    #         # 2º clique: analisar apenas seus números do concurso selecionado
    #         sel_conc = self.lb_concursos.curselection()
    #         if not sel_conc:
    #             self._log("Selecione um concurso na lista superior.")
    #             return
    #         concurso = self.concursos_ord[sel_conc[0]][0]
    #         padroes, path = analise_padroes.detectar_padroes(self.dfU, concurso=concurso, outdir=PADROES_DIR)
    #         if padroes is None:
    #             self._log("Nenhum dado dos 'meus números' para este concurso.")
    #             return
    #         self._log(f"Padrões detectados para concurso {concurso}: freq_top20={padroes['frequencias_top20'][:5]} pares_top5={padroes['pares_top20'][:5]}")
    #         if "direcionado" in padroes:
    #             self._log(f"Direcionado ao sorteio: {padroes['direcionado']}")
    #         self._log(f"Padrões salvos em: {path}")
    #     except Exception as e:
    #         messagebox.showerror("Erro", str(e))
    #         self._log(f"ERRO ao analisar: {e}")

    def on_analisar_carregar(self):
        try:
            if self.dfU is None:
                self._load_or_build()
                self._populate_concursos()
                self._log(f"Consolidado pronto. Linhas: {len(self.dfU)}; fontes: {sorted(set(self.dfU['Fonte']))}")
                self._log("Selecione um concurso e clique novamente para analisar seus números.")
                return

            # 2º clique: analisar apenas seus números do concurso selecionado
            sel_conc = self.lb_concursos.curselection()
            if not sel_conc:
                self._log("Selecione um concurso na lista superior.")
                return

            concurso = self.concursos_ord[sel_conc[0]][0]
            padroes, path = analise_padroes.detectar_padroes(self.dfU, concurso=concurso, outdir=PADROES_DIR)
            if padroes is None:
                self._log("Nenhum dado dos 'meus números' para este concurso.")
                return

            # Log detalhado de todas as métricas
            self._log(f"Padrões detectados para concurso {concurso}:")
            for k, v in padroes.items():
                if k in ("concurso", "qtde_registros"):  # meta simples
                    continue
                # Limita o tamanho do texto no log (200 chars) para não travar interface
                val = str(v)
                if len(val) > 200:
                    val = val[:200] + " ..."
                self._log(f" - {k}: {val}")

            self._log(f"Padrões salvos em: {path}")

        except Exception as e:
            messagebox.showerror("Erro", str(e))
            self._log(f"ERRO ao analisar: {e}")



    def _ultimo_padrao(self):
        if not os.path.isdir(PADROES_DIR): return None
        files = [f for f in os.listdir(PADROES_DIR) if f.endswith(".json")]
        if not files: return None
        files.sort(reverse=True)
        return os.path.join(PADROES_DIR, files[0])

    def on_gerar_chute(self):
        try:
            if self.dfU is None:
                self._log("Carregue os dados antes.")
                return
            sel_conc = self.lb_concursos.curselection()
            concurso = self.concursos_ord[sel_conc[0]][0] if sel_conc else None
            pad_path = self._ultimo_padrao()
            seqs = gerar_chute_AI.gerar_sequencias(self.dfU, padroes_json_path=pad_path, n=5)
            gerar_chute_AI.salvar_na_aba_AnaliseAI(XLSX_PATH, concurso, seqs)
            self._log(f"Geradas {len(seqs)} sequências e salvas na aba AnaliseAI.")
            for nome, s in seqs:
                self._log(f"{nome}: {s}")
        except Exception as e:
            messagebox.showerror("Erro", str(e))
            self._log(f"ERRO ao gerar chutes: {e}")

    def on_relatorio(self):
        try:
            if self.dfU is None:
                self._log("Carregue os dados antes.")
                return
            path = analise_AI.gerar_relatorio(self.dfU, outdir=os.path.join(DATA_DIR, "relatorios"))
            self._log(f"Relatório gerado: {path}")
        except Exception as e:
            messagebox.showerror("Erro", str(e))
            self._log(f"ERRO ao gerar relatório: {e}")

# if __name__ == "__main__":
#     App().mainloop()

# 2. Rodando isolado (python analise_modular.py):
if __name__ == "__main__":
    root = tk.Tk()
    App(master=root)
    root.mainloop()
