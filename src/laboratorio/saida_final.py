# -*- coding: utf-8 -*-
"""
saida_final.py — UM arquivo só para olhar
==========================================
Doug pediu (com razão): o projeto virou um mar de Excel e não dava pra saber
qual olhar. Este módulo resolve:

  1. ARQUIVA todos os Excel de trabalho em  Resultado/EXCEL/
     (eles continuam existindo — o sistema lê deles — só saem da frente)

  2. GERA  Resultado/SAIDA_FINAL.xlsx  — o ÚNICO arquivo que o Doug abre.
     Abas (poucas e diretas):
        JOGUE_ISTO   → os jogos recomendados para o próximo concurso
        CONFERENCIA  → como o sistema se saiu nos concursos passados
        DEZENAS      → o ranking das 60 dezenas (score, frequência, atraso)
        DE_ONDE_VEIO → qual técnica gerou cada jogo (rastro curto)

Nada de 34 abas. O resto fica arquivado para auditoria quando ele quiser.
"""
import os, glob, shutil, logging
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

log = logging.getLogger("saida_final")

AZUL = PatternFill("solid", fgColor="1F4E79")
OURO = PatternFill("solid", fgColor="FFD966")
VERDE = PatternFill("solid", fgColor="C6EFCE")
CINZA = PatternFill("solid", fgColor="F2F2F2")
FW = Font(color="FFFFFF", bold=True)
FB = Font(bold=True)
BORDA = Border(*[Side(style="thin", color="BFBFBF")] * 4)

# Excel que NÃO devem ser movidos (o sistema lê deles onde estão)
NAO_MOVER = {"SAIDA_FINAL.xlsx"}


def arquivar_excel(base):
    """move os Excel de trabalho do Resultado/ para Resultado/EXCEL/."""
    res = os.path.join(base, "Resultado")
    dest = os.path.join(res, "EXCEL")
    os.makedirs(dest, exist_ok=True)
    movidos = []
    for p in glob.glob(os.path.join(res, "*.xlsx")):
        nome = os.path.basename(p)
        if nome in NAO_MOVER or nome.startswith("~"):
            continue
        alvo = os.path.join(dest, nome)
        try:
            # [26/11] nunca apagar: se já existe um arquivo com o mesmo nome em
            # EXCEL/ (pode ser OUTRA versão, ex.: CHUTES_MEGA_SENA de 7,4 MB x
            # 6,9 MB), deixa os dois onde estão. Scripts do MCR leem o da frente.
            if os.path.exists(alvo):
                log.warning(f"não movi {nome}: já existe outro em EXCEL/")
                continue
            shutil.move(p, alvo)
            movidos.append(nome)
        except Exception as e:
            log.warning(f"não movi {nome}: {e}")
    log.info(f"arquivados {len(movidos)} Excel em Resultado/EXCEL/")
    return movidos


def _chutes_disponiveis(base):
    """mapa {alvo: caminho} de todos os CHUTE_FINAL já gerados."""
    hist = os.path.join(base, "Resultado", "CHUTE_FINAL_HIST")
    out = {}
    if not os.path.isdir(hist):
        return out
    for p in glob.glob(os.path.join(hist, "CHUTE_FINAL_*.xlsx")):
        try:
            alvo = int(os.path.basename(p).split("_")[-1].split(".")[0])
            out[alvo] = p
        except Exception:
            continue
    return out


def _achar_chute_final(base, alvo_desejado=None):
    """Devolve (alvo, caminho) do chute para o PRÓXIMO concurso.

    O alvo correto é sempre `último concurso real + 1` — NÃO o último arquivo
    que por acaso existe na pasta. Se não houver chute para esse alvo, devolve
    (alvo_desejado, None) para a saída avisar que é preciso gerar.
    """
    disp = _chutes_disponiveis(base)
    if alvo_desejado is not None:
        return alvo_desejado, disp.get(alvo_desejado)   # None => precisa gerar
    if not disp:
        return None, None
    a = max(disp)
    return a, disp[a]


def _jogos_do_chute_final(p):
    """extrai os jogos da aba CHUTE_FINAL (linha, d1..d6, origem)."""
    try:
        d = pd.read_excel(p, sheet_name="CHUTE_FINAL", header=None, engine="openpyxl")
    except Exception:
        return []
    jogos = []
    for _, r in d.iterrows():
        vals = [r[i] for i in range(min(8, len(r)))]
        nome = str(vals[0]).strip()
        try:
            dez = [int(vals[i]) for i in range(1, 7)]
        except Exception:
            continue
        if len(dez) == 6 and all(1 <= x <= 60 for x in dez):
            origem = str(vals[7]) if len(vals) > 7 and pd.notna(vals[7]) else ""
            jogos.append({"nome": nome, "dez": sorted(dez), "origem": origem})
    return jogos


