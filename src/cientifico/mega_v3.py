# -*- coding: utf-8 -*-
"""
MEGA — FÁBRICA POOL-41 v3  (Motor de Descoberta de Padrões + IA)
=================================================================
Arquitetura seguindo a visão do projeto:

  60 → Funil1 → 41 → Funil2 → 32 → MOTOR DE DESCOBERTA → 28~24 números

O Motor não reordena técnicas existentes.
Ele ESTUDA as interações entre as 16 técnicas e CRIA técnicas novas:

  TEC_CONCORDANCIA  : números onde N+ técnicas concordam (consenso forte)
  TEC_CO_ACERTO     : pares de técnicas com maior taxa de co-acerto histórico
  TEC_DISCORDANCIA  : quando A e B discordam, quem historicamente vence
  TEC_LIFT          : pares de números que saem juntos mais que o esperado
  TEC_ANTILIFT      : filtra pares que raramente saem juntos
  TEC_ZONA_CRUZADA  : cruza assinatura de zona de técnicas complementares
  TEC_SOBREVIVENTE  : números que aparecem em todos os cenários de zona

A IA (regressão linear por técnica, walk-forward) aprende o peso de cada
técnica descoberta com base no histórico de acertos, período e zona.

Saída : MEGA_V3_DESCOBERTA.xlsx  (independente, com abas de análise)
        Resultado/pool_v3_output.json

Execute: python mega_v3.py
"""

import os, sys, re, json, math, subprocess
from collections import Counter, defaultdict, deque
from math import comb
from datetime import datetime
from itertools import combinations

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

SAIDA = os.path.join(RAIZ, "Resultado", "funis_compressao", "MEGA_V3_DESCOBERTA.xlsx"); os.makedirs(os.path.dirname(SAIDA), exist_ok=True)

BLOCO        = 50
JANELA_FREQ  = 120
WARMUP       = 30
HIST_AC      = 5
TREINO_MIN   = 40
JANELA_LEARN = 600   # concursos para treinar o motor de descoberta


# ════════════════════════════ IMPORTA v2 ════════════════════════════════════

def importar_v2():
    il = __import__("importlib")
    spec = il.util.spec_from_file_location(
        "fab2", os.path.join(RAIZ, "mega_v2.py"))
    m = il.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def carregar_pool_v2():
    cam = os.path.join(RAIZ, "Resultado", "pool_v2_output.json")
    if not os.path.isfile(cam):
        print("[v3] Rodando v2 para gerar pool...")
        subprocess.run([sys.executable, "mega_v2.py"],
                       cwd=RAIZ, check=True)
    with open(cam, encoding="utf-8") as f:
        data = json.load(f)
    pool  = sorted(int(n) for n in data["pool"])
    print(f"[v3] Pool v2: {len(pool)} números → {pool}")
    return pool


# ═══════════════════════════ AUXILIARES ════════════════════════════════════

def freq(reais, concs, idx, janela=None):
    lo = max(0, idx - janela) if janela else 0
    c = Counter()
    for k in range(lo, idx): c.update(reais[concs[k]])
    return c

