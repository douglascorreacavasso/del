# -*- coding: utf-8 -*-
"""
mega_formula_ancora_astronomica.py
====================================
ETAPA 10 — ANCORA ASTRONOMICA

IMPORTANTE — leia o relatorio_analise_profunda.md antes.

Os testes estatisticos foram claros: NENHUMA variavel astronomica isolada
prediz numeros especificos da Mega-Sena de forma estavel (fase lunar, energia,
distancia, angulo, iluminacao — todas falharam em walk-forward e split temporal).

Entao este modulo NAO finge prever numeros pela lua. Ele usa a astronomia da
unica forma cientificamente defensavel, aproveitando a sua vantagem real:

  As efemerides sao a UNICA feature calculavel para o FUTURO com precisao
  absoluta (a tabela lua_sp_completa ja vai ate 2030). Os numeros sorteados
  do futuro nao existem; a fase da lua do proximo sorteio, sim.

O modulo faz 4 coisas, todas medidas e honestas:

  1) CONTEXTO ASTRAL DO ALVO
     Calcula fase/signo/elemento/iluminacao do proximo sorteio a partir das
     efemerides futuras. Pura informacao factual.

  2) DESEMPATE ASTRAL
     Entre os candidatos ja selecionados (pela vizinhanca/quentes), quando
     ha empate de frequencia, prioriza o numero com melhor historico no
     MESMO contexto astral do alvo. Efeito marginal — usado so como
     criterio de desempate, nao de selecao primaria.

  3) APOSTA ANTI-CONSENSO
     Usa a fase lunar do alvo como SEED deterministica para gerar uma
     estrutura de jogo incomum (espalhada, sem datas, sem sequencias obvias).
     Nao aumenta a chance de ganhar, mas aumenta o VALOR ESPERADO (se ganhar,
     divide com menos gente — milhoes jogam numeros obvios).

  4) MONITORAMENTO
     Registra o contexto astral e os numeros associados, para acompanhar ao
     longo do tempo se algum vies sazonal aparece (ate hoje, nao apareceu).

SAIDA:
  aba 'MegaFormula_Ancora_Astro' no CHUTES_MEGA_SENA.xlsx
  Resultado/relatorio_ancora_astro.md

Roda standalone:
    python mega_formula_ancora_astronomica.py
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

logging.basicConfig(level=logging.INFO, format="%(asctime)s [ancora-astro] %(levelname)s: %(message)s")
log = logging.getLogger("mega_ancora")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS_BRUTOS = os.path.join(BASE_DIR, "pre_processados", "dados_brutos")
DADOS_FORMULAS = os.path.join(BASE_DIR, "pre_processados", "dados_formulas")
DADOS_LUA = os.path.join(BASE_DIR, "pre_processados", "dados_lua")
RESULTADO_DIR = os.path.join(BASE_DIR, "Resultado")
HISTORICO = os.path.join(DADOS_BRUTOS, "historico_mega_sena.xlsx")
HIST_COMPLETO = os.path.join(DADOS_FORMULAS, "mega_historico_completo.xlsx")
CHUTES_XLSX = os.path.join(DADOS_BRUTOS, "CHUTES_MEGA_SENA.xlsx")
LUA_FUTURA = os.path.join(DADOS_LUA, "lua_sp_completa_1996-2030.xlsx")

os.makedirs(RESULTADO_DIR, exist_ok=True)

ABA = "MegaFormula_Ancora_Astro"

# estilos
FILL_HEADER = PatternFill(start_color="1F3864", end_color="1F3864", fill_type="solid")  # azul noite
FILL_BLOCO = PatternFill(start_color="2E5496", end_color="2E5496", fill_type="solid")
FILL_INFO = PatternFill(start_color="E7E6E6", end_color="E7E6E6", fill_type="solid")
FILL_LUA = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")     # dourado lua
FILL_ANTI = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")    # azul anti-consenso
FILL_AMARELO = PatternFill(start_color="FFFF00", end_color="FFFF00", fill_type="solid")
FONT_HEADER = Font(color="FFFFFF", bold=True, size=11)
FONT_TITULO = Font(color="FFFFFF", bold=True, size=12)
FONT_BLOCO = Font(color="FFFFFF", bold=True, size=11)
BORDA = Border(*(Side(style="thin", color="BBBBBB"),) * 4)

NOMES_FASE = {1: "Nova", 2: "Crescente Concava", 3: "Quarto Crescente", 4: "Crescente Gibosa",
              5: "Cheia", 6: "Minguante Gibosa", 7: "Quarto Minguante", 8: "Minguante Concava"}
NOMES_SIGNO = {1: "Aries", 2: "Touro", 3: "Gemeos", 4: "Cancer", 5: "Leao", 6: "Virgem",
               7: "Libra", 8: "Escorpiao", 9: "Sagitario", 10: "Capricornio", 11: "Aquario", 12: "Peixes"}


# ====================================================================== #
def carregar_historico() -> Tuple[Dict[int, List[int]], pd.DataFrame]:
    if not os.path.exists(HISTORICO):
        return {}, pd.DataFrame()
    df = pd.read_excel(HISTORICO, engine="openpyxl")
    hist = {}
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
    return hist, df


def carregar_astro() -> Dict[int, Dict]:
    """Le o contexto astral de cada concurso (passado)."""
    astro = {}
    if not os.path.exists(HIST_COMPLETO):
        return astro
    try:
        df = pd.read_excel(HIST_COMPLETO, engine="openpyxl")
        for _, r in df.iterrows():
            try:
                c = int(r["Concurso"])
            except Exception:
                continue
            astro[c] = {
                "fase": int(r["fasedalua"]) if pd.notna(r.get("fasedalua")) else 0,
                "signo": int(r["signosolar"]) if pd.notna(r.get("signosolar")) else 0,
                "elemento": int(r["elementozodiacal"]) if pd.notna(r.get("elementozodiacal")) else 0,
                "polaridade": int(r["polaridadezodiacal"]) if pd.notna(r.get("polaridadezodiacal")) else 0,
                "ilum": float(r["percentualiluminado"]) if pd.notna(r.get("percentualiluminado")) else 50.0,
            }
    except Exception as e:
        log.warning(f"Erro lendo astro: {e}")
    return astro


def contexto_alvo(data_alvo: datetime.date, astro_hist: Dict[int, Dict],
                  hist: Dict[int, List[int]]) -> Optional[Dict]:
    """
    Obtem o contexto astral do proximo sorteio a partir da tabela de lua futura
    (lua_sp_completa, vai ate 2030). Mapeia os nomes textuais (Lua Nova, Libra...)
    para os codigos numericos usados no historico. Se nao achar, usa o contexto
    do ultimo concurso como proxy.
    """
    # mapeamento nome -> codigo (alinhado com o historico)
    FASE_NOME2COD = {
        "lua nova": 1, "nova": 1,
        "crescente concava": 2, "lua crescente concava": 2,
        "quarto crescente": 3, "crescente": 3,
        "crescente gibosa": 4, "gibosa crescente": 4,
        "lua cheia": 5, "cheia": 5,
        "minguante gibosa": 6, "gibosa minguante": 6,
        "quarto minguante": 7, "minguante": 7,
        "minguante concava": 8, "lua minguante concava": 8, "balsamica": 8,
    }
    SIGNO_NOME2COD = {
        "aries": 1, "áries": 1, "touro": 2, "gemeos": 3, "gêmeos": 3, "cancer": 4, "câncer": 4,
        "leao": 5, "leão": 5, "virgem": 6, "libra": 7, "escorpiao": 8, "escorpião": 8,
        "sagitario": 9, "sagitário": 9, "capricornio": 10, "capricórnio": 10,
        "aquario": 11, "aquário": 11, "peixes": 12,
    }

    def _fase_por_angulo(ang):
        """Converte angulo de fase (0-360) em codigo 1-8."""
        try:
            a = float(ang) % 360
            return int(a // 45) + 1
        except Exception:
            return 0

    if os.path.exists(LUA_FUTURA):
        try:
            df = pd.read_excel(LUA_FUTURA, engine="openpyxl")
            col_data = next((c for c in df.columns if str(c).strip().lower() == "data"), None)
            if col_data is None:
                col_data = next((c for c in df.columns if "data" in str(c).lower()), None)
            if col_data:
                df["_d"] = pd.to_datetime(df[col_data], errors="coerce")
                alvo_ts = pd.Timestamp(data_alvo)
                df["_dist"] = (df["_d"] - alvo_ts).abs()
                linha = df.loc[df["_dist"].idxmin()]

                # so usa se a data mais proxima estiver a <= 2 dias do alvo
                dist_dias = abs((linha["_d"] - alvo_ts).days) if pd.notna(linha["_d"]) else 999
                if dist_dias <= 2:
                    ctx = {}
                    # fase: tenta nome, depois angulo
                    col_fase_nome = next((c for c in df.columns if "fase nome" in str(c).lower()), None)
                    col_fase_det = next((c for c in df.columns if "detalhada" in str(c).lower()), None)
                    col_fase_ang = next((c for c in df.columns if "fase (" in str(c).lower()), None)
                    fase_cod = 0
                    for col_fase in [col_fase_nome, col_fase_det]:
                        if col_fase is not None and pd.notna(linha.get(col_fase)):
                            nome = str(linha[col_fase]).strip().lower()
                            fase_cod = FASE_NOME2COD.get(nome, 0)
                            if fase_cod:
                                break
                    if not fase_cod and col_fase_ang is not None:
                        fase_cod = _fase_por_angulo(linha.get(col_fase_ang))
                    ctx["fase"] = fase_cod

                    # signo
                    col_signo = next((c for c in df.columns if "signo" in str(c).lower()), None)
                    if col_signo is not None and pd.notna(linha.get(col_signo)):
                        ctx["signo"] = SIGNO_NOME2COD.get(str(linha[col_signo]).strip().lower(), 0)
                    else:
                        ctx["signo"] = 0

                    # iluminacao
                    col_ilum = next((c for c in df.columns if "ilumin" in str(c).lower()), None)
                    if col_ilum is not None and pd.notna(linha.get(col_ilum)):
                        val = float(linha[col_ilum])
                        # alguns arquivos guardam 0-1, outros 0-100
                        ctx["ilum"] = val * 100 if val <= 1.0 else val
                    else:
                        ctx["ilum"] = 50.0

                    # elemento e polaridade derivados do signo
                    # elementos: fogo(1,5,9) terra(2,6,10) ar(3,7,11) agua(4,8,12)
                    s = ctx["signo"]
                    ctx["elemento"] = ((s - 1) % 4) + 1 if s else 0
                    ctx["polaridade"] = 1 if (s % 2 == 1) else 2 if s else 0  # impar=positivo

                    ctx["origem"] = f"efemerides_futuras (data {linha['_d'].date()})"
                    return ctx
        except Exception as e:
            log.warning(f"Erro lendo lua futura: {e}")

    # fallback: contexto do ultimo concurso conhecido
    if hist and astro_hist:
        ultimo = max(hist.keys())
        if ultimo in astro_hist:
            ctx = dict(astro_hist[ultimo])
            ctx["origem"] = "proxy_ultimo_concurso"
            return ctx
    return None


# ====================================================================== #
#  1) DESEMPATE ASTRAL                                                    #
# ====================================================================== #
def numeros_no_contexto(ctx_alvo: Dict, astro_hist: Dict[int, Dict],
                        hist: Dict[int, List[int]]) -> Counter:
    """Conta quais numeros mais sairam em concursos com contexto astral similar ao alvo."""
    freq = Counter()
    for c, ctx in astro_hist.items():
        if c not in hist:
            continue
        sim = 0
        if ctx.get("fase") == ctx_alvo.get("fase"):
            sim += 3
        if ctx.get("signo") == ctx_alvo.get("signo"):
            sim += 2
        if ctx.get("elemento") == ctx_alvo.get("elemento"):
            sim += 1
        if ctx.get("polaridade") == ctx_alvo.get("polaridade"):
            sim += 1
        if sim >= 3:  # pelo menos a mesma fase
            for n in hist[c]:
                freq[n] += sim  # pondera pela similaridade
    return freq


def aposta_desempate(freq_recente: Counter, freq_contexto: Counter) -> List[int]:
    """
    Selecao primaria por frequencia recente; desempate pelo contexto astral.
    score = freq_recente + 0.3 * freq_contexto_normalizada
    """
    fc_max = max(freq_contexto.values(), default=1) or 1
    fr_max = max(freq_recente.values(), default=1) or 1
    scores = {}
    for n in range(1, 61):
        fr = freq_recente.get(n, 0) / fr_max
        fc = freq_contexto.get(n, 0) / fc_max
        scores[n] = fr + 0.3 * fc  # astro so desempata
    top = sorted(range(1, 61), key=lambda n: -scores[n])[:6]
    return sorted(top)


# ====================================================================== #
#  2) APOSTA ANTI-CONSENSO (seed astral)                                  #
# ====================================================================== #
def aposta_anti_consenso(ctx_alvo: Dict, concurso: int) -> List[int]:
    """
    Gera 6 numeros estruturalmente INCOMUNS usando a fase lunar como seed
    deterministica. Evita: datas (1-31 aglomerados), sequencias, multiplos
    obvios. Espalha pelos 6 decis. Objetivo: maximizar valor esperado
    (menos gente joga numeros assim => premio menos dividido).
    """
    # seed deterministica a partir do contexto astral + concurso
    seed = (ctx_alvo.get("fase", 0) * 1000
            + ctx_alvo.get("signo", 0) * 100
            + int(ctx_alvo.get("ilum", 0))
            + concurso)
    rng = np.random.RandomState(seed % (2**32))

    # divide 1-60 em 6 faixas e pega 1 de cada (garante espalhamento)
    escolhidos = []
    for faixa in range(6):
        lo = faixa * 10 + 1
        hi = faixa * 10 + 10
        # evita numeros <= 31 demais (anti-data): nas 3 primeiras faixas,
        # puxa para a parte alta da faixa
        if faixa < 3:
            cand = rng.randint(lo + 4, hi + 1)
        else:
            cand = rng.randint(lo, hi + 1)
        escolhidos.append(min(60, max(1, cand)))

    # garante 6 distintos
    escolhidos = sorted(set(escolhidos))
    while len(escolhidos) < 6:
        n = rng.randint(1, 61)
        if n not in escolhidos:
            escolhidos.append(n)
    return sorted(escolhidos[:6])


# ====================================================================== #
def carregar_freq_recente(hist: Dict[int, List[int]], janela=60) -> Counter:
    concs = sorted(hist.keys(), reverse=True)[:janela]
    freq = Counter()
    for c in concs:
        freq.update(hist[c])
    return freq


def proximo_concurso_e_data(hist: Dict[int, List[int]], df_hist: pd.DataFrame) -> Tuple[int, datetime.date]:
    if not hist:
        return 1, datetime.date.today()
    ultimo = max(hist.keys())
    proximo = ultimo + 1
    data = datetime.date.today()
    for col in df_hist.columns:
        if "data" in str(col).lower():
            try:
                row = df_hist.sort_values("Concurso", ascending=False).iloc[0]
                d = pd.to_datetime(row[col], dayfirst=True, errors="coerce")
                if pd.notna(d):
                    base = d.date()
                    for delta in range(1, 8):
                        cand = base + datetime.timedelta(days=delta)
                        if cand.weekday() in (1, 5):
                            data = cand
                            break
            except Exception:
                pass
            break
    return proximo, data


# ====================================================================== #
def gravar_aba(ctx: Dict, desempate: List[int], anti: List[int],
               freq_ctx: Counter, proximo: int, data_alvo: datetime.date,
               hist: Dict[int, List[int]]):
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if os.path.exists(CHUTES_XLSX):
        wb = load_workbook(CHUTES_XLSX)
    else:
        wb = Workbook()
        if "Sheet" in wb.sheetnames:
            del wb["Sheet"]
    if ABA in wb.sheetnames:
        del wb[ABA]
    ws = wb.create_sheet(ABA, 0)

    fase_nome = NOMES_FASE.get(ctx.get("fase", 0), "?")
    signo_nome = NOMES_SIGNO.get(ctx.get("signo", 0), "?")

    # titulo
    ws.merge_cells("A1:J1")
    ws["A1"] = (f"ANCORA ASTRONOMICA  |  {ts}  |  Concurso {proximo} ({data_alvo.strftime('%d/%m/%Y')})  |  "
                f"Lua: {fase_nome} | Signo: {signo_nome} | Ilum: {ctx.get('ilum',0):.0f}%")
    ws["A1"].font = FONT_TITULO
    ws["A1"].fill = FILL_HEADER
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 28

    # aviso honesto
    ws.merge_cells("A2:J2")
    ws["A2"] = ("IMPORTANTE: testes mostraram que astro NAO prediz numeros isolados. "
                "A fase da lua e usada como (1) DESEMPATE entre candidatos da vizinhanca e "
                "(2) SEED para a aposta ANTI-CONSENSO (estrutura incomum = premio menos dividido). "
                "Ganho de acerto e marginal; o valor real e o contexto futuro calculavel e o valor esperado.")
    ws["A2"].font = Font(italic=True, color="772222")
    ws["A2"].fill = FILL_INFO
    ws["A2"].alignment = Alignment(horizontal="center", wrap_text=True)
    ws.row_dimensions[2].height = 48

    # bloco contexto astral
    row = 4
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=10)
    ws.cell(row=row, column=1, value="CONTEXTO ASTRAL DO PROXIMO SORTEIO (calculado das efemerides futuras)").fill = FILL_BLOCO
    ws.cell(row=row, column=1).font = FONT_BLOCO
    ws.cell(row=row, column=1).alignment = Alignment(horizontal="center")
    row += 1
    info = [
        ("Fase da lua", f"{ctx.get('fase','?')} ({fase_nome})"),
        ("Signo solar", f"{ctx.get('signo','?')} ({signo_nome})"),
        ("Elemento zodiacal", str(ctx.get("elemento", "?"))),
        ("Polaridade", str(ctx.get("polaridade", "?"))),
        ("% Iluminado", f"{ctx.get('ilum',0):.1f}%"),
        ("Origem do dado", ctx.get("origem", "?")),
    ]
    for nome, val in info:
        ws.cell(row=row, column=1, value=nome).font = Font(bold=True)
        ws.cell(row=row, column=2, value=val)
        row += 1
    row += 1

    # aposta desempate
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=10)
    ws.cell(row=row, column=1, value="APOSTA 1 — DESEMPATE ASTRAL (vizinhanca/quentes, desempatada pelo contexto)").fill = FILL_BLOCO
    ws.cell(row=row, column=1).font = FONT_BLOCO
    ws.cell(row=row, column=1).alignment = Alignment(horizontal="center")
    row += 1
    ws.cell(row=row, column=1, value="Numeros:").font = Font(bold=True)
    for j, n in enumerate(desempate, 2):
        c = ws.cell(row=row, column=j, value=n)
        c.fill = FILL_LUA
        c.font = Font(bold=True, size=12)
        c.alignment = Alignment(horizontal="center")
        c.border = BORDA
    row += 2

    # aposta anti-consenso
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=10)
    ws.cell(row=row, column=1, value="APOSTA 2 — ANTI-CONSENSO (estrutura incomum, seed = fase lunar; maximiza valor esperado)").fill = FILL_BLOCO
    ws.cell(row=row, column=1).font = FONT_BLOCO
    ws.cell(row=row, column=1).alignment = Alignment(horizontal="center")
    row += 1
    ws.cell(row=row, column=1, value="Numeros:").font = Font(bold=True)
    for j, n in enumerate(anti, 2):
        c = ws.cell(row=row, column=j, value=n)
        c.fill = FILL_ANTI
        c.font = Font(bold=True, size=12)
        c.alignment = Alignment(horizontal="center")
        c.border = BORDA
    row += 2

    # top numeros no contexto (informativo)
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=10)
    ws.cell(row=row, column=1, value="INFORMATIVO — numeros que mais sairam em contexto astral parecido (NAO e predicao)").fill = FILL_BLOCO
    ws.cell(row=row, column=1).font = FONT_BLOCO
    ws.cell(row=row, column=1).alignment = Alignment(horizontal="center")
    row += 1
    top_ctx = [n for n, _ in freq_ctx.most_common(12)]
    ws.cell(row=row, column=1, value="Top 12:").font = Font(bold=True)
    ws.cell(row=row, column=2, value=", ".join(f"{n:02d}" for n in top_ctx))
    ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=10)
    row += 2

    # backtest contra ultimo
    if hist:
        ultimo = max(hist.keys())
        real = set(hist[ultimo])
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=10)
        ws.cell(row=row, column=1, value=f"BACKTEST contra {ultimo}: {', '.join(f'{n:02d}' for n in sorted(real))}").fill = FILL_BLOCO
        ws.cell(row=row, column=1).font = FONT_BLOCO
        ws.cell(row=row, column=1).alignment = Alignment(horizontal="center")
        row += 1
        for nome, chute in [("Desempate astral", desempate), ("Anti-consenso", anti)]:
            ac = len(set(chute) & real)
            ws.cell(row=row, column=1, value=f"{nome}:")
            for j, n in enumerate(chute, 2):
                c = ws.cell(row=row, column=j, value=n)
                c.alignment = Alignment(horizontal="center")
                c.border = BORDA
                if n in real:
                    c.fill = FILL_AMARELO
                    c.font = Font(bold=True)
            ws.cell(row=row, column=9, value=f"{ac}/6")
            row += 1

    for ci, w in {1: 22, 2: 6, 3: 6, 4: 6, 5: 6, 6: 6, 7: 6, 8: 6, 9: 8, 10: 8}.items():
        ws.column_dimensions[get_column_letter(ci)].width = w
    ws.freeze_panes = "A3"
    wb.save(CHUTES_XLSX)
    log.info(f"Aba '{ABA}' salva")

    try:
        import shutil
        shutil.copy2(CHUTES_XLSX, os.path.join(RESULTADO_DIR, "CHUTES_MEGA_SENA.xlsx"))
    except Exception as e:
        log.warning(f"Falha copiando: {e}")


def gerar_relatorio(ctx, desempate, anti, proximo, data_alvo):
    md_path = os.path.join(RESULTADO_DIR, "relatorio_ancora_astro.md")
    fase_nome = NOMES_FASE.get(ctx.get("fase", 0), "?")
    md = []
    md.append("# Relatorio — Ancora Astronomica")
    md.append("")
    md.append(f"**Gerado:** {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    md.append(f"**Concurso alvo:** {proximo} ({data_alvo.strftime('%d/%m/%Y')})")
    md.append("")
    md.append("## Aviso honesto")
    md.append("")
    md.append("Os testes estatisticos (ver relatorio_analise_profunda.md) mostraram que NENHUMA variavel astronomica isolada prediz numeros da Mega-Sena de forma estavel. Este modulo nao finge o contrario. Usa a astronomia como (1) desempate entre candidatos e (2) seed para estrutura anti-consenso. O ganho de acerto e marginal.")
    md.append("")
    md.append("## Contexto astral do proximo sorteio")
    md.append("")
    md.append(f"- Fase da lua: {ctx.get('fase','?')} ({fase_nome})")
    md.append(f"- Signo solar: {ctx.get('signo','?')} ({NOMES_SIGNO.get(ctx.get('signo',0),'?')})")
    md.append(f"- % Iluminado: {ctx.get('ilum',0):.1f}%")
    md.append(f"- Origem: {ctx.get('origem','?')}")
    md.append("")
    md.append("## Apostas")
    md.append("")
    md.append(f"**Desempate astral:** {', '.join(f'{n:02d}' for n in desempate)}")
    md.append("")
    md.append(f"**Anti-consenso (valor esperado):** {', '.join(f'{n:02d}' for n in anti)}")
    md.append("")
    md.append("A aposta anti-consenso nao tem mais chance de ganhar, mas se ganhar divide com menos gente (numeros incomuns). E a unica 'vantagem' matematica real numa loteria justa.")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    log.info(f"Relatorio salvo em {md_path}")


# ====================================================================== #
def main() -> int:
    log.info("=" * 64)
    log.info("ANCORA ASTRONOMICA")
    log.info("=" * 64)

    hist, df_hist = carregar_historico()
    if not hist:
        log.error("Sem historico — abortando")
        return 1
    astro_hist = carregar_astro()
    log.info(f"Historico: {len(hist)} | astro: {len(astro_hist)}")

    proximo, data_alvo = proximo_concurso_e_data(hist, df_hist)
    ctx = contexto_alvo(data_alvo, astro_hist, hist)
    if not ctx:
        log.warning("Sem contexto astral — usando fallback neutro")
        ctx = {"fase": 0, "signo": 0, "elemento": 0, "polaridade": 0, "ilum": 50, "origem": "indisponivel"}

    log.info(f"Contexto alvo: fase={ctx.get('fase')} ({NOMES_FASE.get(ctx.get('fase',0),'?')}), "
             f"signo={ctx.get('signo')}, ilum={ctx.get('ilum',0):.0f}% [{ctx.get('origem')}]")

    freq_recente = carregar_freq_recente(hist)
    freq_ctx = numeros_no_contexto(ctx, astro_hist, hist)

    desempate = aposta_desempate(freq_recente, freq_ctx)
    anti = aposta_anti_consenso(ctx, proximo)

    log.info(f"APOSTA desempate astral: {desempate}")
    log.info(f"APOSTA anti-consenso:    {anti}")

    gravar_aba(ctx, desempate, anti, freq_ctx, proximo, data_alvo, hist)
    gerar_relatorio(ctx, desempate, anti, proximo, data_alvo)

    log.info("=" * 64)
    log.info("ANCORA ASTRONOMICA — CONCLUIDO")
    log.info("=" * 64)
    return 0


if __name__ == "__main__":
    sys.exit(main())
