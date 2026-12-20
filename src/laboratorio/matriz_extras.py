# -*- coding: utf-8 -*-
"""
matriz_extras.py — SOMA novas ferramentas à tela de animação original
======================================================================
Regra do Doug: SOMAR, nunca remover. A AnimationWindow original continua
intacta (opções visuais, ferramentas de marcação, hipóteses, tags, salvar
padrões, exportar p/ IA, relatório HTML, feedback). Este módulo apenas
ACRESCENTA o que aprovamos no protótipo web:

  FORMATOS  14 arranjos da matriz: grade 6×10, colmeia hexagonal, pirâmide,
            pirâmide invertida, diamante, triângulo, círculo, anéis, espiral,
            Fibonacci, cruz, onda, ampulheta, dispersão.

  ORDENS    11 ordens das dezenas: natural, reversa, pares/ímpares, por
            frequência (quentes), por atraso (frios), zigue-zague, espelhada,
            primos, Fibonacci, terminação, aleatória.

  ONDAS     cada dezena sorteada emite ondulações que crescem e somem, com
            ecos, memória de N jogos (concursos antigos seguem ecoando mais
            fracos) e INTERFERÊNCIA: onde duas ondas se cruzam, marca-se o nó.

  JOGOS     até 6 concursos simultâneos, cada um numa cor.

Tudo em coordenadas da matriz (0..10 em x, 0..6 em y) para casar com os eixos
que o AnimationRenderer já usa.
"""
import math
import random

MATRIX_COLS = 10
MATRIX_ROWS = 6

PRIMOS = {2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59}
FIBO = [1, 2, 3, 5, 8, 13, 21, 34, 55]

FORMATOS = ["Grade 6x10 (padrão)", "Colmeia hexagonal", "Pirâmide",
            "Pirâmide invertida", "Diamante", "Triângulo", "Círculo (relógio)",
            "Anéis concêntricos", "Espiral", "Fibonacci (áurea)", "Cruz",
            "Onda senoidal", "Ampulheta", "Dispersão orgânica"]

ORDENS = ["Natural (1-60)", "Reversa (60-1)", "Pares depois ímpares",
          "Por frequência (quentes)", "Por atraso (frios)", "Zigue-zague",
          "Espelhada (meio p/ fora)", "Primos primeiro", "Fibonacci primeiro",
          "Por terminação", "Aleatória"]

CORES_JOGOS = ["#ffcf5c", "#ff5c8a", "#5cd6ff", "#8bff5c", "#c98bff", "#ff8b3d"]

FORMAS_ONDA = ["Círculo", "Hexágono", "Quadrado", "Estrela", "Triângulo"]


# ------------------------------------------------------------------ ORDEM
def ordem_dezenas(modo, freq=None, atraso=None, seed=1):
    """devolve a lista das 60 dezenas na ordem escolhida."""
    arr = list(range(1, 61))
    if modo.startswith("Reversa"):
        arr.reverse()
    elif modo.startswith("Pares"):
        arr = [n for n in arr if n % 2 == 0] + [n for n in arr if n % 2]
    elif modo.startswith("Por frequência") and freq:
        arr.sort(key=lambda n: -freq[n])
    elif modo.startswith("Por atraso") and atraso:
        arr.sort(key=lambda n: -atraso[n])
    elif modo.startswith("Zigue"):
        z = []
        for l in range(6):
            lin = arr[l * 10:l * 10 + 10]
            z += lin[::-1] if l % 2 else lin
        arr = z
    elif modo.startswith("Espelhada"):
        m = []
        for k in range(30):
            m.append(30 - k)
            m.append(31 + k)
        arr = m
    elif modo.startswith("Primos"):
        arr = [n for n in arr if n in PRIMOS] + [n for n in arr if n not in PRIMOS]
    elif modo.startswith("Fibonacci"):
        arr = FIBO + [n for n in arr if n not in FIBO]
    elif modo.startswith("Por terminação"):
        arr = [n for d in range(10) for n in range(1, 61) if n % 10 == d]
    elif modo.startswith("Aleatória"):
        r = random.Random(seed)
        r.shuffle(arr)
    return arr


