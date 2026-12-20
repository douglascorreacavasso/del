#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ajustar_paths_para_reorganizado.py
====================================
Roda UMA VEZ apos a migracao. Ajusta os scripts (App + meus scripts novos)
para funcionar com a estrutura reorganizada:

  Antes:                              Depois:
  -------                             -------
  cwd: raiz do projeto                cwd: raiz do projeto (igual)
  App em: ./App_mega_sena_AI.py       App em: ./src/App_mega_sena_AI.py
  dados em: ./dados_sena/             dados em: ./pre_processados/dados_brutos/
  dados em: ./Dados_mega_formulas/    dados em: ./pre_processados/dados_formulas/
  dados em: ./dados_processados/      dados em: ./pre_processados/dados_processados/
  dados em: ./dados_lua/              dados em: ./pre_processados/dados_lua/
  scripts em: ./core/, ./ml/, etc     scripts em: ./src/core/, ./src/ml/, etc

Estrategia:
  1) O App.py adiciona no topo um chdir para a raiz do projeto, garantindo
     que o cwd seja sempre a raiz, independente de como o App for invocado.
  2) Atualizar as referencias de subprocess no App: "core/X.py" -> "src/core/X.py"
  3) Atualizar paths de dados nos meus scripts novos.
  4) Criar pastas-alias de compatibilidade no INICIAR.bat para que os scripts
     antigos (que tem paths hardcoded como dados_sena/) continuem funcionando.

