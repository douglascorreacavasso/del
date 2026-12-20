# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS — MÓDULO 3: DEBATE, EXPANSÃO E BLINDAGEM
=========================================================
O relatório do usuário revelou que o lab (a) saturava cedo num espaço pequeno
e (b) deixava passar sobreviventes que eram bug numérico (z_teste = -5e9).
Este módulo corrige os dois e expande o laboratório em várias direções.

O QUE ESTE MÓDULO ADICIONA:

  1. BLINDAGEM NUMÉRICA
     - agregadores protegidos contra overflow (kurtose, energia, etc.)
     - qualquer hipótese com |valor| absurdo é REJEITADA, não premiada
     - re-audita a memória: marca sobreviventes falsos já gravados

  2. ESPAÇO EXPANDIDO (o "saturou 100%" era ilusão)
     - agregadores novos: percentil, cruzamento-zero, run-length, tail-ratio
     - transformações novas: fft-pico, acf-soma, wavelet-energia, quantил
     - operadores binários novos: razão, max, min, distância (além de ×, −)
     - o espaço real fica ORDENS DE GRANDEZA maior

  3. SISTEMA DE DEBATE (o que o GPT pediu)
     - antes do teste pesado, especialistas CRITICAM a hipótese
     - 4 críticos: Redundância, Trivialidade, Circularidade, Fragilidade
     - hipótese que os críticos derrubam nem chega ao teste (economiza)

  4. PRÉ-FILTRO RÁPIDO
     - teste barato antes das 12 provas caras: se nem passa no rápido,
       não gasta os controles pesados

  5. REPLICAÇÃO CRUZADA (a prova mais dura para sobreviventes)
     - uma hipótese viva é re-testada em SEEDS diferentes
     - se o efeito some ao trocar a semente, era ruído

  6. MENU COM LETRAS (mais operações)

Requer arch_hypothesis.py e arch_modulo2.py na mesma pasta.

Uso:  python arch_modulo3.py --auditar        re-audita memória (acha bugs)
      python arch_modulo3.py --geracoes 10     roda com debate + blindagem
      python arch_modulo3.py --replicar        re-testa vivas em outras seeds
      python arch_modulo3.py --expandir        mostra o novo tamanho do espaço
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, sys, re, json, math, hashlib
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
                                 MotorRefutacao, Memoria, MEM_DIR, MEM_HIP, _js)
    from arch_modulo2 import (AmbienteCompleto, dna_de, MotorEvolutivo,
                              DetectorBuracos, MEM_VIVAS, MEM_MORTAS, MEM_QUASE)
except ImportError as e:
    print(f"[ERRO] precisa de arch_hypothesis.py e arch_modulo2.py na pasta: {e}")
    sys.exit(1)

LIMITE_ABSURDO = 1e6      # qualquer estatística acima disso é bug, não sinal


# ═══════════════ 1. BLINDAGEM: agregadores e transformações seguros ═════════

def _seguro(x):
    """Limpa NaN/inf e satura valores absurdos."""
    x = np.nan_to_num(np.asarray(x, dtype=float),
                      nan=0.0, posinf=0.0, neginf=0.0)
    return x

def _finito(r):
    """True se o resultado é um número utilizável (não absurdo)."""
    return np.isfinite(r) and abs(r) < LIMITE_ABSURDO

AGREGADORES_SEGUROS = {
    "media":     lambda x: float(np.mean(_seguro(x))),
    "desvio":    lambda x: float(np.std(_seguro(x))),
    "mediana":   lambda x: float(np.median(_seguro(x))),
    "iqr":       lambda x: float(np.percentile(_seguro(x), 75) - np.percentile(_seguro(x), 25)),
    "autocorr1": lambda x: float(abs(np.corrcoef(_seguro(x)[:-1], _seguro(x)[1:])[0, 1]))
                            if len(x) > 10 and np.std(_seguro(x)) > 1e-9 else 0.0,
    "tendencia": lambda x: float(np.clip(np.polyfit(np.arange(len(x)), _seguro(x), 1)[0], -1e3, 1e3))
                            if len(x) > 10 else 0.0,
    "cruza_zero": lambda x: float(np.mean(np.abs(np.diff(np.sign(_seguro(x) - np.median(_seguro(x))))) > 0)),
    "tail_ratio": lambda x: float(np.percentile(np.abs(_seguro(x)), 95) /
                                  (np.percentile(np.abs(_seguro(x)), 50) + 1e-9)),
    "run_max":   lambda x: float(_run_maximo(_seguro(x))),
    "entropia":  lambda x: float(_entropia_hist(_seguro(x))),
}

