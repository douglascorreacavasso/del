"""
aprendiz_de_regras_nivel1_v5_1_reflexivo.py
Versão 5.1 — Reflexivo Autoajustável com Recuperação e Treino Incremental
Atualizações:
- Detecção automática do último concurso
- Retomada de sessões incompletas (checkpoint em chunks)
- Se modelo já atingiu 100%: aplica regras sobre novas linhas sem re-treinar (valida); se precisão cair, re-treina com toda a base
- Parada imediata ao atingir 100% e flag persistente status_final = "precisao_maxima"
- Mantém todas as funcionalidades pré-existentes (mutação, introspecção, cross-balance, etc.)
"""
from __future__ import annotations
import os
import json
import copy
import unicodedata
import random
from collections import defaultdict
from typing import Dict, Any, Tuple, List, Set
import pandas as pd
import numpy as np
from tqdm import tqdm
from joblib import Parallel, delayed
import multiprocessing
try:
    from numba import njit
except Exception:
    def njit(*a, **k):  # fallback: sem numba, roda em Python puro (mais lento)
        def deco(f): return f
        return deco if (a and callable(a[0])) is False else a[0]
import copy
import datetime

# Prefer 'spawn' on some platforms
try:
    multiprocessing.set_start_method("spawn", force=True)
except RuntimeError:
    pass

# optional GPU stub
try:
    import cupy as cp  # type: ignore
    GPU_AVAILABLE = True
    xp = cp
except Exception:
    GPU_AVAILABLE = False
    xp = np

# -----------------------------
# CONFIG
# -----------------------------
PASTA = "Dados_mega_formulas"
ARQ_REGRAS_IN = os.path.join(PASTA, "regras_nivel1_enriquecido_v2.json")
ARQ_BASE = os.path.join(PASTA, "TESTES_AGRUPAMENTO.xlsx")
ARQ_LEARN = os.path.join(PASTA, "regras_nivel1_v5_reflexivo.json")
ARQ_REPORT = os.path.join(PASTA, "regras_nivel1_v5_report.csv")

TARGET_COLS = [f"A1_RH{i}" for i in range(6)]
EPOCHS = 5
LEARNING_RATE = 0.10
#N_JOBS = max(1, os.cpu_count() - 1)
#N_JOBS = os.cpu_count()  # usa 100% dos núcleos disponíveis
N_JOBS = max(1, int(os.cpu_count() * 0.9))  # usa cerca de 90% dos núcleos para evitar travamentos

CHUNK_SIZE = 200  # número de linhas por chunk para checkpoint (ajustável)
# NOTE: se quiser menor latência de salvamento, reduza CHUNK_SIZE.

EP_OCAS = 50
LEARNING_RATE = 0.25
CICLOS_REFLEXIVOS = True

# -----------------------------
# VALORES FIXOS (53 possíveis por coluna)
# -----------------------------
VALORES_FIXOS = [
    -26.0, -25.5, -25.0, -24.5, -24.0, -23.5, -23.0, -22.5, -22.0, -21.5, -21.0,
    -20.5, -20.0, -19.5, -19.0, -18.5, -18.0, -17.5, -17.0, -16.5, -16.0, -15.5,
    -15.0, -14.5, -14.0, -13.5, -13.0, -12.5, -12.0, -11.5, -11.0, -10.5, -10.0,
    -9.5, -9.0, -8.5, -8.0, -7.5, -7.0, -6.5, -6.0, -5.5, -5.0, -4.5, -4.0, -3.5,
    -3.0, -2.5, -2.0, -1.5, -1.0, -0.5, 0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5,
    4.0, 4.5, 5.0, 5.5, 6.0, 6.5, 7.0, 7.5, 8.0, 8.5, 9.0, 9.5, 10.0, 10.5, 11.0,
    11.5, 12.0, 12.5, 13.0, 13.5, 14.0, 14.5, 15.0, 15.5, 16.0, 16.5, 17.0, 17.5,
    18.0, 18.5, 19.0, 19.5, 20.0, 20.5, 21.0, 21.5, 22.0, 22.5, 23.0, 23.5, 24.0,
    24.5, 25.0, 25.5, 26.0
]

# Thresholds & heuristics
LOCK_ERR_THRESHOLD = 0.0
# FREEZE_COLUMN_ERR = 0.5
FREEZE_COLUMN_ERR = 2.0
ADJUST_MIN_OBS = 1
# STAGNATION_MIN_EQUAL_RATIO = 1.0
STAGNATION_MIN_EQUAL_RATIO = 0.95
EPS_ERRO_REAL = 0.001  # only apply adjustments if average suggested adjustment magnitude > this

# -----------------------------
# UTILS
# -----------------------------
def safe_load_json(path: str) -> dict:
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def safe_save_json(obj: dict, path: str) -> None:
    d = copy.deepcopy(obj)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)

def norm_text(s) -> str:
    if pd.isna(s):
        return ""
    s = str(s).strip()
    s = unicodedata.normalize("NFKD", s).encode("ASCII", "ignore").decode("utf-8")
    return s.lower()

def parse_float_safe(v):
    try:
        if v is None:
            return None
        return float(str(v).replace(",", "."))
    except Exception:
        return None

@njit(fastmath=True)
def fast_abs_diff(a: float, b: float) -> float:
    """Diferença absoluta acelerada com Numba."""
    # Numba-safe simple absolute diff
    return a - b if a >= b else b - a

def arredonda_para_valor_fixo(v: float) -> float:
    """Ajusta o valor previsto para o mais próximo dentro da lista de valores fixos."""
    if v is None:
        return None
    return min(VALORES_FIXOS, key=lambda x: abs(x - v))

def find_concurso_col(df: pd.DataFrame) -> str:
    for c in df.columns:
        if "concurso" in c.lower():
            return c
    raise ValueError("Coluna 'Concurso' não encontrada.")

def detectar_ultimo_concurso(df: pd.DataFrame) -> int:
    concurso_col = find_concurso_col(df)
    mx = df[concurso_col].max()
    try:
        return int(mx)
    except Exception:
        return int(float(mx))

def print_resumo_alvo(preds: Dict[str, Any], target_cols: List[str]):
    """Imprime o resumo do concurso alvo, garantindo que todas as colunas estejam presentes."""
    # Garante que todas as colunas alvo estão presentes, mesmo que não previstas
    for col in target_cols:
        preds.setdefault(col, {"pred": None, "real": None, "dif": None})
        
    print("\n" + "="*5 + " 🎯 RESULTADOS DO CONCURSO ALVO " + "="*5)
    for col in target_cols:
        p = preds[col].get("pred", "N/A")
        r = preds[col].get("real", "N/A")
        d = preds[col].get("dif", "N/A")
        
        # Formatação condicional para realçar acertos/erros
        dif_str = f"| Dif={d}" if d is not None else ""
        print(f"**{col}**: Pred={p} | Real={r} {dif_str}")

# Nota: As constantes TARGET_COLS (A1_RH1 a A1_RH6) devem estar disponíveis globalmente.

