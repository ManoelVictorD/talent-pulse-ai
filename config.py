"""Configuração central do TalentPulse AI.

Todos os caminhos e parâmetros de execução vivem aqui, com valores
sensatos por padrão e sobrescrita por variáveis de ambiente (ou por um
arquivo ``.env`` na raiz do projeto — veja ``.env.example``).

Nenhum segredo ou credencial existe neste projeto; as variáveis abaixo
são apenas parâmetros operacionais (URL de coleta, limites e delays).
"""

from __future__ import annotations

import logging
import math
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

_logger = logging.getLogger("talentpulse")


def _env_int(
    nome: str,
    padrao: int,
    minimo: int | None = None,
    maximo: int | None = None,
) -> int:
    """Lê um inteiro de variável de ambiente; inválido/fora da faixa usa o padrão.

    Sem isso, um único valor inválido no .env (ex.:
    ``TALENTPULSE_MAX_PAGINAS=abc``) derrubava o ``import config`` — e
    ``config`` é importado por todos os scripts do projeto. A faixa
    (auditoria 13/12) impede também valores absurdos que o ``int()``
    aceita: páginas negativas, retenção negativa (apagaria tudo) ou
    tetos gigantes que anulam a proteção. O valor bruto nunca vai
    para o log (pode ser um segredo colado na variável errada).
    """
    valor = os.getenv(nome)
    if valor is None:
        return padrao
    try:
        numero = int(valor.strip())
    except ValueError:
        _logger.warning(
            "Valor inválido para %s; usando o padrão %d.", nome, padrao
        )
        return padrao
    if (minimo is not None and numero < minimo) or (
        maximo is not None and numero > maximo
    ):
        _logger.warning(
            "Valor fora da faixa [%s, %s] para %s; usando o padrão %d.",
            minimo,
            maximo,
            nome,
            padrao,
        )
        return padrao
    return numero


def _env_float(
    nome: str,
    padrao: float,
    minimo: float | None = None,
    maximo: float | None = None,
) -> float:
    """Lê um float de variável de ambiente; inválido/fora da faixa usa o padrão.

    ``nan``/``inf`` são recusados explicitamente: o ``float()`` os
    aceita, e um timeout/delay NaN ou infinito penduraria a coleta.
    """
    valor = os.getenv(nome)
    if valor is None:
        return padrao
    try:
        numero = float(valor.strip())
    except ValueError:
        _logger.warning(
            "Valor inválido para %s; usando o padrão %s.", nome, padrao
        )
        return padrao
    if not math.isfinite(numero) or (
        (minimo is not None and numero < minimo)
        or (maximo is not None and numero > maximo)
    ):
        _logger.warning(
            "Valor fora da faixa [%s, %s] para %s; usando o padrão %s.",
            minimo,
            maximo,
            nome,
            padrao,
        )
        return padrao
    return numero


def _env_bool(nome: str, padrao: bool = False) -> bool:
    """Lê um booleano de variável de ambiente (1/true/sim/yes = True)."""
    valor = os.getenv(nome)
    if valor is None:
        return padrao
    return valor.strip().lower() in ("1", "true", "sim", "yes")


def verificar_tamanho_arquivo(caminho, maximo_bytes: int | None = None) -> None:
    """Recusa arquivo acima do teto ANTES de o pandas o ler (A20).

    Um .xlsx gigante/corrompido não pode estourar a memória do
    processo que o lê (processamento, análise, dashboard, métricas).
    Levanta ``ValueError`` com o tamanho — o chamador já trata erro
    de leitura. Arquivo ausente não é erro aqui (o chamador decide).
    """
    limite = EXCEL_MAX_BYTES if maximo_bytes is None else maximo_bytes
    try:
        tamanho = Path(caminho).stat().st_size
    except OSError:
        return
    if tamanho > limite:
        raise ValueError(
            f"Arquivo '{caminho}' com {tamanho} bytes excede o teto de "
            f"{limite} bytes (TALENTPULSE_EXCEL_MAX_BYTES); leitura recusada."
        )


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
MAX_PAGINAS = _env_int("TALENTPULSE_MAX_PAGINAS", 3, minimo=1, maximo=50)

# O navegador roda sem janela por padrão; use TALENTPULSE_HEADLESS=false
# para acompanhar a coleta visualmente durante depuração.
HEADLESS = _env_bool("TALENTPULSE_HEADLESS", True)

