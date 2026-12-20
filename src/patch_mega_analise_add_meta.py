# -*- coding: utf-8 -*-
"""
patch_mega_analise_add_meta.py
===============================
Adiciona a 4a etapa (META — 3 IAs) ao botao MEGA ANALISE.

Pipeline final do botao:
  1/4 ETL externo
  2/4 dinamica de massas (arrecadacao/geo)
  3/4 matematica do caos
  4/4 META 3 IAs (matriz historica + Cega + Contextual + Refinadora)

Idempotente. Faz backup.

Uso:
    python src/patch_mega_analise_add_meta.py
"""

import os
import sys
import shutil
import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
APP_FILE = os.path.join(HERE, "App_mega_sena_AI.py")

ANCHOR = (
    '            ("MEGA ANALISE 3/3 - matematica do caos (periodo + borboleta + hipoteses)",\n'
    '             "src/mega_analise_caos.py"),\n'
    '        ]\n'
)
NEW = (
    '            ("MEGA ANALISE 3/4 - matematica do caos (periodo + borboleta + hipoteses)",\n'
    '             "src/mega_analise_caos.py"),\n'
    '            ("MEGA ANALISE 4/4a - matriz historica walk-forward (9 chutes + contexto)",\n'
    '             "src/mega_meta_matriz_historica.py"),\n'
    '            ("MEGA ANALISE 4/4b - 3 IAs meta (Cega + Contextual + Refinadora)",\n'
    '             "src/mega_meta_3ias.py"),\n'
    '        ]\n'
)


def main():
    if not os.path.isfile(APP_FILE):
        print(f"[ERRO] App nao encontrado em {APP_FILE}")
        return 1
    src = open(APP_FILE, "r", encoding="utf-8", errors="replace").read()

    print("=" * 56)
    print("  PATCH — 4a etapa META (3 IAs) no botao MEGA ANALISE")
    print("=" * 56)

    if "mega_meta_3ias.py" in src:
        print("[JA-OK] etapa META ja esta no botao. Nada a fazer.")
        return 0

    if ANCHOR not in src:
        print("[ERRO] Ancora nao encontrada. Rode antes:")
        print("       python src/patch_mega_analise_botao.py")
        print("       python src/patch_mega_analise_add_caos.py")
        return 1

    novo = src.replace(ANCHOR, NEW, 1)
    if novo == src:
        print("[ERRO] replace nao alterou nada.")
        return 1

    bak = APP_FILE + f".bak_meta_{datetime.datetime.now():%Y%m%d_%H%M%S}"
    shutil.copy2(APP_FILE, bak)
    open(APP_FILE, "w", encoding="utf-8").write(novo)

    import py_compile
    try:
        py_compile.compile(APP_FILE, doraise=True)
        sint = "sintaxe OK"
    except py_compile.PyCompileError as e:
        sint = f"ATENCAO sintaxe: {e}"

    print(f"[OK] META adicionada como 4a etapa. Backup: {os.path.basename(bak)}")
    print(f"[OK] {sint}")
    print("\nAgora o botao MEGA ANALISE roda:")
    print("   1/4 ETL externo")
    print("   2/4 dinamica de massas")
    print("   3/4 matematica do caos")
    print("   4/4 META 3 IAs (matriz historica + Cega + Contextual + Refinadora)")
    print("\nAbas geradas no CHUTES:")
    print("   META_Chutes_Finais    -> L1 e L2 pro proximo concurso")
    print("   META_Pesos_Regime     -> peso de cada gerador por regime")
    print("   META_Backtest         -> walk-forward linha a linha")
    print("   META_Backtest_Regimes -> ranking de regimes por sinal")
    return 0


if __name__ == "__main__":
    sys.exit(main())
