import streamlit as st
import pandas as pd
import os
import re
from collections import Counter
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np
from datetime import datetime
import plotly.express as px # ### NOVO: Importa Plotly Express para gráficos interativos
from wordcloud import WordCloud # Para a nuvem de palavras

# --- Configurações da Página do Streamlit (Tema Escuro, Ícones, Layout Wide) ---
st.set_page_config(
    page_title="TalentPulse AI - Análise de Vagas",
    page_icon="⚡", # Ícone de relâmpago para um toque futurista
    layout="wide", # Usa a largura total da tela
    initial_sidebar_state="expanded"
)

# ### MELHORIA: Estilo CSS Global para um Tema Escuro mais coeso e moderno
# Isso garante que Streamlit components (como botões, seletores) também se adequem ao tema.
st.markdown("""
<style>
    /* Estilo geral para o tema escuro */
    .stApp {
        background-color: #0d1117; /* Fundo escuro quase preto */
        color: #e6edf3; /* Cor do texto claro */
    }
    /* Estilo para sidebar e seus elementos */
    .st-emotion-cache-1ldf5r0 { /* Seletor para a sidebar principal */
        background-color: #161b22; /* Um tom um pouco mais claro para a sidebar */
        color: #e6edf3;
    }
    .st-emotion-cache-vk337f { /* Títulos da sidebar */
        color: #8c8c8c; /* Um cinza mais suave para títulos de seção */
    }
    /* Métrica do Streamlit (valores numéricos grandes) */
    [data-testid="stMetricValue"] {
        color: #00ff8c; /* Verde neon para os valores principais */
        font-size: 2.5em; /* Aumentar o tamanho */
        font-weight: bold;
    }
    [data-testid="stMetricLabel"] {
        color: #e6edf3; /* Cor do label da métrica */
        font-size: 1.1em;
    }
    [data-testid="stMetricDelta"] {
        color: #00aaff; /* Azul para o delta, se houver */
    }
    /* Botões e seletores - um pouco mais de contraste */
    .stButton>button {
        background-color: #21262d;
        color: #e6edf3;
        border: 1px solid #30363d;
    }
    .stSelectbox>div>div {
        background-color: #21262d;
        color: #e6edf3;
        border: 1px solid #30363d;
    }
    .stMultiSelect>div>div {
        background-color: #21262d;
        color: #e6edf3;
        border: 1px solid #30363d;
    }
    .stSlider>div>div>div {
        background-color: #21262d;
    }
    /* Container com borda */
    .st-emotion-cache-1a32fjp { /* Seletor para o container com borda */
        border: 1px solid #30363d; /* Borda mais fina e discreta */
        border-radius: 8px; /* Cantos arredondados */
        padding: 1rem; /* Espaçamento interno */
        background-color: #161b22; /* Fundo levemente diferente */
    }
    /* Títulos de seção */
    h1, h2, h3, h4, h5, h6 {
        color: #00aaff; /* Azul claro para títulos */
    }
    p {
        color: #e6edf3; /* Cor padrão para parágrafos */
    }
    .stAlert { /* Mensagens de alerta, info, erro */
        background-color: #161b22;
        border: 1px solid #30363d;
        color: #e6edf3;
    }
</style>
""", unsafe_allow_html=True)


# --- Título Principal do Dashboard ---
st.title("TalentPulse AI: Dashboard de Vagas de Desenvolvedor Software 🚀")
st.markdown("Uma análise inteligente e **dinâmica** das vagas de emprego no Infojobs, com foco nas tendências de mercado.")

# --- Definir o caminho do arquivo processado no escopo global ---
arquivo_processado = "data/vagas_infojobs_processadas.xlsx" 

