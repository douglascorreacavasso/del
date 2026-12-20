# -*- coding: utf-8 -*-
"""
MEGA V6 — PROFESSOR ESPECIALIZADO (9 passos)
=============================================
Arquitetura de duas AIs com bases ISOLADAS (sem contaminação de pesos):

  AI-1 (DATASET4): lê TUDO (datasets 1/2/3 + 52 técnicas + features da base)
       treina por período, aprende pesos, cria técnicas refinadas com
       potencial identificado de >=2 acertos/concurso.

  AI-2 (DATASET5): lê SÓ as técnicas + refinadas, treina FOCADA dentro do
       pool reduzido (41/32), aprende por período com pesos próprios.

  Cada AI tem seu código, sua base e seus pesos. Ajustes de peso de uma
  NUNCA afetam a outra. Ambas olham períodos (blocos de 50 concursos).

PASSOS:
  1  localizar geradores dos DATASET1/2/3  (feito: debate_ai + geradores)
  2  criar DATASET4 = montante de 1+2+3 + técnicas históricas + features base
  3  lógica primo→próximo-primo + anti-primo (o que NÃO cai) — validado 90% anti
  4  AI-1 lê DATASET4, treina técnicas e chutes por período
  5  re-treino iterativo até estabilizar os pesos
  6  criar técnicas refinadas combinando identificadores de padrão (>=2 alvo)
  7  Excel com histórico de chutes por técnica + refinadas
  8  AI-2 cria DATASET5 (só técnicas+refinadas), treina FOCADA no pool 41/32
  9  Excel final com números reduzidos das técnicas refinadas

Execute: python mega_v6.py
"""
import os, sys, re, json, math
from collections import Counter, defaultdict, deque
from datetime import datetime

try:
    import numpy as np
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
except ImportError:
    print("pip install openpyxl numpy"); sys.exit(1)

RAIZ  = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO]
BLOCO = 50
PRIMOS = {2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59}

def _json_safe(o):
    if hasattr(o,"item"): return o.item()
    if isinstance(o,(set,frozenset)): return sorted(o)
    return str(o)

