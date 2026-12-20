# MAPA COMPLETO — Projeto Mega-Sena ML

> Referência definitiva: o que existe, o que foi testado, o que sobrou.
> Base: 3032 concursos (1996-2026). Mais de 900 hipóteses testadas walk-forward.

---

## PARTE 1 — O QUE EXISTE NO PROJETO

### 1.1 Técnicas (63 com série histórica utilizável, de 113 abas)

**CHUTES_POR_TECNICA.xlsx — 52 técnicas**
- `TEC_*` (16): Ancora_Temporal, CLASSES_FELIZES, Caos_Modular, ESPELHO,
  EVIL_ODIOUS, GRADIENTE_CAMPO, Geometria_M, IA_COMBINADA, LAPLACIANO,
  Massas_ZonaFria, Molas_Geometrica, Ondulacao, Osciladores, Particula,
  Pendulo_Quente, Quentes, Vizinhanca
- `VET_*` (30): Amplitude_Extremos, Atraso, Caos, Centroide, Consecutivos,
  Coocorrencia, Diagonais, Espelhos, Fibonacci, Frio, Grafo, Laplaciano,
  Onda_Senoidal, Periodos, Quadrantes, Sequencias, Vizinhos, Media_Movel,
  Soma_Alvo, Paridade, Frequencia, entre outras
- `GER_*` (5): AI_Padrao, AI_Contrariana, AI_Caotica, AI_Ponderacao,
  Gerador_5_Inteligente

**CHUTES_MEGA_SENA.xlsx — 61 abas** (11 com série por concurso)
DATASET1/2/3, MEGA_ANALISE_*, Backtest_*, MegaFormula_*, CAOS_Hipoteses,
TDA_Persistencia, Padroes_Automaticos_4Niveis, SET_COVER_CHUTES, SUPER_IA

### 1.2 Versões de pipeline (v1–v9)

| Versão | O que faz | Saída |
|---|---|---|
| v1 | Fábrica pool-41, 16 técnicas com funil | MEGA_V1_FABRICA.xlsx |
| v2 | Funil direcional, pesos por período | pool 32 |
| v3 | Motor de Descoberta: 7 técnicas por co-acerto/lift | MEGA_V3 |
| v4 | Compressor: 10 algoritmos (PCA, Shapley, SA) | 17 números |
| v5 | Motor Negativo KEEP/REMOVE, 2 instâncias | 20 e 12 |
| v6 | Professor: DATASET4, 2 AIs isoladas, 8 refinadas | 18 números |
| v7 | Variações que capturam o furo | cobertura 59,7%→97% (pool inflou p/ 59) |
| v8 | Filtros 100%-safe + período | 100% cobertura, elimina 0,1% das combos |
| v9 | Fusão de períodos (3 escalas + calendário) | mapa de períodos fortes/fracos |

### 1.3 Ferramentas (funcionam, ganho verificável)

- `CORRIGIR_EFEITO_DOMINO.py` — corrige Excel travados em ordem de dependência
- `VERIFICADOR_INTEGRIDADE.py` — vazamento + arquivos corrompidos + SuperCalculos
- `AJUSTADOR_ANTI_VAZAMENTO.py` — bloqueia abas fonte-de-gabarito no placar
- `patch_botao_executar_tudo.py` — botão EXECUTAR TUDO / REFRESH no App
- `mega_otimizador_pool.py` — **6 algoritmos de otimização do pool** (novo)
- `AUDITORIA_ARQUITETURAL.md` — mapa de dependências e duplicatas

---

## PARTE 2 — HIPÓTESES TESTADAS (900+)

Baseline: erro 32,05 na previsão da soma; 0,600 acerto/concurso.
Todas walk-forward, com controle aleatório.

### 2.1 Período (82 definições) — nenhuma superou

Bloco fixo (10 a 300 + offsets), janela deslizante (5 a 1000), EMA (α 0,001-0,5),
calendário (mês, estação, quinzena, trimestre, semestre, bimestre, ano, biênio,
quinquênio, semana ISO, dia do mês, dia da semana, paridade), ciclos (7, 14, 28,
29, 30 dias), change-point (4 limiares), adaptativo, 400 híbridos aleatórios.

**Achado:** quanto mais local, pior. Bloco-50 ficou em 600º de 645.
Separação in-sample 4-5x melhor NÃO se traduz em previsão.

### 2.2 Estrutura da série

19 variáveis base → fluxo → onda → aceleração → cruzamentos multinível.
Regressão em 4 grupos, cruzamento de ondas, erro rastreado como variável.
**Nenhum supera baseline. Mais níveis = pior.**

### 2.3 Memória (a mesma pergunta por 15 caminhos)

| Método | Resultado |
|---|---|
| HMM | chi²=2,96 (crítico 9,49) — independente |
| Hurst | H=−0,001 (ruído branco: −0,002) |
| FFT | razão pico/média 10,62 (ruído: 8-10) |
| Compressibilidade LZMA | 1,0559 (aleatório: 1,0333) — incompressível |
| Entropia local | autocorr −0,0025, sem compensação |
| Sobrevivência de dezenas | intervalo médio 9,98 (teórico 10,00), geométrica |
| Hazard | constante em ~48% — sem momentum |
| Autocorrelação | r=−0,011 lag-1 |
| Markov 2ª ordem | z=+1,29; série embaralhada dá o mesmo |
| Dependência número→número | 3600 pares, distribuição normal padrão |

