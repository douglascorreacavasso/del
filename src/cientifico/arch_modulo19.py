# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS — MODULO 19: GEOMETRIA ELIPTICA + TRAVA DE SANIDADE
====================================================================
Duas coisas:
  A) A ideia matematica das imagens (elipse: centro vs foco). Trata
     cada sorteio como pontos e mede propriedades geometricas —
     distancia ao centro, aos focos, angulos, trajetorias.
  B) Uma TRAVA DE SANIDADE que detecta resultados bons demais para
     serem reais (como o 8.3% de quadras = 194x o possivel), que
     sao sinal de vazamento nos DADOS, nao descoberta.

Sobre as imagens (elipse x^2/a^2 + y^2/b^2 = 1):
  Uma elipse tem 2 focos. Um ponto qualquer tem a soma das distancias
  aos 2 focos constante. As imagens mostram feixes saindo do centro vs
  dos focos. A ideia: mapear as 60 dezenas numa elipse e ver se os
  sorteados tem alguma assinatura geometrica (concentram perto de um
  foco? formam trajetoria?).

FUNCOES:
  1. TRAVA DE SANIDADE  [--sanidade]
     Testa cada metodo campeao: o resultado e possivel? Compara com o
     maximo teorico. Se passa de 3x o possivel = ARTEFATO DE DADOS,
     avisa qual metodo e provavelmente le colunas contaminadas.

  2. MAPA ELIPTICO  [--elipse]
     Mapeia as 60 dezenas numa elipse. Para cada sorteio, mede:
     distancia media ao centro, aos 2 focos, dispersao angular.
     Os sorteados tem geometria diferente do aleatorio?

  3. TRAJETORIA NO ESPACO  [--trajetoria]
     Trata a sequencia de sorteios como pontos que se movem na elipse.
     Mede se o movimento tem direcao/velocidade previsivel.

  4. FOCO PREDITIVO  [--foco]
     Testa a ideia das imagens: as dezenas se concentram perto de um
     foco que se move? Rastreia o "foco" ao longo do tempo.

Uso: python arch_modulo19.py --sanidade | --elipse | --trajetoria
                            | --foco | --tudo
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import os, sys, re, json, math
from collections import Counter
from math import comb
from datetime import datetime

try:
    import numpy as np
    import openpyxl
    from openpyxl.styles import Font, PatternFill
except ImportError:
    print("pip install openpyxl numpy"); sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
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


# ═══════════ 1. TRAVA DE SANIDADE ═══════════════════════════════════════════

def trava_sanidade(reais, concs):
    print("\n" + "="*70)
    print("  1. TRAVA DE SANIDADE — detecta resultados bons demais (artefato)")
    print("="*70)
    print("\n  Maximo teorico de acerto num sorteio justo:")
    p2 = 1 - comb(54,6)/comb(60,6) - comb(6,1)*comb(54,5)/comb(60,6)
    p3 = comb(6,3)*comb(54,3)/comb(60,6)
    p4 = comb(6,4)*comb(54,2)/comb(60,6)
    print(f"    P(>=2) = {100*p2:.2f}%  |  P(>=3) = {100*p3:.3f}%  |  P(>=4) = {100*p4:.3f}%")
    print(f"\n  Se um metodo supera MUITO esses valores, e ARTEFATO DE DADOS:")
    print(f"  alguma coluna do arquivo contem as dezenas do proprio sorteio.")

    def freq_jan(i, jan):
        f = np.zeros(61)
        for j in range(max(0,i-jan), i):
            for x in reais[concs[j]]: f[x] += 1
        return f
    CORTE = int(len(concs)*0.6)
    metodos = {
        "quentes_20": lambda i: set(sorted(range(1,61),key=lambda d:-freq_jan(i,20)[d])[:6]),
        "quentes_50": lambda i: set(sorted(range(1,61),key=lambda d:-freq_jan(i,50)[d])[:6]),
        "recentes": lambda i: set(reais[concs[i-1]]) if i>0 else set(range(1,7)),
    }
    print(f"\n  {'metodo':<14} {'>=4 obtido':>11} {'max teorico':>12} {'veredito'}")
    print("  " + "-"*54)
    for nome, m in metodos.items():
        ac = []
        for i in range(CORTE, len(concs)):
            try: ac.append(len(m(i) & reais[concs[i]]))
            except Exception: pass
        a = np.array(ac)
        obtido = 100*(a>=4).mean()
        razao = obtido/(100*p4) if p4>0 else 0
        if razao > 3:
            vd = f"ARTEFATO ({razao:.0f}x!)"
        elif razao > 1.5:
            vd = "suspeito"
        else:
            vd = "ok (normal)"
        print(f"  {nome:<14} {obtido:>10.2f}% {100*p4:>11.3f}% {vd}")
    print(f"\n  REGRA: se >=4 passa de ~0.13% (3x o teorico), o metodo esta")
    print(f"  lendo dados contaminados. No banco limpo, todos dao ~0%.")
    print(f"  Isso explica o 8.3% que apareceu: o COMPLETO de 1420 colunas")
    print(f"  tem alguma coluna com as dezenas do sorteio sendo lida como")
    print(f"  'passado'. Nao e previsao — e vazamento nos dados.")


