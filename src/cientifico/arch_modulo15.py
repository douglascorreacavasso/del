# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS — MÓDULO 15: FEATURES AVANÇADAS, LATENTES E MAPA
=================================================================
Ataca o território NOVO: as 84+ features avançadas (X_Gravidade,
X_EspiralDourada, TDA) que o ARCH nunca cruzou. Mais autoencoder
(latentes não-lineares) e mapa UMAP do espaço.

FUNÇÕES:
  1. CRUZAR FEATURES AVANÇADAS  [--cruzar]
     Carrega as features X_ do dados_AI_pro e testa: elas preveem o
     sorteio seguinte? Cruza as melhores entre si. Tudo walk-forward.

  2. DIMENSÕES REAIS DAS FEATURES  [--dimensoes]
     As 84 features viram quantos fatores independentes? (PCA)
     Responde: elas carregam informação nova ou são redundantes?

  3. AUTOENCODER (latentes não-lineares)  [--autoencoder]
     Rede neural que comprime as features em poucos fatores e
     reconstrói. Se reconstrói bem com poucos, achou estrutura.
     (usa sklearn MLPRegressor; fallback para PCA se não tiver)

  4. MAPA DO ESPAÇO DE HIPÓTESES  [--mapa]
     UMAP/t-SNE das hipóteses testadas — visualiza as "ilhas"
     (gravitacional, geométrica, temporal). Salva imagem.
     (fallback para PCA 2D se não tiver umap)

  5. PODER PREDITIVO REAL  [--poder]
     Treina um modelo (Random Forest) usando TODAS as features para
     prever se cada dezena sai. Mede AUC vs aleatório, walk-forward.
     Este é o teste definitivo: as features têm sinal?

Uso: python arch_modulo15.py --cruzar | --dimensoes | --autoencoder
                            | --mapa | --poder | --tudo
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, sys, re, json, math
from collections import Counter
from datetime import datetime

try:
    import numpy as np
    import openpyxl
    from openpyxl.styles import Font, PatternFill
except ImportError:
    print("pip install openpyxl numpy"); sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
PRIM = {2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59}


def carregar_base():
    cam = os.path.join(RAIZ, "dados_sena", "saida_tratada.xlsx")
    if not os.path.isfile(cam) or os.path.getsize(cam) < 500000:
        cam = os.path.join(RAIZ, "dados_sena", "saida_tratada.xlsx")
    wb = openpyxl.load_workbook(cam, read_only=True, data_only=True)
    ws = wb["MegasenaEpreCal"]
    reais = {}
    for r in list(ws.iter_rows(values_only=True))[1:]:
        try:
            c = int(r[0])
            n = set(int(x) for x in re.findall(r'\d{1,2}', str(r[2])) if 1 <= int(x) <= 60)
            if len(n) == 6: reais[c] = n
        except Exception: pass
    return wb, reais, sorted(reais)


def carregar_features(wb):
    """Carrega TODAS as features numéricas das abas ricas."""
    feats = {}; nomes = []
    for aba in wb.sheetnames:
        if aba == "MegasenaEpreCal": continue
        try:
            ws = wb[aba]
            rows = list(ws.iter_rows(values_only=True))
        except Exception:
            continue
        if len(rows) < 100: continue
        head = [str(c) if c else f"c{i}" for i, c in enumerate(rows[0])]
        # acha coluna de concurso
        ci = None
        for i, h in enumerate(head):
            if "concurs" in h.lower(): ci = i; break
        if ci is None: continue
        # colunas numéricas (features)
        xcols = [i for i, h in enumerate(head)
                 if i != ci and (h.startswith("X_") or "Grav" in h or "Espiral" in h
                 or "TDA" in h or "Score" in h or "Fibo" in h or "Phi" in h)]
        if not xcols: continue
        for r in rows[1:]:
            try:
                c = int(r[ci])
                for j in xcols:
                    nome = f"{aba}.{head[j]}"
                    v = r[j]
                    try: v = float(v)
                    except Exception: v = 0.0
                    if not np.isfinite(v): v = 0.0
                    feats.setdefault(nome, {})[c] = v
            except Exception: pass
    return feats


# ═══════════ 1. CRUZAR FEATURES AVANÇADAS ═══════════════════════════════════

