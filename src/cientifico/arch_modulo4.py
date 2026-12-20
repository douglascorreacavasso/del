# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS — MÓDULO 4: ACERTO REAL, COMBINAÇÃO E RASTREADORES
===================================================================
Muda o CRITÉRIO DE SUCESSO do laboratório. Até agora o ARCH premiava
z-score num teste estatístico abstrato. Mas o que importa é ACERTO REAL.

O QUE ESTE MÓDULO ADICIONA (as 4 coisas pedidas):

  1. HIPÓTESES-CHUTE + MÉTRICA DE ACERTO REAL
     Uma hipótese aqui GERA 6 dezenas (não só um numero abstrato).
     Sucesso = taxa de acertar >=2 ou >=3, validada walk-forward.
     Acertar 2-3 consistente JÁ VALE. Não precisa ser 6.

  2. COMBINAÇÃO DE HIPÓTESES (o que faltava!)
     Se 2 ou 3 hipóteses acertam 2-3 cada e cobrem dezenas DIFERENTES,
     juntas fecham os 6. O módulo procura esses GRUPOS complementares
     e valida no futuro. Este era o furo: o ARCH nunca combinava.

  3. ANALISADOR DE QUASE-ACERTOS
     Separa e estuda as hipóteses que chegam perto. "Quase" não é
     "quase os 6" — é acertar 2-3 de forma consistente, que é a
     matéria-prima para a combinação do item 2.

  4. RASTREADOR DE PRÊMIO ACUMULADO (ponto 1 do usuário)
     Testa se a estatística dos sorteios muda com o valor acumulado.
     Segmenta o histórico por faixa de prêmio e compara.

Requer arch_hypothesis.py, arch_modulo2.py, arch_modulo3.py na pasta.

Uso:  python arch_modulo4.py --acerto-real     testa hipóteses por acerto real
      python arch_modulo4.py --combinar         acha grupos que cobrem os 6
      python arch_modulo4.py --quase            analisa os quase-acertos
      python arch_modulo4.py --premio           rastreia efeito do acumulado
      python arch_modulo4.py --tudo             roda os 4
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, sys, re, json, math, csv
from collections import Counter, defaultdict
from datetime import datetime
from itertools import combinations

try:
    import numpy as np
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
except ImportError:
    print("pip install openpyxl numpy"); sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
sys.path.insert(0, RAIZ)

try:
    from arch_hypothesis import PRIMITIVAS, AGREGADORES, TRANSFORMACOES, AREAS, MEM_DIR
    from arch_modulo3 import _seguro, _finito, LIMITE_ABSURDO
except ImportError as e:
    print(f"[ERRO] precisa dos módulos 1-3 na pasta: {e}")
    sys.exit(1)

PRIM_SET = {2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59}
MEM_CHUTES = os.path.join(MEM_DIR, "hipoteses_chute.jsonl")
MEM_GRUPOS = os.path.join(MEM_DIR, "grupos_cobertura.jsonl")


def _js(o):
    if hasattr(o, "item"): return o.item()
    if isinstance(o, (set, frozenset)): return sorted(o)
    if isinstance(o, np.ndarray): return o.tolist()
    return str(o)


# ═══════════════ DADOS (base + prêmio acumulado) ════════════════════════════

class Dados:
    def __init__(self):
        cam = os.path.join(RAIZ, "dados_sena", "saida_tratada.xlsx")
        if not os.path.isfile(cam):
            cam = os.path.join(RAIZ, "dados_sena", "saida_tratada.xlsx")
        wb = openpyxl.load_workbook(cam, read_only=True, data_only=True)
        ws = wb["MegasenaEpreCal"]
        self.reais = {}
        for r in list(ws.iter_rows(values_only=True))[1:]:
            try:
                c = int(r[0])
                n = set(int(x) for x in re.findall(r'\d{1,2}', str(r[2])) if 1 <= int(x) <= 60)
                if len(n) == 6: self.reais[c] = n
            except Exception: pass
        self.concs = sorted(self.reais)
        self.acumulado = {}
        self._carregar_premio()

    def _carregar_premio(self):
        cam = os.path.join(RAIZ, "pre_processados", "dados_externos",
                           "megasena_externo_unificado.csv")
        if not os.path.isfile(cam): return
        try:
            with open(cam, encoding="utf-8-sig") as f:
                for row in csv.DictReader(f):
                    try:
                        c = int(row["concurso"])
                        v = float(row.get("valor_acumulado") or 0)
                        if c in self.reais: self.acumulado[c] = v
                    except Exception: pass
        except Exception: pass