# -----------------------------
# LEARNER
# -----------------------------
class ReflexiveLearnerV5_1:
    def __init__(self, path: str):
        self.path = path
        self.state: Dict[str, Any] = safe_load_json(path) if os.path.exists(path) else {}
        # --- v6 extensões cognitivas ---
        # Memória semântica entre colunas
        self.cross_memory = defaultdict(lambda: defaultdict(float))
        # Memória hierárquica de contexto
        self.state.setdefault("_context_memory", {})

        # meta
        self.meta: Dict[str, Any] = self.state.setdefault("_meta", {
            "mudancas_estrategia": [],
            "ultima_forma": "normal",
            "epocas": 0,
            "historico_epocas": {},
            "historico_validacoes": {},
            # flags extras
            "status_final": None,  # "precisao_maxima" quando 100%
            "ultimo_concurso_treinado": None
        })
        self.adjustments: Dict[str, Dict[str, float]] = self.state.setdefault("_adjustments", {})
        self.col_freeze: Dict[str, bool] = self.state.setdefault("_col_freeze", {})
        # ensure cross offsets structure
        self.state.setdefault("_cross_offsets", {})
        # checkpoint index para retomada
        self.state.setdefault("_last_processed_idx", None)

    # helpers
    def _ensure_entry(self, col: str, val_pred_str: str) -> Dict[str, Any]:
        colmap = self.state.setdefault(col, {})
        ent = colmap.setdefault(val_pred_str, {
            "counts": 0,
            "matches": 0,
            "erro_medio": 0.0,
            "score_medio": 0.0,
            "subdados": {}
        })
        return ent

    def is_locked(self, col: str, val_pred: Any) -> bool:
        val_str = str(val_pred)
        ent = self.state.get(col, {}).get(val_str)
        if not ent or not isinstance(ent, dict):
            return False
        try:
            return (int(ent.get("matches", 0)) > 0) and float(ent.get("erro_medio", 0.0)) == float(LOCK_ERR_THRESHOLD)
        except Exception:
            return False

    def record(self, col: str, val_pred: Any, val_real: Any, score: float) -> None:
        val_str = str(val_pred)
        ent = self._ensure_entry(col, val_str)
        # ✅ 2️⃣ AJUSTE DE “counts” E “locked behaviour”
        # Se a regra estiver bloqueada (locked), registra o trace separado, mas evita incrementar 'counts'.
        if (ent.get("matches", 0) > 0) and float(ent.get("erro_medio", 0.0)) == float(LOCK_ERR_THRESHOLD):
            ent.setdefault("locked_traces", 0)
            ent["locked_traces"] += 1
            ent.setdefault("subdados", {})[str(ent.get("locked_traces"))] = {"info": "locked_no_change","score": float(score)}
            # Evita o incremento de counts abaixo e toda a atualização normal
            return

        ent["counts"] = ent.get("counts", 0) + 1
        cnt = ent["counts"]
        prev_cnt = cnt - 1

        val_pred_num = parse_float_safe(val_pred)
        val_real_num = parse_float_safe(val_real)

        if val_real_num is not None and val_pred_num is not None:
            erro = fast_abs_diff(val_pred_num, val_real_num)
            prev_err = float(ent.get("erro_medio", 0.0))
            prev_score = float(ent.get("score_medio", 0.0))
            ent["erro_medio"] = ((prev_err * prev_cnt) + erro) / cnt if cnt > 0 else erro
            ent["score_medio"] = ((prev_score * prev_cnt) + float(score)) / cnt if cnt > 0 else float(score)
            if val_pred_num == val_real_num:
                ent["matches"] = ent.get("matches", 0) + 1
        else:
            prev_score = float(ent.get("score_medio", 0.0))
            ent["score_medio"] = ((prev_score * prev_cnt) + float(score)) / cnt if cnt > 0 else float(score)

        sub = ent.setdefault("subdados", {}).setdefault(str(cnt), {})
        sub["score"] = float(score)
        sub["erro"] = None if (val_real_num is None or val_pred_num is None) else abs(val_pred_num - val_real_num)
        if val_real_num is not None and val_pred_num is not None:
            if val_pred_num < val_real_num:
                sub["tendencia"] = "positivo"
            elif val_pred_num > val_real_num:
                sub["tendencia"] = "negativo"
            else:
                sub["tendencia"] = "igual"
            sub["ajuste_sugerido"] = round((val_real_num - val_pred_num) * LEARNING_RATE, 6)
        else:
            sub["tendencia"] = None
            sub["ajuste_sugerido"] = None

        # ---- trimming para limitar subdados (mantém apenas MAX_SUB últimas entradas) ----
        MAX_SUB = 20
        try:
            subdados_map = ent.setdefault("subdados", {})
            if isinstance(subdados_map, dict) and len(subdados_map) > MAX_SUB:
                keys_sorted = sorted(subdados_map.keys(), key=lambda x: int(x))
                # remove antigas, mantém as MAX_SUB últimas
                for k in keys_sorted[:-MAX_SUB]:
                    subdados_map.pop(k, None)
            ent["subdados"] = subdados_map
        except Exception:
            pass
        # ----------------------------------------------------------------------------------


    def get_best_mask(self, col: str) -> Any:
        masks = self.state.get(col, {})
        if not masks or not isinstance(masks, dict):
            return None
        items = []
        for k, v in masks.items():
            if not isinstance(v, dict):
                continue
            err = float(v.get("erro_medio", 9999999.0))
            counts = int(v.get("counts", 0))
            matches = int(v.get("matches", 0))
            match_ratio = matches / counts if counts > 0 else 0.0
            locked = (matches > 0 and err == LOCK_ERR_THRESHOLD)
            items.append((k, locked, err, -match_ratio, -counts))
        items_sorted = sorted(items, key=lambda x: (not x[1], x[2], x[3], x[4]))
        return items_sorted[0][0] if items_sorted else None

    def propose_adjustments_from_state(self) -> Dict[str, Dict[str, float]]:
        proposals: Dict[str, Dict[str, float]] = {}
        skip_keys = {"_meta", "_adjustments", "_col_freeze", "_cross_offsets", "_context_memory"}
        for col, masks in self.state.items():
            if col in skip_keys:
                continue
            if not isinstance(masks, dict):
                continue
            for mask_str, ent in masks.items():
                if not isinstance(ent, dict):
                    continue
                try:
                    if (int(ent.get("matches", 0)) > 0) and float(ent.get("erro_medio", 0.0)) == LOCK_ERR_THRESHOLD:
                        continue
                except Exception:
                    continue
                subdados = ent.get("subdados", {})
                if not isinstance(subdados, dict):
                    continue
                ajustes = []
                for k_sub, sd in subdados.items():
                    if not isinstance(sd, dict):
                        continue
                    aj = sd.get("ajuste_sugerido")
                    if aj is not None:
                        try:
                            ajustes.append(float(aj))
                        except Exception:
                            continue
                if len(ajustes) >= ADJUST_MIN_OBS:
                    avg_adj = float(sum(ajustes)) / len(ajustes)
                    # only propose meaningful adjustments
                    if abs(avg_adj) >= EPS_ERRO_REAL:
                        proposals.setdefault(col, {})[mask_str] = avg_adj
        return proposals

    def apply_adjustments(self, proposals: Dict[str, Dict[str, float]]):
        adjustments = self.adjustments
        for col, mask_map in proposals.items():
            adjustments_col = adjustments.setdefault(col, {})
            if self.col_freeze.get(col, False):
                continue
            for mask_str, prop in mask_map.items():
                if self.is_locked(col, mask_str):
                    continue
                prev = float(adjustments_col.get(mask_str, 0.0))
                new = (prev * (1.0 - LEARNING_RATE)) + (prop * LEARNING_RATE)
                if abs(new) < 1e-9:
                    new = 0.0
                adjustments_col[mask_str] = round(new, 8)
        self.adjustments = adjustments
        self.state["_adjustments"] = adjustments

    def get_combined_adjustment(self, col: str, mask_str: str) -> float:
        mask_adj = float(self.adjustments.get(col, {}).get(mask_str, 0.0))
        cross = float(self.state.get("_cross_offsets", {}).get(col, 0.0))
        return mask_adj + cross

    def get_adjusted_value(self, col: str, mask_str: str) -> Tuple[Any, bool]:
        val_num = parse_float_safe(mask_str)
        if val_num is None:
            return mask_str, False
        offset = self.get_combined_adjustment(col, mask_str)
        adjusted = round(val_num + offset, 6)
        return adjusted, True

    def detectar_estagnacao(self, preds_atual: List[str], preds_antiga: List[str]) -> bool:
        if preds_antiga is None:
            return False
        if len(preds_atual) != len(preds_antiga):
            return False
        iguais = sum(1 for a, b in zip(preds_atual, preds_antiga) if str(a) == str(b))
        ratio = iguais / len(preds_atual) if preds_atual else 0.0
        return ratio >= STAGNATION_MIN_EQUAL_RATIO

    def mudar_estrategia(self) -> str:
        atual = self.meta.get("ultima_forma", "normal")
        if atual == "normal":
            novo = "invertido"
        elif atual == "invertido":
            novo = "exploratorio"
        else:
            novo = "normal"
        self.meta["ultima_forma"] = novo
        self.meta.setdefault("mudancas_estrategia", []).append({"nova_forma": novo})
        return novo

    def auto_evaluate_and_freeze(self, df_out_epoch: pd.DataFrame, epoch_idx: int):
        hist = self.meta.setdefault("historico_epocas", {})
        stats = {}
        for col in TARGET_COLS:
            dfc = df_out_epoch[df_out_epoch["Coluna"] == col] if not df_out_epoch.empty else pd.DataFrame([])
            difs = dfc["Dif"].dropna() if not dfc.empty else pd.Series(dtype=float)
            avg_err = float(difs.mean()) if not difs.empty else None
            cnt = len(dfc)
            correct = int(dfc["Dif"].fillna(-1).eq(0).sum()) if not dfc.empty else 0
            stats[col] = {"count": cnt, "avg_err": avg_err, "correct": correct}
            if avg_err is not None and avg_err <= FREEZE_COLUMN_ERR and cnt >= 1:
                self.col_freeze[col] = True
            else:
                self.col_freeze[col] = self.col_freeze.get(col, False)
        hist[str(epoch_idx)] = stats
        self.meta["historico_epocas"] = hist
        self.state["_col_freeze"] = self.col_freeze

    def locked_masks_map(self) -> Dict[str, Set[str]]:
        out: Dict[str, Set[str]] = {}
        for col, colmap in self.state.items():
            if col in {"_meta", "_adjustments", "_col_freeze", "_cross_offsets", "_context_memory"}:
                continue
            if not isinstance(colmap, dict):
                continue
            s = set()
            for val_str, ent in colmap.items():
                if not isinstance(ent, dict):
                    continue
                try:
                    if int(ent.get("matches", 0)) > 0 and float(ent.get("erro_medio", 0.0)) == float(LOCK_ERR_THRESHOLD):
                        s.add(val_str)
                except Exception:
                    continue
            if s:
                out[col] = s
        return out

    # === v6: Memória semântica entre colunas ===
    def update_cross_memory(self, col_a, col_b, val_a, val_b):
        try:
            if val_a is None or val_b is None:
                return
            diff = fast_abs_diff(float(val_a), float(val_b)) if (val_a is not None and val_b is not None) else 0.0
            self.cross_memory[col_a][col_b] = (
                self.cross_memory[col_a][col_b] * 0.9 + diff * 0.1
            )
        except Exception:
            pass

    def registrar_contexto_linha(self, concurso, linha):
        """Registra o padrão conjunto das 6 colunas A1_RH como contexto."""
        try:
            valores = [parse_float_safe(linha.get(c)) for c in TARGET_COLS]
            chave = f"ctx_{concurso}"
            self.state["_context_memory"][chave] = valores
        except Exception as e:
            print(f"[Aviso] Falha ao registrar contexto: {e}")

    def relevancia_contextual(self, col, epoca_atual):
        hist = self.meta.get("historico_epocas", {})
        relevancia = 0
        for e, data in hist.items():
            if col not in data:
                continue
            err = data[col].get("avg_err")
            if err is None:
                continue
            relevancia += 1 / (1 + err)
        return round(relevancia, 4)

    def introspect_rule_influence(self, col):
        regras_col = self.state.get(col, {})
        influencias = {}
        for mask, dados in regras_col.items():
            count = dados.get("counts", 1)
            err = dados.get("erro_medio", 0)
            influencias[mask] = round(count / (1 + err), 3)
        influencias_ordenadas = sorted(influencias.items(), key=lambda x: x[1], reverse=True)
        top = influencias_ordenadas[:5]
        print(f"[Introspecção] {col} top regras: {top}")
        return top

    def test_counterfactual(self, col, current_val, val_real):
        try:
            current_val = parse_float_safe(current_val)
            val_real = parse_float_safe(val_real)
            if current_val is None or val_real is None:
                return current_val
            alt = min(VALORES_FIXOS, key=lambda v: abs(v - (current_val + random.uniform(-1, 1))))
            err_curr = fast_abs_diff(current_val, val_real)
            err_alt = fast_abs_diff(alt, val_real)
            ganho = err_curr - err_alt

            if ganho > 0:
                print(f"[IA] Contra-factual: {col} → mudar {current_val}→{alt} melhora erro em {ganho:.3f}")
                return alt
        except Exception:
            pass
        return current_val

    def curiosity_adjustment(self, col, mask):
        base = self.adjustments.get(col, {}).get(mask, 0.0)
        return base + random.uniform(-0.005, 0.005)

    def gerar_variacao_regra(self, regras, col):
        """Gera pequenas variações simbólicas nas regras."""
        if random.random() < 0.005:  # 2% chance
            bloco_map = regras.get(col, {})
            if bloco_map:
                alvo = random.choice(list(bloco_map.keys()))
                # bloco = bloco_map[alvo]
                bloco = copy.deepcopy(bloco_map[alvo])  # trabalhar em cópia
                conds = bloco.get("condicoes", {})
                for nome, spec in conds.items():
                    if spec.get("tipo") == "numerico" and "faixa" in spec:
                        lo, hi = spec["faixa"]
                        # ajuste = np.random.uniform(-1, 1)
                        # novo = [lo + ajuste, hi + ajuste]
                        ajuste = np.random.uniform(-0.5, 0.5)
                        novo = [max(lo + ajuste, lo_min_bound), min(hi + ajuste, hi_max_bound)]
                    
                        spec["faixa"] = novo
                print(f"[Mutação] {col}:{alvo} → nova faixa {spec['faixa']}")

    def revisar_passado(self, col):
        historico = self.meta.get("historico_epocas", {})
        inconsistencias = []
        for ep, data in historico.items():
            if col in data and data[col].get("avg_err") and data[col]["avg_err"] > 8.0:
                inconsistencias.append(ep)
        if inconsistencias:
            print(f"[Reflexão] {col}: revisando {len(inconsistencias)} épocas inconsistentes")

    def analisar_progresso(self):
        hist = self.meta.get("historico_epocas", {})
        erros = []
        for v in hist.values():
            for c in v:
                if v[c].get("avg_err") is not None:
                    erros.append(v[c]["avg_err"])
        if erros:
            print(f"📉 Tendência de erro médio: {np.mean(erros):.3f} (min {np.min(erros):.3f}, max {np.max(erros):.3f})")

    def gerar_relatorio_reflexivo(self, ep):
        train_data = self.meta.get("train_metrics", {}).get(str(ep), {})
        print(f"[Reflexão] Época {ep}: acertos={train_data.get('correct')} erro_médio={train_data.get('err_mean')}")
        print(f"[Reflexão] Estratégia: {self.meta.get('ultima_forma')}")
        print(f"[Reflexão] Colunas confiáveis: {[c for c, f in self.col_freeze.items() if f]}")

    def avaliar_estrategia(self):
        """Analisa qual modo (normal, invertido, exploratório) teve menor erro médio e define como melhor."""
        historico = self.meta.get("train_metrics", {})
        desempenho = defaultdict(list)
        for ep, m in historico.items():
            modo = self.meta.get("historico_epocas", {}).get(ep, {}).get("modo", "normal")
            if m.get("err_mean") is not None:
                desempenho[modo].append(m["err_mean"])
        if desempenho:
            medias = {k: np.mean(v) for k, v in desempenho.items() if v}
            melhor = min(medias, key=medias.get)
            print(f"[Autoestratégia] Melhor modo até agora: {melhor} ({medias[melhor]:.4f})")
            self.meta["melhor_modo"] = melhor

    def avaliar_mutacoes(self):
        """Verifica se mutações recentes melhoraram o desempenho médio."""
        mut_hist = self.meta.setdefault("mutacoes", [])
        if len(mut_hist) > 5:
            ganhos = [m.get("ganho", 0) for m in mut_hist[-5:]]
            try:
                if np.mean(ganhos) < 0:
                    print("🧩 Revertendo mutações recentes — desempenho piorou.")
            except Exception:
                pass

    def sincronizar_colunas(self):
        """Usa correlação entre colunas para harmonizar ajustes."""
        for col_a in TARGET_COLS:
            for col_b, val in self.cross_memory[col_a].items():
                if val < 0.3:  # alta correlação → sincronizar
                    adj_a = np.mean(list(self.adjustments.get(col_a, {}).values()) or [0])
                    adj_b = np.mean(list(self.adjustments.get(col_b, {}).values()) or [0])
                    media = (adj_a + adj_b) / 2
                    for c in [col_a, col_b]:
                        for k in self.adjustments.get(c, {}):
                            self.adjustments[c][k] = round((self.adjustments[c][k] * 0.8) + (media * 0.2), 6)

    def otimizar_regras(self, regras):
        """Reduz esforço cognitivo em colunas com baixa atividade."""
        uso = {
            col: sum(
                1 for m in regras.get(col, {})
                if "subdados" in self.state.get(col, {}).get(m, {})
            ) for col in TARGET_COLS
        }
        pouco_usadas = [c for c, v in uso.items() if v < 3]
        print(f"[Energia] Colunas pouco utilizadas nesta época: {pouco_usadas}")

    def registrar_reflexao_textual(self, ep, modo, train_err):
        """Registra uma reflexão textual autoexplicativa da IA."""
        err_fmt = f"{train_err:.3f}" if train_err is not None else "0.000"
        self.meta.setdefault("reflexoes_textuais", []).append(
            f"Ep {ep}: modo={modo}, err_medio={err_fmt}, congeladas={sum(self.col_freeze.values())}"
        )

    def save(self):
        self.state["_adjustments"] = self.adjustments
        self.state["_col_freeze"] = self.col_freeze
        self.state["_meta"] = self.meta
        safe_save_json(self.state, self.path)

