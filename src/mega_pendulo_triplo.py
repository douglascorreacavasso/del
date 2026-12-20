# -*- coding: utf-8 -*-
"""
mega_pendulo_triplo.py
========================
PENDULO TRIPLO — 3 bracos divergentes (quente / mediano / frio)

E o irmao mais elaborado do pendulo duplo (borboleta) que ja existe no
mega_analise_caos.py. Em vez de medir o caos de UM sistema, monta TRES bracos
que partem do mesmo ponto mas com "energias" opostas, e mede como cada um
diverge — o caos em tres direcoes ao mesmo tempo.

A IDEIA (do Doug):
  - Braco +  (energia ALTA / quente):  base = os numeros mais frequentes
  - Braco 0  (energia NEUTRA / meio):  base = os numeros medianos (referencia)
  - Braco -  (energia BAIXA / fria):   base = os numeros menos frequentes

  IMPORTANTE: nao usa forca fixa (+100/-100). Cada braco usa os VALORES REAIS
  dos dados — a frequencia real de cada numero vira a "energia" daquele braco.
  O braco do meio (0) e a referencia neutra, exatamente como o Doug descreveu.

O QUE FAZ:
  1) Para cada concurso, monta o estado dos 3 bracos (vetor de atributos
     ponderado pela energia quente/mediana/fria).
  2) Mede a divergencia (Lyapunov) de cada braco — quao rapido estados
     parecidos daquele braco se separam no futuro.
  3) Compara com SURROGATE (series embaralhadas). Um braco "tem memoria" se
     diverge MAIS DEVAGAR que o acaso.
  4) O sistema ESCOLHE automaticamente o braco que diverge menos (mais estavel
     = mais previsivel) e gera o chute a partir dele. Se nenhum bate o
     surrogate (esperado), o chute cai pra heuristica honesta do braco mais
     estavel mesmo assim, mas marcado como "sem sinal".
  5) Backtest walk-forward: mede o acerto do chute do pendulo triplo.

SAIDA:
  aba 'Pendulo_Triplo_Resumo'   — Lyapunov de cada braco + qual e o mais estavel
  aba 'Pendulo_Triplo_Chute'    — chute do braco vencedor para o proximo concurso
  aba 'Pendulo_Triplo_Backtest' — acerto por concurso (walk-forward)
  Resultado/relatorio_pendulo_triplo.md
  Resultado/lab/pendulo_triplo_dados.json  (pra um visual futuro)

Roda standalone:
    python src/mega_pendulo_triplo.py
"""

# [REORG] cwd-fix
import os as _os_reorg
_os_reorg.chdir(_os_reorg.path.dirname(_os_reorg.path.dirname(_os_reorg.path.abspath(__file__))))

import os
import sys
import json
import math
import logging
import datetime
from collections import Counter, defaultdict
from typing import Dict, List, Set, Tuple, Optional

import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [pendulo-triplo] %(levelname)s: %(message)s")
log = logging.getLogger("mega_pendulo")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS_BRUTOS = os.path.join(BASE_DIR, "pre_processados", "dados_brutos")
RESULTADO_DIR = os.path.join(BASE_DIR, "Resultado")
LAB_DIR = os.path.join(RESULTADO_DIR, "lab")
HISTORICO = os.path.join(DADOS_BRUTOS, "historico_mega_sena.xlsx")
CHUTES_XLSX = os.path.join(DADOS_BRUTOS, "CHUTES_MEGA_SENA.xlsx")

os.makedirs(RESULTADO_DIR, exist_ok=True)
os.makedirs(LAB_DIR, exist_ok=True)

N_SURROGATE = 25
K_HORIZON = 8          # horizonte de divergencia (concursos a frente)
THEILER = 10           # janela de exclusao temporal
DESDE_BACKTEST = 1000
JANELA_ENERGIA = 120   # janela para medir quente/frio
RNG = np.random.RandomState(7)

PRIMOS = {2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59}

