# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS - MODULO 25: RASTREIO FORWARD REAL (a prova de vazamento)
=========================================================================
Por que este modulo existe
--------------------------
O modulo 18 escolhia o "campeao" NA MESMA janela em que depois o media -
isso e pescar o metodo mais sortudo, nao o mais preditivo (o modulo 9 ja
mostrou: 0 sinais sobrevivem a permutacao). Aqui o teste e outro e honesto:

  1. SELECAO: o metodo campeao e escolhido usando SO o banco congelado
     (<=3032), numa fatia held-out interna. A janela de escolha e uma.
  2. TESTE FORWARD: o chute e conferido contra os resultados REAIS dos
     concursos 3033+ - concursos SORTEADOS DEPOIS do congelamento. Sao
     dados que a selecao nunca tocou. Zero vazamento possivel (e por isso
     que, se um metodo acertar aqui, e previsao real - nao vazamento).

  MODO ROLLING (real, semana a semana): para chutar o 3034 o sistema pode
  usar o resultado real do 3033 (ja aconteceu no passado daquele chute);
  para o 3035, usa 3033+3034; e assim por diante. Cada chute enxerga SO o
  passado -> continua sem vazamento, e e exatamente como voce jogaria de
  verdade a cada concurso.

Fonte dos resultados reais: dados_sena/resultados_forward.json (separado do
banco de treino de proposito - o banco fica CONGELADO). Para incluir novos
concursos, basta adicionar no JSON e rodar de novo.

Uso:
  python arch_modulo25_rastreio.py --rastreio     (placar forward por metodo)
  python arch_modulo25_rastreio.py --cobertura    (grupo combinado fecha os 6?)
  python arch_modulo25_rastreio.py --chute         (o chute frio do proximo real)
  python arch_modulo25_rastreio.py --tudo
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, sys, re, json
from math import comb
from collections import defaultdict

try:
    import numpy as np
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
except ImportError:
    print("pip install openpyxl numpy"); sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
RNG = np.random.default_rng(20260810)


# ------------------------------------------------------------------ DADOS
def carregar_frozen():
    cam = os.path.join(RAIZ, "dados_sena", "saida_tratada.xlsx")
    wb = openpyxl.load_workbook(cam, read_only=True, data_only=True)
    ws = wb["MegasenaEpreCal"]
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


def carregar_forward():
    cam = os.path.join(RAIZ, "dados_sena", "resultados_forward.json")
    if not os.path.isfile(cam):
        return {}, None
    with open(cam, encoding="utf-8") as f:
        d = json.load(f)
    fwd = {int(k): set(v) for k, v in d.get("resultados", {}).items()}
    return fwd, d.get("banco_congelado_em")


# ------------------------------------------------------------------ METODOS
# Cada metodo recebe (historico:dict concurso->set, lista_ordenada_concs, i,
# tam) e devolve um pool de `tam` dezenas usando SO concs[:i] (o passado).
def _freq(hist, concs, i, jan):
    f = np.zeros(61)
    for j in range(max(0, i - jan), i):
        for x in hist[concs[j]]:
            f[x] += 1
    return f


def _atraso(hist, concs, i):
    at = np.full(61, i, dtype=float)
    for d in range(1, 61):
        for j in range(i - 1, max(-1, i - 300), -1):
            if d in hist[concs[j]]:
                at[d] = i - j
                break
    return at


def _topk(cands, score, tam, maior=True):
    """Pega as `tam` dezenas de `cands` com maior (ou menor) score. O score e
    um array indexado por dezena, calculado UMA vez (sem recomputar no sort)."""
    s = -score if maior else score
    return set(sorted(cands, key=lambda d: s[d])[:tam])


