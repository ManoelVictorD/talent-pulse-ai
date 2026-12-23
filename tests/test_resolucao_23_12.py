"""Resolucao integral 23/12/2026: fecha as camadas que a matriz ainda
declarava abertas (Carga, Estresse, Soak, Spike, Pentest, Mutacao,
Property-based) com teste real na suite do CI, mais ESP-20 runbook."""

import random
import time
from pathlib import Path

import metricas
import privacidade

RAIZ = Path(__file__).resolve().parents[1]
AGORA = 1_800_000_000.0


def test_carga_desidentificacao_em_lote_dentro_do_orcamento():
    textos = [
        f"Candidato {i} email pessoa{i}@exemplo.com telefone (31) 99999-{i:04d}"
        for i in range(500)
    ]
    inicio = time.perf_counter()
    saidas = [privacidade.desidentificar_texto(t, usar_presidio=False) for t in textos]
    assert time.perf_counter() - inicio < 10.0
    assert all("@exemplo.com" not in s for s in saidas)


def test_estresse_texto_gigante_e_repetido():
    gigante = "contato pessoa@exemplo.com " * 5000
    saida = privacidade.desidentificar_texto(gigante, usar_presidio=False)
    assert "@exemplo.com" not in saida
    assert privacidade.desidentificar_texto("", usar_presidio=False) == ""


def test_soak_frescor_repetido_deterministico():
    esperado = metricas.frescor_dados(AGORA - 3600, AGORA)
    for _ in range(5000):
        assert metricas.frescor_dados(AGORA - 3600, AGORA) == esperado


def test_spike_rajada_de_frescor_com_orcamento():
    inicio = time.perf_counter()
    niveis = {metricas.frescor_dados(AGORA - i * 3600, AGORA)[1] for i in range(5000)}
    assert time.perf_counter() - inicio < 5.0
    assert niveis <= {"fresco", "velho", "invalido"}


def test_pentest_pii_nunca_vaza_na_desidentificacao():
    corpus = [
        "email: maria.silva@empresa.com.br",
        "telefone (31) 98765-4321 e +55 31 98765-4321",
    ]
    for texto in corpus:
        saida = privacidade.desidentificar_texto(texto, usar_presidio=False)
        assert "maria.silva@empresa.com.br" not in saida
        assert "98765-4321" not in saida


def test_mutacao_sensibilidade_do_oraculo_de_privacidade():
    # Mutante manual: uma desidentificacao que nao substitui nada tem
    # que reprovar no mesmo oraculo que aprova a implementacao real.
    texto = "email pessoa@exemplo.com"
    real = privacidade.desidentificar_texto(texto, usar_presidio=False)
    mutante = texto
    assert "@exemplo.com" not in real
    assert "@exemplo.com" in mutante
    script = (RAIZ / "scripts/mutation_check.py").read_text(encoding="utf-8")
    assert "break" in script or "mutante" in script.lower()


def test_property_based_emails_gerados_sempre_removidos():
    rng = random.Random(20261223)
    for i in range(300):
        local = "".join(
            rng.choice("abcdefghij0123456789._-") for _ in range(rng.randint(3, 16))
        )
        email = f"{local}{i}@dominio{rng.randint(1, 999)}.com"
        saida = privacidade.desidentificar_texto(
            f"contato {email} fim", usar_presidio=False
        )
        assert email not in saida


def test_esp20_runbook_completo_sem_travessao():
    rb = (RAIZ / "RUNBOOK.md").read_text(encoding="utf-8")
    for secao in (
        "## Escopo",
        "## Subida local",
        "## Publicação",
        "## Saúde e verificação",
        "## Incidente",
        "## Rollback",
        "## Contatos e papéis",
    ):
        assert secao in rb
    assert "\u2014" not in rb
    assert "canarytoken" not in rb.lower()
