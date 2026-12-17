"""Coleta de vagas de Desenvolvedor Software no Infojobs.

Fluxo (desde P1, as APIs de empregos vêm primeiro — ver fontes_api.py):
    1. Tenta as APIs de empregos (Arbeitnow, AI Dev Jobs, Adzuna).
    2. Se nenhuma devolver vagas, usa o scraper abaixo (fallback).
    3. Verifica o robots.txt do site e só acessa URLs permitidas.
    4. Abre a página de resultados com Selenium (headless por padrão).
    5. Extrai os cards de vagas (título, empresa, localização, link).
    6. Visita a página de detalhes de cada vaga para extrair o resumo.
    7. Salva tudo em ``data/vagas_infojobs_brutas.xlsx``.

Scraping educado: respeita robots.txt, usa User-Agent identificado,
pausas aleatórias entre requisições e limite configurável de páginas
(ver ``config.py`` / ``.env.example``).

Uso:
    python coleta_dados.py
"""

from __future__ import annotations

import ipaddress
import os
import random
import socket
import sys
import time
import urllib.parse
import urllib.request
import urllib.robotparser
from datetime import datetime
from typing import Any

import pandas as pd
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

import requests

import config

logger = config.setup_logging()

# Seletores da página de resultados do Infojobs. Se o site mudar o layout,
# estes são os únicos pontos a ajustar — o restante do código não depende
# de classes específicas.
SELETOR_CARDS: tuple[str, dict[str, Any]] = ("div", {"class": "js_rowCard"})
SELETOR_LINK_TITULO = ("a", {"class": "text-decoration-none"})
SELETOR_TITULO_H2 = ("h2", {"class": "h3 font-weight-bold text-body mb-8"})
SELETOR_EMPRESA = ("div", {"class": "text-body"})
SELETOR_LOCALIZACAO = ("div", {"class": "small text-medium mr-24"})

# Seletores da descrição na página de detalhes, em ordem de preferência.
SELETORES_DESCRICAO: list[tuple[str, dict[str, Any]]] = [
    ("p", {"class": "mb-16 text-break white-space-pre-line"}),
    ("div", {"class": "my-24 text-medium white-space-pre-line"}),
    ("div", {"class": "box-body text-body"}),
    ("div", {"class": "vacancy-description"}),
]

RESUMO_NAO_ENCONTRADO = "Resumo não encontrado."
RESUMO_ERRO = "Erro ao carregar resumo."
RESUMO_BLOQUEADO_ROBOTS = "Resumo não disponível (robots.txt)."


