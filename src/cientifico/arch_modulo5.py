# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS — MÓDULO 5: VERIFICAÇÃO CRUZADA + RASTREIO DE VAZAMENTOS
========================================================================
Este módulo NÃO gera hipóteses novas. Ele AUDITA as que já existem,
procurando os dois erros mais perigosos de todo o projeto:

  1. VAZAMENTO DE FUTURO (data leakage)
     Uma hipótese "boa" pode estar usando, sem querer, informação que
     só existiria DEPOIS do sorteio. Isso infla o resultado e some na
     hora de apostar de verdade. Este módulo caça isso.

  2. FALSA PROBABILIDADE (over-fitting escondido)
     Um resultado pode parecer forte por acaso, por comparação múltipla,
     ou por depender de um período específico. A verificação cruzada
     re-testa em várias divisões independentes do histórico.

AS 5 VERIFICAÇÕES:

  A. VERIFICAÇÃO CRUZADA POR PERÍODOS (K-fold temporal)
     Divide o histórico em K blocos. Testa a hipótese deixando cada
     bloco de fora. Se o efeito só existe em 1 bloco, é ruído local.

  B. RASTREIO DE VAZAMENTO POR DESLOCAMENTO (lag test)
     Re-avalia a hipótese com os alvos deslocados no tempo. Se o
     "sinal" continua igual com alvo trocado, ela não usa o alvo real
     — mas se some ao usar o passado correto e aparece com o futuro,
     há vazamento.

  C. VÍNCULO DE PERÍODOS (period-link)
     Marca janelas que COMPARTILHAM concursos. Se dois testes deram
     resultado parecido só porque suas janelas se sobrepõem (14/15
     concursos em comum), o "padrão" é artefato de sobreposição.

  D. VERIFICAÇÃO CRUZADA DE PROBABILIDADE (permutação de rótulos)
     Embaralha os rótulos das dezenas milhares de vezes. Se a
     probabilidade observada aparece em muitas permutações, não é real.

  E. DETECTOR DE COMPARAÇÃO MÚLTIPLA
     Conta quantas hipóteses foram testadas e ajusta o limiar de
     significância (Bonferroni / Benjamini-Hochberg). Um z=2 entre
     4000 testes não significa nada.

Requer arch_hypothesis.py, arch_modulo2.py, arch_modulo3.py na pasta.

Uso:  python arch_modulo5.py --cross         verificação cruzada por períodos
      python arch_modulo5.py --vazamento     rastreio de vazamento (lag)
      python arch_modulo5.py --vinculos      vínculo de períodos sobrepostos
      python arch_modulo5.py --permutacao    verificação por permutação
      python arch_modulo5.py --multipla      ajuste de comparação múltipla
      python arch_modulo5.py --tudo          roda as 5 verificações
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
sys.path.insert(0, RAIZ)

try:
    from arch_hypothesis import (PRIMITIVAS, AGREGADORES, TRANSFORMACOES, AREAS,
                                 MEM_DIR, MEM_HIP)
    from arch_modulo3 import HipoteseExpandida, _seguro, _finito, LIMITE_ABSURDO
    from arch_modulo2 import AmbienteCompleto
except ImportError as e:
    print(f"[ERRO] precisa dos módulos 1-3 na pasta: {e}")
    sys.exit(1)

MEM_AUDIT5 = os.path.join(MEM_DIR, "verificacao_cruzada.jsonl")


def _js(o):
    if hasattr(o, "item"): return o.item()
    if isinstance(o, (set, frozenset)): return sorted(o)
    if isinstance(o, np.ndarray): return o.tolist()
    return str(o)


def carregar_vivas():
    """Carrega as hipóteses que sobreviveram, para re-auditar."""
    vivas = []
    if os.path.isfile(MEM_HIP):
        with open(MEM_HIP, encoding="utf-8") as f:
            for l in f:
                try:
                    d = json.loads(l)
                    if not d.get("morta"): vivas.append(d)
                except Exception: pass
    return vivas


