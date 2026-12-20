import pandas as pd
import numpy as np
import pickle
import os
from collections import defaultdict
from datetime import datetime
import random
import pickle
import numpy as np
from datetime import datetime
from itertools import combinations
from typing import List, Dict, Tuple


MEMORIA_FILE = "ai_memoria_expandida.pkl"


# =========================
# 1️⃣ Classe de memória adaptativa
# =========================
class MemoriaAI:
    def __init__(self):
        self.pesos_numeros = {n: 1.0 for n in range(1, 61)}  # Pesos de 1 a 60
        self.historico = []  # Lista de dicionários: cada concurso
        self.periodos = defaultdict(list)  # Periodos identificados: {periodo: [concursos]}
        self.hipoteses_testadas = []  # Armazena hipóteses criadas

    def salvar(self):
        with open(MEMORIA_FILE, "wb") as f:
            pickle.dump(self, f)

    @staticmethod
    def carregar():
        if os.path.exists(MEMORIA_FILE):
            with open(MEMORIA_FILE, "rb") as f:
                return pickle.load(f)
        return MemoriaAI()


# =========================
# 2️⃣ Função: Análise histórica avançada
# =========================
def analisar_historico(df, memoria: MemoriaAI):
    """
    Extrai padrões, frequências, somas, pares/impares, quadrantes, médias e períodos
    """
    df = df.copy()
    numeros_cols = [f"n{i}" for i in range(1, 7)]
    freq = df[numeros_cols].stack().value_counts().to_dict()
    
    for n in range(1, 61):
        memoria.pesos_numeros[n] = memoria.pesos_numeros.get(n, 1.0) + freq.get(n, 0)

    # Calcular somas e pares/impares
    df["soma"] = df[numeros_cols].sum(axis=1)
    df["pares"] = df[numeros_cols].apply(lambda x: sum(1 for n in x if n % 2 == 0), axis=1)
    df["impares"] = 6 - df["pares"]
    
    # Quadrantes (1-15,16-30,31-45,46-60)
    def quadrante(n):
        if n <= 15: return 1
        if n <= 30: return 2
        if n <= 45: return 3
        return 4
    df["quadrantes"] = df[numeros_cols].apply(lambda x: [quadrante(n) for n in x], axis=1)
    
    memoria.historico = df.to_dict("records")
    return df


# =========================
# 3️⃣ Função: Geração de palpites adaptativos
# =========================
def gerar_palpites(memoria: MemoriaAI, num_palpites=1):
    """
    Gera palpites usando pesos adaptativos e hipóteses testadas
    """
    palpites = []
    numeros = list(range(1, 61))
    pesos = [memoria.pesos_numeros[n] for n in numeros]

    for _ in range(num_palpites):
        palpite = np.random.choice(numeros, 6, replace=False, p=np.array(pesos)/sum(pesos))
        palpites.append(sorted(list(palpite)))
    return palpites


# =========================
# 4️⃣ Função: Avaliação de palpites
# =========================
def avaliar_palpites(df, palpites):
    """
    Compara palpites com resultados reais e retorna lista de scores por palpite
    """
    resultados = df[[f"n{i}" for i in range(1, 7)]].values
    scores = []

    for palpite in palpites:
        max_acerto = max([len(set(palpite) & set(resultado)) for resultado in resultados])
        scores.append(max_acerto)
    return scores


# =========================
# 5️⃣ Função: Ajuste de pesos adaptativo
# =========================
def ajustar_modelo(memoria: MemoriaAI, palpites, scores):
    """
    Ajusta pesos dos números com base nos acertos
    """
    for palpite, score in zip(palpites, scores):
        for n in palpite:
            memoria.pesos_numeros[n] += score  # Incrementa peso proporcional ao acerto

    # Normalizar pesos para evitar saturação
    total = sum(memoria.pesos_numeros.values())
    for n in memoria.pesos_numeros:
        memoria.pesos_numeros[n] /= total
    memoria.salvar()


