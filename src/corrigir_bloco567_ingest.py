# -*- coding: utf-8 -*-
"""
corrigir_bloco567_ingest.py
============================
Conserta o erro do botao Mega Formula no script BLOCO567:

  [BLOCO6-E — Etapa C+D] ERRO localizando arquivos:
  Arquivo de grupos/pesos nao encontrado em ...\\Dados_mega_formulas\\ingest_block_01
  FileNotFoundError: Arquivo de grupos/pesos nao encontrado

CAUSA (nao e da reorganizacao — e um bug de origem do script):
  - find_file_candidates() procura por 'prediction_formula_grouped.csv' (ou
    qualquer '*group*.csv') na pasta ingest_block_01. Esse arquivo NUNCA e
    gerado pelo fluxo atual (o codigo que o geraria esta comentado). A pasta
    tem df_full.csv, df_core.csv, df_states.csv, etc — mas nenhum '*group*'.
  - run_etapa_C_D() tambem precisa de 'deterministic_future_{concurso}.xlsx',
    gerado pela Etapa A (generate_deterministic_fields). Se nao existe, falha.

FIX:
  1) find_file_candidates(): se nao achar '*group*.csv', cai para df_full.csv
     (que contem exatamente as colunas de peso w_base_0..5 e r_h_0..5 que a
     Etapa C+D usa no merge). Tambem aceita df_core.csv como ultimo recurso.
  2) run_etapa_C_D(): se o deterministic_future_{alvo}.xlsx nao existe, chama
     generate_deterministic_fields(concurso_alvo) automaticamente antes de
     prosseguir, em vez de abortar.

Uso:
    python corrigir_bloco567_ingest.py
"""

import os
import sys
import shutil
import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
BLOCO567 = os.path.join(
    HERE, "formula_mops",
    "Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC567.py"
)


def backup(path):
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    bak = f"{path}.bak_{ts}"
    shutil.copy2(path, bak)
    return bak


