# -*- coding: utf-8 -*-
"""
mandala_transe.py — MANDALA SUPREMA v5 (arquitetura de MOTORES, ideia do Doug)
================================================================================
NOVIDADES v5 (pedidos do Doug):
  * GALERIA HTML REMOVIDA. Os 3 desenhos que abriam no navegador agora sao
    ESTILOS NATIVOS renderizados dentro do programa, fieis ao canvas HTML:
        1) PULSE SPIRAL FLOW        (estrelas + pontilhismo + nucleo dourado)
        2) CALEIDOSCOPIO FRACTAL    (arvore fractal recursiva espelhada em N fatias)
        3) PAVAO 65 CAMADAS         (olhos de pavao + petalas + dentes, 65 aneis)
  * FUNDO LIQUIDO ELIMINADO. Agora sao 30 fundos, TODOS com fluxo/succao para o
    centro (espiral sumidouro), em varios sabores (linhas, pontos, fitas, raios).
  * 30 ESTILOS de mandala e 30 PALETAS de cores.

Render fiel (escolha do Doug): tudo desenhado em Pillow (RGBA) com:
  - GLOW real  -> copia borrada (GaussianBlur) por baixo do traco (efeito shadowBlur).
  - RASTRO/TRAIL ao vivo -> acumulador persistente que escurece a cada quadro
    (igual ao ctx.fillRect(rgba baixa) do canvas). No modo LOOP nao ha trail.
  - alpha/hsla igual ao HTML.

Como e mais pesado, o botao "RENDERIZAR LOOP" pre-renderiza 56 quadros e roda
em playback liso. Sem Pillow, o app avisa (esse render agora depende de Pillow).

Requer Pillow (ja esta no requirements.txt).
"""

import os, math, colorsys, logging, random
import tkinter as tk
from tkinter import ttk, messagebox

try:
    import pandas as pd
except Exception:
    pd = None

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageTk
    TEM_PIL = True
except Exception:
    TEM_PIL = False

log = logging.getLogger("mandala")
BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HIST = os.path.join(BASE, "pre_processados", "dados_brutos", "historico_mega_sena.xlsx")

NFRAMES = 56          # quadros do ciclo perfeito (modo LOOP)
FUNDO_BASE = (3, 3, 9)  # cor de fundo do canvas (quase preto)


# ============================================================ COR
def _clamp(v, a, b):
    return a if v < a else b if v > b else v


def hsla(h, s=1.0, l=0.55, a=1.0):
    """h em graus (0-360), s/l/a em fracao 0..1 -> (r,g,b,a) 0..255."""
    r, g, b = colorsys.hls_to_rgb((h % 360) / 360.0, _clamp(l, 0, 1), _clamp(s, 0, 1))
    return (int(r * 255), int(g * 255), int(b * 255), int(_clamp(a, 0, 1) * 255))


# ============================================================ 30 PALETAS
# None = psicodelico (arco-iris girando). Lista = matizes-base por camada.
PALETAS = {
    "Psicodelico (HSL vivo)":      None,
    "Ciano-Ouro (foto original)":  [195, 45, 205, 50, 190],
    "Amarelo Sumidouro":           [42, 50, 38, 55, 45],
    "Violeta Neon":                [275, 290, 305, 260, 320],
    "Fogo":                        [0, 18, 36, 48, 10],
    "Agua":                        [185, 200, 220, 165, 240],
    "Floresta":                    [95, 120, 150, 75, 160],
    "Rosa Choque":                 [320, 335, 300, 350, 310],
    "Dourado Solar":               [45, 52, 38, 60, 30],
    "Gelo":                        [195, 210, 225, 180, 240],
    "Por-do-Sol":                  [15, 340, 35, 300, 55],
    "Esmeralda-Rubi":              [150, 0, 160, 350, 140],
    "Cobre-Turquesa":              [25, 178, 35, 190, 15],
    "Aurora Boreal":               [150, 175, 270, 120, 300],
    "Magenta-Ciano":               [300, 320, 180, 200, 280],
    "Lava":                        [10, 25, 40, 5, 35],
    "Oceano Profundo":             [200, 220, 240, 190, 210],
    "Neon Tokyo":                  [320, 190, 45, 280, 160],
    "Ametista":                    [270, 285, 250, 300, 260],
    "Verde Acido":                 [80, 100, 120, 60, 140],
    "Coral":                       [10, 20, 340, 350, 30],
    "Vinho-Ouro":                  [345, 40, 355, 55, 20],
    "Turquesa Gelo":               [175, 190, 200, 160, 210],
    "Arco-Iris":                   [0, 60, 120, 180, 240, 300],
    "Fumaca Roxa":                 [265, 280, 250, 290, 270],
    "Ferro & Brasa":               [0, 15, 30, 210, 225],
    "Menta":                       [155, 170, 140, 180, 160],
    "Dourado Real":                [40, 48, 35, 52, 45],
    "Indigo Eletrico":             [230, 245, 260, 215, 275],
    "Sol de Fogo":                 [30, 45, 15, 50, 20],
}


def pal_hue(pal, c, t):
    """matiz da camada c no tempo t, conforme paleta escolhida."""
    if pal is None:
        return (t * 20 + c * 33) % 360
    return (pal[c % len(pal)] + 10 * math.sin(t * 2 + c)) % 360


def pal_shift(pal, ref):
    """quanto deslocar as cores-assinatura dos estilos HTML conforme a paleta."""
    if pal is None:
        return 0.0
    return (pal[0] - ref)


# ============================================================ RESPIRACAO
RESPIRACOES = {
    "4-7-8 (relaxar)":   [(4, "INSPIRA"), (7, "SEGURA"), (8, "SOLTA")],
    "Box 4-4-4-4":       [(4, "INSPIRA"), (4, "SEGURA"), (4, "SOLTA"), (4, "VAZIO")],
    "Coerencia 5-5":     [(5, "INSPIRA"), (5, "SOLTA")],
    "Energizante 6-2-8": [(6, "INSPIRA"), (2, "SEGURA"), (8, "SOLTA")],
    "Profunda 5-5-5":    [(5, "INSPIRA"), (5, "SEGURA"), (5, "SOLTA")],
}


def fase_respiracao(t, modo):
    if modo == "off" or modo not in RESPIRACOES:
        return None, None
    fases = RESPIRACOES[modo]
    total = sum(d for d, _ in fases)
    ciclo = (t * 0.55) % total
    acc = 0
    for dur, nome in fases:
        if ciclo < acc + dur:
            if nome == "INSPIRA":
                return (ciclo - acc) / dur, nome
            if nome == "SOLTA":
                return 1 - (ciclo - acc) / dur, nome
            if nome == "VAZIO":
                return 0.0, nome
            return 1.0, nome
        acc += dur
    return 1.0, "SEGURA"


