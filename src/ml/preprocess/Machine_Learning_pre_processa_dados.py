# Machine_Learning_pre_processa_dados.py

import logging
import pandas as pd
import os
import re
import numpy as np # Importar numpy para usar np.nan

# 1. Importar as funções que carregam e pré-processam os dados do arquivo carrega_dados.py
# As funções de validação também são importadas para uso na main
from Machine_Learning_carrega_dados import carregar_dados_simples, pre_processar_dados_simples, validar_dados_carregados, validar_dados_pre_processados

# --- Configurações de Logging ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")

# 2. Pasta onde você vai salvar os dados processados
PASTA_SAIDA = "dados_processados"
ARQUIVO_SAIDA = os.path.join(PASTA_SAIDA, "dados_final.pkl")

# Garante que a pasta de saída exista
os.makedirs(PASTA_SAIDA, exist_ok=True)

# --- Lista abrangente de colunas esperadas e seus tipos preferenciais ---
# Esta lista é crucial para garantir que todas as colunas sejam tratadas.
# Adicione aqui TODAS as colunas que você espera no DataFrame final,
# indicando se são numéricas ('numeric') ou categóricas ('categorical').
# As colunas 'N1' a 'N6', 'Concurso', 'Data', 'Resultado', 'Soma_Total', 'Qtd_Pares', 'Qtd_Impares', 'Media'
# já são tratadas em `carrega_dados.py` e são consideradas base.
EXPECTED_FEATURES_AND_TYPES = {
    # Colunas da aba 'Analise_Por_Concurso' e 'MegasenaEpreCal' (além das básicas)
    'Ano': 'numeric', 'Mes': 'numeric', 'Dia_Semana': 'numeric', 'Dia_Mes': 'numeric',
    'Semana_Ano': 'numeric', 'Dia_Ano': 'numeric', 'Eh_Feriado': 'numeric', 'Proximo_Feriado': 'numeric',
    'Premio_Por_Ganhador_6_acertos': 'numeric', 'Premio_Por_Ganhador_5_acertos': 'numeric', 'Premio_Por_Ganhador_4_acertos': 'numeric',
    'Soma dos Números': 'numeric', 'Média Aritmética': 'numeric', 'Desvio Padrão': 'numeric',
    'Números Pares': 'numeric', 'Números Ímpares': 'numeric', 'Números Primos': 'numeric',
    'Repetidos no Concurso Anterior': 'numeric', 'Múltiplos de 3': 'numeric', 'Números de Fibonacci': 'numeric',
    'Números Triangulares': 'numeric', 'Números na Moldura': 'numeric', 'Números no Centro': 'numeric',
    'Ganhadores 6 acertos': 'numeric', 'Premio 6 acertos (R$)': 'numeric', 'Ganhadores 5 acertos': 'numeric',
    'Premio 5 acertos (R$)': 'numeric', 'Ganhadores 4 acertos': 'numeric', 'Premio 4 acertos (R$)': 'numeric',
    'Acumulou?': 'numeric', 'Indicador_Padrao': 'numeric',
    'Amplitude_Dezenas': 'numeric', 'Maior_Salto_Numerico': 'numeric', 'Menor_Salto_Numerico': 'numeric',
    'Qtd_Dezenas_Vizinhos': 'numeric', 'Maior_Sequencia_Consecutiva': 'numeric', 'Soma_Digitos_Dezenas': 'numeric',
    'Qtd_Terminacoes_Repetidas': 'numeric', 'Qtd_Numeros_Primeira_Linha': 'numeric', 'Qtd_Numeros_Ultima_Linha': 'numeric',
    'Proporcao_Par_Impar': 'numeric', 'Probabilidades': 'numeric', 'Probabilidade 2 por 2': 'numeric',
    'Probabilidade 5 por 5': 'numeric',
    'MMP Soma 10 Sorteios/20 Sorteios/50 Sorteios': 'numeric', 'MMP DP 10 Sorteios/20 Sorteios/50 Sorteios': 'numeric',
    'MMP Amplitude 10 Sorteios/20 Sorteios/50 Sorteios': 'numeric',
    'AN': 'numeric', 'AO': 'numeric', 'AP': 'numeric', 'AQ': 'numeric', 'AR': 'numeric', 'AS': 'numeric',
    'AT': 'numeric', 'AU': 'numeric', 'AV': 'numeric', 'AW': 'numeric', 'AX': 'numeric', 'AY': 'numeric',
    'Indicador_PI_Fibonacci': 'numeric', 'Proporcao_Aurea_Cluster': 'numeric', 'Score_PI_Phi_Harmonico': 'numeric',
    'Altitude (°)': 'numeric', 'Azimute (°)': 'numeric', 'Distância (km)': 'numeric', 'Declinação (°)': 'numeric',
    'Ascensão Reta (°)': 'numeric', 'Ecl. Longitude (°)': 'numeric', 'Ecl. Latitude (°)': 'numeric',
    'Paralaxe Horizontal (°)': 'numeric', 'Tempo Sideral Local (°)': 'numeric', 'Dist. Sol-Lua (°)': 'numeric',
    'Vel. Angular Lua (°/h)': 'numeric', 'Fase (°)': 'numeric', 'Iluminação (%)': 'numeric',
    'Fase Nome': 'categorical', 'Signo Lua': 'categorical', 'Nodo Norte': 'categorical', 'Estado Orbital': 'categorical',
    'Números_Ant_1': 'numeric', 'Números_Ant_2': 'numeric', 'Números_Ant_3': 'numeric', 'Dezenas_Ausentes': 'numeric',
    'Qtd_Q1': 'numeric', 'Qtd_Q2': 'numeric', 'Qtd_Q3': 'numeric', 'Qtd_Q4': 'numeric',
    'Qtd_Dezenas_Coluna1': 'numeric', 'Qtd_Dezenas_Coluna2': 'numeric', 'Qtd_Dezenas_Coluna3': 'numeric',
    'Qtd_Dezenas_Coluna4': 'numeric', 'Qtd_Dezenas_Coluna5': 'numeric', 'Qtd_Dezenas_Coluna6': 'numeric',
    'Múltiplos de 5': 'numeric', 'PCA_Component_1': 'numeric', 'PCA_Component_2': 'numeric',
    'Cluster_PCA': 'numeric', 'Cluster_Dezenas': 'numeric',
    # Novas colunas X_... (assumindo que terminam com _ValorCalculado ou são numéricas)
    'X_Cruzamento_Supermassivo': 'numeric', 'X_EspiralDourada': 'numeric', 'X_Rotacao_Espiral_Local': 'numeric',
    'X_Salto_Fibo_Matriz': 'numeric', 'X_Onda_Coluna_Phi': 'numeric', 'X_Tensao_Harmonica_Faixas': 'numeric',
    'X_Propagacao_Pares_3D': 'numeric', 'X_Espiral_Linhas_Phi': 'numeric', 'X_Aceleracao_Num3D': 'numeric',
    'X_Gravidade_NumProb': 'numeric', 'X_Resiliencia_3D': 'numeric', 'X_Ciclo_Senoidal_Quadrantes': 'numeric',
    'X_ScoreEstruturaDourada': 'numeric', 'X_Pares_ColunaVisual': 'numeric', 'X_VizinhoPar_Anterior': 'numeric',
    'X_Pares_Quadrante': 'numeric', 'X_SemanaPar_BiasPares': 'numeric', 'X_PrimeiroNum_Par': 'numeric',
    'X_FinalRepetido_Pares': 'numeric', 'X_Paridade_Posicional': 'numeric', 'X_IntervaloMedio_Pares': 'numeric',
    'X_MaiorGap_Pares': 'numeric', 'X_Agrupamento_ParesFaixas': 'numeric', 'X_FaseLua_BiasParidade': 'numeric',
    'X_Entropia_Paridade': 'numeric', 'X_Influencia_LunarAngular': 'numeric', 'X_Espelhamento_Pares': 'numeric',
    'X_Inversao_Lua_Pares': 'numeric', 'X_Dispersao_Pares': 'numeric', 'X_Anomalia_Temporal': 'numeric',
    'X_Forca_Paridade': 'numeric', 'X_Reversao_Pares': 'numeric', 'X_Contexto_Tempo_Pares': 'numeric',
    'X_Astral_Pares': 'numeric', 'X_Indicadores_Pares': 'numeric', 'X_MMP_Paridade_20': 'numeric',
    'Freq_Matriz_Posicao': 'numeric', 'Prob_Condicional': 'numeric', 'Tendencia_Crescente': 'numeric',
    'Tendencia_Decrescente': 'numeric', 'Padrao_Quadrado': 'numeric', 'Padrao_Cruz': 'numeric',
    'Padrao_ZigZag': 'numeric', 'RepeticaoTotal': 'numeric', 'RepeticaoParcial': 'numeric',
    'Classificacao_RF': 'numeric', 'Classificacao_GB': 'numeric', 'Valida_KFold_5': 'numeric',
    'Treino_PenalizacaoErros': 'numeric', 'Resumo_Treino': 'categorical', # Resumo_Treino pode ser string
    'Par': 'numeric', 'Impar': 'numeric', 'Primo': 'numeric', 'Sequencia2': 'numeric', 'Sequencia3': 'numeric',
    'Diagonal2': 'numeric', 'Diagonal3': 'numeric', 'Diagonal4': 'numeric', 'PadraoL': 'numeric',
    'DivisivelPor2': 'numeric', 'DivisivelPor3': 'numeric', 'DivisivelPor4': 'numeric', 'DivisivelPor5': 'numeric',
    'ProximoDe_1': 'numeric', 'ProximoDe_2': 'numeric', 'PremioAlto': 'numeric',
    'X_Astral_Estrategico': 'numeric', 'X_Pares_Repetidos': 'numeric', 'X_Cluster_Zodiacal': 'numeric',
    'X_Orbital_Salto': 'numeric', 'X_Matriz_Atrativo': 'numeric', 'X_Fibo_Triangular': 'numeric',
    'X_Score_Global': 'numeric', 'X_Tempo_Evento': 'numeric', 'X_Cod_Visuais': 'numeric',
    'X_Estrutura_Tripla': 'numeric', 'X_Moldura_Primos': 'numeric', 'X_Repetidos_ClusterPCA': 'numeric',
    'X_Signo_Moldura': 'numeric', 'X_Tendencia_Primos': 'numeric', 'X_Cluster_Atracao': 'numeric',
    'X_Ciclo_ParImpar': 'numeric', 'X_Fibo_Score': 'numeric', 'X_Feriado_Cod': 'numeric',
    'X_Orbital_Lua': 'numeric', 'X_Surto_Num': 'numeric', 'X_Padrao_Segunda': 'numeric',
    'X_Padrao_Terca': 'numeric', 'X_Padrao_Quarta': 'numeric', 'X_Padrao_Quinta': 'numeric',
    'X_Padrao_Sexta': 'numeric', 'X_Padrao_Sabado': 'numeric', 'X_Padrao_Domingo': 'numeric',
    'X_LuaNova': 'numeric', 'X_LuaCrescente': 'numeric', 'X_LuaCheia': 'numeric', 'X_LuaMinguante': 'numeric',
    'X_Signo_Áries': 'numeric', 'X_Signo_Touro': 'numeric', 'X_Signo_Gêmeos': 'numeric',
    'X_Signo_Câncer': 'numeric', 'X_Signo_Leão': 'numeric', 'X_Signo_Virgem': 'numeric',
    'X_Signo_Libra': 'numeric', 'X_Signo_Escorpião': 'numeric', 'X_Signo_Sagitário': 'numeric',
    'X_Signo_Capricórnio': 'numeric', 'X_Signo_Aquário': 'numeric', 'X_Signo_Peixes': 'numeric',
    'X_Padroes_Agregados': 'numeric', 'X_Premio_Lua_Fibo': 'numeric', 'X_Premio_Terminacoes': 'numeric',
    'X_Tempo_Primos_Moldura_Cluster': 'numeric', 'X_Triplo_Primo_Moldura_Cluster': 'numeric',
    'FaseLua_Signo': 'categorical', # Esta coluna pode ser uma string combinada
    # Colunas adicionadas por outros módulos que podem ser salvas e carregadas
    'Entropia_Frequencia_Janela': 'numeric', 'Regime_Entropia': 'categorical',
    'Pos_3D_Densidade_Media': 'numeric', 'Pos_3D_Variancia_Densidade': 'numeric', 'Pos_3D_Entropia_Posicional': 'numeric',
    # As 60 colunas de frequência posicional 3D
    **{f'Pos_3D_Freq_{j+1:02d}': 'numeric' for j in range(60)},
    'Cluster_Padrao': 'numeric', # Do detectar_periodos.py
    'Cluster_Padrao_PCA': 'numeric', # Do analisa_padroes.py
}


