# -*- coding: utf-8 -*-
"""
mega_exploracao_avancada.py
=============================
OS CAMINHOS NAO EXPLORADOS, medidos com walk-forward honesto.

EXPERIMENTO A — SET-COVER DE COMPLEMENTARIDADE
  A IA Cega provou que o sinal e coletivo (novelty). Aqui, em vez de pegar
  as melhores linhas individuais, escolhemos o PAR e o TRIO de tecnicas que
  maximizaram a COBERTURA CONJUNTA (uniao ∩ real) nos 30 concursos
  anteriores — e medimos no concurso seguinte (sem hindsight).
  Baselines: par das 2 melhores individuais; aleatorio (2 jogos=1.20,
  3 jogos=1.80).

EXPERIMENTO B — ESPELHO POS-PROCESSADOR
  Pega o chute historico de cada tecnica top e testa a regra: trocar o
  numero de MENOR frequencia recente pelo seu ESPELHO (25<->52) quando o
  espelho esta mais quente e ainda nao esta no chute. Mede original vs
  pos-processado nos mesmos concursos. Veredito por tecnica.

EXPERIMENTO C — ORDEM DE SAIDA DAS BOLAS (registro)
  O dado nao existe nas bases atuais (todas as listas vem ordenadas).
  A API da Caixa expoe 'dezenasSorteadasOrdemSorteio'; o ATUALIZAR DADOS
  pode passar a guarda-la (precisa internet na maquina do Doug).

SAIDAS: abas SET_COVER_CHUTES e EXPLORACAO_RESUMO no CHUTES e no
RESULTADOS.xlsx + Resultado/relatorio_exploracao_avancada.md

Uso:  python src/mega_exploracao_avancada.py
"""

import os as _o
_o.chdir(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))))

import os, sys, itertools, logging, datetime
from collections import Counter
import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [explora] %(levelname)s: %(message)s")
log = logging.getLogger("exp")

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRUTOS = os.path.join(BASE, "pre_processados", "dados_brutos")
RES = os.path.join(BASE, "Resultado")
CHUTES = os.path.join(BRUTOS, "CHUTES_MEGA_SENA.xlsx")
HIST = os.path.join(BRUTOS, "historico_mega_sena.xlsx")
RESULT_X = os.path.join(RES, "RESULTADOS.xlsx")

JANELA_COB = 30       # cobertura passada usada para escolher par/trio


def espelho(n):
    v = int(f"{n:02d}"[::-1])
    return v if 1 <= v <= 60 and v != n else None


def carregar_reais():
    df = pd.read_excel(HIST, engine="openpyxl")
    reais = {}
    for _, r in df.iterrows():
        try:
            c = int(r["Concurso"])
        except Exception:
            continue
        ns = r.get("Números Sorteados", "")
        if isinstance(ns, str):
            nums = {int(t) for t in ns.replace(";", ",").split(",")
                    if t.strip().isdigit() and 1 <= int(t) <= 60}
            if len(nums) == 6:
                reais[c] = nums
    return reais


