# -*- coding: utf-8 -*-
"""
═══════════════════════════════════════════════════════════════════════
  MAPA DO PROJETO MEGA — Análise Estrutural Completa
═══════════════════════════════════════════════════════════════════════

OBJETIVO:
  Mapear TUDO que existe no projeto antes de qualquer ação. Criar
  uma "raio-X" completa pra decidir o que reorganizar.

GERA 4 RELATÓRIOS:

  1. ARVORE_PROJETO.txt
     - Árvore visual de pastas com tamanhos
     - Ignora venv, __pycache__, .git automaticamente
     - Marca tipos de arquivo importantes (xlsx, py, csv, txt, json, npz, pkl)

  2. EXCEL_INVENTARIO.xlsx
     - Lista TODOS os .xlsx com:
       • Caminho
       • Tamanho (KB)
       • Data de modificação
       • Nº de abas e seus nomes
       • Linhas × colunas por aba
       • Colunas (primeiras 15)

  3. SCRIPTS_DEPENDENCIAS.txt
     - Para cada .py, mostra:
       • Quais arquivos LÊ (read_excel, read_csv, np.load, joblib.load)
       • Quais arquivos ESCREVE (to_excel, to_csv, np.save, joblib.dump)
     - Detecta órfãos: arquivos gerados que ninguém usa
     - Detecta dependências quebradas: scripts que leem arquivos inexistentes

  4. SUGESTAO_ORGANIZACAO.txt
     - Análise de duplicatas (mesmo conteúdo, nomes diferentes)
     - Arquivos potencialmente obsoletos (gerados há muito tempo)
     - Sugestão de estrutura organizada

USO:
  cd D:\\PROGRAMAS\\MY_AI\\MEGA SENA\\Machine_Learning_MEGA\\Machine_Learning_2
  .\\venv_mega\\Scripts\\Activate.ps1
  python mapa_projeto.py

  Opções (todas opcionais):
    --root PATH         Pasta raiz (default: pasta atual)
    --max-depth 5       Profundidade máxima (default: 6)
    --quick             Modo rápido (não abre Excel pra ler abas)
    --output PASTA      Onde salvar relatórios (default: ./mapa_projeto/)

OUTPUT:
  ./mapa_projeto/
    ARVORE_PROJETO.txt
    EXCEL_INVENTARIO.xlsx
    SCRIPTS_DEPENDENCIAS.txt
    SUGESTAO_ORGANIZACAO.txt
    RESUMO_EXECUTIVO.txt          ← LEIA ESSE PRIMEIRO
═══════════════════════════════════════════════════════════════════════
"""
from __future__ import annotations
import sys
import os
import re
import argparse
import hashlib
from pathlib import Path
from datetime import datetime
from collections import defaultdict, Counter

import pandas as pd
from openpyxl import load_workbook


# Pastas a ignorar (sempre)
IGNORAR_PASTAS = {
    'venv', 'venv_mega', '__pycache__', '.git', '.idea', '.vscode',
    'node_modules', '.pytest_cache', 'site-packages', '.ipynb_checkpoints',
    'dist', 'build', '.tox',
}

# Extensões importantes
EXT_IMPORTANTES = {
    '.xlsx': '📊', '.xls': '📊', '.csv': '📋', '.tsv': '📋',
    '.py': '🐍', '.ipynb': '📓',
    '.txt': '📄', '.log': '📜', '.md': '📝',
    '.json': '🔧', '.yaml': '🔧', '.yml': '🔧',
    '.npz': '🔢', '.npy': '🔢', '.pkl': '🥒', '.joblib': '🥒',
    '.h5': '🧠', '.keras': '🧠', '.pt': '🧠', '.pth': '🧠',
    '.db': '🗄️', '.sqlite': '🗄️',
    '.png': '🖼️', '.jpg': '🖼️',
}

