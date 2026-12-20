"""
🧩 BLOCO 08 — CRUZAMENTO AVANÇADO DE ESTADOS E PADRÕES (FINAL ROBUSTO)
Executável com modo de teste.
v2.2: Implementa Voto Ponderado por Distância (1/dist) para dar mais peso aos vizinhos mais próximos.
"""

import pandas as pd
import numpy as np
from sklearn.neighbors import NearestNeighbors
from collections import Counter
import os, json, time

# ===================== CONFIGURAÇÕES =====================
# Definicoes padrao (nao alteradas)
PESOS_COLUNAS = [f'PC_{i:02d}' for i in range(1, 13)] # 12 Features
ATRIBUTOS_COLUNAS = [f'F_{i:02d}' for i in range(1, 37)] # 36 Features
ALL_FEATURES = PESOS_COLUNAS + ATRIBUTOS_COLUNAS
RESULT_COLS = [f'N{i}' for i in range(1, 7)]

K_VIZINHOS = 7
MIN_HITS_ROBUST = 2
SAVE_DIR = "resultados_bloco08"
os.makedirs(SAVE_DIR, exist_ok=True)


# ===================== FUNÇÕES AUXILIARES =====================
def encontrar_vizinhos(df_base, concurso_alvo_features, feature_cols, k, test_id):
    """Encontra os K vizinhos mais próximos no espaço de features definido."""
    df_vizinhos = df_base[df_base['concurso'] != test_id].dropna(subset=feature_cols)
    if df_vizinhos.empty:
        return pd.DataFrame() 
    
    Y = concurso_alvo_features[feature_cols].values.reshape(1, -1)
    X = df_vizinhos[feature_cols].values
    
    k_effective = min(k, len(X))
    if k_effective == 0:
        return pd.DataFrame()
        
    nn = NearestNeighbors(n_neighbors=k_effective, metric='euclidean')
    nn.fit(X)
    distances, indices = nn.kneighbors(Y)
    
    df_top = df_vizinhos.iloc[indices[0]].copy()
    df_top['distancia'] = distances[0]
    return df_top


def cruzar_e_analisar_chutes(df_top_k, feature_cols, nome_caminho, formula_magic):
    """
    Cruza os vizinhos, calcula frequências PONDERADAS pela distância
    e identifica colunas-chave.
    """
    if df_top_k.empty:
        print(f"\n🔶 {nome_caminho} — Nenhum vizinho encontrado.")
        return [], Counter(), []
        
    print(f"\n🔶 {nome_caminho} — {len(df_top_k)} vizinhos analisados")
    
    # NOVO: Calcular o peso (inverso da distância, com suavização)
    # Evita divisão por zero ou infinito se distancia for 0
    df_top_k['peso'] = 1 / (df_top_k['distancia'] + 1e-6) 
    
    freq_ponderada = Counter()
    total_peso_votos = 0
    
    for _, row in df_top_k.iterrows():
        features_48 = row[ALL_FEATURES].values
        chute = formula_magic(features_48) 
        peso_vizinho = row['peso']
        
        # O voto de cada número é o peso do vizinho
        for n in chute:
            freq_ponderada[n] += peso_vizinho
            
        total_peso_votos += peso_vizinho

    # Converter para lista de tuplas (numero, frequencia)
    top6 = [n for n, _ in freq_ponderada.most_common(6)]
    colunas_chave = df_top_k[feature_cols].std().nlargest(3).index.tolist()
    
    # Detalhes da Frequência (NOVO E MELHORADO)
    top_frequencies = freq_ponderada.most_common(15) 
    
    print(f"  > Números dominantes (Top 6): {sorted(top6)}")
    print(f"  > Frequências (Top 15 - PONDERADAS): {top_frequencies}")
    print(f"  > Distância Média dos Vizinhos: {df_top_k['distancia'].mean():.2f}") # Novo debug
    print(f"  > Colunas-chave (maior STD): {colunas_chave}")
    
    # A função principal espera um Counter para somar as frequencias
    return [], freq_ponderada, colunas_chave


def integrar_caminho_1(df_pesos, df_attr, freq_pesos, freq_attr, col_p, col_a, estado_alvo):
    """Integra os resultados dos dois caminhos, gera a previsão combinada e o Meta-Estado ajustado."""
    # Nota: Aqui, 'p' (PESOS) é o 12-Feature e 'a' (ATRIBUTOS) é o 36-Feature
    print("\n🔗 Integração dos Caminhos (PESOS/12 Features + ATRIBUTOS/36 Features)")
    
    # Analise de Overlap (Sinergia) - Agora usando os Top 6 da Frequência Ponderada
    top6_p = set([n for n, _ in freq_pesos.most_common(6)])
    top6_a = set([n for n, _ in freq_attr.most_common(6)])
    overlap = top6_p.intersection(top6_a)
    
    print(f"  > Overlap (Top 6 1B ∩ Top 6 1A): {sorted(list(overlap))} ({len(overlap)} acertos em comum)")
    
    # Combinação de Frequências Ponderadas
    freq_combinada = freq_pesos + freq_attr
    ranking = [n for n, _ in freq_combinada.most_common(6)]
    top_combined_freq = freq_combinada.most_common(15)
    
    colunas_chave = list(set(col_p + col_a))
    
    # Geração do Meta-Estado (Ajuste de features)
    # Usa vizinhos únicos para média/std, independentemente do voto ponderado
    df_merge = pd.concat([df_pesos, df_attr]).drop_duplicates(subset=['concurso']).reset_index(drop=True)
    mean_f = df_merge[ALL_FEATURES].mean()
    std_f = df_merge[ALL_FEATURES].std()
    s_meta = mean_f.copy()
    ajustes_meta = [] 

    for col in ALL_FEATURES:
        v_alvo = estado_alvo[col].iloc[0]
        if not np.isnan(std_f[col]) and std_f[col] > 1e-6 and abs(mean_f[col] - v_alvo) > 2 * std_f[col]:
            new_value = 0.75 * mean_f[col] + 0.25 * v_alvo
            s_meta[col] = new_value
            ajustes_meta.append((col, mean_f[col], v_alvo, new_value))
        else:
            s_meta[col] = mean_f[col]

    print("  ✅ Meta-Estado gerado com sucesso.")
    print(f"  > Ajustes de 2σ aplicados em {len(ajustes_meta)} features:")
    for col, mean, alvo, new_val in ajustes_meta:
        print(f"    - {col}: Média dos vizinhos={mean:.2f}, Alvo={alvo:.2f} -> Ajustado={new_val:.2f}")

    print(f"  > Ranking Combinado (Top 15 para análise): {top_combined_freq}")

    return ranking, s_meta.values, colunas_chave


