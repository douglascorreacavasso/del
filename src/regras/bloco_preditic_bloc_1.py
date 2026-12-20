# import pandas as pd
# import json
# import os
# import numpy as np
# import traceback

# # ======================================================
# # CONFIGURAÇÕES
# # ======================================================
# ARQUIVO_BASE = "Dados_mega_formulas/TESTES_AGRUPAMENTO.xlsx"
# ABA = "Dados_Completos"
# REGRAS_N1 = "Dados_mega_formulas/regras_nivel1.json"
# JANELA = 9
# COLUNAS_ALVO = [f"a1_rh{i}" for i in range(6)]

# # ======================================================
# # FUNÇÕES AUXILIARES
# # ======================================================
# def normalizar_dict_chaves(d):
#     """Transforma todas as chaves em minúsculas (recursivo)."""
#     if isinstance(d, dict):
#         return {str(k).lower(): normalizar_dict_chaves(v) for k, v in d.items()}
#     elif isinstance(d, list):
#         return [normalizar_dict_chaves(i) for i in d]
#     else:
#         return d

# def carregar_json_seguro(caminho, nome_regra):
#     """Carrega JSON de forma segura."""
#     print(f"\n📘 Lendo {nome_regra} ...")
#     if not os.path.exists(caminho):
#         print(f"❌ Arquivo {caminho} não encontrado.")
#         return {}
#     try:
#         with open(caminho, "r", encoding="utf-8") as f:
#             data = json.load(f)
#         data = normalizar_dict_chaves(data)
#         for key in ["regras_nivel1"]:
#             if key in data:
#                 data = data[key]
#                 break
#         if not isinstance(data, dict):
#             print(f"⚠️ Estrutura inesperada em {nome_regra}.")
#             return {}
#         print(f"✅ {nome_regra} carregado ({len(data.keys())} colunas detectadas)")
#         return data
#     except Exception as e:
#         print(f"⚠️ Erro ao ler {nome_regra}: {e}")
#         traceback.print_exc(limit=1)
#         return {}

# def normalizar_valor(v):
#     """Converte strings numéricas para float."""
#     if v is None:
#         return None
#     if isinstance(v, (int, float, np.number)):
#         return float(v)
#     s = str(v).strip().replace(",", ".")
#     if s == "":
#         return None
#     try:
#         return float(s)
#     except Exception:
#         return None

# # ======================================================
# # ANÁLISE DO NÍVEL 1
# # ======================================================
# def analisar_regra_nivel1(df, regras_n1, concurso_alvo):
#     """Procura e lista as regras do nível 1."""
#     idx = df.index[df["concurso"] == concurso_alvo].tolist()
#     if not idx:
#         print(f"⚠️ Concurso {concurso_alvo} não encontrado.")
#         return {}
#     i = idx[0]
#     if i < JANELA:
#         print(f"⚠️ Concurso {concurso_alvo} não tem {JANELA} linhas anteriores.")
#         return {}

#     janela_df = df.iloc[i - JANELA:i][COLUNAS_ALVO]
#     resultados = {}

#     for col in COLUNAS_ALVO:
#         print(f"\n🔍 Analisando {col.upper()} (Nível 1)...")
#         regras_col = regras_n1.get(col, {}) or {}
#         if not regras_col:
#             print(f"⚠️ Nenhuma regra encontrada em N1 para {col}.")
#             continue

#         registros = []
#         for val_str, info in regras_col.items():
#             val = normalizar_valor(val_str)
#             peso = info.get("peso_confiança", 0.0)
#             interp = info.get("interpretacao") or info.get("contexto_simbolico") or info.get("descricao")
#             if isinstance(interp, dict):
#                 interp = json.dumps(interp, ensure_ascii=False)
#             registros.append({
#                 "coluna": col,
#                 "valor": val,
#                 "valor_str": val_str,
#                 "peso_confiança": round(peso, 3),
#                 "interpretação": interp
#             })

#         # Ordena pelo peso
#         registros = sorted(registros, key=lambda x: x["peso_confiança"], reverse=True)
#         resultados[col] = registros

