"""Testes das correções da auditoria de 13/12/2026 (frente 5).

Um teste (ou grupo) por achado confirmado/needs_validation:
dependências txt×lock, chave Adzuna fora do log, item malformado em
todas as fontes, compose do Airflow, retenção/desidentificação,
log sem amostra pessoal, metricas.py na imagem, Chrome
sandbox/driver, SSRF/markdown/link, robots fail-closed e tetos.
"""

from __future__ import annotations

import ast
import logging
import os
import re
import urllib.parse
from pathlib import Path

import pandas as pd
import pytest
import requests

import coleta_dados
import config
import fontes_api
import privacidade
import processamento_dados

RAIZ = Path(__file__).resolve().parent.parent


def _pins(caminho: Path) -> dict[str, str]:
    pins = {}
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        casamento = re.match(r"^([A-Za-z0-9_.-]+)(?:\[[^\]]+\])?==([^\s\\]+)", linha)
        if casamento:
            pins[casamento.group(1).lower()] = casamento.group(2)
    return pins


# 1 — requirements.txt alinhado ao lock; pip-audit audita o lock;
# 7 — metricas.py na imagem; 8 — webdriver-manager fora das deps.
def test_requirements_txt_igual_ao_lock():
    txt = _pins(RAIZ / "requirements.txt")
    lock = _pins(RAIZ / "requirements.lock")
    for nome, versao in txt.items():
        assert lock.get(nome) == versao, f"{nome}: txt {versao} != lock {lock.get(nome)}"
    assert "webdriver-manager" not in txt
    assert "webdriver-manager" not in lock


