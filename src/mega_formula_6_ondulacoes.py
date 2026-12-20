# -*- coding: utf-8 -*-
"""
mega_formula_6_ondulacoes.py
====================================
ETAPA 10 — "ONDULACOES": SUPERPOSICAO DE ONDAS / CAMPO DE INTERFERENCIA

Origem da ideia (conversa registrada com o Doug), tomada ao pe da letra:

  "Cada concurso gera uma onda. Todas as ondas se somam. Voce obtem um campo
  de interferencia (matematica classica de superposicao). Depois a esfera
  anda sobre esse campo. O interessante nao e onde ela termina, e medir:
  energia acumulada, gradiente, curvatura, estabilidade."

Implementacao literal:

  - O eixo de numeros (1..60) e o dominio da onda.
  - Cada concurso, no momento em que "acontece" (processado em ordem
    cronologica), emite um pacote de onda (wavelet) centrado em cada um dos
    seus 6 numeros: envelope gaussiano (localiza a onda perto do numero) *
    cosseno (a oscilacao em si). Todos os 6 numeros de um mesmo concurso
    compartilham a mesma fase (nasceram no mesmo instante).
  - A fase global gira lentamente a cada concurso (relogio da simulacao),
    entao concursos diferentes "carimbam" o campo com orientacoes de onda
    diferentes -- e quando se somam, interferem construtiva ou
    destrutivamente, exatamente como o pedido descreve.
  - As ondas se ACUMULAM (superposicao). Para evitar crescimento sem limite
    ao longo de quase 3000 concursos, aplicamos um fator de memoria (0.995
    por passo) -- fisicamente equivalente a uma onda real perdendo energia
    aos poucos, mas ainda assim dominado por soma/superposicao, nao por
    "esquecimento" abrupto.

  A cada concurso, ANTES de somar a onda daquele concurso, medimos o campo
  ACUMULADO ATE ALI (ou seja: o campo so com informacao do passado) e
  registramos:
      - energia acumulada         = soma de F(x)^2 no dominio
      - gradiente medio           = media de |dF/dx|
      - curvatura media           = media de |d2F/dx2|
      - estabilidade              = correlacao entre o campo atual e o
                                     campo do concurso anterior (1 = campo
                                     nao mudou de forma; 0/negativo = mudou
                                     muito)
      - pico principal (numero e amplitude) e vale principal (numero e
        amplitude)
      - se o PICO do campo (calculado so com o passado) caiu em um dos
        numeros realmente sorteados NAQUELE concurso -- este e o teste
        preditivo honesto: o campo, usando so informacao anterior, "acertou"
        o proximo sorteio mais do que o acaso (6/60 = 10%) preveria?

  Isso e salvo para TODOS OS CONCURSOS numa aba historica, e depois
  comparado/analisado numa aba-resumo com a previsao final (campo apos
  todo o historico) para o proximo concurso.

SAIDAS (no mesmo arquivo CHUTES_MEGA_SENA.xlsx, dados_brutos e Resultado):
  Aba "MegaFormula_Ondulacoes"           -> resumo, chute final, backtest,
                                             validacao preditiva
  Aba "MegaFrm_Ondulacoes_Historico" -> uma linha por concurso (todos os
                                             ~2900+ concursos) com as
                                             metricas do campo
  Resultado/relatorio_ondulacoes.md      -> relatorio em markdown

Roda standalone:
    python mega_formula_6_ondulacoes.py
"""

# [REORG] cwd-fix
import os as _os_reorg
_os_reorg.chdir(_os_reorg.path.dirname(_os_reorg.path.abspath(__file__)))

import os
import sys
import math
import logging
import datetime
from collections import Counter
from typing import Dict, List, Tuple, Optional

try:
    import pandas as pd
    import numpy as np
    from openpyxl import load_workbook, Workbook
    from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
except ImportError as e:
    print(f"[ERRO] Dependencia faltando: {e}")
    sys.exit(1)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [ondulacoes] %(levelname)s: %(message)s")
log = logging.getLogger("mega_ondulacoes")

