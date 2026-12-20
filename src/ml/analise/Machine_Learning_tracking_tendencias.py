# Machine_Learning_tracking_tendencias.py

import pandas as pd
import numpy as np
import os
import logging

def _normalizar_dtypes_pos_pickle(_df):
    # [BUG-5 FIX] converte colunas StringDtype e Categorical para object puro,
    # evitando TypeError/LossySetitemError em pandas 2.x (ex.: Faixa_Acumulado_Entropia).
    try:
        import pandas as _pd_norm
        for _c in _df.columns:
            _dt = str(_df[_c].dtype)
            if _dt == 'string' or _dt.startswith('string') or _dt == 'category':
                _df[_c] = _df[_c].astype(object)
    except Exception:
        pass
    return _df
import matplotlib.pyplot as plt
import seaborn as sns
from collections import defaultdict # Para contar ocorrências de números
import re # Para re.findall na conversão da coluna 'Resultado'

# --- Configurações de Logging ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")

# --- Paths ---
ARQUIVO_DADOS_PROCESSADOS = os.path.join("dados_processados", "dados_final.pkl")
PASTA_RELATORIOS = "relatorios_analise"
PASTA_TENDENCIAS = os.path.join(PASTA_RELATORIOS, "tendencias_temporais")
os.makedirs(PASTA_TENDENCIAS, exist_ok=True)

def carregar_dados():
    """
    Carrega os dados pré-processados, que devem incluir a coluna 'Resultado'.
    Garante que 'Concurso' seja o índice e o DataFrame esteja ordenado.
    """
    if not os.path.exists(ARQUIVO_DADOS_PROCESSADOS):
        logging.error(f"❌ Arquivo de dados processados não encontrado: {ARQUIVO_DADOS_PROCESSADOS}")
        return None
    
    try:
        df = pd.read_pickle(ARQUIVO_DADOS_PROCESSADOS)
        df = _normalizar_dtypes_pos_pickle(df)
        logging.info(f"✔️ Dados processados carregados: {df.shape[0]} linhas, {df.shape[1]} colunas.")
        
        # Tenta definir 'Concurso' como índice se for uma coluna
        if 'Concurso' in df.columns:
            df = df.set_index('Concurso').sort_index()
            logging.info("Coluna 'Concurso' definida como índice e DataFrame ordenado.")
        else:
            logging.warning("Coluna 'Concurso' não encontrada. Não foi possível definir como índice a partir da coluna.")
            # Se 'Concurso' não existe como coluna, verifica se o índice atual é numérico e o usa
            if not df.index.name and pd.api.types.is_numeric_dtype(df.index):
                logging.info("Usando o índice existente (numérico) como proxy para 'Concurso' para ordenação.")
                df.index.name = 'Concurso_Proxy' # Nomeia o índice para clareza nos logs
                df = df.sort_index()
            elif df.index.name == 'Concurso': # Já está nomeado 'Concurso' (talvez de um reset_index anterior)
                logging.info("Índice já nomeado 'Concurso'. Mantendo e ordenando.")
                df = df.sort_index()
            else:
                logging.error("Não foi possível identificar uma coluna ou índice 'Concurso' válido para ordenação temporal.")
                return None # Retorna None se não conseguir identificar o índice temporal

        # Garantir que 'Resultado' seja uma lista de inteiros
        if 'Resultado' in df.columns:
            if not df['Resultado'].apply(lambda x: isinstance(x, list) and all(isinstance(n, int) for n in x)).all():
                logging.info("Transformando coluna 'Resultado' em lista de inteiros.")
                # Assumindo que N1 a N6 existem se 'Resultado' não for uma lista ainda
                if all(f'N{i}' in df.columns for i in range(1, 7)):
                    df['Resultado'] = df[[f'N{i}' for i in range(1, 7)]].values.tolist()
                else:
                    logging.warning("Colunas N1-N6 não encontradas para criar 'Resultado' como lista. Tentando parsear string.")
                    # Se não há N1-N6, tenta converter a string diretamente se for o caso
                    df['Resultado'] = df['Resultado'].apply(lambda x: [int(n) for n in re.findall(r'\d+', str(x))] if isinstance(x, str) else [])
        elif all(f'N{i}' in df.columns for i in range(1, 7)):
            # Se 'Resultado' não existe, mas N1-N6 existem, cria a coluna 'Resultado'
            logging.info("Criando coluna 'Resultado' a partir de N1-N6.")
            df['Resultado'] = df[[f'N{i}' for i in range(1, 7)]].values.tolist()
        else:
            logging.warning("Coluna 'Resultado' e colunas N1-N6 não encontradas. Análises de frequência podem ser afetadas.")
            # Cria uma coluna 'Resultado' vazia para evitar KeyErrors posteriores
            df['Resultado'] = [[]] * len(df)
            
        return df
    except Exception as e:
        logging.error(f"❌ Erro ao carregar ou pré-processar dados: {e}")
        return None


