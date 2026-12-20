#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
experimento_geometria_m.py
============================================================
"1 - Sorteio multiplicado" — Experimento de assinatura geométrica
da Mega-Sena.

O que este script faz (sozinho, do início ao fim):

  1. Lê o histórico completo de concursos em
     pre_processados/dados_brutos/historico_mega_sena.xlsx

  2. Para CADA concurso do histórico, calcula os 15 modelos de M
     descritos no experimento (soma, produto, numerologia, potência,
     distâncias, centro de massa, momento de inércia, entropia
     espacial, grafo/MST, autovalores da matriz de distâncias,
     hull convexo/fractal, FFT, tensor de inércia, curvatura e a
     "impressão digital" combinada M15).

  3. Usa a fórmula do "desenho" descrita no texto original:

         f(n) = (n * M) mod 250

     conectando cada ponto n ao ponto f(n) num círculo de 250
     posições — e gera os 15 desenhos (um por modelo), calculados
     sobre o concurso mais recente do histórico.

  4. Aplica as 6 ideias de análise pedidas sobre o conjunto de
     desenhos/assinaturas de TODOS os concursos:
       Ideia 1 - Assinatura geométrica -> agrupamento em famílias
       Ideia 2 - Evolução geométrica   -> cadeia de famílias no tempo
       Ideia 3 - Campo de força        -> PCA 2D (trajetória)
       Ideia 4 - Assinatura dinâmica   -> estatísticas do vetor M
       Ideia 5 - Impressão digital     -> métricas geométricas finas
                                           dos 15 desenhos de referência
       Ideia 6 - Pipeline combinado    -> teste qui-quadrado de
                                           dependência entre famílias
                                           consecutivas

  5. Grava tudo em uma ABA NOVA ("Experimento_Geometria_M") dentro de
         Machine_Learning_2/Resultado/CHUTES_MEGA_SENA.xlsx
     sem apagar nenhuma das abas já existentes nesse arquivo.

Basta executar:

    python experimento_geometria_m.py

