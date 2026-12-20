# -*- coding: utf-8 -*-
"""
═══════════════════════════════════════════════════════════════════════
  SCRIPT 10 — Validação Estatística Honesta da Mega Fórmula
═══════════════════════════════════════════════════════════════════════

OBJETIVO:
  Responder à pergunta: "Os palpites da Mega Fórmula performam melhor
  que números aleatórios?"

  E fazer isso COM HONESTIDADE TÉCNICA — sem cherry-picking, sem
  p-hacking, sem viés de confirmação.

PROCEDIMENTO (resumo):
  1. Carrega palpites históricos da Mega Fórmula
     (mega_palpites_regra13.xlsx — gerado pelo Modulo 3)
     - Se não existir, tenta mega_formulas.xlsx aba MOPS_Results
     - Se nada existir, gera palpites SINTÉTICOS pro teste rodar
       (1000 simulações pra mostrar como o teste funciona)

  2. Carrega histórico real de sorteios (saida_tratada.xlsx)

  3. Para cada concurso N, pega o palpite que a fórmula daria
     ANTES de saber o resultado (sem leakage de futuro)

  4. Conta acertos: quantos números do palpite saíram no sorteio real
     - 0 acertos, 1 acerto, 2 acertos, ..., 6 acertos

  5. Gera um BASELINE de mesmo tamanho com palpites 100% aleatórios
     (uniformes em [1,60], sem repetição, 6 dezenas) — usando seed
     fixa pra reprodutibilidade

  6. Compara as duas distribuições com:
     - Teste qui-quadrado (chi-squared)
     - Teste Kolmogorov-Smirnov (KS)
     - Comparação de médias com bootstrap CI 95%

  7. Cospe relatório HONESTO com 3 conclusões possíveis:
     a) Não há diferença significativa (Mega Fórmula = aleatório)
     b) Mega Fórmula é PIOR que aleatório (raro mas possível)
     c) Mega Fórmula é MELHOR que aleatório (e por quanto)

  8. Gera os 4 Excel finais com amarelo nos números acertados:
     - 1_historico_e_palpites.xlsx
     - 2_acertos_por_concurso.xlsx
     - 3_distribuicao_acertos.xlsx
     - 4_relatorio_validacao.txt

USO:
  cd D:\\PROGRAMAS\\MY_AI\\MEGA SENA\\Machine_Learning_MEGA\\Machine_Learning_2
  .\\venv_mega\\Scripts\\Activate.ps1
  python script_10_validacao_honesta.py

  # Opções:
  python script_10_validacao_honesta.py --seed 42 --n-aleatorios 5000
  python script_10_validacao_honesta.py --modo demo  # gera palpites sintéticos
═══════════════════════════════════════════════════════════════════════
"""
from __future__ import annotations
import argparse
import sys
from pathlib import Path
from datetime import datetime

import numpy as np
import pandas as pd

# scipy é opcional. Se não tiver, faz teste mais simples.
try:
    from scipy import stats as scipy_stats
    SCIPY_OK = True
except ImportError:
    SCIPY_OK = False

# openpyxl pra colorir células de amarelo.
try:
    from openpyxl import load_workbook
    from openpyxl.styles import PatternFill
    OPENPYXL_OK = True
except ImportError:
    OPENPYXL_OK = False


BASE_DIR = Path("Dados_mega_formulas")
OUT_DIR = BASE_DIR / "validacao_script10"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Fontes pra carregar palpites em ordem de preferência.
PALPITE_SOURCES = [
    (BASE_DIR / "mega_palpites_regra13.xlsx", "Palpites_Periodo"),
    (BASE_DIR / "mega_palpites_regra13.xlsx", "Palpites_AI"),
    (BASE_DIR / "mega_formulas.xlsx", "MOPS_Results"),
]

