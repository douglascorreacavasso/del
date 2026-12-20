# RELATÓRIO FINAL — ARCH-HYPOTHESIS (Mega-Sena)

**Data:** 2026-08-16 · **Banco:** congelado no concurso 3032 (números até 3033; forward real 3033-3042) · **Autor da execução:** assistente + Douglas

> Objetivo do projeto: descobrir, de forma científica e à prova de vazamento, se a
> Mega-Sena tem QUALQUER estrutura previsível — e, se não tiver, extrair a única
> vantagem real (payout). Este relatório consolida TODOS os testes e vereditos.

---

## 1. Veredito em uma linha

**Previsão dos 6 números (ou de um grupo que os contenha) acima do acaso: não existe.**
Testamos todo o arsenal — fixo, por período, adaptativo, variável latente/Kalman,
correlação, condicional, walk-forward exógeno. Todos: **fecham 100% do passado, caem
para o acaso no futuro.** A única vantagem medida, real e defensável é o **PAYOUT**.

---

## 2. As duas "descobertas" que eram VAZAMENTO (gabarito)

O que dava a ilusão de "a fórmula chega nos números":

| Fonte | O que continha | Prova |
|---|---|---|
| Aba `dados_AI_pro` (saida_tratada.xlsx) | N1..N6 = o próprio sorteio | 2931/2931 = **100%** |
| Fórmula 13 camadas — `MOPS_Results` P1..P6 | pesos ajustados p/ reproduzir o sorteio | 2928/2929 = **100%** |

Ambas "acertam 6/6" porque **usam a resposta como entrada** (reconciliação: ajustar os
pesos até bater o alvo). Isso é 100% no passado **por construção** — nunca previsão.
A `dados_AI_pro` foi purgada do scoring (mód 27 detector + guardas). A fórmula de 13
camadas é reconciliação: útil como estudo, não como preditor.

---

## 3. A "variável invisível" L(t) — provada e salva

Definição honesta: L(t) = as dezenas do sorteio que **escapam** do pool base-36 (as que
o modelo NÃO tinha). Somar L(t) ao pool fecha 100% — mas L(t) é justamente o que não se
sabe antes. **Média: 2,35 dezenas invisíveis por concurso.** Salvo em
`VARIAVEIS_POR_CONCURSO.xlsx` (aba INVISIVEL), por concurso.

- Análise fatorial (5 fatores) sobre L(t): autocorrelação lag-1 ~0 (−0,037 a 0,000) = **ruído branco**.
- Regressão estrutural fora da amostra: fecha6 3,90% vs acaso 3,89% (z=+0,02).
- **L(t+1) é independente de L(t).** Por isso 100% no passado nunca vira 100% no futuro.

---

## 4. Bateria completa de testes (todos honestos, fora da amostra)

| # | Teste | Método | Resultado FUTURO |
|---|---|---|---|
| 1 | Rastreio forward (mód 25) | chute congelado vs 3033-3042 reais | 0 métodos batem o acaso |
| 2 | 63 técnicas (mód 26) | ranking + Bonferroni | nenhuma passa |
| 3 | Combinação/sinergia | união de técnicas | cobertura = tamanho (sinergia 0) |
| 4 | Grupo ~36 treino/teste (mód 29) | greedy set-cover | z oscila +1,98/−0,91 = ruído |
| 5 | Eng. reversa das vitórias (mód 28) | 2111/2233/3005 vs resto | nenhuma variável distingue |
| 6 | Adaptativo por período (mód 31) | ciclo de acúmulo | 89,6% passado / **4,19% futuro** |
| 7 | Gerador por período futuro (mód 32) | estação/acúmulo conhecidos | pool6≈0,60, pool36≈3,9% (não ajuda) |
| 8 | Variável latente/Kalman (mód 33) | análise fatorial + espaço de estados | 100% passado / **ruído branco** |
| 9 | Correlação vars conhecidas (mód 34) | 480 pares + modelo GB | acaso; modelo z=−1,06 |
| 10 | Condicional (mód 35) | 165 testes + FDR (Benjamini-Hochberg) | **0 sobrevivem** |
| 11 | Walk-forward exógeno (mód 36) | janela expansível, grupo 30/36/40 | K30:−0,14 · K36:−0,69 · K40:−0,48 |
| 12 | Rastreio de fórmulas (mód 38) | regressão simbólica + Meta-Regra G | G não prevê (−9pp); cego z=−0,10 |
| 13 | Pipeline triplo (mód 39) | invisível \| fórmula13 \| cruzado | 3 modos sem sinal; positivos = circular |
| 14 | Regressão simbólica (mód 40) | gplearn: fórmula fechada + params | ganho futuro −0,013; α(1/d^α)≈0,15 |
| 15 | **Modelo quântico (mód 41)** | caminhada quântica + robustez por T | z6 oscila −1,5/+2,5; mediano −0,54 = ruído |

