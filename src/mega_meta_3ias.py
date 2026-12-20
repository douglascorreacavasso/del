# -*- coding: utf-8 -*-
"""
mega_meta_3ias.py
==================
Fase 2 da arquitetura META do Doug: as 3 IAs em cima da matriz historica.

  IA_CEGA
    Olha SO os 9 chutes de cada concurso, sem contexto.
    Aprende quais geradores tem melhor NOVELTY (trazem numero exclusivo que sai)
    e quais DUPLAS/TRIOS de geradores se COMPLEMENTAM historicamente.
    Saida: lista rankeada de linhas + par complementar preferido.

  IA_CONTEXTUAL_PERIODO
    Usa PERIODO (concurso mod P) + VALOR_ACUMULADO + ARRECADACAO como pilares.
    Divide o historico em REGIMES (premio grande/medio/pequeno; fase do periodo).
    Aprende peso de cada gerador POR REGIME.
    Saida: em qual regime cada gerador brilha; qual peso dar agora.

  IA_REFINADORA
    Recebe: os 9 chutes atuais + as recomendacoes da CEGA + as da CONTEXTUAL.
    Aplica 4 camadas de filtro:
      L1: consenso ponderado (voto por gerador com peso da contextual)
      L2: novelty (peca-chave — numero que so 1 gerador trouxe e essa gerador
          e bem rankeada pela cega)
      L3: complementaridade (pega o par de linhas mais complementar da cega)
      L4: prune por regime (se prêmio grande, aumenta peso de sequencias
          consecutivas — hipotese testavel do Doug)
    Saida: MAX 2 linhas historicas (backtest walk-forward) + 1 linha futura.

Backtest HONESTO walk-forward:
  Para cada concurso c a partir de MIN_TREINO, treinar as 3 IAs SO com
  concursos < c, aplicar em c, medir acertos das 2 linhas refinadas.
  Compara com:
    - top-2 linhas por acerto medio esperado
    - aleatorio (2 jogos = 1.2 acertos esperados)

Entrada:
  pre_processados/dados_meta/matriz_historica.parquet

Saidas:
  aba META_Chutes_Finais no CHUTES (2 hist + 1 futuro)
  aba META_Pesos_Regime no CHUTES (o que a contextual aprendeu)
  Resultado/relatorio_meta_3ias.md
  Resultado/caos/meta_dados.json (pesos, regimes, ranking — pra visual futuro)

Uso:
  python src/mega_meta_3ias.py
  python src/mega_meta_3ias.py --min_treino 500 --n_backtest 500
"""

import os
import sys
import json
import argparse
import datetime
from collections import Counter, defaultdict
import numpy as np
import pandas as pd

try:
    from openpyxl import load_workbook  # noqa
    _HAS_OPENPYXL = True
except Exception:
    _HAS_OPENPYXL = False


def _root():
    here = os.path.dirname(os.path.abspath(__file__))
    if os.path.basename(here).lower() == "src":
        return os.path.dirname(here)
    return here if os.path.isdir(os.path.join(here, "src")) else os.path.dirname(here)


ROOT = _root()
DIR_META = os.path.join(ROOT, "pre_processados", "dados_meta")
MATRIZ_PKL = os.path.join(DIR_META, "matriz_historica.parquet")
MATRIZ_CSV = os.path.join(DIR_META, "matriz_historica.csv")
REL_MD = os.path.join(ROOT, "Resultado", "relatorio_meta_3ias.md")
OUT_JSON = os.path.join(ROOT, "Resultado", "caos", "meta_dados.json")
CHUTES = [
    os.path.join(ROOT, "Resultado", "CHUTES_MEGA_SENA.xlsx"),
    os.path.join(ROOT, "pre_processados", "dados_brutos", "CHUTES_MEGA_SENA.xlsx"),
]

GERADORES = ["g1_freq", "g2_atraso", "g3_vizinh", "g4_quente",
             "g5_frio", "g6_seq", "g7_zonal", "g8_anti", "g9_seed"]


