# TalentPulse AI: Análise Dinâmica de Vagas de Desenvolvedor Software 🚀

## Visão Geral do Projeto

O **TalentPulse AI** é um projeto de análise de dados que automatiza a coleta, o processamento e a visualização de vagas de emprego para desenvolvedores de software. A coleta usa **APIs públicas de empregos** (Arbeitnow, AI Dev Jobs e Adzuna) e, como fallback, web scraping no Infojobs. Desenvolvido com **Python**, ele fornece insights valiosos sobre as tendências do mercado de trabalho, tecnologias mais demandadas, níveis de experiência e modalidades de contratação.

O dashboard interativo, construído com Streamlit, permite que recrutadores, desenvolvedores e entusiastas de dados explorem o cenário atual de vagas de forma dinâmica e intuitiva.

## ✨ Funcionalidades Principais

* **Coleta Automatizada de Dados:** APIs públicas de empregos (Arbeitnow e AI Dev Jobs sem chave; Adzuna com chave gratuita) como fonte principal, com web scraping no Infojobs como fallback — paginação (até 3 páginas por padrão), respeito ao `robots.txt`, User-Agent identificado e pausas aleatórias entre requisições. Ver `docs/fontes-de-dados.md`.
* **Processamento Inteligente:** Extrai e padroniza dados essenciais como nível de experiência, modalidade de trabalho, tecnologias-chave e localização. Antes de salvar, **desidentifica dados pessoais** dos resumos (LGPD — Presidio quando disponível, fallback por regex) e aplica a política de retenção. Ver `docs/privacidade-lgpd.md`.
* **Agendamento (Airflow):** DAG diária (`dags/talentpulse_pipeline.py`, 06:00) com `docker-compose.yml` para rodar localmente. Ver `docs/agendamento-airflow.md`.
* **Dashboard Interativo (Streamlit):** gráficos com paletas ColorBrewer (à prova de daltonismo), valores escritos nas barras e **alternativa em texto** abaixo de cada gráfico (acessibilidade).
    * **Métricas Dinâmicas:** Resumo de vagas filtradas, média de tecnologias por vaga, etc.
    * **Gráficos Visuais:**
        * Top 10 Localizações com Vagas
        * Top 10 Tecnologias Mais Procuradas
        * Vagas por Nível de Experiência (com porcentagens)
        * Vagas por Modalidade de Trabalho (gráfico de pizza/donut)
        * **Nuvem de Palavras:** Visualização das tecnologias mais frequentes.
        * **Tendência de Vagas:** Gráfico de linha interativo (Plotly) mostrando a evolução do número de vagas por data.
        * **Heatmap de Tecnologias por Localização:** Identifica correlações entre tecnologias e regiões de demanda.
    * **Filtros Robustos:** Permite filtrar dados por nível de experiência, modalidade, localização e múltiplas tecnologias.
* **Boas Práticas de Desenvolvimento:** Configuração centralizada (`config.py`), variáveis de ambiente (`.env`), logging estruturado, gerenciamento de dependências (`requirements.txt`, só dependências diretas) e versionamento de código (`Git`).

## 🏗️ Arquitetura e Fluxo de Dados

```
APIs de empregos ──▶ fontes_api.py ──▶┐
                                      ▼
Infojobs ──▶ coleta_dados.py (fallback) ──▶ data/vagas_infojobs_brutas.xlsx
                                                        │
                                               processamento_dados.py
                                               (+ desidentificação LGPD)
                                                        │
                                                        ▼
                                           data/vagas_infojobs_processadas.xlsx
                                                ┌────────┴────────┐
                                                ▼                 ▼
                                         analise_dados.py   dashboard_app.py
                                          (PNGs em data/)    (Streamlit)

Agendamento: dags/talentpulse_pipeline.py (Airflow, diário 06:00)
             — executar_fluxo.bat/.sh continuam para uso manual.
```

