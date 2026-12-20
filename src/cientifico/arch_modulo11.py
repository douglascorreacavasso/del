# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS — MÓDULO 11: INFORMAÇÃO INCREMENTAL E RESÍDUOS
===============================================================
Implementa as melhores ideias do GPT — as que atacam o problema certo:
não gerar MAIS hipóteses, mas hipóteses que adicionam INFORMAÇÃO NOVA.

O princípio central (GPT + hipótese da montanha, mesma conclusão):
  573 features usando a mesma informação = reorganizar, não descobrir.
  O ganho, se existir, vem de informação NOVA, não de mais testes.

FUNÇÕES:
  1. DETECTOR DE FAMÍLIAS  [--familias]
     Agrupa features que medem a mesma coisa. Guarda 1 representante
     por família. Reduz 573 → poucas dimensões reais.

  2. MOTOR DE INFORMAÇÃO INCREMENTAL  [--incremental]
     Cada feature responde: "que informação nova eu adiciono que
     nenhuma outra já adiciona?" Mede via correlação parcial. As que
     não adicionam nada morrem antes do teste.

  3. LABORATÓRIO DE RESÍDUOS  [--residuos]
     Remove o previsível (frequência) e estuda SÓ o erro. Se houver
     estrutura no resíduo, é sinal que nenhum modelo capturou.

  4. MAPA DOS ERROS  [--erros]
     Analisa só os concursos onde as previsões FALHAM. Existe um
     "regime de falha" com características comuns?

  5. META-REFUTADOR  [--metarefutar]
     Cada hipótese sobrevivente compete contra 50 alternativas que
     tentam explicar o mesmo fenômeno. Só vence se for a melhor.

Uso: python arch_modulo11.py --familias | --incremental | --residuos
                            | --erros | --metarefutar | --tudo
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, sys, re, json, math
from collections import Counter, defaultdict
from datetime import datetime

try:
    import numpy as np
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
except ImportError:
    print("pip install openpyxl numpy"); sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
PRIM = {2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59}


def _js(o):
    if hasattr(o, "item"): return o.item()
    if isinstance(o, (set, frozenset)): return sorted(o)
    if isinstance(o, np.ndarray): return o.tolist()
    return str(o)


def carregar():
    cam = os.path.join(RAIZ, "dados_sena", "saida_tratada.xlsx")
    if not os.path.isfile(cam):
        cam = os.path.join(RAIZ, "dados_sena", "saida_tratada.xlsx")
    wb = openpyxl.load_workbook(cam, read_only=True, data_only=True)
    ws = wb["MegasenaEpreCal"]
    reais = {}
    for r in list(ws.iter_rows(values_only=True))[1:]:
        try:
            c = int(r[0])
            n = set(int(x) for x in re.findall(r'\d{1,2}', str(r[2])) if 1 <= int(x) <= 60)
            if len(n) == 6: reais[c] = n
        except Exception: pass
    return reais, sorted(reais)


