# -*- coding: utf-8 -*-
"""
corrigir_bugs_botoes_revisao.py
================================
APLICA CORRECOES PARA OS BUGS REAIS DETECTADOS NA AUDITORIA DOS BOTOES.

Cada correcao e atomica e tem checagem de "ja aplicado". Faz backup antes.

Bugs corrigidos:

  [BUG-1 CRITICO] ml/preprocess/Machine_Learning_pre_processa_dados.py
      Botao 3 (Processar Dados), script 2/12.
      Erro: TypeError: Invalid value '[nan nan nan ... nan nan nan]' for dtype 'str'
      Causa: `df.loc[:, col] = pd.to_numeric(...)` forca pandas a reusar o dtype
             atual da coluna; em pandas 2.x, atribuir um array float-com-NaN numa
             coluna string explode em vez de fazer upcast.
      Fix:   trocar para `df[col] = pd.to_numeric(...)` (substituicao de coluna
             inteira, o dtype e recalculado).

  [BUG-2 CRITICO] ml/analise/Machine_Learning_analise_estrutural_avancada_cosmica.py
      Botao 3, script 11/12.
      Erro: TypeError: Invalid value '0.5' for dtype 'int64'
      Causa: a coluna 'Convergencia_Esoterica_Trilateral_Score' e inicializada
             como inteiro (0), e depois recebe `+= 0.5`. Pandas 2.x nao faz
             mais upcast int->float automatico.
      Fix:   inicializar como float (0.0) na criacao.

  [BUG-3 LOCALE] ml/analise/Machine_Learning_analise_estrutural_superGrid.py
      Botao 3, script 9/12.
      Erro: locale.Error: unsupported locale setting
      Causa: chamada a `locale.setlocale(locale.LC_TIME, 'pt_BR.utf8')` sem
             checar se a locale existe no sistema. Em Windows ingles ou Linux
             minimo, falha.
      Fix:   envolver em try/except, com fallback silencioso.

  [BUG-4 FRAGIL] ml/preprocess/Machine_Learning_SuperCalculos.py
      Botao 2 (Calculos), script 3/4.
      Erro potencial: ModuleNotFoundError: No module named 'win32com'
      Causa: `import win32com.client` no topo do arquivo. Se rodar fora do
             Windows ou se pywin32 nao estiver instalado, o script nem
             carrega — mesmo as partes que nao usam Excel COM.
      Fix:   transformar em import condicional com flag _HAS_WIN32.
             (As funcoes que precisam de Excel ja tem try/except no codigo
             real, entao o restante continua funcionando.)

Uso:
    python corrigir_bugs_botoes_revisao.py
"""

import os
import sys
import shutil
import datetime
from typing import Tuple

HERE = os.path.dirname(os.path.abspath(__file__))


def backup(path: str, tag: str) -> str:
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    bak = path + f".bak_{tag}_{ts}"
    shutil.copy2(path, bak)
    return bak


