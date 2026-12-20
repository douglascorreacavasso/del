# [ATUALIZADO 2026-12-20] Estado real do projeto (leia primeiro)

- Executavel unico: App da Mega.bat (na raiz). Modo automatico padrao: roda o botao EXECUTAR TUDO do App sozinho e, ao fechar o App, o pos-processamento continua. Modo manual: App da Mega.bat manual
- Historico: 3033 concursos (1 a 3033). O numero 2929 citado abaixo esta desatualizado.
- Saidas organizadas: Resultado/funis_compressao/, Resultado/laboratorio/, Resultado/representacoes/, Resultado/tecnicas_montante/, Resultado/paineis/, Resultado/EXECUCOES/ (LAB TOTAL; move os ARCH_*.xlsx para la).
- Cortes INTENCIONAIS (nao sao erro): walk-forward comeca no concurso 1000; CHUTES_POR_TECNICA guarda so a janela recente (~120).
- Auditoria: verificar_cobertura.py (raiz) confere a cobertura de todas as saidas. App tem botao SAUDE DO SISTEMA.
- Fonte unica do concurso alvo: src/alvo_atual.py (ultimo_concurso() / proximo_concurso()).
- Mapa de gravacao: docs/MAPA_GRAVACAO.md (gerar com python gerar_mapa_gravacao.py).

---

# CONTEXTO PARA OUTRA IA — Projeto Mega-Sena (ARCH-HYPOTHESIS)

> Handoff escrito por outra IA. Objetivo: você continuar de onde paramos,
> com atenção aos detalhes que talvez tenham passado. Leia inteiro antes
> de mexer. O dono do projeto é o Doug — português informal, quer
> honestidade brutal, entrega de arquivos completos, e detesta
> overclaim ("passou no teste" só com output real na mão).

---

## 1. O QUE É

Sistema modular em Python que testa, de forma científica e walk-forward,
se a Mega-Sena tem QUALQUER estrutura previsível. Base: ~3032-3034
concursos reais (1996-2026). Entrega: `ARCH-HYPOTHESIS.zip` com módulos
`arch_moduloNN.py`, menu `ARCH.bat`, e pipeline `rodar_tudo.py` que roda
tudo e arquiva cada passo em `EXECUCAO_<data>/NN_nome.txt`.

Existe um projeto-mãe maior (`Machine_Learning_2`, ~203 scripts) resumido
em `MAPA_COMPLETO_PROJETO.md` e `AUDITORIA_ARQUITETURAL.md` — LEIA os dois.
900+ hipóteses já testadas lá. Este ARCH é o subsistema limpo/científico.

## 2. DADOS (crítico)

- Fonte LIMPA e única: `dados_sena/saida_tratada.xlsx`, aba
  `MegasenaEpreCal`. Coluna 0 = concurso, coluna 2 = "Números Sorteados"
  (texto "08, 12, 23, ..."). Os módulos só usam essas 2 colunas.
- `dados_sena/saida_tratada_COMPLETO.xlsx` (1420 colunas) está
  CONTAMINADO: alguma coluna contém a dezena do próprio sorteio lida como
  "passado", o que gera 8.3% de quadra (194x o teórico) = VAZAMENTO, não
  previsão. NÃO use o COMPLETO para métricas. Todos os módulos já foram
  apontados para o arquivo limpo. `arch_modulo23.py --cacar` varre o
  COMPLETO e aponta a coluna vazada — rode e apague só essa coluna do
  COMPLETO (o Excel COMPLETO é descartável; o original NÃO se apaga).
- Banco CONGELADO: não é atualizado. O último concurso é ~3034; o sistema
  chuta o próximo (~3035). Como está congelado, o chute do próximo é
  previsão REAL (não há vazamento possível). Para conferir acertos do
  futuro, busque o resultado real na web (ex.: 3035 real = 05 07 17 51 56
  59; o chute por frequência foi 32 33 51 52 57 58 -> acertou 1 = acaso).

## 3. VEREDITO ATUAL (honesto)

Em ~30 famílias matemáticas independentes (estatística, informação,
grafos, topologia, espectral, astrológica, otimização, trajetória,
regime), tudo converge: **a Mega se comporta como processo aleatório em
toda medida preditiva testada.** Detalhes e artefatos no MAPA (parte 4 e
5). O que resistiu à verificação:
  - Consecutivos => ~20% menos ganhadores (z=+2.44). Vantagem de PAYOUT,
    não de previsão. É a única defensável.
  - Técnicas de clusters diferentes cobrem +42% (regra p/ montar grupos).
  - Dominância de técnica por período: z=+9.72 (40% vs 1.6%), MAS ganho
    prático ~+0.001 acerto/concurso. Era sobre as 63 técnicas externas
    (CHUTES_POR_TECNICA.xlsx), não sobre os métodos internos simples.
  - Otimização de pool: ganho +0.053 sobre pool base, mas 4% dos pools
    aleatórios empatam.

