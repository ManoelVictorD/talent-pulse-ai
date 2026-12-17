"""Auditoria especializada 17/12/2026 — regressões visuais/a11y do dashboard.

Achados com evidência (Streamlit real + axe): tema claro padrão do
Streamlit com CSS escuro por cima deixava o valor dos filtros quase
invisível (color-contrast), gráficos matplotlib sem alt (image-alt),
placeholder do multiselect em inglês, sidebar expandida cobrindo o
celular e delta zero como pílula vazia.
"""
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _ler(nome):
    return open(os.path.join(ROOT, nome), encoding="utf-8").read()


def test_tema_escuro_declarado_no_config():
    cfg = _ler(".streamlit/config.toml")
    assert "[theme]" in cfg
    assert 'base = "dark"' in cfg
    assert 'toolbarMode = "viewer"' in cfg


def test_todos_os_graficos_pyplot_tem_alt():
    fonte = _ler("dashboard_app.py")
    chamadas = re.findall(r"st\.pyplot\(([^)]*)\)", fonte)
    assert len(chamadas) == 6
    assert all("alt=" in c for c in chamadas)


def test_placeholder_ptbr_e_sidebar_auto():
    fonte = _ler("dashboard_app.py")
    assert 'placeholder="Escolha as tecnologias"' in fonte
    assert 'initial_sidebar_state="auto"' in fonte
    assert "delta=delta_vagas if delta_vagas != 0 else None" in fonte
