# -*- coding: utf-8 -*-
"""
trocar_dataset25_por_megaformula.py
====================================
Substitui o botao "DATASET 2 - 5" pelo botao "Mega Formula" no
App_mega_sena_AI.py.

O QUE FAZ:

1. Modifica App_mega_sena_AI.py (cria backup .bak6):
   a) Renomeia botao "DATASET 2 - 5" -> "Mega Formula"
   b) Renomeia variavel btn_dataset25 -> btn_mega_formula
   c) Renomeia metodo _run_dataset25 -> _run_mega_formula
   d) Substitui o conteudo da funcao: ao inves de chamar
      'indicadores/mega_indicadores_pipeline_full.py', roda os 8
      scripts da pasta formula_mops/ em sequencia
   e) Reposiciona o botao: column=6 (DATASET 2-5) -> column=5 (entre
      Debate e Relatorios)
   f) Move "Gerar Relatorios" de column=5 -> column=6
   g) Atualiza tooltip
   PARA NO PRIMEIRO ERRO: se algum dos 8 scripts falhar, aborta.

2. Conserta BLOC34 (cria backup .bak6) — substitui path absoluto
   "D:\\PROGRAMAS\\MY_AI\\AI LIVROS\\..." por path relativo.

3. Valida com py_compile antes de salvar.

REVERTER (PowerShell):
   Copy-Item App_mega_sena_AI.py.bak6 App_mega_sena_AI.py -Force
   Copy-Item ml/preprocess/.../BLOC34.py.bak6 .../BLOC34.py -Force
"""
import os
import sys
import re
import shutil
import py_compile

PASTA_BASE = os.path.dirname(os.path.abspath(__file__))
APP_PATH = os.path.join(PASTA_BASE, "App_mega_sena_AI.py")
APP_BACKUP = APP_PATH + ".bak6"

BLOC34_PATH = os.path.join(
    PASTA_BASE, "formula_mops",
    "Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC34.py"
)
BLOC34_BACKUP = BLOC34_PATH + ".bak6"

# Marcador de idempotencia (se ja foi aplicado, nao re-aplica)
MARCADOR_MEGA_FORMULA = "_run_mega_formula"


# ----- Os 8 scripts da formula MOPS, na ordem deduzida pela sessao anterior -----
# (ordem pode estar errada — descoberta sera feita rodando e vendo o que quebra)
SCRIPTS_FORMULA = [
    ("formula_mops/Machine_learning_debug_Mega_formula_ORIGINAL.py",
     "Modulo 0 - Nucleo MOPS (gradient descent W_base + R_H)"),
    ("formula_mops/Machine_learning_debug_Mega_formula_1Coleta_Valor_lua_signo.py",
     "Modulo 1 - Coleta dados astrais (lua/signo)"),
    ("formula_mops/Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC12.py",
     "Modulo 2a - BLOC12 (gera df_states.csv)"),
    ("formula_mops/Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC34.py",
     "Modulo 2b - BLOC34 (DBSCAN + assinaturas)"),
    ("formula_mops/Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC567.py",
     "Modulo 2c - BLOC567 (predicao regimes)"),
    ("formula_mops/Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC89.py",
     "Modulo 2d - BLOC89 (cruzamento padroes)"),
    ("formula_mops/Machine_learning_debug_Mega_formula_Aux_Detecta_Periodo_v10.py",
     "Modulo 2e - v10 (consolidacao)"),
    ("formula_mops/Machine_learning_debug_Mega_formula_3_Regra13_Palpites.py",
     "Modulo 3 - Regra13 (palpites finais)"),
]


