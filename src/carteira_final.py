# -*- coding: utf-8 -*-
"""
carteira_final.py - FUNDO DE CARTEIRA: recebe os pools de TODAS as tecnicas
e responde: com N jogos de orcamento, quais jogos maximizam a cobertura
garantida (quantas dezenas dos pools ficam cobertas - set-cover guloso).

Le:   Resultado/CHUTES_POR_TECNICA.xlsx (chutes por tecnica)
Grava: Resultado/carteira/CARTEIRA_FINAL.xlsx (substitui - nunca duplica)
"""
import os
import pandas as pd

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHUTES = os.path.join(RAIZ, "Resultado", "CHUTES_POR_TECNICA.xlsx")
SAIDA = os.path.join(RAIZ, "Resultado", "carteira", "CARTEIRA_FINAL.xlsx")
N_JOGOS = 10          # orcamento padrao: 10 jogos


def main():
    if not os.path.isfile(CHUTES):
        print("[AVISO] CHUTES_POR_TECNICA.xlsx nao encontrado - rode as tecnicas antes.")
        return 0
    ch = pd.read_excel(CHUTES, sheet_name=0)
    ch.columns = [str(c).strip().lower() for c in ch.columns]
    col_conc = next((c for c in ch.columns if "concur" in c), None)
    cols_n = [f"n{i}" for i in range(1, 7)]
    col_tec = next((c for c in ch.columns if c in ("tecnica", "técnica", "estrategia", "estratégia", "fonte")), "geral")
    if col_conc is None or not all(c in ch.columns for c in cols_n):
        print(f"[AVISO] estrutura inesperada: {list(ch.columns)[:10]}")
        return 0
    ult = int(pd.to_numeric(ch[col_conc], errors="coerce").max())
    ult_df = ch[ch[col_conc] == ult]

    # pool por tecnica: dezenas mais sugeridas no ultimo concurso
    pools = {}
    if col_tec in ult_df.columns:
        for tec, grp in ult_df.groupby(col_tec):
            freq = pd.Series(grp[cols_n].values.ravel()).value_counts()
            pools[str(tec)] = [int(x) for x in freq.index[:15] if 1 <= x <= 60]
    if not pools:
        freq = pd.Series(ult_df[cols_n].values.ravel()).value_counts()
        pools["consenso_geral"] = [int(x) for x in freq.index[:20] if 1 <= x <= 60]

    universo = sorted({n for pool in pools.values() for n in pool})
    if len(universo) < 6:
        print("[AVISO] universo de dezenas pequeno demais para carteira.")
        return 0

    # set-cover guloso: cada jogo cobre o maximo de (dezena, fonte) ainda nao coberto
    restante = {(n, t) for t, pool in pools.items() for n in pool}
    jogos, coberturas = [], []
    for _ in range(N_JOGOS):
        jogo = []
        ganho = {}
        while len(jogo) < 6:
            melhor, melhor_val = None, -1
            for n in universo:
                if n in jogo:
                    continue
                val = sum(1 for t in pools if (n, t) in restante)
                # bonus de espalhamento entre faixas (anti-consenso leve)
                faixas = len(set((x - 1) // 10 for x in jogo + [n]))
                score = val + 0.3 * faixas
                if score > melhor_val:
                    melhor, melhor_val = n, score
            if melhor is None or melhor_val <= 0:
                resto = [n for n in universo if n not in jogo]
                if not resto:
                    break
                melhor = resto[0]
            jogo.append(melhor)
            for t in pools:
                restante.discard((melhor, t))
        if len(jogo) == 6:
            jogos.append(sorted(jogo))
            coberturas.append(sum(1 for n in jogo if any(n in pools[t] for t in pools)))
        else:
            break

    os.makedirs(os.path.dirname(SAIDA), exist_ok=True)
    with pd.ExcelWriter(SAIDA, engine="openpyxl") as w:
        pd.DataFrame({"jogo": [" ".join(map(str, j)) for j in jogos],
                      "dezenas_de_pool_cobertas": coberturas}).to_excel(
            w, sheet_name="Carteira", index=False)
        pd.DataFrame({"tecnica": list(pools), "pool_top15": [", ".join(map(str, p)) for p in pools.values()]}
                     ).to_excel(w, sheet_name="Pools_por_Tecnica", index=False)
    media = sum(coberturas) / len(coberturas) if coberturas else 0
    print(f"[OK] carteira de {len(jogos)} jogos (orcamento {N_JOGOS}) para o concurso {ult + 1} "
          f"-> {os.path.relpath(SAIDA, RAIZ)} | cobertura media de pool por jogo: {media:.1f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
