# -*- coding: utf-8 -*-
"""
mandala_tela.py — MANDALA HIPNÓTICA (versão Python da tela aprovada no site)
============================================================================
Porte fiel do protótipo HTML que o Doug aprovou, agora nativo no projeto:

  ✦ MANDALA (centro)  anéis independentes: cada camada com desenho próprio
                      (pétala, pavão, dentada, estrela, ponto, círculo, losango,
                      traço), quantidade, raio, tamanho, velocidade, SENTIDO de
                      giro, distorção, cor — e ❄ CONGELAR por anel.
                      Ou um dos 38 estilos prontos (os originais do projeto).
  ◍ FUNDO             caleidoscópio real (cunha de 360°/N rebatida), podendo ser
                      o REFLEXO da mandala central. Sucção para dentro, túnel,
                      cores suaves, cobertura total da tela (sem cantos pretos).
  ☯ INDUÇÃO           pulso theta (3-8 Hz), respiração no BPM (50-90), presets
                      de transe, vinheta, partículas.
  № NÚMEROS           as dezenas do concurso sobre a mandala (opcional).

Painel lateral RECOLHÍVEL (botão ☰) para focar só na mandala.
Renderiza com PIL e exibe num Canvas do tkinter.
"""
import os, math, random, logging, threading
import tkinter as tk
from tkinter import ttk

try:
    from PIL import Image, ImageDraw, ImageTk, ImageChops, ImageFilter
    TEM_PIL = True
except Exception:
    TEM_PIL = False

log = logging.getLogger("mandala_tela")

ELEMS = ["petala", "pavao", "dentada", "estrela", "ponto", "circulo", "losango", "traco"]

ESTILOS = [
    ("Amarelo Sumidouro", dict(fam="ring", elem="star", lay=22, inner=.74)),
    ("Vortice Ciano",     dict(fam="ring", elem="star", lay=20, inner=.80)),
    ("Succao Violeta",    dict(fam="ring", elem="star", lay=24, inner=.70)),
    ("Redemoinho Fogo",   dict(fam="ring", elem="mix",  lay=26, inner=.76)),
    ("Poeira Estelar",    dict(fam="ring", elem="dot",  lay=28, inner=.82)),
    ("Fitas Douradas",    dict(fam="ring", elem="star", lay=18, inner=.66)),
    ("Raios Convergentes", dict(fam="ring", elem="star", lay=30, inner=.60)),
    ("Malha Hipnotica",   dict(fam="ring", elem="mix",  lay=32, inner=.85)),
    ("Oceano Sugado",     dict(fam="ring", elem="star", lay=26, inner=.78)),
    ("Arco-Iris Espiral", dict(fam="ring", elem="mix",  lay=34, inner=.72)),
    ("Estrelas Concentricas", dict(fam="ring", elem="star", lay=20, inner=.68)),
    ("Pontilhismo Digital", dict(fam="ring", elem="dot", lay=24, inner=.80)),
    ("Coroa de Espinhos", dict(fam="ring", elem="star", lay=16, inner=.52)),
    ("Aneis de Fogo",     dict(fam="ring", elem="star", lay=28, inner=.88)),
    ("Teia Cristalina",   dict(fam="ring", elem="star", lay=30, inner=.90)),
    ("Olho Cosmico",      dict(fam="orbit", elem="estrela", lay=18)),
    ("Pavao Tribal",      dict(fam="orbit", elem="pavao", lay=22)),
    ("Petalas Dentadas",  dict(fam="orbit", elem="dentada", lay=20)),
    ("Flor Classica",     dict(fam="orbit", elem="petala", lay=16)),
    ("Jardim Mistico",    dict(fam="orbit", elem="mista", lay=26)),
    ("Girassol Infinito", dict(fam="orbit", elem="pavao", lay=30)),
    ("Renda Fina",        dict(fam="orbit", elem="estrela", lay=34)),
    ("Pavao 65 Camadas",  dict(fam="orbit", elem="pavao", lay=65)),
    ("Vortice Hipnotico", dict(fam="vortex")),
    ("Teia de Aranha",    dict(fam="web")),
    ("Floco de Neve",     dict(fam="snow")),
    ("Yantra Sagrado",    dict(fam="yantra")),
    ("Labirinto Circular", dict(fam="maze")),
    ("Ondas Concentricas", dict(fam="wave")),
    ("Colmeia Hexagonal", dict(fam="hex")),
    ("Mandala Lotus",     dict(fam="lotus")),
    ("Engrenagem Mistica", dict(fam="gear")),
    ("Portal Dimensional", dict(fam="portal")),
    ("Rosacea",           dict(fam="rose")),
    ("Espirografo",       dict(fam="spiro")),
    ("Aneis Iridescentes", dict(fam="rings")),
    ("Estrela + Pontos",  dict(fam="ring", elem="mix", lay=22, inner=.75)),
    ("Dentes Afiados",    dict(fam="orbit", elem="dentada", lay=24)),
    ("Mandala Suave",     dict(fam="orbit", elem="petala", lay=14)),
    ("Constelacao",       dict(fam="orbit", elem="estrela", lay=28)),
    ("Rosa dos Ventos",   dict(fam="compass")),
    ("Explosao Estelar",  dict(fam="burst")),
    ("Vortex Hipnotico",  dict(fam="vortex")),
    ("PULSE SPIRAL FLOW (HTML)",     dict(fam="orbit", elem="mista", lay=40)),
    ("CALEIDOSCOPIO FRACTAL (HTML)", dict(fam="orbit", elem="mista", lay=32)),
    ("PAVAO 65 CAMADAS (HTML)",      dict(fam="orbit", elem="pavao", lay=65)),
    # ── 4 sites novos que o Doug pediu (estilos exclusivos) ──
    ("★ Explosao Azul/Laranja",   dict(fam="explosao")),
    ("★ Sol Neon Amarelo",        dict(fam="sol_neon")),
    ("★ Lotus Fucsia & Raios",    dict(fam="lotus_fucsia")),
    ("★ Malha Fractal Dourada",   dict(fam="malha_fractal")),
    ("★ Caleidoscopio Fractal Infinito", dict(fam="fractal_tree", fatias=12)),
    ("★ Caleidoscopio Fractal (16 esp)", dict(fam="fractal_tree", fatias=16)),
    ("★ Mandala Chronicles (ciano/ouro)", dict(fam="chronicles", lay=18)),
    ("★ Chronicles Denso (24 cam)", dict(fam="chronicles", lay=24)),
]

PAL_FUNDO = {"Transe (azul/violeta)": (265, 285, 215), "Abissal": (210, 225, 240),
             "Ametista": (280, 300, 265), "Petroleo": (185, 200, 175),
             "Cinza etereo": (220, 230, 210), "Indigo": (240, 255, 225),
             "Musgo": (120, 140, 100)}
PAL_QUENTE = {"Dourado": (45, 42, 50), "Ambar": (35, 28, 42), "Verde": (140, 150, 125),
              "Ciano": (185, 195, 175), "Magenta": (315, 330, 300),
              "Branco": (0, 0, 0), "Violeta": (270, 290, 255)}

# respiração guiada — instrução de transe (vinha da mandala original)
RESPIRACOES = {
    "desligada": [],
    "4-7-8 (relaxar)":   [(4, "INSPIRA"), (7, "SEGURA"), (8, "SOLTA")],
    "Box 4-4-4-4":       [(4, "INSPIRA"), (4, "SEGURA"), (4, "SOLTA"), (4, "VAZIO")],
    "Coerencia 5-5":     [(5, "INSPIRA"), (5, "SOLTA")],
    "Energizante 6-2-8": [(6, "INSPIRA"), (2, "SEGURA"), (8, "SOLTA")],
    "Profunda 5-5-5":    [(5, "INSPIRA"), (5, "SEGURA"), (5, "SOLTA")],
}


