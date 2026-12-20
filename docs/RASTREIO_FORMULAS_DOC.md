# RASTREIO DE FORMULAS — Pipeline Triplo (documentado)

**Gerado por** `arch_modulo39_pipeline_triplo.py` · W=10, clusters=6, pool K=36 · 3010 concursos.

## O que este pipeline faz
Implementa "Clustering de Regressao Simbolica + Classificacao de Estado + Teste Cego
de Reaplicacao" em tres modos. O criterio de verdade (da propria proposta): pela
interpolacao (Lagrange) sempre existe formula que gera 100% do passado; so e LEI se
a variavel conhecida ANTES (X(t)) prever qual formula ativa (Meta-Regra G) E a formula
congelada acertar no futuro sem reajuste (Teste Cego).

## Como usar de novo
`python arch_modulo39_pipeline_triplo.py --W 10 --clusters 6 --K 36` (ou pelo ARCH.bat).
Resultados salvos em `RASTREIO_FORMULAS_RESULTADOS.xlsx` (aba RESUMO) e neste .md.

## Resultados

| Modo | Meta-Regra G (acc vs base) | Teste Cego (fecha6 vs acaso, z) | Veredito |
|---|---|---|---|
| 1 INVISIVEL | 24.3% vs 23.0% (+1.3pp) | 3.58% vs 3.89% (z=-0.55) | sem sinal (memoria/acaso) |
| 2 FORMULA 13cam | 41.7% vs 29.3% (+12.3pp) | 4.17% vs 3.89% (z=+0.49) | sem sinal (memoria/acaso) |
| 3 CRUZADO | 26.7% vs 20.0% (+6.7pp) | 3.83% vs 3.89% (z=-0.10) | sem sinal (memoria/acaso) |

**Cruzamento (concordancia dos agrupamentos invisivel x formula):** ARI = +0.291
(ha padrao cruzado).

## Interpretacao
- **Meta-Regra G**: se a acuracia nao supera o baseline, as variaveis conhecidas NAO
  preveem qual formula ativa -> a formula so e conhecida DEPOIS do sorteio (memoria).
- **Teste Cego**: se fecha6 nao supera o acaso do tamanho do pool (z<2), a formula
  congelada nao tem poder preditivo real fora da amostra.
- **ARI ~0**: os padroes do residuo invisivel e dos pesos da formula nao coincidem —
  nao ha um "padrao cruzado" que ligue os dois de forma estavel.

## ATENCAO — aparentes positivos que NAO sao sinal (armadilhas circulares)
Se o MODO 2 (formula) mostrar Meta-Regra G acima do baseline, CUIDADO: os pesos
w_base sao calculados pela propria mega-formula USANDO data/periodo como entrada.
Entao "a data preve o cluster de pesos" e CIRCULAR (a data ja esta dentro do peso) —
nao e estrutura da loteria. Da mesma forma, um ARI>0 entre invisivel e formula ocorre
porque AMBOS derivam do mesmo sorteio; nao e um padrao cruzado independente.

O JUIZ DECISIVO e o TESTE CEGO (reaplicacao congelada -> prever os numeros do futuro).
Se o Teste Cego der z<2 em todos os modos (mesmo com Meta-G alto no MODO 2), entao,
pelo criterio da propria proposta, a formula 'erra e exige reajuste' -> nao e padrao
replicavel, e sim representacao algebrica do passado. E o que aconteceu.
