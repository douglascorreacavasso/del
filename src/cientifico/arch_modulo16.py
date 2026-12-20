# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS — MÓDULO 16: RASTREADOR DE ACERTOS (nova mentalidade)
======================================================================
MUDANÇA DE FILOSOFIA: os módulos anteriores perguntam "isso é falso?"
e descartam o que não passa. Este faz o OPOSTO — registra e estuda os
ACERTOS. Onde o sistema acerta? Quando? Por quê? Que método acerta mais?

A ideia: mesmo que nada "passe" no teste estatístico rígido, os métodos
ACERTAM em graus diferentes. Registrar essas vitórias revela onde vale
a pena focar — informação que o refutador joga fora.

FUNÇÕES:
  1. LIVRO DE VITÓRIAS  [--vitorias]
     Para cada método, registra TODOS os acertos (>=2, >=3, >=4) ao
     longo da história. Não pergunta "passa?" — pergunta "quanto acerta
     e quando?". Salva um ranking permanente de vitórias.

  2. MAPA TEMPORAL DE ACERTOS  [--quando]
     QUANDO cada método acerta mais? Há períodos (anos, faixas) em que
     um método brilha? Registra as janelas douradas de cada técnica.

  3. MELHOR MÉTODO POR CONCURSO  [--campeao]
     Para cada concurso, qual método teria acertado mais? Descobre se
     existe um método "campeão" recorrente ou se alterna.

  4. COMBINAÇÃO DOS VENCEDORES  [--vencedores]
     Pega os métodos que MAIS acertam (não os que "passam") e combina.
     Mede a cobertura real da união dos campeões.

  5. STREAK DE ACERTOS  [--sequencias]
     Algum método tem sequências de acertos (acertou >=3 em N concursos
     seguidos)? Registra as maiores sequências — sinal de consistência.

Uso: python arch_modulo16.py --vitorias | --quando | --campeao
                            | --vencedores | --sequencias | --tudo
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
MEM_DIR = os.path.join(RAIZ, "arch_memoria")
MEM_VITORIAS = os.path.join(MEM_DIR, "livro_vitorias.jsonl")
PRIM = {2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59}


def carregar():
    cam = os.path.join(RAIZ, "dados_sena", "saida_tratada.xlsx")
    if not os.path.isfile(cam) or os.path.getsize(cam) < 500000:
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


# ═══════════ MÉTODOS DE CHUTE (geram 6 dezenas, só com o passado) ═══════════

def metodos_chute():
    """Dicionário de métodos. Cada um gera 6 dezenas para o concurso i."""
    def freq_jan(reais, concs, i, jan):
        f = np.zeros(61)
        for j in range(max(0, i-jan), i):
            for x in reais[concs[j]]: f[x] += 1
        return f

    def quentes(jan):
        def m(reais, concs, i):
            f = freq_jan(reais, concs, i, jan)
            return set(sorted(range(1,61), key=lambda d:-f[d])[:6])
        return m

    def frios(jan):
        def m(reais, concs, i):
            f = freq_jan(reais, concs, i, jan)
            return set(sorted(range(1,61), key=lambda d:f[d])[:6])
        return m

    def atrasados(reais, concs, i):
        atraso = {}
        for d in range(1, 61):
            atraso[d] = i
            for j in range(i-1, max(0,i-200), -1):
                if d in reais[concs[j]]: atraso[d] = i-j; break
        return set(sorted(range(1,61), key=lambda d:-atraso[d])[:6])

    def recentes(reais, concs, i):
        if i < 1: return set(range(1,7))
        return set(list(reais[concs[i-1]]))

    def soma_alvo(reais, concs, i):
        # dezenas que tendem a formar soma ~183 (média histórica)
        f = freq_jan(reais, concs, i, 100)
        return set(sorted(range(1,61), key=lambda d:-f[d]*(1-abs(d-30.5)/30))[:6])

    return {
        "quentes_20": quentes(20), "quentes_50": quentes(50),
        "quentes_100": quentes(100), "frios_50": frios(50),
        "atrasados": atrasados, "recentes": recentes, "soma_alvo": soma_alvo,
    }


# ═══════════ 1. LIVRO DE VITÓRIAS ═══════════════════════════════════════════