# -----------------------------
# RULES & EVAL
# -----------------------------
def load_rules(path=ARQ_REGRAS_IN) -> Dict[str, Dict[str, Any]]:
    raw = safe_load_json(path)
    if "regras_nivel1" in raw:
        raw = raw["regras_nivel1"]
    return raw

def evaluate_block_on_row(block: dict, row: pd.Series, modo: str = "normal") -> float:
    conds = block.get("condicoes", {}) or {}
    score = 0.0
    total = 0.0
    for nome, spec in conds.items():
        tipo = (spec.get("tipo") or "").lower()
        nm_norm = norm_text(nome)
        w = 1.0
        if "fasedalua" in nm_norm:
            w = 2.0
        elif "signosolar" in nm_norm:
            w = 1.5
        if modo == "invertido":
            w *= 0.7
        elif modo == "exploratorio":
            w *= random.uniform(0.6, 1.4)
        total += w
        matched_col = next((c for c in row.index if norm_text(c) == nm_norm), None)
        if not matched_col:
            matched_col = next((c for c in row.index if nm_norm in norm_text(c)), None)
        if not matched_col:
            continue
        val = row.get(matched_col)
        if pd.isna(val):
            continue
        if tipo == "categorico":
            poss = []
            if isinstance(spec.get("valores"), list):
                poss.extend(spec.get("valores"))
            if isinstance(spec.get("top_valores"), list):
                poss.extend(spec.get("top_valores"))
            poss_norm = [norm_text(x) for x in poss]
            if norm_text(val) in poss_norm:
                score += w
        elif tipo == "numerico":
            faixa = spec.get("faixa") or spec.get("faixa_valida")
            valnum = parse_float_safe(val)
            if valnum is None or not faixa:
                continue
            lo, hi = float(faixa[0]), float(faixa[1])
            if lo <= valnum <= hi:
                score += w
            else:
                center = (lo + hi) / 2.0
                radius = (hi - lo) / 2.0 if hi > lo else max(abs(center * 0.2), 1.0)
                if fast_abs_diff(valnum, center) <= 0.2 * radius:
                    score += w * 0.7
    return (score / total) if total > 0 else 0.0

