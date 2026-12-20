# AUDITORIA ARQUITETURAL — Machine_Learning_2

> Gerada automaticamente. 203 scripts Python, 56 arquivos Excel.

## 1. O diagnóstico em uma frase

O efeito dominó **não é bug de atualização — é arquitetura**. O corretor
consertou só 16 de 249 abas porque a maioria dos arquivos depende de mods
que não têm gatilho automático. Há **uma fonte da verdade difusa**, cópias
do mesmo Excel em 4 pastas, e um Excel escrito por 12 scripts diferentes.

## 2. Os arquivos mais acoplados (mais frágeis)

Quanto mais scripts dependem de um arquivo, mais frágil ele é:

| Arquivo | Nº de scripts que o citam |
|---|---|
| historico_mega_sena.xlsx | 57 |
| CHUTES_MEGA_SENA.xlsx | 52 |
| dados_final.pkl | 34 |
| saida_tratada.xlsx | 15 |
| CHUTES_POR_TECNICA.xlsx | 14 |
| mega_historico_completo.xlsx | 13 |
| megasena_externo_unificado.csv | 10 |
| TESTES_AGRUPAMENTO.xlsx | 8 |
| megasena_externo_unificado.pkl | 8 |
| mega_formulas.xlsx | 7 |

## 3. Escrita concorrente — a raiz do dominó

Estes arquivos são escritos por VÁRIOS scripts. Se um não roda, suas abas congelam:

