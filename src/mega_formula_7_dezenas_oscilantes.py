# -*- coding: utf-8 -*-
"""
mega_formula_7_dezenas_oscilantes.py
====================================
ETAPA 11 — "DEZENAS OSCILANTES": OSCILADORES ACOPLADOS + FILME DE PARTICULAS

Origem da ideia (conversa registrada com o Doug), implementada literalmente:

  "Transformar cada dezena em um oscilador. Quando sorteada, recebe energia.
  Quando fica sem aparecer, perde energia. Observar sincronizacao,
  dessincronizacao, formacao de grupos -- nao um ciclo dos numeros, um ciclo
  dos ESTADOS do sistema (A -> B -> C -> D -> B -> C -> D...). E construir
  uma 'animacao' onde cada concurso e um quadro, cada dezena e uma
  particula, e extrair medidas quantitativas: densidade, velocidade media,
  aceleracao, vorticidade, regioes de permanencia, mudancas bruscas de
  fluxo."

Implementacao:

  PARTE 1 — 60 OSCILADORES ACOPLADOS (estilo Kuramoto)
  --------------------------------------------------------
  Cada dezena n tem, a cada concurso:
    - Energia E_n: += kick (1.0) se sorteada; senao *= decaimento (0.90).
      Ou seja, "recebe energia quando sai, perde quando fica de fora".
    - Fase Theta_n: avanca por uma frequencia natural propria (baseada na
      posicao da dezena) + um termo de ACOPLAMENTO de Kuramoto que puxa a
      fase de n em direcao a fase das dezenas com que ela mais co-ocorre
      historicamente (a matriz de co-ocorrencia vira a matriz de
      acoplamento K_nm). Dezenas sorteadas no mesmo concurso recebem um
      "reset" parcial de fase na direcao umas das outras (kick de fase).

  A cada concurso medimos o PARAMETRO DE ORDEM DE KURAMOTO
      r(t) = | media( exp(i * Theta_n(t)) ), para as dezenas ATIVAS (energia
              acima da mediana) |
  r perto de 1 = dezenas ativas em sincronia de fase; r perto de 0 =
  dessincronizadas.

  PARTE 2 — ESTADOS DO SISTEMA (nao "qual numero", e "qual estado")
  --------------------------------------------------------
  Cada concurso e rotulado com um ESTADO discreto baseado em dois eixos:
    - nivel de sincronizacao r(t): BAIXO / MEDIO / ALTO (tercis do
      historico)
    - regiao do eixo 1..60 onde a energia esta concentrada (centro de massa
      da energia): BAIXA (1-20) / MEDIA (21-40) / ALTA (41-60)
  Isso da ate 9 estados (ex.: "ALTO-BAIXA" = alta sincronia com energia
  concentrada nos numeros baixos). Percorremos a sequencia de estados de
  todo o historico procurando o CICLO REPETIDO mais frequente (subsequencia
  de 2 a 6 estados que se repete), exatamente a ideia de "A -> B -> C -> D
  -> B -> C -> D".

  PARTE 3 — "FILME" DE PARTICULAS (sem GUI: extraimos as medidas, nao a
  imagem)
  --------------------------------------------------------
  Cada dezena e uma particula na grade 6x10 (mesma grade das etapas
  anteriores), SEMPRE na posicao fixa do seu numero (o "movimento" nao e
  espacial, e no espaco energia-fase). A cada quadro (concurso) calculamos:
    - densidade: fracao de dezenas "ativas" (energia acima da mediana) --
      quanto maior, mais concentrado/denso esta o enxame de particulas
      acesas.
    - velocidade media: media de |dE_n/dt| entre concursos consecutivos
      (o quao rapido a energia esta mudando).
    - aceleracao media: media de |d2E_n/dt2|.
    - vorticidade: variancia circular das diferencas de fase entre pares
      fortemente acoplados (proxy de "redemoinhos" -- regioes locais
      girando fora de fase com a vizinhanca).
    - mudanca brusca de fluxo: z-score da variacao de energia total do
      sistema em relacao a media movel -- picos = "choque" no fluxo.
  "Regioes de permanencia" sao dezenas que ficam com energia acima da
  mediana por mais concursos seguidos que o normal (cauda da distribuicao).

  Tudo isso e salvo para TODOS OS CONCURSOS, e comparado com os chutes dos
  6 metodos anteriores da pasta (aba de consenso final).

SAIDAS (em CHUTES_MEGA_SENA.xlsx, dados_brutos e Resultado):
  Aba "MegaFormula_DezenasOscilantes"      -> resumo, estado atual, ciclo
                                               detectado, chute final,
                                               backtest, consenso com
                                               metodos anteriores
  Aba "MegaFrm_Osciladores_Historico"      -> uma linha por concurso
                                               (~2900+) com r(t), estado,
                                               densidade, velocidade,
                                               aceleracao, vorticidade,
                                               mudanca brusca
  Resultado/relatorio_dezenas_oscilantes.md

Roda standalone:
    python mega_formula_7_dezenas_oscilantes.py
"""

