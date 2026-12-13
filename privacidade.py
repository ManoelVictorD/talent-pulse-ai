"""Desidentificação de dados pessoais (LGPD) + retenção/exclusão.

Os resumos de vagas raspados (ou vindos das APIs) podem conter dados
pessoais — e-mail e telefone do recrutador, CPF em descrições, nomes
de pessoas. Antes de salvar o dataset processado, esses dados são
desidentificados; o dado bruto nunca é publicado.

Motor (em ordem de preferência):
    1. **Presidio** (``presidio-analyzer`` + ``presidio-anonymizer``,
       opcional — ver ``docs/privacidade-lgpd.md`` para instalar): NER +
       reconhecedores de e-mail/telefone + reconhecedor de CPF com
       validação de dígito verificador. Se nenhum modelo spaCy estiver
       instalado, o Presidio não sobe e cai para o fallback.
    2. **Fallback por regex** (sempre disponível, sem dependências):
       e-mail, telefone brasileiro e CPF (com validação de dígito).
       Nomes próprios NÃO são detectados sem NER — limitação
       documentada em ``docs/privacidade-lgpd.md``.

Também vivem aqui as operações da política de retenção/exclusão:
``aplicar_retencao`` (descarta linhas além do prazo) e
``excluir_vaga_por_link`` (atende pedido de exclusão, LGPD Art. 18).

Uso:
    python privacidade.py --demo     # demonstração com texto de exemplo
"""

from __future__ import annotations

import argparse
import logging
import math
import re
import sys
import urllib.parse
from datetime import datetime, timedelta

import pandas as pd

import config

logger = config.setup_logging()

# ---------------------------------------------------------------------------
# Validação de CPF (dígitos verificadores) — usada pelo fallback e pelo
# reconhecedor do Presidio. Sem ela, qualquer sequência de 11 dígitos
# (ex.: um ID interno) seria tratada como CPF.
# ---------------------------------------------------------------------------
def _cpf_valido(texto: str) -> bool:
    digitos = re.sub(r"\D", "", texto or "")
    if len(digitos) != 11 or len(set(digitos)) == 1:
        return False
    for posicao, peso_inicial in ((9, 10), (10, 11)):
        soma = sum(
            int(digitos[i]) * (peso_inicial - i) for i in range(posicao)
        )
        resto = (soma * 10) % 11
        if resto == 10:
            resto = 0
        if resto != int(digitos[posicao]):
            return False
    return True


# ---------------------------------------------------------------------------
# Fallback por regex (sem dependências externas)
# ---------------------------------------------------------------------------
# E-mail: padrão usual; exige TLD com 2+ letras.
_PADRAO_EMAIL = re.compile(
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"
)
# CPF formatado (123.456.789-09) ou 11 dígitos seguidos.
_PADRAO_CPF = re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b|\b\d{11}\b")
# Telefone BR: exige código de país (+55), DDD entre parênteses, um
# separador entre os grupos, ou o formato sem formatação (DDD + 9 +
# 8 dígitos no móvel, DDD + 8 no fixo). Uma sequência solta de 9
# dígitos NÃO casa — descrições com HTML escapado trazem IDs numéricos
# (ex.: "335559738") que o padrão antigo marcava como telefone.
# Ex.: (11) 98765-4321, 11 98765-4321, +55 11 98765-4321, 11987654321.
_PADRAO_TELEFONE = re.compile(
    r"(?:"
    r"\+\d{1,3}[\s.-]?\(?\d{2}\)?[\s.-]?\d{4,5}[\s.-]?\d{4}"
    r"|\(?\d{2}\)?[\s.-]\d{4,5}[\s.-]?\d{4}"
    r"|\b\d{5}-\d{4}\b"
    r"|\b\d{2}9\d{8}\b"
    r"|\b\d{2}[2-5]\d{7}\b"
    r")"
)

_MARCADORES = {
    "EMAIL": "<EMAIL>",
    "CPF": "<CPF>",
    "TELEFONE": "<TELEFONE>",
}


def _substituir_cpf(texto: str) -> tuple[str, int]:
    """Substitui CPFs válidos; sequências inválidas são preservadas."""
    total = 0

    def trocar(match: re.Match) -> str:
        nonlocal total
        candidato = match.group(0)
        if _cpf_valido(candidato):
            total += 1
            return _MARCADORES["CPF"]
        return candidato

    return _PADRAO_CPF.sub(trocar, texto), total


