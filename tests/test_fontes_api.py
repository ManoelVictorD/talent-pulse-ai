"""Testes das fontes de dados via API (fontes_api.py).

Sem rede: todas as respostas HTTP são falsas (``http_get`` injetável
ou ``requests.get`` monkeypatchado). Cobre normalização de cada fonte,
filtro de relevância da Arbeitnow, Adzuna pulada sem chaves, erro de
rede sem exceção, dedup por link e a integração API-primeiro/scraper
como fallback em ``coleta_dados.main()``.

Executar: ``python -m pytest tests/test_fontes_api.py -v``
"""

from __future__ import annotations

from urllib.parse import urlparse

import pandas as pd
import pytest
import requests

import coleta_dados
import config
import fontes_api


class _FakeResponse:
    def __init__(self, payload, status=200):
        self._payload = payload
        self.status_code = status

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


def _fake_get_arbeitnow(url, params=None, headers=None, timeout=None):
    # Hostname exato (www.arbeitnow.com): substring permitiria
    # "evil-arbeitnow.com/..." ou ".../arbeitnow.com" — CodeQL
    # py/incomplete-url-substring-sanitization.
    assert urlparse(url).hostname == "www.arbeitnow.com"
    return _FakeResponse(
        {
            "data": [
                {
                    "slug": "python-developer-berlin-1",
                    "title": "Python Developer",
                    "company_name": "Empresa EU",
                    "description": "<p>Vaga de Python e Django.</p>",
                    "remote": "True",
                    "url": "https://www.arbeitnow.com/jobs/python-developer-1",
                    "location": "Berlin",
                    "created_at": "1796508035",
                },
                {
                    "slug": "truck-driver-berlin-2",
                    "title": "Truck Driver",
                    "company_name": "Logística SA",
                    "description": "<p>Motorista de caminhão.</p>",
                    "remote": "False",
                    "url": "https://www.arbeitnow.com/jobs/truck-driver-2",
                    "location": "Berlin",
                    "created_at": "1796508035",
                },
            ],
            "links": {"next": None},
            "meta": {},
        }
    )


def _fake_get_aidevjobs(url, params=None, headers=None, timeout=None):
    # Hostname exato (aidevboard.com, apex — sem "www"): ver
    # comentário em _fake_get_arbeitnow.
    assert urlparse(url).hostname == "aidevboard.com"
    return _FakeResponse(
        {
            "jobs": [
                {
                    "id": "abc-123",
                    "title": "Machine Learning Engineer",
                    "company_name": "Anthropic",
                    "location": "Remote",
                    "description": "Vaga de ML com Python e PyTorch.",
                    "apply_url": "https://job-boards.greenhouse.io/anthropic/jobs/1",
                    "url": "https://aidevboard.com/job/abc-123",
                }
            ],
            "has_next": False,
        }
    )


def _fake_get_adzuna(url, params=None, headers=None, timeout=None):
    # Hostname exato (api.adzuna.com): ver comentário em
    # _fake_get_arbeitnow.
    assert urlparse(url).hostname == "api.adzuna.com"
    assert params["app_id"] == "id-teste" and params["app_key"] == "key-teste"
    return _FakeResponse(
        {
            "results": [
                {
                    "title": "Desenvolvedor Software",
                    "company": {"display_name": "Empresa BR"},
                    "location": {"display_name": "São Paulo"},
                    "description": "Vaga <b>Python</b> remoto.",
                    "redirect_url": "https://www.adzuna.com.br/jobs/1",
                    "created": "2026-12-05T10:00:00Z",
                }
            ]
        }
    )


def test_arbeitnow_filtra_relevancia_e_limpa_html():
    vagas = fontes_api.coletar_arbeitnow(http_get=_fake_get_arbeitnow)
    assert len(vagas) == 1  # só a vaga de Python; "Truck Driver" é filtrada
    vaga = vagas[0]
    assert vaga["titulo"] == "Python Developer"
    assert vaga["empresa"] == "Empresa EU"
    assert vaga["localizacao"] == "Berlin"
    assert vaga["link"] == "https://www.arbeitnow.com/jobs/python-developer-1"
    assert "<p>" not in vaga["resumo"] and "Python e Django" in vaga["resumo"]
    assert vaga["fonte"] == "arbeitnow"
    # created_at Unix (string) vira data no formato do dataset bruto.
    assert vaga["data_coleta"].startswith("2026-")


def test_arbeitnow_erro_de_rede_devolve_lista_vazia():
    def falhar(*args, **kwargs):
        raise requests.ConnectionError("sem rede")

    assert fontes_api.coletar_arbeitnow(http_get=falhar) == []


def test_aidevjobs_normaliza_campos():
    vagas = fontes_api.coletar_aidevjobs(http_get=_fake_get_aidevjobs)
    assert len(vagas) == 1
    vaga = vagas[0]
    assert vaga["titulo"] == "Machine Learning Engineer"
    assert vaga["empresa"] == "Anthropic"
    # apply_url tem preferência sobre a URL da ficha no board.
    assert vaga["link"] == "https://job-boards.greenhouse.io/anthropic/jobs/1"
    assert vaga["fonte"] == "aidevjobs"


