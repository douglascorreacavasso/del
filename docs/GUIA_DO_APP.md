# GUIA DO APP DA MEGA — para entender de cima a baixo (linguagem simples)

## 1. Como liga o sistema

1. Duplo clique em **`App da Mega.lnk`** (ícone de bola verde com o número 6).
2. Ele prepara tudo sozinho: pastas de dados, Python, bibliotecas (só na primeira vez).
3. Abre a tela do programa e **roda sozinho** o botão verde **▶ EXECUTAR TUDO** —
   a esteira completa: Cálculos → Processar Dados → Treinar Modelo → Gerar Jogos (IA) →
   Debate entre IAs → Gerar Relatórios → Mega Fórmula → MEGA ANALISE → LAB DINÂMICA →
   ARCH final.
4. Quando a esteira acaba, o App **fecha sozinho** e começa o **pós-processamento**:
   - baixa resultados novos da internet (ATUALIZAR DADOS);
   - cruza e unifica as bases;
   - roda os funis V1–V9, o laboratório científico, as representações, as técnicas de montante;
   - confere os chutes contra o resultado real, aplica o filtro anti-consenso e monta a carteira;
   - roda o LABORATÓRIO TOTAL (série ARCH completa);
   - grava o placar das execuções e a **verificação de saúde** em `Resultado\SAUDE_ULTIMA.txt`.
5. No fim aparece o placar: quantas etapas deram erro. A janela espera você apertar uma tecla.

> Só quer abrir a tela e clicar nos botões você mesmo? Use `App da Mega.bat manual`.

## 2. Os botões da tela, um por um

| Botão | O que faz, em palavras simples |
|---|---|
| Iniciar Coleta / Baixar Concurso(s) | Busca na internet os resultados da Mega-Sena e guarda no histórico |
| Cálculos | Faz os cálculos de base (lua, tendências, "SuperCálculos") concurso a concurso |
| Processar Dados | Transforma o histórico bruto em tabelas prontas para análise e IA |
| Treinar Modelo | Treina os modelos de IA (Random Forest, Gradient Boosting, LSTM) |
| Gerar Jogos (IA) | Gera palpites usando memória e combinação dos modelos |
| Debate entre IAs | Coloca os modelos para "votar" e escolhe os números por consenso |
| Gerar Relatórios | Monta relatórios e gráficos do desempenho |
| Mega Fórmula | A esteira da fórmula: pesos, combinações, 5 polos, vizinhança ±1, âncora astronômica |
| MEGA ANALISE | Cruza arrecadação/prêmio/cidades com as estratégias + caos |
| LAB DINÂMICA | 16 módulos científicos que testam se existe QUALQUER padrão (com júri estatístico) |
| ATUALIZAR DADOS | Baixa só os sorteios novos de várias fontes, sem duplicar |
| ▶ EXECUTAR TUDO | Roda todos os botões acima em sequência, esperando cada um |
| REFRESH (sem baixar) | Re-roda tudo sem baixar nada (para testar ajustes) |
| ABRIR RESULTADOS | Abre a pasta `Resultado\` no Explorer |
| SAÚDE DO SISTEMA | Confere se todas as saídas existem e cobrem todos os concursos; mostra o diagnóstico na tela |

## 3. Onde fica cada coisa

- **`Resultado\funis_compressao\`** — os Excel dos funis (V1 Fábrica → V9 Períodos).
- **`Resultado\laboratorio\`** — resultados do Mega Lab (testes estatísticos).
- **`Resultado\representacoes\`** — as 15 representações alternativas.
- **`Resultado\tecnicas_montante\`** — técnicas focadas no prêmio acumulado.
- **`Resultado\paineis\`** — o painel Excel para acompanhar (com macro).
- **`Resultado\EXECUCOES\`** — cada rodada do LABORATÓRIO TOTAL, com logs e relatórios.
- **`Resultado\SAUDE_ULTIMA.txt`** — a última verificação de saúde.
- **`Resultado\conferencia\`** — taxa real de acerto de cada técnica contra o sorteio real.
- **`Resultado\carteira\`** — a carteira final de jogos para o próximo concurso.
- **`docs\`** — documentação (este guia, mapa de gravação, contexto para IA).

## 4. A lógica interna (honestamente)

O projeto **provou** de 16 formas diferentes que a Mega-Sena se comporta como aleatória —
nenhuma técnica supera o acaso com significância estatística. Então o sistema faz três coisas
que **são** defensáveis:

1. **Cobre zonas, não pontos** — a vizinhança ±1 dos últimos sorteios cobre as regiões onde
   os números caem (1.8 dos 6 reais costumam ter um vizinho no palpite).
2. **Aumenta o prêmio, não a chance** — o filtro anti-consenso evita jogos populares
   (consecutivos, tudo-data, concentrados): se você ganhar, divide com menos gente
   (consecutivos têm ~20% menos ganhadores).
3. **Aprende com honestidade** — cada execução confere os chutes antigos, atualiza o ranking
   das técnicas e dorme as que ficam abaixo do acaso (evita a ilusão de "melhora" que era
   overfitting).

## 5. Regras da casa (para não estragar nada)

- **Recalcular substitui, nunca duplica** — se uma saída é mais nova que o histórico, o
  executável pula a etapa (cache); se precisar refazer tudo, o arquivo antigo é substituído.
- **A base de dados nunca é apagada** — histórico, dados da lua (até 2050) e backups ficam intactos.
- **Cortes intencionais não são erro** — algumas técnicas começam no concurso 1000 (precisam
  de janela fixa); o padrão geral é pular só os 50 primeiros (`src\padrao_walkforward.py`).
- **Raiz limpa** — só o executável e `verificar_cobertura.py`; todo o código mora em `src\`.
- Se algo estragar: o histórico de versões (git) permite voltar atrás.