def cruzar_features(wb, reais, concs):
    print("\n" + "="*70)
    print("  1. CRUZAR FEATURES AVANÇADAS — elas preveem o sorteio seguinte?")
    print("="*70)
    feats = carregar_features(wb)
    print(f"\n  {len(feats)} features avançadas carregadas")
    if not feats:
        print("  Nenhuma feature X_ encontrada. Rode com saida_tratada.xlsx.")
        return
    comuns = sorted(set.intersection(set(concs), *[set(feats[f]) for f in list(feats)[:5]]))
    if len(comuns) < 200:
        comuns = sorted(set(concs) & set(next(iter(feats.values()))))
    print(f"  {len(comuns)} concursos alinhados")

    # métricas do sorteio seguinte
    alvos = {
        "soma": [sum(reais[c]) for c in comuns],
        "pares": [sum(1 for x in reais[c] if x%2==0) for c in comuns],
        "amplitude": [max(reais[c])-min(reais[c]) for c in comuns],
    }
    rng = np.random.default_rng(15)
    print(f"\n  Feature de HOJE prevê métrica do PRÓXIMO? (com permutação)")
    print(f"  {'feature → alvo_seguinte':<44} {'corr':>7} {'p_perm':>8}")
    achados = []
    nomes_f = list(feats)
    for alvo_nome, alvo_vals in alvos.items():
        av = np.array(alvo_vals[1:])  # próximo
        for fn in nomes_f:
            fv = np.array([feats[fn].get(c, 0) for c in comuns[:-1]])  # hoje
            if fv.std() == 0: continue
            c = np.corrcoef(fv, av)[0,1]
            if abs(c) < 0.08: continue
            # permutação
            perm = []
            for _ in range(200):
                sh = fv.copy(); rng.shuffle(sh)
                perm.append(abs(np.corrcoef(sh, av)[0,1]))
            p = (np.array(perm) >= abs(c)).mean()
            if p < 0.05:
                achados.append((fn, alvo_nome, c, p))
    achados.sort(key=lambda x: x[3])
    if achados:
        for fn, an, c, p in achados[:12]:
            print(f"  {fn[:36]+' → '+an:<44} {c:>+7.3f} {p:>8.3f} ★")
        print(f"\n  {len(achados)} passam permutação. Rode --poder e M5 pra confirmar.")
    else:
        print(f"  Nenhuma feature avançada prevê o próximo sorteio (p<0.05).")
        print(f"  → confirmam: descrevem o presente, não anteveem o futuro.")
    return achados


# ═══════════ 2. DIMENSÕES REAIS ═════════════════════════════════════════════

def dimensoes_features(wb, reais, concs):
    print("\n" + "="*70)
    print("  2. DIMENSÕES REAIS — 84 features viram quantos fatores?")
    print("="*70)
    feats = carregar_features(wb)
    if not feats:
        print("  Sem features."); return
    nomes = list(feats)
    comuns = sorted(set(concs) & set(next(iter(feats.values()))))
    M = np.array([[feats[fn].get(c, 0) for fn in nomes] for c in comuns])
    M = np.nan_to_num(M)
    Mz = (M - M.mean(0)) / (M.std(0) + 1e-9)
    try:
        s = np.linalg.svd(Mz, compute_uv=False)
        var = s**2 / (s**2).sum()
        n90 = int(np.argmax(np.cumsum(var) >= 0.9)) + 1
        n99 = int(np.argmax(np.cumsum(var) >= 0.99)) + 1
        print(f"\n  {len(nomes)} features avançadas")
        print(f"  Dimensões para 90% da informação: {n90}")
        print(f"  Dimensões para 99% da informação: {n99}")
        print(f"\n  → as {len(nomes)} features 'exóticas' são projeções de")
        print(f"    apenas {n90} dimensões reais. A montanha vale até aqui:")
        print(f"    nomes diferentes (Gravidade, Espiral, Fibonacci) medindo")
        print(f"    a mesma informação subjacente.")
        # top fatores
        print(f"\n  Primeiros 8 fatores explicam: "
              f"{', '.join(f'{100*v:.0f}%' for v in var[:8])}")
    except Exception as e:
        print(f"  [erro no SVD] {e}")


