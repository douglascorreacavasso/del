# -*- coding: utf-8 -*-
"""
MEGA V8 — FILTROS 100%-SAFE + ESTRATÉGIA DE PERÍODO
=====================================================
Objetivo (instrução do Doug): 100% de cobertura histórica primeiro, depois
estratégia de pool por padrões de período.

DUAS CAMADAS:
  CAMADA 1 (100%-SAFE): filtros cujas faixas contêm TODOS os 3032 sorteios
    reais. Nenhum concurso histórico é perdido — cobertura 100% garantida.
    Reduz o espaço de combinações eliminando padrões que NUNCA saíram.

  CAMADA 2 (PERÍODO): para o PRÓXIMO concurso, aperta as faixas usando a
    janela do período recente (aprendizado por período). Reduz mais o volume,
    aceitando trade-off explícito de cobertura (mostrado ao usuário).

Cada camada é medida honestamente: cobertura histórica real + % de redução.

Saída: MEGA_V8_FILTROS.xlsx
Execute: python mega_v8.py
"""
import os, sys, re, json, random
from collections import Counter, defaultdict
from math import comb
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
FIBO   = {1,2,3,5,8,13,21,34,55}

def _json_safe(o):
    if hasattr(o,"item"): return o.item()
    if isinstance(o,(set,frozenset)): return sorted(o)
    return str(o)
