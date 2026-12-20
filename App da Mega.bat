@echo off
REM ================================================================
REM  APP DA MEGA - EXECUTAVEL UNICO DO PROJETO (com icone: App da Mega.lnk)
REM
REM  Uso:
REM    App da Mega.bat          -> modo AUTOMATICO (padrao):
REM          App roda sozinho o botao EXECUTAR TUDO e fecha;
REM          depois o POS roda sobre dados atualizados, COM CACHE
REM          (etapa cuja saida ja e mais recente que o historico e
REM          pulada) e, no fim, grava Resultado\SAUDE_ULTIMA.txt.
REM    App da Mega.bat manual   -> so abre o App (voce clica nos botoes).
REM ================================================================

chcp 65001 >nul 2>&1
cd /d "%~dp0" 2>nul

set "MODO=--tudo"
set "POS=1"
if /i "%~1"=="manual" (
    set "MODO="
    set "POS=0"
)
set "ERRORS=0"

echo.
echo =====================================================================
echo                    APP DA MEGA - EXECUTAVEL UNICO
echo =====================================================================
if "%POS%"=="1" (
    echo   MODO AUTOMATICO: EXECUTAR TUDO + POS com cache + verificacao final.
    echo   Pode demorar HORAS. Para so abrir a tela:  "App da Mega.bat" manual
) else (
    echo   MODO MANUAL: so abrindo o App.
)
echo.

REM =================================================================
echo [1/8] Preparando pastas de dados...
call :LINK "dados_sena" "pre_processados\dados_brutos"
python src\sincronizar_pastas_espelho.py 2>nul || py src\sincronizar_pastas_espelho.py 2>nul
call :LINK "Dados_mega_formulas" "pre_processados\dados_formulas"
call :LINK "dados_processados" "pre_processados\dados_processados"
call :LINK "dados_lua" "pre_processados\dados_lua"
if not exist "de421.bsp" (
    if exist "src\core\de421.bsp" copy /Y "src\core\de421.bsp" "de421.bsp" >nul 2>&1
)
echo.

REM =================================================================
echo [2/8] Verificando Python e ambiente virtual...
set "PYLAUNCHER="
where python >nul 2>&1
if not errorlevel 1 (
    set "PYLAUNCHER=python"
) else (
    where py >nul 2>&1
    if not errorlevel 1 set "PYLAUNCHER=py"
)
if not defined PYLAUNCHER (
    echo   [ERRO] Python nao encontrado no PATH. Instale marcando "Add Python to PATH".
    goto :FIM
)
for /f "tokens=* usebackq" %%v in (`%PYLAUNCHER% --version 2^>^&1`) do echo       Detectado: %%v
if not exist ".venv\Scripts\python.exe" (
    echo       Criando ambiente virtual .venv ...
    %PYLAUNCHER% -m venv .venv
    if errorlevel 1 (
        echo   [ERRO] Falha ao criar o .venv
        goto :FIM
    )
)
if not exist ".venv\Scripts\python.exe" (
    echo   [ERRO] .venv\Scripts\python.exe nao apareceu. Apague a pasta .venv e rode de novo.
    goto :FIM
)
set "VPY=.venv\Scripts\python.exe"
echo       Ambiente pronto.
echo.

REM =================================================================
echo [3/8] Instalando dependencias...
if exist ".venv\.deps_ok" (
    echo       Dependencias ja instaladas. Pulando.
    goto :DEPS_DONE
)
"%VPY%" -m pip install --upgrade pip
set "DEPSCRIPT="
if exist "src\cientifico\verificar_deps.py" set "DEPSCRIPT=src\cientifico\verificar_deps.py"
if not defined DEPSCRIPT if exist "src\verificar_deps.py" set "DEPSCRIPT=src\verificar_deps.py"
if not defined DEPSCRIPT if exist "src\verificar_deps.py" set "DEPSCRIPT=src\verificar_deps.py"
if defined DEPSCRIPT (
    echo       Usando instalador inteligente: %DEPSCRIPT%
    "%VPY%" "%DEPSCRIPT%"
) else (
    echo       [aviso] verificar_deps.py nao encontrado; usando requirements.txt
    "%VPY%" -m pip install -r requirements.txt
)
call :CAPRC
"%VPY%" -m pip install pywin32 pyarrow >nul 2>&1
"%VPY%" -c "import sys; sys.exit(0 if (3,9)<=sys.version_info[:2]<=(3,12) else 1)" 2>nul
if not errorlevel 1 "%VPY%" -m pip install tensorflow >nul 2>&1
if "%DEPS_RC%"=="0" (
    echo ok> ".venv\.deps_ok"
    echo       [ok] Dependencias essenciais completas.
) else (
    echo       [aviso] Nem tudo instalou. Tentarei de novo na proxima execucao.
)
:DEPS_DONE
echo.

REM =================================================================
echo [4/8] Aplicando patches...
if exist "src\patch_mega_formula_etapas_extras.py" (
    pushd src
    "..\.venv\Scripts\python.exe" patch_mega_formula_etapas_extras.py 2>nul
    popd
) else (
    echo       [aviso] patch nao encontrado, pulando.
)
echo.

REM =================================================================
echo [5/8] ABRINDO O APP DA MEGA...
echo =====================================================================
"%VPY%" "src\App_mega_sena_AI.py" %MODO%
if errorlevel 1 (
    echo   [AVISO] O App fechou com erro. O fluxo continua.
    set /a ERRORS+=1
) else (
    echo   [OK] App fechado.
)
echo.

