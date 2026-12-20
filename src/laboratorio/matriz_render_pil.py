# -*- coding: utf-8 -*-
"""
matriz_render_pil.py — o VISUAL do site para a Matriz Viva
===========================================================
O matplotlib desenha "chapado": linhas finas, sem brilho, cores foscas.
O site fica bonito porque usa globalCompositeOperation='lighter' — a luz das
ondas SOMA onde elas se cruzam, e tudo tem glow.

Aqui reproduzimos isso com PIL: cada camada (ondas, nós, números) é composta
com ImageChops.add (= somar luz) e GaussianBlur (= brilho). O resultado é uma
imagem que a tela VISAO exibe via ax.imshow(), mantendo PLAY / GIF / técnicas /
slider intactos.
"""
import math

try:
    from PIL import Image, ImageDraw, ImageChops, ImageFilter, ImageFont
    TEM_PIL = True
except Exception:
    TEM_PIL = False

MATRIX_COLS = 10
MATRIX_ROWS = 6
FUNDO = (4, 5, 12)
CORES_JOGOS = ["#ffcf5c", "#ff5c8a", "#5cd6ff", "#8bff5c", "#c98bff", "#ff8b3d"]


def _hex2rgb(h):
    if not isinstance(h, str):
        return tuple(int(c) for c in h[:3])
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _mul(c, a):
    a = max(0.0, min(1.0, a))
    return (int(c[0] * a), int(c[1] * a), int(c[2] * a))


_FONT_CACHE = {}


def _fonte(px):
    px = max(8, int(px))
    if px in _FONT_CACHE:
        return _FONT_CACHE[px]
    import os as _o
    f = None
    for p in ["C:/Windows/Fonts/consolab.ttf", "C:/Windows/Fonts/consola.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"]:
        try:
            if _o.path.exists(p):
                f = ImageFont.truetype(p, px)
                break
        except Exception:
            pass
    if f is None:
        try:
            f = ImageFont.truetype("DejaVuSansMono.ttf", px)
        except Exception:
            f = ImageFont.load_default()
    _FONT_CACHE[px] = f
    return f


def _vertices(x, y, r, forma):
    if forma == "Círculo":
        return None
    n = {"Hexágono": 6, "Quadrado": 4, "Triângulo": 3, "Estrela": 5}.get(forma, 6)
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