def calcular_frequencia_numeros_temporal(df, window_size=50):
    """
    Calcula a frequência de cada número (1-60) em janelas deslizantes (rolling window).
    Retorna um DataFrame onde o índice é o Concurso e as colunas são os números,
    com os valores sendo as frequências naquela janela.
    """
    logging.info(f"⚙️ Calculando frequência temporal dos números em janela de {window_size} concursos...")
    
    # df já deve estar ordenado por 'Concurso' (ou 'Concurso_Proxy') e ser o índice
    if df.index.name not in ['Concurso', 'Concurso_Proxy']:
        logging.error(f"❌ DataFrame não está indexado por 'Concurso' ou 'Concurso_Proxy'. Índice atual: {df.index.name}. Abortando cálculo de frequência temporal.")
        return pd.DataFrame() # Retorna DataFrame vazio em caso de erro

    # Inicializar um DataFrame para armazenar as frequências temporais
    # O índice já é o 'Concurso' (ou 'Concurso_Proxy') do df
    num_frequencias_df = pd.DataFrame(index=df.index, columns=range(1, 61), dtype=float)
    
    for i in range(len(df)):
        # Pega a janela deslizante
        start_index = max(0, i - window_size + 1)
        window_df = df.iloc[start_index : i + 1]
        
        current_counts = defaultdict(int)
        for _, row in window_df.iterrows():
            if 'Resultado' in row and isinstance(row['Resultado'], list):
                for num in row['Resultado']:
                    current_counts[num] += 1
        
        num_jogos_na_janela = len(window_df)
        if num_jogos_na_janela > 0:
            current_concurso_index = df.index[i] # Pega o valor do índice (Concurso ou Concurso_Proxy) para a linha atual
            for num in range(1, 61):
                num_frequencias_df.loc[current_concurso_index, num] = current_counts[num] / num_jogos_na_janela
        else: # Caso de uma janela vazia, preenche com 0
            current_concurso_index = df.index[i]
            for num in range(1, 61):
                num_frequencias_df.loc[current_concurso_index, num] = 0.0
    
    num_frequencias_df = num_frequencias_df.fillna(0) # Preencher quaisquer NaNs remanescentes com 0
    
    logging.info("✅ Cálculo de frequência temporal concluído.")
    return num_frequencias_df

def calcular_momentum_numeros(df_frequencias, periods=5):
    """
    Calcula o momentum para cada número com base nas suas frequências temporais.
    Momentum = Frequência Atual - Frequência Anterior (N períodos atrás).
    """
    logging.info(f"⚙️ Calculando momentum dos números (delta de {periods} concursos)...")
    # Usa diff() do pandas para calcular a diferença entre o valor atual e o valor `periods` atrás.
    momentum_df = df_frequencias.diff(periods=periods).fillna(0)
    logging.info("✅ Cálculo de momentum concluído.")
    return momentum_df

