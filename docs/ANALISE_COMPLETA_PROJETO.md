# ANÁLISE COMPLETA DO PROJETO MEGA-SENA / ARCH-HYPOTHESIS

Documento gerado para responder às 3 perguntas e às dúvidas sobre o
espaço de busca. Guarde este arquivo — é o mapa de tudo.

---

## 1º — TUDO QUE FOI TENTADO ATÉ AGORA

### Fase manual (950+ hipóteses, sessões anteriores)
- **Memória**: HMM, Hurst, FFT, compressibilidade LZMA, entropia local,
  sobrevivência de dezenas, hazard, autocorrelação, Markov 2ª ordem
- **Período**: blocos, janelas, EMA, calendário, ciclos, change-point,
  400 híbridos adaptativos
- **Ideias exóticas**: anti-primo, inversão/sombra, dependência
  número→número (3600 pares), astrologia (7140 combos), DNA
  astrológico+financeiro, campo gravitacional, Elo, momento de quebra,
  Mahalanobis
- **Métodos avançados**: SSA, DMD, wavelet, Matrix Pencil, scan
  estatístico, Ripley, Moran, Geary, join count, Jensen-Shannon,
  Wasserstein, Fisher, Rényi, Tsallis, hipergrafo, k-core, temporal
  motifs, Louvain, PageRank, sequential mining, transfer entropy
- **Representações**: gaps, modular (mod 7/11/13), Takens, simetria por
  permutação, SVD residual, informação negativa, campo potencial,
  conservação, Kolmogorov

### Fase automática (ARCH-HYPOTHESIS, 9 módulos)
- **M1-M3**: gerador automático de hipóteses (primitiva × transformação
  × agregador), 12 provas de refutação, debate, espaço de 352 mil
- **M4**: acerto real, combinação de hipóteses, prêmio acumulado
- **M5**: verificação cruzada (cross temporal, vazamento, permutação,
  comparação múltipla)
- **M6**: combinação real, cruzamento com 63 técnicas, complementaridade
- **M7**: menor pool por cobertura, foco 2-3, explorador 5-de-6
- **M8**: pool DINÂMICO, 11 variáveis ocultas cruzadas (1980 sinalizadores)
- **M9**: correlações defasadas, prova real, chute futuro

### Total testado
Mais de **15.000 hipóteses/sinalizadores** por vias matemáticas
independentes.

---

## 2º — O QUE FOI DESCOBERTO

### Verdades matemáticas provadas (sólidas)
1. **Cobertura de pool é soma linear** → maximizar = escolher os K mais
   frequentes. Não há "família mágica" de pools na cobertura média.
2. **Pool fixo tem teto matemático**: 30→1,2%, 50→30%, 55→60%, 59→92%.
   Frequência = aleatório = teórico. Não dá pra cobrir mais com menos.
3. **Hipótese da montanha**: as 44 técnicas ocupam só 10 dimensões
   independentes (SVD). Convergem por REDUNDÂNCIA, não por sinal oculto.
   Isso explica por que "fórmulas opostas dão números parecidos".
4. **Redundância medida 2x**: SVD (10 dim) + sincronia de acertos
   (z=−6,74, técnicas acertam JUNTAS).

### A única vantagem REAL encontrada
- **Jogos com consecutivos têm ~20% menos ganhadores** (z=+2,44).
  Mesma chance de ganhar, menos gente dividindo. É brecha de APOSTA,
  não de previsão.

### O que NÃO foi encontrado (testado exaustivamente)
- Nenhum preditor de dezenas acima do acaso que sobreviva à verificação
- Nenhuma correlação temporal acima do controle
- Nenhum atrator caótico de baixa dimensão (Takens: 2,419 vs 2,395 ruído)
- Prêmio acumulado: primos (z=+1,83) e pares (z=−1,71) no limite, não
  confirmado
- Pool dinâmico do M8: melhor deu 2,20% — mas veja a explicação abaixo

---