- **historico_mega_sena.xlsx** — escrito por 48 scripts: App_mega_sena_AI.py, Machine_Learning_SuperCalculos.py, Machine_Learning_SuperCalculos_Extra.py, analise_mega_sena.py, corrigir_ordem_historico_e_alvo.py, experimento_geometria_m1.py, familias_geometricas_vetor2.py, gerar_chute_final.py
- **CHUTES_MEGA_SENA.xlsx** — escrito por 44 scripts: Machine_Learning_debate_ai.py, Machine_Learning_gerador_inteligente_jogos.py, experimento_geometria_m1.py, familias_geometricas_vetor2.py, gerar_chute_final.py, lab_esoterico_v2.py, mega_analise_backtest_historico.py, mega_analise_caos.py
- **dados_final.pkl** — escrito por 19 scripts: App_mega_sena_AI.py, Machine_Learning_analisa_padroes.py, Machine_Learning_analisar_regimes.py, Machine_Learning_analise_causal.py, Machine_Learning_analise_entropia.py, Machine_Learning_analise_estrutural_avancada_consolidada.py, Machine_Learning_analise_estrutural_avancada_cosmica.py, Machine_Learning_analise_estrutural_avancada_metafisica.py
- **saida_tratada.xlsx** — escrito por 12 scripts: App_mega_sena_AI.py, Machine_Learning_SuperCalculos.py, Machine_Learning_SuperCalculos_Extra.py, Machine_learning_debug_Mega_formula_0.py, Machine_learning_debug_Mega_formula_1Coleta_Valor_lua_signo.py, Machine_learning_debug_Mega_formula_ORIGINAL.py, analise_real_mega.py, laboratorio_esoterico.py
- **mega_historico_completo.xlsx** — escrito por 11 scripts: Gera_Arquivo_base_pesos_formula_final_para_Criar_regras.py, Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC12.py, Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC34.py, Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC567.py, corrigir_ordem_historico_e_alvo.py, gerar_mega_historico_completo.py, mega_formula_5_polos_set_cover.py, mega_formula_ancora_astronomica.py
- **megasena_externo_unificado.csv** — escrito por 9 scripts: App_mega_sena_AI.py, mega_analise_backtest_historico.py, mega_analise_caos.py, mega_analise_dinamica_massas.py, mega_analise_etl_externo.py, mega_meta_matriz_historica.py, mega_meta_matriz_historica_v2.py, mega_meta_resultados.py
- **CHUTES_POR_TECNICA.xlsx** — escrito por 9 scripts: gerar_chute_final.py, mega_chutes_por_tecnica.py, mega_fonte_por_periodo.py, mega_meta_analise_fontes.py, mega_series_temporais.py, mega_tecnicas_foco_montante.py, mega_v2.py, mega_v3.py
- **TESTES_AGRUPAMENTO.xlsx** — escrito por 8 scripts: Gera_Arquivo_base_pesos_formula_final_para_Criar_regras.py, aprendiz_de_regras_nivel1.py, gerar_regras_nivel1.py, gerar_regras_nivel1_autoAjuste.py, mega_fonte_por_periodo.py, mega_formula_extras_combinador.py, mega_series_temporais.py, mega_testes_agrupamento.py
- **megasena_externo_unificado.pkl** — escrito por 7 scripts: App_mega_sena_AI.py, mega_analise_backtest_historico.py, mega_analise_caos.py, mega_analise_dinamica_massas.py, mega_analise_etl_externo.py, mega_meta_matriz_historica.py, mega_meta_matriz_historica_v2.py
- **mega_formulas.xlsx** — escrito por 6 scripts: Machine_learning_debug_Mega_formula_0.py, Machine_learning_debug_Mega_formula_1Coleta_Valor_lua_signo.py, Machine_learning_debug_Mega_formula_3_Regra13_Palpites.py, Machine_learning_debug_Mega_formula_ORIGINAL.py, gerar_mega_historico_completo.py, script_10_validacao_honesta.py
- **RESULTADOS.xlsx** — escrito por 5 scripts: mega_chutes_historicos_universal.py, mega_exploracao_avancada.py, mega_meta_resultados.py, mega_super_ia.py, mega_tecnica_fable.py
- **mega_palpites_regra13.xlsx** — escrito por 5 scripts: Machine_learning_debug_Mega_formula_3_Regra13_Palpites.py, mega_formula_5_polos_set_cover.py, mega_formula_extras_combinador.py, mega_formula_vizinhanca_escolta.py, script_10_validacao_honesta.py
- **RESULTADO.xlsx** — escrito por 4 scripts: gerar_chute_final.py, mega_par_final.py, mega_resultado_nata.py, mega_vetores_matriz20.py
- **laboratorio_palpites_esoterico.xlsx** — escrito por 4 scripts: analise_padroes_excel.py, estrategias_rastreio.py, laboratorio_esoterico.py, laboratorio_esoterico3.py
- ***.xlsx** — escrito por 3 scripts: mapa_projeto.py, mega_pintar_acertos.py, saida_final.py
- **{nome}.csv** — escrito por 3 scripts: mega_analise_dinamica_massas.py, mega_meta_3ias.py, mega_meta_3ias_v2.py
- **df_full.csv** — escrito por 3 scripts: Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC12.py, Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC567.py, mega_formula_backtest_incremental.py
- **analise_mega_sena.xlsx** — escrito por 3 scripts: Machine_Learning_SuperCalculos.py, Machine_Learning_SuperCalculos_Extra.py, analise_mega_sena.py
- **scaler_lstm.pkl** — escrito por 3 scripts: Machine_Learning_feedback_loop_simulado.py, Machine_Learning_gerador_inteligente_jogos.py, Machine_Learning_gerar_hipoteses.py
- **hipotese_jogos.xlsx** — escrito por 3 scripts: Machine_Learning_avaliar_hipoteses.py, Machine_Learning_gerar_hipoteses.py, Machine_Learning_meta_ensemble_hipoteses.py
- **feature_cols_lstm.pkl** — escrito por 3 scripts: Machine_Learning_feedback_loop_simulado.py, Machine_Learning_gerador_inteligente_jogos.py, Machine_Learning_gerar_hipoteses.py
- **.pkl** — escrito por 2 scripts: dna_ingestor.py, mapa_projeto.py
- **matriz_historica_v2.csv** — escrito por 2 scripts: mega_meta_3ias_v2.py, mega_meta_matriz_historica_v2.py
- **mega_sena-1.csv** — escrito por 2 scripts: App_mega_sena_AI.py, mega_analise_etl_externo.py
- **mega_sena_caixa_oficial.csv** — escrito por 2 scripts: App_mega_sena_AI.py, mega_analise_etl_externo.py
- **matriz_historica.csv** — escrito por 2 scripts: mega_meta_3ias.py, mega_meta_matriz_historica.py
- **lua_sp_completa_1996-2030.xlsx** — escrito por 2 scripts: CalculosLunaresCompletosSP20h.py, mega_formula_ancora_astronomica.py
- **regras_nivel1_audit.xlsx** — escrito por 2 scripts: gerar_regras_nivel1.py, gerar_regras_nivel1_autoAjuste.py
- **CHUTE_FINAL_{alvo}.xlsx** — escrito por 2 scripts: gerar_chute_final.py, pipeline_lab.py
- **AI_Adjust_Log.csv** — escrito por 2 scripts: Machine_learning_debug_Mega_formula_0.py, Machine_learning_debug_Mega_formula_ORIGINAL.py
- **df_core.csv** — escrito por 2 scripts: Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC12.py, Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC567.py
- **df_states.csv** — escrito por 2 scripts: Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC12.py, Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC567.py
- **Valores_P_Concurso&Datas.xlsx** — escrito por 2 scripts: Machine_learning_debug_Mega_formula_1Coleta_Valor_lua_signo.py, Machine_learning_debug_Mega_formula_3_Regra13_Palpites.py
- **df_signatures_compact.csv** — escrito por 2 scripts: Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC34.py, Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC567.py
- **df_signatures.csv** — escrito por 2 scripts: Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC34.py, Machine_learning_debug_Mega_formula_2Aux_Detecta_Periodo_BLOC567.py
- **RandomForest.pkl** — escrito por 2 scripts: Machine_Learning_feedback_loop_simulado.py, Machine_Learning_gerar_hipoteses.py
- **GradientBoosting.pkl** — escrito por 2 scripts: Machine_Learning_feedback_loop_simulado.py, Machine_Learning_gerar_hipoteses.py
- **hipoteses_meta_ensemble.xlsx** — escrito por 2 scripts: Machine_Learning_gerador_inteligente_jogos.py, Machine_Learning_meta_ensemble_hipoteses.py
- **metricas_avaliacao.pkl** — escrito por 2 scripts: Machine_Learning_avaliar_temporal.py, Machine_Learning_gerar_relatorios.py
- **avaliacao_hipoteses.xlsx** — escrito por 2 scripts: Machine_Learning_avaliar_hipoteses.py, Machine_Learning_gerar_relatorios.py