# ═══════════════ 1. HIPÓTESE-CHUTE (gera 6 dezenas) ═════════════════════════

class HipoteseChute:
    """
    Diferente das hipóteses dos módulos 1-3: esta GERA 6 dezenas por concurso,
    então dá pra medir ACERTO REAL. A regra usa uma primitiva para ranquear
    dezenas e uma direção (mais alto ou mais baixo).
    """
    def __init__(self, prim, direcao, janela):
        self.prim = prim          # primitiva que pontua cada dezena
        self.direcao = direcao    # 'alto' ou 'baixo'
        self.janela = janela      # nº de concursos recentes que olha
        self.id = f"{prim}|{direcao}|{janela}"
        self.nome = f"{prim.split('.')[1]} {direcao} (jan {janela})"

    _cache_val = {}

    def _valores(self, reais, concs):
        """valor da primitiva por concurso, computado UMA vez e cacheado."""
        key = self.prim
        if key in HipoteseChute._cache_val:
            return HipoteseChute._cache_val[key]
        val = np.zeros(len(concs))
        for idx, c in enumerate(concs):
            try:
                x = PRIMITIVAS[self.prim](reais[c])
                val[idx] = x if np.isfinite(x) else 0.0
            except Exception:
                val[idx] = 0.0
        HipoteseChute._cache_val[key] = val
        return val

    def gerar(self, reais, concs, i):
        """6 dezenas para o concurso i, usando só o passado (sem vazamento)."""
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
        ordem = sorted(range(1, 61), key=lambda d: -score[d] if self.direcao == "alto" else score[d])
        return set(ordem[:6])


def avaliar_acerto_real(hip, reais, concs, lo, hi):
    """Mede a taxa de >=2, >=3 acertos no intervalo [lo,hi]."""
    acertos = []
    for i in range(lo, hi):
        chute = hip.gerar(reais, concs, i)
        if chute is None: continue
        acertos.append(len(chute & reais[concs[i]]))
    if not acertos: return None
    a = np.array(acertos)
    return {
        "n": len(a),
        "media": float(a.mean()),
        "p_ge2": float((a >= 2).mean()),
        "p_ge3": float((a >= 3).mean()),
        "max": int(a.max()),
    }


# ═══════════════ RASTREADOR 1: ACERTO REAL ══════════════════════════════════

def rastrear_acerto_real(dados, verbose=True):
    reais, concs = dados.reais, dados.concs
    CORTE = int(len(concs) * 0.7)
    print("\n" + "="*70)
    print("  RASTREADOR DE ACERTO REAL")
    print("  (sucesso = acertar >=2 consistente, nao precisa ser 6)")
    print("="*70)
    # baseline: chute aleatório — P(>=2) via hipergeométrica (exato, rápido)
    from math import comb
    p0 = comb(6,0)*comb(54,6)/comb(60,6)
    p1 = comb(6,1)*comb(54,5)/comb(60,6)
    p_ge2_teorico = 1 - p0 - p1
    n_te = len(concs) - CORTE
    b2_m = p_ge2_teorico
    b2_s = math.sqrt(p_ge2_teorico*(1-p_ge2_teorico)/n_te)
    print(f"\n  Baseline (chute aleatório): P(>=2) = {100*b2_m:.1f}% ± {100*b2_s:.1f}")

    resultados = []
    prims = list(PRIMITIVAS)
    for prim in prims:
        for direcao in ["alto", "baixo"]:
            for jan in [20, 50, 100]:
                hip = HipoteseChute(prim, direcao, jan)
                tr = avaliar_acerto_real(hip, reais, concs, 100, CORTE)
                te = avaliar_acerto_real(hip, reais, concs, CORTE, len(concs))
                if tr is None or te is None: continue
                z2 = (te["p_ge2"] - b2_m) / b2_s if b2_s > 0 else 0
                resultados.append({
                    "nome": hip.nome, "id": hip.id, "prim": prim,
                    "direcao": direcao, "janela": jan,
                    "treino_ge2": tr["p_ge2"], "teste_ge2": te["p_ge2"],
                    "teste_ge3": te["p_ge3"], "teste_media": te["media"],
                    "z_vs_aleatorio": z2,
                })
    resultados.sort(key=lambda x: -x["teste_ge2"])
    print(f"\n  {len(resultados)} hipóteses-chute testadas")
    print(f"\n  TOP 10 por P(>=2) no futuro:")
    print(f"  {'hipótese':<34} {'trino>=2':>9} {'TESTE>=2':>9} {'>=3':>6} {'z':>6}")
    for r in resultados[:10]:
        flag = "★" if r["z_vs_aleatorio"] > 2 else ""
        print(f"  {r['nome']:<34} {100*r['treino_ge2']:>8.1f}% {100*r['teste_ge2']:>8.1f}% "
              f"{100*r['teste_ge3']:>5.1f}% {r['z_vs_aleatorio']:>+6.2f} {flag}")

    # salva
    os.makedirs(MEM_DIR, exist_ok=True)
    with open(MEM_CHUTES, "w", encoding="utf-8") as f:
        for r in resultados:
            f.write(json.dumps(r, ensure_ascii=False, default=_js) + "\n")
    sig = [r for r in resultados if r["z_vs_aleatorio"] > 2]
    print(f"\n  Acima do acaso (z>2): {len(sig)} de {len(resultados)}")
    if not sig:
        print(f"  Melhor: {resultados[0]['nome']} com P(>=2)={100*resultados[0]['teste_ge2']:.1f}% "
              f"(baseline {100*b2_m:.1f}%)")
    return resultados