def test_ci_pip_audit_no_lock_e_metricas_na_imagem():
    ci = (RAIZ / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert "pip-audit -r requirements.lock" in ci
    dockerfile = (RAIZ / "Dockerfile").read_text(encoding="utf-8")
    assert "metricas.py" in dockerfile


# 2 — chave da Adzuna nunca em log.
def test_adzuna_erro_http_nao_loga_chave(caplog):
    def http_falso(url, params=None, headers=None, timeout=None):
        class Resp:
            def raise_for_status(self):
                raise requests.HTTPError(
                    "401 Client Error for url: https://api.adzuna.com/v1"
                    "?app_id=IDSECRETO&app_key=CHAVESECRETA&what=dev"
                )

            def json(self):  # pragma: no cover - não chega aqui
                return {}

        return Resp()

    with caplog.at_level(logging.WARNING):
        vagas = fontes_api.coletar_adzuna(
            app_id="IDSECRETO", app_key="CHAVESECRETA", http_get=http_falso
        )
    assert vagas == []
    assert "CHAVESECRETA" not in caplog.text
    assert "IDSECRETO" not in caplog.text
    assert "<redigido>" in caplog.text


def test_redigir_parametros_e_userinfo():
    texto = "https://" + "user:senha" + "@host/x?app_key=abc123&token=<redacted>&ok=1"  # URI em pedaços: literal tripa o TruffleHog
    redigido = fontes_api._redigir(texto)
    assert "senha" not in redigido and "abc123" not in redigido
    assert "xyz" not in redigido and "ok=1" in redigido


# 3 — item malformado não derruba nenhuma fonte.
class _Resp:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self._payload


def test_aidevjobs_item_malformado_nao_derruba_fonte():
    payload = {
        "jobs": [
            None,
            "string-no-lugar-de-dict",
            {"title": "ML Engineer", "company_name": "X",
             "location": "Remoto", "description": "Python",
             "apply_url": "https://example.com/vaga/1"},
        ],
        "has_next": False,
    }
    vagas = fontes_api.coletar_aidevjobs(http_get=lambda *a, **k: _Resp(payload))
    assert [v["titulo"] for v in vagas] == ["ML Engineer"]
    # jobs como dict (não lista) rende zero itens, sem exceção.
    vagas = fontes_api.coletar_aidevjobs(
        http_get=lambda *a, **k: _Resp({"jobs": {"title": "x"}})
    )
    assert vagas == []


def test_adzuna_item_malformado_nao_derruba_fonte():
    payload = {
        "results": [
            "string-no-lugar-de-dict",
            None,
            {"title": "Dev", "company": "ACME", "location": "SP",
             "description": {"nao": "texto"},
             "redirect_url": "https://example.com/vaga/2"},
            {"title": "Dev 2", "company": {"display_name": "Beta"},
             "location": {"display_name": "BH"},
             "description": "Python",
             "redirect_url": "javascript:alert(1)"},
        ]
    }
    vagas = fontes_api.coletar_adzuna(
        app_id="id", app_key="key", http_get=lambda *a, **k: _Resp(payload)
    )
    assert [v["titulo"] for v in vagas] == ["Dev", "Dev 2"]
    assert vagas[0]["empresa"] == "N/A"  # company string não quebra
    assert vagas[1]["empresa"] == "Beta"
    assert vagas[1]["link"] == "N/A"  # esquema estranho não é salvo


def test_arbeitnow_links_e_descricao_malformados():
    payload = {
        "data": [
            {"title": "Python Developer", "company_name": "X",
             "location": "Berlin", "description": {"html": "quebrado"},
             "url": "https://www.arbeitnow.com/jobs/1"},
        ],
        "links": "next",  # links como string derrubava a fonte
    }
    vagas = fontes_api.coletar_arbeitnow(http_get=lambda *a, **k: _Resp(payload))
    assert len(vagas) == 1
    assert vagas[0]["resumo"] == "N/A"


# Tetos de payload/config (needs_validation).
def test_payload_acima_do_teto_e_recusado(monkeypatch):
    monkeypatch.setattr(config, "API_MAX_BYTES", 10)

    class RespStream:
        headers = {}

        def iter_content(self, chunk_size=1):
            yield b"x" * 11

        def close(self):
            pass

    with pytest.raises(ValueError):
        fontes_api._payload_json(RespStream())


def test_teto_de_itens_por_pagina(monkeypatch):
    monkeypatch.setattr(config, "API_MAX_ITENS_POR_PAGINA", 2)
    itens = fontes_api._itens({"jobs": [1, 2, 3]}, "jobs", "teste")
    assert itens == [1, 2]


def test_config_faixas_recusam_negativo_nan_inf(monkeypatch):
    monkeypatch.setenv("TALENTPULSE_X", "-5")
    assert config._env_int("TALENTPULSE_X", 3, minimo=1, maximo=50) == 3
    monkeypatch.setenv("TALENTPULSE_X", "99999")
    assert config._env_int("TALENTPULSE_X", 3, minimo=1, maximo=50) == 3
    for lixo in ("nan", "inf", "-inf", "-1", "0"):
        monkeypatch.setenv("TALENTPULSE_Y", lixo)
        assert config._env_float("TALENTPULSE_Y", 20.0, minimo=1.0, maximo=120.0) == 20.0


def test_teto_de_tamanho_do_excel(tmp_path):
    arquivo = tmp_path / "grande.xlsx"
    arquivo.write_bytes(b"x" * 2048)
    with pytest.raises(ValueError):
        config.verificar_tamanho_arquivo(arquivo, maximo_bytes=1024)
    config.verificar_tamanho_arquivo(arquivo, maximo_bytes=4096)  # não levanta


# 4 — compose do Airflow.
def test_compose_airflow_endurecido():
    compose = (RAIZ / "docker-compose.yml").read_text(encoding="utf-8")
    assert '"127.0.0.1:8080:8080"' in compose
    assert '"8080:8080"' not in compose
    assert "_PIP_ADDITIONAL_REQUIREMENTS:" not in compose
    assert "./:/opt/talentpulse" not in compose  # .env fora dos containers
    assert "--password airflow" not in compose
    assert "POSTGRES_PASSWORD: airflow" not in compose
    for variavel in (
        "AIRFLOW_FERNET_KEY:?",
        "AIRFLOW_ADMIN_PASSWORD:?",
        "AIRFLOW_POSTGRES_PASSWORD:?",
    ):
        assert variavel in compose, variavel
    # Imagens pinadas por digest (postgres no compose, airflow na base).
    assert re.search(r"postgres:16@sha256:[0-9a-f]{64}", compose)
    dockerfile_airflow = (RAIZ / "Dockerfile.airflow").read_text(encoding="utf-8")
    assert re.search(r"apache/airflow:2\.10\.5@sha256:[0-9a-f]{64}", dockerfile_airflow)
    assert "--require-hashes -r /tmp/requirements.lock" in dockerfile_airflow


# 5 — retenção do bruto aplicada e independente; desidentificação
# título/empresa/link; data inválida fail-closed.
def test_processamento_retencao_bruto_e_processado_sem_desidentificar(
    tmp_path, monkeypatch
):
    bruto = tmp_path / "brutas.xlsx"
    processado = tmp_path / "processadas.xlsx"
    df = pd.DataFrame(
        [
            {"titulo": "Dev Antigo", "empresa": "X", "localizacao": "SP",
             "link": "https://example.com/1", "resumo": "Python",
             "data_coleta": "2020-01-01 10:00:00", "fonte": "teste"},
            {"titulo": "Dev Recente", "empresa": "Y", "localizacao": "BH",
             "link": "https://example.com/2", "resumo": "Python e Django",
             "data_coleta": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"),
             "fonte": "teste"},
            {"titulo": "Dev Sem Data", "empresa": "Z", "localizacao": "RJ",
             "link": "https://example.com/3", "resumo": "Python",
             "data_coleta": "não-é-data", "fonte": "teste"},
        ]
    )
    df.to_excel(bruto, index=False)
    monkeypatch.setattr(config, "ARQUIVO_BRUTO", bruto)
    monkeypatch.setattr(config, "ARQUIVO_PROCESSADO", processado)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    # Desidentificação DESLIGADA: a retenção tem que rodar mesmo assim.
    monkeypatch.setattr(config, "DESIDENTIFICAR_DADOS", False)
    assert processamento_dados.main() == 0
    # Bruto reescrito sem vencidas/sem-data; processado idem.
    assert list(pd.read_excel(bruto)["titulo"]) == ["Dev Recente"]
    assert list(pd.read_excel(processado)["titulo"]) == ["Dev Recente"]


def test_desidentificar_titulo_empresa_e_link():
    df = pd.DataFrame(
        [
            {
                "titulo": "Dev — falar com ana@empresa.com",
                "empresa": "Contato (11) 98765-4321",
                "localizacao": "São Paulo",
                "link": "https://" + "user:senha" + "@example.com/vaga?email=ana@empresa.com&id=7",
                "resumo": "Vaga Python.",
                "resumo_limpo": "Vaga Python.",
            }
        ]
    )
    limpo, trocas = privacidade.desidentificar_dataframe(df, usar_presidio=False)
    linha = limpo.iloc[0]
    assert trocas >= 3
    assert "ana@empresa.com" not in linha["titulo"]
    assert "98765-4321" not in linha["empresa"]
    assert "senha" not in linha["link"] and "ana@empresa.com" not in linha["link"]
    assert "id=7" in linha["link"]


def test_retencao_dias_invalido_levanta():
    df = pd.DataFrame([{"data_coleta": "2026-12-01 10:00:00"}])
    for dias in (0, -1, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            privacidade.aplicar_retencao(df, dias=dias)


# 6 — log da coleta sem amostra pessoal.
def test_coleta_main_log_sem_amostra_pessoal(tmp_path, monkeypatch, caplog):
    import fontes_api as fontes

    vagas = [
        {
            "titulo": "Dev Secreto ana@empresa.com",
            "empresa": "Empresa Sigilosa",
            "localizacao": "SP",
            "link": "https://example.com/1",
            "resumo": "Falar com ana@empresa.com ou (11) 98765-4321",
            "data_coleta": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"),
            "fonte": "aidevjobs",
        }
    ]
    monkeypatch.setattr(config, "ARQUIVO_BRUTO", tmp_path / "brutas.xlsx")
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "USAR_APIS", True)
    monkeypatch.setattr(fontes, "coletar_vagas_api", lambda **kw: vagas)
    with caplog.at_level(logging.INFO):
        assert coleta_dados.main() == 0
    assert "ana@empresa.com" not in caplog.text
    assert "Empresa Sigilosa" not in caplog.text
    assert "98765-4321" not in caplog.text


# 8 — Chrome: sandbox só quando necessário; driver sem download.
class _FakeOptions:
    def __init__(self):
        self.argumentos = []

    def add_argument(self, argumento):
        self.argumentos.append(argumento)


def _instalar_driver_falso(monkeypatch):
    criados = {}

    def fake_chrome(service=None, options=None):
        criados["service"] = service
        criados["options"] = options
        return object()

    monkeypatch.setattr(coleta_dados, "ChromeOptions", _FakeOptions)
    monkeypatch.setattr(
        coleta_dados, "ChromeService", lambda executable_path=None: ("svc", executable_path)
    )
    monkeypatch.setattr(coleta_dados.webdriver, "Chrome", fake_chrome)
    monkeypatch.setattr(config, "CHROMEDRIVER_PATH", "")
    monkeypatch.setattr(config, "CHROME_NO_SANDBOX", False)
    monkeypatch.setattr(config, "SELENIUM_MANAGER_DOWNLOAD", False)
    monkeypatch.delenv("SE_OFFLINE", raising=False)
    return criados


def test_chrome_sandbox_ligado_fora_de_root(monkeypatch):
    criados = _instalar_driver_falso(monkeypatch)
    monkeypatch.setattr(coleta_dados, "_rodando_como_root", lambda: False)
    coleta_dados.criar_driver()
    assert "--no-sandbox" not in criados["options"].argumentos
    # Selenium Manager offline: nada é baixado em runtime.
    assert os.environ.get("SE_OFFLINE") == "true"
    assert criados["service"] is None


def test_chrome_no_sandbox_como_root(monkeypatch):
    criados = _instalar_driver_falso(monkeypatch)
    monkeypatch.setattr(coleta_dados, "_rodando_como_root", lambda: True)
    coleta_dados.criar_driver()
    assert "--no-sandbox" in criados["options"].argumentos


def test_chromedriver_pinado_e_usado(tmp_path, monkeypatch):
    criados = _instalar_driver_falso(monkeypatch)
    driver = tmp_path / "chromedriver"
    driver.write_text("#!/bin/sh\n", encoding="utf-8")
    driver.chmod(0o755)
    monkeypatch.setattr(config, "CHROMEDRIVER_PATH", str(driver))
    coleta_dados.criar_driver()
    assert criados["service"] == ("svc", str(driver))


# Markdown/link do dashboard (helpers extraídos por AST: importar o
# dashboard executa a página inteira do Streamlit).
def _helpers_dashboard():
    arvore = ast.parse((RAIZ / "dashboard_app.py").read_text(encoding="utf-8"))
    nomes = {"escapar_markdown", "link_seguro"}
    nos = [
        no
        for no in arvore.body
        if isinstance(no, ast.FunctionDef) and no.name in nomes
        or isinstance(no, ast.Assign)
        and any(
            isinstance(alvo, ast.Name) and alvo.id == "_CARACTERES_MARKDOWN"
            for alvo in no.targets
        )
    ]
    namespace = {"urllib": urllib}
    # nosec B102 - executa só os nós AST filtrados do próprio dashboard_app.py (código do repo, sem entrada externa)
    exec(compile(ast.Module(body=nos, type_ignores=[]), "dashboard_helpers", "exec"), namespace)  # nosec B102
    return namespace


def test_dashboard_escapa_markdown_e_valida_link():
    helpers = _helpers_dashboard()
    escapado = helpers["escapar_markdown"]("[x](https://evil.example) ![y](z)")
    assert "[x](" not in escapado and "\\[" in escapado
    assert helpers["link_seguro"]("javascript:alert(1)") is None
    assert helpers["link_seguro"]("data:text/html,<b>x</b>") is None
    assert helpers["link_seguro"]("https://" + "confiavel.example" + "@evil.example/") is None
    assert helpers["link_seguro"]("https://example.com/vaga/1") == "https://example.com/vaga/1"


# Robots: timeout é passado ao requests.get (fail-closed já no smoke).
def test_robots_usa_timeout(monkeypatch):
    capturado = {}

    class Resp:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def raise_for_status(self):
            return None

        def iter_content(self, chunk_size=65_536):
            yield b"User-agent: *\nAllow: /\n"

    def fake_get(url, headers=None, timeout=None, stream=False):
        capturado["timeout"] = timeout
        capturado["url"] = url
        return Resp()

    monkeypatch.setattr(coleta_dados.requests, "get", fake_get)
    coleta_dados.verificar_robots(config.INFOJOBS_URL_BASE)
    assert capturado["timeout"] == config.ROBOTS_TIMEOUT
    assert capturado["url"] == "https://www.infojobs.com.br/robots.txt"
