# -*- coding: utf-8 -*-
"""
dna_core.py — DNA VIVO (config JSON auto-expansível) + VARREDURA AUTOMÁTICA
============================================================================
Arquitetura oficial (Doug):
  DNA = CONTEXTO (não prevê dezenas). Modular e vivo: features registradas
  num JSON que o sistema lê e expande sozinho. Varredura automática descobre
  fontes/Excel/CSV/JSON sempre que o LAB inicia — nada de lista manual.

Este módulo entrega:
  - VarreduraAutomatica: descobre fontes de chute e datasets do projeto
  - RegistroDNA: catálogo de features do DNA em JSON (auto-expansível)
  - extrair_dna(nums, extras): monta o vetor DNA usando o registro
  - MotorDNA: DNA -> microperíodo -> especialistas -> pesos dinâmicos

Sem algoritmo novo de seleção: orquestra fontes existentes.
"""
import os, glob, json, logging, math
import numpy as np
import pandas as pd

log = logging.getLogger("dna_core")

PRIMOS = {2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59}
FIBO = {1,2,3,5,8,13,21,34,55}
TRIANG = {1,3,6,10,15,21,28,36,45,55}


# ============================================================ BASE
def achar_base(start=None):
    d = start or os.path.dirname(os.path.abspath(__file__))
    for _ in range(7):
        if ((os.path.exists(os.path.join(d, "Resultado", "CHUTES_POR_TECNICA.xlsx")) or
            os.path.exists(os.path.join(d, "Resultado", "EXCEL", "CHUTES_POR_TECNICA.xlsx")))
                or os.path.exists(os.path.join(d, "pre_processados", "dados_brutos",
                                                "historico_mega_sena.xlsx"))):
            return d
        nd = os.path.dirname(d)
        if nd == d:
            break
        d = nd
    return os.getcwd()


BASE = achar_base()
DNA_CONFIG = os.path.join(BASE, "Resultado", "dna_features.json")


# ============================================================ VARREDURA AUTOMÁTICA
class VarreduraAutomatica:
    """Descobre tudo automaticamente: fontes de chute, datasets, módulos."""

    def __init__(self, base=BASE):
        self.base = base

    def _rel(self, p):
        return os.path.relpath(p, self.base)

    def datasets(self):
        out = {"excel": [], "csv": [], "json": [], "pickle": [], "db": []}
        for ext, key in [("xlsx", "excel"), ("csv", "csv"), ("json", "json"),
                         ("pkl", "pickle"), ("pickle", "pickle"),
                         ("db", "db"), ("sqlite", "db"), ("sqlite3", "db")]:
            for p in glob.glob(os.path.join(self.base, "**", f"*.{ext}"), recursive=True):
                if "CHUTE_FINAL_HIST" in p:
                    continue
                out[key].append(self._rel(p))
        return out

    def fontes_chute(self):
        """Toda aba com 'concurso' + n1..n6 vira fonte. Descoberta automática."""
        fontes = {}
        arqs = glob.glob(os.path.join(self.base, "**", "CHUTES_POR_TECNICA.xlsx"),
                         recursive=True)
        arqs += glob.glob(os.path.join(self.base, "**", "CHUTES_MEGA_SENA.xlsx"),
                          recursive=True)
        vistos = set()
        for arq in arqs:
            try:
                xl = pd.ExcelFile(arq, engine="openpyxl")
            except Exception:
                continue
            for aba in xl.sheet_names:
                if aba in vistos or aba == "RESUMO":
                    continue
                try:
                    d = xl.parse(aba)
                except Exception:
                    continue
                cl = [str(c).lower() for c in d.columns]
                if all(f"n{i}" in cl for i in range(1, 7)) and "concurso" in cl:
                    pk = {}
                    for r in d.itertuples():
                        try:
                            pk[int(r.concurso)] = {int(getattr(r, f"n{i}"))
                                for i in range(1, 7) if not pd.isna(getattr(r, f"n{i}", None))}
                        except Exception:
                            continue
                    if len(pk) >= 20:
                        fontes[aba] = pk
                        vistos.add(aba)
        return fontes

    def modulos_py(self):
        cats = {"tecnicas": [], "geradores": [], "vetores": [], "lab": [], "ia": []}
        for p in glob.glob(os.path.join(self.base, "**", "*.py"), recursive=True):
            low = os.path.basename(p).lower()
            if "tecnica" in low or "técnica" in low:
                cats["tecnicas"].append(self._rel(p))
            elif "gerador" in low or "gera" in low:
                cats["geradores"].append(self._rel(p))
            elif "vetor" in low or "vector" in low:
                cats["vetores"].append(self._rel(p))
            elif "lab" in low or "laborat" in low:
                cats["lab"].append(self._rel(p))
            elif any(k in low for k in ["ia", "neural", "ml_", "machine", "debate"]):
                cats["ia"].append(self._rel(p))
        return cats

    def relatorio(self):
        ds = self.datasets()
        fc = self.fontes_chute()
        return {
            "datasets": {k: len(v) for k, v in ds.items()},
            "n_fontes_chute": len(fc),
            "fontes": sorted(fc.keys()),
            "modulos": {k: len(v) for k, v in self.modulos_py().items()},
        }


