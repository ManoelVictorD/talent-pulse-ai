import pandas as pd
import os
import re # Importar para usar expressões regulares
from collections import Counter # Pode ser útil para testes, mas não estritamente necessário aqui

print("Iniciando o processamento e limpeza de dados...")

# Define os caminhos dos arquivos de entrada e saída
arquivo_entrada = "data/vagas_infojobs_brutas.xlsx"
arquivo_saida = "data/vagas_infojobs_processadas.xlsx"

# Verifica se o arquivo de entrada existe
if not os.path.exists(arquivo_entrada):
    print(f"ERRO: O arquivo de entrada '{arquivo_entrada}' não foi encontrado.")
    print("Por favor, execute 'coleta_dados.py' primeiro para gerar os dados brutos.")
    exit() # Sai do script se o arquivo não existir

# Carrega os dados brutos
try:
    df_vagas_brutas = pd.read_excel(arquivo_entrada)
    print(f"Dados brutos carregados com sucesso de '{arquivo_entrada}'. Total de {len(df_vagas_brutas)} registros.")
except Exception as e:
    print(f"ERRO ao carregar o arquivo Excel '{arquivo_entrada}': {e}")
    exit()

# --- MÓDULO 1: PROCESSAMENTO E LIMPEZA DE DADOS ---

# 1. Remover Duplicatas
# Consideramos uma vaga duplicada se TÍTULO, EMPRESA e LOCALIZAÇÃO forem os mesmos.
# Manter a primeira ocorrência.
df_vagas_limpo = df_vagas_brutas.drop_duplicates(subset=['titulo', 'empresa', 'localizacao', 'link'], keep='first')
print(f"Número de vagas após remover duplicatas: {len(df_vagas_limpo)}")

# 2. Limpeza Básica de Texto no Resumo
# Remover múltiplos espaços, quebras de linha e normalizar.
def limpar_resumo(texto):
    if isinstance(texto, str): # Garante que estamos trabalhando com string
        texto = ' '.join(texto.split()) # Substitui múltiplos espaços e quebras de linha por um único espaço
        texto = texto.replace('\n', ' ').replace('\r', ' ').strip() # Garante quebra de linha seja substituída
        return texto
    return texto # Retorna o próprio valor se não for string (ex: N/A, NaN)

df_vagas_limpo['resumo_limpo'] = df_vagas_limpo['resumo'].apply(limpar_resumo)
print("Resumos limpos e normalizados.")

# 3. Extração e Normalização de Palavras-chave (Tecnologias/Ferramentas)
palavras_chave_tecnologias = [
    'Python', 'Java', 'JavaScript', 'TypeScript', 'C#', 'C++', 'Go', 'PHP', 'Ruby', 'Swift', 'Kotlin',
    'React', 'Angular', 'Vue.js', 'Node.js', 'Spring Boot', 'Django', 'Flask', 'Ruby on Rails',
    'SQL', 'PostgreSQL', 'MySQL', 'MongoDB', 'Oracle', 'Firebase', 'Redis',
    'AWS', 'Azure', 'Google Cloud', 'GCP', 'Cloud', 'Docker', 'Kubernetes', 'CI/CD', 'Git', 'GitHub', 'GitLab',
    'Scrum', 'Kanban', 'Metodologias Ágeis', 'Rest API', 'APIs', 'Microsserviços', 'Microservices',
    'HTML', 'CSS', 'SASS', 'Less', 'JQuery', 'Bootstrap', 'Material UI', 'Ant Design',
    'Linux', 'Windows Server', 'Shell Script', 'Bash', 'Powershell',
    'NoSQL', 'Kafka', 'RabbitMQ', 'MQ',
    'Data Science', 'Machine Learning', 'ML', 'IA', 'Inteligência Artificial', 'Big Data', 'Spark', 'Hadoop',
    'DevOps', 'Frontend', 'Backend', 'Full Stack', 'Mobile', 'UX/UI', 'QA', 'Automação de Testes',
    'Kubernetes', 'OpenShift', 'Terraform', 'Ansible', 'Jenkins', 'CircleCI', 'Git Actions',
    'Postman', 'Swagger', 'Jira', 'Confluence', 'Power BI', 'Tableau', 'Excel',
    'SEO', 'Marketing Digital', 'CRM', 'Salesforce', 'Zendesk',
    '.Net', '.NET Core', 'Xamarin', 'Kotlin Multiplatform',
    'Geração de Leads', 'Inbound Sales', 'Copywriting', 'SEO', 'CRM', 'Vendas', 'Suporte Técnico',
    'Business Intelligence', 'BI', 'Data Analytics', 'Engenheiro de Dados'
]