# ====================================================================== #
#  CAMINHOS
# ====================================================================== #
_HERE = os.path.dirname(os.path.abspath(__file__))
if os.path.basename(_HERE) == "src":
    BASE_DIR = os.path.dirname(_HERE)
else:
    BASE_DIR = _HERE
    if not os.path.isdir(os.path.join(BASE_DIR, "src")) and \
       os.path.isdir(os.path.join(BASE_DIR, "Machine_Learning_2")):
        BASE_DIR = os.path.join(BASE_DIR, "Machine_Learning_2")

DADOS_BRUTOS = os.path.join(BASE_DIR, "pre_processados", "dados_brutos")
RESULTADO_DIR = os.path.join(BASE_DIR, "Resultado")
HISTORICO = os.path.join(DADOS_BRUTOS, "historico_mega_sena.xlsx")
CHUTES_XLSX = os.path.join(DADOS_BRUTOS, "CHUTES_MEGA_SENA.xlsx")

os.makedirs(RESULTADO_DIR, exist_ok=True)
os.makedirs(DADOS_BRUTOS, exist_ok=True)

# ====================================================================== #
#  ESTILOS
# ====================================================================== #
FILL_AMARELO = PatternFill(start_color="FFFF00", end_color="FFFF00", fill_type="solid")
FILL_VERDE = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
FILL_HEADER = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
FILL_BLOCO = PatternFill(start_color="305496", end_color="305496", fill_type="solid")
FILL_INFO = PatternFill(start_color="E7E6E6", end_color="E7E6E6", fill_type="solid")
FONT_HEADER = Font(color="FFFFFF", bold=True, size=11)
FONT_TITULO = Font(color="FFFFFF", bold=True, size=12)
FONT_BLOCO = Font(color="FFFFFF", bold=True, size=11)
BORDA = Border(*(Side(style="thin", color="999999"),) * 4)

N_MIN, N_MAX = 1, 60
X = np.arange(N_MIN, N_MAX + 1, dtype=np.float64)  # dominio: os 60 numeros

SIGMA = 4.0                       # largura do envelope de cada wavelet
WAVELENGTH = 8.0                  # comprimento de onda (em "numeros")
K_WAVE = 2 * np.pi / WAVELENGTH   # numero de onda
OMEGA = 0.06                      # incremento de fase global por concurso
MEMORIA = 0.995                   # fator de decaimento por passo (superposicao com memoria finita)


# ====================================================================== #
#  LEITURA DO HISTORICO
# ====================================================================== #
def carregar_historico() -> Tuple[Dict[int, List[int]], pd.DataFrame]:
    if not os.path.exists(HISTORICO):
        return {}, pd.DataFrame()
    df = pd.read_excel(HISTORICO, engine="openpyxl")
    hist: Dict[int, List[int]] = {}
    for _, r in df.iterrows():
        try:
            conc = int(r["Concurso"])
        except Exception:
            continue
        ns = r.get("Números Sorteados", "")
        if isinstance(ns, str):
            nums = sorted({int(t.strip()) for t in ns.replace(";", ",").split(",")
                           if t.strip().isdigit() and N_MIN <= int(t.strip()) <= N_MAX})
            if len(nums) == 6:
                hist[conc] = nums
    return hist, df


def calcular_proximo(hist: Dict[int, List[int]], df_hist: pd.DataFrame) -> Tuple[int, str]:
    if not hist:
        return 1, "?"
    ultimo = max(hist.keys())
    proximo = ultimo + 1
    data_str = "?"
    for col in df_hist.columns:
        if "data" in str(col).lower():
            try:
                row = df_hist.sort_values("Concurso", ascending=False).iloc[0]
                d = pd.to_datetime(row[col], dayfirst=True, errors="coerce")
                if pd.notna(d):
                    for delta in range(1, 8):
                        cand = d.date() + datetime.timedelta(days=delta)
                        if cand.weekday() in (1, 5):
                            data_str = cand.strftime("%d/%m/%Y")
                            break
            except Exception:
                pass
            break
    return proximo, data_str


