# -*- coding: utf-8 -*-
"""
filtro_anticonsenso.py - aplica a UNICA vantagem matematica real numa
loteria justa: mesma chance de acertar, MAIS dinheiro se acertar.

Para cada jogo sugerido, se ele tiver padrao popular (3+ consecutivos,
muito concentrado, muitas datas 1-31), troca as dezenas problematas por
dezenas espalhadas fora do jogo. Mude apenas o jogo, nunca a base.

Le:   pre_processados/dados_brutos/CHUTES_MEGA_SENA.xlsx (abas MegaFormula_*)
Grava: aba Jogo_AntiConsenso no mesmo arquivo + Resultado/filtro_anticonsenso.md
"""
import os
import pandas as pd
import openpyxl

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NL = chr(10)
PRINCIPAL = os.path.join(RAIZ, "pre_processados", "dados_brutos", "CHUTES_MEGA_SENA.xlsx")
REL = os.path.join(RAIZ, "Resultado", "filtro_anticonsenso.md")

ABAS = ["MegaFormula_Combinado", "MegaFormula_5Polos", "Jogo_Final",
        "MegaFormula_Vizinhanca", "MegaFormula_Ancora_Astro"]


def extrair_jogos(df):
    """Extrai jogos de 6 dezenas (1-60) de forma generica:
    aceita 6 colunas numericas OU texto tipo '04, 05, 30, 33, 41, 52',
    com cabecalhos variados. Devolve (jogos, colunas_usadas)."""
    jogos = []
    # tentativa 1: coluna unica com todas as dezenas separadas por virgula
    for c in df.columns:
        serie = df[c].dropna().astype(str)
        if len(serie) and serie.str.contains(",").mean() > 0.8 and serie.iloc[0].count(",") == 5:
            for txt in serie:
                try:
                    vals = [int(x) for x in txt.replace(" ", "").split(",") if x]
                except ValueError:
                    continue
                if len(vals) == 6 and len(set(vals)) == 6 and all(1 <= v <= 60 for v in vals):
                    jogos.append(sorted(vals))
            if jogos:
                return jogos, [c]
    # tentativa 2: 6 colunas numericas (ou coerciveis) com valores 1-60
    cols = []
    for c in df.columns:
        co = pd.to_numeric(df[c], errors="coerce").dropna()
        if len(co) and co.between(1, 60).mean() > 0.9 and not str(c).lower().startswith(("concur", "data", "acert")):
            cols.append(c)
    if len(cols) >= 6:
        cols = cols[:6]
        for _, r in df[cols].iterrows():
            co = pd.to_numeric(r, errors="coerce").dropna()
            vals = [int(x) for x in co if 1 <= int(x) <= 60]
            if len(vals) == 6 and len(set(vals)) == 6:
                jogos.append(sorted(vals))
    return jogos, cols


def tem_padrao_popular(jogo):
    cons = sum(1 for a, b in zip(jogo, jogo[1:]) if b - a == 1)
    if cons >= 2:                      # 3+ consecutivos (a>=2 pares seguidos)
        return True
    datas = sum(1 for x in jogo if x <= 31)
    if datas >= 5:                     # quase tudo data -> cheio de apostador
        return True
    faixas = len(set((x - 1) // 10 for x in jogo))
    if faixas <= 2:                    # concentrado em <=2 faixas de 10
        return True
    return False


def ajustar(jogo):
    """Troca no maximo 2 dezenas por espalhadas frias fora do jogo."""
    novo = list(jogo)
    trocas = 0
    fora = [n for n in range(1, 61) if n not in novo]
    # prioriza dezenas altas (32-60, menos escolhidas como data)
    fora.sort(key=lambda n: (n < 32, n))
    for i in range(len(novo)):
        if trocas >= 2:
            break
        candidato = novo[:i] + novo[i + 1:]
        test = sorted(candidato + [fora[0]]) if fora else None
        if test and not tem_padrao_popular(test):
            novo[i] = fora.pop(0)
            trocas += 1
            novo = sorted(novo)
    return sorted(novo)


def main():
    """Le as abas MegaFormula (read-only, rapido) e grava arquivo proprio
    pequeno - NUNCA reabre/regrava o CHUTES_MEGA_SENA gigante."""
    if not os.path.isfile(PRINCIPAL):
        print("[AVISO] CHUTES_MEGA_SENA.xlsx nao encontrado - nada a filtrar.")
        return 0
    try:
        from openpyxl import load_workbook as _lw
        _wb = _lw(PRINCIPAL, read_only=True)
        _nomes = set(_wb.sheetnames)
        _wb.close()
        presentes = [a for a in ABAS if a in _nomes]
        if not presentes:
            print("[AVISO] nenhuma aba MegaFormula encontrada - nada a filtrar.")
            return 0
        dados = pd.read_excel(PRINCIPAL, sheet_name=presentes, nrows=400)
    except Exception as e:
        print(f"[AVISO] nao consegui ler as abas de chutes: {e}")
        return 0
    linhas, n_tot, n_ajust = [], 0, 0
    for aba, df in dados.items():
        if df is None or df.empty:
            continue
        jogos, _cols = extrair_jogos(df)
        for j in jogos[-6:]:
            n_tot += 1
            pop = tem_padrao_popular(j)
            final = ajustar(j) if pop else j
            n_ajust += 1 if pop else 0
            linhas.append({"origem": aba,
                           "jogo_original": ", ".join(map(str, j)),
                           "jogo_ajustado": ", ".join(map(str, final)),
                           "ajustado": "SIM" if pop else "nao"})
    out = pd.DataFrame(linhas)
    saida = os.path.join(RAIZ, "Resultado", "carteira", "JOGO_ANTICONSENSO.xlsx")
    os.makedirs(os.path.dirname(saida), exist_ok=True)
    with pd.ExcelWriter(saida, engine="openpyxl") as w:
        out.to_excel(w, sheet_name="Jogo_AntiConsenso", index=False)
    linhas_md = [
        "# Filtro Anti-Consenso",
        "",
        f"- Jogos examinados: {n_tot} (6 mais recentes por aba MegaFormula)",
        f"- Jogos com padrao popular ajustados: {n_ajust}",
        "- Regras: sem 3+ consecutivos; nao-concentrado (3+ faixas de 10); nao-tudo-data.",
        "  Troca no maximo 2 dezenas por espalhadas altas (32-60, menos apostadas).",
        "- Por que: mesma chance de acerto, menos divisao de premio se acertar",
        "  (consecutivos => ~20% menos ganhadores, medido no modulo M7).",
        f"- Detalhe: {os.path.relpath(saida, RAIZ)}",
    ]
    with open(REL, "w", encoding="utf-8") as f:
        f.write(NL.join(linhas_md) + NL)
    print(f"[OK] {n_ajust}/{n_tot} jogos ajustados -> {os.path.relpath(saida, RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
