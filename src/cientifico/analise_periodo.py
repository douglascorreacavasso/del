# -*- coding: utf-8 -*-
"""
analise_periodo.py — QUAL PERIODO E O PROXIMO E QUE TECNICAS USAR
================================================================
Complemento do consolidar_chutes.py. Responde a pergunta:
  "Eu ponho a DATA do proximo concurso e o sistema me diz:
     - de qual PERIODO ele e (mes, estacao, dia da semana, trimestre)
     - quais TECNICAS tiveram mais acerto NAQUELE periodo, pelo historico"

Como funciona (walk-forward honesto, sem vazamento):
  1. Le o PLACAR_HISTORICO.csv (os acertos reais de cada tecnica por concurso).
  2. Le a "Data Sorteio" de cada concurso no historico_mega_sena.xlsx.
  3. Marca cada concurso ja jogado com seu periodo (mes, estacao, dia...).
  4. Para o PROXIMO concurso (data informada), calcula o periodo dele e rankeia
     as tecnicas pela media de acertos que tiveram NAQUELE mesmo periodo.

Honestidade estatistica:
  - Sorteio da Mega e aleatorio: NAO se espera que periodo preveja resultado.
  - Serve para VOCE testar sua hipotese com os seus proprios dados.
  - Sempre mostra o tamanho da amostra e AVISA quando e pequena demais
    (< 15 concursos no periodo = curiosidade, nao evidencia).

Gera a aba "PERIODO" dentro do PAINEL e um PERIODO_RANKING.csv.
"""
import os
import csv
import glob
import math
import datetime as _dt
from collections import defaultdict

ACASO = 0.6                 # acertos medios esperados por acaso (6 de 60)
MIN_AMOSTRA_CONFIAVEL = 15  # abaixo disso e so curiosidade


# -------------------------------------------------------------- datas
def _parse_data(s):
    """aceita dd/mm/aaaa, aaaa-mm-dd, datetime — devolve date ou None."""
    if s is None:
        return None
    if isinstance(s, _dt.datetime):
        return s.date()
    if isinstance(s, _dt.date):
        return s
    txt = str(s).strip()
    if not txt or txt.lower() == "nan":
        return None
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%y",
                "%Y/%m/%d", "%m/%d/%Y"):
        try:
            return _dt.datetime.strptime(txt[:10], fmt).date()
        except Exception:
            continue
    return None


MESES = ["", "Janeiro", "Fevereiro", "Marco", "Abril", "Maio", "Junho",
         "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"]
DIAS = ["Segunda", "Terca", "Quarta", "Quinta", "Sexta", "Sabado", "Domingo"]


def _estacao(d):
    """estacao no hemisferio sul (Brasil)."""
    md = (d.month, d.day)
    if md >= (12, 21) or md <= (3, 20):
        return "Verao"
    if (3, 21) <= md <= (6, 20):
        return "Outono"
    if (6, 21) <= md <= (9, 22):
        return "Inverno"
    return "Primavera"


def periodos_de(d):
    """todos os 'periodos' a que uma data pertence."""
    if d is None:
        return {}
    tri = (d.month - 1) // 3 + 1
    return {
        "Mes": MESES[d.month],
        "Estacao": _estacao(d),
        "Dia da semana": DIAS[d.weekday()],
        "Trimestre": f"T{tri}",
        "Quinzena": "1a quinzena" if d.day <= 15 else "2a quinzena",
        "Bimestre": f"B{(d.month - 1) // 2 + 1}",
    }


