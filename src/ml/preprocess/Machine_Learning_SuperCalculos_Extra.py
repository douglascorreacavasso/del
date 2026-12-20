
# [ENCODING FIX] forca stdout/stderr em UTF-8 (evita crash de emoji no cp1252)
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import datetime
import glob
import time
from wsgiref import headers
import pandas
import pandas as pd
import os
import win32com.client as win32 # Biblioteca para interação com Excel no Windows
from openpyxl import load_workbook, Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter # Para trabalhar com nomes de colunas (A, B, Z, etc.)
import win32com.client as win32 # Certifique-se de que win32com.client está importado como 'win32'
from openpyxl.utils.dataframe import dataframe_to_rows
import numpy as np #
from sklearn.linear_model import LinearRegression, Ridge, Lasso, PoissonRegressor
from sklearn.ensemble import RandomForestRegressor
import xgboost as xgb
from sklearn.preprocessing import StandardScaler # Para escalar features se necessário
import warnings
from copy import copy
import re # Adicione esta linha no início do seu script, se ainda não estiver lá
import logging # Adicione esta linha!
import win32com.client
import openpyxl # Para openpyxl.load_workbook
from sklearn.metrics import mean_squared_error, r2_score 
from sklearn.model_selection import train_test_split
from openpyxl.utils import get_column_letter, column_index_from_string
import math
import datetime
from datetime import datetime

# --- Constantes (Certifique-se de que estas estão definidas globalmente no seu script) ---
CAMINHO_ARQUIVO_ORIGEM = os.path.join("dados_sena", "historico_mega_sena.xlsx")
ARQUIVO_SAIDA = os.path.join("dados_sena", "saida_tratada.xlsx")
ABA_ORIGINAL_INPUT = "Sheet1"
ABA_COPIA_PARA_SAIDA = "MegasenaEpreCal"
ABA_PROCESSADA_NOVA = "Numeros"

# Defina esta constante no início do seu script, junto com as outras constantes
ARQUIVO_ORIGEM_ANALISE_MEGA_SENA = os.path.join("dados_sena", "analise_mega_sena.xlsx")
ABA_ORIGEM_ANALISE_MEGA_SENA = "Analise_Por_Concurso"
NOVA_ABA_ANALISE_POR_CONCURSO = "Analise_Por_Concurso" # Nome da nova aba no arquivo de saída

diretorio_dados = 'dados_sena' # Mantenha seu diretório de dados

caminho_origem = ARQUIVO_ORIGEM_ANALISE_MEGA_SENA
caminho_destino = ARQUIVO_SAIDA 

dezena_probabilities = {}  # ou None se preferir inicializar vazio






 # 1. Pares
def preencher_par(linha):
    numeros = linha.get('Números Sorteados', '')
    pares = [int(n) for n in numeros.split(',') if int(n) % 2 == 0]
    return f"{1 if pares else 0},[{','.join(map(str, pares))}]"

# 2. Ímpares
def preencher_impar(linha):
    numeros = linha.get('Números Sorteados', '')
    impares = [int(n) for n in numeros.split(',') if int(n) % 2 != 0]
    return f"{1 if impares else 0},[{','.join(map(str, impares))}]"

# 3. Primos
def preencher_primo(linha):
    def eh_primo(n):
        return n > 1 and all(n % i != 0 for i in range(2, int(n**0.5) + 1))
    numeros = linha.get('Números Sorteados', '')
    primos = [int(n) for n in numeros.split(',') if eh_primo(int(n))]
    return f"{1 if primos else 0},[{','.join(map(str, primos))}]"

# 4. Sequência de 2
def preencher_sequencia2(linha):
    nums = sorted([int(n) for n in linha.get('Números Sorteados', '').split(',')])
    sequencias = [[nums[i], nums[i+1]] for i in range(len(nums)-1) if nums[i+1] - nums[i] == 1]
    primeira = sequencias[0] if sequencias else []
    prob = 0.19 if primeira else 0.00
    return f"{1 if primeira else 0},[{','.join(map(str, primeira))}],{prob:.2f}"

# 5. Sequência de 3
def preencher_sequencia3(linha):
    nums = sorted([int(n) for n in linha.get('Números Sorteados', '').split(',')])
    sequencias = [[nums[i], nums[i+1], nums[i+2]] for i in range(len(nums)-2)
                  if nums[i+1] - nums[i] == 1 and nums[i+2] - nums[i+1] == 1]
    primeira = sequencias[0] if sequencias else []
    prob = 0.14 if primeira else 0.00
    return f"{1 if primeira else 0},[{','.join(map(str, primeira))}],{prob:.2f}"

# 6. Divisíveis
def preencher_divisivel(linha, divisor):
    nums = [int(n) for n in linha.get('Números Sorteados', '').split(',')]
    filtrados = [n for n in nums if n % divisor == 0]
    return f"{1 if filtrados else 0},[{','.join(map(str, filtrados))}]"

# 7. Proximidade com número fixo
def preencher_proximidade(linha, base):
    nums = [int(n) for n in linha.get('Números Sorteados', '').split(',')]
    vizinhos = [n for n in nums if abs(n - base) <= 1]
    prob_passada = 0.07 if vizinhos else 0.00
    prob_futura = 0.03 if vizinhos else 0.00
    return f"{1 if vizinhos else 0},[{','.join(map(str, vizinhos))}],{prob_passada:.2f},{prob_futura:.2f}"

# 8. Prêmio Alto
def preencher_premio_alto(linha):
    premio = linha.get('Premio 6 acertos (R$)', 0)
    nums = linha.get('Números Sorteados', '')
    selecionados = [int(n) for n in nums.split(',')] if premio > 1000000 else []
    prob = 0.21 if selecionados else 0.00
    return f"{1 if selecionados else 0},[{','.join(map(str, selecionados))}],{prob:.2f}"

# 9. Fase da Lua + Signo
def preencher_fase_lua_signo(linha):
    fases = {'Nova': 1, 'Crescente': 2, 'Minguante': 3, 'Cheia': 4}
    signos = {
        'Áries': 1, 'Touro': 2, 'Gêmeos': 3, 'Câncer': 4,
        'Leão': 5, 'Virgem': 6, 'Libra': 7, 'Escorpião': 8,
        'Sagitário': 9, 'Capricórnio': 10, 'Aquário': 11, 'Peixes': 12
    }

    # Pega os valores das colunas
    fase_val = linha.get('Fase Nome', '')
    signo_val = linha.get('Signo Lua', '')

    # 🧩 Correção robusta: trata NaN, None ou float
    if pd.isna(fase_val):
        fase_val = ''
    if pd.isna(signo_val):
        signo_val = ''

    # Garante que são strings antes de usar .strip()
    fase_nome = str(fase_val).strip()
    signo_nome = str(signo_val).strip()

    # Busca códigos numéricos
    fase_num = fases.get(fase_nome, 0)
    signo_num = signos.get(signo_nome, 0)

    # Calcula probabilidades
    prob_fase = 0.12 if fase_num > 0 else 0.00
    prob_signo = 0.18 if signo_num > 0 else 0.00

    # Mantém exatamente o formato original do retorno
    return f"1,{fase_num},{prob_fase:.2f},{signo_num},{prob_signo:.2f}"



#1. Função para montar a matriz Mega-Sena (6 linhas × 10 colunas)
def construir_matriz():
    return [[i + j * 10 + 1 for i in range(10)] for j in range(6)]  # 1 a 60


#🟦 2. Detectar números sorteados em diagonal
def detectar_diagonais(linha):
    matriz = construir_matriz()
    nums = [int(n) for n in linha.get('Números Sorteados', '').split(',')]
    
    # Mapear posições (r, c) dos números sorteados
    posicoes = {}
    for r in range(6):
        for c in range(10):
            valor = matriz[r][c]
            if valor in nums:
                posicoes[valor] = (r, c)

    diagonais = []

    for num in posicoes:
        r, c = posicoes[num]
        sequencia = [num]

        # Diagonal ↘
        for i in range(1, 4):
            r2 = r + i
            c2 = c + i
            if r2 < 6 and c2 < 10:
                valor = matriz[r2][c2]
                if valor in nums:
                    sequencia.append(valor)
                else:
                    break

        if len(sequencia) >= 2:
            diagonais.append(sequencia)

    # Escolher maior diagonal encontrada
    if diagonais:
        maior = max(diagonais, key=len)
        prob = 0.05 + 0.02 * (len(maior) - 2)
        return f"1,[{','.join(map(str, maior))}],{prob:.2f}"
    else:
        return "0,[],0.00"
    

def detectar_diagonal_n(linha, tamanho):
    resultado = detectar_diagonais(linha)
    partes = resultado.split(',')
    nums = partes[1].strip('[]').split(',')

    if len(nums) == tamanho:
        return resultado
    else:
        return "0,[],0.00"




