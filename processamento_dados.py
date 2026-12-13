"""Processamento e limpeza dos dados brutos de vagas.

Etapas:
    1. Remove duplicatas (título + empresa + localização + link).
    2. Normaliza o texto do resumo.
    3. Extrai e normaliza tecnologias-chave (com sinônimos).
    4. Extrai o nível de experiência (título tem prioridade sobre o resumo).
    5. Extrai a modalidade de trabalho (Remota / Híbrida / Presencial).
    6. Desidentifica dados pessoais dos resumos (LGPD — ver privacidade.py;
       desligável por TALENTPULSE_DESIDENTIFICAR_DADOS=false).
    7. Aplica a retenção: descarta vagas além do prazo da política
       (TALENTPULSE_RETENCAO_PROCESSADO_DIAS, padrão 365 dias).
    8. Salva ``data/vagas_infojobs_processadas.xlsx``.

Uso:
    python processamento_dados.py
"""

from __future__ import annotations

import re
import sys

import pandas as pd

import config

logger = config.setup_logging()

# ---------------------------------------------------------------------------
# Tecnologias-chave e sinônimos
# ---------------------------------------------------------------------------
# Lista única e ordenada — a exibição usa estes nomes exatos.
PALAVRAS_CHAVE_TECNOLOGIAS = sorted(
    {
        "Python", "Java", "JavaScript", "TypeScript", "C#", "C++", "Go", "PHP",
        "Ruby", "Swift", "Kotlin", "React", "Angular", "Vue.js", "Node.js",
        "Spring Boot", "Django", "Flask", "Ruby on Rails", "SQL", "PostgreSQL",
        "MySQL", "MongoDB", "Oracle", "Firebase", "Redis", "AWS", "Azure",
        "Google Cloud", "GCP", "Cloud", "Docker", "Kubernetes", "CI/CD",
        "Git", "GitHub", "GitLab", "Scrum", "Kanban", "Metodologias Ágeis",
        "Rest API", "APIs", "Microsserviços", "Microservices", "HTML", "CSS",
        "SASS", "Less", "jQuery", "Bootstrap", "Material UI", "Ant Design",
        "Linux", "Windows Server", "Shell Script", "Bash", "Powershell",
        "NoSQL", "Kafka", "RabbitMQ", "MQ", "Data Science",
        "Machine Learning", "ML", "IA", "Inteligência Artificial", "Big Data",
        "Spark", "Hadoop", "DevOps", "Azure DevOps", "Frontend", "Backend", "Full Stack",
        "Mobile", "UX/UI", "QA", "Automação de Testes", "OpenShift",
        "Terraform", "Ansible", "Jenkins", "CircleCI", "GitHub Actions",
        "Postman", "Swagger", "Jira", "Confluence", "Power BI", "Tableau",
        "Excel", "SEO", "Marketing Digital", "CRM", "Salesforce", "Zendesk",
        ".Net", ".NET Core", "Xamarin", "Kotlin Multiplatform",
        "Geração de Leads", "Inbound Sales", "Copywriting", "Vendas",
        "Suporte Técnico", "Business Intelligence", "BI", "Data Analytics",
        "Engenheiro de Dados",
    }
)

# Sinônimos e variações que apontam para o termo principal da lista.
MAPEAMENTO_SINONIMOS = {
    "ia": "Inteligência Artificial",
    "ai": "Inteligência Artificial",
    "ml": "Machine Learning",
    "react js": "React",
    "react.js": "React",
    "nodejs": "Node.js",
    "node js": "Node.js",
    "springboot": "Spring Boot",
    "google cloud platform": "Google Cloud",
    "ci cd": "CI/CD",
    "restapi": "Rest API",
    "metodologia agil": "Metodologias Ágeis",
    "metodologias ageis": "Metodologias Ágeis",
    "c sharp": "C#",
    "c plus plus": "C++",
    "ux ui": "UX/UI",
    "user experience": "UX/UI",
    "user interface": "UX/UI",
    "powerbi": "Power BI",
    "sqlserver": "SQL",
    "automacao de testes": "Automação de Testes",
    "bi": "Business Intelligence",
    "data analitics": "Data Analytics",  # grafia incorreta comum em anúncios
    "fullstack": "Full Stack",
    "frontend": "Frontend",
    "backend": "Backend",
    ".net": ".Net",
    "dot net": ".Net",
    "bigdata": "Big Data",
    "k8s": "Kubernetes",
    "azure devops": "Azure DevOps",
    "aws lambda": "AWS",
    "gcp bigquery": "Google Cloud",
    "front-end": "Frontend",
    "back-end": "Backend",
    "analista de dados": "Data Analytics",
    "engenheiro de dados": "Engenheiro de Dados",
    "git actions": "GitHub Actions",
}

