# -*- coding: utf-8 -*-
"""
placar_execucoes.py - PLACAR CONSOLIDADO entre series: uma linha por
execucao do LAB TOTAL (data, etapas, falhas, relatorios), acumulado no
tempo - para ver se alguma tecnica evolui ou so flutua no ruido.

Le:   Resultado/EXECUCOES/EXECUCAO_*/00_RESUMO.txt
Grava: Resultado/PLACAR_EXECUCOES.xlsx (SUBSTITUI - nunca duplica)
"""
import os
import glob
import pandas as pd

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXEC = os.path.join(RAIZ, "Resultado", "EXECUCOES")
SAIDA = os.path.join(RAIZ, "Resultado", "PLACAR_EXECUCOES.xlsx")


def main():
    linhas = []
    for pasta in sorted(glob.glob(os.path.join(EXEC, "EXECUCAO_*"))):
        stamp = os.path.basename(pasta).replace("EXECUCAO_", "")
        resumo = os.path.join(pasta, "00_RESUMO.txt")
        txt = open(resumo, encoding="utf-8", errors="replace").read() if os.path.isfile(resumo) else ""
        falhas = txt.count("FALHOU") + txt.count("ERRO em")
        passos = txt.count("PASSO ")
        rels = len(glob.glob(os.path.join(pasta, "ARCH_MODULO*.xlsx")))
        linhas.append({"execucao": stamp,
                       "etapas": passos,
                       "falhas": falhas,
                       "relatorios_arch": rels,
                       "ok": "SIM" if (passos > 0 and falhas == 0) else "PARCIAL"})
    if not linhas:
        print("[AVISO] nenhuma execucao em Resultado/EXECUCOES ainda - placar vazio.")
        return 0
    df = pd.DataFrame(linhas)
    os.makedirs(os.path.dirname(SAIDA), exist_ok=True)
    with pd.ExcelWriter(SAIDA, engine="openpyxl") as w:
        df.to_excel(w, sheet_name="Placar", index=False)
        resumo = pd.DataFrame([{
            "execucoes": len(df),
            "taxa_de_sucesso": f"{100 * (df['ok'] == 'SIM').mean():.0f}%",
            "falhas_acumuladas": int(df["falhas"].sum()),
        }]).to_excel(w, sheet_name="Resumo", index=False)
    print(f"[OK] placar de {len(df)} execucoes -> {os.path.relpath(SAIDA, RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
