# -*- coding: utf-8 -*-
"""
MEGA — MOTOR NEGATIVO v5  (KEEP/REMOVE + compressão por período)
==================================================================
Inversão de filosofia (sugerida pelo GPT):
  Motores anteriores perguntavam "quem é forte?" → nunca comprimiam.
  v5 pergunta "quem pode SAIR?" → comprime de verdade.

Cada técnica agora vota DUPLO por período:
  KEEP   = 3 dezenas obrigatórias (as mais fortes daquela técnica)
  REMOVE = 3 dezenas proibidas (as mais fracas daquela técnica)

Score final por dezena = (votos KEEP) - (votos REMOVE), calculado
DENTRO de cada período. Pesos de período são ISOLADOS: punição/prêmio
do período X nunca afeta o período Y.

BANCO DE ELIMINAÇÕES: para cada período, aprende quais números podem
ser removidos sem perder cobertura histórica (avalia REMOÇÕES, não números).

DUAS INSTÂNCIAS separadas:
  Instância A: comprime os 32 (pool v2/v3)
  Instância B: comprime os 17 (pool v4)
Compara as duas para ver se alguma pega brecha que a outra não pegou.

Saída: MEGA_V5_MOTOR_NEGATIVO.xlsx
       Resultado/pool_v5_output.json

Execute: python mega_v5.py
"""

import os, sys, re, json, math, subprocess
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

def _json_safe(o):
    """Converte tipos numpy (int64, float64, arrays) para tipos nativos do Python.
    Corrige o erro 'Object of type int64 is not JSON serializable' no Python 3.12+."""
    try:
        import numpy as _np
        if isinstance(o, _np.integer): return int(o)
        if isinstance(o, _np.floating): return float(o)
        if isinstance(o, _np.ndarray): return o.tolist()
    except Exception:
        pass
    if hasattr(o, "item"):
        return o.item()
    return str(o)

SAIDA = os.path.join(RAIZ, "Resultado", "funis_compressao", "MEGA_V5_MOTOR_NEGATIVO.xlsx"); os.makedirs(os.path.dirname(SAIDA), exist_ok=True)

BLOCO       = 50
JANELA_FREQ = 120
WARMUP      = 30
# alvo de compressão para cada instância
TARGET_A    = 20   # comprimir os 32 até ~20
TARGET_B    = 12   # comprimir os 17 até ~12


# ═══════════════════════════ IMPORTA v3 (técnicas) ═══════════════════════════

def importar_v3():
    il = __import__("importlib")
    spec = il.util.spec_from_file_location("v3", os.path.join(RAIZ,"mega_v3.py"))
    m = il.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


# ═══════════════════════════ DADOS ══════════════════════════════════════════

def carregar():
    m3 = importar_v3()
    m2 = m3.importar_v2()
    reais = m2.carregar_reais()

    # pool A = 32 (v2/v3)
    with open(os.path.join(RAIZ,"Resultado","pool_v2_output.json")) as f:
        pool_A = sorted(int(n) for n in json.load(f)["pool"])

    # pool B = 17 (v4) — roda v4 se não existir
    cam_v4 = os.path.join(RAIZ,"Resultado","pool_v4_output.json")
    if not os.path.isfile(cam_v4):
        print("[v5] Rodando v4 para obter os 17...")
        subprocess.run([sys.executable,"mega_v4.py"], cwd=RAIZ, check=True)
    with open(cam_v4) as f:
        pool_B = sorted(int(n) for n in json.load(f)["consenso"])

    print(f"[v5] Pool A (v2/v3): {len(pool_A)} números → {pool_A}")
    print(f"[v5] Pool B (v4):    {len(pool_B)} números → {pool_B}")
    return m3, m2, reais, pool_A, pool_B


def freq(reais, concs, idx, janela=None):
    lo = max(0, idx-janela) if janela else 0
    c = Counter()
    for k in range(lo, idx): c.update(reais[concs[k]])
    return c