def main():
    log.info("=" * 62)
    log.info("EXPLORACAO AVANCADA — set-cover + espelho pos-processador")
    log.info("=" * 62)
    reais = carregar_reais()
    dm = pd.read_excel(CHUTES, sheet_name="MATRIZ_CHUTES_HISTORICA", engine="openpyxl")
    tecnicas = [t for t in dm["tecnica"].unique() if t != "IA_COMBINADA"]

    # organiza: chutes[tec][conc] = set
    chutes = {t: {} for t in tecnicas}
    for _, r in dm.iterrows():
        t = r["tecnica"]
        if t == "IA_COMBINADA":
            continue
        try:
            c = int(r["concurso"])
            chutes[t][c] = {int(r[f"n{i}"]) for i in range(1, 7) if pd.notna(r[f"n{i}"])}
        except Exception:
            continue
    concs = sorted(c for c in dm["concurso"].unique() if c in reais)
    fut = int(dm["concurso"].max())

    # ============================ EXPERIMENTO A — SET-COVER
    log.info(f"[A] set-cover: {len(concs)} concursos, {len(tecnicas)} tecnicas, janela {JANELA_COB}")
    pares = list(itertools.combinations(tecnicas, 2))
    trios = list(itertools.combinations(tecnicas, 3))

    def cobertura_passada(combo, ate_idx):
        tot = n = 0
        for c in concs[max(0, ate_idx - JANELA_COB):ate_idx]:
            u = set().union(*(chutes[t].get(c, set()) for t in combo))
            if u:
                tot += len(u & reais[c]); n += 1
        return tot / max(n, 1)

    res = {"sc_par": [], "sc_trio": [], "top2": [], "melhor_solo": []}
    par_freq = Counter(); trio_freq = Counter()
    for idx in range(JANELA_COB + 5, len(concs)):
        c = concs[idx]
        real = reais[c]
        # acerto individual passado -> top2 baseline e melhor solo
        med = {t: np.mean([len(chutes[t].get(x, set()) & reais[x])
                           for x in concs[max(0, idx-JANELA_COB):idx]]) for t in tecnicas}
        rank = sorted(tecnicas, key=lambda t: -med[t])
        top2 = rank[:2]
        res["top2"].append(len(set().union(*(chutes[t].get(c, set()) for t in top2)) & real))
        res["melhor_solo"].append(len(chutes[rank[0]].get(c, set()) & real))
        # set-cover: melhor par/trio por cobertura conjunta passada
        best_p = max(pares, key=lambda p: cobertura_passada(p, idx))
        best_t = max(trios, key=lambda p: cobertura_passada(p, idx)) if idx % 3 == 0 else None
        par_freq[best_p] += 1
        res["sc_par"].append(len(set().union(*(chutes[t].get(c, set()) for t in best_p)) & real))
        if best_t:
            trio_freq[best_t] += 1
            res["sc_trio"].append(len(set().union(*(chutes[t].get(c, set()) for t in best_t)) & real))

    mA = {k: float(np.mean(v)) for k, v in res.items() if v}
    log.info(f"    par set-cover : {mA['sc_par']:.3f}/6  vs top2-individuais {mA['top2']:.3f}  (aleatorio 2j=1.200)")
    log.info(f"    trio set-cover: {mA.get('sc_trio', 0):.3f}/6  (aleatorio 3j=1.800)")
    log.info(f"    melhor solo   : {mA['melhor_solo']:.3f}/6  (aleatorio 1j=0.600)")
    par_final = max(pares, key=lambda p: cobertura_passada(p, len(concs)))
    trio_final = max(trios, key=lambda p: cobertura_passada(p, len(concs)))
    log.info(f"    PAR p/ {fut}: {par_final} | TRIO: {trio_final}")

    # ============================ EXPERIMENTO B — ESPELHO POS
    log.info("[B] espelho pos-processador nas top-5 tecnicas")
    hist_freq_cache = {}
    todos_reais = sorted(reais)

    def freq_ate(c):
        if c in hist_freq_cache:
            return hist_freq_cache[c]
        f = Counter()
        pos = todos_reais.index(c)
        for x in todos_reais[max(0, pos - 60):pos]:
            f.update(reais[x])
        hist_freq_cache[c] = f
        return f

    med_solo = {t: np.mean([len(chutes[t].get(x, set()) & reais[x]) for x in concs]) for t in tecnicas}
    top5 = sorted(tecnicas, key=lambda t: -med_solo[t])[:5]
    veredito_B = []
    for t in top5:
        orig, pos_ = [], []
        for c in concs:
            ch = chutes[t].get(c)
            if not ch:
                continue
            f = freq_ate(c)
            frio = min(ch, key=lambda n: f.get(n, 0))
            e = espelho(frio)
            novo = set(ch)
            if e and e not in ch and f.get(e, 0) > f.get(frio, 0):
                novo = (novo - {frio}) | {e}
            orig.append(len(ch & reais[c]))
            pos_.append(len(novo & reais[c]))
        veredito_B.append((t, float(np.mean(orig)), float(np.mean(pos_))))
        log.info(f"    {t:<20} original {np.mean(orig):.3f} -> espelhado {np.mean(pos_):.3f} "
                 f"({'MELHOROU' if np.mean(pos_) > np.mean(orig) else 'nao melhorou'})")

    # ============================ grava abas + relatorio
    rows_sc = []
    for nome, combo in [("PAR_SET_COVER", par_final), ("TRIO_SET_COVER", trio_final)]:
        u = sorted(set().union(*(chutes[t].get(fut, set()) for t in combo)))
        rows_sc.append({"tipo": nome, "tecnicas": " + ".join(combo),
                        "dezenas_uniao": ", ".join(f"{n:02d}" for n in u),
                        "qtd_dezenas": len(u), "concurso_alvo": fut})
    df_sc = pd.DataFrame(rows_sc)
    df_res = pd.DataFrame([
        {"experimento": "A_par_set_cover", "media/6": round(mA["sc_par"], 3),
         "baseline": "top2=%.3f, aleat2j=1.200" % mA["top2"]},
        {"experimento": "A_trio_set_cover", "media/6": round(mA.get("sc_trio", 0), 3),
         "baseline": "aleat3j=1.800"},
        {"experimento": "A_melhor_solo", "media/6": round(mA["melhor_solo"], 3),
         "baseline": "aleat1j=0.600"},
    ] + [{"experimento": f"B_espelho_{t}", "media/6": round(p, 3),
          "baseline": f"original={o:.3f}"} for t, o, p in veredito_B])
    for arq in (CHUTES, RESULT_X):
        try:
            if os.path.exists(arq):
                with pd.ExcelWriter(arq, engine="openpyxl", mode="a", if_sheet_exists="replace") as w:
                    df_sc.to_excel(w, sheet_name="SET_COVER_CHUTES", index=False)
                    df_res.to_excel(w, sheet_name="EXPLORACAO_RESUMO", index=False)
        except Exception as e:
            log.warning(f"{os.path.basename(arq)}: {e}")
    try:
        import shutil
        shutil.copy2(CHUTES, os.path.join(RES, "CHUTES_MEGA_SENA.xlsx"))
    except Exception:
        pass

    md = ["# Exploracao Avancada — o que nao tinhamos medido",
          f"\n**Gerado:** {datetime.datetime.now():%Y-%m-%d %H:%M} | alvo {fut}",
          "\n## A) Set-cover de complementaridade (walk-forward, escolha 100% no passado)",
          f"- Par set-cover: **{mA['sc_par']:.3f}/6** | top2 individuais: {mA['top2']:.3f} | aleatorio 2 jogos: 1.200",
          f"- Trio set-cover: **{mA.get('sc_trio', 0):.3f}/6** | aleatorio 3 jogos: 1.800",
          f"- Par p/ {fut}: `{' + '.join(par_final)}` | Trio: `{' + '.join(trio_final)}`",
          f"- Pares mais escolhidos no tempo: {par_freq.most_common(3)}",
          "\n## B) Espelho como pos-processador (troca o mais frio pelo espelho mais quente)"]
    for t, o, p in veredito_B:
        md.append(f"- {t}: {o:.3f} -> {p:.3f} ({'MELHOROU' if p > o else 'nao melhorou'})")
    md += ["\n## C) Ordem de saida das bolas",
           "- O dado NAO existe nas bases atuais (todas as listas estao ordenadas).",
           "- A API da Caixa expoe `dezenasSorteadasOrdemSorteio`. Proximo passo: o botao",
           "  ATUALIZAR DADOS passar a salvar essa coluna (precisa internet na sua maquina).",
           "\n> Leitura honesta: os numeros acima sao walk-forward. Compare sempre com o",
           "> aleatorio da mesma quantidade de jogos antes de se animar."]
    with open(os.path.join(RES, "relatorio_exploracao_avancada.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    log.info("CONCLUIDO — abas SET_COVER_CHUTES / EXPLORACAO_RESUMO gravadas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
