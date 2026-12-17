"""Fontes de dados via APIs públicas de empregos.

Complemento (e, quando devolvem vagas, substituto) da raspagem do
Infojobs em ``coleta_dados.py`` — dados estruturados, sem navegador e
sem depender do layout HTML de um site.

Fontes implementadas (verificadas em 2026-12-05 — ver
``docs/fontes-de-dados.md``):

- **Arbeitnow** (``https://www.arbeitnow.com/api/job-board-api``) —
  sem chave, 300 vagas por página, sem busca por palavra-chave no
  servidor (o filtro por palavra-chave é feito aqui, no cliente).
- **AI Dev Jobs** (``https://aidevboard.com/api/v1/jobs``) — sem chave
  para leitura pública (throttle por IP por hora), com busca ``q``.
- **Adzuna** (``https://api.adzuna.com/v1/api/jobs/br/search/{pagina}``)
  — CORREÇÃO ao plano original: NÃO é sem chave. Conta gratuita
  fornece ``app_id`` + ``app_key`` (ver ``.env.example``); sem as
  chaves a fonte é pulada com aviso, nunca com erro.

Todas as fontes devolvem o mesmo esquema do dataset bruto
(``config.COLUNAS_BRUTAS`` + ``fonte``), para que processamento,
análise e dashboard não distingam a origem. O scraper continua como
fallback: ``coleta_dados.main()`` só o usa quando as APIs não
devolvem nenhuma vaga.

Uso:
    python fontes_api.py            # coleta das APIs e salva o bruto
"""

from __future__ import annotations

import html as html_lib
import json
import logging
import urllib.parse
import re
import sys
from datetime import datetime, timezone

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

import config

logger = config.setup_logging()

# Sessão com retentativas: o egress da VM (proxy) fecha conexões de
# forma intermitente ("Remote end closed connection") — sem retry, uma
# falha transitória zerava a fonte inteira. 3 tentativas com backoff
# (1s, 2s) só para GET; erros 429/5xx também são retomados.
_SESSAO: requests.Session | None = None


def _criar_sessao() -> requests.Session:
    sessao = requests.Session()
    retry = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",),
    )
    adaptador = HTTPAdapter(max_retries=retry)
    sessao.mount("https://", adaptador)
    sessao.mount("http://", adaptador)
    return sessao


def _http_get_padrao(*args, **kwargs):
    global _SESSAO
    if _SESSAO is None:
        _SESSAO = _criar_sessao()
    # stream=True: o corpo é lido em pedaços por _payload_json, com
    # teto de bytes — sem isso o requests baixa o corpo inteiro antes
    # de qualquer conferência (A20).
    kwargs.setdefault("stream", True)
    return _SESSAO.get(*args, **kwargs)


# ---------------------------------------------------------------------------
# Redação de segredos em mensagens de erro/log (auditoria 13/12)
# ---------------------------------------------------------------------------
# A Adzuna recebe app_id/app_key como query params; a mensagem do
# raise_for_status() inclui a URL inteira — sem redação, a chave real
# caía no log do pipeline/Airflow. Toda exceção logada passa por aqui.
_PADRAO_PARAM_SECRETO = re.compile(
    r"((?:app_id|app_key|api_key|apikey|access_token|token|password|secret)=)"
    r"[^&\s'\"]+",
    re.IGNORECASE,
)
_PADRAO_USERINFO = re.compile(r"(://)[^/@\s:]+:[^/@\s]+@")


def _redigir(texto, segredos=()) -> str:
    """Remove segredos conhecidos e parâmetros sensíveis de um texto."""
    resultado = str(texto)
    for segredo in segredos:
        if segredo:
            resultado = resultado.replace(str(segredo), "<redigido>")
    resultado = _PADRAO_PARAM_SECRETO.sub(r"\1<redigido>", resultado)
    resultado = _PADRAO_USERINFO.sub(r"\1<redigido>@", resultado)
    return resultado


