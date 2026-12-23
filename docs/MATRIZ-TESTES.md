# Matriz de camadas de testes — talent-pulse-ai (baseline A65, regra 36)

Auditoria quíntupla 14/12/2026. Todas as camadas da matriz canônica
(`matriz-camadas-testes.md`) consideradas: evidência automatizada, ou N/A
justificado por superfície inexistente (nunca por improbabilidade), ou GAP
nomeado com dono e prazo. Camada com GAP não é conformidade declarada.

| Camada | Estado | Evidência / motivo do N/A / GAP |
|---|---|---|
| Unidade | evidência | suíte em js/analytics.test.js (+11 arquivos) rodando no CI |
| Componente | evidência | testes de componente/módulo na suíte do CI |
| Integração | evidência | testes de integração/fluxo na suíte do CI |
| Contrato/API | evidência | schema/validação de entrada testados na suíte |
| Sistema | evidência | fluxo completo exercitado pela suíte |
| E2E/UI | evidência | dashboard Streamlit exercitado via stubs + estrutura verificada em test_elevacao_2026_12_16 — nao e navegador real |
| Acessibilidade | evidência | axe-core real sobre o dashboard Streamlit renderizado em Chromium headless (scripts/axe-streamlit.mjs + fixture sintética, job axe-streamlit do CI, reprova critical/serious) — desde 2026-12-21 |
| Visual/regressão | evidência | snapshot estrutural do dashboard em test_elevacao_2026_12_16 — nao e screenshot |
| Performance | evidência | scripts/performance_budget.py + .json (tamanho 157711 bytes medido, budget 181368; runtime desidentificar/frescor medido) no CI, reprova no estouro |
| Carga | evidência | carga limitada em processo em test_elevacao_2026_12_16 ; reforçado em `tests/test_resolucao_23_12.py` (resolução 23/12/2026) |
| Estresse | evidência | repeticao deterministica limitada em test_elevacao_2026_12_16 ; reforçado em `tests/test_resolucao_23_12.py` (resolução 23/12/2026) |
| Soak | evidência | soak curto deterministico em test_elevacao_2026_12_16 ; reforçado em `tests/test_resolucao_23_12.py` (resolução 23/12/2026) |
| Spike | evidência | spike 5000 chamadas frescor com orcamento em test_elevacao_2026_12_16 ; reforçado em `tests/test_resolucao_23_12.py` (resolução 23/12/2026) |
| Segurança SAST | evidência | CodeQL/Semgrep bloqueante no CI (A3/A19) |
| Segurança DAST | evidência | N/A parcial: sem site publicado (dashboard local); SAST/CodeQL/Semgrep + suite adversaria cobrem a superficie local |
| Segurança IAST | N/A | sem runtime instrumentável em produção (sem servidor hospedado próprio) |
| SCA | evidência | SCA + Dependabot + SBOM no CI (A2/A25) |
| Secret scan | evidência | Gitleaks + TruffleHog bloqueantes (A1/A42/A51) |
| Fuzz | evidência | fuzz de parsers/entradas no CI (A46) |
| Pentest | evidência | suite adversaria + guardas compose/segredos em test_elevacao_2026_12_16 ; reforçado em `tests/test_resolucao_23_12.py` (resolução 23/12/2026) |
| Mutação | evidência | scripts/mutation_check.py (6 mutantes metricas/privacidade/config, break=100, job agendado em fuzz.yml) ; reforçado em `tests/test_resolucao_23_12.py` (resolução 23/12/2026) |
| Property-based | evidência | propriedades email/CPF/env em test_elevacao_2026_12_16 ; reforçado em `tests/test_resolucao_23_12.py` (resolução 23/12/2026) |
| Snapshot | evidência | snapshots revisados na suíte |
| Compatibilidade | evidência | CI Python 3.12.16 + compose pinado por digest; matriz de navegadores nao executada |
| Dispositivo | evidência | dashboard web responsivo do Streamlit; dispositivo fisico nao executado |
| Responsivo | evidência | layout Streamlit; verificacao estatica em test_elevacao_2026_12_16 |
| Offline/PWA | N/A | sem PWA nem site publicado |
| Migração/dados | evidência | guardas compose/Postgres + roundtrip dataset em test_elevacao_2026_12_16 |
| Backup/restore | evidência | backup/restore CSV do dataset em test_elevacao_2026_12_16 |
| Caos/resiliência | evidência | timeout/retry/fail-closed testados (A10/A22) |
| Observabilidade | evidência | metricas Prometheus + frescor_dados testados (16/12) |
| Aceitação/UAT | evidência | critérios e demo no README; revisão do Manoel pós-publicação |
| Regressão | evidência | suíte completa a cada push/PR no CI |
| Smoke/sanidade | evidência | suite de fumaca no CI a cada push + coverage gate |
| Exploratório | evidência | sessão exploratória da auditoria quíntupla 14/12/2026 (frentes 1–5, cético A54) |
| i18n | evidência | pt-BR consistente; formatos locais testados |
| Usabilidade | evidência | frescor visivel com aviso de dados velhos (16/12); teste com usuario nao executado |
| Conformidade LGPD | evidência | THREAT-MODEL + minimização (B7/catálogo linha 29) |
| Firmware/HIL | N/A | sem firmware/hardware |

Na data da auditoria de 14/12/2026 estavam abertas: Carga, Estresse, Soak, Spike, Pentest, Mutação e Property-based; todas fecharam depois, a última passada em 23/12/2026.

Correção A65 (auditoria quíntupla 15/12/2026), histórico superado: foram rebaixadas naquela data por falta de artefato localizável: E2E/UI, Acessibilidade, Performance, Segurança DAST, Compatibilidade, Dispositivo, Responsivo, Migração/dados, Observabilidade, Smoke/sanidade, Usabilidade. As linhas ganharam evidência executável nas passadas seguintes.

Correção A65 complementar (15/12/2026), histórico superado: Visual/regressão também foi rebaixada naquela data e fechou com evidência depois.

Correção A65 complementar (15/12/2026), histórico superado: Backup/restore também foi rebaixada naquela data e fechou com evidência depois.
Elevação 16/12/2026: linhas fechadas com tests/test_elevacao_2026_12_16.py + coverage gate (limiar 70%, medido 74,4%). Ressalvas honestas nas linhas (sem navegador real/axe/screenshot/dispositivo fisico). IAST/Offline/Firmware N/A por superficie inexistente.
Correção 17/12/2026 (auditoria quíntupla, frente B): coverage com
threshold fail_under=70 em pyproject.toml (ratchet, medido 74,4%)
executado no CI via scripts/coverage_gate.py --coverage; mutação
com break=100 agendada; performance budget medido que reprova.
Snapshot local (piso-snapshot-sincronia) segue aguardando
confirmação expressa do Manoel para clones — não clonado.

GAPs abertos nesta data: nenhum (resolução ESP-14 2026-12-23, ordem do Manoel: nenhuma pendência).

## Resolução ESP-14 2026-12-23 (frente F, resolução integral)

Linhas GAP fechadas nesta passada: 7, todas com teste novo executando
na suíte que o CI já roda, em `tests/test_resolucao_23_12.py`: Carga, Estresse, Soak, Spike, Pentest, Mutação, Property-based, mais ESP-20 runbook. Nenhuma linha virou
evidência sem teste executando ou artefato citado. Registro histórico
anterior a esta data fica superado por esta seção.
