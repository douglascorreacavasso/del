# -*- coding: utf-8 -*-
"""
gerar_mega_historico_completo.py
=================================
PROPOSITO:
    Gera o arquivo `Dados_mega_formulas/mega_historico_completo.xlsx` que
    e' usado pelo BLOC12 e outros modulos da formula MOPS.

    Antes este arquivo era um "input externo" criado uma vez em Nov/2025 e
    nunca atualizado. Agora ele e' GERADO automaticamente cada vez que voce
    rodar o botao Mega Formula, usando como fontes:

       1. dados_sena/historico_mega_sena.xlsx       (historico oficial)
       2. Dados_mega_formulas/mega_formulas.xlsx    (saida do Modulo 0 MOPS)

ESTRATEGIA:
    Le o template antigo `mega_historico_completo.xlsx` (que voce mandou) ->
    pega a lista de TODAS as colunas que o BLOC12 e' projetado pra ler.
    Para cada coluna:

      - Se existe em alguma das 2 fontes -> COPIA
      - Se pode ser CALCULADA da Data (Ano, Mes, Dia, etc) -> CALCULA
      - Se nao da pra preencher -> DELETA da nova versao

    Gera 3 arquivos:
       - Dados_mega_formulas/mega_historico_completo.xlsx     (NOVO)
       - colunas_deletadas.txt                                (relatorio)
       - referencias_a_remover.txt                            (auditoria py)

USO:
    Salve este arquivo em: formula_mops/
    Rode manualmente uma vez:
       python formula_mops/gerar_mega_historico_completo.py

    Ou (PASSO SEGUINTE): peca o script de injecao no botao Mega Formula
    (vou entregar separado) que coloca este modulo entre o Modulo 0 e o BLOC12.

REQUISITOS:
    - openpyxl, pandas (ja estao instalados)
    - Pasta formula_mops/ deve conter o template antigo OU o backup
      em algum lugar acessivel
"""
from __future__ import annotations
import os
import sys
import re
import logging
from pathlib import Path
from datetime import datetime

import pandas as pd
import numpy as np

# ============================================================
# CONFIGURACAO
# ============================================================

# Detecta a raiz do projeto: este script esta em formula_mops/, raiz e' ..
SCRIPT_DIR = Path(__file__).resolve().parent
RAIZ = SCRIPT_DIR.parent if SCRIPT_DIR.name == "formula_mops" else SCRIPT_DIR

# Arquivos de entrada
HISTORICO_OFICIAL = RAIZ / "dados_sena" / "historico_mega_sena.xlsx"
MOPS_OUTPUT       = RAIZ / "Dados_mega_formulas" / "mega_formulas.xlsx"

# Template antigo (referencia das colunas necessarias). Procuramos em alguns lugares
TEMPLATE_LOCAIS = [
    RAIZ / "Dados_mega_formulas" / "mega_historico_completo.xlsx",
    RAIZ / "_antigos" / "mega_historico_completo.xlsx",
    RAIZ / "backup" / "mega_historico_completo.xlsx",
]

# Saida principal
SAIDA_PRINCIPAL = RAIZ / "Dados_mega_formulas" / "mega_historico_completo.xlsx"

# Relatorios
PASTA_LOGS = RAIZ / "logs"
RELATORIO_DELETADAS = PASTA_LOGS / "colunas_deletadas.txt"
RELATORIO_REFS      = PASTA_LOGS / "referencias_a_remover.txt"

# Pasta a auditar pra encontrar referencias as colunas deletadas
PASTA_FORMULA = RAIZ / "formula_mops"


# ============================================================
# CLASSIFICACAO DE COLUNAS
# ============================================================
# Para cada coluna do template antigo, esta funcao retorna:
#   ('FONTE', 'historico')  -> copiar de historico_mega_sena.xlsx
#   ('FONTE', 'mops')       -> copiar de mega_formulas.xlsx
#   ('CALCULAR', metodo)    -> calcular (metodo aplicado em pd.DataFrame)
#   ('IMPOSSIVEL', motivo)  -> deletar coluna

