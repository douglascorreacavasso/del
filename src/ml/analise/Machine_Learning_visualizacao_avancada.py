# Machine_Learning_visualizacao_avancada.py

import pandas as pd
import numpy as np
import os
import logging
import matplotlib.pyplot as plt
import seaborn as sns
# from moviepy.editor import ImageSequenceClip # Opcional: para gerar vídeo a partir de imagens

# Configurações de logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")

# Paths
ARQUIVO_DADOS_PROCESSADOS = os.path.join("dados_processados", "dados_final.pkl")
PASTA_RELATORIOS = "relatorios_analise" # Onde os gráficos serão salvos
os.makedirs(PASTA_RELATORIOS, exist_ok=True)


def carregar_dados():
    """Carrega os dados pré-processados."""
    if not os.path.exists(ARQUIVO_DADOS_PROCESSADOS):
        logging.error(f"❌ Arquivo de dados processados não encontrado: {ARQUIVO_DADOS_PROCESSADOS}")
        return None
    df = pd.read_pickle(ARQUIVO_DADOS_PROCESSADOS)
    logging.info(f"✔️ Dados processados carregados: {df.shape[0]} linhas, {df.shape[1]} colunas.")
    return df


def plotar_evolucao_features_chave(df, features=['Soma_Total', 'Media', 'Qtd_Pares'], num_concursos=100):
    """
    Plota a evolução das features chave ao longo dos últimos N concursos.
    Isso pode dar uma ideia de "tendências" ou "momentos de anomalia".
    """
    logging.info("📈 Plotando evolução das features chave...")
    if 'Concurso' not in df.columns:
        logging.warning("⚠️ Coluna 'Concurso' não encontrada. Pulando evolução de features.")
        return

    df_recent = df.sort_values('Concurso').tail(num_concursos).copy()

    for feature in features:
        if feature in df_recent.columns and pd.api.types.is_numeric_dtype(df_recent[feature]):
            plt.figure(figsize=(12, 6))
            sns.lineplot(x='Concurso', y=feature, data=df_recent, marker='o', linestyle='-')
            plt.title(f"Evolução de '{feature}' nos Últimos {num_concursos} Concursos")
            plt.xlabel("Concurso")
            plt.ylabel(feature)
            plt.grid(True)
            caminho_grafico = os.path.join(PASTA_RELATORIOS, f"evolucao_{feature}_recente.png")
            plt.savefig(caminho_grafico)
            plt.close()
            logging.info(f"Gráfico de evolução para '{feature}' salvo: {caminho_grafico}")
        else:
            logging.warning(f"⚠️ Feature '{feature}' não encontrada ou não é numérica. Pulando.")


def plotar_matriz_correlacao_temporal(df, features_numericas=None):
    """
    Gera um mapa de calor da matriz de correlação das features numéricas.
    Isso pode revelar relações entre as features.
    """
    logging.info("🔗 Plotando matriz de correlação temporal...")
    if features_numericas is None:
        # Selecionar todas as colunas numéricas, excluindo IDs e Alvos
        numeric_cols = df.select_dtypes(include=np.number).columns.tolist()
        features_numericas = [col for col in numeric_cols if col not in ['Concurso', 'Alvo']]
        
    df_corr = df[features_numericas].corr()

    plt.figure(figsize=(14, 12))
    sns.heatmap(df_corr, annot=True, cmap='coolwarm', fmt=".2f", linewidths=.5)
    plt.title("Matriz de Correlação das Features Numéricas")
    plt.xticks(rotation=45, ha='right')
    plt.yticks(rotation=0)
    plt.tight_layout()
    caminho_grafico = os.path.join(PASTA_RELATORIOS, "matriz_correlacao_features.png")
    plt.savefig(caminho_grafico)
    plt.close()
    logging.info(f"Matriz de correlação salva: {caminho_grafico}")


def plotar_dispersao_com_regimes(df, x_feature, y_feature, regime_col='Regime_Acumulado'):
    """
    Plota um gráfico de dispersão de duas features, colorido pelos regimes estatísticos.
    Requer que 'Regime_Acumulado' tenha sido criada pelo módulo de análise de regimes.
    """
    logging.info(f"🎨 Plotando dispersão de '{x_feature}' vs '{y_feature}' com regimes...")
    if regime_col not in df.columns or x_feature not in df.columns or y_feature not in df.columns:
        logging.warning(f"⚠️ Colunas necessárias ({regime_col}, {x_feature}, {y_feature}) não encontradas. Pulando dispersão com regimes.")
        return
    
    if not pd.api.types.is_numeric_dtype(df[x_feature]) or not pd.api.types.is_numeric_dtype(df[y_feature]):
        logging.warning(f"⚠️ Features '{x_feature}' ou '{y_feature}' não são numéricas. Pulando dispersão com regimes.")
        return

    # IMPORTANTE: Converte a coluna de regime para 'category' para garantir que o seaborn a trate como discreta
    df_plot = df.copy()
    if pd.api.types.is_numeric_dtype(df_plot[regime_col]):
        # Se a coluna de regime for numérica (após Label Encoding), converte para string/object
        # e depois para category para garantir tratamento discreto.
        df_plot[regime_col] = df_plot[regime_col].astype(str).astype('category')
    elif pd.api.types.is_object_dtype(df_plot[regime_col]):
        df_plot[regime_col] = df_plot[regime_col].astype('category')


    plt.figure(figsize=(10, 7))
    sns.scatterplot(x=x_feature, y=y_feature, hue=regime_col, data=df_plot, palette='viridis', alpha=0.7)
    plt.title(f"Dispersão de {x_feature} vs {y_feature} por Regime de Acumulado")
    plt.xlabel(x_feature)
    plt.ylabel(y_feature)
    plt.grid(True, linestyle='--', alpha=0.6)
    plt.legend(title='Regime de Acumulado')
    plt.tight_layout()
    caminho_grafico = os.path.join(PASTA_RELATORIOS, f"dispersao_{x_feature}_vs_{y_feature}_regime.png")
    plt.savefig(caminho_grafico)
    plt.close()
    logging.info(f"Gráfico de dispersão com regimes salvo: {caminho_grafico}")