def _desidentificar_regex(texto: str) -> tuple[str, int]:
    """Fallback: e-mail, CPF (validado) e telefone por regex."""
    if not isinstance(texto, str) or not texto:
        return texto, 0
    total = 0
    texto, n = _substituir_cpf(texto)
    total += n
    texto, n = _PADRAO_EMAIL.subn(_MARCADORES["EMAIL"], texto)
    total += n
    texto, n = _PADRAO_TELEFONE.subn(_MARCADORES["TELEFONE"], texto)
    total += n
    return texto, total


# ---------------------------------------------------------------------------
# Presidio (opcional)
# ---------------------------------------------------------------------------
_MOTOR_PRESIDIO = "nao_testado"  # "ok" | "indisponivel" | "nao_testado"
_ANALISADOR = None
_ANONIMIZADOR = None
_PRESIDIO_IDIOMA = "en"  # idioma do modelo spaCy em uso ("en" ou "pt")


def _criar_motor_presidio():
    """Tenta subir o Presidio; devolve (analisador, anonimizador) ou None.

    O modelo spaCy é resolvido SEM tentar baixar nada: o
    ``AnalyzerEngine()`` padrão tenta baixar ``en_core_web_lg`` (~400 MB)
    quando ausente — e aborta o processo se o download falhar. Por isso
    o código verifica qual modelo já está instalado (lg → sm → pt sm) e
    só então cria o motor. Sem modelo spaCy instalado, devolve None e o
    chamador usa o fallback por regex.
    """
    global _MOTOR_PRESIDIO, _ANALISADOR, _ANONIMIZADOR, _PRESIDIO_IDIOMA
    if _MOTOR_PRESIDIO != "nao_testado":
        if _MOTOR_PRESIDIO == "ok":
            return _ANALISADOR, _ANONIMIZADOR
        return None
    try:
        from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer
        from presidio_analyzer.nlp_engine import NlpEngineProvider
        from presidio_anonymizer import AnonymizerEngine
        import spacy
    except ImportError:
        logger.info(
            "Presidio não instalado; usando fallback por regex "
            "(ver docs/privacidade-lgpd.md para instalar)."
        )
        _MOTOR_PRESIDIO = "indisponivel"
        return None

    modelo = None
    idioma = "en"
    for candidato, lingua in (
        ("en_core_web_lg", "en"),
        ("en_core_web_sm", "en"),
        ("pt_core_news_sm", "pt"),
    ):
        if spacy.util.is_package(candidato):
            modelo, idioma = candidato, lingua
            break
    if modelo is None:
        logger.info(
            "Presidio sem modelo spaCy instalado; usando fallback por regex "
            "(instale um com: python -m spacy download en_core_web_sm)."
        )
        _MOTOR_PRESIDIO = "indisponivel"
        return None

    class _ReconhecedorCpf(PatternRecognizer):
        """CPF com validação de dígito verificador (evita falsos positivos)."""

        def __init__(self) -> None:
            super().__init__(
                supported_entity="CPF",
                patterns=[
                    Pattern(
                        "CPF formatado",
                        r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b",
                        0.6,
                    ),
                    Pattern("CPF dígitos", r"\b\d{11}\b", 0.4),
                ],
                context=["cpf", "cadastro", "documento"],
            )

        def validate_result(self, pattern_text: str) -> bool:
            return _cpf_valido(pattern_text)

    try:
        if modelo == "en_core_web_lg":
            analisador = AnalyzerEngine()
        else:
            provedor = NlpEngineProvider(
                nlp_configuration={
                    "nlp_engine_name": "spacy",
                    "models": [
                        {"lang_code": idioma, "model_name": modelo},
                    ],
                }
            )
            analisador = AnalyzerEngine(
                nlp_engine=provedor.create_engine(),
                supported_languages=[idioma],
            )
    except Exception as exc:  # noqa: BLE001 - motor quebrou: fallback
        logger.info("Presidio não subiu (%s); usando fallback por regex.", exc)
        _MOTOR_PRESIDIO = "indisponivel"
        return None
    try:
        analisador.registry.add_recognizer(_ReconhecedorCpf())
    except Exception as exc:  # noqa: BLE001 - registro é opcional
        logger.warning("Não foi possível registrar o reconhecedor de CPF: %s", exc)
    _ANALISADOR = analisador
    _ANONIMIZADOR = AnonymizerEngine()
    _PRESIDIO_IDIOMA = idioma
    _MOTOR_PRESIDIO = "ok"
    logger.info(
        "Presidio disponível como motor de desidentificação (modelo %s).",
        modelo,
    )
    return _ANALISADOR, _ANONIMIZADOR