def fase_respiracao(t, modo):
    """devolve (0..1 de expansão, texto da fase) para guiar a respiração."""
    fases = RESPIRACOES.get(modo) or []
    if not fases:
        return None, None
    total = sum(d for d, _ in fases)
    ciclo = (t * 0.55) % total
    acc = 0
    for dur, nome in fases:
        if ciclo < acc + dur:
            p = (ciclo - acc) / dur
            if nome == "INSPIRA":
                return p, nome
            if nome == "SOLTA":
                return 1 - p, nome
            if nome == "SEGURA":
                return 1.0, nome
            return 0.0, nome
        acc += dur
    return 0.0, fases[-1][1]


PRESETS = {
    "🌀 Transe Profundo": dict(theta=5.0, bpm=60, f_pal="Transe (azul/violeta)",
                              m_pal="Violeta", setores=6, off=.22, giro=.08,
                              f_vel=.35, suc=.65, tun=.32, f_opac=.32, blur=3,
                              sat=40, lum=38, vin=.80),
    "🎯 Foco Agudo":     dict(theta=7.0, bpm=70, f_pal="Petroleo", m_pal="Verde",
                              setores=8, off=.10, giro=.03, f_vel=.20, suc=.30,
                              tun=.42, f_opac=.18, blur=4, sat=25, lum=30, vin=.85),
    "⚡ Indução Rápida":  dict(theta=6.5, bpm=76, f_pal="Ametista", m_pal="Ciano",
                              setores=5, off=.30, giro=.40, f_vel=1.2, suc=.85,
                              tun=.26, f_opac=.50, blur=1.5, sat=60, lum=48, vin=.70),
    "☁️ Sonho Lúcido":   dict(theta=4.0, bpm=56, f_pal="Indigo", m_pal="Violeta",
                              setores=6, off=.15, giro=-.06, f_vel=.25, suc=.40,
                              tun=.38, f_opac=.30, blur=5, sat=35, lum=35, vin=.82),
    "🌌 Vórtice":        dict(theta=6.0, bpm=72, f_pal="Transe (azul/violeta)",
                              m_pal="Ambar", setores=3, off=.35, giro=.50, f_vel=1.5,
                              suc=1.0, tun=.20, f_opac=.55, blur=1, sat=55, lum=45, vin=.68),
    "🕊️ Relaxamento":    dict(theta=4.5, bpm=60, f_pal="Cinza etereo", m_pal="Branco",
                              setores=12, off=.08, giro=.02, f_vel=.12, suc=.20,
                              tun=.36, f_opac=.22, blur=4, sat=15, lum=32, vin=.78),
}


def hsl(h, s, l, a=1.0):
    """hsl -> (r,g,b) já com alpha multiplicado (para somar em modo 'lighter')."""
    h = (h % 360) / 360.0
    s = max(0.0, min(1.0, s / 100.0))
    l = max(0.0, min(1.0, l / 100.0))
    if s == 0:
        r = g = b = l
    else:
        q = l * (1 + s) if l < .5 else l + s - l * s
        p = 2 * l - q

        def f(t):
            t %= 1
            if t < 1 / 6: return p + (q - p) * 6 * t
            if t < 1 / 2: return q
            if t < 2 / 3: return p + (q - p) * (2 / 3 - t) * 6
            return p
        r, g, b = f(h + 1 / 3), f(h), f(h - 1 / 3)
    a = max(0.0, min(1.0, a))
    return (int(r * 255 * a), int(g * 255 * a), int(b * 255 * a))


