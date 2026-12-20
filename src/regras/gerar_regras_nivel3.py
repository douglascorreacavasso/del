# gerar_regras_nivel3_auto.py  (VERSÃO ATUALIZADA - conta TODOS OS VALORES por coluna)
import pandas as pd
import numpy as np
import json
import os
from datetime import datetime
from collections import Counter, defaultdict

# ============================
# CONFIGURAÇÃO / PATHS
# ============================
ARQUIVO_BASE = "Dados_mega_formulas/TESTES_AGRUPAMENTO.xlsx"
ABA = "Dados_Completos"
JANELA = 9                  # número de linhas anteriores a considerar (n-9 .. n-1)
MIN_AMOSTRAS = 3            # mínimo de janelas por valor para criar perfil
K_SIGMA = 1.0

DIRETORIO_SAIDA = os.path.dirname(ARQUIVO_BASE) or "."
SAIDA_JSON = os.path.join(DIRETORIO_SAIDA, "regras_nivel3_auto.json")
SAIDA_CSV = os.path.join(DIRETORIO_SAIDA, "regras_nivel3_auto.csv")
SAIDA_EXCEL = os.path.join(DIRETORIO_SAIDA, "regras_nivel3_auto_detalhado.xlsx")

# ============================
# VARIÁVEIS DE CONTEXTO (usadas na janela)
# Ajuste se nomes na planilha divergirem
# ============================
VARIAVEIS_CONTEXTO = [
    "FaseDaLua", "IdadeDaLua", "DistanciaLua_km", "PercentualIluminado",
    "SignoSolar", "ElementoZodiacal", "DiaDaSemana", "Mes", "ΔDias",
    "Valor_Acumulado", "Valor_Arrecadado",
    "Concurso_Mod7", "Concurso_Mod14", "Concurso_Mod28",
    "ParidadeDoDia", "ParidadeDaSemana"
]

# ============================
# AUXILIARES
# ============================
def traduz_simbolico(var, media, desvio, moda=None):
    """Tradução simples para contexto simbólico (pode expandir conforme quiser)."""
    if var == "DistanciaLua_km":
        if media is None: return moda
        if media < 390000: return "perigeu (Lua próxima)"
        if media > 405000: return "apogeu (Lua distante)"
        return "zona média (estável)"
    if var == "PercentualIluminado":
        if media is None: return moda
        if media > 90: return "Lua Cheia"
        if media < 10: return "Lua Nova"
        if 45 <= media <= 70: return "fase intermediária"
        return "iluminação média"
    if var == "ΔDias":
        if media is None: return moda
        if media < 4: return "intervalo curto"
        if 4 <= media <= 6: return "intervalo médio"
        return "intervalo longo"
    if var in ("Valor_Acumulado", "Valor_Arrecadado"):
        if media is None: return moda
        return "alto" if media > 40000000 else "médio/baixo"
    if moda is not None:
        return moda
    return "valor médio"

def peso_confiança(n_windows):
    return round(min(1.0, n_windows / 50), 2)

# ============================
# FUNÇÃO QUE PROCESSA UMA JANELA (i-JANELA .. i-1)
# Agora conta TODOS os valores únicos da coluna alvo dentro da janela
# ============================
def extrair_features_da_janela(window_df, target_col, all_values_col):
    feat = {}
    # counts por valor (mapa valor -> count na janela)
    counts = {}
    # para estabilidade de tipo, normaliza valores numéricos em floats
    for v in all_values_col:
        # Compare com igualdade; lidar com NaNs:
        counts[str(v)] = int((window_df[target_col] == v).sum())

    feat["counts_by_value"] = counts
    # derived: quantidade de valores distintos presentes na janela
    feat["distinct_values_in_window"] = int(sum(1 for c in counts.values() if c > 0))
    # top frequent values in the window (value, count) (top 5)
    ctr = Counter({v: c for v, c in counts.items() if c > 0})
    feat["top_values_window"] = ctr.most_common(5)

    # last-2 pattern (for sequencing/alterna)
    last2 = window_df[target_col].iloc[-2:].tolist() if len(window_df) >= 2 else []
    feat["last2"] = last2

    # now for each context var compute summary on window
    numeric_stats = {}
    categorical_modes = {}
    for var in VARIAVEIS_CONTEXTO:
        if var not in window_df.columns:
            continue
        s = window_df[var].dropna()
        if s.empty:
            continue
        if pd.api.types.is_numeric_dtype(s):
            m = float(s.mean())
            sd = float(s.std(ddof=0)) if len(s) > 1 else 0.0
            numeric_stats[var] = {"mean": round(m, 3), "std": round(sd, 3)}
        else:
            mode = None
            mo = s.mode()
            if not mo.empty:
                mode = mo.iloc[0]
            categorical_modes[var] = mode
    feat["numeric_stats"] = numeric_stats
    feat["categorical_modes"] = categorical_modes

    # simple trend indicator: mean/std of the target column inside window
    if pd.api.types.is_numeric_dtype(window_df[target_col]):
        feat["window_mean_targetcol"] = float(window_df[target_col].mean())
        feat["window_std_targetcol"] = float(window_df[target_col].std(ddof=0) if len(window_df[target_col])>1 else 0.0)
    else:
        feat["window_mean_targetcol"] = None
        feat["window_std_targetcol"] = None
    return feat

