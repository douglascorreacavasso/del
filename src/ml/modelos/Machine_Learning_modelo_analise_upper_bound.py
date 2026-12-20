# Analise_Comparativa_de_Modelos_v3.py
# Este código foi atualizado para utilizar um pipeline de classificação multilabel
# com LightGBM, calibração de probabilidade e thresholds dinâmicos,
# incorporando a verbosidade e o formato de log do código original do usuário,
# e adicionando uma análise profunda de feature importance e um teste de impacto.

import pandas as pd
import numpy as np
import os
import logging
from sklearn.model_selection import train_test_split
from sklearn.multioutput import MultiOutputClassifier
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import classification_report, accuracy_score
from lightgbm import LGBMClassifier
import joblib
from sklearn.inspection import permutation_importance
from sklearn.preprocessing import LabelEncoder
from sklearn.feature_selection import VarianceThreshold
import matplotlib.pyplot as plt
import seaborn as sns

# Configurações de logging
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

# Paths
ARQUIVO_ENTRADA = os.path.join("dados_processados", "dados_final.pkl")
PASTA_MODELOS = "modelos_comparativos"  # Pasta para os modelos comparativos
os.makedirs(PASTA_MODELOS, exist_ok=True)
VERSAO = "v14_analise_profunda" # Versão com análise de feature importance aprofundada

def carregar_dados():
    """
    Carrega o DataFrame de dados processados.
    """
    if not os.path.exists(ARQUIVO_ENTRADA):
        logging.error(f"❌ Arquivo não encontrado: {ARQUIVO_ENTRADA}")
        return None
    df = pd.read_pickle(ARQUIVO_ENTRADA)
    logging.info(f"✔️ Dados carregados: {df.shape[0]} linhas, {df.shape[1]} colunas.")
    return df


def expandir_coluna_lista(features_df, col):
    """
    Recebe uma coluna com listas e quebra em múltiplas colunas numéricas:
      Coluna original: [2,3,4]  --> cria: col_0=2, col_1=3, col_2=4
    Se a lista for menor, completa com 0.
    """
    max_len = features_df[col].map(lambda x: len(x) if isinstance(x, list) else 1).max()
    
    expanded_data = {}
    for i in range(max_len):
        new_col = f"{col}_{i}"
        
        expanded_data[new_col] = features_df[col].apply(
            lambda x: x[i] if (isinstance(x, list) and len(x) > i) else (x if i == 0 and not isinstance(x, list) else 0)
        )
    
    expanded_df = pd.DataFrame(expanded_data, index=features_df.index)
    
    expanded_df = expanded_df.apply(lambda col: pd.to_numeric(col, errors='coerce').fillna(0))
    
    features_df.drop(columns=[col], inplace=True)
    return features_df.join(expanded_df)


def quebrar_valor_em_niveis(valor, niveis=10, base=10, limite_max=1e6):
    """
    Quebra um valor muito grande ou infinito em subvalores por níveis, mantendo o sinal.
    Retorna uma tupla (sinal, lista_com_valores_de_nivel).
    """
    if np.isinf(valor) or abs(valor) > limite_max:
        sinal = 0 if valor >= 0 else 1
        valor_abs = abs(valor)
        subvalores = []
        for i in range(niveis):
            nivel_val = (valor_abs / (base ** i)) % base
            subvalores.append(nivel_val)
        return sinal, subvalores
    else:
        sinal = 0 if valor >= 0 else 1
        return sinal, [valor] + [0] * (niveis - 1)


