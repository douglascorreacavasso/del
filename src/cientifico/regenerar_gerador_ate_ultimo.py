# -*- coding: utf-8 -*-
"""
REGENERAR O GERADOR ATE O ULTIMO CONCURSO
=========================================
O gerador "Combinado/Debate" (aba MegaFormula_Combinado) congelou em ~2927
porque as 490 features processadas (dados_final.pkl / aba dados_AI_pro) param
ali. Este driver re-roda a MESMA cadeia que o app usa (Calculos -> Processar
Dados) para recalcular as features nos concursos novos (ate 3042) e reconstruir
o dados_final.pkl. Continua mesmo se um script falhar (igual ao app), e no fim
mostra ate onde o pkl chegou.

Uso: python regenerar_gerador_ate_ultimo.py
"""
import sys
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, subprocess, time

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz

CALCULOS = [
    ("Calculos Lunares",        "src/core/CalculosLunaresCompletosSP20h.py"),
    ("Analise de Tendencias",   "src/ml/analise/Machine_Learning_tracking_tendencias.py"),
    ("Super Calculos",          "src/ml/preprocess/Machine_Learning_SuperCalculos.py"),
    ("Super Calculos Extra",    "src/ml/preprocess/Machine_Learning_SuperCalculos_Extra.py"),
]
PROCESSAR = [
    ("Carrega e Valida",        "src/ml/preprocess/Machine_Learning_carrega_dados.py"),
    ("Pre-processa (gera pkl)", "src/ml/preprocess/Machine_Learning_pre_processa_dados.py"),
    ("Analisa Padroes",         "src/ml/analise/Machine_Learning_analisa_padroes.py"),
    ("Detecta Periodos",        "src/ml/analise/Machine_Learning_detectar_periodos.py"),
    ("Entropia",                "src/ml/analise/Machine_Learning_analise_entropia.py"),
    ("Posicional 3D",           "src/ml/analise/Machine_Learning_analise_posicional_3d.py"),
    ("Regimes por Acumulado",   "src/ml/analise/Machine_Learning_analisar_regimes.py"),
    ("Causal (Granger)",        "src/ml/analise/Machine_Learning_analise_causal.py"),
    ("SuperGrid",               "src/ml/analise/Machine_Learning_analise_estrutural_superGrid.py"),
    ("Metafisica",              "src/ml/analise/Machine_Learning_analise_estrutural_avancada_metafisica.py"),
    ("Cosmica",                 "src/ml/analise/Machine_Learning_analise_estrutural_avancada_cosmica.py"),
    ("Consolidada",             "src/ml/analise/Machine_Learning_analise_estrutural_avancada_consolidada.py"),
]

def pkl_max():
    try:
        import pandas as pd
        df = pd.read_pickle(os.path.join(RAIZ, "dados_processados", "dados_final.pkl"))
        for c in df.columns:
            if c.strip().lower() in ("concurso",):
                return int(df[c].max()), len(df)
        return "sem col Concurso", len(df)
    except Exception as e:
        return f"erro:{e}", 0

def rodar(lista, titulo):
    print("\n" + "="*66); print(f"  {titulo}"); print("="*66)
    ok = 0
    for nome, rel in lista:
        cam = os.path.join(RAIZ, rel)
        if not os.path.isfile(cam):
            print(f"  [PULA] {nome}: script nao existe ({rel})"); continue
        print(f"\n  >>> {nome} ...", flush=True)
        t0 = time.time()
        try:
            r = subprocess.run([sys.executable, cam], cwd=RAIZ, timeout=5400,
                               capture_output=True, text=True, encoding="utf-8",
                               errors="replace")
            dt = int(time.time()-t0)
            tail = "\n".join((r.stdout or "").strip().splitlines()[-6:])
            print(tail)
            if r.returncode == 0:
                print(f"  [OK] {nome} ({dt}s)"); ok += 1
            else:
                err = "\n".join((r.stderr or "").strip().splitlines()[-6:])
                print(f"  [FALHOU rc={r.returncode}] {nome} ({dt}s)\n  {err}")
        except Exception as e:
            print(f"  [ERRO] {nome}: {e}")
    print(f"\n  {titulo}: {ok}/{len(lista)} scripts OK")
    return ok

if __name__ == "__main__":
    print("REGENERACAO DO GERADOR ATE O ULTIMO CONCURSO")
    print("Antes:", pkl_max())
    rodar(CALCULOS, "FASE 1 - CALCULOS (features base: lua, tendencias)")
    rodar(PROCESSAR, "FASE 2 - PROCESSAR DADOS (490 features -> dados_final.pkl)")
    print("\n" + "="*66)
    print("  RESULTADO FINAL"); print("="*66)
    print("Depois:", pkl_max())
    print("\nSe o 'Depois' chegou perto de 3042, o gerador ja pode rodar ate la.")
    print("Proximo: rodar o gerador de chutes (debate/combinado) e medir cobertura.")
