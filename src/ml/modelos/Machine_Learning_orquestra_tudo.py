# Machine_Learning_orquestra_tudo.py

import subprocess
import logging
import os
import sys # Adicionado para usar sys.executable

import tensorflow as tf

print("Versão do TensorFlow:", tf.__version__)

# Verifica se há GPUs disponíveis
gpus = tf.config.list_physical_devices('GPU')
if gpus:
    print(f"GPUs detectadas: {len(gpus)}")
    for gpu in gpus:
        print(f"  Nome: {gpu.name}, Tipo: {gpu.device_type}")
    # Opcional: Configurar o crescimento de memória para evitar erros de "out of memory"
    try:
        # Configura o crescimento de memória para todas as GPUs detectadas
        for gpu in gpus:
            tf.config.experimental.set_memory_growth(gpu, True)
        print("Crescimento de memória da GPU configurado.")
    except RuntimeError as e:
        print(f"Erro ao configurar o crescimento de memória da GPU: {e}")
else:
    print("Nenhuma GPU detectada. O TensorFlow será executado na CPU.")

# Exemplo de operação para confirmar o uso da GPU (se detectada)
if gpus:
    print("\nExecutando uma operação simples na GPU para teste...")
    with tf.device('/GPU:0'): # Força a execução na primeira GPU
        a = tf.constant([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]])
        b = tf.constant([[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]])
        c = tf.matmul(a, b)
        print("Resultado da multiplicação na GPU:\n", c)
else:
    print("\nNenhuma GPU disponível para teste de operação.")

# Configuração de logging para o script principal
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s: %(message)s")

def executar_modulo(nome_modulo, path_modulo):
    """
    Executa um script Python como um subprocesso.
    Args:
        nome_modulo (str): Nome descritivo do módulo (ex: "Carregamento de Dados").
        path_modulo (str): Caminho para o arquivo .py do módulo.
    Returns:
        bool: True se a execução foi bem-sucedida, False caso contrário.
    """
    logging.info(f"\n" + "="*60)
    logging.info(f"🚀 Iniciando Módulo: {nome_modulo} ({path_modulo})")
    logging.info(f"="*60 + "\n")

    if not path_modulo: # Adicionado: verifica se o path não está vazio
        logging.warning(f"⚠️ Aviso: O módulo '{nome_modulo}' não possui um caminho de arquivo definido. Pulando esta etapa.")
        return True # Considera como sucesso para não interromper a orquestração

    if not os.path.exists(path_modulo):
        logging.error(f"❌ Erro: O arquivo do módulo '{nome_modulo}' não foi encontrado em '{path_modulo}'.")
        return False

    try:
        # Usamos `sys.executable` para garantir que o mesmo interpretador Python seja usado
        # ou o ambiente virtual ativo.
        # `capture_output=False` para ver a saída do módulo em tempo real.
        process = subprocess.run([sys.executable, path_modulo], check=True, capture_output=False)
        logging.info(f"\n✅ Módulo '{nome_modulo}' concluído com sucesso.")
        return True
    except subprocess.CalledProcessError as e:
        logging.error(f"❌ Erro ao executar o módulo '{nome_modulo}': {e}")
        # Decodifica stderr e stdout apenas se não forem None
        logging.error(f"Stderr: {e.stderr.decode('utf-8') if e.stderr is not None else 'N/A'}")
        logging.error(f"Stdout: {e.stdout.decode('utf-8') if e.stdout is not None else 'N/A'}")
        return False
    except FileNotFoundError:
        logging.error(f"❌ Erro: O comando '{sys.executable}' (interpretador Python) não foi encontrado. Certifique-se de que Python está no seu PATH.")
        return False
    except Exception as e:
        logging.error(f"❌ Um erro inesperado ocorreu ao executar '{nome_modulo}': {e}")
        return False