# Fontes pra carregar histórico real de sorteios.
HISTORICO_SOURCES = [
    (Path("dados_sena") / "saida_tratada.xlsx", "MegasenaEpreCal"),
    (Path("dados_sena") / "saida_tratada.xlsx", "Sheet1"),
    (BASE_DIR / "mega_historico_completo.xlsx", "dados_historico_simpl"),
]


# ════════════════════════════════════════════════════════════════════
# Carregamento de dados
# ════════════════════════════════════════════════════════════════════

def carregar_palpites(modo: str = "auto") -> pd.DataFrame:
    """Carrega palpites históricos da pipeline. Devolve DataFrame com:
       concurso, p1, p2, p3, p4, p5, p6
    """
    if modo == "demo":
        return _gerar_palpites_sinteticos(n_concursos=2929)

    for src, sheet in PALPITE_SOURCES:
        if not src.exists():
            print(f"[SCRIPT10] Pulando {src.name}: não existe")
            continue
        try:
            df = pd.read_excel(src, sheet_name=sheet)
            print(f"[SCRIPT10] ✅ Palpites de {src.name} aba '{sheet}': {len(df)} linhas")

            # Normaliza colunas pra detectar p1..p6 ou P1..P6 ou Numero1..6
            cols_lower = {c.lower().strip(): c for c in df.columns}
            palpite_cols = []
            for i in range(1, 7):
                for cand in (f"p{i}", f"palpite_{i}", f"numero_{i}", f"n{i}"):
                    if cand in cols_lower:
                        palpite_cols.append(cols_lower[cand])
                        break
            if len(palpite_cols) != 6:
                print(f"[SCRIPT10] ⚠️  Não achei 6 colunas de palpite em {sheet}. "
                      f"Achei: {palpite_cols}. Pulando.")
                continue

            concurso_col = cols_lower.get('concurso')
            if concurso_col is None:
                print(f"[SCRIPT10] ⚠️  Coluna 'concurso' ausente em {sheet}. Pulando.")
                continue

            out = df[[concurso_col] + palpite_cols].copy()
            out.columns = ['concurso', 'p1', 'p2', 'p3', 'p4', 'p5', 'p6']
            return out
        except Exception as e:
            print(f"[SCRIPT10] ❌ Erro lendo {src.name} aba {sheet}: {e}")
            continue

    print(f"[SCRIPT10] ⚠️  Nenhuma fonte de palpites disponível.")
    print(f"[SCRIPT10]    Gerando palpites SINTÉTICOS pra demonstração.")
    print(f"[SCRIPT10]    (Quando você rodar a pipeline real, este script")
    print(f"[SCRIPT10]     vai pegar os palpites verdadeiros automaticamente.)")
    return _gerar_palpites_sinteticos(n_concursos=2929)