# ============================
# AGREGADOR POR VALOR
# ============================
def agregar_perfis_por_valor(list_of_feats, all_values_col):
    """
    Recebe lista de dicionários (features por janela), retorna perfil agregado.
    Agora agrega contagens para TODOS os valores (média e proporção de janelas onde aparecem).
    """
    n = len(list_of_feats)
    agg = {"n_windows": n}
    # aggregate counts_by_value: build per-value lists
    per_value_lists = {str(v): [] for v in all_values_col}
    for f in list_of_feats:
        for v_str, c in f["counts_by_value"].items():
            per_value_lists.setdefault(v_str, []).append(int(c))
    # compute metrics per value
    agg["values_stats"] = {}
    for v_str, counts in per_value_lists.items():
        if len(counts) == 0:
            continue
        arr = np.array(counts)
        mean_count = float(np.mean(arr))
        prop_present = float(np.mean([1 if x>0 else 0 for x in arr]))  # proporção de janelas onde apareceu >=1
        prop_ge3 = float(np.mean([1 if x>=3 else 0 for x in arr]))    # proporção janelas com count>=3
        agg["values_stats"][v_str] = {
            "mean_count_in_window": round(mean_count, 3),
            "prop_present": round(prop_present, 3),
            "prop_ge_3": round(prop_ge3, 3)
        }

    # aggregate other numeric stats (mean of window-means)
    numeric_vars = {}
    for f in list_of_feats:
        for var, stats in f["numeric_stats"].items():
            numeric_vars.setdefault(var, []).append(stats["mean"])
    agg["stats_by_var"] = {}
    for var, means in numeric_vars.items():
        means_arr = np.array(means)
        mean_of_means = float(np.mean(means_arr))
        std_of_means = float(np.std(means_arr, ddof=0)) if len(means_arr)>1 else 0.0
        faixa = [round(mean_of_means - K_SIGMA * std_of_means, 3), round(mean_of_means + K_SIGMA * std_of_means, 3)]
        agg["stats_by_var"][var] = {
            "mean_of_window_means": round(mean_of_means, 3),
            "std_of_window_means": round(std_of_means, 3),
            "faixa": faixa,
            "simbolico": traduz_simbolico(var, mean_of_means, std_of_means)
        }
    # aggregate categorical modes
    cat_vars = {}
    for f in list_of_feats:
        for var, mode in f["categorical_modes"].items():
            cat_vars.setdefault(var, []).append(mode)
    agg["modes_by_var"] = {}
    for var, modes in cat_vars.items():
        modes_clean = [m for m in modes if m is not None]
        overall = None
        if modes_clean:
            overall = Counter(modes_clean).most_common(1)[0][0]
        agg["modes_by_var"][var] = overall

    agg["peso_confiança"] = peso_confiança(n)
    return agg

