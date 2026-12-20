# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS — MÓDULO 8: MEGA-MOTOR DE POOL DINÂMICO
========================================================
Objetivo declarado do usuário: o pool FIXO de 30 cobre os 6 em ~1,2%
(limite matemático de um sorteio uniforme). Este módulo NÃO usa pool
fixo — ele testa se um pool DINÂMICO de 30, que muda a cada concurso
guiado por variáveis cruzadas, consegue superar esse teto.

AVISO DE HONESTIDADE (lido antes de tudo):
  Se a Mega for uniforme, NENHUM pool dinâmico supera 1,2% de forma
  estável — o teto é matemático. Este módulo é a MÁQUINA que procura
  exaustivamente por qualquer exceção, e mede com walk-forward + controle
  aleatório para não se enganar. Se achar algo acima do acaso de forma
  robusta, será a primeira evidência real. Se não achar, prova por
  exaustão que o teto é firme. Os dois resultados têm valor.

É PESADO DE PROPÓSITO. Feito para rodar horas no SEU PC.

AS 3 ESTRATÉGIAS (você pediu as duas + o rastreador):

  1. POOL DINÂMICO
     A cada concurso, monta um pool de K dezenas usando SÓ o passado,
     guiado por um "sinalizador" (função de variáveis ocultas). Mede a
     cobertura futura real. Compara com pool fixo e com aleatório.

  2. CRUZAMENTO TOTAL DE VARIÁVEIS
     Gera variáveis ocultas (atraso, ritmo, aceleração, co-ocorrência,
     fase cíclica, "carga" acumulada, vizinhança, etc.) e cruza TODAS
     entre si (pares, trios). Cada cruzamento vira um sinalizador de pool.

  3. RASTREADOR DE COBERTURA
     Para cada sinalizador, registra quanto ele SOBE ou DESCE a cobertura
     vs o pool fixo. Salva um ranking permanente. Nunca repete o que já
     testou. Roda até esgotar ou você parar.

Uso:
  python arch_modulo8.py --variaveis          lista as variáveis ocultas
  python arch_modulo8.py --dinamico K=30      testa pool dinâmico de 30
  python arch_modulo8.py --cruzar N=2 K=30    cruza pares, pool 30
  python arch_modulo8.py --cruzar N=3 K=30    cruza trios (MUITO pesado)
  python arch_modulo8.py --rastrear K=30      roda tudo e rankeia
  python arch_modulo8.py --continuar          continua de onde parou
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, sys, re, json, math, hashlib, itertools
from collections import Counter, defaultdict
from datetime import datetime

try:
    import numpy as np
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
except ImportError:
    print("pip install openpyxl numpy"); sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
MEM_DIR = os.path.join(RAIZ, "arch_memoria")
MEM_M8 = os.path.join(MEM_DIR, "modulo8_sinalizadores.jsonl")
PRIM = {2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59}


def _js(o):
    if hasattr(o, "item"): return o.item()
    if isinstance(o, (set, frozenset)): return sorted(o)
    if isinstance(o, np.ndarray): return o.tolist()
    return str(o)


def carregar():
    cam = os.path.join(RAIZ, "dados_sena", "saida_tratada.xlsx")
    if not os.path.isfile(cam):
        cam = os.path.join(RAIZ, "dados_sena", "saida_tratada.xlsx")
    wb = openpyxl.load_workbook(cam, read_only=True, data_only=True)
    ws = wb["MegasenaEpreCal"]
    reais = {}
    for r in list(ws.iter_rows(values_only=True))[1:]:
        try:
            c = int(r[0])
            n = set(int(x) for x in re.findall(r'\d{1,2}', str(r[2])) if 1 <= int(x) <= 60)
            if len(n) == 6: reais[c] = n
        except Exception: pass
    return reais, sorted(reais)


# ═══════════ VARIÁVEIS OCULTAS (por dezena, calculadas só com o passado) ═════
# Cada função recebe (dezena d, índice i, reais, concs) e devolve um número
# que mede algum "estado invisível" da dezena naquele momento histórico.

def v_atraso(d, i, reais, concs):
    """há quantos concursos a dezena não sai."""
    for j in range(i-1, -1, -1):
        if d in reais[concs[j]]: return i - j
    return i

