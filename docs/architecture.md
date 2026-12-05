# Arquitetura — TalentPulse AI

**Data:** 2026-12-05
**Estado:** descreve o código como ele está hoje (commit `dffe0fc` + correções
não commitadas da auditoria 2026-12-05). Nada aqui é aspiracional: se um
comportamento não está no código, ele não está neste documento.

## 1. Casos de uso e restrições

### Casos de uso

| # | Caso de uso | Quem | O que acontece |
|---|---|---|---|
| CU1 | Coletar vagas de Desenvolvedor Software | Operador do projeto | `coleta_dados.py` abre o Infojobs com Selenium, percorre até 3 páginas de resultados e salva `data/vagas_infojobs_brutas.xlsx` |
| CU2 | Extrair tecnologias, nível e modalidade | Pipeline (automático) | `processamento_dados.py` lê o Excel bruto, normaliza os resumos, extrai tecnologias por casamento de palavra isolada, classifica nível e modalidade, e salva `data/vagas_infojobs_processadas.xlsx` |
| CU3 | Gerar gráficos estáticos | Operador do projeto | `analise_dados.py` calcula contagens e salva 4 PNGs em `data/` |
| CU4 | Explorar os dados no dashboard | Qualquer pessoa com o Excel processado | `streamlit run dashboard_app.py` abre o painel interativo com filtros, métricas, gráficos e tabela |
| CU5 | Rodar o fluxo completo | Operador do projeto | `executar_fluxo.sh` (macOS/Linux) ou `executar_fluxo.bat` (Windows) roda coleta → processamento → análise em sequência, parando no primeiro erro |

### Restrições

- **Fonte única, sem API:** o Infojobs não oferece API pública para estas
  vagas; a coleta é scraping de HTML com Selenium + Chrome. Os seletores
  (`js_rowCard`, classes de título/empresa/localização/descrição) são a
  estrutura real do site encontrada pelo autor — se o site mudar o layout,
  a coleta degrada (ver §4, "modos de falha").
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
- **Sem credenciais:** o projeto não tem login, token ou chave de API. As
  únicas variáveis de ambiente são parâmetros operacionais (URL, limites,
  delays, User-Agent, nível de log) — ver `.env.example`.
- **Python 3.11+ / 12 dependências diretas pinadas** (`requirements.txt`):
  Selenium, Streamlit, pandas, BeautifulSoup, matplotlib, seaborn, plotly,
  wordcloud, openpyxl, numpy, python-dotenv, webdriver-manager.

## 2. Visão geral (high-level design)