# # [BUG-1 FIX v2 completo] — trocadas 15 ocorrencias de df.loc[:, col] por df[col]
def aplicar_transformacoes_adicionais(df):
    """
    Aplica transformações extras em todas as colunas relevantes, garantindo tipos corretos
    e preenchimento de NaNs.
    """
    logging.info("🚧 Aplicando transformações adicionais e tratamento de NaNs...")

    for col, col_type in EXPECTED_FEATURES_AND_TYPES.items():
        if col in df.columns:
            if col_type == 'numeric':
                # Tenta converter para numérico, coercing erros para NaN
                df[col] = pd.to_numeric(df[col], errors='coerce')
                # Preenche NaNs resultantes da coerção com a média da coluna.
                # Se a coluna for toda NaN, preenche com 0 para evitar erro.
                if df[col].isnull().any():
                    mean_val = df[col].mean()
                    if np.isnan(mean_val):
                        df[col] = df[col].fillna(0)
                        logging.warning(f"⚠️ Coluna numérica '{col}' estava completamente NaN. Preenchida com 0.")
                    else:
                        df[col] = df[col].fillna(mean_val)
                        logging.warning(f"⚠️ NaNs em '{col}' após conversão preenchidos com a média: {mean_val:.2f}.")
            elif col_type == 'categorical':
                # Converte para tipo 'category' e depois para códigos numéricos
                # Trata casos onde valores podem ser booleanos ou numéricos que deveriam ser categóricos
                if df[col].dtype == 'bool':
                    df[col] = df[col].astype(int)
                    logging.info(f"✔️ Coluna booleana '{col}' convertida para int (0/1).")
                elif pd.api.types.is_numeric_dtype(df[col]):
                    # Se for numérica mas deveria ser categórica (ex: IDs de cluster)
                    df[col] = df[col].astype(str) # Converte para string antes de categorizar
                    df[col] = df[col].astype('category').cat.codes
                    df[col] = df[col].replace(-1, np.nan) # -1 para NaNs
                    if df[col].isnull().any():
                        mode_val = df[col].mode()[0] if not df[col].mode().empty else 0
                        df[col] = df[col].fillna(mode_val)
                        logging.warning(f"⚠️ NaNs em '{col}' (categórica numérica) preenchidos com o modo: {mode_val}.")
                else: # Assume que é string/object
                    df[col] = df[col].astype(str) # Garante que é string
                    df[col] = df[col].astype('category').cat.codes
                    df[col] = df[col].replace(-1, np.nan) # -1 para NaNs
                    if df[col].isnull().any():
                        mode_val = df[col].mode()[0] if not df[col].mode().empty else 0
                        df[col] = df[col].fillna(mode_val)
                        logging.warning(f"⚠️ NaNs em '{col}' (categórica string) preenchidos com o modo: {mode_val}.")
        else:
            # Adiciona a coluna se ela não existir, preenchendo com 0 para numéricas ou 'N/A' para categóricas
            if col_type == 'numeric':
                df[col] = 0.0
                logging.warning(f"⚠️ Coluna '{col}' não encontrada. Adicionada e preenchida com 0.0.")
            elif col_type == 'categorical':
                df[col] = 'N/A'
                df[col] = df[col].astype('category').cat.codes # Converte para numérico
                logging.warning(f"⚠️ Coluna '{col}' não encontrada. Adicionada e preenchida com 'N/A' (convertido para numérico).")

    logging.info("✅ Transformações adicionais e tratamento de NaNs concluídos.")
    return df

