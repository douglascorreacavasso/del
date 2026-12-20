# MODELO QUANTICO — caminhada quantica (documentado)

**Gerado por** `arch_modulo41_quantico.py` · 3042 concursos · T=30 passos.

## O que e
Caminhada quantica discreta (discrete-time quantum walk) em ciclo de 60 nós, com
amplitudes COMPLEXAS, moeda de Hadamard e interferencia (regra de Born). Inicializa
no sorteio anterior. E genuinamente quantico-inspirado (nao-classico) — a interferencia
cria um padrao diferente de um passeio aleatorio classico.

## Validacao (walk-forward out-of-sample, 2992 concursos) — ROBUSTEZ por T
Um unico T pode dar z>2 por acaso (multiplas comparacoes). So vale se sobrevive a variar T:

| T | media 6-chutes | z6 | pool36 fecha6 | z36 |
|---|---|---|---|---|
| 5 | 0.581 | -1.52 | 4.14% | +0.72 |
| 10 | 0.585 | -1.16 | 3.71% | -0.51 |
| 20 | 0.609 | +0.70 | 3.74% | -0.42 |
| 30 | 0.633 | +2.53 | 4.31% | +1.19 |
| 50 | 0.590 | -0.78 | 3.34% | -1.55 |
| 100 | 0.596 | -0.29 | 4.18% | +0.81 |

- z6 mediano entre os T: **-0.54** | fracao dos T com z>2: **17%**
- Veredito: **RUIDO — o z oscila com T; um T isolado dar z>2 e esperado por acaso, como em todos os outros metodos**

## Previsao quantica para o concurso 3043
- 6 mais provaveis: **13 22 33 42 50 55**
- pool-36: 01 02 10 11 13 14 15 17 20 21 22 23 25 28 30 31 32 33 35 37 39 40 41 42 45 47 48 49 50 52 53 54 55 57 58 60

## Por que quantico nao ajuda (fisica)
1. Escala: bolas de loteria sao macroscopicas — a decoerencia as torna 100% classicas.
   Nao ha efeito quantico mensuravel num globo de sorteio.
2. Quantico e MAIS aleatorio: a mecanica quantica da distribuicoes, nao previsoes;
   geradores de aleatorio VERDADEIRO usam decaimento quantico por ser imprevisivel.
3. Ajustar math quantica a dados aleatorios = a mesma interpolacao dos outros metodos:
   encaixa o passado, erra o futuro. O walk-forward acima confirma (z~0).

Resultado historico salvo em QUANTICO_HISTORICO.xlsx (aba HISTORICO_QUANTICO) e a
previsao do proximo em PREVISAO_PROXIMO.
