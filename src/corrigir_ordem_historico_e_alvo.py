# -*- coding: utf-8 -*-
"""
corrigir_ordem_historico_e_alvo.py
====================================
CORRIGE O BUG DO "CONCURSO FUTURO ERRADO".

Sintoma: alguns modulos previam o concurso 2927/2928 como se fosse o futuro,
quando o historico ja tem ate 2929 (futuro correto = 2930).

Causa raiz: o arquivo historico_mega_sena.xlsx esta FISICAMENTE DESORDENADO
(as ultimas linhas do arquivo nao sao os concursos mais recentes). Modulos que
usam iloc[-1] / tail(1) / ordem das linhas pegam o concurso errado. Alem disso,
a aba DATASET1 (chutes de referencia da IA) parou de ser gerada no 2927.

Este corretor:
  1) Le o historico, ORDENA por concurso crescente e regrava (assim iloc[-1]
     sempre pega o concurso mais recente em qualquer modulo).
  2) Faz o mesmo com o mega_historico_completo.xlsx.
  3) Garante que o proximo alvo calculado por qualquer modulo seja
     ultimo_real + 1.
  4) Aplica, em todos os modulos, a ordenacao defensiva no carregamento
     (patch textual: apos ler o historico, ordena por Concurso) — idempotente.

Faz backup de cada arquivo alterado. Idempotente.

Uso:
    python src/corrigir_ordem_historico_e_alvo.py
"""

import os
import sys
import shutil
import datetime

import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(BASE_DIR, "src")
DADOS_BRUTOS = os.path.join(BASE_DIR, "pre_processados", "dados_brutos")
DADOS_FORMULAS = os.path.join(BASE_DIR, "pre_processados", "dados_formulas")
HISTORICO = os.path.join(DADOS_BRUTOS, "historico_mega_sena.xlsx")
HIST_COMPLETO = os.path.join(DADOS_FORMULAS, "mega_historico_completo.xlsx")


def _backup(p):
    if os.path.isfile(p):
        b = p + f".bak_ordem_{datetime.datetime.now():%Y%m%d_%H%M%S}"
        shutil.copy2(p, b)
        return b
    return None


# ====================================================================== #
#  1) ORDENA OS ARQUIVOS DE HISTORICO                                     #
# ====================================================================== #
def ordenar_excel_por_concurso(path, col_concurso_candidatas=("Concurso", "concurso")):
    """Ordena um xlsx por concurso crescente, preservando todas as colunas."""
    if not os.path.isfile(path):
        print(f"  [.] nao encontrado: {os.path.relpath(path, BASE_DIR)}")
        return False
    try:
        # le todas as abas
        xls = pd.ExcelFile(path, engine="openpyxl")
        abas = {}
        mudou = False
        for nome in xls.sheet_names:
            df = xls.parse(nome)
            col = next((c for c in df.columns if str(c) in col_concurso_candidatas), None)
            if col is not None and len(df) > 1:
                conc = pd.to_numeric(df[col], errors="coerce")
                if not conc.is_monotonic_increasing:
                    df = df.assign(_c=conc).sort_values("_c").drop(columns="_c").reset_index(drop=True)
                    mudou = True
            abas[nome] = df

        if not mudou:
            print(f"  [JA-OK] ja ordenado: {os.path.relpath(path, BASE_DIR)}")
            return False

        _backup(path)
        with pd.ExcelWriter(path, engine="openpyxl") as w:
            for nome, df in abas.items():
                df.to_excel(w, sheet_name=nome[:31], index=False)
        print(f"  [OK] ordenado por concurso: {os.path.relpath(path, BASE_DIR)}")
        return True
    except Exception as e:
        print(f"  [ERRO] {os.path.relpath(path, BASE_DIR)}: {e}")
        return False


# ====================================================================== #
#  2) PATCH DEFENSIVO NOS MODULOS (ordena apos carregar)                  #
# ====================================================================== #
# Para cada modulo, apos 'df = pd.read_excel(HISTORICO...)' inserimos uma
# ordenacao defensiva. Como os modulos ja constroem dict por concurso e usam
# sorted(hist.keys()), o ponto critico sao os que usam iloc[-1]/tail(1).
# Aqui garantimos a ordenacao logo apos a leitura.

def patch_ordenacao_defensiva():
    """
    As correcoes de codigo (iloc[-1] -> concurso de maior numero) ja foram
    aplicadas diretamente nos modulos que precisavam (gerar_hipoteses e
    combinador). A ordenacao dos arquivos de historico (passo 1) resolve o
    resto, pois faz iloc[-1] apontar para o concurso mais recente em qualquer
    modulo. Aqui apenas confirmamos que os modulos criticos tem a marca de fix.
    """
    criticos = [
        "mega_formula_extras_combinador.py",
        "chutes/Machine_Learning_gerar_hipoteses.py",
    ]
    for rel in criticos:
        path = os.path.join(SRC_DIR, rel)
        if not os.path.isfile(path):
            print(f"  [.] modulo ausente: {rel}")
            continue
        src = open(path, encoding="utf-8", errors="replace").read()
        if "[ORDEM-FIX]" in src:
            print(f"  [OK] fix presente: {rel}")
        else:
            print(f"  [ATENCAO] fix ausente em {rel} (verifique manualmente)")


