# -*- coding: utf-8 -*-
"""
mega_descobridor_consensos.py — REDE DE TÉCNICAS GUIADA POR DNA (GPT + Doug)
============================================================================
O salto que faltava: de "melhor par" para uma REDE INTEIRA de técnicas que
o DNA aprende a montar por contexto. Não escolhe a melhor técnica — escolhe
a melhor EQUIPE para aquele tipo de concurso.

Componentes (os 5 pontos do GPT):
  1. GrafoTecnicas   — rede onde cada aresta guarda união/cobertura/acertos/
     complementaridade/contexto; detecta COMUNIDADES de técnicas
  2. HistoricoFusoes — banco por-concurso de cada fusão (p/ cruzar com DNA/F_Meta)
  3. EquipeporDNA    — o DNA prevê QUAIS técnicas trabalham juntas no contexto
  4. Aprendizado     — ajusta pesos das fusões conforme acertam/erram (evolui)

DNA não prevê dezenas — prevê a EQUIPE. As dezenas saem da união da equipe.
Tudo walk-forward, auditável.
"""
import os, json, logging
from itertools import combinations
from collections import defaultdict
import numpy as np

log = logging.getLogger("descobridor")


class GrafoTecnicas:
    """rede de técnicas: nós = técnicas, arestas = sinergia medida."""

    def __init__(self, motor):
        self.m = motor
        self.picks = motor.picks
        self.reais = motor.reais
        self.fontes = sorted(self.picks.keys())
        self.arestas = {}   # (a,b) -> métricas

    def construir(self, concursos, min_amostra=20):
        """mede a sinergia de cada par sobre os concursos dados."""
        self.arestas = {}
        for a, b in combinations(self.fontes, 2):
            uni_ac, tam, comp = [], [], []
            for c in concursos:
                if c not in self.reais:
                    continue
                if c not in self.picks.get(a, {}) or c not in self.picks.get(b, {}):
                    continue
                sa, sb = self.picks[a][c], self.picks[b][c]
                r = set(self.reais[c])
                u = sa | sb
                uni_ac.append(len(u & r))
                tam.append(len(u))
                comp.append(len((sa & r) - sb) + len((sb & r) - sa))
            if len(uni_ac) >= min_amostra:
                self.arestas[(a, b)] = {
                    "acerto_uniao": round(float(np.mean(uni_ac)), 3),
                    "n_dezenas": round(float(np.mean(tam)), 2),
                    "complementaridade": round(float(np.mean(comp)), 3),
                    "peso": round(float(np.mean(uni_ac)) / max(1, np.mean(tam)) * 100, 3),
                    "n": len(uni_ac),
                }
        return self.arestas

    def vizinhos_fortes(self, tecnica, top=5):
        """técnicas que mais se complementam com uma dada."""
        viz = []
        for (a, b), mt in self.arestas.items():
            if a == tecnica:
                viz.append((b, mt["complementaridade"]))
            elif b == tecnica:
                viz.append((a, mt["complementaridade"]))
        return sorted(viz, key=lambda x: -x[1])[:top]

    def comunidades(self, limiar=None, percentil=90):
        """detecta comunidades: grupos de técnicas com alta sinergia mútua.
        Usa percentil alto (rigoroso) para achar grupos coesos e pequenos."""
        if not self.arestas:
            return []
        comps = [m["complementaridade"] for m in self.arestas.values()]
        # aperta o limiar em iterações até quebrar a comunidade gigante (sem recursão)
        for pct in [percentil, 94, 96, 98, 99]:
            lim = limiar if limiar is not None else float(np.percentile(comps, pct))
            adj = defaultdict(set)
            for (a, b), mt in self.arestas.items():
                if mt["complementaridade"] >= lim:
                    adj[a].add(b); adj[b].add(a)
            visto, comunidades = set(), []
            for n in adj:
                if n in visto:
                    continue
                fila, grupo = [n], set()
                while fila:
                    x = fila.pop()
                    if x in visto:
                        continue
                    visto.add(x); grupo.add(x)
                    fila.extend(adj[x] - visto)
                if len(grupo) >= 2:
                    comunidades.append(sorted(grupo))
            # aceita se não é uma única comunidade gigante
            if not (len(comunidades) == 1 and len(comunidades[0]) > 15):
                return sorted(comunidades, key=len, reverse=True)
            if limiar is not None:
                break
        return sorted(comunidades, key=len, reverse=True)


