# Analytics e monitoramento de uptime — talent-pulse-ai

Status (P3, 2026-12-06): **desativado por padrão — nada é medido hoje**.
Não existe instância auto-hospedada de Plausible/Umami, e a regra de custo
zero proíbe assinar o cloud pago. Este documento registra o que já está
pronto (o carregador com flag) e o que falta para ligar a medição.

## O que existe hoje

- `js/analytics.js` — carregador de analytics com flag de configuração,
  no mesmo padrão do `meu-portfolio` e do `site-lafaiat` (só muda a
  configuração por site). Com a configuração padrão (`enabled: false`)
  ele é **inerte**: não injeta script nenhum, não faz nenhuma
  requisição, não envia nada.
- O carregador só injeta o script quando a configuração está completa
  **e** válida: `enabled: true`, provedor `plausible` ou `umami`,
  `scriptUrl` em HTTPS e `siteId` preenchido. Qualquer outro estado
  (campo vazio, HTTP, provedor desconhecido) = nada é carregado.
- Cobertura por testes: `js/analytics.test.js` (roda com o Node puro,
  sem npm nem jsdom: `node js/analytics.test.js`) cobre a flag com
  documento falso — desligado por padrão, Plausible e Umami válidos, e
  os casos inválidos (HTTP, `siteId` vazio, provedor desconhecido, URL
  `javascript:`).
- **O dashboard NÃO carrega este arquivo hoje.** O dashboard é
  Streamlit (`dashboard_app.py`) e o Streamlit não permite injetar
  scripts arbitrários na página — não há onde ligar o carregador sem
  um componente customizado, e isso não foi feito (fora de escopo: o
  dashboard roda só local, sem público a medir). O carregador existe
  pronto para uma futura página estática do projeto (ex.: uma landing
  page pública do TalentPulse AI); quando ela existir, basta incluí-lo
  antes do `</body>` e seguir a ativação abaixo.

## Como ativar (quando houver uma instância auto-hospedada)

Plausible e Umami são analytics **sem cookies e sem dados pessoais**
(é o ponto: amigáveis à LGPD — nada de Google Analytics). Os dois têm
edição auto-hospedável gratuita; subir um deles é pré-requisito.

1. **Subir a instância** (num servidor próprio ou VPS — custo zero de
   licença; o servidor em si é decisão à parte):
   - Plausible Community Edition — guia em
     <https://plausible.io/self-hosted-web-analytics> e repositório em
     <https://github.com/plausible/community-edition> (Docker Compose).
   - Umami — guia de instalação (Docker + PostgreSQL) em
     <https://docs.umami.is/docs> e repositório em
     <https://github.com/umami-software/umami>.
2. **Criar o site no painel** da instância e anotar:
   - Plausible: o domínio público do dashboard quando ele for
     publicado (hoje ele roda só local, em `http://localhost:8501` —
     sem domínio público, não há site a criar) e a URL do script
     (`https://<sua-instancia>/js/script.js`).
   - Umami: o website-id (UUID) e a URL do script
     (`https://<sua-instancia>/script.js`).
3. **Editar só o `CONFIG`** no topo de `js/analytics.js`:
   `enabled: true`, `provider`, `scriptUrl` e `siteId` com os valores
   do passo 2. Nada mais precisa mudar.
4. **Incluir o carregador na página estática** (quando ela existir):
   `<script src="js/analytics.js"></script>` antes do `</body>`.
5. **Testar**: abrir a página, confirmar no painel que as visitas
   aparecem e conferir no DevTools que só há requisições para a
   instância configurada (nenhum terceiro novo).
6. **Se um dia houver CSP**: liberar a origem da instância no
   `script-src` (hoje o projeto não tem CSP — o dashboard é local).

## Por que Plausible/Umami (LGPD)

- Sem cookies, sem fingerprinting, sem dado pessoal; IP anonimizado.
- Os dados ficam na instância própria — nada é enviado a terceiro.
- É o mesmo padrão adotado no `meu-portfolio` e no `site-lafaiat`
  (o carregador é o mesmo; só muda a configuração por site).
- Coerente com o resto do projeto: os dados de vagas são
  desidentificados antes de qualquer exibição (ver
  `docs/privacidade-lgpd.md`) — medir visitas com um analytics que
  coleta dado pessoal seria contraditório.

## Monitoramento de uptime

**Status: sem instância ainda — nada é monitorado hoje.** A abordagem
definida (mesmo tratamento do analytics: documentar agora, ligar
quando houver onde hospedar):

- **Ferramenta:** [Uptime Kuma](https://github.com/louislam/uptime-kuma)
  (open-source, auto-hospedado, gratuito — vem do `awesome-selfhosted`).
  Subida com Docker, conforme o README do projeto:
  `docker run -d --restart=always -p 3001:3001 -v uptime-kuma:/app/data --name uptime-kuma louislam/uptime-kuma:2`
- **O que monitorar quando existir:** a URL pública do dashboard
  (quando ele for publicado — hoje só existe `http://localhost:8501`,
  que um monitor externo não alcança) e, se o Airflow for publicado,
  a UI em `http://localhost:8080`. Monitorar a cada 60 s, com alerta
  (e-mail ou webhook) quando ficar fora do ar.
- **O que já existe localmente (não é uptime público):** o
  `docker-compose.yml` do Airflow já tem `healthcheck` no webserver e
  no scheduler (`curl http://localhost:8080/health`); o `Dockerfile`
  do dashboard tem `HEALTHCHECK` no endpoint `/_stcore/health` do
  Streamlit. São verificações de saúde do container, não monitoramento
  com alerta — não confundir com o Uptime Kuma.
- **O que NÃO fazer:** não assinar monitor pago (regra de custo zero)
  e não apontar nenhum monitor para uma URL que não existe (nem
  `localhost`, que só existe na máquina do operador).

## O que NÃO fazer

- Nunca apontar `scriptUrl` para um endpoint que não existe (a página
  passaria a gerar erro de rede em todas as visitas).
- Nunca assinar plano pago de Plausible/Umami ou de uptime para
  "resolver rápido" — a decisão é auto-hospedar ou manter desligado.
- Nunca tentar injetar o carregador no dashboard Streamlit com
  `unsafe_allow_html` ou componente customizado só para "ligar o
  analytics" — o dashboard é local e sem público; medir ali não mede
  nada e adiciona superfície de ataque.
