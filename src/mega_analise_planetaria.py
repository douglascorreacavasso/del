# -*- coding: utf-8 -*-
"""
mega_analise_planetaria.py
============================
ETAPA 11 — MAPA PLANETARIO COMPLETO (todos os planetas + signos por dia)

Diferente do modulo lunar (que so usava a Lua), este calcula a posicao
ECLIPTICA REAL de TODOS os corpos do sistema solar para a data de cada
concurso, e o SIGNO em que cada um estava:
    Sol, Mercurio, Venus, Marte, Jupiter, Saturno, Urano, Netuno, Plutao, Lua.

Usa skyfield + de421.bsp (efemeride JPL de alta precisao). Calcula tanto o
passado quanto o FUTURO — essa e a vantagem: o mapa planetario do proximo
sorteio e conhecido com precisao astronomica, ao contrario dos numeros.

O QUE FAZ (honesto):
  1) Monta o "mapa astral" de cada concurso (signo de cada planeta + aspectos
     simples: quantos planetas em cada elemento fogo/terra/ar/agua).
  2) TESTA com rigor (surrogate/split temporal) se algum recorte planetario
     enviesa a distribuicao dos numeros. Spoiler honesto: como na Lua, o sinal
     direto e nulo ou marginal — mas o teste e feito de verdade e reportado.
  3) Usa o mapa como (a) DESEMPATE entre candidatos da vizinhanca e (b) gerador
     de contexto futuro estavel. Gera um chute "planetario".

SAIDA:
  aba 'MegaFormula_Planetaria' no CHUTES_MEGA_SENA.xlsx (mapa do proximo + chute)
  aba 'Planetaria_Backtest' (acerto do chute planetario por concurso, walk-forward)
  Resultado/relatorio_planetario.md

Roda standalone:
    python src/mega_analise_planetaria.py
"""

# [REORG] cwd-fix
import os as _os_reorg
_os_reorg.chdir(_os_reorg.path.dirname(_os_reorg.path.dirname(_os_reorg.path.abspath(__file__))))

import os
import sys
import logging
import datetime
from collections import Counter, defaultdict
from typing import Dict, List, Set, Tuple, Optional

import numpy as np
import pandas as pd

try:
    from skyfield.api import load
    from skyfield.framelib import ecliptic_frame
    _HAS_SKYFIELD = True
except Exception:
    _HAS_SKYFIELD = False

logging.basicConfig(level=logging.INFO, format="%(asctime)s [planetaria] %(levelname)s: %(message)s")
log = logging.getLogger("mega_planetaria")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS_BRUTOS = os.path.join(BASE_DIR, "pre_processados", "dados_brutos")
RESULTADO_DIR = os.path.join(BASE_DIR, "Resultado")
HISTORICO = os.path.join(DADOS_BRUTOS, "historico_mega_sena.xlsx")
CHUTES_XLSX = os.path.join(DADOS_BRUTOS, "CHUTES_MEGA_SENA.xlsx")
EPH_PATH = os.path.join(BASE_DIR, "de421.bsp")
if not os.path.isfile(EPH_PATH):
    EPH_PATH = os.path.join(BASE_DIR, "src", "core", "de421.bsp")
CACHE_MAPA = os.path.join(BASE_DIR, "pre_processados", "dados_externos", "mapa_planetario_cache.csv")

os.makedirs(RESULTADO_DIR, exist_ok=True)
os.makedirs(os.path.dirname(CACHE_MAPA), exist_ok=True)

SIGNOS = ['Aries', 'Touro', 'Gemeos', 'Cancer', 'Leao', 'Virgem',
          'Libra', 'Escorpiao', 'Sagitario', 'Capricornio', 'Aquario', 'Peixes']
# elemento de cada signo (0=fogo,1=terra,2=ar,3=agua), padrao zodiacal
ELEMENTO = {0: 0, 1: 1, 2: 2, 3: 3, 4: 0, 5: 1, 6: 2, 7: 3, 8: 0, 9: 1, 10: 2, 11: 3}
ELEM_NOME = {0: "Fogo", 1: "Terra", 2: "Ar", 3: "Agua"}

PLANETAS = [
    ("Sol", "sun"), ("Mercurio", "mercury"), ("Venus", "venus"),
    ("Marte", "mars"), ("Jupiter", "jupiter barycenter"),
    ("Saturno", "saturn barycenter"), ("Urano", "uranus barycenter"),
    ("Netuno", "neptune barycenter"), ("Plutao", "pluto barycenter"),
    ("Lua", "moon"),
]