#⬅️ 3. Detectar padrão em “L”
def detectar_padrao_L(linha):
    matriz = construir_matriz()  # Deve retornar uma matriz 6x10 com os números sorteáveis
    try:
        nums = [int(n) for n in linha.get('Números Sorteados', '').split(',')]
    except (ValueError, AttributeError):
        return "0,[],0,0"  # Nenhum padrão detectado

    tipos_encontrados = []

    for r in range(6):
        for c in range(10):
            base = matriz[r][c]

            # L normal (vertical com pé à direita)
            if r + 1 < 6 and c + 1 < 10:
                cima = base
                baixo = matriz[r + 1][c]
                lado = matriz[r + 1][c + 1]
                if all(n in nums for n in [cima, baixo, lado]):
                    tipos_encontrados.append((1, [cima, baixo, lado], r * 10 + c))

            # L deitado (horizontal com pé pra baixo)
            if r + 1 < 6 and c + 2 < 10:
                esq = base
                dir = matriz[r][c + 1]
                perna = matriz[r + 1][c + 1]
                if all(n in nums for n in [esq, dir, perna]):
                    tipos_encontrados.append((2, [esq, dir, perna], r * 10 + c))

            # L invertido (vertical com pé à esquerda)
            if r + 1 < 6 and c - 1 >= 0:
                cima = base
                baixo = matriz[r + 1][c]
                lado = matriz[r + 1][c - 1]
                if all(n in nums for n in [cima, baixo, lado]):
                    tipos_encontrados.append((3, [cima, baixo, lado], r * 10 + c))

            # L invertido deitado (horizontal com pé pra cima)
            if r - 1 >= 0 and c + 2 < 10:
                esq = base
                dir = matriz[r][c + 1]
                perna = matriz[r - 1][c + 1]
                if all(n in nums for n in [esq, dir, perna]):
                    tipos_encontrados.append((4, [esq, dir, perna], r * 10 + c))

    if tipos_encontrados:
        tipo, pos, origem = tipos_encontrados[0]
        return f"1,[{','.join(map(str, pos))}],{origem},{tipo}"
    else:
        return "0,[],0,0"
    
# 📋 Exemplos de retorno:
# - 1,[11,21,22],P11L1 → L normal
# - 1,[12,13,23],P12L2 → L deitado
# - 1,[14,24,23],P14L3 → L invertido
# - 1,[15,16,6],P15L4  → L invertido deitado

#  Novo Formato de Retorno
# | Campo | Descrição | 
# | 1 ou 0 | Indica se padrão foi encontrado | 
# | [n1,n2,n3] | Números que formam o padrão | 
# | origem | Índice base da matriz onde o padrão foi detectado | 
# | tipo | Tipo do L detectado (1 a 4) | 








# 1. Frequência de posições na matriz
def freq_matriz_posicao(linha, mapa_ausencias_hist):
    try:
        ausentes = eval(linha['Dezenas_Ausentes'])
    except:
        ausentes = []

    frequentes = [n for n in ausentes if mapa_ausencias_hist.get(n, 0) >= 3]
    prob = sum(mapa_ausencias_hist.get(n, 0) for n in frequentes) / max(1, len(mapa_ausencias_hist)) / 10
    status = 1 if frequentes else 0
    return f"{status},[{','.join(map(str, frequentes))}],{prob:.2f}"

# 2. Probabilidade condicional (base fictícia)
def prob_condicional(linha):
    condicoes = linha.get('Probabilidades_Condicionais', {})
    alvos = [int(n) for n in condicoes.get('Gatilho', [])]
    prob = float(condicoes.get('Valor', 0.0))
    return f"{1 if alvos else 0},[{','.join(map(str, alvos))}],{prob:.2f}"

# 3. Tendência crescente
def tendencia_crescente(linha):
    crescentes = linha.get('Numeros_Esquentando', [])
    prob = len(crescentes) / 60
    return f"{1 if crescentes else 0},[{','.join(map(str, crescentes))}],{prob:.2f}"

# 4. Tendência decrescente
def tendencia_decrescente(linha):
    frios = linha.get('Numeros_Esfriando', [])
    prob = len(frios) / 60
    return f"{1 if frios else 0},[{','.join(map(str, frios))}],{prob:.2f}"

# 5. Padrão quadrado
def padrao_quadrado(linha):
    quad = linha.get('Padroes_Geometricos', {}).get('quadrado', [])
    prob = 0.12 if quad else 0.00
    return f"{1 if quad else 0},[{','.join(map(str, quad))}],{prob:.2f}"

# 6. Padrão cruz
def padrao_cruz(linha):
    cruz = linha.get('Padroes_Geometricos', {}).get('cruz', [])
    prob = 0.15 if cruz else 0.00
    return f"{1 if cruz else 0},[{','.join(map(str, cruz))}],{prob:.2f}"

# 7. Padrão zig-zag
def padrao_zigzag(linha):
    zz = linha.get('Padroes_Geometricos', {}).get('zigzag', [])
    prob = 0.10 if zz else 0.00
    return f"{1 if zz else 0},[{','.join(map(str, zz))}],{prob:.2f}"

# 8. Repetição total
def repeticao_total(linha):
    repetidos = linha.get('Repeticao_Exata', [])
    prob = len(repetidos) / 60
    return f"{1 if repetidos else 0},[{','.join(map(str, repetidos))}],{prob:.2f}"

# 9. Repetição parcial
def repeticao_parcial(linha):
    parciais = linha.get('Repeticao_Parcial', [])
    prob = len(parciais) / 60
    return f"{1 if parciais else 0},[{','.join(map(str, parciais))}],{prob:.2f}"

# 10. Classificação Random Forest
def classificacao_rf(linha):
    rf = linha.get('RF_Recomendados', [])
    prob = linha.get('RF_Prob', 0.29)
    return f"{1 if rf else 0},[{','.join(map(str, rf))}],{prob:.2f}"

# 11. Classificação Gradient Boosting
def classificacao_gb(linha):
    gb = linha.get('GB_Recomendados', [])
    prob = linha.get('GB_Prob', 0.33)
    return f"{1 if gb else 0},[{','.join(map(str, gb))}],{prob:.2f}"

# 12. Validação K-Fold (5 divisões)
def valida_kfold_5(linha):
    validados = linha.get('KFold_5_Validados', [])
    prob = len(validados) / 60
    return f"{1 if validados else 0},[{','.join(map(str, validados))}],{prob:.2f}"

# 13. Penalização por erro / reforço
def treino_penalizacao_erros(linha):
    reforcados = linha.get('Numeros_Reforcados', [])
    prob = len(reforcados) / 60
    return f"{1 if reforcados else 0},[{','.join(map(str, reforcados))}],{prob:.2f}"

def criar_mapa_ausencias(df):
    mapa = {}
    for i, linha in df.iterrows():
        try:
            ausentes = eval(str(linha.get('Dezenas_Ausentes', '[]')))
            for dezena in ausentes:
                mapa[dezena] = mapa.get(dezena, 0) + 1
        except:
            continue
    return mapa


# Extra: resumo geral do treino
def resumo_treino(linha):
    ativo = linha.get('Treino_Ativo', True)
    total = linha.get('Treinos_Realizados', 0)
    precisao = linha.get('Media_Precisao', 0.00)
    return f"{1 if ativo else 0},{total},{precisao:.2f}"


def carregar_dados():
    # Caminho até o arquivo
    caminho_arquivo = os.path.join("dados_sena", "saida_tratada.xlsx")
    # Leitura da aba específica
    df_jogos = pd.read_excel(caminho_arquivo, sheet_name='Analise_Por_Concurso')
    df_stats = pd.read_excel(caminho_arquivo, sheet_name='MegasenaEpreCal')
    # Mesclando os dados pelas colunas de referência (ex: Concurso)
    df = pd.merge(df_jogos, df_stats, on='Concurso', how='outer')
    return df

def detectar_diagonal_n(linha, tamanho):
    resultado = detectar_diagonais(linha)
    partes = resultado.split(',')
    nums = partes[1].strip('[]').split(',')

    if len(nums) == tamanho:
        return resultado
    else:
        return "0,[],0.00"



# 🧩 1. Agrupamento Estratégico Astral + Estatístico
def cruzamento_astral_estatistico(linha):
    fase = str(linha.get('Fase Nome', '')).strip()
    acumulou = str(linha.get('Acumulou?', '')).lower() == 'sim'
    primos = preencher_primo(linha)

    try:
        primos_str = str(primos.split(',')[1]).strip('[]')
        qtd_primos = len([n for n in primos_str.split(',') if n.strip().isdigit()])
    except:
        primos_str = ''
        qtd_primos = 0

    if fase == 'Minguante' and acumulou and qtd_primos <= 2:
        prob = 0.17
        return f"1,[{primos_str}],{prob:.2f}"
    return "0,[],0.00"


# 🔁 2. Pares Repetidos Comuns
def pares_repetidos_comuns(linha):
    repetidos_raw = linha.get('Repetidos no Concurso Anterior', '')
    repetidos_str = str(repetidos_raw) if not isinstance(repetidos_raw, str) else repetidos_raw
    nums = [int(n) for n in repetidos_str.split(',') if n.strip().isdigit()]
    pares = [(nums[i], nums[i+1]) for i in range(len(nums)-1) if abs(nums[i] - nums[i+1]) <= 2]

    if pares:
        lista = ','.join(f"({a},{b})" for a, b in pares)
        return f"1,[{lista}],0.21"
    return "0,[],0.00"


# ♐ 3. Cluster Zodiacal Preditivo
def cluster_zodiacal_preditivo(linha):
    signo = str(linha.get('Signo Lua', '')).strip()
    fase = str(linha.get('Fase Nome', '')).strip()
    try:
        premio = float(linha.get('Premio 6 acertos (R$)', 0))
    except:
        premio = 0.0

    nums = linha.get('Números Sorteados', '')
    if signo == 'Sagitário' and premio > 500_000 and fase == 'Crescente':
        return f"1,[{nums}],0.12"
    return "0,[],0.00"


# 🌘 4. Correlação Orbital com Salto
def correlacao_orbital_salto(linha):
    estado = str(linha.get('Estado Orbital', '')).strip()
    try:
        salto = int(linha.get('Maior_Salto_Numerico', 0))
    except:
        salto = 0

    # Codificação: Perigeu = 1, Apogeu = 2, outros = 0
    cod_orbital = 1 if estado == 'Perigeu' else 2 if estado == 'Apogeu' else 0

    if cod_orbital == 1 and salto < 10:
        return f"1,[{salto}],{cod_orbital:.2f}"
    return "0,[],0.00"



