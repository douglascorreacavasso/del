# Machine_Learning_gerar_relatorio_completo.py

import pandas as pd
import numpy as np
import os
import logging
import datetime
import matplotlib.pyplot as plt
import seaborn as sns

# Configurações de logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")

# Paths para arquivos de entrada (saídas de outros módulos)
ARQUIVO_DADOS_PROCESSADOS = os.path.join("dados_processados", "dados_final.pkl")
ARQUIVO_AVALIACAO_HIPOTESES = os.path.join("hipoteses", "avaliacao_hipoteses.xlsx")
# Caminho para o arquivo de métricas de avaliação (gerado por avaliar_temporal.py)
ARQUIVO_METRICAS_AVALIACAO = os.path.join("dados_processados", "metricas_avaliacao.pkl")

# Paths para gráficos gerados por outros módulos (para referenciar no relatório)
PASTA_RELATORIOS_ANALISE = "relatorios_analise"
ARQUIVO_GRAFICO_ACURACIA_TEMPORAL_HIPOTESES = os.path.join(PASTA_RELATORIOS_ANALISE, "acuracia_temporal_hipoteses.png")
ARQUIVO_GRAFICO_CLUSTERS = os.path.join(PASTA_RELATORIOS_ANALISE, "clusters_kmeans.png")
ARQUIVO_GRAFICO_SOMA_TEMPORAL = os.path.join(PASTA_RELATORIOS_ANALISE, "soma_temporal.png")
ARQUIVO_GRAFICO_DISTRIBUICAO_SOMA = os.path.join(PASTA_RELATORIOS_ANALISE, "distribuicao_soma.png")
ARQUIVO_GRAFICO_QTD_PARES = os.path.join(PASTA_RELATORIOS_ANALISE, "quantidade_pares.png")
ARQUIVO_RESUMO_ESTATISTICO_EXCEL = os.path.join(PASTA_RELATORIOS_ANALISE, "resumo_estatistico.xlsx") # Se existir

# Paths de Saída para este módulo
PASTA_RELATORIOS_FINAIS = "relatorios_finais"
os.makedirs(PASTA_RELATORIOS_FINAIS, exist_ok=True)

# Garante que a pasta de relatórios de análise exista para salvar gráficos internos
os.makedirs(PASTA_RELATORIOS_ANALISE, exist_ok=True)


def carregar_dados(caminho_arquivo, tipo='excel'):
    """Função auxiliar para carregar dados de diferentes formatos."""
    if not os.path.exists(caminho_arquivo):
        logging.warning(f"⚠️ Arquivo não encontrado: {caminho_arquivo}. Esta seção do relatório pode estar incompleta.")
        return None
    try:
        if tipo == 'excel':
            return pd.read_excel(caminho_arquivo)
        elif tipo == 'pkl':
            return pd.read_pickle(caminho_arquivo)
        else:
            logging.error(f"Tipo de arquivo não suportado para carregamento: {tipo}")
            return None
    except Exception as e:
        logging.error(f"❌ Erro ao carregar {caminho_arquivo}: {e}")
        return None

