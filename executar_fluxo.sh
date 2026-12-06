#!/usr/bin/env bash
# TalentPulse AI — fluxo completo: coleta, processamento e análise.
# Equivalente ao executar_fluxo.bat, para macOS e Linux.
# Para ao primeiro erro (set -e) para não processar dados desatualizados.
# Uso: ./executar_fluxo.sh
set -euo pipefail

cd "$(dirname "$0")"

if [ ! -f "venv/bin/activate" ]; then
    echo "ERRO: ambiente virtual \"venv\" não encontrado."
    echo "Crie-o com: python3 -m venv venv"
    echo "Ative-o com: source venv/bin/activate"
    echo "E instale as dependências com: pip install -r requirements.txt"
    exit 1
fi

# shellcheck disable=SC1091
source venv/bin/activate

echo
echo "--- Iniciando a Coleta de Dados (coleta_dados.py) ---"
python coleta_dados.py

echo
echo "--- Iniciando o Processamento de Dados (processamento_dados.py) ---"
python processamento_dados.py

echo
echo "--- Iniciando a Análise de Dados (analise_dados.py) ---"
python analise_dados.py

echo
echo "--- Gerando Métricas (metricas.py) ---"
# Não-fatal: as métricas são observabilidade, não parte do fluxo de
# dados — se a geração falhar, o fluxo já concluiu. Ver docs/metricas.md.
python metricas.py --resumo || echo "AVISO: métricas não atualizadas (ver log acima)."

echo
echo "--- Fluxo de Trabalho Concluído ---"
echo "Para visualizar o dashboard, execute: streamlit run dashboard_app.py"
