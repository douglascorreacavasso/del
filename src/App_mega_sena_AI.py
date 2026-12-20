

# === [LOG_COMPLETO] BLOCO DE LOG INICIO ===
# Captura TUDO da execução em logs/execucao_app.log
# (INFO, WARNING, ERROR, DEBUG, prints, stderr, tracebacks dos subprocessos)
# Limpa o arquivo a cada execução nova do App.
# [REORG] cwd-fix — garante que o cwd seja sempre a raiz do projeto reorganizado,
# independente de como o App for invocado (clique duplo no .py, IDE, INICIAR.bat, etc).
import os as _os_reorg
import sys as _sys_reorg
_RAIZ_PROJETO = _os_reorg.path.dirname(_os_reorg.path.dirname(_os_reorg.path.abspath(__file__)))
_os_reorg.chdir(_RAIZ_PROJETO)
# adiciona src/ ao sys.path para imports relativos
_SRC_DIR = _os_reorg.path.join(_RAIZ_PROJETO, "src")
if _SRC_DIR not in _sys_reorg.path:
    _sys_reorg.path.insert(0, _SRC_DIR)

import os as _os_log
import sys as _sys_log
import logging as _logging_log
import io as _io_log
import atexit as _atexit_log

_LOG_BASE = _os_log.path.dirname(_os_log.path.abspath(__file__))
_LOG_DIR = _os_log.path.join(_LOG_BASE, "logs")
try:
    _os_log.makedirs(_LOG_DIR, exist_ok=True)
except Exception as _e:
    print(f"[LOG_COMPLETO] AVISO: nao foi possivel criar pasta logs/: {_e}")

_LOG_FILE = _os_log.path.join(_LOG_DIR, "execucao_app.log")