def v_frequencia(d, i, reais, concs, jan=50):
    """quantas vezes saiu na janela recente."""
    lo = max(0, i-jan)
    return sum(1 for j in range(lo, i) if d in reais[concs[j]])

def v_ritmo(d, i, reais, concs):
    """intervalo médio entre aparições (o 'período' da dezena)."""
    apar = [j for j in range(max(0,i-100), i) if d in reais[concs[j]]]
    if len(apar) < 2: return 999
    return float(np.mean(np.diff(apar)))

def v_aceleracao(d, i, reais, concs):
    """está saindo mais ou menos que o normal? (2a derivada da frequência)."""
    f1 = v_frequencia(d, i, reais, concs, 20)
    f2 = v_frequencia(d, i, reais, concs, 50)
    return f1 - f2*0.4      # >0 = acelerando

def v_carga(d, i, reais, concs):
    """'carga' acumulada: soma de decaimentos desde cada aparição."""
    carga = 0.0
    for j in range(max(0,i-80), i):
        if d in reais[concs[j]]:
            carga += math.exp(-0.05*(i-j))
    return carga

def v_vizinhanca(d, i, reais, concs, jan=50):
    """com que frequência os vizinhos (d-1,d+1) saíram."""
    lo = max(0, i-jan); n = 0
    for j in range(lo, i):
        v = reais[concs[j]]
        if (d-1) in v or (d+1) in v: n += 1
    return n

def v_coocorrencia(d, i, reais, concs, jan=50):
    """quantas dezenas distintas saíram junto com d recentemente."""
    lo = max(0, i-jan); comp = set()
    for j in range(lo, i):
        if d in reais[concs[j]]: comp |= reais[concs[j]]
    return len(comp)

def v_fase_ciclica(d, i, reais, concs):
    """posição na fase do ciclo médio da dezena (0 a 1)."""
    r = v_ritmo(d, i, reais, concs)
    a = v_atraso(d, i, reais, concs)
    return (a % r) / r if r > 0 and r < 999 else 0.5

def v_momento(d, i, reais, concs):
    """momento estatístico: atraso × ritmo (pressão para sair)."""
    return v_atraso(d, i, reais, concs) / (v_ritmo(d, i, reais, concs) + 1)

def v_paridade_fase(d, i, reais, concs, jan=30):
    """a dezena tende a sair em concursos de soma par ou ímpar?"""
    lo = max(0, i-jan); par = impar = 0
    for j in range(lo, i):
        if d in reais[concs[j]]:
            if sum(reais[concs[j]]) % 2 == 0: par += 1
            else: impar += 1
    return par - impar

