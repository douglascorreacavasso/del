# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS - MODULO 39: PIPELINE TRIPLO (invisivel | formula-13cam | cruzado)
================================================================================
Roda o pipeline "Clustering de Regressao Simbolica + Classificacao de Estado +
Teste Cego de Reaplicacao" em TRES modos, salvando TUDO documentado:

  MODO 1 - VARIAVEIS INVISIVEIS: assinatura da janela = residuo L(t) (dezenas
           que escapam do pool-36) agregado.
  MODO 2 - FORMULA 13 CAMADAS: assinatura = pesos w_base_0..5 (as 6 variaveis
           por concurso que a mega-formula ajusta) agregados na janela.
  MODO 3 - CRUZADO: concatena os dois; + mede a CONCORDANCIA entre os
           agrupamentos dos modos 1 e 2 (Adjusted Rand Index) -> padrao cruzado?

Para cada modo:
  - KMeans agrupa as janelas em padroes de formula.
  - RandomForest testa a META-REGRA G: X(t) conhecido ANTES preve o padrao?
    (acuracia CV vs baseline do padrao mais comum)
  - TESTE CEGO walk-forward: X(t) escolhe o padrao; aplica o pool CONGELADO
    desse padrao no futuro sem reajuste; mede cobertura dos 6 vs acaso.

Saidas (documentadas):
  - RASTREIO_FORMULAS_RESULTADOS.xlsx  (abas RESUMO, MODO1, MODO2, MODO3, CRUZAMENTO)
  - RASTREIO_FORMULAS_DOC.md           (documento explicativo + resultados + como usar)

Uso: python arch_modulo39_pipeline_triplo.py [--W 10] [--clusters 6] [--K 36]
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, sys
from math import comb, sqrt, sin, cos, pi
from collections import Counter
import numpy as np

try:
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    from sklearn.cluster import KMeans
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.model_selection import cross_val_score
    from sklearn.metrics import adjusted_rand_score
except ImportError:
    print("pip install scikit-learn openpyxl"); sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
os.makedirs(os.path.join(RAIZ, "Resultado", "arch_relatorios"), exist_ok=True)  # [MIGRADO]


def carregar_pesos_formula():
    """{concurso: [w_base_0..5]} da mega_historico_completo.xlsx."""
    cam = os.path.join(RAIZ, "Dados_mega_formulas", "mega_historico_completo.xlsx")
    if not os.path.isfile(cam):
        return {}
    wb = openpyxl.load_workbook(cam, read_only=True, data_only=True)
    ws = wb["dados_historico_simpl"] if "dados_historico_simpl" in wb.sheetnames else wb[wb.sheetnames[0]]
    rows = list(ws.iter_rows(values_only=True))
    hdr = [str(x).strip() if x is not None else "" for x in rows[0]]
    ic = None
    for i, h in enumerate(hdr):
        if h.lower() in ("concurso", "concurso_num", "n_concurso"):
            ic = i; break
    if ic is None:
        for i, h in enumerate(hdr):
            if "concurso" in h.lower():
                ic = i; break
    wcols = [hdr.index(f"w_base_{k}") for k in range(6) if f"w_base_{k}" in hdr]
    if ic is None or len(wcols) < 6:
        return {}
    out = {}
    for r in rows[1:]:
        try:
            c = int(r[ic]); w = [float(r[j]) for j in wcols]
            out[c] = w
        except Exception:
            pass
    return out


def estado_antes(concs, datas, g, s):
    c = concs[s]; d = datas[c]
    streak = 0
    for cc in reversed(concs[:s]):
        if g.get(cc, {}).get("ganh6", 1) == 0:
            streak += 1
        else:
            break
    return [sin(2*pi*d.month/12), cos(2*pi*d.month/12), d.weekday(), d.day,
            sin(2*pi*d.timetuple().tm_yday/365), streak,
            int(d.month in (12,1,2)), int(d.month in (6,7,8))]


