# -*- coding: utf-8 -*-
"""
lab_esoterico_v2.py  (v3 — tela completa do Doug)
===================================================
LABORATORIO ESOTERICO — treino psiquico completo.

ABA 1 — TREINO:
  - Matriz em Canvas (formatos 6x10 / 10x6 / 5x12) com FLASH dos 10 ultimos
    jogos na velocidade escolhida.
  - CLIQUE marca numeros NA ORDEM (a ordem do SEU fluxo e registrada — ja
    que a Mega nao da a ordem das bolas, rastreamos a SUA).
  - MODO FLUXO: desenha SETAS de um numero a outro (as indicacoes que voce
    percebe) direto sobre a matriz; tudo salvo.
  - LISTA DE REGISTROS (desta sessao e antigas): selecione e os numeros
    aparecem na matriz; da pra carregar como base.
  - Campos: grupo, anotacao, FOCO (1-10, seu estado antes da sessao).
  - SALVAR GRUPO e SALVAR COMO CHUTE FINAL. Tempo da sessao e formato da
    matriz sao gravados automaticamente.

ABA 2 — ANALISE IA:
  - Acertos secos + zona linha (+-1) + zona coluna (+-10) por grupo e juntos;
    gap de dias vs precisao; MATRIZ PREFERIDA; padrao da ORDEM de clique
    (onde seu fluxo comeca) e DIRECAO MEDIA das suas setas; foco vs acerto.
  - Cruzamento com as 16 tecnicas -> numeros confirmados + HIPOTESE de zona.

ABA 3 — MANDALA (transe):
  - Mandala viva com os numeros dos ultimos sorteios em CAMADAS (aneis),
    cores pulsando em varios tons (frequencia ajustavel em Hz), rotacao
    lenta, paletas trocaveis, e GUIA DE RESPIRACAO 4-7-8 opcional no centro
    (tecnica classica de concentracao) — tudo ajustavel ao seu gosto.

Excel: Resultado/LAB_ESOTERICO.xlsx (REGISTROS/ANALISE_GRUPOS/HIPOTESES).
Teste standalone:  python src/laboratorio/lab_esoterico_v2.py
"""

import os, sys, math, datetime, logging
import tkinter as tk
from tkinter import ttk, messagebox
import pandas as pd

log = logging.getLogger("esoterico2")

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BRUTOS = os.path.join(BASE, "pre_processados", "dados_brutos")
RES = os.path.join(BASE, "Resultado")
HIST = os.path.join(BRUTOS, "historico_mega_sena.xlsx")
CHUTES = os.path.join(BRUTOS, "CHUTES_MEGA_SENA.xlsx")
LABX = os.path.join(RES, "LAB_ESOTERICO.xlsx")

FORMATOS = {"6 x 10": (6, 10), "10 x 6": (10, 6), "5 x 12": (5, 12)}
CEL = 52          # tamanho da celula no canvas
PALETAS = {
    "Violeta":  ["#4B0082", "#6A0DAD", "#8A2BE2", "#9370DB", "#B39DDB", "#D1C4E9"],
    "Fogo":     ["#7f0000", "#b71c1c", "#e64a19", "#ff8f00", "#ffc107", "#ffe082"],
    "Agua":     ["#01579B", "#0277BD", "#0288D1", "#03A9F4", "#4FC3F7", "#B3E5FC"],
    "Floresta": ["#1B5E20", "#2E7D32", "#388E3C", "#66BB6A", "#A5D6A7", "#DCEDC8"],
    "Arco-iris":["#e53935", "#fb8c00", "#fdd835", "#43a047", "#1e88e5", "#8e24aa"],
}


def fase_lua(dt=None):
    """Fase lunar aproximada (sem dependencias): idade sinodica desde a
    lua nova de referencia (2000-01-06 18:14 UTC), periodo 29.53059 d."""
    import datetime as _dt
    dt = dt or _dt.datetime.now()
    ref = _dt.datetime(2000, 1, 6, 18, 14)
    idade = ((dt - ref).total_seconds() / 86400.0) % 29.53059
    fases = [(1.85, "Nova"), (5.54, "Crescente"), (9.23, "Quarto Crescente"),
             (12.92, "Gibosa Cresc"), (16.61, "Cheia"), (20.30, "Gibosa Ming"),
             (23.99, "Quarto Minguante"), (27.68, "Minguante"), (99, "Nova")]
    for lim, nome in fases:
        if idade < lim:
            return nome
    return "Nova"