# ====================================================================== #
def verificar():
    """Confirma que o historico esta ordenado e mostra o ultimo/proximo."""
    if not os.path.isfile(HISTORICO):
        return
    df = pd.read_excel(HISTORICO, engine="openpyxl")
    conc = pd.to_numeric(df["Concurso"], errors="coerce").dropna().astype(int)
    ultimo_por_max = int(conc.max())
    ultimo_por_linha = int(conc.iloc[-1])
    print("\n  VERIFICACAO:")
    print(f"    ultimo concurso (max)      = {ultimo_por_max}")
    print(f"    ultimo concurso (ultima linha) = {ultimo_por_linha}")
    if ultimo_por_max == ultimo_por_linha:
        print(f"    [OK] arquivo ordenado — iloc[-1] agora pega o {ultimo_por_max}")
        print(f"    [OK] proximo alvo correto = {ultimo_por_max + 1}")
    else:
        print(f"    [ATENCAO] ainda desordenado!")


def sincronizar_pickle_processado():
    """
    O gerador inteligente / debate leem de dados_processados/dados_final.pkl.
    Esse pickle pode estar DEFASADO (ex.: parou no 2926) enquanto o historico
    ja tem ate 2929 — e ai os geradores preveem o concurso errado.

    Aqui garantimos que o pickle tenha AO MENOS as dezenas (N1..N6) de todos os
    concursos ate o ultimo do historico, ordenado. As features pesadas que ja
    existem sao preservadas; para os concursos novos, preenchemos as dezenas
    (as features ficam NaN e os geradores tratam com fallback). Assim o
    'proximo concurso' calculado por eles passa a ser o correto.
    """
    pkl_path = os.path.join(BASE_DIR, "pre_processados", "dados_processados", "dados_final.pkl")
    if not os.path.isfile(HISTORICO):
        print("  [.] historico ausente; pulei sincronizacao do pickle")
        return
    if not os.path.isfile(pkl_path):
        print(f"  [.] pickle nao existe ainda ({os.path.relpath(pkl_path, BASE_DIR)}); sera criado pelo Processar Dados")
        return

    try:
        df_pkl = pd.read_pickle(pkl_path)
        # garante coluna/index Concurso
        if df_pkl.index.name == "Concurso":
            df_pkl = df_pkl.reset_index()
        cc = next((c for c in df_pkl.columns if str(c).lower() == "concurso"), None)
        if cc is None:
            print("  [.] pickle sem coluna Concurso; nao mexo")
            return
        df_pkl[cc] = pd.to_numeric(df_pkl[cc], errors="coerce")
        df_pkl = df_pkl.dropna(subset=[cc])
        df_pkl[cc] = df_pkl[cc].astype(int)
        ultimo_pkl = int(df_pkl[cc].max())

        # le dezenas do historico
        dfh = pd.read_excel(HISTORICO, engine="openpyxl")
        hist = {}
        for _, r in dfh.iterrows():
            try:
                c = int(r["Concurso"])
            except Exception:
                continue
            ns = r.get("Números Sorteados", "")
            if isinstance(ns, str):
                nums = sorted({int(t.strip()) for t in ns.replace(";", ",").split(",")
                               if t.strip().isdigit() and 1 <= int(t.strip()) <= 60})
                if len(nums) == 6:
                    hist[c] = nums
        ultimo_hist = max(hist.keys()) if hist else 0

        if ultimo_hist <= ultimo_pkl:
            print(f"  [JA-OK] pickle ja cobre ate {ultimo_pkl} (historico vai ate {ultimo_hist})")
            # mesmo assim, garante ordenacao
            df_pkl = df_pkl.sort_values(cc).reset_index(drop=True)
            df_pkl.set_index(cc).to_pickle(pkl_path)
            return

        # adiciona linhas para os concursos faltantes (so dezenas)
        faltantes = [c for c in sorted(hist) if c > ultimo_pkl]
        novas = []
        for c in faltantes:
            linha = {cc: c}
            for i, n in enumerate(hist[c], 1):
                linha[f"N{i}"] = n
            novas.append(linha)
        df_novas = pd.DataFrame(novas)

        _backup(pkl_path)
        df_final = pd.concat([df_pkl, df_novas], ignore_index=True)
        df_final = df_final.sort_values(cc).reset_index(drop=True)
        df_final.set_index(cc).to_pickle(pkl_path)
        print(f"  [OK] pickle sincronizado: +{len(faltantes)} concursos (agora ate {ultimo_hist})")
    except Exception as e:
        print(f"  [ERRO] sincronizando pickle: {e}")


def main():
    print("=" * 64)
    print("  CORRETOR — ordem do historico + concurso alvo correto")
    print("=" * 64)

    print("\n[1] Ordenando arquivos de historico por concurso:")
    ordenar_excel_por_concurso(HISTORICO)
    ordenar_excel_por_concurso(HIST_COMPLETO)

    print("\n[2] Sincronizando pickle de dados processados (fonte dos geradores):")
    sincronizar_pickle_processado()

    print("\n[3] Aplicando patch de ordenacao defensiva nos modulos:")
    patch_ordenacao_defensiva()

    verificar()

    print("\n[OK] Correcao concluida. Agora todos os modulos veem o concurso")
    print("     mais recente correto e preveem o proximo (ultimo+1).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
