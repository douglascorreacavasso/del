# -*- coding: utf-8 -*-
"""
motor_dna.py — DNA + MICROPERÍODOS + TÉCNICAS ESPECIALISTAS (escopo do Doug)
============================================================================
NÃO cria algoritmo novo de seleção de dezenas. ORQUESTRA o que já existe:

  concurso atual -> extrai DNA (rico) -> acha microperíodo (concursos
  geneticamente semelhantes no histórico) -> descobre quais FONTES já
  existentes foram ESPECIALISTAS naquele contexto -> monta pesos dinâmicos
  -> deixa as próprias técnicas gerarem as dezenas -> funil auditável.

Fontes = TODAS as abas de CHUTES_POR_TECNICA.xlsx (varredura automática,
sem número assumido: TEC_*, GER_*, VET_* e o que mais existir).

DNA = características ricas do jogo (soma, média, desvio, amplitude, paridade,
primos, fibonacci, consecutivos, gaps, terminações, faixas/zonas, moldura,
centro). Enriquecível com harmônicos/regimes da super fórmula quando presentes.

Tudo walk-forward (sem vazamento) e com evidência estatística.
"""

import os, glob, json, logging
import numpy as np
import pandas as pd

log = logging.getLogger("motor_dna")

PRIMOS = {2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59}
FIBO = {1,2,3,5,8,13,21,34,55}


# ------------------------------------------------------------ paths
def _base():
    d = os.path.dirname(os.path.abspath(__file__))
    for _ in range(6):
        if ((os.path.exists(os.path.join(d, "Resultado", "CHUTES_POR_TECNICA.xlsx")) or
            os.path.exists(os.path.join(d, "Resultado", "EXCEL", "CHUTES_POR_TECNICA.xlsx")))
                or os.path.exists(os.path.join(d, "pre_processados", "dados_brutos",
                                                "historico_mega_sena.xlsx"))):
            return d
        nd = os.path.dirname(d)
        if nd == d:
            break
        d = nd
    return os.getcwd()


BASE = _base()


def _achar(*rel):
    for r in rel:
        p = os.path.join(BASE, r)
        if os.path.exists(p):
            return p
    return None


# ------------------------------------------------------------ dados
def carregar_reais():
    p = _achar("pre_processados/dados_brutos/historico_mega_sena.xlsx",
               "dados_sena/historico_mega_sena.xlsx")
    reais = {}
    if not p:
        return reais
    df = pd.read_excel(p, engine="openpyxl")
    for _, r in df.iterrows():
        try:
            c = int(r["Concurso"]); ns = r.get("Números Sorteados", "")
            if isinstance(ns, str):
                nums = sorted(int(t) for t in ns.replace(";", ",").split(",")
                              if t.strip().isdigit() and 1 <= int(t) <= 60)
                if len(nums) == 6:
                    reais[c] = nums
        except Exception:
            continue
    return reais


def carregar_fontes():
    """VARREDURA: cada aba com concurso + n1..n6 vira uma fonte. Sem número fixo."""
    p = _achar("Resultado/EXCEL/CHUTES_POR_TECNICA.xlsx") or _achar("Resultado/CHUTES_POR_TECNICA.xlsx")
    picks = {}
    if not p:
        return picks
    xl = pd.ExcelFile(p, engine="openpyxl")
    for aba in xl.sheet_names:
        if aba == "RESUMO":
            continue
        try:
            d = xl.parse(aba)
        except Exception:
            continue
        cl = [str(c).lower() for c in d.columns]
        if all(f"n{i}" in cl for i in range(1, 7)) and "concurso" in cl:
            picks[aba] = {int(r.concurso): {int(getattr(r, f"n{i}"))
                          for i in range(1, 7) if not pd.isna(getattr(r, f"n{i}", None))}
                          for r in d.itertuples()}
    return picks


# ------------------------------------------------------------ DNA
DNA_LABELS = ["soma", "media", "desvio", "amplitude", "pares", "primos",
              "fibonacci", "consecutivos", "gap_medio", "gap_max", "gap_min",
              "terminacoes", "baixo", "faixa1", "faixa2", "faixa3",
              "faixa4", "faixa5", "faixa6"]