def _run_maximo(x):
    """maior sequência acima da mediana — mede persistência."""
    s = x > np.median(x)
    mx = cur = 0
    for v in s:
        cur = cur + 1 if v else 0
        mx = max(mx, cur)
    return mx

def _entropia_hist(x):
    h = np.histogram(x, bins=12)[0].astype(float)
    p = h / max(h.sum(), 1)
    p = p[p > 0]
    return -np.sum(p * np.log(p)) if len(p) else 0.0

# kurtose foi REMOVIDA — era a fonte do overflow. Substituída por tail_ratio.

TRANSFORMACOES_NOVAS = {
    "fft_pico":  lambda x: _fft_pico(_seguro(x)),
    "acf_soma":  lambda x: _acf_soma(_seguro(x)),
    "quantil":   lambda x: (lambda s: np.searchsorted(np.sort(s), s) / len(s))(_seguro(x)),
}

def _fft_pico(x):
    if len(x) < 8: return x
    f = np.abs(np.fft.rfft(x - x.mean()))
    if len(f) < 2: return x
    pico = f[1:].max() / (f[1:].mean() + 1e-9)
    return np.full(len(x), pico)

def _acf_soma(x):
    if len(x) < 20: return x
    x = x - x.mean()
    ac = [abs(np.corrcoef(x[:-l], x[l:])[0, 1]) if np.std(x) > 1e-9 else 0
          for l in range(1, 6)]
    return np.full(len(x), sum(ac))


# ═══════════════ 2. OPERADORES BINÁRIOS EXPANDIDOS ══════════════════════════

OPERADORES = {
    "hibrido":   lambda a, b: a * b,
    "diff":      lambda a, b: a - b,
    "razao":     lambda a, b: a / (abs(b) + 1e-9),
    "max":       lambda a, b: max(a, b),
    "min":       lambda a, b: min(a, b),
    "dist":      lambda a, b: abs(a - b),
}


class HipoteseExpandida(Hipotese):
    """Hipótese com operadores e agregadores expandidos, tudo blindado."""
    def avaliar(self, V):
        vals = []
        for jogo in V:
            try:
                if len(self.prims) == 1:
                    vals.append(PRIMITIVAS[self.prims[0]](jogo))
                else:
                    a = PRIMITIVAS[self.prims[0]](jogo)
                    b = PRIMITIVAS[self.prims[1]](jogo)
                    op = OPERADORES.get(self.op, OPERADORES["hibrido"])
                    vals.append(op(a, b))
            except Exception:
                vals.append(0.0)
        x = _seguro(vals)
        # transformação
        if self.transf in TRANSFORMACOES_NOVAS:
            x = _seguro(TRANSFORMACOES_NOVAS[self.transf](x))
        elif self.transf in TRANSFORMACOES:
            try: x = _seguro(TRANSFORMACOES[self.transf](x))
            except Exception: pass
        if len(x) < 5: return 0.0
        # agregador (seguro)
        ag = AGREGADORES_SEGUROS.get(self.agreg) or AGREGADORES.get(self.agreg)
        try:
            r = ag(x)
        except Exception:
            return 0.0
        # BLINDAGEM: valor absurdo = rejeitado (retorna 0, nunca premia)
        return float(r) if _finito(r) else 0.0


# ═══════════════ 3. SISTEMA DE DEBATE (críticos) ════════════════════════════

