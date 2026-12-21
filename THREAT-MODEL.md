# THREAT-MODEL — talent-pulse-ai

Documento canônico: [`docs/THREAT-MODEL.md`](docs/THREAT-MODEL.md) (auditoria quíntupla 15/12/2026: um canônico só, sem divergência entre cópias).

Este repositório tem um canário de detecção (tripwire) plantado: https://canarytokens.com/static/images/jw9knr94xk78b9qb63hmo2mus/contact.php

## Catalogo de ameacas A57-A64 (baseline v2.17+, re-auditoria mecanica 15/12/2026)

Mapeamento honesto do catalogo autoritativo para a superficie deste
repositorio; cobertura absoluta nunca e declarada — gap vira item nomeado
com dono e prazo, e a auditoria recorrente mecanica re-verifica classe a
classe a cada rodada.

| Item | Aplicabilidade neste repo | Controle / evidencia |
|---|---|---|
| A57 catalogo autoritativo | Aplica: matriz viva neste THREAT-MODEL | Esta secao + auditoria recorrente mecanica |
| A58 ASVS por risco | Aplica na superficie web/API exposta | SAST, dependency review e testes no CI |
| A59 LLM/agente/MCP | Aplica onde houver IA/agente; sem superficie, N/A por superficie inexistente | Revisao de prompt/agencia registrada aqui quando a superficie existir |
| A60 KEV x inventario | Aplica: dependencias do repo | Alertas Dependabot abertos verificados a cada rodada |
| A61 SLSA/proveniencia | Aplica: artefatos e releases | SBOM no CI e actions pinadas por SHA |
| A62 superficies cloud/IoT/desktop | Aplica as superficies presentes; demais N/A por superficie inexistente | Trilha propria documentada quando a superficie existir |
| A63 humano/social/insider | Aplica: mantenedor unico | CODEOWNERS A70, canario A49 e branch protegida |
| A64 deteccao/resposta exercitada | Aplica | INCIDENT-RESPONSE, canario A49 e security.txt onde ha site |


## Elevacao 16/12/2026 — compose, frescor e testes
- Segredos do compose so via env obrigatoria (`:?`), sem credencial
  padrao; Postgres 16 pinado por digest (suportado, EOL 2028-11;
  Airflow 2.10.5 suporta ate o 16 — subir de major exige subir o
  Airflow junto, registrado como trilha, nao salto cego). Guardas
  automatizadas em tests/test_elevacao_2026_12_16.py.
- Frescor dos dados no dashboard: acima de 48h, aviso de dados
  desatualizados (metricas.frescor_dados) em vez de silencio.
- Coverage gate no CI + camadas da matriz (property/mutacao/
  performance/carga/a11y estatica/snapshot/backup-restore).

## TruffleHog historico (auditoria quintupla 21/12/2026, frente E4)

O schedule de segunda (run `50792182903`, HEAD `b23c0e99`) reprovou com
**verified=0, unverified=2** (detector URI): placeholders historicos de
fixture/compose (usuario/senha de exemplo; hosts `127.0.0.1`,
`example.com`, `host`, `postgres` interno e fixture de coleta), nenhum
segredo ativo, literal ja fora do HEAD. Correcao no padrao da frota
(docs-responde, 20/12): exclusao cirurgica so de `docker-compose.yml`,
`tests/test_adversario.py` e `tests/test_auditoria_13_12.py` em
`.trufflehog-exclude.txt` (`--exclude-paths`, `verified,unknown` segue
bloqueante no restante, sem `--exclude-detectors`, sem
`continue-on-error`), regressao nomeada
`tests/test_sem_uri_userinfo_literal.py` barrando o literal no HEAD e
Gitleaks seguindo cobrindo o repositorio inteiro sem allowlist. O
residual continua sendo o historico: apaga-lo exige reescrita de
historico publico, decisao nomeada do Manoel; ate la o estado e a
exclusao cirurgica registrada, nao conformidade por ressalva.
