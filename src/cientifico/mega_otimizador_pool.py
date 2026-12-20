# -*- coding: utf-8 -*-
"""
MEGA OTIMIZADOR DE POOL
========================
Ferramenta permanente. Roda sempre que a base atualizar.

NÃO tenta prever a Mega-Sena. Assume a aleatoriedade como hipótese de trabalho
e resolve o problema que RESTA: dado que você vai jogar um pool de K dezenas,
qual é o melhor conjunto de K possível segundo o histórico?

O QUE FAZ:
  1. SENSIBILIDADE      — cada dezena do pool é indispensável, neutra ou fraca?
  2. MATRIZ SUBSTITUIÇÃO— quais trocas (tirar X, pôr Y) melhoram, validadas
                          fora da amostra
  3. 6 ALGORITMOS       — hill climbing, simulated annealing, tabu search,
                          genético, cross-entropy, beam search
  4. RANKING DEZENAS    — importância real (quantos algoritmos escolhem cada uma)
  5. NÚCLEO INEVITÁVEL  — dezenas presentes nos pools mínimos (≠ frequência)
  6. BASELINES HONESTOS — compara tudo com top-K frequência e pools aleatórios

METODOLOGIA:
  Todo resultado é validado em TESTE (30% final da base, nunca visto no treino)
  e comparado com 400 pools aleatórios. Sem isso, otimização vira overfit.

Uso:  python mega_otimizador_pool.py
      python mega_otimizador_pool.py --k 32          (tamanho do pool)
      python mega_otimizador_pool.py --pool 1,2,3,.. (pool próprio para auditar)
"""
import os, sys, re, json, math
from collections import Counter
from datetime import datetime

try:
    import numpy as np
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
except ImportError:
    print("pip install openpyxl numpy"); sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
SEED = 2024


def _json_safe(o):
    if hasattr(o, "item"): return o.item()
    if isinstance(o, (set, frozenset)): return sorted(o)
    return str(o)


# ─────────────────────────── carga ──────────────────────────────────────────

def carregar_base():
    cam = os.path.join(RAIZ, "dados_sena", "saida_tratada.xlsx")
    if not os.path.isfile(cam):
        print(f"[ERRO] base não encontrada: {cam}"); sys.exit(1)
    wb = openpyxl.load_workbook(cam, read_only=True, data_only=True)
    ws = wb["MegasenaEpreCal"]
    reais = {}
    for r in list(ws.iter_rows(values_only=True))[1:]:
        try:
            c = int(r[0])
            n = set(int(x) for x in re.findall(r'\d{1,2}', str(r[2])) if 1 <= int(x) <= 60)
            if len(n) == 6: reais[c] = n
        except Exception:
            pass
    return reais


def carregar_pool_projeto():
    cam = os.path.join(RAIZ, "Resultado", "pool_v2_output.json")
    if os.path.isfile(cam):
        try:
            return sorted(int(x) for x in json.load(open(cam))["pool"])
        except Exception:
            pass
    return None


# ─────────────────────────── métricas ───────────────────────────────────────

class Avaliador:
    """Cobertura média e taxa de fechamento, vetorizadas."""
    def __init__(self, jogos):
        self.M = np.zeros((len(jogos), 61), dtype=np.int8)
        for i, v in enumerate(jogos):
            for x in v: self.M[i, x] = 1
        self.n = len(jogos)

    def cobertura(self, pool):
        return float(self.M[:, list(pool)].sum(1).mean())

    def fecha6(self, pool):
        return float((self.M[:, list(pool)].sum(1) == 6).mean())


# ─────────────────────────── algoritmos ─────────────────────────────────────

def hill_climbing(av, K, inicio, rng, restarts=8):
    melhor = None
    for r in range(restarts):
        p = list(inicio) if r == 0 else list(rng.choice(60, K, replace=False) + 1)
        f = av.cobertura(p); mudou = True
        while mudou:
            mudou = False
            fora = [x for x in range(1, 61) if x not in p]
            for i in range(K):
                for m in fora:
                    c = p[:i] + [m] + p[i+1:]
                    v = av.cobertura(c)
                    if v > f + 1e-12:
                        p, f = c, v; mudou = True; break
                if mudou: break
        if melhor is None or f > melhor[1]: melhor = (sorted(p), f)
    return [int(x) for x in melhor[0]]