# 🔲 5. Ponto Atrativo na Matriz
def ponto_matriz_atrativo(linha):
    moldura_raw = linha.get('Números na Moldura', '')
    moldura_str = str(moldura_raw) if not isinstance(moldura_raw, str) else moldura_raw
    l_padrao = detectar_padrao_L(linha)

    if str(l_padrao).startswith("1"):
        nums = [n for n in moldura_str.split(',') if n.strip().isdigit()][:3]
        score = len(nums)
        return f"1,[{','.join(nums)}],{score}"
    return "0,[],0"

# 🧮 6. Sequência Fibo + Triangular
def sequencia_fibo_triangular(linha):
    fibo_str = str(linha.get('Números de Fibonacci', ''))
    triang_str = str(linha.get('Números Triangulares', ''))

    fibo_list = [int(n) for n in fibo_str.split(',') if n.strip().isdigit()]
    triang_list = [int(n) for n in triang_str.split(',') if n.strip().isdigit()]

    if len(fibo_list) >= 2 and triang_list:
        nums = fibo_list[:2] + triang_list[:1]
        return f"1,[{','.join(map(str, nums))}],0.11"
    return "0,[],0.00"


# 🧠 7. Score Estratégico Global
def score_estrategico_global(linha):
    primos = preencher_primo(linha)
    moldura_str = str(linha.get('Números na Moldura', ''))
    sequencia = preencher_sequencia3(linha)
    astro = preencher_fase_lua_signo(linha)

    try:
        qtd_primos = len([n for n in primos.split(',')[1].strip('[]').split(',') if n.strip().isdigit()])
    except:
        qtd_primos = 0

    fatores = [
        qtd_primos,
        len([n for n in moldura_str.split(',') if n.strip().isdigit()]),
        float(sequencia.split(',')[-1]),
        float(astro.split(',')[-1])
    ]

    score = sum(fatores) / max(1, len(fatores))
    return f"{score:.2f}"


# 📆 8. Correlação Tempo vs Evento
def correlacao_tempo_evento(linha):
    try:
        semana = int(linha.get('Semana_Ano', 0))
        feriado = linha.get('Eh_Feriado', False)
        qtd_q4 = int(linha.get('Qtd_Q4', 0))
    except (ValueError, TypeError):
        semana = 0
        feriado = False
        qtd_q4 = 0

    if semana >= 50 and feriado and qtd_q4 >= 3:
        origem = linha.get('index', 0)  # ou outro identificador numérico
        tipo = 1  # tipo 1 = correlação positiva tempo/evento
        return f"1,[{qtd_q4}],{origem},{tipo}"
    else:
        return "0,[],0,0"
#     📌 Novo Formato de Retorno
# | Campo | Descrição | 
# | 1 ou 0 | Indica se padrão foi detectado | 
# | [valor] | Valor relevante (ex: quantidade de Q4) | 
# | origem | Índice ou posição da linha | 
# | tipo | Tipo do padrão (1 = correlação positiva, 0 = nenhum) | 

# 📐 9. Codificação Padrão Visual
def codificacao_padroes_visuais(linha):
    try:
        s_val = float(preencher_sequencia2(linha).split(',')[-1])
        s_cod = 1 if s_val > 0 else 0
    except:
        s_cod = 0

    z_cod = 1 if str(linha.get('Padrao_ZigZag', '')).startswith("1") else 0
    l_cod = 1 if detectar_padrao_L(linha).startswith("1") else 0

    return f"{s_cod},{z_cod},{l_cod}"

# 🔡 10. Tripla Estrutura Padronizada
def estrutura_tripla_padrao(linha):
    primos = preencher_primo(linha)
    try:
        primo_score = int(primos.split(',')[1])
    except:
        primo_score = 0

    estado_cod = {
        "Perigeu": 1, "Apogeu": 2, "Estável": 3,
        "Oscilante": 4, "N/A": 0
    }
    estado = str(linha.get('Estado Orbital', 'N/A'))
    estado_num = estado_cod.get(estado, 0)

    try:
        prob = float(linha.get('Score_PI_Phi_Harmonico', 0.00))
    except:
        prob = 0.0

    return f"1,[{primo_score}],{estado_num},{prob:.2f}"

# 🧩 1. Cluster por Moldura + Primos
def cluster_moldura_primos(linha):
    moldura_raw = linha.get('Números na Moldura', '')
    primos = preencher_primo(linha)

    moldura_str = str(moldura_raw) if not isinstance(moldura_raw, str) else moldura_raw
    moldura_list = [int(n) for n in moldura_str.split(',') if n.strip().isdigit()]

    primos_str = str(primos.split(',')[1]).strip('[]')
    primos_list = [int(n) for n in primos_str.split(',') if n.strip().isdigit()]

    intersecao = list(set(moldura_list) & set(primos_list))
    prob = 0.15 if intersecao else 0.00
    return f"{1 if intersecao else 0},[{','.join(map(str, intersecao))}],{prob:.2f}"

# 🔁 2. Repetições por Cluster de PCA
def cluster_pca_repetidos(linha):
    cluster = linha.get('Cluster_PCA', '')
    repetidos_raw = linha.get('Repetidos no Concurso Anterior', '')
    repetidos_str = str(repetidos_raw) if not isinstance(repetidos_raw, str) else repetidos_raw
    lista = [int(n) for n in repetidos_str.split(',') if n.strip().isdigit()]

    if cluster and lista:
        return f"1,[{','.join(map(str, lista))}],{cluster:.2f}"
    return "0,[],0.00"

# 🔮 3. Correlação Signo + Moldura
def correlacao_signo_moldura(linha):
    signo = str(linha.get('Signo Lua', '')).strip()
    moldura_raw = linha.get('Números na Moldura', '')
    moldura_str = str(moldura_raw) if not isinstance(moldura_raw, str) else moldura_raw
    lista = [int(n) for n in moldura_str.split(',') if n.strip().isdigit()]

    if signo == 'Leão' and len(lista) >= 3:
        return f"1,[{','.join(map(str, lista[:3]))}],0.16"
    return "0,[],0.00"


# 📉 4. Tendência Primos ↓ nos últimos 3 concursos
def tendencia_primos_decrescente(linha):
    primos = preencher_primo(linha)
    primos_str = str(primos.split(',')[1]).strip('[]')
    lista = [n.strip() for n in primos_str.split(',') if n.strip().isdigit()]
    qnt = len(lista)

    if qnt <= 2:
        return f"1,[{','.join(lista)}],-1"  # -1 = tendência de queda
    return "0,[],0"


# 🧲 5. Cluster de Atração Numérica
def cluster_atracao_numerica(linha):
    soma = int(linha.get('Soma dos Números', 0))
    moldura_raw = linha.get('Números na Moldura', '')
    moldura_str = str(moldura_raw) if not isinstance(moldura_raw, str) else moldura_raw
    lista = [int(n) for n in moldura_str.split(',') if n.strip().isdigit()]

    if 180 <= soma <= 210 and lista:
        prob = round(soma / 300, 2)
        return f"1,[{','.join(map(str, lista[:4]))}],{prob:.2f}"
    return "0,[],0.00"


# ♻️ 6. Ciclo Par-Impar Harmônico
def ciclo_par_impar_harmonico(linha):
    try:
        proporcao = float(linha.get('Proporcao_Par_Impar', ''))
        numeros = linha.get('Números Sorteados', '')
        if abs(proporcao - 1.0) <= 0.15:
            origem = linha.get('index', 0)  # ou outro identificador numérico
            tipo = 1  # tipo 1 = harmônico
            return f"1,[{numeros}],{origem},{tipo}"
    except (ValueError, TypeError):
        pass
    return "0,[],0,0"
# 📌 Novo Formato de Retorno
# | Campo | Descrição | 
# | 1 ou 0 | Indica se padrão harmônico foi detectado | 
# | [n1,n2,...] | Números sorteados | 
# | origem | Índice ou posição da linha | 
# | tipo | Tipo do padrão (1 = harmônico, 0 = nenhum) | 

# 🧪 7. Ponto Fibonacci Combinado
def ponto_fibonacci_combinado(linha):
    fibo_raw = linha.get('Números de Fibonacci', '')
    fibo_str = str(fibo_raw) if not isinstance(fibo_raw, str) else fibo_raw
    lista = [int(n) for n in fibo_str.split(',') if n.strip().isdigit()]

    try:
        score = float(linha.get('Score_PI_Phi_Harmonico', 0.00))
    except:
        score = 0.00

    if lista and score > 0.5:
        return f"1,[{','.join(map(str, lista))}],{score:.2f}"
    return "0,[],0.00"


# 🔍 8. Codificação Feriado Estratégico
# def cod_feriado_estrategico(linha):
#     feriado = linha.get('Eh_Feriado', False)
#     semana = int(linha.get('Semana_Ano', 0))

#     if feriado and semana in [1, 52]:
#         return f"1,[{semana}],1"
#     return "0,[],0"

def cod_feriado_estrategico(linha, feriado=False):
    semana_valor = linha.get('Semana_Ano', 0)
    # Se for NaN, usar 0
    if semana_valor is None or (isinstance(semana_valor, float) and math.isnan(semana_valor)):
        semana = 0
    else:
        semana = int(semana_valor)
    
    # Se for feriado e a semana for especial
    if feriado and semana in [1, 52]:
        return f"1,[{semana}],1"
    
    # Caso padrão, retorna apenas a semana
    return semana



# 🛸 9. Orbital-Lua Correlação Harmônica
def orbital_lua_harmonico(linha):
    fases = {'Nova': 1, 'Crescente': 2, 'Cheia': 3, 'Minguante': 4}
    orbitais = {'Perigeu': 1, 'Apogeu': 2}

    fase = fases.get(str(linha.get('Fase Nome', '')).strip(), 0)
    estado = orbitais.get(str(linha.get('Estado Orbital', '')).strip(), 0)

    if fase == 3 and estado == 2:  # Cheia + Apogeu
        return f"1,[{fase},{estado}],0.28"
    return "0,[],0.00"