## 3º — SUAS DÚVIDAS SOBRE O ESPAÇO DE BUSCA (respostas)

### "Por que só 31 mil e não 50 milhões × 31 mil?"
O ARCH testou o espaço de GENES (primitiva × transformação × agregador),
que tem ~352 mil combinações no M3. Ele não testou "50 milhões × 31 mil"
porque isso seria testar cada COMBINAÇÃO DE DEZENAS (50 milhões de jogos)
× cada hipótese — o que é desnecessário: a hipótese já ranqueia as 60
dezenas de uma vez, não precisa testar jogo por jogo.

**O espaço de jogos (50 milhões) é diferente do espaço de hipóteses.**
Testar uma hipótese já cobre implicitamente como ela ordena todos os
50 milhões de jogos. Por isso é rápido: não precisa enumerar os jogos.

### "Como calcula tão rápido?"
Porque cada hipótese é uma FÓRMULA, não uma busca. Ela recebe o histórico
e devolve um número — operação de milissegundos. Testar 31 mil fórmulas
× 3000 concursos é rápido para um PC. O que seria lento é enumerar os
50 milhões de jogos possíveis — e isso não é necessário.

### "50 milhões de possibilidades e 50 chutes perto do certo, como não
tem padrão?"
Aqui está o ponto crucial: **"perto do certo" é o esperado do acaso.**
Com 60 dezenas e 6 sorteadas, qualquer chute tem em média ~0,6 acerto.
Ter "vários chutes perto" (2-3 acertos) acontece o tempo todo por acaso
— é o que a matemática prevê. Não é sinal de padrão; é a distribuição
normal de acertos num sorteio uniforme.

### O pool dinâmico do M8 e o 2,20%
O melhor sinalizador dinâmico cobriu 2,20% (vs 1,2% fixo). PARECE melhora,
MAS: foram testados 1980 sinalizadores. O máximo esperado por acaso entre
1980 testes é ~3,54%. Então 2,20% está DENTRO do que o acaso produz
quando você testa muitos. É o efeito de "jogar 1980 moedas e achar uma
com mais caras" — não significa que a moeda seja viciada.

**Para o 2,20% ser real, ele teria que sobreviver à verificação M5**
(cross temporal + permutação + Bonferroni). Rode isso antes de confiar.

---

## O QUE AINDA PODEMOS FAZER (ideias novas, testáveis)

1. **Usar as 573 colunas de features agora preservadas** — o unificador
   novo mantém DATASET2 (85 cols), TDA topológica, famílias geométricas,
   etc. O ARCH pode testar hipóteses sobre ESSAS variáveis, não só sobre
   as dezenas cruas. Território totalmente novo.

2. **Pool dinâmico verificado** — rodar o M8 e passar os melhores pela
   verificação M5. Se algum sobreviver, é a primeira evidência real.

3. **Foco 100% em aposta inteligente** — não em prever, mas em maximizar
   retorno: consecutivos (menos ganhadores) + desdobramento de 5-de-6.

4. **Cruzar as features avançadas entre si** — as 122 colunas do
   dados_AI_pro (X_Gravidade, X_EspiralDourada...) nunca foram cruzadas
   entre si pelo ARCH. Agora que estão no COMPLETO, podem ser.

---

## CONCLUSÃO HONESTA

Depois de 15 mil testes por vias independentes, a Mega-Sena se comporta
como processo aleatório em tudo que foi medido. As "descobertas" que
apareceram eram bugs numéricos (kurtose/overflow) ou artefatos de
comparação múltipla, todas pegas pela verificação.

O valor real do projeto está:
- Nas FERRAMENTAS (otimizador, laboratório, verificador anti-ilusão)
- Na BRECHA DE APOSTA (consecutivos = menos ganhadores)
- No MÉTODO CIENTÍFICO automatizado que separa sinal de ruído

O ARCH funciona — ele só está dizendo a verdade: não há padrão
previsível. Isso é uma descoberta científica válida, mesmo não sendo
a que a gente queria.
