#!/usr/bin/env python3
"""Fixture sintética mínima para o gate axe do dashboard (ESP-16).

Gera data/vagas_infojobs_processadas.xlsx (pasta gitignored) com vagas
inventadas suficientes para renderizar filtros, métricas e gráficos.
Nenhum dado real; usado pelo job axe-streamlit do CI e localmente.
"""

from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
DESTINO = RAIZ / "data" / "vagas_infojobs_processadas.xlsx"

CIDADES = ["Belo Horizonte - MG", "São Paulo - SP", "Remoto", "Curitiba - PR"]
NIVEIS = ["Júnior", "Pleno", "Sênior"]
MODALIDADES = ["Remoto", "Híbrido", "Presencial"]
TECNOLOGIAS = ["Python, SQL", "Python, Docker", "JavaScript, React", "Python, AWS, SQL"]


def main() -> None:
    linhas = []
    for i in range(24):
        linhas.append(
            {
                "titulo": f"Desenvolvedor(a) de Software {i + 1}",
                "empresa": f"Empresa Exemplo {i % 6 + 1}",
                "localizacao": CIDADES[i % len(CIDADES)],
                "link": f"https://example.invalid/vaga-{i + 1}",
                "resumo": "Vaga sintética para o gate de acessibilidade do dashboard.",
                "tecnologias_encontradas": TECNOLOGIAS[i % len(TECNOLOGIAS)],
                "nivel_experiencia": NIVEIS[i % len(NIVEIS)],
                "modalidade_trabalho": MODALIDADES[i % len(MODALIDADES)],
                "data_coleta": f"2026-12-{i % 20 + 1:02d}",
            }
        )
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(linhas).to_excel(DESTINO, index=False)
    print(f"fixture axe gerada: {DESTINO} ({len(linhas)} vagas sintéticas)")


if __name__ == "__main__":
    main()
