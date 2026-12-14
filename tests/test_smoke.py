"""Suíte de fumaça do TalentPulse AI — 46 asserções.

Cobre as funções puras e os comportamentos corrigidos na auditoria
(ver ``AUDIT-FIX-REPORT.md`` §§1–2 e §7), sem coleta ao vivo, sem
navegador e sem o servidor Streamlit:

- matcher de tecnologias (lookarounds, casos ``go``/``ml``/``bi``/``ia``)
  e desduplicação por subsumção (7 casos novos da revisão);
- classificação de nível (``Sr. Silva``/``PLR``, prioridade do título);
- modalidade de trabalho (``N/A``, ``Todo Brasil``);
- ``config.py`` com variáveis de ambiente inválidas (fallback + aviso);
- ``robots.txt`` e ``extrair_resumo`` com driver falso;
- dashboard com DataFrame pequeno (3 vagas — o slider) e vazio.

Dependências reais: ``pandas``/``numpy``/``python-dotenv``/
``beautifulsoup4``/``openpyxl``. ``selenium``/``streamlit``/``matplotlib``/
``seaborn``/``plotly``/``wordcloud`` são stubados em ``tests/conftest.py``.

Executar: ``python -m pytest tests/ -v``
"""

from __future__ import annotations

import importlib
import sys
import time
import urllib.robotparser

import pandas as pd
import pytest

import coleta_dados
import config
import processamento_dados
from stubs import StopExecution

NENHUMA = processamento_dados.NENHUMA_TECNOLOGIA
encontrar = processamento_dados.encontrar_e_normalizar_palavras_chave
nivel = processamento_dados.extrair_nivel_experiencia
modalidade = processamento_dados.extrair_modalidade_trabalho


# ---------------------------------------------------------------------------
# 1. Matcher de tecnologias — falsos positivos de substring (8 asserções)
# ---------------------------------------------------------------------------
def test_go_nao_casa_algoritmo():
    assert "Go" not in encontrar("Desenvolvedor com forte base em algoritmo")


def test_go_nao_casa_governanca():
    assert "Go" not in encontrar("Experiência em governança de TI")


def test_go_nao_casa_golang():
    assert "Go" not in encontrar("Vaga para golang developer")


def test_ml_nao_casa_html():
    assert "Machine Learning" not in encontrar("Conhecimento em HTML e CSS")


def test_ml_nao_casa_mlops():
    assert "Machine Learning" not in encontrar("Experiência com MLOps")


def test_bi_nao_casa_biblioteca():
    assert "Business Intelligence" not in encontrar("Uso de biblioteca interna")


def test_bi_nao_casa_combinacao():
    assert "Business Intelligence" not in encontrar("Boa combinação de skills")


def test_ia_nao_casa_inteligencia():
    assert encontrar("Inteligência é um diferencial") == NENHUMA


# ---------------------------------------------------------------------------
# 2. Matcher de tecnologias — positivos (8 asserções)
# ---------------------------------------------------------------------------
def test_go_casa_isolado():
    assert "Go" in encontrar("Desenvolvedor Go Sênior")


def test_ml_casa_isolado():
    assert "Machine Learning" in encontrar("Vaga de ML e Python")


def test_bi_casa_isolado():
    assert "Business Intelligence" in encontrar("Analista de BI e SQL")


def test_ia_casa_isolado():
    assert "Inteligência Artificial" in encontrar("Projeto de IA generativa")


def test_csharp_casa():
    assert "C#" in encontrar("Desenvolvedor C# e .NET")


def test_cplusplus_casa():
    assert "C++" in encontrar("Desenvolvedor C++ com Qt")


def test_dotnet_casa():
    # ".Net Core" é subsumido por ".NET Core" — usar outro sufixo aqui.
    assert ".Net" in encontrar("Desenvolvedor .Net Framework")


def test_aspnet_casa_dotnet():
    # ".Net" não tem guarda à esquerda, por design: casa dentro de ASP.NET.
    assert ".Net" in encontrar("Desenvolvedor ASP.NET MVC")


def test_entrada_nao_string():
    assert encontrar(None) == NENHUMA