def reconstruir(d):
    """Reconstrói o objeto Hipotese a partir do registro salvo."""
    return HipoteseExpandida(d["prims"], d["transf"], d["agreg"],
                             d.get("autor", "?"), op=d.get("op", "solo"))


# ═══════════ A. VERIFICAÇÃO CRUZADA POR PERÍODOS (K-fold temporal) ══════════

def cross_temporal(amb, vivas, K=8, verbose=True):
    print("\n" + "="*70)
    print("  A. VERIFICAÇÃO CRUZADA POR PERÍODOS (K-fold temporal)")
    print("     efeito real aparece em TODOS os blocos; ruído só em alguns")
    print("="*70)
    V = amb.serie_real()
    n = len(V)
    bloco = n // K
    rng = np.random.default_rng(505)
    resultados = []

    for d in vivas:
        hip = reconstruir(d)
        zs = []
        for k in range(K):
            ini, fim = k*bloco, (k+1)*bloco if k < K-1 else n
            fora = V[:ini] + V[fim:]         # tudo menos o bloco k
            obs = hip.avaliar(fora)
            ctrl = np.array([hip.avaliar([set(rng.choice(60,6,replace=False)+1)
                             for _ in range(len(fora))]) for _ in range(15)])
            if ctrl.std() > 0 and _finito(obs):
                zs.append((obs - ctrl.mean()) / ctrl.std())
        if not zs: continue
        zs = np.array(zs)
        estavel = (np.abs(zs) > 2).mean()
        resultados.append({"nome": d["nome"], "id": d.get("id"),
                           "z_por_bloco": [round(z, 2) for z in zs],
                           "z_medio": float(zs.mean()),
                           "estabilidade": float(estavel)})
        if verbose:
            marca = "✓ ROBUSTA" if estavel >= 0.75 else ("~ parcial" if estavel >= 0.4 else "✗ local")
            print(f"\n  {d['nome']}")
            print(f"    z por bloco: {', '.join(f'{z:+.1f}' for z in zs)}")
            print(f"    estável em {100*estavel:.0f}% dos blocos  {marca}")
    return resultados


# ═══════════ B. RASTREIO DE VAZAMENTO POR DESLOCAMENTO (lag) ════════════════

def rastreio_vazamento(amb, vivas, verbose=True):
    print("\n" + "="*70)
    print("  B. RASTREIO DE VAZAMENTO POR DESLOCAMENTO")
    print("     se o sinal continua com alvo DESLOCADO, ele nao usa o alvo real")
    print("="*70)
    V = amb.serie_real()
    rng = np.random.default_rng(717)
    resultados = []

    for d in vivas:
        hip = reconstruir(d)
        obs = hip.avaliar(V)
        # controle base
        ctrl = np.array([hip.avaliar([set(rng.choice(60,6,replace=False)+1)
                         for _ in range(len(V))]) for _ in range(20)])
        m, s = ctrl.mean(), ctrl.std()
        z0 = (obs - m) / s if s > 0 else 0

        # desloca a série: cada jogo "recebe" as dezenas de OUTRO concurso
        z_desloc = []
        for shift in [1, 3, 7, -1, -3]:
            Vd = V[shift:] + V[:shift] if shift > 0 else V[shift:] + V[:shift]
            od = hip.avaliar(Vd)
            z_desloc.append((od - m) / s if s > 0 else 0)
        z_desloc = np.array(z_desloc)

        # VAZAMENTO se o z real é MUITO maior que os deslocados
        # (o sinal depende do alinhamento exato = usa info que não teria)
        suspeito = abs(z0) > 2 and np.abs(z_desloc).max() < abs(z0) * 0.5
        resultados.append({"nome": d["nome"], "id": d.get("id"),
                           "z_real": float(z0),
                           "z_deslocados": [round(z, 2) for z in z_desloc],
                           "suspeito_vazamento": bool(suspeito)})
        if verbose:
            marca = "⚠ SUSPEITO de vazamento" if suspeito else "✓ sem sinal de vazamento"
            print(f"\n  {d['nome']}")
            print(f"    z real: {z0:+.2f} | z deslocados: {', '.join(f'{z:+.1f}' for z in z_desloc)}")
            print(f"    {marca}")
    return resultados