**Duas armadilhas importantes documentadas:**
- **2ª LEAK:** a fórmula de 13 camadas (`MOPS_Results` P1..P6) == o sorteio real em
  2928/2929 = 100% — os pesos são ajustados por concurso para reproduzir o alvo
  (reconciliação/gabarito). Explica por que "parecia funcionar".
- **Falsos positivos por T sortudo:** quântico T=30 deu z=+2,53, mas variando T o z
  vira −1,52 (mediano −0,54). Um teste isolado dar z>2 é esperado por acaso — só vale
  se sobrevive à variação do parâmetro. Nenhum sobreviveu.

**Contagem de números distintos por período (fato aritmético):** 7 concursos → ~31
dezenas; 15 → ~47; ~45 → todas as 60. Logo 36 números só cobrem 100% de janela ≤~7
concursos; período longo exige ~60 (o volante inteiro). Não é falta de fórmula — é contagem.

---

## 5. O que É real e mensurável — PAYOUT

Descoberta forte (concorrente, não preditiva): sorteios que **acumulam** têm perfil
**impopular** — mais dezenas altas (z=+4,32), soma maior (z=+6,18), mais consecutivo
(z=+2,89), menos 1-12 (z=−5,13). Mecanismo: números impopulares → ninguém joga → acumula.

E o jackpot conhecido 3 dias antes prevê o **payout** (não os números):
P(sair ganhador) sobe 17,3% → 32,1% conforme o acúmulo cresce (mais gente joga).

**Regra acionável (a única com retorno real):**
> Jogue o perfil impopular (dezenas altas, um par consecutivo, soma ~185, evite 1-12),
> de preferência quando o jackpot está grande (acúmulo 7+). Mesma chance de acertar,
> mas se sair você divide com pouquíssimos — ~+33% no prêmio esperado.

**Par pronto (perfil de acúmulo, complementares):**
- JOGO 1: **13 32 33 34 36 41**
- JOGO 2: **14 35 37 38 39 42**

---

## 6. Entregáveis (o que ficou no projeto)

- **Módulos** `arch_dados.py` + `arch_modulo25..41.py` — rastreio forward, 63 técnicas,
  payout, leak-detector, eng. reversa, grupo por período, gerador por período, variável
  latente/Kalman, correlação, condicional/FDR, walk-forward exógeno, dossiê, rastreio de
  fórmulas, pipeline triplo, regressão simbólica (gplearn) e modelo quântico. Todos
  ligados no `ARCH.bat`, `rodar_tudo.py` (48 passos) e no botão "EXECUTAR TUDO" do app.
- **Documentos salvos:** `VARIAVEIS_POR_CONCURSO.xlsx` (variáveis + L(t) invisível),
  `RASTREIO_FORMULAS_RESULTADOS.xlsx` + `.md`, `REGRESSAO_SIMBOLICA_DOC.md`,
  `QUANTICO_HISTORICO.xlsx` + `QUANTICO_DOC.md`, e este relatório.
- **`rodar_tudo.py`** arrumado (timeout 30min/passo, flag `--retomar`), 48 passos.

---

## 7. Conclusão honesta

Cobrimos, com rigor, **todos** os caminhos que o Douglas, a outra IA e a física
propuseram — estatística clássica, variável latente, Kalman, reconciliação, condicional,
walk-forward exógeno, regressão simbólica (fórmulas fechadas), meta-regra de transição
e até modelo quântico (caminhada quântica). São 15 famílias de teste, mais de 40 módulos.

Todos convergem para o mesmo ponto, com número na mão: **dá para reproduzir 100% do
passado (interpolação sempre encaixa); o futuro é independente.** As duas "vitórias" que
davam esperança (dados_AI_pro e a fórmula de 13 camadas) eram gabarito. Os aparentes
sinais (grupo-36 z=1,98; quântico z=2,53) não sobreviveram à variação do parâmetro (ruído).

A Mega-Sena é **aleatória para previsão** — não por falta de método ou esforço, mas pela
natureza do processo (sorteio físico, independente, macroscópico/clássico).

O único valor real e mensurável é o **PAYOUT** (descoberta do acúmulo, z=+6,2): jogar o
perfil impopular quando o jackpot está grande = ganhar sozinho se sair. Esse está pronto:
**JOGO 1 `13 32 33 34 36 41` · JOGO 2 `14 35 37 38 39 42`.**

> Fim da investigação preditiva. O projeto entrega a verdade honesta e a única vantagem
> defensável. — ARCH-HYPOTHESIS, 2026-08.