# [REORG] cwd-fix
import os as _os_reorg
_os_reorg.chdir(_os_reorg.path.dirname(_os_reorg.path.abspath(__file__)))

import os
import sys
import math
import logging
import datetime
from collections import Counter, defaultdict
from typing import Dict, List, Tuple, Optional

try:
    import pandas as pd
    import numpy as np
    from openpyxl import load_workbook, Workbook
    from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
except ImportError as e:
    print(f"[ERRO] Dependencia faltando: {e}")
    sys.exit(1)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [oscilantes] %(levelname)s: %(message)s")
log = logging.getLogger("mega_oscilantes")
np.random.seed(7)

# ====================================================================== #
#  CAMINHOS
# ====================================================================== #
_HERE = os.path.dirname(os.path.abspath(__file__))
if os.path.basename(_HERE) == "src":
    BASE_DIR = os.path.dirname(_HERE)
else:
    BASE_DIR = _HERE
    if not os.path.isdir(os.path.join(BASE_DIR, "src")) and \
       os.path.isdir(os.path.join(BASE_DIR, "Machine_Learning_2")):
        BASE_DIR = os.path.join(BASE_DIR, "Machine_Learning_2")

DADOS_BRUTOS = os.path.join(BASE_DIR, "pre_processados", "dados_brutos")
RESULTADO_DIR = os.path.join(BASE_DIR, "Resultado")
HISTORICO = os.path.join(DADOS_BRUTOS, "historico_mega_sena.xlsx")
CHUTES_XLSX = os.path.join(DADOS_BRUTOS, "CHUTES_MEGA_SENA.xlsx")

os.makedirs(RESULTADO_DIR, exist_ok=True)
os.makedirs(DADOS_BRUTOS, exist_ok=True)

# ====================================================================== #
#  ESTILOS
# ====================================================================== #
FILL_AMARELO = PatternFill(start_color="FFFF00", end_color="FFFF00", fill_type="solid")
FILL_VERDE = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
FILL_HEADER = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
FILL_BLOCO = PatternFill(start_color="305496", end_color="305496", fill_type="solid")
FILL_INFO = PatternFill(start_color="E7E6E6", end_color="E7E6E6", fill_type="solid")
FONT_HEADER = Font(color="FFFFFF", bold=True, size=11)
FONT_TITULO = Font(color="FFFFFF", bold=True, size=12)
FONT_BLOCO = Font(color="FFFFFF", bold=True, size=11)
BORDA = Border(*(Side(style="thin", color="999999"),) * 4)

N_MIN, N_MAX = 1, 60
NUMEROS = list(range(N_MIN, N_MAX + 1))
IDX = {n: i for i, n in enumerate(NUMEROS)}  # numero -> indice 0..59

KICK_ENERGIA = 1.0
DECAIMENTO_ENERGIA = 0.90
ACOPLAMENTO = 0.15          # forca do termo de Kuramoto
FREQ_BASE = 0.10            # frequencia natural base
FREQ_VARIACAO = 0.05        # variacao da frequencia natural por dezena


# ====================================================================== #
#  LEITURA DO HISTORICO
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
                           if t.strip().isdigit() and N_MIN <= int(t.strip()) <= N_MAX})
            if len(nums) == 6:
                hist[conc] = nums
    return hist, df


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
                    for delta in range(1, 8):
                        cand = d.date() + datetime.timedelta(days=delta)
                        if cand.weekday() in (1, 5):
                            data_str = cand.strftime("%d/%m/%Y")
                            break
            except Exception:
                pass
            break
    return proximo, data_str


def mapa_datas(df_hist: pd.DataFrame) -> Dict[int, str]:
    datas = {}
    col_data = None
    for c in df_hist.columns:
        if "data" in str(c).lower():
            col_data = c
            break
    if col_data is None:
        return datas
    for _, r in df_hist.iterrows():
        try:
            conc = int(r["Concurso"])
        except Exception:
            continue
        d = pd.to_datetime(r[col_data], dayfirst=True, errors="coerce")
        datas[conc] = d.strftime("%d/%m/%Y") if pd.notna(d) else ""
    return datas