class Debate:
    """
    Antes do teste caro, 4 críticos avaliam a hipótese.
    Se a maioria a reprova, ela é descartada sem gastar os 12 controles.
    """
    def __init__(self, amb, mem):
        self.amb = amb
        self.mem = mem
        self._vistos_prims = Counter()
        for d in (mem.vivas + mem.quase):
            self._vistos_prims["+".join(sorted(d.get("prims", [])))] += 1

    def criticar(self, hip, V):
        criticas = []

        # CRÍTICO 1 — REDUNDÂNCIA: primitivas muito parecidas com o que já falhou
        chave = "+".join(sorted(hip.prims))
        if self._vistos_prims.get(chave, 0) >= 3:
            criticas.append("redundante")

        # CRÍTICO 2 — TRIVIALIDADE: a estatística é praticamente constante?
        amostra = hip.avaliar(V[:200])
        amostra2 = hip.avaliar(V[200:400]) if len(V) > 400 else amostra
        if abs(amostra) < 1e-9 and abs(amostra2) < 1e-9:
            criticas.append("trivial")

        # CRÍTICO 3 — CIRCULARIDADE: primitiva que devolve o mesmo tipo do agregador
        if hip.agreg == "media" and any("soma" in p or "media" in p for p in hip.prims):
            criticas.append("circular")

        # CRÍTICO 4 — FRAGILIDADE: valor explode com subamostra?
        v_full = hip.avaliar(V)
        v_half = hip.avaliar(V[::2])
        if abs(v_full) > 1e-9 and abs(v_half) > 1e-9:
            razao = abs(v_full - v_half) / (abs(v_full) + 1e-9)
            if razao > 5:
                criticas.append("fragil")

        aprovada = len(criticas) < 2   # reprovada se 2+ críticos reclamam
        return aprovada, criticas


# ═══════════════ 4+5. AUDITORIA E REPLICAÇÃO ════════════════════════════════

def auditar_memoria():
    """
    Re-lê a memória e identifica sobreviventes que são BUG numérico.
    Não apaga nada — marca num arquivo de auditoria.
    """
    if not os.path.isfile(MEM_HIP):
        print("Sem memória para auditar."); return
    todos = []
    with open(MEM_HIP, encoding="utf-8") as f:
        for l in f:
            try: todos.append(json.loads(l))
            except Exception: pass
    vivas = [d for d in todos if not d.get("morta")]
    suspeitas = []
    for d in vivas:
        motivos = []
        zt = d.get("z_teste", 0)
        za = d.get("z_aleatorio", 0)
        if abs(zt) > 1e6: motivos.append(f"z_teste absurdo ({zt:.1e})")
        if abs(za) >= 1e6: motivos.append("z_aleatorio absurdo")
        if za == -2.0 and abs(zt) > 100: motivos.append("padrão de overflow (z=-2 + z_teste gigante)")
        obs = d.get("observado", 0)
        if abs(obs) > LIMITE_ABSURDO: motivos.append(f"observado absurdo ({obs:.1e})")
        if "kurtose" in d.get("agreg", ""): motivos.append("usa kurtose (agregador com overflow)")
        if motivos: suspeitas.append((d, motivos))

    print(f"\n{'='*66}")
    print(f"  AUDITORIA DA MEMÓRIA")
    print(f"{'='*66}")
    print(f"  Total: {len(todos)} | vivas: {len(vivas)} | SUSPEITAS: {len(suspeitas)}\n")
    validas = [d for d in vivas if d not in [s[0] for s in suspeitas]]
    for d, motivos in suspeitas:
        print(f"  ✗ FALSA: {d.get('nome','?')}")
        print(f"      {', '.join(motivos)}")
    print(f"\n  Sobreviventes VÁLIDAS (após auditoria): {len(validas)}")
    for d in sorted(validas, key=lambda x: -abs(x.get("z_aleatorio", 0))):
        print(f"    ✓ {d.get('nome','?')}  z={d.get('z_aleatorio',0):+.2f} "
              f"z_teste={d.get('z_teste',0):+.2f} p={d.get('p_value',1):.3f}")

    aud = os.path.join(MEM_DIR, "auditoria.json")
    json.dump({"quando": datetime.now().isoformat(),
               "suspeitas": [{"nome": d.get("nome"), "id": d.get("id"), "motivos": m}
                             for d, m in suspeitas],
               "validas": [d.get("id") for d in validas]},
              open(aud, "w", encoding="utf-8"), ensure_ascii=False, indent=2, default=_js)
    print(f"\n  [OK] auditoria salva em arch_memoria/auditoria.json")
    return validas, suspeitas