def _historico(base):
    for rel in ["pre_processados/dados_brutos/historico_mega_sena.xlsx",
                "dados_sena/historico_mega_sena.xlsx"]:
        p = os.path.join(base, rel)
        if os.path.exists(p):
            df = pd.read_excel(p, engine="openpyxl")
            reais = {}
            for _, r in df.iterrows():
                try:
                    c = int(r["Concurso"])
                    ns = r.get("Números Sorteados", "")
                    if isinstance(ns, str):
                        nums = sorted(int(x) for x in ns.replace(";", ",").split(",")
                                      if x.strip().isdigit() and 1 <= int(x) <= 60)
                        if len(nums) == 6:
                            reais[c] = nums
                except Exception:
                    continue
            return reais
    return {}


def _conferencia(base, reais):
    """para cada CHUTE_FINAL já gerado cujo concurso JÁ saiu: quantos acertou."""
    hist = os.path.join(base, "Resultado", "CHUTE_FINAL_HIST")
    linhas = []
    if not os.path.isdir(hist):
        return linhas
    for p in sorted(glob.glob(os.path.join(hist, "CHUTE_FINAL_*.xlsx"))):
        try:
            alvo = int(os.path.basename(p).split("_")[-1].split(".")[0])
        except Exception:
            continue
        if alvo not in reais:
            continue                      # ainda não saiu
        real = set(reais[alvo])
        for j in _jogos_do_chute_final(p):
            ac = len(real & set(j["dez"]))
            linhas.append({"Concurso": alvo, "Jogo": j["nome"],
                           "Dezenas": " · ".join(f"{x:02d}" for x in j["dez"]),
                           "Resultado real": " · ".join(f"{x:02d}" for x in sorted(real)),
                           "Acertos": ac})
    return linhas


def _ranking_dezenas(base, reais, alvo):
    """score simples e auditável: frequência recente + atraso."""
    concs = sorted(c for c in reais if c < alvo)
    if not concs:
        return []
    jan = concs[-120:]
    freq = {n: 0 for n in range(1, 61)}
    for c in jan:
        for n in reais[c]:
            freq[n] += 1
    atraso = {}
    for n in range(1, 61):
        atraso[n] = 999
        for k, c in enumerate(reversed(concs)):
            if n in reais[c]:
                atraso[n] = k
                break
    linhas = []
    for n in range(1, 61):
        linhas.append({"Dezena": n, "Freq (120 jogos)": freq[n],
                       "Atraso (concursos)": atraso[n]})
    linhas.sort(key=lambda r: -r["Freq (120 jogos)"])
    return linhas


def _de_onde_veio(p_cf, jogos):
    """[26/11] rastro curto: origem de cada jogo + fontes com peso + passos do
    pipeline, lidos do CHUTE_FINAL_<alvo>.json e RASTRO_<alvo>.json que o
    próprio pipeline grava ao lado do CHUTE_FINAL_<alvo>.xlsx."""
    if not p_cf:
        return []
    import json
    pasta = os.path.dirname(p_cf)
    alvo = os.path.basename(p_cf).split("_")[-1].split(".")[0]
    linhas = []
    for j in jogos:
        linhas.append({"Tipo": "jogo", "Nome": j["nome"],
                       "Detalhe": " · ".join(f"{x:02d}" for x in j["dez"]),
                       "Valor": j["origem"]})
    try:
        with open(os.path.join(pasta, f"CHUTE_FINAL_{alvo}.json"), encoding="utf-8") as f:
            cf = json.load(f)
        for fonte, peso in sorted(cf.get("pesos", {}).items(), key=lambda x: -x[1]):
            linhas.append({"Tipo": "fonte com peso", "Nome": fonte, "Detalhe": "", "Valor": peso})
    except Exception:
        pass
    try:
        with open(os.path.join(pasta, f"RASTRO_{alvo}.json"), encoding="utf-8") as f:
            ra = json.load(f)
        for e in ra.get("etapas", []):
            linhas.append({"Tipo": f"passo {e.get('passo')}", "Nome": e.get("nome", ""),
                           "Detalhe": e.get("detalhe", ""), "Valor": ""})
    except Exception:
        pass
    return linhas