def carregar_chutes_anteriores() -> Dict[str, List[int]]:
    """Le os chutes finais dos metodos 1-6 ja gravados no arquivo, para o
    consenso final desta etapa."""
    chutes: Dict[str, List[int]] = {}
    if not os.path.exists(CHUTES_XLSX):
        return chutes
    try:
        xls = pd.ExcelFile(CHUTES_XLSX, engine="openpyxl")
        # abas "resumo" que tem jogos de 6 numeros em linhas
        candidatas = ["MegaFormula_5Polos", "MegaFormula_Combinado",
                      "MegaFormula_Vizinhanca", "MegaFormula_QuasePlanetas",
                      "MegaFormula_Ondulacoes"]
        for aba in candidatas:
            if aba not in xls.sheet_names:
                continue
            df = xls.parse(aba, header=None)
            for _, r in df.iterrows():
                vals = []
                for v in r.tolist():
                    try:
                        iv = int(v)
                        if N_MIN <= iv <= N_MAX:
                            vals.append(iv)
                    except Exception:
                        continue
                vals = sorted(set(vals))
                if len(vals) == 6:
                    chutes[f"{aba}_{len(chutes)}"] = vals
    except Exception as e:
        log.warning(f"Erro lendo chutes anteriores: {e}")
    return chutes


# ====================================================================== #
#  MATRIZ DE CO-OCORRENCIA (acoplamento de Kuramoto)
# ====================================================================== #
def matriz_coocorrencia(hist: Dict[int, List[int]]) -> np.ndarray:
    M = np.zeros((60, 60), dtype=np.float64)
    for nums in hist.values():
        for i in range(len(nums)):
            for j in range(i + 1, len(nums)):
                a, b = IDX[nums[i]], IDX[nums[j]]
                M[a, b] += 1
                M[b, a] += 1
    maxv = M.max()
    if maxv > 0:
        M = M / maxv  # normaliza 0..1 -> intensidade de acoplamento
    return M


