# -*- coding: utf-8 -*-
"""
patch_mega_analise_botao.py
============================
Adiciona o botao "MEGA ANALISE" no App_mega_sena_AI.py, posicionado LOGO
DEPOIS do botao "Mega Formula" (coluna 6). O botao roda, em sequencia:

    1) src/mega_analise_etl_externo.py        (ETL dos dados externos)
    2) src/mega_analise_dinamica_massas.py    (cruzamentos + palpite + backtest)

Faz 4 alteracoes cirurgicas no App (sem reescrever nada):
    [1] cria self.btn_mega_analise (coluna 6) apos o btn_mega_formula
    [2] inclui o botao na lista all_buttons do _set_ui_state
    [3] habilita o botao junto com o Mega Formula (quando games_generated)
    [4] insere os metodos _run_mega_analise e _perform_mega_analise_wrapper

Idempotente: se ja foi aplicado, nao duplica. Faz backup .bak_* antes.

Uso:
    python src/patch_mega_analise_botao.py
"""

import os
import sys
import shutil
import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
APP_FILE = os.path.join(HERE, "App_mega_sena_AI.py")


# ---- blocos a injetar -------------------------------------------------------

BTN_CREATE_ANCHOR = (
    '        self.btn_mega_formula.grid(row=0, column=5, padx=5, pady=5)\n'
    '        ToolTip(self.btn_mega_formula, "Mega Formula: roda os 8 scripts da pasta formula_mops/ em sequencia (Modulo 0 MOPS, 1 lua/signo, 2a-2e deteccao periodos, 3 Regra13). Para no primeiro erro. Pode demorar varios minutos.")\n'
)

BTN_CREATE_NEW = (
    BTN_CREATE_ANCHOR +
    '\n'
    '        # --- Botao MEGA ANALISE (Dinamica de Massas) — apos a Mega Formula ---\n'
    '        self.btn_mega_analise = tk.Button(function_buttons_frame, text="MEGA ANALISE", command=self._run_mega_analise, state=\'disabled\')\n'
    '        self.btn_mega_analise.grid(row=0, column=6, padx=5, pady=5)\n'
    '        ToolTip(self.btn_mega_analise, "MEGA ANALISE: cruza os dados externos (arrecadacao, premio, cidade/UF) com a vizinhanca +-1. Calcula fator de massa, energia de zona ponderada, deriva por periodo e geomarketing. Gera abas MEGA_ANALISE no CHUTES e relatorio_mega_analise.md. Rode a Mega Formula antes.")\n'
)

ALL_BUTTONS_ANCHOR = (
    '            self.btn_ai, self.btn_relatorios, self.btn_animacao, self.btn_debate_ia, self.btn_mega_formula,# Adicionado o novo botão\n'
    '            self.btn_esoteric_lab #novo botão\n'
)
ALL_BUTTONS_NEW = (
    '            self.btn_ai, self.btn_relatorios, self.btn_animacao, self.btn_debate_ia, self.btn_mega_formula,# Adicionado o novo botão\n'
    '            self.btn_mega_analise, # MEGA ANALISE\n'
    '            self.btn_esoteric_lab #novo botão\n'
)

ENABLE_ANCHOR = (
    '            if self.games_generated:\n'
    "                self.btn_debate_ia.config(state='normal')\n"
    "                self.btn_mega_formula.config(state='normal')\n"
)
ENABLE_NEW = (
    '            if self.games_generated:\n'
    "                self.btn_debate_ia.config(state='normal')\n"
    "                self.btn_mega_formula.config(state='normal')\n"
    "                self.btn_mega_analise.config(state='normal')  # MEGA ANALISE habilita junto\n"
)

