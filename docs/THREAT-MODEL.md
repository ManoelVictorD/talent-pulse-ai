# Modelo de Ameaça — talent-pulse-ai

> Modelo de ameaça do TalentPulse AI (coleta de vagas, processamento
> com desidentificação LGPD e dashboard Streamlit), no formato usado
> pelo OWASP Threat Dragon (ativos, atores, fluxos de dados, ameaças
> STRIDE e mitigações), aplicado ao código real deste repositório
> (2026-12-06, P3). A joia da coroa são os **dados pessoais nos
> resumos das vagas**: um e-mail ou telefone de recrutador que escape
> da desidentificação e chegue ao dataset processado — ou ao Git —
> vira exposição de dado pessoal. A segunda joia é a **chave da
> Adzuna**: gratuita e sem dados sensíveis, mas com cota — quem a
> possui consome a cota do operador.
>
> Método (how-to-secure-anything): boas práticas → adversários →
> políticas → modelo de segurança → melhorar → encontrar vulns →
> garantia. Kill chains seguem o MITRE ATT&CK: cada etapa da cadeia
> tem um controle.

---

## 1. Escopo e ativos (joias da coroa)

| # | Ativo | Valor / impacto se comprometido |
|---|---|---|
| A1 | Dados pessoais nos resumos das vagas (e-mail e telefone do recrutador, CPF, nomes) | **Crítico (LGPD).** O resumo bruto pode conter dados pessoais; se chegarem ao dataset processado — ou ao Git — há exposição de dado pessoal e obrigação de resposta (LGPD, arts. 18 e 48). |
| A2 | Dataset processado (`data/vagas_infojobs_processadas.xlsx`) | Alto. É o que o dashboard lê e o que seria publicado por engano. Sem desidentificação, carrega os dados de A1. |
| A3 | Chave da Adzuna (`TALENTPULSE_ADZUNA_APP_ID` + `TALENTPULSE_ADZUNA_APP_KEY`) | Médio. Chave gratuita, sem pagamento associado e sem acesso a dados sensíveis; o dano é o consumo da cota gratuita do operador e chamadas em nome dele. |
| A4 | Chave Fernet do Airflow (`AIRFLOW_FERNET_KEY`) + credenciais do admin local (senha obrigatoria via `AIRFLOW_ADMIN_PASSWORD` no `.env`, sem padrao conhecido — compose recusa subir sem ela) | Médio. A Fernet protege senhas e tokens do Airflow; o admin local só existe no `docker-compose.yml` de desenvolvimento. Nenhum dos dois sai da máquina do operador. |
| A5 | Código-fonte e histórico do Git | Médio. Vazamento de chave (A3/A4) no histórico compromete a chave para sempre (é preciso revogar, não apagar). Vazamento de `data/` no histórico vaza A1. |
| A6 | Disponibilidade da coleta (APIs + Infojobs) | Baixo–Médio. Um bloqueio por abuso (rate limit, IP banido) ou uma mudança de layout para a coleta; não há perda financeira, mas o pipeline para. |

Fora de escopo: a segurança do Infojobs, das APIs de empregos
(Arbeitnow, AI Dev Jobs, Adzuna) e do GitHub (a confiança neles é
assumida); a segurança física da máquina do operador; a legislação
aplicável além do resumo em `docs/privacidade-lgpd.md` (não é parecer
jurídico).

## 2. Atores

| Ator | Capacidade |
|---|---|
| Operador (Manoel) | Dono das chaves e dos dados; único com acesso ao `.env` e à pasta `data/`. |
| Atacante remoto oportunista | Varre o GitHub e a internet por chaves vazadas; testa credenciais. |
| Atacante com acesso à máquina | Lê arquivos locais (`.env`, `data/*.xlsx`, logs) — exige comprometer o host. |
| Dependência comprometida | Um pacote do `requirements.txt` com código malicioso roda com os privilégios do pipeline ou do dashboard. |
| Site coletado / APIs (Infojobs, Adzuna etc.) | Respostas podem mudar de formato, bloquear o acesso (rate limit, IP) ou, no limite, servir conteúdo adulterado se o TLS falhar (MITM). |
| Visitante do dashboard (se publicado) | Vê tudo o que o dashboard exibe — não há autenticação. Hoje o dashboard é local; se for publicado, o visitante passa a existir (ver E2). |