# 📈 10. Surto Numérico Ascendente
def surto_numerico_ascendente(linha):
    try:
        maior_salto = int(linha.get('Maior_Salto_Numerico', 0))
        amplitude = int(linha.get('Amplitude_Dezenas', 0))
    except:
        maior_salto = 0
        amplitude = 0

    if maior_salto >= 20 and amplitude >= 35:
        return f"1,[{maior_salto},{amplitude}],2"  # 2 = surto forte
    return "0,[],0"



#🧩 1. Força por posição dominante na matriz
def posicao_dominante_matriz(linha):
    nums = [int(n) for n in linha.get('Números Sorteados', '').split(',')]
    posicoes_fortes = [n for n in nums if n in [3, 14, 24]]  # posições dominantes
    prob = 0.19 if posicoes_fortes else 0.00
    return f"{1 if posicoes_fortes else 0},[{','.join(map(str, posicoes_fortes))}],{prob:.2f}"


#Legenda: posições 3, 14 e 24 são recorrentes nas regiões estratégicas da matriz.

#🕳️ 2. Detecção de lacuna numérica entre faixas
def detectar_lacuna_numerica(linha):
    nums = [int(n) for n in linha.get('Números Sorteados', '').split(',')]
    faixa = list(range(11, 20))
    ausentes = [n for n in faixa if n not in nums]
    presente = len(ausentes) == len(faixa)
    return f"{1 if presente else 0},[{','.join(map(str, faixa))}],{0.06 if presente else 0.00}"


#Legenda: verifica ausência completa na faixa 11–19.

#🎯 3. Comparação com sugestões anteriores (base A)
def acerto_previsao_baseA(linha):
    sugestao = [int(linha.get(f'Sugestao Fut A - Num {i}', 0)) for i in range(1, 7)]
    sorteados = [int(n) for n in linha.get('Números Sorteados', '').split(',')]
    acertos = list(set(sugestao) & set(sorteados))
    return f"{1 if acertos else 0},[{','.join(map(str, acertos))}],{len(acertos)}"


#Legenda: contagem de acertos entre sugestão A e sorteio.

#🔄 4. Sorteio estruturalmente reverso ao anterior
def padrao_reverso_concurso(linha):
    ant = linha.get('Números_Ant_1', '')
    atual = linha.get('Números Sorteados', '')
    if ant and atual:
        ant_list = [int(n) for n in str(ant).split(',')]
        atual_list = [int(n) for n in str(atual).split(',')]
        rev = ant_list[::-1]
        comum = list(set(rev) & set(atual_list))
        return f"{1 if comum else 0},[{','.join(map(str, comum))}],{len(comum)}"
    return "0,[],0.00"

#
##Legenda: compara sorteio com reverso do anterior.

#🧮 5. Cluster estatístico multiponto
def cluster_estatistico(linha):
    c_dezenas = int(linha.get('Cluster_Dezenas', 0))
    pca1 = float(linha.get('PCA_Component_1', 0))
    dp = float(linha.get('Desvio Padrão', 0))
    amplitude = float(linha.get('Amplitude_Dezenas', 0))
    media = round((c_dezenas + pca1 + dp + amplitude) / 4, 2)
    return f"1,[{c_dezenas}],{media:.2f}"


#Legenda: cluster combinado por média de 4 métricas.

#🌗 6. Performance astral com premiação
def fase_premiada(linha):
    fase = linha.get('Fase Nome', '')
    premio = linha.get('Premio 6 acertos (R$)', 0)
    fase_cod = {'Nova': 1, 'Crescente': 2, 'Cheia': 3, 'Minguante': 4}.get(fase, 0)
    prob = round(premio / 1000000, 2) if premio > 0 else 0.00
    return f"{1 if fase_cod else 0},[{fase_cod}],{prob:.2f}"

#
#Legenda: fase lunar codificada + média de prêmio em milhões.

#🔬 7. Classificador simbólico codificado
def classificador_simbolico(linha):
    cluster = int(linha.get('Cluster_Dezenas', 0))
    qtd_moldura = len(str(linha.get('Números na Moldura', '')).split(',')) if linha.get('Números na Moldura', '') else 0
    seq3_prob = float(preencher_sequencia3(linha).split(',')[-1])
    return f"1,[{cluster},{qtd_moldura}],{seq3_prob:.2f}"


#Legenda: Cluster, Moldura, Probabilidade de Sequência 3

#💣 8. Disruptivo numérico (padrões quebrados)
def padrao_disruptivo(linha):
    numeros = [int(n) for n in linha.get('Números Sorteados', '').split(',')]
    saltos = [abs(numeros[i+1] - numeros[i]) for i in range(5)]
    if max(saltos) >= 25:
        return f"1,[{','.join(map(str, numeros))}],0.09"
    return "0,[],0.00"

#Legenda: sorteios com salto extremo entre dezenas.

#📈 9. Crescimento estatístico semana-a-semana
def variacao_semanal(linha):
    semana = int(linha.get('Semana_Ano', 0))
    soma = int(linha.get('Soma dos Números', 0))
    delta = soma - 180  # referência média
    return f"{1 if delta > 0 else 0},[{semana}],{delta}"


#Legenda: semana do ano, variação da soma em relação a 180.

#🎯 10. Compatibilidade com previsão tipo B
def match_previsaoB(linha):
    sugestao = [int(linha.get(f'Sugestao Fut B - Num {i}', 0)) for i in range(1, 6)]
    sorteados = [int(n) for n in linha.get('Números Sorteados', '').split(',')]
    acertos = list(set(sugestao) & set(sorteados))
    taxa = round(len(acertos) / len(sugestao), 2)
    return f"{1 if acertos else 0},[{','.join(map(str, acertos))}],{taxa:.2f}"


#Legenda: taxa de acerto entre sugestão B e sorteio.

#🧩 1. Função por dia da semana
def padrao_por_dia_semana(linha, dia_nome):
    dia_sorteio = str(linha.get("Dia_Semana", "")).strip()
    numeros = [int(n) for n in linha.get("Números Sorteados", "").split(",")]
    
    if dia_sorteio == dia_nome and numeros:
        # Exemplo simples: somatório normalizado como probabilidade
        soma = sum(numeros)
        prob = round(soma / 300, 2)  # valor entre 0.00 e ~0.20
        return f"1,[{','.join(map(str, numeros[:3]))}],{prob:.2f}"
    
    return "0,[],0.00"



#🌙 2. Função por fase da lua
def padrao_por_fase_lua(linha, fase_nome):
    fase = str(linha.get("Fase Nome", "")).strip()
    numeros = [int(n) for n in linha.get("Números Sorteados", "").split(",")]
    
    if fase == fase_nome and numeros:
        media = round(sum(numeros) / len(numeros), 2)
        return f"1,[{','.join(map(str, numeros[:3]))}],{media:.2f}"
    
    return "0,[],0.00"



#♐ 3. Função por signo lunar
def padrao_por_signo_lua(linha, signo_nome):
    signo = str(linha.get("Signo Lua", "")).strip()
    numeros = [int(n) for n in linha.get("Números Sorteados", "").split(",")]
    
    if signo == signo_nome and numeros:
        var = max(numeros) - min(numeros)  # amplitude básica
        prob = round(var / 60, 2)  # normalizado
        return f"1,[{','.join(map(str, numeros[:3]))}],{prob:.2f}"
    
    return "0,[],0.00"



#📦 4. Função de padrões combinados agregados
def padroes_combinados_agregados(linha):
    padrao_l = detectar_padrao_L(linha)
    diagonal = detectar_diagonais(linha)
    sequencia = preencher_sequencia3(linha)
    moldura_raw = linha.get("Números na Moldura", "")
    
    try:
        moldura = [int(n) for n in str(moldura_raw).split(",") if n]
    except:
        moldura = []

    padroes_detectados = []
    peso_total = 0.0

    for padrao_str in [padrao_l, diagonal, sequencia]:
        partes = padrao_str.split(",")
        if partes[0] == "1":
            padroes_detectados += partes[1].strip("[]").split(",")
            try:
                peso_total += float(partes[-1])
            except ValueError:
                # ignora identificadores como "P9L3"
                pass

    # Moldura contribui como peso fixo
    if moldura:
        padroes_detectados += [str(n) for n in moldura[:2]]
        peso_total += 0.07

    padroes_detectados = list(set(padroes_detectados))
    return f"{1 if padroes_detectados else 0},[{','.join(padroes_detectados)}],{peso_total:.2f}"


#🧩 1. Premiação × Dia da Semana + Fase Lunar × Score PI × Fibonacci
def cruzamento_premio_lua_fibo(linha):
    premio = float(linha.get("Premio 6 acertos (R$)", 0))
    dia = str(linha.get("Dia_Semana", "")).strip()
    fase = str(linha.get("Fase Nome", "")).strip()
    score_phi = float(linha.get("Score_PI_Phi_Harmonico", 0))
    fibo_raw = linha.get("Números de Fibonacci", "")
    # robusto: aceita "1.0", espaços e ignora lixo (antes: int("1.0") estourava)
    fibo = []
    for n in str(fibo_raw).split(","):
        n = n.strip()
        if not n:
            continue
        try:
            fibo.append(int(float(n)))
        except (ValueError, TypeError):
            pass

    # Mapeia dia para português se vier em inglês
    dias_map = {
        'Monday': 'Segunda',
        'Tuesday': 'Terça',
        'Wednesday': 'Quarta',
        'Thursday': 'Quinta',
        'Friday': 'Sexta',
        'Saturday': 'Sábado',
        'Sunday': 'Domingo'
    }
    dia = dias_map.get(dia, dia)

    if premio >= 1000000 and dia and fase and score_phi > 0 and fibo:
        try:
            cod_dia = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"].index(dia) + 1
        except ValueError:
            cod_dia = 0

        cod_fase = {"Nova": 1, "Crescente": 2, "Cheia": 3, "Minguante": 4}.get(fase, 0)
        valor = round((premio/1e6 + score_phi + len(fibo)) / 3, 2)
        return f"1,[{cod_dia},{cod_fase},{len(fibo)}],{valor:.2f}"
    return "0,[],0.00"



