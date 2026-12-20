# -*- coding: utf-8 -*-
"""
mega_caca_padroes_hipoteses.py
===============================
Vasculha TODAS as tecnicas de chute atras de padroes NOVOS (alem dos 2 fluxos
ja conhecidos: errados-circulando-o-certo e vizinhos-do-ultimo).

8 HIPOTESES testadas (todas walk-forward, sem olhar o futuro):

  H3  DRIFT DIRECIONAL DO ERRO — quando um gerador erra por -1/+1, ele tende
      a errar na MESMA direcao no proximo? (se sim: deslocar o chute ajuda)
  H4  QUASE-PRECURSOR — numero do chute que ficou a +-1 do real em t tem
      chance maior de SAIR em t+1?
  H5  ESCADA DE CONSENSO — a taxa de acerto de uma dezena cresce com o numero
      de geradores que a escolheram? (0..8 votos)
  H6  GERADOR QUENTE — gerador que acertou 2+ em t acerta mais em t+1?
  H7  REGIME INTERNO (Osciladores) — R_Kuramoto alto / Mudanca_Brusca_Fluxo
      condicionam quando os geradores acertam mais?
  H8  PICO PREVISTO — o Pico_Previsto_Antes das abas Ondulacoes e
      LinguagemGeom acerta acima dos 10% base?
  H9  MATRIZ DE RESGATE — quando o gerador A perde uma dezena real, qual
      gerador B mais frequentemente A TEM? (quem resgata quem)
  H10 DIVIDA DO FALTANTE — numeros reais que NENHUM gerador pegou em t
      reaparecem em t+1..t+3 acima da taxa base?

Saida:
  Resultado/relatorio_caca_padroes.md  (aprovadas x reprovadas, com numeros)
  Resultado/caos/caca_padroes.json     (ingredientes pro reordenador)

Uso:
  python src/mega_caca_padroes_hipoteses.py
"""

import os
import sys
import json
import datetime
from collections import Counter, defaultdict
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mega_meta_3ias_v2 import carregar_matriz, chute_to_set, GERADORES, ROOT

CHUTES_XLSX = os.path.join(ROOT, "Resultado", "CHUTES_MEGA_SENA.xlsx")
REL = os.path.join(ROOT, "Resultado", "relatorio_caca_padroes.md")
OUT_JSON = os.path.join(ROOT, "Resultado", "caos", "caca_padroes.json")
BASE_RATE = 0.10  # 6/60: chance de 1 dezena qualquer sair


def parse_sorteados(s):
    try:
        return set(int(x.strip()) for x in str(s).split(",") if x.strip().isdigit())
    except Exception:
        return set()