# -----------------------------
# WORKER
# -----------------------------
def process_row(i: int, row: pd.Series, regras: Dict[str, Any], concurso_col: str, modo: str, learner: ReflexiveLearnerV5_1):
    concurso = row[concurso_col]
    results = []

    # 🔹 Atualiza a memória cruzada entre colunas (cross-memory) com base nos valores reais da linha
    for col_a in TARGET_COLS:
        for col_b in TARGET_COLS:
            if col_a != col_b:
                learner.update_cross_memory(col_a, col_b, row.get(col_a), row.get(col_b))

    locked_map = learner.locked_masks_map()
    for col in TARGET_COLS:
        bloco_map = regras.get(col, {}) or {}
        locked_for_col = locked_map.get(col, set())
        if locked_for_col:
            chosen_locked = None
            for lm in locked_for_col:
                if lm in bloco_map:
                    chosen_locked = lm
                    break
            if chosen_locked is None:
                chosen_locked = next(iter(locked_for_col))
            bloco = bloco_map.get(chosen_locked, {})
            sc = evaluate_block_on_row(bloco, row, modo)
            val_real = parse_float_safe(row.get(col))
            adjusted_val, is_num = learner.get_adjusted_value(col, chosen_locked)
            results.append((concurso, col, chosen_locked, adjusted_val if is_num else chosen_locked, val_real, sc))
            continue

        best_val = None
        best_score = -1.0
        for val_key, bloco in bloco_map.items():
            sc = evaluate_block_on_row(bloco, row, modo)
            sc_f = float(sc) if sc is not None else 0.0
            if sc_f > best_score:
                best_score = sc_f
                best_val = val_key

            #if best_val is None:
            # fallback: não registrar máscara vazia — usar máscara padrão ou pular
        continue  # ou usar next best default

        adjusted_val, is_num = learner.get_adjusted_value(col, str(best_val))
        val_real = parse_float_safe(row.get(col))
        results.append((concurso, col, best_val, adjusted_val if is_num else best_val, val_real, best_score if best_score is not None else 0.0))
    return results

# -----------------------------
# CROSS-BALANCE
# -----------------------------
def cross_balance_adjustments(learner: ReflexiveLearnerV5_1, df_epoch: pd.DataFrame):
    rows = []
    for _, r in df_epoch.iterrows():
        col_signs = {}
        for col in TARGET_COLS:
            pred_raw = r["Pred"]
            real = r["Real"]
            pred_num = parse_float_safe(pred_raw)
            real_num = parse_float_safe(real)
            if pred_num is None or real_num is None:
                col_signs[col] = 0
            else:
                diff = pred_num - real_num
                if diff > 0.5:
                    col_signs[col] = 1
                elif diff < -0.5:
                    col_signs[col] = -1
                else:
                    col_signs[col] = 0
        rows.append(col_signs)
    col_comp = defaultdict(list)
    for cs in rows:
        signs = [v for v in cs.values() if v != 0]
        if not signs:
            continue
        if all(s > 0 for s in signs):
            for col, s in cs.items():
                if s > 0:
                    col_comp[col].append(-0.005)
        elif all(s < 0 for s in signs):
            for col, s in cs.items():
                if s < 0:
                    col_comp[col].append(0.005)
    proposals = {}
    for col, adjustments in col_comp.items():
        if not adjustments:
            continue
        avg = float(sum(adjustments)) / len(adjustments)
        proposals.setdefault(col, {})["__cross"] = avg
    apply_cross_adjustments(learner, proposals)

def apply_cross_adjustments(learner: ReflexiveLearnerV5_1, proposals: Dict[str, Dict[str, float]]):
    cross_map = learner.state.setdefault("_cross_offsets", {})
    for col, mask_map in proposals.items():
        cross_val = float(mask_map.get("__cross", 0.0))
        prev = float(cross_map.get(col, 0.0))
        new = (prev * (1.0 - LEARNING_RATE)) + (cross_val * LEARNING_RATE)
        cross_map[col] = round(new, 8)
    learner.state["_cross_offsets"] = cross_map

# -----------------------------
# DATA PREP + SPLIT
# -----------------------------
def prepare_training_dataset(arq_base=ARQ_BASE, ignore_first_row=True):
    df = pd.read_excel(arq_base, sheet_name=0)
    df.columns = [c.strip() for c in df.columns]
    if ignore_first_row:
        # drop first row (linha 1) — keep index consistent
        if len(df) > 0:
            df = df.iloc[1:].reset_index(drop=True)
    return df

def split_train_validation(df: pd.DataFrame, concurso_col: str, target_concurso: int):
    train_df = df[df[concurso_col] < target_concurso].copy()
    val_df = df[df[concurso_col] == target_concurso].copy()
    return train_df.reset_index(drop=True), val_df.reset_index(drop=True)

# -----------------------------
# APLICAR REGRAS EXISTENTES (sem aprender) - usado quando status_final == precisao_maxima
# -----------------------------
def aplicar_regras_existentes(learner: ReflexiveLearnerV5_1, regras: dict, df_new: pd.DataFrame, concurso_col: str, modo: str = "normal"):
    results = []
    if df_new.empty:
        return {"df": pd.DataFrame([]), "taxa_acerto": 1.0}
    # process in parallel similar ao train (no learner.record)
    nested = Parallel(n_jobs=N_JOBS)(
        delayed(process_row)(i, row, regras, concurso_col, modo, learner)
        for i, row in df_new.iterrows()
    )
    for rset in nested:
        for (concurso, col, mask_key, pred_value_or_mask, val_real, sc) in rset:
            results.append({"Concurso": concurso, "Coluna": col, "Pred": pred_value_or_mask, "MaskKey": mask_key, "Real": val_real, "Score": sc})
    df_res = pd.DataFrame(results)
    if not df_res.empty:
        df_res["Dif"] = df_res.apply(lambda r: None if parse_float_safe(r["Pred"]) is None or parse_float_safe(r["Real"]) is None else abs(parse_float_safe(r["Pred"]) - parse_float_safe(r["Real"])), axis=1)
        taxa_acerto = (df_res["Dif"] == 0).sum() / len(df_res) if len(df_res) > 0 else 1.0
    else:
        taxa_acerto = 1.0
    return {"df": df_res, "taxa_acerto": taxa_acerto}


# -----------------------------
# LIMPEZA / COMPACTAÇÃO DO ESTADO
# -----------------------------
def cleanup_state_on_save(learner, keep_last=0, min_count_to_keep=100):
    """Reduz subdados e mantém apenas estatísticas principais para desempenho e tamanho."""
    st = learner.state
    skip_keys = {"_meta", "_adjustments", "_col_freeze", "_cross_offsets", "_context_memory"}
    for col, masks in list(st.items()):
        if col in skip_keys or not isinstance(masks, dict):
            continue
        for mask, ent in list(masks.items()):
            if not isinstance(ent, dict):
                continue
            counts = ent.get("counts", 0)
            subdados = ent.get("subdados", {})
            if counts >= min_count_to_keep:
                # mantém resumo, remove subdados se for grande
                if isinstance(subdados, dict) and len(subdados) > keep_last:
                    try:
                        keys = sorted(subdados.keys(), key=lambda x: int(x))
                        keep = keys[-keep_last:] if keep_last > 0 else []
                        ent["subdados"] = {k: subdados[k] for k in keep if k in subdados}
                    except Exception:
                        ent["subdados"] = {}
            else:
                if isinstance(subdados, dict) and len(subdados) > 50:
                    ent["subdados"] = dict(list(subdados.items())[-keep_last:])

    # === Limita número de subdados por máscara ===
    MAX_SUB = 20
    for col, masks in list(st.items()):
        if col in skip_keys or not isinstance(masks, dict):
            continue
        for mask, ent in list(masks.items()):
            if not isinstance(ent, dict):
                continue
            sub = ent.get("subdados", {})
            if isinstance(sub, dict) and len(sub) > MAX_SUB:
                try:
                    keys = sorted(sub.keys(), key=lambda x: int(x))
                    for k in keys[:-MAX_SUB]:
                        del sub[k]
                except Exception:
                    continue

    learner.state = st


