"""Teste adversário — talent-pulse-ai (A21, baseline v2.3).

Entradas hostis, malformadas e absurdas contra os pontos onde dado de
fora entra no sistema: links raspados (SSRF), HTML de vaga (XSS no
dataset), texto livre com dado pessoal (LGPD), DataFrames hostis e
variáveis de ambiente. O sistema deve REJEITAR, neutralizar ou
degradar com segurança — nunca visitar rede interna, nunca executar
fórmula, nunca vazar dado pessoal e nunca travar a coleta.

Roda com: ``python -m pytest tests/test_adversario.py -v`` (o job
``test`` do CI instala o ``requirements.txt`` completo; o ``conftest``
stub o selenium/streamlit — nenhum navegador é aberto).
"""

from __future__ import annotations

import time
import zipfile

import pandas as pd
import pytest

import coleta_dados
import config
import fontes_api
import privacidade
import processamento_dados

CPF_VALIDO = "529.982.247-25"


# ---------------------------------------------------------------------------
# SSRF — o link vem do HTML raspado (influência do site)
# ---------------------------------------------------------------------------
class TestLinksHostis:
    @pytest.mark.parametrize("link", [
        "https://127.0.0.1/",
        "https://127.0.0.1:8080/admin",
        "https://10.0.0.5/",
        "https://192.168.1.1/",
        "https://172.16.0.1/",
        "https://169.254.169.254/latest/meta-data/",
        "https://[::1]/",
        "https://[0:0:0:0:0:0:0:1]/",
        "https://0.0.0.0/",
        "https://" + "user:senha" + "@127.0.0.1/",
        "http://www.infojobs.com.br/",  # http, texto claro
        "javascript:alert(1)",
        "data:text/html,<script>alert(1)</script>",
        "ftp://www.infojobs.com.br/",
        "",
    ])
    def test_link_interno_ou_esquema_estranho_recusado(self, link):
        assert coleta_dados._link_detalhe_permitido(link) is False

    @pytest.mark.parametrize("link", [
        # Codificações alternativas do MESMO IP (teste adversário
        # 2026-12-07 — ANTES do fix, todas passavam como "nome de
        # host": o navegador as resolve para o IP interno).
        "https://2130706433/",          # 127.0.0.1 em decimal
        "https://2130706433/admin",
        "https://0x7f000001/",          # 127.0.0.1 em hexadecimal
        "https://0x7f.0.0.1/",
        "https://0177.0.0.1/",          # 127.0.0.1 em octal
        "https://127.1/",               # forma curta
        "https://127.0.1/",
        "https://3232235521/",          # 192.168.0.1 em decimal
        "https://2852039166/",          # 169.254.169.254 em decimal
        "https://127.0.0.1./",          # ponto final (FQDN)
    ])
    def test_ip_codificado_recusado(self, link):
        assert coleta_dados._link_detalhe_permitido(link) is False

    def test_host_infojobs_publico_permitido(self):
        # Resolver falso: DNS público, sem depender da rede no teste.
        def resolver_publico(host, porta, proto=0):
            return [(2, 1, 6, "", ("93.184.216.34", porta))]

        assert coleta_dados._link_detalhe_permitido(
            "https://www.infojobs.com.br/vagas-de-desenvolvedor-software.aspx",
            resolver=resolver_publico,
        ) is True

    @pytest.mark.parametrize("link", [
        # Auditoria 13/12: host fora da allowlist do Infojobs não é
        # visitado, mesmo sendo público.
        "https://evil.com/",
        "https://123.com/",
        "https://www.infojobs.com.br:8443/vaga",  # porta fora do 443
        "https://" + "user:senha" + "@www.infojobs.com.br/vaga",  # userinfo
    ])
    def test_host_fora_da_allowlist_ou_porta_recusado(self, link):
        assert coleta_dados._link_detalhe_permitido(link) is False

    def test_dns_que_resolve_para_ip_privado_recusado(self):
        def resolver_rebinding(host, porta, proto=0):
            return [(2, 1, 6, "", ("127.0.0.1", porta))]

        assert coleta_dados._link_detalhe_permitido(
            "https://www.infojobs.com.br/vaga", resolver=resolver_rebinding
        ) is False

    def test_falha_de_dns_recusada_fail_closed(self):
        def resolver_quebrado(host, porta, proto=0):
            raise OSError("sem DNS")

        assert coleta_dados._link_detalhe_permitido(
            "https://www.infojobs.com.br/vaga", resolver=resolver_quebrado
        ) is False

    def test_nao_string_recusado(self):
        assert coleta_dados._link_detalhe_permitido(None) is False
        assert coleta_dados._link_detalhe_permitido(123) is False
        assert coleta_dados._link_detalhe_permitido(["https://x/"]) is False