def simulated_annealing(av, K, inicio, rng, iters=20000):
    p = list(inicio); f = av.cobertura(p); bp, bf = list(p), f
    for it in range(iters):
        T = 0.5 * (1 - it / iters) + 1e-6
        i = int(rng.integers(0, K)); m = int(rng.integers(1, 61))
        if m in p: continue
        c = p[:i] + [m] + p[i+1:]; v = av.cobertura(c)
        if v > f or rng.random() < math.exp((v - f) / T):
            p, f = c, v
            if f > bf: bp, bf = list(p), f
    return [int(x) for x in sorted(bp)]


def tabu_search(av, K, inicio, rng, iters=1500, tenure=30):
    p = list(inicio); f = av.cobertura(p); bp, bf = list(p), f; tabu = {}
    for it in range(iters):
        mc = None; mv = -1
        fora = [x for x in range(1, 61) if x not in p]
        for _ in range(40):
            i = int(rng.integers(0, K)); m = int(rng.choice(fora))
            if tabu.get((p[i], m), 0) > it: continue
            c = p[:i] + [m] + p[i+1:]; v = av.cobertura(c)
            if v > mv: mv = v; mc = (c, p[i], m)
        if mc:
            p, f = mc[0], mv
            tabu[(mc[2], mc[1])] = it + tenure
            if f > bf: bp, bf = list(p), f
    return [int(x) for x in sorted(bp)]


def genetico(av, K, inicio, rng, pop=80, gers=60):
    popul = [sorted(rng.choice(60, K, replace=False) + 1) for _ in range(pop - 1)] + [list(inicio)]
    for _ in range(gers):
        fits = np.array([av.cobertura(p) for p in popul])
        idx = np.argsort(fits)[::-1]
        elite = [popul[i] for i in idx[:12]]
        novos = list(elite)
        while len(novos) < pop:
            a, b = rng.choice(len(elite), 2)
            pa, pb = set(elite[a]), set(elite[b])
            filho = list(pa & pb)
            resto = list((pa | pb) - set(filho)); rng.shuffle(resto)
            filho += resto[:K - len(filho)]
            while len(filho) < K:
                x = int(rng.integers(1, 61))
                if x not in filho: filho.append(x)
            if rng.random() < 0.25:
                i = int(rng.integers(0, K)); x = int(rng.integers(1, 61))
                if x not in filho: filho[i] = x
            novos.append(sorted(filho))
        popul = novos
    return [int(x) for x in sorted(max(popul, key=av.cobertura))]


def cross_entropy(av, K, rng, iters=60, amostras=150, elite_n=20):
    probs = np.ones(61) * K / 60; probs[0] = 0
    melhor = None
    for _ in range(iters):
        cand = []
        pr = probs[1:] / probs[1:].sum()
        for _ in range(amostras):
            s = sorted(rng.choice(np.arange(1, 61), K, replace=False, p=pr))
            cand.append((av.cobertura(s), s))
        cand.sort(key=lambda x: -x[0])
        if melhor is None or cand[0][0] > melhor[0]: melhor = cand[0]
        novo = np.zeros(61)
        for _, s in cand[:elite_n]:
            for x in s: novo[x] += 1
        novo /= elite_n
        probs = 0.7 * probs + 0.3 * novo
        probs = np.clip(probs, 1e-6, None); probs[0] = 0
    return [int(x) for x in sorted(melhor[1])]


def beam_search(av, K, largura=12):
    beam = [([], 0.0)]
    for _ in range(K):
        cand = []
        for p, _ in beam:
            for m in range(1, 61):
                if m in p: continue
                c = p + [m]; cand.append((c, av.cobertura(c)))
        cand.sort(key=lambda x: -x[1])
        vistos = set(); beam = []
        for c, v in cand:
            t = tuple(sorted(c))
            if t in vistos: continue
            vistos.add(t); beam.append((sorted(c), v))
            if len(beam) >= largura: break
    return [int(x) for x in beam[0][0]]


# ─────────────────────────── análises ───────────────────────────────────────

def sensibilidade(av, pool):
    base = av.cobertura(pool)
    out = []
    for n in pool:
        p2 = [x for x in pool if x != n]
        out.append((n, base - av.cobertura(p2)))
    out.sort(key=lambda x: -x[1])
    return out