#💰 2. Premiação × Qtd_Terminacoes_Repetidas
def cruzamento_premio_terminacoes(linha):
    premio = float(linha.get("Premio 6 acertos (R$)", 0))
    term = int(linha.get("Qtd_Terminacoes_Repetidas", 0))
    if premio > 0 and term > 0:
        valor = round((premio / 1e6) * term / 6, 2)
        return f"1,[{term}],{valor:.2f}"
    return "0,[],0.00"



import math

# 📆 3. Semana do Ano × Soma × Dia Mês + Números Primos × Moldura × Cluster Dezenas
def cruzamento_tempo_primos_moldura_cluster(linha):
    # --- Tratamento seguro de NaN para inteiros ---
    def safe_int(valor, default=0):
        if valor is None or (isinstance(valor, float) and math.isnan(valor)):
            return default
        try:
            return int(float(valor))   # aceita "5.0"/5.0 (antes int("5.0") estourava)
        except (ValueError, TypeError):
            return default

    semana = safe_int(linha.get("Semana_Ano", 0))
    dia_mes = safe_int(linha.get("Dia_Mes", 0))
    soma = safe_int(linha.get("Soma dos Números", 0))
    cluster = safe_int(linha.get("Cluster_Dezenas", 0))

    # --- Números primos ---
    primos_raw = preencher_primo(linha)  # função externa já existente
    primos_list = primos_raw.split(",")[1].strip("[]").split(",")
    primos = [p.strip() for p in primos_list if p.strip()]

    # --- Moldura ---
    moldura_raw = linha.get("Números na Moldura", "")
    moldura = [safe_int(n) for n in str(moldura_raw).split(",") if n.strip()]

    # --- Cálculo final ---
    total = len(primos) + len(moldura)
    valor = round((soma + total + cluster + semana + dia_mes) / 5, 2)

    return f"{1 if total else 0},[{semana},{dia_mes},{cluster}],{valor:.2f}"

def safe_int(valor, default=0):
    """Converte valores para inteiro, tratando None ou NaN."""
    if valor is None or (isinstance(valor, float) and math.isnan(valor)):
        return default
    return int(valor)

#🧬 4. Números Primos × Moldura × Cluster Dezenas (triplo cruzado)
def cruzamento_primos_moldura_cluster_triplo(linha):
    primos = preencher_primo(linha).split(",")[1].strip("[]").split(",")
    
    moldura_raw = linha.get("Números na Moldura", "")
    moldura = [safe_int(n) for n in str(moldura_raw).split(",") if n]

    cluster = safe_int(linha.get("Cluster_Dezenas", 0))

    total = len(primos) + len(moldura)
    valor = round((total + cluster) / 3, 2)
    
    return f"{1 if total else 0},[{cluster},{len(primos)},{len(moldura)}],{valor:.2f}"



# Função utilitária
def safe_int(valor, default=0):
    """Converte valores para inteiro, tratando None ou NaN."""
    if valor is None or (isinstance(valor, float) and math.isnan(valor)):
        return default
    try:
        return int(float(valor))
    except (ValueError, TypeError):
        return default

def safe_float(valor, default=0.0):
    """Converte valores para float, tratando None ou NaN."""
    if valor is None or (isinstance(valor, float) and math.isnan(valor)):
        return default
    try:
        return float(valor)
    except (ValueError, TypeError):
        return default

#🌌 5. Repetidos × Moldura × Par/Ímpar + Astral + Score PI + Indicadores
def cruzamento_supermassivo(linha):
    repetidos_raw = linha.get("Repetidos no Concurso Anterior", "")
    repetidos = [safe_int(n) for n in str(repetidos_raw).split(",") if n]

    moldura_raw = linha.get("Números na Moldura", "")
    moldura = [safe_int(n) for n in str(moldura_raw).split(",") if n]

    par_impar_ratio = safe_float(linha.get("Proporcao_Par_Impar", 0))
    score_phi = safe_float(linha.get("Score_PI_Phi_Harmonico", 0))
    indicador_phi = safe_float(linha.get("Indicador_PI_Fibonacci", 0))
    proporcao_aurea = safe_float(linha.get("Proporcao_Aurea_Cluster", 0))
    prob = safe_float(linha.get("Probabilidades", 0))

    total = len(repetidos) + len(moldura)
    valor = round((total + par_impar_ratio + score_phi + indicador_phi + proporcao_aurea + prob) / 6, 2)
    return f"{1 if total else 0},[{total},{round(par_impar_ratio,2)}],{valor:.2f}"

def preencher_numeros_individuais(linha):
    raw = linha.get("Números Sorteados", "")
    try:
        nums = [safe_int(n) for n in str(raw).split(",") if n]
    except:
        nums = []

    while len(nums) < 6:
        nums.append(0)

    return {
        'N1': nums[0],
        'N2': nums[1],
        'N3': nums[2],
        'N4': nums[3],
        'N5': nums[4],
        'N6': nums[5]
    }

#🧠 1. Força Paridade Global
def analise_forca_paridade(linha):
    proporcao = safe_float(linha.get('Proporcao_Par_Impar', 0))
    flag = 1 if proporcao > 1.1 else 0
    return f"{flag},[{round(proporcao,2)}],{proporcao:.2f}"

#⏪ 2. Reversão Pós-sorteio Fraco em Pares
def reversao_pos_sorteio_fraco(linha):
    nums_ant_raw = linha.get('Números_Ant_1', '')
    try:
        nums = [safe_int(n) for n in str(nums_ant_raw).split(',') if n]
    except:
        nums = []
    pares = [n for n in nums if n % 2 == 0]
    flag = 1 if len(pares) <= 2 else 0
    return f"{flag},[{','.join(map(str, pares))}],{len(pares)}"

#📅 3. Contexto Temporal Favorável — versão robusta
def contexto_temporal_pares(linha):
    semana_val = linha.get("Semana_Ano", 0)
    semana = safe_int(semana_val)
    feriado = bool(linha.get("Eh_Feriado", False))
    flag = 1 if feriado or semana in [1, 52] else 0
    return f"{flag},[{semana}],{1.00 if flag else 0.00}"

#🌕 4. Cenário Astral Favorável
def astral_favoravel_pares(linha):
    fase = str(linha.get("Fase Nome", "")).strip()
    signo = str(linha.get("Signo Lua", "")).strip()

    fase_favoravel = fase in ['Nova', 'Cheia']
    signo_favoravel = signo in ['Touro', 'Capricórnio', 'Libra']
    flag = 1 if fase_favoravel and signo_favoravel else 0
    cod_fase = {"Nova": 1, "Crescente": 2, "Cheia": 3, "Minguante": 4}.get(fase, 0)
    cod_signo = {'Touro':2,'Capricórnio':10,'Libra':7}.get(signo,0)

    return f"{flag},[{cod_fase},{cod_signo}],{0.28 if flag else 0.00}"

#📊 5. Indicadores Numéricos Favoráveis
def indicadores_numericos_pares(linha):
    score = safe_float(linha.get("Score_PI_Phi_Harmonico", 0))
    padrao = safe_int(linha.get("Indicador_Padrao", 0))
    cluster = safe_int(linha.get("Cluster_PCA", 0))
    flag = 1 if score > 0.5 and padrao == 1 and cluster == 2 else 0
    return f"{flag},[{cluster},{padrao}],{score:.2f}"

#♻️ 6. MMP Paridade média recente
def mmp_paridade_pares(linha):
    mmp_valor = safe_float(linha.get("MMP_Paridade_20_Sorteios", 0))
    flag = 1 if mmp_valor > 1.0 else 0
    return f"{flag},[{round(mmp_valor,2)}],{mmp_valor:.2f}"

#🧠 padrao_paridade_posicional(linha)
def padrao_paridade_posicional(linha):
    try:
        raw = linha.get('Números Sorteados', '')
        nums = [safe_int(n) for n in str(raw).split(',') if n]
        nums.sort()
        binarios = [1 if n % 2 == 0 else 0 for n in nums]
        agrupamentos = sum(1 for i in range(len(binarios)-1) if binarios[i] == binarios[i+1])
        score = agrupamentos / max(1, len(binarios)-1)
        return f"{1 if score >= 0.4 else 0},[{','.join(map(str, binarios))}],{score:.2f}"
    except:
        return "0,[],0.00"

#🌐 influencia_lua_angulos(linha)
def influencia_lua_angulos(linha):
    try:
        decl = safe_float(linha.get('Declinação (°)', 0))
        asc = safe_float(linha.get('Ascensão Reta (°)', 0))
        ecl_lon = safe_float(linha.get('Ecl. Longitude (°)', 0))
        valor = (abs(decl - asc) + abs(asc - ecl_lon)) / 180
        return f"{1 if valor < 0.3 else 0},[],{1 - valor:.2f}"
    except:
        return "0,[],0.00"

#🔁 espelhamento_pares(linha)
def espelhamento_pares(linha):
    try:
        raw = linha.get('Números Sorteados', '')
        nums = [safe_int(n) for n in str(raw).split(',') if n]
        refletores = [61 - n for n in nums if n % 2 == 0]
        refletidos = list(set(nums) & set(refletores))
        score = round(len(refletidos) / 6, 2)
        return f"{1 if refletidos else 0},[{','.join(map(str, refletidos))}],{score:.2f}"
    except:
        return "0,[],0.00"

