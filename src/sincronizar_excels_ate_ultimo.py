# -*- coding: utf-8 -*-
"""
sincronizar_excels_ate_ultimo.py
==================================
GARANTE QUE TODO EXCEL BASE CHEGUE ATE O ULTIMO CONCURSO DO HISTORICO.

Problema que corrige: as abas base (saida_tratada: Numeros/MegasenaEpreCal/
dados_AI_pro; mega_historico_completo: todas) so eram completadas pelo
SuperCalculos, que depende do Excel COM (win32com — so Windows com Office).
Quando isso falha ou nao roda, TODAS as saidas ficam defasadas em cascata.

O que faz:
  1) Le o historico oficial (fonte da verdade) ate o ultimo concurso.
  2) Para cada Excel base / aba com coluna de concurso + dezenas, faz APPEND
     das linhas que faltam: dezenas N1..N6 + features derivaveis (data, soma,
     pares, impares, primos, repetidos do anterior). Colunas complexas que
     dependem de outros pipelines ficam vazias (NaN) — os modulos toleram.
  3) Ordena por concurso e regrava preservando as demais abas.

Idempotente (so adiciona o que falta). Roda primeiro na cadeia de patches.

Uso:  python src/sincronizar_excels_ate_ultimo.py
"""

import os as _o
_o.chdir(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))))

import os, sys, datetime
import pandas as pd

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRUTOS = os.path.join(BASE, "pre_processados", "dados_brutos")
FORMULAS = os.path.join(BASE, "pre_processados", "dados_formulas")
HIST = os.path.join(BRUTOS, "historico_mega_sena.xlsx")

PRIMOS = {2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59}


def carregar_base():
    df = pd.read_excel(HIST, engine="openpyxl")
    col_data = next((c for c in df.columns if "data" in str(c).lower()), None)
    base = {}
    for _, r in df.iterrows():
        try:
            c = int(r["Concurso"])
        except Exception:
            continue
        ns = r.get("Números Sorteados", "")
        if not isinstance(ns, str):
            continue
        nums = sorted({int(t) for t in ns.replace(";", ",").split(",")
                       if t.strip().isdigit() and 1 <= int(t) <= 60})
        if len(nums) == 6:
            base[c] = {"nums": nums, "data": r.get(col_data) if col_data else None}
    return base


def features_de(c, nums, anterior):
    pares = sum(1 for n in nums if n % 2 == 0)
    primos = sum(1 for n in nums if n in PRIMOS)
    rep = len(set(nums) & set(anterior or []))
    return {"pares": pares, "impares": 6 - pares, "primos": primos,
            "soma": sum(nums), "repetidos": rep}


def _match(cols, *cands):
    """acha coluna por nome aproximado (case/acentos-insensitive)."""
    low = {str(c).strip().lower(): c for c in cols}
    for cand in cands:
        for k, orig in low.items():
            if cand in k:
                return orig
    return None