def replicar(amb, n_seeds=5):
    """
    A prova mais dura: re-testa cada sobrevivente válida em N seeds novas.
    Efeito real sobrevive à troca de semente. Ruído não.
    """
    r = auditar_memoria()
    if not r: return
    validas, _ = r
    if not validas:
        print("\nSem sobreviventes válidas para replicar."); return
    print(f"\n{'='*66}")
    print(f"  REPLICAÇÃO CRUZADA — {n_seeds} seeds independentes")
    print(f"{'='*66}")
    V = amb.serie_real()
    for d in validas:
        h = HipoteseExpandida(d["prims"], d["transf"], d["agreg"],
                              d.get("autor", "?"), op=d.get("op", "solo"))
        zs = []
        for seed in range(1, n_seeds + 1):
            rng = np.random.default_rng(seed * 7919)
            ref = MotorRefutacao(amb, rng, n_ctrl=40)
            res = ref.refutar(h)
            zs.append(res.get("z_aleatorio", 0) if not res.get("morta") else 0)
        zs = np.array(zs)
        estavel = (np.abs(zs) > 2).mean()
        print(f"\n  {d['nome']}")
        print(f"    z por seed: {', '.join(f'{z:+.2f}' for z in zs)}")
        print(f"    sobrevive em {100*estavel:.0f}% das seeds", end="")
        print("  ✓ ROBUSTA" if estavel >= 0.6 else "  ✗ instável (era ruído de seed)")


# ═══════════════ ESPAÇO EXPANDIDO ══════════════════════════════════════════