# ═══════════ GEOMETRIA: mapa das dezenas numa elipse ════════════════════════

def mapa_dezenas_elipse():
    """Mapeia as 60 dezenas em pontos numa elipse. a=maior, b=menor eixo."""
    a, b = 2.0, 1.0
    pts = {}
    for d in range(1, 61):
        theta = 2*math.pi*(d-1)/60
        pts[d] = (a*math.cos(theta), b*math.sin(theta))
    # focos da elipse: (+-c, 0), c = sqrt(a^2-b^2)
    c = math.sqrt(a*a - b*b)
    return pts, (c, 0), (-c, 0), (0, 0)  # foco1, foco2, centro


def _dist(p, q):
    return math.hypot(p[0]-q[0], p[1]-q[1])


# ═══════════ 2. MAPA ELIPTICO ═══════════════════════════════════════════════

def mapa_eliptico(reais, concs):
    print("\n" + "="*70)
    print("  2. MAPA ELIPTICO — geometria dos sorteados (ideia das imagens)")
    print("="*70)
    pts, f1, f2, centro = mapa_dezenas_elipse()
    rng = np.random.default_rng(19)

    def geometria(dezenas):
        # soma das distancias aos 2 focos (constante na elipse!)
        d_focos = np.mean([_dist(pts[d], f1) + _dist(pts[d], f2) for d in dezenas])
        d_centro = np.mean([_dist(pts[d], centro) for d in dezenas])
        # dispersao angular
        angs = [math.atan2(pts[d][1], pts[d][0]) for d in dezenas]
        disp = np.std(angs)
        return d_focos, d_centro, disp

    reais_geo = np.array([geometria(reais[c]) for c in concs])
    # aleatorio
    rand_geo = np.array([geometria(set(rng.choice(range(1,61),6,replace=False)))
                         for _ in range(len(concs))])
    print(f"\n  {'métrica geométrica':<22} {'real':>10} {'aleatório':>11} {'z':>7}")
    nomes = ["dist_focos", "dist_centro", "dispersão_ang"]
    for j, nome in enumerate(nomes):
        r_m, r_s = reais_geo[:,j].mean(), reais_geo[:,j].std()
        a_m, a_s = rand_geo[:,j].mean(), rand_geo[:,j].std()
        se = math.sqrt(r_s**2/len(reais_geo) + a_s**2/len(rand_geo))
        z = (r_m - a_m)/se if se>0 else 0
        flag = " *" if abs(z)>3 else ""
        print(f"  {nome:<22} {r_m:>10.3f} {a_m:>11.3f} {z:>+7.2f}{flag}")
    print(f"\n  Se algum *: os sorteados têm geometria elíptica diferente do")
    print(f"  acaso. Senão: a posição na elipse não distingue sorteado de")
    print(f"  aleatório (esperado, mas a geometria vira feature nova).")


# ═══════════ 3. TRAJETORIA ══════════════════════════════════════════════════

