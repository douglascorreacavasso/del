# # analise_padroes.py
# import os, json
# from datetime import datetime
# from collections import Counter
# from itertools import combinations

# TIPOS_MEUS = {"Meu_Chute", "Meus_Numeros"}

# def _freq(nums_lists):
#     todos = [n for arr in nums_lists for n in arr]
#     return Counter(todos).most_common(20)

# def _pares(nums_lists, topn=20):
#     combs = Counter()
#     for arr in nums_lists:
#         s = sorted(set(arr))
#         for i in range(len(s)):
#             for j in range(i+1, len(s)):
#                 combs[(s[i], s[j])] += 1
#     return combs.most_common(topn)

# def _near_target(meus, alvo):
#     # contagem de overlaps e vizinhança ±1 em relação ao sorteio (quando existir)
#     alvo_set = set(alvo)
#     viz = set(x-1 for x in alvo if x>1) | set(x+1 for x in alvo if x<60)
#     hits = sum(1 for arr in meus for n in arr if n in alvo_set)
#     near = sum(1 for arr in meus for n in arr if n in viz)
#     return {"overlap_com_sorteio": hits, "vizinhos_do_sorteio": near}

# def detectar_padroes(dfU, concurso=None, outdir="dados_processados/padroes"):
#     """
#     Se concurso for passado, analisa apenas aquele concurso.
#     Sempre considera apenas 'Meu_Chute' e 'Meus_Numeros'.
#     Se houver 'Numeros_Sorteados' do mesmo concurso, inclui métricas direcionadas.
#     """
#     os.makedirs(outdir, exist_ok=True)

#     df_meus = dfU[dfU["Tipo"].isin(TIPOS_MEUS)].copy()
#     if concurso is not None:
#         df_meus = df_meus[df_meus["Concurso"].astype(str)==str(concurso)]

#     listas = list(df_meus["Dezenas"])
#     if not listas:
#         return None, None

#     padroes = {
#         "concurso": concurso,
#         "qtde_registros": len(listas),
#         "frequencias_top20": _freq(listas),
#         "pares_top20": _pares(listas),
#     }

#     # direcionado ao sorteio (se existir)
#     alvo = dfU[(dfU["Tipo"]=="Numeros_Sorteados") &
#                (dfU["Concurso"].astype(str)==str(concurso))]["Dezenas"].tolist() if concurso else []
#     if alvo:
#         padroes["direcionado"] = _near_target(listas, alvo[0])

#     # salva
#     fname = f"padroes_{str(concurso) if concurso else 'ALL'}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
#     fpath = os.path.join(outdir, fname)
#     with open(fpath, "w", encoding="utf-8") as f:
#         json.dump(padroes, f, ensure_ascii=False, indent=2)
#     return padroes, fpath

# analise_padroes.py
import os, json, math
from datetime import datetime
from collections import Counter
from itertools import combinations

TIPOS_MEUS = {"Meu_Chute", "Meus_Numeros"}

# ------------------------
# Funções básicas existentes
# ------------------------
def _freq(nums_lists):
    todos = [n for arr in nums_lists for n in arr]
    return Counter(todos).most_common(20)

def _pares(nums_lists, topn=20):
    combs = Counter()
    for arr in nums_lists:
        s = sorted(set(arr))
        for i in range(len(s)):
            for j in range(i+1, len(s)):
                combs[(s[i], s[j])] += 1
    return combs.most_common(topn)

def _near_target(meus, alvo):
    alvo_set = set(alvo)
    viz = set(x-1 for x in alvo if x>1) | set(x+1 for x in alvo if x<60)
    hits = sum(1 for arr in meus for n in arr if n in alvo_set)
    near = sum(1 for arr in meus for n in arr if n in viz)
    return {"overlap_com_sorteio": hits, "vizinhos_do_sorteio": near}