# ============================================================ carga
def carregar_matriz():
    if os.path.isfile(MATRIZ_PKL):
        try:
            return pd.read_parquet(MATRIZ_PKL)
        except Exception:
            pass
    if os.path.isfile(MATRIZ_CSV):
        return pd.read_csv(MATRIZ_CSV)
    print("[ERRO] matriz historica nao encontrada. Rode antes:")
    print("       python src/mega_meta_matriz_historica.py")
    return None


def chute_to_set(s):
    return set(int(x) for x in str(s).split())


# ============================================================ IA CEGA
def ia_cega_treinar(mat_treino):
    """Aprende so olhando os 9 chutes vs resultado.
       Retorna: score de novelty por gerador + score de complementaridade por par."""
    novelty = defaultdict(int)     # quantas exclusivas dele acertaram
    novelty_tot = defaultdict(int)  # quantas exclusivas ele trouxe
    par_score = defaultdict(int)   # acertos da uniao do par
    par_count = defaultdict(int)

    for _, row in mat_treino.iterrows():
        real = chute_to_set(row["real_dez"])
        chutes = {g: chute_to_set(row[f"{g}_dez"]) for g in GERADORES}
        # novelty: qual gerador trouxe exclusivos e quantos acertaram
        todos = Counter()
        for s in chutes.values():
            todos.update(s)
        for n, cnt in todos.items():
            if cnt == 1:
                dono = next(g for g, s in chutes.items() if n in s)
                novelty_tot[dono] += 1
                if n in real:
                    novelty[dono] += 1
        # par: acertos da uniao de cada par
        for i in range(len(GERADORES)):
            for j in range(i + 1, len(GERADORES)):
                a, b = GERADORES[i], GERADORES[j]
                acertos_par = len((chutes[a] | chutes[b]) & real)
                par_score[(a, b)] += acertos_par
                par_count[(a, b)] += 1

    novelty_rate = {g: (novelty[g] / max(1, novelty_tot[g])) for g in GERADORES}
    novelty_abs = {g: novelty[g] for g in GERADORES}
    par_media = {p: par_score[p] / max(1, par_count[p]) for p in par_score}
    return {
        "novelty_rate": novelty_rate,
        "novelty_abs": novelty_abs,
        "pares_media_acertos": par_media,
    }


def ia_cega_recomendar(saber_cega, top_k_pares=3):
    """Retorna ranking de geradores por novelty + top pares complementares."""
    rank_gen = sorted(saber_cega["novelty_rate"].items(), key=lambda kv: kv[1], reverse=True)
    top_pares = sorted(saber_cega["pares_media_acertos"].items(),
                       key=lambda kv: kv[1], reverse=True)[:top_k_pares]
    return {"rank_geradores": rank_gen, "top_pares": top_pares}


# ============================================================ IA CONTEXTUAL (periodo + acumulado)
def _regime(row):
    """Rotula o regime a partir das features de contexto do proprio row."""
    faixa = int(row.get("f05_faixa_premio", 0))
    fase = int(row.get("f06_periodo_240", 0))
    fase_bin = "A" if fase < 60 else ("B" if fase < 120 else ("C" if fase < 180 else "D"))
    faixa_nome = ["baixo", "medio", "alto", "gigante"][faixa]
    return f"{faixa_nome}_fase{fase_bin}"


def ia_contextual_treinar(mat_treino):
    """Peso por gerador POR REGIME. Regime = (faixa premio, fase periodo_240)."""
    peso = defaultdict(lambda: defaultdict(list))  # regime -> gerador -> lista acertos
    for _, row in mat_treino.iterrows():
        reg = _regime(row)
        for g in GERADORES:
            peso[reg][g].append(int(row[f"{g}_acertos"]))
    resumo = {}
    for reg, dg in peso.items():
        resumo[reg] = {
            "n": len(next(iter(dg.values()))),
            "acertos_medios": {g: float(np.mean(dg[g])) for g in GERADORES},
            "melhor_gerador": max(dg.items(), key=lambda kv: np.mean(kv[1]))[0],
        }
    return resumo