def _reais():
    df = pd.read_excel(HIST, engine="openpyxl")
    reais = {}
    for _, r in df.iterrows():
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
    return reais


def _salvar_registro(**kw):
    from openpyxl import Workbook, load_workbook
    os.makedirs(RES, exist_ok=True)
    COLS = ["data_hora", "concurso_alvo", "grupo", "numeros", "ordem_clique",
            "fluxo_setas", "formato", "duracao_seg", "foco", "tipo", "anotacao",
            "fase_lua", "hora"]
    if os.path.exists(LABX):
        wb = load_workbook(LABX)
    else:
        wb = Workbook(); wb.remove(wb.active)
    if "REGISTROS" not in wb.sheetnames:
        ws = wb.create_sheet("REGISTROS"); ws.append(COLS)
    ws = wb["REGISTROS"]
    # garante colunas novas em planilhas antigas
    hdr = [c.value for c in ws[1]]
    if hdr != COLS and len(hdr) < len(COLS):
        for j, c in enumerate(COLS, 1):
            ws.cell(row=1, column=j, value=c)
    ws.append([kw.get(c, "") for c in COLS])
    wb.save(LABX)


class LabEsotericoV2(tk.Toplevel):
    def __init__(self, master=None):
        super().__init__(master)
        self.title("LABORATORIO ESOTERICO — treino psiquico, fluxo e mandala")
        self.geometry("1280x800")
        self.reais = _reais()
        self.ultimo = max(self.reais) if self.reais else 0
        self.alvo = self.ultimo + 1
        self.sel_ordem = []          # ORDEM dos cliques (o fluxo do Doug)
        self.setas = []              # [(origem, destino), ...]
        self.modo = tk.StringVar(value="selecionar")
        self._flash_job = None
        self._seta_origem = None
        self._t0 = None              # inicio da sessao (1o clique)
        self._mand_job = None

        nb = ttk.Notebook(self); nb.pack(fill="both", expand=True)
        self.aba1 = tk.Frame(nb); nb.add(self.aba1, text="  TREINO  ")
        self.aba2 = tk.Frame(nb); nb.add(self.aba2, text="  ANALISE IA  ")
        self.aba3 = tk.Frame(nb); nb.add(self.aba3, text="  MANDALA (transe)  ")
        self._monta_treino(); self._monta_analise(); self._monta_mandala()
        self.protocol("WM_DELETE_WINDOW", self._voltar)

    # ============================================================ ABA 1
    def _monta_treino(self):
        f = self.aba1
        top = tk.Frame(f); top.pack(fill="x", padx=6, pady=3)
        tk.Button(top, text="⟵ VOLTAR", font=("Arial", 10, "bold"),
                  command=self._voltar).pack(side="left", padx=3)
        tk.Label(top, text=f"Alvo: {self.alvo}", font=("Arial", 10, "bold")).pack(side="left", padx=8)
        tk.Label(top, text="Formato:").pack(side="left", padx=(10, 2))
        self.fmt = tk.StringVar(value="6 x 10")
        cb = ttk.Combobox(top, textvariable=self.fmt, values=list(FORMATOS), width=7, state="readonly")
        cb.pack(side="left"); cb.bind("<<ComboboxSelected>>", lambda e: self._grade())
        tk.Label(top, text="ms/jogo:").pack(side="left", padx=(10, 2))
        self.vel = tk.IntVar(value=800)
        tk.Scale(top, from_=150, to=3000, orient="horizontal", variable=self.vel,
                 length=130, showvalue=True).pack(side="left")
        tk.Button(top, text="▶ FLASH 10", bg="#dff0d8", command=self._flash).pack(side="left", padx=4)
        tk.Button(top, text="⏸", command=self._flash_stop).pack(side="left")
        tk.Radiobutton(top, text="Selecionar", variable=self.modo, value="selecionar").pack(side="left", padx=(12, 0))
        tk.Radiobutton(top, text="Desenhar FLUXO (setas)", variable=self.modo, value="fluxo").pack(side="left")
        tk.Button(top, text="LIMPAR", command=self._limpar).pack(side="left", padx=8)

        corpo = tk.Frame(f); corpo.pack(fill="both", expand=True)
        # canvas da matriz
        self.cv = tk.Canvas(corpo, bg="white", highlightthickness=0)
        self.cv.pack(side="left", padx=8, pady=4)
        self.cv.bind("<Button-1>", self._clique)

        # painel direito: registros anteriores
        lat = tk.LabelFrame(corpo, text="Suas visoes salvas (selecione p/ VER na matriz)")
        lat.pack(side="left", fill="both", expand=True, padx=6, pady=4)
        self.lista = ttk.Treeview(lat, columns=("dt", "grupo", "nums"), show="headings", height=14)
        for c, w, t in (("dt", 120, "data"), ("grupo", 100, "grupo"), ("nums", 170, "numeros")):
            self.lista.heading(c, text=t); self.lista.column(c, width=w)
        self.lista.pack(fill="both", expand=True, padx=3, pady=3)
        self.lista.bind("<<TreeviewSelect>>", self._ver_registro)
        bts = tk.Frame(lat); bts.pack(fill="x")
        tk.Button(bts, text="🔄 Recarregar lista", command=self._carregar_lista).pack(side="left", padx=3)
        tk.Button(bts, text="⬆ Usar como base (carrega na selecao)",
                  command=self._usar_como_base).pack(side="left", padx=3)

        low = tk.Frame(f); low.pack(fill="x", padx=8, pady=3)
        tk.Label(low, text="Grupo:").grid(row=0, column=0, sticky="w")
        self.grupo = tk.Entry(low, width=18); self.grupo.grid(row=0, column=1, padx=3)
        self.grupo.insert(0, "grupo_luz")
        tk.Label(low, text="Foco(1-10):").grid(row=0, column=2, padx=(8, 2))
        self.foco = tk.Spinbox(low, from_=1, to=10, width=4); self.foco.grid(row=0, column=3)
        self.foco.delete(0, "end"); self.foco.insert(0, "7")
        tk.Button(low, text="💾 SALVAR GRUPO", bg="#d9edf7", font=("Arial", 10, "bold"),
                  command=lambda: self._salvar("grupo")).grid(row=0, column=4, padx=8)
        tk.Button(low, text="⭐ SALVAR COMO CHUTE FINAL", bg="#fcf8e3", font=("Arial", 10, "bold"),
                  command=lambda: self._salvar("chute_final")).grid(row=0, column=5, padx=4)
        tk.Label(low, text="Anotacao:").grid(row=1, column=0, sticky="nw", pady=(3, 0))
        self.anot = tk.Text(low, width=95, height=2)
        self.anot.grid(row=1, column=1, columnspan=5, pady=(3, 0), sticky="w")
        self.status = tk.Label(f, text="", fg="green"); self.status.pack()
        self._grade(); self._carregar_lista()

    # ---- grade em canvas
    def _pos(self, n):
        linhas, cols = FORMATOS[self.fmt.get()]
        r, c = (n - 1) // cols, (n - 1) % cols
        return c * CEL + 6, r * CEL + 6

    def _grade(self):
        linhas, cols = FORMATOS[self.fmt.get()]
        self.cv.config(width=cols * CEL + 12, height=linhas * CEL + 12)
        self._desenha()

    def _desenha(self, acesos=()):
        self.cv.delete("all")
        for n in range(1, 61):
            x, y = self._pos(n)
            if n in acesos:
                fill = "#77dd77"
            elif n in self.sel_ordem:
                fill = "#ffe680"
            else:
                fill = "#f4f4f4"
            self.cv.create_rectangle(x, y, x + CEL - 4, y + CEL - 4, fill=fill,
                                     outline="#bbbbbb", tags=f"c{n}")
            self.cv.create_text(x + (CEL - 4) / 2, y + (CEL - 4) / 2, text=f"{n:02d}",
                                font=("Consolas", 13, "bold"))
            # numero da ordem do clique (o SEU fluxo)
            if n in self.sel_ordem:
                self.cv.create_text(x + 10, y + 9, text=str(self.sel_ordem.index(n) + 1),
                                    font=("Arial", 8, "bold"), fill="#c0392b")
        # setas do fluxo
        for a, b in self.setas:
            xa, ya = self._pos(a); xb, yb = self._pos(b)
            self.cv.create_line(xa + CEL / 2 - 2, ya + CEL / 2 - 2,
                                xb + CEL / 2 - 2, yb + CEL / 2 - 2,
                                arrow=tk.LAST, width=2.4, fill="#c0392b")

    def _num_em(self, ev):
        linhas, cols = FORMATOS[self.fmt.get()]
        c, r = (ev.x - 6) // CEL, (ev.y - 6) // CEL
        if 0 <= r < linhas and 0 <= c < cols:
            n = int(r * cols + c + 1)
            return n if 1 <= n <= 60 else None
        return None

    def _clique(self, ev):
        n = self._num_em(ev)
        if n is None:
            return
        if self._t0 is None:
            self._t0 = datetime.datetime.now()
        if self.modo.get() == "fluxo":
            if self._seta_origem is None:
                self._seta_origem = n
                self.status.config(text=f"fluxo: origem {n:02d} — clique no destino")
            else:
                if n != self._seta_origem:
                    self.setas.append((self._seta_origem, n))
                self._seta_origem = None
                self.status.config(text=f"seta registrada ({len(self.setas)} no total)")
        else:
            if n in self.sel_ordem:
                self.sel_ordem.remove(n)
            else:
                self.sel_ordem.append(n)     # PRESERVA A ORDEM DO CLIQUE
        self._desenha()

    def _limpar(self):
        self.sel_ordem = []; self.setas = []; self._seta_origem = None
        self._t0 = None; self._desenha()

    def _flash(self):
        self._flash_stop()
        self._seq = [self.reais[c] for c in sorted(self.reais)[-10:]]
        self._i = 0; self._flash_step()

    def _flash_step(self):
        if self._i < len(self._seq):
            self._desenha(acesos=self._seq[self._i])
            self._i += 1
            self._flash_job = self.after(int(self.vel.get()), self._flash_step)
        else:
            self._flash_job = None; self._desenha()

    def _flash_stop(self):
        if self._flash_job:
            self.after_cancel(self._flash_job); self._flash_job = None
        self._desenha()

    # ---- lista de registros
    def _carregar_lista(self):
        for i in self.lista.get_children():
            self.lista.delete(i)
        if not os.path.exists(LABX):
            return
        try:
            reg = pd.read_excel(LABX, sheet_name="REGISTROS", engine="openpyxl")
            for idx, r in reg.iloc[::-1].iterrows():   # mais recente no topo
                self.lista.insert("", "end", iid=str(idx),
                                  values=(str(r.get("data_hora", ""))[:16],
                                          r.get("grupo", ""), r.get("numeros", "")))
        except Exception as e:
            log.warning(f"lista: {e}")

    def _nums_do_item(self):
        sel = self.lista.selection()
        if not sel:
            return []
        v = self.lista.item(sel[0])["values"]
        return [int(x) for x in str(v[2]).split(",") if str(x).strip().isdigit()]

    def _ver_registro(self, _e=None):
        nums = self._nums_do_item()
        if nums:
            self._desenha(acesos=nums)   # mostra em verde sem mexer na selecao

    def _usar_como_base(self):
        nums = self._nums_do_item()
        if nums:
            self.sel_ordem = list(nums)
            self._desenha()
            self.status.config(text=f"{len(nums)} numeros carregados na selecao")

    def _salvar(self, tipo):
        if not self.sel_ordem:
            messagebox.showwarning("LAB", "Clique nos numeros da sua visao primeiro.")
            return
        dur = int((datetime.datetime.now() - self._t0).total_seconds()) if self._t0 else 0
        g = self.grupo.get().strip() or "sem_nome"
        if tipo == "chute_final":
            g = f"CHUTE_FINAL::{g}"
        _salvar_registro(
            data_hora=datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            concurso_alvo=self.alvo, grupo=g,
            numeros=",".join(str(n) for n in sorted(self.sel_ordem)),
            ordem_clique=",".join(str(n) for n in self.sel_ordem),
            fluxo_setas=";".join(f"{a}>{b}" for a, b in self.setas),
            formato=self.fmt.get(), duracao_seg=dur, foco=self.foco.get(),
            tipo=tipo, anotacao=self.anot.get("1.0", "end").strip(),
            fase_lua=fase_lua(), hora=datetime.datetime.now().strftime("%H:%M"))
        self.status.config(text=f"[OK] '{g}' salvo: {len(self.sel_ordem)} nums, "
                                f"{len(self.setas)} setas, ordem preservada, {dur}s")
        self._carregar_lista(); self._limpar()

    # ============================================================ ABA 2
    def _monta_analise(self):
        f = self.aba2
        top = tk.Frame(f); top.pack(fill="x", padx=6, pady=4)
        tk.Button(top, text="⟵ VOLTAR", font=("Arial", 10, "bold"),
                  command=self._voltar).pack(side="left", padx=4)
        tk.Button(top, text="🔮 ANALISAR GRUPOS + FLUXO + CRUZAR COM AS TECNICAS",
                  bg="#fcf8e3", font=("Arial", 10, "bold"),
                  command=self._analisar).pack(side="left", padx=8)
        tk.Button(top, text="Abrir telas antigas",
                  command=self._abrir_antigo).pack(side="right", padx=6)
        self.saida = tk.Text(f, wrap="word", font=("Consolas", 10))
        self.saida.pack(fill="both", expand=True, padx=8, pady=6)

    def _analisar(self):
        self.saida.delete("1.0", "end")
        try:
            reg = pd.read_excel(LABX, sheet_name="REGISTROS", engine="openpyxl")
        except Exception:
            self._p("Nenhum registro ainda. Salve grupos na aba TREINO.")
            return
        reg["nums"] = reg["numeros"].astype(str).apply(
            lambda s: [int(x) for x in s.split(",") if x.strip().isdigit()])
        reg["dt"] = pd.to_datetime(reg["data_hora"], errors="coerce")

        def zona(ch, real):
            sec = len(set(ch) & set(real))
            zl = sum(1 for n in real if n not in ch and (n - 1 in ch or n + 1 in ch))
            zc = sum(1 for n in real if n not in ch and (n - 10 in ch or n + 10 in ch))
            return sec, zl, zc

        self._p("=" * 72)
        self._p("PRECISAO POR GRUPO (concursos ja sorteados)")
        self._p("=" * 72)
        aval = reg[reg["concurso_alvo"].isin(self.reais.keys())]
        linhas_out = []
        if len(aval):
            for g, sub in aval.groupby("grupo"):
                m = [zona(r["nums"], self.reais[int(r["concurso_alvo"])]) for _, r in sub.iterrows()]
                s = [x[0] for x in m]; zl = [x[1] for x in m]; zc = [x[2] for x in m]
                self._p(f"  {str(g)[:20]:<20} n={len(sub):<3} secos={sum(s)/len(s):.2f} "
                        f"zona_l={sum(zl)/len(zl):.2f} zona_c={sum(zc)/len(zc):.2f}")
                linhas_out.append({"grupo": g, "n": len(sub),
                                   "acertos_secos": round(sum(s)/len(s), 3),
                                   "zona_linha": round(sum(zl)/len(zl), 3),
                                   "zona_coluna": round(sum(zc)/len(zc), 3)})
            self._p("\n  GRUPOS JUNTOS (uniao por concurso):")
            for c, sub in aval.groupby("concurso_alvo"):
                u = sorted(set().union(*sub["nums"]))
                s, zl, zc = zona(u, self.reais[int(c)])
                self._p(f"    {c}: uniao {len(u)} -> secos={s} zl={zl} zc={zc}")
            if len(aval) >= 4:
                a2 = aval.sort_values("dt").copy()
                a2["gap"] = a2["dt"].diff().dt.total_seconds() / 86400
                a2["secos"] = a2.apply(lambda r: zona(r["nums"], self.reais[int(r["concurso_alvo"])])[0], axis=1)
                cg = a2[["gap", "secos"]].dropna().corr().iloc[0, 1]
                self._p(f"\n  TEMPO SEM TREINO vs PRECISAO: r={cg:+.2f} "
                        f"({'cai com o gap' if cg < -0.15 else 'sem queda clara (poucos dados)'})")
                if "foco" in a2.columns:
                    a2["foco_n"] = pd.to_numeric(a2["foco"], errors="coerce")
                    cf = a2[["foco_n", "secos"]].dropna()
                    if len(cf) >= 4:
                        self._p(f"  FOCO vs PRECISAO: r={cf.corr().iloc[0,1]:+.2f}")
        else:
            self._p("  (nenhum registro de concurso ja sorteado ainda)")

        # -------- ESOTERICO: quando voce acerta mais (lua + hora)
        if len(aval) and "fase_lua" in reg.columns:
            self._p("\n" + "=" * 72)
            self._p("QUANDO VOCE ACERTA MAIS (fase da lua e periodo do dia)")
            self._p("=" * 72)
            a3 = aval.copy()
            a3["secos"] = a3.apply(lambda r: zona(r["nums"], self.reais[int(r["concurso_alvo"])])[0], axis=1)
            if a3["fase_lua"].notna().any():
                for fl, sub in a3.groupby("fase_lua"):
                    if str(fl).strip():
                        self._p(f"  Lua {str(fl):<18} n={len(sub):<3} secos={sub['secos'].mean():.2f}")
            if "hora" in a3.columns and a3["hora"].notna().any():
                def periodo(h):
                    try:
                        hh = int(str(h)[:2])
                    except Exception:
                        return "?"
                    return ("madrugada" if hh < 6 else "manha" if hh < 12
                            else "tarde" if hh < 18 else "noite")
                a3["periodo"] = a3["hora"].apply(periodo)
                for pdia, sub in a3.groupby("periodo"):
                    self._p(f"  {pdia:<22} n={len(sub):<3} secos={sub['secos'].mean():.2f}")
            self._p("  (a fase da lua e a hora sao gravadas sozinhas a cada SALVAR)")

        # -------- SEU PADRAO: matriz preferida, ordem e fluxo
        self._p("\n" + "=" * 72)
        self._p("SEU PADRAO (matriz, ordem do clique, direcao do fluxo)")
        self._p("=" * 72)
        if "formato" in reg.columns:
            pref = reg["formato"].value_counts()
            if len(pref):
                self._p(f"  Matriz preferida: {pref.index[0]} ({pref.iloc[0]}/{len(reg)} sessoes)")
        if "ordem_clique" in reg.columns:
            prims = [int(str(s).split(",")[0]) for s in reg["ordem_clique"].dropna()
                     if str(s).split(",")[0].strip().isdigit()]
            if prims:
                lin = [(n - 1) // 10 + 1 for n in prims]; col = [(n - 1) % 10 + 1 for n in prims]
                self._p(f"  1o clique medio: linha {sum(lin)/len(lin):.1f}, coluna {sum(col)/len(col):.1f} "
                        f"(seu fluxo costuma COMECAR ai)")
        if "fluxo_setas" in reg.columns:
            dx = dy = ns = 0
            for s in reg["fluxo_setas"].dropna():
                for par in str(s).split(";"):
                    if ">" in par:
                        try:
                            a, b = (int(x) for x in par.split(">"))
                            dy += ((b - 1) // 10) - ((a - 1) // 10)
                            dx += ((b - 1) % 10) - ((a - 1) % 10)
                            ns += 1
                        except Exception:
                            pass
            if ns:
                self._p(f"  DIRECAO MEDIA das suas setas ({ns}): dx={dx/ns:+.2f} col, dy={dy/ns:+.2f} lin "
                        f"({'direita' if dx>0 else 'esquerda'}/{'baixo' if dy>0 else 'cima'})")

        # -------- cruzamento com as tecnicas
        self._p("\n" + "=" * 72)
        self._p(f"CRUZAMENTO COM AS 16 TECNICAS — {self.alvo}")
        self._p("=" * 72)
        fut = reg[reg["concurso_alvo"] == self.alvo]
        hips = []
        if not len(fut):
            self._p("  (salve um grupo para o proximo concurso primeiro)")
        else:
            try:
                dm = pd.read_excel(CHUTES, sheet_name="MATRIZ_CHUTES_HISTORICA", engine="openpyxl")
                dmf = dm[(dm["concurso"] == self.alvo) & (dm["tecnica"] != "IA_COMBINADA")]
                votos = {}
                for _, r in dmf.iterrows():
                    for i in range(1, 7):
                        v = r.get(f"n{i}")
                        if pd.notna(v):
                            votos[int(v)] = votos.get(int(v), 0) + 1
                meus = sorted(set().union(*fut["nums"]))
                conf = sorted([n for n in meus if votos.get(n, 0) >= 2], key=lambda n: -votos.get(n, 0))
                self._p(f"  Seus numeros ({len(meus)}): {meus}")
                self._p(f"  CONFIRMADOS >=2 tecnicas: {conf}")
                base = (conf or meus)[:3]
                cand = {}
                for n in meus:
                    for v in (n - 1, n + 1, n - 10, n + 10):
                        if 1 <= v <= 60 and v not in base:
                            cand[v] = cand.get(v, 0) + votos.get(v, 0) + 0.1
                hip = sorted((base + [n for n, _ in sorted(cand.items(), key=lambda kv: -kv[1])
                                      if n not in base])[:6])
                self._p(f"  HIPOTESE (1-3 seus + sua regra de zona + voto IA): {hip}")
                hips.append({"tipo": "HIPOTESE_ZONA", "concurso_alvo": self.alvo,
                             **{f"n{i+1}": hip[i] if i < len(hip) else None for i in range(6)}})
            except Exception as e:
                self._p(f"  [erro: {e}]")
        try:
            with pd.ExcelWriter(LABX, engine="openpyxl", mode="a", if_sheet_exists="replace") as w:
                if linhas_out:
                    pd.DataFrame(linhas_out).to_excel(w, sheet_name="ANALISE_GRUPOS", index=False)
                if hips:
                    pd.DataFrame(hips).to_excel(w, sheet_name="HIPOTESES", index=False)
            self._p("\n[OK] abas ANALISE_GRUPOS / HIPOTESES gravadas")
        except Exception as e:
            self._p(f"\n[aviso] gravacao: {e}")

    def _p(self, t):
        self.saida.insert("end", t + "\n"); self.saida.see("end")

    # ============================================================ ABA 3 — MANDALA
    def _monta_mandala(self):
        """[AJUSTE] a mandala pobre saiu — esta aba abre a MANDALA NOVA."""
        f = self.aba3
        tk.Button(f, text="\U0001F300 ABRIR A MANDALA NOVA (petalas neon, paletas, respiracao)",
                  font=("Arial", 13, "bold"), bg="#e8daef", height=3,
                  command=self._abre_mandala_nova).pack(expand=True, padx=40, pady=40)

    def _abre_mandala_nova(self):
        try:
            import sys as _s, os as _os
            _lab = _os.path.dirname(_os.path.abspath(__file__))
            if _lab not in _s.path:
                _s.path.insert(0, _lab)
            from mandala_transe import MandalaTranse
            MandalaTranse(self)
        except Exception as e:
            messagebox.showerror("MANDALA", f"Indisponivel: {e}")

    def _mandala_start(self):
        pass

    def _mandala_stop(self):
        pass

    # ============================================================ util
    def _abrir_antigo(self):
        try:
            import sys as _s
            _lab = os.path.dirname(os.path.abspath(__file__))
            if _lab not in _s.path:
                _s.path.insert(0, _lab)
            from laboratorio_esoterico import EsotericLabApp
            EsotericLabApp(self)
        except Exception as e:
            messagebox.showerror("LAB", f"Telas antigas indisponiveis: {e}")

    def _voltar(self):
        self._flash_stop(); self._mandala_stop()
        try:
            if self.master is not None:
                self.master.deiconify(); self.master.lift()
        except Exception:
            pass
        self.destroy()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    root = tk.Tk(); root.withdraw()
    LabEsotericoV2(root).mainloop()
