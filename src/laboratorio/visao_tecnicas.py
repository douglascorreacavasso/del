# -*- coding: utf-8 -*-
"""
visao_tecnicas.py
===================
JANELA DE VISAO GRAFICA DAS TECNICAS (botao Animacao / Visao).

O que mostra:
  - eixo X = concurso, eixo Y = dezena (1..60)
  - o SORTEIO REAL como estrelas pretas
  - cada TECNICA da MATRIZ_CHUTES_HISTORICA com um FORMATO e cor proprios
    (circulo, quadrado, triangulo, losango, x, +, ...), sobreponiveis por
    checkbox — da pra ver o "fluxo" de cada uma em cima do real
  - slider de tempo + botao PLAY: janela deslizante animada pelos concursos
  - botao SALVAR VIDEO: renderiza a animacao em GIF (Resultado/visao_tecnicas.gif)
  - botao VOLTAR: fecha e retorna a tela principal

Uso dentro do App:  VisaoTecnicas(parent_root)
Teste standalone:   python src/laboratorio/visao_tecnicas.py  (abre a janela)
"""

import os, sys, logging
import tkinter as tk
from tkinter import ttk, messagebox

import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.animation import FuncAnimation, PillowWriter
import pandas as pd

log = logging.getLogger("visao")

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BRUTOS = os.path.join(BASE, "pre_processados", "dados_brutos")
CHUTES = os.path.join(BRUTOS, "CHUTES_MEGA_SENA.xlsx")
HIST = os.path.join(BRUTOS, "historico_mega_sena.xlsx")
RES = os.path.join(BASE, "Resultado")

MARCADORES = ["o", "s", "^", "D", "v", "P", "X", "*", "h", "<", ">", "p", "8", "d", "H", "1"]
CORES = plt.cm.tab20.colors
JANELA = 40   # concursos visiveis por vez

# ── MATRIZ VIVA (fusão com a tela aprovada no site) ──────────────────────────
import math as _math
try:
    import matriz_extras as mx
    TEM_MV = True
except Exception:
    TEM_MV = False


def _carregar():
    reais = {}
    dfh = pd.read_excel(HIST, engine="openpyxl")
    for _, r in dfh.iterrows():
        try:
            c = int(r["Concurso"])
        except Exception:
            continue
        ns = r.get("Números Sorteados", "")
        if isinstance(ns, str):
            nums = [int(t) for t in ns.replace(";", ",").split(",")
                    if t.strip().isdigit() and 1 <= int(t) <= 60]
            if len(nums) == 6:
                reais[c] = nums
    dm = pd.read_excel(CHUTES, sheet_name="MATRIZ_CHUTES_HISTORICA", engine="openpyxl")
    tecnicas = [t for t in dm["tecnica"].unique()]
    chutes = {t: {} for t in tecnicas}
    for _, r in dm.iterrows():
        try:
            c = int(r["concurso"])
            chutes[r["tecnica"]][c] = [int(r[f"n{i}"]) for i in range(1, 7)
                                       if pd.notna(r[f"n{i}"])]
        except Exception:
            continue
    concs = sorted(c for c in dm["concurso"].unique())
    return reais, chutes, tecnicas, concs