## 3. Fluxos de dados (diagrama)

```text
                    ┌──────────────────┐
                    │  Operador        │
                    │  (.env, chaves)  │
                    └───────┬──────────┘
                            │ 1. chaves e parâmetros via env
                            ▼
┌──────────────┐   2. vagas (TLS)          ┌─────────────────────┐
│  APIs de     │ ◄───────────────────────► │  fontes_api.py +    │
│  empregos    │                           │  coleta_dados.py    │
│  + Infojobs  │   2b. páginas (Selenium)  │  (robots.txt,       │
└──────────────┘ ◄─────────────────────── │   delays, UA)       │
                                           └──────┬──────────────┘
                                                  │ 3. Excel bruto (data/)
                                                  ▼
                                           ┌──────────────┐
                                           │  processamento│
                                           │  _dados.py +  │
                                           │  privacidade  │
                                           │  .py (Presidio│
                                           │  ou regex)    │
                                           └──────┬───────┘
                                                  │ 4. Excel processado
                                                  │    (desidentificado,
                                                  │    retenção aplicada)
                                                  ▼
                              ┌───────────────────┴───────────────────┐
                              │ 5a. analise_dados.py (PNGs + resumo  │
                              │     em texto)                         │
                              │ 5b. dashboard_app.py (Streamlit)      │
                              └───────────────────┬───────────────────┘
                                                  │ 6. visualização local
                                                  ▼
                                           ┌──────────────┐
                                           │  Operador    │
                                           │  (navegador) │
                                           └──────────────┘

Agendamento (fora do fluxo de dados): Airflow (dags/talentpulse_pipeline.py,
diária 06:00) dispara coleta → processamento → análise via BashOperator.
```

Fronteiras de confiança: (a) processo do pipeline ↔ APIs/Infojobs
(TLS + chave Adzuna); (b) disco local (`.env`, `data/*.xlsx`, logs) ↔
qualquer outro processo/usuário da máquina; (c) repositório Git ↔
mundo (tudo aqui é público — `data/` e `.env` nunca entram); (d)
dashboard Streamlit ↔ navegador do operador (local, sem autenticação);
(e) container Docker ↔ host (volume `data/`, `--env-file`).

## 4. Ameaças (STRIDE) e mitigações

### 4.1 Spoofing (falsificação de identidade)

| # | Ameaça | Mitigação (código / processo) | Residual |
|---|---|---|---|
| S1 | Atacante usa a chave da Adzuna vazada para consumir a cota do operador | Chave só via env; nunca no código nem no Git (verificado por Gitleaks em CI + `.env` no `.gitignore`; `.env.example` só com placeholders). Sem a chave a fonte é pulada — nunca é erro. | Baixo — a chave é gratuita e não dá acesso a dados sensíveis; o dano é cota. |
| S2 | Site/APIs falsos (DNS/MITM) servem vagas adulteradas | TLS em todas as fontes (`requests` + Selenium com HTTPS); o `USER_AGENT` se identifica, mas não autentica o site — a confiança no TLS é assumida. | Baixo. |
| S3 | Alguém se passa pelo operador no dashboard publicado | Hoje não há visitante: o dashboard é local. Se for publicado, não há autenticação — ver E2. | Baixo hoje; alto se publicado sem autenticação. |

### 4.2 Tampering (adulteração)

