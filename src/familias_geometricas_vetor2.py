#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
familias_geometricas_vetor.py
============================================================
"2 - Famílias (multiplicador / vetor geométrico)"

Hipótese estudada (descritiva, não preditiva):
    "Se dois concursos possuem geometrias semelhantes, talvez
     pertençam à mesma família estrutural."

Isso NÃO prevê a Mega-Sena (cada sorteio é independente) — é apenas
uma forma de classificar e comparar concursos pela FORMA que as 6
dezenas desenham na cartela, esquecendo os números em si.

O que este script faz, sozinho, do início ao fim:

  1. Lê o histórico completo em
     pre_processados/dados_brutos/historico_mega_sena.xlsx

  2. Para cada concurso, converte as 6 dezenas em 6 pontos (x,y) na
     cartela 10x6 (exatamente como no exemplo: dezena 5 -> (5,1),
     dezena 58 -> (8,6), etc.) e calcula um VETOR GEOMÉTRICO com:
         - área do hull convexo
         - centro de massa (centroX, centroY)
         - largura, altura, razão largura/altura
         - densidade (pontos / área)
         - inclinação do eixo principal (graus)
         - número de triângulos não degenerados
         - número de pares de pontos próximos
         - número de diagonais do hull convexo
         - distância média / maior / menor entre pontos
         - perímetro do hull convexo
         - simetria horizontal, vertical e diagonal

  3. Compara TODOS os concursos entre si usando o vetor geométrico
     (em vez de comparar números): distância Euclidiana (padronizada)
     e similaridade por cosseno, exatamente como no exemplo dado
     (ex.: "Concurso 1250 x Concurso 2788 -> Similaridade 97%").

  4. Agrupa os concursos em FAMÍLIAS ESTRUTURAIS (K-Means sobre o
     vetor padronizado) e, para cada concurso, aponta o concurso
     historicamente mais parecido (vizinho mais próximo) com o
     percentual de similaridade.

  5. Grava tudo em uma ABA NOVA ("Familias_Geometricas_Vetor") dentro
     de Machine_Learning_2/Resultado/CHUTES_MEGA_SENA.xlsx, sem
     apagar nenhuma aba já existente nesse arquivo.

Basta executar:

    python familias_geometricas_vetor.py