def verificar_robots(url_base: str) -> urllib.robotparser.RobotFileParser:
    """Lê o robots.txt do site (uma vez por execução), com timeout.

    Fail-closed (auditoria 13/12): se o robots.txt não puder ser
    baixado (rede, timeout, corpo gigante), a coleta é RECUSADA —
    sem o arquivo não há como saber o que o site permite, e o
    comportamento antigo (prosseguir) coletava contra a vontade do
    site justamente quando ele estava com problema. A leitura tem
    timeout (``config.ROBOTS_TIMEOUT``) e teto de bytes: o
    ``parser.read()`` do stdlib não tem nenhum dos dois e podia
    pendurar a coleta para sempre.
    """
    parser = urllib.robotparser.RobotFileParser()
    parser.set_url(config.INFOJOBS_ROBOTS_URL)
    try:
        # Allowlist estrita antes da requisição (auditoria integral 13/12 —
        # Bandit B310/Semgrep dynamic-urllib): só https no host oficial,
        # sem userinfo; qualquer desvio recusa a coleta (fail-closed).
        partes = urllib.parse.urlsplit(config.INFOJOBS_ROBOTS_URL)
        if (
            partes.scheme != "https"
            or partes.hostname != "www.infojobs.com.br"
            or partes.username
            or partes.password
        ):
            raise ValueError("URL de robots.txt fora da allowlist")
        if config.INFOJOBS_ROBOTS_URL != "https://www.infojobs.com.br/robots.txt":
            raise ValueError("URL de robots.txt fora da allowlist")
        # requests em vez de urlopen (verificação final r2 13/12): o
        # urlopen aceita esquema file:// e o Semgrep/Bandit (B310)
        # sinalizam mesmo com URL literal validada (alerta #49, CI
        # vermelho). O requests só fala http/https; a URL continua
        # literal e a allowlist acima continua fail-closed. Mesmo
        # padrão já usado em metricas.py.
        with requests.get(
            "https://www.infojobs.com.br/robots.txt",
            headers={"User-Agent": config.USER_AGENT},
            timeout=config.ROBOTS_TIMEOUT,
            stream=True,
        ) as resposta:
            resposta.raise_for_status()
            partes_corpo = []
            total = 0
            for pedaco in resposta.iter_content(chunk_size=65_536):
                partes_corpo.append(pedaco)
                total += len(pedaco)
                if total > 512_000:
                    break
            corpo = b"".join(partes_corpo)
        if len(corpo) > 512_000:
            raise ValueError("robots.txt excede 512 KB")
        parser.parse(corpo.decode("utf-8", errors="replace").splitlines())
        logger.info("robots.txt lido de %s", config.INFOJOBS_ROBOTS_URL)
    except Exception as exc:  # noqa: BLE001 - indisponibilidade de rede
        logger.warning(
            "Não foi possível ler o robots.txt (%s); coleta recusada (fail-closed).",
            type(exc).__name__,
        )
        parser.parse(["User-agent: *", "Disallow: /"])
    if not parser.can_fetch("*", url_base):
        logger.warning("robots.txt NÃO permite a coleta da página de resultados.")
    return parser


def _rodando_como_root() -> bool:
    return hasattr(os, "geteuid") and os.geteuid() == 0


def criar_driver() -> webdriver.Chrome:
    """Cria o ChromeDriver com modo headless e User-Agent identificado.

    Sandbox do Chrome (auditoria 13/12): ``--no-sandbox`` só entra
    quando necessário — rodando como root (container, onde o sandbox
    não sobe) ou com ``TALENTPULSE_CHROME_NO_SANDBOX=true`` explícito.
    No uso normal o sandbox fica LIGADO: o navegador visita páginas
    não confiáveis e é a primeira linha de contenção.

    Driver sem download em runtime: com
    ``TALENTPULSE_CHROMEDRIVER_PATH`` usa esse binário pinado; sem
    ele, o Selenium Manager resolve o driver já em cache/PATH com
    ``SE_OFFLINE=true`` (nada é baixado). Download pelo Selenium
    Manager só com ``TALENTPULSE_SELENIUM_MANAGER_DOWNLOAD=true``.
    O antigo webdriver-manager baixava e executava um binário fora
    de qualquer pin/hash do lockfile — removido das dependências.
    """
    opcoes = ChromeOptions()
    if config.HEADLESS:
        opcoes.add_argument("--headless=new")
    opcoes.add_argument(f"--user-agent={config.USER_AGENT}")
    opcoes.add_argument("--window-size=1920,1080")
    opcoes.add_argument("--disable-gpu")
    if config.CHROME_NO_SANDBOX or _rodando_como_root():
        opcoes.add_argument("--no-sandbox")
    opcoes.add_argument("--disable-dev-shm-usage")
    if config.CHROMEDRIVER_PATH:
        if not os.path.isfile(config.CHROMEDRIVER_PATH) or not os.access(
            config.CHROMEDRIVER_PATH, os.X_OK
        ):
            raise RuntimeError(
                "TALENTPULSE_CHROMEDRIVER_PATH não aponta para um "
                "executável: instale/pine o ChromeDriver ou limpe a "
                "variável para usar o Selenium Manager offline."
            )
        servico = ChromeService(executable_path=config.CHROMEDRIVER_PATH)
        return webdriver.Chrome(service=servico, options=opcoes)
    if not config.SELENIUM_MANAGER_DOWNLOAD:
        # Respeita um SE_OFFLINE já definido pelo operador.
        os.environ.setdefault("SE_OFFLINE", "true")
    return webdriver.Chrome(options=opcoes)