def aplicar_fix(path: str, old: str, new: str, tag: str, descricao: str) -> bool:
    """Aplica um fix se a marca antiga ainda existe e a nova nao."""
    if not os.path.isfile(path):
        print(f"  [SKIP] {os.path.basename(path)} — arquivo nao encontrado")
        return False

    with open(path, "r", encoding="utf-8", errors="replace") as f:
        src = f.read()

    if new in src:
        print(f"  [JA-OK] {os.path.basename(path)} — {descricao} (ja aplicado)")
        return False

    if old not in src:
        print(f"  [SKIP] {os.path.basename(path)} — {descricao} (marca antiga nao encontrada — outra versao do arquivo?)")
        return False

    bak = backup(path, tag)
    new_src = src.replace(old, new, 1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(new_src)
    print(f"  [FIX OK] {os.path.basename(path)} — {descricao}")
    print(f"           Backup: {os.path.basename(bak)}")
    return True


# ============================================================== #
# BUG 1: pre_processa_dados — df.loc[:, col] em dtype 'string'    #
# ============================================================== #
def fix_bug1_pre_processa_dados() -> bool:
    """
    Troca TODAS as ocorrencias de `df.loc[:, col] = <expressao>` por
    `df[col] = <expressao>` dentro de `aplicar_transformacoes_adicionais`,
    cobrindo tanto o ramo numeric quanto o categorical.
    """
    print("\n[BUG-1] pre_processa_dados.py — df.loc[:, col] em coluna string")
    print("-" * 64)
    path = os.path.join(HERE, "ml", "preprocess", "Machine_Learning_pre_processa_dados.py")

    if not os.path.isfile(path):
        print(f"  [SKIP] arquivo nao encontrado")
        return False

    with open(path, "r", encoding="utf-8", errors="replace") as f:
        src = f.read()

    marker_done = "# [BUG-1 FIX v2 completo]"
    if marker_done in src:
        print(f"  [JA-OK] todas as ocorrencias ja foram corrigidas")
        return False

    # contar ocorrencias antes
    n_antes = src.count("df.loc[:, col] = ")
    if n_antes == 0:
        print(f"  [SKIP] nenhum df.loc[:, col] = encontrado (codigo diferente do esperado)")
        return False

    bak = backup(path, "bug1_pre_processa_v2")

    # substituicao em massa apenas dentro do escopo de aplicar_transformacoes_adicionais
    # estrategia: trocar todas as `df.loc[:, col] = ` por `df[col] = ` no arquivo inteiro,
    # ja que esse padrao so aparece nessa funcao (verificamos antes com grep)
    src_novo = src.replace("df.loc[:, col] = ", "df[col] = ")

    n_depois = src_novo.count("df.loc[:, col] = ")
    n_trocadas = n_antes - n_depois

    # adiciona marker no header da funcao para idempotencia
    marker_insert = "def aplicar_transformacoes_adicionais(df):"
    if marker_insert in src_novo:
        src_novo = src_novo.replace(
            marker_insert,
            f"# {marker_done} — trocadas {n_trocadas} ocorrencias de df.loc[:, col] por df[col]\n"
            + marker_insert,
            1,
        )

    with open(path, "w", encoding="utf-8") as f:
        f.write(src_novo)

    print(f"  [FIX OK] {n_trocadas} ocorrencias trocadas: df.loc[:, col] = ... -> df[col] = ...")
    print(f"           Backup: {os.path.basename(bak)}")
    return True


# ============================================================== #
# BUG 2: cosmica — int += 0.5 em coluna int64                     #
# ============================================================== #
def fix_bug2_cosmica() -> bool:
    print("\n[BUG-2] analise_estrutural_avancada_cosmica.py — int64 += float")
    print("-" * 64)
    path = os.path.join(HERE, "ml", "analise", "Machine_Learning_analise_estrutural_avancada_cosmica.py")

    if not os.path.isfile(path):
        print(f"  [SKIP] arquivo nao encontrado")
        return False

    with open(path, "r", encoding="utf-8", errors="replace") as f:
        src = f.read()

    if "# [BUG-2 FIX]" in src:
        print(f"  [JA-OK] cosmica.py (ja aplicado)")
        return False

    # localiza a inicializacao da coluna Convergencia_Esoterica_Trilateral_Score
    # e troca por 0.0 (float)
    candidatos = [
        ("df['Convergencia_Esoterica_Trilateral_Score'] = 0\n",
         "df['Convergencia_Esoterica_Trilateral_Score'] = 0.0  # [BUG-2 FIX] float para receber +0.5\n"),
        ("df['Convergencia_Esoterica_Trilateral_Score'] = 0\r\n",
         "df['Convergencia_Esoterica_Trilateral_Score'] = 0.0  # [BUG-2 FIX] float para receber +0.5\r\n"),
        ('df["Convergencia_Esoterica_Trilateral_Score"] = 0\n',
         'df["Convergencia_Esoterica_Trilateral_Score"] = 0.0  # [BUG-2 FIX] float para receber +0.5\n'),
    ]

    fixed = False
    for old, new in candidatos:
        if old in src:
            bak = backup(path, "bug2_cosmica")
            src = src.replace(old, new, 1)
            with open(path, "w", encoding="utf-8") as f:
                f.write(src)
            print(f"  [FIX OK] coluna Convergencia_Esoterica_Trilateral_Score inicializada como 0.0")
            print(f"           Backup: {os.path.basename(bak)}")
            fixed = True
            break

    if not fixed:
        # fallback: procurar e ajustar dinamicamente as 2 linhas onde acontece o +=
        old_inc = "df.loc[i, 'Convergencia_Esoterica_Trilateral_Score'] += 0.5"
        if old_inc in src:
            # injeta uma conversao explicita antes do loop
            marker = "def analisar_convergencia_esoterica_trilateral(df):"
            inject = (
                "def analisar_convergencia_esoterica_trilateral(df):\n"
                "    # [BUG-2 FIX] garante dtype float na coluna alvo antes do loop\n"
                "    if 'Convergencia_Esoterica_Trilateral_Score' in df.columns:\n"
                "        df['Convergencia_Esoterica_Trilateral_Score'] = df['Convergencia_Esoterica_Trilateral_Score'].astype(float)\n"
            )
            if marker in src and "# [BUG-2 FIX]" not in src:
                bak = backup(path, "bug2_cosmica")
                src = src.replace(marker, inject, 1)
                with open(path, "w", encoding="utf-8") as f:
                    f.write(src)
                print(f"  [FIX OK] dtype da coluna forcado para float no inicio da funcao")
                print(f"           Backup: {os.path.basename(bak)}")
                fixed = True

    if not fixed:
        print(f"  [SKIP] marca antiga nao localizada (arquivo modificado por outro patch?)")
    return fixed


# ============================================================== #
# BUG 3: superGrid — locale.setlocale sem try                     #
# ============================================================== #
def fix_bug3_supergrid_locale() -> bool:
    print("\n[BUG-3] analise_estrutural_superGrid.py — locale sem try/except")
    print("-" * 64)
    path = os.path.join(HERE, "ml", "analise", "Machine_Learning_analise_estrutural_superGrid.py")

    if not os.path.isfile(path):
        print(f"  [SKIP] arquivo nao encontrado")
        return False

    with open(path, "r", encoding="utf-8", errors="replace") as f:
        src = f.read()

    if "# [BUG-3 FIX]" in src:
        print(f"  [JA-OK] superGrid.py (ja aplicado)")
        return False

    # Fix REAL: o problema e dt.day_name(locale='pt_BR') e Timestamp.day_name(locale='pt_BR')
    # que falham em sistemas onde a locale pt_BR nao esta instalada.
    # Estrategia: substituir as duas chamadas conhecidas.

    if "# [BUG-3 FIX v2]" in src:
        print(f"  [JA-OK] superGrid.py (v2 ja aplicado)")
        return False

    # garante import de locale e datetime
    if "import locale" not in src:
        src = src.replace("import pandas as pd", "import locale\nimport pandas as pd", 1)

    # injeta uma funcao auxiliar no topo do arquivo
    helper = '''
# [BUG-3 FIX v2] helper para gerar nome do dia da semana em pt_BR sem depender de locale
_DIAS_PT = {0: "Segunda-feira", 1: "Terça-feira", 2: "Quarta-feira",
            3: "Quinta-feira", 4: "Sexta-feira", 5: "Sábado", 6: "Domingo"}

def _day_name_pt(data):
    """Retorna o nome do dia da semana em portugues sem depender da locale do SO.
    Aceita Timestamp, datetime ou Series de datetimes."""
    import pandas as _pd
    if hasattr(data, "dt"):
        return data.dt.weekday.map(_DIAS_PT)
    if data is None or (hasattr(_pd, "isna") and _pd.isna(data)):
        return None
    try:
        return _DIAS_PT.get(int(data.weekday()), "")
    except Exception:
        return ""
'''

    marker_funcs = "def pre_calculate_day_of_week_stats"
    if marker_funcs in src and "_day_name_pt" not in src:
        src = src.replace(marker_funcs, helper + "\n" + marker_funcs, 1)

    # troca as 2 chamadas conhecidas
    sub1_old = "df_temp['Dia_Semana'] = df_temp['Data'].dt.day_name(locale='pt_BR')"
    sub1_new = "df_temp['Dia_Semana'] = _day_name_pt(df_temp['Data'])  # [BUG-3 FIX v2]"
    sub2_old = "day_name = current_date.day_name(locale='pt_BR')"
    sub2_new = "day_name = _day_name_pt(current_date)  # [BUG-3 FIX v2]"

    n_trocas = 0
    if sub1_old in src:
        src = src.replace(sub1_old, sub1_new, 1)
        n_trocas += 1
    if sub2_old in src:
        src = src.replace(sub2_old, sub2_new, 1)
        n_trocas += 1

    if n_trocas > 0:
        bak = backup(path, "bug3_supergrid_v2")
        with open(path, "w", encoding="utf-8") as f:
            f.write(src)
        print(f"  [FIX OK] {n_trocas} chamadas day_name(locale='pt_BR') substituidas por helper sem locale")
        print(f"           Backup: {os.path.basename(bak)}")
        return True

    # fallback: locale.setlocale tradicional
    candidatos = [
        ("locale.setlocale(locale.LC_TIME, 'pt_BR.utf8')",
         "try:\n    locale.setlocale(locale.LC_TIME, 'pt_BR.utf8')\n"
         "except locale.Error:\n    try:\n        locale.setlocale(locale.LC_TIME, 'Portuguese_Brazil.1252')\n"
         "    except locale.Error:\n        pass  # [BUG-3 FIX]"),
    ]
    for old_b, new_b in candidatos:
        if old_b in src:
            bak = backup(path, "bug3_supergrid")
            src = src.replace(old_b, new_b, 1)
            with open(path, "w", encoding="utf-8") as f:
                f.write(src)
            print(f"  [FIX OK] locale.setlocale envelopado em try/except")
            print(f"           Backup: {os.path.basename(bak)}")
            return True

    print(f"  [SKIP] marca antiga nao localizada")
    return False


# ============================================================== #
# BUG 4: SuperCalculos — import win32com sem try                  #
# ============================================================== #
def fix_bug4_supercalculos_win32() -> bool:
    print("\n[BUG-4] SuperCalculos.py — import win32com sem fallback")
    print("-" * 64)
    path = os.path.join(HERE, "ml", "preprocess", "Machine_Learning_SuperCalculos.py")

    if not os.path.isfile(path):
        print(f"  [SKIP] arquivo nao encontrado")
        return False

    with open(path, "r", encoding="utf-8", errors="replace") as f:
        src = f.read()

    if "# [BUG-4 FIX]" in src:
        print(f"  [JA-OK] SuperCalculos.py (ja aplicado)")
        return False

    old = "import win32com.client as win32 # Biblioteca para interação com Excel no Windows"
    new = (
        "# [BUG-4 FIX] import condicional — sem pywin32 (fora do Windows ou Excel nao instalado),\n"
        "# as funcoes que usam Excel COM ficam desabilitadas; o resto do pipeline continua.\n"
        "try:\n"
        "    import win32com.client as win32\n"
        "    _HAS_WIN32 = True\n"
        "except ImportError:\n"
        "    win32 = None\n"
        "    _HAS_WIN32 = False"
    )

    if old in src:
        bak = backup(path, "bug4_supercalculos")
        # substitui todas as 3 ocorrencias dos imports redundantes
        src = src.replace(old, new, 1)
        # remove imports duplicados de win32com.client mais adiante no arquivo
        src = src.replace(
            "import win32com.client as win32 # Certifique-se de que win32com.client está importado como 'win32'",
            "# (import unificado acima)",
            1,
        )
        src = src.replace(
            "\nimport win32com.client\n",
            "\n# (import unificado acima)\n",
            1,
        )
        with open(path, "w", encoding="utf-8") as f:
            f.write(src)
        print(f"  [FIX OK] import win32com envelopado em try/except, com flag _HAS_WIN32")
        print(f"           Backup: {os.path.basename(bak)}")
        return True

    print(f"  [SKIP] marca antiga nao localizada")
    return False


# ============================================================== #
# BUG 5: tracking + outros — StringDtype/Categorical no pickle    #
#        causa LossySetitemError / TypeError em pandas 2.x        #
# ============================================================== #
def fix_bug5_normalizar_dtypes() -> bool:
    """
    Sintoma (no botao 2 Calculos):
      ERROR: Erro ao carregar ou pre-processar dados:
             (<StringDtype(...)>, array(['Baixa', 'Alta'], dtype=object))

    Causa: o dados_final.pkl pode conter colunas com dtype 'string' (StringDtype)
    ou 'category' (ex.: Faixa_Acumulado_Entropia = Categorical['Baixa','Alta']).
    Em pandas 2.x, operacoes como set_index().sort_index(), .loc[] cruzando
    com esses dtypes ou factorize disparam TypeError/LossySetitemError.

    Fix: logo apos cada pd.read_pickle(...) nos scripts de analise, injetar uma
    normalizacao que converte colunas StringDtype e Categorical de volta para
    object puro (que o pandas 2.x manipula sem erro), preservando os valores.
    """
    print("\n[BUG-5] Normalizar dtypes (StringDtype/Categorical) apos read_pickle")
    print("-" * 64)

    # helper que sera injetado uma vez por arquivo
    helper_def = (
        "\ndef _normalizar_dtypes_pos_pickle(_df):\n"
        "    # [BUG-5 FIX] converte colunas StringDtype e Categorical para object puro,\n"
        "    # evitando TypeError/LossySetitemError em pandas 2.x (ex.: Faixa_Acumulado_Entropia).\n"
        "    try:\n"
        "        import pandas as _pd_norm\n"
        "        for _c in _df.columns:\n"
        "            _dt = str(_df[_c].dtype)\n"
        "            if _dt == 'string' or _dt.startswith('string') or _dt == 'category':\n"
        "                _df[_c] = _df[_c].astype(object)\n"
        "    except Exception:\n"
        "        pass\n"
        "    return _df\n"
    )

    arquivos = [
        os.path.join(HERE, "ml", "analise", "Machine_Learning_tracking_tendencias.py"),
        os.path.join(HERE, "ml", "analise", "Machine_Learning_analisa_padroes.py"),
        os.path.join(HERE, "ml", "analise", "Machine_Learning_analisar_regimes.py"),
        os.path.join(HERE, "ml", "analise", "Machine_Learning_analise_causal.py"),
        os.path.join(HERE, "ml", "analise", "Machine_Learning_detectar_periodos.py"),
        os.path.join(HERE, "ml", "analise", "Machine_Learning_analise_entropia.py"),
        os.path.join(HERE, "ml", "analise", "Machine_Learning_analise_estrutural_superGrid.py"),
        os.path.join(HERE, "ml", "analise", "Machine_Learning_analise_estrutural_avancada_metafisica.py"),
        os.path.join(HERE, "ml", "analise", "Machine_Learning_analise_estrutural_avancada_cosmica.py"),
        os.path.join(HERE, "ml", "analise", "Machine_Learning_analise_estrutural_avancada_consolidada.py"),
    ]

    total_fix = 0
    for path in arquivos:
        if not os.path.isfile(path):
            continue
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            src = f.read()

        if "_normalizar_dtypes_pos_pickle" in src:
            continue  # ja aplicado neste arquivo

        if "read_pickle" not in src:
            continue  # nao carrega pickle, nao precisa

        # injeta o helper logo apos os imports (depois da primeira linha em branco
        # apos os imports), ou no topo se nao achar
        # estrategia simples: injeta apos a primeira ocorrencia de "import logging"
        anchor = None
        for cand in ["import logging\n", "import pandas as pd\n", "import numpy as np\n"]:
            if cand in src:
                anchor = cand
                break

        if anchor:
            idx = src.index(anchor) + len(anchor)
            src = src[:idx] + helper_def + src[idx:]
        else:
            src = helper_def + src

        # agora envolve cada `X = pd.read_pickle(...)` com a normalizacao
        # padrao: "df = pd.read_pickle(ALGO)" -> mesma linha + normalizacao
        import re as _re
        def _wrap(m):
            var = m.group(1)
            chamada = m.group(0)
            return f"{chamada}\n{m.group('indent')}{var} = _normalizar_dtypes_pos_pickle({var})"

        pattern = _re.compile(r'^(?P<indent>[ \t]*)(\w+)\s*=\s*pd\.read_pickle\([^\n]*\)', _re.MULTILINE)
        # precisamos capturar a variavel: ajusta
        def _wrap2(m):
            indent = m.group('indent')
            var = m.group('var')
            full = m.group(0)
            return f"{full}\n{indent}{var} = _normalizar_dtypes_pos_pickle({var})"
        pattern2 = _re.compile(r'^(?P<indent>[ \t]*)(?P<var>\w+)\s*=\s*pd\.read_pickle\([^\n]*\)', _re.MULTILINE)

        novos, n = pattern2.subn(_wrap2, src)
        if n > 0:
            src = novos

        bak = backup(path, "bug5_normaliza")
        with open(path, "w", encoding="utf-8") as f:
            f.write(src)
        print(f"  [FIX OK] {os.path.basename(path)} — helper + {n} read_pickle normalizado(s)")
        total_fix += 1

    if total_fix == 0:
        print("  [JA-OK] todos os arquivos ja tem normalizacao (ou nao usam pickle)")
    return total_fix > 0


# ============================================================== #
# MAIN                                                             #
# ============================================================== #
def main() -> int:
    print("=" * 64)
    print("  CORRECAO DOS BUGS DETECTADOS NA AUDITORIA DOS BOTOES")
    print("=" * 64)

    if not os.path.isfile(os.path.join(HERE, "App_mega_sena_AI.py")):
        print("\n[ERRO] App_mega_sena_AI.py nao encontrado nesta pasta.")
        print("       Coloque este script na raiz do projeto e tente de novo.")
        return 1

    total = 0
    total += int(fix_bug1_pre_processa_dados())
    total += int(fix_bug2_cosmica())
    total += int(fix_bug3_supergrid_locale())
    total += int(fix_bug4_supercalculos_win32())
    total += int(fix_bug5_normalizar_dtypes())

    print("\n" + "=" * 64)
    print(f"  {total} bug(s) corrigido(s) nesta execucao")
    print("=" * 64)
    print("\nDeps adicionais que precisam ser instaladas (use o .bat):")
    print("  pip install ruptures      # para detectar_periodos")
    print("  pip install nolds         # para analise_entropia")
    print("  pip install tensorflow    # para analise_posicional_3d")
    return 0


if __name__ == "__main__":
    sys.exit(main())