# Padrões pra detectar I/O em scripts Python
RE_READ_EXCEL = re.compile(r"read_excel\s*\(\s*['\"]([^'\"]+\.xlsx?)['\"]", re.IGNORECASE)
RE_READ_CSV = re.compile(r"read_csv\s*\(\s*['\"]([^'\"]+\.(?:csv|tsv))['\"]", re.IGNORECASE)
RE_WRITE_EXCEL = re.compile(r"to_excel\s*\(\s*['\"]?([^'\"\)]+\.xlsx?)['\"]?", re.IGNORECASE)
RE_WRITE_CSV = re.compile(r"to_csv\s*\(\s*['\"]?([^'\"\)]+\.(?:csv|tsv))['\"]?", re.IGNORECASE)
RE_NP_LOAD = re.compile(r"np\.load\s*\(\s*['\"]([^'\"]+\.np[yz])['\"]", re.IGNORECASE)
RE_NP_SAVE = re.compile(r"np\.savez?\s*\(\s*['\"]?([^'\"\)]+\.np[yz])['\"]?", re.IGNORECASE)
RE_PICKLE_LOAD = re.compile(r"(?:pickle|joblib)\.load\s*\(\s*['\"]?([^'\"\)]+\.(?:pkl|joblib))['\"]?", re.IGNORECASE)
RE_PICKLE_DUMP = re.compile(r"(?:pickle|joblib)\.dump\s*\([^,]+,\s*['\"]?([^'\"\)]+\.(?:pkl|joblib))['\"]?", re.IGNORECASE)
RE_PATH_LITERAL = re.compile(r"['\"]([\w\-\.\\/]+\.(?:xlsx?|csv|tsv|json|txt|npz?|pkl|joblib|h5|keras|db|sqlite))['\"]", re.IGNORECASE)


def fmt_size(bytes_: int) -> str:
    """Formata tamanho em KB/MB/GB."""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if bytes_ < 1024:
            return f"{bytes_:.1f}{unit}"
        bytes_ /= 1024
    return f"{bytes_:.1f}TB"


def deve_ignorar(path: Path) -> bool:
    """Decide se pasta/arquivo deve ser ignorado."""
    return any(p in IGNORAR_PASTAS for p in path.parts)


# ════════════════════════════════════════════════════════════════════
# 1. ÁRVORE DE PASTAS
# ════════════════════════════════════════════════════════════════════

def gerar_arvore(root: Path, max_depth: int = 6) -> tuple[str, dict]:
    """Gera árvore visual + estatísticas."""
    lines = []
    stats = {
        'total_files': 0,
        'total_dirs': 0,
        'total_size': 0,
        'by_ext': Counter(),
        'size_by_ext': defaultdict(int),
    }

    def _walk(path: Path, depth: int = 0, prefix: str = ""):
        if deve_ignorar(path):
            return
        if depth > max_depth:
            lines.append(prefix + "└── ... (profundidade máxima)")
            return

        try:
            entries = sorted(
                path.iterdir(),
                key=lambda p: (not p.is_dir(), p.name.lower())
            )
        except PermissionError:
            lines.append(prefix + "❌ (sem permissão)")
            return

        # Filtra ignorados
        entries = [e for e in entries if not deve_ignorar(e)]

        for i, entry in enumerate(entries):
            is_last = (i == len(entries) - 1)
            connector = "└── " if is_last else "├── "

            if entry.is_dir():
                stats['total_dirs'] += 1
                # Conta arquivos dentro pra mostrar resumo
                try:
                    n_inside = sum(1 for f in entry.rglob('*')
                                   if f.is_file() and not deve_ignorar(f))
                except (PermissionError, OSError):
                    n_inside = '?'
                lines.append(f"{prefix}{connector}📁 {entry.name}/  "
                            f"({n_inside} arquivos)")
                next_prefix = prefix + ("    " if is_last else "│   ")
                _walk(entry, depth + 1, next_prefix)
            else:
                try:
                    size = entry.stat().st_size
                except OSError:
                    size = 0
                ext = entry.suffix.lower()
                emoji = EXT_IMPORTANTES.get(ext, '  ')

                stats['total_files'] += 1
                stats['total_size'] += size
                stats['by_ext'][ext] += 1
                stats['size_by_ext'][ext] += size

                lines.append(
                    f"{prefix}{connector}{emoji} {entry.name}  "
                    f"({fmt_size(size)})"
                )

    lines.append(f"📂 {root.resolve()}")
    _walk(root)

    return "\n".join(lines), stats


