# Arquitetura — TalentPulse AI

**Data:** 2026-12-05
**Estado:** descreve o código como ele está hoje (P1, 2026-12-05 —
APIs de empregos, Presidio/LGPD, Airflow, a11y). Nada aqui é
aspiracional: se um comportamento não está no código, ele não está
neste documento.

## 1. Casos de uso e restrições

### Casos de uso

| # | Caso de uso | Quem | O que acontece |
|---|---|---|---|
| CU1 | Coletar vagas de Desenvolvedor Software | Operador do projeto | `coleta_dados.py` tenta primeiro as APIs (`fontes_api.py`); se nenhuma devolver vagas, abre o Infojobs com Selenium, percorre até 3 páginas de resultados e salva `data/vagas_infojobs_brutas.xlsx` |
| CU2 | Extrair tecnologias, nível e modalidade | Pipeline (automático) | `processamento_dados.py` lê o Excel bruto, normaliza os resumos, extrai tecnologias por casamento de palavra isolada, classifica nível e modalidade, desidentifica os resumos (LGPD) e aplica a retenção, e salva `data/vagas_infojobs_processadas.xlsx` |
| CU3 | Gerar gráficos estáticos | Operador do projeto | `analise_dados.py` calcula contagens e salva 4 PNGs em `data/` + `data/resumo_graficos.txt` (alternativa em texto) |
| CU4 | Explorar os dados no dashboard | Qualquer pessoa com o Excel processado | `streamlit run dashboard_app.py` abre o painel interativo com filtros, métricas, gráficos e tabela |
| CU5 | Rodar o fluxo completo | Operador do projeto | `executar_fluxo.sh` (macOS/Linux) ou `executar_fluxo.bat` (Windows) roda coleta → processamento → análise em sequência, parando no primeiro erro |
| CU6 | Agendar a coleta diária | Airflow | A DAG `talentpulse_pipeline` roda coleta → processamento → análise 1x/dia às 06:00 (America/Sao_Paulo) — ver `docs/agendamento-airflow.md` |
| CU7 | Desidentificar dados pessoais | Pipeline (automático) | `privacidade.py` substitui e-mail, telefone, CPF (e nomes, com Presidio) por marcadores antes de salvar o dataset processado — ver `docs/privacidade-lgpd.md` |

### Restrições

- **APIs primeiro, scraping como fallback:** as vagas vêm de APIs
  públicas de empregos (Arbeitnow e AI Dev Jobs sem chave; Adzuna com
  chave gratuita — ver `docs/fontes-de-dados.md`). O scraping do
  Infojobs (Selenium + Chrome) só roda quando as APIs não devolvem
  nada. Os seletores (`js_rowCard`, classes de título/empresa/
  localização/descrição) são a estrutura real do site — se o site
  mudar o layout, a coleta degrada (ver §4, "modos de falha"). O bug
  dos seletores `{"class_": ...}` (o bs4 só reconhece `"class"` no
  dicionário de `attrs`) foi corrigido em P1 — a coleta real
  encontrava 0 cards antes disso.
- **Conformidade com robots.txt:** antes de acessar qualquer URL, o coletor
  consulta o `robots.txt` do Infojobs (`urllib.robotparser`). O arquivo
  proíbe `/detailvacancy.aspx` (página de detalhes legada); URLs bloqueadas
  geram o marcador `Resumo não disponível (robots.txt).` em vez de visita.
  Se o `robots.txt` não puder ser baixado, o coletor registra um aviso e
  prossegue (comportamento padrão quando o arquivo está indisponível).
- **Volume limitado por desenho:** no máximo 3 páginas de resultados por
  padrão (`TALENTPULSE_MAX_PAGINAS`, ~60 vagas), com pausas aleatórias
  entre requisições (2–5 s). Não é um crawler de larga escala.
- **Execução local, um usuário:** o dashboard é um app Streamlit local; não
  há autenticação, multiusuário ou backend. Os dados vivem em arquivos
  Excel na pasta `data/` (ignorada pelo Git).
- **Credenciais:** só a Adzuna exige chave (`app_id` + `app_key`,
  gratuitas, via `.env` — sem elas a fonte é pulada, nunca é erro).
  Não há login, token ou senha no projeto. As demais variáveis de
  ambiente são parâmetros operacionais — ver `.env.example`.