# ---------------------------------------------------------------------------
# 3. Desduplicação por subsumção — 1 menção = 1 tecnologia (7 asserções)
# ---------------------------------------------------------------------------
def test_subsumcao_power_bi():
    assert encontrar("Vaga com Power BI") == "Power BI"


def test_subsumcao_github_actions():
    assert encontrar("CI com GitHub Actions") == "GitHub Actions"


def test_subsumcao_aspnet_core():
    assert encontrar("Desenvolvedor ASP.NET Core") == ".NET Core"


def test_subsumcao_azure_devops():
    assert encontrar("Engenheiro Azure DevOps") == "Azure DevOps"


def test_subsumcao_google_cloud():
    assert encontrar("Arquiteto Google Cloud") == "Google Cloud"


def test_subsumcao_ruby_on_rails():
    assert encontrar("Desenvolvedor Ruby on Rails") == "Ruby on Rails"


def test_subsumcao_kotlin_multiplatform():
    assert encontrar("Dev Kotlin Multiplatform") == "Kotlin Multiplatform"


# ---------------------------------------------------------------------------
# 4. Nível de experiência (6 asserções)
# ---------------------------------------------------------------------------
def test_nivel_sr_silva_nao_e_senior():
    # "Sr." é abreviatura de Senhor — não é nível Sênior.
    assert nivel("Analista de Suporte", "reportar-se ao Sr. Silva") == "Não Especificado"


def test_nivel_sr_sem_ponto_e_senior():
    assert nivel("Dev Sr", "") == "Sênior"


def test_nivel_plr_nao_e_pleno():
    # PLR = Participação nos Lucros, comum em benefícios.
    assert nivel("Analista PLR", "benefícios incluem PLR") == "Não Especificado"


def test_nivel_titulo_vence_resumo():
    assert nivel("Desenvolvedor Júnior", "atuar com seniores") == "Júnior"


def test_nivel_pleno():
    assert nivel("Desenvolvedor Pleno", "") == "Pleno"


def test_nivel_estagio():
    assert nivel("Estágio em TI", "") == "Estágio"


# ---------------------------------------------------------------------------
# 5. Modalidade de trabalho (5 asserções)
# ---------------------------------------------------------------------------
def test_modalidade_remota():
    assert modalidade("", "vaga 100% remota", "São Paulo") == "Remota"


def test_modalidade_hibrida():
    assert modalidade("", "modelo híbrido 2x na semana", "São Paulo") == "Híbrida"


def test_modalidade_localizacao_ausente():
    assert modalidade("", "vaga de desenvolvedor", "N/A") == "Não Especificada"


def test_modalidade_presencial_por_localizacao():
    assert modalidade("", "vaga de desenvolvedor", "São Paulo") == "Presencial"


def test_modalidade_todo_brasil_e_remota():
    assert modalidade("", "vaga de desenvolvedor", "Todo Brasil") == "Remota"


# ---------------------------------------------------------------------------
# 6. config.py — variáveis de ambiente inválidas (3 asserções)
# ---------------------------------------------------------------------------
def test_config_max_paginas_invalido_usa_padrao(monkeypatch):
    monkeypatch.setenv("TALENTPULSE_MAX_PAGINAS", "abc")
    try:
        importlib.reload(config)
        assert config.MAX_PAGINAS == 3
    finally:
        monkeypatch.undo()
        importlib.reload(config)


def test_config_max_paginas_valido_e_honrado(monkeypatch):
    monkeypatch.setenv("TALENTPULSE_MAX_PAGINAS", "5")
    try:
        importlib.reload(config)
        assert config.MAX_PAGINAS == 5
    finally:
        monkeypatch.undo()
        importlib.reload(config)


def test_config_delay_invalido_usa_padrao(monkeypatch):
    monkeypatch.setenv("TALENTPULSE_DELAY_LISTA_MIN", "xyz")
    try:
        importlib.reload(config)
        assert config.DELAY_LISTA_MIN == 2.0
    finally:
        monkeypatch.undo()
        importlib.reload(config)