def mapa_datas(df_hist: pd.DataFrame) -> Dict[int, str]:
    datas = {}
    col_data = None
    for c in df_hist.columns:
        if "data" in str(c).lower():
            col_data = c
            break
    if col_data is None:
        return datas
    for _, r in df_hist.iterrows():
        try:
            conc = int(r["Concurso"])
        except Exception:
            continue
        d = pd.to_datetime(r[col_data], dayfirst=True, errors="coerce")
        datas[conc] = d.strftime("%d/%m/%Y") if pd.notna(d) else ""
    return datas


# ====================================================================== #
#  ONDA / WAVELET
# ====================================================================== #
def wavelet(centro: float, fase: float) -> np.ndarray:
    """Pacote de onda localizado em `centro`, com fase `fase`."""
    envelope = np.exp(-((X - centro) ** 2) / (2 * SIGMA ** 2))
    return envelope * np.cos(K_WAVE * (X - centro) + fase)


def pick_picos(campo: np.ndarray, k: int = 6, min_dist: int = 2) -> List[int]:
    """Seleciona os k numeros de maior amplitude, espacando-os para nao
    pegar so o mesmo pico varias vezes (crista larga)."""
    ordem = np.argsort(-campo)  # indices do maior para o menor valor
    escolhidos: List[int] = []
    for idx in ordem:
        n = int(X[idx])
        if all(abs(n - e) >= min_dist for e in escolhidos):
            escolhidos.append(n)
        if len(escolhidos) >= k:
            break
    if len(escolhidos) < k:
        for idx in ordem:
            n = int(X[idx])
            if n not in escolhidos:
                escolhidos.append(n)
            if len(escolhidos) >= k:
                break
    return sorted(escolhidos[:k])


def pick_vales(campo: np.ndarray, k: int = 6, min_dist: int = 2) -> List[int]:
    return pick_picos(-campo, k=k, min_dist=min_dist)


# ====================================================================== #
#  SIMULACAO: PERCORRE TODO O HISTORICO, CONCURSO A CONCURSO
# ====================================================================== #
def simular_campo_ondulatorio(hist: Dict[int, List[int]], datas: Dict[int, str]) -> Tuple[List[dict], np.ndarray]:
    concs = sorted(hist.keys())  # cronologico: mais antigo primeiro
    campo = np.zeros_like(X)
    campo_anterior = np.zeros_like(X)
    linhas: List[dict] = []
    acertos_preditivos = 0
    total_testado = 0

    for t, c in enumerate(concs):
        reais = hist[c]

        # --- medicao PREDITIVA: pico do campo so com o PASSADO, antes de
        # somar a onda deste concurso ---
        pico_prev_idx = int(np.argmax(campo)) if t > 0 else None
        pico_prev_num = int(X[pico_prev_idx]) if pico_prev_idx is not None else None
        previu_acerto = bool(pico_prev_num is not None and pico_prev_num in reais)
        if t > 0:
            total_testado += 1
            if previu_acerto:
                acertos_preditivos += 1

        # --- metricas do campo ACUMULADO ATE AQUI (antes deste concurso) ---
        grad = np.gradient(campo, X)
        curv = np.gradient(grad, X)
        energia = float(np.sum(campo ** 2))
        gradiente_medio = float(np.mean(np.abs(grad)))
        curvatura_media = float(np.mean(np.abs(curv)))

        if t == 0:
            estabilidade = 0.0
        else:
            std_a, std_b = np.std(campo), np.std(campo_anterior)
            if std_a < 1e-12 and std_b < 1e-12:
                estabilidade = 1.0
            elif std_a < 1e-12 or std_b < 1e-12:
                estabilidade = 0.0
            else:
                estabilidade = float(np.corrcoef(campo, campo_anterior)[0, 1])

        pico_idx = int(np.argmax(campo))
        vale_idx = int(np.argmin(campo))
        pico_num, pico_val = int(X[pico_idx]), float(campo[pico_idx])
        vale_num, vale_val = int(X[vale_idx]), float(campo[vale_idx])

        linhas.append({
            "Concurso": c,
            "Data": datas.get(c, ""),
            "Numeros_Sorteados": ", ".join(f"{n:02d}" for n in reais),
            "Pico_Previsto_Antes": pico_prev_num if pico_prev_num is not None else "",
            "Pico_Previu_Acerto": "SIM" if previu_acerto else ("NAO" if t > 0 else ""),
            "Energia_Acumulada": round(energia, 4),
            "Gradiente_Medio": round(gradiente_medio, 5),
            "Curvatura_Media": round(curvatura_media, 5),
            "Estabilidade": round(estabilidade, 4),
            "Pico_Numero": pico_num,
            "Pico_Amplitude": round(pico_val, 4),
            "Vale_Numero": vale_num,
            "Vale_Amplitude": round(vale_val, 4),
        })

        # --- agora sim: soma a onda DESTE concurso no campo (memoria) ---
        campo_anterior = campo.copy()
        fase_global = t * OMEGA
        campo = MEMORIA * campo
        for n0 in reais:
            campo = campo + wavelet(float(n0), fase_global)

    taxa_preditiva = (acertos_preditivos / total_testado) if total_testado else 0.0
    log.info(f"Teste preditivo (pico do passado bate no proximo sorteio): "
             f"{acertos_preditivos}/{total_testado} = {taxa_preditiva*100:.2f}% "
             f"(acaso ~= {6/60*100:.1f}%)")

    return linhas, campo


