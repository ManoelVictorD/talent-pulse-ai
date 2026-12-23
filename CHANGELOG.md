# Changelog — talent-pulse-ai

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/).
Versões seguem [SemVer](https://semver.org/lang/pt-BR/) quando houver
releases publicadas; até lá, o histórico é por data (ver commits).
O detalhe da auditoria e das fases anteriores está em
`AUDIT-FIX-REPORT.md`.

## [Unreleased]

### Corrigido (auditoria mecânica 22/12/2026, frente B)
- Alerta Dependabot GHSA-rr9w-vmjp-9cg9 (Pillow 13.0.0, sem versão
  corrigida publicada): guarda executável contra uso de
  `PIL`/`ImageMath`, ignore do pip-audit restrito ao advisory com
  expiração automática quando sair Pillow novo e justificativa no
  SECURITY.md.

### Corrigido (auditoria quíntupla 17/12/2026, frente B)
- Documentação (20/12/2026): captura real do dashboard no README, gerada localmente com 225 vagas coletadas das APIs públicas na mesma data.
- Coverage com threshold `fail_under = 70` em `pyproject.toml`
  (ratchet medido 74,4%), executado no CI com `--coverage`.
- Mutação dirigida com break=100 (`scripts/mutation_check.py`,
  job agendado em `fuzz.yml`) e performance budget medido que
  reprova (`scripts/performance_budget.py`).

### Adicionado (elevacao 16/12/2026)
- Frescor dos dados no dashboard (aviso acima de 48h), coverage gate
  no CI (limiar 70%) e camadas da matriz em
  tests/test_elevacao_2026_12_16.py (guardas compose/Postgres,
  property/mutacao/performance/backup-restore).

### Corrigido (elevacao 16/12/2026)
- THREAT-MODEL nao afirma mais credencial padrao do Airflow
  (inexistente: segredos obrigatorios via env, Postgres 16 digest).

### Corrigido

- **Auditoria 13/12/2026 (frente 5):** `requirements.txt` alinhado ao
  `requirements.lock` (o pip-audit agora audita o lock, que é o que
  embarca); chave da Adzuna redigida em qualquer log de erro; item
  malformado não derruba nenhuma fonte de API; compose do Airflow só
  em `127.0.0.1:8080`, sem senha padrão (Fernet/admin/Postgres
  obrigatórios via `.env`), sem montar o `.env`/repo nos containers,
  imagens pinadas por digest e dependências instaladas no build da
  imagem (`Dockerfile.airflow`, venv do lock com hashes) em vez de
  pip na subida; retenção do bruto aplicada e independente da
  desidentificação, que agora cobre título/empresa/localização/link,
  com data inválida descartada (fail-closed); log da coleta sem
  amostra de dados; `metricas.py` incluído na imagem Docker; Chrome
  com sandbox ligado fora de root e driver pinado/Selenium Manager
  offline (sem download em runtime — `webdriver-manager` removido);
  SSRF com allowlist de host + resolução DNS pública + porta 443;
  dashboard com escape de Markdown e allowlist de esquema de link;
  `robots.txt` com timeout e fail-closed; tetos de payload das APIs,
  de itens por página e de tamanho do Excel; faixas validadas na
  configuração. Testes em `tests/test_auditoria_13_12.py`.

### Adicionado

- **Analytics e uptime (P3):** `js/analytics.js` — carregador de
  analytics (Plausible/Umami) com flag, desligado por padrão e inerte
  sem configuração completa e válida, no mesmo padrão do
  `meu-portfolio` e do `site-lafaiat`; `js/analytics.test.js` (11
  verificações com o Node puro, sem npm nem jsdom:
  `node js/analytics.test.js`); `docs/analytics.md` (ativação com
  instância auto-hospedada + Uptime Kuma). O dashboard é Streamlit e
  NÃO carrega o arquivo hoje (o Streamlit não permite injetar scripts)
  — o carregador existe pronto para uma futura página estática.
- **Docker (P3):** `Dockerfile` multi-stage (base
  `python:3.11.13-slim-bookworm` fixada por tag e digest, usuário
  não-root `talentpulse` uid 10001, sem segredos na imagem) e
  `.dockerignore`. Padrão: dashboard Streamlit (`:8501`, com
  `HEALTHCHECK` em `/_stcore/health`); o pipeline também roda no
  container. Sem Chrome na imagem — a coleta roda em modo API (ver o
  cabeçalho do `Dockerfile` e o README § Docker). Validado com
  `hadolint` 2.12.0: 0 achados (o `gcc` de build tem ignore
  justificado; `setuptools`/`wheel` pinados em 84.2.1/0.48.0).
  Documentado no README (seção Docker).
- **Modelo de ameaça (P3):** `docs/threat-model.md` — ativos, atores,
  fluxos, ameaças STRIDE, mitigações e as três kill chains (dado
  pessoal que escapa da desidentificação, chave da Adzuna vazada,
  coleta agressiva → bloqueio), no formato do OWASP Threat Dragon.
- **Métricas do pipeline (P3):** `metricas.py` — emite
  `data/metrics.prom` no formato do Prometheus a cada run (vagas por
  fonte/nível/modalidade, status, duração, timestamp), só com a
  biblioteca padrão (o pandas só é importado para ler o Excel); sem
  servidor `/metrics` (o pipeline é batch — ver `docs/metricas.md`).
  A DAG ganhou a tarefa `metricas` por último e os
  `executar_fluxo.*` rodam o `--resumo` ao final (passo não-fatal).
  `docs/metricas.md` documenta o textfile collector do node_exporter,
  o Pushgateway opcional e os painéis sugeridos no Grafana.
  Testes: `tests/test_metricas.py` (8 testes).
- **Presidio no CI (P3):** job `presidio` isolado em
  `.github/workflows/ci.yml` — instala só o necessário
  (`pandas`, `python-dotenv`, `presidio-analyzer`/
  `presidio-anonymizer` 2.2.355, `pytest`, modelo `en_core_web_sm`)
  sem o `requirements.txt` (sem selenium) e roda
  `python privacidade.py --demo` + `tests/test_privacidade.py`.
  Verificado localmente no mesmo conjunto de pacotes: 11/11 testes,
  incluindo o caminho real do Presidio (e-mail, telefone, CPF e nome
  desidentificados com o modelo `en_core_web_sm`).
- **Acessibilidade (P3):** `data/resumo_graficos.txt` agora traz o
  total de vagas analisadas, o nome do PNG de cada seção, de quantas
  categorias cada "top 10" é recorte e os percentuais nas distribuições
  completas (nível e modalidade). Testes: `tests/test_analise_dados.py`
  (2 testes). O dashboard já tinha alternativa em texto em todos os
  7 gráficos — nada a mudar lá.
- `CONTRIBUTING.md` e este `CHANGELOG.md`.

### Alterado

- `config.py`: novas variáveis `METRICAS_ARQUIVO`
  (`data/metrics.prom`) e `PUSHGATEWAY_URL` (vazio = desligado);
  documentadas no `.env.example`.
- `dags/talentpulse_pipeline.py`: tarefa `metricas` no fim da DAG
  (coleta → processamento → análise → metricas); docstring atualizada.
- `executar_fluxo.sh` / `.bat`: passo final de métricas (`--resumo`),
  não-fatal.
- `analise_dados.py`: `gerar_graficos()` e `_salvar_resumo_texto()`
  aceitam o total de vagas (passado pelo `main` como
  `len(df_vagas)`; sem ele, a soma dos níveis é usada).
- `README.md`: seção Docker, métricas e analytics nas funcionalidades,
  tabela de arquivos atualizada, "Contribuições" aponta para o
  `CONTRIBUTING.md`.
- `requirements.txt`: o comentário do Presidio agora aponta para o job
  isolado do CI.
- `tests/test_privacidade.py`: docstring atualizada (o CI agora
  instala o Presidio no job isolado).
- `docs/privacidade-lgpd.md`: ver "Corrigido" abaixo.

### Corrigido

- **Afirmação incorreta em `docs/privacidade-lgpd.md` (2026-12-05):**
  o `pydantic-core` NÃO exige `typing_extensions>=4.14` com as
  versões pinadas atuais — verificado em 2026-12-06:
  `presidio-analyzer==2.2.355` + `selenium==4.33.0` resolvem juntos
  no pip (`typing_extensions==4.13.2` + `pydantic-core==2.33.2`) e o
  motor Presidio sobe e desidentifica de verdade no mesmo venv. O
  Presidio continua opcional e fora de `requirements.txt` — mas pelo
  peso (spaCy + modelo) e pela independência do pin do selenium, não
  porque a instalação conjunta seja impossível. Documento corrigido
  com a verificação.

## [2026-12-05] — P2 (Transversal)

- Ícones Lucide no dashboard (`lucide_icons.py`, 14 ícones SVG
  verbatim de `lucide-static@0.469.0`): todos os emojis de interface
  viraram Lucide (título, sidebar, seções, gráficos, rodapé); o
  `page_icon="⚡"` fica (limitação do `set_page_config`). Testes:
  `tests/test_lucide_icons.py` (6 testes). Suíte: 72 passed + 1
  skipped.

## [2026-12-05] — P1 (Por repo)

- Correção dos seletores bs4 (`"class_"` → `"class"` nos dicionários
  de `attrs`): a coleta real encontrava 0 cards e nenhum resumo antes
  disso. 2 testes de regressão novos.
- APIs de empregos (`fontes_api.py`): Arbeitnow, AI Dev Jobs e Adzuna
  (chave gratuita) como fonte principal; scraper como fallback.
  Verificado ao vivo: 239 vagas reais das APIs.
- Suíte pytest: 67 testes (`test_smoke.py` + `test_fontes_api.py` +
  `test_privacidade.py`); o teste do caminho Presidio é pulado sem
  modelo spaCy e roda com ele instalado.
- Airflow: DAG `talentpulse_pipeline` (coleta → processamento →
  análise, diária 06:00 America/Sao_Paulo) + `docker-compose.yml`
  (Postgres + Airflow 2.10.5) + `docs/agendamento-airflow.md`.
  Validada com o Airflow real (`DagBag`, sem import errors);
  execução ao vivo no container pendente (sem Docker na VM).
- Acessibilidade do dashboard: paletas ColorBrewer (`Set2`/`Blues`/
  `YlGnBu`), valor escrito sobre cada barra, alternativa em texto
  (`texto_alternativo()`) abaixo de cada gráfico, `resumo_graficos.txt`.
- Presidio / LGPD (`privacidade.py`): desidentificação antes de salvar
  o processado (Presidio quando disponível, fallback por regex);
  retenção 90 dias (bruto) / 365 dias (processado); exclusão por link
  (Art. 18). Verificado ao vivo com 239 vagas: 4 substituições, 0
  falsos positivos.
- Verificação visual do Streamlit: HTTP 200 em `/` e
  `/_stcore/health` com o dataset real (239 vagas).
- Rota Scrapy + MongoDB (`docs/migracao-scrapy-mongodb.md`):
  documentação, não implementada.
- Correção do Gitleaks: chave Fernet de dev removida do
  `docker-compose.yml` (agora via `.env`); 2 fingerprints históricos
  liberados em `.gitleaks.toml` com justificativa.

## [2026-12-05] — Fundação (P0)

- CI (GitHub Actions): testes, Bandit, Semgrep, CodeQL, Gitleaks
  (histórico completo) a cada push/PR.
- Dependabot habilitado (pip + GitHub Actions, semanal).
- `SECURITY.md` (política de reporte de vulnerabilidades).
- `docs/architecture.md` (método em 4 passos do system-design-primer).
- Suíte de fumaça recriada: 44 asserções, 44/44 passando.
- Correção do job de testes do CI (instalação do pytest).
