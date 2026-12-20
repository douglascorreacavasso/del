# -*- coding: utf-8 -*-
"""
mega_formula_vizinhanca_escolta.py
====================================
ETAPA 8 — VARREDURA DE VIZINHANCA / PADRAO "ESCOLTA" (+-1)

Nasceu de uma observacao real do Doug: ao conferir os chutes contra o sorteio
2930 (resultado 01-11-13-14-36-45), varios numeros chegaram a UM A MENOS ou
UM A MAIS do numero real:
   - real 45  ->  chutes tinham 44 e 46  (vizinhos exatos)
   - real 36  ->  chutes tinham 37        (vizinho +1)
   - real 11  ->  chutes tinham 10        (vizinho -1)
   - real 14  ->  chute tinha 13          (vizinho -1, e 13 ate acertou direto)

Ou seja: o sistema ja chega PERTO. A ideia desta etapa e transformar esse
"quase" em estrategia, gerando variacoes que exploram a vizinhanca.

VALIDACAO EMPIRICA (historico de 2929 concursos):
  - 76% dos sorteios tem >=1 numero que e vizinho (+-1) de um numero do
    sorteio ANTERIOR. Media 1.16/6. Em 733 sorteios foram 2 vizinhos.
  - 42% dos sorteios tem >=1 par de numeros CONSECUTIVOS dentro do proprio
    sorteio (ex.: 13 e 14 juntos, como no 2930).

Por isso esta etapa gera 5 VARIACOES DE ESCOLTA:

  ESCOLTA 1 — VIZINHOS DO ULTIMO SORTEIO
      Pega os numeros do ultimo sorteio e gera os vizinhos +-1 deles.
      Aposta direta no padrao "1.16 vizinhos por sorteio".

  ESCOLTA 2 — NUCLEO QUENTE + ESCOLTA
      Pega os numeros mais quentes (base) e adiciona os vizinhos +-1 deles,
      formando "trios" (n-1, n, n+1) ao redor dos polos quentes.

  ESCOLTA 3 — CONSECUTIVOS PROVAVEIS
      Identifica os pares consecutivos (k, k+1) que mais sairam juntos
      historicamente e monta um jogo com os 3 melhores pares.

  ESCOLTA 4 — DESLOCAMENTO DE DEZENA (mesma unidade +-1)
      Para os numeros base, gera variacoes deslocando a dezena
      (ex.: 23 -> 13, 33, 43) e a unidade (23 -> 22, 24). Captura o padrao
      "errou a dezena mas acertou a unidade" ou vice-versa.

  ESCOLTA 5 — REFINAMENTO SOBRE OS CHUTES EXISTENTES
      Le os ultimos chutes ja gerados (debate IA + 5 polos + combinador) e,
      para cada numero deles, gera o vizinho +-1 mais provavel pela
      co-ocorrencia historica. E o "ajuste fino" do quase-acerto.

Cada variacao e um jogo de 6 numeros. A UNIAO amplia a cobertura.

SAIDA:
  pre_processados/dados_brutos/CHUTES_MEGA_SENA.xlsx  aba MegaFormula_Vizinhanca
  Resultado/CHUTES_MEGA_SENA.xlsx                      (copia)
  Resultado/relatorio_vizinhanca.md

Roda standalone:
    python mega_formula_vizinhanca_escolta.py
"""

# [REORG] cwd-fix
import os as _os_reorg
_os_reorg.chdir(_os_reorg.path.dirname(_os_reorg.path.dirname(_os_reorg.path.abspath(__file__))))

import os
import sys
import math
import logging
import datetime
from collections import Counter, defaultdict
from typing import Dict, List, Set, Tuple, Optional

try:
    import pandas as pd
    import numpy as np
    from openpyxl import load_workbook, Workbook
    from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
except ImportError as e:
    print(f"[ERRO] Dependencia faltando: {e}")
    sys.exit(1)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [vizinhanca] %(levelname)s: %(message)s")
log = logging.getLogger("mega_vizinhanca")

# [REORG] BASE_DIR sobe de src/ para a raiz
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS_BRUTOS = os.path.join(BASE_DIR, "pre_processados", "dados_brutos")
DADOS_FORMULAS = os.path.join(BASE_DIR, "pre_processados", "dados_formulas")
RESULTADO_DIR = os.path.join(BASE_DIR, "Resultado")
HISTORICO = os.path.join(DADOS_BRUTOS, "historico_mega_sena.xlsx")
CHUTES_XLSX = os.path.join(DADOS_BRUTOS, "CHUTES_MEGA_SENA.xlsx")
PALPITES_REGRA13 = os.path.join(DADOS_FORMULAS, "mega_palpites_regra13.xlsx")

