# -*- coding: utf-8 -*-
"""
MEGA REPRESENTACOES — Laboratório das 15 Representações Alternativas
=====================================================================
Roda as representações que NENHUMA das 44 técnicas do projeto usa.
Cada uma é medida na série real E em controles aleatórios — sem isso,
qualquer número parece significativo.

AS 15 REPRESENTAÇÕES (com o z medido na sessão anterior):
  GAPS       entropia dos intervalos              z=+1.51  ← melhor
  MODULAR    classes mod 7 / 11 / 13              z=+1.33 / -0.15 / +0.32
  CAOS       dimensão de correlação (Takens)      z=+0.88
  SIMETRIA   quebra sob permutação de rótulos     z=+0.63
  FÍSICA     centro de massa / inércia / momento  z=-1.20 / -0.67 / +0.24
  CAMPO      potencial acumulado com decaimento   z=+0.13
  CONSERV.   menor autovalor (invariante)         z=+0.10
  SVD        resíduo sem os top-5 componentes     z=-0.42
  NEGATIVO   entropia do padrão de ausências      z=-0.58
  KOLMOGOROV compressão da série de gaps          z=-0.31
  GAPS-CORR  correlação entre concursos           z=-1.05

SAÍDA:
  1. MEGA_REPRESENTACOES.xlsx — histórico completo, todas as métricas por
     concurso, ranking das representações, evolução temporal
  2. Chute para o próximo concurso, construído a partir das representações
     que tiveram melhor z (ponderado pela evidência, não por fé)

HONESTIDADE: nenhuma representação passou de z=+1.51 (limiar de significância
é 2.0). O chute gerado NÃO tem vantagem comprovada sobre escolha aleatória.
O programa reporta isso em toda execução — não esconde o resultado.

Uso:  python mega_representacoes.py
      python mega_representacoes.py --controles 100
"""
import os, sys, re, json, lzma, math
from collections import Counter, defaultdict
from datetime import datetime

try:
    import numpy as np
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
except ImportError:
    print("pip install openpyxl numpy"); sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
N_CTRL = 40
SEED = 123456
PRIM = {2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59}


def _js(o):
    if hasattr(o, "item"): return o.item()
    if isinstance(o, (set, frozenset)): return sorted(o)
    if isinstance(o, np.ndarray): return o.tolist()
    return str(o)


# ═══════════════════════ CARGA ══════════════════════════════════════════════

def carregar():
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


# ═══════════ AS 15 REPRESENTAÇÕES (cada uma: lista de jogos -> float) ════════

def r_gaps_entropia(V):
    """GAPS: entropia da distribuição de intervalos entre dezenas."""
    ent = []
    for v in V:
        g = np.diff(sorted(v)).astype(float)
        p = g / g.sum() if g.sum() > 0 else g
        ent.append(-np.sum(p * np.log(p + 1e-12)))
    return float(np.mean(ent))

def r_gaps_autocorr(V):
    """GAPS: o vetor de intervalos de um concurso prevê o do seguinte?"""
    G = np.array([np.diff(sorted(v)) for v in V], dtype=float)
    cs = []
    for i in range(len(G) - 1):
        if G[i].std() > 0 and G[i+1].std() > 0:
            cs.append(np.corrcoef(G[i], G[i+1])[0, 1])
    return float(abs(np.mean(cs))) if cs else 0.0

def _r_mod(V, m):
    cnt = Counter()
    for v in V:
        for x in v: cnt[x % m] += 1
    p = np.array([cnt.get(k, 0) for k in range(m)], dtype=float)
    p = p / p.sum() if p.sum() > 0 else p
    return float(np.std(p) * m)

def r_mod7(V):  return _r_mod(V, 7)
def r_mod11(V): return _r_mod(V, 11)
def r_mod13(V): return _r_mod(V, 13)

def r_centro(V):
    """FÍSICA: variabilidade do centro de massa do jogo."""
    return float(np.std([np.mean(sorted(v)) for v in V]))

def r_inercia(V):
    """FÍSICA: momento de inércia em torno do centro."""
    I = []
    for v in V:
        s = np.array(sorted(v), dtype=float)
        I.append(float(np.sum((s - s.mean()) ** 2)))
    return float(np.std(I))

