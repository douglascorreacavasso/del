# Machine_Learning_memoria_estrategica_hipoteses.py

import pandas as pd
import numpy as np
import os
import logging
import joblib # Para salvar e carregar o perfil de memória
from collections import Counter

# --- Configurações de Logging ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")

# --- Paths ---
ARQUIVO_DADOS_PROCESSADOS = os.path.join("dados_processados", "dados_final.pkl")
PASTA_MEMORIA_ESTRATEGICA = "memoria_estrategica"
ARQUIVO_MEMORIA_ESTRATEGICA = os.path.join(PASTA_MEMORIA_ESTRATEGICA, "perfil_jogos_vencedores.pkl")

# Garante que a pasta de saída exista
os.makedirs(PASTA_MEMORIA_ESTRATEGICA, exist_ok=True)

def carregar_dados():
    """
    Carrega o DataFrame de dados processados.
    Esses dados devem conter as colunas de números (N1-N6) e as features calculadas
    como 'Soma_Total', 'Qtd_Pares', 'Qtd_Impares', 'Media', e outras 'ValorCalculado'.
    """
    if not os.path.exists(ARQUIVO_DADOS_PROCESSADOS):
        logging.error(f"❌ Arquivo de dados processados não encontrado: {ARQUIVO_DADOS_PROCESSADOS}")
        return None
    df = pd.read_pickle(ARQUIVO_DADOS_PROCESSADOS)
    logging.info(f"✔️ Dados processados carregados: {df.shape[0]} linhas, {df.shape[1]} colunas.")
    
    # Garantir que 'Resultado' seja uma lista de inteiros, ou criá-la se N1-N6 existirem
    if 'Resultado' not in df.columns:
        if all(col in df.columns for col in ['N1', 'N2', 'N3', 'N4', 'N5', 'N6']):
            logging.info("Criando coluna 'Resultado' a partir de N1-N6.")
            df['Resultado'] = df[['N1', 'N2', 'N3', 'N4', 'N5', 'N6']].values.tolist()
        else:
            logging.error("❌ Coluna 'Resultado' e N1-N6 não encontradas. Necessário para análise.")
            return None
    elif not df['Resultado'].apply(lambda x: isinstance(x, list) and all(isinstance(n, int) for n in x)).all():
        logging.info("Transformando coluna 'Resultado' em lista de inteiros (garantia).")
        df['Resultado'] = df['Resultado'].apply(lambda x: [int(n) for n in x] if isinstance(x, list) else None)
        df.dropna(subset=['Resultado'], inplace=True) # Remove linhas onde a conversão falhou

    return df

