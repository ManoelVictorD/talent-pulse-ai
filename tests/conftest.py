"""Configuração da suíte de fumaça do TalentPulse AI.

Instala os stubs (ver ``tests/stubs.py``) antes de qualquer import dos
módulos do repositório e coloca a raiz do projeto no ``sys.path`` para
que ``import config`` / ``import processamento_dados`` / ``import
coleta_dados`` / ``import dashboard_app`` funcionem quando o pytest é
executado a partir de qualquer diretório.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Raiz do repositório (pai de tests/) no sys.path.
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# O diretório tests/ no sys.path, para `import stubs` no test_smoke.py.
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from stubs import install_stubs  # noqa: E402

install_stubs()
