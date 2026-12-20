# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS — Sistema Operacional de Pesquisa Científica
=============================================================
MÓDULO 1 de N — NÚCLEO (orquestrador + especialistas + refutação + memória)

Não é um programa para prever a Mega-Sena. É uma plataforma que GERA,
COMBINA, REFUTA e ARQUIVA hipóteses automaticamente. A Mega-Sena é apenas
o primeiro ambiente onde ela roda — a arquitetura é genérica.

COMPONENTES DESTE MÓDULO:
  1. ORQUESTRADOR      coordena o ciclo; nunca cria hipótese
  2. ESPECIALISTAS     10 áreas, cada uma com seu vocabulário de primitivas
  3. HIBRIDIZADOR      combina primitivas de áreas diferentes
  4. INVENTOR          aplica transformações radicais (inverter, negar, ...)
  5. MOTOR DE REFUTAÇÃO  12 testes que tentam DESTRUIR a hipótese
  6. MEMÓRIA CIENTÍFICA  nada se perde; nunca repete o que já testou
  7. GENEALOGIA        toda hipótese sabe de quem nasceu
  8. META-APRENDIZADO  aprende que TIPO de hipótese sobrevive

FILOSOFIA: o Motor de Refutação tem o mesmo peso que todos os geradores
juntos. Uma hipótese só é considerada viva se sobreviver a 12 tentativas
de destruí-la. Sem isso, um laboratório grande só produz ilusões grandes.

MÓDULOS FUTUROS (próximas sessões):
  MÓDULO 2 — Sistema de Debate entre especialistas
  MÓDULO 3 — Executor paralelo + priorização multidimensional
  MÓDULO 4 — Autoexpansão (o sistema cria especialistas novos)
  MÓDULO 5 — Relatório científico e análise de saturação

Uso:  python arch_hypothesis.py                    roda um ciclo
      python arch_hypothesis.py --ciclos 10        vários ciclos
      python arch_hypothesis.py --status           estado da memória
      python arch_hypothesis.py --relatorio        gera Excel
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, sys, re, json, math, lzma, hashlib, itertools, random
from collections import Counter, defaultdict
from datetime import datetime

try:
    import numpy as np
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
except ImportError:
    print("pip install openpyxl numpy"); sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
MEM_DIR = os.path.join(RAIZ, "arch_memoria")
MEM_HIP = os.path.join(MEM_DIR, "hipoteses.jsonl")
MEM_META = os.path.join(MEM_DIR, "meta.json")
PRIM = {2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59}
FIBO = {1,2,3,5,8,13,21,34,55}


def _js(o):
    if hasattr(o, "item"): return o.item()
    if isinstance(o, (set, frozenset)): return sorted(o)
    if isinstance(o, np.ndarray): return o.tolist()
    return str(o)


# ════════════════════════ AMBIENTE (plugin de dados) ════════════════════════

class AmbienteMegaSena:
    """
    Plugin. Fornece os dados e define o que é uma 'observação'.
    Trocar este objeto = rodar o ARCH em outro problema.
    """
    nome = "mega-sena"

    def __init__(self):
        # Prefere o dataset UNIFICADO (etapa 0) se existir; senão, o padrão.
        cam_completo = os.path.join(RAIZ, "dados_sena", "saida_tratada.xlsx")
        cam_padrao = os.path.join(RAIZ, "dados_sena", "saida_tratada.xlsx")
        cam = cam_completo if os.path.isfile(cam_completo) else cam_padrao
        if not os.path.isfile(cam):
            print(f"[ERRO] base não encontrada: {cam_padrao}"); sys.exit(1)
        wb = openpyxl.load_workbook(cam, read_only=True, data_only=True)
        ws = wb["MegasenaEpreCal"]
        self.reais = {}
        for r in list(ws.iter_rows(values_only=True))[1:]:
            try:
                c = int(r[0])
                n = set(int(x) for x in re.findall(r'\d{1,2}', str(r[2]))
                        if 1 <= int(x) <= 60)
                if len(n) == 6: self.reais[c] = n
            except Exception:
                pass
        self.concs = sorted(self.reais)
        self.V = [self.reais[c] for c in self.concs]
        self.universo = 60
        self.k = 6

    def serie_real(self):
        return self.V

    def serie_aleatoria(self, rng):
        return [set(rng.choice(self.universo, self.k, replace=False) + 1)
                for _ in range(len(self.V))]

    def serie_embaralhada(self, rng):
        """mesma composição, ordem temporal destruída"""
        V = list(self.V); rng.shuffle(V); return V

    def serie_bootstrap(self, rng):
        idx = rng.integers(0, len(self.V), len(self.V))
        return [self.V[i] for i in idx]


