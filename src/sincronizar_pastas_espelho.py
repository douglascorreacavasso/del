# -*- coding: utf-8 -*-
"""
sincronizar_pastas_espelho.py
===============================
CORRIGE O BUG DOS DOIS HISTORICOS (achado no relato do Doug: baixou ate
2955 e tudo continuou chutando 2932).

CAUSA: no Windows, se a pasta 'dados_sena' existe como PASTA REAL (nao
junction), a coleta grava nela enquanto todos os modulos leem
'pre_processados/dados_brutos' — dois historicos divergentes.

CORRECAO: espelha os arquivos entre as duas pastas — PARA CADA ARQUIVO,
VENCE O QUE TEM O MAIOR CONCURSO (para Excels com coluna Concurso) ou o
mais novo (mtime) para os demais. Roda no inicio do App, no INICIAR.bat e
como 1a etapa do LAB/ATUALIZAR. Se as pastas ja sao a mesma (junction),
nao faz nada.

Uso:  python src/sincronizar_pastas_espelho.py
"""
import os as _o
_o.chdir(_o.path.dirname(_o.path.dirname(_o.path.abspath(__file__))))
import os, sys, shutil, logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s [espelho] %(levelname)s: %(message)s")
log = logging.getLogger("espelho")
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(BASE, "dados_sena")
B = os.path.join(BASE, "pre_processados", "dados_brutos")
ARQUIVOS = ["historico_mega_sena.xlsx", "saida_tratada.xlsx",
            "CHUTES_MEGA_SENA.xlsx", "mega_historico_completo.xlsx",
            "mega_formulas.xlsx"]


def _max_concurso(path):
    """maior concurso dentro do Excel (1a aba com coluna Concurso); None se n/a."""
    try:
        import pandas as pd
        xls = pd.ExcelFile(path, engine="openpyxl")
        for aba in xls.sheet_names[:4]:
            try:
                d = xls.parse(aba, usecols=lambda c: "oncurso" in str(c))
                col = [c for c in d.columns if "oncurso" in str(c)]
                if col:
                    v = pd.to_numeric(d[col[0]], errors="coerce").max()
                    if v == v:
                        return int(v)
            except Exception:
                continue
    except Exception:
        pass
    return None


def main():
    if not os.path.isdir(A) or not os.path.isdir(B):
        log.info("uma das pastas nao existe — nada a espelhar")
        return 0
    try:
        if os.path.samefile(A, B):
            log.info("dados_sena JA aponta para dados_brutos (junction ok) — nada a fazer")
            return 0
    except Exception:
        pass
    log.warning("dados_sena e uma PASTA REAL separada de dados_brutos — espelhando "
                "(vence o arquivo com MAIOR concurso)")
    trocas = 0
    for nome in ARQUIVOS:
        pa, pb = os.path.join(A, nome), os.path.join(B, nome)
        ea, eb = os.path.exists(pa), os.path.exists(pb)
        if not ea and not eb:
            continue
        if ea and not eb:
            shutil.copy2(pa, pb); trocas += 1
            log.info(f"  {nome}: dados_sena -> dados_brutos (so existia la)")
            continue
        if eb and not ea:
            shutil.copy2(pb, pa); trocas += 1
            log.info(f"  {nome}: dados_brutos -> dados_sena (so existia la)")
            continue
        ca, cb = _max_concurso(pa), _max_concurso(pb)
        if ca is not None and cb is not None and ca != cb:
            if ca > cb:
                shutil.copy2(pa, pb); trocas += 1
                log.info(f"  {nome}: dados_sena({ca}) VENCEU -> dados_brutos({cb})")
            else:
                shutil.copy2(pb, pa); trocas += 1
                log.info(f"  {nome}: dados_brutos({cb}) VENCEU -> dados_sena({ca})")
        elif ca is None or cb is None:
            src, dst = (pa, pb) if os.path.getmtime(pa) > os.path.getmtime(pb) else (pb, pa)
            if abs(os.path.getmtime(pa) - os.path.getmtime(pb)) > 2:
                shutil.copy2(src, dst); trocas += 1
                log.info(f"  {nome}: mais novo venceu ({os.path.basename(os.path.dirname(src))})")
    # invalida o cache de etapas se algo mudou (forca reprocessamento)
    if trocas:
        cache = os.path.join(BASE, "pre_processados", ".cache_etapas")
        try:
            if os.path.isdir(cache):
                shutil.rmtree(cache)
                log.info("cache de etapas INVALIDADO (dados mudaram — tudo recalcula)")
        except Exception:
            pass
        log.info(f"[OK] {trocas} arquivo(s) espelhado(s). Agora rode os botoes de novo.")
    else:
        log.info("[OK] pastas ja identicas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