# ════════════════════════════════════════════════════════════════════
# 2. INVENTÁRIO DE EXCEL
# ════════════════════════════════════════════════════════════════════

def inventariar_excel(root: Path, quick: bool = False) -> list[dict]:
    """Lista todos os Excel + abas + dimensões."""
    inventario = []

    excels = [f for f in root.rglob('*.xlsx')
              if not deve_ignorar(f) and not f.name.startswith('~$')]
    excels += [f for f in root.rglob('*.xls')
               if not deve_ignorar(f) and not f.name.startswith('~$')]

    print(f"  Encontrados {len(excels)} Excel. Lendo...")

    for i, xl_path in enumerate(excels):
        try:
            stat = xl_path.stat()
            entry = {
                'arquivo': str(xl_path.relative_to(root)),
                'pasta': str(xl_path.parent.relative_to(root))
                          if xl_path.parent != root else '.',
                'nome': xl_path.name,
                'tamanho_kb': round(stat.st_size / 1024, 1),
                'modificado': datetime.fromtimestamp(stat.st_mtime).strftime('%Y-%m-%d %H:%M'),
                'abas': [],
                'erro': None,
            }

            if quick:
                # Só pega lista de abas, sem ler conteúdo
                try:
                    wb = load_workbook(xl_path, read_only=True, data_only=False)
                    entry['abas'] = [{'nome': s, 'linhas': '?', 'colunas': '?',
                                       'cols_preview': []} for s in wb.sheetnames]
                    wb.close()
                except Exception as e:
                    entry['erro'] = f"abertura falhou: {e}"
            else:
                # Modo completo: lê dimensões + colunas
                try:
                    xl = pd.ExcelFile(xl_path)
                    for sheet in xl.sheet_names:
                        try:
                            df = pd.read_excel(xl_path, sheet_name=sheet)
                            cols = list(df.columns)
                            entry['abas'].append({
                                'nome': sheet,
                                'linhas': df.shape[0],
                                'colunas': df.shape[1],
                                'cols_preview': cols[:15],
                                'todas_colunas': cols,
                            })
                        except Exception as e:
                            entry['abas'].append({
                                'nome': sheet,
                                'linhas': 0, 'colunas': 0,
                                'cols_preview': [],
                                'erro': str(e)[:100]
                            })
                except Exception as e:
                    entry['erro'] = f"leitura falhou: {e}"

            inventario.append(entry)
            if (i + 1) % 5 == 0:
                print(f"    {i+1}/{len(excels)} processados...")

        except Exception as e:
            inventario.append({
                'arquivo': str(xl_path),
                'erro': f"falha geral: {e}"
            })

    return inventario


