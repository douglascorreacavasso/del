# -*- coding: utf-8 -*-
"""
inventario.py — INVENTÁRIO AUTOMÁTICO DE FONTES (item 8 do escopo)
===================================================================
Lista automaticamente todas as fontes: nome, tipo, arquivo, aba, intervalo
histórico, qtd de concursos, última atualização, situação. Nada manual.
"""
import os, glob
from datetime import datetime
import pandas as pd


def _tipo(nome):
    if nome.startswith("TEC_") or nome.startswith("Geometria") or nome.startswith("Molas"):
        return "técnica"
    if nome.startswith("VET_"):
        return "vetor"
    if nome.startswith("GER_"):
        return "gerador"
    if "DATASET" in nome or "Backtest" in nome or "LAB_" in nome:
        return "dataset/backtest"
    return "outro"


def inventariar(base, motor=None):
    """varre CHUTES_POR_TECNICA/CHUTES_MEGA_SENA e cataloga cada fonte."""
    linhas = []
    arqs = glob.glob(os.path.join(base, "**", "CHUTES_POR_TECNICA.xlsx"), recursive=True)
    arqs += glob.glob(os.path.join(base, "**", "CHUTES_MEGA_SENA.xlsx"), recursive=True)
    vistos = set()
    for arq in arqs:
        try:
            xl = pd.ExcelFile(arq, engine="openpyxl")
        except Exception:
            continue
        mtime = datetime.fromtimestamp(os.path.getmtime(arq)).strftime("%Y-%m-%d %H:%M")
        for aba in xl.sheet_names:
            if aba == "RESUMO" or aba in vistos:
                continue
            try:
                d = xl.parse(aba)
            except Exception:
                continue
            cl = [str(c).lower() for c in d.columns]
            if not (all(f"n{i}" in cl for i in range(1, 7)) and "concurso" in cl):
                continue
            concs = pd.to_numeric(d["concurso"], errors="coerce").dropna().astype(int)
            if len(concs) < 20:
                continue
            vistos.add(aba)
            cmin, cmax = int(concs.min()), int(concs.max())
            n = len(concs)
            # situação: atualizada se cobre concursos recentes
            situacao = "ativa" if cmax >= (motor.concs[-1] if motor else cmax) - 2 else "defasada"
            linhas.append({
                "nome": aba, "tipo": _tipo(aba),
                "arquivo": os.path.basename(arq), "aba": aba,
                "intervalo": f"{cmin}–{cmax}", "n_concursos": n,
                "ultima_atualizacao": mtime, "situacao": situacao,
            })
    return sorted(linhas, key=lambda x: (x["tipo"], x["nome"]))
