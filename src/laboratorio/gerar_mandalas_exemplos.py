# -*- coding: utf-8 -*-
"""
gerar_mandalas_exemplos.py
============================
Gera 100 EXEMPLOS de mandala (PNG) com GEOMETRIAS VARIADAS — ovais,
QUADRADOS, TRIANGULOS, losangos e estrelas em camadas — para o Doug
escolher os estilos favoritos ANTES do proximo ajuste do codigo da
mandala de transe. Salva em Resultado/mandalas_exemplos/ + CATALOGO.md
com os parametros de cada uma (para reproduzir o estilo escolhido).

Uso: python src/laboratorio/gerar_mandalas_exemplos.py
"""
import os, math, random
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Circle

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(BASE, "Resultado", "mandalas_exemplos")
os.makedirs(OUT, exist_ok=True)

PALETAS = {
    "VioletaNeon": ["#b026ff", "#7b2ff7", "#e040fb", "#9d4edd", "#c77dff", "#ff6ec7"],
    "Fogo":        ["#ff1744", "#ff6d00", "#ffc400", "#ff3d00", "#ffd740", "#ff8a80"],
    "Agua":        ["#00e5ff", "#2979ff", "#18ffff", "#00b0ff", "#80d8ff", "#651fff"],
    "Floresta":    ["#00e676", "#76ff03", "#1de9b6", "#c6ff00", "#69f0ae", "#eeff41"],
    "ArcoIris":    ["#ff1744", "#ff9100", "#ffea00", "#00e676", "#2979ff", "#d500f9"],
    "RosaChoque":  ["#ff4da6", "#ff80ab", "#f50057", "#ff8a80", "#ea80fc", "#ff5abf"],
}
FORMAS = ["oval", "quadrado", "triangulo", "losango", "estrela"]


def pts_forma(forma, cx, cy, ang, r0, r1, larg):
    """vertices da 'petala' na direcao ang, entre raios r0 e r1."""
    ca, sa = math.cos(ang), math.sin(ang)
    px, py = -sa, ca                      # perpendicular
    b = (cx + r0 * ca, cy + r0 * sa)      # base
    t = (cx + r1 * ca, cy + r1 * sa)      # ponta
    m = (cx + (r0 + r1) / 2 * ca, cy + (r0 + r1) / 2 * sa)
    l = (m[0] - larg * px * -1, m[1] - larg * py * -1)
    r = (m[0] + larg * px * -1, m[1] + larg * py * -1)
    if forma == "oval":      # losango suave (aproxima oval no contorno)
        m1 = ((b[0]+m[0])/2 + larg*.7*px, (b[1]+m[1])/2 + larg*.7*py)
        m2 = ((t[0]+m[0])/2 + larg*.7*px, (t[1]+m[1])/2 + larg*.7*py)
        m3 = ((t[0]+m[0])/2 - larg*.7*px, (t[1]+m[1])/2 - larg*.7*py)
        m4 = ((b[0]+m[0])/2 - larg*.7*px, (b[1]+m[1])/2 - larg*.7*py)
        return [b, m1, m2, t, m3, m4]
    if forma == "quadrado":
        return [(b[0]+larg*px, b[1]+larg*py), (t[0]+larg*px, t[1]+larg*py),
                (t[0]-larg*px, t[1]-larg*py), (b[0]-larg*px, b[1]-larg*py)]
    if forma == "triangulo":
        return [(b[0]+larg*px, b[1]+larg*py), (b[0]-larg*px, b[1]-larg*py), t]
    if forma == "losango":
        return [b, (m[0]+larg*px, m[1]+larg*py), t, (m[0]-larg*px, m[1]-larg*py)]
    if forma == "estrela":
        m_in = (cx + (r0 + (r1-r0)*.35) * ca, cy + (r0 + (r1-r0)*.35) * sa)
        m_out = (cx + (r0 + (r1-r0)*.75) * ca, cy + (r0 + (r1-r0)*.75) * sa)
        return [b, (m_in[0]+larg*.9*px, m_in[1]+larg*.9*py),
                (m_out[0]+larg*.35*px, m_out[1]+larg*.35*py), t,
                (m_out[0]-larg*.35*px, m_out[1]-larg*.35*py),
                (m_in[0]-larg*.9*px, m_in[1]-larg*.9*py)]
    return [b, l, t, r]


def _esmaece(hexcor, fator=0.30):
    """versao APAGADA da cor (fundo suave que destaca a frente)."""
    h = hexcor.lstrip('#')
    r, g, b = (int(h[i:i+2], 16) for i in (0, 2, 4))
    return f"#{int(r*fator):02x}{int(g*fator):02x}{int(b*fator):02x}"