def extrair_perfil_jogos_vencedores(df_historico):
    """
    Extrai o perfil estatístico dos jogos vencedores históricos.
    Este perfil inclui:
    - Estatísticas descritivas (média, desvio padrão, quartis) das features chave.
    - Frequência de ocorrência de cada número (1-60) no histórico.
    """
    logging.info("⚙️ Extraindo perfil estatístico dos jogos vencedores históricos...")

    # --- 1. Definir Features Chave para Análise ---
    # Selecione as features numéricas que você considera mais representativas
    # do "perfil" de um jogo. Evite as colunas '_Status' e '_ListaCapturada'.
    key_features = [
        'Soma_Total', 'Qtd_Pares', 'Qtd_Impares', 'Media', 'Valor_Acumulado',
        'X_EspiralDourada_ValorCalculado', 'X_Rotacao_Espiral_Local_ValorCalculado',
        'X_Salto_Fibo_Matriz_ValorCalculado', 'X_Onda_Coluna_Phi_ValorCalculado',
        'X_Tensao_Harmonica_Faixas_ValorCalculado', 'X_Propagacao_Pares_3D_ValorCalculado',
        'X_Espiral_Linhas_Phi_ValorCalculado', 'X_Aceleracao_Num3D_ValorCalculado',
        'X_Gravidade_NumProb_ValorCalculado', 'X_Resiliencia_3D_ValorCalculado',
        'X_Ciclo_Senoidal_Quadrantes_ValorCalculado', 'X_ScoreEstruturaDourada_ValorCalculado',
        'X_Pares_ColunaVisual_ValorCalculado', 'X_VizinhoPar_Anterior_ValorCalculado',
        'X_Pares_Quadrante_ValorCalculado', 'X_SemanaPar_BiasPares_ValorCalculado',
        'X_PrimeiroNum_Par_ValorCalculado', 'X_FinalRepetido_Pares_ValorCalculado',
        'X_Paridade_Posicional_ValorCalculado', 'X_IntervaloMedio_Pares_ValorCalculado',
        'X_MaiorGap_Pares_ValorCalculado', 'X_Agrupamento_ParesFaixas_ValorCalculado',
        'X_FaseLua_BiasParidade_ValorCalculado', 'X_Entropia_Paridade_ValorCalculado',
        'X_Influencia_LunarAngular_ValorCalculado', 'X_Cruzamento_Supermassivo_ValorCalculado',
        'X_Padroes_Agregados_ValorCalculado', 'X_Premio_Lua_Fibo_ValorCalculado',
        'X_Premio_Terminacoes_ValorCalculado', 'X_Tempo_Primos_Moldura_Cluster_ValorCalculado',
        'X_Triplo_Primo_Moldura_Cluster_ValorCalculado', 'X_Repetidos_ClusterPCA_ValorCalculado',
        'X_Signo_Moldura_ValorCalculado', 'X_Tendencia_Primos_ValorCalculado',
        'X_Cluster_Atracao_ValorCalculado', 'X_Ciclo_ParImpar_ValorCalculado',
        'X_Fibo_Score_ValorCalculado', 'X_Feriado_Cod_ValorCalculado',
        'X_Orbital_Lua_ValorCalculado', 'X_Surto_Num_ValorCalculado',
        'X_Moldura_Primos_ValorCalculado', 'X_Padrao_Segunda_ValorCalculado',
        'X_Padrao_Terca_ValorCalculado', 'X_Padrao_Quarta_ValorCalculado',
        'X_Padrao_Quinta_ValorCalculado', 'X_Padrao_Sexta_ValorCalculado',
        'X_Padrao_Sabado_ValorCalculado', 'X_Padrao_Domingo_ValorCalculado',
        'X_LuaNova_ValorCalculado', 'X_LuaCrescente_ValorCalculado',
        'X_LuaCheia_ValorCalculado', 'X_LuaMinguante_ValorCalculado',
        'X_Espelhamento_Pares_ValorCalculado', 'X_Inversao_Lua_Pares_ValorCalculado',
        'X_Dispersao_Pares_ValorCalculado', 'X_Anomalia_Temporal_ValorCalculado',
        'X_Forca_Paridade_ValorCalculado', 'X_Reversao_Pares_ValorCalculado',
        'X_Contexto_Tempo_Pares_ValorCalculado', 'X_Astral_Pares_ValorCalculado',
        'X_Indicadores_Pares_ValorCalculado', 'X_MMP_Paridade_20_ValorCalculado',
        'Freq_Matriz_Posicao_ValorCalculado', 'Prob_Condicional_ValorCalculado',
        'Tendencia_Crescente_ValorCalculado', 'Tendencia_Decrescente_ValorCalculado',
        'Padrao_Quadrado_ValorCalculado', 'Padrao_Cruz_ValorCalculado',
        'Padrao_ZigZag_ValorCalculado', 'RepeticaoTotal_ValorCalculado',
        'RepeticaoParcial_ValorCalculado', 'Classificacao_RF_ValorCalculado',
        'Classificacao_GB_ValorCalculado', 'Valida_KFold_5_ValorCalculado',
        'Treino_PenalizacaoErros_ValorCalculado', 'Resumo_Treino_ValorCalculado',
        'Par_ValorCalculado', 'Impar_ValorCalculado', 'Primo_ValorCalculado',
        'Sequencia2_ValorCalculado', 'Sequencia3_ValorCalculado',
        'Diagonal2_ValorCalculado', 'Diagonal3_ValorCalculado', 'Diagonal4_ValorCalculado',
        'PadraoL_ValorCalculado', 'DivisivelPor2_ValorCalculado',
        'DivisivelPor3_ValorCalculado', 'DivisivelPor4_ValorCalculado',
        'DivisivelPor5_ValorCalculado', 'ProximoDe_1_ValorCalculado',
        'ProximoDe_2_ValorCalculado', 'PremioAlto_ValorCalculado',
        'X_Astral_Estrategico_ValorCalculado', 'X_Pares_Repetidos_ValorCalculado',
        'X_Cluster_Zodiacal_ValorCalculado', 'X_Orbital_Salto_ValorCalculado',
        'X_Matriz_Atrativo_ValorCalculado', 'X_Fibo_Triangular_ValorCalculado',
        'X_Score_Global_ValorCalculado', 'X_Tempo_Evento_ValorCalculado',
        'X_Cod_Visuais_ValorCalculado', 'X_Estrutura_Tripla_ValorCalculado',
        'FaseLua_Signo_ProbFase', 'FaseLua_Signo_ProbSigno',
        'Regime_Acumulado', 'Modo_Operacional', # Categóricas, mas úteis para contexto
        'Entropia_Frequencia_Janela', 'Regime_Entropia' # Novas features de entropia
    ]

    # Filtrar apenas as features que realmente existem no DataFrame
    existing_key_features = [f for f in key_features if f in df_historico.columns]
    
    # Separar features numéricas e categóricas para tratamento adequado
    numeric_features = df_historico[existing_key_features].select_dtypes(include=np.number).columns.tolist()
    categorical_features = df_historico[existing_key_features].select_dtypes(include='object').columns.tolist()

    # --- 2. Calcular Estatísticas Descritivas para Features Numéricas ---
    # Preencher NaNs para que describe() funcione corretamente
    df_numeric_filled = df_historico[numeric_features].fillna(df_historico[numeric_features].mean())
    
    profile_numeric = {}
    for col in numeric_features:
        profile_numeric[col] = {
            'mean': df_numeric_filled[col].mean(),
            'std': df_numeric_filled[col].std(),
            'min': df_numeric_filled[col].min(),
            '25%': df_numeric_filled[col].quantile(0.25),
            '50%': df_numeric_filled[col].quantile(0.50),
            '75%': df_numeric_filled[col].quantile(0.75),
            'max': df_numeric_filled[col].max()
        }
    logging.info("✔️ Estatísticas descritivas das features numéricas calculadas.")

    # --- 3. Calcular Frequência de Ocorrência de Cada Número (1-60) ---
    all_drawn_numbers = []
    for result_list in df_historico['Resultado'].dropna():
        all_drawn_numbers.extend(result_list)
    
    number_frequencies = {num: count / len(all_drawn_numbers) for num, count in Counter(all_drawn_numbers).items()}
    # Garante que todos os números de 1 a 60 estejam no dicionário, mesmo que com frequência 0
    for i in range(1, 61):
        if i not in number_frequencies:
            number_frequencies[i] = 0.0
    
    # Ordenar por número para consistência
    number_frequencies = dict(sorted(number_frequencies.items()))
    logging.info("✔️ Frequência de ocorrência de cada número calculada.")

    # --- 4. Calcular Frequência de Valores para Features Categóricas ---
    profile_categorical = {}
    for col in categorical_features:
        profile_categorical[col] = df_historico[col].value_counts(normalize=True).to_dict()
    logging.info("✔️ Frequência de features categóricas calculada.")


    # --- 5. Consolidar o Perfil ---
    strategic_memory = {
        'numeric_features_profile': profile_numeric,
        'number_frequencies': number_frequencies,
        'categorical_features_profile': profile_categorical
    }
    
    logging.info("✅ Perfil estratégico dos jogos vencedores extraído com sucesso.")
    return strategic_memory

