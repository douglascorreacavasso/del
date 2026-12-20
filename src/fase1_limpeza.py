# -*- coding: utf-8 -*-
"""
═══════════════════════════════════════════════════════════════════════
  FASE 1 — LIMPEZA SEGURA DO PROJETO MEGA
═══════════════════════════════════════════════════════════════════════

OBJETIVO:
  Liberar ~16 MB e organizar lixo SEM quebrar nada da pipeline.

  Filosofia: NUNCA deletar — só mover. Se algo der errado, basta voltar.

O QUE FAZ:

  1. Backups .bak/.bak_patch* → backups/
     Move TODOS os arquivos com extensões .bak, .bak2, .bak3, .bak4,
     .bak5, .bak6, .bak_patch1..5, .antes_script9
     Mantém estrutura de pastas (formula_mops/X.bak vai pra
     backups/formula_mops/X.bak).

  2. Logs antigos → logs/arquivados/
     Move mega_run_*.txt antigos. Mantém os 3 mais recentes na raiz
     pra acesso rápido.

  3. Duplicata de421.bsp → backups/
     Move dados_lua/de421.bsp (16 MB). Mantém o da raiz.
     Se o código procurar em dados_lua/, criamos symlink/cópia depois.

  4. Pasta vazia mapa/ → remove
     Foi criada por engano (você rodou com --output mapa) e ficou vazia.

  5. Script .py.antes_script9 → backups/
     App_mega_sena_AI.py.antes_script9 é cópia exata (89 KB) do .py atual.

MODOS:

  Modo SIMULAÇÃO (default):
    python fase1_limpeza.py
    Mostra exatamente o que vai mover, MAS NÃO MOVE NADA.

  Modo EXECUÇÃO (depois que você revisar):
    python fase1_limpeza.py --executar
    Move de verdade. Cria pasta backups/ se não existir.

REVERSÃO:
    Cada arquivo movido é registrado em backups/_LOG_MOVIMENTACAO.txt
    Pra desfazer: basta mover de volta com Move-Item lendo o log.

═══════════════════════════════════════════════════════════════════════
"""
from __future__ import annotations
import sys
import shutil
import argparse
from pathlib import Path
from datetime import datetime


# Padrões de arquivos a mover
PADROES_BACKUP = [
    '*.bak',
    '*.bak2', '*.bak3', '*.bak4', '*.bak5', '*.bak6',
    '*.bak_patch1', '*.bak_patch2', '*.bak_patch3',
    '*.bak_patch4', '*.bak_patch5',
    '*.bak5_com_fix',
    '*.antes_script9',
    '*.tmp_patch*',
]

PADROES_LOG = [
    'mega_run_*.txt',
]


def fmt_size(n_bytes: int) -> str:
    for unit in ['B', 'KB', 'MB', 'GB']:
        if n_bytes < 1024:
            return f"{n_bytes:.1f}{unit}"
        n_bytes /= 1024
    return f"{n_bytes:.1f}TB"


def encontrar_backups(root: Path) -> list[Path]:
    """Acha todos os arquivos de backup."""
    encontrados = set()
    for padrao in PADROES_BACKUP:
        for f in root.rglob(padrao):
            if f.is_file() and 'backups' not in f.parts:
                encontrados.add(f)
    return sorted(encontrados)


def encontrar_logs_antigos(root: Path, manter_recentes: int = 3) -> list[Path]:
    """Acha logs antigos, mantendo os N mais recentes."""
    todos_logs = []
    for padrao in PADROES_LOG:
        for f in root.rglob(padrao):
            if f.is_file() and 'arquivados' not in f.parts:
                todos_logs.append(f)

    if len(todos_logs) <= manter_recentes:
        return []

    # Ordena por data de modificação (mais recente primeiro)
    todos_logs.sort(key=lambda f: f.stat().st_mtime, reverse=True)
    # Retorna só os antigos (depois dos N mais recentes)
    return todos_logs[manter_recentes:]


def encontrar_duplicata_bsp(root: Path) -> Path | None:
    """Acha de421.bsp duplicado em dados_lua/."""
    raiz_bsp = root / 'de421.bsp'
    dados_lua_bsp = root / 'dados_lua' / 'de421.bsp'

    if not (raiz_bsp.exists() and dados_lua_bsp.exists()):
        return None

    # Confirma que são iguais por tamanho (md5 seria mais seguro mas é lento pra 16MB)
    if raiz_bsp.stat().st_size == dados_lua_bsp.stat().st_size:
        return dados_lua_bsp
    return None


