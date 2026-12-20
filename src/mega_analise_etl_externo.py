# -*- coding: utf-8 -*-
"""
mega_analise_etl_externo.py
============================
ETL da camada EXTERNA (Dinamica de Massas) do botao MEGA ANALISE.

O que faz:
  Le o CSV oficial da Caixa (arrecadacao, premio acumulado, estimativa,
  ganhadores, rateio, cidade/UF do ganhador) que voce baixou e colocou em
  pre_processados/dados_externos/, NORMALIZA tudo e gera uma tabela limpa
  chaveada por concurso, pronta pra ser cruzada (LEFT JOIN por concurso)
  com o seu historico/pkl que ja tem as dezenas.

  NAO baixa nada da internet (a fonte que a outra IA mandou tinha URL
  quebrada). Trabalha 100% offline com o arquivo que voce ja tem.

Entrada (procura nesta ordem, a primeira que existir):
  pre_processados/dados_externos/mega_sena_caixa_oficial.csv   <- recomendado
  pre_processados/dados_externos/mega_sena-1.csv
  pre_processados/dados_brutos/mega_sena_caixa_oficial.csv

Saida:
  pre_processados/dados_externos/megasena_externo_unificado.csv
  pre_processados/dados_externos/megasena_externo_unificado.pkl
  pre_processados/dados_externos/_etl_externo_resumo.txt

Honestidade (medido no arquivo que voce mandou, 2615 concursos):
  - Arrecadacao .... ~59% preenchida (so a partir do concurso ~106)
  - Valor acumulado ~78%
  - UF do ganhador . ~22%  (so existe quando ALGUEM ganhou a sena)
  - Cidade ......... ~14%
  Por isso a camada financeira (arrecadacao) e FORTE e a geografica e
  EXPLORATORIA. O ETL marca a cobertura real de cada coluna no resumo.

Uso:
  python src/mega_analise_etl_externo.py
"""

import os
import sys
import unicodedata
import datetime
import pandas as pd
import numpy as np


# ------------------------------------------------------------------ paths
def _root():
    """Raiz do projeto (Machine_Learning_2), subindo de src/ se preciso."""
    here = os.path.dirname(os.path.abspath(__file__))
    # se rodando de dentro de src/, sobe um nivel
    if os.path.basename(here).lower() == "src":
        return os.path.dirname(here)
    # se a raiz tem a pasta src, e aqui mesmo
    if os.path.isdir(os.path.join(here, "src")):
        return here
    return os.path.dirname(here)


ROOT = _root()
DIR_EXT = os.path.join(ROOT, "pre_processados", "dados_externos")
os.makedirs(DIR_EXT, exist_ok=True)

CANDIDATOS_ENTRADA = [
    os.path.join(DIR_EXT, "mega_sena_caixa_oficial.csv"),
    os.path.join(DIR_EXT, "mega_sena-1.csv"),
    os.path.join(ROOT, "pre_processados", "dados_brutos", "mega_sena_caixa_oficial.csv"),
]

OUT_CSV = os.path.join(DIR_EXT, "megasena_externo_unificado.csv")
OUT_PKL = os.path.join(DIR_EXT, "megasena_externo_unificado.pkl")
OUT_RESUMO = os.path.join(DIR_EXT, "_etl_externo_resumo.txt")


# ------------------------------------------------------------------ helpers
def _norm(s):
    """normaliza nome de coluna: minuscula, sem acento, sem espaco extra."""
    s = str(s).strip().lower()
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    for ch in ["  ", "  "]:
        s = s.replace(ch, " ")
    return s


# mapa de aliases -> nome canonico de saida
ALIASES = {
    "concurso": ["concurso", "concurso_id", "id", "n_concurso"],
    "data": ["data sorteio", "data", "data_sorteio", "data do sorteio"],
    "arrecadacao_reais": ["arrecadacao total", "arrecadacao_total", "arrecadacao", "arrecadacao_reais"],
    "valor_acumulado": ["valor_acumulado", "valor acumulado", "premio_acumulado"],
    "estimativa_premio": ["estimativa de premio", "estimativa_premio", "estimativa premio", "estimativa de prêmio"],
    "ganhadores_sena": ["ganhadores sena", "ganhadores_sena", "ganhadores"],
    "rateio_sena": ["rateio sena", "rateio_sena", "rateio"],
    "cidade": ["cidade"],
    "uf": ["uf", "estado"],
    "acumulou_virada": ["acumulado mega da virada", "acumulado_mega_da_virada", "acumulado mega virada"],
    "acumulou": ["acumulado", "acumulou"],
}