# ---------------------------------------------------------------------------
# 7. robots.txt e extrair_resumo com driver falso (4 asserções)
# ---------------------------------------------------------------------------
class _FakeRobotsResponse:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def raise_for_status(self):
        return None

    def iter_content(self, chunk_size=65_536):
        # robots.txt canônico do caso real: detalhe legado bloqueado.
        yield b"User-agent: *\nDisallow: /detailvacancy.aspx\n"


def test_verificar_robots_respeita_disallow(monkeypatch):
    monkeypatch.setattr(
        coleta_dados.requests,
        "get",
        lambda url, headers=None, timeout=None, stream=False: _FakeRobotsResponse(),
    )
    parser = coleta_dados.verificar_robots(config.INFOJOBS_URL_BASE)
    assert not parser.can_fetch(
        "*", "https://www.infojobs.com.br/detailvacancy.aspx?id=123"
    )


def test_verificar_robots_falha_recusa_coleta_fail_closed(monkeypatch):
    def _sem_rede(url, headers=None, timeout=None, stream=False):
        raise OSError("sem rede")

    monkeypatch.setattr(coleta_dados.requests, "get", _sem_rede)
    parser = coleta_dados.verificar_robots(config.INFOJOBS_URL_BASE)
    assert not parser.can_fetch("*", config.INFOJOBS_URL_BASE)


class _FakeRobots:
    def __init__(self, permitir=True):
        self.permitir = permitir

    def can_fetch(self, useragent, url):
        return self.permitir


class _FakeDriver:
    def __init__(self, page_source="", falhar_get=False):
        self.page_source = page_source
        self.falhar_get = falhar_get
        self.back_calls = 0

    def get(self, url):
        if self.falhar_get:
            raise RuntimeError("navegador morreu antes de navegar")

    def back(self):
        self.back_calls += 1


def test_extrair_resumo_bloqueado_pelo_robots():
    driver = _FakeDriver()
    resultado = coleta_dados.extrair_resumo(
        driver, "https://www.infojobs.com.br/detailvacancy.aspx?id=1",
        _FakeRobots(permitir=False),
    )
    assert resultado == coleta_dados.RESUMO_BLOQUEADO_ROBOTS


def test_extrair_resumo_get_falha_nao_volta(monkeypatch):
    monkeypatch.setattr(time, "sleep", lambda *args, **kwargs: None)
    driver = _FakeDriver(falhar_get=True)
    resultado = coleta_dados.extrair_resumo(
        driver, "https://www.infojobs.com.br/vaga-de-teste.aspx",
        _FakeRobots(permitir=True),
    )
    assert resultado == coleta_dados.RESUMO_ERRO and driver.back_calls == 0


def test_extrair_resumo_ok_volta_uma_vez(monkeypatch):
    monkeypatch.setattr(time, "sleep", lambda *args, **kwargs: None)
    html = (
        '<html><body><p class="mb-16 text-break white-space-pre-line">'
        "Descrição da vaga com Python e Go.</p></body></html>"
    )
    driver = _FakeDriver(page_source=html)
    resultado = coleta_dados.extrair_resumo(
        driver, "https://www.infojobs.com.br/vaga-de-teste.aspx",
        _FakeRobots(permitir=True),
    )
    # Corrigido em P1 (antes: os SELETORES_DESCRICAO usavam {"class_": ...}
    # no dicionário de attrs, e o bs4 só reconhece "class" nessa posição —
    # a descrição nunca era encontrada e o resumo virava
    # RESUMO_NAO_ENCONTRADO; ver AUDIT-FIX-REPORT.md §8). Agora a
    # descrição é encontrada e o driver volta à lista exatamente 1x.
    assert resultado == "Descrição da vaga com Python e Go." and driver.back_calls == 1