### 2.4 Ideias específicas

| Hipótese | Resultado |
|---|---|
| Anti-primo (prever o que NÃO cai) | 90,28% = idêntico ao acaso (54/60) |
| Inversão/sombra | erro simétrico, viés z=0,00 |
| Variáveis invisíveis (resíduo em camadas) | pior a cada camada |
| Valores dinâmicos (auto-ajuste) | empate — escolhe ser global |
| Quântico (não-observado) | pior conforme o peso aumenta |
| Astrologia (7140 combos, dados reais 30 anos) | distribuição normal padrão |
| DNA astrológico+financeiro seleciona técnica | maior z=+0,87 |
| Mais dados melhora sinal astrológico | z oscila, não cresce |
| Campo gravitacional / pressão de exclusão | abaixo do acaso |
| Repulsão temporal (3540 pares) | z médio +0,0035 |
| Elo rating das dezenas | z=+1,72; 5,3% dos aleatórios igualam |
| Momento de quebra / pré-colapso | z=−0,92 |
| Mahalanobis / concurso gêmeo | abaixo do acaso |
| Energia do sistema | r=−0,0195 |
| Isolation Forest / anomalias | z=+1,37 |

### 2.5 Métodos avançados (listas do GPT)

Todos com controle aleatório: SSA, DMD, wavelet/Haar, EMD, Matrix Pencil,
scan statistics, Ripley's K, Moran's I, Geary's C, join count, Jensen-Shannon,
Wasserstein, Fisher information, Rényi/Tsallis, hipergrafo, simplicial complex,
clique percolation, k-core, temporal motifs, Louvain/modularidade, PageRank,
betweenness, sequential pattern mining, emerging patterns, contrast sets,
minimal rare itemsets, MDL, transfer entropy, mutual information.

**Nenhum passou.** Rényi/Tsallis: distribuição a 0,6% da uniformidade perfeita.

### 2.6 Combinação de técnicas — ONDE HÁ SINAL REAL

| Teste | Resultado | Baseline | Significância |
|---|---|---|---|
| Técnica dominante repete no período (300) | 40% | 1,6% | **z=+9,72** |
| Técnica dominante repete no período (100) | 17% | 1,6% | **z=+6,61** |
| Combinação vencedora repete técnica | 57% | 28% | **2x** |
| Top-6 técnicas fecham os 6 | 1,6% | 0,8% aleatório | **2x** |
| Clusters DIFERENTES vs mesmo cluster | 1,164 | 0,820 | **+42%** |
| Metadados preveem desempenho futuro | R²=0,40 | — | ranking r=+0,31 |

**Menor grupo que fecha os 6:** 2 téc 0,2% · 3 téc 8,9% · 4 téc 31,2% ·
5 téc 21,7% · >5: 38% → **62% fecham com até 5 técnicas**

**Limite:** o grupo vencedor específico não se repete (400 trios distintos em
413 concursos; repetição literal 0/157). Repete QUAIS técnicas participam,
não a combinação exata. Trios do treino fecham 0% no futuro.

### 2.7 Auditoria e otimização do pool (fase final)

| Estratégia | Cobertura teste | z |
|---|---|---|
| **Algoritmo Genético** | **3,2802** | **+1,80** |
| Cross-Entropy | 3,2736 | +1,65 |
| Tabu Search | 3,2659 | +1,48 |
| **Top-32 frequência simples** | **3,2659** | **+1,48** |
| Núcleo inevitável | 3,2440 | +0,99 |
| Hill Climbing / Beam Search | 3,2418 | +0,94 |
| Simulated Annealing | 3,2374 | +0,84 |
| Pool v2 (63 técnicas, 9 versões) | 3,2275 | +0,62 |
| Aleatório | 3,1995 | — |

**Resultados concretos:**
- 13 de 15 trocas identificadas se confirmaram no teste (acaso: 7)
- Melhores trocas: 21→42 (+0,032), 21→17 (+0,030), 7→53 (+0,020)
- 22 dezenas escolhidas por TODOS os 8 métodos:
  `2,4,5,10,16,17,23,24,27,28,29,32,34,36,37,42,44,51,52,53,54,56`
- 14 do pool v2 dispensáveis: `1,7,9,11,12,14,20,21,25,39,40,46,58,60`
- **Sinergia de pares e trios = exatamente ZERO** (cobertura é aditiva)
- Robustez linear: ~3,1% de perda por dezena removida, sem colapso

**O limite:** 16 de 400 pools aleatórios (4%) igualam o campeão.
Top-32 por frequência simples empata com o genético.

### 2.8 Engenharia reversa da cobertura

**Curva do pool mínimo (união dos sorteios numa janela):**

