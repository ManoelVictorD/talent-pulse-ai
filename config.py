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
COLUNAS_BRUTAS = [
    "titulo",
    "empresa",
    "localizacao",
    "link",
    "resumo",
    "data_coleta",
]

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
