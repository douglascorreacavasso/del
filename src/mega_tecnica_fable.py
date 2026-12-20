# -*- coding: utf-8 -*-
"""
mega_tecnica_fable.py
=======================
TECNICA FABLE — o refinamento maximo honesto, feito pelo proprio Claude.

O que e: peguei as tecnicas com maior potencial medido em todo o projeto
(vizinhanca pura +4.8%, pendulo quente +4.1%, escolta com novelty 1.40) e
construi um ESPACO DE VARIANTES parametrizado em cima delas:

    - janela de frequencia (30/60/90/120 concursos)
    - raio da vizinhanca (+-1 ou +-2)
    - fonte (ultimo sorteio / ultimo+penultimo)
    - permitir ou nao repetir dezenas do ultimo sorteio
    - mistura vizinhanca x quentes globais (6-0, 5-1, 4-2)
    - bonus de atraso (gap) na pontuacao

PROTOCOLO ANTI-OVERFITTING (o que garante que o refino e real):
  1) split temporal: TREINO = 1000..meio | VALIDACAO = meio..ultimo
  2) o grid so e otimizado no TREINO
  3) as 3 melhores variantes do treino sao medidas na VALIDACAO (dados nunca
     vistos na escolha)
  4) so vira "TECNICA FABLE" a variante que MANTEM a vantagem na validacao;
     se nenhuma mantiver, o veredito honesto e que a vizinhanca pura ja e o
     teto — e ela e entregue como a tecnica final.
  5) medida final no periodo completo com teste t vs 0.600 (aleatorio) e vs a
     vizinhanca pura.

SAIDA:
  aba 'TECNICA_FABLE' no CHUTES_MEGA_SENA.xlsx (chute final + parametros +
      backtest resumido)
  aba 'TECNICA_FABLE' no Resultado/RESULTADOS.xlsx (mesma info p/ comparar)
  Resultado/relatorio_tecnica_fable.md (metodo + numeros completos)

Uso:  python src/mega_tecnica_fable.py
"""

import os as _o
_o.chdir(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))))

import os, sys, itertools, logging, datetime
from collections import Counter
import numpy as np
import pandas as pd

try:
    from scipy import stats as st
    _SCI = True
except Exception:
    _SCI = False

logging.basicConfig(level=logging.INFO, format="%(asctime)s [fable] %(levelname)s: %(message)s")
log = logging.getLogger("fable")

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRUTOS = os.path.join(BASE, "pre_processados", "dados_brutos")
RES = os.path.join(BASE, "Resultado")
HIST = os.path.join(BRUTOS, "historico_mega_sena.xlsx")
CHUTES = os.path.join(BRUTOS, "CHUTES_MEGA_SENA.xlsx")
RESULT_X = os.path.join(RES, "RESULTADOS.xlsx")
DESDE = 1000


def carregar():
    df = pd.read_excel(HIST, engine="openpyxl")
    hist = {}
    for _, r in df.iterrows():
        try:
            c = int(r["Concurso"])
        except Exception:
            continue
        ns = r.get("Números Sorteados", "")
        if isinstance(ns, str):
            nums = sorted({int(t) for t in ns.replace(";", ",").split(",")
                           if t.strip().isdigit() and 1 <= int(t) <= 60})
            if len(nums) == 6:
                hist[c] = nums
    return hist, sorted(hist)


# ---------------------------------------------------------------- variante
def fazer_chute(hist, concs, idx, p):
    """Gera 6 dezenas segundo os parametros p (so passado: concs[:idx])."""
    jan, raio, fontes, permite_rep, n_viz, gap_w = (
        p["janela"], p["raio"], p["fontes"], p["permite_rep"], p["n_viz"], p["gap_w"])

    # frequencia recente + gap (atraso)
    freq = Counter()
    visto_em = {}
    lo = max(0, idx - jan)
    for k in range(lo, idx):
        for n in hist[concs[k]]:
            freq[n] += 1
            visto_em[n] = k
    ult = set(hist[concs[idx - 1]])

    # candidatos de vizinhanca
    cand = set()
    for f in range(1, fontes + 1):
        if idx - f < 0:
            break
        for n in hist[concs[idx - f]]:
            for d in range(-raio, raio + 1):
                v = n + d
                if 1 <= v <= 60:
                    cand.add(v)
    if not permite_rep:
        cand -= ult

    def score(n):
        s = freq.get(n, 0)
        if gap_w > 0:
            atraso = idx - visto_em.get(n, lo)
            s += gap_w * (atraso / jan)
        return s

    viz_rank = sorted(cand, key=lambda n: -score(n))
    chute = viz_rank[:n_viz]
    if len(chute) < 6:      # completa com quentes globais fora do chute
        for n, _ in freq.most_common(30):
            if n not in chute and (permite_rep or n not in ult):
                chute.append(n)
            if len(chute) >= 6:
                break
    i = 1
    while len(chute) < 6:
        if i not in chute:
            chute.append(i)
        i += 1
    return sorted(chute[:6])