def test_adzuna_sem_chaves_e_pulada_com_aviso():
    assert fontes_api.coletar_adzuna(app_id="", app_key="") == []


def test_adzuna_com_chaves_normaliza_campos():
    vagas = fontes_api.coletar_adzuna(
        app_id="id-teste", app_key="key-teste", http_get=_fake_get_adzuna
    )
    assert len(vagas) == 1
    vaga = vagas[0]
    assert vaga["titulo"] == "Desenvolvedor Software"
    assert vaga["empresa"] == "Empresa BR"
    assert vaga["localizacao"] == "São Paulo"
    assert vaga["link"] == "https://www.adzuna.com.br/jobs/1"
    assert "<b>" not in vaga["resumo"]
    assert vaga["fonte"] == "adzuna"


def test_dedup_por_link():
    vagas = [
        {"link": "https://x/1", "titulo": "A"},
        {"link": "https://x/1", "titulo": "A (duplicada)"},
        {"link": "https://x/2", "titulo": "B"},
    ]
    unicas = fontes_api.dedup_por_link(vagas)
    assert [v["titulo"] for v in unicas] == ["A", "B"]


def test_coletar_vagas_api_mescla_fontes_e_dedup(monkeypatch):
    def despachante(url, params=None, headers=None, timeout=None):
        if "arbeitnow" in url:
            return _fake_get_arbeitnow(url, params, headers, timeout)
        if "aidevboard" in url:
            return _fake_get_aidevjobs(url, params, headers, timeout)
        if "adzuna" in url:
            return _fake_get_adzuna(url, params, headers, timeout)
        raise AssertionError(f"URL inesperada: {url}")

    monkeypatch.setattr(fontes_api, "_http_get_padrao", despachante)
    monkeypatch.setattr(config, "ADZUNA_APP_ID", "id-teste")
    monkeypatch.setattr(config, "ADZUNA_APP_KEY", "key-teste")
    vagas = fontes_api.coletar_vagas_api()
    fontes = {v["fonte"] for v in vagas}
    assert fontes == {"arbeitnow", "aidevjobs", "adzuna"}
    assert len({v["link"] for v in vagas}) == len(vagas)  # sem duplicatas


def test_coletar_vagas_api_fonte_desconhecida_ignorada():
    assert fontes_api.coletar_vagas_api(fontes=["nao-existe"]) == []


# ---------------------------------------------------------------------------
# Integração: APIs primeiro, scraper como fallback (coleta_dados.main)
# ---------------------------------------------------------------------------
def _escrever_bruto_fake(tmp_path):
    return tmp_path / "vagas_infojobs_brutas.xlsx"


def test_main_usa_apis_e_nao_roda_scraper(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "ARQUIVO_BRUTO", _escrever_bruto_fake(tmp_path))
    monkeypatch.setattr(config, "USAR_APIS", True)
    vagas_api = [
        {
            "titulo": "Dev Python",
            "empresa": "Empresa API",
            "localizacao": "Remoto",
            "link": "https://api.exemplo/vaga-1",
            "resumo": "Vaga Python.",
            "data_coleta": "2026-12-05 10:00:00",
            "fonte": "aidevjobs",
        }
    ]
    monkeypatch.setattr(fontes_api, "coletar_vagas_api", lambda **kw: vagas_api)
    scraper_chamado = []
    monkeypatch.setattr(
        coleta_dados, "coletar", lambda: scraper_chamado.append(True) or []
    )
    assert coleta_dados.main() == 0
    assert scraper_chamado == []  # APIs devolveram vagas: scraper não roda
    df = pd.read_excel(config.ARQUIVO_BRUTO)
    assert len(df) == 1 and df.iloc[0]["fonte"] == "aidevjobs"


def test_main_cai_para_scraper_quando_apis_zeradas(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "ARQUIVO_BRUTO", _escrever_bruto_fake(tmp_path))
    monkeypatch.setattr(config, "USAR_APIS", True)
    monkeypatch.setattr(fontes_api, "coletar_vagas_api", lambda **kw: [])
    vaga_scraper = {
        "titulo": "Dev Go",
        "empresa": "Empresa Scraper",
        "localizacao": "São Paulo",
        "link": "https://www.infojobs.com.br/vaga-9",
        "resumo": "Vaga Go.",
        "data_coleta": "2026-12-05 10:00:00",
        "fonte": "infojobs",
    }
    monkeypatch.setattr(coleta_dados, "coletar", lambda: [vaga_scraper])
    assert coleta_dados.main() == 0
    df = pd.read_excel(config.ARQUIVO_BRUTO)
    assert len(df) == 1 and df.iloc[0]["fonte"] == "infojobs"