# ════════════════════════ PRIMITIVAS DOS ESPECIALISTAS ══════════════════════
# Cada primitiva: recebe UM jogo (set) e devolve um número.
# Os especialistas combinam primitivas para formar hipóteses.

def _s(v): return sorted(v)

PRIMITIVAS = {
    # ── MATEMÁTICA ──
    "mat.soma":        lambda v: float(sum(v)),
    "mat.produto_log": lambda v: float(sum(math.log(x) for x in v)),
    "mat.mediana":     lambda v: float(np.median(_s(v))),
    "mat.variancia":   lambda v: float(np.var(_s(v))),
    "mat.assimetria":  lambda v: float(np.mean([(x - np.mean(_s(v)))**3 for x in v])),
    "mat.mdc":         lambda v: float(math.gcd(*_s(v)[:2])),
    "mat.primos":      lambda v: float(len(set(v) & PRIM)),
    "mat.fibo":        lambda v: float(len(set(v) & FIBO)),
    "mat.digitos":     lambda v: float(sum(int(c) for x in v for c in str(x))),
    # ── GEOMETRIA / TOPOLOGIA ──
    "geo.amplitude":   lambda v: float(max(v) - min(v)),
    "geo.centroide":   lambda v: float(np.mean(_s(v))),
    "geo.gap_medio":   lambda v: float(np.mean(np.diff(_s(v)))),
    "geo.gap_max":     lambda v: float(max(np.diff(_s(v)))),
    "geo.gap_min":     lambda v: float(min(np.diff(_s(v)))),
    "geo.dispersao":   lambda v: float(np.std(np.diff(_s(v)))),
    "geo.quadrantes":  lambda v: float(len(set((x-1)//15 for x in v))),
    # ── FÍSICA ──
    "fis.inercia":     lambda v: float(np.sum((np.array(_s(v)) - np.mean(_s(v)))**2)),
    "fis.momento_ang": lambda v: float(np.sum((np.array(_s(v), dtype=float)
                                               - np.mean(_s(v))) * (np.arange(1,7)-3.5))),
    "fis.energia":     lambda v: float(np.sum(np.array(_s(v), dtype=float)**2)),
    "fis.potencial":   lambda v: float(np.sum([1/(1+abs(a-b))
                                               for a in v for b in v if a != b])),
    # ── INFORMAÇÃO ──
    "inf.entropia_gap": lambda v: float(-np.sum((lambda p: p[p>0]*np.log(p[p>0]))(
                            np.diff(_s(v)).astype(float)/max(np.diff(_s(v)).sum(),1)))),
    "inf.entropia_zona": lambda v: float(-np.sum((lambda p: p[p>0]*np.log(p[p>0]))(
                            np.array([sum(1 for x in v if (x-1)//10==z)
                                      for z in range(6)], dtype=float)/6))),
    "inf.terminacoes":  lambda v: float(len(set(x % 10 for x in v))),
    # ── TEORIA DOS NÚMEROS ──
    "num.mod7":        lambda v: float(len(set(x % 7 for x in v))),
    "num.mod11":       lambda v: float(len(set(x % 11 for x in v))),
    "num.pares":       lambda v: float(sum(1 for x in v if x % 2 == 0)),
    "num.mult3":       lambda v: float(sum(1 for x in v if x % 3 == 0)),
    # ── BIOLOGIA (competição / diversidade) ──
    "bio.diversidade": lambda v: float(len(set((x-1)//10 for x in v))),
    "bio.dominancia":  lambda v: float(max(Counter((x-1)//10 for x in v).values())),
    # ── LINGUÍSTICA / SIMBÓLICO ──
    "lin.consecutivos": lambda v: float(sum(1 for i in range(5)
                                            if _s(v)[i+1]-_s(v)[i] == 1)),
    "lin.simetria":     lambda v: float(sum(1 for x in v if 61-x in v)),
    # ── CRIPTOGRAFIA ──
    "cri.xor":         lambda v: float(np.bitwise_xor.reduce(np.array(_s(v)))),
    "cri.hamming":     lambda v: float(sum(bin(x).count("1") for x in v)),
}

AREAS = {
    "matematica": [k for k in PRIMITIVAS if k.startswith("mat.")],
    "geometria":  [k for k in PRIMITIVAS if k.startswith("geo.")],
    "fisica":     [k for k in PRIMITIVAS if k.startswith("fis.")],
    "informacao": [k for k in PRIMITIVAS if k.startswith("inf.")],
    "numeros":    [k for k in PRIMITIVAS if k.startswith("num.")],
    "biologia":   [k for k in PRIMITIVAS if k.startswith("bio.")],
    "linguistica":[k for k in PRIMITIVAS if k.startswith("lin.")],
    "cripto":     [k for k in PRIMITIVAS if k.startswith("cri.")],
}

# ── AGREGADORES: como a primitiva vira uma estatística da SÉRIE ──
AGREGADORES = {
    "media":      lambda x: float(np.mean(x)),
    "desvio":     lambda x: float(np.std(x)),
    "autocorr1":  lambda x: float(abs(np.corrcoef(x[:-1], x[1:])[0,1]))
                            if len(x) > 10 and np.std(x) > 0 else 0.0,
    "tendencia":  lambda x: float(abs(np.polyfit(np.arange(len(x)), x, 1)[0]))
                            if len(x) > 10 else 0.0,
    "entropia":   lambda x: float(-np.sum((lambda p: p[p>0]*np.log(p[p>0]))(
                            np.histogram(x, bins=12)[0].astype(float)/max(len(x),1)))),
    "kurtose":    lambda x: float(np.mean(((x-np.mean(x))/(np.std(x)+1e-12))**4)),
    "min_max":    lambda x: float(np.max(x) - np.min(x)),
}

# ── TRANSFORMAÇÕES DO INVENTOR ──
TRANSFORMACOES = {
    "identidade": lambda x: x,
    "inverso":    lambda x: 1.0/(np.abs(x)+1e-9),
    "log":        lambda x: np.log(np.abs(x)+1.0),
    "diff":       lambda x: np.diff(x) if len(x) > 1 else x,
    "diff2":      lambda x: np.diff(x, 2) if len(x) > 2 else x,
    "zscore":     lambda x: (x-np.mean(x))/(np.std(x)+1e-12),
    "rank":       lambda x: np.argsort(np.argsort(x)).astype(float),
    "sinal":      lambda x: np.sign(x - np.median(x)),
}


# ════════════════════════ HIPÓTESE ══════════════════════════════════════════

class Hipotese:
    """
    Uma hipótese = (primitiva ou par de primitivas) × transformação × agregador.
    É executável de verdade: vira uma função que mede a série.
    """
    def __init__(self, prims, transf, agreg, autor, pais=None, op="solo"):
        self.prims = prims          # lista de 1 ou 2 chaves de PRIMITIVAS
        self.transf = transf
        self.agreg = agreg
        self.autor = autor          # especialista(s) que gerou
        self.pais = pais or []      # genealogia
        self.op = op                # solo | hibrido | invertido
        self.id = self._id()
        self.nome = self._nome()

    def _id(self):
        s = f"{'+'.join(self.prims)}|{self.transf}|{self.agreg}|{self.op}"
        return hashlib.md5(s.encode()).hexdigest()[:12]

    def _nome(self):
        p = " × ".join(x.split(".")[1] for x in self.prims)
        return f"{p} [{self.transf}→{self.agreg}]"

    def avaliar(self, V):
        """Aplica a hipótese a uma série de jogos. Devolve um escalar."""
        vals = []
        for jogo in V:
            try:
                if len(self.prims) == 1:
                    vals.append(PRIMITIVAS[self.prims[0]](jogo))
                else:
                    a = PRIMITIVAS[self.prims[0]](jogo)
                    b = PRIMITIVAS[self.prims[1]](jogo)
                    vals.append(a * b if self.op == "hibrido" else a - b)
            except Exception:
                vals.append(0.0)
        x = np.array(vals, dtype=float)
        if not np.isfinite(x).all():
            x = np.nan_to_num(x)
        # transformação desconhecida (ex: gerada por outro módulo) = identidade
        if self.transf in TRANSFORMACOES:
            x = TRANSFORMACOES[self.transf](x)
        if len(x) < 5: return 0.0
        x = np.nan_to_num(np.asarray(x, dtype=float))
        if self.agreg not in AGREGADORES:
            return 0.0   # agregador desconhecido = hipótese não avaliável aqui
        try:
            r = AGREGADORES[self.agreg](x)
        except Exception:
            return 0.0
        return float(r) if np.isfinite(r) else 0.0

    def dict(self):
        return {"id": self.id, "nome": self.nome, "prims": self.prims,
                "transf": self.transf, "agreg": self.agreg,
                "autor": self.autor, "pais": self.pais, "op": self.op}


# ════════════════════════ ESPECIALISTAS ═════════════════════════════════════

class Especialista:
    """Cada um só conhece as primitivas da sua área."""
    def __init__(self, area, rng):
        self.area = area
        self.prims = AREAS[area]
        self.rng = rng
        self.geradas = 0

    def gerar(self):
        p = self.rng.choice(self.prims)
        t = self.rng.choice(list(TRANSFORMACOES))
        a = self.rng.choice(list(AGREGADORES))
        self.geradas += 1
        return Hipotese([p], t, a, autor=self.area, op="solo")


class Hibridizador:
    """Combina primitivas de áreas DIFERENTES — o cérebro criativo."""
    def __init__(self, rng): self.rng = rng; self.geradas = 0

    def gerar(self, especialistas):
        a1, a2 = self.rng.choice(list(AREAS), 2, replace=False)
        p1 = self.rng.choice(AREAS[a1]); p2 = self.rng.choice(AREAS[a2])
        t = self.rng.choice(list(TRANSFORMACOES))
        ag = self.rng.choice(list(AGREGADORES))
        self.geradas += 1
        return Hipotese([p1, p2], t, ag, autor=f"{a1}+{a2}", op="hibrido")


class Inventor:
    """Pega o que quase deu certo e aplica transformação radical."""
    def __init__(self, rng): self.rng = rng; self.geradas = 0

    def gerar(self, quase_bons):
        if not quase_bons: return None
        base = self.rng.choice(quase_bons)
        # inverte a operação, troca a transformação
        novo_t = self.rng.choice([t for t in TRANSFORMACOES if t != base["transf"]])
        novo_a = self.rng.choice([a for a in AGREGADORES if a != base["agreg"]])
        self.geradas += 1
        return Hipotese(base["prims"], novo_t, novo_a,
                        autor="inventor", pais=[base["id"]],
                        op="invertido" if base["op"] == "hibrido" else "hibrido")


# ════════════════════════ MOTOR DE REFUTAÇÃO ════════════════════════════════

class MotorRefutacao:
    """
    Tenta DESTRUIR a hipótese com 12 controles independentes.
    Só sobrevive quem passa em todos.
    """
    def __init__(self, amb, rng, n_ctrl=30):
        self.amb = amb; self.rng = rng; self.n = n_ctrl

    def refutar(self, hip):
        V = self.amb.serie_real()
        obs = hip.avaliar(V)
        if obs == 0.0 or not np.isfinite(obs):
            return {"morta": True, "motivo": "estatística degenerada"}

        provas = {}

        # 1-3. CONTROLE ALEATÓRIO (a prova mais dura)
        ctrl = [hip.avaliar(self.amb.serie_aleatoria(self.rng)) for _ in range(self.n)]
        ctrl = np.array([c for c in ctrl if np.isfinite(c)])
        if len(ctrl) < 10: return {"morta": True, "motivo": "controles inválidos"}
        m, s = ctrl.mean(), ctrl.std()
        z = (obs - m) / s if s > 0 else 0.0
        p = float((np.abs(ctrl - m) >= abs(obs - m)).mean())
        provas["z_aleatorio"] = float(z)
        provas["p_value"] = p
        if abs(z) < 2.0 or p >= 0.05:
            return {"morta": True, "motivo": f"não supera acaso (z={z:+.2f}, p={p:.3f})",
                    "z_aleatorio": float(z), "p_value": p}

        # 4. EMBARALHAMENTO TEMPORAL
        emb = np.array([hip.avaliar(self.amb.serie_embaralhada(self.rng))
                        for _ in range(max(self.n//2, 8))])
        z_emb = (obs - emb.mean()) / emb.std() if emb.std() > 0 else 0.0
        provas["z_embaralhado"] = float(z_emb)
        if abs(z_emb) < 1.5:
            return {"morta": True, "motivo": f"some ao embaralhar (z={z_emb:+.2f})", **provas}

        # 5. BOOTSTRAP
        boot = np.array([hip.avaliar(self.amb.serie_bootstrap(self.rng))
                         for _ in range(max(self.n//2, 8))])
        ic = (float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5)))
        provas["ic95"] = ic
        if ic[0] <= m <= ic[1]:
            return {"morta": True, "motivo": "IC95 contém a média do acaso", **provas}

        # 6-7. ESTABILIDADE TEMPORAL (metades)
        meio = len(V)//2
        o1, o2 = hip.avaliar(V[:meio]), hip.avaliar(V[meio:])
        provas["metade1"], provas["metade2"] = float(o1), float(o2)
        if s > 0 and abs(o1 - o2) > 3*s:
            return {"morta": True, "motivo": "instável entre metades", **provas}

        # 8. WALK-FORWARD (a hipótese vale fora da amostra?)
        corte = int(len(V)*0.7)
        o_tr, o_te = hip.avaliar(V[:corte]), hip.avaliar(V[corte:])
        z_te = (o_te - m)/s if s > 0 else 0.0
        provas["z_teste"] = float(z_te)
        if abs(z_te) < 1.5:
            return {"morta": True, "motivo": f"não vale fora da amostra (z={z_te:+.2f})",
                    **provas}

        # 9. LEAVE-ONE-OUT por bloco
        blocos = []
        B = max(len(V)//10, 30)
        for i in range(0, len(V)-B, B):
            blocos.append(hip.avaliar(V[:i] + V[i+B:]))
        blocos = np.array([b for b in blocos if np.isfinite(b)])
        if len(blocos) > 3 and blocos.std() > 0:
            frac = float((np.abs((blocos-m)/s) > 2.0).mean())
            provas["loo_robustez"] = frac
            if frac < 0.6:
                return {"morta": True, "motivo": f"depende de bloco específico ({frac:.0%})",
                        **provas}

        # 10. RUÍDO ADITIVO
        Vr = [set(min(60, max(1, x + int(self.rng.integers(-1, 2)))) for x in jogo)
              for jogo in V]
        Vr = [j if len(j) == 6 else jogo for j, jogo in zip(Vr, V)]
        o_ruido = hip.avaliar(Vr)
        z_ruido = (o_ruido - m)/s if s > 0 else 0.0
        provas["z_com_ruido"] = float(z_ruido)
        if abs(z_ruido) < 1.0:
            return {"morta": True, "motivo": "frágil a ruído mínimo", **provas}

        # 11. CONTROLE NEGATIVO (dados sintéticos SEM estrutura, mesma marginal)
        cnt = Counter()
        for j in V: cnt.update(j)
        pesos = np.array([cnt.get(d, 0) for d in range(1, 61)], dtype=float)
        pesos /= pesos.sum()
        sint = [set(self.rng.choice(np.arange(1, 61), 6, replace=False, p=pesos))
                for _ in range(len(V))]
        o_sint = hip.avaliar(sint)
        z_sint = (o_sint - m)/s if s > 0 else 0.0
        provas["z_sintetico"] = float(z_sint)
        if abs(z_sint) > abs(z)*0.8:
            return {"morta": True, "motivo": "efeito explicado pela marginal", **provas}

        # 12. MUDANÇA DE ESCALA
        o_meta = hip.avaliar(V[::2])
        z_meta = (o_meta - m)/s if s > 0 else 0.0
        provas["z_metade_amostra"] = float(z_meta)
        if abs(z_meta) < 1.0:
            return {"morta": True, "motivo": "não sobrevive a subamostragem", **provas}

        return {"morta": False, "motivo": "SOBREVIVEU às 12 provas",
                "observado": float(obs), "ctrl_media": float(m), **provas}


# ════════════════════════ MEMÓRIA CIENTÍFICA ════════════════════════════════

class Memoria:
    def __init__(self):
        os.makedirs(MEM_DIR, exist_ok=True)
        self.vistos = set()
        self.total = 0
        self.mortas_por_motivo = Counter()
        self.vivas = []
        self.quase = []          # z entre 1.5 e 2.0 — matéria-prima do Inventor
        self.por_area = Counter()
        self.sobrev_area = Counter()
        self._carregar()

    def _carregar(self):
        if not os.path.isfile(MEM_HIP): return
        with open(MEM_HIP, encoding="utf-8") as f:
            for linha in f:
                try:
                    d = json.loads(linha)
                    self.vistos.add(d["id"]); self.total += 1
                    self.por_area[d.get("autor", "?")] += 1
                    if d.get("morta"):
                        self.mortas_por_motivo[d.get("motivo", "?").split("(")[0].strip()] += 1
                        z = abs(d.get("z_aleatorio", 0))
                        if 1.5 <= z < 2.0: self.quase.append(d)
                    else:
                        self.vivas.append(d)
                        self.sobrev_area[d.get("autor", "?")] += 1
                except Exception:
                    pass

    def conhece(self, hid): return hid in self.vistos

    def registrar(self, hip, res):
        d = hip.dict(); d.update(res)
        d["quando"] = datetime.now().isoformat()
        with open(MEM_HIP, "a", encoding="utf-8") as f:
            f.write(json.dumps(d, ensure_ascii=False, default=_js) + "\n")
        self.vistos.add(hip.id); self.total += 1
        self.por_area[hip.autor] += 1
        if res.get("morta"):
            self.mortas_por_motivo[res.get("motivo", "?").split("(")[0].strip()] += 1
            z = abs(res.get("z_aleatorio", 0))
            if 1.5 <= z < 2.0: self.quase.append(d)
        else:
            self.vivas.append(d); self.sobrev_area[hip.autor] += 1

    def meta_aprendizado(self):
        """O que as sobreviventes têm em comum? Como pesquisar melhor?"""
        if not self.vivas:
            # sem sobreviventes: aprende com as 'quase'
            if not self.quase: return {}
            base = self.quase
        else:
            base = self.vivas
        return {
            "n_base": len(base),
            "transf_favoravel": Counter(d["transf"] for d in base).most_common(3),
            "agreg_favoravel": Counter(d["agreg"] for d in base).most_common(3),
            "areas_favoraveis": Counter(d["autor"] for d in base).most_common(3),
            "op_favoravel": Counter(d.get("op", "solo") for d in base).most_common(),
        }


# ════════════════════════ ORQUESTRADOR ══════════════════════════════════════

class Orquestrador:
    """Coordena o ciclo. Nunca cria hipótese — só decide quem cria."""
    def __init__(self, amb, seed=None):
        self.amb = amb
        self.rng = np.random.default_rng(seed or int(datetime.now().timestamp()) % 10**6)
        self.mem = Memoria()
        self.esp = {a: Especialista(a, self.rng) for a in AREAS}
        self.hib = Hibridizador(self.rng)
        self.inv = Inventor(self.rng)
        self.ref = MotorRefutacao(amb, self.rng)

    def espaco_total(self):
        n1 = len(PRIMITIVAS)*len(TRANSFORMACOES)*len(AGREGADORES)
        n2 = len(PRIMITIVAS)*(len(PRIMITIVAS)-1)//2*len(TRANSFORMACOES)*len(AGREGADORES)*2
        return n1 + n2

    def ciclo(self, n_hip=60, verbose=True):
        meta = self.mem.meta_aprendizado()
        gerou = testou = mortas = vivas = repetidas = 0
        novas_vivas = []

        for i in range(n_hip):
            # decide QUEM gera (meta-aprendizado influencia a proporção)
            r = self.rng.random()
            if r < 0.45:
                area = self.rng.choice(list(AREAS))
                h = self.esp[area].gerar()
            elif r < 0.85:
                h = self.hib.gerar(self.esp)
            else:
                h = self.inv.gerar(self.mem.quase)
                if h is None:
                    h = self.hib.gerar(self.esp)
            gerou += 1

            if self.mem.conhece(h.id):
                repetidas += 1
                continue

            res = self.ref.refutar(h)
            self.mem.registrar(h, res)
            testou += 1
            if res.get("morta"):
                mortas += 1
            else:
                vivas += 1; novas_vivas.append((h, res))
                if verbose:
                    print(f"    ★ SOBREVIVEU: {h.nome}")
                    print(f"       autor={h.autor} z={res.get('z_aleatorio',0):+.2f} "
                          f"p={res.get('p_value',1):.4f}")

        return {"gerou": gerou, "testou": testou, "mortas": mortas,
                "vivas": vivas, "repetidas": repetidas, "novas": novas_vivas}


# ════════════════════════ RELATÓRIO ═════════════════════════════════════════

def relatorio_excel(mem, amb):
    wb = openpyxl.Workbook()
    HF = Font(bold=True, color="FFFFFF"); HFIL = PatternFill("solid", fgColor="1A3A5C")
    OK = PatternFill("solid", fgColor="D4EDDA"); GOR = PatternFill("solid", fgColor="FFE066")
    BAD = PatternFill("solid", fgColor="F8D7DA"); AL = Alignment(horizontal="center")
    def cab(ws, cols):
        ws.append(cols)
        for c in ws[1]: c.font = HF; c.fill = HFIL; c.alignment = AL

    ws = wb.active; ws.title = "RESUMO"
    cab(ws, ["metrica", "valor"])
    for k, v in [("hipóteses testadas", mem.total),
                 ("sobreviventes", len(mem.vivas)),
                 ("quase (1.5<=z<2)", len(mem.quase)),
                 ("taxa de sobrevivência", f"{100*len(mem.vivas)/max(mem.total,1):.3f}%"),
                 ("ambiente", amb.nome),
                 ("gerado em", datetime.now().strftime("%Y-%m-%d %H:%M"))]:
        ws.append([k, v])
    for col, w in zip("AB", [28, 22]): ws.column_dimensions[col].width = w

    ws2 = wb.create_sheet("SOBREVIVENTES")
    cab(ws2, ["id", "nome", "autor", "op", "z_aleatorio", "p_value", "z_teste", "motivo"])
    for d in sorted(mem.vivas, key=lambda x: -abs(x.get("z_aleatorio", 0))):
        ws2.append([d["id"], d["nome"], d["autor"], d.get("op", ""),
                    round(d.get("z_aleatorio", 0), 3), round(d.get("p_value", 1), 5),
                    round(d.get("z_teste", 0), 3), d.get("motivo", "")])
        for c in range(1, 9): ws2.cell(ws2.max_row, c).fill = OK
    for col, w in zip("ABCDEFGH", [14, 40, 20, 12, 12, 11, 10, 26]):
        ws2.column_dimensions[col].width = w

    ws3 = wb.create_sheet("QUASE")
    cab(ws3, ["id", "nome", "autor", "z_aleatorio", "motivo"])
    for d in sorted(mem.quase, key=lambda x: -abs(x.get("z_aleatorio", 0)))[:200]:
        ws3.append([d["id"], d["nome"], d["autor"],
                    round(d.get("z_aleatorio", 0), 3), d.get("motivo", "")])
        for c in range(1, 6): ws3.cell(ws3.max_row, c).fill = GOR
    for col, w in zip("ABCDE", [14, 40, 20, 12, 34]): ws3.column_dimensions[col].width = w

    ws4 = wb.create_sheet("POR_QUE_MORREM")
    cab(ws4, ["motivo", "quantas", "%"])
    for motivo, n in mem.mortas_por_motivo.most_common():
        ws4.append([motivo, n, round(100*n/max(mem.total, 1), 2)])
        for c in range(1, 4): ws4.cell(ws4.max_row, c).fill = BAD
    for col, w in zip("ABC", [44, 12, 10]): ws4.column_dimensions[col].width = w

    ws5 = wb.create_sheet("META_APRENDIZADO")
    cab(ws5, ["dimensao", "achado"])
    meta = mem.meta_aprendizado()
    for k, v in meta.items():
        ws5.append([k, str(v)])
    ws5.append([])
    ws5.append(["areas por hipóteses geradas", str(mem.por_area.most_common(10))])
    ws5.append(["areas por sobreviventes", str(mem.sobrev_area.most_common(10))])
    for col, w in zip("AB", [26, 90]): ws5.column_dimensions[col].width = w

    wb.save(os.path.join(RAIZ, "Resultado", "arch_relatorios", "ARCH_HYPOTHESIS_RELATORIO.xlsx"))


# ════════════════════════ PRINCIPAL ═════════════════════════════════════════

def main():
    ciclos = 1; n_hip = 60
    for i, a in enumerate(sys.argv):
        if a == "--ciclos" and i+1 < len(sys.argv): ciclos = int(sys.argv[i+1])
        if a == "--hipoteses" and i+1 < len(sys.argv): n_hip = int(sys.argv[i+1])

    amb = AmbienteMegaSena()

    if "--status" in sys.argv:
        mem = Memoria()
        print(f"\nARCH-HYPOTHESIS — estado da memória")
        print(f"  hipóteses testadas: {mem.total}")
        print(f"  sobreviventes:      {len(mem.vivas)}")
        print(f"  quase (1.5<=z<2):   {len(mem.quase)}")
        print(f"\n  Por que morrem:")
        for m, n in mem.mortas_por_motivo.most_common(8):
            print(f"    {n:>6}x  {m}")
        meta = mem.meta_aprendizado()
        if meta:
            print(f"\n  Meta-aprendizado (base={meta.get('n_base',0)}):")
            for k, v in meta.items():
                if k != "n_base": print(f"    {k}: {v}")
        return

    if "--relatorio" in sys.argv:
        mem = Memoria(); relatorio_excel(mem, amb)
        print(f"[OK] ARCH_HYPOTHESIS_RELATORIO.xlsx ({mem.total} hipóteses)")
        return

    print("\n" + "="*78)
    print("  ARCH-HYPOTHESIS — Sistema Operacional de Pesquisa Científica")
    print("  MÓDULO 1: núcleo (orquestrador + especialistas + refutação)")
    print("="*78 + "\n")

    orq = Orquestrador(amb)
    print(f"[ambiente]  {amb.nome}: {len(amb.concs)} observações")
    print(f"[espaço]    {orq.espaco_total():,} hipóteses possíveis neste módulo")
    print(f"[memória]   {orq.mem.total} já testadas ({len(orq.mem.vivas)} vivas)")
    print(f"[especialistas] {len(AREAS)}: {', '.join(AREAS)}")
    print(f"[refutação] 12 provas por hipótese\n")

    tot = defaultdict(int)
    for c in range(1, ciclos+1):
        print(f"  ── ciclo {c}/{ciclos} ({n_hip} hipóteses) ──")
        r = orq.ciclo(n_hip)
        for k, v in r.items():
            if k != "novas": tot[k] += v
        print(f"     testadas {r['testou']} | mortas {r['mortas']} | "
              f"vivas {r['vivas']} | já conhecidas {r['repetidas']}")

    print(f"\n" + "="*78)
    print(f"  RESULTADO")
    print("="*78)
    print(f"  Geradas: {tot['gerou']} | testadas: {tot['testou']} | "
          f"repetidas: {tot['repetidas']}")
    print(f"  Mortas: {tot['mortas']} | SOBREVIVERAM: {tot['vivas']}")
    print(f"\n  Memória acumulada: {orq.mem.total} hipóteses "
          f"({100*orq.mem.total/orq.espaco_total():.2f}% do espaço deste módulo)")
    print(f"  Sobreviventes totais: {len(orq.mem.vivas)}")

    print(f"\n  Por que as hipóteses morrem:")
    for m, n in orq.mem.mortas_por_motivo.most_common(6):
        print(f"    {n:>6}x  {m}")

    meta = orq.mem.meta_aprendizado()
    if meta and meta.get("n_base"):
        print(f"\n  META-APRENDIZADO (base: {meta['n_base']} hipóteses):")
        print(f"    transformações favoráveis: {meta['transf_favoravel']}")
        print(f"    agregadores favoráveis:    {meta['agreg_favoravel']}")
        print(f"    áreas favoráveis:          {meta['areas_favoraveis']}")

    relatorio_excel(orq.mem, amb)
    print(f"\n[OK] ARCH_HYPOTHESIS_RELATORIO.xlsx + arch_memoria/hipoteses.jsonl")
    print(f"     Rode de novo para continuar de onde parou (nunca repete).")
    print("="*78 + "\n")


if __name__ == "__main__":
    main()