def ia_contextual_pesos_atuais(saber_ctx, regime_atual):
    """Retorna dict de pesos normalizados por gerador pro regime atual."""
    if regime_atual not in saber_ctx:
        # fallback: media geral
        acumu = defaultdict(list)
        for r, d in saber_ctx.items():
            for g, v in d["acertos_medios"].items():
                acumu[g].append(v)
        acer = {g: float(np.mean(acumu[g])) for g in GERADORES}
    else:
        acer = saber_ctx[regime_atual]["acertos_medios"]
    # normaliza: escala 0.5 a 1.5 (evita peso zero, evita explosao)
    lo, hi = min(acer.values()), max(acer.values())
    rng = (hi - lo) or 1e-9
    return {g: 0.5 + (acer[g] - lo) / rng for g in GERADORES}


# ============================================================ IA REFINADORA
def refinar(chutes, saber_cega, saber_ctx, regime_atual, row_features):
    """Aplica L1..L4 e produz 2 linhas refinadas."""
    # normaliza pra set — chutes pode vir como lista
    chutes = {g: set(v) for g, v in chutes.items()}
    pesos = ia_contextual_pesos_atuais(saber_ctx, regime_atual)
    rec = ia_cega_recomendar(saber_cega)

    # L1: voto ponderado por gerador (contexto) — pontua cada dezena de 1-60
    score = defaultdict(float)
    for g in GERADORES:
        for n in chutes[g]:
            score[n] += pesos[g]

    # L2: novelty — se um gerador bem rankeado (top 3 da cega) trouxe exclusivo, boost
    top3_cega = [g for g, _ in rec["rank_geradores"][:3]]
    todos = Counter()
    for s in chutes.values():
        todos.update(s)
    for n, cnt in todos.items():
        if cnt == 1:
            dono = next(g for g, s in chutes.items() if n in s)
            if dono in top3_cega:
                score[n] += 0.4

    # L3: par complementar — reforca dezenas do melhor par
    if rec["top_pares"]:
        (a, b), _ = rec["top_pares"][0]
        for n in (chutes[a] | chutes[b]):
            score[n] += 0.15

    # L4: regime premio grande — hipotese do Doug: aumenta peso de consecutivos
    if int(row_features.get("f04_eh_premio_grande", 0)) == 1:
        # busca pares consecutivos em qualquer chute e da boost aos 2
        for g in GERADORES:
            r = sorted(chutes[g])
            for i in range(len(r) - 1):
                if r[i + 1] - r[i] == 1:
                    score[r[i]] += 0.25
                    score[r[i + 1]] += 0.25

    # 2 linhas: linha_1 = top 6 do score; linha_2 = top 6 do score EXCLUINDO os do linha_1
    #           pra maximizar cobertura conjunta
    rank = sorted(score.items(), key=lambda kv: kv[1], reverse=True)
    linha_1 = sorted([n for n, _ in rank[:6]])
    # linha_2: pega os proximos que MAIS complementam a linha_1
    # (dezenas de alto score que nao estao na linha 1)
    restantes = [n for n, _ in rank if n not in linha_1]
    linha_2 = sorted(restantes[:6]) if len(restantes) >= 6 else sorted(restantes + [1, 2, 3, 4, 5, 6][:6 - len(restantes)])
    return linha_1, linha_2, dict(score)