def classificar_coluna(nome_col: str, cols_historico: set, cols_mops: set):
    """Decide a estrategia para preencher uma coluna do template."""
    # 1) Esta no historico oficial?
    if nome_col in cols_historico:
        return ("FONTE", "historico")

    # 2) Esta na saida do MOPS?
    if nome_col in cols_mops:
        return ("FONTE", "mops")

    # 3) Pode ser calculada da Data?
    calc_data = {
        "Ano": "year",
        "Mes": "month",
        "Mês": "month",
        "Dia": "day",
        "DiaDoMes": "day",
        "DiaDaSemana": "weekday_name",
        "DiaSemanaNum": "weekday_num",
        "Weekday": "weekday_num",
        "Dia_Semana": "weekday_name",
        "DiaDoAno": "dayofyear",
        "DiasDesdeInicioDoAno": "dayofyear",
        "NumeroDiaNoAno": "dayofyear",
        "DiaDoTrimestre": "day_of_quarter",
        "DiaDoSemestre": "day_of_semester",
        "DiasRestantesAno": "days_remaining",
        "NumeroSemanaISO": "isoweek",
        "SemanaDoAno": "isoweek",
        "Semana_Ano": "isoweek",
        "SemanaDoMes": "week_of_month",
        "SemanaDoMes_2": "week_of_month",
        "Trimestre": "quarter",
        "Semestre": "semester",
        "Bimestre": "bimester",
        "Quadrimestre": "quadrimester",
        "Decada": "decade",
        "AnoBissexto": "is_leap",
        "Ano_Bissexto": "is_leap",
        "DiaAstronomico": "julian_day",
        "Dia_Juliano": "julian_day",
        "FinalDeSemana": "is_weekend",
        "ParidadeDoDia": "day_parity",
        "ParidadeDaSemana": "week_parity",
        "É5DiaDoMes": "is_5_day",
        "É10DiaDoMes": "is_10_day",
        "É20DiaDoMes": "is_20_day",
        "ΔDias": "delta_dias",
    }
    if nome_col in calc_data:
        return ("CALCULAR", calc_data[nome_col])

    # 4) Concurso modulo
    if re.match(r"^Concurso_Mod\d+$", nome_col):
        return ("CALCULAR", f"concurso_mod_{nome_col.split('_Mod')[1]}")

    # 5) Outras strings que podem nao ser calculaveis ou estao em outras planilhas
    return ("IMPOSSIVEL", "nao encontrado em nenhuma fonte conhecida")


# ============================================================
# CALCULOS
# ============================================================