| Arquivo | Papel |
|---|---|
| `config.py` | Caminhos, URL de coleta, limites e delays — sobrescritos por variáveis de ambiente ou `.env`. |
| `fontes_api.py` | Clientes das APIs de empregos (Arbeitnow, AI Dev Jobs, Adzuna) — fonte principal da coleta. |
| `coleta_dados.py` | Selenium + BeautifulSoup: coleta os cards, visita as páginas de detalhes e salva o Excel bruto. É o fallback quando as APIs não devolvem vagas. |
| `privacidade.py` | Desidentificação de dados pessoais (Presidio ou regex) + retenção/exclusão (LGPD). |
| `processamento_dados.py` | Remove duplicatas, normaliza textos, extrai tecnologias, nível e modalidade; desidentifica e aplica retenção antes de salvar. |
| `analise_dados.py` | Contagens e 4 gráficos PNG em `data/` (`--show` exibe na tela) + `data/resumo_graficos.txt` (alternativa em texto). |
| `dags/talentpulse_pipeline.py` | DAG do Airflow: coleta → processamento → análise, diária às 06:00. |
| `docker-compose.yml` | Airflow local (Postgres + webserver + scheduler). |
| `dashboard_app.py` | Dashboard Streamlit com filtros, métricas, gráficos e tabela de vagas. |
| `executar_fluxo.bat` / `executar_fluxo.sh` | Roda coleta → processamento → análise em sequência, parando no primeiro erro. |

## 🛠️ Tecnologias e Ferramentas Utilizadas

* **Python:** Linguagem de programação principal.
* **Selenium:** Para automação de navegador e web scraping.
* **BeautifulSoup 4:** Para parsing de HTML.
* **Pandas:** Para manipulação e análise de dados.
* **Streamlit:** Para construção do dashboard interativo.
* **Plotly:** Para gráficos interativos e visualização de tendências.
* **Matplotlib & Seaborn:** Para visualizações estáticas complementares.
* **WordCloud:** Para a geração da nuvem de palavras.
* **Webdriver Manager:** Para gerenciamento automático do ChromeDriver.
* **Python Dotenv:** Para configuração por variáveis de ambiente (`.env`).
* **Git & GitHub:** Para controle de versão e hospedagem do projeto.
* **Ambiente Virtual (`venv`):** Para isolamento de dependências.

## 🚀 Como Rodar o Projeto (Passo a Passo)

Siga estas instruções para configurar e executar o TalentPulse AI em sua máquina local:

1.  **Clone o Repositório:**
    ```bash
    git clone https://github.com/ManoelVictorD/talent-pulse-ai.git
    cd talent-pulse-ai
    ```

2.  **Crie e Ative o Ambiente Virtual:**
    ```bash
    python -m venv venv
    # No Windows:
    .\venv\Scripts\activate
    # No macOS/Linux:
    source venv/bin/activate
    ```

3.  **Instale as Dependências:**
    ```bash
    pip install -r requirements.txt
    ```

4.  **(Opcional) Configure o Comportamento da Coleta:**
    ```bash
    cp .env.example .env
    ```
    Edite o `.env` para mudar, por exemplo, o número de páginas coletadas (`TALENTPULSE_MAX_PAGINAS`), rodar o navegador visível (`TALENTPULSE_HEADLESS=false`) ou ajustar os delays entre requisições. Sem o `.env`, os padrões de `config.py` são usados.

5.  **Execute o Fluxo de Coleta e Processamento de Dados:**
    Este passo coleta as vagas do Infojobs e as processa, salvando o arquivo `vagas_infojobs_processadas.xlsx` na pasta `data/`.

    ```bash
    # No Windows:
    .\executar_fluxo.bat
    # No macOS/Linux:
    ./executar_fluxo.sh
    ```
    *Aguarde a conclusão, pois pode levar alguns minutos dependendo da quantidade de vagas e da velocidade da internet.*

6.  **Inicie o Dashboard do Streamlit:**
    ```bash
    streamlit run dashboard_app.py
    ```
    *Após executar, seu navegador abrirá automaticamente o dashboard em `http://localhost:8501`.*

## 🤝 Contribuições

Contribuições são bem-vindas! Se você tiver sugestões, melhorias ou encontrar bugs, sinta-se à vontade para abrir uma *issue* ou enviar um *pull request*.

## 📄 Licença

Este projeto está licenciado sob a Licença MIT. Veja o arquivo [LICENSE](LICENSE) para mais detalhes.

---
Desenvolvido com ❤️ por **Manoel Victor Duarte**
* **LinkedIn:** https://www.linkedin.com/in/manoelvictorduarte/
* **GitHub:** https://github.com/ManoelVictorD