# ============================================================ backtest walk-forward
def backtest(mat, min_treino=500, n_backtest=500, retreino_a_cada=50):
    """Retreina as IAs a cada 'retreino_a_cada' concursos (mantem honestidade
    walk-forward — usa apenas historico ANTES do bloco atual)."""
    ini = max(min_treino, len(mat) - n_backtest)
    res = []
    saber_cega = None
    saber_ctx = None
    ultimo_retreino = -10**9
    for i in range(ini, len(mat)):
        if (i - ultimo_retreino) >= retreino_a_cada:
            treino = mat.iloc[:i]
            saber_cega = ia_cega_treinar(treino)
            saber_ctx = ia_contextual_treinar(treino)
            ultimo_retreino = i
        atual = mat.iloc[i]
        regime = _regime(atual)
        chutes = {g: chute_to_set(atual[f"{g}_dez"]) for g in GERADORES}
        l1, l2, sc = refinar(chutes, saber_cega, saber_ctx, regime, atual.to_dict())
        real = chute_to_set(atual["real_dez"])
        a1 = len(set(l1) & real)
        a2 = len(set(l2) & real)
        au = len((set(l1) | set(l2)) & real)
        # baselines
        base_g3 = len(chute_to_set(atual["g3_vizinh_dez"]) & real)
        base_g7 = len(chute_to_set(atual["g7_zonal_dez"]) & real)
        base_top2 = len((chute_to_set(atual["g3_vizinh_dez"]) | chute_to_set(atual["g7_zonal_dez"])) & real)
        res.append({
            "concurso": int(atual["concurso"]),
            "regime": regime,
            "meta_linha1_acertos": a1,
            "meta_linha2_acertos": a2,
            "meta_uniao_acertos": au,
            "base_vizinh_acertos": base_g3,
            "base_zonal_acertos": base_g7,
            "base_top2_uniao_acertos": base_top2,
        })
        if (i - ini) % 100 == 0:
            print(f"  ...backtest {i}/{len(mat)}")
    df = pd.DataFrame(res)
    return df