# ============================================================ DNA VIVO (registro JSON)
def _default_features():
    """Features-base do DNA. O JSON pode expandir sem tocar no código."""
    return [
        {"id": "soma", "grupo": "estrutural", "ativo": True},
        {"id": "media", "grupo": "estrutural", "ativo": True},
        {"id": "desvio", "grupo": "estrutural", "ativo": True},
        {"id": "amplitude", "grupo": "estrutural", "ativo": True},
        {"id": "pares", "grupo": "paridade", "ativo": True},
        {"id": "impares", "grupo": "paridade", "ativo": True},
        {"id": "primos", "grupo": "teoria_numeros", "ativo": True},
        {"id": "fibonacci", "grupo": "teoria_numeros", "ativo": True},
        {"id": "triangulares", "grupo": "teoria_numeros", "ativo": True},
        {"id": "consecutivos", "grupo": "sequencia", "ativo": True},
        {"id": "gap_medio", "grupo": "sequencia", "ativo": True},
        {"id": "gap_max", "grupo": "sequencia", "ativo": True},
        {"id": "gap_min", "grupo": "sequencia", "ativo": True},
        {"id": "terminacoes", "grupo": "digitos", "ativo": True},
        {"id": "baixo", "grupo": "zonas", "ativo": True},
        {"id": "alto", "grupo": "zonas", "ativo": True},
        {"id": "faixa1", "grupo": "zonas", "ativo": True},
        {"id": "faixa2", "grupo": "zonas", "ativo": True},
        {"id": "faixa3", "grupo": "zonas", "ativo": True},
        {"id": "faixa4", "grupo": "zonas", "ativo": True},
        {"id": "faixa5", "grupo": "zonas", "ativo": True},
        {"id": "faixa6", "grupo": "zonas", "ativo": True},
        {"id": "moldura", "grupo": "geometria", "ativo": True},
        {"id": "centro", "grupo": "geometria", "ativo": True},
        {"id": "centroide", "grupo": "geometria", "ativo": True},
        {"id": "quadrante_q1", "grupo": "geometria", "ativo": True},
        {"id": "quadrante_q2", "grupo": "geometria", "ativo": True},
        {"id": "quadrante_q3", "grupo": "geometria", "ativo": True},
        {"id": "quadrante_q4", "grupo": "geometria", "ativo": True},
        {"id": "repetidos_ant", "grupo": "temporal", "ativo": True},
        {"id": "soma_digitos", "grupo": "digitos", "ativo": True},
    ]


class RegistroDNA:
    """Catálogo VIVO de features do DNA, persistido em JSON e auto-expansível."""

    def __init__(self, caminho=DNA_CONFIG):
        self.caminho = caminho
        self.features = self._carregar()

    def _carregar(self):
        if os.path.exists(self.caminho):
            try:
                with open(self.caminho, encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict) and "features" in data:
                    return data["features"]
            except Exception:
                pass
        feats = _default_features()
        self._salvar(feats)
        return feats

    def _salvar(self, feats):
        os.makedirs(os.path.dirname(self.caminho), exist_ok=True)
        with open(self.caminho, "w", encoding="utf-8") as f:
            json.dump({"versao": 1, "features": feats}, f, indent=2, ensure_ascii=False)

    def ids_ativos(self):
        return [f["id"] for f in self.features if f.get("ativo", True)]

    def registrar(self, feature_id, grupo="externo", ativo=True):
        """adiciona uma nova feature ao DNA sem reescrever código."""
        if any(f["id"] == feature_id for f in self.features):
            return False
        self.features.append({"id": feature_id, "grupo": grupo, "ativo": ativo})
        self._salvar(self.features)
        log.info(f"DNA expandido: nova feature '{feature_id}' ({grupo})")
        return True

    def incorporar_colunas(self, colunas, grupo="super_formula"):
        """incorpora automaticamente colunas numéricas de um Excel novo ao DNA."""
        novas = 0
        for c in colunas:
            fid = f"ext_{c}"
            if self.registrar(fid, grupo):
                novas += 1
        return novas


