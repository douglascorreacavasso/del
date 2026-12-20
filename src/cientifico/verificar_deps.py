# -*- coding: utf-8 -*-
"""
verificar_deps.py — instalador inteligente de dependencias do Mega-Sena ML.

Por que existe:
  O requirements.txt fixa versoes testadas no Python 3.12 (ex: numpy==1.26.4,
  pandas==2.3.3, tensorflow==2.21.0). Em Python 3.13/3.14 essas versoes antigas
  NAO tem wheel e o "pip install -r requirements.txt" tenta REBAIXAR o numpy/pandas
  ja instalados e funcionando — o que quebra o ambiente.

O que este script faz (seguro):
  1. Testa o que JA esta importavel.
  2. Instala SO o que falta, SEM fixar versao (deixa o pip achar a versao
     compativel com o Python atual — funciona em 3.12, 3.13 e 3.14).
  3. Reporta claramente. Sai com codigo 1 se algum ESSENCIAL nao instalou
     (para o .bat saber que nao deve gravar o marcador .deps_ok).

Uso:
  python verificar_deps.py
"""
import importlib
import subprocess
import sys

# (nome_para_import, nome_no_pip)  — SEM versao: o pip escolhe a compativel com o Python atual.
# Essenciais primeiro; opcionais (que podem nao ter wheel no Python mais novo) por ultimo.
ESSENCIAIS = [
    ("pandas",      "pandas"),
    ("numpy",       "numpy"),
    ("openpyxl",    "openpyxl"),
    ("scipy",       "scipy"),
    ("sklearn",     "scikit-learn"),
    ("matplotlib",  "matplotlib"),
    ("seaborn",     "seaborn"),
    ("statsmodels", "statsmodels"),
    ("joblib",      "joblib"),
    ("requests",    "requests"),
    ("bs4",         "beautifulsoup4"),
    ("lxml",        "lxml"),
    ("networkx",    "networkx"),
    ("skyfield",    "skyfield"),
    ("holidays",    "holidays"),
    ("unidecode",   "Unidecode"),
    ("pytz",        "pytz"),
    ("ta",          "ta"),           # <- a que estava faltando (indicadores tecnicos)
    ("xgboost",     "xgboost"),
    ("lightgbm",    "lightgbm"),
    ("ephem",       "ephem"),
]

# Opcionais: uteis, mas alguns nao tem wheel em Python muito novo (3.14).
# Se falharem, o modulo que os usa fica indisponivel, mas o resto funciona.
OPCIONAIS = [
    ("numba",    "numba"),
    ("hdbscan",  "hdbscan"),
    ("nolds",    "nolds"),
    ("ruptures", "ruptures"),
]

# Conjunto minimo que o App REALMENTE precisa pra abrir e processar.
CRITICOS = ["pandas", "numpy", "sklearn", "ta", "requests", "bs4", "openpyxl"]


def tem(mod):
    """True se o modulo importa sem erro."""
    try:
        importlib.import_module(mod)
        return True
    except Exception:
        return False


def instalar(pip_name):
    """Instala 1 pacote sem fixar versao. Retorna True se deu certo."""
    print(f"      instalando {pip_name} ...", flush=True)
    r = subprocess.run(
        [sys.executable, "-m", "pip", "install", "--upgrade-strategy", "only-if-needed", pip_name]
    )
    return r.returncode == 0


def main():
    print(f"Python detectado: {sys.version.split()[0]}")
    print("Verificando o que ja esta instalado (nada sera rebaixado)...\n")

    faltando_ess = [(imp, pip) for imp, pip in ESSENCIAIS if not tem(imp)]
    faltando_opc = [(imp, pip) for imp, pip in OPCIONAIS if not tem(imp)]

    if not faltando_ess and not faltando_opc:
        print("[ok] Todas as dependencias ja estao instaladas. Nada a fazer.")
        return 0

    if faltando_ess:
        print("Faltando (essenciais): " + ", ".join(pip for _, pip in faltando_ess))
    if faltando_opc:
        print("Faltando (opcionais):  " + ", ".join(pip for _, pip in faltando_opc))
    print()

    # Instala essenciais
    for _imp, pip in faltando_ess:
        if not instalar(pip):
            print(f"      [aviso] {pip} nao instalou (tentarei checar de novo no fim)")

    # Instala opcionais (falha nao e critica)
    for _imp, pip in faltando_opc:
        if not instalar(pip):
            print(f"      [aviso] {pip} nao instalou — recurso que o usa fica indisponivel "
                  f"(comum em Python muito novo). O resto funciona.")

    # Re-verifica os criticos
    print()
    ainda_falta = [m for m in CRITICOS if not tem(m)]
    if ainda_falta:
        print("[ERRO] Ainda faltam pacotes CRITICOS: " + ", ".join(ainda_falta))
        print("       O App pode nao abrir ou nao processar sem eles.")
        return 1

    print("[ok] Pacotes essenciais verificados e prontos.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
