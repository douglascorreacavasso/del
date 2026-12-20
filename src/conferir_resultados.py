# -*- coding: utf-8 -*-
"""
conferir_resultados.py - FECHA O CICLO: confere os chutes de cada tecnica
contra o resultado real e grava a taxa por tecnica.

Le:   Resultado/CHUTES_POR_TECNICA.xlsx (concurso, n1..n6, tecnica)
      pre_processados/dados_brutos/historico_mega_sena.xlsx (6 dezenas reais)
Grava: Resultado/conferencia/CONFERENCIA_TECNICAS.xlsx
      (recalcula do zero e SUBSTITUI o arquivo - nunca duplica)
"""
import os
import pandas as pd

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHUTES = os.path.join(RAIZ, "Resultado", "CHUTES_POR_TECNICA.xlsx")
HIST = os.path.join(RAIZ, "pre_processados", "dados_brutos", "historico_mega_sena.xlsx")
SAIDA = os.path.join(RAIZ, "Resultado", "conferencia", "CONFERENCIA_TECNICAS.xlsx")


def dezenas_reais():
    df = pd.read_excel(HIST, usecols=["Concurso"] + [f"Número {i}" for i in range(1, 7)]
                       if all(f"Número {i}" in pd.read_excel(HIST, nrows=0).columns
                              for i in range(1, 7)) else None)
    return df


def main():
    if not os.path.isfile(CHUTES):
        print("[AVISO] CHUTES_POR_TECNICA.xlsx nao encontrado - rode as tecnicas primeiro.")
        return 0
    ch = pd.read_excel(CHUTES, sheet_name=0)
    ch.columns = [str(c).strip().lower() for c in ch.columns]
    col_conc = next((c for c in ch.columns if "concur" in c), None)
    cols_n = [f"n{i}" for i in range(1, 7)]
    if col_conc is None or not all(c in ch.columns for c in cols_n):
        print(f"[AVISO] estrutura inesperada: {list(ch.columns)[:10]} - sem conferencia.")
        return 0
    hist = pd.read_excel(HIST)
    hc = next((c for c in hist.columns if "concur" in str(c).lower()), "Concurso")
    # dezenas reais podem estar em 6 colunas (N1..N6 / Numero i) OU em uma
    # coluna unica tipo "04, 05, 30, 33, 41, 52" - detectar e parsear
    col_dez = None
    for c in hist.columns:
        if c == hc:
            continue
        serie = hist[c].dropna()
        if len(serie) and isinstance(serie.iloc[0], str) and "," in serie.iloc[0]:
            col_dez = c
            break
    def parse_dezenas(r):
        if col_dez is not None:
            txt = r[col_dez]
            if isinstance(txt, str):
                vals = [int(x) for x in txt.replace(" ", "").split(",") if x]
                return vals if len(vals) == 6 else []
        vals = [r.get(f"N{i}") for i in range(1, 7)]
        vals = [v for v in vals if pd.notna(v)]
        return [int(v) for v in vals] if len(vals) == 6 else []
    hist[hc] = pd.to_numeric(hist[hc], errors="coerce")
    hist = hist.dropna(subset=[hc])
    reais = {int(r[hc]): sorted(parse_dezenas(r)) for _, r in hist.iterrows()}
    reais = {k: v for k, v in reais.items() if len(v) == 6}

    col_tec = next((c for c in ch.columns if c in ("tecnica", "técnica", "estrategia", "estratégia", "fonte")), "geral")
    ch[col_conc] = pd.to_numeric(ch[col_conc], errors="coerce")
    ch = ch.dropna(subset=[col_conc])

    linhas = []
    for tec, grp in ch.groupby(col_tec) if col_tec in ch.columns else [("geral", ch)]:
        ac, tot, coberto = 0, 0, 0
        for _, r in grp.iterrows():
            conc = int(r[col_conc])
            if conc not in reais:
                continue
            reais_set = set(reais[conc])
            chute = {int(r[c]) for c in cols_n if pd.notna(r[c]) and 1 <= int(r[c]) <= 60}
            ac += len(chute & reais_set)
            tot += len(chute)
            coberto += int(len(chute & reais_set) >= 4)
        if tot:
            linhas.append({"tecnica": tec, "concursos_conferidos": grp[col_conc].nunique(),
                           "acertos_totais": ac, "dezenas_chutadas": tot,
                           "taxa_por_6": round(6 * ac / tot, 4),
                           "jogos_com_4plus": coberto})
    out = pd.DataFrame(linhas).sort_values("taxa_por_6", ascending=False) if linhas else pd.DataFrame()
    os.makedirs(os.path.dirname(SAIDA), exist_ok=True)
    with pd.ExcelWriter(SAIDA, engine="openpyxl") as w:
        out.to_excel(w, sheet_name="Taxa_por_Tecnica", index=False)
    print(f"[OK] {len(out)} tecnicas conferidas -> {os.path.relpath(SAIDA, RAIZ)}")
    if not out.empty:
        topo = out.iloc[0]
        print(f"     melhor taxa fora-da-janela: {topo['tecnica']} = {topo['taxa_por_6']}/6")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
