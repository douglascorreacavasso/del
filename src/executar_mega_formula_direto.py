# -*- coding: utf-8 -*-
"""
═══════════════════════════════════════════════════════════════════════
  EXECUTAR MEGA FÓRMULA DIRETO (sem App, sem GUI)
═══════════════════════════════════════════════════════════════════════

OBJETIVO:
  Replicar EXATAMENTE o que o botão "Mega Fórmula" do App faria,
  mas SEM precisar abrir a GUI nem passar por TREINAR/AI.

USO:
  cd "D:\\PROGRAMAS\\MY_AI\\MEGA SENA\\Machine_Learning_MEGA\\Machine_Learning_2"
  ..\\venv_mega\\Scripts\\Activate.ps1
  python executar_mega_formula_direto.py

O QUE FAZ:
  1. Verifica que pasta formula_mops/ existe
  2. Verifica que arquivos pré-requisito existem
     (mega_formulas.xlsx, Valores_P_Concurso&Datas.xlsx, mega_historico_completo.xlsx)
  3. Roda os 8 scripts em sequência:
     [1/8] ORIGINAL        (Modulo 0 MOPS) — JÁ TEM cache, vai pular rápido
     [2/8] Coleta_Lua_Signo (Modulo 1)     — JÁ TEM cache
     [3/8] BLOC12          (Modulo 2a)     — gera df_states.csv
     [4/8] BLOC34          (Modulo 2b)     — DBSCAN
     [5/8] BLOC567         (Modulo 2c)     — predição regimes
     [6/8] BLOC89          (Modulo 2d)     — cruzamento
     [7/8] v10             (Modulo 2e)     — pode não existir → PULA
     [8/8] Regra13         (Modulo 3)      — palpites finais
  4. Para no PRIMEIRO erro
  5. Salva log completo em mega_formula_direto_AAAAMMDD_HHMMSS.txt
  6. Verifica geração do mega_palpites_regra13.xlsx

═══════════════════════════════════════════════════════════════════════
"""
from __future__ import annotations
import sys
import os
import time
import subprocess
from pathlib import Path
from datetime import datetime


# ════════════════════════════════════════════════════════════════════
# CONFIGURAÇÃO
# ════════════════════════════════════════════════════════════════════
SCRIPTS = [
    ("formula_mops/Machine_learning_debug_Mega_formula_ORIGINAL.py",
     "[1/8] Modulo 0 - Núcleo MOPS (gradient descent W_base + R_H)"),
    ("formula_mops/Machine_learning_debug_Mega_formula_1Coleta_Valor_lua_signo.py",
     "[2/8] Modulo 1 - Coleta dados astrais (lua/signo)"),
    ("formula_mops/Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC12.py",
     "[3/8] Modulo 2a - BLOC12 (gera df_states.csv)"),
    ("formula_mops/Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC34.py",
     "[4/8] Modulo 2b - BLOC34 (DBSCAN + assinaturas)"),
    ("formula_mops/Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC567.py",
     "[5/8] Modulo 2c - BLOC567 (predição regimes)"),
    ("formula_mops/Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC89.py",
     "[6/8] Modulo 2d - BLOC89 (cruzamento padrões)"),
    ("formula_mops/Machine_learning_debug_Mega_formula_Aux_Detecta_Periodo_v10.py",
     "[7/8] Modulo 2e - v10 (consolidação)"),
    ("formula_mops/Machine_learning_debug_Mega_formula_3_Regra13_Palpites.py",
     "[8/8] Modulo 3 - Regra13 (palpites finais)"),
]


# ════════════════════════════════════════════════════════════════════
# UTILS
# ════════════════════════════════════════════════════════════════════
def log_print(msg, log_file=None):
    """Print + grava em log."""
    print(msg, flush=True)
    if log_file:
        log_file.write(msg + "\n")
        log_file.flush()


def fmt_duration(seconds):
    if seconds < 60:
        return f"{seconds:.1f}s"
    if seconds < 3600:
        return f"{seconds/60:.1f}min"
    return f"{seconds/3600:.1f}h"


def fmt_bytes(n):
    for u in ['B', 'KB', 'MB', 'GB']:
        if n < 1024:
            return f"{n:.1f}{u}"
        n /= 1024
    return f"{n:.1f}TB"