def aplicar_quebra_em_coluna(df, coluna, niveis=10, base=10, limite_max=1e6):
    """
    Aplica a função de quebra de valores em uma coluna do DataFrame,
    criando novas colunas para os níveis e o sinal. Retorna um novo DataFrame.
    """
    processed_values = [quebrar_valor_em_niveis(val, niveis, base, limite_max) for val in df[coluna]]
    
    sinais = [item[0] for item in processed_values]
    niveis_vals = [item[1] for item in processed_values]
    
    new_cols_dict = {f"{coluna}_sinal": sinais}
    for i in range(niveis):
        new_cols_dict[f"{coluna}_nivel_{i+1}"] = [nv[i] for nv in niveis_vals]

    df_result = df.drop(columns=[coluna], inplace=False)
    df_new_features = pd.DataFrame(new_cols_dict, index=df.index)
    
    return pd.concat([df_result, df_new_features], axis=1)


def converter_colunas_categoricas(df):
    """
    Converte colunas com dtype 'object' ou 'category' para numéricas
    usando pd.to_numeric ou LabelEncoder.
    """
    df_convertido = df.copy()
    le = LabelEncoder()
    for col in df_convertido.columns:
        if df_convertido[col].dtype == "object" or str(df_convertido[col].dtype).startswith("category"):
            logging.info(f"🔄 Convertendo coluna '{col}' (tipo: {df_convertido[col].dtype})")
            try:
                # Tenta converter diretamente para numérico
                df_convertido[col] = pd.to_numeric(df_convertido[col])
            except (ValueError, TypeError):
                # Se falhar, usa LabelEncoder para converter categorias em inteiros
                df_convertido[col] = le.fit_transform(df_convertido[col].astype(str))
    return df_convertido


def preparar_dados(df):
    """
    Prepara os dados para treino e teste, removendo colunas indesejadas e pré-processando.
    Esta função retorna o DataFrame pronto para ser utilizado pelo pipeline ou modelo.
    
    ATENÇÃO: Este pipeline foi alterado para criar um alvo multilabel, que é um
    DataFrame com colunas binárias para cada número possível.
    """
    df_prepared = df.copy()

    # 1. Definir o alvo multilabel.
    logging.info("✔️ Criando alvo multilabel (one-hot encoding dos números sorteados).")
    
    num_max_bola = 60
    colunas_numeros_sorteados = ['N1', 'N2', 'N3', 'N4', 'N5', 'N6']
    
    y_multilabel = pd.DataFrame(0, index=df_prepared.index, columns=[f'Alvo_{i}' for i in range(1, num_max_bola + 1)])
    
    for _, row in df_prepared.iterrows():
        numeros = row[colunas_numeros_sorteados].values
        for num in numeros:
            if pd.notna(num) and 1 <= num <= num_max_bola:
                y_multilabel.loc[row.name, f'Alvo_{int(num)}'] = 1

    # Remover colunas que são a base do alvo para evitar vazamento de dados
    cols_to_drop_pre = ['Concurso', 'Data', 'Soma_Total', 'Resultado'] + colunas_numeros_sorteados
    features_df = df_prepared.drop(columns=[col for col in cols_to_drop_pre if col in df_prepared.columns], errors='ignore').copy()
    
    # 2. Pré-processamento das features
    
    # 2.1. Lidar com colunas que contêm listas
    list_cols = [col for col in features_df.columns if features_df[col].apply(lambda x: isinstance(x, list)).any()]
    for col in list_cols:
        features_df = expandir_coluna_lista(features_df, col)

    # 2.2. Lidar com valores extremos em colunas numéricas
    limite_max_extremo = 1e6
    numeric_cols = features_df.select_dtypes(include=np.number).columns.tolist()
    for col in numeric_cols:
        if np.isinf(features_df[col]).any() or (features_df[col] > limite_max_extremo).any() or (features_df[col] < -limite_max_extremo).any():
            df_with_new_features = aplicar_quebra_em_coluna(features_df[[col]], col, limite_max=limite_max_extremo)
            features_df = features_df.drop(columns=[col]).join(df_with_new_features)

    # 2.3. Conversão de tipos: Garantir que todas as features sejam numéricas
    X_completo = converter_colunas_categoricas(features_df)
    
    # --- NOVO: Tratamento de NaNs e Infinitos ---
    X_completo.replace([np.inf, -np.inf], np.nan, inplace=True)
    X_completo.fillna(0, inplace=True)

    # --- NOVO: Remoção de colunas com variância zero (constantes) ---
    logging.info("⚙️ Verificando e removendo colunas com variância zero...")
    selector = VarianceThreshold(threshold=0.0) # threshold=0.0 remove colunas totalmente constantes
    
    try:
        X_completo_transformed = selector.fit_transform(X_completo)
        features_idx = selector.get_support(indices=True)
        feature_names = X_completo.columns[features_idx]
        X_completo = pd.DataFrame(X_completo_transformed, columns=feature_names, index=X_completo.index)
        logging.info(f"✔️ Removidas colunas com variância zero. Novas features shape: {X_completo.shape}")
    except ValueError as e:
        logging.error(f"❌ Erro ao aplicar VarianceThreshold: {e}")
    
    logging.info(f"✔️ Dados pré-processados. Features shape: {X_completo.shape}, Alvo shape: {y_multilabel.shape}")
    return X_completo, y_multilabel