Lei dura de cobertura: cobre-se em função do TAMANHO do pool, não da
estratégia. Sinergia entre métodos = ZERO (cobertura é aditiva). Só um
pool de 60 cobre 100% (todos os 60 já saíram).

## 4. MÓDULOS (o que cada um faz)

M1-M17: bateria científica (famílias, resíduos, leis, invariantes,
compressão, latentes, causalidade, correlações, prova real, cobertura,
comparação múltipla, mapa de evidência, features avançadas, poder
preditivo RF [AUC 0.5006 = acaso], livro de vitórias, campeão de método,
métodos agressivos). M18: campeões + complementar. M19: geometria
elíptica + TRAVA DE SANIDADE (detecta bom-demais = artefato).

Módulos novos (desta fase), todos walk-forward + baseline correto:
  - M20 trajetoria: a nuvem de sorteados se move? Achado: a "reversão
    -0.48" é ARTEFATO de diferenciar série (diff de ruído dá -0.5).
  - M21 prova_limpa: testa os 2 objetivos do Doug SEM contaminação.
    3-4 acertos = taxa do acaso; pool 12-18 fecha 6 = taxa aleatória.
  - M22 regime: usa o método campeão DO REGIME atual. Não bateu o fixo
    com métodos internos (falta plugar as 63 externas).
  - M23 caça: --cacar acha a coluna vazada; --vies testa viés de bola
    (freq persiste entre metades?); --pool re-testa FREQ e TRAJ contra
    hipergeométrico + Bonferroni (o lead do M20 NÃO sobrevive).
  - M24 formulas_novas: 3 rastreios inéditos (contágio de vizinhança,
    ritmo próprio, afinidade de rede/co-ocorrência) no crivo Bonferroni.

## 5. ARMADILHAS (não repita — já custaram caro)

1. `np.gradient` / derivadas centrais vazam o futuro (usam i+1).
2. Baseline aleatório barulhento engana: use SEMPRE o hipergeométrico
   EXATO como baseline de cobertura, não uma amostra aleatória (ela
   flutua abaixo do teórico e cria "lead" falso — foi o que aconteceu
   com o M20).
3. Autocorrelação de série diferenciada é -0.5 por matemática (MA(1)),
   não por sinal.
4. In-sample != previsão. Muitas variáveis = memorização de ruído.
5. Comparações múltiplas: em N testes, ~N*0.05 "vencem" por acaso.
   Corrija por Bonferroni/Benjamini-Hochberg SEMPRE.
6. COMPLETO contamina qualquer métrica de acerto.

## 6. ONDE VOCÊ PODE ACHAR ALGO QUE EU NÃO VI (leads abertos)

Prioridade para investigação nova, honesta:
  a. **Plugar as 63 técnicas externas** (CHUTES_POR_TECNICA.xlsx) no
     harness de regime do M22. O efeito de período (z=+9.72) vive lá,
     não nos 7 métodos internos. É o lead com mais potencial não-testado
     aqui dentro. Precisa do arquivo.
  b. **Afinidade de rede (M24)** deu z3=+1.8 em K=18 no sintético (não
     passou, mas foi o que mais inclinou). Vale rodar no real e, se
     inclinar, testar variações (lift real vs esperado, não contagem
     bruta; janela recente vs total).
  c. **Viés de bola físico** (M23 --vies): se a freq das dezenas
     persistir entre 1a e 2a metade no dado REAL (z>2.5), há viés
     mecânico explorável para COBERTURA. Testar também por LOTE de bolas
     (a Caixa troca o jogo de esferas periodicamente — se houver metadado
     de qual jogo/lote, dá pra segmentar).
  d. **Outras loterias como controle** (Quina/Lotofácil): rodar as mesmas
     hipóteses. Se algo "funciona" só na Mega, é ruído da Mega.
  e. **Bateria formal NIST/Diehard** no fluxo de dezenas — teste de
     aleatoriedade que o projeto nunca fez formalmente.
  f. **Estrutura de PAYOUT** (não previsão): otimizar a construção do
     jogo para maximizar prêmio-se-ganhar (consecutivos, evitar padrões
     populares tipo múltiplos de 5, datas 1-31). Aqui há valor REAL e
     pouco explorado.

O que JÁ foi exaustivamente refutado (não gaste tempo): períodos (82
definições), memória (HMM/Hurst/FFT/entropia/Markov), astrologia,
campo gravitacional, quântico, anti-primo, inversão/sombra, e toda a
lista da parte 2 do MAPA. Leia antes de propor.

## 7. REGRAS DE OURO DO DONO

- Nunca uma fórmula fixa pra tudo: a Mega trabalha por regimes.
- Entregue arquivo completo, não trecho.
- Não declare "passou" sem output real. Rode e mostre.
- Honestidade brutal > agradar. Se é acaso, diga que é acaso.
- Encoding: os módulos emitem UTF-8; quem captura (runner) DEVE usar
  `encoding="utf-8"` senão o Windows cp1252 gera mojibake e quebra em
  caracteres como Í/═/⭐ (bytes 0x8D/0x90 indefinidos no cp1252).