#         # Exibe no terminal
#         print("=" * 76)
#         for j, r in enumerate(registros[:6]):
#             print(f"{j+1:02d}. Valor: {r['valor_str']:>6} | Peso: {r['peso_confiança']:.3f}")
#             if r["interpretação"]:
#                 print(f"    → Contexto: {r['interpretação'][:120]}{'...' if len(r['interpretação'])>120 else ''}")
#         print("=" * 76)

#     return resultados

# # ======================================================
# # EXECUÇÃO PRINCIPAL
# # ======================================================
# def main():
#     print("🔮 BLOCO 1 — ANÁLISE DE REGRAS NÍVEL 1")

#     if not os.path.exists(ARQUIVO_BASE):
#         raise FileNotFoundError(f"Base não encontrada: {ARQUIVO_BASE}")
#     df = pd.read_excel(ARQUIVO_BASE, sheet_name=ABA)
#     df.columns = [c.strip().lower() for c in df.columns]

#     regras_n1 = carregar_json_seguro(REGRAS_N1, "Regras Nível 1")

#     print("\n---------------------------------------------")
#     concurso_alvo = int(input("Digite o número do concurso alvo: "))
#     print("---------------------------------------------")

#     resultados_n1 = analisar_regra_nivel1(df, regras_n1, concurso_alvo)

#     # Salvar CSV
#     saida_csv = "Dados_mega_formulas/predicoes_nivel1.csv"
#     todas_linhas = []
#     for col, lista in resultados_n1.items():
#         todas_linhas.extend(lista)
#     pd.DataFrame(todas_linhas).to_csv(saida_csv, index=False, encoding="utf-8-sig")

#     print(f"\n✅ Resultados do Nível 1 salvos em: {saida_csv}")
#     print("🎯 Bloco 1 finalizado. Pronto para comparar com N2.")

#     # debug rápido — mostrar colunas detectadas nas regras N1
#     print("\nDEBUG: chaves carregadas em regras_n1 (amostra até 50):")
#     print(sorted(list(regras_n1.keys()))[:50])

#     # conferir se a chave a1_rh5 existe exatamente
#     print("\nDEBUG: existe 'a1_rh5' em regras_n1 ?", 'a1_rh5' in regras_n1)
#     if 'a1_rh5' in regras_n1:
#         print("Nº de valores detectados em a1_rh5:", len(regras_n1['a1_rh5'].keys()))
#         sample_keys = list(regras_n1['a1_rh5'].keys())[:30]
#         print("Exemplo de chaves (valores) em a1_rh5:", sample_keys)



# if __name__ == "__main__":
#     main()















import json
import pandas as pd
import os
import unicodedata

# ======================================================
# CONFIGURAÇÕES
# ======================================================
ARQUIVO_REGRAS = "Dados_mega_formulas/regras_nivel1.json"
ARQUIVO_EXCEL = "Dados_mega_formulas/TESTES_AGRUPAMENTO.xlsx"
COLUNAS_ALVO = [f"A1_RH{i}" for i in range(6)]

# ======================================================
# FUNÇÕES AUXILIARES
# ======================================================
def normalizar_texto(txt):
    """Remove acentos, espaços extras e converte para minúsculas."""
    if not isinstance(txt, str):
        txt = str(txt)
    txt = txt.strip().lower()
    txt = unicodedata.normalize("NFKD", txt).encode("ASCII", "ignore").decode("utf-8")
    return txt

def carregar_regras(caminho_json):
    """Lê o arquivo JSON com as regras corrigidas e retorna o dicionário normalizado."""
    if not os.path.exists(caminho_json):
        raise FileNotFoundError(f"Arquivo de regras '{caminho_json}' não encontrado.")
    with open(caminho_json, "r", encoding="utf-8") as f:
        regras = json.load(f)
    # normaliza chaves
    regras_principais = regras.get("regras_nivel1", regras)
    regras_norm = {}
    for col, blocos in regras_principais.items():
        regras_norm[normalizar_texto(col)] = {}
        for valor, conteudo in blocos.items():
            regras_norm[normalizar_texto(col)][float(valor)] = conteudo
    return regras_norm

