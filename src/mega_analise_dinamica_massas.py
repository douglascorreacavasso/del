# -*- coding: utf-8 -*-
"""
mega_analise_dinamica_massas.py
================================
MOTOR do botao MEGA ANALISE (roda DEPOIS da Mega Formula).

Implementa SO os cruzamentos que ainda NAO existem no seu sistema, usando os
dados externos novos (arrecadacao, premio, cidade/UF) que o ETL preparou.
NAO duplica vizinhanca/zonas/entropia que voce ja tem — ele PEGA a sua
vizinhanca +-1 e CRUZA com a forca financeira.

Os 4 calculos novos:
  A) FATOR DE ELASTICIDADE DO PREMIO (fator_massa)
     peso log-normalizado (1.0 a 3.0) por concurso = arrecadacao x acumulado.
     Concurso comum ~1.0; Mega da Virada ~3.0. (era codigo morto no 5polos)

  B) JANELA MOVEL PONDERADA POR MASSA (rolling 50)
     energia de cada zona do volante (1-15/16-30/31-45/46-60) ponderada pelo
     fator_massa. Mostra qual zona esta SATURADA (energia alta) e qual esta
     FRIA (compensacao estatistica chegando) — a sua tese de anti-consenso.

  C) DELTA DE VIZINHANCA POR PERIODO (deriva)
     em cada janela de 50, calcula o espalhamento medio dos 6 mais quentes e
     o quanto ele se desloca de janela pra janela (o "1 virou 2 virou 10").

  D) GEOMARKETING LEVE (UF anti-consenso)  [EXPLORATORIO — amostra pequena]
     frequencia de UF ganhadora + faixa de renda (proxy estatico, sem IBGE).
     So ~22% dos concursos tem UF (so quando alguem ganha). Entra no funil de
     valor esperado, NAO na escolha de dezena. Marcado como fraco no relatorio.

  E) PALPITE MEGA ANALISE (o cruzamento final)
     pega a vizinhanca +-1 do ultimo sorteio, rankeia por frequencia recente e
     REDIRECIONA o peso pra zona mais FRIA (menor energia ponderada por massa),
     evitando a zona saturada. Gera 6 dezenas + os trios (n-1,n,n+1).

  F) BACKTEST HONESTO
     nos ultimos N concursos: a ponderacao por massa BATE a versao sem massa?
     (vs aleatorio 0.60/6). Sem dourar — o ganho aqui e marginal por natureza.

Entrada:
  pre_processados/dados_externos/megasena_externo_unificado.(pkl|csv)  [do ETL]

Saidas:
  aba MEGA_ANALISE            (palpite + energia das zonas + fator_massa recente)
  aba MEGA_ANALISE_Periodos   (deriva/espalhamento por janela de 50)
  aba MEGA_ANALISE_Geo        (UF x faixa renda — exploratorio)
   -> em Resultado/CHUTES_MEGA_SENA.xlsx (e copia em dados_brutos/)
  Resultado/relatorio_mega_analise.md   (raciocinio + veredito honesto)

Uso:
  python src/mega_analise_dinamica_massas.py
"""

import os
import sys
import datetime
import numpy as np
import pandas as pd

try:
    from openpyxl import load_workbook  # noqa
    _HAS_OPENPYXL = True
except Exception:
    _HAS_OPENPYXL = False


# ------------------------------------------------------------------ config
JANELA = 50          # tamanho da janela movel (concursos)
N_BACKTEST = 200     # quantos concursos finais testar no backtest honesto
ZONAS = [(1, 15), (16, 30), (31, 45), (46, 60)]
ZONA_NOME = ["Z1(1-15)", "Z2(16-30)", "Z3(31-45)", "Z4(46-60)"]

# proxy estatico de "faixa de renda" por UF (PIB per capita aprox, sem IBGE).
# So pro geomarketing exploratorio — NAO e dado oficial, e ranking grosseiro.
UF_TIER = {
    "DF": "muito_alta", "SP": "alta", "RJ": "alta", "SC": "alta", "RS": "alta",
    "PR": "alta", "MS": "media", "MT": "media", "GO": "media", "ES": "media",
    "MG": "media", "TO": "media", "RO": "media", "AM": "media",
    "BA": "baixa", "PE": "baixa", "CE": "baixa", "PB": "baixa", "RN": "baixa",
    "SE": "baixa", "AL": "baixa", "PI": "baixa", "MA": "baixa", "PA": "baixa",
    "AC": "baixa", "AP": "baixa", "RR": "baixa",
}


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