def _erro_seguro(exc: BaseException, segredos=()) -> str:
    """Texto da exceção pronto para log, sem chave/segredo."""
    return _redigir(f"{type(exc).__name__}: {exc}", segredos)


def _payload_json(resposta):
    """Lê o JSON da resposta com teto de bytes (A20).

    Resposta real (requests, stream=True): lê em pedaços e recusa
    acima de ``config.API_MAX_BYTES`` sem baixar o resto. Resposta
    falsa de teste (sem ``iter_content``): cai para ``.json()``.
    """
    cabecalhos = getattr(resposta, "headers", None) or {}
    try:
        declarado = int(cabecalhos.get("Content-Length"))
    except (TypeError, ValueError):
        declarado = None
    if declarado is not None and declarado > config.API_MAX_BYTES:
        raise ValueError(
            f"Payload de {declarado} bytes excede o teto de "
            f"{config.API_MAX_BYTES} bytes; fonte recusada."
        )
    iter_content = getattr(resposta, "iter_content", None)
    if not callable(iter_content):
        return resposta.json()
    pedacos: list[bytes] = []
    total = 0
    try:
        for pedaco in iter_content(chunk_size=65536):
            if not pedaco:
                continue
            total += len(pedaco)
            if total > config.API_MAX_BYTES:
                raise ValueError(
                    f"Payload excede o teto de {config.API_MAX_BYTES} "
                    "bytes; fonte recusada."
                )
            pedacos.append(pedaco)
    finally:
        fechar = getattr(resposta, "close", None)
        if callable(fechar):
            fechar()
    return json.loads(b"".join(pedacos))


def _itens(payload, chave: str, fonte: str) -> list:
    """Lista de itens do payload; qualquer outro tipo vira lista vazia.

    Item malformado não derruba a fonte (auditoria 13/12): ``jobs``
    como dict/string/null, ou payload que não é dict, só rende zero
    itens daquela página. A lista também é cortada no teto por
    página (A20).
    """
    if not isinstance(payload, dict):
        logger.warning("%s: payload não é um objeto JSON; página ignorada.", fonte)
        return []
    itens = payload.get(chave)
    if not isinstance(itens, list):
        if itens is not None:
            logger.warning(
                "%s: campo %r não é uma lista (tipo %s); página ignorada.",
                fonte,
                chave,
                type(itens).__name__,
            )
        return []
    if len(itens) > config.API_MAX_ITENS_POR_PAGINA:
        logger.warning(
            "%s: página com %d itens cortada no teto de %d.",
            fonte,
            len(itens),
            config.API_MAX_ITENS_POR_PAGINA,
        )
        itens = itens[: config.API_MAX_ITENS_POR_PAGINA]
    return itens


def _dict_ou_vazio(valor) -> dict:
    """Dict aninhado da API (company/location); outro tipo vira {}."""
    return valor if isinstance(valor, dict) else {}

ARBEITNOW_URL = "https://www.arbeitnow.com/api/job-board-api"
AIDEVJOBS_URL = "https://aidevboard.com/api/v1/jobs"
ADZUNA_URL_TEMPLATE = "https://api.adzuna.com/v1/api/jobs/{pais}/search/{pagina}"

# Arbeitnow não tem busca por palavra-chave no servidor: o filtro é
# feito aqui, no título + descrição (case-insensitive).
ARBEITNOW_PALAVRAS_CHAVE = (
    "developer",
    "software",
    "engineer",
    "programador",
    "programadora",
    "desenvolvedor",
    "desenvolvedora",
)

# User-Agent das APIs: curto e sem caracteres especiais. O User-Agent
# completo de config.py ("talent-pulse-ai/1.0 (projeto educacional...;
# +https://...)") é rejeitado pelo proxy de egresso desta VM (a conexão
# é fechada antes da resposta) — verificado em 2026-12-05. O UA do
# scraper (Selenium/Chrome) não passa por aqui e continua o de config.
HEADERS = {"User-Agent": "talent-pulse-ai/1.0"}