# ------------------------------------------------------ carregar dados
def carregar_datas(base_dir):
    """{concurso: date} a partir do historico_mega_sena.xlsx."""
    import openpyxl
    cam = None
    for padrao in ["**/historico_mega_sena.xlsx", "historico_mega_sena.xlsx",
                   "**/saida_tratada.xlsx"]:
        achados = glob.glob(os.path.join(base_dir, padrao), recursive=True)
        if achados:
            cam = achados[0]
            break
    if not cam:
        return {}
    wb = openpyxl.load_workbook(cam, data_only=True, read_only=True)
    ws = wb.active
    cab = [str(c.value).strip().lower() if c.value else "" for c in ws[1]]

    def _col(*nomes):
        for n in nomes:
            for i, c in enumerate(cab):
                if n in c:
                    return i
        return None

    ic = _col("concurso")
    idt = _col("data sorteio", "data do sorteio", "data")
    if ic is None or idt is None:
        return {}
    datas = {}
    for row in ws.iter_rows(min_row=2, values_only=True):
        try:
            c = int(row[ic])
            d = _parse_data(row[idt])
            if d:
                datas[c] = d
        except Exception:
            continue
    return datas


# [ANTIVAZAMENTO] abas/tecnicas que sao GABARITO (contem o proprio sorteio) e
# nunca podem ser pontuadas como se fossem previsao. A dados_AI_pro tem N1..N6 =
# resultado real (100%): se pontuada, "acerta 6/6" por vazamento, nao por padrao.
TECNICAS_GABARITO = {"dados_ai_pro", "megasenaeprecal", "numeros",
                     "analise_por_concurso", "agrupamentos"}


def carregar_placar(base_dir):
    """[(concurso, tecnica, acertos)] do PLACAR_HISTORICO.csv (exclui gabarito)."""
    cam = os.path.join(base_dir, "Resultado/arch_estado/PLACAR_HISTORICO.csv")
    if not os.path.exists(cam):
        for a in glob.glob(os.path.join(base_dir, "**/PLACAR_HISTORICO.csv"),
                           recursive=True):
            cam = a
            break
    if not os.path.exists(cam):
        return []
    out = []
    with open(cam, encoding="utf-8") as f:
        amostra = f.readline()
        sep = ";" if amostra.count(";") >= amostra.count(",") else ","
        f.seek(0)
        r = csv.DictReader(f, delimiter=sep)
        for row in r:
            try:
                c = int(float(row.get("concurso")))
                t = (row.get("tecnica") or "").strip()
                if t.lower() in TECNICAS_GABARITO:   # [ANTIVAZAMENTO] pula gabarito
                    continue
                a = row.get("acertos")
                if a in (None, "", "nan"):
                    continue
                out.append((c, t, float(a)))
            except Exception:
                continue
    return out


# ------------------------------------------------------------ analise
def ranking_por_periodo(placar, datas, tipo_periodo, valor_periodo,
                        so_tecnicas=None):
    """media de acertos de cada tecnica NOS concursos daquele periodo."""
    acc = defaultdict(list)
    for (c, t, a) in placar:
        d = datas.get(c)
        if d is None:
            continue
        if periodos_de(d).get(tipo_periodo) != valor_periodo:
            continue
        if so_tecnicas and t not in so_tecnicas:
            continue
        acc[t].append(a)
    rank = []
    for t, vals in acc.items():
        n = len(vals)
        media = sum(vals) / n
        z = (media - ACASO) / (0.7027 / math.sqrt(n)) if n else 0
        rank.append(dict(tecnica=t, n=n, media=round(media, 3),
                         z=round(z, 2), total_acertos=int(sum(vals))))
    rank.sort(key=lambda r: (-r["media"], -r["n"]))
    return rank


