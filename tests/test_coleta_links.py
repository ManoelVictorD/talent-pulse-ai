"""Testes do validador de links da coleta (pente fino final 2026-12-06).

O link de detalhe e o da próxima página vêm do HTML raspado (influência
do site): só ``https`` para host público pode ser visitado pelo
navegador. Os testes usam o BeautifulSoup real (dependência do
projeto) e não abrem navegador nenhum.

Executar: ``python -m pytest tests/test_coleta_links.py -v``
"""

from __future__ import annotations

from bs4 import BeautifulSoup

import coleta_dados


def _card(html: str):
    return BeautifulSoup(html, "html.parser").find("div", class_="js_rowCard")


def _resolver_publico(host, porta, proto=0):
    return [(2, 1, 6, "", ("93.184.216.34", porta))]


def test_link_https_infojobs_publico_permitido():
    assert coleta_dados._link_detalhe_permitido(
        "https://www.infojobs.com.br/vaga/123", resolver=_resolver_publico
    )
    # Fora da allowlist do Infojobs não é visitado, mesmo público.
    assert not coleta_dados._link_detalhe_permitido("https://8.8.8.8/vaga")


def test_link_http_recusado():
    assert not coleta_dados._link_detalhe_permitido(
        "http://www.infojobs.com.br/vaga/123"
    )


def test_link_esquema_estrano_recusado():
    assert not coleta_dados._link_detalhe_permitido("javascript:alert(1)")
    assert not coleta_dados._link_detalhe_permitido("data:text/html,<b>x</b>")
    assert not coleta_dados._link_detalhe_permitido("file:///etc/passwd")
    assert not coleta_dados._link_detalhe_permitido("/vaga/relativa")
    assert not coleta_dados._link_detalhe_permitido("")
    assert not coleta_dados._link_detalhe_permitido(None)


def test_link_ip_interno_recusado():
    # Endpoint de metadados de nuvem (SSRF clássico) e redes internas.
    assert not coleta_dados._link_detalhe_permitido(
        "https://169.254.169.254/latest/meta-data/"
    )
    assert not coleta_dados._link_detalhe_permitido("https://10.0.0.5/vaga")
    assert not coleta_dados._link_detalhe_permitido("https://192.168.1.1/vaga")
    assert not coleta_dados._link_detalhe_permitido("https://172.16.0.9/vaga")
    assert not coleta_dados._link_detalhe_permitido("https://127.0.0.1:8080/vaga")
    assert not coleta_dados._link_detalhe_permitido("https://[::1]/vaga")


def test_extrair_card_descarta_esquema_estrano():
    card = _card(
        '<div class="js_rowCard">'
        '<a class="text-decoration-none" href="javascript:alert(1)">'
        "<h2>Dev Python</h2></a></div>"
    )
    assert coleta_dados.extrair_card(card)["link"] == "N/A"


def test_extrair_card_mantem_https_e_resolve_relativo():
    card = _card(
        '<div class="js_rowCard">'
        '<a class="text-decoration-none" href="https://www.infojobs.com.br/vaga/1">'
        "<h2>Dev Python</h2></a></div>"
    )
    assert (
        coleta_dados.extrair_card(card)["link"]
        == "https://www.infojobs.com.br/vaga/1"
    )
    card = _card(
        '<div class="js_rowCard">'
        '<a class="text-decoration-none" href="/vaga/2">'
        "<h2>Dev Python</h2></a></div>"
    )
    assert (
        coleta_dados.extrair_card(card)["link"]
        == "https://www.infojobs.com.br/vaga/2"
    )
