# -*- coding: utf-8 -*-
"""
matriz_viva_tela.py — MATRIZ VIVA (versão Python da tela aprovada no site)
==========================================================================
Porte fiel do protótipo HTML que o Doug aprovou, agora nativo no projeto.
É a tela do botão de ANIMAÇÃO.

  ▦ MATRIZ   14 formatos: grade 6×10, colmeia hexagonal, pirâmide, pirâmide
             invertida, diamante, triângulo, círculo, anéis, espiral, Fibonacci,
             cruz, onda, ampulheta, dispersão.
             11 ordens das dezenas: natural, reversa, pares/ímpares, por
             frequência (quentes), por atraso (frios), zigue-zague, espelhada,
             primos, Fibonacci, terminação, aleatória.

  ◎ ONDAS    cada dezena sorteada emite ondulações que crescem e somem.
             Ecos por dezena, memória de até 30 jogos (as ondas de concursos
             antigos continuam ecoando mais fracas), e INTERFERÊNCIA: onde duas
             ondas se cruzam a luz soma — os nós de encontro são marcados.
             Serve para ver frequência e padrão visualmente.

  ⧉ JOGOS    até 6 concursos simultâneos, cada um numa cor, com caleidoscópio.

Painel lateral RECOLHÍVEL (botão ☰). Renderiza com PIL num Canvas tkinter.
"""
import os, math, random, logging
import tkinter as tk
from tkinter import ttk

try:
    from PIL import Image, ImageDraw, ImageTk, ImageChops, ImageFont
    TEM_PIL = True
except Exception:
    TEM_PIL = False

log = logging.getLogger("matriz_viva")

PRIMOS = {2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59}
FIBO = [1, 2, 3, 5, 8, 13, 21, 34, 55]

FORMATOS = ["Grade 6x10 (cartela)", "Colmeia hexagonal", "Pirâmide",
            "Pirâmide invertida", "Diamante", "Triângulo", "Círculo (relógio)",
            "Anéis concêntricos", "Espiral", "Fibonacci (áurea)", "Cruz",
            "Onda senoidal", "Ampulheta", "Dispersão orgânica"]

ORDENS = ["Natural (1→60)", "Reversa (60→1)", "Pares depois ímpares",
          "Por frequência (quentes)", "Por atraso (frios)", "Zigue-zague",
          "Espelhada (meio p/ fora)", "Primos primeiro", "Fibonacci primeiro",
          "Por terminação", "Aleatória"]

PALETAS = {
    "Quente (ouro/laranja/rosa)": [45, 25, 340, 15, 60, 300],
    "Frio (ciano/azul/violeta)": [190, 215, 265, 175, 235, 290],
    "Neon (verde/magenta)": [140, 310, 55, 180, 275, 95],
    "Espectro completo": [0, 60, 120, 180, 240, 300],
    "Monocromático (ouro)": [45, 45, 45, 45, 45, 45],
}
FORMAS_ONDA = ["Círculo", "Hexágono", "Quadrado", "Estrela", "Triângulo"]


def hsl(h, s, l, a=1.0):
    h = (h % 360) / 360.0
    s = max(0., min(1., s / 100.)); l = max(0., min(1., l / 100.))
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
    a = max(0., min(1., a))
    return (int(r * 255 * a), int(g * 255 * a), int(b * 255 * a))


