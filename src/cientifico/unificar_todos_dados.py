# -*- coding: utf-8 -*-
"""
UNIFICADOR DE DADOS DO PROJETO — versao COMPLETA (preserva tudo)
=================================================================
A versao anterior so pegava concurso+dezenas+calendario e JOGAVA FORA
as colunas ricas (dados_AI_pro com 122 features, Analise_Por_Concurso
com 53, vetores de movimento, etc). Por isso o COMPLETO ficava com 163KB
em vez de centenas de MB.

ESTA versao PRESERVA TUDO:
  - mantem a aba principal MegasenaEpreCal (o ARCH le dela)
  - COPIA todas as abas ricas de todos os Excel (features, analises,
    vetores, premios) para o arquivo unificado, indexadas por concurso
  - blindada: sem pandas, valida tipos, nao gera vazio, sem input()

SAIDA: dados_sena/saida_tratada_COMPLETO.xlsx  (multi-aba, completo)
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import os, re, sys, glob
from datetime import datetime

try:
    import openpyxl
except ImportError:
    print("[ERRO] pip install openpyxl"); sys.exit(1)

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
SAIDA = os.path.join(RAIZ, "dados_sena", "saida_tratada_COMPLETO.xlsx")
ABAS_IGNORAR = {"RESUMO", "META_ANALISE", "LEIA", "RESUMO_UNIAO"}
MAX_COLS_POR_ABA = 200      # trava de seguranca
MAX_ABAS = 40               # trava de seguranca


def para_int(v):
    if v is None or isinstance(v, bool): return None
    if isinstance(v, int): return v
    if isinstance(v, float):
        if v != v or v in (float("inf"), float("-inf")): return None
        return int(v)
    m = re.search(r"-?\d+", str(v))
    return int(m.group()) if m else None


def extrair_dezenas(linha, mapa):
    if mapa.get("dezenas"):
        nums = []
        for j in mapa["dezenas"]:
            x = para_int(linha[j]) if j < len(linha) else None
            if x is not None and 1 <= x <= 60: nums.append(x)
        if len(set(nums)) == 6: return sorted(set(nums))
    if mapa.get("texto") is not None:
        j = mapa["texto"]
        if j < len(linha) and linha[j] is not None:
            ach = [int(x) for x in re.findall(r"\d{1,2}", str(linha[j])) if 1<=int(x)<=60]
            if len(set(ach)) == 6: return sorted(set(ach))
    return None


def mapear(cab):
    h = [str(c).strip().lower() if c is not None else "" for c in cab]
    m = {"concurso": None, "data": None, "dezenas": [], "texto": None}
    for i, nome in enumerate(h):
        if m["concurso"] is None and "concurs" in nome: m["concurso"] = i
        if m["data"] is None and "data" in nome: m["data"] = i
        if re.match(r"^(n|d)[1-6]$", nome) or "dezena" in nome: m["dezenas"].append(i)
        if m["texto"] is None and ("sortead" in nome or "numeros" in nome): m["texto"] = i
    m["dezenas"] = m["dezenas"][:6]
    return m


def varrer():
    arqs = []
    for cam in glob.glob(os.path.join(RAIZ, "**", "*.xlsx"), recursive=True):
        b = os.path.basename(cam)
        if b.startswith("~$"): continue
        if any(x in b for x in ("_RELATORIO", "COMPLETO", "OTIMIZADOR",
                                "REPRESENTACOES", "LAB_RESULTADOS")): continue
        arqs.append(cam)
    return sorted(set(arqs))


def main():
    print("="*66)
    print("  UNIFICADOR COMPLETO — preserva TODAS as features")
    print("="*66 + "\n")
    arqs = varrer()
    print(f"[1] {len(arqs)} arquivos encontrados\n")

    # PASSO 1: monta a aba principal (concurso -> dezenas) como ancora
    concursos = {}
    # PASSO 2: coleta abas ricas (aba -> {concurso -> {coluna: valor}})
    abas_ricas = {}     # nome_aba -> (colunas, {concurso: [valores]})
    descartes = {"sem_concurso": 0, "corrompido": 0, "vazia": 0}

    for cam in arqs:
        rel = os.path.relpath(cam, RAIZ)
        try:
            wb = openpyxl.load_workbook(cam, read_only=True, data_only=True)
        except Exception:
            descartes["corrompido"] += 1; continue
        for aba in wb.sheetnames:
            if aba.strip().upper() in ABAS_IGNORAR: continue
            try:
                rows = list(wb[aba].iter_rows(values_only=True))
            except Exception:
                continue
            if len(rows) < 2: descartes["vazia"] += 1; continue
            mapa = mapear(rows[0])
            if mapa["concurso"] is None: descartes["sem_concurso"] += 1; continue
            ci = mapa["concurso"]
            cab = [str(c) if c is not None else f"col{k}" for k, c in enumerate(rows[0])]

            # extrai dezenas para a ancora
            for linha in rows[1:]:
                if not linha: continue
                c = para_int(linha[ci]) if ci < len(linha) else None
                if c is None or c <= 0: continue
                dz = extrair_dezenas(linha, mapa)
                if dz and c not in concursos:
                    data = str(linha[mapa["data"]] or "") if mapa["data"] is not None and mapa["data"]<len(linha) else ""
                    concursos[c] = {"dezenas": dz, "data": data}

            # se a aba tem MUITAS colunas (features ricas), preserva ela inteira
            if len(cab) >= 8 and len(rows) >= 100 and len(abas_ricas) < MAX_ABAS:
                nome_unico = aba[:28]
                if nome_unico not in abas_ricas:
                    cols = cab[:MAX_COLS_POR_ABA]
                    dados = {}
                    for linha in rows[1:]:
                        if not linha: continue
                        c = para_int(linha[ci]) if ci < len(linha) else None
                        if c is None or c <= 0: continue
                        dados[c] = [linha[k] if k < len(linha) else None
                                    for k in range(len(cols))]
                    if len(dados) >= 100:
                        abas_ricas[nome_unico] = (cols, dados)

    print(f"[2] {len(concursos)} concursos validos")
    print(f"    {len(abas_ricas)} abas ricas preservadas:")
    for nome, (cols, dados) in list(abas_ricas.items())[:15]:
        print(f"      {nome}: {len(cols)} colunas × {len(dados)} concursos")
    if len(abas_ricas) > 15: print(f"      ... +{len(abas_ricas)-15} abas")

    if len(concursos) < 100:
        print(f"\n[ERRO] so {len(concursos)} concursos. Nao vou salvar lixo.")
        sys.exit(2)

    # PASSO 3: escreve o arquivo multi-aba
    print(f"\n[3] Salvando arquivo multi-aba (pode demorar, muitos dados)...")
    wb = openpyxl.Workbook(write_only=True)

    # aba principal
    ws = wb.create_sheet("MegasenaEpreCal")
    ws.append(["Concurso", "Data Sorteio", "N\u00fameros Sorteados"])
    for c in sorted(concursos):
        d = concursos[c]
        ws.append([c, d["data"], ", ".join(f"{x:02d}" for x in d["dezenas"])])

    # abas ricas preservadas
    for nome, (cols, dados) in abas_ricas.items():
        wsx = wb.create_sheet(nome)
        wsx.append(cols)
        for c in sorted(dados):
            wsx.append(dados[c])

    # resumo
    wsr = wb.create_sheet("RESUMO_UNIAO")
    wsr.append(["Item", "Valor"])
    wsr.append(["Concursos", len(concursos)])
    wsr.append(["Abas ricas preservadas", len(abas_ricas)])
    wsr.append(["Total de colunas preservadas", sum(len(c) for c,_ in abas_ricas.values())])
    wsr.append(["Gerado", datetime.now().strftime("%d/%m/%Y %H:%M")])

    wb.save(SAIDA)

    # verificacao
    try:
        wbv = openpyxl.load_workbook(SAIDA, read_only=True)
        n_abas = len(wbv.sheetnames)
        ws = wbv["MegasenaEpreCal"]
        n = sum(1 for _ in ws.iter_rows()) - 1
        tam = os.path.getsize(SAIDA) / 1024
        print(f"\n" + "="*66)
        print(f"  [SUCESSO] arquivo COMPLETO gerado e verificado")
        print(f"  {n} concursos | {n_abas} abas | {tam:.0f} KB")
        print(f"  Colunas de features preservadas: "
              f"{sum(len(c) for c,_ in abas_ricas.values())}")
        print("="*66)
    except Exception as e:
        print(f"[FALHA verificacao] {e}"); sys.exit(3)


if __name__ == "__main__":
    main()
