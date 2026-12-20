# TalentPulse AI: Análise Dinâmica de Vagas de Desenvolvedor Software 🚀

![Captura do dashboard do TalentPulse AI com 225 vagas coletadas das APIs públicas em 20/12/2026, filtros e gráficos de localização e tecnologias.](docs/captura-interface.png)

Captura real da interface, gerada localmente em 20/12/2026 a partir do código deste repositório.


## Visão Geral do Projeto

O **TalentPulse AI** é um projeto de análise de dados que automatiza a coleta, o processamento e a visualização de vagas de emprego para desenvolvedores de software. A coleta usa **APIs públicas de empregos** (Arbeitnow, AI Dev Jobs e Adzuna) e, como fallback, web scraping no Infojobs. Desenvolvido com **Python**, ele fornece insights valiosos sobre as tendências do mercado de trabalho, tecnologias mais demandadas, níveis de experiência e modalidades de contratação.

O dashboard interativo, construído com Streamlit, permite que recrutadores, desenvolvedores e entusiastas de dados explorem o cenário atual de vagas de forma dinâmica e intuitiva.

## ✨ Funcionalidades Principais

* **Coleta Automatizada de Dados:** APIs públicas de empregos (Arbeitnow e AI Dev Jobs sem chave; Adzuna com chave gratuita) como fonte principal, com web scraping no Infojobs como fallback — paginação (até 3 páginas por padrão), respeito ao `robots.txt`, User-Agent identificado e pausas aleatórias entre requisições. Ver `docs/fontes-de-dados.md`.
* **Processamento Inteligente:** Extrai e padroniza dados essenciais como nível de experiência, modalidade de trabalho, tecnologias-chave e localização. Antes de salvar, **desidentifica dados pessoais** dos resumos (LGPD — Presidio quando disponível, fallback por regex) e aplica a política de retenção. Ver `docs/privacidade-lgpd.md`.
* **Agendamento (Airflow):** DAG diária (`dags/talentpulse_pipeline.py`, 06:00) com `docker-compose.yml` para rodar localmente. Ver `docs/agendamento-airflow.md`.
* **Docker:** `Dockerfile` multi-stage (base Python slim, usuário não-root) para rodar o dashboard ou o pipeline em container — sem Chrome na imagem (a coleta roda em modo API; ver a seção Docker abaixo).
* **Métricas (Prometheus):** `metricas.py` emite `data/metrics.prom` no formato do Prometheus a cada run (vagas por fonte/nível/modalidade, status, duração) — batch, sem servidor `/metrics`. Ver `docs/metricas.md`.
* **Analytics e uptime:** carregador `js/analytics.js` (Plausible/Umami auto-hospedado, desligado por padrão) e monitoramento com Uptime Kuma documentados em `docs/analytics.md` — nada é medido hoje.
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
             — coleta → processamento → análise → metricas
             (ver docs/metricas.md)
             — executar_fluxo.bat/.sh continuam para uso manual.
Métricas: metricas.py --resumo → data/metrics.prom (formato Prometheus)
```

| Arquivo | Papel |
|---|---|
| `config.py` | Caminhos, URL de coleta, limites e delays — sobrescritos por variáveis de ambiente ou `.env`. |
| `fontes_api.py` | Clientes das APIs de empregos (Arbeitnow, AI Dev Jobs, Adzuna) — fonte principal da coleta. |
| `coleta_dados.py` | Selenium + BeautifulSoup: coleta os cards, visita as páginas de detalhes e salva o Excel bruto. É o fallback quando as APIs não devolvem vagas. |
| `privacidade.py` | Desidentificação de dados pessoais (Presidio ou regex) + retenção/exclusão (LGPD). |
| `processamento_dados.py` | Remove duplicatas, normaliza textos, extrai tecnologias, nível e modalidade; desidentifica e aplica retenção antes de salvar. |
| `analise_dados.py` | Contagens e 4 gráficos PNG em `data/` (`--show` exibe na tela) + `data/resumo_graficos.txt` (alternativa em texto com total, percentuais e o PNG de cada seção). |
| `metricas.py` | Métricas do último run em `data/metrics.prom` (formato Prometheus) — sem servidor `/metrics`, o pipeline é batch. |
| `dags/talentpulse_pipeline.py` | DAG do Airflow: coleta → processamento → análise → metricas, diária às 06:00. |
| `docker-compose.yml` | Airflow local (Postgres + webserver + scheduler). |
| `Dockerfile` / `.dockerignore` | Imagem do dashboard + pipeline (multi-stage, Python slim, usuário não-root `talentpulse`, sem segredos na imagem). |
| `js/analytics.js` | Carregador de analytics (Plausible/Umami) com flag — desligado por padrão, inerte sem configuração válida. |
| `dashboard_app.py` | Dashboard Streamlit com filtros, métricas, gráficos e tabela de vagas. |
| `executar_fluxo.bat` / `executar_fluxo.sh` | Roda coleta → processamento → análise → métricas em sequência, parando no primeiro erro (métricas é não-fatal). |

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

## 🐳 Docker

A imagem roda o dashboard (padrão) ou o pipeline, sem precisar
instalar as dependências na máquina — só o Docker. Não é necessário
Docker para usar o projeto (a seção anterior continua valendo).

```bash
# Build (multi-stage: builder com as dependências + runtime slim)
docker build -t talentpulse-ai .