# ════════════════════════════════════════════════════════════════════
# VERIFICAÇÕES PRÉ-EXECUÇÃO
# ════════════════════════════════════════════════════════════════════
def check_prerequisites(root: Path, log_file):
    """Verifica que tudo está em ordem antes de rodar."""
    log_print("═" * 70, log_file)
    log_print("  📋 VERIFICAÇÃO DE PRÉ-REQUISITOS", log_file)
    log_print("═" * 70, log_file)

    issues = []

    # 1. Pasta formula_mops/
    formula_mops = root / "formula_mops"
    if not formula_mops.is_dir():
        issues.append(f"❌ Pasta formula_mops/ não encontrada em {formula_mops}")
    else:
        log_print(f"   ✅ formula_mops/ existe", log_file)

    # 2. Arquivos críticos
    critical_files = [
        ("Dados_mega_formulas/mega_formulas.xlsx", "MOPS_Results (do ORIGINAL)"),
        ("Dados_mega_formulas/Valores_P_Concurso&Datas.xlsx", "Coleta lua/signo"),
        ("Dados_mega_formulas/mega_historico_completo.xlsx", "Template mesclado"),
        ("dados_sena/historico_mega_sena.xlsx", "Histórico oficial"),
        ("dados_sena/saida_tratada.xlsx", "Saída tratada"),
    ]
    for rel, desc in critical_files:
        f = root / rel
        if not f.exists():
            issues.append(f"❌ Não existe: {rel} ({desc})")
        else:
            size = fmt_bytes(f.stat().st_size)
            log_print(f"   ✅ {rel} ({size}) — {desc}", log_file)

    # 3. Scripts da pipeline
    log_print("", log_file)
    log_print("   Verificando scripts da pipeline:", log_file)
    scripts_ok = 0
    scripts_missing = []
    for script_rel, desc in SCRIPTS:
        f = root / script_rel
        if f.exists():
            log_print(f"   ✅ {script_rel}", log_file)
            scripts_ok += 1
        else:
            log_print(f"   ⚠️  {script_rel} — NÃO EXISTE", log_file)
            scripts_missing.append(script_rel)

    log_print("", log_file)
    log_print(f"   📊 Scripts: {scripts_ok}/{len(SCRIPTS)} encontrados", log_file)
    if scripts_missing:
        log_print(f"   ⚠️  Scripts ausentes serão PULADOS automaticamente", log_file)

    if issues:
        log_print("", log_file)
        log_print("   ❌ PROBLEMAS DETECTADOS:", log_file)
        for issue in issues:
            log_print(f"      {issue}", log_file)
        return False, scripts_missing

    log_print("", log_file)
    log_print("   ✅ Tudo pronto pra rodar!", log_file)
    return True, scripts_missing


# ════════════════════════════════════════════════════════════════════
# EXECUÇÃO DE UM SCRIPT
# ════════════════════════════════════════════════════════════════════
def run_script(script_rel, descricao, root: Path, log_file):
    """Roda um script via subprocess com streaming."""
    log_print("", log_file)
    log_print("─" * 70, log_file)
    log_print(f"   {descricao}", log_file)
    log_print(f"   Arquivo: {script_rel}", log_file)
    log_print("─" * 70, log_file)

    script_full = root / script_rel
    if not script_full.is_file():
        log_print(f"   ⏭️  Script não existe — PULANDO", log_file)
        return None  # None = pulado (não conta como erro)

    start = time.time()

    # Roda com python do venv (sys.executable)
    try:
        # Usa Popen pra streaming em tempo real
        proc = subprocess.Popen(
            [sys.executable, str(script_full)],
            cwd=str(root),  # cwd na raiz do projeto!
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            encoding='utf-8',
            errors='replace',
        )

        # Streaming linha a linha
        line_count = 0
        last_line = ""
        for line in proc.stdout:
            line = line.rstrip()
            if line:
                log_print(f"      {line}", log_file)
                line_count += 1
                last_line = line

        proc.wait()
        rc = proc.returncode
        elapsed = time.time() - start

        if rc == 0:
            log_print(f"   ✅ Concluído em {fmt_duration(elapsed)} ({line_count} linhas de output)", log_file)
            return True
        else:
            log_print(f"   ❌ FALHOU (return code={rc}) após {fmt_duration(elapsed)}", log_file)
            log_print(f"      Última linha: {last_line[:200]}", log_file)
            return False

    except KeyboardInterrupt:
        log_print(f"   ⚠️  INTERROMPIDO PELO USUÁRIO (Ctrl+C)", log_file)
        if proc.poll() is None:
            proc.terminate()
        raise
    except Exception as e:
        log_print(f"   ❌ ERRO PYTHON: {e}", log_file)
        return False