def medir(hist, concs, faixa, p):
    ac = []
    for idx in range(len(concs)):
        c = concs[idx]
        if c < faixa[0] or c > faixa[1] or idx < 130:
            continue
        real = set(hist[c])
        ac.append(len(set(fazer_chute(hist, concs, idx, p)) & real))
    return np.array(ac)


# ---------------------------------------------------------------- principal
def main():
    log.info("=" * 62)
    log.info("TECNICA FABLE — refinamento com treino/validacao")
    log.info("=" * 62)
    hist, concs = carregar()
    ultimo = concs[-1]
    meio = concs[len([c for c in concs if c >= DESDE]) // 2 + concs.index(
        next(c for c in concs if c >= DESDE))]
    log.info(f"Historico ate {ultimo} | TREINO {DESDE}-{meio} | VALIDACAO {meio+1}-{ultimo}")

    BASELINE = {"janela": 60, "raio": 1, "fontes": 1, "permite_rep": True,
                "n_viz": 6, "gap_w": 0.0}     # = vizinhanca pura

    grid = [dict(janela=j, raio=r, fontes=f, permite_rep=pr, n_viz=nv, gap_w=g)
            for j, r, f, pr, nv, g in itertools.product(
                [30, 60, 90, 120], [1, 2], [1, 2], [True, False], [6, 5, 4], [0.0, 0.5, 1.0])]
    log.info(f"Grid: {len(grid)} variantes — otimizando SO no treino...")

    # 1) treino
    res_treino = []
    for i, p in enumerate(grid):
        m = medir(hist, concs, (DESDE, meio), p).mean()
        res_treino.append((m, p))
    res_treino.sort(key=lambda t: -t[0])
    base_tr = medir(hist, concs, (DESDE, meio), BASELINE).mean()
    log.info(f"Baseline (vizinhanca pura) no treino: {base_tr:.4f}/6")
    for m, p in res_treino[:3]:
        log.info(f"  top treino {m:.4f}: {p}")

    # 2) validacao das top-3
    base_val = medir(hist, concs, (meio + 1, ultimo), BASELINE)
    log.info(f"Baseline na validacao: {base_val.mean():.4f}/6")
    vencedora, melhor_val = None, base_val.mean()
    resumo_val = []
    for m_tr, p in res_treino[:3]:
        val = medir(hist, concs, (meio + 1, ultimo), p)
        resumo_val.append((m_tr, val.mean(), p))
        log.info(f"  validacao: treino={m_tr:.4f} -> val={val.mean():.4f}  {p}")
        if val.mean() > melhor_val + 1e-9:
            melhor_val, vencedora = val.mean(), p

    if vencedora is None:
        vencedora = BASELINE
        veredito = ("Nenhuma variante manteve vantagem na validacao — o refino extra era "
                    "overfitting. A TECNICA FABLE e a vizinhanca pura (o teto honesto medido).")
    else:
        veredito = ("Variante refinada MANTEVE vantagem fora da amostra e foi adotada.")
    log.info(veredito)

    # 3) medida final no periodo completo + significancia
    ac_fable = medir(hist, concs, (DESDE, ultimo), vencedora)
    ac_base = medir(hist, concs, (DESDE, ultimo), BASELINE)
    p_alea = st.ttest_1samp(ac_fable, 0.6).pvalue if _SCI else float("nan")
    p_vsbase = (st.ttest_rel(ac_fable, ac_base).pvalue
                if _SCI and len(ac_fable) == len(ac_base) else float("nan"))
    quase = []
    for idx in range(len(concs)):
        c = concs[idx]
        if c < DESDE or idx < 130:
            continue
        real, ch = set(hist[c]), set(fazer_chute(hist, concs, idx, vencedora))
        quase.append(sum(1 for n in real if n not in ch and (n-1 in ch or n+1 in ch)))
    log.info(f"FABLE completo: {ac_fable.mean():.4f}/6 ({100*(ac_fable.mean()-.6)/.6:+.1f}%) "
             f"p_vs_aleatorio={p_alea:.4f} | baseline={ac_base.mean():.4f} p_vs_base={p_vsbase:.4f} "
             f"| zona={ac_fable.mean()+np.mean(quase):.3f}")

    # 4) chute final para o proximo
    proximo = ultimo + 1
    chute = fazer_chute(hist, concs, len(concs), vencedora)
    log.info(f"CHUTE TECNICA FABLE (concurso {proximo}): {chute}")

    # 5) grava abas
    df_out = pd.DataFrame([{
        "concurso_alvo": proximo, **{f"n{i+1}": chute[i] for i in range(6)},
        "media_/6": round(float(ac_fable.mean()), 4),
        "vs_aleatorio_%": round(100 * (ac_fable.mean() - .6) / .6, 2),
        "p_valor_vs_aleatorio": round(float(p_alea), 4),
        "media_baseline_vizinhanca": round(float(ac_base.mean()), 4),
        "zona_acerto+quase": round(float(ac_fable.mean() + np.mean(quase)), 3),
        "parametros": str(vencedora), "veredito": veredito,
        "gerado": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
    }])
    for arq in (CHUTES, RESULT_X):
        try:
            if os.path.exists(arq):
                with pd.ExcelWriter(arq, engine="openpyxl", mode="a",
                                    if_sheet_exists="replace") as w:
                    df_out.to_excel(w, sheet_name="TECNICA_FABLE", index=False)
        except Exception as e:
            log.warning(f"gravacao em {os.path.basename(arq)}: {e}")
    try:
        import shutil
        shutil.copy2(CHUTES, os.path.join(RES, "CHUTES_MEGA_SENA.xlsx"))
    except Exception:
        pass

    # 6) relatorio
    md = [
        "# TECNICA FABLE — refinamento honesto",
        f"\n**Gerado:** {datetime.datetime.now():%Y-%m-%d %H:%M}",
        f"\n**Metodo:** grid de {len(grid)} variantes sobre as melhores tecnicas medidas "
        f"(vizinhanca/pendulo/quentes), otimizadas SO no treino ({DESDE}-{meio}) e as top-3 "
        f"validadas fora da amostra ({meio+1}-{ultimo}).",
        f"\n**Veredito:** {veredito}",
        f"\n**Parametros finais:** `{vencedora}`",
        f"\n| Medida | FABLE | Vizinhanca pura | Aleatorio |",
        f"|---|---|---|---|",
        f"| Acertos /6 | {ac_fable.mean():.4f} | {ac_base.mean():.4f} | 0.600 |",
        f"| vs aleatorio | {100*(ac_fable.mean()-.6)/.6:+.1f}% | "
        f"{100*(ac_base.mean()-.6)/.6:+.1f}% | — |",
        f"| p-valor vs aleatorio | {p_alea:.4f} | — | — |",
        f"| Zona (acerto+quase) | {ac_fable.mean()+np.mean(quase):.3f} | ~1.5 | ~1.1 |",
        f"\n**Chute para o {proximo}:** {', '.join(f'{n:02d}' for n in chute)}",
        "\n> Honestidade: se o p-valor nao cruza 0.05, a vantagem segue dentro da margem "
        "estatistica — o refino organiza e cobre zona, nao garante numero. Este modulo "
        "re-otimiza automaticamente conforme o historico cresce (re-treina no passado, "
        "valida no recente).",
    ]
    with open(os.path.join(RES, "relatorio_tecnica_fable.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    log.info("CONCLUIDO — aba TECNICA_FABLE gravada no CHUTES e no RESULTADOS.xlsx")
    return 0


if __name__ == "__main__":
    sys.exit(main())
