import os
import logging
import pandas as pd

PASTA_SAIDA = "hipoteses"
ARQUIVO_HIPOTESES = os.path.join(PASTA_SAIDA, "hipotese_jogos.xlsx")
# ARQUIVO_HISTORICO agora aponta para o dados_final.pkl para consistência
ARQUIVO_DADOS_PROCESSADOS = os.path.join("dados_processados", "dados_final.pkl") 

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

def carregar_hipoteses():
    """Carrega as hipóteses de jogos geradas na etapa anterior."""
    if not os.path.exists(ARQUIVO_HIPOTESES):
        logging.error(f"❌ Hipóteses não encontradas em {ARQUIVO_HIPOTESES}. Execute a etapa de geração de hipóteses primeiro.")
        return None
    df = pd.read_excel(ARQUIVO_HIPOTESES)
    logging.info(f"✔️ Hipóteses carregadas: {len(df)} linhas.")
    # Converter string "1, 2, 3, 4, 5, 6" para lista de ints
    df["Jogo"] = df["Jogo"].apply(lambda s: [int(x.strip()) for x in s.split(",")])
    return df

def carregar_historico():
    """
    Carrega o histórico de jogos da Mega-Sena do arquivo dados_final.pkl.
    Isso garante que estamos usando o dataset mais completo e processado.
    """
    if not os.path.exists(ARQUIVO_DADOS_PROCESSADOS):
        logging.error(f"❌ Arquivo de dados processados não encontrado: {ARQUIVO_DADOS_PROCESSADOS}. Verifique o caminho e a existência do arquivo.")
        return None
    df = pd.read_pickle(ARQUIVO_DADOS_PROCESSADOS)
    logging.info(f"✔️ Histórico carregado de dados_final.pkl: {len(df)} linhas.")
    return df

def avaliar_hipoteses(df_hipoteses, df_historico):
    """
    Verifica cada hipótese de jogo contra o histórico de sorteios para determinar:
    - Se o jogo já ocorreu.
    - O maior número de acertos que o jogo teria tido em sorteios passados.
    """
    logging.info("🧪 Avaliando hipóteses...")
    resultados = []

    # Criar um conjunto de jogos históricos para busca rápida
    # Convertendo as colunas N1-N6 em tuplas para facilitar a comparação em conjuntos
    historico_jogos_set = set()
    for _, row in df_historico.iterrows():
        # Certifique-se de que as colunas N1-N6 existem e são numéricas
        if all(col in row for col in ['N1', 'N2', 'N3', 'N4', 'N5', 'N6']):
            numeros = sorted([row["N1"], row["N2"], row["N3"], row["N4"], row["N5"], row["N6"]])
            historico_jogos_set.add(tuple(numeros))
        else:
            logging.warning(f"Linha do histórico não contém todas as colunas N1-N6. Linha: {row.name}")


    for _, row in df_hipoteses.iterrows():
        jogo_hip = set(row["Jogo"]) # Convertendo a hipótese para conjunto para comparação
        ocorreu = False
        similaridade_max = 0

        # Verifica se o jogo hipotético já ocorreu ou qual o maior acerto
        # A comparação agora será com o set pré-montado do histórico
        for jogo_hist_tuple in historico_jogos_set:
            jogo_hist = set(jogo_hist_tuple)
            acertos = len(jogo_hip.intersection(jogo_hist))
            if acertos == 6:
                ocorreu = True
                similaridade_max = 6
                break # Se acertou 6, não precisa procurar mais
            if acertos > similaridade_max:
                similaridade_max = acertos

        status = "Já ocorreu" if ocorreu else "Inédito"
        resultados.append({
            "Jogo": ", ".join(map(str, sorted(list(jogo_hip)))), # Voltar para string para exibir
            "Score": row["Score"],
            "Status": status,
            "Maior_Acertos": similaridade_max
        })

    df_result = pd.DataFrame(resultados)
    logging.info("✔️ Avaliação concluída.")
    return df_result

def salvar_avaliacao(df_avaliacao):
    """Salva os resultados da avaliação em um arquivo Excel."""
    arquivo_saida = os.path.join(PASTA_SAIDA, "avaliacao_hipoteses.xlsx")
    df_avaliacao.to_excel(arquivo_saida, index=False)
    logging.info(f"💾 Avaliação salva em: {arquivo_saida}")

def main():
    logging.info("\n" + "="*50 + "\n🧪 Etapa 6: Avaliar Hipóteses\n" + "="*50)

    df_hipoteses = carregar_hipoteses()
    if df_hipoteses is None:
        return
    df_historico = carregar_historico()
    if df_historico is None:
        return

    df_avaliacao = avaliar_hipoteses(df_hipoteses, df_historico)
    
    if not df_avaliacao.empty:
        salvar_avaliacao(df_avaliacao)
    else:
        logging.warning("DataFrame de avaliação vazio. Nada para salvar.")

    logging.info("✅ Etapa 6: Avaliar Hipóteses concluída!")

if __name__ == "__main__":
    main()
