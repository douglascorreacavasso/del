# Ajuste: Análise de Período (anterior + próximo)

## O que mudou

1. **BUG CORRIGIDO** — o `consolidar_chutes.py` quebrava no final com
   `NameError: name 'votos' is not defined`. Causa: uma linha de código
   (`votos, quem = Counter(), defaultdict(list)`) tinha sido colada DENTRO de
   um comentário `#`, então nunca era executada. Agora está numa linha própria.

2. **analise_periodo.py REESCRITO** — o arquivo enviado estava corrompido
   (quebras de linha no meio dos comentários viraram código solto, dando
   `SyntaxError` na linha 46). Reescrito limpo e funcional.

3. **NOVO: comparação ANTERIOR vs PRÓXIMO** — a aba PERIODO agora mostra, lado
   a lado, de que período foi o último concurso sorteado e de que período será
   o próximo, com uma coluna "mesmo?" que destaca em dourado quando coincidem.

## Como usar

1. Rode o `CONSOLIDAR.bat` normalmente.
2. No console e na aba **PERIODO** do painel você verá:
   - **PERÍODO DO ANTERIOR**: mês, estação, dia, trimestre, quinzena, bimestre
     do último concurso.
   - **PERÍODO DO PRÓXIMO**: idem, calculado pela data em `PAINEL!C6`.
   - **COMPARAÇÃO**: quais períodos coincidem entre anterior e próximo.
   - **RANKING por período**: as técnicas que mais acertaram naquele mesmo
     período no histórico (mês, estação, etc.), com média, n e z-score.

## A data do próximo

O sistema estima automaticamente (última data + 3 dias, já que a Mega sorteia
ter/qui/sáb). Se quiser precisão, digite a data certa em **PAINEL!C6**
(formato dd/mm/aaaa) e rode o .bat de novo.

## Onde ele coleta os dados

- **datas dos concursos**: `historico_mega_sena.xlsx` (coluna "Data Sorteio").
  Se esse arquivo não tiver a coluna de data, a análise de período avisa e pula.
- **acertos por técnica**: `PLACAR_HISTORICO.csv` (o ledger que o consolidador
  já mantém).

## Aviso honesto (está no código e na aba)

A Mega é sorteio aleatório — período NÃO prevê resultado. Esta análise serve
para VOCÊ testar sua hipótese com seus próprios dados. Quando um período tem
menos de 15 concursos no histórico, a aba marca "amostra pequena — só
curiosidade", porque com poucos dados qualquer diferença é ruído.