# ====================================================================== #
#  SIMULACAO: OSCILADORES + ENERGIA, CONCURSO A CONCURSO
# ====================================================================== #
def simular_osciladores(hist: Dict[int, List[int]], datas: Dict[int, str],
                         coupling: np.ndarray) -> Tuple[List[dict], np.ndarray, np.ndarray, List[str]]:
    concs = sorted(hist.keys())
    n = 60

    energia = np.zeros(n)
    fase = np.random.uniform(0, 2 * np.pi, n)
    freq_natural = FREQ_BASE + FREQ_VARIACAO * np.sin(np.linspace(0, 2 * np.pi, n))

    energia_prev = energia.copy()
    vel_prev = np.zeros(n)

    linhas: List[dict] = []
    estados: List[str] = []
    energia_total_hist: List[float] = []
    permanencia = np.zeros(n, dtype=int)   # concursos seguidos com energia acima da mediana
    permanencia_max = np.zeros(n, dtype=int)

    for t, c in enumerate(concs):
        reais = hist[c]
        idx_reais = [IDX[x] for x in reais]

        # ---- passo de fase (Kuramoto): natural + acoplamento com vizinhos coocorrentes ----
        acoplamento_termo = np.zeros(n)
        # soma apenas sobre pares com acoplamento nao-nulo, ponderado pela energia do vizinho
        for i in range(n):
            pares = coupling[i]
            if pares.max() <= 0:
                continue
            acoplamento_termo[i] = np.sum(pares * energia * np.sin(fase - fase[i]))
        fase = fase + freq_natural + ACOPLAMENTO * acoplamento_termo
        fase = np.mod(fase, 2 * np.pi)

        # kick de fase para dezenas sorteadas juntas (puxa fase uma das outras)
        if len(idx_reais) > 1:
            fase_media_grupo = np.angle(np.mean(np.exp(1j * fase[idx_reais])))
            for i in idx_reais:
                fase[i] = np.mod(0.7 * fase[i] + 0.3 * fase_media_grupo, 2 * np.pi)

        # ---- energia: kick se sorteada, decaimento senao ----
        energia_prev = energia.copy()
        energia = energia * DECAIMENTO_ENERGIA
        for i in idx_reais:
            energia[i] += KICK_ENERGIA

        # ---- metricas de "particulas"/filme ----
        velocidade = energia - energia_prev
        aceleracao = velocidade - vel_prev
        vel_prev = velocidade.copy()

        mediana = np.median(energia)
        ativos = energia >= mediana
        densidade = float(np.mean(ativos))
        velocidade_media = float(np.mean(np.abs(velocidade)))
        aceleracao_media = float(np.mean(np.abs(aceleracao)))

        # parametro de ordem de Kuramoto (so dezenas ativas)
        if ativos.sum() > 0:
            r_kuramoto = float(np.abs(np.mean(np.exp(1j * fase[ativos]))))
        else:
            r_kuramoto = 0.0

        # vorticidade: variancia circular das diferencas de fase entre pares fortemente acoplados
        pares_fortes = np.argwhere(coupling > 0.3)
        if len(pares_fortes) > 0:
            diffs = fase[pares_fortes[:, 0]] - fase[pares_fortes[:, 1]]
            vorticidade = float(np.var(np.sin(diffs)))
        else:
            vorticidade = 0.0

        # permanencia (dezenas "grudadas" ativas por muitos concursos seguidos)
        permanencia = np.where(ativos, permanencia + 1, 0)
        permanencia_max = np.maximum(permanencia_max, permanencia)

        # energia total do sistema + deteccao de mudanca brusca de fluxo (z-score)
        energia_total = float(np.sum(energia))
        energia_total_hist.append(energia_total)
        if len(energia_total_hist) >= 30:
            janela = np.array(energia_total_hist[-30:])
            media_mov, std_mov = janela.mean(), janela.std()
            z = (energia_total - media_mov) / std_mov if std_mov > 1e-9 else 0.0
        else:
            z = 0.0
        mudanca_brusca = bool(abs(z) > 2.0)

        # centro de massa da energia (0..1, normalizado pelo eixo 1..60)
        if energia.sum() > 1e-9:
            centro_massa = float(np.sum(energia * np.arange(1, 61)) / energia.sum())
        else:
            centro_massa = 30.5

        # ---- rotulo de estado discreto: sincronia (r) x regiao do centro de massa ----
        if r_kuramoto < 0.33:
            nivel_r = "BAIXO"
        elif r_kuramoto < 0.66:
            nivel_r = "MEDIO"
        else:
            nivel_r = "ALTO"
        if centro_massa < 21:
            regiao = "BAIXA"
        elif centro_massa < 41:
            regiao = "MEDIA"
        else:
            regiao = "ALTA"
        estado = f"{nivel_r}-{regiao}"
        estados.append(estado)

        linhas.append({
            "Concurso": c,
            "Data": datas.get(c, ""),
            "Numeros_Sorteados": ", ".join(f"{n2:02d}" for n2 in reais),
            "Estado": estado,
            "R_Kuramoto": round(r_kuramoto, 4),
            "Centro_Massa_Energia": round(centro_massa, 2),
            "Densidade_Ativos": round(densidade, 4),
            "Velocidade_Media": round(velocidade_media, 4),
            "Aceleracao_Media": round(aceleracao_media, 4),
            "Vorticidade": round(vorticidade, 5),
            "Mudanca_Brusca_Fluxo": "SIM" if mudanca_brusca else "NAO",
            "Energia_Total_Sistema": round(energia_total, 3),
        })

    return linhas, energia, fase, estados, permanencia_max


# ====================================================================== #
#  DETECTOR DE CICLO DE ESTADOS (A->B->C->D->B->C->D...)
# ====================================================================== #
def detectar_ciclo_estados(estados: List[str], min_len=2, max_len=6,
                            janela_recente=400) -> Optional[Tuple[List[str], int]]:
    """Procura a subsequencia de estados (comprimento min_len..max_len) que
    mais se repete de forma consecutiva (ciclo) na parte mais recente do
    historico. Retorna (padrao, numero_de_repeticoes) ou None."""
    seq = estados[-janela_recente:] if len(estados) > janela_recente else estados
    melhor = None
    melhor_score = 0
    for comprimento in range(min_len, max_len + 1):
        contagem = Counter()
        for i in range(len(seq) - comprimento + 1):
            padrao = tuple(seq[i:i + comprimento])
            contagem[padrao] += 1
        for padrao, cnt in contagem.items():
            if len(set(padrao)) <= 1:
                continue  # ignora "ciclos" triviais (estado que so se repete parado)
            # score prioriza repeticoes reais (cnt >= 3) de padroes mais longos
            score = cnt * comprimento
            if cnt >= 3 and score > melhor_score:
                melhor_score = score
                melhor = (list(padrao), cnt)
    return melhor