- **Python 3.11+ / 12 dependências diretas pinadas** (`requirements.txt`,
  pins idênticos aos do `requirements.lock` que o CI testa e o Docker
  embarca): Selenium, Streamlit, pandas, BeautifulSoup, matplotlib,
  seaborn, plotly, wordcloud, openpyxl, numpy, python-dotenv, requests
  (+ Pillow/urllib3 pinados como transitivas).
  O Presidio é opcional (ver `docs/privacidade-lgpd.md`).
- **Agendamento:** DAG diária do Airflow (06:00, America/Sao_Paulo);
  `executar_fluxo.*` continua para uso manual. Ver
  `docs/agendamento-airflow.md`.

## 2. Visão geral (high-level design)

```
APIs de empregos (Arbeitnow, AI Dev Jobs, Adzuna)
        │  JSON estruturado, sem navegador (Adzuna: chave gratuita)
        ▼
fontes_api.py ──► data/vagas_infojobs_brutas.xlsx ◄── coleta_dados.py
                        │  título, empresa, localização, link,    (fallback:
                        │  resumo, data_coleta, fonte               Infojobs via
                        ▼                                            Chrome/Selenium,
processamento_dados.py ──► data/vagas_infojobs_processadas.xlsx      respeita robots.txt)
                        │  + tecnologias_encontradas,
                        │    nivel_experiencia, modalidade_trabalho
                        │  (resumos desidentificados — LGPD)
                        ▼
        ┌───────────────┴───────────────┐
        ▼                               ▼
analise_dados.py                dashboard_app.py
4 PNGs em data/                 Streamlit (filtros, métricas,
+ resumo_graficos.txt            gráficos, tabela, nuvem de palavras)
```

Princípios que o desenho segue:

- **Pipeline em arquivos, não em memória compartilhada:** cada etapa lê um
  arquivo e escreve o próximo. Qualquer etapa pode ser re-executada
  isoladamente (ex.: reprocessar o Excel bruto sem coletar de novo).
- **Falha explícita, nunca silenciosa:** arquivos ausentes ou com colunas
  erradas geram erro com mensagem clara (qual coluna falta, qual arquivo
  executar primeiro); a coleta sempre salva um arquivo válido, mesmo vazio
  e com as colunas definidas.
- **Funções puras onde importa:** a extração de tecnologias, nível e
  modalidade é feita por funções puras e pré-compiladas
  (`processamento_dados.py`), testáveis sem navegador — é onde vive a
  maior parte da suíte (`tests/`, 66 testes passando + 1 pulado
  — o caminho Presidio, que exige modelo spaCy).
- **Configuração centralizada:** `config.py` é a única fonte de caminhos e
  parâmetros; todos os scripts importam dele. Nada de caminhos relativos
  espalhados pelo código.

## 3. Componentes principais

### `config.py` — configuração central

- Caminhos resolvidos a partir de `Path(__file__).parent`, nunca do
  diretório de execução: `BASE_DIR`, `DATA_DIR`,
  `ARQUIVO_BRUTO` (`data/vagas_infojobs_brutas.xlsx`),
  `ARQUIVO_PROCESSADO` (`data/vagas_infojobs_processadas.xlsx`).
- Parâmetros com padrão sensato e sobrescrita por variável de ambiente
  (ou `.env`, via `python-dotenv`): `INFOJOBS_URL_BASE`,
  `INFOJOBS_ROBOTS_URL`, `MAX_PAGINAS` (3), `HEADLESS` (true),
  `DELAY_DETALHE_MIN/MAX` (3–5 s), `DELAY_LISTA_MIN/MAX` (2–4 s),
  `USER_AGENT` (`talent-pulse-ai/1.0 ...`), `TALENTPULSE_LOG_LEVEL`.
- Valores numéricos inválidos no ambiente não derrubam o import:
  `_env_int`/`_env_float` registram `logger.warning` e usam o padrão.
- Listas de colunas obrigatórias: `COLUNAS_BRUTAS`,
  `COLUNAS_OBRIGATORIAS_PROCESSAMENTO` (5), `COLUNAS_OBRIGATORIAS_ANALISE` (8).
- `setup_logging()` configura um formato único de log para todos os scripts.

### `coleta_dados.py` — coleta (Selenium + robots.txt)

- `verificar_robots()`: lê o `robots.txt` uma vez por execução e devolve
  um `RobotFileParser`; cada URL (lista e detalhe) é checada com
  `can_fetch("*", url)` antes do acesso.