# Garante que todos os termos da lista principal também estejam no mapa.
for _tech in PALAVRAS_CHAVE_TECNOLOGIAS:
    MAPEAMENTO_SINONIMOS.setdefault(_tech.lower(), _tech)


def _compilar_padrao(termo: str) -> re.Pattern:
    """Compila um padrão que casa o termo como unidade isolada.

    Usa lookarounds (``(?<!\\w)`` / ``(?!\\w)``) em vez de ``\\b`` porque
    termos como ``C#``, ``C++`` e ``.Net`` terminam/começam com caracteres
    não-alfabéticos, onde ``\\b`` falha. O lado sem caractere de palavra
    não recebe guarda — assim ``.Net`` casa também dentro de ``ASP.NET``.
    """
    esquerda = r"(?<!\w)" if termo[0].isalnum() or termo[0] == "_" else ""
    direita = r"(?!\w)" if termo[-1].isalnum() or termo[-1] == "_" else ""
    return re.compile(esquerda + re.escape(termo) + direita)


# Compilado uma única vez (antes: um re.search por termo e por linha).
PADROES_TECNOLOGIAS = [
    (_compilar_padrao(termo), normalizado)
    for termo, normalizado in MAPEAMENTO_SINONIMOS.items()
]

# Termos específicos que tornam o termo genérico redundante quando ambos
# casam no mesmo texto — sem isso, 1 menção vira 2 tecnologias e infla
# os gráficos top-10. Exemplos: "Power BI" casa o termo "power bi" E o
# sinônimo "bi" (-> "Business Intelligence"); "GitHub Actions" casa
# "github" e "github actions"; "ASP.NET Core" casa ".net" e ".net core"
# (o padrão de ".Net" não tem guarda à esquerda, por design, para casar
# dentro de "ASP.NET"). O mesmo vale para "Azure DevOps"/"Azure" e
# "Azure DevOps"/"DevOps", "Google Cloud"/"Cloud",
# "Ruby on Rails"/"Ruby" e "Kotlin Multiplatform"/"Kotlin".
TECNOLOGIAS_SUBSUMIDAS = {
    "Power BI": {"Business Intelligence"},
    "GitHub Actions": {"GitHub"},
    ".NET Core": {".Net"},
    "Azure DevOps": {"Azure", "DevOps"},
    "Google Cloud": {"Cloud"},
    "Ruby on Rails": {"Ruby"},
    "Kotlin Multiplatform": {"Kotlin"},
}

NENHUMA_TECNOLOGIA = "Nenhuma tecnologia chave encontrada"


def limpar_resumo(texto) -> str:
    """Normaliza espaços e quebras de linha do resumo."""
    if isinstance(texto, str):
        return " ".join(texto.split())
    return texto


def encontrar_e_normalizar_palavras_chave(texto) -> str:
    """Encontra tecnologias no texto e devolve os nomes normalizados.

    Apenas casamento por palavra isolada: o antigo fallback de
    substring (``termo in texto``) gerava falsos positivos — por exemplo,
    ``go`` casava dentro de ``algoritmo`` e ``ml`` dentro de ``html``.

    Desduplicação por subsumção: quando um termo específico e o termo
    genérico que ele contém casam no mesmo texto (ex.: "Power BI" e
    "Business Intelligence" via o sinônimo "bi"), só o específico é
    contado — 1 menção = 1 tecnologia (ver TECNOLOGIAS_SUBSUMIDAS).
    """
    if not isinstance(texto, str):
        return NENHUMA_TECNOLOGIA
    texto_lower = texto.lower()
    encontradas = {
        normalizado
        for padrao, normalizado in PADROES_TECNOLOGIAS
        if padrao.search(texto_lower)
    }
    for especifico, genericos in TECNOLOGIAS_SUBSUMIDAS.items():
        if especifico in encontradas:
            encontradas -= genericos
    if not encontradas:
        return NENHUMA_TECNOLOGIA
    return ", ".join(sorted(encontradas))


# ---------------------------------------------------------------------------
# Nível de experiência — o título tem prioridade; o resumo é fallback.
# ---------------------------------------------------------------------------
# "Sr" só conta quando NÃO é a abreviatura de "Senhor" (seguida de ponto).
PADROES_NIVEL = [
    (re.compile(r"\bs[eê]nior\b|\bsr\b(?!\.)"), "Sênior"),
    (re.compile(r"\bpleno\b"), "Pleno"),
    (re.compile(r"\bj[úu]nior\b|\bjr\b"), "Júnior"),
    (re.compile(r"\best[áa]gio\b|\bstagio\b|\bintern\b"), "Estágio"),
]