# --- Carregamento dos Dados (Com cache e tratamento de erro) ---
@st.cache_data(ttl=3600) # Cache por 1 hora (3600 segundos).
def carregar_dados():
    with st.spinner("Carregando e preparando os dados... Aguarde o TalentPulse AI..."): # ### MELHORIA: Spinner de carregamento
        if not os.path.exists(arquivo_processado):
            st.error(f"ERRO: O arquivo de dados processados '{arquivo_processado}' não foi encontrado.")
            st.info("Por favor, execute '.\executar_fluxo.bat' primeiro para gerar os dados mais recentes.")
            st.stop()
        try:
            df = pd.read_excel(arquivo_processado)
            
            # ### NOVO/MELHORIA: Garantir que 'data_coleta' seja datetime
            if 'data_coleta' in df.columns:
                df['data_coleta'] = pd.to_datetime(df['data_coleta'], errors='coerce') # 'coerce' para lidar com erros e tornar NaT
                df = df.dropna(subset=['data_coleta']) # Remover linhas com data inválida se houver
            else:
                st.warning("Coluna 'data_coleta' não encontrada. Alguns gráficos de tendência podem não ser exibidos.")
                df['data_coleta'] = pd.NaT # Adiciona uma coluna vazia para evitar erros
            
            # ### MELHORIA: Tratar 'tecnologias_encontradas' para lista
            df['tecnologias_encontradas_list'] = df['tecnologias_encontradas'].apply(
                lambda x: [tech.strip() for tech in str(x).split(',') if tech.strip() != 'Nenhuma tecnologia chave encontrada'] if isinstance(x, str) else []
            )
            
            return df
        except Exception as e:
            st.error(f"ERRO ao carregar o arquivo Excel '{arquivo_processado}': {e}")
            st.stop()
    
df_vagas_original = carregar_dados()
df_vagas = df_vagas_original.copy()

if df_vagas is None or df_vagas.empty: # ### MELHORIA: Verifica se o DF está vazio após o carregamento
    st.warning("Nenhum dado de vaga disponível para análise. O arquivo de dados pode estar vazio.")
    st.stop()

# --- BARRA LATERAL: FILTROS ROBUSTOS E INTELIGENTES ---
st.sidebar.header("⚙️ Configurações de Análise")
st.sidebar.markdown("Use os filtros abaixo para refinar os dados exibidos no dashboard.")

# Filtro 1: Nível de Experiência
niveis_unicos = ['Todos'] + sorted(df_vagas['nivel_experiencia'].dropna().unique().tolist())
ordem_niveis_preferencial = ['Todos', 'Estágio', 'Júnior', 'Pleno', 'Sênior', 'Não Especificado']
niveis_ordenados = [n for n in ordem_niveis_preferencial if n in niveis_unicos]
for n in niveis_unicos:
    if n not in niveis_ordenados:
        niveis_ordenados.append(n)

selected_nivel = st.sidebar.selectbox("Selecione o Nível de Experiência:", niveis_ordenados)

# Filtro 2: Modalidade de Trabalho
modalidades_unicas = ['Todas'] + sorted(df_vagas['modalidade_trabalho'].dropna().unique().tolist())
ordem_modalidades_preferencial = ['Todas', 'Remota', 'Híbrida', 'Presencial', 'Não Especificada']
modalidades_ordenadas = [m for m in ordem_modalidades_preferencial if m in modalidades_unicas]
for m in modalidades_unicas:
    if m not in modalidades_ordenadas:
        modalidades_ordenadas.append(m)

selected_modalidade = st.sidebar.selectbox("Selecione a Modalidade de Trabalho:", modalidades_ordenadas)

# Filtro 3: Localização (Top N com opção de Todos)
# ### MELHORIA: Excluir 'Não Especificado' da contagem top N para seleção, mas manter para o gráfico se for o caso
localizacoes_validas = df_vagas[df_vagas['localizacao'] != 'Não Especificado']['localizacao'].value_counts().reset_index()
localizacoes_validas.columns = ['localizacao', 'count']
top_n_localizacoes = localizacoes_validas['localizacao'].tolist()

localizacoes_filtro = ['Todas as Localizações'] + top_n_localizacoes
selected_localizacao = st.sidebar.selectbox("Filtre por Localização Específica:", localizacoes_filtro)

# Filtro 4: Tecnologias (Multiselect para múltiplas escolhas)
todas_tecnologias_unicas = sorted(list(set(tech for sublist in df_vagas['tecnologias_encontradas_list'] for tech in sublist if tech))) # ### MELHORIA: Filtrar vazios
selected_tecnologias = st.sidebar.multiselect("Filtre por Tecnologias:", todas_tecnologias_unicas)