# Abre o arquivo em modo 'w' (sobrescreve toda execucao)
try:
    _LOG_FH = open(_LOG_FILE, "w", encoding="utf-8", buffering=1)  # line-buffered
    # Cabecalho informativo
    import datetime as _dt_log
    _LOG_FH.write(f"{'='*70}\n")
    _LOG_FH.write(f"  EXECUCAO INICIADA: {_dt_log.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    _LOG_FH.write(f"  Python: {_sys_log.version.split(chr(10))[0]}\n")
    _LOG_FH.write(f"  sys.prefix: {_sys_log.prefix}\n")
    _LOG_FH.write(f"  CWD: {_os_log.getcwd()}\n")
    _LOG_FH.write(f"{'='*70}\n\n")
    _LOG_FH.flush()
except Exception as _e:
    print(f"[LOG_COMPLETO] AVISO: nao foi possivel abrir log file: {_e}")
    _LOG_FH = None

# 1) Configura o logging Python pra mandar TUDO pro arquivo (DEBUG inclusive)
_root_logger = _logging_log.getLogger()
_root_logger.setLevel(_logging_log.DEBUG)
if _LOG_FH is not None:
    _file_handler = _logging_log.StreamHandler(_LOG_FH)
    _file_handler.setLevel(_logging_log.DEBUG)
    _file_handler.setFormatter(_logging_log.Formatter(
        '%(asctime)s - %(levelname)s - [%(name)s] %(message)s'
    ))
    _root_logger.addHandler(_file_handler)

# 2) Tee classes: duplicam stdout e stderr (terminal + arquivo)
class _TeeStream:
    def __init__(self, original, log_fh, prefix=""):
        self._original = original
        self._log_fh = log_fh
        self._prefix = prefix
        self._line_buffer = ""
    def write(self, data):
        try:
            self._original.write(data)
        except Exception:
            pass
        if self._log_fh is not None:
            try:
                # Acumula no buffer e escreve linha-a-linha (com prefixo na linha inteira)
                self._line_buffer += data
                while "\n" in self._line_buffer:
                    line, _, rest = self._line_buffer.partition("\n")
                    self._line_buffer = rest
                    if line.strip() and self._prefix:
                        self._log_fh.write(self._prefix + line + "\n")
                    else:
                        self._log_fh.write(line + "\n")
                self._log_fh.flush()
            except Exception:
                pass
    def flush(self):
        try:
            self._original.flush()
        except Exception:
            pass
        if self._log_fh is not None:
            try:
                # Se sobrou algo no buffer (linha incompleta), escreve tambem
                if self._line_buffer:
                    if self._prefix and self._line_buffer.strip():
                        self._log_fh.write(self._prefix + self._line_buffer)
                    else:
                        self._log_fh.write(self._line_buffer)
                    self._line_buffer = ""
                self._log_fh.flush()
            except Exception:
                pass
    def __getattr__(self, name):
        return getattr(self._original, name)

if _LOG_FH is not None:
    _sys_log.stdout = _TeeStream(_sys_log.stdout, _LOG_FH, prefix="")
    _sys_log.stderr = _TeeStream(_sys_log.stderr, _LOG_FH, prefix="[STDERR] ")

# 3) Captura excecoes nao tratadas
def _excepthook_log(exc_type, exc_value, exc_tb):
    import traceback as _tb_log
    msg = "".join(_tb_log.format_exception(exc_type, exc_value, exc_tb))
    if _LOG_FH is not None:
        try:
            _LOG_FH.write("\n[EXCECAO NAO TRATADA]\n")
            _LOG_FH.write(msg)
            _LOG_FH.flush()
        except Exception:
            pass
    # Mantem comportamento padrao tambem
    _sys_log.__excepthook__(exc_type, exc_value, exc_tb)

_sys_log.excepthook = _excepthook_log

# 4) Fecha o arquivo no final
def _close_log():
    if _LOG_FH is not None:
        try:
            import datetime as _dt_log_end
            _LOG_FH.write(f"\n{'='*70}\n")
            _LOG_FH.write(f"  EXECUCAO ENCERRADA: {_dt_log_end.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            _LOG_FH.write(f"{'='*70}\n")
            _LOG_FH.flush()
            _LOG_FH.close()
        except Exception:
            pass

_atexit_log.register(_close_log)

print(f"[LOG_COMPLETO] Log desta execucao em: {_LOG_FILE}")
# === [LOG_COMPLETO] BLOCO DE LOG FIM ===


# === [SUBPROC_STREAMING] HELPER INICIO ===
import subprocess as _subproc_streaming_subprocess
import sys as _subproc_streaming_sys
import threading as _subproc_streaming_threading

def _run_subprocess_streaming(cmd, check=True, env=None, cwd=None,
                              prefix_stdout="", prefix_stderr="[SUBPROC-ERR] "):
    """
    Roda um subprocesso e imprime stdout/stderr linha-a-linha em tempo real.
    Como sys.stdout/sys.stderr foram interceptados pelo Tee do bloco
    [LOG_COMPLETO], cada print() aqui vai pro terminal E pro arquivo de log.

    Mantem comportamento de subprocess.run(check=True): se returncode != 0,
    levanta CalledProcessError.

    Args:
        cmd: lista de comandos (ex: [sys.executable, "script.py"])
        check: se True, levanta erro em returncode != 0
        env: dict de variaveis de ambiente (opcional)
        cwd: diretorio de trabalho (opcional)
        prefix_stdout: string prepended em cada linha do stdout
        prefix_stderr: string prepended em cada linha do stderr

    Returns:
        objeto com .returncode, .stdout (string concat), .stderr (string concat)
        compativel com subprocess.run()
    """
    # Forca encoding UTF-8 no subprocesso filho
    _env = dict(env) if env is not None else dict(_subproc_streaming_sys.modules['os'].environ)
    _env.setdefault('PYTHONIOENCODING', 'utf-8')
    _env.setdefault('PYTHONUNBUFFERED', '1')  # forca flush imediato no filho

    proc = _subproc_streaming_subprocess.Popen(
        cmd,
        stdout=_subproc_streaming_subprocess.PIPE,
        stderr=_subproc_streaming_subprocess.PIPE,
        text=True,
        encoding='utf-8',
        errors='replace',
        bufsize=1,  # line-buffered
        env=_env,
        cwd=cwd,
    )

    stdout_lines = []
    stderr_lines = []

    def _reader(stream, prefix, accum):
        try:
            for line in iter(stream.readline, ''):
                if not line:
                    break
                # Remove o \n no fim pra controlar via print
                line_clean = line.rstrip('\r\n')
                accum.append(line_clean)
                # Imprime imediatamente — vai pro Tee do log e pro terminal
                if prefix:
                    print(prefix + line_clean)
                else:
                    print(line_clean)
        except Exception as e:
            print(f"[SUBPROC_STREAMING] erro lendo stream: {e}")
        finally:
            try:
                stream.close()
            except Exception:
                pass

    t_out = _subproc_streaming_threading.Thread(
        target=_reader, args=(proc.stdout, prefix_stdout, stdout_lines), daemon=True
    )
    t_err = _subproc_streaming_threading.Thread(
        target=_reader, args=(proc.stderr, prefix_stderr, stderr_lines), daemon=True
    )
    t_out.start()
    t_err.start()

    proc.wait()
    t_out.join(timeout=5)
    t_err.join(timeout=5)

    # Resultado compativel com subprocess.run
    class _StreamingResult:
        def __init__(self, returncode, stdout, stderr, args):
            self.returncode = returncode
            self.stdout = stdout
            self.stderr = stderr
            self.args = args
        def check_returncode(self):
            if self.returncode != 0:
                raise _subproc_streaming_subprocess.CalledProcessError(
                    self.returncode, self.args, self.stdout, self.stderr
                )

    result = _StreamingResult(
        proc.returncode,
        "\n".join(stdout_lines),
        "\n".join(stderr_lines),
        cmd,
    )

    if check and proc.returncode != 0:
        raise _subproc_streaming_subprocess.CalledProcessError(
            proc.returncode, cmd, result.stdout, result.stderr
        )

    return result
# === [SUBPROC_STREAMING] HELPER FIM ===



# App_mega_sena_AI.py

# === [REORG] sys.path bootstrap (gerado por corrigir_imports.py) ===
# Estes paths permitem que "from Machine_Learning_X import Y" continue funcionando
# após a reorganização que moveu os arquivos para subpastas.
import sys as _sys_reorg
import os as _os_reorg
_REORG_BASE = _os_reorg.path.dirname(_os_reorg.path.abspath(__file__))
for _p in [
    "core",
    "laboratorio",
    "lab",
    "indicadores",
    "chutes",
    "regras",
    "formula_mops",
    "ml/analise",
    "ml/modelos",
    "ml/hipoteses",
    "ml/preprocess",
    "ml/relatorios",
]:
    _full = _os_reorg.path.join(_REORG_BASE, _p)
    if _os_reorg.path.isdir(_full) and _full not in _sys_reorg.path:
        _sys_reorg.path.insert(0, _full)
del _sys_reorg, _os_reorg, _REORG_BASE
# === [REORG] fim do bloco sys.path bootstrap ===

import requests
from bs4 import BeautifulSoup
import re
import pandas as pd
import time
import os
from datetime import datetime
import numpy as np
import logging
import tkinter as tk
from tkinter import scrolledtext, messagebox, ttk
import threading
import webbrowser
import subprocess
import sys
import importlib.util # Para verificar a existência de módulos


from Machine_Learning_analise_estrutural_superGrid import carregar_dados, analisar_conectividade_grid  # etc...

try:
    import Machine_Learning_analise_estrutural_avancada_metafisica as analise_metafisica
except ImportError:
    analise_metafisica = None
    logging.warning("❌ Módulo 'Machine_Learning_analise_estrutural_avancada_metafisica' não foi encontrado.")

# Adicione os imports dos arquivos filhos aqui
try:
    from animation_window import AnimationWindow
except ImportError:
    AnimationWindow = None
    logging.warning("Módulo animation_window.py não encontrado. Botão de animação desabilitado.")

try:
    from laboratorio_esoterico import EsotericLabApp
except ImportError:
    EsotericLabApp = None
    logging.warning("Módulo laboratorio_esoterico.py não encontrado. Botão do laboratório desabilitado.")


# --- Configuração de Logging ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s: %(message)s')

# --- Definições de Constantes ---
# [ESPELHO] corrige o bug dos DOIS historicos (dados_sena real vs
# pre_processados/dados_brutos): espelha no startup — o maior concurso vence.
try:
    import subprocess as _sp, sys as _sys
    _raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _sp.run([_sys.executable, os.path.join(_raiz, "src", "sincronizar_pastas_espelho.py")],
            timeout=180, cwd=_raiz)
except Exception as _e:
    print(f"[espelho-startup] {_e}")

EXCEL_HISTORICO_FILE = os.path.join('dados_sena', 'historico_mega_sena.xlsx')
EXCEL_SAIDA_TRATADA_FILE = os.path.join('dados_sena', 'saida_tratada.xlsx') # Novo: Caminho para saida_tratada.xlsx
URL_LISTA_RESULTADOS = "https://asloterias.com.br/lista-de-resultados-da-mega-sena"
URL_BASE_CONCURSO = "https://asloterias.com.br/resultado-mega-sena-"

# Garante que a pasta 'dados_sena' exista
os.makedirs(os.path.dirname(EXCEL_HISTORICO_FILE), exist_ok=True)
os.makedirs('dados_processados', exist_ok=True) # Pasta para dados processados por ML
os.makedirs('modelos_sequenciais', exist_ok=True) # Pasta para modelos de ML (ex: LSTM)
os.makedirs('relatorios_analise', exist_ok=True) # Pasta para os relatórios gerados pelos scripts de análise
os.makedirs('dados_lua', exist_ok=True) # Pasta para o arquivo de dados lunares

# --- Funções Auxiliares para Cálculos (mantidas) ---
def is_prime(n):
    """Verifica se um número é primo."""
    if n < 2:
        return False
    for i in range(2, int(n**0.5) + 1):
        if n % i == 0:
            return False
    return True

def extrair_numeros_str(numeros_str):
    """Extrai uma lista de inteiros de uma string de números separados por vírgula."""
    if pd.isna(numeros_str) or not isinstance(numeros_str, str):
        return []
    return [int(n.strip()) for n in numeros_str.split(',') if n.strip().isdigit()]

def calcular_amplitude_dezenas(numeros_sorteados):
    """Calcula a amplitude dos números sorteados."""
    if not numeros_sorteados:
        return np.nan
    return max(numeros_sorteados) - min(numeros_sorteados)

def calcular_maior_salto_numerico(numeros_sorteados):
    """Calcula o maior salto numérico entre dezenas consecutivas."""
    if len(numeros_sorteados) < 2:
        return np.nan
    numeros_ordenados = sorted(numeros_sorteados)
    saltos = [numeros_ordenados[i+1] - numeros_ordenados[i] for i in range(len(numeros_ordenados)-1)]
    return max(saltos) if saltos else np.nan

def calcular_menor_salto_numerico(numeros_sorteados):
    """Calcula o menor salto numérico entre dezenas consecutivas."""
    if len(numeros_sorteados) < 2:
        return np.nan
    numeros_ordenados = sorted(numeros_sorteados)
    saltos = [numeros_ordenados[i+1] - numeros_ordenados[i] for i in range(len(numeros_ordenados)-1)]
    return min(saltos) if saltos else np.nan

def calcular_qtd_dezenas_vizinhos(numeros_sorteados):
    """Conta quantos pares de números vizinhos (diferença de 1) existem."""
    if len(numeros_sorteados) < 2:
        return 0
    numeros_ordenados = sorted(numeros_sorteados)
    count = 0
    for i in range(len(numeros_ordenados) - 1):
        if numeros_ordenados[i+1] - numeros_ordenados[i] == 1:
            count += 1
    return count

def calcular_maior_sequencia_consecutiva(numeros_sorteados):
    """Calcula a maior sequência de números consecutivos."""
    if not numeros_sorteados:
        return 0
    numeros_ordenados = sorted(list(set(numeros_sorteados)))
    if len(numeros_ordenados) < 2:
        return 1 if numeros_ordenados else 0

    max_seq = 0
    current_seq = 1
    for i in range(len(numeros_ordenados) - 1):
        if numeros_ordenados[i+1] - numeros_ordenados[i] == 1:
            current_seq += 1
        else:
            max_seq = max(max_seq, current_seq)
            current_seq = 1
    max_seq = max(max_seq, current_seq)
    return max_seq

def calcular_soma_digitos_dezenas(numeros_sorteados):
    """Calcula a soma dos dígitos de todas as dezenas sorteadas."""
    if not numeros_sorteados:
        return np.nan
    total_soma = 0
    for num in numeros_sorteados:
        total_soma += sum(int(digit) for digit in str(num))
    return total_soma

def calcular_qtd_terminacoes_repetidas(numeros_sorteados):
    """Conta quantas terminações (dígitos finais) se repetem."""
    if not numeros_sorteados:
        return 0
    terminacoes = [num % 10 for num in numeros_sorteados]
    freq = {}
    for t in terminacoes:
        freq[t] = freq.get(t, 0) + 1
    
    repetidas = 0
    for count in freq.values():
        if count > 1:
            repetidas += 1
    return repetidas

def calcular_qtd_numeros_primeira_linha(numeros_sorteados):
    """Conta números entre 1 e 10."""
    if not numeros_sorteados:
        return 0
    return sum(1 for num in numeros_sorteados if 1 <= num <= 10)

def calcular_qtd_numeros_ultima_linha(numeros_sorteados):
    """Conta números entre 51 e 60."""
    if not numeros_sorteados:
        return 0
    return sum(1 for num in numeros_sorteados if 51 <= num <= 60)

def calcular_proporcao_par_impar(qtd_pares, qtd_impares):
    """Calcula a proporção Par/Ímpar."""
    if qtd_impares == 0:
        return qtd_pares / 1
    return qtd_pares / qtd_impares

def calcular_indicador_padrao(desvio_padrao, soma_numeros, qtd_primos):
    """
    Calcula o Indicador_Padrao conforme a lógica Excel fornecida.
    J2: Desvio Padrão
    K2: Soma dos Números
    F2: Números Primos
    """
    if desvio_padrao < 15 and soma_numeros > 200:
        return "🔥▼"
    if qtd_primos is not None and soma_numeros is not None:
        if qtd_primos + soma_numeros > 4:
            return "↑"
    return ""

# --- Função de Coleta de Dados do Concurso Individual (mantida e aprimorada com logging) ---
def coletar_dados_concurso(url, concurso_numero, app_instance=None):
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'}
    dados_concurso = {
        'Concurso': concurso_numero,
        'Data Sorteio': 'N/A',
        'Fonte_URL': url,
        'Erro': 'Nenhum',
        'Números Sorteados': 'N/A',
        'Números Pares': 'N/A',
        'Números Ímpares': 'N/A',
        'Números Primos': 'N/A',
        'Repetidos no Concurso Anterior': 'N/A',
        'Soma dos Números': 'N/A',
        'Média Aritmética': 'N/A',
        'Desvio Padrão': 'N/A',
        'Múltiplos de 3': 'N/A',
        'Números de Fibonacci': 'N/A',
        'Números Triangulares': 'N/A',
        'Números na Moldura': 'N/A',
        'Números no Centro': 0, 
        'Ganhadores 6 acertos': 'N/A',
        'Premio 6 acertos (R$)': 'N/A',
        'Ganhadores 5 acertos': 'N/A',
        'Premio 5 acertos (R$)': 'N/A',
        'Ganhadores 4 acertos': 'N/A',
        'Premio 4 acertos (R$)': 'N/A',
        'Acumulou?': 'N/A'
    }

    try:
        if app_instance:
            app_instance.update_log(f"Acessando: {url}")
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'html.parser')

        # --- Coleta da Data do Sorteio ---
        try:
            h1_tag = soup.find('h1')
            if h1_tag:
                header_text = h1_tag.get_text(strip=True)
                match = re.search(r'dia (\d{2}/\d{2}/\d{4})', header_text)
                if match:
                    dados_concurso['Data Sorteio'] = match.group(1)
                else:
                    dados_concurso['Erro'] += ' | Data do Sorteio não encontrada no H1.'
            else:
                dados_concurso['Erro'] += ' | Tag H1 não encontrada.'
        except Exception as e:
            dados_concurso['Erro'] += f' | Erro ao coletar Data do Sorteio: {e}'

        # --- Coleta de Números Sorteados ---
        try:
            numeros_div = soup.find('div', class_='area_resultados_dezenas')
            if numeros_div:
                numeros_spans = numeros_div.find_all('span', class_='dezenas dezenas_mega')
                numeros_sorteados = [span.get_text(strip=True) for span in numeros_spans]
                if len(numeros_sorteados) == 6:
                    dados_concurso['Números Sorteados'] = ', '.join(numeros_sorteados)
                else:
                    dados_concurso['Erro'] += ' | Número incorreto de dezenas encontradas.'
            else:
                dados_concurso['Erro'] += ' | Div de números sorteados não encontrada.'
        except Exception as e:
            dados_concurso['Erro'] += f' | Erro ao coletar números sorteados: {e}'

        # --- Coleta de Estatísticas (Análise do Resultado) ---
        try:
            estatisticas_bloco = soup.find('div', class_='container tabela_zebrada')
            if estatisticas_bloco:
                mapa_estatisticas = {
                    'Números Pares:': 'Números Pares',
                    'Números Ímpares:': 'Números Ímpares',
                    'Números Primos:': 'Números Primos',
                    'Repetidos no Concurso Anterior:': 'Repetidos no Concurso Anterior',
                    'Soma dos Números:': 'Soma dos Números',
                    'Média Aritmética:': 'Média Aritmética',
                    'Desvio Padrão:': 'Desvio Padrão',
                    'Múltiplos de 3:': 'Múltiplos de 3',
                    'Números de Fibonacci:': 'Números de Fibonacci',
                    'Números Triangulares:': 'Números Triangulares',
                    'Números na Moldura:': 'Números na Moldura',
                    'Números no Centro:': 'Números no Centro', 
                }

                # for row in estatisticas_bloco.find_all('div', class_=re.compile(r'col-\d+')):
                for row in estatisticas_bloco.find_all('div', class_='row borda_esquerda_mega borda_direita_mega'):
                    cols = row.find_all('div', class_=re.compile(r'col-\d+'))
                    if len(cols) == 2:
                        label = cols[0].get_text(strip=True)
                        value = cols[1].get_text(strip=True).replace(',', '.')
                        if label in mapa_estatisticas:
                            col_name = mapa_estatisticas[label]
                            if col_name in ['Números Pares', 'Números Ímpares', 'Números Primos', 'Soma dos Números', 'Múltiplos de 3', 'Números de Fibonacci', 'Números Triangulares', 'Números na Moldura', 'Números no Centro']:
                                try:
                                    dados_concurso[col_name] = int(value)
                                except ValueError:
                                    dados_concurso[col_name] = 0 
                            elif col_name in ['Média Aritmética', 'Desvio Padrão']:
                                try:
                                    dados_concurso[col_name] = float(value)
                                except ValueError:
                                    dados_concurso[col_name] = np.nan 
                            else:
                                dados_concurso[col_name] = value
            else:
                dados_concurso['Erro'] += ' | Bloco de estatísticas não encontrado.'
        except Exception as e:
            dados_concurso['Erro'] += f' | Erro ao coletar estatísticas: {e}'

        # --- Coleta da Tabela de Prêmios ---
        try:
            estatisticas_bloco = soup.find('div', class_='container tabela_zebrada')
            if estatisticas_bloco:
                premios_header_row_index = -1
                all_rows_in_block = estatisticas_bloco.find_all('div', class_='row')

                for i, row in enumerate(all_rows_in_block):
                    if "Acertos" in row.get_text():
                        premios_header_row_index = i
                        break

                if premios_header_row_index != -1:
                    premios_data_rows = all_rows_in_block[premios_header_row_index + 1 : premios_header_row_index + 4]

                    if len(premios_data_rows) >= 3:
                        # 6 acertos
                        cols_6 = premios_data_rows[0].find_all('div', class_=re.compile(r'col-\d+'))
                        if len(cols_6) == 3:
                            ganhadores_6 = cols_6[1].get_text(strip=True)
                            premio_6 = cols_6[2].get_text(strip=True).replace('.', '').replace(',', '.')
                            dados_concurso['Ganhadores 6 acertos'] = ganhadores_6
                            dados_concurso['Premio 6 acertos (R$)'] = float(premio_6) if premio_6 else 0.00
                        else:
                            dados_concurso['Erro'] += ' | Colunas de 6 acertos incompletas.'

                        # 5 acertos
                        cols_5 = premios_data_rows[1].find_all('div', class_=re.compile(r'col-\d+'))
                        if len(cols_5) == 3:
                            ganhadores_5 = cols_5[1].get_text(strip=True)
                            premio_5 = cols_5[2].get_text(strip=True).replace('.', '').replace(',', '.')
                            dados_concurso['Ganhadores 5 acertos'] = ganhadores_5
                            dados_concurso['Premio 5 acertos (R$)'] = float(premio_5) if premio_5 else 0.00
                        else:
                            dados_concurso['Erro'] += ' | Colunas de 5 acertos incompletas.'

                        # 4 acertos
                        cols_4 = premios_data_rows[2].find_all('div', class_=re.compile(r'col-\d+'))
                        if len(cols_4) == 3:
                            ganhadores_4 = cols_4[1].get_text(strip=True)
                            premio_4 = cols_4[2].get_text(strip=True).replace('.', '').replace(',', '.')
                            dados_concurso['Ganhadores 4 acertos'] = ganhadores_4
                            dados_concurso['Premio 4 acertos (R$)'] = float(premio_4) if premio_4 else 0.00
                        else:
                            dados_concurso['Erro'] += ' | Colunas de 4 acertos incompletas.'
                    else:
                        dados_concurso['Erro'] += ' | Tabela de prêmios incompleta.'
                else:
                    dados_concurso['Erro'] += ' | Tabela de prêmios (cabeçalho) não encontrada.'
            else:
                dados_concurso['Erro'] += ' | Bloco principal da tabela de prêmios não encontrado.'
        except Exception as e:
            dados_concurso['Erro'] += f' | Erro ao coletar tabela de prêmios: {e}'

        # --- Coleta do status 'Acumulou?' ---
        try:
            acumulou_span = soup.find('span', class_='texto_acumulou')
            if acumulou_span and "ACUMULOU!!!" in acumulou_span.get_text(strip=True).upper():
                dados_concurso['Acumulou?'] = 'Sim'
            else:
                if str(dados_concurso['Ganhadores 6 acertos']) == '0':
                    dados_concurso['Acumulou?'] = 'Sim (inferido)'
                else:
                    dados_concurso['Acumulou?'] = 'Não'
        except Exception as e:
            dados_concurso['Acumulou?'] = 'Erro'
            dados_concurso['Erro'] += f' | Erro ao verificar acumulação: {e}'

        return dados_concurso

    except requests.exceptions.RequestException as e:
        dados_concurso['Erro'] = f'Erro de conexão ou HTTP: {e}'
        logging.error(f"Erro de conexão para concurso {concurso_numero}: {e}")
        return dados_concurso
    except Exception as e:
        dados_concurso['Erro'] = f'Erro inesperado durante a coleta: {e}'
        logging.error(f"Erro inesperado para concurso {concurso_numero}: {e}")
        return dados_concurso

def realizar_calculos_e_salvar(df):
    """
    Função para aplicar os cálculos e salvar o DataFrame.
    Recebe um DataFrame e retorna o DataFrame com as colunas calculadas.
    """
    logging.info("\nRealizando cálculos e adicionando novas colunas...")

    df['Números Sorteados Lista'] = df['Números Sorteados'].apply(extrair_numeros_str)
    df['Desvio Padrão'] = pd.to_numeric(df['Desvio Padrão'], errors='coerce')
    df['Soma dos Números'] = pd.to_numeric(df['Soma dos Números'], errors='coerce')
    df['Números Primos'] = pd.to_numeric(df['Números Primos'], errors='coerce') 
    df['Números Pares'] = pd.to_numeric(df['Números Pares'], errors='coerce')
    df['Números Ímpares'] = pd.to_numeric(df['Números Ímpares'], errors='coerce')
    df['Números no Centro'] = pd.to_numeric(df['Números no Centro'], errors='coerce').fillna(0).astype(int)


    df['Indicador_Padrao'] = df.apply(
        lambda row: calcular_indicador_padrao(
            row['Desvio Padrão'], 
            row['Soma dos Números'], 
            row['Números Primos']
        ), axis=1
    )

    df['Amplitude_Dezenas'] = df['Números Sorteados Lista'].apply(calcular_amplitude_dezenas)
    df['Maior_Salto_Numerico'] = df['Números Sorteados Lista'].apply(calcular_maior_salto_numerico)
    df['Menor_Salto_Numerico'] = df['Números Sorteados Lista'].apply(calcular_menor_salto_numerico)
    df['Qtd_Dezenas_Vizinhos'] = df['Números Sorteados Lista'].apply(calcular_qtd_dezenas_vizinhos)
    df['Maior_Sequencia_Consecutiva'] = df['Números Sorteados Lista'].apply(calcular_maior_sequencia_consecutiva)
    df['Soma_Digitos_Dezenas'] = df['Números Sorteados Lista'].apply(calcular_soma_digitos_dezenas)
    df['Qtd_Terminacoes_Repetidas'] = df['Números Sorteados Lista'].apply(calcular_qtd_terminacoes_repetidas)
    df['Qtd_Numeros_Primeira_Linha'] = df['Números Sorteados Lista'].apply(calcular_qtd_numeros_primeira_linha)
    df['Qtd_Numeros_Ultima_Linha'] = df['Números Sorteados Lista'].apply(calcular_qtd_numeros_ultima_linha)
    
    df['Proporcao_Par_Impar'] = df.apply(
        lambda row: calcular_proporcao_par_impar(row['Números Pares'], row['Números Ímpares']), axis=1
    )

    df.drop(columns=['Números Sorteados Lista'], inplace=True, errors='ignore')
    # df.drop(columns=['Fonte_URL', 'Erro'], inplace=True, errors='ignore') 

    df.sort_values(by='Concurso', ascending=False, inplace=True)

    try:
        df.to_excel(EXCEL_HISTORICO_FILE, index=False)
        logging.info(f"\nCálculos concluídos e dados salvos/atualizados em '{EXCEL_HISTORICO_FILE}'")
    except Exception as e:
        logging.error(f"Erro ao salvar o arquivo Excel: {e}")
    
    return df

# --- Função para obter o último concurso online (AJUSTADA NOVAMENTE) ---
def get_latest_concurso_online_from_list(app_instance=None):
    """
    Obtém o número do concurso mais recente da página de lista de resultados.
    Tenta encontrar o primeiro número de 4 ou 5 dígitos que se parece com um concurso.
    """
    if app_instance:
        app_instance.update_log(f"Buscando o número do concurso mais recente em: {URL_LISTA_RESULTADOS}")
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'}
    try:
        response = requests.get(URL_LISTA_RESULTADOS, headers=headers, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'html.parser')

        latest_concurso = 0

        # TENTATIVA 1: Padrão de Texto 'atualizada até o concurso' (mostrou-se eficaz)
        body_text = soup.body.get_text() if soup.body else ""
        match_text = re.search(r'A lista de resultados abaixo, foi atualizada até o concurso (\d+)', body_text)
        if match_text:
            latest_concurso = max(latest_concurso, int(match_text.group(1)))
            if app_instance:
                app_instance.update_log(f"Concurso mais recente online encontrado via TEXTO: {latest_concurso}")

        # TENTATIVA 2: Procura por números grandes em tags específicas (mais genérico, também eficaz)
        target_tags = ['h1', 'h2', 'h3', 'span', 'div', 'p', 'li']
        for tag in soup.find_all(target_tags):
            text_content = tag.get_text(strip=True)
            match_pattern1 = re.search(r'^\s*(\d{4,5})\s*[-–]', text_content) 
            match_pattern2 = re.search(r'(?:Concurso|Resultado)\s*(\d{4,5})', text_content, re.IGNORECASE) 

            if match_pattern1:
                latest_concurso = max(latest_concurso, int(match_pattern1.group(1)))
                if app_instance:
                    app_instance.update_log(f"Concurso mais recente online encontrado via TAG (Padrão 1): {latest_concurso}")
            elif match_pattern2:
                latest_concurso = max(latest_concurso, int(match_pattern2.group(1)))
                if app_instance:
                    app_instance.update_log(f"Concurso mais recente online encontrado via TAG (Padrão 2): {latest_concurso}")
        
        # TENTATIVA 3: Título da Página (<title> tag) - Menos confiável para esta página, mas mantém como fallback
        title_tag = soup.title
        if title_tag:
            title_match = re.search(r'Mega Sena (\d+)', title_tag.string)
            if title_match:
                latest_concurso = max(latest_concurso, int(title_match.group(1)))
                if app_instance:
                    app_instance.update_log(f"Concurso mais recente online encontrado via TÍTULO: {latest_concurso}")

        # TENTATIVA 4: Links de Concursos Individuais (<a> tags) - Menos confiável para esta página, mas mantém como fallback
        concurso_links = soup.find_all('a', href=re.compile(r'/resultado-mega-sena-(\d+)'))
        if concurso_links:
            latest_link_href = concurso_links[0]['href']
            match_link = re.search(r'/resultado-mega-sena-(\d+)', latest_link_href)
            if match_link:
                latest_concurso = max(latest_concurso, int(match_link.group(1)))
                if app_instance:
                    app_instance.update_log(f"Concurso mais recente online encontrado via LINK: {latest_concurso}")


        if latest_concurso == 0:
            if app_instance:
                app_instance.update_log("AVISO: Não foi possível determinar o concurso mais recente online por nenhum método conhecido. Verifique o site manualmente.")
            return 0
        
        return latest_concurso
    
    except requests.exceptions.RequestException as e:
        if app_instance:
            app_instance.update_log(f"ERRO: Erro de conexão ao tentar obter o concurso mais recente da lista: {e}")
        logging.error(f"Erro de conexão ao tentar obter o concurso mais recente da lista: {e}")
        return 0
    except Exception as e:
        if app_instance:
            app_instance.update_log(f"ERRO: Erro inesperado ao obter o concurso mais recente da lista: {e}")
        logging.error(f"Erro inesperado ao obter o concurso mais recente da lista: {e}")
        return 0

# --- Classe para Tooltip (Dicas de Ferramenta) ---
class ToolTip:
    """
    Cria uma dica de ferramenta (tooltip) para widgets Tkinter.
    Exibe um pequeno texto quando o mouse passa sobre o widget.
    """
    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        self.tooltip_window = None
        self.id = None
        self.widget.bind("<Enter>", self.enter) # Liga o evento de entrada do mouse
        self.widget.bind("<Leave>", self.leave) # Liga o evento de saída do mouse

    def enter(self, event=None):
        """Agenda a exibição da tooltip após um pequeno atraso."""
        self.schedule()

    def leave(self, event=None):
        """Cancela a exibição ou esconde a tooltip quando o mouse sai."""
        self.unschedule()
        self.hide()

    def schedule(self):
        """Define um temporizador para exibir a tooltip."""
        self.unschedule() # Cancela qualquer agendamento anterior
        self.id = self.widget.after(500, self.show) # Agenda a exibição em 500ms

    def unschedule(self):
        """Cancela o temporizador de exibição da tooltip."""
        if self.id:
            self.widget.after_cancel(self.id)
            self.id = None

    def show(self):
        """Exibe a janela da tooltip."""
        if self.tooltip_window: # Se já existe, não faz nada
            return
        
        # Calcula a posição da tooltip (um pouco abaixo e à direita do widget)
        x, y, _, _ = self.widget.bbox("insert")
        x += self.widget.winfo_rootx() + 25
        y += self.widget.winfo_rooty() + 20

        self.tooltip_window = tk.Toplevel(self.widget)
        self.tooltip_window.wm_overrideredirect(True) # Remove bordas e barra de título
        self.tooltip_window.wm_geometry(f"+{x}+{y}") # Define a posição da janela

        label = tk.Label(self.tooltip_window, text=self.text, background="#FFFFEA", 
                         relief="solid", borderwidth=1,
                         font=("tahoma", "8", "normal"))
        label.pack(ipadx=1)

    def hide(self):
        """Esconde e destrói a janela da tooltip."""
        if self.tooltip_window:
            self.tooltip_window.destroy()
            self.tooltip_window = None

# --- Aplicação Principal ---
class MegaSenaApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Mega Sena Downloader & Analisador")
        self.root.geometry("1200x800") 
        self.root.resizable(True, True) # Permite que a janela seja redimensionada

        self.df_dados = pd.DataFrame()
        self.last_concurso_local = 0
        self.max_concurso_online = 0
        
        # Flags de estado para controlar a habilitação dos botões
        self.data_downloaded = False # Indica se o histórico de dados foi baixado/validado (historico_mega_sena.xlsx)
        self.calculations_complete = False # Indica se os cálculos iniciais (Lunares, Tracking, SuperCalculos) foram feitos
        self.saida_tratada_ready = False # Indica se 'saida_tratada.xlsx' existe e não está vazio (pré-req para Processar Dados)
        self.data_processed = False      # Indica se os dados foram processados por ML (Etapa de Processar Dados)
        self.model_trained = False       # Indica se o modelo foi treinado (Etapa de Treinar Modelo)
        self.games_generated = False     # Indica se os jogos inteligentes foram gerados (Etapa de Gerar Jogos IA)
        self.reports_generated = False   # Indica se os relatórios foram gerados (Etapa de Gerar Relatórios)
        self.mega_formula_complete = False  # [LOGS-STATUS-CACHE] Indica se a Mega Formula terminou

        self._create_widgets()
        self._initialize_app_state() # Nova função para gerenciar o estado inicial

        # Redirecionar logs do Python para o widget de texto na interface
        self.log_handler = TextHandler(self.log_text)
        logging.getLogger().addHandler(self.log_handler)
        logging.info("Aplicação iniciada.")

    def _initialize_app_state(self):
        """
        Gerencia a sequência de inicialização da aplicação:
        1. Exibe tela de carregamento (simulada).
        2. Verifica e simula a instalação de bibliotecas.
        3. Carrega dados iniciais e verifica a integridade do Excel.
        4. Atualiza o estado da UI com base nas verificações.
        """
        self.update_log("Iniciando a aplicação e verificando pré-requisitos...")
        
        # Simula uma tela de carregamento (pode ser aprimorado com um Toplevel real)
        self.status_label.config(text="Status: CARREGANDO...", fg="blue")
        self.root.update_idletasks()
        time.sleep(0.5) # Pequeno atraso para "mostrar" o carregamento

        # 1. Verificar e simular a instalação de bibliotecas
        self._check_and_install_libraries()

        # 2. Carregar dados locais e verificar integridade
        self._load_initial_data() # Esta função já atualiza self.data_downloaded

        # 3. Verificar se 'saida_tratada.xlsx' existe e não está vazio
        self._check_saida_tratada_file()

        # 4. Atualiza o estado dos botões com base nas flags
        self._set_ui_state(current_operation="idle") 
        self.update_log("Aplicação pronta. Clique em 'Iniciar Coleta Automática' ou 'Baixar Concurso(s)'.")


    def _check_and_install_libraries(self):
        """
        Simula a verificação e instalação de bibliotecas essenciais.
        Em um ambiente de produção, isso poderia ser um script Python separado
        que usa `pip` para instalar as dependências listadas em um `requirements.txt`.
        """
        self.update_log("Verificando dependências de bibliotecas... (Simulado)")
        
        # Lista de bibliotecas para verificar
        libraries = {
            "pandas": "pandas",
            "requests": "requests",
            "bs4": "beautifulsoup4",
            "numpy": "numpy",
            "openpyxl": "openpyxl", # Necessário para pandas ler/escrever xlsx
            # [OPCIONAL] sem wheel para Python 3.13/3.14 - ausencia NAO e erro
            "tensorflow (opcional)": "tensorflow",
            "sklearn": "scikit-learn",
            "matplotlib": "matplotlib",
            "seaborn": "seaborn",
            "joblib": "joblib",
            "ta": "ta" # Technical Analysis library
        }

        all_found = True
        for module_name, display_name in libraries.items():
            _opcional = "opcional" in display_name
            try:
                # Usa importlib para verificar se o módulo pode ser importado
                spec = importlib.util.find_spec(module_name)
                if spec is None:
                    if _opcional:
                        logging.info(f"[ok] Biblioteca opcional '{display_name}' ausente (ok neste Python).")
                    else:
                        logging.warning(f"Biblioteca '{display_name}' ({module_name}) não encontrada.")
                        all_found = False
                else:
                    logging.info(f"✅ Biblioteca '{display_name}' ({module_name}) encontrada.")
            except Exception as e:
                logging.warning(f"⚠️ Erro ao verificar a biblioteca '{display_name}' ({module_name}): {e}. Pode não estar instalada.")
                all_found = False
        
        if all_found:
            self.update_log("✅ Todas as dependências principais de bibliotecas foram encontradas.")
        else:
            self.update_log("⚠️ Algumas dependências não foram encontradas. A funcionalidade pode ser limitada. Em uma implementação real, seriam instaladas aqui.")
            if not getattr(self.root, "_auto_tudo_ativo", False): messagebox.showwarning("Dependências Ausentes", "Algumas bibliotecas Python essenciais não foram encontradas. A funcionalidade da aplicação pode ser limitada. Por favor, instale-as manualmente se necessário (ex: pip install <nome_da_biblioteca>).")


    def _check_excel_data_integrity(self, file_path):
        """
        Verifica se um arquivo Excel existe e pode ser lido pelo pandas sem erros.
        Retorna True se o arquivo for válido e False caso contrário.
        """
        if not os.path.exists(file_path):
            return False # Arquivo não existe
        try:
            df_test = pd.read_excel(file_path, engine='openpyxl')
            if df_test.empty:
                self.update_log(f"⚠️ Arquivo '{file_path}' existe, mas está vazio.")
                return False
            return True # Arquivo existe e parece íntegro
        except Exception as e:
            self.update_log(f"❌ Erro ao ler '{file_path}'. Arquivo pode estar corrompido: {e}")
            return False

    def _check_saida_tratada_file(self):
        """Verifica se 'saida_tratada.xlsx' existe e não está vazio."""
        if self._check_excel_data_integrity(EXCEL_SAIDA_TRATADA_FILE):
            self.saida_tratada_ready = True
            self.update_log(f"✔️ Arquivo '{EXCEL_SAIDA_TRATADA_FILE}' validado. Pronto para 'Processar Dados'.")
        else:
            self.saida_tratada_ready = False
            self.update_log(f"❌ Arquivo '{EXCEL_SAIDA_TRATADA_FILE}' ausente ou corrompido. Execute 'Cálculos' para gerá-lo.")


    def _set_ui_state(self, current_operation="idle"):
        """
        Gerencia o estado (habilitado/desabilitado) dos botões da UI
        com base no progresso das operações e flags de estado.
        """
        # Desabilita todos os botões por padrão, e habilita conforme as condições
        all_buttons = [
            self.start_button, self.download_range_button, 
            self.btn_calculos, self.btn_processar_dados, self.btn_treinar, 
            self.btn_ai, self.btn_relatorios, self.btn_animacao, self.btn_debate_ia, self.btn_mega_formula,# Adicionado o novo botão
            self.btn_mega_analise, # MEGA ANALISE
            self.btn_lab_dinamica, self.btn_atualizar, # LAB + ATUALIZAR
            self.btn_esoteric_lab #novo botão
        ]
        for btn in all_buttons:
            btn.config(state='disabled')

        # [FIX] ATUALIZAR DADOS fica sempre disponivel quando o app esta ocioso:
        # ele so precisa de internet (baixa resultados novos), nao depende de
        # nenhuma etapa anterior. Antes ficava permanentemente desabilitado.
        if current_operation == "idle":
            try:
                self.btn_atualizar.config(state='normal')
            except Exception:
                pass
            # [VISAO] o botao Animacao/Visao tambem fica sempre disponivel:
            # a janela nova le a MATRIZ do LAB e avisa se ela nao existir.
            try:
                self.btn_animacao.config(state='normal')
            except Exception:
                pass
            # [LAB v2] laboratorio esoterico tambem sempre disponivel
            try:
                self.btn_esoteric_lab.config(state='normal')
            except Exception:
                pass

        # Desabilita/Habilita campos de entrada de concurso
        entry_state = 'normal' if current_operation == "idle" else 'disabled'
        self.concurso_inicial_entry.config(state=entry_state)
        self.concurso_final_entry.config(state=entry_state)

        # Atualiza o status label
        status_message = "Pronto"
        status_color = "green"

        if current_operation == "collecting":
            status_message = "Coletando dados..."
            status_color = "orange"
        elif current_operation == "calculating":
            status_message = "Executando cálculos iniciais..."
            status_color = "orange"
        elif current_operation == "processing_data":
            status_message = "Processando dados..."
            status_color = "orange"
        elif current_operation == "training_model":
            status_message = "Treinando modelo de IA..."
            status_color = "orange"
        elif current_operation == "generating_games":
            status_message = "Gerando jogos (IA)..."
            status_color = "orange"
        elif current_operation == "generating_reports":
            status_message = "Gerando relatórios..."
            status_color = "orange"
        elif current_operation == "animating":
            status_message = "Executando animação..."
            status_color = "orange"
        elif current_operation == "debating_ia":
            status_message = "IAs debatendo hipóteses..."
            status_color = "orange"
        elif current_operation == 'mega_formula_running':
            status_message = "Mega Formula: calculando... (ver logs)"
            status_color = "orange"
        elif current_operation == "esoteric_lab":
            status_message = "Abrindo Laboratório Esotérico..."
            status_color = "orange"
        
        self.status_label.config(text=status_message, fg=status_color)

        # Habilita botões com base no estado e na conclusão das etapas
        if current_operation == "idle":
            self.start_button.config(state='normal')
            self.download_range_button.config(state='normal')

            # Botão "Cálculos" depende apenas do download inicial
            if self.data_downloaded:
                self.btn_calculos.config(state='normal')
            
            # Botão "Processar Dados" depende dos cálculos iniciais E da existência de saida_tratada.xlsx
            if self.data_downloaded and self.saida_tratada_ready:
                self.btn_processar_dados.config(state='normal')
                self.btn_animacao.config(state='normal')
            
            # Botões que dependem do processamento de dados (dados_final.pkl)
            if self.data_processed:
                self.btn_treinar.config(state='normal')
                self.btn_animacao.config(state='normal') # Animação pode usar dados processados
            
            # O botão Laboratório Esotérico é habilitado independentemente de 'data_processed'
            self.btn_esoteric_lab.config(state='normal')
            
            # Botões que dependem do modelo treinado
            if self.model_trained:
                self.btn_ai.config(state='normal')
                self.btn_relatorios.config(state='normal') # Relatórios podem ser gerados após o treinamento
            
            # Botão "Debate entre IAs" depende da geração de jogos
            if self.games_generated:
                self.btn_debate_ia.config(state='normal')
                self.btn_mega_formula.config(state='normal')
                self.btn_mega_analise.config(state='normal')  # MEGA ANALISE habilita junto
                self.btn_lab_dinamica.config(state='normal')  # LAB habilita junto

 # ADICIONADO: Funções para abrir as janelas filhas
    def _open_animation_window(self):
        """Abre a janela de animação e esconde a janela principal."""
        if AnimationWindow:
            self._hide_parent_window()
            AnimationWindow(self).mainloop()
        else:
            messagebox.showerror("Erro", "O arquivo 'animation_window.py' não foi encontrado ou tem erros.")

    def _open_esoteric_lab_window(self):
        """Abre a janela do laboratório esotérico e esconde a janela principal."""
        # [RESTAURADO] a tela ORIGINAL do Doug (2 meses de trabalho) e a
        # principal. As telas novas (treino/analise/mandala) abrem por
        # botoes DENTRO dela (injetados no rodape).
        if EsotericLabApp:
            self._hide_parent_window()
            # CORRIGIDO: Agora chamamos a classe EsotericLabApp
            #esoteric_lab_window = EsotericLabApp(self)
            esoteric_lab_window = EsotericLabApp(self.root)
            # [RODAPE] os botoes MANDALA/TREINO v2/VOLTAR agora vivem DENTRO
            # da propria tela (laboratorio_esoterico.py, grid row=1) — a
            # injecao via pack daqui nao renderizava (conflito grid/pack).

        else:
            messagebox.showerror("Erro", "O arquivo 'laboratorio_esoterico.py' não foi encontrado ou tem erros.")

    # def _hide_parent_window(self):
    #     """Esconde a janela principal."""
    #     self.withdraw()

    # def _restore_parent_window(self):
    #     """Restaura a janela principal."""
    #     self.deiconify()

    def _hide_parent_window(self):
        self.root.withdraw()

    def _restore_parent_window(self):
        self.root.deiconify()



    def _create_widgets(self):
        main_frame = tk.Frame(self.root)
        main_frame.pack(fill="both", expand=True, padx=10, pady=10)

        top_frame = tk.LabelFrame(main_frame, text="Informações de Coleta", padx=10, pady=10)
        top_frame.pack(pady=10, fill="x")

        tk.Label(top_frame, text="URL Lista Resultados:").grid(row=0, column=0, sticky="w", pady=2)
        self.url_list_label = tk.Label(top_frame, text=URL_LISTA_RESULTADOS, fg="blue", cursor="hand2")
        self.url_list_label.grid(row=0, column=1, sticky="w", pady=2)
        self.url_list_label.bind("<Button-1>", lambda e: self.open_url(URL_LISTA_RESULTADOS))

        tk.Label(top_frame, text="URL Concurso Atual:").grid(row=1, column=0, sticky="w", pady=2)
        self.url_current_label = tk.Label(top_frame, text="N/A", fg="blue", cursor="hand2")
        self.url_current_label.grid(row=1, column=1, sticky="w", pady=2)
        self.url_current_label.bind("<Button-1>", lambda e: self.open_url(self.url_current_label.cget("text")))

        tk.Label(top_frame, text="Último Concurso Local:").grid(row=2, column=0, sticky="w", pady=2)
        self.last_local_concurso_label = tk.Label(top_frame, text="N/A", fg="purple")
        self.last_local_concurso_label.grid(row=2, column=1, sticky="w", pady=2)

        tk.Label(top_frame, text="Último Concurso Online:").grid(row=3, column=0, sticky="w", pady=2)
        self.last_online_concurso_label = tk.Label(top_frame, text="N/A", fg="purple")
        self.last_online_concurso_label.grid(row=3, column=1, sticky="w", pady=2)

        tk.Label(top_frame, text="Status:").grid(row=4, column=0, sticky="w", pady=5)
        self.status_label = tk.Label(top_frame, text="Pronto", fg="green")
        self.status_label.grid(row=4, column=1, sticky="w", pady=5)

        collection_actions_frame = tk.LabelFrame(main_frame, text="Ações de Coleta", padx=10, pady=10)
        collection_actions_frame.pack(pady=10, fill="x")

        self.start_button = tk.Button(collection_actions_frame, text="Iniciar Coleta Automática (Atualizar)", command=self.start_data_collection_auto)
        self.start_button.grid(row=0, column=0, padx=5, pady=5)
        ToolTip(self.start_button, "Inicia a coleta de dados, baixando automaticamente os concursos mais recentes disponíveis online e atualizando o arquivo local.")

        tk.Label(collection_actions_frame, text="Concurso Inicial:").grid(row=0, column=1, sticky="w", padx=5, pady=2)
        self.concurso_inicial_entry = tk.Entry(collection_actions_frame, width=10)
        self.concurso_inicial_entry.grid(row=0, column=2, sticky="w", padx=5, pady=2)
        ToolTip(self.concurso_inicial_entry, "Insira o número do primeiro concurso a ser baixado (para download manual).")

        tk.Label(collection_actions_frame, text="Concurso Final (Opcional):").grid(row=0, column=3, sticky="w", padx=5, pady=2)
        self.concurso_final_entry = tk.Entry(collection_actions_frame, width=10)
        self.concurso_final_entry.grid(row=0, column=4, sticky="w", padx=5, pady=2)
        ToolTip(self.concurso_final_entry, "Insira o número do último concurso a ser baixado. Deixe em branco para baixar apenas o concurso inicial.")

        self.download_range_button = tk.Button(collection_actions_frame, text="Baixar Concurso(s)", command=self.download_concurso_range)
        self.download_range_button.grid(row=0, column=5, padx=5, pady=5)
        ToolTip(self.download_range_button, "Baixa um concurso específico ou um intervalo de concursos da Mega Sena. Opcional: 'Último' para o concurso final.")


        function_buttons_frame = tk.LabelFrame(main_frame, text="Funções do Modelo", padx=10, pady=10)
        function_buttons_frame.pack(pady=10, fill="x")
        
        self.btn_calculos = tk.Button(function_buttons_frame, text="Cálculos", command=self._run_calculos, state='disabled')
        self.btn_calculos.grid(row=0, column=0, padx=5, pady=5)
        ToolTip(self.btn_calculos, "Executa cálculos iniciais, incluindo dados lunares, tracking de tendências e super cálculos, gerando 'saida_tratada.xlsx'.")

        self.btn_processar_dados = tk.Button(function_buttons_frame, text="Processar Dados", command=self._run_processar_dados, state='disabled')
        self.btn_processar_dados.grid(row=0, column=1, padx=5, pady=5)
        ToolTip(self.btn_processar_dados, "Executa as etapas de pré-processamento e engenharia de features, preparando os dados para os modelos de IA (gera 'dados_final.pkl').")

        self.btn_treinar = tk.Button(function_buttons_frame, text="Treinar Modelo", command=self._run_treinar, state='disabled')
        self.btn_treinar.grid(row=0, column=2, padx=5, pady=5)
        ToolTip(self.btn_treinar, "Treina os modelos de Machine Learning (Random Forest, Gradient Boosting, LSTM) com base nos dados processados.")

        self.btn_ai = tk.Button(function_buttons_frame, text="Gerar Jogos (IA)", command=self._run_ai, state='disabled')
        self.btn_ai.grid(row=0, column=3, padx=5, pady=5)
        ToolTip(self.btn_ai, "Gera sugestões de jogos inteligentes baseadas nas análises e previsões dos modelos de IA.")

        self.btn_debate_ia = tk.Button(function_buttons_frame, text="Debate entre IAs", command=self._run_debate_ia, state='disabled')
        self.btn_debate_ia.grid(row=0, column=4, padx=5, pady=5)
        ToolTip(self.btn_debate_ia, "Inicia um debate entre as inteligências artificiais para refinar hipóteses e apresentar um relatório interativo (funcionalidade futura).")


        self.btn_relatorios = tk.Button(function_buttons_frame, text="Gerar Relatórios", command=self._run_relatorios, state='disabled')
        self.btn_relatorios.grid(row=0, column=6, padx=5, pady=5)
        ToolTip(self.btn_relatorios, "Cria relatórios detalhados das análises de dados, incluindo frequência, entropia, posicionamento 3D e avaliação dos modelos.")

        # --- Novo Botão: DATASET 2 - 5 ---
        self.btn_mega_formula = tk.Button(function_buttons_frame, text="Mega Fórmula",command=self._run_mega_formula, state='disabled')
        self.btn_mega_formula.grid(row=0, column=5, padx=5, pady=5)
        ToolTip(self.btn_mega_formula, "Mega Formula: roda os 8 scripts da pasta formula_mops/ em sequencia (Modulo 0 MOPS, 1 lua/signo, 2a-2e deteccao periodos, 3 Regra13). Para no primeiro erro. Pode demorar varios minutos.")

        # --- Botao MEGA ANALISE (Dinamica de Massas) — apos a Mega Formula ---
        # 2a linha de botoes: colunas proprias para NAO sobrepor os da 1a linha
        self.btn_mega_analise = tk.Button(function_buttons_frame, text="MEGA ANALISE", command=self._run_mega_analise, state='disabled')
        self.btn_mega_analise.grid(row=1, column=0, padx=5, pady=5, sticky="w")

        # --- Botao LAB DINAMICA (Laboratorio de Dinamica Complexa) ---
        self.btn_lab_dinamica = tk.Button(function_buttons_frame, text="LAB DINAMICA", command=self._run_lab_dinamica, state='disabled')
        self.btn_lab_dinamica.grid(row=1, column=1, padx=5, pady=5, sticky="w")
        ToolTip(self.btn_lab_dinamica, "Laboratorio de Dinamica Complexa: trata cada concurso como estado de um sistema dinamico. Roda 5 modulos (espaco de estados/Takens, RQA, Kuramoto, Lyapunov, anomalias) com validacao por surrogate. Gera abas LAB_Dinamica_* e um chute de consenso. So acende verde se houver padrao real.")

        # --- Botao ATUALIZAR DADOS (busca resultados novos online) ---
        self.btn_atualizar = tk.Button(function_buttons_frame, text="ATUALIZAR DADOS", command=self._run_atualizar_dados)
        self.btn_atualizar.grid(row=1, column=2, padx=5, pady=5, sticky="w")
        ToolTip(self.btn_atualizar, "Busca os resultados mais recentes da Mega-Sena em varias fontes (Caixa + comunitarias) e adiciona ao seu historico. Precisa de internet. Depois propaga pros modulos automaticamente.")
        ToolTip(self.btn_mega_analise, "MEGA ANALISE: cruza os dados externos (arrecadacao, premio, cidade/UF) com a vizinhanca +-1. Calcula fator de massa, energia de zona ponderada, deriva por periodo e geomarketing. Gera abas MEGA_ANALISE no CHUTES e relatorio_mega_analise.md. Rode a Mega Formula antes.")
      
        self.btn_animacao = tk.Button(function_buttons_frame, text="Animação", command=self._run_animacao, state='disabled')
        self.btn_animacao.grid(row=1, column=3, padx=5, pady=5, sticky="w")
        ToolTip(self.btn_animacao, "Exibe uma animação visual dos padrões e tendências identificados nos dados da Mega Sena (funcionalidade futura).")
        
        self.btn_esoteric_lab = tk.Button(function_buttons_frame, text="Laboratório de Palpites Esotérico", command=self._open_esoteric_lab_window, state='disabled')
        self.btn_esoteric_lab.grid(row=1, column=4, padx=5, pady=5, sticky="w")

        # [EXECUTAR_TUDO] botoes de execucao em lote
        self.btn_executar_tudo = tk.Button(function_buttons_frame,
            text="▶ EXECUTAR TUDO", bg="#1A7A3A", fg="white",
            command=self._run_executar_tudo)
        self.btn_executar_tudo.grid(row=2, column=0, padx=5, pady=5, sticky="w")
        ToolTip(self.btn_executar_tudo, "Roda TODOS os botoes de funcao em sequencia (Calculos -> Processar -> Treinar -> IA -> Debate -> Relatorios -> Mega Formula -> MEGA ANALISE -> LAB), esperando cada um. Avisa so no final.")

        self.btn_refresh = tk.Button(function_buttons_frame,
            text="🔄 REFRESH (sem baixar)", bg="#2A5A9A", fg="white",
            command=self._run_refresh_sem_baixar)
        self.btn_refresh.grid(row=2, column=1, padx=5, pady=5, sticky="w")
        ToolTip(self.btn_refresh, "Re-roda toda a sequencia SEM baixar dados novos. Ideal para testar ajustes de codigo, como o anti-vazamento.")
        # [PAINEL-PROGRESSO] progresso do EXECUTAR TUDO + botoes de apoio
        self.lbl_progresso_tudo = tk.Label(function_buttons_frame, text="",
                                           fg="#1A7A3A", font=("Segoe UI", 9, "bold"))
        self.lbl_progresso_tudo.grid(row=3, column=0, columnspan=3, padx=5, sticky="w")
        self.btn_abrir_resultados = tk.Button(function_buttons_frame, text="ABRIR RESULTADOS",
                                              bg="#2A5A9A", fg="white", command=self._abrir_resultados)
        self.btn_abrir_resultados.grid(row=4, column=0, padx=5, pady=3, sticky="w")
        ToolTip(self.btn_abrir_resultados, "Abre a pasta Resultado (funis, laboratorio, paineis, EXECUCOES) no Explorer.")
        self.btn_saude = tk.Button(function_buttons_frame, text="SAUDE DO SISTEMA",
                                   bg="#7A5A1A", fg="white", command=self._run_saude)
        self.btn_saude.grid(row=4, column=1, padx=5, pady=3, sticky="w")
        ToolTip(self.btn_saude, "Verifica cobertura/integridade das saidas (verificar_cobertura.py) e mostra o diagnostico.")
        self.btn_github = tk.Button(function_buttons_frame, text="SINCRONIZAR GITHUB",
                                    bg="#24292E", fg="white", command=self._sincronizar_github)
        self.btn_github.grid(row=4, column=2, padx=5, pady=3, sticky="w")
        ToolTip(self.btn_github, "Commita e envia o codigo (pasta del) para github.com/douglascorreacavasso/del. Nao envia dados de jogos.")
        ToolTip(self.btn_esoteric_lab, "Abre um laboratório para explorar e gerar palpites baseados em análises esotéricas e místicas (funcionalidade futura).")


        bottom_frames_container = tk.Frame(main_frame)
        bottom_frames_container.pack(fill="both", expand=True)

        log_frame = tk.LabelFrame(bottom_frames_container, text="Logs do Processo", padx=10, pady=10)
        log_frame.pack(side="left", fill="both", expand=True, padx=(0, 5))

        self.log_text = scrolledtext.ScrolledText(log_frame, wrap=tk.WORD, height=15)
        self.log_text.pack(fill="both", expand=True)
        self.log_text.config(state='disabled')

        self.log_handler = TextHandler(self.log_text)
        logging.getLogger().addHandler(self.log_handler)

        processing_results_frame = tk.LabelFrame(bottom_frames_container, text="Resultados do Processamento", padx=10, pady=10)
        processing_results_frame.pack(side="right", fill="both", expand=True, padx=(5, 0))

        self.processing_results_text = scrolledtext.ScrolledText(processing_results_frame, wrap=tk.WORD, height=15)
        self.processing_results_text.pack(fill="both", expand=True)
        self.processing_results_text.config(state='disabled')


        data_frame = tk.LabelFrame(main_frame, text="Últimos Dados Coletados", padx=10, pady=10)
        data_frame.pack(pady=10, fill="both", expand=True)

        self.tree = ttk.Treeview(data_frame, columns=[], show='headings')
        self.tree.pack(side="left", fill="both", expand=True)

        vsb = ttk.Scrollbar(data_frame, orient="vertical", command=self.tree.yview)
        vsb.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=vsb.set)

        hsb = ttk.Scrollbar(data_frame, orient="horizontal", command=self.tree.xview)
        hsb.pack(side="bottom", fill="x")
        self.tree.configure(xscrollcommand=hsb.set)


    def _load_initial_data(self):
        """
        Carrega o histórico de dados local e verifica sua integridade.
        Atualiza a flag `self.data_downloaded` e o display da UI.
        """
        self.update_log("Carregando dados históricos locais...")
        df_existente = pd.DataFrame()
        if self._check_excel_data_integrity(EXCEL_HISTORICO_FILE):
            try:
                df_existente = pd.read_excel(EXCEL_HISTORICO_FILE, engine='openpyxl')
                df_existente['Concurso'] = pd.to_numeric(df_existente['Concurso'], errors='coerce').fillna(0).astype(int)
                self.df_dados = df_existente.copy()
                self.last_concurso_local = self.df_dados['Concurso'].max() if not self.df_dados.empty else 0
                self.last_local_concurso_label.config(text=str(self.last_concurso_local))
                self.update_data_display()
                self.data_downloaded = True 
                self.update_log(f"✔️ Arquivo '{EXCEL_HISTORICO_FILE}' carregado com sucesso. {len(df_existente)} registros.")
            except Exception as e:
                self.update_log(f"AVISO: Não foi possível carregar o arquivo Excel existente na inicialização. Erro: {e}")
                self.data_downloaded = False
        else:
            self.update_log(f"❌ Arquivo '{EXCEL_HISTORICO_FILE}' não encontrado ou corrompido. O download é necessário.")
            self.data_downloaded = False
        
        # O estado dos botões será atualizado por _set_ui_state após esta função

    def open_url(self, url):
        if url and url != "N/A":
            webbrowser.open_new(url)
        else:
            messagebox.showwarning("Erro", "URL não disponível para abrir.")

    def update_log(self, message):
        try:
            self._set_barra_status(message)
        except Exception:
            pass
        self.log_text.config(state='normal')
        self.log_text.insert(tk.END, message + '\n')
        self.log_text.see(tk.END)
        self.log_text.config(state='disabled')
        self.root.update_idletasks()

    def update_processing_results(self, message):
        self.processing_results_text.config(state='normal')
        self.processing_results_text.insert(tk.END, message + '\n')
        self.processing_results_text.see(tk.END)
        self.processing_results_text.config(state='disabled')
        self.root.update_idletasks()

    def update_data_display(self):
        self.tree.delete(*self.tree.get_children())
        
        if self.df_dados.empty:
            self.tree["columns"] = []
            return

        columns = self.df_dados.columns.tolist()
        self.tree["columns"] = columns
        
        for col in columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, anchor="w", width=100) 

        df_display = self.df_dados.sort_values(by='Concurso', ascending=False).head(20)
        for index, row in df_display.iterrows():
            self.tree.insert("", "end", values=row.tolist())
        
        for col_name in columns:
            col_idx = columns.index(col_name)
            header_width = len(col_name) * 8 + 10
            
            max_content_width = 0
            if not self.df_dados.empty:
                # CORRECAO: no pandas 2.x/3.x colunas viram StringDtype e o .astype(str)
                # NAO converte NA -> 'nan' (mantem float NaN), fazendo apply(len) quebrar
                # com "object of type 'float' has no len()". str(v) elemento a elemento
                # sempre retorna string (str(nan)=='nan'), entao len() nunca estoura.
                sample_series = self.df_dados[col_name].head(100)
                if not sample_series.empty:
                    max_len = sample_series.map(lambda v: len(str(v))).max()
                    if pd.notna(max_len):
                        max_content_width = int(max_len) * 8 + 10
            
            final_width = max(header_width, max_content_width, 70)
            self.tree.column(col_name, width=final_width)


    def start_data_collection_auto(self):
        self._set_ui_state(current_operation="collecting")
        collection_thread = threading.Thread(target=self._run_collection_logic, args=(True, None, None))
        collection_thread.start()

    def download_concurso_range(self):
        concurso_inicial_str = self.concurso_inicial_entry.get().strip()
        concurso_final_str = self.concurso_final_entry.get().strip()

        start_concurso = None
        end_concurso = None

        try:
            if concurso_inicial_str:
                start_concurso = int(concurso_inicial_str)
                if start_concurso <= 0:
                    messagebox.showerror("Erro de Entrada", "Concurso Inicial deve ser um número inteiro positivo.")
                    return
            
            if concurso_final_str:
                end_concurso = int(concurso_final_str)
                if end_concurso <= 0:
                    messagebox.showerror("Erro de Entrada", "Concurso Final deve ser um número inteiro positivo.")
                    return

            if start_concurso is None and end_concurso is None:
                messagebox.showerror("Erro de Entrada", "Por favor, insira um Concurso Inicial ou um intervalo.")
                return
            
            if start_concurso is not None and end_concurso is None:
                end_concurso = start_concurso
            elif start_concurso is None and end_concurso is not None:
                messagebox.showwarning("Aviso", "Apenas Concurso Final preenchido. Baixando apenas este concurso.")
                start_concurso = end_concurso
            
            if start_concurso is not None and end_concurso is not None and start_concurso > end_concurso:
                messagebox.showerror("Erro de Entrada", "Concurso Inicial não pode ser maior que o Concurso Final.")
                return

            self._set_ui_state(current_operation="collecting")
            collection_thread = threading.Thread(target=self._run_collection_logic, args=(False, start_concurso, end_concurso))
            collection_thread.start()

        except ValueError:
            messagebox.showerror("Erro de Entrada", "Por favor, insira números inteiros válidos para os concursos.")
            self._set_ui_state(current_operation="idle")

    def _run_collection_logic(self, auto_mode, start_concurso=None, end_concurso=None):
        try:
            self.update_log("Iniciando o processo de coleta de dados.")
            self.processing_results_text.config(state='normal')
            self.processing_results_text.delete('1.0', tk.END) 
            self.processing_results_text.config(state='disabled')
            self.root.update_idletasks()
            
            df_existente = pd.DataFrame()
            if os.path.exists(EXCEL_HISTORICO_FILE):
                try:
                    df_existente = pd.read_excel(EXCEL_HISTORICO_FILE, engine='openpyxl')
                    df_existente['Concurso'] = pd.to_numeric(df_existente['Concurso'], errors='coerce').fillna(0).astype(int)
                    self.update_log(f"Arquivo existente '{EXCEL_HISTORICO_FILE}' carregado com {len(df_existente)} registros.")
                except Exception as e:
                    self.update_log(f"AVISO: Não foi possível carregar o arquivo Excel existente. Iniciando sem dados prévios. Erro: {e}")
                    df_existente = pd.DataFrame()

            self.last_concurso_local = df_existente['Concurso'].max() if not df_existente.empty else 0
            self.last_local_concurso_label.config(text=str(self.last_concurso_local))
            self.root.update_idletasks()

            concursos_a_coletar = []
            if auto_mode:
                self.max_concurso_online = get_latest_concurso_online_from_list(self)
                self.last_online_concurso_label.config(text=str(self.max_concurso_online))
                self.root.update_idletasks()

                if self.max_concurso_online == 0:
                    self.update_log("ERRO: Não foi possível determinar o último concurso online. Tente baixar um concurso específico.")
                    messagebox.showerror("Erro de Coleta", "Não foi possível determinar o último concurso online. Tente baixar um concurso específico.")
                    self.data_downloaded = False 
                    return
                
                # Certifique-se de que self.last_concurso_local é um número inteiro
                if not isinstance(self.last_concurso_local, int):
                    self.last_concurso_local = 0 # Define como 0 se não for um inteiro válido

                if self.max_concurso_online > self.last_concurso_local:
                    for i in range(self.last_concurso_local + 1, self.max_concurso_online + 1):
                        concursos_a_coletar.append(i)
                else:
                    self.update_log("Seu arquivo local já está atualizado com o último concurso online.")
                    messagebox.showinfo("Coleta Concluída", "Seu arquivo local já está atualizado.")
                    self.data_downloaded = True 
                    return
            else: 
                if start_concurso is not None and end_concurso is not None:
                    # Converte os concursos existentes para um conjunto para busca rápida
                    existing_concursos_set = set(df_existente['Concurso'].values) if not df_existente.empty else set()

                    for i in range(start_concurso, end_concurso + 1):
                        if i not in existing_concursos_set:
                            concursos_a_coletar.append(i)
                        else:
                            self.update_log(f"Concurso {i} já existe no arquivo local. Pulando.")
                    if not concursos_a_coletar:
                        self.update_log(f"Todos os concursos no intervalo {start_concurso}-{end_concurso} já existem localmente.")
                        messagebox.showinfo("Concursos Existentes", f"Todos os concursos no intervalo {start_concurso}-{end_concurso} já estão presentes.")
                        self.data_downloaded = True 
                        return
                    self.update_log(f"Modo de intervalo selecionado. Coletando concursos de {start_concurso} a {end_concurso}.")
                else:
                    self.update_log("Nenhum concurso ou intervalo válido fornecido no modo manual.")
                    self.data_downloaded = False
                    return

            if not concursos_a_coletar:
                self.update_log("Nenhum novo concurso para baixar ou nenhum intervalo foi especificado.")
                self.status_label.config(text="Status: Concluído (Nenhum novo dado)", fg="blue")
                if not df_existente.empty:
                    self.df_dados = df_existente.copy()
                    self.update_data_display()
                    self.data_downloaded = True 
                else:
                    self.data_downloaded = False
                return

            self.update_log(f"Preparando para baixar {len(concursos_a_coletar)} novos concursos.")

            novos_resultados_lista = []
            erros_parsing = []

            for i, concurso_numero in enumerate(concursos_a_coletar):
                url = f"{URL_BASE_CONCURSO}{concurso_numero}"
                self.url_current_label.config(text=url)
                self.update_log(f"Coletando dados do concurso {concurso_numero}...")
                
                dados = coletar_dados_concurso(url, concurso_numero, self)
                novos_resultados_lista.append(dados)

                if dados['Erro'] != 'Nenhum':
                    erros_parsing.append({'Concurso': concurso_numero, 'Erro': dados['Erro'], 'URL': url})

                if (i + 1) % 10 == 0 or (i + 1) == len(concursos_a_coletar):
                    self.update_log(f"Progresso: {i+1}/{len(concursos_a_coletar)} concursos processados.")

                time.sleep(0.5)

            if novos_resultados_lista:
                df_novos_resultados = pd.DataFrame(novos_resultados_lista)
                
                if not df_existente.empty:
                    df_final = pd.concat([df_existente, df_novos_resultados], ignore_index=True)
                    df_final.drop_duplicates(subset=['Concurso'], keep='last', inplace=True)
                else:
                    df_final = df_novos_resultados

                self.df_dados = realizar_calculos_e_salvar(df_final)
                self.update_data_display()
                self.last_concurso_local = self.df_dados['Concurso'].max() 
                self.last_local_concurso_label.config(text=str(self.last_concurso_local))
                self.update_processing_results(f"Novos dados para o(s) concurso(s) {', '.join(map(str, concursos_a_coletar))} foram adicionados/atualizados.")
                self.data_downloaded = True 
            else:
                self.update_log("\nNenhum novo concurso para salvar ou atualizar.")
                self.data_downloaded = False 

            if erros_parsing:
                df_erros = pd.DataFrame(erros_parsing)
                erros_file = os.path.join(os.path.dirname(EXCEL_HISTORICO_FILE), 'erros_parsing_mega_sena.xlsx')
                df_erros.to_excel(erros_file, index=False)
                self.update_log(f"AVISO: Foram encontrados erros de parsing em alguns concursos. Detalhes em '{erros_file}'")
            
            self.update_log("✅ Processo de download e atualização de dados concluído!")
            self.status_label.config(text="Status: Concluído!", fg="green")
            messagebox.showinfo("Coleta Concluída", "Dados da Mega-Sena atualizados com sucesso!")

        except Exception as e:
            self.update_log(f"ERRO CRÍTICO NO PROCESSO: {e}")
            self.status_label.config(text="Status: ERRO!", fg="red")
            messagebox.showerror("Erro Crítico", f"Ocorreu um erro inesperado durante a coleta: {e}")
            self.data_downloaded = False 
        finally:
            self._set_ui_state(current_operation="idle")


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
        nome = _os.path.basename(script_path).replace("/", "_").replace("\\", "_")
        done = _os.path.join(self._cache_dir(), nome + ".done")
        if not _os.path.exists(done):
            return False
        t_done = _os.path.getmtime(done)
        # historico como referencia de "dados novos"
        raiz = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
        for ref in [
            _os.path.join(raiz, "pre_processados", "dados_brutos", "historico_mega_sena.xlsx"),
            _os.path.join(raiz, "pre_processados", "dados_brutos", "saida_tratada.xlsx"),
            _os.path.join(raiz, "dados_sena", "historico_mega_sena.xlsx"),
        ]:
            if _os.path.exists(ref) and _os.path.getmtime(ref) > t_done:
                return False  # dados novos => precisa reprocessar
        return True

    def _marcar_etapa_feita(self, script_path):
        import os as _os
        nome = _os.path.basename(script_path).replace("/", "_").replace("\\", "_")
        done = _os.path.join(self._cache_dir(), nome + ".done")
        try:
            with open(done, "w", encoding="utf-8") as _f:
                _f.write(__import__("datetime").datetime.now().isoformat())
        except Exception:
            pass

    def _execute_ml_stage(self, stage_name, scripts):
        """
        Função auxiliar para executar uma sequência de scripts ML.
        """
        self.update_log(f"--- Iniciando Etapa: {stage_name} ---")
        self.processing_results_text.config(state='normal')
        self.processing_results_text.delete('1.0', tk.END) # Limpa resultados anteriores
        self.processing_results_text.config(state='disabled')
        self.root.update_idletasks()

        success = True
        # Cria uma cópia do ambiente atual e adiciona PYTHONIOENCODING
        env_with_utf8 = os.environ.copy()
        env_with_utf8['PYTHONIOENCODING'] = 'utf-8'

        for step_name, script_path in scripts:
            # [CACHE-TODOS v1] pula se ja rodou e o historico nao mudou
            if self._etapa_em_cache(script_path):
                self.update_log(f"\n[CACHE] '{step_name}' ja foi processado (dados sem mudanca) — pulando.")
                self.update_processing_results(f"[CACHE] {step_name}: ja feito, pulando.")
                continue

            self.update_log(f"\n[ETA] Executando: {step_name} ({script_path})...")
            self.update_processing_results(f"Executando {step_name}...")
            
            if not os.path.exists(script_path):
                self.update_log(f"❌ ERRO: O arquivo do módulo '{step_name}' não foi encontrado em '{script_path}'.")
                self.update_processing_results(f"❌ Falha: Script '{script_path}' não encontrado.")
                success = False
                break

            try:
                result = subprocess.run([sys.executable, script_path], 
                                        capture_output=True, text=True, check=True, 
                                        encoding='utf-8', errors='replace', env=env_with_utf8) # Passa o ambiente modificado
                
                self.update_log(f"--- {step_name} Concluído. ---")
                self._marcar_etapa_feita(script_path)  # [CACHE-TODOS v1]
                self.update_log(f"Saída de {step_name}:\n{result.stdout}")
                if result.stderr:
                    self.update_log(f"Erros de {step_name} (stderr):\n{result.stderr}")
                    self.update_processing_results(f"⚠️ {step_name} executado com warnings/erros (ver logs).")
                else:
                    self.update_processing_results(f"✅ {step_name} concluído com sucesso.")

            except subprocess.CalledProcessError as e:
                self.update_log(f"\n❌ ERRO FATAL ao executar o script '{script_path}': {e.cmd}")
                self.update_log(f"Código de Saída: {e.returncode}")
                self.update_log(f"Saída Padrão:\n{e.stdout}")
                self.update_log(f"Erro Padrão:\n{e.stderr}")
                self.update_processing_results(f"❌ Erro na etapa {step_name}: {e.stderr if e.stderr else e.stdout}. Verifique o log.")
                success = False
                break
            except FileNotFoundError:
                self.update_log(f"\n❌ ERRO: O comando 'python' ou o script '{script_path}' não foi encontrado.")
                self.update_processing_results(f"❌ Falha: Comando 'python' ou script '{script_path}' não encontrado.")
                success = False
                break
            except Exception as e:
                self.update_log(f"\n❌ ERRO INESPERADO ao executar '{script_path}': {e}")
                self.update_processing_results(f"❌ Falha inesperada em '{script_path}': {e}.")
                success = False
                break
        
        if success:
            self.update_log(f"\n✅ Etapa '{stage_name}' concluída com sucesso!")
            messagebox.showinfo(f"Etapa '{stage_name}' Concluída", f"A etapa '{stage_name}' foi concluída com sucesso!")
        else:
            self.update_log(f"\n🛑 Etapa '{stage_name}' falhou. Verifique os logs acima para detalhes.")
            messagebox.showerror(f"Etapa '{stage_name}' Falhou", f"A etapa '{stage_name}' falhou. Verifique o log para detalhes.")
        
        return success


    def _run_calculos(self):
        if not self.data_downloaded:
            messagebox.showwarning("Dados Ausentes", "Por favor, baixe os dados da Mega Sena primeiro.")
            return

        self._set_ui_state(current_operation="calculating")
        calculation_thread = threading.Thread(target=self._perform_sequential_calculations_wrapper)
        calculation_thread.start()

    def _perform_sequential_calculations_wrapper(self):
        """Wrapper para a sequência de cálculos iniciais."""
        scripts = [
            ("Cálculos Lunares", "src/core/CalculosLunaresCompletosSP20h.py"),
            ("Análise de Tendências", "src/ml/analise/Machine_Learning_tracking_tendencias.py"),
            ("Super Cálculos", "src/ml/preprocess/Machine_Learning_SuperCalculos.py"),
            ("Super Cálculos Extra", "src/ml/preprocess/Machine_Learning_SuperCalculos_Extra.py")
        ]
        success = self._execute_ml_stage("Cálculos Iniciais", scripts)
        self.calculations_complete = success
        # Após os cálculos, verifica se 'saida_tratada.xlsx' foi gerado/atualizado
        self._check_saida_tratada_file() # Re-verifica o arquivo
        self._set_ui_state(current_operation="idle") # Reabilita a UI

    def _run_processar_dados(self):
        # A condição de habilitação já está em _set_ui_state, mas é bom ter uma verificação aqui também
        if not (self.data_downloaded and self.saida_tratada_ready):
            messagebox.showwarning("Pré-requisito", "Por favor, baixe os dados da Mega Sena e/ou execute a etapa de 'Cálculos' para garantir que 'saida_tratada.xlsx' esteja pronto.")
            return
        
        self._set_ui_state(current_operation="processing_data")
        processing_thread = threading.Thread(target=self._perform_data_processing_wrapper)
        processing_thread.start()

    def _perform_data_processing_wrapper(self):
        """Wrapper para a etapa de Processamento de Dados (Etapa 1 e Etapa 3)."""
        # Scripts de processamento e engenharia de features que atualizam dados_final.pkl
        scripts = [
            ("Carregamento e Validação de Dados", "src/ml/preprocess/Machine_Learning_carrega_dados.py"),
            ("Pré-processamento de Dados", "src/ml/preprocess/Machine_Learning_pre_processa_dados.py"),
            ("Análise de Padrões", "src/ml/analise/Machine_Learning_analisa_padroes.py"),
            ("Detecção de Períodos Ocultos e Padrões Temporais", "src/ml/analise/Machine_Learning_detectar_periodos.py"),
            ("Análise de Entropia e Aleatoriedade", "src/ml/analise/Machine_Learning_analise_entropia.py"),
            ("Análise de Posicionamento 3D na Matriz", "src/ml/analise/Machine_Learning_analise_posicional_3d.py"),
            ("Análise de Regimes Estatísticos por Valor Acumulado", "src/ml/analise/Machine_Learning_analisar_regimes.py"),
            ("Análise de Inferência Causal (Granger Causality)", "src/ml/analise/Machine_Learning_analise_causal.py"),
            ("Análise Estrutural da Grade (SuperGrid) Organização espacial dos números na cartela", "src/ml/analise/Machine_Learning_analise_estrutural_superGrid.py"),
            ("Análise Estrutural Avançada (Metafísica) Padrões ocultos e simbólicos nos sorteios", "src/ml/analise/Machine_Learning_analise_estrutural_avancada_metafisica.py"),
            ("Análise Estrutural Avançada (Cósmica) Conexões astrológicas e ressonâncias universais", "src/ml/analise/Machine_Learning_analise_estrutural_avancada_cosmica.py"),
            ("Análise Estrutural Avançada (Consolidada) Unifica análises avançadas para Machine Learning", "src/ml/analise/Machine_Learning_analise_estrutural_avancada_consolidada.py"),
        ]

        success = self._execute_ml_stage("Processamento de Dados e Engenharia de Features", scripts)
        self.data_processed = success
        self._set_ui_state(current_operation="idle")


    def _run_treinar(self):
        if not self.data_processed:
            messagebox.showwarning("Pré-requisito", "Por favor, execute a etapa de 'Processar Dados' primeiro.")
            return

        self._set_ui_state(current_operation="training_model")
        training_thread = threading.Thread(target=self._perform_model_training_wrapper)
        training_thread.start()


    def _perform_model_training_wrapper(self):
        """Wrapper para a etapa de Treinamento de Modelo (Etapa 4)."""
        scripts = [
            # ("Análise Estrutural da Grade (SuperGrid) Organização espacial dos números na cartela", "src/ml/analise/Machine_Learning_analise_estrutural_superGrid.py"),
            # ("Análise Estrutural Avançada (Metafísica) Padrões ocultos e simbólicos nos sorteios",  "src/ml/analise/Machine_Learning_analise_estrutural_avancada_metafisica.py"),
            # ("Análise Estrutural Avançada (Cósmica) Conexões astrológicas e ressonâncias universais", "src/ml/analise/Machine_Learning_analise_estrutural_avancada_cosmica.py"),
            # ("Análise Estrutural Avançada (Consolidada) Unifica análises avançadas para Machine Learning",  "src/ml/analise/Machine_Learning_analise_estrutural_avancada_consolidada.py"),
            ("Modelagem de Aprendizado (Random Forest e Gradient Boosting)", "src/ml/modelos/Machine_Learning_modelo_aprendizado.py"),
            ("Aprendizado Sequencial (Modelos LSTM)", "src/ml/modelos/Machine_Learning_aprendizado_sequencial.py"),
        ]
        success = self._execute_ml_stage("Treinamento de Modelos de IA", scripts)
        self.model_trained = success
        self._set_ui_state(current_operation="idle")



    def _execute_ml_stage(self, etapa_nome, scripts):
        # [FIX] Nao trava no primeiro erro: script que falha e PULADO e os
        # demais continuam. Retorna True se ao menos um rodou.
        total = len(scripts); ok = 0; falhas = []
        for descricao, script_path in scripts:
            print(f"[ETA] Executando: {script_path} ({descricao})...")
            try:
                _run_subprocess_streaming([sys.executable] + str(script_path).split(), check=True)
                ok += 1
            except Exception as e:
                print(f"[AVISO] '{descricao}' falhou ({e}). Pulando e seguindo.")
                falhas.append(descricao)
                continue
        if falhas:
            print(f"[RESUMO] {etapa_nome}: {ok}/{total} OK. Falharam: {', '.join(falhas)}")
        else:
            print(f"[RESUMO] {etapa_nome}: todos os {total} scripts OK.")
        return ok > 0


    def _run_ai(self):
        if not self.model_trained:
            messagebox.showwarning("Pré-requisito", "Por favor, execute a etapa de 'Treinar Modelo' primeiro.")
            return

        self._set_ui_state(current_operation="generating_games")
        ai_thread = threading.Thread(target=self._perform_game_generation_wrapper)
        ai_thread.start()

    def _perform_game_generation_wrapper(self):
        """Wrapper para a etapa de Geração de Jogos (IA) (Etapa 5)."""
        scripts = [
            # ("Geração de Hipóteses", "src/chutes/Machine_Learning_gerar_hipoteses.py"), # Script com caminho vazio no orquestrador
            ("Sistema de Memória Estratégica de Hipóteses", "src/ml/hipoteses/Machine_Learning_memoria_estrategica_hipoteses.py"),
            ("Meta-Ensemble/Seleção de Hipóteses", "src/ml/hipoteses/Machine_Learning_meta_ensemble_hipoteses.py"),
        ]
        success = self._execute_ml_stage("Geração e Refinamento de Jogos (IA)", scripts)
        self.games_generated = success
        self._set_ui_state(current_operation="idle")

    def _run_debate_ia(self):
        """
        Função para o novo botão "Debate entre IAs".
        Inicia um debate entre as inteligências artificiais.
        """
        if not self.games_generated:
            messagebox.showwarning("Pré-requisito", "Por favor, execute a etapa de 'Gerar Jogos (IA)' primeiro para habilitar o debate entre IAs.")
            return
        
        self._set_ui_state(current_operation="debating_ia")
        self.update_log("Função 'Debate entre IAs' acionada. As IAs estão debatendo suas hipóteses...")
        self.update_processing_results("Iniciando debate de IAs...")

        # Inicia uma nova thread para o debate da IA
        debate_thread = threading.Thread(target=self._perform_debate_ia_wrapper)
        debate_thread.start()

    def _perform_debate_ia_wrapper(self):
        """Wrapper para a etapa de Debate de IAs."""
        scripts = [
            ("Debate entre IAs", "src/chutes/Machine_Learning_debate_ai.py"),
        ]
        success = self._execute_ml_stage("Debate entre IAs", scripts)
        # Não há uma flag específica para o debate, mas podemos considerar que ele conclui a etapa
        self._set_ui_state(current_operation="idle")

    def _run_relatorios(self):
        if not self.model_trained: # Relatórios podem ser gerados após o treinamento, mesmo sem jogos gerados ainda
            messagebox.showwarning("Pré-requisito", "Por favor, execute a etapa de 'Treinar Modelo' primeiro.")
            return

        self._set_ui_state(current_operation="generating_reports")
        reports_thread = threading.Thread(target=self._perform_report_generation_wrapper)
        reports_thread.start()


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

    def _run_lab_dinamica(self):
        """Botao LAB DINAMICA — roda o Laboratorio de Dinamica Complexa."""
        self._set_ui_state(current_operation="mega_formula_running")
        t = threading.Thread(target=self._perform_lab_dinamica_wrapper)
        t.start()

    def _perform_lab_dinamica_wrapper(self):
        scripts = [
            ("LAB DINAMICA - espelho de pastas (corrige historicos duplicados)",
             "src/sincronizar_pastas_espelho.py"),
            ("LAB DINAMICA - 5 modulos de sistemas dinamicos (com surrogate)",
             "src/mega_lab_dinamica_complexa.py"),
            ("LAB DINAMICA - pendulo triplo (3 bracos quente/mediano/frio)",
             "src/mega_pendulo_triplo.py"),
            ("LAB DINAMICA - 10 modulos extras M6-M15 (campo vetorial, TDA, Kuramoto, etc)",
             "src/mega_lab_modulos_extras.py"),
            ("LAB DINAMICA - experimento geometria (15 modelos de M por concurso)",
             "src/experimento_geometria_m1.py"),
            ("LAB DINAMICA - familias geometricas (classificacao por forma)",
             "src/familias_geometricas_vetor2.py"),
            ("LAB DINAMICA - persistencia topologica TDA (H0/H1/H2)",
             "src/persistencia_topologica_tda3.py"),
            ("LAB DINAMICA - padroes automaticos 4 niveis",
             "src/padroes_automaticos_4_niveis4.py"),
            ("LAB DINAMICA - quase planetas (campo de potencial + particulas)",
             "src/mega_formula_5_quase_planetas.py"),
            ("LAB DINAMICA - ondulacoes (superposicao de ondas)",
             "src/mega_formula_6_ondulacoes.py"),
            ("LAB DINAMICA - dezenas oscilantes (osciladores acoplados)",
             "src/mega_formula_7_dezenas_oscilantes.py"),
            ("LAB DINAMICA - linguagem geometrica (molas acopladas)",
             "src/mega_formula_8_linguagem_geometrica.py"),
            ("LAB DINAMICA - particula direcional (campo vetorial por casa)",
             "src/mega_formula_particula_direcional9.py"),
            ("LAB DINAMICA - vetores de movimento (30 estrategias em 4 fases)",
             "src/mega_formula_vetores_movimento10.py"),
            ("LAB DINAMICA - reestrutura vetorial + campo de influencia",
             "src/reestrutura_vetorial_campo_influencia_11.py"),
            ("LAB DINAMICA - motor de refinamento por camadas (MRC)",
             "src/motor_refinamento_camadas12.py"),
            ("LAB DINAMICA - benchmark honesto (compara todas as estrategias)",
             "src/mega_benchmark_estrategias.py"),
            ("LAB DINAMICA - META 3 IAs (15+9) + RESULTADOS.xlsx",
             "src/mega_meta_resultados.py"),
            ("LAB DINAMICA - MATRIZ historica universal (12 tecnicas + IA + espelho)",
             "src/mega_chutes_historicos_universal.py"),
            ("LAB DINAMICA - exploracao avancada (set-cover + espelho pos)",
             "src/mega_exploracao_avancada.py"),
            ("LAB DINAMICA - filtro ANTI-PAR (achado: pares nao repetem)",
             "src/mega_filtro_antipar.py"),
            ("LAB DINAMICA - chutes historicos POR TECNICA (abas proprias)",
             "src/mega_chutes_por_tecnica.py"),
            ("LAB DINAMICA - META-ANALISE das 52 fontes (le uma a uma e cruza)",
             "src/mega_meta_analise_fontes.py"),
            ("LAB DINAMICA - FONTE 57: formula certa POR PERIODO (regime)",
             "src/mega_fonte_por_periodo.py"),
            ("LAB DINAMICA - SERIES TEMPORAIS (janelas, regimes, especialistas)",
             "src/mega_series_temporais.py"),
            ("LAB DINAMICA - SUPER-IA (stacking que aprende com todas)",
             "src/mega_super_ia.py"),
            ("LAB DINAMICA - TECNICA FABLE (refino honesto treino/validacao)",
             "src/mega_tecnica_fable.py"),
            ("LAB DINAMICA - matriz META (15+9) historica",
             "src/mega_meta_matriz_historica_v2.py"),
            ("LAB DINAMICA - META 3 IAs v3 (refinadora)",
             "src/mega_meta_3ias_v3.py"),
            ("LAB DINAMICA - residuo/engenharia reversa",
             "src/mega_residuo_engenharia_reversa.py"),
            ("LAB DINAMICA - caca-padroes de hipoteses (espelho/fluxo)",
             "src/mega_caca_padroes_hipoteses.py"),
            ("LAB DINAMICA - reordenador fluxo duplo",
             "src/mega_reordenador_fluxo_duplo.py"),
            ("LAB DINAMICA - SELETOR FINO (corte 12 -> 6+6 por perfil de regime)",
             "src/mega_seletor_fino.py"),
            ("LAB DINAMICA - desenhos historicos (cartela por jogo: real vs chutes)",
             "src/mega_desenhos_historicos.py"),
            ("LAB DINAMICA - RESULTADO.xlsx (nata da nata: max 5 + 20 historicos)",
             "src/mega_resultado_nata.py"),
            ("LAB DINAMICA - 30 estrategias dos vetores em matrizes 6x20",
             "src/mega_vetores_matriz20.py"),
            ("LAB DINAMICA - PAR FINAL (2 linhas de 6 - meta do Doug)",
             "src/mega_par_final.py"),
            ("LAB DINAMICA - corretor de vies de soma (descoberta nos dados)",
             "src/mega_corretor_vies_soma.py"),
            ("LAB DINAMICA - regenera TESTES_AGRUPAMENTO.xlsx (arquivo orfao)",
             "src/mega_testes_agrupamento.py"),
            ("LAB DINAMICA - pintor de acertos (amarelo em todos os Excels)",
             "src/mega_pintar_acertos.py"),
        ]
        success = self._execute_ml_stage("LAB DINAMICA", scripts)
        try:
            if success:
                messagebox.showinfo("LAB DINAMICA",
                    "Laboratorio de Dinamica Complexa concluido.\n\n"
                    "Veja no CHUTES_MEGA_SENA.xlsx:\n"
                    "  - LAB_Dinamica_Resumo (veredito dos 5 modulos)\n"
                    "  - LAB_Dinamica_Chute (chute de consenso)\n"
                    "  - LAB_Dinamica_Backtest (acerto por concurso)\n\n"
                    "E o relatorio em Resultado/relatorio_lab_dinamica.md")
        except Exception:
            pass
        self._set_ui_state(current_operation="idle")


    def _perform_arch_final_wrapper(self):
        """[ARCH] Ultima etapa: roda a serie ARCH-HYPOTHESIS (o subsistema
        cientifico limpo) - rastreio forward a prova de vazamento, as 63
        tecnicas externas com Bonferroni, e o OTIMIZADOR DE PAYOUT (a unica
        vantagem real). Sai na tela, por ultimo, com o melhor jogo e exemplo."""
        scripts = [
            ("ARCH - RASTREIO FORWARD REAL (chute congelado vs sorteios reais 3033+)",
             "arch_modulo25_rastreio.py --rastreio"),
            ("ARCH - COBERTURA FORWARD (o grupo combinado fecha os 6?)",
             "arch_modulo25_rastreio.py --cobertura"),
            ("ARCH - 63 TECNICAS (ranking honesto com Bonferroni)",
             "arch_modulo26_tecnicas.py --ranking"),
            ("ARCH - MELHOR COMBINACAO das tecnicas (sinergia real?)",
             "arch_modulo26_tecnicas.py --combo"),
            ("ARCH - OTIMIZADOR DE PAYOUT (o melhor jogo: divide menos se ganhar)",
             "arch_modulo26_tecnicas.py --payout"),
            ("ARCH - RASTREIO DE CONTEXTO (data/dia/lua/premio por concurso)",
             "arch_modulo25_rastreio.py --contexto"),
            ("ARCH - DETECTOR DE LEAK (gabarito escondido)",
             "arch_modulo27_leak_detector.py"),
            ("ARCH - VALIDA acertos (grupo/6) + ENGENHARIA REVERSA das vitorias",
             "arch_modulo28_engenharia_reversa.py --tudo"),
            ("ARCH - GRUPO ~36 por periodo (treino/teste, honesto)",
             "arch_modulo29_grupo_formacao.py --K 36 --familia VET"),
            ("ARCH - PAR PAYOUT (perfil de acumulo: 2 jogos + grupo cobertura)",
             "arch_modulo30_payout_par.py --tudo"),
            ("ARCH - VARIAVEL LATENTE (analise fatorial: a 'conta invisivel' e ruido?)",
             "arch_modulo33_latente.py --k 5 --K 36"),
            ("ARCH - CHUTE DO PROXIMO CONCURSO (com aviso honesto)",
             "arch_modulo25_rastreio.py --chute"),
        ]
        return self._execute_ml_stage("ARCH-HYPOTHESIS (serie final)", scripts)

    # [EXECUTAR_TUDO] executa todos os botoes em sequencia, esperando cada um
    def _log_executar_tudo(self, msg):
        # log thread-safe: agenda a escrita na thread da GUI
        try:
            self.root.after(0, lambda m=msg: self.update_log(m))
        except Exception:
            try:
                print(msg)
            except Exception:
                pass

    def _sincronizar_github(self):
        """Botao SINCRONIZAR GITHUB - commita e envia o codigo para o repo del."""
        import threading, subprocess
        def job():
            raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            repo = os.path.join(raiz, "del")
            if not os.path.isdir(os.path.join(repo, ".git")):
                self.root.after(0, lambda: self.update_log("[ERRO] Pasta do repo nao encontrada: " + repo))
                return
            passos = [
                ["git", "add", "-A"],
                ["git", "-c", "user.name=douglascorreacavasso",
                 "-c", "user.email=37070745+douglascorreacavasso@users.noreply.github.com",
                 "commit", "-m", "Sincronizacao pelo App da Mega"],
                ["git", "push", "origin", "main"],
            ]
            def log(m):
                self.root.after(0, lambda: self.update_log(m))
            log("[GITHUB] Sincronizando codigo com github.com/douglascorreacavasso/del ...")
            tudo_ok = True
            for cmd in passos:
                try:
                    r = subprocess.run(cmd, cwd=repo, capture_output=True, text=True,
                                       encoding="utf-8", errors="replace")
                    if r.returncode != 0:
                        saida = (r.stderr or r.stdout or "").strip()
                        if "nothing to commit" in saida:
                            log("[GITHUB] Nada novo para commitar (codigo ja sincronizado).")
                            continue
                        log(f"[GITHUB][ERRO] {saida[:400]}")
                        tudo_ok = False
                        break
                except FileNotFoundError:
                    log("[GITHUB][ERRO] Git nao encontrado na maquina.")
                    tudo_ok = False
                    break
            if tudo_ok:
                log("[OK] Codigo sincronizado com o GitHub (github.com/douglascorreacavasso/del).")
        threading.Thread(target=job, daemon=True).start()

    def _abrir_resultados(self):
        """Botao ABRIR RESULTADOS - abre a pasta Resultado no Explorer."""
        try:
            cam = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Resultado")
            os.makedirs(cam, exist_ok=True)
            os.startfile(cam)
            self.update_log("[OK] Pasta Resultado aberta no Explorer.")
        except Exception as e:
            self.update_log(f"[ERRO] Nao consegui abrir a pasta Resultado: {e}")

    def _run_saude(self):
        """Botao SAUDE DO SISTEMA - roda verificar_cobertura.py e mostra o diagnostico."""
        import threading, subprocess, sys
        def job():
            self.root.after(0, lambda: self.update_log("[SAUDE] Verificando cobertura e integridade das saidas..."))
            try:
                r = subprocess.run([sys.executable, "verificar_cobertura.py"],
                                   capture_output=True, text=True, encoding="utf-8", errors="replace",
                                   cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
                saida = ((r.stdout or "") + (r.stderr or "")).strip()
                for ln in saida.split("\n"):
                    if ln.strip():
                        self.root.after(0, lambda m=ln: self.update_log(m))
                self.root.after(0, lambda: self.update_processing_results(saida[-2000:]))
                self.root.after(0, lambda: self.update_log("[OK] Saude verificada. Detalhes no painel de resultados."))
            except Exception as e:
                self.root.after(0, lambda: self.update_log(f"[ERRO] Verificacao de saude falhou: {e}"))
        threading.Thread(target=job, daemon=True).start()

    def _set_barra_status(self, msg):
        """Barra de status inferior: ultima acao + hora."""
        try:
            import datetime
            hora = datetime.datetime.now().strftime("%H:%M:%S")
            curto = (msg or "").strip().split("\n")[-1][:110]
            self.barra_status.config(text=f"{hora}  |  {curto}")
        except Exception:
            pass

    def _atualizar_proximo_concurso(self):
        """Le o historico em background e mostra o proximo concurso na barra."""
        import threading
        def job():
            try:
                import pandas as _pd
                hist = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                    "pre_processados", "dados_brutos", "historico_mega_sena.xlsx")
                df = _pd.read_excel(hist, usecols=["Concurso"])
                prox = int(_pd.to_numeric(df["Concurso"], errors="coerce").max()) + 1
                self.root.after(0, lambda: self.barra_prox.config(text=f"Proximo concurso previsto: {prox}"))
            except Exception:
                self.root.after(0, lambda: self.barra_prox.config(text="Proximo concurso previsto: (verifique o historico)"))
        threading.Thread(target=job, daemon=True).start()

    def _run_executar_tudo(self, baixar=False):
        import threading, time
        def sequencia():
            t0 = time.time()
            self._erros_tudo = 0
            etapas = [
                ("Calculos",         getattr(self, "_perform_sequential_calculations_wrapper", None)),
                ("Processar Dados",  getattr(self, "_perform_data_processing_wrapper", None)),
                ("Treinar Modelo",   getattr(self, "_perform_model_training_wrapper", None)),
                ("Gerar Jogos (IA)", getattr(self, "_perform_game_generation_wrapper", None)),
                ("Debate entre IAs", getattr(self, "_perform_debate_ia_wrapper", None)),
                ("Gerar Relatorios", getattr(self, "_perform_report_generation_wrapper", None)),
                ("Mega Formula",     getattr(self, "_perform_mega_formula_wrapper", None)),
                ("MEGA ANALISE",     getattr(self, "_perform_mega_analise_wrapper", None)),
                ("LAB DINAMICA",     getattr(self, "_perform_lab_dinamica_wrapper", None)),
                # [ARCH] SEMPRE por ULTIMO: a serie cientifica limpa + payout.
                ("ARCH-HYPOTHESIS (serie final: rastreio + 63 tecnicas + payout)",
                                     getattr(self, "_perform_arch_final_wrapper", None)),
            ]
            total = len([e for e in etapas if e[1]])
            feito = 0
            for i, (rotulo, wrapper) in enumerate(etapas, 1):
                if wrapper is None:
                    self._log_executar_tudo(f"[EXECUTAR TUDO] pulando {rotulo} (nao encontrado)")
                    continue
                feito += 1
                self._log_executar_tudo(f"\n[EXECUTAR TUDO] {feito}/{total} -> {rotulo}...")
                self.root.after(0, lambda f=feito, t=total, r=rotulo: self.lbl_progresso_tudo.config(
                    text=f"EXECUTAR TUDO: etapa {f}/{t} - {r}..."))
                try:
                    wrapper()   # roda e ESPERA terminar (chamada sincrona nesta thread)
                except Exception as e:
                    self._log_executar_tudo(f"[EXECUTAR TUDO] ERRO em {rotulo}: {e}")
                    self._erros_tudo = getattr(self, "_erros_tudo", 0) + 1
            dt = int(time.time() - t0)
            self._log_executar_tudo(f"\n[EXECUTAR TUDO] === TUDO CONCLUIDO em {dt}s ({feito} etapas) ===")
            _erros = getattr(self, "_erros_tudo", 0)
            self.root.after(0, lambda: self.lbl_progresso_tudo.config(
                text=f"EXECUTAR TUDO concluido em {dt}s - {feito} etapas, {_erros} com erro",
                fg=("#1A7A3A" if _erros == 0 else "#AA0000")))
            if getattr(self.root, "_auto_tudo_ativo", False):  # [AUTO-TUDO]
                self._log_executar_tudo("[AUTO-TUDO] App fecha em 3s; o pos-processamento do App da Mega.bat continua...")
                self.root.after(3000, self.root.destroy)
            try:
                from tkinter import messagebox
                if not getattr(self.root, "_auto_tudo_ativo", False):  # [AUTO-TUDO] sem pop-up no modo automatico
                    self.root.after(0, lambda: messagebox.showinfo("Executar Tudo",
                    f"TUDO CONCLUIDO!\n\n{feito} etapas executadas em sequencia.\nTempo total: {dt}s"))
            except Exception:
                pass
            try:
                self.root.after(0, lambda: self._set_ui_state(current_operation="idle"))
            except Exception:
                pass

        try:
            self._set_ui_state(current_operation="calculating")
        except Exception:
            pass
        threading.Thread(target=sequencia, daemon=True).start()

    def _run_refresh_sem_baixar(self):
        # Roda a mesma sequencia SEM baixar nada — para testar ajustes de codigo.
        self._run_executar_tudo(baixar=False)


    def _run_atualizar_dados(self):
        """Botao ATUALIZAR DADOS — busca resultados novos online."""
        self._set_ui_state(current_operation="mega_formula_running")
        t = threading.Thread(target=self._perform_atualizar_wrapper)
        t.start()

    def _perform_atualizar_wrapper(self):
        # [TETO] respeita o campo 'Concurso Final' da tela: se preenchido, o
        # atualizador NAO baixa alem dele — o Doug controla ate onde avancar
        # e nao 'fica perdido' com o historico correndo na frente da analise.
        cmd = "src/mega_atualizar_dados.py"
        try:
            teto_txt = self.entry_concurso_final.get().strip()
            if teto_txt.isdigit():
                cmd = f"src/mega_atualizar_dados.py --ate {int(teto_txt)}"
                print(f"[TETO] Concurso Final preenchido: baixando so ate {teto_txt}.")
            else:
                # [CONFIRMA] campo vazio = sem teto. Confirma antes de baixar
                # tudo, pra voce nunca ser surpreendido pelo historico avancar.
                if not messagebox.askyesno(
                        "ATUALIZAR DADOS",
                        "O campo 'Concurso Final' esta VAZIO.\n\n"
                        "SIM  = baixar TUDO ate o concurso mais recente online\n"
                        "NAO  = cancelar, para voce preencher o Concurso Final\n"
                        "         e controlar ate onde o historico avanca.\n\n"
                        "Baixar tudo ate o mais recente?"):
                    print("[TETO] cancelado — preencha o Concurso Final e clique de novo.")
                    self._set_ui_state(current_operation="idle")
                    return
        except Exception:
            pass
        scripts = [
            ("ATUALIZAR DADOS - espelho de pastas (corrige historicos duplicados)",
             "src/sincronizar_pastas_espelho.py"),
            ("ATUALIZAR DADOS - busca resultados novos (Caixa + comunitarias)",
             cmd),
            ("ATUALIZAR DADOS - fluxo financeiro diario (IBOV/dolar) + cruzamento",
             "src/mega_coletor_financeiro.py"),
        ]
        success = self._execute_ml_stage("ATUALIZAR DADOS", scripts)
        try:
            messagebox.showinfo("ATUALIZAR DADOS",
                "Atualizacao concluida.\n\n"
                "Se havia concursos novos, eles foram adicionados ao historico "
                "e propagados aos modulos. Rode a Mega Formula / MEGA ANALISE de "
                "novo para recalcular com os dados novos.\n\n"
                "(Se nenhuma fonte respondeu, verifique sua internet/firewall.)")
        except Exception:
            pass
        self._set_ui_state(current_operation="idle")

    def _run_mega_analise(self):
        """Botao MEGA ANALISE — roda ETL externo + motor de dinamica de massas."""
        import os as _os
        # pre-requisito: o CSV oficial externo precisa existir
        base = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
        dir_ext = _os.path.join(base, "pre_processados", "dados_externos")
        cands = [
            _os.path.join(dir_ext, "megasena_externo_unificado.pkl"),
            _os.path.join(dir_ext, "megasena_externo_unificado.csv"),
            _os.path.join(dir_ext, "mega_sena_caixa_oficial.csv"),
            _os.path.join(dir_ext, "mega_sena-1.csv"),
        ]
        if not any(_os.path.isfile(c) for c in cands):
            messagebox.showwarning("MEGA ANALISE — dados externos ausentes",
                "Coloque o CSV oficial da Caixa (com arrecadacao/cidade/UF) em:\n\n"
                "pre_processados/dados_externos/mega_sena_caixa_oficial.csv\n\n"
                "(e o arquivo mega_sena-1.csv que voce baixou — renomeie ou deixe como esta).")
            return

        self._set_ui_state(current_operation="mega_formula_running")
        t = threading.Thread(target=self._perform_mega_analise_wrapper)
        t.start()

    def _perform_mega_analise_wrapper(self):
        """Executa ETL externo + motor MEGA ANALISE em background."""
        scripts = [
            ("MEGA ANALISE 1/2 - ETL dados externos (arrecadacao/geo)",
             "src/mega_analise_etl_externo.py"),
            ("MEGA ANALISE 2/3 - cruzamentos + palpite + backtest honesto",
             "src/mega_analise_dinamica_massas.py"),
            ("MEGA ANALISE 3/3 - matematica do caos (periodo + borboleta + hipoteses)",
             "src/mega_analise_caos.py"),
            ("MEGA ANALISE extra - chutes historicos + final (massas + caos) em abas",
             "src/mega_analise_backtest_historico.py"),
            ("MEGA ANALISE extra - mapa planetario completo (todos os planetas + signos)",
             "src/mega_analise_planetaria.py"),
        ]
        success = self._execute_ml_stage("MEGA ANALISE", scripts)
        try:
            if success:
                messagebox.showinfo("MEGA ANALISE",
                    "MEGA ANALISE concluida.\n\n"
                    "Veja no CHUTES_MEGA_SENA.xlsx as abas:\n"
                    "  - MEGA_ANALISE (palpite + zonas + fator de massa)\n"
                    "  - MEGA_ANALISE_Periodos (deriva por janela de 50)\n"
                    "  - MEGA_ANALISE_Geo (UF x renda — exploratorio)\n\n"
                    "E o relatorio honesto em Resultado/relatorio_mega_analise.md")
        except Exception:
            pass
        self._set_ui_state(current_operation="idle")

    def _run_mega_formula(self):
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
            ("Etapa 9 - Backtest walk-forward + aprendizado de hipoteses",
             "src/mega_formula_backtest_incremental.py",
             None, None),
            ("Etapa 10 - Ancora astronomica (efemerides futuras + anti-consenso)",
             "src/mega_formula_ancora_astronomica.py",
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
                "Tudo ja estava atualizado (cache). Nenhum recalculo necessario.\n\n"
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


    def _perform_report_generation_wrapper(self):
        """Wrapper para a etapa de Geração de Relatórios (Etapa 6, 7 e 8)."""
        scripts = [
            ("Avaliação de Hipóteses", "src/ml/hipoteses/Machine_Learning_avaliar_hipoteses.py"),
            ("Meta-Aprendizado e Seleção Dinâmica de Modelos", "src/ml/hipoteses/Machine_Learning_meta_aprendizado.py"),
            ("Avaliação Temporal de Hipóteses (Métricas Avançadas)", "src/ml/hipoteses/Machine_Learning_avaliar_temporal.py"),
            ("Meta-Aprendizado2 e Seleção Dinâmica de Modelos", "src/ml/modelos/Machine_Learning_modelo_analise_upper_bound.py"),
            ("Visualização Avançada", "src/ml/analise/Machine_Learning_visualizacao_avancada.py"),
            ("Geração de Relatórios Principais", "src/ml/relatorios/Machine_Learning_gerar_relatorios.py"),
        ]
        success = self._execute_ml_stage("Geração de Relatórios e Avaliação", scripts)
        self.reports_generated = success
        self._set_ui_state(current_operation="idle")

    def _run_animacao(self):
        # [VISAO] Nova janela grafica: tecnicas com formatos proprios sobre o
        # real, sobreposicao por checkbox, PLAY, salvar video (GIF) e VOLTAR.
        # Nao exige 'Processar Dados' — usa a MATRIZ_CHUTES_HISTORICA do LAB.
        try:
            import sys as _s, os as _os
            _lab = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "laboratorio")
            if _lab not in _s.path:
                _s.path.insert(0, _lab)
            from visao_tecnicas import VisaoTecnicas
            win = VisaoTecnicas(self.master if hasattr(self, "master") else None)
            try:
                win.grab_set()
            except Exception:
                pass
            return
        except Exception as e:
            print(f"[VISAO] janela nova indisponivel ({e}); tentando a antiga...")
        if not self.data_processed:
            messagebox.showwarning("Pré-requisito", "Por favor, execute a etapa de 'Processar Dados' primeiro.")
            return

        self._set_ui_state(current_operation="animating")
        anim_thread = threading.Thread(target=self._perform_animacao_wrapper)
        anim_thread.start()

    def _perform_animacao_wrapper(self):
        """Wrapper para a etapa de animação."""
        scripts = [
            ("Sistema Animação dos jogos com Graficos", "animation_window.py"),
        ]
        success = self._execute_ml_stage("Sistema de Animação", scripts)
        self._set_ui_state(current_operation="idle")

    def _run_esoteric_lab(self):
        """
        Função para o novo botão "Laboratório de Palpites Esotérico".
        Abre uma interface ou executa um módulo para análises esotéricas.
        """
        self._set_ui_state(current_operation="esoteric_lab")
        self.update_log("Função 'Laboratório de Palpites Esotérico' acionada.")
        self.update_processing_results("Resultados do Laboratório Esotérico: N/A")
        #messagebox.showinfo("Laboratório Esotérico", "Esta funcionalidade será implementada em breve!")
        self.root.after(100, lambda: self._set_ui_state(current_operation="idle"))


