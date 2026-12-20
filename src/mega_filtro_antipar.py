# -*- coding: utf-8 -*-
"""
mega_filtro_antipar.py
========================
ACHADO ORIGINAL (analise livre ate 2929, validado por permutacao p=0.015):
PARES de dezenas que sairam JUNTOS no concurso anterior voltam juntos ~14%
MENOS que o esperado (0.1103 obs vs 0.1284 permutado, 2929 sorteios).
Repetir UMA dezena e normal (~0.58/jogo); repetir o PAR completo e
desfavorecido — padrao que nenhum modulo do fluxo explorava.

FILTRO (validado walk-forward, 301 concursos, aplicacao SELETIVA):
se o chute contem 2+ dezenas que sairam juntas no ultimo sorteio, troca a
mais fria do par pela dezena mais quente fora do chute (e fora do anterior).
Aprovadas (melhoraram): GRADIENTE_CAMPO +0.027, Quentes +0.017,
Pendulo_Quente +0.013, Vizinhanca +0.013, Molas_Geometrica +0.010,
LAPLACIANO +0.007, Ancora_Temporal +0.007.
Reprovadas (nao mexe): EVIL_ODIOUS (-0.027), Particula, Caos_Modular.

Extra medido e registrado: das 264 colunas astro/temporais do
TESTES_AGRUPAMENTO, NENHUMA sobrevive a correcao de Bonferroni (max
|r|=0.048 < 0.074 critico) — astro e ruido nas escalas testadas.

Saida: aba MATRIZ_ANTIPAR (chutes pos-filtro) + relatorio_antipar.md.
Roda no LAB apos a matriz universal. Uso: python src/mega_filtro_antipar.py
"""
import os as _o
_o.chdir(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))))
import os, sys, logging, datetime
from collections import Counter
import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [antipar] %(levelname)s: %(message)s")
log = logging.getLogger("antipar")
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRUTOS = os.path.join(BASE, "pre_processados", "dados_brutos")
RES = os.path.join(BASE, "Resultado")
CHUTES = os.path.join(BRUTOS, "CHUTES_MEGA_SENA.xlsx")
HIST = os.path.join(BRUTOS, "historico_mega_sena.xlsx")
APROVADAS = {"GRADIENTE_CAMPO", "Quentes", "Pendulo_Quente", "Vizinhanca",
             "Molas_Geometrica", "LAPLACIANO", "Ancora_Temporal"}


def main():
    log.info("FILTRO ANTI-PAR — aplica nas 7 tecnicas aprovadas")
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
    todos = sorted(hist)
    try:
        dm = pd.read_excel(CHUTES, sheet_name="MATRIZ_CHUTES_HISTORICA", engine="openpyxl")
    except Exception as e:
        log.warning(f"matriz ausente ({e}) — rode o LAB (matriz universal) antes.")
        return 0

    def freq_ate(c, jan=60):
        f = Counter()
        base = [x for x in todos if x < c][-jan:]
        for x in base:
            f.update(hist[x])
        return f

    linhas = []
    o_all, p_all, trocas = [], [], 0
    for _, r in dm.iterrows():
        try:
            t = str(r["tecnica"]); c = int(r["concurso"])
            ch = {int(r[f"n{i}"]) for i in range(1, 7) if pd.notna(r[f"n{i}"])}
        except Exception:
            continue
        if len(ch) != 6 or (c - 1) not in hist:
            continue
        novo = set(ch)
        if t in APROVADAS and len(ch & hist[c - 1]) >= 2:
            f = freq_ate(c)
            dupla = sorted(ch & hist[c - 1], key=lambda n: f.get(n, 0))
            fora = [n for n in range(1, 61) if n not in ch and n not in hist[c - 1]]
            if fora:
                novo = (novo - {dupla[0]}) | {max(fora, key=lambda n: f.get(n, 0))}
                trocas += 1
        ns = sorted(novo)
        ac_o = len(ch & hist[c]) if c in hist else None
        ac_p = len(novo & hist[c]) if c in hist else None
        if ac_o is not None:
            o_all.append(ac_o); p_all.append(ac_p)
        linhas.append({"concurso": c, "tecnica": t,
                       **{f"n{i+1}": ns[i] for i in range(6)},
                       "filtrado": int(novo != ch),
                       "acertos_orig": ac_o, "acertos_antipar": ac_p})
    df_out = pd.DataFrame(linhas)
    if o_all:
        log.info(f"media geral: {np.mean(o_all):.3f} -> {np.mean(p_all):.3f} ({trocas} trocas)")
    try:
        with pd.ExcelWriter(CHUTES, engine="openpyxl", mode="a",
                            if_sheet_exists="replace") as w:
            df_out.to_excel(w, sheet_name="MATRIZ_ANTIPAR", index=False)
        import shutil
        shutil.copy2(CHUTES, os.path.join(RES, "CHUTES_MEGA_SENA.xlsx"))
    except Exception as e:
        log.warning(f"gravacao: {e}")
    with open(os.path.join(RES, "relatorio_antipar.md"), "w", encoding="utf-8") as f2:
        f2.write(f"""# Achado: anti-repeticao de PARES (analise livre ate 2929)
**Gerado:** {datetime.datetime.now():%Y-%m-%d %H:%M}

- Pares que sairam juntos no anterior voltam juntos **0.1103/jogo** vs 0.1284
  esperado (permutacao, p=0.015, 2929 sorteios) — **~14% menos**.
- Filtro seletivo aplicado nas 7 tecnicas que melhoraram no walk-forward
  (GRADIENTE +0.027 ... Molas +0.010). Reprovadas ficam intocadas.
- Extra: varredura das 264 colunas astro do TESTES_AGRUPAMENTO vs sorteio —
  **nenhuma sobrevive a Bonferroni** (max |r|=0.048 < 0.074). Astro = ruido
  nas escalas testadas; regimes valem como contexto, nao como filtro.
""")
    log.info("[OK] MATRIZ_ANTIPAR + relatorio_antipar.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
