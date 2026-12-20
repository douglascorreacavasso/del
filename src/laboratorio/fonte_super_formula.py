# -*- coding: utf-8 -*-
"""
fonte_super_formula.py — a Super Fórmula como FONTE HONESTA (53ª fonte)
=======================================================================
O que aprendemos na auditoria: as colunas P/Pred/H do Excel estão contaminadas
(fitting retroativo, 6/6 falso). Mas a LÓGICA predict_from_params é honesta —
usa só o concurso anterior + pesos treinados. Reimplementada aqui, gera um
palpite walk-forward de verdade.

Classificação (GPT): CLASSE B — fraca isolada (~0.58/6), avaliar em fusão.
NÃO é descartada: entra como fonte para o Laboratório de Fusão testar se
contribui em COMBINAÇÃO (pode cobrir dezenas que ninguém mais cobre).
"""
import os
import numpy as np
import pandas as pd


def gerar_palpites_super_formula(base, reais):
    """gera o palpite honesto da super fórmula para cada concurso (walk-forward).
    Usa só o concurso anterior + pesos W_base/R_H treinados. Sem look-ahead."""
    # pesos treinados (a assinatura da super fórmula) — do MOPS_Results
    caminho = None
    for rel in ["Dados_mega_formulas/mega_formulas.xlsx",
                "pre_processados/dados_formulas/mega_formulas.xlsx"]:
        p = os.path.join(base, rel)
        if os.path.exists(p):
            caminho = p; break
    if not caminho:
        return {}
    try:
        mops = pd.read_excel(caminho, sheet_name="MOPS_Results", engine="openpyxl")
        W_base = mops[[f"w_base_{i}" for i in range(6)]].tail(1).values[0].astype(float)
        R_H = mops[[f"r_h_{i}" for i in range(6)]].tail(1).values[0].astype(float)
    except Exception:
        # fallback: pesos neutros
        W_base = np.zeros(6); R_H = np.zeros(6)

    def predict(prev_nums, media_prev):
        W = W_base.copy()
        W += (media_prev % 5) * 0.1
        soma = np.sum(prev_nums)
        palpite = (soma + W - R_H) % 60 + 1
        return sorted(set(int(x) for x in np.clip(np.round(palpite).astype(int), 1, 60)))

    ordem = sorted(reais.keys())
    palpites = {}
    for i in range(1, len(ordem)):
        c, cprev = ordem[i], ordem[i-1]
        prev = np.array(sorted(reais[cprev]))
        p = predict(prev, np.mean(prev))
        # completa até 6 se colidiu (determinístico: adiciona vizinhos)
        while len(p) < 6:
            for d in range(1, 61):
                if d not in p:
                    p.append(d); break
        palpites[c] = set(sorted(p)[:6])
    return palpites