# --- Aplicação dos Filtros ao DataFrame ---
df_filtrado = df_vagas.copy()

if selected_nivel != 'Todos':
    df_filtrado = df_filtrado[df_filtrado['nivel_experiencia'] == selected_nivel]

if selected_modalidade != 'Todas':
    df_filtrado = df_filtrado[df_filtrado['modalidade_trabalho'] == selected_modalidade]

if selected_localizacao != 'Todas as Localizações':
    df_filtrado = df_filtrado[df_filtrado['localizacao'] == selected_localizacao]

if selected_tecnologias:
    df_filtrado = df_filtrado[df_filtrado['tecnologias_encontradas_list'].apply(
        lambda x: all(tech in x for tech in selected_tecnologias)
    )]

if df_filtrado.empty:
    st.warning("Nenhuma vaga encontrada com os filtros selecionados. Por favor, ajuste os filtros.")
    st.stop()

# --- Exibição de Resumo (AGORA REATIVO AOS FILTROS E MAIS ESTILIZADO!) ---
st.subheader("📊 Resumo da Análise (Dados Filtrados)")

with st.container(border=True):
    col1, col2, col3, col4 = st.columns(4)

    # ### MELHORIA: Métricas com ícones mais expressivos
    display_metric = lambda col, title, value, delta=None, delta_color="normal": \
        col.metric(f"{title}", value, delta, delta_color=delta_color)

    # Exemplo de delta (usando uma base de comparação do total de vagas original)
    # Apenas para fins de demonstração, o delta é a diferença para o total não filtrado
    delta_vagas = len(df_filtrado) - len(df_vagas_original)
    
    display_metric(col1, "Total de Vagas Filtradas ⚡", len(df_filtrado), delta=delta_vagas, delta_color="inverse" if delta_vagas < 0 else "normal") 
    
    # Previne divisão por zero
    media_tecnologias = np.mean([len(t) for t in df_filtrado['tecnologias_encontradas_list'] if t]) if len(df_filtrado) > 0 else 0
    display_metric(col2, "Média de Tecnologias por Vaga 💡", f"{media_tecnologias:.1f}")

    vagas_com_resumo_filtradas = df_filtrado[df_filtrado['resumo'] != 'Resumo não encontrado.']
    # Previne divisão por zero
    percentual_resumo = (len(vagas_com_resumo_filtradas) / len(df_filtrado)) * 100 if len(df_filtrado) > 0 else 0
    display_metric(col3, "Vagas com Resumo Completo 📄", f"{len(vagas_com_resumo_filtradas)} ({percentual_resumo:.1f}%)")
    display_metric(col4, "Empresas Únicas 🏢", df_filtrado['empresa'].nunique())

st.markdown("---")

# --- Exibição dos Gráficos (TODOS AGORA REATIVOS E COM NOVO LAYOUT!) ---
st.subheader("📈 Gráficos de Análise Dinâmica e Tendências")

# ### MELHORIA: Estilos de Matplotlib/Seaborn para melhor integração com tema escuro
sns.set_style("darkgrid") 
plt.rcParams['figure.figsize'] = (12, 7)
plt.rcParams['font.size'] = 12
plt.rcParams['axes.labelsize'] = 14
plt.rcParams['axes.titlesize'] = 16
plt.rcParams['xtick.labelsize'] = 12
plt.rcParams['ytick.labelsize'] = 12
plt.rcParams['text.color'] = '#e6edf3' # Cor do texto para tema escuro
plt.rcParams['axes.labelcolor'] = '#e6edf3'
plt.rcParams['xtick.labelcolor'] = '#e6edf3'
plt.rcParams['ytick.labelcolor'] = '#e6edf3'
plt.rcParams['axes.edgecolor'] = '#30363d' # Borda dos eixos
plt.rcParams['grid.color'] = '#30363d' # Cor da grade
plt.rcParams['figure.facecolor'] = '#0d1117' # Fundo da figura
plt.rcParams['axes.facecolor'] = '#161b22' # Fundo da área de plotagem


