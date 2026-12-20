# -*- coding: utf-8 -*-
"""
laboratorio_fusao.py — LABORATÓRIO DE FUSÃO DE TÉCNICAS (ideia do Doug + GPT)
=============================================================================
O problema não era o algoritmo — era não conseguir VER. Este módulo:

  1. Reúne o chute de TODAS as fontes para um concurso (visão global)
  2. Combina técnicas em CAMADAS (2 a 2, 3 a 3, 4 a 4…) medindo:
       união, interseção, nº de dezenas, acertos, cobertura, eficiência
  3. Rankeia as fusões por desempenho — histórico E por contexto/microperíodo
  4. Descobre pares/trios que se complementam (o que votação esconde)

Insight central do Doug: 2 técnicas juntas já dão ~10 dezenas com ~3 acertos
no período certo. Achar essas fusões vale mais que forçar consenso.

Tudo walk-forward, auditável, sem inventar dezenas.
"""
import os, json, logging
from itertools import combinations
import numpy as np
import pandas as pd

log = logging.getLogger("lab_fusao")


class LaboratorioFusao:
    def __init__(self, motor):
        self.m = motor
        self.picks = motor.picks
        self.reais = motor.reais
        self.fontes = sorted(self.picks.keys())

    # ---------- visão global: todas as fontes para um concurso ----------
    def todos_chutes(self, alvo):
        """o chute de CADA fonte para o alvo (ou último disponível)."""
        linhas = []
        ultimo = self.m.concs[-1]
        for f in self.fontes:
            pk = self.picks[f]
            c_uso = alvo if alvo in pk else (ultimo if ultimo in pk else None)
            if c_uso is None:
                continue
            dz = sorted(pk[c_uso])
            linhas.append({"fonte": f, "concurso_usado": c_uso, "dezenas": dz})
        return linhas

    # ---------- fusão de um conjunto de técnicas ----------
    def fundir(self, tecnicas, alvo):
        """une (e interseca) os chutes de várias técnicas para o alvo."""
        ultimo = self.m.concs[-1]
        conjuntos = []
        for f in tecnicas:
            pk = self.picks.get(f, {})
            c_uso = alvo if alvo in pk else (ultimo if ultimo in pk else None)
            if c_uso is not None:
                conjuntos.append(set(pk[c_uso]))
        if not conjuntos:
            return None
        uniao = set().union(*conjuntos)
        inters = set(conjuntos[0])
        for s in conjuntos[1:]:
            inters &= s
        return {"uniao": sorted(uniao), "intersecao": sorted(inters),
                "n_dezenas": len(uniao)}

    # ---------- avaliar uma fusão no histórico (walk-forward) ----------
    def avaliar_fusao(self, tecnicas, concursos):
        """acerto médio da UNIÃO das técnicas nos concursos dados."""
        acs, tams, intac = [], [], []
        for c in concursos:
            if c not in self.reais:
                continue
            conjuntos = [set(self.picks[f][c]) for f in tecnicas if c in self.picks.get(f, {})]
            if len(conjuntos) < len(tecnicas):
                continue
            uniao = set().union(*conjuntos)
            inters = set(conjuntos[0])
            for s in conjuntos[1:]:
                inters &= s
            acs.append(len(uniao & set(self.reais[c])))
            tams.append(len(uniao))
            intac.append(len(inters & set(self.reais[c])))
        if not acs:
            return None
        return {"acerto_uniao": round(float(np.mean(acs)), 3),
                "n_dezenas": round(float(np.mean(tams)), 1),
                "acerto_intersecao": round(float(np.mean(intac)), 3),
                "eficiencia": round(float(np.mean(acs))/max(1, np.mean(tams)), 4),
                "n_amostra": len(acs)}

    # ---------- CAMADA: todas as combinações de tamanho k ----------
    def camada(self, k, concursos, top=30, min_amostra=30, restringir_fontes=None):
        """combina todas as k-tuplas de técnicas e rankeia por acerto da união."""
        fontes = restringir_fontes or self.fontes
        resultados = []
        for combo in combinations(fontes, k):
            r = self.avaliar_fusao(combo, concursos)
            if r and r["n_amostra"] >= min_amostra:
                resultados.append({"tecnicas": list(combo), **r})
        resultados.sort(key=lambda x: -x["acerto_uniao"])
        return resultados[:top]

    # ---------- fusões dentro do MICROPERÍODO (contexto) ----------
    def camada_contextual(self, k, alvo, K=40, top=20, min_amostra=8):
        """combina k técnicas mas avalia só no microperíodo genético do alvo.
        Descobre quais fusões brilham NAQUELE contexto (a ideia-ouro do Doug)."""
        micro = [c for c, _ in self.m.microperiodo(alvo, K)]
        # pré-filtra as melhores fontes isoladas no micro (senão explode)
        indiv = {}
        for f in self.fontes:
            acs = [len(self.picks[f][c] & set(self.reais[c])) for c in micro
                   if c in self.picks.get(f, {}) and c in self.reais]
            if len(acs) >= min_amostra:
                indiv[f] = np.mean(acs)
        melhores = [f for f, _ in sorted(indiv.items(), key=lambda x: -x[1])[:12]]
        resultados = []
        for combo in combinations(melhores, k):
            r = self.avaliar_fusao(combo, micro)
            if r and r["n_amostra"] >= min_amostra:
                resultados.append({"tecnicas": list(combo), **r})
        resultados.sort(key=lambda x: -x["acerto_uniao"])
        return resultados[:top], micro

    # ---------- análise de complementaridade (o que votação esconde) ----------
    def complementaridade(self, fonte_a, fonte_b, concursos):
        """mede se A e B se complementam: acertos exclusivos de cada uma."""
        so_a, so_b, ambas = [], [], []
        for c in concursos:
            if c not in self.reais or c not in self.picks.get(fonte_a, {}) \
               or c not in self.picks.get(fonte_b, {}):
                continue
            aa = self.picks[fonte_a][c] & set(self.reais[c])
            bb = self.picks[fonte_b][c] & set(self.reais[c])
            so_a.append(len(aa - bb))
            so_b.append(len(bb - aa))
            ambas.append(len(aa & bb))
        if not so_a:
            return None
        return {"acertos_so_A": round(float(np.mean(so_a)), 3),
                "acertos_so_B": round(float(np.mean(so_b)), 3),
                "acertos_ambas": round(float(np.mean(ambas)), 3),
                "complementaridade": round(float(np.mean(so_a) + np.mean(so_b)), 3)}
