# -*- coding: utf-8 -*-
"""
patch_lab_e_atualizador.py
============================
Adiciona DOIS botoes novos ao App, ao lado do MEGA ANALISE:

  [LAB DINAMICA]  — coluna 7 — roda o Laboratorio de Dinamica Complexa
                    (espaco de estados, RQA, Kuramoto, Lyapunov, anomalias,
                    maquina de hipoteses) sobre todo o historico. Gera as abas
                    LAB_Dinamica_Resumo / _Chute / _Backtest.

  [ATUALIZAR DADOS] — coluna 8 — busca os resultados mais recentes em varias
                    fontes (Caixa + comunitarias) e faz merge no historico.

Idempotente. Faz backup. Valida sintaxe.

Uso:
    python src/patch_lab_e_atualizador.py
"""

import os
import sys
import shutil
import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(HERE, "App_mega_sena_AI.py")


def backup(p):
    b = p + f".bak_lab_{datetime.datetime.now():%Y%m%d_%H%M%S}"
    shutil.copy2(p, b)
    return b


def aplicar(src, anchor, novo, rotulo, ja):
    if ja in src:
        return src, f"[JA-OK] {rotulo}"
    if anchor not in src:
        return src, f"[ERRO] {rotulo}: ancora nao encontrada"
    ns = src.replace(anchor, novo, 1)
    return ns, (f"[OK]   {rotulo}" if ns != src else f"[ERRO] {rotulo}: nada mudou")