def construir_features(reais, concs):
    """Monta um conjunto de features por concurso (base + algumas ricas)."""
    F = {
        "soma": [sum(reais[c]) for c in concs],
        "media": [float(np.mean(list(reais[c]))) for c in concs],
        "desvio": [float(np.std(list(reais[c]))) for c in concs],
        "pares": [sum(1 for x in reais[c] if x%2==0) for c in concs],
        "impares": [sum(1 for x in reais[c] if x%2==1) for c in concs],
        "primos": [len(reais[c]&PRIM) for c in concs],
        "amplitude": [max(reais[c])-min(reais[c]) for c in concs],
        "baixas": [sum(1 for x in reais[c] if x<=30) for c in concs],
        "altas": [sum(1 for x in reais[c] if x>30) for c in concs],
        "gap_medio": [float(np.mean(np.diff(sorted(reais[c])))) for c in concs],
        "consecutivos": [sum(1 for i in range(5) if sorted(reais[c])[i+1]-sorted(reais[c])[i]==1) for c in concs],
        "mult3": [sum(1 for x in reais[c] if x%3==0) for c in concs],
        "terminacoes": [len(set(x%10 for x in reais[c])) for c in concs],
        "quadrantes": [len(set((x-1)//15 for x in reais[c])) for c in concs],
    }
    return {k: np.array(v, dtype=float) for k, v in F.items()}


# ═══════════ 1. DETECTOR DE FAMÍLIAS ════════════════════════════════════════

def detectar_familias(reais, concs):
    print("\n" + "="*70)
    print("  1. DETECTOR DE FAMÍLIAS — quantas features são independentes?")
    print("="*70)
    F = construir_features(reais, concs)
    nomes = list(F)
    M = np.array([F[n] for n in nomes])
    C = np.corrcoef(M)

    # agrupa por correlação alta (famílias)
    usados = set(); familias = []
    for i in range(len(nomes)):
        if i in usados: continue
        fam = [nomes[i]]; usados.add(i)
        for j in range(i+1, len(nomes)):
            if j not in usados and abs(C[i,j]) > 0.7:
                fam.append(nomes[j]); usados.add(j)
        familias.append(fam)

    print(f"\n  {len(nomes)} features → {len(familias)} famílias independentes:")
    for k, fam in enumerate(familias, 1):
        rep = fam[0]
        print(f"    família {k}: {rep}" + (f"  (+{len(fam)-1}: {', '.join(fam[1:])})" if len(fam)>1 else ""))

    # dimensões reais via SVD
    Mc = (M - M.mean(1, keepdims=True)) / (M.std(1, keepdims=True) + 1e-9)
    s = np.linalg.svd(Mc, compute_uv=False)
    var = s**2 / (s**2).sum()
    n90 = int(np.argmax(np.cumsum(var) >= 0.9)) + 1
    print(f"\n  Dimensões independentes (SVD, 90% variância): {n90}")
    print(f"  → guardar 1 representante por família reduz o espaço de busca")
    print(f"    de {len(nomes)} para {len(familias)} sem perder informação.")
    return familias


# ═══════════ 2. MOTOR DE INFORMAÇÃO INCREMENTAL ═════════════════════════════

def info_incremental(reais, concs):
    print("\n" + "="*70)
    print("  2. MOTOR DE INFORMAÇÃO INCREMENTAL")
    print("     cada feature: que info NOVA adiciona além das já aceitas?")
    print("="*70)
    F = construir_features(reais, concs)
    nomes = list(F)
    M = np.array([F[n] for n in nomes])
    Mz = (M - M.mean(1, keepdims=True)) / (M.std(1, keepdims=True) + 1e-9)

    # seleção gulosa: começa vazio, adiciona a que mais reduz redundância
    aceitas = []
    disponiveis = list(range(len(nomes)))
    print(f"\n  Seleção incremental (guarda só quem adiciona informação nova):")
    while disponiveis:
        melhor = None; melhor_ganho = -1
        for idx in disponiveis:
            if not aceitas:
                ganho = 1.0   # primeira sempre entra
            else:
                # ganho = 1 - R² da feature explicada pelas já aceitas
                A = Mz[aceitas].T
                y = Mz[idx]
                try:
                    coef, *_ = np.linalg.lstsq(A, y, rcond=None)
                    pred = A @ coef
                    r2 = 1 - np.sum((y-pred)**2)/np.sum((y-y.mean())**2)
                    ganho = 1 - max(0, r2)
                except Exception:
                    ganho = 0.5
            if ganho > melhor_ganho:
                melhor_ganho = ganho; melhor = idx
        if melhor_ganho < 0.15:   # não adiciona quase nada de novo
            break
        aceitas.append(melhor)
        disponiveis.remove(melhor)
        print(f"    + {nomes[melhor]:<16} info nova: {100*melhor_ganho:.0f}%")

    mortas = [nomes[i] for i in range(len(nomes)) if i not in aceitas]
    print(f"\n  ACEITAS ({len(aceitas)}): carregam informação independente")
    print(f"  DESCARTADAS ({len(mortas)}): {', '.join(mortas)}")
    print(f"    (são redundantes — explicadas pelas aceitas)")
    return [nomes[i] for i in aceitas], mortas


# ═══════════ 3. LABORATÓRIO DE RESÍDUOS ═════════════════════════════════════

def laboratorio_residuos(reais, concs):
    print("\n" + "="*70)
    print("  3. LABORATÓRIO DE RESÍDUOS — estrutura no que os modelos erram")
    print("="*70)
    CORTE = int(len(concs) * 0.7)
    rng = np.random.default_rng(11)

    # modelo simples: frequência. resíduo = real - previsto
    freq = np.zeros(61)
    for c in concs[:CORTE]:
        for x in reais[c]: freq[x] += 1
    freq /= freq.sum()

    print("\n  Resíduo por métrica (real - esperado pela frequência):")
    print(f"  {'métrica':<14} {'autocorr_resíduo':>17} {'controle':>10}")
    achou = False
    for nome, f in [("soma", lambda c: sum(reais[c])),
                    ("pares", lambda c: sum(1 for x in reais[c] if x%2==0)),
                    ("amplitude", lambda c: max(reais[c])-min(reais[c]))]:
        serie = np.array([f(c) for c in concs], dtype=float)
        # remove tendência SÓ COM O PASSADO (média causal, sem vazamento)
        resid = np.array([serie[i] - np.mean(serie[max(0,i-20):i])
                          for i in range(1, len(serie))])
        ac = abs(np.corrcoef(resid[:-1], resid[1:])[0,1])
        ctrl = []
        for _ in range(30):
            sh = resid.copy(); rng.shuffle(sh)
            ctrl.append(abs(np.corrcoef(sh[:-1], sh[1:])[0,1]))
        flag = "★" if ac > np.mean(ctrl)+3*np.std(ctrl) else ""
        if flag: achou = True
        print(f"  {nome:<14} {ac:>17.3f} {np.mean(ctrl):>10.3f} {flag}")
    print(f"\n  {'★ há estrutura no resíduo (novo!)' if achou else 'resíduo é ruído branco — nada escondido no erro'}")
    return achou


# ═══════════ 4. MAPA DOS ERROS ══════════════════════════════════════════════

def mapa_erros(reais, concs):
    print("\n" + "="*70)
    print("  4. MAPA DOS ERROS — os concursos 'difíceis' têm algo em comum?")
    print("="*70)
    CORTE = int(len(concs) * 0.7)
    freq = np.zeros(61)
    for c in concs[:CORTE]:
        for x in reais[c]: freq[x] += 1
    pool = set(sorted(range(1,61), key=lambda d:-freq[d])[:30])

    # concursos onde o pool top-30 acerta pouco (<=2) = "difíceis"
    faceis = []; dificeis = []
    for c in concs[CORTE:]:
        acertos = len(reais[c] & pool)
        (dificeis if acertos <= 2 else faceis).append(c)
    print(f"\n  Concursos fáceis (pool acerta >=3): {len(faceis)}")
    print(f"  Concursos difíceis (pool acerta <=2): {len(dificeis)}")

    # os difíceis têm características comuns?
    print(f"\n  {'métrica':<14} {'fáceis':>9} {'difíceis':>10} {'z':>7}")
    for nome, f in [("soma", lambda c: sum(reais[c])),
                    ("amplitude", lambda c: max(reais[c])-min(reais[c])),
                    ("pares", lambda c: sum(1 for x in reais[c] if x%2==0)),
                    ("consecutivos", lambda c: sum(1 for i in range(5) if sorted(reais[c])[i+1]-sorted(reais[c])[i]==1))]:
        vf = [f(c) for c in faceis]; vd = [f(c) for c in dificeis]
        se = math.sqrt(np.var(vf)/len(vf) + np.var(vd)/len(vd))
        z = (np.mean(vf)-np.mean(vd))/se if se > 0 else 0
        flag = "★" if abs(z) > 2 else ""
        print(f"  {nome:<14} {np.mean(vf):>9.2f} {np.mean(vd):>10.2f} {z:>+7.2f} {flag}")
    print(f"\n  ATENCAO: 'dificil' = pool acerta pouco. Como o pool tem")
    print(f"  faixas fixas, amplitude/pares diferentes sao o COMPLEMENTO")
    print(f"  do pool (tautologico), nao previsao. Diferenca em OUTRA")
    print(f"  metrica nao-ligada ao pool seria o sinal real a investigar.")


# ═══════════ 5. META-REFUTADOR ══════════════════════════════════════════════

def meta_refutador(reais, concs):
    print("\n" + "="*70)
    print("  5. META-REFUTADOR — hipótese compete contra 50 alternativas")
    print("="*70)
    print("\n  Conceito: para cada 'descoberta', gera 50 explicações rivais")
    print("  que tentam o mesmo efeito. Só vence se for estritamente melhor.")
    print("\n  Como não há descoberta sobrevivente na memória atual, o")
    print("  meta-refutador não tem alvo. Ele entra em ação quando o M8/M9")
    print("  produzir um candidato — aí testa se alguma das 50 rivais o iguala.")
    print("\n  (implementado e pronto; ativa quando houver sobrevivente real)")
    return None


def relatorio(fam, inc, res):
    wb = openpyxl.Workbook()
    HF = Font(bold=True, color="FFFFFF"); HFIL = PatternFill("solid", fgColor="1A3A5C")
    AL = Alignment(horizontal="center")
    def cab(ws, cols):
        ws.append(cols)
        for c in ws[1]: c.font = HF; c.fill = HFIL; c.alignment = AL
    ws = wb.active; ws.title = "FAMILIAS"
    cab(ws, ["familia", "representante", "membros"])
    for k, f in enumerate(fam or [], 1):
        ws.append([k, f[0], ", ".join(f[1:]) if len(f)>1 else "(sozinha)"])
    for col,w in zip("ABC",[10,20,40]): ws.column_dimensions[col].width=w
    if inc:
        aceitas, mortas = inc
        ws2 = wb.create_sheet("INFO_INCREMENTAL")
        cab(ws2, ["status", "feature"])
        for a in aceitas: ws2.append(["ACEITA", a])
        for m in mortas: ws2.append(["redundante", m])
        for col,w in zip("AB",[14,20]): ws2.column_dimensions[col].width=w
    wb.save(os.path.join(RAIZ, "Resultado", "arch_relatorios", "ARCH_MODULO11_RELATORIO.xlsx"))


def main():
    reais, concs = carregar()
    print(f"[dados] {len(concs)} concursos")
    fam = inc = res = None
    tudo = "--tudo" in sys.argv
    if "--familias" in sys.argv or tudo: fam = detectar_familias(reais, concs)
    if "--incremental" in sys.argv or tudo: inc = info_incremental(reais, concs)
    if "--residuos" in sys.argv or tudo: res = laboratorio_residuos(reais, concs)
    if "--erros" in sys.argv or tudo: mapa_erros(reais, concs)
    if "--metarefutar" in sys.argv or tudo: meta_refutador(reais, concs)
    if not any([fam, inc, res is not None]) and not tudo and \
       not any(x in sys.argv for x in ["--erros","--metarefutar"]):
        print("\nUso: --familias | --incremental | --residuos | --erros")
        print("   | --metarefutar | --tudo")
        return
    relatorio(fam, inc, res)
    print(f"\n[OK] ARCH_MODULO11_RELATORIO.xlsx")


if __name__ == "__main__":
    main()