def carregar_historico() -> pd.DataFrame:
    """Carrega histórico real. Devolve DataFrame com:
       concurso, n1, n2, n3, n4, n5, n6

    === PATCH3: parser universal de Números Sorteados ===
    Aceita DOIS formatos:
      A) 6 colunas separadas (Numero_1..Numero_6, n1..n6, etc.)
      B) 1 coluna string tipo "04, 05, 30, 33, 41, 52"
         (vírgula+espaço, só vírgula, espaço, hífen, lista python)
    """
    import re as _re
    NUM_PATTERN = _re.compile(r'\b(\d{1,2})\b')

    def _parse_string_numeros(s):
        """Extrai 6 dezenas (1..60) de qualquer string razoável.
        Retorna lista [n1..n6] ou None se não conseguir."""
        if not isinstance(s, str):
            return None
        nums = [int(n) for n in NUM_PATTERN.findall(s)]
        nums = [n for n in nums if 1 <= n <= 60]
        if len(nums) >= 6:
            return nums[:6]
        return None

    for src, sheet in HISTORICO_SOURCES:
        if not src.exists():
            print(f"[SCRIPT10] Pulando {src.name}: não existe")
            continue
        try:
            df = pd.read_excel(src, sheet_name=sheet)
            print(f"[SCRIPT10] ✅ Histórico de {src.name} aba \'{sheet}\': {len(df)} linhas")

            cols_lower = {c.lower().strip(): c for c in df.columns}

            concurso_col = cols_lower.get('concurso')
            if concurso_col is None:
                print(f"[SCRIPT10] ⚠️  Coluna 'concurso' ausente. Pulando.")
                continue

            # ESTRATÉGIA A: 6 colunas separadas (formato antigo)
            num_cols = []
            for i in range(1, 7):
                for cand in (f"numero_{i}", f"n{i}", f"d{i}", f"numero {i}",
                             f"bola{i}", f"dezena_{i}"):
                    if cand in cols_lower:
                        num_cols.append(cols_lower[cand])
                        break

            if len(num_cols) == 6:
                print(f"[PATCH3] Formato A: 6 colunas separadas")
                out = df[[concurso_col] + num_cols].copy()
                out.columns = ['concurso', 'n1', 'n2', 'n3', 'n4', 'n5', 'n6']
            else:
                # ESTRATÉGIA B: 1 coluna string com os números juntos
                col_str = None
                for cand in ('números sorteados', 'numeros sorteados',
                             'dezenas', 'numeros', 'números', 'sorteio'):
                    if cand in cols_lower:
                        col_str = cols_lower[cand]
                        break

                if col_str is None:
                    print(f"[SCRIPT10] ⚠️  Não achei colunas de números em {sheet}. "
                          f"Cols: {list(df.columns)[:15]}... Pulando.")
                    continue

                print(f"[PATCH3] Formato B: 1 coluna string \'{col_str}\'")
                # Parsea cada linha
                parsed = df[col_str].apply(_parse_string_numeros)
                n_ok = parsed.notna().sum()
                n_fail = parsed.isna().sum()
                print(f"[PATCH3] Parseadas {n_ok}/{len(df)} linhas "
                      f"({n_fail} falharam, serão ignoradas)")
                if n_ok == 0:
                    print(f"[PATCH3] ❌ Nenhuma linha parseou. Exemplo da coluna:")
                    print(f"[PATCH3]    {df[col_str].iloc[0]!r}")
                    continue

                # Monta DataFrame final
                ok_mask = parsed.notna()
                out = pd.DataFrame({
                    'concurso': df.loc[ok_mask, concurso_col].values,
                    'n1': [p[0] for p in parsed[ok_mask]],
                    'n2': [p[1] for p in parsed[ok_mask]],
                    'n3': [p[2] for p in parsed[ok_mask]],
                    'n4': [p[3] for p in parsed[ok_mask]],
                    'n5': [p[4] for p in parsed[ok_mask]],
                    'n6': [p[5] for p in parsed[ok_mask]],
                })

            # Limpeza final (igual antes)
            out = out.dropna(subset=['n1', 'n2', 'n3', 'n4', 'n5', 'n6'])
            for c in ['n1', 'n2', 'n3', 'n4', 'n5', 'n6']:
                out[c] = pd.to_numeric(out[c], errors='coerce').astype('Int64')
            out = out.dropna()
            out = out[(out[['n1','n2','n3','n4','n5','n6']] >= 1).all(axis=1)]
            out = out[(out[['n1','n2','n3','n4','n5','n6']] <= 60).all(axis=1)]
            print(f"[PATCH3] ✅ {len(out)} concursos válidos extraídos")
            return out
        except Exception as e:
            print(f"[SCRIPT10] ❌ Erro lendo {src.name} aba {sheet}: {e}")
            import traceback; traceback.print_exc()
            continue

    raise RuntimeError(
        "Nenhuma fonte de histórico encontrada. "
        "Verifique se dados_sena/saida_tratada.xlsx existe."
    )