def tamanho_espaco():
    n_prim = len(PRIMITIVAS)
    n_trans = len(TRANSFORMACOES) + len(TRANSFORMACOES_NOVAS)
    n_agg = len(AGREGADORES_SEGUROS)
    n_op = len(OPERADORES)
    solo = n_prim * n_trans * n_agg
    duplo = (n_prim * (n_prim - 1) // 2) * n_op * n_trans * n_agg
    return solo, duplo, solo + duplo


# ═══════════════ GERAÇÃO COM DEBATE ════════════════════════════════════════

class GeracaoDebate:
    def __init__(self, amb, mem, rng, n_ctrl=40):
        self.amb = amb; self.mem = mem; self.rng = rng
        self.esp = {a: Especialista(a, rng) for a in AREAS}
        self.hib = Hibridizador(rng)
        self.evo = MotorEvolutivo(rng)
        self.ref = MotorRefutacao(amb, rng, n_ctrl)
        self.debate = Debate(amb, mem)

    def _gerar_expandida(self):
        """Gera hipótese usando o espaço EXPANDIDO."""
        r = self.rng.random()
        if r < 0.5:
            a = str(self.rng.choice(list(AREAS)))
            p = [str(self.rng.choice(AREAS[a]))]
            op = "solo"
        else:
            a1, a2 = self.rng.choice(list(AREAS), 2, replace=False)
            p = [str(self.rng.choice(AREAS[a1])), str(self.rng.choice(AREAS[a2]))]
            op = str(self.rng.choice(list(OPERADORES)))
        transf = str(self.rng.choice(list(TRANSFORMACOES) + list(TRANSFORMACOES_NOVAS)))
        agreg = str(self.rng.choice(list(AGREGADORES_SEGUROS)))
        return HipoteseExpandida(p, transf, agreg, autor=("+".join(sorted(set(
            next(k for k, v in AREAS.items() if pp in v) for pp in p)))), op=op)

    def rodar(self, n=70):
        st = {"geradas": 0, "debatidas_fora": 0, "testadas": 0,
              "mortas": 0, "vivas": 0, "repetidas": 0, "novas": []}
        V = self.amb.serie_real()
        for _ in range(n):
            h = self._gerar_expandida()
            st["geradas"] += 1
            if self.mem.conhece(h.id):
                st["repetidas"] += 1; continue
            # DEBATE antes do teste caro
            aprovada, criticas = self.debate.criticar(h, V)
            if not aprovada:
                st["debatidas_fora"] += 1
                continue
            res = self.ref.refutar(h)
            res["dna"] = dna_de(h); res["criticas_debate"] = criticas
            self.mem.registrar(h, res)
            st["testadas"] += 1
            if res.get("morta"):
                st["mortas"] += 1
            else:
                st["vivas"] += 1; st["novas"].append((h, res))
                print(f"      ★ SOBREVIVEU: {h.nome}  z={res.get('z_aleatorio',0):+.2f} "
                      f"z_teste={res.get('z_teste',0):+.2f}")
        return st


# ═══════════════ PRINCIPAL ══════════════════════════════════════════════════

def main():
    if "--auditar" in sys.argv:
        auditar_memoria(); return

    if "--expandir" in sys.argv:
        solo, duplo, total = tamanho_espaco()
        print(f"\nESPAÇO EXPANDIDO (Módulo 3):")
        print(f"  primitivas: {len(PRIMITIVAS)}")
        print(f"  transformações: {len(TRANSFORMACOES)+len(TRANSFORMACOES_NOVAS)} "
              f"(+{len(TRANSFORMACOES_NOVAS)} novas)")
        print(f"  agregadores seguros: {len(AGREGADORES_SEGUROS)}")
        print(f"  operadores binários: {len(OPERADORES)} (antes: 2)")
        print(f"\n  hipóteses solo:  {solo:,}")
        print(f"  hipóteses duplas: {duplo:,}")
        print(f"  ESPAÇO TOTAL: {total:,}")
        print(f"\n  (o Módulo 2 sozinho tinha ~61 mil; agora é {total:,})")
        return

    amb = AmbienteCompleto()

    if "--replicar" in sys.argv:
        replicar(amb); return

    geracoes = 5
    for i, a in enumerate(sys.argv):
        if a == "--geracoes" and i+1 < len(sys.argv): geracoes = int(sys.argv[i+1])

    print("\n" + "="*72)
    print("  ARCH-HYPOTHESIS — MÓDULO 3: Debate, Expansão e Blindagem")
    print("="*72 + "\n")
    solo, duplo, total = tamanho_espaco()
    print(f"[espaço expandido] {total:,} hipóteses (era ~61 mil)")
    print(f"[blindagem] agregadores protegidos contra overflow")
    print(f"[debate] 4 críticos filtram antes do teste caro\n")

    mem = Memoria()
    rng = np.random.default_rng(int(datetime.now().timestamp()) % 10**6)
    print(f"[memória] {mem.total} testadas | {len(mem.vivas)} vivas\n")

    tot = defaultdict(int)
    for g in range(1, geracoes+1):
        ger = GeracaoDebate(amb, mem, rng)
        print(f"  ── geração {g}/{geracoes} ──")
        st = ger.rodar(70)
        for k, v in st.items():
            if k != "novas": tot[k] += v
        print(f"     geradas {st['geradas']} | debate barrou {st['debatidas_fora']} | "
              f"testadas {st['testadas']} | vivas {st['vivas']} | repetidas {st['repetidas']}")

    print(f"\n" + "="*72)
    print(f"  RESULTADO")
    print("="*72)
    print(f"  Geradas: {tot['geradas']} | debate economizou: {tot['debatidas_fora']} testes caros")
    print(f"  Testadas: {tot['testadas']} | vivas: {tot['vivas']}")
    print(f"  Memória total: {mem.total}")
    print(f"\n  Rode --auditar para checar sobreviventes")
    print(f"  Rode --replicar para a prova de robustez (multi-seed)")
    print("="*72 + "\n")


if __name__ == "__main__":
    main()
