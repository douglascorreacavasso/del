# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS — MÓDULO 6: COMBINAÇÃO REAL + CRUZAMENTO + SEQUENCIADOR
=======================================================================
O Módulo 4 mostrou que grupos com pool de 6-10 dezenas NUNCA fecham os 6
(nem no histórico nem no acaso). Este módulo corrige isso e vai além:

  1. COMBINAÇÃO COM POOL AJUSTÁVEL
     Junta hipóteses até formar um pool de tamanho alvo (15, 20, 25, 30).
     Aí a cobertura dos 6 vira mensurável e comparável ao aleatório.
     Mede: com que frequência o pool combinado contém os 6 sorteados,
     validado walk-forward, contra pool aleatório do MESMO tamanho.

  2. CRUZAMENTO COM AS TÉCNICAS DO PROJETO
     Cruza as hipóteses-chute do M4 com as 63 técnicas já existentes.
     Procura pares hipótese+técnica que se complementam.

  3. BUSCA POR COMPLEMENTARIDADE (erro anticorrelacionado)
     Não junta as melhores individuais — junta as que ACERTAM EM
     CONCURSOS DIFERENTES. Duas de 12% que erram juntas não ajudam;
     duas que erram alternadas cobrem mais.

  4. RANKING POR ACERTO HISTÓRICO REAL
     Para cada estratégia, reporta a taxa real de fechar 4, 5 e 6
     no histórico de teste — o número que importa.

  5. SEQUENCIADOR [botão TUDO]
     Roda todos os módulos em ordem, do zero ao fim, sozinho:
     unificar → gerar → auditar → acerto real → combinar → verificar.

Requer os módulos 1-5 na pasta.

Uso:  python arch_modulo6.py --combinar-real   combinação com pool ajustável
      python arch_modulo6.py --cruzar          cruza hipóteses com técnicas
      python arch_modulo6.py --complementar     busca por erro anticorrelacionado
      python arch_modulo6.py --tudo             as 3 análises
      python arch_modulo6.py --sequencia        roda TODeu O pipeline em ordem
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, sys, re, json, math, subprocess
from collections import Counter, defaultdict
from datetime import datetime
from itertools import combinations
from math import comb

try:
    import numpy as np
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
except ImportError:
    print("pip install openpyxl numpy"); sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
sys.path.insert(0, RAIZ)

try:
    from arch_hypothesis import PRIMITIVAS, MEM_DIR
    from arch_modulo4 import Dados, HipoteseChute, MEM_CHUTES
except ImportError as e:
    print(f"[ERRO] precisa dos módulos 1-4 na pasta: {e}")
    sys.exit(1)

MEM_COMBI = os.path.join(MEM_DIR, "combinacoes_reais.jsonl")


def _js(o):
    if hasattr(o, "item"): return o.item()
    if isinstance(o, (set, frozenset)): return sorted(o)
    if isinstance(o, np.ndarray): return o.tolist()
    return str(o)


# ═══════════ Gera pool combinado de tamanho alvo ════════════════════════════

class HipotesePool:
    """Como a HipoteseChute, mas devolve as TOP-N dezenas (pool ajustável)."""
    _cache = {}

    def __init__(self, prim, direcao, janela, n_pool):
        self.prim, self.direcao, self.janela, self.n_pool = prim, direcao, janela, n_pool
        self.id = f"{prim}|{direcao}|{janela}"
        self.nome = f"{prim.split('.')[1]} {direcao} (j{janela})"

    def _valores(self, reais, concs):
        if self.prim in HipotesePool._cache:
            return HipotesePool._cache[self.prim]
        val = np.zeros(len(concs))
        for idx, c in enumerate(concs):
            try:
                x = PRIMITIVAS[self.prim](reais[c])
                val[idx] = x if np.isfinite(x) else 0.0
            except Exception:
                val[idx] = 0.0
        HipotesePool._cache[self.prim] = val
        return val

    def pool(self, reais, concs, i):
        if i < self.janela: return None
        lo = max(0, i - self.janela)
        vals = self._valores(reais, concs)
        score = np.zeros(61)
        peso = 0.0
        for idx in range(lo, i):
            v = vals[idx]
            if v == 0: continue
            for d in reais[concs[idx]]:
                score[d] += v
            peso += abs(v)
        if peso == 0 or score[1:].std() == 0: return None
        ordem = sorted(range(1, 61),
                       key=lambda d: -score[d] if self.direcao == "alto" else score[d])
        return set(ordem[:self.n_pool])


# ═══════════ 1. COMBINAÇÃO COM POOL AJUSTÁVEL ══════════════════════════════