# ============================================================ 30 FUNDOS (todos p/ centro)
def _mk_fundos():
    sig = [
        ("Amarelo Sumidouro",   dict(arms=40, curl=0.006,  step=8,  wamp=12, wfreq=0.03,  spin=1.8, width=2, alpha=0.12, kind="linhas", hb=42,  hs=15,  warm=0, whue=42, sat=1.0, lum=0.50)),
        ("Vortice Ciano",       dict(arms=36, curl=0.0045, step=10, wamp=15, wfreq=0.02,  spin=1.6, width=3, alpha=0.09, kind="linhas", hb=200, hs=50,  warm=4, whue=20, sat=0.95, lum=0.45)),
        ("Succao Violeta",      dict(arms=44, curl=0.005,  step=9,  wamp=10, wfreq=0.03,  spin=1.5, width=2, alpha=0.11, kind="linhas", hb=280, hs=40,  warm=0, whue=300, sat=0.9, lum=0.50)),
        ("Redemoinho Fogo",     dict(arms=38, curl=0.0055, step=8,  wamp=14, wfreq=0.025, spin=2.0, width=2, alpha=0.11, kind="linhas", hb=15,  hs=25,  warm=0, whue=30, sat=1.0, lum=0.48)),
        ("Poeira Estelar",      dict(arms=60, curl=0.004,  step=7,  wamp=8,  wfreq=0.04,  spin=1.2, width=3, alpha=0.55, kind="pontos", hb=210, hs=60,  warm=5, whue=45, sat=0.9, lum=0.55)),
        ("Fitas Douradas",      dict(arms=24, curl=0.006,  step=10, wamp=16, wfreq=0.02,  spin=1.4, width=6, alpha=0.09, kind="fita",   hb=45,  hs=15,  warm=0, whue=45, sat=1.0, lum=0.50)),
        ("Raios Convergentes",  dict(arms=48, curl=0.0,    step=14, wamp=0,  wfreq=0.01,  spin=0.0, width=2, alpha=0.13, kind="raios",  hb=190, hs=40,  warm=6, whue=30, sat=0.9, lum=0.45)),
        ("Malha Hipnotica",     dict(arms=30, curl=0.005,  step=10, wamp=12, wfreq=0.03,  spin=1.5, width=2, alpha=0.08, kind="malha",  hb=260, hs=60,  warm=0, whue=300, sat=0.9, lum=0.50)),
        ("Oceano Sugado",       dict(arms=42, curl=0.0048, step=9,  wamp=13, wfreq=0.025, spin=1.7, width=3, alpha=0.10, kind="linhas", hb=205, hs=35,  warm=0, whue=205, sat=0.95, lum=0.45)),
        ("Arco-Iris Espiral",   dict(arms=54, curl=0.005,  step=8,  wamp=11, wfreq=0.03,  spin=1.6, width=2, alpha=0.11, kind="linhas", hb=0,   hs=180, warm=0, whue=0,  sat=1.0, lum=0.50)),
    ]
    presets = list(sig)
    rng = random.Random(2025)
    kinds = ["linhas", "linhas", "linhas", "pontos", "fita", "malha"]
    pals = [(42, 15), (200, 50), (280, 45), (15, 25), (320, 50),
            (160, 40), (50, 20), (230, 55), (0, 180), (180, 60)]
    i = 1
    while len(presets) < 30:
        hb, hs = rng.choice(pals)
        cfg = dict(
            arms=rng.choice([28, 32, 36, 40, 44, 48, 56]),
            curl=round(rng.uniform(0.004, 0.007), 4),
            step=rng.choice([7, 8, 9, 10, 12]),
            wamp=rng.choice([8, 10, 12, 14, 16]),
            wfreq=round(rng.uniform(0.02, 0.04), 3),
            spin=round(rng.uniform(1.2, 2.1), 2),
            width=rng.choice([2, 2, 3]),
            alpha=round(rng.uniform(0.07, 0.13), 3),
            kind=rng.choice(kinds),
            hb=hb, hs=hs,
            warm=rng.choice([0, 0, 4, 5, 6]),
            whue=rng.choice([20, 30, 45]),
            sat=round(rng.uniform(0.9, 1.0), 2),
            lum=round(rng.uniform(0.42, 0.55), 2),
        )
        if cfg["kind"] == "pontos":
            cfg["alpha"] = round(rng.uniform(0.4, 0.6), 2)
        presets.append((f"Fluxo Espiral {i:02d}", cfg))
        i += 1
    return presets


FUNDOS = _mk_fundos()                       # 30, todos sugando p/ centro
FUNDOS_NOMES = ["off"] + [n for n, _ in FUNDOS]
FUNDOS_MAP = {n: c for n, c in FUNDOS}


def desenhar_fundo(draw, t, w, h, cfg):
    """desenha o fluxo em espiral SEMPRE indo para o centro (sumidouro)."""
    cx, cy = w / 2, h / 2
    rmax = max(w, h) * 0.9
    arms = cfg["arms"]
    for j in range(arms):
        base = (2 * math.pi / arms) * j
        pts = []
        r = rmax
        while r > 12:
            tw = (rmax - r) * cfg["curl"] - t * cfg["spin"]
            ang = base + tw
            onda = math.sin(r * cfg["wfreq"] + t * 3 + j * 0.3) * cfg["wamp"]
            pts.append((cx + math.cos(ang) * (r + onda), cy + math.sin(ang) * (r + onda)))
            r -= cfg["step"]
        hue = cfg["hb"] + math.sin(j * 0.4 + t) * cfg["hs"]
        if cfg["warm"] and j % cfg["warm"] == 0:
            hue = cfg["whue"] + math.sin(t * 0.8) * 15
        col = hsla(hue, cfg["sat"], cfg["lum"], cfg["alpha"])
        if len(pts) < 2:
            continue
        kind = cfg["kind"]
        if kind == "pontos":
            for k in range(0, len(pts), 2):
                x, y = pts[k]
                s = 1.6 + (len(pts) - k) / len(pts) * 2.2
                draw.ellipse([x - s, y - s, x + s, y + s], fill=col)
        elif kind == "raios":
            draw.line([cx, cy, pts[0][0], pts[0][1]], fill=col, width=cfg["width"])
        elif kind == "malha":
            flat = [c for p in pts for c in p]
            draw.line(flat, fill=col, width=cfg["width"], joint="curve")
            pts2 = []
            r = rmax
            while r > 12:
                tw = (rmax - r) * cfg["curl"] + t * cfg["spin"]   # sentido oposto
                ang = -base - tw
                onda = math.sin(r * cfg["wfreq"] - t * 3 + j * 0.3) * cfg["wamp"]
                pts2.append((cx + math.cos(ang) * (r + onda), cy + math.sin(ang) * (r + onda)))
                r -= cfg["step"]
            draw.line([c for p in pts2 for c in p], fill=col, width=cfg["width"], joint="curve")
        else:  # linhas / fita
            draw.line([c for p in pts for c in p], fill=col, width=cfg["width"], joint="curve")


# ============================================================ PRIMITIVAS (foreground)
def _star_ring(draw, cx, cy, spikes, outerR, innerR, rot, col, width):
    """anel-estrela concentrico (fiel ao drawStarLayer do HTML)."""
    if spikes < 2 or outerR <= 1:
        return
    pts = []
    a = -math.pi / 2 + rot
    step = math.pi / spikes
    for _ in range(spikes):
        pts.append((cx + math.cos(a) * outerR, cy + math.sin(a) * outerR)); a += step
        pts.append((cx + math.cos(a) * innerR, cy + math.sin(a) * innerR)); a += step
    flat = [c for p in pts for c in p] + [pts[0][0], pts[0][1]]
    draw.line(flat, fill=col, width=width, joint="curve")