class HistoricoFusoes:
    """banco por-concurso de cada fusão, para cruzar com DNA/regime/F_Meta."""

    def __init__(self, base):
        self.path = os.path.join(base, "Resultado", "HISTORICO_FUSOES.json")
        self.dados = self._carregar()

    def _carregar(self):
        if os.path.exists(self.path):
            try:
                return json.load(open(self.path, encoding="utf-8"))
            except Exception:
                pass
        return {"fusoes": {}}

    def registrar(self, chave_fusao, concurso, acertos, n_dezenas, dna_meta=None):
        f = self.dados["fusoes"].setdefault(chave_fusao, {"registros": []})
        f["registros"].append({"concurso": concurso, "acertos": acertos,
                               "n_dezenas": n_dezenas, "meta": dna_meta or {}})

    def salvar(self):
        try:
            with open(self.path, "w", encoding="utf-8") as fp:
                json.dump(self.dados, fp, indent=1, ensure_ascii=False)
        except Exception:
            pass

    def perfil(self, chave_fusao):
        """responde: essa fusão funciona melhor em que condição de DNA/F_Meta?"""
        f = self.dados["fusoes"].get(chave_fusao)
        if not f or not f["registros"]:
            return None
        regs = f["registros"]
        acs = [r["acertos"] for r in regs]
        # correlação simples acerto x F_Meta se disponível
        metas = [(r["meta"].get("f_meta"), r["acertos"]) for r in regs
                 if r["meta"].get("f_meta") is not None]
        perfil = {"media_acertos": round(float(np.mean(acs)), 3), "n": len(regs)}
        if len(metas) >= 10:
            fm = np.array([x[0] for x in metas]); ac = np.array([x[1] for x in metas])
            if fm.std() > 0:
                perfil["corr_fmeta"] = round(float(np.corrcoef(fm, ac)[0, 1]), 3)
        return perfil


class DescobridorConsensos:
    """orquestra: DNA → microperíodo → melhor EQUIPE de técnicas → dezenas."""

    def __init__(self, motor, base):
        self.m = motor
        self.base = base
        self.grafo = GrafoTecnicas(motor)
        self.historico = HistoricoFusoes(base)

    def melhor_equipe_contexto(self, alvo, k=3, K=40, cand_top=10, min_amostra=6):
        """a EQUIPE de k técnicas que mais cobre NO microperíodo do alvo."""
        micro = [c for c, _ in self.m.microperiodo(alvo, K)]
        # pré-filtra por desempenho individual no micro
        ind = {}
        for f in self.m.picks:
            acs = [len(self.m.picks[f][c] & set(self.m.reais[c])) for c in micro
                   if c in self.m.picks.get(f, {}) and c in self.m.reais]
            if len(acs) >= min_amostra:
                ind[f] = np.mean(acs)
        cand = [f for f, _ in sorted(ind.items(), key=lambda x: -x[1])[:cand_top]]
        best, best_sc, best_info = None, -1, None
        for combo in combinations(cand, k):
            acs, tam = [], []
            for c in micro:
                if c in self.m.reais and all(c in self.m.picks[f] for f in combo):
                    u = set().union(*[self.m.picks[f][c] for f in combo])
                    acs.append(len(u & set(self.m.reais[c]))); tam.append(len(u))
            if acs and np.mean(acs) > best_sc:
                best_sc = np.mean(acs); best = combo
                best_info = {"acerto_uniao": round(float(np.mean(acs)), 3),
                             "n_dezenas": round(float(np.mean(tam)), 1), "n": len(acs)}
        return best, best_info, micro

    def gerar_por_equipe(self, alvo, k=3, K=40):
        """monta as dezenas da UNIÃO da melhor equipe do contexto."""
        equipe, info, micro = self.melhor_equipe_contexto(alvo, k, K)
        if not equipe:
            return None
        ultimo = self.m.concs[-1]
        conjuntos = []
        for f in equipe:
            pk = self.m.picks[f]
            c_uso = alvo if alvo in pk else (ultimo if ultimo in pk else None)
            if c_uso is not None:
                conjuntos.append(set(pk[c_uso]))
        uniao = sorted(set().union(*conjuntos)) if conjuntos else []
        return {"equipe": list(equipe), "info": info, "uniao": uniao,
                "microperiodo": micro[:12]}

    def construir_historico(self, equipes, n_concursos=300):
        """grava o histórico por-concurso das equipes dadas (p/ cruzar c/ DNA)."""
        concs = self.m.concs[-n_concursos:]
        # F_Meta se disponível no DNA rico
        fmeta = {}
        try:
            from dna_ingestor import IngestorFeatures
            df, _ = IngestorFeatures(self.base).ingerir()
            col = [c for c in df.columns if "f_meta" in c.lower()]
            if col:
                fmeta = df[col[0]].to_dict()
        except Exception:
            pass
        for equipe in equipes:
            chave = "+".join(equipe)
            for c in concs:
                if c in self.m.reais and all(c in self.m.picks[f] for f in equipe):
                    u = set().union(*[self.m.picks[f][c] for f in equipe])
                    self.historico.registrar(chave, c, len(u & set(self.m.reais[c])),
                                              len(u), {"f_meta": fmeta.get(c)})
        self.historico.salvar()