# ---------------------------------------------------------------------------
# 7b. Seletores bs4 — regressão do bug "class_" → "class" (P1)
# ---------------------------------------------------------------------------
def test_seletor_cards_encontra_cards_reais():
    # Antes da correção, find_all("div", {"class_": "js_rowCard"}) devolvia
    # [] — a coleta real encontrava 0 cards e abortava a página.
    from bs4 import BeautifulSoup

    html = (
        '<html><body>'
        '<div class="js_rowCard"><a class="text-decoration-none" href="/vaga-1">'
        '<h2 class="h3 font-weight-bold text-body mb-8">Dev Python</h2></a>'
        '<div class="text-body"><strong>Empresa A</strong></div>'
        '<div class="small text-medium mr-24">São Paulo, SP</div></div>'
        '<div class="js_rowCard"><a class="text-decoration-none" href="/vaga-2">'
        '<h2 class="h3 font-weight-bold text-body mb-8">Dev Go</h2></a>'
        '<div class="text-body"><strong>Empresa B</strong></div>'
        '<div class="small text-medium mr-24">Belo Horizonte, MG</div></div>'
        "</body></html>"
    )
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.find_all(*coleta_dados.SELETOR_CARDS)
    assert len(cards) == 2


def test_extrair_card_encontra_empresa_e_localizacao():
    # Antes da correção, empresa e localização sempre voltavam "N/A"
    # (SELETOR_EMPRESA/SELETOR_LOCALIZACAO com {"class_": ...}).
    from bs4 import BeautifulSoup

    html = (
        '<div class="js_rowCard"><a class="text-decoration-none" href="/vaga-1">'
        '<h2 class="h3 font-weight-bold text-body mb-8">Dev Python</h2></a>'
        '<div class="text-body"><strong>Empresa A</strong></div>'
        '<div class="small text-medium mr-24">São Paulo, SP</div></div>'
    )
    card = BeautifulSoup(html, "html.parser").find(*coleta_dados.SELETOR_CARDS)
    dados = coleta_dados.extrair_card(card)
    assert dados["titulo"] == "Dev Python"
    assert dados["empresa"] == "Empresa A"
    assert dados["localizacao"] == "São Paulo"
    assert dados["link"] == "https://www.infojobs.com.br/vaga-1"


# ---------------------------------------------------------------------------
# 8. Dashboard — DataFrame pequeno (slider) e vazio (2 asserções)
# ---------------------------------------------------------------------------
def _escrever_excel_teste(caminho, linhas):
    colunas = [
        "titulo", "empresa", "localizacao", "link", "resumo",
        "tecnologias_encontradas", "nivel_experiencia",
        "modalidade_trabalho", "data_coleta",
    ]
    pd.DataFrame(linhas, columns=colunas).to_excel(caminho, index=False)


def test_dashboard_frame_pequeno_slider_nao_quebra(tmp_path, monkeypatch):
    caminho = tmp_path / "vagas_infojobs_processadas.xlsx"
    _escrever_excel_teste(caminho, [
        ["Desenvolvedor Python Sênior", "Empresa A", "São Paulo",
         "https://www.infojobs.com.br/vaga-1", "Vaga Python remoto.",
         "Python, Go", "Sênior", "Remota", "2026-12-05 09:00:00"],
        ["Desenvolvedor Júnior", "Empresa B", "Belo Horizonte",
         "https://www.infojobs.com.br/vaga-2", "Vaga júnior presencial.",
         "Python", "Júnior", "Presencial", "2026-12-05 09:00:00"],
        ["Analista de Dados Pleno", "Empresa C", "Rio de Janeiro",
         "https://www.infojobs.com.br/vaga-3", "Vaga de dados híbrida.",
         "SQL, Power BI", "Pleno", "Híbrida", "2026-12-05 09:00:00"],
    ])
    monkeypatch.setattr(config, "ARQUIVO_PROCESSADO", caminho)
    dashboard_app = importlib.import_module("dashboard_app")
    # Com 3 vagas o slider antigo (mínimo 10) quebraria: os limites agora
    # derivam do tamanho real do DataFrame filtrado.
    assert dashboard_app.limite_max_tabela == 3 and dashboard_app.num_linhas_para_exibir == 3


def test_dashboard_frame_vazio_para_gracioamente(tmp_path, monkeypatch):
    caminho = tmp_path / "vagas_infojobs_processadas.xlsx"
    _escrever_excel_teste(caminho, [])
    monkeypatch.setattr(config, "ARQUIVO_PROCESSADO", caminho)
    dashboard_app = sys.modules["dashboard_app"]
    parou = False
    try:
        importlib.reload(dashboard_app)
    except StopExecution:
        parou = True
    assert parou