# Layout de 2x2 para os gráficos principais
col_graf1, col_graf2 = st.columns(2)
col_graf3, col_graf4 = st.columns(2)
col_graf5, col_graf6 = st.columns(2) # Espaços para novos gráficos

with col_graf1: # Gráfico 1: Vagas por Localização
    st.markdown("##### 📍 Vagas por Localização")
    contagem_localizacao = df_filtrado['localizacao'].value_counts()
    if not contagem_localizacao.empty:
        fig_loc, ax_loc = plt.subplots(figsize=(10, 6))
        sns.barplot(x=contagem_localizacao.head(10).index, y=contagem_localizacao.head(10).values, palette='magma', ax=ax_loc)
        ax_loc.set_title('Top 10 Localizações com Vagas')
        ax_loc.set_xlabel('Localização')
        ax_loc.set_ylabel('Número de Vagas')
        ax_loc.set_xticklabels(contagem_localizacao.head(10).index, rotation=45, ha='right')
        plt.tight_layout()
        st.pyplot(fig_loc)
        plt.close(fig_loc)
    else:
        st.info("Nenhum dado de localização para exibir com os filtros atuais.")


with col_graf2: # Gráfico 2: Top 10 Tecnologias Mais Procuradas
    st.markdown("##### 💻 Tecnologias Mais Procuradas")
    todas_tecnologias_filtradas = []
    for techs_list in df_filtrado['tecnologias_encontradas_list']:
        todas_tecnologias_filtradas.extend(techs_list)
    
    contagem_tecnologias = Counter(todas_tecnologias_filtradas)
    
    if contagem_tecnologias:
        df_tecnologias = pd.DataFrame(contagem_tecnologias.most_common(10), columns=['Tecnologia', 'Número de Vagas'])
        fig_tech, ax_tech = plt.subplots(figsize=(12, 7))
        sns.barplot(x='Tecnologia', y='Número de Vagas', data=df_tecnologias, palette='viridis', ax=ax_tech)
        ax_tech.set_title('Top 10 Tecnologias Filtradas')
        ax_tech.set_xlabel('Tecnologia')
        ax_tech.set_ylabel('Número de Vagas')
        ax_tech.set_xticklabels(df_tecnologias['Tecnologia'], rotation=45, ha='right')
        plt.tight_layout()
        st.pyplot(fig_tech)
        plt.close(fig_tech)
    else:
        st.info("Nenhum dado de tecnologia para exibir com os filtros atuais.")


with col_graf3: # Gráfico 3: Níveis de Experiência
    st.markdown("##### 🎓 Vagas por Nível de Experiência")
    contagem_nivel = df_filtrado['nivel_experiencia'].value_counts()
    ordem_niveis = ['Estágio', 'Júnior', 'Pleno', 'Sênior', 'Não Especificado']
    contagem_nivel = contagem_nivel.reindex(ordem_niveis, fill_value=0)
    
    if not contagem_nivel.empty and contagem_nivel.sum() > 0:
        fig_nivel, ax_nivel = plt.subplots(figsize=(8, 5))
        total_niveis = contagem_nivel.sum()
        df_nivel_percent = pd.DataFrame({
            'Nível': contagem_nivel.index,
            'Número de Vagas': contagem_nivel.values,
            'Percentual': (contagem_nivel.values / total_niveis) * 100
        })
        
        sns.barplot(x='Nível', y='Número de Vagas', data=df_nivel_percent, palette='rocket', order=ordem_niveis, ax=ax_nivel)
        
        for p in ax_nivel.patches:
            height = p.get_height()
            if height > 0:
                ax_nivel.annotate(f'{height/total_niveis:.1%}', 
                                 (p.get_x() + p.get_width() / 2., height), 
                                 ha='center', va='center', 
                                 xytext=(0, 9), 
                                 textcoords='offset points',
                                 color='#e6edf3') # Cor da porcentagem
        
        ax_nivel.set_title('Vagas por Nível de Experiência (Filtrado)')
        ax_nivel.set_xlabel('Nível de Experiência')
        ax_nivel.set_ylabel('Número de Vagas')
        plt.tight_layout()
        st.pyplot(fig_nivel)
        plt.close(fig_nivel)
    else:
        st.info("Nenhum dado de nível de experiência para exibir com os filtros atuais.")


