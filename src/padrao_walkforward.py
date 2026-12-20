# -*- coding: utf-8 -*-
"""
padrao_walkforward.py - PADRAO GLOBAL de recorte temporal dos calculos.

Regra aprovada pelo Doug (2026-12-20):
  * PADRAO GERAL: ignora so os 50 primeiros concursos (aquecimento minimo)
    e calcula TODO o resto, ate o ultimo.
  * EXCECOES DOCUMENTADAS: tecnicas que exigem janela fixa maior para
    processar (ex.: walk-forward a partir de 1000/1500/2000) mantêm seu
    valor proprio - sao necessidades da tecnica, nao erro de recorte.
"""
import os
import pandas as pd

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HIST = os.path.join(RAIZ, "pre_processados", "dados_brutos", "historico_mega_sena.xlsx")

# padrao global: pular so o aquecimento minimo
PADRAO_WARMUP = 50

# excecoes legitimas: tecnica -> concurso inicial (janela fixa dela)
EXCECOES = {
    "mega_formula_backtest_incremental": 1000,
    "mega_benchmark_estrategias": 1000,
    "arch_modulo36_walkforward": 1000,
}


def inicio_padrao(minimo_especifico=None):
    """Concurso inicial de calculo de uma tecnica.
    Sem necessidade especifica -> concurso 51 (skip 50 primeiros).
    Com janela fixa propria -> o maior entre o padrao e a janela dela."""
    return max(PADRAO_WARMUP, minimo_especifico or 0) + 1


def inicio_recomendado(nome_tecnica):
    """Nome da tecnica -> concurso inicial (aplica excecoes documentadas)."""
    return inicio_padrao(EXCECOES.get(nome_tecnica))


if __name__ == "__main__":
    print(f"Padrao global: pular os {PADRAO_WARMUP} primeiros concursos "
          f"(comecar no concurso {inicio_padrao()}).")
    for tec, ini in sorted(EXCECOES.items()):
        print(f"Excecao legitima: {tec} comeca em {inicio_padrao(ini)} "
              f"(janela fixa da tecnica: {ini}).")
    if os.path.isfile(HIST):
        df = pd.read_excel(HIST, usecols=["Concurso"])
        ult = int(pd.to_numeric(df["Concurso"], errors="coerce").max())
        total = ult - PADRAO_WARMUP
        print(f"Com historico ate {ult}: {total} concursos calculados no padrao "
              f"({ult - 1000} no recorte 1000).")
