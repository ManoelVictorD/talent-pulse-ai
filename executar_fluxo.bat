@echo off
REM Navega para o diretório do projeto
cd /d "%~dp0"

REM Ativa o ambiente virtual
call venv\Scripts\activate.bat

REM Executa os scripts Python em sequência

echo.
echo --- Iniciando a Coleta de Dados (coleta_dados.py) ---
python coleta_dados.py

echo.
echo --- Iniciando o Processamento de Dados (processamento_dados.py) ---
python processamento_dados.py

echo.
echo --- Iniciando a Analise de Dados (analise_dados.py) ---
python analise_dados.py

echo.
echo --- Fluxo de Trabalho Concluido ---

REM Desativa o ambiente virtual (opcional, pode ser omitido se for fechar o terminal)
call deactivate

REM Pausa para ver a saída (remova esta linha se for rodar em background)
pause