CHUTES_CANDIDATOS = [
    os.path.join(ROOT, "Resultado", "CHUTES_MEGA_SENA.xlsx"),
    os.path.join(ROOT, "pre_processados", "dados_brutos", "CHUTES_MEGA_SENA.xlsx"),
    os.path.join(ROOT, "dados_sena", "CHUTES_MEGA_SENA.xlsx"),
]
REL_MD = os.path.join(ROOT, "Resultado", "relatorio_mega_analise.md")


# ------------------------------------------------------------------ carga
def carregar_externo():
    if os.path.isfile(UNIF_PKL):
        df = pd.read_pickle(UNIF_PKL)
    elif os.path.isfile(UNIF_CSV):
        df = pd.read_csv(UNIF_CSV)
    else:
        print("[ERRO] Tabela externa nao encontrada. Rode antes:")
        print("       python src/mega_analise_etl_externo.py")
        return None
    ncols = [f"n{i}" for i in range(1, 7)]
    if not all(c in df.columns for c in ncols):
        print("[ERRO] A tabela externa nao tem as dezenas n1..n6.")
        print("       Rode o ETL de novo (ele agora extrai as dezenas).")
        return None
    for c in ncols:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=ncols).copy()
    df["concurso"] = pd.to_numeric(df["concurso"], errors="coerce")
    df = df.dropna(subset=["concurso"]).sort_values("concurso").reset_index(drop=True)
    for c in ncols:
        df[c] = df[c].astype(int)
    return df


def nums_array(df):
    return df[[f"n{i}" for i in range(1, 7)]].values


# ------------------------------------------------------------------ A) fator de massa
def calcular_fator_massa(df):
    arr = pd.to_numeric(df.get("arrecadacao_reais"), errors="coerce")
    acu = pd.to_numeric(df.get("valor_acumulado"), errors="coerce")
    peso_arr = np.log1p(arr.fillna(0))
    peso_acu = np.log1p(acu.fillna(0))
    fator = peso_arr * peso_acu
    # normaliza 1.0..3.0 usando so onde ha arrecadacao real (>0)
    mask = arr.fillna(0) > 0
    if mask.sum() >= 5:
        lo, hi = fator[mask].min(), fator[mask].max()
        rng = (hi - lo) or 1.0
        fm = 1.0 + 2.0 * ((fator - lo) / rng)
    else:
        fm = pd.Series(1.0, index=df.index)
    fm[~mask] = 1.0           # sem dado financeiro -> peso neutro
    fm = fm.clip(1.0, 3.0)
    df = df.copy()
    df["fator_massa"] = fm.values
    df["tem_financeiro"] = mask.values
    return df


# ------------------------------------------------------------------ B) janela movel ponderada
def _zona_de(n):
    for i, (a, b) in enumerate(ZONAS):
        if a <= n <= b:
            return i
    return 3


