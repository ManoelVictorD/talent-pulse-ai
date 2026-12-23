# Runbook de operação: TalentPulse AI: Análise Dinâmica de Vagas de Desenvolvedor Software

Procedimento derivado do README, dos workflows em `.github/workflows/`,
de `docs/SLO.md` e de `docs/ROLLBACK.md` deste repositório (ESP-20,
resolução 23/12/2026). Nada aqui foi inventado: sem endpoint, contato
ou etapa que o repositório não tenha.

## Escopo

O TalentPulse AI é um projeto de análise de dados que automatiza a coleta, o processamento e a visualização de vagas de emprego para desenvolvedores de software. A coleta usa APIs públicas de empregos (Arbeitnow, AI Dev Jobs e Adzuna) e, como fallback, web scraping no Infojobs. Desenvolvido com Python, ele fornece insights valiosos sobre as tendências do mercado de trabalho, tecnologias mais demandadas, níveis de experiência e modalidades de contratação.

## Subida local

```bash
pip install -e .
python -m pytest -q
docker compose up --build
```

Os comandos são os scripts reais do repositório; o detalhe de cada um
está no `README.md`. Segredo nunca vai para o repositório nem para
issue pública.

## Publicação

Push na branch principal dispara os workflows: `canary-trava.yml`, `ci.yml`, `dependency-review.yml`, `fuzz.yml`, `pre-commit.yml`, `release.yml`, `scorecard.yml`, `secret-scan.yml`, `socket.yml`, `uptime.yml`. Não ha workflow de Pages neste repositório: quem opera sobe o serviço ou o aplicativo no próprio ambiente. Não publique com CI vermelho; correção entra pelo fluxo normal.

## Saúde e verificação

Objetivo: demonstração/serviço disponível e íntegro; orçamento de erro mensal de 1% das verificações de uptime (quando há uptime). Detecção: workflow de uptime/console do CI; falha abre alerta e só fecha com recuperação verificada, nunca por silêncio. Recuperação: rollback pela release anterior (docs/ROLLBACK.md); dado local do usuário não é tocado pela recuperação. Confira também a demonstração ou o serviço abrindo, o console
limpo e a suíte verde no commit publicado. Falha de uptime só fecha
com recuperação verificada, nunca por silêncio.

## Incidente

- Registre o observado, o commit em produção e o horário antes de
  corrigir. Correção entra pelo fluxo normal, com CI verde, nunca por
  edição direta no artefato publicado.
- Dado ou resultado errado: reproduza com a entrada informada e
  corrija a regra ou a base com fonte e data, registrando no
  `CHANGELOG.md`.
- Vulnerabilidade ou segredo exposto nunca vai para issue pública:
  siga o canal privado de `SECURITY.md`.
- Roteiro geral em `docs/INCIDENT-RESPONSE.md`.

## Rollback

- Identifique a última release/tag boa (GitHub Releases).
- Restaure o artefato dela (Pages: redeploy do commit da tag; serviço: imagem/binário da release) sem tocar dado do usuário.
- Verifique: demonstração abrindo, console limpo, suíte verde no commit restaurado.
- Registre causa e correção no CHANGELOG antes de nova release. Drill: exercitar este roteiro a cada release maior.
- Registre causa e correção no `CHANGELOG.md` antes de nova release.
- Exercite este roteiro a cada release maior, como pede
  `docs/ROLLBACK.md`.

## Contatos e papéis

- Mantenedor: conta `ManoelVictorD` no GitHub, dona do repositório.
- Dúvida de uso e bug: templates de issue do repositório, sem dado
  pessoal nem segredo, conforme `SUPPORT.md`.
- Segurança: somente o relato privado descrito em `SECURITY.md`.
- Não ha plantão, telefone nem e-mail de suporte publicados neste
  repositório; não prometa prazo fora de `SUPPORT.md` e `docs/SLO.md`.