def matriz_substituicao(av_tr, av_te, pool, topn=15):
    fora = [x for x in range(1, 61) if x not in pool]
    base_tr = av_tr.cobertura(pool); base_te = av_te.cobertura(pool)
    trocas = []
    for n in pool:
        p2 = [x for x in pool if x != n]
        for m in fora:
            p3 = p2 + [m]
            g_tr = av_tr.cobertura(p3) - base_tr
            if g_tr > 0:
                trocas.append((n, m, g_tr, av_te.cobertura(p3) - base_te))
    trocas.sort(key=lambda x: -x[2])
    return trocas[:topn]


def nucleo_inevitavel(reais, concs, ate, K, W=10):
    """Dezenas que menos ficam FORA dos pools mínimos (≠ frequência)."""
    fora = Counter()
    for i in range(ate - W):
        u = set()
        for c in concs[i:i+W]: u |= reais[c]
        for d in set(range(1, 61)) - u: fora[d] += 1
    return [int(x) for x in sorted(sorted(range(1, 61), key=lambda d: fora[d])[:K])], fora


# ─────────────────────────── principal ──────────────────────────────────────

def main():
    K = 32
    pool_usuario = None
    for i, a in enumerate(sys.argv):
        if a == "--k" and i+1 < len(sys.argv): K = int(sys.argv[i+1])
        if a == "--pool" and i+1 < len(sys.argv):
            pool_usuario = sorted(int(x) for x in sys.argv[i+1].split(","))

    print("\n" + "="*70)
    print("  MEGA OTIMIZADOR DE POOL")
    print("="*70 + "\n")

    reais = carregar_base()
    concs = sorted(reais); N = len(concs); CORTE = int(N * 0.7)
    TR = [reais[c] for c in concs[:CORTE]]
    TE = [reais[c] for c in concs[CORTE:]]
    av_tr, av_te = Avaliador(TR), Avaliador(TE)
    rng = np.random.default_rng(SEED)

    pool0 = pool_usuario or carregar_pool_projeto()
    if pool0 is None:
        f = Counter()
        for v in TR: f.update(v)
        pool0 = sorted([d for d, _ in f.most_common(K)])
        print("[aviso] pool do projeto não encontrado — usando top-K frequência\n")
    K = len(pool0)

    print(f"[base] {N} concursos (c{concs[0]}..c{concs[-1]})")
    print(f"[split] treino {len(TR)} | teste {len(TE)} (nunca visto)")
    print(f"[pool] {K} dezenas: {pool0}\n")

    # 1. sensibilidade
    print("="*70)
    print("  1) SENSIBILIDADE — contribuição de cada dezena")
    print("="*70)
    sens = sensibilidade(av_tr, pool0)
    med = np.mean([d for _, d in sens]); dp = np.std([d for _, d in sens])
    for n, d in sens:
        cl = ("INDISPENSÁVEL" if d > med + dp else
              "útil" if d > med else
              "neutro" if d > med - dp else "FRACO")
        print(f"    {n:>2}: {d:+.5f}   {cl}")
    fracos = [n for n, d in sens if d <= med - dp]
    print(f"\n  Candidatas a troca: {fracos}")

    # 2. matriz de substituição
    print("\n" + "="*70)
    print("  2) MATRIZ DE SUBSTITUIÇÃO — trocas validadas fora da amostra")
    print("="*70)
    trocas = matriz_substituicao(av_tr, av_te, pool0)
    ok = sum(1 for *_, gte in trocas if gte > 0)
    print(f"    {'troca':<12} {'ganho treino':>13} {'ganho TESTE':>13}")
    for n, m, gtr, gte in trocas[:10]:
        print(f"    {n:>2} → {m:<6} {gtr:>+13.5f} {gte:>+13.5f}  {'✓' if gte > 0 else '✗'}")
    print(f"\n  Confirmadas no teste: {ok}/{len(trocas)} (acaso esperado: {len(trocas)//2})")

    # 3. algoritmos
    print("\n" + "="*70)
    print("  3) OTIMIZAÇÃO — 6 algoritmos")
    print("="*70)
    print("  (rodando... pode levar 1-2 min)")
    res = {}
    res["Hill Climbing"]       = hill_climbing(av_tr, K, pool0, rng)
    res["Simulated Annealing"] = simulated_annealing(av_tr, K, pool0, rng)
    res["Tabu Search"]         = tabu_search(av_tr, K, pool0, rng)
    res["Algoritmo Genético"]  = genetico(av_tr, K, pool0, rng)
    res["Cross-Entropy"]       = cross_entropy(av_tr, K, rng)
    res["Beam Search"]         = beam_search(av_tr, K)
    f = Counter()
    for v in TR: f.update(v)
    res["Top-K frequência"] = sorted([d for d, _ in f.most_common(K)])
    nucleo, fora_cnt = nucleo_inevitavel(reais, concs, CORTE, K)
    res["Núcleo inevitável"] = nucleo
    res["Pool original"] = pool0

    aleat = [av_te.cobertura(sorted(rng.choice(60, K, replace=False) + 1)) for _ in range(400)]
    m_al, s_al = float(np.mean(aleat)), float(np.std(aleat))

    print(f"\n  {'algoritmo':<24} {'treino':>9} {'TESTE':>9} {'z':>7} {'fecha6':>8}")
    print("  " + "-"*60)
    ordenado = sorted(res.items(), key=lambda x: -av_te.cobertura(x[1]))
    for nome, p in ordenado:
        cte = av_te.cobertura(p)
        print(f"  {nome:<24} {av_tr.cobertura(p):>9.4f} {cte:>9.4f} "
              f"{(cte-m_al)/s_al:>+7.2f} {100*av_te.fecha6(p):>7.2f}%")
    print(f"  {'ALEATÓRIO (400)':<24} {'—':>9} {m_al:>9.4f} {'—':>7}")

    campeao_nome, campeao = ordenado[0]
    v = av_te.cobertura(campeao)
    batem = sum(1 for a in aleat if a >= v)
    print(f"\n  CAMPEÃO: {campeao_nome}")
    print(f"    {campeao}")
    print(f"    Pools aleatórios que igualam: {batem}/400 = {100*batem/400:.1f}%")
    if batem > 40:
        print(f"    ⚠ ganho pequeno — {100*batem/400:.0f}% do acaso chega no mesmo lugar")

    # 4. ranking de dezenas
    print("\n" + "="*70)
    print("  4) RANKING DE IMPORTÂNCIA DAS DEZENAS")
    print("="*70)
    votos = Counter()
    for nome, p in res.items():
        if nome != "Pool original": votos.update(p)
    n_alg = len(res) - 1
    nucleo_robusto = [d for d, v in votos.items() if v == n_alg]
    print(f"  Escolhidas por TODOS os {n_alg} métodos ({len(nucleo_robusto)} dezenas):")
    print(f"    {sorted(nucleo_robusto)}")
    novas = [d for d in nucleo_robusto if d not in pool0]
    if novas:
        print(f"  Dessas, NÃO estão no seu pool: {sorted(novas)}  ← candidatas a entrar")
    dispensaveis = [d for d in pool0 if votos.get(d, 0) <= 2]
    print(f"  Do seu pool, escolhidas por <=2 métodos: {sorted(dispensaveis)}  ← candidatas a sair")

    # 5. relatório
    escrever_excel(res, ordenado, av_tr, av_te, sens, trocas, votos, n_alg,
                   pool0, m_al, s_al, aleat, campeao, campeao_nome)

    estado = {
        "gerado": datetime.now().isoformat(),
        "base_ate": concs[-1], "K": K,
        "pool_original": pool0,
        "campeao": {"metodo": campeao_nome, "pool": campeao,
                    "cobertura_teste": av_te.cobertura(campeao),
                    "z_vs_aleatorio": (v - m_al) / s_al},
        "todos_metodos": {k: {"pool": p, "teste": av_te.cobertura(p)} for k, p in res.items()},
        "nucleo_robusto": sorted(nucleo_robusto),
        "candidatas_entrar": sorted(novas),
        "candidatas_sair": sorted(dispensaveis),
        "trocas_validadas": [{"sai": n, "entra": m, "ganho_teste": g}
                             for n, m, _, g in trocas if g > 0],
    }
    out = os.path.join(RAIZ, "Resultado", "otimizador_pool_output.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(estado, open(out, "w", encoding="utf-8"),
              ensure_ascii=False, indent=2, default=_json_safe)
    print(f"\n[OK] MEGA_OTIMIZADOR_POOL.xlsx + {os.path.basename(out)}")
    print("="*70 + "\n")