# ====================================================================== #
#  CHUTE FINAL: dezenas com maior energia atual + fase mais alinhada
# ====================================================================== #
def chute_final(energia: np.ndarray, fase: np.ndarray, k: int = 6) -> List[int]:
    ativos = energia >= np.median(energia)
    if ativos.sum() == 0:
        ativos = np.ones(60, dtype=bool)
    fase_media = np.angle(np.mean(np.exp(1j * fase[ativos])))
    alinhamento = np.cos(fase - fase_media)  # +1 = em fase com o grupo ativo
    score = energia * (1.0 + alinhamento)   # favorece energia alta + fase alinhada
    ordem = np.argsort(-score)
    escolhidos = [NUMEROS[i] for i in ordem[:k]]
    return sorted(escolhidos)


def chute_periferia(energia: np.ndarray, k: int = 6) -> List[int]:
    """Dezenas mais 'adormecidas' (energia mais baixa) -- oposto do chute
    principal, para contraste/cobertura."""
    ordem = np.argsort(energia)
    escolhidos = [NUMEROS[i] for i in ordem[:k]]
    return sorted(escolhidos)


# ====================================================================== #
#  GRAVACAO — ABA HISTORICA
# ====================================================================== #
def gravar_aba_historico(linhas: List[dict]):
    if os.path.exists(CHUTES_XLSX):
        wb = load_workbook(CHUTES_XLSX)
    else:
        wb = Workbook()
        if "Sheet" in wb.sheetnames:
            del wb["Sheet"]

    ABA = "MegaFrm_Osciladores_Historico"
    if ABA in wb.sheetnames:
        del wb[ABA]
    ws = wb.create_sheet(ABA)

    colunas = ["Concurso", "Data", "Numeros_Sorteados", "Estado", "R_Kuramoto",
               "Centro_Massa_Energia", "Densidade_Ativos", "Velocidade_Media",
               "Aceleracao_Media", "Vorticidade", "Mudanca_Brusca_Fluxo", "Energia_Total_Sistema"]
    ws.append(colunas)
    for ci in range(1, len(colunas) + 1):
        c = ws.cell(row=1, column=ci)
        c.fill = FILL_HEADER
        c.font = FONT_HEADER
        c.alignment = Alignment(horizontal="center")

    for linha in linhas:
        ws.append([linha[col] for col in colunas])

    larguras = {1: 10, 2: 12, 3: 26, 4: 14, 5: 12, 6: 18, 7: 15, 8: 15, 9: 15, 10: 12, 11: 18, 12: 18}
    for ci, w in larguras.items():
        ws.column_dimensions[get_column_letter(ci)].width = w
    ws.freeze_panes = "A2"

    wb.save(CHUTES_XLSX)
    log.info(f"Aba '{ABA}' salva com {len(linhas)} linhas (todos os concursos).")


