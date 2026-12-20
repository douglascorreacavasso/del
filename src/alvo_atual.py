# -*- coding: utf-8 -*-
"""
alvo_atual.py - FONTE UNICA do concurso alvo do projeto.

Todo gerador que precisa saber "qual e o proximo concurso" deve usar
este modulo em vez de ler o historico sozinho (evita o bug classico de
prever concurso errado quando o arquivo esta desordenado ou defasado).

Uso:
    from alvo_atual import ultimo_concurso, proximo_concurso
    alvo = proximo_concurso()
"""
import os
import pandas as pd

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HIST_OPCOES = [
    os.path.join(RAIZ, "pre_processados", "dados_brutos", "historico_mega_sena.xlsx"),
    os.path.join(RAIZ, "dados_sena", "historico_mega_sena.xlsx"),
]
_cache = {}


def ultimo_concurso():
    """Maior concurso do historico (le o arquivo so quando ele mudou)."""
    for h in HIST_OPCOES:
        if os.path.isfile(h):
            mtime = os.path.getmtime(h)
            if _cache.get("chave") == (h, mtime):
                return _cache["valor"]
            df = pd.read_excel(h, usecols=["Concurso"])
            s = pd.to_numeric(df["Concurso"], errors="coerce").dropna()
            if s.empty:
                continue
            valor = int(s.max())
            _cache.update(chave=(h, mtime), valor=valor)
            return valor
    raise FileNotFoundError("historico_mega_sena.xlsx nao encontrado em " + str(HIST_OPCOES))


def proximo_concurso():
    """O concurso alvo dos geradores: ultimo + 1."""
    return ultimo_concurso() + 1


if __name__ == "__main__":
    print(f"Ultimo concurso do historico: {ultimo_concurso()}")
    print(f"Proximo concurso (alvo):      {proximo_concurso()}")