with col_graf4: # Gráfico 4: Modalidades de Trabalho
    st.markdown("##### 🏡 Vagas por Modalidade de Trabalho")
    contagem_modalidade = df_filtrado['modalidade_trabalho'].value_counts()
    ordem_modalidades = ['Remota', 'Híbrida', 'Presencial', 'Não Especificada']
    contagem_modalidade = contagem_modalidade.reindex(ordem_modalidades, fill_value=0)

    if not contagem_modalidade.empty and contagem_modalidade.sum() > 0:
        fig_modalidade, ax_modalidade = plt.subplots(figsize=(8, 5))
        labels = contagem_modalidade.index
        sizes = contagem_modalidade.values
        total_modalidades = contagem_modalidade.sum()

        valid_sizes = sizes[sizes > 0]
        valid_labels = [label for i, label in enumerate(labels) if sizes[i] > 0]

        if valid_sizes.size > 0:
            colors = sns.color_palette('viridis', len(valid_labels)) 
            wedges, texts, autotexts = ax_modalidade.pie(valid_sizes, labels=valid_labels, autopct='%1.1f%%', startangle=90, colors=colors,
                                                         pctdistance=0.85, wedgeprops=dict(width=0.4))
            
            for autotext in autotexts:
                autotext.set_color('white')
            for text in texts:
                text.set_color('white')

            ax_modalidade.axis('equal')
            ax_modalidade.set_title('Proporção de Vagas por Modalidade (Filtrado)')
            plt.tight_layout()
            st.pyplot(fig_modalidade)
            plt.close(fig_modalidade)
        else:
            st.info("Nenhum dado de modalidade para exibir com os filtros atuais.")
    else:
        st.info("Nenhum dado de modalidade para exibir com os filtros atuais.")

# ### NOVO GRÁFICO: Nuvem de Palavras (Word Cloud) para Tecnologias!
# Este já estava no seu código, mas mantido e agora no col_graf5.
with col_graf5:
    st.markdown("##### ☁️ Nuvem de Palavras: Tecnologias Mais Comuns")
    # Juntar todas as tecnologias em uma única string
    texto_tecnologias = ' '.join(
        [tech for sublist in df_filtrado['tecnologias_encontradas_list'] for tech in sublist if tech.strip() and tech.strip() != 'Nenhuma tecnologia chave encontrada']
    )

    if texto_tecnologias.strip():
        try:
            wordcloud = WordCloud(width=800, height=400, background_color='#0d1117', colormap='cividis', # ### MELHORIA: Nova colormap para WC
                                  max_words=100, contour_color='#00aaff',
                                  collocations=False
                                  ).generate(texto_tecnologias)
            
            fig_wc, ax_wc = plt.subplots(figsize=(10, 5))
            ax_wc.imshow(wordcloud, interpolation='bilinear')
            ax_wc.axis('off')
            ax_wc.set_title('Frequência de Tecnologias')
            plt.tight_layout()
            st.pyplot(fig_wc)
            plt.close(fig_wc)
        except Exception as e:
            st.error(f"Erro ao gerar a Nuvem de Palavras: {e}")
            st.info("Pode ser necessário instalar a biblioteca 'wordcloud': `pip install wordcloud`")
    else:
        st.info("Nenhum dado de tecnologia suficiente para gerar a Nuvem de Palavras com os filtros atuais.")