def _data_coleta(timestamp_unix: int | float | None = None) -> str:
    """Data de coleta no formato do dataset bruto (``%Y-%m-%d %H:%M:%S``).

    Sem argumento, usa agora (UTC); com timestamp Unix, converte.
    """
    if timestamp_unix:
        try:
            # A Arbeitnow devolve o timestamp como string ("1796508035").
            dt = datetime.fromtimestamp(float(timestamp_unix), tz=timezone.utc)
        except (OverflowError, OSError, ValueError, TypeError):
            dt = datetime.now(timezone.utc)
    else:
        dt = datetime.now(timezone.utc)
    return dt.astimezone().strftime("%Y-%m-%d %H:%M:%S")


def _limpar_html(texto: str | None) -> str:
    """Remove tags HTML (a descrição da Arbeitnow vem em HTML).

    A descrição pode vir com o HTML *escapado* (``&lt;span ...&gt;``):
    o escape é desfeito ANTES de extrair o texto — senão os atributos
    (ex.: ``data-ccp-props`` com IDs numéricos) sobrevivem como texto
    e poluem o dataset (e viram falsos positivos de telefone).
    """
    if not isinstance(texto, str) or not texto:
        return "N/A"
    for _ in range(2):  # até 2 níveis de escape (&amp;lt;...)
        desescapado = html_lib.unescape(texto)
        if desescapado == texto:
            break
        texto = desescapado
    soup = BeautifulSoup(texto, "html.parser")
    for tag in soup(["script", "style"]):
        tag.decompose()
    limpo = " ".join(soup.get_text(separator=" ").split())
    return limpo if limpo else "N/A"


def _texto(valor, padrao: str = "N/A", maximo: int = 500) -> str:
    # Container (dict/list) vindo da API não vira repr no dataset:
    # é campo malformado e cai para o padrão. O teto de tamanho
    # impede um campo gigante de inflar o dataset (A20).
    if valor is None or isinstance(valor, (dict, list, tuple, set)):
        return padrao
    texto = str(valor).strip()
    if not texto:
        return padrao
    return texto[:maximo]


def _link_seguro(valor) -> str:
    """Só http/https com host e sem userinfo é link de vaga.

    O link vem da API (influência externa) e depois vira LinkColumn
    clicável no dashboard: ``javascript:``/``data:``/userinfo
    (``https://`` + ``site-confiavel`` + ``@evil.example`` (userinfo disfarçado)) nunca são salvos.
    """
    if not isinstance(valor, str):
        return "N/A"
    candidato = valor.strip()
    try:
        partes = urllib.parse.urlparse(candidato)
    except ValueError:
        return "N/A"
    if (
        partes.scheme not in ("http", "https")
        or not partes.hostname
        or partes.username
        or partes.password
    ):
        return "N/A"
    return candidato[:2000]


def _vaga(
    titulo: object,
    empresa: object,
    localizacao: object,
    link: object,
    resumo: object,
    fonte: str,
    data_coleta: str | None = None,
) -> dict:
    return {
        "titulo": _texto(titulo),
        "empresa": _texto(empresa),
        "localizacao": _texto(localizacao),
        "link": _link_seguro(link),
        "resumo": _texto(resumo, "Resumo não encontrado.", maximo=20_000),
        "data_coleta": data_coleta or _data_coleta(),
        "fonte": fonte,
    }


# ---------------------------------------------------------------------------
# Arbeitnow — sem chave
# ---------------------------------------------------------------------------
def _arbeitnow_e_relevante(titulo: str, descricao: str) -> bool:
    texto = f"{titulo} {descricao}".lower()
    return any(palavra in texto for palavra in ARBEITNOW_PALAVRAS_CHAVE)


