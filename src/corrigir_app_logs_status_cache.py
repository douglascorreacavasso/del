# -*- coding: utf-8 -*-
"""
corrigir_app_logs_status_cache.py
==================================
Conserta 3 problemas do botao "Mega Formula" no App_mega_sena_AI.py:

  PROBLEMA 1 — Logs nao aparecem na area de logs da GUI
    O _run_mega_formula usava _run_subprocess_streaming() que so faz print()
    (vai pro terminal do VSCode e pro arquivo de log, mas NAO pro widget
    scrolledtext da tela). Os outros botoes usam self.update_log() que
    escreve no widget.
    FIX: reescrever _run_mega_formula para usar self._execute_ml_stage(),
    o mesmo metodo dos outros botoes, que ja joga tudo no widget de log.

  PROBLEMA 2 — Status fica "Pronto" mesmo processando
    O _run_mega_formula rodava na THREAD PRINCIPAL (travando a GUI) e nunca
    chamava self._set_ui_state(). Por isso o status nao mudava e a tela
    congelava ate terminar.
    FIX: rodar em threading.Thread + _set_ui_state('mega_formula_running')
    no inicio e _set_ui_state('idle') no fim (via wrapper), igual aos
    outros botoes. Agora o status mostra "processando" e volta pra "pronto"
    automaticamente quando termina.

  PROBLEMA 3 — Recalcula tudo sempre (retrabalho)
    FIX: cada etapa do pipeline checa se o arquivo de saida ja existe e esta
    mais novo que as entradas. Se sim, PULA (loga "[CACHE] ja feito, pulando").
    Um parametro forcar=False permite reexecutar tudo se o usuario quiser.

Uso:
    python corrigir_app_logs_status_cache.py
"""

import os
import re
import sys
import shutil
import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(HERE, "App_mega_sena_AI.py")


def backup(path):
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    bak = f"{path}.bak_{ts}"
    shutil.copy2(path, bak)
    return bak


