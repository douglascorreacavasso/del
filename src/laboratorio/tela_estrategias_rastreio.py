
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import pandas as pd
import os
import logging
import uuid
from datetime import datetime
import re
import random  # usado no pré-teste

# ---------------------------------------------------------------------
# Configuração de logging
# ---------------------------------------------------------------------
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")

# ---------------------------------------------------------------------
# Constantes e paths
# ---------------------------------------------------------------------
DADOS_DIR = "dados_processados"
os.makedirs(DADOS_DIR, exist_ok=True)
ARQUIVO_DADOS_ESTRATEGIAS = os.path.join(DADOS_DIR, "estrategias_rastreio.xlsx")  # nome simples e sem acentos

# ---------------------------------------------------------------------
# Conjuntos pré-definidos e operações permitidas
# ---------------------------------------------------------------------
PREDEFINED_SETS = {
    "FIBONACCI_SET": {1, 2, 3, 5, 8, 13, 21, 34, 55},
    "PRIMOS_SET": {2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59},
    "MOLDURA_MATRIX": {1,2,3,4,5,6,7,8,9,10,11,20,21,30,31,40,41,50,51,52,53,54,55,56,57,58,59,60},
    "L_SHAPE_MATRIX": {1,2,3,4,5,6,11,21,31,41,51,52,53,54,55,56,57,58,59,60},
}

# ---------------------------------------------------------------------
# Funções auxiliares SEGURAS (não fazem I/O)
# ---------------------------------------------------------------------
def _is_prime(n: int) -> bool:
    if n < 2:
        return False
    i = 2
    while i * i <= n:
        if n % i == 0:
            return False
        i += 1
    return True

def _is_fibonacci(n: int) -> bool:
    return n in PREDEFINED_SETS["FIBONACCI_SET"]

def _is_moldura(n: int) -> bool:
    return n in PREDEFINED_SETS["MOLDURA_MATRIX"]

def _is_l_shape(n: int) -> bool:
    return n in PREDEFINED_SETS["L_SHAPE_MATRIX"]

def _contains_any(current_numbers, target):
    """
    target pode ser: nome do conjunto (str), o próprio set, ou uma lista de números.
    """
    if isinstance(target, str):
        target_set = PREDEFINED_SETS.get(target, set())
        return any(num in target_set for num in current_numbers)
    if isinstance(target, set):
        return any(num in target for num in current_numbers)
    if isinstance(target, (list, tuple)):
        target_set = set(target)
        return any(num in target_set for num in current_numbers)
    return False

def _count_in_set(current_numbers, target):
    if isinstance(target, str):
        target_set = PREDEFINED_SETS.get(target, set())
    elif isinstance(target, set):
        target_set = target
    else:
        target_set = set(target) if isinstance(target, (list, tuple)) else set()
    return sum(1 for num in current_numbers if num in target_set)

def _sum_numbers(current_numbers):
    return sum(current_numbers)

def _average_numbers(current_numbers):
    return sum(current_numbers) / len(current_numbers) if current_numbers else 0.0

def _has_pair(current_numbers):
    s = sorted(current_numbers)
    return any(b - a == 1 for a, b in zip(s, s[1:]))

def _has_sequence(current_numbers, length):
    s = sorted(current_numbers)
    run = 1
    for a, b in zip(s, s[1:]):
        if b - a == 1:
            run += 1
            if run >= length:
                return True
        else:
            run = 1
    return False

def _get_previous_contest_numbers(historical_df, contest_id, offset):
    if historical_df is None or historical_df.empty:
        return []
    idx = historical_df[historical_df["concurso"] == contest_id].index
    if idx.empty:
        return []
    prev = idx[0] - offset
    if prev < 0:
        return []
    return list(historical_df.loc[prev, "numbers"])