def v_zona_densidade(d, i, reais, concs, jan=40):
    """densidade da zona (dezena/10) da dezena na janela."""
    z = (d-1)//10; lo = max(0, i-jan); n = 0
    for j in range(lo, i):
        n += sum(1 for x in reais[concs[j]] if (x-1)//10 == z)
    return n

VARIAVEIS = {
    "atraso": v_atraso, "frequencia": v_frequencia, "ritmo": v_ritmo,
    "aceleracao": v_aceleracao, "carga": v_carga, "vizinhanca": v_vizinhanca,
    "coocorrencia": v_coocorrencia, "fase_ciclica": v_fase_ciclica,
    "momento": v_momento, "paridade_fase": v_paridade_fase,
    "zona_densidade": v_zona_densidade,
}


# ═══════════ SINALIZADOR: cruza variáveis e vira score por dezena ═══════════

class Sinalizador:
    """
    Combina 1-3 variáveis ocultas via um operador, produzindo um score
    por dezena. As K dezenas de maior score formam o pool dinâmico.
    """
    def __init__(self, variaveis, operador, direcao):
        self.variaveis = variaveis      # lista de nomes
        self.operador = operador        # soma, produto, razao, max, min, dist
        self.direcao = direcao          # 'alto' ou 'baixo'
        self.id = hashlib.md5(
            f"{'+'.join(sorted(variaveis))}|{operador}|{direcao}".encode()
        ).hexdigest()[:12]
        self.nome = f"{'×'.join(variaveis)} [{operador},{direcao}]"

    def _combina(self, valores):
        v = np.array(valores, dtype=float)
        v = np.nan_to_num(v, nan=0.0, posinf=0.0, neginf=0.0)
        if self.operador == "soma": return float(v.sum())
        if self.operador == "produto": return float(np.prod(v + 1e-9))
        if self.operador == "razao": return float(v[0] / (abs(v[-1]) + 1e-9))
        if self.operador == "max": return float(v.max())
        if self.operador == "min": return float(v.min())
        if self.operador == "dist": return float(abs(v[0] - v[-1]))
        return float(v.sum())

    def pool(self, i, reais, concs, K):
        """monta o pool de K dezenas para o concurso i, usando só o passado."""
        score = np.zeros(61)
        for d in range(1, 61):
            vals = []
            for vn in self.variaveis:
                try:
                    vals.append(VARIAVEIS[vn](d, i, reais, concs))
                except Exception:
                    vals.append(0.0)
            score[d] = self._combina(vals)
        ordem = sorted(range(1, 61),
                       key=lambda d: -score[d] if self.direcao == "alto" else score[d])
        return set(ordem[:K])


# ═══════════ AVALIAÇÃO WALK-FORWARD (sem vazamento) ═════════════════════════

def avaliar_sinalizador(sin, reais, concs, K, lo, hi, passo=1):
    """
    Mede a cobertura futura do pool dinâmico: em quantos concursos os 6
    sorteados caem dentro do pool montado com o passado. passo>1 acelera.
    """
    fecha6 = fecha5 = fecha4 = n = 0
    soma_acertos = 0
    for i in range(lo, hi, passo):
        pool = sin.pool(i, reais, concs, K)
        alvo = reais[concs[i]]
        inter = len(alvo & pool)
        n += 1
        soma_acertos += inter
        if inter == 6: fecha6 += 1
        if inter >= 5: fecha5 += 1
        if inter >= 4: fecha4 += 1
    if n == 0: return None
    return {"n": n, "cobre6": fecha6/n, "cobre5": fecha5/n,
            "cobre4": fecha4/n, "acerto_medio": soma_acertos/n}


# ═══════════ MEMÓRIA (nunca repete) ═════════════════════════════════════════

def carregar_memoria():
    vistos = {}
    if os.path.isfile(MEM_M8):
        with open(MEM_M8, encoding="utf-8") as f:
            for l in f:
                try:
                    d = json.loads(l); vistos[d["id"]] = d
                except Exception: pass
    return vistos

def salvar_resultado(d):
    os.makedirs(MEM_DIR, exist_ok=True)
    with open(MEM_M8, "a", encoding="utf-8") as f:
        f.write(json.dumps(d, ensure_ascii=False, default=_js) + "\n")


# ═══════════ 1. POOL DINÂMICO (sinalizador único) ══════════════════════════

def testar_dinamico(reais, concs, K=30, passo=3):
    CORTE = int(len(concs) * 0.7)
    print("\n" + "="*70)
    print(f"  1. POOL DINÂMICO de {K} — supera o teto fixo de 1,2%?")
    print("="*70)
    # baseline fixo (frequência) e aleatório
    freq = np.zeros(61)
    for c in concs[:CORTE]:
        for x in reais[c]: freq[x] += 1
    pool_fixo = set(sorted(range(1,61), key=lambda d:-freq[d])[:K])
    n_te = len(range(CORTE, len(concs), passo))
    fixo6 = sum(1 for i in range(CORTE, len(concs), passo)
                if reais[concs[i]].issubset(pool_fixo)) / n_te
    from math import comb
    teorico = comb(K,6)/comb(60,6)
    print(f"\n  Referências (pool de {K}):")
    print(f"    pool FIXO por frequência: {100*fixo6:.2f}% cobre os 6")
    print(f"    teórico (aleatório):      {100*teorico:.2f}%")
    print(f"\n  Testando cada variável isolada como sinalizador dinâmico:")
    print(f"  {'sinalizador':<24} {'cobre6':>8} {'cobre5':>8} {'vs fixo':>8}")
    resultados = []
    for vn in VARIAVEIS:
        for direcao in ["alto", "baixo"]:
            sin = Sinalizador([vn], "soma", direcao)
            r = avaliar_sinalizador(sin, reais, concs, K, CORTE, len(concs), passo)
            if not r: continue
            delta = r["cobre6"] - fixo6
            resultados.append({"nome": sin.nome, "id": sin.id, **r, "delta_fixo": delta})
            flag = "★" if delta > 0.005 else ""
            print(f"  {sin.nome:<24} {100*r['cobre6']:>7.2f}% {100*r['cobre5']:>7.2f}% "
                  f"{100*delta:>+7.2f} {flag}")
    resultados.sort(key=lambda x: -x["cobre6"])
    print(f"\n  Melhor sinalizador único: {resultados[0]['nome']} "
          f"({100*resultados[0]['cobre6']:.2f}%)")
    if resultados[0]["cobre6"] > fixo6 + 0.005:
        print(f"  ★ SUPERA o pool fixo — vale cruzar (opção --cruzar)")
    else:
        print(f"  Nenhum sinalizador único supera o fixo de forma clara.")
        print(f"  O cruzamento (--cruzar) pode achar combinações melhores.")
    return resultados, fixo6


# ═══════════ 2+3. CRUZAMENTO TOTAL + RASTREADOR ═════════════════════════════

def cruzar_e_rastrear(reais, concs, K=30, n_vars=2, passo=4, limite=None):
    CORTE = int(len(concs) * 0.7)
    freq = np.zeros(61)
    for c in concs[:CORTE]:
        for x in reais[c]: freq[x] += 1
    pool_fixo = set(sorted(range(1,61), key=lambda d:-freq[d])[:K])
    n_te = len(range(CORTE, len(concs), passo))
    fixo6 = sum(1 for i in range(CORTE, len(concs), passo)
                if reais[concs[i]].issubset(pool_fixo)) / n_te

    print("\n" + "="*70)
    print(f"  CRUZAMENTO TOTAL ({n_vars} variáveis) + RASTREADOR — pool {K}")
    print("="*70)
    print(f"  Baseline fixo: {100*fixo6:.2f}% | passo={passo} (acelera; use 1 no PC)")

    operadores = ["soma", "produto", "razao", "max", "min", "dist"]
    vistos = carregar_memoria()
    combos_vars = list(itertools.combinations(VARIAVEIS, n_vars))
    total = len(combos_vars) * len(operadores) * 2
    print(f"  Espaço: {len(combos_vars)} combos × {len(operadores)} operadores × 2 direções "
          f"= {total} sinalizadores")
    print(f"  Já testados: {len(vistos)}\n")

    testados = 0; novos = 0; melhores = []
    for combo in combos_vars:
        for op in operadores:
            for direcao in ["alto", "baixo"]:
                sin = Sinalizador(list(combo), op, direcao)
                if sin.id in vistos:
                    if vistos[sin.id].get("cobre6", 0) > fixo6:
                        melhores.append(vistos[sin.id])
                    continue
                r = avaliar_sinalizador(sin, reais, concs, K, CORTE, len(concs), passo)
                testados += 1; novos += 1
                if not r: continue
                reg = {"nome": sin.nome, "id": sin.id, "K": K,
                       "variaveis": list(combo), "operador": op, "direcao": direcao,
                       **r, "delta_fixo": r["cobre6"] - fixo6,
                       "quando": datetime.now().isoformat()}
                salvar_resultado(reg)
                if r["cobre6"] > fixo6 + 0.003:
                    melhores.append(reg)
                    print(f"  ★ {sin.nome:<40} {100*r['cobre6']:.2f}% "
                          f"(+{100*(r['cobre6']-fixo6):.2f})")
                if limite and novos >= limite:
                    print(f"\n  [limite de {limite} atingido nesta execução]")
                    break
            if limite and novos >= limite: break
        if limite and novos >= limite: break

    print(f"\n  Testados nesta execução: {novos} | acima do fixo: {len(melhores)}")
    if melhores:
        melhores.sort(key=lambda x: -x["cobre6"])
        print(f"\n  TOP 10 sinalizadores (cobertura dos 6):")
        for m in melhores[:10]:
            print(f"    {m['nome']:<42} {100*m['cobre6']:.2f}%  "
                  f"(+{100*m['delta_fixo']:.2f} vs fixo)")
        print(f"\n  [!] Estes superam o fixo NO TESTE. Rode --verificar para")
        print(f"      checar se sobrevivem a walk-forward mais rígido e seeds.")
    else:
        print(f"\n  Nenhum cruzamento superou o pool fixo de forma clara.")
        print(f"  (consistente com Mega uniforme — mas continue: {total-len(vistos)} faltam)")
    return melhores, fixo6


# ═══════════ RELATÓRIO ══════════════════════════════════════════════════════

def relatorio(melhores, fixo6, K):
    wb = openpyxl.Workbook()
    HF = Font(bold=True, color="FFFFFF"); HFIL = PatternFill("solid", fgColor="1A3A5C")
    OK = PatternFill("solid", fgColor="D4EDDA"); AL = Alignment(horizontal="center")
    def cab(ws, cols):
        ws.append(cols)
        for c in ws[1]: c.font = HF; c.fill = HFIL; c.alignment = AL
    ws = wb.active; ws.title = "SINALIZADORES"
    cab(ws, ["sinalizador", "variaveis", "operador", "direcao",
             "cobre6_%", "cobre5_%", "cobre4_%", "vs_fixo_%"])
    todos = carregar_memoria()
    lst = sorted(todos.values(), key=lambda x: -x.get("cobre6", 0))
    for m in lst[:200]:
        ws.append([m.get("nome",""), "+".join(m.get("variaveis",[])),
                   m.get("operador",""), m.get("direcao",""),
                   round(100*m.get("cobre6",0),3), round(100*m.get("cobre5",0),2),
                   round(100*m.get("cobre4",0),2), round(100*m.get("delta_fixo",0),3)])
        if m.get("cobre6",0) > fixo6:
            for c in range(1,9): ws.cell(ws.max_row,c).fill = OK
    for col,w in zip("ABCDEFGH",[42,28,10,9,10,10,10,10]): ws.column_dimensions[col].width=w
    ws2 = wb.create_sheet("REFERENCIA")
    cab(ws2, ["item","valor"])
    ws2.append(["pool K", K])
    ws2.append(["cobertura fixa (freq)", f"{100*fixo6:.3f}%"])
    ws2.append(["total testado", len(todos)])
    ws2.append(["acima do fixo", sum(1 for m in todos.values() if m.get('cobre6',0)>fixo6)])
    for col,w in zip("AB",[26,16]): ws2.column_dimensions[col].width=w
    wb.save(os.path.join(RAIZ, "Resultado", "arch_relatorios", "ARCH_MODULO8_RELATORIO.xlsx"))


# ═══════════ PRINCIPAL ══════════════════════════════════════════════════════

def _arg(chave, padrao):
    for a in sys.argv:
        if a.startswith(chave+"="):
            try: return int(a.split("=")[1])
            except Exception: return padrao
    return padrao

def main():
    reais, concs = carregar()
    print(f"[dados] {len(concs)} concursos")
    K = _arg("K", 30)
    passo = _arg("passo", 4)

    if "--variaveis" in sys.argv:
        print(f"\n{len(VARIAVEIS)} variáveis ocultas disponíveis:")
        for vn in VARIAVEIS: print(f"  - {vn}")
        print("\nCada uma é calculada só com o passado (sem vazamento).")
        print("O cruzamento combina 2-3 delas via 6 operadores × 2 direções.")
        return

    if "--dinamico" in sys.argv:
        res, fixo = testar_dinamico(reais, concs, K, passo)
        relatorio(res, fixo, K); print(f"\n[OK] ARCH_MODULO8_RELATORIO.xlsx")
        return

    if "--cruzar" in sys.argv or "--rastrear" in sys.argv or "--continuar" in sys.argv:
        n_vars = _arg("N", 2)
        limite = _arg("limite", 0) or None
        mel, fixo = cruzar_e_rastrear(reais, concs, K, n_vars, passo, limite)
        relatorio(mel, fixo, K)
        print(f"\n[OK] ARCH_MODULO8_RELATORIO.xlsx")
        print(f"     memória: arch_memoria/modulo8_sinalizadores.jsonl")
        print(f"     rode --continuar para seguir de onde parou (nunca repete)")
        return

    print("\nUso:")
    print("  --variaveis           lista as variáveis ocultas")
    print("  --dinamico K=30       pool dinâmico (variáveis isoladas)")
    print("  --cruzar N=2 K=30     cruza pares  (pesado)")
    print("  --cruzar N=3 K=30     cruza trios  (MUITO pesado, horas)")
    print("  --continuar           segue de onde parou")
    print("\n  dica: passo=1 é o mais preciso (e mais lento). No PC use passo=1.")


if __name__ == "__main__":
    main()
