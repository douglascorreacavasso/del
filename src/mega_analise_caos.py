# -*- coding: utf-8 -*-
"""
mega_analise_caos.py
=====================
2 funcionalidades novas do botao MEGA ANALISE, baseadas em MATEMATICA DO CAOS.
NAO preve numero — procura PADROES MATEMATICOS na historia toda e gera hipoteses.

  FUNCIONALIDADE 1 — RESSONANCIA MODULAR  (modelo "multiplicacao modular")
    Detecta PERIODO/CICLO de duas formas:
      1a) Periodo temporal: dobra a serie (fase = concurso mod P) e mede quanto
          da variancia da SOMA e explicada pela fase (eta^2 estilo ANOVA).
          Varre P e acha o melhor — comparado com SURROGATE (serie embaralhada).
      1b) Multiplicador de ressonancia M: no anel de 60 dezenas, o mapa
          d -> (M*d) mod 60 cria orbitas. Mede se dezenas da mesma orbita
          CO-OCORREM mais que o acaso (cruza com a co-ocorrencia real).
          Varre M (1..2929, igual seu slider) vs SURROGATE (sorteios aleatorios).

  FUNCIONALIDADE 2 — SENSIBILIDADE CAOTICA  (modelo "pendulo duplo / borboleta")
    Mede CAOS DETERMINISTICO via expoente de Lyapunov (Rosenstein):
      - monta um estado por concurso [soma, pares, zonas, espalhamento]
      - acha estados historicos quase identicos (vizinho mais proximo)
      - mede a velocidade com que o futuro deles DIVERGE (lambda)
      - compara com SURROGATE: se lambda ~ aleatorio -> e ruido, nao caos;
        se diverge mais devagar -> ha memoria curta (sinal fraco).
      - ranqueia QUAL variavel e mais caotica x mais inercial.

  GERADOR DE HIPOTESES
    Junta os achados, marca o que bate o surrogate, escreve hipoteses em
    portugues num ledger (igual a Etapa 9), e exporta:
      - JSON pros 2 modelos visuais (mega_analise_caos_dados.json)
      - prompt pronto pra mandar pro seu LLM local (Ollama) expandir
      - relatorio honesto em markdown

Entrada:
  pre_processados/dados_externos/megasena_externo_unificado.(pkl|csv)  [do ETL]
  (fallback: qualquer CSV/xlsx com dezenas que o ETL ja normalizou)

Saidas:
  Resultado/relatorio_mega_analise_caos.md
  Resultado/caos/mega_analise_caos_dados.json     (pros visuais HTML)
  Resultado/caos/hipoteses_caos_ledger.json       (aprendizado acumulado)
  Resultado/caos/prompt_para_LLM.txt              (mandar pro Ollama)
  aba CAOS_Hipoteses no CHUTES_MEGA_SENA.xlsx

Uso:
  python src/mega_analise_caos.py
"""

import os
import sys
import json
import math
import datetime
import numpy as np
import pandas as pd

try:
    from openpyxl import load_workbook  # noqa
    _HAS_OPENPYXL = True
except Exception:
    _HAS_OPENPYXL = False


# ------------------------------------------------------------------ config
N_DEZENAS = 60
P_MAX = 260           # maior periodo temporal testado
M_MAX = 2929          # maior multiplicador modular testado (igual seu slider)
N_SURROGATE_MOD = 200  # surrogates pro teste modular/periodo
N_SURROGATE_LYAP = 24  # surrogates pro Lyapunov (mais caro)
THEILER = 12          # janela p/ ignorar vizinhos temporalmente colados
K_HORIZON = 12        # horizonte de divergencia (concursos a frente)
SEED = 20260630


def _root():
    here = os.path.dirname(os.path.abspath(__file__))
    if os.path.basename(here).lower() == "src":
        return os.path.dirname(here)
    if os.path.isdir(os.path.join(here, "src")):
        return here
    return os.path.dirname(here)


ROOT = _root()
DIR_EXT = os.path.join(ROOT, "pre_processados", "dados_externos")
UNIF_PKL = os.path.join(DIR_EXT, "megasena_externo_unificado.pkl")
UNIF_CSV = os.path.join(DIR_EXT, "megasena_externo_unificado.csv")