class MatrizVivaTela(tk.Frame):
    def __init__(self, master, jogos=None, voltar=None):
        super().__init__(master, bg="#04050c")
        self.jogos = jogos or []
        self.voltar_cb = voltar
        self.t = 0.0
        self.idx = len(self.jogos) - 1 if self.jogos else 0
        self.ultimo_idx = -1
        self.ondas = []          # {n, jogo, cor, nasce}
        self.seed = 1
        self._ordem_cache = None
        self._ordem_key = None
        self.painel_visivel = True
        self._img_tk = None
        self._ultima_img = None
        self._auto = False
        self._ult_troca = 0.0
        self._montar()
        self.after(30, self._loop)

    # ---------------- UI ----------------
    def _montar(self):
        self.palco = tk.Frame(self, bg="#04050c")
        self.palco.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.canvas = tk.Canvas(self.palco, bg="#04050c", highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)

        self.btn_painel = tk.Button(self.palco, text="✕", font=("Segoe UI", 12),
                                    bg="#151832", fg="#ffcf5c", bd=0,
                                    activebackground="#1f2447", cursor="hand2",
                                    command=self._toggle_painel)
        self.btn_painel.place(relx=1.0, x=-44, y=12, width=34, height=34)
        self.hud = tk.Label(self.palco, text="", bg="#04050c", fg="#8891b4",
                            font=("Consolas", 10))
        self.hud.place(x=14, y=10)
        self.leg = tk.Label(self.palco, text="", bg="#04050c", fg="#8891b4",
                            font=("Consolas", 9))
        self.leg.place(x=14, rely=1.0, y=-26)

        self.painel = tk.Frame(self, bg="#0a0c18", width=330)
        self.painel.pack(side=tk.RIGHT, fill=tk.Y)
        self.painel.pack_propagate(False)
        nb = ttk.Notebook(self.painel)
        nb.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)
        self._aba_matriz(self._aba(nb, "▦ Matriz"))
        self._aba_ondas(self._aba(nb, "◎ Ondas"))
        self._aba_jogos(self._aba(nb, "⧉ Jogos"))

        self.bind_all("<Tab>", lambda e: self._toggle_painel())
        self.bind_all("<Escape>", lambda e: self._toggle_painel(False))

    def _aba(self, nb, titulo):
        out = tk.Frame(nb, bg="#0a0c18")
        cv = tk.Canvas(out, bg="#0a0c18", highlightthickness=0)
        sb = ttk.Scrollbar(out, orient="vertical", command=cv.yview)
        inner = tk.Frame(cv, bg="#0a0c18")
        inner.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cv.create_window((0, 0), window=inner, anchor="nw", width=300)
        cv.configure(yscrollcommand=sb.set)
        cv.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        nb.add(out, text=titulo)
        return inner

    def _grupo(self, pai, titulo):
        g = tk.LabelFrame(pai, text=titulo, bg="#0e1120", fg="#ffcf5c",
                          font=("Segoe UI", 7, "bold"), bd=1, relief=tk.SOLID)
        g.pack(fill=tk.X, padx=6, pady=4)
        return g

    def _slider(self, pai, rot, de, ate, val, res=0.01):
        f = tk.Frame(pai, bg="#0e1120"); f.pack(fill=tk.X, padx=5, pady=1)
        tk.Label(f, text=rot, bg="#0e1120", fg="#bcc3e2",
                 font=("Segoe UI", 8)).pack(side=tk.LEFT)
        v = tk.DoubleVar(value=val)
        lb = tk.Label(f, text=f"{val:g}", bg="#0e1120", fg="#ffcf5c",
                      font=("Consolas", 8), width=5)
        lb.pack(side=tk.RIGHT)
        tk.Scale(pai, from_=de, to=ate, resolution=res, orient=tk.HORIZONTAL,
                 variable=v, showvalue=False, bg="#0e1120", fg="#e9ecff",
                 troughcolor="#1c2039", highlightthickness=0, bd=0,
                 sliderrelief=tk.FLAT, length=280,
                 command=lambda x: lb.config(text=f"{float(x):g}")).pack(fill=tk.X, padx=5)
        return v

    def _check(self, pai, rot, val=False):
        v = tk.BooleanVar(value=val)
        tk.Checkbutton(pai, text=rot, variable=v, bg="#0e1120", fg="#bcc3e2",
                       selectcolor="#151832", activebackground="#0e1120",
                       activeforeground="#e9ecff", font=("Segoe UI", 8),
                       anchor="w").pack(fill=tk.X, padx=5)
        return v

    def _combo(self, pai, valores, val):
        v = tk.StringVar(value=val)
        ttk.Combobox(pai, textvariable=v, values=valores, state="readonly",
                     font=("Segoe UI", 8)).pack(fill=tk.X, padx=5, pady=2)
        return v

    def _aba_matriz(self, p):
        g = self._grupo(p, "FORMATO")
        self.layout = self._combo(g, FORMATOS, FORMATOS[1])
        self.esc = self._slider(g, "Escala", .3, 1.6, .8)
        self.rot = self._slider(g, "Rotação", -1, 1, 0, .02)
        self.resp = self._slider(g, "Respiração", 0, 1, .15, .02)
        self.gap = self._slider(g, "Espaçamento", .5, 2, 1.0, .05)

        g = self._grupo(p, "ORDEM DAS DEZENAS")
        self.ordem = self._combo(g, ORDENS, ORDENS[0])
        self.ordem.trace_add("write", lambda *a: self._invalidar_ordem())
        tk.Button(g, text="🔀 Re-embaralhar", font=("Segoe UI", 8), bg="#151832",
                  fg="#e9ecff", bd=0, command=self._reshuffle).pack(fill=tk.X, padx=5, pady=3)

        g = self._grupo(p, "NÚMEROS")
        self.tam = self._slider(g, "Tamanho", .4, 2.5, 1.0, .05)
        self.opac = self._slider(g, "Opacidade não-sorteados", 0, 1, .30, .05)
        self.o_grade = self._check(g, "Células da grade", False)
        self.o_conexao = self._check(g, "Conectar sorteados", False)
        self.o_calor = self._check(g, "Mapa de calor (frequência)", False)
        self.o_soh = self._check(g, "Só os sorteados", False)

    def _aba_ondas(self, p):
        g = self._grupo(p, "EMISSÃO")
        self.w_on = self._check(g, "Ondulações ligadas", True)
        self.w_vel = self._slider(g, "Velocidade da onda", .1, 4, 1.0, .05)
        self.w_alc = self._slider(g, "Alcance", .1, 1.5, .55, .05)
        self.w_esp = self._slider(g, "Espessura", 1, 8, 2, 1)
        self.w_eco = self._slider(g, "Ecos por dezena", 1, 8, 3, 1)
        self.w_int = self._slider(g, "Intervalo do eco", .1, 2, .6, .05)

        g = self._grupo(p, "PERSISTÊNCIA (MEMÓRIA)")
        self.w_mem = self._slider(g, "Jogos que ecoam", 1, 30, 10, 1)
        self.w_dec = self._slider(g, "Desvanecer por jogo", .3, 1, .75, .05)

        g = self._grupo(p, "INTERFERÊNCIA")
        self.w_inter = self._check(g, "Realçar cruzamentos", True)
        self.w_forca = self._slider(g, "Força do cruzamento", 0, 3, 1.0, .1)
        self.w_nos = self._check(g, "Marcar nós (pontos de encontro)", False)
        self.w_forma = self._combo(g, FORMAS_ONDA, FORMAS_ONDA[0])

    def _aba_jogos(self, p):
        g = self._grupo(p, "SOBREPOSIÇÃO")
        self.n_jogos = self._slider(g, "Jogos simultâneos", 1, 6, 3, 1)
        self.n_jogos.trace_add("write", lambda *a: self._emitir())
        self.j_kal = self._check(g, "Modo caleidoscópio", False)
        self.j_set = self._slider(g, "Espelhos", 2, 16, 6, 1)
        self.j_giro = self._slider(g, "Giro", -1, 1, .1, .02)

        g = self._grupo(p, "PALETA")
        self.j_pal = self._combo(g, list(PALETAS), list(PALETAS)[0])

        g = self._grupo(p, "REPRODUÇÃO")
        f = tk.Frame(g, bg="#0e1120"); f.pack(fill=tk.X, padx=5, pady=3)
        tk.Button(f, text="◀", font=("Segoe UI", 8), bg="#151832", fg="#e9ecff",
                  bd=0, command=lambda: self._nav(-1)).pack(side=tk.LEFT, fill=tk.X,
                                                            expand=True, padx=1)
        self.btn_auto = tk.Button(f, text="▶ Auto", font=("Segoe UI", 8), bg="#ffcf5c",
                                  fg="#241a00", bd=0, command=self._toggle_auto)
        self.btn_auto.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=1)
        tk.Button(f, text="▶", font=("Segoe UI", 8), bg="#151832", fg="#e9ecff",
                  bd=0, command=lambda: self._nav(1)).pack(side=tk.LEFT, fill=tk.X,
                                                           expand=True, padx=1)
        self.dwell = self._slider(g, "Trocar a cada (s)", .5, 15, 3, .5)
        tk.Button(g, text="🧹 Limpar ondas", font=("Segoe UI", 8), bg="#151832",
                  fg="#e9ecff", bd=0, command=lambda: self.ondas.clear()).pack(
            fill=tk.X, padx=5, pady=2)
        if self.voltar_cb:
            tk.Button(g, text="⟵ VOLTAR", font=("Segoe UI", 8), bg="#151832",
                      fg="#e9ecff", bd=0, command=self.voltar_cb).pack(
                fill=tk.X, padx=5, pady=3)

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

    def _invalidar_ordem(self):
        self._ordem_key = None

    def _reshuffle(self):
        self.seed = random.randint(1, 9999)
        self._invalidar_ordem()

    def _nav(self, d):
        if self.jogos:
            self.idx = max(0, min(len(self.jogos) - 1, self.idx + d))

    def _toggle_auto(self):
        self._auto = not self._auto
        self.btn_auto.config(text="⏸ Parar" if self._auto else "▶ Auto",
                             bg="#8b5cff" if self._auto else "#ffcf5c",
                             fg="#fff" if self._auto else "#241a00")
        self._ult_troca = self.t

    # ---------------- dados ----------------
    def _freq(self, i):
        f = [0] * 61
        for k in range(max(0, i - 120), i + 1):
            for n in self.jogos[k]["n"]:
                f[n] += 1
        return f

    def _atraso(self, i):
        a = [999] * 61
        for n in range(1, 61):
            for k in range(i, -1, -1):
                if n in self.jogos[k]["n"]:
                    a[n] = i - k
                    break
        return a

    def _ordem_dezenas(self):
        key = (self.ordem.get(), self.idx, self.seed)
        if self._ordem_key == key and self._ordem_cache:
            return self._ordem_cache
        o = self.ordem.get()
        arr = list(range(1, 61))
        if o.startswith("Reversa"):
            arr.reverse()
        elif o.startswith("Pares"):
            arr = [n for n in arr if n % 2 == 0] + [n for n in arr if n % 2]
        elif o.startswith("Por frequência") and self.jogos:
            f = self._freq(self.idx)
            arr.sort(key=lambda n: -f[n])
        elif o.startswith("Por atraso") and self.jogos:
            a = self._atraso(self.idx)
            arr.sort(key=lambda n: -a[n])
        elif o.startswith("Zigue"):
            z = []
            for l in range(6):
                lin = arr[l * 10:l * 10 + 10]
                z += lin[::-1] if l % 2 else lin
            arr = z
        elif o.startswith("Espelhada"):
            m = []
            for k in range(30):
                m.append(30 - k)
                m.append(31 + k)
            arr = m
        elif o.startswith("Primos"):
            arr = [n for n in arr if n in PRIMOS] + [n for n in arr if n not in PRIMOS]
        elif o.startswith("Fibonacci"):
            arr = FIBO + [n for n in arr if n not in FIBO]
        elif o.startswith("Por terminação"):
            arr = [n for d in range(10) for n in range(1, 61) if n % 10 == d]
        elif o.startswith("Aleatória"):
            rnd = random.Random(self.seed)
            rnd.shuffle(arr)
        self._ordem_cache = arr
        self._ordem_key = key
        return arr

    def _slot(self, n):
        return self._ordem_dezenas().index(n)

    # ---------------- posições (14 formatos) ----------------
    def _pos(self, i, W, H):
        cx, cy = W / 2, H / 2
        R = min(W, H) * .5 * self.esc.get()
        gap = self.gap.get()
        rot = self.t * self.rot.get()
        resp = 1 + math.sin(self.t * .8) * self.resp.get() * .12
        RR = R * resp
        L = self.layout.get()
        fr = i / 59

        if L.startswith("Grade"):
            col, lin = i % 10, i // 10
            w, h = RR * 1.75 * gap, RR * 1.15 * gap
            return cx - w / 2 + w * (col + .5) / 10, cy - h / 2 + h * (lin + .5) / 6, RR * .085
        if L.startswith("Colmeia"):
            per = [7, 8, 9, 10, 9, 8, 9]
            acc = lin = col = 0
            for k, q in enumerate(per):
                if i < acc + q:
                    lin, col = k, i - acc
                    break
                acc += q
            cw, ch = RR * .30 * gap, RR * .27 * gap
            larg = (per[lin] - 1) * cw
            return (cx - larg / 2 + col * cw,
                    cy - (len(per) - 1) * ch / 2 + lin * ch, RR * .082)
        if L.startswith("Pirâmide"):
            lin = acc = col = 0
            for k in range(1, 12):
                if i < acc + k:
                    lin, col = k - 1, i - acc
                    break
                acc += k
            cw, ch = RR * .20 * gap, RR * .19 * gap
            y = cy - 10 * ch / 2 + lin * ch
            if "invertida" in L:
                y = cy + 10 * ch / 2 - lin * ch
            return cx - lin * cw / 2 + col * cw, y, RR * .07
        if L.startswith("Diamante"):
            per = [3, 5, 7, 9, 10, 9, 7, 5, 3, 2]
            acc = lin = col = 0
            for k, q in enumerate(per):
                if i < acc + q:
                    lin, col = k, i - acc
                    break
                acc += q
            cw, ch = RR * .20 * gap, RR * .19 * gap
            larg = (per[lin] - 1) * cw
            return (cx - larg / 2 + col * cw,
                    cy - (len(per) - 1) * ch / 2 + lin * ch, RR * .07)
        if L.startswith("Triângulo"):
            lado, p = i // 20, (i % 20) / 20
            a1 = -math.pi / 2 + lado * 2 * math.pi / 3 + rot
            a2 = -math.pi / 2 + (lado + 1) * 2 * math.pi / 3 + rot
            x1, y1 = cx + RR * math.cos(a1), cy + RR * math.sin(a1)
            x2, y2 = cx + RR * math.cos(a2), cy + RR * math.sin(a2)
            return x1 + (x2 - x1) * p, y1 + (y2 - y1) * p, RR * .07
        if L.startswith("Círculo"):
            a = -math.pi / 2 + fr * 2 * math.pi + rot
            return cx + RR * .88 * math.cos(a), cy + RR * .88 * math.sin(a), RR * .075
        if L.startswith("Anéis"):
            an, po = i // 12, i % 12
            a = po / 12 * 2 * math.pi + an * .26 + rot
            r = RR * (.26 + an * .17)
            return cx + r * math.cos(a), cy + r * math.sin(a), RR * .07
        if L.startswith("Espiral"):
            a = fr * math.pi * 6 + rot
            r = RR * (.12 + fr * .88)
            return cx + r * math.cos(a), cy + r * math.sin(a), RR * .075
        if L.startswith("Fibonacci"):
            phi = math.pi * (3 - math.sqrt(5))
            a = i * phi + rot
            r = RR * math.sqrt(fr) * .95
            return cx + r * math.cos(a), cy + r * math.sin(a), RR * .07
        if L.startswith("Cruz"):
            br, p = i // 15, (i % 15) / 15
            a = br * math.pi / 2 + rot
            r = RR * (.15 + p * .85)
            return cx + r * math.cos(a), cy + r * math.sin(a), RR * .07
        if L.startswith("Onda"):
            return (cx - RR + fr * RR * 2,
                    cy + math.sin(fr * math.pi * 4 + rot * 3) * RR * .45, RR * .07)
        if L.startswith("Ampulheta"):
            cima = i < 30
            k = i if cima else i - 30
            fr2 = k / 29
            larg = RR * ((1 - fr2 * .85) if cima else (.15 + fr2 * .85))
            col, lin = k % 6, k // 6
            y = cy - RR * .8 + lin * RR * .14 if cima else cy + RR * .15 + lin * RR * .14
            return cx - larg / 2 + (col / 5) * larg, y, RR * .06
        # dispersão
        rnd = random.Random(i * 977 + self.seed)
        a = rnd.random() * 2 * math.pi + rot * .3
        r = RR * (.15 + rnd.random() * .85)
        return cx + r * math.cos(a), cy + r * math.sin(a), RR * .07

    def _pos_n(self, n, W, H):
        return self._pos(self._slot(n), W, H)

    # ---------------- ondas ----------------
    def _cor_j(self, k, a=1.0, l=60):
        p = PALETAS[self.j_pal.get()]
        return hsl(p[k % len(p)], 92, l, a)

    def _emitir(self):
        if not self.jogos:
            return
        nj = int(self.n_jogos.get())
        mem = int(self.w_mem.get())
        self.ondas = [o for o in self.ondas if o["jogo"] > self.idx - mem - nj]
        for k in range(nj):
            j = self.idx - k
            if j < 0:
                continue
            for n in self.jogos[j]["n"]:
                for e in range(int(self.w_eco.get())):
                    self.ondas.append(dict(n=n, jogo=j, cor=k,
                                           nasce=self.t + e * self.w_int.get()))

    def _forma_onda(self, dr, x, y, r, cor, w):
        f = self.w_forma.get()
        if f == "Círculo":
            dr.ellipse([x - r, y - r, x + r, y + r], outline=cor, width=w)
            return
        n = {"Hexágono": 6, "Quadrado": 4, "Triângulo": 3, "Estrela": 5}[f]
        if f == "Estrela":
            pts = []
            for i in range(10):
                rr = r * (.5 if i % 2 else 1)
                a = -math.pi / 2 + i * math.pi / 5
                pts.append((x + rr * math.cos(a), y + rr * math.sin(a)))
        else:
            a0 = math.pi / 4 if f == "Quadrado" else -math.pi / 2
            pts = [(x + r * math.cos(a0 + i * 2 * math.pi / n),
                    y + r * math.sin(a0 + i * 2 * math.pi / n)) for i in range(n)]
        dr.polygon(pts, outline=cor)

    def _desenhar_ondas(self, W, H):
        camada = Image.new("RGB", (W, H), (0, 0, 0))
        if not self.w_on.get() or not self.jogos:
            return camada
        dr = ImageDraw.Draw(camada)
        alc = min(W, H) * self.w_alc.get()
        vel = self.w_vel.get() * min(W, H) * .10
        forca = self.w_forca.get() if self.w_inter.get() else 1.0
        dec = self.w_dec.get()
        nos = []

        for o in self.ondas:
            dt = self.t - o["nasce"]
            if dt < 0:
                continue
            r = dt * vel
            if r > alc or r < 1:
                continue
            x, y, _ = self._pos_n(o["n"], W, H)
            fr = r / alc
            a = (1 - fr) ** 2 * (dec ** (self.idx - o["jogo"])) * forca
            if a < .01:
                continue
            cor = self._cor_j(o["cor"], min(1, a), 62)
            # cada onda é somada em modo 'lighter' -> onde se cruzam, a luz soma
            uma = Image.new("RGB", (W, H), (0, 0, 0))
            d2 = ImageDraw.Draw(uma)
            self._forma_onda(d2, x, y, r, cor, max(1, int(self.w_esp.get())))
            camada = ImageChops.add(camada, uma)
            if self.w_nos.get():
                nos.append((x, y, r, min(1, a)))

        # nós: interseção real entre as ondas (onde elas se tocam)
        if self.w_nos.get() and len(nos) > 1:
            dn = ImageDraw.Draw(camada)
            for i in range(len(nos)):
                for j in range(i + 1, len(nos)):
                    x1, y1, r1, a1 = nos[i]
                    x2, y2, r2, a2 = nos[j]
                    d = math.hypot(x2 - x1, y2 - y1)
                    if d < 1e-3 or d >= r1 + r2 or d <= abs(r1 - r2):
                        continue
                    aa = (r1 * r1 - r2 * r2 + d * d) / (2 * d)
                    hh2 = r1 * r1 - aa * aa
                    if hh2 <= 0:
                        continue
                    hh = math.sqrt(hh2)
                    xm = x1 + aa * (x2 - x1) / d
                    ym = y1 + aa * (y2 - y1) / d
                    rx, ry = -(y2 - y1) * (hh / d), (x2 - x1) * (hh / d)
                    cor = hsl(50, 100, 75, min(a1, a2) * .9)
                    for px, py in [(xm + rx, ym + ry), (xm - rx, ym - ry)]:
                        dn.ellipse([px - 2.5, py - 2.5, px + 2.5, py + 2.5], fill=cor)
        return camada

    def _kaleido(self, img, W, H):
        if not self.j_kal.get():
            return img
        N = max(2, int(self.j_set.get()))
        ang = 360.0 / N
        cx, cy = W / 2, H / 2
        DIAG = math.hypot(W, H)
        mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask).pieslice([cx - DIAG, cy - DIAG, cx + DIAG, cy + DIAG],
                                      -ang / 2, ang / 2, fill=255)
        out = Image.new("RGB", (W, H), (0, 0, 0))
        giro = math.degrees(self.t * self.j_giro.get())
        for i in range(N):
            c = img.transpose(Image.FLIP_TOP_BOTTOM) if i % 2 else img
            cunha = Image.new("RGB", (W, H), (0, 0, 0))
            cunha.paste(c, (0, 0), mask)
            cunha = cunha.rotate(-(giro + i * ang), resample=Image.BILINEAR,
                                 center=(cx, cy))
            out = ImageChops.add(out, cunha)
        return out

    # ---------------- render ----------------
    def _render(self, W, H):
        base = Image.new("RGB", (W, H), (4, 5, 12))
        if not self.jogos:
            return base

        ondas = self._desenhar_ondas(W, H)
        ondas = self._kaleido(ondas, W, H)
        base = ImageChops.add(base, ondas)

        dr = ImageDraw.Draw(base)
        nj = int(self.n_jogos.get())
        por_jogo = []
        for k in range(nj):
            j = self.idx - k
            if j >= 0:
                por_jogo.append((k, set(self.jogos[j]["n"])))

        f = self._freq(self.idx) if self.o_calor.get() else None
        fmax = max(f[1:]) if f else 1

        if self.o_grade.get():
            for n in range(1, 61):
                x, y, r = self._pos_n(n, W, H)
                rr = r * self.tam.get()
                dr.ellipse([x - rr, y - rr, x + rr, y + rr], outline=(40, 48, 86))
        if f:
            for n in range(1, 61):
                x, y, r = self._pos_n(n, W, H)
                rr = r * 1.7 * self.tam.get()
                dr.ellipse([x - rr, y - rr, x + rr, y + rr],
                           fill=hsl(45, 90, 60, (f[n] / fmax) * .22))
        if self.o_conexao.get():
            for k, s in por_jogo:
                pts = [self._pos_n(n, W, H)[:2] for n in s]
                cor = self._cor_j(k, .35)
                for i in range(len(pts)):
                    for j2 in range(i + 1, len(pts)):
                        dr.line([pts[i], pts[j2]], fill=cor)

        try:
            fnt_p = ("consola.ttf" if os.name == "nt" else
                     "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf")
            f_norm = ImageFont.truetype(fnt_p, max(9, int(13 * self.tam.get())))
            f_dest = ImageFont.truetype(fnt_p, max(11, int(18 * self.tam.get())))
        except Exception:
            f_norm = f_dest = ImageFont.load_default()

        for n in range(1, 61):
            hits = [k for k, s in por_jogo if n in s]
            eh = bool(hits)
            if self.o_soh.get() and not eh:
                continue
            x, y, r = self._pos_n(n, W, H)
            if eh:
                cor = self._cor_j(hits[0], 1, 66)
                # se saiu em mais de um jogo, um anel por jogo
                if len(hits) > 1:
                    for ki, k in enumerate(hits):
                        rr = r * self.tam.get() * (1.5 + ki * .45)
                        dr.ellipse([x - rr, y - rr, x + rr, y + rr],
                                   outline=self._cor_j(k, .85, 64), width=2)
                dr.text((x, y), f"{n:02d}", fill=cor, font=f_dest, anchor="mm")
            else:
                o = self.opac.get()
                if o <= .02:
                    continue
                dr.text((x, y), f"{n:02d}",
                        fill=(int(170 * o), int(182 * o), int(220 * o)),
                        font=f_norm, anchor="mm")

        self._ultima_img = base
        return base

    # ---------------- loop ----------------
    def _loop(self):
        try:
            self.t += .04
            if self._auto and self.jogos and self.t - self._ult_troca > self.dwell.get():
                self.idx = (self.idx + 1) % len(self.jogos)
                self._ult_troca = self.t
            if self.idx != self.ultimo_idx:
                self._emitir()
                self.ultimo_idx = self.idx
                if self.jogos:
                    nj = int(self.n_jogos.get())
                    partes = [f"{self.jogos[self.idx-k]['c']}"
                              for k in range(nj) if self.idx - k >= 0]
                    self.leg.config(text="jogos: " + "  ·  ".join(partes))

            W = max(200, self.canvas.winfo_width())
            H = max(200, self.canvas.winfo_height())
            if TEM_PIL:
                img = self._render(W, H)
                self._img_tk = ImageTk.PhotoImage(img)
                self.canvas.delete("all")
                self.canvas.create_image(0, 0, anchor="nw", image=self._img_tk)
            if self.jogos:
                self.hud.config(text=f"CONCURSO  {self.jogos[self.idx]['c']}")
        except Exception as e:
            log.debug(f"render: {e}")
        self.after(50, self._loop)


def abrir(master, jogos=None):
    top = tk.Toplevel(master)
    top.title("🌊 Matriz Viva — Ondulações & Padrões")
    top.geometry("1280x820")
    top.configure(bg="#04050c")
    tela = MatrizVivaTela(top, jogos=jogos, voltar=top.destroy)
    tela.pack(fill=tk.BOTH, expand=True)
    return top