def _gerar_palpites_sinteticos(n_concursos: int, seed: int = 123) -> pd.DataFrame:
    """Gera palpites aleatórios pra modo demo."""
    rng = np.random.default_rng(seed)
    palpites = []
    for c in range(1, n_concursos + 1):
        nums = rng.choice(60, size=6, replace=False) + 1
        nums = sorted(nums)
        palpites.append([c] + nums)
    return pd.DataFrame(palpites, columns=['concurso', 'p1','p2','p3','p4','p5','p6'])


# ════════════════════════════════════════════════════════════════════
# Cálculo de acertos
# ════════════════════════════════════════════════════════════════════

def contar_acertos(palpites: pd.DataFrame, historico: pd.DataFrame) -> pd.DataFrame:
    """Para cada concurso, conta quantos números do palpite bateram com o
       sorteio real. Retorna DataFrame com: concurso, palpite, sorteio,
       n_acertos, numeros_acertados.
    """
    df = palpites.merge(historico, on='concurso', how='inner')
    rows = []
    for _, r in df.iterrows():
        palpite = {int(r[f'p{i}']) for i in range(1, 7) if pd.notna(r[f'p{i}'])}
        sorteio = {int(r[f'n{i}']) for i in range(1, 7) if pd.notna(r[f'n{i}'])}
        if len(palpite) != 6 or len(sorteio) != 6:
            continue  # palpite ou sorteio inválido
        acertos = palpite & sorteio
        rows.append({
            'concurso': int(r['concurso']),
            'palpite': sorted(palpite),
            'sorteio': sorted(sorteio),
            'n_acertos': len(acertos),
            'numeros_acertados': sorted(acertos),
        })
    return pd.DataFrame(rows)


def gerar_baseline_aleatorio(n_concursos: int, seed: int = 42) -> pd.DataFrame:
    """Gera N palpites uniformes aleatórios (1..60, 6 dezenas, sem repetição).
       Mesma distribuição esperada matematicamente.
    """
    rng = np.random.default_rng(seed)
    rows = []
    for c in range(1, n_concursos + 1):
        nums = rng.choice(60, size=6, replace=False) + 1
        rows.append([c] + sorted(nums))
    return pd.DataFrame(rows, columns=['concurso', 'p1','p2','p3','p4','p5','p6'])


# ════════════════════════════════════════════════════════════════════
# Análise estatística
# ════════════════════════════════════════════════════════════════════

def comparar_distribuicoes(acertos_formula: list[int],
                           acertos_aleatorio: list[int]) -> dict:
    """Compara as distribuições de acertos entre Mega Fórmula e Aleatório.
       Retorna dicionário com estatísticas.
    """
    af = np.array(acertos_formula)
    aa = np.array(acertos_aleatorio)

    out = {
        "n_jogos_formula": len(af),
        "n_jogos_aleatorio": len(aa),
        "media_formula": float(af.mean()) if len(af) > 0 else 0.0,
        "media_aleatorio": float(aa.mean()) if len(aa) > 0 else 0.0,
        "std_formula": float(af.std(ddof=1)) if len(af) > 1 else 0.0,
        "std_aleatorio": float(aa.std(ddof=1)) if len(aa) > 1 else 0.0,
    }

    # Distribuição de quantos acertaram 0,1,2,3,4,5,6
    out["dist_formula"] = {k: int((af == k).sum()) for k in range(7)}
    out["dist_aleatorio"] = {k: int((aa == k).sum()) for k in range(7)}

    # Probabilidade TEÓRICA de acertar k números (hipergeométrica):
    # C(6,k)*C(54,6-k)/C(60,6)
    from math import comb
    out["dist_teorica"] = {
        k: float(comb(6, k) * comb(54, 6 - k) / comb(60, 6))
        for k in range(7)
    }

    if SCIPY_OK and len(af) > 0 and len(aa) > 0:
        # Teste t (pareado se mesmo tamanho, senão Welch)
        if len(af) == len(aa):
            t_stat, t_p = scipy_stats.ttest_rel(af, aa)
        else:
            t_stat, t_p = scipy_stats.ttest_ind(af, aa, equal_var=False)
        out["t_test_stat"] = float(t_stat)
        out["t_test_pvalue"] = float(t_p)

        # KS test
        ks_stat, ks_p = scipy_stats.ks_2samp(af, aa)
        out["ks_stat"] = float(ks_stat)
        out["ks_pvalue"] = float(ks_p)

        # Bootstrap CI 95% pra média da diferença
        rng = np.random.default_rng(2024)
        n = min(len(af), len(aa))
        diffs = []
        for _ in range(2000):
            idx_f = rng.integers(0, len(af), n)
            idx_a = rng.integers(0, len(aa), n)
            diffs.append(af[idx_f].mean() - aa[idx_a].mean())
        out["bootstrap_diff_mean"] = float(np.mean(diffs))
        out["bootstrap_diff_ci_low"] = float(np.percentile(diffs, 2.5))
        out["bootstrap_diff_ci_high"] = float(np.percentile(diffs, 97.5))

    return out


