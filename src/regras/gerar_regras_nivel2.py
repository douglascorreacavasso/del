import pandas as pd
import numpy as np
import json
import os
from datetime import datetime

# ======================================================
# CONFIGURAÇÕES GERAIS
# ======================================================
ARQUIVO_BASE = "Dados_mega_formulas/TESTES_AGRUPAMENTO.xlsx"
ABA = "Dados_Completos"
MIN_AMOSTRAS = 5
K_SIGMA = 1.0

DIRETORIO_SAIDA = os.path.dirname(ARQUIVO_BASE)
SAIDA_JSON = os.path.join(DIRETORIO_SAIDA, "regras_nivel2_auto.json")
SAIDA_CSV = os.path.join(DIRETORIO_SAIDA, "regras_nivel2_auto.csv")

# ======================================================
# VARIÁVEIS DE CONTEXTO (da linha anterior)
# ======================================================
VARIAVEIS_CONTEXTO = [
    "FaseDaLua", "IdadeDaLua", "DistanciaLua_km", "PercentualIluminado",
    "SignoSolar", "ElementoZodiacal", "DiaDaSemana", "Mes", "ΔDias",
    "Valor_Acumulado", "Valor_Arrecadado",
    "Concurso_Mod7", "Concurso_Mod14", "Concurso_Mod28",
    "ParidadeDoDia", "ParidadeDaSemana"
]

# ======================================================
# FUNÇÕES AUXILIARES
# ======================================================
def traduz_simbolico(var, media, desvio, moda=None):
    if var == "DistanciaLua_km":
        if media < 390000: return "perigeu (Lua próxima)"
        elif media > 405000: return "apogeu (Lua distante)"
        else: return "zona média (estável)"
    if var == "PercentualIluminado":
        if media > 90: return "Lua Cheia"
        elif media < 10: return "Lua Nova"
        elif 45 <= media <= 70: return "fase intermediária"
    if var == "ΔDias":
        if media < 4: return "intervalo curto"
        elif 4 <= media <= 6: return "intervalo médio"
        else: return "intervalo longo"
    if var == "Valor_Acumulado":
        return "alto" if media > 40000000 else "médio"
    if var == "Valor_Arrecadado":
        return "alto" if media > 40000000 else "baixo"
    if moda:
        return moda
    return "valor médio"

def calcular_peso_confiança(n):
    return round(min(1.0, n / 50), 2)

# ======================================================
# GERAÇÃO DAS REGRAS NÍVEL 2 (automático)
# ======================================================
def gerar_regras_nivel2_auto(df):
    todas_regras = {}
    colunas_RH = [c for c in df.columns if c.startswith("A1_RH")]

    for col in colunas_RH:
        print(f"🔍 Processando {col} ...")
        regras_coluna = {}
        valores_unicos = sorted(df[col].dropna().unique())

        for valor in valores_unicos:
            indices = df.index[df[col] == valor].tolist()
            if not indices:
                continue

            # Seleciona linha anterior (n-1) para cada ocorrência
            idx_ant = [i-1 for i in indices if i > 0]
            subset = df.loc[idx_ant].copy()
            if len(subset) < MIN_AMOSTRAS:
                continue

            perfil = {
                "n": len(subset),
                "peso_confiança": calcular_peso_confiança(len(subset)),
                "contexto_estatistico": {},
                "contexto_simbolico": {},
                "interpretacao": f"Contexto típico da linha anterior quando {col} = {valor}"
            }

            for var in VARIAVEIS_CONTEXTO:
                if var not in subset.columns:
                    continue
                serie = subset[var].dropna()
                if serie.empty:
                    continue

                if pd.api.types.is_numeric_dtype(serie):
                    media = serie.mean()
                    desvio = serie.std() or 1e-6
                    faixa = [round(media - K_SIGMA * desvio, 2),
                             round(media + K_SIGMA * desvio, 2)]
                    perfil["contexto_estatistico"][var] = {
                        "mean": round(media, 2),
                        "std": round(desvio, 2),
                        "faixa": faixa
                    }
                    perfil["contexto_simbolico"][var] = traduz_simbolico(var, media, desvio)
                else:
                    moda = serie.mode()
                    moda = moda[0] if not moda.empty else None
                    perfil["contexto_estatistico"][var] = {"mode": moda}
                    perfil["contexto_simbolico"][var] = traduz_simbolico(var, None, None, moda)

            regras_coluna[str(valor)] = perfil

        todas_regras[col] = regras_coluna

    return todas_regras


# ======================================================
# SALVAR RESULTADOS
# ======================================================
def salvar_resultados(regras):
    meta = {
        "gerado_em": datetime.now().isoformat(),
        "fonte": f"{ARQUIVO_BASE}::{ABA}",
        "descricao": "Regras automáticas Nível 2 (linha anterior → valor atual)"
    }
    output = {"meta": meta, **regras}

    if DIRETORIO_SAIDA and not os.path.exists(DIRETORIO_SAIDA):
        os.makedirs(DIRETORIO_SAIDA, exist_ok=True)

    # JSON completo
    with open(SAIDA_JSON, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    # CSV resumido
    linhas = []
    for col, valores in regras.items():
        for valor, regra in valores.items():
            simb = regra["contexto_simbolico"]
            linhas.append({
                "Coluna": col,
                "Valor": valor,
                "N": regra["n"],
                "Confiança": regra["peso_confiança"],
                "FaseDaLua": simb.get("FaseDaLua"),
                "DistanciaLua_km": simb.get("DistanciaLua_km"),
                "ΔDias": simb.get("ΔDias"),
                "SignoSolar": simb.get("SignoSolar"),
                "DiaDaSemana": simb.get("DiaDaSemana"),
                "Valor_Acumulado": simb.get("Valor_Acumulado"),
                "Interpretação": regra["interpretacao"]
            })
    pd.DataFrame(linhas).to_csv(SAIDA_CSV, index=False, encoding="utf-8-sig")

    print(f"\n✅ Regras Nível 2 automáticas salvas em:\n - {SAIDA_JSON}\n - {SAIDA_CSV}")


# ======================================================
# EXECUÇÃO PRINCIPAL
# ======================================================
def main():
    df = pd.read_excel(ARQUIVO_BASE, sheet_name=ABA)
    regras = gerar_regras_nivel2_auto(df)
    salvar_resultados(regras)


if __name__ == "__main__":
    main()