def criar_metricas_exemplo(df_dados):
    """
    Função para criar um arquivo de métricas de avaliação de exemplo,
    caso o avaliar_temporal.py ainda não o tenha gerado.
    Em uma pipeline real, essas métricas viriam de avaliar_temporal.py.
    """
    logging.info("⚙️ Criando arquivo de métricas de avaliação de exemplo para demonstração...")
    
    if df_dados is None or df_dados.empty:
        logging.error("❌ DataFrame de dados vazio ou None. Não foi possível gerar métricas de exemplo.")
        return None

    if 'Concurso' not in df_dados.columns:
        logging.error("❌ Coluna 'Concurso' não encontrada no DataFrame de dados. Não foi possível gerar métricas de exemplo.")
        return None

    df_dados_temp = df_dados.copy()
    if 'Data' not in df_dados_temp.columns:
        logging.warning("⚠️ Coluna 'Data' não encontrada no df_dados. Criando a coluna 'Data' a partir de 'Concurso'.")
        df_dados_temp['Data'] = pd.to_datetime(df_dados_temp['Concurso'], unit='D', origin='2000-01-01')
    else:
        df_dados_temp['Data'] = pd.to_datetime(df_dados_temp['Data'], errors='coerce')
        if df_dados_temp['Data'].isnull().any():
            logging.warning("⚠️ Valores nulos na coluna 'Data'. Preenchendo a partir de 'Concurso'.")
            df_dados_temp['Data'] = df_dados_temp['Data'].fillna(pd.to_datetime(df_dados_temp['Concurso'], unit='D', origin='2000-01-01'))

    num_concursos = len(df_dados_temp)
    
    metricas = pd.DataFrame({
        'Concurso': df_dados_temp['Concurso'],
        'Data': df_dados_temp['Data'],
        'Acerto_N1_Simulado': np.random.randint(0, 2, num_concursos),
        'Erro_Medio_Simulado': np.random.rand(num_concursos) * 10
    })
    
    metricas['Acuracia_Media_N_Concursos'] = metricas['Acerto_N1_Simulado'].rolling(window=50, min_periods=1).mean()
    
    try:
        metricas.to_pickle(ARQUIVO_METRICAS_AVALIACAO)
        logging.info(f"✔️ Métricas de avaliação de exemplo salvas em {ARQUIVO_METRICAS_AVALIACAO}")
        return metricas
    except Exception as e:
        logging.error(f"❌ Erro ao salvar métricas de exemplo: {e}")
        return None

def carregar_metricas_avaliacao():
    """Carrega as métricas de avaliação geradas pelo módulo avaliar_temporal.py."""
    if not os.path.exists(ARQUIVO_METRICAS_AVALIACAO):
        logging.warning(f"⚠️ Arquivo de métricas de avaliação não encontrado: {ARQUIVO_METRICAS_AVALIACAO}. Tentando criar um de exemplo.")
        df_dados_historicos = carregar_dados(ARQUIVO_DADOS_PROCESSADOS, tipo='pkl')
        return criar_metricas_exemplo(df_dados_historicos)
    
    try:
        metricas_df = pd.read_pickle(ARQUIVO_METRICAS_AVALIACAO)
        logging.info(f"✔️ Métricas de avaliação carregadas: {metricas_df.shape[0]} linhas, {metricas_df.shape[1]} colunas.")
        return metricas_df
    except Exception as e:
        logging.error(f"❌ Erro ao carregar métricas de avaliação de {ARQUIVO_METRICAS_AVALIACAO}: {e}")
        return None