def main():
    logging.info("\n" + "#"*70)
    logging.info("🌟 Iniciando Orquestração Completa do Projeto Mega-Sena (Versão 2) 🌟")
    logging.info("#"*70 + "\n")

    # Sequência de execução dos módulos, organizada por dependências lógicas.
    # Cada etapa depende da conclusão bem-sucedida das etapas anteriores para garantir a integridade dos dados.
    modulos = [
        # --- ETAPA 1: CARREGAMENTO E PRÉ-PROCESSAMENTO INICIAL ---
        # Estes módulos são responsáveis por carregar os dados brutos e realizar o pré-processamento fundamental,
        # gerando um DataFrame consolidado e limpo (dados_final.pkl).
        {"nome": "Etapa 1: Carregamento e Validação de Dados", "path": "Machine_Learning_carrega_dados.py"},
        {"nome": "Etapa 2: Pré-processamento de Dados", "path": "Machine_Learning_pre_processa_dados.py"},

        # --- ETAPA 3: ENGENHARIA DE FEATURES E ANÁLISE PROFUNDA ---
        # Módulos que criam novas features a partir dos dados pré-processados e realizam análises para
        # extrair padrões, tendências, entropia, posicionamento 3D, regimes e inferência causal.
        # A ordem entre eles nesta seção pode ser flexível, mas todos dependem dos dados pré-processados.
        {"nome": "Etapa 3.1: Análise de Padrões", "path": "Machine_Learning_analisa_padroes.py"},
        {"nome": "Etapa 3.2: Detecção de Períodos Ocultos e Padrões Temporais", "path": "Machine_Learning_detectar_periodos.py"},
        {"nome": "Etapa 3.3: Tracking de Tendências Temporais", "path": "Machine_Learning_tracking_tendencias.py"},
        #{"nome": "Etapa 3.4: Análise de Entropia e Aleatoriedade", "path": "Machine_Learning_analise_entropia.py"},
        {"nome": "Etapa 3.5: Análise de Posicionamento 3D na Matriz", "path": "Machine_Learning_analise_posicional_3d.py"},
        {"nome": "Etapa 3.6: Análise de Regimes Estatísticos por Valor Acumulado", "path": "Machine_Learning_analisar_regimes.py"},
        {"nome": "Etapa 3.7: Análise de Inferência Causal (Granger Causality)", "path": "Machine_Learning_analise_causal.py"},

        # --- ETAPA 4: MODELAGEM DE APRENDIZADO DE MÁQUINA ---
        # Módulos responsáveis por treinar os modelos preditivos (RF, GB, LSTM).
        # Estes modelos serão usados posteriormente para gerar e pontuar hipóteses.
        {"nome": "Etapa 4.1: Modelagem de Aprendizado (Random Forest e Gradient Boosting)", "path": "Machine_Learning_modelo_aprendizado.py"},
        {"nome": "Etapa 4.2: Aprendizado Sequencial (Modelos LSTM)", "path": "Machine_Learning_aprendizado_sequencial.py"},

        # --- ETAPA 5: GERAÇÃO E REFINAMENTO DE HIPÓTESES ---
        # Módulos que utilizam os modelos treinados e as features para gerar e refinar as hipóteses de jogos.
        # ATENÇÃO: "Etapa 5.1" está com path vazio. Você precisará criar este arquivo e preencher o caminho.
        {"nome": "Etapa 5.1: Geração de Hipóteses", "path": ""}, # <--- ATENÇÃO: Caminho vazio aqui!
        {"nome": "Etapa 5.2: Sistema de Memória Estratégica de Hipóteses", "path": "Machine_Learning_memoria_estrategica_hipoteses.py"},
        {"nome": "Etapa 5.3: Meta-Ensemble/Seleção de Hipóteses", "path": "Machine_Learning_meta_ensemble_hipoteses.py"},

        # --- ETAPA 6: AVALIAÇÃO DE HIPÓTESES E MÉTRICAS TEMPORAIS ---
        # Módulos para avaliar a performance das hipóteses geradas e calcular métricas temporais avançadas.
        {"nome": "Etapa 6.1: Avaliação de Hipóteses", "path": "Machine_Learning_avaliar_hipoteses.py"},
        {"nome": "Etapa 6.2: Avaliação Temporal de Hipóteses (Métricas Avançadas)", "path": "Machine_Learning_avaliar_temporal.py"},

        # --- ETAPA 7: META-APRENDIZADO E SELEÇÃO DINÂMICA ---
        # Este módulo usa as métricas de avaliação para aprender a melhor estratégia ou modelo dinamicamente.
        {"nome": "Etapa 7.1: Meta-Aprendizado e Seleção Dinâmica de Modelos", "path": "Machine_Learning_meta_aprendizado.py"},
        {"nome": "Etapa 7.2: Meta-Aprendizado2 e Seleção Dinâmica de Modelos", "path": "Machine_Learning_modelo_analise_upper_bound.py"},

        # --- ETAPA 8: VISUALIZAÇÃO E GERAÇÃO DE RELATÓRIOS ---
        # Módulos finais para visualização dos resultados e compilação de relatórios abrangentes.
        {"nome": "Etapa 8.1: Visualização Avançada", "path": "Machine_Learning_visualizacao_avancada.py"},
        {"nome": "Etapa 8.2: Geração de Relatórios Principais", "path": "Machine_Learning_gerar_relatorios.py"},
        {"nome": "Etapa 8.3: Geração de Relatórios Principais", "path": "Machine_Learning_analise_estrutural_superGrid.py"},
        {"nome": "Etapa 8.4: Geração de Relatórios Principais", "path": "Machine_Learning_analise_estrutural_avancada_metafisica.py"},
        {"nome": "Etapa 8.5: Geração de Relatórios Principais", "path": "Machine_Learning_analise_estrutural_avancada_cosmica.py"},
        {"nome": "Etapa 8.6: Geração de Relatórios Principais", "path": "Machine_Learning_analise_estrutural_avancada_consolidada.py"},
        {"nome": "Etapa 8.7: Aprendizado Sequencial (Modelos LSTM)", "path": "Machine_Learning_aprendizado_sequencial.py"},
        #{"nome": "Etapa 8.3: Geração de Relatórios de Evolução", "path": "Machine_Learning_gerar_relatorios2.py"},
    ]

    for modulo in modulos:
        if not executar_modulo(modulo["nome"], modulo["path"]):
            logging.critical(f"🛑 Orquestração interrompida devido a falha no módulo: {modulo['nome']}.")
            return # Interrompe a execução se um módulo falhar

    logging.info("\n" + "#"*70)
    logging.info("🎉 Orquestração Completa do Projeto Mega-Sena Finalizada com Sucesso! 🎉")
    logging.info("#"*70 + "\n")

if __name__ == "__main__":
    main()