def treinar_modelo_lgbm(X_train, y_train, nome_modelo):
    """
    Treina o modelo LightGBM calibrado para classificação multilabel.
    """
    logging.info(f"\n--- Treinando {nome_modelo} ---")
    
    # Modelo base LightGBM com parâmetros ajustados
    lgbm = LGBMClassifier(
        n_estimators=300,
        learning_rate=0.05,
        max_depth=-1,
        subsample=0.8,
        colsample_bytree=0.8,
        n_jobs=-1,
        random_state=42,
        class_weight='balanced',
    )

    # Calibração por probabilidade (Platt)
    calibrated = CalibratedClassifierCV(lgbm, method='sigmoid', cv=3)

    # MultiOutput para lidar com múltiplos alvos
    model = MultiOutputClassifier(calibrated, n_jobs=-1)
    
    try:
        model.fit(X_train, y_train)
        logging.info(f"✅ {nome_modelo} treinado com sucesso.")
        salvar_modelo(model, nome_modelo)
        return model
    except Exception as e:
        logging.error(f"❌ Erro ao treinar {nome_modelo}: {e}")
        return None

def salvar_relatorio_classificacao(report, filename):
    """
    Salva o relatório de classificação em um arquivo de texto.
    """
    try:
        with open(filename, "w", encoding="utf-8") as f:
            f.write(report)
        logging.info(f"💾 Relatório de classificação salvo em: {filename}")
    except IOError as e:
        logging.error(f"❌ Erro ao salvar o relatório de classificação: {e}")


def salvar_permutation_importance(importances, filename):
    """
    Salva os resultados do Permutation Importance em um arquivo de texto.
    """
    try:
        with open(filename, "w", encoding="utf-8") as f:
            f.write("--- Análise de Permutation Importance (Primeiro Alvo) ---\n")
            f.write("Top 20 features mais importantes:\n")
            for feature, importance in importances:
                f.write(f"{feature}: {importance:.4f}\n")
        logging.info(f"💾 Análise de Permutation Importance salva em: {filename}")
    except IOError as e:
        logging.error(f"❌ Erro ao salvar o Permutation Importance: {e}")


def analisar_importancia(modelo, X_test, y_test, nome_modelo):
    """
    Analisa e exibe as 20 features mais importantes do modelo, se disponíveis,
    usando Permutation Importance.
    """
    logging.info(f"\n--- Análise de Permutation Importance para {nome_modelo} ---")
    try:
        first_estimator = modelo.estimators_[0].estimator_
        first_target = y_test.iloc[:, 0]
        
        if hasattr(first_estimator, 'fit'):
            result = permutation_importance(first_estimator, X_test, first_target, n_repeats=5, random_state=42)
            sorted_idx = result.importances_mean.argsort()[::-1]
            
            importances = []
            for i in sorted_idx:
                importances.append((X_test.columns[i], result.importances_mean[i]))
            
            logging.info("🌟 Top 20 features mais importantes:")
            for feature, importance in importances[:20]:
                logging.info(f"{feature}: {importance:.4f}")
            
            importance_path = os.path.join(PASTA_MODELOS, f"{nome_modelo}_importance.txt")
            salvar_permutation_importance(importances, importance_path)

    except Exception as e:
        logging.error(f"❌ Erro na análise de Permutation Importance: {e}")