def main():
    if not os.path.isfile(APP):
        print(f"[ERRO] App nao encontrado: {APP}")
        return 1
    src = open(APP, encoding="utf-8", errors="replace").read()
    original = src

    print("=" * 60)
    print("  PATCH — botoes LAB DINAMICA + ATUALIZAR DADOS")
    print("=" * 60)

    # [1] cria os 2 botoes apos o btn_mega_analise
    anchor_btn = (
        '        self.btn_mega_analise.grid(row=0, column=6, padx=5, pady=5)\n'
    )
    novo_btn = (
        anchor_btn +
        '\n'
        '        # --- Botao LAB DINAMICA (Laboratorio de Dinamica Complexa) ---\n'
        '        self.btn_lab_dinamica = tk.Button(function_buttons_frame, text="LAB DINAMICA", command=self._run_lab_dinamica, state=\'disabled\')\n'
        '        self.btn_lab_dinamica.grid(row=0, column=7, padx=5, pady=5)\n'
        '        ToolTip(self.btn_lab_dinamica, "Laboratorio de Dinamica Complexa: trata cada concurso como estado de um sistema dinamico. Roda 5 modulos (espaco de estados/Takens, RQA, Kuramoto, Lyapunov, anomalias) com validacao por surrogate. Gera abas LAB_Dinamica_* e um chute de consenso. So acende verde se houver padrao real.")\n'
        '\n'
        '        # --- Botao ATUALIZAR DADOS (busca resultados novos online) ---\n'
        '        self.btn_atualizar = tk.Button(function_buttons_frame, text="ATUALIZAR DADOS", command=self._run_atualizar_dados)\n'
        '        self.btn_atualizar.grid(row=0, column=8, padx=5, pady=5)\n'
        '        ToolTip(self.btn_atualizar, "Busca os resultados mais recentes da Mega-Sena em varias fontes (Caixa + comunitarias) e adiciona ao seu historico. Precisa de internet. Depois propaga pros modulos automaticamente.")\n'
    )
    src, s1 = aplicar(src, anchor_btn, novo_btn,
                      "[1] cria botoes LAB + ATUALIZAR", "self.btn_lab_dinamica = tk.Button")
    print("  " + s1)

    # [2] inclui na lista all_buttons
    anchor_all = '            self.btn_mega_analise, # MEGA ANALISE\n'
    novo_all = (
        '            self.btn_mega_analise, # MEGA ANALISE\n'
        '            self.btn_lab_dinamica, self.btn_atualizar, # LAB + ATUALIZAR\n'
    )
    src, s2 = aplicar(src, anchor_all, novo_all,
                      "[2] inclui na all_buttons", "self.btn_lab_dinamica, self.btn_atualizar,")
    print("  " + s2)

    # [3] habilita o LAB junto com Mega Formula (atualizar fica sempre ativo)
    anchor_en = "                self.btn_mega_analise.config(state='normal')  # MEGA ANALISE habilita junto\n"
    novo_en = (
        "                self.btn_mega_analise.config(state='normal')  # MEGA ANALISE habilita junto\n"
        "                self.btn_lab_dinamica.config(state='normal')  # LAB habilita junto\n"
    )
    src, s3 = aplicar(src, anchor_en, novo_en,
                      "[3] habilita LAB", "self.btn_lab_dinamica.config(state='normal')")
    print("  " + s3)

    # [4] insere os metodos _run_lab_dinamica e _run_atualizar_dados antes de _run_mega_analise
    anchor_m = "    def _run_mega_analise(self):\n"
    novo_m = (
        '    def _run_lab_dinamica(self):\n'
        '        """Botao LAB DINAMICA — roda o Laboratorio de Dinamica Complexa."""\n'
        '        self._set_ui_state(current_operation="mega_formula_running")\n'
        '        t = threading.Thread(target=self._perform_lab_dinamica_wrapper)\n'
        '        t.start()\n'
        '\n'
        '    def _perform_lab_dinamica_wrapper(self):\n'
        '        scripts = [\n'
        '            ("LAB DINAMICA - 5 modulos de sistemas dinamicos (com surrogate)",\n'
        '             "src/mega_lab_dinamica_complexa.py"),\n'
        '        ]\n'
        '        success = self._execute_ml_stage("LAB DINAMICA", scripts)\n'
        '        try:\n'
        '            if success:\n'
        '                messagebox.showinfo("LAB DINAMICA",\n'
        '                    "Laboratorio de Dinamica Complexa concluido.\\n\\n"\n'
        '                    "Veja no CHUTES_MEGA_SENA.xlsx:\\n"\n'
        '                    "  - LAB_Dinamica_Resumo (veredito dos 5 modulos)\\n"\n'
        '                    "  - LAB_Dinamica_Chute (chute de consenso)\\n"\n'
        '                    "  - LAB_Dinamica_Backtest (acerto por concurso)\\n\\n"\n'
        '                    "E o relatorio em Resultado/relatorio_lab_dinamica.md")\n'
        '        except Exception:\n'
        '            pass\n'
        '        self._set_ui_state(current_operation="idle")\n'
        '\n'
        '    def _run_atualizar_dados(self):\n'
        '        """Botao ATUALIZAR DADOS — busca resultados novos online."""\n'
        '        self._set_ui_state(current_operation="mega_formula_running")\n'
        '        t = threading.Thread(target=self._perform_atualizar_wrapper)\n'
        '        t.start()\n'
        '\n'
        '    def _perform_atualizar_wrapper(self):\n'
        '        scripts = [\n'
        '            ("ATUALIZAR DADOS - busca resultados novos (Caixa + comunitarias)",\n'
        '             "src/mega_atualizar_dados.py"),\n'
        '        ]\n'
        '        success = self._execute_ml_stage("ATUALIZAR DADOS", scripts)\n'
        '        try:\n'
        '            messagebox.showinfo("ATUALIZAR DADOS",\n'
        '                "Atualizacao concluida.\\n\\n"\n'
        '                "Se havia concursos novos, eles foram adicionados ao historico "\n'
        '                "e propagados aos modulos. Rode a Mega Formula / MEGA ANALISE de "\n'
        '                "novo para recalcular com os dados novos.\\n\\n"\n'
        '                "(Se nenhuma fonte respondeu, verifique sua internet/firewall.)")\n'
        '        except Exception:\n'
        '            pass\n'
        '        self._set_ui_state(current_operation="idle")\n'
        '\n'
        '    def _run_mega_analise(self):\n'
    )
    src, s4 = aplicar(src, anchor_m, novo_m,
                      "[4] insere metodos LAB + ATUALIZAR", "def _run_lab_dinamica(self):")
    print("  " + s4)

    if src == original:
        print("\n[INFO] Nada alterado.")
        return 0

    bak = backup(APP)
    open(APP, "w", encoding="utf-8").write(src)

    import py_compile
    try:
        py_compile.compile(APP, doraise=True)
        sint = "sintaxe OK"
    except py_compile.PyCompileError as e:
        sint = f"ATENCAO sintaxe: {e}"

    print(f"\n[OK] App atualizado. Backup: {os.path.basename(bak)}")
    print(f"[OK] {sint}")
    print("\nBotoes novos:")
    print("   coluna 7: LAB DINAMICA")
    print("   coluna 8: ATUALIZAR DADOS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
