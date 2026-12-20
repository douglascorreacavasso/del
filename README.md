# APP DA MEGA — Mega-Sena Machine Learning

## Executável (único)

**Duplo clique em `App da Mega.lnk`** (ou `App da Mega.bat`):

- **Modo automático (padrão):** prepara dados e ambiente → abre o App e roda sozinho o botão **▶ EXECUTAR TUDO** (Cálculos → Processar → Treinar → IA → Debate → Relatórios → Mega Fórmula → MEGA ANALISE → LAB DINÂMICA → ARCH final) → fecha o App → roda o **pós-processamento** (ATUALIZAR DADOS → unificar → consolidar → funis V1–V9 → Mega Lab → Representações → Técnicas Montante → LABORATÓRIO TOTAL) **com cache** (saída mais recente que o histórico = pula) → **verificação final** gravada em `Resultado\SAUDE_ULTIMA.txt`.
- **Modo manual:** `App da Mega.bat manual` — só abre a tela para você clicar nos botões.

## Estrutura

```
App da Mega.bat / .lnk     ← executável único
verificar_cobertura.py     ← auditoria de cobertura das saídas (botão SAÚDE DO SISTEMA usa)
verificar_deps.py          ← instalador inteligente de dependências
rodar_tudo.py              ← LABORATÓRIO TOTAL (série ARCH)
arch_*.py / mega_*.py      ← módulos da série científica (chamados da raiz)
src/                       ← App principal (App_mega_sena_AI.py) + todos os módulos
pre_processados/           ← dados de entrada (dados_brutos, formulas, processados, lua)
Resultado/                 ← TODAS as saídas:
  funis_compressao/        ← MEGA_V1...V9, OTIMIZADOR_POOL
  laboratorio/             ← MEGA_LAB_RESULTADOS
  representacoes/          ← MEGA_REPRESENTACOES
  tecnicas_montante/       ← TECNICAS_FOCO_MONTANTE
  paineis/                 ← PAINEL_<concurso>
  EXECUCOES/               ← LAB TOTAL (logs + relatórios ARCH, uma pasta por execução)
docs/                      ← documentação (MAPA_GRAVACAO.md = quem grava o quê)
_backups/                  ← bats antigos + backups de código
```

## Estado (2026-12-20)

- Histórico: **3033 concursos (1 a 3033)**; próximo alvo via `src/alvo_atual.py`.
- Cortes **intencionais** (não são erro): walk-forward das estratégias começa no concurso **1000**; `CHUTES_POR_TECNICA` guarda só a janela recente (~120).
- Auditoria de cálculo: `verificar_cobertura.py` — nenhuma lacuna inesperada nas saídas.
- Benchmark honesto: **nenhuma técnica supera o aleatório com significância** (p<0.05). As únicas vantagens reais aplicadas: filtro anti-divisão (consecutivos/anti-consenso) e cobertura de zonas (vizinhança ±1).

## Botões da tela

Cálculos · Processar Dados · Treinar Modelo · Gerar Jogos (IA) · Debate entre IAs · Gerar Relatórios · Mega Fórmula · MEGA ANALISE · LAB DINÂMICA · ATUALIZAR DADOS · Animação · Laboratório Esotérico · **▶ EXECUTAR TUDO** · REFRESH (sem baixar) · **ABRIR RESULTADOS** · **SAÚDE DO SISTEMA** · barra de progresso do EXECUTAR TUDO · barra de status com o próximo concurso previsto.
