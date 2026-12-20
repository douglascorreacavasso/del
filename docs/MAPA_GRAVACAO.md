# MAPA DE GRAVAÇÃO — quem grava o quê e onde

> Regenerar este mapa depois de adicionar/mudar gravadores: `python gerar_mapa_gravacao.py`
> Última revisão manual: 2026-12-20

## Entrada (dados)

| Pasta real | Alias (junction) | Conteúdo |
|---|---|---|
| `pre_processados/dados_brutos/` | `dados_sena/` | `historico_mega_sena.xlsx` (3033 concursos), `CHUTES_MEGA_SENA.xlsx` principal |
| `pre_processados/dados_formulas/` | `Dados_mega_formulas/` | mega histórico completo, pesos da fórmula |
| `pre_processados/dados_processados/` | `dados_processados/` | `dados_final.pkl` (features dos geradores) |
| `pre_processados/dados_lua/` | `dados_lua/` | efemérides lunares |

## Saídas (Resultado/)

| Quem grava | Onde grava | O quê |
|---|---|---|
| App (botões 2–10) | `Resultado/` e subpastas próprias | relatórios `.md`, abas de análise |
| `mega_v1..v6.py`, `mega_v8.py`, `mega_v9.py`, `mega_otimizador_pool.py` | `Resultado/funis_compressao/` | `MEGA_V1_FABRICA` … `MEGA_V9_PERIODOS`, `MEGA_OTIMIZADOR_POOL` |
| `mega_lab.py` | `Resultado/laboratorio/` | `MEGA_LAB_RESULTADOS.xlsx` (+ `Resultado/lab_registro.json`) |
| `mega_representacoes.py` | `Resultado/representacoes/` | `MEGA_REPRESENTACOES.xlsx` (+ `representacoes_output.json`) |
| `mega_tecnicas_foco_montante.py` | `Resultado/tecnicas_montante/` | `TECNICAS_FOCO_MONTANTE.xlsx` |
| `consolidar_chutes.py` | `Resultado/paineis/` | `PAINEL_<ult>.xlsx/.xlsm` |
| `rodar_tudo.py` (LAB TOTAL) | `Resultado/EXECUCOES/EXECUCAO_<stamp>/` | logs `.txt` por módulo + **move** os `ARCH_MODULO*.xlsx` para lá + `00_RESUMO.txt` |

## Cortes INTENCIONAIS (não são erro)

- Walk-forward das estratégias começa no **concurso 1000** (`DESDE_PADRAO=1000`).
- `CHUTES_POR_TECNICA.xlsx` guarda só a janela recente (~120 concursos).

## Raiz do projeto

Só executáveis (`App da Mega.bat` + `App da Mega.lnk`), `verificar_cobertura.py`,
`verificar_deps.py`, `rodar_tudo.py` e os `arch_modulo*.py`/`mega_*.py` da série
ARCH (chamados por caminho da raiz pelo `rodar_tudo.py`).

## Atualizacao 2026-12-20 (raiz limpa)

| Quem grava | Onde | O quê |
|---|---|---|
| modulos ARCH (2-41) | `Resultado/arch_relatorios/` | `ARCH_MODULO*_RELATORIO/CHUTE`, `VARIAVEIS_POR_CONCURSO`, `QUANTICO_HISTORICO`, `RASTREIO_FORMULAS_RESULTADOS`, `regressao_modelo_detalhes` |
| consolidar/analise_periodo | `Resultado/arch_estado/` | `PLACAR_HISTORICO.csv`, `PERIODO_RANKING.csv` (estado acumulado - nunca apagar) |
| modulos 39/41 | `docs/` | `QUANTICO_DOC.md`, `RASTREIO_FORMULAS_DOC.md` |
| macro do painel | `docs/macro/PainelMega.bas` | codigo VBA de referencia |
| rodar_tudo | move de `raiz` + `arch_relatorios` | para a pasta da execucao |
