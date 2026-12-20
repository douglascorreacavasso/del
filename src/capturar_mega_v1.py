"""
═══════════════════════════════════════════════════════════════════════
  MEGA-FÓRMULA — Capturador de Execução v1.0 (diagnóstico completo)
═══════════════════════════════════════════════════════════════════════

Adaptado do capturar_traceback_v3 do projeto arch_neural.

OBJETIVO:
  Você roda este script em vez de `python App_mega_sena_AI.py`.
  Ele abre o App, captura TUDO que aparece, e quando você fechar a GUI
  (ou der Ctrl-C), gera um arquivo .txt único com:

  • Snapshot do ambiente (CPU, RAM, GPU, Python, libs)
  • Inventário PRÉ-execução (xlsx/csv/txt em pastas-chave)
  • Output completo do App, COM truncamento inteligente nos 8 scripts
    da Mega Fórmula (primeiras 30 + últimas 30 linhas + TODOS erros)
  • Tempo de cada script disparado pelo botão "Mega Fórmula"
  • Inventário PÓS-execução (com diff: ✨NOVO, 📝MOD, ❌DEL)
  • Resumo final (gargalos, erros, arquivos gerados)

USO:
  cd D:\\PROGRAMAS\\MY_AI\\MEGA SENA\\Machine_Learning_MEGA\\Machine_Learning_2
  .\\venv_mega\\Scripts\\Activate.ps1
  python capturar_mega_v1.py

  # opções:
  python capturar_mega_v1.py --timeout 1800       # auto-fecha em 30 min
  python capturar_mega_v1.py --no-truncate        # mantém TUDO (cuidado: arquivo enorme)
  python capturar_mega_v1.py --no-metrics         # sem RAM/CPU live
  python capturar_mega_v1.py --metrics-interval 10

═══════════════════════════════════════════════════════════════════════
"""
from __future__ import annotations

import argparse
import datetime
import os
import platform
import re
import subprocess
import sys
import threading
import time
import traceback
from collections import deque
from pathlib import Path

VERSION = "v1.0"

# Script principal a executar (a GUI da Mega).
APP_SCRIPT = "App_mega_sena_AI.py"

# Pastas que vamos inventariar antes/depois pra ver o que foi gerado.
INVENTORY_DIRS = [
    "formula_mops",
    "dados_processados",
    "dados_sena",
    "dados_lua",
    "saida",
    "modelos_treinados",
    "logs",
    "chutes",
    "indicadores",
]
INVENTORY_EXTS = {".xlsx", ".csv", ".txt", ".json", ".pkl", ".joblib"}

# Logs do App pra dar tail em paralelo.
LOG_DIR = Path("logs")

# Os 8 scripts da Mega Fórmula. Quando uma linha da saída do App contiver
# o nome de um deles, marcamos o início. Linha "✅ ... finalizado" ou rc!=0
# marca o fim — assim sabemos quem demorou quanto.
MEGA_SCRIPTS = [
    "Machine_learning_debug_Mega_formula_0.py",
    "Machine_learning_debug_Mega_formula_1Coleta_Valor_lua_signo.py",
    "Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC12.py",
    "Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC34.py",
    "Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC567.py",
    "Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC89.py",
    "Machine_learning_debug_Mega_formula_3_Regra13_Palpites.py",
    "Machine_learning_debug_Mega_formula_ORIGINAL.py",
]

# Padrões pra detectar erros e marcar visualmente.
# Ordem IMPORTA: primeiro match vence. Específicos antes dos genéricos.
ERROR_PATTERNS = [
    (re.compile(r"\bTraceback\b", re.IGNORECASE),                 "💥 TRACEBACK"),
    (re.compile(r"\bSEGV\b|\bSegmentation fault\b", re.IGNORECASE), "💥 SEGFAULT"),
    (re.compile(r"\bMemoryError\b"),                              "💾 OOM"),
    (re.compile(r"\bCRITICAL\b"),                                 "💀 CRITICAL"),
    (re.compile(r"\bFileNotFoundError\b"),                        "📁 FILE404"),
    (re.compile(r"\bPermissionError\b"),                          "🔒 PERM"),
    (re.compile(r"\bERROR\b\s*[:\-]"),                            "✗ ERROR"),
    (re.compile(r"\bException\b.*:"),                             "✗ EXCEPTION"),
    (re.compile(r"\bAttributeError\b|\bTypeError\b|\bKeyError\b|"
                r"\bImportError\b|\bModuleNotFoundError\b|"
                r"\bNameError\b|\bValueError\b|\bIndexError\b"),  "✗ PYERR"),
    (re.compile(r"❌"),                                            "✗ ERROR"),
    (re.compile(r"\b(?:WARN|WARNING)\b\s*[:\-]"),                 "⚠ WARN"),
    (re.compile(r"\bWARNING\s+[A-Za-zÀ-ÿ]"),                      "⚠ WARN"),
    (re.compile(r"⚠️|⚠"),                                          "⚠ WARN"),
]

