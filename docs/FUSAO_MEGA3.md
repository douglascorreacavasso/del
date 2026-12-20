# FUSAO MEGA3 — o que entrou nesta versao (V14)

## Correcoes
- rodar_tudo.py: bug de encoding que causava (a) mojibake em TODOS os .txt e
  (b) 5 crashes "NoneType + str" (byte 0x8D do "Í", 0x90 do "═"/"⭐" fora do
  cp1252). Uma linha (encoding="utf-8") resolve os dois. Runner agora grava
  o traceback no .txt mesmo quando um passo falha.

## Modulos novos
- arch_modulo20.py — RASTREADOR DE TRAJETORIA (a nuvem se move?). Achado:
  a "reversao -0.48" do M19 e ARTEFATO de diferenciar a serie (diff de ruido
  da -0.5). Confirmado contra sorteio aleatorio no mesmo pipeline.
- arch_modulo21.py — PROVA LIMPA DOS 2 OBJETIVOS. So metodos calculados das
  dezenas passadas (zero vazamento). Responde, sem contaminacao:
    * 3 e 4 acertos: taxa do acaso (o 8% de antes era coluna contaminada).
    * pool 12-18 fechando os 6: mesma taxa que pool aleatorio (sinergia=0).
    * pool <=30 com os 6 sempre dentro: nao existe; so 60 cobre 100%.
    * filtro 100%-safe (v8): corta o espaco sem perder sorteio.
    * payout consecutivos: a unica vantagem defensavel.

## Fusao do projeto grande (Machine_Learning_2)
Os scripts soltos (mega_v1..v9, mega_lab, mega_otimizador_pool, etc.) NAO foram
copiados crus: dependem da arvore grande (Resultado/EXCEL, CHUTES_POR_TECNICA)
e quebrariam soltos aqui. O que foi FUNDIDO foi o CONHECIMENTO deles:
- MAPA_COMPLETO_PROJETO.md (900+ hipoteses testadas) entra como referencia.
- v8 (filtros 100%-safe) -> virou o --safe do M21.
- v9 (forca por periodo) -> a logica de periodo ja vive no M13/M16.
- Leis do MAPA (cobertura ~ tamanho, sinergia=0) -> viraram os controles do M21.
- AUDITORIA_ARQUITETURAL.md entra como guia pra unificar a fonte da verdade.

## Verificacao com banco congelado (o seu ponto)
Banco congelado em 3034; chute do sistema para 3035 = 32 33 51 52 57 58.
Resultado real (23/07/2026) = 05 07 17 51 56 59 -> acertou 1 (o 51).
Nivel do acaso (esperado ~0.6). Mundo real ja esta no 3039.

## V15 - correcao de rumo (voce estava certo)
- Distincao registrada: previsao do banco CONGELADO nao e vazamento. O
  vazamento documentado na MEGA3 foi so o saida_tratada_COMPLETO.xlsx (1420
  colunas) lido historicamente - resolvido pela trava M19. Sao coisas
  diferentes; eu tinha misturado.
- Registro do teste LIMPO (Modulo 4 da MEGA3): melhor hipotese isolada
  P(>=2)=12.3% vs 10.5% do acaso (z=+1.77) - acima do acaso, abaixo de
  significancia. NAO era "puro acaso".
- Efeito de periodo (fato testado, MAPA 2.6): tecnica dominante repete no
  periodo 300 em 40% vs 1.6% (z=+9.72); clusters diferentes +42%.
- arch_modulo22.py (EMPILHADOR POR REGIME): explora o efeito de periodo -
  usa o metodo campeao DO REGIME atual em vez de formula fixa, walk-forward.
  Com os 7 metodos internos limpos o ganho ainda nao separa do ruido; o
  proximo passo de maior potencial e plugar as 63 tecnicas externas fortes
  (CHUTES_POR_TECNICA.xlsx) neste harness de regime.

## V16 - analise do run real + o caminho certo testado a fundo
Run EXECUCAO_20260805: 31/31 passos OK, zero mojibake, zero crash (a
correcao pegou 100% no banco real). O que os dados reais mostraram:
- 3-4 acertos LIMPO (M21/M23): na taxa do acaso. quentes50 >=3=1.43%
  (teo 1.03%), momentum >=4=0.165% (teo 0.044%) - levemente acima, nada
  significativo isolado.
- O 8.3% de quadra AINDA aparece nos modulos antigos porque leem o
  COMPLETO contaminado. arch_modulo23.py --cacar acha a coluna vazada.
- O lead do M20 (traj cobre 20.5% vs rand 16.5%) NAO sobrevive contra o
  teorico exato + Bonferroni (M23 --pool): o baseline aleatorio e que
  ficou abaixo do teorico. Cobertura = tamanho do pool, sinergia=0.
- Inconsistencia: M20 le o COMPLETO (3034), M21/M22/M23 leem o limpo
  (3032). Apontar todos pro limpo depois de rodar o --cacar.

## arch_modulo23.py (CACA AO VIES + CONTAMINACAO)
--cacar varre o COMPLETO e aponta a coluna com a dezena sorteada.
--vies testa se a frequencia das dezenas persiste (vies de bola real).
--pool re-testa o lead (FREQ e TRAJ) contra o hipergeometrico + Bonferroni.
--melhor monta pool + par consecutivo (payout) pro proximo concurso.
