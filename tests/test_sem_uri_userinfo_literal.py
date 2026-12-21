"""Regressão (21/12/2026, auditoria quíntupla frente E4): o scan agendado
do TruffleHog (histórico completo, run 50792182903) reprovou com 2
achados unverified de URI placeholder com userinfo (verified=0) em
fixtures históricas e no compose antigo. O literal já estava fora do
HEAD; esta trava barra a reincidência: nenhuma URI com usuário e senha
literais em um único literal no código, testes, compose, .env.example
e README. Fixture monta a URI em pedaços; senha real vem do ambiente.
"""

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

# Padrão montado em pedaços para o próprio teste não conter o literal.
_ESQUEMAS = r"https?|postgres(?:ql)?(?:\+[a-z0-9]+)?|mysql|mongodb(?:\+srv)?|redis|amqp"
URI_USERINFO_LITERAL = re.compile(
    r"(?:%s):" % _ESQUEMAS + "//" + r"""[^\s"'{}:<>]+:[^\s"'{}@<>]+@"""
)

_EXTENSOES = {".py", ".js", ".mjs", ".ts", ".json", ".yml", ".yaml", ".md"}
_IGNORAR = {".git", "node_modules", "__pycache__", ".venv"}


def _alvos():
    for caminho in sorted(RAIZ.rglob("*")):
        if any(parte in _IGNORAR for parte in caminho.parts):
            continue
        if caminho.is_file() and (
            caminho.suffix in _EXTENSOES or caminho.name == ".env.example"
        ):
            yield caminho


def test_padrao_pega_literal_antigo_e_ignora_pedacos():
    antigo = "https:" + "//user:senha@" + "127.0.0.1/"
    em_pedacos = '"https://" + "user:senha" + "@example.com/"'
    assert URI_USERINFO_LITERAL.search(antigo)
    assert not URI_USERINFO_LITERAL.search(em_pedacos)


def test_head_sem_uri_userinfo_literal():
    ofensores = [
        str(caminho.relative_to(RAIZ))
        for caminho in _alvos()
        if URI_USERINFO_LITERAL.search(
            caminho.read_text(encoding="utf-8", errors="ignore")
        )
    ]
    assert ofensores == []