# --------------------------------------------------------------- FORMATO
def pos_slot(i, formato, t=0.0, escala=1.0, gap=1.0):
    """posição (x, y) do slot i (0..59) no formato escolhido.
    Coordenadas no espaço da matriz: x em 0..10, y em 0..6."""
    cx, cy = MATRIX_COLS / 2.0, MATRIX_ROWS / 2.0
    R = 2.6 * escala           # raio base em unidades da matriz
    fr = i / 59.0
    F = formato

    def pol(a, r):
        return cx + r * math.cos(a), cy + r * math.sin(a) * 0.62   # achata em y

    if F.startswith("Grade"):
        col, lin = i % 10, i // 10
        return col + 0.5, lin + 0.5
    if F.startswith("Colmeia"):
        per = [7, 8, 9, 10, 9, 8, 9]
        acc = lin = col = 0
        for k, q in enumerate(per):
            if i < acc + q:
                lin, col = k, i - acc
                break
            acc += q
        cw, ch = 1.05 * gap, 0.80 * gap
        larg = (per[lin] - 1) * cw
        return cx - larg / 2 + col * cw, cy - (len(per) - 1) * ch / 2 + lin * ch
    if F.startswith("Pirâmide"):
        lin = acc = col = 0
        for k in range(1, 12):
            if i < acc + k:
                lin, col = k - 1, i - acc
                break
            acc += k
        cw, ch = 0.80 * gap, 0.52 * gap
        y = cy - 10 * ch / 2 + lin * ch
        if "invertida" in F:
            y = cy + 10 * ch / 2 - lin * ch
        return cx - lin * cw / 2 + col * cw, y
    if F.startswith("Diamante"):
        per = [3, 5, 7, 9, 10, 9, 7, 5, 3, 2]
        acc = lin = col = 0
        for k, q in enumerate(per):
            if i < acc + q:
                lin, col = k, i - acc
                break
            acc += q
        cw, ch = 0.85 * gap, 0.58 * gap
        larg = (per[lin] - 1) * cw
        return cx - larg / 2 + col * cw, cy - (len(per) - 1) * ch / 2 + lin * ch
    if F.startswith("Triângulo"):
        lado, p = i // 20, (i % 20) / 20.0
        a1 = -math.pi / 2 + lado * 2 * math.pi / 3
        a2 = -math.pi / 2 + (lado + 1) * 2 * math.pi / 3
        x1, y1 = pol(a1, R)
        x2, y2 = pol(a2, R)
        return x1 + (x2 - x1) * p, y1 + (y2 - y1) * p
    if F.startswith("Círculo"):
        return pol(-math.pi / 2 + fr * 2 * math.pi + t * 0.1, R)
    if F.startswith("Anéis"):
        an, po = i // 12, i % 12
        return pol(po / 12.0 * 2 * math.pi + an * 0.26 + t * 0.1, 0.9 + an * 0.62)
    if F.startswith("Espiral"):
        return pol(fr * math.pi * 6 + t * 0.15, R * (0.12 + fr * 0.88))
    if F.startswith("Fibonacci"):
        phi = math.pi * (3 - math.sqrt(5))
        return pol(i * phi + t * 0.1, R * math.sqrt(fr) * 0.95)
    if F.startswith("Cruz"):
        br, p = i // 15, (i % 15) / 15.0
        return pol(br * math.pi / 2 + t * 0.08, R * (0.15 + p * 0.85))
    if F.startswith("Onda"):
        return (0.6 + fr * (MATRIX_COLS - 1.2),
                cy + math.sin(fr * math.pi * 4 + t * 0.6) * 1.9)
    if F.startswith("Ampulheta"):
        cima = i < 30
        k = i if cima else i - 30
        fr2 = k / 29.0
        larg = 4.4 * ((1 - fr2 * 0.8) if cima else (0.2 + fr2 * 0.8))
        col, lin = k % 6, k // 6
        y = 0.7 + lin * 0.42 if cima else cy + 0.5 + lin * 0.42
        return cx - larg / 2 + (col / 5.0) * larg, y
    # dispersão
    r = random.Random(i * 977 + 13)
    return (0.6 + r.random() * (MATRIX_COLS - 1.2),
            0.5 + r.random() * (MATRIX_ROWS - 1.0))