def avaliar_modelo_lgbm(modelo, X_test, y_test, nome_modelo):
    """
    Avalia o modelo com thresholds dinâmicos por coluna e salva os resultados.
    A ideia é prever os 6 números com maior probabilidade para cada concurso.
    """
    if modelo is None:
        logging.error("❌ Modelo não foi treinado. Impossível avaliar.")
        return

    logging.info("\n📊 Avaliando modelo com thresholds dinâmicos...")
    
    probs = modelo.predict_proba(X_test)  # Lista de 60 matrizes de probabilidade

    y_pred = pd.DataFrame(0, index=X_test.index, columns=y_test.columns)

    num_previsoes = 6
    
    for i in range(y_test.shape[0]):
        linha_probs = [p[i][1] for p in probs]
        top_n_indices = np.argsort(linha_probs)[-num_previsoes:]
        
        for idx in top_n_indices:
            y_pred.iloc[i, idx] = 1

    logging.info(f"\nRelatório de Classificação para {nome_modelo}:\n")
    report = classification_report(y_test, y_pred, zero_division=0)
    print(report)
    
    relatorio_path = os.path.join(PASTA_MODELOS, f"{nome_modelo}_relatorio.txt")
    salvar_relatorio_classificacao(report, relatorio_path)

    exact_accuracy = (y_test.values == y_pred.values).all(axis=1).mean()
    logging.info(f"➡️ Acurácia Exata (previsão das 6 de 6 corretas): {exact_accuracy:.4f}")
    
    samples_avg_precision = (y_pred & y_test).sum().sum() / y_pred.sum().sum() if y_pred.sum().sum() > 0 else 0
    samples_avg_recall = (y_pred & y_test).sum().sum() / y_test.sum().sum() if y_test.sum().sum() > 0 else 0
    samples_avg_f1 = (2 * samples_avg_precision * samples_avg_recall) / (samples_avg_precision + samples_avg_recall) if (samples_avg_precision + samples_avg_recall) > 0 else 0
    logging.info(f"➡️ Samples Average (Manual): Precision={samples_avg_precision:.2f}, Recall={samples_avg_recall:.2f}, F1-score={samples_avg_f1:.2f}")


def salvar_modelo(modelo, nome_modelo):
    """
    Salva o modelo treinado em um arquivo .pkl.
    """
    caminho_modelo = os.path.join(PASTA_MODELOS, f"{nome_modelo}.pkl")
    joblib.dump(modelo, caminho_modelo)
    logging.info(f"💾 Modelo salvo: {caminho_modelo}")