# ============================================================ EXTRAÇÃO DO DNA
def _features_base(nums, anterior=None):
    s = sorted(nums)
    gaps = [s[i+1]-s[i] for i in range(5)]
    faixas = [0]*6
    for n in s:
        faixas[(n-1)//10] += 1
    linha = lambda n: (n-1)//10
    col = lambda n: (n-1) % 10
    moldura = sum(1 for n in s if linha(n) in (0, 5) or col(n) in (0, 9))
    centro = sum(1 for n in s if 22 <= n <= 39)
    q1 = sum(1 for n in s if n <= 15)
    q2 = sum(1 for n in s if 16 <= n <= 30)
    q3 = sum(1 for n in s if 31 <= n <= 45)
    q4 = sum(1 for n in s if n >= 46)
    rep = len(set(s) & set(anterior)) if anterior else 0
    return {
        "soma": sum(s), "media": np.mean(s), "desvio": np.std(s), "amplitude": s[-1]-s[0],
        "pares": sum(1 for n in s if n % 2 == 0), "impares": sum(1 for n in s if n % 2),
        "primos": sum(1 for n in s if n in PRIMOS),
        "fibonacci": sum(1 for n in s if n in FIBO),
        "triangulares": sum(1 for n in s if n in TRIANG),
        "consecutivos": sum(1 for i in range(5) if gaps[i] == 1),
        "gap_medio": np.mean(gaps), "gap_max": max(gaps), "gap_min": min(gaps),
        "terminacoes": len(set(n % 10 for n in s)),
        "baixo": sum(1 for n in s if n <= 30), "alto": sum(1 for n in s if n > 30),
        "faixa1": faixas[0], "faixa2": faixas[1], "faixa3": faixas[2],
        "faixa4": faixas[3], "faixa5": faixas[4], "faixa6": faixas[5],
        "moldura": moldura, "centro": centro,
        "centroide": np.mean(s),
        "quadrante_q1": q1, "quadrante_q2": q2, "quadrante_q3": q3, "quadrante_q4": q4,
        "repetidos_ant": rep,
        "soma_digitos": sum(int(d) for n in s for d in str(n)),
    }


def extrair_dna(nums, registro, anterior=None, extras=None):
    """vetor DNA conforme features ATIVAS no registro (+ extras externos)."""
    base = _features_base(nums, anterior)
    if extras:
        for k, v in extras.items():
            base[f"ext_{k}"] = v
    vec, labels = [], []
    for fid in registro.ids_ativos():
        if fid in base:
            vec.append(float(base[fid])); labels.append(fid)
    return np.array(vec, dtype=float), labels


# ============================================================ MOTOR DNA
class MotorDNA:
    def __init__(self, base=BASE, dna_rico=True, max_features_externas=120):
        self.base = base
        self.dna_rico = dna_rico
        self.max_ext = max_features_externas
        self.registro = RegistroDNA()
        self.varredura = VarreduraAutomatica(base)
        self.reais = self._carregar_reais()
        self.picks = self.varredura.fontes_chute()
        self._adicionar_fonte_super_formula()
        self.concs = sorted(self.reais.keys())
        self.feat_ext = None
        self.grupos_ext = {}
        if dna_rico:
            self._carregar_features_externas()
        self._montar_dna()
        log.info(f"MotorDNA pronto: {len(self.concs)} concursos, {len(self.picks)} fontes, "
                 f"{len(self.labels or [])} features DNA "
                 f"({'rico' if dna_rico else 'básico'})")

    def _carregar_features_externas(self):
        """consome o patrimônio de features dos Excel ricos (DNA vivo), mas com
        SELEÇÃO SUPERVISIONADA: só entram features que comprovadamente melhoram
        a coerência dos microperíodos (evita maldição da dimensionalidade)."""
        try:
            from dna_ingestor import IngestorFeatures
            ing = IngestorFeatures(self.base, self.registro)
            df, mapa = ing.ingerir()
            if df.empty or self.max_ext <= 0:
                return
            # AUDITORIA: bloqueia colunas inválidas (vazamento) antes do DNA
            try:
                from auditor_features import AuditorFeatures
                aud = AuditorFeatures(self.base)
                bloqueadas = set()
                for col in df.columns:
                    serie = dict(zip(df.index, df[col])) if col in df else None
                    cls = aud.classificar_coluna(col, serie)
                    if cls["classe"] == "INVÁLIDA":
                        bloqueadas.add(col)
                if bloqueadas:
                    df = df.drop(columns=[c for c in bloqueadas if c in df.columns])
                    log.info(f"Auditor bloqueou {len(bloqueadas)} features com vazamento")
            except Exception as e:
                log.warning(f"auditor não rodou: {e}")
            df = df.reindex(self.concs).ffill().bfill().fillna(0.0)
            # alvo supervisionado: "estabilidade local" — jogos com DNA parecido
            # devem ter dezenas parecidas. Medimos correlação de cada feature com
            # a similaridade de resultado entre concursos vizinhos no tempo.
            reais_vec = self._matriz_resultado()
            score_feat = self._score_supervisionado(df, reais_vec)
            # seleciona só as com score positivo (ajudam), por cota de grupo
            ordenadas = sorted(score_feat, key=lambda c: -score_feat[c])
            escolhidas, por_grupo = [], {}
            cota = max(2, self.max_ext // 8)
            for col in ordenadas:
                if score_feat[col] <= 0:
                    break
                g = mapa.get(col, "outros")
                por_grupo.setdefault(g, 0)
                if por_grupo[g] < cota:
                    escolhidas.append(col); por_grupo[g] += 1
                if len(escolhidas) >= self.max_ext:
                    break
            if not escolhidas:
                log.info("DNA rico: nenhuma feature externa passou na seleção supervisionada")
                return
            self.feat_ext = df[escolhidas]
            self.grupos_ext = {c: mapa.get(c, "outros") for c in escolhidas}
            log.info(f"DNA rico: {len(escolhidas)} features SUPERVISIONADAS de {df.shape[1]} "
                     f"(grupos: {por_grupo})")
        except Exception as e:
            log.warning(f"features externas indisponíveis: {e}")
            self.feat_ext = None

    def _matriz_resultado(self):
        """vetor binário 60-dim por concurso (quais dezenas saíram)."""
        M = {}
        for c in self.concs:
            v = np.zeros(60)
            for n in self.reais[c]:
                v[n-1] = 1
            M[c] = v
        return M

    def _score_supervisionado(self, df, reais_vec, amostra=400):
        """para cada feature: concursos com valores próximos da feature têm
        resultados mais parecidos que o acaso? score = ganho de similaridade."""
        cs = self.concs[-amostra:] if len(self.concs) > amostra else self.concs
        cs = [c for c in cs if c in df.index]
        if len(cs) < 30:
            return {}
        R = np.array([reais_vec[c] for c in cs])
        # similaridade média global de resultado (baseline)
        from numpy.linalg import norm
        def sim(a, b):
            na, nb = norm(a), norm(b)
            return float(a @ b / (na*nb)) if na and nb else 0.0
        base_sim = 0.6*6/60  # esperado ~ sobreposição aleatória
        scores = {}
        vals = df.loc[cs]
        for col in df.columns:
            x = vals[col].values.astype(float)
            if np.std(x) == 0:
                scores[col] = 0.0
                continue
            # ordena concursos pela feature; vizinhos na feature devem ter
            # resultados mais parecidos se a feature for informativa
            ordem = np.argsort(x)
            sims = []
            for i in range(len(ordem)-1):
                a, b = R[ordem[i]], R[ordem[i+1]]
                sims.append(sim(a, b))
            scores[col] = float(np.mean(sims) - base_sim) if sims else 0.0
        return scores

    def _adicionar_fonte_super_formula(self):
        """adiciona a Super Fórmula como 53ª fonte (predict honesto, Classe B).
        Não descartada: o Lab de Fusão avalia se contribui em combinação."""
        try:
            from fonte_super_formula import gerar_palpites_super_formula
            palp = gerar_palpites_super_formula(self.base, self.reais)
            if palp and len(palp) >= 100:
                self.picks["SF_SuperFormula_Honesta"] = palp
                log.info(f"Fonte Super Fórmula (honesta) adicionada: {len(palp)} concursos")
        except Exception as e:
            log.warning(f"fonte super fórmula indisponível: {e}")

    def _carregar_reais(self):
        p = None
        for c in ["pre_processados/dados_brutos/historico_mega_sena.xlsx",
                  "dados_sena/historico_mega_sena.xlsx"]:
            fp = os.path.join(self.base, c)
            if os.path.exists(fp):
                p = fp; break
        reais = {}
        if not p:
            return reais
        df = pd.read_excel(p, engine="openpyxl")
        for _, r in df.iterrows():
            try:
                c = int(r["Concurso"]); ns = r.get("Números Sorteados", "")
                if isinstance(ns, str):
                    nums = sorted(int(t) for t in ns.replace(";", ",").split(",")
                                  if t.strip().isdigit() and 1 <= int(t) <= 60)
                    if len(nums) == 6:
                        reais[c] = nums
            except Exception:
                continue
        return reais

    def _montar_dna(self):
        self.dna, self.labels = {}, None
        ant = None
        ext_labels = list(self.feat_ext.columns) if self.feat_ext is not None else []
        for c in self.concs:
            v, lab = extrair_dna(self.reais[c], self.registro, anterior=ant)
            if self.feat_ext is not None and c in self.feat_ext.index:
                ext = self.feat_ext.loc[c].values.astype(float)
                v = np.concatenate([v, ext])
                if self.labels is None:
                    lab = lab + ext_labels
            self.dna[c] = v
            if self.labels is None:
                self.labels = lab
            ant = self.reais[c]
        # alinhar tamanhos (concursos sem feature externa ganham zeros)
        tam = max(len(v) for v in self.dna.values())
        for c in self.concs:
            if len(self.dna[c]) < tam:
                self.dna[c] = np.concatenate([self.dna[c], np.zeros(tam-len(self.dna[c]))])
        M = np.array([self.dna[c] for c in self.concs])
        self.mu, self.sd = M.mean(0), M.std(0) + 1e-9
        self.dnn = {c: (self.dna[c]-self.mu)/self.sd for c in self.concs}

    def dna_legivel(self, c):
        return {k: round(float(x), 3) for k, x in zip(self.labels, self.dna[c])}

    def microperiodo(self, alvo, K=25):
        ref = alvo if alvo in self.dnn else self.concs[-1]
        v = self.dnn[ref]
        ds = [(float(np.linalg.norm(self.dnn[c]-v)), c) for c in self.concs if c < alvo]
        ds.sort()
        return [(c, round(d, 3)) for d, c in ds[:K]]

    def especialistas(self, micro_concs, min_amostra=5):
        out = {}
        for f, pk in self.picks.items():
            acs = [len(pk[c] & set(self.reais[c])) for c in micro_concs
                   if c in pk and c in self.reais]
            if len(acs) >= min_amostra:
                arr = np.array(acs, dtype=float)
                out[f] = {"media": round(float(arr.mean()), 4), "n": len(acs),
                          "desvio": round(float(arr.std()), 4),
                          "ic95": round(float(1.96*arr.std()/max(1, len(acs))**0.5), 4)}
        return dict(sorted(out.items(), key=lambda x: -x[1]["media"]))

    def media_global(self):
        return {f: float(np.mean([len(pk[c] & set(self.reais[c]))
                for c in pk if c in self.reais])) for f, pk in self.picks.items()}

    def pesos_dinamicos(self, alvo, K=25, top=8):
        micro = [c for c, _ in self.microperiodo(alvo, K)]
        esp = self.especialistas(micro)
        pesos = {f: max(0.0, esp[f]["media"] - 0.6) for f in list(esp)[:top]}
        soma = sum(pesos.values()) or 1
        return micro, esp, {f: round(p/soma, 4) for f, p in pesos.items()}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    v = VarreduraAutomatica()
    print("VARREDURA:", json.dumps(v.relatorio(), indent=1, ensure_ascii=False)[:600])
    m = MotorDNA()
    print("Features DNA ativas:", len(m.registro.ids_ativos()))
    alvo = m.concs[-1]+1
    micro, esp, pesos = m.pesos_dinamicos(alvo)
    print("Especialistas top:", list(esp)[:5])
    print("Pesos:", pesos)