def exportar_inventario_excel(inventario: list[dict], out: Path):
    """Salva inventário como Excel multi-aba."""
    rows_principal = []
    rows_abas = []
    rows_colunas = []

    for entry in inventario:
        if entry.get('erro') and not entry.get('abas'):
            rows_principal.append({
                'arquivo': entry.get('arquivo', '?'),
                'pasta': entry.get('pasta', '?'),
                'tamanho_kb': entry.get('tamanho_kb', 0),
                'modificado': entry.get('modificado', '?'),
                'n_abas': 0,
                'erro': entry['erro'],
            })
            continue

        rows_principal.append({
            'arquivo': entry['arquivo'],
            'pasta': entry['pasta'],
            'nome': entry['nome'],
            'tamanho_kb': entry['tamanho_kb'],
            'modificado': entry['modificado'],
            'n_abas': len(entry['abas']),
            'abas': ', '.join(a['nome'] for a in entry['abas'])[:200],
        })

        for aba in entry['abas']:
            rows_abas.append({
                'arquivo': entry['arquivo'],
                'aba': aba['nome'],
                'linhas': aba.get('linhas', '?'),
                'colunas': aba.get('colunas', '?'),
                'cols_preview': ', '.join(str(c) for c in aba.get('cols_preview', []))[:300],
                'erro_aba': aba.get('erro', ''),
            })

            # Aba detalhada com TODAS as colunas
            for col in aba.get('todas_colunas', aba.get('cols_preview', [])):
                rows_colunas.append({
                    'arquivo': entry['arquivo'],
                    'aba': aba['nome'],
                    'coluna': str(col),
                })

    with pd.ExcelWriter(out, engine='openpyxl') as writer:
        pd.DataFrame(rows_principal).to_excel(writer, sheet_name='1_Arquivos', index=False)
        pd.DataFrame(rows_abas).to_excel(writer, sheet_name='2_Abas', index=False)
        pd.DataFrame(rows_colunas).to_excel(writer, sheet_name='3_Colunas', index=False)


# ════════════════════════════════════════════════════════════════════
# 3. DEPENDÊNCIAS DE SCRIPTS
# ════════════════════════════════════════════════════════════════════

def analisar_scripts(root: Path) -> dict:
    """Para cada .py, detecta arquivos lidos e escritos."""
    scripts = {}
    py_files = [f for f in root.rglob('*.py') if not deve_ignorar(f)]

    print(f"  Analisando {len(py_files)} scripts Python...")

    for py in py_files:
        try:
            content = py.read_text(encoding='utf-8', errors='replace')
        except Exception:
            continue

        rel = str(py.relative_to(root))

        scripts[rel] = {
            'lê_excel': sorted(set(RE_READ_EXCEL.findall(content))),
            'lê_csv': sorted(set(RE_READ_CSV.findall(content))),
            'lê_npz': sorted(set(RE_NP_LOAD.findall(content))),
            'lê_pkl': sorted(set(RE_PICKLE_LOAD.findall(content))),
            'escreve_excel': sorted(set(RE_WRITE_EXCEL.findall(content))),
            'escreve_csv': sorted(set(RE_WRITE_CSV.findall(content))),
            'escreve_npz': sorted(set(RE_NP_SAVE.findall(content))),
            'escreve_pkl': sorted(set(RE_PICKLE_DUMP.findall(content))),
            'paths_literais': sorted(set(RE_PATH_LITERAL.findall(content)))[:30],
            'tamanho_bytes': py.stat().st_size,
            'linhas': content.count('\n') + 1,
        }

    return scripts