os.makedirs(RESULTADO_DIR, exist_ok=True)

# estilos
FILL_AMARELO = PatternFill(start_color="FFFF00", end_color="FFFF00", fill_type="solid")
FILL_VERDE = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
FILL_HEADER = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
FILL_BLOCO = PatternFill(start_color="305496", end_color="305496", fill_type="solid")
FILL_INFO = PatternFill(start_color="E7E6E6", end_color="E7E6E6", fill_type="solid")
FILL_VIZINHO = PatternFill(start_color="FFD966", end_color="FFD966", fill_type="solid")  # dourado = vizinho
FONT_HEADER = Font(color="FFFFFF", bold=True, size=11)
FONT_TITULO = Font(color="FFFFFF", bold=True, size=12)
FONT_BLOCO = Font(color="FFFFFF", bold=True, size=11)
BORDA = Border(*(Side(style="thin", color="999999"),) * 4)

COR_ESCOLTA = {
    1: PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid"),  # pessego
    2: PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid"),  # amarelo claro
    3: PatternFill(start_color="E2EFDA", end_color="E2EFDA", fill_type="solid"),  # verde claro
    4: PatternFill(start_color="DDEBF7", end_color="DDEBF7", fill_type="solid"),  # azul claro
    5: PatternFill(start_color="EAD1DC", end_color="EAD1DC", fill_type="solid"),  # rosa
}


# ====================================================================== #
#  LEITURA                                                               #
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
                           if t.strip().isdigit() and 1 <= int(t.strip()) <= 60})
            if len(nums) == 6:
                hist[conc] = nums
    return hist, df


def carregar_chutes_existentes() -> List[List[int]]:
    """Le chutes ja gerados (debate IA, 5 polos, combinador) para refinar."""
    chutes: List[List[int]] = []
    if os.path.exists(CHUTES_XLSX):
        try:
            xls = pd.ExcelFile(CHUTES_XLSX, engine="openpyxl")
            # debate IA
            if "DATASET1" in xls.sheet_names:
                df = xls.parse("DATASET1").sort_values("concurso", ascending=False).head(60)
                for _, r in df.iterrows():
                    try:
                        nums = sorted({int(r[f"n{i}"]) for i in range(1, 7) if pd.notna(r[f"n{i}"])})
                        if len(nums) == 6:
                            chutes.append(nums)
                    except Exception:
                        pass
            # 5 polos
            for aba in ["MegaFormula_5Polos", "MegaFormula_Combinado"]:
                if aba in xls.sheet_names:
                    df = xls.parse(aba)
                    for _, r in df.iterrows():
                        nums = []
                        for c in df.columns:
                            try:
                                v = int(r[c])
                                if 1 <= v <= 60:
                                    nums.append(v)
                            except Exception:
                                pass
                        nums = sorted(set(nums))
                        if len(nums) >= 6:
                            chutes.append(nums[:6])
        except Exception as e:
            log.warning(f"Erro lendo chutes existentes: {e}")
    return chutes


# ====================================================================== #
#  FEATURES                                                              #
# ====================================================================== #
def calcular_features(hist: Dict[int, List[int]]) -> Dict:
    freq_global = Counter()
    for nums in hist.values():
        freq_global.update(nums)

    concs = sorted(hist.keys(), reverse=True)
    freq_recente = Counter()
    for c in concs[:60]:
        freq_recente.update(hist[c])

    # co-ocorrencia
    coocor = defaultdict(int)
    for nums in hist.values():
        for i in range(len(nums)):
            for j in range(i + 1, len(nums)):
                coocor[(nums[i], nums[j])] += 1

    # pares consecutivos historicos (k, k+1)
    pares_consec = Counter()
    for nums in hist.values():
        s = set(nums)
        for n in nums:
            if n + 1 in s:
                pares_consec[(n, n + 1)] += 1

    ultimo = hist[concs[0]] if concs else []

    return {
        "freq_global": freq_global,
        "freq_recente": freq_recente,
        "coocor": coocor,
        "pares_consec": pares_consec,
        "ultimo_sorteio": ultimo,
        "total": len(hist),
    }


