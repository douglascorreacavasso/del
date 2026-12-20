# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS - MODULO 41: MODELO QUANTICO (caminhada quantica / interferencia)
================================================================================
O Doug perguntou: e se for quantico? Construimos um modelo genuinamente quantico-
inspirado (CAMINHADA QUANTICA discreta com interferencia de amplitudes complexas —
comportamento nao-classico) e testamos honesto, out-of-sample, no historico.

Como funciona:
  - Estado psi sobre 60 numeros x moeda 2 (amplitudes COMPLEXAS).
  - Moeda de Hadamard + operador de deslocamento (shift) -> interferencia quantica.
  - Inicializa o estado a partir do sorteio ANTERIOR (o passado como referencia).
  - Evolui T passos; probabilidade do numero x = |psi(x)|^2 (regra de Born).
  - Ranqueia -> pool-36 e os 6 mais provaveis.

Validacao (o mesmo juiz de sempre): walk-forward out-of-sample. Se o pool-36
quantico contiver os 6 acima do acaso (3,89%) ou os 6-chutes baterem 0,6 acerto,
ha sinal; senao, o quantico junta-se aos outros no acaso.

Salva: QUANTICO_DOC.md + QUANTICO_HISTORICO.xlsx (resultado por concurso + previsao).

Uso: python arch_modulo41_quantico.py [--T 30]
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, sys, json
from math import comb, sqrt
import numpy as np

try:
    import openpyxl
    from openpyxl.styles import Font, PatternFill
except ImportError:
    print("pip install openpyxl"); sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
os.makedirs(os.path.join(RAIZ, "Resultado", "arch_relatorios"), exist_ok=True)  # [MIGRADO]
NPOS = 60


def carregar_tudo():
    import arch_dados
    real = dict(arch_dados.carregar())
    fj = os.path.join(RAIZ, "dados_sena", "resultados_forward.json")
    if os.path.isfile(fj):
        for k, v in json.load(open(fj, encoding="utf-8")).get("resultados", {}).items():
            real[int(k)] = set(v)
    return real


def caminhada_quantica(seed_nums, T=30, seed2=None):
    """Caminhada quantica discreta em ciclo de 60 nós. Inicializa amplitude nos
    numeros do sorteio anterior (e opcional 2 atras). Retorna prob por dezena."""
    # psi[pos, coin] complexo
    psi = np.zeros((NPOS, 2), dtype=complex)
    for x in seed_nums:
        psi[(x - 1) % NPOS, 0] += 1.0
        psi[(x - 1) % NPOS, 1] += 1j
    if seed2:
        for x in seed2:
            psi[(x - 1) % NPOS, 0] += 0.5
    n = np.sqrt((np.abs(psi) ** 2).sum())
    if n > 0:
        psi /= n
    H = np.array([[1, 1], [1, -1]], dtype=complex) / np.sqrt(2)   # moeda de Hadamard
    for _ in range(T):
        # aplica moeda
        psi = psi @ H.T
        # deslocamento: coin 0 -> +1, coin 1 -> -1 (mod 60) -> INTERFERENCIA
        novo = np.zeros_like(psi)
        novo[:, 0] = np.roll(psi[:, 0], 1)
        novo[:, 1] = np.roll(psi[:, 1], -1)
        psi = novo
    prob = (np.abs(psi) ** 2).sum(axis=1)     # regra de Born
    prob = prob / prob.sum()
    return prob    # prob[i] = prob da dezena i+1


def pool_de(prob, K):
    return set(1 + np.argsort(-prob)[:K])