#🌕 inversao_lua_pares(linha, linha_anterior)
def inversao_lua_pares(linha, linha_anterior):
    fases = {'Nova': 1, 'Crescente': 2, 'Cheia': 3, 'Minguante': 4}
    try:
        f1 = fases.get(str(linha.get('Fase Nome', '')).strip(), 0)
        f0 = fases.get(str(linha_anterior.get('Fase Nome', '')).strip(), 0)
        inverso = abs(f1 - f0) >= 2
        return f"{1 if inverso else 0},[{f0},{f1}],{abs(f1 - f0)/4:.2f}"
    except:
        return "0,[],0.00"

#🧩 dispersao_pares(linha)
def dispersao_pares(linha):
    try:
        raw = linha.get('Números Sorteados', '')
        nums = sorted([safe_int(n) for n in str(raw).split(',') if n])
        pares = [n for n in nums if n % 2 == 0]
        if len(pares) < 2:
            return "0,[],0.00"
        distancias = [pares[i+1] - pares[i] for i in range(len(pares)-1)]
        media = round(sum(distancias) / len(distancias), 2)
        return f"{1 if media > 10 else 0},[{','.join(map(str, pares))}],{media:.2f}"
    except:
        return "0,[],0.00"

#📈 anomalia_temporal(linha, df_historico)
def anomalia_temporal(linha, df_historico):
    try:
        chave = str(linha.get('Números Sorteados', '')).strip()
        ocorrencias = df_historico['Números Sorteados'].value_counts().get(chave, 0)
        score = round(1 / (1 + ocorrencias), 2)
        return f"{1 if score > 0.5 else 0},[],{score:.2f}"
    except:
        return "0,[],0.00"

#🧩 Features adicionais
def intervalo_medio_pares(linha):
    try:
        nums = sorted(safe_int(n) for n in str(linha.get('Números Sorteados', '')).split(',') if n)
        pares = [n for n in nums if n % 2 == 0]
        gaps = [pares[i+1] - pares[i] for i in range(len(pares)-1)]
        media = round(sum(gaps)/len(gaps), 2) if gaps else 0.00
        return f"{1 if media > 6 else 0},[{','.join(map(str, pares))}],{media:.2f}"
    except:
        return "0,[],0.00"

def maior_gap_pares(linha):
    try:
        nums = sorted(safe_int(n) for n in str(linha.get('Números Sorteados', '')).split(',') if n)
        pares = [n for n in nums if n % 2 == 0]
        gaps = [pares[i+1] - pares[i] for i in range(len(pares)-1)]
        maior = max(gaps) if gaps else 0
        return f"{1 if maior > 10 else 0},[{','.join(map(str, pares))}],{maior:.2f}"
    except:
        return "0,[],0.00"


#3. Agrupamento regional por faixa
def agrupamento_pares_faixas(linha):
    try:
        nums = [int(n) for n in str(linha.get('Números Sorteados', '')).split(',') if n]
        pares = [n for n in nums if n % 2 == 0]
        faixas = [(1,10), (11,20), (21,30), (31,40), (41,50), (51,60)]
        contagem = [sum(1 for p in pares if f[0] <= p <= f[1]) for f in faixas]
        total = sum(contagem)
        score = round(max(contagem)/max(1,total), 2)
        return f"{1 if total else 0},[{','.join(map(str, contagem))}],{score:.2f}"
    except:
        return "0,[],0.00"



#4. Proporção média de pares por fase lunar
def fase_lua_bias_paridade(linha):
    try:
        fase = str(linha.get('Fase Nome', '')).strip()
        nums = [int(n) for n in str(linha.get('Números Sorteados', '')).split(',') if n]
        pares = [n for n in nums if n % 2 == 0]
        proporcao = round(len(pares) / len(nums), 2) if nums else 0.00
        cod_fase = {'Nova':1,'Crescente':2,'Cheia':3,'Minguante':4}.get(fase,0)
        return f"{1 if proporcao >= 0.5 else 0},[{cod_fase}],{proporcao:.2f}"
    except:
        return "0,[],0.00"



#5. Entropia da paridade
def entropia_paridade(linha):
    try:
        nums = [int(n) for n in str(linha.get('Números Sorteados', '')).split(',') if n]
        pares = [n for n in nums if n % 2 == 0]
        p = len(pares)/len(nums) if nums else 0
        import math
        entropia = -(p*math.log2(p) + (1-p)*math.log2(1-p)) if 0 < p < 1 else 0.0
        return f"{1 if entropia > 0.90 else 0},[],{entropia:.2f}"
    except:
        return "0,[],0.00"


#🧮 1. Pares por Coluna Visual
def pares_por_coluna_visual(linha):
    # Conta quantos números pares caem em cada coluna da matriz Mega-Sena (colunas: 1 a 10)
    try:
        nums = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n]
        pares = [n for n in nums if n % 2 == 0]
        colunas = [((n - 1) % 10) + 1 for n in pares]  # coluna visual
        frequencia = [colunas.count(i) for i in range(1, 11)]
        maior_coluna = max(frequencia)
        return f"{1 if maior_coluna >= 2 else 0},[{','.join(map(str, frequencia))}],{maior_coluna:.2f}"
    except:
        return "0,[],0.00"



#👥 2. Pares com vizinho no concurso anterior
def vizinho_par_antecedente(linha, linha_ant):
    # Verifica se algum número par atual tem vizinho (±1) que era par no concurso anterior
    try:
        atual = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n]
        pares_atual = [n for n in atual if n % 2 == 0]
        anterior = [int(n) for n in str(linha_ant.get("Números Sorteados", "")).split(",") if n]
        pares_ant = [n for n in anterior if n % 2 == 0]
        vizinhos = [p for p in pares_atual if (p - 1) in pares_ant or (p + 1) in pares_ant]
        taxa = round(len(vizinhos) / max(1, len(pares_atual)), 2)
        return f"{1 if vizinhos else 0},[{','.join(map(str, vizinhos))}],{taxa:.2f}"
    except:
        return "0,[],0.00"



#📐 3. Pares por quadrante visual da cartela
def pares_por_quadrante(linha):
    # Divide matriz 6x10 em 4 quadrantes (superior/esquerdo etc) e conta pares em cada um
    try:
        nums = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n]
        pares = [n for n in nums if n % 2 == 0]
        quadrantes = {
            'Q1': range(1, 31),     # Esquerdo superior
            'Q2': range(31, 61),    # Direito inferior
            'Q3': range(1, 16)+range(31,46),  # Diagonal cruzada
            'Q4': range(16, 31)+range(46,61)  # Oposta
        }
        qcount = [sum(1 for p in pares if p in quadrantes[q]) for q in ['Q1','Q2','Q3','Q4']]
        score = round(max(qcount) / max(1, len(pares)), 2)
        return f"{1 if score > 0.5 else 0},[{','.join(map(str, qcount))}],{score:.2f}"
    except:
        return "0,[],0.00"



#📆 4. Semana do ano par favorece pares?
def semana_par_bias_pares(linha):
    # Verifica se concursos em semanas pares têm mais números pares sorteados
    try:
        semana = int(linha.get("Semana_Ano", 0))
        nums = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n]
        pares = [n for n in nums if n % 2 == 0]
        score = round(len(pares) / len(nums), 2) if nums else 0.00
        return f"{1 if semana % 2 == 0 else 0},[{semana}],{score:.2f}"
    except:
        return "0,[],0.00"



#🚪 5. Número inicial é par
def primeiro_numero_par(linha):
    # Detecta se o primeiro número sorteado é par, possível indicador de abertura pareada
    try:
        nums = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n]
        primeiro = nums[0] if nums else 0
        return f"{1 if primeiro % 2 == 0 else 0},[{primeiro}],{1.00 if primeiro % 2 == 0 else 0.00}"
    except:
        return "0,[],0.00"



#🔢 6. Pares com final repetido (terminações iguais)
def finais_repetidos_pares(linha):
    # Analisa se os números pares têm final igual (ex: 12, 22, 32 → final 2)
    try:
        nums = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n]
        pares = [n for n in nums if n % 2 == 0]
        finais = [str(n)[-1] for n in pares]
        repetidos = [f for f in set(finais) if finais.count(f) > 1]
        taxa = round(len(repetidos) / max(1,len(set(finais))), 2)
        return f"{1 if repetidos else 0},[{','.join(repetidos)}],{taxa:.2f}"
    except:
        return "0,[],0.00"

#🧱 1. Simulador de Cubo 3D de Frequência
def simular_matriz_3d(df, sorteios=50):
    # Gera cubo 6x10xN com frequência de ocorrência por sorteio
    cubo = np.zeros((min(sorteios, len(df)), 6, 10), dtype=int)
    for i in range(min(sorteios, len(df))):
        linha = df.iloc[i]
        try:
            numeros = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n.strip().isdigit()]
            for n in numeros:
                l = (n - 1) // 10
                c = (n - 1) % 10
                cubo[i][l][c] += 1
        except:
            continue
    return cubo

#🔍 Use isso para identificar picos de concentração por camada.


#🌀 2. Detecção de Movimento com Proporção Áurea
def detecta_espiral_aurea(linha, linha_ant):
    try:
        atual = sorted(int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n.strip().isdigit())
        anterior = sorted(int(n) for n in str(linha_ant.get("Números Sorteados", "")).split(",") if n.strip().isdigit())
        deslocamentos = [abs(atual[i] - anterior[i]) for i in range(min(len(atual), len(anterior)))]

        if len(deslocamentos) < 2:
            return "0,[],0.00"

        proporcoes = [deslocamentos[i+1]/deslocamentos[i] for i in range(len(deslocamentos)-1) if deslocamentos[i] != 0]
        if not proporcoes:
            return "0,[],0.00"

        score = sum(1 for p in proporcoes if 1.5 <= p <= 1.7) / len(proporcoes)
        return f"{1 if score >= 0.3 else 0},[{','.join(map(str, deslocamentos))}],{score:.2f}"
    except:
        return "0,[],0.00"