# ### NOVO GRÁFICO: Tendência de Vagas ao Longo do Tempo (Plotly Express)
with col_graf6:
    st.markdown("##### ⏳ Tendência de Vagas ao Longo do Tempo")
    # Apenas tenta gerar se a coluna data_coleta existir e tiver dados válidos
    if 'data_coleta' in df_filtrado.columns and not df_filtrado['data_coleta'].empty:
        # Agrupar por data e contar as vagas
        df_tendencia = df_filtrado.groupby(df_filtrado['data_coleta'].dt.date).size().reset_index(name='contagem_vagas')
        df_tendencia.columns = ['Data da Coleta', 'Número de Vagas']
        
        # Preencher lacunas de datas para um gráfico de linha contínuo (opcional, mas bom para visualização)
        if not df_tendencia.empty:
            data_minima = df_tendencia['Data da Coleta'].min()
            data_maxima = df_tendencia['Data da Coleta'].max()
            todas_datas = pd.date_range(start=data_minima, end=data_maxima, freq='D')
            df_todas_datas = pd.DataFrame({'Data da Coleta': todas_datas})
            df_todas_datas['Data da Coleta'] = df_todas_datas['Data da Coleta'].dt.date # Para casamento com o groupby
            df_tendencia_completo = pd.merge(df_todas_datas, df_tendencia, on='Data da Coleta', how='left').fillna(0)
            df_tendencia_completo['Número de Vagas'] = df_tendencia_completo['Número de Vagas'].astype(int)
        else:
            df_tendencia_completo = pd.DataFrame(columns=['Data da Coleta', 'Número de Vagas'])

        if not df_tendencia_completo.empty and len(df_tendencia_completo) > 1: # Precisa de pelo menos 2 pontos para uma linha
            fig_tendencia = px.line(df_tendencia_completo, x='Data da Coleta', y='Número de Vagas', 
                                    title='Vagas Coletadas por Dia (Filtradas)',
                                    labels={'Data da Coleta': 'Data', 'Número de Vagas': 'Total de Vagas'},
                                    template='plotly_dark', # Tema escuro
                                    color_discrete_sequence=px.colors.qualitative.Plotly # Paleta de cores Plotly
                                   )
            fig_tendencia.update_traces(mode='lines+markers', marker_size=8, line=dict(width=3)) # Linhas mais grossas, marcadores
            fig_tendencia.update_layout(
                hovermode="x unified", # Melhor experiência de hover
                xaxis_title="Data da Coleta",
                yaxis_title="Número de Vagas",
                font_color="#e6edf3", # Cor do texto
                title_font_color="#00aaff", # Cor do título
                plot_bgcolor="#161b22", # Fundo do gráfico
                paper_bgcolor="#0d1117", # Fundo geral
                xaxis=dict(showgrid=True, gridcolor='#30363d'), # Grade do eixo X
                yaxis=dict(showgrid=True, gridcolor='#30363d')  # Grade do eixo Y
            )
            
            st.plotly_chart(fig_tendencia, use_container_width=True)
        else:
            st.info("Dados insuficientes para gerar o gráfico de tendência. É necessário ter mais de uma data de coleta para criar uma tendência.")
    else:
        st.info("Coluna 'data_coleta' não disponível ou vazia para gerar o gráfico de tendência.")


# ### NOVO GRÁFICO: Heatmap de Correlação entre Tecnologias e Localização/Nível
# Isso é mais complexo, vamos colocá-lo abaixo dos 2x2 gráficos por enquanto.
st.markdown("---")
st.subheader("🔥 Heatmap de Habilidades vs. Contexto")