def render_cena(W, H, pos, ondas_ativas=None, por_jogo=None, forma="Círculo",
                nos=None, tecnicas=None, freq=None, glow=1.0, tam_num=1.0):
    """desenha a Matriz Viva como no site e devolve uma PIL.Image (RGB).

    pos           {dezena: (x, y)} em unidades da matriz (x 0..10, y 0..6)
    ondas_ativas  [(dezena, raio, alpha, cor_idx)]  raio em unidades da matriz
    por_jogo      [(cor_idx, set(dezenas), rotulo)]
    nos           [(x, y, alpha)]  em unidades da matriz
    tecnicas      [(nome, cor_hex, [dezenas])]
    freq          [61] contagem por dezena (mapa de calor), ou None
    """
    if not TEM_PIL:
        return None
    W, H = int(W), int(H)
    esc = min(W / (MATRIX_COLS + 2.4), H / (MATRIX_ROWS + 2.4))
    ox = (W - MATRIX_COLS * esc) / 2
    oy = (H - MATRIX_ROWS * esc) / 2

    def P(x, y):
        return (ox + x * esc, oy + y * esc)

    base = Image.new("RGB", (W, H), FUNDO)

    # ---------- mapa de calor (frequência)
    if freq:
        fmax = max(freq[1:]) or 1
        dh = ImageDraw.Draw(base)
        for n, xy in pos.items():
            px, py = P(*xy)
            r = esc * 0.42
            a = (freq[n] / fmax) * 0.20
            dh.ellipse([px - r, py - r, px + r, py + r], fill=_mul((255, 207, 92), a))

    # ---------- ONDAS: camada somada com brilho (o 'lighter' do site)
    camada = Image.new("RGB", (W, H), (0, 0, 0))
    dw = ImageDraw.Draw(camada)
    for n, r, a, ck in (ondas_ativas or []):
        if n not in pos:
            continue
        px, py = P(*pos[n])
        rr = r * esc
        if rr < 1:
            continue
        cor = _mul(_hex2rgb(CORES_JOGOS[ck % len(CORES_JOGOS)]), min(1.0, a))
        if forma == "Círculo":
            dw.ellipse([px - rr, py - rr, px + rr, py + rr], outline=cor, width=2)
        else:
            v = _vertices(pos[n][0], pos[n][1], r, forma)
            if v:
                dw.polygon([P(*p) for p in v], outline=cor)
    if glow > 0:
        halo = camada.filter(ImageFilter.GaussianBlur(4 * glow))
        camada = ImageChops.add(camada, Image.eval(halo, lambda v: int(v * .8)))
    base = ImageChops.add(base, camada)

    # ---------- nós de encontro (com brilho)
    if nos:
        cn = Image.new("RGB", (W, H), (0, 0, 0))
        dn = ImageDraw.Draw(cn)
        for (nx, ny, na) in nos:
            px, py = P(nx, ny)
            c = _mul((255, 226, 122), min(1.0, na))
            dn.ellipse([px - 2.6, py - 2.6, px + 2.6, py + 2.6], fill=c)
        cn = ImageChops.add(cn, cn.filter(ImageFilter.GaussianBlur(3)))
        base = ImageChops.add(base, cn)

    # ---------- conexões entre as dezenas de cada jogo
    cl = Image.new("RGB", (W, H), (0, 0, 0))
    dl = ImageDraw.Draw(cl)
    for ck, dez, _ in (por_jogo or []):
        cor = _mul(_hex2rgb(CORES_JOGOS[ck % len(CORES_JOGOS)]), .30)
        pts = [P(*pos[n]) for n in dez if n in pos]
        for i in range(len(pts)):
            for j in range(i + 1, len(pts)):
                dl.line([pts[i], pts[j]], fill=cor, width=1)
    base = ImageChops.add(base, cl)

    # ---------- técnicas (anéis com o marcador/cor próprios)
    if tecnicas:
        ct = Image.new("RGB", (W, H), (0, 0, 0))
        dt = ImageDraw.Draw(ct)
        for ti, (nome, cor_hex, dez) in enumerate(tecnicas):
            cor = _hex2rgb(cor_hex)
            for n in dez:
                if n not in pos:
                    continue
                px, py = P(*pos[n])
                r = esc * (0.44 + ti * 0.05)
                dt.ellipse([px - r, py - r, px + r, py + r], outline=_mul(cor, .95),
                           width=2)
        base = ImageChops.add(base, ct)

    # ---------- números (grandes e com brilho para os sorteados)
    dn2 = ImageDraw.Draw(base)
    f_pq = _fonte(esc * 0.30 * tam_num)
    f_gr = _fonte(esc * 0.46 * tam_num)
    brilho = Image.new("RGB", (W, H), (0, 0, 0))
    db = ImageDraw.Draw(brilho)
    for n in range(1, 61):
        if n not in pos:
            continue
        px, py = P(*pos[n])
        hits = [ck for ck, dez, _ in (por_jogo or []) if n in dez]
        if hits:
            cor = _hex2rgb(CORES_JOGOS[hits[0] % len(CORES_JOGOS)])
            for ki, ck in enumerate(hits):
                c2 = _hex2rgb(CORES_JOGOS[ck % len(CORES_JOGOS)])
                r = esc * (0.30 + ki * 0.13)
                db.ellipse([px - r, py - r, px + r, py + r], outline=c2, width=3)
            db.text((px, py), f"{n:02d}", fill=cor, font=f_gr, anchor="mm")
        else:
            dn2.text((px, py), f"{n:02d}", fill=(120, 130, 168), font=f_pq, anchor="mm")
    if glow > 0:
        halo = brilho.filter(ImageFilter.GaussianBlur(6 * glow))
        base = ImageChops.add(base, Image.eval(halo, lambda v: int(v * .75)))
    base = ImageChops.add(base, brilho)
    return base