# ====================================================================== #
#  GRAVACAO — ABA HISTORICA (todas as linhas)
# ====================================================================== #
def gravar_aba_historico(linhas: List[dict]):
    if os.path.exists(CHUTES_XLSX):
        wb = load_workbook(CHUTES_XLSX)
    else:
        wb = Workbook()
        if "Sheet" in wb.sheetnames:
            del wb["Sheet"]

    ABA = "MegaFrm_Ondulacoes_Historico"
    if ABA in wb.sheetnames:
        del wb[ABA]
    ws = wb.create_sheet(ABA)

    colunas = ["Concurso", "Data", "Numeros_Sorteados", "Pico_Previsto_Antes", "Pico_Previu_Acerto",
               "Energia_Acumulada", "Gradiente_Medio", "Curvatura_Media", "Estabilidade",
               "Pico_Numero", "Pico_Amplitude", "Vale_Numero", "Vale_Amplitude"]
    ws.append(colunas)
    for ci in range(1, len(colunas) + 1):
        c = ws.cell(row=1, column=ci)
        c.fill = FILL_HEADER
        c.font = FONT_HEADER
        c.alignment = Alignment(horizontal="center")

    for linha in linhas:
        ws.append([linha[col] for col in colunas])

    larguras = {1: 10, 2: 12, 3: 26, 4: 16, 5: 14, 6: 16, 7: 15, 8: 14, 9: 12, 10: 11, 11: 13, 12: 11, 13: 13}
    for ci, w in larguras.items():
        ws.column_dimensions[get_column_letter(ci)].width = w
    ws.freeze_panes = "A2"

    wb.save(CHUTES_XLSX)
    log.info(f"Aba '{ABA}' salva com {len(linhas)} linhas (todos os concursos).")
    return wb