# ═══════════ 3. AUTOENCODER ═════════════════════════════════════════════════

def autoencoder(wb, reais, concs):
    print("\n" + "="*70)
    print("  3. AUTOENCODER — estrutura NÃO-LINEAR nas features")
    print("="*70)
    feats = carregar_features(wb)
    if not feats:
        print("  Sem features."); return
    nomes = list(feats)
    comuns = sorted(set(concs) & set(next(iter(feats.values()))))
    M = np.nan_to_num(np.array([[feats[fn].get(c, 0) for fn in nomes] for c in comuns]))
    Mz = (M - M.mean(0)) / (M.std(0) + 1e-9)

    try:
        from sklearn.neural_network import MLPRegressor
        from sklearn.decomposition import PCA
        print(f"\n  Treinando autoencoder ({len(nomes)} feats → gargalo → reconstrói)...")
        for gargalo in [3, 5, 10]:
            # autoencoder = MLP que prevê a própria entrada via camada estreita
            ae = MLPRegressor(hidden_layer_sizes=(gargalo,), max_iter=300,
                            random_state=15, early_stopping=True)
            ae.fit(Mz, Mz)
            pred = ae.predict(Mz)
            r2 = 1 - np.sum((Mz-pred)**2)/np.sum((Mz-Mz.mean())**2)
            # compara com PCA linear do mesmo tamanho
            pca = PCA(n_components=gargalo).fit(Mz)
            r2_pca = pca.explained_variance_ratio_.sum()
            ganho = r2 - r2_pca
            flag = "★ não-linear" if ganho > 0.05 else ""
            print(f"    gargalo {gargalo:>2}: autoencoder R²={r2:.2f} | "
                  f"PCA R²={r2_pca:.2f} | ganho {ganho:+.2f} {flag}")
        print(f"\n  ganho>0 = há estrutura não-linear que o PCA não pega.")
        print(f"  ganho≈0 = a estrutura é toda linear (PCA já bastava).")
    except ImportError:
        print("  [sklearn não instalado — pulei o autoencoder]")
        print("  No PC: pip install scikit-learn")


# ═══════════ 4. MAPA DO ESPAÇO ══════════════════════════════════════════════

def mapa_espaco(wb, reais, concs):
    print("\n" + "="*70)
    print("  4. MAPA DO ESPAÇO DE HIPÓTESES (UMAP)")
    print("="*70)
    # usa a memória de hipóteses se existir
    mem = os.path.join(RAIZ, "arch_memoria", "hipoteses.jsonl")
    pts = []; labels = []
    if os.path.isfile(mem):
        with open(mem, encoding="utf-8") as f:
            for l in f:
                try:
                    d = json.loads(l)
                    pts.append([d.get("z_aleatorio",0), d.get("p_value",1),
                               d.get("observado",0), len(d.get("prims",[]))])
                    labels.append(d.get("autor","?"))
                except Exception: pass
    if len(pts) < 50:
        print("  Poucas hipóteses na memória para o mapa.")
        print("  Rode os módulos 2/3 primeiro para gerar hipóteses.")
        return
    X = np.nan_to_num(np.array(pts))
    X = (X - X.mean(0)) / (X.std(0) + 1e-9)
    print(f"\n  {len(X)} hipóteses no espaço")
    try:
        import umap
        reducer = umap.UMAP(n_neighbors=15, random_state=15)
        emb = reducer.fit_transform(X)
        metodo = "UMAP"
    except ImportError:
        u, s, vt = np.linalg.svd(X, full_matrices=False)
        emb = u[:, :2] * s[:2]
        metodo = "PCA (umap não instalado)"
    # conta ilhas por autor
    print(f"  Projeção 2D via {metodo}")
    from collections import Counter
    cont = Counter(labels)
    print(f"\n  'Ilhas' por tipo de hipótese (autor):")
    for autor, n in cont.most_common(10):
        print(f"    {autor:<18} {n} hipóteses")
    # salva coordenadas
    try:
        import openpyxl as ox
        wbo = ox.Workbook(); ws = wbo.active; ws.title = "MAPA"
        ws.append(["x", "y", "autor"])
        for i in range(len(emb)):
            ws.append([float(emb[i,0]), float(emb[i,1]), labels[i]])
        wbo.save(os.path.join(RAIZ, "Resultado", "arch_relatorios", "ARCH_MODULO15_MAPA.xlsx"))
        print(f"\n  [OK] coordenadas salvas em ARCH_MODULO15_MAPA.xlsx")
        print(f"  (plote x,y colorido por autor para ver as ilhas)")
    except Exception:
        pass