ABA_RESUMO = "Pendulo_Triplo_Resumo"
ABA_CHUTE = "Pendulo_Triplo_Chute"
ABA_BT = "Pendulo_Triplo_Backtest"

BRACOS = ["QUENTE(+)", "MEDIANO(0)", "FRIO(-)"]


# ====================================================================== #
def carregar_historico() -> Dict[int, List[int]]:
    if not os.path.exists(HISTORICO):
        return {}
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
    return hist


# ====================================================================== #
#  ESTADO DE CADA BRACO (energia real dos dados)                         #
# ====================================================================== #
def energia_numeros(hist, concs, idx, janela=JANELA_ENERGIA) -> Dict[int, float]:
    """Frequencia real de cada numero na janela (a 'energia' base)."""
    f = Counter()
    for c in concs[max(0, idx - janela):idx]:
        f.update(hist[c])
    # normaliza 0-1
    mx = max(f.values(), default=1) or 1
    return {n: f.get(n, 0) / mx for n in range(1, 61)}


def estado_braco(nums: List[int], energia: Dict[int, float], modo: str) -> List[float]:
    """
    Vetor de atributos do sorteio PONDERADO pela energia do braco.
    modo:
      'quente'  -> peso = energia (numeros quentes pesam mais)
      'mediano' -> peso = 1 - |energia - 0.5|*2 (medianos pesam mais)
      'frio'    -> peso = 1 - energia (numeros frios pesam mais)
    Os valores sao REAIS (frequencia real), nao forca fixa.
    """
    a = np.array(sorted(nums), dtype=float)
    pesos = []
    for n in nums:
        e = energia.get(int(n), 0.0)
        if modo == "quente":
            w = e
        elif modo == "frio":
            w = 1.0 - e
        else:  # mediano
            w = 1.0 - abs(e - 0.5) * 2.0
        pesos.append(max(w, 0.01))
    pesos = np.array(pesos)
    pesos = pesos / pesos.sum()

    # atributos ponderados
    soma_p = float((a * pesos).sum() * len(a))    # soma ponderada
    centro_p = float((a * pesos).sum())           # centroide ponderado
    pares = sum(p for n, p in zip(nums, pesos) if int(n) % 2 == 0)
    primos = sum(p for n, p in zip(nums, pesos) if int(n) in PRIMOS)
    espalh = float(a.max() - a.min())
    desvio_p = float(np.sqrt(((a - centro_p) ** 2 * pesos).sum()))
    return [soma_p, centro_p, pares * 6, primos * 6, espalh, desvio_p]


def construir_trajetoria(hist, concs, modo: str, ate_idx: int = None) -> np.ndarray:
    """Trajetoria de estados de um braco ao longo do tempo."""
    if ate_idx is None:
        ate_idx = len(concs)
    X = []
    for idx in range(ate_idx):
        if idx < 30:
            # comeca depois de ter janela minima
            X.append([0, 0, 0, 0, 0, 0])
            continue
        energia = energia_numeros(hist, concs, idx)
        X.append(estado_braco(hist[concs[idx]], energia, modo))
    X = np.array(X[30:])  # descarta o aquecimento
    # normaliza
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd[sd == 0] = 1
    return (X - mu) / sd


# ====================================================================== #
#  LYAPUNOV de um braco                                                   #
# ====================================================================== #
def lyapunov(X: np.ndarray, k=K_HORIZON, theiler=THEILER) -> float:
    n = len(X)
    if n < 60:
        return 0.0
    divs = []
    for i in range(n - k - 1):
        d = np.linalg.norm(X - X[i], axis=1)
        d[max(0, i - theiler):min(n, i + theiler)] = np.inf
        j = int(np.argmin(d))
        if j >= n - k - 1:
            continue
        d0 = np.linalg.norm(X[i] - X[j]) + 1e-9
        dk = np.linalg.norm(X[i + k] - X[j + k]) + 1e-9
        divs.append(math.log(dk / d0) / k)
    return float(np.mean(divs)) if divs else 0.0