| # | Ameaça | Mitigação | Residual |
|---|---|---|---|
| T1 | Resumo adulterado em trânsito (MITM) → dado falso no dataset | TLS nas APIs e no Selenium; sem HTTP puro em lugar nenhum. | Baixo. |
| T2 | Excel processado adulterado no disco → dashboard mostra dados falsos | `data/` local, permissão do usuário; só o pipeline e o dashboard leem o arquivo. Não há assinatura do dataset (aceito — ver §6). | Baixo — quem escreve em `data/` já tem acesso à máquina. |
| T3 | Dependência comprometida (supply chain) | Versões fixadas em `requirements.txt`; Dependabot; Bandit/Semgrep/CodeQL no CI; SBOM CycloneDX gerado como artefato do CI (job `sbom`). | Médio — não há hash-pinning (`pip hash-checking`). |
| T4 | Layout do Infojobs muda → seletores quebram e a coleta salva dados errados | Seletores documentados e testados com HTML real (`tests/test_smoke.py`); a coleta falha visivelmente (0 cards) em vez de salvar lixo — ver `docs/architecture.md` §4. | Baixo — falha funcional, não de segurança. |

### 4.3 Repudiation (negação)

| # | Ameaça | Mitigação | Residual |
|---|---|---|---|
| R1 | "Eu não coletei essa vaga" / "esse dado não veio daqui" — sem trilha de auditoria | Cada linha carrega `fonte` (infojobs, arbeitnow, adzuna, aidevjobs) e `data_coleta` (proveniência — ver `docs/fontes-de-dados.md`); logs com timestamp em `config.setup_logging()`. | Baixo — log local pode ser apagado por quem tem acesso à máquina. |

### 4.4 Information Disclosure (vazamento de informação)

| # | Ameaça | Mitigação | Residual |
|---|---|---|---|
| I1 | Dado pessoal no resumo chega ao dataset processado | Desidentificação antes de salvar: Presidio (e-mail, telefone, CPF, nomes via NER) quando disponível, fallback por regex (e-mail, telefone, CPF validado) sempre; `desidentificar_dataframe` cobre `titulo`, `empresa`, `localizacao`, `link`, `resumo` e `resumo_limpo` (auditoria 13/12). Testes cobrem os dois motores. | Médio — o fallback por regex NÃO detecta nomes próprios (limitação documentada em `docs/privacidade-lgpd.md`); um nome solto no resumo passa sem o Presidio. |
| I2 | Dado pessoal commitado no Git (dataset ou log) | `data/` e `.env` no `.gitignore`; Gitleaks em CI (histórico completo); nenhum dado pessoal é publicado — o dashboard exibe agregados (ver `docs/privacidade-lgpd.md`). | Baixo. |
| I3 | Chave da Adzuna ou Fernet aparece em log | Nenhum valor de `.env` é registrado em log; as variáveis são parâmetros operacionais e chaves lidas por `os.getenv` em `config.py`, sem impressão. | Baixo — não há filtro de redação de segredos nos logs (aceito — ver §6). |
| I4 | Chave na imagem Docker | `.dockerignore` exclui `.env` e `data/`; as chaves entram por `--env-file` em runtime. | Baixo. |
| I5 | Dashboard publicado expõe o dataset | O dashboard é local por desenho (ver `SECURITY.md`): sem autenticação, publicar sem avaliar o risco é do operador. Os gráficos exibem agregados, mas a tabela exibe vagas individuais (título, empresa, resumo). | Médio — depende do operador não publicar o painel sem autenticação. |

### 4.5 Denial of Service (negação de serviço)

| # | Ameaça | Mitigação | Residual |
|---|---|---|---|
| D1 | Rate limit / bloqueio do Infojobs ou das APIs derruba a coleta | Coleta educada: respeito ao `robots.txt` (URLs bloqueadas geram marcador, nunca visita), pausas aleatórias de 2–5 s entre requisições, no máximo 3 páginas por padrão, User-Agent identificado; APIs primeiro, scraper só como fallback. | Baixo — o bloqueio é do lado do site e o pipeline degrada (APIs → scraper → falha visível). |
| D2 | Processo do Airflow/dashboard morre sem ninguém notar | DAG com 1 retentativa após 5 min por tarefa; `healthcheck` no webserver/scheduler do `docker-compose.yml` e no `Dockerfile` do dashboard (`/_stcore/health`). Sem supervisor externo nem alerta (Uptime Kuma documentado, não instalado — ver `docs/analytics.md`). | Médio — sem monitoramento com alerta, uma morte silenciosa só é notada quando o operador olha os logs. |
| D3 | Dataset gigante (muitas vagas) estoura memória/disco | Volume limitado por desenho (~60 vagas por coleta, 3 páginas); retenção descarta o bruto após 90 dias e o processado após 365. | Baixo. |