# Funções de geração de vídeo (esboço - requer moviepy e mais lógica)
# def gerar_video_evolucao_simples(df, feature='Soma_Total', fps=5, duration_seconds=10):
#     logging.info("🎬 Tentando gerar vídeo de evolução (requer MoviePy e mais lógica)...")
#     image_files = []
#     temp_dir = os.path.join(PASTA_RELATORIOS, "temp_frames")
#     os.makedirs(temp_dir, exist_ok=True)

#     df_sorted = df.sort_values('Concurso').reset_index(drop=True)
#     num_frames = int(fps * duration_seconds)
#     step = max(1, len(df_sorted) // num_frames) # Garante que tenhamos frames suficientes

#     for i in range(0, len(df_sorted), step):
#         plt.figure(figsize=(10, 6))
#         sns.lineplot(x='Concurso', y=feature, data=df_sorted.iloc[:i+1], color='blue')
#         plt.scatter(df_sorted.iloc[i]['Concurso'], df_sorted.iloc[i][feature], color='red', s=100, zorder=5)
#         plt.title(f"Evolução de {feature} - Concurso {df_sorted.iloc[i]['Concurso']}")
#         plt.xlabel("Concurso")
#         plt.ylabel(feature)
#         plt.xlim(df_sorted['Concurso'].min(), df_sorted['Concurso'].max())
#         plt.ylim(df_sorted[feature].min() * 0.9, df_sorted[feature].max() * 1.1)
#         plt.grid(True)
#         frame_path = os.path.join(temp_dir, f"frame_{i:04d}.png")
#         plt.savefig(frame_path)
#         plt.close()
#         image_files.append(frame_path)
    
#     if image_files:
#         try:
#             clip = ImageSequenceClip(image_files, fps=fps)
#             video_path = os.path.join(PASTA_RELATORIOS, f"evolucao_{feature}.mp4")
#             clip.write_videofile(video_path, codec='libx264')
#             logging.info(f"Vídeo de evolução salvo: {video_path}")
#         except Exception as e:
#             logging.warning(f"⚠️ Erro ao gerar vídeo (verifique a instalação de moviepy/ffmpeg): {e}")
#     else:
#         logging.warning("⚠️ Nenhuma imagem gerada para o vídeo.")

#     # Limpeza dos frames temporários (opcional)
#     # import shutil
#     # shutil.rmtree(temp_dir)


def main():
    logging.info("\n" + "="*70)
    logging.info("🌀 Etapa V2.6: Visualização Avançada e Vídeos")
    logging.info("="*70 + "\n")

    df = carregar_dados()
    if df is None or df.empty:
        return

    # Visualização 1: Evolução de features chave (últimos 100 concursos)
    plotar_evolucao_features_chave(df, num_concursos=100)

    # Visualização 2: Matriz de Correlação
    # Inclua aqui as colunas numéricas importantes para a correlação
    # Se 'X_Gravidade_NumProb_Valor' e 'X_Salto_Fibo_Matriz_Valor' são features importantes
    features_para_corr = [
        'Soma_Total', 'Media', 'Qtd_Pares',
        'X_Gravidade_NumProb_Valor', 'X_Salto_Fibo_Matriz_Valor',
        'X_Aceleracao_Num3D_Valor', 'X_Rotacao_Espiral_Local_Valor'
    ]
    # Filtra as features que realmente existem no DataFrame
    existing_features = [f for f in features_para_corr if f in df.columns and pd.api.types.is_numeric_dtype(df[f])]
    plotar_matriz_correlacao_temporal(df, features_numericas=existing_features)


    # Visualização 3: Dispersão com Regimes (requer que analisar_regimes.py tenha rodado)
    if 'Regime_Acumulado' in df.columns:
        plotar_dispersao_com_regimes(df, 'Soma_Total', 'Media', 'Regime_Acumulado')
        # Você pode adicionar mais gráficos de dispersão aqui combinando outras features com o regime

    # Visualização 4: Geração de vídeo (descomente e instale moviepy para usar)
    # gerar_video_evolucao_simples(df, feature='Soma_Total', fps=5, duration_seconds=10)


    logging.info("✅ Etapa V2.6: Visualização Avançada e Vídeos concluída!")
    logging.info("💡 Lembre-se que a geração de vídeo requer a biblioteca 'moviepy' e 'ffmpeg'.")
    logging.info("   Instale-os com: pip install moviepy e instale ffmpeg separadamente.")


if __name__ == "__main__":
    main()
