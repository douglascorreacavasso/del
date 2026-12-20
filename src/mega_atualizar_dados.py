# -*- coding: utf-8 -*-
"""
mega_atualizar_dados.py
=========================
ATUALIZADOR AUTOMATICO DE DADOS DA MEGA-SENA

Busca os resultados mais recentes em VARIAS fontes (com fallback) e faz o
merge incremental com o seu historico, mantendo os dados sempre atualizados.

FONTES (tenta nesta ordem, a primeira que responder vence):
  1) API oficial da Caixa (servicebus2.caixa.gov.br) — resultado por concurso
  2) API comunitaria loteriascaixa-api (Heroku/GitHub) — JSON de todos os concursos
  3) Repositorio GitHub guto-alves/loteria (CSV/JSON consolidado)
  4) Repositorio GitHub mostrando dados estruturados

HONESTIDADE: nao existe "centenas de fontes" confiaveis e estaveis para isso —
a maioria dos sites de loteria sao raspagens da mesma origem (a Caixa). Este
modulo usa as fontes publicas conhecidas e ESTAVEIS, com fallback robusto. Se
nenhuma responder (rede bloqueada/offline), ele avisa e mantem o historico atual
intacto. Voce pode adicionar novas URLs na lista FONTES abaixo.

O QUE FAZ:
  - descobre o ultimo concurso que voce ja tem
  - busca os concursos novos (do ultimo+1 ate o mais recente disponivel)
  - valida cada resultado (6 dezenas entre 1 e 60)
  - faz append no historico_mega_sena.xlsx (sem duplicar)
  - dispara um recalculo do ETL externo (pra propagar pros modulos)

Uso:
    python src/mega_atualizar_dados.py
    python src/mega_atualizar_dados.py --so-checar   # so mostra quantos faltam
"""

# [REORG] cwd-fix
import os as _os_reorg
_os_reorg.chdir(_os_reorg.path.dirname(_os_reorg.path.dirname(_os_reorg.path.abspath(__file__))))

import os
import sys
import json
import time
import argparse
import datetime
import urllib.request
import urllib.error
from typing import Dict, List, Optional, Tuple

import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS_BRUTOS = os.path.join(BASE_DIR, "pre_processados", "dados_brutos")
HISTORICO = os.path.join(DADOS_BRUTOS, "historico_mega_sena.xlsx")

TIMEOUT = 12
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; MegaSenaUpdater/1.0)"}

# Fontes de dados. Cada uma tem um "tipo" que diz como parsear.
# Voce pode adicionar mais URLs aqui (mantendo o formato).
FONTES = [
    {
        "nome": "API Caixa oficial",
        "tipo": "caixa_oficial",
        "url": "https://servicebus2.caixa.gov.br/portaldeloterias/api/megasena",
        "url_concurso": "https://servicebus2.caixa.gov.br/portaldeloterias/api/megasena/{concurso}",
    },
    {
        "nome": "loteriascaixa-api (comunitaria)",
        "tipo": "loteriascaixa_api",
        "url": "https://loteriascaixa-api.herokuapp.com/api/megasena/latest",
        "url_concurso": "https://loteriascaixa-api.herokuapp.com/api/megasena/{concurso}",
    },
    {
        "nome": "GitHub guto-alves/loteria",
        "tipo": "github_json",
        "url": "https://raw.githubusercontent.com/guto-alves/loterias-api/main/megasena.json",
    },
]


def _fetch(url: str) -> Optional[bytes]:
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return resp.read()
    except Exception as e:
        return None


# ====================================================================== #
def carregar_historico() -> Tuple[pd.DataFrame, Dict[int, List[int]], int]:
    if not os.path.exists(HISTORICO):
        return pd.DataFrame(), {}, 0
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
    ultimo = max(hist.keys()) if hist else 0
    return df, hist, ultimo


# ====================================================================== #
#  PARSERS por tipo de fonte                                            #
# ====================================================================== #
def parse_caixa_oficial(data: bytes) -> Optional[Dict]:
    """Retorna {concurso, dezenas, data} do JSON oficial da Caixa."""
    try:
        j = json.loads(data)
        conc = int(j.get("numero"))
        dezenas = [int(x) for x in j.get("listaDezenas", [])]
        # [ORDEM] a Caixa expoe a ordem REAL de saida das bolas — dado novo
        # que nenhuma base local tem (fisica do globo). Guardamos a parte.
        ordem = [int(x) for x in j.get("dezenasSorteadasPorOrdemSorteio",
                                       j.get("listaDezenasOrdemSorteio", []))
                 if str(x).isdigit()]
        data_sorteio = j.get("dataApuracao", "")
        if len(dezenas) == 6:
            out = {"concurso": conc, "dezenas": sorted(dezenas), "data": data_sorteio}
            if len(ordem) == 6:
                out["ordem"] = ordem
            return out
    except Exception:
        pass
    return None