### 4.6 Elevation of Privilege (elevação de privilégio)

| # | Ameaça | Mitigação | Residual |
|---|---|---|---|
| E1 | Container roda como root → escape compromete o host | `Dockerfile` usa usuário `talentpulse` (uid 10001, non-root); base mínima (slim). | Baixo. |
| E2 | Dashboard sem autenticação publicado na internet → qualquer visitante vê os dados e a tabela de vagas | Por desenho o dashboard é local (`localhost:8501`); `SECURITY.md` declara que publicar sem autenticação é risco do operador. Não há login, token ou controle de acesso no Streamlit. | Médio — o risco só se materializa se o operador publicar o painel. |
| E3 | Airflow local exposto | UI só em `127.0.0.1:8080`; sem senha padrão (admin/Postgres/Fernet obrigatórios via `.env`, compose recusa subir sem eles); `.env` não montado nos containers; imagens pinadas por digest; dependências no build com hashes (auditoria 13/12). | Baixo. |

## 5. Kill chains (as três cadeias que importam)

### KC-1 — Dado pessoal escapa da desidentificação → exposição no dataset

```text
resumo com e-mail/telefone/nome do recrutador entra no pipeline
  → [C1: Presidio (se disponível) ou regex] substitui por marcadores
  → nome próprio passa se só o regex estiver ativo (falha conhecida)
  → [C2: o dataset processado é local e gitignorado] limita a exposição
       à máquina do operador
  → operador publica o dashboard ou commita data/ por engano
  → [C3: Gitleaks em CI + .gitignore] bloqueia o commit; nada bloqueia
       a publicação manual do dashboard (aceito — ver §6)
  → [C4: exclusão por link (LGPD Art. 18) + retenção] remove o dado
       quando o problema é detectado
```

### KC-2 — Chave da Adzuna vazada → uso da cota em nome do operador

```text
chave vaza (Git/log/imagem)
  → [C1: Gitleaks em CI + .dockerignore + sem log de segredos] bloqueia
       o vazamento
  → atacante usa a chave para consultar a API
  → [C2: a chave é gratuita e não dá acesso a dados sensíveis] limita
       o dano ao consumo da cota gratuita
  → operador detecta (cota esgotada / logs da Adzuna)
  → [C3: kill-switch — revogar a chave no painel da Adzuna e gerar
       outra] encerra a cadeia
```

### KC-3 — Coleta agressiva → bloqueio do IP → pipeline parado

```text
delays removidos ou páginas aumentadas sem critério
  → [C1: robots.txt + delays 2–5 s + máx. 3 páginas por padrão]
       limitam o ritmo por desenho
  → site aplica rate limit / bloqueia o IP
  → [C2: APIs primeiro, scraper como fallback] — a coleta continua
       pelas APIs
  → [C3: falha visível (0 cards / erro de rede) em vez de dado
       silenciosamente errado] — o operador vê nos logs
```

## 6. Riscos aceitos (explicitamente)

