"""Stubs de dependências pesadas / de UI para a suíte de fumaça.

O objetivo é testar os módulos reais do repositório (``config``,
``processamento_dados`` e ``coleta_dados``) sem precisar de navegador,
sem o servidor Streamlit e sem renderizar gráficos:

- ``selenium`` / ``webdriver_manager``: stubados — nenhum Chrome é aberto;
  os testes de ``extrair_resumo`` usam drivers falsos escritos à mão.
- ``streamlit``: stubado — importar ``dashboard_app`` executa o corpo do
  módulo (``st.set_page_config``, filtros, gráficos); o stub devolve
  valores neutros (primeira opção dos selects, lista vazia no
  multiselect, valor padrão do slider) e ``st.stop()`` levanta
  ``StopExecution`` para simular a parada do Streamlit.
- ``matplotlib`` / ``seaborn`` / ``plotly`` / ``wordcloud``: stubados —
  os gráficos nunca são renderizados; só a lógica de dados do dashboard
  é exercitada.

Dependências reais usadas pelos testes: ``pandas``, ``numpy``,
``python-dotenv``, ``beautifulsoup4`` e ``openpyxl`` (leitura/escrita do
Excel de teste). No CI elas vêm de ``requirements.txt``.
"""

from __future__ import annotations

import sys
import types
from contextlib import contextmanager
from unittest.mock import MagicMock


class StopExecution(Exception):
    """Simula o ``st.stop()`` do Streamlit (que interrompe o script)."""


# ---------------------------------------------------------------------------
# Streamlit
# ---------------------------------------------------------------------------
class _Column:
    """Uma coluna do layout: só precisa de ``metric`` nos testes.

    O dashboard usa as colunas também como gerenciadores de contexto
    (``with col_graf1:``), por isso implementa o protocolo.
    """

    def __init__(self) -> None:
        self.metric = MagicMock()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class _Sidebar:
    def header(self, *args, **kwargs):
        return None

    def markdown(self, *args, **kwargs):
        return None

    def selectbox(self, label, options, **kwargs):
        # Filtro neutro: primeira opção ("Todos" / "Todas" / ...).
        return options[0]

    def multiselect(self, label, options, **kwargs):
        return []


@contextmanager
def _nullcontext(*args, **kwargs):
    yield MagicMock()


def _cache_data(*args, **kwargs):
    """``@st.cache_data(ttl=...)`` vira identidade: sem cache nos testes."""

    def decorator(func):
        return func

    # Suporta uso com e sem parênteses.
    if args and callable(args[0]) and not kwargs:
        return args[0]
    return decorator


def _build_streamlit_stub() -> types.ModuleType:
    mod = types.ModuleType("streamlit")
    mod.set_page_config = MagicMock()
    mod.title = MagicMock()
    mod.markdown = MagicMock()
    mod.subheader = MagicMock()
    mod.header = MagicMock()
    mod.info = MagicMock()
    mod.warning = MagicMock()
    mod.error = MagicMock()
    mod.success = MagicMock()
    mod.write = MagicMock()
    mod.pyplot = MagicMock()
    mod.plotly_chart = MagicMock()
    mod.dataframe = MagicMock()
    mod.cache_data = _cache_data
    mod.spinner = _nullcontext
    mod.container = _nullcontext
    mod.expander = _nullcontext
    mod.sidebar = _Sidebar()
    mod.column_config = MagicMock()

    def _columns(spec, **kwargs):
        n = len(spec) if isinstance(spec, (list, tuple)) else int(spec)
        return [_Column() for _ in range(n)]

    def _slider(label, min_value=None, max_value=None, value=None, **kwargs):
        return value

    def _stop():
        raise StopExecution("st.stop() chamado")

    mod.columns = _columns
    mod.slider = _slider
    mod.stop = _stop
    return mod


# ---------------------------------------------------------------------------
# Selenium + webdriver-manager (só para importar coleta_dados.py)
# ---------------------------------------------------------------------------
class TimeoutException(Exception):
    """Exceção real (o código a captura em ``except``)."""


class WebDriverException(Exception):
    """Exceção real (o código a captura em ``except``)."""


