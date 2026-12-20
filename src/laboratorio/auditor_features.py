# -*- coding: utf-8 -*-
"""
auditor_features.py — AUDITORIA DE VAZAMENTO (protocolo do GPT + Doug)
======================================================================
Antes de qualquer feature entrar no DNA ou nas decisões, ela passa por aqui.
Para cada coluna dos Excel, classifica:

  SEGURA    — existe antes do sorteio, sem look-ahead, uso preditivo ok
  SUSPEITA  — acerto alto demais ou correlação perfeita com resultado
  INVÁLIDA  — comprovadamente contém o resultado (fitting retroativo)

Regra dura (Agente Auditor): feature com >95% de acerto histórico OU que
reconstrói o resultado é BLOQUEADA e nunca entra no pipeline.

Gera relatório RELATORIO_AUDITORIA_FEATURES.md + JSON para rastreio.
"""
import os, json, logging
import numpy as np
import pandas as pd

log = logging.getLogger("auditor_features")

# colunas sabidamente de resultado/fitting (não-preditivas), por nome
PADROES_RESULTADO = [
    "resultado", "sorteado", "hit", "acerto", "pred", "res1", "res2", "res3",
    "res4", "res5", "res6", "h1", "h2", "h3", "h4", "h5", "h6",
    "p1", "p2", "p3", "p4", "p5", "p6", "ganhador", "premio",
    "n1", "n2", "n3", "n4", "n5", "n6", "número 1", "número 2", "número 3",
    "número 4", "número 5", "número 6", "numero 1", "bola",
]