#⚖️ Analisa se a progressão segue o ritmo de espiral dourada.


#🧠 3. Score de Estrutura Dourada Global
def score_estrutura_dourada(linha):
    try:
        nums = sorted(int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n.strip().isdigit())
        gaps = [nums[i+1] - nums[i] for i in range(len(nums)-1)]
        proporcoes = [gaps[i+1]/gaps[i] for i in range(len(gaps)-1) if gaps[i] != 0]

        if not proporcoes:
            return "0,[],0.00"

        score_phi = sum(1 for p in proporcoes if 1.5 <= p <= 1.7) / len(proporcoes)
        return f"{1 if score_phi >= 0.5 else 0},[],{score_phi:.2f}"
    except:
        return "0,[],0.00"



#🧮 Mede se os intervalos entre dezenas formam ritmo áureo harmônico.




#🌀 1. Rotação Espiral Localizada
def rotacao_espiral_local(linha, linha_ant):
    # Verifica se os números giraram em sentido horário (Δ posição crescente) ou anti-horário
    try:
        atual = sorted(int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n)
        anterior = sorted(int(n) for n in str(linha_ant.get("Números Sorteados", "")).split(",") if n)
        deltas = [atual[i] - anterior[i] for i in range(len(atual))]
        sentido = sum(1 if d > 0 else -1 for d in deltas)
        score = abs(sentido) / len(deltas)
        return f"{1 if score > 0.5 else 0},[{sentido}],{score:.2f}"
    except:
        return "0,[],0.00"



#🧬 2. Salto Fibonacci Inter-sorteio
def salto_fibonacci_matriz(linha, linha_ant):
    # Verifica se os deltas entre números simulam sequência Fibonacci (Δs próximos a 5, 8, 13...)
    try:
        fibo_set = {1,2,3,5,8,13,21,34,55}
        atual = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n]
        anterior = [int(n) for n in str(linha_ant.get("Números Sorteados", "")).split(",") if n]
        deltas = [abs(atual[i] - anterior[i]) for i in range(len(atual))]
        fibo_hits = sum(1 for d in deltas if d in fibo_set)
        score = round(fibo_hits / len(deltas), 2)
        return f"{1 if score > 0.3 else 0},[{fibo_hits}],{score:.2f}"
    except:
        return "0,[],0.00"



#📈 3. Onda Colunar Dourada
def onda_coluna_phi(linha):
    # Verifica se pares seguem distribuição ondulada em colunas com razão próxima a 1.6
    try:
        nums = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n]
        colunas = [((n - 1) % 10) + 1 for n in nums]
        col_freq = [colunas.count(i) for i in range(1, 11)]
        ratios = [col_freq[i+1]/col_freq[i] for i in range(9) if col_freq[i] != 0]
        phi_hits = sum(1 for r in ratios if 1.5 <= r <= 1.7)
        score = round(phi_hits / len(ratios), 2)
        return f"{1 if score >= 0.3 else 0},[{phi_hits}],{score:.2f}"
    except:
        return "0,[],0.00"



#🎼 4. Tensão Harmônica entre Faixas
def tensao_harmonica_faixas(linha):
    # Divide em faixas 01-10, 11–20 etc. Verifica se soma de pares por faixa gera tensão (diferenças abruptas)
    try:
        nums = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n]
        pares = [n for n in nums if n % 2 == 0]
        faixas = [range(i, i+10) for i in range(1, 61, 10)]
        contagem = [sum(1 for p in pares if p in faixa) for faixa in faixas]
        gaps = [abs(contagem[i+1] - contagem[i]) for i in range(len(contagem)-1)]
        score = round(sum(gaps)/len(gaps), 2)
        return f"{1 if score > 1.5 else 0},[{','.join(map(str, contagem))}],{score:.2f}"
    except:
        return "0,[],0.00"



#🌊 5. Propagação Paritária 3D
def propagacao_pares_3d(linha, linha_ant):
    # Verifica se pares continuam "viajando" entre quadrantes consecutivos
    try:
        atual = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n]
        anterior = [int(n) for n in str(linha_ant.get("Números Sorteados", "")).split(",") if n]
        pares_atual = [n for n in atual if n % 2 == 0]
        pares_ant = [n for n in anterior if n % 2 == 0]
        migrados = [p for p in pares_atual if abs(p - min(pares_ant, key=lambda x: abs(x - p))) <= 5]
        score = round(len(migrados) / max(1, len(pares_atual)), 2)
        return f"{1 if score >= 0.4 else 0},[{','.join(map(str, migrados))}],{score:.2f}"
    except:
        return "0,[],0.00"



#🔁 6. Espiral por Linhas Visuais
def espiral_linhas_phi(linha):
    # Verifica se pares sobem ou descem linha a linha em padrão espiralado (raiz visual)
    try:
        nums = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n]
        pares = [n for n in nums if n % 2 == 0]
        linhas = [(n - 1) // 10 + 1 for n in pares]
        movimentos = [linhas[i+1] - linhas[i] for i in range(len(linhas)-1)]
        hits = sum(1 for m in movimentos if abs(m) == 1 or abs(m) == 2)
        score = round(hits / max(1, len(movimentos)), 2)
        return f"{1 if score >= 0.5 else 0},[{','.join(map(str, linhas))}],{score:.2f}"
    except:
        return "0,[],0.00"



#🧭 7. Vetor de Aceleração Numérica
def aceleracao_num3d(linha, linha_ant, linha_ant2):
    # Calcula a aceleração de sorteio → variação de deslocamento entre três concursos consecutivos
    try:
        atual = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n]
        ant = [int(n) for n in str(linha_ant.get("Números Sorteados", "")).split(",") if n]
        ant2 = [int(n) for n in str(linha_ant2.get("Números Sorteados", "")).split(",") if n]
        delta1 = [atual[i] - ant[i] for i in range(len(atual))]
        delta2 = [ant[i] - ant2[i] for i in range(len(ant))]
        aceleracoes = [delta1[i] - delta2[i] for i in range(len(delta1))]
        score = round(sum(abs(a) for a in aceleracoes)/len(aceleracoes), 2)
        return f"{1 if score >= 3 else 0},[{','.join(map(str, aceleracoes))}],{score:.2f}"
    except:
        return "0,[],0.00"



#🌌 8. Gravidade Numérica Simulada
def gravidade_numprob(linha):
    # Simula peso estatístico de cada número como "massa probabilística"
    try:
        nums = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n]
        pesos = [(61 - n) * 0.02 for n in nums]  # números baixos têm mais "gravidade"
        score = round(sum(pesos)/len(pesos), 2)
        return f"{1 if score > 0.65 else 0},[{','.join(map(str, nums))}],{score:.2f}"
    except:
        return "0,[],0.00"



#🛡️ 9. Resiliência Matricial
def resiliencia_3d(linha, linha_ant):
    # Mede se os números sorteados mantêm posições parecidas entre concursos consecutivos
    try:
        atual = sorted(int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n)
        anterior = sorted(int(n) for n in str(linha_ant.get("Números Sorteados", "")).split(",") if n)
        diferencas = [abs(atual[i] - anterior[i]) for i in range(len(atual))]
        resistencia = sum(1 for d in diferencas if d <= 2)
        score = round(resistencia / len(diferencas), 2)
        return f"{1 if score > 0.4 else 0},[{','.join(map(str, diferencas))}],{score:.2f}"
    except:
        return "0,[],0.00"