# ═══════════════ 2. COMBINAÇÃO DE HIPÓTESES (o que faltava) ═════════════════

def combinar_hipoteses(dados, resultados=None, verbose=True):
    reais, concs = dados.reais, dados.concs
    CORTE = int(len(concs) * 0.7)
    print("\n" + "="*70)
    print("  COMBINAÇÃO DE HIPÓTESES — grupos que cobrem os 6")
    print("  (2-3 hipóteses de 2-3 acertos, complementares, fecham os 6)")
    print("="*70)

    if resultados is None:
        if os.path.isfile(MEM_CHUTES):
            resultados = [json.loads(l) for l in open(MEM_CHUTES, encoding="utf-8")]
        else:
            resultados = rastrear_acerto_real(dados, verbose=False)

    # pega as melhores hipóteses individuais (por acerto real no treino)
    top = sorted(resultados, key=lambda x: -x["treino_ge2"])[:15]
    hips = [HipoteseChute(r["prim"], r["direcao"], r["janela"]) for r in top]

    # pré-computa os chutes de cada hipótese em cada concurso
    chutes = {}
    for h in hips:
        chutes[h.id] = {}
        for i in range(100, len(concs)):
            c = h.gerar(reais, concs, i)
            if c: chutes[h.id][i] = c

    # testa GRUPOS de 2 e 3: qual cobre mais os 6?
    def cobertura_grupo(ids, lo, hi):
        fecha = 0; n = 0; tam = []
        for i in range(lo, hi):
            uni = set()
            ok = True
            for hid in ids:
                if i not in chutes[hid]: ok = False; break
                uni |= chutes[hid][i]
            if not ok: continue
            n += 1; tam.append(len(uni))
            if reais[concs[i]].issubset(uni): fecha += 1
        return (fecha/n if n else 0, np.mean(tam) if tam else 0, n)

    grupos = []
    ids = [h.id for h in hips]
    for tam_grupo in [2, 3]:
        for combo in combinations(ids, tam_grupo):
            tr_fecha, tr_pool, _ = cobertura_grupo(combo, 100, CORTE)
            te_fecha, te_pool, te_n = cobertura_grupo(combo, CORTE, len(concs))
            if te_n < 50: continue
            grupos.append({
                "ids": list(combo), "tamanho": tam_grupo,
                "treino_fecha6": tr_fecha, "teste_fecha6": te_fecha,
                "pool_medio": te_pool,
            })
    grupos.sort(key=lambda x: -x["teste_fecha6"])

    # baseline: pool aleatório do mesmo tamanho
    rng = np.random.default_rng(7)
    if grupos:
        P = int(np.mean([g["pool_medio"] for g in grupos[:20]]))
        from math import comb
        base = comb(P, 6) / comb(60, 6) if P >= 6 else 0
        print(f"\n  {len(grupos)} grupos testados")
        print(f"  Pool médio dos grupos: ~{P} dezenas")
        print(f"  Baseline (pool aleatório de {P}): fecha os 6 em {100*base:.2f}%\n")
        print(f"  TOP 8 grupos por cobertura no futuro:")
        print(f"  {'tam':>3} {'treino6':>9} {'TESTE6':>9} {'pool':>6}  hipóteses")
        for g in grupos[:8]:
            nomes = " + ".join(hid.split("|")[0].split(".")[1] for hid in g["ids"])
            print(f"  {g['tamanho']:>3} {100*g['treino_fecha6']:>8.1f}% {100*g['teste_fecha6']:>8.1f}% "
                  f"{g['pool_medio']:>5.0f}  {nomes[:40]}")

        os.makedirs(MEM_DIR, exist_ok=True)
        with open(MEM_GRUPOS, "w", encoding="utf-8") as f:
            for g in grupos:
                f.write(json.dumps(g, ensure_ascii=False, default=_js) + "\n")

        melhor = grupos[0]
        vantagem = melhor["teste_fecha6"] - base
        print(f"\n  Melhor grupo: fecha {100*melhor['teste_fecha6']:.1f}% vs {100*base:.1f}% aleatório")
        if vantagem > 0.01:
            print(f"  Vantagem real: +{100*vantagem:.1f} pontos ★")
        else:
            print(f"  Sem vantagem sobre pool aleatório do mesmo tamanho")
    return grupos