def coletar_arbeitnow(
    max_paginas: int = 1,
    http_get=None,
) -> list[dict]:
    """Coleta vagas da Arbeitnow (sem chave), filtradas por palavra-chave.

    ``http_get`` é injetável para testes (padrão: ``requests.get``).
    Erro de rede/HTTP devolve lista vazia e registra aviso — nunca
    levanta exceção para o chamador.
    """
    get = http_get or _http_get_padrao
    vagas: list[dict] = []
    for pagina in range(1, max_paginas + 1):
        try:
            resposta = get(
                ARBEITNOW_URL,
                params={"page": pagina},
                headers=HEADERS,
                timeout=config.API_TIMEOUT,
            )
            resposta.raise_for_status()
            payload = _payload_json(resposta)
        except Exception as exc:  # noqa: BLE001 - rede/HTTP/JSON
            logger.warning(
                "Arbeitnow (página %d) falhou: %s", pagina, _erro_seguro(exc)
            )
            break
        itens = _itens(payload, "data", "Arbeitnow")
        if not itens:
            break
        for item in itens:
            # Teste adversário (A21, 2026-12-07): a API pode devolver
            # item que não é dict (null, string) — sem este guarda, o
            # ``item.get`` abaixo levantava AttributeError e derrubava
            # a coleta inteira por causa de um item malformado.
            if not isinstance(item, dict):
                logger.warning(
                    "Arbeitnow: item inválido ignorado (tipo %s).",
                    type(item).__name__,
                )
                continue
            try:
                titulo = _texto(item.get("title"))
                descricao = _limpar_html(item.get("description"))
                if not _arbeitnow_e_relevante(titulo, descricao):
                    continue
                vagas.append(
                    _vaga(
                        titulo=titulo,
                        empresa=item.get("company_name"),
                        localizacao=item.get("location"),
                        link=item.get("url"),
                        resumo=descricao,
                        fonte="arbeitnow",
                        data_coleta=_data_coleta(item.get("created_at")),
                    )
                )
            except Exception as exc:  # noqa: BLE001 - item malformado não derruba a fonte
                logger.warning(
                    "Arbeitnow: item malformado ignorado (%s).",
                    _erro_seguro(exc),
                )
                continue
        # Fim da paginação: a API devolve links.next == null.
        # ``links`` malformado (string/lista) encerra a paginação.
        links = _dict_ou_vazio(payload.get("links")) if isinstance(payload, dict) else {}
        if not links.get("next"):
            break
    logger.info("Arbeitnow: %d vagas relevantes.", len(vagas))
    return vagas


# ---------------------------------------------------------------------------
# AI Dev Jobs (aidevboard.com) — sem chave para leitura pública
# ---------------------------------------------------------------------------
def coletar_aidevjobs(
    consulta: str = "developer",
    max_paginas: int = 1,
    por_pagina: int = 50,
    http_get=None,
) -> list[dict]:
    """Coleta vagas de AI/ML da AI Dev Jobs (sem chave, throttle por IP)."""
    get = http_get or _http_get_padrao
    vagas: list[dict] = []
    for pagina in range(1, max_paginas + 1):
        try:
            resposta = get(
                AIDEVJOBS_URL,
                params={
                    "q": consulta,
                    "page": pagina,
                    "per_page": por_pagina,
                    "limit": por_pagina,
                },
                headers=HEADERS,
                timeout=config.API_TIMEOUT,
            )
            resposta.raise_for_status()
            payload = _payload_json(resposta)
        except Exception as exc:  # noqa: BLE001 - rede/HTTP/JSON
            logger.warning(
                "AI Dev Jobs (página %d) falhou: %s", pagina, _erro_seguro(exc)
            )
            break
        itens = _itens(payload, "jobs", "AI Dev Jobs")
        if not itens:
            break
        for item in itens:
            if not isinstance(item, dict):
                logger.warning(
                    "AI Dev Jobs: item inválido ignorado (tipo %s).",
                    type(item).__name__,
                )
                continue
            try:
                vagas.append(
                    _vaga(
                        titulo=item.get("title"),
                        empresa=item.get("company_name"),
                        localizacao=item.get("location"),
                        link=item.get("apply_url") or item.get("url"),
                        resumo=item.get("description"),
                        fonte="aidevjobs",
                        data_coleta=_data_coleta(),
                    )
                )
            except Exception as exc:  # noqa: BLE001 - item malformado não derruba a fonte
                logger.warning(
                    "AI Dev Jobs: item malformado ignorado (%s).",
                    _erro_seguro(exc),
                )
                continue
        if not (isinstance(payload, dict) and payload.get("has_next")):
            break
    logger.info("AI Dev Jobs: %d vagas.", len(vagas))
    return vagas