METHODS_ANCHOR = '    def _run_mega_formula(self):\n'
METHODS_NEW = (
    '    def _run_mega_analise(self):\n'
    '        """Botao MEGA ANALISE — roda ETL externo + motor de dinamica de massas."""\n'
    '        import os as _os\n'
    '        # pre-requisito: o CSV oficial externo precisa existir\n'
    '        base = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))\n'
    '        dir_ext = _os.path.join(base, "pre_processados", "dados_externos")\n'
    '        cands = [\n'
    '            _os.path.join(dir_ext, "megasena_externo_unificado.pkl"),\n'
    '            _os.path.join(dir_ext, "megasena_externo_unificado.csv"),\n'
    '            _os.path.join(dir_ext, "mega_sena_caixa_oficial.csv"),\n'
    '            _os.path.join(dir_ext, "mega_sena-1.csv"),\n'
    '        ]\n'
    '        if not any(_os.path.isfile(c) for c in cands):\n'
    '            messagebox.showwarning("MEGA ANALISE — dados externos ausentes",\n'
    '                "Coloque o CSV oficial da Caixa (com arrecadacao/cidade/UF) em:\\n\\n"\n'
    '                "pre_processados/dados_externos/mega_sena_caixa_oficial.csv\\n\\n"\n'
    '                "(e o arquivo mega_sena-1.csv que voce baixou — renomeie ou deixe como esta).")\n'
    '            return\n'
    '\n'
    '        self._set_ui_state(current_operation="mega_formula_running")\n'
    '        t = threading.Thread(target=self._perform_mega_analise_wrapper)\n'
    '        t.start()\n'
    '\n'
    '    def _perform_mega_analise_wrapper(self):\n'
    '        """Executa ETL externo + motor MEGA ANALISE em background."""\n'
    '        scripts = [\n'
    '            ("MEGA ANALISE 1/2 - ETL dados externos (arrecadacao/geo)",\n'
    '             "src/mega_analise_etl_externo.py"),\n'
    '            ("MEGA ANALISE 2/2 - cruzamentos + palpite + backtest honesto",\n'
    '             "src/mega_analise_dinamica_massas.py"),\n'
    '        ]\n'
    '        success = self._execute_ml_stage("MEGA ANALISE", scripts)\n'
    '        try:\n'
    '            if success:\n'
    '                messagebox.showinfo("MEGA ANALISE",\n'
    '                    "MEGA ANALISE concluida.\\n\\n"\n'
    '                    "Veja no CHUTES_MEGA_SENA.xlsx as abas:\\n"\n'
    '                    "  - MEGA_ANALISE (palpite + zonas + fator de massa)\\n"\n'
    '                    "  - MEGA_ANALISE_Periodos (deriva por janela de 50)\\n"\n'
    '                    "  - MEGA_ANALISE_Geo (UF x renda — exploratorio)\\n\\n"\n'
    '                    "E o relatorio honesto em Resultado/relatorio_mega_analise.md")\n'
    '        except Exception:\n'
    '            pass\n'
    '        self._set_ui_state(current_operation="idle")\n'
    '\n'
    '    def _run_mega_formula(self):\n'
)


def _aplicar(src, anchor, novo, rotulo, marcador_ja_feito):
    """Aplica um replace idempotente. Retorna (src, status_str)."""
    if marcador_ja_feito in src:
        return src, f"[JA-OK] {rotulo} (ja aplicado)"
    if anchor not in src:
        return src, f"[ERRO] {rotulo}: ancora nao encontrada (App pode ter sido alterado)"
    novo_src = src.replace(anchor, novo, 1)
    if novo_src == src:
        return src, f"[ERRO] {rotulo}: replace nao alterou nada"
    return novo_src, f"[OK]   {rotulo}"


def main():
    if not os.path.isfile(APP_FILE):
        print(f"[ERRO] App_mega_sena_AI.py nao encontrado em {APP_FILE}")
        return 1

    with open(APP_FILE, "r", encoding="utf-8", errors="replace") as f:
        src = f.read()
    original = src

    print("=" * 60)
    print("  PATCH — botao MEGA ANALISE (apos Mega Formula)")
    print("=" * 60)

    # [1] criacao do botao
    src, s1 = _aplicar(src, BTN_CREATE_ANCHOR, BTN_CREATE_NEW,
                       "[1] cria botao MEGA ANALISE (coluna 6)",
                       'self.btn_mega_analise = tk.Button')
    print("  " + s1)

    # [2] lista all_buttons
    src, s2 = _aplicar(src, ALL_BUTTONS_ANCHOR, ALL_BUTTONS_NEW,
                       "[2] inclui na lista all_buttons",
                       'self.btn_mega_analise, # MEGA ANALISE')
    print("  " + s2)

    # [3] habilitacao
    src, s3 = _aplicar(src, ENABLE_ANCHOR, ENABLE_NEW,
                       "[3] habilita junto com Mega Formula",
                       'self.btn_mega_analise.config(state=')
    print("  " + s3)

    # [4] metodos
    src, s4 = _aplicar(src, METHODS_ANCHOR, METHODS_NEW,
                       "[4] insere _run_mega_analise + wrapper",
                       'def _run_mega_analise(self):')
    print("  " + s4)

    if src == original:
        print("\n[INFO] Nada alterado (tudo ja estava aplicado ou ancoras nao batem).")
        return 0

    bak = APP_FILE + f".bak_mega_analise_{datetime.datetime.now():%Y%m%d_%H%M%S}"
    shutil.copy2(APP_FILE, bak)
    with open(APP_FILE, "w", encoding="utf-8") as f:
        f.write(src)

    # valida sintaxe
    import py_compile
    try:
        py_compile.compile(APP_FILE, doraise=True)
        sint = "sintaxe OK"
    except py_compile.PyCompileError as e:
        sint = f"ATENCAO: erro de sintaxe -> {e}"

    print(f"\n[OK] App atualizado. Backup: {os.path.basename(bak)}")
    print(f"[OK] {sint}")
    print("\nO botao 'MEGA ANALISE' aparece na coluna 6 (apos Mega Formula) e roda:")
    print("   1) src/mega_analise_etl_externo.py")
    print("   2) src/mega_analise_dinamica_massas.py")
    print("\nGera no CHUTES_MEGA_SENA.xlsx as abas MEGA_ANALISE / _Periodos / _Geo")
    print("e o Resultado/relatorio_mega_analise.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