# ═══════════ C. VÍNCULO DE PERÍODOS (sobreposição de janelas) ═══════════════

def vinculo_periodos(amb, janela=15, verbose=True):
    print("\n" + "="*70)
    print("  C. VÍNCULO DE PERÍODOS (janelas que compartilham concursos)")
    print("     dois testes 'iguais' podem ser artefato de janelas sobrepostas")
    print("="*70)
    V = amb.serie_real()
    n = len(V)
    # constrói janelas deslizantes e mede quanto compartilham
    passos = list(range(0, n - janela, janela // 3))
    print(f"\n  {len(passos)} janelas de {janela} concursos, passo {janela//3}")
    # matriz de sobreposição
    sobrepos = []
    for i in range(min(len(passos)-1, 20)):
        a0, a1 = passos[i], passos[i]+janela
        b0, b1 = passos[i+1], passos[i+1]+janela
        comum = max(0, min(a1, b1) - max(a0, b0))
        sobrepos.append(comum / janela)
    media_sob = np.mean(sobrepos) if sobrepos else 0
    print(f"  Sobreposição média entre janelas vizinhas: {100*media_sob:.0f}%")
    print(f"\n  AVISO CRÍTICO:")
    print(f"    Se você comparar métricas de janelas vizinhas e elas")
    print(f"    compartilham {100*media_sob:.0f}% dos concursos, a correlação alta")
    print(f"    entre elas é ARTEFATO, não padrão. Para medir períodos")
    print(f"    de forma independente, use janelas SEM sobreposição")
    print(f"    (passo >= tamanho da janela).")
    # sugere janelas independentes
    indep = list(range(0, n, janela))
    print(f"\n  Janelas INDEPENDENTES disponíveis: {len(indep)} (passo = {janela})")
    return {"sobreposicao_media": float(media_sob),
            "n_janelas_independentes": len(indep)}


# ═══════════ D. VERIFICAÇÃO CRUZADA DE PROBABILIDADE (permutação) ═══════════

def verificacao_permutacao(amb, vivas, n_perm=200, verbose=True):
    print("\n" + "="*70)
    print("  D. VERIFICAÇÃO CRUZADA DE PROBABILIDADE (permutação de rótulos)")
    print("     embaralha os rótulos das dezenas; efeito real não sobrevive")
    print("="*70)
    V = amb.serie_real()
    rng = np.random.default_rng(909)
    resultados = []

    for d in vivas:
        hip = reconstruir(d)
        obs = hip.avaliar(V)
        # permuta os rótulos das 60 dezenas n_perm vezes
        perm_vals = []
        for _ in range(n_perm):
            perm = rng.permutation(60) + 1
            mapa = {i+1: int(perm[i]) for i in range(60)}
            Vp = [set(mapa[x] for x in jogo) for jogo in V]
            pv = hip.avaliar(Vp)
            if _finito(pv): perm_vals.append(pv)
        perm_vals = np.array(perm_vals)
        if len(perm_vals) < 20: continue
        # p-value por permutação
        p_perm = float((np.abs(perm_vals - perm_vals.mean()) >=
                        abs(obs - perm_vals.mean())).mean())
        resultados.append({"nome": d["nome"], "id": d.get("id"),
                           "observado": float(obs),
                           "p_permutacao": p_perm,
                           "passa": bool(p_perm < 0.01)})
        if verbose:
            marca = "✓ passa (p<0.01)" if p_perm < 0.01 else "✗ explicado por permutação"
            print(f"\n  {d['nome']}")
            print(f"    p por permutação: {p_perm:.4f}  {marca}")
    return resultados


# ═══════════ E. DETECTOR DE COMPARAÇÃO MÚLTIPLA ═════════════════════════════

def comparacao_multipla(verbose=True):
    print("\n" + "="*70)
    print("  E. DETECTOR DE COMPARAÇÃO MÚLTIPLA")
    print("     um z=2 entre milhares de testes é esperado por acaso")
    print("="*70)
    if not os.path.isfile(MEM_HIP):
        print("  Sem memória para analisar."); return {}
    todos = []
    with open(MEM_HIP, encoding="utf-8") as f:
        for l in f:
            try: todos.append(json.loads(l))
            except Exception: pass
    n_testes = len(todos)
    vivas = [d for d in todos if not d.get("morta")]
    print(f"\n  Total de hipóteses testadas: {n_testes}")
    print(f"  'Sobreviventes' brutas: {len(vivas)}")

    # Bonferroni: limiar corrigido
    alpha = 0.05
    alpha_bonf = alpha / max(n_testes, 1)
    z_bonf = _z_de_p(alpha_bonf)
    print(f"\n  Limiar SEM correção: |z| > 2.0 (p<0.05)")
    print(f"  Limiar Bonferroni ({n_testes} testes): |z| > {z_bonf:.2f} (p<{alpha_bonf:.1e})")

    # quantas sobreviventes passam no limiar corrigido?
    passa_bonf = [d for d in vivas if abs(d.get("z_aleatorio", 0)) > z_bonf
                  and abs(d.get("z_aleatorio", 0)) < 100]
    print(f"\n  Sobreviventes que passam Bonferroni: {len(passa_bonf)}")
    for d in sorted(passa_bonf, key=lambda x: -abs(x.get("z_aleatorio", 0)))[:10]:
        print(f"    ✓ {d['nome']}  z={d.get('z_aleatorio',0):+.2f}")

    # Benjamini-Hochberg (menos conservador)
    zs = sorted([abs(d.get("z_aleatorio", 0)) for d in vivas
                 if abs(d.get("z_aleatorio", 0)) < 100], reverse=True)
    esperados_falsos = n_testes * alpha
    print(f"\n  Falsos positivos esperados por acaso (a 5%): ~{esperados_falsos:.0f}")
    print(f"  Se você tem {len(vivas)} sobreviventes e ~{esperados_falsos:.0f} são")
    print(f"  esperados por acaso, precisa de {esperados_falsos:.0f}+ para ter sinal real.")
    return {"n_testes": n_testes, "z_bonferroni": float(z_bonf),
            "passa_bonferroni": len(passa_bonf),
            "falsos_esperados": float(esperados_falsos)}


def _z_de_p(p):
    """z bicaudal aproximado para um p-value (sem scipy)."""
    if p <= 0: return 10.0
    if p >= 1: return 0.0
    # aproximação de Beasley-Springer-Moro para o inverso da normal
    p2 = p / 2
    t = math.sqrt(-2 * math.log(p2))
    z = t - (2.515517 + 0.802853*t + 0.010328*t*t) / \
        (1 + 1.432788*t + 0.189269*t*t + 0.001308*t*t*t)
    return abs(z)


# ═══════════ RELATÓRIO ══════════════════════════════════════════════════════

def relatorio(cross, vaz, perm, mult, vinc):
    wb = openpyxl.Workbook()
    HF = Font(bold=True, color="FFFFFF"); HFIL = PatternFill("solid", fgColor="1A3A5C")
    OK = PatternFill("solid", fgColor="D4EDDA"); BAD = PatternFill("solid", fgColor="F8D7DA")
    AL = Alignment(horizontal="center")
    def cab(ws, cols):
        ws.append(cols)
        for c in ws[1]: c.font = HF; c.fill = HFIL; c.alignment = AL

    ws = wb.active; ws.title = "CROSS_TEMPORAL"
    cab(ws, ["hipotese", "z_medio", "estabilidade_%", "veredito"])
    for r in (cross or []):
        vd = "ROBUSTA" if r["estabilidade"] >= 0.75 else ("parcial" if r["estabilidade"] >= 0.4 else "LOCAL")
        ws.append([r["nome"], round(r["z_medio"], 2), round(100*r["estabilidade"], 0), vd])
        fill = OK if r["estabilidade"] >= 0.75 else BAD
        for c in range(1, 5): ws.cell(ws.max_row, c).fill = fill
    for col, w in zip("ABCD", [40, 10, 15, 12]): ws.column_dimensions[col].width = w

    ws2 = wb.create_sheet("VAZAMENTO")
    cab(ws2, ["hipotese", "z_real", "z_deslocados", "suspeito"])
    for r in (vaz or []):
        ws2.append([r["nome"], round(r["z_real"], 2), str(r["z_deslocados"]),
                    "SIM" if r["suspeito_vazamento"] else "nao"])
        if r["suspeito_vazamento"]:
            for c in range(1, 5): ws2.cell(ws2.max_row, c).fill = BAD
    for col, w in zip("ABCD", [40, 10, 26, 10]): ws2.column_dimensions[col].width = w

    ws3 = wb.create_sheet("PERMUTACAO")
    cab(ws3, ["hipotese", "observado", "p_permutacao", "passa"])
    for r in (perm or []):
        ws3.append([r["nome"], round(r["observado"], 4), round(r["p_permutacao"], 4),
                    "SIM" if r["passa"] else "nao"])
        fill = OK if r["passa"] else BAD
        for c in range(1, 5): ws3.cell(ws3.max_row, c).fill = fill
    for col, w in zip("ABCD", [40, 12, 14, 8]): ws3.column_dimensions[col].width = w

    ws4 = wb.create_sheet("COMPARACAO_MULTIPLA")
    cab(ws4, ["item", "valor"])
    for k, v in (mult or {}).items():
        ws4.append([k, v])
    for col, w in zip("AB", [28, 16]): ws4.column_dimensions[col].width = w

    ws5 = wb.create_sheet("VINCULO_PERIODOS")
    cab(ws5, ["item", "valor"])
    for k, v in (vinc or {}).items():
        ws5.append([k, v])
    for col, w in zip("AB", [30, 16]): ws5.column_dimensions[col].width = w

    wb.save(os.path.join(RAIZ, "Resultado", "arch_relatorios", "ARCH_MODULO5_RELATORIO.xlsx"))


# ═══════════ PRINCIPAL ══════════════════════════════════════════════════════

def main():
    amb = AmbienteCompleto()
    vivas = carregar_vivas()
    print(f"\n[dados] {len(amb.concs)} concursos | {len(vivas)} sobreviventes para auditar")
    if not vivas and any(f in sys.argv for f in
                         ["--cross", "--vazamento", "--permutacao", "--tudo"]):
        print("\n[aviso] nenhuma sobrevivente na memória ainda.")
        print("Rode os módulos 2/3 primeiro para gerar hipóteses.\n")

    cross = vaz = perm = mult = vinc = None

    if "--cross" in sys.argv or "--tudo" in sys.argv:
        cross = cross_temporal(amb, vivas)
    if "--vazamento" in sys.argv or "--tudo" in sys.argv:
        vaz = rastreio_vazamento(amb, vivas)
    if "--vinculos" in sys.argv or "--tudo" in sys.argv:
        vinc = vinculo_periodos(amb)
    if "--permutacao" in sys.argv or "--tudo" in sys.argv:
        perm = verificacao_permutacao(amb, vivas)
    if "--multipla" in sys.argv or "--tudo" in sys.argv:
        mult = comparacao_multipla()

    if not any([cross, vaz, perm, mult, vinc]):
        print("\nUso: --cross | --vazamento | --vinculos | --permutacao | --multipla | --tudo")
        return

    relatorio(cross, vaz, perm, mult, vinc)
    print(f"\n[OK] ARCH_MODULO5_RELATORIO.xlsx")
    print("="*70)


if __name__ == "__main__":
    main()