# =========================
# 6️⃣ Função: Identificação de períodos
# =========================
def identificar_periodos(memoria: MemoriaAI):
    """
    Agrupa concursos em períodos semelhantes para aprendizado contextual
    """
    # Simples: agrupamento por década (exemplo)
    for concurso in memoria.historico:
        ano = pd.to_datetime(concurso.get("data", "2000-01-01")).year
        periodo = (ano // 10) * 10  # década
        memoria.periodos[periodo].append(concurso)
    memoria.salvar()


# =========================
# 7️⃣ Função: Loop de aprendizado histórico completo
# =========================
def loop_aprendizado(df, memoria: MemoriaAI, iteracoes=5, num_palpites=10):
    """
    Loop de aprendizado completo:
    - Análise histórica
    - Geração de palpites
    - Avaliação
    - Ajuste de pesos
    - Identificação de períodos
    """
    analisar_historico(df, memoria)
    identificar_periodos(memoria)
    
    for i in range(iteracoes):
        palpites = gerar_palpites(memoria, num_palpites=num_palpites)
        scores = avaliar_palpites(df, palpites)
        ajustar_modelo(memoria, palpites, scores)
        print(f"Iteração {i+1}/{iteracoes} - Scores médios: {np.mean(scores):.2f}")
    
    print("Aprendizado histórico concluído.")
    return memoria


# =========================
# 8️⃣ Função: Geração de palpites futuros usando aprendizado
# =========================
def gerar_palpites_futuros(memoria: MemoriaAI, num_palpites=10):
    """
    Usa toda memória adaptativa e períodos identificados para gerar palpites futuros
    """
    palpites = gerar_palpites(memoria, num_palpites=num_palpites)
    # Poderia adicionar heurísticas avançadas usando períodos similares
    return palpites

# --- Funções de Memória Granular ---
def salvar_memoria(memoria: dict, arquivo="ai_memoria_expandida.pkl"):
    """Salva memória granular, incluindo hipóteses, padrões e pesos."""
    with open(arquivo, "wb") as f:
        pickle.dump(memoria, f)

def carregar_memoria(arquivo="ai_memoria_expandida.pkl") -> dict:
    """Carrega memória granular."""
    try:
        with open(arquivo, "rb") as f:
            return pickle.load(f)
    except FileNotFoundError:
        return {"pesos_numeros": np.ones(60), 
                "historico": [], 
                "periodos": {}, 
                "hipoteses": []}

# --- Funções de Inferência Adaptativa ---
def testar_hipotese(draws_df: List[List[int]], regra: str) -> Dict:
    """
    Testa hipótese sobre padrões históricos.
    Exemplo de regra: "soma_par = True" ou "multiplo_3 = True"
    Retorna score da hipótese.
    """
    acertos = 0
    total = len(draws_df)
    for concurso in draws_df:
        soma_par = sum(concurso) % 2 == 0
        mult3 = any(n % 3 == 0 for n in concurso)
        if regra == "soma_par" and soma_par:
            acertos += 1
        elif regra == "mult3" and mult3:
            acertos += 1
    return {"regra": regra, "score": acertos/total, "testado_em": datetime.now()}

def gerar_hipoteses_base() -> List[str]:
    """Gera hipóteses iniciais simples"""
    return ["soma_par", "mult3", "3_pares_3_impares"]

# --- Funções de Autoajuste e Metacognição ---
def verificar_estagnacao(memoria: dict, threshold=0.01) -> bool:
    """Verifica se pesos estão estagnados (mudanças mínimas recentes)"""
    if "pesos_anteriores" not in memoria:
        memoria["pesos_anteriores"] = memoria["pesos_numeros"].copy()
        return False
    dif = np.abs(memoria["pesos_numeros"] - memoria["pesos_anteriores"]).mean()
    memoria["pesos_anteriores"] = memoria["pesos_numeros"].copy()
    return dif < threshold

def reiniciar_pesos(memoria: dict):
    """Reinicia pesos caso IA esteja estagnada"""
    memoria["pesos_numeros"] = np.ones(60)

# --- Funções de Análise Multivariada ---
def analisar_multivariado(concurso: List[int]) -> Dict:
    """Retorna dicionário com soma, pares, ímpares e quadrantes"""
    soma = sum(concurso)
    pares = len([n for n in concurso if n % 2 == 0])
    impares = 6 - pares
    quadrantes = [sum(1 for n in concurso if n <= 15),
                  sum(1 for n in concurso if 16 <= n <= 30),
                  sum(1 for n in concurso if 31 <= n <= 45),
                  sum(1 for n in concurso if 46 <= n <= 60)]
    return {"soma": soma, "pares": pares, "impares": impares, "quadrantes": quadrantes}

# --- Funções de Reconhecimento de Padrões ---
def similaridade_periodos(periodo1: List[int], periodo2: List[int]) -> float:
    """Retorna similaridade entre dois concursos (Jaccard)"""
    set1, set2 = set(periodo1), set(periodo2)
    return len(set1 & set2) / len(set1 | set2)

def reaplicar_padrao(memoria: dict, periodo_atual: List[int]) -> List[int]:
    """Reaplica padrões antigos similares"""
    historico = memoria.get("historico", [])
    if not historico: return periodo_atual
    scores = [(c, similaridade_periodos(c, periodo_atual)) for c in historico]
    melhor = max(scores, key=lambda x: x[1])[0]
    return melhor

# --- Função de Palpite Avançado ---
def gerar_palpite_avancado(memoria: dict, n_palpites=1) -> List[List[int]]:
    """
    Gera palpites considerando pesos, hipóteses e padrões históricos
    """
    palpites = []
    for _ in range(n_palpites):
        # Baseado em pesos e reaplicando padrões
        pesos = memoria["pesos_numeros"]
        numeros = np.arange(1, 61)
        escolhidos = np.random.choice(numeros, size=6, replace=False, p=pesos/pesos.sum())
        # Aplicar ajuste de padrões similares
        escolhidos = reaplicar_padrao(memoria, escolhidos.tolist())
        palpites.append(escolhidos)
    return palpites

# --- Função de Memória de Hipóteses ---
def registrar_hipotese(memoria: dict, resultado: dict):
    """Registra hipóteses testadas com score"""
    if "hipoteses" not in memoria:
        memoria["hipoteses"] = []
    memoria["hipoteses"].append(resultado)


# =========================
# 🔹 1️⃣ Inferência Matemática Avançada
# =========================
def gerar_hipoteses_complexas():
    """
    Gera automaticamente combinações complexas de hipóteses
    Ex.: soma, pares/impares, sequência, quadrante
    Retorna lista de dicionários de hipóteses
    """
    hipoteses = []
    pares = [0, 1, 2, 3, 4, 5, 6]
    impares = [0, 1, 2, 3, 4, 5, 6]
    sequencias = [0, 1, 2, 3, 4, 5, 6]
    somas = [60, 80, 100, 120, 140, 160]
    quadrantes = [1, 2, 3, 4]

    for p in pares:
        for i in impares:
            for s in somas:
                for q in combinations(quadrantes, 2):
                    hipoteses.append({
                        "pares": p,
                        "impares": i,
                        "soma_proxima": s,
                        "quadrantes": q
                    })
    return hipoteses


def testar_hipoteses_complexas(df, hipoteses):
    """
    Testa hipóteses combinatórias complexas no histórico
    Retorna score de cada hipótese
    """
    resultados = []
    numeros_cols = [f"n{i}" for i in range(1,7)]

    for h in hipoteses:
        acertos = 0
        for _, row in df.iterrows():
            nums = row[numeros_cols].values
            soma_ok = abs(sum(nums) - h["soma_proxima"]) <= 5
            pares_ok = sum(n%2==0 for n in nums) == h["pares"]
            impares_ok = sum(n%2==1 for n in nums) == h["impares"]
            quadr_ok = all(any((n-1)//15+1==q for n in nums) for q in h["quadrantes"])
            if soma_ok and pares_ok and impares_ok and quadr_ok:
                acertos += 1
        resultados.append({"hipotese": h, "score": acertos/len(df), "testado_em": datetime.now()})
    return resultados

# =========================
# 🔹 2️⃣ Memória Granular Avançada
# =========================
def registrar_hipoteses_complexas(memoria: MemoriaAI, resultados):
    """
    Salva hipóteses complexas testadas e scores
    """
    memoria.hipoteses_testadas.extend(resultados)
    memoria.salvar()


def calcular_taxa_acerto(memoria: MemoriaAI):
    """
    Retorna dicionário com taxa de acerto por padrão ou por período
    """
    taxa_periodos = defaultdict(list)
    for h in memoria.hipoteses_testadas:
        periodo = h.get("hipotese", {}).get("quadrantes", "geral")
        taxa_periodos[periodo].append(h["score"])
    return {k: np.mean(v) for k,v in taxa_periodos.items()}


# =========================
# 🔹 3️⃣ Autoavaliação e Metaraciocínio
# =========================
def autoajustar_memoria(memoria: MemoriaAI, threshold_estagnacao=0.005, max_overfit=0.8):
    """
    Ajusta pesos e estratégias automaticamente:
    - Reinicia pesos se estagnados
    - Descarta hipóteses ineficazes
    """
    # Detectar estagnação
    if hasattr(memoria, "pesos_anteriores"):
        dif = np.abs(np.array(list(memoria.pesos_numeros.values())) -
                     np.array(list(memoria.pesos_anteriores.values()))).mean()
        if dif < threshold_estagnacao:
            print("Estagnação detectada: reiniciando pesos...")
            memoria.pesos_numeros = {n:1.0 for n in range(1,61)}
    memoria.pesos_anteriores = memoria.pesos_numeros.copy()

    # Descarta hipóteses ruins
    memoria.hipoteses_testadas = [h for h in memoria.hipoteses_testadas if h["score"] >= max_overfit]

    memoria.salvar()


# =========================
# 🔹 4️⃣ Análise Combinatória e Multivariada Avançada
# =========================
def analisar_combinatoria(df, memoria: MemoriaAI):
    """
    Cruza frequência, soma, pares/impares, quadrantes e sequência
    Retorna dicionário de padrões encontrados
    """
    numeros_cols = [f"n{i}" for i in range(1,7)]
    padroes = defaultdict(int)

    for _, row in df.iterrows():
        nums = row[numeros_cols].values
        pares = sum(n%2==0 for n in nums)
        impares = 6 - pares
        soma = sum(nums)
        sequencia = max(nums) - min(nums) <= 5  # Exemplo simples de sequência
        key = (pares, impares, soma//10*10, sequencia)
        padroes[key] += 1

    return padroes


# =========================
# 🔹 5️⃣ Palpites com Memória Cumulativa Multiépoca
# =========================
def gerar_palpite_multi_epoca(memoria: MemoriaAI, n_palpites=1):
    """
    Gera palpites considerando:
    - Pesos atuais
    - Hipóteses bem-sucedidas por período histórico
    """
    palpites = []
    numeros = np.arange(1,61)
    pesos = np.array(list(memoria.pesos_numeros.values()))
    pesos /= pesos.sum()

    for _ in range(n_palpites):
        escolha = np.random.choice(numeros, size=6, replace=False, p=pesos)
        # Reaplica padrões de períodos com maior score
        if memoria.hipoteses_testadas:
            melhor = max(memoria.hipoteses_testadas, key=lambda h: h["score"])
            # Ajuste simples: força presença de números que aparecem nos quadrantes do melhor padrão
            for q in melhor["hipotese"]["quadrantes"]:
                candidatos = [n for n in escolha if (n-1)//15+1==q]
                if not candidatos:
                    # troca um número aleatório pelo quadrante
                    substituto = random.choice([n for n in range(1,61) if (n-1)//15+1==q])
                    escolha[random.randint(0,5)] = substituto
        palpites.append(sorted(escolha.tolist()))
    return palpites


# =========================
# 🔹 6️⃣ Inferência Probabilística Detalhada
# =========================
def calcular_probabilidades(memoria: MemoriaAI):
    """
    Calcula probabilidade de acerto por padrão ou por regra
    """
    probs = {}
    total = len(memoria.hipoteses_testadas)
    if total == 0:
        return {n:1/60 for n in range(1,61)}
    for h in memoria.hipoteses_testadas:
        for n in range(1,61):
            if n in sum([list(h["hipotese"].get("quadrantes",[]))], []):
                probs[n] = probs.get(n,0)+h["score"]
    # Normaliza
    total_score = sum(probs.values())
    return {k:v/total_score for k,v in probs.items()}


def interpretar_palpite(palpite, memoria: MemoriaAI):
    """
    Painel de interpretação: mostra por que cada número foi escolhido
    """
    interpretacao = []
    probs = calcular_probabilidades(memoria)
    for n in palpite:
        interpretacao.append({"numero": n, "peso": memoria.pesos_numeros.get(n,1.0), 
                              "probabilidade": probs.get(n,0)})
    return interpretacao

# =========================
# 🔹 Inferência Probabilística Detalhada
# =========================
def calcular_probabilidades(memoria: MemoriaAI):
    """
    Calcula probabilidade de acerto por número com base em hipóteses testadas.
    Retorna dicionário {numero: probabilidade}.
    """
    probs = {n: 0 for n in range(1, 61)}
    total_score = 0

    for h in memoria.hipoteses_testadas:
        numeros_hipotese = []
        for q in h["hipotese"].get("quadrantes", []):
            # Todos números do quadrante
            numeros_hipotese.extend([n for n in range(1,61) if (n-1)//15+1 == q])
        for n in numeros_hipotese:
            probs[n] += h["score"]
        total_score += h["score"]

    # Normaliza probabilidades
    if total_score > 0:
        probs = {n: v/total_score for n,v in probs.items()}
    else:
        # fallback uniforme
        probs = {n: 1/60 for n in range(1,61)}
    return probs


def interpretar_palpite(palpite, memoria: MemoriaAI):
    """
    Painel de interpretação detalhado:
    - Mostra peso adaptativo
    - Probabilidade baseada em hipóteses complexas
    """
    interpretacao = []
    probs = calcular_probabilidades(memoria)
    for n in palpite:
        interpretacao.append({
            "numero": n,
            "peso": memoria.pesos_numeros.get(n,1.0),
            "probabilidade": probs.get(n,0)
        })
    return interpretacao


# =========================
# 🔹9️⃣🔹 Main atualizado
# =========================
if __name__ == "__main__":
    # Carregar histórico
    df = pd.read_excel("historico_mega.xlsx")  # colunas n1..n6 e data
    memoria = MemoriaAI.carregar()
    
    # Aprendizado histórico
    memoria = loop_aprendizado(df, memoria, iteracoes=10, num_palpites=20)
    
    # Gerar hipóteses complexas e registrar resultados
    hipoteses = gerar_hipoteses_complexas()
    resultados = testar_hipoteses_complexas(df, hipoteses)
    registrar_hipoteses_complexas(memoria, resultados)
    
    # Gerar palpites multiépoca com inferência probabilística
    palpites_futuros = gerar_palpite_multi_epoca(memoria, n_palpites=5)
    print("Palpites futuros sugeridos:", palpites_futuros)

    # Interpretação detalhada
    for i, p in enumerate(palpites_futuros):
        interpretacao = interpretar_palpite(p, memoria)
        print(f"Palpite {i+1}: {p}")
        for info in interpretacao:
            print(f"  Número {info['numero']}: peso={info['peso']:.3f}, probabilidade={info['probabilidade']:.3f}")