def identificar_numeros_em_ascensao_queda(df_momentum, threshold=0.0005):
    """
    Identifica números em ascensão, queda ou estáveis com base no momentum do último concurso.

    Args:
        df_momentum (pd.DataFrame): DataFrame de momentum dos números.
        threshold (float): Limiar para considerar um momentum significativo.
                           Um momentum > threshold indica ascensão, < -threshold indica queda.
                           Números com momentum entre -threshold e +threshold são considerados estáveis.

    Returns:
        dict: Um dicionário com listas de números para 'ascensão', 'queda' e 'estáveis' para o último concurso.
    """
    logging.info(f"⚙️ Identificando números em ascensão/queda com limiar de momentum: {threshold}...")
    
    if df_momentum.empty:
        logging.warning("⚠️ DataFrame de momentum vazio. Não foi possível identificar tendências.")
        return {"ascensao": [], "queda": [], "estaveis": []}

    latest_momentum = df_momentum.iloc[-1] # Pega os valores de momentum do último concurso
    
    numeros_em_ascensao = []
    numeros_em_queda = []
    numeros_estaveis = []

    for num in latest_momentum.index:
        momentum_val = latest_momentum[num]
        
        if momentum_val > threshold:
            numeros_em_ascensao.append(num)
        elif momentum_val < -threshold:
            numeros_em_queda.append(num)
        else:
            numeros_estaveis.append(num)
            
    logging.info("✅ Identificação de tendências concluída.")
    return {
        "ascensao": sorted(numeros_em_ascensao),
        "queda": sorted(numeros_em_queda),
        "estaveis": sorted(numeros_estaveis)
    }

