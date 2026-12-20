# -*- coding: utf-8 -*-
"""
caminhos.py — acha os Excel de trabalho estejam onde estiverem
===============================================================
Depois que os Excel passaram a ser arquivados em Resultado/EXCEL/, os módulos
que os liam em Resultado/ quebrariam. Este resolvedor procura nos dois lugares
(EXCEL/ primeiro, depois a raiz do Resultado), então nada quebra.

Uso:
    from caminhos import excel_trabalho
    p = excel_trabalho(res_dir, "CHUTES_POR_TECNICA.xlsx")
"""
import os


def excel_trabalho(res_dir, nome):
    """devolve o caminho do Excel de trabalho, procurando em EXCEL/ e na raiz."""
    cands = [
        os.path.join(res_dir, "EXCEL", nome),   # novo lugar (arquivado)
        os.path.join(res_dir, nome),            # lugar antigo
    ]
    for c in cands:
        if os.path.exists(c):
            return c
    # não achou: devolve o caminho novo (para quem vai CRIAR o arquivo)
    return os.path.join(res_dir, "EXCEL", nome)


def excel_saida(res_dir, nome):
    """onde GRAVAR um Excel de trabalho (sempre em EXCEL/)."""
    d = os.path.join(res_dir, "EXCEL")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, nome)