- `criar_driver()`: Chrome headless (`--headless=new` por padrão),
  User-Agent identificado, janela 1920×1080; sandbox ligado, exceto
  como root ou com `TALENTPULSE_CHROME_NO_SANDBOX=true`. O driver é
  pinado via `TALENTPULSE_CHROMEDRIVER_PATH` ou resolvido pelo
  Selenium Manager **offline** (sem download em runtime).
- `coletar()`: loop de paginação seguindo o link "Próxima" (`rel="next"` e
  fallbacks por XPath), limitado por `MAX_PAGINAS`. Aguarda os cards com
  `WebDriverWait` (até 20 s por `js_rowCard`); se expirar, tenta fechar o
  popup de confirmação **uma vez** e espera de novo; se ainda assim não
  carregar, interrompe com aviso.
- `extrair_card()`: título, empresa, localização e link de cada card, com
  fallbacks (qualquer `<a href>`, qualquer `<h2>`) e `urljoin` para
  resolver links relativos. Localização é reduzida à cidade (antes da
  primeira vírgula); `N/A - Distância relativa` quando só há distância.
- `extrair_resumo()`: visita a página de detalhes (se o robots permitir),
  tenta 4 seletores de descrição em ordem de preferência e volta à lista
  com `driver.back()` **somente se a navegação de fato aconteceu**
  (flag `navegou`) — se `driver.get()` falhar, não há `back()` e as
  páginas restantes não se perdem.
- `main()`: tenta as APIs primeiro (`fontes_api.coletar_vagas_api()`);
  só abre o Selenium quando as APIs não devolvem nada. Sempre salva o
  Excel bruto com as colunas definidas, mesmo sem nenhuma vaga; retorna
  1 quando nada foi coletado.
- **Corrigido em P1 (ver `AUDIT-FIX-REPORT.md` §8):** os seletores
  usavam `{"class_": ...}` no dicionário de `attrs` do BeautifulSoup,
  mas o bs4 só reconhece `"class"` nessa posição — os seletores de
  cards, empresa, localização e descrição nunca casavam e a coleta
  real encontrava 0 cards. Agora usam `{"class": ...}`.

### `fontes_api.py` — clientes das APIs de empregos

- `coletar_arbeitnow()` (sem chave, 300/página, filtro de relevância
  por palavra-chave no cliente — a API não tem busca), `coletar_aidevjobs()`
  (sem chave, leitura pública, `q=developer`) e `coletar_adzuna()`
  (chave gratuita; sem chaves, pulada com aviso).
- `_limpar_html()`: desfaz o escape HTML **antes** de extrair o texto
  (a Arbeitnow devolve HTML escapado; sem isso, atributos como
  `data-ccp-props` sobrevivem como texto).
- Sessão `requests` com retentativas (3x, backoff) e User-Agent curto
  (`talent-pulse-ai/1.0`) — o UA completo de `config.py` é rejeitado
  pelo proxy de egresso desta VM. Ver `docs/fontes-de-dados.md`.
- `coletar_vagas_api()`: mescla as fontes habilitadas e remove
  duplicatas por `link`. Uma fonte que falha não derruba as outras.
- `main()`: coleta só das APIs e salva o bruto (mesmo arquivo do scraper).

### `privacidade.py` — desidentificação (LGPD) e retenção

- `desidentificar_texto()` / `desidentificar_dataframe()`: Presidio
  quando disponível (e-mail, telefone, CPF com dígito verificador,
  nomes por NER), fallback por regex (e-mail, telefone BR, CPF
  validado). Nomes sem NER não são detectados — limitação documentada.
- `aplicar_retencao()`: descarta linhas com `data_coleta` além do
  prazo (padrão 365 dias no processado). `excluir_vaga_por_link()`:
  atende pedido de exclusão (LGPD, Art. 18).
- Ver `docs/privacidade-lgpd.md`.

### `processamento_dados.py` — extração por palavras-chave

- `PALAVRAS_CHAVE_TECNOLOGIAS`: lista canônica única e ordenada (~100
  termos, de `Python` a `Business Intelligence`), incluindo termos
  comerciais herdados da lista original (`Vendas`, `CRM`, `SEO` etc. —
  manter ou podar é decisão pendente do usuário).
- `MAPEAMENTO_SINONIMOS`: variações que apontam para o termo canônico
  (`ml` → `Machine Learning`, `bi` → `Business Intelligence`,
  `powerbi` → `Power BI`, `k8s` → `Kubernetes`, `git actions` →
  `GitHub Actions`, etc.). Todos os termos da lista também entram no mapa.