def extrair_nivel_experiencia(titulo, resumo_limpo) -> str:
    titulo_lower = titulo.lower() if isinstance(titulo, str) else ""
    resumo_lower = resumo_limpo.lower() if isinstance(resumo_limpo, str) else ""
    for padrao, nivel in PADROES_NIVEL:
        if padrao.search(titulo_lower):
            return nivel
    for padrao, nivel in PADROES_NIVEL:
        if padrao.search(resumo_lower):
            return nivel
    return "Não Especificado"


# ---------------------------------------------------------------------------
# Modalidade de trabalho
# ---------------------------------------------------------------------------
PADROES_REMOTO = [
    re.compile(p)
    for p in (
        r"\bremoto\b",
        r"\bremota\b",
        r"\bhome office\b",
        r"\b100% home office\b",
        r"\btrabalho remoto\b",
        r"\bfull remote\b",
    )
]
PADROES_HIBRIDO = [
    re.compile(p)
    for p in (
        r"\bh[íi]brido\b",
        r"\bmodelo h[íi]brido\b",
        r"\bmodo h[íi]brido\b",
        r"\bparte presencial\b",
        r"\balternado\b",
    )
]
PADROES_PRESENCIAL = [
    re.compile(p)
    for p in (r"\bpresencial\b", r"\bescrit[óo]rio\b", r"\bno local\b")
]

# Localizações que significam "sem localização definida" — nunca
# classificam a vaga como presencial.
LOCALIZACAO_AUSENTE = ("n/a", "não especificado", "nao especificado", "")


def extrair_modalidade_trabalho(titulo, resumo_limpo, localizacao) -> str:
    titulo_lower = titulo.lower() if isinstance(titulo, str) else ""
    resumo_lower = resumo_limpo.lower() if isinstance(resumo_limpo, str) else ""
    localizacao_lower = (
        localizacao.lower().strip() if isinstance(localizacao, str) else ""
    )

    if any(p.search(titulo_lower) for p in PADROES_REMOTO) or any(
        p.search(resumo_lower) for p in PADROES_REMOTO
    ) or "todo brasil" in localizacao_lower:
        return "Remota"
    if any(p.search(titulo_lower) for p in PADROES_HIBRIDO) or any(
        p.search(resumo_lower) for p in PADROES_HIBRIDO
    ):
        return "Híbrida"
    if any(p.search(titulo_lower) for p in PADROES_PRESENCIAL) or any(
        p.search(resumo_lower) for p in PADROES_PRESENCIAL
    ):
        return "Presencial"
    # Sem termo de modalidade: só é presencial se há localização real.
    if localizacao_lower not in LOCALIZACAO_AUSENTE and not localizacao_lower.startswith(
        "n/a"
    ):
        return "Presencial"
    return "Não Especificada"


def salvar_excel_seguro(df: pd.DataFrame, caminho) -> None:
    """Grava o DataFrame em .xlsx sem deixar fórmula viva (CWE-1236).

    O ``to_excel`` do pandas/openpyxl grava uma string que começa com
    ``=`` como FÓRMULA (``<f>`` no XML) — e o Excel a executa quando o
    operador abre o arquivo. Um título de vaga ``=HYPERLINK(...)`` ou
    ``=CMD(...)`` viraria código executado na máquina de quem abre o
    dataset. A correção é no sink (na gravação), sem alterar o dado:
    as células-fórmula são reescritas como texto (``inlineStr`` com
    ``quotePrefix``) e a releitura com ``pd.read_excel`` devolve o
    valor original, byte a byte (verificado no teste adversário).
    """
    df.to_excel(caminho, index=False)
    from openpyxl import load_workbook

    wb = load_workbook(caminho)
    neutralizadas = 0
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for cell in row:
                if cell.data_type == "f":
                    texto = cell.value  # o openpyxl devolve com o "=" inicial
                    cell.value = texto
                    cell.data_type = "s"
                    cell.quotePrefix = True
                    neutralizadas += 1
    if neutralizadas:
        wb.save(caminho)
        logger.info(
            "Excel seguro: %d célula(s) com '=' inicial neutralizada(s) "
            "como texto em '%s'.",
            neutralizadas,
            caminho,
        )


def validar_colunas(df: pd.DataFrame, obrigatorias: list[str], origem: str) -> None:
    ausentes = [c for c in obrigatorias if c not in df.columns]
    if ausentes:
        raise ValueError(
            f"Colunas ausentes em {origem}: {ausentes}. "
            f"Colunas presentes: {list(df.columns)}"
        )