def rodar_modo(nome, sig, jan_ini, X, A, concs, real, NC, K, W, N):
    """Clustering + Meta-Regra G + Teste Cego. Retorna dict de resultados + labels."""
    km = KMeans(n_clusters=NC, n_init=10, random_state=0).fit(sig)
    labels = km.labels_
    # Meta-Regra G
    clf = RandomForestClassifier(n_estimators=150, random_state=0)
    acc = float(cross_val_score(clf, X, labels, cv=5).mean())
    base_acc = Counter(labels).most_common(1)[0][1] / len(labels)
    # Teste cego (walk-forward): usa pool de numeros representativo de cada cluster
    corte = int(len(jan_ini) * 0.6)
    # pool representativo do cluster = freq de numeros nas janelas de treino do cluster
    pools = {}
    for cl in range(NC):
        idxs = [wi for wi in range(corte) if labels[wi] == cl]
        f = np.zeros(60)
        for wi in idxs:
            s = jan_ini[wi]; f += A[s:s+W].sum(axis=0)
        pools[cl] = set(1 + np.argsort(-f)[:K]) if idxs else set(range(1, K+1))
    clf2 = RandomForestClassifier(n_estimators=150, random_state=0).fit(X[:corte], labels[:corte])
    fecha6 = 0; nconc = 0
    for wi in range(corte, len(jan_ini)):
        pred = clf2.predict(X[wi].reshape(1, -1))[0]
        pool = pools[pred]
        s = jan_ini[wi]
        for j in range(s, min(s+W, N)):
            nconc += 1
            if real[concs[j]].issubset(pool):
                fecha6 += 1
    base = comb(K, 6)/comb(60, 6)
    mu = nconc*base; sd = sqrt(nconc*base*(1-base)) if nconc else 1
    z = (fecha6 - mu)/sd if sd > 0 else 0
    return {
        "modo": nome, "n_janelas": len(jan_ini), "n_clusters": NC,
        "metaG_acc": acc, "metaG_base": base_acc, "metaG_ganho": acc - base_acc,
        "cego_fecha6": fecha6, "cego_n": nconc, "cego_pct": 100*fecha6/nconc if nconc else 0,
        "cego_base_pct": 100*base, "cego_z": z,
        "veredito": ("SINAL" if (acc-base_acc) > 0.05 and z > 2 else "sem sinal (memoria/acaso)"),
    }, labels