class MandalaTela(tk.Frame):
    """Tela completa da mandala. Pode ser embutida num Frame ou aberta em Toplevel."""

    def __init__(self, master, jogos=None, voltar=None):
        super().__init__(master, bg="#03030a")
        self.jogos = jogos or []
        self.voltar_cb = voltar
        self.t = 0.0
        self.tf = 0.0
        self.rodando = True
        self.idx = len(self.jogos) - 1 if self.jogos else 0
        self.painel_visivel = True
        self._img_tk = None
        self._buf_centro = None

        # anéis: cada camada independente
        self.aneis = []
        self._init_aneis(6)
        self.anel_ativo = 0

        self._montar()
        self.after(30, self._loop)

    # ---------------- anéis ----------------
    def _anel_padrao(self, i):
        return dict(elem=ELEMS[i % len(ELEMS)], qtd=8 + i * 3, raio=.16 + i * .14,
                    tam=1.0, vel=.15 + (i % 3) * .12, dir=1 if i % 2 else -1,
                    dist=0.0, cor=i, frozen=False, ang=i * .5)

    def _init_aneis(self, n):
        while len(self.aneis) < n:
            self.aneis.append(self._anel_padrao(len(self.aneis)))
        del self.aneis[n:]

    # ---------------- UI ----------------
    def _montar(self):
        # área de desenho
        self.palco = tk.Frame(self, bg="#03030a")
        self.palco.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.canvas = tk.Canvas(self.palco, bg="#03030a", highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # botão de recolher o painel (fica sobre o palco)
        self.btn_painel = tk.Button(self.palco, text="✕", font=("Segoe UI", 12),
                                    bg="#151832", fg="#ffcf5c", bd=0, relief=tk.FLAT,
                                    activebackground="#1f2447", cursor="hand2",
                                    command=self._toggle_painel)
        self.btn_painel.place(relx=1.0, x=-44, y=12, width=34, height=34)

        self.hud = tk.Label(self.palco, text="", bg="#03030a", fg="#8891b4",
                            font=("Consolas", 9))
        self.hud.place(x=14, y=10)

        # ---- painel lateral
        self.painel = tk.Frame(self, bg="#0a0b16", width=330)
        self.painel.pack(side=tk.RIGHT, fill=tk.Y)
        self.painel.pack_propagate(False)

        nb = ttk.Notebook(self.painel)
        nb.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)
        self.ab_m = self._aba(nb, "✦ Mandala")
        self.ab_f = self._aba(nb, "◍ Fundo")
        self.ab_i = self._aba(nb, "☯ Indução")
        self.ab_n = self._aba(nb, "№ Núm")

        self._aba_mandala(self.ab_m)
        self._aba_fundo(self.ab_f)
        self._aba_inducao(self.ab_i)
        self._aba_numeros(self.ab_n)

        self.bind_all("<Tab>", lambda e: self._toggle_painel())
        self.bind_all("<Escape>", lambda e: self._toggle_painel(False))

    def _aba(self, nb, titulo):
        out = tk.Frame(nb, bg="#0a0b16")
        cv = tk.Canvas(out, bg="#0a0b16", highlightthickness=0)
        sb = ttk.Scrollbar(out, orient="vertical", command=cv.yview)
        inner = tk.Frame(cv, bg="#0a0b16")
        inner.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cv.create_window((0, 0), window=inner, anchor="nw", width=300)
        cv.configure(yscrollcommand=sb.set)
        cv.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        nb.add(out, text=titulo)
        return inner

    def _grupo(self, pai, titulo):
        g = tk.LabelFrame(pai, text=titulo, bg="#0d0f1e", fg="#ffcf5c",
                          font=("Segoe UI", 7, "bold"), bd=1, relief=tk.SOLID)
        g.pack(fill=tk.X, padx=6, pady=4)
        return g

    def _slider(self, pai, rot, de, ate, val, res=0.01):
        f = tk.Frame(pai, bg="#0d0f1e")
        f.pack(fill=tk.X, padx=5, pady=1)
        tk.Label(f, text=rot, bg="#0d0f1e", fg="#bcc3e2",
                 font=("Segoe UI", 8)).pack(side=tk.LEFT)
        v = tk.DoubleVar(value=val)
        lb = tk.Label(f, text=f"{val:g}", bg="#0d0f1e", fg="#ffcf5c",
                      font=("Consolas", 8), width=5)
        lb.pack(side=tk.RIGHT)
        s = tk.Scale(pai, from_=de, to=ate, resolution=res, orient=tk.HORIZONTAL,
                     variable=v, showvalue=False, bg="#0d0f1e", fg="#e9ecff",
                     troughcolor="#1b1e36", highlightthickness=0, bd=0,
                     sliderrelief=tk.FLAT, length=280,
                     command=lambda x: lb.config(text=f"{float(x):g}"))
        s.pack(fill=tk.X, padx=5)
        return v

    def _check(self, pai, rot, val=False):
        v = tk.BooleanVar(value=val)
        tk.Checkbutton(pai, text=rot, variable=v, bg="#0d0f1e", fg="#bcc3e2",
                       selectcolor="#151832", activebackground="#0d0f1e",
                       activeforeground="#e9ecff", font=("Segoe UI", 8),
                       anchor="w").pack(fill=tk.X, padx=5)
        return v

    def _combo(self, pai, valores, val):
        v = tk.StringVar(value=val)
        cb = ttk.Combobox(pai, textvariable=v, values=valores, state="readonly",
                          font=("Segoe UI", 8))
        cb.pack(fill=tk.X, padx=5, pady=2)
        return v

    # ---------- aba MANDALA (anéis) ----------
    def _aba_mandala(self, p):
        g = self._grupo(p, "MODO")
        self.m_on = self._check(g, "Mostrar mandala central", True)
        self.m_modo = self._combo(g, ["Anéis personalizados", "Estilo pronto"],
                                  "Anéis personalizados")
        self.m_estilo = self._combo(g, [n for n, _ in ESTILOS], ESTILOS[30][0])
        self.m_esc = self._slider(g, "Escala", .15, 1.2, .55)
        self.m_opac = self._slider(g, "Opacidade", .05, 1, .85)
        self.m_glow = self._slider(g, "Brilho", 0, 3, 1.0, .1)
        self.m_pulsa = self._check(g, "Pulsar no theta", True)

        g = self._grupo(p, "ANÉIS (CAMADAS)")
        self.n_aneis = self._slider(g, "Quantidade de anéis", 1, 14, 6, 1)
        self.n_aneis.trace_add("write", lambda *a: self._sync_aneis())

        f = tk.Frame(g, bg="#0d0f1e"); f.pack(fill=tk.X, padx=5, pady=3)
        tk.Label(f, text="Anel a editar", bg="#0d0f1e", fg="#bcc3e2",
                 font=("Segoe UI", 8)).pack(anchor="w")
        self.anel_sel = ttk.Combobox(f, state="readonly", font=("Segoe UI", 8))
        self.anel_sel.pack(fill=tk.X)
        self.anel_sel.bind("<<ComboboxSelected>>", self._trocar_anel)

        f2 = tk.Frame(g, bg="#0d0f1e"); f2.pack(fill=tk.X, padx=5, pady=3)
        self.btn_congela = tk.Button(f2, text="❄ Congelar", font=("Segoe UI", 8),
                                     bg="#151832", fg="#e9ecff", bd=0,
                                     command=self._congelar)
        self.btn_congela.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=1)
        tk.Button(f2, text="⟳ Inverter", font=("Segoe UI", 8), bg="#151832",
                  fg="#e9ecff", bd=0, command=self._inverter).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=1)

        tk.Label(g, text="Desenho do anel", bg="#0d0f1e", fg="#bcc3e2",
                 font=("Segoe UI", 8)).pack(anchor="w", padx=5)
        self.an_elem = self._combo(g, ELEMS, ELEMS[0])
        self.an_elem.trace_add("write", lambda *a: self._set_anel("elem", self.an_elem.get()))

        self.an_qtd = self._slider(g, "Elementos", 3, 48, 12, 1)
        self.an_raio = self._slider(g, "Raio", .08, 1.05, .5)
        self.an_tam = self._slider(g, "Tamanho", .2, 3, 1.0, .05)
        self.an_vel = self._slider(g, "Velocidade", 0, 2, .3, .02)
        self.an_dist = self._slider(g, "Distorção", 0, 1, 0, .02)
        self.an_cor = self._slider(g, "Tom de cor", 0, 11, 0, 1)
        for nome, var in [("qtd", self.an_qtd), ("raio", self.an_raio),
                          ("tam", self.an_tam), ("vel", self.an_vel),
                          ("dist", self.an_dist), ("cor", self.an_cor)]:
            var.trace_add("write", lambda *a, n=nome, v=var: self._set_anel(n, v.get()))

        f3 = tk.Frame(g, bg="#0d0f1e"); f3.pack(fill=tk.X, padx=5, pady=4)
        tk.Button(f3, text="🎲 Variar todos", font=("Segoe UI", 8), bg="#151832",
                  fg="#e9ecff", bd=0, command=self._variar).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=1)
        tk.Button(f3, text="⧉ Copiar p/ todos", font=("Segoe UI", 8), bg="#151832",
                  fg="#e9ecff", bd=0, command=self._copiar).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=1)

        g = self._grupo(p, "COR DA MANDALA")
        self.m_pal = self._combo(g, list(PAL_QUENTE), "Dourado")
        self.m_sat = self._slider(g, "Saturação", 0, 100, 80, 1)
        self.m_lum = self._slider(g, "Luminosidade", 20, 85, 58, 1)

        self._sync_sel()

    # ---------- aba FUNDO ----------
    def _aba_fundo(self, p):
        g = self._grupo(p, "FONTE DO FUNDO")
        self.f_fonte = self._combo(g, ["Reflexo da mandala central", "Símbolo próprio"],
                                   "Reflexo da mandala central")
        self.f_estilo = self._combo(g, [n for n, _ in ESTILOS], ESTILOS[8][0])

        g = self._grupo(p, "PRISMA DE ESPELHOS")
        self.f_set = self._slider(g, "Espelhos (fatia 360°/N)", 2, 24, 6, 1)
        f = tk.Frame(g, bg="#0d0f1e"); f.pack(fill=tk.X, padx=5, pady=2)
        tk.Button(f, text="3 espelhos", font=("Segoe UI", 8), bg="#151832", fg="#e9ecff",
                  bd=0, command=lambda: self.f_set.set(3)).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=1)
        tk.Button(f, text="6 fatias (60°)", font=("Segoe UI", 8), bg="#151832", fg="#e9ecff",
                  bd=0, command=lambda: self.f_set.set(6)).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=1)
        self.f_flip = self._check(g, "Rebater (espelho alternado)", True)
        self.f_giro = self._slider(g, "Giro do tubo", -1.5, 1.5, .1, .02)
        self.f_off = self._slider(g, "Deslocar do eixo", 0, .6, .18)
        self.f_cob = self._slider(g, "Cobertura (preenche tela)", 1, 4, 2.1, .05)
        self.f_banho = self._check(g, "Banho de cor (sem cantos pretos)", True)

        g = self._grupo(p, "INDUÇÃO AO CENTRO")
        self.f_suc_on = self._check(g, "Fluxo para dentro (sucção)", True)
        self.f_suc = self._slider(g, "Força", 0, 1, .5, .05)
        self.f_tun_on = self._check(g, "Túnel (vazio no centro)", True)
        self.f_tun = self._slider(g, "Abertura", .05, .7, .30)

        g = self._grupo(p, "COR DO FUNDO (SUAVE)")
        self.f_pal = self._combo(g, list(PAL_FUNDO), "Transe (azul/violeta)")
        self.f_sat = self._slider(g, "Saturação", 0, 100, 45, 1)
        self.f_lum = self._slider(g, "Luminosidade", 10, 70, 42, 1)
        self.f_opac = self._slider(g, "Opacidade", .05, 1, .38)
        self.f_blur = self._slider(g, "Desfoque", 0, 8, 2, .5)
        self.f_vel = self._slider(g, "Velocidade", .02, 3, .45, .02)

    # ---------- aba INDUÇÃO ----------
    def _aba_inducao(self, p):
        g = self._grupo(p, "PRESETS")
        for nome in PRESETS:
            tk.Button(g, text=nome, font=("Segoe UI", 8), bg="#151832", fg="#e9ecff",
                      bd=0, anchor="w", command=lambda n=nome: self._preset(n)).pack(
                fill=tk.X, padx=5, pady=1)

        g = self._grupo(p, "ONDAS CEREBRAIS")
        self.theta = self._slider(g, "Frequência θ (Hz)", 3, 8, 5, .1)
        self.theta_on = self._check(g, "Pulsar no theta", True)

        g = self._grupo(p, "RESPIRAÇÃO GUIADA")
        self.respira = self._combo(g, list(RESPIRACOES), "4-7-8 (relaxar)")
        self.respira_texto = self._check(g, "Mostrar instrução (INSPIRA/SOLTA)", True)
        self.respira_pulsa = self._check(g, "Mandala respira junto", True)

        g = self._grupo(p, "BATIMENTO")
        self.bpm = self._slider(g, "BPM", 50, 90, 64, 1)
        self.bpm_on = self._check(g, "Respirar no BPM", True)
        self.bpm_dep = self._slider(g, "Profundidade", 0, .3, .08, .01)

        g = self._grupo(p, "CAMADAS DE TRANSE")
        self.i_vin_on = self._check(g, "Vinheta", True)
        self.i_vin = self._slider(g, "Escurecer bordas", 0, 1, .7, .05)
        self.i_part = self._check(g, "Partículas ao centro", False)

        g = self._grupo(p, "VELOCIDADE & RASTRO")
        self.vel_geral = self._slider(g, "Velocidade geral", .05, 6, 1.0, .05)
        f = tk.Frame(g, bg="#0d0f1e"); f.pack(fill=tk.X, padx=5, pady=2)
        for rot, val in [("⏪ lento", .3), ("normal", 1.0), ("rápido ⏩", 4.0)]:
            tk.Button(f, text=rot, font=("Segoe UI", 8), bg="#151832", fg="#e9ecff",
                      bd=0, command=lambda v=val: self.vel_geral.set(v)).pack(
                side=tk.LEFT, fill=tk.X, expand=True, padx=1)
        self.rastro_on = self._check(g, "Rastro ligado", False)
        self.rastro = self._slider(g, "Persistência do rastro", .02, .8, .15)

        g = self._grupo(p, "SESSÃO")
        f = tk.Frame(g, bg="#0d0f1e"); f.pack(fill=tk.X, padx=5, pady=3)
        tk.Button(f, text="⏸/▶", font=("Segoe UI", 8), bg="#ffcf5c", fg="#241a00",
                  bd=0, command=self._pausar).pack(side=tk.LEFT, fill=tk.X,
                                                   expand=True, padx=1)
        tk.Button(f, text="🎲 ALEATORIO", font=("Segoe UI", 8), bg="#151832",
                  fg="#e9ecff", bd=0, command=self._aleatorio).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=1)
        f2 = tk.Frame(g, bg="#0d0f1e"); f2.pack(fill=tk.X, padx=5, pady=2)
        tk.Button(f2, text="⛶ TELA CHEIA", font=("Segoe UI", 8), bg="#151832",
                  fg="#e9ecff", bd=0, command=self._tela_cheia).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=1)
        tk.Button(f2, text="💾 PNG", font=("Segoe UI", 8), bg="#151832", fg="#e9ecff",
                  bd=0, command=self._png).pack(side=tk.LEFT, fill=tk.X,
                                                expand=True, padx=1)
        f3 = tk.Frame(g, bg="#0d0f1e"); f3.pack(fill=tk.X, padx=5, pady=2)
        tk.Button(f3, text="🎬 RENDERIZAR LOOP", font=("Segoe UI", 8), bg="#151832",
                  fg="#e9ecff", bd=0, command=self._render_loop).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=1)
        tk.Button(f3, text="💾 GRAVAR VÍDEO", font=("Segoe UI", 8), bg="#151832",
                  fg="#e9ecff", bd=0, command=self._gravar_video).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=1)
        if self.voltar_cb:
            tk.Button(g, text="⟵ VOLTAR", font=("Segoe UI", 8), bg="#151832",
                      fg="#e9ecff", bd=0, command=self.voltar_cb).pack(
                fill=tk.X, padx=5, pady=3)

    # ---------- aba NÚMEROS ----------
    def _aba_numeros(self, p):
        g = self._grupo(p, "DEZENAS DO CONCURSO")
        self.n_on = self._check(g, "Mostrar números", bool(self.jogos))
        self.n_layout = self._combo(g, ["Relógio", "Espiral", "Anéis", "Grade"], "Relógio")
        self.n_raio = self._slider(g, "Raio", .15, 1.2, .62)
        self.n_tam = self._slider(g, "Tamanho", .4, 3, 1.0, .05)
        self.n_opac = self._slider(g, "Opacidade não-sorteados", 0, 1, .45, .05)
        self.n_soh = self._check(g, "Só os sorteados", False)
        f = tk.Frame(g, bg="#0d0f1e"); f.pack(fill=tk.X, padx=5, pady=3)
        tk.Button(f, text="◀", font=("Segoe UI", 8), bg="#151832", fg="#e9ecff",
                  bd=0, command=lambda: self._nav(-1)).pack(side=tk.LEFT, fill=tk.X,
                                                            expand=True, padx=1)
        tk.Button(f, text="▶", font=("Segoe UI", 8), bg="#151832", fg="#e9ecff",
                  bd=0, command=lambda: self._nav(1)).pack(side=tk.LEFT, fill=tk.X,
                                                           expand=True, padx=1)

    # ---------------- ações ----------------
    def _toggle_painel(self, forcar=None):
        vis = (not self.painel_visivel) if forcar is None else forcar
        self.painel_visivel = vis
        if vis:
            self.painel.pack(side=tk.RIGHT, fill=tk.Y)
            self.btn_painel.config(text="✕")
        else:
            self.painel.pack_forget()
            self.btn_painel.config(text="☰")
        return "break"

    def _sync_aneis(self):
        try:
            self._init_aneis(int(self.n_aneis.get()))
            self.anel_ativo = min(self.anel_ativo, len(self.aneis) - 1)
            self._sync_sel()
        except Exception:
            pass

    def _sync_sel(self):
        vals = [f"Anel {i+1} — {a['elem']}{' ❄' if a['frozen'] else ''}"
                f"{' ⟲' if a['dir'] < 0 else ' ⟳'}" for i, a in enumerate(self.aneis)]
        self.anel_sel.config(values=vals)
        if vals:
            self.anel_sel.current(min(self.anel_ativo, len(vals) - 1))
            self._carregar_anel()

    def _carregar_anel(self):
        a = self.aneis[self.anel_ativo]
        self.an_elem.set(a["elem"])
        self.an_qtd.set(a["qtd"]); self.an_raio.set(a["raio"])
        self.an_tam.set(a["tam"]); self.an_vel.set(a["vel"])
        self.an_dist.set(a["dist"]); self.an_cor.set(a["cor"])
        self.btn_congela.config(text="❄ Congelado" if a["frozen"] else "❄ Congelar",
                                bg="#8b5cff" if a["frozen"] else "#151832")

    def _trocar_anel(self, _=None):
        self.anel_ativo = self.anel_sel.current()
        self._carregar_anel()

    def _set_anel(self, campo, val):
        if not self.aneis:
            return
        a = self.aneis[self.anel_ativo]
        a[campo] = int(val) if campo in ("qtd", "cor") else val

    def _congelar(self):
        a = self.aneis[self.anel_ativo]
        a["frozen"] = not a["frozen"]
        self._sync_sel()

    def _inverter(self):
        self.aneis[self.anel_ativo]["dir"] *= -1
        self._sync_sel()

    def _variar(self):
        for a in self.aneis:
            a.update(elem=random.choice(ELEMS), qtd=random.randint(4, 34),
                     tam=random.uniform(.4, 2.0), vel=random.uniform(.05, .8),
                     dir=random.choice([1, -1]),
                     dist=random.uniform(0, .7) if random.random() < .4 else 0,
                     cor=random.randint(0, 11))
        self._sync_sel()

    def _copiar(self):
        m = self.aneis[self.anel_ativo]
        for i, a in enumerate(self.aneis):
            if i != self.anel_ativo:
                a.update(elem=m["elem"], qtd=m["qtd"], tam=m["tam"],
                         vel=m["vel"], dist=m["dist"])
        self._sync_sel()

    def _preset(self, nome):
        p = PRESETS[nome]
        self.theta.set(p["theta"]); self.bpm.set(p["bpm"])
        self.f_pal.set(p["f_pal"]); self.m_pal.set(p["m_pal"])
        self.f_set.set(p["setores"]); self.f_off.set(p["off"])
        self.f_giro.set(p["giro"]); self.f_vel.set(p["f_vel"])
        self.f_suc.set(p["suc"]); self.f_tun.set(p["tun"])
        self.f_opac.set(p["f_opac"]); self.f_blur.set(p["blur"])
        self.f_sat.set(p["sat"]); self.f_lum.set(p["lum"])
        self.i_vin.set(p["vin"])

    def _pausar(self):
        self.rodando = not self.rodando

    def _nav(self, d):
        if self.jogos:
            self.idx = max(0, min(len(self.jogos) - 1, self.idx + d))

    def _aleatorio(self):
        """🎲 sorteia tudo — mas respeita as travas (rastro/congelados)."""
        import random as _r
        if self.m_modo.get() == "Anéis personalizados":
            self._variar()
        else:
            self.m_estilo.set(_r.choice([n for n, _ in ESTILOS]))
        self.f_estilo.set(_r.choice([n for n, _ in ESTILOS]))
        self.m_pal.set(_r.choice(list(PAL_QUENTE)))
        self.f_pal.set(_r.choice(list(PAL_FUNDO)))
        self.f_set.set(_r.randint(3, 12))
        self.f_off.set(round(_r.uniform(.05, .40), 2))
        self.f_giro.set(round(_r.uniform(-.3, .4), 2))
        self.f_vel.set(round(_r.uniform(.1, 1.2), 2))
        self.f_suc.set(round(_r.uniform(.2, 1.0), 2))
        self.m_esc.set(round(_r.uniform(.3, .8), 2))
        # respeita a trava: se o rastro está desligado, continua desligado
        if self.rastro_on.get():
            self.rastro.set(round(_r.uniform(.05, .35), 2))

    def _tela_cheia(self):
        top = self.winfo_toplevel()
        try:
            novo = not bool(top.attributes("-fullscreen"))
            top.attributes("-fullscreen", novo)
        except Exception:
            try:
                top.state("zoomed")
            except Exception:
                pass

    def _render_loop(self):
        """gera um ciclo fechado (o movimento volta ao ponto de partida)."""
        from tkinter import messagebox
        for a in self.aneis:
            a["ang"] = 0.0
        self.t = 0.0
        self.tf = 0.0
        self.rodando = True
        messagebox.showinfo("Loop", "Ciclo reiniciado do zero — o movimento "
                                    "recomeça em loop a partir de agora.")

    def _gravar_video(self):
        """grava MP4 (ou GIF) da mandala em Resultado/MANDALAS_VIDEO/."""
        import threading
        from tkinter import messagebox

        def _job():
            try:
                import imageio
                W = max(320, self.canvas.winfo_width())
                H = max(320, self.canvas.winfo_height())
                base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
                base = os.path.dirname(base)
                dest = os.path.join(base, "Resultado", "MANDALAS_VIDEO")
                os.makedirs(dest, exist_ok=True)
                frames, t0, tf0 = [], self.t, self.tf
                angs = [a["ang"] for a in self.aneis]
                for i in range(120):                 # ~5s a 24fps
                    self.t += .04
                    self.tf += .04 * self.f_vel.get()
                    for a in self.aneis:
                        if not a["frozen"]:
                            a["ang"] += .04 * a["vel"] * a["dir"]
                    frames.append(self._render(W, H).copy())
                self.t, self.tf = t0, tf0
                for a, ang in zip(self.aneis, angs):
                    a["ang"] = ang
                import time
                nome = f"mandala_{int(time.time())}"
                try:
                    p = os.path.join(dest, nome + ".mp4")
                    imageio.mimsave(p, frames, fps=24)
                except Exception:
                    p = os.path.join(dest, nome + ".gif")
                    imageio.mimsave(p, frames, duration=1 / 24)
                self.after(0, lambda: messagebox.showinfo("Vídeo", f"Salvo em:\n{p}"))
            except ImportError:
                self.after(0, lambda: messagebox.showwarning(
                    "Vídeo", "Precisa de imageio:\n\npip install imageio imageio-ffmpeg"))
            except Exception as e:
                self.after(0, lambda: messagebox.showerror("Vídeo", str(e)))

        threading.Thread(target=_job, daemon=True).start()

    def _png(self):
        if self._ultima_img:
            d = os.path.join(os.path.expanduser("~"), "mandala.png")
            self._ultima_img.save(d)
            log.info(f"PNG salvo em {d}")

    # ---------------- render ----------------
    _ultima_img = None

    def _cor_m(self, i, a=1.0):
        base = PAL_QUENTE[self.m_pal.get()]
        h = base[i % 3] + (i / 12.0) * 25
        s = 0 if self.m_pal.get() == "Branco" else self.m_sat.get()
        l = max(70, self.m_lum.get()) if self.m_pal.get() == "Branco" else self.m_lum.get()
        return hsl(h, s, l, a)

    def _cor_f(self, i, total, a=1.0):
        base = PAL_FUNDO[self.f_pal.get()]
        h = base[i % 3] + (i / max(1, total)) * 30
        return hsl(h, self.f_sat.get(), self.f_lum.get(), a)

    def _theta(self):
        if not self.theta_on.get():
            return 1.0
        return math.sin(self.t * math.pi * 2 * self.theta.get()) * .5 + .5

    def _bpm(self):
        if not self.bpm_on.get():
            return 0.0
        return math.sin(self.t * math.pi * 2 * (self.bpm.get() / 60.0)) * .5 + .5

    def _elemento(self, dr, x, y, tam, ang, tipo, cor):
        ca, sa = math.cos(ang), math.sin(ang)
        def P(dx, dy):
            return (x + dx * ca - dy * sa, y + dx * sa + dy * ca)
        if tipo == "petala":
            dr.line([P(0, 0), P(tam * .5, -tam * .3), P(tam, 0),
                     P(tam * .5, tam * .3), P(0, 0)], fill=cor, width=2)
        elif tipo == "pavao":
            dr.ellipse([x - tam * .3, y - tam * .2, x + tam * .3, y + tam * .2],
                       outline=cor, width=2)
            p = P(tam * .35, 0)
            dr.ellipse([p[0] - tam * .1, p[1] - tam * .1,
                        p[0] + tam * .1, p[1] + tam * .1], fill=cor)
        elif tipo == "dentada":
            pts = [P(0, 0)]
            for k in range(5):
                fr = (k + 1) / 5
                pts.append(P(tam * fr, (1 if k % 2 else -1) * tam * .2 * (1 - fr)))
            pts.append(P(tam, 0))
            dr.line(pts, fill=cor, width=2)
        elif tipo == "estrela":
            pts = []
            for k in range(10):
                r = tam * (.2 if k % 2 else .5)
                a2 = ang + k * math.pi / 5
                pts.append((x + r * math.cos(a2), y + r * math.sin(a2)))
            dr.polygon(pts, outline=cor)
        elif tipo == "ponto":
            dr.ellipse([x - tam * .2, y - tam * .2, x + tam * .2, y + tam * .2], fill=cor)
        elif tipo == "circulo":
            dr.ellipse([x - tam * .3, y - tam * .3, x + tam * .3, y + tam * .3],
                       outline=cor, width=2)
        elif tipo == "losango":
            dr.polygon([P(0, 0), P(tam * .5, -tam * .25), P(tam, 0),
                        P(tam * .5, tam * .25)], outline=cor)
        else:  # traco
            dr.line([P(tam * .1, 0), P(tam, 0)], fill=cor, width=2)

    def _cena_aneis(self, dr, cx, cy, R):
        n = max(1, len(self.aneis))
        for ri, a in enumerate(self.aneis):
            rad = a["raio"] * R
            tam = (R / 9.0) * a["tam"]
            cor = self._cor_m(int(a["cor"]), .35 + (ri / n) * .6)
            for i in range(int(a["qtd"])):
                ang = a["ang"] + i * 2 * math.pi / max(1, int(a["qtd"]))
                wob = 1 + math.sin(i * 3 + a["ang"] * 2) * a["dist"] * .18
                rr = rad * wob
                self._elemento(dr, cx + rr * math.cos(ang), cy + rr * math.sin(ang),
                               tam, ang, a["elem"], cor)

    def _cena_estilo(self, dr, cx, cy, R, cfg, tt, corfn, suc=0.0):
        fam = cfg["fam"]
        lay = cfg.get("lay", 20)

        def desl(fr):
            return ((fr - suc) % 1 + 1) % 1 if suc else fr

        if fam == "ring":
            elem, inner = cfg.get("elem", "star"), cfg.get("inner", .78)
            for i in range(lay, 0, -1):
                fr = desl(i / lay)
                if fr < .03:
                    continue
                cur = R * fr + math.sin(tt * 3 + i * .4) * (10 * (1.2 - fr))
                rot = (-tt * .10 if i % 2 else tt * .12) * (1 + (lay - i) * .04)
                cor = corfn(i, lay, .18 + fr * .6)
                sp = 12 + ((lay - i) // 2) * 4
                if i < 4:
                    sp = 12
                use = ("dot" if i % 4 == 0 else "star") if elem == "mix" else elem
                if use == "dot":
                    for k in range(sp * 3):
                        a2 = rot + k * 2 * math.pi / (sp * 3)
                        px, py = cx + cur * math.cos(a2), cy + cur * math.sin(a2)
                        rd = 1.8 + fr * 2
                        dr.ellipse([px - rd, py - rd, px + rd, py + rd], fill=cor)
                else:
                    pts = []
                    for k in range(sp * 2):
                        r = cur * inner if k % 2 else cur
                        a2 = rot + k * math.pi / sp
                        pts.append((cx + r * math.cos(a2), cy + r * math.sin(a2)))
                    dr.polygon(pts, outline=cor)
        elif fam == "orbit":
            elem = cfg.get("elem", "estrela")
            mapa = {"estrela": "estrela", "pavao": "pavao",
                    "dentada": "dentada", "petala": "petala"}
            for c2 in range(lay, 0, -1):
                fr = desl(c2 / lay)
                if fr < .03:
                    continue
                sent = -1 if c2 % 2 else 1
                a0 = tt * .12 * sent + c2 * .4
                raio = R * fr * .95
                tam = (R / lay) * 1.9
                nel = min(6 + c2 * 2, 30)
                use = elem
                if elem == "mista":
                    use = "pavao" if fr > .72 else ("dentada" if fr > .38 else "estrela")
                use = mapa.get(use, "estrela")
                cor = corfn(c2, lay, .2 + fr * .55)
                for i in range(nel):
                    a2 = -math.pi / 2 + a0 + i * 2 * math.pi / nel
                    self._elemento(dr, cx + raio * math.cos(a2),
                                   cy + raio * math.sin(a2), tam, a2, use, cor)
        elif fam in ("wave", "rings"):
            for i in range(1, lay + 1):
                fr = desl(i / lay)
                r = abs(R * fr + math.sin(tt * 3 - i * .5) * 12)
                dr.ellipse([cx - r, cy - r, cx + r, cy + r],
                           outline=corfn(i, lay, .45), width=2)
        elif fam == "vortex":
            for i in range(260):
                fr = desl(i / 260)
                a2 = fr * math.pi * 11 + tt * .9
                r = R * fr
                px, py = cx + r * math.cos(a2), cy + r * math.sin(a2)
                rd = 1.2 + fr * 3.4
                dr.ellipse([px - rd, py - rd, px + rd, py + rd],
                           fill=corfn(i, 260, .15 + fr * .5))
        elif fam == "hex":
            for ring in range(1, lay + 1):
                fr = desl(ring / lay)
                r = R * fr
                pts = [(cx + r * math.cos(tt * .12 + k * math.pi / 3),
                        cy + r * math.sin(tt * .12 + k * math.pi / 3)) for k in range(6)]
                dr.polygon(pts, outline=corfn(ring, lay, .45))
        elif fam == "web":
            arm = 12
            for ring in range(1, lay + 1):
                fr = desl(ring / lay)
                r = R * fr
                pts = [(cx + r * math.cos(tt * .12 + k * 2 * math.pi / arm),
                        cy + r * math.sin(tt * .12 + k * 2 * math.pi / arm))
                       for k in range(arm)]
                dr.polygon(pts, outline=corfn(ring, lay, .45))
        elif fam == "lotus":
            for ring in range(lay, 0, -1):
                fr = desl(ring / lay)
                r = R * fr
                n = 8 + ring
                for k in range(n):
                    a2 = tt * .12 + k * 2 * math.pi / n
                    self._elemento(dr, cx + r * .8 * math.cos(a2),
                                   cy + r * .8 * math.sin(a2), R / lay * 2.2, a2,
                                   "petala", corfn(ring, lay, .4))
        elif fam == "compass":
            arm = 12
            for k in range(arm):
                a2 = tt * .18 + k * 2 * math.pi / arm
                r = R * (.5 if k % 2 else .92)
                p1 = (cx + r * math.cos(a2), cy + r * math.sin(a2))
                p2 = (cx + R * .12 * math.cos(a2 + 1.4), cy + R * .12 * math.sin(a2 + 1.4))
                p3 = (cx + R * .12 * math.cos(a2 - 1.4), cy + R * .12 * math.sin(a2 - 1.4))
                dr.polygon([p1, p2, p3], fill=corfn(k, arm, .6))
        elif fam == "burst":
            arm = 16
            for k in range(arm):
                a2 = tt * .5 + k * 2 * math.pi / arm
                r = R * (.55 + .45 * math.sin(tt * 3 + k))
                dr.line([(cx, cy), (cx + r * math.cos(a2), cy + r * math.sin(a2))],
                        fill=corfn(k, arm, .8), width=2)
        elif fam == "explosao":
            # site 1 padrão 1: explosão azul/laranja/verde em fatias
            fatias = 24
            for k in range(fatias):
                a2 = k * 2 * math.pi / fatias + tt * .1
                for (rf, hue, tam) in [(.8, 20, 40), (.5, 150, 25), (.25, 210, R * .25)]:
                    rr = R * rf + math.sin(tt * 2 + k) * 12
                    px, py = cx + rr * math.cos(a2), cy + rr * math.sin(a2)
                    raio = tam if tam < 60 else tam
                    dr.ellipse([px - raio * .5, py - raio * .5,
                                px + raio * .5, py + raio * .5],
                               outline=corfn(int(hue / 30), 12, .7), width=2)
        elif fam == "sol_neon":
            # site 1 padrão 2: sol neon amarelo com raios e coroa de círculos
            for k in range(12):
                a2 = k * math.pi / 6 + tt * .2
                dr.line([(cx, cy), (cx + R * 1.2 * math.cos(a2),
                                    cy + R * 1.2 * math.sin(a2))],
                        fill=corfn(0, 1, .25), width=2)
            fatias = 16
            for k in range(fatias):
                a2 = k * 2 * math.pi / fatias + tt * .05
                px, py = cx + R * .6 * math.cos(a2), cy + R * .6 * math.sin(a2)
                dr.ellipse([px - 16, py - 16, px + 16, py + 16],
                           outline=corfn(1, 6, .85), width=2)
                # pétala pontuda
                p1 = (cx + R * .2 * math.cos(a2), cy + R * .2 * math.sin(a2))
                p2 = (cx + R * .8 * math.cos(a2), cy + R * .8 * math.sin(a2))
                dr.line([p1, p2], fill=corfn(1, 6, .7), width=2)
        elif fam == "lotus_fucsia":
            # site 1 padrão 3: lótus fúcsia com espinhos radiais
            for k in range(60):
                a2 = k * 2 * math.pi / 60
                r1 = R * .6
                r2 = R * .9 + abs(math.sin(tt * 5 + k)) * 22
                dr.line([(cx + r1 * math.cos(a2), cy + r1 * math.sin(a2)),
                         (cx + r2 * math.cos(a2), cy + r2 * math.sin(a2))],
                        fill=corfn(3, 6, .8), width=1)
            for k in range(12):
                a2 = k * math.pi / 6 + tt * .1
                rr = R * .55 + math.sin(tt * 2) * 18
                px, py = cx + rr * math.cos(a2), cy + rr * math.sin(a2)
                self._elemento(dr, px, py, R / 7, a2, "petala", corfn(3, 6, .75))
        elif fam == "malha_fractal":
            # site 1 padrão 4: malha fractal dourada em camadas
            for c in range(1, 5):
                npontas = 6
                rot = tt * .05 * (1 if c % 2 == 0 else -1)
                pts = []
                for pp in range(npontas * 3 + 1):
                    ang = 2 * math.pi / (npontas * 3) * pp + rot
                    rmorf = R * .25 * c + (30 if pp % 2 == 0 else -15) * math.cos(tt)
                    pts.append((cx + rmorf * math.cos(ang), cy + rmorf * math.sin(ang)))
                if len(pts) > 1:
                    dr.line(pts, fill=corfn(c, 4, .8), width=max(1, 2 - c // 2))
        elif fam == "fractal_tree":
            # site 3: árvore fractal recursiva espelhada (caleidoscópio)
            fatias = cfg.get("fatias", 12)
            self._fractal_tree(dr, cx, cy, R * .5, 5, tt, fatias, corfn)
        elif fam == "chronicles":
            # site 4: 18 camadas ciano/laranja com núcleo dourado
            lay = cfg.get("lay", 18)
            for i in range(lay, 0, -1):
                ratio = i / lay
                cur = R * ratio + math.sin(tt * 3 - i * .25) * (10 * (1 - ratio))
                rot = (tt * .15 if i % 2 == 0 else -tt * .12)
                spikes = 12 + ((lay - i) // 2) * 4
                if i < 4:
                    spikes = 12
                # cor: ciano base, com laranja/dourado em camadas específicas
                if i in (15, 12, 8, 5):
                    cor = corfn(1, lay, .9)      # laranja
                elif i in (14, 11, 7):
                    cor = corfn(0, lay, .95)     # dourado
                else:
                    cor = corfn(2, lay, .2 + ratio * .7)  # ciano
                pts = []
                inner = cur * (.82 if i % 3 == 0 else .7)
                for k in range(spikes * 2):
                    r = inner if k % 2 else cur
                    a2 = rot + k * math.pi / spikes
                    pts.append((cx + r * math.cos(a2), cy + r * math.sin(a2)))
                if pts:
                    dr.polygon(pts, outline=cor)
            # núcleo dourado
            for rr in range(int(R * .08), 0, -2):
                a = rr / (R * .08)
                dr.ellipse([cx - rr, cy - rr, cx + rr, cy + rr],
                           fill=corfn(0, 1, 1 - a * .6))
        else:  # yantra / maze / gear / portal / rose / spiro / snow — anéis girando
            for i in range(1, lay + 1):
                fr = desl(i / lay)
                r = R * fr
                st = (tt * .35 + i) % (2 * math.pi)
                dr.arc([cx - r, cy - r, cx + r, cy + r],
                       math.degrees(st), math.degrees(st) + 300,
                       fill=corfn(i, lay, .5), width=2)

    def _fractal_tree(self, dr, x, y, comp, prof, tt, fatias, corfn, ang=-math.pi / 2):
        """árvore fractal recursiva espelhada em N fatias (site 3)."""
        if prof <= 0 or comp < 3:
            return
        for f in range(fatias):
            base_ang = f * 2 * math.pi / fatias + tt * .15
            self._ramo(dr, x, y, comp, prof, base_ang, tt, corfn, f)

    def _ramo(self, dr, x, y, comp, prof, ang, tt, corfn, fidx):
        if prof <= 0 or comp < 3:
            return
        x2 = x + comp * math.cos(ang)
        y2 = y + comp * math.sin(ang)
        dr.line([(x, y), (x2, y2)], fill=corfn(prof, 6, .3 + prof * .12),
                width=max(1, int(prof)))
        if prof > 2:
            mx2 = x + comp * .5 * math.cos(ang)
            my2 = y + comp * .5 * math.sin(ang)
            rr = comp * .12
            dr.ellipse([mx2 - rr, my2 - rr, mx2 + rr, my2 + rr],
                       outline=corfn(prof + 3, 9, .5))
        pulso = math.sin(tt * 2 + prof * .4) * .45
        tam = comp * (.65 + math.cos(tt * 1.5 - prof * .2) * .05)
        self._ramo(dr, x2, y2, tam, prof - 1, ang - .35 - pulso, tt, corfn, fidx)
        self._ramo(dr, x2, y2, tam, prof - 1, ang + .35 + pulso, tt, corfn, fidx)

    def _render(self, W, H):
        DIAG = math.hypot(W, H)
        cx, cy = W / 2, H / 2
        # RASTRO: mantém o frame anterior escurecido (estelas de luz)
        if (getattr(self, "rastro_on", None) and self.rastro_on.get()
                and self._ultima_img is not None
                and self._ultima_img.size == (W, H)):
            keep = 1.0 - float(self.rastro.get())
            base = Image.eval(self._ultima_img, lambda v: int(v * keep))
        else:
            base = Image.new("RGB", (W, H), (3, 3, 10))

        # ---- CENA DO CENTRO (buffer) — fonte da mandala e do reflexo
        th = 1 + self._theta() * .10 if self.m_pulsa.get() else 1
        resp = 1 + (self._bpm() * self.bpm_dep.get() if self.bpm_on.get() else 0)
        # respiração guiada: a mandala expande no INSPIRA e recolhe no SOLTA
        fr_resp, txt_resp = fase_respiracao(self.t, self.respira.get())
        if fr_resp is not None and self.respira_pulsa.get():
            resp *= (0.86 + fr_resp * 0.28)
        Rm = min(W, H) * .5 * self.m_esc.get() * th * resp
        centro = Image.new("RGB", (W, H), (0, 0, 0))
        dc = ImageDraw.Draw(centro)
        if self.m_modo.get() == "Anéis personalizados":
            self._cena_aneis(dc, cx, cy, Rm)
        else:
            nome = self.m_estilo.get()
            cfg = dict(ESTILOS)[nome]
            self._cena_estilo(dc, cx, cy, Rm, cfg, self.tf,
                              lambda i, t, a: self._cor_m(i, a))
        self._buf_centro = centro

        # ---- FUNDO: caleidoscópio (reflexo do centro ou símbolo próprio)
        N = max(2, int(self.f_set.get()))
        ang = 360.0 / N
        fundo_src = Image.new("RGB", (W, H), (0, 0, 0))
        df = ImageDraw.Draw(fundo_src)
        suc = (self.tf * self.f_suc.get() * .35) % 1 if self.f_suc_on.get() else 0
        off = self.f_off.get() * min(W, H) * .5

        if self.f_fonte.get().startswith("Reflexo"):
            s2 = self.f_cob.get()
            nw, nh = max(1, int(W * s2)), max(1, int(H * s2))
            amp = centro.resize((nw, nh), Image.BILINEAR)
            px = int(cx + off - nw / 2)
            py = int(cy + off * .55 - nh / 2)
            fundo_src.paste(amp, (px, py))
        else:
            cfg = dict(ESTILOS)[self.f_estilo.get()]
            Rf = DIAG * .5 * self.f_cob.get()
            self._cena_estilo(df, cx + off, cy + off * .55, Rf, cfg, self.tf,
                              self._cor_f, suc)

        # opacidade do fundo
        op = self.f_opac.get()
        if op < 1:
            fundo_src = Image.eval(fundo_src, lambda v: int(v * op))

        # banho de cor: garante que nenhum canto fique preto
        if self.f_banho.get():
            banho = Image.new("RGB", (W, H), self._cor_f(1, 3, .18))
            base = ImageChops.add(base, banho)

        # recorta a cunha e rebate em volta (prisma de espelhos)
        mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask).pieslice(
            [cx - DIAG, cy - DIAG, cx + DIAG, cy + DIAG], -ang / 2, ang / 2, fill=255)
        giro = math.degrees(self.f_giro.get() * self.tf)
        for i in range(N):
            camada = fundo_src
            if self.f_flip.get() and i % 2 == 1:
                camada = camada.transpose(Image.FLIP_TOP_BOTTOM)
            cunha = Image.new("RGB", (W, H), (0, 0, 0))
            cunha.paste(camada, (0, 0), mask)
            cunha = cunha.rotate(-(giro + i * ang), resample=Image.BILINEAR,
                                 center=(cx, cy))
            base = ImageChops.add(base, cunha)      # 'lighter': soma a luz

        if self.f_blur.get() > 0:
            base = base.filter(ImageFilter.GaussianBlur(self.f_blur.get()))

        # túnel: abre um vazio escuro no centro
        if self.f_tun_on.get():
            tr = int(min(W, H) * self.f_tun.get() * .6)
            tun = Image.new("L", (W, H), 255)
            dt = ImageDraw.Draw(tun)
            passos = 18
            for k in range(passos):
                r = int(tr * (1 - k / passos))
                v = int(255 * (k / passos) ** 1.6)
                dt.ellipse([cx - r, cy - r, cx + r, cy + r], fill=v)
            base = ImageChops.multiply(base, Image.merge("RGB", (tun, tun, tun)))

        # ---- MANDALA CENTRAL por cima
        if self.m_on.get():
            mo = self.m_opac.get()
            cm = Image.eval(centro, lambda v: int(v * mo)) if mo < 1 else centro
            base = ImageChops.add(base, cm)
            if self.m_glow.get() > 0:
                brilho = cm.filter(ImageFilter.GaussianBlur(6 * self.m_glow.get()))
                base = ImageChops.add(base, Image.eval(brilho, lambda v: int(v * .5)))

        # ---- NÚMEROS
        if self.jogos and self.n_on.get():
            dn = ImageDraw.Draw(base)
            jogo = self.jogos[self.idx]
            sort = set(jogo["n"])
            Rn = min(W, H) * .5 * self.n_raio.get()
            for n in range(1, 61):
                eh = n in sort
                if self.n_soh.get() and not eh:
                    continue
                lay = self.n_layout.get()
                if lay == "Relógio":
                    a2 = -math.pi / 2 + (n - 1) / 60 * 2 * math.pi + self.tf * .1
                    r = Rn * .88
                elif lay == "Espiral":
                    fr = (n - 1) / 59
                    a2 = fr * math.pi * 6 + self.tf * .2
                    r = Rn * (.12 + fr * .88)
                elif lay == "Anéis":
                    an, po = (n - 1) // 10, (n - 1) % 10
                    a2 = po / 10 * 2 * math.pi + self.tf * .15
                    r = Rn * (.25 + an * .15)
                else:
                    col, lin = (n - 1) % 10, (n - 1) // 10
                    px = cx - Rn * .85 + Rn * 1.7 * (col + .5) / 10
                    py = cy - Rn * .55 + Rn * 1.1 * (lin + .5) / 6
                    self._num(dn, px, py, n, eh)
                    continue
                self._num(dn, cx + r * math.cos(a2), cy + r * math.sin(a2), n, eh)

        # ---- vinheta
        if self.i_vin_on.get():
            vin = Image.new("L", (W, H), 255)
            dv = ImageDraw.Draw(vin)
            passos = 22
            forca = self.i_vin.get()
            for k in range(passos):
                fr = k / passos
                r = int(DIAG * .58 * (1 - fr))
                v = int(255 * (1 - forca * fr))
                dv.ellipse([cx - r, cy - r, cx + r, cy + r], fill=max(0, min(255, v)))
            base = ImageChops.multiply(base, Image.merge("RGB", (vin, vin, vin)))

        # ---- INSTRUÇÃO DE RESPIRAÇÃO (guia o transe)
        if fr_resp is not None and self.respira_texto.get() and txt_resp:
            from PIL import ImageFont
            di = ImageDraw.Draw(base)
            try:
                fnt = ImageFont.truetype(
                    "consola.ttf" if os.name == "nt" else
                    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                    max(18, int(min(W, H) * .045)))
            except Exception:
                fnt = ImageFont.load_default()
            # pulsa junto com a fase
            br = .55 + fr_resp * .45
            cor = (int(235 * br), int(240 * br), int(255 * br))
            di.text((W / 2, H - int(min(W, H) * .085)), txt_resp,
                    fill=cor, font=fnt, anchor="mm")
            # barrinha de progresso da fase
            bw = int(W * .26)
            x0 = int(W / 2 - bw / 2)
            y0 = H - int(min(W, H) * .050)
            di.rectangle([x0, y0, x0 + bw, y0 + 4], fill=(30, 34, 60))
            di.rectangle([x0, y0, x0 + int(bw * fr_resp), y0 + 4],
                         fill=self._cor_m(0, .95))

        self._ultima_img = base
        return base

    def _num(self, dr, x, y, n, destaque):
        from PIL import ImageFont
        try:
            f = ImageFont.truetype("consola.ttf" if os.name == "nt" else
                                   "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
                                   int(14 * self.n_tam.get() * (1.4 if destaque else 1)))
        except Exception:
            f = ImageFont.load_default()
        if destaque:
            cor = self._cor_m(0, 1.0)
        else:
            o = self.n_opac.get()
            if o <= .02:
                return
            cor = (int(170 * o), int(182 * o), int(220 * o))
        dr.text((x, y), f"{n:02d}", fill=cor, font=f, anchor="mm")

    # ---------------- loop ----------------
    def _loop(self):
        try:
            if self.rodando:
                vg = self.vel_geral.get()
                self.t += .04 * vg
                self.tf += .04 * self.f_vel.get() * vg
                for a in self.aneis:
                    if not a["frozen"]:
                        a["ang"] += .04 * a["vel"] * a["dir"] * vg

            W = max(200, self.canvas.winfo_width())
            H = max(200, self.canvas.winfo_height())
            if TEM_PIL:
                img = self._render(W, H)
                self._img_tk = ImageTk.PhotoImage(img)
                self.canvas.delete("all")
                self.canvas.create_image(0, 0, anchor="nw", image=self._img_tk)
            if self.jogos:
                j = self.jogos[self.idx]
                self.hud.config(text=f"concurso {j['c']}   ·   "
                                     f"θ {self.theta.get():.1f} Hz · {int(self.bpm.get())} bpm")
        except Exception as e:
            log.debug(f"render: {e}")
        self.after(45, self._loop)


def abrir(master, jogos=None):
    """abre a mandala numa janela própria."""
    top = tk.Toplevel(master)
    top.title("🌀 Mandala Hipnótica")
    top.geometry("1280x820")
    top.configure(bg="#03030a")
    tela = MandalaTela(top, jogos=jogos, voltar=top.destroy)
    tela.pack(fill=tk.BOTH, expand=True)
    return top