def processar(df_vagas_brutas: pd.DataFrame) -> pd.DataFrame:
    """Aplica todas as etapas de limpeza e enriquecimento."""
    validar_colunas(
        df_vagas_brutas, config.COLUNAS_OBRIGATORIAS_PROCESSAMENTO, "dados brutos"
    )
    df = df_vagas_brutas.drop_duplicates(
        subset=["titulo", "empresa", "localizacao", "link"], keep="first"
    ).copy()
    logger.info("Vagas após remover duplicatas: %d", len(df))

    df["resumo_limpo"] = df["resumo"].apply(limpar_resumo)
    logger.info("Resumos limpos e normalizados.")

    df["tecnologias_encontradas"] = df["resumo_limpo"].apply(
        encontrar_e_normalizar_palavras_chave
    )
    logger.info("Tecnologias-chave extraídas e normalizadas.")

    df["nivel_experiencia"] = df.apply(
        lambda row: extrair_nivel_experiencia(row["titulo"], row["resumo_limpo"]),
        axis=1,
    )
    logger.info("Níveis de experiência extraídos.")

    df["modalidade_trabalho"] = df.apply(
        lambda row: extrair_modalidade_trabalho(
            row["titulo"], row["resumo_limpo"], row["localizacao"]
        ),
        axis=1,
    )
    logger.info("Modalidades de trabalho extraídas.")
    return df


def main() -> int:
    logger.info("Iniciando o processamento e limpeza de dados...")
    arquivo_entrada = config.ARQUIVO_BRUTO
    arquivo_saida = config.ARQUIVO_PROCESSADO

    if not arquivo_entrada.exists():
        logger.error("Arquivo de entrada '%s' não encontrado.", arquivo_entrada)
        logger.error("Execute 'coleta_dados.py' primeiro para gerar os dados brutos.")
        return 1

    try:
        config.verificar_tamanho_arquivo(arquivo_entrada)
        df_vagas_brutas = pd.read_excel(arquivo_entrada)
    except Exception as exc:  # noqa: BLE001 - arquivo corrompido/formato inválido
        logger.error("Erro ao carregar '%s': %s", arquivo_entrada, exc)
        return 1
    logger.info(
        "Dados brutos carregados de '%s'. Total de %d registros.",
        arquivo_entrada,
        len(df_vagas_brutas),
    )
    if df_vagas_brutas.empty:
        logger.warning("O arquivo bruto está vazio; nada a processar.")

    # Retenção do BRUTO (LGPD, auditoria 13/12): aplicada aqui, na
    # leitura, e o arquivo bruto é reescrito sem as linhas vencidas —
    # o bruto (com e-mail/telefone/CPF dos resumos) expira de fato,
    # independente da desidentificação estar ligada ou não.
    from privacidade import aplicar_retencao

    df_vagas_brutas, removidos_bruto = aplicar_retencao(
        df_vagas_brutas, dias=config.RETENCAO_BRUTO_DIAS
    )
    if removidos_bruto:
        salvar_excel_seguro(df_vagas_brutas, arquivo_entrada)
        logger.info(
            "Retenção do bruto: %d linha(s) vencida(s) removida(s) de '%s'.",
            removidos_bruto,
            arquivo_entrada,
        )

    try:
        df_vagas_limpo = processar(df_vagas_brutas)
    except ValueError as exc:
        logger.error("Falha de validação: %s", exc)
        return 1

    # LGPD: desidentifica título/empresa/localização/link/resumos
    # antes de salvar o dataset que o dashboard lê (e-mail, telefone,
    # CPF, nomes com Presidio quando disponível; fallback por regex
    # — ver privacidade.py).
    if config.DESIDENTIFICAR_DADOS:
        from privacidade import desidentificar_dataframe

        df_vagas_limpo, _trocas = desidentificar_dataframe(df_vagas_limpo)
    else:
        logger.warning(
            "Desidentificação desligada (TALENTPULSE_DESIDENTIFICAR_DADOS=false); "
            "os dados vão para o dataset processado com os dados pessoais."
        )
    # Retenção do processado: SEMPRE aplicada — desligar a
    # desidentificação não desliga a retenção (auditoria 13/12).
    df_vagas_limpo, _removidos = aplicar_retencao(
        df_vagas_limpo, dias=config.RETENCAO_PROCESSADO_DIAS
    )

    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    salvar_excel_seguro(df_vagas_limpo, arquivo_saida)
    logger.info("Dados processados e limpos salvos em '%s'.", arquivo_saida)
    logger.info("Processamento concluído com sucesso!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