```
Infojobs (HTML, via Chrome/Selenium)
        │  respeita robots.txt, headless, User-Agent identificado
        ▼
coleta_dados.py ──► data/vagas_infojobs_brutas.xlsx
                        │  título, empresa, localização, link,
                        │  resumo, data_coleta
                        ▼
processamento_dados.py ──► data/vagas_infojobs_processadas.xlsx
                        │  + tecnologias_encontradas,
                        │    nivel_experiencia, modalidade_trabalho
                        ▼
        ┌───────────────┴───────────────┐
        ▼                               ▼
analise_dados.py                dashboard_app.py
4 PNGs em data/                 Streamlit (filtros, métricas,
                                gráficos, tabela, nuvem de palavras)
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
  suíte de fumaça (`tests/test_smoke.py`, 44 asserções).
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
  User-Agent identificado, janela 1920×1080, `--no-sandbox`;
  o driver é gerenciado por `webdriver-manager`.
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
- `main()`: sempre salva o Excel bruto com as colunas definidas, mesmo sem
  nenhuma vaga; retorna 1 quando nada foi coletado.
- **Defeito latente conhecido (não corrigido no P0, ver
  `AUDIT-FIX-REPORT.md` §8):** os seletores usam `{"class_": ...}` no
  dicionário de `attrs` do BeautifulSoup, mas o bs4 só reconhece `"class"`
  nessa posição — os seletores de cards, empresa, localização e descrição
  nunca casam. A coleta real precisa dessa correção antes do primeiro uso.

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
  extrações; `main()` lê o Excel bruto e salva o processado.

### `analise_dados.py` — gráficos estáticos

- `analisar()`: contagens por localização, tecnologias (top 10),
  nível e modalidade, com log do resumo.
- `gerar_graficos()`: salva 4 PNGs em `data/` (top 10 localizações,
  top 10 tecnologias, nível, modalidade). Usa `hue` = mesma variável do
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
  foram migradas (verificação visual pendente — Streamlit não instalado
  neste ambiente).

### Scripts de fluxo

- `executar_fluxo.sh` (macOS/Linux, `set -euo pipefail`, executável) e
  `executar_fluxo.bat` (Windows, checagem de `venv` + `errorlevel` após
  cada etapa): criam/usam o `venv`, instalam `requirements.txt` e rodam
  coleta → processamento → análise, parando no primeiro erro.

## 4. Fluxo de dados

1. **Coleta** — `coleta_dados.py` produz `data/vagas_infojobs_brutas.xlsx`
   com as colunas `titulo, empresa, localizacao, link, resumo,
   data_coleta`. Uma linha por vaga; `resumo` pode ser um dos marcadores
   de falha (`Resumo não encontrado.`, `Erro ao carregar resumo.`,
   `Resumo não disponível (robots.txt).`) ou `N/A` nos demais campos
   quando o card não traz a informação.
2. **Processamento** — `processamento_dados.py` produz
   `data/vagas_infojobs_processadas.xlsx`: as mesmas colunas mais
   `resumo_limpo`, `tecnologias_encontradas` (nomes canônicos separados
   por vírgula, ou `Nenhuma tecnologia chave encontrada`),
   `nivel_experiencia` e `modalidade_trabalho`. Duplicatas removidas.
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
  anúncio). Esses dados ficam **somente locais** (`data/`, ignorada pelo
  Git), sem publicação, compartilhamento ou envio a terceiros; a retenção
  é o tempo que os arquivos permanecerem na máquina do operador, e a
  exclusão é a remoção dos arquivos. Não há tratamento de dado pessoal
  sensível (a LGPD, art. 11, trata dados biométricos/saúde/etc. — fora do
  escopo deste projeto). Ver `SECURITY.md`.
- **Dependências:** 12 dependências diretas pinadas; Dependabot semanal e
  varredura com Bandit, Semgrep, CodeQL e Gitleaks no CI
  (`.github/workflows/ci.yml`).

## 6. Escala, trade-offs e o que NÃO fazer

- **Escala atual:** ~60 vagas por coleta, 1 operador, execução manual ou
  por script. O Excel como datastore é adequado aqui — e é o teto: acima
  de alguns milhares de linhas, ou com coletas concorrentes, seria preciso
  um banco (SQLite/PostgreSQL) e um formato colunar.
- **Selenium vs. `requests`:** o site renderiza conteúdo via JavaScript e
  tem popup de confirmação; Selenium resolve isso, ao custo de um Chrome
  real (lento, frágil a mudanças de layout, ~5–7 min por coleta de 3
  páginas). Migrar para `requests` + parsing estático só vale se o HTML
  da lista vier pronto do servidor — não verificado.
- **Streamlit como frontend:** adequado para um painel de análise local
  de um usuário; não é um produto multiusuário (sem auth, sem
  persistência de estado entre sessões, cache em memória). Se o painel
  for publicado, é preciso avaliar autenticação e de onde vêm os dados.
- **Heurística por regex, não NLP/ML:** a extração de tecnologias e nível
  é casamento de palavras + regras de prioridade. É adequada ao volume e
  é explicável/testável (44 asserções de fumaça), mas não classifica casos
  ambíguos ("atuar com seniores", "não precisa ser sênior" no resumo —
  mitigado pela prioridade do título, não eliminado). Classificação por
  modelo seria outro projeto.
- **Paginação fixa em 3:** mais páginas = mais dados e mais tempo/risco de
  bloqueio; o valor é ajustável no `.env` sem tocar no código.
- **Sem agendamento:** não há cron/scheduler no repositório; a coleta é
  disparada manualmente (`executar_fluxo.*`). Agendamento é item de P1.