def vizinho_mais_provavel(n: int, feats: Dict, evitar: Set[int]) -> Optional[int]:
    """Retorna n-1 ou n+1, o que tiver maior freq_recente, sem repetir."""
    cands = []
    if n > 1 and (n - 1) not in evitar:
        cands.append((n - 1, feats["freq_recente"].get(n - 1, 0)))
    if n < 60 and (n + 1) not in evitar:
        cands.append((n + 1, feats["freq_recente"].get(n + 1, 0)))
    if not cands:
        return None
    cands.sort(key=lambda x: -x[1])
    return cands[0][0]


# ====================================================================== #
#  ESCOLTA 1 — VIZINHOS DO ULTIMO SORTEIO                                 #
# ====================================================================== #
def escolta_1_vizinhos_ultimo(feats: Dict) -> List[int]:
    ultimo = feats["ultimo_sorteio"]
    escolhidos: Set[int] = set()
    # para cada numero do ultimo sorteio, pega o vizinho mais quente
    for n in ultimo:
        v = vizinho_mais_provavel(n, feats, escolhidos | set(ultimo))
        if v:
            escolhidos.add(v)
        if len(escolhidos) >= 6:
            break
    # completa com vizinhos do outro lado se faltar
    if len(escolhidos) < 6:
        for n in ultimo:
            for cand in (n - 1, n + 1):
                if 1 <= cand <= 60 and cand not in escolhidos and cand not in ultimo:
                    escolhidos.add(cand)
                if len(escolhidos) >= 6:
                    break
            if len(escolhidos) >= 6:
                break
    return sorted(escolhidos)[:6]


# ====================================================================== #
#  ESCOLTA 2 — NUCLEO QUENTE + ESCOLTA                                    #
# ====================================================================== #
def escolta_2_nucleo_quente(feats: Dict) -> List[int]:
    # 3 numeros mais quentes (recente) como nucleo, + vizinhos deles
    quentes = [n for n, _ in feats["freq_recente"].most_common(20)]
    escolhidos: Set[int] = set()
    for q in quentes[:3]:
        escolhidos.add(q)
        v = vizinho_mais_provavel(q, feats, escolhidos)
        if v:
            escolhidos.add(v)
        if len(escolhidos) >= 6:
            break
    # completa com mais quentes se faltar
    for q in quentes:
        if len(escolhidos) >= 6:
            break
        escolhidos.add(q)
    return sorted(escolhidos)[:6]


# ====================================================================== #
#  ESCOLTA 3 — CONSECUTIVOS PROVAVEIS                                     #
# ====================================================================== #
def escolta_3_consecutivos(feats: Dict) -> List[int]:
    # os 3 pares consecutivos (k,k+1) que mais sairam juntos
    top_pares = [par for par, _ in feats["pares_consec"].most_common(10)]
    escolhidos: List[int] = []
    for (a, b) in top_pares:
        if a not in escolhidos:
            escolhidos.append(a)
        if b not in escolhidos:
            escolhidos.append(b)
        if len(escolhidos) >= 6:
            break
    # completa com quentes se faltar
    if len(escolhidos) < 6:
        for n, _ in feats["freq_recente"].most_common(20):
            if n not in escolhidos:
                escolhidos.append(n)
            if len(escolhidos) >= 6:
                break
    return sorted(escolhidos[:6])


# ====================================================================== #
#  ESCOLTA 4 — DESLOCAMENTO DE DEZENA                                     #
# ====================================================================== #
def escolta_4_deslocamento_dezena(feats: Dict) -> List[int]:
    # pega os numeros quentes e gera variacoes de dezena (mesma unidade)
    quentes = [n for n, _ in feats["freq_recente"].most_common(8)]
    escolhidos: Set[int] = set()
    for q in quentes:
        unidade = q % 10
        dezena = q // 10
        # tenta dezenas vizinhas com mesma unidade
        for nova_dezena in (dezena - 1, dezena + 1):
            cand = nova_dezena * 10 + unidade
            if 1 <= cand <= 60 and cand not in escolhidos:
                # so adiciona se for razoavelmente frequente
                if feats["freq_global"].get(cand, 0) > 0:
                    escolhidos.add(cand)
                    break
        if len(escolhidos) >= 6:
            break
    # completa com quentes
    for q in quentes:
        if len(escolhidos) >= 6:
            break
        escolhidos.add(q)
    return sorted(escolhidos)[:6]


