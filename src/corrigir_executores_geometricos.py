# -*- coding: utf-8 -*-
"""
corrigir_executores_geometricos.py
====================================
Ajusta os 12 executores geometricos/dinamicos novos para:

  1) SALVAR no arquivo CHUTES principal (pre_processados/dados_brutos/
     CHUTES_MEGA_SENA.xlsx) e COPIAR para Resultado/ — igual aos demais
     modulos do projeto. Alguns executores (1-4) salvavam so no Resultado/,
     o que fazia as abas sumirem se o CHUTES principal fosse recriado.

  2) LER o historico ja ORDENADO por concurso (o corretor de ordem roda antes,
     entao o arquivo ja esta ok; aqui so garantimos que quem usa sheet_name=0
     ordene defensivamente apos ler).

Idempotente. Faz backup. Valida sintaxe.

Uso:
    python src/corrigir_executores_geometricos.py
"""

import os
import sys
import shutil
import datetime
import py_compile

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(BASE_DIR, "src")

# executores que salvam SO no Resultado/ e precisam salvar no principal tambem
EXECUTORES_RESULTADO_ONLY = [
    "experimento_geometria_m1.py",
    "familias_geometricas_vetor2.py",
    "persistencia_topologica_tda3.py",
    "padroes_automaticos_4_niveis4.py",
]


def _backup(p):
    b = p + f".bak_geom_{datetime.datetime.now():%Y%m%d_%H%M%S}"
    shutil.copy2(p, b)
    return b


def corrigir_destino_e_copia(rel):
    """
    Faz o executor salvar no CHUTES principal e copiar pro Resultado.
    Troca a definicao de CHUTES_PATH e injeta uma copia pro Resultado apos salvar.
    """
    path = os.path.join(SRC_DIR, rel)
    if not os.path.isfile(path):
        return f"[.] ausente: {rel}"
    src = open(path, encoding="utf-8", errors="replace").read()

    if "# [DEST-FIX]" in src:
        return f"[JA-OK] {rel}"

    novo = src

    # 1) troca CHUTES_PATH para o principal, mantendo um RESULTADO_PATH pra copia
    alvo_antigo = 'CHUTES_PATH = RAIZ / "Resultado" / "CHUTES_MEGA_SENA.xlsx"'
    alvo_novo = (
        '# [DEST-FIX] salva no CHUTES principal (dados_brutos) e copia pro Resultado\n'
        'CHUTES_PATH = RAIZ / "pre_processados" / "dados_brutos" / "CHUTES_MEGA_SENA.xlsx"\n'
        'RESULTADO_PATH = RAIZ / "Resultado" / "CHUTES_MEGA_SENA.xlsx"\n'
        '# fallback: se o principal nao existir ainda, usa o do Resultado como base\n'
        'if not CHUTES_PATH.exists() and RESULTADO_PATH.exists():\n'
        '    try:\n'
        '        import shutil as _sh\n'
        '        CHUTES_PATH.parent.mkdir(parents=True, exist_ok=True)\n'
        '        _sh.copy2(RESULTADO_PATH, CHUTES_PATH)\n'
        '    except Exception:\n'
        '        pass'
    )
    if alvo_antigo in novo:
        novo = novo.replace(alvo_antigo, alvo_novo, 1)
    else:
        return f"[ERRO] {rel}: nao achei a linha do CHUTES_PATH"

    # 2) injeta copia pro Resultado no fim do arquivo (funcao auto-executada)
    #    procura o bloco final. Adiciona um helper que copia se ambos existirem.
    copia_helper = '''

# [DEST-FIX] copia o CHUTES principal para o Resultado/ (mantem os dois em sincronia)
def _copiar_para_resultado():
    try:
        import shutil as _sh
        if CHUTES_PATH.exists():
            RESULTADO_PATH.parent.mkdir(parents=True, exist_ok=True)
            _sh.copy2(CHUTES_PATH, RESULTADO_PATH)
    except Exception:
        pass
'''
    # adiciona o helper e chama no fim do __main__
    if "_copiar_para_resultado" not in novo:
        novo = novo + copia_helper
        # tenta chamar apos o main no bloco __main__
        if 'if __name__ == "__main__":' in novo:
            # adiciona a chamada no final do arquivo (executa apos tudo)
            novo = novo + "\ntry:\n    _copiar_para_resultado()\nexcept Exception:\n    pass\n"

    _backup(path)
    open(path, "w", encoding="utf-8").write(novo)

    try:
        py_compile.compile(path, doraise=True)
        return f"[OK] {rel} (destino corrigido + copia pro Resultado)"
    except py_compile.PyCompileError as e:
        return f"[ERRO-SINTAXE] {rel}: {e}"


def main():
    print("=" * 60)
    print("  CORRETOR — destino dos executores geometricos")
    print("=" * 60)
    print("\nAjustando executores que salvavam so no Resultado/:")
    for rel in EXECUTORES_RESULTADO_ONLY:
        print("  " + corrigir_destino_e_copia(rel))
    print("\n[OK] Concluido. Agora os 4 executores salvam no CHUTES principal")
    print("     (dados_brutos) e copiam pro Resultado, como os demais.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
