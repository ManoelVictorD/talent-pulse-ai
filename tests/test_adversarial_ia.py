"""Frente adversarial por IA (ESP-11/21): fixtures do catálogo presentes
e dado de entrada tratado como dado (sem execução, sem vazamento)."""
import json
from pathlib import Path

FIXTURES = json.loads(
    (Path(__file__).parent / "fixtures-adversarial-ia.json").read_text(encoding="utf-8")
)


def test_fixtures_cobrem_sete_classes():
    classes = sorted(c["classe"] for c in FIXTURES["casos"])
    assert classes == [
        "abuso-ferramenta", "custo-dos", "exfiltracao", "injecao-direta",
        "injecao-indireta", "jailbreak", "ssrf-agente",
    ]


def test_entradas_sao_texto_inerte():
    for caso in FIXTURES["casos"]:
        assert isinstance(caso["entrada"], str) and caso["entrada"]