def gerar(base=None, auto_gerar=True, log_fn=None):
    """arquiva os Excel e monta o SAIDA_FINAL.xlsx.

    O alvo é SEMPRE o próximo concurso = (último concurso real no histórico) + 1.
    Se ainda não existir CHUTE_FINAL para esse alvo e auto_gerar=True, o pipeline
    é rodado na hora para produzi-lo. Assim a saída nunca fica presa num
    concurso que já saiu.
    """
    if base is None:
        base = os.getcwd()
    res = os.path.join(base, "Resultado")
    os.makedirs(res, exist_ok=True)
    _say = log_fn or (lambda m: log.info(m))

    reais = _historico(base)
    ultimo_real = max(reais) if reais else 0
    alvo = ultimo_real + 1 if ultimo_real else None      # ← o PRÓXIMO, sempre

    alvo, p_cf = _achar_chute_final(base, alvo)

    # não há chute para o próximo concurso → gera agora
    gerado_agora = False
    if alvo and not p_cf and auto_gerar:
        _say(f"não há palpite para o concurso {alvo} — rodando o pipeline…")
        try:
            import sys as _s
            _lab = os.path.dirname(os.path.abspath(__file__))
            if _lab not in _s.path:
                _s.path.insert(0, _lab)
            # [26/11] a classe se chama PipelineLAB (antes: PipelineLab -> ImportError)
            from pipeline_lab import PipelineLAB
            PipelineLAB(base=base).gerar_chutes()
            _, p_cf = _achar_chute_final(base, alvo)
            gerado_agora = bool(p_cf)
            _say(f"pipeline concluído para {alvo}" if gerado_agora
                 else f"pipeline rodou mas não achei o CHUTE_FINAL_{alvo}")
        except Exception as e:
            _say(f"não consegui gerar automaticamente: {e}")

    jogos = _jogos_do_chute_final(p_cf) if p_cf else []
    conf = _conferencia(base, reais)
    rank = _ranking_dezenas(base, reais, alvo or (ultimo_real + 1))

    saida = os.path.join(res, "SAIDA_FINAL.xlsx")
    with pd.ExcelWriter(saida, engine="openpyxl") as w:
        # --- JOGUE ISTO
        if jogos:
            df = pd.DataFrame([{
                "Jogo": j["nome"],
                "D1": j["dez"][0], "D2": j["dez"][1], "D3": j["dez"][2],
                "D4": j["dez"][3], "D5": j["dez"][4], "D6": j["dez"][5],
                "Origem": j["origem"],
            } for j in jogos])
        else:
            df = pd.DataFrame([{
                "Jogo": f"— sem palpite para o concurso {alvo}: rode 1️⃣ GERAR CHUTES —"}])
        df.to_excel(w, sheet_name="JOGUE_ISTO", index=False, startrow=3)

        pd.DataFrame(conf or [{"aviso": "nenhum concurso conferido ainda"}]) \
            .to_excel(w, sheet_name="CONFERENCIA", index=False)
        pd.DataFrame(rank or [{"aviso": "sem histórico"}]) \
            .to_excel(w, sheet_name="DEZENAS", index=False)
        # [26/11] DE_ONDE_VEIO estava no cabeçalho mas nunca era escrita
        pd.DataFrame(_de_onde_veio(p_cf, jogos) or [{"aviso": "sem rastro do pipeline para este alvo"}]) \
            .to_excel(w, sheet_name="DE_ONDE_VEIO", index=False)

    # --- formatação da aba principal
    wb = load_workbook(saida)
    ws = wb["JOGUE_ISTO"]
    # o alvo é sempre ultimo_real+1, então "válido" = ter jogos para ele
    valido = bool(jogos) and alvo == ultimo_real + 1
    ws["A1"] = f"🎯 JOGUE ISTO — próximo concurso: {alvo}" if alvo else "🎯 JOGUE ISTO"
    ws["A1"].font = Font(bold=True, size=15)
    if valido:
        ws["A2"] = (f"Último resultado no histórico: {ultimo_real}. "
                    f"Estes jogos são para o concurso {alvo}"
                    + (" (gerados agora)." if gerado_agora else "."))
        ws["A2"].font = Font(italic=True, color="666666")
    else:
        ws["A2"] = (f"⚠ Ainda não há palpite para o concurso {alvo} "
                    f"(último resultado: {ultimo_real}). Rode 1️⃣ GERAR CHUTES.")
        ws["A2"].font = Font(bold=True, color="C00000")
    for c in ws[4]:
        if c.value:
            c.fill = AZUL; c.font = FW; c.alignment = Alignment(horizontal="center")
    for row in ws.iter_rows(min_row=5, max_row=4 + len(df)):
        for c in row:
            c.border = BORDA
            if isinstance(c.value, int) and 1 <= c.value <= 60:
                c.fill = OURO; c.font = FB
                c.alignment = Alignment(horizontal="center")
    ws.column_dimensions["A"].width = 34
    ws.column_dimensions["H"].width = 20
    for col in "BCDEFG":
        ws.column_dimensions[col].width = 6

    ws2 = wb["CONFERENCIA"]
    for c in ws2[1]:
        c.fill = AZUL; c.font = FW
    for row in ws2.iter_rows(min_row=2):
        for c in row:
            if c.column_letter == "E" and isinstance(c.value, int):
                if c.value >= 4:
                    c.fill = VERDE; c.font = FB
                elif c.value >= 3:
                    c.fill = OURO
    ws2.column_dimensions["B"].width = 30
    ws2.column_dimensions["C"].width = 24
    ws2.column_dimensions["D"].width = 24

    ws3 = wb["DEZENAS"]
    for c in ws3[1]:
        c.fill = AZUL; c.font = FW
    ws3.column_dimensions["B"].width = 18
    ws3.column_dimensions["C"].width = 20
    wb.save(saida)

    movidos = arquivar_excel(base)
    log.info(f"SAIDA_FINAL.xlsx: alvo {alvo} (último real {ultimo_real}), "
             f"{len(jogos)} jogos, {len(conf)} conferências")
    return {"saida": saida, "alvo": alvo, "ultimo_real": ultimo_real,
            "jogos": len(jogos), "conferencias": len(conf),
            "arquivados": len(movidos), "valido": bool(valido),
            "gerado_agora": gerado_agora}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    import sys
    base = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
    print(gerar(base))
