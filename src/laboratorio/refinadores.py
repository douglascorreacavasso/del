# -*- coding: utf-8 -*-
"""
refinadores.py — REFINADORES COEXISTENTES (agregar, nunca substituir)
======================================================================
Escopo do Doug (item 4): o refinador greedy NÃO é removido. Adiciona-se um
ILP verdadeiro (PuLP). Os dois COEXISTEM e são comparados automaticamente,
registrando: entrada, saída, dezenas removidas/mantidas, diferença, ganho,
tempo e impacto. No futuro o sistema aprende quando usar cada um.

Ambos são REFINADORES: só melhoram a saída do funil, nunca decidem sozinhos.
"""
import time
import numpy as np

try:
    import pulp
    TEM_PULP = True
except Exception:
    TEM_PULP = False


def refinador_greedy(grupo, votos, tamanho=20):
    """REFINADOR EXISTENTE (mantido). Seleciona por maior voto ponderado."""
    t0 = time.time()
    ordenado = sorted(grupo, key=lambda d: -votos.get(d, 0))
    saida = sorted(ordenado[:tamanho])
    return {
        "metodo": "greedy",
        "entrada": sorted(grupo),
        "saida": saida,
        "removidas": sorted(set(grupo) - set(saida)),
        "mantidas": saida,
        "score": round(sum(votos.get(d, 0) for d in saida), 4),
        "tempo_ms": round((time.time()-t0)*1000, 2),
        "criterio": "top-voto ponderado (refino, não decisão)",
    }


def refinador_ilp(grupo, votos, tamanho=20, cobertura_fontes=None):
    """REFINADOR NOVO (ILP real via PuLP). Maximiza voto total do subconjunto
    de tamanho fixo; se cobertura_fontes for dado, também premia diversidade
    de fontes cobertas (contribuição exclusiva)."""
    t0 = time.time()
    if not TEM_PULP:
        return {"metodo": "ilp", "erro": "PuLP indisponível", "saida": [],
                "tempo_ms": 0}
    grupo = sorted(grupo)
    prob = pulp.LpProblem("refino_ilp", pulp.LpMaximize)
    x = {d: pulp.LpVariable(f"x_{d}", cat="Binary") for d in grupo}
    # objetivo: maximizar voto; bônus de cobertura de fontes se fornecido
    obj = pulp.lpSum(votos.get(d, 0) * x[d] for d in grupo)
    if cobertura_fontes:
        # variáveis de fonte coberta (recompensa diversidade)
        fontes = sorted({f for fs in cobertura_fontes.values() for f in fs})
        y = {f: pulp.LpVariable(f"y_{f}", cat="Binary") for f in fontes}
        for f in fontes:
            dz = [d for d in grupo if f in cobertura_fontes.get(d, [])]
            if dz:
                prob += y[f] <= pulp.lpSum(x[d] for d in dz)
        obj += 0.05 * pulp.lpSum(y[f] for f in fontes)
    prob += obj
    prob += pulp.lpSum(x[d] for d in grupo) == min(tamanho, len(grupo))
    prob.solve(pulp.PULP_CBC_CMD(msg=0))
    saida = sorted(d for d in grupo if x[d].value() and x[d].value() > 0.5)
    return {
        "metodo": "ilp",
        "entrada": grupo,
        "saida": saida,
        "removidas": sorted(set(grupo) - set(saida)),
        "mantidas": saida,
        "score": round(sum(votos.get(d, 0) for d in saida), 4),
        "tempo_ms": round((time.time()-t0)*1000, 2),
        "status": pulp.LpStatus[prob.status],
        "criterio": "ILP: maximiza voto + diversidade de fontes (refino)",
    }


def comparar_refinadores(grupo, votos, tamanho=20, cobertura_fontes=None):
    """roda os dois e devolve comparação automática (item 4 do escopo)."""
    g = refinador_greedy(grupo, votos, tamanho)
    i = refinador_ilp(grupo, votos, tamanho, cobertura_fontes)
    dif = sorted(set(g["saida"]) ^ set(i.get("saida", [])))
    ganho = round(i.get("score", 0) - g["score"], 4) if i.get("saida") else 0
    return {
        "greedy": g,
        "ilp": i,
        "diferenca_dezenas": dif,
        "ganho_ilp_sobre_greedy": ganho,
        "concordancia": len(set(g["saida"]) & set(i.get("saida", []))),
        "vencedor": ("ilp" if ganho > 0 else "greedy" if ganho < 0 else "empate"),
        "leitura": (f"ILP e greedy concordam em {len(set(g['saida']) & set(i.get('saida', [])))} "
                    f"de {tamanho}; ganho ILP {ganho:+.4f}"),
    }


# ---------- CONTRIBUIÇÃO MARGINAL (item 11) ----------
def contribuicao_marginal(picks_alvo, reais_alvo=None):
    """mede quanto cada fonte contribui de forma EXCLUSIVA.
    picks_alvo: {fonte: set(dezenas)}. Se reais_alvo dado, mede exclusividade
    sobre acertos; senão, sobre as dezenas apontadas."""
    from collections import Counter
    cont = Counter()
    for dz in picks_alvo.values():
        for d in dz:
            cont[d] += 1
    marg = {}
    for f, dz in picks_alvo.items():
        alvo_set = set(dz) & set(reais_alvo) if reais_alvo else set(dz)
        # exclusividade: dezenas que só esta fonte (ou poucas) apontam
        excl = sum(1.0 / cont[d] for d in alvo_set) if alvo_set else 0
        marg[f] = round(excl, 4)
    return dict(sorted(marg.items(), key=lambda x: -x[1]))


if __name__ == "__main__":
    votos = {d: np.random.rand() for d in range(1, 41)}
    grupo = list(range(1, 41))
    comp = comparar_refinadores(grupo, votos, 20)
    print("greedy:", comp["greedy"]["saida"])
    print("ilp   :", comp["ilp"]["saida"], comp["ilp"].get("status"))
    print("leitura:", comp["leitura"])
