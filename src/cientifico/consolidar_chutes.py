import os
# -*- coding: utf-8 -*-
"""
MEGA PAINEL DE CHUTES - MEGA SENA  (v3)
======================================= NOVO NA v3:
  * DEDUPLICACAO REAL  - a mesma tecnica aparecia 3x (aba propria + aba resumo
    + arquivo final). Agora vira 1 linha, com a coluna 'fontes' dizendo em
    quantos lugares ela foi achada.
  * ABA "PAINEL"       - dashboard vivo. Voce cola as 6 dezenas em UMA celula
    e TODAS as abas reagem: pinta acertos, conta, calcula z-score, mostra a
    curva de cobertura contra o acaso.
  * ABA "APRENDIZADO"  - o ledger. Le o PLACAR_HISTORICO.csv e mantem o placar
    ACUMULADO de cada tecnica ao longo dos concursos, com z-score. E aqui que
    voce vai ver, com o tempo, se alguma tecnica escapa do acaso.
  * ABA "COBERTURA"    - a curva top-K: acertos observados x esperados.
  * Macros no arquivo PainelMega.bas (importar no Excel: Alt+F11 > Importar).
"""
PASTA_RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO]
os.makedirs(os.path.join(PASTA_RAIZ, "Resultado", "arch_estado"), exist_ok=True)  # [MIGRADO]
ULTIMO_CONCURSO_MANUAL = None
RESULTADO_ULTIMO_MANUAL = None
import os, re, sys, glob, math, csv, hashlib
from collections import Counter, defaultdict
try:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.formatting.rule import FormulaRule, CellIsRule
    from openpyxl.chart import LineChart, Reference
except ImportError:
    print("Falta openpyxl. Rode:  pip install openpyxl")
    sys.exit(1)
