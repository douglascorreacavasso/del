# -*- coding: utf-8 -*-
"""
Arquivo: analise_padroes_excel_completo.py

SCRIPT DE ANÁLISE COMPLETA DE PADRÕES PARA JOGOS DE LOTERIA

Este código lê dados de um arquivo Excel e aplica uma série de algoritmos
para encontrar padrões, com base nas Hipóteses fornecidas pelo usuário.
Os resultados são consolidados em um motor de consenso e salvos em uma
nova aba no arquivo Excel.
"""

import logging
import pandas as pd
from pathlib import Path
from openpyxl import load_workbook
from openpyxl.styles import Font, Alignment
from openpyxl.utils import get_column_letter
from collections import Counter, defaultdict
import numpy as np
import json
import random
from typing import List, Dict, Tuple, Any, Optional
from datetime import datetime
import ast 
from ast import literal_eval
import time, contextlib, threading, os
from zipfile import BadZipFile
import re
from openpyxl import load_workbook
from openpyxl.utils.dataframe import dataframe_to_rows
from collections import Counter
from itertools import combinations
import tkinter as tk
from tkinter import messagebox

PRIMES_1_60 = {2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59}

import sys, io

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "dados_processados"
DATA_PATH = DATA_DIR / "laboratorio_palpites_esoterico.xlsx"

DATA_DIR.mkdir(exist_ok=True, parents=True)


sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# Definir variáveis globais usadas no cálculo
NUMEROS_A_SUGERIR = 6  # (ajustado: valor oficial)     # Quantos números serão sugeridos na hipótese final
NUMEROS_JOGO_MIN = 1       # Menor número possível
NUMEROS_JOGO_MAX = 60      # Maior número possível
PESO_ACERTO = 2.0          # Peso extra para acertos
PESO_ERRO = -0.5           # Penalização para erros
DECAY_TEMPO = 0.98         # Fator de decaimento por jogo antigo (tendência recente)

# --- Configurações da Análise ---
ARQUIVO_EXCEL = DATA_PATH
# Dimensões da grade para análises geométricas.
GRID_ROWS = 6
GRID_COLS = 10
# Limite de números a serem sugeridos em cada Hipótese.
NUMEROS_A_SUGERIR = 6
# Faixa de números do jogo (ex: 1 a 60 para a Mega-Sena)
NUMEROS_JOGO_MIN = 1
NUMEROS_JOGO_MAX = 60



# Caminhos padronizados (usados pelos utilitários/GUI)
DATA_PATH = ARQUIVO_EXCEL
DATA_DIR  = ARQUIVO_EXCEL.parent

# ==============================================================================
# FUNÇÕES AUXILIARES
# ==============================================================================


# EXCEL_LOCK_FILE = ARQUIVO_EXCEL + ".lock"
EXCEL_LOCK_FILE = str(ARQUIVO_EXCEL) + ".lock"

_GLOBAL_EXCEL_MUTEX = threading.Lock()


def _acquire_excel_lock(timeout=60):
    t0 = time.time()
    while True:
        try:
            fd = os.open(EXCEL_LOCK_FILE, os.O_CREAT | os.O_EXCL | os.O_RDWR)
            os.write(fd, str(os.getpid()).encode())
            return fd
        except FileExistsError:
            if time.time() - t0 > timeout:
                raise TimeoutError("Timeout aguardando lock do Excel.")
            time.sleep(0.2)

def _release_excel_lock(fd):
    try:
        os.close(fd)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.remove(EXCEL_LOCK_FILE)

def _wait_file_stable(path, checks=3, interval=0.4, timeout=30):
    t0 = time.time()
    last = None
    ok = 0
    while True:
        try:
            size = os.path.getsize(path)
        except FileNotFoundError:
            size = None
        if size is not None and size == last:
            ok += 1
            if ok >= checks:
                return True
        else:
            ok = 0
        last = size
        if time.time() - t0 > timeout:
            return False
        time.sleep(interval)


def num_to_coords(numero: int, rows: int, cols: int) -> Optional[Tuple[int, int]]:
    """Converte um número para as coordenadas (linha, coluna) em uma grade."""
    if not NUMEROS_JOGO_MIN <= numero <= NUMEROS_JOGO_MAX:
        return None
    col = (numero - 1) % cols
    row = (numero - 1) // cols
    return row, col

def coords_to_num(row: int, col: int, rows: int, cols: int) -> Optional[int]:
    """Converte coordenadas (linha, coluna) de volta para um número."""
    if not (0 <= row < rows and 0 <= col < cols):
        return None
    num = row * cols + col + 1
    if not NUMEROS_JOGO_MIN <= num <= NUMEROS_JOGO_MAX:
        return None
    return num

# --- NORMALIZADOR ÚNICO ---
def _normalizar_hipoteses(d: dict) -> dict:
    """Padroniza para {'hipotese': [...], 'analise_completa': {...}} em todos os itens."""
    norm = {}
    for k, v in d.items():
        if not isinstance(v, dict):
            continue
        hip = v.get('hipotese')
        if hip is None:
            hip = v.get('Hipótese') or v.get('Hipotese')
        analise = v.get('analise_completa')
        if analise is None:
            analise = v.get('Análise') or v.get('Analise') or {}
        norm[k] = {'hipotese': hip or [], 'analise_completa': analise}
    return norm

def parse_numeros_string(numeros_str: Any) -> List[int]:
    if isinstance(numeros_str, list):
        return [int(n) for n in numeros_str if isinstance(n, (int, float, str)) and str(n).isdigit()]
    if not isinstance(numeros_str, str):
        return []
    s = numeros_str.strip()
    if s.startswith('[') and s.endswith(']'):
        try:
            val = ast.literal_eval(s)
            return [int(n) for n in val if str(n).isdigit() or isinstance(n, (int, float))]
        except (ValueError, SyntaxError):
            pass
    parts = [p.strip() for p in s.replace(';', ',').split(',')]
    return [int(p) for p in parts if p.isdigit()]

def is_prime(n: int) -> bool:
    """Verifica se um número é primo."""
    if n <= 1:
        return False
    if n <= 3:
        return True
    if n % 2 == 0 or n % 3 == 0:
        return False
    i = 5
    while i * i <= n:
        if n % i == 0 or n % (i + 2) == 0:
            return False
        i += 6
    return True

def aplicar_filtro_distribuicao(numeros: List[int]) -> bool:
    """Verifica se os números sugeridos têm uma distribuição aceitável."""
    # Filtra sequências com números muito próximos (ex: 1, 2, 3, 4, 5, 6)
    numeros.sort()
    for i in range(len(numeros) - 2):
        if numeros[i+2] - numeros[i] < 3: # Se 3 números estiverem muito próximos
            return False
    return True

# ========================================================
# Função principal nova + Wrapper compatível
# ========================================================

def gerar_hipotese_a_partir_da_analise_explicada(
    nome_analise: str,
    numeros_encontrados: List[int],
    lista_resultados: List[List[int]],
    data_alvo: Optional[str] = None
) -> Dict[str, Any]:
    """Versão nova que gera hipótese com explicação e suporte a lista_resultados."""
    contagem = Counter(numeros_encontrados)
    numeros_selecionados = [item[0] for item in contagem.most_common(NUMEROS_A_SUGERIR)]
    if len(numeros_selecionados) < NUMEROS_A_SUGERIR:
        restantes = [n for n in range(NUMEROS_JOGO_MIN, NUMEROS_JOGO_MAX + 1) if n not in numeros_selecionados]
        numeros_selecionados.extend(random.sample(restantes, NUMEROS_A_SUGERIR - len(numeros_selecionados)))
    return {
        "Hipótese": sorted(numeros_selecionados),
        "Análise": f"A Hipótese '{nome_analise}' foi gerada com base nos números mais frequentes desta análise."
    }



def analise_frequencia(sorteios_data: List[List[int]], usar_peso_temporal: bool = False) -> Dict[str, Any]:
    """
    Hipótese A: Seleção por frequência (hot numbers).
    Se 'usar_peso_temporal' for True, dá mais peso aos sorteios recentes.
    Retorna um dicionário com a Hipótese de 6 números e a análise completa.
    """
    contagens = defaultdict(float)  # Usa float para armazenar pesos
    
    # 1. Calcular as frequências com ou sem peso temporal
    for i, sorteio in enumerate(sorteios_data):
        # A lista de sorteios deve ser ordenada do mais antigo para o mais recente
        # para que o peso temporal funcione corretamente (i+1)
        peso = i + 1 if usar_peso_temporal else 1 
        for num in sorteio:
            contagens[num] += peso

    # 2. Ordenar os números pelas frequências (do maior para o menor)
    frequencias_ordenadas = sorted(contagens.items(), key=lambda item: item[1], reverse=True)
    
    # 3. Gerar a Hipótese de 6 números a partir dos mais frequentes
    hipotese_6_numeros = [num for num, _ in frequencias_ordenadas[:NUMEROS_A_SUGERIR]]

    # 4. Cria o dicionário de análise completa para retorno
    analise_completa = {
        "frequencias_ordenadas": {num: freq for num, freq in frequencias_ordenadas}
    }
    
    return {
        "hipotese": hipotese_6_numeros,
        "analise_completa": analise_completa
    }

def analise_co_ocorrencia(sorteios_data: List[List[int]]) -> Dict[str, Any]:
    """
    Hipóteses B, E: Interseção, consenso e co-ocorrência.
    Retorna um dicionário com a Hipótese de 6 números e a análise completa.
    """
    co_ocorrencias = defaultdict(int)
    for sorteio in sorteios_data:
        sorteio_ordenado = sorted(list(set(sorteio)))
        for i in range(len(sorteio_ordenado)):
            for j in range(i + 1, len(sorteio_ordenado)):
                par = (sorteio_ordenado[i], sorteio_ordenado[j])
                co_ocorrencias[par] += 1
                
    pares_ordenados = sorted(co_ocorrencias.items(), key=lambda item: item[1], reverse=True)
    
    # Coleta todos os números dos pares mais frequentes
    numeros_da_hipotese = []
    for par, freq in pares_ordenados:
        numeros_da_hipotese.extend(list(par))
        # Para evitar que a lista cresça demais, para quando tiver números suficientes
        if len(set(numeros_da_hipotese)) >= NUMEROS_A_SUGERIR:
            break
            
    # Remove duplicatas e seleciona os 6 primeiros números
    hipotese_6_numeros = sorted(list(set(numeros_da_hipotese)))[:NUMEROS_A_SUGERIR]
    
    # Cria o dicionário de análise completa para retorno
    analise_completa = {
        "pares_ordenados": {f"{par[0]}-{par[1]}": freq for par, freq in pares_ordenados}
    }
    
    return {
        "hipotese": hipotese_6_numeros,
        "analise_completa": analise_completa
    }