def _desidentificar_presidio(texto: str) -> tuple[str, int]:
    """Desidentifica com Presidio (e-mail, telefone, CPF, nomes)."""
    motor = _criar_motor_presidio()
    if motor is None:
        return _desidentificar_regex(texto)
    analisador, anonimizador = motor
    resultados = analisador.analyze(
        text=texto,
        entities=["EMAIL_ADDRESS", "PHONE_NUMBER", "CPF", "PERSON"],
        language=_PRESIDIO_IDIOMA,
    )
    if not resultados:
        return texto, 0
    # Operadores explícitos: os marcadores são os mesmos do fallback por
    # regex (<EMAIL>, <TELEFONE>, <CPF>) + <PESSOA> para nomes — o
    # dataset processado não depende de qual motor foi usado.
    from presidio_anonymizer import OperatorConfig

    operadores = {
        "EMAIL_ADDRESS": OperatorConfig("replace", {"new_value": "<EMAIL>"}),
        "PHONE_NUMBER": OperatorConfig("replace", {"new_value": "<TELEFONE>"}),
        "CPF": OperatorConfig("replace", {"new_value": "<CPF>"}),
        "PERSON": OperatorConfig("replace", {"new_value": "<PESSOA>"}),
    }
    anonimizado = anonimizador.anonymize(
        text=texto, analyzer_results=resultados, operators=operadores
    )
    return anonimizado.text, len(resultados)


def presidio_disponivel() -> bool:
    """True quando o Presidio subiu (modelo spaCy presente)."""
    return _criar_motor_presidio() is not None


def desidentificar_texto(texto: str, usar_presidio: bool | None = None) -> str:
    """Desidentifica um texto; devolve o texto com marcadores.

    ``usar_presidio=None`` (padrão): Presidio se disponível, senão o
    fallback por regex. ``True`` força o Presidio (cai para o fallback
    com aviso se indisponível); ``False`` força o fallback.
    """
    if not isinstance(texto, str) or not texto:
        return texto
    if usar_presidio is False:
        return _desidentificar_regex(texto)[0]
    if usar_presidio is True and _criar_motor_presidio() is None:
        logger.warning("Presidio solicitado, mas indisponível; usando regex.")
        return _desidentificar_regex(texto)[0]
    return _desidentificar_presidio(texto)[0]


# Parâmetros de query que carregam dado pessoal/segredo num link de
# vaga (ex.: ?email=..., ?cpf=..., ?token=...) — removidos inteiros.
_PARAMETROS_SENSIVEIS_LINK = {
    "email", "e-mail", "telefone", "phone", "celular", "cpf", "rg",
    "nome", "name", "token", "access_token", "api_key", "apikey",
    "app_id", "app_key", "password", "senha", "secret",
}


def _desidentificar_link(link: str) -> tuple[str, int]:
    """Desidentifica um link: sem userinfo, sem parâmetro sensível,
    e com e-mail/telefone/CPF do restante substituídos por marcadores."""
    if not isinstance(link, str) or not link:
        return link, 0
    trocas = 0
    try:
        partes = urllib.parse.urlparse(link)
        _porta = partes.port  # urlparse valida a porta só ao acessar
    except ValueError:
        return _desidentificar_regex(link)
    if partes.scheme in ("http", "https") and partes.hostname:
        netloc = partes.hostname
        if _porta:
            netloc = f"{netloc}:{_porta}"
        if partes.username or partes.password:
            trocas += 1
        pares = urllib.parse.parse_qsl(partes.query, keep_blank_values=True)
        mantidos = [
            (chave, valor)
            for chave, valor in pares
            if chave.lower() not in _PARAMETROS_SENSIVEIS_LINK
        ]
        trocas += len(pares) - len(mantidos)
        link = urllib.parse.urlunparse(
            (
                partes.scheme,
                netloc,
                partes.path,
                partes.params,
                urllib.parse.urlencode(mantidos),
                "",  # fragmento pode carregar dado pessoal; fora
            )
        )
        if partes.fragment:
            trocas += 1
    novo, n = _desidentificar_regex(link)
    return novo, trocas + n


