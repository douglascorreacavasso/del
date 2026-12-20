# analise_AI.py
import os, json
from datetime import datetime
from collections import Counter
from itertools import combinations

def analise_padroes_gerais(df):
    todos = [n for arr in df["Dezenas"] for n in arr]
    return Counter(todos).most_common(10)

def analise_combinacoes(df, k=2, topn=10):
    combs = Counter()
    for arr in df["Dezenas"]:
        arr = sorted(set(arr))
        for c in combinations(arr, k):
            combs[c] += 1
    return combs.most_common(topn)

def analise_simetria(df, limite=60):
    count = 0
    for arr in df["Dezenas"]:
        s = set(arr)
        ok = all((limite + 1 - n) in s for n in s)
        if ok: count += 1
    return count

def analise_gaps(df):
    gaps = {i: 0 for i in range(1,61)}
    for arr in df["Dezenas"]:
        for i in gaps: gaps[i] += 1
        for n in arr: gaps[n] = 0
    return sorted(gaps.items(), key=lambda x: x[1], reverse=True)[:10]

def analise_diagonais(df, cols=10):
    cnt = Counter()
    for arr in df["Dezenas"]:
        for n in arr:
            col = (n - 1) % cols
            row = (n - 1) // cols
            if col == row: cnt["principal"] += 1
            if col + row == cols - 1: cnt["secundaria"] += 1
    return cnt

def analise_moldura(df, cols=10, linhas=6):
    moldura = set()
    for n in range(1, 61):
        col = (n - 1) % cols
        lin = (n - 1) // cols
        if col in (0, cols-1) or lin in (0, linhas-1):
            moldura.add(n)
    total = 0
    for arr in df["Dezenas"]:
        total += sum(1 for n in arr if n in moldura)
    media = total / max(1, len(df))
    return total, media

def gerar_relatorio(dfU, outdir="dados_processados/relatorios"):
    os.makedirs(outdir, exist_ok=True)
    # focar histórico oficial se existir
    df_hist = dfU[dfU["Tipo"]=="Numeros_Sorteados"].copy()
    if df_hist.empty: df_hist = dfU.copy()

    linhas = []
    add = linhas.append
    add("RELATORIO COMPLETO v6.2 modular")
    add(f"Gerado em: {datetime.now().isoformat()}")
    add(f"Linhas analisadas: {len(df_hist)}\n")
    add("-> Top 10 frequências")
    add(str(analise_padroes_gerais(df_hist)) + "\n")
    add("-> Combinações (pares) top 10")
    add(str(analise_combinacoes(df_hist, k=2, topn=10)) + "\n")
    add("-> Sorteios totalmente simétricos (1..60)")
    add(str(analise_simetria(df_hist)) + "\n")
    add("-> Números mais atrasados (gaps)")
    add(str(analise_gaps(df_hist)) + "\n")
    add("-> Frequência em diagonais (6x10)")
    add(str(analise_diagonais(df_hist)) + "\n")
    total_m, media_m = analise_moldura(df_hist)
    add("-> Moldura/borda (6x10)")
    add(f"Total: {total_m} | Média por sorteio: {media_m:.2f}\n")

    path = os.path.join(outdir, f"relatorio_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(linhas))
    return path