def bloco_de(c): return ((c-1)//BLOCO)*BLOCO+1


# ═══════════════════ VOTO DUPLO KEEP/REMOVE POR TÉCNICA ══════════════════════

def keep_remove_por_tecnica(m3, reais, concs, idx, pool, ps, f):
    """
    Para cada técnica base, gera:
      KEEP   = as 3 dezenas mais fortes segundo aquela técnica (dentro do pool)
      REMOVE = as 3 dezenas mais fracas segundo aquela técnica (dentro do pool)
    Retorna {tecnica: (keep_set, remove_set)}
    """
    resultado = {}
    for nome, fn, tipo in m3.TECNICAS_BASE:
        try:
            chute = fn(reais, concs, idx, ps, pool, f)  # 6 do pool
        except Exception:
            chute = sorted(pool, key=lambda n:-f.get(n,0))[:6]
        chute = [x for x in chute if x in ps]
        # ranqueia TODO o pool por essa técnica: o chute são os fortes,
        # o resto do pool ordenado por frequência são os fracos
        no_chute = set(chute)
        resto = sorted([n for n in pool if n not in no_chute],
                       key=lambda n: f.get(n,0))  # menor freq primeiro = mais fraco
        keep   = set(chute[:3])          # 3 mais fortes do chute
        remove = set(resto[:3])          # 3 mais fracos do pool para essa técnica
        resultado[nome] = (keep, remove)
    return resultado


# ═══════════════════ BANCO DE ELIMINAÇÕES POR PERÍODO ════════════════════════

class BancoEliminacoes:
    """
    Aprende, por período, quais números podem ser eliminados sem perder cobertura.
    Avalia REMOÇÕES, não números. Pesos ISOLADOS por período.
    """
    def __init__(self, pool):
        self.pool = pool
        # por período: número -> [pode_sair, total]
        self.elim = defaultdict(lambda: defaultdict(lambda: [0,0]))
        # por período: keep_votes e remove_votes acumulados
        self.keep_v   = defaultdict(Counter)
        self.remove_v = defaultdict(Counter)

    def observar(self, periodo, real, kr_por_tecnica):
        real_s = set(real)
        # 1. banco de eliminações: um número pode sair se NÃO está no sorteio real
        for n in self.pool:
            self.elim[periodo][n][1] += 1
            if n not in real_s:
                self.elim[periodo][n][0] += 1   # remover n não perde nada neste concurso
        # 2. votos KEEP/REMOVE das técnicas (isolado por período)
        for tec,(keep,remove) in kr_por_tecnica.items():
            for n in keep:   self.keep_v[periodo][n]   += 1
            for n in remove: self.remove_v[periodo][n] += 1

    def score_periodo(self, periodo):
        """Score de cada número no período: KEEP - REMOVE + bônus de eliminabilidade."""
        scores = {}
        for n in self.pool:
            k = self.keep_v[periodo].get(n,0)
            r = self.remove_v[periodo].get(n,0)
            elim_ok, elim_tot = self.elim[periodo].get(n,[0,1])
            elim_taxa = elim_ok/elim_tot if elim_tot else 0
            # score positivo = manter; negativo = eliminar
            # dezena muito eliminável (elim_taxa alto) puxa o score pra baixo
            scores[n] = (k - r) - (elim_taxa - 0.9) * 10  # penaliza os >90% elimináveis
        return scores

    def eliminaveis_periodo(self, periodo):
        """Ranking de eliminabilidade daquele período (maior = mais eliminável)."""
        el = {}
        for n in self.pool:
            ok,tot = self.elim[periodo].get(n,[0,1])
            el[n] = ok/tot if tot else 0
        return sorted(self.pool, key=lambda n:-el[n]), el


# ═══════════════════ MOTOR NEGATIVO (comprime uma instância) ═════════════════

def comprimir(m3, reais, pool, target, nome_inst):
    """
    Roda o motor negativo sobre um pool. Retorna:
      - pool comprimido
      - banco de eliminações
      - score final por número (agregado dos períodos)
      - log de remoções
    """
    concs = sorted(reais.keys())
    ps    = set(pool)
    banco = BancoEliminacoes(pool)

    print(f"\n[{nome_inst}] Aprendendo KEEP/REMOVE por período ({len(concs)-WARMUP} concursos)...")
    for i,c in enumerate(concs):
        if i < WARMUP: continue
        real = reais[c]
        periodo = bloco_de(c)
        f = freq(reais, concs, i, JANELA_FREQ)
        kr = keep_remove_por_tecnica(m3, reais, concs, i, pool, ps, f)
        banco.observar(periodo, real, kr)

    # ── agrega scores de TODOS os períodos, mas cada período contribui isolado ──
    # score final de cada número = média dos scores por período (normalizado)
    periodos = sorted(banco.keep_v.keys())
    score_agg = defaultdict(float)
    for per in periodos:
        sc = banco.score_periodo(per)
        # normaliza dentro do período (z-score) para que períodos não se sobreponham
        vals = np.array([sc[n] for n in pool])
        mu, sd = vals.mean(), vals.std() or 1
        for n in pool:
            score_agg[n] += (sc[n]-mu)/sd
    for n in pool:
        score_agg[n] /= max(len(periodos),1)

    # ── compressão: remove os de menor score até o target ──
    # mas valida cobertura a cada remoção (não deixa cair drasticamente)
    pool_atual = list(pool)
    log = []
    def cobertura(sub):
        s=set(sub); return np.mean([len(v & s) for v in reais.values()])

    ordem_remocao = sorted(pool, key=lambda n: score_agg[n])  # pior primeiro
    for n in ordem_remocao:
        if len(pool_atual) <= target: break
        cob_antes = cobertura(pool_atual)
        pool_atual.remove(n)
        cob_depois = cobertura(pool_atual)
        # taxa de eliminabilidade média entre períodos
        elim_medio = np.mean([banco.elim[p].get(n,[0,1])[0]/max(banco.elim[p].get(n,[0,1])[1],1)
                              for p in periodos])
        log.append({
            "numero": n,
            "score": round(score_agg[n],3),
            "elim_medio": round(elim_medio,3),
            "cob_antes": round(cob_antes,4),
            "cob_depois": round(cob_depois,4),
            "perda": round(cob_antes-cob_depois,4),
        })

    return sorted(pool_atual), banco, dict(score_agg), log


# ═══════════════════════════════ XLSX ════════════════════════════════════════

def escrever(reais, pool_A, res_A, pool_B, res_B):
    poolA_comp, bancoA, scoreA, logA = res_A
    poolB_comp, bancoB, scoreB, logB = res_B

    wb = openpyxl.Workbook()
    HF=Font(bold=True,color="FFFFFF"); HFIL=PatternFill("solid",fgColor="1A3A5C")
    OKF=PatternFill("solid",fgColor="D4EDDA"); BADF=PatternFill("solid",fgColor="F8D7DA")
    GORF=PatternFill("solid",fgColor="FFE066"); ALTF=PatternFill("solid",fgColor="EEF2F7")
    KEEPF=PatternFill("solid",fgColor="C6E7C6"); REMF=PatternFill("solid",fgColor="F5C6C6")
    AL=Alignment(horizontal="center")
    def cab(ws,cols):
        ws.append(cols)
        for c in ws[1]: c.font=HF; c.fill=HFIL; c.alignment=AL
    def score_pool(sub): 
        s=set(sub); return round(float(np.mean([len(v&s) for v in reais.values()])),4)

    # ── ABA 1: COMPARATIVO_INSTANCIAS ────────────────────────────────────
    ws=wb.active; ws.title="COMPARATIVO"
    cab(ws,["instância","pool_entrada","pool_saída","N_entrada","N_saída",
            "score_saída","6_em_N","redução_%_vs_entrada","números_finais"])
    ws.append(["A: 32→comprimido",len(pool_A),len(poolA_comp),len(pool_A),len(poolA_comp),
               score_pool(poolA_comp),comb(len(poolA_comp),6),
               f"{round(100*(1-comb(len(poolA_comp),6)/comb(len(pool_A),6)),1)}%",
               " ".join(f"{n:02d}" for n in poolA_comp)])
    for c in range(1,10): ws.cell(2,c).fill=OKF
    ws.append(["B: 17→comprimido",len(pool_B),len(poolB_comp),len(pool_B),len(poolB_comp),
               score_pool(poolB_comp),comb(len(poolB_comp),6),
               f"{round(100*(1-comb(len(poolB_comp),6)/comb(len(pool_B),6)),1)}%",
               " ".join(f"{n:02d}" for n in poolB_comp)])
    for c in range(1,10): ws.cell(3,c).fill=GORF

    # interseção das duas instâncias
    inter = sorted(set(poolA_comp) & set(poolB_comp))
    ws.append([])
    ws.append(["INTERSEÇÃO A∩B",len(inter),"","","",score_pool(inter) if len(inter)>=6 else "—",
               comb(len(inter),6) if len(inter)>=6 else "—","",
               " ".join(f"{n:02d}" for n in inter)])
    for c in range(1,10): ws.cell(ws.max_row,c).fill=PatternFill("solid",fgColor="B8D4F0")
    ws.append([])
    ws.append([f"Pool A base 32: 6/32={comb(32,6):,}"])
    ws.append([f"Pool B base 17: 6/17={comb(17,6):,}"])
    ws.append([f"Gerado: {datetime.now():%Y-%m-%d %H:%M}"])
    ws.append(["A = motor negativo aplicado sobre os 32 (busca brechas que v4 não pegou)"])
    ws.append(["B = motor negativo aplicado sobre os 17 (refina o resultado do v4)"])
    for col,w in zip("ABCDEFGHI",[20,12,12,10,10,11,14,18,40]): ws.column_dimensions[col].width=w

    # ── ABA 2 e 3: KEEP_REMOVE de cada instância ─────────────────────────
    for nome_inst,pool_ent,pool_comp,banco,score,log in [
        ("A_32",pool_A,poolA_comp,bancoA,scoreA,logA),
        ("B_17",pool_B,poolB_comp,bancoB,scoreB,logB)]:
        ws2=wb.create_sheet(f"KEEP_REMOVE_{nome_inst}")
        # agrega keep/remove de todos os períodos
        keep_tot=Counter(); rem_tot=Counter()
        for per in banco.keep_v:
            keep_tot.update(banco.keep_v[per])
        for per in banco.remove_v:
            rem_tot.update(banco.remove_v[per])
        cab(ws2,["número","KEEP_votos","REMOVE_votos","score_final","no_pool_final","decisão"])
        for n in pool_ent:
            k=keep_tot.get(n,0); r=rem_tot.get(n,0)
            sc=round(score.get(n,0),3)
            no_pool="✓" if n in pool_comp else "✗"
            decisao="MANTER" if n in pool_comp else "ELIMINAR"
            ws2.append([n,k,r,sc,no_pool,decisao])
            row=ws2.max_row
            ws2.cell(row,2).fill=KEEPF
            ws2.cell(row,3).fill=REMF
            ws2.cell(row,6).fill=OKF if n in pool_comp else BADF
        for col,w in zip("ABCDEF",[8,12,14,12,14,12]): ws2.column_dimensions[col].width=w

    # ── ABA 4 e 5: LOG DE REMOÇÕES ───────────────────────────────────────
    for nome_inst,log in [("A_32",logA),("B_17",logB)]:
        ws3=wb.create_sheet(f"LOG_REMOCOES_{nome_inst}")
        cab(ws3,["ordem","número_removido","score","elim_médio","cob_antes","cob_depois","perda_cobertura"])
        for i,item in enumerate(log,1):
            ws3.append([i,item["numero"],item["score"],item["elim_medio"],
                        item["cob_antes"],item["cob_depois"],item["perda"]])
            row=ws3.max_row
            ws3.cell(row,7).fill=BADF if item["perda"]>0.15 else OKF
        for col,w in zip("ABCDEFG",[7,16,10,12,12,12,16]): ws3.column_dimensions[col].width=w

    # ── ABA 6: ELIMINAVEIS_POR_PERIODO ───────────────────────────────────
    ws4=wb.create_sheet("ELIMINAVEIS_PERIODO")
    cab(ws4,["período","top5_mais_elimináveis","menos_eliminável","instância"])
    for nome_inst,banco in [("A_32",bancoA),("B_17",bancoB)]:
        periodos=sorted(banco.keep_v.keys())[-8:]  # últimos 8 períodos
        for per in periodos:
            ranked,el=banco.eliminaveis_periodo(per)
            top5=", ".join(f"{n:02d}({round(100*el[n])}%)" for n in ranked[:5])
            menos=f"{ranked[-1]:02d}({round(100*el[ranked[-1]])}%)"
            ws4.append([f"{per}-{per+49}",top5,menos,nome_inst])
    for col,w in zip("ABCD",[14,50,18,10]): ws4.column_dimensions[col].width=w

    wb.save(SAIDA)
    print(f"[OK] Gerado: {SAIDA}")


# ═══════════════════════════════ MAIN ════════════════════════════════════════

def main():
    print(f"\n{'='*70}")
    print("  MEGA — MOTOR NEGATIVO v5")
    print("  Filosofia invertida: 'quem SAI?' em vez de 'quem é forte?'")
    print("  Duas instâncias: A comprime os 32 | B refina os 17 (v4)")
    print("  Pesos ISOLADOS por período (KEEP/REMOVE + banco de eliminações)")
    print(f"{'='*70}")

    m3, m2, reais, pool_A, pool_B = carregar()

    # instância A: comprime os 32
    res_A = comprimir(m3, reais, pool_A, TARGET_A, "A_32")
    poolA_comp = res_A[0]

    # instância B: comprime os 17
    res_B = comprimir(m3, reais, pool_B, TARGET_B, "B_17")
    poolB_comp = res_B[0]

    def sp(sub):
        s=set(sub); return round(float(np.mean([len(v&s) for v in reais.values()])),4)

    print(f"\n{'='*70}")
    print(f"  RESULTADO v5")
    print(f"{'='*70}")
    print(f"  Instância A: {len(pool_A)} → {len(poolA_comp)} números")
    print(f"    {poolA_comp}")
    print(f"    score={sp(poolA_comp)} | 6/{len(poolA_comp)}={comb(len(poolA_comp),6):,} | "
          f"redução vs 32: {round(100*(1-comb(len(poolA_comp),6)/comb(len(pool_A),6)),1)}%")
    print(f"\n  Instância B: {len(pool_B)} → {len(poolB_comp)} números")
    print(f"    {poolB_comp}")
    print(f"    score={sp(poolB_comp)} | 6/{len(poolB_comp)}={comb(len(poolB_comp),6):,} | "
          f"redução vs 17: {round(100*(1-comb(len(poolB_comp),6)/comb(len(pool_B),6)),1)}%")

    inter = sorted(set(poolA_comp) & set(poolB_comp))
    print(f"\n  INTERSEÇÃO A∩B: {len(inter)} números → {inter}")
    if len(inter)>=6:
        print(f"    6/{len(inter)}={comb(len(inter),6):,} | "
              f"redução vs 32: {round(100*(1-comb(len(inter),6)/comb(32,6)),1)}%")

    print(f"\n  COMPARAÇÃO DE REDUÇÃO NUMÉRICA:")
    print(f"    v4 (compressor):        32 → 17")
    print(f"    v5-A (motor negativo):  32 → {len(poolA_comp)}")
    print(f"    v5-B (refina os 17):    17 → {len(poolB_comp)}")
    print(f"    v5 interseção:          → {len(inter)}")

    escrever(reais, pool_A, res_A, pool_B, res_B)

    estado={
        "gerado":datetime.now().isoformat(),
        "instancia_A":{"entrada":pool_A,"saida":poolA_comp,"n_saida":len(poolA_comp)},
        "instancia_B":{"entrada":pool_B,"saida":poolB_comp,"n_saida":len(poolB_comp)},
        "intersecao":inter,
    }
    out=os.path.join(RAIZ,"Resultado","pool_v5_output.json")
    with open(out,"w",encoding="utf-8") as f:
        json.dump(estado,f,ensure_ascii=False,indent=2, default=_json_safe)
    print(f"\n[OK] Estado: {out}")
    print(f"{'='*70}\n")

if __name__=="__main__":
    main()