# ----- Nova funcao _run_mega_formula que substitui _run_dataset25 -----
NOVA_FUNCAO = '''    def _run_mega_formula(self):
        """
        Botao "Mega Formula" — roda os 8 scripts da pasta formula_mops/
        em sequencia. Para no primeiro erro.

        Substitui o antigo _run_dataset25 que rodava
        mega_indicadores_pipeline_full.py.
        """
        import logging
        import os as _os_mf

        logging.info("=" * 60)
        logging.info("Mega Formula — iniciando execucao dos 8 scripts")
        logging.info("=" * 60)

        scripts = [
SCRIPTS_LIST_PLACEHOLDER
        ]

        # Verifica se a pasta formula_mops/ existe
        pasta_mops = _os_mf.path.join(
            _os_mf.path.dirname(_os_mf.path.abspath(__file__)),
            "formula_mops"
        )
        if not _os_mf.path.isdir(pasta_mops):
            logging.error(f"\u274c Pasta formula_mops/ nao encontrada em: {pasta_mops}")
            return

        try:
            for i, (script_rel, descricao) in enumerate(scripts, 1):
                script_full = _os_mf.path.join(
                    _os_mf.path.dirname(_os_mf.path.abspath(__file__)),
                    script_rel
                )
                if not _os_mf.path.isfile(script_full):
                    logging.error(
                        f"\u274c [{i}/{len(scripts)}] Script nao encontrado: {script_rel}"
                    )
                    logging.error("Mega Formula abortada (parou no primeiro erro).")
                    return

                logging.info(
                    f"[ETA] [{i}/{len(scripts)}] {descricao}"
                )
                logging.info(f"      Arquivo: {script_rel}")

                try:
                    # Usa o helper de streaming criado pelo Script de logs
                    # (esta funcao foi injetada pelo corrigir_subprocess_capturar_logs.py)
                    _run_subprocess_streaming(
                        [sys.executable, script_full],
                        check=True
                    )
                    logging.info(f"\u2705 [{i}/{len(scripts)}] Concluido: {descricao}")
                except subprocess.CalledProcessError as e:
                    logging.error(
                        f"\u274c [{i}/{len(scripts)}] FALHOU: {descricao}"
                    )
                    logging.error(f"      Codigo de saida: {e.returncode}")
                    logging.error(
                        "Mega Formula abortada — proximos scripts nao serao executados."
                    )
                    return

            logging.info("=" * 60)
            logging.info("\u2705 Mega Formula — TODOS os 8 scripts concluidos com sucesso")
            logging.info("=" * 60)

        except Exception as e:
            logging.error(f"\u274c Erro inesperado em Mega Formula: {e}")
'''


def gerar_lista_scripts_formatada():
    """Gera a string Python da lista SCRIPTS_FORMULA pra injetar."""
    linhas = []
    for path, desc in SCRIPTS_FORMULA:
        # Escapa aspas
        path_esc = path.replace('"', '\\"')
        desc_esc = desc.replace('"', '\\"')
        linhas.append(f'            ("{path_esc}",\n             "{desc_esc}"),')
    return "\n".join(linhas)


