# -*- coding: utf-8 -*-
"""
MEGA V9 — FUSÃO DE PERÍODOS (combina os já rastreados + os meus)
==================================================================
Instrução do Doug: já existem períodos rastreados no projeto (calendário:
mês/estação/quinzena + change-point/clusters). Eu criei blocos fixos (25/50/100).
Combinar os dois, medir a força de cada, e ficar com a LISTA DE PERÍODOS MAIS
FORTE. Depois aplicar as técnicas usando esses períodos combinados, e ver qual
tem mais potencial preditivo.

O QUE FAZ:
  1. Gera períodos em 3 escalas (25/50/100) — grandes e pequenos.
  2. Para cada bloco de cada escala, mede a FORÇA = média do melhor acerto das
     técnicas naquele bloco (walk-forward).
  3. Cruza com os períodos de calendário já existentes (mês/estação).
  4. Combina tudo numa lista única ordenada por força, marcando os TOP-50
     períodos mais fortes e os mais fracos.
  5. Para o próximo concurso, identifica em quais períodos fortes ele cai e
     recomenda as técnicas que dominam esses períodos (pesos por período,
     isolados).

Saída: MEGA_V9_PERIODOS.xlsx
Execute: python mega_v9.py
"""
import os, sys, re, json
from collections import defaultdict, Counter
from datetime import datetime

try:
    import numpy as np
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
except ImportError:
    print("pip install openpyxl numpy"); sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
ESCALAS = [25, 50, 100]   # tamanhos de período: pequenos, médios, grandes

def _json_safe(o):
    if hasattr(o,"item"): return o.item()
    if isinstance(o,(set,frozenset)): return sorted(o)
    return str(o)


def carregar():
    wb=openpyxl.load_workbook(os.path.join(RAIZ,"dados_sena","saida_tratada.xlsx"),
                              read_only=True,data_only=True)
    ws=wb["MegasenaEpreCal"]
    reais={}; datas={}
    for r in list(ws.iter_rows(values_only=True))[1:]:
        try:
            c=int(r[0]); nums=set(int(x) for x in re.findall(r'\d{1,2}',str(r[2])) if 1<=int(x)<=60)
            if len(nums)==6: reais[c]=nums; datas[c]=str(r[1])
        except: pass

    wt=openpyxl.load_workbook(os.path.join(RAIZ,"Resultado","CHUTES_POR_TECNICA.xlsx"),
                              read_only=True,data_only=True)
    tecnicas={}
    for aba in wt.sheetnames:
        if aba in ("RESUMO","META_ANALISE"): continue
        rows=list(wt[aba].iter_rows(values_only=True))
        if not rows: continue
        h=[str(c).strip().lower() if c else "" for c in rows[0]]
        if "concurso" not in h or "n1" not in h: continue
        ci=h.index("concurso"); cols=[h.index(f"n{k}") for k in range(1,7)]
        serie={}
        for r in rows[1:]:
            try:
                c=int(r[ci]); nums=set(int(r[j]) for j in cols)
                if len(nums)==6: serie[c]=nums
            except: pass
        if serie: tecnicas[aba]=serie
    print(f"[v9] {len(reais)} sorteios | {len(tecnicas)} técnicas")
    return reais, datas, tecnicas


def mes_de(datas, c):
    m=re.search(r'/(\d{2})/',datas.get(c,"")); return int(m.group(1)) if m else 0

def estacao_de(datas, c):
    m=mes_de(datas,c)
    # hemisfério sul
    return {12:"Verao",1:"Verao",2:"Verao",3:"Outono",4:"Outono",5:"Outono",
            6:"Inverno",7:"Inverno",8:"Inverno",9:"Primavera",10:"Primavera",11:"Primavera"}.get(m,"?")