DIR_CAOS = os.path.join(ROOT, "Resultado", "caos")
os.makedirs(DIR_CAOS, exist_ok=True)
OUT_JSON = os.path.join(DIR_CAOS, "mega_analise_caos_dados.json")
OUT_LEDGER = os.path.join(DIR_CAOS, "hipoteses_caos_ledger.json")
OUT_PROMPT = os.path.join(DIR_CAOS, "prompt_para_LLM.txt")
REL_MD = os.path.join(ROOT, "Resultado", "relatorio_mega_analise_caos.md")
CHUTES_CANDIDATOS = [
    os.path.join(ROOT, "Resultado", "CHUTES_MEGA_SENA.xlsx"),
    os.path.join(ROOT, "pre_processados", "dados_brutos", "CHUTES_MEGA_SENA.xlsx"),
]


# ------------------------------------------------------------------ carga
def carregar():
    if os.path.isfile(UNIF_PKL):
        df = pd.read_pickle(UNIF_PKL)
    elif os.path.isfile(UNIF_CSV):
        df = pd.read_csv(UNIF_CSV)
    else:
        print("[ERRO] tabela externa nao encontrada. Rode antes:")
        print("       python src/mega_analise_etl_externo.py")
        return None
    nc = [f"n{i}" for i in range(1, 7)]
    if not all(c in df.columns for c in nc):
        print("[ERRO] faltam dezenas n1..n6 na tabela. Rode o ETL de novo.")
        return None
    for c in nc:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=nc).copy()
    df["concurso"] = pd.to_numeric(df["concurso"], errors="coerce")
    df = df.dropna(subset=["concurso"]).sort_values("concurso").reset_index(drop=True)
    for c in nc:
        df[c] = df[c].astype(int)
    return df


def matriz_nums(df):
    return df[[f"n{i}" for i in range(1, 7)]].values.astype(int)


# ============================================================ FUNC 1a: periodo temporal
def eta2_por_periodo(serie, P):
    """fracao da variancia explicada pela fase (concurso mod P)."""
    n = len(serie)
    fase = np.arange(n) % P
    grand = serie.mean()
    ss_tot = float(((serie - grand) ** 2).sum()) or 1e-9
    ss_bet = 0.0
    for f in range(P):
        sel = serie[fase == f]
        if len(sel):
            ss_bet += len(sel) * (sel.mean() - grand) ** 2
    return ss_bet / ss_tot


def detectar_periodo_temporal(soma, rng):
    Ps = range(2, P_MAX + 1)
    scan = [(P, eta2_por_periodo(soma, P)) for P in Ps]
    best_P, best_e = max(scan, key=lambda kv: kv[1])
    # surrogate: embaralha a ordem da serie e refaz o max
    surr_max = []
    for _ in range(N_SURROGATE_MOD):
        s = soma.copy()
        rng.shuffle(s)
        m = max(eta2_por_periodo(s, P) for P in Ps)
        surr_max.append(m)
    surr_max = np.array(surr_max)
    p_val = float((surr_max >= best_e).mean())
    return {
        "best_P": int(best_P),
        "eta2": round(float(best_e), 5),
        "surrogate_p95": round(float(np.percentile(surr_max, 95)), 5),
        "p_value": round(p_val, 4),
        "significativo": bool(p_val < 0.05),
        "scan": [{"P": int(P), "eta2": round(float(e), 5)} for P, e in scan],
    }


# ============================================================ FUNC 1b: multiplicador modular
def matriz_coocorrencia(nums):
    C = np.zeros((N_DEZENAS, N_DEZENAS), dtype=float)
    for row in nums:
        idx = [int(v) - 1 for v in row if 1 <= int(v) <= 60]
        for a in range(len(idx)):
            for b in range(a + 1, len(idx)):
                C[idx[a], idx[b]] += 1
                C[idx[b], idx[a]] += 1
    return C


def score_modular(C, M):
    """soma da co-ocorrencia ao longo das arestas do mapa d->(M*d)%60 (sem fixos)."""
    s = 0.0
    for u in range(N_DEZENAS):
        v = (M * u) % N_DEZENAS
        if v != u:
            s += C[u, v]
    return s