def analisar_profundamente_modelo(modelo_multilabel, X_train, y_train, X_test, y_test, nome_modelo):
    """
    Realiza uma análise aprofundada da importância das features e o impacto da feature dominante.
    Inclui plot de gráfico e re-treinamento de um modelo simplificado para comparação.
    """
    logging.info(f"\n--- Análise Profunda das Features para {nome_modelo} ---")

    # 1. Obter e exibir a importância das features do primeiro estimador
    try:
        first_estimator = modelo_multilabel.estimators_[0].estimator_
        if hasattr(first_estimator, 'feature_importances_'):
            feat_importance = pd.DataFrame({
                'feature': X_test.columns,
                'importance': first_estimator.feature_importances_
            }).sort_values(by='importance', ascending=False)
            
            logging.info("\nTop 20 Features por importância (intrínseca do modelo):")
            for _, row in feat_importance.head(20).iterrows():
                logging.info(f"{row['feature']}: {row['importance']:.4f}")
            
            # 2. Plotar gráfico de barras da importância
            plt.figure(figsize=(12, 8))
            sns.barplot(x='importance', y='feature', data=feat_importance.head(20), palette='viridis')
            plt.title('Top 20 Importância das Features', fontsize=16)
            plt.xlabel('Importância (Feature Importance)', fontsize=12)
            plt.ylabel('Feature', fontsize=12)
            plt.tight_layout()
            
            plot_path = os.path.join(PASTA_MODELOS, f"{nome_modelo}_feature_importance.png")
            plt.savefig(plot_path)
            logging.info(f"💾 Gráfico de importância das features salvo em: {plot_path}")
            
            # 3. Testar remover a feature dominante
            feature_dominante = feat_importance.iloc[0]['feature']
            if feature_dominante in X_test.columns:
                logging.info(f"\nTeste: Treinando um modelo simples sem a feature dominante '{feature_dominante}' para comparação...")
                
                # Para simplificar a análise e evitar a complexidade do MultiOutputClassifier neste passo,
                # vamos treinar um modelo simples usando apenas o primeiro alvo.
                X_sem_dominante_train = X_train.drop(columns=[feature_dominante])
                X_sem_dominante_test = X_test.drop(columns=[feature_dominante])
                y_train_simples = y_train.iloc[:, 0]
                y_test_simples = y_test.iloc[:, 0]

                model_sem_dominante = LGBMClassifier(n_estimators=100, random_state=42, class_weight='balanced', n_jobs=-1)
                model_sem_dominante.fit(X_sem_dominante_train, y_train_simples)
                preds = model_sem_dominante.predict(X_sem_dominante_test)
                
                acc = accuracy_score(y_test_simples, preds)
                logging.info(f"➡️ Acurácia do modelo SEM a feature dominante (no primeiro alvo): {acc:.4f}")
                
            else:
                logging.warning(f"Feature dominante '{feature_dominante}' não encontrada no dataset.")

        else:
            logging.warning("O estimador base não possui o atributo 'feature_importances_'.")
            
    except Exception as e:
        logging.error(f"❌ Erro na análise profunda do modelo: {e}")


def main():
    logging.info("\n" + "=" * 50 + "\n🎯 Etapa: Análise Multilabel com LightGBM\n" + "=" * 50)

    df_original = carregar_dados()
    if df_original is None:
        return

    logging.info("\n" + "=" * 50 + "\n🚀 Preparando Dados para o Modelo Multilabel\n" + "=" * 50)
    X, y = preparar_dados(df_original.copy())
    if X is None or y is None:
        return

    logging.info(f"✔️ Dados pré-processados. Features shape: {X.shape}, Alvo shape: {y.shape}")

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )

    logging.info("\n" + "=" * 50 + "\n🛡️ Treinando Modelo LightGBM Multilabel\n" + "=" * 50)
    nome_modelo_final = f"LGBM_Multilabel_{VERSAO}"
    modelo_final = treinar_modelo_lgbm(X_train, y_train, nome_modelo_final)
    if modelo_final is None:
        return

    logging.info("\n" + "=" * 50 + "\n🔎 Avaliando Desempenho do Modelo\n" + "=" * 50)
    avaliar_modelo_lgbm(modelo_final, X_test, y_test, nome_modelo_final)
    analisar_importancia(modelo_final, X_test, y_test, nome_modelo_final)

    # --- NOVO: Chamada para a nova análise profunda ---
    logging.info("\n" + "=" * 50 + "\n🧠 Inciando Análise Aprofundada do Modelo\n" + "=" * 50)
    analisar_profundamente_modelo(modelo_final, X_train, y_train, X_test, y_test, nome_modelo_final)
    
    logging.info("\n" + "=" * 50 + "\n✅ Análise Multilabel com LightGBM concluída!\n" + "=" * 50)

if __name__ == "__main__":
    main()
