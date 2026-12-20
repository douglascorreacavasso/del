# -*- coding: utf-8 -*-
"""
pipeline_lab.py — O PIPELINE ÚNICO E AUTOMÁTICO (arquitetura oficial do Doug)
=============================================================================
UM só fluxo encadeado. Cada etapa alimenta a próxima. Dispara de UM clique
("Gerar Chutes") e vai até o CHUTE_FINAL.xlsx + painel atualizado.

Ordem oficial (cada seta = etapa que alimenta a próxima):
  histórico → fontes → Excel → DNA → regimes/microperíodos →
  microperíodos semelhantes → especialistas → pesos dinâmicos → funil →
  Otimizador de Janela → ILP (refinador) → Fechamento (quando aplicável) →
  SUPER IA → PAR FINAL → CHUTE_FINAL.xlsx → painel → histórico → aprendizado.

Princípios:
  * HÍBRIDO: reusa Excel/cache/histórico; só recalcula quando falta ou há
    concurso novo. Nunca reprocessa milhares de concursos à toa.
  * AUDITÁVEL: cada etapa grava rastro (por que técnica ganhou/perdeu peso,
    qual microperíodo, quais especialistas, como o funil reduziu, contribuição
    de cada módulo). Nada de caixa-preta.
  * REFINADORES no lugar certo: ILP e Fechamento entram DEPOIS do funil, para
    refinar — nunca como decisão principal.

Uso no LAB:
    from pipeline_lab import PipelineLAB
    pipe = PipelineLAB(log=self.update_log)
    caminho_xlsx = pipe.gerar_chutes()      # roda tudo, devolve o CHUTE_FINAL
"""
import os, json, time, logging, hashlib
from datetime import datetime
import numpy as np
import pandas as pd

from dna_core import MotorDNA, VarreduraAutomatica, achar_base
from caminhos import excel_trabalho

log = logging.getLogger("pipeline_lab")


class Rastro:
    """coletor de auditoria: cada etapa deixa evidência aqui."""
    def __init__(self):
        self.etapas = []
        self.t0 = time.time()

    def marcar(self, n, nome, detalhe, dados=None):
        self.etapas.append({
            "passo": n, "nome": nome, "detalhe": detalhe,
            "t": round(time.time()-self.t0, 2), "dados": dados or {},
        })

    def to_dict(self):
        return {"gerado": datetime.now().isoformat(), "etapas": self.etapas}