def analise_consecutivos(sorteios_data: List[List[int]]) -> Dict[str, Any]:
    """
    Hipótese C: Priorização de pares/consecutivos.
    Retorna um dicionário com a Hipótese de 6 números e a análise completa.
    """
    pares_consecutivos = defaultdict(int)
    for sorteio in sorteios_data:
        sorteio_ordenado = sorted(list(set(sorteio)))
        for i in range(len(sorteio_ordenado) - 1):
            if sorteio_ordenado[i] + 1 == sorteio_ordenado[i+1]:
                par = (sorteio_ordenado[i], sorteio_ordenado[i+1])
                pares_consecutivos[par] += 1
                
    pares_ordenados = sorted(pares_consecutivos.items(), key=lambda item: item[1], reverse=True)
    
    # Coleta todos os números dos pares consecutivos mais frequentes
    numeros_da_hipotese = []
    for par, freq in pares_ordenados:
        numeros_da_hipotese.extend(list(par))
        if len(set(numeros_da_hipotese)) >= NUMEROS_A_SUGERIR:
            break
            
    # Remove duplicatas e seleciona os 6 primeiros números
    hipotese_6_numeros = sorted(list(set(numeros_da_hipotese)))[:NUMEROS_A_SUGERIR]
    
    # Cria o dicionário de análise completa para retorno
    analise_completa = {
        "pares_ordenados": {f"{par[0]}-{par[1]}": freq for par, freq in pares_ordenados}
    }
    
    return {
        "hipotese": hipotese_6_numeros,
        "analise_completa": analise_completa
    }