#📐 10. Ciclo Senoidal por Quadrantes
def ciclo_senoidal_quadrantes(linha):
    # Simula variação cíclica entre quadrantes com padrão senoidal (para pares)
    import math
    try:
        nums = [int(n) for n in str(linha.get("Números Sorteados", "")).split(",") if n]
        pares = [n for n in nums if n % 2 == 0]
        quadrantes = [(n - 1) // 15 + 1 for n in pares]  # divide cartela em 4 quadrantes de 15 números
        senoides = [round(math.sin(q * math.pi / 2), 2) for q in quadrantes]
        score = round(sum(abs(s) for s in senoides) / len(senoides), 2) if senoides else 0.00
        return f"{1 if score > 0.9 else 0},[{','.join(map(str, senoides))}],{score:.2f}"
    except:
        return "0,[],0.00"







def gerar_dados_AI_pro(df, mapa_ausencias_hist):
    registros = []

    for i, linha in df.iterrows():
        # 🧩 Pular linhas completamente vazias (evita erros de NaN no final do Excel)
        if linha.isna().all():
            continue

        # [NaN FIX] linhas novas (concursos recem-adicionados) tem NaN em algumas
        # colunas -> int(NaN) estourava. Preenche NaN->0 APOS o skip de linha vazia.
        linha = linha.fillna(0)
        linha_anterior = (df.iloc[i - 1] if i > 0 else df.iloc[0]).fillna(0)
        linha_2antes = (df.iloc[i - 2] if i > 1 else df.iloc[0]).fillna(0)

        registro = {           
            'Concurso': linha['Concurso'],
            **preencher_numeros_individuais(linha),
            'X_Cruzamento_Supermassivo': cruzamento_supermassivo(linha),
            'X_EspiralDourada': detecta_espiral_aurea(linha, linha_anterior),
            'X_Rotacao_Espiral_Local': rotacao_espiral_local(linha, linha_anterior),
            'X_Salto_Fibo_Matriz': salto_fibonacci_matriz(linha, linha_anterior),
            'X_Onda_Coluna_Phi': onda_coluna_phi(linha),
            'X_Tensao_Harmonica_Faixas': tensao_harmonica_faixas(linha),
            'X_Propagacao_Pares_3D': propagacao_pares_3d(linha, linha_anterior),
            'X_Espiral_Linhas_Phi': espiral_linhas_phi(linha),
            'X_Aceleracao_Num3D': aceleracao_num3d(linha, linha_anterior, linha_2antes),
            'X_Gravidade_NumProb': gravidade_numprob(linha),
            'X_Resiliencia_3D': resiliencia_3d(linha, linha_anterior),
            'X_Ciclo_Senoidal_Quadrantes': ciclo_senoidal_quadrantes(linha),
            'X_ScoreEstruturaDourada': score_estrutura_dourada(linha),
            'X_Pares_ColunaVisual': pares_por_coluna_visual(linha),
            'X_VizinhoPar_Anterior': vizinho_par_antecedente(linha, linha_anterior),
            'X_Pares_Quadrante': pares_por_quadrante(linha),
            'X_SemanaPar_BiasPares': semana_par_bias_pares(linha),
            'X_PrimeiroNum_Par': primeiro_numero_par(linha),
            'X_FinalRepetido_Pares': finais_repetidos_pares(linha),
            'X_Paridade_Posicional': padrao_paridade_posicional(linha),
            'X_IntervaloMedio_Pares': intervalo_medio_pares(linha),
            'X_MaiorGap_Pares': maior_gap_pares(linha),
            'X_Agrupamento_ParesFaixas': agrupamento_pares_faixas(linha),
            'X_FaseLua_BiasParidade': fase_lua_bias_paridade(linha),
            'X_Entropia_Paridade': entropia_paridade(linha),
            'X_Influencia_LunarAngular': influencia_lua_angulos(linha),
            
            
            'X_Espelhamento_Pares': espelhamento_pares(linha),
            'X_Inversao_Lua_Pares': inversao_lua_pares(linha, linha_anterior),
            'X_Dispersao_Pares': dispersao_pares(linha),
            'X_Anomalia_Temporal': anomalia_temporal(linha, df),
            'X_Forca_Paridade': analise_forca_paridade(linha),
            'X_Reversao_Pares': reversao_pos_sorteio_fraco(linha),
            'X_Contexto_Tempo_Pares': contexto_temporal_pares(linha),
            'X_Astral_Pares': astral_favoravel_pares(linha),
            'X_Indicadores_Pares': indicadores_numericos_pares(linha),
            'X_MMP_Paridade_20': mmp_paridade_pares(linha),
            'Freq_Matriz_Posicao': freq_matriz_posicao(linha, mapa_ausencias_hist),
            'Prob_Condicional': prob_condicional(linha),
            'Tendencia_Crescente': tendencia_crescente(linha),
            'Tendencia_Decrescente': tendencia_decrescente(linha),
            'Padrao_Quadrado': padrao_quadrado(linha),
            'Padrao_Cruz': padrao_cruz(linha),
            'Padrao_ZigZag': padrao_zigzag(linha),
            'RepeticaoTotal': repeticao_total(linha),
            'RepeticaoParcial': repeticao_parcial(linha),
            'Classificacao_RF': classificacao_rf(linha),
            'Classificacao_GB': classificacao_gb(linha),
            'Valida_KFold_5': valida_kfold_5(linha),
            'Treino_PenalizacaoErros': treino_penalizacao_erros(linha),
            'Resumo_Treino': resumo_treino(linha),
            'Par': preencher_par(linha),
            'Impar': preencher_impar(linha),
            'Primo': preencher_primo(linha),
            'Sequencia2': preencher_sequencia2(linha),
            'Sequencia3': preencher_sequencia3(linha),
            'Diagonal2': detectar_diagonal_n(linha,2),  # detecta até 2 em sequência
            'Diagonal3': detectar_diagonal_n(linha,3),  # mesmo função, ajusta pelo comprimento
            'Diagonal4': detectar_diagonal_n(linha,4),  # idem
            'PadraoL': detectar_padrao_L(linha),
            'DivisivelPor2': preencher_divisivel(linha, 2),
            'DivisivelPor3': preencher_divisivel(linha, 3),
            'DivisivelPor4': preencher_divisivel(linha, 4),
            'DivisivelPor5': preencher_divisivel(linha, 5),
            'ProximoDe_1': preencher_proximidade(linha, 1),
            'ProximoDe_2': preencher_proximidade(linha, 2),
            'PremioAlto': preencher_premio_alto(linha),
            'X_Astral_Estrategico': cruzamento_astral_estatistico(linha),
            'X_Pares_Repetidos': pares_repetidos_comuns(linha),
            'X_Cluster_Zodiacal': cluster_zodiacal_preditivo(linha),
            'X_Orbital_Salto': correlacao_orbital_salto(linha),
            'X_Matriz_Atrativo': ponto_matriz_atrativo(linha),
            'X_Fibo_Triangular': sequencia_fibo_triangular(linha),
            'X_Score_Global': score_estrategico_global(linha),
            'X_Tempo_Evento': correlacao_tempo_evento(linha),
            'X_Cod_Visuais': codificacao_padroes_visuais(linha),
            'X_Estrutura_Tripla': estrutura_tripla_padrao(linha),

            'X_Moldura_Primos' : cluster_moldura_primos(linha),
            'X_Repetidos_ClusterPCA' : cluster_pca_repetidos(linha),
            'X_Signo_Moldura' : correlacao_signo_moldura(linha),
            'X_Tendencia_Primos' : tendencia_primos_decrescente(linha),
            'X_Cluster_Atracao' : cluster_atracao_numerica(linha),
            'X_Ciclo_ParImpar' : ciclo_par_impar_harmonico(linha),
            'X_Fibo_Score' : ponto_fibonacci_combinado(linha),
            'X_Feriado_Cod' : cod_feriado_estrategico(linha),
            'X_Orbital_Lua' : orbital_lua_harmonico(linha),
            'X_Surto_Num' : surto_numerico_ascendente(linha),
            'X_Padrao_Segunda': padrao_por_dia_semana(linha, 'Segunda'),
            'X_Padrao_Terca': padrao_por_dia_semana(linha, 'Terça'),
            'X_Padrao_Quarta': padrao_por_dia_semana(linha, 'Quarta'),
            'X_Padrao_Quinta': padrao_por_dia_semana(linha, 'Quinta'),
            'X_Padrao_Sexta': padrao_por_dia_semana(linha, 'Sexta'),
            'X_Padrao_Sabado': padrao_por_dia_semana(linha, 'Sábado'),
            'X_Padrao_Domingo': padrao_por_dia_semana(linha, 'Domingo'),
            'X_LuaNova': padrao_por_fase_lua(linha, 'Nova'),
            'X_LuaCrescente': padrao_por_fase_lua(linha, 'Crescente'),
            'X_LuaCheia': padrao_por_fase_lua(linha, 'Cheia'),
            'X_LuaMinguante': padrao_por_fase_lua(linha, 'Minguante'),
            'X_Signo_Áries': padrao_por_signo_lua(linha, 'Áries'),
            'X_Signo_Touro': padrao_por_signo_lua(linha, 'Touro'),
            'X_Signo_Gêmeos': padrao_por_signo_lua(linha, 'Gêmeos'),
            'X_Signo_Câncer': padrao_por_signo_lua(linha, 'Câncer'),
            'X_Signo_Leão': padrao_por_signo_lua(linha, 'Leão'),
            'X_Signo_Virgem': padrao_por_signo_lua(linha, 'Virgem'),
            'X_Signo_Libra': padrao_por_signo_lua(linha, 'Libra'),
            'X_Signo_Escorpião': padrao_por_signo_lua(linha, 'Escorpião'),
            'X_Signo_Sagitário': padrao_por_signo_lua(linha, 'Sagitário'),
            'X_Signo_Capricórnio': padrao_por_signo_lua(linha, 'Capricórnio'),
            'X_Signo_Aquário': padrao_por_signo_lua(linha, 'Aquário'),
            'X_Signo_Peixes': padrao_por_signo_lua(linha, 'Peixes'),
            'X_Padroes_Agregados': padroes_combinados_agregados(linha),
            'X_Premio_Lua_Fibo': cruzamento_premio_lua_fibo(linha),
            'X_Premio_Terminacoes': cruzamento_premio_terminacoes(linha),
            'X_Tempo_Primos_Moldura_Cluster': cruzamento_tempo_primos_moldura_cluster(linha),
            'X_Triplo_Primo_Moldura_Cluster': cruzamento_primos_moldura_cluster_triplo(linha),
            'X_Cruzamento_Supermassivo': cruzamento_supermassivo(linha),
            'FaseLua_Signo': preencher_fase_lua_signo(linha)
         
        }

        registros.append(registro)

    # Salvar resultado final
    df_ai = pd.DataFrame(registros)
    caminho_saida = os.path.join("dados_sena", "saida_tratada.xlsx")
    with pd.ExcelWriter(caminho_saida, engine='openpyxl', mode='a', if_sheet_exists='replace') as writer:
        df_ai.to_excel(writer, sheet_name='dados_AI_pro', index=False)

    print("✅ Aba 'dados_AI_pro' atualizada com todos os padrões!")

def main():
    # 1. Carregue os dados
    df = carregar_dados()

    # 2. Crie o mapa de ausências históricas
    mapa_ausencias_hist = criar_mapa_ausencias(df)

    # 3. Gere a aba 'dados_AI_pro' com todos os padrões
    gerar_dados_AI_pro(df, mapa_ausencias_hist)

    # (continuação do seu pipeline: análise, chutes, treino etc.)
if __name__ == '__main__':
    main()