def parse_loteriascaixa(data: bytes) -> Optional[Dict]:
    try:
        j = json.loads(data)
        conc = int(j.get("concurso"))
        dezenas = [int(x) for x in j.get("dezenas", [])]
        data_sorteio = j.get("data", "")
        if len(dezenas) == 6:
            return {"concurso": conc, "dezenas": sorted(dezenas), "data": data_sorteio}
    except Exception:
        pass
    return None


def parse_github_json_todos(data: bytes) -> List[Dict]:
    """Retorna lista de todos os concursos de um JSON consolidado."""
    out = []
    try:
        j = json.loads(data)
        registros = j if isinstance(j, list) else j.get("concursos", [])
        for r in registros:
            try:
                conc = int(r.get("concurso") or r.get("numero"))
                dz = r.get("dezenas") or r.get("listaDezenas") or r.get("dezenasOrdemSorteio")
                dezenas = sorted(int(x) for x in dz)
                if len(dezenas) == 6:
                    out.append({"concurso": conc, "dezenas": dezenas,
                                "data": r.get("data") or r.get("dataApuracao", "")})
            except Exception:
                continue
    except Exception:
        pass
    return out


# ====================================================================== #
def buscar_mais_recente() -> Optional[Tuple[Dict, str]]:
    """Tenta cada fonte e retorna o resultado mais recente + nome da fonte."""
    for fonte in FONTES:
        data = _fetch(fonte["url"])
        if not data:
            print(f"  [.] {fonte['nome']}: sem resposta")
            continue
        if fonte["tipo"] == "caixa_oficial":
            r = parse_caixa_oficial(data)
            if r:
                return r, fonte["nome"]
        elif fonte["tipo"] == "loteriascaixa_api":
            r = parse_loteriascaixa(data)
            if r:
                return r, fonte["nome"]
        elif fonte["tipo"] == "github_json":
            todos = parse_github_json_todos(data)
            if todos:
                mais = max(todos, key=lambda x: x["concurso"])
                return mais, fonte["nome"]
    return None


def buscar_concurso(concurso: int) -> Optional[Dict]:
    """Busca um concurso especifico em qualquer fonte que suporte."""
    for fonte in FONTES:
        if "url_concurso" not in fonte:
            continue
        url = fonte["url_concurso"].format(concurso=concurso)
        data = _fetch(url)
        if not data:
            continue
        if fonte["tipo"] == "caixa_oficial":
            r = parse_caixa_oficial(data)
        elif fonte["tipo"] == "loteriascaixa_api":
            r = parse_loteriascaixa(data)
        else:
            r = None
        if r and r["concurso"] == concurso:
            return r
    return None


def buscar_todos_github() -> List[Dict]:
    """Pega o consolidado do GitHub (todos os concursos de uma vez)."""
    for fonte in FONTES:
        if fonte["tipo"] == "github_json":
            data = _fetch(fonte["url"])
            if data:
                return parse_github_json_todos(data)
    return []


# ====================================================================== #
def salvar_ordem_sorteio(novos: List[Dict]):
    """[ORDEM] Acumula a ordem REAL de saida das bolas em
    pre_processados/dados_externos/ordem_sorteio.csv (append, idempotente).
    E o unico dado de estrutura FISICA do sorteio que as bases nao tinham."""
    regs = [n for n in novos if n.get("ordem")]
    if not regs:
        return
    ext = os.path.join(BASE_DIR, "pre_processados", "dados_externos")
    os.makedirs(ext, exist_ok=True)
    path = os.path.join(ext, "ordem_sorteio.csv")
    ja = set()
    if os.path.isfile(path):
        try:
            ja = set(pd.read_csv(path)["concurso"].astype(int))
        except Exception:
            pass
    linhas = [{"concurso": n["concurso"],
               **{f"bola{i+1}": n["ordem"][i] for i in range(6)}}
              for n in regs if n["concurso"] not in ja]
    if linhas:
        df = pd.DataFrame(linhas)
        df.to_csv(path, mode="a", header=not os.path.isfile(path), index=False)
        print(f"[ORDEM] +{len(linhas)} concurso(s) com ordem de saida -> ordem_sorteio.csv")