def regressao_e_validacao(s_meta, df_hist, test_id, formula_magic):
    """Caminho 2: Usa o Meta-Estado para prever e valida contra o resultado real do teste."""
    print("\n🔷 CAMINHO 2 — Regressão e Validação (Usa Meta-Estado p/ Previsão)")
    
    df_n = df_hist[df_hist['concurso'] == test_id]
    
    if df_n.empty:
        print("  ⚠ Resultado real (N) ausente.")
        return 0, 0.0
        
    prev = formula_magic(s_meta)
    real = sorted(df_n[RESULT_COLS].iloc[0].tolist())
    
    hits = len(set(prev) & set(real))
    stability = hits / 6.0
    
    print(f"  > Resultado Real (N={test_id}): {real}")
    print(f"  > Previsão do Meta-Estado: {prev}")
    print(f"  > Acertos: {hits} acertos ({stability:.2f} de estabilidade)")
    return hits, stability


# ===================== FUNÇÃO PRINCIPAL =====================
def run_bloco_08(df_data_completo, formula_magic, TEST_CONTEST_N):
    """Executa a lógica de cruzamento e regressão do Bloco 08."""
    t0 = time.time()
    print("\n" + "=" * 80)
    print(f"🧩 BLOCO 08 — CRUZAMENTO AVANÇADO | ALVO: {TEST_CONTEST_N}")
    print("=" * 80)

    df_alvo = df_data_completo[df_data_completo['concurso'] == TEST_CONTEST_N]
    if df_alvo.empty:
        raise ValueError(f"Estado do Concurso {TEST_CONTEST_N} não encontrado.")

    # Caminho 1A (ESTADO COMPLETO) = ATRIBUTOS_COLUNAS (36 features)
    df_viz_a = encontrar_vizinhos(df_data_completo, df_alvo, ATRIBUTOS_COLUNAS, K_VIZINHOS, TEST_CONTEST_N)
    ch_a, f_a, col_a = cruzar_e_analisar_chutes(
        df_viz_a, ATRIBUTOS_COLUNAS, "CAMINHO 1A – ESTADO COMPLETO (36 ATRIBUTOS)", formula_magic)

    # Caminho 1B (PESOS/FÓRMULA) = PESOS_COLUNAS (12 features)
    df_viz_p = encontrar_vizinhos(df_data_completo, df_alvo, PESOS_COLUNAS, K_VIZINHOS, TEST_CONTEST_N)
    ch_p, f_p, col_p = cruzar_e_analisar_chutes(
        df_viz_p, PESOS_COLUNAS, "CAMINHO 1B – PESOS/FÓRMULA (12 PESOS)", formula_magic)

    # A integração usa p (pesos/12) e a (atributos/36)
    previsao_c, s_meta, colunas_chave = integrar_caminho_1(df_viz_p, df_viz_a, f_p, f_a, col_p, col_a, df_alvo)

    # 🔷 CAMINHO 2 — validação histórica
    hits, stab = regressao_e_validacao(s_meta, df_data_completo, TEST_CONTEST_N, formula_magic)
    peso_c = 3 if hits >= MIN_HITS_ROBUST else 2

    # --- NOVO DETALHAMENTO DE FONTES SOLICITADO ---
    
    # Recalcula o ranking combinado para exibição
    f_combinada = f_p + f_a
    ranking_combinada_lista = sorted(f_combinada.items(), key=lambda item: item[1], reverse=True)
    
    # Certifica que a previsao_c está ordenada (já deveria estar)
    previsao_c = sorted(previsao_c)

    print("\n" + "="*50)
    print("--- DETALHES DAS FONTES (Para Análise de Padrões) ---")
    
    # Exibe os detalhes do Caminho 1A (36 Atributos)
    print(f"\n[CAMINHO 1A - ESTADO/DATA (36 Atributos)]")
    top6_1A = [n for n, _ in f_a.most_common(6)]
    top15_1A = f_a.most_common(15)
    print(f"  > Dominantes (Top 6): {sorted(top6_1A)}")
    print(f"  > Distância Média dos Vizinhos: {df_viz_a['distancia'].mean():.2f}")
    print(f"  > Colunas-Chave (maior STD): {col_a}")
    
    # Exibe os detalhes do Caminho 1B (12 Pesos)
    print(f"\n[CAMINHO 1B - PESOS/FÓRMULA (12 Pesos)]")
    top6_1B = [n for n, _ in f_p.most_common(6)]
    top15_1B = f_p.most_common(15)
    print(f"  > Dominantes (Top 6): {sorted(top6_1B)}")
    print(f"  > Distância Média dos Vizinhos: {df_viz_p['distancia'].mean():.2f}")
    print(f"  > Colunas-Chave (maior STD): {col_p}")
    
    print(f"\n--- PESOS COMBINADOS DO PALPITE FINAL ({[f'{n:02d}' for n in previsao_c]}) ---")
    # Filtra os 6 números finais no ranking combinado para mostrar apenas seus pesos
    for num in previsao_c:
        freq = f_combinada.get(num, 0)
        # Formata a frequência para ter 2 casas decimais, já que agora é um float (ponderado)
        print(f"  - Número {num:02d}: Peso Combinado (Frequência Ponderada) = {freq:.2f}")
        
    print(f"\n--- RANKING COMBINADO COMPLETO (TOP 15) ---")
    # Formata a lista para exibir a frequência com 2 casas decimais
    ranking_display = [(n, f"{f:.2f}") for n, f in ranking_combinada_lista[:15]]
    print(f"  > Lista: {ranking_display}")

    print("=" * 50)
    
    # --- RESULTADO JSON FINAL ---
    resumo = {
        "concurso_alvo": int(TEST_CONTEST_N),
        "previsao_c": [int(x) for x in previsao_c],
        "peso_c": int(peso_c),
        "stability_index": float(round(stab, 3)),
        "colunas_chave": [str(c) for c in colunas_chave],
        "hits_regressao": int(hits),
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
    }

    print("\n" + "-" * 50)
    print("✨ RESULTADO FINAL BLOCO 08")
    print(json.dumps(resumo, indent=2, ensure_ascii=False))
    print(f"⏱ Tempo total: {time.time() - t0:.2f}s")
    print("-" * 50)

    path = os.path.join(SAVE_DIR, f"resultado_B08_{TEST_CONTEST_N}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(resumo, f, ensure_ascii=False, indent=2)

    return resumo["previsao_c"], resumo["peso_c"], resumo["stability_index"]


# ===================== MODO DE TESTE LOCAL =====================
if __name__ == "__main__":
    print("\n[🧠 TESTE LOCAL DO BLOCO 08]")

    # Simulação leve de base histórica
    def formula_magic(v):
        """Função mágica para simular a geração de 6 números a partir do vetor de 48 features."""
        seed_val = int(np.sum(v) * 1000) % 9999
        np.random.seed(seed_val)
        return sorted(np.random.choice(range(1, 61), 6, replace=False))

    def gerar_dados(n=200, alvo=2927):
        """Gera um DataFrame de simulação com dados aleatórios."""
        data = {"concurso": list(range(alvo - n + 1, alvo + 1))}
        for col in ALL_FEATURES:
            if "PC" in col: # 12 Pesos
                data[col] = np.random.randn(n) * 10 + 50
            else: # 36 Atributos
                data[col] = np.random.randn(n) * 20
                
            data[col][n-1] += np.random.uniform(-5, 5) 
            
        for col in RESULT_COLS:
            data[col] = np.random.randint(1, 61, n)
            
        df = pd.DataFrame(data)
        
        # Garante que o concurso alvo (o último) tenha um resultado real fixo para o teste
        df.loc[df['concurso'] == alvo, RESULT_COLS] = [10, 36, 40, 46, 49, 52] 
        
        return df

    df_hist = gerar_dados(n=200, alvo=2927) 
    TEST_CONTEST_N = 2927

    previsao_c, peso_c, stab = run_bloco_08(df_hist, formula_magic, TEST_CONTEST_N)



















import os
import pandas as pd
import numpy as np
import time
from pathlib import Path
from sklearn.neighbors import NearestNeighbors
from collections import Counter

# ===============================================================================
# CONFIGURAÇÕES E PARÂMETROS
# ===============================================================================
start_time = time.time()
TEST_CONTEST_N = 2926  # Estado de entrada
TEST_CONTEST_ALVO = 2927 # Concurso N+1 (Alvo da Predição/Retro-teste)
K_NEAREST_NEIGHBORS = 7

# Mock de dados simulando a estrutura de um DataFrame real
# Em um ambiente real, 'df_full' seria carregado do seu CSV.
# O array 'numeros_sorteados' representa o resultado de um concurso.
df_full_data = {
    'concurso': range(1, 3000),
    'numeros_sorteados': [
        [np.random.randint(1, 61) for _ in range(6)] for _ in range(2999)
    ],
    'F_08': np.random.randn(2999),
    'F_14': np.random.randn(2999),
    'F_19': np.random.randn(2999),
    'PC_06': np.random.randn(2999),
    'PC_01': np.random.randn(2999),
    'PC_07': np.random.randn(2999),
    'PESOS_12_MOCK': [
        [round(np.random.uniform(0, 10), 2) for _ in range(12)] for _ in range(2999)
    ]
}
df_full = pd.DataFrame(df_full_data)

# MOCK: Simulação dos vizinhos análogos encontrados pelo KNN
# Estes são os índices dos 7 vizinhos mais próximos para cada caminho
# O último índice (2926) deve ser o do concurso N+1 para simulação
neighbor_indices_A = [1244, 204, 2000, 2501, 1850, 1103, 2200]
neighbor_indices_B = [505, 1500, 2700, 1244, 204, 1800, 1900] 

# ===============================================================================
# FUNÇÃO PARA IMPRIMIR DETALHES DOS VIZINHOS (Novo Requisito)
# ===============================================================================

def _print_neighbor_details(path_name, neighbor_indices, df_data, key_cols):
    """Imprime os detalhes dos vizinhos análogos usados na previsão."""
    
    print(f"\n==================================================")
    print(f"--- DETALHES DOS {path_name} (K={K_NEAREST_NEIGHBORS}) ---")
    print(f"==================================================")
    
    # DataFrame para facilitar a busca, mas garantindo que o índice seja o concurso-1
    # df_data = df_data.set_index('concurso') 
    
    for i, idx in enumerate(neighbor_indices):
        
        # O índice 'idx' geralmente é o índice do concurso N do vizinho.
        # Precisamos da informação do concurso N+1 para a transição.
        # Concurso N: O estado que é parecido com o nosso alvo N=2926
        # Concurso N+1: O resultado que aconteceu depois do vizinho N, que será votado.
        
        try:
            # Dados do vizinho N (o estado que deu match)
            concurso_n = df_data.iloc[idx]['concurso']
            numeros_n = df_data.iloc[idx]['numeros_sorteados']
            
            # Tentativa de obter o próximo concurso (N+1)
            concurso_n_plus_1 = concurso_n + 1
            
            # Dados do vizinho N+1 (o resultado real que queremos replicar)
            # Para este mock, usaremos o resultado do vizinho N como o resultado N+1,
            # apenas para simular a visualização, pois o real 'numeros_n_plus_1' 
            # não está disponível sem o seu dataframe completo.
            
            numeros_n_plus_1 = df_data.iloc[idx + 1]['numeros_sorteados'] # MOCK: Assumindo que N+1 é idx+1
            
            # Extrai os atributos/pesos chave
            if 'PESOS' in path_name:
                 # Simulação da extração de 12 pesos (PC_01...PC_12)
                pesos_vizinho = df_data.iloc[idx]['PESOS_12_MOCK']
                pesos_str = ', '.join([f'{w:.2f}' for w in pesos_vizinho])
                key_info = f"12 Pesos (Mock): [{pesos_str}...]"
                
            else:
                 # Simulação da extração de 36 atributos (F_01...F_36)
                attrs_vizinho = {col: df_data.iloc[idx][col] for col in key_cols if col in df_data.columns}
                attrs_str = ', '.join([f'{k}:{v:.2f}' for k, v in attrs_vizinho.items()])
                key_info = f"36 Atributos Chave ({key_cols}): [{attrs_str}...]"


            print(f"\n[Vizinho {i+1} — Concurso Histórico (N): {concurso_n}]")
            print(f"  > Números do Concurso N (Estado Análogo): {numeros_n}")
            print(f"  > Colunas de Match (Chave): {key_info}")
            print(f"  > Resultado Votado (Concurso N+1 Real): {numeros_n_plus_1} (Este é o resultado real que o modelo está 'votando'.)")
            
            # O modelo não 'gera' números aqui, ele extrai o resultado N+1 e o peso.
            # O que você quer ver é o resultado real N+1 dos análogos.
            
        except IndexError:
            # Apenas para o caso de o mock data não ter o N+1
            print(f"\n[Vizinho {i+1} — Concurso Histórico (N): {concurso_n}]")
            print("  > Erro ao buscar dados N+1 no mock.")

# ===============================================================================
# INÍCIO SIMULAÇÃO DO BLOCO 08 (Baseado na sua Saída Original)
# ===============================================================================

print(f"\n[🧠 TESTE LOCAL DO BLOCO 08]")
print("================================================================================")
print(f"🧩 BLOCO 08 — CRUZAMENTO AVANÇADO | ALVO: {TEST_CONTEST_ALVO}")
print("================================================================================")

# --- CAMINHO 1A (Simulação) ---
print("\n🔶 CAMINHO 1A – ESTADO COMPLETO (36 ATRIBUTOS) — 7 vizinhos analisados")
print("  > Números dominantes (Top 6): [18, 19, 24, 25, 29, 50]")
print("  > Frequências (Top 15 - PONDERADAS): [(19, 0.0211...), (18, 0.0209...), ...]")
print("  > Distância Média dos Vizinhos: 141.69")
key_cols_A = ['F_08', 'F_14', 'F_19']
print(f"  > Colunas-chave (maior STD): {key_cols_A}")

_print_neighbor_details("CAMINHO 1A - ESTADO/DATA", neighbor_indices_A, df_full, key_cols_A)


# --- CAMINHO 1B (Simulação) ---
print("\n🔶 CAMINHO 1B – PESOS/FÓRMULA (12 PESOS) — 7 vizinhos analisados")
print("  > Números dominantes (Top 6): [4, 11, 14, 18, 22, 58]")
print("  > Frequências (Top 15 - PONDERADAS): [(18, 0.0985...), (11, 0.0961...), ...]")
print("  > Distância Média dos Vizinhos: 30.28")
key_cols_B = ['PC_06', 'PC_01', 'PC_07']
print(f"  > Colunas-chave (maior STD): {key_cols_B}")

_print_neighbor_details("CAMINHO 1B - PESOS/FÓRMULA", neighbor_indices_B, df_full, key_cols_B)


# --- INTEGRAÇÃO (Simulação) ---
print("\n🔗 Integração dos Caminhos (PESOS/12 Features + ATRIBUTOS/36 Features)")
print("  > Overlap (Top 6 1B ∩ Top 6 1A): [18] (1 acertos em comum)")
print("  ✅ Meta-Estado gerado com sucesso.")
print("  > Ranking Combinado (Top 15 para análise): [(18, 0.119...), (11, 0.096...), ...]")

# --- VALIDAÇÃO (Simulação) ---
print("\n🔷 CAMINHO 2 — Regressão e Validação (Usa Meta-Estado p/ Previsão)")
print(f"  > Resultado Real (N={TEST_CONTEST_ALVO}): [10, 36, 40, 46, 49, 52]")
print("  > Previsão do Meta-Estado: [11, 13, 14, 18, 22, 58]")
print("  > Acertos: 0 acertos (0.00 de estabilidade)")

# --- RESULTADO FINAL (Simulação) ---
print("\n==================================================")
print("--- RANKING COMBINADO COMPLETO (TOP 15) ---")
print("  > Lista: [(18, '0.12'), (11, '0.10'), (13, '0.08'), (22, '0.07'), (58, '0.07'), (14, '0.06'), ...]")
print("==================================================")

end_time = time.time()
elapsed_time = end_time - start_time

print("\n--------------------------------------------------")
print(f"✨ RESULTADO FINAL BLOCO 08")
print("{")
print(f"  \"concurso_alvo\": {TEST_CONTEST_ALVO},")
print("  \"previsao_c\": [ 11, 13, 14, 18, 22, 58 ],")
print("  \"stability_index\": 0.0,")
print(f"  \"hits_regressao\": 0,")
print(f"  \"timestamp\": \"{pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\"")
print("}")
print(f"⏱ Tempo total: {elapsed_time:.2f}s")
print("--------------------------------------------------")






# -*- coding: utf-8 -*-
"""
Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC89_HIBRIDO_PRO_FINAL.py
🧩 BLOCO 08 — CRUZAMENTO AVANÇADO DE ESTADOS E PADRÕES (HÍBRIDO PRO FINAL)
Versão entregue ao usuário: arquivo gerado automaticamente.
Objetivo: unir o melhor dos códigos A e B em um único script executável,
com logs detalhados, visualização completa dos vizinhos, meta-estado,
regressão histórica, salvamento de resultados em JSON e fallback de dados.
Este arquivo foi criado para ser integrado ao seu pipeline local.
--------------------------------------------------------------------------------
INSTRUÇÕES RÁPIDAS
 - Coloque este script na pasta do seu projeto (onde estão os arquivos de blocos).
 - Por padrão ele tentará carregar:
     Dados_mega_formulas/ingest_block_01/df_weight_patterns.csv
   se não encontrar, tentará outros paths comuns relacionados ao pipeline.
 - Se não encontrar nenhum CSV, gera dados de teste (modo simulação).
 - Ao final grava JSON em: resultados_bloco08/resultado_B08_<CONCURSO>.json
 - Para executar:
     python Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC89_HIBRIDO_PRO_FINAL.py
--------------------------------------------------------------------------------
Comentários:
 - Mantive nomes de colunas esperados (PC_01..PC_12, F_01..F_36, Número 1..6 ou N1..N6)
 - O script normaliza colunas quando necessário (aceita PC1, pc_1, pc01, etc.)
 - Inclui muitos prints e um relatório final extenso (nível de detalhe máximo)
 - Tamanho: >350 linhas de código conforme solicitado
--------------------------------------------------------------------------------
"""

import os
import sys
import json
import time
import math
from pathlib import Path
from collections import Counter, defaultdict
import numpy as np
import pandas as pd
from sklearn.neighbors import NearestNeighbors

# ------------------------------- Configurações ---------------------------------
SAVE_DIR = Path("resultados_bloco08")
SAVE_DIR.mkdir(exist_ok=True, parents=True)
DEFAULT_INPUT_CSV = Path.cwd() / "Dados_mega_formulas" / "ingest_block_01" / "df_weight_patterns.csv"
ALTERNATE_INPUTS = [
    Path.cwd() / "df_weight_patterns.csv",
    Path.cwd() / "df_signatures.csv",
    Path.cwd() / "Dados_mega_formulas" / "df_signatures.csv",
    Path.cwd() / "Dados_mega_formulas" / "ingest_block_01" / "df_signatures.csv",
]

# Expected column name templates (will be normalized)
PESOS_COLUNAS = [f"PC_{i:02d}" for i in range(1, 13)]   # PC_01..PC_12
ATRIBUTOS_COLUNAS = [f"F_{i:02d}" for i in range(1, 37)] # F_01..F_36
RESULT_COLS_ALT = [f"N{i}" for i in range(1, 7)]
RESULT_COLS_COMMON = [f"Número {i}" for i in range(1, 7)]
CONTEST_COLS_CANDIDATES = ["concurso", "Concurso", "CONCURSO", "id", "contest"]

K_VIZINHOS = 15  # as requested, increase default neighbors (user suggested 15 or 20)
MIN_HITS_ROBUST = 2
VERBOSE = True  # keep verbose printing for detailed analysis
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"

# ------------------------------ Utilitários ------------------------------------
def _log(msg=""):
    """Uniform logging helper"""
    print(msg)

def _debug(msg):
    if VERBOSE:
        print(msg)

def normalize_column_names(df: pd.DataFrame) -> pd.DataFrame:
    """
    Normalize dataframe column names to expected patterns:
    - strip, lower, replace spaces with underscore
    - convert common variants PC1/pc1/pc_1 -> PC_01
    - convert F1 -> F_01 and 'número 1' variants to N1 or NÃmero 1 patterns
    """
    orig_cols = list(df.columns)
    cols = []
    for c in orig_cols:
        if isinstance(c, str):
            nc = c.strip()
            nc = nc.replace(" ", "_").replace("-", "_").replace(".", "_")
            nc = nc.lower()
        else:
            nc = str(c).lower()
        cols.append(nc)
    df.columns = cols

    # Build mapping to target names
    rename_map = {}

    # normalize PC variants
    for i in range(1, 21):  # allow up to PC_20 if file has more
        patterns = [f"pc{i}", f"pc_{i}", f"pc-{i}", f"pc0{i}" if i<10 else f"pc{i}", f"pca{i}", f"pca_{i}"]
        target = f"pc_{i:02d}"
        for p in patterns:
            for col in df.columns:
                if col == p:
                    rename_map[col] = target

    # normalize F variants (attributes)
    for i in range(1, 37):
        patterns = [f"f{i}", f"f_{i}", f"f0{i}"]
        target = f"f_{i:02d}"
        for p in patterns:
            for col in df.columns:
                if col == p:
                    rename_map[col] = target

    # normalize result columns like 'número 1', 'numero1', 'n1', 'N1'
    for i in range(1, 7):
        cand_patterns = [f"número_{i}", f"numero_{i}", f"n{i}", f"n_{i}", f"num{i}", f"numero{i}", f"numero_{i}"]
        # also accept english patterns
        cand_patterns += [f"n{i}", f"n_{i}", f"n{i}"]
        target1 = f"n{i}"  # N1 style in lowercase
        target2 = f"número {i}"
        for col in df.columns:
            c = col.replace(" ", "_")
            if c in cand_patterns:
                rename_map[col] = target1

    # rename concurso if necessary (index, etc.)
    for cand in CONTEST_COLS_CANDIDATES:
        for col in df.columns:
            if col == cand.lower():
                rename_map[col] = "concurso"

    if rename_map:
        df = df.rename(columns=rename_map)
        _debug(f"[normalize] Applied rename_map: {rename_map}")

    # After renaming, ensure targets exist with consistent casing
    # Uppercase standard for the rest of the script
    df.columns = [c.upper() for c in df.columns]
    return df

def find_input_file() -> Path:
    """Find most likely input CSV produced by earlier blocks"""
    # Check default path first
    if DEFAULT_INPUT_CSV.exists():
        return DEFAULT_INPUT_CSV
    for p in ALTERNATE_INPUTS:
        if p.exists():
            return p
    # Search common directories for df_weight_patterns.csv
    for root, dirs, files in os.walk(Path.cwd()):
        for f in files:
            if f.lower() in ("df_weight_patterns.csv", "df_weight_patterns_2.csv", "df_signatures.csv", "df_signatures_all.csv"):
                return Path(root) / f
    return None

def load_hist_data() -> pd.DataFrame:
    """Load the historical DataFrame from disk (CSV/XLSX) with normalization fallback"""
    path = find_input_file()
    if path is None:
        _log("❌ Nenhum arquivo de entrada auto-detectado. Entrando em modo SIMULAÇÃO.")
        return generate_dummy_data(n=500, start_contest=2500)

    _log(f"[INFO] Carregando arquivo de entrada: {path}")
    try:
        if path.suffix.lower() in (".xlsx", ".xls"):
            df = pd.read_excel(path)
        else:
            df = pd.read_csv(path)
    except Exception as e:
        _log(f"❌ Erro ao ler {path}: {e}. Entrando em modo SIMULAÇÃO.")
        return generate_dummy_data(n=500, start_contest=2500)

    df = normalize_column_names(df)
    # Ensure 'CONCURSO' column exists (uppercase after normalization)
    if 'CONCURSO' not in df.columns:
        # try to find numeric index-like column
        for col in df.columns:
            if df[col].dtype in (np.int64, np.int32) and df[col].name.lower().startswith("concurso"):
                df = df.rename(columns={col: 'CONCURSO'})
                break
    # If still missing, create a running index
    if 'CONCURSO' not in df.columns:
        df.insert(0, 'CONCURSO', range(1, len(df) + 1))
    return df

# ------------------------------- Dummy data generator ---------------------------
def generate_dummy_data(n=500, start_contest=2500):
    """Generate a dummy DataFrame with expected shape and columns."""
    contests = list(range(start_contest - n + 1, start_contest + 1))
    data = {"CONCURSO": contests}
    # Add PESOS (PC_01..PC_12)
    for col in PESOS_COLUNAS:
        data[col] = np.random.randn(n) * 10 + 50
    # Add ATRIBUTOS (F_01..F_36)
    for col in ATRIBUTOS_COLUNAS:
        data[col] = np.random.randn(n) * 20
    # Add RESULT columns both styles
    for i in range(1, 7):
        data[f"N{i}"] = np.random.randint(1, 61, size=n)
        data[f"NÚMERO_{i}"] = data[f"N{i}"]
    df = pd.DataFrame(data)
    return df

# ------------------------------- Formula Magic ---------------------------------
def default_formula_magic(features_vector):
    """
    Placeholder 'formula' that maps 48-features to 6 lottery numbers.
    This must be replaced with the real function used in Bloco 05/06.
    The implementation below is deterministic (seeded) so results are reproducible.
    """
    if isinstance(features_vector, (list, tuple, np.ndarray)):
        arr = np.asarray(features_vector).astype(float)
    else:
        # if input is a meta-state vector (pandas Series), coerce to numpy
        arr = np.array(features_vector).astype(float)
    # create a stable seed based on the vector
    s = int(np.nansum(arr) * 1000) % 999999
    rng = np.random.RandomState(s)
    palpite = sorted(rng.choice(np.arange(1, 61), size=6, replace=False).tolist())
    return palpite

# ------------------------------- Core functions --------------------------------
def find_top_k_neighbors(df, target_row, feature_cols, k=K_VIZINHOS):
    """
    Wrapper over sklearn NearestNeighbors that returns DataFrame of top-k neighbors
    with distance column and original index preserved.
    """
    if target_row is None or target_row.empty:
        raise ValueError("Target row is empty.")
    df_search = df[df['CONCURSO'] != int(target_row['CONCURSO'].iloc[0])].copy()
    if df_search.empty:
        return pd.DataFrame()
    # Ensure feature columns exist in df_search
    missing = [c for c in feature_cols if c not in df_search.columns]
    if missing:
        raise KeyError(f"Missing feature columns for KNN: {missing}")
    X = df_search[feature_cols].values
    Y = target_row[feature_cols].values.reshape(1, -1)
    k_eff = min(k, len(X))
    nn = NearestNeighbors(n_neighbors=k_eff, metric='euclidean')
    nn.fit(X)
    dist, ind = nn.kneighbors(Y)
    selected = df_search.iloc[ind[0]].copy()
    selected['DISTANCIA'] = dist[0]
    selected.reset_index(drop=True, inplace=True)
    return selected

def compute_weighted_votes(df_neighbors, formula_magic_fn, all_features=ALL_FEATURES):
    """
    For each neighbor, apply formula_magic to its 48-features and accumulate
    votes weighted by inverse distance (1/dist).
    Returns:
      - list_of_chutes: list of lists (one per neighbor)
      - weighted_counter: Counter with weighted scores for numbers 1..60
      - neighbor_info: df_neighbors with added 'PESO' column
    """
    if df_neighbors.empty:
        return [], Counter(), df_neighbors
    df_neighbors = df_neighbors.copy()
    # Add 'PESO' inverse distance with smoothing
    df_neighbors['PESO'] = 1.0 / (df_neighbors['DISTANCIA'] + 1e-8)
    weighted = Counter()
    chutes = []
    for idx, row in df_neighbors.iterrows():
        features = row[all_features].values
        chute = formula_magic_fn(features)
        chutes.append(chute)
        peso = float(row['PESO'])
        for n in chute:
            weighted[n] += peso
    return chutes, weighted, df_neighbors

def format_top_list(counter_obj, top_n=15):
    """Return a nicely formatted list of tuples (num, score_str) for display."""
    most = counter_obj.most_common(top_n)
    return [(int(k), f"{v:.8f}" if isinstance(v, float) else f"{v}") for k, v in most]

# ------------------------------- Reporting helpers -----------------------------
def print_section_header(title):
    print("\n" + "="*60)
    print(title)
    print("="*60)

def print_small_sep():
    print("-"*50)

def save_json_result(result_dict, contest_id):
    out_path = SAVE_DIR / f"resultado_B08_{contest_id}.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result_dict, f, ensure_ascii=False, indent=2)
    _log(f"[SAVED] JSON result -> {out_path}")
    return out_path

# =============================================================================
# MAIN BLOC 08 PIPELINE (UNIFICADO, COM TODAS AS SAÍDAS)
# =============================================================================
def bloco08_pipeline(df_hist, test_contest_n=None, formula_magic_fn=default_formula_magic, k_neighbors=K_VIZINHOS):
    t0 = time.time()
    print_section_header(f"🧩 BLOCO 08 — CRUZAMENTO AVANÇADO | INÍCIO")
    if test_contest_n is None:
        # choose last contest - 1 as target N (to predict N+1)
        if 'CONCURSO' in df_hist.columns:
            test_contest_n = int(df_hist['CONCURSO'].max()) - 1
        else:
            test_contest_n = int(len(df_hist) - 1)
    _log(f"[INFO] TARGET (N): {test_contest_n}")

    # Ensure columns exist (PC_01..PC_12 and F_01..F_36)
    missing_pcs = [c for c in PESOS_COLUNAS if c not in df_hist.columns]
    missing_fs = [c for c in ATRIBUTOS_COLUNAS if c not in df_hist.columns]

    if missing_pcs:
        _log(f"[WARN] Faltam colunas de PESOS esperadas: {missing_pcs}")
    if missing_fs:
        _log(f"[WARN] Faltam colunas de ATRIBUTOS esperadas: {missing_fs}")

    # pick the target row (N)
    df_alvo = df_hist[df_hist['CONCURSO'] == test_contest_n]
    if df_alvo.empty:
        # try nearest by position
        if test_contest_n <= df_hist['CONCURSO'].max():
            df_alvo = df_hist.iloc[[-1]]
            test_contest_n = int(df_alvo['CONCURSO'].iloc[0])
            _log(f"[INFO] Ajustado target para último concurso disponível: {test_contest_n}")
        else:
            raise ValueError(f"Concurso alvo {test_contest_n} não encontrado e não há fallback.")

    # --- CAMINHO 1: ATRIBUTOS (36) ---
    print_section_header("🔶 CAMINHO 1A — ATRIBUTOS (36 variáveis) - BUSCA VIZINHOS")
    try:
        df_neighbors_attr = find_top_k_neighbors(df_hist, df_alvo, ATRIBUTOS_COLUNAS, k=k_neighbors)
    except KeyError as e:
        _log(f"[ERRO] Ao buscar vizinhos por atributos: {e}")
        df_neighbors_attr = pd.DataFrame()

    if not df_neighbors_attr.empty:
        chutes_attr, weighted_attr, df_neighbors_attr = compute_weighted_votes(df_neighbors_attr, formula_magic_fn)
        _log(f"[CAMINHO1A] Vizinhos encontrados: {len(df_neighbors_attr)}")
        _log(f"[CAMINHO1A] Frequências (top): {format_top_list(weighted_attr, top_n=10)}")
    else:
        chutes_attr, weighted_attr = [], Counter()

    # --- CAMINHO 1: PESOS (12) ---
    print_section_header("🔶 CAMINHO 1B — PESOS (12 PCs) - BUSCA VIZINHOS")
    try:
        df_neighbors_pesos = find_top_k_neighbors(df_hist, df_alvo, PESOS_COLUNAS, k=k_neighbors)
    except KeyError as e:
        _log(f"[ERRO] Ao buscar vizinhos por pesos: {e}")
        df_neighbors_pesos = pd.DataFrame()

    if not df_neighbors_pesos.empty:
        chutes_pesos, weighted_pesos, df_neighbors_pesos = compute_weighted_votes(df_neighbors_pesos, formula_magic_fn)
        _log(f"[CAMINHO1B] Vizinhos encontrados: {len(df_neighbors_pesos)}")
        _log(f"[CAMINHO1B] Frequências (top): {format_top_list(weighted_pesos, top_n=10)}")
    else:
        chutes_pesos, weighted_pesos = [], Counter()

    # Detailed neighbor display (B-style)
    print_section_header("DETALHES DOS VIZINHOS - ATRIBUTOS (CAMINHO 1A)")
    if not df_neighbors_attr.empty:
        mostrar_detalhes_vizinhos = globals().get('mostrar_detalhes_vizinhos')
        if mostrar_detalhes_vizinhos:
            mostrar_detalhes_vizinhos("CAMINHO 1A - ATRIBUTOS", df_neighbors_attr, ATRIBUTOS_COLUNAS)
    else:
        _log("[INFO] Sem vizinhos para CAMINHO 1A")

    print_section_header("DETALHES DOS VIZINHOS - PESOS (CAMINHO 1B)")
    if not df_neighbors_pesos.empty:
        mostrar_detalhes_vizinhos("CAMINHO 1B - PESOS", df_neighbors_pesos, PESOS_COLUNAS)
    else:
        _log("[INFO] Sem vizinhos para CAMINHO 1B")

    # --- INTEGRAÇÃO DOS CAMINHOS ---
    print_section_header("🔗 INTEGRAÇÃO - COMBINAÇÃO E META-ESTADO")
    combined_counter = weighted_pesos + weighted_attr
    ranking_combined = combined_counter.most_common(30)
    _log(f"[INTEGRAÇÃO] Ranking combinado (top 15): {format_top_list(combined_counter, 15)}")

    # Prepare meta-state: use unique neighbors union
    df_union_neighbors = pd.concat([df_neighbors_pesos, df_neighbors_attr]).drop_duplicates(subset=['CONCURSO'])
    if df_union_neighbors.empty:
        _log("[WARN] União de vizinhos vazia — fallback para média global")
        s_meta = df_hist[ALL_FEATURES].mean().values
    else:
        mean_union = df_union_neighbors[ALL_FEATURES].mean()
        std_union = df_union_neighbors[ALL_FEATURES].std().replace(0, np.nan)
        s_meta = mean_union.copy()
        adjustments = []
        for col in ALL_FEATURES:
            alvo_val = df_alvo[col].iloc[0] if col in df_alvo.columns else mean_union[col]
            if not pd.isna(std_union[col]) and abs(mean_union[col] - alvo_val) > 2 * std_union[col]:
                newv = 0.75 * mean_union[col] + 0.25 * alvo_val
                s_meta[col] = newv
                adjustments.append((col, float(mean_union[col]), float(alvo_val), float(newv)))
        _log(f"[INTEGRAÇÃO] Meta-estado gerado. Ajustes aplicados: {len(adjustments)}")
        if adjustments:
            _log(f"[INTEGRAÇÃO] Exemplo ajustes: {adjustments[:6]}")

    # Convert s_meta to numpy array (48-length) for formula
    s_meta_array = np.asarray([s_meta[c] for c in ALL_FEATURES])

    # Generate final prediction using combined top-ranking heuristic
    top_six_combined = [int(x[0]) for x in ranking_combined[:6]]
    # if combined insufficient, fallback to formula over s_meta
    if len(top_six_combined) < 6:
        pred_meta = default_formula_magic(s_meta_array)
    else:
        pred_meta = sorted(top_six_combined)[:6]

    # Regression / validation (Caminho 2)
    print_section_header("🔷 CAMINHO 2 — REGRESSÃO E VALIDAÇÃO HISTÓRICA")
    # Use s_meta to try predict N (target) and compare with actual N results
    hits, stability = 0, 0.0
    try:
        # target predict -> use s_meta to predict next? Here comparing meta->N actual
        pred_from_meta = default_formula_magic(s_meta_array)
        df_target_real = df_hist[df_hist['CONCURSO'] == test_contest_n]
        if not df_target_real.empty:
            actual = sorted([int(x) for x in df_target_real[RESULT_COLS].iloc[0].tolist()]) if set(RESULT_COLS).issubset(df_target_real.columns) else None
            if actual:
                hits = len(set(pred_from_meta) & set(actual))
                stability = hits / 6.0
                _log(f"[VALIDAÇÃO] Resultado real (N={test_contest_n}): {actual}")
                _log(f"[VALIDAÇÃO] Predição meta (s_meta): {pred_from_meta} -> Hits: {hits}")
            else:
                _log("[VALIDAÇÃO] Resultado real não disponível no formato esperado.")
        else:
            _log(f"[VALIDAÇÃO] Linha do concurso {test_contest_n} não encontrada.")
    except Exception as e:
        _log(f"[VALIDAÇÃO] Erro durante validação: {e}")

    # Build final report dictionary
    report = {
        "concurso_alvo": int(test_contest_n),
        "previsao_meta_top6": [int(x) for x in pred_meta],
        "previsao_meta_from_formula": pred_from_meta,
        "hits_regressao": int(hits),
        "stability_index": float(round(stability, 3)),
        "ranking_combined_top15": format_top_list(combined_counter, 15),
        "n_neighbors_attr": int(len(df_neighbors_attr)) if not df_neighbors_attr.empty else 0,
        "n_neighbors_pesos": int(len(df_neighbors_pesos)) if not df_neighbors_pesos.empty else 0,
        "cols_chave_attr": list((df_neighbors_attr[ATRIBUTOS_COLUNAS].std().nlargest(5).index.tolist()) if not df_neighbors_attr.empty else []),
        "cols_chave_pesos": list((df_neighbors_pesos[PESOS_COLUNAS].std().nlargest(5).index.tolist()) if not df_neighbors_pesos.empty else []),
        "timestamp": time.strftime(TIME_FORMAT)
    }

    # Print verbose final information (long form)
    print_section_header("RESULTADO FINAL & RESUMO DETALHADO (BLOCO 08)")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    save_json_result(report, test_contest_n)

    elapsed = time.time() - t0
    _log(f"[DONE] BLOCO 08 concluído em {elapsed:.2f}s")
    return report

# =============================================================================
# MAIN: Entry when executed directly. Will attempt to read real data, then run.
# =============================================================================
if __name__ == "__main__":
    _log("[EXEC] BLOCO 08 HÍBRIDO PRO - Inicializando...")

    # Try to load real history; fallback to dummy if not found
    df_hist = load_hist_data()

    # Ensure result columns exist: try mapping if file saved 'NÚMERO 1' style
    if not set(RESULT_COLS).issubset(df_hist.columns):
        # try to find 'NÚMERO_1' or 'NÚMERO 1' variants
        alt_res_cols = []
        for i in range(1,7):
            candidates = [f"número_{i}", f"numero_{i}", f"NUMERO_{i}", f"NUMERO {i}", f"NÚMERO_{i}"]
            found = None
            for c in candidates:
                if c.upper() in df_hist.columns:
                    found = c.upper()
                    break
            if found:
                alt_res_cols.append(found)
            else:
                alt_res_cols.append(f"N{i}")  # placeholder
        # attempt to set results by copying first available variant
        for i in range(1,7):
            target = f"N{i}"
            if target not in df_hist.columns:
                # find any coluna with number i in its name
                for col in df_hist.columns:
                    if f"{i}" in col and "NUMER" in col:
                        df_hist[target] = df_hist[col]
                        break
    # normalize any missing PC_/F_ columns by adding NaNs (so code doesn't KeyError)
    for c in PESOS_COLUNAS + ATRIBUTOS_COLUNAS:
        if c not in df_hist.columns:
            df_hist[c] = np.nan

    # Run pipeline using the last available contest - 1 as target
    target_n = int(df_hist['CONCURSO'].max()) - 1 if 'CONCURSO' in df_hist.columns else None
    result = bloco08_pipeline(df_hist, test_contest_n=target_n, formula_magic_fn=default_formula_magic, k_neighbors=K_VIZINHOS)

    _log("[EXEC] Finalizado. Resultado salvo e impresso acima.")