def posicoes(formato, modo_ordem, freq=None, atraso=None, t=0.0,
             escala=1.0, gap=1.0, seed=1):
    """mapa {dezena: (x, y)} conforme formato + ordem escolhidos."""
    ordem = ordem_dezenas(modo_ordem, freq, atraso, seed)
    out = {}
    for slot, n in enumerate(ordem):
        out[n] = pos_slot(slot, formato, t, escala, gap)
    return out


# ----------------------------------------------------------------- ONDAS
class Ondas:
    """emissor de ondulações: cada dezena sorteada emite ondas que crescem,
    ecoam e desvanecem — e cruzam com as das outras dezenas."""

    def __init__(self):
        self.ondas = []          # {n, jogo, cor, nasce}
        self.t = 0.0

    def emitir(self, idx, jogos_por_concurso, n_jogos, ecos, intervalo, memoria):
        """jogos_por_concurso: {indice: [6 dezenas]}"""
        self.ondas = [o for o in self.ondas
                      if o["jogo"] > idx - memoria - n_jogos]
        for k in range(n_jogos):
            j = idx - k
            nums = jogos_por_concurso.get(j)
            if not nums:
                continue
            for n in nums:
                for e in range(ecos):
                    self.ondas.append(dict(n=n, jogo=j, cor=k,
                                           nasce=self.t + e * intervalo))

    def ativas(self, idx, alcance, velocidade, decaimento):
        """devolve [(dezena, raio, alpha, cor_idx)] das ondas visíveis agora."""
        out = []
        for o in self.ondas:
            dt = self.t - o["nasce"]
            if dt < 0:
                continue
            r = dt * velocidade
            if r <= 0 or r > alcance:
                continue
            fr = r / alcance
            a = (1 - fr) ** 2 * (decaimento ** max(0, idx - o["jogo"]))
            if a < 0.02:
                continue
            out.append((o["n"], r, min(1.0, a), o["cor"]))
        return out

    @staticmethod
    def nos(ativas, pos):
        """pontos onde duas ondas se cruzam (interseção real de círculos)."""
        pts = []
        for i in range(len(ativas)):
            n1, r1, a1, _ = ativas[i]
            if n1 not in pos:
                continue
            x1, y1 = pos[n1]
            for j in range(i + 1, len(ativas)):
                n2, r2, a2, _ = ativas[j]
                if n2 not in pos or n1 == n2:
                    continue
                x2, y2 = pos[n2]
                d = math.hypot(x2 - x1, y2 - y1)
                if d < 1e-6 or d >= r1 + r2 or d <= abs(r1 - r2):
                    continue
                aa = (r1 * r1 - r2 * r2 + d * d) / (2 * d)
                h2 = r1 * r1 - aa * aa
                if h2 <= 0:
                    continue
                h = math.sqrt(h2)
                xm = x1 + aa * (x2 - x1) / d
                ym = y1 + aa * (y2 - y1) / d
                rx, ry = -(y2 - y1) * (h / d), (x2 - x1) * (h / d)
                al = min(a1, a2) * 0.9
                pts.append((xm + rx, ym + ry, al))
                pts.append((xm - rx, ym - ry, al))
        return pts


def vertices_forma(x, y, r, forma):
    """polígono da onda (para formas que não são círculo)."""
    if forma == "Círculo":
        return None
    n = {"Hexágono": 6, "Quadrado": 4, "Triângulo": 3, "Estrela": 5}[forma]
    if forma == "Estrela":
        pts = []
        for i in range(10):
            rr = r * (0.5 if i % 2 else 1.0)
            a = -math.pi / 2 + i * math.pi / 5
            pts.append((x + rr * math.cos(a), y + rr * math.sin(a)))
        return pts
    a0 = math.pi / 4 if forma == "Quadrado" else -math.pi / 2
    return [(x + r * math.cos(a0 + i * 2 * math.pi / n),
             y + r * math.sin(a0 + i * 2 * math.pi / n)) for i in range(n)]