def r_momento_angular(V):
    """FÍSICA: L = r × p usando posição ordenada."""
    L = []
    for v in V:
        s = np.array(sorted(v), dtype=float)
        L.append(float(np.sum((s - s.mean()) * (np.arange(1, 7) - 3.5))))
    return float(abs(np.mean(L)))

def r_takens(V, dim=3, tau=1, rng=None):
    """CAOS: dimensão de correlação do atrator reconstruído (Takens)."""
    rng = rng or np.random.default_rng(SEED)
    S = np.array([sum(v) for v in V], dtype=float)
    if S.std() == 0: return 0.0
    S = (S - S.mean()) / S.std()
    n = len(S) - dim * tau
    if n < 50: return 0.0
    X = np.array([[S[i + k * tau] for k in range(dim)] for i in range(n)])
    idx = rng.choice(n, min(400, n), replace=False)
    X = X[idx]
    D = np.sqrt(((X[:, None, :] - X[None, :, :]) ** 2).sum(-1))
    iu = np.triu_indices_from(D, 1); d = D[iu]
    r1, r2 = np.percentile(d, 10), np.percentile(d, 40)
    c1 = (d < r1).mean(); c2 = (d < r2).mean()
    return float(np.log(c2 / c1) / np.log(r2 / r1)) if c1 > 0 and r1 > 0 else 0.0

def r_simetria(V, rng=None):
    """SIMETRIA: se o sorteio é justo, permutar rótulos não muda a estatística."""
    rng = rng or np.random.default_rng(SEED)
    base = np.array([sum(v) for v in V], dtype=float).std()
    devs = []
    for _ in range(15):
        perm = rng.permutation(60) + 1
        mapa = {i + 1: int(perm[i]) for i in range(60)}
        devs.append(np.array([sum(mapa[x] for x in v) for v in V], dtype=float).std())
    m = np.mean(devs)
    return float(abs(base - m) / m) if m > 0 else 0.0

def r_svd_residuo(V):
    """SVD: o sinal está no resíduo após remover os 5 componentes principais?"""
    M = np.zeros((len(V), 60))
    for i, v in enumerate(V):
        for x in v: M[i, x-1] = 1
    U, S, Vt = np.linalg.svd(M - M.mean(0), full_matrices=False)
    res = (U[:, 5:] * S[5:]) @ Vt[5:]
    serie = res.sum(1)
    if serie.std() == 0: return 0.0
    return float(abs(np.corrcoef(serie[:-1], serie[1:])[0, 1]))