def desidentificar_dataframe(
    df: pd.DataFrame,
    colunas: tuple[str, ...] = (
        "titulo",
        "empresa",
        "localizacao",
        "link",
        "resumo",
        "resumo_limpo",
    ),
    usar_presidio: bool | None = None,
) -> tuple[pd.DataFrame, int]:
    """Desidentifica as colunas de texto livre; devolve (df, nº de trocas).

    Cobre título/empresa/localização/link além dos resumos
    (auditoria 13/12): dado pessoal não mora só no resumo — título
    "Falar com fulano@empresa.com" e link com ?email= passavam
    intactos para o dataset processado.
    """
    df = df.copy()
    total_trocas = 0
    for coluna in colunas:
        if coluna not in df.columns:
            continue
        for indice, valor in df[coluna].items():
            if not isinstance(valor, str) or not valor:
                continue
            if coluna == "link":
                novo, n = _desidentificar_link(valor)
            elif usar_presidio is False:
                novo, n = _desidentificar_regex(valor)
            else:
                novo, n = _desidentificar_presidio(valor)
            if n:
                df.at[indice, coluna] = novo
                total_trocas += n
    if total_trocas:
        logger.info(
            "Desidentificação: %d dado(s) pessoal(is) substituído(s) por "
            "marcadores em %s.",
            total_trocas,
            list(colunas),
        )
    return df, total_trocas


# ---------------------------------------------------------------------------
# Retenção e exclusão (política em docs/privacidade-lgpd.md)
# ---------------------------------------------------------------------------
def aplicar_retencao(
    df: pd.DataFrame,
    dias: int = config.RETENCAO_PROCESSADO_DIAS,
    coluna: str = "data_coleta",
) -> tuple[pd.DataFrame, int]:
    """Descarta linhas com ``coluna`` mais antiga que ``dias``.

    Fail-closed (auditoria 13/12): linha sem data válida é
    DESCARTADA — sem data não há como provar que ela está dentro do
    prazo, e mantê-la para sempre anulava a retenção. Sem a coluna
    de data, nenhuma linha pode provar idade: todas são descartadas
    (com aviso). ``dias`` inválido (<= 0, NaN, inf) é erro de
    configuração e levanta ``ValueError`` em vez de apagar tudo ou
    nada em silêncio.
    """
    if (
        not isinstance(dias, (int, float))
        or isinstance(dias, bool)
        or not math.isfinite(dias)
        or dias < 1
    ):
        raise ValueError(f"Prazo de retenção inválido: {dias!r} dias.")
    if coluna not in df.columns:
        logger.warning(
            "Retenção fail-closed: coluna %r ausente; %d linha(s) "
            "descartada(s) por idade não comprovável.",
            coluna,
            len(df),
        )
        return df.iloc[0:0].copy(), len(df)
    datas = pd.to_datetime(df[coluna], errors="coerce", format="mixed")
    # datetime stdlib aqui (em vez de Timestamp.now() - Timedelta) para
    # não emitir DeprecationWarning de unidade genérica do NumPy.
    limite = pd.Timestamp(datetime.now() - timedelta(days=dias))
    manter = datas.notna() & (datas >= limite)
    removidos = int((~manter).sum())
    if removidos:
        logger.info(
            "Retenção (%d dias): %d linha(s) descartada(s).",
            dias,
            removidos,
        )
    return df[manter].copy(), removidos


def excluir_vaga_por_link(
    df: pd.DataFrame, link: str
) -> tuple[pd.DataFrame, int]:
    """Remove as linhas com o link dado (pedido de exclusão, LGPD Art. 18)."""
    if "link" not in df.columns:
        return df, 0
    manter = df["link"] != link
    removidos = int((~manter).sum())
    if removidos:
        logger.info("Exclusão: %d linha(s) removida(s).", removidos)  # link fora do log
    return df[manter].copy(), removidos


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Demonstra a desidentificação num texto de exemplo."
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Mostra antes/depois num texto com e-mail, telefone e CPF.",
    )
    args = parser.parse_args(argv)
    if not args.demo:
        parser.print_help()
        return 0
    exemplo = (
        "Vaga de Desenvolvedor Python. Fale com Ana Souza pelo e-mail "
        "ana.souza@empresa.com.br ou (11) 98765-4321. CPF para cadastro: "
        "529.982.247-25. Enviar currículo para rh@empresa.com."
    )
    print("Motor Presidio disponível:", presidio_disponivel())
    print("\nOriginal:\n", exemplo)
    print("\nDesidentificado:\n", desidentificar_texto(exemplo))
    return 0


if __name__ == "__main__":
    sys.exit(main())