def construir_metodos():
    """Devolve dict nome -> funcao(hist, concs, i, tam). Cada funcao calcula
    seu vetor de score UMA vez por concurso (rapido)."""
    todas = list(range(1, 61))
    baixas = list(range(1, 31))
    altas = list(range(31, 61))
    pares = [d for d in todas if d % 2 == 0]
    impares = [d for d in todas if d % 2 == 1]
    M = {}
    for jan in [10, 20, 30, 50, 80, 120, 200]:
        M[f"quentes{jan}"] = (lambda hist, concs, i, tam, j=jan:
            _topk(todas, _freq(hist, concs, i, j), tam, maior=True))
        M[f"frios{jan}"] = (lambda hist, concs, i, tam, j=jan:
            _topk(todas, _freq(hist, concs, i, j), tam, maior=False))
    M["atrasados"] = (lambda hist, concs, i, tam:
        _topk(todas, _atraso(hist, concs, i), tam, maior=True))
    M["momentum"] = (lambda hist, concs, i, tam:
        _topk(todas, _freq(hist, concs, i, 15) - _freq(hist, concs, i, 60) / 4,
              tam, maior=True))
    M["zona_baixa"] = (lambda hist, concs, i, tam:
        _topk(baixas, _freq(hist, concs, i, 80), tam, maior=True))
    M["zona_alta"] = (lambda hist, concs, i, tam:
        _topk(altas, _freq(hist, concs, i, 80), tam, maior=True))
    M["pares_freq"] = (lambda hist, concs, i, tam:
        _topk(pares, _freq(hist, concs, i, 80), tam, maior=True))
    M["impares_freq"] = (lambda hist, concs, i, tam:
        _topk(impares, _freq(hist, concs, i, 80), tam, maior=True))
    return M


# ------------------------------------------------------------------ SELECAO (frozen)
def selecionar_campeoes(frozen, M, tam=6):
    """Ranqueia metodos usando SO o banco congelado, numa fatia held-out
    interna [60%, fim]. Devolve lista de (nome, media_held_out)."""
    concs = sorted(frozen)
    lo = int(len(concs) * 0.6)
    regs = []
    for nome, fn in M.items():
        ac = []
        for i in range(lo, len(concs)):
            try:
                ac.append(len(fn(frozen, concs, i, tam) & frozen[concs[i]]))
            except Exception:
                pass
        a = np.array(ac) if ac else np.array([0.0])
        regs.append((nome, float(a.mean()), float((a >= 3).mean())))
    regs.sort(key=lambda x: -x[1])
    return regs


# ------------------------------------------------------------------ RASTREIO FORWARD
def rastreio_forward(frozen, fwd, M, tam=6, verbose=True):
    """Modo rolling: para cada concurso real 3033+, chuta usando SO o passado
    (congelado + reais anteriores) e confere contra o real. Sem vazamento."""
    fwd_concs = sorted(fwd)
    base_concs = sorted(frozen)
    # historico combinado que cresce; comeca so com o congelado
    hist = dict(frozen)
    resultados = {nome: [] for nome in M}          # acertos por concurso
    pools = {nome: {} for nome in M}               # pool chutado por concurso
    for c in fwd_concs:
        concs = sorted(hist)                        # tudo que ja aconteceu
        i = len(concs)                              # chuta o "proximo"
        real = fwd[c]
        for nome, fn in M.items():
            try:
                pool = fn(hist, concs, i, tam)
            except Exception:
                pool = set()
            resultados[nome].append(len(pool & real))
            pools[nome][c] = pool
        hist[c] = real                              # agora o real vira passado

    return fwd_concs, resultados, pools


def _baseline_sim(fwd, tam, n_sims=20000):
    """Distribuicao de acertos-medios de um POOL ALEATORIO de `tam` dezenas
    ao longo dos mesmos concursos forward. Baseline honesto."""
    fwd_concs = sorted(fwd)
    reais = [np.array(sorted(fwd[c])) for c in fwd_concs]
    medias = np.empty(n_sims)
    todas = np.arange(1, 61)
    for s in range(n_sims):
        tot = 0
        for real in reais:
            pool = RNG.choice(todas, size=tam, replace=False)
            tot += np.isin(real, pool).sum()
        medias[s] = tot / len(reais)
    return medias