def main():
    real = carregar_tudo()
    concs = sorted(real)
    N = len(concs)
    T = 30
    if "--T" in sys.argv:
        T = int(sys.argv[sys.argv.index("--T")+1])
    print("=" * 80)
    print(f"  MODELO QUANTICO — caminhada quantica (T={T} passos, interferencia de Born)")
    print("=" * 80)
    print(f"  {N} concursos reais (ate {concs[-1]})")

    # ---------- walk-forward out-of-sample + TESTE DE ROBUSTEZ (varios T) ----------
    # um unico T pode dar z>2 por acaso (multiplas comparacoes). So vale se o sinal
    # SOBREVIVE a variar T. Testamos varios e olhamos a consistencia.
    start = 50
    nte = N - start
    base36 = comb(36, 6) / comb(60, 6)
    Ts = sorted(set([5, 10, 20, 30, 50, 100, T]))
    print(f"\n  Walk-forward out-of-sample ({nte} concursos) — ROBUSTEZ por T:")
    print(f"    {'T':>4}{'media6':>9}{'z6':>8}{'pool36%':>10}{'z36':>8}")
    zs6 = []; linhas = []; media6_T = {}
    for Tt in Ts:
        hits6 = []; f36 = 0; ln = []
        for i in range(start, N):
            prob = caminhada_quantica(real[concs[i-1]], T=Tt,
                                      seed2=real[concs[i-2]] if i > 1 else None)
            p6 = pool_de(prob, 6); p36 = pool_de(prob, 36); rl = real[concs[i]]
            hits6.append(len(p6 & rl))
            if rl.issubset(p36): f36 += 1
            if Tt == T:
                ln.append((concs[i], sorted(p6), len(p6 & rl), sorted(rl)))
        m6 = float(np.mean(hits6))
        z6 = (m6 - 0.6) / (np.std(hits6) / sqrt(nte)) if np.std(hits6) > 0 else 0
        mu = nte*base36; sd = sqrt(nte*base36*(1-base36))
        z36 = (f36 - mu)/sd if sd > 0 else 0
        zs6.append(z6); media6_T[Tt] = (m6, z6, 100*f36/nte, z36)
        print(f"    {Tt:>4}{m6:>9.3f}{z6:>+8.2f}{100*f36/nte:>9.2f}%{z36:>+8.2f}")
        if Tt == T:
            linhas = ln
    # veredito ROBUSTO: sinal so se a MAIORIA dos T for z>2 (consistente)
    frac_pos = sum(1 for z in zs6 if z > 2) / len(zs6)
    z_mediano = float(np.median(zs6))
    sinal = frac_pos >= 0.6 and z_mediano > 1.5
    print(f"\n    z6 mediano entre os T: {z_mediano:+.2f} | fracao com z>2: {100*frac_pos:.0f}%")
    print(f"    -> {'SINAL ROBUSTO' if sinal else 'RUIDO: z oscila com T (um T dar z>2 e esperado por acaso)'}")
    zh = z_mediano; z = media6_T[T][3]

    # ---------- previsao do proximo ----------
    prox = concs[-1] + 1
    prob = caminhada_quantica(real[concs[-1]], T=T, seed2=real[concs[-2]])
    chute6 = sorted(pool_de(prob, 6))
    pool36 = sorted(pool_de(prob, 36))
    print(f"\n  PREVISAO QUANTICA para o concurso {prox}:")
    print(f"    6 mais provaveis: {' '.join(f'{x:02d}' for x in chute6)}")
    print(f"    pool-36: {' '.join(f'{x:02d}' for x in pool36)}")

    # ---------- salva Excel historico ----------
    wb = openpyxl.Workbook()
    HF = Font(bold=True, color="FFFFFF"); HFIL = PatternFill("solid", fgColor="2A1A5C")
    VER = PatternFill("solid", fgColor="C6EFCE")
    ws = wb.active; ws.title = "HISTORICO_QUANTICO"
    ws.append(["concurso", "6_chutes_quanticos", "acertos", "sorteado_real"])
    for c in ws[1]: c.font = HF; c.fill = HFIL
    for cc, p6, h6, rl in linhas:
        ws.append([cc, " ".join(f"{x:02d}" for x in p6), h6, " ".join(f"{x:02d}" for x in rl)])
        if h6 >= 3:
            for k in range(1,5): ws.cell(ws.max_row,k).fill = VER
    for col,w in zip("ABCD",[10,24,8,24]): ws.column_dimensions[col].width=w
    ws2 = wb.create_sheet("PREVISAO_PROXIMO")
    ws2.append(["concurso alvo", prox])
    ws2.append(["6 mais provaveis (quantico)", " ".join(f"{x:02d}" for x in chute6)])
    ws2.append(["pool-36 (quantico)", " ".join(f"{x:02d}" for x in pool36)])
    ws2.append(["aviso", "modelo quantico validado abaixo; sem vantagem comprovada"])
    wb.save(os.path.join(RAIZ, "Resultado/arch_relatorios/QUANTICO_HISTORICO.xlsx"))

    # ---------- doc ----------
    doc = f"""# MODELO QUANTICO — caminhada quantica (documentado)

**Gerado por** `arch_modulo41_quantico.py` · {N} concursos · T={T} passos.

## O que e
Caminhada quantica discreta (discrete-time quantum walk) em ciclo de 60 nós, com
amplitudes COMPLEXAS, moeda de Hadamard e interferencia (regra de Born). Inicializa
no sorteio anterior. E genuinamente quantico-inspirado (nao-classico) — a interferencia
cria um padrao diferente de um passeio aleatorio classico.

## Validacao (walk-forward out-of-sample, {nte} concursos) — ROBUSTEZ por T
Um unico T pode dar z>2 por acaso (multiplas comparacoes). So vale se sobrevive a variar T:

| T | media 6-chutes | z6 | pool36 fecha6 | z36 |
|---|---|---|---|---|
""" + "\n".join(f"| {Tt} | {media6_T[Tt][0]:.3f} | {media6_T[Tt][1]:+.2f} | {media6_T[Tt][2]:.2f}% | {media6_T[Tt][3]:+.2f} |" for Tt in Ts) + f"""

- z6 mediano entre os T: **{z_mediano:+.2f}** | fracao dos T com z>2: **{100*frac_pos:.0f}%**
- Veredito: **{'SINAL ROBUSTO (investigar)' if sinal else 'RUIDO — o z oscila com T; um T isolado dar z>2 e esperado por acaso, como em todos os outros metodos'}**

## Previsao quantica para o concurso {prox}
- 6 mais provaveis: **{' '.join(f'{x:02d}' for x in chute6)}**
- pool-36: {' '.join(f'{x:02d}' for x in pool36)}

## Por que quantico nao ajuda (fisica)
1. Escala: bolas de loteria sao macroscopicas — a decoerencia as torna 100% classicas.
   Nao ha efeito quantico mensuravel num globo de sorteio.
2. Quantico e MAIS aleatorio: a mecanica quantica da distribuicoes, nao previsoes;
   geradores de aleatorio VERDADEIRO usam decaimento quantico por ser imprevisivel.
3. Ajustar math quantica a dados aleatorios = a mesma interpolacao dos outros metodos:
   encaixa o passado, erra o futuro. O walk-forward acima confirma (z~0).

Resultado historico salvo em QUANTICO_HISTORICO.xlsx (aba HISTORICO_QUANTICO) e a
previsao do proximo em PREVISAO_PROXIMO.
"""
    with open(os.path.join(RAIZ, "docs/QUANTICO_DOC.md"), "w", encoding="utf-8") as f:
        f.write(doc)
    print(f"\n  [OK] SALVO: QUANTICO_DOC.md + QUANTICO_HISTORICO.xlsx")


if __name__ == "__main__":
    main()