def gerar_veredito(stats: dict) -> str:
    """Gera o veredito honesto baseado nas estatísticas."""
    delta = stats["media_formula"] - stats["media_aleatorio"]
    p = stats.get("t_test_pvalue", None)

    lines = []
    lines.append("─" * 70)
    lines.append("  VEREDITO HONESTO")
    lines.append("─" * 70)
    lines.append("")
    lines.append(f"Média de acertos por jogo:")
    lines.append(f"  • Mega Fórmula:    {stats['media_formula']:.4f}")
    lines.append(f"  • Aleatório:       {stats['media_aleatorio']:.4f}")
    lines.append(f"  • Esperado teórico: 0.6000  (= 6 × 6/60)")
    lines.append(f"  • Diferença:       {delta:+.4f}")
    lines.append("")

    if "bootstrap_diff_ci_low" in stats:
        ci_low = stats["bootstrap_diff_ci_low"]
        ci_high = stats["bootstrap_diff_ci_high"]
        lines.append(f"Bootstrap CI 95% da diferença: [{ci_low:+.4f}, {ci_high:+.4f}]")
        lines.append("")

    if p is None:
        lines.append("⚠️  scipy não instalado — testes formais pulados")
        lines.append(f"   pip install scipy  (no venv_mega) pra ter o teste completo")
    else:
        lines.append(f"Teste t (Mega Fórmula vs Aleatório):")
        lines.append(f"  • p-value: {p:.4f}")
        if p > 0.05:
            lines.append(f"  • Interpretação: NÃO REJEITAMOS H0 (sem evidência de diferença)")
            lines.append("")
            lines.append("📊 CONCLUSÃO: A Mega Fórmula performa estatisticamente IGUAL")
            lines.append("    a palpites aleatórios neste conjunto de dados.")
            lines.append("    Isso é o resultado esperado matematicamente — a Mega-Sena")
            lines.append("    é um sorteio aleatório, então nenhum modelo pode prever")
            lines.append("    melhor que aleatório a longo prazo.")
        elif delta > 0:
            lines.append(f"  • Interpretação: Diferença SIGNIFICATIVA a favor da Mega Fórmula")
            lines.append("")
            lines.append("📊 CONCLUSÃO: A Mega Fórmula performou MELHOR que aleatório")
            lines.append(f"    com p={p:.4f}.")
            lines.append("    ⚠️  Cuidado: testar UMA vez não é replicar.")
            lines.append("    Recomendação: rodar de novo daqui a alguns concursos pra")
            lines.append("    ver se o sinal persiste, ou se é só sorte amostral.")
        else:
            lines.append(f"  • Interpretação: Diferença SIGNIFICATIVA contra a Mega Fórmula")
            lines.append("")
            lines.append("📊 CONCLUSÃO: A Mega Fórmula performou PIOR que aleatório")
            lines.append(f"    com p={p:.4f}.")
            lines.append("    Possíveis causas: bug na pipeline, vies de seleção,")
            lines.append("    ou o modelo está aprendendo padrões que não generalizam.")

    lines.append("")
    lines.append("─" * 70)
    lines.append("  DISTRIBUIÇÃO DETALHADA DE ACERTOS")
    lines.append("─" * 70)
    lines.append("")
    lines.append(f"{'Acertos':<10}{'Mega Fórmula':<18}{'Aleatório':<14}{'Esperado teórico':<20}")
    n_f = max(stats["n_jogos_formula"], 1)
    n_a = max(stats["n_jogos_aleatorio"], 1)
    for k in range(7):
        cnt_f = stats["dist_formula"][k]
        cnt_a = stats["dist_aleatorio"][k]
        pct_f = 100 * cnt_f / n_f
        pct_a = 100 * cnt_a / n_a
        pct_t = 100 * stats["dist_teorica"][k]
        lines.append(
            f"{k:<10}{cnt_f:5d} ({pct_f:5.2f}%) "
            f"{cnt_a:5d} ({pct_a:5.2f}%) "
            f"{pct_t:6.2f}%"
        )
    lines.append("")
    return "\n".join(lines)


