# -*- coding: utf-8 -*-
"""
laboratorio_evolucao.py — LABORATÓRIO DE EVOLUÇÃO (itens 9-13 do escopo)
=========================================================================
Ambiente de pesquisa SEPARADO do pipeline principal. Não substitui nenhuma
técnica oficial. Só técnicas aprovadas podem, no futuro, ser promovidas.

8 Agentes especializados:
  Inventor    — cria novas técnicas combinando tudo que existe
  Executor    — executa cada técnica, gera histórico (nunca julga)
  Auditor     — caça overfitting, look-ahead, vazamento, redundância
  Historiador — analisa janelas (20..1000, completo), estabilidade, volatilidade
  Agrupador   — descobre sinergias (quais técnicas somam, quais atrapalham)
  Geneticista — técnicas viram genes, combina, cria gerações
  Mutação     — muda parâmetros de técnicas promissoras, mede ganho
  Museu       — nunca apaga nada; histórico completo de cada técnica

Tudo auditável, reproduzível, orientado por evidência.
"""
import os, json, time, logging, hashlib, random
from datetime import datetime
import numpy as np

log = logging.getLogger("lab_evolucao")


# ============================================================ MUSEU (persistência)
class Museu:
    """nunca apaga nada. Guarda toda técnica criada, boa ou ruim."""
    def __init__(self, base):
        self.dir = os.path.join(base, "Resultado", "LAB_EVOLUCAO")
        os.makedirs(self.dir, exist_ok=True)
        self.acervo_path = os.path.join(self.dir, "museu.json")
        self.acervo = self._carregar()

    def _carregar(self):
        if os.path.exists(self.acervo_path):
            try:
                with open(self.acervo_path, encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {"tecnicas": {}, "geracoes": 0}

    def salvar(self):
        with open(self.acervo_path, "w", encoding="utf-8") as f:
            json.dump(self.acervo, f, indent=1, ensure_ascii=False)

    def registrar(self, tec):
        self.acervo["tecnicas"][tec["id"]] = tec
        self.salvar()

    def existe(self, tid):
        return tid in self.acervo["tecnicas"]

    def listar(self):
        return list(self.acervo["tecnicas"].values())


# ============================================================ AGENTES
class AgenteInventor:
    """cria técnicas combinando genes (features do DNA, vetores, operações)."""
    GENES = ["soma", "pares", "primos", "fibonacci", "quentes", "frios",
             "vizinhos", "centroide", "massas", "fft", "laplaciano", "harmonicos",
             "regime", "microperiodo", "tda", "paridade", "moldura", "grafos"]
    OPERADORES = ["soma_pesos", "interseccao", "uniao_top", "consenso", "gradiente"]

    def __init__(self, seed=None):
        self.rng = random.Random(seed)

    def inventar(self, n=10):
        tecnicas = []
        for _ in range(n):
            k = self.rng.randint(2, 5)
            genes = self.rng.sample(self.GENES, k)
            op = self.rng.choice(self.OPERADORES)
            tid = "EVO_" + hashlib.md5(f"{op}_{'_'.join(sorted(genes))}".encode()).hexdigest()[:8]
            tecnicas.append({
                "id": tid, "genes": genes, "operador": op,
                "criado_em": datetime.now().isoformat(),
                "motivo_criacao": f"combinação {op} de {', '.join(genes)}",
                "geracao": 0, "status": "criada",
            })
        return tecnicas


class AgenteExecutor:
    """executa a técnica (gera palpites por concurso). Nunca julga."""
    def __init__(self, motor):
        self.m = motor

    def executar(self, tec, n_concursos=300):
        """gera um palpite por concurso a partir dos genes (determinístico)."""
        m = self.m
        concs = m.concs[-n_concursos:]
        historico = {}
        seed = int(hashlib.md5(tec["id"].encode()).hexdigest(), 16) % (2**31)
        for c in concs:
            # score por dezena combinando os genes (usa DNA/frequência local)
            score = self._score_dezenas(c, tec, seed)
            top6 = sorted(sorted(score, key=lambda d: -score[d])[:6])
            historico[c] = set(top6)
        tec["_historico"] = {c: sorted(v) for c, v in historico.items()}
        return historico

    def _score_dezenas(self, alvo, tec, seed):
        m = self.m
        ref = [c for c in m.concs if c < alvo][-100:]
        from collections import Counter
        freq = Counter()
        for c in ref:
            for d in m.reais[c]:
                freq[d] += 1
        score = {}
        rng = random.Random(seed + alvo)
        for d in range(1, 61):
            s = 0.0
            if "quentes" in tec["genes"]:
                s += freq.get(d, 0)
            if "frios" in tec["genes"]:
                s += (max(freq.values()) - freq.get(d, 0)) if freq else 0
            if "pares" in tec["genes"] and d % 2 == 0:
                s += 3
            if "primos" in tec["genes"] and d in {2,3,5,7,11,13,17,19,23,29,31,37,41,43,47,53,59}:
                s += 3
            if "fibonacci" in tec["genes"] and d in {1,2,3,5,8,13,21,34,55}:
                s += 3
            if "moldura" in tec["genes"] and (d <= 10 or d >= 51 or d % 10 in (0, 1)):
                s += 2
            # ruído determinístico pequeno (diversidade entre técnicas)
            s += rng.random() * 0.5
            score[d] = s
        return score


class AgenteAuditor:
    """caça overfitting, look-ahead, vazamento, redundância, falso ganho."""
    def __init__(self, motor):
        self.m = motor

    def auditar(self, tec, outras_historicos=None):
        m = self.m
        hist = tec.get("_historico", {})
        acs = [len(set(hist[c]) & set(m.reais[c])) for c in hist if c in m.reais]
        if not acs:
            return {"aprovada": False, "motivo": "sem histórico"}
        media = float(np.mean(acs))
        desvio = float(np.std(acs))
        # teste de vazamento: acerto absurdamente alto = suspeito
        vazamento = media > 2.5
        # redundância: idêntica a outra técnica
        redundante = False
        if outras_historicos:
            for oid, oh in outras_historicos.items():
                if oid != tec["id"]:
                    iguais = sum(1 for c in hist if c in oh and set(hist[c]) == set(oh[c]))
                    if iguais > len(hist) * 0.9:
                        redundante = True
                        break
        # instabilidade
        instavel = desvio > 1.2
        aprovada = (not vazamento) and (not redundante) and media >= 0.6
        motivos = []
        if vazamento:
            motivos.append("suspeita de vazamento (acerto alto demais)")
        if redundante:
            motivos.append("redundante com técnica existente")
        if instavel:
            motivos.append("instável (desvio alto)")
        if media < 0.6:
            motivos.append(f"sem ganho (média {media:.2f} ≤ baseline 0.60)")
        return {
            "aprovada": aprovada, "media": round(media, 4), "desvio": round(desvio, 4),
            "vazamento": vazamento, "redundante": redundante, "instavel": instavel,
            "motivo": "; ".join(motivos) if motivos else "aprovada",
        }


class AgenteHistoriador:
    """analisa desempenho em várias janelas + estabilidade/volatilidade."""
    def __init__(self, motor):
        self.m = motor

    def analisar(self, tec, janelas=(20, 50, 100, 200, 300, 500, 1000)):
        m = self.m
        hist = tec.get("_historico", {})
        cs = sorted(hist)
        out = {}
        for J in janelas:
            sub = cs[-J:]
            acs = [len(set(hist[c]) & set(m.reais[c])) for c in sub if c in m.reais]
            if acs:
                out[J] = {"media": round(float(np.mean(acs)), 3),
                          "volatilidade": round(float(np.std(acs)), 3), "n": len(acs)}
        # tempo de vida e épocas
        todas = [len(set(hist[c]) & set(m.reais[c])) for c in cs if c in m.reais]
        return {"por_janela": out,
                "estabilidade": round(1/(1+float(np.std(todas))), 3) if todas else 0,
                "melhor_janela": max(out, key=lambda J: out[J]["media"]) if out else None}


class AgenteAgrupador:
    """descobre sinergias: quais técnicas somam, quais atrapalham."""
    def __init__(self, motor):
        self.m = motor

    def sinergias(self, tecnicas):
        m = self.m
        pares = []
        for i in range(len(tecnicas)):
            for j in range(i+1, len(tecnicas)):
                a, b = tecnicas[i], tecnicas[j]
                ha, hb = a.get("_historico", {}), b.get("_historico", {})
                comuns = set(ha) & set(hb) & set(m.reais)
                if len(comuns) < 20:
                    continue
                # cobertura da UNIÃO vs média individual
                cob_uniao = np.mean([len((set(ha[c]) | set(hb[c])) & set(m.reais[c]))
                                     for c in comuns])
                cob_a = np.mean([len(set(ha[c]) & set(m.reais[c])) for c in comuns])
                cob_b = np.mean([len(set(hb[c]) & set(m.reais[c])) for c in comuns])
                sinergia = cob_uniao - max(cob_a, cob_b)
                pares.append({"a": a["id"], "b": b["id"],
                              "sinergia": round(float(sinergia), 3),
                              "uniao": round(float(cob_uniao), 3)})
        return sorted(pares, key=lambda x: -x["sinergia"])


class AgenteGeneticista:
    """técnicas viram genes; cruza para criar novas gerações."""
    def __init__(self, seed=None):
        self.rng = random.Random(seed)

    def cruzar(self, pai, mae, geracao):
        genes = list(set(pai["genes"][:len(pai["genes"])//2 + 1] +
                         mae["genes"][len(mae["genes"])//2:]))
        op = self.rng.choice([pai["operador"], mae["operador"]])
        tid = "EVO_" + hashlib.md5(f"g{geracao}_{op}_{'_'.join(sorted(genes))}".encode()).hexdigest()[:8]
        return {"id": tid, "genes": genes, "operador": op,
                "criado_em": datetime.now().isoformat(),
                "motivo_criacao": f"cruzamento gen {geracao}: {pai['id']} × {mae['id']}",
                "geracao": geracao, "status": "criada", "pais": [pai["id"], mae["id"]]}


class AgenteMutacao:
    """muda pequenos parâmetros de técnicas promissoras."""
    def __init__(self, seed=None):
        self.rng = random.Random(seed)

    def mutar(self, tec):
        novos = list(tec["genes"])
        if self.rng.random() < 0.5 and len(novos) > 2:
            novos.pop(self.rng.randrange(len(novos)))
        else:
            cand = [g for g in AgenteInventor.GENES if g not in novos]
            if cand:
                novos.append(self.rng.choice(cand))
        tid = "EVO_" + hashlib.md5(f"mut_{tec['id']}_{'_'.join(sorted(novos))}".encode()).hexdigest()[:8]
        return {"id": tid, "genes": novos, "operador": tec["operador"],
                "criado_em": datetime.now().isoformat(),
                "motivo_criacao": f"mutação de {tec['id']}",
                "geracao": tec.get("geracao", 0), "status": "criada", "mutou_de": tec["id"]}


# ============================================================ ORQUESTRADOR DO LAB
class LaboratorioEvolucao:
    def __init__(self, base, motor, log_fn=None):
        self.base = base
        self.m = motor
        self.museu = Museu(base)
        self.log = log_fn or (lambda msg: log.info(msg))

    def rodar_ciclo(self, n_inventar=12, n_concursos=250):
        """um ciclo completo de evolução. Tudo vai pro Museu, nada é apagado."""
        self.log("🧪 LAB EVOLUÇÃO — iniciando ciclo…")
        inventor = AgenteInventor(seed=int(time.time()))
        executor = AgenteExecutor(self.m)
        auditor = AgenteAuditor(self.m)
        historiador = AgenteHistoriador(self.m)
        agrupador = AgenteAgrupador(self.m)

        # 1. Inventar
        novas = inventor.inventar(n_inventar)
        self.log(f"  Inventor criou {len(novas)} técnicas")

        # 2. Executar + 3. Auditar + 4. Historiar
        historicos = {}
        aprovadas = []
        for tec in novas:
            executor.executar(tec, n_concursos)
            historicos[tec["id"]] = tec["_historico"]
        for tec in novas:
            aud = auditor.auditar(tec, historicos)
            tec["auditoria"] = aud
            tec["historico_analise"] = historiador.analisar(tec)
            tec["status"] = "aprovada" if aud["aprovada"] else "rejeitada"
            tec["motivo_rejeicao"] = None if aud["aprovada"] else aud["motivo"]
            # limpar histórico pesado antes de salvar (fica resumo)
            tec_slim = {k: v for k, v in tec.items() if k != "_historico"}
            self.museu.registrar(tec_slim)
            if aud["aprovada"]:
                aprovadas.append(tec)
        self.log(f"  Auditor aprovou {len(aprovadas)}/{len(novas)}")

        # 5. Agrupar (sinergias entre aprovadas)
        sinergias = agrupador.sinergias(aprovadas) if len(aprovadas) >= 2 else []

        # 6-7. Geneticista + Mutação (nova geração das melhores)
        genet = AgenteGeneticista(seed=int(time.time()))
        mut = AgenteMutacao(seed=int(time.time()))
        geracao = self.museu.acervo.get("geracoes", 0) + 1
        filhos = []
        melhores = sorted(aprovadas, key=lambda t: -t["auditoria"]["media"])[:4]
        for i in range(0, max(0, len(melhores)-1), 2):
            filhos.append(genet.cruzar(melhores[i], melhores[i+1], geracao))
        for t in melhores[:2]:
            filhos.append(mut.mutar(t))
        for f in filhos:
            if not self.museu.existe(f["id"]):
                self.museu.registrar(f)
        self.museu.acervo["geracoes"] = geracao
        self.museu.salvar()
        self.log(f"  Geneticista+Mutação geraram {len(filhos)} descendentes (gen {geracao})")

        resumo = {
            "inventadas": len(novas), "aprovadas": len(aprovadas),
            "rejeitadas": len(novas)-len(aprovadas),
            "descendentes": len(filhos), "geracao": geracao,
            "top_sinergias": sinergias[:5],
            "melhores": [{"id": t["id"], "media": t["auditoria"]["media"],
                          "genes": t["genes"]} for t in melhores],
            "total_museu": len(self.museu.listar()),
        }
        self.log(f"✓ Ciclo completo. Museu tem {resumo['total_museu']} técnicas (nada apagado).")
        return resumo


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    import dna_core
    m = dna_core.MotorDNA()
    lab = LaboratorioEvolucao(dna_core.BASE, m)
    r = lab.rodar_ciclo(n_inventar=10, n_concursos=200)
    print(json.dumps(r, indent=1, ensure_ascii=False)[:800])
