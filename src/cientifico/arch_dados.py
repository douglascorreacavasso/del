# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS - CARREGADOR DE DADOS ENRIQUECIDO (compartilhado)
=================================================================
Ate agora os modulos ARCH usavam SO 2 colunas (concurso + os 6 numeros) da aba
MegasenaEpreCal. O Doug tem razao: a aba `Analise_Por_Concurso` tem 53 colunas
que ninguem considerou (premio por ganhador, periodo/data, atraso, frequencia,
quadrantes, astro/lua). Este modulo expoe esses dados a TODOS os modulos ARCH,
com uma separacao critica para nao virar vazamento:

  SEGURO  = conhecivel ANTES do sorteio (data, mes, dia da semana, feriado,
            fase da lua, atraso/frequencia do passado, sorteios anteriores).
            Pode entrar como PREDITOR e como rastreio, sem vazar.
  GABARITO= descreve o PROPRIO sorteio (Qtd_Q1..Q4, colunas do volante,
            multiplos de 5, cluster do sorteio, premio do proprio concurso).
            SO para analise pos-fato / payout historico. NUNCA como preditor
            do mesmo concurso (senao "acerta" por ler a resposta).

API:
  carregar()            -> {concurso: set(6 dezenas)}            (compat. antiga)
  carregar_datas()      -> {concurso: datetime}
  carregar_premios()    -> {concurso: premio_por_ganhador_6 (float)}
  carregar_enriquecido()-> {concurso: {"nums":set, "data":dt, "seguro":{...},
                                       "gabarito":{...}}}
  SEGURO_COLS, GABARITO_COLS  -> listas classificadas
