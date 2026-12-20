# REGRESSAO SIMBOLICA — formulas com parametros (documentado)

**Gerado por** `arch_modulo40_regressao_simbolica.py` · 3010 concursos · gplearn 20 geracoes.

## O que faz
Busca uma FORMULA FECHADA f(entradas conhecidas) que gere o numero sorteado n_k, com
constantes reais (as 'variaveis invisiveis' de verdade). Respeita a ordem (n_k depende
de n_(k-1)). Valida OUT-OF-SAMPLE (treina 70%, testa 30%) e compara com um baseline.

## Formula achada (regressao simbolica)
```
n_k = add(add(add(add(add(mul(sin(X6), 56.604), cos(56.604)), cos(56.604)), cos(56.604)), sin(-55.018)), cos(56.604))
```
Entradas (TODAS conhecidas ANTES do sorteio): t(tempo norm.), sinM/cosM(mes),
dow(dia semana), prev_k(posicao k do sorteio anterior), prev2_k(2 sorteios atras),
pos(posicao). Nao usa n_(k-1) do MESMO sorteio (nao e conhecido antes; so daria a
ordenacao trivial n_k>n_(k-1) e enganaria o R2).

- Ajuste IN-SAMPLE:  R2 = +0.7309
- Ajuste OUT-SAMPLE: R2 = +0.7340 | MAE = 6.903
- Baseline (media da posicao): MAE = 6.890
- Ganho no futuro: -0.013 (NAO ajuda — so capturou a ordem (n_k cresce com k))

## Modelo inverso-distancia  w = a / d^alpha
Ajuste no gap ao concurso anterior: taxa(d) = 0.1313 / d^0.1455  (R2=+0.045)
- alpha = 0.1455. Se alpha ~ 0, a distancia ao sorteio anterior NAO altera a
  probabilidade da dezena sair -> nao ha lei de inverso-distancia explorável.

## Veredito honesto
A regressao simbolica SEMPRE encaixa o passado (R2 in-sample alto) — teorema da
interpolacao. So e LEI se bater o baseline no FUTURO. Aqui o ganho out-of-sample foi
-0.013: a formula so reproduziu a ordem crescente das posicoes, sem prever o valor real fora da amostra.
As constantes achadas sao as 'invisiveis' — mas elas descrevem o passado, nao geram
o futuro. Confirma, com regressao simbolica real, o mesmo veredito de todo o projeto.