def livro_vitorias(reais, concs):
    print("\n" + "="*70)
    print("  1. LIVRO DE VITÓRIAS — quanto cada método ACERTA (não 'passa?')")
    print("="*70)
    metodos = metodos_chute()
    CORTE = int(len(concs) * 0.6)   # mais dados para medir vitórias
    print(f"\n  Medindo acertos reais de {len(metodos)} métodos em "
          f"{len(concs)-CORTE} concursos:\n")
    print(f"  {'método':<14} {'acerto_médio':>12} {'>=2':>7} {'>=3':>7} {'>=4':>7} {'melhor':>7}")

    registros = []
    for nome, m in metodos.items():
        acertos = []
        for i in range(CORTE, len(concs)):
            try:
                chute = m(reais, concs, i)
                acertos.append(len(chute & reais[concs[i]]))
            except Exception:
                pass
        if not acertos: continue
        a = np.array(acertos)
        reg = {
            "metodo": nome, "media": float(a.mean()),
            "p_ge2": float((a>=2).mean()), "p_ge3": float((a>=3).mean()),
            "p_ge4": float((a>=4).mean()), "melhor": int(a.max()),
            "total_ge2": int((a>=2).sum()), "total_ge3": int((a>=3).sum()),
        }
        registros.append(reg)
        print(f"  {nome:<14} {a.mean():>12.3f} {100*(a>=2).mean():>6.1f}% "
              f"{100*(a>=3).mean():>6.1f}% {100*(a>=4).mean():>6.1f}% {a.max():>7}")

    # registra as vitórias (celebra, não refuta)
    registros.sort(key=lambda x: -x["media"])
    os.makedirs(MEM_DIR, exist_ok=True)
    with open(MEM_VITORIAS, "w", encoding="utf-8") as f:
        for r in registros:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    campeao = registros[0]
    baseline = 0.6  # acerto médio esperado do acaso (6*6/60)
    print(f"\n  CAMPEÃO DE ACERTO MÉDIO: {campeao['metodo']} "
          f"({campeao['media']:.3f} vs {baseline:.2f} acaso)")
    print(f"  Total de vezes que {campeao['metodo']} acertou >=3: {campeao['total_ge3']}")
    # nota honesta mas construtiva
    melhor_ge3 = max(registros, key=lambda x: x['total_ge3'])
    print(f"  MAIS ACERTOS >=3: {melhor_ge3['metodo']} "
          f"({melhor_ge3['total_ge3']} vezes)")
    print(f"\n  Estes números são REAIS — o método acertou isso de fato.")
    print(f"  (se são acima do acaso de forma robusta, o M5 confirma; mas")
    print(f"   os acertos existiram e estão registrados, não descartados.)")
    return registros


# ═══════════ 2. MAPA TEMPORAL DE ACERTOS ════════════════════════════════════

def mapa_temporal(reais, concs):
    print("\n" + "="*70)
    print("  2. MAPA TEMPORAL — QUANDO cada método brilha")
    print("="*70)
    metodos = metodos_chute()
    # divide a história em 6 blocos e vê o acerto de cada método em cada
    n = len(concs); nb = 6; bloco = n // nb
    print(f"\n  Acerto médio por método em cada terço da história:\n")
    print(f"  {'método':<14} " + " ".join(f"bl{k+1}" for k in range(nb)) + "   variação")
    for nome, m in metodos.items():
        medias = []
        for k in range(nb):
            ini = max(100, k*bloco); fim = (k+1)*bloco if k<nb-1 else n
            ac = []
            for i in range(ini, fim):
                try: ac.append(len(m(reais, concs, i) & reais[concs[i]]))
                except Exception: pass
            medias.append(np.mean(ac) if ac else 0)
        var = max(medias) - min(medias)
        melhor_bloco = int(np.argmax(medias)) + 1
        print(f"  {nome:<14} " + " ".join(f"{x:.2f}" for x in medias) +
              f"   (pico bl{melhor_bloco}, Δ{var:.2f})")
    print(f"\n  Se um método tem 'janela dourada' (bloco onde acerta muito),")
    print(f"  isso é informação: talvez ele capture um regime temporal.")


# ═══════════ 3. MELHOR MÉTODO POR CONCURSO ══════════════════════════════════

def campeao_por_concurso(reais, concs):
    print("\n" + "="*70)
    print("  3. CAMPEÃO POR CONCURSO — quem teria acertado mais em cada um")
    print("="*70)
    metodos = metodos_chute()
    CORTE = int(len(concs) * 0.6)
    vitorias = Counter()
    for i in range(CORTE, len(concs)):
        melhor_m = None; melhor_ac = -1
        for nome, m in metodos.items():
            try:
                ac = len(m(reais, concs, i) & reais[concs[i]])
                if ac > melhor_ac: melhor_ac = ac; melhor_m = nome
            except Exception: pass
        if melhor_m: vitorias[melhor_m] += 1
    print(f"\n  Quantas vezes cada método foi o CAMPEÃO do concurso:\n")
    total = sum(vitorias.values())
    for nome, v in vitorias.most_common():
        print(f"    {nome:<14} {v:>4} vitórias ({100*v/total:.0f}%)")
    lider = vitorias.most_common(1)[0]
    print(f"\n  método mais vezes campeão: {lider[0]} ({lider[1]}x)")
    if lider[1]/total > 0.25:
        print(f"  Ele domina {100*lider[1]/total:.0f}% dos concursos — vale investigar")
        print(f"  se há um motivo (rode --quando pra ver se é um período).")
    else:
        print(f"  Nenhum domina — os campeões alternam (esperado se aleatório).")


# ═══════════ 4. COMBINAÇÃO DOS VENCEDORES ═══════════════════════════════════