| Janela | Pool mínimo médio | Faixa |
|---|---|---|
| 5 | 24,6 | 19–29 |
| 10 | 39,0 | 31–47 |
| 15 | 47,6 | 41–53 |
| 20 | 52,7 | 46–58 |
| 30 | 57,3 | 53–60 |
| 50+ | 60 | — |

Curva idêntica à teórica do colecionador de cupons para sorteios independentes.

**Janelas fáceis vs difíceis:** a única diferença é repetição entre concursos
consecutivos (0,684 vs 0,482, z=+18,78) — mas é tautológico (menos números
distintos = pool menor) e a variabilidade é idêntica ao aleatório (z=+0,84).
Facilidade NÃO é previsível antes (erro 1,865 vs 1,880 do baseline).

**Núcleo inevitável ≠ frequência:** correlação r=−0,878, interseção top-20 = 15/20.
Mas top-42 mais persistentes fecham 9,5% no futuro vs 10,5% do aleatório (z=−0,89).

---

## PARTE 3 — COBERTURA vs TAMANHO (lei observada)

| Pool | Cobertura 6/6 |
|---|---|
| 17 | 0,03% |
| 20 | 0,1% |
| 30 | 1,6% |
| 40 | 10,1% |
| 50 | 35,5% |
| 55 | 62% |
| 59 | 92% |
| **60** | **100%** |

**Resposta definitiva:** não existe pool < 60 com 100% de cobertura.
Todos os 60 números já saíram; qualquer pool menor falha em algum concurso.
Em janelas curtas (10 concursos) 42 números bastam — mas só se sabe quais
DEPOIS. Escolher 42 antes rende pior que aleatório.

---

## PARTE 4 — ARMADILHAS (não repetir)

1. **`np.gradient` vaza o futuro** — usa i-1 E i+1. Ganho de +2,64 virou −0,34
   com derivada causal.
2. **Aba `dados_AI_pro` contém o resultado** — lida como "chute", acerta 6/6.
3. **Backtest sobre concurso conhecido** — LAB_*_Backtest marcavam 6 acertos.
4. **In-sample ≠ previsão** — bloco-50 separa o passado 4-5x melhor e prevê pior.
5. **Muitas variáveis = memorização** — 3000 variáveis de RUÍDO PURO dão erro
   0,00 no passado (100% acerto) e 97,14 no futuro.
   *O sistema do usuário roda 10 mil variáveis sobre 3032 concursos.*
6. **Comparações múltiplas** — em 645 testes, ~30 "vencem" por acaso (achamos 27).
   Rodando 30 métricas SEM SENTIDO na série real, 2 deram |z|>2.
7. **Artefatos identificados:** wavelet (razão 1,41 = valor do ruído),
   scan statistics (acaso produz mais aglomerados), DMD (autovalor 0,986 é a
   média da série), derivadas (anticorrelação −0,5 é matemática, não estrutura),
   CEC com janela deslizante (r=+0,83 porque janelas compartilham 14 de 15
   concursos).

---

## PARTE 5 — O QUE SOBROU (resistiu a toda verificação)

**1. Jogos com consecutivos têm menos ganhadores**
   1,28 vs 1,64 ganhadores (z=+2,44, n=640 concursos com ganhador).
   Brecha de APOSTA: mesma chance de ganhar, ~20% menos gente dividindo.
   Não aumenta a chance de acertar — aumenta quanto se recebe se acertar.

**2. Técnicas de clusters diferentes cobrem 42% mais**
   1,164 vs 0,820 acertos. Regra prática para montar grupos.
   Mutual Information revelou técnicas redundantes (cópias com nomes diferentes).

**3. Persistência de técnicas dominantes por período (z=+9,72)**
   Real, mas o ganho prático é +0,001 acerto/concurso — todas rendem ~0,6.

**4. Trocas de pool validadas fora da amostra (13/15)**
   Existe paisagem de otimização real. Ganho: +0,053 sobre o pool v2.
   Mas 4% dos pools aleatórios igualam o resultado otimizado.

---

## PARTE 6 — O QUE NÃO FOI TESTADO

1. **Ordem de saída das bolas** — só usamos o conjunto, nunca a sequência.
   Viés mecânico apareceria aqui.
2. **Dados físicos do sorteio** — globo, lote de esferas, operador, horário.
   Não estão na base.
3. **Outras loterias como controle** — rodar as mesmas hipóteses na
   Quina/Lotofácil. Se algo funciona só na Mega, é ruído.
4. **Bateria NIST/Diehard** — teste formal de aleatoriedade.
5. **Sorteios anulados ou re-sorteados** — pontos onde o processo saiu do normal.

---

## RESUMO EXECUTIVO

Após 900+ hipóteses testadas walk-forward com controle aleatório, em famílias
matemáticas independentes (estatística, informação, grafos, topologia, espectral,
astrológica, otimização combinatória), o resultado é convergente:

**A Mega-Sena se comporta como processo aleatório em todas as medidas testadas.**

O valor construído está em:
- Ferramentas de manutenção que consertam problemas reais do projeto
- O otimizador de pool (ganho pequeno mas mensurável e validado)
- A brecha de aposta dos consecutivos (única vantagem defensável)
- O mapa do que já foi testado, para não repetir caminhos