## 4. Duplicatas — o mesmo Excel em várias pastas

Ninguém sabe qual é o oficial. Isso É o efeito dominó:

- **CHUTES_MEGA_SENA.xlsx** (4 cópias): Resultado, Resultado/EXCEL, pre_processados/dados_brutos, dados_sena
- **DADOS_AGREGADOS.xlsx** (4 cópias): Resultado/analise_real, Resultado/relatorios_causalidade/analise_real, pre_processados/dados_formulas/analise_real, Dados_mega_formulas/analise_real
- **1_frequencia_numeros.xlsx** (4 cópias): Resultado/analise_real, Resultado/relatorios_causalidade/analise_real, pre_processados/dados_formulas/analise_real, Dados_mega_formulas/analise_real
- **laboratorio_palpites_esoterico.xlsx** (2 cópias): dados_processados, pre_processados/dados_processados
- **SERIES_TEMPORAIS.xlsx** (2 cópias): Resultado, Resultado/EXCEL
- **CHUTES_POR_TECNICA.xlsx** (2 cópias): Resultado, Resultado/EXCEL
- **RESULTADO.xlsx** (2 cópias): Resultado, Resultado/EXCEL
- **TESTES_AGRUPAMENTO.xlsx** (2 cópias): Resultado, Resultado/EXCEL
- **RESULTADOS.xlsx** (2 cópias): Resultado, Resultado/EXCEL
- **Valores_P_Concurso&Datas.xlsx** (2 cópias): pre_processados/dados_formulas, Dados_mega_formulas

## 5. A cadeia de dependência real (base → cache → saída)

```
historico_mega_sena.xlsx  (57 scripts)   ← FONTE DA VERDADE candidata
saida_tratada.xlsx        (15 scripts)   ← base tratada
        │
        ├─► megasena_externo_unificado.pkl/csv  ← CACHE (travou em 2960)
        │        produzido por: mega_analise_etl_externo.py
        │        consumido por: mega_analise_dinamica_massas, _caos,
        │                       mega_meta_matriz_historica, mega_meta_resultados
        │        → gera a família MEGA_ANALISE (50 abas travadas)
        │
        ├─► dados_final.pkl   (34 scripts Machine_Learning_*)
        ├─► mega_formulas.xlsx (7 scripts de regras nível 1/2/3)
        └─► CHUTES_MEGA_SENA.xlsx  ← escrito por 12 scripts (99 abas)
```

## 6. Os 'paredões' de travamento (camadas de cache abandonadas)

| Concurso | Nº abas | Provável causa |
|---|---|---|
| 2956 | 99 | CHUTES_POR_TECNICA — mod mega_chutes_por_tecnica não re-rodado |
| 2960/2961 | 50 | família MEGA_ANALISE — corrigida pelo ETL |
| 2927/2929 | 44 | DATASET + mega_formulas — pipelines de regras órfãos |
| 2931 | 8 | Valores_P_Concurso — coletor financeiro |
| 500 | 2 | JANELAS_CURVA — arquivo praticamente abandonado |

## 7. Recomendação (ordem de prioridade)

1. **Definir a fonte da verdade única**: eleger `dados_sena/historico_mega_sena.xlsx`
   como a ÚNICA base. Apagar as 3 outras cópias de CHUTES_MEGA_SENA e as duplicatas.
2. **Um pipeline mestre com ordem explícita**: base → ETL → mods de cálculo →
   exportação. Nunca Excel→Excel→Excel.
3. **Re-rodar os 3 mods órfãos** que ainda geram os paredões:
   - `mega_chutes_por_tecnica.py` (resolve as 99 abas de 2956)
   - pipeline de regras nível 1/2/3 (resolve DATASET/mega_formulas em 2927/2929)
   - coletor financeiro (resolve Valores_P_Concurso em 2931)
4. **Só então** voltar a desenvolver IA/Compressor.
