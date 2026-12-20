# -*- coding: utf-8 -*-
"""
grafo_enriquecido.py — o GRAFO deixa de ser cego (pontos do GPT)
=================================================================
Enriquece a rede de técnicas com o que faltava:

  1. DNA DA TÉCNICA    — "eu funciono quando..." (soma baixa, muitos primos,
     regime X, F_Meta alto). Cada técnica aprende seu contexto ideal.
  2. PAPÉIS            — técnica de dezenas baixas / altas / centro / extremos /
     repetidas. Uma boa equipe é BALANCEADA, não só "as melhores".
  3. DNA DA FUSÃO      — cada fusão vira entidade viva: interseção, exclusivos
     de A, exclusivos de B, redundância, cobertura, melhores/piores épocas.
  4. MEMÓRIA LONGA     — em quais faixas de concurso a fusão brilhou/falhou (ciclos).

Tudo walk-forward, alimenta o grafo e as decisões.
"""
import numpy as np
from collections import defaultdict

PRIMOS = {2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59}


class GrafoEnriquecido:
    def __init__(self, motor):
        self.m = motor
        self.picks = motor.picks
        self.reais = motor.reais

    # ---------- 1. DNA DA TÉCNICA: "eu funciono quando..." ----------
    def dna_da_tecnica(self, fonte, n_min=20):
        """caracteriza os concursos em que a técnica MAIS acerta."""
        pk = self.picks.get(fonte, {})
        bons, ruins = [], []
        for c in pk:
            if c not in self.reais:
                continue
            ac = len(pk[c] & set(self.reais[c]))
            r = sorted(self.reais[c])
            perfil = {"soma": sum(r), "pares": sum(1 for n in r if n % 2 == 0),
                      "primos": sum(1 for n in r if n in PRIMOS),
                      "baixo": sum(1 for n in r if n <= 30),
                      "amplitude": r[-1]-r[0]}
            (bons if ac >= 2 else ruins).append(perfil)
        if len(bons) < n_min:
            return None
        def media(lst, k):
            return round(float(np.mean([x[k] for x in lst])), 1) if lst else 0
        return {
            "n_bons": len(bons), "n_ruins": len(ruins),
            "funciona_quando": {
                "soma~": media(bons, "soma"), "pares~": media(bons, "pares"),
                "primos~": media(bons, "primos"), "baixo~": media(bons, "baixo"),
                "amplitude~": media(bons, "amplitude"),
            },
            "vs_quando_falha": {
                "soma~": media(ruins, "soma"), "pares~": media(ruins, "pares"),
            },
        }

    # ---------- 2. PAPEL da técnica ----------
    def papel_da_tecnica(self, fonte, n_amostra=200):
        """que tipo de dezena a técnica tende a apontar?"""
        pk = self.picks.get(fonte, {})
        cs = sorted(pk.keys())[-n_amostra:]
        todas = [d for c in cs for d in pk[c]]
        if not todas:
            return None
        arr = np.array(todas)
        baixo = np.mean(arr <= 20); medio = np.mean((arr > 20) & (arr <= 40))
        alto = np.mean(arr > 40)
        pares = np.mean(arr % 2 == 0)
        # papel dominante
        papeis = {"dezenas baixas": baixo, "dezenas médias": medio,
                  "dezenas altas": alto}
        papel = max(papeis, key=papeis.get)
        extremos = np.mean((arr <= 5) | (arr >= 56))
        return {"papel": papel, "%baixo": round(float(baixo), 2),
                "%medio": round(float(medio), 2), "%alto": round(float(alto), 2),
                "%pares": round(float(pares), 2), "%extremos": round(float(extremos), 2)}

    # ---------- 3. DNA DA FUSÃO (interseção / exclusivos / redundância) ----------
    def dna_da_fusao(self, a, b, concursos):
        """a fusão como entidade viva: o que cada uma acha, o que compartilham."""
        inters_hits, soA_hits, soB_hits = [], [], []
        redundancia, cobertura = [], []
        por_faixa = defaultdict(list)
        for c in concursos:
            if c not in self.reais:
                continue
            if c not in self.picks.get(a, {}) or c not in self.picks.get(b, {}):
                continue
            sa, sb = self.picks[a][c], self.picks[b][c]
            r = set(self.reais[c])
            inter = sa & sb
            soA = sa - sb
            soB = sb - sa
            uni = sa | sb
            inters_hits.append(len(inter & r))
            soA_hits.append(len(soA & r))
            soB_hits.append(len(soB & r))
            redundancia.append(len(inter) / max(1, len(uni)))  # sobreposição
            cobertura.append(len(uni & r))
            # memória por faixa de 100 concursos
            faixa = (c // 100) * 100
            por_faixa[faixa].append(len(uni & r))
        if not cobertura:
            return None
        # melhores e piores épocas (memória longa)
        epocas = {f: round(float(np.mean(v)), 2) for f, v in por_faixa.items() if len(v) >= 5}
        melhor_epoca = max(epocas, key=epocas.get) if epocas else None
        pior_epoca = min(epocas, key=epocas.get) if epocas else None
        return {
            "acerto_intersecao": round(float(np.mean(inters_hits)), 3),
            "acerto_exclusivo_A": round(float(np.mean(soA_hits)), 3),
            "acerto_exclusivo_B": round(float(np.mean(soB_hits)), 3),
            "cobertura_uniao": round(float(np.mean(cobertura)), 3),
            "redundancia": round(float(np.mean(redundancia)), 3),
            "tipo": ("redundante" if np.mean(redundancia) > 0.4 else "complementar"),
            "melhor_epoca": melhor_epoca, "pior_epoca": pior_epoca,
            "epocas": epocas,
        }

    # ---------- equipe BALANCEADA por papéis ----------
    def equipe_balanceada(self, alvo, K=40, n_min=6):
        """monta equipe cobrindo papéis diferentes (baixo/médio/alto), não só top."""
        micro = [c for c, _ in self.m.microperiodo(alvo, K)]
        # desempenho individual no micro
        ind = {}
        for f in self.picks:
            acs = [len(self.picks[f][c] & set(self.reais[c])) for c in micro
                   if c in self.picks.get(f, {}) and c in self.reais]
            if len(acs) >= n_min:
                ind[f] = np.mean(acs)
        # papel de cada boa técnica
        candidatas = sorted(ind, key=lambda f: -ind[f])[:15]
        por_papel = defaultdict(list)
        for f in candidatas:
            p = self.papel_da_tecnica(f)
            if p:
                por_papel[p["papel"]].append((f, ind[f]))
        # pega a melhor de cada papel (equipe balanceada)
        equipe = []
        for papel, lst in por_papel.items():
            melhor = max(lst, key=lambda x: x[1])
            equipe.append(melhor[0])
        return equipe[:5], dict(por_papel)