def _dotted_ring(draw, cx, cy, radius, count, dot, rot, col):
    if radius <= 1 or count < 1:
        return
    for i in range(count):
        a = rot + i * 2 * math.pi / count
        x, y = cx + math.cos(a) * radius, cy + math.sin(a) * radius
        draw.ellipse([x - dot, y - dot, x + dot, y + dot], fill=col)


def _nucleo_dourado(draw, cx, cy, raio, shift=0.0):
    """nucleo com gradiente radial branco->ouro->laranja (aprox. por aneis)."""
    passos = 22
    for k in range(passos, 0, -1):
        fr = k / passos
        r = raio * fr
        if fr > 0.7:
            col = hsla((30 + shift) % 360, 1.0, 0.5, 0.10)
        elif fr > 0.3:
            col = hsla((45 + shift) % 360, 1.0, 0.55, 0.5)
        else:
            col = hsla((50 + shift) % 360, 0.2, 0.98, 0.95)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)


def _pt_local(cx, cy, ang, raio, px, py):
    """converte ponto local (px tangencial, py 'para cima'=fora) -> mundo.
    'para cima' no HTML e -y => aponta para FORA do centro."""
    ca, sa = math.cos(ang), math.sin(ang)
    rad = raio - py
    return (cx + rad * ca + px * (-sa), cy + rad * sa + px * ca)


def _olho_pavao(draw, cx, cy, ang, raio, tam, matiz):
    """olho de pavao (petala + iris ciano + pupila) fiel ao HTML 03."""
    P = lambda px, py: _pt_local(cx, cy, ang, raio, px, py)
    # petala (bezier aproximada por amostragem)
    def bez(p0, p1, p2, p3, n=8):
        out = []
        for s in range(n + 1):
            u = s / n
            mu = 1 - u
            x = mu**3 * p0[0] + 3 * mu**2 * u * p1[0] + 3 * mu * u**2 * p2[0] + u**3 * p3[0]
            y = mu**3 * p0[1] + 3 * mu**2 * u * p1[1] + 3 * mu * u**2 * p2[1] + u**3 * p3[1]
            out.append((x, y))
        return out
    tip = (0, -tam)                     # ponta para FORA (py negativo), fiel ao HTML
    base = (0, tam)                     # base para dentro
    esq = bez(tip, (-tam * .8, -tam * .3), (-tam * .6, tam * .5), base)
    dir_ = bez(base, (tam * .6, tam * .5), (tam * .8, -tam * .3), tip)
    poly = [P(x, y) for x, y in (esq + dir_)]
    draw.polygon(poly, fill=hsla(matiz, 0.95, 0.45, 0.55),
                 outline=hsla((matiz + 30) % 360, 1.0, 0.7, 0.85))
    # iris ciano
    icx, icy = P(0, tam * 0.1)
    ir = tam * 0.38
    draw.ellipse([icx - ir, icy - ir, icx + ir, icy + ir], fill=hsla(185, 1.0, 0.5, 0.9))
    pr = tam * 0.18
    draw.ellipse([icx - pr, icy - pr, icx + pr, icy + pr], fill=(1, 2, 15, 255))


def _petala_dentada(draw, cx, cy, ang, raio, comp, larg, matiz):
    P = lambda px, py: _pt_local(cx, cy, ang, raio, px, py)
    seq = [(0, 0), (-larg * .5, -comp * .2), (-larg * .3, -comp * .3), (-larg * .7, -comp * .6),
           (-larg * .2, -comp * .7), (0, -comp), (larg * .2, -comp * .7), (larg * .7, -comp * .6),
           (larg * .3, -comp * .3), (larg * .5, -comp * .2)]
    poly = [P(px, py) for px, py in seq]
    draw.polygon(poly, fill=hsla(matiz, 0.95, 0.48, 0.42),
                 outline=hsla((matiz + 60) % 360, 1.0, 0.65, 0.85))


def _dente_afiado(draw, cx, cy, ang, raio, tam, matiz):
    P = lambda px, py: _pt_local(cx, cy, ang, raio, px, py)
    poly = [P(0, 0), P(-tam * .35, -tam * .6), P(0, -tam * 1.1), P(tam * .35, -tam * .6)]
    draw.line([c for p in poly for c in p] + [poly[0][0], poly[0][1]],
              fill=hsla((matiz + 60) % 360, 1.0, 0.65, 0.9), width=2)


def _estrela_elem(draw, cx, cy, ang, raio, tam, matiz):
    P = lambda px, py: _pt_local(cx, cy, ang, raio, px, py)
    poly = [P(0, 0), P(-tam * .35, -tam * .7), P(0, -tam * 1.2), P(tam * .35, -tam * .7)]
    draw.line([c for p in poly for c in p] + [poly[0][0], poly[0][1]],
              fill=hsla((matiz + 120) % 360, 1.0, 0.6, 0.9), width=2)


