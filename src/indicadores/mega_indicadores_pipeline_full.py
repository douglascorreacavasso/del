import argparse
import os
import sys
import time
import subprocess
from pathlib import Path
import pandas as pd
from math import ceil
import psutil
from concurrent.futures import ThreadPoolExecutor, as_completed




# Lista explícita de scripts a rodar (steps suportados)
#SCRIPTS_TO_RUN = [7, 8, 9, 10, 11, 12, 13, 14]
#SCRIPTS_TO_RUN = [11]
#SCRIPTS_TO_RUN = [11,12]
#SCRIPTS_TO_RUN = [7, 8, 9, 10, 11, 12 , 13 ]
#SCRIPTS_TO_RUN = [12]
#SCRIPTS_TO_RUN = [15]
SCRIPTS_TO_RUN = [14]



def detect_number_columns(df):
    cols = [c for c in df.columns if str(c).lower() in [f"n{i}" for i in range(1, 7)]]
    if len(cols) >= 6:
        return cols[:6]
    num_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    return num_cols[:6]


# def load_dataset1(path: Path) -> pd.DataFrame:
#     if not path.exists():
#         print(f"[ERRO] Arquivo base não encontrado: {path}")
#         sys.exit(1)
#     ext = path.suffix.lower()
#     if ext in (".xlsx", ".xls", ".xlsm"):
#         df = pd.read_excel(path)
#     elif ext == ".csv":
#         df = pd.read_csv(path)
#     else:
#         raise ValueError(f"Formato não suportado: {ext}")
#     if 'concurso' not in df.columns:
#         df['concurso'] = range(1, len(df) + 1)
#     num_cols = detect_number_columns(df)
#     final_cols = ['concurso'] + num_cols if num_cols else list(df.columns)
#     return df[final_cols].copy()
def load_dataset1(path: Path) -> pd.DataFrame:
    """
    Lê o arquivo base de sorteios (dataset1).
    Aceita .xlsx, .xls, .xlsm ou .csv automaticamente.
    Se o arquivo XLSX estiver corrompido, tenta fallback CSV.
    """
    if not path.exists():
        print(f"[ERRO] Arquivo base não encontrado: {path}")
        sys.exit(1)

    ext = path.suffix.lower()
    df = None

    try:
        if ext in (".xlsx", ".xls", ".xlsm"):
            df = pd.read_excel(path)
        elif ext == ".csv":
            df = pd.read_csv(path)
        else:
            print(f"[AVISO] Extensão {ext} não reconhecida — tentando abrir como Excel/CSV automaticamente.")
            try:
                df = pd.read_excel(path)
            except Exception:
                df = pd.read_csv(path, sep=None, engine="python")
    except Exception as e:
        print(f"[AVISO] Falha ao abrir {path.name} como Excel ({e}). Tentando como CSV...")
        try:
            df = pd.read_csv(path, sep=None, engine="python")
        except Exception as e2:
            print(f"[ERRO] Não foi possível ler o arquivo nem como Excel nem como CSV: {e2}")
            sys.exit(2)

    if df is None or df.empty:
        print(f"[ERRO] Arquivo {path} está vazio ou ilegível.")
        sys.exit(2)

    # Se não houver coluna 'concurso', cria índice numérico
    if 'concurso' not in df.columns:
        df['concurso'] = range(1, len(df) + 1)

    # Detecta colunas de dezenas (n1..n6)
    num_cols = detect_number_columns(df)
    final_cols = ['concurso'] + num_cols if num_cols else list(df.columns)

    print(f"[OK] Dataset1 carregado com {len(df)} linhas e colunas {final_cols}.")
    return df[final_cols].copy()



def find_script(step_num: int):
    """Procura pelo script correspondente ao step."""
    here = Path(__file__).resolve().parent
    names = [f"mega_indicadores_debug{step_num}.py", f"mega_indicadores_debug{step_num}_pro.py"]
    candidates = []
    for n in names:
        candidates += [here / n, Path("/mnt/data") / n, Path.cwd() / n]
    for p in candidates:
        if p.exists():
            return str(p)
    return None