O script localiza sozinho a raiz do projeto a partir da própria
localização deste arquivo .py — não é necessário editar nada.
============================================================
"""

from __future__ import annotations

import math
from datetime import datetime
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

from scipy.spatial import ConvexHull

from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.neighbors import NearestNeighbors
from sklearn.metrics.pairwise import cosine_similarity

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from openpyxl.styles import Font, PatternFill

# ============================================================
# 0) LOCALIZAÇÃO DO PROJETO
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
ABA_NOME = "Familias_Geometricas_Vetor"
N_FAMILIAS = 12
TOP_PARES = 40  # quantos pares mais parecidos de todo o histórico mostrar

print(f"[INFO] Raiz do projeto detectada : {RAIZ}")
print(f"[INFO] Histórico                 : {HIST_PATH}")
print(f"[INFO] Excel de destino          : {CHUTES_PATH}")


# ============================================================
# 1) LEITURA DO HISTÓRICO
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
# 2) CARTELA E VETOR GEOMÉTRICO
# ============================================================

def posicao_cartela(numero: int) -> tuple[float, float]:
    """Cartela 10x6 (colunas 1-10, linhas 1-6). Ex.: 5 -> (5,1), 58 -> (8,6)."""
    n = numero - 1
    x = (n % 10) + 1
    y = (n // 10) + 1
    return float(x), float(y)


def _reflexao_simetria(pts: np.ndarray, reflexo: np.ndarray) -> float:
    """Score de simetria (0 a 1): quão perto cada ponto refletido fica
    de algum ponto original. 1 = perfeitamente simétrico."""
    dists = []
    for p in reflexo:
        dmin = float(np.min(np.linalg.norm(pts - p, axis=1)))
        dists.append(dmin)
    return float(1.0 / (1.0 + np.mean(dists)))


def vetor_geometrico(dezenas: list[int]) -> dict:
    d = sorted(dezenas)
    pts = np.array([posicao_cartela(x) for x in d])
    xs, ys = pts[:, 0], pts[:, 1]

    centro_x, centro_y = float(xs.mean()), float(ys.mean())
    largura = float(xs.max() - xs.min())
    altura = float(ys.max() - ys.min())
    largura_segura = largura if largura > 1e-9 else 1e-9
    altura_segura = altura if altura > 1e-9 else 1e-9
    razao_largura_altura = float(largura_segura / altura_segura)

    # --- hull convexo (área, perímetro, nº de vértices/diagonais) ---
    try:
        hull = ConvexHull(pts)
        area_hull = float(hull.volume)      # 2D: 'volume' = área
        perimetro = float(hull.area)        # 2D: 'area' = perímetro
        h = len(hull.vertices)
    except Exception:
        area_hull = largura_segura * altura_segura * 0.5
        perimetro = float(2 * (largura + altura))
        h = 3
    num_diagonais = int(h * (h - 3) // 2) if h >= 4 else 0
    densidade = float(6.0 / area_hull) if area_hull > 1e-9 else 0.0

    # --- inclinação do eixo principal (PCA / covariância) ---
    cov = np.cov((xs - centro_x), (ys - centro_y))
    autovalores, autovetores = np.linalg.eigh(cov)
    vetor_dom = autovetores[:, int(np.argmax(autovalores))]
    inclinacao_graus = float(math.degrees(math.atan2(vetor_dom[1], vetor_dom[0])) % 180)

    # --- distâncias entre os 15 pares de pontos ---
    pares = list(combinations(range(6), 2))
    distancias = np.array([np.linalg.norm(pts[i] - pts[j]) for i, j in pares])
    dist_media = float(distancias.mean())
    dist_maxima = float(distancias.max())
    dist_minima = float(distancias.min())

    # --- pares "próximos" (mais perto que a metade da distância média) ---
    limiar_proximidade = 0.5 * dist_media
    num_pares_proximos = int(np.sum(distancias <= limiar_proximidade))

    # --- número de triângulos não degenerados (dos C(6,3)=20 possíveis) ---
    num_triangulos = 0
    for a, b, c in combinations(range(6), 3):
        area_tri = 0.5 * abs(
            (pts[b][0] - pts[a][0]) * (pts[c][1] - pts[a][1]) -
            (pts[c][0] - pts[a][0]) * (pts[b][1] - pts[a][1])
        )
        if area_tri > 1e-6:
            num_triangulos += 1

    # --- simetrias (reflexão em torno do centro de massa) ---
    refl_h = np.stack([xs, 2 * centro_y - ys], axis=1)   # espelha em y (eixo horizontal)
    refl_v = np.stack([2 * centro_x - xs, ys], axis=1)   # espelha em x (eixo vertical)
    refl_d = np.stack([centro_x + (ys - centro_y), centro_y + (xs - centro_x)], axis=1)  # diagonal 45°

    simetria_horizontal = _reflexao_simetria(pts, refl_h)
    simetria_vertical = _reflexao_simetria(pts, refl_v)
    simetria_diagonal = _reflexao_simetria(pts, refl_d)

    return {
        "area_hull": area_hull,
        "centro_x": centro_x, "centro_y": centro_y,
        "largura": largura, "altura": altura,
        "razao_largura_altura": razao_largura_altura,
        "densidade": densidade,
        "inclinacao_graus": inclinacao_graus,
        "num_triangulos": num_triangulos,
        "num_pares_proximos": num_pares_proximos,
        "num_diagonais": num_diagonais,
        "dist_media": dist_media, "dist_maxima": dist_maxima, "dist_minima": dist_minima,
        "perimetro": perimetro,
        "simetria_horizontal": simetria_horizontal,
        "simetria_vertical": simetria_vertical,
        "simetria_diagonal": simetria_diagonal,
    }


CAMPOS_VETOR = [
    "area_hull", "centro_x", "centro_y", "largura", "altura", "razao_largura_altura",
    "densidade", "inclinacao_graus", "num_triangulos", "num_pares_proximos",
    "num_diagonais", "dist_media", "dist_maxima", "dist_minima", "perimetro",
    "simetria_horizontal", "simetria_vertical", "simetria_diagonal",
]


# ============================================================
# 3) PIPELINE PRINCIPAL
# ============================================================

def main():
    hist = carregar_historico()
    print(f"[INFO] {len(hist)} concursos carregados ({hist['concurso'].min()} a {hist['concurso'].max()}).")

    vetores = [vetor_geometrico(d) for d in hist["dezenas"]]
    df = pd.DataFrame(vetores)
    df.insert(0, "concurso", hist["concurso"].values)
    df.insert(1, "data", hist["data"].dt.strftime("%d/%m/%Y").values)
    df.insert(2, "dezenas", [", ".join(f"{n:02d}" for n in d) for d in hist["dezenas"]])

    X = df[CAMPOS_VETOR].to_numpy(dtype=float)
    scaler = StandardScaler()
    Xz = scaler.fit_transform(X)

    # ---- famílias estruturais (K-Means sobre o vetor padronizado) ----
    k = min(N_FAMILIAS, len(df))
    km = KMeans(n_clusters=k, n_init=10, random_state=42)
    df["familia"] = km.fit_predict(Xz)

    # ---- vizinho mais próximo (concurso mais parecido) de cada concurso ----
    nn = NearestNeighbors(n_neighbors=2, metric="euclidean").fit(Xz)
    dists, idxs = nn.kneighbors(Xz)
    dist_vizinho = dists[:, 1]                 # distância ao 1º vizinho != ele mesmo
    idx_vizinho = idxs[:, 1]
    dist_max_global = float(dist_vizinho.max()) if dist_vizinho.max() > 0 else 1.0
    # similaridade em % (100% = distância 0; decai conforme a distância padronizada cresce)
    similaridade_pct = 100.0 * np.exp(-(dist_vizinho ** 2) / (2 * (np.median(dist_vizinho) + 1e-9) ** 2))

    df["concurso_mais_similar"] = df["concurso"].to_numpy()[idx_vizinho]
    df["similaridade_pct"] = np.round(similaridade_pct, 1)

    # ---- top pares mais parecidos de todo o histórico (cosine similarity) ----
    print("[INFO] Calculando similaridade par-a-par (pode levar alguns segundos)...")
    sim_matrix = cosine_similarity(Xz)
    n = len(df)
    iu = np.triu_indices(n, k=1)
    sims = sim_matrix[iu]
    ordem = np.argsort(sims)[::-1][:TOP_PARES]
    linhas_i = iu[0][ordem]
    linhas_j = iu[1][ordem]
    top_pares = []
    for a, b in zip(linhas_i, linhas_j):
        top_pares.append({
            "concurso_A": int(df.iloc[a]["concurso"]),
            "concurso_B": int(df.iloc[b]["concurso"]),
            "dezenas_A": df.iloc[a]["dezenas"],
            "dezenas_B": df.iloc[b]["dezenas"],
            "familia_A": int(df.iloc[a]["familia"]),
            "familia_B": int(df.iloc[b]["familia"]),
            "similaridade_cosseno_pct": round(float(sim_matrix[a, b]) * 100, 2),
        })

    tamanhos_familia = df["familia"].value_counts().sort_index()

    # ============================================================
    # 4) GRAVA TUDO NA ABA NOVA DO CHUTES_MEGA_SENA.xlsx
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

    def bloco_titulo(texto, celula, ate_coluna):
        ws[celula] = texto
        ws[celula].font = sub_font
        ws[celula].fill = sub_fill
        linha = int("".join(ch for ch in celula if ch.isdigit()))
        ws.merge_cells(f"A{linha}:{get_column_letter(ate_coluna)}{linha}")

    ws["A1"] = "Famílias Geométricas — comparando concursos pela FORMA (não pelos números)"
    ws["A1"].font = titulo_font
    ws["A2"] = (f"Gerado em {datetime.now().strftime('%d/%m/%Y %H:%M')} | "
                f"{len(df)} concursos | {k} famílias (K-Means) | "
                "Hipótese descritiva: concursos com geometria semelhante -> mesma família estrutural "
                "(não é previsão, é classificação/comparação)")
    ws["A2"].font = Font(italic=True, size=9, color="555555")

    # ---- bloco: tamanho das famílias ----
    linha0 = 4
    bloco_titulo("Distribuição das famílias estruturais (K-Means sobre o vetor geométrico padronizado)", f"A{linha0}", 6)
    ws.cell(row=linha0 + 1, column=1, value="Família").font = hdr_font
    ws.cell(row=linha0 + 1, column=2, value="Qtde concursos").font = hdr_font
    ws.cell(row=linha0 + 1, column=1).fill = hdr_fill
    ws.cell(row=linha0 + 1, column=2).fill = hdr_fill
    for i, (fam, qtd) in enumerate(tamanhos_familia.items()):
        ws.cell(row=linha0 + 2 + i, column=1, value=int(fam))
        ws.cell(row=linha0 + 2 + i, column=2, value=int(qtd))

    # ---- bloco: top pares mais parecidos de todo o histórico ----
    linha1 = linha0 + 3 + k + 1
    bloco_titulo(f"Top {TOP_PARES} pares de concursos mais parecidos (por similaridade de cosseno do vetor geométrico)",
                 f"A{linha1}", 7)
    headers_pares = ["Concurso A", "Dezenas A", "Concurso B", "Dezenas B",
                      "Família A", "Família B", "Similaridade (%)"]
    for c, hd in enumerate(headers_pares, start=1):
        cell = ws.cell(row=linha1 + 1, column=c, value=hd)
        cell.font = hdr_font
        cell.fill = hdr_fill
    for i, par in enumerate(top_pares):
        r = linha1 + 2 + i
        ws.cell(row=r, column=1, value=par["concurso_A"])
        ws.cell(row=r, column=2, value=par["dezenas_A"])
        ws.cell(row=r, column=3, value=par["concurso_B"])
        ws.cell(row=r, column=4, value=par["dezenas_B"])
        ws.cell(row=r, column=5, value=par["familia_A"])
        ws.cell(row=r, column=6, value=par["familia_B"])
        ws.cell(row=r, column=7, value=par["similaridade_cosseno_pct"])

    # ---- bloco: tabela completa (vetor geométrico + família + vizinho mais parecido) ----
    linha2 = linha1 + 3 + TOP_PARES + 1
    bloco_titulo("Vetor geométrico completo por concurso, família e concurso mais parecido (vizinho mais próximo)",
                 f"A{linha2}", 24)

    colunas_finais = ["concurso", "data", "dezenas"] + CAMPOS_VETOR + \
                     ["familia", "concurso_mais_similar", "similaridade_pct"]
    header_row = linha2 + 1
    for c, hcol in enumerate(colunas_finais, start=1):
        cell = ws.cell(row=header_row, column=c, value=hcol)
        cell.font = hdr_font
        cell.fill = hdr_fill

    df_final = df.sort_values("concurso", ascending=False).reset_index(drop=True)
    for r_idx, row in df_final.iterrows():
        r = header_row + 1 + r_idx
        for c_idx, col in enumerate(colunas_finais, start=1):
            val = row[col]
            if isinstance(val, (np.floating,)):
                val = round(float(val), 4)
            elif isinstance(val, (np.integer,)):
                val = int(val)
            ws.cell(row=r, column=c_idx, value=val)

    for c in range(1, 25):
        ws.column_dimensions[get_column_letter(c)].width = 15
    ws.column_dimensions["B"].width = 24
    ws.column_dimensions["C"].width = 20

    wb.save(CHUTES_PATH)
    print(f"[OK] Aba '{ABA_NOME}' gravada com sucesso em: {CHUTES_PATH}")
    print(f"[OK] {len(df)} concursos, {len(CAMPOS_VETOR)} métricas geométricas por concurso, "
          f"{k} famílias, top {TOP_PARES} pares mais parecidos.")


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
