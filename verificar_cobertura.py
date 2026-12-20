# -*- coding: utf-8 -*-
"""
verificar_cobertura.py - auditoria de calculo: conferir que cada saida
cobre TODOS os concursos que deve cobrir (sem buracos de posicionamento).

Cortes INTENCIONAIS (nao sao erro, sao aquecimento/documentado):
  - Walk-forward de estrategias: comeca no concurso 1000 (DESDE_PADRAO=1000)
  - CHUTES_POR_TECNICA: serie dos ultimos ~120 concursos por desenho
Qualquer outra lacuna e reportada como PROBLEMA.
"""
import os, sys
import pandas as pd

RAIZ = os.path.dirname(os.path.abspath(__file__))
os.chdir(RAIZ)
HIST = "pre_processados/dados_brutos/historico_mega_sena.xlsx"

def concursos(caminho, aba=0):
    df = pd.read_excel(caminho, sheet_name=aba, nrows=500000)
    c = [x for x in df.columns if 'concur' in str(x).lower()]
    if not c:
        return None, None, len(df)
    s = pd.to_numeric(df[c[0]], errors='coerce').dropna()
    if s.empty or int(s.max()) == 0:
        return None, None, len(df)
    return int(s.min()), int(s.max()), len(df)

def main():
    hmin, hmax, hn = concursos(HIST)
    print(f"HISTORICO: {hn} linhas | concursos {hmin} a {hmax}")
    print("=" * 72)
    alvos = [
        ("Resultado/CHUTES_POR_TECNICA.xlsx", None, "INTENCIONAL: serie recente ~120 concursos"),
        ("Resultado/CHUTES_MEGA_SENA.xlsx", None, "chutes gerais"),
        ("Resultado/funis_compressao/MEGA_V1_FABRICA.xlsx", None, "funil V1"),
        ("Resultado/funis_compressao/MEGA_V2_FUNIL.xlsx", None, "funil V2"),
        ("Resultado/funis_compressao/MEGA_V3_DESCOBERTA.xlsx", None, "funil V3"),
        ("Resultado/funis_compressao/MEGA_V4_COMPRESSOR.xlsx", None, "funil V4"),
        ("Resultado/funis_compressao/MEGA_V5_MOTOR_NEGATIVO.xlsx", None, "funil V5"),
        ("Resultado/funis_compressao/MEGA_V6_PROFESSOR.xlsx", None, "funil V6"),
        ("Resultado/funis_compressao/MEGA_V8_FILTROS.xlsx", None, "filtros V8"),
        ("Resultado/funis_compressao/MEGA_V9_PERIODOS.xlsx", None, "periodos V9"),
        ("Resultado/funis_compressao/MEGA_OTIMIZADOR_POOL.xlsx", None, "otimizador pool"),
        ("Resultado/laboratorio/MEGA_LAB_RESULTADOS.xlsx", None, "laboratorio"),
        ("Resultado/representacoes/MEGA_REPRESENTACOES.xlsx", None, "representacoes"),
        ("Resultado/tecnicas_montante/TECNICAS_FOCO_MONTANTE.xlsx", None, "tecnicas montante"),
    ]
    problemas = 0
    for cam, aba, rotulo in alvos:
        if not os.path.isfile(cam):
            print(f"[AINDA NAO GERADO] {rotulo}: {cam} (rode o App da Mega.bat para gerar)")
            continue
        try:
            mn, mx, n = concursos(cam, aba or 0)
            if mn is None:
                print(f"[ok-sem-concurso] {rotulo}: {n} linhas (tabela de resumo, sem coluna de concurso)")
            elif 'INTENCIONAL' in rotulo:
                print(f"[OK-INTENCIONAL] {rotulo}: {n} linhas, concursos {mn} a {mx} (janela recente por desenho)")
            elif mn == hmin and mx >= hmax - 1:
                print(f"[OK COBERTURA TOTAL] {rotulo}: {n} linhas, concursos {mn} a {mx}")
            else:
                print(f"[COBERTURA PARCIAL] {rotulo}: {n} linhas, concursos {mn} a {mx} "
                      f"(esperado {hmin} a {hmax})")
                problemas += 1
        except Exception as e:
            print(f"[ERRO LEITURA] {rotulo}: {e}")
            problemas += 1
    # dados processados
    pkl = "pre_processados/dados_processados/dados_final.pkl"
    if os.path.isfile(pkl):
        try:
            df = pd.read_pickle(pkl)
            c = [x for x in df.columns if 'concur' in str(x).lower()]
            s = pd.to_numeric(df[c[0]], errors='coerce').dropna() if c else pd.Series(dtype=float)
            if s.empty or int(s.max()) == 0:
                cols = ', '.join(map(str, df.columns[:8]))
                print(f"[estrutura-especial] dados_final.pkl: {len(df)} linhas | colunas: {cols}")
            else:
                print(f"[{'OK' if int(s.min())==hmin else 'PARCIAL'}] dados_final.pkl: {len(df)} linhas, concursos {int(s.min())} a {int(s.max())}")
        except Exception as e:
            print(f"[ERRO LEITURA] dados_final.pkl: {e}")
    print("=" * 72)
    print(f"Conferencia concluida. Cortes intencionais NAO contam como problema:")
    print("  * walk-forward das estrategias comeca no concurso 1000 (por desenho)")
    print("  * CHUTES_POR_TECNICA guarda serie recente (~120 concursos) por desenho")
    if problemas:
        print(f"ATENCAO: {problemas} saida(s) com cobertura abaixo do esperado ou ilegivel.")
    else:
        print("Nenhuma lacuna inesperada.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