REM =================================================================
if not "%POS%"=="1" goto :RESUMO
echo [6/8] POS-PROCESSAMENTO (com cache: saida mais recente que o historico = pula)...
call :RUN src\mega_atualizar_dados.py
call :RUN src\cientifico\unificar_todos_dados.py
call :RUN src\cientifico\consolidar_chutes.py
call :RUN_V src\cientifico\mega_v1.py "Resultado\funis_compressao\MEGA_V1_FABRICA.xlsx"
call :RUN_V src\cientifico\mega_v2.py "Resultado\funis_compressao\MEGA_V2_FUNIL.xlsx"
call :RUN_V src\cientifico\mega_v3.py "Resultado\funis_compressao\MEGA_V3_DESCOBERTA.xlsx"
call :RUN_V src\cientifico\mega_v4.py "Resultado\funis_compressao\MEGA_V4_COMPRESSOR.xlsx"
call :RUN_V src\cientifico\mega_v5.py "Resultado\funis_compressao\MEGA_V5_MOTOR_NEGATIVO.xlsx"
call :RUN_V src\cientifico\mega_v6.py "Resultado\funis_compressao\MEGA_V6_PROFESSOR.xlsx"
call :RUN_V src\cientifico\mega_lab.py "Resultado\laboratorio\MEGA_LAB_RESULTADOS.xlsx" --controles 500
call :RUN_V src\cientifico\mega_representacoes.py "Resultado\representacoes\MEGA_REPRESENTACOES.xlsx" --controles 40 --controles 40
call :RUN_V src\cientifico\mega_tecnicas_foco_montante.py "Resultado\tecnicas_montante\TECNICAS_FOCO_MONTANTE.xlsx"
REM [NOVO] inteligencia de fechamento: conferencia, filtro, carteira
call :RUN src\conferir_resultados.py
call :RUN src\filtro_anticonsenso.py
call :RUN src\carteira_final.py
call :RUN src\cientifico\rodar_tudo.py

REM =================================================================
echo.
echo [7/8] VERIFICACAO FINAL (saude das saidas)...
if not exist "Resultado" mkdir "Resultado"
"%VPY%" src\placar_execucoes.py
"%VPY%" verificar_cobertura.py > "Resultado\SAUDE_ULTIMA.txt" 2>&1
if errorlevel 1 (
    echo   [AVISO] Verificacao final falhou - veja Resultado\SAUDE_ULTIMA.txt
    set /a ERRORS+=1
) else (
    echo   [ok] Resultado\SAUDE_ULTIMA.txt gravado.
    type "Resultado\SAUDE_ULTIMA.txt" | findstr /c:"[" 
)

:RESUMO
echo.
echo [8/8] =====================================================================
echo  EXECUCAO COMPLETA FINALIZADA
echo =====================================================================
if not "%POS%"=="1" (
    echo  Modo .....................: manual ^(sem pos-processamento^)
) else (
    if "%ERRORS%"=="0" (
        echo  Etapas com erro ..........: NENHUMA - tudo ok
    ) else (
        echo  Etapas com erro ..........: %ERRORS% ^(veja os [AVISO] acima^)
    )
)
echo  Saude das saidas .........: Resultado\SAUDE_ULTIMA.txt
echo  Saidas organizadas .......: Resultado\funis_compressao / laboratorio /
echo                              representacoes / tecnicas_montante /
echo                              paineis / EXECUCOES
echo =====================================================================

goto :FIM

REM ==================== FUNCOES ====================

:RUN
echo.
echo ------------------------------------------------------------------
echo   POS ^>>^>> %~1 %~2 %~3 %~4
echo ------------------------------------------------------------------
"%VPY%" %*
if errorlevel 1 (
    echo   [AVISO] %~1 terminou com erro. Seguindo para a proxima etapa.
    set /a ERRORS+=1
) else (
    echo   [OK] %~1 concluido.
)
goto :EOF

:RUN_V
REM %1=script  %2=saida esperada (path relativo). Se a saida ja e mais
REM recente que o historico, pula (cache). %3+ = argumentos extras.
echo.
echo ------------------------------------------------------------------
echo   POS ^>>^>> %~1 %~3 %~4
echo ------------------------------------------------------------------
set "NEWEST="
for /f "delims=" %%i in ('dir /b /o:d "pre_processados\dados_brutos\historico_mega_sena.xlsx" "%~2" 2^>nul') do set "NEWEST=%%~nxi"
if /i "%NEWEST%"=="%~nx2" (
    echo   [CACHE] %~nx2 mais recente que o historico - pulando %~1
    goto :EOF
)
"%VPY%" %1 %3 %4
if errorlevel 1 (
    echo   [AVISO] %~1 terminou com erro. Seguindo para a proxima etapa.
    set /a ERRORS+=1
) else (
    echo   [OK] %~1 concluido.
)
goto :EOF

:LINK
if exist "%~1" goto :EOF
if not exist "%~2" goto :EOF
mklink /J "%~1" "%~2" >nul 2>&1
if not errorlevel 1 echo       [ok] "%~1" -^> "%~2"
goto :EOF

:CAPRC
set "DEPS_RC=%errorlevel%"
goto :EOF

:FIM
echo.
echo  Aperte qualquer tecla para fechar esta janela.
echo =====================================================================
pause >nul
exit /b 0