# -----------------------------
# MAIN (v5.1) com checkpoint e lógica incremental
# -----------------------------
def run_v5_1_autoajustavel(epochs: int = EPOCHS, target_concurso: int = None):
    regras = load_rules()
    if not regras:
        raise FileNotFoundError(f"Regras não encontradas em: {ARQ_REGRAS_IN}")

    df_all = prepare_training_dataset(ARQ_BASE, ignore_first_row=True)
    concurso_col = find_concurso_col(df_all)
    ultimo_concurso = detectar_ultimo_concurso(df_all)
    learner = ReflexiveLearnerV5_1(ARQ_LEARN)

    # Atualiza último concurso treinado no meta (se não existir)
    if learner.meta.get("ultimo_concurso_treinado") is None:
        learner.meta["ultimo_concurso_treinado"] = learner.meta.get("ultimo_concurso_treinado", 0)

    # define target automaticamente se não passado
    if target_concurso is None:
        target_concurso = ultimo_concurso

    # se modelo já alcançou 100% anteriormente:
    if learner.meta.get("status_final") == "precisao_maxima":
        print("✅ Modelo anterior atingiu 100% (status_final). Verificando novos concursos...")
        ultimo_treinado = learner.meta.get("ultimo_concurso_treinado", 0) or 0
        novos = df_all[df_all[concurso_col] > int(ultimo_treinado)].copy().reset_index(drop=True)
        if novos.empty:
            print("Nenhum novo concurso. Nada a fazer. Estado final mantido.")
            return
        print(f"Novos concursos detectados: {len(novos)} (desde {ultimo_treinado}) — aplicando regras existentes sem re-treinar...")
        aplicar = aplicar_regras_existentes(learner, regras, novos, concurso_col, modo=learner.meta.get("ultima_forma", "normal"))
        if aplicar["taxa_acerto"] >= 1.0:
            print("🎯 Precisão mantida em 100% sobre novos concursos. Atualizando ultimo_concurso_treinado e salvando estado.")
            learner.meta["ultimo_concurso_treinado"] = int(ultimo_concurso)
            learner.save()
            return
        else:
            print("⚠️ Precisão caiu com os novos concursos. Reabrindo treinamento completo com base atualizada.")
            # proceed to retrain with full dataset (fallthrough)

    # valida todos os concursos (ignora apenas o primeiro)
    df_all = df_all[df_all[concurso_col] > 1].reset_index(drop=True)
    train_df = df_all.copy()
    val_df = pd.DataFrame([])  # desativa validação separada

    print(f"🔍 Validando todos os concursos ({len(train_df)} linhas), ignorando o 1º.")
    print(f"GPU disponível: {GPU_AVAILABLE}")
    print(f"CPU paralelos: {N_JOBS}\n")

    all_results = []
    preds_antiga = None

    # resume checkpoint: get last processed index
    last_idx_saved = learner.state.get("_last_processed_idx", None)
    resume_from_idx = int(last_idx_saved) + 1 if last_idx_saved is not None else 0
    if resume_from_idx > 0:
        print(f"🔁 Retomando sessão anterior — começando no índice {resume_from_idx} (checkpoint).")
    else:
        print("🔁 Iniciando sessão nova (sem checkpoint).")

    if resume_from_idx >= len(train_df):
        print(f"🔁 Checkpoint encontrado (_last_processed_idx={learner.state.get('_last_processed_idx')}). Nenhuma linha nova a processar — iniciando passagem completa desde 0.")
        resume_from_idx = 0


    # If training set empty (rare), fall back to using val_df for one-epoch evaluation
    if train_df.empty:
        print("⚠️ Conjunto de treino vazio — usando validação apenas para análise (nenhum ajuste será aplicado).")

    # main epochs loop
    stop_due_to_100pct = False

    # Verifica se houve interrupção anterior e garante retomada correta
    if learner.state.get("_last_processed_idx") is not None:
        last_idx = int(learner.state["_last_processed_idx"])
        if last_idx < len(df_all) - 1:
            print(f"🔁 Sessão anterior incompleta detectada. Retomando a partir do índice {last_idx + 1}.")
        else:
            print("✅ Nenhuma sessão pendente detectada.")


    for ep in range(epochs):
        # 🔧 Introduzir "perturbação leve" nos ajustes (pesos)
        for col in learner.adjustments:
            # Evita perturbar colunas que já foram "congeladas"
            if learner.col_freeze.get(col, False):
                continue
            for mask in learner.adjustments[col]:
                # np.random.uniform é importado no topo do script
                learner.adjustments[col][mask] *= np.random.uniform(0.95, 1.05)
                # Opcional: Garantir que 0.0 continue 0.0 para evitar ruído
                if abs(learner.adjustments[col][mask]) < 1e-9:
                    learner.adjustments[col][mask] = 0.0

        modo = learner.meta.get("ultima_forma", "normal")
        print(f"=== Época {ep+1}/{epochs} ({modo}) ===")

        # reflexive introspections
        learner.analisar_progresso()
        for col in TARGET_COLS:
            learner.introspect_rule_influence(col)
            learner.revisar_passado(col)

        # exploratory mutations
        if modo == "exploratorio":
            for col in TARGET_COLS:
                learner.gerar_variacao_regra(regras, col)
            for col in TARGET_COLS:
                for mask in learner.state.get(col, {}):
                    learner.apply_adjustments({col: {mask: learner.curiosity_adjustment(col, mask)}})

        # --- TRAINING PASS in chunks to allow checkpoint/salvamento ---
        train_results = []
        if not train_df.empty:
            total_rows = len(train_df)
            start_idx = resume_from_idx if resume_from_idx is not None else 0

            # --- TREINAMENTO EM CHUNKS COM BARRAS DE PROGRESSO ---
            progress_chunks = tqdm(
                range(start_idx, total_rows, CHUNK_SIZE),
                desc="Treinando em blocos (chunks)",
                unit="chunk",
                dynamic_ncols=True
            )

            for chunk_start in progress_chunks:
                chunk_end = min(chunk_start + CHUNK_SIZE, total_rows)
                subset = train_df.iloc[chunk_start:chunk_end].reset_index(drop=True)
                if subset.empty:
                    continue

                # Mostra progresso interno por linha dentro do chunk
                inner_bar = tqdm(
                    total=len(subset),
                    desc=f"Chunk {chunk_start}-{chunk_end-1}",
                    unit="linha",
                    leave=False,
                    dynamic_ncols=True
                )

                results_nested = Parallel(n_jobs=N_JOBS)(
                    delayed(process_row)(int(chunk_start + i), row, regras, concurso_col, modo, learner)
                    for i, row in subset.iterrows()
                )

                inner_bar.update(len(subset))
                inner_bar.close()

                # Record results and learner.record para cada linha processada
                for rset in results_nested:
                    for (concurso, col, mask_key, pred_value_or_mask, val_real, sc) in rset:
                        learner.record(col, mask_key, val_real, sc)
                        train_results.append({
                            "Concurso": concurso,
                            "Coluna": col,
                            "Pred": pred_value_or_mask,
                            "MaskKey": mask_key,
                            "Real": val_real,
                            "Score": sc
                        })

                # Checkpoint e salvamento
                learner.state["_last_processed_idx"] = chunk_end - 1
                learner.save()
                progress_chunks.set_postfix({
                    "último_idx": f"{chunk_end-1}/{total_rows-1}"
                })
                print(f"[Checkpoint] Processado até índice {chunk_end - 1} / {total_rows - 1}. Estado salvo.")
                progress = 100 * (chunk_end / total_rows)
                print(f"[Progresso] {progress:.1f}% concluído ({chunk_end}/{total_rows})")


            # reset resume_from_idx only for first epoch (subsequent epochs full pass)
            resume_from_idx = 0
        else:
            train_results = []

        # --- PROPOSE & APPLY ADJUSTMENTS from train state ---
        proposals = learner.propose_adjustments_from_state()
        proposals_filtered = {c: mmap for c, mmap in proposals.items() if not learner.col_freeze.get(c, False)}
        if train_df.empty:
            proposals_filtered = {}
        learner.apply_adjustments(proposals_filtered)
        # --- Logging de ajustes aplicados (novo) ---
        proposals_count = sum(len(m) for m in proposals_filtered.values())
        applied_list = []
        for c, mmap in proposals_filtered.items():
            for msk, val in mmap.items():
                applied_list.append((c, msk, round(val,6)))
        # salva snapshot curto no meta
        learner.meta.setdefault("last_epoch_adjusts", {})[str(ep+1)] = {
            "proposals_count": proposals_count,
            "applied_preview": applied_list[:10]
        }
        print(f"[Ajustes] propostas geradas: {proposals_count}, preview aplicados: {applied_list[:5]}")
        # calcula resumo erro por coluna (antes/depois não disponíveis facilmente — mostramos atual)
        col_err_summary = {c: round(learner.state.get(c,{}).get(next(iter(learner.state.get(c,{})), ""), {}).get("erro_medio", None) or 0.0, 3)
                        for c in TARGET_COLS}
        print(f"[Erro] resumo atual por coluna (heurístico): {col_err_summary}")
        learner.save()



        # --- CROSS BALANCE using current train results (if any) ---
        if train_results:
            df_epoch_train = pd.DataFrame(train_results)
            def compute_dif_train(row):
                p = parse_float_safe(row["Pred"])
                r = parse_float_safe(row["Real"])
                return None if p is None or r is None else fast_abs_diff(p, r)
            df_epoch_train["Dif"] = df_epoch_train.apply(compute_dif_train, axis=1)
            cross_balance_adjustments(learner, df_epoch_train)
        else:
            df_epoch_train = pd.DataFrame([])

        # integrate cross_offsets into adjustments map
        cross_offsets = learner.state.get("_cross_offsets", {})
        for col, cross_val in cross_offsets.items():
            if learner.col_freeze.get(col, False):
                continue
            masks = learner.adjustments.setdefault(col, {})
            for mask_key in list(learner.state.get(col, {}).keys()):
                if learner.is_locked(col, mask_key):
                    continue
                prev = float(masks.get(mask_key, 0.0))
                new = (prev * (1.0 - (LEARNING_RATE / 2))) + (cross_val * (LEARNING_RATE / 2))
                masks[mask_key] = round(new, 8)
        learner.state["_adjustments"] = learner.adjustments

        # --- VALIDATION PASS (disabled separate validation) ---
        val_results = []
        df_val = pd.DataFrame(val_results)
        val_total = 0
        val_correct = 0
        val_err = None

        # --- TRAIN METRICS (from df_epoch_train) ---
        if not df_epoch_train.empty:
            train_total = len(df_epoch_train)
            train_correct = int(df_epoch_train["Dif"].fillna(-1).eq(0).sum())
            train_err = float(df_epoch_train["Dif"].dropna().mean()) if not df_epoch_train["Dif"].dropna().empty else None
        else:
            train_total = 0
            train_correct = 0
            train_err = None

        # Save metrics into meta
        learner.meta.setdefault("val_metrics", {})[str(ep+1)] = {"total": val_total, "correct": val_correct, "err_mean": val_err}
        learner.meta.setdefault("train_metrics", {})[str(ep+1)] = {"total": train_total, "correct": train_correct, "err_mean": train_err}
        learner.meta.setdefault("historico_validacoes", {})[str(ep+1)] = {"val_df": None if df_val.empty else df_val.to_dict(orient="records")}

        # Auto-evaluate + freeze based on training epoch results
        learner.auto_evaluate_and_freeze(df_epoch_train if not df_epoch_train.empty else pd.DataFrame([]), ep+1)

        # Stagnation detection
        preds_atual = []
        if not df_val.empty:
            preds_atual = [str(x) for x in df_val["MaskKey"].tolist()]
        elif not df_epoch_train.empty:
            preds_atual = [str(x) for x in df_epoch_train["MaskKey"].tolist()]

        if learner.detectar_estagnacao(preds_atual, preds_antiga):
            novo = learner.mudar_estrategia()
            print(f"🧠 Estagnação detectada. Mudando estratégia para: {novo}")
        preds_antiga = preds_atual

        learner.meta["epocas"] = learner.meta.get("epocas", 0) + 1

        # Reflexões e autoevolução
        learner.avaliar_estrategia()
        learner.avaliar_mutacoes()
        learner.sincronizar_colunas()
        learner.otimizar_regras(regras)
        learner.registrar_reflexao_textual(ep+1, modo, train_err if train_err is not None else 0)


        # --- Compactação periódica do estado para evitar JSON gigante ---
        if ep % 2 == 0:
            cleanup_state_on_save(learner, keep_last=5, min_count_to_keep=100)

        # --- Garante índice salvo e persistência segura ---
        learner.state["_last_processed_idx"] = learner.state.get("_last_processed_idx", 0)
        learner.save()
        print(f"💾 Estado salvo e limpo após época {ep+1} — último índice: {learner.state['_last_processed_idx']}")


        # Save state at end of epoch
        learner.save()
        print(f"📘 Estado salvo após época {ep+1}. Train err={train_err} Val err={val_err}\n")

        # Check early stop: if final combined evaluation reaches 100% over processed rows
        # We'll perform a final combined check using df_epoch_train (if exists)
        if not df_epoch_train.empty:
            total = len(df_epoch_train)
            correct = int(df_epoch_train["Dif"].fillna(-1).eq(0).sum())
            taxa_acerto = (df_epoch_train["Dif"] == 0).sum() / total if total > 0 else 0.0
            if taxa_acerto >= 1.0:
                print("🎯 Modelo atingiu 100% de acerto nesta época. Marcando status_final e salvando estado final.")
                learner.meta["status_final"] = "precisao_maxima"

                # 🧠 Congelamento automático das regras finais (snapshot definitivo)
                try:
                    out_final = gerar_mascara_final_from_state(
                        learner,
                        out_path=os.path.join(PASTA, f"regras_nivel1_mascara_final_ep{ep+1}.json"),
                        top_n=53
                    )
                    learner.meta["mascara_final_snapshot"] = os.path.basename(out_final)
                    learner.save()
                    print(f"📦 Snapshot final salvo ({out_final}) — execução encerrada com sucesso.")
                except Exception as e:
                    print(f"⚠️ Falha ao exportar snapshot final: {e}")


                # record last concurso treinado
                try:
                    learner.meta["ultimo_concurso_treinado"] = int(detectar_ultimo_concurso(df_all))
                except Exception:
                    learner.meta["ultimo_concurso_treinado"] = learner.meta.get("ultimo_concurso_treinado", None)
                learner.save()
                stop_due_to_100pct = True
                break

    # --- Final reporting: run a final evaluation across validation (and training) to export CSV ---
    combined_results = []
    if not df_epoch_train.empty:
        combined_results.extend(df_epoch_train.to_dict(orient="records"))
    if not df_val.empty:
        combined_results.extend(df_val.to_dict(orient="records"))
    df_out = pd.DataFrame(combined_results)
    if not df_out.empty:
        df_out["Pred_Arred"] = df_out["Pred"].apply(parse_float_safe).apply(arredonda_para_valor_fixo)
        df_out["Real_Arred"] = df_out["Real"].apply(parse_float_safe).apply(arredonda_para_valor_fixo)
        df_out["Dif"] = df_out.apply(lambda r: abs(r["Pred_Arred"] - r["Real_Arred"]) if r["Real_Arred"] is not None else None, axis=1)
    else:
        df_out = pd.DataFrame(columns=["Concurso", "Coluna", "MaskKey", "Pred", "Real", "Dif"])

    total = len(df_out)
    correct = int(df_out["Dif"].fillna(-1).eq(0).sum()) if total > 0 else 0
    taxa_acerto = (df_out["Dif"] == 0).sum() / len(df_out) if len(df_out) > 0 else 0.0
    erro_medio = float(df_out["Dif"].dropna().mean()) if not df_out["Dif"].dropna().empty else None

    if not df_out.empty:
        concursos_unicos = df_out["Concurso"].nunique()
        print(f"📊 Avaliados {concursos_unicos} concursos únicos.")

    # Final overall metrics
    difs = df_out["Dif"].dropna()
    total_difs = len(difs)
    # 🎯 Nova Métrica de Acerto Contextual (tolerância abs(dif) <= 2.0)
    acertos_contextuais = sum(1 for d in difs if abs(d) <= 2.0)
    taxa_acerto_final = acertos_contextuais / total_difs if total_difs > 0 else 0.0
    print(f"\n🎯 Taxa de acerto contextual (tolerância <= 2.0): {taxa_acerto_final:.2%} ({acertos_contextuais}/{total_difs})")

    print(f"\n🎯 Taxa de acerto (final sobre conjuntos avaliados): {taxa_acerto*100:.2f}% ({correct}/{total})")
    print(f"📉 Erro médio global: {erro_medio if erro_medio is not None else 'N/A'}")

    # 2️⃣ Sugestão de treino adaptativo - 🎯 Objetivo: Mostrar ao final da execução se vale a pena re-treinar, conforme a taxa de acerto global.
    print(f"✅ Relatório salvo em {ARQ_REPORT}")
    # === Sugestão de treino adaptativo ===
    if taxa_acerto < 0.1:
        print(f"💡 Precisão baixa ({taxa_acerto*100:.2f}%) — sugerido re-treinar por mais {max(5, epochs*2)} épocas.")
    elif taxa_acerto < 0.5:
        print(f"⚙️ Precisão intermediária ({taxa_acerto*100:.2f}%) — ajuste leve de regras pode ajudar (2–3 épocas adicionais).")
    else:
        print(f"✅ Modelo estável ({taxa_acerto*100:.2f}%) — nenhuma ação adicional necessária.")


    # save report
    if not df_out.empty:
        df_out_to_save = df_out[["Concurso", "Coluna", "MaskKey", "Pred", "Real", "Dif"]].rename(columns={"MaskKey": "PredMask"})
        df_out_to_save.to_csv(ARQ_REPORT, index=False, encoding="utf-8-sig")
    else:
        pd.DataFrame([]).to_csv(ARQ_REPORT, index=False, encoding="utf-8-sig")
    learner.save()

    def _score_mask_entry(ent: dict) -> float:
        """
        Score heurístico para ordenar máscaras:
        prioriza matches e counts, penaliza erro_medio; leva em conta score_medio.
        """
        matches = float(ent.get("matches", 0))
        counts = float(ent.get("counts", 0))
        erro = float(ent.get("erro_medio", 9999.0))
        score_med = float(ent.get("score_medio", 0.0))
        # fórmula empírica: matches*1000 + counts*1.0 - erro*10 + score_med
        return matches * 1000.0 + counts * 1.0 - erro * 10.0 + score_med

    def gerar_mascara_final_from_state(learner: ReflexiveLearnerV5_1, out_path=None, top_n=53):
        import json
        st = learner.state or {}
        skip = {"_meta", "_adjustments", "_col_freeze", "_cross_offsets", "_context_memory"}
        out = {}
        for col, masks in st.items():
            if col in skip or not isinstance(masks, dict):
                continue
            lista = []
            for mask_key, ent in masks.items():
                if not isinstance(ent, dict):
                    continue
                entry = {
                    "mask": mask_key,
                    "counts": int(ent.get("counts", 0)),
                    "matches": int(ent.get("matches", 0)),
                    "erro_medio": float(ent.get("erro_medio", 0.0) or 0.0),
                    "score_medio": float(ent.get("score_medio", 0.0) or 0.0)
                }
                entry["composite_score"] = _score_mask_entry(ent)
                lista.append(entry)
            # ordena decrescente por composite_score
            lista_sorted = sorted(lista, key=lambda x: x["composite_score"], reverse=True)
            # limita a top_n (53)
            out[col] = {
                "top": lista_sorted[:top_n],
                "top_3_masks": [x["mask"] for x in lista_sorted[:3]] if lista_sorted else []
            }
        if out_path is None:
            out_path = os.path.join(PASTA, "regras_nivel1_mascara_final.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=2, ensure_ascii=False)
        print(f"✅ Máscara final consolidada salva em: {out_path}")
        return out_path



    #1️⃣ Exibir o comparativo do concurso alvo (último)
    print("\n=== 🎯 RESULTADOS DO CONCURSO ALVO ===")
    df_target = df_out[df_out["Concurso"] == target_concurso]
    if not df_target.empty:
        for col in TARGET_COLS:
            row = df_target[df_target["Coluna"] == col]
            if not row.empty:
                pred = row["Pred"].iloc[0]
                real = row["Real"].iloc[0]
                print(f"{col}: Pred={pred}  |  Real={real}  |  Dif={abs(parse_float_safe(pred)-parse_float_safe(real)) if parse_float_safe(pred) and parse_float_safe(real) else 'N/A'}")
    else:
        print("⚠️ Nenhum dado do concurso alvo encontrado.")

    # === 🎯 RESULTADOS DO CONCURSO ALVO (resumo final das previsões) ===
    preds = {}
    if not df_out.empty:
        for col in TARGET_COLS:
            df_col = df_out[df_out["Coluna"] == col]
            if not df_col.empty:
                row0 = df_col.iloc[0]
                pred_raw = row0.get("Pred")
                real_raw = row0.get("Real")
                pred_val = None if parse_float_safe(pred_raw) is None else arredonda_para_valor_fixo(parse_float_safe(pred_raw))
                real_val = None if parse_float_safe(real_raw) is None else arredonda_para_valor_fixo(parse_float_safe(real_raw))
                dif_val = None
                if pred_val is not None and real_val is not None:
                    dif_val = abs(pred_val - real_val)
                preds[col] = {"pred": pred_val, "real": real_val, "dif": dif_val}
            else:
                preds[col] = {"pred": None, "real": None, "dif": None}
    else:
        for col in TARGET_COLS:
            preds[col] = {"pred": None, "real": None, "dif": None}

    # 🔧 Garantir que todas as colunas TARGET_COLS estão presentes no dicionário de previsões (com aviso)
    for col in TARGET_COLS:
        if col not in preds:
            preds[col] = {"pred": None, "real": None, "dif": None}
            print(f"⚠️ [Aviso] Coluna {col} sem previsão final registrada — preenchida como None.")

    # print("\n=== 🎯 RESULTADOS DO CONCURSO ALVO ===")
    # for col in TARGET_COLS:
    #     p = preds[col]["pred"]
    #     r = preds[col]["real"]
    #     d = preds[col]["dif"]
    #     print(f"{col}: Pred={p} | Real={r} | Dif={d}")


    try:
        learner.meta["ultimo_preds_resumo"] = preds
        learner.save()
    except Exception:
        pass

    # === CHAMADA ÚNICA PARA O RESUMO (Substitui as impressões duplicadas) ===
    print_resumo_alvo(preds, TARGET_COLS)
    # ========================================================================

    # === 🔮 PREVISÕES PRÓXIMAS (simulação heurística) ===
    if target_concurso == ultimo_concurso:
        print("\n=== 🔮 PREVISÕES PRÓXIMAS (simulação heurística) ===")
        for col in TARGET_COLS:
            top_masks = learner.introspect_rule_influence(col)
            top_vals = [m[0] for m in top_masks[:3]]
            print(f"{col}: próximos candidatos → {top_vals}")

    # === Geração da máscara final consolidada (53 x 6) ===
    try:
        gerar_mascara_final_from_state(
            learner,
            out_path=os.path.join(PASTA, "regras_nivel1_mascara_final.json"),
            top_n=53
        )
        learner.meta["mascara_final_file"] = "regras_nivel1_mascara_final.json"
        learner.save()
    except Exception as e:
        print(f"⚠️ Falha ao gerar máscara final: {e}")

    print(f"✅ Relatório salvo em {ARQ_REPORT}")
    print(f"✅ Estado final em {ARQ_LEARN}")

    # === 🧩 GERAÇÃO E VALIDAÇÃO DO NÍVEL 2 ===
    try:
        print("\n=== 🧩 Iniciando Geração e Validação das Regras Nível 2 ===")
        nivel2 = Nivel2Generator(df_all)
        for col in [c for c in df_all.columns if c.startswith("A1_RH")]:
            nivel2.avaliar_coluna(col)
        nivel2.gerar_relatorio_textual(os.path.join(PASTA, "regras_nivel2_report.txt"))

        # 🔗 Integração Nível 1 + Nível 2
        path_final_1 = os.path.join(PASTA, "regras_nivel1_mascara_final.json")
        path_final_2 = os.path.join(PASTA, "regras_nivel2_report.txt")

        path_combinado = os.path.join(PASTA, "regras_combinadas_n1_n2.json")
        try:
            combinado = safe_load_json(path_combinado)
            if combinado:
                # Se existir parte nivel1_mascaras, injeta no state do learner
                mascaras_n1 = combinado.get("nivel1_mascaras") or {}
                if mascaras_n1:
                    # Injeta as máscaras do N2 (se existirem) no estado do learner (N1)
                    for col, info in mascaras_n1.items():
                        # O Nível 2 deve retornar a estrutura de estado do N1 aqui para que isso funcione
                        learner.state[col] = info
                    learner.meta["ultima_injecao_n2"] = datetime.datetime.utcnow().isoformat()
                    learner.save()
                    print("✅ Regras combinadas carregadas e injetadas no estado do learner.")
                else:
                    print("⚠️ Arquivo combinado lido, mas sem 'nivel1_mascaras' válidas.")
        except Exception as e:
            print(f"⚠️ Falha ao injetar regras combinadas no learner: {e}")
        # =======================================================================

        with open(os.path.join(PASTA, "regras_nivel2_report.txt"), "r", encoding="utf-8") as f:
            conteudo_n2 = f.read()[:2000]
        learner.meta["nivel2_feedback"] = conteudo_n2
        learner.save()



        # === CHAMADA PARA O FIX 3: Retroalimentação Programática ===
        # ARQ_REPORT deve ser a constante do nome do seu ficheiro CSV (ex: regras_nivel1_v5_report.csv)
        aplicar_reforcos_n2_no_learner(learner, os.path.join(PASTA, ARQ_REPORT))
        # ===========================================================


    except Exception as e:
        print(f"⚠️ Falha ao gerar relatório Nível 2: {e}")





def run_one_epoch_nivel1(learner: ReflexiveLearnerV5_1, df_all: pd.DataFrame, target_cols: List[str], max_epochs: int, arq_base: str, arq_regras_in: str, pasta: str):
    """
    Executa UMA ÚNICA ÉPOCA do treinamento do Nível 1.
    
    Esta função deve conter o loop principal que processa os dados em chunks,
    chama evaluate_block_on_row, registra resultados e aplica ajustes (cross-memory, etc.).
    
    >>> Você deve MOVER TODO o código interno que lida com 'for chunk in chunks:' e 'for idx, row in chunk.iterrows():' 
    da sua antiga 'run_v5_1_autoajustavel' para DENTRO desta nova função.
    
    Após o loop de chunks, esta função deve chamar:
    
    learner.avalia_progresso(epoca=...) 
    learner.aplica_mutacoes_leves()
    learner.sincroniza_colunas()
    
    E, no final, retornar o learner atualizado e o 'preds' do concurso alvo.
    """
    
    # ... COLOQUE AQUI A LÓGICA DE TREINAMENTO POR CHUNKS/LINHAS
    # ... (toda a lógica que ajusta o learner e salva o estado)
    
    print(f"\n--- 🧠 Fim da Época ---")
    
    # Exemplo de lógica final da época (que deve estar aqui dentro):
    # learner.avalia_progresso(epoca=1) 
    # learner.aplica_mutacoes_leves()
    # learner.sincroniza_colunas()
    # learner.save()
    
    # Você deve garantir que 'preds' (os resultados da predição do alvo) seja retornado no final.
    return learner, preds # Assumindo que 'preds' é calculado aqui.

# -----------------------------
# NÍVEL 2 — Análise Inter-Concurso e Geração de Regras
# -----------------------------
class Nivel2Generator:
    def __init__(self, df):
        self.df = df
        self.resultados = {}

    def aplicar_regras_genericas(self, linha_ant, col, val):
        regra_A = (
            linha_ant.get("FaseDaLua") in ["Quarto Minguante", "Lua Minguante", "Lua Crescente Controlada"]
            and linha_ant.get("SignoSolar") in ["Libra","Virgem","Capricórnio","Aquário","Peixes","Câncer"]
            and 365000 <= linha_ant.get("DistanciaLua_km", 0) <= 405000
        )
        regra_B = (
            linha_ant.get("Concurso_Mod7") in [3,4] or
            linha_ant.get("Concurso_Mod14") in [7,8] or
            linha_ant.get("Concurso_Mod28") in [13,14,15]
        ) and (3 <= linha_ant.get("ΔDias", 0) <= 6)
        regra_C = (
            not linha_ant.get("FeriadoBrasil", False) and
            linha_ant.get("Valor_Arrecadado", 0) <= self.df["Valor_Arrecadado"].mean()
        )
        regra_D = (
            linha_ant.get("DiaDaSemana") in ["Terça","Quarta","Sábado"] and
            (linha_ant.get("ParidadeDoDia") == "Par" or linha_ant.get("ParidadeDaSemana") == "Par")
        )
        valores = [linha_ant.get(f"A1_RH{i}", 0) for i in range(1,6)]
        regra_E = (np.std(valores) >= 4.0) and (linha_ant.get("A1_RH5", 0) > 0)

        if regra_A or (regra_B and regra_C):
            return "Provável"
        elif regra_E or regra_D:
            return "Possível"
        else:
            return "Neutra"

    from tqdm import tqdm

    def avaliar_coluna(self, col):
        df = self.df
        if col not in df.columns:
            print(f"[Nível2] Coluna {col} não encontrada — pulando.")
            return
        valores = sorted(df[col].dropna().unique())
        avaliacoes = {}
        # progress bar sobre valores do target
        for valor in tqdm(valores, desc=f"Nivel2 avaliar {col}", unit="valor", dynamic_ncols=True):
            TP = FP = FN = TN = 0
            for i in range(1, len(df)):
                linha_ant = df.iloc[i-1]
                linha_atual = df.iloc[i]
                # aplica regras (mantive a mesma função aplicar_regras_genericas)
                pred_tipo = self.aplicar_regras_genericas(linha_ant, col, valor)
                pred = pred_tipo in ["Provável", "Possível"]
                # real: compara valor atual com target
                try:
                    real = (float(linha_atual[col]) == float(valor))
                except Exception:
                    real = (str(linha_atual[col]).strip() == str(valor).strip())
                if pred and real:
                    TP += 1
                elif pred and not real:
                    FP += 1
                elif not pred and real:
                    FN += 1
                else:
                    TN += 1
            total = TP + FP + FN + TN
            precisao = TP / (TP + FP) if (TP + FP) else 0.0
            sens = TP / (TP + FN) if (TP + FN) else 0.0
            esp = TN / (TN + FP) if (TN + FP) else 0.0
            acc = (TP + TN) / total if total else 0.0
            avaliacoes[str(valor)] = {
                "TP": TP, "FP": FP, "FN": FN, "TN": TN,
                "precisao": round(precisao, 3),
                "sensibilidade": round(sens, 3),
                "especificidade": round(esp, 3),
                "acuracia": round(acc, 3),
                "total": total
            }
        self.resultados[col] = avaliacoes

    def gerar_relatorio_textual(self, path_txt, arq_report="Dados_mega_formulas/regras_nivel1_v5_report.csv"):
        """
        Gera relatório textual e integra métricas do Nível 2 ao CSV principal.
        """
        linhas = []
        for col, vals in self.resultados.items():
            linhas.append(f"\n=== PERFIL DE AGRUPAMENTO NÍVEL 2 — {col} ===")
            for v, m in vals.items():
                linhas.append(f"\n• Valor alvo {v}")
                linhas.append(f"  Precisão={m['precisao']:.4f}, Sensibilidade={m['sensibilidade']:.4f}, Acurácia={m['acuracia']:.4f}")
                if m["precisao"] >= 0.70 and m["sensibilidade"] >= 0.65:
                    linhas.append("  → Heurística validada ✅ (nível forte)")
                elif m["precisao"] >= 0.60 and m["sensibilidade"] >= 0.55:
                    linhas.append("  → Heurística aceitável ⚙️")
                else:
                    linhas.append("  → Heurística fraca ❌")

        with open(path_txt, "w", encoding="utf-8") as f:
            f.write("\n".join(linhas))
        print(f"✅ Relatório Nível 2 gerado: {path_txt}")

        # 📈 Atualiza CSV principal com resumo das métricas do Nível 2
        try:
            import pandas as pd
            if not os.path.exists(arq_report):
                print(f"⚠️ Arquivo CSV principal não encontrado: {arq_report}")
                return

            df_report = pd.read_csv(arq_report, encoding="utf-8-sig")
            resumo_n2 = []
            for col, vals in self.resultados.items():
                for v, m in vals.items():
                    resumo_n2.append({
                        "Coluna": col,
                        "Valor": v,
                        "Precisao_N2": m["precisao"],
                        "Sensibilidade_N2": m["sensibilidade"],
                        "Acuracia_N2": m["acuracia"]
                    })

            df_n2 = pd.DataFrame(resumo_n2)
            df_comb = pd.concat([df_report, df_n2], axis=0, ignore_index=True)
            df_comb.to_csv(arq_report, index=False, encoding="utf-8-sig")
            print("📊 Relatório CSV atualizado com métricas do Nível 2.")
        except Exception as e:
            print(f"⚠️ Falha ao integrar métricas do Nível 2 ao CSV: {e}")





def aplicar_reforcos_n2_no_learner(learner: ReflexiveLearnerV5_1, arq_report: str):
    """
    Carrega o CSV com métricas N2 e reforça o estado do learner (N1) para as máscaras
    que atingiram alta precisão/sensibilidade no Nível 2.
    """
    print("\n--- 🧠 Aplicando Reforços Nível 2 (Feedback) ---")
    try:
        # Carrega o CSV que o Nível 2 atualizou (assumindo que ele tem as colunas N2)
        df_report = pd.read_csv(arq_report, encoding="utf-8-sig")
        
        # Filtra apenas as linhas com alta validação do Nível 2 (Critério: N2 Validado)
        df_validado = df_report[
            (df_report['Precisao_N2'] >= 0.70) & 
            (df_report['Sensibilidade_N2'] >= 0.65)
        ]
        
        reforcos_aplicados = 0
        
        for _, row in df_validado.iterrows():
            col = row['Coluna']
            # O 'Valor' no CSV é a máscara que foi validada pelo N2
            mask_id = row['Valor'] 
            
            # 1. Tenta encontrar a entrada da máscara no estado do Nível 1
            if col in learner.state and mask_id in learner.state[col]:
                ent = learner.state[col][mask_id]
                
                # 2. Aplica o reforço (aumenta matches e score)
                # O aumento de 2 em 'matches' é arbitrário, mas suficiente para aumentar o peso.
                ent["matches"] = int(ent.get("matches", 0)) + 2 
                ent["score_medio"] = float(ent.get("score_medio", 0.0)) + 0.1
                reforcos_aplicados += 1
                
        learner.save()
        print(f"✅ {reforcos_aplicados} reforços do Nível 2 aplicados ao estado do learner.")
        
    except Exception as e:
        print(f"⚠️ Falha ao aplicar reforços N2 ao learner: {e}")

# Crie esta nova função, logo acima do seu bloco 'if __name__ == "__main__":'

def treino_orquestrado(epochs: int, learner: ReflexiveLearnerV5_1, df_all: pd.DataFrame, arq_base: str, arq_regras_in: str, pasta: str, arq_report: str):
    """
    Orquestra o ciclo reflexivo Nível 1 (Treino) e Nível 2 (Validação/Reforço) por época.
    """
    global TARGET_COLS # Assumindo TARGET_COLS (A1_RH1 a A1_RH6) é global
    
    for ep in range(1, epochs + 1):
        print("\n" + "#"*40)
        print(f"### ÉPOCA {ep}/{epochs} — INÍCIO DO CICLO REFLEXIVO ###")
        print("#"*40)
        
        # ----------------------------------------------------
        # 1. NÍVEL 1: Treinamento e Predição (1 Época)
        # ----------------------------------------------------
        print(f"\n=== Época {ep}/{epochs} — NÍVEL 1: Treino Autoajustável ===")
        
        # Chamada à nova função de época (você deve adaptar os argumentos)
        try:
            learner, preds = run_one_epoch_nivel1(learner, df_all, TARGET_COLS, epochs, arq_base, arq_regras_in, pasta)
        except Exception as e:
            print(f"❌ Erro Crítico no Nível 1, Parando. Erro: {e}")
            break
            
        # Imprime o resumo do alvo (Fix 2: Unificação)
        print_resumo_alvo(preds, TARGET_COLS) 

        # ----------------------------------------------------
        # 2. NÍVEL 2: Validação Heurística (Interpretação)
        # ----------------------------------------------------
        print(f"\n=== Época {ep}/{epochs} — NÍVEL 2: Validação Contextual ===")
        nivel2 = Nivel2Generator(df_all)
        # Assumimos que o N2 usa o estado atual do learner (máscara consolidada)
        nivel2.avaliar_tudo() 
        
        # Gera o relatório e atualiza o CSV com as métricas N2 (TP, FP, etc.)
        path_report_csv = os.path.join(pasta, arq_report)
        nivel2.gerar_relatorio_textual(os.path.join(pasta, f"regras_nivel2_report_ep{ep}.txt"))
        # O Nível 2 também deve gerar o regras_combinadas_n1_n2.json e atualizar o CSV
        
        # ----------------------------------------------------
        # 3. REFORÇO (Fix 1 e Fix 3)
        # ----------------------------------------------------
        
        # FIX 1: Bloco de injeção segura das regras combinadas (já implementado, mas essencial aqui)
        # Note: Esta é a versão simplificada do Fix 1, pois a injeção programática do Fix 3 é mais importante
        path_combinado = os.path.join(pasta, "regras_combinadas_n1_n2.json")
        try:
            combinado = safe_load_json(path_combinado)
            if combinado and combinado.get("nivel1_mascaras"):
                print("✅ Regras combinadas N1+N2 lidas.")
        except:
            print("⚠️ Falha ao ler regras_combinadas_n1_n2.json")
            
        # FIX 3: Aplica os reforços do Nível 2 no estado do learner (via CSV ou JSON, se adaptado)
        aplicar_reforcos_n2_no_learner(learner, path_report_csv)

        # ----------------------------------------------------
        # 4. Métrica e Checkpoint
        # ----------------------------------------------------
        
        # Calcular taxa de acerto e armazenar (Adaptar ao seu cálculo existente)
        # Use a função que calcula a taxa de acerto total sobre o histórico (se existir)
        acc_total = learner.calcular_taxa_acerto_estimada(df_all) # Exemplo
        
        learner.meta.setdefault("taxa_por_epoca", {})[str(ep)] = acc_total
        print(f"| Ep {ep} | Taxa de Acerto Total = {acc_total*100:.2f}% |")

        # Verifica critério de parada N1 (100% de precisão)
        if learner.meta.get("status_final") == "precisao_maxima":
            print("🎉 Precisão máxima atingida! Encerrando treinamento.")
            break
            
        learner.save()
        print(f"### ÉPOCA {ep}/{epochs} — FIM DO CICLO. Salvando Checkpoint. ###")
        
# -----------------------------
# CLI
# -----------------------------
if __name__ == "__main__":
    print("=== Aprendiz de Regras Nível 1 v5.1 Reflexivo Contextual (COM RECUPERAÇÃO) ===")
    print(f"Regras: {ARQ_REGRAS_IN}")
    print(f"Base  : {ARQ_BASE}")
    try:
        e = input(f"Épocas (ENTER={EPOCHS}): ").strip()
        epochs = int(e) if e else EPOCHS
    except Exception:
        epochs = EPOCHS
    try:
        t = input("Concurso alvo para validação (ENTER=último): ").strip()
        alvo = int(t) if t else None
    except Exception:
        alvo = None
    run_v5_1_autoajustavel(epochs, alvo)