def energia_zonas_ponderada(df, janela=JANELA):
    """Para cada concurso, conta dezenas por zona * fator_massa; soma rolling."""
    nums = nums_array(df)
    fmv = df["fator_massa"].values
    cont = np.zeros((len(df), 4))
    for i in range(len(df)):
        peso = fmv[i]
        for n in nums[i]:
            cont[i, _zona_de(int(n))] += peso
    dfz = pd.DataFrame(cont, columns=ZONA_NOME)
    energia = dfz.rolling(window=janela, min_periods=max(5, janela // 2)).sum()
    return energia


# ------------------------------------------------------------------ C) deriva de vizinhanca por periodo
def deriva_por_periodo(df, janela=JANELA):
    """Em blocos de 'janela', pega os 6 mais quentes e mede espalhamento + drift."""
    nums = nums_array(df)
    conc = df["concurso"].values
    linhas = []
    prev_hot = None
    for start in range(0, len(df) - janela + 1, janela):
        bloco = nums[start:start + janela].ravel()
        freq = pd.Series(bloco).value_counts()
        hot6 = sorted(freq.index[:6].tolist())
        # espalhamento = distancia media entre dezenas consecutivas do top6
        if len(hot6) >= 2:
            difs = np.diff(sorted(hot6))
            espalhamento = float(np.mean(difs))
        else:
            espalhamento = 0.0
        # drift = distancia media dos hot6 vs hot6 do bloco anterior
        if prev_hot is not None and len(prev_hot) == len(hot6):
            drift = float(np.mean([abs(a - b) for a, b in zip(hot6, prev_hot)]))
        else:
            drift = np.nan
        # zona dominante do bloco
        zc = np.zeros(4)
        for n in bloco:
            zc[_zona_de(int(n))] += 1
        linhas.append({
            "bloco_inicio_concurso": int(conc[start]),
            "bloco_fim_concurso": int(conc[min(start + janela - 1, len(df) - 1)]),
            "top6_quentes": "-".join(f"{x:02d}" for x in hot6),
            "espalhamento_medio": round(espalhamento, 2),
            "drift_vs_bloco_anterior": round(drift, 2) if drift == drift else None,
            "zona_dominante": ZONA_NOME[int(np.argmax(zc))],
        })
        prev_hot = hot6
    return pd.DataFrame(linhas)


# ------------------------------------------------------------------ D) geomarketing leve
def geomarketing_uf(df):
    if "uf" not in df.columns:
        return pd.DataFrame(columns=["uf", "vitorias", "faixa_renda", "pct"])
    uf = df["uf"].dropna().astype(str).str.upper()
    uf = uf[uf.str.len() == 2]
    if uf.empty:
        return pd.DataFrame(columns=["uf", "vitorias", "faixa_renda", "pct"])
    vc = uf.value_counts()
    tot = int(vc.sum())
    out = pd.DataFrame({
        "uf": vc.index,
        "vitorias": vc.values,
        "faixa_renda": [UF_TIER.get(u, "desconhecida") for u in vc.index],
        "pct": (100 * vc.values / tot).round(1),
    })
    return out.reset_index(drop=True)


# ------------------------------------------------------------------ E) palpite cruzado
def freq_recente(nums, ate_idx, janela=120):
    ini = max(0, ate_idx - janela)
    bloco = nums[ini:ate_idx].ravel()
    return pd.Series(bloco).value_counts()


def gerar_palpite_massa(df, energia, idx_alvo=None):
    """
    idx_alvo = posicao no df cujo ULTIMO sorteio (idx_alvo-1) gera a vizinhanca.
    Retorna (palpite6, trios, zona_fria, zona_quente, candidatos_rankeados).
    """
    nums = nums_array(df)
    if idx_alvo is None:
        idx_alvo = len(df)
    ultimo = nums[idx_alvo - 1]

    # zona fria/quente pela energia ponderada na posicao mais recente disponivel
    e_idx = min(idx_alvo - 1, len(energia) - 1)
    erow = energia.iloc[e_idx]
    if erow.isna().all():
        # fallback: energia simples sem massa
        zona_fria = int(np.argmin([1, 1, 1, 1]))
        zona_quente = 0
        pesos_zona = np.array([1.0, 1.0, 1.0, 1.0])
    else:
        vals = erow.values.astype(float)
        zona_quente = int(np.argmax(vals))
        zona_fria = int(np.argmin(vals))
        # peso por zona: favorece fria (anti-consenso), penaliza saturada
        inv = vals.max() - vals + 1e-6
        pesos_zona = inv / inv.sum()

    # vizinhanca +-1 do ultimo sorteio
    cand = set()
    for n in ultimo:
        for d in (-1, 0, 1):
            v = int(n) + d
            if 1 <= v <= 60:
                cand.add(v)
    cand = sorted(cand)

    # score = freq recente * peso da zona do candidato
    fr = freq_recente(nums, idx_alvo, janela=120)
    score = {}
    for v in cand:
        f = float(fr.get(v, 0)) + 0.5
        pz = pesos_zona[_zona_de(v)]
        score[v] = f * (0.5 + pz)   # combina quente + anti-consenso de zona
    rank = sorted(score.items(), key=lambda kv: kv[1], reverse=True)
    palpite = sorted([v for v, _ in rank[:6]])

    # trios (n-1,n,n+1) ao redor dos 3 polos mais quentes do palpite
    polos = [v for v, _ in rank[:3]]
    trios = []
    for p in polos:
        trio = [x for x in (p - 1, p, p + 1) if 1 <= x <= 60]
        trios.append(trio)

    cand_rank = pd.DataFrame(
        [{"dezena": v, "score": round(s, 3), "zona": ZONA_NOME[_zona_de(v)]}
         for v, s in rank]
    )
    return palpite, trios, zona_fria, zona_quente, cand_rank


# ------------------------------------------------------------------ F) backtest honesto
def backtest(df, energia, n=N_BACKTEST):
    nums = nums_array(df)
    ini = max(JANELA + 5, len(df) - n)
    hits_massa, hits_base = [], []
    for idx in range(ini, len(df)):
        real = set(int(x) for x in nums[idx])
        # COM massa
        pm, _, _, _, _ = gerar_palpite_massa(df, energia, idx_alvo=idx)
        hits_massa.append(len(set(pm) & real))
        # SEM massa: mesma vizinhanca, so freq recente (sem peso de zona)
        ultimo = nums[idx - 1]
        cand = sorted({int(v) for nn in ultimo for v in (nn - 1, nn, nn + 1) if 1 <= v <= 60})
        fr = freq_recente(nums, idx, 120)
        base = sorted(cand, key=lambda v: fr.get(v, 0), reverse=True)[:6]
        hits_base.append(len(set(base) & real))
    aleat = 6 * 6 / 60  # esperanca de acertos jogando 6 numeros = 0.60
    return {
        "n_testes": len(hits_massa),
        "media_com_massa": round(float(np.mean(hits_massa)), 4) if hits_massa else 0,
        "media_sem_massa": round(float(np.mean(hits_base)), 4) if hits_base else 0,
        "aleatorio_esperado": round(aleat, 4),
    }


# ------------------------------------------------------------------ gravacao
def _achar_chutes():
    for c in CHUTES_CANDIDATOS:
        if os.path.isfile(c):
            return c
    # nenhum existe -> cria em Resultado/
    os.makedirs(os.path.dirname(CHUTES_CANDIDATOS[0]), exist_ok=True)
    return CHUTES_CANDIDATOS[0]


def gravar_abas(abas: dict):
    """abas = {nome_aba: dataframe}. Escreve no CHUTES, replace se ja existe."""
    if not _HAS_OPENPYXL:
        print("[AVISO] openpyxl ausente — salvando CSVs em Resultado/ no lugar das abas.")
        for nome, dframe in abas.items():
            p = os.path.join(ROOT, "Resultado", f"{nome}.csv")
            dframe.to_csv(p, index=False, encoding="utf-8-sig")
        return [os.path.join(ROOT, "Resultado", f"{n}.csv") for n in abas]

    destinos = []
    alvo = _achar_chutes()
    existe = os.path.isfile(alvo)
    modo = "a" if existe else "w"
    kwargs = {"engine": "openpyxl"}
    if modo == "a":
        kwargs.update({"mode": "a", "if_sheet_exists": "replace"})
    with pd.ExcelWriter(alvo, **kwargs) as w:
        for nome, dframe in abas.items():
            dframe.to_excel(w, sheet_name=nome[:31], index=False)
    destinos.append(alvo)

    # copia pro outro local (mantem dados_brutos e Resultado em sincronia)
    outro = (CHUTES_CANDIDATOS[1] if alvo == CHUTES_CANDIDATOS[0] else CHUTES_CANDIDATOS[0])
    try:
        os.makedirs(os.path.dirname(outro), exist_ok=True)
        import shutil
        shutil.copy2(alvo, outro)
        destinos.append(outro)
    except Exception:
        pass
    return destinos


# ------------------------------------------------------------------ main
def main():
    print("=" * 64)
    print("  MEGA ANALISE — Dinamica de Massas (cruzamento financeiro)")
    print("=" * 64)

    df = carregar_externo()
    if df is None:
        return 1
    print(f"[..] Concursos: {int(df['concurso'].min())} -> {int(df['concurso'].max())} (n={len(df)})")

    # A
    df = calcular_fator_massa(df)
    cov = df["tem_financeiro"].mean() * 100
    print(f"[A] Fator de massa calculado — {cov:.0f}% dos concursos com dado financeiro.")

    # B
    energia = energia_zonas_ponderada(df)
    print("[B] Energia ponderada por zona (janela movel) calculada.")

    # C
    periodos = deriva_por_periodo(df)
    print(f"[C] Deriva por periodo: {len(periodos)} blocos de {JANELA} concursos.")

    # D
    geo = geomarketing_uf(df)
    print(f"[D] Geomarketing UF: {len(geo)} estados (EXPLORATORIO, amostra ~{int(df['uf'].notna().sum()) if 'uf' in df else 0}).")

    # E
    palpite, trios, zfria, zquente, cand_rank = gerar_palpite_massa(df, energia)
    proximo = int(df["concurso"].max()) + 1
    print(f"[E] Palpite MEGA ANALISE p/ concurso {proximo}: {palpite}")
    print(f"    zona quente(saturada)={ZONA_NOME[zquente]} | zona fria(alvo)={ZONA_NOME[zfria]}")

    # F
    bt = backtest(df, energia)
    print(f"[F] Backtest {bt['n_testes']} concursos: com_massa={bt['media_com_massa']} | "
          f"sem_massa={bt['media_sem_massa']} | aleatorio={bt['aleatorio_esperado']}")

    # ---- monta abas
    energia_recente = energia.tail(1).copy()
    energia_recente.insert(0, "concurso_ref", int(df["concurso"].iloc[-1]))

    aba_principal = pd.DataFrame({
        "concurso_alvo": [proximo],
        "palpite_mega_analise": [" ".join(f"{x:02d}" for x in palpite)],
        "trios_escolta": [" | ".join("-".join(f"{y:02d}" for y in t) for t in trios)],
        "zona_saturada_evitar": [ZONA_NOME[zquente]],
        "zona_fria_priorizar": [ZONA_NOME[zfria]],
        "fator_massa_ultimo_concurso": [round(float(df["fator_massa"].iloc[-1]), 3)],
        "cobertura_financeira_%": [round(cov, 1)],
        "backtest_com_massa": [bt["media_com_massa"]],
        "backtest_sem_massa": [bt["media_sem_massa"]],
        "backtest_aleatorio": [bt["aleatorio_esperado"]],
    })

    abas = {
        "MEGA_ANALISE": aba_principal,
        "MEGA_ANALISE_Periodos": periodos,
        "MEGA_ANALISE_Geo": geo,
    }
    destinos = gravar_abas(abas)
    print("\n[OK] Abas gravadas em:")
    for d in destinos:
        print("     " + os.path.relpath(d, ROOT))

    # ---- relatorio honesto
    ganho_massa = bt["media_com_massa"] - bt["media_sem_massa"]
    veredito = ("a ponderacao por massa AJUDOU um tico" if ganho_massa > 0.01
                else ("ficou IGUAL (massa nao mudou nada mensuravel)" if abs(ganho_massa) <= 0.01
                      else "a ponderacao por massa PIOROU — sinal de overfit ou ruido"))
    md = f"""# Relatorio MEGA ANALISE — Dinamica de Massas

Gerado: {datetime.datetime.now():%Y-%m-%d %H:%M}
Concursos analisados: {int(df['concurso'].min())} a {int(df['concurso'].max())} (n={len(df)})

## O que este modulo cruzou (que o resto do sistema NAO fazia)
1. **Fator de massa** (arrecadacao x acumulado, log-normalizado 1.0-3.0) — cobertura {cov:.0f}%.
2. **Energia de zona ponderada por massa** (janela {JANELA}) — pra achar zona saturada x fria.
3. **Deriva de vizinhanca por periodo** — {len(periodos)} blocos; mede o "1 virou 2 virou 10".
4. **Geomarketing UF** (EXPLORATORIO) — amostra pequena ({int(df['uf'].notna().sum()) if 'uf' in df else 0} concursos com UF).

## Palpite para o concurso {proximo}
- Dezenas: **{' '.join(f'{x:02d}' for x in palpite)}**
- Trios escolta (n-1,n,n+1): {' | '.join('-'.join(f'{y:02d}' for y in t) for t in trios)}
- Zona saturada (evitar): **{ZONA_NOME[zquente]}** | Zona fria (priorizar): **{ZONA_NOME[zfria]}**

## Backtest honesto ({bt['n_testes']} concursos finais)
| Metodo | Acertos medios /6 |
|---|---|
| Vizinhanca + peso de massa | {bt['media_com_massa']} |
| Vizinhanca pura (sem massa) | {bt['media_sem_massa']} |
| Aleatorio esperado | {bt['aleatorio_esperado']} |

**Veredito:** {veredito}.

> Honestidade: o ganho de qualquer camada estatistica na Mega-Sena e marginal
> por definicao — o jogo e indistinguivel de aleatorio. A camada financeira
> serve melhor pro **funil de valor esperado** (anti-consenso: ganhar sozinho)
> do que pra cravar dezena. A camada geografica e fraca (so {int(df['uf'].notna().sum()) if 'uf' in df else 0}
> pontos) e fica como exploratoria. Nada aqui promete acertar a sena.
"""
    os.makedirs(os.path.dirname(REL_MD), exist_ok=True)
    with open(REL_MD, "w", encoding="utf-8") as f:
        f.write(md)
    print("     " + os.path.relpath(REL_MD, ROOT))
    print("\n[CONCLUIDO] MEGA ANALISE rodou.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