class PipelineLAB:
    def __init__(self, base=None, log_fn=None, cache=True):
        self.base = base or achar_base()
        self.log_fn = log_fn or (lambda m: log.info(m))
        self.cache = cache
        self.rastro = Rastro()
        self.res_dir = os.path.join(self.base, "Resultado")
        self.hist_dir = os.path.join(self.res_dir, "CHUTE_FINAL_HIST")
        self.aprend_path = os.path.join(self.res_dir, "aprendizado_dna.json")
        os.makedirs(self.hist_dir, exist_ok=True)

    def _log(self, msg):
        try:
            self.log_fn(msg)
        except Exception:
            pass
        log.info(msg)

    # ---- HÍBRIDO: assinatura do estado p/ decidir se recalcula
    def _assinatura_fontes(self):
        p = excel_trabalho(self.res_dir, "CHUTES_POR_TECNICA.xlsx")
        if not os.path.exists(p):
            return None
        st = os.stat(p)
        return f"{int(st.st_mtime)}_{st.st_size}"

    # =============================================== PIPELINE
    def replay(self, concurso_alvo, K=25, top=8):
        """MODO REPLAY (item 7): reexecuta o pipeline exatamente como teria sido
        no momento daquele concurso — sem usar nenhuma informação futura."""
        self._log(f"⏪ REPLAY do concurso {concurso_alvo} (walk-forward puro)…")
        # o MotorDNA já é walk-forward (microperíodo só olha c < alvo). O replay
        # apenas fixa o alvo no passado e roda o mesmo fluxo.
        return self._executar(K=K, top=top, alvo_forcado=concurso_alvo)

    def gerar_chutes(self, K=25, top=8):
        return self._executar(K=K, top=top, alvo_forcado=None)

    def gerar_dual(self, K=25, top=8):
        """gera os DOIS DNAs (enxuto 31 + completo) e compara — pedido do Doug.
        Pode revelar contextos onde o rico ajuda mesmo perdendo na média."""
        self._log("═" * 50)
        self._log("MODO DUAL — gerando DNA enxuto E completo para comparar")
        from dna_core import MotorDNA
        resultados = {}
        for modo, rico, mx in [("enxuto", False, 0), ("completo", True, 50)]:
            self._log(f"[dual] rodando DNA {modo}…")
            m = MotorDNA(self.base, dna_rico=rico, max_features_externas=mx)
            alvo = m.concs[-1] + 1
            micro = m.microperiodo(alvo, K)
            esp = m.especialistas([c for c, _ in micro])
            _, _, pesos = m.pesos_dinamicos(alvo, K, top)
            # voto contextual → top6
            votos = {}
            for f, w in pesos.items():
                if alvo in m.picks.get(f, {}):
                    for d in m.picks[f][alvo]:
                        votos[d] = votos.get(d, 0) + w
                elif m.concs[-1] in m.picks.get(f, {}):
                    for d in m.picks[f][m.concs[-1]]:
                        votos[d] = votos.get(d, 0) + w
            top6 = sorted(sorted(votos, key=lambda d: -votos[d])[:6]) if votos else []
            resultados[modo] = {
                "n_features": len(m.labels or []),
                "microperiodo": [c for c, _ in micro][:10],
                "top_especialistas": list(esp)[:5],
                "top6": top6,
            }
        # comparação
        a, b = resultados["enxuto"], resultados["completo"]
        comum = set(a["top6"]) & set(b["top6"])
        self._log(f"[dual] enxuto={a['top6']} | completo={b['top6']} | "
                  f"concordam em {len(comum)}/6")
        resultados["comparacao"] = {
            "concordancia_top6": len(comum),
            "dezenas_comuns": sorted(comum),
            "so_enxuto": sorted(set(a["top6"]) - set(b["top6"])),
            "so_completo": sorted(set(b["top6"]) - set(a["top6"])),
        }
        # salvar JSON de comparação
        import json as _j
        try:
            p = os.path.join(self.hist_dir, "COMPARA_DNA_dual.json")
            with open(p, "w", encoding="utf-8") as f:
                _j.dump(resultados, f, indent=1, ensure_ascii=False)
        except Exception:
            pass
        return resultados

    def _executar(self, K=25, top=8, alvo_forcado=None):
        R = self.rastro
        self._log("═" * 50)
        self._log("PIPELINE LAB — iniciando fluxo único automático")

        # PASSO 1-3: histórico + fontes + Excel (varredura automática, híbrido)
        self._log("[1-3] Varredura automática (histórico + fontes + Excel)…")
        m = MotorDNA(self.base)
        alvo = alvo_forcado if alvo_forcado else m.concs[-1] + 1
        # no replay, o alvo é histórico: garantimos que nada futuro vaze
        if alvo_forcado:
            m.concs = [c for c in m.concs if c <= alvo_forcado]
        R.marcar(1, "historico", f"{len(m.concs)} concursos carregados",
                 {"ultimo": m.concs[-1], "alvo": alvo})
        R.marcar(2, "fontes", f"{len(m.picks)} fontes descobertas (auto)",
                 {"fontes": sorted(m.picks)})
        R.marcar(3, "excel_dna", f"{len(m.registro.ids_ativos())} features DNA vivas",
                 {"features": m.registro.ids_ativos()})

        # PASSO 4-5: DNA do alvo + regimes/assinatura
        self._log("[4-5] Extraindo DNA do concurso atual + regime…")
        dna_alvo = m.dna_legivel(m.concs[-1])
        R.marcar(4, "dna_alvo", "DNA do contexto atual extraído", {"dna": dna_alvo})

        # PASSO 6: microperíodos geneticamente semelhantes
        self._log("[6] Buscando microperíodos geneticamente semelhantes…")
        micro = m.microperiodo(alvo, K)
        R.marcar(6, "microperiodo",
                 f"{len(micro)} concursos semelhantes (K={K})",
                 {"concursos": [c for c, _ in micro],
                  "distancias": {str(c): d for c, d in micro}})

        # PASSO 7: especialistas do contexto
        self._log("[7] Identificando técnicas especialistas do contexto…")
        micro_cs = [c for c, _ in micro]
        esp = m.especialistas(micro_cs)
        mg = m.media_global()
        esp_rastro = {f: {"micro": esp[f]["media"], "global": round(mg.get(f, 0), 3),
                          "ganho": round(esp[f]["media"]-mg.get(f, 0.6), 3),
                          "n": esp[f]["n"], "ic95": esp[f]["ic95"]}
                      for f in list(esp)[:15]}
        R.marcar(7, "especialistas", f"{len(esp)} fontes avaliadas no contexto",
                 {"top": esp_rastro})

        # PASSO 8: pesos dinâmicos (por que cada técnica ganhou/perdeu peso)
        self._log("[8] Calculando pesos dinâmicos contextuais…")
        _, _, pesos = m.pesos_dinamicos(alvo, K, top)
        motivo_peso = {}
        for f in list(esp):
            g = esp[f]["media"] - mg.get(f, 0.6)
            motivo_peso[f] = ("ganhou peso (especialista neste DNA)" if f in pesos
                              else f"peso zero (ganho {g:+.2f} insuficiente no contexto)")
        R.marcar(8, "pesos", f"{len(pesos)} fontes com peso ativo",
                 {"pesos": pesos, "motivos": motivo_peso})

        # PASSO 9-11: executar técnicas/vetores/geradores (HÍBRIDO: lê Excel do alvo)
        self._log("[9-11] Reunindo chutes de técnicas/vetores/geradores (alvo)…")
        chutes_alvo = {f: sorted(m.picks[f][alvo]) for f in m.picks if alvo in m.picks[f]}
        if not chutes_alvo:
            # concurso novo sem chutes no Excel → usar último disponível como proxy
            ultimo = m.concs[-1]
            chutes_alvo = {f: sorted(m.picks[f][ultimo]) for f in m.picks if ultimo in m.picks[f]}
            R.marcar(9, "chutes_fontes",
                     f"alvo sem Excel; usei proxy do {ultimo} (recalc pendente)",
                     {"n": len(chutes_alvo), "proxy": ultimo})
        else:
            R.marcar(9, "chutes_fontes", f"{len(chutes_alvo)} fontes com chute p/ o alvo",
                     {"n": len(chutes_alvo)})

        # PASSO 11-12: aplicar pesos contextuais → voto ponderado por dezena → funil
        self._log("[11-12] Aplicando pesos e construindo o funil…")
        votos = {}
        contrib = {}
        for f, dz in chutes_alvo.items():
            w = pesos.get(f, 0.0)
            for d in dz:
                votos[d] = votos.get(d, 0.0) + w
                contrib.setdefault(d, []).append(f)
        # se ninguém tem peso (contexto fraco), usa contagem simples
        if sum(votos.values()) == 0:
            for f, dz in chutes_alvo.items():
                for d in dz:
                    votos[d] = votos.get(d, 0.0) + 1
                    contrib.setdefault(d, []).append(f)
        ranked = sorted(range(1, 61), key=lambda d: -votos.get(d, 0))

        # PASSO 13-19: funil TOP60→TOP6 (cada etapa registrada)
        self._log("[13-19] Gerando funil TOP60→TOP6…")
        etapas = [60, 50, 40, 30, 20, 10, 6]
        funil = {}
        elim_por_etapa = {}
        prev = set(range(1, 61))
        for e in etapas:
            mantidas = set(ranked[:e])
            eliminadas = prev - mantidas
            funil[e] = sorted(mantidas)
            elim_por_etapa[e] = sorted(eliminadas)
            prev = mantidas
        R.marcar(13, "funil", "funil TOP60→TOP6 construído",
                 {"funil": {str(e): funil[e] for e in etapas},
                  "eliminadas": {str(e): elim_por_etapa[e] for e in etapas}})

        # PASSO extra: Otimizador de Janela (parametrizável, config JSON)
        self._log("[+] Otimizador de Janela (parametrizável, 19 janelas)…")
        from otimizador_janelas import OtimizadorJanelas
        otim = OtimizadorJanelas(m, self.base)
        melhor_janela = otim.melhor_global(n_teste=60)
        melhor_janela["K"] = min(melhor_janela.get("melhor", 25), 60)
        R.marcar(14, "otimizador_janela",
                 f"janela recomendada {melhor_janela.get('melhor')} "
                 f"(de {len(otim.janelas)} testadas)", melhor_janela)

        # PASSO Contribuição Marginal (item 11): exclusividade de cada fonte
        self._log("[+] Contribuição marginal (exclusividade por fonte)…")
        from refinadores import contribuicao_marginal, comparar_refinadores
        picks_alvo_sets = {f: set(dz) for f, dz in chutes_alvo.items()}
        marginal = contribuicao_marginal(picks_alvo_sets)
        R.marcar(14, "contrib_marginal", "exclusividade por fonte calculada",
                 {"top": dict(list(marginal.items())[:12])})

        # PASSO ILP + greedy COEXISTINDO e comparados (item 4)
        self._log("[+] Refinadores: greedy + ILP real (comparação automática)…")
        entrada_ref = funil.get(40, ranked[:40])
        comp_ref = comparar_refinadores(entrada_ref, votos, tamanho=20,
                                        cobertura_fontes=contrib)
        ilp = {"entrada": comp_ref["greedy"]["entrada"],
               "grupo_refinado": comp_ref["ilp"].get("saida", comp_ref["greedy"]["saida"]),
               "tamanho_saida": 20,
               "criterio": comp_ref["leitura"],
               "comparacao": comp_ref}
        R.marcar(15, "refinadores", f"greedy vs ILP: {comp_ref['leitura']}",
                 {"vencedor": comp_ref["vencedor"],
                  "ganho_ilp": comp_ref["ganho_ilp_sobre_greedy"],
                  "greedy_ms": comp_ref["greedy"]["tempo_ms"],
                  "ilp_ms": comp_ref["ilp"].get("tempo_ms", 0)})

        # PASSO Fechamento (quando aplicável)
        self._log("[+] Gerador de Fechamento (cartelas sobre o TOP30)…")
        fech = self._fechamento(funil.get(30, ranked[:30]), votos, n_cartelas=9)
        R.marcar(16, "fechamento", f"{len(fech)} cartelas de fechamento geradas",
                 {"cartelas": fech})

        # PASSO SUPER IA + FUSÃO + PAR FINAL: linhas finais de estratégias distintas
        self._log("[+] SUPER IA + FUSÃO CONTEXTUAL + PAR FINAL…")
        from laboratorio_fusao import LaboratorioFusao
        labf = LaboratorioFusao(m)
        # a votação sozinha espalha (o Doug provou). Geramos linhas de MÚLTIPLAS
        # estratégias, cada uma com lógica diferente:
        linhas = []
        # 1) voto contextual (consenso) — mantido para comparar
        linha_ia = sorted(ranked[:6])
        linhas.append(("SUPER-IA (voto contextual)", linha_ia))
        # 2) melhor FUSÃO de 2 no microperíodo → pega as 6 mais votadas DENTRO da fusão
        fus2, _ = labf.camada_contextual(2, alvo, K=40, top=5)
        if fus2:
            melhor = fus2[0]
            uni = labf.fundir(melhor["tecnicas"], alvo)
            if uni:
                # 6 dezenas da fusão priorizando as de maior voto contextual
                cand = sorted(uni["uniao"], key=lambda d: -votos.get(d, 0))[:6]
                linhas.append((f"FUSÃO: {'+'.join(t.split('_')[-1][:6] for t in melhor['tecnicas'])}",
                               sorted(cand)))
        # 3) melhor FUSÃO de 3 no microperíodo
        fus3, _ = labf.camada_contextual(3, alvo, K=40, top=3)
        if fus3:
            melhor3 = fus3[0]
            uni3 = labf.fundir(melhor3["tecnicas"], alvo)
            if uni3:
                cand3 = sorted(uni3["uniao"], key=lambda d: -votos.get(d, 0))[:6]
                linhas.append((f"FUSÃO3: {'+'.join(t.split('_')[-1][:5] for t in melhor3['tecnicas'])}",
                               sorted(cand3)))
        # 4) par campeão (mantido)
        linhas += self._par_final(m, alvo)
        # 5) EQUIPE POR DNA (rede de técnicas — GPT/Doug): o DNA monta o time
        self._log("[+] Descobridor de Consensos — equipe por DNA + grafo…")
        from mega_descobridor_consensos import DescobridorConsensos
        desc = DescobridorConsensos(m, self.base)
        equipe_dna = desc.gerar_por_equipe(alvo, k=3, K=40)
        if equipe_dna and equipe_dna["uniao"]:
            cand_eq = sorted(equipe_dna["uniao"], key=lambda d: -votos.get(d, 0))[:6]
            linhas.append((f"EQUIPE-DNA: {'+'.join(t.split('_')[-1][:5] for t in equipe_dna['equipe'])}",
                           sorted(cand_eq)))
        # grafo + comunidades (para as abas)
        desc.grafo.construir(m.concs[-200:])
        comunidades = desc.grafo.comunidades()
        # GRAFO ENRIQUECIDO (pontos do GPT): DNA técnica, papéis, DNA fusão
        from grafo_enriquecido import GrafoEnriquecido
        genr = GrafoEnriquecido(m)
        eq_balanceada, papeis_map = genr.equipe_balanceada(alvo, K=40)
        if eq_balanceada:
            cand_bal = sorted(set().union(*[m.picks[f][alvo] for f in eq_balanceada
                              if alvo in m.picks.get(f, {})]) or
                              set().union(*[m.picks[f][m.concs[-1]] for f in eq_balanceada
                              if m.concs[-1] in m.picks.get(f, {})]),
                              key=lambda d: -votos.get(d, 0))[:6]
            if cand_bal:
                linhas.append((f"EQUIPE-BALANCEADA: {'+'.join(t.split('_')[-1][:4] for t in eq_balanceada)}",
                               sorted(cand_bal)))
        R.marcar(17, "super_ia_fusao_par", "linhas finais de estratégias distintas",
                 {"linhas": {n: l for n, l in linhas},
                  "equipe_dna": equipe_dna["equipe"] if equipe_dna else None,
                  "n_comunidades": len(comunidades),
                  "obs": "voto espalha; fusão concentra; equipe-DNA monta o time por contexto"})

        # PASSO 20: montar o Excel de auditoria completo
        self._log("[20] Gerando CHUTE_FINAL.xlsx com auditoria completa…")
        contexto = {
            "alvo": alvo, "motor": m, "dna_alvo": dna_alvo, "micro": micro,
            "esp": esp, "esp_rastro": esp_rastro, "mg": mg, "pesos": pesos,
            "motivo_peso": motivo_peso, "votos": votos, "contrib": contrib,
            "ranked": ranked, "funil": funil, "elim": elim_por_etapa,
            "linhas": linhas, "ilp": ilp, "fechamento": fech,
            "janela": melhor_janela, "chutes_alvo": chutes_alvo,
            "marginal": marginal, "comp_ref": comp_ref,
            "lab_fusao": labf,
            "equipe_dna": equipe_dna, "grafo": desc.grafo, "comunidades": comunidades,
            "grafo_enr": genr, "equipe_balanceada": eq_balanceada, "papeis_map": papeis_map,
        }
        # inventário automático (item 8)
        try:
            from inventario import inventariar
            contexto["inventario"] = inventariar(self.base, m)
        except Exception:
            contexto["inventario"] = []
        caminho = self._gerar_excel(contexto)
        R.marcar(20, "excel", f"CHUTE_FINAL salvo", {"caminho": caminho})

        # PASSO 21-22: histórico + aprendizado
        self._log("[21-22] Gravando histórico + aprendizado…")
        self._salvar_rastro(alvo)
        aprend = self._aprender(m)
        R.marcar(22, "aprendizado", "estatísticas atualizadas p/ próximo concurso",
                 aprend)

        # PASSO 23: NORMALIZAR abas (regra fixa do Doug: último concurso primeiro,
        # aba consolidada do 1º ao próximo). Automático — nunca mais sai errado.
        self._log("[23] Normalizando abas (último concurso no topo)…")
        try:
            from normalizar_abas import normalizar_excel, reconstruir_todos_chutes
            cpt = excel_trabalho(self.res_dir, "CHUTES_POR_TECNICA.xlsx")
            if os.path.exists(cpt):
                normalizar_excel(cpt)              # todas as abas: último primeiro
                reconstruir_todos_chutes(cpt)      # aba consolidada 1º→próximo
            R.marcar(23, "normalizar", "abas ordenadas (último primeiro) + consolidada")
        except Exception as e:
            self._log(f"[23] aviso normalização: {e}")

        # PASSO 24: SAIDA_FINAL.xlsx — o ÚNICO arquivo que o Doug precisa abrir.
        # Arquiva os Excel de trabalho em Resultado/EXCEL/ e deixa só este na frente.
        self._log("[24] Montando SAIDA_FINAL.xlsx (o único que importa)…")
        try:
            from saida_final import gerar as gerar_saida
            info = gerar_saida(self.base)
            self._log(f"[24] ✓ SAIDA_FINAL.xlsx — {info['jogos']} jogos "
                      f"(alvo {info['alvo']}) | {info['arquivados']} Excel arquivados")
            R.marcar(24, "saida_final", "SAIDA_FINAL.xlsx gerado", info)
        except Exception as e:
            self._log(f"[24] aviso saída final: {e}")

        self._log(f"✓ PIPELINE COMPLETO → {os.path.basename(caminho)}")
        self._log("   👉 ABRA: Resultado/SAIDA_FINAL.xlsx (aba JOGUE_ISTO)")
        self._log("═" * 50)
        return caminho

    # =============================================== REFINADORES (no fluxo)
    def _otimizar_janela(self, m, alvo, janelas=(15, 25, 40, 60, 100)):
        """testa K e escolhe o que dá melhor acerto da especialista (walk-forward)."""
        ult = m.concs[-120:]
        resultados = {}
        for K in janelas:
            acs = []
            for a in ult:
                micro = [c for c, _ in m.microperiodo(a, K)]
                if len(micro) < 8:
                    continue
                esp = m.especialistas(micro)
                if not esp:
                    continue
                top = list(esp)[0]
                if a in m.picks.get(top, {}) and a in m.reais:
                    acs.append(len(m.picks[top][a] & set(m.reais[a])))
            if acs:
                resultados[K] = round(float(np.mean(acs)), 4)
        if not resultados:
            return {"K": 25, "scores": {}}
        melhor = max(resultados, key=resultados.get)
        return {"K": melhor, "scores": resultados,
                "leitura": f"K={melhor} deu melhor acerto médio ({resultados[melhor]})"}

    def _ilp_refina(self, grupo, votos, tamanho=20):
        """refinador: seleciona subconjunto de maior voto (greedy determinístico).
        NÃO é decisão final — só ranqueia dentro do que o funil já entregou."""
        ordenado = sorted(grupo, key=lambda d: -votos.get(d, 0))
        reduzido = ordenado[:tamanho]
        return {"entrada": sorted(grupo), "tamanho_saida": tamanho,
                "grupo_refinado": sorted(reduzido),
                "criterio": "maior voto ponderado dentro do funil (refino, não decisão)"}

    def _fechamento(self, grupo30, votos, n_cartelas=9):
        """gera cartelas de 6 sobre o TOP30, cobrindo as dezenas de maior voto."""
        ordenado = sorted(grupo30, key=lambda d: -votos.get(d, 0))
        cartelas = []
        # janelas deslizantes garantem que toda dezena do TOP entra em alguma cartela
        passo = max(1, (len(ordenado) - 6) // max(1, n_cartelas - 1)) if len(ordenado) > 6 else 1
        for i in range(n_cartelas):
            ini = min(i * passo, max(0, len(ordenado) - 6))
            cartelas.append(sorted(ordenado[ini:ini+6]))
        return cartelas

    def _par_final(self, m, alvo):
        """reaproveita o par campeão se presente nas fontes."""
        par = []
        for nome in ("TEC_Geometria_M", "Geometria_M", "TEC_Molas_Geometrica", "Molas_Geometrica"):
            if nome in m.picks and alvo in m.picks[nome]:
                par.append((f"PAR — {nome}", sorted(m.picks[nome][alvo])))
            elif nome in m.picks and m.concs[-1] in m.picks[nome]:
                par.append((f"PAR — {nome} (últ.)", sorted(m.picks[nome][m.concs[-1]])))
            if len(par) == 2:
                break
        return par

    # =============================================== APRENDIZADO
    def _aprender(self, m):
        """compara previsões passadas x realidade e atualiza estatísticas."""
        registro = {"atualizado": datetime.now().isoformat(),
                    "n_concursos": len(m.concs),
                    "n_fontes": len(m.picks)}
        # desempenho recente por fonte (últimos 100)
        ult = m.concs[-100:]
        desemp = {}
        for f, pk in m.picks.items():
            acs = [len(pk[c] & set(m.reais[c])) for c in ult if c in pk and c in m.reais]
            if acs:
                desemp[f] = round(float(np.mean(acs)), 4)
        registro["desempenho_recente"] = dict(sorted(desemp.items(), key=lambda x: -x[1]))
        try:
            with open(self.aprend_path, "w", encoding="utf-8") as fp:
                json.dump(registro, fp, indent=1, ensure_ascii=False)
        except Exception:
            pass
        return {"fontes_avaliadas": len(desemp),
                "melhor_recente": max(desemp, key=desemp.get) if desemp else None}

    def _salvar_rastro(self, alvo):
        p = os.path.join(self.hist_dir, f"RASTRO_{alvo}.json")
        try:
            with open(p, "w", encoding="utf-8") as fp:
                json.dump(self.rastro.to_dict(), fp, indent=1, ensure_ascii=False)
        except Exception:
            pass

    # =============================================== EXCEL
    def _gerar_excel(self, ctx):
        from abas_pipeline import montar_workbook
        alvo = ctx["alvo"]
        wb = montar_workbook(ctx, self.rastro)
        caminho = os.path.join(self.hist_dir, f"CHUTE_FINAL_{alvo}.xlsx")
        wb.save(caminho)
        # JSON paralelo (reprodução por software)
        try:
            jp = os.path.join(self.hist_dir, f"CHUTE_FINAL_{alvo}.json")
            with open(jp, "w", encoding="utf-8") as fp:
                json.dump({"alvo": alvo, "linhas": {n: l for n, l in ctx["linhas"]},
                           "funil": {str(k): v for k, v in ctx["funil"].items()},
                           "pesos": ctx["pesos"], "dna": ctx["dna_alvo"]},
                          fp, indent=1, ensure_ascii=False)
        except Exception:
            pass
        return caminho


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    PipelineLAB().gerar_chutes()