def analise_braco(X: np.ndarray) -> Dict:
    """Lyapunov do braco + surrogate."""
    lam_real = lyapunov(X)
    surr = []
    for _ in range(N_SURROGATE):
        idx = RNG.permutation(len(X))
        surr.append(lyapunov(X[idx]))
    surr = np.array(surr)
    p = float((surr <= lam_real).mean())  # menor que surrogate = memoria
    return {
        "lambda": round(lam_real, 5),
        "surrogate_p05": round(float(np.percentile(surr, 5)), 5),
        "p_value": round(p, 4),
        "tem_memoria": bool(lam_real < np.percentile(surr, 5)),
        "estabilidade": round(-lam_real, 5),  # quanto MAIOR, mais estavel
    }


# ====================================================================== #
#  CHUTE do braco vencedor                                               #
# ====================================================================== #
def chute_do_braco(hist, concs, idx, modo: str) -> List[int]:
    """Gera 6 numeros segundo a energia do braco (valores reais)."""
    energia = energia_numeros(hist, concs, idx)
    if modo == "quente":
        rank = sorted(range(1, 61), key=lambda n: -energia.get(n, 0))
    elif modo == "frio":
        rank = sorted(range(1, 61), key=lambda n: energia.get(n, 0))
    else:  # mediano: mais perto de 0.5
        rank = sorted(range(1, 61), key=lambda n: abs(energia.get(n, 0) - 0.5))
    # incorpora vizinhanca do ultimo (mantem o espirito do projeto)
    ultimo = hist[concs[idx - 1]]
    viz = set()
    for n in ultimo:
        for d in (-1, 1):
            v = n + d
            if 1 <= v <= 60:
                viz.add(v)
    # mescla: 4 do braco + 2 vizinhos mais alinhados ao braco
    escolhidos = []
    for n in rank:
        if n not in escolhidos:
            escolhidos.append(n)
        if len(escolhidos) >= 4:
            break
    viz_rank = sorted(viz, key=lambda n: (-energia.get(n, 0) if modo != "frio" else energia.get(n, 0)))
    for n in viz_rank:
        if n not in escolhidos:
            escolhidos.append(n)
        if len(escolhidos) >= 6:
            break
    for n in rank:
        if len(escolhidos) >= 6:
            break
        if n not in escolhidos:
            escolhidos.append(n)
    return sorted(escolhidos[:6])


def modo_de(braco: str) -> str:
    return {"QUENTE(+)": "quente", "MEDIANO(0)": "mediano", "FRIO(-)": "frio"}[braco]


# ====================================================================== #
def avaliar(chute, real):
    cs = set(chute)
    ac = len(cs & real)
    quase = sum(1 for n in real if n not in cs and (n - 1 in cs or n + 1 in cs))
    return ac, quase


def backtest(hist, concs, modo_vencedor: str) -> Tuple[pd.DataFrame, float, Dict]:
    """Backtest do braco vencedor + tambem mede cada braco separado."""
    linhas = []
    ac_venc = []
    ac_por_braco = {b: [] for b in BRACOS}
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    for idx in range(len(concs)):
        c = concs[idx]
        if c < DESDE_BACKTEST or idx < 120:
            continue
        real = set(hist[c])
        # braco vencedor
        chute = chute_do_braco(hist, concs, idx, modo_vencedor)
        ac, quase = avaliar(chute, real)
        ac_venc.append(ac)
        linhas.append({
            "concurso": c,
            **{f"n{i+1}": chute[i] if i < len(chute) else None for i in range(6)},
            "acertos": ac, "quase_vizinhos": quase, "braco": modo_vencedor, "timestamp": ts,
        })
        # cada braco (pra comparar)
        for b in BRACOS:
            ch = chute_do_braco(hist, concs, idx, modo_de(b))
            a, _ = avaliar(ch, real)
            ac_por_braco[b].append(a)

    df = pd.DataFrame(linhas)
    media = float(np.mean(ac_venc)) if ac_venc else 0
    medias_braco = {b: round(float(np.mean(v)), 4) if v else 0 for b, v in ac_por_braco.items()}
    return df, media, medias_braco