class AuditorFeatures:
    def __init__(self, base):
        self.base = base
        self.reais = self._carregar_reais()

    def _carregar_reais(self):
        p = os.path.join(self.base, "pre_processados/dados_brutos/historico_mega_sena.xlsx")
        reais = {}
        if not os.path.exists(p):
            return reais
        df = pd.read_excel(p, engine="openpyxl")
        for _, r in df.iterrows():
            try:
                c = int(r["Concurso"]); ns = r.get("Números Sorteados", "")
                if isinstance(ns, str):
                    nums = {int(t) for t in ns.replace(";", ",").split(",")
                            if t.strip().isdigit() and 1 <= int(t) <= 60}
                    if len(nums) == 6:
                        reais[c] = nums
            except Exception:
                continue
        return reais

    def _reconstroi_resultado(self, serie_por_concurso):
        """a coluna, sozinha, reconstrói os números sorteados? (look-ahead)."""
        acertos = 0
        n = 0
        for c, val in serie_por_concurso.items():
            if c not in self.reais:
                continue
            try:
                v = int(round(float(val)))
                if 1 <= v <= 60:
                    n += 1
                    if v in self.reais[c]:
                        acertos += 1
            except Exception:
                continue
        return (acertos / n) if n >= 30 else None

    def classificar_coluna(self, nome, serie=None):
        """classifica UMA coluna. serie = dict {concurso: valor} (opcional)."""
        low = str(nome).lower()
        # 1) nome bate com padrão de resultado
        for pad in PADROES_RESULTADO:
            if pad == low or (len(pad) > 3 and pad in low):
                return {"classe": "INVÁLIDA", "motivo": f"nome '{nome}' indica resultado/fitting",
                        "regra": "padrao_nome"}
        # 2) teste de reconstrução (a coluna É um número sorteado?)
        if serie is not None:
            taxa = self._reconstroi_resultado(serie)
            if taxa is not None and taxa > 0.95:
                return {"classe": "INVÁLIDA", "motivo": f"reconstrói resultado ({taxa:.1%} > 95%)",
                        "regra": "reconstrucao_95", "taxa_acerto": round(taxa, 4)}
            if taxa is not None and taxa > 0.5:
                return {"classe": "SUSPEITA", "motivo": f"acerto alto ({taxa:.1%})",
                        "regra": "acerto_alto", "taxa_acerto": round(taxa, 4)}
        # 3) segura por padrão (feature estrutural/contexto)
        return {"classe": "SEGURA", "motivo": "sem indício de look-ahead", "regra": "ok"}

    def auditar_excel(self, caminho_rel, max_colunas=200):
        """audita todas as colunas indexadas por concurso de um Excel."""
        p = os.path.join(self.base, caminho_rel)
        if not os.path.exists(p):
            return []
        try:
            xl = pd.ExcelFile(p, engine="openpyxl")
        except Exception:
            return []
        resultados = []
        for aba in xl.sheet_names:
            try:
                d = xl.parse(aba)
            except Exception:
                continue
            col_c = None
            for c in d.columns:
                if str(c).strip().lower() in ("concurso", "conc"):
                    col_c = c; break
            if col_c is None:
                continue
            d = d.dropna(subset=[col_c])
            try:
                d[col_c] = d[col_c].astype(int)
            except Exception:
                continue
            for col in d.columns[:max_colunas]:
                if col == col_c:
                    continue
                serie = None
                if pd.api.types.is_numeric_dtype(d[col]):
                    serie = dict(zip(d[col_c], d[col]))
                cls = self.classificar_coluna(col, serie)
                resultados.append({"arquivo": os.path.basename(p), "aba": aba,
                                   "coluna": str(col), **cls})
        return resultados

    def auditar_projeto(self, excels_alvo=None):
        """audita os Excel-chave usados pelo DNA e decisões."""
        if excels_alvo is None:
            excels_alvo = [
                "Resultado/TESTES_AGRUPAMENTO.xlsx",
                "Dados_mega_formulas/mega_formulas.xlsx",
                "pre_processados/dados_brutos/saida_tratada.xlsx",
                "pre_processados/dados_brutos/analise_mega_sena.xlsx",
                "Resultado/SERIES_TEMPORAIS.xlsx",
            ]
        todos = []
        for rel in excels_alvo:
            todos.extend(self.auditar_excel(rel))
        return todos

    def gerar_relatorio(self, resultados, saida_md=None):
        from collections import Counter
        cont = Counter(r["classe"] for r in resultados)
        linhas = ["# 🔍 RELATÓRIO DE AUDITORIA DE FEATURES (vazamento/look-ahead)", ""]
        linhas.append(f"Auditadas: **{len(resultados)}** colunas")
        linhas.append(f"- ✅ SEGURA: {cont.get('SEGURA', 0)}")
        linhas.append(f"- ⚠️ SUSPEITA: {cont.get('SUSPEITA', 0)}")
        linhas.append(f"- ❌ INVÁLIDA: {cont.get('INVÁLIDA', 0)}")
        linhas.append("")
        linhas.append("## Colunas INVÁLIDAS (bloqueadas — nunca entram no DNA)")
        linhas.append("| arquivo | aba | coluna | motivo |")
        linhas.append("|---|---|---|---|")
        for r in resultados:
            if r["classe"] == "INVÁLIDA":
                linhas.append(f"| {r['arquivo']} | {r['aba']} | {r['coluna']} | {r['motivo']} |")
        linhas.append("")
        linhas.append("## Colunas SUSPEITAS (precisam de explicação antes de usar)")
        linhas.append("| arquivo | aba | coluna | motivo |")
        linhas.append("|---|---|---|---|")
        for r in resultados:
            if r["classe"] == "SUSPEITA":
                linhas.append(f"| {r['arquivo']} | {r['aba']} | {r['coluna']} | {r['motivo']} |")
        texto = "\n".join(linhas)
        if saida_md:
            with open(saida_md, "w", encoding="utf-8") as f:
                f.write(texto)
        return texto, dict(cont)

    def features_seguras(self, resultados):
        """lista branca: só as colunas SEGURAS podem alimentar o DNA."""
        return [f"{r['arquivo']}::{r['aba']}::{r['coluna']}"
                for r in resultados if r["classe"] == "SEGURA"]


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    from dna_core import BASE
    aud = AuditorFeatures(BASE)
    res = aud.auditar_projeto()
    texto, cont = aud.gerar_relatorio(res)
    print(f"Auditoria: {cont}")