# ---------------------------------------------------------------------------
# HTML hostil da vaga (descrição vem de API pública / raspagem)
# ---------------------------------------------------------------------------
class TestHtmlHostil:
    def test_script_e_style_removidos(self):
        sujo = ("<p>Vaga real</p><script>alert(1)</script>"
                "<style>body{display:none}</style>"
                "<img src=x onerror=alert(2)>")
        limpo = fontes_api._limpar_html(sujo)
        assert "<script" not in limpo
        assert "alert(" not in limpo
        assert "onerror" not in limpo
        assert "Vaga real" in limpo

    def test_html_escapado_duas_vezes_limpo(self):
        sujo = "&lt;script&gt;alert(1)&lt;/script&gt; Vaga"
        limpo = fontes_api._limpar_html(sujo)
        assert "alert(1)" not in limpo
        assert "Vaga" in limpo

    def test_entidades_e_quebras_normalizadas(self):
        sujo = "  Salário&nbsp;  R$ 5.000 &amp; benefícios\n\n  "
        assert fontes_api._limpar_html(sujo) == "Salário R$ 5.000 & benefícios"

    def test_html_vazio_e_none(self):
        assert fontes_api._limpar_html("") == "N/A"
        assert fontes_api._limpar_html(None) == "N/A"
        assert fontes_api._limpar_html("<script></script>") == "N/A"


# ---------------------------------------------------------------------------
# Desidentificação (LGPD) — o dado pessoal está no texto raspado
# ---------------------------------------------------------------------------
class TestDesidentificacaoHostil:
    def test_cpf_valido_mascarado_e_invalido_preservado(self):
        texto = f"CPF {CPF_VALIDO} e CPF 111.111.111-11."
        out = privacidade.desidentificar_texto(texto, usar_presidio=False)
        assert CPF_VALIDO not in out
        assert "<CPF>" in out
        assert "111.111.111-11" in out  # inválido: não é dado pessoal

    def test_email_e_telefone_em_texto_hostil(self):
        texto = ("Contato: <b>ana@empresa.com</b> ou (11) 98765-4321 "
                 "ou 11987654321. <script>roubo@evil.com</script>")
        out = privacidade.desidentificar_texto(texto, usar_presidio=False)
        assert "ana@empresa.com" not in out
        assert "roubo@evil.com" not in out
        assert "98765-4321" not in out
        assert "11987654321" not in out

    def test_texto_gigante_nao_trava(self):
        texto = ("contato ana@empresa.com " * 5000) + CPF_VALIDO
        inicio = time.monotonic()
        out = privacidade.desidentificar_texto(texto, usar_presidio=False)
        assert time.monotonic() - inicio < 5.0
        assert CPF_VALIDO not in out
        assert "ana@empresa.com" not in out

    def test_nao_string_devolvido_como_esta(self):
        assert privacidade.desidentificar_texto(None) is None
        assert privacidade.desidentificar_texto("") == ""
        assert privacidade.desidentificar_texto(123) == 123

    def test_metacaracteres_de_regex_nao_quebram(self):
        texto = "CPF (.*+?^$[]{}|() 529.982.247-25 fim"
        out = privacidade.desidentificar_texto(texto, usar_presidio=False)
        assert CPF_VALIDO not in out


# ---------------------------------------------------------------------------
# Processamento — DataFrame hostil (o dado vem da raspagem)
# ---------------------------------------------------------------------------
class TestDataframeHostil:
    def test_processar_com_valores_hostis_nao_quebra(self):
        df = pd.DataFrame([
            {"titulo": "=2+2", "resumo": "<script>alert(1)</script>",
             "localizacao": "São Paulo, SP", "empresa": "X",
             "link": "https://www.infojobs.com.br/vaga/1"},
            {"titulo": None, "resumo": None, "localizacao": None,
             "empresa": None, "link": None},
            {"titulo": 12345, "resumo": ["lista"], "localizacao": True,
             "empresa": "Y", "link": "https://www.infojobs.com.br/vaga/2"},
            {"titulo": "Dev " + "A" * 100000, "resumo": "x",
             "localizacao": "Remoto", "empresa": "Z",
             "link": "https://www.infojobs.com.br/vaga/3"},
        ])
        out = processamento_dados.processar(df)
        assert len(out) == 4
        assert "modalidade_trabalho" in out.columns

    def test_formula_no_xlsx_vira_texto_nunca_formula(self, tmp_path):
        """O .xlsx é aberto pelo operador no Excel: uma célula
        ``=2+2`` não pode virar fórmula viva. ANTES do fix, o
        ``to_excel`` gravava ``<f>2+2</f>`` (fórmula real — verificado
        em 2026-12-07). O ``salvar_excel_seguro`` reescreve as
        células-fórmula como texto; o teste prova isso lendo o XML do
        arquivo, não confiando no pandas."""
        caminho = tmp_path / "hostil.xlsx"
        df = pd.DataFrame({"titulo": ["=2+2", "@SUM(A1:A2)", "+cmd",
                                      "-2+3", "|calc", "%x", "  =2+2",
                                      "\t=2+2", "normal",
                                      '=HYPERLINK("http://evil","clique")']})
        processamento_dados.salvar_excel_seguro(df, caminho)
        with zipfile.ZipFile(caminho) as z:
            xml = z.read("xl/worksheets/sheet1.xml").decode("utf-8")
        assert "<f>" not in xml
        assert 't="f"' not in xml
        assert 't="str"' not in xml
        # Volta igual: o dado não foi alterado na gravação.
        de_volta = pd.read_excel(caminho)
        assert list(de_volta["titulo"])[:6] == [
            "=2+2", "@SUM(A1:A2)", "+cmd", "-2+3", "|calc", "%x"]
        assert '=HYPERLINK("http://evil","clique")' in list(
            de_volta["titulo"])

    def test_regex_de_tecnologia_com_texto_patologico(self):
        texto = "a" * 100000 + " C++ " + "x" * 100000
        inicio = time.monotonic()
        out = processamento_dados.encontrar_e_normalizar_palavras_chave(texto)
        assert time.monotonic() - inicio < 5.0
        assert "C++" in out

    def test_retencao_com_datas_invalidas_descarta_fail_closed(self):
        # Auditoria 13/12: data inválida/ausente não prova idade —
        # descartada; só a data válida dentro do prazo fica.
        df = pd.DataFrame({
            "titulo": ["a", "b", "c"],
            "data_coleta": ["não-é-data", None, "2099-01-01 00:00:00"],
        })
        out, removidos = privacidade.aplicar_retencao(df, dias=90)
        assert removidos == 2
        assert list(out["titulo"]) == ["c"]

    def test_exclusao_por_link_e_exata_nao_regex(self):
        df = pd.DataFrame({"link": [
            "https://www.infojobs.com.br/vaga/1",
            "https://www.infojobs.com.br/vaga/10",
            "https://www.infojobs.com.br/vaga/.*",
        ]})
        out, n = privacidade.excluir_vaga_por_link(
            df, "https://www.infojobs.com.br/vaga/.*")
        assert n == 1  # só a linha exata, não as que casam o padrão
        assert len(out) == 2