def gerar(idx, cfg):
    fig, ax = plt.subplots(figsize=(7, 7), dpi=90)
    fig.patch.set_facecolor("#07070d"); ax.set_facecolor("#07070d")
    ax.set_xlim(-1.05, 1.05); ax.set_ylim(-1.05, 1.05)
    ax.set_aspect("equal"); ax.axis("off")
    cores = PALETAS[cfg["paleta"]]
    ncam = cfg["camadas"]; N = cfg["petalas"]
    # ===== FUNDO: 2-3 mandalas grandes ESMAECIDAS atras (cores fracas,
    # rotacionadas) — destacam as camadas vivas da frente
    if cfg.get("fundo", True):
        for fk in range(cfg.get("fundo_n", 2)):
            fr1 = 1.0 + 0.06 * fk
            fr0 = fr1 * 0.5
            forma_f = cfg["formas"][(fk + 1) % len(cfg["formas"])]
            cor_f = _esmaece(cores[fk % len(cores)], 0.22 + 0.08 * fk)
            ang0 = 0.5 * fk + math.pi / (N * 2)
            for i in range(N):
                a = ang0 + i * 2 * math.pi / N
                pts = pts_forma(forma_f, 0, 0, a, fr0, fr1, (fr1 - fr0) * 0.30)
                ax.add_patch(Polygon(pts, closed=True, fill=False,
                                     edgecolor=cor_f, linewidth=1.1))
    # ===== CALEIDOSCOPIO: repete cada petala em cunhas espelhadas
    espelho = cfg.get("caleidoscopio", False)
    for k in range(ncam):
        fr = (ncam - k) / (ncam + 1.1)
        r1 = fr; r0 = r1 * cfg["r0_fator"]
        forma = cfg["formas"][k % len(cfg["formas"])]
        cor = cores[k % len(cores)]
        base_ang = k * cfg["giro_camada"]
        larg = (r1 - r0) * cfg["larg_fator"]
        sentido = 1 if k % 2 == 0 else -1          # padrões ALTERNADOS
        for i in range(N):
            a = sentido * (base_ang + i * 2 * math.pi / N)
            pts = pts_forma(forma, 0, 0, a, r0, r1, larg)
            ax.add_patch(Polygon(pts, closed=True, fill=False,
                                 edgecolor=cor, linewidth=cfg["espessura"]))
            if espelho:                              # efeito CALEIDOSCOPIO
                pts_m = [(x, -y) for (x, y) in pts]  # espelho vertical
                ax.add_patch(Polygon(pts_m, closed=True, fill=False,
                                     edgecolor=_esmaece(cor, 0.55), linewidth=1.0))
            if cfg["dupla"]:
                pts2 = pts_forma(forma, 0, 0, a + math.pi / N, r0*.92, r1*.86, larg*.55)
                ax.add_patch(Polygon(pts2, closed=True, fill=False,
                                     edgecolor=cores[(k+2) % len(cores)], linewidth=1))
        if cfg["aneis"]:
            rp = r0 * .96
            for i in range(N * 2):
                a = -base_ang + i * math.pi / N
                ax.add_patch(Circle((rp*math.cos(a), rp*math.sin(a)), 0.008,
                                    color=cores[(k+3) % len(cores)]))
    for i in range(10):   # nucleo-flor
        a = i * 2 * math.pi / 10
        pts = pts_forma("losango", 0, 0, a, 0.02, 0.13, 0.035)
        ax.add_patch(Polygon(pts, closed=True, fill=False,
                             edgecolor=cores[0], linewidth=1.6))
    nome = f"mandala_{idx:03d}.png"
    fig.savefig(os.path.join(OUT, nome), facecolor="#07070d",
                bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)
    return nome


def main():
    random.seed(42)
    combos, cat = [], []
    for i in range(100):
        n_formas = random.choice([1, 1, 2, 3])
        cfg = {
            "paleta": random.choice(list(PALETAS)),
            "camadas": random.choice([4, 5, 6, 7]),
            "petalas": random.choice([8, 10, 12, 16, 20, 24]),
            "formas": random.sample(FORMAS, n_formas),
            "r0_fator": random.choice([0.45, 0.55, 0.62]),
            "larg_fator": random.choice([0.18, 0.25, 0.33]),
            "espessura": random.choice([1.4, 2.0, 2.6]),
            "giro_camada": random.choice([0.0, 0.15, 0.26, 0.39]),
            "aneis": random.random() < 0.65,
            "dupla": random.random() < 0.6,
            "fundo": random.random() < 0.8,
            "fundo_n": random.choice([2, 3]),
            "caleidoscopio": random.random() < 0.5,
        }
        combos.append(cfg)
    for i, cfg in enumerate(combos, 1):
        nome = gerar(i, cfg)
        cat.append(f"| {nome} | {'+'.join(cfg['formas'])} | {cfg['petalas']} | "
                   f"{cfg['camadas']} | {cfg['paleta']} | "
                   f"{'sim' if cfg['aneis'] else 'nao'} | {'sim' if cfg['dupla'] else 'nao'} | "
                   f"{'sim' if cfg.get('fundo') else 'nao'} | "
                   f"{'sim' if cfg.get('caleidoscopio') else 'nao'} |")
        if i % 25 == 0:
            print(f"  {i}/100...")
    with open(os.path.join(OUT, "CATALOGO.md"), "w", encoding="utf-8") as f:
        f.write("# Catalogo das 100 mandalas de exemplo\n\n"
                "Escolha os NUMEROS que voce gostou e me diga — o codigo da "
                "mandala de transe sera ajustado para esses estilos "
                "(+ o movimento de deriva lateral que voce pediu).\n\n"
                "| arquivo | formas | petalas | camadas | paleta | aneis | dupla | fundo | caleidoscopio |\n"
                "|---|---|---|---|---|---|---|---|---|\n" + "\n".join(cat) + "\n")
    print(f"[OK] 100 mandalas + CATALOGO.md em {OUT}")


if __name__ == "__main__":
    main()