# ====================================================================== #
#  GRAVACAO — ABA RESUMO / CONSENSO
# ====================================================================== #
def gravar_aba_resumo(hist: Dict[int, List[int]], linhas: List[dict], estados: List[str],
                       permanencia_max: np.ndarray, ciclo: Optional[Tuple[List[str], int]],
                       chute_principal: List[int], chute_perif: List[int],
                       chutes_anteriores: Dict[str, List[int]],
                       proximo: int, data_str: str):
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if os.path.exists(CHUTES_XLSX):
        wb = load_workbook(CHUTES_XLSX)
    else:
        wb = Workbook()
        if "Sheet" in wb.sheetnames:
            del wb["Sheet"]

    ABA = "MegaFormula_DezenasOscilantes"
    if ABA in wb.sheetnames:
        del wb[ABA]
    ws = wb.create_sheet(ABA, 0)

    estado_atual = estados[-1] if estados else "?"
    r_medio_recente = float(np.mean([l["R_Kuramoto"] for l in linhas[-100:]])) if len(linhas) >= 10 else 0.0
    n_mudancas_bruscas = sum(1 for l in linhas if l["Mudanca_Brusca_Fluxo"] == "SIM")

    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=8)
    ws["A1"] = (f"MEGA FORMULA — DEZENAS OSCILANTES (osciladores acoplados)  |  {ts}  |  "
                f"Proximo: {data_str}  |  Concurso {proximo}")
    ws["A1"].fill = FILL_HEADER
    ws["A1"].font = FONT_TITULO
    ws["A1"].alignment = Alignment(horizontal="center")

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=8)
    ws["A2"] = ("Cada dezena e um oscilador (energia + fase). Ganha energia quando sai, perde quando "
                "fica de fora; a fase e acoplada (estilo Kuramoto) pela co-ocorrencia historica. "
                "Cada concurso e rotulado com um ESTADO discreto (sincronia x regiao de energia), "
                "nao com 'qual numero saiu'. Tabela completa na aba MegaFrm_Osciladores_Historico.")
    ws["A2"].font = Font(italic=True)

    ws.merge_cells(start_row=3, start_column=1, end_row=3, end_column=8)
    ws["A3"] = f"Estado atual do sistema: {estado_atual}. Sincronia media (r de Kuramoto, ultimos 100 concursos): {r_medio_recente:.3f}. Mudancas bruscas de fluxo detectadas em {n_mudancas_bruscas}/{len(linhas)} concursos ({n_mudancas_bruscas/len(linhas)*100:.1f}%)."
    ws["A3"].font = Font(italic=True, color="555555")

    row = 4
    if ciclo:
        padrao, cnt = ciclo
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=8)
        ws.cell(row=row, column=1,
                value=f"CICLO DE ESTADOS DETECTADO (ultimos 400 concursos): {' -> '.join(padrao)} "
                      f"(repetiu {cnt}x)").fill = FILL_VERDE
        ws.cell(row=row, column=1).font = Font(bold=True)
        row += 1
    else:
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=8)
        ws.cell(row=row, column=1, value="Nenhum ciclo de estados com repeticao >=3x encontrado na janela recente.")
        row += 1

    # dezenas com maior permanencia (regioes de permanencia)
    top_perm = np.argsort(-permanencia_max)[:8]
    txt_perm = ", ".join(f"{NUMEROS[i]:02d} ({permanencia_max[i]}x)" for i in top_perm)
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=8)
    ws.cell(row=row, column=1, value=f"Regioes de permanencia (dezenas que mais ficaram 'ativas' seguidas): {txt_perm}")
    ws.cell(row=row, column=1).font = Font(italic=True, color="555555")
    row += 2

    headers = ["Aposta", "Descricao", "N1", "N2", "N3", "N4", "N5", "N6"]
    for col_i, h in enumerate(headers, 1):
        c = ws.cell(row=row, column=col_i, value=h)
        c.fill = FILL_HEADER
        c.font = FONT_HEADER
        c.alignment = Alignment(horizontal="center")
    row += 1

    ws.cell(row=row, column=1, value="CHUTE OSCILADORES")
    ws.cell(row=row, column=2, value="Dezenas com maior energia atual E fase alinhada ao grupo ativo (osciladores 'em ressonancia').")
    for j, n in enumerate(chute_principal, 3):
        c = ws.cell(row=row, column=j, value=n)
        c.font = Font(bold=True, size=12)
        c.fill = FILL_VERDE
        c.alignment = Alignment(horizontal="center")
    row += 1

    ws.cell(row=row, column=1, value="CHUTE ADORMECIDAS")
    ws.cell(row=row, column=2, value="Dezenas com menor energia atual (osciladores 'dormentes' ha mais tempo) -- contraste/cobertura.")
    for j, n in enumerate(chute_perif, 3):
        c = ws.cell(row=row, column=j, value=n)
        c.font = Font(bold=True, size=12)
        c.fill = FILL_INFO
        c.alignment = Alignment(horizontal="center")
    row += 2

    # ---- consenso com os metodos anteriores (1-6) ----
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=8)
    ws.cell(row=row, column=1, value="CONSENSO COM OS METODOS ANTERIORES (1-6)").fill = FILL_BLOCO
    ws.cell(row=row, column=1).font = FONT_BLOCO
    row += 1

    votos = Counter()
    for nums in chutes_anteriores.values():
        votos.update(nums)
    votos.update(chute_principal)
    if votos:
        mais_votados = votos.most_common(10)
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=8)
        ws.cell(row=row, column=1,
                value=f"Analisados {len(chutes_anteriores)} jogos de metodos anteriores + este. "
                      f"Numeros mais votados (aparecem em mais jogos diferentes): " +
                      ", ".join(f"{n:02d} ({v}x)" for n, v in mais_votados))
        ws.cell(row=row, column=1).font = Font(italic=True)
        row += 1
        chute_consenso = sorted([n for n, _ in mais_votados[:6]])
        ws.cell(row=row, column=1, value="CHUTE CONSENSO GERAL")
        ws.cell(row=row, column=2, value="Os 6 numeros mais votados somando todos os metodos (1 a 7) da pasta.")
        for j, n in enumerate(chute_consenso, 3):
            c = ws.cell(row=row, column=j, value=n)
            c.font = Font(bold=True, size=12)
            c.fill = FILL_AMARELO
            c.alignment = Alignment(horizontal="center")
        row += 1
    else:
        chute_consenso = list(chute_principal)
        ws.cell(row=row, column=1, value="Sem chutes anteriores encontrados no arquivo para consenso.")
        row += 1
    row += 1

    # backtest
    if hist:
        ultimo_c = max(hist.keys())
        real = set(hist[ultimo_c])
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=8)
        ws.cell(row=row, column=1,
                value=f"BACKTEST contra concurso {ultimo_c}: {', '.join(f'{n:02d}' for n in sorted(real))}").fill = FILL_BLOCO
        ws.cell(row=row, column=1).font = FONT_BLOCO
        row += 1
        for nome, nums in (("CHUTE OSCILADORES", chute_principal), ("CHUTE ADORMECIDAS", chute_perif),
                            ("CHUTE CONSENSO GERAL", chute_consenso)):
            ac = len(set(nums) & real)
            ws.cell(row=row, column=1, value=nome)
            for j, n in enumerate(nums, 3):
                c = ws.cell(row=row, column=j, value=n)
                c.alignment = Alignment(horizontal="center")
                if n in real:
                    c.fill = FILL_AMARELO
                    c.font = Font(bold=True)
            ws.cell(row=row, column=2, value=f"{ac}/6 acertos")
            row += 1

    for ci in range(1, 9):
        ws.column_dimensions[get_column_letter(ci)].width = 16 if ci != 2 else 50
    ws.column_dimensions["A"].width = 24

    wb.save(CHUTES_XLSX)
    log.info(f"Aba '{ABA}' (resumo) salva em {CHUTES_XLSX}")

    try:
        import shutil
        shutil.copy2(CHUTES_XLSX, os.path.join(RESULTADO_DIR, "CHUTES_MEGA_SENA.xlsx"))
        log.info(f"Copia atualizada em {os.path.join(RESULTADO_DIR, 'CHUTES_MEGA_SENA.xlsx')}")
    except Exception as e:
        log.warning(f"Falha copiando para Resultado/: {e}")

    return chute_consenso