def patch_app(content):
    """Aplica todas as mudancas no App. Retorna (novo, lista_de_mudancas)."""
    mudancas = []
    novo = content

    # ----- 1. Renomear texto do botao -----
    pat_text = re.compile(r'text="DATASET 2 - 5"')
    repl_text = 'text="Mega Fórmula"'
    novo, n = pat_text.subn(repl_text, novo)
    if n > 0:
        mudancas.append(f"[OK] 1. Texto do botao 'DATASET 2 - 5' -> 'Mega Fórmula' ({n}x)")
    else:
        mudancas.append("[AVISO] 1. Texto 'DATASET 2 - 5' nao encontrado")

    # ----- 2. Renomear todas as ocorrencias da variavel btn_dataset25 -> btn_mega_formula -----
    pat_btn = re.compile(r'\bbtn_dataset25\b')
    novo, n = pat_btn.subn('btn_mega_formula', novo)
    if n > 0:
        mudancas.append(f"[OK] 2. Variavel btn_dataset25 -> btn_mega_formula ({n}x)")
    else:
        mudancas.append("[AVISO] 2. btn_dataset25 nao encontrado")

    # ----- 3. Renomear estado UI 'dataset25_running' -> 'mega_formula_running' (se existir) -----
    pat_state = re.compile(r"['\"]dataset25_running['\"]")
    novo, n = pat_state.subn("'mega_formula_running'", novo)
    if n > 0:
        mudancas.append(f"[OK] 3. Estado 'dataset25_running' -> 'mega_formula_running' ({n}x)")

    # ----- 3b. Renomear command=self._run_dataset25 -> command=self._run_mega_formula -----
    pat_cmd = re.compile(r'(command=self\.)_run_dataset25\b')
    novo, n = pat_cmd.subn(r'\g<1>_run_mega_formula', novo)
    if n > 0:
        mudancas.append(f"[OK] 3b. command=self._run_dataset25 -> _run_mega_formula ({n}x)")

    # ----- 4. Reposicionar grid: DATASET (col 6) <-> Relatorios (col 5) -----
    # 4a) Relatorios: column=5 -> column=6
    pat_rel = re.compile(
        r'(self\.btn_relatorios\.grid\(row=0,\s*column=)5(,\s*padx=5,\s*pady=5\))'
    )
    novo2, n_rel = pat_rel.subn(r'\g<1>6\g<2>', novo)
    if n_rel > 0:
        novo = novo2
        mudancas.append(f"[OK] 4a. Relatorios: column=5 -> column=6 ({n_rel}x)")

    # 4b) Mega Formula (era btn_dataset25, ja renomeado): column=6 -> column=5
    pat_mf = re.compile(
        r'(self\.btn_mega_formula\.grid\(row=0,\s*column=)6(,\s*padx=5,\s*pady=5\))'
    )
    novo2, n_mf = pat_mf.subn(r'\g<1>5\g<2>', novo)
    if n_mf > 0:
        novo = novo2
        mudancas.append(f"[OK] 4b. Mega Formula: column=6 -> column=5 ({n_mf}x)")

    # ----- 5. Atualizar tooltip do botao -----
    # Tooltip antiga eh longa (3 linhas com \n). Substituir pra algo coerente.
    # O texto antigo comeca com "Calcula indicadores extras"
    pat_tooltip = re.compile(
        r'ToolTip\(self\.btn_mega_formula,\s*"[^"]*"(?:\s*"[^"]*")*\s*\)'
    )
    nova_tooltip = (
        'ToolTip(self.btn_mega_formula, '
        '"Mega Formula: roda os 8 scripts da pasta formula_mops/ em sequencia '
        '(Modulo 0 MOPS, 1 lua/signo, 2a-2e deteccao periodos, 3 Regra13). '
        'Para no primeiro erro. Pode demorar varios minutos.")'
    )
    novo2, n_tip = pat_tooltip.subn(nova_tooltip, novo)
    if n_tip > 0:
        novo = novo2
        mudancas.append(f"[OK] 5. Tooltip atualizado ({n_tip}x)")
    else:
        mudancas.append("[AVISO] 5. Tooltip antigo nao casou (verificar manualmente)")

    # ----- 6. Substituir o metodo _run_dataset25 -> _run_mega_formula -----
    # Padrao: localiza "    def _run_dataset25(self):" e substitui ate o
    # proximo "def " na mesma indentacao OU fim de classe.
    # Como ja renomeamos btn_dataset25 -> btn_mega_formula no passo 2, mas
    # a funcao em si ainda se chama _run_dataset25 (porque def nao casa
    # com \bbtn_dataset25\b), precisamos achar e substituir.

    # Achar inicio
    pat_def = re.compile(
        r'(    def )_run_dataset25(\(self\):.*?)(?=\n    def |\nclass |\nif __name__|\Z)',
        re.DOTALL
    )

    # Construir nova funcao com a lista
    lista_str = gerar_lista_scripts_formatada()
    nova_func = NOVA_FUNCAO.replace("SCRIPTS_LIST_PLACEHOLDER", lista_str)
    # Remove leading blank lines da nova_func
    nova_func = nova_func.lstrip("\n")

    novo2, n_def = pat_def.subn(nova_func, novo)
    if n_def > 0:
        novo = novo2
        mudancas.append(f"[OK] 6. Funcao _run_dataset25 substituida por _run_mega_formula ({n_def}x)")
    else:
        mudancas.append("[AVISO] 6. Funcao _run_dataset25 nao encontrada — "
                        "verifique se o App tem 'def _run_dataset25(self):'")

    return novo, mudancas


def patch_bloc34(content):
    """Conserta path absoluto AI LIVROS no BLOC34."""
    mudancas = []
    novo = content

    # Pega qualquer string raw com r"..." ou "..." que tenha "AI LIVROS"
    pat_path = re.compile(
        r'(input_csv\s*=\s*)r?["\']([^"\']*AI LIVROS[^"\']*)["\']'
    )
    # Substitui pelo path relativo
    repl_path = (
        r'\1"Dados_mega_formulas/df_states.csv"  '
        r'# FIX: era path absoluto "AI LIVROS" que nao existe no projeto'
    )
    novo, n = pat_path.subn(repl_path, novo)
    if n > 0:
        mudancas.append(f"[OK] BLOC34: input_csv com 'AI LIVROS' -> path relativo ({n}x)")
    else:
        # Pode ser que ja esteja consertado, ou que o nome da variavel seja outro
        mudancas.append("[AVISO] BLOC34: padrao 'input_csv = ...AI LIVROS...' nao casou")

    return novo, mudancas