# Mapeamento de termos comuns e suas variações para o termo principal
mapping_sinonimos = {
    'ia': 'Inteligência Artificial', 'ai': 'Inteligência Artificial',
    'ml': 'Machine Learning',
    'react js': 'React', 'react.js': 'React',
    'nodejs': 'Node.js', 'node js': 'Node.js',
    'springboot': 'Spring Boot',
    'google cloud platform': 'Google Cloud',
    'ci cd': 'CI/CD',
    'restapi': 'Rest API',
    'metodologia agil': 'Metodologias Ágeis', 'metodologias ageis': 'Metodologias Ágeis',
    'c sharp': 'C#',
    'c plus plus': 'C++',
    'ux ui': 'UX/UI', 'user experience': 'UX/UI', 'user interface': 'UX/UI',
    'powerbi': 'Power BI',
    'sqlserver': 'SQL', # Ou SQL Server se quiser ser mais específico
    'automacao de testes': 'Automação de Testes',
    'bi': 'Business Intelligence',
    'data analitics': 'Data Analytics',
    'fullstack': 'Full Stack',
    'frontend': 'Frontend',
    'backend': 'Backend',
    '.net': '.Net', 'dot net': '.Net',
    'bigdata': 'Big Data',
    'k8s': 'Kubernetes',
    'azure devops': 'Azure DevOps',
    'aws lambda': 'AWS',
    'gcp bigquery': 'Google Cloud',
    'front-end': 'Frontend',
    'back-end': 'Backend',
    'analista de dados': 'Data Analytics',
    'engenheiro de dados': 'Engenheiro de Dados'
}

# Garante que todos os termos da lista principal também estejam no mapping_sinonimos
for tech in palavras_chave_tecnologias:
    if tech.lower() not in mapping_sinonimos:
        mapping_sinonimos[tech.lower()] = tech

# Função para encontrar e NORMALIZAR palavras-chave no texto
def encontrar_e_normalizar_palavras_chave(texto):
    normalizadas_encontradas = set() # Usar set para garantir termos únicos
    if isinstance(texto, str):
        texto_lower = texto.lower()
        
        for termo_buscavel, termo_normalizado in mapping_sinonimos.items():
            # Usar regex para buscar por palavras completas ou no início/fim de palavras
            if re.search(r'\b' + re.escape(termo_buscavel) + r'\b', texto_lower):
                normalizadas_encontradas.add(termo_normalizado)
            # Caso o termo seja uma parte de uma palavra maior e você queira pegá-lo
            elif termo_buscavel in texto_lower: # fallback para termos que não são palavras completas
                normalizadas_encontradas.add(termo_normalizado)
    
    lista_normalizada = sorted(list(normalizadas_encontradas))
    return ', '.join(lista_normalizada) if lista_normalizada else 'Nenhuma tecnologia chave encontrada'

df_vagas_limpo['tecnologias_encontradas'] = df_vagas_limpo['resumo_limpo'].apply(encontrar_e_normalizar_palavras_chave)
print("Tecnologias-chave extraídas e normalizadas.")