def main():
    print("=" * 68)
    print("  CACA DE PADROES — 8 hipoteses novas em todas as tecnicas")
    print("=" * 68)
    mat = carregar_matriz()
    if mat is None:
        return 1
    n = len(mat)
    print(f"[..] Matriz: {n} concursos com 8 geradores reais")

    reais = [chute_to_set(mat.iloc[i]["real_dez"]) for i in range(n)]
    chutes = {g: [chute_to_set(mat.iloc[i][f"{g}_dez"]) for i in range(n)] for g in GERADORES}
    acertos = {g: mat[f"{g}_acertos"].values for g in GERADORES}
    resultados = {}

    # ================================================= H3 drift direcional
    print("[H3] drift direcional do erro...")
    h3 = {}
    for g in GERADORES:
        drifts = []
        for i in range(n):
            ds = []
            for c in chutes[g][i]:
                # erro por 1: existe real a +-1 (e c nao esta no real)
                if c not in reais[i]:
                    if (c + 1) in reais[i]:
                        ds.append(+1)
                    elif (c - 1) in reais[i]:
                        ds.append(-1)
            drifts.append(np.mean(ds) if ds else 0.0)
        drifts = np.array(drifts)
        # autocorrelacao lag-1
        if drifts.std() > 0:
            ac1 = float(np.corrcoef(drifts[:-1], drifts[1:])[0, 1])
        else:
            ac1 = 0.0
        # teste pratico walk-forward: deslocar o chute pelo sinal do drift medio (janela 5)
        ganho = []
        for i in range(10, n):
            m5 = drifts[i - 5:i].mean()
            if abs(m5) < 0.15:
                continue
            desloc = 1 if m5 > 0 else -1
            chute_desl = set(min(60, max(1, c + desloc)) for c in chutes[g][i])
            a_desl = len(chute_desl & reais[i])
            a_orig = len(chutes[g][i] & reais[i])
            ganho.append(a_desl - a_orig)
        h3[g] = {"autocorr_lag1": round(ac1, 4),
                 "ganho_deslocando": round(float(np.mean(ganho)), 4) if ganho else 0.0,
                 "n_oportunidades": len(ganho)}
    ac_medio = np.mean([v["autocorr_lag1"] for v in h3.values()])
    ganho_medio = np.mean([v["ganho_deslocando"] for v in h3.values()])
    resultados["H3_drift_direcional"] = {
        "detalhe": h3, "autocorr_media": round(float(ac_medio), 4),
        "ganho_medio_deslocando": round(float(ganho_medio), 4),
        "aprovada": bool(ganho_medio > 0.02),
    }

    # ================================================= H4 quase-precursor
    print("[H4] quase-precursores...")
    hits_q, tot_q = 0, 0
    hits_c, tot_c = 0, 0  # controle: numeros do chute que NAO foram quase
    for i in range(n - 1):
        uniao = set()
        for g in GERADORES:
            uniao |= chutes[g][i]
        quase = {c for c in uniao
                 if c not in reais[i] and ((c + 1) in reais[i] or (c - 1) in reais[i])}
        nao_quase = {c for c in uniao if c not in reais[i] and c not in quase}
        hits_q += len(quase & reais[i + 1]); tot_q += len(quase)
        hits_c += len(nao_quase & reais[i + 1]); tot_c += len(nao_quase)
    taxa_q = hits_q / max(1, tot_q)
    taxa_c = hits_c / max(1, tot_c)
    resultados["H4_quase_precursor"] = {
        "taxa_quase_sai_no_proximo": round(taxa_q, 4),
        "taxa_controle_nao_quase": round(taxa_c, 4),
        "base_rate": BASE_RATE,
        "n_quase": tot_q,
        "aprovada": bool(taxa_q > taxa_c * 1.05 and taxa_q > BASE_RATE),
    }

    # ================================================= H5 escada de consenso
    print("[H5] escada de consenso...")
    por_votos = defaultdict(lambda: [0, 0])  # votos -> [hits, total]
    for i in range(n):
        votos = Counter()
        for g in GERADORES:
            votos.update(chutes[g][i])
        for d in range(1, 61):
            v = votos.get(d, 0)
            por_votos[v][1] += 1
            if d in reais[i]:
                por_votos[v][0] += 1
    escada = {v: {"taxa": round(h / max(1, t), 4), "n": t}
              for v, (h, t) in sorted(por_votos.items())}
    # aprovada se taxa cresce monotonicamente (ao menos: 3+ votos > 0 votos * 1.1)
    t0 = escada.get(0, {"taxa": BASE_RATE})["taxa"]
    t3p = np.mean([escada[v]["taxa"] for v in escada if v >= 3]) if any(v >= 3 for v in escada) else 0
    resultados["H5_escada_consenso"] = {
        "escada": escada, "taxa_0_votos": t0, "taxa_3mais_votos": round(float(t3p), 4),
        "aprovada": bool(t3p > t0 * 1.10),
    }

    # ================================================= H6 gerador quente
    print("[H6] gerador quente (streak)...")
    h6 = {}
    for g in GERADORES:
        a = acertos[g]
        apos_quente = a[1:][a[:-1] >= 2]
        apos_frio = a[1:][a[:-1] == 0]
        h6[g] = {"media_apos_2mais": round(float(apos_quente.mean()), 3) if len(apos_quente) else None,
                 "media_apos_zero": round(float(apos_frio.mean()), 3) if len(apos_frio) else None,
                 "n_quente": int(len(apos_quente))}
    medias_q = [v["media_apos_2mais"] for v in h6.values() if v["media_apos_2mais"] is not None]
    medias_f = [v["media_apos_zero"] for v in h6.values() if v["media_apos_zero"] is not None]
    resultados["H6_gerador_quente"] = {
        "detalhe": h6,
        "media_apos_quente": round(float(np.mean(medias_q)), 3),
        "media_apos_frio": round(float(np.mean(medias_f)), 3),
        "aprovada": bool(np.mean(medias_q) > np.mean(medias_f) * 1.08),
    }

    # ================================================= H7 regime interno (osciladores)
    print("[H7] regime interno (R_Kuramoto / Mudanca_Brusca)...")
    try:
        osc = pd.read_excel(CHUTES_XLSX, sheet_name="MegaFrm_Osciladores_Historico")
        osc["concurso"] = pd.to_numeric(osc["Concurso"], errors="coerce")
        osc = osc.dropna(subset=["concurso"])
        osc_idx = {int(r["concurso"]): r for _, r in osc.iterrows()}
        # media de acertos da uniao dos 8 por condicao
        alto, baixo, brusco, calmo = [], [], [], []
        for i in range(n):
            c = int(mat.iloc[i]["concurso"])
            if c not in osc_idx:
                continue
            row = osc_idx[c]
            uniao = set()
            for g in GERADORES:
                uniao |= chutes[g][i]
            a_uni = len(uniao & reais[i])
            rk = float(row.get("R_Kuramoto") or 0)
            (alto if rk >= np.nanmedian(osc["R_Kuramoto"]) else baixo).append(a_uni)
            mb = str(row.get("Mudanca_Brusca_Fluxo", "NAO")).strip().upper()
            (brusco if mb == "SIM" else calmo).append(a_uni)
        resultados["H7_regime_interno"] = {
            "uniao_media_kuramoto_alto": round(float(np.mean(alto)), 3) if alto else None,
            "uniao_media_kuramoto_baixo": round(float(np.mean(baixo)), 3) if baixo else None,
            "uniao_media_fluxo_brusco": round(float(np.mean(brusco)), 3) if brusco else None,
            "uniao_media_fluxo_calmo": round(float(np.mean(calmo)), 3) if calmo else None,
            "n_brusco": len(brusco),
            "aprovada": bool(alto and baixo and abs(np.mean(alto) - np.mean(baixo)) > 0.08),
        }
    except Exception as e:
        resultados["H7_regime_interno"] = {"erro": str(e), "aprovada": False}

    # ================================================= H8 pico previsto
    print("[H8] pico previsto (Ondulacoes / LinguagemGeom)...")
    h8 = {}
    for aba, nome in [("MegaFrm_Ondulacoes_Historico", "ondulacoes"),
                      ("MegaFrm_LinguagemGeom_Historico", "linguagem_geom")]:
        try:
            d = pd.read_excel(CHUTES_XLSX, sheet_name=aba)
            d = d.dropna(subset=["Pico_Previsto_Antes"])
            hits, tot = 0, 0
            for _, row in d.iterrows():
                pico = int(row["Pico_Previsto_Antes"]) if pd.notna(row["Pico_Previsto_Antes"]) else None
                real = parse_sorteados(row["Numeros_Sorteados"])
                if pico and real:
                    tot += 1
                    if pico in real:
                        hits += 1
            h8[nome] = {"taxa": round(hits / max(1, tot), 4), "n": tot, "hits": hits}
        except Exception as e:
            h8[nome] = {"erro": str(e)}
    taxas = [v["taxa"] for v in h8.values() if "taxa" in v]
    resultados["H8_pico_previsto"] = {
        "detalhe": h8, "base_rate": BASE_RATE,
        "aprovada": bool(any(t > BASE_RATE * 1.15 for t in taxas)),
    }

    # ================================================= H9 matriz de resgate
    print("[H9] matriz de resgate (quem salva o erro de quem)...")
    resgate = defaultdict(lambda: defaultdict(int))
    perdas = defaultdict(int)
    for i in range(n):
        for gA in GERADORES:
            perdidos = reais[i] - chutes[gA][i]
            for d in perdidos:
                perdas[gA] += 1
                for gB in GERADORES:
                    if gB != gA and d in chutes[gB][i]:
                        resgate[gA][gB] += 1
    melhor_resgatador = {}
    for gA in GERADORES:
        if perdas[gA]:
            rank = sorted(resgate[gA].items(), key=lambda kv: kv[1], reverse=True)
            if rank:
                melhor_resgatador[gA] = {"resgatador": rank[0][0],
                                          "taxa_resgate": round(rank[0][1] / perdas[gA], 4)}
    taxa_media_resgate = np.mean([v["taxa_resgate"] for v in melhor_resgatador.values()])
    resultados["H9_matriz_resgate"] = {
        "melhor_resgatador_por_gerador": melhor_resgatador,
        "taxa_media_do_melhor_resgate": round(float(taxa_media_resgate), 4),
        "aprovada": bool(taxa_media_resgate > 0.12),  # acima de 10% base + margem
    }

    # ================================================= H10 divida do faltante
    print("[H10] divida do faltante...")
    hits_k = {1: [0, 0], 2: [0, 0], 3: [0, 0]}
    for i in range(n - 3):
        uniao = set()
        for g in GERADORES:
            uniao |= chutes[g][i]
        faltantes = reais[i] - uniao
        for k in (1, 2, 3):
            for d in faltantes:
                hits_k[k][1] += 1
                if d in reais[i + k]:
                    hits_k[k][0] += 1
    h10 = {f"t+{k}": {"taxa": round(h / max(1, t), 4), "n": t}
           for k, (h, t) in hits_k.items()}
    resultados["H10_divida_faltante"] = {
        "detalhe": h10, "base_rate": BASE_RATE,
        "aprovada": bool(h10["t+1"]["taxa"] > BASE_RATE * 1.10),
    }

    # ================================================= relatorio
    aprovadas = [k for k, v in resultados.items() if v.get("aprovada")]
    reprovadas = [k for k, v in resultados.items() if not v.get("aprovada")]

    print("\n" + "=" * 68)
    print("VEREDITO DAS HIPOTESES:")
    for k in resultados:
        tag = "APROVADA ✔" if resultados[k].get("aprovada") else "reprovada ✘"
        print(f"  {k:26s} -> {tag}")

    md = [f"# Caca de Padroes — 8 hipoteses novas\n",
          f"Gerado: {datetime.datetime.now():%Y-%m-%d %H:%M} | {n} concursos, 8 geradores reais\n"]
    md.append("## Veredito\n")
    md.append("| Hipotese | Resultado |")
    md.append("|---|---|")
    for k, v in resultados.items():
        md.append(f"| {k} | {'**APROVADA**' if v.get('aprovada') else 'reprovada'} |")
    md.append("\n## Numeros por hipotese\n")

    r = resultados
    md.append(f"**H3 drift direcional:** autocorr media {r['H3_drift_direcional']['autocorr_media']}, "
              f"ganho medio deslocando {r['H3_drift_direcional']['ganho_medio_deslocando']} acertos/jogo.")
    md.append(f"**H4 quase-precursor:** quase de t sai em t+1 a {r['H4_quase_precursor']['taxa_quase_sai_no_proximo']*100:.1f}% "
              f"vs controle {r['H4_quase_precursor']['taxa_controle_nao_quase']*100:.1f}% (base 10%). n={r['H4_quase_precursor']['n_quase']}.")
    esc = r['H5_escada_consenso']['escada']
    md.append("**H5 escada de consenso:** " + " | ".join(f"{v} votos: {d['taxa']*100:.1f}%" for v, d in esc.items()))
    md.append(f"**H6 gerador quente:** media apos acertar 2+: {r['H6_gerador_quente']['media_apos_quente']} "
              f"vs apos zerar: {r['H6_gerador_quente']['media_apos_frio']}.")
    if "erro" not in r["H7_regime_interno"]:
        md.append(f"**H7 regime interno:** uniao com Kuramoto alto {r['H7_regime_interno']['uniao_media_kuramoto_alto']} "
                  f"vs baixo {r['H7_regime_interno']['uniao_media_kuramoto_baixo']}; "
                  f"fluxo brusco {r['H7_regime_interno']['uniao_media_fluxo_brusco']} vs calmo {r['H7_regime_interno']['uniao_media_fluxo_calmo']}.")
    md.append(f"**H8 pico previsto:** " + " | ".join(f"{k}: {v.get('taxa', 0)*100:.1f}% (n={v.get('n', 0)})"
              for k, v in r['H8_pico_previsto']['detalhe'].items() if 'taxa' in v) + " (base 10%).")
    md.append(f"**H9 matriz de resgate:** taxa media do melhor resgatador {r['H9_matriz_resgate']['taxa_media_do_melhor_resgate']*100:.1f}% "
              f"(quem mais salva os erros de cada gerador — ver JSON).")
    md.append(f"**H10 divida do faltante:** faltante de t reaparece em t+1 a {r['H10_divida_faltante']['detalhe']['t+1']['taxa']*100:.1f}%, "
              f"t+2 {r['H10_divida_faltante']['detalhe']['t+2']['taxa']*100:.1f}%, t+3 {r['H10_divida_faltante']['detalhe']['t+3']['taxa']*100:.1f}% (base 10%).")
    md.append(f"\n## Ingredientes aprovados pro reordenador: {', '.join(aprovadas) if aprovadas else 'nenhum alem dos 2 fluxos conhecidos'}")

    open(REL, "w", encoding="utf-8").write("\n\n".join(md))
    json.dump(resultados, open(OUT_JSON, "w", encoding="utf-8"),
              ensure_ascii=False, indent=2, default=str)
    print(f"\n[OK] {os.path.relpath(REL, ROOT)}")
    print(f"[OK] {os.path.relpath(OUT_JSON, ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