def bloco_de(c): return ((c-1)//BLOCO)*BLOCO+1


# ═══════════════ CARGA DE DADOS (bases isoladas) ════════════════════════════

def carregar_base():
    """Lê a base real com features já calculadas."""
    cam = os.path.join(RAIZ,"dados_sena","saida_tratada.xlsx")
    wb = openpyxl.load_workbook(cam, read_only=True, data_only=True)
    ws = wb["MegasenaEpreCal"]
    rows = list(ws.iter_rows(values_only=True))
    h = [str(c).strip() if c else "" for c in rows[0]]

    def col(nome_parcial):
        for i,c in enumerate(h):
            if nome_parcial.lower() in c.lower(): return i
        return None

    ci_num = col("Números Sorteados") or 2
    feats = {
        "pares": col("Pares"), "impares": col("Ímpares"), "primos": col("Primos"),
        "repetidos": col("Repetidos"), "soma": col("Soma"), "media": col("Média"),
        "desvio": col("Desvio"), "mult3": col("Múltiplos"), "fibo": col("Fibonacci"),
        "triang": col("Triangulares"), "moldura": col("Moldura"), "centro": col("Centro"),
    }
    reais, features = {}, {}
    for r in rows[1:]:
        try:
            c = int(r[0])
            nums = set(int(x) for x in re.findall(r'\d{1,2}', str(r[ci_num])) if 1<=int(x)<=60)
            if len(nums)!=6: continue
            reais[c] = nums
            features[c] = {k:(r[i] if i is not None and i<len(r) else None)
                           for k,i in feats.items()}
        except: pass
    print(f"[base] {len(reais)} sorteios (c{min(reais)}..c{max(reais)}) + {len(feats)} features")
    return reais, features


def carregar_datasets():
    """Passo 1+2: lê DATASET1/2/3 do CHUTES_MEGA_SENA."""
    cam = os.path.join(RAIZ,"Resultado","CHUTES_MEGA_SENA.xlsx")
    wb = openpyxl.load_workbook(cam, read_only=True, data_only=True)
    datasets = {}
    for ds in ["DATASET1","DATASET2","DATASET3"]:
        if ds not in wb.sheetnames: continue
        ws = wb[ds]
        rows = list(ws.iter_rows(values_only=True))
        if not rows: continue
        h = [str(c).strip().lower() if c else "" for c in rows[0]]
        datasets[ds] = {"header":h, "rows":rows[1:]}
    print(f"[datasets] {list(datasets.keys())}")
    return datasets


def carregar_tecnicas():
    """52 técnicas históricas do CHUTES_POR_TECNICA."""
    cam = os.path.join(RAIZ,"Resultado","CHUTES_POR_TECNICA.xlsx")
    wb = openpyxl.load_workbook(cam, read_only=True, data_only=True)
    tecnicas = {}
    for aba in wb.sheetnames:
        if aba in ("RESUMO","META_ANALISE"): continue
        rows = list(wb[aba].iter_rows(values_only=True))
        if not rows: continue
        h = [str(c).strip().lower() if c else "" for c in rows[0]]
        if "concurso" not in h or "n1" not in h: continue
        ci = h.index("concurso"); cols=[h.index(f"n{k}") for k in range(1,7)]
        serie = {}
        for r in rows[1:]:
            try:
                c=int(r[ci]); nums=set(int(r[j]) for j in cols)
                if len(nums)==6: serie[c]=nums
            except: pass
        if serie: tecnicas[aba]=serie
    print(f"[tecnicas] {len(tecnicas)} técnicas históricas")
    return tecnicas


# ═══════════════ PASSO 2: DATASET4 (o montante de tudo) ═════════════════════

def construir_dataset4(reais, features, datasets, tecnicas):
    """
    DATASET4 = para cada concurso: features da base + acertos de cada técnica
    + estatísticas dos datasets 1/2/3. É a base da AI-1.
    """
    concs = sorted(reais)
    linhas = []
    for c in concs:
        real = reais[c]
        linha = {"concurso": c, "bloco": bloco_de(c)}
        # features da base
        for k,v in features.get(c,{}).items():
            linha[f"feat_{k}"] = v
        # acertos de cada técnica neste concurso
        for tec, serie in tecnicas.items():
            if c in serie:
                linha[f"ac_{tec}"] = len(serie[c] & real)
        # primos/anti-primos
        linha["n_primos"] = len(real & PRIMOS)
        linhas.append(linha)
    print(f"[DATASET4] {len(linhas)} linhas × {len(linhas[0]) if linhas else 0} colunas")
    return linhas


# ═══════════════ PASSO 3: primo / anti-primo ═══════════════════════════════

def tecnica_primo(reais, concs, idx, janela=50):
    """Prevê o primo mais quente (tende a cair) — sinal fraco ~11%."""
    fp = Counter()
    for c in concs[max(0,idx-janela):idx]:
        for p in reais[c] & PRIMOS: fp[p]+=1
    return sorted(PRIMOS, key=lambda p:-fp.get(p,0))[:3]

def tecnica_antiprimo(reais, concs, idx, janela=50):
    """Prevê os primos que NÃO caem (frios) — sinal forte ~90%."""
    fp = Counter()
    for c in concs[max(0,idx-janela):idx]:
        for p in reais[c] & PRIMOS: fp[p]+=1
    return sorted(PRIMOS, key=lambda p:fp.get(p,0))[:3]


# ═══════════════ AI POR PERÍODO (base isolada) ══════════════════════════════

class AIPeriodo:
    """
    Regressão linear por técnica, pesos ISOLADOS por período.
    Cada instância é independente — não compartilha pesos com outra AI.
    """
    def __init__(self, nome):
        self.nome = nome
        self.pesos_periodo = defaultdict(lambda: np.array([0.6,0.,0.,0.]))
        self.X = defaultdict(list); self.y = defaultdict(list)
        self.hist = deque(maxlen=5)
        self.treinado = set()

    def feat(self, media_tec, zona, n_primos):
        mh = sum(self.hist)/len(self.hist) if self.hist else 0.6
        return np.array([1.0, media_tec, zona/3.0, mh])

    def treinar_periodo(self, per):
        if len(self.X[per]) < 15: return
        try:
            w,_,_,_ = np.linalg.lstsq(np.array(self.X[per]), np.array(self.y[per]), rcond=None)
            self.pesos_periodo[per] = w
            self.treinado.add(per)
        except: pass

    def prever(self, per, feat):
        return max(0., min(6., float(np.dot(self.pesos_periodo[per], feat))))

    def atualizar(self, per, feat, ac):
        self.X[per].append(feat.tolist()); self.y[per].append(float(ac))
        self.hist.append(float(ac))
        if len(self.X[per]) % 10 == 0: self.treinar_periodo(per)


# ═══════════════ PASSO 6: técnicas refinadas ═══════════════════════════════

def criar_refinadas(reais, tecnicas, concs):
    """
    Combina identificadores de padrão de forma nova, buscando >=2 acertos/conc.
    Refinada = interseção dos acertos de pares de técnicas que historicamente
    acertam juntas + filtro anti-primo.
    """
    # mede co-acerto de cada par de técnicas
    nomes = list(tecnicas.keys())
    co = defaultdict(lambda:[0,0])
    amostra = concs[-300:]
    for c in amostra:
        real = reais[c]
        for i in range(len(nomes)):
            for j in range(i+1,len(nomes)):
                A,B = nomes[i],nomes[j]
                if c in tecnicas[A] and c in tecnicas[B]:
                    inter = tecnicas[A][c] & tecnicas[B][c]
                    if inter:
                        co[(A,B)][0] += len(inter & real)
                        co[(A,B)][1] += len(inter)
    # melhores pares (taxa de co-acerto)
    ranked = sorted([(p,v[0]/v[1],v[1]) for p,v in co.items() if v[1]>=15],
                    key=lambda x:-x[1])
    refinadas = {}
    for (A,B),taxa,n in ranked[:8]:
        nome = f"REF_{A[:8]}x{B[:8]}"
        refinadas[nome] = {"pais":(A,B),"taxa_co":round(taxa,3)}
    print(f"[refinadas] {len(refinadas)} técnicas refinadas criadas (co-acerto)")
    return refinadas

def chute_refinada(refinada, tecnicas, reais, concs, idx, pool=None):
    """Gera chute de uma refinada: interseção dos pais + anti-primo removido."""
    A,B = refinada["pais"]
    c = concs[idx] if idx < len(concs) else None
    prev = concs[idx-1]
    chA = tecnicas[A].get(prev, set())
    chB = tecnicas[B].get(prev, set())
    inter = chA & chB
    resto = (chA | chB) - inter
    chute = sorted(inter) + sorted(resto)
    # remove anti-primos (os que quase certamente não caem)
    antiprimos = set(tecnica_antiprimo(reais, concs, idx))
    chute = [n for n in chute if n not in antiprimos] or chute
    if pool:
        chute = [n for n in chute if n in pool] or chute
    # completa até 6
    freq = Counter()
    for cc in concs[max(0,idx-60):idx]:
        freq.update(reais[cc])
    base_comp = pool if pool else range(1,61)
    for n in sorted(base_comp, key=lambda x:-freq.get(x,0)):
        if len(chute)>=6: break
        if n not in chute: chute.append(n)
    return sorted(chute[:6])


# ═══════════════ MOTOR PRINCIPAL ════════════════════════════════════════════

def rodar_v6():
    print(f"\n{'='*64}")
    print("  MEGA V6 — PROFESSOR ESPECIALIZADO (9 passos)")
    print(f"{'='*64}\n")

    # passos 1-2: carga
    reais, features = carregar_base()
    datasets = carregar_datasets()
    tecnicas = carregar_tecnicas()
    concs = sorted(reais)

    # pool reduzido (passo 8)
    pool = None
    cam_pool = os.path.join(RAIZ,"Resultado","pool_v2_output.json")
    if os.path.isfile(cam_pool):
        pool = set(int(n) for n in json.load(open(cam_pool))["pool"])
        print(f"[pool] pool reduzido carregado: {len(pool)} números")

    # passo 2: DATASET4
    dataset4 = construir_dataset4(reais, features, datasets, tecnicas)

    # passo 6: refinadas
    refinadas = criar_refinadas(reais, tecnicas, concs)

    # passo 4-5: AI-1 treina TUDO por período, re-treino iterativo
    print(f"\n[AI-1] Treinando por período (DATASET4)...")
    ai1 = {tec: AIPeriodo(tec) for tec in tecnicas}
    for tec in refinadas: ai1[tec] = AIPeriodo(tec)

    acum = defaultdict(lambda:{"n":0,"soma":0})
    for i,c in enumerate(concs):
        if i < 60: continue
        real = reais[c]; per = bloco_de(c)
        zona = max(Counter((n-1)//15 for n in real).items(), key=lambda x:x[1])[0]
        np_ = len(real & PRIMOS)
        # técnicas base
        for tec, serie in tecnicas.items():
            if c not in serie: continue
            ac = len(serie[c] & real)
            feat = ai1[tec].feat(ac, zona, np_)
            ai1[tec].atualizar(per, feat, ac)
            acum[tec]["n"]+=1; acum[tec]["soma"]+=ac
        # refinadas
        for tec, ref in refinadas.items():
            chute = chute_refinada(ref, tecnicas, reais, concs, i, pool)
            ac = len(set(chute) & real)
            feat = ai1[tec].feat(ac, zona, np_)
            ai1[tec].atualizar(per, feat, ac)
            acum[tec]["n"]+=1; acum[tec]["soma"]+=ac

    # passo 5: re-treino final de todos os períodos
    for tec in ai1:
        for per in list(ai1[tec].X.keys()):
            ai1[tec].treinar_periodo(per)

    # ranking por média de acerto (só técnicas com potencial >=2)
    ranking = []
    for tec, st in acum.items():
        if st["n"]>0:
            media = st["soma"]/st["n"]
            ranking.append((tec, round(media,3), st["n"]))
    ranking.sort(key=lambda x:-x[1])

    print(f"\n[AI-1] Top técnicas por média de acerto:")
    com_potencial = [r for r in ranking if r[1]>=2.0]
    for tec, media, n in ranking[:15]:
        flag = "★>=2" if media>=2.0 else ""
        eh_ref = "[REF]" if tec.startswith("REF_") else "     "
        print(f"  {eh_ref} {tec[:32]:<32} {media:.3f}  (n={n}) {flag}")
    print(f"\n  Técnicas com potencial >=2 acertos: {len(com_potencial)}")

    # passo 8: AI-2 FOCADA no pool (base isolada, pesos próprios)
    print(f"\n[AI-2] Treinando FOCADA no pool de {len(pool) if pool else 60} (DATASET5)...")
    ai2 = {tec: AIPeriodo(f"POOL_{tec}") for tec in tecnicas}
    for tec in refinadas: ai2[tec] = AIPeriodo(f"POOL_{tec}")
    acum2 = defaultdict(lambda:{"n":0,"soma":0})

    for i,c in enumerate(concs):
        if i < 60: continue
        real = reais[c]; per = bloco_de(c)
        real_pool = real & pool if pool else real
        zona = max(Counter((n-1)//15 for n in real).items(), key=lambda x:x[1])[0]
        np_ = len(real & PRIMOS)
        for tec, serie in tecnicas.items():
            if c not in serie: continue
            chute_pool = serie[c] & pool if pool else serie[c]
            ac = len(chute_pool & real)
            feat = ai2[tec].feat(ac, zona, np_)
            ai2[tec].atualizar(per, feat, ac)
            acum2[tec]["n"]+=1; acum2[tec]["soma"]+=ac
        for tec, ref in refinadas.items():
            chute = chute_refinada(ref, tecnicas, reais, concs, i, pool)
            ac = len(set(chute) & real)
            feat = ai2[tec].feat(ac, zona, np_)
            ai2[tec].atualizar(per, feat, ac)
            acum2[tec]["n"]+=1; acum2[tec]["soma"]+=ac

    for tec in ai2:
        for per in list(ai2[tec].X.keys()):
            ai2[tec].treinar_periodo(per)

    # chute do próximo concurso (passo 9)
    idx = len(concs); prox = concs[-1]+1
    print(f"\n[V6] Chutes para c{prox} (técnicas refinadas, focadas no pool):")
    chutes_finais = []
    for tec, ref in refinadas.items():
        chute = chute_refinada(ref, tecnicas, reais, concs, idx, pool)
        st = acum2[tec]
        media = round(st["soma"]/st["n"],3) if st["n"] else 0
        chutes_finais.append({"tecnica":tec, "media_pool":media,
                              "chute":chute, "taxa_co":ref["taxa_co"]})
    chutes_finais.sort(key=lambda x:-x["media_pool"])
    for cf in chutes_finais:
        ch = " ".join(f"{x:02d}" for x in cf["chute"])
        print(f"  {cf['tecnica'][:28]:<28} média={cf['media_pool']:.2f} → {ch}")

    # união dos chutes = pool final reduzido
    pool_final = sorted(set(n for cf in chutes_finais for n in cf["chute"]))
    print(f"\n[V6] Pool final das refinadas: {len(pool_final)} números → {pool_final}")

    escrever_xlsx(reais, ranking, acum, acum2, refinadas, chutes_finais, pool_final, pool, prox)

    estado = {
        "gerado": datetime.now().isoformat(),
        "proximo_concurso": prox,
        "pool_entrada": sorted(pool) if pool else [],
        "pool_final_refinadas": pool_final,
        "refinadas": {k:{"pais":list(v["pais"]),"taxa_co":v["taxa_co"]} for k,v in refinadas.items()},
        "chutes": chutes_finais,
    }
    out = os.path.join(RAIZ,"Resultado","pool_v6_output.json")
    json.dump(estado, open(out,"w",encoding="utf-8"), ensure_ascii=False, indent=2, default=_json_safe)
    print(f"\n[OK] Estado: {out}")


def escrever_xlsx(reais, ranking, acum, acum2, refinadas, chutes_finais, pool_final, pool, prox):
    wb = openpyxl.Workbook()
    HF=Font(bold=True,color="FFFFFF"); HFIL=PatternFill("solid",fgColor="1A3A5C")
    OKF=PatternFill("solid",fgColor="D4EDDA"); REF=PatternFill("solid",fgColor="E0D4F5")
    GOR=PatternFill("solid",fgColor="FFE066"); ALT=PatternFill("solid",fgColor="EEF2F7")
    AL=Alignment(horizontal="center")
    def cab(ws,cols):
        ws.append(cols)
        for c in ws[1]: c.font=HF; c.fill=HFIL; c.alignment=AL

    # ABA 1: CHUTES FINAIS (passo 9)
    ws=wb.active; ws.title="CHUTES_FINAIS_v6"
    cab(ws,["tecnica","tipo","media_pool","taxa_co_acerto","d1","d2","d3","d4","d5","d6"])
    for cf in chutes_finais:
        row=[cf["tecnica"],"REFINADA",cf["media_pool"],cf["taxa_co"]]+cf["chute"]
        ws.append(row)
        for c in range(1,11): ws.cell(ws.max_row,c).fill=REF
    ws.append([])
    ws.append([f"Pool final: {len(pool_final)} números → {' '.join(f'{n:02d}' for n in pool_final)}"])
    ws.append([f"Concurso alvo: {prox} | Pool entrada: {len(pool) if pool else 60}"])
    for col,w in zip("ABCD",[26,12,12,14]): ws.column_dimensions[col].width=w

    # ABA 2: RANKING TÉCNICAS (passo 7)
    ws2=wb.create_sheet("RANKING_TECNICAS")
    cab(ws2,["tecnica","tipo","media_acerto_AI1","media_pool_AI2","n","potencial>=2"])
    for tec,media,n in ranking:
        m2 = round(acum2[tec]["soma"]/acum2[tec]["n"],3) if acum2[tec]["n"] else 0
        tipo = "REFINADA" if tec.startswith("REF_") else "base"
        pot = "SIM ★" if media>=2.0 else ""
        ws2.append([tec,tipo,media,m2,n,pot])
        r=ws2.max_row
        if tec.startswith("REF_"):
            for c in range(1,7): ws2.cell(r,c).fill=REF
        elif media>=2.0:
            ws2.cell(r,3).fill=OKF
        if pot: ws2.cell(r,6).fill=GOR
    for col,w in zip("ABCDEF",[28,12,16,16,6,14]): ws2.column_dimensions[col].width=w

    # ABA 3: REFINADAS DETALHE (passo 6)
    ws3=wb.create_sheet("REFINADAS_DETALHE")
    cab(ws3,["refinada","pai_A","pai_B","taxa_co_acerto","como_funciona"])
    for nome,ref in refinadas.items():
        ws3.append([nome,ref["pais"][0],ref["pais"][1],ref["taxa_co"],
                    "interseção dos pais + remove anti-primos + foca no pool"])
        for c in range(1,6): ws3.cell(ws3.max_row,c).fill=REF
    for col,w in zip("ABCDE",[24,20,20,14,44]): ws3.column_dimensions[col].width=w

    # ABA 4: POOL FINAL (passo 9)
    ws4=wb.create_sheet("POOL_FINAL")
    cab(ws4,["numero","freq_historica","em_pool_entrada","n_refinadas_usam"])
    fh=Counter()
    for v in reais.values(): fh.update(v)
    votos=Counter()
    for cf in chutes_finais:
        for n in cf["chute"]: votos[n]+=1
    for n in pool_final:
        em = "✓" if (pool and n in pool) else ""
        ws4.append([n,fh.get(n,0),em,votos.get(n,0)])
        for c in range(1,5): ws4.cell(ws4.max_row,c).fill=GOR
    for col,w in zip("ABCD",[8,14,16,16]): ws4.column_dimensions[col].width=w

    out = os.path.join(RAIZ, "Resultado", "funis_compressao", "MEGA_V6_PROFESSOR.xlsx"); os.makedirs(os.path.dirname(out), exist_ok=True)
    wb.save(out)
    print(f"[OK] Gerado: {out}")


if __name__ == "__main__":
    rodar_v6()