# ---------------------------------------------------------------------
# Parser (MVP seguro por substituição + eval com ambiente fechado)
# ---------------------------------------------------------------------
class StrategyLogicParser:
    """
    MVP de parser seguro para a mini-linguagem.
    Suporta:
        - Funções: CONTAINS_ANY(X), COUNT_IN_SET(X), SUM_NUMBERS(), AVERAGE_NUMBERS(),
                   HAS_PAIR(), HAS_SEQUENCE(N), GET_PREVIOUS_CONTEST_NUMBERS(K)
        - Operadores: AND, OR, NOT
        - Comparadores: >, <, ==, >=, <=, !=
        - Parênteses
    Onde X pode ser nome de conjunto (ex: FIBONACCI_SET) ou
    o resultado de GET_PREVIOUS_CONTEST_NUMBERS(K).
    """
    FUNC_PATTERNS = [
        (r"SUM_NUMBERS\(\)", "_sum_numbers(current_numbers)"),
        (r"AVERAGE_NUMBERS\(\)", "_average_numbers(current_numbers)"),
        (r"HAS_PAIR\(\)", "_has_pair(current_numbers)"),
        (r"HAS_SEQUENCE\((\d+)\)", r"_has_sequence(current_numbers, )"),
        (r"GET_PREVIOUS_CONTEST_NUMBERS\((\d+)\)", r"_get_previous_contest_numbers(historical_data, contest_id, )"),
        # As duas abaixo aceitam qualquer expressão dentro dos parênteses (nome do set, lista, chamada GET...)
        (r"CONTAINS_ANY\(([^()]+)\)", r"_contains_any(current_numbers, )"),
        (r"COUNT_IN_SET\(([^()]+)\)", r"_count_in_set(current_numbers, )"),
    ]

    def __init__(self, historical_data=None):
        self.historical_data = historical_data

    def parse_and_execute(self, logic_string: str, current_numbers, contest_id=None):
        if not isinstance(logic_string, str):
            raise ValueError("logic_string inválida.")

        s = logic_string.strip()

        # 1) normalizar operadores lógicos
        s = re.sub(r"\bAND\b", " and ", s, flags=re.IGNORECASE)
        s = re.sub(r"\bOR\b", " or ", s, flags=re.IGNORECASE)
        s = re.sub(r"\bNOT\b", " not ", s, flags=re.IGNORECASE)

        # 2) transformar nomes de conjuntos em strings literais:
        #    ... FIBONACCI_SET ...  ->  "FIBONACCI_SET"
        #    (mas apenas quando aparecem como identificadores, não dentro de strings)
        for set_name in PREDEFINED_SETS.keys():
            s = re.sub(rf"\b{re.escape(set_name)}\b", f"'{set_name}'", s)

        # 3) substituir chamadas de função da mini-linguagem pelas funções seguras
        for pat, repl in self.FUNC_PATTERNS:
            s = re.sub(pat, repl, s)

        # 4) validar que só restaram caracteres seguros
        if not re.fullmatch(r"[\s\w\(\)\[\]\.',<>!=+\-/*%:&|^]+", s):
            raise ValueError("Expressão contém caracteres não permitidos.")

        # 5) preparar ambiente SUPER restrito para eval
        safe_globals = {"__builtins__": {}}
        safe_locals = {
            "current_numbers": list(current_numbers),
            "contest_id": contest_id,
            "historical_data": self.historical_data,
            # funções seguras disponíveis
            "_contains_any": _contains_any,
            "_count_in_set": _count_in_set,
            "_sum_numbers": _sum_numbers,
            "_average_numbers": _average_numbers,
            "_has_pair": _has_pair,
            "_has_sequence": _has_sequence,
            "_get_previous_contest_numbers": _get_previous_contest_numbers,
        }

        # 6) avaliar expressão transformada
        try:
            result = eval(s, safe_globals, safe_locals)
        except Exception as e:
            logging.error("Erro ao avaliar lógica: %s", e)
            raise ValueError(f"Erro na lógica: {e}")

        return result

