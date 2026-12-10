"""Alvo de fuzzing A46: processamento de texto de vagas coletadas.

Os textos de vagas vêm de scraping e APIs externas (entrada não
confiável). O alvo alimenta as funções de limpeza/extração de
`processamento_dados` com texto arbitrário. As funções são defensivas
por desenho (retornam valor padrão para entrada inválida, nunca lançam):
qualquer exceção é um crash e falha o fuzzing.
"""

import os
import sys

import atheris

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from processamento_dados import (  # noqa: E402
    encontrar_e_normalizar_palavras_chave,
    extrair_modalidade_trabalho,
    extrair_nivel_experiencia,
    limpar_resumo,
)


def TestOneInput(data: bytes) -> None:
    text = data.decode("utf-8", errors="replace")
    limpar_resumo(text)
    encontrar_e_normalizar_palavras_chave(text)
    extrair_nivel_experiencia(text, text)
    extrair_modalidade_trabalho(text, text, text)


def main() -> None:
    atheris.Setup(sys.argv, TestOneInput)
    atheris.Fuzz()


if __name__ == "__main__":
    main()
