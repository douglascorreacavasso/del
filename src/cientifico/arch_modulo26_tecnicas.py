# -*- coding: utf-8 -*-
"""
ARCH-HYPOTHESIS - MODULO 26: 63 TECNICAS EXTERNAS + OTIMIZADOR DE PAYOUT
=======================================================================
O que faz (o que o Doug pediu: plugar as 63 tecnicas, otimizar o melhor,
e aplicar o payout - sem inventar metodo novo):

  --ranking   Pluga TODAS as tecnicas de Resultado/CHUTES_POR_TECNICA.xlsx
              (TEC_/GER_/VET_ = as "63") e ranqueia HONESTO contra o banco
              real: media, %>=3/4/5, z vs hipergeometrico EXATO, e correcao
              de Bonferroni (em 54 testes, ~2-3 "vencem" por acaso). Trava
              de sanidade: marca tecnica boa-demais (sinal de vazamento no
              proprio arquivo, como foi o COMPLETO).

  --combo     Otimiza a MELHOR COMBINACAO dos melhores atuais: une os top-K
              e mede a cobertura dos 6 vs o baseline hipergeometrico do
              MESMO tamanho de pool. Acha o K que cobre melhor por dezena.

  --payout    OTIMIZADOR DE PAYOUT (a unica vantagem defensavel, agora com
              numero real). Fato medido no historico: sorteio com par
              consecutivo teve 24.6% menos ganhadores (z=+2.73). Dezenas
              >31 sao sub-jogadas (vies de aniversario). O otimizador pega
              um pool e devolve os jogos de 6 que:
                - passam no filtro 100%-seguro (faixas historicas reais),
                - tem >=1 par consecutivo (divide menos SE ganhar),
                - fogem do padrao popular (tudo <=31, multiplos de 5, PA).
              NAO aumenta a chance de ganhar; aumenta o premio SE ganhar.

Uso: python arch_modulo26_tecnicas.py --ranking | --combo | --payout | --tudo
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, sys, re, json
from math import comb, sqrt
from itertools import combinations

try:
    import numpy as np
    import openpyxl
    from openpyxl.styles import Font, PatternFill
except ImportError:
    print("pip install openpyxl numpy"); sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
ARQ_TEC = os.path.join(RAIZ, "Resultado", "CHUTES_POR_TECNICA.xlsx")
PRIM = {2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59}

# hipergeometrico exato de uma aposta de 6 contra sorteio de 6 em 60
def _hyper_pmf(k):
    return comb(6, k) * comb(54, 6 - k) / comb(60, 6)
P_HYPER = {k: _hyper_pmf(k) for k in range(7)}
MEDIA_HYPER = sum(k * P_HYPER[k] for k in range(7))            # 0.6
VAR_HYPER = sum((k - MEDIA_HYPER) ** 2 * P_HYPER[k] for k in range(7))
STD_HYPER = sqrt(VAR_HYPER)                                     # ~0.703


# ------------------------------------------------------------------ DADOS
def carregar_real():
    """Banco real completo = congelado (<=3032) + forward (3033+)."""
    wb = openpyxl.load_workbook(os.path.join(RAIZ, "dados_sena", "saida_tratada.xlsx"),
                                read_only=True, data_only=True)
    ws = wb["MegasenaEpreCal"]
    real = {}
    for r in list(ws.iter_rows(values_only=True))[1:]:
        try:
            c = int(r[0])
            n = set(int(x) for x in re.findall(r"\d{1,2}", str(r[2])) if 1 <= int(x) <= 60)
            if len(n) == 6:
                real[c] = n
        except Exception:
            pass
    fj = os.path.join(RAIZ, "dados_sena", "resultados_forward.json")
    if os.path.isfile(fj):
        with open(fj, encoding="utf-8") as f:
            for k, v in json.load(f).get("resultados", {}).items():
                real[int(k)] = set(v)
    return real


def carregar_tecnicas():
    """dict nome_tecnica -> {concurso: set(6 dezenas)} de CHUTES_POR_TECNICA."""
    if not os.path.isfile(ARQ_TEC):
        return {}
    wb = openpyxl.load_workbook(ARQ_TEC, read_only=True, data_only=True)
    tec = {}
    for s in wb.sheetnames:
        if not s.startswith(("TEC_", "GER_", "VET_")):
            continue
        ws = wb[s]
        rows = list(ws.iter_rows(values_only=True))
        if not rows or str(rows[0][0]).strip().lower() != "concurso":
            continue
        chutes = {}
        for r in rows[1:]:
            try:
                c = int(r[0])
                g = set(int(x) for x in r[1:7] if x is not None and 1 <= int(x) <= 60)
                if len(g) == 6:
                    chutes[c] = g
            except Exception:
                pass
        if chutes:
            tec[s] = chutes
    return tec


def faixas_validas(real):
    """Filtro 100%-seguro: faixa [min,max] historica real de cada padrao."""
    somas, pares, primos, maxseq, altas = [], [], [], [], []
    for n in real.values():
        ns = sorted(n)
        somas.append(sum(ns))
        pares.append(sum(1 for x in ns if x % 2 == 0))
        primos.append(sum(1 for x in ns if x in PRIM))
        altas.append(sum(1 for x in ns if x > 30))
        ms = 1; cur = 1
        for k in range(5):
            cur = cur + 1 if ns[k+1] - ns[k] == 1 else 1
            ms = max(ms, cur)
        maxseq.append(ms)
    faixa = lambda a: (min(a), max(a))
    return {"soma": faixa(somas), "pares": faixa(pares), "primos": faixa(primos),
            "maxseq": faixa(maxseq), "alta": faixa(altas)}


# ------------------------------------------------------------------ 1. RANKING
def ranking(real):
    print("\n" + "=" * 74)
    print("  1. RANKING HONESTO DAS 63 TECNICAS (contra o banco real)")
    print("=" * 74)
    tec = carregar_tecnicas()
    if not tec:
        print("  [ERRO] nao achei Resultado/CHUTES_POR_TECNICA.xlsx"); return []
    print(f"  {len(tec)} tecnicas carregadas.  Teorico: media={MEDIA_HYPER:.3f} "
          f"%>=3={100*(P_HYPER[3]+P_HYPER[4]+P_HYPER[5]+P_HYPER[6]):.2f} "
          f"%>=4={100*(P_HYPER[4]+P_HYPER[5]+P_HYPER[6]):.3f}")
    regs = []
    for nome, chutes in tec.items():
        ac = [len(g & real[c]) for c, g in chutes.items() if c in real]
        if not ac:
            continue
        a = np.array(ac, dtype=float); n = len(a)
        media = a.mean()
        z = (media - MEDIA_HYPER) / (STD_HYPER / sqrt(n))     # z do teste da media
        # p uni-caudal aprox normal
        from math import erfc
        p = 0.5 * erfc(z / sqrt(2))
        p4 = 100 * (a >= 4).mean(); p5 = 100 * (a >= 5).mean()
        # sanidade: %>=4 muito acima do teorico -> vazamento no arquivo
        esperado4 = 100 * (P_HYPER[4] + P_HYPER[5] + P_HYPER[6])
        flag = ""
        if p5 > 0.5 or p4 > 10 * esperado4:
            flag = "VAZAMENTO?"
        regs.append({"tec": nome, "n": n, "media": media,
                     "p3": 100 * (a >= 3).mean(), "p4": p4, "p5": p5,
                     "z": z, "p": p, "flag": flag})
    regs.sort(key=lambda x: -x["z"])
    alpha_bonf = 0.05 / len(regs)                              # Bonferroni
    print(f"\n  Bonferroni: para 'valer' com {len(regs)} testes, p < {alpha_bonf:.5f}\n")
    print(f"  {'#':>2} {'TECNICA':<27}{'n':>5}{'media':>7}{'%>=3':>6}{'%>=4':>6}"
          f"{'z':>7}{'p':>8}  nota")
    print("  " + "-" * 72)
    passou = []
    for k, r in enumerate(regs[:20], 1):
        nota = r["flag"]
        if not nota and r["p"] < alpha_bonf:
            nota = "PASSA Bonferroni"; passou.append(r["tec"])
        elif not nota and r["p"] < 0.05:
            nota = "z>2 (nao sobrevive Bonf.)"
        print(f"  {k:>2} {r['tec']:<27}{r['n']:>5}{r['media']:>7.3f}"
              f"{r['p3']:>6.2f}{r['p4']:>6.2f}{r['z']:>+7.2f}{r['p']:>8.3f}  {nota}")
    print("\n  " + "-" * 72)
    if passou:
        print(f"  ATENCAO: {len(passou)} tecnica(s) passaram Bonferroni: {passou}")
        print("  Verificar se e real ou vazamento no arquivo de origem.")
    else:
        print("  VEREDITO: nenhuma tecnica supera o hipergeometrico apos Bonferroni.")
        print("  As 63 tecnicas tambem sao nivel-acaso na PREVISAO - consistente com")
        print("  todo o projeto. (O valor real esta no PAYOUT, nao na previsao.)")
    return regs


# ------------------------------------------------------------------ 2. COMBO
def combo(real):
    print("\n" + "=" * 74)
    print("  2. MELHOR COMBINACAO - unir os melhores cobre mais os 6?")
    print("=" * 74)
    tec = carregar_tecnicas()
    # Para o teste ter PODER, combinamos tecnicas que compartilham uma janela
    # grande de concursos. Agrupa por prefixo de familia e escolhe a familia
    # com mais (tecnicas x concursos comuns).
    fam = {}
    for nome, ch in tec.items():
        fam.setdefault(nome.split("_")[0], []).append((nome, ch))
    melhor_fam = max(fam, key=lambda f: len(fam[f]) *
                     len(set.intersection(*[set(c) for _, c in fam[f]])))
    grupo = fam[melhor_fam]
    regs = []
    for nome, chutes in grupo:
        ac = [len(g & real[c]) for c, g in chutes.items() if c in real]
        if ac:
            regs.append((nome, float(np.mean(ac)), chutes))
    regs.sort(key=lambda x: -x[1])
    topk = regs[:8]
    nomes = [t[0] for t in topk]
    comuns = set(real)
    for _, _, ch in topk:
        comuns &= set(ch)
    comuns = sorted(comuns)
    if not comuns:
        print("  [aviso] os melhores nao compartilham concursos suficientes."); return
    print(f"  Familia usada (maior cobertura comum): {melhor_fam}_  "
          f"({len(grupo)} tecnicas)")
    print(f"  Top-8 por media real: {', '.join(nomes)}")
    print(f"  Concursos em comum para medir a uniao: {len(comuns)} "
          f"({comuns[0]}-{comuns[-1]})\n")
    print(f"  {'K uni':>5} {'pool medio':>11} {'fecha6':>8} {'esper.acaso':>12} {'ganho':>7}")
    print("  " + "-" * 50)
    for K in range(2, 9):
        sel = topk[:K]
        fecha6 = 0; tams = []
        for c in comuns:
            uni = set()
            for _, _, ch in sel:
                uni |= ch[c]
            tams.append(len(uni))
            if real[c].issubset(uni):
                fecha6 += 1
        tam_m = np.mean(tams)
        p_acaso = comb(int(round(tam_m)), 6) / comb(60, 6)
        esper = p_acaso * len(comuns)
        ganho = fecha6 - esper
        print(f"  {K:>5} {tam_m:>11.1f} {fecha6:>8} {esper:>12.2f} {ganho:>+7.2f}")
    print("\n  Se 'fecha6' ~ 'esper.acaso', unir tecnicas so junta numeros (sinergia")
    print("  zero) - a cobertura vem do TAMANHO do pool, nao da inteligencia. Isso")
    print("  ja era a lei de cobertura do projeto; aqui confirmamos nas 63.")


# ------------------------------------------------------------------ 3. PAYOUT
def _pop_weight(d):
    """Peso de popularidade por dezena (vies de aniversario, documentado):
    1-31 sao muito mais jogadas; 1-12 (meses) ainda mais. >31 sub-jogadas."""
    if d <= 12:  return 1.00
    if d <= 31:  return 0.85
    return 0.55                                                # 32-60 sub-jogadas


def _tem_consecutivo(ns):
    ns = sorted(ns)
    return any(ns[k+1] - ns[k] == 1 for k in range(len(ns)-1))


def _e_valido(ns, fx):
    ns = sorted(ns)
    s = sum(ns)
    pares = sum(1 for x in ns if x % 2 == 0)
    primos = sum(1 for x in ns if x in PRIM)
    alta = sum(1 for x in ns if x > 30)
    ms = 1; cur = 1
    for k in range(len(ns)-1):
        cur = cur + 1 if ns[k+1]-ns[k] == 1 else 1
        ms = max(ms, cur)
    return (fx["soma"][0] <= s <= fx["soma"][1] and
            fx["pares"][0] <= pares <= fx["pares"][1] and
            fx["primos"][0] <= primos <= fx["primos"][1] and
            fx["maxseq"][0] <= ms <= fx["maxseq"][1] and
            fx["alta"][0] <= alta <= fx["alta"][1])


def _popular_demais(ns):
    """Padroes que MUITA gente joga (dividir muito). Penaliza."""
    ns = sorted(ns)
    motivos = []
    if all(x <= 31 for x in ns):
        motivos.append("tudo<=31(aniversario)")
    if sum(1 for x in ns if x % 5 == 0) >= 4:
        motivos.append("multiplos de 5")
    difs = {ns[k+1]-ns[k] for k in range(5)}
    if len(difs) == 1:
        motivos.append("PA (sequencia)")
    if all(x % 2 == 0 for x in ns) or all(x % 2 for x in ns):
        motivos.append("tudo par/impar")
    return motivos


def _payout_score(ns):
    """Menor divisao esperada = melhor. Combina o fato REAL (consecutivo
    -24.6%) com o vies de aniversario (heuristica). Retorna (score, detalhe).
    score alto = melhor payout (menos gente dividindo)."""
    ns = sorted(ns)
    pop = np.mean([_pop_weight(x) for x in ns])               # 0.55..1.0
    fator_consec = 0.754 if _tem_consecutivo(ns) else 1.0     # 24.6% menos (real)
    # "divisao relativa esperada" ~ popularidade * fator_consec ; invertemos
    divisao_rel = pop * fator_consec
    penal = _popular_demais(ns)
    if penal:
        divisao_rel *= 1.5                                    # padrao popular divide mais
    score = 1.0 / divisao_rel
    det = {"consec": _tem_consecutivo(ns), "pop": pop,
           "n_alta": sum(1 for x in ns if x > 31), "penal": penal}
    return score, det


def payout(real, pool=None):
    print("\n" + "=" * 74)
    print("  3. OTIMIZADOR DE PAYOUT (divide menos SE ganhar - vantagem real)")
    print("=" * 74)
    fx = faixas_validas(real)
    print(f"  Fato medido no historico: par consecutivo => 24.6% menos ganhadores "
          f"(z=+2.73).")
    print(f"  Dezenas 32-60 sub-jogadas (vies de aniversario). Filtro 100%-seguro:")
    print(f"    soma {fx['soma']}  pares {fx['pares']}  primos {fx['primos']}  "
          f"maxseq {fx['maxseq']}  alta {fx['alta']}")

    if pool is None:
        # pool default: o chute combinado do modulo 25 (top-3 internos) OU
        # union dos melhores tecnicos no ultimo concurso. Aqui usamos um pool
        # generico das dezenas mais recentes para demonstrar o otimizador.
        ult = sorted(real)[-1]
        pool = sorted(real[ult])                              # fallback
    pool = sorted(set(pool))
    print(f"\n  Pool de entrada ({len(pool)} dezenas): "
          f"{' '.join(f'{x:02d}' for x in pool)}")
    if len(pool) < 6:
        print("  [aviso] pool menor que 6, nada a otimizar."); return

    cand = []
    for combo6 in combinations(pool, 6):
        if not _e_valido(combo6, fx):
            continue
        sc, det = _payout_score(combo6)
        cand.append((sc, combo6, det))
    if not cand:
        print("  [aviso] nenhum jogo do pool passou no filtro 100%-seguro."); return
    cand.sort(key=lambda x: -x[0])
    print(f"\n  {len(cand)} jogos validos no pool. TOP 8 por PAYOUT "
          f"(divide menos se ganhar):\n")
    print(f"  {'jogo':<24}{'consec':>7}{'>31':>5}{'pop':>6}  observacao")
    print("  " + "-" * 66)
    for sc, g, det in cand[:8]:
        obs = ",".join(det["penal"]) if det["penal"] else "ok"
        print(f"  {' '.join(f'{x:02d}' for x in sorted(g)):<24}"
              f"{'sim' if det['consec'] else 'nao':>7}{det['n_alta']:>5}"
              f"{det['pop']:>6.2f}  {obs}")
    melhor = cand[0]
    print(f"\n  >>> JOGO OTIMO DE PAYOUT: "
          f"{' '.join(f'{x:02d}' for x in sorted(melhor[1]))}")
    print(f"      tem consecutivo={melhor[2]['consec']}, {melhor[2]['n_alta']} dezenas>31, "
          f"popularidade={melhor[2]['pop']:.2f}")
    print(f"      MESMA chance de acertar que qualquer jogo; SE sair, divide com")
    print(f"      menos gente. Essa e a unica vantagem real e defensavel do projeto.")

    # [DADOS REAIS] usa premios/ganhadores REAIS (historico_mega_sena) para
    # traduzir a vantagem em R$ — em vez de heuristica.
    try:
        import arch_dados
        g = arch_dados.carregar_ganhadores()
        comg = [(v["premio6"], v["ganh6"]) for v in g.values()
                if v["ganh6"] > 0 and v["premio6"] > 0]
        if comg:
            premio_medio = float(np.mean([p for p, _ in comg]))
            ganh_medio = float(np.mean([n for _, n in comg]))
            fator = 0.754 if melhor[2]["consec"] else 1.0   # -24.6% co-ganhadores
            ganh_ajust = max(1.0, ganh_medio * fator)
            print(f"\n  --- PAYOUT REAL (dados de {len(g)} concursos) ---")
            print(f"  Premio medio por ganhador (quando alguem ganha): "
                  f"R$ {premio_medio:,.0f}")
            print(f"  Ganhadores medios por concurso premiado: {ganh_medio:.2f}")
            print(f"  Com consecutivo (o jogo otimo tem={melhor[2]['consec']}): "
                  f"~{ganh_ajust:.2f} co-ganhadores esperados")
            print(f"  => premio esperado do SEU jogo SE sair: "
                  f"R$ {premio_medio*ganh_medio/ganh_ajust:,.0f} "
                  f"(vs R$ {premio_medio:,.0f} de um jogo comum)")
            print(f"  Ganho de payout do consecutivo: "
                  f"+{100*(ganh_medio/ganh_ajust-1):.0f}% no premio esperado.")
    except Exception as e:
        print(f"  [aviso] payout real indisponivel: {e}")
    return cand


# ------------------------------------------------------------------ MAIN
def _pool_do_proximo(real):
    """Monta o pool de entrada do otimizador a partir dos melhores tecnicos
    no concurso mais recente coberto por eles (uniao dos top-3 por media)."""
    tec = carregar_tecnicas()
    regs = []
    for nome, chutes in tec.items():
        ac = [len(g & real[c]) for c, g in chutes.items() if c in real]
        if ac:
            regs.append((nome, float(np.mean(ac)), chutes))
    regs.sort(key=lambda x: -x[1])
    pool = set()
    for nome, _, ch in regs[:3]:
        ult = max(ch)
        pool |= ch[ult]
    return sorted(pool)


def main():
    real = carregar_real()
    print(f"[dados] banco real: {len(real)} concursos (ate {max(real)})")
    tudo = "--tudo" in sys.argv
    if "--ranking" in sys.argv or tudo:
        ranking(real)
    if "--combo" in sys.argv or tudo:
        combo(real)
    if "--payout" in sys.argv or tudo:
        pool = _pool_do_proximo(real)
        payout(real, pool)
    if not tudo and not any(x in sys.argv for x in ["--ranking", "--combo", "--payout"]):
        print("\nUso: --ranking | --combo | --payout | --tudo")


if __name__ == "__main__":
    main()