class TextHandler(logging.Handler):
    """Classe para redirecionar logs para um widget de texto do Tkinter."""
    def __init__(self, text_widget):
        super().__init__()
        self.text_widget = text_widget
        self.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s: %(message)s'))

    def emit(self, record):
        msg = self.format(record)
        def append_message():
            self.text_widget.config(state='normal')
            # [LOG-CORES] verde p/ OK, laranja p/ AVISO, vermelho p/ ERRO
            if not self.text_widget.tag_cget('log_ok', 'foreground'):
                self.text_widget.tag_config('log_ok', foreground='#1A7A3A')
                self.text_widget.tag_config('log_aviso', foreground='#B07000')
                self.text_widget.tag_config('log_erro', foreground='#CC0000')
            tag = None
            if '[ERRO]' in msg or 'ERRO em' in msg or 'FALHOU' in msg:
                tag = 'log_erro'
            elif '[AVISO]' in msg:
                tag = 'log_aviso'
            elif '[OK]' in msg:
                tag = 'log_ok'
            self.text_widget.insert(tk.END, msg + '\n', tag)
            self.text_widget.see(tk.END)
            self.text_widget.config(state='disabled')
        self.text_widget.after(0, append_message)

def main_app():
    root = tk.Tk()
    app = MegaSenaApp(root)
    # [AUTO-TUDO] modo automatizado: "python src/App_mega_sena_AI.py --tudo"
    # abre o App, roda o botao EXECUTAR TUDO sozinho e fecha o App no final,
    # liberando o pos-processamento do "App da Mega.bat".
    import sys as _sys
    if "--tudo" in _sys.argv:
        root._auto_tudo_ativo = True
        root.title("APP DA MEGA - MODO AUTOMATICO ATIVO (executando tudo; NAO feche)")
        root.after(1500, lambda: app._run_executar_tudo(baixar=True))
    root.mainloop()

if __name__ == "__main__":
    main_app()
