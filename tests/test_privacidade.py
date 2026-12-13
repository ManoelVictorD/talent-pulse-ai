"""Testes da desidentificação (LGPD) e da retenção (privacidade.py).

O fallback por regex é testado diretamente (sem dependências); o
caminho Presidio é testado quando instalado — o job `presidio` do CI
(`.github/workflows/ci.yml`) instala o Presidio + modelo spaCy num
ambiente isolado e roda esta suíte inteira lá (ver
docs/privacidade-lgpd.md). Sem o Presidio, o teste do caminho real é
pulado e a função degrada para o regex sem ele.

Executar: ``python -m pytest tests/test_privacidade.py -v``
"""

from __future__ import annotations

import pandas as pd
import pytest

import privacidade

# 529.982.247-25 é o CPF de exemplo canônico (dígitos válidos).
CPF_VALIDO = "529.982.247-25"
CPF_VALIDO_DIGITOS = "52998224725"
CPF_INVALIDO = "111.111.111-11"  # dígitos repetidos
CPF_CHECKSUM_ERRADO = "529.982.247-26"  # último dígito errado


def test_cpf_valido_formatado_e_digitos():
    assert privacidade._cpf_valido(CPF_VALIDO)
    assert privacidade._cpf_valido(CPF_VALIDO_DIGITOS)


def test_cpf_invalido_repetido_e_checksum():
    assert not privacidade._cpf_valido(CPF_INVALIDO)
    assert not privacidade._cpf_valido(CPF_CHECKSUM_ERRADO)
    assert not privacidade._cpf_valido("123")


def test_desidentificar_email_telefone_e_cpf():
    texto = (
        "Fale com Ana pelo e-mail ana.souza@empresa.com.br ou "
        f"(11) 98765-4321. CPF: {CPF_VALIDO}."
    )
    resultado = privacidade.desidentificar_texto(texto, usar_presidio=False)
    assert "ana.souza@empresa.com.br" not in resultado
    assert "<EMAIL>" in resultado
    assert "98765-4321" not in resultado
    assert "<TELEFONE>" in resultado
    assert CPF_VALIDO not in resultado
    assert "<CPF>" in resultado
    assert "Fale com Ana" in resultado  # o resto do texto é preservado


def test_cpf_invalido_nao_e_substituido():
    texto = f"ID interno {CPF_INVALIDO} não é CPF."
    resultado = privacidade.desidentificar_texto(texto, usar_presidio=False)
    assert CPF_INVALIDO in resultado  # sem dígito válido, preserva


def test_texto_sem_pii_nao_muda():
    texto = "Vaga de Desenvolvedor Python com Django e AWS."
    assert privacidade.desidentificar_texto(texto, usar_presidio=False) == texto


def test_desidentificar_dataframe_conta_trocas():
    df = pd.DataFrame(
        [
            {
                "titulo": "Dev Python",
                "resumo": "Contato: rh@empresa.com.",
                "resumo_limpo": "Contato: rh@empresa.com.",
            },
            {
                "titulo": "Dev Go",
                "resumo": "Vaga sem dados pessoais.",
                "resumo_limpo": "Vaga sem dados pessoais.",
            },
        ]
    )
    limpo, trocas = privacidade.desidentificar_dataframe(df, usar_presidio=False)
    assert trocas == 2  # 1 e-mail em cada uma das 2 colunas da linha 1
    assert "rh@empresa.com" not in limpo.iloc[0]["resumo"]
    assert "<EMAIL>" in limpo.iloc[0]["resumo"]
    assert limpo.iloc[1]["resumo"] == "Vaga sem dados pessoais."
    # O DataFrame original não é modificado.
    assert "rh@empresa.com" in df.iloc[0]["resumo"]


def test_desidentificar_dataframe_sem_colunas_de_texto():
    df = pd.DataFrame([{"titulo": "Dev Python"}])
    limpo, trocas = privacidade.desidentificar_dataframe(df, usar_presidio=False)
    assert trocas == 0 and len(limpo) == 1


def test_aplicar_retencao_descarta_antigas_e_sem_data():
    df = pd.DataFrame(
        [
            {"titulo": "Antiga", "data_coleta": "2020-01-01 10:00:00"},
            {"titulo": "Recente", "data_coleta": "2026-12-05 10:00:00"},
            {"titulo": "Sem data", "data_coleta": None},
        ]
    )
    # Fail-closed (auditoria 13/12): sem data válida não há como
    # provar que a linha está dentro do prazo — ela é descartada.
    filtrado, removidos = privacidade.aplicar_retencao(df, dias=365)
    assert removidos == 2
    assert set(filtrado["titulo"]) == {"Recente"}


def test_aplicar_retencao_sem_coluna_descarta_tudo_fail_closed():
    df = pd.DataFrame([{"titulo": "Dev Python"}])
    filtrado, removidos = privacidade.aplicar_retencao(df, dias=365)
    assert removidos == 1 and len(filtrado) == 0


def test_excluir_vaga_por_link():
    df = pd.DataFrame(
        [
            {"titulo": "A", "link": "https://x/1"},
            {"titulo": "B", "link": "https://x/2"},
        ]
    )
    filtrado, removidos = privacidade.excluir_vaga_por_link(df, "https://x/1")
    assert removidos == 1
    assert list(filtrado["titulo"]) == ["B"]
    _, removidos = privacidade.excluir_vaga_por_link(df, "https://x/inexistente")
    assert removidos == 0


@pytest.mark.skipif(
    not privacidade.presidio_disponivel(),
    reason="Presidio sem modelo spaCy neste ambiente — caminho regex cobre",
)
def test_presidio_caminho_real_quando_disponivel():
    texto = f"Contato: rh@empresa.com e CPF {CPF_VALIDO}."
    resultado = privacidade.desidentificar_texto(texto, usar_presidio=True)
    assert "rh@empresa.com" not in resultado
    assert CPF_VALIDO not in resultado