# ============================================================ gravacao
def gravar_abas(abas):
    if not _HAS_OPENPYXL:
        for nome, dfr in abas.items():
            dfr.to_csv(os.path.join(ROOT, "Resultado", f"{nome}.csv"), index=False)
        return
    alvo = next((c for c in CHUTES if os.path.isfile(c)), CHUTES[0])
    kwargs = {"engine": "openpyxl"}
    if os.path.isfile(alvo):
        kwargs.update({"mode": "a", "if_sheet_exists": "replace"})
    else:
        os.makedirs(os.path.dirname(alvo), exist_ok=True)
    with pd.ExcelWriter(alvo, **kwargs) as w:
        for nome, dfr in abas.items():
            dfr.to_excel(w, sheet_name=nome[:31], index=False)
    # copia sync
    try:
        outro = CHUTES[1] if alvo == CHUTES[0] else CHUTES[0]
        os.makedirs(os.path.dirname(outro), exist_ok=True)
        import shutil
        shutil.copy2(alvo, outro)
    except Exception:
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--min_treino", type=int, default=500)
    ap.add_argument("--n_backtest", type=int, default=500)
    args = ap.parse_args()

    print("=" * 64)
    print("  META — 3 IAs (Cega + Contextual + Refinadora) walk-forward")
    print("=" * 64)
    mat = carregar_matriz()
    if mat is None:
        return 1
    print(f"[..] Matriz: {len(mat)} linhas.")

    print("[BACKTEST] rodando walk-forward honesto...")
    bt = backtest(mat, min_treino=args.min_treino, n_backtest=args.n_backtest)
    print(f"[OK] backtest: {len(bt)} concursos.")

    # PALPITE FUTURO: treinar em TUDO e refinar o "concurso proximo" com base no ULTIMO conhecido
    saber_cega_final = ia_cega_treinar(mat)
    saber_ctx_final = ia_contextual_treinar(mat)
    last = mat.iloc[-1]
    regime = _regime(last)
    chutes_ult = {g: sorted(chute_to_set(last[f"{g}_dez"])) for g in GERADORES}
    l1, l2, sc = refinar(chutes_ult, saber_cega_final, saber_ctx_final, regime, last.to_dict())
    prox = int(last["concurso"]) + 1

    # resumos
    r = {
        "n_backtest": len(bt),
        "meta_linha1_media": float(bt["meta_linha1_acertos"].mean()),
        "meta_linha2_media": float(bt["meta_linha2_acertos"].mean()),
        "meta_uniao_media": float(bt["meta_uniao_acertos"].mean()),
        "base_vizinh_media": float(bt["base_vizinh_acertos"].mean()),
        "base_zonal_media": float(bt["base_zonal_acertos"].mean()),
        "base_top2_media": float(bt["base_top2_uniao_acertos"].mean()),
        "aleatorio_1jogo": 0.60,
        "aleatorio_2jogos_uniao": 1.20,
    }
    # por regime
    reg_stats = (bt.groupby("regime")
                 .agg(n=("concurso", "count"),
                      meta_l1=("meta_linha1_acertos", "mean"),
                      meta_l2=("meta_linha2_acertos", "mean"),
                      meta_uniao=("meta_uniao_acertos", "mean"))
                 .reset_index()
                 .sort_values("meta_uniao", ascending=False))
    reg_stats[["meta_l1", "meta_l2", "meta_uniao"]] = reg_stats[["meta_l1", "meta_l2", "meta_uniao"]].round(3)

    print("\n[RESULTADO]")
    print(f"  META linha 1 media ......: {r['meta_linha1_media']:.3f} / 6")
    print(f"  META linha 2 media ......: {r['meta_linha2_media']:.3f} / 6")
    print(f"  META uniao(2 linhas).....: {r['meta_uniao_media']:.3f} / 6")
    print(f"  Baseline vizinh (1 jogo).: {r['base_vizinh_media']:.3f} / 6")
    print(f"  Baseline zonal (1 jogo)..: {r['base_zonal_media']:.3f} / 6")
    print(f"  Baseline top2 uniao......: {r['base_top2_media']:.3f} / 6")
    print(f"  Aleatorio (2 jogos)......: {r['aleatorio_2jogos_uniao']:.3f} / 6")

    ganho_vs_baseline = r["meta_uniao_media"] - r["base_top2_media"]
    ganho_vs_aleatorio = r["meta_uniao_media"] - r["aleatorio_2jogos_uniao"]

    # abas
    aba_finais = pd.DataFrame({
        "concurso_alvo": [prox, prox],
        "linha": ["META_L1", "META_L2"],
        "dezenas": [" ".join(f"{x:02d}" for x in l1), " ".join(f"{x:02d}" for x in l2)],
        "regime_atual": [regime, regime],
        "premio_grande": [int(last.get("f04_eh_premio_grande", 0))] * 2,
    })
    aba_pesos = pd.DataFrame([
        {"regime": r_, "n_concursos": d["n"], "melhor_gerador": d["melhor_gerador"],
         **{g: round(d["acertos_medios"][g], 3) for g in GERADORES}}
        for r_, d in saber_ctx_final.items()
    ])
    aba_backtest = bt.copy()
    aba_regimes_bt = reg_stats.copy()
    gravar_abas({
        "META_Chutes_Finais": aba_finais,
        "META_Pesos_Regime": aba_pesos,
        "META_Backtest": aba_backtest,
        "META_Backtest_Regimes": aba_regimes_bt,
    })

    # relatorio
    veredito_baseline = ("acima do baseline top2 (uniao vizinh+zonal)"
                         if ganho_vs_baseline > 0.05
                         else ("EMPATOU com baseline" if abs(ganho_vs_baseline) <= 0.05
                               else "abaixo do baseline top2"))
    veredito_aleatorio = ("acima do aleatorio (sinal presente)"
                          if ganho_vs_aleatorio > 0.05
                          else ("empatou com aleatorio" if abs(ganho_vs_aleatorio) <= 0.05
                                else "abaixo do aleatorio"))
    md = f"""# Relatorio META — 3 IAs (Cega + Contextual + Refinadora)

Gerado: {datetime.datetime.now():%Y-%m-%d %H:%M}
Concursos no backtest walk-forward: {len(bt)}

## Palpite futuro (concurso {prox})
| Linha | Dezenas | Regime |
|---|---|---|
| META_L1 | {' '.join(f'{x:02d}' for x in l1)} | {regime} |
| META_L2 | {' '.join(f'{x:02d}' for x in l2)} | {regime} |

## Backtest walk-forward honesto
| Metodo | Acertos medios / 6 |
|---|---|
| META linha 1 (top6 ponderado) | {r['meta_linha1_media']:.3f} |
| META linha 2 (complementar) | {r['meta_linha2_media']:.3f} |
| **META uniao(L1+L2)** | **{r['meta_uniao_media']:.3f}** |
| Baseline: vizinhanca (1 jogo) | {r['base_vizinh_media']:.3f} |
| Baseline: zonal (1 jogo) | {r['base_zonal_media']:.3f} |
| Baseline: top2 uniao (vizinh+zonal) | {r['base_top2_media']:.3f} |
| Aleatorio 1 jogo | 0.600 |
| Aleatorio 2 jogos (uniao) | 1.200 |

**Ganho META vs baseline top2:** {ganho_vs_baseline:+.3f} → {veredito_baseline}
**Ganho META vs aleatorio 2 jogos:** {ganho_vs_aleatorio:+.3f} → {veredito_aleatorio}

## Desempenho por regime (top 6 regimes)
{reg_stats.head(6).to_markdown(index=False) if hasattr(reg_stats, 'to_markdown') else reg_stats.head(6).to_string(index=False)}

## Leitura honesta
- A **IA Cega** aprende quem traz **numero exclusivo** e quais **duplas** se complementam.
- A **IA Contextual** aprende peso por gerador em cada regime (premio grande/pequeno x fase do periodo 240).
- A **Refinadora** aplica 4 filtros: consenso ponderado, boost de novelty, par complementar, e o **boost de consecutivos quando premio grande** (hipotese do Doug).
- Quanto o META bate o baseline? Ver acima. Se ganho for **positivo em muitos regimes**, a arquitetura vale. Se **so em 1-2 regimes**, o sinal ta la mas e localizado.
- Se o ganho for zero ou negativo: os geradores emulados sao fracos demais — trocar pelos verdadeiros (Debate, MegaFormula, 5Polos, Caos) provavelmente muda o quadro.

## Arquivos
- `pre_processados/dados_meta/matriz_historica.parquet`
- Aba `META_Chutes_Finais` no CHUTES
- Aba `META_Pesos_Regime` no CHUTES (peso aprendido de cada gerador por regime)
- Aba `META_Backtest` no CHUTES (linha a linha)
- Aba `META_Backtest_Regimes` no CHUTES (acertos por regime)
"""
    os.makedirs(os.path.dirname(REL_MD), exist_ok=True)
    open(REL_MD, "w", encoding="utf-8").write(md)

    # json pra visual futuro
    dados = {
        "gerado": datetime.datetime.now().isoformat(timespec="seconds"),
        "backtest_resumo": r,
        "por_regime": reg_stats.to_dict(orient="records"),
        "cega_ranking_geradores": [
            {"g": g, "novelty_rate": round(saber_cega_final["novelty_rate"][g], 4),
             "novelty_abs": saber_cega_final["novelty_abs"][g]}
            for g in GERADORES],
        "cega_top_pares": [
            {"a": a, "b": b, "acertos_medios": round(v, 4)}
            for (a, b), v in sorted(saber_cega_final["pares_media_acertos"].items(),
                                    key=lambda kv: kv[1], reverse=True)[:5]],
        "chute_futuro": {"concurso": prox, "L1": l1, "L2": l2, "regime": regime},
    }
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    json.dump(dados, open(OUT_JSON, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    print(f"\n[OK] Relatorio: {os.path.relpath(REL_MD, ROOT)}")
    print(f"[OK] Abas gravadas no CHUTES.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
