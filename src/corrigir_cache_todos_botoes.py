# -*- coding: utf-8 -*-
"""
corrigir_cache_todos_botoes.py
================================
Estende o cache (evitar retrabalho) para os botoes Calculos e Processar Dados,
nao so a Mega Formula.

COMO FUNCIONA:
  Cada script rodado pelo _execute_ml_stage ganha um marcador .done apos rodar
  com sucesso, gravado em pre_processados/.cache_etapas/<nome_script>.done com
  o timestamp da execucao.

  Na proxima vez que o botao for clicado, antes de rodar cada script o
  _execute_ml_stage checa:
    - existe o .done?
    - o .done e mais novo que o historico (historico_mega_sena.xlsx)?
  Se SIM para ambos => pula o script (loga [CACHE] ja feito).
  Se o historico foi atualizado (baixou concurso novo) => o .done fica "velho"
  e o script roda de novo. Isso garante que dados novos sempre reprocessam.

  Um checkbox/opcao "forcar" pode ser adicionado depois; por enquanto, para
  forcar recalculo total, basta apagar a pasta pre_processados/.cache_etapas/.

Uso:
    python corrigir_cache_todos_botoes.py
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
    print("  CACHE para Calculos e Processar Dados (evitar retrabalho)")
    print("=" * 64)

    if not os.path.isfile(APP):
        print(f"[ERRO] App nao encontrado: {APP}")
        return 1

    with open(APP, "r", encoding="utf-8", errors="replace") as f:
        src = f.read()

    if "# [CACHE-TODOS v1]" in src:
        print("[JA-OK] cache ja aplicado em todos os botoes.")
        return 0

    # ----------------------------------------------------------------
    # 1) Injeta helper de cache de etapa (marcador .done) antes de _execute_ml_stage
    # ----------------------------------------------------------------
    helper = '''
    # [CACHE-TODOS v1] helpers de cache por marcador .done
    def _cache_dir(self):
        import os as _os
        raiz = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
        d = _os.path.join(raiz, "pre_processados", ".cache_etapas")
        _os.makedirs(d, exist_ok=True)
        return d

    def _etapa_em_cache(self, script_path):
        """True se o script ja rodou com sucesso e o historico nao mudou desde entao."""
        import os as _os
        nome = _os.path.basename(script_path).replace("/", "_").replace("\\\\", "_")
        done = _os.path.join(self._cache_dir(), nome + ".done")
        if not _os.path.exists(done):
            return False
        t_done = _os.path.getmtime(done)
        # historico como referencia de "dados novos"
        raiz = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
        for ref in [
            _os.path.join(raiz, "pre_processados", "dados_brutos", "historico_mega_sena.xlsx"),
            _os.path.join(raiz, "pre_processados", "dados_brutos", "saida_tratada.xlsx"),
        ]:
            if _os.path.exists(ref) and _os.path.getmtime(ref) > t_done:
                return False  # dados novos => precisa reprocessar
        return True

    def _marcar_etapa_feita(self, script_path):
        import os as _os
        nome = _os.path.basename(script_path).replace("/", "_").replace("\\\\", "_")
        done = _os.path.join(self._cache_dir(), nome + ".done")
        try:
            with open(done, "w", encoding="utf-8") as _f:
                _f.write(__import__("datetime").datetime.now().isoformat())
        except Exception:
            pass

'''

    anchor = "    def _execute_ml_stage(self, stage_name, scripts):"
    if anchor not in src:
        print("[ERRO] _execute_ml_stage nao encontrado.")
        return 1
    src = src.replace(anchor, helper + anchor, 1)

    # ----------------------------------------------------------------
    # 2) Dentro do loop, pula scripts em cache e marca os concluidos
    # ----------------------------------------------------------------
    # 2a) no inicio do loop "for step_name, script_path in scripts:", adiciona o check de cache
    old_loop = '''        for step_name, script_path in scripts:
            self.update_log(f"\\n[ETA] Executando: {step_name} ({script_path})...")
            self.update_processing_results(f"Executando {step_name}...")
            
            if not os.path.exists(script_path):'''

    new_loop = '''        for step_name, script_path in scripts:
            # [CACHE-TODOS v1] pula se ja rodou e o historico nao mudou
            if self._etapa_em_cache(script_path):
                self.update_log(f"\\n[CACHE] '{step_name}' ja foi processado (dados sem mudanca) — pulando.")
                self.update_processing_results(f"[CACHE] {step_name}: ja feito, pulando.")
                continue

            self.update_log(f"\\n[ETA] Executando: {step_name} ({script_path})...")
            self.update_processing_results(f"Executando {step_name}...")
            
            if not os.path.exists(script_path):'''

    if old_loop in src:
        src = src.replace(old_loop, new_loop, 1)
        print("  [OK] check de cache adicionado no inicio do loop")
    else:
        print("  [AVISO] assinatura do loop nao encontrada exatamente — tentando variante")
        # variante sem o \n inicial
        old2 = '''        for step_name, script_path in scripts:
            self.update_log(f"\\n[ETA] Executando: {step_name} ({script_path})...")'''
        new2 = '''        for step_name, script_path in scripts:
            if self._etapa_em_cache(script_path):
                self.update_log(f"\\n[CACHE] '{step_name}' ja foi processado (dados sem mudanca) — pulando.")
                self.update_processing_results(f"[CACHE] {step_name}: ja feito, pulando.")
                continue
            self.update_log(f"\\n[ETA] Executando: {step_name} ({script_path})...")'''
        if old2 in src:
            src = src.replace(old2, new2, 1)
            print("  [OK] check de cache adicionado (variante)")

    # 2b) apos o script rodar com sucesso, marca como feito.
    # o ponto de sucesso e logo apos "self.update_log(f"--- {step_name} Concluído. ---")"
    old_sucesso = '''                self.update_log(f"--- {step_name} Concluído. ---")
                self.update_log(f"Saída de {step_name}:\\n{result.stdout}")'''
    new_sucesso = '''                self.update_log(f"--- {step_name} Concluído. ---")
                self._marcar_etapa_feita(script_path)  # [CACHE-TODOS v1]
                self.update_log(f"Saída de {step_name}:\\n{result.stdout}")'''

    if old_sucesso in src:
        src = src.replace(old_sucesso, new_sucesso, 1)
        print("  [OK] marcacao de etapa concluida adicionada")
    else:
        print("  [AVISO] ponto de sucesso nao encontrado — cache nao marca conclusao")

    bak = backup(APP)
    with open(APP, "w", encoding="utf-8") as f:
        f.write(src)

    print(f"\n[OK] cache aplicado a todos os botoes que usam _execute_ml_stage")
    print(f"[OK] Backup: {os.path.basename(bak)}")
    print()
    print("Agora os botoes Calculos, Processar Dados e Mega Formula:")
    print("  - pulam scripts ja processados (se o historico nao mudou)")
    print("  - reprocessam automaticamente quando voce baixa concurso novo")
    print("  - para forcar tudo: apague pre_processados/.cache_etapas/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