# ============================
# FUNÇÃO PRINCIPAL (gera perfis NÍVEL 3 para todos valores/colunas)
# ============================
def gerar_regras_nivel3_auto(df):
    resultado = {}
    resumo_linhas = []

    colunas_RH = [c for c in df.columns if c.startswith("A1_RH")]
    if not colunas_RH:
        raise ValueError("Nenhuma coluna A1_RH encontrada na planilha.")

    for col in colunas_RH:
        print(f"Processando coluna {col} ...")
        # detecta todos os valores únicos atuais na coluna (mantém a ordem)
        all_values = sorted(df[col].dropna().unique(), key=lambda x: (float(x) if pd.api.types.is_numeric_dtype(pd.Series([x])) else str(x)))
        resultado[col] = {}
        for val in all_values:
            # indices onde col == val e há janela anterior completa (i >= JANELA)
            indices = df.index[(df[col] == val) & (df.index >= JANELA)].tolist()
            if not indices:
                continue
            feats = []
            for i in indices:
                window_df = df.iloc[i - JANELA:i].reset_index(drop=True)
                if len(window_df) < JANELA:
                    continue
                f = extrair_features_da_janela(window_df, col, all_values)
                feats.append(f)
            if len(feats) < MIN_AMOSTRAS:
                continue
            agg = agregar_perfis_por_valor(feats, all_values)
            # interpretação heurística simples
            interp = []
            # verificar se o próprio valor é frequentemente presente nas janelas anteriores
            val_str = str(val)
            vs = agg["values_stats"].get(val_str, {})
            if vs:
                if vs["prop_ge_3"] >= 0.4:
                    interp.append("forte recorrência do mesmo valor nas janelas anteriores (prop_ge_3 >= 0.4)")
                elif vs["prop_present"] >= 0.5:
                    interp.append("valor aparece frequentemente na janela anterior (prop_present >= 0.5)")
            # checar proximidade com padrões clássicos (opcional)
            if agg.get("values_stats", {}).get(str(-5.5), {}).get("prop_present", 0) >= 0.4:
                interp.append("janela tem presença relevante de -5.5")
            if agg.get("values_stats", {}).get(str(-6.5), {}).get("prop_present", 0) >= 0.4:
                interp.append("janela tem presença relevante de -6.5")
            if not interp:
                interp.append("padrão pouco consistente / mistura de cenários")

            perfil_final = {
                "valor": float(val) if isinstance(val, (int, float, np.number)) else val,
                "n_windows": agg["n_windows"],
                "peso_confiança": agg["peso_confiança"],
                "values_stats": agg["values_stats"],   # métricas por cada valor possível
                "stats_by_var": agg["stats_by_var"],
                "modes_by_var": agg["modes_by_var"],
                "interpretacao": "; ".join(interp)
            }
            resultado[col][str(val)] = perfil_final

            resumo_linhas.append({
                "Coluna": col,
                "Valor": val,
                "N_windows": perfil_final["n_windows"],
                "Peso_conf": perfil_final["peso_confiança"],
                "Prop_present_self": perfil_final["values_stats"].get(str(val), {}).get("prop_present"),
                "Prop_ge3_self": perfil_final["values_stats"].get(str(val), {}).get("prop_ge_3"),
                "Avg_count_-5.5": perfil_final["values_stats"].get(str(-5.5), {}).get("mean_count_in_window"),
                "Avg_count_-6.5": perfil_final["values_stats"].get(str(-6.5), {}).get("mean_count_in_window"),
                "Interpretacao": perfil_final["interpretacao"]
            })

    return resultado, pd.DataFrame(resumo_linhas)

# ============================
# SALVAR SAÍDAS
# ============================
def salvar_resultados(regras, df_resumo):
    meta = {
        "gerado_em": datetime.now().isoformat(),
        "fonte": f"{ARQUIVO_BASE}::{ABA}",
        "descricao": "Perfis Nível 3 automáticos (janela n-9..n-1) - VERSÃO com contagem de TODOS os valores por coluna"
    }
    output = {"meta": meta, "regras_nivel3": regras}
    if DIRETORIO_SAIDA and not os.path.exists(DIRETORIO_SAIDA):
        os.makedirs(DIRETORIO_SAIDA, exist_ok=True)
    with open(SAIDA_JSON, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    df_resumo.to_csv(SAIDA_CSV, index=False, encoding="utf-8-sig")
    # Excel detalhado (uma sheet por coluna)
    try:
        with pd.ExcelWriter(SAIDA_EXCEL, engine="openpyxl") as writer:
            df_resumo.to_excel(writer, sheet_name="Resumo", index=False)
            for col, dict_vals in regras.items():
                rows = []
                for val, perfil in dict_vals.items():
                    row = {"Valor": val, "N_windows": perfil["n_windows"], "Peso_conf": perfil["peso_confiança"], "Interpretacao": perfil["interpretacao"]}
                    # adicionar até 6 valores de exemplo das values_stats (as chaves são strings)
                    count = 0
                    for k, v in list(perfil.get("values_stats", {}).items())[:6]:
                        row[f"val_{k}_meancnt"] = perfil["values_stats"][str(k)]["mean_count_in_window"]
                        row[f"val_{k}_prop"] = perfil["values_stats"][str(k)]["prop_present"]
                        count += 1
                    rows.append(row)
                if rows:
                    # limitar nome da sheet a 31 chars
                    sheet = col[:31]
                    pd.DataFrame(rows).to_excel(writer, sheet_name=sheet, index=False)
    except Exception as e:
        print("Aviso: falha ao salvar Excel detalhado:", e)

    print(f"\n✅ Nível 3 (todos os valores) gerado e salvo em:\n - {SAIDA_JSON}\n - {SAIDA_CSV}\n - {SAIDA_EXCEL} (opcional)")

# ============================
# MAIN
# ============================
def main():
    if not os.path.exists(ARQUIVO_BASE):
        raise FileNotFoundError(f"Arquivo {ARQUIVO_BASE} não encontrado.")
    df = pd.read_excel(ARQUIVO_BASE, sheet_name=ABA)
    df = df.reset_index(drop=True)
    regras, df_resumo = gerar_regras_nivel3_auto(df)
    salvar_resultados(regras, df_resumo)

if __name__ == "__main__":
    main()