# ═══════════════ 3. ANALISADOR DE QUASE-ACERTOS ═════════════════════════════

def analisar_quase(dados):
    print("\n" + "="*70)
    print("  ANALISADOR DE QUASE-ACERTOS")
    print("  ('quase' = acerta 2-3 consistente, materia-prima da combinação)")
    print("="*70)
    if not os.path.isfile(MEM_CHUTES):
        rastrear_acerto_real(dados, verbose=False)
    resultados = [json.loads(l) for l in open(MEM_CHUTES, encoding="utf-8")]

    # separa por faixa de acerto real consistente
    otimas = [r for r in resultados if r["teste_ge2"] >= 0.35]
    boas = [r for r in resultados if 0.30 <= r["teste_ge2"] < 0.35]
    print(f"\n  Hipóteses que acertam >=2 em pelo menos 35% dos futuros: {len(otimas)}")
    for r in sorted(otimas, key=lambda x: -x["teste_ge2"])[:8]:
        print(f"    {r['nome']:<34} >=2: {100*r['teste_ge2']:.1f}% | "
              f">=3: {100*r['teste_ge3']:.1f}% | média {r['teste_media']:.2f}")
    print(f"\n  Hipóteses boas (30-35%): {len(boas)}")

    # quais dezenas as melhores mais acertam? (para a combinação saber)
    print(f"\n  Diversidade: as melhores cobrem regiões diferentes?")
    if len(otimas) >= 2:
        print(f"    {len(otimas)} hipóteses ótimas → candidatas naturais à combinação")
        print(f"    (rode --combinar para ver quais grupos fecham os 6)")
    else:
        print(f"    poucas hipóteses ótimas isoladas — a combinação vira mais importante")
    return otimas, boas


# ═══════════════ 4. RASTREADOR DE PRÊMIO ACUMULADO ══════════════════════════

def rastrear_premio(dados):
    reais, concs, acum = dados.reais, dados.concs, dados.acumulado
    print("\n" + "="*70)
    print("  RASTREADOR DE PRÊMIO ACUMULADO (ponto 1 do usuário)")
    print("  A estatística dos sorteios muda com o valor acumulado?")
    print("="*70)
    if len(acum) < 500:
        print(f"\n  [aviso] só {len(acum)} concursos têm valor de acumulado. Resultado limitado.")
    com_acum = [c for c in concs if c in acum and acum[c] > 0]
    if len(com_acum) < 200:
        print("  Dados insuficientes."); return

    valores = np.array([acum[c] for c in com_acum])
    q33, q66 = np.percentile(valores, [33, 66])
    baixo = [c for c in com_acum if acum[c] <= q33]
    alto = [c for c in com_acum if acum[c] >= q66]
    print(f"\n  {len(com_acum)} concursos com acumulado")
    print(f"  Faixa BAIXA (<=R${q33/1e6:.0f}M): {len(baixo)} concursos")
    print(f"  Faixa ALTA (>=R${q66/1e6:.0f}M): {len(alto)} concursos")

    # compara estatísticas entre faixas
    PRIMdef = {2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59}
    def stats(cs):
        return {
            "soma": np.mean([sum(reais[c]) for c in cs]),
            "pares": np.mean([sum(1 for x in reais[c] if x%2==0) for c in cs]),
            "primos": np.mean([len(reais[c]&PRIMdef) for c in cs]),
            "amplitude": np.mean([max(reais[c])-min(reais[c]) for c in cs]),
            "consecutivos": np.mean([sum(1 for i in range(5)
                              if sorted(reais[c])[i+1]-sorted(reais[c])[i]==1) for c in cs]),
            "desvio_soma": np.std([sum(reais[c]) for c in cs]),
        }
    sb, sa = stats(baixo), stats(alto)
    print(f"\n  {'métrica':<16} {'BAIXO':>10} {'ALTO':>10} {'z':>7}")
    achou = False
    for k in sb:
        a = [globals()['_metrica'](reais, c, k) for c in baixo]
        b = [globals()['_metrica'](reais, c, k) for c in alto]
        se = np.sqrt(np.var(a)/len(a) + np.var(b)/len(b))
        z = (np.mean(a)-np.mean(b))/se if se > 0 else 0
        flag = "★" if abs(z) > 2 else ""
        if abs(z) > 2: achou = True
        print(f"  {k:<16} {sb[k]:>10.3f} {sa[k]:>10.3f} {z:>+7.2f} {flag}")
    print(f"\n  {'★ HÁ diferença entre faixas de prêmio' if achou else '← sem diferença significativa detectada'}")
    if achou:
        print(f"  Isso valida seu ponto 1 e pode virar variável do ARCH.")