# Marcadores de patches já aplicados no projeto Mega.
PATCH_MARKERS = {
    "PATCH 9 - Mega Fórmula": ("App_mega_sena_AI.py", "_run_mega_formula"),
    "PATCH BLOC34 - path AI LIVROS": (
        "formula_mops/Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC34.py",
        "# FIX: era path absoluto",
    ),
}

BOOT_READY_SIGNALS = [
    "App pronto",
    "Mega Sena AI",
    "Iniciar Coleta",
    "tk.mainloop",
]

# Quantas linhas guardar no início e no fim de cada script da Mega Fórmula
# (truncamento inteligente — só ativa se --truncate, que é o default).
HEAD_LINES = 30
TAIL_LINES = 30


# ════════════════════════════════════════════════════════════════════
# Coletores de informação
# ════════════════════════════════════════════════════════════════════

def gather_system_info() -> dict:
    """Snapshot do hardware e ambiente."""
    info = {}
    info["timestamp"]      = datetime.datetime.now().isoformat()
    info["platform"]       = platform.platform()
    info["python_version"] = sys.version.split()[0]
    info["python_path"]    = sys.executable
    info["cwd"]            = str(Path.cwd())

    # venv detection
    venv = os.environ.get("VIRTUAL_ENV", "")
    info["venv"] = venv if venv else "(sem venv ativo)"

    try:
        import psutil
        info["cpu_count"]      = psutil.cpu_count(logical=True)
        info["cpu_count_phys"] = psutil.cpu_count(logical=False)
        try:
            freq = psutil.cpu_freq()
            info["cpu_freq_mhz"] = round(freq.current) if freq else "?"
        except Exception:
            info["cpu_freq_mhz"] = "?"
        vm = psutil.virtual_memory()
        info["ram_total_gb"]   = round(vm.total / (1024**3), 2)
        info["ram_avail_gb"]   = round(vm.available / (1024**3), 2)
        info["ram_used_pct"]   = vm.percent
        try:
            disk_path = str(Path.cwd().drive or Path.cwd())
            disk = psutil.disk_usage(disk_path)
            info["disk_free_gb"] = round(disk.free / (1024**3), 2)
        except Exception:
            info["disk_free_gb"] = "?"
    except ImportError:
        info["psutil"] = "NÃO INSTALADO (pip install psutil)"

    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,memory.free,utilization.gpu",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=3,
        )
        if out.returncode == 0 and out.stdout.strip():
            info["gpu"] = out.stdout.strip().replace("\n", " | ")
    except (FileNotFoundError, subprocess.TimeoutExpired):
        info["gpu"] = "sem nvidia-smi"

    libs = {}
    for mod in ("numpy", "pandas", "openpyxl", "xlrd", "scipy", "sklearn",
                "tensorflow", "torch", "matplotlib", "seaborn",
                "joblib", "psutil", "tkinter"):
        try:
            m = __import__(mod)
            libs[mod] = getattr(m, "__version__", "?")
        except ImportError:
            pass
    info["libs"] = libs
    return info


def detect_patches() -> dict:
    """Detecta quais patches estão aplicados nos arquivos do projeto."""
    result = {}
    for name, (path_str, marker) in PATCH_MARKERS.items():
        target = Path(path_str)
        if not target.exists():
            result[name] = f"❌ ARQUIVO AUSENTE ({path_str})"
            continue
        try:
            content = target.read_text(encoding="utf-8", errors="replace")
            if marker in content:
                result[name] = "✅ PRESENTE"
            else:
                result[name] = f"❌ MARCADOR AUSENTE ('{marker}')"
        except Exception as e:
            result[name] = f"⚠ erro lendo {path_str}: {e}"
    return result