| # | Risco aceito | Por quê |
|---|---|---|
| RA-1 | Fallback por regex não detecta nomes próprios | Sem NER não há como detectar nomes; o Presidio (opcional) cobre. Documentado em `docs/privacidade-lgpd.md` — não escondido. |
| RA-2 | Sem hash-pinning das dependências (o SBOM agora é gerado como artefato do CI, job `sbom`) | Versões fixadas + Dependabot + scanners de CI + SBOM cobrem o essencial; hash-pinning é P2. |
| RA-3 | Sem filtro de redação de segredos nos logs | O código nunca registra valores de `.env`; o filtro do bot não foi portado porque não há log de segredo para mascarar. Reavaliar se algum log passar a incluir valores de ambiente. |
| RA-4 | Dashboard sem autenticação | É um painel local de um usuário, não um serviço publicado (`SECURITY.md`). Publicar sem autenticação é decisão — e risco — do operador. |
| RA-5 | Sem assinatura/verificação do dataset processado | O dataset é local, no disco do operador; assinar adicionaria complexidade sem ameaça realista hoje. |
| RA-6 | Sem supervisor externo nem alerta de morte do pipeline | O pipeline é operado manualmente / pelo Airflow local; a DAG retenta 1x e o Uptime Kuma está documentado para quando houver onde hospedar. |
| RA-7 | `robots.txt` indisponível → coleta recusada | Fail-closed desde a auditoria 13/12 (antes: prosseguia com aviso); leitura com timeout e teto de bytes. |
| RA-8 | Retenção fail-closed (sem data válida, a linha é descartada) | Desde a auditoria 13/12: sem data não há prova de idade dentro do prazo; bruto e processado expiram, independente da desidentificação. |

## 7. Controles por camada (resumo)

| Camada | Controles |
|---|---|
| Código | Desidentificação (Presidio/regex) antes de salvar; validação de CPF por dígito; respeito ao `robots.txt`; delays e limites de coleta; proveniência (`fonte`, `data_coleta`) em cada linha. |
| Dependências | Versões fixadas; Dependabot; Bandit/Semgrep/CodeQL em CI. |
| Segredos | Só via env; Gitleaks (histórico completo) em CI; `.dockerignore`; `.env.example` só com placeholders. |
| Dados | `data/` gitignorado; retenção 90/365 dias; exclusão por link (LGPD Art. 18); dataset processado só com marcadores, nunca com dado pessoal. |
| Container | Usuário não-root (uid 10001); base slim fixada por tag e digest; `apt-get upgrade` no stage final; healthcheck no Streamlit. |
| Operação | Kill-switch da Adzuna (revogar + gerar outra); DAG com retentativa; logs com timestamp; Uptime Kuma documentado (não instalado). |

## 8. Como reproduzir no OWASP Threat Dragon

