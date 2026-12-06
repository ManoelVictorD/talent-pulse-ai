"""Testes das métricas do pipeline (metricas.py).

Só a biblioteca padrão é exercitada na renderização; o resumo a
partir do Excel usa pandas (dependência real dos testes).

Executar: ``python -m pytest tests/test_metricas.py -v``
"""

from __future__ import annotations

import pandas as pd
import pytest

import config
import metricas


def test_renderizar_formato_prometheus_com_help_type_e_rotulos():
    m = metricas.Metricas()
    m.definir("talentpulse_vagas_processadas", "Vagas.", 42)
    m.definir(
        "talentpulse_vagas_por_fonte",
        "Por fonte.",
        30,
        {"fonte": "arbeitnow"},
    )
    m.incrementar("talentpulse_coletas_total", "Coletas.", 1, {"etapa": "coleta"})
    m.incrementar("talentpulse_coletas_total", "Coletas.", 2, {"etapa": "coleta"})
    texto = m.renderizar()
    assert "# HELP talentpulse_vagas_processadas Vagas." in texto
    assert "# TYPE talentpulse_vagas_processadas gauge" in texto
    assert "talentpulse_vagas_processadas 42" in texto
    assert 'talentpulse_vagas_por_fonte{fonte="arbeitnow"} 30' in texto
    assert "# TYPE talentpulse_coletas_total counter" in texto
    # Contador acumula: 1 + 2 = 3.
    assert 'talentpulse_coletas_total{etapa="coleta"} 3' in texto


def test_contador_sem_total_e_rejeitado():
    m = metricas.Metricas()
    with pytest.raises(ValueError, match="_total"):
        m.incrementar("talentpulse_coletas", "Sem sufixo.", 1)


def test_rotulo_escapa_aspas_e_quebra_de_linha():
    m = metricas.Metricas()
    m.definir("talentpulse_x", "X.", 1, {"fonte": 'a"b\nc'})
    assert r'talentpulse_x{fonte="a\"b\nc"} 1' in m.renderizar()


def test_salvar_escreve_prom_atomico(tmp_path):
    m = metricas.Metricas()
    m.definir("talentpulse_vagas_processadas", "Vagas.", 7)
    caminho = m.salvar(tmp_path / "metrics.prom")
    assert caminho.read_text(encoding="utf-8") == m.renderizar()
    # Não sobra arquivo temporário.
    assert not list(tmp_path.glob("*.tmp"))


def _escrever_excel_teste(caminho):
    pd.DataFrame(
        [
            {"titulo": "A", "fonte": "arbeitnow", "nivel_experiencia": "Sênior",
             "modalidade_trabalho": "Remota"},
            {"titulo": "B", "fonte": "arbeitnow", "nivel_experiencia": "Júnior",
             "modalidade_trabalho": "Remota"},
            {"titulo": "C", "fonte": "adzuna", "nivel_experiencia": "Pleno",
             "modalidade_trabalho": "Híbrida"},
        ]
    ).to_excel(caminho, index=False)


def test_resumo_execucao_le_excel_e_emite_por_fonte(tmp_path):
    caminho = tmp_path / "vagas_infojobs_processadas.xlsx"
    _escrever_excel_teste(caminho)
    m = metricas.resumo_execucao(caminho)
    texto = m.renderizar()
    assert "talentpulse_vagas_processadas 3" in texto
    assert 'talentpulse_vagas_por_fonte{fonte="arbeitnow"} 2' in texto
    assert 'talentpulse_vagas_por_fonte{fonte="adzuna"} 1' in texto
    assert 'talentpulse_vagas_por_nivel{nivel="Sênior"} 1' in texto
    assert 'talentpulse_vagas_por_modalidade{modalidade="Remota"} 2' in texto
    assert "talentpulse_execucao_ultima_timestamp" in texto


def test_resumo_execucao_sem_arquivo_falha_claro(tmp_path):
    with pytest.raises(FileNotFoundError, match="não encontrado"):
        metricas.resumo_execucao(tmp_path / "inexistente.xlsx")


def test_pushgateway_recusa_esquema_invalido():
    m = metricas.Metricas()
    m.definir("talentpulse_vagas_processadas", "Vagas.", 1)
    with pytest.raises(ValueError, match="esquema inválido"):
        metricas.enviar_pushgateway(m, "file:///tmp/x")
    with pytest.raises(ValueError, match="esquema inválido"):
        metricas.enviar_pushgateway(m, "gopher://localhost:70/x")


def test_pushgateway_http_remoto_recusado():
    m = metricas.Metricas()
    m.definir("talentpulse_vagas_processadas", "Vagas.", 1)
    with pytest.raises(ValueError, match="localhost"):
        metricas.enviar_pushgateway(m, "http://192.168.1.10:9091")
    with pytest.raises(ValueError, match="localhost"):
        metricas.enviar_pushgateway(m, "http://pushgateway.exemplo.com:9091")


def test_pushgateway_http_localhost_e_https_aceitos(monkeypatch):
    import urllib.request

    chamadas = []

    class _Resposta:
        status = 202

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def _urlopen_fake(requisicao, timeout=10):
        chamadas.append(requisicao.full_url)
        return _Resposta()

    monkeypatch.setattr(urllib.request, "urlopen", _urlopen_fake)
    m = metricas.Metricas()
    m.definir("talentpulse_vagas_processadas", "Vagas.", 1)
    metricas.enviar_pushgateway(m, "http://localhost:9091")
    metricas.enviar_pushgateway(m, "http://127.0.0.1:9091")
    metricas.enviar_pushgateway(m, "https://pushgateway.exemplo.com:9091")
    assert len(chamadas) == 3
    assert chamadas[0].startswith("http://localhost:9091/metrics/job/")


def test_main_resumo_escreve_arquivo(tmp_path, monkeypatch):
    excel = tmp_path / "vagas_infojobs_processadas.xlsx"
    _escrever_excel_teste(excel)
    monkeypatch.setattr(config, "ARQUIVO_PROCESSADO", excel)
    monkeypatch.setattr(config, "METRICAS_ARQUIVO", tmp_path / "metrics.prom")
    assert metricas.main(["--resumo", "--status", "ok"]) == 0
    texto = (tmp_path / "metrics.prom").read_text(encoding="utf-8")
    assert "talentpulse_vagas_processadas 3" in texto
    assert 'talentpulse_execucao_status{etapa="resumo"} 1' in texto


def test_main_sem_excel_retorna_1(tmp_path, monkeypatch):
    monkeypatch.setattr(
        config, "ARQUIVO_PROCESSADO", tmp_path / "inexistente.xlsx"
    )
    monkeypatch.setattr(config, "METRICAS_ARQUIVO", tmp_path / "metrics.prom")
    assert metricas.main(["--resumo"]) == 1
    assert not (tmp_path / "metrics.prom").exists()