def aplicar_calculo(df: pd.DataFrame, nome_col: str, metodo: str) -> pd.Series:
    """Aplica um calculo derivado da Data ou Concurso. [PATCH 6]"""
    # === PATCH_6_APLICADO === fix data lookup robusto
    data = None
    for c in ["Data", "Data Sorteio", "DataSorteio", "data", "DATA"]:
        if c in df.columns:
            data = pd.to_datetime(df[c], errors="coerce", dayfirst=True)
            break
    if data is None:
        # Não achou — retorna NaN preservando index
        return pd.Series([np.nan] * len(df), index=df.index)

    if metodo == "year":         return data.dt.year
    if metodo == "month":        return data.dt.month
    if metodo == "day":          return data.dt.day
    if metodo == "weekday_num":  return data.dt.weekday + 1   # 1=segunda, 7=domingo
    if metodo == "weekday_name":
        nomes = ["Segunda", "Terca", "Quarta", "Quinta", "Sexta", "Sabado", "Domingo"]
        return data.dt.weekday.map(lambda x: nomes[x] if pd.notna(x) and 0 <= x < 7 else "")
    if metodo == "dayofyear":    return data.dt.dayofyear
    if metodo == "isoweek":      return data.dt.isocalendar().week.astype("Int64")
    if metodo == "quarter":      return data.dt.quarter
    if metodo == "semester":     return ((data.dt.month - 1) // 6 + 1).astype("Int64")
    if metodo == "bimester":     return ((data.dt.month - 1) // 2 + 1).astype("Int64")
    if metodo == "quadrimester": return ((data.dt.month - 1) // 4 + 1).astype("Int64")
    if metodo == "decade":       return (data.dt.year // 10 * 10).astype("Int64")
    if metodo == "is_leap":      return data.dt.is_leap_year.astype(int)
    if metodo == "is_weekend":   return (data.dt.weekday >= 5).astype(int)
    if metodo == "day_parity":   return (data.dt.day % 2 == 0).astype(int)
    if metodo == "week_parity":  return (data.dt.isocalendar().week % 2 == 0).astype(int)
    if metodo == "julian_day":   return data.apply(lambda d: d.toordinal() + 1721425 if pd.notna(d) else np.nan)
    if metodo == "week_of_month":return ((data.dt.day - 1) // 7 + 1).astype("Int64")
    if metodo == "is_5_day":     return (data.dt.day == 5).astype(int)
    if metodo == "is_10_day":    return (data.dt.day == 10).astype(int)
    if metodo == "is_20_day":    return (data.dt.day == 20).astype(int)
    if metodo == "day_of_quarter":
        # dia desde inicio do trimestre
        primeiro_mes_q = ((data.dt.quarter - 1) * 3 + 1)
        primeiro_dia = pd.to_datetime(
            data.dt.year.astype(str) + "-" + primeiro_mes_q.astype(str) + "-01",
            errors="coerce"
        )
        return (data - primeiro_dia).dt.days + 1
    if metodo == "day_of_semester":
        primeiro_mes_s = ((data.dt.month > 6).astype(int) * 6 + 1)
        primeiro_dia = pd.to_datetime(
            data.dt.year.astype(str) + "-" + primeiro_mes_s.astype(str) + "-01",
            errors="coerce"
        )
        return (data - primeiro_dia).dt.days + 1
    if metodo == "days_remaining":
        ultimo_dia = pd.to_datetime(data.dt.year.astype(str) + "-12-31", errors="coerce")
        return (ultimo_dia - data).dt.days
    if metodo == "delta_dias":
        return data.diff().dt.days

    if metodo.startswith("concurso_mod_"):
        n = int(metodo.split("_")[-1])
        if "Concurso" in df.columns:
            return df["Concurso"] % n
        return pd.Series([np.nan] * len(df), index=df.index)

    return pd.Series([np.nan] * len(df), index=df.index)


# ============================================================
# AUDITORIA: encontrar referencias as colunas deletadas
# ============================================================

def auditar_referencias(colunas_deletadas: list[str], pasta: Path) -> dict:
    """
    Varre todos os .py em `pasta` procurando referencias `'col'` ou `"col"`
    para cada coluna deletada. Retorna dict:
        {
            "nome_arquivo.py": [
                {"linha": 123, "coluna": "X", "contexto": "df['X']..."},
                ...
            ]
        }
    """
    resultado = {}
    if not pasta.is_dir():
        return resultado

    for py_file in pasta.glob("*.py"):
        try:
            content = py_file.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue

        achados = []
        for col_del in colunas_deletadas:
            # Escapa caracteres especiais (ex: ÉBlackFriday tem acento)
            col_esc = re.escape(col_del)
            # Match: 'X' ou "X"
            pattern = re.compile(r'["\']' + col_esc + r'["\']')
            for i, linha in enumerate(content.split("\n"), 1):
                if pattern.search(linha):
                    achados.append({
                        "linha": i,
                        "coluna": col_del,
                        "contexto": linha.strip()[:140],
                    })

        if achados:
            resultado[py_file.name] = achados

    return resultado


# ============================================================
# CARREGAMENTO E MESCLAGEM
# ============================================================

def carregar_template():
    """Localiza e abre o template antigo. Retorna dict[sheet_name] -> list[col]."""
    for caminho in TEMPLATE_LOCAIS:
        if caminho.is_file():
            logging.info(f"Template encontrado em: {caminho}")
            try:
                xls = pd.ExcelFile(caminho, engine="openpyxl")
                resultado = {}
                for sheet in xls.sheet_names:
                    # le so o header
                    df = pd.read_excel(xls, sheet_name=sheet, nrows=0)
                    resultado[sheet] = list(df.columns)
                return resultado, caminho
            except Exception as e:
                logging.warning(f"Erro lendo template {caminho}: {e}")
                continue
    return None, None


def carregar_fontes():
    """Carrega o historico oficial e o output do MOPS."""
    fontes = {}

    if HISTORICO_OFICIAL.is_file():
        try:
            df_hist = pd.read_excel(HISTORICO_OFICIAL, engine="openpyxl")
            # [PATCH 6] Converter coluna de data uma vez, robustamente
            for col_data in ("Data Sorteio", "Data", "DataSorteio"):
                if col_data in df_hist.columns:
                    df_hist[col_data] = pd.to_datetime(
                        df_hist[col_data], errors="coerce", dayfirst=True
                    )
                    break
            fontes["historico"] = df_hist
            logging.info(f"Historico oficial: {len(df_hist)} linhas, "
                         f"{len(df_hist.columns)} colunas")
        except Exception as e:
            logging.error(f"Erro lendo {HISTORICO_OFICIAL}: {e}")
            fontes["historico"] = None
    else:
        logging.warning(f"Nao encontrado: {HISTORICO_OFICIAL}")
        fontes["historico"] = None

    if MOPS_OUTPUT.is_file():
        try:
            # Tenta ler primeira aba (geralmente MOPS_Results)
            df_mops = pd.read_excel(MOPS_OUTPUT, engine="openpyxl", sheet_name=0)
            fontes["mops"] = df_mops
            logging.info(f"MOPS output: {len(df_mops)} linhas, "
                         f"{len(df_mops.columns)} colunas")
        except Exception as e:
            logging.error(f"Erro lendo {MOPS_OUTPUT}: {e}")
            fontes["mops"] = None
    else:
        logging.warning(f"Nao encontrado: {MOPS_OUTPUT}")
        logging.warning("(rode o Modulo 0 do botao Mega Formula primeiro)")
        fontes["mops"] = None

    return fontes


# ============================================================
# MAIN
# ============================================================

def main():
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
    )

    logging.info("=" * 70)
    logging.info("  GERAR mega_historico_completo.xlsx")
    logging.info("=" * 70)

    # 1) Carregar template
    template_cols, template_path = carregar_template()
    if template_cols is None:
        logging.error("Nao consegui localizar o template antigo em nenhum dos locais:")
        for p in TEMPLATE_LOCAIS:
            logging.error(f"  - {p}")
        logging.error("Solucao: coloque uma copia do mega_historico_completo.xlsx "
                      "antigo em algum desses caminhos.")
        return 1

    # 2) Carregar fontes
    fontes = carregar_fontes()
    if fontes["historico"] is None:
        logging.error("Sem historico oficial — abortando.")
        return 1

    df_historico = fontes["historico"]
    df_mops = fontes["mops"]  # pode ser None

    cols_historico = set(df_historico.columns)
    cols_mops = set(df_mops.columns) if df_mops is not None else set()

    logging.info(f"Colunas no historico: {len(cols_historico)}")
    logging.info(f"Colunas no MOPS:     {len(cols_mops)}")

    # 3) Criar pastas
    SAIDA_PRINCIPAL.parent.mkdir(parents=True, exist_ok=True)
    PASTA_LOGS.mkdir(parents=True, exist_ok=True)

    # 4) Para cada aba do template, classificar e gerar
    todas_deletadas = set()
    abas_geradas = {}

    for nome_aba, lista_cols in template_cols.items():
        logging.info(f"\n--- Aba: '{nome_aba}' ({len(lista_cols)} colunas no template) ---")
        col_to_strategy = {}
        for col in lista_cols:
            if col is None:
                continue
            col_to_strategy[col] = classificar_coluna(col, cols_historico, cols_mops)

        # Construir o DataFrame nova aba
        nova = pd.DataFrame()
        # Indexar pelo Concurso, se possivel
        if "Concurso" not in cols_historico:
            logging.warning("'Concurso' nao esta no historico oficial!")
        else:
            nova["Concurso"] = df_historico["Concurso"]

        # Mesclar MOPS se disponivel (left join no Concurso)
        if df_mops is not None and "Concurso" in df_mops.columns:
            df_mops_idx = df_mops.set_index("Concurso")
        else:
            df_mops_idx = None

        df_hist_idx = df_historico.set_index("Concurso") if "Concurso" in df_historico.columns else None

        cols_preenchidas = []
        cols_deletadas_aba = []

        for col, (estrategia, info) in col_to_strategy.items():
            if col == "Concurso":
                continue  # ja adicionada
            if estrategia == "FONTE" and info == "historico":
                if df_hist_idx is not None:
                    nova[col] = nova["Concurso"].map(df_hist_idx[col])
                    cols_preenchidas.append((col, "historico"))
            elif estrategia == "FONTE" and info == "mops":
                if df_mops_idx is not None and col in df_mops_idx.columns:
                    nova[col] = nova["Concurso"].map(df_mops_idx[col])
                    cols_preenchidas.append((col, "mops"))
                else:
                    cols_deletadas_aba.append((col, "MOPS nao gerou esta coluna"))
                    todas_deletadas.add(col)
            elif estrategia == "CALCULAR":
                # Precisa da Data — copiar antes de calcular [PATCH 6]
                # Aceita 'Data Sorteio' (formato real) ou 'Data' (legado)
                if "Data Sorteio" not in nova.columns and "Data" not in nova.columns:
                    for col_data_src in ("Data Sorteio", "Data", "DataSorteio"):
                        if df_hist_idx is not None and col_data_src in df_hist_idx.columns:
                            nova["Data Sorteio"] = nova["Concurso"].map(df_hist_idx[col_data_src])
                            break
                try:
                    nova[col] = aplicar_calculo(nova, col, info)
                    cols_preenchidas.append((col, f"calculado:{info}"))
                except Exception as e:
                    cols_deletadas_aba.append((col, f"erro no calculo: {e}"))
                    todas_deletadas.add(col)
            else:
                cols_deletadas_aba.append((col, info))
                todas_deletadas.add(col)

        logging.info(f"  Preenchidas: {len(cols_preenchidas)}")
        logging.info(f"  Deletadas:   {len(cols_deletadas_aba)}")

        abas_geradas[nome_aba] = {
            "df": nova,
            "preenchidas": cols_preenchidas,
            "deletadas": cols_deletadas_aba,
        }

    # 5) Salvar Excel
    logging.info(f"\nSalvando: {SAIDA_PRINCIPAL}")
    with pd.ExcelWriter(SAIDA_PRINCIPAL, engine="openpyxl") as writer:
        for nome_aba, info in abas_geradas.items():
            info["df"].to_excel(writer, sheet_name=nome_aba, index=False)
    logging.info(f"  OK: {SAIDA_PRINCIPAL.stat().st_size:,} bytes")

    # 6) Relatorio: colunas deletadas
    with open(RELATORIO_DELETADAS, "w", encoding="utf-8") as f:
        f.write("RELATORIO DE COLUNAS DELETADAS\n")
        f.write(f"Gerado em: {datetime.now().isoformat(sep=' ', timespec='seconds')}\n")
        f.write(f"Template usado: {template_path}\n")
        f.write("=" * 70 + "\n\n")
        for nome_aba, info in abas_geradas.items():
            f.write(f"\n=== Aba: {nome_aba} ===\n")
            f.write(f"Total preenchidas: {len(info['preenchidas'])}\n")
            f.write(f"Total deletadas:   {len(info['deletadas'])}\n\n")
            if info["deletadas"]:
                f.write("DELETADAS:\n")
                for col, motivo in info["deletadas"]:
                    f.write(f"  - {col!r:<40} motivo: {motivo}\n")
            f.write("\nPREENCHIDAS:\n")
            for col, fonte in info["preenchidas"]:
                f.write(f"  + {col!r:<40} fonte:  {fonte}\n")
    logging.info(f"  Relatorio: {RELATORIO_DELETADAS.name}")

    # 7) Auditoria de referencias as colunas deletadas
    logging.info(f"\nAuditando referencias em {PASTA_FORMULA}...")
    refs = auditar_referencias(sorted(todas_deletadas), PASTA_FORMULA)

    with open(RELATORIO_REFS, "w", encoding="utf-8") as f:
        f.write("AUDITORIA: referencias `'col'` ou `\"col\"` em scripts da formula MOPS\n")
        f.write(f"Gerado em: {datetime.now().isoformat(sep=' ', timespec='seconds')}\n")
        f.write(f"Total de colunas deletadas: {len(todas_deletadas)}\n")
        f.write(f"Pasta auditada: {PASTA_FORMULA}\n")
        f.write("=" * 70 + "\n\n")
        if not refs:
            f.write("[!] Nenhuma referencia encontrada — todas as colunas deletadas sao\n")
            f.write("    seguras (nao aparecem em nenhum .py de formula_mops/).\n")
        else:
            for arquivo, lista in refs.items():
                f.write(f"\n=== {arquivo} ({len(lista)} referencias) ===\n")
                for item in lista:
                    f.write(f"  L{item['linha']:<5} col={item['coluna']!r}\n")
                    f.write(f"     {item['contexto']}\n")
    logging.info(f"  Relatorio: {RELATORIO_REFS.name}")
    logging.info(f"  Total de arquivos com referencias: {len(refs)}")

    logging.info("\n" + "=" * 70)
    logging.info("  CONCLUIDO")
    logging.info("=" * 70)
    logging.info(f"Arquivo gerado: {SAIDA_PRINCIPAL}")
    logging.info(f"Relatorio col deletadas:  {RELATORIO_DELETADAS}")
    logging.info(f"Relatorio referencias py: {RELATORIO_REFS}")
    logging.info(f"\nTotal de colunas deletadas (unicas): {len(todas_deletadas)}")
    if todas_deletadas:
        logging.info("Cole o conteudo de 'referencias_a_remover.txt' no chat pra")
        logging.info("eu te ajudar a comentar essas linhas nos scripts da formula.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