def gerar_relatorio_dependencias(scripts: dict, root: Path) -> str:
    """Texto humano da análise de dependências."""
    lines = []
    lines.append("═" * 70)
    lines.append("  ANÁLISE DE DEPENDÊNCIAS DE SCRIPTS")
    lines.append("═" * 70)
    lines.append(f"  Total de scripts analisados: {len(scripts)}")
    lines.append("")

    # Por script: o que lê e escreve
    for rel, info in sorted(scripts.items()):
        if not any([info['lê_excel'], info['lê_csv'], info['lê_npz'],
                     info['escreve_excel'], info['escreve_csv'], info['escreve_npz']]):
            continue  # pula scripts sem I/O detectado

        lines.append(f"📜 {rel}  ({info['linhas']} linhas)")

        if info['lê_excel']:
            lines.append(f"   📖 Lê Excel: {', '.join(info['lê_excel'][:5])}")
            if len(info['lê_excel']) > 5:
                lines.append(f"      ... +{len(info['lê_excel'])-5} mais")
        if info['lê_csv']:
            lines.append(f"   📖 Lê CSV: {', '.join(info['lê_csv'][:5])}")
        if info['lê_npz']:
            lines.append(f"   📖 Lê NPZ: {', '.join(info['lê_npz'])}")
        if info['lê_pkl']:
            lines.append(f"   📖 Lê PKL: {', '.join(info['lê_pkl'])}")
        if info['escreve_excel']:
            lines.append(f"   📝 Escreve Excel: {', '.join(info['escreve_excel'][:5])}")
        if info['escreve_csv']:
            lines.append(f"   📝 Escreve CSV: {', '.join(info['escreve_csv'][:5])}")
        if info['escreve_npz']:
            lines.append(f"   📝 Escreve NPZ: {', '.join(info['escreve_npz'])}")
        if info['escreve_pkl']:
            lines.append(f"   📝 Escreve PKL: {', '.join(info['escreve_pkl'])}")
        lines.append("")

    # Análise de quem produz o quê
    produzidos = defaultdict(list)
    consumidos = defaultdict(list)
    for rel, info in scripts.items():
        for f in info['escreve_excel'] + info['escreve_csv'] + info['escreve_npz']:
            produzidos[Path(f).name].append(rel)
        for f in info['lê_excel'] + info['lê_csv'] + info['lê_npz']:
            consumidos[Path(f).name].append(rel)

    lines.append("═" * 70)
    lines.append("  FLUXO DE DADOS (quem produz e quem consome cada arquivo)")
    lines.append("═" * 70)
    todos_arquivos = sorted(set(produzidos.keys()) | set(consumidos.keys()))
    for arq in todos_arquivos:
        prod = produzidos.get(arq, [])
        cons = consumidos.get(arq, [])
        lines.append(f"\n📦 {arq}")
        if prod:
            lines.append(f"   ⬆️  Produzido por: {', '.join(prod[:3])}"
                        + (f" ... +{len(prod)-3}" if len(prod) > 3 else ""))
        else:
            lines.append(f"   ⚠️  ÓRFÃO: ninguém produz (vem de fora?)")
        if cons:
            lines.append(f"   ⬇️  Consumido por: {', '.join(cons[:3])}"
                        + (f" ... +{len(cons)-3}" if len(cons) > 3 else ""))
        else:
            lines.append(f"   ⚠️  NÃO USADO: ninguém lê este arquivo")

    return "\n".join(lines)


# ════════════════════════════════════════════════════════════════════
# 4. DETECÇÃO DE DUPLICATAS
# ════════════════════════════════════════════════════════════════════

def detectar_duplicatas(root: Path, min_size_kb: int = 10) -> list[tuple[int, list[str]]]:
    """Detecta arquivos duplicados por hash."""
    print(f"  Procurando duplicatas (arquivos > {min_size_kb}KB)...")

    by_size = defaultdict(list)
    for f in root.rglob('*'):
        if not f.is_file() or deve_ignorar(f):
            continue
        try:
            size = f.stat().st_size
        except OSError:
            continue
        if size < min_size_kb * 1024:
            continue
        by_size[size].append(f)

    # Só hasheia arquivos que têm mesmo tamanho
    by_hash = defaultdict(list)
    for size, files in by_size.items():
        if len(files) < 2:
            continue
        for f in files:
            try:
                h = hashlib.md5()
                with open(f, 'rb') as fp:
                    while True:
                        chunk = fp.read(64 * 1024)
                        if not chunk:
                            break
                        h.update(chunk)
                by_hash[(size, h.hexdigest())].append(str(f.relative_to(root)))
            except Exception:
                pass

    return sorted(
        [(size, paths) for (size, _), paths in by_hash.items() if len(paths) >= 2],
        key=lambda x: -x[0]
    )


# ════════════════════════════════════════════════════════════════════
# 5. RESUMO EXECUTIVO
# ════════════════════════════════════════════════════════════════════