def inventory_files(label: str) -> dict:
    """Lista arquivos .xlsx/.csv/.txt/.json em pastas-chave."""
    result = {}
    for d in INVENTORY_DIRS:
        p = Path(d)
        if not p.exists():
            continue
        files = {}
        for f in p.rglob("*"):
            if f.is_file() and f.suffix.lower() in INVENTORY_EXTS:
                try:
                    stat = f.stat()
                    files[str(f)] = {
                        "size": stat.st_size,
                        "mtime": stat.st_mtime,
                    }
                except OSError:
                    pass
        if files:
            result[d] = files
    return result


def diff_inventories(before: dict, after: dict) -> list[str]:
    """Compara dois inventários e devolve linhas legíveis."""
    lines = []
    all_dirs = sorted(set(before.keys()) | set(after.keys()))
    for d in all_dirs:
        b = before.get(d, {})
        a = after.get(d, {})
        novos     = sorted(set(a.keys()) - set(b.keys()))
        removidos = sorted(set(b.keys()) - set(a.keys()))
        modificados = []
        for k in sorted(set(a.keys()) & set(b.keys())):
            if a[k]["mtime"] != b[k]["mtime"] or a[k]["size"] != b[k]["size"]:
                modificados.append(k)
        if not (novos or removidos or modificados):
            continue
        lines.append(f"\n  📂 {d}/")
        for k in novos:
            sz = a[k]["size"]
            lines.append(f"    ✨ NOVO       {k}  ({_fmt_size(sz)})")
        for k in modificados:
            sz_b, sz_a = b[k]["size"], a[k]["size"]
            delta = sz_a - sz_b
            sign = "+" if delta >= 0 else ""
            lines.append(
                f"    📝 MODIFIC.   {k}  ({_fmt_size(sz_b)} → "
                f"{_fmt_size(sz_a)}, {sign}{_fmt_size(delta)})"
            )
        for k in removidos:
            lines.append(f"    ❌ REMOVIDO   {k}")
    return lines


def _fmt_size(b: int) -> str:
    sign = "-" if b < 0 else ""
    b = abs(b)
    if b < 1024: return f"{sign}{b}B"
    if b < 1024**2: return f"{sign}{b/1024:.1f}KB"
    if b < 1024**3: return f"{sign}{b/(1024**2):.1f}MB"
    return f"{sign}{b/(1024**3):.2f}GB"


# ════════════════════════════════════════════════════════════════════
# Truncamento inteligente — head + tail por script
# ════════════════════════════════════════════════════════════════════

