"""Métricas do pipeline para o Prometheus (formato texto, sem servidor).

O pipeline é batch (1x/dia): não há processo de longa duração para
o Prometheus raspar — por isso NÃO existe endpoint ``/metrics`` aqui.
O padrão sensato para batch é o arquivo de texto do node_exporter
(ou o Pushgateway, opcional):

- ``python metricas.py --resumo`` lê o Excel processado e escreve
  ``data/metrics.prom`` (ver ``config.METRICAS_ARQUIVO``) no formato
  de exposição do Prometheus, com HELP/TYPE. O node_exporter lê
  esse diretório quando configurado com ``--collector.textfile.directory``
  e o Prometheus passa a ter o histórico (o arquivo em si é só o
  último snapshot — o histórico vive no Prometheus, não aqui).
- ``python metricas.py --resumo --push`` também envia ao Pushgateway
  quando ``TALENTPULSE_PUSHGATEWAY_URL`` está configurada (ver
  ``docs/metricas.md``). Sem a URL, ``--push`` só avisa e não falha.
- A DAG do Airflow tem uma tarefa ``metricas`` no fim (ver
  ``dags/talentpulse_pipeline.py``) e os scripts ``executar_fluxo.*``
  rodam o ``--resumo`` ao final do fluxo manual.

Uso:
    python metricas.py --resumo [--status ok|erro]
                       [--duracao-segundos N] [--push]
    python metricas.py --etapa coleta --status ok --duracao-segundos 42
                       --vagas 239

Só a biblioteca padrão: nenhuma dependência nova. O pandas só é
importado dentro de ``resumo_execucao`` (para ler o Excel).
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

import requests

import config

logger = config.setup_logging()

NOME_METRICAS = "talentpulse"


def _escapar_rotulo(valor: str) -> str:
    """Escapa valor de rótulo no formato de exposição do Prometheus."""
    return (
        str(valor)
        .replace("\\", r"\\")
        .replace("\n", r"\n")
        .replace('"', r"\"")
    )


def _formatar_rotulos(rotulos: dict[str, str] | None) -> str:
    if not rotulos:
        return ""
    partes = [f'{chave}="{_escapar_rotulo(valor)}"' for chave, valor in sorted(rotulos.items())]
    return "{" + ",".join(partes) + "}"


class Metricas:
    """Coleção de métricas com renderização no formato Prometheus.

    Contadores terminam em ``_total`` (só crescem); o resto são gauges
    (snapshot do último run — o padrão certo para um job batch).
    """

    def __init__(self) -> None:
        self._ajuda: dict[str, str] = {}
        self._tipo: dict[str, str] = {}
        self._valores: dict[str, float] = {}

    def _chave(self, nome: str, rotulos: dict[str, str] | None) -> str:
        return nome + _formatar_rotulos(rotulos)

    def definir(
        self,
        nome: str,
        ajuda: str,
        valor: float,
        rotulos: dict[str, str] | None = None,
    ) -> None:
        """Define um gauge (snapshot)."""
        self._ajuda[nome] = ajuda
        self._tipo[nome] = "gauge"
        self._valores[self._chave(nome, rotulos)] = float(valor)

    def incrementar(
        self,
        nome: str,
        ajuda: str,
        valor: float = 1.0,
        rotulos: dict[str, str] | None = None,
    ) -> None:
        """Incrementa um contador (o nome deve terminar em ``_total``)."""
        if not nome.endswith("_total"):
            raise ValueError(
                f"Contador '{nome}' deve terminar em '_total' "
                "(convenção do Prometheus)."
            )
        self._ajuda[nome] = ajuda
        self._tipo[nome] = "counter"
        chave = self._chave(nome, rotulos)
        self._valores[chave] = self._valores.get(chave, 0.0) + float(valor)

    def renderizar(self) -> str:
        """Devolve o texto no formato de exposição do Prometheus."""
        linhas: list[str] = []
        vistos: set[str] = set()
        for chave, valor in self._valores.items():
            nome = chave.split("{", 1)[0]
            if nome not in vistos:
                vistos.add(nome)
                linhas.append(f"# HELP {nome} {self._ajuda[nome]}")
                linhas.append(f"# TYPE {nome} {self._tipo[nome]}")
            # repr (não %g): o timestamp Unix precisa de precisão total
            # (%g arredonda 1796530123.123 para 1.79653e+09 — perde o
            # segundo exato) e o repr é a menor string que reconstrói
            # o float exato, válida no formato do Prometheus.
            linhas.append(f"{chave} {valor!r}")
        return "\n".join(linhas) + "\n"

    def salvar(self, caminho: Path | str) -> Path:
        """Escreve o arquivo .prom de forma atômica (temp + replace)."""
        caminho = Path(caminho)
        caminho.parent.mkdir(parents=True, exist_ok=True)
        temporario = caminho.with_suffix(".prom.tmp")
        temporario.write_text(self.renderizar(), encoding="utf-8")
        os.replace(temporario, caminho)
        logger.info("Métricas escritas em '%s'.", caminho)
        return caminho


def resumo_execucao(arquivo_processado: Path | str | None = None) -> Metricas:
    """Monta as métricas do último run a partir do Excel processado.

    Lê ``data/vagas_infojobs_processadas.xlsx`` (ou o caminho dado) e
    emite: total de vagas, vagas por fonte/nível/modalidade e o
    timestamp da última execução. O arquivo precisa existir — sem ele
    não há o que medir (o chamador decide: a DAG só roda esta tarefa
    depois da análise).
    """
    import pandas as pd

    arquivo = Path(arquivo_processado or config.ARQUIVO_PROCESSADO)
    if not arquivo.exists():
        raise FileNotFoundError(
            f"Arquivo processado '{arquivo}' não encontrado — "
            "rode o processamento antes de gerar as métricas."
        )
    config.verificar_tamanho_arquivo(arquivo)
    df = pd.read_excel(arquivo)
    metricas = Metricas()
    metricas.definir(
        f"{NOME_METRICAS}_vagas_processadas",
        "Vagas no dataset processado (último run).",
        len(df),
    )
    if "fonte" in df.columns:
        for fonte, total in df["fonte"].value_counts().items():
            metricas.definir(
                f"{NOME_METRICAS}_vagas_por_fonte",
                "Vagas processadas por fonte de coleta.",
                int(total),
                {"fonte": str(fonte)},
            )
    if "nivel_experiencia" in df.columns:
        for nivel, total in df["nivel_experiencia"].value_counts().items():
            metricas.definir(
                f"{NOME_METRICAS}_vagas_por_nivel",
                "Vagas processadas por nível de experiência.",
                int(total),
                {"nivel": str(nivel)},
            )
    if "modalidade_trabalho" in df.columns:
        for modalidade, total in df["modalidade_trabalho"].value_counts().items():
            metricas.definir(
                f"{NOME_METRICAS}_vagas_por_modalidade",
                "Vagas processadas por modalidade de trabalho.",
                int(total),
                {"modalidade": str(modalidade)},
            )
    metricas.definir(
        f"{NOME_METRICAS}_execucao_ultima_timestamp",
        "Timestamp Unix da última execução que gerou métricas.",
        time.time(),
    )
    return metricas


def enviar_pushgateway(metricas: Metricas, url: str, job: str = "talentpulse") -> None:
    """Envia as métricas ao Pushgateway (PUT, só quando configurado).

    A URL vem do operador (``TALENTPULSE_PUSHGATEWAY_URL``, via
    ``.env``), nunca de entrada externa — e o esquema é validado aqui:
    ``http`` só vale para localhost/127.0.0.1 (o Pushgateway local,
    sem TLS); qualquer outro host exige ``https`` — métricas em texto
    claro para fora da máquina não são aceitas. Um valor mal
    configurado (ex.: ``file://``) falha com erro claro em vez de
    ser usado.
    """
    from urllib.parse import urlparse

    partes = urlparse(url)
    esquema = partes.scheme
    if esquema not in ("http", "https"):
        raise ValueError(
            f"Pushgateway URL com esquema inválido: {esquema!r} "
            "(use http:// ou https://)."
        )
    if esquema == "http" and partes.hostname not in ("localhost", "127.0.0.1"):
        raise ValueError(
            "Pushgateway URL http:// fora do localhost recusada: "
            f"{partes.hostname!r} (use https:// para hosts remotos)."
        )
    destino = url.rstrip("/") + f"/metrics/job/{job}"
    # requests em vez de urllib: a URL é dinâmica (vem do .env do
    # operador) e o urllib aceita esquema file:// — o Semgrep sinaliza
    # o urlopen dinâmico (dynamic-urllib-use-detected). O requests só
    # fala http/https, e o esquema já foi validado acima; o PUT com
    # raise_for_status() preserva o comportamento anterior (status de
    # erro vira exceção, registrada e re-lançada).
    try:
        resposta = requests.put(
            destino,
            data=metricas.renderizar().encode("utf-8"),
            headers={"Content-Type": "text/plain; version=0.0.4; charset=utf-8"},
            timeout=10,
        )
        resposta.raise_for_status()
        logger.info(
            "Métricas enviadas ao Pushgateway (%s): HTTP %s.",
            destino,
            resposta.status_code,
        )
    except requests.RequestException as exc:
        logger.error("Pushgateway inacessível (%s): %s", destino, exc)
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Gera data/metrics.prom (formato Prometheus) do último run."
    )
    parser.add_argument(
        "--resumo",
        action="store_true",
        help="Lê o Excel processado e emite as métricas do último run.",
    )
    parser.add_argument(
        "--etapa",
        choices=["coleta", "processamento", "analise", "resumo"],
        default="resumo",
        help="Etapa a que as métricas de execução se referem.",
    )
    parser.add_argument(
        "--status",
        choices=["ok", "erro"],
        default="ok",
        help="Status da execução (1 = ok, 0 = erro).",
    )
    parser.add_argument(
        "--duracao-segundos",
        type=float,
        default=None,
        help="Duração da etapa em segundos (se conhecida).",
    )
    parser.add_argument(
        "--vagas",
        type=int,
        default=None,
        help="Vagas coletadas/processadas (sem --resumo).",
    )
    parser.add_argument(
        "--arquivo",
        default=None,
        help="Caminho do .prom (padrão: config.METRICAS_ARQUIVO).",
    )
    parser.add_argument(
        "--push",
        action="store_true",
        help="Também envia ao Pushgateway (só se TALENTPULSE_PUSHGATEWAY_URL "
        "estiver configurada; sem ela, só avisa).",
    )
    args = parser.parse_args(argv)

    try:
        metricas = resumo_execucao() if args.resumo else Metricas()
    except FileNotFoundError as exc:
        logger.error("%s", exc)
        return 1
    if args.vagas is not None:
        metricas.definir(
            f"{NOME_METRICAS}_vagas_processadas",
            "Vagas no dataset processado (último run).",
            args.vagas,
        )
    metricas.definir(
        f"{NOME_METRICAS}_execucao_status",
        "Status da última execução (1 = ok, 0 = erro).",
        1.0 if args.status == "ok" else 0.0,
        {"etapa": args.etapa},
    )
    if args.duracao_segundos is not None:
        metricas.definir(
            f"{NOME_METRICAS}_execucao_duracao_segundos",
            "Duração da última execução, em segundos.",
            args.duracao_segundos,
            {"etapa": args.etapa},
        )
    if not args.resumo and args.vagas is None:
        metricas.definir(
            f"{NOME_METRICAS}_execucao_ultima_timestamp",
            "Timestamp Unix da última execução que gerou métricas.",
            time.time(),
        )

    caminho = Path(args.arquivo) if args.arquivo else config.METRICAS_ARQUIVO
    metricas.salvar(caminho)
    if args.push:
        url = config.PUSHGATEWAY_URL
        if not url:
            logger.warning(
                "TALENTPULSE_PUSHGATEWAY_URL não configurada; --push "
                "ignorado (o .prom foi escrito normalmente)."
            )
        else:
            try:
                enviar_pushgateway(metricas, url)
            except requests.RequestException:
                return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())


LIMIAR_FRESCOR_HORAS = 48.0


def frescor_dados(mtime: float, agora: float | None = None) -> tuple[float, str]:
    """Idade dos dados e nivel de frescor (elevacao 16/12/2026).

    Retorna (idade_horas, "fresco"|"velho"|"invalido"). Pipeline e
    diario: acima de 48h o dashboard avisa em vez de mostrar dado
    velho como se fosse atual (frescor manual era lacuna provada)."""
    import math

    if agora is None:
        agora = time.time()
    if not math.isfinite(mtime) or mtime <= 0 or mtime > agora + 3600:
        return (float("inf"), "invalido")
    idade = max(0.0, (agora - mtime) / 3600.0)
    return (idade, "fresco" if idade <= LIMIAR_FRESCOR_HORAS else "velho")
