# ARCH-HYPOTHESIS — RESUMO COMPLETO E ROTEIRO FUTURO

Documento-mapa do projeto. Guarde e traga na próxima sessão.

---

## PARTE 1 — TUDO QUE O SISTEMA JÁ FAZ (14 módulos)

### Preparação
- **Unificador COMPLETO**: junta todos os Excel preservando as 573+
  colunas de features em 24-42 abas (antes jogava fora, gerava 163KB;
  agora 6-15 MB com tudo).

### Busca de hipóteses (M1-M3)
- Gerador automático: primitiva × transformação × agregador (352 mil combos)
- 12 provas de refutação (controle aleatório, p-value, bootstrap,
  walk-forward, leave-one-out, permutação, etc.)
- Blindagem numérica (remove kurtose/overflow), debate, auditoria

### Acerto real e combinação (M4, M6, M7)
- Hipóteses que geram 6 dezenas, medidas por acerto real (>=2, >=3)
- Combinação de hipóteses (grupos que cobrem os 6)
- Menor pool por cobertura, foco 2-3 (brecha de ganhadores), 5-de-6

### Verificação anti-ilusão (M5)
- Cross temporal (k-fold), rastreio de vazamento, vínculo de períodos,
  permutação de rótulos, comparação múltipla (Bonferroni)

### Mega-motor dinâmico (M8)
- Pool dinâmico de 30 que muda a cada concurso
- 11 variáveis ocultas cruzadas (1980 sinalizadores)

### Correlações, prova, chute (M9-M10)
- Correlações defasadas com permutação, prova real, chute futuro
- Posições travadas (sua ideia), gerador de features, regimes

### Informação e leis (M11-M13)
- Detector de famílias, motor de informação incremental
- Laboratório de resíduos, mapa de erros, meta-refutador
- Descoberta de leis, invariantes multi-escala
- Motor de compressão (LZMA/BZ2/ZLIB), fatores latentes (PCA),
  causalidade (Granger), medidor de informação nova
- **Mapa de Evidência** (escala de 5 níveis: ARTEFATO / REFUTADO /
  INCONCLUSIVO / SUGESTIVO / ROBUSTO)

### Validações ousadas (M14 — novo)
- Pool híbrido, ensemble multi-janela, pool por regime,
  otimização gananciosa, validação total

### Automação
- **[S] EXECUTAR LABORATÓRIO TOTAL**: roda tudo em sequência e
  ARQUIVA cada relatório numa pasta EXECUCAO_<data> (17 arquivos)

---

## PARTE 2 — O QUE FOI DESCOBERTO (mapa de evidência)

### FALSO (encerrado — bug ou refutado)
- 6 "sobreviventes" = bug de kurtose/overflow
- consecutivos lag1 +0.336 = erro de normalização
- resíduo com estrutura = vazamento do convolve
- frequencia[alto] z=+5.97 = in-sample (walk-forward dá +0.90)
- pool dinâmico 2.20% = dentro do máx entre 1980 testes
- pool por regime 1.98% = some na permutação (p=0.12)
- pool guloso = overfitting (treino 3.0%, teste 1.4%)

### EM ABERTO (inconclusivo/sugestivo — vale investigar)
- Prêmio acumulado: primos z=+1.83, pares z=−1.71 (no limite)
- Compressão LZMA z=−2.16 (no limite; testar mais algoritmos)
- Consecutivos = ~20% menos ganhadores (z=+2.44, brecha de aposta)

### ROBUSTO mas trivial
- Invariantes aritméticas (pares×primos, amplitude×desvio) — reais
  em toda escala, mas são relações matemáticas por construção, não
  preditivas

### Verdades matemáticas confirmadas
- Cobertura de pool = soma linear; teto fixo (30→1.2%, 55→60%, 59→92%)
- Hipótese da montanha: features viram ~4-10 dimensões reais (SVD/PCA)
- Mega se comporta como processo aleatório em tudo que foi medido

---

## PARTE 3 — O QUE PODEMOS FAZER NA PRÓXIMA (ideias ainda não feitas)

### Que NÃO existe aqui nem no programa da Mega executado antes
1. **Autoencoder neural** para fatores latentes não-lineares nas 573
   features (o PCA só pega lineares). Precisa TensorFlow/PyTorch no PC.
2. **Causalidade avançada** (PCMCI, NOTEARS, LiNGAM) entre as 573
   features — só fizemos Granger simples.
3. **Mapa UMAP/t-SNE** do espaço de hipóteses — visualizar as "ilhas"
   de hipóteses (gravitacional, geométrica, temporal). Mesmo sem
   nenhuma passar, o mapa é informação.
4. **Física inversa**: simular modelos físicos (massa, atrito,
   elasticidade) e ver qual gera distribuição igual à histórica.
5. **Compressão neural / PPM / PAQ**: além de LZMA, algoritmos que
   capturam estrutura de ordem superior.
6. **Active Learning**: o sistema decide sozinho qual hipótese testar
   a seguir para maximizar informação (em vez de testar tudo).
7. **Cruzar as 573 features avançadas entre si** (X_Gravidade,
   X_EspiralDourada, TDA topológica) — nunca foram cruzadas pelo ARCH,
   só as dezenas cruas. TERRITÓRIO NOVO REAL.

### Prioridade recomendada
1. Cruzar as 573 features do COMPLETO entre si (dado novo de verdade)
2. Autoencoder para latentes não-lineares
3. Mapa UMAP do espaço de hipóteses

### O aviso honesto que vale repetir
Mais escala (1 bi de hipóteses, 100 mil features) sobre as MESMAS
variáveis = reorganizar informação, não criar. O ganho real, se
existir, vem de:
- informação NOVA (features externas: clima, data, lua, o que for)
- ou de aceitar que o valor está na APOSTA inteligente (consecutivos
  = menos ganhadores), não na previsão.

Todo achado novo passa pela escala de evidência. "Inconclusivo" não
é "falso" — é "precisa de mais dados ou mais ângulos".