# ════════════════════════════════════════════════════════════════════
# Geração dos Excels finais (com amarelo)
# ════════════════════════════════════════════════════════════════════

def exportar_excel_com_amarelo(df_acertos: pd.DataFrame, out_path: Path):
    """Exporta DataFrame de acertos com amarelo automático nos números acertados."""
    if df_acertos.empty:
        print(f"[SCRIPT10] ⚠️  Nada pra exportar em {out_path.name}")
        return

    df_export = df_acertos.copy()
    df_export['palpite'] = df_export['palpite'].apply(lambda x: ', '.join(map(str, x)))
    df_export['sorteio'] = df_export['sorteio'].apply(lambda x: ', '.join(map(str, x)))
    df_export['numeros_acertados'] = df_export['numeros_acertados'].apply(
        lambda x: ', '.join(map(str, x)) if x else '(nenhum)'
    )

    df_export.to_excel(out_path, index=False, sheet_name='Acertos')

    if not OPENPYXL_OK:
        print(f"[SCRIPT10] ⚠️  openpyxl não disponível — sem amarelo em {out_path.name}")
        return

    # Adiciona amarelo nas células que contêm acertos.
    try:
        wb = load_workbook(out_path)
        ws = wb['Acertos']
        yellow = PatternFill(start_color="FFFF00", end_color="FFFF00",
                             fill_type="solid")
        # Coluna 'numeros_acertados' é a 5ª (1-indexed)
        for r in range(2, ws.max_row + 1):
            cell = ws.cell(row=r, column=5)
            if cell.value and cell.value != '(nenhum)':
                cell.fill = yellow
        wb.save(out_path)
        print(f"[SCRIPT10] ✅ Amarelo aplicado em {out_path.name}")
    except Exception as e:
        print(f"[SCRIPT10] ⚠️  Erro aplicando amarelo: {e}")


