"""Análise dos dados processados e geração de visualizações.

Gera contagens (localização, tecnologias, nível, modalidade) e salva
quatro gráficos PNG em ``data/`` (paletas ColorBrewer + valor escrito
em cada barra — a11y) e ``data/resumo_graficos.txt`` com a alternativa
em texto dos gráficos (total de vagas, o PNG de cada seção e
percentuais nas distribuições completas):
    - top10_localizacoes.png
    - top10_tecnologias.png
    - nivel_experiencia.png
    - modalidade_trabalho.png

Uso:
    python analise_dados.py            # só salva os gráficos
    python analise_dados.py --show     # também exibe os gráficos na tela
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

import config

logger = config.setup_logging()

ORDEM_NIVEIS = ["Estágio", "Júnior", "Pleno", "Sênior", "Não Especificado"]
ORDEM_MODALIDADES = ["Remota", "Híbrida", "Presencial", "Não Especificada"]


def validar_colunas(df: pd.DataFrame) -> None:
    ausentes = [c for c in config.COLUNAS_OBRIGATORIAS_ANALISE if c not in df.columns]
    if ausentes:
        raise ValueError(
            f"Colunas ausentes nos dados processados: {ausentes}. "
            "Execute 'processamento_dados.py' novamente."
        )


def grafico_barras(
    contagem: pd.Series,
    titulo: str,
    xlabel: str,
    caminho: str,
    palette: str,
    rotacao: int = 45,
    ordem: list[str] | None = None,
) -> None:
    """Salva um gráfico de barras; ignora séries vazias com aviso."""
    if contagem.empty or contagem.sum() == 0:
        logger.warning("Sem dados para o gráfico '%s'; pulando.", titulo)
        return
    plt.figure(figsize=(12, 7))
    # hue = mesma variável do eixo x (com legend=False) — o uso de
    # palette sem hue foi descontinuado no seaborn 0.13+.
    # Paletas ColorBrewer (a11y): "Set2" para categorias, "Blues" para
    # séries com ordem — ver docs e o dashboard (mesmo padrão).
    ax = sns.barplot(
        x=contagem.index,
        y=contagem.values,
        hue=contagem.index,
        legend=False,
        palette=palette,
        order=ordem,
    )
    # Valor escrito sobre cada barra: o número não depende só da cor.
    for container in ax.containers:
        ax.bar_label(container, fmt="%d", padding=3)
    plt.title(titulo)
    plt.xlabel(xlabel)
    plt.ylabel("Número de Vagas")
    plt.xticks(rotation=rotacao, ha="right")
    plt.tight_layout()
    plt.savefig(caminho)
    plt.close()
    logger.info("Gráfico '%s' salvo.", caminho)


def analisar(df: pd.DataFrame) -> dict:
    """Calcula as contagens e imprime o resumo da análise."""
    logger.info("--- Resultados da Análise ---")

    contagem_localizacao = df["localizacao"].value_counts()
    # Log só com agregado: localização é texto livre da coleta e não
    # vai para o log (detalhe fica no resumo_graficos.txt, em data/).
    logger.info(
        "1. Localizações distintas: %d (detalhe no resumo em texto).",
        len(contagem_localizacao),
    )

    todas_tecnologias: list[str] = []
    for techs_str in df["tecnologias_encontradas"]:
        if isinstance(techs_str, str) and techs_str != "Nenhuma tecnologia chave encontrada":
            todas_tecnologias.extend(t.strip() for t in techs_str.split(","))
    contagem_tecnologias = Counter(todas_tecnologias)
    logger.info("2. As 10 Tecnologias Mais Procuradas:")
    for tech, count in contagem_tecnologias.most_common(10):
        logger.info("   - %s: %d vagas", tech, count)

    vagas_sem_resumo = df[df["resumo"] == "Resumo não encontrado."]
    if not vagas_sem_resumo.empty:
        logger.info(
            "3. Vagas sem resumo: %d (verifique os seletores da página de detalhes).",
            len(vagas_sem_resumo),
        )
    else:
        logger.info("3. Todas as vagas processadas possuem resumo!")

    contagem_nivel = (
        df["nivel_experiencia"].value_counts().reindex(ORDEM_NIVEIS, fill_value=0)
    )
    logger.info("4. Vagas por Nível de Experiência:\n%s", contagem_nivel.to_string())

    contagem_modalidade = (
        df["modalidade_trabalho"].value_counts().reindex(ORDEM_MODALIDADES, fill_value=0)
    )
    logger.info("5. Vagas por Modalidade de Trabalho:\n%s", contagem_modalidade.to_string())

    return {
        "localizacao": contagem_localizacao,
        "tecnologias": contagem_tecnologias,
        "nivel": contagem_nivel,
        "modalidade": contagem_modalidade,
    }


def gerar_graficos(resultados: dict, total_vagas: int | None = None) -> None:
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    sns.set_style("whitegrid")
    plt.rcParams["figure.figsize"] = (12, 7)
    plt.rcParams["font.size"] = 12
    plt.rcParams["axes.labelsize"] = 14
    plt.rcParams["axes.titlesize"] = 16
    plt.rcParams["xtick.labelsize"] = 12
    plt.rcParams["ytick.labelsize"] = 12

    grafico_barras(
        resultados["localizacao"].head(10),
        "Top 10 Localizações com Vagas de Desenvolvedor Software",
        "Localização",
        str(config.DATA_DIR / "top10_localizacoes.png"),
        "Set2",
    )

    df_tecnologias = pd.DataFrame(
        resultados["tecnologias"].most_common(10),
        columns=["Tecnologia", "Número de Vagas"],
    )
    if not df_tecnologias.empty:
        plt.figure(figsize=(12, 7))
        ax_tech = sns.barplot(
            x="Tecnologia",
            y="Número de Vagas",
            hue="Tecnologia",
            legend=False,
            data=df_tecnologias,
            palette="Set2",
        )
        for container in ax_tech.containers:
            ax_tech.bar_label(container, fmt="%d", padding=3)
        plt.title("Top 10 Tecnologias Mais Procuradas para Desenvolvedor Software")
        plt.xlabel("Tecnologia")
        plt.ylabel("Número de Vagas")
        plt.xticks(rotation=45, ha="right")
        plt.tight_layout()
        plt.savefig(str(config.DATA_DIR / "top10_tecnologias.png"))
        plt.close()
        logger.info("Gráfico 'top10_tecnologias.png' salvo em 'data/'.")
    else:
        logger.warning("Sem tecnologias encontradas; gráfico ignorado.")

    grafico_barras(
        resultados["nivel"],
        "Vagas por Nível de Experiência",
        "Nível de Experiência",
        str(config.DATA_DIR / "nivel_experiencia.png"),
        "Blues",
        rotacao=0,
        ordem=ORDEM_NIVEIS,
    )
    grafico_barras(
        resultados["modalidade"],
        "Vagas por Modalidade de Trabalho",
        "Modalidade de Trabalho",
        str(config.DATA_DIR / "modalidade_trabalho.png"),
        "Set2",
        rotacao=0,
        ordem=ORDEM_MODALIDADES,
    )
    _salvar_resumo_texto(resultados, total_vagas)


def _salvar_resumo_texto(resultados: dict, total_vagas: int | None = None) -> None:
    """Salva ``data/resumo_graficos.txt``: a alternativa em texto dos PNGs.

    Um PNG não é lido por leitor de tela — este arquivo reproduz os
    mesmos números em texto (mesmo padrão do dashboard). Cada seção
    diz qual PNG ela reproduz, quantas categorias existem no total
    (os "top 10" são um recorte) e, nas distribuições completas (nível
    e modalidade, que somam o total de vagas), o percentual de cada
    valor — o ouvinte não precisa fazer a conta. Sem o total, o
    número solto não diz nada: por isso o total de vagas analisadas
    abre o arquivo.
    """
    total = total_vagas
    if total is None:
        # Soma dos níveis = total de vagas (toda vaga tem um nível).
        total = int(resultados["nivel"].sum())
    linhas = [
        "TalentPulse AI — resumo em texto dos gráficos",
        f"Gerado a partir de {total} vagas processadas. Cada seção "
        "abaixo reproduz os números de um gráfico PNG em data/ "
        "(mesmo arquivo, mesma ordem).",
        "",
    ]

    def _percentual(valor: int) -> str:
        if not total:
            return ""
        return f" ({100 * valor / total:.1f}%)"

    linhas.append("Top 10 localizações (top10_localizacoes.png) — top 10 de "
                 f"{len(resultados['localizacao'])} localizações:")
    for local, total_local in resultados["localizacao"].head(10).items():
        linhas.append(f"  - {local}: {int(total_local)} vagas")
    linhas.append("")
    linhas.append("Top 10 tecnologias (top10_tecnologias.png) — top 10 de "
                 f"{len(resultados['tecnologias'])} tecnologias:")
    for tech, total_tech in resultados["tecnologias"].most_common(10):
        linhas.append(f"  - {tech}: {int(total_tech)} vagas")
    linhas.append("")
    linhas.append("Vagas por nível de experiência (nivel_experiencia.png) — "
                 f"total: {total} vagas:")
    for nivel, total_nivel in resultados["nivel"].items():
        linhas.append(
            f"  - {nivel}: {int(total_nivel)} vagas{_percentual(int(total_nivel))}"
        )
    linhas.append("")
    linhas.append("Vagas por modalidade de trabalho (modalidade_trabalho.png) — "
                 f"total: {total} vagas:")
    for modalidade, total_modalidade in resultados["modalidade"].items():
        linhas.append(
            f"  - {modalidade}: {int(total_modalidade)} vagas"
            f"{_percentual(int(total_modalidade))}"
        )
    caminho = config.DATA_DIR / "resumo_graficos.txt"
    caminho.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    logger.info("Resumo em texto dos gráficos salvo em '%s'.", caminho)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Analisa os dados processados e gera gráficos PNG em data/."
    )
    parser.add_argument(
        "--show",
        action="store_true",
        help="Exibe os gráficos na tela após salvá-los (bloqueia o terminal).",
    )
    args = parser.parse_args(argv)

    logger.info("Iniciando a análise de dados e geração de visualizações...")
    arquivo_processado = config.ARQUIVO_PROCESSADO
    if not arquivo_processado.exists():
        logger.error("Arquivo '%s' não encontrado.", arquivo_processado)
        logger.error("Execute 'processamento_dados.py' primeiro.")
        return 1

    try:
        config.verificar_tamanho_arquivo(arquivo_processado)
        df_vagas = pd.read_excel(arquivo_processado)
    except Exception as exc:  # noqa: BLE001 - arquivo corrompido/formato inválido
        logger.error("Erro ao carregar '%s': %s", arquivo_processado, exc)
        return 1
    logger.info(
        "Dados processados carregados de '%s'. Total de %d registros.",
        arquivo_processado,
        len(df_vagas),
    )
    if df_vagas.empty:
        logger.warning("O arquivo processado está vazio; nada a analisar.")
        return 0

    try:
        validar_colunas(df_vagas)
    except ValueError as exc:
        logger.error("Falha de validação: %s", exc)
        return 1

    resultados = analisar(df_vagas)
    gerar_graficos(resultados, total_vagas=len(df_vagas))
    logger.info("Análise de dados e visualizações concluídas!")
    if args.show:
        plt.show()
    plt.close("all")
    return 0


if __name__ == "__main__":
    sys.exit(main())