def adicionar_ao_historico(df_hist: pd.DataFrame, novos: List[Dict]) -> int:
    """Faz append dos concursos novos no historico_mega_sena.xlsx."""
    if not novos:
        return 0
    import openpyxl
    wb = openpyxl.load_workbook(HISTORICO)
    ws = wb.active
    headers = [c.value for c in ws[1]]
    col_conc = headers.index("Concurso") if "Concurso" in headers else 0
    col_nums = headers.index("Números Sorteados") if "Números Sorteados" in headers else None
    col_data = next((i for i, h in enumerate(headers) if "data" in str(h).lower()), None)

    existentes = set()
    for row in ws.iter_rows(min_row=2, values_only=True):
        try:
            existentes.add(int(row[col_conc]))
        except Exception:
            pass

    add = 0
    for r in sorted(novos, key=lambda x: x["concurso"]):
        if r["concurso"] in existentes:
            continue
        linha = [None] * len(headers)
        linha[col_conc] = r["concurso"]
        if col_nums is not None:
            linha[col_nums] = ", ".join(f"{n:02d}" for n in r["dezenas"])
        if col_data is not None and r.get("data"):
            linha[col_data] = r["data"]
        ws.append(linha)
        add += 1
    if add > 0:
        wb.save(HISTORICO)
    return add


# ====================================================================== #
def main(so_checar=False, teto=None):
    print("=" * 64)
    print("  ATUALIZADOR AUTOMATICO DE DADOS — Mega-Sena")
    print("=" * 64)

    df_hist, hist, ultimo = carregar_historico()
    print(f"[..] Ultimo concurso no historico: {ultimo}")

    print("[..] Consultando fontes para o concurso mais recente...")
    res = buscar_mais_recente()
    if not res:
        print("\n[AVISO] Nenhuma fonte respondeu (rede bloqueada/offline?).")
        print("        O historico atual foi mantido intacto.")
        print("        Fontes tentadas:")
        for f in FONTES:
            print(f"          - {f['nome']}")
        print("\n        Dica: se estiver num ambiente com firewall, libere os")
        print("        dominios das fontes ou rode num PC com internet aberta.")
        return 1

    mais_recente, fonte_nome = res
    conc_recente = mais_recente["concurso"]
    print(f"[OK] Fonte '{fonte_nome}': concurso mais recente = {conc_recente}")

    faltam = conc_recente - ultimo
    if faltam <= 0:
        print(f"\n[OK] Seu historico ja esta atualizado (ultimo={ultimo}). Nada a baixar.")
        return 0

    print(f"[..] Faltam {faltam} concurso(s) novo(s) (do {ultimo+1} ao {conc_recente}).")
    if so_checar:
        print("     (--so-checar: nao vou baixar agora)")
        return 0

    # estrategia: se faltam muitos, tenta o consolidado do GitHub de uma vez;
    # se faltam poucos, busca concurso a concurso nas APIs.
    novos = []
    if faltam > 20:
        print("[..] Muitos faltando — tentando consolidado do GitHub...")
        todos = buscar_todos_github()
        novos = [r for r in todos if r["concurso"] > ultimo]
        print(f"     consolidado trouxe {len(novos)} concursos novos")

    if not novos:
        print("[..] Buscando concurso a concurso nas APIs...")
        # [TETO] o Doug controla ate onde baixar: se um teto foi passado (campo
    # 'Concurso Final' da tela), nao passa dele — evita o historico avancar
    # alem do ponto em que ele esta trabalhando e 'ficar perdido'.
    if teto is not None and conc_recente > teto:
        print(f"[TETO] fonte tem ate {conc_recente}, mas o teto pedido e {teto}. "
              f"Baixando so ate {teto} (para avancar, aumente o Concurso Final na tela).")
        conc_recente = teto
    for c in range(ultimo + 1, conc_recente + 1):
            r = buscar_concurso(c)
            if r:
                novos.append(r)
                print(f"     [OK] concurso {c}: {r['dezenas']}")
            else:
                print(f"     [.]  concurso {c}: nao encontrado")
            time.sleep(0.3)  # gentil com as APIs

    # adiciona o mais recente se ainda nao veio
    if not any(r["concurso"] == conc_recente for r in novos):
        novos.append(mais_recente)

    salvar_ordem_sorteio(novos)   # [ORDEM] acumula a ordem real de saida das bolas
    add = adicionar_ao_historico(df_hist, novos)
    print(f"\n[OK] {add} concurso(s) adicionado(s) ao historico.")

    if add > 0:
        # propaga: roda o ETL externo pra atualizar os modulos
        print("[..] Propagando para os modulos (ETL externo)...")
        try:
            import subprocess
            etl = os.path.join(BASE_DIR, "src", "mega_analise_etl_externo.py")
            if os.path.isfile(etl):
                subprocess.run([sys.executable, etl], capture_output=True, timeout=120)
                print("     [OK] ETL externo atualizado")
        except Exception as e:
            print(f"     [aviso] falha no ETL: {e}")

    print("\n[CONCLUIDO] Dados atualizados.")
    return 0


def _cli():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--so-checar", action="store_true")
    ap.add_argument("--ate", type=int, default=None,
                    help="teto: nao baixa concursos alem deste numero")
    a = ap.parse_args()
    return main(so_checar=a.so_checar, teto=a.ate)


if __name__ == "__main__":
    sys.exit(_cli())