def _metrica(reais, c, k):
    v = reais[c]; s = sorted(v)
    PRIMdef = {2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59}
    if k == "soma": return sum(v)
    if k == "pares": return sum(1 for x in v if x%2==0)
    if k == "primos": return len(v & PRIMdef)
    if k == "amplitude": return max(v)-min(v)
    if k == "consecutivos": return sum(1 for i in range(5) if s[i+1]-s[i]==1)
    if k == "desvio_soma": return sum(v)
    return 0


# ═══════════════ RELATÓRIO ══════════════════════════════════════════════════

def relatorio(dados, resultados, grupos):
    wb = openpyxl.Workbook()
    HF = Font(bold=True, color="FFFFFF"); HFIL = PatternFill("solid", fgColor="1A3A5C")
    OK = PatternFill("solid", fgColor="D4EDDA"); GOR = PatternFill("solid", fgColor="FFE066")
    AL = Alignment(horizontal="center")
    def cab(ws, cols):
        ws.append(cols)
        for c in ws[1]: c.font = HF; c.fill = HFIL; c.alignment = AL

    ws = wb.active; ws.title = "ACERTO_REAL"
    cab(ws, ["hipotese", "direcao", "janela", "treino_ge2", "TESTE_ge2",
             "teste_ge3", "media", "z_vs_aleatorio"])
    for r in (resultados or [])[:60]:
        ws.append([r["nome"], r["direcao"], r["janela"],
                   round(100*r["treino_ge2"],1), round(100*r["teste_ge2"],1),
                   round(100*r["teste_ge3"],1), round(r["teste_media"],3),
                   round(r["z_vs_aleatorio"],2)])
        if r["z_vs_aleatorio"] > 2:
            for c in range(1,9): ws.cell(ws.max_row,c).fill = OK
    for col,w in zip("ABCDEFGH",[34,9,8,11,11,11,9,14]): ws.column_dimensions[col].width=w

    if grupos:
        ws2 = wb.create_sheet("GRUPOS_COBERTURA")
        cab(ws2, ["tamanho", "treino_fecha6", "TESTE_fecha6", "pool_medio", "hipoteses"])
        for g in grupos[:40]:
            nomes = " + ".join(hid.split("|")[0].split(".")[1] for hid in g["ids"])
            ws2.append([g["tamanho"], round(100*g["treino_fecha6"],2),
                        round(100*g["teste_fecha6"],2), round(g["pool_medio"],0), nomes])
            if g["teste_fecha6"] > 0.05:
                for c in range(1,6): ws2.cell(ws2.max_row,c).fill = GOR
        for col,w in zip("ABCDE",[9,14,14,11,50]): ws2.column_dimensions[col].width=w

    wb.save(os.path.join(RAIZ, "Resultado", "arch_relatorios", "ARCH_MODULO4_RELATORIO.xlsx"))


# ═══════════════ PRINCIPAL ══════════════════════════════════════════════════

def main():
    dados = Dados()
    print(f"[dados] {len(dados.concs)} concursos | {len(dados.acumulado)} com prêmio acumulado")

    resultados = grupos = None
    fez = False

    if "--acerto-real" in sys.argv or "--tudo" in sys.argv:
        resultados = rastrear_acerto_real(dados); fez = True
    if "--combinar" in sys.argv or "--tudo" in sys.argv:
        grupos = combinar_hipoteses(dados, resultados); fez = True
    if "--quase" in sys.argv or "--tudo" in sys.argv:
        analisar_quase(dados); fez = True
    if "--premio" in sys.argv or "--tudo" in sys.argv:
        rastrear_premio(dados); fez = True

    if not fez:
        print("\nUso: --acerto-real | --combinar | --quase | --premio | --tudo")
        return

    if resultados or grupos:
        relatorio(dados, resultados, grupos)
        print(f"\n[OK] ARCH_MODULO4_RELATORIO.xlsx")


if __name__ == "__main__":
    main()
