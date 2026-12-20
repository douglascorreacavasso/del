# -*- coding: utf-8 -*-
"""
normalizar_todos.py — roda a normalização em TODOS os Excel de saída.
Uso: python normalizar_todos.py
Garante: último concurso primeiro + aba consolidada TODOS_CHUTES_PROX.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "laboratorio"))
from normalizar_abas import normalizar_excel, reconstruir_todos_chutes, verificar_excel

SAIDAS = [
    "Resultado/EXCEL/CHUTES_POR_TECNICA.xlsx",
    "Resultado/EXCEL/CHUTES_MEGA_SENA.xlsx",
    "Resultado/EXCEL/RESULTADOS.xlsx",
    "dados_processados/laboratorio_palpites_esoterico.xlsx",
]

if __name__ == "__main__":
    base = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO]
    for rel in SAIDAS:
        p = os.path.join(base, rel)
        if not os.path.exists(p):
            continue
        normalizar_excel(p)
        if "CHUTES_POR_TECNICA" in p:
            reconstruir_todos_chutes(p)
        erradas = verificar_excel(p)
        print(f"{'✓' if not erradas else '✗'} {rel}: {len(erradas)} abas erradas")
    print("Pronto. Último concurso primeiro em todas as abas de saída.")
