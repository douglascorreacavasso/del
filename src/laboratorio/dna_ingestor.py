# -*- coding: utf-8 -*-
"""
dna_ingestor.py — DNA VIVO DE VERDADE (consome TODAS as colunas dos Excel)
===========================================================================
Escopo do Doug + GPT: o DNA não deve ter 31 features fixas. Ele deve CONSUMIR
automaticamente o patrimônio de features que os Excel do projeto já geram
(TESTES_AGRUPAMENTO 635 cols, saida_tratada, mega_formulas, SERIES_TEMPORAIS,
analise_mega_sena, Valores&Datas...). São 1747 colunas catalogadas no projeto.

Fluxo (100% automático, sem inventar feature manual):
  VARREDURA → todos os Excel → todas as abas → descobrir colunas →
  filtrar as indexadas por Concurso e numéricas → classificar por grupo →
  registrar no DNA vivo → montar vetor DNA por concurso.

Híbrido: cacheia o resultado em Parquet/JSON; só reprocessa se o Excel mudou.
"""
import os, glob, json, re, logging, hashlib
import numpy as np
import pandas as pd

log = logging.getLogger("dna_ingestor")

# grupos semânticos (classificação automática por palavra-chave na coluna)
GRUPOS = {
    "harmonicos": ["rh", "r_h", "harmon", "a1_", "w_base", "fourier", "fft", "onda", "ondula"],
    "pesos": ["w_", "peso", "weight", "score", "confian", "prob"],
    "astrologico": ["lua", "signo", "planet", "marte", "venus", "mercur", "jupiter",
                    "saturno", "urano", "netuno", "aspecto", "casa", "signo", "fase"],
    "temporal": ["dia", "mes", "ano", "semana", "feria", "13", "black", "cyber",
                 "salario", "util", "data", "periodo", "estacao"],
    "geometrico": ["centro", "moldura", "quadrant", "zona", "faixa", "distanc",
                   "geometr", "centroid", "vetor", "campo", "grafo"],
    "frequencia": ["freq", "quente", "frio", "atraso", "gap", "repet", "coocor",
                   "ausencia", "recencia"],
    "financeiro": ["valor", "arrecad", "acumul", "premio", "aposta"],
    "estatistico": ["soma", "media", "desvio", "std", "var", "amplitude", "primo",
                    "par", "impar", "fibonacci", "consecut", "digito", "termina"],
    "massas": ["massa", "gravit", "densidade", "polo", "cluster", "agrupa"],
    "topologia": ["tda", "persist", "topolog", "homolog", "betti"],
    "regime": ["regime", "period_id", "fase", "estado", "ciclo"],
}


def classificar_coluna(nome):
    low = str(nome).lower()
    for grupo, chaves in GRUPOS.items():
        if any(k in low for k in chaves):
            return grupo
    return "outros"


def _achar_col_concurso(df):
    for c in df.columns:
        if str(c).strip().lower() in ("concurso", "conc", "n_concurso", "sorteio"):
            return c
    return None