class ScriptTruncator:
    """
    Detecta quando um dos 8 scripts da Mega Fórmula começa a rodar
    e mantém só HEAD primeiras linhas + TAIL últimas linhas + TODAS
    as linhas que casam com ERROR_PATTERNS. Resto vai pra "skipped".

    Quando NÃO está em script (ex: linhas da GUI), passa tudo direto.
    """

    def __init__(self, write_fn, head=HEAD_LINES, tail=TAIL_LINES, enabled=True):
        self.write_fn = write_fn
        self.head = head
        self.tail = tail
        self.enabled = enabled

        self.in_script: str | None = None
        self.head_count = 0
        self.tail_buf: deque[str] = deque(maxlen=tail)
        self.skipped = 0
        self.script_start_time: float | None = None
        self.script_lines: int = 0
        self.timings: list[tuple[str, float, int]] = []  # (script, elapsed, n_linhas)

    def _detect_script_start(self, line: str) -> str | None:
        """Verifica se a linha indica início de um dos 8 scripts."""
        for s in MEGA_SCRIPTS:
            # nome completo OU sem extensão OU só BLOCxx
            base = s.replace(".py", "")
            if s in line or base in line:
                return s
        # Marcadores típicos de subprocess.run
        m = re.search(r"(?:Executando|Running|Iniciando|>>>)\s+([\w_]+\.py)", line)
        if m and any(s in m.group(1) or m.group(1) in s for s in MEGA_SCRIPTS):
            return m.group(1)
        return None

    def _detect_script_end(self, line: str) -> bool:
        """Heurística: linha contém ✅ + finalizado/concluído/done, ou rc=N."""
        if re.search(r"(✅|finalizado|concluído|concluido|done|terminado)", line, re.I):
            return True
        if re.search(r"(?:return\s*code|rc)\s*[=:]\s*\d+", line, re.I):
            return True
        return False

    def _has_error(self, line: str) -> bool:
        for pat, _ in ERROR_PATTERNS:
            if pat.search(line):
                return True
        return False

    def feed(self, line: str, marker: str):
        """Recebe uma linha já classificada. Decide se escreve ou trunca."""
        if not self.enabled:
            self.write_fn(f"{marker}{line.rstrip()}" if marker else line.rstrip())
            return

        # Detecta novo script começando.
        new_script = self._detect_script_start(line)
        if new_script and new_script != self.in_script:
            # Fecha script anterior se aberto.
            if self.in_script is not None:
                self._close_current_script()
            # Abre novo.
            self.in_script = new_script
            self.head_count = 0
            self.tail_buf.clear()
            self.skipped = 0
            self.script_start_time = time.time()
            self.script_lines = 0
            self.write_fn("")
            self.write_fn("┌" + "─" * 69)
            self.write_fn(f"│ ▶ INICIANDO SCRIPT: {new_script}")
            self.write_fn("└" + "─" * 69)

        # Se NÃO está em script, escreve direto (linhas da GUI, etc.)
        if self.in_script is None:
            self.write_fn(f"{marker}{line.rstrip()}" if marker else line.rstrip())
            return

        # Está em script: aplicar truncamento.
        self.script_lines += 1
        is_err = self._has_error(line)

        # Sempre escreve erros, com marcador.
        if is_err:
            self.write_fn(f"{marker}{line.rstrip()}" if marker else line.rstrip())
        # Head: primeiras N linhas
        elif self.head_count < self.head:
            self.write_fn(f"{marker}{line.rstrip()}" if marker else line.rstrip())
            self.head_count += 1
            if self.head_count == self.head:
                self.write_fn(f"   ... (truncando, mantendo só erros + últimas {self.tail} linhas) ...")
        else:
            # Tail buffer: guarda últimas N (rola conforme vai vindo).
            self.tail_buf.append(f"{marker}{line.rstrip()}" if marker else line.rstrip())
            self.skipped += 1

        # Detecta fim do script.
        if self._detect_script_end(line):
            self._close_current_script()

    def _close_current_script(self):
        if self.in_script is None:
            return
        # Despeja tail buffer.
        if self.tail_buf:
            for l in self.tail_buf:
                self.write_fn(l)
        elapsed = time.time() - (self.script_start_time or time.time())
        self.timings.append((self.in_script, elapsed, self.script_lines))
        self.write_fn("┌" + "─" * 69)
        self.write_fn(
            f"│ ◀ FIM SCRIPT: {self.in_script}  "
            f"({elapsed:.1f}s, {self.script_lines} linhas, "
            f"{self.skipped} omitidas)"
        )
        self.write_fn("└" + "─" * 69)
        self.write_fn("")
        self.in_script = None
        self.tail_buf.clear()

    def flush(self):
        """Chama no fim, caso o último script não tenha sido fechado."""
        if self.in_script is not None:
            self._close_current_script()


# ════════════════════════════════════════════════════════════════════
# Monitor de processo (RAM/CPU live)
# ════════════════════════════════════════════════════════════════════

class ProcessMonitor(threading.Thread):
    def __init__(self, pid, write_fn, interval=15):
        super().__init__(daemon=True)
        self.pid = pid
        self.write_fn = write_fn
        self.interval = interval
        self._stop = threading.Event()
        self.peak_rss_mb = 0.0
        self.samples = []

    def stop(self):
        self._stop.set()

    def run(self):
        try:
            import psutil
            proc = psutil.Process(self.pid)
        except (ImportError, Exception):
            return
        while not self._stop.is_set():
            try:
                rss = proc.memory_info().rss / (1024**2)
                cpu = proc.cpu_percent(interval=0.5)
                if rss > self.peak_rss_mb:
                    self.peak_rss_mb = rss
                self.samples.append((time.time(), rss, cpu))
                self.write_fn(
                    f"  [METRICS] RAM={rss:.1f}MB  CPU={cpu:.0f}%  "
                    f"(pico_RAM={self.peak_rss_mb:.1f}MB)"
                )
            except Exception:
                break
            self._stop.wait(self.interval)