def carregar_excel_base(caminho_excel):
    """Abre o Excel e lê a primeira aba."""
    if not os.path.exists(caminho_excel):
        raise FileNotFoundError(f"Arquivo base '{caminho_excel}' não encontrado.")
    df = pd.read_excel(caminho_excel, sheet_name=0)
    df.columns = [c.strip() for c in df.columns]
    return df

def encontrar_linha_concurso(df, concurso):
    """Filtra a linha do concurso desejado."""
    colunas_validas = [c for c in df.columns if "concurso" in c.lower()]
    if not colunas_validas:
        raise ValueError("Não encontrei nenhuma coluna 'Concurso' no arquivo base.")
    col_concurso = colunas_validas[0]
    linha = df[df[col_concurso] == concurso]
    if linha.empty:
        raise ValueError(f"O concurso {concurso} não foi encontrado no arquivo.")
    return linha.iloc[0]

# ======================================================
# APLICADOR DE REGRAS
# ======================================================
def aplicar_regras_a_linha(linha, regras):
    """Aplica as regras do JSON e retorna os valores previstos das 6 colunas A1_RH*."""
    resultados = {}

    for coluna in COLUNAS_ALVO:
        coluna_key = normalizar_texto(coluna)
        if coluna_key not in regras:
            resultados[coluna] = None
            continue

        valores_coluna = regras[coluna_key]
        melhor_ajuste = None
        melhor_score = -1.0
        log_melhor = ""

        # percorre todas as variações possíveis
        for valor, conteudo in valores_coluna.items():
            condicoes = conteudo.get("condicoes", {})
            aderencia = 0.0
            peso_total = 0.0
            correspondencias = []

            for nome, dados in condicoes.items():
                nome_norm = normalizar_texto(nome)
                tipo = dados.get("tipo", "").lower()
                peso = 1.0

                # pesos especiais
                if "fasedalua" in nome_norm:
                    peso = 2.0
                elif "signosolar" in nome_norm:
                    peso = 1.5

                peso_total += peso

                if nome not in linha.index:
                    continue

                valor_linha = linha[nome]
                valor_linha_norm = normalizar_texto(valor_linha)

                if tipo == "categorico":
                    valores_possiveis = [normalizar_texto(v) for v in dados.get("valores", [])]
                    if valor_linha_norm in valores_possiveis:
                        aderencia += peso
                        correspondencias.append(f"{nome}={valor_linha} ✅")

                elif tipo == "numerico":
                    faixa = dados.get("faixa")
                    try:
                        valor_num = float(str(valor_linha).replace(",", "."))
                        if faixa and len(faixa) == 2 and faixa[0] <= valor_num <= faixa[1]:
                            aderencia += peso
                            correspondencias.append(f"{nome}={valor_num} ✅")
                    except:
                        continue

            if peso_total > 0:
                score = aderencia / peso_total
            else:
                score = 0

            if score > melhor_score:
                melhor_score = score
                melhor_ajuste = valor
                log_melhor = ", ".join(correspondencias[:6])

        resultados[coluna] = float(melhor_ajuste) if melhor_ajuste is not None else None
        print(f"  → {coluna}: {melhor_ajuste} (score={melhor_score:.3f}) [{log_melhor}]")

    return resultados

# ======================================================
# EXECUÇÃO PRINCIPAL
# ======================================================
if __name__ == "__main__":
    print("🔮 APLICADOR DE REGRAS NIVEL 1 — Pesos A1_RH0..A1_RH5")
    print("------------------------------------------------------")

    regras = carregar_regras(ARQUIVO_REGRAS)
    print(f"✅ Regras carregadas: {len(regras.keys())} colunas detectadas")

    df = carregar_excel_base(ARQUIVO_EXCEL)
    print(f"📘 Base carregada: {ARQUIVO_EXCEL}")
    print(f"➡️ Total de linhas: {len(df)}")

    concurso = int(input("\nDigite o número do concurso-alvo: ").strip())
    linha = encontrar_linha_concurso(df, concurso)
    print(f"\n🎯 Concurso {concurso} localizado. Aplicando regras...\n")

    resultados = aplicar_regras_a_linha(linha, regras)

    print("\n📊 RESULTADO FINAL — Valores calculados pelas regras:")
    for k, v in resultados.items():
        print(f"  {k}: {v}")