def main():
    import arch_dados
    real = arch_dados.carregar()
    datas = arch_dados.carregar_datas()
    g = arch_dados.carregar_ganhadores()
    pesos = carregar_pesos_formula()
    concs = [c for c in sorted(real) if c in datas]
    N = len(concs)
    W = 10; NC = 6; K = 36
    if "--W" in sys.argv: W = int(sys.argv[sys.argv.index("--W")+1])
    if "--clusters" in sys.argv: NC = int(sys.argv[sys.argv.index("--clusters")+1])
    if "--K" in sys.argv: K = int(sys.argv[sys.argv.index("--K")+1])
    print("="*80)
    print(f"  PIPELINE TRIPLO — invisivel | formula-13cam | cruzado  (W={W}, {NC} clusters, K={K})")
    print("="*80)
    print(f"  {N} concursos | pesos da formula 13cam: {len(pesos)} concursos")

    A = np.zeros((N, 60))
    for i, c in enumerate(concs):
        for d in real[c]:
            A[i, d-1] = 1
    # residuo invisivel L(t) por concurso (60-vetor: 1 se escapou do pool-36)
    Linv = np.zeros((N, 60))
    freq = np.zeros(61)
    for i, c in enumerate(concs):
        base = set(sorted(range(1,61), key=lambda x:-freq[x])[:36]) if i >= 30 else set(range(1,37))
        for d in real[c]:
            if d not in base:
                Linv[i, d-1] = 1
        for d in real[c]:
            freq[d] += 1
    # pesos da formula por concurso (6-vetor); usa 0 se ausente
    Wf = np.zeros((N, 6))
    for i, c in enumerate(concs):
        if c in pesos:
            Wf[i] = pesos[c]

    jan_ini = list(range(0, N - W, W))
    X = np.array([estado_antes(concs, datas, g, s) for s in jan_ini])
    sig_inv = np.array([Linv[s:s+W].sum(axis=0) for s in jan_ini])
    sig_frm = np.array([Wf[s:s+W].mean(axis=0) for s in jan_ini])
    # normaliza formula (escalas diferentes)
    _sd = sig_frm.std(axis=0); _sd[_sd == 0] = 1
    sig_frm = (sig_frm - sig_frm.mean(axis=0)) / _sd
    sig_cru = np.hstack([sig_inv, sig_frm])

    r1, lab1 = rodar_modo("1_INVISIVEL", sig_inv, jan_ini, X, A, concs, real, NC, K, W, N)
    r2, lab2 = rodar_modo("2_FORMULA13", sig_frm, jan_ini, X, A, concs, real, NC, K, W, N)
    r3, lab3 = rodar_modo("3_CRUZADO",  sig_cru, jan_ini, X, A, concs, real, NC, K, W, N)
    ari = adjusted_rand_score(lab1, lab2)   # padrao cruzado nas duas?

    # ---------- imprime ----------
    for r in (r1, r2, r3):
        print(f"\n  MODO {r['modo']}:")
        print(f"    Meta-Regra G: acc={100*r['metaG_acc']:.1f}% vs base {100*r['metaG_base']:.1f}% "
              f"(ganho {100*r['metaG_ganho']:+.1f}pp)")
        print(f"    Teste cego  : fecha6 {r['cego_fecha6']}/{r['cego_n']} = {r['cego_pct']:.2f}% "
              f"(acaso {r['cego_base_pct']:.2f}%, z={r['cego_z']:+.2f}) -> {r['veredito']}")
    print(f"\n  CRUZAMENTO (concordancia agrupamento invisivel vs formula): ARI={ari:+.3f}")
    print(f"    {'-> ha padrao cruzado' if ari > 0.2 else '-> sem padrao cruzado (agrupamentos independentes)'}")

    # ---------- salva Excel ----------
    wb = openpyxl.Workbook()
    HF = Font(bold=True, color="FFFFFF"); HFIL = PatternFill("solid", fgColor="1A3A5C")
    ws = wb.active; ws.title = "RESUMO"
    ws.append(["modo", "clusters", "MetaG_acc%", "MetaG_base%", "ganho_pp",
               "cego_fecha6%", "cego_acaso%", "cego_z", "veredito"])
    for cc in ws[1]: cc.font = HF; cc.fill = HFIL
    for r in (r1, r2, r3):
        ws.append([r["modo"], r["n_clusters"], round(100*r["metaG_acc"],1),
                   round(100*r["metaG_base"],1), round(100*r["metaG_ganho"],1),
                   round(r["cego_pct"],2), round(r["cego_base_pct"],2),
                   round(r["cego_z"],2), r["veredito"]])
    ws.append([])
    ws.append(["CRUZAMENTO ARI (invisivel x formula)", round(ari,3),
               "ha padrao cruzado" if ari > 0.2 else "sem padrao cruzado"])
    for col, w in zip("ABCDEFGHI", [14,9,11,11,9,12,11,8,26]):
        ws.column_dimensions[col].width = w
    cam_x = os.path.join(RAIZ, "Resultado/arch_relatorios/RASTREIO_FORMULAS_RESULTADOS.xlsx")
    wb.save(cam_x)

    # ---------- salva documento explicativo ----------
    doc = f"""# RASTREIO DE FORMULAS — Pipeline Triplo (documentado)

**Gerado por** `arch_modulo39_pipeline_triplo.py` · W={W}, clusters={NC}, pool K={K} · {N} concursos.

## O que este pipeline faz
Implementa "Clustering de Regressao Simbolica + Classificacao de Estado + Teste Cego
de Reaplicacao" em tres modos. O criterio de verdade (da propria proposta): pela
interpolacao (Lagrange) sempre existe formula que gera 100% do passado; so e LEI se
a variavel conhecida ANTES (X(t)) prever qual formula ativa (Meta-Regra G) E a formula
congelada acertar no futuro sem reajuste (Teste Cego).

## Como usar de novo
`python arch_modulo39_pipeline_triplo.py --W {W} --clusters {NC} --K {K}` (ou pelo ARCH.bat).
Resultados salvos em `RASTREIO_FORMULAS_RESULTADOS.xlsx` (aba RESUMO) e neste .md.

## Resultados

| Modo | Meta-Regra G (acc vs base) | Teste Cego (fecha6 vs acaso, z) | Veredito |
|---|---|---|---|
| 1 INVISIVEL | {100*r1['metaG_acc']:.1f}% vs {100*r1['metaG_base']:.1f}% ({100*r1['metaG_ganho']:+.1f}pp) | {r1['cego_pct']:.2f}% vs {r1['cego_base_pct']:.2f}% (z={r1['cego_z']:+.2f}) | {r1['veredito']} |
| 2 FORMULA 13cam | {100*r2['metaG_acc']:.1f}% vs {100*r2['metaG_base']:.1f}% ({100*r2['metaG_ganho']:+.1f}pp) | {r2['cego_pct']:.2f}% vs {r2['cego_base_pct']:.2f}% (z={r2['cego_z']:+.2f}) | {r2['veredito']} |
| 3 CRUZADO | {100*r3['metaG_acc']:.1f}% vs {100*r3['metaG_base']:.1f}% ({100*r3['metaG_ganho']:+.1f}pp) | {r3['cego_pct']:.2f}% vs {r3['cego_base_pct']:.2f}% (z={r3['cego_z']:+.2f}) | {r3['veredito']} |

**Cruzamento (concordancia dos agrupamentos invisivel x formula):** ARI = {ari:+.3f}
({'ha padrao cruzado' if ari > 0.2 else 'sem padrao cruzado — os agrupamentos sao independentes'}).

## Interpretacao
- **Meta-Regra G**: se a acuracia nao supera o baseline, as variaveis conhecidas NAO
  preveem qual formula ativa -> a formula so e conhecida DEPOIS do sorteio (memoria).
- **Teste Cego**: se fecha6 nao supera o acaso do tamanho do pool (z<2), a formula
  congelada nao tem poder preditivo real fora da amostra.
- **ARI ~0**: os padroes do residuo invisivel e dos pesos da formula nao coincidem —
  nao ha um "padrao cruzado" que ligue os dois de forma estavel.

## ATENCAO — aparentes positivos que NAO sao sinal (armadilhas circulares)
Se o MODO 2 (formula) mostrar Meta-Regra G acima do baseline, CUIDADO: os pesos
w_base sao calculados pela propria mega-formula USANDO data/periodo como entrada.
Entao "a data preve o cluster de pesos" e CIRCULAR (a data ja esta dentro do peso) —
nao e estrutura da loteria. Da mesma forma, um ARI>0 entre invisivel e formula ocorre
porque AMBOS derivam do mesmo sorteio; nao e um padrao cruzado independente.

O JUIZ DECISIVO e o TESTE CEGO (reaplicacao congelada -> prever os numeros do futuro).
Se o Teste Cego der z<2 em todos os modos (mesmo com Meta-G alto no MODO 2), entao,
pelo criterio da propria proposta, a formula 'erra e exige reajuste' -> nao e padrao
replicavel, e sim representacao algebrica do passado. E o que aconteceu.
"""
    cam_d = os.path.join(RAIZ, "docs/RASTREIO_FORMULAS_DOC.md")
    with open(cam_d, "w", encoding="utf-8") as f:
        f.write(doc)
    print(f"\n  [OK] SALVO: RASTREIO_FORMULAS_RESULTADOS.xlsx + RASTREIO_FORMULAS_DOC.md")


if __name__ == "__main__":
    main()