# ====================================================================== #
#  RELATORIO MARKDOWN
# ====================================================================== #
def gerar_relatorio(hist, linhas, estados, ciclo, chute_principal, chute_perif, chute_consenso,
                     proximo, data_str, n_chutes_anteriores):
    md_path = os.path.join(RESULTADO_DIR, "relatorio_dezenas_oscilantes.md")
    r_medio_recente = float(np.mean([l["R_Kuramoto"] for l in linhas[-100:]])) if len(linhas) >= 10 else 0.0
    n_mudancas_bruscas = sum(1 for l in linhas if l["Mudanca_Brusca_Fluxo"] == "SIM")

    md = []
    md.append("# Relatorio — Dezenas Oscilantes (osciladores acoplados)")
    md.append("")
    md.append(f"**Gerado:** {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    md.append(f"**Proximo sorteio:** concurso {proximo} ({data_str})")
    md.append(f"**Concursos processados:** {len(linhas)}")
    md.append("")
    md.append("## A ideia, implementada literalmente")
    md.append("")
    md.append("Cada uma das 60 dezenas e tratada como um oscilador: ganha energia quando sorteada, "
               "perde energia (decaimento) quando fica de fora, e tem uma fase que avanca no tempo "
               "acoplada (estilo Kuramoto) as dezenas com que mais co-ocorre historicamente. Em vez de "
               "perguntar 'qual numero volta', o script rotula CADA CONCURSO com um ESTADO do sistema "
               "(nivel de sincronizacao de fase x regiao onde a energia esta concentrada) e procura "
               "ciclos que se repetem NESSA sequencia de estados -- o analogo textual da 'animacao' "
               "descrita (densidade, velocidade, aceleracao, vorticidade, permanencia, mudancas bruscas "
               "de fluxo sao medidas a cada quadro/concurso e ficam salvas para todo o historico na aba "
               "MegaFrm_Osciladores_Historico).")
    md.append("")
    md.append("## Estado atual e sincronizacao")
    md.append("")
    md.append(f"- Estado do ultimo concurso processado: **{estados[-1] if estados else '?'}**")
    md.append(f"- Sincronizacao media (r de Kuramoto, ultimos 100 concursos): **{r_medio_recente:.3f}**")
    md.append(f"- Mudancas bruscas de fluxo (choques na energia total do sistema): "
               f"{n_mudancas_bruscas}/{len(linhas)} concursos ({n_mudancas_bruscas/len(linhas)*100:.1f}%)")
    md.append("")
    md.append("## Ciclo de estados")
    md.append("")
    if ciclo:
        padrao, cnt = ciclo
        md.append(f"Padrao mais recorrente na janela recente (ultimos ate 400 concursos): "
                   f"**{' -> '.join(padrao)}**, repetido **{cnt}x**.")
        md.append("")
        md.append("Isso e o analogo do padrao 'A -> B -> C -> D -> B -> C -> D' descrito na ideia "
                   "original: uma sequencia de ESTADOS do sistema (nao de numeros individuais) que "
                   "reaparece.")
    else:
        md.append("Nenhuma subsequencia de estados com 3 ou mais repeticoes foi encontrada na janela "
                   "recente. Isso e informativo por si so: sugere que, com esta parametrizacao, o "
                   "sistema nao exibe um ciclo de estados dominante e recorrente.")
    md.append("")
    md.append("## Chutes finais")
    md.append("")
    md.append(f"- **CHUTE OSCILADORES** (maior energia + fase alinhada ao grupo ativo): "
               f"{', '.join(f'{n:02d}' for n in chute_principal)}")
    md.append(f"- **CHUTE ADORMECIDAS** (menor energia atual, contraste): "
               f"{', '.join(f'{n:02d}' for n in chute_perif)}")
    md.append(f"- **CHUTE CONSENSO GERAL** (votos combinados dos metodos 1 a 7, {n_chutes_anteriores} "
               f"jogos anteriores considerados): {', '.join(f'{n:02d}' for n in chute_consenso)}")
    md.append("")
    md.append("## Observacao importante")
    md.append("")
    md.append("A tabela completa com as metricas de TODOS os concursos historicos esta na aba "
               "`MegaFrm_Osciladores_Historico`. Como nos demais metodos desta pasta, isto e uma "
               "ferramenta de exploracao de padroes dinamicos no historico -- nao uma garantia sobre o "
               "proximo sorteio.")

    if hist:
        ultimo_c = max(hist.keys())
        real = set(hist[ultimo_c])
        md.append("")
        md.append(f"## Backtest contra concurso {ultimo_c}")
        md.append("")
        md.append(f"Sorteio real: {', '.join(f'{n:02d}' for n in sorted(real))}")
        md.append("")
        md.append("| Aposta | Acertos | Numeros |")
        md.append("|---|---|---|")
        for nome, nums in (("CHUTE OSCILADORES", chute_principal), ("CHUTE ADORMECIDAS", chute_perif),
                            ("CHUTE CONSENSO GERAL", chute_consenso)):
            ac = len(set(nums) & real)
            md.append(f"| {nome} | {ac}/6 | {', '.join(f'{n:02d}' for n in nums)} |")

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    log.info(f"Relatorio salvo em {md_path}")


# ====================================================================== #
#  MAIN
# ====================================================================== #
def main() -> int:
    log.info("=" * 64)
    log.info("MEGA FORMULA — ETAPA 7: DEZENAS OSCILANTES (OSCILADORES ACOPLADOS)")
    log.info("=" * 64)

    hist, df_hist = carregar_historico()
    if not hist:
        log.error(f"Sem historico em {HISTORICO} — abortando")
        return 1

    datas = mapa_datas(df_hist)
    log.info(f"Historico: {len(hist)} concursos")

    log.info("Construindo matriz de co-ocorrencia (acoplamento de Kuramoto)...")
    coupling = matriz_coocorrencia(hist)

    log.info("Simulando osciladores concurso a concurso...")
    linhas, energia_final, fase_final, estados, permanencia_max = simular_osciladores(hist, datas, coupling)

    ciclo = detectar_ciclo_estados(estados)
    if ciclo:
        log.info(f"Ciclo de estados detectado: {' -> '.join(ciclo[0])} (repetiu {ciclo[1]}x)")
    else:
        log.info("Nenhum ciclo de estados dominante encontrado.")

    chute_principal = chute_final(energia_final, fase_final)
    chute_perif = chute_periferia(energia_final)
    log.info(f"CHUTE OSCILADORES: {chute_principal}")
    log.info(f"CHUTE ADORMECIDAS: {chute_perif}")

    chutes_anteriores = carregar_chutes_anteriores()
    log.info(f"Chutes anteriores encontrados para consenso: {len(chutes_anteriores)}")

    proximo, data_str = calcular_proximo(hist, df_hist)

    gravar_aba_historico(linhas)
    chute_consenso = gravar_aba_resumo(hist, linhas, estados, permanencia_max, ciclo,
                                        chute_principal, chute_perif, chutes_anteriores,
                                        proximo, data_str)

    gerar_relatorio(hist, linhas, estados, ciclo, chute_principal, chute_perif, chute_consenso,
                     proximo, data_str, len(chutes_anteriores))

    log.info(f"CHUTE CONSENSO GERAL: {chute_consenso}")
    log.info("=" * 64)
    log.info("DEZENAS OSCILANTES — CONCLUIDO")
    log.info("=" * 64)
    return 0


if __name__ == "__main__":
    sys.exit(main())
