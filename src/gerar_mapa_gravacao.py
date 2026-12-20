# -*- coding: utf-8 -*-
"""
gerar_mapa_gravacao.py - varre os scripts e lista os GRAVADORES de arquivos
(atualiza a conferencia do docs/MAPA_GRAVACAO.md). Uso:
    python gerar_mapa_gravacao.py
"""
import os, re, datetime

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # [MIGRADO] raiz do projeto
PADRAO = re.compile(
    r"(to_excel\(|to_csv\(|savefig\(|save\(|json\.dump\(|np\.save|open\([^)]*['\"]w[b]?)"
)

def main():
    linhas = []
    for dirpath, dirnames, files in os.walk(RAIZ):
        dirnames[:] = [d for d in dirnames if d not in (".venv", "__pycache__", ".git", "_backups")]
        for f in files:
            if not f.endswith(".py"):
                continue
            p = os.path.join(dirpath, f)
            try:
                txt = open(p, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            for i, ln in enumerate(txt.split("\n"), 1):
                if PADRAO.search(ln):
                    rel = os.path.relpath(p, RAIZ)
                    linhas.append(f"{rel}:{i}: {ln.strip()[:120]}")
    saida = os.path.join(RAIZ, "docs", "MAPA_GRAVACAO_AUTO.txt")
    with open(saida, "w", encoding="utf-8") as out:
        out.write(f"Gravadores detectados em {datetime.datetime.now():%Y-%m-%d %H:%M}\n")
        out.write("=" * 70 + "\n")
        out.write("\n".join(linhas))
    print(f"[OK] {len(linhas)} gravadores listados em {os.path.relpath(saida, RAIZ)}")

if __name__ == "__main__":
    main()