def encontrar_pastas_vazias(root: Path) -> list[Path]:
    """Acha pastas vazias suspeitas (mapa/, hipoteses_meta_ensemble/, lab/, etc)."""
    suspeitas = []
    for d in root.iterdir():
        if not d.is_dir():
            continue
        if d.name in ('venv_mega', '__pycache__', '.git', 'backups',
                      'mapa_projeto', 'logs'):
            continue
        try:
            arquivos = list(d.rglob('*'))
            arquivos = [a for a in arquivos if a.is_file()]
        except (PermissionError, OSError):
            continue
        if not arquivos:
            suspeitas.append(d)
    return suspeitas


def planejar_movimentacao(root: Path) -> dict:
    """Planeja TODAS as movimentações sem fazer nada."""
    plano = {
        'backups': [],
        'logs_antigos': [],
        'duplicata_bsp': None,
        'pastas_vazias': [],
        'total_economia': 0,
    }

    # 1. Backups
    backups = encontrar_backups(root)
    for f in backups:
        rel = f.relative_to(root)
        destino = root / 'backups' / rel
        size = f.stat().st_size
        plano['backups'].append({
            'origem': f,
            'destino': destino,
            'tamanho': size,
            'rel_origem': str(rel),
        })
        plano['total_economia'] += size

    # 2. Logs antigos
    logs = encontrar_logs_antigos(root, manter_recentes=3)
    for f in logs:
        rel = f.relative_to(root)
        destino = root / 'logs' / 'arquivados' / rel.name
        size = f.stat().st_size
        plano['logs_antigos'].append({
            'origem': f,
            'destino': destino,
            'tamanho': size,
            'rel_origem': str(rel),
        })
        plano['total_economia'] += size

    # 3. Duplicata de421.bsp
    dup = encontrar_duplicata_bsp(root)
    if dup:
        rel = dup.relative_to(root)
        destino = root / 'backups' / rel
        size = dup.stat().st_size
        plano['duplicata_bsp'] = {
            'origem': dup,
            'destino': destino,
            'tamanho': size,
            'rel_origem': str(rel),
        }
        plano['total_economia'] += size

    # 4. Pastas vazias
    plano['pastas_vazias'] = encontrar_pastas_vazias(root)

    return plano


def imprimir_plano(plano: dict, root: Path):
    """Mostra o plano de forma legível."""
    print("═" * 70)
    print("  📋 PLANO DE LIMPEZA — FASE 1")
    print("═" * 70)
    print(f"  Raiz: {root}")
    print()

    # Backups
    print(f"📦 GRUPO 1 — BACKUPS ({len(plano['backups'])} arquivos)")
    if plano['backups']:
        total = sum(b['tamanho'] for b in plano['backups'])
        print(f"   Tamanho total: {fmt_size(total)}")
        for b in plano['backups']:
            print(f"   • {b['rel_origem']}  ({fmt_size(b['tamanho'])})")
            print(f"     → backups/{b['rel_origem']}")
    else:
        print("   (nenhum backup encontrado)")
    print()

    # Logs
    print(f"📜 GRUPO 2 — LOGS ANTIGOS ({len(plano['logs_antigos'])} arquivos)")
    if plano['logs_antigos']:
        total = sum(l['tamanho'] for l in plano['logs_antigos'])
        print(f"   Tamanho total: {fmt_size(total)}")
        print(f"   (mantendo os 3 mais recentes na raiz)")
        for l in plano['logs_antigos']:
            print(f"   • {l['rel_origem']}  ({fmt_size(l['tamanho'])})")
            print(f"     → logs/arquivados/{l['origem'].name}")
    else:
        print("   (nenhum log antigo encontrado)")
    print()

    # Duplicata BSP
    print(f"🌙 GRUPO 3 — DUPLICATA de421.bsp")
    if plano['duplicata_bsp']:
        d = plano['duplicata_bsp']
        print(f"   • {d['rel_origem']}  ({fmt_size(d['tamanho'])})")
        print(f"     → backups/{d['rel_origem']}")
        print(f"   ⚠️  Mantém o da raiz (de421.bsp). Se algum script ler de")
        print(f"      dados_lua/de421.bsp, vai precisar de ajuste.")
    else:
        print("   (não há duplicata, ou tamanhos diferentes)")
    print()

    # Pastas vazias
    print(f"📁 GRUPO 4 — PASTAS VAZIAS ({len(plano['pastas_vazias'])})")
    if plano['pastas_vazias']:
        for d in plano['pastas_vazias']:
            print(f"   • {d.relative_to(root)}/  (vazia)")
    else:
        print("   (nenhuma pasta vazia)")
    print()

    # Total
    print("═" * 70)
    print(f"  💾 ECONOMIA TOTAL: {fmt_size(plano['total_economia'])}")
    print(f"  📦 Arquivos movidos: "
          f"{len(plano['backups']) + len(plano['logs_antigos']) + (1 if plano['duplicata_bsp'] else 0)}")
    print("═" * 70)