with st.expander("Clique para ver o Heatmap de Tecnologias por Localização", expanded=False): # ### MELHORIA: Expander para organizar
    st.markdown("##### 🗺️ Frequência de Tecnologias por Localização (Top 10)")
    
    # Apenas processa se houver dados e tecnologias
    if not df_filtrado.empty and 'tecnologias_encontradas_list' in df_filtrado.columns and not df_filtrado['tecnologias_encontradas_list'].apply(lambda x: len(x) > 0).sum() == 0:
        
        # Preparar dados para o heatmap
        # Primeiro, obter as top N tecnologias
        todas_tecnologias_heatmap = []
        for techs_list in df_filtrado['tecnologias_encontradas_list']:
            todas_tecnologias_heatmap.extend(techs_list)
        contagem_tecnologias_heatmap = Counter(todas_tecnologias_heatmap)
        top_tecnologias = [tech for tech, _ in contagem_tecnologias_heatmap.most_common(10)] # Top 10 tecnologias

        # Primeiro, obter as top N localizações (excluindo "Não Especificado" se desejar)
        localizacoes_heatmap = df_filtrado[df_filtrado['localizacao'] != 'Não Especificado']['localizacao'].value_counts().head(10).index.tolist()
        
        if top_tecnologias and localizacoes_heatmap:
            # Criar uma matriz de frequência de tecnologias por localização
            heatmap_data = pd.DataFrame(0, index=top_tecnologias, columns=localizacoes_heatmap)
            
            for index, row in df_filtrado.iterrows():
                loc = row['localizacao']
                if loc in localizacoes_heatmap: # Apenas para top localizações
                    for tech in row['tecnologias_encontradas_list']:
                        if tech in top_tecnologias: # Apenas para top tecnologias
                            heatmap_data.loc[tech, loc] += 1
            
            if not heatmap_data.empty:
                # Plotar o heatmap
                fig_heatmap, ax_heatmap = plt.subplots(figsize=(14, 8))
                sns.heatmap(heatmap_data, annot=True, fmt="d", cmap="YlGnBu", linewidths=.5, linecolor="#30363d", ax=ax_heatmap) # ### MELHORIA: Cores e bordas do heatmap
                ax_heatmap.set_title('Frequência de Tecnologias por Localização')
                ax_heatmap.set_xlabel('Localização')
                ax_heatmap.set_ylabel('Tecnologia')
                plt.xticks(rotation=45, ha='right')
                plt.tight_layout()
                st.pyplot(fig_heatmap)
                plt.close(fig_heatmap)
            else:
                st.info("Nenhum dado para gerar o heatmap de tecnologias por localização com os filtros atuais.")
        else:
            st.info("Dados insuficientes (top tecnologias ou localizações) para gerar o heatmap.")
    else:
        st.info("Nenhum dado de tecnologia ou localização para gerar o heatmap com os filtros atuais.")


st.markdown("---")

# --- Tabela de Vagas (Agora REATIVA e com Paginação/Limite) ---
st.subheader("📚 Detalhes das Vagas Filtradas")

num_linhas_para_exibir = st.slider("Número de Vagas para Exibir na Tabela:", 10, min(200, len(df_filtrado)), 50)

# ### MELHORIA: Colunas selecionadas para uma tabela mais limpa e útil
st.dataframe(df_filtrado[[
    'titulo', 
    'empresa', 
    'localizacao', 
    'nivel_experiencia', 
    'modalidade_trabalho', 
    'tecnologias_encontradas', 
    'data_coleta', # ### NOVO: Exibir data da coleta na tabela
    'link'
]].head(num_linhas_para_exibir), 
use_container_width=True, # ### MELHORIA: Usa a largura total da coluna
column_config={
    "link": st.column_config.LinkColumn("Link da Vaga", help="Clique para abrir a vaga no Infojobs"), # ### MELHORIA: Link clicável
    "data_coleta": st.column_config.DatetimeColumn("Data da Coleta", format="DD/MM/YYYY HH:mm") # ### MELHORIA: Formato de data/hora
}
)
st.markdown(f"Exibindo as primeiras **{min(num_linhas_para_exibir, len(df_filtrado))}** vagas de um total de **{len(df_filtrado)}** vagas filtradas.")
st.markdown("Para ver todas as vagas, o arquivo Excel completo está disponível na pasta `data/`.")

st.markdown("---")
# ### MELHORIA: Rodapé com informações de atualização mais visíveis
col_footer1, col_footer2 = st.columns([3, 1])
with col_footer1:
    timestamp_modificacao = os.path.getmtime(arquivo_processado)
    data_modificacao = datetime.fromtimestamp(timestamp_modificacao).strftime('%d/%m/%Y %H:%M:%S')
    st.info(f"**Última atualização dos dados:** {data_modificacao} (Após rodar `executar_fluxo.bat`)")
with col_footer2:
    st.markdown("[Conheça mais sobre o TalentPulse AI](https://github.com/seu-usuario/TalentPulseAI)") # ### NOVO: Link para o seu GitHub/projeto
    st.markdown("Desenvolvido com ❤️ e Python")