# ====================================================================== #
#  GRAVACAO — ABA RESUMO / PREDITIVA
# ====================================================================== #
def gravar_aba_resumo(hist: Dict[int, List[int]], linhas: List[dict], campo_final: np.ndarray,
                       proximo: int, data_str: str):
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if os.path.exists(CHUTES_XLSX):
        wb = load_workbook(CHUTES_XLSX)
    else:
        wb = Workbook()
        if "Sheet" in wb.sheetnames:
            del wb["Sheet"]

    ABA = "MegaFormula_Ondulacoes"
    if ABA in wb.sheetnames:
        del wb[ABA]
    ws = wb.create_sheet(ABA, 0)  # insere como primeira aba (resumo primeiro)

    total_testado = sum(1 for l in linhas if l["Pico_Previu_Acerto"] in ("SIM", "NAO"))
    acertos = sum(1 for l in linhas if l["Pico_Previu_Acerto"] == "SIM")
    taxa = acertos / total_testado if total_testado else 0.0
    baseline = 6 / 60

    energias = [l["Energia_Acumulada"] for l in linhas]
    estabilidades = [l["Estabilidade"] for l in linhas if l["Estabilidade"] != 0.0]
    tendencia_energia = "crescente" if len(energias) > 50 and energias[-1] > energias[-50] else "estavel/decrescente"
    estab_media_recente = float(np.mean(estabilidades[-100:])) if len(estabilidades) >= 10 else 0.0

    chute_pico = pick_picos(campo_final, k=6)
    chute_vale = pick_vales(campo_final, k=6)

    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=8)
    ws["A1"] = f"MEGA FORMULA — ONDULACOES (superposicao de ondas / interferencia)  |  {ts}  |  Proximo: {data_str}  |  Concurso {proximo}"
    ws["A1"].fill = FILL_HEADER
    ws["A1"].font = FONT_TITULO
    ws["A1"].alignment = Alignment(horizontal="center")

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=8)
    ws["A2"] = ("Cada concurso emite um pacote de onda (envelope gaussiano x cosseno) centrado nos seus "
                "6 numeros; as ondas se somam com memoria (fator 0.995/passo) formando um campo de "
                "interferencia sobre o eixo 1..60. Metricas medidas a cada concurso: energia acumulada, "
                "gradiente, curvatura e estabilidade do campo. Tabela completa (todos os concursos) na "
                "aba MegaFrm_Ondulacoes_Historico.")
    ws["A2"].font = Font(italic=True)

    ws.merge_cells(start_row=3, start_column=1, end_row=3, end_column=8)
    ws["A3"] = (f"VALIDACAO PREDITIVA: o pico do campo, calculado usando SO informacao anterior a cada "
                f"concurso, coincidiu com um numero realmente sorteado em {acertos}/{total_testado} "
                f"concursos = {taxa*100:.2f}% (acaso puro esperaria ~{baseline*100:.1f}%).")
    ws["A3"].font = Font(italic=True, color="555555")
    ws["A3"].fill = FILL_VERDE if taxa > baseline * 1.1 else FILL_INFO

    ws.merge_cells(start_row=4, start_column=1, end_row=4, end_column=8)
    ws["A4"] = (f"Energia acumulada do campo: tendencia recente {tendencia_energia} "
                f"(ultimo valor {energias[-1]:.2f}). Estabilidade media (ultimos 100 concursos): "
                f"{estab_media_recente:.3f} (1 = campo praticamente nao mudou de forma entre concursos "
                f"consecutivos; perto de 0 ou negativo = forma mudando/oscilando bastante).")
    ws["A4"].font = Font(italic=True, color="555555")

    row = 6
    headers = ["Aposta", "Descricao", "N1", "N2", "N3", "N4", "N5", "N6"]
    for col_i, h in enumerate(headers, 1):
        c = ws.cell(row=row, column=col_i, value=h)
        c.fill = FILL_HEADER
        c.font = FONT_HEADER
        c.alignment = Alignment(horizontal="center")
    row += 1

    ws.cell(row=row, column=1, value="CHUTE PICO (crista)")
    ws.cell(row=row, column=2, value="Numeros nos 6 maiores picos do campo final (interferencia construtiva).")
    for j, n in enumerate(chute_pico, 3):
        c = ws.cell(row=row, column=j, value=n)
        c.font = Font(bold=True, size=12)
        c.fill = FILL_VERDE
        c.alignment = Alignment(horizontal="center")
    row += 1

    ws.cell(row=row, column=1, value="CHUTE VALE (contraste)")
    ws.cell(row=row, column=2, value="Numeros nos 6 maiores vales do campo final (interferencia destrutiva) — zona oposta, para contraste/cobertura.")
    for j, n in enumerate(chute_vale, 3):
        c = ws.cell(row=row, column=j, value=n)
        c.font = Font(bold=True, size=12)
        c.fill = FILL_INFO
        c.alignment = Alignment(horizontal="center")
    row += 2

    uniao = sorted(set(chute_pico) | set(chute_vale))
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=8)
    ws.cell(row=row, column=1, value=f"UNIAO PICO+VALE — {len(uniao)} numeros distintos").fill = FILL_BLOCO
    ws.cell(row=row, column=1).font = FONT_BLOCO
    row += 1
    ws.cell(row=row, column=1, value="Numeros:").font = Font(bold=True)
    ws.cell(row=row, column=2, value=", ".join(f"{n:02d}" for n in uniao))
    ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=8)
    row += 2

    if hist:
        ultimo_c = max(hist.keys())
        real = set(hist[ultimo_c])
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=8)
        ws.cell(row=row, column=1,
                value=f"BACKTEST contra concurso {ultimo_c}: {', '.join(f'{n:02d}' for n in sorted(real))}").fill = FILL_BLOCO
        ws.cell(row=row, column=1).font = FONT_BLOCO
        row += 1
        for nome, nums in (("CHUTE PICO", chute_pico), ("CHUTE VALE", chute_vale)):
            ac = len(set(nums) & real)
            ws.cell(row=row, column=1, value=nome)
            for j, n in enumerate(nums, 3):
                c = ws.cell(row=row, column=j, value=n)
                c.alignment = Alignment(horizontal="center")
                if n in real:
                    c.fill = FILL_AMARELO
                    c.font = Font(bold=True)
            ws.cell(row=row, column=2, value=f"{ac}/6 acertos")
            row += 1

    for ci in range(1, 9):
        ws.column_dimensions[get_column_letter(ci)].width = 16 if ci != 2 else 46
    ws.column_dimensions["A"].width = 22

    wb.save(CHUTES_XLSX)
    log.info(f"Aba '{ABA}' (resumo) salva em {CHUTES_XLSX}")

    try:
        import shutil
        shutil.copy2(CHUTES_XLSX, os.path.join(RESULTADO_DIR, "CHUTES_MEGA_SENA.xlsx"))
        log.info(f"Copia atualizada em {os.path.join(RESULTADO_DIR, 'CHUTES_MEGA_SENA.xlsx')}")
    except Exception as e:
        log.warning(f"Falha copiando para Resultado/: {e}")

    return chute_pico, chute_vale, taxa, baseline