# Extração de Nível de Experiência
def extrair_nivel_experiencia(titulo, resumo_limpo):
    titulo_lower = titulo.lower() if isinstance(titulo, str) else ''
    resumo_lower = resumo_limpo.lower() if isinstance(resumo_limpo, str) else ''

    # Prioridade: Sênior, Pleno, Júnior, Estágio
    if re.search(r'\bsenior\b|\bsr\b', titulo_lower) or re.search(r'\bsenior\b|\bsr\b', resumo_lower):
        return 'Sênior'
    if re.search(r'\bpleno\b|\bpl\b', titulo_lower) or re.search(r'\bpleno\b|\bpl\b', resumo_lower):
        return 'Pleno'
    if re.search(r'\bjúnior\b|\bjr\b|\bjunior\b', titulo_lower) or re.search(r'\bjúnior\b|\bjr\b|\bjunior\b', resumo_lower):
        return 'Júnior'
    if re.search(r'\bestágio\b|\bstagio\b|\bintern\b', titulo_lower) or re.search(r'\bestágio\b|\bstagio\b|\bintern\b', resumo_lower):
        return 'Estágio'
    
    return 'Não Especificado'

df_vagas_limpo['nivel_experiencia'] = df_vagas_limpo.apply(
    lambda row: extrair_nivel_experiencia(row['titulo'], row['resumo_limpo']), axis=1
)
print("Níveis de experiência extraídos.")

# --- NOVO TRECHO: Extração da Modalidade de Trabalho ---
def extrair_modalidade_trabalho(titulo, resumo_limpo, localizacao):
    titulo_lower = titulo.lower() if isinstance(titulo, str) else ''
    resumo_lower = resumo_limpo.lower() if isinstance(resumo_limpo, str) else ''
    localizacao_lower = localizacao.lower() if isinstance(localizacao, str) else ''

    # Prioridade de detecção: Remoto (pode ser prioritário se queremos que o script de agendamento de vagas filtre isso), Híbrido, Presencial

    # Vaga Remota
    termos_remoto = [r'\bremoto\b', r'\bremota\b', r'\bhome office\b', r'\b100% home office\b', r'\btrabalho remoto\b', r'\bfull remote\b']
    if any(re.search(termo, titulo_lower) for termo in termos_remoto) or \
       any(re.search(termo, resumo_lower) for termo in termos_remoto) or \
       'todo brasil' in localizacao_lower: # Adicionar 'Todo Brasil' como indicativo de remoto
        return 'Remota'

    # Vaga Híbrida
    termos_hibrido = [r'\bhíbrido\b', r'\bhibrido\b', r'\bmodelo híbrido\b', r'\bmodo híbrido\b', r'\bparte presencial\b', r'\balternado\b']
    if any(re.search(termo, titulo_lower) for termo in termos_hibrido) or \
       any(re.search(termo, resumo_lower) for termo in termos_hibrido):
        return 'Híbrida'
    
    # Vaga Presencial (Se não é Remota nem Híbrida, e tem uma localização específica)
    # Cuidado para não classificar "Não Especificado" como presencial
    termos_presencial = [r'\bpresencial\b', r'\bescritório\b', r'\bno local\b']
    if any(re.search(termo, titulo_lower) for termo in termos_presencial) or \
       any(re.search(termo, resumo_lower) for termo in termos_presencial):
        return 'Presencial'
    
    # Se a localização não é "Todo Brasil" e não encontramos termos de remoto/híbrido/presencial,
    # assumimos que é presencial, mas com menor certeza. Ou deixamos como "Não Especificada".
    # Para este projeto, se não tem termo de remoto/híbrido E TEM localização específica, vamos classificar como presencial.
    if localizacao_lower != 'todo brasil' and localizacao_lower != 'n/a':
        return 'Presencial'

    return 'Não Especificada'

df_vagas_limpo['modalidade_trabalho'] = df_vagas_limpo.apply(
    lambda row: extrair_modalidade_trabalho(row['titulo'], row['resumo_limpo'], row['localizacao']), axis=1
)
print("Modalidades de trabalho extraídas.")
# --- FIM DO NOVO TRECHO ---


# Salvar os dados processados em um novo arquivo Excel
df_vagas_limpo.to_excel(arquivo_saida, index=False)

print(f"\nDados processados e limpos salvos em '{arquivo_saida}'.")
print("Processamento concluído com sucesso!")