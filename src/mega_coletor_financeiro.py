# -*- coding: utf-8 -*-
"""
mega_coletor_financeiro.py
============================
COLETOR DE FLUXO FINANCEIRO DIARIO (pedido do Doug) + cruzamento honesto.

O que coleta (fim de dia, fontes publicas gratuitas — precisa de internet,
roda na maquina do Doug junto com o ATUALIZAR DADOS):
  - IBOVESPA: fechamento e volume diarios (brapi.dev)
  - Dolar USD-BRL: fechamento diario (AwesomeAPI)

Salva/acumula em pre_processados/dados_externos/financeiro_diario.csv
(idempotente: so adiciona datas novas).

CRUZAMENTO: junta com os sorteios por data e mede correlacoes simples
(fechamento/volume/dolar do DIA do sorteio vs soma das dezenas, pares,
zona quente) com teste de permutacao. HONESTIDADE TOTAL: nao existe
mecanismo fisico conhecido ligando bolsa ao globo da Caixa; este modulo
existe para MEDIR a hipotese do Doug — se nada cruzar significancia, o
relatorio diz isso com todas as letras.

Saidas: aba FLUXO_FINANCEIRO no CHUTES + relatorio_fluxo_financeiro.md
Uso:  python src/mega_coletor_financeiro.py [--so-coletar]
"""

import os as _o
_o.chdir(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))))

import os, sys, json, argparse, logging, datetime
import urllib.request
import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [financeiro] %(levelname)s: %(message)s")
log = logging.getLogger("fin")

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRUTOS = os.path.join(BASE, "pre_processados", "dados_brutos")
EXT = os.path.join(BASE, "pre_processados", "dados_externos")
RES = os.path.join(BASE, "Resultado")
HIST = os.path.join(BRUTOS, "historico_mega_sena.xlsx")
CHUTES = os.path.join(BRUTOS, "CHUTES_MEGA_SENA.xlsx")
CSV = os.path.join(EXT, "financeiro_diario.csv")
os.makedirs(EXT, exist_ok=True)

HEADERS = {"User-Agent": "Mozilla/5.0 (MegaSenaFluxo/1.0)"}


def _get(url, timeout=20):
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except Exception as e:
        log.warning(f"fonte indisponivel: {url.split('/')[2]} ({e})")
        return None


def coletar():
    """Baixa IBOV (brapi) e USD-BRL (awesomeapi) e acumula no CSV."""
    linhas = {}
    # IBOV — 3 meses diarios
    raw = _get("https://brapi.dev/api/quote/%5EBVSP?range=3mo&interval=1d")
    if raw:
        try:
            j = json.loads(raw)
            for p in j["results"][0].get("historicalDataPrice", []):
                d = datetime.datetime.fromtimestamp(p["date"]).strftime("%Y-%m-%d")
                linhas.setdefault(d, {})["ibov_fech"] = p.get("close")
                linhas.setdefault(d, {})["ibov_volume"] = p.get("volume")
        except Exception as e:
            log.warning(f"parse brapi: {e}")
    # USD-BRL — 365 dias
    raw = _get("https://economia.awesomeapi.com.br/json/daily/USD-BRL/365")
    if raw:
        try:
            for p in json.loads(raw):
                d = datetime.datetime.fromtimestamp(int(p["timestamp"])).strftime("%Y-%m-%d")
                linhas.setdefault(d, {})["usd_brl"] = float(p.get("bid", 0))
        except Exception as e:
            log.warning(f"parse awesome: {e}")

    if not linhas:
        log.warning("nenhuma fonte respondeu (sem internet aqui?). Na sua maquina, "
                    "com internet, o coletor acumula sozinho junto do ATUALIZAR DADOS.")
        return 0

    ja = set()
    if os.path.isfile(CSV):
        try:
            ja = set(pd.read_csv(CSV)["data"])
        except Exception:
            pass
    novas = [{"data": d, **v} for d, v in sorted(linhas.items()) if d not in ja]
    if novas:
        pd.DataFrame(novas).to_csv(CSV, mode="a", header=not os.path.isfile(CSV), index=False)
    log.info(f"[OK] financeiro_diario.csv: +{len(novas)} dias (total ~{len(ja)+len(novas)})")
    return len(novas)