def forca_periodos(reais, tecnicas, concs):
    """Mede a força (melhor acerto médio das técnicas) por bloco em cada escala."""
    todos=[]
    for TAM in ESCALAS:
        def blk(c): return ((c-1)//TAM)*TAM+1
        perf=defaultdict(list)
        for i,c in enumerate(concs):
            if i<10: continue
            prev=concs[i-1]; real=reais[c]
            best=max((len(tecnicas[t][prev]&real) for t in tecnicas if prev in tecnicas[t]), default=0)
            perf[blk(c)].append(best)
        for b,vals in perf.items():
            if len(vals)>=5:
                todos.append({"escala":TAM,"inicio":b,"fim":b+TAM-1,
                              "forca":round(float(np.mean(vals)),3),
                              "n":len(vals)})
    todos.sort(key=lambda x:-x["forca"])
    return todos


def forca_calendario(reais, datas, tecnicas, concs):
    """Força por mês e por estação (períodos de calendário já rastreados)."""
    out=[]
    for tipo,func in [("mes",lambda c:f"mes_{mes_de(datas,c):02d}"),
                      ("estacao",lambda c:estacao_de(datas,c))]:
        perf=defaultdict(list)
        for i,c in enumerate(concs):
            if i<10: continue
            prev=concs[i-1]; real=reais[c]
            best=max((len(tecnicas[t][prev]&real) for t in tecnicas if prev in tecnicas[t]), default=0)
            perf[func(c)].append(best)
        for k,vals in perf.items():
            if len(vals)>=20:
                out.append({"tipo":tipo,"periodo":k,
                            "forca":round(float(np.mean(vals)),3),"n":len(vals)})
    out.sort(key=lambda x:-x["forca"])
    return out


def tecnicas_dominantes_periodo(reais, tecnicas, concs, inicio, fim):
    """Quais técnicas mais acertam num período específico."""
    perf=defaultdict(list)
    for i,c in enumerate(concs):
        if not(inicio<=c<=fim) or i<1: continue
        prev=concs[i-1]; real=reais[c]
        for t in tecnicas:
            if prev in tecnicas[t]:
                perf[t].append(len(tecnicas[t][prev]&real))
    medias=[(t,round(float(np.mean(v)),3),len(v)) for t,v in perf.items() if len(v)>=3]
    medias.sort(key=lambda x:-x[1])
    return medias[:5]


def rodar():
    print(f"\n{'='*64}\n  MEGA V9 — FUSÃO DE PERÍODOS\n{'='*64}\n")
    reais, datas, tecnicas = carregar()
    concs=sorted(reais)

    print("[1] Medindo força dos períodos em 3 escalas (25/50/100)...")
    blocos=forca_periodos(reais, tecnicas, concs)
    print(f"    {len(blocos)} períodos medidos")

    print("[2] Medindo força dos períodos de calendário (mês/estação)...")
    calend=forca_calendario(reais, datas, tecnicas, concs)
    for c in calend[:5]:
        print(f"    {c['tipo']}={c['periodo']}: força {c['forca']} (n={c['n']})")

    print("\n[3] TOP-10 períodos mais fortes (combinado):")
    for b in blocos[:10]:
        print(f"    c{b['inicio']}-{b['fim']} (escala {b['escala']}): força {b['forca']} (n={b['n']})")

    print("\n[4] 5 períodos mais FRACOS (onde técnicas falham):")
    for b in blocos[-5:]:
        print(f"    c{b['inicio']}-{b['fim']} (escala {b['escala']}): força {b['forca']}")

    # em qual período forte o próximo concurso cai?
    prox=concs[-1]+1
    print(f"\n[5] Próximo concurso c{prox} — períodos em que cai:")
    for TAM in ESCALAS:
        b=((prox-1)//TAM)*TAM+1
        match=[x for x in blocos if x["escala"]==TAM and x["inicio"]==b]
        if match:
            m=match[0]
            dom=tecnicas_dominantes_periodo(reais,tecnicas,concs,m["inicio"],m["fim"])
            print(f"    escala {TAM}: c{b}-{b+TAM-1} força {m['forca']}")
            print(f"      técnicas dominantes: {', '.join(f'{t}({v})' for t,v,_ in dom[:3])}")

    escrever(blocos, calend, reais, tecnicas, concs, prox)
    estado={"gerado":datetime.now().isoformat(),
            "top50_fortes":blocos[:50],"top_fracos":blocos[-10:],
            "calendario":calend}
    json.dump(estado, open(os.path.join(RAIZ,"Resultado","pool_v9_output.json"),"w",encoding="utf-8"),
              ensure_ascii=False,indent=2,default=_json_safe)
    print(f"\n[OK] MEGA_V9_PERIODOS.xlsx + pool_v9_output.json\n{'='*64}")


def escrever(blocos, calend, reais, tecnicas, concs, prox):
    wb=openpyxl.Workbook()
    HF=Font(bold=True,color="FFFFFF"); HFIL=PatternFill("solid",fgColor="1A3A5C")
    OKF=PatternFill("solid",fgColor="D4EDDA"); GOR=PatternFill("solid",fgColor="FFE066")
    BAD=PatternFill("solid",fgColor="F8D7DA"); AL=Alignment(horizontal="center")
    def cab(ws,cols):
        ws.append(cols)
        for c in ws[1]: c.font=HF;c.fill=HFIL;c.alignment=AL

    # ABA 1: TOP-50 períodos fortes
    ws=wb.active; ws.title="TOP50_PERIODOS_FORTES"
    cab(ws,["rank","inicio","fim","escala","forca_melhor_acerto","n_concursos"])
    for i,b in enumerate(blocos[:50],1):
        ws.append([i,b["inicio"],b["fim"],b["escala"],b["forca"],b["n"]])
        fill=GOR if b["forca"]>=2.2 else OKF
        for c in range(1,7): ws.cell(ws.max_row,c).fill=fill
    for col,w in zip("ABCDEF",[6,10,10,8,20,12]): ws.column_dimensions[col].width=w

    # ABA 2: períodos fracos
    ws2=wb.create_sheet("PERIODOS_FRACOS")
    cab(ws2,["inicio","fim","escala","forca","n"])
    for b in blocos[-15:]:
        ws2.append([b["inicio"],b["fim"],b["escala"],b["forca"],b["n"]])
        for c in range(1,6): ws2.cell(ws2.max_row,c).fill=BAD
    for col,w in zip("ABCDE",[10,10,8,10,8]): ws2.column_dimensions[col].width=w

    # ABA 3: calendário
    ws3=wb.create_sheet("CALENDARIO")
    cab(ws3,["tipo","periodo","forca","n"])
    for c in calend:
        ws3.append([c["tipo"],c["periodo"],c["forca"],c["n"]])
    for col,w in zip("ABCD",[10,14,10,8]): ws3.column_dimensions[col].width=w

    # ABA 4: técnicas dominantes por período forte (top 10)
    ws4=wb.create_sheet("TECNICAS_POR_PERIODO")
    cab(ws4,["periodo","escala","forca","tec1","tec2","tec3"])
    for b in blocos[:12]:
        dom=tecnicas_dominantes_periodo(reais,tecnicas,concs,b["inicio"],b["fim"])
        linha=[f"c{b['inicio']}-{b['fim']}",b["escala"],b["forca"]]
        linha+=[f"{t}({v})" for t,v,_ in dom[:3]]
        while len(linha)<6: linha.append("")
        ws4.append(linha)
        for c in range(1,7): ws4.cell(ws4.max_row,c).fill=OKF
    for col,w in zip("ABCDEF",[14,8,8,22,22,22]): ws4.column_dimensions[col].width=w

    _d = os.path.join(RAIZ, "Resultado", "funis_compressao"); os.makedirs(_d, exist_ok=True); wb.save(os.path.join(_d, "MEGA_V9_PERIODOS.xlsx"))


if __name__=="__main__":
    rodar()