def main():
    print("=" * 64)
    print("  CORRECAO: logs + status + cache do botao Mega Formula")
    print("=" * 64)

    if not os.path.isfile(APP):
        print(f"[ERRO] App nao encontrado: {APP}")
        return 1

    with open(APP, "r", encoding="utf-8", errors="replace") as f:
        src = f.read()

    if "# [LOGS-STATUS-CACHE v1]" in src:
        print("[JA-OK] App ja foi corrigido.")
        return 0

    # ----------------------------------------------------------------
    # 1) Injeta helper de cache logo antes de _run_mega_formula
    # ----------------------------------------------------------------
    helper_cache = '''
    # [LOGS-STATUS-CACHE v1] helper de cache: True se o arquivo de saida ja existe
    # e e mais novo que todas as entradas (entao a etapa pode ser pulada).
    def _saida_ja_atualizada(self, saida_rel, entradas_rel=None):
        import os as _os_c
        raiz = _os_c.path.dirname(_os_c.path.dirname(_os_c.path.abspath(__file__)))
        saida = _os_c.path.join(raiz, saida_rel)
        if not _os_c.path.exists(saida):
            return False
        t_saida = _os_c.path.getmtime(saida)
        if entradas_rel:
            for ent in entradas_rel:
                ent_full = _os_c.path.join(raiz, ent)
                if _os_c.path.exists(ent_full) and _os_c.path.getmtime(ent_full) > t_saida:
                    return False  # entrada mais nova => precisa recalcular
        return True

'''

    anchor = "    def _run_mega_formula(self):"
    if anchor not in src:
        print("[ERRO] _run_mega_formula nao encontrado.")
        return 1

    src = src.replace(anchor, helper_cache + anchor, 1)

    # ----------------------------------------------------------------
    # 2) Substitui o corpo inteiro de _run_mega_formula
    # ----------------------------------------------------------------
    # acha o inicio e o fim da funcao (ate a proxima 'def ' no mesmo nivel)
    start = src.index(anchor)
    # procura a proxima definicao de metodo apos o corpo
    rest = src[start + len(anchor):]
    m_next = re.search(r'\n    def _perform_report_generation_wrapper\(self\):', rest)
    if not m_next:
        print("[ERRO] nao achei o fim de _run_mega_formula (marcador _perform_report_generation_wrapper).")
        return 1
    end = start + len(anchor) + m_next.start()

    novo_metodo = '''    def _run_mega_formula(self):
        """
        Botao "Mega Formula" — roda os scripts da pasta formula_mops/ + as
        3 etapas extras (pesos, combinador, 5 polos) em sequencia.

        [LOGS-STATUS-CACHE v1]
        - Roda em thread (nao trava a GUI)
        - Atualiza o status_label ("processando" -> "pronto")
        - Loga tudo na area de logs da tela (via _execute_ml_stage)
        - Pula etapas cujo arquivo de saida ja esta atualizado (cache)
        """
        # pre-requisito: precisa ter dados baixados
        if not getattr(self, "data_downloaded", False):
            messagebox.showwarning("Dados Ausentes",
                "Baixe os dados da Mega-Sena antes de rodar a Mega Formula.")
            return

        self._set_ui_state(current_operation="mega_formula_running")
        t = threading.Thread(target=self._perform_mega_formula_wrapper)
        t.start()

    def _perform_mega_formula_wrapper(self, forcar=False):
        """Executa o pipeline da Mega Formula em background, com cache por etapa."""
        # Lista de (nome, script, saida_para_cache, entradas_para_cache)
        # saida=None significa "sempre roda" (nao da pra cachear com seguranca)
        pipeline = [
            ("Modulo 0 - Nucleo MOPS",
             "src/formula_mops/Machine_learning_debug_Mega_formula_ORIGINAL.py",
             None, None),
            ("Modulo 1 - Coleta dados astrais (lua/signo)",
             "src/formula_mops/Machine_learning_debug_Mega_formula_1Coleta_Valor_lua_signo.py",
             None, None),
            ("Modulo 2a - BLOC12 (gera df_states.csv)",
             "src/formula_mops/Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC12.py",
             "pre_processados/dados_formulas/ingest_block_01/df_states.csv", None),
            ("Modulo 2b - BLOC34 (DBSCAN + assinaturas)",
             "src/formula_mops/Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC34.py",
             "pre_processados/dados_formulas/ingest_block_01/df_signatures_compact.csv", None),
            ("Modulo 2c - BLOC567 (predicao regimes)",
             "src/formula_mops/Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC567.py",
             None, None),
            ("Modulo 2d - BLOC89 (cruzamento padroes)",
             "src/formula_mops/Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC89.py",
             None, None),
            ("Modulo 2e - v10 (consolidacao)",
             "src/formula_mops/Machine_learning_debug_Mega_formula_Aux_Detecta_Periodo_v10.py",
             None, None),
            ("Modulo 3 - Regra13 (palpites finais)",
             "src/formula_mops/Machine_learning_debug_Mega_formula_3_Regra13_Palpites.py",
             "pre_processados/dados_formulas/mega_palpites_regra13.xlsx", None),
            ("Etapa 4 - Gera pesos da formula",
             "src/regras/Gera_Arquivo_base_pesos_formula_final_para_Criar_regras.py",
             "pre_processados/dados_formulas/TESTES_AGRUPAMENTO.xlsx", None),
            ("Etapa 5+6 - 4 variacoes combinadas + reversa",
             "src/mega_formula_extras_combinador.py",
             None, None),
            ("Etapa 7 - 5 polos opostos + set-cover",
             "src/mega_formula_5_polos_set_cover.py",
             None, None),
            ("Etapa 8 - Varredura de vizinhanca (escolta +-1)",
             "src/mega_formula_vizinhanca_escolta.py",
             None, None),
        ]

        # filtra etapas que ja estao em cache (saida atualizada)
        scripts_para_rodar = []
        for nome, script, saida, entradas in pipeline:
            script_full_rel = script  # relativo a raiz
            if (not forcar) and saida and self._saida_ja_atualizada(saida, entradas):
                self.update_log(f"[CACHE] '{nome}' ja esta atualizado — pulando (evita retrabalho).")
                self.update_processing_results(f"[CACHE] {nome}: ja feito, pulando.")
                continue
            scripts_para_rodar.append((nome, script_full_rel))

        if not scripts_para_rodar:
            self.update_log("[CACHE] Tudo ja estava atualizado. Nada a recalcular.")
            self.update_processing_results("[CACHE] Mega Formula: tudo ja estava pronto.")
            messagebox.showinfo("Mega Formula",
                "Tudo ja estava atualizado (cache). Nenhum recalculo necessario.\\n\\n"
                "Para forcar o recalculo completo, apague os arquivos de saida "
                "em pre_processados/dados_formulas/ e rode de novo.")
            self.mega_formula_complete = True
            self._set_ui_state(current_operation="idle")
            return

        # executa as etapas restantes usando o mesmo metodo dos outros botoes
        # (ele ja loga tudo no widget de log da GUI e mostra messagebox no fim)
        success = self._execute_ml_stage("Mega Formula", scripts_para_rodar)
        self.mega_formula_complete = success
        self._set_ui_state(current_operation="idle")

'''

    src = src[:start] + novo_metodo + src[end:]

    bak = backup(APP)
    with open(APP, "w", encoding="utf-8") as f:
        f.write(src)

    print(f"[OK] _run_mega_formula reescrito (thread + status + log na GUI + cache)")
    print(f"[OK] Backup: {os.path.basename(bak)}")
    print()
    print("Agora o botao Mega Formula:")
    print("  - roda em background (nao trava a tela)")
    print("  - mostra 'Gerando DATASET2 ao 5...' enquanto processa e volta a 'Pronto' no fim")
    print("  - escreve todo o progresso na area de LOGS da tela (nao so no terminal)")
    print("  - PULA etapas ja feitas (cache) pra evitar retrabalho")
    return 0


if __name__ == "__main__":
    sys.exit(main())