def analisar_proximo(base_dir, data_proximo, concurso_proximo=None, top=15):
    """recebe a DATA do proximo concurso e devolve, por tipo de periodo,
    o ranking de tecnicas com mais acerto pelo historico."""
    d = (_parse_data(data_proximo)
         if not isinstance(data_proximo, _dt.date) else data_proximo)
    if d is None:
        return {"erro": f"data invalida: {data_proximo!r} (use dd/mm/aaaa)"}
    datas = carregar_datas(base_dir)
    placar = carregar_placar(base_dir)
    if not placar:
        return {"erro": "PLACAR_HISTORICO.csv nao encontrado ou vazio"}
    if not datas:
        return {"erro": "nao achei as datas no historico_mega_sena.xlsx"}
    pers = periodos_de(d)
    resultado = {"data": d.strftime("%d/%m/%Y"),
                 "concurso": concurso_proximo,
                 "periodos": pers, "por_periodo": {}}
    for tipo, valor in pers.items():
        rank = ranking_por_periodo(placar, datas, tipo, valor)
        n_concursos = len({c for (c, _t, _a) in placar
                           if datas.get(c)
                           and periodos_de(datas[c]).get(tipo) == valor})
        resultado["por_periodo"][tipo] = {
            "valor": valor,
            "n_concursos": n_concursos,
            "confiavel": n_concursos >= MIN_AMOSTRA_CONFIAVEL,
            "top": rank[:top],
        }
    return resultado


def periodo_do_anterior(base_dir, concurso_anterior):
    """diz de que periodo foi o concurso ANTERIOR (o ultimo sorteado)."""
    datas = carregar_datas(base_dir)
    d = datas.get(concurso_anterior)
    if d is None:
        return None
    return {"concurso": concurso_anterior, "data": d.strftime("%d/%m/%Y"),
            "periodos": periodos_de(d)}


# ------------------------------------------------------------ saida CSV
def recomendar_tecnicas(analise, top=8):
    """CONSOLIDA todos os periodos numa unica recomendacao: as tecnicas que
    aparecem melhor colocadas somando os periodos do proximo concurso.
    Retorna lista [(tecnica, pontos, aparicoes, media_geral)]."""
    from collections import defaultdict
    pontos = defaultdict(float)
    aparic = defaultdict(int)
    medias = defaultdict(list)
    confiaveis = 0
    for tipo, bloco in analise.get("por_periodo", {}).items():
        if not bloco["top"]:
            continue
        # periodos confiaveis pesam mais; curiosidade pesa pouco
        peso = 1.0 if bloco["confiavel"] else 0.35
        if bloco["confiavel"]:
            confiaveis += 1
        n = len(bloco["top"])
        for pos, r in enumerate(bloco["top"]):
            # pontua por posicao no ranking daquele periodo (1o lugar vale mais)
            pontos[r["tecnica"]] += (n - pos) * peso
            aparic[r["tecnica"]] += 1
            medias[r["tecnica"]].append(r["media"])
    rank = []
    for t, p in pontos.items():
        mg = sum(medias[t]) / len(medias[t])
        rank.append((t, round(p, 1), aparic[t], round(mg, 2)))
    rank.sort(key=lambda x: (-x[1], -x[3]))
    return rank[:top], confiaveis


def exportar_csv(base_dir, analise):
    cam = os.path.join(base_dir, "Resultado/arch_estado/PERIODO_RANKING.csv")
    with open(cam, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["A DATA DO PROXIMO", analise.get("data", "")])
        w.writerow([])
        for tipo, bloco in analise.get("por_periodo", {}).items():
            w.writerow([f"PERIODO: {tipo} = {bloco['valor']}",
                        f"({bloco['n_concursos']} concursos no historico)",
                        "" if bloco["confiavel"]
                        else "AMOSTRA PEQUENA - so curiosidade"])
            w.writerow(["tecnica", "media_acertos", "n", "z_score", "total"])
            for r in bloco["top"]:
                w.writerow([r["tecnica"], r["media"], r["n"], r["z"],
                            r["total_acertos"]])
            w.writerow([])
    return cam


