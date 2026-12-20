# [REORG-PATCH-v3] adaptado para estrutura reorganizada
# -*- coding: utf-8 -*-
"""
patch_mega_formula_etapas_extras.py  (v2)
==========================================
Adiciona 3 entradas a lista de scripts dentro de _run_mega_formula em
App_mega_sena_AI.py, sem reescrever a funcao. Tambem chama
corrigir_bugs_botoes_revisao.py uma vez para limpar os bugs detectados
na auditoria (BUG-1 pre_processa, BUG-2 cosmica, BUG-3 supergrid, BUG-4
SuperCalculos).

Entradas adicionadas (apos Modulo 3 - Regra13):
   Etapa 4 - regras/Gera_Arquivo_base_pesos_formula_final_para_Criar_regras.py
   Etapa 5+6 - mega_formula_extras_combinador.py
   Etapa 7   - mega_formula_5_polos_set_cover.py

Idempotente: detecta o que ja foi aplicado e nao duplica.

Uso:
    python patch_mega_formula_etapas_extras.py
"""

import os
import sys
import shutil
import subprocess
import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
APP_FILE = os.path.join(HERE, "App_mega_sena_AI.py")


def main() -> int:
    if not os.path.isfile(APP_FILE):
        print(f"[ERRO] App_mega_sena_AI.py nao encontrado em {APP_FILE}")
        return 1

    # 1) roda correcao de bugs primeiro (idempotente)
    corretores = [
        "corrigir_ordem_historico_e_alvo.py",
        "sincronizar_excels_ate_ultimo.py",    # ORDENA historico (conserta concurso alvo errado) — roda PRIMEIRO
        "corrigir_bugs_botoes_revisao.py",       # bugs 1-5 dos botoes 2 e 3
        "corrigir_bloco567_ingest.py",           # erro ingest_block_01 / deterministic_future
        "corrigir_app_logs_status_cache.py",     # logs na GUI + status + cache do botao Mega Formula
        "corrigir_cache_todos_botoes.py",        # cache por marcador para Calculos e Processar Dados
        "patch_mega_analise_botao.py",           # botao MEGA ANALISE (ETL + massas)
        "patch_mega_analise_add_caos.py",        # 3a etapa caos no MEGA ANALISE
        "patch_lab_e_atualizador.py",            # botoes LAB DINAMICA + ATUALIZAR DADOS
        "corrigir_executores_geometricos.py",    # destino dos 12 executores geometricos novos
    ]
    for nome_cor in corretores:
        corretor = os.path.join(HERE, nome_cor)
        if os.path.isfile(corretor):
            print(f"[..] Aplicando {nome_cor} (idempotente)...")
            try:
                r = subprocess.run([sys.executable, corretor], capture_output=True, text=True, timeout=120)
                for ln in r.stdout.splitlines():
                    if ln.strip() and ("[OK]" in ln or "[FIX" in ln or "ERRO" in ln or "JA-OK" in ln):
                        print("    " + ln)
            except Exception as e:
                print(f"[AVISO] Falha rodando {nome_cor}: {e}")

    # 2) le App
    with open(APP_FILE, "r", encoding="utf-8", errors="replace") as f:
        src = f.read()

    ja_pesos = "Gera_Arquivo_base_pesos_formula_final_para_Criar_regras.py" in src
    ja_comb = "mega_formula_extras_combinador.py" in src
    ja_5pol = "mega_formula_5_polos_set_cover.py" in src

    if ja_pesos and ja_comb and ja_5pol:
        print("[INFO] Todas as etapas extras ja foram aplicadas. Nada a fazer.")
        return 0

    # marker: linha do Modulo 3 (Regra13)
    candidatos = [
        ('("formula_mops/Machine_learning_debug_Mega_formula_3_Regra13_Palpites.py",\r\n'
         '             "Modulo 3 - Regra13 (palpites finais)"),'),
        ('("formula_mops/Machine_learning_debug_Mega_formula_3_Regra13_Palpites.py",\n'
         '             "Modulo 3 - Regra13 (palpites finais)"),'),
    ]
    marker = next((m for m in candidatos if m in src), None)
    if marker is None:
        print("[ERRO] Marker da Regra13 nao encontrado no App. Talvez a funcao tenha sido reescrita.")
        return 1

    novas = [marker]
    if not ja_pesos:
        novas.append(
            '            ("src/regras/Gera_Arquivo_base_pesos_formula_final_para_Criar_regras.py",\n'
            '             "Etapa 4 - Gera pesos da formula (TESTES_AGRUPAMENTO.xlsx)"),'
        )
    if not ja_comb:
        novas.append(
            '            ("src/mega_formula_extras_combinador.py",\n'
            '             "Etapa 5+6 - 4 variacoes combinadas + engenharia reversa"),'
        )
    if not ja_5pol:
        novas.append(
            '            ("src/mega_formula_5_polos_set_cover.py",\n'
            '             "Etapa 7 - 5 polos opostos + set-cover historico"),'
        )

    new_src = src.replace(marker, "\n".join(novas), 1)
    if new_src == src:
        print("[ERRO] Substituicao falhou — nada foi alterado.")
        return 1

    bak = APP_FILE + f".bak_etapas_extras_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"
    shutil.copy2(APP_FILE, bak)
    with open(APP_FILE, "w", encoding="utf-8") as f:
        f.write(new_src)

    print(f"\n[OK]  App_mega_sena_AI.py atualizado")
    print(f"[OK]  Backup: {os.path.basename(bak)}")
    print()
    print("O botao 'Mega Formula' agora executa:")
    print("  Modulo 0..3 (original)")
    print("  Etapa 4   - Gera pesos da formula (TESTES_AGRUPAMENTO.xlsx)")
    print("  Etapa 5+6 - 4 variacoes combinadas + engenharia reversa")
    print("  Etapa 7   - 5 polos opostos + set-cover historico")
    print()
    print("Saidas:")
    print("  dados_sena/CHUTES_MEGA_SENA.xlsx")
    print("    aba MegaFormula_Combinado  - 4 variacoes (estatistica + reversa)")
    print("    aba MegaFormula_5Polos     - 5 polos (HOT/COLD/CAOS/CONSENSO/COMPL)")
    print("  Resultado/CHUTES_MEGA_SENA.xlsx  (copia)")
    print("  Resultado/relatorio_5polos.md    (raciocinio dos 5 polos + backtest)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