NOTA: Os scripts em src/ml/, src/core/, etc nao sao alterados. A camada de
compatibilidade (pastas-alias) garante que continuam funcionando como antes.
"""

import os
import re
import sys
import shutil
import datetime

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "src")
APP = os.path.join(SRC, "App_mega_sena_AI.py")


def backup(path):
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    bak = f"{path}.bak_{ts}"
    shutil.copy2(path, bak)
    return bak


# ============================================================== #
#  AJUSTE 1: App_mega_sena_AI.py — chdir para raiz + paths       #
# ============================================================== #
def ajustar_app():
    print("[1] Ajustando App_mega_sena_AI.py para a nova estrutura...")
    if not os.path.isfile(APP):
        print(f"  [ERRO] App nao encontrado: {APP}")
        return False

    with open(APP, "r", encoding="utf-8", errors="replace") as f:
        src = f.read()

    if "# [REORG] cwd-fix" in src:
        print("  [JA-OK] App ja foi ajustado para a estrutura reorganizada")
        return True

    bak = backup(APP)
    print(f"  Backup: {os.path.basename(bak)}")

    # ===== a) chdir para a raiz do projeto =====
    # localiza o primeiro 'import' depois do shebang/encoding
    chdir_block = '''# [REORG] cwd-fix — garante que o cwd seja sempre a raiz do projeto reorganizado,
# independente de como o App for invocado (clique duplo no .py, IDE, INICIAR.bat, etc).
import os as _os_reorg
import sys as _sys_reorg
_RAIZ_PROJETO = _os_reorg.path.dirname(_os_reorg.path.dirname(_os_reorg.path.abspath(__file__)))
_os_reorg.chdir(_RAIZ_PROJETO)
# adiciona src/ ao sys.path para imports relativos
_SRC_DIR = _os_reorg.path.join(_RAIZ_PROJETO, "src")
if _SRC_DIR not in _sys_reorg.path:
    _sys_reorg.path.insert(0, _SRC_DIR)

'''
    # injeta logo apos as primeiras linhas (shebang/encoding/docstring)
    # estrategia: encontra o primeiro `import` e insere ANTES
    m = re.search(r'^(\s*import\s+\w+|\s*from\s+\w+)', src, re.MULTILINE)
    if m:
        idx = m.start()
        src = src[:idx] + chdir_block + src[idx:]
    else:
        src = chdir_block + src

    # ===== b) atualizar paths de subprocess: "pasta/X.py" -> "src/pasta/X.py" =====
    # padroes em tuplas de scripts dentro do App
    prefixos = ["core/", "chutes/", "formula_mops/", "indicadores/", "regras/",
                "ml/preprocess/", "ml/analise/", "ml/hipoteses/", "ml/modelos/",
                "ml/relatorios/"]

    n_subprocess_paths = 0
    for prefixo in prefixos:
        novo = "src/" + prefixo
        # casos: "core/X.py" "chutes/X.py" etc — tipicamente entre aspas
        for delim in ['"', "'"]:
            old_pat = f"{delim}{prefixo}"
            new_pat = f"{delim}{novo}"
            cnt = src.count(old_pat)
            src = src.replace(old_pat, new_pat)
            n_subprocess_paths += cnt

    # tambem caminhos sem aspas (em listas ou f-strings) — buscar padrao
    # patterns como [..., "pasta/X.py", ...] ja foram tratados
    # mas tambem em strings concatenadas. Para reduzir risco, aplicamos APENAS
    # em strings ja entre aspas, o que ja foi feito acima.

    # ===== c) tambem o meu script extra na raiz =====
    # corrigir_bugs_botoes_revisao.py + mega_formula_* — ja estao em src/,
    # entao se aparecem precisam virar "src/X.py"
    extras = ["mega_formula_extras_combinador.py", "mega_formula_5_polos_set_cover.py",
              "corrigir_bugs_botoes_revisao.py", "patch_mega_formula_etapas_extras.py"]
    for extra in extras:
        for delim in ['"', "'"]:
            old = f'{delim}{extra}{delim}'
            new = f'{delim}src/{extra}{delim}'
            # so substitui se ainda nao tem o prefixo
            if old in src and f'src/{extra}' not in src:
                src = src.replace(old, new)

    # ===== d) paths de DADOS =====
    # dados_sena/ -> pre_processados/dados_brutos/
    # Dados_mega_formulas/ -> pre_processados/dados_formulas/
    # dados_processados/ -> pre_processados/dados_processados/
    # dados_lua/ -> pre_processados/dados_lua/
    data_paths = {
        '"dados_sena/': '"pre_processados/dados_brutos/',
        "'dados_sena/": "'pre_processados/dados_brutos/",
        '"Dados_mega_formulas/': '"pre_processados/dados_formulas/',
        "'Dados_mega_formulas/": "'pre_processados/dados_formulas/",
        '"dados_processados/': '"pre_processados/dados_processados/',
        "'dados_processados/": "'pre_processados/dados_processados/",
        '"dados_lua/': '"pre_processados/dados_lua/',
        "'dados_lua/": "'pre_processados/dados_lua/",
    }
    n_data_paths = 0
    for old, new in data_paths.items():
        cnt = src.count(old)
        src = src.replace(old, new)
        n_data_paths += cnt

    with open(APP, "w", encoding="utf-8") as f:
        f.write(src)

    print(f"  [OK] chdir-fix injetado no topo")
    print(f"  [OK] {n_subprocess_paths} paths de subprocess atualizados (core/ -> src/core/, etc)")
    print(f"  [OK] {n_data_paths} paths de dados atualizados (dados_sena/ -> pre_processados/dados_brutos/, etc)")
    return True


# ============================================================== #
#  AJUSTE 2: scripts novos (combinador + 5polos)                  #
# ============================================================== #
def ajustar_meus_scripts():
    print("\n[2] Ajustando scripts novos para a estrutura reorganizada...")
    for nome in ["mega_formula_extras_combinador.py", "mega_formula_5_polos_set_cover.py"]:
        path = os.path.join(SRC, nome)
        if not os.path.isfile(path):
            print(f"  [SKIP] {nome} nao encontrado")
            continue

        with open(path, "r", encoding="utf-8", errors="replace") as f:
            src = f.read()

        if "# [REORG] cwd-fix" in src:
            print(f"  [JA-OK] {nome} ja ajustado")
            continue

        bak = backup(path)

        # injeta chdir-fix DEPOIS de qualquer `from __future__` (que precisa ser
        # primeiro), senao antes do primeiro `import` normal
        chdir_block = '''# [REORG] cwd-fix — sobe um nivel se rodando direto, garante cwd na raiz do projeto
import os as _os_reorg
_os_reorg.chdir(_os_reorg.path.dirname(_os_reorg.path.dirname(_os_reorg.path.abspath(__file__))))

'''
        m_future = re.search(r'^from __future__ import [^\n]*\n', src, re.MULTILINE)
        if m_future:
            idx = m_future.end()
            # avanca para depois de futuros __future__ adjacentes
            while True:
                m_next = re.match(r'from __future__ import [^\n]*\n', src[idx:])
                if not m_next:
                    break
                idx += m_next.end()
            src = src[:idx] + "\n" + chdir_block + src[idx:]
        else:
            m = re.search(r'^(\s*import\s+\w+|\s*from\s+\w+)', src, re.MULTILINE)
            if m:
                idx = m.start()
                src = src[:idx] + chdir_block + src[idx:]
            else:
                src = chdir_block + src

        # atualiza paths de DADOS (porque os scripts novos foram escritos com
        # dados_sena/, Dados_mega_formulas/, etc)
        # mas dentro deles, a base e via os.path.join(BASE_DIR, "dados_sena", ...).
        # Vou atualizar essas referencias:
        substitutions = {
            '"dados_sena"': '"pre_processados", "dados_brutos"',
            "'dados_sena'": "'pre_processados', 'dados_brutos'",
            '"Dados_mega_formulas"': '"pre_processados", "dados_formulas"',
            "'Dados_mega_formulas'": "'pre_processados', 'dados_formulas'",
            '"dados_processados"': '"pre_processados", "dados_processados"',
            "'dados_processados'": "'pre_processados', 'dados_processados'",
            '"dados_lua"': '"pre_processados", "dados_lua"',
            "'dados_lua'": "'pre_processados', 'dados_lua'",
        }
        n = 0
        for old, new in substitutions.items():
            cnt = src.count(old)
            src = src.replace(old, new)
            n += cnt

        # [REORG] BASE_DIR precisa subir 1 nivel (de src/ para a raiz do projeto)
        old_base = "BASE_DIR = os.path.dirname(os.path.abspath(__file__))"
        new_base = "BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # [REORG] sobe de src/ p/ raiz"
        if old_base in src:
            src = src.replace(old_base, new_base, 1)
            n += 1

        with open(path, "w", encoding="utf-8") as f:
            f.write(src)
        print(f"  [OK] {nome} — chdir-fix + {n} paths de dados atualizados")
        print(f"       Backup: {os.path.basename(bak)}")

    return True


# ============================================================== #
#  AJUSTE 3: patch_mega_formula — caminhos do corretor + scripts  #
# ============================================================== #
def ajustar_patch_mega_formula():
    print("\n[3] Ajustando patch_mega_formula_etapas_extras.py...")
    path = os.path.join(SRC, "patch_mega_formula_etapas_extras.py")
    if not os.path.isfile(path):
        return False

    with open(path, "r", encoding="utf-8", errors="replace") as f:
        src = f.read()

    if "# [REORG-PATCH-v3]" in src:
        print("  [JA-OK]")
        return True

    bak = backup(path)

    # injetar marker
    src = "# [REORG-PATCH-v3] adaptado para estrutura reorganizada\n" + src

    # ajustar as ENTRADAS que sao adicionadas no App
    # agora o App vai chamar 'src/regras/...', 'src/mega_formula_*' etc
    src = src.replace(
        '("regras/Gera_Arquivo_base_pesos_formula_final_para_Criar_regras.py"',
        '("src/regras/Gera_Arquivo_base_pesos_formula_final_para_Criar_regras.py"'
    )
    src = src.replace(
        '("mega_formula_extras_combinador.py"',
        '("src/mega_formula_extras_combinador.py"'
    )
    src = src.replace(
        '("mega_formula_5_polos_set_cover.py"',
        '("src/mega_formula_5_polos_set_cover.py"'
    )

    # o corretor que e chamado tambem mudou de lugar
    src = src.replace(
        'corretor = os.path.join(HERE, "corrigir_bugs_botoes_revisao.py")',
        'corretor = os.path.join(HERE, "corrigir_bugs_botoes_revisao.py")  # HERE = src/'
    )

    with open(path, "w", encoding="utf-8") as f:
        f.write(src)
    print(f"  [OK] patch atualizado. Backup: {os.path.basename(bak)}")
    return True


# ============================================================== #
#  MAIN                                                           #
# ============================================================== #
def main():
    print("=" * 64)
    print("  AJUSTE DE PATHS PARA ESTRUTURA REORGANIZADA")
    print("=" * 64)
    print(f"  src/: {SRC}")
    print()

    ajustar_app()
    ajustar_meus_scripts()
    ajustar_patch_mega_formula()

    print()
    print("=" * 64)
    print("  AJUSTE COMPLETO")
    print("=" * 64)
    print()
    print("Proximo passo: rodar o INICIAR.bat na raiz do projeto")
    print("(ele cria venv, instala libs, aplica patches, e abre o App).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