def combinar_real(dados, tamanhos_pool=(15, 20, 25, 30), verbose=True):
    reais, concs = dados.reais, dados.concs
    CORTE = int(len(concs) * 0.7)
    print("\n" + "="*72)
    print("  COMBINAÇÃO COM POOL AJUSTÁVEL — cobertura REAL dos 6")
    print("="*72)

    # carrega as melhores hipóteses-chute (por acerto real, do M4)
    if not os.path.isfile(MEM_CHUTES):
        print("  [erro] rode primeiro o Módulo 4 (--acerto-real)"); return []
    chutes = [json.loads(l) for l in open(MEM_CHUTES, encoding="utf-8")]
    top = sorted(chutes, key=lambda x: -x["treino_ge2"])[:10]

    resultados = []
    for n_pool in tamanhos_pool:
        # cada hipótese vira um pool de n_pool//2 dezenas; 2 hipóteses = ~n_pool
        n_cada = max(n_pool // 2, 6)
        hips = [HipotesePool(r["prim"], r["direcao"], r["janela"], n_cada) for r in top]
        # pré-computa pools
        pools = {}
        for h in hips:
            pools[h.id] = {i: h.pool(reais, concs, i) for i in range(100, len(concs))
                           if h.pool(reais, concs, i)}

        def cobre(ids, lo, hi):
            f4 = f5 = f6 = n = 0; tam = []
            for i in range(lo, hi):
                uni = set()
                ok = True
                for hid in ids:
                    if i not in pools[hid]: ok = False; break
                    uni |= pools[hid][i]
                if not ok: continue
                n += 1; tam.append(len(uni))
                ac = len(reais[concs[i]] & uni)
                if ac >= 4: f4 += 1
                if ac >= 5: f5 += 1
                if ac == 6: f6 += 1
            if n == 0: return None
            return {"p4": f4/n, "p5": f5/n, "p6": f6/n,
                    "pool": np.mean(tam), "n": n}

        ids = [h.id for h in hips]
        melhor = None
        for combo in combinations(ids, 2):
            te = cobre(combo, CORTE, len(concs))
            tr = cobre(combo, 100, CORTE)
            if not te or not tr: continue
            # baseline: pool aleatório do mesmo tamanho
            P = int(te["pool"])
            base6 = comb(P, 6)/comb(60, 6) if P >= 6 else 0
            base5 = comb(P,5)*comb(60-P,1)/comb(60,6) if P>=5 else 0
            item = {"pool_alvo": n_pool, "ids": list(combo),
                    "pool_real": te["pool"],
                    "treino_p6": tr["p6"], "teste_p6": te["p6"],
                    "teste_p5": te["p5"], "teste_p4": te["p4"],
                    "base_p6": base6, "base_p5": base5,
                    "vantagem_p6": te["p6"] - base6}
            resultados.append(item)
            if melhor is None or te["p6"] > melhor["teste_p6"]:
                melhor = item
        if verbose and melhor:
            nomes = " + ".join(h.split("|")[0].split(".")[1] for h in melhor["ids"])
            print(f"\n  Pool alvo {n_pool} (real {melhor['pool_real']:.0f} dezenas):")
            print(f"    melhor par: {nomes}")
            print(f"    fecha 4: {100*melhor['teste_p4']:.1f}% | fecha 5: {100*melhor['teste_p5']:.2f}% | "
                  f"fecha 6: {100*melhor['teste_p6']:.3f}%")
            print(f"    baseline aleatório fecha 6: {100*melhor['base_p6']:.3f}%")
            v = melhor["vantagem_p6"]
            print(f"    vantagem: {100*v:+.3f} pontos {'★' if v > 0.001 else '(dentro do acaso)'}")

    os.makedirs(MEM_DIR, exist_ok=True)
    with open(MEM_COMBI, "w", encoding="utf-8") as f:
        for r in resultados:
            f.write(json.dumps(r, ensure_ascii=False, default=_js) + "\n")
    return resultados


# ═══════════ 2. CRUZAMENTO COM AS TÉCNICAS DO PROJETO ══════════════════════

def cruzar_tecnicas(dados, verbose=True):
    reais, concs = dados.reais, dados.concs
    CORTE = int(len(concs) * 0.7)
    print("\n" + "="*72)
    print("  CRUZAMENTO: hipóteses-chute × técnicas do projeto")
    print("="*72)
    # carrega técnicas
    try:
        from arch_modulo2 import AmbienteCompleto
        amb = AmbienteCompleto()
        tecnicas = amb.tecnicas
    except Exception as e:
        print(f"  [erro] não carregou técnicas: {e}"); return []
    if not tecnicas:
        print("  Nenhuma técnica encontrada."); return []
    print(f"\n  {len(tecnicas)} técnicas carregadas")

    # para cada técnica, mede acerto real e complementaridade com o sorteio
    res = []
    for nome, chutes_tec in tecnicas.items():
        acertos = []
        for c in concs[CORTE:]:
            if c in chutes_tec:
                acertos.append(len(chutes_tec[c] & reais[c]))
        if len(acertos) < 50: continue
        a = np.array(acertos)
        res.append({"tecnica": nome, "n": len(a),
                    "media": float(a.mean()),
                    "p_ge2": float((a >= 2).mean()),
                    "p_ge3": float((a >= 3).mean())})
    res.sort(key=lambda x: -x["p_ge2"])
    if verbose:
        print(f"\n  TOP 10 técnicas por acerto real no teste:")
        print(f"  {'técnica':<30} {'P(>=2)':>8} {'P(>=3)':>8} {'média':>7}")
        for r in res[:10]:
            print(f"  {r['tecnica'][:30]:<30} {100*r['p_ge2']:>7.1f}% {100*r['p_ge3']:>7.1f}% {r['media']:>7.3f}")
        # baseline
        print(f"\n  (baseline aleatório: P(>=2)≈10.5%, P(>=3)≈1.9%)")
    return res


# ═══════════ 3. BUSCA POR COMPLEMENTARIDADE ════════════════════════════════

def buscar_complementar(dados, verbose=True):
    reais, concs = dados.reais, dados.concs
    CORTE = int(len(concs) * 0.7)
    print("\n" + "="*72)
    print("  COMPLEMENTARIDADE — hipóteses que acertam em concursos DIFERENTES")
    print("="*72)
    if not os.path.isfile(MEM_CHUTES):
        print("  [erro] rode o Módulo 4 primeiro"); return []
    chutes = [json.loads(l) for l in open(MEM_CHUTES, encoding="utf-8")]
    top = sorted(chutes, key=lambda x: -x["treino_ge2"])[:12]
    hips = [HipotesePool(r["prim"], r["direcao"], r["janela"], 6) for r in top]

    # vetor de acerto de cada hipótese: 1 se acertou >=2 naquele concurso
    vetores = {}
    for h in hips:
        v = []
        for i in range(CORTE, len(concs)):
            p = h.pool(reais, concs, i)
            v.append(1 if p and len(p & reais[concs[i]]) >= 2 else 0)
        vetores[h.id] = np.array(v)

    # acha o par com acertos MENOS correlacionados (complementares)
    ids = list(vetores)
    pares = []
    for a, b in combinations(ids, 2):
        va, vb = vetores[a], vetores[b]
        if va.std() == 0 or vb.std() == 0: continue
        corr = np.corrcoef(va, vb)[0, 1]
        # cobertura conjunta: acertou em qualquer uma das duas
        conj = ((va + vb) > 0).mean()
        pares.append({"a": a, "b": b, "correlacao": float(corr),
                      "cobertura_conjunta": float(conj)})
    pares.sort(key=lambda x: -x["cobertura_conjunta"])
    if verbose and pares:
        print(f"\n  Pares que juntos acertam >=2 em mais concursos:")
        print(f"  {'par':<40} {'corr':>7} {'juntos':>8}")
        for p in pares[:8]:
            na = p["a"].split("|")[0].split(".")[1]
            nb = p["b"].split("|")[0].split(".")[1]
            print(f"  {na+' + '+nb:<40} {p['correlacao']:>+7.2f} {100*p['cobertura_conjunta']:>7.1f}%")
        print(f"\n  Interpretação: 'juntos' alto + 'corr' baixa = complementares reais.")
        melhor = pares[0]
        print(f"  Melhor: {100*melhor['cobertura_conjunta']:.1f}% de acerto >=2 combinado")
    return pares


# ═══════════ 5. SEQUENCIADOR (roda tudo em ordem) ══════════════════════════

def sequencia():
    print("\n" + "="*72)
    print("  SEQUENCIADOR — roda o pipeline inteiro em ordem")
    print("="*72)
    passos = [
        ("Unificar dados",        ["unificar_todos_dados.py"]),
        ("Gerar hipóteses (M3)",  ["arch_modulo3.py", "--geracoes", "10"]),
        ("Auditar memória",       ["arch_modulo3.py", "--auditar"]),
        ("Acerto real (M4)",      ["arch_modulo4.py", "--acerto-real"]),
        ("Combinação real (M6)",  ["arch_modulo6.py", "--combinar-real"]),
        ("Cruzar técnicas (M6)",  ["arch_modulo6.py", "--cruzar"]),
        ("Complementaridade (M6)",["arch_modulo6.py", "--complementar"]),
        ("Verificação cruzada (M5)",["arch_modulo5.py", "--tudo"]),
    ]
    for i, (nome, cmd) in enumerate(passos, 1):
        arq = os.path.join(RAIZ, cmd[0])
        if not os.path.isfile(arq):
            print(f"\n  [{i}/{len(passos)}] {nome}: PULADO (script não encontrado)")
            continue
        print(f"\n  [{i}/{len(passos)}] {nome}...")
        print("  " + "-"*60)
        try:
            subprocess.run([sys.executable] + cmd, cwd=RAIZ, timeout=3600)
        except subprocess.TimeoutExpired:
            print(f"  [tempo esgotado neste passo, seguindo]")
        except Exception as e:
            print(f"  [erro: {e}]")
    print(f"\n" + "="*72)
    print("  SEQUÊNCIA COMPLETA. Relatórios Excel gerados em cada módulo.")
    print("="*72)


# ═══════════ RELATÓRIO ══════════════════════════════════════════════════════

def relatorio(combi, cruz, compl):
    wb = openpyxl.Workbook()
    HF = Font(bold=True, color="FFFFFF"); HFIL = PatternFill("solid", fgColor="1A3A5C")
    OK = PatternFill("solid", fgColor="D4EDDA"); AL = Alignment(horizontal="center")
    def cab(ws, cols):
        ws.append(cols)
        for c in ws[1]: c.font = HF; c.fill = HFIL; c.alignment = AL

    ws = wb.active; ws.title = "COMBINACAO_REAL"
    cab(ws, ["pool_alvo", "pool_real", "treino_p6", "TESTE_p6", "teste_p5",
             "teste_p4", "base_p6", "vantagem_p6"])
    for r in sorted(combi or [], key=lambda x: -x["teste_p6"])[:40]:
        ws.append([r["pool_alvo"], round(r["pool_real"],0),
                   round(100*r["treino_p6"],3), round(100*r["teste_p6"],3),
                   round(100*r["teste_p5"],2), round(100*r["teste_p4"],1),
                   round(100*r["base_p6"],3), round(100*r["vantagem_p6"],3)])
        if r["vantagem_p6"] > 0.001:
            for c in range(1,9): ws.cell(ws.max_row,c).fill = OK
    for col,w in zip("ABCDEFGH",[10,10,11,11,10,10,10,12]): ws.column_dimensions[col].width=w

    if cruz:
        ws2 = wb.create_sheet("TECNICAS")
        cab(ws2, ["tecnica", "P_ge2", "P_ge3", "media"])
        for r in cruz[:40]:
            ws2.append([r["tecnica"], round(100*r["p_ge2"],1),
                        round(100*r["p_ge3"],1), round(r["media"],3)])
        for col,w in zip("ABCD",[32,10,10,8]): ws2.column_dimensions[col].width=w

    if compl:
        ws3 = wb.create_sheet("COMPLEMENTARIDADE")
        cab(ws3, ["hipotese_a", "hipotese_b", "correlacao", "cobertura_conjunta"])
        for p in compl[:30]:
            ws3.append([p["a"].split("|")[0], p["b"].split("|")[0],
                        round(p["correlacao"],3), round(100*p["cobertura_conjunta"],1)])
        for col,w in zip("ABCD",[22,22,12,18]): ws3.column_dimensions[col].width=w

    wb.save(os.path.join(RAIZ, "Resultado", "arch_relatorios", "ARCH_MODULO6_RELATORIO.xlsx"))


# ═══════════ PRINCIPAL ══════════════════════════════════════════════════════

def main():
    if "--sequencia" in sys.argv:
        sequencia(); return

    dados = Dados()
    print(f"[dados] {len(dados.concs)} concursos")
    combi = cruz = compl = None

    if "--combinar-real" in sys.argv or "--tudo" in sys.argv:
        combi = combinar_real(dados)
    if "--cruzar" in sys.argv or "--tudo" in sys.argv:
        cruz = cruzar_tecnicas(dados)
    if "--complementar" in sys.argv or "--tudo" in sys.argv:
        compl = buscar_complementar(dados)

    if not any([combi, cruz, compl]):
        print("\nUso: --combinar-real | --cruzar | --complementar | --tudo | --sequencia")
        return

    relatorio(combi, cruz, compl)
    print(f"\n[OK] ARCH_MODULO6_RELATORIO.xlsx")


if __name__ == "__main__":
    main()
