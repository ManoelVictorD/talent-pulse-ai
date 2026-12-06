"""Configuração central do TalentPulse AI.

Todos os caminhos e parâmetros de execução vivem aqui, com valores
sensatos por padrão e sobrescrita por variáveis de ambiente (ou por um
arquivo ``.env`` na raiz do projeto — veja ``.env.example``).

Nenhum segredo ou credencial existe neste projeto; as variáveis abaixo
são apenas parâmetros operacionais (URL de coleta, limites e delays).
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

_logger = logging.getLogger("talentpulse")


def _env_int(nome: str, padrao: int) -> int:
    """Lê um inteiro de variável de ambiente; valor inválido usa o padrão.

    Sem isso, um único valor inválido no .env (ex.:
    ``TALENTPULSE_MAX_PAGINAS=abc``) derrubava o ``import config`` — e
    ``config`` é importado por todos os scripts do projeto.
    """
    valor = os.getenv(nome)
    if valor is None:
        return padrao
    try:
        return int(valor.strip())
    except ValueError:
        _logger.warning(
            "Valor inválido para %s=%r; usando o padrão %d.", nome, valor, padrao
        )
        return padrao


def _env_float(nome: str, padrao: float) -> float:
    """Lê um float de variável de ambiente; valor inválido usa o padrão."""
    valor = os.getenv(nome)
    if valor is None:
        return padrao
    try:
        return float(valor.strip())
    except ValueError:
        _logger.warning(
            "Valor inválido para %s=%r; usando o padrão %s.", nome, valor, padrao
        )
        return padrao


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

ARQUIVO_BRUTO = DATA_DIR / "vagas_infojobs_brutas.xlsx"
ARQUIVO_PROCESSADO = DATA_DIR / "vagas_infojobs_processadas.xlsx"

# ---------------------------------------------------------------------------
# Coleta (coleta_dados.py)
# ---------------------------------------------------------------------------
INFOJOBS_URL_BASE = os.getenv(
    "TALENTPULSE_URL",
    "https://www.infojobs.com.br/vagas-de-desenvolvedor-software.aspx",
)
INFOJOBS_ROBOTS_URL = "https://www.infojobs.com.br/robots.txt"

# Número máximo de páginas de resultados a coletar (1 = só a primeira).
MAX_PAGINAS = _env_int("TALENTPULSE_MAX_PAGINAS", 3)

# O navegador roda sem janela por padrão; use TALENTPULSE_HEADLESS=false
# para acompanhar a coleta visualmente durante depuração.
HEADLESS = os.getenv("TALENTPULSE_HEADLESS", "true").lower() in (
    "1",
    "true",
    "sim",
    "yes",
)

# Pausas (em segundos) entre requisições — scraping educado: nunca
# bombardear o site; delays aleatórios dentro destes intervalos.
DELAY_DETALHE_MIN = _env_float("TALENTPULSE_DELAY_DETALHE_MIN", 3.0)
DELAY_DETALHE_MAX = _env_float("TALENTPULSE_DELAY_DETALHE_MAX", 5.0)
DELAY_LISTA_MIN = _env_float("TALENTPULSE_DELAY_LISTA_MIN", 2.0)
DELAY_LISTA_MAX = _env_float("TALENTPULSE_DELAY_LISTA_MAX", 4.0)

# Identificação educada do robô (User-Agent) enviada ao site.
USER_AGENT = os.getenv(
    "TALENTPULSE_USER_AGENT",
    "talent-pulse-ai/1.0 (projeto educacional de análise de mercado; "
    "+https://github.com/ManoelVictorD/talent-pulse-ai)",
)

# Colunas do dataset bruto — garantem um arquivo válido mesmo quando
# nenhuma vaga é encontrada (evita planilha sem cabeçalho).
# "fonte" registra a origem da vaga (infojobs, arbeitnow, adzuna,
# aidevjobs) — proveniência dos dados, ver docs/fontes-de-dados.md.
COLUNAS_BRUTAS = [
    "titulo",
    "empresa",
    "localizacao",
    "link",
    "resumo",
    "data_coleta",
    "fonte",
]

# ---------------------------------------------------------------------------
# Fontes de dados via API (fontes_api.py) — complemento/substituto da
# raspagem; o scraper continua como fallback quando as APIs não
# devolvem nada. Ver docs/fontes-de-dados.md.
# ---------------------------------------------------------------------------
# APIs primeiro (True) ou só o scraper (False)?
USAR_APIS = os.getenv("TALENTPULSE_USAR_APIS", "true").lower() in (
    "1",
    "true",
    "sim",
    "yes",
)

# Fontes habilitadas, separadas por vírgula, na ordem de coleta.
FONTES_API = [
    fonte.strip()
    for fonte in os.getenv(
        "TALENTPULSE_FONTES_API", "arbeitnow,aidevjobs,adzuna"
    ).split(",")
    if fonte.strip()
]

# Timeout (s) por requisição às APIs de empregos.
API_TIMEOUT = _env_float("TALENTPULSE_API_TIMEOUT", 20.0)

# Páginas por fonte em cada coleta (Arbeitnow: 300 vagas/página;
# Adzuna e AI Dev Jobs: 50 por página).
API_MAX_PAGINAS = _env_int("TALENTPULSE_API_MAX_PAGINAS", 1)

# Adzuna: conta gratuita (developer.adzuna.com) — app_id + app_key.
# Sem as chaves a fonte é pulada com aviso; nunca é erro.
ADZUNA_APP_ID = os.getenv("TALENTPULSE_ADZUNA_APP_ID", "")
ADZUNA_APP_KEY = os.getenv("TALENTPULSE_ADZUNA_APP_KEY", "")
ADZUNA_PAIS = os.getenv("TALENTPULSE_ADZUNA_PAIS", "br")
ADZUNA_CONSULTA = os.getenv(
    "TALENTPULSE_ADZUNA_CONSULTA", "desenvolvedor software"
)

# AI Dev Jobs: busca por palavra-chave (a fonte só tem vagas de IA/ML).
AIDEVJOBS_CONSULTA = os.getenv("TALENTPULSE_AIDEVJOBS_CONSULTA", "developer")

# ---------------------------------------------------------------------------
# Privacidade (privacidade.py) — desidentificação + retenção (LGPD).
# Ver docs/privacidade-lgpd.md.
# ---------------------------------------------------------------------------
# Desidentifica resumos (e-mail, telefone, CPF, nomes com Presidio)
# antes de salvar o dataset processado.
DESIDENTIFICAR_DADOS = os.getenv("TALENTPULSE_DESIDENTIFICAR_DADOS", "true").lower() in (
    "1",
    "true",
    "sim",
    "yes",
)

# Prazo de retenção em dias: bruto (coleta) e processado (dashboard).
RETENCAO_BRUTO_DIAS = _env_int("TALENTPULSE_RETENCAO_BRUTO_DIAS", 90)
RETENCAO_PROCESSADO_DIAS = _env_int("TALENTPULSE_RETENCAO_PROCESSADO_DIAS", 365)

# ---------------------------------------------------------------------------
# Métricas (metricas.py) — Prometheus, formato texto, sem servidor.
# Ver docs/metricas.md.
# ---------------------------------------------------------------------------
# Arquivo .prom do último run (lido pelo node_exporter com
# --collector.textfile.directory). O histórico vive no Prometheus.
METRICAS_ARQUIVO = Path(
    os.getenv("TALENTPULSE_METRICAS_ARQUIVO", "") or (DATA_DIR / "metrics.prom")
)

# Pushgateway (opcional, vazio = desligado): URL base, ex.:
# http://localhost:9091 — só usado com `python metricas.py --push`.
PUSHGATEWAY_URL = os.getenv("TALENTPULSE_PUSHGATEWAY_URL", "")

# Colunas obrigatórias no dataset bruto para o processamento.
COLUNAS_OBRIGATORIAS_PROCESSAMENTO = [
    "titulo",
    "empresa",
    "localizacao",
    "link",
    "resumo",
]

# Colunas obrigatórias no dataset processado para análise e dashboard.
COLUNAS_OBRIGATORIAS_ANALISE = [
    "titulo",
    "empresa",
    "localizacao",
    "link",
    "resumo",
    "tecnologias_encontradas",
    "nivel_experiencia",
    "modalidade_trabalho",
]


def setup_logging(level: str | None = None) -> logging.Logger:
    """Configura logging com formato único para todos os scripts."""
    nome_nivel = (level or os.getenv("TALENTPULSE_LOG_LEVEL", "INFO")).upper()
    nivel = getattr(logging, nome_nivel, logging.INFO)
    logging.basicConfig(
        level=nivel,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    return logging.getLogger("talentpulse")