def combinacao_vencedores(reais, concs):
    print("\n" + "="*70)
    print("  4. COMBINAÇÃO DOS VENCEDORES — une os que MAIS acertam")
    print("="*70)
    if not os.path.isfile(MEM_VITORIAS):
        livro_vitorias(reais, concs)
    regs = [json.loads(l) for l in open(MEM_VITORIAS, encoding="utf-8")]
    regs.sort(key=lambda x: -x["media"])
    top = [r["metodo"] for r in regs[:4]]
    metodos = metodos_chute()
    CORTE = int(len(concs) * 0.6)
    print(f"\n  Unindo os 4 métodos que mais acertam: {', '.join(top)}\n")
    tam = 0; fecha6 = fecha5 = n = 0
    for i in range(CORTE, len(concs)):
        uni = set()
        for nome in top:
            try: uni |= metodos[nome](reais, concs, i)
            except Exception: pass
        tam += len(uni); n += 1
        inter = len(uni & reais[concs[i]])
        if inter == 6: fecha6 += 1
        if inter >= 5: fecha5 += 1
    from math import comb
    tam_m = tam/n
    base = comb(int(tam_m),6)/comb(60,6) if tam_m>=6 else 0
    print(f"  União dos campeões: ~{tam_m:.0f} dezenas")
    print(f"  Fecha os 6: {100*fecha6/n:.1f}% | contém 5+: {100*fecha5/n:.1f}%")
    print(f"  Baseline aleatório desse tamanho: {100*base:.1f}%")
    if fecha6/n > base*1.3:
        print(f"  ★ a união dos campeões supera o acaso — investigar!")
    else:
        print(f"  União ≈ acaso do mesmo tamanho (limite de cobertura).")


# ═══════════ 5. STREAK DE ACERTOS ═══════════════════════════════════════════

def streak_acertos(reais, concs):
    print("\n" + "="*70)
    print("  5. SEQUÊNCIAS DE ACERTOS — algum método 'engata' vitórias?")
    print("="*70)
    metodos = metodos_chute()
    CORTE = int(len(concs) * 0.6)
    print(f"\n  Maior sequência de concursos seguidos com >=3 acertos:\n")
    for nome, m in metodos.items():
        seq_atual = 0; maior_seq = 0
        for i in range(CORTE, len(concs)):
            try:
                ac = len(m(reais, concs, i) & reais[concs[i]])
                if ac >= 3: seq_atual += 1; maior_seq = max(maior_seq, seq_atual)
                else: seq_atual = 0
            except Exception: pass
        # esperado por acaso: P(>=3)~1.8%, sequência de 2 é rara
        print(f"    {nome:<14} maior sequência: {maior_seq} concursos seguidos")
    print(f"\n  Sequências longas (3+) seriam sinal de consistência real.")
    print(f"  Sequências de 1-2 são esperadas até no acaso.")


def relatorio(registros):
    wb = openpyxl.Workbook()
    HF = Font(bold=True, color="FFFFFF"); HFIL = PatternFill("solid", fgColor="1A6C3A")
    GOLD = PatternFill("solid", fgColor="FFE066")
    ws = wb.active; ws.title = "LIVRO_VITORIAS"
    ws.append(["metodo", "acerto_medio", "%>=2", "%>=3", "%>=4",
               "melhor", "total>=2", "total>=3"])
    for c in ws[1]: c.font = HF; c.fill = HFIL
    for i, r in enumerate(registros or []):
        ws.append([r["metodo"], round(r["media"],3), round(100*r["p_ge2"],1),
                   round(100*r["p_ge3"],1), round(100*r["p_ge4"],1),
                   r["melhor"], r["total_ge2"], r["total_ge3"]])
        if i == 0:
            for c in range(1,9): ws.cell(ws.max_row,c).fill = GOLD
    for col,w in zip("ABCDEFGH",[14,13,8,8,8,8,10,10]): ws.column_dimensions[col].width=w
    wb.save(os.path.join(RAIZ, "Resultado", "arch_relatorios", "ARCH_MODULO16_RELATORIO.xlsx"))


def main():
    reais, concs = carregar()
    print(f"[dados] {len(concs)} concursos")
    registros = None
    tudo = "--tudo" in sys.argv
    if "--vitorias" in sys.argv or tudo: registros = livro_vitorias(reais, concs)
    if "--quando" in sys.argv or tudo: mapa_temporal(reais, concs)
    if "--campeao" in sys.argv or tudo: campeao_por_concurso(reais, concs)
    if "--vencedores" in sys.argv or tudo: combinacao_vencedores(reais, concs)
    if "--sequencias" in sys.argv or tudo: streak_acertos(reais, concs)
    if not tudo and not any(x in sys.argv for x in
        ["--vitorias","--quando","--campeao","--vencedores","--sequencias"]):
        print("\nUso: --vitorias | --quando | --campeao | --vencedores")
        print("   | --sequencias | --tudo")
        return
    if registros: relatorio(registros)
    print(f"\n[OK] ARCH_MODULO16_RELATORIO.xlsx")


if __name__ == "__main__":
    main()