def executar_movimentacao(plano: dict, root: Path) -> tuple[int, list]:
    """Executa de verdade. Retorna (sucesso, falhas)."""
    backups_dir = root / 'backups'
    logs_arq_dir = root / 'logs' / 'arquivados'
    log_path = backups_dir / '_LOG_MOVIMENTACAO.txt'

    backups_dir.mkdir(exist_ok=True)
    logs_arq_dir.mkdir(parents=True, exist_ok=True)

    log_lines = [
        "═" * 70,
        f"LOG DE MOVIMENTAÇÃO — FASE 1",
        f"Executado em: {datetime.now().isoformat(timespec='seconds')}",
        "═" * 70,
        "",
    ]

    sucesso = 0
    falhas = []

    def mover(origem: Path, destino: Path, categoria: str):
        nonlocal sucesso
        try:
            destino.parent.mkdir(parents=True, exist_ok=True)
            if destino.exists():
                # Adiciona timestamp pra não sobrescrever
                stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                destino = destino.with_suffix(destino.suffix + f'.{stamp}')
            shutil.move(str(origem), str(destino))
            log_lines.append(f"[{categoria}] {origem.relative_to(root)}")
            log_lines.append(f"  → {destino.relative_to(root)}")
            sucesso += 1
            print(f"   ✅ {origem.relative_to(root)}")
        except Exception as e:
            falhas.append((origem, str(e)))
            log_lines.append(f"[FALHA-{categoria}] {origem}: {e}")
            print(f"   ❌ {origem.relative_to(root)}: {e}")

    print("\n📦 Movendo backups...")
    for b in plano['backups']:
        mover(b['origem'], b['destino'], 'BACKUP')

    print("\n📜 Movendo logs antigos...")
    for l in plano['logs_antigos']:
        mover(l['origem'], l['destino'], 'LOG')

    if plano['duplicata_bsp']:
        print("\n🌙 Movendo duplicata BSP...")
        d = plano['duplicata_bsp']
        mover(d['origem'], d['destino'], 'DUPLICATA')

    if plano['pastas_vazias']:
        print("\n📁 Removendo pastas vazias...")
        for d in plano['pastas_vazias']:
            try:
                d.rmdir()
                log_lines.append(f"[PASTA-VAZIA-REMOVIDA] {d.relative_to(root)}")
                sucesso += 1
                print(f"   ✅ {d.relative_to(root)}/ removida")
            except Exception as e:
                falhas.append((d, str(e)))
                print(f"   ❌ {d.relative_to(root)}/: {e}")

    log_lines.append("")
    log_lines.append("═" * 70)
    log_lines.append(f"Sucessos: {sucesso}")
    log_lines.append(f"Falhas: {len(falhas)}")
    log_lines.append("═" * 70)

    log_path.write_text("\n".join(log_lines), encoding='utf-8')
    print(f"\n📝 Log salvo em: {log_path}")

    return sucesso, falhas


def main():
    parser = argparse.ArgumentParser(description="Limpeza Fase 1")
    parser.add_argument('--executar', action='store_true',
                        help='Executa de verdade (default: simulação)')
    parser.add_argument('--root', default='.', help='Pasta raiz')
    args = parser.parse_args()

    root = Path(args.root).resolve()

    if not root.exists():
        print(f"❌ Pasta não existe: {root}")
        return 1

    print()
    plano = planejar_movimentacao(root)
    imprimir_plano(plano, root)

    if not args.executar:
        print()
        print("⚠️  MODO SIMULAÇÃO — nada foi movido.")
        print()
        print("Para executar de verdade, rode:")
        print("  python fase1_limpeza.py --executar")
        print()
        return 0

    # Confirmação
    print()
    print("⚠️  Vai mover os arquivos acima de verdade.")
    resp = input("Confirma? (sim/não): ").strip().lower()
    if resp not in ('sim', 's', 'yes', 'y'):
        print("Cancelado.")
        return 0

    print()
    print("═" * 70)
    print("  EXECUTANDO MOVIMENTAÇÕES")
    print("═" * 70)
    sucesso, falhas = executar_movimentacao(plano, root)

    print()
    print("═" * 70)
    print(f"  ✅ FASE 1 CONCLUÍDA")
    print("═" * 70)
    print(f"  Sucessos: {sucesso}")
    print(f"  Falhas: {len(falhas)}")
    print(f"  Economia: {fmt_size(plano['total_economia'])}")
    print()
    if falhas:
        print("  ⚠️  Algumas falhas — verifique o log.")
        for origem, erro in falhas[:5]:
            print(f"     • {origem}: {erro}")

    print()
    print("  PRÓXIMO PASSO: me anexa os 2 arquivos:")
    print("    1. gerar_mega_historico_completo.py")
    print("    2. reorganizar_projeto.py")
    print("  Para começar a FASE 2 (causa raiz).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
