@echo off
REM TalentPulse AI — fluxo completo: coleta, processamento e análise.
REM Para ao primeiro erro (errorlevel) para não processar dados desatualizados.
REM Uso: .\executar_fluxo.bat

REM Navega para o diretório do projeto
cd /d "%~dp0"

REM Verifica se o ambiente virtual existe
if not exist "venv\Scripts\activate.bat" (
    echo ERRO: ambiente virtual "venv" nao encontrado.
    echo Crie-o com: python -m venv venv
    echo Ative-o com: .\venv\Scripts\activate
    echo E instale as dependencias com: pip install -r requirements.txt
    pause
    exit /b 1
)

REM Ativa o ambiente virtual
call venv\Scripts\activate.bat

echo.
echo --- Iniciando a Coleta de Dados (coleta_dados.py) ---
python coleta_dados.py
if errorlevel 1 (
    echo ERRO na coleta de dados. O fluxo foi interrompido.
    pause
    exit /b 1
)

echo.
echo --- Iniciando o Processamento de Dados (processamento_dados.py) ---
python processamento_dados.py
if errorlevel 1 (
    echo ERRO no processamento de dados. O fluxo foi interrompido.
    pause
    exit /b 1
)

echo.
echo --- Iniciando a Analise de Dados (analise_dados.py) ---
python analise_dados.py
if errorlevel 1 (
    echo ERRO na analise de dados. O fluxo foi interrompido.
    pause
    exit /b 1
)

echo.
echo --- Gerando Metricas (metricas.py) ---
REM Nao-fatal: as metricas sao observabilidade, nao parte do fluxo de
REM dados — se a geracao falhar, o fluxo ja concluiu. Ver docs/metricas.md.
python metricas.py --resumo
if errorlevel 1 (
    echo AVISO: metricas nao atualizadas (ver log acima).
)

echo.
echo --- Fluxo de Trabalho Concluido ---
echo Para visualizar o dashboard, execute: streamlit run dashboard_app.py

REM Desativa o ambiente virtual
call deactivate

REM Pausa para ver a saída
pause