def _achar_col(df_cols_norm, nomes):
    for n in nomes:
        if n in df_cols_norm:
            return df_cols_norm[n]
    return None


def _num(serie):
    """to numeric tolerante (troca virgula decimal, remove R$/pontos de milhar)."""
    if serie is None:
        return None
    s = serie.astype(str).str.strip()
    s = s.str.replace("R$", "", regex=False).str.replace(" ", "", regex=False)
    # se tem virgula e ponto, assume ponto=milhar e virgula=decimal
    tem_virg = s.str.contains(",", regex=False)
    s2 = s.copy()
    s2[tem_virg] = s[tem_virg].str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
    return pd.to_numeric(s2, errors="coerce")


def _uf_norm(serie):
    if serie is None:
        return None
    s = serie.astype(str).str.strip().str.upper()
    s = s.replace({"NAN": np.nan, "": np.nan, "--": np.nan, "NONE": np.nan})
    return s


def _cidade_norm(serie):
    if serie is None:
        return None
    s = serie.astype(str).str.strip()
    s = s.replace({"nan": np.nan, "": np.nan, "--": np.nan,
                   "CANAL ELETRONICO": "CANAL ELETRONICO"})
    return s


def _cobertura(serie):
    """% de linhas com valor util (nao-nulo e nao-zero p/ numericos)."""
    if serie is None:
        return 0.0, 0
    if pd.api.types.is_numeric_dtype(serie):
        ok = serie.notna() & (serie != 0)
    else:
        ok = serie.notna() & (serie.astype(str).str.strip() != "")
    return 100.0 * ok.mean(), int(ok.sum())


