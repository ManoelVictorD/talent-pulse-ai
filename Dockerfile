# talent-pulse-ai — imagem do dashboard + pipeline (multi-stage, sem root)
#
# Build:
#   docker build -t talentpulse-ai .
# Dashboard (padrão — Streamlit em http://localhost:8501):
#   docker run --rm -p 8501:8501 -v "$PWD/data:/app/data" talentpulse-ai
#   # sem data/vagas_infojobs_processadas.xlsx o dashboard mostra o erro
#   # de "arquivo não encontrado" (gere os dados antes — ver abaixo).
# Pipeline (coleta → processamento → análise, no mesmo container):
#   docker run --rm -v "$PWD/data:/app/data" talentpulse-ai python coleta_dados.py
#   docker run --rm -v "$PWD/data:/app/data" talentpulse-ai python processamento_dados.py
#   docker run --rm -v "$PWD/data:/app/data" talentpulse-ai python analise_dados.py
#   # ou, numa só linha, o fluxo completo:
#   docker run --rm -v "$PWD/data:/app/data" talentpulse-ai \
#     sh -c "python coleta_dados.py && python processamento_dados.py && python analise_dados.py"
# Variáveis de ambiente (nunca vão para a imagem — monte o .env em runtime):
#   docker run --rm -p 8501:8501 --env-file .env -v "$PWD/data:/app/data" talentpulse-ai
#
# Notas de segurança:
# - Base fixada por tag E digest (python:3.12.16-slim-bookworm): builds
#   reproduzíveis; um digest diferente falha em vez de trocar a base
#   silenciosamente. O stage final roda `apt-get upgrade` (security
#   updates do bookworm) e atualiza pip/setuptools/wheel da base a
#   partir de requirements-bootstrap.txt (hashes, --require-hashes).
# - O app roda como usuário não-root (`talentpulse`, uid 10001).
# - O SBOM do pip (`pip/_vendor/bom.cdx.json`) é removido no build: o
#   pip recente lista ali o setuptools 70.3.0 (dependência de build do
#   próprio pip) e um scan Trivy o interpreta como pacote instalado —
#   falso positivo CVE-2025-47273 (ver o mesmo achado no
#   meu-bot-de-trading, AUDIT-FIX-REPORT.md). Nenhum setuptools 70.3.0
#   existe na imagem; o arquivo é só metadado do pip.
# - Nenhum segredo vai para a imagem: .env e data/ estão no
#   .dockerignore; a chave da Adzuna entra por --env-file em runtime.
# - O HEALTHCHECK usa o endpoint /_stcore/health do Streamlit.
#
# Limitação conhecida — sem Chrome na imagem: o fallback de scraping
# (Selenium) precisa de Chrome, que não está instalado aqui (a imagem
# ficaria muito maior e o Chrome do Debian precisa de configuração
# extra). Dentro do container, a coleta roda em modo API (padrão —
# TALENTPULSE_USAR_APIS=true); se as APIs não devolverem vagas, o
# scraper falha sem Chrome em vez de coletar. Para coletar via
# Infojobs, rode coleta_dados.py fora do container (ver README) ou
# estenda esta imagem com o Chrome. Ver docs/fontes-de-dados.md e
# docs/agendamento-airflow.md (o container do Airflow também não tem
# Chrome, pela mesma razão).

# ---------------------------------------------------------------------------
# Stage 1 — builder: instala as dependências num venv isolado.
# ---------------------------------------------------------------------------
FROM python:3.12.16-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64 AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build

# Ferramentas de build (só neste stage; não vão para a imagem final).
# O gcc é ferramenta de build descartável (não entra na imagem final);
# fixar a versão do Debian o tornaria quebradiço a cada security update
# do bookworm, sem ganho de segurança.
# hadolint ignore=DL3008
RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt requirements.lock requirements-bootstrap.txt .
# Remove o SBOM do pip (`pip/_vendor/bom.cdx.json`, CycloneDX): ver o
# comentário no cabeçalho (falso positivo CVE-2025-47273 no Trivy).
# O upgrade de pip/setuptools/wheel usa requirements-bootstrap.txt com
# --require-hashes: o Scorecard (PinnedDependenciesID) marca qualquer
# `pip install` sem hash no Dockerfile (alertas #29/#31, 09/12/2026) —
# o pipx não é avaliado pelo check, mas aqui é pip mesmo, então o pin
# por hash é obrigatório.
RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --require-hashes -r requirements-bootstrap.txt \
    && /opt/venv/bin/pip install --require-hashes -r requirements.lock \
    && rm -f /opt/venv/lib/python3.12/site-packages/pip/_vendor/bom.cdx.json

# ---------------------------------------------------------------------------
# Stage 2 — runtime: só o venv pronto + o código do projeto.
# ---------------------------------------------------------------------------
FROM python:3.12.16-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_SERVER_ADDRESS=0.0.0.0 \
    STREAMLIT_SERVER_PORT=8501

WORKDIR /app

# Atualiza os pacotes Debian da base (a imagem fixada por digest traz
# versões com CVEs já corrigidos no bookworm-security) e as cópias de
# pip/setuptools/wheel da imagem base (/usr/local), a partir de
# requirements-bootstrap.txt com --require-hashes (mesmo motivo do
# stage builder: `pip install` sem hash é marcado pelo Scorecard).
# O venv copiado do builder já vem com as versões pinadas de
# requirements.txt. Remove ainda o SBOM do pip da base (`bom.cdx.json`,
# ver comentário no stage builder). Tudo como root, antes do USER
# talentpulse.
COPY requirements-bootstrap.txt /tmp/requirements-bootstrap.txt
RUN apt-get update \
    && apt-get upgrade -y \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir --require-hashes -r /tmp/requirements-bootstrap.txt \
    && rm -f /tmp/requirements-bootstrap.txt \
    && rm -f /usr/local/lib/python3.12/site-packages/pip/_vendor/bom.cdx.json

# Usuário não-root (uid fixo, sem shell de login).
RUN groupadd --system --gid 10001 talentpulse \
    && useradd --system --uid 10001 --gid talentpulse --no-log-init \
       --home-dir /app --shell /usr/sbin/nologin talentpulse \
    && mkdir -p /app/data \
    && chown -R talentpulse:talentpulse /app

COPY --from=builder /opt/venv /opt/venv
COPY --chown=talentpulse:talentpulse analise_dados.py coleta_dados.py \
    config.py dashboard_app.py fontes_api.py lucide_icons.py \
    metricas.py privacidade.py processamento_dados.py ./
# Configuração do servidor Streamlit (XSRF, limite de upload, sem
# telemetria — ver .streamlit/config.toml). O .dockerignore NÃO exclui
# mais o .streamlit/ por causa desta cópia.
COPY --chown=talentpulse:talentpulse .streamlit/ ./.streamlit/
COPY --chown=talentpulse:talentpulse .env.example ./

USER talentpulse

EXPOSE 8501

# O Streamlit demora a subir (importa pandas/plotly); start-period
# generoso para não marcar o container como doente na primeira subida.
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD ["python", "-c", "import sys, urllib.request; sys.exit(0 if urllib.request.urlopen('http://localhost:8501/_stcore/health', timeout=5).status == 200 else 1)"]

# Os dados vivem em /app/data (volume): sem o Excel processado, o
# dashboard abre mas mostra o erro de arquivo não encontrado — gere os
# dados antes com o pipeline (ver o cabeçalho) ou monte o data/ local.
CMD ["streamlit", "run", "dashboard_app.py"]

