# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS — MÓDULO 2: EVOLUÇÃO E COBERTURA TOTAL
========================================================
Transforma o gerador do Módulo 1 em ECOSSISTEMA EVOLUTIVO.

O QUE ESTE MÓDULO ADICIONA:
  1. DNA ESTRUTURADO      cada hipótese tem genes rastreáveis
  2. MOTOR DE MUTAÇÃO     sobreviventes geram filhos com variação
  3. MOTOR DE COMBINAÇÃO  cruza duas sobreviventes
  4. DETECTOR DE BURACOS  "o que ainda NÃO foi testado?"
  5. MOTOR DE CURIOSIDADE pressão para explorar região esquecida
  6. FASES EVOLUTIVAS     exploração → seleção → mutação → especialização
  7. INGESTÃO TOTAL       consome TODOS os dados do projeto, não só a base
  8. RESUMO DE GERAÇÃO    relatório analisável, não 10 mil linhas
  9. CRITÉRIO DE PARADA   detecta saturação (não para por limite arbitrário)
 10. CIENTISTA vs APOSTADOR  cérebros separados (descoberta ≠ previsão)

INGESTÃO TOTAL — fontes que ele consome automaticamente:
  dados_sena/saida_tratada.xlsx        base com features
  Resultado/CHUTES_POR_TECNICA.xlsx    52 técnicas
  Resultado/CHUTES_MEGA_SENA.xlsx      61 abas
  pre_processados/dados_externos/*.csv mapa planetário, dados oficiais
  Resultado/pool_v*.json               pools das versões v1-v9
  Resultado/*.json                     estados, DNA, features, auditorias

Requer arch_hypothesis.py (Módulo 1) na mesma pasta.

Uso:  python arch_modulo2.py                  roda 1 geração
      python arch_modulo2.py --geracoes 20    evolução contínua
      python arch_modulo2.py --ate-saturar    roda até esgotar
      python arch_modulo2.py --buracos        mostra o que falta testar
      python arch_modulo2.py --resumo         resumo de geração
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, sys, re, json, math, hashlib, itertools
from collections import Counter, defaultdict
from datetime import datetime

try:
    import numpy as np
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
except ImportError:
    print("pip install openpyxl numpy"); sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
sys.path.insert(0, RAIZ)

try:
    from arch_hypothesis import (PRIMITIVAS, AGREGADORES, TRANSFORMACOES, AREAS,
                                 Hipotese, Especialista, Hibridizador,
                                 MotorRefutacao, Memoria, AmbienteMegaSena,
                                 MEM_DIR, MEM_HIP, _js)
except ImportError:
    print("[ERRO] arch_hypothesis.py (Módulo 1) precisa estar na mesma pasta.")
    sys.exit(1)

MEM_GER = os.path.join(MEM_DIR, "geracoes.jsonl")
MEM_COBERTURA = os.path.join(MEM_DIR, "cobertura.json")
# ── CEMITÉRIO ESTRUTURADO (nada se apaga; morta hoje pode servir amanhã) ──
MEM_VIVAS   = os.path.join(MEM_DIR, "hipoteses_vivas.jsonl")
MEM_MORTAS  = os.path.join(MEM_DIR, "hipoteses_mortas.jsonl")
MEM_QUASE   = os.path.join(MEM_DIR, "hipoteses_quase.jsonl")


def arquivar(hip, res):
    """Espelha o registro nos arquivos temáticos do cemitério."""
    d = hip.dict(); d.update(res); d["quando"] = datetime.now().isoformat()
    z = abs(res.get("z_aleatorio", 0) or 0)
    destino = MEM_VIVAS if not res.get("morta") else (MEM_QUASE if z >= 1.5 else MEM_MORTAS)
    os.makedirs(MEM_DIR, exist_ok=True)
    with open(destino, "a", encoding="utf-8") as f:
        f.write(json.dumps(d, ensure_ascii=False, default=_js) + "\n")


# ═══════════════════ 7. INGESTÃO TOTAL DOS DADOS DO PROJETO ═════════════════

class AmbienteCompleto(AmbienteMegaSena):
    """
    Estende o ambiente do Módulo 1: consome TODOS os dados do projeto.
    Cada fonte vira um canal de observação que os especialistas podem usar.
    """
    nome = "mega-sena-completo"

    def __init__(self):
        super().__init__()
        self.tecnicas = {}
        self.astro = {}
        self.pools = {}
        self.features_extra = {}
        self.fontes = []
        self._ingerir_tecnicas()
        self._ingerir_astro()
        self._ingerir_pools()
        self._ingerir_features()

    def _ingerir_tecnicas(self):
        for arq, pref in [("Resultado/CHUTES_POR_TECNICA.xlsx", ""),
                          ("Resultado/CHUTES_MEGA_SENA.xlsx", "MS_")]:
            cam = os.path.join(RAIZ, arq)
            if not os.path.isfile(cam): continue
            try:
                w = openpyxl.load_workbook(cam, read_only=True, data_only=True)
            except Exception:
                continue
            n = 0
            for aba in w.sheetnames:
                if aba in ("RESUMO", "META_ANALISE"): continue
                try:
                    rr = list(w[aba].iter_rows(values_only=True))
                    if not rr: continue
                    hh = [str(x).strip().lower() if x else "" for x in rr[0]]
                    ci = next((i for i, v in enumerate(hh) if "concurso" in v), None)
                    cn = [i for i, v in enumerate(hh) if re.match(r'^n[1-6]$', v)] or \
                         [i for i, v in enumerate(hh) if re.match(r'^d[1-6]$', v)]
                    if ci is None or len(cn) < 6: continue
                    s = {}
                    for r in rr[1:]:
                        try:
                            c = int(r[ci])
                            nn = set(int(r[j]) for j in cn if r[j] is not None)
                            if len(nn) == 6 and all(1 <= x <= 60 for x in nn): s[c] = nn
                        except Exception: pass
                    if len(s) >= 100:
                        self.tecnicas[pref + aba] = s; n += 1
                except Exception: pass
            if n: self.fontes.append(f"{arq}: {n} técnicas")

    def _ingerir_astro(self):
        cam = os.path.join(RAIZ, "pre_processados", "dados_externos",
                           "mapa_planetario_cache.csv")
        if not os.path.isfile(cam): return
        import csv
        try:
            with open(cam, encoding="utf-8-sig") as f:
                for row in csv.DictReader(f):
                    try:
                        c = int(row["concurso"])
                        if c in self.reais:
                            self.astro[c] = {k: int(v) for k, v in row.items()
                                             if k.startswith(("signo_", "elem_"))}
                    except Exception: pass
            if self.astro: self.fontes.append(f"mapa_planetario: {len(self.astro)} concursos")
        except Exception: pass

    def _ingerir_pools(self):
        import glob
        for f in glob.glob(os.path.join(RAIZ, "Resultado", "pool_v*_output.json")):
            try:
                d = json.load(open(f, encoding="utf-8"))
                for chave in ("pool", "pool_final_refinadas", "pool_entrada"):
                    if chave in d and isinstance(d[chave], list) and d[chave]:
                        self.pools[os.path.basename(f) + ":" + chave] = \
                            sorted(int(x) for x in d[chave])
            except Exception: pass
        if self.pools: self.fontes.append(f"pools v1-v9: {len(self.pools)}")

    def _ingerir_features(self):
        """Features já calculadas na base (pares, primos, soma, moldura...)."""
        cc = os.path.join(RAIZ, "dados_sena", "saida_tratada.xlsx")
        cam = cc if os.path.isfile(cc) else os.path.join(RAIZ, "dados_sena", "saida_tratada.xlsx")
        try:
            wb = openpyxl.load_workbook(cam, read_only=True, data_only=True)
            ws = wb["MegasenaEpreCal"]
            rows = list(ws.iter_rows(values_only=True))
            h = [str(x).strip() if x else "" for x in rows[0]]
            uteis = [(i, n) for i, n in enumerate(h)
                     if n and i > 2 and any(k in n.lower() for k in
                     ["par", "primo", "soma", "media", "desvio", "fibona",
                      "moldura", "centro", "amplitude", "salto", "repetid"])]
            for r in rows[1:]:
                try:
                    c = int(r[0])
                    if c in self.reais:
                        self.features_extra[c] = {n: (float(r[i]) if isinstance(r[i], (int, float)) else 0.0)
                                                  for i, n in uteis}
                except Exception: pass
            if uteis: self.fontes.append(f"features da base: {len(uteis)} colunas")
        except Exception: pass

    def resumo_fontes(self):
        return self.fontes


# ═══════════════════ 1. DNA ESTRUTURADO ═════════════════════════════════════

def dna_de(hip):
    """Genes rastreáveis — permite o meta-aprendizado ver o que funciona."""
    areas = []
    for p in hip.prims:
        for a, ps in AREAS.items():
            if p in ps: areas.append(a); break
    return {
        "objeto": "+".join(p.split(".")[1] for p in hip.prims),
        "areas": "+".join(sorted(set(areas))),
        "n_areas": len(set(areas)),
        "transformacao": hip.transf,
        "agregador": hip.agreg,
        "operacao": hip.op,
        "aridade": len(hip.prims),
        "gene_hash": hashlib.md5(
            f"{sorted(set(areas))}|{hip.transf}|{hip.agreg}|{hip.op}".encode()
        ).hexdigest()[:8],
    }


# ═══════════════════ 2-3. MUTAÇÃO E COMBINAÇÃO ══════════════════════════════

class MotorEvolutivo:
    """Sobreviventes e 'quase' geram descendência com variação controlada."""
    def __init__(self, rng):
        self.rng = rng
        self.mutacoes = 0
        self.combinacoes = 0

    def mutar(self, pai_dict):
        """Muta UM gene por vez — mutação pontual, rastreável."""
        prims = list(pai_dict["prims"])
        transf = pai_dict["transf"]; agreg = pai_dict["agreg"]; op = pai_dict.get("op", "solo")
        gene = self.rng.choice(["prim", "transf", "agreg", "op"])
        if gene == "prim":
            i = int(self.rng.integers(0, len(prims)))
            prims[i] = str(self.rng.choice(list(PRIMITIVAS)))
        elif gene == "transf":
            transf = str(self.rng.choice([t for t in TRANSFORMACOES if t != transf]))
        elif gene == "agreg":
            agreg = str(self.rng.choice([a for a in AGREGADORES if a != agreg]))
        else:
            op = "hibrido" if op != "hibrido" and len(prims) > 1 else "solo"
        self.mutacoes += 1
        return Hipotese(prims, transf, agreg, autor="mutacao",
                        pais=[pai_dict["id"]], op=op)

    def combinar(self, a, b):
        """Cruzamento: pega primitiva de um, transformação/agregador do outro."""
        prims = [a["prims"][0], b["prims"][0]] if b["prims"] else a["prims"]
        prims = list(dict.fromkeys(prims))[:2]
        if len(prims) < 2:
            prims = [prims[0], str(self.rng.choice(list(PRIMITIVAS)))]
        self.combinacoes += 1
        return Hipotese(prims,
                        a["transf"] if self.rng.random() < 0.5 else b["transf"],
                        b["agreg"] if self.rng.random() < 0.5 else a["agreg"],
                        autor="combinacao", pais=[a["id"], b["id"]], op="hibrido")


# ═══════════════════ 4-5. DETECTOR DE BURACOS + CURIOSIDADE ═════════════════

class DetectorBuracos:
    """
    Responde: o que ainda NÃO foi testado?
    Gera pressão para explorar regiões esquecidas do espaço.
    """
    def __init__(self, mem):
        self.mem = mem
        self.testadas = self._carregar_combinacoes()

    def _carregar_combinacoes(self):
        """Lê a memória e mapeia quais combinações de genes já foram vistas."""
        vistos = Counter()
        if not os.path.isfile(MEM_HIP): return vistos
        with open(MEM_HIP, encoding="utf-8") as f:
            for linha in f:
                try:
                    d = json.loads(linha)
                    areas = []
                    for p in d.get("prims", []):
                        for a, ps in AREAS.items():
                            if p in ps: areas.append(a); break
                    k = (
                        "+".join(sorted(set(areas))),
                        d.get("transf", "?"),
                        d.get("agreg", "?"),
                    )
                    vistos[k] += 1
                except Exception: pass
        return vistos

    def espaco_total(self):
        """Todas as combinações possíveis de (área(s), transformação, agregador)."""
        combos = set()
        areas1 = list(AREAS)
        for a in areas1:
            for t in TRANSFORMACOES:
                for g in AGREGADORES: combos.add((a, t, g))
        for a1, a2 in itertools.combinations(areas1, 2):
            k = "+".join(sorted([a1, a2]))
            for t in TRANSFORMACOES:
                for g in AGREGADORES: combos.add((k, t, g))
        return combos

    def buracos(self, top=25):
        """Regiões NUNCA visitadas, ordenadas por prioridade."""
        todos = self.espaco_total()
        nunca = [c for c in todos if c not in self.testadas]
        # prioriza regiões com áreas pouco exploradas
        uso_area = Counter()
        for (a, t, g), n in self.testadas.items():
            for x in a.split("+"): uso_area[x] += n
        def prioridade(c):
            a, t, g = c
            return sum(uso_area.get(x, 0) for x in a.split("+"))
        nunca.sort(key=prioridade)
        return nunca, len(todos), len(self.testadas)

    def cobertura(self):
        todos = self.espaco_total()
        # min(1.0) porque outros módulos (M3) geram genes fora deste espaço
        return min(1.0, len(self.testadas) / len(todos)) if todos else 0.0

    def gerar_hipotese_curiosa(self, rng):
        """Cria uma hipótese na região MENOS explorada — motor de curiosidade."""
        nunca, _, _ = self.buracos()
        if not nunca: return None
        areas_str, t, g = nunca[int(rng.integers(0, min(len(nunca), 50)))]
        areas = areas_str.split("+")
        prims = []
        for a in areas:
            if a in AREAS and AREAS[a]:
                prims.append(str(rng.choice(AREAS[a])))
        if not prims: return None
        return Hipotese(prims, t, g, autor=f"curiosidade[{areas_str}]",
                        op="hibrido" if len(prims) > 1 else "solo")


# ═══════════════════ 6. FASES EVOLUTIVAS ════════════════════════════════════

FASES = ["exploracao", "selecao", "mutacao", "combinacao", "especializacao"]

# ── TRAVA ANTI-VIÉS (recomendação do GPT, implementada como regra dura) ──
# Sem isso, a primeira sobrevivente vira um funil: o sistema gera milhares de
# variações dela e deixa de explorar o resto do espaço.
PROP_EXPLORACAO = 0.70      # 70% do orçamento SEMPRE em território novo
PROP_APROFUNDA  = 0.30      # 30% no que parece promissor
MIN_PARA_META   = 500       # meta-aprendizado só influencia a partir daqui
MIN_SOBREVIVENTES_META = 5  # e só com >=5 sobreviventes (1 não é padrão)


def meta_confiavel(mem):
    """
    O meta-aprendizado só pode enviesar a geração quando há base estatística.
    Com 1 sobrevivente em 151 testes, privilegiar o gene dela é ruído, não sinal.
    """
    return mem.total >= MIN_PARA_META and len(mem.vivas) >= MIN_SOBREVIVENTES_META


class Geracao:
    """Uma geração completa passa pelas 5 fases."""
    def __init__(self, amb, mem, rng, n_ctrl=30):
        self.amb = amb; self.mem = mem; self.rng = rng
        self.esp = {a: Especialista(a, rng) for a in AREAS}
        self.hib = Hibridizador(rng)
        self.evo = MotorEvolutivo(rng)
        self.det = DetectorBuracos(mem)
        self.ref = MotorRefutacao(amb, rng, n_ctrl)

    def _testar(self, h, stats):
        if h is None: return
        if self.mem.conhece(h.id):
            stats["repetidas"] += 1; return
        res = self.ref.refutar(h)
        res["dna"] = dna_de(h)
        self.mem.registrar(h, res)
        arquivar(h, res)
        stats["testadas"] += 1
        if res.get("morta"):
            stats["mortas"] += 1
            z = abs(res.get("z_aleatorio", 0))
            if z >= 1.5: stats["quase"].append({**h.dict(), **res})
        else:
            stats["vivas"] += 1
            stats["novas_vivas"].append({**h.dict(), **res})
            print(f"      ★ SOBREVIVEU [{h.autor}]: {h.nome}  z={res.get('z_aleatorio',0):+.2f}")

    def rodar(self, n_por_fase=14):
        stats = {"testadas": 0, "mortas": 0, "vivas": 0, "repetidas": 0,
                 "quase": [], "novas_vivas": [], "por_fase": Counter()}
        # ORÇAMENTO com trava 70/30 — território novo nunca cai abaixo de 70%
        total_orc = n_por_fase * 5
        orc_explora = int(total_orc * PROP_EXPLORACAO)
        orc_aprofunda = total_orc - orc_explora
        n_esp = max(orc_explora // 3, 2)      # especialistas
        n_hib = max(orc_explora // 3, 2)      # híbridos
        n_cur = orc_explora - n_esp - n_hib   # curiosidade (buracos)
        n_mut = max(orc_aprofunda // 2, 1)
        n_comb = orc_aprofunda - n_mut

        # ═══ 70% TERRITÓRIO NOVO ═══
        # FASE 1 — EXPLORAÇÃO: especialistas isolados
        for _ in range(n_esp):
            a = str(self.rng.choice(list(AREAS)))
            self._testar(self.esp[a].gerar(), stats)
            stats["por_fase"]["exploracao"] += 1
        # FASE 1b — HIBRIDIZAÇÃO: cruza áreas diferentes
        for _ in range(n_hib):
            self._testar(self.hib.gerar(self.esp), stats)
            stats["por_fase"]["hibridizacao"] += 1
        # FASE 2 — CURIOSIDADE: vai direto nos buracos do espaço
        for _ in range(n_cur):
            self._testar(self.det.gerar_hipotese_curiosa(self.rng), stats)
            stats["por_fase"]["curiosidade"] += 1

        # ═══ 30% APROFUNDAMENTO ═══
        # base inclui 'quase' para não depender só de sobreviventes
        base = self.mem.vivas + self.mem.quase[-80:]
        if base:
            for _ in range(n_mut):
                pai = base[int(self.rng.integers(0, len(base)))]
                self._testar(self.evo.mutar(pai), stats)
                stats["por_fase"]["mutacao"] += 1
        if len(base) >= 2:
            for _ in range(n_comb):
                i, j = self.rng.choice(len(base), 2, replace=False)
                self._testar(self.evo.combinar(base[i], base[j]), stats)
                stats["por_fase"]["combinacao"] += 1

        # FASE 5 — ESPECIALIZAÇÃO (com TRAVA ANTI-FUNIL)
        # Só aprofunda se houver base estatística. Com poucas sobreviventes,
        # aprofundar vira exploração de uma região que pode ser ruído.
        if meta_confiavel(self.mem):
            candidatos = sorted(self.mem.vivas,
                                key=lambda d: -abs(d.get("z_aleatorio", 0)))[:5]
            for _ in range(n_por_fase//2):
                alvo = candidatos[int(self.rng.integers(0, len(candidatos)))]
                self._testar(self.evo.mutar(alvo), stats)
                stats["por_fase"]["especializacao"] += 1
        else:
            # sem base confiável: o orçamento vai para CURIOSIDADE (território novo)
            for _ in range(n_por_fase//2):
                self._testar(self.det.gerar_hipotese_curiosa(self.rng), stats)
                stats["por_fase"]["curiosidade_extra"] += 1

        return stats


# ═══════════════════ 8-9. RESUMO E SATURAÇÃO ════════════════════════════════

def resumo_geracao(n, stats, mem, det, dur=0.0):
    cob = det.cobertura()
    r = {
        "geracao": n,
        "quando": datetime.now().isoformat(),
        "testadas": stats["testadas"],
        "mortas": stats["mortas"],
        "vivas": stats["vivas"],
        "repetidas": stats["repetidas"],
        "por_fase": dict(stats["por_fase"]),
        "memoria_total": mem.total,
        "sobreviventes_total": len(mem.vivas),
        "cobertura_espaco": round(cob, 5),
        "taxa_repeticao": round(stats["repetidas"] / max(stats["testadas"] + stats["repetidas"], 1), 4),
    }
    os.makedirs(MEM_DIR, exist_ok=True)
    with open(MEM_GER, "a", encoding="utf-8") as f:
        f.write(json.dumps(r, ensure_ascii=False, default=_js) + "\n")
    return r


def saturou(resumos, janela=5):
    """
    Critério de parada HONESTO: não é limite arbitrário.
    Satura quando: taxa de repetição alta E sem sobreviventes novos E
    cobertura do espaço praticamente parada.
    """
    if len(resumos) < janela: return False, ""
    ult = resumos[-janela:]
    rep = np.mean([r["taxa_repeticao"] for r in ult])
    novas = sum(r["vivas"] for r in ult)
    dcob = ult[-1]["cobertura_espaco"] - ult[0]["cobertura_espaco"]
    if rep > 0.7 and novas == 0 and dcob < 0.005:
        return True, (f"saturado: {100*rep:.0f}% de repetição, 0 sobreviventes "
                      f"em {janela} gerações, cobertura +{100*dcob:.2f}%")
    return False, ""


# ═══════════════════ 10. CIENTISTA vs APOSTADOR ═════════════════════════════

class Apostador:
    """
    Cérebro SEPARADO. Só entra em ação quando o Cientista entrega
    hipóteses sobreviventes. Nunca influencia a descoberta.
    """
    def __init__(self, amb): self.amb = amb

    def gerar_chute(self, vivas, k=6):
        if not vivas:
            return None, "nenhuma hipótese sobreviveu — sem base para apostar"
        # usa as sobreviventes para pontuar dezenas
        score = np.zeros(61)
        ult = self.amb.concs[-100:]
        for d in vivas:
            w = min(abs(d.get("z_aleatorio", 0)) / 3.0, 1.0)
            for p in d.get("prims", []):
                if p not in PRIMITIVAS: continue
                # dezenas que mais contribuem para a primitiva nos últimos concursos
                contrib = Counter()
                for c in ult:
                    v = self.amb.reais[c]
                    try:
                        base = PRIMITIVAS[p](v)
                        for x in v:
                            v2 = set(v) - {x}
                            if len(v2) == 5:
                                v2.add(x % 60 + 1)
                                contrib[x] += abs(base - PRIMITIVAS[p](v2))
                    except Exception: pass
                if contrib:
                    mx = max(contrib.values()) or 1
                    for x, val in contrib.items(): score[x] += w * val / mx
        if score[1:].std() == 0:
            return None, "hipóteses não discriminam dezenas"
        ordem = sorted(range(1, 61), key=lambda d: -score[d])
        return sorted(ordem[:k]), f"baseado em {len(vivas)} hipóteses sobreviventes"


# ═══════════════════ RELATÓRIO ══════════════════════════════════════════════

def relatorio(mem, det, amb, resumos):
    wb = openpyxl.Workbook()
    HF = Font(bold=True, color="FFFFFF"); HFIL = PatternFill("solid", fgColor="1A3A5C")
    OK = PatternFill("solid", fgColor="D4EDDA"); GOR = PatternFill("solid", fgColor="FFE066")
    BAD = PatternFill("solid", fgColor="F8D7DA"); AL = Alignment(horizontal="center")
    def cab(ws, cols):
        ws.append(cols)
        for c in ws[1]: c.font = HF; c.fill = HFIL; c.alignment = AL

    ws = wb.active; ws.title = "RESUMO_GERACOES"
    cab(ws, ["geracao", "testadas", "mortas", "vivas", "repetidas",
             "memoria_total", "sobreviventes", "cobertura_%", "repeticao_%"])
    for r in resumos:
        ws.append([r["geracao"], r["testadas"], r["mortas"], r["vivas"],
                   r["repetidas"], r["memoria_total"], r["sobreviventes_total"],
                   round(100*r["cobertura_espaco"], 3), round(100*r["taxa_repeticao"], 1)])
    for col, w in zip("ABCDEFGHI", [10, 11, 10, 9, 11, 14, 14, 12, 12]):
        ws.column_dimensions[col].width = w

    ws2 = wb.create_sheet("SOBREVIVENTES")
    cab(ws2, ["id", "nome", "autor", "areas", "transf", "agreg", "op",
              "z_aleat", "p_value", "z_teste", "z_embaralhado", "pais"])
    for d in sorted(mem.vivas, key=lambda x: -abs(x.get("z_aleatorio", 0))):
        dna = d.get("dna", {})
        ws2.append([d["id"], d["nome"], d["autor"], dna.get("areas", ""),
                    d.get("transf", ""), d.get("agreg", ""), d.get("op", ""),
                    round(d.get("z_aleatorio", 0), 3), round(d.get("p_value", 1), 5),
                    round(d.get("z_teste", 0), 3), round(d.get("z_embaralhado", 0), 3),
                    ",".join(d.get("pais", []))])
        for c in range(1, 13): ws2.cell(ws2.max_row, c).fill = OK
    for col, w in zip("ABCDEFGHIJKL", [13, 36, 20, 20, 11, 11, 10, 9, 10, 9, 13, 26]):
        ws2.column_dimensions[col].width = w

    ws3 = wb.create_sheet("BURACOS_NAO_TESTADOS")
    nunca, total, testadas = det.buracos()
    cab(ws3, ["areas", "transformacao", "agregador", "prioridade"])
    for i, (a, t, g) in enumerate(nunca[:300], 1):
        ws3.append([a, t, g, i])
        for c in range(1, 5): ws3.cell(ws3.max_row, c).fill = GOR
    ws3.append([])
    ws3.append([f"Espaço total: {total} combinações de genes"])
    ws3.append([f"Já testadas: {testadas} ({100*testadas/max(total,1):.2f}%)"])
    ws3.append([f"Nunca testadas: {len(nunca)}"])
    for col, w in zip("ABCD", [26, 16, 14, 12]): ws3.column_dimensions[col].width = w

    ws4 = wb.create_sheet("DNA_META_APRENDIZADO")
    cab(ws4, ["dimensao", "valor", "n"])
    todos = []
    if os.path.isfile(MEM_HIP):
        with open(MEM_HIP, encoding="utf-8") as f:
            for l in f:
                try: todos.append(json.loads(l))
                except Exception: pass
    vivos = [d for d in todos if not d.get("morta")]
    quase = [d for d in todos if d.get("morta") and abs(d.get("z_aleatorio", 0)) >= 1.5]
    base = vivos if vivos else quase
    for dim, key in [("transformação", "transf"), ("agregador", "agreg"),
                     ("autor/área", "autor"), ("operação", "op")]:
        for val, n in Counter(d.get(key, "?") for d in base).most_common(5):
            ws4.append([dim, val, n])
    ws4.append([])
    ws4.append(["base do meta-aprendizado", "sobreviventes" if vivos else "quase (1.5<=z<2)", len(base)])
    for col, w in zip("ABC", [24, 30, 10]): ws4.column_dimensions[col].width = w

    ws5 = wb.create_sheet("FONTES_DE_DADOS")
    cab(ws5, ["fonte", "detalhe"])
    for f in amb.resumo_fontes(): ws5.append(["ingerida", f])
    ws5.append(["concursos", f"{len(amb.concs)}"])
    ws5.append(["técnicas", f"{len(amb.tecnicas)}"])
    ws5.append(["pools v1-v9", f"{len(amb.pools)}"])
    ws5.append(["astro", f"{len(amb.astro)} concursos"])
    for col, w in zip("AB", [18, 60]): ws5.column_dimensions[col].width = w

    ws6 = wb.create_sheet("POR_QUE_MORREM")
    cab(ws6, ["motivo", "quantas", "%"])
    for m, n in mem.mortas_por_motivo.most_common():
        ws6.append([m, n, round(100*n/max(mem.total, 1), 2)])
        for c in range(1, 4): ws6.cell(ws6.max_row, c).fill = BAD
    for col, w in zip("ABC", [46, 12, 10]): ws6.column_dimensions[col].width = w

    wb.save(os.path.join(RAIZ, "Resultado", "arch_relatorios", "ARCH_MODULO2_RELATORIO.xlsx"))


# ═══════════════════ PRINCIPAL ══════════════════════════════════════════════

def carregar_resumos():
    out = []
    if os.path.isfile(MEM_GER):
        with open(MEM_GER, encoding="utf-8") as f:
            for l in f:
                try: out.append(json.loads(l))
                except Exception: pass
    return out


def main():
    geracoes = 1; n_fase = 14; ate_saturar = False
    for i, a in enumerate(sys.argv):
        if a == "--geracoes" and i+1 < len(sys.argv): geracoes = int(sys.argv[i+1])
        if a == "--por-fase" and i+1 < len(sys.argv): n_fase = int(sys.argv[i+1])
        if a == "--ate-saturar": ate_saturar = True; geracoes = 10**6

    if "--buracos" in sys.argv:
        mem = Memoria(); det = DetectorBuracos(mem)
        nunca, total, testadas = det.buracos()
        print(f"\nDETECTOR DE BURACOS")
        print(f"  Espaço de genes: {total} combinações")
        print(f"  Já testadas:     {testadas} ({100*testadas/max(total,1):.2f}%)")
        print(f"  NUNCA testadas:  {len(nunca)}")
        print(f"\n  20 regiões mais esquecidas (prioridade de exploração):")
        for a, t, g in nunca[:20]:
            print(f"    {a:<24} {t:<12} {g}")
        return

    if "--resumo" in sys.argv:
        rs = carregar_resumos()
        if not rs: print("Sem gerações registradas ainda."); return
        print(f"\nRESUMO DE {len(rs)} GERAÇÕES")
        print(f"  {'ger':>4} {'testadas':>9} {'vivas':>6} {'repet%':>7} {'cobertura%':>11}")
        for r in rs[-20:]:
            print(f"  {r['geracao']:>4} {r['testadas']:>9} {r['vivas']:>6} "
                  f"{100*r['taxa_repeticao']:>6.1f}% {100*r['cobertura_espaco']:>10.3f}%")
        print(f"\n  Memória total: {rs[-1]['memoria_total']} hipóteses")
        print(f"  Sobreviventes: {rs[-1]['sobreviventes_total']}")
        return

    print("\n" + "="*78)
    print("  ARCH-HYPOTHESIS — MÓDULO 2: Ecossistema Evolutivo")
    print("="*78 + "\n")

    amb = AmbienteCompleto()
    print("[INGESTÃO TOTAL DOS DADOS DO PROJETO]")
    for f in amb.resumo_fontes(): print(f"    ✓ {f}")
    print(f"    ✓ base: {len(amb.concs)} concursos\n")

    mem = Memoria()
    rng = np.random.default_rng(int(datetime.now().timestamp()) % 10**6)
    det = DetectorBuracos(mem)
    nunca, total_esp, testadas_esp = det.buracos()
    print(f"[ESPAÇO] {total_esp} combinações de genes | "
          f"{testadas_esp} testadas ({100*det.cobertura():.2f}%)")
    print(f"[MEMÓRIA] {mem.total} hipóteses | {len(mem.vivas)} vivas | "
          f"{len(mem.quase)} quase")
    print(f"[FASES] exploração → curiosidade → mutação → combinação → especialização\n")

    resumos = carregar_resumos()
    g0 = resumos[-1]["geracao"] if resumos else 0

    for g in range(g0+1, g0+geracoes+1):
        ger = Geracao(amb, mem, rng)
        ger.det = det
        print(f"  ── geração {g} ──")
        st = ger.rodar(n_fase)
        r = resumo_geracao(g, st, mem, det)
        resumos.append(r)
        print(f"     testadas {st['testadas']} | mortas {st['mortas']} | "
              f"vivas {st['vivas']} | repetidas {st['repetidas']} | "
              f"cobertura {100*r['cobertura_espaco']:.2f}%")
        det = DetectorBuracos(mem)   # recalcula buracos
        sat, msg = saturou(resumos)
        if sat:
            print(f"\n  [PARADA] {msg}")
            break

    print(f"\n" + "="*78)
    print(f"  ESTADO FINAL")
    print("="*78)
    print(f"  Memória: {mem.total} hipóteses | {len(mem.vivas)} sobreviventes")
    print(f"  Cobertura do espaço de genes: {100*det.cobertura():.2f}%")
    nunca, tot, tst = det.buracos()
    print(f"  Regiões nunca testadas: {len(nunca)} de {tot}")

    print(f"\n  Por que morrem:")
    for m, n in mem.mortas_por_motivo.most_common(6):
        print(f"    {n:>6}x  {m}")

    # CIENTISTA entrega ao APOSTADOR (cérebros separados)
    print(f"\n  ── CIENTISTA → APOSTADOR ──")
    ap = Apostador(amb)
    chute, motivo = ap.gerar_chute(mem.vivas)
    prox = amb.concs[-1] + 1
    if chute:
        print(f"  Chute para c{prox}: {' '.join(f'{x:02d}' for x in chute)}")
        print(f"  ({motivo})")
    else:
        print(f"  Sem chute: {motivo}")

    relatorio(mem, det, amb, resumos)
    print(f"\n[OK] ARCH_MODULO2_RELATORIO.xlsx")
    print(f"     arch_memoria/hipoteses.jsonl + geracoes.jsonl")
    print(f"     Rode de novo: continua de onde parou, nunca repete.")
    print("="*78 + "\n")


if __name__ == "__main__":
    main()
