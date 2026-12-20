# -*- coding: utf-8 -*-
"""
patch_mega_analise_add_caos.py
===============================
Adiciona a 3a etapa (matematica do caos) ao botao MEGA ANALISE ja existente.
Insere 'src/mega_analise_caos.py' na lista de scripts do
_perform_mega_analise_wrapper, depois da etapa de dinamica de massas.

Pre-requisito: o botao MEGA ANALISE ja deve existir (rode antes o
patch_mega_analise_botao.py). Idempotente: nao duplica. Faz backup.

Uso:
    python src/patch_mega_analise_add_caos.py
"""

import os
import sys
import shutil
import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
APP_FILE = os.path.join(HERE, "App_mega_sena_AI.py")

ANCHOR = (
    '            ("MEGA ANALISE 2/2 - cruzamentos + palpite + backtest honesto",\n'
    '             "src/mega_analise_dinamica_massas.py"),\n'
    '        ]\n'
)
NEW = (
    '            ("MEGA ANALISE 2/3 - cruzamentos + palpite + backtest honesto",\n'
    '             "src/mega_analise_dinamica_massas.py"),\n'
    '            ("MEGA ANALISE 3/3 - matematica do caos (periodo + borboleta + hipoteses)",\n'
    '             "src/mega_analise_caos.py"),\n'
    '        ]\n'
)
# variante (caso o rotulo ja tenha sido renomeado em re-execucoes)
ANCHOR_ALT = (
    '            ("MEGA ANALISE 2/3 - cruzamentos + palpite + backtest honesto",\n'
    '             "src/mega_analise_dinamica_massas.py"),\n'
    '        ]\n'
)


def main():
    if not os.path.isfile(APP_FILE):
        print(f"[ERRO] App nao encontrado em {APP_FILE}")
        return 1
    src = open(APP_FILE, "r", encoding="utf-8", errors="replace").read()

    print("=" * 56)
    print("  PATCH — 3a etapa (caos) no botao MEGA ANALISE")
    print("=" * 56)

    if "mega_analise_caos.py" in src:
        print("[JA-OK] etapa de caos ja esta no botao. Nada a fazer.")
        return 0

    if ANCHOR in src:
        novo = src.replace(ANCHOR, NEW, 1)
    elif ANCHOR_ALT in src:
        novo = src.replace(ANCHOR_ALT, NEW, 1)
    else:
        print("[ERRO] Nao achei a lista de scripts do MEGA ANALISE.")
        print("       Rode antes: python src/patch_mega_analise_botao.py")
        return 1

    if novo == src:
        print("[ERRO] replace nao alterou nada.")
        return 1

    bak = APP_FILE + f".bak_caos_{datetime.datetime.now():%Y%m%d_%H%M%S}"
    shutil.copy2(APP_FILE, bak)
    open(APP_FILE, "w", encoding="utf-8").write(novo)

    import py_compile
    try:
        py_compile.compile(APP_FILE, doraise=True)
        sint = "sintaxe OK"
    except py_compile.PyCompileError as e:
        sint = f"ATENCAO sintaxe: {e}"

    print(f"[OK] caos adicionado como 3a etapa. Backup: {os.path.basename(bak)}")
    print(f"[OK] {sint}")
    print("\nAgora o botao MEGA ANALISE roda:")
    print("   1/3 ETL externo")
    print("   2/3 dinamica de massas (arrecadacao/geo)")
    print("   3/3 matematica do caos (periodo modular + borboleta/Lyapunov + hipoteses)")
    print("\nVisuais (abrir no navegador):")
    print("   Resultado/caos/mega_analise_visual_modular.html")
    print("   Resultado/caos/mega_analise_visual_borboleta.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