def salvar_dados(df):
    """
    Salva o DataFrame processado em um arquivo pickle.
    """
    logging.info(f"💾 Salvando dados em: {ARQUIVO_SAIDA}")
    try:
        df.to_pickle(ARQUIVO_SAIDA)
        logging.info(f"✔️ Dados salvos em: {ARQUIVO_SAIDA}")
    except Exception as e:
        logging.error(f"❌ Erro ao salvar dados: {e}")

def validar_dados_completos_processados(df):
    """
    Valida a integridade do DataFrame após todas as transformações adicionais,
    verificando a presença e a não-nulidade das colunas esperadas.
    """
    logging.info("🔍 Validando dados completos após pré-processamento adicional...")
    erros = []

    if df.empty:
        erros.append("❌ O DataFrame está vazio após o pré-processamento adicional.")
    
    # Verifica todas as colunas na lista EXPECTED_FEATURES_AND_TYPES
    for col, col_type in EXPECTED_FEATURES_AND_TYPES.items():
        if col not in df.columns:
            erros.append(f"❌ Erro de validação: Coluna esperada '{col}' ausente no DataFrame final.")
        elif df[col].isnull().any():
            # Permite NaNs em colunas que podem ser preenchidas por outros módulos posteriores
            # Ex: Entropia, Posicional 3D, que são calculadas em módulos separados.
            # No entanto, para as features que deveriam ser preenchidas aqui, isso é um problema.
            # Esta validação é mais um aviso para garantir que o tratamento de NaNs funcionou.
            if col_type == 'numeric' and df[col].isnull().all():
                 erros.append(f"❌ Erro de validação: Coluna numérica '{col}' está completamente nula após o processamento.")
            elif col_type == 'categorical' and df[col].isnull().all():
                 erros.append(f"❌ Erro de validação: Coluna categórica '{col}' está completamente nula após o processamento.")
            elif df[col].isnull().any():
                logging.warning(f"⚠️ Aviso de validação: Coluna '{col}' ainda contém valores nulos após o processamento.")

    if erros:
        for erro in erros:
            logging.error(erro)
        raise ValueError("Falha na validação dos dados completos processados.")
    else:
        logging.info("✅ Dados completos processados validados com sucesso.")