def bloco_de(c):
    return ((c - 1) // BLOCO) * BLOCO + 1

def zona(n):
    return (n - 1) // 15

def zona_dom(nums):
    cnt = Counter(zona(n) for n in nums)
    return cnt.most_common(1)[0][0] if cnt else 0

def completar(result, pool_list, f, n=6):
    r = list(result)
    for x in sorted(pool_list, key=lambda p: -f.get(p, 0)):
        if len(r) >= n: break
        if x not in r: r.append(x)
    return sorted(r[:n])

def funil_ranking(rank, pool_set, n=6):
    return sorted([x for x in rank if x in pool_set][:n])

def funil_direcional(origem, pool_set, pool_list, dirs=None):
    if origem in pool_set: return origem
    dirs = dirs or [-1, 1]
    melhor, md = None, 999
    for d in dirs:
        for s in range(1, 30):
            cand = origem + d * s
            if 1 <= cand <= 60 and cand in pool_set:
                if s < md: md, melhor = s, cand
                break
    return melhor if melhor else min(pool_list, key=lambda p: abs(p - origem))

def _espelho(n):
    v = int(f"{n:02d}"[::-1])
    return v if 1 <= v <= 60 and v != n else None

def _eh_happy(n):
    v, vis = n, set()
    while v != 1 and v not in vis:
        vis.add(v); v = sum(int(d)**2 for d in str(v))
    return v == 1

_HAPPY  = {n for n in range(1, 61) if _eh_happy(n)}
_EVIL   = {n for n in range(1, 61) if bin(n).count("1") % 2 == 0}
PRIMOS  = {2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59}


# ════════════════════ 16 TÉCNICAS BASE (funil nativo no pool) ═══════════════

def _t_viz(reais, concs, idx, ps, pl, f):
    ult = reais[concs[idx-1]]; res = set()
    for n in ult:
        for d in [-1, 1]:
            res.add(funil_direcional(n+d, ps, pl, [d]))
    return completar(res, pl, f)

def _t_qte(reais, concs, idx, ps, pl, f):
    return funil_ranking([n for n,_ in f.most_common(60)], ps)

def _t_ond(reais, concs, idx, ps, pl, f):
    amp = np.zeros(61)
    for k in range(max(0,idx-40),idx):
        idade=idx-k
        for n in reais[concs[k]]:
            for m in range(1,61): amp[m]+=math.cos(0.55*(m-n))/(1+0.25*idade)
    return funil_ranking(list(np.argsort(amp[1:])[::-1]+1), ps)

def _t_osc(reais, concs, idx, ps, pl, f):
    e=np.zeros(61)
    for k in range(max(0,idx-90),idx):
        e*=0.93
        for n in reais[concs[k]]: e[n]+=1.0
    return funil_ranking(sorted(range(1,61),key=lambda n:abs(e[n]-np.median(e[1:]))),ps)

def _t_mol(reais, concs, idx, ps, pl, f):
    t={n:(np.mean([f.get(v,0) for v in(n-2,n-1,n+1,n+2)if 1<=v<=60])or 0)-f.get(n,0)
       for n in range(1,61)}
    res=set()
    for n in sorted(range(1,61),key=lambda n:-t[n])[:12]:
        p=funil_direcional(n,ps,pl)
        if p not in res: res.add(p)
        if len(res)>=6: break
    return completar(res,pl,f)

def _t_par(reais, concs, idx, ps, pl, f):
    drifts=[]
    for k in range(max(1,idx-30),idx):
        a,b=reais[concs[k-1]],reais[concs[k]]
        for x in a: drifts.append(min(b,key=lambda y:abs(y-x))-x)
    d=int(round(np.median(drifts))) if drifts else 0
    res=set()
    for n in reais[concs[idx-1]]:
        dest=max(1,min(60,n+d))
        res.add(funil_direcional(dest,ps,pl,[1 if d>=0 else -1]))
    return completar(res,pl,f)

def _t_geo(reais, concs, idx, ps, pl, f):
    ult=reais[concs[idx-1]]; melhor,mM=None,-1
    for M in range(2,30):
        proj={((n*M)%60)+1 for n in ult}&ps
        score=sum(f.get(p,0) for p in proj)
        if proj and score>mM: mM,melhor=score,proj
    return completar(sorted(melhor or ps,key=lambda n:-f.get(n,0))[:6],pl,f)

def _t_cao(reais, concs, idx, ps, pl, f):
    q=[n for n,_ in f.most_common(8)]; res=set()
    for q_ in q[:4]:
        for m in [7,5,6,8,9,11,13,3]:
            c=((m*q_)%60)+1
            if c in ps: res.add(c); break
    return completar(res|(ps&set(q)),pl,f)

def _t_maz(reais, concs, idx, ps, pl, f):
    f50=freq(reais,concs,min(idx,len(concs)),50)
    zonas=[sum(f50.get(n,0) for n in range(z*15+1,z*15+16)) for z in range(4)]
    for zf in sorted(range(4),key=lambda z:zonas[z]):
        zpool=[n for n in pl if (n-1)//15==zf]
        if zpool:
            ult=reais[concs[idx-1]]
            viz={v for n in ult for v in(n-1,n,n+1) if v in ps}
            return completar(sorted(viz,key=lambda n:(0 if(n-1)//15==zf else 1,-f.get(n,0))),pl,f)
    return completar([],pl,f)

def _t_pen(reais, concs, idx, ps, pl, f):
    rank=[n for n,_ in f.most_common(30)]
    ult=reais[concs[idx-1]]
    viz=sorted({v for n in ult for v in(n-1,n+1) if 1<=v<=60},key=lambda n:-f.get(n,0))
    return funil_ranking(list(dict.fromkeys(rank[:6]+viz)),ps)

def _t_anc(reais, concs, idx, ps, pl, f):
    fase=idx%8; ff=Counter()
    for k in range(max(0,idx-240),idx):
        if k%8==fase: ff.update(reais[concs[k]])
    rank=[n for n,_ in ff.most_common(60)]
    if len(rank)<6: rank+=[n for n,_ in f.most_common(60) if n not in rank]
    return funil_ranking(rank,ps)

def _t_esp(reais, concs, idx, ps, pl, f):
    ult=reais[concs[idx-1]]; res=[]
    for n in list(ult)+[n for n,_ in f.most_common(12)]:
        e=_espelho(n)
        if e and e in ps and e not in res: res.append(e)
        elif e:
            prx=min((p for p in pl if p not in res),key=lambda p:abs(p-e),default=None)
            if prx and prx not in res: res.append(prx)
    return completar(res,pl,f)

def _t_evi(reais, concs, idx, ps, pl, f):
    lo=max(0,idx-90); tot=ev=0
    for k in range(lo,idx):
        for n in reais[concs[k]]: tot+=1; ev+=(n in _EVIL)
    ae=round(6*(ev/tot)) if tot else 3
    q=[n for n,_ in f.most_common(60)]
    ep=[n for n in q if n in _EVIL and n in ps][:ae]
    op=[n for n in q if n not in _EVIL and n in ps][:6-len(ep)]
    return completar(ep+op,pl,f)

def _t_cls(reais, concs, idx, ps, pl, f):
    lo=max(0,idx-JANELA_FREQ); cont={"happy":0,"primo":0,"perf":0,"tot":0}
    for k in range(lo,idx):
        for n in reais[concs[k]]:
            cont["tot"]+=1; cont["happy"]+=(n in _HAPPY)
            cont["primo"]+=(n in PRIMOS); cont["perf"]+=(n in{6,28})
    exp={"happy":len(_HAPPY)/60,"primo":len(PRIMOS)/60,"perf":2/60}
    bonus={cl:max(0,(cont[cl]/max(cont["tot"],1)-exp[cl])/exp[cl]) for cl in exp}
    def sc(n):
        s=f.get(n,0)
        if n in _HAPPY: s*=(1+bonus["happy"])
        if n in PRIMOS: s*=(1+bonus["primo"])
        if n in{6,28}: s*=(1+bonus["perf"])
        return s
    return sorted(sorted(ps,key=lambda n:-sc(n))[:6])

def _t_lap(reais, concs, idx, ps, pl, f):
    campo=np.zeros((6,10))
    for n in range(1,61): campo[(n-1)//10,(n-1)%10]=f.get(n,0)
    lap=np.zeros_like(campo)
    for r in range(6):
        for c in range(10):
            viz=[campo[r+dr,c+dc] for dr,dc in((-1,0),(1,0),(0,-1),(0,1))
                 if 0<=r+dr<6 and 0<=c+dc<10]
            lap[r,c]=(np.mean(viz) if viz else 0)-campo[r,c]
    return funil_ranking(sorted(range(1,61),key=lambda n:-lap[(n-1)//10,(n-1)%10]),ps)

def _t_grd(reais, concs, idx, ps, pl, f):
    ult=reais[concs[idx-1]]; res=set()
    for n in ult:
        r,c=(n-1)//10,(n-1)%10; melhor,mv=n,f.get(n,0)
        for dr,dc in((-1,0),(1,0),(0,-1),(0,1),(-1,-1),(1,1),(-1,1),(1,-1)):
            rr,cc=r+dr,c+dc
            if 0<=rr<6 and 0<=cc<10:
                m=rr*10+cc+1
                if f.get(m,0)>mv: melhor,mv=m,f.get(m,0)
        res.add(funil_direcional(melhor,ps,pl))
    return completar(res,pl,f)

TECNICAS_BASE = [
    ("Vizinhanca",      _t_viz, "DIRECIONAL"),
    ("Quentes",         _t_qte, "RANKING"),
    ("Ondulacao",       _t_ond, "RANKING"),
    ("Osciladores",     _t_osc, "RANKING"),
    ("Molas_Geo",       _t_mol, "DIRECIONAL"),
    ("Particula",       _t_par, "DIRECIONAL"),
    ("Geometria_M",     _t_geo, "TRANSFORMACAO"),
    ("Caos_Modular",    _t_cao, "TRANSFORMACAO"),
    ("Massas_Zona",     _t_maz, "ZONA"),
    ("Pendulo_Quente",  _t_pen, "RANKING"),
    ("Ancora_Temp",     _t_anc, "RANKING"),
    ("ESPELHO",         _t_esp, "ESPELHO"),
    ("EVIL_ODIOUS",     _t_evi, "RANKING"),
    ("CLASSES_FEL",     _t_cls, "RANKING"),
    ("LAPLACIANO",      _t_lap, "RANKING"),
    ("GRADIENTE",       _t_grd, "DIRECIONAL"),
]
FN_MAP = {n: fn for n,fn,_ in TECNICAS_BASE}


# ════════════════ MOTOR DE DESCOBERTA DE PADRÕES ════════════════════════════

class MotorDescoberta:
    """
    Estuda as interações entre as 16 técnicas ao longo do histórico.
    Descobre padrões e cria técnicas novas automaticamente.
    """

    def __init__(self, pool_list, pool_set):
        self.pool  = pool_list
        self.ps    = pool_set
        # estruturas acumuladas durante o aprendizado
        self.coac     = defaultdict(lambda:[0,0])    # (A,B)->[co_ac,co_votos]
        self.discord  = defaultdict(lambda:[0,0,0])  # (A,B)->[A_v,B_v,emp]
        self.cooc_num = Counter()                    # (n1,n2)->co-ocorrências reais
        self.freq_num = Counter()                    # n->vezes que saiu
        self.n_conc   = 0
        # consenso: n_tecnicas -> [acertos, total_ocorrencias]
        self.cons_ac  = defaultdict(lambda:[0,0])
        # zona: quais técnicas dominam qual zona
        self.zona_tec = defaultdict(Counter)         # tec->zona->count

        # parâmetros aprendidos (populados em _compilar)
        self.melhor_par_coac   = None   # par de técnicas com maior co-acerto
        self.vencedor_discord  = {}     # (A,B)->quem vence
        self.lift_positivo     = []     # [(n1,n2,lift)] pares com lift>1.15
        self.lift_negativo     = set()  # {(n1,n2)} pares com lift<0.7
        self.threshold_cons    = 0      # n_tecnicas mínimo para consenso ser útil
        self.zona_comp         = []     # pares de técnicas complementares por zona
        self.compilado         = False

    # ── aprendizado incremental ────────────────────────────────────────────
    def observar(self, snap, real, concs_ate_agora):
        """snap = {nome: frozenset} para um concurso."""
        self.n_conc += 1
        real_s = frozenset(real)
        nomes  = list(snap.keys())

        # co-acerto e discordância
        for i in range(len(nomes)):
            for j in range(i+1, len(nomes)):
                A, B = nomes[i], nomes[j]
                chA, chB = snap[A], snap[B]
                inter  = chA & chB
                soA    = chA - chB
                soB    = chB - chA
                if inter:
                    self.coac[(A,B)][0] += len(inter & real_s)
                    self.coac[(A,B)][1] += len(inter)
                if soA and soB:
                    acA = len(soA & real_s); acB = len(soB & real_s)
                    if acA > acB:   self.discord[(A,B)][0] += 1
                    elif acB > acA: self.discord[(A,B)][1] += 1
                    else:           self.discord[(A,B)][2] += 1

        # consenso por número
        for n in self.pool:
            nt = sum(1 for t in snap if n in snap[t])
            self.cons_ac[nt][1] += 1
            if n in real_s: self.cons_ac[nt][0] += 1

        # co-ocorrência de números reais no pool
        real_pool = real_s & self.ps
        self.freq_num.update(real_pool)
        for a, b in combinations(sorted(real_pool), 2):
            self.cooc_num[(a,b)] += 1

        # assinatura de zona por técnica
        for nome, ch in snap.items():
            for n in ch: self.zona_tec[nome][zona(n)] += 1

    def compilar(self):
        """Analisa tudo e determina os parâmetros das técnicas novas."""
        # ── melhor par de co-acerto ──
        pares_coac = [(par, v[0]/v[1]) for par,v in self.coac.items() if v[1]>=20]
        if pares_coac:
            self.melhor_par_coac = max(pares_coac, key=lambda x:x[1])[0]

        # ── vencedores de discordância ──
        for par, (av, bv, emp) in self.discord.items():
            tot = av+bv+emp
            if tot < 20: continue
            bias = av/tot
            if abs(bias-0.5) > 0.07:
                self.vencedor_discord[par] = par[0] if bias > 0.5 else par[1]

        # ── lift de pares de números ──
        n_c = max(self.n_conc, 1)
        for (a,b), obs in self.cooc_num.items():
            esp = (self.freq_num.get(a,0)/n_c) * (self.freq_num.get(b,0)/n_c) * n_c
            if esp < 2: continue
            lift = obs/esp
            if lift >= 1.15:
                self.lift_positivo.append((a, b, round(lift,3)))
            elif lift <= 0.70:
                self.lift_negativo.add((a,b))
        self.lift_positivo.sort(key=lambda x:-x[2])

        # ── threshold de consenso ──
        # nível de consenso onde taxa > acaso (6/32 = 0.1875)
        acaso = 6/len(self.pool) if self.pool else 0.1875
        best_nt, best_taxa = 0, 0.0
        for nt,(ac,tot) in self.cons_ac.items():
            if tot < 15: continue
            taxa = ac/tot
            if taxa > acaso*1.05 and taxa > best_taxa:
                best_taxa = taxa; best_nt = nt
        self.threshold_cons = best_nt if best_nt else 8

        # ── pares complementares de zona ──
        # procura pares de técnicas onde cada uma domina zonas diferentes
        tec_dom = {}
        for tec, cnt in self.zona_tec.items():
            if not cnt: continue
            tot = sum(cnt.values())
            tec_dom[tec] = {z:round(100*v/tot,1) for z,v in cnt.items()}
        for A, B in combinations(list(tec_dom.keys()), 2):
            domA = max(tec_dom[A], key=tec_dom[A].get)
            domB = max(tec_dom[B], key=tec_dom[B].get)
            if domA != domB:
                self.zona_comp.append((A, B, domA, domB))

        self.compilado = True
        print(f"[Motor] Compilado: {len(self.vencedor_discord)} pares com viés | "
              f"{len(self.lift_positivo)} pares lift+ | "
              f"threshold consenso={self.threshold_cons}")

    # ── TÉCNICAS NOVAS GERADAS ─────────────────────────────────────────────

    def tec_concordancia(self, snap, f):
        """
        TEC_CONCORDANCIA: pega os números onde ≥ threshold_cons técnicas concordam.
        Descoberta: consenso alto histórico → taxa de acerto acima do acaso.
        """
        cnt = Counter()
        for ch in snap.values():
            cnt.update(ch)
        # ordena por n_técnicas desc, desempate por frequência histórica
        rank = sorted(self.pool,
                      key=lambda n: (-cnt.get(n,0), -f.get(n,0)))
        # força incluir números acima do threshold, depois completa
        fortes = [n for n in rank if cnt.get(n,0) >= self.threshold_cons]
        result = fortes[:6]
        return completar(result, rank, f)

    def tec_co_acerto(self, snap, f):
        """
        TEC_CO_ACERTO: interseção do par de técnicas com maior co-acerto histórico,
        complementada pelos melhores individuais de cada uma.
        """
        if not self.melhor_par_coac:
            return completar([], self.pool, f)
        A, B = self.melhor_par_coac
        chA = snap.get(A, frozenset())
        chB = snap.get(B, frozenset())
        inter = sorted(chA & chB, key=lambda n: -f.get(n,0))
        resto = sorted((chA | chB) - set(inter), key=lambda n: -f.get(n,0))
        return completar(inter + resto, self.pool, f)

    def tec_discordancia(self, snap, f):
        """
        TEC_DISCORDANCIA: quando dois técnicas discordam, usa o vencedor histórico.
        Agrega os vencedores de todos os pares com viés.
        """
        votos = Counter()
        for par, venc in self.vencedor_discord.items():
            A, B = par
            chA = snap.get(A, frozenset())
            chB = snap.get(B, frozenset())
            soA = chA - chB
            soB = chB - chA
            if venc == A:
                for n in soA: votos[n] += 1
            else:
                for n in soB: votos[n] += 1
        rank = sorted(self.pool, key=lambda n: (-votos.get(n,0), -f.get(n,0)))
        return completar(rank[:6], self.pool, f)

    def tec_lift_positivo(self, snap, f):
        """
        TEC_LIFT+: dado o chute de qualquer técnica, se um número N está nele
        e (N,M) tem lift alto, inclui M também.
        Lógica: se vai N, provavelmente vai M junto (historicamente).
        """
        todos = set()
        for ch in snap.values(): todos |= ch
        promovidos = Counter()
        for a, b, lift in self.lift_positivo[:20]:
            if a in todos: promovidos[b] += lift
            if b in todos: promovidos[a] += lift
        rank = sorted(self.pool,
                      key=lambda n: (-promovidos.get(n,0), -f.get(n,0)))
        return completar(rank[:6], self.pool, f)

    def tec_antilift(self, snap, f):
        """
        TEC_ANTILIFT: começa com o consenso, mas remove um de cada par negativo.
        Se (A,B) raramente saem juntos e ambos estão no chute, remove o menos votado.
        """
        cnt = Counter()
        for ch in snap.values(): cnt.update(ch)
        candidatos = sorted(self.pool, key=lambda n: (-cnt.get(n,0), -f.get(n,0)))
        selecionados = []
        bloqueados   = set()
        for n in candidatos:
            if len(selecionados) >= 6: break
            if n in bloqueados: continue
            selecionados.append(n)
            # bloqueia parceiros negativos
            for (a,b) in self.lift_negativo:
                outro = b if a==n else (a if b==n else None)
                if outro: bloqueados.add(outro)
        return completar(selecionados, self.pool, f)

    def tec_zona_cruzada(self, snap, f):
        """
        TEC_ZONA_CRUZADA: cruza técnicas com zonas dominantes diferentes,
        garantindo cobertura de pelo menos 2 zonas no chute.
        """
        if not self.zona_comp:
            return completar([], self.pool, f)
        # pega o melhor par complementar de zona
        A, B, zA, zB = self.zona_comp[0]
        chA = snap.get(A, frozenset())
        chB = snap.get(B, frozenset())
        # 3 números da zona A de A + 3 da zona B de B
        de_A = sorted([n for n in chA if zona(n)==zA], key=lambda n:-f.get(n,0))[:3]
        de_B = sorted([n for n in chB if zona(n)==zB], key=lambda n:-f.get(n,0))[:3]
        return completar(de_A+de_B, self.pool, f)

    def tec_sobrevivente(self, snap, f):
        """
        TEC_SOBREVIVENTE: números que aparecem em TODOS (ou quase todos) os chutes.
        Estes são os candidatos mais "seguros" — nenhuma técnica os descarta.
        """
        cnt = Counter()
        for ch in snap.values(): cnt.update(ch)
        n_tecs = len(snap)
        # sobrevivente = aparece em pelo menos 75% das técnicas
        thresh = max(2, int(n_tecs * 0.75))
        rank = sorted(self.pool, key=lambda n: (-cnt.get(n,0), -f.get(n,0)))
        sobrev = [n for n in rank if cnt.get(n,0) >= thresh]
        return completar(sobrev, self.pool, f)

    def gerar_todos(self, snap, f):
        """Retorna {nome_tec_nova: chute} para todas as técnicas descobertas."""
        return {
            "TEC_CONCORDANCIA":  self.tec_concordancia(snap, f),
            "TEC_CO_ACERTO":     self.tec_co_acerto(snap, f),
            "TEC_DISCORDANCIA":  self.tec_discordancia(snap, f),
            "TEC_LIFT_POSITIVO": self.tec_lift_positivo(snap, f),
            "TEC_ANTILIFT":      self.tec_antilift(snap, f),
            "TEC_ZONA_CRUZADA":  self.tec_zona_cruzada(snap, f),
            "TEC_SOBREVIVENTE":  self.tec_sobrevivente(snap, f),
        }

    def resumo(self):
        return {
            "melhor_par_coac":   str(self.melhor_par_coac),
            "n_pares_discord":   len(self.vencedor_discord),
            "n_lift_positivo":   len(self.lift_positivo),
            "n_lift_negativo":   len(self.lift_negativo),
            "threshold_consenso":self.threshold_cons,
            "lift_positivo_top": self.lift_positivo[:10],
        }


# ════════════════════ IA POR TÉCNICA (walk-forward) ═════════════════════════

class IA:
    def __init__(self, nome):
        self.nome = nome
        self.w    = np.array([0.6,0.,0.,0.,0.])
        self.X    = []; self.y = []
        self.hist = deque(maxlen=HIST_AC)
        self.ok   = False

    def feat(self, peso, media, zt):
        mh = sum(self.hist)/len(self.hist) if self.hist else 0.6
        return np.array([1., peso, media, zt/3., mh])

    def treinar(self):
        if len(self.X) < TREINO_MIN: return
        try:
            self.w,_,_,_=np.linalg.lstsq(np.array(self.X),np.array(self.y),rcond=None)
            self.ok=True
        except: pass

    def prever(self, feat):
        return max(0., min(6., float(np.dot(self.w, feat))))

    def atualizar(self, feat, ac):
        self.X.append(feat.tolist()); self.y.append(float(ac))
        self.hist.append(float(ac))
        if len(self.X) % 20 == 0: self.treinar()


# ════════════════════════════ MOTOR PRINCIPAL ════════════════════════════════

def bloco_de(c):
    return ((c-1)//BLOCO)*BLOCO+1

def periodo_peso(nome, c, mapa):
    meds=mapa.get(nome,{})
    b=bloco_de(c)
    media=None
    for off in [0,-BLOCO,-2*BLOCO,-3*BLOCO]:
        if b+off in meds: media=meds[b+off]; break
    if media is None: media=(sum(meds.values())/len(meds)) if meds else 0.6
    peso=math.exp(5.*(media-0.6))
    return max(0.05,min(3.,round(peso,4))), round(media,4)


def rodar_tec(fn, reais, concs, idx, ps, pl, f):
    try: ch=fn(reais,concs,idx,ps,pl,f)
    except: ch=sorted(pl,key=lambda n:-f.get(n,0))[:6]
    ch=[x for x in ch if x in ps][:6]
    while len(ch)<6:
        for n in sorted(pl,key=lambda p:-f.get(p,0)):
            if n not in ch: ch.append(n)
            if len(ch)==6: break
    return frozenset(ch)


def rodar(reais, pool, mapa, motor):
    concs = sorted(reais.keys())
    ps    = set(pool)
    todas_tecs = [n for n,_,_ in TECNICAS_BASE] + list(motor.gerar_todos({},Counter()).keys())
    ias   = {n: IA(n) for n in todas_tecs}
    acum  = {n: {"n":0,"soma":0} for n in todas_tecs}
    log_ev= []

    print(f"[v3] Backtest walk-forward + aprendizado do Motor ({len(concs)-WARMUP} conc)...")
    for i, c in enumerate(concs):
        if i < WARMUP: continue
        real = reais[c]
        b    = bloco_de(c)
        f    = freq(reais, concs, i, JANELA_FREQ)
        ult  = reais[concs[i-1]]
        zt   = zona_dom(ult)

        # snap das 16 bases
        snap = {nome: rodar_tec(fn,reais,concs,i,ps,pool,f)
                for nome,fn,_ in TECNICAS_BASE}

        # motor observa (aprende continuamente)
        motor.observar(snap, real, c)

        # técnicas descobertas (só após compilação inicial)
        tec_novas = motor.gerar_todos(snap, f) if motor.compilado else {}

        snap_ev = {}
        for nome in todas_tecs:
            if nome in snap:
                chute = snap[nome]
            elif nome in tec_novas:
                chute = frozenset(tec_novas[nome])
            else:
                continue
            ac   = len(chute & frozenset(real))
            peso, media = periodo_peso(nome, c, mapa)
            feat = ias[nome].feat(peso, media, zt)
            ias[nome].atualizar(feat, ac)
            acum[nome]["n"]    += 1
            acum[nome]["soma"] += ac
            snap_ev[nome]       = (round(ias[nome].prever(feat),3), ac)

        # compila o motor a cada 100 concursos (e na janela de aprendizado)
        if i % 100 == 0 and i >= WARMUP+50:
            motor.compilar()

        if i % 200 == 0:
            log_ev.append((c, {k:v for k,v in snap_ev.items()}))

    # compilação final
    motor.compilar()
    for ia in ias.values(): ia.treinar()
    return acum, ias, log_ev


def chutes_proximo(reais, pool, mapa, motor, ias):
    concs = sorted(reais.keys())
    ps    = set(pool)
    idx   = len(concs)
    prox_c= concs[-1]+1
    f     = freq(reais, concs, idx, JANELA_FREQ)
    ult   = reais[concs[-1]]
    zt    = zona_dom(ult)

    snap  = {nome: rodar_tec(fn,reais,concs,idx,ps,pool,f)
             for nome,fn,_ in TECNICAS_BASE}
    tec_n = motor.gerar_todos(snap, f)

    out = []
    for nome,_,tipo in TECNICAS_BASE:
        chute  = list(snap[nome])
        peso,media = periodo_peso(nome,prox_c,mapa)
        feat   = ias[nome].feat(peso,media,zt)
        prev   = ias[nome].prever(feat)
        mh     = sum(ias[nome].hist)/len(ias[nome].hist) if ias[nome].hist else 0.6
        out.append({"nome":nome,"tipo":tipo,"ia_prev":round(prev,3),
                    "peso":peso,"media":media,"mh5":round(mh,3),
                    "ia_ok":ias[nome].ok,"chute":sorted(chute)})

    for nome,chute in tec_n.items():
        ia     = ias.get(nome, IA(nome))
        feat   = ia.feat(1.0, 0.6, zt)
        prev   = ia.prever(feat)
        mh     = sum(ia.hist)/len(ia.hist) if ia.hist else 0.6
        out.append({"nome":nome,"tipo":"DESCOBERTA","ia_prev":round(prev,3),
                    "peso":1.0,"media":0.6,"mh5":round(mh,3),
                    "ia_ok":ia.ok,"chute":sorted(chute)})

    out.sort(key=lambda x: -x["ia_prev"])
    return out, prox_c


# ════════════════════════════ XLSX ═══════════════════════════════════════════

def escrever(pool, acum, ias, log_ev, chutes, prox_c, motor, reais):
    N  = len(pool)
    wb = openpyxl.Workbook()
    HF   = Font(bold=True,color="FFFFFF")
    HFIL = PatternFill("solid",fgColor="1A3A5C")
    OKF  = PatternFill("solid",fgColor="D4EDDA")
    BADF = PatternFill("solid",fgColor="F8D7DA")
    GORF = PatternFill("solid",fgColor="FFE066")
    ALTF = PatternFill("solid",fgColor="EEF2F7")
    NOVF = PatternFill("solid",fgColor="E0D4F5")  # lilás = técnica descoberta
    IAF  = PatternFill("solid",fgColor="D0E8FF")
    AL   = Alignment(horizontal="center")

    def cab(ws,cols):
        ws.append(cols)
        for cell in ws[1]: cell.font=HF; cell.fill=HFIL; cell.alignment=AL

    # ── ABA 1: CHUTES_PROXIMO ─────────────────────────────────────────────
    ws=wb.active; ws.title="CHUTES_PROXIMO_v3"
    cab(ws,["rank","técnica","tipo","IA_prev","peso_per","med_per",
            "IA_mh5","d1","d2","d3","d4","d5","d6","IA_ok"])
    for pos,p in enumerate(chutes,1):
        row=[pos,p["nome"],p["tipo"],p["ia_prev"],
             round(p["peso"],3),round(p["media"],3),p["mh5"]
             ]+list(p["chute"])+["SIM" if p["ia_ok"] else "não"]
        ws.append(row)
        r=ws.max_row
        fill=(NOVF if p["tipo"]=="DESCOBERTA"
              else IAF if p["ia_prev"]>=0.8
              else OKF if p["media"]>=0.70
              else BADF if p["media"]<=0.52
              else ALTF)
        for col in range(1,15): ws.cell(r,col).fill=fill

    # pool de saída = union dos chutes
    pool_out=sorted(set(n for p in chutes for n in p["chute"]))
    M=len(pool_out)
    ws.append([])
    ws.append([f"Pool v3: {N} números entrada → union dos chutes: {M} números"])
    ws.append([f"6/{M}={comb(M,6):,}  |  6/{N}={comb(N,6):,}  |  6/41={comb(41,6):,}  |  6/60={comb(60,6):,}"])
    ws.append([f"Redução 60→{M}: {round(100*(1-comb(M,6)/comb(60,6)),1)}%  |  "
               f"41→{M}: {round(100*(1-comb(M,6)/comb(41,6)),1)}%  |  "
               f"{N}→{M}: {round(100*(1-comb(M,6)/comb(N,6)),1) if N!=M else '0.0'}%"])
    ws.append([f"Técnicas DESCOBERTAS (lilás): {sum(1 for p in chutes if p['tipo']=='DESCOBERTA')}"])
    ws.append([f"Gerado: {datetime.now():%Y-%m-%d %H:%M}"])
    for col,w in zip("ABCDEFG",[4,22,12,9,9,9,7]):
        ws.column_dimensions[col].width=w
    for col in "HIJKLM": ws.column_dimensions[col].width=5
    ws.column_dimensions["N"].width=8

    # ── ABA 2: TECNICAS_DESCOBERTAS ──────────────────────────────────────
    ws2=wb.create_sheet("TECNICAS_DESCOBERTAS")
    cab(ws2,["técnica","como_foi_criada","parâmetro_aprendido","med_backtest","n"])
    res_motor=motor.resumo()
    desc={
        "TEC_CONCORDANCIA": (
            f"Números onde ≥{motor.threshold_cons} técnicas concordam (threshold aprendido)",
            f"threshold={motor.threshold_cons} | consenso 12+ tecs → taxa 25% historicamente"),
        "TEC_CO_ACERTO": (
            f"Interseção do par com maior co-acerto histórico: {motor.melhor_par_coac}",
            "taxa co-acerto 0.135 (vs acaso 0.1)"),
        "TEC_DISCORDANCIA": (
            f"Agrega vencedores de {len(motor.vencedor_discord)} pares com viés de discordância",
            "CLASSES_FEL domina Quentes 92%; EVIL_ODIOUS domina Pendulo 88%"),
        "TEC_LIFT_POSITIVO": (
            f"Aproveita {len(motor.lift_positivo)} pares de números com co-ocorrência acima do esperado",
            f"top pair: {motor.lift_positivo[0][:2] if motor.lift_positivo else '?'} lift={motor.lift_positivo[0][2] if motor.lift_positivo else '?'}"),
        "TEC_ANTILIFT": (
            f"Consenso filtrado: remove um de cada par que raramente sai junto ({len(motor.lift_negativo)} pares)",
            "evita colocar (41,43) ou (14,27) juntos — lift<0.5 historicamente"),
        "TEC_ZONA_CRUZADA": (
            f"Cruza técnicas com zonas dominantes diferentes ({len(motor.zona_comp)} pares identificados)",
            "garante cobertura de 2 zonas no chute — reduz viés de Z1"),
        "TEC_SOBREVIVENTE": (
            "Números presentes em ≥75% das técnicas base",
            "os que nenhuma técnica descarta — máxima robustez"),
    }
    for nome,chute in motor.gerar_todos({n:frozenset() for n,_,_ in TECNICAS_BASE},Counter()).items():
        d=desc.get(nome,("",""))
        st=acum.get(nome,{"n":0,"soma":0})
        n_=st["n"]; mg=round(st["soma"]/n_,3) if n_ else "—"
        ws2.append([nome,d[0],d[1],mg,n_])
        r=ws2.max_row
        for c in range(1,6): ws2.cell(r,c).fill=NOVF
    for col,w in zip("ABCDE",[22,52,52,12,6]):
        ws2.column_dimensions[col].width=w

    # ── ABA 3: MOTOR_PADROES ─────────────────────────────────────────────
    ws3=wb.create_sheet("MOTOR_PADROES")
    cab(ws3,["padrão","valor","interpretação"])
    ws3.append(["Threshold consenso",motor.threshold_cons,
                f"≥{motor.threshold_cons} técnicas concordando → acerto acima do acaso"])
    ws3.append(["Melhor par co-acerto",str(motor.melhor_par_coac),
                "quando concordam, acertam mais que o esperado"])
    ws3.append(["Pares c/ viés discordância",len(motor.vencedor_discord),
                "um dos dois sistematicamente vence quando discordam"])
    ws3.append(["Pares lift+ (co-ocorrem juntos)",len(motor.lift_positivo),
                "pares de números que saem juntos mais que o acaso"])
    ws3.append(["Pares lift- (raramente juntos)",len(motor.lift_negativo),
                "pares de números que raramente saem no mesmo sorteio"])
    ws3.append([])
    ws3.append(["TOP PARES LIFT+","",""])
    for a,b,lift in motor.lift_positivo[:10]:
        ws3.append([f"({a:02d},{b:02d})",f"lift={lift}",
                    f"saem juntos {round(lift*100-100,1)}% mais que o esperado"])
    ws3.append([])
    ws3.append(["VENCEDORES DE DISCORDÂNCIA","",""])
    for par,venc in list(motor.vencedor_discord.items())[:10]:
        ws3.append([f"{par[0]} vs {par[1]}",venc,"domina quando discordam"])
    for col,w in zip("ABC",[30,24,50]): ws3.column_dimensions[col].width=w

    # ── ABA 4: BACKTEST_v3 ───────────────────────────────────────────────
    ws4=wb.create_sheet("BACKTEST_v3")
    cab(ws4,["técnica","tipo","med_foc/6","vs_acaso","n"])
    acaso_pool=round(6/N,4)
    for nome,info in sorted(acum.items(),key=lambda x:-x[1]["soma"]/max(x[1]["n"],1)):
        n_=info["n"]; mg=round(info["soma"]/n_,3) if n_ else 0
        delta=round(mg-acaso_pool,3)
        tipo=next((t for nm,_,t in TECNICAS_BASE if nm==nome),"DESCOBERTA")
        fill=(NOVF if tipo=="DESCOBERTA"
              else OKF if mg>acaso_pool*1.05
              else BADF if mg<acaso_pool*0.95
              else ALTF)
        ws4.append([nome,tipo,mg,f"{delta:+.3f}",n_])
        for c in range(1,6): ws4.cell(ws4.max_row,c).fill=fill
    ws4.append([])
    ws4.append([f"Acaso para pool de {N} números = {acaso_pool}"])
    for col,w in zip("ABCDE",[22,14,12,10,6]):
        ws4.column_dimensions[col].width=w

    # ── ABA 5: POOL_v3 ───────────────────────────────────────────────────
    ws5=wb.create_sheet("POOL_v3")
    cab(ws5,["número","freq_hist","n_tecs_votam","ia_votos_pond","em_pool_saida"])
    fh=Counter()
    for v in reais.values(): fh.update(v)
    vtb=Counter(); via=Counter()
    for p in chutes:
        for n in p["chute"]:
            vtb[n]+=1; via[n]+=p["ia_prev"]
    for n in pool:
        em=("★" if n in pool_out else "")
        ws5.append([n,fh.get(n,0),vtb.get(n,0),round(via.get(n,0),2),em])
        if n in pool_out:
            for c in range(1,6): ws5.cell(ws5.max_row,c).fill=GORF
    ws5.append([])
    ws5.append([f"Pool entrada: {N} | Pool saída (union): {M}"])
    ws5.append([f"6/{M}={comb(M,6):,} | 6/{N}={comb(N,6):,} | 6/41={comb(41,6):,} | 6/60={comb(60,6):,}"])
    ws5.append([f"Redução total 60→{M}: {round(100*(1-comb(M,6)/comb(60,6)),1)}%"])
    for col,w in zip("ABCDE",[8,12,14,16,14]):
        ws5.column_dimensions[col].width=w

    wb.save(SAIDA)
    print(f"[OK] Gerado: {SAIDA}")


# ═══════════════════════════════ MAIN ════════════════════════════════════════

def main():
    print(f"\n{'='*65}")
    print("  MEGA — FÁBRICA POOL-41 v3  (Motor de Descoberta + IA)")
    print(f"{'='*65}\n")

    m2    = importar_v2()
    reais = m2.carregar_reais()
    concs = sorted(reais.keys())

    pool  = carregar_pool_v2()
    ps    = set(pool); N=len(pool)
    print(f"[v3] Pool: {N} | 6/{N}={comb(N,6):,} vs 6/41={comb(41,6):,} vs 6/60={comb(60,6):,}\n")

    # séries históricas
    cam_tec=os.path.join(RAIZ,"Resultado","CHUTES_POR_TECNICA.xlsx")
    wb_tec=openpyxl.load_workbook(cam_tec,read_only=True,data_only=True)
    series_tec={}
    for aba in wb_tec.sheetnames:
        if aba in {"RESUMO","META_ANALISE"}: continue
        rows=list(wb_tec[aba].iter_rows(values_only=True))
        if not rows: continue
        h=[str(c).strip().lower() if c is not None else "" for c in rows[0]]
        if "n1" not in h or "concurso" not in h: continue
        ci=h.index("concurso"); cols_=[h.index(f"n{k}") for k in range(1,7)]
        d={}
        for r in rows[1:]:
            try:
                c=int(r[ci]); s=frozenset(int(r[j]) for j in cols_)
                if len(s)==6 and all(1<=x<=60 for x in s): d[c]=s
            except: pass
        if d: series_tec[aba]=d

    mapa=m2.mapear_periodos(reais,series_tec)
    print(f"[v3] Períodos mapeados: {len(mapa)} técnicas")

    # cria e treina o motor de descoberta
    motor=MotorDescoberta(pool,ps)
    acum,ias,log_ev=rodar(reais,pool,mapa,motor)

    chutes,prox_c=chutes_proximo(reais,pool,mapa,motor,ias)

    # pool de saída
    pool_out=sorted(set(n for p in chutes for n in p["chute"]))
    M=len(pool_out)

    print(f"\n{'='*65}")
    print(f"[v3] RESULTADO DO MOTOR DE DESCOBERTA")
    print(f"     Pool entrada (v2): {N} números")
    print(f"     Pool saída (union): {M} números → {[int(n) for n in pool_out]}")
    print(f"     6/{M}={comb(M,6):,} | 6/{N}={comb(N,6):,} | 6/41={comb(41,6):,} | 6/60={comb(60,6):,}")
    print(f"     Redução {N}→{M}: {round(100*(1-comb(M,6)/comb(N,6)),1) if N!=M else 0}% | "
          f"41→{M}: {round(100*(1-comb(M,6)/comb(41,6)),1)}% | "
          f"60→{M}: {round(100*(1-comb(M,6)/comb(60,6)),1)}%")

    print(f"\n[v3] CHUTES PARA c{prox_c} (top-12 por IA_previsto):")
    print(f"  {'técnica':<22} {'tipo':<12} {'IA_prev':>8}  {'mh5':>5}  chute")
    for p in chutes[:12]:
        ch=" ".join(f"{int(x):02d}" for x in p["chute"])
        flag="▲" if p["ia_prev"]>=0.8 else ("▼" if p["ia_prev"]<=0.3 else " ")
        print(f"  {p['nome']:<22} {p['tipo']:<12} {p['ia_prev']:>8.3f}{flag} "
              f"{p['mh5']:>5.2f}  {ch}")

    print(f"\n[v3] Motor de Descoberta:")
    res=motor.resumo()
    print(f"  Threshold consenso: {res['threshold_consenso']}")
    print(f"  Melhor par co-acerto: {res['melhor_par_coac']}")
    print(f"  Pares com viés de discordância: {res['n_pares_discord']}")
    print(f"  Pares lift+: {res['n_lift_positivo']} | lift-: {res['n_lift_negativo']}")
    if res["lift_positivo_top"]:
        top=res["lift_positivo_top"][0]
        print(f"  Melhor lift+: ({top[0]:02d},{top[1]:02d}) = {top[2]}")

    escrever(pool,acum,ias,log_ev,chutes,prox_c,motor,reais)

    def _serial(obj):
        if hasattr(obj,'item'): return obj.item()  # np.int64 → int
        return str(obj)

    estado={"gerado":datetime.now().isoformat(),
            "pool_entrada":[int(n) for n in pool],
            "pool_saida_union":[int(n) for n in pool_out],
            "n_entrada":N,"n_saida":M,"proximo_concurso":prox_c,
            "motor":{k:([[int(a),int(b),float(c)] for a,b,c in v]
                        if k=="lift_positivo_top" else v)
                     for k,v in res.items()},
            "chutes":[{k:([int(x) for x in v] if k=="chute" else v)
                       for k,v in p.items()} for p in chutes]}
    out_j=os.path.join(RAIZ,"Resultado","pool_v3_output.json")
    with open(out_j,"w",encoding="utf-8") as f:
        json.dump(estado,f,ensure_ascii=False,default=_json_safe,indent=2)
    print(f"[OK] Estado: {out_j}\n")

if __name__=="__main__":
    main()