def imprimir_rastreio(frozen, fwd, tam=6):
    print("\n" + "=" * 72)
    print("  RASTREIO FORWARD REAL - chutes congelados (<=3032) vs sorteios reais")
    print("=" * 72)
    banco_max = max(frozen)
    fwd_concs = sorted(fwd)
    print(f"  Banco congelado ate: {banco_max}   |   Concursos de teste: "
          f"{fwd_concs[0]}-{fwd_concs[-1]} ({len(fwd_concs)} reais)")
    print(f"  Pool por metodo: {tam} dezenas   |   Baseline: pool aleatorio (mesmos concursos)")

    M = construir_metodos()
    # 1) quem a SELECAO (so frozen) elegeu campeao ANTES de ver o futuro
    sel = selecionar_campeoes(frozen, M, tam)
    campeao_frozen = sel[0][0]
    top3_frozen = [s[0] for s in sel[:3]]
    print(f"\n  Campeao eleito SO no banco congelado (held-out interno): "
          f"{campeao_frozen}")
    print(f"  Top-3 do congelado: {', '.join(top3_frozen)}")

    # 2) roda o forward
    fwd_concs, res, pools = rastreio_forward(frozen, fwd, M, tam)

    # placar por metodo
    linhas = []
    for nome in M:
        a = np.array(res[nome], dtype=float)
        linhas.append((nome, a.mean(), int((a >= 3).sum()), int((a >= 4).sum()),
                       int(a.max()), a))
    linhas.sort(key=lambda x: -x[1])

    # baseline
    base = _baseline_sim(fwd, tam)
    base_mean = base.mean()

    print(f"\n  Baseline teorico (pool {tam}): media esperada de acertos/concurso "
          f"= {6*tam/60:.3f}")
    print(f"  Baseline simulado: {base_mean:.3f}  (pool aleatorio, {len(base)} sims)\n")
    print(f"  {'METODO':<14} {'media':>6} {'>=3':>4} {'>=4':>4} {'melhor':>6} "
          f"{'vs acaso':>9} {'p':>6}")
    print("  " + "-" * 58)
    for nome, media, t3, t4, mx, a in linhas:
        p = float((base >= media).mean())          # p empirico (1 cauda)
        z = (media - base_mean) / (base.std() + 1e-9)
        flag = ""
        if p < 0.05:
            flag = " <-- passa (raro)"
        marca = " *" if nome in top3_frozen else "  "
        print(f"  {nome:<14}{marca}{media:>6.3f} {t3:>4} {t4:>4} {mx:>6} "
              f"{z:>+8.2f} {p:>6.3f}{flag}")

    # placar concurso a concurso do campeao do congelado
    print(f"\n  Detalhe do campeao do congelado ({campeao_frozen}) concurso a concurso:")
    print(f"  {'conc':>5} {'chute (6 dezenas)':<26} {'sorteado':<26} {'ac':>3}")
    print("  " + "-" * 62)
    for c in fwd_concs:
        pool = sorted(pools[campeao_frozen][c])
        real = sorted(fwd[c])
        ac = len(set(pool) & set(real))
        print(f"  {c:>5} {' '.join(f'{x:02d}' for x in pool):<26} "
              f"{' '.join(f'{x:02d}' for x in real):<26} {ac:>3}")

    # veredito honesto
    algum = any(float((base >= m).mean()) < 0.05 for _, m, *_ in linhas)
    print("\n  " + "-" * 68)
    if not algum:
        print("  VEREDITO: nenhum metodo supera o pool aleatorio nos concursos reais")
        print(f"  (p<0.05). Os acertos estao na taxa do acaso - consistente com tudo")
        print(f"  o que o projeto ja achou. So {len(fwd_concs)} concursos de teste: o poder")
        print(f"  estatistico e baixo; o placar cresce a cada concurso novo no JSON.")
    else:
        print("  ATENCAO: algum metodo passou (p<0.05) com so "
              f"{len(fwd_concs)} concursos.")
        print("  Pode ser real OU sorte de amostra pequena. So confirma com mais")
        print("  concursos - adicione os proximos no JSON e rode de novo.")
    return linhas, pools, sel


# ------------------------------------------------------------------ COBERTURA
def cobertura_forward(frozen, fwd, tam=6):
    print("\n" + "=" * 72)
    print("  COBERTURA FORWARD - o GRUPO COMBINADO fecha os 6? (objetivo do Doug)")
    print("=" * 72)
    M = construir_metodos()
    sel = selecionar_campeoes(frozen, M, tam)
    fwd_concs = sorted(fwd)
    hist = dict(frozen)

    for K in [3, 4, 5]:                              # nro de metodos unidos
        top = [s[0] for s in sel[:K]]
        hist = dict(frozen)
        fecha6 = fecha5 = 0
        tams = []
        for c in fwd_concs:
            concs = sorted(hist)
            i = len(concs)
            uni = set()
            for nome in top:
                try:
                    uni |= M[nome](hist, concs, i, tam)
                except Exception:
                    pass
            tams.append(len(uni))
            inter = len(uni & fwd[c])
            if inter == 6:
                fecha6 += 1
            if inter >= 5:
                fecha5 += 1
            hist[c] = fwd[c]
        tam_m = np.mean(tams)
        p_acaso = comb(int(round(tam_m)), 6) / comb(60, 6)
        esperado6 = p_acaso * len(fwd_concs)
        print(f"\n  Uniao dos top-{K} metodos ({', '.join(top)}):")
        print(f"    pool medio = {tam_m:.1f} dezenas")
        print(f"    fecha os 6: {fecha6}/{len(fwd_concs)}   (esperado no acaso: "
              f"{esperado6:.2f})")
        print(f"    pega >=5 : {fecha5}/{len(fwd_concs)}")
    print("\n  Nota: com pool de ~12-18 dezenas, fechar os 6 e raro por lei de")
    print("  cobertura (nao de metodo). O 'esperado no acaso' e a regua honesta.")