def gerar_resumo(root: Path, stats: dict, inventario: list[dict],
                  scripts: dict, duplicatas: list,
                  out_dir: Path) -> str:
    """Resumo legível pra Doug ler primeiro."""
    lines = []
    lines.append("═" * 70)
    lines.append("  📋 RESUMO EXECUTIVO — MAPA DO PROJETO")
    lines.append("═" * 70)
    lines.append(f"  Projeto: {root.resolve()}")
    lines.append(f"  Análise em: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("═" * 70)

    # Estatísticas gerais
    lines.append("\n📊 NÚMEROS GERAIS")
    lines.append(f"  • Total de arquivos: {stats['total_files']}")
    lines.append(f"  • Total de pastas: {stats['total_dirs']}")
    lines.append(f"  • Tamanho total: {fmt_size(stats['total_size'])}")
    lines.append(f"  • Scripts Python: {len(scripts)}")
    lines.append(f"  • Excel files: {len(inventario)}")

    # Top 10 extensões
    lines.append("\n📊 ARQUIVOS POR TIPO (top 10)")
    for ext, count in stats['by_ext'].most_common(10):
        size = stats['size_by_ext'].get(ext, 0)
        emoji = EXT_IMPORTANTES.get(ext, '  ')
        lines.append(f"  {emoji} {ext or '(sem ext)':<10} {count:>5} arquivos  {fmt_size(size):>10}")

    # Excel maiores
    lines.append("\n📊 TOP 10 EXCEL MAIORES")
    sorted_xl = sorted([e for e in inventario if e.get('tamanho_kb')],
                       key=lambda x: -x['tamanho_kb'])
    for entry in sorted_xl[:10]:
        n_abas = len(entry.get('abas', []))
        lines.append(f"  📊 {entry['arquivo']}  "
                    f"({entry['tamanho_kb']:.0f} KB, {n_abas} abas)")

    # Scripts maiores
    lines.append("\n📊 TOP 10 SCRIPTS MAIORES (por linhas)")
    sorted_py = sorted(scripts.items(), key=lambda x: -x[1]['linhas'])
    for rel, info in sorted_py[:10]:
        lines.append(f"  🐍 {rel}  ({info['linhas']} linhas)")

    # Duplicatas
    if duplicatas:
        lines.append(f"\n⚠️  DUPLICATAS DETECTADAS ({len(duplicatas)} grupos)")
        for size, paths in duplicatas[:5]:
            lines.append(f"  💾 {fmt_size(size)} cada — {len(paths)} cópias:")
            for p in paths:
                lines.append(f"     • {p}")
        if len(duplicatas) > 5:
            lines.append(f"  ... +{len(duplicatas) - 5} grupos a mais")
    else:
        lines.append("\n✅ Nenhuma duplicata exata detectada")

    # Órfãos / não consumidos
    produzidos = defaultdict(list)
    consumidos = defaultdict(list)
    for rel, info in scripts.items():
        for f in info['escreve_excel'] + info['escreve_csv'] + info['escreve_npz']:
            produzidos[Path(f).name].append(rel)
        for f in info['lê_excel'] + info['lê_csv'] + info['lê_npz']:
            consumidos[Path(f).name].append(rel)

    orfaos_produzidos = [arq for arq in produzidos if arq not in consumidos]
    orfaos_consumidos = [arq for arq in consumidos if arq not in produzidos]

    if orfaos_produzidos:
        lines.append(f"\n⚠️  ARQUIVOS GERADOS MAS NÃO USADOS ({len(orfaos_produzidos)})")
        for arq in orfaos_produzidos[:10]:
            lines.append(f"  📦 {arq}  (gerado por: {produzidos[arq][0]})")

    if orfaos_consumidos:
        lines.append(f"\n⚠️  ARQUIVOS LIDOS MAS SEM PRODUTOR ÓBVIO ({len(orfaos_consumidos)})")
        lines.append(f"     (podem vir de fora do projeto, ou produtor não detectado)")
        for arq in orfaos_consumidos[:10]:
            lines.append(f"  📦 {arq}")

    lines.append("")
    lines.append("═" * 70)
    lines.append("  📂 RELATÓRIOS DETALHADOS GERADOS")
    lines.append("═" * 70)
    lines.append(f"  • {out_dir / 'ARVORE_PROJETO.txt'}")
    lines.append(f"  • {out_dir / 'EXCEL_INVENTARIO.xlsx'}")
    lines.append(f"  • {out_dir / 'SCRIPTS_DEPENDENCIAS.txt'}")
    lines.append(f"  • {out_dir / 'SUGESTAO_ORGANIZACAO.txt'}")
    lines.append("")
    lines.append("  💡 PRÓXIMO PASSO: leia este resumo e os 4 arquivos acima.")
    lines.append("     Depois me diga o que quer reorganizar.")
    lines.append("═" * 70)

    return "\n".join(lines)


def gerar_sugestao_organizacao(root: Path, inventario: list[dict],
                                 scripts: dict, duplicatas: list) -> str:
    """Sugestões concretas de organização."""
    lines = []
    lines.append("═" * 70)
    lines.append("  💡 SUGESTÕES DE ORGANIZAÇÃO")
    lines.append("═" * 70)
    lines.append("")

    # Estrutura sugerida
    lines.append("📁 ESTRUTURA SUGERIDA (não aplicada — só sugestão):")
    lines.append("""
    Machine_Learning_2/
    ├── 📁 dados_brutos/         ← Inputs originais (saida_tratada, histórico)
    ├── 📁 dados_processados/    ← Arquivos intermediários da pipeline
    │   ├── 📁 ingest_block_01/  (já existe)
    │   └── 📁 modelos/          ← .npz, .pkl, .keras
    ├── 📁 saidas/               ← Arquivos finais (palpites, relatórios)
    │   ├── 📁 mega_formulas/
    │   ├── 📁 analise_real/
    │   └── 📁 validacao/
    ├── 📁 scripts/
    │   ├── 📁 pipeline/         (ORIGINAL, BLOC12, 34, 567, 89, Regra13)
    │   ├── 📁 ml/               (LSTM, hipóteses, debate)
    │   ├── 📁 utils/             (capturador, mapeador)
    │   └── 📁 patches/          (patches 1-5)
    ├── 📁 logs/                 ← mega_run_*.txt
    ├── 📁 relatorios/           ← TXT/PDF de análises
    └── 📁 backups/              ← .bak_* gerados pelos patches
    """)

    if duplicatas:
        lines.append(f"\n🗑️  ARQUIVOS DUPLICADOS QUE PODEM SER REMOVIDOS:")
        total_economia = 0
        for size, paths in duplicatas:
            economia = size * (len(paths) - 1)
            total_economia += economia
            lines.append(f"  ({fmt_size(economia)} de economia ao manter só 1):")
            for i, p in enumerate(paths):
                marca = "👍 MANTER" if i == 0 else "🗑️  duplicata"
                lines.append(f"     {marca}: {p}")
            lines.append("")
        lines.append(f"  💾 Economia total possível: {fmt_size(total_economia)}")

    # Logs antigos
    log_files = list(root.rglob('mega_run_*.txt'))
    log_files = [f for f in log_files if not deve_ignorar(f)]
    if log_files:
        sorted_logs = sorted(log_files, key=lambda f: f.stat().st_mtime)
        lines.append(f"\n📜 LOGS DE EXECUÇÃO ENCONTRADOS ({len(log_files)})")
        total_size = sum(f.stat().st_size for f in log_files)
        lines.append(f"  Tamanho total: {fmt_size(total_size)}")
        if len(log_files) > 3:
            lines.append(f"  💡 Sugestão: mover os mais antigos para 'logs/arquivados/'")
            for f in sorted_logs[:-3]:
                lines.append(f"     🗑️  Antigo: {f.relative_to(root)}  "
                            f"({fmt_size(f.stat().st_size)}, "
                            f"{datetime.fromtimestamp(f.stat().st_mtime):%Y-%m-%d %H:%M})")
        lines.append(f"  ✅ Manter os 3 mais recentes:")
        for f in sorted_logs[-3:]:
            lines.append(f"     • {f.relative_to(root)}")

    # Backups (.bak_patch*)
    backups = list(root.rglob('*.bak_patch*'))
    if backups:
        lines.append(f"\n📜 BACKUPS DE PATCHES ({len(backups)})")
        lines.append(f"  💡 Sugestão: mover para 'backups/' depois de validar a pipeline")
        for b in backups:
            lines.append(f"     • {b.relative_to(root)}  "
                        f"({fmt_size(b.stat().st_size)})")

    # Excels suspeitos (Planilha1, Planilha2, etc — possivelmente lixo)
    abas_suspeitas = []
    for entry in inventario:
        for aba in entry.get('abas', []):
            if re.match(r'^Planilha\d+$', aba['nome']):
                abas_suspeitas.append((entry['arquivo'], aba['nome'],
                                        aba.get('linhas', 0)))
    if abas_suspeitas:
        lines.append(f"\n⚠️  ABAS COM NOMES GENÉRICOS ({len(abas_suspeitas)})")
        lines.append(f"  Possivelmente cópias/lixo — verifique se são necessárias:")
        for arq, aba, linhas in abas_suspeitas[:15]:
            lines.append(f"     • {arq} → '{aba}' ({linhas} linhas)")

    return "\n".join(lines)


# ════════════════════════════════════════════════════════════════════
# Main
# ════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(description="Mapa do projeto Mega")
    parser.add_argument('--root', default='.', help='Pasta raiz')
    parser.add_argument('--max-depth', type=int, default=6,
                        help='Profundidade máxima da árvore')
    parser.add_argument('--quick', action='store_true',
                        help='Modo rápido (não lê dimensões dos Excel)')
    parser.add_argument('--output', default='mapa_projeto',
                        help='Pasta de saída')
    args = parser.parse_args()

    root = Path(args.root).resolve()
    out_dir = Path(args.output).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    print("═" * 70)
    print("  📋 MAPA DO PROJETO MEGA")
    print("═" * 70)
    print(f"  Raiz:     {root}")
    print(f"  Saída:    {out_dir}")
    print(f"  Modo:     {'rápido' if args.quick else 'completo'}")
    print("═" * 70)

    # 1. Árvore
    print("\n[1/5] 🌲 Gerando árvore de pastas...")
    arvore_str, stats = gerar_arvore(root, max_depth=args.max_depth)
    (out_dir / "ARVORE_PROJETO.txt").write_text(arvore_str, encoding='utf-8')
    print(f"  ✅ {stats['total_files']} arquivos, {stats['total_dirs']} pastas")

    # 2. Inventário Excel
    print("\n[2/5] 📊 Inventariando Excel...")
    inventario = inventariar_excel(root, quick=args.quick)
    exportar_inventario_excel(inventario, out_dir / "EXCEL_INVENTARIO.xlsx")
    print(f"  ✅ {len(inventario)} Excel inventariados")

    # 3. Scripts
    print("\n[3/5] 🐍 Analisando scripts Python...")
    scripts = analisar_scripts(root)
    rel_dep = gerar_relatorio_dependencias(scripts, root)
    (out_dir / "SCRIPTS_DEPENDENCIAS.txt").write_text(rel_dep, encoding='utf-8')
    print(f"  ✅ {len(scripts)} scripts analisados")

    # 4. Duplicatas
    print("\n[4/5] 🔍 Procurando duplicatas...")
    duplicatas = detectar_duplicatas(root)
    print(f"  ✅ {len(duplicatas)} grupos de duplicatas")

    # 5. Sugestões + Resumo
    print("\n[5/5] 💡 Gerando sugestões e resumo...")
    sugestao = gerar_sugestao_organizacao(root, inventario, scripts, duplicatas)
    (out_dir / "SUGESTAO_ORGANIZACAO.txt").write_text(sugestao, encoding='utf-8')

    resumo = gerar_resumo(root, stats, inventario, scripts, duplicatas, out_dir)
    (out_dir / "RESUMO_EXECUTIVO.txt").write_text(resumo, encoding='utf-8')

    print("\n" + resumo)
    print()
    print(f"  📂 Tudo em: {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