# ════════════════════════════════════════════════════════════════════
# Tail dos logs do App (paralelo)
# ════════════════════════════════════════════════════════════════════

class LogTailer(threading.Thread):
    def __init__(self, log_dir: Path, write_fn):
        super().__init__(daemon=True)
        self.log_dir = log_dir
        self.write_fn = write_fn
        self._stop = threading.Event()
        self._positions: dict[Path, int] = {}

    def stop(self):
        self._stop.set()

    def run(self):
        if not self.log_dir.exists():
            return
        # Posicionar no fim de cada arquivo existente no início.
        for f in self.log_dir.glob("*.log"):
            try:
                self._positions[f] = f.stat().st_size
            except OSError:
                pass

        while not self._stop.is_set():
            try:
                for f in self.log_dir.glob("*.log"):
                    try:
                        size = f.stat().st_size
                    except OSError:
                        continue
                    pos = self._positions.get(f, 0)
                    if size > pos:
                        try:
                            with open(f, "r", encoding="utf-8", errors="replace") as fh:
                                fh.seek(pos)
                                new = fh.read()
                            for line in new.splitlines():
                                if line.strip():
                                    self.write_fn(f"  [LOG:{f.name}] {line}")
                            self._positions[f] = size
                        except OSError:
                            pass
            except Exception:
                pass
            self._stop.wait(2.0)


# ════════════════════════════════════════════════════════════════════
# Renderização do resumo final
# ════════════════════════════════════════════════════════════════════

def render_summary(stats, env_info, patches, inv_diff_lines,
                   monitor, truncator) -> str:
    out = []
    out.append("\n" + "═" * 70)
    out.append("  RESUMO FINAL")
    out.append("═" * 70)

    out.append(f"\n  Tempo total      : {stats['elapsed']:.1f}s")
    out.append(f"  Linhas saída     : {stats['n_linhas']}")
    out.append(f"  ⚠ Warnings       : {stats['n_warn']}")
    out.append(f"  ✗ Errors         : {stats['n_err']}")
    out.append(f"  💥 Tracebacks    : {stats['n_trace']}")
    out.append(f"  Return code      : {stats['rc']}")
    if stats.get("boot_time"):
        out.append(f"  🟢 Boot do App   : {stats['boot_time']:.1f}s")
    if monitor and monitor.peak_rss_mb:
        out.append(f"  📈 Pico de RAM   : {monitor.peak_rss_mb:.1f}MB")

    if truncator and truncator.timings:
        out.append("\n  ⏱ TEMPO DE CADA SCRIPT DA MEGA FÓRMULA:")
        for s, t, n in truncator.timings:
            short = s.replace("Machine_learning_debug_Mega_formula_", "")
            mark = " 🐢" if t > 60 else ""
            out.append(f"    • {short:55s}  {t:7.1f}s  ({n} linhas){mark}")

    if inv_diff_lines:
        out.append("\n  📁 ARQUIVOS GERADOS / MODIFICADOS:")
        out.extend(inv_diff_lines)
    else:
        out.append("\n  📁 NENHUM ARQUIVO GERADO/MODIFICADO em pastas monitoradas.")

    if stats.get("error_lines"):
        out.append(f"\n  💥 PRIMEIROS ERROS (até 30):")
        for l in stats["error_lines"][:30]:
            out.append(f"    {l}")

    out.append("\n" + "═" * 70)
    return "\n".join(out)