# ════════════════════════════════════════════════════════════════════
# MAIN
# ════════════════════════════════════════════════════════════════════
def main():
    root = Path(".").resolve()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = root / f"mega_formula_direto_{timestamp}.txt"

    with open(log_path, "w", encoding="utf-8") as log_file:
        log_print("", log_file)
        log_print("═" * 70, log_file)
        log_print("  🎯 EXECUTAR MEGA FÓRMULA DIRETO", log_file)
        log_print("═" * 70, log_file)
        log_print(f"  Iniciado em: {datetime.now()}", log_file)
        log_print(f"  Raiz:        {root}", log_file)
        log_print(f"  Python:      {sys.executable}", log_file)
        log_print(f"  Versão:      {sys.version.split()[0]}", log_file)
        log_print(f"  Log:         {log_path.name}", log_file)
        log_print("", log_file)

        # ═════════════════════════════════════════════
        # PASSO 1: Verificações
        # ═════════════════════════════════════════════
        ok, missing = check_prerequisites(root, log_file)
        if not ok:
            log_print("", log_file)
            log_print("❌ ABORTANDO — pré-requisitos não atendidos", log_file)
            return 1

        # ═════════════════════════════════════════════
        # PASSO 2: Loop pelos 8 scripts
        # ═════════════════════════════════════════════
        log_print("", log_file)
        log_print("═" * 70, log_file)
        log_print("  🚀 EXECUÇÃO DOS 8 SCRIPTS", log_file)
        log_print("═" * 70, log_file)

        total_start = time.time()
        results = []
        try:
            for script_rel, descricao in SCRIPTS:
                result = run_script(script_rel, descricao, root, log_file)
                results.append((descricao, result))

                # Para no primeiro erro REAL (None = pulado, não conta)
                if result is False:
                    log_print("", log_file)
                    log_print("═" * 70, log_file)
                    log_print(f"  ❌ ABORTADO — Mega Fórmula parou no primeiro erro", log_file)
                    log_print(f"  Script que falhou: {script_rel}", log_file)
                    log_print("═" * 70, log_file)
                    break
        except KeyboardInterrupt:
            log_print("", log_file)
            log_print("⚠️  EXECUÇÃO INTERROMPIDA PELO USUÁRIO", log_file)

        total_elapsed = time.time() - total_start

        # ═════════════════════════════════════════════
        # PASSO 3: Resumo final
        # ═════════════════════════════════════════════
        log_print("", log_file)
        log_print("═" * 70, log_file)
        log_print("  📊 RESUMO FINAL", log_file)
        log_print("═" * 70, log_file)
        log_print(f"   Tempo total: {fmt_duration(total_elapsed)}", log_file)
        log_print("", log_file)
        log_print("   Status por script:", log_file)
        for desc, result in results:
            if result is True:
                icon = "✅"
                status = "OK"
            elif result is False:
                icon = "❌"
                status = "FALHOU"
            elif result is None:
                icon = "⏭️"
                status = "PULADO"
            else:
                icon = "❓"
                status = "?"
            log_print(f"   {icon} {status:<8} {desc}", log_file)

        # ═════════════════════════════════════════════
        # PASSO 4: Verificar palpites finais
        # ═════════════════════════════════════════════
        log_print("", log_file)
        log_print("═" * 70, log_file)
        log_print("  🎯 VERIFICAÇÃO DOS PALPITES FINAIS", log_file)
        log_print("═" * 70, log_file)

        palpites_path = root / "Dados_mega_formulas" / "mega_palpites_regra13.xlsx"
        if palpites_path.exists():
            size = fmt_bytes(palpites_path.stat().st_size)
            mtime = datetime.fromtimestamp(palpites_path.stat().st_mtime).strftime('%Y-%m-%d %H:%M:%S')
            log_print(f"   ✅ ARQUIVO GERADO!", log_file)
            log_print(f"      Path: {palpites_path}", log_file)
            log_print(f"      Tamanho: {size}", log_file)
            log_print(f"      Modificado: {mtime}", log_file)

            # Tenta ler o arquivo pra mostrar resumo
            try:
                import pandas as pd
                xl = pd.ExcelFile(palpites_path)
                log_print(f"      Abas: {xl.sheet_names}", log_file)
                for sh in xl.sheet_names[:3]:
                    df = pd.read_excel(palpites_path, sheet_name=sh)
                    log_print(f"      Aba '{sh}': {df.shape}", log_file)
                    if df.shape[0] > 0:
                        log_print(f"         Colunas: {list(df.columns)[:10]}", log_file)
                        # Mostra última linha (palpite mais recente)
                        log_print(f"         Última linha:", log_file)
                        for col, val in df.iloc[-1].items():
                            log_print(f"            {col}: {val}", log_file)
            except Exception as e:
                log_print(f"      ⚠️  Erro lendo palpites: {e}", log_file)
        else:
            log_print(f"   ⚠️  Arquivo NÃO foi gerado", log_file)
            log_print(f"      Esperado em: {palpites_path}", log_file)
            log_print(f"      Provavelmente algum script da pipeline falhou.", log_file)

        log_print("", log_file)
        log_print("═" * 70, log_file)
        log_print("  ✅ EXECUÇÃO FINALIZADA", log_file)
        log_print("═" * 70, log_file)
        log_print(f"  Log salvo em: {log_path}", log_file)
        log_print("", log_file)

    print(f"\n💾 Log completo salvo em: {log_path.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