# ====================================================================== #
#  RELATORIO MARKDOWN
# ====================================================================== #
def gerar_relatorio(hist, chute_pico, chute_vale, taxa, baseline, proximo, data_str,
                     tendencia_energia, estab_media_recente):
    md_path = os.path.join(RESULTADO_DIR, "relatorio_ondulacoes.md")
    md = []
    md.append("# Relatorio — Ondulacoes (superposicao de ondas / campo de interferencia)")
    md.append("")
    md.append(f"**Gerado:** {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    md.append(f"**Proximo sorteio:** concurso {proximo} ({data_str})")
    md.append("")
    md.append("## A ideia, implementada literalmente")
    md.append("")
    md.append("Cada concurso emite uma onda (wavelet localizado, envelope gaussiano x cosseno) nos seus "
               "6 numeros. As ondas se somam ao longo do historico (superposicao classica), formando um "
               "campo de interferencia sobre o eixo 1..60. Em vez de perguntar onde uma particula 'termina', "
               "medimos a cada concurso: energia acumulada, gradiente medio, curvatura media e estabilidade "
               "(correlacao entre a forma do campo em concursos consecutivos).")
    md.append("")
    md.append("## Validacao preditiva (o teste honesto)")
    md.append("")
    md.append(f"Para cada concurso, olhamos o PICO do campo usando SO os concursos anteriores (sem "
               f"trapacear vendo o resultado atual) e checamos se esse pico caiu em um numero realmente "
               f"sorteado naquele concurso.")
    md.append("")
    md.append(f"- Taxa de acerto do pico previsto: **{taxa*100:.2f}%**")
    md.append(f"- Taxa esperada so por acaso (6 de 60 numeros): ~{baseline*100:.1f}%")
    if taxa > baseline * 1.1:
        md.append("- A taxa observada ficou acima do acaso, o que sugere que o campo acumulado carrega "
                   "algum sinal persistente -- mas isso nao implica poder preditivo pratico (a diferenca "
                   "pode ser pequena e sensivel aos parametros de onda escolhidos).")
    else:
        md.append("- A taxa observada ficou proxima (ou abaixo) do acaso -- nao ha evidencia de que o "
                   "pico do campo anteveja o proximo sorteio melhor que aleatorio.")
    md.append("")
    md.append("## Estado atual do campo")
    md.append("")
    md.append(f"- Tendencia recente da energia acumulada: **{tendencia_energia}**")
    md.append(f"- Estabilidade media (ultimos 100 concursos): **{estab_media_recente:.3f}** "
               f"(1 = forma do campo praticamente constante entre concursos; valores baixos/negativos "
               f"indicam campo mudando de forma com frequencia)")
    md.append("")
    md.append("## Chutes finais (campo apos todo o historico)")
    md.append("")
    md.append(f"- **CHUTE PICO** (cristas de interferencia construtiva): {', '.join(f'{n:02d}' for n in chute_pico)}")
    md.append(f"- **CHUTE VALE** (vales de interferencia destrutiva, contraste/cobertura): "
               f"{', '.join(f'{n:02d}' for n in chute_vale)}")
    md.append("")
    md.append("## Observacao importante")
    md.append("")
    md.append("A tabela completa com as metricas de TODOS os concursos historicos esta na aba "
               "`MegaFrm_Ondulacoes_Historico` do arquivo CHUTES_MEGA_SENA.xlsx. Como nos demais "
               "metodos desta pasta, isto e uma ferramenta de exploracao de padroes -- nao uma garantia "
               "sobre o proximo sorteio.")

    if hist:
        ultimo_c = max(hist.keys())
        real = set(hist[ultimo_c])
        md.append("")
        md.append(f"## Backtest contra concurso {ultimo_c}")
        md.append("")
        md.append(f"Sorteio real: {', '.join(f'{n:02d}' for n in sorted(real))}")
        md.append("")
        md.append("| Aposta | Acertos | Numeros |")
        md.append("|---|---|---|")
        for nome, nums in (("CHUTE PICO", chute_pico), ("CHUTE VALE", chute_vale)):
            ac = len(set(nums) & real)
            md.append(f"| {nome} | {ac}/6 | {', '.join(f'{n:02d}' for n in nums)} |")

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    log.info(f"Relatorio salvo em {md_path}")


# ====================================================================== #
#  MAIN
# ====================================================================== #
def main() -> int:
    log.info("=" * 64)
    log.info("MEGA FORMULA — ETAPA 6: ONDULACOES (CAMPO DE INTERFERENCIA)")
    log.info("=" * 64)

    hist, df_hist = carregar_historico()
    if not hist:
        log.error(f"Sem historico em {HISTORICO} — abortando")
        return 1

    datas = mapa_datas(df_hist)
    log.info(f"Historico: {len(hist)} concursos — simulando campo ondulatorio concurso a concurso...")

    linhas, campo_final = simular_campo_ondulatorio(hist, datas)

    proximo, data_str = calcular_proximo(hist, df_hist)

    gravar_aba_historico(linhas)
    chute_pico, chute_vale, taxa, baseline = gravar_aba_resumo(hist, linhas, campo_final, proximo, data_str)

    energias = [l["Energia_Acumulada"] for l in linhas]
    estabilidades = [l["Estabilidade"] for l in linhas if l["Estabilidade"] != 0.0]
    tendencia_energia = "crescente" if len(energias) > 50 and energias[-1] > energias[-50] else "estavel/decrescente"
    estab_media_recente = float(np.mean(estabilidades[-100:])) if len(estabilidades) >= 10 else 0.0

    gerar_relatorio(hist, chute_pico, chute_vale, taxa, baseline, proximo, data_str,
                     tendencia_energia, estab_media_recente)

    log.info(f"CHUTE PICO: {chute_pico}")
    log.info(f"CHUTE VALE: {chute_vale}")
    log.info("=" * 64)
    log.info("ONDULACOES — CONCLUIDO")
    log.info("=" * 64)
    return 0


if __name__ == "__main__":
    sys.exit(main())