# ============================================================ ESTILOS HTML (fieis)
def render_pulse(draw, t, w, h, pal):
    """HTML 01 — pulse & spiral flow (foreground)."""
    cx, cy = w / 2, h / 2
    shift = pal_shift(pal, 195)
    rmax = min(w, h) * 0.43
    layers = 20
    for i in range(layers, 0, -1):
        ratio = i / layers
        radius = rmax * ratio
        wave = math.sin(t * 4.5 + i * 0.4) * (15 * (1.2 - ratio))
        cur = radius + wave
        rot = (t * 0.12 if i % 2 == 0 else -t * 0.10) * (1 + (layers - i) * 0.04)
        col = hsla((195 + shift) % 360, 1.0, 0.6, 0.25 + ratio * 0.75)
        if i in (17, 13, 9, 5):
            col = hsla((23 + shift + math.sin(t * 2) * 5) % 360, 1.0, 0.55, 0.95)
        elif i in (16, 12, 8):
            col = hsla((45 + shift) % 360, 1.0, 0.6, 0.95)
        elif i == layers:
            col = hsla((210 + shift) % 360, 1.0, 0.65, 0.4)
        spikes = 12 + (((layers - i) // 2) * 4)
        if i < 4:
            spikes = 12
        if i % 4 == 0:
            _dotted_ring(draw, cx, cy, cur, spikes * 3, 2.5 + ratio * 2, rot, col)
        elif i % 3 == 0:
            _star_ring(draw, cx, cy, spikes, cur, cur * 0.84, rot, col, 3)
        else:
            _star_ring(draw, cx, cy, spikes, cur, cur * 0.72, rot, col, 2)
        if i in (layers - 2, 11, 6):
            _star_ring(draw, cx, cy, spikes * 2, cur * 0.96, cur * 0.91, -rot * 0.5,
                       (0, 240, 255, 115), 1)
    core = 36 + math.sin(t * 6) * 5
    _nucleo_dourado(draw, cx, cy, core, shift)


def _fractal_segs(length, depth, t):
    """gera segmentos (x1,y1,x2,y2,col,wid) e circulos da arvore fractal (local)."""
    segs, circ = [], []

    def rec(x, y, phi, ln, d):
        if d == 0:
            return
        x2 = x + math.cos(phi) * ln
        y2 = y + math.sin(phi) * ln
        col = hsla((t * 35) % 360, 1.0, 0.6, 0.3 + d * 0.15)  # matiz base ajustada fora
        segs.append((x, y, x2, y2, d, 0.3 + d * 0.15, max(1, int(d * 1.2))))
        if d > 2:
            mx = x + math.cos(phi) * ln * 0.5
            my = y + math.sin(phi) * ln * 0.5
            circ.append((mx, my, ln * 0.12, d))
        pang = math.sin(t * 2 + d * 0.4) * 0.45
        psz = 0.65 + math.cos(t * 1.5 - d * 0.2) * 0.05
        rec(x2, y2, phi - 0.35 - pang, ln * psz, d - 1)
        rec(x2, y2, phi + 0.35 + pang, ln * psz, d - 1)

    rec(0, 0, -math.pi / 2, length, depth)
    return segs, circ


def render_caleido(draw, t, w, h, pal):
    """HTML 02 — caleidoscopio fractal infinito (16 fatias espelhadas)."""
    cx, cy = w / 2, h / 2
    shift = pal_shift(pal, 0)
    fatias = 16
    ang_f = 2 * math.pi / fatias
    base = min(w, h) * 0.24
    gpulse = 1.0 + math.sin(t * 2.5) * 0.12
    segs, circ = _fractal_segs(base, 6, t)
    for i in range(fatias):
        rot = i * ang_f + t * 0.15
        ca, sa = math.cos(rot), math.sin(rot)
        mir = -1 if i % 2 == 1 else 1
        matiz = (t * 35 + i * (360 / fatias) + shift) % 360

        def T(px, py):
            px *= gpulse; py *= gpulse * mir
            return (cx + px * ca - py * sa, cy + px * sa + py * ca)

        for (x1, y1, x2, y2, d, alpha, wid) in segs:
            p1 = T(x1, y1); p2 = T(x2, y2)
            col = hsla((matiz + d * 20) % 360, 1.0, 0.6, min(1.0, alpha))
            draw.line([p1[0], p1[1], p2[0], p2[1]], fill=col, width=wid)
        for (mx, my, rr, d) in circ:
            p = T(mx, my)
            r = rr * gpulse
            col = hsla((matiz + 180) % 360, 1.0, 0.5, 0.25)
            draw.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=col)


def render_pavao65(draw, t, w, h, pal):
    """HTML 03 — mandala pavao 65 camadas (foreground)."""
    cx, cy = w / 2, h / 2
    shift = pal_shift(pal, 40)
    rmax = max(w, h) * 0.65
    total = 65
    for c in range(total, 0, -1):
        sentido = 1 if c % 2 == 0 else -1
        vel = 0.02 + c * 0.005
        lrot = t * vel * sentido
        onda = math.sin(t * 3.0 - c * 0.22) * 22
        raio = (rmax / total) * c + onda
        tam = (rmax / total) * 2.6
        nel = 6 + c * 2
        matiz = (t * 25 + c * 18 + shift) % 360
        for i in range(nel):
            ang = -math.pi / 2 + lrot + i * 2 * math.pi / nel
            if c >= 40:
                _olho_pavao(draw, cx, cy, ang, raio, tam * 0.85, matiz)
            elif c >= 18:
                _petala_dentada(draw, cx, cy, ang, raio, tam * 1.6, tam * 0.9, matiz)
            else:
                _dente_afiado(draw, cx, cy, ang, raio, tam, matiz)


# ============================================================ 30 ESTILOS
def _mk_estilos():
    est = [
        ("PULSE SPIRAL FLOW (HTML)",        dict(kind="html_pulse")),
        ("CALEIDOSCOPIO FRACTAL (HTML)",    dict(kind="html_caleido")),
        ("PAVAO 65 CAMADAS (HTML)",         dict(kind="html_pavao")),
        # ---- familia RING (aneis concentricos, estilo foto)
        ("Estrelas Concentricas",  dict(kind="param", fam="ring", elem="star", layers=20, spk=12, inner=0.80, warm=True,  glow=8)),
        ("Pontilhismo Digital",    dict(kind="param", fam="ring", elem="dot",  layers=18, spk=14, inner=0.80, warm=False, glow=10)),
        ("Estrela + Pontos",       dict(kind="param", fam="ring", elem="mix",  layers=22, spk=12, inner=0.78, warm=True,  glow=9)),
        ("Coroa de Espinhos",      dict(kind="param", fam="ring", elem="star", layers=16, spk=24, inner=0.62, warm=False, glow=7)),
        ("Aneis de Fogo",          dict(kind="param", fam="ring", elem="star", layers=20, spk=16, inner=0.72, warm=True,  glow=9)),
        ("Teia Cristalina",        dict(kind="param", fam="ring", elem="star", layers=24, spk=18, inner=0.88, warm=False, glow=6)),
        ("Olho Cosmico",           dict(kind="param", fam="ring", elem="mix",  layers=14, spk=10, inner=0.70, warm=True,  glow=11)),
        # ---- familia ORBIT (elementos ao redor dos aneis)
        ("Pavao Tribal",           dict(kind="param", fam="orbit", elem="pavao",   layers=16, glow=9)),
        ("Petalas Dentadas",       dict(kind="param", fam="orbit", elem="dentada", layers=16, glow=8)),
        ("Flor Classica",          dict(kind="param", fam="orbit", elem="flor",    layers=14, glow=8)),
        ("Dentes Afiados",         dict(kind="param", fam="orbit", elem="dente",   layers=18, glow=6)),
        ("Jardim Mistico",         dict(kind="param", fam="orbit", elem="mista",   layers=18, glow=9)),
        ("Mandala Suave",          dict(kind="param", fam="orbit", elem="estrela", layers=14, glow=8)),
        ("Girassol Infinito",      dict(kind="param", fam="orbit", elem="pavao",   layers=22, glow=9)),
        ("Renda Fina",             dict(kind="param", fam="orbit", elem="dentada", layers=22, glow=6)),
        ("Constelacao",            dict(kind="param", fam="orbit", elem="estrela", layers=20, glow=10)),
    ]
    rng = random.Random(77)
    # ---- NOVAS FAMILIAS de simbolos, totalmente diferentes das anteriores
    novos = [
        ("Vortex Hipnotico",     dict(kind="param", fam="vortex", elem="espiral", layers=20, glow=10)),
        ("Teia de Aranha",       dict(kind="param", fam="web",    elem="teia",    layers=16, spk=16, glow=7)),
        ("Floco de Neve",        dict(kind="param", fam="snow",   elem="cristal", layers=12, spk=6,  glow=9)),
        ("Yantra Sagrado",       dict(kind="param", fam="yantra", elem="triangulo", layers=14, glow=8)),
        ("Labirinto Circular",   dict(kind="param", fam="maze",   elem="anel",    layers=18, glow=6)),
        ("Explosao Estelar",     dict(kind="param", fam="burst",  elem="raio",    layers=22, spk=28, glow=11)),
        ("Ondas Concentricas",   dict(kind="param", fam="wave",   elem="onda",    layers=20, glow=8)),
        ("Colmeia Hexagonal",    dict(kind="param", fam="hex",    elem="hexagono", layers=14, glow=7)),
        ("Rosa dos Ventos",      dict(kind="param", fam="compass", elem="seta",   layers=16, spk=8,  glow=9)),
        ("Mandala Lotus",        dict(kind="param", fam="lotus",  elem="petala",  layers=18, glow=10)),
        ("Engrenagem Mistica",   dict(kind="param", fam="gear",   elem="dente",   layers=16, spk=20, glow=6)),
        ("Portal Dimensional",   dict(kind="param", fam="portal", elem="aro",     layers=24, glow=12)),
    ]
    est += novos
    fams = ["ring", "orbit"]
    ring_elem = ["star", "dot", "mix"]
    orbit_elem = ["pavao", "dentada", "flor", "dente", "estrela", "mista"]
    i = 1
    while len(est) < 46:
        fam = rng.choice(fams)
        if fam == "ring":
            cfg = dict(kind="param", fam="ring",
                       elem=rng.choice(ring_elem),
                       layers=rng.choice([14, 16, 18, 20, 22, 24]),
                       spk=rng.choice([10, 12, 14, 16, 18, 24]),
                       inner=round(rng.uniform(0.6, 0.88), 2),
                       warm=rng.choice([True, False]),
                       glow=rng.choice([6, 7, 8, 9, 10]))
        else:
            cfg = dict(kind="param", fam="orbit",
                       elem=rng.choice(orbit_elem),
                       layers=rng.choice([14, 16, 18, 20, 22]),
                       glow=rng.choice([6, 7, 8, 9, 10]))
        est.append((f"Variacao {i:02d}", cfg))
        i += 1
    return est


ESTILOS = _mk_estilos()                     # 30
ESTILOS_NOMES = [n for n, _ in ESTILOS]
ESTILOS_MAP = {n: c for n, c in ESTILOS}


def render_novos(draw, t, w, h, pal, cfg):
    """símbolos totalmente novos: vortex, teia, floco, yantra, labirinto,
    explosão, ondas, colmeia, bússola, lótus, engrenagem, portal."""
    cx, cy = w / 2, h / 2
    fam = cfg["fam"]
    layers = cfg.get("layers", 18)
    spk = cfg.get("spk", 12)
    rmax = min(w, h) * 0.46

    def col(i, ratio, a=None):
        hue = pal_hue(pal, i, t)
        return hsla(hue, 1.0, 0.6, a if a is not None else (0.3 + ratio * 0.7))

    if fam == "vortex":  # espiral hipnótica
        for i in range(220):
            fr = i / 220
            ang = fr * math.pi * 10 + t * 0.8
            r = rmax * fr
            x, y = cx + r * math.cos(ang), cy + r * math.sin(ang)
            s = 2 + fr * 4
            draw.ellipse([x-s, y-s, x+s, y+s], fill=col(i, fr))
    elif fam == "web":  # teia de aranha
        for ring in range(1, layers + 1):
            r = rmax * ring / layers
            pts = []
            for k in range(spk):
                a = t * 0.1 + k * 2 * math.pi / spk
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
            for k in range(spk):
                draw.line([pts[k], pts[(k+1) % spk]], fill=col(ring, ring/layers), width=2)
        for k in range(spk):
            a = t * 0.1 + k * 2 * math.pi / spk
            draw.line([(cx, cy), (cx + rmax*math.cos(a), cy + rmax*math.sin(a))],
                      fill=col(k, 1.0, 0.5), width=1)
    elif fam == "snow":  # floco de neve (simetria 6)
        for arm in range(6):
            base = t * 0.2 + arm * math.pi / 3
            for i in range(1, layers + 1):
                fr = i / layers
                r = rmax * fr
                x, y = cx + r*math.cos(base), cy + r*math.sin(base)
                br = 8 * (1 - fr) + 3
                for s in (-1, 1):
                    ba = base + s * 0.4
                    draw.line([(x, y), (x + br*3*math.cos(ba), y + br*3*math.sin(ba))],
                              fill=col(i, fr), width=2)
                draw.ellipse([x-br, y-br, x+br, y+br], outline=col(i, fr), width=2)
    elif fam == "yantra":  # triângulos sagrados entrelaçados
        for i in range(layers):
            fr = 1 - i / layers
            r = rmax * fr
            rot = t * 0.15 + (i * 0.3)
            for flip in (0, math.pi):
                pts = [(cx + r*math.cos(rot+flip+k*2*math.pi/3),
                        cy + r*math.sin(rot+flip+k*2*math.pi/3)) for k in range(3)]
                draw.polygon(pts, outline=col(i, fr), width=2)
    elif fam == "maze":  # labirinto circular
        for i in range(1, layers + 1):
            r = rmax * i / layers
            gap = (t * 0.3 + i) % (2 * math.pi)
            draw.arc([cx-r, cy-r, cx+r, cy+r], math.degrees(gap),
                     math.degrees(gap) + 300, fill=col(i, i/layers), width=3)
    elif fam == "burst":  # explosão estelar
        for k in range(spk):
            a = t * 0.4 + k * 2 * math.pi / spk
            r = rmax * (0.6 + 0.4 * math.sin(t * 3 + k))
            draw.line([(cx, cy), (cx + r*math.cos(a), cy + r*math.sin(a))],
                      fill=col(k, 1.0), width=2)
            draw.ellipse([cx+r*math.cos(a)-4, cy+r*math.sin(a)-4,
                          cx+r*math.cos(a)+4, cy+r*math.sin(a)+4], fill=col(k, 1.0))
    elif fam == "wave":  # ondas concêntricas
        for i in range(1, layers + 1):
            fr = i / layers
            r = abs(rmax * fr + math.sin(t * 3 - i * 0.5) * 12)
            if r < 2:
                continue
            draw.ellipse([cx-r, cy-r, cx+r, cy+r], outline=col(i, fr), width=2)
    elif fam == "hex":  # colmeia hexagonal
        for ring in range(1, layers + 1):
            r = rmax * ring / layers
            rot = t * 0.1
            pts = [(cx + r*math.cos(rot+k*math.pi/3), cy + r*math.sin(rot+k*math.pi/3))
                   for k in range(6)]
            draw.polygon(pts, outline=col(ring, ring/layers), width=2)
    elif fam == "compass":  # rosa dos ventos
        for k in range(spk):
            a = t * 0.15 + k * 2 * math.pi / spk
            r = rmax * (0.9 if k % 2 == 0 else 0.5)
            pts = [(cx + r*math.cos(a), cy + r*math.sin(a)),
                   (cx + 18*math.cos(a+1.4), cy + 18*math.sin(a+1.4)),
                   (cx + 18*math.cos(a-1.4), cy + 18*math.sin(a-1.4))]
            draw.polygon(pts, fill=col(k, 1.0, 0.7), outline=col(k, 1.0))
    elif fam == "lotus":  # pétalas de lótus
        for ring in range(layers, 0, -1):
            fr = ring / layers
            r = rmax * fr
            n = 8 + ring
            for k in range(n):
                a = t * 0.1 + k * 2 * math.pi / n
                px, py = cx + r*0.6*math.cos(a), cy + r*0.6*math.sin(a)
                pts = [(px, py),
                       (cx + r*math.cos(a-0.15), cy + r*math.sin(a-0.15)),
                       (cx + r*1.1*math.cos(a), cy + r*1.1*math.sin(a)),
                       (cx + r*math.cos(a+0.15), cy + r*math.sin(a+0.15))]
                draw.polygon(pts, outline=col(ring, fr), width=1)
    elif fam == "gear":  # engrenagem
        for i in range(1, layers + 1):
            r = rmax * i / layers
            n = spk
            for k in range(n):
                a = t * 0.2 * (1 if i % 2 else -1) + k * 2 * math.pi / n
                r2 = r + (8 if k % 2 == 0 else -8)
                draw.line([(cx + r*math.cos(a), cy + r*math.sin(a)),
                           (cx + r2*math.cos(a+0.1), cy + r2*math.sin(a+0.1))],
                          fill=col(i, i/layers), width=3)
            draw.ellipse([cx-r, cy-r, cx+r, cy+r], outline=col(i, i/layers), width=1)
    elif fam == "portal":  # portal dimensional
        for i in range(layers):
            fr = 1 - i / layers
            r = rmax * fr
            rot = t * (0.5 + i * 0.05)
            draw.arc([cx-r, cy-r, cx+r, cy+r], math.degrees(rot),
                     math.degrees(rot) + 200, fill=col(i, fr), width=3)
            draw.arc([cx-r, cy-r, cx+r, cy+r], math.degrees(rot) + 180,
                     math.degrees(rot) + 380, fill=col(i+3, fr), width=2)
    _nucleo_dourado(draw, cx, cy, 26 + math.sin(t * 6) * 5, pal_shift(pal, 45))


def render_param(draw, t, w, h, pal, cfg):
    cx, cy = w / 2, h / 2
    layers = cfg.get("layers", 18)
    fam = cfg["fam"]
    # ---- NOVAS FAMILIAS (simbolos totalmente diferentes)
    if fam in ("vortex", "web", "snow", "yantra", "maze", "burst", "wave",
               "hex", "compass", "lotus", "gear", "portal"):
        render_novos(draw, t, w, h, pal, cfg)
        return
    if cfg["fam"] == "ring":
        rmax = min(w, h) * 0.44
        elem = cfg["elem"]
        inner = cfg.get("inner", 0.78)
        warm = cfg.get("warm", False)
        for i in range(layers, 0, -1):
            ratio = i / layers
            radius = rmax * ratio
            wave = math.sin(t * 4.0 + i * 0.4) * (14 * (1.2 - ratio))
            cur = radius + wave
            rot = (t * 0.12 if i % 2 == 0 else -t * 0.10) * (1 + (layers - i) * 0.04)
            hue = pal_hue(pal, i, t)
            if warm and i in (layers - 3, layers - 7, layers - 11):
                hue = (25 + math.sin(t * 2) * 6) % 360
            col = hsla(hue, 1.0, 0.6, 0.28 + ratio * 0.72)
            spikes = 12 + (((layers - i) // 2) * 4)
            if i < 4:
                spikes = 12
            use = elem
            if elem == "mix":
                use = "dot" if i % 4 == 0 else "star"
            if use == "dot":
                _dotted_ring(draw, cx, cy, cur, spikes * 3, 2.4 + ratio * 2, rot, col)
            else:
                _star_ring(draw, cx, cy, spikes, cur, cur * inner, rot, col, 2 if ratio < .6 else 3)
        _nucleo_dourado(draw, cx, cy, 30 + math.sin(t * 6) * 5, pal_shift(pal, 45))
    else:  # orbit
        rmax = min(cx, cy) * 0.96
        elem = cfg["elem"]
        for c in range(layers, 0, -1):
            sentido = 1 if c % 2 == 0 else -1
            giros = 1 if c % 3 else 2
            ang0 = t * 0.12 * giros * sentido + c * 0.4
            onda = math.sin(t * 2 - c * 0.3) * rmax * 0.02
            raio = (rmax / layers) * c * 0.92 + onda
            tam = (rmax / layers) * 1.9
            nel = min(6 + c * 2, 30)
            hue = pal_hue(pal, c, t)
            fr = c / layers
            for i in range(nel):
                ang = -math.pi / 2 + ang0 + i * 2 * math.pi / nel
                use = elem
                if elem == "mista":
                    use = ("pavao" if fr > 0.72 else "dentada" if fr > 0.38 else "estrela")
                if use == "pavao":
                    _olho_pavao(draw, cx, cy, ang, raio, tam * 0.7, hue)
                elif use in ("dentada", "flor"):
                    comp = tam * (1.1 if use == "flor" else 1.35)
                    larg = tam * (0.42 if use == "flor" else 0.55)
                    _petala_dentada(draw, cx, cy, ang, raio, comp, larg, hue)
                elif use == "dente":
                    _dente_afiado(draw, cx, cy, ang, raio, tam * 0.9, hue)
                else:
                    _estrela_elem(draw, cx, cy, ang, raio, tam * 0.8, hue)


# ============================================================ COMPOSICAO (glow + fundo)
def _desenha_conteudo(t, w, h, pal, estilo_cfg, fundo_cfg):
    """retorna (bgl, ink, glow_radius): camadas transparentes RGBA."""
    bgl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ink = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if fundo_cfg is not None:
        desenhar_fundo(ImageDraw.Draw(bgl), t, w, h, fundo_cfg)
    dk = estilo_cfg["kind"]
    di = ImageDraw.Draw(ink)
    glow = 8
    if dk == "html_pulse":
        render_pulse(di, t, w, h, pal); glow = 10
    elif dk == "html_caleido":
        render_caleido(di, t, w, h, pal); glow = 9
    elif dk == "html_pavao":
        render_pavao65(di, t, w, h, pal); glow = 8
    else:
        render_param(di, t, w, h, pal, estilo_cfg); glow = estilo_cfg.get("glow", 8)
    return bgl, ink, glow


def montar_cena(cena, t, w, h, pal, estilo_cfg, fundo_cfg, fade):
    """LIVE: aplica rastro (escurece a cena) e desenha por cima. Devolve RGB."""
    preto = Image.new("RGBA", (w, h), FUNDO_BASE + (255,))
    cena = Image.blend(cena, preto, fade)                 # trail (igual fillRect rgba)
    bgl, ink, g = _desenha_conteudo(t, w, h, pal, estilo_cfg, fundo_cfg)
    cena.alpha_composite(bgl)
    cena.alpha_composite(ink.filter(ImageFilter.GaussianBlur(g)))
    cena.alpha_composite(ink)
    return cena


def montar_quadro(t, w, h, pal, estilo_cfg, fundo_cfg):
    """LOOP: quadro isolado (sem rastro). Devolve RGB."""
    cena = Image.new("RGBA", (w, h), FUNDO_BASE + (255,))
    bgl, ink, g = _desenha_conteudo(t, w, h, pal, estilo_cfg, fundo_cfg)
    cena.alpha_composite(bgl)
    cena.alpha_composite(ink.filter(ImageFilter.GaussianBlur(g)))
    cena.alpha_composite(ink)
    return cena.convert("RGB")


# ============================================================ DADOS (numeros reais)
def _reais():
    if pd is None:
        return []
    try:
        df = pd.read_excel(HIST, engine="openpyxl")
    except Exception:
        return []
    jogos = []
    for _, r in df.iterrows():
        ns = r.get("Números Sorteados", "")
        if isinstance(ns, str):
            nums = [int(x) for x in ns.replace(";", ",").split(",")
                    if x.strip().isdigit() and 1 <= int(x) <= 60]
            if len(nums) == 6:
                jogos.append(nums)
    return jogos


# ============================================================ APP
class MandalaTranse(tk.Toplevel):
    def __init__(self, master=None):
        super().__init__(master)
        self.title("🌀 MANDALA SUPREMA v5 — motores")
        self.geometry("1180x820")
        self.configure(bg="#04040a")
        self.jogos = _reais()
        self._job = None
        self._t = 0.0
        self._cheia = False
        self._frames = []
        self._frame_i = 0
        self._cena = None            # acumulador RGBA (trail ao vivo)
        self._render_wh = (0, 0)

        top = tk.Frame(self, bg="#0e0e1a"); top.pack(fill="x")
        top2 = tk.Frame(self, bg="#0e0e1a"); top2.pack(fill="x")

        def L(f, txt):
            tk.Label(f, text=txt, fg="#bbb", bg="#0e0e1a").pack(side="left", padx=(8, 2))

        tk.Button(top, text="⟵ VOLTAR", font=("Arial", 10, "bold"),
                  command=self._voltar).pack(side="left", padx=4, pady=3)
        tk.Button(top, text="⏸/▶", command=self._toggle).pack(side="left")
        L(top, "Modo:")
        self.modo = tk.StringVar(value="AO VIVO (fiel)")
        ttk.Combobox(top, textvariable=self.modo, width=16, state="readonly",
                     values=["AO VIVO (fiel)", "LOOP LEVE (pre-render)"]).pack(side="left")
        tk.Button(top, text="🎬 RENDERIZAR LOOP", bg="#3b2a55", fg="white",
                  command=self._render_loop).pack(side="left", padx=4)
        tk.Button(top, text="💾 GRAVAR VÍDEO", bg="#2a553b", fg="white",
                  command=self._gravar_video).pack(side="left", padx=2)
        L(top, "Cores:")
        self.paleta = tk.StringVar(value="Ciano-Ouro (foto original)")
        ttk.Combobox(top, textvariable=self.paleta, values=list(PALETAS),
                     width=22, state="readonly").pack(side="left")
        L(top, "Estilo:")
        self.estilo = tk.StringVar(value=ESTILOS_NOMES[0])
        ttk.Combobox(top, textvariable=self.estilo, values=ESTILOS_NOMES, width=26,
                     state="readonly").pack(side="left")
        tk.Button(top, text="🎲 ALEATORIO", bg="#2a2a44", fg="white",
                  command=self._aleatorio).pack(side="right", padx=6)
        tk.Button(top, text="⛶ TELA CHEIA", command=self._tela_cheia).pack(side="right")

        L(top2, "Vel:")
        self.vel = tk.DoubleVar(value=1.0)
        # barra DUAS VEZES MAIOR e com faixa ampliada
        tk.Scale(top2, from_=0.1, to=6.0, resolution=0.1, orient="horizontal",
                 variable=self.vel, length=200, bg="#0e0e1a", fg="white",
                 highlightthickness=0, troughcolor="#2a2a44").pack(side="left")
        tk.Button(top2, text="－", width=2, bg="#2a2a44", fg="white",
                  command=lambda: self.vel.set(max(0.1, round(self.vel.get()-0.3, 1)))).pack(side="left")
        tk.Button(top2, text="＋", width=2, bg="#2a2a44", fg="white",
                  command=lambda: self.vel.set(min(6.0, round(self.vel.get()+0.3, 1)))).pack(side="left")
        tk.Button(top2, text="⏪ lento", bg="#22223a", fg="white",
                  command=lambda: self.vel.set(0.3)).pack(side="left", padx=(2, 0))
        tk.Button(top2, text="rápido ⏩", bg="#22223a", fg="white",
                  command=lambda: self.vel.set(4.0)).pack(side="left")
        # RASTRO com liga/desliga fixo
        L(top2, "Rastro:")
        self.rastro_on = tk.BooleanVar(value=True)
        tk.Checkbutton(top2, text="ligado", variable=self.rastro_on, fg="#bbb",
                       bg="#0e0e1a", selectcolor="#2a2a44", activebackground="#0e0e1a",
                       command=self._reset_cena).pack(side="left")
        self.fade = tk.DoubleVar(value=0.12)
        tk.Scale(top2, from_=0.03, to=0.5, resolution=0.01, orient="horizontal",
                 variable=self.fade, length=90, bg="#0e0e1a", fg="white",
                 highlightthickness=0).pack(side="left")
        L(top2, "Fundo:")
        self.fundo_tipo = tk.StringVar(value=FUNDOS_NOMES[1])   # 1o fundo (nao 'off')
        ttk.Combobox(top2, textvariable=self.fundo_tipo, values=FUNDOS_NOMES,
                     width=20, state="readonly").pack(side="left")
        L(top2, "Numeros:")
        self.mostra_num = tk.StringVar(value="sutil")
        ttk.Combobox(top2, textvariable=self.mostra_num, values=["off", "sutil", "forte"],
                     width=6, state="readonly").pack(side="left")
        L(top2, "Camadas(nums):")
        self.ncam = tk.IntVar(value=14)
        tk.Scale(top2, from_=6, to=24, orient="horizontal", variable=self.ncam,
                 length=80, bg="#0e0e1a", fg="white", highlightthickness=0).pack(side="left")
        L(top2, "Respira:")
        self.respira_modo = tk.StringVar(value="4-7-8 (relaxar)")
        ttk.Combobox(top2, textvariable=self.respira_modo,
                     values=["off"] + list(RESPIRACOES), width=15,
                     state="readonly").pack(side="left")

        self.cv = tk.Canvas(self, bg="#04040a", highlightthickness=0)
        self.cv.pack(fill="both", expand=True)
        self.bind("<Escape>", lambda e: self._tela_cheia(False))
        self.protocol("WM_DELETE_WINDOW", self._voltar)

        if not TEM_PIL:
            messagebox.showwarning("Pillow", "Pillow nao instalado (pip install pillow). "
                                   "O render fiel depende dele.")
        self._tk_img = None
        self._job = self.after(60, self._frame)

    # ---------- helpers de estado
    def _estilo_cfg(self):
        return ESTILOS_MAP.get(self.estilo.get(), ESTILOS[0][1])

    def _fundo_cfg(self):
        nome = self.fundo_tipo.get()
        return None if nome == "off" else FUNDOS_MAP.get(nome)

    def _pal(self):
        return PALETAS.get(self.paleta.get())

    def _dims(self):
        w = self.cv.winfo_width() or 1160
        h = self.cv.winfo_height() or 720
        # em tela cheia, usa o tamanho real (sem teto). Fora dela, teto generoso.
        if self._cheia:
            return max(300, w), max(300, h)
        return max(300, min(w, 1920)), max(300, min(h, 1200))

    # ---------- overlay (numeros + respiracao) ao vivo sobre a imagem
    def _overlay_vivo(self, w, h):
        cx, cy = w / 2, h / 2
        rmax = min(cx, cy) * 0.96
        ncam = int(self.ncam.get())
        modo = self.mostra_num.get()
        if modo != "off" and self.jogos:
            corn = "#6b6b85" if modo == "sutil" else "#e8e8f2"
            fonte = ("Consolas", 9) if modo == "sutil" else ("Consolas", 11, "bold")
            jogos = self.jogos[-ncam:][::-1]
            for c in range(1, min(ncam, len(jogos)) + 1):
                raio = (rmax / ncam) * c * 0.92
                for j, n in enumerate(jogos[c - 1]):
                    a = -self._t * 0.05 + j * math.pi / 3 + c * 0.4
                    self.cv.create_text(cx + raio * math.cos(a), cy + raio * math.sin(a),
                                        text=f"{n:02d}", fill=corn, font=fonte)
        fr2, txt = fase_respiracao(self._t, self.respira_modo.get())
        if fr2 is not None:
            hueN = (self._t * 10 + 90) % 360
            r, g, b, _ = hsla(hueN, 1.0, 0.6, 1.0)
            rr = 16 + 36 * fr2
            self.cv.create_oval(cx - rr, cy - rr, cx + rr, cy + rr,
                                fill="#07070f", outline=f"#{r:02x}{g:02x}{b:02x}", width=3)
            self.cv.create_text(cx, cy, text=txt, fill="white", font=("Arial", 10, "bold"))

    # ---------- PRE-RENDER (LOOP)
    def _render_loop(self):
        if not TEM_PIL:
            messagebox.showwarning("LOOP", "Pillow nao instalado.")
            return
        self._stop()
        w, h = self._dims()
        pal = self._pal(); ecfg = self._estilo_cfg(); fcfg = self._fundo_cfg()
        frames = []
        for f in range(NFRAMES):
            t = 2 * math.pi * f / NFRAMES * 3.2       # ~ um giro completo
            img = montar_quadro(t, w, h, pal, ecfg, fcfg)
            frames.append(ImageTk.PhotoImage(img))
            if f % 6 == 0:
                self.title(f"🌀 RENDERIZANDO... {int(100*f/NFRAMES)}%")
                self.update_idletasks()
        self._frames = frames
        self._frame_i = 0
        self.title("🌀 MANDALA SUPREMA v5 — LOOP pronto")
        self.modo.set("LOOP LEVE (pre-render)")
        self._job = self.after(10, self._frame)

    # ---------- quadro principal
    def _frame(self):
        w, h = self._dims()
        self.cv.delete("all")
        if self.modo.get().startswith("LOOP") and self._frames:
            img = self._frames[self._frame_i % len(self._frames)]
            self.cv.create_image(w // 2, h // 2, image=img)
            # LOOP avança 1 quadro fixo; a velocidade controla o ATRASO, não o passo
            self._frame_i += 1
            atraso = max(12, int(60 / max(0.1, float(self.vel.get()))))
        elif TEM_PIL:
            if self._cena is None or self._render_wh != (w, h):
                self._cena = Image.new("RGBA", (w, h), FUNDO_BASE + (255,))
                self._render_wh = (w, h)
            # rastro desligado => fade total (limpa cada quadro), ligado => fade suave
            fade = float(self.fade.get()) if self.rastro_on.get() else 1.0
            self._cena = montar_cena(self._cena, self._t, w, h, self._pal(),
                                     self._estilo_cfg(), self._fundo_cfg(), fade)
            self._tk_img = ImageTk.PhotoImage(self._cena.convert("RGB"))
            self.cv.create_image(w // 2, h // 2, image=self._tk_img)
            atraso = 45
        else:
            self.cv.create_text(w // 2, h // 2, text="Instale Pillow para o render fiel.",
                                fill="white")
            atraso = 200
        self._overlay_vivo(w, h)
        if self._job is not None:
            self._t += 0.05 * float(self.vel.get())
            self._job = self.after(atraso, self._frame)

    def _reset_cena(self):
        self._cena = None

    # ---------- controles
    def _aleatorio(self):
        rd = random
        self.paleta.set(rd.choice(list(PALETAS)))
        self.estilo.set(rd.choice(ESTILOS_NOMES))
        self.fundo_tipo.set(rd.choice(FUNDOS_NOMES[1:]))     # nunca 'off'
        self.respira_modo.set(rd.choice(["off"] + list(RESPIRACOES)))
        self.vel.set(round(rd.uniform(0.5, 3.0), 1))
        # só randomiza a intensidade do rastro SE ele estiver ligado;
        # se o Doug desligou o rastro, o aleatório mantém desligado
        if self.rastro_on.get():
            self.fade.set(round(rd.uniform(0.06, 0.2), 2))
        self._cena = None
        if self.modo.get().startswith("LOOP"):
            self.modo.set("AO VIVO (fiel)")
            self._frames = []

    def _toggle(self):
        if self._job is None:
            self._job = self.after(10, self._frame)
        else:
            self._stop()

    def _stop(self):
        if self._job:
            self.after_cancel(self._job)
        self._job = None

    def _tela_cheia(self, ligar=None):
        self._cheia = (not self._cheia) if ligar is None else ligar
        try:
            self.attributes("-fullscreen", self._cheia)
        except Exception:
            pass
        # força o canvas a re-medir e reinicia a cena no novo tamanho
        self._cena = None
        self.update_idletasks()
        try:
            self.cv.update_idletasks()
        except Exception:
            pass

    def _gravar_video(self):
        """grava a mandala em looping e salva na pasta do projeto (GIF/MP4)."""
        if not TEM_PIL:
            messagebox.showwarning("Gravar", "Pillow não instalado.")
            return
        from tkinter import simpledialog
        segundos = simpledialog.askinteger("Gravar vídeo",
                                           "Duração do loop (segundos):",
                                           initialvalue=6, minvalue=2, maxvalue=30)
        if not segundos:
            return
        self._stop()
        w, h = self._dims()
        pal, ecfg, fcfg = self._pal(), self._estilo_cfg(), self._fundo_cfg()
        fps = 20
        total = segundos * fps
        quadros = []
        # um giro completo e contínuo (loop perfeito)
        for f in range(total):
            t = 2 * math.pi * f / total * 3.2
            img = montar_quadro(t, w, h, pal, ecfg, fcfg).convert("RGB")
            quadros.append(img)
            if f % 8 == 0:
                self.title(f"🌀 GRAVANDO... {int(100*f/total)}%")
                self.update_idletasks()
        # pasta de saída no projeto
        out_dir = os.path.join(BASE, "Resultado", "MANDALAS_VIDEO")
        os.makedirs(out_dir, exist_ok=True)
        import datetime as _dt
        stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        # tenta MP4 (imageio), cai para GIF (Pillow) se faltar codec
        salvo = None
        try:
            import imageio
            import numpy as _np
            mp4 = os.path.join(out_dir, f"mandala_{stamp}.mp4")
            with imageio.get_writer(mp4, fps=fps, macro_block_size=1) as wtr:
                for im in quadros:
                    wtr.append_data(_np.array(im))
            salvo = mp4
        except Exception:
            gif = os.path.join(out_dir, f"mandala_{stamp}.gif")
            quadros[0].save(gif, save_all=True, append_images=quadros[1:],
                            duration=int(1000/fps), loop=0, optimize=True)
            salvo = gif
        self.title("🌀 MANDALA SUPREMA v5 — motores")
        self._job = self.after(10, self._frame)
        messagebox.showinfo("Vídeo salvo", f"Salvo em:\n{salvo}")

    def _voltar(self):
        self._stop()
        self._frames = []
        self._cena = None
        try:
            if self.master is not None:
                self.master.deiconify(); self.master.lift()
        except Exception:
            pass
        self.destroy()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    root = tk.Tk(); root.withdraw()
    MandalaTranse(root).mainloop()