- `_compilar_padrao()` / `PADROES_TECNOLOGIAS`: cada termo vira um regex
  pré-compilado uma vez, com lookarounds `(?<!\w)...(?!\w)` em vez de
  `\b` — `\b` falha para termos que começam/terminam com caracteres
  não-alfabéticos (`C#`, `C++`, `.Net`). O lado sem caractere de palavra
  não recebe guarda, então `.Net` casa também dentro de `ASP.NET`.
  **Não há fallback de substring**: o antigo `termo in texto` gerava
  falsos positivos (`go` em `algoritmo`/`governança`, `ml` em `html`,
  `bi` em `biblioteca`, `ia` em `inteligência`) e foi removido.
- `TECNOLOGIAS_SUBSUMIDAS`: quando um termo específico e o genérico que
  ele contém casam no mesmo texto, só o específico conta — 1 menção =
  1 tecnologia (`Power BI` subsume `Business Intelligence`,
  `GitHub Actions` subsume `GitHub`, `.NET Core` subsume `.Net`,
  `Azure DevOps` subsume `Azure` e `DevOps`, `Google Cloud` subsume
  `Cloud`, `Ruby on Rails` subsume `Ruby`, `Kotlin Multiplatform`
  subsume `Kotlin`).
- `extrair_nivel_experiencia()`: regexes por nível com **prioridade do
  título sobre o resumo** (um resumo dizendo "não precisa ser sênior" não
  marca a vaga como Sênior). `Sr` só conta sem ponto depois
  (`\bsr\b(?!\.)`, para não confundir com "Sr. Silva"); a abreviatura
  `pl` foi removida (confundia com PLR) — "Pleno" só casa pela palavra
  completa. Retorna `Não Especificado` quando nada casa.
- `extrair_modalidade_trabalho()`: Remota (termos de remoto ou localização
  `Todo Brasil`) → Híbrida → Presencial (termos de presencial, ou
  localização real sem termo de modalidade). Localizações `N/A...` são
  tratadas como ausentes → `Não Especificada`.
- `processar()`: valida as colunas obrigatórias, remove duplicatas
  (título + empresa + localização + link), limpa resumos e aplica as três
  extrações; `main()` lê o Excel bruto, desidentifica os resumos e aplica
  a retenção (quando `TALENTPULSE_DESIDENTIFICAR_DADOS=true`, o padrão),
  e salva o processado.

### `analise_dados.py` — gráficos estáticos

- `analisar()`: contagens por localização, tecnologias (top 10),
  nível e modalidade, com log do resumo.
- `gerar_graficos()`: salva 4 PNGs em `data/` (top 10 localizações,
  top 10 tecnologias, nível, modalidade) com paletas ColorBrewer
  (`Set2` para categorias, `Blues` para séries com ordem) e valor
  escrito sobre cada barra; e `data/resumo_graficos.txt`, a alternativa
  em texto dos gráficos. Usa `hue` = mesma variável do
  eixo x com `legend=False` nos `barplot` (o uso de `palette` sem `hue`
  foi descontinuado no seaborn 0.13+). Séries vazias são puladas com
  aviso em log, não com erro.
- `main(argv)`: `--show` exibe as janelas após salvar (o padrão só salva,
  para não bloquear o terminal/CI).

### `dashboard_app.py` — painel Streamlit

- `carregar_dados()` (`@st.cache_data(ttl=3600)`): função **pura** — não
  chama nenhum comando `st.*` dentro; levanta `FileNotFoundError` /
  `ValueError` (arquivo ausente, Excel ilegível, colunas ausentes) e o
  fluxo principal exibe o erro com `st.error` / `st.stop()`.
  `data_coleta` é opcional: sem ela, só o gráfico de tendência é omitido.
  Linhas sem data válida são mantidas (a data só alimenta a tendência).
- Filtros na sidebar: nível, modalidade, localização (excluindo valores
  `N/A...` da lista de seleção) e tecnologias (multiselect, exige todas
  as selecionadas). Filtro vazio mostra aviso e para.
- Métricas: total de vagas filtradas, média de tecnologias por vaga
  (guarda contra lista vazia → `0.0`, em vez de `nan`), vagas com resumo
  completo (conjunto `RESUMOS_INVALIDOS` + `fillna("")` — `NaN` e os
  marcadores de falha não contam) e empresas únicas.