# ---------------------------------------------------------------------------
# APIs públicas — payload hostil (a API devolve o que quiser)
# ---------------------------------------------------------------------------
class TestPayloadsDeApiHostis:
    def test_arbeitnow_com_campos_faltando_e_tipos_errados(self):
        def http_falso(url, **kwargs):
            class Resp:
                def raise_for_status(self):
                    return None

                def json(self):
                    return {"data": [
                        {"slug": "dev", "company_name": "X"},
                        {"slug": 123, "company_name": ["Y"],
                         "title": "Python Developer",
                         "description": "<script>alert(1)</script>",
                         "url": "https://arbeitnow.com/jobs/1"},
                        None,
                        "string-no-lugar-de-dict",
                        {"slug": "dev2", "company_name": "Z",
                         "title": "Python Dev", "description": "ok",
                         "url": "https://arbeitnow.com/jobs/2",
                         "created_at": "ontem"},
                    ]}
            return Resp()

        vagas = fontes_api.coletar_arbeitnow(http_get=http_falso)
        assert isinstance(vagas, list)
        # Nenhum item malformado derruba a coleta; só a vaga com título
        # relevante passa (a sem título e a "Python Dev" — sem a palavra
        # "developer"/"programador" — são filtradas pela relevância).
        titulos = [v.get("titulo", "") for v in vagas]
        assert titulos == ["Python Developer"]
        # Nenhum HTML sobrevive no resumo nem no título.
        assert not any("<script>" in v.get("resumo", "")
                       for v in vagas)

    def test_arbeitnow_com_resposta_gigante(self):
        def http_falso(url, **kwargs):
            class Resp:
                def raise_for_status(self):
                    return None

                def json(self):
                    return {"data": [
                        {"slug": f"v{i}", "company_name": "X",
                         "title": "Python Developer", "description": "y",
                         "url": f"https://arbeitnow.com/jobs/{i}"}
                        for i in range(10000)
                    ]}
            return Resp()

        inicio = time.monotonic()
        vagas = fontes_api.coletar_arbeitnow(http_get=http_falso)
        assert time.monotonic() - inicio < 10.0
        assert len(vagas) <= 10000


# ---------------------------------------------------------------------------
# Configuração — .env hostil (o operador digita errado)
# ---------------------------------------------------------------------------
class TestConfigHostil:
    def test_env_int_com_lixo_usa_o_padrao(self, monkeypatch):
        monkeypatch.setenv("TALENTPULSE_MAX_PAGINAS", "abc")
        assert config._env_int("TALENTPULSE_MAX_PAGINAS", 3) == 3
        monkeypatch.setenv("TALENTPULSE_MAX_PAGINAS", "1e999")
        assert config._env_int("TALENTPULSE_MAX_PAGINAS", 3) == 3
        monkeypatch.setenv("TALENTPULSE_MAX_PAGINAS", "")
        assert config._env_int("TALENTPULSE_MAX_PAGINAS", 3) == 3

    def test_env_float_com_lixo_usa_o_padrao(self, monkeypatch):
        monkeypatch.setenv("TALENTPULSE_X", "não-número")
        assert config._env_float("TALENTPULSE_X", 1.5) == 1.5
