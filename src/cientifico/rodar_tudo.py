# -*- coding: utf-8 -*-
"""
EXECUTAR LABORATÓRIO TOTAL — roda toda a pipeline e ARQUIVA cada
relatório numa pasta com timestamp (para você ver que tudo rodou).
"""
import sys as _sys
try:
    _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    _sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
import subprocess, sys, os, shutil, glob
from datetime import datetime

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # [MIGRADO] src/cientifico -> raiz
PASTA_MODULOS = os.path.dirname(os.path.abspath(__file__))  # [MIGRADO] modulos ficam ao lado

# [RETOMAVEL] "python rodar_tudo.py --retomar" continua a ULTIMA execucao,
# pulando os passos que ja tem relatorio .txt (nao-vazio). Sem isso, cria pasta
# nova com timestamp. Assim, se a serie for interrompida, nao recomeca do zero.
RETOMAR = "--retomar" in sys.argv
if RETOMAR:
    _ants = sorted(glob.glob(os.path.join(RAIZ, "Resultado", "EXECUCOES", "EXECUCAO_*")))
    PASTA = _ants[-1] if _ants else os.path.join(
        RAIZ, f"EXECUCAO_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
else:
    PASTA = os.path.join(RAIZ, "Resultado", "EXECUCOES", f"EXECUCAO_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
STAMP = os.path.basename(PASTA).replace("EXECUCAO_", "")
os.makedirs(PASTA, exist_ok=True)

# timeout por passo: 30 min e MAIS que suficiente (o passo mais pesado leva ~2 min).
# 14400s (4h) antigo deixava um passo travado bloquear a serie inteira.
TIMEOUT_PASSO = 1800

PASSOS = [
    ("00_unificar",        ["unificar_todos_dados.py"]),
    ("01_auditar",         ["arch_modulo3.py", "--auditar"]),
    ("01b_SANIDADE",       ["arch_modulo19.py","--sanidade"]),
    ("02_familias",        ["arch_modulo11.py", "--familias"]),
    ("03_info_incr",       ["arch_modulo11.py", "--incremental"]),
    ("04_residuos",        ["arch_modulo11.py", "--residuos"]),
    ("05_leis",            ["arch_modulo12.py", "--leis"]),
    ("06_invariantes",     ["arch_modulo12.py", "--invariantes"]),
    ("07_compressao",      ["arch_modulo13.py", "--compressao"]),
    ("08_latentes",        ["arch_modulo13.py", "--latentes"]),
    ("09_causalidade",     ["arch_modulo13.py", "--causalidade"]),
    ("10_info_nova",       ["arch_modulo13.py", "--informacao-nova"]),
    ("11_correlacoes",     ["arch_modulo9.py", "--correlacoes"]),
    ("12_prova_real",      ["arch_modulo9.py", "--prova"]),
    ("13_cobertura",       ["arch_modulo7.py", "--tudo"]),
    ("14_comp_multipla",   ["arch_modulo5.py", "--multipla"]),
    ("15_mapa_evidencia",  ["arch_modulo13.py", "--mapa"]),
    ("16_validacoes_ousadas",["arch_modulo14.py","--tudo"]),
    ("17_features_avancadas",["arch_modulo15.py","--dimensoes"]),
    ("18_poder_preditivo", ["arch_modulo15.py","--poder"]),
    ("19_livro_vitorias",  ["arch_modulo16.py","--vitorias"]),
    ("20_campeao_metodo",  ["arch_modulo16.py","--campeao"]),
    ("21_metodos_agressivos",["arch_modulo17.py","--tudo"]),
    ("22_campeoes",        ["arch_modulo18.py","--campeoes"]),
    ("23_complementar",    ["arch_modulo18.py","--complementar"]),
    ("24_EXTRAIR_FUTURO",  ["arch_modulo18.py","--extrair"]),
    ("25_geometria_elipse",["arch_modulo19.py","--tudo"]),
    ("25b_trajetoria",     ["arch_modulo20.py","--tudo"]),
    ("25c_prova_limpa",    ["arch_modulo21.py","--tudo"]),
    ("25d_regime",         ["arch_modulo22.py","--tudo"]),
    ("25e_vies_real",      ["arch_modulo23.py","--tudo"]),
    ("25f_formulas_novas", ["arch_modulo24.py","--tudo"]),
    ("26_chute_futuro",    ["arch_modulo9.py", "--chute"]),
    ("27_RASTREIO_FORWARD", ["arch_modulo25_rastreio.py","--rastreio"]),
    ("28_COBERTURA_FWD",   ["arch_modulo25_rastreio.py","--cobertura"]),
    ("29_CHUTE_PROXIMO",   ["arch_modulo25_rastreio.py","--chute"]),
    ("30_TECNICAS_63",     ["arch_modulo26_tecnicas.py","--ranking"]),
    ("31_COMBO_TECNICAS",  ["arch_modulo26_tecnicas.py","--combo"]),
    ("32_PAYOUT_OTIMO",    ["arch_modulo26_tecnicas.py","--payout"]),
    ("33_CONTEXTO",        ["arch_modulo25_rastreio.py","--contexto"]),
    ("34_LEAK_DETECTOR",   ["arch_modulo27_leak_detector.py"]),
    ("35_VALIDA_E_REVERSO",["arch_modulo28_engenharia_reversa.py","--tudo"]),
    ("36_GRUPO_FORMACAO",  ["arch_modulo29_grupo_formacao.py","--K","36","--familia","VET"]),
    ("37_PAR_PAYOUT",      ["arch_modulo30_payout_par.py","--tudo"]),
    ("38_PERIODO_ADAPT",   ["arch_modulo31_periodo_adaptativo.py","--K","36"]),
    ("39_GERADOR_PERIODO", ["arch_modulo32_gerador_periodo.py","--periodo","combo"]),
    ("40_VARIAVEL_LATENTE",["arch_modulo33_latente.py","--k","5","--K","36"]),
    ("41_CORRELACAO_VARS", ["arch_modulo34_correlacao.py"]),
    ("42_CONDICIONAL",     ["arch_modulo35_condicional.py"]),
    ("43_WALKFORWARD",     ["arch_modulo36_walkforward.py","--refit","100"]),
    ("44_DOSSIE",          ["arch_modulo37_dossie.py","--K","36"]),
    ("45_RASTREIO_FORMULAS",["arch_modulo38_rastreio_formulas.py","--W","10","--clusters","6","--K","36"]),
    ("46_PIPELINE_TRIPLO", ["arch_modulo39_pipeline_triplo.py","--W","10","--clusters","6","--K","36"]),
    ("47_REGRESSAO_SIMBOLICA",["arch_modulo40_regressao_simbolica.py","--gen","20"]),
    ("48_QUANTICO",        ["arch_modulo41_quantico.py","--T","30"]),
]

print("="*66)
print(f"  EXECUTAR LABORATORIO TOTAL — {len(PASSOS)} passos")
print(f"  Relatorios serao salvos em: EXECUCAO_{STAMP}/")
print("="*66)

log_geral = []
for i, (nome, args) in enumerate(PASSOS, 1):
    print(f"\n\n{'#'*66}\n# PASSO {i}/{len(PASSOS)}: {nome}\n{'#'*66}")
    log_arq = os.path.join(PASTA, f"{nome}.txt")
    # [RETOMAVEL] se ja existe relatorio nao-vazio deste passo, pula
    if RETOMAR and os.path.isfile(log_arq) and os.path.getsize(log_arq) > 0:
        print(f"[retomar] {nome} ja feito — pulando.")
        log_geral.append(f"PASSO {i}: {nome} — (retomado, ja existia)")
        continue
    try:
        # encoding="utf-8" é OBRIGATÓRIO: os módulos emitem UTF-8. Sem isso o
        # Windows decodifica com cp1252 -> vira mojibake (Ã³, â˜…) e, quando
        # aparece um byte indefinido no cp1252 (0x8D do "Í", 0x90 do "═"/"⭐"),
        # o stdout volta None e a linha abaixo estourava
        # "unsupported operand +: 'NoneType' and 'str'". errors="replace" é a
        # rede de segurança final.
        r = subprocess.run([sys.executable, os.path.join(PASTA_MODULOS, args[0])] + args[1:],
                          cwd=RAIZ, timeout=TIMEOUT_PASSO, capture_output=True,
                          text=True, encoding="utf-8", errors="replace")
        out = r.stdout or ""
        err = r.stderr or ""
        saida = out + ("\n[ERRO]\n" + err if err.strip() else "")
        print(saida)
        with open(log_arq, "w", encoding="utf-8") as f:   # SEMPRE grava, mesmo se o módulo falhou
            f.write(saida)
        if r.returncode == 0:
            log_geral.append(f"PASSO {i}: {nome} — OK")
        else:
            log_geral.append(f"PASSO {i}: {nome} — FALHOU (rc={r.returncode}) "
                             f"— veja o traceback em {nome}.txt")
    except Exception as e:
        import traceback
        tb = traceback.format_exc()
        print(f"[passo falhou, seguindo] {e}")
        try:
            with open(log_arq, "w", encoding="utf-8") as f:
                f.write(f"[FALHA NO RUNNER]\n{tb}")
        except Exception:
            pass
        log_geral.append(f"PASSO {i}: {nome} — FALHOU: {e}")

# arquiva todos os relatórios Excel gerados
for xlsx in (glob.glob(os.path.join(RAIZ, "ARCH_MODULO*_RELATORIO.xlsx")) +
             glob.glob(os.path.join(RAIZ, "Resultado", "arch_relatorios", "ARCH_MODULO*_RELATORIO.xlsx"))):
    try:
        shutil.move(xlsx, os.path.join(PASTA, os.path.basename(xlsx)))
    except Exception:
        pass

# resumo geral
with open(os.path.join(PASTA, "00_RESUMO.txt"), "w", encoding="utf-8") as f:
    f.write(f"EXECUCAO LABORATORIO TOTAL — {STAMP}\n")
    f.write("="*50 + "\n\n")
    f.write("\n".join(log_geral))
    f.write(f"\n\nTodos os relatorios .txt e .xlsx estao nesta pasta.\n")

print("\n\n" + "="*66)
print(f"  LABORATORIO TOTAL CONCLUIDO")
print(f"  TODOS os relatorios salvos em: EXECUCAO_{STAMP}/")
print(f"  ({len(PASSOS)} arquivos .txt + os .xlsx) — abra a pasta para ver")
print("="*66)
