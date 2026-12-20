# gerar_chute_AI.py
import os, json, random
from datetime import datetime
from collections import Counter
import openpyxl

def _top_freq(df_hist, k=20):
    todos = [n for arr in df_hist["Dezenas"] for n in arr]
    return [n for n,_ in Counter(todos).most_common(k)]

def _atrasados(df_hist, top=10):
    gaps = {i:0 for i in range(1,61)}
    for arr in df_hist["Dezenas"]:
        for i in gaps: gaps[i]+=1
        for n in arr: gaps[n]=0
    return [n for n,_ in sorted(gaps.items(), key=lambda x:x[1], reverse=True)[:top]]

def _vizinhanca(basis, lim=60):
    viz = set()
    for n in basis:
        if n>1: viz.add(n-1)
        if n<lim: viz.add(n+1)
    return sorted(viz)

def _sample6(pool):
    pool = sorted(set(pool))
    while len(pool)<6:
        x = random.randint(1,60)
        if x not in pool: pool.append(x)
    return sorted(random.sample(pool, 6))

def gerar_sequencias(dfU, padroes_json_path=None, n=5):
    # base histórica oficial preferencial
    df_hist = dfU[dfU["Tipo"]=="Numeros_Sorteados"].copy()
    if df_hist.empty: df_hist = dfU.copy()

    top20 = _top_freq(df_hist, 20)
    atras10 = _atrasados(df_hist, 10)

    padroes = {}
    if padroes_json_path and os.path.exists(padroes_json_path):
        with open(padroes_json_path, "r", encoding="utf-8") as f:
            padroes = json.load(f)
    base_freq = [p[0] for p in padroes.get("frequencias_top20", [])] if padroes else []
    viz = _vizinhanca(base_freq) if base_freq else []

    estrategias = [
        ("freq_bias",       lambda: _sample6(top20)),
        ("gap_bias",        lambda: _sample6(atras10)),
        ("mix_freq_gap",    lambda: _sample6(top20[:12] + atras10[:6])),
        ("vizinhança_pad",  lambda: _sample6(viz if viz else top20)),
        ("random_restrito", lambda: _sample6([x for x in range(1,61) if x%2==0][:20] + top20[:6])),
    ]
    seqs = []
    for i in range(min(n, len(estrategias))):
        nome, fn = estrategias[i]
        seqs.append((nome, fn()))
    return seqs

def salvar_na_aba_AnaliseAI(xlsx_path, concurso, seqs):
    wb = openpyxl.load_workbook(xlsx_path)
    name = "AnaliseAI"
    if name not in wb.sheetnames:
        ws = wb.create_sheet(name)
        ws.append(["Concurso","Gerado_em","Tecnica","Chute_AI"])
    else:
        ws = wb[name]
    for (tec, chute) in seqs:
        ws.insert_rows(2)
        ws.cell(row=2, column=1, value=str(concurso) if concurso else "")
        ws.cell(row=2, column=2, value=datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        ws.cell(row=2, column=3, value=tec)
        ws.cell(row=2, column=4, value=";".join(map(str, chute)))
    wb.save(xlsx_path)
    wb.close()
