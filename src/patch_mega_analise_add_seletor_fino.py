# -*- coding: utf-8 -*-
"""
patch_mega_analise_add_seletor_fino.py
=======================================
Adiciona o SELETOR FINO como etapa 5/5d do botao MEGA ANALISE
(roda depois do reordenador FLUXO DUPLO, consumindo as 12 dezenas dele).

Idempotente. Backup automatico.

Uso:
    python src/patch_mega_analise_add_seletor_fino.py
"""

import os
import sys
import shutil
import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
APP_FILE = os.path.join(HERE, "App_mega_sena_AI.py")

ANCHOR = (
    '            ("MEGA ANALISE 5/5c - REORDENADOR FLUXO DUPLO (3 sinais, zero consenso)",\n'
    '             "src/mega_reordenador_fluxo_duplo.py"),\n'
    '        ]\n'
)
NEW = (
    '            ("MEGA ANALISE 5/5c - REORDENADOR FLUXO DUPLO (3 sinais, zero consenso)",\n'
    '             "src/mega_reordenador_fluxo_duplo.py"),\n'
    '            ("MEGA ANALISE 5/5d - SELETOR FINO (corte por perfil de regime + modo-valor)",\n'
    '             "src/mega_seletor_fino.py"),\n'
    '        ]\n'
)


def main():
    if not os.path.isfile(APP_FILE):
        print(f"[ERRO] App nao encontrado em {APP_FILE}")
        return 1
    src = open(APP_FILE, "r", encoding="utf-8", errors="replace").read()

    print("=" * 56)
    print("  PATCH — SELETOR FINO (5/5d) no botao MEGA ANALISE")
    print("=" * 56)

    if "mega_seletor_fino.py" in src:
        print("[JA-OK] SELETOR FINO ja esta no botao.")
        return 0
    if ANCHOR not in src:
        print("[ERRO] Ancora nao encontrada. Rode antes:")
        print("       python src/patch_mega_analise_add_fluxo_duplo.py")
        return 1

    novo = src.replace(ANCHOR, NEW, 1)
    bak = APP_FILE + f".bak_sf_{datetime.datetime.now():%Y%m%d_%H%M%S}"
    shutil.copy2(APP_FILE, bak)
    open(APP_FILE, "w", encoding="utf-8").write(novo)

    import py_compile
    try:
        py_compile.compile(APP_FILE, doraise=True)
        print(f"[OK] SELETOR FINO plugado (5/5d). Backup: {os.path.basename(bak)}")
        print("[OK] sintaxe OK")
    except py_compile.PyCompileError as e:
        print(f"[ATENCAO] sintaxe: {e}")
    print("\nAbas novas no CHUTES: SELETOR_FINO_Backtest, SELETOR_FINO_Chute_Final")
    print("Relatorio: Resultado/relatorio_seletor_fino.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