# ---------------------------------------------------------------------
# Janela Toplevel: EstrategiasRastreioApp
# ---------------------------------------------------------------------
class EstrategiasRastreioApp(tk.Toplevel):
    def __init__(self, master=None, historical_data=None):
        super().__init__(master)
        self.title("Estratégias Rastreio")
        self.geometry("900x640")
        self.master = master

        # dados e parser
        self.strategies = {}
        self.selected_strategy_id = None
        self.historical_data = historical_data if historical_data is not None else self._load_mock_historical_data()
        self.parser = StrategyLogicParser(self.historical_data)

        # UI
        self._setup_ui()
        self._load_strategies_from_excel()
        self._populate_strategy_list()

    # ----------------- dados -----------------
    def _load_mock_historical_data(self):
        data = {
            "concurso": list(range(1, 16)),
            "numbers": [sorted(random.sample(range(1, 61), 6)) for _ in range(15)],
        }
        return pd.DataFrame(data)

    def _load_strategies_from_excel(self):
        if not os.path.exists(ARQUIVO_DADOS_ESTRATEGIAS):
            df = pd.DataFrame(columns=[
                "ID_Estrategia", "Nome_Estrategia", "Descricao_Estrategia",
                "Logica_Calculo", "Ativa", "Taxa_Deteccao", "Confianca",
                "Data_Criacao", "Data_Ultima_Edicao"
            ])
            df.to_excel(ARQUIVO_DADOS_ESTRATEGIAS, index=False)
            logging.info("Arquivo de estratégias criado: %s", ARQUIVO_DADOS_ESTRATEGIAS)
        try:
            df = pd.read_excel(ARQUIVO_DADOS_ESTRATEGIAS)
            self.strategies.clear()
            for _, row in df.iterrows():
                self.strategies[row["ID_Estrategia"]] = row.to_dict()
            logging.info("Estratégias carregadas: %d", len(self.strategies))
        except Exception as e:
            logging.error("Falha ao carregar o Excel: %s", e)
            messagebox.showerror("Erro", f"Não foi possível carregar {ARQUIVO_DADOS_ESTRATEGIAS}: {e}")

    def _save_strategies_to_excel(self):
        try:
            df = pd.DataFrame.from_dict(self.strategies, orient="index")
            df.to_excel(ARQUIVO_DADOS_ESTRATEGIAS, index=False)
            logging.info("Estratégias salvas (%d).", len(df))
        except Exception as e:
            logging.error("Falha ao salvar o Excel: %s", e)
            messagebox.showerror("Erro", f"Não foi possível salvar {ARQUIVO_DADOS_ESTRATEGIAS}: {e}")

    # ----------------- UI -----------------
    def _setup_ui(self):
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=2)

        # Topo
        top = ttk.Frame(self); top.grid(row=0, column=0, columnspan=2, sticky="ew", padx=10, pady=8)
        top.grid_columnconfigure(0, weight=1)
        ttk.Label(top, text="Estratégias Rastreio", font=("Inter", 16, "bold")).grid(row=0, column=0, sticky="w")
        ttk.Button(top, text="Voltar", command=self.destroy).grid(row=0, column=1, sticky="e")

        # Esquerda: lista + ações
        left = ttk.LabelFrame(self, text="Listas Estratégias"); left.grid(row=1, column=0, sticky="nsew", padx=10, pady=10)
        left.grid_rowconfigure(0, weight=1)
        left.grid_columnconfigure(0, weight=1)

        self.strategy_listbox = tk.Listbox(left, height=16, selectmode=tk.SINGLE, font=("Inter", 10))
        self.strategy_listbox.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
        self.strategy_listbox.bind("<<ListboxSelect>>", self._on_strategy_select)

        sb = ttk.Scrollbar(left, orient="vertical", command=self.strategy_listbox.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.strategy_listbox.config(yscrollcommand=sb.set)

        btns = ttk.Frame(left); btns.grid(row=1, column=0, columnspan=2, sticky="ew", pady=6)
        btns.grid_columnconfigure((0,1,2), weight=1)
        ttk.Button(btns, text="Adicionar Nova", command=self._add_new_strategy).grid(row=0, column=0, padx=3)
        self.edit_button = ttk.Button(btns, text="Editar Selecionada", command=self._edit_selected_strategy, state=tk.DISABLED)
        self.edit_button.grid(row=0, column=1, padx=3)
        self.delete_button = ttk.Button(btns, text="Excluir Selecionada", command=self._delete_selected_strategy, state=tk.DISABLED)
        self.delete_button.grid(row=0, column=2, padx=3)

        # Direita: detalhes + métricas
        right = ttk.LabelFrame(self, text="Detalhes e Edição da Estratégia"); right.grid(row=1, column=1, sticky="nsew", padx=10, pady=10)
        right.grid_columnconfigure(1, weight=1)
        right.grid_rowconfigure(3, weight=1)
        right.grid_rowconfigure(4, weight=2)

        r = 0
        ttk.Label(right, text="Nome:").grid(row=r, column=0, sticky="w", padx=6, pady=2)
        self.name_entry = ttk.Entry(right, font=("Inter", 10))
        self.name_entry.grid(row=r, column=1, sticky="ew", padx=6, pady=2); r += 1

        ttk.Label(right, text="Descrição:").grid(row=r, column=0, sticky="nw", padx=6, pady=2)
        self.description_text = scrolledtext.ScrolledText(right, height=4, font=("Inter", 10))
        self.description_text.grid(row=r, column=1, sticky="nsew", padx=6, pady=2); r += 1

        ttk.Label(right, text="Lógica de Cálculo:").grid(row=r, column=0, sticky="nw", padx=6, pady=2)
        self.logic_text = scrolledtext.ScrolledText(right, height=8, font=("Inter", 10))
        self.logic_text.grid(row=r, column=1, sticky="nsew", padx=6, pady=2); r += 1

        actions = ttk.Frame(right); actions.grid(row=r, column=0, columnspan=2, sticky="ew", pady=6)
        actions.grid_columnconfigure((0,1), weight=1)
        self.test_logic_button = ttk.Button(actions, text="Testar Cálculo", command=self._test_strategy_logic, state=tk.DISABLED)
        self.test_logic_button.grid(row=0, column=0, padx=4)
        self.save_strategy_button = ttk.Button(actions, text="Salvar Estratégia", command=self._save_current_strategy, state=tk.DISABLED)
        self.save_strategy_button.grid(row=0, column=1, padx=4); r += 1

        metrics = ttk.LabelFrame(self, text="Métricas da Estratégia"); metrics.grid(row=2, column=1, sticky="ew", padx=10, pady=(0,10))
        ttk.Label(metrics, text="Taxa de Detecção:").grid(row=0, column=0, sticky="w", padx=6, pady=2)
        self.detection_rate_entry = ttk.Entry(metrics, state="readonly", font=("Inter", 10)); self.detection_rate_entry.grid(row=0, column=1, sticky="ew", padx=6, pady=2)
        ttk.Label(metrics, text="Confiança:").grid(row=1, column=0, sticky="w", padx=6, pady=2)
        self.confidence_entry = ttk.Entry(metrics, state="readonly", font=("Inter", 10)); self.confidence_entry.grid(row=1, column=1, sticky="ew", padx=6, pady=2)

        self._set_edit_fields_state(tk.DISABLED)

    # ----------------- UI helpers -----------------
    def _set_entry_text(self, entry, text):
        entry.config(state="normal"); entry.delete(0, tk.END); entry.insert(0, text); entry.config(state="readonly")

    def _clear_edit_fields(self):
        self.name_entry.delete(0, tk.END)
        self.description_text.config(state="normal"); self.description_text.delete(1.0, tk.END); self.description_text.config(state="disabled")
        self.logic_text.config(state="normal"); self.logic_text.delete(1.0, tk.END); self.logic_text.config(state="disabled")
        self._set_entry_text(self.detection_rate_entry, "")
        self._set_entry_text(self.confidence_entry, "")

    def _set_edit_fields_state(self, state):
        self.name_entry.config(state=state)
        self.description_text.config(state=state)
        self.logic_text.config(state=state)

    # ----------------- listagem -----------------
    def _populate_strategy_list(self):
        self.strategy_listbox.delete(0, tk.END)
        # mapeia índices -> ids
        self._listbox_ids = []
        for s_id, s_data in self.strategies.items():
            self.strategy_listbox.insert(tk.END, s_data.get("Nome_Estrategia", "(sem nome)"))
            self._listbox_ids.append(s_id)

    def _on_strategy_select(self, _event=None):
        sel = self.strategy_listbox.curselection()
        if not sel:
            self.selected_strategy_id = None
            self._clear_edit_fields()
            self._set_edit_fields_state(tk.DISABLED)
            self.edit_button.config(state=tk.DISABLED)
            self.delete_button.config(state=tk.DISABLED)
            self.test_logic_button.config(state=tk.DISABLED)
            self.save_strategy_button.config(state=tk.DISABLED)
            return

        idx = sel[0]
        if idx < 0 or idx >= len(self._listbox_ids):
            return

        self.selected_strategy_id = self._listbox_ids[idx]
        strategy = self.strategies.get(self.selected_strategy_id, {})
        # preencher campos
        self.name_entry.config(state="normal"); self.name_entry.delete(0, tk.END); self.name_entry.insert(0, strategy.get("Nome_Estrategia","")); self.name_entry.config(state="disabled")
        self.description_text.config(state="normal"); self.description_text.delete(1.0, tk.END); self.description_text.insert(1.0, strategy.get("Descricao_Estrategia","")); self.description_text.config(state="disabled")
        self.logic_text.config(state="normal"); self.logic_text.delete(1.0, tk.END); self.logic_text.insert(1.0, strategy.get("Logica_Calculo","")); self.logic_text.config(state="disabled")
        self._set_entry_text(self.detection_rate_entry, f"{strategy.get('Taxa_Deteccao', 0.0):.2f}%")
        self._set_entry_text(self.confidence_entry, f"{strategy.get('Confianca', 0.0):.2f}%")

        self.edit_button.config(state=tk.NORMAL)
        self.delete_button.config(state=tk.NORMAL)
        self.test_logic_button.config(state=tk.DISABLED)
        self.save_strategy_button.config(state=tk.DISABLED)

    # ----------------- ações -----------------
    def _add_new_strategy(self):
        self.selected_strategy_id = None
        self._set_edit_fields_state(tk.NORMAL)
        self._set_entry_text(self.detection_rate_entry, "")
        self._set_entry_text(self.confidence_entry, "")
        self.name_entry.delete(0, tk.END)
        self.description_text.delete(1.0, tk.END)
        self.logic_text.delete(1.0, tk.END)
        self.name_entry.focus_set()
        self.edit_button.config(state=tk.DISABLED)
        self.delete_button.config(state=tk.DISABLED)
        self.test_logic_button.config(state=tk.NORMAL)
        self.save_strategy_button.config(state=tk.NORMAL)

    def _edit_selected_strategy(self):
        if not self.selected_strategy_id:
            messagebox.showwarning("Nenhuma Seleção", "Selecione uma estratégia para editar.")
            return
        self._set_edit_fields_state(tk.NORMAL)
        self.test_logic_button.config(state=tk.NORMAL)
        self.save_strategy_button.config(state=tk.NORMAL)
        self.name_entry.focus_set()

    def _delete_selected_strategy(self):
        if not self.selected_strategy_id:
            messagebox.showwarning("Nenhuma Seleção", "Selecione uma estratégia para excluir.")
            return
        nome = self.strategies[self.selected_strategy_id].get("Nome_Estrategia", "(sem nome)")
        if messagebox.askyesno("Confirmar Exclusão", f"Excluir a estratégia '{nome}'?"):
            del self.strategies[self.selected_strategy_id]
            self._save_strategies_to_excel()
            self._populate_strategy_list()
            self._clear_edit_fields()
            self._set_edit_fields_state(tk.DISABLED)
            self.selected_strategy_id = None
            self.edit_button.config(state=tk.DISABLED)
            self.delete_button.config(state=tk.DISABLED)
            self.test_logic_button.config(state=tk.DISABLED)
            self.save_strategy_button.config(state=tk.DISABLED)
            messagebox.showinfo("Sucesso", f"Estratégia '{nome}' excluída.")

    def _test_strategy_logic(self):
        logic_string = self.logic_text.get(1.0, tk.END).strip()
        if not logic_string:
            messagebox.showwarning("Lógica Vazia", "Preencha a Lógica de Cálculo.")
            return
        mock_current_numbers = sorted(random.sample(range(1, 61), 6))
        mock_contest_id = self.historical_data["concurso"].iloc[-1] if not self.historical_data.empty else 1
        try:
            result = self.parser.parse_and_execute(logic_string, mock_current_numbers, contest_id=mock_contest_id)
            messagebox.showinfo("Teste OK", f"Dados: {mock_current_numbers}\nResultado: {result}")
        except Exception as e:
            messagebox.showerror("Erro", f"Erro no teste da lógica:\n{e}")

    def _save_current_strategy(self):
        name = self.name_entry.get().strip()
        description = self.description_text.get(1.0, tk.END).strip()
        logic = self.logic_text.get(1.0, tk.END).strip()

        if not name or not logic:
            messagebox.showwarning("Campos Obrigatórios", "Preencha 'Nome' e 'Lógica de Cálculo'.")
            return

        # nome duplicado
        for s_id, s_data in self.strategies.items():
            if s_data.get("Nome_Estrategia","").strip().lower() == name.lower() and s_id != self.selected_strategy_id:
                messagebox.showwarning("Nome Duplicado", f"Já existe uma estratégia chamada '{name}'.")
                return

        # pré-teste obrigatório
        try:
            mock_current_numbers = sorted(random.sample(range(1, 61), 6))
            mock_contest_id = self.historical_data["concurso"].iloc[-1] if not self.historical_data.empty else 1
            self.parser.parse_and_execute(logic, mock_current_numbers, contest_id=mock_contest_id)
        except Exception as e:
            messagebox.showerror("Erro de Lógica", f"A lógica contém erros e não pode ser salva:\n{e}")
            return

        now = datetime.now()
        if self.selected_strategy_id is None:
            # nova
            s_id = str(uuid.uuid4())
            self.strategies[s_id] = {
                "ID_Estrategia": s_id,
                "Nome_Estrategia": name,
                "Descricao_Estrategia": description,
                "Logica_Calculo": logic,
                "Ativa": False,
                "Taxa_Deteccao": 0.0,
                "Confianca": 0.0,
                "Data_Criacao": now,
                "Data_Ultima_Edicao": now,
            }
            self.selected_strategy_id = s_id
            messagebox.showinfo("Sucesso", f"Estratégia '{name}' criada.")
        else:
            # edição
            s_id = self.selected_strategy_id
            self.strategies[s_id].update({
                "Nome_Estrategia": name,
                "Descricao_Estrategia": description,
                "Logica_Calculo": logic,
                "Data_Ultima_Edicao": now,
            })
            messagebox.showinfo("Sucesso", f"Estratégia '{name}' atualizada.")

        self._save_strategies_to_excel()
        self._populate_strategy_list()
        # re-selecionar
        try:
            idx = self._listbox_ids.index(self.selected_strategy_id)
            self.strategy_listbox.selection_clear(0, tk.END)
            self.strategy_listbox.selection_set(idx)
            self.strategy_listbox.event_generate("<<ListboxSelect>>")
        except Exception:
            pass

        self._set_edit_fields_state(tk.DISABLED)
        self.test_logic_button.config(state=tk.DISABLED)
        self.save_strategy_button.config(state=tk.DISABLED)
        self.edit_button.config(state=tk.NORMAL)
        self.delete_button.config(state=tk.NORMAL)

        # notificar janela pai, se houver
        if self.master and hasattr(self.master, "refresh_strategies_list"):
            try:
                self.master.refresh_strategies_list()
            except Exception as e:
                logging.warning("Falha ao notificar janela pai: %s", e)

# -------------- execução isolada para teste manual --------------
if __name__ == "__main__":
    root = tk.Tk(); root.withdraw()
    app = EstrategiasRastreioApp(root)
    app.mainloop()