# Pausas (em segundos) entre requisições — scraping educado: nunca
# bombardear o site; delays aleatórios dentro destes intervalos.
DELAY_DETALHE_MIN = _env_float(
    "TALENTPULSE_DELAY_DETALHE_MIN", 3.0, minimo=0.0, maximo=60.0
)
DELAY_DETALHE_MAX = _env_float(
    "TALENTPULSE_DELAY_DETALHE_MAX", 5.0, minimo=0.0, maximo=60.0
)
DELAY_LISTA_MIN = _env_float(
    "TALENTPULSE_DELAY_LISTA_MIN", 2.0, minimo=0.0, maximo=60.0
)
DELAY_LISTA_MAX = _env_float(
    "TALENTPULSE_DELAY_LISTA_MAX", 4.0, minimo=0.0, maximo=60.0
)
# Intervalo invertido no .env (min > max) é normalizado, não propagado.
if DELAY_DETALHE_MIN > DELAY_DETALHE_MAX:
    DELAY_DETALHE_MIN, DELAY_DETALHE_MAX = DELAY_DETALHE_MAX, DELAY_DETALHE_MIN
if DELAY_LISTA_MIN > DELAY_LISTA_MAX:
    DELAY_LISTA_MIN, DELAY_LISTA_MAX = DELAY_LISTA_MAX, DELAY_LISTA_MIN

# Timeout (s) da leitura do robots.txt. Sem timeout, um servidor que
# aceita a conexão e nunca responde pendura a coleta para sempre;
# se a leitura falhar, a coleta é recusada (fail-closed — ver
# coleta_dados.verificar_robots).
ROBOTS_TIMEOUT = _env_float(
    "TALENTPULSE_ROBOTS_TIMEOUT", 10.0, minimo=1.0, maximo=60.0
)

# Chrome (coleta_dados.criar_driver): o sandbox do Chrome só é
# desligado quando necessário — rodando como root (container) ou com
# TALENTPULSE_CHROME_NO_SANDBOX=true explícito. O ChromeDriver NÃO é
# baixado em runtime por padrão: aponte TALENTPULSE_CHROMEDRIVER_PATH
# para um driver instalado/pinado, ou deixe o Selenium Manager usar
# o driver já em cache/PATH (SE_OFFLINE). Só com
# TALENTPULSE_SELENIUM_MANAGER_DOWNLOAD=true o Selenium Manager pode
# baixar o driver na primeira execução.
CHROME_NO_SANDBOX = _env_bool("TALENTPULSE_CHROME_NO_SANDBOX", False)
CHROMEDRIVER_PATH = os.getenv("TALENTPULSE_CHROMEDRIVER_PATH", "")
SELENIUM_MANAGER_DOWNLOAD = _env_bool(
    "TALENTPULSE_SELENIUM_MANAGER_DOWNLOAD", False
)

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
USAR_APIS = _env_bool("TALENTPULSE_USAR_APIS", True)

# Fontes habilitadas, separadas por vírgula, na ordem de coleta.
FONTES_API = [
    fonte.strip()
    for fonte in os.getenv(
        "TALENTPULSE_FONTES_API", "arbeitnow,aidevjobs,adzuna"
    ).split(",")
    if fonte.strip()
]

# Timeout (s) por requisição às APIs de empregos.
API_TIMEOUT = _env_float(
    "TALENTPULSE_API_TIMEOUT", 20.0, minimo=1.0, maximo=120.0
)

# Tetos de payload das APIs (A20): corpo da resposta e itens por
# página. Sem teto, uma API comprometida/malformada devolve um corpo
# ilimitado e estoura a memória do pipeline.
API_MAX_BYTES = _env_int(
    "TALENTPULSE_API_MAX_BYTES", 5_000_000, minimo=10_000, maximo=50_000_000
)
API_MAX_ITENS_POR_PAGINA = _env_int(
    "TALENTPULSE_API_MAX_ITENS_POR_PAGINA", 1000, minimo=1, maximo=5000
)

# Teto de tamanho dos .xlsx lidos pelo pipeline/dashboard (A20).
EXCEL_MAX_BYTES = _env_int(
    "TALENTPULSE_EXCEL_MAX_BYTES", 50_000_000, minimo=100_000, maximo=500_000_000
)

# Páginas por fonte em cada coleta (Arbeitnow: 300 vagas/página;
# Adzuna e AI Dev Jobs: 50 por página).
API_MAX_PAGINAS = _env_int("TALENTPULSE_API_MAX_PAGINAS", 1, minimo=1, maximo=20)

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
DESIDENTIFICAR_DADOS = _env_bool("TALENTPULSE_DESIDENTIFICAR_DADOS", True)

# Prazo de retenção em dias: bruto (coleta) e processado (dashboard).
RETENCAO_BRUTO_DIAS = _env_int(
    "TALENTPULSE_RETENCAO_BRUTO_DIAS", 90, minimo=1, maximo=3650
)
RETENCAO_PROCESSADO_DIAS = _env_int(
    "TALENTPULSE_RETENCAO_PROCESSADO_DIAS", 365, minimo=1, maximo=3650
)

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
    nome_nivel = (level or os.getenv("TALENTPULSE_LOG_LEVEL") or "INFO").upper()
    nivel = getattr(logging, nome_nivel, logging.INFO)
    logging.basicConfig(
        level=nivel,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    return logging.getLogger("talentpulse")
