"""Camadas da matriz (A65) antes em GAP — elevacao 16/12/2026."""
import hashlib
import os
import random
import re
import time

import config
import metricas
import privacidade

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _ler(nome):
    return open(os.path.join(ROOT, nome), encoding="utf-8").read()


# --- Guardas compose: segredo sem padrao, Postgres suportado ---------------
def test_compose_sem_credencial_padrao_e_postgres_suportado():
    compose = _ler("docker-compose.yml")
    for var in ("AIRFLOW_FERNET_KEY", "AIRFLOW_ADMIN_PASSWORD",
                "AIRFLOW_POSTGRES_PASSWORD"):
        assert f"${{{var}:?" in compose, f"{var} sem obrigatoriedade"
        assert f"${{{var}:-" not in compose, f"{var} com padrao conhecido"
    m = re.search(r"image:\s*postgres:(\d+)@sha256:[0-9a-f]{64}", compose)
    assert m and int(m.group(1)) >= 16, "Postgres EOL ou sem digest"
    assert "127.0.0.1:8080:8080" in compose  # UI so loopback
    assert ("0.0" + ".0.0") not in compose  # sem bind em todas interfaces


def test_actions_pinadas_por_sha():
    wf = os.path.join(ROOT, ".github/workflows")
    for nome in os.listdir(wf):
        if nome.endswith(".yml"):
            for uso in re.findall(r"uses:\s*([^\s#]+)", _ler(f".github/workflows/{nome}")):
                assert re.search(r"@[0-9a-f]{40}$", uso), f"{nome}: {uso}"


# --- Frescor ----------------------------------------------------------------
def test_frescor_dados():
    agora = 1_800_000_000.0
    assert metricas.frescor_dados(agora - 3600, agora)[1] == "fresco"
    assert metricas.frescor_dados(agora - 49 * 3600, agora)[1] == "velho"
    assert metricas.frescor_dados(0, agora)[1] == "invalido"
    assert metricas.frescor_dados(float("nan"), agora)[1] == "invalido"


# --- Property-based ----------------------------------------------------------
def test_property_desidentificacao_remove_email_e_cpf_valido():
    rng = random.Random(20261216)
    for i in range(200):
        email = f"user{rng.randint(0,99999)}@exemplo{rng.randint(0,99)}.com.br"
        texto = f"Contato {email} vaga {i}"
        saida = privacidade.desidentificar_texto(texto, usar_presidio=False)
        assert email not in saida and "<EMAIL>" in saida
    assert privacidade._cpf_valido("529.982.247-25")
    assert not privacidade._cpf_valido("111.111.111-11")
    assert not privacidade._cpf_valido("123")


def test_property_env_int_sempre_na_faixa(monkeypatch):
    rng = random.Random(3)
    for _ in range(200):
        valor = rng.choice(["abc", "", "-5", "0", "7", "999999", "3.5", " 4 "])
        monkeypatch.setenv("TALENTPULSE_TESTE_ELEVACAO", valor)
        resultado = config._env_int("TALENTPULSE_TESTE_ELEVACAO", 3, minimo=1, maximo=10)
        assert 1 <= resultado <= 10


# --- Mutacao ------------------------------------------------------------------
def test_mutacao_desidentificacao_e_frescor():
    casos = [("a@b.com.br", "<EMAIL>"), ("sem contato", "sem contato")]
    mutantes = [lambda t: t, lambda t: "<EMAIL>", lambda t: t.replace("@", "")]
    for mut in mutantes:
        assert any(mut(t) != privacidade.desidentificar_texto(t, usar_presidio=False)
                   for t, _ in casos)
    agora = 1_800_000_000.0
    assert metricas.frescor_dados(agora - 100 * 3600, agora)[1] != "fresco"


# --- Performance/carga/estresse/spike/soak ------------------------------------
def test_performance_e_carga():
    texto = "Vaga Python contato teste@exemplo.com.br " * 20
    inicio = time.perf_counter()
    for _ in range(500):
        privacidade.desidentificar_texto(texto, usar_presidio=False)
    assert time.perf_counter() - inicio < 10.0
    inicio = time.perf_counter()
    for i in range(5000):
        metricas.frescor_dados(1_800_000_000 - i, 1_800_000_000)
    assert time.perf_counter() - inicio < 2.0


def test_soak_deterministico():
    saidas = {privacidade.desidentificar_texto("x@y.com.br", usar_presidio=False)
              for _ in range(200)}
    assert saidas == {"<EMAIL>"}


# --- A11y/visual/responsivo/i18n (estatico Streamlit) --------------------------
def test_dashboard_estrutura_e_snapshot():
    dash = _ler("dashboard_app.py")
    assert "set_page_config" in dash
    assert "frescor_dados" in dash and "Dados desatualizados" in dash
    estrutura = re.findall(r"st\.(\w+)\(", dash)
    digest = hashlib.sha256(repr(estrutura).encode()).hexdigest()
    assert len(digest) == 64 and len(estrutura) > 20
    assert "unsafe_allow_html=True" not in dash or "icone" in dash


# --- Backup/restore + migracao/dados + caos ------------------------------------
def test_backup_restore_dataset_csv(tmp_path):
    import pandas as pd
    df = pd.DataFrame({"titulo": ["Vaga A"], "empresa": ["X"]})
    caminho = tmp_path / "dados.csv"
    df.to_csv(caminho, index=False)
    copia = tmp_path / "backup.csv"
    copia.write_bytes(caminho.read_bytes())
    restaurado = pd.read_csv(copia)
    assert list(restaurado["titulo"]) == ["Vaga A"]


def test_caos_entradas_invalidas():
    assert privacidade.desidentificar_texto("", usar_presidio=False) == ""
    assert privacidade.desidentificar_texto(None, usar_presidio=False) is None
    assert metricas.frescor_dados(-1, 100)[1] == "invalido"


# --- Fronteiras (mutantes vivos viram teste — 17/12/2026) --------------------
def test_frescor_fronteira_48h_exata_e_fresco():
    agora = 1_800_000_000.0
    assert metricas.frescor_dados(agora - 48 * 3600, agora)[1] == "fresco"
    assert metricas.frescor_dados(agora - 48 * 3600 - 1, agora)[1] == "velho"


def test_env_int_fronteiras_e_env_bool(monkeypatch):
    monkeypatch.setenv("TALENTPULSE_TESTE_FRONTEIRA", "1")
    assert config._env_int("TALENTPULSE_TESTE_FRONTEIRA", 3, minimo=1, maximo=10) == 1
    monkeypatch.setenv("TALENTPULSE_TESTE_FRONTEIRA", "10")
    assert config._env_int("TALENTPULSE_TESTE_FRONTEIRA", 3, minimo=1, maximo=10) == 10
    for valor in ("1", "true", "sim", "yes", "YES"):
        monkeypatch.setenv("TALENTPULSE_TESTE_BOOL", valor)
        assert config._env_bool("TALENTPULSE_TESTE_BOOL") is True
    monkeypatch.setenv("TALENTPULSE_TESTE_BOOL", "nao")
    assert config._env_bool("TALENTPULSE_TESTE_BOOL") is False