O script localiza sozinho a raiz do projeto (procura pelas pastas
"Resultado" e "pre_processados/dados_brutos") a partir da própria
localização do arquivo .py — não é necessário editar nada.
============================================================
"""

from __future__ import annotations

import io
import math
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection

from scipy.spatial import ConvexHull, distance
from scipy.sparse.csgraph import minimum_spanning_tree
from scipy.stats import chi2_contingency

from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA

from openpyxl import load_workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.utils import get_column_letter
from openpyxl.styles import Font, PatternFill, Alignment

# ============================================================
# 0) LOCALIZAÇÃO DO PROJETO
# ============================================================

def encontrar_raiz_projeto() -> Path:
    """Procura, a partir da pasta deste script (e de alguns pais),
    o diretório que contém 'Resultado/CHUTES_MEGA_SENA.xlsx' e
    'pre_processados/dados_brutos/historico_mega_sena.xlsx'."""
    aqui = Path(__file__).resolve().parent
    candidatos = [aqui, aqui.parent, aqui.parent.parent, aqui.parent.parent.parent, Path.cwd()]

    def valido(p: Path) -> bool:
        return (p / "Resultado" / "CHUTES_MEGA_SENA.xlsx").exists() and \
               (p / "pre_processados" / "dados_brutos" / "historico_mega_sena.xlsx").exists()

    for c in candidatos:
        if valido(c):
            return c
        # procura também um filho chamado Machine_Learning_2
        alvo = c / "Machine_Learning_2"
        if valido(alvo):
            return alvo

    # busca ampla (até 4 níveis) como último recurso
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
        "Coloque este script dentro da pasta do projeto (ex: em .../Machine_Learning_2/src/) "
        "ou em qualquer lugar dentro da árvore do projeto."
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
ABA_NOME = "Experimento_Geometria_M"
MOD = 250  # módulo usado em f(n) = (n * M) mod 250, conforme o texto original

print(f"[INFO] Raiz do projeto detectada : {RAIZ}")
print(f"[INFO] Histórico                 : {HIST_PATH}")
print(f"[INFO] Excel de destino          : {CHUTES_PATH}")

NOMES_FORMULAS = {
    1:  "Soma dos números",
    2:  "Multiplicação dos números",
    3:  "Numerologia do dia x soma",
    4:  "Potência (concurso x dezenas)",
    5:  "Distâncias entre dezenas (potenciadas)",
    6:  "Centro de massa da cartela",
    7:  "Momento de inércia",
    8:  "Entropia espacial (quadrantes)",
    9:  "Grafo completo / MST",
    10: "Autovalores da matriz de distâncias",
    11: "Hull convexo (fractal: área x perímetro x densidade)",
    12: "Frequências (FFT das dezenas)",
    13: "Tensor de inércia (orientação)",
    14: "Curvatura do percurso",
    15: "Impressão digital combinada (mistura não linear)",
}


# ============================================================
# 1) LEITURA DO HISTÓRICO
# ============================================================

def carregar_historico() -> pd.DataFrame:
    df = pd.read_excel(HIST_PATH, sheet_name=0)
    col_conc = "Concurso"
    col_data = "Data Sorteio"
    col_dez = "Números Sorteados"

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
# 2) GEOMETRIA DA CARTELA E OS 15 MODELOS DE M
# ============================================================

def posicao_cartela(numero: int) -> tuple[float, float]:
    """Cartela padrão da Mega-Sena: 10 colunas x 6 linhas (1..60)."""
    n = numero - 1
    x = n % 10
    y = n // 10
    return float(x), float(y)


def raiz_digital(n: int) -> int:
    """Numerologia: reduz um número à sua raiz digital (1-9, ou 0)."""
    n = abs(int(n))
    if n == 0:
        return 0
    r = n % 9
    return 9 if r == 0 else r


def calcular_M_e_geometria(dezenas: list[int], concurso: int, data: datetime) -> dict:
    """Calcula, a partir de UM concurso, os 15 valores de M e também
    as métricas geométricas intermediárias (reaproveitadas na Ideia 5)."""

    d = sorted(dezenas)
    pts = np.array([posicao_cartela(x) for x in d])
    xs, ys = pts[:, 0], pts[:, 1]

    soma = sum(d)
    produto = 1
    for v in d:
        produto *= v

    diffs = [d[i + 1] - d[i] for i in range(5)]

    Cx, Cy = float(xs.mean()), float(ys.mean())
    angulo = math.atan2(Cy, Cx)
    raios = np.sqrt((xs - Cx) ** 2 + (ys - Cy) ** 2)
    raio_medio = float(raios.mean())

    I_inercia = float(np.sum(raios ** 2))

    # --- entropia espacial (4 quadrantes da cartela 10x6) ---
    contagem = np.zeros(4)
    for x, y in pts:
        idx = (1 if x >= 5 else 0) + (2 if y >= 3 else 0)
        contagem[idx] += 1
    probs = contagem / 6.0
    entropia = float(-sum(p * math.log2(p) for p in probs if p > 0))

    # --- grafo completo / MST ---
    Dmat = distance.squareform(distance.pdist(pts))
    triu = Dmat[np.triu_indices(6, k=1)]
    media_aresta = float(triu.mean())
    desvio_aresta = float(triu.std())
    mst = minimum_spanning_tree(Dmat)
    peso_mst = float(mst.sum())
    grau_medio = 2 * 5 / 6.0  # MST com 6 nós tem 5 arestas

    # --- autovalores da matriz de distâncias ---
    autovalores = sorted(np.linalg.eigvalsh(Dmat), reverse=True)
    lam1, lam2, lam3 = float(autovalores[0]), float(autovalores[1]), float(autovalores[2])

    # --- hull convexo / fractal ---
    try:
        hull = ConvexHull(pts)
        area = float(hull.volume)       # em 2D, 'volume' = área
        perimetro = float(hull.area)    # em 2D, 'area' = perímetro
    except Exception:
        area = 0.01
        perimetro = float(triu.sum())
    densidade = 6.0 / area if area > 0 else 0.0

    # --- FFT das dezenas (sinal) ---
    espectro = np.abs(np.fft.fft(np.array(d, dtype=float)))
    top5 = sorted(espectro, reverse=True)[:5]
    energia_fft = float(sum(v ** 2 for v in top5))

    # --- tensor de inércia 2D ---
    Ixx = float(np.sum((xs - Cx) ** 2))
    Iyy = float(np.sum((ys - Cy) ** 2))
    Ixy = float(-np.sum((xs - Cx) * (ys - Cy)))
    tensor = np.array([[Ixx, Ixy], [Ixy, Iyy]])
    tvals, tvecs = np.linalg.eigh(tensor)
    maior_autoval_tensor = float(tvals.max())
    vetor_dominante = tvecs[:, int(np.argmax(tvals))]
    orientacao_deg = float(math.degrees(math.atan2(vetor_dominante[1], vetor_dominante[0])) % 180)

    # --- curvatura do percurso (pontos em ordem crescente) ---
    vecs = pts[1:] - pts[:-1]
    angulos_seg = np.arctan2(vecs[:, 1], vecs[:, 0])
    curvaturas = np.diff(angulos_seg)
    curvatura_soma_sq = float(np.sum(curvaturas ** 2)) if len(curvaturas) else 0.0

    # --- simetria (reflexão em torno do centróide) ---
    refletidos = 2 * np.array([Cx, Cy]) - pts
    dist_sim = []
    for p in pts:
        dmin = min(np.linalg.norm(p - q) for q in refletidos)
        dist_sim.append(dmin)
    simetria = float(1.0 / (1.0 + np.mean(dist_sim)))

    # ================== OS 15 MODELOS DE M ==================
    M1 = soma % MOD
    M2 = produto % MOD

    dia = data.day
    numerologia = raiz_digital(dia)
    M3 = (numerologia * soma) % MOD

    M4 = int(sum(d[i] ** ((i % 4) + 2) for i in range(6)) + concurso) % MOD

    M5 = int(sum(diffs[i] ** (i + 2) for i in range(len(diffs)))) % MOD

    M6 = int(math.floor(Cx ** 2 + Cy ** 3 + raio_medio ** 2 + angulo)) % MOD

    M7 = int(math.floor(I_inercia * 100)) % MOD

    M8 = int(math.floor(entropia * 1000)) % MOD

    M9 = int(math.floor((media_aresta + desvio_aresta + peso_mst + grau_medio) * 10)) % MOD

    M10 = int(math.floor(lam1 + 2 * lam2 + 5 * lam3)) % MOD

    M11 = int(math.floor(area * perimetro * densidade)) % MOD

    M12 = int(math.floor(energia_fft)) % MOD

    M13 = int(math.floor(orientacao_deg + maior_autoval_tensor * 10)) % MOD

    M14 = int(math.floor(curvatura_soma_sq * 100)) % MOD

    M15 = int(math.floor(
        37 * I_inercia + 19 * area + 13 * perimetro + 29 * lam1 +
        17 * energia_fft + 31 * entropia + 23 * curvatura_soma_sq +
        11 * (simetria * 100)
    )) % MOD

    Ms = [M1, M2, M3, M4, M5, M6, M7, M8, M9, M10, M11, M12, M13, M14, M15]

    return {
        "concurso": concurso, "data": data, "dezenas": d,
        "Ms": Ms,
        "I_inercia": I_inercia, "area": area, "perimetro": perimetro,
        "lam1": lam1, "energia_fft": energia_fft, "entropia": entropia,
        "curvatura": curvatura_soma_sq, "simetria": simetria,
    }


# ============================================================
# 3) O "DESENHO": f(n) = (n * M) mod 250
# ============================================================

def gerar_desenho_png(M: int, titulo: str, caminho_png: Path, mod: int = MOD) -> None:
    ns = np.arange(mod)
    fns = (ns * M) % mod
    ang = 2 * np.pi * ns / mod
    xs, ys = np.cos(ang), np.sin(ang)

    segs = np.stack([
        np.stack([xs, ys], axis=1),
        np.stack([xs[fns], ys[fns]], axis=1),
    ], axis=1)

    fig, ax = plt.subplots(figsize=(3.6, 3.6), dpi=90)
    lc = LineCollection(segs, linewidths=0.35, colors="#2b5797", alpha=0.55)
    ax.add_collection(lc)
    ax.set_xlim(-1.15, 1.15)
    ax.set_ylim(-1.15, 1.15)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title(titulo, fontsize=8)
    fig.tight_layout(pad=0.2)
    fig.savefig(caminho_png, facecolor="white")
    plt.close(fig)


def impressao_digital_desenho(M: int, mod: int = MOD) -> dict:
    """Ideia 5: métricas geométricas finas extraídas do desenho f(n)=(n*M) mod 250."""
    g = math.gcd(M, mod) if M != 0 else mod
    maior_ciclo = mod // g if g else mod
    simetria_radial = g

    ns = np.arange(mod)
    fns = (ns * M) % mod
    ang = 2 * np.pi * ns / mod
    xs, ys = np.cos(ang), np.sin(ang)
    p0 = np.stack([xs, ys], axis=1)
    p1 = np.stack([xs[fns], ys[fns]], axis=1)
    comprimentos = np.linalg.norm(p1 - p0, axis=1)

    comp_medio = float(comprimentos.mean())
    comp_desvio = float(comprimentos.std())
    energia = float(np.sum(comprimentos ** 2))

    # complexidade: entropia do histograma de comprimentos de corda
    hist, _ = np.histogram(comprimentos, bins=20, range=(0, 2), density=False)
    probs = hist / hist.sum() if hist.sum() > 0 else hist
    complexidade = float(-sum(p * math.log2(p) for p in probs if p > 0))

    # dimensão fractal aproximada (box counting) sobre pontos amostrados nas cordas
    amostras = []
    t = np.linspace(0, 1, 12)
    for a, b in zip(p0, p1):
        for tt in t:
            amostras.append(a * (1 - tt) + b * tt)
    amostras = np.array(amostras)
    amostras01 = (amostras + 1.15) / 2.3  # normaliza para [0,1]

    tamanhos = [0.5, 0.25, 0.125, 0.0625, 0.03125]
    contagens = []
    for s in tamanhos:
        celulas = set()
        idx = np.floor(amostras01 / s).astype(int)
        for row in idx:
            celulas.add((row[0], row[1]))
        contagens.append(len(celulas))
    logs_inv_s = np.log(1.0 / np.array(tamanhos))
    logs_n = np.log(np.array(contagens, dtype=float))
    if len(set(tamanhos)) > 1:
        dimensao_fractal = float(np.polyfit(logs_inv_s, logs_n, 1)[0])
    else:
        dimensao_fractal = 0.0

    return {
        "gcd": g, "maior_ciclo": maior_ciclo, "simetria_radial": simetria_radial,
        "comp_medio": comp_medio, "comp_desvio": comp_desvio,
        "energia": energia, "complexidade": complexidade,
        "dimensao_fractal": dimensao_fractal,
    }


# ============================================================
# 4) PIPELINE PRINCIPAL
# ============================================================

def main():
    hist = carregar_historico()
    print(f"[INFO] {len(hist)} concursos carregados ({hist['concurso'].min()} a {hist['concurso'].max()}).")

    # ---- calcula M1..M15 + geometria intermediária para TODOS os concursos ----
    linhas = []
    for _, row in hist.iterrows():
        r = calcular_M_e_geometria(row["dezenas"], row["concurso"], row["data"])
        linhas.append(r)

    concursos = [r["concurso"] for r in linhas]
    datas = [r["data"] for r in linhas]
    dezenas_str = [", ".join(f"{n:02d}" for n in r["dezenas"]) for r in linhas]
    matriz_M = np.array([r["Ms"] for r in linhas], dtype=float)  # (N, 15)

    df_m = pd.DataFrame(matriz_M, columns=[f"M{i}" for i in range(1, 16)])
    df_m.insert(0, "concurso", concursos)
    df_m.insert(1, "data", [d.strftime("%d/%m/%Y") for d in datas])
    df_m.insert(2, "dezenas", dezenas_str)

    # ---- concurso de referência para os 15 desenhos = concurso mais recente ----
    idx_ref = int(np.argmax(concursos))
    concurso_ref = concursos[idx_ref]
    M_ref = matriz_M[idx_ref]
    print(f"[INFO] Concurso de referência para os 15 desenhos: {concurso_ref}")

    # ---- gera os 15 desenhos (PNG temporários) ----
    tmpdir = Path(tempfile.mkdtemp(prefix="desenhos_M_"))
    caminhos_png = []
    for i in range(1, 16):
        Mi = int(M_ref[i - 1])
        titulo = f"Modelo {i}: {NOMES_FORMULAS[i]}\nM={Mi} (concurso {concurso_ref})"
        caminho = tmpdir / f"modelo_{i:02d}.png"
        gerar_desenho_png(Mi, titulo, caminho)
        caminhos_png.append(caminho)
    print(f"[INFO] 15 desenhos gerados em {tmpdir}")

    # ---- Ideia 5: impressão digital dos 15 desenhos de referência ----
    fingerprints = [impressao_digital_desenho(int(M_ref[i - 1])) for i in range(1, 16)]

    # ---- Ideia 1: assinatura geométrica -> famílias (clusterização) ----
    scaler = StandardScaler()
    matriz_z = scaler.fit_transform(matriz_M)
    n_familias = min(6, len(df_m))
    km = KMeans(n_clusters=n_familias, n_init=10, random_state=42)
    familias = km.fit_predict(matriz_z)
    df_m["familia"] = familias

    # ---- Ideia 3: campo de força -> PCA 2D (trajetória cronológica) ----
    pca = PCA(n_components=2, random_state=42)
    coords = pca.fit_transform(matriz_z)
    df_m["pc1"] = coords[:, 0]
    df_m["pc2"] = coords[:, 1]

    # ---- Ideia 4: assinatura dinâmica (estatísticas do vetor M por concurso) ----
    def entropia_vetor(v):
        s = v.sum()
        if s <= 0:
            return 0.0
        p = v / s
        return float(-sum(pi * math.log2(pi) for pi in p if pi > 0))

    df_m["M_media"] = matriz_M.mean(axis=1)
    df_m["M_desvio"] = matriz_M.std(axis=1)
    df_m["M_amplitude"] = matriz_M.max(axis=1) - matriz_M.min(axis=1)
    df_m["M_entropia"] = [entropia_vetor(matriz_M[i]) for i in range(len(matriz_M))]

    # ---- Ideia 2: evolução geométrica -> matriz de transição entre famílias ----
    seq = df_m.sort_values("concurso")["familia"].to_numpy()
    matriz_transicao = np.zeros((n_familias, n_familias), dtype=int)
    for a, b in zip(seq[:-1], seq[1:]):
        matriz_transicao[a, b] += 1

    # ---- Ideia 6: pipeline combinado -> teste qui-quadrado de dependência ----
    try:
        tabela_valida = matriz_transicao[matriz_transicao.sum(axis=1) > 0]
        tabela_valida = tabela_valida[:, matriz_transicao.sum(axis=0) > 0]
        chi2, p_valor, dof, esperado = chi2_contingency(tabela_valida + 1e-9)
    except Exception as e:
        chi2, p_valor, dof = float("nan"), float("nan"), 0
        print(f"[AVISO] Não foi possível calcular o qui-quadrado: {e}")

    # ============================================================
    # 5) GRAVA TUDO NA ABA NOVA DO CHUTES_MEGA_SENA.xlsx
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

    def bloco_titulo(texto, celula):
        ws[celula] = texto
        ws[celula].font = sub_font
        ws[celula].fill = sub_fill

    ws["A1"] = "Experimento: Sorteio Multiplicado — Assinatura Geométrica (M) da Mega-Sena"
    ws["A1"].font = titulo_font
    ws["A2"] = f"Gerado em {datetime.now().strftime('%d/%m/%Y %H:%M')} | " \
               f"{len(df_m)} concursos analisados ({df_m['concurso'].min()} a {df_m['concurso'].max()}) | " \
               f"f(n) = (n × M) mod {MOD}"
    ws["A2"].font = Font(italic=True, size=9, color="555555")

    # ---- bloco: tabela dos 15 modelos ----
    bloco_titulo("Tabela dos 15 modelos de M (valor calculado no concurso de referência)", "A4")
    ws.merge_cells("A4:D4")
    headers1 = ["Modelo", "Nome", f"M (concurso {concurso_ref})", "Fórmula (resumo)"]
    for c, h in enumerate(headers1, start=1):
        cell = ws.cell(row=5, column=c, value=h)
        cell.font = hdr_font
        cell.fill = hdr_fill

    formulas_resumo = {
        1: "M = soma(dezenas) mod 250",
        2: "M = produto(dezenas) mod 250",
        3: "M = raiz_digital(dia) x soma mod 250",
        4: "M = soma(dezena^(pos)) + concurso, mod 250",
        5: "M = soma(distancia^posicao) mod 250",
        6: "M = floor(Cx²+Cy³+raio²+angulo) mod 250",
        7: "M = floor(I_inercia x 100) mod 250",
        8: "M = floor(entropia_espacial x 1000) mod 250",
        9: "M = floor((media+desvio+MST+grau) x 10) mod 250",
        10: "M = floor(λ1+2λ2+5λ3) mod 250",
        11: "M = floor(area x perimetro x densidade) mod 250",
        12: "M = floor(energia_FFT) mod 250",
        13: "M = floor(orientacao+maior_autovalor x 10) mod 250",
        14: "M = floor(curvatura² x 100) mod 250",
        15: "M = floor(mistura nao linear 8 metricas) mod 250",
    }
    for i in range(1, 16):
        r = 5 + i
        ws.cell(row=r, column=1, value=i)
        ws.cell(row=r, column=2, value=NOMES_FORMULAS[i])
        ws.cell(row=r, column=3, value=int(M_ref[i - 1]))
        ws.cell(row=r, column=4, value=formulas_resumo[i])

    # ---- bloco: Ideia 5 — impressão digital dos 15 desenhos ----
    linha0 = 22
    bloco_titulo("Ideia 5 — Impressão digital geométrica dos 15 desenhos (concurso de referência)", f"A{linha0}")
    ws.merge_cells(f"A{linha0}:I{linha0}")
    headers5 = ["Modelo", "M", "gcd(M,250)", "Maior ciclo", "Simetria radial",
                "Comp. médio corda", "Desvio comp.", "Energia", "Complexidade (entropia)", "Dim. fractal"]
    for c, h in enumerate(headers5, start=1):
        cell = ws.cell(row=linha0 + 1, column=c, value=h)
        cell.font = hdr_font
        cell.fill = hdr_fill
    for i in range(1, 16):
        fp = fingerprints[i - 1]
        r = linha0 + 1 + i
        ws.cell(row=r, column=1, value=i)
        ws.cell(row=r, column=2, value=int(M_ref[i - 1]))
        ws.cell(row=r, column=3, value=fp["gcd"])
        ws.cell(row=r, column=4, value=fp["maior_ciclo"])
        ws.cell(row=r, column=5, value=fp["simetria_radial"])
        ws.cell(row=r, column=6, value=round(fp["comp_medio"], 4))
        ws.cell(row=r, column=7, value=round(fp["comp_desvio"], 4))
        ws.cell(row=r, column=8, value=round(fp["energia"], 2))
        ws.cell(row=r, column=9, value=round(fp["complexidade"], 4))
        ws.cell(row=r, column=10, value=round(fp["dimensao_fractal"], 4))

    # ---- bloco: Ideia 2 — matriz de transição entre famílias ----
    linha1 = 40
    bloco_titulo("Ideia 2 — Evolução geométrica: matriz de transição entre famílias (todo o histórico)", f"A{linha1}")
    ws.merge_cells(f"A{linha1}:H{linha1}")
    ws.cell(row=linha1 + 1, column=1, value="de \\ para")
    ws.cell(row=linha1 + 1, column=1).font = hdr_font
    for j in range(n_familias):
        cell = ws.cell(row=linha1 + 1, column=2 + j, value=f"Família {j}")
        cell.font = hdr_font
        cell.fill = hdr_fill
    for i in range(n_familias):
        cell = ws.cell(row=linha1 + 2 + i, column=1, value=f"Família {i}")
        cell.font = hdr_font
        cell.fill = hdr_fill
        for j in range(n_familias):
            ws.cell(row=linha1 + 2 + i, column=2 + j, value=int(matriz_transicao[i, j]))

    # ---- bloco: Ideia 6 — verificação estatística ----
    linha2 = linha1 + 3 + n_familias + 1
    bloco_titulo("Ideia 6 — Pipeline combinado: dependência entre famílias consecutivas (qui-quadrado)", f"A{linha2}")
    ws.merge_cells(f"A{linha2}:D{linha2}")
    ws.cell(row=linha2 + 1, column=1, value="Estatística qui-quadrado")
    ws.cell(row=linha2 + 1, column=2, value=round(float(chi2), 4) if chi2 == chi2 else "n/d")
    ws.cell(row=linha2 + 2, column=1, value="Graus de liberdade")
    ws.cell(row=linha2 + 2, column=2, value=int(dof) if dof else "n/d")
    ws.cell(row=linha2 + 3, column=1, value="p-valor")
    ws.cell(row=linha2 + 3, column=2, value=round(float(p_valor), 6) if p_valor == p_valor else "n/d")
    conclusao = ("p < 0.05: há indícios de que certas famílias tendem a suceder outras "
                 "com frequência acima do esperado por acaso."
                 if (p_valor == p_valor and p_valor < 0.05) else
                 "p >= 0.05: não há evidência estatística forte de dependência entre "
                 "famílias consecutivas nesta amostra.")
    ws.cell(row=linha2 + 4, column=1, value="Conclusão")
    ws.cell(row=linha2 + 4, column=2, value=conclusao)
    ws.merge_cells(f"B{linha2 + 4}:H{linha2 + 4}")

    # ---- bloco: os 15 desenhos ----
    linha3 = linha2 + 6
    bloco_titulo(f"Os 15 desenhos — f(n) = (n × M) mod {MOD}  |  concurso de referência: {concurso_ref}", f"A{linha3}")
    ws.merge_cells(f"A{linha3}:U{linha3}")

    linha_imgs_inicio = linha3 + 2
    col_positions = [1, 6, 11, 16, 21]   # A, F, K, P, U
    row_step = 17
    for i, png in enumerate(caminhos_png):
        col = col_positions[i % 5]
        row = linha_imgs_inicio + (i // 5) * row_step
        img = XLImage(str(png))
        img.width = 260
        img.height = 260
        cell_ref = f"{get_column_letter(col)}{row}"
        ws.add_image(img, cell_ref)

    linha_fim_imgs = linha_imgs_inicio + 3 * row_step + 2

    # ---- bloco: tabela completa por concurso (Ideias 1, 3, 4) ----
    linha4 = linha_fim_imgs
    bloco_titulo("Dados completos por concurso — M1..M15, Família (Ideia 1), PC1/PC2 (Ideia 3), "
                 "Assinatura dinâmica (Ideia 4)", f"A{linha4}")
    ws.merge_cells(f"A{linha4}:U{linha4}")

    colunas_finais = ["concurso", "data", "dezenas"] + [f"M{i}" for i in range(1, 16)] + \
                     ["familia", "pc1", "pc2", "M_media", "M_desvio", "M_amplitude", "M_entropia"]
    header_row = linha4 + 1
    for c, h in enumerate(colunas_finais, start=1):
        cell = ws.cell(row=header_row, column=c, value=h)
        cell.font = hdr_font
        cell.fill = hdr_fill

    df_final = df_m.sort_values("concurso", ascending=False).reset_index(drop=True)
    for r_idx, row in df_final.iterrows():
        r = header_row + 1 + r_idx
        for c_idx, col in enumerate(colunas_finais, start=1):
            val = row[col]
            if isinstance(val, (np.floating,)):
                val = round(float(val), 4)
            elif isinstance(val, (np.integer,)):
                val = int(val)
            ws.cell(row=r, column=c_idx, value=val)

    # larguras de coluna básicas
    for c in range(1, 22):
        ws.column_dimensions[get_column_letter(c)].width = 14
    ws.column_dimensions["B"].width = 26
    ws.column_dimensions["C"].width = 20
    ws.column_dimensions["D"].width = 34

    wb.save(CHUTES_PATH)
    print(f"[OK] Aba '{ABA_NOME}' gravada com sucesso em: {CHUTES_PATH}")
    print(f"[OK] {len(df_m)} concursos, 15 modelos de M, {n_familias} famílias, "
          f"15 desenhos embutidos, 6 ideias de análise aplicadas.")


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
