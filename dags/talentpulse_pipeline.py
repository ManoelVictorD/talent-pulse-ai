"""DAG do TalentPulse AI — pipeline diário de coleta de vagas.

Substitui o agendamento ad hoc por ``executar_fluxo.sh`` / ``.bat``
(ver ``docs/agendamento-airflow.md``). Uma execução por dia, às 06:00
(America/Sao_Paulo — o ``default_timezone`` está no docker-compose):

    coleta (APIs, com scraper como fallback)
        → processamento (limpeza + desidentificação LGPD + retenção)
        → analise (gráficos PNG + resumo em texto)
        → metricas (data/metrics.prom no formato do Prometheus)

Cada tarefa roda o script correspondente do repositório; o código de
saída diferente de zero falha a tarefa e dispara 1 retentativa após
5 minutos. Os dados vivem em ``data/`` (volume compartilhado com o
Airflow no docker-compose).

Uso local (ver docs/agendamento-airflow.md):
    docker compose up -d          # sobe Airflow + Postgres
    # a DAG aparece na UI em http://localhost:8080
"""

from __future__ import annotations

from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.bash import BashOperator

# Raiz do pipeline dentro do container (módulos montados somente
# leitura + data/ gravável — ver docker-compose.yml; o .env NÃO é
# montado). O Python é o venv da imagem (Dockerfile.airflow), com o
# requirements.lock instalado com hashes no build — nada é instalado
# na subida do container.
REPO_DIR = "/opt/talentpulse"
PYTHON_BIN = "/opt/talentpulse-venv/bin/python"

default_args = {
    "owner": "talentpulse",
    "depends_on_past": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
    "email_on_failure": False,
}

with DAG(
    dag_id="talentpulse_pipeline",
    description="Coleta diária de vagas (APIs + scraper), processamento e análise.",
    default_args=default_args,
    # 06:00 todos os dias; o timezone é America/Sao_Paulo via
    # AIRFLOW__CORE__DEFAULT_TIMEZONE no docker-compose.
    schedule="0 6 * * *",
    start_date=datetime(2026, 12, 5),
    catchup=False,
    tags=["talentpulse", "coleta", "lgpd"],
    doc_md=__doc__,
) as dag:
    coleta = BashOperator(
        task_id="coleta",
        bash_command=(
            f"cd {REPO_DIR} && {PYTHON_BIN} coleta_dados.py"
        ),
        doc_md="Coleta via APIs (Arbeitnow, AI Dev Jobs, Adzuna) com o "
        "scraper do Infojobs como fallback. Salva "
        "``data/vagas_infojobs_brutas.xlsx``.",
    )
    processamento = BashOperator(
        task_id="processamento",
        bash_command=(
            f"cd {REPO_DIR} && {PYTHON_BIN} processamento_dados.py"
        ),
        doc_md="Limpeza, extração de tecnologias/nível/modalidade, "
        "desidentificação (LGPD) e retenção. Salva "
        "``data/vagas_infojobs_processadas.xlsx``.",
    )

    analise = BashOperator(
        task_id="analise",
        bash_command=(
            f"cd {REPO_DIR} && {PYTHON_BIN} analise_dados.py"
        ),
        doc_md="Contagens e gráficos PNG (paletas ColorBrewer) + "
        "``data/resumo_graficos.txt`` (alternativa em texto).",
    )

    # Última tarefa: emite data/metrics.prom no formato do Prometheus
    # (ver metricas.py e docs/metricas.md). O pipeline é batch — não
    # há servidor para raspar; o arquivo é lido pelo node_exporter
    # (textfile collector) ou enviado ao Pushgateway com --push.
    metricas = BashOperator(
        task_id="metricas",
        bash_command=(
            f"cd {REPO_DIR} && {PYTHON_BIN} metricas.py --resumo"
        ),
        doc_md="Métricas do último run em ``data/metrics.prom`` "
        "(total de vagas, por fonte/nível/modalidade, status e "
        "timestamp) — ver ``docs/metricas.md``.",
    )

    coleta >> processamento >> analise >> metricas