def trajetoria(reais, concs):
    print("\n" + "="*70)
    print("  3. TRAJETORIA — o 'centro de massa' dos sorteios se move?")
    print("="*70)
    pts, f1, f2, centro = mapa_dezenas_elipse()
    # centro de massa de cada sorteio
    cms = []
    for c in concs:
        xs = [pts[d][0] for d in reais[c]]
        ys = [pts[d][1] for d in reais[c]]
        cms.append((np.mean(xs), np.mean(ys)))
    cms = np.array(cms)
    # o movimento do centro de massa tem autocorrelacao? (trajetoria suave)
    dx = np.diff(cms[:,0]); dy = np.diff(cms[:,1])
    ac_x = np.corrcoef(dx[:-1], dx[1:])[0,1] if len(dx)>2 else 0
    ac_y = np.corrcoef(dy[:-1], dy[1:])[0,1] if len(dy)>2 else 0
    rng = np.random.default_rng(3)
    perm = []
    for _ in range(300):
        sh = dx.copy(); rng.shuffle(sh)
        perm.append(abs(np.corrcoef(sh[:-1], sh[1:])[0,1]))
    p = (np.array(perm) >= abs(ac_x)).mean()
    print(f"\n  Autocorrelação do movimento do centro de massa:")
    print(f"    eixo X: {ac_x:+.3f} (p-permutação {p:.3f})")
    print(f"    eixo Y: {ac_y:+.3f}")
    if p < 0.01:
        print(f"  * o centro de massa se move com direção previsível!")
    else:
        print(f"  O movimento é aleatório (sem trajetória previsível).")


# ═══════════ 4. FOCO PREDITIVO ══════════════════════════════════════════════

def foco_preditivo(reais, concs):
    print("\n" + "="*70)
    print("  4. FOCO PREDITIVO — as dezenas orbitam um foco que se move?")
    print("="*70)
    pts, f1, f2, centro = mapa_dezenas_elipse()
    CORTE = int(len(concs)*0.6)
    # a cada concurso, qual foco (das dezenas recentes) prevê o próximo?
    def foco_recente(i, jan=20):
        xs, ys = [], []
        for j in range(max(0,i-jan), i):
            for d in reais[concs[j]]:
                xs.append(pts[d][0]); ys.append(pts[d][1])
        return (np.mean(xs), np.mean(ys)) if xs else (0,0)

    # prevê: dezenas mais PRÓXIMAS do foco recente
    acertos = []
    for i in range(CORTE, len(concs)):
        foco = foco_recente(i)
        chute = set(sorted(range(1,61), key=lambda d: _dist(pts[d], foco))[:6])
        acertos.append(len(chute & reais[concs[i]]))
    a = np.array(acertos)
    print(f"\n  Prever as 6 dezenas mais próximas do 'foco' recente:")
    print(f"    acerto médio: {a.mean():.3f} (acaso 0.60)")
    print(f"    >=2: {100*(a>=2).mean():.1f}% | >=3: {100*(a>=3).mean():.1f}%")
    if a.mean() > 0.75:
        print(f"  * a geometria do foco tem poder preditivo — investigar!")
    else:
        print(f"  O foco geométrico não prevê melhor que o acaso.")
    print(f"\n  (esta é a ideia das imagens testada: mapear na elipse e")
    print(f"   seguir o foco. Registra o acerto real, seja qual for.)")


def main():
    reais, concs = carregar()
    print(f"[dados] {len(concs)} concursos")
    tudo = "--tudo" in sys.argv
    if "--sanidade" in sys.argv or tudo: trava_sanidade(reais, concs)
    if "--elipse" in sys.argv or tudo: mapa_eliptico(reais, concs)
    if "--trajetoria" in sys.argv or tudo: trajetoria(reais, concs)
    if "--foco" in sys.argv or tudo: foco_preditivo(reais, concs)
    if not tudo and not any(x in sys.argv for x in
        ["--sanidade","--elipse","--trajetoria","--foco"]):
        print("\nUso: --sanidade | --elipse | --trajetoria | --foco | --tudo")


if __name__ == "__main__":
    main()