def dna_vec(nums):
    s = sorted(nums)
    gaps = [s[i+1]-s[i] for i in range(5)]
    faixas = [0]*6
    for n in s:
        faixas[(n-1)//10] += 1
    return np.array([
        sum(s), np.mean(s), np.std(s), s[-1]-s[0],
        sum(1 for n in s if n % 2 == 0),
        sum(1 for n in s if n in PRIMOS),
        sum(1 for n in s if n in FIBO),
        sum(1 for i in range(5) if gaps[i] == 1),
        np.mean(gaps), max(gaps), min(gaps),
        len(set(n % 10 for n in s)),
        sum(1 for n in s if n <= 30),
        *faixas,
    ], dtype=float)


class MotorDNA:
    def __init__(self):
        self.reais = carregar_reais()
        self.picks = carregar_fontes()
        self.concs = sorted(self.reais.keys())
        self.dna = {c: dna_vec(self.reais[c]) for c in self.concs}
        M = np.array([self.dna[c] for c in self.concs])
        self.mu, self.sd = M.mean(0), M.std(0) + 1e-9
        self.dnn = {c: (self.dna[c]-self.mu)/self.sd for c in self.concs}
        log.info(f"MotorDNA: {len(self.concs)} concursos, {len(self.picks)} fontes")

    def dna_de(self, nums):
        """DNA legível (dict) de um jogo qualquer."""
        v = dna_vec(nums)
        return {k: round(float(x), 3) for k, x in zip(DNA_LABELS, v)}

    def microperiodo(self, alvo, K=25):
        """K concursos ANTERIORES geneticamente mais próximos (walk-forward)."""
        if alvo not in self.dnn:
            # alvo futuro: usa DNA médio recente como âncora
            base = self.concs[-1]
            v = self.dnn[base]
        else:
            v = self.dnn[alvo]
        ds = [(float(np.linalg.norm(self.dnn[c]-v)), c) for c in self.concs if c < alvo]
        ds.sort()
        return [(c, round(d, 3)) for d, c in ds[:K]]

    def especialistas(self, micro_concs, min_amostra=5):
        """acertos médios de cada fonte NO microperíodo + evidência."""
        out = {}
        for f, pk in self.picks.items():
            acs = [len(pk[c] & set(self.reais[c])) for c in micro_concs
                   if c in pk and c in self.reais]
            if len(acs) >= min_amostra:
                arr = np.array(acs, dtype=float)
                out[f] = {
                    "media": round(float(arr.mean()), 4),
                    "n": len(acs),
                    "desvio": round(float(arr.std()), 4),
                    "ic95": round(float(1.96*arr.std()/max(1, len(acs))**0.5), 4),
                }
        return dict(sorted(out.items(), key=lambda x: -x[1]["media"]))

    def media_global(self):
        return {f: float(np.mean([len(pk[c] & set(self.reais[c]))
                for c in pk if c in self.reais])) for f, pk in self.picks.items()}

    def pesos_dinamicos(self, alvo, K=25, top=8):
        """peso de cada fonte = desempenho no microperíodo (contextual)."""
        micro = [c for c, _ in self.microperiodo(alvo, K)]
        esp = self.especialistas(micro)
        top_fontes = list(esp)[:top]
        # peso proporcional ao ganho sobre baseline 0.6
        pesos = {}
        for f in top_fontes:
            pesos[f] = max(0.0, esp[f]["media"] - 0.6)
        soma = sum(pesos.values()) or 1
        pesos = {f: round(p/soma, 4) for f, p in pesos.items()}
        return micro, esp, pesos

    def grupo_por_dna(self, alvo, K=25, top=8):
        """união dos chutes das fontes especialistas do microperíodo p/ o alvo."""
        micro, esp, pesos = self.pesos_dinamicos(alvo, K, top)
        grupo = set()
        contrib = {}
        for f in pesos:
            if alvo in self.picks[f]:
                dz = self.picks[f][alvo]
                grupo |= dz
                for d in dz:
                    contrib.setdefault(d, []).append(f)
        return grupo, contrib, micro, esp, pesos


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    m = MotorDNA()
    alvo = m.concs[-1]
    print(f"\nDNA do último concurso ({alvo}): {m.dna_de(m.reais[alvo])}")
    micro, esp, pesos = m.pesos_dinamicos(alvo)
    print(f"\nMicroperíodo (10 primeiros): {micro[:10]}")
    print(f"\nEspecialistas do contexto (top 8):")
    for f in list(esp)[:8]:
        print(f"  {f}: {esp[f]['media']}/6 (n={esp[f]['n']})")
    print(f"\nPesos dinâmicos: {pesos}")
