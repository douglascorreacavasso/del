#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
persistencia_topologica_tda.py
============================================================
"3 - Persistência Topológica (TDA)"

Ideia: pegar todos os concursos, construir uma nuvem de pontos (cada
concurso = 1 ponto, num espaço de atributos geométricos) e calcular a
homologia persistente:

    H0 -> componentes conexas (famílias/clusters estáveis)
    H1 -> "buracos" / laços (ciclos que estatísticas convencionais
          não enxergam)
    H2 -> "vazios" / cavidades (estruturas de 2ª ordem)

Isso é puramente descritivo: revela estrutura geométrica persistente
no conjunto de concursos, não prevê sorteios futuros.

INCREMENTAL / IDEMPOTENTE:
  - Se a aba já existir, o script LÊ os concursos já processados
    (nuvem de pontos já calculada) e SÓ calcula o vetor geométrico
    dos concursos novos (que ainda não estavam na aba).
  - A análise topológica (H0/H1/H2) é sempre RECALCULADA do zero a
    cada execução, usando o conjunto completo e atualizado de
    concursos (cache + novos), porque a topologia depende do
    conjunto inteiro.

Basta executar:

    python persistencia_topologica_tda.py

A biblioteca "ripser" (implementação padrão e leve de homologia
persistente / Vietoris-Rips) é necessária. Se não estiver instalada,
o script tenta instalá-la sozinho via pip; se isso não for possível
(sem internet), cai automaticamente para um cálculo aproximado de H0
(componentes conexas por ligação simples) feito só com numpy/scipy,
avisando que H1/H2 não puderam ser calculados nesse modo.
============================================================
"""

from __future__ import annotations

import math
import subprocess
import sys
from datetime import datetime
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

from scipy.spatial import ConvexHull
from scipy.spatial.distance import pdist, squareform
from scipy.cluster.hierarchy import linkage

from sklearn.preprocessing import StandardScaler

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from openpyxl.styles import Font, PatternFill, Alignment

# ============================================================
# 0) TDA engine (ripser, com instalação automática e fallback)
# ============================================================

def carregar_ripser():
    try:
        from ripser import ripser
        return ripser
    except ImportError:
        print("[INFO] Biblioteca 'ripser' não encontrada. Tentando instalar via pip...")
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "ripser",
                             "--quiet", "--disable-pip-version-check"],
                            check=True, timeout=180)
            from ripser import ripser
            return ripser
        except Exception as e:
            print(f"[AVISO] Não foi possível instalar 'ripser' automaticamente ({e}). "
                  f"H1 e H2 não poderão ser calculados nesta execução; usarei um "
                  f"fallback simples (só H0, por ligação simples / MST).")
            return None


RIPSER_FN = carregar_ripser()

# ============================================================
# 1) LOCALIZAÇÃO DO PROJETO
# ============================================================

def encontrar_raiz_projeto() -> Path:
    aqui = Path(__file__).resolve().parent
    candidatos = [aqui, aqui.parent, aqui.parent.parent, aqui.parent.parent.parent, Path.cwd()]

    def valido(p: Path) -> bool:
        return (p / "Resultado" / "CHUTES_MEGA_SENA.xlsx").exists() and \
               (p / "pre_processados" / "dados_brutos" / "historico_mega_sena.xlsx").exists()

    for c in candidatos:
        if valido(c):
            return c
        alvo = c / "Machine_Learning_2"
        if valido(alvo):
            return alvo

    for base in candidatos:
        if not base.exists():
            continue
        for p in base.rglob("CHUTES_MEGA_SENA.xlsx"):
            if p.parent.name == "Resultado":
                raiz = p.parent.parent
                if (raiz / "pre_processados" / "dados_brutos" / "historico_mega_sena.xlsx").exists():
                    return raiz

    raise FileNotFoundError(
        "Não encontrei a raiz do projeto (Machine_Learning_2). "
        "Coloque este script dentro da árvore do projeto (ex: em .../Machine_Learning_2/src/)."
    )


RAIZ = encontrar_raiz_projeto()
HIST_PATH = RAIZ / "pre_processados" / "dados_brutos" / "historico_mega_sena.xlsx"
# [DEST-FIX] salva no CHUTES principal (dados_brutos) e copia pro Resultado
CHUTES_PATH = RAIZ / "pre_processados" / "dados_brutos" / "CHUTES_MEGA_SENA.xlsx"
RESULTADO_PATH = RAIZ / "Resultado" / "CHUTES_MEGA_SENA.xlsx"
# fallback: se o principal nao existir ainda, usa o do Resultado como base
if not CHUTES_PATH.exists() and RESULTADO_PATH.exists():
    try:
        import shutil as _sh
        CHUTES_PATH.parent.mkdir(parents=True, exist_ok=True)
        _sh.copy2(RESULTADO_PATH, CHUTES_PATH)
    except Exception:
        pass
ABA_NOME = "TDA_Persistencia_Topologica"
MARCADOR_TABELA = "###TABELA_PONTOS_TDA###"
N_PERM = 350          # nº de pontos (landmarks) usados na filtração de Vietoris-Rips
TOP_BARRAS = 15        # quantas barras mais persistentes mostrar por dimensão

print(f"[INFO] Raiz do projeto detectada : {RAIZ}")
print(f"[INFO] Histórico                 : {HIST_PATH}")
print(f"[INFO] Excel de destino          : {CHUTES_PATH}")


# ============================================================
# 2) LEITURA DO HISTÓRICO
# ============================================================

def carregar_historico() -> pd.DataFrame:
    df = pd.read_excel(HIST_PATH, sheet_name=0)
    col_conc, col_data, col_dez = "Concurso", "Data Sorteio", "Números Sorteados"
    registros = []
    for _, row in df.iterrows():
        try:
            concurso = int(row[col_conc])
            dezenas = sorted(int(x.strip()) for x in str(row[col_dez]).split(","))
            if len(dezenas) != 6:
                continue
            data_raw = row[col_data]
            if isinstance(data_raw, (datetime, pd.Timestamp)):
                data = pd.Timestamp(data_raw).to_pydatetime()
            else:
                data = datetime.strptime(str(data_raw).strip(), "%d/%m/%Y")
            registros.append({"concurso": concurso, "data": data, "dezenas": dezenas})
        except Exception:
            continue
    out = pd.DataFrame(registros).sort_values("concurso").reset_index(drop=True)
    if out.empty:
        raise RuntimeError("Não foi possível ler nenhum concurso válido do histórico.")
    return out


# ============================================================
# 3) VETOR GEOMÉTRICO POR CONCURSO (a "nuvem de pontos")
# ============================================================

def posicao_cartela(numero: int) -> tuple[float, float]:
    n = numero - 1
    return float((n % 10) + 1), float((n // 10) + 1)


def vetor_geometrico(dezenas: list[int]) -> dict:
    d = sorted(dezenas)
    pts = np.array([posicao_cartela(x) for x in d])
    xs, ys = pts[:, 0], pts[:, 1]

    centro_x, centro_y = float(xs.mean()), float(ys.mean())
    largura = float(xs.max() - xs.min())
    altura = float(ys.max() - ys.min())

    try:
        hull = ConvexHull(pts)
        area_hull = float(hull.volume)
        perimetro = float(hull.area)
    except Exception:
        area_hull = max(largura * altura * 0.5, 1e-6)
        perimetro = float(2 * (largura + altura))

    cov = np.cov((xs - centro_x), (ys - centro_y))
    autovalores, autovetores = np.linalg.eigh(cov)
    vetor_dom = autovetores[:, int(np.argmax(autovalores))]
    inclinacao_graus = float(math.degrees(math.atan2(vetor_dom[1], vetor_dom[0])) % 180)

    pares = list(combinations(range(6), 2))
    distancias = np.array([np.linalg.norm(pts[i] - pts[j]) for i, j in pares])
    dist_media = float(distancias.mean())
    dist_maxima = float(distancias.max())
    dist_minima = float(distancias.min())

    return {
        "area_hull": area_hull, "centro_x": centro_x, "centro_y": centro_y,
        "largura": largura, "altura": altura, "perimetro": perimetro,
        "inclinacao_graus": inclinacao_graus,
        "dist_media": dist_media, "dist_maxima": dist_maxima, "dist_minima": dist_minima,
        "soma": float(sum(d)), "amplitude": float(d[-1] - d[0]),
        "pares_numeros": float(sum(1 for x in d if x % 2 == 0)),
    }


CAMPOS_VETOR = [
    "area_hull", "centro_x", "centro_y", "largura", "altura", "perimetro",
    "inclinacao_graus", "dist_media", "dist_maxima", "dist_minima",
    "soma", "amplitude", "pares_numeros",
]


# ============================================================
# 4) CACHE: ler tabela já gravada (se existir) para não reprocessar
# ============================================================

def ler_tabela_existente(caminho_xlsx: Path, aba: str, marcador: str) -> pd.DataFrame:
    if not caminho_xlsx.exists():
        return pd.DataFrame()
    wb = load_workbook(caminho_xlsx, data_only=True)
    if aba not in wb.sheetnames:
        return pd.DataFrame()
    ws = wb[aba]
    linha_marcador = None
    for row in ws.iter_rows(min_col=1, max_col=1):
        if row[0].value == marcador:
            linha_marcador = row[0].row
            break
    if linha_marcador is None:
        return pd.DataFrame()

    header_row = linha_marcador + 1
    headers = []
    c = 1
    while True:
        v = ws.cell(row=header_row, column=c).value
        if v is None:
            break
        headers.append(v)
        c += 1
    if not headers:
        return pd.DataFrame()

    dados = []
    r = header_row + 1
    while True:
        primeiro = ws.cell(row=r, column=1).value
        if primeiro is None:
            break
        linha = [ws.cell(row=r, column=ci + 1).value for ci in range(len(headers))]
        dados.append(linha)
        r += 1

    return pd.DataFrame(dados, columns=headers)


# ============================================================
# 5) PIPELINE PRINCIPAL
# ============================================================

def main():
    hist = carregar_historico()
    print(f"[INFO] {len(hist)} concursos disponíveis no histórico "
          f"({hist['concurso'].min()} a {hist['concurso'].max()}).")

    cache = ler_tabela_existente(CHUTES_PATH, ABA_NOME, MARCADOR_TABELA)
    if not cache.empty:
        cache["concurso"] = cache["concurso"].astype(int)
        concursos_prontos = set(cache["concurso"].tolist())
        print(f"[INFO] Aba já existia: {len(concursos_prontos)} concursos já com vetor geométrico calculado (cache).")
    else:
        concursos_prontos = set()
        print("[INFO] Nenhuma aba/cache anterior encontrada. Calculando do zero.")

    hist_novos = hist[~hist["concurso"].isin(concursos_prontos)]
    print(f"[INFO] {len(hist_novos)} concurso(s) novo(s) a calcular nesta execução.")

    linhas_novas = []
    for _, row in hist_novos.iterrows():
        vg = vetor_geometrico(row["dezenas"])
        vg["concurso"] = int(row["concurso"])
        vg["data"] = row["data"].strftime("%d/%m/%Y")
        vg["dezenas"] = ", ".join(f"{n:02d}" for n in row["dezenas"])
        linhas_novas.append(vg)

    df_novos = pd.DataFrame(linhas_novas)
    if not cache.empty:
        for col in CAMPOS_VETOR:
            if col in cache.columns:
                cache[col] = pd.to_numeric(cache[col], errors="coerce")
        df_total = pd.concat([cache, df_novos], ignore_index=True) if not df_novos.empty else cache.copy()
    else:
        df_total = df_novos.copy()

    df_total = df_total.drop_duplicates(subset="concurso").sort_values("concurso").reset_index(drop=True)
    print(f"[INFO] Nuvem de pontos final: {len(df_total)} concursos.")

    # ---- (RE)ANÁLISE TOPOLÓGICA: sempre recalculada com o conjunto completo ----
    X = df_total[CAMPOS_VETOR].to_numpy(dtype=float)
    Xz = StandardScaler().fit_transform(X)

    n_perm_efetivo = min(N_PERM, len(df_total))
    print(f"[INFO] Calculando homologia persistente (Vietoris-Rips, {n_perm_efetivo} landmarks)...")

    h0_barras, h1_barras, h2_barras = [], [], []
    idx_landmarks = np.arange(len(df_total))
    modo_calculo = "ripser (H0+H1+H2)"

    if RIPSER_FN is not None:
        resultado = RIPSER_FN(Xz, maxdim=2, n_perm=n_perm_efetivo)
        dgms = resultado["dgms"]
        idx_landmarks = resultado.get("idx_perm", np.arange(n_perm_efetivo))

        def extrair_barras(dgm):
            out = []
            for nascimento, morte in dgm:
                infinita = not np.isfinite(morte)
                vida = float("inf") if infinita else float(morte - nascimento)
                out.append((float(nascimento), None if infinita else float(morte), vida, infinita))
            return out

        h0_barras = extrair_barras(dgms[0])
        h1_barras = extrair_barras(dgms[1]) if len(dgms) > 1 else []
        h2_barras = extrair_barras(dgms[2]) if len(dgms) > 2 else []
    else:
        # fallback: só H0, via ligação simples (single-linkage / MST) — sem H1/H2
        modo_calculo = "fallback numpy/scipy (somente H0, sem ripser)"
        amostra = Xz[np.random.RandomState(42).choice(len(Xz), n_perm_efetivo, replace=False)] \
            if len(Xz) > n_perm_efetivo else Xz
        Z = linkage(amostra, method="single")
        # cada fusão do dendrograma = 1 "morte" de componente em H0
        for nascimento_a_morte in Z[:, 2]:
            h0_barras.append((0.0, float(nascimento_a_morte), float(nascimento_a_morte), False))
        h0_barras.append((0.0, None, float("inf"), True))  # a última componente sobrevive para sempre

    def ordenar_por_persistencia(barras):
        finitas = [b for b in barras if not b[3]]
        return sorted(finitas, key=lambda b: b[2], reverse=True)

    top_h0 = ordenar_por_persistencia(h0_barras)[:TOP_BARRAS]
    top_h1 = ordenar_por_persistencia(h1_barras)[:TOP_BARRAS]
    top_h2 = ordenar_por_persistencia(h2_barras)[:TOP_BARRAS]

    n_componentes_infinitas = sum(1 for b in h0_barras if b[3])
    n_loops_h1 = len(h1_barras)
    n_vazios_h2 = len(h2_barras)

    concursos_landmarks = df_total.iloc[np.array(idx_landmarks)]["concurso"].tolist()

    # ============================================================
    # 6) GRAVA A ABA (recriando do zero, mas reaproveitando o cache lido acima)
    # ============================================================
    if not CHUTES_PATH.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {CHUTES_PATH}")

    wb = load_workbook(CHUTES_PATH)
    if ABA_NOME in wb.sheetnames:
        del wb[ABA_NOME]
    ws = wb.create_sheet(ABA_NOME)

    titulo_font = Font(bold=True, size=14, color="1F4E78")
    sub_font = Font(bold=True, size=11, color="FFFFFF")
    sub_fill = PatternFill("solid", fgColor="1F4E78")
    hdr_font = Font(bold=True)
    hdr_fill = PatternFill("solid", fgColor="D9E1F2")

    def bloco_titulo(texto, linha, ate_coluna):
        ws.cell(row=linha, column=1, value=texto)
        ws.cell(row=linha, column=1).font = sub_font
        ws.cell(row=linha, column=1).fill = sub_fill
        ws.merge_cells(f"A{linha}:{get_column_letter(ate_coluna)}{linha}")

    ws["A1"] = "Persistência Topológica (TDA) — H0 / H1 / H2 da nuvem de concursos"
    ws["A1"].font = titulo_font
    ws["A2"] = (f"Gerado em {datetime.now().strftime('%d/%m/%Y %H:%M')} | "
                f"{len(df_total)} concursos na nuvem de pontos | "
                f"{len(hist_novos)} novo(s) processado(s) nesta execução | "
                f"{len(concursos_prontos)} já estavam em cache | "
                f"Método: {modo_calculo} | landmarks usados: {n_perm_efetivo}")
    ws["A2"].font = Font(italic=True, size=9, color="555555")
    ws["A3"] = ("Interpretação: H0 = nº de grupos/componentes que persistem (famílias estáveis); "
                "H1 = 'buracos'/laços — regiões do espaço de atributos que os concursos contornam "
                "mas não preenchem; H2 = 'vazios'/cavidades de 2ª ordem. Quanto maior a persistência "
                "(morte - nascimento), mais a estrutura é real e não ruído.")
    ws["A3"].font = Font(italic=True, size=9, color="555555")
    ws.merge_cells("A3:N3")

    # ---- resumo geral ----
    linha0 = 5
    bloco_titulo("Resumo da homologia persistente", linha0, 6)
    resumo = [
        ("Dimensão H0 (componentes conexas) — total de barras", len(h0_barras)),
        ("Dimensão H0 — componentes que sobrevivem até o fim (infinitas)", n_componentes_infinitas),
        ("Dimensão H1 (laços/buracos) — total de barras", n_loops_h1),
        ("Dimensão H2 (vazios/cavidades) — total de barras", n_vazios_h2),
    ]
    for i, (label, val) in enumerate(resumo):
        ws.cell(row=linha0 + 1 + i, column=1, value=label)
        ws.cell(row=linha0 + 1 + i, column=3, value=val)

    def escrever_barras(titulo, barras, linha_inicio):
        bloco_titulo(titulo, linha_inicio, 4)
        headers = ["Nascimento", "Morte", "Persistência (vida)"]
        for c, h in enumerate(headers, start=1):
            cell = ws.cell(row=linha_inicio + 1, column=c, value=h)
            cell.font = hdr_font
            cell.fill = hdr_fill
        for i, (nasc, morte, vida, inf) in enumerate(barras):
            r = linha_inicio + 2 + i
            ws.cell(row=r, column=1, value=round(nasc, 5))
            ws.cell(row=r, column=2, value=round(morte, 5) if morte is not None else "∞")
            ws.cell(row=r, column=3, value=round(vida, 5) if vida != float("inf") else "∞")
        return linha_inicio + 3 + len(barras)

    linha1 = linha0 + len(resumo) + 2
    linha1 = escrever_barras(f"Top {len(top_h0)} barras mais persistentes — H0 (componentes conexas)", top_h0, linha1)
    linha1 += 1
    linha1 = escrever_barras(f"Top {len(top_h1)} barras mais persistentes — H1 (laços/buracos)", top_h1, linha1)
    linha1 += 1
    linha1 = escrever_barras(f"Top {len(top_h2)} barras mais persistentes — H2 (vazios/cavidades)", top_h2, linha1)
    linha1 += 1

    # ---- concursos usados como landmarks nesta execução ----
    bloco_titulo(f"Concursos usados como landmarks na filtração desta execução ({len(concursos_landmarks)})",
                 linha1, 10)
    linha1 += 1
    texto_landmarks = ", ".join(str(c) for c in sorted(concursos_landmarks)[:200])
    if len(concursos_landmarks) > 200:
        texto_landmarks += " ... (lista truncada na exibição; todos foram usados no cálculo)"
    ws.cell(row=linha1, column=1, value=texto_landmarks)
    ws.merge_cells(f"A{linha1}:N{linha1}")
    ws.cell(row=linha1, column=1).alignment = Alignment(wrap_text=True)
    linha1 += 3

    # ---- tabela de cache (marcador + dados) ----
    linha_marcador = linha1
    ws.cell(row=linha_marcador, column=1, value=MARCADOR_TABELA)
    header_row = linha_marcador + 1
    colunas_cache = ["concurso", "data", "dezenas"] + CAMPOS_VETOR
    for c, hcol in enumerate(colunas_cache, start=1):
        cell = ws.cell(row=header_row, column=c, value=hcol)
        cell.font = hdr_font
        cell.fill = hdr_fill

    df_final = df_total.sort_values("concurso", ascending=False).reset_index(drop=True)
    for r_idx, row in df_final.iterrows():
        r = header_row + 1 + r_idx
        for c_idx, col in enumerate(colunas_cache, start=1):
            val = row[col]
            if isinstance(val, (np.floating, float)):
                val = round(float(val), 4)
            elif isinstance(val, (np.integer,)):
                val = int(val)
            ws.cell(row=r, column=c_idx, value=val)

    for c in range(1, 17):
        ws.column_dimensions[get_column_letter(c)].width = 15
    ws.column_dimensions["B"].width = 24

    wb.save(CHUTES_PATH)
    print(f"[OK] Aba '{ABA_NOME}' gravada com sucesso em: {CHUTES_PATH}")
    print(f"[OK] {len(df_total)} concursos na nuvem | {len(hist_novos)} novos processados | "
          f"H0={len(h0_barras)} barras, H1={n_loops_h1} barras, H2={n_vazios_h2} barras.")


if __name__ == "__main__":
    main()


# [DEST-FIX] copia o CHUTES principal para o Resultado/ (mantem os dois em sincronia)
def _copiar_para_resultado():
    try:
        import shutil as _sh
        if CHUTES_PATH.exists():
            RESULTADO_PATH.parent.mkdir(parents=True, exist_ok=True)
            _sh.copy2(CHUTES_PATH, RESULTADO_PATH)
    except Exception:
        pass

try:
    _copiar_para_resultado()
except Exception:
    pass