# ------------------------------------------------------------------ CHUTE FRIO
def chute_frio(frozen, fwd, tam=6):
    """O chute do PROXIMO concurso ainda nao sorteado, usando TODO o passado
    real disponivel (congelado + forward ja conhecidos)."""
    print("\n" + "=" * 72)
    print("  CHUTE DO PROXIMO CONCURSO (usa todo o passado real conhecido)")
    print("=" * 72)
    M = construir_metodos()
    sel = selecionar_campeoes(frozen, M, tam)
    top3 = [s[0] for s in sel[:3]]
    hist = dict(frozen)
    hist.update(fwd)
    concs = sorted(hist)
    i = len(concs)
    prox = concs[-1] + 1
    print(f"\n  Proximo concurso a sair: {prox}")
    print(f"  (top-3 metodos eleitos no banco congelado: {', '.join(top3)})\n")
    todas = set()
    for nome in top3:
        pool = sorted(M[nome](hist, concs, i, tam))
        todas |= set(pool)
        print(f"    {nome:<14}: {' '.join(f'{x:02d}' for x in pool)}")
    print(f"\n  GRUPO COMBINADO ({len(todas)} dezenas): "
          f"{' '.join(f'{x:02d}' for x in sorted(todas))}")
    print(f"\n  AVISO HONESTO: nenhum metodo passou no teste forward acima do acaso.")
    print(f"  Este chute NAO tem vantagem comprovada sobre um palpite aleatorio.")
    return prox, top3, todas


# ------------------------------------------------------------------ EXCEL
def exportar_excel(frozen, fwd, linhas, pools, sel, tam=6):
    wb = openpyxl.Workbook()
    HF = Font(bold=True, color="FFFFFF"); HFIL = PatternFill("solid", fgColor="1A3A5C")
    OURO = PatternFill("solid", fgColor="FFD700")
    VERDE = PatternFill("solid", fgColor="C6EFCE")
    fwd_concs = sorted(fwd)
    top3_frozen = [s[0] for s in sel[:3]]

    ws = wb.active; ws.title = "PLACAR_FORWARD"
    ws.append(["metodo", "media_acertos", ">=3", ">=4", "melhor",
               "eleito_no_congelado?"])
    for c in ws[1]:
        c.font = HF; c.fill = HFIL
    for nome, media, t3, t4, mx, a in linhas:
        ws.append([nome, round(media, 3), t3, t4, mx,
                   "SIM" if nome in top3_frozen else ""])
        if nome == linhas[0][0]:
            for cc in range(1, 7):
                ws.cell(ws.max_row, cc).fill = OURO
    for col, w in zip("ABCDEF", [16, 14, 6, 6, 8, 20]):
        ws.column_dimensions[col].width = w

    # aba concurso a concurso do campeao do congelado
    ws2 = wb.create_sheet("CAMPEAO_CONCURSO")
    campeao = top3_frozen[0]
    ws2.append([f"campeao do congelado: {campeao}"])
    ws2.append(["concurso", "chute", "sorteado", "acertos"])
    for c in ws2[2]:
        c.font = HF; c.fill = HFIL
    for c in fwd_concs:
        pool = sorted(pools[campeao][c]); real = sorted(fwd[c])
        ac = len(set(pool) & set(real))
        ws2.append([c, " ".join(f"{x:02d}" for x in pool),
                    " ".join(f"{x:02d}" for x in real), ac])
        if ac >= 3:
            for cc in range(1, 5):
                ws2.cell(ws2.max_row, cc).fill = VERDE
    for col, w in zip("ABCD", [10, 26, 26, 9]):
        ws2.column_dimensions[col].width = w

    cam = os.path.join(RAIZ, "Resultado", "arch_relatorios", "ARCH_MODULO25_RASTREIO.xlsx")
    wb.save(cam)
    print(f"\n  [OK] {os.path.basename(cam)}")