# ------------------------
# Novas métricas (pacote 1)
# ------------------------
def _faixas_numericas(nums_lists):
    faixas = {"1-10":0,"11-20":0,"21-30":0,"31-40":0,"41-50":0,"51-60":0}
    for arr in nums_lists:
        for n in arr:
            if 1<=n<=10: faixas["1-10"]+=1
            elif 11<=n<=20: faixas["11-20"]+=1
            elif 21<=n<=30: faixas["21-30"]+=1
            elif 31<=n<=40: faixas["31-40"]+=1
            elif 41<=n<=50: faixas["41-50"]+=1
            elif 51<=n<=60: faixas["51-60"]+=1
    return faixas

def _media_mediana(nums_lists):
    todos = sorted([n for arr in nums_lists for n in arr])
    qtde = len(todos)
    media = sum(todos)/qtde if qtde else 0
    if qtde==0: mediana=0
    elif qtde%2==1: mediana = todos[qtde//2]
    else: mediana = (todos[qtde//2-1]+todos[qtde//2])/2
    return {"media":round(media,2),"mediana":round(mediana,2)}

def _pares_impares(nums_lists):
    pares=impares=0
    for arr in nums_lists:
        for n in arr:
            if n%2==0: pares+=1
            else: impares+=1
    return {"pares":pares,"impares":impares}

def _final_dezenas(nums_lists):
    finais=Counter()
    for arr in nums_lists:
        for n in arr:
            finais[n%10]+=1
    return dict(finais)

def _linhas_cartela(nums_lists):
    linhas={i:0 for i in range(1,7)}
    for arr in nums_lists:
        for n in arr:
            linha=(n-1)//10+1
            linhas[linha]+=1
    return linhas

def _colunas_cartela(nums_lists):
    colunas={i:0 for i in range(1,11)}
    for arr in nums_lists:
        for n in arr:
            col = n%10 if n%10!=0 else 10
            colunas[col]+=1
    return colunas

def _repeticoes(nums_lists):
    rep=Counter()
    for arr in nums_lists:
        for n in arr: rep[n]+=1
    return {"top_repetidos":rep.most_common(10)}

def _trincas(nums_lists, topn=10):
    trincas=Counter()
    for arr in nums_lists:
        for comb in combinations(sorted(set(arr)),3):
            trincas[comb]+=1
    return trincas.most_common(topn)

def _numeros_ausentes(nums_lists):
    todos=set(n for arr in nums_lists for n in arr)
    ausentes=[n for n in range(1,61) if n not in todos]
    return {"numeros_ausentes":ausentes}

def _consecutivos(nums_lists):
    cont=0
    for arr in nums_lists:
        arr_sorted=sorted(set(arr))
        for i in range(len(arr_sorted)-1):
            if arr_sorted[i]+1==arr_sorted[i+1]: cont+=1
    return {"pares_consecutivos":cont}

# ------------------------
# Novas métricas (pacote 2)
# ------------------------
def _multiplos_comuns(nums_lists):
    c={"multiplos_de_2":0,"multiplos_de_3":0,"multiplos_de_5":0}
    for arr in nums_lists:
        for n in arr:
            if n%2==0:c["multiplos_de_2"]+=1
            if n%3==0:c["multiplos_de_3"]+=1
            if n%5==0:c["multiplos_de_5"]+=1
    return c

def _soma_media_por_jogo(nums_lists):
    somas=[sum(arr) for arr in nums_lists]
    media=sum(somas)/len(somas) if somas else 0
    return {"soma_total":sum(somas),"media_por_jogo":round(media,2)}

def _numeros_gelados(nums_lists):
    todos=[n for arr in nums_lists for n in arr]
    cont=Counter(todos)
    menos=cont.most_common()[:-11:-1]
    return {"menos_frequentes_top10":menos}

def _numeros_primos(nums_lists):
    primos={2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59}
    cont=sum(1 for arr in nums_lists for n in arr if n in primos)
    return {"qtde_primos":cont}

def _sequencia_direcional(nums_lists):
    c=d=m=0
    for arr in nums_lists:
        if arr==sorted(arr):c+=1
        elif arr==sorted(arr,reverse=True):d+=1
        else:m+=1
    return {"crescentes":c,"decrescentes":d,"mistos":m}

def _sequencias_repetidas(nums_lists):
    cont=0
    for arr in nums_lists:
        arr_sorted=sorted(arr)
        for i in range(len(arr_sorted)-2):
            if arr_sorted[i]+1==arr_sorted[i+1] and arr_sorted[i+1]+1==arr_sorted[i+2]:
                cont+=1
    return {"trincas_consecutivas":cont}

def _desvio_padrao(nums_lists):
    todos=[n for arr in nums_lists for n in arr]
    media=sum(todos)/len(todos) if todos else 0
    var=sum((x-media)**2 for x in todos)/len(todos) if todos else 0
    return {"desvio_padrao":round(math.sqrt(var),2)}

def _numeros_comuns_todos(nums_lists):
    comuns=set(nums_lists[0])
    for arr in nums_lists[1:]:
        comuns&=set(arr)
    return {"numeros_em_todos_os_jogos":sorted(comuns)}

def _extremos(nums_lists):
    e={"numero_1":0,"numero_60":0}
    for arr in nums_lists:
        if 1 in arr:e["numero_1"]+=1
        if 60 in arr:e["numero_60"]+=1
    return e

def _pares_simetricos(nums_lists):
    sim=[(i,61-i) for i in range(1,31)]
    cont=0
    for arr in nums_lists:
        for a,b in sim:
            if a in arr and b in arr: cont+=1
    return {"pares_simetricos_presentes":cont}

def _multiplos_dez(nums_lists):
    c=sum(1 for arr in nums_lists for n in arr if n%10==0)
    return {"multiplos_de_10":c}

def _numeros_centrais(nums_lists):
    c=sum(1 for arr in nums_lists for n in arr if 30<=n<=40)
    return {"numeros_30_a_40":c}

def _pares_consecutivos(nums_lists):
    cont=0
    for arr in nums_lists:
        pares=sorted([n for n in arr if n%2==0])
        for i in range(len(pares)-1):
            if pares[i]+2==pares[i+1]:cont+=1
    return {"pares_consecutivos_por_2":cont}

def _digitos_repetidos(nums_lists):
    rep={11,22,33,44,55}
    c=sum(1 for arr in nums_lists for n in arr if n in rep)
    return {"digitos_repetidos":c}

def _progressao_aritmetica(nums_lists):
    cont=0
    for arr in nums_lists:
        arr_sorted=sorted(set(arr))
        for comb in combinations(arr_sorted,3):
            if comb[1]-comb[0]==comb[2]-comb[1]: cont+=1
    return {"progressao_aritmetica_trincas":cont}

def _soma_digitos(nums_lists):
    soma=Counter()
    for arr in nums_lists:
        for n in arr:
            soma[sum(int(d) for d in str(n))]+=1
    return dict(soma.most_common(10))

def _numeros_palindromos(nums_lists):
    pals={n for n in range(1,61) if str(n)==str(n)[::-1]}
    c=sum(1 for arr in nums_lists for n in arr if n in pals)
    return {"numeros_palindromos":c}

def _digitos_pares(nums_lists):
    c=0
    for arr in nums_lists:
        for n in arr:
            if all(int(d)%2==0 for d in str(n)):c+=1
    return {"numeros_com_digitos_pares":c}

def _digitos_impares(nums_lists):
    c=0
    for arr in nums_lists:
        for n in arr:
            if all(int(d)%2==1 for d in str(n)):c+=1
    return {"numeros_com_digitos_impares":c}

# ------------------------
# Novas métricas (pacote 3 – extras)
# ------------------------
def _numeros_espelhados(nums_lists):
    esp=set()
    for arr in nums_lists:
        for n in arr:
            e=int(str(n)[::-1])
            if e in arr and e!=n: esp.add(tuple(sorted((n,e))))
    return {"pares_espelhados":sorted(esp)}

def _pares_soma_100(nums_lists):
    cont=0
    for arr in nums_lists:
        for a,b in combinations(arr,2):
            if a+b==100: cont+=1
    return {"pares_com_soma_100":cont}

def _digitos_iguais(nums_lists):
    iguais={n for n in range(10,100) if str(n)[0]==str(n)[1]}
    c=sum(1 for arr in nums_lists for n in arr if n in iguais)
    return {"digitos_iguais":c}

def _soma_total_digitos(nums_lists):
    s=sum(sum(int(d) for d in str(n)) for arr in nums_lists for n in arr)
    return {"soma_total_dos_digitos":s}

def _quadrados_perfeitos(nums_lists):
    q={i*i for i in range(1,8)}
    c=sum(1 for arr in nums_lists for n in arr if n in q)
    return {"quadrados_perfeitos":c}

def _cubos_perfeitos(nums_lists):
    cbs={i**3 for i in range(1,5)}
    c=sum(1 for arr in nums_lists for n in arr if n in cbs)
    return {"cubos_perfeitos":c}

def _posicoes_multiplas_de_3(nums_lists):
    c=Counter()
    for arr in nums_lists:
        for i in range(2,len(arr),3):
            c[arr[i]]+=1
    return dict(c.most_common(10))

def _posicoes_iniciais(nums_lists):
    c=Counter()
    for arr in nums_lists:
        for i in range(min(3,len(arr))):
            c[arr[i]]+=1
    return dict(c.most_common(10))

def _posicoes_finais(nums_lists):
    c=Counter()
    for arr in nums_lists:
        for i in range(-3,0):
            c[arr[i]]+=1
    return dict(c.most_common(10))

def _reversos_no_jogo(nums_lists):
    pares=set()
    for arr in nums_lists:
        for n in arr:
            r=int(str(n)[::-1])
            if r in arr and r!=n: pares.add(tuple(sorted((n,r))))
    return {"reversos_no_mesmo_jogo":sorted(pares)}

def _pares_soma_13(nums_lists):
    cont=0
    for arr in nums_lists:
        for a,b in combinations(arr,2):
            if a+b==13:cont+=1
    return {"pares_com_soma_13":cont}

def _multiplos_dos_digitos(nums_lists):
    cont=0
    for arr in nums_lists:
        for n in arr:
            digs=[int(d) for d in str(n) if int(d)!=0]
            if digs and all(n%d==0 for d in digs): cont+=1
    return {"multiplos_dos_proprios_digitos":cont}

def _numeros_em_jogos_altos(nums_lists):
    c=Counter()
    for arr in nums_lists:
        if sum(arr)>300:
            for n in arr:c[n]+=1
    return dict(c.most_common(10))

def _numeros_em_jogos_baixos(nums_lists):
    c=Counter()
    for arr in nums_lists:
        if sum(arr)<100:
            for n in arr:c[n]+=1
    return dict(c.most_common(10))

def _jogos_palindromicos(nums_lists):
    cont=0
    for arr in nums_lists:
        if arr==arr[::-1]: cont+=1
    return {"jogos_palindromicos":cont}

# ------------------------
# Integração final
# ------------------------
def detectar_padroes(dfU, concurso=None, outdir="dados_processados/padroes"):
    os.makedirs(outdir, exist_ok=True)
    df_meus=dfU[dfU["Tipo"].isin(TIPOS_MEUS)].copy()
    if concurso is not None:
        df_meus=df_meus[df_meus["Concurso"].astype(str)==str(concurso)]
    listas=list(df_meus["Dezenas"])
    if not listas: return None,None

    padroes={
        "concurso":concurso,
        "qtde_registros":len(listas),
        "frequencias_top20":_freq(listas),
        "pares_top20":_pares(listas),
    }

    # ---- integração das novas análises ----
    padroes["faixas_numericas"]=_faixas_numericas(listas)
    padroes["media_mediana"]=_media_mediana(listas)
    padroes["pares_impares"]=_pares_impares(listas)
    padroes["final_dezenas"]=_final_dezenas(listas)
    padroes["linhas_cartela"]=_linhas_cartela(listas)
    padroes["colunas_cartela"]=_colunas_cartela(listas)
    padroes["repeticoes"]=_repeticoes(listas)
    padroes["trincas_top10"]=_trincas(listas)
    padroes["numeros_ausentes"]=_numeros_ausentes(listas)
    padroes["consecutivos"]=_consecutivos(listas)
    padroes["multiplos_comuns"]=_multiplos_comuns(listas)
    padroes["soma_media_por_jogo"]=_soma_media_por_jogo(listas)
    padroes["numeros_gelados"]=_numeros_gelados(listas)
    padroes["numeros_primos"]=_numeros_primos(listas)
    padroes["sequencia_direcional"]=_sequencia_direcional(listas)
    padroes["sequencias_repetidas"]=_sequencias_repetidas(listas)
    padroes["desvio_padrao"]=_desvio_padrao(listas)
    padroes["numeros_comuns_todos"]=_numeros_comuns_todos(listas)
    padroes["extremos"]=_extremos(listas)
    padroes["pares_simetricos"]=_pares_simetricos(listas)
    padroes["multiplos_dez"]=_multiplos_dez(listas)
    padroes["numeros_centrais"]=_numeros_centrais(listas)
    padroes["pares_consecutivos"]=_pares_consecutivos(listas)
    padroes["digitos_repetidos"]=_digitos_repetidos(listas)
    padroes["progressao_aritmetica"]=_progressao_aritmetica(listas)
    padroes["soma_digitos"]=_soma_digitos(listas)
    padroes["numeros_palindromos"]=_numeros_palindromos(listas)
    padroes["digitos_pares"]=_digitos_pares(listas)
    padroes["digitos_impares"]=_digitos_impares(listas)
    padroes["numeros_espelhados"]=_numeros_espelhados(listas)
    padroes["pares_soma_100"]=_pares_soma_100(listas)
    padroes["digitos_iguais"]=_digitos_iguais(listas)
    padroes["soma_total_digitos"]=_soma_total_digitos(listas)
    padroes["quadrados_perfeitos"]=_quadrados_perfeitos(listas)
    padroes["cubos_perfeitos"]=_cubos_perfeitos(listas)
    padroes["posicoes_multiplas_de_3"]=_posicoes_multiplas_de_3(listas)
    padroes["posicoes_iniciais"]=_posicoes_iniciais(listas)
    padroes["posicoes_finais"]=_posicoes_finais(listas)
    padroes["reversos_no_jogo"]=_reversos_no_jogo(listas)
    padroes["pares_soma_13"]=_pares_soma_13(listas)
    padroes["multiplos_dos_digitos"]=_multiplos_dos_digitos(listas)
    padroes["numeros_em_jogos_altos"]=_numeros_em_jogos_altos(listas)
    padroes["numeros_em_jogos_baixos"]=_numeros_em_jogos_baixos(listas)
    padroes["jogos_palindromicos"]=_jogos_palindromicos(listas)

    # ---- direcionado ao sorteio (quando existe) ----
    alvo = dfU[(dfU["Tipo"]=="Numeros_Sorteados") &
               (dfU["Concurso"].astype(str)==str(concurso))]["Dezenas"].tolist() if concurso else []
    if alvo:
        padroes["direcionado"]=_near_target(listas, alvo[0])

    # ---- salvar em arquivo JSON ----
    fname=f"padroes_{str(concurso) if concurso else 'ALL'}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    fpath=os.path.join(outdir,fname)
    with open(fpath,"w",encoding="utf-8") as f:
        json.dump(padroes,f,ensure_ascii=False,indent=2)

    return padroes,fpath