"""
import os, re, datetime as dt
import openpyxl

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
ARQ = os.path.join(RAIZ, "dados_sena", "saida_tratada.xlsx")

# Classificacao das 53 colunas de Analise_Por_Concurso.
# SEGURO: valor definido pela DATA do sorteio ou pelo PASSADO (pre-sorteio).
SEGURO_COLS = [
    "Numeros_Ant_1", "Numeros_Ant_2", "Numeros_Ant_3",   # sorteios anteriores
    "Ano", "Mes", "Dia_Semana", "Dia_Mes", "Semana_Ano", "Dia_Ano",
    "Eh_Feriado", "Proximo_Feriado",
    # astro/lua: funcao da DATA (conhecida antes do sorteio)
    "Altitude", "Azimute", "Distancia", "Dist. Terra-Lua", "Declinacao",
    "Ascensao Reta", "Ascensao Reta Lua", "Declinacao Lua", "Ecl. Longitude",
    "Ecl. Latitude", "Paralaxe Horizontal", "Tempo Sideral Local",
    "Dist. Sol-Lua", "Vel. Angular Lua", "Estado Orbital", "Fase",
    "Fase Lunar Detalhada", "Iluminacao", "Fase Nome", "Idade da Lua",
    "Signo Lua", "Nodo Norte",
]
# GABARITO: descreve as dezenas DO PROPRIO concurso -> nunca como preditor.
GABARITO_COLS = [
    "Qtd_Q1", "Qtd_Q2", "Qtd_Q3", "Qtd_Q4",
    "Qtd_Dezenas_Coluna1", "Qtd_Dezenas_Coluna2", "Qtd_Dezenas_Coluna3",
    "Qtd_Dezenas_Coluna4", "Qtd_Dezenas_Coluna5", "Qtd_Dezenas_Coluna6",
    "Multiplos de 5", "PCA_Component_1", "PCA_Component_2", "Cluster_PCA",
    "Cluster_Dezenas", "Dezenas_Ausentes",
    "Premio_Por_Ganhador_6_acertos", "Premio_Por_Ganhador_5_acertos",
    "Premio_Por_Ganhador_4_acertos",
]


def _wb():
    return openpyxl.load_workbook(ARQ, read_only=True, data_only=True)


def carregar():
    """{concurso: set(6 dezenas)} — a fonte da verdade (MegasenaEpreCal)."""
    ws = _wb()["MegasenaEpreCal"]
    reais = {}
    for r in list(ws.iter_rows(values_only=True))[1:]:
        try:
            c = int(r[0])
            n = set(int(x) for x in re.findall(r"\d{1,2}", str(r[2])) if 1 <= int(x) <= 60)
            if len(n) == 6:
                reais[c] = n
        except Exception:
            pass
    return reais


def _hdr_idx(ws):
    hdr = [str(h) if h is not None else "" for h in next(ws.iter_rows(min_row=1, max_row=1, values_only=True))]
    return hdr


def _find(hdr, nome):
    nl = nome.lower()
    for i, h in enumerate(hdr):
        if h and nl in h.lower():
            return i
    return None


def _parse_data(v):
    if isinstance(v, dt.datetime):
        return v
    if v:
        m = re.search(r"(\d{2})/(\d{2})/(\d{4})", str(v))
        if m:
            return dt.datetime(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    return None


def carregar_datas():
    """{concurso: datetime} da MegasenaEpreCal (coluna Data Sorteio)."""
    ws = _wb()["MegasenaEpreCal"]
    hdr = _hdr_idx(ws)
    di = _find(hdr, "data")
    out = {}
    for r in ws.iter_rows(min_row=2, values_only=True):
        try:
            c = int(r[0]); d = _parse_data(r[di]) if di is not None else None
            if d:
                out[c] = d
        except Exception:
            pass
    return out


def carregar_premios():
    """{concurso: premio_por_ganhador_6 (float)} — dado REAL de payout.
    E gabarito (do proprio concurso): use para MODELAR payout com premios
    PASSADOS, nunca como preditor do mesmo concurso."""
    wb = _wb()
    if "Analise_Por_Concurso" not in wb.sheetnames:
        return {}
    ws = wb["Analise_Por_Concurso"]
    hdr = _hdr_idx(ws)
    pi = _find(hdr, "Premio_Por_Ganhador_6")
    out = {}
    if pi is None:
        return out
    for r in ws.iter_rows(min_row=2, values_only=True):
        try:
            c = int(r[0]); v = float(r[pi]) if r[pi] not in (None, "") else 0.0
            out[c] = v
        except Exception:
            pass
    return out


def carregar_ganhadores():
    """{concurso: {'premio6':float, 'ganh6':int, 'ganh5':int, 'ganh4':int,
    'acumulou':bool}} do historico_mega_sena.xlsx (COMPLETO ate 3033). E o
    dado REAL de payout, base honesta para otimizar o jogo por premio."""
    cam = os.path.join(RAIZ, "dados_sena", "historico_mega_sena.xlsx")
    if not os.path.isfile(cam):
        return {}
    wb = openpyxl.load_workbook(cam, read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]
    hdr = _hdr_idx(ws)
    ip = _find(hdr, "Premio 6 acertos"); ig6 = _find(hdr, "Ganhadores 6")
    ig5 = _find(hdr, "Ganhadores 5"); ig4 = _find(hdr, "Ganhadores 4")
    iac = _find(hdr, "Acumulou")
    out = {}
    for r in ws.iter_rows(min_row=2, values_only=True):
        try:
            c = int(r[0])
        except Exception:
            continue
        def num(i, d=0):
            try:
                return float(r[i]) if r[i] not in (None, "") else d
            except Exception:
                return d
        g6 = int(num(ig6)) if ig6 is not None else 0
        out[c] = {
            "premio6": num(ip) if ip is not None else 0.0,
            "ganh6": g6,
            "ganh5": int(num(ig5)) if ig5 is not None else 0,
            "ganh4": int(num(ig4)) if ig4 is not None else 0,
            "acumulou": (g6 == 0),
        }
    return out


def carregar_enriquecido():
    """{concurso: {nums, data, seguro:{col:val}, gabarito:{col:val}}}.
    Junta MegasenaEpreCal (verdade) + Analise_Por_Concurso (features)."""
    nums = carregar()
    datas = carregar_datas()
    wb = _wb()
    out = {c: {"nums": nums[c], "data": datas.get(c), "seguro": {}, "gabarito": {}}
           for c in nums}
    if "Analise_Por_Concurso" not in wb.sheetnames:
        return out
    ws = wb["Analise_Por_Concurso"]
    hdr = _hdr_idx(ws)
    seg_idx = {col: _find(hdr, col) for col in SEGURO_COLS}
    gab_idx = {col: _find(hdr, col) for col in GABARITO_COLS}
    for r in ws.iter_rows(min_row=2, values_only=True):
        try:
            c = int(r[0])
        except Exception:
            continue
        if c not in out:
            continue
        for col, i in seg_idx.items():
            if i is not None and i < len(r):
                out[c]["seguro"][col] = r[i]
        for col, i in gab_idx.items():
            if i is not None and i < len(r):
                out[c]["gabarito"][col] = r[i]
    return out


if __name__ == "__main__":
    import sys
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    nums = carregar(); datas = carregar_datas(); prem = carregar_premios()
    enr = carregar_enriquecido()
    print(f"[arch_dados] {len(nums)} concursos | {len(datas)} com data | "
          f"{len(prem)} com premio")
    print(f"  colunas SEGURO (pre-sorteio, usaveis como preditor): {len(SEGURO_COLS)}")
    print(f"  colunas GABARITO (pos-sorteio, so analise/payout):   {len(GABARITO_COLS)}")
    # amostra
    c = max(k for k in enr if enr[k]["seguro"])
    e = enr[c]
    print(f"\n  exemplo concurso {c}: nums={sorted(e['nums'])} data={e['data']}")
    print(f"    seguro (amostra): "
          f"{ {k: e['seguro'][k] for k in list(e['seguro'])[:5]} }")
    print(f"    premio/ganhador 6: R$ {prem.get(c, 0):,.2f}")