# Dashboard em http://localhost:8501
# (monte o data/ local: sem o Excel processado, o dashboard abre mas
# mostra o erro de arquivo não encontrado — gere os dados antes)
docker run --rm -p 8501:8501 -v "$PWD/data:/app/data" talentpulse-ai

# Pipeline completo no container (coleta → processamento → análise)
docker run --rm -v "$PWD/data:/app/data" talentpulse-ai \
  sh -c "python coleta_dados.py && python processamento_dados.py && python analise_dados.py"

# Com variáveis de ambiente (a chave da Adzuna, por exemplo)
docker run --rm -p 8501:8501 --env-file .env -v "$PWD/data:/app/data" talentpulse-ai
```

* **Segurança:** base `python:3.11.13-slim-bookworm` fixada por tag e
  digest, usuário não-root `talentpulse` (uid 10001), sem segredos na
  imagem (`.env` e `data/` estão no `.dockerignore` — as chaves entram
  por `--env-file` em runtime). `HEALTHCHECK` no endpoint
  `/_stcore/health` do Streamlit.
* **Limitação — sem Chrome na imagem:** o fallback de scraping
  (Selenium) precisa de Chrome, que não está instalado (a imagem
  ficaria muito maior). Dentro do container, a coleta roda em modo
  API (o padrão); se as APIs não devolverem vagas, o scraper falha
  sem Chrome em vez de coletar. Para coletar via Infojobs, rode
  `coleta_dados.py` fora do container. Ver o cabeçalho do
  `Dockerfile` e `docs/fontes-de-dados.md`.

## 🤝 Contribuições

Contribuições são bem-vindas! Leia o [CONTRIBUTING.md](CONTRIBUTING.md)
antes de abrir uma *issue* ou enviar um *pull request* — ele cobre as
regras de coleta educada (`robots.txt`, delays), privacidade (LGPD),
acessibilidade dos gráficos e o fluxo de PR. O histórico de mudanças
está no [CHANGELOG.md](CHANGELOG.md).

## 🗺️ Próximos passos / Roadmap

- Novas fontes de vagas com coleta educada (robots.txt + delays) e deduplicação.
- Painel com filtros por senioridade/região e exportação do relatório.
- Alertas de novas vagas por e-mail (opt-in, LGPD).

- **Canary token (A49):** tripwire de detecção — https://canarytokens.com/static/images/jw9knr94xk78b9qb63hmo2mus/contact.php — se alguém acessar essa URL, um alerta vai para o e-mail de monitoramento do mantenedor.

## 📄 Licença

Este projeto está licenciado sob a Licença MIT. Veja o arquivo [LICENSE](LICENSE) para mais detalhes.

---
Desenvolvido com ❤️ por **Manoel Victor Duarte**
* **LinkedIn:** https://www.linkedin.com/in/manoelvictorduarte/
* **GitHub:** https://github.com/ManoelVictorD

<!-- Branch protection só-status-checks ativada em 2026-12-06 (decisão 6, camadas adicionais de segurança). -->


Matriz de camadas de testes (baseline A65): [docs/MATRIZ-TESTES.md](docs/MATRIZ-TESTES.md).

## Como usar

```bash
python3 -m pip install -r requirements.txt  # quando houver
```

Testes: rode a suíte do repositório antes de qualquer mudança (comando no `package.json`/CI). Contribuição: veja `CONTRIBUTING.md`.