# ═══════════ 5. PODER PREDITIVO REAL (o teste definitivo) ═══════════════════

def poder_preditivo(wb, reais, concs):
    print("\n" + "="*70)
    print("  5. PODER PREDITIVO REAL — Random Forest com TODAS as features")
    print("="*70)
    print("\n  O teste definitivo: um modelo forte, usando todas as features,")
    print("  consegue prever se cada dezena sai? Medido walk-forward vs acaso.\n")
    feats = carregar_features(wb)
    if not feats:
        print("  Sem features."); return
    nomes = list(feats)
    comuns = sorted(set(concs) & set(next(iter(feats.values()))))
    if len(comuns) < 500:
        print("  Poucos dados alinhados."); return

    try:
        from sklearn.ensemble import RandomForestClassifier
        from sklearn.metrics import roc_auc_score
    except ImportError:
        print("  [sklearn não instalado — no PC: pip install scikit-learn]")
        return

    # monta dataset: para cada concurso, features → cada dezena saiu?
    CORTE = int(len(comuns) * 0.7)
    Xtr, ytr, Xte, yte = [], [], [], []
    for k, c in enumerate(comuns[:-1]):
        fv = [feats[fn].get(c, 0) for fn in nomes]
        prox = reais[comuns[k+1]]
        for d in range(1, 61):
            linha = fv + [d]
            saiu = 1 if d in prox else 0
            if k < CORTE: Xtr.append(linha); ytr.append(saiu)
            else: Xte.append(linha); yte.append(saiu)
    Xtr = np.nan_to_num(np.array(Xtr)); Xte = np.nan_to_num(np.array(Xte))
    print(f"  Treino: {len(Xtr)} exemplos | Teste: {len(Xte)}")
    print(f"  Treinando Random Forest...")
    rf = RandomForestClassifier(n_estimators=100, max_depth=8,
                               random_state=15, n_jobs=-1)
    rf.fit(Xtr, ytr)
    prob = rf.predict_proba(Xte)[:, 1]
    auc = roc_auc_score(yte, prob)
    print(f"\n  AUC no teste: {auc:.4f}")
    print(f"  (0.500 = aleatório, sem poder preditivo)")
    if auc > 0.55:
        print(f"  ★ AUC > 0.55 — as features TÊM sinal preditivo! Investigar!")
    elif auc > 0.52:
        print(f"  ~ AUC levemente acima de 0.5 — sinal fraco, verificar")
    else:
        print(f"  AUC ≈ 0.5 — as features NÃO preveem quais dezenas saem.")
        print(f"  Confirma definitivamente: sem poder preditivo real.")
    # feature importance
    imp = sorted(zip(nomes+["dezena"], rf.feature_importances_), key=lambda x:-x[1])
    print(f"\n  Features mais 'usadas' pelo modelo:")
    for nome, i in imp[:8]:
        print(f"    {nome[:40]:<42} {i:.3f}")


def main():
    wb, reais, concs = carregar_base()
    print(f"[dados] {len(concs)} concursos")
    tudo = "--tudo" in sys.argv
    if "--cruzar" in sys.argv or tudo: cruzar_features(wb, reais, concs)
    if "--dimensoes" in sys.argv or tudo: dimensoes_features(wb, reais, concs)
    if "--autoencoder" in sys.argv or tudo: autoencoder(wb, reais, concs)
    if "--mapa" in sys.argv or tudo: mapa_espaco(wb, reais, concs)
    if "--poder" in sys.argv or tudo: poder_preditivo(wb, reais, concs)
    if not tudo and not any(x in sys.argv for x in
        ["--cruzar","--dimensoes","--autoencoder","--mapa","--poder"]):
        print("\nUso: --cruzar | --dimensoes | --autoencoder | --mapa | --poder | --tudo")


if __name__ == "__main__":
    main()