# ------------------------------------------------------------------ main
def main():
    print("=" * 64)
    print("  ETL EXTERNO — Dinamica de Massas (MEGA ANALISE)")
    print("=" * 64)

    entrada = next((c for c in CANDIDATOS_ENTRADA if os.path.isfile(c)), None)
    if entrada is None:
        print("[ERRO] Nenhum CSV oficial encontrado. Coloque o arquivo em:")
        for c in CANDIDATOS_ENTRADA:
            print("        " + c)
        print("\n  (e o 'mega_sena-1.csv' que voce baixou — renomeie ou deixe como esta)")
        return 1

    print(f"[..] Lendo: {os.path.relpath(entrada, ROOT)}")
    df = pd.read_csv(entrada)
    cols_norm = {_norm(c): c for c in df.columns}

    saida = pd.DataFrame()
    achadas, faltando = [], []
    for canonico, nomes in ALIASES.items():
        col = _achar_col(cols_norm, nomes)
        if col is None:
            faltando.append(canonico)
            continue
        achadas.append(canonico)
        if canonico in ("arrecadacao_reais", "valor_acumulado", "estimativa_premio",
                        "rateio_sena", "ganhadores_sena"):
            saida[canonico] = _num(df[col])
        elif canonico == "uf":
            saida[canonico] = _uf_norm(df[col])
        elif canonico == "cidade":
            saida[canonico] = _cidade_norm(df[col])
        elif canonico == "data":
            saida[canonico] = pd.to_datetime(df[col], errors="coerce", dayfirst=True)
        elif canonico in ("acumulou", "acumulou_virada"):
            saida[canonico] = (df[col].astype(str).str.strip().str.upper()
                               .isin(["SIM", "S", "TRUE", "1", "YES"]))
        else:  # concurso
            saida[canonico] = pd.to_numeric(df[col], errors="coerce").astype("Int64")

    if "concurso" not in saida.columns:
        print("[ERRO] Coluna 'concurso' nao encontrada no CSV. Abortando.")
        return 1

    # dezenas (n1..n6) — procura Dezena_1..6 / Bola1..6 / 1a Dezena... etc
    dez_cols = []
    for i in range(1, 7):
        cand = [f"dezena_{i}", f"dezena {i}", f"bola{i}", f"bola {i}", f"bola_{i}",
                f"{i}a dezena", f"{i}ª dezena", f"d{i}", f"n{i}", f"num{i}"]
        col = _achar_col(cols_norm, cand)
        if col is not None:
            dez_cols.append((f"n{i}", col))
    if len(dez_cols) == 6:
        for novo, orig in dez_cols:
            saida[novo] = pd.to_numeric(df[orig], errors="coerce").astype("Int64")
        achadas.append("dezenas(n1..n6)")
    else:
        faltando.append("dezenas(n1..n6)")
        print("[AVISO] dezenas nao encontradas no CSV externo — engine usara seu historico.")

    # [MERGE COM HISTORICO COMPLETO] o CSV oficial costuma ir ate ~2615;
    # nosso historico_mega_sena.xlsx vai mais longe (ex.: 2929). Completa as
    # dezenas que faltam (concursos recentes) a partir do historico interno.
    hist_interno = os.path.join(ROOT, "pre_processados", "dados_brutos", "historico_mega_sena.xlsx")
    if os.path.isfile(hist_interno):
        try:
            dfh = pd.read_excel(hist_interno, engine="openpyxl")
            extra_linhas = []
            existentes = set(saida["concurso"].dropna().astype(int)) if "concurso" in saida.columns else set()
            for _, r in dfh.iterrows():
                try:
                    conc = int(r["Concurso"])
                except Exception:
                    continue
                if conc in existentes:
                    continue  # ja temos do CSV oficial
                ns = r.get("Números Sorteados", "")
                nums = []
                if isinstance(ns, str):
                    nums = sorted({int(t.strip()) for t in ns.replace(";", ",").split(",")
                                   if t.strip().isdigit() and 1 <= int(t.strip()) <= 60})
                if len(nums) != 6:
                    continue
                linha = {"concurso": conc}
                for i, n in enumerate(nums, 1):
                    linha[f"n{i}"] = n
                extra_linhas.append(linha)
            if extra_linhas:
                df_extra = pd.DataFrame(extra_linhas)
                saida = pd.concat([saida, df_extra], ignore_index=True)
                print(f"[OK] completados {len(extra_linhas)} concursos recentes do historico interno (dezenas)")
                achadas.append(f"historico_interno(+{len(extra_linhas)})")
        except Exception as e:
            print(f"[AVISO] falha completando do historico interno: {e}")

    # marca canal eletronico (apostas digitais) a partir da cidade
    if "cidade" in saida.columns:
        saida["canal_eletronico"] = (saida["cidade"].astype(str).str.upper()
                                     == "CANAL ELETRONICO")

    saida = (saida.dropna(subset=["concurso"])
                  .drop_duplicates(subset=["concurso"])
                  .sort_values("concurso")
                  .reset_index(drop=True))

    # salva
    saida.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
    try:
        saida.to_pickle(OUT_PKL)
    except Exception as e:
        print(f"[AVISO] nao consegui salvar .pkl ({e}); o .csv ja basta.")

    # resumo de cobertura (a verdade sobre os dados)
    linhas = []
    linhas.append(f"ETL externo — {datetime.datetime.now():%Y-%m-%d %H:%M}")
    linhas.append(f"Fonte: {os.path.relpath(entrada, ROOT)}")
    linhas.append(f"Concursos: {int(saida['concurso'].min())} -> {int(saida['concurso'].max())}  (n={len(saida)})")
    linhas.append("")
    linhas.append("COBERTURA REAL (o que da pra confiar):")
    for c in ["arrecadacao_reais", "valor_acumulado", "estimativa_premio",
              "ganhadores_sena", "rateio_sena", "uf", "cidade"]:
        if c in saida.columns:
            pct, n = _cobertura(saida[c])
            tag = "FORTE" if pct >= 55 else ("MEDIA" if pct >= 30 else "FRACA/EXPLORATORIA")
            linhas.append(f"  {c:20s}: {pct:5.1f}%  ({n})  -> {tag}")
    if "arrecadacao_reais" in saida.columns and (saida["arrecadacao_reais"] > 0).any():
        c0 = int(saida.loc[saida["arrecadacao_reais"] > 0, "concurso"].min())
        linhas.append(f"\n  arrecadacao so existe a partir do concurso {c0} (antes disso, NaN).")
    if "uf" in saida.columns:
        top = saida["uf"].dropna().value_counts().head(6)
        linhas.append("\n  Top UF ganhadoras: " + ", ".join(f"{k}={v}" for k, v in top.items()))
    if "faltando" not in dir():
        pass
    if faltando:
        linhas.append("\n  Colunas pedidas que NAO vieram no CSV: " + ", ".join(faltando))

    txt = "\n".join(linhas)
    with open(OUT_RESUMO, "w", encoding="utf-8") as f:
        f.write(txt)

    print("\n" + txt)
    print("\n[OK] Tabela externa salva:")
    print("     " + os.path.relpath(OUT_CSV, ROOT))
    print("     " + os.path.relpath(OUT_PKL, ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