def aplicar_patch(path, fix_func, label, marcador_idempotencia=None):
    """Aplica patch generico (similar ao do script anterior)."""
    print(f"\n{'-'*70}")
    print(f"  PATCHING: {label}")
    print(f"  Arquivo:  {path}")
    print(f"{'-'*70}")

    if not os.path.isfile(path):
        print(f"[AVISO] Arquivo nao encontrado: {path}")
        if "BLOC34" in label:
            print("        Pulando (talvez voce nao tenha esse arquivo no projeto)")
            return None
        print("[ERRO] Abortando — App eh obrigatorio")
        sys.exit(1)

    with open(path, "r", encoding="utf-8") as f:
        original = f.read()
    print(f"[OK] Lido: {len(original)} chars, {original.count(chr(10))+1} linhas")

    if marcador_idempotencia and marcador_idempotencia in original:
        print(f"[INFO] Marcador '{marcador_idempotencia}' ja presente.")
        print(f"       Patch ja foi aplicado. Pulando.")
        return True

    novo, mudancas = fix_func(original)
    print("[INFO] Mudancas:")
    for m in mudancas:
        print(f"    {m}")

    if novo == original:
        print("[AVISO] Nada mudou. Pulando salvamento.")
        return False

    # Validar sintaxe
    temp_path = path + ".tmp_validacao"
    with open(temp_path, "w", encoding="utf-8") as f:
        f.write(novo)
    try:
        py_compile.compile(temp_path, doraise=True)
        print("[OK] py_compile: sintaxe OK")
    except py_compile.PyCompileError as e:
        print(f"[ERRO] Sintaxe invalida apos patch:\n{e}")
        os.remove(temp_path)
        return False
    finally:
        cache = os.path.join(os.path.dirname(temp_path), "__pycache__")
        if os.path.isdir(cache):
            for f in os.listdir(cache):
                if "tmp_validacao" in f:
                    try:
                        os.remove(os.path.join(cache, f))
                    except Exception:
                        pass

    # Backup
    backup_path = path + ".bak6"
    if os.path.isfile(backup_path):
        old = backup_path + ".old"
        if os.path.isfile(old):
            os.remove(old)
        shutil.move(backup_path, old)
        print(f"[INFO] Backup .bak6 antigo movido pra .bak6.old")
    shutil.copy2(path, backup_path)
    print(f"[OK] Backup: {backup_path}")

    # Salvar
    shutil.move(temp_path, path)
    print(f"[OK] Salvo: {path}")
    return True


def main():
    print("=" * 70)
    print("  TROCAR BOTAO DATASET 2-5 -> MEGA FORMULA")
    print("=" * 70)

    sucesso_app = aplicar_patch(
        APP_PATH,
        patch_app,
        "App_mega_sena_AI.py (botao + funcao + posicao)",
        marcador_idempotencia=MARCADOR_MEGA_FORMULA,
    )

    sucesso_bloc34 = aplicar_patch(
        BLOC34_PATH,
        patch_bloc34,
        "BLOC34.py (path absoluto AI LIVROS)",
        marcador_idempotencia="# FIX: era path absoluto",
    )

    print()
    print("=" * 70)
    if sucesso_app:
        print("  ✅ APP MODIFICADO")
    else:
        print("  ❌ APP NAO MODIFICADO — verifique avisos")

    if sucesso_bloc34 is True:
        print("  ✅ BLOC34 CORRIGIDO")
    elif sucesso_bloc34 is None:
        print("  ⚠️  BLOC34 nao existe nesta pasta — pulado")
    else:
        print("  ❌ BLOC34 NAO MODIFICADO")
    print("=" * 70)
    print()
    print("PROXIMOS PASSOS:")
    print()
    print("  1. python App_mega_sena_AI.py")
    print("  2. Clica em 'Mega Fórmula' (entre Debate e Relatorios)")
    print("  3. Acompanha logs/execucao_app.log")
    print()
    print("OBS:")
    print("  - Vai rodar 8 scripts em sequencia.")
    print("  - PARA NO PRIMEIRO ERRO. Se algum quebrar, vc me cola o erro.")
    print("  - Como NAO auditamos os 8 arquivos, alguns podem quebrar")
    print("    com path absoluto, NaN, etc. Conserto na hora.")
    print()
    print("REVERTER:")
    print(f"  Copy-Item {APP_PATH}.bak6 {APP_PATH} -Force")
    print(f"  Copy-Item {BLOC34_PATH}.bak6 {BLOC34_PATH} -Force")
    print()


if __name__ == "__main__":
    main()