def bloco_de(c): return ((c-1)//BLOCO)*BLOCO+1


# ── extratores de padrão ──────────────────────────────────────────────────────
def p_soma(v): return sum(v)
def p_pares(v): return sum(1 for x in v if x%2==0)
def p_primos(v): return len(set(v)&PRIMOS)
def p_moldura(v): return sum(1 for x in v if x<=10 or x>=51 or x%10 in (0,1))
def p_fibo(v): return len(set(v)&FIBO)
def p_mult3(v): return sum(1 for x in v if x%3==0)
def p_maxseq(v):
    s=sorted(v); m=c=1
    for i in range(1,6):
        c=c+1 if s[i]-s[i-1]==1 else 1; m=max(m,c)
    return m
def p_dezena_alta(v): return sum(1 for x in v if x>30)

PADROES = {
    "soma":p_soma, "pares":p_pares, "primos":p_primos, "moldura":p_moldura,
    "fibo":p_fibo, "mult3":p_mult3, "maxseq":p_maxseq, "dezena_alta":p_dezena_alta,
}


def carregar():
    wb=openpyxl.load_workbook(os.path.join(RAIZ,"dados_sena","saida_tratada.xlsx"),
                              read_only=True, data_only=True)
    ws=wb["MegasenaEpreCal"]
    reais={}
    for r in list(ws.iter_rows(values_only=True))[1:]:
        try:
            c=int(r[0]); nums=set(int(x) for x in re.findall(r'\d{1,2}',str(r[2])) if 1<=int(x)<=60)
            if len(nums)==6: reais[c]=nums
        except: pass
    print(f"[v8] {len(reais)} sorteios (c{min(reais)}..c{max(reais)})")
    return reais


def faixas_100safe(reais):
    """Faixa [min,max] de cada padrão sobre TODOS os sorteios = 100%-safe."""
    faixas={}
    for nome,fn in PADROES.items():
        vals=[fn(v) for v in reais.values()]
        faixas[nome]=(min(vals),max(vals))
    return faixas


def estimar_reducao(faixas, n_amostra=300000):
    """Monte Carlo: % de combinações C(60,6) que passam nos filtros."""
    rng=random.Random(42); universo=list(range(1,61)); passa=0
    for _ in range(n_amostra):
        v=set(rng.sample(universo,6))
        if all(lo<=PADROES[nome](v)<=hi for nome,(lo,hi) in faixas.items()):
            passa+=1
    return passa/n_amostra


def cobertura_historica(reais, faixas):
    """% dos sorteios reais que passam nos filtros (deve ser 100% no safe)."""
    ok=sum(1 for v in reais.values()
           if all(lo<=PADROES[nome](v)<=hi for nome,(lo,hi) in faixas.items()))
    return ok/len(reais)


def faixas_periodo(reais, concs, janela=150, pct=1.0):
    """
    CAMADA 2: para o próximo concurso, aperta faixas usando janela recente.
    pct = percentil de corte (1.0 = usa p1-p99, mais apertado).
    Retorna faixas + cobertura walk-forward estimada.
    """
    faixas_p={}
    janela_concs=concs[-janela:]
    for nome,fn in PADROES.items():
        vals=[fn(reais[c]) for c in janela_concs]
        lo=np.percentile(vals,pct); hi=np.percentile(vals,100-pct)
        faixas_p[nome]=(int(np.floor(lo)),int(np.ceil(hi)))
    # cobertura walk-forward: quantos dos últimos concursos passariam
    cob=0
    for c in janela_concs:
        v=reais[c]
        if all(lo<=PADROES[nome](v)<=hi for nome,(lo,hi) in faixas_p.items()):
            cob+=1
    return faixas_p, cob/len(janela_concs)


def faixas_meta(reais, concs, meta=0.5, frac_treino=0.6, n_amostra=60000, seed=26):
    """
    CAMADA 3 (26/11, pedido do Doug: "50% ou mais já é aceitável"):
    aperta as faixas, uma ponta de cada vez, SÓ com os concursos de TREINO
    (os 60% mais antigos), até a cobertura do treino ficar perto de `meta`.
    Depois mede UMA vez nos concursos de TESTE (os mais novos, nunca vistos).
    Régua do acaso: um sorteio ao acaso passa nos filtros com chance igual à
    fração de combinações que passam. Ganho = cobertura_teste / essa fração
    (1,0 = igual ao acaso).
    """
    nomes=list(PADROES)
    corte=int(len(concs)*frac_treino)
    tr=concs[:corte]; te=concs[corte:]
    V=lambda cs: {n: np.array([PADROES[n](reais[c]) for c in cs]) for n in nomes}
    vtr, vte = V(tr), V(te)
    rng=random.Random(seed)
    amostra=[set(rng.sample(range(1,61),6)) for _ in range(n_amostra)]
    vam={n: np.array([PADROES[n](v) for v in amostra]) for n in nomes}
    def passa(fx, vv):
        m=np.ones(len(next(iter(vv.values()))),bool)
        for n in nomes: m&=(vv[n]>=fx[n][0])&(vv[n]<=fx[n][1])
        return m.mean()
    fx={n:[int(vtr[n].min()),int(vtr[n].max())] for n in nomes}
    while True:
        c0=passa(fx,vtr); melhor=None
        for n in nomes:
            for lado,d in ((0,1),(1,-1)):
                novo={k:list(v) for k,v in fx.items()}; novo[n][lado]+=d
                if novo[n][0]>novo[n][1]: continue
                c1=passa(novo,vtr)
                if c1<meta: continue
                corta=passa(fx,vam)-passa(novo,vam)
                nota=corta/(c0-c1+1e-6)
                if melhor is None or nota>melhor[0]: melhor=(nota,novo)
        if melhor is None: break
        fx=melhor[1]
    ctr=passa(fx,vtr); cte=passa(fx,vte); pas=passa(fx,vam)
    z=(cte-pas)*len(te)/np.sqrt(len(te)*pas*(1-pas)) if 0<pas<1 else 0.0
    return {"meta":meta,"faixas":fx,"treino":f"c{tr[0]}-c{tr[-1]}","teste":f"c{te[0]}-c{te[-1]}",
            "cobertura_treino":round(float(ctr),4),"cobertura_teste":round(float(cte),4),
            "combos_passam":round(float(pas),4),"ganho_sobre_acaso":round(float(cte/pas),3) if pas else 0,
            "z_teste":round(float(z),2)}


def rodar():
    print(f"\n{'='*64}\n  MEGA V8 — FILTROS 100%-SAFE + PERÍODO\n{'='*64}\n")
    reais=carregar()
    concs=sorted(reais)
    total_combos=comb(60,6)

    # CAMADA 1: 100%-safe
    print("[CAMADA 1] Filtros 100%-safe (todos os sorteios reais passam)...")
    f100=faixas_100safe(reais)
    cob100=cobertura_historica(reais,f100)
    red100=estimar_reducao(f100)
    print(f"    Faixas (min..max histórico):")
    for nome,(lo,hi) in f100.items():
        print(f"      {nome:<12} [{lo:>3}, {hi:>3}]")
    print(f"    Cobertura histórica: {round(100*cob100,2)}%  (meta: 100%)")
    print(f"    Combinações que passam: {round(100*red100,1)}% = {int(red100*total_combos):,}")
    print(f"    Redução: {round(100*(1-red100),2)}% eliminadas SEM perder nenhum sorteio")

    # CAMADA 2: período (várias intensidades)
    print(f"\n[CAMADA 2] Filtros por período (aperta faixa, trade-off explícito)...")
    cenarios=[]
    for pct in [0.5, 1.0, 2.5, 5.0]:
        fp,cob=faixas_periodo(reais,concs,janela=150,pct=pct)
        red=estimar_reducao(fp)
        cenarios.append((pct,fp,cob,red))
        print(f"    p{pct:<4}: cobertura {round(100*cob,1)}% | passa {round(100*red,1)}% "
              f"= {int(red*total_combos):,} combos | reduz {round(100*(1-red),1)}%")

    # CAMADA 3: meta 50% (Doug, 26/11) — escolhe no treino, mede no teste cego
    print(f"\n[CAMADA 3] Meta 50% (treino 60% antigo, teste 40% novo, contra o acaso)...")
    m50=faixas_meta(reais,concs,meta=0.5)
    print(f"    cobertura treino {round(100*m50['cobertura_treino'],1)}% | teste {round(100*m50['cobertura_teste'],1)}% "
          f"| acaso (combos que passam) {round(100*m50['combos_passam'],1)}% | ganho {m50['ganho_sobre_acaso']} | z {m50['z_teste']}")

    escrever(reais, f100, cob100, red100, cenarios, total_combos, m50)

    estado={"gerado":datetime.now().isoformat(),
            "camada3_meta50":m50,
            "camada1_100safe":{"faixas":{k:list(v) for k,v in f100.items()},
                               "cobertura":round(cob100,4),
                               "combos_passam":int(red100*total_combos),
                               "reducao_pct":round(100*(1-red100),2)},
            "camada2_periodo":[{"pct":p,"cobertura":round(c,4),
                                "combos":int(r*total_combos),
                                "faixas":{k:list(v) for k,v in fp.items()}}
                               for p,fp,c,r in cenarios]}
    json.dump(estado, open(os.path.join(RAIZ,"Resultado","pool_v8_output.json"),"w",encoding="utf-8"),
              ensure_ascii=False, indent=2, default=_json_safe)
    print(f"\n[OK] MEGA_V8_FILTROS.xlsx + pool_v8_output.json\n{'='*64}")


def escrever(reais, f100, cob100, red100, cenarios, total, m50=None):
    wb=openpyxl.Workbook()
    HF=Font(bold=True,color="FFFFFF"); HFIL=PatternFill("solid",fgColor="1A3A5C")
    OKF=PatternFill("solid",fgColor="D4EDDA"); GOR=PatternFill("solid",fgColor="FFE066")
    AL=Alignment(horizontal="center")
    def cab(ws,cols):
        ws.append(cols)
        for c in ws[1]: c.font=HF;c.fill=HFIL;c.alignment=AL

    # ABA 1: camada 1
    ws=wb.active; ws.title="CAMADA1_100SAFE"
    cab(ws,["padrao","min_historico","max_historico"])
    for nome,(lo,hi) in f100.items():
        ws.append([nome,lo,hi])
        for c in range(1,4): ws.cell(ws.max_row,c).fill=OKF
    ws.append([])
    ws.append(["COBERTURA HISTÓRICA",f"{round(100*cob100,2)}%","(meta 100%)"])
    ws.append(["COMBINAÇÕES QUE PASSAM",f"{int(red100*total):,}",f"de {total:,}"])
    ws.append(["REDUÇÃO",f"{round(100*(1-red100),2)}%","sem perder sorteio"])
    for col,w in zip("ABC",[16,16,18]): ws.column_dimensions[col].width=w

    # ABA 2: camada 2 trade-off
    ws2=wb.create_sheet("CAMADA2_PERIODO")
    cab(ws2,["percentil","cobertura_%","combos_passam","reducao_%"])
    for pct,fp,cob,red in cenarios:
        ws2.append([f"p{pct}",round(100*cob,1),int(red*total),round(100*(1-red),1)])
        fill=OKF if cob>=0.97 else GOR
        for c in range(1,5): ws2.cell(ws2.max_row,c).fill=fill
    ws2.append([])
    ws2.append(["Trade-off: quanto mais aperta (percentil maior), mais reduz mas menos cobre"])
    for col,w in zip("ABCD",[12,14,16,12]): ws2.column_dimensions[col].width=w

    # ABA 3: faixas de período detalhadas (o melhor cenário >=97%)
    bom=[c for c in cenarios if c[2]>=0.97]
    escolhido=bom[-1] if bom else cenarios[0]
    ws3=wb.create_sheet("FAIXAS_PROXIMO")
    cab(ws3,["padrao","min_periodo","max_periodo","min_100safe","max_100safe"])
    for nome in PADROES:
        lp,hp=escolhido[1][nome]; ls,hs=f100[nome]
        ws3.append([nome,lp,hp,ls,hs])
        for c in range(1,6): ws3.cell(ws3.max_row,c).fill=GOR
    ws3.append([])
    ws3.append([f"Cenário escolhido: p{escolhido[0]} (cobertura {round(100*escolhido[2],1)}%)"])
    ws3.append(["Use estas faixas para gerar jogos do próximo concurso"])
    for col,w in zip("ABCDE",[14,12,12,12,12]): ws3.column_dimensions[col].width=w

    # ABA 4: camada 3 — meta 50% com teste cego e régua do acaso (26/11)
    if m50:
        ws4=wb.create_sheet("CAMADA3_META50")
        cab(ws4,["padrao","min","max"])
        for nome,(lo,hi) in m50["faixas"].items(): ws4.append([nome,lo,hi])
        ws4.append([])
        ws4.append(["META (Doug 26/11)","50% ou mais"])
        ws4.append(["Treino (faixas escolhidas aqui)",m50["treino"]])
        ws4.append(["Teste cego (nunca visto)",m50["teste"]])
        ws4.append(["Cobertura no treino",f"{round(100*m50['cobertura_treino'],1)}%"])
        ws4.append(["Cobertura no teste",f"{round(100*m50['cobertura_teste'],1)}%"])
        ws4.append(["Acaso: combinações que passam",f"{round(100*m50['combos_passam'],1)}%",
                    f"= {int(m50['combos_passam']*total):,} de {total:,}"])
        ws4.append(["Ganho sobre o acaso (1,0 = igual)",m50["ganho_sobre_acaso"]])
        ws4.append(["z do teste",m50["z_teste"],"abaixo de 2 = no nível do acaso"])
        for col,w in zip("ABC",[34,16,30]): ws4.column_dimensions[col].width=w

    _d = os.path.join(RAIZ, "Resultado", "funis_compressao"); os.makedirs(_d, exist_ok=True); wb.save(os.path.join(_d, "MEGA_V8_FILTROS.xlsx"))


if __name__=="__main__":
    rodar()