def fechar_popup_confirmacao(driver: webdriver.Chrome) -> None:
    """Clica no botão 'Confirmar' se o popup de confirmação aparecer."""
    try:
        botao = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable(
                (By.XPATH, "//button[contains(text(), 'Confirmar')]")
            )
        )
        botao.click()
        logger.info("Popup de confirmação fechado.")
        time.sleep(2)
    except TimeoutException:
        logger.info("Popup de confirmação não apareceu; prosseguindo.")
    except Exception as exc:  # noqa: BLE001 - o popup é opcional, nunca pode travar a coleta
        logger.warning("Não foi possível fechar o popup (%s); prosseguindo.", exc)


def _hosts_detalhe_permitidos() -> set[str]:
    """Hosts que o navegador pode visitar: só o Infojobs (e o host
    configurado em TALENTPULSE_URL, se https). Link de detalhe/próxima
    página fora daí — mesmo público — não é visitado."""
    hosts = {"infojobs.com.br", "www.infojobs.com.br"}
    try:
        partes = urllib.parse.urlparse(config.INFOJOBS_URL_BASE)
    except ValueError:
        partes = None
    if partes is not None and partes.scheme == "https" and partes.hostname:
        hosts.add(partes.hostname.rstrip(".").lower())
    return hosts


def _ip_publico(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return ip.is_global and not (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_reserved
        or ip.is_multicast
        or ip.is_unspecified
    )


def _link_detalhe_permitido(link: str, resolver=None) -> bool:
    """Devolve True só para links de detalhe que o navegador pode visitar.

    O link vem do HTML raspado (influência do site). Camadas
    (auditoria 13/12 — SSRF por DNS/porta):
    1. só ``https``, sem userinfo, porta ausente ou 443;
    2. host na allowlist do Infojobs (nada de host arbitrário, nem
       público — o detalhe de uma vaga do Infojobs mora no Infojobs);
    3. o host precisa RESOLVER só para IPs públicos: nome público
       apontando para 127.0.0.1/LAN (DNS rebinding) é recusado, e
       falha de resolução é fail-closed. Codificações alternativas
       de IP ("2130706433", "0x7f000001", "0177.0.0.1", "127.1") são
       normalizadas via ``inet_aton`` antes da checagem.
    Risco residual documentado: o Chrome resolve o DNS de novo ao
    navegar (TOCTOU) — a allowlist de host + esta checagem reduzem,
    mas não eliminam, um rebinding com TTL zero.
    ``resolver`` é injetável para testes (padrão: getaddrinfo).
    """
    if not isinstance(link, str):
        return False
    try:
        partes = urllib.parse.urlparse(link)
        porta = partes.port
    except ValueError:
        return False
    if partes.scheme != "https" or not partes.hostname:
        return False
    if partes.username or partes.password:
        return False
    if porta is not None and porta != 443:
        return False
    host = partes.hostname.rstrip(".").lower()
    if host not in _hosts_detalhe_permitidos():
        return False
    # Host é IP literal (ou codificação alternativa de IP)?
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        try:
            normalizado = socket.inet_ntoa(socket.inet_aton(host))
        except (OSError, ValueError):
            normalizado = None
        if normalizado is not None and normalizado != host:
            # "127.1"/"0x7f000001" etc.: o navegador entende como IP.
            return _ip_publico(ipaddress.ip_address(normalizado))
        ip = None
    if ip is not None:
        return _ip_publico(ip)
    # Nome de host: resolve e exige TODOS os endereços públicos.
    resolver = resolver or socket.getaddrinfo
    try:
        infos = resolver(host, 443, proto=socket.IPPROTO_TCP)
    except (OSError, UnicodeError):
        return False
    enderecos = {info[4][0] for info in infos if info and len(info) > 4 and info[4]}
    if not enderecos:
        return False
    for endereco in enderecos:
        try:
            if not _ip_publico(ipaddress.ip_address(endereco)):
                return False
        except ValueError:
            return False
    return True


def _texto_ou_padrao(elemento, padrao: str = "N/A") -> str:
    if elemento is None:
        return padrao
    texto = elemento.get_text(strip=True)
    return texto if texto else padrao


def extrair_card(card) -> dict:
    """Extrai título, empresa, localização e link de um card de vaga."""
    titulo = "N/A"
    link_vaga = "N/A"
    empresa = "N/A"
    localizacao = "N/A"

    link_tag = card.find(*SELETOR_LINK_TITULO)
    if link_tag is None:
        # Fallback: qualquer link do card que aponte para uma vaga.
        link_tag = card.find("a", href=True)
    if link_tag is not None:
        href = link_tag.get("href")
        if href:
            # urljoin resolve links relativos e absolutos corretamente.
            link_vaga = urllib.parse.urljoin("https://www.infojobs.com.br", href)
            # O href vem do HTML raspado: esquemas como ``javascript:``
            # ou ``data:`` chegam intactos no urljoin e não podem ser
            # salvos nem visitados — só http(s) é link de vaga. (O
            # ``http`` é guardado, mas o coletor só VISITA https — ver
            # ``_link_detalhe_permitido`` em ``coletar``.)
            if not link_vaga.startswith(("http://", "https://")):
                link_vaga = "N/A"
        titulo_h2 = link_tag.find(*SELETOR_TITULO_H2) or link_tag.find("h2")
        titulo = _texto_ou_padrao(titulo_h2)

    empresa_div = card.find(*SELETOR_EMPRESA)
    if empresa_div is not None:
        empresa_strong = empresa_div.find("strong")
        empresa_a = empresa_div.find("a")
        if empresa_strong is not None:
            empresa = _texto_ou_padrao(empresa_strong)
        elif empresa_a is not None:
            empresa = _texto_ou_padrao(empresa_a)

    localizacao_div = card.find(*SELETOR_LOCALIZACAO)
    if localizacao_div is not None:
        localizacao = _texto_ou_padrao(localizacao_div)
        # Mantém só a cidade (antes da primeira vírgula).
        localizacao = localizacao.split(",")[0].strip()
        if "km de você" in localizacao.lower():
            localizacao = (
                localizacao.lower().replace("km de você", "").strip().rstrip(",")
            )
            if not localizacao:
                localizacao = "N/A - Distância relativa"

    return {
        "titulo": titulo,
        "empresa": empresa,
        "localizacao": localizacao,
        "link": link_vaga,
    }


def extrair_resumo(
    driver: webdriver.Chrome, link_vaga: str, robots: urllib.robotparser.RobotFileParser
) -> str:
    """Visita a página de detalhes e extrai a descrição da vaga."""
    if not robots.can_fetch("*", link_vaga):
        logger.warning("robots.txt bloqueia o link de detalhe; resumo não coletado.")
        return RESUMO_BLOQUEADO_ROBOTS
    navegou = False
    try:
        driver.get(link_vaga)
        navegou = True
        time.sleep(random.uniform(config.DELAY_DETALHE_MIN, config.DELAY_DETALHE_MAX))
        soup_detalhe = BeautifulSoup(driver.page_source, "html.parser")
        descricao = None
        for seletor in SELETORES_DESCRICAO:
            descricao = soup_detalhe.find(seletor[0], seletor[1])
            if descricao is not None:
                break
        if descricao is not None:
            return descricao.get_text(separator=" ", strip=True)
        logger.warning("Descrição não encontrada na página de detalhe.")
        return RESUMO_NAO_ENCONTRADO
    except Exception as exc:  # noqa: BLE001 - rede/navegador
        logger.error("Erro ao visitar página de detalhe: %s", type(exc).__name__)
        return RESUMO_ERRO
    finally:
        # Só volta à lista se a navegação de fato aconteceu: se o
        # driver.get() falhou antes de navegar, o back() sairia da
        # página de resultados (ex.: voltar para about:blank) e as
        # páginas restantes seriam perdidas.
        if navegou:
            try:
                driver.back()
                time.sleep(
                    random.uniform(config.DELAY_LISTA_MIN, config.DELAY_LISTA_MAX)
                )
            except Exception as exc:  # noqa: BLE001 - navegador pode ter morrido
                logger.warning("Não foi possível voltar à lista de vagas: %s", exc)


def proxima_pagina(driver: webdriver.Chrome) -> str | None:
    """Retorna a URL da próxima página de resultados, se houver."""
    seletores = [
        (By.CSS_SELECTOR, "a[rel='next']"),
        (By.XPATH, "//a[contains(translate(text(), 'PRÓXIMA', 'próxima'), 'próxima')]"),
        (By.XPATH, "//a[contains(@aria-label, 'xima')]"),
    ]
    for by, valor in seletores:
        try:
            elemento = driver.find_element(by, valor)
            href = elemento.get_attribute("href")
            if href:
                return href
        except Exception:  # noqa: BLE001 - elemento ausente é esperado
            continue
    return None


def coletar() -> list[dict]:
    """Executa a coleta completa e retorna a lista de vagas."""
    robots = verificar_robots(config.INFOJOBS_URL_BASE)
    if not robots.can_fetch("*", config.INFOJOBS_URL_BASE):
        logger.error(
            "robots.txt não permite a coleta da página de resultados. Abortando."
        )
        return []

    dados_vagas: list[dict] = []
    driver: webdriver.Chrome | None = None
    try:
        driver = criar_driver()
        url_pagina: str | None = config.INFOJOBS_URL_BASE
        pagina = 1
        while url_pagina and pagina <= config.MAX_PAGINAS:
            logger.info("Coletando página %d de resultados.", pagina)
            driver.get(url_pagina)
            try:
                WebDriverWait(driver, 20).until(
                    EC.presence_of_element_located((By.CLASS_NAME, "js_rowCard"))
                )
            except TimeoutException:
                # O popup de confirmação pode estar cobrindo a página:
                # tenta fechá-lo UMA vez e espera os cards novamente.
                # Se ainda assim não carregar, a estrutura do site mudou.
                logger.info("Cards não carregaram; tentando fechar o popup.")
                fechar_popup_confirmacao(driver)
                try:
                    WebDriverWait(driver, 15).until(
                        EC.presence_of_element_located((By.CLASS_NAME, "js_rowCard"))
                    )
                except TimeoutException:
                    logger.warning(
                        "Nenhum card de vaga carregou. "
                        "A estrutura HTML do site pode ter mudado."
                    )
                    break

            if pagina == 1:
                fechar_popup_confirmacao(driver)

            soup = BeautifulSoup(driver.page_source, "html.parser")
            cards = soup.find_all(SELETOR_CARDS[0], SELETOR_CARDS[1])
            logger.info("Encontrados %d cards na página %d.", len(cards), pagina)
            if not cards:
                logger.warning(
                    "Nenhum card com a classe 'js_rowCard'. Verifique a "
                    "estrutura HTML da página de resultados."
                )
                break

            for i, card in enumerate(cards, start=1):
                dados = extrair_card(card)
                link_vaga = dados["link"]
                resumo = RESUMO_NAO_ENCONTRADO
                if (
                    isinstance(link_vaga, str)
                    and link_vaga != "N/A"
                    and dados["titulo"] != "N/A"
                    and _link_detalhe_permitido(link_vaga)
                ):
                    resumo = extrair_resumo(driver, link_vaga, robots)
                else:
                    logger.warning(
                        "Card %d da página %d sem título/link válido; "
                        "resumo não coletado.",
                        i,
                        pagina,
                    )
                dados["resumo"] = resumo
                dados["data_coleta"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                dados["fonte"] = "infojobs"
                dados_vagas.append(dados)
                time.sleep(random.uniform(0.2, 0.8))

            url_pagina = proxima_pagina(driver)
            # A URL da próxima página também vem do HTML raspado: só
            # segue se for um link de detalhe permitido (https, host
            # público) — senão a coleta termina aqui, sem navegar.
            if url_pagina is not None and not _link_detalhe_permitido(url_pagina):
                logger.warning(
                    "Próxima página com URL não permitida; coleta encerrada."
                )
                url_pagina = None
            pagina += 1
    except WebDriverException as exc:
        logger.error("Erro no navegador durante a coleta: %s", exc)
    except Exception as exc:  # noqa: BLE001 - garante salvamento parcial
        logger.error("Erro durante a coleta: %s", exc)
    finally:
        if driver is not None:
            logger.info("Fechando o navegador...")
            try:
                driver.quit()
            except Exception as exc:  # noqa: BLE001 - driver pode já estar morto
                logger.warning("Falha ao fechar o navegador: %s", exc)
    return dados_vagas


def main() -> int:
    logger.info(
        "Iniciando coleta de dados (APIs primeiro; scraper Selenium como fallback)..."
    )
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)

    # APIs primeiro: dados estruturados, sem navegador (ver fontes_api.py
    # e docs/fontes-de-dados.md). O scraper abaixo é o fallback — só roda
    # quando as APIs não devolvem nenhuma vaga.
    dados_vagas: list[dict] = []
    if config.USAR_APIS:
        try:
            from fontes_api import _erro_seguro, coletar_vagas_api

            dados_vagas = coletar_vagas_api()
        except Exception as exc:  # noqa: BLE001 - falha das APIs nunca impede o fallback
            logger.warning(
                "Coleta via APIs falhou (%s); usando o scraper.",
                _erro_seguro(exc),
            )
    if not dados_vagas:
        logger.info("APIs sem vagas; coletando do Infojobs (fallback/scraper).")
        dados_vagas = coletar()
    else:
        logger.info(
            "Coleta via APIs devolveu %d vagas; scraper não executado.",
            len(dados_vagas),
        )

    # Sempre salva com as colunas definidas, mesmo sem nenhuma vaga —
    # assim o processamento recebe um arquivo válido e explica o problema.
    df_vagas = pd.DataFrame(dados_vagas, columns=config.COLUNAS_BRUTAS)
    # Retenção do bruto (LGPD) aplicada já na gravação.
    from privacidade import aplicar_retencao

    df_vagas, _removidos = aplicar_retencao(df_vagas, dias=config.RETENCAO_BRUTO_DIAS)
    # Log só com agregados (auditoria 13/12): a amostra antiga
    # (df.head()) despejava título/empresa/resumo crus — pré-
    # desidentificação — no log de toda coleta.
    por_fonte = (
        df_vagas["fonte"].value_counts().to_dict()
        if "fonte" in df_vagas.columns
        else {}
    )
    logger.info(
        "Dados coletados: %d vaga(s), por fonte: %s.",
        len(df_vagas),
        por_fonte,
    )
    # Gravação segura (CWE-1236): título de vaga começando com "=" não
    # pode virar fórmula viva no Excel do operador — ver
    # processamento_dados.salvar_excel_seguro.
    from processamento_dados import salvar_excel_seguro

    salvar_excel_seguro(df_vagas, config.ARQUIVO_BRUTO)
    logger.info(
        "Dados brutos salvos em '%s' (formato Excel nativo).", config.ARQUIVO_BRUTO
    )
    logger.info("Total de vagas coletadas: %d", len(df_vagas))
    if not dados_vagas:
        logger.warning(
            "Nenhuma vaga coletada. Verifique a conexão, o robots.txt e a "
            "estrutura HTML do Infojobs."
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