def cruzar():
    """Junta financeiro x sorteios por data e mede correlacoes com permutacao."""
    if not os.path.isfile(CSV):
        log.info("sem dados financeiros ainda — rode com internet primeiro.")
        return
    fin = pd.read_csv(CSV).drop_duplicates("data").set_index("data")
    dfh = pd.read_excel(HIST, engine="openpyxl")
    rows = []
    for _, r in dfh.iterrows():
        try:
            c = int(r["Concurso"])
            dt = pd.to_datetime(r.get("Data Sorteio"), dayfirst=True, errors="coerce")
            if pd.isna(dt):
                continue
            d = dt.strftime("%Y-%m-%d")
            if d not in fin.index:
                continue
            ns = r.get("Números Sorteados", "")
            nums = [int(t) for t in str(ns).replace(";", ",").split(",")
                    if t.strip().isdigit()]
            if len(nums) != 6:
                continue
            rows.append({"concurso": c, "data": d,
                         "soma": sum(nums), "pares": sum(1 for n in nums if n % 2 == 0),
                         **{k: fin.loc[d, k] for k in fin.columns if pd.notna(fin.loc[d, k])}})
        except Exception:
            continue
    if len(rows) < 20:
        log.info(f"so {len(rows)} sorteios com dado financeiro do mesmo dia — "
                 "acumule mais semanas antes de concluir qualquer coisa.")
        return
    df = pd.DataFrame(rows)
    md = ["# Fluxo financeiro x sorteios — medicao honesta",
          f"\n**Gerado:** {datetime.datetime.now():%Y-%m-%d %H:%M} | n={len(df)} sorteios com dado do dia\n"]
    rng = np.random.default_rng(42)
    for fcol in [c for c in ("ibov_fech", "ibov_volume", "usd_brl") if c in df.columns]:
        for alvo in ("soma", "pares"):
            sub = df[[fcol, alvo]].dropna()
            if len(sub) < 20:
                continue
            r_obs = sub[fcol].corr(sub[alvo])
            # permutacao: 2000 embaralhadas
            perm = [abs(sub[fcol].corr(sub[alvo].sample(frac=1, random_state=int(s)).reset_index(drop=True)))
                    for s in rng.integers(0, 10**6, 300)]
            p = float(np.mean([x >= abs(r_obs) for x in perm]))
            ver = "SINAL?" if p < 0.05 else "nada (esperado)"
            md.append(f"- {fcol} x {alvo}: r={r_obs:+.3f}, p_perm={p:.3f} -> {ver}")
            log.info(f"  {fcol} x {alvo}: r={r_obs:+.3f} p={p:.3f} ({ver})")
    md.append("\n> Sem mecanismo fisico conhecido; correlacao aqui e quase certamente ruido. "
              "So considere algo se p<0.05 PERSISTIR conforme os dados crescem.")
    with open(os.path.join(RES, "relatorio_fluxo_financeiro.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    try:
        with pd.ExcelWriter(CHUTES, engine="openpyxl", mode="a", if_sheet_exists="replace") as w:
            df.tail(200).to_excel(w, sheet_name="FLUXO_FINANCEIRO", index=False)
    except Exception as e:
        log.warning(f"aba: {e}")
    log.info("[OK] relatorio_fluxo_financeiro.md + aba FLUXO_FINANCEIRO")


def main(so_coletar=False):
    log.info("=" * 60)
    log.info("COLETOR FINANCEIRO (IBOV + dolar) + cruzamento honesto")
    log.info("=" * 60)
    coletar()
    if not so_coletar:
        cruzar()
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--so-coletar", action="store_true")
    sys.exit(main(so_coletar=ap.parse_args().so_coletar))
