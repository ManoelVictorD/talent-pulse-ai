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
import random
import socket
import sys
import time
import urllib.parse
import urllib.robotparser
from datetime import datetime

import pandas as pd
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager

import config

logger = config.setup_logging()

# Seletores da página de resultados do Infojobs. Se o site mudar o layout,
# estes são os únicos pontos a ajustar — o restante do código não depende
# de classes específicas.
SELETOR_CARDS = ("div", {"class": "js_rowCard"})
SELETOR_LINK_TITULO = ("a", {"class": "text-decoration-none"})
SELETOR_TITULO_H2 = ("h2", {"class": "h3 font-weight-bold text-body mb-8"})
SELETOR_EMPRESA = ("div", {"class": "text-body"})
SELETOR_LOCALIZACAO = ("div", {"class": "small text-medium mr-24"})

# Seletores da descrição na página de detalhes, em ordem de preferência.
SELETORES_DESCRICAO = [
    ("p", {"class": "mb-16 text-break white-space-pre-line"}),
    ("div", {"class": "my-24 text-medium white-space-pre-line"}),
    ("div", {"class": "box-body text-body"}),
    ("div", {"class": "vacancy-description"}),
]

RESUMO_NAO_ENCONTRADO = "Resumo não encontrado."
RESUMO_ERRO = "Erro ao carregar resumo."
RESUMO_BLOQUEADO_ROBOTS = "Resumo não disponível (robots.txt)."


def verificar_robots(url_base: str) -> urllib.robotparser.RobotFileParser:
    """Lê o robots.txt do site (uma vez por execução).

    Se o robots.txt não puder ser baixado, registra um aviso e permite a
    coleta — o comportamento padrão quando o arquivo está indisponível.
    """
    parser = urllib.robotparser.RobotFileParser()
    parser.set_url(config.INFOJOBS_ROBOTS_URL)
    try:
        parser.read()
        logger.info("robots.txt lido de %s", config.INFOJOBS_ROBOTS_URL)
    except Exception as exc:  # noqa: BLE001 - indisponibilidade de rede
        logger.warning("Não foi possível ler o robots.txt (%s); prosseguindo.", exc)
    if not parser.can_fetch("*", url_base):
        logger.warning("robots.txt NÃO permite acesso a %s", url_base)
    return parser


def criar_driver() -> webdriver.Chrome:
    """Cria o ChromeDriver com modo headless e User-Agent identificado."""
    opcoes = ChromeOptions()
    if config.HEADLESS:
        opcoes.add_argument("--headless=new")
    opcoes.add_argument(f"--user-agent={config.USER_AGENT}")
    opcoes.add_argument("--window-size=1920,1080")
    opcoes.add_argument("--disable-gpu")
    opcoes.add_argument("--no-sandbox")
    opcoes.add_argument("--disable-dev-shm-usage")
    servico = ChromeService(ChromeDriverManager().install())
    return webdriver.Chrome(service=servico, options=opcoes)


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


def _link_detalhe_permitido(link: str) -> bool:
    """Devolve True só para links de detalhe que o navegador pode visitar.

    O link vem do HTML raspado (influência do site): só é aceito
    ``https`` para um host público. ``http`` (texto claro),
    ``javascript:``/``data:`` e hosts internos são recusados — um
    host que seja IP privado, loopback, link-local, reservado,
    multicast ou não especificado (ex.: 169.254.169.254, o endpoint
    de metadados de nuvem, ou 127.0.0.1) nunca é visitado. Nomes de
    host (não-IP) passam: o destino é um site público de empregos,
    não uma rede interna.
    """
    if not isinstance(link, str):
        return False
    try:
        partes = urllib.parse.urlparse(link)
    except ValueError:
        return False
    if partes.scheme != "https" or not partes.hostname:
        return False
    host = partes.hostname.rstrip(".")
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        # Codificações alternativas de IP (teste adversário A21,
        # 2026-12-07): "2130706433", "0x7f000001", "0177.0.0.1" e
        # "127.1" são 127.0.0.1 para o navegador (e para o Chrome do
        # Selenium), mas o ``ipaddress`` não os reconhece como IP —
        # passavam como "nome de host" e o link era visitado. O
        # ``inet_aton`` entende decimal, hexadecimal (0x) e octal (0),
        # então normaliza antes de checar.
        try:
            normalizado = socket.inet_ntoa(socket.inet_aton(host))
        except (OSError, ValueError):
            return True  # nome de host de verdade: site público
        ip = ipaddress.ip_address(normalizado)
    return not (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_reserved
        or ip.is_multicast
        or ip.is_unspecified
    )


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
            link_vaga = urllib.parse.urljoin(
                "https://www.infojobs.com.br", href
            )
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
        logger.warning("robots.txt bloqueia %s; resumo não coletado.", link_vaga)
        return RESUMO_BLOQUEADO_ROBOTS
    navegou = False
    try:
        driver.get(link_vaga)
        navegou = True
        time.sleep(
            random.uniform(config.DELAY_DETALHE_MIN, config.DELAY_DETALHE_MAX)
        )
        soup_detalhe = BeautifulSoup(driver.page_source, "html.parser")
        descricao = None
        for seletor in SELETORES_DESCRICAO:
            descricao = soup_detalhe.find(*seletor)
            if descricao is not None:
                break
        if descricao is not None:
            return descricao.get_text(separator=" ", strip=True)
        logger.warning("Descrição não encontrada em %s", link_vaga)
        return RESUMO_NAO_ENCONTRADO
    except Exception as exc:  # noqa: BLE001 - rede/navegador
        logger.error("Erro ao visitar %s: %s", link_vaga, exc)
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
        url_pagina = config.INFOJOBS_URL_BASE
        pagina = 1
        while url_pagina and pagina <= config.MAX_PAGINAS:
            logger.info("Coletando página %d: %s", pagina, url_pagina)
            driver.get(url_pagina)
            try:
                WebDriverWait(driver, 20).until(
                    EC.presence_of_element_located(
                        (By.CLASS_NAME, "js_rowCard")
                    )
                )
            except TimeoutException:
                # O popup de confirmação pode estar cobrindo a página:
                # tenta fechá-lo UMA vez e espera os cards novamente.
                # Se ainda assim não carregar, a estrutura do site mudou.
                logger.info("Cards não carregaram; tentando fechar o popup.")
                fechar_popup_confirmacao(driver)
                try:
                    WebDriverWait(driver, 15).until(
                        EC.presence_of_element_located(
                            (By.CLASS_NAME, "js_rowCard")
                        )
                    )
                except TimeoutException:
                    logger.warning(
                        "Nenhum card de vaga carregou em %s. "
                        "A estrutura HTML do site pode ter mudado.",
                        url_pagina,
                    )
                    break

            if pagina == 1:
                fechar_popup_confirmacao(driver)

            soup = BeautifulSoup(driver.page_source, "html.parser")
            cards = soup.find_all(*SELETOR_CARDS)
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
                    "Próxima página com URL não permitida (%s); "
                    "coleta encerrada.",
                    url_pagina,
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
            from fontes_api import coletar_vagas_api

            dados_vagas = coletar_vagas_api()
        except Exception as exc:  # noqa: BLE001 - falha das APIs nunca impede o fallback
            logger.warning("Coleta via APIs falhou (%s); usando o scraper.", exc)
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
    logger.info("Dados coletados (amostra):\n%s", df_vagas.head().to_string())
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