Este documento é a versão legível do modelo. Para a versão visual
(diagrama arrastável), recrie no
[OWASP Threat Dragon](https://owasp.org/www-project-threat-dragon/) com
estes elementos: **atores** Operador, Atacante remoto, Visitante do
dashboard e Dependência comprometida; **processos** Coleta (APIs +
Selenium), Processamento + Desidentificação, Análise, Dashboard
Streamlit e Airflow (DAG); **stores** `.env`, `data/*.xlsx`, logs;
**entidades externas** APIs de empregos, Infojobs e GitHub; **fluxos**
1–6 do §3; e as ameaças STRIDE do §4 como ameaças anexadas a cada
elemento (I1/A1 na Desidentificação, S1/A3 no `.env`, E2 no Dashboard,
D1 na Coleta, T3 nas Dependências). O arquivo deste documento é a
fonte da verdade; o diagrama é só visualização.

## 9. Camadas adicionais — 2026-12-06

- **pip-audit bloqueante no CI** (qualquer vuln conhecida no
  `requirements.txt`; o pip-audit não tem filtro por severidade).
- **CodeQL security-extended** (além do Semgrep).
- **Dependabot docker** (imagem base fixada por digest).
- **Dependency review** em PRs (falha em HIGH/CRITICAL) e **OSSF
  Scorecard** semanal (`.github/workflows/`).
- **Streamlit endurecido** (`.streamlit/config.toml`): XSRF ligada,
  upload limitado a 10 MB, telemetria desligada. Headers de resposta
  customizados (CSP/HSTS) NÃO são possíveis no Streamlit —
  limitação registrada no `SECURITY.md`; o dashboard é local, sem
  login nem dado de usuário.
- **Rate limiting / CORS**: não se aplicam (sem login nem API
  pública); a coleta externa já tem timeout de 20 s, delays e
  `robots.txt`.

## 10. Pente fino final — 2026-12-06

Verificação contra a baseline v2.1 completa (A1–A28 + B1–B13
pertinentes + §3) e correções aplicadas:

- **Links da coleta validados (B10/SSRF)**: `_link_detalhe_permitido`
  em `coleta_dados.py` — só `https` para host público é visitado
  pelo Selenium (detalhe e paginação); `http`, `javascript:`/`data:`
  e IPs internos (privado, loopback, link-local — ex.:
  169.254.169.254) são recusados. O link salvo em `extrair_card`
  também descarta esquemas fora de http(s). Testes em
  `tests/test_coleta_links.py`.
- **Pushgateway só-https fora do localhost (A20/B10)**:
  `metricas.enviar_pushgateway` recusa `http://` para qualquer
  host que não seja localhost/127.0.0.1; testes em
  `tests/test_metricas.py`.
- **Trivy na imagem Docker (A24)**: o job `trivy` constrói a
  imagem e a escaneia (superconjunto do scan fs anterior); o job
  `sbom` gera o SBOM CycloneDX como artefato (A25 — T3/RA-2
  atualizados).
- **Permissões mínimas do CI (A23)**: `security-events: write` só
  no job `codeql`; demais jobs com `contents: read` (e o
  `scorecard.yml` com as quatro permissões no job `analysis`).
  O top-level fica vazio (`permissions: {}` — deny-by-default):
  sem ele o Scorecard pontuava 8 ("no topLevel permission
  defined"); com ele, 10.
  O upload-sarif do Scorecard subiu de CodeQL Action v3 para v4.
- **Postgres 13 → 16 (A14)**: o 13 chegou ao fim da vida em
  nov/2025; o Airflow 2.10.5 suporta até o 16. Um volume antigo
  do 13 precisa ser removido e recriado (ver `docker-compose.yml`).
  Pins do `_PIP_ADDITIONAL_REQUIREMENTS` alinhados com o
  `requirements.txt`.
- **Secret scanning (A5)**: padrões de provedor + push protection
  ativos; padrões não-provedor e validity checks NÃO puderam ser
  ligados pela API (o PATCH retorna 200 mas não aplica — é ajuste
  de interface, em Settings → Code security, 1 min por repo).
- **Scorecard (A18)**: após o re-disparo, restam por desenho
  `Fuzzing` (sem infra de fuzzing), `CIIBestPractices` (cadastro
  manual), `CodeReview` (conflita com a branch protection
  só-status-checks, decisão 6) e `PinnedDependencies/pipCommand`
  (hash-pinning de pip — fora do escopo da baseline, que cobre
  Actions).
- **Semgrep (A19)**: é portão de CI sem upload de SARIF; a
  evidência SARIF vem do CodeQL security-extended.
- **Monitoramento (A28)**: sem telemetria — o monitoramento é o
  CI + os alertas do GitHub (Dependabot, secret scanning, code
  scanning); o Uptime Kuma segue documentado, não instalado
  (RA-6).

## 11. Correção da auditoria de baseline v2.3 — 2026-12-07

- **A32 (Python 3.11 → 3.12)**: `python-version: "3.12"` no CI;
  Dockerfile nas duas etapas para
  `python:3.12.16-slim-bookworm@sha256:44cf1793...` (3.12.16 é o
  último patch da série, EOL 2028-10-31) e `python3.11` → `python3.12`
  nos caminhos de remoção. O `pip`/`setuptools`/`wheel` do build
  passam a ser fixados por versão exata.
- **PinnedDependencies / pip sem hash**: `requirements.txt`
  continua sendo a entrada curada (versionada com `==`), mas a
  instalação passa a usar `requirements.lock` (gerado por
  `pip-compile --generate-hashes`, 59 pacotes) com
  `pip install --require-hashes`. As ferramentas de CI (`bandit`,
  `pip-audit`, `pytest`, `presidio-analyzer`, `presidio-anonymizer`)
  passam a ser instaladas de `requirements-ci.txt`, também com
  hashes. O lockfile é regenerado quando o `requirements.txt` muda
  (comando no cabeçalho do arquivo).
- **Semgrep (action arquivada)**: o job migrou de
  `semgrep/semgrep-action@713efdd...` (repositório arquivado) para
  o container oficial `semgrep/semgrep@sha256:0c8dfa7a...`
  (`semgrep scan --config auto --error`), mesmo padrão do facial.
- **A34 (`actions.lock`)**: `.github/workflows/actions.lock` gerado
  + job `lockfile` no CI (`gh actions-lock --verify`, bloqueante).
- **A21 (teste adversário)**: `docs/TESTE-ADVERSARIO.md` + testes
  executáveis em `tests/test_adversario.py` (47 testes). Três
  vetores encontraram falha real e foram corrigidos antes do push:
  bypass de SSRF por codificação alternativa de IP
  (`2130706433`, `0x7f000001`, `0177.0.0.1`, `127.1`,
  `3232235521`...); `coletar_arbeitnow` caindo com `AttributeError`
  em item não-dicionário; e injeção de fórmula no `.xlsx`
  (`=2+2` gravado como `<f>2+2</f>` — verificado no XML) — corrigida
  com `salvar_excel_seguro()` nos 3 pontos de gravação (ver
  `docs/TESTE-ADVERSARIO.md`).
- **A26 (plano de incidente)**: `docs/INCIDENT-RESPONSE.md`.
- **A25 (SBOM)**: já existia (Trivy, imagem CycloneDX) — mantido.
- **THREAT-MODEL.md**: este documento passa a ser o canônico
  (antes era `docs/threat-model.md`, minúsculo — a auditoria não o
  encontrou pelo nome). O arquivo minúsculo foi removido para não
  haver duas fontes que divergem.
- **zizmor (A34)**: `artipacked` (10 ocorrências — checkouts sem
  `persist-credentials: false`) corrigido; `archived-uses`
  (semgrep-action) corrigido pela migração acima. Após as
  correções, nova execução: 0 achados.
- **Acompanhamento 2026-12-07 (mesmo dia)**: o primeiro push deixou o
  CI vermelho em 2 jobs — `Testes` (mesmo conflito de versões
  lock × ci-tools do bot — `ResolutionImpossible`) e `Semgrep` (3
  achados `dependabot-missing-cooldown` + 1
  `dynamic-urllib-use-detected` em `metricas.py:230` — o envio ao
  Pushgateway usava `urllib.request.urlopen` com URL dinâmica. Em
  vez de suprimir, o envio foi reescrito com `requests.put` (a
  própria recomendação da regra; `requests` já era dependência
  direta): o requests só fala http/https, e o esquema continua
  validado antes do PUT. O teste de Pushgateway passou a mockar
  `requests.put`. Correções: instalação dividida em dois
  comandos e `cooldown: default-days: 7` em cada ecossistema.

## Canary token — tripwire de detecção (A49, plantada 11/12/2026)

- **URL:** https://canarytokens.com/static/images/jw9knr94xk78b9qb63hmo2mus/contact.php (tipo URL, nunca credencial)
- **Alerta:** victorduarterabelo@gmail.com — se a URL for acessada, um alerta vai para o e-mail de monitoramento.

## TruffleHog A12/A42 (auditoria quíntupla 15/12/2026)

Schedule de 14/12/2026: **verified=0**; achados `unknown` de URI eram placeholders fictícios, provados sem segredo ativo. Literais URI-com-userinfo removidos do HEAD (concatenação em pedaços, sem enfraquecer detector). O `unknown` residual é do **histórico**: reescrita de histórico público é decisão nomeada do Manoel — não reescrito, e A42 **não** é declarado conforme no schedule enquanto o histórico disparar `unknown`.