- Gráficos (seaborn/matplotlib, com `hue` + `legend=False`): top 10
  localizações, top 10 tecnologias, nível (com percentuais), modalidade
  (rosca), nuvem de palavras (wordcloud) e tendência por dia (Plotly).
  O gráfico de tendência só é gerado com datas válidas (guarda
  `is_datetime64_any_dtype` + `notna().any()` antes de `.dt`).
  Heatmap de tecnologias por localização (top 10 × top 10) dentro de um
  expander.
- Tabela com slider de quantidade: os limites derivam do tamanho real do
  DataFrame filtrado (`min=1`, `max=max(1, min(200, n))`,
  padrão `min(50, max)`) — com menos de 10 vagas o slider antigo
  quebrava (mínimo > máximo). Link clicável por vaga
  (`st.column_config.LinkColumn`) e rodapé com a data de modificação do
  Excel e o link real do repositório.
- CSS: tema escuro com seletores estáveis (`[data-testid="..."]`); as
  antigas classes `.st-emotion-cache-*` e `.stButton`/`.stSelectbox`/...
  foram migradas.
- **Acessibilidade:** paletas ColorBrewer (`Set2`/`Blues`/`YlGnBu`),
  valor escrito sobre cada barra, e alternativa em texto
  (`texto_alternativo()`) abaixo de cada gráfico — leitores de tela não
  leem gráficos. O heatmap tem os valores escritos nas células
  (`annot=True`) e os 5 maiores valores em texto.
- **Verificação visual (P1, 2026-12-05):** o dashboard foi executado
  com `streamlit run` nesta VM e respondeu HTTP 200 — ver
  `AUDIT-FIX-REPORT.md` (registro P1).

### `dags/talentpulse_pipeline.py` + `docker-compose.yml` — agendamento

- DAG diária (06:00, America/Sao_Paulo): `coleta` → `processamento` →
  `analise`, cada uma rodando o script correspondente, com 1 retentativa
  após 5 minutos. `docker-compose.yml` sobe Postgres + Airflow
  (LocalExecutor, imagem `apache/airflow:2.10.5`). Ver
  `docs/agendamento-airflow.md` — a execução ao vivo ainda não foi
  verificada (Docker ausente nesta VM).

### Scripts de fluxo

- `executar_fluxo.sh` (macOS/Linux, `set -euo pipefail`, executável) e
  `executar_fluxo.bat` (Windows, checagem de `venv` + `errorlevel` após
  cada etapa): criam/usam o `venv`, instalam `requirements.txt` e rodam
  coleta → processamento → análise, parando no primeiro erro.

## 4. Fluxo de dados

1. **Coleta** — `fontes_api.py` e/ou `coleta_dados.py` produzem
   `data/vagas_infojobs_brutas.xlsx` com as colunas `titulo, empresa,
   localizacao, link, resumo, data_coleta, fonte`. Uma linha por vaga;
   `resumo` pode ser um dos marcadores de falha (`Resumo não encontrado.`,
   `Erro ao carregar resumo.`, `Resumo não disponível (robots.txt).`) ou
   `N/A` nos demais campos quando a fonte não traz a informação.
2. **Processamento** — `processamento_dados.py` produz
   `data/vagas_infojobs_processadas.xlsx`: as mesmas colunas mais
   `resumo_limpo`, `tecnologias_encontradas` (nomes canônicos separados
   por vírgula, ou `Nenhuma tecnologia chave encontrada`),
   `nivel_experiencia` e `modalidade_trabalho`. Duplicatas removidas;
   resumos desidentificados; linhas além do prazo de retenção
   descartadas.
3. **Consumo** — `analise_dados.py` e `dashboard_app.py` leem **somente**
   o Excel processado e validam as 8 colunas obrigatórias antes de usar.
   O dashboard nunca escreve dados; o cache (`ttl=3600`) é invalidado
   quando o arquivo muda.
4. **Sem banco de dados, sem API, sem fila:** o Excel é o datastore. Isso
   é deliberado para o volume atual (~60 vagas por coleta) e é o limite
   de escala do projeto (ver §6).

### Modos de falha conhecidos