def r_ausentes(V):
    """NEGATIVO: entropia do padrão das 54 dezenas AUSENTES."""
    cnt = Counter()
    for v in V:
        cnt[tuple(sum(1 for x in range(1, 61) if x not in v and (x-1)//10 == z)
                  for z in range(6))] += 1
    p = np.array(list(cnt.values()), dtype=float); p /= p.sum()
    return float(-np.sum(p * np.log(p)))

def r_campo(V):
    """CAMPO: cada concurso deixa potencial que decai; onde cai o próximo?"""
    lam = 0.05; pot = np.zeros(61); score = []
    for v in V:
        s = pot[1:]
        if s.std() > 0:
            score.append(float(np.mean([(pot[x] - s.mean()) / s.std() for x in v])))
        pot *= math.exp(-lam)
        for x in v:
            for d in range(1, 61): pot[d] += 1 / (1 + abs(d - x))
    return float(abs(np.mean(score))) if score else 0.0

def r_conservacao(V):
    """CONSERVAÇÃO: menor autovalor = direção mais invariante."""
    F = []
    for v in V:
        s = sorted(v)
        F.append([sum(v), np.std(s), s[-1]-s[0], sum(1 for x in v if x % 2 == 0),
                  np.mean(np.diff(s)), len([x for x in v if x <= 30])])
    F = np.array(F, dtype=float)
    F = (F - F.mean(0)) / (F.std(0) + 1e-12)
    return float(np.linalg.eigvalsh(np.cov(F.T)).min())

def r_kolmogorov(V):
    """KOLMOGOROV: compressibilidade da série de gaps."""
    b = bytearray()
    for v in V:
        for g in np.diff(sorted(v)): b.append(min(int(g), 255))
    if not b: return 0.0
    return len(lzma.compress(bytes(b), preset=6)) / len(b)


REPRESENTACOES = [
    ("GAPS: entropia dos intervalos",        r_gaps_entropia,  "gaps"),
    ("GAPS: correlação entre concursos",     r_gaps_autocorr,  "gaps"),
    ("MODULAR: classes mod 7",               r_mod7,           "modular"),
    ("MODULAR: classes mod 11",              r_mod11,          "modular"),
    ("MODULAR: classes mod 13",              r_mod13,          "modular"),
    ("FÍSICA: centro de massa",              r_centro,         "fisica"),
    ("FÍSICA: momento de inércia",           r_inercia,        "fisica"),
    ("FÍSICA: momento angular",              r_momento_angular,"fisica"),
    ("CAOS: dimensão de correlação (Takens)",r_takens,         "caos"),
    ("SIMETRIA: quebra sob permutação",      r_simetria,       "simetria"),
    ("SVD: resíduo sem top-5",               r_svd_residuo,    "svd"),
    ("NEGATIVO: entropia das ausências",     r_ausentes,       "negativo"),
    ("CAMPO: potencial acumulado",           r_campo,          "campo"),
    ("CONSERVAÇÃO: menor autovalor",         r_conservacao,    "conservacao"),
    ("KOLMOGOROV: compressão dos gaps",      r_kolmogorov,     "kolmogorov"),
]


# ═══════════════════════ MOTOR DE TESTE ═════════════════════════════════════

def testar(func, V, rng, n_ctrl):
    """Mede na série real e em n_ctrl séries aleatórias. Retorna z, p, etc."""
    try:
        obs = float(func(V, rng=rng) if "rng" in func.__code__.co_varnames else func(V))
    except Exception as e:
        return {"erro": str(e)[:60]}
    ctrl = []
    n = len(V)
    for _ in range(n_ctrl):
        fake = [set(rng.choice(60, 6, replace=False) + 1) for _ in range(n)]
        try:
            ctrl.append(float(func(fake, rng=rng) if "rng" in func.__code__.co_varnames
                              else func(fake)))
        except Exception:
            pass
    if len(ctrl) < 10: return {"erro": "controles insuficientes"}
    ctrl = np.array(ctrl)
    m, s = float(ctrl.mean()), float(ctrl.std())
    z = (obs - m) / s if s > 0 else 0.0
    p = float((np.abs(ctrl - m) >= abs(obs - m)).mean())
    return {"observado": obs, "ctrl_media": m, "ctrl_desvio": s,
            "z": z, "p_value": p, "n_ctrl": len(ctrl),
            "significativo": bool(abs(z) > 2.0 and p < 0.05)}


# ═══════════════════════ SÉRIE HISTÓRICA POR CONCURSO ═══════════════════════

def metricas_por_concurso(reais, concs):
    """Calcula as métricas de representação para CADA concurso individualmente."""
    linhas = []
    for i, c in enumerate(concs):
        v = reais[c]; s = sorted(v); g = np.diff(s).astype(float)
        p = g / g.sum() if g.sum() > 0 else g
        linhas.append({
            "concurso": c,
            "dezenas": " ".join(f"{x:02d}" for x in s),
            "gap_entropia": round(float(-np.sum(p * np.log(p + 1e-12))), 5),
            "gap_medio": round(float(g.mean()), 3),
            "gap_max": int(g.max()),
            "mod7_dominante": int(Counter(x % 7 for x in v).most_common(1)[0][0]),
            "centro_massa": round(float(np.mean(s)), 3),
            "inercia": round(float(np.sum((np.array(s) - np.mean(s)) ** 2)), 1),
            "momento_angular": round(float(np.sum((np.array(s, dtype=float) - np.mean(s))
                                                  * (np.arange(1, 7) - 3.5))), 3),
            "soma": int(sum(v)),
            "amplitude": int(s[-1] - s[0]),
            "primos": len(v & PRIM),
            "pares": sum(1 for x in v if x % 2 == 0),
        })
    return linhas


# ═══════════════════════ CHUTE PONDERADO PELA EVIDÊNCIA ═════════════════════

def gerar_chute(reais, concs, resultados, rng, k=6):
    """
    Constrói um chute usando as representações com melhor z.
    O peso de cada uma é proporcional a max(z,0) — representação sem
    evidência recebe peso zero, não entra.
    """
    score = np.zeros(61)
    usadas = []
    ult = concs[-120:]

    for nome, res in resultados.items():
        if "z" not in res: continue
        z = res["z"]
        if z <= 0: continue                    # sem evidência = sem peso
        w = min(z / 2.0, 1.0)                  # normaliza (z=2 → peso máximo)
        usadas.append((nome, z, w))

        if nome.startswith("GAPS: entropia"):
            # favorece dezenas que produzem gaps de entropia típica
            alvo = np.mean([r_gaps_entropia([reais[c]]) for c in ult])
            for d in range(1, 61):
                viz = [c for c in ult if any(abs(d - x) <= 3 for x in reais[c])]
                if viz: score[d] += w * len(viz) / len(ult)
        elif nome.startswith("MODULAR: classes mod 7"):
            cnt = Counter()
            for c in ult:
                for x in reais[c]: cnt[x % 7] += 1
            tot = sum(cnt.values())
            for d in range(1, 61):
                score[d] += w * (1 - cnt.get(d % 7, 0) / tot * 7) * 0.5
        elif nome.startswith("CAOS"):
            somas = [sum(reais[c]) for c in ult]
            alvo = float(np.median(somas))
            for d in range(1, 61):
                score[d] += w * (1 - abs(d * 6 - alvo) / max(alvo, 1)) * 0.3
        elif nome.startswith("SIMETRIA"):
            for d in range(1, 61):
                score[d] += w * 0.1
        elif nome.startswith("FÍSICA: momento angular"):
            cm = np.mean([np.mean(sorted(reais[c])) for c in ult])
            for d in range(1, 61):
                score[d] += w * (1 - abs(d - cm) / 60) * 0.3
        elif nome.startswith("CAMPO"):
            pot = np.zeros(61)
            for c in ult:
                pot *= math.exp(-0.05)
                for x in reais[c]:
                    for dd in range(1, 61): pot[dd] += 1 / (1 + abs(dd - x))
            if pot[1:].std() > 0:
                z_ = (pot - pot[1:].mean()) / pot[1:].std()
                for d in range(1, 61): score[d] += w * float(-z_[d]) * 0.2
        elif nome.startswith("CONSERVAÇÃO"):
            for d in range(1, 61):
                score[d] += w * 0.05

    if score[1:].std() == 0:
        # nenhuma representação com evidência — chute uniforme, e diz isso
        chute = sorted(int(x) for x in rng.choice(np.arange(1, 61), k, replace=False))
        return chute, usadas, True

    ordem = sorted(range(1, 61), key=lambda d: -score[d])
    return sorted(ordem[:k]), usadas, False


# ═══════════════════════ PRINCIPAL ══════════════════════════════════════════

def main():
    n_ctrl = N_CTRL
    for i, a in enumerate(sys.argv):
        if a == "--controles" and i + 1 < len(sys.argv): n_ctrl = int(sys.argv[i+1])

    print("\n" + "=" * 78)
    print("  MEGA REPRESENTAÇÕES — 15 representações fora das 44 técnicas")
    print("=" * 78 + "\n")

    reais = carregar()
    concs = sorted(reais)
    V = [reais[c] for c in concs]
    rng = np.random.default_rng(SEED)
    print(f"[base] {len(concs)} concursos (c{concs[0]}..c{concs[-1]})")
    print(f"[protocolo] {n_ctrl} controles aleatórios por representação\n")

    print("  " + "-" * 74)
    print(f"  {'representação':<40} {'real':>10} {'acaso':>10} {'z':>7}")
    print("  " + "-" * 74)
    resultados = {}
    for nome, func, fam in REPRESENTACOES:
        r = testar(func, V, rng, n_ctrl)
        if "erro" in r:
            print(f"  {nome:<40} ERRO: {r['erro']}"); continue
        r["familia"] = fam
        resultados[nome] = r
        flag = "★" if r["significativo"] else ""
        print(f"  {nome:<40} {r['observado']:>10.4f} {r['ctrl_media']:>10.4f} "
              f"{r['z']:>+7.2f} {flag}")

    sig = [n for n, r in resultados.items() if r.get("significativo")]
    print("  " + "-" * 74)
    print(f"\n  Significativas (|z|>2 e p<0.05): {len(sig)} de {len(resultados)}")
    if sig:
        for n in sig: print(f"    ★ {n}: z={resultados[n]['z']:+.2f}")
    else:
        print("    Nenhuma. O maior |z| foi "
              f"{max(abs(r['z']) for r in resultados.values()):.2f} "
              "(limiar de significância: 2.00)")

    # série histórica
    print(f"\n[histórico] calculando métricas para os {len(concs)} concursos...")
    hist = metricas_por_concurso(reais, concs)

    # chute
    prox = concs[-1] + 1
    chute, usadas, uniforme = gerar_chute(reais, concs, resultados, rng)
    print(f"\n" + "=" * 78)
    print(f"  CHUTE PARA O CONCURSO {prox}")
    print("=" * 78)
    print(f"  {' '.join(f'{x:02d}' for x in chute)}")
    if uniforme:
        print("  (nenhuma representação teve z>0 — chute uniforme)")
    else:
        print(f"\n  Construído a partir de {len(usadas)} representações com z>0:")
        for nome, z, w in sorted(usadas, key=lambda x: -x[1]):
            print(f"    {nome:<40} z={z:+.2f} peso={w:.3f}")
    print(f"\n  AVISO HONESTO: nenhuma representação atingiu significância")
    print(f"  estatística (|z|>2). Este chute NÃO tem vantagem comprovada")
    print(f"  sobre escolher 6 números ao acaso. Ele é o melhor uso possível")
    print(f"  das representações medidas — que é diferente de ser bom.")

    escrever_excel(resultados, hist, chute, prox, usadas, concs)

    estado = {
        "gerado": datetime.now().isoformat(),
        "base_ate": concs[-1], "proximo": prox,
        "chute": chute,
        "representacoes": {n: {k: v for k, v in r.items() if k != "familia"}
                           for n, r in resultados.items()},
        "significativas": sig,
        "aviso": "nenhuma representação atingiu |z|>2; chute sem vantagem comprovada",
    }
    out = os.path.join(RAIZ, "Resultado", "representacoes_output.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(estado, open(out, "w", encoding="utf-8"),
              ensure_ascii=False, indent=2, default=_js)
    print(f"\n[OK] MEGA_REPRESENTACOES.xlsx + representacoes_output.json")
    print("=" * 78 + "\n")


def escrever_excel(resultados, hist, chute, prox, usadas, concs):
    wb = openpyxl.Workbook()
    HF = Font(bold=True, color="FFFFFF"); HFIL = PatternFill("solid", fgColor="1A3A5C")
    OK = PatternFill("solid", fgColor="D4EDDA"); GOR = PatternFill("solid", fgColor="FFE066")
    BAD = PatternFill("solid", fgColor="F8D7DA"); AL = Alignment(horizontal="center")
    def cab(ws, cols):
        ws.append(cols)
        for c in ws[1]: c.font = HF; c.fill = HFIL; c.alignment = AL

    # ABA 1 — chute
    ws = wb.active; ws.title = "CHUTE_PROXIMO"
    cab(ws, ["concurso_alvo", "d1", "d2", "d3", "d4", "d5", "d6"])
    ws.append([prox] + chute)
    for c in range(1, 8): ws.cell(2, c).fill = GOR
    ws.append([])
    ws.append(["Representações usadas (z>0):"])
    for nome, z, w in sorted(usadas, key=lambda x: -x[1]):
        ws.append([nome, round(z, 3), round(w, 3)])
    ws.append([])
    ws.append(["AVISO: nenhuma representação atingiu |z|>2 (significância)."])
    ws.append(["Este chute não tem vantagem comprovada sobre escolha aleatória."])
    for col, w in zip("ABCDEFG", [40, 8, 8, 8, 8, 8, 8]): ws.column_dimensions[col].width = w

    # ABA 2 — ranking
    ws2 = wb.create_sheet("RANKING_REPRESENTACOES")
    cab(ws2, ["representacao", "familia", "observado", "acaso_media", "acaso_desvio",
              "z", "p_value", "significativo"])
    for nome, r in sorted(resultados.items(), key=lambda x: -abs(x[1].get("z", 0))):
        ws2.append([nome, r.get("familia", ""), round(r["observado"], 5),
                    round(r["ctrl_media"], 5), round(r["ctrl_desvio"], 5),
                    round(r["z"], 3), round(r["p_value"], 4),
                    "SIM" if r.get("significativo") else "nao"])
        fill = OK if r.get("significativo") else (GOR if abs(r["z"]) > 1.2 else BAD)
        for c in range(1, 9): ws2.cell(ws2.max_row, c).fill = fill
    for col, w in zip("ABCDEFGH", [40, 12, 12, 13, 13, 9, 10, 13]):
        ws2.column_dimensions[col].width = w

    # ABA 3 — histórico completo
    ws3 = wb.create_sheet("HISTORICO_METRICAS")
    campos = list(hist[0].keys())
    cab(ws3, campos)
    for h in hist:
        ws3.append([h[k] for k in campos])
    for col, w in zip("ABCDEFGHIJKLM", [10, 22] + [13] * 11):
        ws3.column_dimensions[col].width = w

    # ABA 4 — evolução por bloco
    ws4 = wb.create_sheet("EVOLUCAO_POR_PERIODO")
    cab(ws4, ["bloco", "concursos", "gap_entropia", "centro_massa", "inercia", "soma"])
    B = 100
    for i in range(0, len(hist), B):
        sub = hist[i:i+B]
        if len(sub) < 20: continue
        ws4.append([f"c{sub[0]['concurso']}-{sub[-1]['concurso']}", len(sub),
                    round(float(np.mean([s["gap_entropia"] for s in sub])), 5),
                    round(float(np.mean([s["centro_massa"] for s in sub])), 3),
                    round(float(np.mean([s["inercia"] for s in sub])), 1),
                    round(float(np.mean([s["soma"] for s in sub])), 1)])
    for col, w in zip("ABCDEF", [16, 12, 14, 14, 12, 10]): ws4.column_dimensions[col].width = w

    # ABA 5 — o que cada representação significa
    ws5 = wb.create_sheet("EXPLICACAO")
    cab(ws5, ["representacao", "o_que_mede", "por_que_e_diferente"])
    for nome, oq, pq in [
        ("GAPS", "intervalos entre dezenas, não as dezenas", "o jogo vira 5 gaps"),
        ("MODULAR", "classes de congruência mod 7/11/13", "estrutura aritmética"),
        ("FÍSICA", "centro de massa, inércia, momento angular", "mecânica clássica"),
        ("CAOS", "dimensão do atrator (Takens)", "sistema dinâmico"),
        ("SIMETRIA", "quebra sob permutação de rótulos", "teoria de grupos"),
        ("SVD", "resíduo após remover componentes principais", "sinal no que sobra"),
        ("NEGATIVO", "padrão das 54 ausentes", "ausência em vez de presença"),
        ("CAMPO", "potencial acumulado com decaimento", "campo físico"),
        ("CONSERVAÇÃO", "menor autovalor = invariante", "lei de conservação"),
        ("KOLMOGOROV", "compressibilidade dos gaps", "complexidade algorítmica"),
    ]:
        ws5.append([nome, oq, pq])
    for col, w in zip("ABC", [18, 44, 32]): ws5.column_dimensions[col].width = w

    _d = os.path.join(RAIZ, "Resultado", "representacoes"); os.makedirs(_d, exist_ok=True); wb.save(os.path.join(_d, "MEGA_REPRESENTACOES.xlsx"))


if __name__ == "__main__":
    main()