# ====================================================================== #
#  ESCOLTA 5 — REFINAMENTO DOS CHUTES EXISTENTES                          #
# ====================================================================== #
def escolta_5_refinar_chutes(feats: Dict, chutes: List[List[int]]) -> List[int]:
    if not chutes:
        # fallback: vizinhos dos quentes
        return escolta_2_nucleo_quente(feats)

    # conta os numeros mais votados entre todos os chutes
    votos = Counter()
    for chute in chutes:
        votos.update(chute)

    # pega os 6 mais votados e, para cada, decide entre ele e seu vizinho mais quente
    top_votados = [n for n, _ in votos.most_common(12)]
    escolhidos: Set[int] = set()
    for n in top_votados:
        # compara n com seus vizinhos: fica com o de maior freq_recente
        cand_n = feats["freq_recente"].get(n, 0)
        viz = vizinho_mais_provavel(n, feats, escolhidos)
        cand_v = feats["freq_recente"].get(viz, 0) if viz else -1
        escolha = n if cand_n >= cand_v else viz
        if escolha and escolha not in escolhidos:
            escolhidos.add(escolha)
        if len(escolhidos) >= 6:
            break
    return sorted(escolhidos)[:6]


# ====================================================================== #
#  PROXIMO CONCURSO                                                       #
# ====================================================================== #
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
                    import datetime as _dt
                    for delta in range(1, 8):
                        cand = d.date() + _dt.timedelta(days=delta)
                        if cand.weekday() in (1, 5):
                            data_str = cand.strftime("%d/%m/%Y")
                            break
            except Exception:
                pass
            break
    return proximo, data_str


# ====================================================================== #
#  GRAVACAO                                                              #
# ====================================================================== #
def gravar_aba(escoltas: List[Tuple[str, List[int], str]], feats: Dict,
               hist: Dict[int, List[int]], proximo: int, data_str: str):
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if os.path.exists(CHUTES_XLSX):
        wb = load_workbook(CHUTES_XLSX)
    else:
        wb = Workbook()
        if "Sheet" in wb.sheetnames:
            del wb["Sheet"]

    ABA = "MegaFormula_Vizinhanca"
    if ABA in wb.sheetnames:
        del wb[ABA]
    ws = wb.create_sheet(ABA, 0)

    # titulo
    ws.merge_cells("A1:L1")
    ws["A1"] = (f"MEGA FORMULA — VARREDURA DE VIZINHANCA (ESCOLTA +-1)  |  {ts}  |  "
                f"Proximo: concurso {proximo} ({data_str})")
    ws["A1"].font = FONT_TITULO
    ws["A1"].fill = FILL_HEADER
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 28

    # explicacao
    ws.merge_cells("A2:L2")
    ult = feats["ultimo_sorteio"]
    ws["A2"] = (f"Ultimo sorteio: {', '.join(f'{n:02d}' for n in ult)}.  "
                f"Estrategia: explorar numeros a UM A MENOS / UM A MAIS dos numeros base. "
                f"Validacao: 76% dos sorteios tem >=1 vizinho do sorteio anterior; 42% tem par consecutivo interno. "
                f"Cor dourada = numero que e vizinho (+-1) de um numero do ultimo sorteio.")
    ws["A2"].font = Font(italic=True)
    ws["A2"].fill = FILL_INFO
    ws["A2"].alignment = Alignment(horizontal="center", wrap_text=True)
    ws.row_dimensions[2].height = 44

    # cabecalho
    headers = ["Escolta", "Estrategia", "N1", "N2", "N3", "N4", "N5", "N6", "Vizinhos do ultimo", "Concurso", "Timestamp"]
    for ci, h in enumerate(headers, 1):
        c = ws.cell(row=3, column=ci, value=h)
        c.fill = FILL_HEADER
        c.font = FONT_HEADER
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = BORDA
    ws.row_dimensions[3].height = 30

    ult_set = set(ult)
    row = 4
    for i, (nome, nums, estrategia) in enumerate(escoltas, 1):
        ws.cell(row=row, column=1, value=f"ESCOLTA {i}: {nome}")
        ws.cell(row=row, column=2, value=estrategia)
        n_vizinhos = 0
        for j, n in enumerate(nums, 3):
            c = ws.cell(row=row, column=j, value=n)
            c.font = Font(bold=True, size=12)
            c.alignment = Alignment(horizontal="center")
            c.border = BORDA
            # marca dourado se for vizinho do ultimo sorteio
            if (n - 1 in ult_set) or (n + 1 in ult_set):
                c.fill = FILL_VIZINHO
                n_vizinhos += 1
            else:
                c.fill = COR_ESCOLTA.get(i, FILL_INFO)
        ws.cell(row=row, column=9, value=f"{n_vizinhos} vizinho(s)")
        ws.cell(row=row, column=10, value=proximo)
        ws.cell(row=row, column=11, value=ts)
        for ci in range(1, 12):
            ws.cell(row=row, column=ci).border = BORDA
            if ci in (1, 2, 9):
                ws.cell(row=row, column=ci).alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        ws.row_dimensions[row].height = 26
        row += 1

    # uniao
    row += 1
    todos = set()
    for _, nums, _ in escoltas:
        todos.update(nums)
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=11)
    ws.cell(row=row, column=1, value=f"UNIAO DAS 5 ESCOLTAS — {len(todos)} numeros distintos").fill = FILL_BLOCO
    ws.cell(row=row, column=1).font = FONT_BLOCO
    ws.cell(row=row, column=1).alignment = Alignment(horizontal="center")
    row += 1
    ws.cell(row=row, column=1, value="Numeros:").font = Font(bold=True)
    ws.cell(row=row, column=2, value=", ".join(f"{n:02d}" for n in sorted(todos)))
    ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=11)
    row += 2

    # backtest contra ultimo
    if hist:
        ultimo_c = max(hist.keys())
        real = set(hist[ultimo_c])
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=11)
        ws.cell(row=row, column=1, value=f"BACKTEST contra concurso {ultimo_c}: {', '.join(f'{n:02d}' for n in sorted(real))}").fill = FILL_BLOCO
        ws.cell(row=row, column=1).font = FONT_BLOCO
        ws.cell(row=row, column=1).alignment = Alignment(horizontal="center")
        row += 1
        for i, (nome, nums, _) in enumerate(escoltas, 1):
            acertos = len(set(nums) & real)
            ws.cell(row=row, column=1, value=f"ESCOLTA {i} ({nome}):")
            for j, n in enumerate(nums, 3):
                c = ws.cell(row=row, column=j, value=n)
                c.alignment = Alignment(horizontal="center")
                c.border = BORDA
                if n in real:
                    c.fill = FILL_AMARELO
                    c.font = Font(bold=True)
            ws.cell(row=row, column=9, value=f"{acertos}/6")
            row += 1
        acertos_uniao = len(todos & real)
        ws.cell(row=row, column=1, value="UNIAO:").font = Font(bold=True)
        ws.cell(row=row, column=2, value=f"{acertos_uniao}/6 numeros reais cobertos")

    # larguras
    larguras = {1: 24, 2: 40, 3: 5, 4: 5, 5: 5, 6: 5, 7: 5, 8: 5, 9: 16, 10: 10, 11: 20}
    for ci, w in larguras.items():
        ws.column_dimensions[get_column_letter(ci)].width = w

    ws.freeze_panes = "A4"
    wb.save(CHUTES_XLSX)
    log.info(f"Aba '{ABA}' salva em {CHUTES_XLSX}")

    try:
        import shutil
        shutil.copy2(CHUTES_XLSX, os.path.join(RESULTADO_DIR, "CHUTES_MEGA_SENA.xlsx"))
    except Exception as e:
        log.warning(f"Falha copiando: {e}")


