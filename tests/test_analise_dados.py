"""Testes da alternativa em texto dos gráficos (a11y, analise_dados.py).

Cobre ``_salvar_resumo_texto`` diretamente — a função só precisa do
dicionário de resultados e de ``config.DATA_DIR``, sem renderizar
gráficos (matplotlib/seaborn são stubados em tests/conftest.py).

Executar: ``python -m pytest tests/test_analise_dados.py -v``
"""

from __future__ import annotations

from collections import Counter

import pandas as pd

import analise_dados
import config


def _resultados_exemplo() -> dict:
    return {
        "localizacao": pd.Series(
            {"São Paulo": 12, "Belo Horizonte": 5, "Rio de Janeiro": 3}
        ),
        "tecnologias": Counter({"Python": 15, "SQL": 8, "Go": 2}),
        "nivel": pd.Series(
            [1, 7, 8, 4, 0],
            index=["Estágio", "Júnior", "Pleno", "Sênior", "Não Especificado"],
        ),
        "modalidade": pd.Series(
            [10, 6, 4, 0],
            index=["Remota", "Híbrida", "Presencial", "Não Especificada"],
        ),
    }


def test_resumo_texto_traz_total_png_e_percentuais(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    analise_dados._salvar_resumo_texto(_resultados_exemplo(), total_vagas=20)
    texto = (tmp_path / "resumo_graficos.txt").read_text(encoding="utf-8")
    # Total de vagas abre o arquivo (sem denominador, o número não diz nada).
    assert "20 vagas processadas" in texto
    # Cada seção diz qual PNG ela reproduz.
    assert "top10_localizacoes.png" in texto
    assert "top10_tecnologias.png" in texto
    assert "nivel_experiencia.png" in texto
    assert "modalidade_trabalho.png" in texto
    # Os números dos gráficos estão no texto, na mesma ordem.
    assert "São Paulo: 12 vagas" in texto
    assert "Python: 15 vagas" in texto
    # Distribuições completas trazem o percentual (o ouvinte não faz a conta).
    assert "Júnior: 7 vagas (35.0%)" in texto
    assert "Remota: 10 vagas (50.0%)" in texto
    # Categorias com zero também aparecem (o gráfico as mostra).
    assert "Não Especificado: 0 vagas (0.0%)" in texto
    # Os "top 10" dizem de quantas categorias são recorte.
    assert "top 10 de 3 localizações" in texto
    assert "top 10 de 3 tecnologias" in texto


def test_resumo_texto_sem_total_explicito_soma_os_niveis(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    analise_dados._salvar_resumo_texto(_resultados_exemplo())
    texto = (tmp_path / "resumo_graficos.txt").read_text(encoding="utf-8")
    assert "20 vagas processadas" in texto
    assert "Pleno: 8 vagas (40.0%)" in texto