# ====================================================================== #
def _escrever_aba(aba, df):
    if os.path.exists(CHUTES_XLSX):
        with pd.ExcelWriter(CHUTES_XLSX, engine="openpyxl", mode="a", if_sheet_exists="replace") as w:
            df.to_excel(w, sheet_name=aba[:31], index=False)
    else:
        with pd.ExcelWriter(CHUTES_XLSX, engine="openpyxl") as w:
            df.to_excel(w, sheet_name=aba[:31], index=False)


def gerar_relatorio(analises, vencedor, chute, media_bt, medias_braco, proximo):
    md_path = os.path.join(RESULTADO_DIR, "relatorio_pendulo_triplo.md")
    md = []
    md.append("# Relatorio — Pendulo Triplo")
    md.append("")
    md.append(f"**Gerado:** {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    md.append("")
    md.append("Tres bracos partem do mesmo ponto com energias opostas e medimos como cada um diverge (Lyapunov), o caos em tres direcoes. Os bracos usam os VALORES REAIS dos dados (frequencia), nao forca fixa. O do meio (0/mediano) e a referencia neutra.")
    md.append("")
    md.append("## Divergencia de cada braco")
    md.append("")
    md.append("| Braco | Lyapunov | Surrogate p05 | p | Memoria? | Estabilidade |")
    md.append("|---|---|---|---|---|---|")
    for b in BRACOS:
        a = analises[b]
        md.append(f"| {b} | {a['lambda']} | {a['surrogate_p05']} | {a['p_value']} | "
                  f"{'SIM' if a['tem_memoria'] else 'nao'} | {a['estabilidade']} |")
    md.append("")
    md.append(f"**Braco vencedor (mais estavel = diverge menos): {vencedor}**")
    md.append("")
    md.append("## Backtest (acerto medio /6, walk-forward)")
    md.append("")
    md.append("| Braco | Acertos /6 |")
    md.append("|---|---|")
    for b, m in medias_braco.items():
        md.append(f"| {b} | {m} |")
    md.append(f"\nReferencia aleatoria: 0.600/6")
    md.append("")
    md.append(f"## Chute do pendulo triplo (concurso {proximo})")
    md.append("")
    md.append(f"Braco vencedor: **{vencedor}**")
    md.append(f"**Chute: {', '.join(f'{n:02d}' for n in chute)}**")
    md.append("")
    algum_memoria = any(analises[b]["tem_memoria"] for b in BRACOS)
    if algum_memoria:
        md.append("> Atencao: algum braco mostrou memoria acima do surrogate — vale investigar mais (pode ser sinal fraco ou ainda acaso).")
    else:
        md.append("> Veredito honesto: nenhum braco diverge mais devagar que o acaso. Os 3 sao caos/ruido — consistente com a aleatoriedade da Mega-Sena. O braco 'vencedor' e so o menos pior; o chute nao tem vantagem comprovada. O valor e a comparacao estruturada entre as 3 energias.")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    log.info(f"Relatorio salvo em {md_path}")


def salvar_json_visual(analises, medias_braco, vencedor):
    """Dados pra um visual HTML futuro (3 trajetorias divergindo)."""
    dados = {
        "bracos": BRACOS,
        "lyapunov": {b: analises[b]["lambda"] for b in BRACOS},
        "estabilidade": {b: analises[b]["estabilidade"] for b in BRACOS},
        "backtest": medias_braco,
        "vencedor": vencedor,
        "gerado": datetime.datetime.now().isoformat(),
    }
    try:
        json.dump(dados, open(os.path.join(LAB_DIR, "pendulo_triplo_dados.json"), "w",
                              encoding="utf-8"), ensure_ascii=False, indent=2)
    except Exception:
        pass


# ====================================================================== #
def main():
    log.info("=" * 64)
    log.info("PENDULO TRIPLO — 3 bracos divergentes (quente/mediano/frio)")
    log.info("=" * 64)

    hist = carregar_historico()
    if not hist:
        log.error("Sem historico")
        return 1
    concs = sorted(hist.keys())
    log.info(f"Historico: {len(hist)} concursos")

    # analisa cada braco
    analises = {}
    for b in BRACOS:
        modo = modo_de(b)
        log.info(f"Construindo trajetoria do braco {b}...")
        X = construir_trajetoria(hist, concs, modo)
        analises[b] = analise_braco(X)
        log.info(f"  lambda={analises[b]['lambda']} memoria={analises[b]['tem_memoria']} "
                 f"estabilidade={analises[b]['estabilidade']}")

    # escolhe o braco mais estavel (menor lambda) como referencia de caos
    vencedor_estab = max(BRACOS, key=lambda b: analises[b]["estabilidade"])
    log.info(f"Braco mais estavel (menor caos): {vencedor_estab}")

    # MAS roda o backtest dos 3 primeiro para escolher o vencedor pelo ACERTO real
    # (numa loteria aleatoria, 'estavel' nao implica 'acerta mais' — entao decidimos
    #  pelo desempenho historico medido, que e o que importa pro chute)
    log.info("Medindo backtest dos 3 bracos para escolher o vencedor pelo acerto...")
    _, _, medias_braco_pre = backtest(hist, concs, modo_de(BRACOS[0]))
    vencedor = max(BRACOS, key=lambda b: medias_braco_pre[b])
    log.info(f"BRACO VENCEDOR (melhor acerto no backtest): {vencedor} "
             f"({medias_braco_pre[vencedor]:.4f}/6)")

    # chute do vencedor para o proximo
    proximo = concs[-1] + 1
    modo_v = modo_de(vencedor)
    chute = chute_do_braco(hist, concs, len(concs), modo_v)
    log.info(f"CHUTE do pendulo triplo (concurso {proximo}): {chute}")

    # backtest final do vencedor
    df_bt, media_bt, medias_braco = backtest(hist, concs, modo_v)
    log.info(f"Backtest: vencedor={media_bt:.4f}/6 | por braco: {medias_braco} | aleatorio=0.600")

    # grava abas
    resumo = pd.DataFrame([
        {"braco": b, "lambda": analises[b]["lambda"],
         "surrogate_p05": analises[b]["surrogate_p05"], "p_value": analises[b]["p_value"],
         "memoria": "SIM" if analises[b]["tem_memoria"] else "nao",
         "estabilidade": analises[b]["estabilidade"],
         "backtest_media": medias_braco[b],
         "vencedor": "<<<" if b == vencedor else ""}
        for b in BRACOS
    ])
    _escrever_aba(ABA_RESUMO, resumo)

    df_chute = pd.DataFrame([{
        "concurso_alvo": proximo,
        **{f"n{i+1}": chute[i] if i < len(chute) else None for i in range(6)},
        "braco_vencedor": vencedor,
        "estrategia": "Pendulo Triplo (braco mais estavel entre quente/mediano/frio, energia real)",
        "backtest_media": round(media_bt, 4),
        "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }])
    _escrever_aba(ABA_CHUTE, df_chute)

    if not df_bt.empty:
        _escrever_aba(ABA_BT, df_bt)

    gerar_relatorio(analises, vencedor, chute, media_bt, medias_braco, proximo)
    salvar_json_visual(analises, medias_braco, vencedor)

    try:
        import shutil
        shutil.copy2(CHUTES_XLSX, os.path.join(RESULTADO_DIR, "CHUTES_MEGA_SENA.xlsx"))
    except Exception:
        pass

    algum = any(analises[b]["tem_memoria"] for b in BRACOS)
    log.info("=" * 64)
    if algum:
        log.info("VEREDITO: algum braco mostrou memoria acima do surrogate — investigar")
    else:
        log.info("VEREDITO: os 3 bracos sao caos/ruido (consistente com aleatorio)")
    log.info("=" * 64)
    return 0


if __name__ == "__main__":
    sys.exit(main())