def escrever_excel(res, ordenado, av_tr, av_te, sens, trocas, votos, n_alg,
                   pool0, m_al, s_al, aleat, campeao, campeao_nome):
    wb = openpyxl.Workbook()
    HF = Font(bold=True, color="FFFFFF"); HFIL = PatternFill("solid", fgColor="1A3A5C")
    OK = PatternFill("solid", fgColor="D4EDDA"); GOR = PatternFill("solid", fgColor="FFE066")
    BAD = PatternFill("solid", fgColor="F8D7DA"); AL = Alignment(horizontal="center")
    def cab(ws, cols):
        ws.append(cols)
        for c in ws[1]: c.font = HF; c.fill = HFIL; c.alignment = AL

    ws = wb.active; ws.title = "RANKING_METODOS"
    cab(ws, ["metodo", "cob_treino", "cob_TESTE", "z_vs_aleatorio", "fecha6_teste", "pool"])
    for nome, p in ordenado:
        cte = av_te.cobertura(p)
        ws.append([nome, round(av_tr.cobertura(p), 5), round(cte, 5),
                   round((cte - m_al) / s_al, 2), round(100 * av_te.fecha6(p), 3),
                   " ".join(f"{x:02d}" for x in p)])
        fill = OK if nome == campeao_nome else None
        if fill:
            for c in range(1, 7): ws.cell(ws.max_row, c).fill = fill
    ws.append(["ALEATÓRIO (400 amostras)", "", round(m_al, 5), 0.0, "", ""])
    batem = sum(1 for a in aleat if a >= av_te.cobertura(campeao))
    ws.append([])
    ws.append([f"Pools aleatórios que igualam o campeão: {batem}/400 = {100*batem/400:.1f}%"])
    for col, w in zip("ABCDEF", [24, 12, 12, 14, 13, 60]): ws.column_dimensions[col].width = w

    ws2 = wb.create_sheet("SENSIBILIDADE")
    cab(ws2, ["dezena", "contribuicao", "classificacao"])
    med = np.mean([d for _, d in sens]); dp = np.std([d for _, d in sens])
    for n, d in sens:
        cl = ("INDISPENSAVEL" if d > med + dp else "util" if d > med
              else "neutro" if d > med - dp else "FRACO")
        ws2.append([n, round(d, 6), cl])
        r = ws2.max_row
        if cl == "INDISPENSAVEL":
            for c in range(1, 4): ws2.cell(r, c).fill = OK
        elif cl == "FRACO":
            for c in range(1, 4): ws2.cell(r, c).fill = BAD
    for col, w in zip("ABC", [10, 14, 16]): ws2.column_dimensions[col].width = w

    ws3 = wb.create_sheet("SUBSTITUICOES")
    cab(ws3, ["sai", "entra", "ganho_treino", "ganho_TESTE", "confirmada"])
    for n, m, gtr, gte in trocas:
        ws3.append([n, m, round(gtr, 6), round(gte, 6), "SIM" if gte > 0 else "nao"])
        if gte > 0:
            for c in range(1, 6): ws3.cell(ws3.max_row, c).fill = OK
    for col, w in zip("ABCDE", [8, 8, 14, 14, 12]): ws3.column_dimensions[col].width = w

    ws4 = wb.create_sheet("IMPORTANCIA_DEZENAS")
    cab(ws4, ["dezena", "votos_metodos", "no_pool_atual", "recomendacao"])
    for d in range(1, 61):
        v = votos.get(d, 0)
        no_pool = "SIM" if d in pool0 else ""
        rec = ("MANTER" if v == n_alg and d in pool0 else
               "ENTRAR" if v == n_alg else
               "SAIR" if d in pool0 and v <= 2 else "")
        ws4.append([d, v, no_pool, rec])
        r = ws4.max_row
        if rec == "ENTRAR":
            for c in range(1, 5): ws4.cell(r, c).fill = GOR
        elif rec == "SAIR":
            for c in range(1, 5): ws4.cell(r, c).fill = BAD
        elif rec == "MANTER":
            for c in range(1, 5): ws4.cell(r, c).fill = OK
    for col, w in zip("ABCD", [10, 14, 14, 14]): ws4.column_dimensions[col].width = w

    _d = os.path.join(RAIZ, "Resultado", "funis_compressao"); os.makedirs(_d, exist_ok=True); wb.save(os.path.join(_d, "MEGA_OTIMIZADOR_POOL.xlsx"))


if __name__ == "__main__":
    main()
