# -*- coding: utf-8 -*-
"""
patch_mega_analise_add_fluxo_duplo.py
======================================
Adiciona a 5a etapa ao botao MEGA ANALISE: o REORDENADOR FLUXO DUPLO
(+ a caca de padroes que o alimenta e a matriz v2 que ele consome).

Pipeline final do botao:
  1/5 ETL externo
  2/5 dinamica de massas
  3/5 matematica do caos
  4/5 META 3 IAs
  5/5 FLUXO DUPLO (matriz v2 -> caca de padroes -> reordenador)

Idempotente. Backup automatico.

Uso:
    python src/patch_mega_analise_add_fluxo_duplo.py
"""

import os
import sys
import shutil
import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
APP_FILE = os.path.join(HERE, "App_mega_sena_AI.py")

ANCHOR = (
    '            ("MEGA ANALISE 4/4b - 3 IAs meta (Cega + Contextual + Refinadora)",\n'
    '             "src/mega_meta_3ias.py"),\n'
    '        ]\n'
)
NEW = (
    '            ("MEGA ANALISE 4/5 - 3 IAs meta (Cega + Contextual + Refinadora)",\n'
    '             "src/mega_meta_3ias.py"),\n'
    '            ("MEGA ANALISE 5/5a - matriz historica v2 (chutes REAIS)",\n'
    '             "src/mega_meta_matriz_historica_v2.py"),\n'
    '            ("MEGA ANALISE 5/5b - caca de padroes (8 hipoteses)",\n'
    '             "src/mega_caca_padroes_hipoteses.py"),\n'
    '            ("MEGA ANALISE 5/5c - REORDENADOR FLUXO DUPLO (3 sinais, zero consenso)",\n'
    '             "src/mega_reordenador_fluxo_duplo.py"),\n'
    '        ]\n'
)


def main():
    if not os.path.isfile(APP_FILE):
        print(f"[ERRO] App nao encontrado em {APP_FILE}")
        return 1
    src = open(APP_FILE, "r", encoding="utf-8", errors="replace").read()

    print("=" * 56)
    print("  PATCH — 5a etapa FLUXO DUPLO no botao MEGA ANALISE")
    print("=" * 56)

    if "mega_reordenador_fluxo_duplo.py" in src:
        print("[JA-OK] FLUXO DUPLO ja esta no botao.")
        return 0
    if ANCHOR not in src:
        print("[ERRO] Ancora nao encontrada. Rode antes os patches anteriores")
        print("       (botao, caos, meta) na ordem.")
        return 1

    novo = src.replace(ANCHOR, NEW, 1)
    bak = APP_FILE + f".bak_fd_{datetime.datetime.now():%Y%m%d_%H%M%S}"
    shutil.copy2(APP_FILE, bak)
    open(APP_FILE, "w", encoding="utf-8").write(novo)

    import py_compile
    try:
        py_compile.compile(APP_FILE, doraise=True)
        print(f"[OK] FLUXO DUPLO plugado (5/5a-b-c). Backup: {os.path.basename(bak)}")
        print("[OK] sintaxe OK")
    except py_compile.PyCompileError as e:
        print(f"[ATENCAO] sintaxe: {e}")
    print("\nAbas novas no CHUTES: FLUXO_DUPLO_Backtest, FLUXO_DUPLO_Chute_Final,")
    print("FLUXO_DUPLO_Formula (+ relatorio_caca_padroes.md e relatorio_reordenador_fluxo_duplo.md)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