def main():
    logging.info("\n" + "="*50 + f"\n⚙️ Etapa: Pré-processamento de Dados\n" + "="*50 + "\n")

    # Etapa 1: carregar e validar dados (funções já prontas no carrega_dados.py)
    df = carregar_dados_simples()
    if df.empty:
        logging.error("❌ DataFrame vazio. Abortando.")
        return

    # Valida os dados carregados antes de continuar
    try:
        validar_dados_carregados(df)
    except ValueError as ve:
        logging.error(f"❌ Erro de validação dos dados carregados: {ve}. Abortando.")
        return

    # Esta linha chama o pre_processar_dados_simples do seu arquivo carrega_dados.py
    # Ele já cria 'Resultado', 'Soma_Total', 'Qtd_Pares', 'Qtd_Impares', 'Media'.
    df = pre_processar_dados_simples(df)
    
    # Valida os dados após o pré-processamento inicial (apenas as colunas básicas)
    try:
        validar_dados_pre_processados(df)
    except ValueError as ve:
        logging.error(f"❌ Erro de validação dos dados pré-processados (básicos): {ve}. Abortando.")
        return

    # Etapa 2: aplicar transformações extras (neste módulo)
    df = aplicar_transformacoes_adicionais(df)

    # Etapa 3: Validar dados após o pré-processamento COMPLETO
    try:
        validar_dados_completos_processados(df)
    except ValueError as ve:
        logging.error(f"❌ Erro de validação dos dados COMPLETOs processados: {ve}. Abortando.")
        return

    # Etapa 4: salvar para próxima etapa
    salvar_dados(df)

    logging.info("✅ Pré-processamento completo!")

    # Carrega e imprime as 5 primeiras linhas do DataFrame final para visualização
    df_final_verificacao = pd.read_pickle(ARQUIVO_SAIDA)
    logging.info("\nDataFrame final após pré-processamento completo (primeiras 5 linhas):")
    logging.info(f"\n{df_final_verificacao.head().to_string()}")
    logging.info(f"\nTipos de dados (dtypes) do DataFrame final:\n{df_final_verificacao.dtypes.to_string()}")
    logging.info(f"\nShape final do DataFrame: {df_final_verificacao.shape}")


if __name__ == "__main__":
    main()
