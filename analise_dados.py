import pandas as pd
import os
from collections import Counter
import matplotlib.pyplot as plt
import seaborn as sns

print("Iniciando a análise de dados e geração de visualizações...")

# Define o caminho do arquivo de dados processados
arquivo_processado = "data/vagas_infojobs_processadas.xlsx"

# Verifica se o arquivo de entrada existe
if not os.path.exists(arquivo_processado):
    print(f"ERRO: O arquivo de dados processados '{arquivo_processado}' não foi encontrado.")
    print("Por favor, execute 'processamento_dados.py' primeiro.")
    exit()

# Carrega os dados processados
try:
    df_vagas = pd.read_excel(arquivo_processado)
    print(f"Dados processados carregados com sucesso de '{arquivo_processado}'. Total de {len(df_vagas)} registros.")
except Exception as e:
    print(f"ERRO ao carregar o arquivo Excel '{arquivo_processado}': {e}")
    exit()

# --- ANÁLISES BÁSICAS ---

print("\n--- Resultados da Análise ---")

# 1. Contagem de Vagas por Localização
print("\n1. Contagem de Vagas por Localização:")
contagem_localizacao = df_vagas['localizacao'].value_counts()
print(contagem_localizacao.head(10)) # Mostra as 10 principais localizações

# 2. Contagem das Tecnologias Mais Procuradas
print("\n2. As 10 Tecnologias Mais Procuradas:")
todas_tecnologias = []
for techs_str in df_vagas['tecnologias_encontradas']:
    if isinstance(techs_str, str) and techs_str != 'Nenhuma tecnologia chave encontrada':
        todas_tecnologias.extend([tech.strip() for tech in techs_str.split(',')])

contagem_tecnologias = Counter(todas_tecnologias)

for tech, count in contagem_tecnologias.most_common(10):
    print(f"- {tech}: {count} vagas")

# 3. Vagas com Resumo Não Encontrado
vagas_sem_resumo = df_vagas[df_vagas['resumo'] == 'Resumo não encontrado.']
if not vagas_sem_resumo.empty:
    print(f"\n3. Vagas onde o Resumo NÃO foi Encontrado: {len(vagas_sem_resumo)} (Verifique a classe do resumo nessas páginas!)")
    print(vagas_sem_resumo[['titulo', 'link']].head())
else:
    print("\n3. Todas as vagas processadas possuem resumo!")

# 4. Contagem de Vagas por Nível de Experiência
print("\n4. Contagem de Vagas por Nível de Experiência:")
contagem_nivel = df_vagas['nivel_experiencia'].value_counts()
# Define uma ordem específica para o gráfico, se desejar
ordem_niveis = ['Estágio', 'Júnior', 'Pleno', 'Sênior', 'Não Especificado']
contagem_nivel = contagem_nivel.reindex(ordem_niveis, fill_value=0) # Garante que todos apareçam, mesmo com 0
print(contagem_nivel)

# --- NOVO TRECHO: Contagem de Vagas por Modalidade de Trabalho ---
print("\n5. Contagem de Vagas por Modalidade de Trabalho:")
contagem_modalidade = df_vagas['modalidade_trabalho'].value_counts()
# Definir uma ordem preferencial para o gráfico
ordem_modalidades = ['Remota', 'Híbrida', 'Presencial', 'Não Especificada']
contagem_modalidade = contagem_modalidade.reindex(ordem_modalidades, fill_value=0)
print(contagem_modalidade)
# --- FIM DO NOVO TRECHO ---


# --- VISUALIZAÇÃO DE DADOS ---

print("\nGerando visualizações mais atraentes...")

# Configurações para melhorar a aparência dos gráficos
sns.set_style("whitegrid") # Estilo geral: fundo branco com grade suave
plt.rcParams['figure.figsize'] = (12, 7) # Tamanho padrão da figura para a maioria dos gráficos
plt.rcParams['font.size'] = 12 # Tamanho da fonte geral
plt.rcParams['axes.labelsize'] = 14 # Tamanho da fonte dos rótulos dos eixos
plt.rcParams['axes.titlesize'] = 16 # Tamanho da fonte dos títulos dos gráficos
plt.rcParams['xtick.labelsize'] = 12 # Tamanho da fonte dos rótulos do eixo X
plt.rcParams['ytick.labelsize'] = 12 # Tamanho da fonte dos rótulos do eixo Y


# Gráfico 1: Vagas por Localização
plt.figure(figsize=(10, 6)) # Tamanho específico para este gráfico
sns.barplot(x=contagem_localizacao.head(10).index, y=contagem_localizacao.head(10).values, palette='viridis')
plt.title('Top 10 Localizações com Vagas de Desenvolvedor Software')
plt.xlabel('Localização')
plt.ylabel('Número de Vagas')
plt.xticks(rotation=45, ha='right') # Rotaciona os rótulos para melhor leitura
plt.tight_layout() # Ajusta o layout para evitar cortes
plt.savefig('data/top10_localizacoes.png') # Salva o gráfico
print("Gráfico 'top10_localizacoes.png' salvo em 'data/'.")


# Gráfico 2: Top 10 Tecnologias Mais Procuradas
plt.figure(figsize=(12, 7)) # Tamanho específico para este gráfico
# Converte o Counter para um DataFrame para facilitar o uso com seaborn
df_tecnologias = pd.DataFrame(contagem_tecnologias.most_common(10), columns=['Tecnologia', 'Número de Vagas'])
sns.barplot(x='Tecnologia', y='Número de Vagas', data=df_tecnologias, palette='magma')
plt.title('Top 10 Tecnologias Mais Procuradas para Desenvolvedor Software')
plt.xlabel('Tecnologia')
plt.ylabel('Número de Vagas')
plt.xticks(rotation=45, ha='right')
plt.tight_layout()
plt.savefig('data/top10_tecnologias.png') # Salva o gráfico
print("Gráfico 'top10_tecnologias.png' salvo em 'data/'.")

# Gráfico 3: Níveis de Experiência
plt.figure(figsize=(8, 5)) # Tamanho específico para este gráfico
sns.barplot(x=contagem_nivel.index, y=contagem_nivel.values, palette='plasma', order=ordem_niveis) # Usa a ordem definida
plt.title('Vagas por Nível de Experiência')
plt.xlabel('Nível de Experiência')
plt.ylabel('Número de Vagas')
plt.tight_layout()
plt.savefig('data/nivel_experiencia.png')
print("Gráfico 'nivel_experiencia.png' salvo em 'data/'.")

# --- NOVO TRECHO: Gráfico de Modalidades de Trabalho ---
plt.figure(figsize=(8, 5))
sns.barplot(x=contagem_modalidade.index, y=contagem_modalidade.values, palette='cividis', order=ordem_modalidades)
plt.title('Vagas por Modalidade de Trabalho')
plt.xlabel('Modalidade de Trabalho')
plt.ylabel('Número de Vagas')
plt.tight_layout()
plt.savefig('data/modalidade_trabalho.png')
print("Gráfico 'modalidade_trabalho.png' salvo em 'data/'.")
# --- FIM DO NOVO TRECHO ---


print("\nAnálise de dados e visualizações concluídas!")
plt.show() # Mostra os gráficos na tela (opcional, pode remover se preferir apenas salvar)