def main():
    print("=" * 64)
    print("  CORRECAO: BLOCO567 — ingest_block_01 / deterministic_future")
    print("=" * 64)

    if not os.path.isfile(BLOCO567):
        print(f"[ERRO] BLOCO567 nao encontrado: {BLOCO567}")
        return 1

    with open(BLOCO567, "r", encoding="utf-8", errors="replace") as f:
        src = f.read()

    if "# [BLOCO567-FIX]" in src:
        print("[JA-OK] BLOCO567 ja corrigido.")
        return 0

    bak = backup(BLOCO567)

    # ----------------------------------------------------------------
    # FIX 1: find_file_candidates — fallback para df_full.csv
    # ----------------------------------------------------------------
    old_find = '''def find_file_candidates():
    """Retorna os paths dos arquivos detectados (pesos / history / alvo)."""
    # tenta localizar grouped/pesos
    candidate_paths = []
    if CANDIDATES_FILE.exists():
        candidate_paths.append(CANDIDATES_FILE)
    else:
        # tenta encontrar algo parecido no ingest dir
        for f in INGEST_DIR.glob("*group*.csv"):
            candidate_paths.append(f)
    if not candidate_paths:
        raise FileNotFoundError(f"Arquivo de grupos/pesos não encontrado em {INGEST_DIR}")'''

    new_find = '''def find_file_candidates():
    """Retorna os paths dos arquivos detectados (pesos / history / alvo)."""
    # [BLOCO567-FIX] busca robusta do arquivo de pesos.
    # O 'prediction_formula_grouped.csv' nunca e gerado pelo fluxo atual,
    # entao caimos para df_full.csv (tem w_base_0..5 e r_h_0..5 por concurso),
    # depois df_core.csv. Qualquer um serve como fonte de pesos no merge.
    candidate_paths = []
    if CANDIDATES_FILE.exists():
        candidate_paths.append(CANDIDATES_FILE)
    else:
        for f in INGEST_DIR.glob("*group*.csv"):
            candidate_paths.append(f)
    if not candidate_paths:
        # fallback 1: df_full.csv (pesos por concurso)
        _df_full = INGEST_DIR / "df_full.csv"
        if _df_full.exists():
            candidate_paths.append(_df_full)
            print(f"[BLOCO567-FIX] usando df_full.csv como fonte de pesos: {_df_full}")
    if not candidate_paths:
        # fallback 2: df_core.csv
        _df_core = INGEST_DIR / "df_core.csv"
        if _df_core.exists():
            candidate_paths.append(_df_core)
            print(f"[BLOCO567-FIX] usando df_core.csv como fonte de pesos: {_df_core}")
    if not candidate_paths:
        raise FileNotFoundError(f"Arquivo de grupos/pesos não encontrado em {INGEST_DIR}")'''

    if old_find in src:
        src = src.replace(old_find, new_find, 1)
        print("  [FIX 1 OK] find_file_candidates agora cai para df_full.csv / df_core.csv")
    else:
        print("  [FIX 1 SKIP] assinatura de find_file_candidates nao encontrada")

    # ----------------------------------------------------------------
    # FIX 2: run_etapa_C_D — gera deterministic_future se faltar
    # ----------------------------------------------------------------
    old_alvo = '''    # leitura do df_alvo gerado pelo BLOCO6-E Etapa A
    alvo_file = ALVO_FILE_TEMPLATE.with_name(f"deterministic_future_{concurso_alvo}.xlsx")
    if not alvo_file.exists():
        # também tenta caminho relativo no outputs
        alvo_file = OUT_DIR / f"deterministic_future_{concurso_alvo}.xlsx"
    if not alvo_file.exists():
        raise FileNotFoundError(f"Arquivo do ALVO não encontrado: deterministic_future_{concurso_alvo}.xlsx")'''

    new_alvo = '''    # leitura do df_alvo gerado pelo BLOCO6-E Etapa A
    alvo_file = ALVO_FILE_TEMPLATE.with_name(f"deterministic_future_{concurso_alvo}.xlsx")
    if not alvo_file.exists():
        # também tenta caminho relativo no outputs
        alvo_file = OUT_DIR / f"deterministic_future_{concurso_alvo}.xlsx"
    if not alvo_file.exists():
        # [BLOCO567-FIX] gera o deterministic_future automaticamente (Etapa A)
        # em vez de abortar. Usa o historico para inferir a data do alvo.
        _dbg(f"[BLOCO567-FIX] deterministic_future_{concurso_alvo}.xlsx nao existe — gerando via Etapa A...")
        try:
            generate_deterministic_fields(concurso_alvo=concurso_alvo, base_dir=str(BASE_DIR))
        except Exception as _e_gen:
            _dbg(f"[BLOCO567-FIX] falha gerando deterministic_future: {_e_gen}")
        # tenta de novo apos gerar
        alvo_file = OUT_DIR / f"deterministic_future_{concurso_alvo}.xlsx"
        if not alvo_file.exists():
            raise FileNotFoundError(f"Arquivo do ALVO não encontrado e nao pode ser gerado: deterministic_future_{concurso_alvo}.xlsx")'''

    if old_alvo in src:
        src = src.replace(old_alvo, new_alvo, 1)
        print("  [FIX 2 OK] run_etapa_C_D gera deterministic_future automaticamente se faltar")
    else:
        print("  [FIX 2 SKIP] assinatura do bloco do alvo nao encontrada")

    # ----------------------------------------------------------------
    # FIX 3: usar o concurso alvo correto (ultimo do historico + 1)
    # em vez do hardcoded 2927
    # ----------------------------------------------------------------
    old_default = "DEFAULT_CONCURSO_ALVO = 2927"
    new_default = '''# [BLOCO567-FIX] alvo dinamico: ultimo concurso do historico + 1 (em vez de 2927 fixo)
def _detectar_concurso_alvo():
    try:
        import pandas as _pd
        from pathlib import Path as _P
        _hist = _P.cwd() / "Dados_mega_formulas" / "mega_historico_completo.xlsx"
        if _hist.exists():
            _df = _pd.read_excel(_hist)
            for _c in _df.columns:
                if "concurso" in str(_c).lower():
                    return int(_df[_c].max()) + 1
    except Exception:
        pass
    return 2927
DEFAULT_CONCURSO_ALVO = _detectar_concurso_alvo()'''

    if old_default in src:
        src = src.replace(old_default, new_default, 1)
        print("  [FIX 3 OK] DEFAULT_CONCURSO_ALVO agora e dinamico (ultimo+1)")
    else:
        print("  [FIX 3 SKIP] DEFAULT_CONCURSO_ALVO = 2927 nao encontrado")

    with open(BLOCO567, "w", encoding="utf-8") as f:
        f.write(src)

    print(f"\n[OK] BLOCO567 corrigido. Backup: {os.path.basename(bak)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