# ════════════════════════════════════════════════════════════════════
# Main
# ════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(description="Capturador Mega Fórmula v1.0")
    parser.add_argument("--script", default=APP_SCRIPT, help=f"script a rodar (default: {APP_SCRIPT})")
    parser.add_argument("--timeout", type=int, default=0, help="timeout em segundos (0 = sem)")
    parser.add_argument("--max-lines", type=int, default=0, help="máximo de linhas (0 = sem)")
    parser.add_argument("--no-truncate", action="store_true", help="NÃO trunca (cuidado: arquivo gigante)")
    parser.add_argument("--no-system-logs", action="store_true", help="sem tail de logs/")
    parser.add_argument("--no-metrics", action="store_true", help="sem RAM/CPU live")
    parser.add_argument("--metrics-interval", type=int, default=15, help="intervalo do monitor (s)")
    parser.add_argument("--out-dir", default=".", help="onde salvar o .txt de saída")
    args = parser.parse_args()

    script = args.script
    if not Path(script).exists():
        print(f"❌ ERRO: {script} não existe em {Path.cwd()}")
        return 2

    # Nome do arquivo de saída.
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = Path(args.out_dir) / f"mega_run_{ts}.txt"
    f_out = open(out_path, "w", encoding="utf-8", buffering=1)

    def write_line(s: str = ""):
        f_out.write(s + "\n")
        # Espelha no terminal pra você ver ao vivo.
        try:
            print(s)
        except UnicodeEncodeError:
            print(s.encode("ascii", "replace").decode())

    # Cabeçalho
    write_line("═" * 70)
    write_line(f"  CAPTURADOR MEGA-FÓRMULA {VERSION}")
    write_line(f"  Iniciado em: {datetime.datetime.now().isoformat(timespec='seconds')}")
    write_line(f"  Script:      {script}")
    write_line(f"  Saída:       {out_path}")
    write_line("═" * 70)

    # AMBIENTE
    write_line("\n┌── AMBIENTE " + "─" * 57)
    env_info = gather_system_info()
    for k in ("timestamp", "platform", "python_version", "python_path",
              "venv", "cwd", "cpu_count", "cpu_count_phys", "cpu_freq_mhz",
              "ram_total_gb", "ram_avail_gb", "ram_used_pct",
              "disk_free_gb", "gpu"):
        if k in env_info:
            write_line(f"│ {k:18s}: {env_info[k]}")
    libs = env_info.get("libs", {})
    if libs:
        write_line(f"│ libs              : "
                   f"{', '.join(f'{k}={v}' for k,v in libs.items())}")
    write_line("└" + "─" * 69)

    # PATCHES
    write_line("\n┌── PATCHES DETECTADOS " + "─" * 47)
    patches = detect_patches()
    for k, v in patches.items():
        write_line(f"│ {k:35s}: {v}")
    write_line("└" + "─" * 69)

    # INVENTÁRIO PRÉ
    write_line("\n┌── INVENTÁRIO PRÉ-EXECUÇÃO " + "─" * 42)
    inv_before = inventory_files("antes")
    total_files = sum(len(v) for v in inv_before.values())
    write_line(f"│ Total de arquivos monitorados: {total_files}")
    for d, files in sorted(inv_before.items()):
        write_line(f"│ {d}/  ({len(files)} arquivos)")
    write_line("└" + "─" * 69)
    write_line("")

    write_line(">" * 30 + " EXECUÇÃO " + "<" * 30 + "\n")
    write_line(f"[CAPTURADOR] Abrindo a GUI. Quando ela aparecer:")
    write_line(f"[CAPTURADOR]   1. Clica no botão 'Mega Fórmula'")
    write_line(f"[CAPTURADOR]   2. Acompanha a saída aqui no terminal")
    write_line(f"[CAPTURADOR]   3. Quando terminar, FECHA a janela do App")
    write_line(f"[CAPTURADOR]   4. (ou Ctrl-C aqui no terminal a qualquer momento)")
    write_line("")

    stats = {
        "n_linhas":   0,
        "n_warn":     0,
        "n_err":      0,
        "n_trace":    0,
        "rc":         -1,
        "elapsed":    0,
        "boot_time":  None,
        "error_lines": [],
    }

    truncator = ScriptTruncator(
        write_fn=write_line,
        enabled=not args.no_truncate,
    )

    def classify(line: str) -> str:
        for pat, label in ERROR_PATTERNS:
            if pat.search(line):
                if "WARN" in label:
                    stats["n_warn"] += 1
                elif "TRACEBACK" in label:
                    stats["n_trace"] += 1
                    stats["error_lines"].append(line.rstrip())
                else:
                    stats["n_err"] += 1
                    if len(stats["error_lines"]) < 50:
                        stats["error_lines"].append(line.rstrip())
                return f"  [{label}]  "
        return ""

    monitor: ProcessMonitor | None = None
    tailer:  LogTailer | None = None
    t_inicio = time.time()
    rc = -1
    proc = None

    try:
        env = os.environ.copy()
        env["PYTHONUNBUFFERED"]   = "1"
        env["PYTHONIOENCODING"]   = "utf-8"
        env["PYTHONFAULTHANDLER"] = "1"

        proc = subprocess.Popen(
            [sys.executable, "-u", script],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            env=env,
        )

        write_line(f"[CAPTURADOR] Processo iniciado (pid={proc.pid})\n")

        if not args.no_metrics:
            monitor = ProcessMonitor(proc.pid, write_line, args.metrics_interval)
            monitor.start()

        if not args.no_system_logs:
            tailer = LogTailer(LOG_DIR, write_line)
            tailer.start()

        try:
            for line in iter(proc.stdout.readline, ""):
                if not line:
                    break

                stats["n_linhas"] += 1

                if stats["boot_time"] is None:
                    if any(sig in line for sig in BOOT_READY_SIGNALS):
                        stats["boot_time"] = time.time() - t_inicio
                        write_line(
                            f"[CAPTURADOR] 🟢 GUI INICIADA em "
                            f"{stats['boot_time']:.1f}s\n"
                        )

                marker = classify(line)
                truncator.feed(line, marker)

                if args.max_lines and stats["n_linhas"] >= args.max_lines:
                    write_line(
                        f"\n[CAPTURADOR] --max-lines={args.max_lines} atingido. "
                        f"Encerrando.\n"
                    )
                    proc.terminate()
                    break

                if args.timeout and (time.time() - t_inicio) > args.timeout:
                    write_line(
                        f"\n[CAPTURADOR] timeout de {args.timeout}s atingido. "
                        f"Encerrando.\n"
                    )
                    proc.terminate()
                    break

            try:
                rc = proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                write_line("[CAPTURADOR] processo não encerrou em 15s — kill\n")
                proc.kill()
                rc = proc.wait(timeout=5)

        except KeyboardInterrupt:
            write_line(f"\n[CAPTURADOR] Ctrl-C — encerrando o app.\n")
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except Exception:
                proc.kill()
            rc = -2

    except FileNotFoundError as e:
        write_line(f"\n[CAPTURADOR] ERRO: arquivo não encontrado: {e}\n")
        rc = -3
    except Exception as e:
        write_line(f"\n[CAPTURADOR] ERRO INTERNO: {e}\n")
        write_line(traceback.format_exc())
        rc = -3
    finally:
        if monitor is not None:
            monitor.stop()
            monitor.join(timeout=2)
        if tailer is not None:
            tailer.stop()
            tailer.join(timeout=2)
        truncator.flush()

    stats["elapsed"] = time.time() - t_inicio
    stats["rc"]      = rc

    write_line("")
    write_line(">" * 30 + " FIM EXECUÇÃO " + "<" * 30)

    # INVENTÁRIO PÓS
    write_line("\n┌── INVENTÁRIO PÓS-EXECUÇÃO " + "─" * 42)
    inv_after = inventory_files("depois")
    total_after = sum(len(v) for v in inv_after.values())
    write_line(f"│ Total de arquivos monitorados: {total_after}")
    write_line("└" + "─" * 69)

    inv_diff = diff_inventories(inv_before, inv_after)

    summary = render_summary(stats, env_info, patches, inv_diff, monitor, truncator)
    write_line(summary)

    f_out.close()

    sz = out_path.stat().st_size
    print()
    print("═" * 70)
    print(f"  ✅ ARQUIVO: {out_path}")
    print(f"     {stats['n_linhas']} linhas, {sz} bytes ({sz/1024:.1f} KB)")
    print(f"     ⚠ {stats['n_warn']} warnings | ✗ {stats['n_err']} errors | "
          f"💥 {stats['n_trace']} tracebacks")
    if stats.get("boot_time"):
        print(f"     🟢 GUI iniciada em {stats['boot_time']:.1f}s")
    if monitor and monitor.peak_rss_mb:
        print(f"     📈 Pico de RAM: {monitor.peak_rss_mb:.1f} MB")
    if truncator.timings:
        print(f"     ⏱ {len(truncator.timings)} scripts da Mega Fórmula executados")
    print()
    print(f"  Cole o conteúdo desse arquivo no chat.")
    print()
    return 0 if stats["rc"] == 0 else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