def salvar_memoria_estrategica(strategic_memory_profile):
    """
    Salva o perfil de memória estratégica em um arquivo .pkl.
    """
    os.makedirs(PASTA_MEMORIA_ESTRATEGICA, exist_ok=True)
    try:
        joblib.dump(strategic_memory_profile, ARQUIVO_MEMORIA_ESTRATEGICA)
        logging.info(f"💾 Memória estratégica salva em: {ARQUIVO_MEMORIA_ESTRATEGICA}")
    except Exception as e:
        logging.error(f"❌ Erro ao salvar a memória estratégica: {e}")

def main():
    logging.info("\n" + "="*70)
    logging.info("📚 Etapa: Sistema de Memória Estratégica de Hipóteses")
    logging.info("="*70 + "\n")

    # 1. Carregar dados processados
    df_historico = carregar_dados()
    if df_historico is None or df_historico.empty:
        logging.error("❌ Não foi possível carregar os dados históricos. Encerrando a memória estratégica.")
        return

    # 2. Extrair o perfil estatístico dos jogos vencedores
    strategic_memory_profile = extrair_perfil_jogos_vencedores(df_historico)
    
    if strategic_memory_profile is None:
        logging.error("❌ Não foi possível extrair o perfil estratégico. Encerrando.")
        return

    # 3. Salvar a memória estratégica
    salvar_memoria_estrategica(strategic_memory_profile)

    logging.info("✅ Sistema de Memória Estratégica de Hipóteses concluído!")

    # Opcional: Imprimir um resumo da memória estratégica
    logging.info("\n--- Resumo da Memória Estratégica (Exemplo) ---")
    if 'Soma_Total' in strategic_memory_profile['numeric_features_profile']:
        logging.info(f"Soma_Total: Média={strategic_memory_profile['numeric_features_profile']['Soma_Total']['mean']:.2f}, "
                     f"Std={strategic_memory_profile['numeric_features_profile']['Soma_Total']['std']:.2f}, "
                     f"Q1={strategic_memory_profile['numeric_features_profile']['Soma_Total']['25%']:.2f}, "
                     f"Mediana={strategic_memory_profile['numeric_features_profile']['Soma_Total']['50%']:.2f}, "
                     f"Q3={strategic_memory_profile['numeric_features_profile']['Soma_Total']['75%']:.2f}")
    
    logging.info("\nTop 5 Números Mais Frequentes Historicamente:")
    sorted_numbers = sorted(strategic_memory_profile['number_frequencies'].items(), key=lambda item: item[1], reverse=True)
    for num, freq in sorted_numbers[:5]:
        logging.info(f"  Número {num}: {freq:.4f}")

    if 'Regime_Acumulado' in strategic_memory_profile['categorical_features_profile']:
        logging.info("\nDistribuição de Regimes Acumulados Históricos:")
        for regime, freq in strategic_memory_profile['categorical_features_profile']['Regime_Acumulado'].items():
            logging.info(f"  {regime}: {freq:.2%}")


if __name__ == "__main__":
    main()