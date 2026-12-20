# Machine_Learning_gerar_auto_hipoteses.py

import pandas as pd
import numpy as np
import os
import logging
import json
import joblib  # Para carregar modelos

# --- Configurações de Logging ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")

# --- Paths ---
ARQUIVO_DADOS_PROCESSADOS = os.path.join("dados_processados", "dados_final.pkl")
PASTA_MODELOS = "modelos"
PASTA_SAIDA = "hipoteses"
ARQUIVO_HIPOTESES_JSON = os.path.join(PASTA_SAIDA, "hipotese_jogos.json")

os.makedirs(PASTA_SAIDA, exist_ok=True)

# --- NOVAS Funções para salvar e carregar hipóteses em JSON ---

def carregar_hipoteses_existentes():
    if os.path.exists(ARQUIVO_HIPOTESES_JSON):
        try:
            with open(ARQUIVO_HIPOTESES_JSON, 'r', encoding='utf-8') as f:
                return json.load(f)
        except json.JSONDecodeError:
            logging.warning("⚠️ JSON corrompido. Inicializando hipóteses com lista vazia.")
            return []
    return []

def salvar_hipotese_json(hipotese_dict):
    """Adiciona uma nova hipótese ao arquivo JSON."""
    todas_hipoteses = carregar_hipoteses_existentes()
    todas_hipoteses.append(hipotese_dict)
    with open(ARQUIVO_HIPOTESES_JSON, 'w', encoding='utf-8') as f:
        json.dump(todas_hipoteses, f, indent=4, ensure_ascii=False)
    logging.info(f"➕ Hipótese salva: {hipotese_dict.get('descricao', '[sem descrição]')}")

# --- Carregamento de modelos e dados ---

def carregar_modelos_classificacao():
    rf_model = gb_model = None
    try:
        rf_model = joblib.load(os.path.join(PASTA_MODELOS, "RandomForest.pkl"))
        gb_model = joblib.load(os.path.join(PASTA_MODELOS, "GradientBoosting.pkl"))
        logging.info("✔️ Modelos Random Forest e Gradient Boosting carregados.")
    except Exception as e:
        logging.error(f"❌ Erro ao carregar modelos: {e}")
    return rf_model, gb_model

def carregar_dados_processados():
    if not os.path.exists(ARQUIVO_DADOS_PROCESSADOS):
        logging.error(f"❌ Arquivo de dados não encontrado: {ARQUIVO_DADOS_PROCESSADOS}")
        return None
    df = pd.read_pickle(ARQUIVO_DADOS_PROCESSADOS)
    logging.info(f"✔️ Dados carregados: {df.shape}")
    return df

# --- Feature Engineering ---

def gerar_novas_features_combinatorias(df, modelos_classificacao):
    logging.info("⚙️ Gerando novas features combinatórias...")
    rf_model, gb_model = modelos_classificacao
    important_features = set()
    ignorar = ["Resultado", "Alvo", "Concurso", "N1", "N2", "N3", "N4", "N5", "N6"]

    for model in [rf_model, gb_model]:
        if model and hasattr(model, 'feature_importances_'):
            features = model.feature_names_in_ if hasattr(model, 'feature_names_in_') else df.drop(columns=ignorar, errors="ignore").select_dtypes(include=np.number).columns
            importancias = model.feature_importances_
            sorted_feats = sorted(zip(features, importancias), key=lambda x: x[1], reverse=True)
            for feat, score in sorted_feats:
                if score > 0.005:
                    important_features.add(feat)

    if not important_features:
        logging.warning("⚠️ Nenhuma feature importante encontrada.")
        return df, []

    new_features = []
    df_temp = df.copy()
    features_num = [f for f in important_features if pd.api.types.is_numeric_dtype(df[f])]

    for i, f1 in enumerate(features_num):
        for j in range(i+1, len(features_num)):
            f2 = features_num[j]
            df_temp[f"{f1}_x_{f2}"] = df[f1] * df[f2]
            new_features.append(f"{f1}_x_{f2}")

    for i, f1 in enumerate(features_num):
        for j, f2 in enumerate(features_num):
            if i != j:
                df_temp[f"{f1}_div_{f2}"] = np.where(df[f2] != 0, df[f1] / df[f2], df[f1] / 1e-6)
                new_features.append(f"{f1}_div_{f2}")

    for f in features_num:
        df_temp[f"log_{f}"] = np.log1p(df[f].apply(lambda x: max(0, x)))
        new_features.append(f"log_{f}")

    logging.info(f"✅ {len(new_features)} novas features criadas.")
    return df_temp, new_features

# --- Regras básicas (mini-hipóteses) ---

def gerar_regras_basicas_hipoteses(df):
    logging.info("🔬 Gerando mini-hipóteses básicas...")
    if 'Alvo' not in df.columns:
        df['Alvo'] = (df['Soma_Total'] > df['Soma_Total'].mean()).astype(int)

    if df['Alvo'].nunique() < 2:
        logging.warning("⚠️ Alvo não tem variação. Abortando.")
        return

    if 'Soma_Total' in df.columns and 'Qtd_Pares' in df.columns:
        soma_q1 = df['Soma_Total'].quantile(0.25)
        soma_q3 = df['Soma_Total'].quantile(0.75)
        qtd_q1 = df['Qtd_Pares'].quantile(0.25)
        qtd_q3 = df['Qtd_Pares'].quantile(0.75)

        regras = [
            {
                "cond": (df['Soma_Total'] >= soma_q3) & (df['Qtd_Pares'] <= qtd_q1),
                "desc": f"Soma_Total >= {soma_q3:.2f} e Qtd_Pares <= {qtd_q1:.2f}"
            },
            {
                "cond": (df['Soma_Total'] <= soma_q1) & (df['Qtd_Pares'] >= qtd_q3),
                "desc": f"Soma_Total <= {soma_q1:.2f} e Qtd_Pares >= {qtd_q3:.2f}"
            }
        ]

        for r in regras:
            if r["cond"].any():
                chance = df.loc[r["cond"], 'Alvo'].mean() * 100
                hipotese = {
                    "descricao": f"Se {r['desc']}, então chance de Alvo=1 é {chance:.2f}%",
                    "regras_json": {
                        "tipo": "regra_condicional",
                        "condicoes": r["desc"],
                        "probabilidade": chance / 100
                    },
                    "data_criacao": pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S'),
                    "score_confianca": 0.6,
                    "status": "gerada"
                }
                salvar_hipotese_json(hipotese)

# --- Função principal ---

def main():
    logging.info("="*70)
    logging.info("🧠 Etapa V4.1: Geração/Auto-Investigação de Hipóteses")
    logging.info("="*70)

    df = carregar_dados_processados()
    if df is None:
        return

    rf, gb = carregar_modelos_classificacao()
    modelos = (rf, gb)

    df_com_features, novas_feats = gerar_novas_features_combinatorias(df.copy(), modelos)
    if novas_feats:
        salvar_hipotese_json({
            "descricao": f"Geradas {len(novas_feats)} novas features combinatórias com base nos modelos.",
            "regras_json": {
                "tipo": "feature_engineering",
                "features_geradas": novas_feats
            },
            "data_criacao": pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S'),
            "score_confianca": 0.5,
            "status": "gerada"
        })

    gerar_regras_basicas_hipoteses(df_com_features)

    logging.info("✅ Etapa de geração de hipóteses concluída.")
    logging.info("="*70)

if __name__ == "__main__":
    main()