def detectar_multiplicador(nums, rng):
    C = matriz_coocorrencia(nums)
    massa = C.sum() or 1e-9
    Ms = range(2, M_MAX + 1)
    scan = [(M, score_modular(C, M) / massa) for M in Ms]
    best_M, best_s = max(scan, key=lambda kv: kv[1])
    # surrogate: sorteios aleatorios (6 de 60) preservando n de concursos
    n_draws = len(nums)
    surr_max = []
    for _ in range(N_SURROGATE_MOD):
        fake = np.array([rng.choice(N_DEZENAS, size=6, replace=False) + 1 for _ in range(n_draws)])
        Cf = matriz_coocorrencia(fake)
        mf = Cf.sum() or 1e-9
        m = max(score_modular(Cf, M) / mf for M in Ms)
        surr_max.append(m)
    surr_max = np.array(surr_max)
    p_val = float((surr_max >= best_s).mean())
    # arestas do melhor M (pro visual)
    chords = []
    for u in range(N_DEZENAS):
        v = (best_M * u) % N_DEZENAS
        if v != u:
            chords.append([u + 1, v + 1, round(float(C[u, v]), 1)])
    freq = [int((nums == d).sum()) for d in range(1, 61)]
    # downsample do scan pro JSON (cada 8)
    scan_ds = [{"M": int(M), "score": round(float(s), 5)} for i, (M, s) in enumerate(scan) if i % 8 == 0]
    return {
        "N": N_DEZENAS,
        "best_M": int(best_M),
        "score": round(float(best_s), 5),
        "surrogate_p95": round(float(np.percentile(surr_max, 95)), 5),
        "p_value": round(p_val, 4),
        "significativo": bool(p_val < 0.05),
        "freq": freq,
        "chords": chords,
        "scan": scan_ds,
    }


# ============================================================ FUNC 2: Lyapunov / borboleta
FEATURES = ["soma", "qtd_pares", "z1", "z2", "z3", "z4", "espalhamento"]