def sincronizar_aba(df, base, ultimo_base):
    """Completa uma aba ate ultimo_base. Retorna (df_novo, n_adicionadas) ou (df, 0)."""
    cc = _match(df.columns, "concurso")
    if cc is None or len(df) == 0:
        return df, 0
    conc = pd.to_numeric(df[cc], errors="coerce")
    max_aba = int(conc.max()) if conc.notna().any() else 0
    if max_aba >= ultimo_base:
        return df, 0

    # mapeia colunas de dezenas (N1..N6 / Bola1.. / n1..)
    cols_dez = []
    for i in range(1, 7):
        col = _match(df.columns, f"n{i}", f"bola{i}", f"bola {i}", f"dezena{i}", f"dezena {i}")
        if col is None:
            cols_dez = []
            break
        cols_dez.append(col)
    col_numstr = _match(df.columns, "números sorteados", "numeros sorteados", "jogo_str", "dezenas")
    col_data = _match(df.columns, "data")
    col_soma = _match(df.columns, "soma")
    col_pares = _match(df.columns, "pares")
    col_imp = _match(df.columns, "ímpares", "impares")
    col_pri = _match(df.columns, "primos")
    col_rep = _match(df.columns, "repetidos")

    if not cols_dez and col_numstr is None:
        # aba SEM dezenas: se for de calendario (tem Data + Ano/Mes/Dia...), completa
        if col_data is None or _match(df.columns, "ano") is None:
            return df, 0
        existentes = set(int(x) for x in conc.dropna())
        novas = []
        for c in range(max_aba + 1, ultimo_base + 1):
            if c not in base or c in existentes or base[c]["data"] is None:
                continue
            dt = pd.to_datetime(base[c]["data"], dayfirst=True, errors="coerce")
            if pd.isna(dt):
                continue
            linha = {col: None for col in df.columns}
            linha[cc] = c
            linha[col_data] = base[c]["data"]
            mapa = {"ano": dt.year, "mês": dt.month, "mes": dt.month, "dia": dt.day,
                    "diadasemana": dt.dayofweek, "numerosemanaiso": int(dt.isocalendar().week),
                    "trimestre": (dt.month - 1) // 3 + 1, "semestre": 1 if dt.month <= 6 else 2,
                    "anobissexto": int(dt.is_leap_year), "diadoano": int(dt.dayofyear),
                    "finaldesemana": int(dt.dayofweek >= 5)}
            for col in df.columns:
                k = str(col).strip().lower().replace(" ", "")
                if k in mapa:
                    linha[col] = mapa[k]
            novas.append(linha)
        if not novas:
            return df, 0
        df2 = pd.concat([df, pd.DataFrame(novas)], ignore_index=True)
        df2["_o"] = pd.to_numeric(df2[cc], errors="coerce")
        return df2.sort_values("_o").drop(columns="_o").reset_index(drop=True), len(novas)

    existentes = set(int(x) for x in conc.dropna())
    novas = []
    for c in range(max_aba + 1, ultimo_base + 1):
        if c not in base or c in existentes:
            continue
        nums = base[c]["nums"]
        f = features_de(c, nums, base.get(c - 1, {}).get("nums"))
        linha = {col: None for col in df.columns}
        linha[cc] = c
        if cols_dez:
            for i, col in enumerate(cols_dez):
                linha[col] = nums[i]
        if col_numstr is not None:
            linha[col_numstr] = ", ".join(f"{n:02d}" for n in nums)
        if col_data is not None and base[c]["data"] is not None:
            linha[col_data] = base[c]["data"]
        if col_soma is not None:
            linha[col_soma] = f["soma"]
        if col_pares is not None:
            linha[col_pares] = f["pares"]
        if col_imp is not None:
            linha[col_imp] = f["impares"]
        if col_pri is not None:
            linha[col_pri] = f["primos"]
        if col_rep is not None:
            linha[col_rep] = f["repetidos"]
        novas.append(linha)

    if not novas:
        return df, 0
    df2 = pd.concat([df, pd.DataFrame(novas)], ignore_index=True)
    df2["_o"] = pd.to_numeric(df2[cc], errors="coerce")
    df2 = df2.sort_values("_o").drop(columns="_o").reset_index(drop=True)
    return df2, len(novas)


def sincronizar_arquivo(path, base, ultimo_base):
    if not os.path.isfile(path):
        print(f"  [.] ausente: {os.path.relpath(path, BASE)}")
        return
    try:
        xls = pd.ExcelFile(path, engine="openpyxl")
        abas, mudou, resumo = {}, False, []
        for nome in xls.sheet_names:
            d = xls.parse(nome)
            d2, n = sincronizar_aba(d, base, ultimo_base)
            abas[nome] = d2
            if n > 0:
                mudou = True
                resumo.append(f"{nome}(+{n})")
        if mudou:
            bkp = path + f".bak_sync_{datetime.datetime.now():%Y%m%d_%H%M%S}"
            import shutil
            shutil.copy2(path, bkp)
            with pd.ExcelWriter(path, engine="openpyxl") as w:
                for nome, d in abas.items():
                    d.to_excel(w, sheet_name=nome[:31], index=False)
            print(f"  [OK] {os.path.basename(path)}: {', '.join(resumo)}")
        else:
            print(f"  [JA-OK] {os.path.basename(path)} (ate {ultimo_base})")
    except Exception as e:
        print(f"  [ERRO] {os.path.basename(path)}: {e}")


def main():
    print("=" * 62)
    print("  SINCRONIZADOR — Excels base ate o ultimo concurso")
    print("=" * 62)
    base = carregar_base()
    ultimo = max(base)
    print(f"\nHistorico oficial: ate {ultimo}\n")
    sincronizar_arquivo(os.path.join(BRUTOS, "saida_tratada.xlsx"), base, ultimo)
    sincronizar_arquivo(os.path.join(FORMULAS, "mega_historico_completo.xlsx"), base, ultimo)
    # pickle dos geradores (mesma logica do corretor de ordem, garante frescor)
    pkl = os.path.join(BASE, "pre_processados", "dados_processados", "dados_final.pkl")
    if os.path.isfile(pkl):
        try:
            d = pd.read_pickle(pkl)
            if d.index.name == "Concurso":
                falt = [c for c in base if c > int(d.index.max())]
                if falt:
                    novas = pd.DataFrame([{**{f"N{i+1}": base[c]["nums"][i] for i in range(6)}}
                                          for c in sorted(falt)],
                                         index=pd.Index(sorted(falt), name="Concurso"))
                    d = pd.concat([d, novas]).sort_index()
                    d.to_pickle(pkl)
                    print(f"  [OK] dados_final.pkl: +{len(falt)} (ate {ultimo})")
                else:
                    print(f"  [JA-OK] dados_final.pkl (ate {ultimo})")
        except Exception as e:
            print(f"  [ERRO] dados_final.pkl: {e}")
    print("\n[OK] Bases sincronizadas. Agora os modulos calculam ate o ultimo jogo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