# ------------------------------------------------------------------ MAIN
def contexto_rastreio(n=15):
    """Rastreio de CONTEXTO: os ultimos N concursos com data, dia da semana,
    fase da lua, premio e ganhadores REAIS (via arch_dados). Nao preve nada -
    da qualidade ao rastreio (o Doug pediu: periodo/data/premio por concurso)."""
    print("\n" + "=" * 78)
    print("  RASTREIO DE CONTEXTO — periodo / data / premio por concurso (dados reais)")
    print("=" * 78)
    try:
        import arch_dados
    except Exception as e:
        print(f"  [ERRO] arch_dados indisponivel: {e}"); return
    enr = arch_dados.carregar_enriquecido()
    ganh = arch_dados.carregar_ganhadores()
    concs = sorted(enr)[-n:]
    DIA = {"Monday": "seg", "Tuesday": "ter", "Wednesday": "qua", "Thursday": "qui",
           "Friday": "sex", "Saturday": "sab", "Sunday": "dom"}
    print(f"\n  {'conc':>5} {'data':<11}{'dia':>4} {'fase lua':<16}"
          f"{'sorteio':<22}{'ganh6':>6}{'premio(R$)':>14}")
    print("  " + "-" * 76)
    for c in concs:
        e = enr[c]
        d = e["data"].strftime("%d/%m/%Y") if e["data"] else "-"
        # dia-da-semana direto da data (sempre disponivel, leak-safe)
        DIAN = ["seg", "ter", "qua", "qui", "sex", "sab", "dom"]
        dia = DIAN[e["data"].weekday()] if e["data"] else \
            DIA.get(str(e["seguro"].get("Dia_Semana", "")), "")
        fase = str(e["seguro"].get("Fase Nome", "") or "")[:15]
        nums = " ".join(f"{x:02d}" for x in sorted(e["nums"]))
        g = ganh.get(c, {})
        g6 = g.get("ganh6", "")
        pr = g.get("premio6", 0) or 0
        prtxt = f"{pr:,.0f}" if pr else ("ACUMULOU" if g.get("acumulou") else "-")
        print(f"  {c:>5} {d:<11}{dia:>4} {fase:<16}{nums:<22}{str(g6):>6}{prtxt:>14}")
    # resumo de contexto (leak-safe): distribuicao por dia da semana / acumulo
    from collections import Counter
    dias = Counter(DIA.get(str(enr[c]["seguro"].get("Dia_Semana", "")), "?")
                   for c in enr if enr[c]["seguro"].get("Dia_Semana"))
    acum = sum(1 for c in ganh if ganh[c].get("acumulou"))
    print(f"\n  Contexto do banco: sorteios por dia -> {dict(dias)}")
    print(f"  Taxa de acumulo: {100*acum/max(1,len(ganh)):.1f}%  "
          f"({acum}/{len(ganh)} concursos sem ganhador 6)")
    print("  (contexto e leak-safe: data/dia/lua/premio sao conhecidos, nao preveem dezenas)")


def main():
    frozen = carregar_frozen()
    fwd, congelado_em = carregar_forward()
    print(f"[dados] banco congelado: {len(frozen)} concursos (ate {max(frozen)})")
    if not fwd:
        print("[ERRO] sem resultados_forward.json - nada para rastrear.")
        print("       Crie dados_sena/resultados_forward.json com os reais 3033+.")
        return
    print(f"[dados] resultados forward reais: {len(fwd)} concursos "
          f"({min(fwd)}-{max(fwd)})")

    tudo = "--tudo" in sys.argv
    linhas = pools = sel = None
    if "--rastreio" in sys.argv or tudo:
        linhas, pools, sel = imprimir_rastreio(frozen, fwd)
    if "--cobertura" in sys.argv or tudo:
        cobertura_forward(frozen, fwd)
    if "--chute" in sys.argv or tudo:
        chute_frio(frozen, fwd)
    if "--contexto" in sys.argv or tudo:
        contexto_rastreio()
    if (linhas is not None) and ("--rastreio" in sys.argv or tudo):
        try:
            exportar_excel(frozen, fwd, linhas, pools, sel)
        except Exception as e:
            print(f"  [aviso] excel falhou: {e}")
    if not tudo and not any(x in sys.argv for x in
                            ["--rastreio", "--cobertura", "--chute", "--contexto"]):
        print("\nUso: --rastreio | --cobertura | --chute | --contexto | --tudo")


if __name__ == "__main__":
    main()