class VisaoTecnicas(tk.Toplevel):
    def __init__(self, master=None):
        super().__init__(master)
        self.title("VISAO — tecnicas sobre os jogos (grafico + video)")
        self.geometry("1180x760")
        self._anim = None
        try:
            self.reais, self.chutes, self.tecnicas, self.concs = _carregar()
        except Exception as e:
            messagebox.showerror("VISAO", f"Nao consegui carregar a matriz:\n{e}\n\n"
                                 "Rode o LAB DINAMICA antes (gera a MATRIZ_CHUTES_HISTORICA).")
            self.destroy()
            return

        # ---------- topo: controles ----------
        top = tk.Frame(self); top.pack(fill="x", padx=6, pady=4)
        tk.Button(top, text="⟵ VOLTAR", font=("Arial", 10, "bold"),
                  command=self._voltar).pack(side="left", padx=4)
        tk.Button(top, text="▶ PLAY", command=self._play).pack(side="left", padx=4)
        tk.Button(top, text="⏸ PARAR", command=self._parar).pack(side="left", padx=4)
        tk.Button(top, text="🎞 SALVAR VIDEO (GIF)", command=self._salvar_video
                  ).pack(side="left", padx=8)
        # ── MODO: gráfico de técnicas  ou  MATRIZ VIVA (ondulações)
        tk.Label(top, text="  Modo:").pack(side="left", padx=(12, 2))
        self.modo = tk.StringVar(value="Gráfico (técnicas)")
        cbm = ttk.Combobox(top, textvariable=self.modo, state="readonly", width=22,
                           values=["Gráfico (técnicas)", "🌊 MATRIZ VIVA (ondulações)"])
        cbm.pack(side="left")
        cbm.bind("<<ComboboxSelected>>", lambda e: self._desenhar())

        tk.Label(top, text="Posicao:").pack(side="left", padx=(14, 2))
        self.pos = tk.IntVar(value=max(0, len(self.concs) - JANELA))
        self.slider = tk.Scale(top, from_=0, to=max(0, len(self.concs) - JANELA),
                               orient="horizontal", variable=self.pos, length=330,
                               showvalue=False, command=lambda _e: self._desenhar())
        self.slider.pack(side="left")

        # ---------- lateral: tecnicas (checkbox) ----------
        corpo = tk.Frame(self); corpo.pack(fill="both", expand=True)
        lat = tk.LabelFrame(corpo, text="Tecnicas (formato proprio)")
        lat.pack(side="left", fill="y", padx=4, pady=4)
        self.vars = {}
        padrao_on = {"IA_COMBINADA", "Geometria_M", "ESPELHO"}
        for i, t in enumerate(self.tecnicas):
            v = tk.BooleanVar(value=(t in padrao_on))
            self.vars[t] = v
            mk = MARCADORES[i % len(MARCADORES)]
            tk.Checkbutton(lat, text=f"{mk}  {t}", variable=v, anchor="w",
                           command=self._desenhar).pack(fill="x", padx=3)

        # ---------- painel MATRIZ VIVA (somado, não substitui nada) ----------
        if TEM_MV:
            mvf = tk.LabelFrame(corpo, text="Matriz Viva")
            mvf.pack(side="left", fill="y", padx=4, pady=4)

            tk.Label(mvf, text="Formato:").pack(anchor="w", padx=3)
            self.mv_formato = tk.StringVar(value=mx.FORMATOS[1])
            ttk.Combobox(mvf, textvariable=self.mv_formato, values=mx.FORMATOS,
                         state="readonly", width=20).pack(padx=3, pady=1)

            tk.Label(mvf, text="Ordem das dezenas:").pack(anchor="w", padx=3, pady=(6, 0))
            self.mv_ordem = tk.StringVar(value=mx.ORDENS[0])
            ttk.Combobox(mvf, textvariable=self.mv_ordem, values=mx.ORDENS,
                         state="readonly", width=20).pack(padx=3, pady=1)

            self.mv_ondas = tk.BooleanVar(value=True)
            tk.Checkbutton(mvf, text="Ondulações", variable=self.mv_ondas,
                           anchor="w", command=self._desenhar).pack(fill="x", padx=3, pady=(6, 0))
            self.mv_nos = tk.BooleanVar(value=True)
            tk.Checkbutton(mvf, text="Marcar nós (encontros)", variable=self.mv_nos,
                           anchor="w", command=self._desenhar).pack(fill="x", padx=3)
            self.mv_tec_ondas = tk.BooleanVar(value=True)
            tk.Checkbutton(mvf, text="Técnicas também emitem", variable=self.mv_tec_ondas,
                           anchor="w", command=self._desenhar).pack(fill="x", padx=3)
            self.mv_calor = tk.BooleanVar(value=False)
            tk.Checkbutton(mvf, text="Mapa de calor", variable=self.mv_calor,
                           anchor="w", command=self._desenhar).pack(fill="x", padx=3)

            tk.Label(mvf, text="Jogos simultâneos:").pack(anchor="w", padx=3, pady=(6, 0))
            self.mv_njogos = tk.IntVar(value=3)
            tk.Scale(mvf, from_=1, to=6, orient="horizontal", variable=self.mv_njogos,
                     length=150, command=lambda _e: self._desenhar()).pack(padx=3)

            tk.Label(mvf, text="Memória (jogos que ecoam):").pack(anchor="w", padx=3)
            self.mv_memoria = tk.IntVar(value=10)
            tk.Scale(mvf, from_=1, to=30, orient="horizontal", variable=self.mv_memoria,
                     length=150, command=lambda _e: self._desenhar()).pack(padx=3)

            tk.Label(mvf, text="Ecos por dezena:").pack(anchor="w", padx=3)
            self.mv_ecos = tk.IntVar(value=3)
            tk.Scale(mvf, from_=1, to=8, orient="horizontal", variable=self.mv_ecos,
                     length=150, command=lambda _e: self._desenhar()).pack(padx=3)

            tk.Label(mvf, text="Forma da onda:").pack(anchor="w", padx=3, pady=(4, 0))
            self.mv_forma = tk.StringVar(value=mx.FORMAS_ONDA[0])
            ttk.Combobox(mvf, textvariable=self.mv_forma, values=mx.FORMAS_ONDA,
                         state="readonly", width=20).pack(padx=3, pady=1)

            self.mv_emissor = mx.Ondas()
            self.mv_t = 0.0
            self.mv_ultimo = -1
            self.after(150, self._mv_tick)

        # ---------- grafico ----------
        self.fig, self.ax = plt.subplots(figsize=(9.6, 6.4))
        self.canvas = FigureCanvasTkAgg(self.fig, master=corpo)
        self.canvas.get_tk_widget().pack(side="left", fill="both", expand=True)
        self.protocol("WM_DELETE_WINDOW", self._voltar)
        self._desenhar()

    # ------------------------------------------------ desenho
    def _desenhar(self, pos=None):
        # MODO MATRIZ VIVA assume o desenho inteiro
        if TEM_MV and self.modo.get().startswith("🌊"):
            try:
                self._desenhar_matriz_viva(pos)
                return
            except Exception as e:
                import traceback; traceback.print_exc()
        self.ax.clear()
        i0 = int(self.pos.get()) if pos is None else int(pos)
        vis = self.concs[i0:i0 + JANELA]
        # real: estrelas pretas
        xs, ys = [], []
        for c in vis:
            for n in self.reais.get(c, []):
                xs.append(c); ys.append(n)
        self.ax.scatter(xs, ys, marker="*", s=90, c="black", label="REAL", zorder=5)
        # tecnicas ligadas
        for i, t in enumerate(self.tecnicas):
            if not self.vars[t].get():
                continue
            mk = MARCADORES[i % len(MARCADORES)]
            cor = CORES[i % len(CORES)]
            xs, ys = [], []
            for c in vis:
                for n in self.chutes[t].get(c, []):
                    xs.append(c); ys.append(n)
            self.ax.scatter(xs, ys, marker=mk, s=34, facecolors="none",
                            edgecolors=[cor], linewidths=1.4, label=t, zorder=3)
        self.ax.set_ylim(0, 61); self.ax.set_ylabel("dezena")
        self.ax.set_xlabel("concurso")
        self.ax.grid(alpha=0.25)
        self.ax.legend(loc="upper left", fontsize=7, ncol=2)
        self.ax.set_title("Tecnicas (formas) sobre o sorteio real (estrela preta)")
        self.canvas.draw_idle()

    # ══════════════════════════════════════════════════════════════════════
    #  MATRIZ VIVA — fusão: a matriz das 60 dezenas com ondulações que se
    #  cruzam, formatos, ordens e N concursos. As TÉCNICAS continuam vivas:
    #  cada técnica ligada marca (e pode emitir ondas) nas suas dezenas.
    # ══════════════════════════════════════════════════════════════════════
    def _mv_tick(self):
        """mantém as ondas crescendo mesmo com o PLAY parado."""
        try:
            if (self.modo.get().startswith("🌊") and self.mv_ondas.get()
                    and self._anim is None):
                self.mv_t += 0.12
                self._desenhar_matriz_viva()
        except Exception:
            pass
        try:
            self.after(130, self._mv_tick)
        except Exception:
            pass

    def _mv_freq_atraso(self, alvo):
        freq = [0] * 61
        atraso = [999] * 61
        anteriores = [c for c in self.concs if c <= alvo]
        for c in anteriores[-120:]:
            for n in self.reais.get(c, []):
                freq[n] += 1
        for n in range(1, 61):
            for k, c in enumerate(reversed(anteriores)):
                if n in self.reais.get(c, []):
                    atraso[n] = k
                    break
        return freq, atraso

    def _desenhar_matriz_viva(self, pos=None):
        import matplotlib.patches as mpatches
        self.ax.clear()

        i0 = int(self.pos.get()) if pos is None else int(pos)
        vis = self.concs[i0:i0 + JANELA]
        if not vis:
            return
        alvo = vis[-1]                       # concurso em foco
        idx_alvo = self.concs.index(alvo)

        fmt = self.mv_formato.get()
        ordem = self.mv_ordem.get()
        nj = max(1, int(self.mv_njogos.get()))
        t = self.mv_t

        freq = atraso = None
        if "frequência" in ordem or "atraso" in ordem or self.mv_calor.get():
            freq, atraso = self._mv_freq_atraso(alvo)

        posn = mx.posicoes(fmt, ordem, freq, atraso, t)

        # ---------- ONDULAÇÕES (dos sorteios reais)
        ativas = []
        forma = self.mv_forma.get()
        if self.mv_ondas.get():
            jogos = {}
            for k in range(int(self.mv_memoria.get()) + nj + 1):
                j = idx_alvo - k
                if j < 0:
                    break
                jogos[j] = self.reais.get(self.concs[j], [])
            if idx_alvo != self.mv_ultimo:
                self.mv_emissor.emitir(idx_alvo, jogos, nj, int(self.mv_ecos.get()),
                                       0.6, int(self.mv_memoria.get()))
                self.mv_ultimo = idx_alvo
            self.mv_emissor.t = t
            ativas = self.mv_emissor.ativas(idx_alvo, alcance=5.0, velocidade=1.1,
                                            decaimento=0.75)
            # as técnicas também emitem ondas (fusão dos dois conceitos)
            if self.mv_tec_ondas.get():
                for i, t_ in enumerate(self.tecnicas):
                    if not self.vars[t_].get():
                        continue
                    fase = (t * 1.0 + i * 0.5) % 3.4
                    r = fase * 1.1
                    if 0.2 < r < 4.6:
                        a = max(0.0, (1 - r / 4.6) ** 2) * 0.5
                        ck = i % len(mx.CORES_JOGOS)
                        for n in self.chutes[t_].get(alvo, []):
                            if a > 0.03:
                                ativas.append((n, r, a, ck))

        # nós: só das ondas reais (limita p/ não travar com muitas ondas)
        nos = None
        if self.mv_nos.get() and ativas:
            base_nos = ativas if len(ativas) <= 80 else ativas[:80]
            nos = mx.Ondas.nos(base_nos, posn)

        # ---------- N concursos reais, cada um numa cor
        por_jogo = []
        for k in range(nj):
            j = idx_alvo - k
            if j < 0:
                continue
            por_jogo.append((k, set(self.reais.get(self.concs[j], [])), self.concs[j]))

        # ---------- técnicas ligadas → (nome, cor, dezenas)
        tecnicas = []
        for i, t_ in enumerate(self.tecnicas):
            if self.vars[t_].get():
                cor = CORES[i % len(CORES)]
                cor_hex = "#%02x%02x%02x" % (int(cor[0] * 255), int(cor[1] * 255),
                                             int(cor[2] * 255))
                tecnicas.append((t_, cor_hex, self.chutes[t_].get(alvo, [])))

        freq_calor = freq if self.mv_calor.get() else None

        # ══════ RENDER BONITO (PIL) — o visual do site: glow, luz somada ══════
        try:
            import matriz_render_pil as rp
        except Exception:
            rp = None

        if rp is not None and rp.TEM_PIL:
            fig_w, fig_h = self.fig.get_size_inches()
            dpi = self.fig.get_dpi()
            W = max(700, int(fig_w * dpi))
            H = max(460, int(fig_h * dpi))
            img = rp.render_cena(W, H, posn, ondas_ativas=ativas, por_jogo=por_jogo,
                                 forma=forma, nos=nos, tecnicas=tecnicas,
                                 freq=freq_calor, glow=1.0, tam_num=1.0)
            self.ax.clear()
            self.ax.axis("off")
            self.fig.patch.set_facecolor("#0b0c16")
            if img is not None:
                import numpy as _np
                self.ax.imshow(_np.asarray(img), aspect="auto", zorder=0)
            # legenda dos concursos (canto)
            leg = "   ".join(str(c) for _, _, c in por_jogo)
            self.ax.set_title(
                f"MATRIZ VIVA — {fmt.split('(')[0].strip()} · "
                f"{ordem.split('(')[0].strip()} · concursos: {leg}",
                color="#e9ecff", fontsize=10)
            self.canvas.draw_idle()
            return

        # ---------- fallback matplotlib (se não tiver Pillow) ----------
        self.ax.set_facecolor("#04050c")
        self.fig.patch.set_facecolor("#0b0c16")
        self.ax.set_xlim(-1.4, mx.MATRIX_COLS + 1.4)
        self.ax.set_ylim(-1.6, mx.MATRIX_ROWS + 1.4)
        self.ax.set_aspect("equal")
        self.ax.axis("off")
        self.ax.invert_yaxis()
        for n, r, a, ck in ativas:
            if n in posn:
                x, y = posn[n]
                self.ax.add_patch(mpatches.Circle(
                    (x, y), r, fill=False, edgecolor=mx.CORES_JOGOS[ck % 6],
                    linewidth=1.3, alpha=min(0.8, a * 0.8), zorder=2))
        for n in range(1, 61):
            if n not in posn:
                continue
            x, y = posn[n]
            hits = [k for k, s_, _ in por_jogo if n in s_]
            if hits:
                cor = mx.CORES_JOGOS[hits[0] % len(mx.CORES_JOGOS)]
                for ki, k in enumerate(hits):
                    self.ax.add_patch(mpatches.Circle(
                        (x, y), 0.30 + ki * 0.15, fill=False,
                        edgecolor=mx.CORES_JOGOS[k % 6], linewidth=1.8, zorder=7))
                self.ax.text(x, y, f"{n:02d}", color=cor, ha="center", va="center",
                             fontsize=9, weight="bold", zorder=9)
            else:
                self.ax.text(x, y, f"{n:02d}", color="#7e88ad", ha="center",
                             va="center", fontsize=6.5, alpha=0.5, zorder=4)
        self.ax.set_title(f"MATRIZ VIVA — concurso {alvo}", color="#e9ecff", fontsize=10)
        self.canvas.draw_idle()

    # ------------------------------------------------ animacao
    def _play(self):
        self._parar()
        ini = int(self.pos.get())
        frames = range(ini, max(0, len(self.concs) - JANELA) + 1, 2)

        def upd(f):
            if TEM_MV and self.modo.get().startswith("🌊"):
                self.mv_t += 0.12
            self.pos.set(f)
            self._desenhar(f)
            return []
        self._anim = FuncAnimation(self.fig, upd, frames=frames,
                                   interval=350, repeat=False, blit=False)
        self.canvas.draw_idle()

    def _parar(self):
        if self._anim is not None:
            try:
                self._anim.event_source.stop()
            except Exception:
                pass
            self._anim = None

    def _salvar_video(self):
        self._parar()
        os.makedirs(RES, exist_ok=True)
        destino = os.path.join(RES, "visao_tecnicas.gif")
        frames = range(0, max(0, len(self.concs) - JANELA) + 1, 3)

        def upd(f):
            if TEM_MV and self.modo.get().startswith("🌊"):
                self.mv_t += 0.12
            self._desenhar(f)
            return []
        anim = FuncAnimation(self.fig, upd, frames=frames, interval=300, blit=False)
        try:
            anim.save(destino, writer=PillowWriter(fps=3))
            messagebox.showinfo("VISAO", f"Video salvo:\n{destino}")
        except Exception as e:
            messagebox.showerror("VISAO", f"Falha ao salvar video: {e}")

    # ------------------------------------------------ voltar
    def _voltar(self):
        self._parar()
        try:
            if self.master is not None:
                self.master.deiconify()
                self.master.lift()
        except Exception:
            pass
        self.destroy()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    root = tk.Tk(); root.withdraw()
    win = VisaoTecnicas(root)
    win.mainloop()