def run_script(script_path: str, input_path: str, outdir: str, only_list=None, timeout=None,
               cuda_device=None, omp_threads=None, env_extra=None):
    env = os.environ.copy()
    if env_extra:
        env.update(env_extra)
    # set GPU device if requested (child script must respect CUDA_VISIBLE_DEVICES)
    if cuda_device is not None:
        env['CUDA_VISIBLE_DEVICES'] = str(cuda_device)
    # control thread usage (helps evitar oversubscription)
    if omp_threads is None:
        omp_threads = str(max(1, (os.cpu_count() or 1)//2))
    env['OMP_NUM_THREADS'] = str(omp_threads)
    env['MKL_NUM_THREADS'] = str(omp_threads)
    env['NUMEXPR_NUM_THREADS'] = str(omp_threads)

    cmd = [sys.executable, script_path, "--input", str(input_path), "--outdir", str(outdir)]
    if only_list:
        cmd += ["--only", ",".join(map(str, only_list))]

    print(f"[EXEC] {' '.join(cmd)}  (CUDA={env.get('CUDA_VISIBLE_DEVICES')}, OMP={env['OMP_NUM_THREADS']})")
    if not Path(script_path).exists():
        print(f"[ERRO] Caminho de script inválido: {script_path}")
        return 4, "", "invalid_path"

    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
        # try elevate child process priority
        try:
            pchild = psutil.Process(proc.pid)
            if os.name == 'nt':
                pchild.nice(psutil.HIGH_PRIORITY_CLASS)
            else:
                try:
                    pchild.nice(-5)  # menos agressivo que -20 para reduzir necessidade de root
                except Exception:
                    pass
        except Exception as e:
            print(f"[AVISO] Não foi possível ajustar prioridade do processo filho: {e}")

        try:
            out, err = proc.communicate(timeout=timeout)
            ret = proc.returncode
        except subprocess.TimeoutExpired:
            proc.kill()
            out, err = proc.communicate()
            print(f"[ERRO] Timeout ao executar {script_path}")
            return 2, out or "", err or "timeout"

    except PermissionError as e:
        print(f"[ERRO] Permissão negada ao executar {script_path}: {e}")
        return 4, "", str(e)
    except Exception as e:
        print(f"[ERRO] Falha interna ao executar {script_path}: {e}")
        return 4, "", str(e)

    elapsed = None  # se quiser medir, pode usar time.time()
    print(f"[DONE] {script_path} (exit={ret})")
    return ret, out or "", err or ""

from math import ceil

def chunk_list(lst, chunk_size):
    for i in range(0, len(lst), chunk_size):
        yield lst[i:i+chunk_size]


def check_dataset_progress(dataset1: pd.DataFrame, step_output: Path) -> dict:
    status = {
        "exists": step_output.exists(),
        "total_dataset1": len(dataset1),
        "total_dataset2": 0,
        "faltantes": [],
        "precisa_recalcular": True
    }
    if not step_output.exists():
        return status
    try:
        ext = step_output.suffix.lower()
        if ext in (".xlsx", ".xls", ".xlsm"):
            df2 = pd.read_excel(step_output)
        elif ext == ".csv":
            df2 = pd.read_csv(step_output)
        else:
            print(f"[AVISO] Formato não reconhecido ({ext}). Será recalculado.")
            return status
    except Exception as e:
        print(f"[ERRO] Falha ao ler {step_output.name}: {e}")
        return status
    if 'concurso' not in df2.columns:
        print(f"[AVISO] Arquivo {step_output.name} sem coluna 'concurso'.")
        return status
    total1 = len(dataset1)
    total2 = int(df2['concurso'].nunique())
    faltantes = sorted(set(dataset1['concurso']) - set(df2['concurso']))
    status.update({
        "total_dataset2": total2,
        "faltantes": faltantes,
        "precisa_recalcular": False if len(faltantes) < total1 else True
    })
    status['exists'] = True
    return status


def ask_user_recalc_once(total1: int, total2: int) -> bool:
    """Pergunta apenas uma vez se deve recalcular tudo ou apenas os novos."""
    print(f"\n[INFO] Comparativo geral:")
    print(f" → Total dataset1: {total1}")
    print(f" → Já calculado (no primeiro step encontrado): {total2}")
    if total1 == total2:
        resp = input("Todos os concursos já estão calculados. Recalcular tudo? (Y/N): ").strip().lower()
        return resp == "y"
    else:
        novos = total1 - total2
        resp = input(f"{novos} concursos novos detectados. Recalcular tudo (Y) ou apenas novos (N)? ").strip().lower()
        return resp == "y"


def main():


    try:
        import psutil
        psutil.Process(os.getpid()).nice(psutil.HIGH_PRIORITY_CLASS if os.name == 'nt' else -10)
        print("✅ Prioridade do pipeline elevada (nível alto).")
    except Exception as e:
        print(f"[AVISO] Não foi possível definir prioridade alta global: {e}")

    start = time.time()  # <-- insira AQUI (antes da chamada)

    # parser.add_argument("--parallel", action="store_true", help="Executar steps independentes em paralelo")
    # parser = argparse.ArgumentParser(description="Pipeline inteligente para steps 7..14.")
    # parser.add_argument("--input", "-i", default="dados_sena/saida_tratada.xlsx", help="Arquivo de entrada (Excel/CSV)")
    # parser.add_argument("--outdir", "-o", default="./saida", help="Diretório de saída")
    # parser.add_argument("--steps", "-s", default=None, help="Steps para executar, ex: '7,8,9'")
    # parser.add_argument("--timeout", type=int, default=None, help="Timeout por step (segundos)")
    # args = parser.parse_args()

    parser = argparse.ArgumentParser(description="Pipeline inteligente para steps 7..14.")
    parser.add_argument("--input", "-i", default="dados_sena/saida_tratada.xlsx", help="Arquivo de entrada (Excel/CSV)")
    parser.add_argument("--outdir", "-o", default="./saida", help="Diretório de saída")
    parser.add_argument("--steps", "-s", default=None, help="Steps para executar, ex: '7,8,9'")
    parser.add_argument("--timeout", type=int, default=None, help="Timeout por step (segundos)")
    parser.add_argument("--parallel", action="store_true", help="Executar steps independentes em paralelo")  # ✅ aqui
    args = parser.parse_args()


    input_path = Path(args.input).resolve()
    outdir = Path(args.outdir).resolve()
    outdir.mkdir(parents=True, exist_ok=True)

    dataset1 = load_dataset1(input_path)

    steps = SCRIPTS_TO_RUN
    if args.steps:
        try:
            steps = [int(s.strip()) for s in args.steps.split(",") if s.strip()]
        except Exception:
            pass

    log_path = outdir / "mega_indicadores_pipeline_log.txt"
    with open(log_path, "a", encoding="utf-8") as logf:
        logf.write(f"=== Pipeline iniciado em {time.asctime()} ===\n")
        logf.write(f"Input: {input_path}\nOutdir: {outdir}\nSteps: {steps}\n\n")

    overall_status = 0
    recalc_decision = None  # guarda a escolha do usuário (True=recalcular tudo / False=apenas novos)



    if args.parallel:
        print(f"[MODO PARALELO] Executando {len(steps)} steps simultaneamente.")
        with ThreadPoolExecutor(max_workers=min(len(steps), os.cpu_count())) as ex:
            futures = {ex.submit(run_script, find_script(step), str(input_path), str(outdir)): step for step in steps}
            for f in as_completed(futures):
                step = futures[f]
                code, out, err = f.result()
                if code != 0:
                    print(f"[ERRO] Step {step} retornou código {code}.")
    else:

        for step in steps:
            expected_pro = outdir / f"mega_debug_step{step}_pro_df2.xlsx"
            expected_basic = outdir / f"mega_debug_step{step}_df2.xlsx"
            expected = expected_pro if expected_pro.exists() else expected_basic

            status = check_dataset_progress(dataset1, expected)
            script_path = find_script(step)

            if script_path is None:
                print(f"[ERRO] Script para step {step} não encontrado. Pulando.")
                overall_status = 4
                continue

            if not expected.exists():
                print(f"[NOVO] Step {step} será executado integralmente.")
                code, out, err = run_script(script_path, str(input_path), str(outdir), only_list=None, timeout=args.timeout)
            else:
                # só pergunta uma vez (no primeiro step encontrado)
                if recalc_decision is None:
                    recalc_decision = ask_user_recalc_once(status['total_dataset1'], status['total_dataset2'])
                recalc = recalc_decision

                if recalc:
                    print(f"[AÇÃO] Recalculando tudo para Step {step}.")
                    code, out, err = run_script(script_path, str(input_path), str(outdir), only_list=None, timeout=args.timeout)
                # else:
                #     if len(status['faltantes']) == 0:
                #         print(f"[SKIP] Step {step}: Nenhum novo concurso encontrado. Pulando.\n")
                #         continue
                #     else:
                #         print(f"[INCREMENTAL] Step {step}: {len(status['faltantes'])} novos concursos serão processados.")
                #         code, out, err = run_script(script_path, str(input_path), str(outdir), only_list=status['faltantes'], timeout=args.timeout)


                if len(status['faltantes']) == 0:
                    print(f"[SKIP] Step {step}: Nenhum novo concurso encontrado. Pulando.\n")
                    continue
                else:
                    total_falt = len(status['faltantes'])
                    cpu_count = os.cpu_count() or 4
                    chunk_size = max(1, min(200, ceil(total_falt / cpu_count)))
                    chunks = list(chunk_list(status['faltantes'], chunk_size))
                    print(f"[INCREMENTAL ⏩] Step {step}: {total_falt} faltantes → {len(chunks)} chunks (≈{chunk_size}/chunk)")

                    results = []
                    with ThreadPoolExecutor(max_workers=min(cpu_count, len(chunks))) as ex:
                        futs = []
                        for idx, ch in enumerate(chunks):
                            futs.append(ex.submit(run_script, script_path, str(input_path), str(outdir),
                                                only_list=ch, timeout=args.timeout))
                        for f in as_completed(futs):

                            print(f"[CHUNK OK] Step {step} - Chunk concluído ({len(ch)}) concursos.")

                            code, out, err = f.result()
                            results.append((code, out, err))
                            if code != 0:
                                print(f"[ERRO] Um dos chunks retornou código {code}. Veja logs.")


            # ⏱️ <<< E ADICION   E ESTA LINHA LOGO DEPOIS DE TUDO
            print(f"[TEMPO] Step {step} finalizado em {time.time() - start:.1f}s.")




            with open(log_path, "a", encoding="utf-8") as logf:
                logf.write(f"--- STEP {step} ---\nScript: {script_path}\nExit: {code}\n")
                if out: logf.write("STDOUT:\n" + out + "\n")
                if err: logf.write("STDERR:\n" + err + "\n")
                logf.write("\n\n")

            if code != 0:
                print(f"[ERRO] Step {step} retornou código {code}. Ver log: {log_path}")
                overall_status = code

    print("=" * 70)
    print("🏁 PIPELINE FINALIZADO.")
    print(f"Logs: {log_path}")
    print("=" * 70)
    sys.exit(overall_status if overall_status != 0 else 0)


if __name__ == "__main__":
    main()