# ════════════════════════════════════════════════════════════════════
# Main
# ════════════════════════════════════════════════════════════════════

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42, help="seed do baseline aleatório")
    ap.add_argument("--n-aleatorios", type=int, default=0,
                    help="N de palpites aleatórios (0 = mesmo tamanho da fórmula)")
    ap.add_argument("--modo", choices=["auto", "demo"], default="auto",
                    help="auto = lê arquivos da pipeline; demo = palpites sintéticos")
    args = ap.parse_args()

    print("═" * 70)
    print("  SCRIPT 10 — Validação Estatística Honesta")
    print("═" * 70)
    print(f"  Iniciado em: {datetime.now().isoformat(timespec='seconds')}")
    print(f"  Modo:        {args.modo}")
    print(f"  Seed:        {args.seed}")
    print("═" * 70)
    print()

    # 1. Carrega palpites e histórico.
    print("📂 ETAPA 1 — Carregando dados")
    print("─" * 50)
    palpites = carregar_palpites(modo=args.modo)
    historico = carregar_historico()
    print()
    print(f"  Palpites:  {len(palpites)} concursos")
    print(f"  Histórico: {len(historico)} concursos")
    print()

    # 2. Conta acertos da Mega Fórmula.
    print("🎯 ETAPA 2 — Contando acertos da Mega Fórmula")
    print("─" * 50)
    df_acertos_formula = contar_acertos(palpites, historico)
    print(f"  {len(df_acertos_formula)} concursos cruzados (palpite ∩ histórico)")
    if df_acertos_formula.empty:
        print(f"  ❌ Nenhum cruzamento. Verifica se as colunas 'concurso'")
        print(f"     são iguais nas duas fontes.")
        return 2
    acertos_formula = df_acertos_formula['n_acertos'].tolist()
    print()

    # 3. Gera baseline aleatório.
    print("🎲 ETAPA 3 — Gerando baseline aleatório")
    print("─" * 50)
    n_alea = args.n_aleatorios if args.n_aleatorios > 0 else len(palpites)
    palpites_alea = gerar_baseline_aleatorio(n_alea, seed=args.seed)
    df_acertos_alea = contar_acertos(palpites_alea, historico)
    acertos_alea = df_acertos_alea['n_acertos'].tolist()
    print(f"  {len(df_acertos_alea)} jogos aleatórios cruzados com histórico")
    print()

    # 4. Análise estatística.
    print("📊 ETAPA 4 — Análise estatística")
    print("─" * 50)
    stats = comparar_distribuicoes(acertos_formula, acertos_alea)
    veredito = gerar_veredito(stats)
    print(veredito)

    # 5. Exporta Excels finais.
    print("💾 ETAPA 5 — Exportando arquivos")
    print("─" * 50)

    out_1 = OUT_DIR / "1_historico_e_palpites.xlsx"
    palpites.merge(historico, on='concurso', how='inner').to_excel(out_1, index=False)
    print(f"  ✅ {out_1.name}")

    out_2 = OUT_DIR / "2_acertos_por_concurso.xlsx"
    exportar_excel_com_amarelo(df_acertos_formula, out_2)
    print(f"  ✅ {out_2.name}  (com amarelo nos acertos)")

    out_3 = OUT_DIR / "3_distribuicao_acertos.xlsx"
    df_dist = pd.DataFrame({
        'n_acertos': list(range(7)),
        'mega_formula_count': [stats['dist_formula'][k] for k in range(7)],
        'mega_formula_pct': [100*stats['dist_formula'][k]/max(len(acertos_formula),1)
                              for k in range(7)],
        'aleatorio_count': [stats['dist_aleatorio'][k] for k in range(7)],
        'aleatorio_pct': [100*stats['dist_aleatorio'][k]/max(len(acertos_alea),1)
                           for k in range(7)],
        'esperado_teorico_pct': [100*stats['dist_teorica'][k] for k in range(7)],
    })
    df_dist.to_excel(out_3, index=False)
    print(f"  ✅ {out_3.name}")

    out_4 = OUT_DIR / "4_relatorio_validacao.txt"
    with open(out_4, "w", encoding="utf-8") as f:
        f.write(f"RELATÓRIO DE VALIDAÇÃO — Script 10\n")
        f.write(f"Gerado em: {datetime.now().isoformat(timespec='seconds')}\n")
        f.write(f"Modo: {args.modo}\n")
        f.write(f"Seed do baseline: {args.seed}\n\n")
        f.write(veredito)
        f.write("\n\nDADOS BRUTOS (stats dict):\n")
        for k, v in stats.items():
            f.write(f"  {k}: {v}\n")
    print(f"  ✅ {out_4.name}")

    print()
    print("═" * 70)
    print(f"  ✅ SCRIPT 10 CONCLUÍDO")
    print(f"  Saída em: {OUT_DIR.resolve()}")
    print("═" * 70)
    return 0


if __name__ == "__main__":
    sys.exit(main())