def _build_selenium_stubs() -> None:
    selenium = types.ModuleType("selenium")
    webdriver = types.ModuleType("selenium.webdriver")
    common = types.ModuleType("selenium.common")
    exceptions = types.ModuleType("selenium.common.exceptions")
    exceptions.TimeoutException = TimeoutException
    exceptions.WebDriverException = WebDriverException
    chrome = types.ModuleType("selenium.webdriver.chrome")
    options = types.ModuleType("selenium.webdriver.chrome.options")
    options.Options = MagicMock
    service = types.ModuleType("selenium.webdriver.chrome.service")
    service.Service = MagicMock
    common_by = types.ModuleType("selenium.webdriver.common")
    by = types.ModuleType("selenium.webdriver.common.by")
    by.By = MagicMock
    support = types.ModuleType("selenium.webdriver.support")
    expected_conditions = types.ModuleType(
        "selenium.webdriver.support.expected_conditions"
    )
    expected_conditions.element_to_be_clickable = MagicMock()
    expected_conditions.presence_of_element_located = MagicMock()
    ui = types.ModuleType("selenium.webdriver.support.ui")
    ui.WebDriverWait = MagicMock

    webdriver.Chrome = MagicMock
    webdriver.ChromeOptions = MagicMock
    selenium.webdriver = webdriver

    for name, mod in {
        "selenium": selenium,
        "selenium.webdriver": webdriver,
        "selenium.common": common,
        "selenium.common.exceptions": exceptions,
        "selenium.webdriver.chrome": chrome,
        "selenium.webdriver.chrome.options": options,
        "selenium.webdriver.chrome.service": service,
        "selenium.webdriver.common": common_by,
        "selenium.webdriver.common.by": by,
        "selenium.webdriver.support": support,
        "selenium.webdriver.support.expected_conditions": expected_conditions,
        "selenium.webdriver.support.ui": ui,
    }.items():
        sys.modules[name] = mod

    wdm = types.ModuleType("webdriver_manager")
    wdm_chrome = types.ModuleType("webdriver_manager.chrome")
    wdm_chrome.ChromeDriverManager = MagicMock
    sys.modules["webdriver_manager"] = wdm
    sys.modules["webdriver_manager.chrome"] = wdm_chrome


# ---------------------------------------------------------------------------
# Bibliotecas de plotagem (o dashboard nunca renderiza nos testes)
# ---------------------------------------------------------------------------
def _build_plotting_stubs() -> None:
    matplotlib = types.ModuleType("matplotlib")
    pyplot = types.ModuleType("matplotlib.pyplot")
    pyplot.rcParams = MagicMock()

    def _make_ax():
        # O dashboard desempacota 3 valores de ax.pie(...) (gráfico 4).
        ax = MagicMock()
        ax.pie = MagicMock(return_value=(MagicMock(), MagicMock(), MagicMock()))
        return ax

    pyplot.subplots = lambda *args, **kwargs: (MagicMock(), _make_ax())
    pyplot.figure = MagicMock(return_value=MagicMock())
    pyplot.close = MagicMock()
    pyplot.savefig = MagicMock()
    pyplot.title = MagicMock()
    pyplot.xlabel = MagicMock()
    pyplot.ylabel = MagicMock()
    pyplot.xticks = MagicMock()
    pyplot.tight_layout = MagicMock()
    pyplot.show = MagicMock()
    matplotlib.pyplot = pyplot
    sys.modules["matplotlib"] = matplotlib
    sys.modules["matplotlib.pyplot"] = pyplot

    sys.modules["seaborn"] = MagicMock()

    plotly = types.ModuleType("plotly")
    plotly_express = types.ModuleType("plotly.express")
    plotly_express.line = MagicMock(return_value=MagicMock())
    plotly.express = plotly_express
    sys.modules["plotly"] = plotly
    sys.modules["plotly.express"] = plotly_express

    wordcloud = types.ModuleType("wordcloud")
    wordcloud.WordCloud = MagicMock
    sys.modules["wordcloud"] = wordcloud


def install_stubs() -> None:
    """Instala todos os stubs em ``sys.modules`` (idempotente)."""
    if "streamlit" not in sys.modules:
        sys.modules["streamlit"] = _build_streamlit_stub()
    if "selenium" not in sys.modules:
        _build_selenium_stubs()
    if "matplotlib" not in sys.modules:
        _build_plotting_stubs()