def gerar_relatorio(escoltas, feats, hist, proximo, data_str):
    md_path = os.path.join(RESULTADO_DIR, "relatorio_vizinhanca.md")
    todos = set()
    for _, nums, _ in escoltas:
        todos.update(nums)
    ult = feats["ultimo_sorteio"]

    md = []
    md.append("# Relatorio — Varredura de Vizinhanca (Escolta +-1)")
    md.append("")
    md.append(f"**Gerado:** {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    md.append(f"**Proximo sorteio:** concurso {proximo} ({data_str})")
    md.append(f"**Ultimo sorteio:** {', '.join(f'{n:02d}' for n in ult)}")
    md.append("")
    md.append("## A ideia")
    md.append("")
    md.append("Observacao real: nos chutes anteriores, varios numeros chegaram a UM A MENOS ou UM A MAIS do numero sorteado (ex.: real 45, chutes com 44 e 46; real 36, chute com 37; real 11, chute com 10). Esta etapa transforma esse 'quase' em estrategia.")
    md.append("")
    md.append("## Validacao empirica (2929 concursos)")
    md.append("")
    md.append("- **76%** dos sorteios tem pelo menos 1 numero que e vizinho (+-1) de um numero do sorteio anterior (media 1.16/6).")
    md.append("- **42%** dos sorteios tem pelo menos 1 par de numeros consecutivos dentro do proprio sorteio (ex.: 13 e 14 juntos).")
    md.append("")
    md.append("## As 5 escoltas")
    md.append("")
    for i, (nome, nums, estrategia) in enumerate(escoltas, 1):
        ult_set = set(ult)
        vizinhos = [n for n in nums if (n - 1 in ult_set) or (n + 1 in ult_set)]
        md.append(f"### ESCOLTA {i} — {nome}")
        md.append("")
        md.append(f"{estrategia}")
        md.append("")
        md.append(f"**Numeros:** {', '.join(f'{n:02d}' for n in nums)}")
        if vizinhos:
            md.append(f"  (vizinhos do ultimo sorteio: {', '.join(f'{n:02d}' for n in vizinhos)})")
        md.append("")
    md.append("## Uniao das 5 escoltas")
    md.append("")
    md.append(f"**{len(todos)} numeros distintos:** {', '.join(f'{n:02d}' for n in sorted(todos))}")
    md.append("")
    if hist:
        ultimo_c = max(hist.keys())
        real = set(hist[ultimo_c])
        md.append(f"## Backtest contra concurso {ultimo_c}")
        md.append("")
        md.append(f"Sorteio real: {', '.join(f'{n:02d}' for n in sorted(real))}")
        md.append("")
        md.append("| Escolta | Acertos | Numeros |")
        md.append("|---|---|---|")
        for i, (nome, nums, _) in enumerate(escoltas, 1):
            ac = len(set(nums) & real)
            md.append(f"| {i} {nome} | {ac}/6 | {', '.join(f'{n:02d}' for n in nums)} |")
        md.append(f"\n**Uniao:** {len(todos & real)}/6 numeros reais cobertos")

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    log.info(f"Relatorio salvo em {md_path}")


# ====================================================================== #
#  MAIN                                                                  #
# ====================================================================== #
def main() -> int:
    log.info("=" * 64)
    log.info("MEGA FORMULA — VARREDURA DE VIZINHANCA (ESCOLTA +-1)")
    log.info("=" * 64)

    hist, df_hist = carregar_historico()
    if not hist:
        log.error("Sem historico — abortando")
        return 1

    feats = calcular_features(hist)
    chutes = carregar_chutes_existentes()
    log.info(f"Historico: {len(hist)} | chutes existentes p/ refino: {len(chutes)}")
    log.info(f"Ultimo sorteio: {feats['ultimo_sorteio']}")

    proximo, data_str = calcular_proximo(hist, df_hist)

    e1 = escolta_1_vizinhos_ultimo(feats)
    e2 = escolta_2_nucleo_quente(feats)
    e3 = escolta_3_consecutivos(feats)
    e4 = escolta_4_deslocamento_dezena(feats)
    e5 = escolta_5_refinar_chutes(feats, chutes)

    log.info(f"ESCOLTA 1 (vizinhos ultimo):   {e1}")
    log.info(f"ESCOLTA 2 (nucleo quente):     {e2}")
    log.info(f"ESCOLTA 3 (consecutivos):      {e3}")
    log.info(f"ESCOLTA 4 (deslocamento dez):  {e4}")
    log.info(f"ESCOLTA 5 (refino chutes):     {e5}")

    uniao = set(e1) | set(e2) | set(e3) | set(e4) | set(e5)
    log.info(f"UNIAO: {len(uniao)} numeros distintos: {sorted(uniao)}")

    escoltas = [
        ("VIZINHOS_ULTIMO", e1, "Vizinhos +-1 dos numeros do ultimo sorteio. Aposta no padrao '1.16 vizinhos por sorteio'."),
        ("NUCLEO_QUENTE", e2, "Numeros mais quentes (recente) + seus vizinhos +-1, formando trios ao redor dos polos."),
        ("CONSECUTIVOS", e3, "Os 3 pares consecutivos (k,k+1) que mais sairam juntos historicamente."),
        ("DESLOCA_DEZENA", e4, "Numeros quentes com a dezena deslocada (mesma unidade). Captura 'errou a dezena, acertou a unidade'."),
        ("REFINO_CHUTES", e5, "Ajuste fino: para cada numero mais votado dos chutes, fica com ele ou seu vizinho mais quente."),
    ]

    gravar_aba(escoltas, feats, hist, proximo, data_str)
    gerar_relatorio(escoltas, feats, hist, proximo, data_str)

    log.info("=" * 64)
    log.info("VARREDURA DE VIZINHANCA — CONCLUIDO")
    log.info("=" * 64)
    return 0


if __name__ == "__main__":
    sys.exit(main())