# ---------------------------------------------------------------------------
# Adzuna — conta gratuita (app_id + app_key); pulada sem as chaves
# ---------------------------------------------------------------------------
def coletar_adzuna(
    app_id: str | None = None,
    app_key: str | None = None,
    consulta: str = "desenvolvedor software",
    pais: str = "br",
    max_paginas: int = 1,
    por_pagina: int = 50,
    http_get=None,
) -> list[dict]:
    """Coleta vagas da Adzuna (Brasil por padrão).

    Sem ``app_id``/``app_key`` (variáveis ``TALENTPULSE_ADZUNA_APP_ID`` /
    ``TALENTPULSE_ADZUNA_APP_KEY`` — cadastro gratuito em
    developer.adzuna.com), a fonte é pulada com aviso.
    """
    app_id = app_id or config.ADZUNA_APP_ID
    app_key = app_key or config.ADZUNA_APP_KEY
    if not app_id or not app_key:
        logger.warning(
            "Adzuna pulada: configure TALENTPULSE_ADZUNA_APP_ID e "
            "TALENTPULSE_ADZUNA_APP_KEY (cadastro gratuito em "
            "developer.adzuna.com) para habilitá-la."
        )
        return []
    get = http_get or _http_get_padrao
    vagas: list[dict] = []
    for pagina in range(1, max_paginas + 1):
        url = ADZUNA_URL_TEMPLATE.format(pais=pais, pagina=pagina)
        try:
            resposta = get(
                url,
                params={
                    "app_id": app_id,
                    "app_key": app_key,
                    "what": consulta,
                    "results_per_page": por_pagina,
                    "content-type": "application/json",
                },
                headers=HEADERS,
                timeout=config.API_TIMEOUT,
            )
            resposta.raise_for_status()
            payload = _payload_json(resposta)
        except Exception as exc:  # noqa: BLE001 - rede/HTTP/JSON
            # A URL do erro HTTP carrega app_id/app_key: só a versão
            # redigida vai para o log (auditoria 13/12).
            logger.warning(
                "Adzuna (página %d) falhou: %s",
                pagina,
                _erro_seguro(exc, segredos=(app_id, app_key)),
            )
            break
        itens = _itens(payload, "results", "Adzuna")
        if not itens:
            break
        for item in itens:
            if not isinstance(item, dict):
                logger.warning(
                    "Adzuna: item inválido ignorado (tipo %s).",
                    type(item).__name__,
                )
                continue
            try:
                empresa = _dict_ou_vazio(item.get("company"))
                localizacao = _dict_ou_vazio(item.get("location"))
                vagas.append(
                    _vaga(
                        titulo=item.get("title"),
                        empresa=empresa.get("display_name"),
                        localizacao=localizacao.get("display_name"),
                        link=item.get("redirect_url"),
                        resumo=_limpar_html(item.get("description")),
                        fonte="adzuna",
                        data_coleta=_data_coleta(),
                    )
                )
            except Exception as exc:  # noqa: BLE001 - item malformado não derruba a fonte
                logger.warning(
                    "Adzuna: item malformado ignorado (%s).",
                    _erro_seguro(exc, segredos=(app_id, app_key)),
                )
                continue
    logger.info("Adzuna: %d vagas.", len(vagas))
    return vagas


