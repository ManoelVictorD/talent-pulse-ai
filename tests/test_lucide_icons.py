"""Testes P2 — ícones Lucide no dashboard Streamlit (TalentPulse AI).

Cobre o que o P2 adicionou (ver ``lucide_icons.py`` e ``dashboard_app.py``):

- todo ícone usado pelo dashboard existe em ``lucide_icons.ICONES``;
- ``icone()`` devolve SVG válido (XML bem formado, decorativo, com o
  tamanho pedido e só primitivas SVG);
- o dashboard não usa mais emoji como ícone de interface (a única
  exceção documentada é o ``page_icon`` do ``set_page_config`` — a API
  do Streamlit só aceita emoji ou URL de imagem ali);
- os títulos/subheaders viraram markdown com o SVG Lucide (``st.title``
  e ``st.subheader`` são só texto e não aceitam HTML).

Executar: ``python -m pytest tests/ -v``
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

import lucide_icons
from lucide_icons import ICONES, icone

REPO_ROOT = Path(__file__).resolve().parent.parent
DASHBOARD = (REPO_ROOT / "dashboard_app.py").read_text(encoding="utf-8")

# Emojis (pictogramas + dingbats + setas). O ⚡ do page_icon é a única
# ocorrência permitida — e só nas duas linhas documentadas.
EMOJI = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]")


def test_todos_os_icones_usados_pelo_dashboard_existem():
    usados = sorted(set(re.findall(r"icone\('([a-z0-9-]+)'", DASHBOARD)))
    assert usados, "dashboard_app.py não chama icone() nenhuma vez"
    for nome in usados:
        assert nome in ICONES, f"dashboard usa icone('{nome}'), mas ICONES não o tem"


def test_icone_devolve_svg_valido_com_o_tamanho_pedido():
    for nome in sorted(ICONES):
        svg = icone(nome, 24)
        # O SVG é um literal estático do próprio módulo (lucide_icons.ICONES),
        # nunca entrada externa — não há XML não confiável para atacar aqui.
        raiz = ET.fromstring(svg)  # nosec B314
        assert raiz.tag.endswith("svg"), nome
        assert raiz.attrib["aria-hidden"] == "true", nome
        assert raiz.attrib["stroke"] == "currentColor", nome
        assert raiz.attrib["fill"] == "none", nome
        assert raiz.attrib["viewBox"] == "0 0 24 24", nome
        assert raiz.attrib["width"] == "24" and raiz.attrib["height"] == "24", nome
        filhos = list(raiz)
        assert filhos, f"{nome}: SVG sem elementos internos"
        assert all(
            filho.tag.split("}")[-1] in {"path", "circle", "rect", "line", "polyline"}
            for filho in filhos
        ), f"{nome}: elemento não-primitivo no SVG"
    assert 'width="32"' in icone("rocket", 32)
    assert 'width="18"' in icone("map-pin", 18)


def test_icone_desconhecido_falha_alto():
    try:
        icone("nao-existe")
    except KeyError:
        pass
    else:
        raise AssertionError("icone('nao-existe') deveria levantar KeyError")


def test_dashboard_sem_emoji_como_icone_de_interface():
    for i, linha in enumerate(DASHBOARD.splitlines(), 1):
        for m in EMOJI.finditer(linha):
            assert m.group() == "⚡" and 15 <= i <= 25, (
                f"linha {i}: emoji {m.group()!r} fora do page_icon documentado: "
                f"{linha.strip()[:100]}"
            )


def test_dashboard_sem_st_title_subheader_ou_sidebar_header():
    assert "st.title(" not in DASHBOARD, "st.title ainda usado (é só texto — o ícone vai via markdown h1)"
    assert "st.subheader(" not in DASHBOARD, "st.subheader ainda usado (é só texto — o ícone vai via markdown h3)"
    assert "st.sidebar.header(" not in DASHBOARD, "st.sidebar.header ainda usado (é só texto — o ícone vai via markdown h2)"


def test_dashboard_titulos_com_icone_lucide_e_texto():
    # Título principal (h1) e seções (h3) com o ícone + o texto de antes.
    for trecho in [
        "{icone('rocket', 32)} TalentPulse AI: Dashboard de Vagas de Desenvolvedor Software",
        "{icone('settings', 22)} Configurações de Análise",
        "{icone('chart-column', 22)} Resumo da Análise (Dados Filtrados)",
        "{icone('trending-up', 22)} Gráficos de Análise Dinâmica e Tendências",
        "{icone('flame', 22)} Heatmap de Habilidades vs. Contexto",
        "{icone('book-open', 22)} Detalhes das Vagas Filtradas",
        "{icone('heart', 16)} e Python",
    ]:
        assert trecho in DASHBOARD, f"trecho ausente no dashboard: {trecho}"
    # Rótulos das métricas: st.metric só aceita texto puro — o emoji saiu
    # e o rótulo ficou só texto (sem ícone, sem emoji).
    for rotulo in [
        '"Total de Vagas Filtradas"',
        '"Média de Tecnologias por Vaga"',
        '"Vagas com Resumo Completo"',
        '"Empresas Únicas"',
    ]:
        assert rotulo in DASHBOARD, f"rótulo de métrica ausente: {rotulo}"
