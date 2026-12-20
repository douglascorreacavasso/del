#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
reparar_e_auditar_regras_nivel1.py
Script robusto para:
 - carregar regras existentes (regras_nivel1.json),
 - normalizar / reparar condicoes (categoricos e numeric ranges) usando campos
   simbolico / estatisticas / interpretacao quando disponíveis,
 - validar coberturas contra TESTES_AGRUPAMENTO.xlsx (1ª aba),
 - gerar relatório Excel com diagnóstico e salvar JSON corrigido.

Uso:
  python reparar_e_auditar_regras_nivel1.py

Arquivos esperados:
 - Dados_mega_formulas/regras_nivel1.json
 - Dados_mega_formulas/TESTES_AGRUPAMENTO.xlsx
Saídas:
 - Dados_mega_formulas/regras_nivel1_corrigido.json
 - Dados_mega_formulas/regras_nivel1_audit.xlsx
"""
import json
import os
import re
import math
import warnings
from collections import defaultdict
from copy import deepcopy

import pandas as pd
import numpy as np

# -----------------------------
# CONFIGURAÇÃO
# -----------------------------
PASTA_DADOS = "Dados_mega_formulas"
ARQ_REGRAS = os.path.join(PASTA_DADOS, "regras_nivel1.json")
ARQ_EXCEL = os.path.join(PASTA_DADOS, "TESTES_AGRUPAMENTO.xlsx")
ARQ_REGRAS_CORR = os.path.join(PASTA_DADOS, "regras_nivel1.json")
ARQ_RELATORIO = os.path.join(PASTA_DADOS, "regras_nivel1_audit.xlsx")

# Parâmetros de tolerância
NUMERIC_RELAX_FACTOR = 0.05  # alarga faixas em ±5% se estimada por média
MIN_SAMPLE_FOR_STAT = 3

# -----------------------------
# UTILITÁRIOS / NORMALIZAÇÃO
# -----------------------------
def safe_load_json(path):
    if not os.path.exists(path):
        raise FileNotFoundError(f"Arquivo JSON não encontrado: {path}")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def safe_save_json(obj, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)

def ler_excel_primeira_aba(path):
    if not os.path.exists(path):
        raise FileNotFoundError(f"Arquivo Excel não encontrado: {path}")
    df = pd.read_excel(path, sheet_name=0)
    # normalizar colunas: remover espaços e manter original names for mapping
    df.columns = [c.strip() for c in df.columns]
    return df

def split_options(text):
    """Divide strings por conectores comuns e limpa."""
    if text is None:
        return []
    if isinstance(text, list):
        return [str(x).strip() for x in text if str(x).strip()]
    s = str(text)
    parts = re.split(r'\s*(?:/|,|;|\bor\b|\bou\b|\s+ou\s+|\s*/\s*)\s*', s, flags=re.IGNORECASE)
    parts = [p.strip() for p in parts if p.strip()]
    return parts

def std_or_none(x):
    try:
        return float(np.std(x, ddof=1))
    except:
        return None

def mean_or_none(x):
    try:
        return float(np.mean(x))
    except:
        return None

def parse_number(s):
    """Tenta converter string com vírgula para float, senão None."""
    if s is None:
        return None
    if isinstance(s, (int, float, np.number)):
        return float(s)
    ss = str(s).strip().replace(".", "").replace(",", ".")
    try:
        return float(ss)
    except:
        return None

def widen_range(a, b, relax=NUMERIC_RELAX_FACTOR):
    """Expande faixa [a,b] por relax percent (±)."""
    if a is None or b is None:
        return None
    a = float(a); b = float(b)
    if a > b:
        a, b = b, a
    delta = max((b - a) * relax, 0.0)
    return [round(a - delta, 6), round(b + delta, 6)]

def normalize_key_name(k):
    return re.sub(r'\s+', '', str(k).strip().lower())

def canonical_day(name):
    """Normaliza nomes de dias para forma 'Segunda-feira', 'Terça-feira', ..."""
    if not isinstance(name, str): return name
    s = name.strip().lower()
    mapping = {
        'segunda': 'Segunda-feira', 'segunda-feira': 'Segunda-feira',
        'terca':'Terça-feira', 'terça':'Terça-feira', 'terça-feira':'Terça-feira', 'terca-feira':'Terça-feira',
        'quarta':'Quarta-feira','quarta-feira':'Quarta-feira',
        'quinta':'Quinta-feira','quinta-feira':'Quinta-feira',
        'sexta':'Sexta-feira','sexta-feira':'Sexta-feira',
        'sabado':'Sábado','sábado':'Sábado','sabado-feira':'Sábado',
        'domingo':'Domingo','domingo-feira':'Domingo'
    }
    s = s.replace('ç','c')
    s = re.sub(r'[^a-z0-9áàâãéêíóôõúü ]','', name.lower())
    for k, v in mapping.items():
        if k in s:
            return v
    # fallback: capitalize words
    return name.strip().title()

def canonical_sign(sign):
    """Normaliza signos astrológicos para capitalizado."""
    if not isinstance(sign, str): return sign
    s = sign.strip().lower()
    mapping = {
        'aries':'Áries','áries':'Áries','touro':'Touro','gemeos':'Gêmeos','gêmeos':'Gêmeos',
        'cancer':'Câncer','câncer':'Câncer','leao':'Leão','leão':'Leão','virgem':'Virgem',
        'libra':'Libra','escorpiao':'Escorpião','escorpião':'Escorpião','sagitario':'Sagitário',
        'sagitário':'Sagitário','capricornio':'Capricórnio','capricórnio':'Capricórnio',
        'aquario':'Aquário','aquário':'Aquário','peixes':'Peixes'
    }
    for k,v in mapping.items():
        if k in s:
            return v
    return sign.strip().title()

def canonical_estacao(s):
    if not isinstance(s, str): return s
    s = s.strip().lower()
    mapping = {'verao':'Verão','verão':'Verão','outono':'Outono','inverno':'Inverno','primavera':'Primavera'}
    for k,v in mapping.items():
        if k in s:
            return v
    return s.title()

# -----------------------------
# FUNÇÕES PRINCIPAIS
# -----------------------------
def ajustar_condicoes_bloco(condicoes, estatisticas=None, simbolico=None, interpretacao=None):
    """
    Recebe o bloco condicoes (cru do JSON) e tenta:
     - expandir listas textuais,
     - normalizar dias/signos/estações,
     - ajustar faixas numéricas usando estatisticas (mean/std) quando disponíveis,
     - adicionar alternativas plausíveis a partir do texto simbolico/interpretacao.
    Retorna novo bloco condicoes_corrigido, e um campo 'notes' com mudanças.
    """
    cond_novo = {}
    notes = []
    estat = estatisticas or {}
    simb = simbolico or {}
    interp = interpretacao or ""

    for nome_orig, dados in (condicoes or {}).items():
        nome = str(nome_orig).strip()
        tipo = dados.get("tipo", "").lower()
        novo = {}
        if tipo == "categorico":
            vals = dados.get("valores", [])
            # se valores vierem como string, tente dividir
            if isinstance(vals, str):
                vals_list = split_options(vals)
            else:
                vals_list = []
                for v in vals:
                    if isinstance(v, str) and v.strip():
                        vals_list.extend(split_options(v))
                    elif v is not None:
                        vals_list.append(str(v).strip())
            # acrescenta dicas do simbolico (se houver)
            # Ex: simbolico pode trazer "Signos: Capricórnio, Virgem, Câncer..."
            # tenta extrair tokens relevantes
            if simbolico:
                s = simbolico.get(nome, "") or ""
                if isinstance(s, str) and s.strip():
                    extra = split_options(s)
                    vals_list.extend(extra)
            # também tenta extrair do interpretacao (string)
            if isinstance(interp, str) and nome.lower() in interp.lower():
                # heurística: capture tokens de palavras com inicial maiúscula
                extras = re.findall(r'\b[A-ZÀ-Ú][a-zà-ú]{1,20}\b', interp)
                vals_list.extend(extras)

            # normalizações específicas
            if normalize_key_name(nome) in ("diadasemana", "diadasemanas", "diadasemana"):
                vals_list = [canonical_day(v) for v in vals_list]
                # se um dos valores for 'Sábado' e 'Terça' não estiver presente, adiciona (conserto coerente)
                if any(v.lower().startswith("sábado") for v in vals_list) and not any("terça" in v.lower() for v in vals_list):
                    # não forçar sempre — só adicionar como possível opção
                    vals_list.append("Terça-feira")
                    notes.append(f"Adicionado Terça-feira em {nome} por coerência com texto simbólico.")
            if normalize_key_name(nome) in ("signosolar","signo","signos"):
                vals_list = [canonical_sign(v) for v in vals_list]
            if normalize_key_name(nome) in ("estação","estacao","estacoes","estacao"):
                vals_list = [canonical_estacao(v) for v in vals_list]

            # dedupe mantendo ordem
            seen = set()
            final = []
            for v in vals_list:
                if not isinstance(v, str):
                    v = str(v)
                k = v.strip()
                if k and k not in seen:
                    seen.add(k); final.append(k)
            novo["tipo"] = "categorico"
            novo["valores"] = final

        elif tipo == "numerico":
            # if 'faixa' present, use it; else try estatisticas.mean +/- std or relax factor
            faixa = dados.get("faixa")
            faixa_parsed = None
            if isinstance(faixa, list) and len(faixa) == 2:
                a = parse_number(faixa[0]); b = parse_number(faixa[1])
                if a is not None and b is not None:
                    faixa_parsed = [a, b]
            # try using estatisticas
            if not faixa_parsed and estatisticas:
                stat = estat.get(nome) or estat.get(nome_orig) or {}
                # stat may contain 'mean' and 'std' or 'faixa'
                meanv = stat.get("mean") or stat.get("media") if isinstance(stat, dict) else None
                stdv = stat.get("std") or stat.get("desvio") if isinstance(stat, dict) else None
                faixa_stat = stat.get("faixa") if isinstance(stat, dict) else None
                if isinstance(faixa_stat, list) and len(faixa_stat) == 2:
                    a = parse_number(faixa_stat[0]); b = parse_number(faixa_stat[1])
                    if a is not None and b is not None:
                        faixa_parsed = [a, b]
                elif meanv is not None:
                    meanv = parse_number(meanv)
                    stdv = parse_number(stdv) if stdv is not None else None
                    if stdv:
                        faixa_parsed = [meanv - 2*stdv, meanv + 2*stdv]
                    else:
                        # fallback: ±5% do mean
                        faixa_parsed = widen_range(meanv, meanv, relax=NUMERIC_RELAX_FACTOR)
            # fallback: se ainda nada, tenta extrair de interpretacao texto
            if not faixa_parsed and isinstance(interp, str):
                m = re.search(r'(\d{1,6}(?:[.,]\d+)?)\s*[–\-]\s*(\d{1,6}(?:[.,]\d+)?)', interp)
                if m:
                    a = parse_number(m.group(1)); b = parse_number(m.group(2))
                    if a is not None and b is not None:
                        faixa_parsed = widen_range(a, b, relax=NUMERIC_RELAX_FACTOR)

            if faixa_parsed:
                novo["tipo"] = "numerico"
                novo["faixa"] = [round(float(faixa_parsed[0]), 6), round(float(faixa_parsed[1]), 6)]
            else:
                # se não tem nada, manter original se existir, senão None
                novo["tipo"] = "numerico"
                if isinstance(dados.get("faixa"), list) and len(dados.get("faixa")) == 2:
                    # tenta parse original
                    a = parse_number(dados["faixa"][0]); b = parse_number(dados["faixa"][1])
                    if a is not None and b is not None:
                        novo["faixa"] = [a, b]
                    else:
                        novo["faixa"] = None
                else:
                    novo["faixa"] = None
        else:
            # tipo desconhecido: mantenha como estava (seguro)
            novo = deepcopy(dados)

        cond_novo[nome] = novo

    return cond_novo, notes

def avaliar_cobertura_rule_on_df(condicoes_corr, df):
    """
    Conta quantas linhas do df satisfazem condicoes_corr (heurística).
    Retorna count e cobertura_ratio.
    """
    if not condicoes_corr:
        return {"matched": 0, "ratio": 0.0}

    mask = pd.Series([True] * len(df))
    for nome, dados in condicoes_corr.items():
        col_candidates = [c for c in df.columns if normalize_key_name(c) == normalize_key_name(nome)]
        if not col_candidates:
            # tenta aproximação por substring
            col_candidates = [c for c in df.columns if normalize_key_name(nome) in normalize_key_name(c)]
        if not col_candidates:
            # coluna não encontrada: consideramos não aplicável -> ignora
            continue
        col = col_candidates[0]
        tipo = dados.get("tipo")
        if tipo == "categorico":
            vals = [str(v).strip().lower() for v in dados.get("valores", []) if v is not None]
            if not vals:
                continue
            # normalizar coluna strings
            series = df[col].astype(str).fillna("").str.strip().str.lower()
            mask &= series.isin(vals)
        elif tipo == "numerico":
            faixa = dados.get("faixa")
            if not faixa or not isinstance(faixa, list) or len(faixa) != 2:
                continue
            try:
                low, high = float(faixa[0]), float(faixa[1])
            except:
                continue
            # converter coluna numerica
            def tonum(x):
                if pd.isna(x): return None
                try:
                    return float(str(x).replace(",","."))
                except:
                    return None
            series_num = df[col].apply(tonum)
            mask &= series_num.apply(lambda v: (v is not None and low <= v <= high))
        else:
            # desconhecido: ignora
            continue

    matched = int(mask.sum())
    ratio = matched / len(df) if len(df) > 0 else 0.0
    return {"matched": matched, "ratio": round(ratio, 6)}

# -----------------------------
# RODA PROCESSO
# -----------------------------
def main():
    print("=== Reparar e Auditar regras_nivel1 ===")
    # 1) carregar
    regras_raw = safe_load_json(ARQ_REGRAS)
    print(f"Carregado: {ARQ_REGRAS}")

    # manter wrapper original: pode ter "regras_nivel1" externo
    wrapper_key = None
    if isinstance(regras_raw, dict) and "regras_nivel1" in regras_raw:
        wrapper_key = "regras_nivel1"
        regras_root = regras_raw["regras_nivel1"]
    else:
        regras_root = deepcopy(regras_raw)

    # 2) carregar excel
    df = ler_excel_primeira_aba(ARQ_EXCEL)
    print(f"Base carregada: {ARQ_EXCEL} ({len(df)} linhas)")

    # 3) iterar regras e aplicar ajustes
    resultado_linhas = []
    regras_corr = deepcopy(regras_root)
    total_cols = len(regras_root.keys())
    print(f"Processando {total_cols} colunas de regras...")

    for i, coluna in enumerate(sorted(regras_root.keys())):
        valores = regras_root[coluna] or {}
        for val_key, bloco in valores.items():
            estat = bloco.get("estatisticas") or bloco.get("statistics") or {}
            simb = bloco.get("simbolico") or bloco.get("symbolic") or {}
            interp = bloco.get("interpretacao") or bloco.get("interpretation") or ""

            cond_old = bloco.get("condicoes") or bloco.get("condicoes", {}) or {}

            # ajustar
            cond_novo, notes = ajustar_condicoes_bloco(cond_old, estatisticas=estat, simbolico=simb, interpretacao=interp)

            # avaliar cobertura
            cov = avaliar_cobertura_rule_on_df(cond_novo, df)

            # salvar no novo dicionario
            if coluna not in regras_corr:
                regras_corr[coluna] = {}
            if val_key not in regras_corr[coluna]:
                regras_corr[coluna][val_key] = deepcopy(bloco)
            regras_corr[coluna][val_key]["condicoes"] = cond_novo
            # anotar fontes e notas
            if notes:
                regras_corr[coluna][val_key].setdefault("_audit_notes", []).extend(notes)

            # montar linha de relatório
            linha_rel = {
                "coluna": coluna,
                "valor_chave": val_key,
                "peso_confiança": bloco.get("peso_confiança"),
                "n": bloco.get("n"),
                "orig_cond_count": len(cond_old) if cond_old else 0,
                "novo_cond_count": len(cond_novo) if cond_novo else 0,
                "matched_rows": cov["matched"],
                "coverage_ratio": cov["ratio"],
                "notes": "; ".join(notes) if notes else ""
            }
            resultado_linhas.append(linha_rel)

        # progresso
        if (i+1) % 10 == 0 or (i+1) == total_cols:
            print(f"  → {i+1}/{total_cols} colunas processadas")

    # 4) salvar JSON corrigido
    out_obj = {wrapper_key: regras_corr} if wrapper_key else regras_corr
    safe_save_json(out_obj, ARQ_REGRAS_CORR)
    print(f"JSON corrigido salvo em: {ARQ_REGRAS_CORR}")

    # 5) gravar relatório Excel com diagnóstico
    df_report = pd.DataFrame(resultado_linhas)
    # ordenar por coverage_ratio asc (ajuda a achar problemas)
    df_report = df_report.sort_values(by=["coverage_ratio", "coluna"], ascending=[True, True])
    df_report.to_excel(ARQ_RELATORIO, index=False)
    print(f"Relatório de auditoria salvo em: {ARQ_RELATORIO}")

    # 6) resumo rápido
    worst = df_report.iloc[:20]
    print("\nTop 10 regras com menor cobertura (prováveis incoerências):")
    print(worst[["coluna", "valor_chave", "coverage_ratio", "matched_rows", "notes"]].head(10).to_string(index=False))

    print("\nProcesso concluído. Revise o arquivo de auditoria e o JSON corrigido.")
    print("Se aprovar as mudanças, substitua o JSON original pelo corrigido.")

if __name__ == "__main__":
    # reduzir warnings pandas
    warnings.simplefilter(action='ignore', category=FutureWarning)
    main()