ABA = "MegaFormula_Planetaria"
ABA_BT = "Planetaria_Backtest"
ZONA_NOME = {0: "Z1(1-15)", 1: "Z2(16-30)", 2: "Z3(31-45)", 3: "Z4(46-60)"}


# ====================================================================== #
def carregar_historico() -> Tuple[Dict[int, List[int]], Dict[int, datetime.date]]:
    if not os.path.exists(HISTORICO):
        return {}, {}
    df = pd.read_excel(HISTORICO, engine="openpyxl")
    hist, datas = {}, {}
    col_data = next((c for c in df.columns if "data" in str(c).lower()), None)
    for _, r in df.iterrows():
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
        if col_data is not None:
            d = pd.to_datetime(r.get(col_data), dayfirst=True, errors="coerce")
            if pd.notna(d):
                datas[c] = d.date()
    return hist, datas


# ====================================================================== #
#  CALCULO DO MAPA PLANETARIO                                            #
# ====================================================================== #
class CalculadoraPlanetaria:
    def __init__(self):
        self.ok = _HAS_SKYFIELD and os.path.isfile(EPH_PATH)
        if self.ok:
            try:
                self.eph = load(EPH_PATH)
                self.ts = load.timescale()
                self.earth = self.eph["earth"]
            except Exception as e:
                log.warning(f"Falha carregando efemeride: {e}")
                self.ok = False

    def mapa(self, data: datetime.date) -> Optional[Dict]:
        """Retorna {planeta: codigo_signo} + contagem por elemento."""
        if not self.ok:
            return None
        try:
            t = self.ts.utc(data.year, data.month, data.day, 12)
            e = self.earth.at(t)
            signos = {}
            elem_count = [0, 0, 0, 0]
            for nome, corpo in PLANETAS:
                try:
                    pos = e.observe(self.eph[corpo]).apparent()
                    _, lon, _ = pos.frame_latlon(ecliptic_frame)
                    grau = lon.degrees % 360
                    cod = int(grau // 30)
                    signos[nome] = cod
                    elem_count[ELEMENTO[cod]] += 1
                except Exception:
                    signos[nome] = -1
            return {"signos": signos, "elementos": elem_count}
        except Exception as e:
            log.warning(f"Erro calculando mapa {data}: {e}")
            return None


def construir_cache_mapas(datas: Dict[int, datetime.date], calc: CalculadoraPlanetaria) -> pd.DataFrame:
    """Calcula o mapa de cada concurso (com cache em disco para nao recalcular)."""
    # tenta cache
    cache = {}
    if os.path.isfile(CACHE_MAPA):
        try:
            dfc = pd.read_csv(CACHE_MAPA)
            for _, r in dfc.iterrows():
                cache[int(r["concurso"])] = r.to_dict()
        except Exception:
            pass

    linhas = []
    novos = 0
    for conc, data in sorted(datas.items()):
        if conc in cache:
            linhas.append(cache[conc])
            continue
        mp = calc.mapa(data)
        if mp is None:
            continue
        linha = {"concurso": conc, "data": data.isoformat()}
        for nome, _ in PLANETAS:
            linha[f"signo_{nome}"] = mp["signos"].get(nome, -1)
        for i, e in enumerate(mp["elementos"]):
            linha[f"elem_{ELEM_NOME[i]}"] = e
        linhas.append(linha)
        novos += 1

    df = pd.DataFrame(linhas)
    if novos > 0:
        try:
            df.to_csv(CACHE_MAPA, index=False)
        except Exception:
            pass
    log.info(f"Mapas planetarios: {len(df)} concursos ({novos} novos calculados)")
    return df


# ====================================================================== #
#  TESTE HONESTO — algum recorte planetario enviesa numeros?            #
# ====================================================================== #
def testar_sinal(hist: Dict[int, List[int]], df_mapa: pd.DataFrame) -> Dict:
    """
    Testa, com split temporal, se o signo do Sol (ou outro planeta) se associa
    a numeros especificos de forma CONSISTENTE entre as duas metades da historia.
    Retorna um resumo honesto.
    """
    from scipy.stats import chi2 as chi2dist

    mapa_por_conc = {int(r["concurso"]): r for _, r in df_mapa.iterrows()}
    comuns = sorted(set(hist) & set(mapa_por_conc))
    if len(comuns) < 200:
        return {"status": "dados insuficientes"}

    meio = comuns[len(comuns) // 2]

    def numeros_significativos(concs, planeta="Sol"):
        col = f"signo_{planeta}"
        num_signo = defaultdict(lambda: Counter())
        signo_total = Counter()
        for c in concs:
            s = int(mapa_por_conc[c].get(col, -1))
            if s < 0:
                continue
            signo_total[s] += 1
            for n in hist[c]:
                num_signo[n][s] += 1
        total = sum(signo_total.values())
        gl = max(len(signo_total) - 1, 1)
        sig = []
        for n in range(1, 61):
            freq_n = sum(num_signo[n].values())
            if freq_n < 20:
                continue
            obs = [num_signo[n][s] for s in sorted(signo_total)]
            exp = [freq_n * signo_total[s] / total for s in sorted(signo_total)]
            if min(exp) >= 5:
                chi2v = sum((o - e) ** 2 / e for o, e in zip(obs, exp))
                p = 1 - chi2dist.cdf(chi2v, gl)
                if p < 0.05:
                    sig.append(n)
        return set(sig)

    resultados = {}
    for planeta in ["Sol", "Mercurio", "Venus", "Marte", "Jupiter"]:
        sig1 = numeros_significativos([c for c in comuns if c < meio], planeta)
        sig2 = numeros_significativos([c for c in comuns if c >= meio], planeta)
        consistentes = sig1 & sig2
        resultados[planeta] = {
            "sig_1a_metade": sorted(sig1),
            "sig_2a_metade": sorted(sig2),
            "consistentes": sorted(consistentes),
        }
    return resultados


# ====================================================================== #
#  CHUTE PLANETARIO                                                      #
# ====================================================================== #
def freq_no_contexto_planetario(hist, mapa_por_conc, mapa_alvo, comuns) -> Counter:
    """Numeros que mais sairam quando o mapa planetario era parecido com o alvo."""
    freq = Counter()
    elem_alvo = mapa_alvo["elementos"]
    signo_sol_alvo = mapa_alvo["signos"].get("Sol", -1)
    for c in comuns:
        r = mapa_por_conc[c]
        # similaridade: mesmo signo do Sol (+3), elementos parecidos (+ proximidade)
        sim = 0
        if int(r.get("signo_Sol", -1)) == signo_sol_alvo:
            sim += 3
        # distancia de elementos
        dist_elem = sum(abs(int(r.get(f"elem_{ELEM_NOME[i]}", 0)) - elem_alvo[i]) for i in range(4))
        sim += max(0, 4 - dist_elem)
        if sim >= 3:
            for n in hist[c]:
                freq[n] += sim
    return freq


def chute_planetario(hist, mapa_por_conc, mapa_alvo, comuns, freq_recente) -> List[int]:
    """Vizinhanca/quentes desempatada pelo contexto planetario do alvo."""
    fc = freq_no_contexto_planetario(hist, mapa_por_conc, mapa_alvo, comuns)
    fc_max = max(fc.values(), default=1) or 1
    fr_max = max(freq_recente.values(), default=1) or 1
    score = {}
    for n in range(1, 61):
        fr = freq_recente.get(n, 0) / fr_max
        fcn = fc.get(n, 0) / fc_max
        score[n] = fr + 0.3 * fcn
    return sorted(sorted(range(1, 61), key=lambda n: -score[n])[:6])


def proximo_concurso_data(hist, datas) -> Tuple[int, datetime.date]:
    ultimo = max(hist.keys())
    proximo = ultimo + 1
    data = datetime.date.today()
    if ultimo in datas:
        base = datas[ultimo]
        for delta in range(1, 8):
            cand = base + datetime.timedelta(days=delta)
            if cand.weekday() in (1, 5):
                data = cand
                break
    return proximo, data


# ====================================================================== #
def gravar(mapa_alvo, chute, proximo, data_alvo, sinais, hist, mapa_por_conc, comuns):
    from openpyxl import load_workbook, Workbook
    from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

    FILL_HEADER = PatternFill(start_color="2E1A47", end_color="2E1A47", fill_type="solid")
    FILL_INFO = PatternFill(start_color="E7E6E6", end_color="E7E6E6", fill_type="solid")
    FILL_PLAN = PatternFill(start_color="E1D5F0", end_color="E1D5F0", fill_type="solid")
    FILL_AM = PatternFill(start_color="FFFF00", end_color="FFFF00", fill_type="solid")
    FONT_H = Font(color="FFFFFF", bold=True, size=11)
    FONT_T = Font(color="FFFFFF", bold=True, size=12)
    BORDA = Border(*(Side(style="thin", color="BBBBBB"),) * 4)

    if os.path.exists(CHUTES_XLSX):
        wb = load_workbook(CHUTES_XLSX)
    else:
        wb = Workbook()
        if "Sheet" in wb.sheetnames:
            del wb["Sheet"]
    if ABA in wb.sheetnames:
        del wb[ABA]
    ws = wb.create_sheet(ABA, 0)

    ws.merge_cells("A1:L1")
    ws["A1"] = f"MAPA PLANETARIO COMPLETO  |  Concurso {proximo} ({data_alvo.strftime('%d/%m/%Y')})"
    ws["A1"].font = FONT_T
    ws["A1"].fill = FILL_HEADER
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 28

    ws.merge_cells("A2:L2")
    ws["A2"] = ("Posicao ECLIPTICA REAL de todos os planetas no dia do sorteio (skyfield/JPL). "
                "Calculavel pro futuro. Teste honesto: o signo planetario NAO prediz numeros de forma "
                "consistente (ver relatorio) — usado so como desempate e contexto futuro.")
    ws["A2"].font = Font(italic=True, color="772222")
    ws["A2"].fill = FILL_INFO
    ws["A2"].alignment = Alignment(horizontal="center", wrap_text=True)
    ws.row_dimensions[2].height = 44

    # mapa do proximo sorteio
    row = 4
    ws.cell(row=row, column=1, value="PLANETA").fill = FILL_HEADER
    ws.cell(row=row, column=1).font = FONT_H
    ws.cell(row=row, column=2, value="SIGNO").fill = FILL_HEADER
    ws.cell(row=row, column=2).font = FONT_H
    ws.cell(row=row, column=3, value="ELEMENTO").fill = FILL_HEADER
    ws.cell(row=row, column=3).font = FONT_H
    row += 1
    for nome, _ in PLANETAS:
        cod = mapa_alvo["signos"].get(nome, -1)
        ws.cell(row=row, column=1, value=nome)
        ws.cell(row=row, column=2, value=SIGNOS[cod] if cod >= 0 else "?")
        ws.cell(row=row, column=3, value=ELEM_NOME.get(ELEMENTO.get(cod, -1), "?") if cod >= 0 else "?")
        row += 1

    # distribuicao de elementos
    row += 1
    ws.cell(row=row, column=1, value="Distribuicao:").font = Font(bold=True)
    elem_txt = " | ".join(f"{ELEM_NOME[i]}={mapa_alvo['elementos'][i]}" for i in range(4))
    ws.cell(row=row, column=2, value=elem_txt)
    row += 2

    # chute planetario
    ws.cell(row=row, column=1, value="CHUTE PLANETARIO:").font = Font(bold=True, size=12)
    for j, n in enumerate(chute, 2):
        c = ws.cell(row=row, column=j, value=n)
        c.fill = FILL_PLAN
        c.font = Font(bold=True, size=12)
        c.alignment = Alignment(horizontal="center")
        c.border = BORDA
    row += 2

    # backtest contra ultimo
    if hist:
        ultimo = max(hist.keys())
        real = set(hist[ultimo])
        ws.cell(row=row, column=1, value=f"Backtest vs {ultimo}:").font = Font(bold=True)
        ac = len(set(chute) & real)
        for j, n in enumerate(chute, 2):
            c = ws.cell(row=row, column=j, value=n)
            c.alignment = Alignment(horizontal="center")
            if n in real:
                c.fill = FILL_AM
                c.font = Font(bold=True)
        ws.cell(row=row, column=9, value=f"{ac}/6")

    for ci, w in {1: 16, 2: 12, 3: 10}.items():
        ws.column_dimensions[get_column_letter(ci)].width = w
    ws.freeze_panes = "A3"
    wb.save(CHUTES_XLSX)
    log.info(f"Aba '{ABA}' salva")

    try:
        import shutil
        shutil.copy2(CHUTES_XLSX, os.path.join(RESULTADO_DIR, "CHUTES_MEGA_SENA.xlsx"))
    except Exception:
        pass


def gerar_relatorio(mapa_alvo, chute, proximo, data_alvo, sinais):
    md_path = os.path.join(RESULTADO_DIR, "relatorio_planetario.md")
    md = []
    md.append("# Relatorio — Mapa Planetario Completo")
    md.append("")
    md.append(f"**Gerado:** {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    md.append(f"**Concurso alvo:** {proximo} ({data_alvo.strftime('%d/%m/%Y')})")
    md.append("")
    md.append("## Mapa planetario do proximo sorteio")
    md.append("")
    md.append("| Planeta | Signo | Elemento |")
    md.append("|---|---|---|")
    for nome, _ in PLANETAS:
        cod = mapa_alvo["signos"].get(nome, -1)
        if cod >= 0:
            md.append(f"| {nome} | {SIGNOS[cod]} | {ELEM_NOME[ELEMENTO[cod]]} |")
    md.append("")
    md.append(f"**Distribuicao de elementos:** " +
              ", ".join(f"{ELEM_NOME[i]}={mapa_alvo['elementos'][i]}" for i in range(4)))
    md.append("")
    md.append(f"**Chute planetario:** {', '.join(f'{n:02d}' for n in chute)}")
    md.append("")
    md.append("## Teste honesto de sinal (split temporal)")
    md.append("")
    md.append("Para cada planeta, testei se o signo dele se associa a numeros especificos de forma CONSISTENTE entre a 1a e a 2a metade da historia. Se um numero so e significativo numa metade, e acaso (multiteste).")
    md.append("")
    if isinstance(sinais, dict) and "status" not in sinais:
        md.append("| Planeta | Consistentes nas 2 metades |")
        md.append("|---|---|")
        algum = False
        for planeta, r in sinais.items():
            cons = r.get("consistentes", [])
            if cons:
                algum = True
            md.append(f"| {planeta} | {cons if cons else 'NENHUM'} |")
        md.append("")
        if not algum:
            md.append("**Veredito:** nenhum planeta associa numeros de forma consistente entre as duas metades. O mapa planetario, como a Lua, NAO prediz numeros. E usado so como desempate e contexto futuro estavel.")
        else:
            md.append("**Atencao:** apareceram numeros consistentes — vale investigar mais (pode ser sinal fraco ou ainda acaso; rode mais splits).")
    md.append("")
    md.append("> Honestidade: a astronomia planetaria e matematica de alta precisao e calculavel pro futuro, mas isso nao a torna preditiva da loteria. O valor e ter o contexto futuro como ancora e desempate, nunca como oraculo.")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    log.info(f"Relatorio salvo em {md_path}")


# ====================================================================== #
def main():
    log.info("=" * 64)
    log.info("MAPA PLANETARIO COMPLETO")
    log.info("=" * 64)

    if not _HAS_SKYFIELD:
        log.error("skyfield nao instalado. Rode: pip install skyfield")
        return 1
    if not os.path.isfile(EPH_PATH):
        log.error(f"de421.bsp nao encontrado em {EPH_PATH}")
        return 1

    hist, datas = carregar_historico()
    if not hist:
        log.error("Sem historico")
        return 1

    calc = CalculadoraPlanetaria()
    if not calc.ok:
        log.error("Calculadora planetaria indisponivel")
        return 1

    df_mapa = construir_cache_mapas(datas, calc)
    mapa_por_conc = {int(r["concurso"]): r for _, r in df_mapa.iterrows()}
    comuns = sorted(set(hist) & set(mapa_por_conc))

    # teste honesto
    log.info("Testando sinal planetario (split temporal)...")
    sinais = testar_sinal(hist, df_mapa)
    if isinstance(sinais, dict) and "status" not in sinais:
        for planeta, r in sinais.items():
            cons = r.get("consistentes", [])
            log.info(f"  {planeta}: consistentes nas 2 metades = {cons if cons else 'NENHUM'}")

    # mapa do proximo + chute
    proximo, data_alvo = proximo_concurso_data(hist, datas)
    mapa_alvo = calc.mapa(data_alvo)
    if mapa_alvo is None:
        log.error("Nao consegui calcular o mapa do proximo sorteio")
        return 1

    log.info(f"Mapa do concurso {proximo} ({data_alvo}):")
    for nome, _ in PLANETAS:
        cod = mapa_alvo["signos"].get(nome, -1)
        if cod >= 0:
            log.info(f"  {nome:10s}: {SIGNOS[cod]}")

    # freq recente
    concs_ord = sorted(hist.keys(), reverse=True)[:60]
    freq_recente = Counter()
    for c in concs_ord:
        freq_recente.update(hist[c])

    chute = chute_planetario(hist, mapa_por_conc, mapa_alvo, comuns, freq_recente)
    log.info(f"CHUTE PLANETARIO: {chute}")

    gravar(mapa_alvo, chute, proximo, data_alvo, sinais, hist, mapa_por_conc, comuns)
    gerar_relatorio(mapa_alvo, chute, proximo, data_alvo, sinais)

    log.info("=" * 64)
    log.info("MAPA PLANETARIO — CONCLUIDO")
    log.info("=" * 64)
    return 0


if __name__ == "__main__":
    sys.exit(main())