def analise_balanceamento_decenio(sorteios_data: List[List[int]]) -> Dict[str, Any]:
    """
    Hipótese D, F: Balanceamento por decênio e afinação.
    Retorna uma Hipótese de 6 números baseada nos decênios mais frequentes.
    """
    distribuicao_decenios = defaultdict(int)
    for sorteio in sorteios_data:
        decenios_sorteio = {n // 10 for n in sorteio if NUMEROS_JOGO_MIN <= n <= NUMEROS_JOGO_MAX}
        for decenio in decenios_sorteio:
            distribuicao_decenios[decenio] += 1
    
    decenios_ordenados = sorted(distribuicao_decenios.items(), key=lambda item: item[1], reverse=True)
    
    hipotese_6_numeros = []
    for decenio, _ in decenios_ordenados[:NUMEROS_A_SUGERIR]:
        numeros_decenio = [num for num in range(decenio * 10, (decenio + 1) * 10) if NUMEROS_JOGO_MIN <= num <= NUMEROS_JOGO_MAX]
        if numeros_decenio:
            hipotese_6_numeros.append(random.choice(numeros_decenio))
    
    while len(hipotese_6_numeros) < NUMEROS_A_SUGERIR:
        hipotese_6_numeros.append(random.randint(NUMEROS_JOGO_MIN, NUMEROS_JOGO_MAX))
    
    hipotese_6_numeros = sorted(list(set(hipotese_6_numeros)))[:NUMEROS_A_SUGERIR]

    analise_completa = {
        "distribuicao_decenios": {f"Decenio_{d}0s": c for d, c in distribuicao_decenios.items()}
    }
    
    return {
        "hipotese": hipotese_6_numeros,
        "analise_completa": analise_completa
    }

def analise_paridade_primalidade(sorteios_data: List[List[int]]) -> Dict[str, Any]:
    """Analisa frequência por paridade e primalidade."""
    all_numbers = [num for sub in sorteios_data for num in sub]
    counts = Counter(all_numbers)

    par_primo = [n for n, c in counts.items() if n % 2 == 0 and is_prime(n) for _ in range(c)]
    impar_primo = [n for n, c in counts.items() if n % 2 != 0 and is_prime(n) for _ in range(c)]
    par_nao_primo = [n for n, c in counts.items() if n % 2 == 0 and not is_prime(n) for _ in range(c)]
    impar_nao_primo = [n for n, c in counts.items() if n % 2 != 0 and not is_prime(n) for _ in range(c)]

    categorias = {
        "par_primo": par_primo,
        "impar_primo": impar_primo,
        "par_nao_primo": par_nao_primo,
        "impar_nao_primo": impar_nao_primo
    }

    hipotese_fonte = max(categorias.values(), key=len)
    if not hipotese_fonte:
        logging.warning("Nenhuma categoria encontrada. Gerando aleatórios.")
        hipotese = random.sample(range(NUMEROS_JOGO_MIN, NUMEROS_JOGO_MAX + 1), NUMEROS_A_SUGERIR)
    else:
        hipotese = gerar_hipotese_a_partir_da_analise("analise_paridade_primalidade", hipotese_fonte)

    return {
        "hipotese": hipotese,
        "analise_completa": {k: list(set(v)) for k, v in categorias.items()}
    }



def analise_gap(sorteios_data: List[List[int]]) -> Dict[str, Any]:
    """
    Hipótese 1: Gap Analysis (Análise de Intervalos).
    Retorna uma Hipótese de 6 números com os menores desvios-padrão de gap (mais previsíveis).
    """
    if len(sorteios_data) < 2:
        return {"hipotese": [], "analise_completa": "Necessário pelo menos 2 sorteios para esta análise."}

    posicao_sorteios = defaultdict(list)
    for i, sorteio in enumerate(sorteios_data):
        for num in sorteio:
            posicao_sorteios[num].append(i)
    
    gaps = defaultdict(list)
    for num, posicoes in posicao_sorteios.items():
        if len(posicoes) > 1:
            for i in range(len(posicoes) - 1):
                gap = posicoes[i+1] - posicoes[i]
                gaps[num].append(gap)
    
    resultados = {}
    for num in gaps.keys():
        std_gap = np.std(gaps[num])
        resultados[num] = std_gap

    numeros_ordenados_por_std = sorted(resultados.items(), key=lambda item: item[1])
    hipotese_6_numeros = [num for num, _ in numeros_ordenados_por_std[:NUMEROS_A_SUGERIR]]

    return {
        "hipotese": hipotese_6_numeros,
        "analise_completa": {"std_gaps": resultados}
    }

def analise_posicao_especifica(sorteios_data: List[List[int]]) -> Dict[str, Any]:
    """
    Hipótese 2: Análise de Posição Específica.
    Identifica os números mais frequentes em cada uma das 6 posições de sorteio.
    """
    frequencias_por_posicao = [defaultdict(int) for _ in range(NUMEROS_A_SUGERIR)]
    for sorteio in sorteios_data:
        sorteio_ordenado = sorted(sorteio)
        for i, num in enumerate(sorteio_ordenado):
            if i < NUMEROS_A_SUGERIR:
                frequencias_por_posicao[i][num] += 1
    
    hipotese_6_numeros = []
    analise_completa = {}
    for i, frequencias in enumerate(frequencias_por_posicao):
        if frequencias:
            numero_mais_frequente = max(frequencias, key=frequencias.get)
            hipotese_6_numeros.append(numero_mais_frequente)
            analise_completa[f"posicao_{i+1}"] = dict(frequencias)
        else:
            hipotese_6_numeros.append(random.randint(NUMEROS_JOGO_MIN, NUMEROS_JOGO_MAX))

    return {
        "hipotese": sorted(list(set(hipotese_6_numeros)))[:NUMEROS_A_SUGERIR],
        "analise_completa": analise_completa
    }

def analise_grafos_co_ocorrencia(sorteios_data: List[List[int]]) -> Dict[str, Any]:
    """
    Hipótese 3: Grafos de Co-ocorrência.
    Identifica os números mais 'centrais' ou com mais conexões em um grafo de co-ocorrência.
    (Placeholder, pois a implementação completa é complexa)
    """
    # Placeholder - a implementação real exigiria bibliotecas como networkx
    return analise_frequencia(sorteios_data)

def analise_geometrica_cruzamento(sorteios_data: List[List[int]]) -> Dict[str, Any]:
    """
    Hipótese 4: Análise Geométrica (Cruzamento de Diagonais).
    Identifica os números que estão em cruzamentos de diagonais em uma grade 6x10.
    """
    cruzamentos = defaultdict(int)
    for sorteio in sorteios_data:
        for num in sorteio:
            row, col = num_to_coords(num, GRID_ROWS, GRID_COLS)
            if row is not None:
                # Diagonal principal
                if row == col:
                    for i in range(GRID_ROWS):
                        if i == row:
                            continue
                        cruzamentos[coords_to_num(i, col, GRID_ROWS, GRID_COLS)] += 1
                # Diagonal secundária
                if row + col == GRID_ROWS - 1:
                    for i in range(GRID_ROWS):
                        if i == row:
                            continue
                        cruzamentos[coords_to_num(i, col, GRID_ROWS, GRID_COLS)] += 1
    
    numeros_cruzamento = sorted(cruzamentos.items(), key=lambda item: item[1], reverse=True)
    hipotese = [num for num, _ in numeros_cruzamento[:NUMEROS_A_SUGERIR]]
    
    return {
        "hipotese": hipotese if hipotese else [random.randint(1, 60) for _ in range(NUMEROS_A_SUGERIR)],
        "analise_completa": {"cruzamentos": dict(cruzamentos)}
    }

def analise_soma_ponderada(sorteios_data: List[List[int]]) -> Dict[str, Any]:
    """
    Hipótese 5: Soma Ponderada dos Números.
    Calcula a média ponderada das somas dos sorteios e sugere números próximos.
    """
    somas = [sum(s) for s in sorteios_data]
    if not somas:
        return {"hipotese": [], "analise_completa": "Não há sorteios para análise de soma."}
    
    # Pondera as somas dos sorteios mais recentes
    soma_ponderada = sum(soma * (i+1) for i, soma in enumerate(somas)) / sum(range(1, len(somas)+1))
    
    # Sugere números com base na soma ponderada
    # Esta é uma lógica simplificada. Uma implementação real seria mais complexa.
    hipotese_6_numeros = sorted(list(set(np.random.randint(int(soma_ponderada/NUMEROS_A_SUGERIR) - 5, int(soma_ponderada/NUMEROS_A_SUGERIR) + 5, NUMEROS_A_SUGERIR))))
    
    return {
        "hipotese": hipotese_6_numeros,
        "analise_completa": {"soma_ponderada": soma_ponderada}
    }

def analise_padrao_simetria(sorteios_data: List[List[int]]) -> Dict[str, Any]:
    """
    Hipótese 6: Padrão de Simetria.
    Identifica números simétricos na grade 6x10 em relação ao centro (30.5).
    """
    simetria_counts = defaultdict(int)
    for sorteio in sorteios_data:
        for num in sorteio:
            simetrico = 61 - num
            if simetrico in sorteio:
                simetria_counts[num] += 1
    
    numeros_simetricos = sorted(simetria_counts.items(), key=lambda item: item[1], reverse=True)
    
    hipotese = []
    for num, _ in numeros_simetricos:
        if len(hipotese) < NUMEROS_A_SUGERIR:
            hipotese.append(num)
    
    while len(hipotese) < NUMEROS_A_SUGERIR:
        hipotese.append(random.randint(1, 60))
        
    hipotese = sorted(list(set(hipotese)))[:NUMEROS_A_SUGERIR]
    
    return {
        "hipotese": hipotese,
        "analise_completa": {"numeros_simetricos": dict(simetria_counts)}
    }

def analise_variacao(sorteios_data: List[List[int]]) -> Dict[str, Any]:
    """
    Hipótese 7: Análise de Variação (números que estão para sair).
    Identifica os números que não foram sorteados por um longo período (cold numbers).
    """
    all_numbers = set(range(1, 61))
    recent_numbers = set([num for sublist in sorteios_data[-10:] for num in sublist])
    cold_numbers = sorted(list(all_numbers - recent_numbers))
    
    hipotese = random.sample(cold_numbers, min(len(cold_numbers), NUMEROS_A_SUGERIR))
    
    while len(hipotese) < NUMEROS_A_SUGERIR:
        hipotese.append(random.randint(1, 60))
    
    hipotese = sorted(list(set(hipotese)))[:NUMEROS_A_SUGERIR]

    return {
        "hipotese": hipotese,
        "analise_completa": {"cold_numbers": cold_numbers}
    }

def analise_padrao_snake(sorteios_data: List[List[int]]) -> Dict[str, Any]:
    """
    Hipótese 8: Padrão Snake.
    Identifica a frequência de números que formam padrões de cobra na grade 6x10.
    (Placeholder, pois a implementação completa é complexa)
    """
    # Placeholder - a implementação real é complexa
    return analise_geometrica_cruzamento(sorteios_data)

def analise_retorno_rapido(sorteios_data: List[List[int]]) -> Dict[str, Any]:
    """
    Hipótese 9: Análise de Retorno Rápido (números que saem em sorteios seguidos).
    Identifica números que apareceram nos sorteios mais recentes.
    """
    if len(sorteios_data) < 2:
        return {"hipotese": [], "analise_completa": "Não há sorteios suficientes."}
    
    ultimos_sorteios = sorteios_data[-2:]
    numeros_recentes = Counter([num for sublist in ultimos_sorteios for num in sublist])
    
    hipotese = sorted(list(numeros_recentes.keys()), key=lambda x: numeros_recentes[x], reverse=True)[:NUMEROS_A_SUGERIR]

    while len(hipotese) < NUMEROS_A_SUGERIR:
        hipotese.append(random.randint(1, 60))
    
    hipotese = sorted(list(set(hipotese)))[:NUMEROS_A_SUGERIR]

    return {
        "hipotese": hipotese,
        "analise_completa": {"numeros_recentes": dict(numeros_recentes)}
    }

def analise_cluster_espacial(sorteios_data: List[List[int]]) -> Dict[str, Any]:
    """
    Hipótese 10: Análise de Cluster Espacial.
    Identifica números que tendem a aparecer próximos na grade 6x10 (Mega-Sena: 1 a 60).
    """

    # Função auxiliar para mapear número para coordenada (linha, coluna)
    def numero_para_coord(num: int) -> Tuple[int, int]:
        linha = (num - 1) // 10  # 0 a 5
        coluna = (num - 1) % 10  # 0 a 9
        return linha, coluna

    # Contagem de proximidade: cada número recebe pontos quando aparece perto de outro
    proximidade_score = defaultdict(int)

    for sorteio in sorteios_data:
        coords = {n: numero_para_coord(n) for n in sorteio}
        for num1, (l1, c1) in coords.items():
            for num2, (l2, c2) in coords.items():
                if num1 != num2:
                    # Distância de Manhattan (|dx| + |dy|)
                    dist = abs(l1 - l2) + abs(c1 - c2)
                    # Considera "cluster" quando distância é 1 ou 2
                    if dist <= 2:
                        proximidade_score[num1] += 1

    # Ordena por pontuação de proximidade
    mais_proximos = sorted(proximidade_score.items(), key=lambda x: x[1], reverse=True)
    numeros_finais = [n for n, _ in mais_proximos[:NUMEROS_A_SUGERIR]]

    # Completa se faltarem números
    if len(numeros_finais) < NUMEROS_A_SUGERIR:
        restantes = [n for n in range(NUMEROS_JOGO_MIN, NUMEROS_JOGO_MAX + 1) if n not in numeros_finais]
        numeros_finais.extend(random.sample(restantes, NUMEROS_A_SUGERIR - len(numeros_finais)))

    return {
        "hipotese": sorted(numeros_finais),
        "analise_completa": {
            "pontuacao_proximidade": dict(proximidade_score)
        }
    }




def analise_modular_resto(sorteios_data: List[List[int]]) -> Dict[str, Any]:
    """Hipótese 11: Análise Modular (Resto de Divisão) usando m=5."""
    resto_counts = defaultdict(int)
    for sorteio in sorteios_data:
        for num in sorteio:
            resto_counts[num % 5] += 1

    resto_ordenado = sorted(resto_counts.items(), key=lambda item: item[1], reverse=True)

    hipotese_fonte = []
    for resto, _ in resto_ordenado[:2]:
        numeros_resto = [n for n in range(NUMEROS_JOGO_MIN, NUMEROS_JOGO_MAX + 1) if n % 5 == resto]
        hipotese_fonte.extend(numeros_resto)

    if not hipotese_fonte:
        logging.warning("Nenhum número encontrado para restos modulares frequentes. Gerando aleatórios.")
        hipotese = random.sample(range(NUMEROS_JOGO_MIN, NUMEROS_JOGO_MAX + 1), NUMEROS_A_SUGERIR)
    else:
        hipotese = gerar_hipotese_a_partir_da_analise("analise_modular_resto", hipotese_fonte)

    return {"hipotese": hipotese, "analise_completa": {"restos": dict(resto_counts)}}



def analise_movimento(sorteios_data: List[List[int]]) -> Dict[str, Any]:
    """
    Hipótese 12: Análise de Movimento (hot-spots na grade).
    Identifica os 'hot-spots' (células mais frequentes) na grade 6x10.
    """
    hot_spots = defaultdict(int)
    for sorteio in sorteios_data:
        for num in sorteio:
            coords = num_to_coords(num, GRID_ROWS, GRID_COLS)
            if coords:
                # Corrigido: Convertendo a tupla de coordenadas para string
                hot_spots[str(coords)] += 1
    
    hot_spots_ordenados = sorted(hot_spots.items(), key=lambda item: item[1], reverse=True)
    
    hipotese = []
    for coords_str, _ in hot_spots_ordenados[:NUMEROS_A_SUGERIR]:
        #coords = eval(coords_str) # Converte a string de volta para tupla
        coords = literal_eval(coords_str)  
        num = coords_to_num(coords[0], coords[1], GRID_ROWS, GRID_COLS)
        if num:
            hipotese.append(num)

    hipotese = sorted(list(set(hipotese)))[:NUMEROS_A_SUGERIR]
    
    return {
        "hipotese": hipotese if hipotese else [random.randint(1, 60) for _ in range(NUMEROS_A_SUGERIR)],
        "analise_completa": {"hot_spots": dict(hot_spots)}
    }

def analise_harmonicos_relacoes(sorteios_data: List[List[int]]) -> Dict[str, Any]:
    """
    Hipótese 13: Análise de Harmônicos e Relações.
    Identifica números que são múltiplos ou divisores de números frequentes.
    (Placeholder)
    """
    return analise_frequencia(sorteios_data, usar_peso_temporal=True)

def analise_temperatura_numeros(sorteios_data: List[List[int]]) -> Dict[str, Any]:
    """
    Hipótese 14: Temperatura dos Números (frio, morno, quente).
    (Placeholder)
    """
    # Placeholder
    return analise_frequencia(sorteios_data)

def analise_zonas_exclusao(sorteios_data: List[List[int]]) -> Dict[str, Any]:
    """
    Hipótese 15: Análise de Zonas de Exclusão.
    Identifica zonas da grade 6x10 que estão com baixa frequência.
    """
    zonas = defaultdict(int)
    for sorteio in sorteios_data:
        for num in sorteio:
            row, col = num_to_coords(num, GRID_ROWS, GRID_COLS)
            if row is not None:
                zona = (row // 3, col // 5) # Divide a grade em 2x2 zonas
                # Corrigido: Convertendo a tupla de zona para string
                zonas[str(zona)] += 1
    
    if not zonas:
      return {"hipotese": [], "analise_completa": "Nenhuma zona encontrada."}

    zona_mais_fria_str = min(zonas, key=zonas.get)
    #zona_mais_fria = eval(zona_mais_fria_str)
    zona_mais_fria = literal_eval(zona_mais_fria_str)  # analise_zonas_exclusao
    
    numeros_zona_fria = []
    start_row = zona_mais_fria[0] * 3
    start_col = zona_mais_fria[1] * 5
    for r in range(start_row, start_row + 3):
        for c in range(start_col, start_col + 5):
            num = coords_to_num(r, c, GRID_ROWS, GRID_COLS)
            if num:
                numeros_zona_fria.append(num)
    
    hipotese = random.sample(numeros_zona_fria, min(len(numeros_zona_fria), NUMEROS_A_SUGERIR))

    while len(hipotese) < NUMEROS_A_SUGERIR:
        hipotese.append(random.randint(1, 60))
    
    hipotese = sorted(list(set(hipotese)))[:NUMEROS_A_SUGERIR]

    return {
        "hipotese": hipotese,
        "analise_completa": {"zonas_frequencia": dict(zonas)}
    }

# def analise_markov_transitions(sorteios_data: List[List[int]]) -> Dict[str, Any]:
#     """
#     Hipótese 16: Cadeias de Markov.
#     Analisa a probabilidade de um número sair após outro.
#     (Placeholder)
#     """
#     # Placeholder
#     return analise_co_ocorrencia(sorteios_data)


def analise_markov_transitions(sorteios_data: List[List[int]]) -> Dict[str, Any]:
    """
    Hipótese 16: Cadeias de Markov.
    Analisa a probabilidade de um número sair após outro.

    - Constrói uma matriz de transição (n → próximo número).
    - Calcula frequências e probabilidades.
    - Se sorteios_data estiver vazio, retorna aviso sem quebrar.
    """

    # 🔒 Proteção contra lista vazia
    if not sorteios_data:
        return {
            "hipotese": [],
            "analise_completa": {"aviso": "Nenhum sorteio fornecido para análise de transições (Markov)."}
        }

    # 📊 Inicializa matriz de transições
    transicoes = defaultdict(lambda: defaultdict(int))

    for sorteio in sorteios_data:
        ordenado = sorted(sorteio)
        for i in range(len(ordenado) - 1):
            atual, proximo = ordenado[i], ordenado[i + 1]
            transicoes[atual][proximo] += 1

    # 🔧 Constrói tabela de probabilidades normalizadas
    trans_prob = {}
    for num, prox_dict in transicoes.items():
        total = sum(prox_dict.values())
        if total > 0:
            trans_prob[num] = {prox: cnt / total for prox, cnt in prox_dict.items()}

    # 🎯 Gera hipótese inicial:
    # começa da mediana dos números mais sorteados e segue a cadeia mais provável
    todos_numeros = [n for sub in sorteios_data for n in sub]
    start = int(np.median(todos_numeros)) if todos_numeros else NUMEROS_JOGO_MIN
    start = max(NUMEROS_JOGO_MIN, min(NUMEROS_JOGO_MAX, start))

    hipotese = [start]
    atual = start
    tentativas = 0

    while len(hipotese) < NUMEROS_A_SUGERIR and tentativas < 100:
        if atual not in trans_prob or not trans_prob[atual]:
            break  # sem transições conhecidas para este número

        # escolhe o próximo número mais provável
        prox = max(trans_prob[atual].items(), key=lambda kv: kv[1])[0]
        if prox not in hipotese and NUMEROS_JOGO_MIN <= prox <= NUMEROS_JOGO_MAX:
            hipotese.append(prox)
        else:
            # fallback aleatório se o mais provável já está na lista
            prox = random.randint(NUMEROS_JOGO_MIN, NUMEROS_JOGO_MAX)
            if prox not in hipotese:
                hipotese.append(prox)
        atual = prox
        tentativas += 1

    # 🔄 Completa com números aleatórios se necessário
    while len(hipotese) < NUMEROS_A_SUGERIR and tentativas < 200:
        x = random.randint(NUMEROS_JOGO_MIN, NUMEROS_JOGO_MAX)
        if x not in hipotese:
            hipotese.append(x)
        tentativas += 1

    hipotese = sorted(list(set(hipotese)))[:NUMEROS_A_SUGERIR]

    return {
        "hipotese": hipotese,
        "analise_completa": {
            "transicoes": {k: dict(v) for k, v in transicoes.items()},
            "probabilidades": trans_prob,
            "qtd_sorteios": len(sorteios_data)
        }
    }


def analise_padrao_diferencas(sorteios_data: List[List[int]]) -> Dict[str, Any]:
    """
    Hipótese 17: Frequência das diferenças entre números consecutivos.

    - Calcula as diferenças entre números consecutivos em todos os sorteios.
    - Identifica as diferenças mais frequentes.
    - Usa essas diferenças para sugerir novos números.
    - Garante que 'x' (random) seja sempre inicializado corretamente.
    - Se não houver dados suficientes, retorna vazio ou loga aviso.
    """

    # 🔒 Proteção contra lista vazia
    if not sorteios_data:
        return {
            "hipotese": [],
            "analise_completa": {"aviso": "Nenhum sorteio fornecido para análise de diferenças."}
        }

    diferencas = defaultdict(int)

    # 📊 Calcula diferenças consecutivas dentro de cada sorteio
    for sorteio in sorteios_data:
        ordenado = sorted(sorteio)
        for i in range(len(ordenado) - 1):
            diferencas[ordenado[i + 1] - ordenado[i]] += 1

    # Ordena diferenças por frequência
    diff_ordenadas = sorted(diferencas.items(), key=lambda item: item[1], reverse=True)
    diff_mais_frequentes = [d for d, _ in diff_ordenadas[:NUMEROS_A_SUGERIR]]

    # Ponto de partida baseado na mediana de todos os números já sorteados
    todos_numeros = [n for sub in sorteios_data for n in sub]
    start = int(np.median(todos_numeros)) if todos_numeros else NUMEROS_JOGO_MIN
    start = max(NUMEROS_JOGO_MIN, min(NUMEROS_JOGO_MAX, start))

    hipotese = [start]

    # 🔁 Constrói sequência usando diferenças mais frequentes
    for diff in diff_mais_frequentes:
        nxt = hipotese[-1] + diff
        if NUMEROS_JOGO_MIN <= nxt <= NUMEROS_JOGO_MAX and nxt not in hipotese:
            hipotese.append(nxt)
        if len(hipotese) == NUMEROS_A_SUGERIR:
            break

    # 🔄 Completa com números aleatórios se ainda não atingiu o total
    # Sempre inicializa x para evitar erro de variável não associada
    tentativas = 0
    while len(hipotese) < NUMEROS_A_SUGERIR and tentativas < 100:  # proteção contra loop infinito
        x = random.randint(NUMEROS_JOGO_MIN, NUMEROS_JOGO_MAX)
        if x not in hipotese:
            hipotese.append(x)
        tentativas += 1

    # 🔧 Garante unicidade e tamanho correto
    hipotese = sorted(list(set(hipotese)))[:NUMEROS_A_SUGERIR]

    return {
        "hipotese": hipotese,
        "analise_completa": {
            "diferencas_frequentes": diff_mais_frequentes,
            "todas_diferencas": dict(diferencas),
            "qtd_sorteios": len(sorteios_data)
        }
    }




# ==============================================================================
# MOTOR DE CONSENSO
# ==============================================================================
# def gerar_hipotese_consenso(todas_as_hipoteses: Dict[str, Any], historico_jogos: pd.DataFrame) -> Dict[str, Any]:
#     """
#     Motor de Consenso Inteligente (mini-IA) para encontrar a melhor hipótese combinatória.

#     Analisa todas as hipóteses geradas, ajusta pesos com base no histórico de acertos/erros
#     e na tendência temporal, e gera a hipótese final mais promissora.

#     Args:
#         todas_as_hipoteses (Dict[str, Any]): Dicionário com todas as hipóteses.
#         historico_jogos (pd.DataFrame): DataFrame com histórico de jogos.

#     Returns:
#         Dict[str, Any]: Dicionário com a hipótese final e explicação.
#     """
#     logging.info("Iniciando motor de consenso aprimorado...")

#     # ========================
#     # 1. Contagem de frequência geral
#     # ========================
#     logging.info("Calculando frequência dos números nas hipóteses...")
#     frequencia_total = Counter([num for hip in todas_as_hipoteses.values() for num in hip['Hipótese']])

#     # ========================
#     # 2. Ajuste de pesos com base no histórico
#     # ========================
#     pesos_por_numero = defaultdict(lambda: 1.0)  # Peso inicial

#     if not historico_jogos.empty:
#         logging.info("Ajustando pesos com base no histórico de jogos...")
#         hoje = datetime.now()

#         for idx, row in historico_jogos.iterrows():
#             numeros_sorteados = row.get('Números Sorteados', [])
#             data_jogo = row.get('Data Sorteio', None)

#             # Fator temporal: jogos mais recentes têm mais peso
#             fator_tempo = 1.0
#             if isinstance(data_jogo, (str, datetime)):
#                 try:
#                     if isinstance(data_jogo, str):
#                         data_jogo = datetime.strptime(data_jogo, "%Y-%m-%d")
#                     dias_passados = (hoje - data_jogo).days
#                     fator_tempo = DECAY_TEMPO ** (dias_passados / 7)  # Decai por semana
#                 except:
#                     pass

#             # Ajusta pesos para acertos
#             for num in numeros_sorteados:
#                 pesos_por_numero[num] += PESO_ACERTO * fator_tempo

#             # Penaliza números que estavam na hipótese mas não saíram
#             numeros_errados = [n for n in range(NUMEROS_JOGO_MIN, NUMEROS_JOGO_MAX + 1) if n not in numeros_sorteados]
#             for num in numeros_errados:
#                 pesos_por_numero[num] += PESO_ERRO * fator_tempo

#     # ========================
#     # 3. Cálculo da pontuação final
#     # ========================
#     logging.info("Calculando pontuação final combinando frequência e pesos...")
#     pontuacao = defaultdict(float)

#     for numero in range(NUMEROS_JOGO_MIN, NUMEROS_JOGO_MAX + 1):
#         freq = frequencia_total.get(numero, 0)
#         peso = pesos_por_numero[numero]
#         pontuacao[numero] = freq * peso

#     # ========================
#     # 4. Ordenação e escolha final
#     # ========================
#     logging.info("Selecionando números mais promissores...")
#     numeros_consenso = sorted(pontuacao.keys(), key=lambda n: pontuacao[n], reverse=True)

#     # Seleciona os mais bem pontuados
#     hipotese_final = sorted(numeros_consenso[:NUMEROS_A_SUGERIR])

#     # ========================
#     # 5. Complemento em caso de falta
#     # ========================
#     if len(hipotese_final) < NUMEROS_A_SUGERIR:
#         faltando = NUMEROS_A_SUGERIR - len(hipotese_final)
#         restantes = [n for n in range(NUMEROS_JOGO_MIN, NUMEROS_JOGO_MAX + 1) if n not in hipotese_final]
#         if restantes:
#             hipotese_final.extend(random.sample(restantes, faltando))
#             hipotese_final = sorted(hipotese_final)

#     # ========================
#     # 6. Explicação detalhada
#     # ========================
#     logging.info(f"Hipótese final gerada: {hipotese_final}")
#     explicacao = (
#         f"A hipótese foi gerada a partir de {len(todas_as_hipoteses)} hipóteses analisadas.\n"
#         f"Cada número recebeu uma pontuação baseada na frequência de ocorrência nas hipóteses, "
#         f"no peso histórico de acertos/erros e na relevância temporal (mais recentes têm mais peso).\n"
#         f"Parâmetros usados: PESO_ACERTO={PESO_ACERTO}, PESO_ERRO={PESO_ERRO}, DECAY_TEMPO={DECAY_TEMPO}.\n"
#         f"Números escolhidos ({', '.join(map(str, hipotese_final))}) são os mais promissores "
#         f"de acordo com essa análise combinada."
#     )

#     return {
#         "Hipótese_Consenso_Final": hipotese_final,
#         "Análise_Consenso": explicacao
#     }

# ==============================================================================
# NOVAS FUNÇÕES DE ANÁLISE E CONSENSO
# ==============================================================================
def gerar_hipotese_a_partir_da_analise(nome_analise: str, numeros_encontrados: List[int], lista_resultados: Optional[List[List[int]]] = None, data_alvo: Optional[str] = None):
    """
    Wrapper de compatibilidade para funções antigas.
    21/11/2026 (Claude): aceita também lista_resultados e data_alvo, que as análises 'Centrais' e 'Primos'
    já passavam (antes davam TypeError por receber 3 valores). Backup: E:\\BACKUPS_CLAUDE\\21NOV_familia_esoterica.
    """
    return gerar_hipotese_a_partir_da_analise_explicada(nome_analise, numeros_encontrados, lista_resultados or [], data_alvo)["Hipótese"]



def gerar_hipotese_a_partir_da_analise_explicada(nome_analise: str, numeros_encontrados: List[int], lista_resultados: List[List[int]], data_alvo: Optional[str] = None) -> Dict[str, Any]:
    """
    Gera uma Hipótese de números a partir da análise fornecida, mas agora
    retornando um dicionário com os números e uma explicação.
    
    Args:
        nome_analise (str): O nome da análise que gerou os números.
        numeros_encontrados (List[int]): A lista de números encontrados pela análise.
        lista_resultados (List[List[int]]): A lista de todos os sorteios, para contexto.
        data_alvo (Optional[str]): Data do sorteio alvo, se houver.
        
    Returns:
        Dict[str, Any]: Um dicionário com a Hipótese e uma explicação.
    """
    contagem = Counter(numeros_encontrados)
    
    # Pega os números mais frequentes
    numeros_selecionados = [item[0] for item in contagem.most_common(NUMEROS_A_SUGERIR)]
    
    # Se a análise não gerou números suficientes, completa aleatoriamente
    if len(numeros_selecionados) < NUMEROS_A_SUGERIR:
        numeros_restantes = [n for n in range(NUMEROS_JOGO_MIN, NUMEROS_JOGO_MAX + 1) if n not in numeros_selecionados]
        numeros_selecionados.extend(random.sample(numeros_restantes, NUMEROS_A_SUGERIR - len(numeros_selecionados)))
        
    explicacao = (
        f"A Hipótese '{nome_analise}' foi gerada com base nos números mais frequentes "
        f"encontrados nesta análise específica."
    )
    
    return {
        "Hipótese": sorted(numeros_selecionados),
        "Análise": explicacao
    }
    resultado = gerar_hipotese_a_partir_da_analise_explicada(nome_analise, numeros_encontrados, [])
    return resultado["Hipótese"]



def gerar_hipoteses_individuais(sorteios: pd.DataFrame) -> Dict[str, Any]:
    """
    Gera Hipóteses baseadas em análises individuais do histórico de sorteios.
    
    Args:
        sorteios (pd.DataFrame): DataFrame com os sorteios.
    
    Returns:
        Dict[str, Any]: Dicionário com as Hipóteses individuais.
    """
    logging.info("Iniciando a geração de Hipóteses individuais...")
    todas_as_hipoteses = {}
    todos_os_numeros_sorteados = [n for sublist in sorteios['Números Sorteados'].tolist() for n in sublist]

    # Exemplo 1: Análise de números pares/ímpares
    numeros_pares = [n for n in todos_os_numeros_sorteados if n % 2 == 0]
    #hipotese_pares = gerar_hipotese_a_partir_da_analise('Pares', numeros_pares, sorteios['Números Sorteados'].tolist())
    hipotese_pares = gerar_hipotese_a_partir_da_analise_explicada('Pares', numeros_pares, sorteios['Números Sorteados'].tolist())
# idem para 'Centrais' e 'Primos'

    todas_as_hipoteses['Hipótese_Pares'] = hipotese_pares

    # Exemplo 2: Análise de números na grade central
    numeros_centrais = []
    for num_list in sorteios['Números Sorteados'].tolist():
        for num in num_list:
            coords = num_to_coords(num, GRID_ROWS, GRID_COLS)
            if coords and coords[0] in [2, 3] and coords[1] in [3, 4, 5, 6]:
                numeros_centrais.append(num)
    hipotese_centrais = gerar_hipotese_a_partir_da_analise('Centrais', numeros_centrais, sorteios['Números Sorteados'].tolist())
    todas_as_hipoteses['Hipótese_Centrais'] = hipotese_centrais
    
    # Exemplo 3: Análise de números primos
    def is_prime(n):
        if n < 2: return False
        for i in range(2, int(n**0.5) + 1):
            if n % i == 0: return False
        return True
    
    numeros_primos = [n for n in todos_os_numeros_sorteados if is_prime(n)]
    hipotese_primos = gerar_hipotese_a_partir_da_analise('Primos', numeros_primos, sorteios['Números Sorteados'].tolist())
    todas_as_hipoteses['Hipótese_Primos'] = hipotese_primos

    logging.info(f"Hipóteses individuais geradas: {list(todas_as_hipoteses.keys())}")
    return todas_as_hipoteses


def gerar_hipotese_hibrida(sorteios: pd.DataFrame) -> Dict[str, Any]:
    """
    Cria uma Hipótese combinando os números mais frequentes de diferentes tipos de análise.
    
    Args:
        sorteios (pd.DataFrame): DataFrame com os sorteios.
        
    Returns:
        Dict[str, Any]: A Hipótese hibrida e sua explicação.
    """
    logging.info("Iniciando a geração da Hipótese híbrida...")
    todas_as_hipoteses_individuais = gerar_hipoteses_individuais(sorteios)
    todos_os_numeros_analisados = [num for hip in todas_as_hipoteses_individuais.values() for num in hip['Hipótese']]
    
    frequencia = Counter(todos_os_numeros_analisados)
    
    # Pega os números mais frequentes, priorizando os que aparecem em mais análises.
    hipotese_hibrida = [item[0] for item in frequencia.most_common(NUMEROS_A_SUGERIR)]
    
    # Completa se necessário
    if len(hipotese_hibrida) < NUMEROS_A_SUGERIR:
        outros_numeros = [n for n in todos_os_numeros_analisados if n not in hipotese_hibrida]
        hipotese_hibrida.extend(random.sample(outros_numeros, NUMEROS_A_SUGERIR - len(hipotese_hibrida)))
    
    explicacao = (
        f"A Hipótese híbrida é uma combinação dos números mais frequentes "
        f"das análises individuais (Pares, Centrais, Primos)."
    )

    logging.info(f"Hipótese híbrida gerada: {sorted(hipotese_hibrida)}")
    # Retorna o dicionário com a mesma estrutura das Hipóteses individuais
    return {
        "Hipótese": sorted(hipotese_hibrida),
        "Análise": explicacao
    }



def gerar_hipotese_consenso(todas_as_hipoteses: Dict[str, Any], historico_jogos: pd.DataFrame) -> Dict[str, Any]:
    # espera: {'analise_x': {'hipotese': [...], 'analise_completa': {...}}, ...}
    frequencia_total = Counter([num for h in todas_as_hipoteses.values() for num in h['hipotese']])

    pesos_por_numero = defaultdict(lambda: 1.0)
    if not historico_jogos.empty:
        hoje = datetime.now()
        for _, row in historico_jogos.iterrows():
            numeros_sorteados = row.get('Números Sorteados', []) or []
            data_jogo = row.get('Data Sorteio', None)
            fator_tempo = 1.0
            if isinstance(data_jogo, (str, datetime)):
                try:
                    if isinstance(data_jogo, str):
                        data_jogo = datetime.strptime(data_jogo, "%Y-%m-%d")
                    dias = (hoje - data_jogo).days
                    fator_tempo = DECAY_TEMPO ** (dias / 7)  # por semana
                except:
                    pass
            for num in numeros_sorteados:
                pesos_por_numero[num] += PESO_ACERTO * fator_tempo
            for num in range(NUMEROS_JOGO_MIN, NUMEROS_JOGO_MAX + 1):
                if num not in numeros_sorteados:
                    pesos_por_numero[num] += PESO_ERRO * fator_tempo

    pontuacao = {n: frequencia_total.get(n, 0) * pesos_por_numero[n]
                 for n in range(NUMEROS_JOGO_MIN, NUMEROS_JOGO_MAX + 1)}
    numeros_consenso = sorted(pontuacao, key=pontuacao.get, reverse=True)
    hipotese_final = sorted(numeros_consenso[:NUMEROS_A_SUGERIR])

    if len(hipotese_final) < NUMEROS_A_SUGERIR:
        restantes = [n for n in range(NUMEROS_JOGO_MIN, NUMEROS_JOGO_MAX + 1) if n not in hipotese_final]
        hipotese_final += random.sample(restantes, NUMEROS_A_SUGERIR - len(hipotese_final))
        hipotese_final.sort()

    explicacao = (
        f"Consenso a partir de {len(todas_as_hipoteses)} análises. "
        f"Pontuação combina frequência nas hipóteses, peso por acertos/erros históricos e decaimento temporal "
        f"(PESO_ACERTO={PESO_ACERTO}, PESO_ERRO={PESO_ERRO}, DECAY_TEMPO={DECAY_TEMPO})."
    )
    return {"hipotese": hipotese_final, "analise_completa": {"explicacao": explicacao}}












# ---------------------------------------------------------------
# Análises (estatística/estrutural)
# ---------------------------------------------------------------
def analise_frequencia_df(df: pd.DataFrame) -> pd.DataFrame:
    """Frequência global de dezenas."""
    cnt = Counter()
    for zs in df["Dezenas"]:
        cnt.update(zs if isinstance(zs, (list, tuple)) else [])
    rows = [{"Dezena": k, "Frequencia": v} for k, v in cnt.most_common()]
    return pd.DataFrame(rows)


def analise_combinacoes_df(df: pd.DataFrame, k=2, top=50) -> pd.DataFrame:
    """Top combinações de tamanho k por frequência."""
    cnt = Counter()
    for zs in df["Dezenas"]:
        s = sorted(zs) if isinstance(zs, (list, tuple)) else []
        for comb in combinations(s, k):
            cnt[comb] += 1
    rows = [{"Combo": "-".join(map(str, c)), "Frequencia": v} for c, v in cnt.most_common(top)]
    return pd.DataFrame(rows)


def analise_paridade_primos_df(df: pd.DataFrame) -> pd.DataFrame:
    """Percentual de pares/ímpares e primos."""
    tot = 0
    pares = impares = primos = 0
    for zs in df["Dezenas"]:
        for z in (zs if isinstance(zs, (list, tuple)) else []):
            tot += 1
            if z % 2 == 0: pares += 1
            else: impares += 1
            if z in PRIMES_1_60: primos += 1
    if tot == 0:
        return pd.DataFrame([{"Pares(%)": 0, "Impares(%)": 0, "Primos(%)": 0}])
    return pd.DataFrame([{
        "Pares(%)": round(100*pares/tot, 2),
        "Impares(%)": round(100*impares/tot, 2),
        "Primos(%)": round(100*primos/tot, 2)
    }])


def analise_somas_variancia_df(df: pd.DataFrame) -> pd.DataFrame:
    """Soma, média, mediana, desvio por sorteio, + estatísticas globais."""
    sums = []
    lens = []
    for zs in df["Dezenas"]:
        zs = list(zs) if isinstance(zs, (list, tuple)) else []
        if zs:
            sums.append(sum(zs))
            lens.append(len(zs))
    if not sums:
        return pd.DataFrame([{}])
    return pd.DataFrame([{
        "Soma Média": np.mean(sums),
        "Soma Mediana": np.median(sums),
        "Soma Desvio": np.std(sums),
        "Tam Médio Conj.": np.mean(lens)
    }])


def analise_simetria_6x10_df(df: pd.DataFrame) -> pd.DataFrame:
    """
    Checa simetria (reflexão) em grade 6x10: se para cada n, (61-n) também aparece.
    Retorna % de sorteios simétricos.
    """
    total = 0
    simetricos = 0
    for zs in df["Dezenas"]:
        zs = set(zs) if isinstance(zs, (list, tuple)) else set()
        if not zs:
            continue
        total += 1
        if all((61 - z) in zs for z in zs):
            simetricos += 1
    pct = round(100 * simetricos / total, 2) if total else 0.0
    return pd.DataFrame([{"Sorteios Simétricos(%)": pct, "Total Avaliado": total}])


def analise_gaps_df(df_hist: pd.DataFrame) -> pd.DataFrame:
    """
    Gaps/atrasos baseado APENAS em Numeros_Sorteados (Histórico).
    Calcula o tempo de ausência atual de cada dezena.
    """
    # filtra apenas tipo historico
    df = df_hist[df_hist["Tipo"] == "Numeros_Sorteados"].copy()
    df = df.sort_values(["Data", "Concurso"])
    last_seen = {i: None for i in range(1, 61)}
    gap = {i: 0 for i in range(1, 61)}
    t = 0
    for _, row in df.iterrows():
        t += 1
        zs = set(row["Dezenas"]) if isinstance(row["Dezenas"], (list, tuple)) else set()
        for d in range(1, 61):
            gap[d] += 1
        for d in zs:
            gap[d] = 0
            last_seen[d] = t
    rows = [{"Dezena": d, "GapAtual": gap[d], "UltimaOcorrIndice": last_seen[d]} for d in range(1, 61)]
    return pd.DataFrame(rows).sort_values(["GapAtual", "Dezena"], ascending=[False, True])


def analise_decenios_df(df: pd.DataFrame) -> pd.DataFrame:
    """Distribuição por decênio (1-10, 11-20, ..., 51-60)."""
    bins = [(1,10),(11,20),(21,30),(31,40),(41,50),(51,60)]
    counts = Counter()
    total_nums = 0
    for zs in df["Dezenas"]:
        for z in (zs if isinstance(zs, (list, tuple)) else []):
            total_nums += 1
            for a,b in bins:
                if a <= z <= b:
                    counts[f"{a}-{b}"] += 1
                    break
    rows = []
    for label in [f"{a}-{b}" for (a,b) in bins]:
        v = counts[label]
        pct = round(100*v/total_nums, 2) if total_nums else 0
        rows.append({"Decenio": label, "Freq": v, "Perc(%)": pct})
    return pd.DataFrame(rows)


def analise_coocorrencia_df(df: pd.DataFrame, top=50) -> pd.DataFrame:
    """Top pares com maior coocorrência (aparece junto no mesmo sorteio)."""
    pair = Counter()
    for zs in df["Dezenas"]:
        s = sorted(set(zs)) if isinstance(zs, (list, tuple)) else []
        for a,b in combinations(s, 2):
            pair[(a,b)] += 1
    rows = [{"Par": f"{a}-{b}", "Freq": v} for (a,b), v in pair.most_common(top)]
    return pd.DataFrame(rows)


def analise_diagonais_borda_df(df: pd.DataFrame) -> pd.DataFrame:
    """
    Conta incidências em diagonais principal/ secundária + moldura da grade 6x10.
    Retorna totais e médias por sorteio.
    """
    diag_pri = diag_sec = moldura = tot_sorteios = 0
    for zs in df["Dezenas"]:
        zs = list(zs) if isinstance(zs, (list, tuple)) else []
        if not zs: 
            continue
        tot_sorteios += 1
        for n in zs:
            col = (n-1) % 10
            row = (n-1) // 10
            if col == row: diag_pri += 1
            if col + row == 9: diag_sec += 1
            if col in {0,9} or row in {0,5}: moldura += 1
    if tot_sorteios == 0:
        return pd.DataFrame([{}])
    return pd.DataFrame([{
        "DiagPrincipal_Total": diag_pri,
        "DiagSecundaria_Total": diag_sec,
        "Moldura_Total": moldura,
        "DiagPrincipal_Media": round(diag_pri/tot_sorteios, 3),
        "DiagSecundaria_Media": round(diag_sec/tot_sorteios, 3),
        "Moldura_Media": round(moldura/tot_sorteios, 3),
        "Sorteios_Contados": tot_sorteios
    }])


def analise_repeticao_anterior_df(df_hist: pd.DataFrame) -> pd.DataFrame:
    """
    Em sequência temporal do histórico oficial, mede quantos números repetem
    do sorteio anterior. Retorna média e top casos.
    """
    df = df_hist[df_hist["Tipo"] == "Numeros_Sorteados"].copy()
    df = df.sort_values(["Data", "Concurso"]).reset_index(drop=True)
    rep_counts = []
    for i in range(1, len(df)):
        a = set(df.loc[i-1, "Dezenas"])
        b = set(df.loc[i, "Dezenas"])
        rep_counts.append(len(a & b))
    if not rep_counts:
        return pd.DataFrame([{}])
    return pd.DataFrame([{
        "Media_Repeticoes": float(np.mean(rep_counts)),
        "Max_Repeticoes": int(np.max(rep_counts)),
        "Min_Repeticoes": int(np.min(rep_counts)),
        "Amostras": len(rep_counts)
    }])

def _parse_dt_silencioso(s: object):
    """
    Faz parse robusto sem o warning de dayfirst.
    - Se detectar formato ISO (yyyy-mm-dd ou yyyy-mm-dd HH:MM:SS), usa dayfirst=False.
    - Caso contrário, tenta BR (dayfirst=True).
    Retorna pandas.Timestamp ou NaT.
    """
    if s is None:
        return pd.NaT
    txt = str(s).strip()
    if not txt or txt.lower() in {"nan", "nat", "none"}:
        return pd.NaT
    try:
        if re.search(r"\d{4}-\d{2}-\d{2}", txt):
            return pd.to_datetime(txt, dayfirst=False, errors="coerce")
        return pd.to_datetime(txt, dayfirst=True, errors="coerce")
    except Exception:
        return pd.NaT

def _on_select_sorteio(self, event=None):
    try:
        sel = self.lista_sorteios.curselection()
        if not sel:
            return
        concurso_txt = self.lista_sorteios.get(sel[0]).strip()
        # concurso pode estar como "Concurso 2756" -> extraia número
        m = re.search(r"(\d+)", concurso_txt)
        if not m:
            return
        concurso = int(m.group(1))

        self.lista_linhas.delete(0, tk.END)

        if self.dfU is None or self.dfU.empty:
            self._log("Dataset unificado vazio.")
            return

        dfc = self.dfU[self.dfU["Concurso"] == concurso].copy()
        if dfc.empty:
            self._log(f"Nenhum registro no unificado para concurso {concurso}.")
            return

        # ordem desejada na UI:
        ordem = [
            ("Meus_Numeros",      "[Meus Numeros]"),
            ("Meu_Chute",         "[Meu Chute]"),
            ("Chute_AI",          "[Chute AI]"),
            ("Numeros_Sorteados", "[Sorteio Ofic.]"),
            ("Consenso_Final",    "[Consenso]"),
        ]

        for tipo, rotulo in ordem:
            bloco = dfc[dfc["Tipo"] == tipo]
            if bloco.empty:
                continue
            # agrupe por 'Entrada' (quando existir) para mostrar variações
            if "Entrada" in bloco.columns:
                grupos = bloco.groupby("Entrada", dropna=False)
            else:
                grupos = [(None, bloco)]

            for entrada, g in grupos:
                # pegue a primeira linha representativa
                row = g.iloc[0]
                dezenas = row.get("Dezenas", [])
                dez_txt = " ".join(f"{d:02d}" for d in (dezenas if isinstance(dezenas, (list, tuple)) else []))
                prefixo = rotulo if entrada in (None, "", float("nan")) else f"{rotulo} ({entrada})"
                self.lista_linhas.insert(tk.END, f"{prefixo}  ->  {dez_txt}")

        self._log(f"Linhas preenchidas para o concurso {concurso}.")
    except Exception as e:
        self._log(f"ERRO em _on_select_sorteio: {e}")


def _run_all_analises(self):
    """
    Executa todas as análises listadas no analise_padroes_excel.py.
    Retorna dict {titulo: DataFrame}.
    """
    if self.dfU is None or self.dfU.empty:
        raise RuntimeError("dfU vazio; clique primeiro em 'Analisar/Carregar'.")

    # histórico oficial para análises que precisam do sorteio real
    df_hist = self.dfU[self.dfU["Tipo"] == "Numeros_Sorteados"].copy()
    df_hist = df_hist.sort_values(["Data", "Concurso"])

    results = {}
    # Clássicas
    results["Frequencia (Histórico)"]        = analise_frequencia_df(df_hist)
    results["Top Pares (Histórico)"]         = analise_combinacoes_df(df_hist, k=2, top=50)
    results["Coocorrência (Histórico)"]      = analise_coocorrencia_df(df_hist, top=50)
    results["Gaps/Atrasos (Histórico)"]      = analise_gaps_df(df_hist)

    # Novas (matemáticas)
    results["Paridade & Primos (Histórico)"] = analise_paridade_primos_df(df_hist)
    results["Somas/Variância (Histórico)"]   = analise_somas_variancia_df(df_hist)
    results["Simetria 6x10 (Histórico)"]     = analise_simetria_6x10_df(df_hist)
    results["Decênios (Histórico)"]          = analise_decenios_df(df_hist)

    # Geometria/estruturais
    results["Diagonais/Borda 6x10 (Hist.)"]  = analise_diagonais_borda_df(df_hist)
    results["Repetição do Anterior (Hist.)"] = analise_repeticao_anterior_df(df_hist)

    return results



def _salvar_relatorio_excel(resultados, path=DATA_PATH):
    if not resultados:
        logging.warning("⚠ Nenhum resultado para salvar no Excel.")
        return
    try:
        with pd.ExcelWriter(path, engine="openpyxl", mode="a", if_sheet_exists="replace") as writer:
            for nome, df_resultados in resultados:
                if df_resultados is None or df_resultados.empty:
                    logging.warning(f"⚠ Resultado vazio para {nome}, ignorando...")
                    continue
                sheet_name = "Resultados_Consenso_Final"
                startrow = writer.sheets[sheet_name].max_row if sheet_name in writer.sheets else 0
                df_resultados.to_excel(writer, sheet_name=sheet_name, startrow=startrow + 2, index=False)
                logging.info(f"✅ Resultado '{nome}' salvo no Excel.")
    except Exception as e:
        logging.error(f"❌ Erro ao salvar o arquivo Excel: {e}")




def _gerar_relatorio(self):
    try:
        if self.dfU is None or self.dfU.empty:
            # garante dataset pronto
            self.ensure_consolidated_dataset()
            if self.dfU is None or self.dfU.empty:
                self._log("Sem dados para relatório.")
                return

        resultados = self._run_all_analises()
        self._salvar_relatorio_excel(resultados)

        # (opcional) salvar CSVs em dados_processados/relatorios/
        outdir = os.path.join(DATA_DIR, "relatorios")
        os.makedirs(outdir, exist_ok=True)
        for titulo, df in resultados.items():
            slug = re.sub(r"[^a-zA-Z0-9]+", "_", titulo).strip("_").lower()
            df.to_csv(os.path.join(outdir, f"{slug}.csv"), index=False)

        self._log(f"Relatório completo gerado ({len(resultados)} blocos).")
        messagebox.showinfo("OK", "Relatório gerado e gravado no Excel.")
    except Exception as e:
        self._log(f"ERRO em _gerar_relatorio: {e}")
        messagebox.showerror("Erro", str(e))



# def main():
#     """
#     Função principal para executar as análises e salvar os resultados.
#     Consolida as análises, gera Hipóteses por data alvo e um consenso geral.
#     """

#     logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
#     print("🔄 Iniciando a análise completa dos padrões...")

#     if not ARQUIVO_EXCEL.exists():
#         logging.error(f"❌ Erro: O arquivo '{ARQUIVO_EXCEL}' não foi encontrado. Verifique o caminho.")
#         return

#     # ----------------------------------------------------------------------
#     # Normalizador de datas
#     # ----------------------------------------------------------------------
#     def _parse_dt(val):
#         if pd.isna(val):
#             return None
#         if isinstance(val, (datetime, pd.Timestamp)):
#             return val.strftime("%d/%m/%Y")
#         if isinstance(val, str):
#             for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d %H:%M:%S"):
#                 try:
#                     return datetime.strptime(val.split()[0], fmt).strftime("%d/%m/%Y")
#                 except Exception:
#                     continue
#         return str(val)

#     # ----------------------------------------------------------------------
#     # Leitura dos dados
#     # ----------------------------------------------------------------------
#     try:
#         logging.info("Lendo a aba 'MinhasVisoes'...")
#         df_visoes = pd.read_excel(ARQUIVO_EXCEL, sheet_name='MinhasVisoes')
#         # Normalizar datas
#         if "Data" in df_visoes.columns:
#             df_visoes["Data"] = df_visoes["Data"].apply(_parse_dt)
#         logging.info("✅ Dados de visões lidos com sucesso.")

#         logging.info("Lendo a aba 'HistoricoJogos'...")
#         df_sorteios_historico = pd.read_excel(ARQUIVO_EXCEL, sheet_name="HistoricoJogos")

#         # Normalizar coluna de dezenas (pode variar o cabeçalho)
#         col_hist = None
#         for c in df_sorteios_historico.columns:
#             if c and isinstance(c, str) and c.strip().lower() in ("numeros", "números sorteados", "numeros sorteados"):
#                 col_hist = c
#                 break
#         if not col_hist:
#             raise KeyError("Não encontrei a coluna de números sorteados no Histórico.")

#         df_sorteios_historico[col_hist] = df_sorteios_historico[col_hist].apply(parse_numeros_string)

#         # Normalizar datas
#         if "Data Sorteio" in df_sorteios_historico.columns:
#             df_sorteios_historico["Data Sorteio"] = df_sorteios_historico["Data Sorteio"].apply(_parse_dt)

#         logging.info("✅ Dados do histórico de jogos lidos com sucesso.")

#     except Exception as e:
#         logging.error(f"❌ Ocorreu um erro ao ler o arquivo: {e}")
#         return

#     if df_visoes.empty:
#         print("❗ A aba 'MinhasVisoes' está vazia. Nenhuma análise será executada.")
#         return

#     # ----------------------------------------------------------------------
#     # Lista de análises
#     # ----------------------------------------------------------------------
#     funcoes_de_analise_com_nome = [
#         "analise_frequencia",
#         ("analise_frequencia_peso_temporal", lambda s: analise_frequencia(s, usar_peso_temporal=True)),
#         "analise_co_ocorrencia",
#         "analise_consecutivos",
#         "analise_balanceamento_decenio",
#         "analise_paridade_primalidade",
#         "analise_gap",
#         "analise_posicao_especifica",
#         "analise_grafos_co_ocorrencia",
#         "analise_geometrica_cruzamento",
#         "analise_soma_ponderada",
#         "analise_padrao_simetria",
#         "analise_variacao",
#         "analise_padrao_snake",
#         "analise_retorno_rapido",
#         "analise_cluster_espacial",
#         "analise_modular_resto",
#         "analise_movimento",
#         "analise_harmonicos_relacoes",
#         "analise_temperatura_numeros",
#         "analise_zonas_exclusao",
#         "analise_markov_transitions",
#         "analise_padrao_diferencas",
#     ]

#     # Construção robusta da lista de funções
#     funcoes_de_analise = []
#     for item in funcoes_de_analise_com_nome:
#         if isinstance(item, tuple):
#             nome, func = item
#         else:
#             nome, func = item, globals().get(item)
#         if callable(func):
#             funcoes_de_analise.append((nome, func))
#         else:
#             print(f"⚠ Função '{nome}' não encontrada. Ignorando.")

#     # ----------------------------------------------------------------------
#     # Execução por data alvo
#     # ----------------------------------------------------------------------
#     resultados_para_excel = []

#     for data_alvo, grupo in df_visoes.groupby("Data Alvo"):
#         print(f"\n--- Processando para Data Alvo: {data_alvo} ---")

#         sorteios_data = (
#             grupo["Meus Numeros"].dropna().apply(parse_numeros_string).tolist()
#         )
#         sorteios_data = [s for s in sorteios_data if s]

#         if not sorteios_data:
#             print(f"❗ Nenhum sorteio válido encontrado para a data {data_alvo}. Pulando...")
#             continue

#         print(f"  > Sorteios válidos encontrados: {len(sorteios_data)}")

#         linha_resultado = {"Data Alvo": data_alvo}
#         todas_as_hipoteses = {}

#         # Executar cada análise
#         for nome_analise, func in funcoes_de_analise:
#             try:
#                 print(f"  > Executando a análise: {nome_analise}")
#                 resultado_analise = func(sorteios_data)

#                 if not isinstance(resultado_analise, dict) or "hipotese" not in resultado_analise:
#                     raise ValueError("Resultado da análise não está no formato esperado.")

#                 hipotese = resultado_analise.get("hipotese", [])
#                 analise_completa = resultado_analise.get("analise_completa", {})

#                 if hipotese:
#                     todas_as_hipoteses[nome_analise] = resultado_analise

#                 linha_resultado[f"Hipótese_{nome_analise}"] = ", ".join(map(str, hipotese))
#                 linha_resultado[f"Analise_{nome_analise}"] = json.dumps(analise_completa, default=str, ensure_ascii=False)
#             except Exception as e:
#                 print(f"❌ Erro na análise '{nome_analise}': {e}")
#                 linha_resultado[f"Hipótese_{nome_analise}"] = f"Erro: {e}"
#                 linha_resultado[f"Analise_{nome_analise}"] = f"Erro: {e}"

#         # Hipótese por consenso
#         print(f"\n--- Gerando Hipótese por Consenso para a Data {data_alvo} ---")
#         if todas_as_hipoteses:
#             consenso = gerar_hipotese_consenso(todas_as_hipoteses, df_sorteios_historico)
#             hipotese_final = consenso.get("hipotese", [])
#             analise_consenso = consenso.get("analise_completa", {})
#             linha_resultado["Hipótese_Consenso_Final"] = ", ".join(map(str, hipotese_final))
#             linha_resultado["Analise_Consenso_Final"] = json.dumps(analise_consenso, default=str, ensure_ascii=False)
#         else:
#             linha_resultado["Hipótese_Consenso_Final"] = "N/A"
#             linha_resultado["Analise_Consenso_Final"] = "Nenhuma Hipótese gerada."

#         resultados_para_excel.append(linha_resultado)

#     # ----------------------------------------------------------------------
#     # Exportar resultados para Excel
#     # ----------------------------------------------------------------------
#     if not resultados_para_excel:
#         print("❗ Nenhum resultado de análise foi gerado.")
#         return

#     df_resultados = pd.DataFrame(resultados_para_excel)

#     try:
#         with _GLOBAL_EXCEL_MUTEX:
#             fd = _acquire_excel_lock(timeout=60)
#             try:
#                 _wait_file_stable(ARQUIVO_EXCEL, checks=3, interval=0.5, timeout=30)
#                 with pd.ExcelWriter(ARQUIVO_EXCEL, engine="openpyxl", mode="a", if_sheet_exists="replace") as writer:
#                     sheet_name = "Resultados_Consenso_Final"
#                     df_resultados.to_excel(writer, sheet_name=sheet_name, index=False)

#                     # >>> Formatação no mesmo with
#                     workbook = writer.book
#                     worksheet = workbook[sheet_name]

#                     # Cabeçalho
#                     for cell in worksheet["1:1"]:
#                         cell.font = Font(bold=True)
#                         cell.alignment = Alignment(wrap_text=True, horizontal="center", vertical="center")

#                     # Largura de colunas
#                     for col_idx, column in enumerate(df_resultados.columns, start=1):
#                         col_letter = get_column_letter(col_idx)
#                         if "Hipótese_" in column or "Analise_" in column:
#                             worksheet.column_dimensions[col_letter].width = 150
#                         else:
#                             worksheet.column_dimensions[col_letter].width = 30

#                     # Altura das linhas
#                     for row in worksheet.iter_rows(min_row=2, max_row=worksheet.max_row):
#                         for cell in row:
#                             header_val = worksheet.cell(row=1, column=cell.column).value
#                             if header_val and ("Hipótese_" in str(header_val) or "Analise_" in str(header_val)):
#                                 cell.alignment = Alignment(wrap_text=True, vertical="top")
#                         worksheet.row_dimensions[row[0].row].height = 125
#             finally:
#                 _release_excel_lock(fd)

#         print(f"✅ Resultados salvos com sucesso na aba '{sheet_name}'!")
#     except Exception as e:
#         print(f"❌ Erro ao salvar o arquivo Excel: {e}")


# # ------------------------------------------------------------------------------
# if __name__ == "__main__":
#     main()

def main():
    """
    Função principal para executar as análises e salvar os resultados.
    Consolida as análises, gera Hipóteses por data alvo e um consenso geral.
    """

    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--modo", type=str, default="1", help="0 = chute atual, 1 = todos")
    parser.add_argument("--data_alvo", type=str, help="Data alvo no formato dd/mm/YYYY")
    parser.add_argument("--chute", type=str, help="Números do chute separados por vírgula")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

    if args.modo == "0":
        print("🔍 Iniciando a análise apenas para o chute atual...")
    else:
        print("🔄 Iniciando a análise completa dos padrões...")

    if not ARQUIVO_EXCEL.exists():
        logging.error(f"❌ Erro: O arquivo '{ARQUIVO_EXCEL}' não foi encontrado. Verifique o caminho.")
        return

    # ----------------------------------------------------------------------
    # Normalizador de datas
    # ----------------------------------------------------------------------
    def _parse_dt(val):
        if pd.isna(val):
            return None
        if isinstance(val, (datetime, pd.Timestamp)):
            return val.strftime("%d/%m/%Y")
        if isinstance(val, str):
            for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d %H:%M:%S"):
                try:
                    return datetime.strptime(val.split()[0], fmt).strftime("%d/%m/%Y")
                except Exception:
                    continue
        return str(val)

    # ----------------------------------------------------------------------
    # Leitura dos dados
    # ----------------------------------------------------------------------
    try:
        logging.info("Lendo a aba 'MinhasVisoes'...")
        df_visoes = pd.read_excel(ARQUIVO_EXCEL, sheet_name='MinhasVisoes')
        # Normalizar datas
        if "Data" in df_visoes.columns:
            df_visoes["Data"] = df_visoes["Data"].apply(_parse_dt)
        logging.info("✅ Dados de visões lidos com sucesso.")

        logging.info("Lendo a aba 'HistoricoJogos'...")
        df_sorteios_historico = pd.read_excel(ARQUIVO_EXCEL, sheet_name="HistoricoJogos")

        # Normalizar coluna de dezenas (pode variar o cabeçalho)
        col_hist = None
        for c in df_sorteios_historico.columns:
            if c and isinstance(c, str) and c.strip().lower() in ("numeros", "números sorteados", "numeros sorteados"):
                col_hist = c
                break
        if not col_hist:
            raise KeyError("Não encontrei a coluna de números sorteados no Histórico.")

        df_sorteios_historico[col_hist] = df_sorteios_historico[col_hist].apply(parse_numeros_string)

        # Normalizar datas
        if "Data Sorteio" in df_sorteios_historico.columns:
            df_sorteios_historico["Data Sorteio"] = df_sorteios_historico["Data Sorteio"].apply(_parse_dt)

        logging.info("✅ Dados do histórico de jogos lidos com sucesso.")

    except Exception as e:
        logging.error(f"❌ Ocorreu um erro ao ler o arquivo: {e}")
        return

    if df_visoes.empty:
        print("❗ A aba 'MinhasVisoes' está vazia. Nenhuma análise será executada.")
        return

    # ----------------------------------------------------------------------
    # Lista de análises
    # ----------------------------------------------------------------------
    funcoes_de_analise_com_nome = [
        "analise_frequencia",
        ("analise_frequencia_peso_temporal", lambda s: analise_frequencia(s, usar_peso_temporal=True)),
        "analise_co_ocorrencia",
        "analise_consecutivos",
        "analise_balanceamento_decenio",
        "analise_paridade_primalidade",
        "analise_gap",
        "analise_posicao_especifica",
        "analise_grafos_co_ocorrencia",
        "analise_geometrica_cruzamento",
        "analise_soma_ponderada",
        "analise_padrao_simetria",
        "analise_variacao",
        "analise_padrao_snake",
        "analise_retorno_rapido",
        "analise_cluster_espacial",
        "analise_modular_resto",
        "analise_movimento",
        "analise_harmonicos_relacoes",
        "analise_temperatura_numeros",
        "analise_zonas_exclusao",
        "analise_markov_transitions",
        "analise_padrao_diferencas",
    ]

    # Construção robusta da lista de funções
    funcoes_de_analise = []
    for item in funcoes_de_analise_com_nome:
        if isinstance(item, tuple):
            nome, func = item
        else:
            nome, func = item, globals().get(item)
        if callable(func):
            funcoes_de_analise.append((nome, func))
        else:
            print(f"⚠ Função '{nome}' não encontrada. Ignorando.")

    # ----------------------------------------------------------------------
    # Execução por data alvo
    # ----------------------------------------------------------------------
    resultados_para_excel = []

    # Se for modo=0, filtrar apenas a data alvo
    if args.modo == "0":
        if not args.data_alvo:
            print("⚠️ É necessário fornecer --data_alvo em modo=0")
            return
        df_visoes = df_visoes[df_visoes["Data Alvo"] == args.data_alvo]
        if df_visoes.empty:
            print(f"❗ Nenhuma visão encontrada para a Data Alvo {args.data_alvo}.")
            return
        print(f"🔍 Rodando análise apenas para Data Alvo: {args.data_alvo}")
    else:
        print("🔄 Rodando análise completa (todas as datas)...")

    for data_alvo, grupo in df_visoes.groupby("Data Alvo"):
        print(f"\n--- Processando para Data Alvo: {data_alvo} ---")

        sorteios_data = (
            grupo["Meus Numeros"].dropna().apply(parse_numeros_string).tolist()
        )
        sorteios_data = [s for s in sorteios_data if s]

        if not sorteios_data:
            print(f"❗ Nenhum sorteio válido encontrado para a data {data_alvo}. Pulando...")
            continue

        print(f"  > Sorteios válidos encontrados: {len(sorteios_data)}")

        linha_resultado = {"Data Alvo": data_alvo}
        todas_as_hipoteses = {}

        # Executar cada análise
        for nome_analise, func in funcoes_de_analise:
            try:
                print(f"  > Executando a análise: {nome_analise}")
                resultado_analise = func(sorteios_data)

                if not isinstance(resultado_analise, dict) or "hipotese" not in resultado_analise:
                    raise ValueError("Resultado da análise não está no formato esperado.")

                hipotese = resultado_analise.get("hipotese", [])
                analise_completa = resultado_analise.get("analise_completa", {})

                if hipotese:
                    todas_as_hipoteses[nome_analise] = resultado_analise

                linha_resultado[f"Hipótese_{nome_analise}"] = ", ".join(map(str, hipotese))
                linha_resultado[f"Analise_{nome_analise}"] = json.dumps(analise_completa, default=str, ensure_ascii=False)
            except Exception as e:
                print(f"❌ Erro na análise '{nome_analise}': {e}")
                linha_resultado[f"Hipótese_{nome_analise}"] = f"Erro: {e}"
                linha_resultado[f"Analise_{nome_analise}"] = f"Erro: {e}"

        # Hipótese por consenso
        print(f"\n--- Gerando Hipótese por Consenso para a Data {data_alvo} ---")
        if todas_as_hipoteses:
            consenso = gerar_hipotese_consenso(todas_as_hipoteses, df_sorteios_historico)
            hipotese_final = consenso.get("hipotese", [])
            analise_consenso = consenso.get("analise_completa", {})
            linha_resultado["Hipótese_Consenso_Final"] = ", ".join(map(str, hipotese_final))
            linha_resultado["Analise_Consenso_Final"] = json.dumps(analise_consenso, default=str, ensure_ascii=False)
        else:
            linha_resultado["Hipótese_Consenso_Final"] = "N/A"
            linha_resultado["Analise_Consenso_Final"] = "Nenhuma Hipótese gerada."

        resultados_para_excel.append(linha_resultado)

    # ----------------------------------------------------------------------
    # Exportar resultados para Excel
    # ----------------------------------------------------------------------
    if not resultados_para_excel:
        print("❗ Nenhum resultado de análise foi gerado.")
        return

    df_resultados = pd.DataFrame(resultados_para_excel)

    try:
        with _GLOBAL_EXCEL_MUTEX:
            fd = _acquire_excel_lock(timeout=60)
            try:
                _wait_file_stable(ARQUIVO_EXCEL, checks=3, interval=0.5, timeout=30)
                with pd.ExcelWriter(ARQUIVO_EXCEL, engine="openpyxl", mode="a", if_sheet_exists="replace") as writer:
                    sheet_name = "Resultados_Consenso_Final"
                    df_resultados.to_excel(writer, sheet_name=sheet_name, index=False)

                    # >>> Formatação no mesmo with
                    workbook = writer.book
                    worksheet = workbook[sheet_name]

                    # Cabeçalho
                    for cell in worksheet["1:1"]:
                        cell.font = Font(bold=True)
                        cell.alignment = Alignment(wrap_text=True, horizontal="center", vertical="center")

                    # Largura de colunas
                    for col_idx, column in enumerate(df_resultados.columns, start=1):
                        col_letter = get_column_letter(col_idx)
                        if "Hipótese_" in column or "Analise_" in column:
                            worksheet.column_dimensions[col_letter].width = 150
                        else:
                            worksheet.column_dimensions[col_letter].width = 30

                    # Altura das linhas
                    for row in worksheet.iter_rows(min_row=2, max_row=worksheet.max_row):
                        for cell in row:
                            header_val = worksheet.cell(row=1, column=cell.column).value
                            if header_val and ("Hipótese_" in str(header_val) or "Analise_" in str(header_val)):
                                cell.alignment = Alignment(wrap_text=True, vertical="top")
                        worksheet.row_dimensions[row[0].row].height = 125
            finally:
                _release_excel_lock(fd)

        print(f"✅ Resultados salvos com sucesso na aba '{sheet_name}'!")
    except Exception as e:
        print(f"❌ Erro ao salvar o arquivo Excel: {e}")


# ------------------------------------------------------------------------------
if __name__ == "__main__":
    main()