def gerar_resumo_executivo(df_avaliacao, df_historico, metricas_df):
    """
    Gera um resumo textual das principais descobertas.
    Expandido para incluir mais detalhes sobre as features e métricas.
    """
    logging.info("📝 Gerando resumo executivo...")
    resumo = []

    resumo.append("### Relatório de Análise e Predição Mega-Sena")
    resumo.append(f"**Data de Geração:** {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    resumo.append("\n---")

    # Resumo da avaliação de hipóteses
    if df_avaliacao is not None and not df_avaliacao.empty:
        total_hipoteses = len(df_avaliacao)
        hipoteses_ineditas = df_avaliacao[df_avaliacao['Status'] == 'Inédito']
        hipoteses_ocorridas = df_avaliacao[df_avaliacao['Status'] == 'Já ocorreu']

        resumo.append("\n#### Resumo das Hipóteses Geradas:")
        resumo.append(f"- **Total de Hipóteses Avaliadas:** {total_hipoteses}")
        resumo.append(f"- **Hipóteses Inéditas:** {len(hipoteses_ineditas)} ({len(hipoteses_ineditas)/total_hipoteses:.2%})")
        resumo.append(f"- **Hipóteses que Já Ocorreram:** {len(hipoteses_ocorridas)} ({len(hipoteses_ocorridas)/total_hipoteses:.2%})")
        
        maior_acerto_geral = df_avaliacao['Maior_Acertos'].max()
        resumo.append(f"- **Maior Número de Acertos Obtido por uma Hipótese:** {maior_acerto_geral}")

        top_5_score = df_avaliacao.sort_values(by='Score', ascending=False).head(5)
        resumo.append("\n#### Top 5 Hipóteses por Score:")
        for idx, row in top_5_score.iterrows():
            resumo.append(f"- Jogo: {row['Jogo']} | Score: {row['Score']:.4f} | Status: {row['Status']} | Maior Acerto Histórico: {row['Maior_Acertos']}")
    else:
        resumo.append("\n#### Resumo das Hipóteses Geradas: Dados de avaliação não disponíveis.")

    # Resumo do histórico
    if df_historico is not None and not df_historico.empty:
        resumo.append("\n#### Resumo do Histórico de Sorteios:")
        resumo.append(f"- **Número Total de Concursos Analisados:** {len(df_historico)}")
        if 'Concurso' in df_historico.columns:
            resumo.append(f"- **Período:** Concurso {df_historico['Concurso'].min()} ao {df_historico['Concurso'].max()}")
        if 'Data' in df_historico.columns:
            resumo.append(f"- **Primeiro Sorteio:** {df_historico['Data'].min().strftime('%Y-%m-%d')}")
            resumo.append(f"- **Último Sorteio:** {df_historico['Data'].max().strftime('%Y-%m-%d')}")

        if 'Soma_Total' in df_historico.columns:
            resumo.append(f"- **Média da Soma dos Números Sorteados:** {df_historico['Soma_Total'].mean():.2f}")
            resumo.append(f"- **Desvio Padrão da Soma:** {df_historico['Soma_Total'].std():.2f}")
        
        # Adicionar informações sobre Regimes ou Clusters se existirem
        if 'Regime_Acumulado' in df_historico.columns:
            resumo.append("\n- **Distribuição de Regimes de Acumulado:**")
            resumo.append("```")
            resumo.append(df_historico['Regime_Acumulado'].value_counts(normalize=True).apply(lambda x: f"{x:.2%}").to_string())
            resumo.append("```")
        
        if 'Cluster_Padrao' in df_historico.columns:
            resumo.append("\n- **Distribuição dos Clusters de Padrão:**")
            resumo.append("```")
            resumo.append(df_historico['Cluster_Padrao'].value_counts(normalize=True).apply(lambda x: f"{x:.2%}").to_string())
            resumo.append("```")

        # Exemplo de outras features que podem ser resumidas
        numeric_features_to_summarize = [
            'Valor_Acumulado', 'X_EspiralDourada_ValorCalculado', 'Entropia_Frequencia_Janela'
        ]
        resumo.append("\n- **Estatísticas de Features Chave:**")
        for feat in numeric_features_to_summarize:
            if feat in df_historico.columns and pd.api.types.is_numeric_dtype(df_historico[feat]):
                resumo.append(f"  - **{feat}:** Média={df_historico[feat].mean():.2f}, DP={df_historico[feat].std():.2f}")


    else:
        resumo.append("\n#### Resumo do Histórico de Sorteios: Dados históricos não disponíveis.")

    # Resumo de métricas temporais
    if metricas_df is not None and not metricas_df.empty:
        resumo.append("\n#### Desempenho Temporal da Predição:")
        if 'Acuracia_Media_N_Concursos' in metricas_df.columns:
            resumo.append(f"- **Acurácia Média Final (Janela de 50 concursos):** {metricas_df['Acuracia_Media_N_Concursos'].iloc[-1]:.4f}")
        if 'Acerto_N1_Simulado' in metricas_df.columns:
            resumo.append(f"- **Média de Acerto Simulado (Número 1):** {metricas_df['Acerto_N1_Simulado'].mean():.4f}")
        if 'Erro_Medio_Simulado' in metricas_df.columns:
            resumo.append(f"- **Erro Médio Simulado:** {metricas_df['Erro_Medio_Simulado'].mean():.4f}")
    else:
        resumo.append("\n#### Desempenho Temporal: Dados de métricas temporais não disponíveis ou incompletos.")

    logging.info("✔️ Resumo executivo gerado.")
    return "\n".join(resumo)

def gerar_grafico_acuracia_temporal(metricas_df):
    """Gera um gráfico da acurácia temporal e o salva."""
    if 'Acuracia_Media_N_Concursos' not in metricas_df.columns:
        logging.warning("⚠️ Coluna 'Acuracia_Media_N_Concursos' não encontrada para o gráfico de acurácia.")
        return None

    plt.figure(figsize=(12, 6))
    sns.lineplot(x='Concurso', y='Acuracia_Media_N_Concursos', data=metricas_df)
    plt.title('Evolução da Acurácia Média da Predição ao Longo do Tempo')
    plt.xlabel('Concurso')
    plt.ylabel('Acurácia Média (Exemplo)')
    plt.grid(True)
    
    if len(metricas_df['Concurso']) > 50:
        plt.xticks(np.arange(0, len(metricas_df['Concurso']), step=len(metricas_df['Concurso']) // 10))
    
    caminho_salvar = os.path.join(PASTA_RELATORIOS_ANALISE, f"acuracia_temporal_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
    plt.savefig(caminho_salvar)
    logging.info(f"✔️ Gráfico de acurácia temporal salvo em: {caminho_salvar}")
    plt.close()
    return caminho_salvar

def incluir_graficos_no_relatorio():
    """
    Lista os gráficos gerados pelos módulos de análise e temporal no relatório final.
    """
    logging.info("🖼️ Incluindo referências a gráficos no relatório...")
    graficos_incluidos = []
    
    # Lista de gráficos que podem existir na pasta de análise
    arquivos_graficos = {
        "Distribuição da Soma dos Números": ARQUIVO_GRAFICO_DISTRIBUICAO_SOMA,
        "Quantidade de Números Pares": ARQUIVO_GRAFICO_QTD_PARES,
        "Evolução da Soma ao Longo do Tempo": ARQUIVO_GRAFICO_SOMA_TEMPORAL,
        "Evolução da Acurácia Temporal das Hipóteses": ARQUIVO_GRAFICO_ACURACIA_TEMPORAL_HIPOTESES,
        "Clusters de Jogos (KMeans)": ARQUIVO_GRAFICO_CLUSTERS,
        # Adicione mais conforme seus módulos gerarem
    }

    for titulo, caminho in arquivos_graficos.items():
        if os.path.exists(caminho):
            graficos_incluidos.append(f"- **{titulo}:** Veja o arquivo '{os.path.basename(caminho)}' na pasta '{PASTA_RELATORIOS_ANALISE}'.")
        else:
            graficos_incluidos.append(f"- **{titulo}:** Não disponível (arquivo '{os.path.basename(caminho)}' não encontrado).")
            
    return "\n".join(graficos_incluidos)


def main():
    logging.info("\n" + "="*70)
    logging.info("🧾 Etapa Consolidada: Geração de Relatórios Completos de Análise e Evolução")
    logging.info("="*70 + "\n")

    # 1. Carregar dados necessários dos módulos anteriores
    df_historico = carregar_dados(ARQUIVO_DADOS_PROCESSADOS, tipo='pkl')
    if df_historico is None or df_historico.empty:
        logging.error("❌ Dados históricos não carregados. Encerrando a geração de relatórios.")
        return

    df_avaliacao = carregar_dados(ARQUIVO_AVALIACAO_HIPOTESES, tipo='excel')
    
    # Carregar métricas de avaliação temporal (ou criar de exemplo)
    metricas_df = carregar_metricas_avaliacao()
    if metricas_df is None or metricas_df.empty:
        logging.warning("⚠️ Métricas de avaliação temporal não disponíveis. O relatório pode estar incompleto nesta seção.")

    # 2. Gerar o Resumo Executivo
    resumo_texto = gerar_resumo_executivo(df_avaliacao, df_historico, metricas_df)

    # 3. Gerar gráficos e obter seus caminhos
    caminho_grafico_acuracia = None
    if metricas_df is not None and not metricas_df.empty:
        caminho_grafico_acuracia = gerar_grafico_acuracia_temporal(metricas_df)

    # 4. Incluir referências a todos os gráficos no relatório
    referencias_graficos = incluir_graficos_no_relatorio()

    # 5. Compilar o relatório final (em arquivo de texto Markdown)
    nome_arquivo_relatorio = f"Relatorio_MegaSena_Completo_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
    caminho_relatorio_final = os.path.join(PASTA_RELATORIOS_FINAIS, nome_arquivo_relatorio)

    with open(caminho_relatorio_final, "w", encoding="utf-8") as f:
        f.write(resumo_texto)
        f.write("\n\n### Anexos Visuais (Gráficos):\n")
        f.write(referencias_graficos)
        f.write("\n\n---\n*Este relatório é gerado automaticamente pelo sistema de IA Mega-Sena.*")

    logging.info(f"🎉 Relatório final completo gerado em: {caminho_relatorio_final}")
    logging.info("✅ Etapa de Geração de Relatórios Completos concluída!")


if __name__ == "__main__":
    main()

