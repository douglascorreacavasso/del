# -*- coding: utf-8 -*-
"""
painel_chute_final.py — O PAINEL CENTRAL DO CHUTE FINAL (pedido do Doug)
==========================================================================
Le UM UNICO arquivo: o CHUTE_FINAL_<alvo>.xlsx mais recente (gerado por
gerar_chute_final.py). Sem duplicacao de logica: o painel so MOSTRA.

Novidades:
  * Seletor de HISTORICO: escolha qualquer alvo ja gerado (2956, 2957, ...)
    para conferir manualmente a evolucao. Os arquivos antigos nunca sao
    apagados; cada concurso-alvo tem o seu.
  * Mostra a aposta final (abas CHUTE_FINAL) + o rastro por dezena (AUDITORIA)
    + atalhos para as provas (PROVAS, ERROS, SIGNIFICANCIA no mesmo Excel).
"""
import os, sys, subprocess
import tkinter as tk
from tkinter import ttk, messagebox
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import gerar_chute_final as GEN
except Exception:
    GEN = None


class PainelChuteFinal(tk.Toplevel):
    def __init__(self, master=None):
        super().__init__(master)
        self.title("🎯 CHUTE FINAL — aposta + auditoria")
        self.geometry("820x720")
        self.configure(bg="#0d0d16")

        tk.Label(self, text="🎯 CHUTE FINAL", font=("Arial", 20, "bold"),
                 fg="#ffd966", bg="#0d0d16").pack(pady=(12, 0))
        tk.Label(self, text="a aposta final + de onde veio cada dezena (le o Excel versionado)",
                 fg="#aaa", bg="#0d0d16").pack()

        bar = tk.Frame(self, bg="#0d0d16"); bar.pack(fill="x", padx=16, pady=(8, 0))
        tk.Label(bar, text="Alvo (historico):", fg="#ccc", bg="#0d0d16").pack(side="left")
        self.sel = tk.StringVar()
        self.combo = ttk.Combobox(bar, textvariable=self.sel, width=14, state="readonly")
        self.combo.pack(side="left", padx=6)
        self.combo.bind("<<ComboboxSelected>>", lambda e: self._carrega())
        tk.Button(bar, text="🔄 Recarregar", command=self._refresh_lista).pack(side="left", padx=6)
        tk.Button(bar, text="📂 Abrir Excel", command=self._abrir_excel).pack(side="left")
        tk.Button(bar, text="⚙️ Gerar agora", command=self._gerar).pack(side="left", padx=6)

        self.cam_lbl = tk.Label(self, text="", fg="#6a6a80", bg="#0d0d16",
                                font=("Arial", 8)); self.cam_lbl.pack(anchor="w", padx=16)

        canvas = tk.Canvas(self, bg="#0d0d16", highlightthickness=0)
        sb = ttk.Scrollbar(self, orient="vertical", command=canvas.yview)
        self.area = tk.Frame(canvas, bg="#0d0d16")
        self.area.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=self.area, anchor="nw", width=790)
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side="left", fill="both", expand=True, padx=(16, 0), pady=10)
        sb.pack(side="right", fill="y")

        tk.Button(self, text="⟵ Fechar", command=self.destroy).pack(pady=(0, 8))
        self._versoes = []
        self._refresh_lista()

    # ---------- historico
    def _refresh_lista(self):
        self._versoes = GEN.listar_versoes() if GEN else []
        alvos = [str(a) for a, _ in self._versoes]
        self.combo["values"] = alvos
        if alvos:
            if self.sel.get() not in alvos:
                self.sel.set(alvos[0])           # mais recente
            self._carrega()
        else:
            self._vazio("Nenhum CHUTE_FINAL gerado ainda.\nClique em '⚙️ Gerar agora' "
                        "(ou rode o LAB) para criar o primeiro.")

    def _caminho_atual(self):
        alvo = self.sel.get()
        for a, cam in self._versoes:
            if str(a) == alvo:
                return cam
        return None

    def _gerar(self):
        if not GEN:
            messagebox.showwarning("Gerar", "modulo gerar_chute_final indisponivel.")
            return
        try:
            GEN.gerar()
        except Exception as e:
            messagebox.showerror("Gerar", f"Falhou: {e}")
            return
        self._refresh_lista()

    def _abrir_excel(self):
        cam = self._caminho_atual()
        if not cam or not os.path.exists(cam):
            return
        try:
            if os.name == "nt":
                os.startfile(cam)                                  # type: ignore
            elif sys.platform == "darwin":
                subprocess.Popen(["open", cam])
            else:
                subprocess.Popen(["xdg-open", cam])
        except Exception as e:
            messagebox.showinfo("Abrir", f"Abra manualmente:\n{cam}\n({e})")

    # ---------- render
    def _limpa(self):
        for w in self.area.winfo_children():
            w.destroy()

    def _vazio(self, msg):
        self._limpa()
        tk.Label(self.area, text=msg, font=("Arial", 12), fg="#c88",
                 bg="#0d0d16", justify="left").pack(pady=40)

    def _card(self, titulo, nums, origem, cor):
        f = tk.Frame(self.area, bg="#16161f", highlightbackground=cor, highlightthickness=2)
        f.pack(fill="x", pady=6, padx=2)
        tk.Label(f, text=titulo, font=("Arial", 12, "bold"), fg=cor,
                 bg="#16161f").pack(anchor="w", padx=10, pady=(6, 0))
        linha = tk.Frame(f, bg="#16161f"); linha.pack(anchor="w", padx=10, pady=4)
        for n in nums:
            tk.Label(linha, text=f"{int(n):02d}", font=("Consolas", 20, "bold"),
                     fg="#0d0d16", bg=cor, width=3).pack(side="left", padx=3)
        tk.Label(f, text=f"📍 {origem}", font=("Arial", 9), fg="#9a9ab0",
                 bg="#16161f").pack(anchor="w", padx=10, pady=(0, 8))

    def _carrega(self):
        cam = self._caminho_atual()
        if not cam:
            return
        self.cam_lbl.config(text=f"lendo: {cam}")
        self._limpa()
        try:
            xl = pd.ExcelFile(cam, engine="openpyxl")
        except Exception as e:
            self._vazio(f"Nao consegui abrir o Excel:\n{e}")
            return
        # ----- aba CHUTE_FINAL: as linhas da aposta
        cores = ["#ffd966", "#7ec8e3", "#a0e0a0"]
        try:
            cf = xl.parse("CHUTE_FINAL", header=None)
            i = 0
            for _, row in cf.iterrows():
                vals = row.tolist()
                nums = [v for v in vals if isinstance(v, (int, float)) and 1 <= v <= 60]
                rot = next((str(v) for v in vals if isinstance(v, str)
                            and ("LINHA" in v or "FUNIL" in v)), None)
                if rot and len(nums) >= 6:
                    origem = next((str(v) for v in vals if isinstance(v, str)
                                   and ("MATRIZ" in v or "SUPER_IA" in v)), "")
                    self._card(rot, nums[:6], origem, cores[i % 3]); i += 1
        except Exception as e:
            tk.Label(self.area, text=f"(CHUTE_FINAL indisponivel: {e})",
                     fg="#c88", bg="#0d0d16").pack()
        # ----- aba AUDITORIA: rastro por dezena
        try:
            au = xl.parse("AUDITORIA")
            col = {c: c for c in au.columns}
            box = tk.Frame(self.area, bg="#12121c"); box.pack(fill="x", pady=(10, 4), padx=2)
            tk.Label(box, text="🔎 RASTRO POR DEZENA (por que entrou / quem discordou)",
                     font=("Arial", 11, "bold"), fg="#ffd966", bg="#12121c").pack(anchor="w", padx=8, pady=4)
            dez_c = next((c for c in au.columns if str(c).startswith("dezena")), None)
            veio_c = next((c for c in au.columns if "veio de" in str(c)), None)
            conf_c = next((c for c in au.columns if "confianca" in str(c)), None)
            disc_c = next((c for c in au.columns if "DISCORDOU" in str(c)), None)
            for _, rr in au.iterrows():
                if dez_c is None or pd.isna(rr[dez_c]):
                    continue
                try:
                    d = int(rr[dez_c])
                except Exception:
                    continue
                txt = f"  {d:02d}  →  veio de: {rr.get(veio_c,'')}"
                if conf_c:
                    txt += f"   |  confianca {rr.get(conf_c,'')}%"
                if disc_c:
                    txt += f"   |  discordou: {rr.get(disc_c,'')}"
                tk.Label(box, text=txt, font=("Consolas", 9), fg="#cfcfe0", bg="#12121c",
                         anchor="w", justify="left", wraplength=760).pack(anchor="w", padx=8)
            tk.Label(box, text="", bg="#12121c").pack()
        except Exception:
            pass
        # ----- rodape: abas de prova
        tk.Label(self.area, text="💡 No mesmo Excel: PROVAS (walk-forward SISTEMA vs ALEATORIO), "
                 "ERROS, QUASE_ACERTO, ESTABILIDADE e SIGNIFICANCIA (FDR). "
                 "Use '📂 Abrir Excel' para as provas completas.",
                 font=("Arial", 9, "italic"), fg="#7a7a90", bg="#0d0d16",
                 wraplength=770, justify="left").pack(anchor="w", pady=(8, 4), padx=2)


if __name__ == "__main__":
    root = tk.Tk(); root.withdraw()
    PainelChuteFinal(root).mainloop()