def construir_estados(nums):
    out = []
    for row in nums:
        r = sorted(int(v) for v in row)
        soma = sum(r)
        pares = sum(1 for v in r if v % 2 == 0)
        z = [0, 0, 0, 0]
        for v in r:
            z[min(3, (v - 1) // 15)] += 1
        espal = float(np.mean(np.diff(r))) if len(r) > 1 else 0.0
        out.append([soma, pares, z[0], z[1], z[2], z[3], espal])
    X = np.array(out, dtype=float)
    # padroniza por coluna
    mu, sd = X.mean(0), X.std(0)
    sd[sd == 0] = 1.0
    return (X - mu) / sd


def lyapunov(X, k_horizon=K_HORIZON, theiler=THEILER):
    """Rosenstein: divergencia media (ln) de vizinhos mais proximos; lambda=slope."""
    n = len(X)
    if n < 50:
        return 0.0, []
    # distancia ao quadrado (n x n) — ok p/ alguns milhares de pontos
    G = X @ X.T
    sq = np.sum(X * X, axis=1)
    D2 = sq[:, None] + sq[None, :] - 2 * G
    np.fill_diagonal(D2, np.inf)
    # mascara janela de Theiler
    for off in range(-theiler, theiler + 1):
        if off == 0:
            continue
        idx = np.arange(max(0, -off), min(n, n - off))
        D2[idx, idx + off] = np.inf
    nn = np.argmin(D2, axis=1)  # vizinho mais proximo de cada i
    curva = []
    for k in range(1, k_horizon + 1):
        difs = []
        for i in range(n - k):
            j = nn[i]
            if j + k < n:
                d = np.linalg.norm(X[i + k] - X[j + k])
                difs.append(math.log(d + 1e-9))
        curva.append(float(np.mean(difs)) if difs else 0.0)
    # slope (lambda) via regressao linear em k=1..K
    ks = np.arange(1, len(curva) + 1)
    if len(curva) >= 2 and np.std(curva) > 0:
        lam = float(np.polyfit(ks, curva, 1)[0])
    else:
        lam = 0.0
    return lam, curva


def lyap_surrogate(X, rng):
    lam_s = []
    for _ in range(N_SURROGATE_LYAP):
        perm = rng.permutation(len(X))
        lam, _ = lyapunov(X[perm])
        lam_s.append(lam)
    return np.array(lam_s)


def analise_caotica(nums, rng):
    X = construir_estados(nums)
    lam_global, curva = lyapunov(X)
    surr = lyap_surrogate(X, rng)
    p_val = float((surr >= lam_global).mean())
    # por variavel (1-D): crescimento de divergencia L(K)-L(1)
    per_var = []
    for j, nome in enumerate(FEATURES):
        xj = X[:, [j]]
        _, cv = lyapunov(xj)
        cresc = (cv[-1] - cv[0]) if len(cv) >= 2 else 0.0
        per_var.append({"var": nome, "crescimento_divergencia": round(float(cresc), 4),
                        "lambda": round(float(np.polyfit(np.arange(1, len(cv) + 1), cv, 1)[0])
                                        if len(cv) >= 2 and np.std(cv) > 0 else 0.0, 5)})
    per_var.sort(key=lambda d: d["lambda"], reverse=True)
    # trajetorias de exemplo pro visual: pega 1 estado recente e seus K vizinhos,
    # acompanha a soma normalizada divergindo
    n = len(X)
    base_i = n - K_HORIZON - 2
    trajs = []
    if base_i > THEILER + 5:
        G = X @ X.T
        sq = np.sum(X * X, 1)
        d2 = sq + sq[base_i] - 2 * G[base_i]
        d2[max(0, base_i - THEILER):base_i + THEILER + 1] = np.inf
        viz = np.argsort(d2)[:8]
        for vi in [base_i] + list(viz):
            serie = [float(X[vi + k, 0]) for k in range(K_HORIZON) if vi + k < n]
            trajs.append(serie)
    return {
        "lambda_global": round(float(lam_global), 5),
        "lambda_surrogate_p95": round(float(np.percentile(surr, 95)), 5),
        "p_value": round(p_val, 4),
        "ha_determinismo": bool(p_val < 0.05 and lam_global > float(np.percentile(surr, 95))),
        "curva_divergencia": [round(c, 4) for c in curva],
        "por_variavel": per_var,
        "trajetorias_exemplo": trajs,
    }


# ============================================================ hipoteses
def gerar_hipoteses(per, mod, caos):
    H = []
    # periodo
    if per["significativo"]:
        H.append(f"[PERIODO] A soma dos sorteios mostra ressonancia no periodo P={per['best_P']} "
                 f"(eta^2={per['eta2']} > surrogate95={per['surrogate_p95']}, p={per['p_value']}). "
                 f"SUSPEITA REAL — vale isolar os concursos por fase mod {per['best_P']} e comparar zonas.")
    else:
        H.append(f"[PERIODO] Nenhum periodo temporal bateu o surrogate (melhor P={per['best_P']}, "
                 f"eta^2={per['eta2']}, p={per['p_value']}). A soma NAO tem ciclo detectavel — "
                 f"consistente com aleatorio.")
    # modular
    if mod["significativo"]:
        H.append(f"[MODULAR] O multiplicador M={mod['best_M']} alinha orbitas do anel de 60 com a "
                 f"co-ocorrencia real (score={mod['score']} > surr95={mod['surrogate_p95']}, p={mod['p_value']}). "
                 f"Dezenas da mesma orbita d->{mod['best_M']}*d mod 60 saem juntas mais que o acaso.")
    else:
        H.append(f"[MODULAR] Nenhum multiplicador (M ate {M_MAX}) fez as orbitas coincidirem com a "
                 f"co-ocorrencia acima do acaso (melhor M={mod['best_M']}, p={mod['p_value']}). "
                 f"A 'tabuada no circulo' e so geometria bonita aqui — sem sinal nos dados.")
    # caos
    if caos["ha_determinismo"]:
        H.append(f"[CAOS] Lyapunov global={caos['lambda_global']} ACIMA do surrogate "
                 f"({caos['lambda_surrogate_p95']}), p={caos['p_value']}: ha dinamica determinista de "
                 f"curto prazo (estados parecidos divergem de forma estruturada, nao instantanea).")
    else:
        H.append(f"[CAOS] Lyapunov global={caos['lambda_global']} ~ surrogate "
                 f"({caos['lambda_surrogate_p95']}), p={caos['p_value']}: estados historicos quase "
                 f"identicos divergem como ruido. NAO e caos deterministico — e aleatorio. "
                 f"(Se as bolas tivessem fisica viciada tipo pendulo duplo, isso apareceria aqui.)")
    # variavel mais/menos caotica
    if caos["por_variavel"]:
        mais = caos["por_variavel"][0]["var"]
        menos = caos["por_variavel"][-1]["var"]
        H.append(f"[VARIAVEL] Mais caotica (diverge mais rapido): '{mais}'. "
                 f"Mais inercial (memoria mais longa): '{menos}'. "
                 f"Exploratorio — use '{menos}' como ancora de regime, nao pra cravar numero.")
    return H


def atualizar_ledger(hipoteses):
    led = []
    if os.path.isfile(OUT_LEDGER):
        try:
            led = json.load(open(OUT_LEDGER, encoding="utf-8"))
        except Exception:
            led = []
    carimbo = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    for h in hipoteses:
        led.append({"data": carimbo, "hipotese": h})
    json.dump(led, open(OUT_LEDGER, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return len(led)


def escrever_prompt_llm(per, mod, caos, hipoteses):
    txt = f"""Voce e um cientista de dados cetico. Abaixo estao resultados de 2 analises de
matematica do caos sobre {datetime.datetime.now():%Y-%m-%d} da Mega-Sena (todos os concursos).
Sua tarefa: criticar, propor novas hipoteses de PADROES MATEMATICOS (nao de numeros) e
dizer quais valem testar. Seja honesto: a Mega-Sena e provavelmente aleatoria.

== Ressonancia modular (periodo) ==
periodo temporal: best_P={per['best_P']} eta2={per['eta2']} p={per['p_value']} signif={per['significativo']}
multiplicador modular: best_M={mod['best_M']} score={mod['score']} p={mod['p_value']} signif={mod['significativo']}

== Sensibilidade caotica (Lyapunov) ==
lambda_global={caos['lambda_global']} surrogate95={caos['lambda_surrogate_p95']} p={caos['p_value']} determinismo={caos['ha_determinismo']}
ranking de variaveis (mais->menos caotica): {[v['var'] for v in caos['por_variavel']]}

== Hipoteses automaticas geradas ==
""" + "\n".join(f"- {h}" for h in hipoteses) + """

Responda em portugues: (1) quais hipoteses sobrevivem ao ceticismo, (2) 3 novos testes
matematicos que voce faria nesses 2 modelos, (3) o que NAO vale a pena perseguir.
"""
    open(OUT_PROMPT, "w", encoding="utf-8").write(txt)


def gravar_aba_hipoteses(hipoteses):
    if not _HAS_OPENPYXL:
        return None
    alvo = next((c for c in CHUTES_CANDIDATOS if os.path.isfile(c)), CHUTES_CANDIDATOS[0])
    os.makedirs(os.path.dirname(alvo), exist_ok=True)
    df = pd.DataFrame({"#": range(1, len(hipoteses) + 1), "hipotese_caos": hipoteses})
    existe = os.path.isfile(alvo)
    kwargs = {"engine": "openpyxl"}
    if existe:
        kwargs.update({"mode": "a", "if_sheet_exists": "replace"})
    with pd.ExcelWriter(alvo, **kwargs) as w:
        df.to_excel(w, sheet_name="CAOS_Hipoteses", index=False)
    return alvo


# ------------------------------------------------------------------ main
def main():
    print("=" * 64)
    print("  MEGA ANALISE — Matematica do Caos (periodo + borboleta)")
    print("=" * 64)
    rng = np.random.default_rng(SEED)

    df = carregar()
    if df is None:
        return 1
    nums = matriz_nums(df)
    soma = nums.sum(axis=1).astype(float)
    print(f"[..] Simulacao historica sobre {len(df)} concursos "
          f"({int(df['concurso'].min())} a {int(df['concurso'].max())}).")

    print("[1a] Detectando periodo temporal (com surrogate)...")
    per = detectar_periodo_temporal(soma, rng)
    print(f"     melhor P={per['best_P']}  eta2={per['eta2']}  p={per['p_value']}  "
          f"signif={per['significativo']}")

    print("[1b] Varrendo multiplicador modular 2..%d (com surrogate)..." % M_MAX)
    mod = detectar_multiplicador(nums, rng)
    print(f"     melhor M={mod['best_M']}  score={mod['score']}  p={mod['p_value']}  "
          f"signif={mod['significativo']}")

    print("[2] Sensibilidade caotica (Lyapunov + surrogate)...")
    caos = analise_caotica(nums, rng)
    print(f"     lambda={caos['lambda_global']}  surr95={caos['lambda_surrogate_p95']}  "
          f"p={caos['p_value']}  determinismo={caos['ha_determinismo']}")

    print("[H] Gerando hipoteses...")
    hipoteses = gerar_hipoteses(per, mod, caos)
    for h in hipoteses:
        print("     - " + h[:96] + ("..." if len(h) > 96 else ""))

    # exporta JSON pros visuais
    dados = {
        "meta": {
            "gerado": datetime.datetime.now().isoformat(timespec="seconds"),
            "n_concursos": int(len(df)),
            "concurso_min": int(df["concurso"].min()),
            "concurso_max": int(df["concurso"].max()),
        },
        "periodo": per,
        "modular": mod,
        "caos": caos,
        "hipoteses": hipoteses,
    }
    json.dump(dados, open(OUT_JSON, "w", encoding="utf-8"), ensure_ascii=False)
    n_led = atualizar_ledger(hipoteses)
    escrever_prompt_llm(per, mod, caos, hipoteses)
    alvo = gravar_aba_hipoteses(hipoteses)

    # relatorio honesto
    md = f"""# Relatorio MEGA ANALISE — Matematica do Caos

Gerado: {datetime.datetime.now():%Y-%m-%d %H:%M}
Simulacao historica: {int(df['concurso'].min())} a {int(df['concurso'].max())} (n={len(df)})

> Estes 2 modelos sao LENTES matematicas. So vale como padrao o que bate o
> SURROGATE (dados embaralhados/aleatorios). Sem isso, e so desenho bonito.

## 1) Ressonancia Modular (modelo da multiplicacao no circulo)
**1a — Periodo temporal:** melhor P = **{per['best_P']}**, eta^2 = {per['eta2']}
(surrogate p95 = {per['surrogate_p95']}), p = {per['p_value']} -> **{'SIGNIFICATIVO' if per['significativo'] else 'sem sinal'}**.

**1b — Multiplicador modular:** melhor M = **{mod['best_M']}**, score = {mod['score']}
(surrogate p95 = {mod['surrogate_p95']}), p = {mod['p_value']} -> **{'SIGNIFICATIVO' if mod['significativo'] else 'sem sinal'}**.

## 2) Sensibilidade Caotica (modelo do pendulo duplo / borboleta)
Lyapunov global = **{caos['lambda_global']}** (surrogate p95 = {caos['lambda_surrogate_p95']}),
p = {caos['p_value']} -> **{'HA determinismo de curto prazo' if caos['ha_determinismo'] else 'indistinguivel de ruido'}**.

Ranking de variaveis (mais -> menos caotica):
{chr(10).join('- ' + v['var'] + '  (lambda=' + str(v['lambda']) + ')' for v in caos['por_variavel'])}

## Hipoteses geradas (ledger: {n_led} acumuladas)
{chr(10).join(str(i+1) + '. ' + h for i, h in enumerate(hipoteses))}

## Arquivos
- Visual modular + borboleta leem: `Resultado/caos/mega_analise_caos_dados.json`
- Prompt pro seu LLM local: `Resultado/caos/prompt_para_LLM.txt`
- Ledger de hipoteses: `Resultado/caos/hipoteses_caos_ledger.json`
{('- aba CAOS_Hipoteses em ' + os.path.relpath(alvo, ROOT)) if alvo else ''}

> Veredito honesto: a Mega-Sena tende a sair aleatoria nos dois testes. O valor
> aqui NAO e prever numero — e ter um metodo rigoroso pra MEDIR padrao matematico
> e parar de perseguir o que e ruido. Quando algo bater o surrogate, ai sim vale
> investigar.
"""
    open(REL_MD, "w", encoding="utf-8").write(md)

    print("\n[OK] Saidas:")
    print("     " + os.path.relpath(OUT_JSON, ROOT))
    print("     " + os.path.relpath(OUT_PROMPT, ROOT))
    print("     " + os.path.relpath(OUT_LEDGER, ROOT))
    print("     " + os.path.relpath(REL_MD, ROOT))
    if alvo:
        print("     aba CAOS_Hipoteses em " + os.path.relpath(alvo, ROOT))
    print("\n[CONCLUIDO] Matematica do caos rodou.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