# ------------------------------------------------------ aba no PAINEL
def escrever_aba_periodo(wb, analise):
    """cria/atualiza a aba PERIODO no workbook do painel."""
    from openpyxl.styles import Font, PatternFill
    AZUL = PatternFill("solid", fgColor="1F4E79")
    OURO = PatternFill("solid", fgColor="FFD24D")
    VERM = PatternFill("solid", fgColor="FFC7CE")
    FB = Font(color="FFFFFF", bold=True)

    if "PERIODO" in wb.sheetnames:
        del wb["PERIODO"]
    ws = wb.create_sheet("PERIODO")
    ws["A1"] = "ANALISE DE PERIODO - que tecnicas usar no proximo"
    ws["A1"].font = Font(bold=True, size=13)
    ws["A2"] = "Data do proximo concurso:"
    ws["B2"] = analise.get("data", "")
    ws["B2"].font = Font(bold=True, color="1F4E79")
    ws["A3"] = ("Digite a data do proximo sorteio em PAINEL!C6 (dd/mm/aaaa) e "
                "rode o .bat de novo para atualizar.")
    ws["A3"].font = Font(italic=True, color="808080")

    # ============ VEREDITO: recomendacao clara para o proximo ============
    from openpyxl.styles import Alignment
    VERDE = PatternFill("solid", fgColor="C6EFCE")
    rec, n_conf = recomendar_tecnicas(analise, top=8)
    lin = 5
    cab = ws.cell(lin, 1, ">> TECNICAS COM MAIS POTENCIAL PARA O PROXIMO CONCURSO <<")
    cab.font = Font(bold=True, size=12, color="1F4E79")
    lin += 1
    dt = analise.get("data", "")
    ws.cell(lin, 1, f"Para o concurso de {dt}, com base no periodo, as tecnicas "
                    f"indicadas sao:").font = Font(italic=True)
    lin += 1
    if rec:
        # frase corrida com as top tecnicas (o que o Doug quer ler direto)
        nomes = " | ".join(t for t, _p, _a, _m in rec[:6])
        cc = ws.cell(lin, 1, nomes)
        cc.font = Font(bold=True, size=11, color="375623")
        cc.alignment = Alignment(wrap_text=True)
        ws.merge_cells(start_row=lin, start_column=1, end_row=lin, end_column=5)
        ws.row_dimensions[lin].height = 46
        lin += 2
        # tabela ordenada do veredito
        for j, h in enumerate(["#", "Tecnica recomendada", "Pontos", "Em quantos periodos", "Media"]):
            c = ws.cell(lin, 1 + j, h); c.fill = AZUL; c.font = FB
        lin += 1
        for i, (t, p, ap, mg) in enumerate(rec, 1):
            ws.cell(lin, 1, i)
            tc = ws.cell(lin, 2, t)
            ws.cell(lin, 3, p)
            ws.cell(lin, 4, f"{ap} de 6")
            mc = ws.cell(lin, 5, mg)
            if i <= 3:
                tc.font = Font(bold=True)
                tc.fill = OURO
            if mg > ACASO:
                mc.fill = VERDE
            lin += 1
        lin += 1
        conf_txt = (f"Baseado em {n_conf} periodo(s) com amostra confiavel."
                    if n_conf else
                    "ATENCAO: todos os periodos tem amostra pequena (poucos "
                    "concursos no historico). Isto e so uma tendencia inicial, "
                    "nao evidencia. Confia mais conforme voce roda mais concursos.")
        cf = ws.cell(lin, 1, conf_txt)
        cf.font = Font(italic=True, color="C00000" if not n_conf else "375623")
        ws.merge_cells(start_row=lin, start_column=1, end_row=lin, end_column=5)
        ws.row_dimensions[lin].height = 30
        lin += 2
    else:
        ws.cell(lin, 1, "(sem dados suficientes para recomendar)").font = \
            Font(italic=True, color="C00000")
        lin += 2

    # comparacao ANTERIOR vs PROXIMO (a hipotese do Doug: mesmo periodo?)
    ant = analise.get("anterior")
    if ant:
        ws.cell(lin, 1, "COMPARACAO periodo:").font = Font(bold=True, size=11)
        lin += 1
        ws.cell(lin, 1, "tipo").font = Font(bold=True)
        ws.cell(lin, 2, f"ANTERIOR ({ant['concurso']})").font = Font(bold=True)
        ws.cell(lin, 3, "PROXIMO").font = Font(bold=True)
        ws.cell(lin, 4, "mesmo?").font = Font(bold=True)
        lin += 1
        prox = analise.get("periodos", {})
        for tipo, vprox in prox.items():
            vant = ant["periodos"].get(tipo, "-")
            ws.cell(lin, 1, tipo)
            ws.cell(lin, 2, vant)
            ws.cell(lin, 3, vprox)
            igual = "SIM" if vant == vprox else "nao"
            cc = ws.cell(lin, 4, igual)
            if igual == "SIM":
                cc.font = Font(bold=True, color="375623")
                cc.fill = OURO
            lin += 1
        lin += 1

    ws.cell(lin, 1, "O proximo concurso cai em:").font = Font(bold=True)
    lin += 1
    for tipo, valor in analise.get("periodos", {}).items():
        ws.cell(lin, 1, tipo)
        ws.cell(lin, 2, valor).font = Font(bold=True)
        lin += 1
    lin += 1

    for tipo, bloco in analise.get("por_periodo", {}).items():
        ws.cell(lin, 1, f"{tipo} = {bloco['valor']}").font = Font(bold=True, size=11)
        aviso = ("" if bloco["confiavel"]
                 else "  amostra pequena - so curiosidade, nao evidencia")
        c = ws.cell(lin, 3, f"{bloco['n_concursos']} concursos{aviso}")
        c.font = Font(color="C00000" if not bloco["confiavel"] else "375623",
                      italic=True)
        lin += 1
        for j, cab in enumerate(["Tecnica", "Media acertos", "n", "z-score", "Total"]):
            cel = ws.cell(lin, 1 + j, cab)
            cel.fill = AZUL
            cel.font = FB
        lin += 1
        for r in bloco["top"]:
            ws.cell(lin, 1, r["tecnica"])
            mc = ws.cell(lin, 2, r["media"])
            ws.cell(lin, 3, r["n"])
            zc = ws.cell(lin, 4, r["z"])
            ws.cell(lin, 5, r["total_acertos"])
            if r["media"] > ACASO:
                mc.fill = OURO
            if r["z"] >= 2:
                zc.fill = OURO
                zc.font = Font(bold=True)
            elif r["z"] <= -2:
                zc.fill = VERM
            lin += 1
        lin += 2

    ws.column_dimensions["A"].width = 42
    for col in "BCDE":
        ws.column_dimensions[col].width = 14
    return ws


# ------------------------------------------------------------ CLI
def _imprimir(analise):
    if "erro" in analise:
        print("  [periodo] ERRO:", analise["erro"])
        return
    print("\n" + "=" * 66)
    print(f"  PROXIMO CONCURSO EM {analise['data']} cai em:")
    for tipo, valor in analise["periodos"].items():
        print(f"    {tipo:<16} {valor}")
    print("=" * 66)
    for tipo, bloco in analise["por_periodo"].items():
        conf = "" if bloco["confiavel"] else "  (AMOSTRA PEQUENA - so curiosidade)"
        print(f"\n  {tipo} = {bloco['valor']}  [{bloco['n_concursos']} concursos]{conf}")
        for r in bloco["top"][:6]:
            print(f"    {r['media']:.2f}  z={r['z']:+.1f}  n={r['n']:<3} "
                  f"{r['tecnica'][:40]}")


if __name__ == "__main__":
    import sys
    base = os.getcwd()
    data = (sys.argv[1] if len(sys.argv) > 1
            else _dt.date.today().strftime("%d/%m/%Y"))
    an = analisar_proximo(base, data)
    _imprimir(an)
    if "erro" not in an:
        print("\n  CSV:", exportar_csv(base, an))
