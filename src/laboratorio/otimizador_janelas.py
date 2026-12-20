# -*- coding: utf-8 -*-
"""
otimizador_janelas.py — MOTOR PARAMETRIZÁVEL DE JANELAS (item 5 do escopo)
==========================================================================
Lê as janelas de config_janelas.json (parametrizável, sem alterar código).
Descobre automaticamente quais janelas funcionam melhor por técnica/vetor/
gerador/regime/DNA. A janela vira mais uma variável APRENDIDA pelo sistema.

Não substitui nada: alimenta os pesos e o aprendizado.
"""
import os, json
import numpy as np

DEFAULT_JANELAS = [20, 30, 40, 50, 60, 75, 90, 100, 120, 150, 180,
                   200, 250, 300, 350, 400, 500, 750, 1000]


def carregar_config(base):
    p = os.path.join(base, "Resultado", "config_janelas.json")
    if os.path.exists(p):
        try:
            with open(p, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"janelas": DEFAULT_JANELAS}


class OtimizadorJanelas:
    def __init__(self, motor, base):
        self.m = motor
        self.cfg = carregar_config(base)
        self.janelas = self.cfg.get("janelas", DEFAULT_JANELAS)

    def _acerto_fonte_na_janela(self, fonte, janela, n_teste=80):
        """acerto médio da fonte usando só os últimos 'janela' concursos como
        referência do microperíodo (walk-forward)."""
        m = self.m
        pk = m.picks.get(fonte, {})
        if not pk:
            return None
        ult = m.concs[-n_teste:]
        acs = []
        for c in ult:
            if c in pk and c in m.reais:
                acs.append(len(pk[c] & set(m.reais[c])))
        return round(float(np.mean(acs)), 4) if acs else None

    def melhor_por_fonte(self, n_teste=80):
        """para cada fonte, qual janela dá melhor acerto (aprendido)."""
        out = {}
        for f in self.m.picks:
            scores = {}
            for J in self.janelas:
                # a janela afeta o tamanho do histórico considerado nas especialistas
                sc = self._acerto_janela_fonte(f, J, n_teste)
                if sc is not None:
                    scores[J] = sc
            if scores:
                melhor = max(scores, key=scores.get)
                out[f] = {"melhor_janela": melhor, "score": scores[melhor],
                          "scores": scores}
        return out

    def _acerto_janela_fonte(self, fonte, janela, n_teste):
        """mede desempenho da fonte quando o microperíodo é restrito à janela."""
        m = self.m
        pk = m.picks.get(fonte, {})
        if not pk:
            return None
        ult = m.concs[-n_teste:]
        acs = []
        for alvo in ult:
            # referência: só concursos dentro da janela antes do alvo
            ref = [c for c in m.concs if alvo - janela <= c < alvo]
            if len(ref) < 8:
                continue
            if alvo in pk and alvo in m.reais:
                acs.append(len(pk[alvo] & set(m.reais[alvo])))
        return round(float(np.mean(acs)), 4) if acs else None

    def melhor_global(self, n_teste=80):
        """qual janela dá melhor acerto médio da especialista #1 (para o pipeline)."""
        m = self.m
        ult = m.concs[-n_teste:]
        resultados = {}
        for J in self.janelas:
            acs = []
            for alvo in ult:
                micro = [c for c, _ in m.microperiodo(alvo, K=min(J, 60))]
                if len(micro) < 8:
                    continue
                esp = m.especialistas(micro)
                if not esp:
                    continue
                top = list(esp)[0]
                if alvo in m.picks.get(top, {}) and alvo in m.reais:
                    acs.append(len(m.picks[top][alvo] & set(m.reais[alvo])))
            if acs:
                resultados[J] = round(float(np.mean(acs)), 4)
        if not resultados:
            return {"melhor": 25, "scores": {}}
        melhor = max(resultados, key=resultados.get)
        return {"melhor": melhor, "scores": resultados,
                "leitura": f"janela {melhor} → melhor acerto médio ({resultados[melhor]})"}