# ---- paleta ----
VERDE = PatternFill("solid", fgColor="C6EFCE")
VERM = PatternFill("solid", fgColor="FFC7CE")
AZUL = PatternFill("solid", fgColor="DDEBF7")
AMAR = PatternFill("solid", fgColor="FFD24D")
CAIXA = PatternFill("solid", fgColor="FFF2CC")
H_ID = PatternFill("solid", fgColor="404040")
H_ULT = PatternFill("solid", fgColor="833C00")
H_PRX = PatternFill("solid", fgColor="1F4E79")
H_APR = PatternFill("solid", fgColor="375623")
FB = Font(color="FFFFFF", bold=True)
BC = Border(*[Side(style="medium", color="BF8F00")] * 4)
# desvio-padrao dos acertos de UM chute (hipergeometrica 6 de 60)
SD1 = math.sqrt(6 * (6 / 60) * (54 / 60) * (54 / 59))   # ~0.7027
ACASO = 0.6
def para_int(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v
    if isinstance(v, float) and float(v).is_integer():
        return int(v)
    if isinstance(v, str) and re.fullmatch(r"\d{1,2}", v.strip()):
        return int(v.strip())
    return None
def valido(s):
    return (len(s) == 6 and len(set(s)) == 6 and all(isinstance(x, int) and 1 <= x <= 60 for x in s))
def sem_acento(s):
    return str(s).translate(str.maketrans("ÁÀÂÃÉÊÍÓÔÕÚÇáàâãéêíóôõúç", "AAAAEEIOOOUCaaaaeeiooouc")).upper()
KW_CHUTE = ("CHUTE", "APOSTA", "PALPITE", "SUGEST", "CARTAO", "PREVIS", "PROXIM", "EXTRAPOL", "RECOMEND", "BILHETE")
KW_BLOQ = ("RESULTADO", "SORTEAD", "SORTEIO", "HISTORIC", "FREQUENC", "ATRASO", "ESTATIST", "CONCURSOS", "DEZENAS_SORT", "JOGOS")
# [ANTIVAZAMENTO] abas que sao FONTE DE GABARITO (features com resultado do proprio
# [ANTIVAZAMENTO] concurso, ou base com os numeros reais). NUNCA contam como chute.
ABAS_GABARITO = ('dados_AI_pro', 'MegasenaEpreCal', 'Numeros', 'Analise_Por_Concurso', 'Agrupamentos')
def _eh_gabarito(nome_aba):
    n = str(nome_aba).strip().lower()
    return any(g.lower() == n for g in ABAS_GABARITO)

# [ANTIVAZAMENTO] marca tecnicas de backtest como suspeitas de ver o gabarito
def _marca_suspeito(nome_tec, nome_aba):
    if "backtest" in str(nome_aba).lower():
        return str(nome_tec) + " [SUSPEITO_BACKTEST]"
    return nome_tec
KW_PROX = ("PROXIM", "PREVIS", "EXTRAPOL", "FUTURO")
PAD = re.compile(r"(?<!\d)\d{1,2}(?:\s* [-,;/]\s*\d{1,2}){5}(?!\d)")
def extrai_seis(row):
    cel = [para_int(c) for c in row]
    for j in range(max(1, len(cel) - 5)):
        s = cel[j:j + 6]
        if all(x is not None for x in s)and valido(s):
            return sorted(s)
    for c in row:
        if isinstance(c, str):
            m = PAD.search(c)
            if m:
                n = [int(x) for x in re.findall(r"\d{1,2}", m.group(0))][:6]
                if valido(n):
                    return sorted(n)
    return None
# ============================ 1. VARRER ============================
arqs = []
for e in ("*.xlsx", "*.xlsm"):
    arqs += glob.glob(os.path.join(PASTA_RAIZ, "**", e), recursive=True)
vistos, arquivos = set(), []
for a in arqs:
    b = os.path.basename(a)
    if b.startswith("~$") or b.startswith("CONSOLIDADO_") or b.startswith("PAINEL_"):
        continue
    try:
        h = hashlib.md5(open(a, "rb").read()).hexdigest()
    except Exception:
        continue
    if h in vistos:
        continue
    vistos.add(h)
    arquivos.append(a)
print("\n" + "=" * 74)
print("  MEGA PAINEL DE CHUTES - MEGA SENA  (v3)")
print(f"  Arquivos unicos:{len(arquivos)}")
print("=" * 74 + "\n")
resultados, hits_rec, chutes = {}, defaultdict(set), []
for cam in arquivos:
    nome = os.path.basename(cam)
    try:
        wb = openpyxl.load_workbook(cam, data_only=True, read_only=True)
    except Exception as ex:
        print(f"  [PULADO] {nome:<42}{str(ex)[:28]}")
        continue
    nr = nc = 0
    arq_up = sem_acento(nome)
    for ws in wb.worksheets:
        # [ANTIVAZAMENTO] pula abas fonte-de-gabarito (anti data-leakage)
        if _eh_gabarito(getattr(ws, "title", "")):
            continue
        try:
            L = list(ws.iter_rows(values_only=True))
        except Exception:
            continue
        if not L:
            continue
        aba_up = sem_acento(ws.title)
        bloq = any(k in aba_up for k in KW_BLOQ) or any(k in arq_up for k in KW_BLOQ)
        kw = any(k in aba_up for k in KW_CHUTE)
        hdr = [str(c).strip().lower() if c is not None else "" for c in L[0]]
        # coluna de concurso pode se chamar "concurso" OU "concurso_alvo"
        col_conc = None
        for _cc in ("concurso", "concurso_alvo", "concurso alvo", "conc"):
            if _cc in hdr:
                col_conc = _cc
                break
        estrut = col_conc is not None and all(f"n{i}" in hdr for i in range(1, 7))
        tem_ac = "acertos" in hdr
        # ---- é REALMENTE uma aba de resultado oficial? ----
        # tem que ter PROVA de resultado (numeros_sorteados ou data de sorteio)
        # e NAO pode ter marcas de CHUTE (l1_n1, concurso_alvo, tecnica, hipotese,
        # hit_n, quase). Senao um arquivo chamado RESULTADOS.xlsx cheio de chutes
        # (aba META_Backtest com l1_n1...) seria lido como se fosse o sorteio real.
        prova_result = any(("sorte" in h) or ("numeros_sort" in h) or
                           ("dezenas_sort" in h) or ("data" in h) for h in hdr)
        marca_chute = any(re.match(r"l\d+_n\d", h) or ("alvo" in h) or
                          ("tecnica" in h) or ("hipotese" in h) or
                          ("hit_n" in h) or ("quase" in h) or ("origem" in h) or
                          ("regime" in h) for h in hdr)
        eh_oficial = bloq and not kw and prova_result and not marca_chute
        if eh_oficial:  # fonte de resultado oficial (de verdade)
            if "concurso" in hdr and not tem_ac:
                ic = hdr.index("concurso")
                # coluna de dezenas em texto (ex.: "3,13,15,16,46,47"), se existir
                # compara SEM acento ('numeros' casa com 'numeros sorteados')
                hdr_sa = [sem_acento(h) for h in hdr]   # devolve MAIUSCULO
                icol_dz = None
                for _k in ("NUMEROS SORTEADOS", "DEZENAS SORTEADAS", "BOLAS",
                           "NUMEROS", "DEZENAS", "SORTEADOS", "RESULTADO"):
                    for _i, _h in enumerate(hdr_sa):
                        if _k in _h:
                            icol_dz = _i
                            break
                    if icol_dz is not None:
                        break
                # colunas de data para IGNORAR (senao a data entra como dezena)
                cols_data = [i for i, h in enumerate(hdr)
                             if "data" in h or "sorteio" in h]
                for row in L[1:]:
                    c = para_int(row[ic]) if ic < len(row) else None
                    if c is None or not (1 <= c <= 9999):
                        continue
                    dz = []
                    # 1) preferir a coluna unica de dezenas em texto
                    if icol_dz is not None and icol_dz < len(row) and row[icol_dz]:
                        for tok in re.split(r"[\s,;./|-]+", str(row[icol_dz])):
                            x = para_int(tok)
                            if x is not None and 1 <= x <= 60 and x not in dz:
                                dz.append(x)
                    # 2) senao, varrer colunas (pulando concurso e datas)
                    if len(dz) != 6:
                        dz = []
                        for j, v in enumerate(row):
                            if j == ic or j in cols_data:
                                continue
                            x = para_int(v)
                            if x is not None and 1 <= x <= 60 and x not in dz:
                                dz.append(x)
                            if len(dz) == 6:
                                break
                    if valido(sorted(dz)):
                        resultados[c] = set(dz)
                        nr += 1
            continue
        if estrut:                                # chutes com backtest OU chute futuro
            ic = hdr.index(col_conc)
            idx = [hdr.index(f"n{i}") for i in range(1, 7)]
            ih = [hdr.index(f"hit_n{i}") if f"hit_n{i}" in hdr else None for i in range(1, 7)]
            th = all(x is not None for x in ih)
            # coluna com o NOME da tecnica (senao todas viram o nome da aba
            # e deduplicam para uma so — era um bug grave)
            hdr_sa2 = [sem_acento(h) for h in hdr]
            itec = None
            for _k in ("TECNICA", "METODO", "MODELO", "NOME", "ESTRATEGIA"):
                for _i, _h in enumerate(hdr_sa2):
                    if _k in _h:
                        itec = _i
                        break
                if itec is not None:
                    break
            for row in L[1:]:
                c = para_int(row[ic]) if ic < len(row) else None
                if c is None:
                    continue
                s = [para_int(row[i]) if i < len(row) else None for i in idx]
                if not (all(x is not None for x in s) and valido(s)):
                    continue
                # nome da tecnica: se a aba tem sufixo de papel (_Chute, _Backtest,
                # _Resumo, _PorJogo, _Final), a IDENTIDADE vem do nome da aba
                # (assim _Backtest e _Chute da mesma tecnica se juntam). So usa a
                # coluna 'tecnica/estrategia' quando a aba NAO tem esse sufixo.
                _aba_tem_sufixo = bool(re.search(
                    r"(?i)_(chute|chutes|backtest|resumo|porjogo|final|"
                    r"historic[ao])s?$", ws.title))
                if _aba_tem_sufixo:
                    _tecnome = ws.title
                else:
                    _tecnome = ws.title
                    if itec is not None and itec < len(row) and row[itec]:
                        _tecnome = str(row[itec]).strip()[:60]
                chutes.append((nome, ws.title, _tecnome, c, sorted(s), False))
                nc += 1
                if th:
                    for p in range(6):
                        if ih[p] < len(row) and para_int(row[ih[p]]) == 1:
                            hits_rec[c].add(s[p])
            continue
        if len(L) > 400 and not kw:               # aba livre
            continue
        for row in L[:400]:
            if not row:
                continue
            txt = sem_acento("".join(str(c) for c in row if c is not None))
            if any(k in txt for k in KW_BLOQ):
                continue
            if not (kw or any(k in txt for k in KW_CHUTE)):
                continue
            s = extrai_seis(row)
            if not s:
                continue
            rot = ""
            for c in row:
                if isinstance(c, str) and not re.fullmatch(r"[\d\s\-,;./]*", c.strip()):
                    rot = c.strip()[:55]
                    break
            mc = re.search(r"(?<!\d)([12][0-9]{3})(?!\d)", txt)
            chutes.append((nome, ws.title, rot or ws.title, int(mc.group(1))if mc else None, s, any(k in txt for k in KW_PROX) or any(k in aba_up for k in KW_PROX)))
            nc += 1
    wb.close()
    if nr or nc:
        print(f"  {nome:<44} resultados:{nr:>5}   chutes:{nc:>6}")
# ============================ 2. DETECTAR ============================
if ULTIMO_CONCURSO_MANUAL and RESULTADO_ULTIMO_MANUAL:
    ULT, RES = ULTIMO_CONCURSO_MANUAL, set(RESULTADO_ULTIMO_MANUAL)
else:
    # O RESULTADO REAL so pode vir de fonte OFICIAL (historico), NUNCA da uniao
    # dos acertos das tecnicas. Juntar os acertos espalhados de varias tecnicas
    # (2+3+1...) daria 6 dezenas falsas e marcaria acertos que nao existiram.
    fonte = {c: s for c, s in resultados.items() if len(s) == 6}
    if not fonte:
        print("\n  [ERRO] Nao achei o resultado OFICIAL no historico_mega_sena.xlsx.")
        print("         (Nao uso os 'hit_n' das tecnicas para isto - seria falso.)")
        print("         Preencha ULTIMO_CONCURSO_MANUAL/RESULTADO_ULTIMO_MANUAL no topo.")
        sys.exit(1)
    ULT, RES = max(fonte), fonte[max(fonte)]
PRX = ULT + 1
print(f"\n  >>> ULTIMO SORTEADO : {ULT}  - >  {sorted(RES)}")
print(f"  >>> PROXIMO A SAIR  : {PRX}\n")
# ============================ 3. DEDUPLICAR ============================
def norm(t):
    """normaliza o nome da tecnica. IMPORTANTE: remove sufixos de PAPEL
    (_BACKTEST, _CHUTE, _PORJOGO, _FINAL...) para que a MESMA tecnica que
    grava o historico numa aba e o chute-futuro em outra seja reconhecida
    como UMA so. Antes 'LAB_Dinamica_Backtest' e 'LAB_Dinamica_Chute' viravam
    duas tecnicas diferentes, e a versao Backtest aparecia 'sem chute futuro'."""
    base = sem_acento(t)
    # remove sufixos de papel SO NO FIM, repetidamente (podem estar empilhados
    # como '..._CHUTES_HISTORICA'); assim 'X_Backtest' e 'X_Chute' viram 'X'.
    for _ in range(3):
        for suf in ("BACKTEST", "PORJOGO", "POR JOGO", "CHUTES", "CHUTE",
                    "FINAL", "HISTORICA", "HISTORICO", "WALKFORWARD",
                    "WALK FORWARD"):
            base = re.sub(r"[ _\-]*" + suf + r"$", "", base)
    base = re.sub(r"[^A-Z0-9]", "", base)
    return base or re.sub(r"[^A-Z0-9]", "", sem_acento(t))
ult_por_tec, prx_por_tec, fontes = {}, {}, defaultdict(set)
def _melhor(atual, novo_s):
    # fica com o chute VALIDO de 6 dezenas; se ambos validos, mantem o 1o
    if atual is None:
        return novo_s
    return atual
for arq, aba, tec, c, s, fp in chutes:
    n = norm(tec)
    if c == ULT:
        if n not in ult_por_tec:
            ult_por_tec[n] = (tec, s)
        fontes[n].add(f"{arq}::{aba}")
    elif c == PRX or (c is None and fp):
        if n not in prx_por_tec:
            prx_por_tec[n] = (tec, s)
        fontes[n].add(f"{arq}::{aba}")
# TODAS as tecnicas (as que chutaram o ULT e/ou o PRX) entram na lista
linhas = []
def _nome_limpo(*nomes):
    # escolhe o nome mais apresentavel entre as variantes da mesma tecnica
    cand = [x for x in nomes if x]
    if not cand:
        return "?"
    # prefere o que NAO termina em sufixo de papel
    import re as _re
    def _tem_sufixo(x):
        return bool(_re.search(r"(?i)(backtest|porjogo|chute|final|historic)s?$",
                               _re.sub(r"[ _\-]+$", "", str(x).strip())))
    limpos = [x for x in cand if not _tem_sufixo(x)]
    pool = limpos or cand
    return min(pool, key=len)  # o mais curto/limpo
for n in sorted(set(ult_por_tec) | set(prx_por_tec)):
    _n_ult = ult_por_tec.get(n, (None,))[0]
    _n_prx = prx_por_tec.get(n, (None,))[0]
    tec = _nome_limpo(_n_ult, _n_prx)
    su = ult_por_tec[n][1] if n in ult_por_tec else [None] * 6
    sp = prx_por_tec[n][1] if n in prx_por_tec else [None] * 6
    # acertos = intersecao do chute do ULT com o RESULTADO REAL OFICIAL
    acs = sorted(RES & set(x for x in su if x)) if n in ult_por_tec else []
    na = len(acs) if n in ult_por_tec else None
    src = sorted(fontes[n])
    linhas.append((src[0].split("::")[0], src[0].split("::")[1], tec, len(src), su, na, acs, sp))
linhas.sort(key=lambda x: -(x[5] if x[5] is not None else -1))

# ===== COBERTURA COMBINADA (a pergunta do Doug, de forma HONESTA) =====
# Junta as dezenas que CADA tecnica acertou no ULT e ve quantas das 6 reais
# o CONJUNTO cobriu. Isto NAO diz que uma tecnica acertou tudo - diz quantas
# das 6 apareceram somando todos os chutes. E a metrica que ele quer, sem mentira.
_cobertas = set()
_por_dezena = {}
for _n in ult_por_tec:
    _tec, _su = ult_por_tec[_n]
    for _d in (RES & set(x for x in _su if x)):
        _cobertas.add(_d)
        _por_dezena.setdefault(_d, []).append(_tec)
_faltaram = sorted(RES - _cobertas)
COB_COMBINADA = {
    "reais": sorted(RES),
    "cobertas": sorted(_cobertas),
    "faltaram": _faltaram,
    "n_cobertas": len(_cobertas),
    "por_dezena": _por_dezena,
    "n_tecnicas": len(ult_por_tec),
}
print(f"\n  COBERTURA COMBINADA do {ULT} (todas as tecnicas juntas):")
print(f"    resultado real : {sorted(RES)}")
print(f"    o conjunto cobriu {len(_cobertas)}/6 dezenas: {sorted(_cobertas)}")
if _faltaram:
    print(f"    NENHUMA tecnica pegou: {_faltaram}")
_maxind = max((x[5] for x in linhas if x[5] is not None), default=0)
print(f"    melhor tecnica sozinha: {_maxind}/6 acertos "
      f"(o resto e ilusao de juntar varias)")
dupes = sum(x[3] - 1 for x in linhas)
print(f"  tecnicas UNICAS: {len(linhas)}(duplicatas eliminadas: {dupes})\n")
if not linhas:
    sys.exit(0)
# ============================ 4. EXCEL ============================
# Se existir MODELO_MACROS.xlsm na pasta, o painel sai JA COM AS MACROS.
MODELO = "MODELO_MACROS.xlsm"
COM_MACRO = os.path.exists(MODELO)
if COM_MACRO:
    wbo = openpyxl.load_workbook(MODELO, keep_vba=True)
    wbo.create_sheet("_tmp_")
    for nm in list(wbo.sheetnames):
        if nm != "_tmp_":
            del wbo[nm]
    SAIDA = os.path.join("Resultado", "paineis", f"PAINEL_{ULT}.xlsm"); os.makedirs(os.path.dirname(SAIDA), exist_ok=True)
    print(f"  (MODELO_MACROS.xlsm achado -> gerando .xlsm COM MACRO)\n")
else:
    wbo = openpyxl.Workbook()
    wbo.active.title = "_tmp_"
    SAIDA = os.path.join("Resultado", "paineis", f"PAINEL_{ULT}.xlsx"); os.makedirs(os.path.dirname(SAIDA), exist_ok=True)
    print("  (sem MODELO_MACROS.xlsm -> gerando .xlsx sem macro; veja o LEIAME)\n")
P = wbo.create_sheet("PAINEL")
C = wbo.create_sheet("COMPARATIVO")
R = wbo.create_sheet("RANKING")
CB = wbo.create_sheet("COBERTURA")
AP = wbo.create_sheet("APRENDIZADO")
EV = wbo.create_sheet("EVOLUCAO")
del wbo["_tmp_"]
IN = "PAINEL!$C$4"        # celula mestra onde se cola o resultado novo
# IMPORTANTE: a formatacao condicional do Excel NAO aceita referencia a outra
# aba. Por isso cada aba ganha um ESPELHO LOCAL do que foi colado no PAINEL:
#   celula ESP  -> =PAINEL!$C$4 (texto cru)
#   celula LIS  -> ",19,28,36,37,48,52," (normalizado, com virgulas nas pontas)
# e toda a formatacao passa a olhar so para essas duas celulas locais.
def espelho(ws, cel_esp, cel_lis):
    ws[cel_esp] = f"={IN}"
    ws[cel_lis] = (f'=IF({cel_esp}="","",","&SUBSTITUTE(SUBST ITUTE(SUBSTITUTE('f'{cel_esp},"",""),";",","),"-",",")&",")')
    for c in (cel_esp, cel_lis):
        ws[c].font = Font(size=8, color="BFBFBF")
def bate(cel, esp, lis):
    """VERDADEIRO se `cel` esta na lista
colada. Tudo com refs LOCAIS."""
    return (f'AND(${esp} <>"",OR(ISNUMBER(SEARCH(","& {cel}&",",${lis})),'
           
f'ISNUMBER(SEARCH(","&TEXT({cel},"00")&",", ${lis}))))')
# -------- COMPARATIVO --------
C.append(["IDENTIFICACAO", None, None, None, f"CHUTE DO {ULT} (sorteado)", None, None, None, None, None, None, None, f"CHUTE DO {PRX} (a sair)", None, None, None, None, None, None])
C.append(["arquivo", "aba", "tecnica", "fontes", "u1", "u2", "u3", "u4", "u5", "u6", "ACERTOS", "quais", "p1", "p2", "p3", "p4", "p5", "p6", "CONFERE"])
C.merge_cells("A1:D1");
C.merge_cells("E1:L1");
C.merge_cells("M1:S1")
for col, f in ((1, H_ID), (5, H_ULT), (13, H_PRX)):
    x = C.cell(row=1, column=col); x.fill = f; x.font = FB
    x.alignment = Alignment(horizontal="center")
for c in C[2]:
    c.fill = H_ID; c.font = FB; c.alignment = Alignment(horizontal="center")
for arq, aba, tec, nf, su, na, acs, sp in linhas:
    C.append([arq, aba, tec, nf] + su + [na if na is not None else "- ", " ".join(f"{d:02d}" for d in acs) if acs else "-"] + sp + [None])
    r = C.max_row
    for i in range(6):
        if su[i] is not None:
            C.cell(row=r, column=5 + i).fill = VERDE if su[i] in RES else VERM
    for i in range(6):
        if sp[i] is not None:
            C.cell(row=r, column=13 + i).fill = AZUL
    C.cell(row=r, column=19).value = (f'=IF($U$1="","",SUMPRODUCT(-- ((ISNUMBER(SEARCH(","&M{r}:R{r}&",",$V$1))+ '
       
f'ISNUMBER(SEARCH(","&TEXT(M{r}:R{r},"00")& ",",$V$1)))>0)))')
    C.cell(row=r, column=19).alignment = Alignment(horizontal="center")
FIM = C.max_row
espelho(C, "U1", "V1")
C["U2"] = "(espelho do PAINEL!C4 - nao apagar)"
C["U2"].font = Font(size=8, italic=True, color="BFBFBF")
C.freeze_panes = "E3"
C.auto_filter.ref = f"A2:S{FIM}"
for i, w in enumerate([30, 22, 28, 7] + [4] * 6 + [8, 17] + [4] * 6 + [9], 1):
    C.column_dimensions[get_column_letter(i)].width = w
C.conditional_formatting.add(f"M3:R{FIM}", FormulaRule(formula=[bate("M3", "U$1", "V$1")], fill=AMAR, stopIfTrue=False))
C.conditional_formatting.add(f"S3:S{FIM}",
   
CellIsRule(operator="greaterThanOrEqual", formula=["3"], fill=AMAR, font=Font(bold=True)))
C.conditional_formatting.add(f"K3:K{FIM}",
   
CellIsRule(operator="greaterThanOrEqual", formula=["3"], fill=AMAR, font=Font(bold=True)))
# -------- RANKING --------
votos, quem = Counter(), defaultdict(list)
for *_, sp in [(l[2], l[7]) for l in linhas]:
    pass
for l in linhas:
    for d in l[7]:
        if d:
            votos[d] += 1
            quem[d].append(l[2])
tot = max(1, sum(1 for l in linhas if l[7][0]))
R.append(["pos", "dezena", "votos", "%", "saiu?", "acum_acertos", "acum_esperado_acaso", "tecnicas"])
for c in R[1]:
    c.fill = H_PRX; c.font = FB
for i, (d, v) in enumerate(votos.most_common(), 1):
    r = i + 1
    R.append([i, d, v, round(100 * v / tot, 1),
             
f'=IF($J$1="","",IF({bate(f"B{r}", "J$1", "K$1")},1,0))',
             
f'=IF($J$1="","",SUM($E$2:E{r}))', f"=ROUND(6*A{r}/60,2)", ", ".join(sorted(set(quem[d])))[:150]])
RFIM = R.max_row
espelho(R, "J1", "K1")
R["J2"] = "(espelho do PAINEL!C4 - nao apagar)"
R["J2"].font = Font(size=8, italic=True, color="BFBFBF")
for i, w in enumerate([6, 9, 8, 7, 8, 14, 20, 80], 1):
    R.column_dimensions[get_column_letter(i)].width = w
R.freeze_panes = "A2"
# gatilho LOCAL e simples: a coluna E ja diz 1 = saiu
if RFIM >= 2:
    R.conditional_formatting.add(f"A2:H{RFIM}", FormulaRule(formula=["$E2=1"], fill=AMAR, stopIfTrue=False))
# -------- COBERTURA (curva top-K) --------
CB.append(["TOP-K dezenas mais votadas", None, None, None, None])
CB.append(["K", "acertos_observados", "esperado_por_acaso", "diferenca", "P(os 6 dentro de K)"])
for c in CB[2]:
    c.fill = H_ID; c.font = FB
CB["A1"].font = Font(bold=True, size=12)
for k in range(1, min(RFIM - 1, 60) + 1):
    r = k + 2
    pk = math.comb(k, 6) / math.comb(60, 6) if k >= 6 else 0
    CB.append([k, f'=IF($H$1="","",SUM(RANKING!$E$2:$E${k+1}))', round(6 * k / 60, 2), f'=IF($H$1="","",B{r}-C{r})', round(pk * 100, 2)])
CBFIM = CB.max_row
espelho(CB, "H1", "I1")
for i, w in enumerate([6, 20, 20, 12, 20], 1):
    CB.column_dimensions[get_column_letter(i)].width = w
if CBFIM >= 3:
    CB.conditional_formatting.add(f"D3:D{CBFIM}", CellIsRule(operator="greaterThan", formula=["1.5"], fill=AMAR, font=Font(bold=True)))
CB.append([])
CB.append(["LEITURA: se 'observados' andar colado em 'esperado_por_acaso',", "as tecnicas nao filtram nada - so cobrem mais volante."])
ch = LineChart()
ch.title = "Cobertura: observado x acaso"
ch.height, ch.width = 8, 16
ch.add_data(Reference(CB, min_col=2, max_col=3, min_row=2, max_row=min(CBFIM, 42)), titles_from_data=True)
ch.set_categories(Reference(CB, min_col=1, min_row=3, max_row=min(CBFIM, 42)))
CB.add_chart(ch, "H4")
# -------- APRENDIZADO (ledger acumulado) - -------
HIST = "Resultado/arch_estado/PLACAR_HISTORICO.csv"
hist = []
if os.path.exists(HIST):
    with open(HIST, encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter=";"):
            try:
                hist.append((int(row["concurso"]), row["tecnica"], int(row["acertos"])))
            except Exception:
                pass
# junta o concurso atual (sem duplicar)
ja = {(c, t) for c, t, _ in hist}
for arq, aba, tec, nf, su, na, acs, sp in linhas:
    if na is not None and (ULT, tec) not in ja:
        hist.append((ULT, tec, na))
agg = defaultdict(list)
for c, t, a in hist:
    agg[t].append(a)
concursos = sorted({c for c, _, _ in hist})
AP.append([f"APRENDIZADO ACUMULADO  - {len(concursos)} concurso(s): "f"{', '.join(map(str, concursos))}"])
AP["A1"].font = Font(bold=True, size=12, color="375623")
AP.append([])
AP.append(["tecnica", "n_concursos", "soma_acertos", "media", "acaso", "z_score", "veredito", "chute_proximo"])
for c in AP[3]:
    c.fill = H_APR; c.font = FB
prx_map = {l[2]: l[7] for l in linhas}
tab = []
for t, v in agg.items():
    n = len(v)
    m = sum(v) / n
    z = (m - ACASO) / (SD1 / math.sqrt(n)) if n else 0
    tab.append((t, n, sum(v), m, z))
tab.sort(key=lambda x: -x[4])
for t, n, s, m, z in tab:
    sp = prx_map.get(t, [None] * 6)
    ver = ("PRECISA DE MAIS CONCURSOS" if n < 20 else "ACIMA DO ACASO" if z > 2 else "abaixo do acaso" if z < -2 else "dentro do acaso")
    AP.append([t, n, s, round(m, 3), ACASO, round(z, 2), ver, " ".join(f"{d:02d}" for d in sp) if sp[0] else "-"])
APFIM = AP.max_row
for i, w in enumerate([30, 12, 13, 9, 8, 9, 26, 22], 1):
    AP.column_dimensions[get_column_letter(i)].width = w
AP.freeze_panes = "A4"
AP.auto_filter.ref = f"A3:H{APFIM}"
AP.conditional_formatting.add(f"F4:F{APFIM}", CellIsRule(operator="greaterThan", formula=["2"], fill=VERDE, font=Font(bold=True)))
AP.conditional_formatting.add(f"F4:F{APFIM}", CellIsRule(operator="lessThan", formula=["-2"], fill=VERM))
AP.append([])
AP.append(["z-score = quantos desviospadrao a tecnica esta acima do acaso."])
AP.append(["|z| < 2  -> indistinguivel do acaso.   z > 2 com n>=20 -> vale investigar."])
# -------- EVOLUCAO --------
EV.append(["concurso", "n_chutes", "media_acertos", "acaso", "z_do_concurso"])
for c in EV[1]:
    c.fill = H_ID; c.font = FB
for cc in concursos:
    v = [a for c, _, a in hist if c == cc]
    n = len(v)
    m = sum(v) / n
    z = (m - ACASO) / (SD1 / math.sqrt(n))
    EV.append([cc, n, round(m, 3), ACASO, round(z, 2)])
EVFIM = EV.max_row
for i, w in enumerate([11, 11, 15, 8, 14], 1):
    EV.column_dimensions[get_column_letter(i)].width = w
if EVFIM > 2:
    ce = LineChart()
    ce.title = "Media de acertos por concurso x acaso (0.600)"
    ce.height, ce.width = 8, 16
    ce.add_data(Reference(EV, min_col=3, max_col=4, min_row=1, max_row=EVFIM), titles_from_data=True)
    ce.set_categories(Reference(EV, min_col=1, min_row=2, max_row=EVFIM))
    EV.add_chart(ce, "G2")
# -------- PAINEL (dashboard) -------- P.sheet_view.showGridLines = False
P["B2"] = f"MEGA PAINEL  -  concurso {ULT}sorteado  |  {PRX} a sair"
P["B2"].font = Font(bold=True, size=16, color="1F4E79")
P["B4"] = "COLE AS 6 DEZENAS DO " + str(PRX) + " AQUI  ->"
P["B4"].font = Font(bold=True, color="7F6000")
P["C4"].fill = CAIXA
P["C4"].border = BC
P["C4"].font = Font(bold=True, size=14)
P["C4"].alignment = Alignment(horizontal="center")
P["D4"] = "ex: 19,28,36,37,48,52   (o painel inteiro reage sozinho)"
P["D4"].font = Font(italic=True, size=9, color="808080")
P["B6"] = f"RESULTADO DO {ULT} (ja sorteado)"
P["B6"].font = Font(bold=True)
P["C6"] = " - ".join(f"{d:02d}" for d in sorted(RES))
P["C6"].fill = VERDE
P["B8"] = f"PLACAR DO {ULT}"
P["B8"].font = Font(bold=True, size=12, color="833C00")
kpis_ult = [("tecnicas unicas", f"=COUNT(COMPARATIVO!K3:K{FIM})"), ("duplicatas eliminadas", dupes), ("media de acertos", f"=ROUND(AVERAGE(COMPARATIVO!K3:K{FIM}),3)"), ("acaso puro", ACASO), ("z-score", f"=ROUND((C11- {ACASO})/({SD1:.4f}/SQRT(C9)),2)"), ("veredito", '=IF(C13="","",IF(ABS(C13) <2,"DENTRO DO ACASO",''IF(C13>0,"ACIMA DO ACASO","ABAIXO DO ACASO")))'),]
r = 9
for k, v in kpis_ult:
    P[f"B{r}"] = k
    P[f"C{r}"] = v
    r += 1
P["C14"].font = Font(bold=True)
P["E8"] = f"PLACAR DO {PRX} (ao vivo, depois que voce colar)"
P["E8"].font = Font(bold=True, size=12, color="1F4E79")
kpis_prx = [("chutes p/ o proximo", f"=COUNT(COMPARATIVO!S3:S{FIM})"), ("media de acertos", f'=IF({IN}="","",ROUND(AVERAGE(COMPARATIVO! S3:S{FIM}),3))'), ("acaso puro", ACASO), ("z-score", f'=IF({IN}="","",ROUND((F10- {ACASO})/({SD1:.4f}/SQRT(F9)),2))'), ("veredito", '=IF(F12="","",IF(ABS(F12) <2,"DENTRO DO ACASO",''IF(F12>0,"ACIMA DO ACASO","ABAIXO DO ACASO")))'), ("melhor tecnica", f'=IF({IN}="","",INDEX(COMPARATIVO!C3:C{FIM},'
                      
f'MATCH(MAX(COMPARATIVO!S3:S{FIM}),COMPARAT IVO!S3:S{FIM},0)))'), ("acertos dela", f'=IF({IN}="","",MAX(COMPARATIVO!S3:S{FIM}))'),]
r = 9
for k, v in kpis_prx:
    P[f"E{r}"] = k
    P[f"F{r}"] = v
    r += 1
P["F13"].font = Font(bold=True)
P["B17"] = "DISTRIBUICAO DE ACERTOS  x ACASO"
P["B17"].font = Font(bold=True, size=12)
P["B18"] = "acertos"; P["C18"] = f"obs{ULT}"; P["D18"] = f"obs {PRX}"
P["E18"] = "esperado acaso"; P["F18"] = "dentro do acaso?"
for c in P[18][1:6]:
    c.fill = H_ID; c.font = FB
T = math.comb(60, 6)
for k in range(0, 7):
    r = 19 + k
    p = math.comb(6, k) * math.comb(54, 6 - k) / T
    P[f"B{r}"] = k
    P[f"C{r}"] = f"=COUNTIF(COMPARATIVO!$K$3:$K${FIM},{k})"
    P[f"D{r}"] = f'=IF({IN}="","",COUNTIF(COMPARATIVO!$S$3:$S${FIM},{k}))'
    P[f"E{r}"] = f"=ROUND($C$9*{p:.8f},1)"
    P[f"F{r}"] = (f'=IF(ABS(C{r}-E{r}) <=2*SQRT($C$9*{p:.8f}*{1-p:.8f}),'f'"sim","*** FORA ***")')
P.conditional_formatting.add("F19:F25", FormulaRule(formula=['F19<>"sim"'], fill=AMAR, font=Font(bold=True)))
P["B28"] = "COMO USAR"
P["B28"].font = Font(bold=True, size=12)
for i, t in enumerate(["1. Cole as 6 dezenas do sorteio novo na caixa amarela (C4).", "2. COMPARATIVO: as dezenas certas acendem em amarelo, coluna CONFERE conta.", "3. RANKING: veja se as dezenas mais votadas sao as que sairam.", "4. COBERTURA: a curva 'observado x acaso'. Se andarem juntas, nao ha sinal.", "5. APRENDIZADO: placar acumulado por tecnica. z>2 com n>=20 = vale investigar.", "6. Rode o .bat de novo a cada concurso. O ledger cresce sozinho.", "", "SE AS CORES NAO APARECEREM: use o botao >> PINTAR ACERTOS (macro).",], start=29):
    P[f"B{i}"] = t
    P[f"B{i}"].font = Font(size=10, color="595959")
for col, w in zip("ABCDEFGH", [3, 26, 22, 14, 24, 22, 14, 14]):
    P.column_dimensions[col].width = w
# ============ ANÁLISE DE PERÍODO (que técnicas usar no próximo) ============
# Você informa a DATA do próximo concurso na célula PAINEL!C6 (dd/mm/aaaa).
# O sistema descobre o período dessa data e rankeia as técnicas pelo histórico.
P["B6"] = f"DATA DO {PRX} (dd/mm/aaaa) p/ análise de período  ->"
P["B6"].font = Font(bold=True, color="7F6000")
# tenta descobrir a data do próximo automaticamente (última data + 3 ou 4 dias)
_data_prx = ""
try:
    import analise_periodo as _ap
    _datas = _ap.carregar_datas(PASTA_RAIZ)
    if ULT in _datas:
        import datetime as _dtm
        # Mega sorteia ter/qui/sáb; estimo +3 dias como palpite da próxima data
        _data_prx = (_datas[ULT] + _dtm.timedelta(days=3)).strftime("%d/%m/%Y")
except Exception as _e:
    _ap = None
P["C6"] = _data_prx
P["C6"].fill = CAIXA
P["C6"].font = Font(bold=True, size=12)
try:
    if _ap is not None:
        # de que periodo foi o ANTERIOR (ultimo sorteado) — para comparar
        _pa = _ap.periodo_do_anterior(PASTA_RAIZ, ULT)
        if _pa:
            print(f"\n  PERIODO DO ANTERIOR ({ULT}, {_pa['data']}):")
            print("    " + "  ".join(f"{k}={v}" for k, v in _pa["periodos"].items()))
        _dp = P["C6"].value or _data_prx
        if _dp:
            _an = _ap.analisar_proximo(PASTA_RAIZ, _dp, concurso_proximo=PRX)
            if "erro" not in _an:
                if _pa:
                    _an["anterior"] = _pa
                _ap.escrever_aba_periodo(wbo, _an)
                _ap.exportar_csv(PASTA_RAIZ, _an)
                print(f"\n  PERIODO: proximo ({_dp}) analisado -> aba PERIODO + PERIODO_RANKING.csv")
                # eco no console dos períodos
                for _tp, _bl in _an["por_periodo"].items():
                    _flag = "" if _bl["confiavel"] else " (amostra pequena)"
                    _top = _bl["top"][0]["tecnica"][:34] if _bl["top"] else "-"
                    print(f"    {_tp:<15} {_bl['valor']:<14} n={_bl['n_concursos']:<4}{_flag}  topo: {_top}")
                # >>> RECOMENDACAO CONSOLIDADA (o que usar no proximo)
                _rec, _nconf = _ap.recomendar_tecnicas(_an, top=6)
                if _rec:
                    print("\n  " + "=" * 60)
                    print(f"  >> PARA O {PRX} ({_dp}) - TECNICAS COM MAIS POTENCIAL:")
                    print("  " + "=" * 60)
                    for _i, (_t, _p, _apar, _mg) in enumerate(_rec, 1):
                        print(f"    {_i}. {_t[:46]:<46} (media {_mg}, em {_apar}/6 periodos)")
                    if not _nconf:
                        print("    [amostra ainda pequena - tendencia inicial, "
                              "confia mais com mais concursos]")
            else:
                print(f"\n  PERIODO:{_an['erro']}")
        else:
            print("\n  PERIODO: preencha a data do proximo em PAINEL!C6 e rode de novo")
except Exception as _e:
    print(f"\n  PERIODO: pulei ({_e})")
wbo.save(SAIDA)
# ============================ 5. LEDGER ============================
novo = not os.path.exists(HIST)
with open(HIST, "a", newline="", encoding="utf-8") as f:
    w = csv.writer(f, delimiter=";")
    if novo:
        w.writerow(["concurso", "tecnica", "arquivo", "acertos", "acaso_esperado"])
    for arq, aba, tec, nf, su, na, acs, sp in linhas:
        if na is not None and (ULT, tec)not in ja:
            w.writerow([ULT, tec, arq, na, ACASO])
# ============================ CONSOLE ============================
com = [l[5] for l in linhas if l[5] is not None]
if com:
    n = len(com)
    m = sum(com) / n
    z = (m - ACASO) / (SD1 / math.sqrt(n))
    print(f"  PLACAR DO {ULT}  (n={n}tecnicas unicas)")
    print(f"    media {m:.3f}/6   acaso{ACASO}   z = {z:+.2f}   "f"-> {'ACIMA' if z > 2 else'ABAIXO' if z < -2 else 'DENTRO DO ACASO'}")
    d = Counter(com)
    for k in range(0, 7):
        p = math.comb(6, k) * math.comb(54, 6 - k) / T
        print(f"      {k} acertos:{d.get(k,0):>4}    acaso esperava{n*p:7.1f}")
    print(f"\n    TOP 5 (e o que chutam p/ o {PRX}):")
    for l in linhas[:5]:
        pv = " ".join(f"{x:02d}" for x in l[7]) if l[7][0] else "(sem chute)"
        print(f"      {l[5]}/6  {l[2][:26]: <26} -> {pv}")
print(f"\n  MAIS VOTADAS PARA O {PRX}:")
print("    " + "  ".join(f"{d:02d}({v})"for d, v in votos.most_common(15)))
print(f"\n  >>> PAINEL    :{os.path.abspath(SAIDA)}" + ("   [COM MACRO]" if COM_MACRO else"   [sem macro]"))
print(f"  >>> LEDGER    :{os.path.abspath(HIST)}  ({len(concursos)}concurso(s))\n")