| Falha | Comportamento |
|---|---|
| Uma API falha (rede/HTTP) | Só aquela fonte perde as vagas; as demais continuam; se todas zerarem, o scraper roda como fallback |
| Infojobs muda o layout | Cards não carregam (`WebDriverWait` expira) → aviso em log e coleta interrompida; arquivo bruto salvo vazio, com colunas |
| robots.txt bloqueia a lista | Coleta aborta antes de abrir o navegador; arquivo bruto salvo vazio |
| robots.txt bloqueia um detalhe | Só aquele resumo vira `Resumo não disponível (robots.txt).` |
| Excel bruto ausente | `processamento_dados.py` retorna 1 com erro claro |
| Excel processado ausente/incompleto | Dashboard mostra `st.error` + `st.stop()`; análise retorna 1 |
| Filtro deixa 0 vagas | Dashboard mostra aviso e para (não quebra) |
| Filtro deixa 1–9 vagas | Slider usa os limites reais; tabela e gráficos funcionam |

## 5. Segurança

- **Nenhum segredo no código:** varredura por padrões de chave/token/senha
  em todo o repositório: zero ocorrências. Nenhum `eval`/`exec`/
  `subprocess`/`os.system`/`pickle`. `.env` é ignorado pelo Git;
  `.env.example` contém só parâmetros operacionais comentados.
- **Robots.txt:** ver §1 — o coletor verifica cada URL antes de acessar.
  O User-Agent se identifica (`talent-pulse-ai/1.0 ...`) e os delays
  evitam sobrecarregar o site.
- **Caminhos de arquivo:** todos os caminhos são constantes em `config.py`;
  nenhum input de usuário chega a um caminho de arquivo (sem path
  traversal). O dashboard só exibe links vindos do dataset processado.
- **Dados raspados e LGPD:** as vagas coletadas são anúncios públicos
  (título, empresa, localização, link, descrição). Descrições de vagas
  podem conter dados pessoais (ex.: nome/e-mail do recrutador no texto do
  anúncio). Desde P1, os resumos são **desidentificados antes de salvar
  o dataset processado** (`privacidade.py` — Presidio quando disponível,
  fallback por regex; ver `docs/privacidade-lgpd.md`), com retenção de
  90 dias (bruto) e 365 dias (processado) e exclusão por link (LGPD,
  Art. 18). Esses dados ficam **somente locais** (`data/`, ignorada pelo
  Git), sem publicação, compartilhamento ou envio a terceiros. Não há
  tratamento de dado pessoal sensível (a LGPD, art. 11, trata dados
  biométricos/saúde/etc. — fora do escopo deste projeto). Ver `SECURITY.md`.
- **Dependências:** 12 dependências diretas pinadas (+2 transitivas); Dependabot semanal e
  varredura com Bandit, Semgrep, CodeQL e Gitleaks no CI
  (`.github/workflows/ci.yml`).

## 6. Escala, trade-offs e o que NÃO fazer

- **Escala atual:** ~60 vagas por coleta via scraper, ~240 via APIs,
  1 operador, execução manual ou agendada. O Excel como datastore é
  adequado aqui — e é o teto: acima de alguns milhares de linhas, ou com
  coletas concorrentes, seria preciso um banco (SQLite/PostgreSQL) e um
  formato colunar.
- **Selenium vs. APIs:** o scraping (Selenium + Chrome) é agora o
  fallback; a fonte principal são as APIs de empregos (JSON estruturado,
  sem navegador). O Selenium continua necessário só para o Infojobs
  (renderização JS + popup). Ver `docs/fontes-de-dados.md`.
- **Streamlit como frontend:** adequado para um painel de análise local
  de um usuário; não é um produto multiusuário (sem auth, sem
  persistência de estado entre sessões, cache em memória). Se o painel
  for publicado, é preciso avaliar autenticação e de onde vêm os dados.
- **Heurística por regex, não NLP/ML:** a extração de tecnologias e nível
  é casamento de palavras + regras de prioridade. É adequada ao volume e
  é explicável/testável (66 testes), mas não classifica casos
  ambíguos ("atuar com seniores", "não precisa ser sênior" no resumo —
  mitigado pela prioridade do título, não eliminado). Classificação por
  modelo seria outro projeto.
- **Paginação fixa em 3:** mais páginas = mais dados e mais tempo/risco de
  bloqueio; o valor é ajustável no `.env` sem tocar no código.
- **Agendamento:** DAG diária do Airflow (06:00); a execução ao vivo
  ainda não foi verificada (Docker ausente nesta VM) — ver
  `docs/agendamento-airflow.md`.
- **Persistência:** o Excel continua sendo o datastore; a migração para
  Scrapy + MongoDB com dedup persistente está documentada em
  `docs/migracao-scrapy-mongodb.md` (não implementada).