# ---------------------------------------------------------------------------
# Orquestração: todas as fontes, com dedup por link
# ---------------------------------------------------------------------------
COLETORES = {
    "arbeitnow": lambda **kw: coletar_arbeitnow(
        max_paginas=kw.get("max_paginas", config.API_MAX_PAGINAS)
    ),
    "aidevjobs": lambda **kw: coletar_aidevjobs(
        consulta=kw.get("consulta_aidevjobs", config.AIDEVJOBS_CONSULTA),
        max_paginas=kw.get("max_paginas", config.API_MAX_PAGINAS),
    ),
    "adzuna": lambda **kw: coletar_adzuna(
        consulta=kw.get("consulta_adzuna", config.ADZUNA_CONSULTA),
        pais=kw.get("pais_adzuna", config.ADZUNA_PAIS),
        max_paginas=kw.get("max_paginas", config.API_MAX_PAGINAS),
    ),
}


def dedup_por_link(vagas: list[dict]) -> list[dict]:
    """Remove duplicatas por link (primeira ocorrência vence)."""
    vistos: set[str] = set()
    unicas: list[dict] = []
    for vaga in vagas:
        link = vaga.get("link", "")
        if link and link != "N/A" and link in vistos:
            continue
        vistos.add(link)
        unicas.append(vaga)
    return unicas


def coletar_vagas_api(
    fontes: list[str] | None = None,
    **kwargs,
) -> list[dict]:
    """Coleta de todas as fontes habilitadas e devolve vagas deduplicadas.

    Uma fonte que falha (rede, HTTP, JSON) só perde as suas vagas — as
    demais continuam. Devolve [] quando nenhuma fonte retorna nada; o
    chamador decide o fallback (o scraper, em ``coleta_dados.main()``).
    """
    nomes = fontes or config.FONTES_API
    todas: list[dict] = []
    for nome in nomes:
        coletor = COLETORES.get(nome)
        if coletor is None:
            logger.warning("Fonte desconhecida ignorada: %r", nome)
            continue
        try:
            todas.extend(coletor(**kwargs))
        except Exception as exc:  # noqa: BLE001 - uma fonte nunca derruba as outras
            logger.warning("Fonte %s falhou: %s", nome, _erro_seguro(exc))
    unicas = dedup_por_link(todas)
    logger.info(
        "APIs: %d vagas (%d antes da dedup por link).", len(unicas), len(todas)
    )
    return unicas


def main() -> int:
    """Coleta das APIs e salva o bruto (mesmo arquivo do scraper)."""
    import pandas as pd

    logger.info("Coletando vagas das APIs de empregos...")
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    vagas = coletar_vagas_api()
    df = pd.DataFrame(vagas, columns=config.COLUNAS_BRUTAS)
    # Retenção do bruto (LGPD) aplicada já na gravação: vaga com data
    # além do prazo (ou sem data válida) não entra no arquivo bruto.
    from privacidade import aplicar_retencao

    df, _removidos = aplicar_retencao(df, dias=config.RETENCAO_BRUTO_DIAS)
    # Gravação segura (CWE-1236): ver processamento_dados.salvar_excel_seguro.
    from processamento_dados import salvar_excel_seguro

    salvar_excel_seguro(df, config.ARQUIVO_BRUTO)
    logger.info(
        "Dados brutos (APIs) salvos em '%s'. Total: %d vagas.",
        config.ARQUIVO_BRUTO,
        len(df),
    )
    if not vagas:
        logger.warning(
            "Nenhuma vaga das APIs. Verifique a rede e, para a Adzuna, "
            "as chaves em .env. O scraper (coleta_dados.py) é o fallback."
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