class IngestorFeatures:
    """varre os Excel ricos e monta um dataframe [concurso x TODAS as features]."""

    def __init__(self, base, registro=None):
        self.base = base
        self.registro = registro
        self.cache_dir = os.path.join(base, "Resultado", "DNA_CACHE")
        os.makedirs(self.cache_dir, exist_ok=True)
        self.mapa_path = os.path.join(self.cache_dir, "mapa_features.json")
        # excel ricos priorizados (os que têm features por concurso)
        self.alvos = [
            "Resultado/TESTES_AGRUPAMENTO.xlsx",
            "pre_processados/dados_brutos/saida_tratada.xlsx",
            "dados_sena/saida_tratada.xlsx",
            "Dados_mega_formulas/mega_formulas.xlsx",
            "pre_processados/dados_formulas/mega_formulas.xlsx",
            "pre_processados/dados_brutos/analise_mega_sena.xlsx",
            "Dados_mega_formulas/Valores_P_Concurso&Datas.xlsx",
            "Resultado/SERIES_TEMPORAIS.xlsx",
            "Dados_mega_formulas/mega_historico_completo.xlsx",
        ]

    def _assinatura(self):
        h = hashlib.md5()
        for rel in self.alvos:
            p = os.path.join(self.base, rel)
            if os.path.exists(p):
                st = os.stat(p)
                h.update(f"{rel}:{int(st.st_mtime)}:{st.st_size}".encode())
        return h.hexdigest()[:12]

    def ingerir(self, usar_cache=True):
        """devolve (df_features indexado por concurso, mapa_grupos)."""
        cache_pq = os.path.join(self.cache_dir, "features_por_concurso.parquet")
        cache_pkl = cache_pq.replace(".parquet", ".pkl")
        assin = self._assinatura()
        assin_path = os.path.join(self.cache_dir, "assinatura.txt")
        if usar_cache and os.path.exists(assin_path):
            try:
                if open(assin_path).read().strip() == assin:
                    if os.path.exists(cache_pq):
                        df = pd.read_parquet(cache_pq)
                    elif os.path.exists(cache_pkl):
                        df = pd.read_pickle(cache_pkl)
                    else:
                        df = None
                    if df is not None:
                        mapa = json.load(open(self.mapa_path, encoding="utf-8"))
                        log.info(f"DNA ingestor: cache válido ({df.shape[1]} features)")
                        return df, mapa
            except Exception:
                pass

        frames = []
        mapa = {}
        for rel in self.alvos:
            p = os.path.join(self.base, rel)
            if not os.path.exists(p):
                continue
            try:
                xl = pd.ExcelFile(p, engine="openpyxl")
            except Exception:
                continue
            for aba in xl.sheet_names:
                try:
                    d = xl.parse(aba)
                except Exception:
                    continue
                col_c = _achar_col_concurso(d)
                if col_c is None:
                    continue
                d = d.copy()
                d[col_c] = pd.to_numeric(d[col_c], errors="coerce")
                d = d.dropna(subset=[col_c])
                if len(d) < 50:               # precisa de série por concurso
                    continue
                d = d.set_index(d[col_c].astype(int))
                # só colunas numéricas (features reais)
                num = d.select_dtypes(include=[np.number])
                # prefixar p/ evitar colisão de nomes entre abas
                pref = f"{os.path.basename(p).split('.')[0][:10]}_{aba[:8]}_"
                num = num.add_prefix(pref)
                # remove a própria coluna de concurso reindexada
                num = num.loc[:, ~num.columns.str.lower().str.contains("concurso")]
                if num.shape[1] == 0:
                    continue
                frames.append(num[~num.index.duplicated(keep="last")])
                for c in num.columns:
                    mapa[c] = classificar_coluna(c)
        if not frames:
            log.warning("DNA ingestor: nenhuma feature por concurso encontrada")
            return pd.DataFrame(), {}

        df = pd.concat(frames, axis=1)
        df = df[~df.index.duplicated(keep="last")].sort_index()
        # nomes de coluna únicos (evita quebra do parquet)
        df = df.loc[:, ~df.columns.duplicated(keep="first")]
        # limpeza: remove colunas totalmente vazias ou constantes
        df = df.dropna(axis=1, how="all")
        nunique = df.nunique(dropna=True)
        df = df.loc[:, nunique[nunique > 1].index]
        # preencher buracos por forward-fill (features de contexto persistem)
        df = df.ffill().bfill()
        # garantir tudo numérico (parquet não aceita object)
        df = df.apply(pd.to_numeric, errors="coerce").dropna(axis=1, how="all")
        df = df.ffill().bfill().fillna(0.0)
        mapa = {c: mapa.get(c, "outros") for c in df.columns}

        salvou = False
        try:
            df.to_parquet(cache_pq)
            salvou = True
        except Exception as e:
            log.warning(f"parquet falhou ({e}); usando pickle")
            try:
                df.to_pickle(cache_pq.replace(".parquet", ".pkl"))
                salvou = True
            except Exception as e2:
                log.warning(f"pickle também falhou: {e2}")
        if salvou:
            try:
                with open(assin_path, "w") as f:
                    f.write(assin)
                with open(self.mapa_path, "w", encoding="utf-8") as f:
                    json.dump(mapa, f, indent=1, ensure_ascii=False)
            except Exception as e:
                log.warning(f"metadados não salvos: {e}")

        # registrar no DNA vivo (auto-expansão)
        if self.registro is not None:
            from collections import Counter
            add = 0
            for c, g in mapa.items():
                if self.registro.registrar(f"ext_{c}", grupo=g):
                    add += 1
            log.info(f"DNA vivo expandido: +{add} features externas")
        log.info(f"DNA ingestor: {df.shape[1]} features de {df.shape[0]} concursos")
        return df, mapa

    def resumo_grupos(self, mapa):
        from collections import Counter
        return dict(Counter(mapa.values()))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    from dna_core import BASE
    ing = IngestorFeatures(BASE)
    df, mapa = ing.ingerir()
    print(f"\n✓ Features por concurso: {df.shape}")
    print(f"✓ Grupos: {json.dumps(ing.resumo_grupos(mapa), indent=1, ensure_ascii=False)}")
    if not df.empty:
        print(f"✓ Concursos: {df.index.min()}–{df.index.max()}")
        print(f"✓ Amostra de colunas: {list(df.columns[:8])}")