def gerar_relatorios_tendencias(df_frequencias, df_momentum, tendencias_finais, output_dir):
    """
    Gera relatórios visuais (gráficos) e textuais das tendências identificadas.
    """
    logging.info("⚙️ Gerando relatórios de tendências...")

    # Plotar frequências temporais de números selecionados
    if not df_frequencias.empty:
        plt.figure(figsize=(15, 8))
        
        # Seleciona os 5 números com maior e menor frequência no último concurso para plotar
        latest_freq = df_frequencias.iloc[-1].sort_values(ascending=False)
        top_n_freq = latest_freq.head(5).index.tolist()
        bottom_n_freq = latest_freq.tail(5).index.tolist()
        
        numeros_para_plotar = list(set(top_n_freq + bottom_n_freq)) # Combina e remove duplicatas
        
        for num in numeros_para_plotar:
            plt.plot(df_frequencias.index, df_frequencias[num], label=f'Número {num}')
        
        plt.title('Evolução da Frequência de Números Selecionados (Janela Deslizante)')
        plt.xlabel('Concurso')
        plt.ylabel('Frequência na Janela')
        plt.legend(loc='best', ncol=3)
        plt.grid(True)
        plt.tight_layout()
        caminho_grafico_freq = os.path.join(output_dir, "evolucao_frequencia_numeros.png")
        plt.savefig(caminho_grafico_freq)
        plt.close()
        logging.info(f"📈 Gráfico de evolução de frequência de números salvo: {caminho_grafico_freq}")

    # Plotar momentum de números selecionados
    if not df_momentum.empty:
        plt.figure(figsize=(15, 8))
        
        # Seleciona os 5 números com maior e menor momentum no último concurso para plotar
        latest_momentum_vals = df_momentum.iloc[-1].sort_values(ascending=False)
        top_n_momentum = latest_momentum_vals.head(5).index.tolist()
        bottom_n_momentum = latest_momentum_vals.tail(5).index.tolist()
        
        numeros_para_plotar_momentum = list(set(top_n_momentum + bottom_n_momentum))
        
        for num in numeros_para_plotar_momentum:
            plt.plot(df_momentum.index, df_momentum[num], label=f'Número {num}')
        
        plt.title('Momentum de Números Selecionados (Variação da Frequência)')
        plt.xlabel('Concurso')
        plt.ylabel('Momentum (Delta Frequência)')
        plt.legend(loc='best', ncol=3)
        plt.grid(True)
        plt.tight_layout()
        caminho_grafico_momentum = os.path.join(output_dir, "momentum_numeros.png")
        plt.savefig(caminho_grafico_momentum)
        plt.close()
        logging.info(f"📈 Gráfico de momentum de números salvo: {caminho_grafico_momentum}")

    # Relatório textual das tendências identificadas
    relatorio_txt_path = os.path.join(output_dir, "relatorio_tendencias_temporais.txt")
    with open(relatorio_txt_path, "w", encoding="utf-8") as f:
        f.write("--- Relatório de Tendências Temporais de Números ---\n\n")
        f.write(f"Data de Geração: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        f.write(f"Análise de frequência baseada em janela deslizante de {df_frequencias.index.size if not df_frequencias.empty else 0} concursos.\n")
        f.write(f"Momentum calculado com base na diferença de {df_momentum.columns.size if not df_momentum.empty else 0} concursos.\n\n") 
        
        f.write("Números em Ascensão (aumentando a frequência recente):\n")
        f.write(f"  {', '.join(map(str, tendencias_finais['ascensao'])) if tendencias_finais['ascensao'] else 'Nenhum'}\n\n")
        
        f.write("Números em Queda (diminuindo a frequência recente):\n")
        f.write(f"  {', '.join(map(str, tendencias_finais['queda'])) if tendencias_finais['queda'] else 'Nenhum'}\n\n")
        
        f.write("Números Estáveis (pouca ou nenhuma mudança na frequência recente):\n")
        f.write(f"  {', '.join(map(str, tendencias_finais['estaveis'])) if tendencias_finais['estaveis'] else 'Nenhum'}\n\n")
        
        # Adicionar a frequência e momentum atuais de cada número (último concurso)
        if not df_frequencias.empty and not df_momentum.empty:
            f.write("\nFrequência e Momentum dos Números (último concurso na janela):\n")
            latest_freq_serie = df_frequencias.iloc[-1]
            latest_momentum_serie = df_momentum.iloc[-1]
            
            # Criar um DataFrame temporário para facilitar a ordenação e escrita
            df_info_numeros = pd.DataFrame({
                'Frequencia': latest_freq_serie,
                'Momentum': latest_momentum_serie
            }).sort_values(by='Frequencia', ascending=False)

            for num, row in df_info_numeros.iterrows():
                f.write(f"  Número {int(num)}: Freq={row['Frequencia']:.4f}, Momentum={row['Momentum']:.4f}\n")

    logging.info(f"📄 Relatório de tendências salvo: {relatorio_txt_path}")
    logging.info("✅ Geração de relatórios concluída.")


def main():
    logging.info("\n" + "="*70)
    logging.info("📈 Etapa: Aprimoramento do Tracking de Tendências Temporais")
    logging.info("="*70 + "\n")

    # 1. Carregar dados processados
    df = carregar_dados()
    if df is None or df.empty:
        logging.error("❌ Não foi possível carregar os dados. Encerrando o tracking de tendências.")
        return

    # 2. Calcular frequência temporal dos números em janelas deslizantes
    # `window_size_freq`: Define o tamanho da janela de concursos para calcular a frequência.
    # Um valor menor (ex: 20-50) foca em tendências de curto prazo. Um valor maior (ex: 100-200) em longo prazo.
    window_size_freq = 50 
    df_frequencias = calcular_frequencia_numeros_temporal(df, window_size=window_size_freq)
    if df_frequencias.empty:
        logging.error("❌ Não foi possível calcular as frequências temporais. Abortando.")
        return

    # 3. Calcular momentum dos números
    # `momentum_periods`: Define quantos concursos atrás a frequência é comparada para calcular o momentum.
    # Um valor menor (ex: 1-5) para momentum rápido, um valor maior para momentum mais gradual.
    momentum_periods = 5 
    df_momentum = calcular_momentum_numeros(df_frequencias, periods=momentum_periods)
    if df_momentum.empty:
        logging.error("❌ Não foi possível calcular o momentum. Abortando.")
        return
    
    # 4. Identificar números em ascensão/queda/estáveis
    # `threshold`: Limiar de sensibilidade para o momentum.
    # Ajuste este valor: Um valor menor detecta mudanças mais sutis. Um valor maior detecta apenas mudanças fortes.
    tendencias_finais = identificar_numeros_em_ascensao_queda(df_momentum, threshold=0.0005) # Exemplo: 0.0005 = 0.05% de mudança na frequência

    logging.info("\n--- Resumo das Tendências (Último Concurso) ---")
    logging.info(f"Números em Ascensão: {tendencias_finais['ascensao']}")
    logging.info(f"Números em Queda: {tendencias_finais['queda']}")
    logging.info(f"Números Estáveis: {tendencias_finais['estaveis']}")

    # 5. Gerar relatórios visuais e textuais das tendências
    gerar_relatorios_tendencias(df_frequencias, df_momentum, tendencias_finais, PASTA_TENDENCIAS)

    logging.info("✅ Aprimoramento do Tracking de Tendências Temporais concluído!")

if __name__ == "__main__":
    main()
