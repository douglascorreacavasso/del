# -*- coding: utf-8 -*-
"""
mega_meta_analise_fontes.py
=============================
A "IA" QUE LE AS 52 FONTES UMA POR UMA E CRUZA (pedido do Doug):
varre todas as abas do CHUTES_POR_TECNICA.xlsx procurando padroes:
  1. ranking geral honesto (media, P>=1/2/3)
  2. REDUNDANCIA: correlacao de acertos entre fontes (quem acerta junto)
  3. COMPLEMENTARIDADE: a melhor dupla por uniao real (nao por media solo)
  4. MOMENTUM: acertar bem nos ultimos 10 prediz o proximo? (por fonte)
  5. DEZENAS CEGAS: numeros que a fonte nunca chuta
  6. META-ESTRATEGIA: "seguir a fonte mais quente" vs melhor fonte fixa
Grava aba META_ANALISE no proprio Excel + Resultado/relatorio_meta_fontes.md.
Roda no LAB apos o por-tecnica. Uso: python src/mega_meta_analise_fontes.py
"""
import os as _o
_o.chdir(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))))
import os, sys, logging, datetime, itertools
import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [meta-f] %(levelname)s: %(message)s")
log = logging.getLogger("metaf")
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALVO = os.path.join(BASE, "Resultado", "CHUTES_POR_TECNICA.xlsx")
HIST = os.path.join(BASE, "pre_processados", "dados_brutos", "historico_mega_sena.xlsx")
MD = os.path.join(BASE, "Resultado", "relatorio_meta_fontes.md")


def main():
    log.info("META-ANALISE das 52 fontes — lendo uma por uma")
    if not os.path.exists(ALVO):
        log.warning("CHUTES_POR_TECNICA.xlsx ausente — rode o por-tecnica antes.")
        return 0
    dfh = pd.read_excel(HIST, engine="openpyxl")
    hist = {}
    for _, r in dfh.iterrows():
        try:
            c = int(r["Concurso"])
        except Exception:
            continue
        ns = r.get("Números Sorteados", "")
        if isinstance(ns, str):
            nums = {int(t) for t in ns.replace(";", ",").split(",")
                    if t.strip().isdigit() and 1 <= int(t) <= 60}
            if len(nums) == 6:
                hist[c] = nums
    xls = pd.ExcelFile(ALVO, engine="openpyxl")
    fontes, chutes = {}, {}
    for aba in xls.sheet_names:
        if aba == "RESUMO" or aba == "META_ANALISE":
            continue
        d = xls.parse(aba)
        if "concurso" not in d.columns:
            continue
        s = d.dropna(subset=["acertos"]).set_index("concurso")["acertos"]
        if len(s) >= 60:
            fontes[aba] = s
            chutes[aba] = {int(r["concurso"]): {int(r[f"n{i}"]) for i in range(1, 7)}
                           for _, r in d.iterrows() if pd.notna(r.get("n6"))}
    log.info(f"{len(fontes)} fontes carregadas")
    achados = []

    # 2) redundancia: pares mais correlacionados (acertam JUNTOS)
    nomes = sorted(fontes)
    cor_top = []
    for a, b in itertools.combinations(nomes, 2):
        idx = fontes[a].index.intersection(fontes[b].index)
        if len(idx) >= 60:
            r = np.corrcoef(fontes[a].loc[idx], fontes[b].loc[idx])[0, 1]
            cor_top.append((r, a, b, len(idx)))
    cor_top.sort(reverse=True)
    if cor_top:
        r, a, b, n = cor_top[0]
        achados.append(f"REDUNDANCIA max: {a} x {b} (r={r:.2f}, n={n}) — acertam juntos; nao usar como dupla.")

    # 3) melhor dupla por UNIAO real
    melhor_uni = (0, None)
    for a, b in itertools.combinations(nomes, 2):
        comum = sorted(set(chutes[a]) & set(chutes[b]) & set(hist))
        if len(comum) >= 60:
            u = np.mean([len((chutes[a][c] | chutes[b][c]) & hist[c]) for c in comum])
            if u > melhor_uni[0]:
                melhor_uni = (u, (a, b, len(comum)))
    if melhor_uni[1]:
        a, b, n = melhor_uni[1]
        achados.append(f"MELHOR DUPLA por uniao: {a} + {b} = {melhor_uni[0]:.3f}/6 (n={n}; aleatorio 2j=1.200).")

    # 4) momentum por fonte: media dos ultimos 10 correlaciona com o proximo?
    moms = []
    for f, s in fontes.items():
        s = s.sort_index()
        mm = s.rolling(10).mean().shift(1)
        m = mm.notna()
        if m.sum() >= 50:
            r = np.corrcoef(mm[m], s[m])[0, 1]
            moms.append((abs(r), r, f))
    moms.sort(reverse=True)
    if moms:
        _, r, f = moms[0]
        sinal = "SIM (fraca)" if abs(r) > 0.12 else "NAO — acertos nao tem memoria"
        achados.append(f"MOMENTUM: maior |r|={moms[0][0]:.3f} ({f}); fase quente prediz proximo? {sinal}.")

    # 5) dezenas cegas
    cegas_top = []
    for f, ch in chutes.items():
        usados = set().union(*ch.values()) if ch else set()
        cegas = sorted(set(range(1, 61)) - usados)
        if cegas:
            cegas_top.append((len(cegas), f, cegas[:10]))
    cegas_top.sort(reverse=True)
    if cegas_top:
        n, f, ex = cegas_top[0]
        achados.append(f"DEZENAS CEGAS: {f} nunca chuta {n} dezenas (ex.: {ex}) — vies estrutural.")

    # 6) meta: seguir a mais quente vs melhor fixa
    concs = sorted(set.intersection(*[set(s.index) for s in fontes.values()]) & set(hist))
    if len(concs) >= 60:
        seg, fixa_nome = [], max(fontes, key=lambda f: fontes[f].mean())
        for i, c in enumerate(concs):
            if i < 12:
                continue
            quente = max(fontes, key=lambda f: fontes[f].loc[[x for x in concs[max(0,i-10):i]]].mean())
            seg.append(fontes[quente].loc[c])
        m_seg = float(np.mean(seg))
        m_fixa = float(fontes[fixa_nome].loc[concs].mean())
        winner = "SEGUIR A QUENTE" if m_seg > m_fixa else f"FICAR NA MELHOR FIXA ({fixa_nome})"
        achados.append(f"META: seguir a fonte quente={m_seg:.3f} vs melhor fixa={m_fixa:.3f} -> {winner}.")

    for a in achados:
        log.info("  * " + a)
    df_a = pd.DataFrame({"achado": achados})
    from openpyxl import load_workbook
    wb = load_workbook(ALVO)
    if "META_ANALISE" in wb.sheetnames:
        del wb["META_ANALISE"]
    wb.save(ALVO)
    with pd.ExcelWriter(ALVO, engine="openpyxl", mode="a", if_sheet_exists="replace") as w:
        df_a.to_excel(w, sheet_name="META_ANALISE", index=False)
    with open(MD, "w", encoding="utf-8") as f2:
        f2.write(f"# Meta-analise das {len(fontes)} fontes\n**Gerado:** "
                 f"{datetime.datetime.now():%Y-%m-%d %H:%M}\n\n" +
                 "\n".join(f"- {a}" for a in achados) + "\n")
    log.info(f"[OK] META_ANALISE + {MD}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
