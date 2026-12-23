# Política de Segurança — TalentPulse AI

## Versões suportadas

| Versão | Suportada |
| ------ | --------- |
| `main` (estado atual) | ✅ |
| Commits anteriores ao `main` | ❌ — atualize para o `main` antes de relatar |

O projeto é mantido por uma pessoa (o autor) e não tem releases
versionadas; a única linha suportada é o `main` atual. Se você usa uma
cópia antiga, atualize-a antes de relatar um problema — ele pode já
estar corrigido.

## Como relatar uma vulnerabilidade

**Não abra uma issue pública.** Vulnerabilidades de segurança nunca devem
ser relatadas em issues, discussões ou pull requests públicos.

Relate de forma privada, pela aba **Security** do repositório, usando
**GitHub Security Advisories**:

1. Acesse https://github.com/ManoelVictorD/talent-pulse-ai/security/advisories
2. Clique em **New draft security advisory**.
3. Descreva o problema com o máximo de detalhe: o que acontece, onde
   (arquivo/linha, se souber), como reproduzir e qual o impacto estimado.
4. Se possível, indique uma correção ou mitigação.

Se você não tiver acesso à aba Security (repositórios privados ou
permissões), use o contato do autor no perfil do GitHub
(https://github.com/ManoelVictorD) e informe que se trata de um relato
privado de segurança.

### O que acontece depois do relato

- **Confirmação de recebimento em até 72 horas.**
- O relato é avaliado e, se confirmado, corrigido no `main` (e, quando
  fizer sentido, com um advisory publicado no GitHub).
- Você será creditado no advisory, salvo se preferir permanecer anônimo.
- Não há programa de recompensa (bug bounty): o projeto é pessoal e sem
  fins comerciais.

## Resposta a incidentes

Quando um incidente de segurança é detectado (vazamento da chave
Adzuna ou do Fernet do Airflow, acesso indevido ao painel, dataset
adulterado, uso indevido da conta), o operador segue estes passos,
nesta ordem:

1. **Quem:** o operador do projeto (quem roda a coleta) conduz a
   resposta; se mais alguém tiver acesso à máquina, avise-o.
2. **Conter:** revogue o segredo vazado imediatamente — Adzuna:
   gere outra chave no painel do provedor e atualize o `.env`;
   Fernet do Airflow: gere outra chave e re-criptografe as
   credenciais do Airflow. Pare a coleta (`docker compose down`
   ou o processo local) até entender o alcance.
3. **Prazo:** conter em até 24 h; avaliar o alcance (quais dados
   foram tocados) em até 72 h.
4. **Comunicar:** se o incidente expuser dado pessoal de terceiros
   (ex.: dataset com dado não desidentificado publicado), avaliar
   a comunicação à ANPD e aos titulares conforme a LGPD, art. 48.
5. **Registrar:** anotar o incidente (data, o que aconteceu, o
   que foi contido, o que foi comunicado) e revisar o que falhou
   para não se repetir — ex.: segredo vazado vira rotação de
   segredo e revisão de quem tinha acesso ao `.env`.

## Escopo

### O que este projeto é (e o que não é)

O TalentPulse AI é um projeto pessoal e educacional: coleta anúncios
públicos de vagas no Infojobs, extrai tecnologias/nível/modalidade com
um extrator por palavras-chave e exibe um painel Streamlit local. Não há
servidor em produção, autenticação, contas de usuário, pagamentos ou
armazenamento em nuvem. A superfície de ataque é pequena — e é assim por
desenho.

### Dados raspados e LGPD

- **O que é coletado:** anúncios públicos de vagas — título, empresa,
  localização, link e descrição. Não há login no site coletado e nenhuma
  credencial é usada.
- **Dados pessoais:** a descrição de uma vaga pode conter dados pessoais
  (ex.: nome ou e-mail do recrutador no texto do anúncio). Esses dados
  ficam **somente em arquivos locais** (`data/`, pasta ignorada pelo
  Git), sem publicação, compartilhamento ou envio a terceiros. Não há
  tratamento de dado pessoal sensível (LGPD, art. 11).
- **Retenção e exclusão:** os dados permanecem na máquina do operador
  enquanto os arquivos existirem; a exclusão é a remoção dos arquivos
  `data/vagas_infojobs_brutas.xlsx` e
  `data/vagas_infojobs_processadas.xlsx`. Não há retenção em servidor.
- **Base legal (uso pessoal/educacional):** os dados são públicos e o
  tratamento é local, sem divulgação. Se o projeto passar a publicar ou
  compartilhar os dados coletados, a base legal e a minimização devem ser
  reavaliadas antes.

### Conformidade com robots.txt

O coletor verifica o `robots.txt` do Infojobs (`urllib.robotparser`)
antes de acessar cada URL (lista e detalhes) e não visita URLs
bloqueadas — hoje, `/detailvacancy.aspx` (página de detalhes legada).
O User-Agent se identifica (`talent-pulse-ai/1.0 ...`) e a coleta usa
pausas aleatórias entre requisições para não sobrecarregar o site.
Contornar o `robots.txt` (forçar o acesso a URLs bloqueadas) é uma
violação desta política: se você encontrar um caminho que o faça,
relate-o como vulnerabilidade em vez de usá-lo.

### Segredos e credenciais

- **Não há segredos neste projeto.** Não existe senha, token, chave de
  API ou credencial de qualquer tipo no código, nos exemplos ou na
  documentação. As variáveis de ambiente (`.env`) são só parâmetros
  operacionais (URL, limites, delays, User-Agent, nível de log).
- `.env` e variantes são ignorados pelo Git (`.gitignore`); `.env.example`
  contém apenas valores comentados, sem nenhum valor real.
- Se você encontrar algo que pareça um segredo no repositório ou no
  histórico, relate-o por advisory privado — mesmo que seja um falso
  positivo, é melhor verificar.

### Dependências

- 14 pins em `requirements.txt` (12 dependências diretas do projeto
  + Pillow e urllib3, pinados como transitivas — ver o comentário no
  arquivo), idênticos aos do `requirements.lock`; o pip-audit audita
  o lock, que é o conjunto testado/embarcado. O Dependabot
  verifica atualizações semanalmente (pip + GitHub Actions + Docker) e
  o CI roda Bandit, Semgrep, CodeQL (security-extended), pip-audit,
  Gitleaks e Trivy a cada push e pull request
  (`.github/workflows/ci.yml`).
- **GHSA-rr9w-vmjp-9cg9 (Pillow, 2026-12-22):** o advisory afeta
  Pillow até 13.0.0 (divisão e módulo do `ImageMath` com operando -1
  sobre imagem de modo `I` de TIFF forjado, derrubando o processo) e
  em 2026-12-22 não há versão corrigida publicada: 13.0.0 é a última
  no PyPI e o alerta do Dependabot traz `first_patched_version`
  nulo. Downgrade reabriria dezenas de CVEs já corrigidos e pin de
  commit de desenvolvimento quebraria o lock com hashes e o build
  Docker. Mitigação aplicada: nenhum módulo do projeto importa
  `PIL` (o Pillow é só transitivo de matplotlib, wordcloud e
  streamlit), com guarda executável em
  `tests/test_pillow_imagemath_guard.py` reprovando qualquer uso de
  `PIL`/`ImageMath`; o pip-audit ignora só este advisory e o script
  `scripts/check_pillow_patch_disponivel.py` reprova o CI assim que
  sair Pillow mais novo, até o pin subir e o ignore ser removido. O
  alerta do Dependabot foi dispensado como código não usado, com
  esta justificativa.
- Nenhuma dependência executa código remoto arbitrário em tempo de
  execução; o acesso de rede do projeto em execução é ao Infojobs e
  às APIs de vagas (coleta). O ChromeDriver é pinado
  (`TALENTPULSE_CHROMEDRIVER_PATH`) ou resolvido pelo Selenium
  Manager offline — nenhum binário é baixado em runtime por padrão.

### Dashboard Streamlit (limitações conhecidas, 2026-12-06)

- O Streamlit **não permite headers de segurança customizados**
  (CSP, HSTS, `X-Content-Type-Options`) nas respostas — limitação
  da plataforma, não do projeto. Compensação: o dashboard é local
  (não publicado), sem login e sem dado de usuário; as proteções
  configuráveis estão travadas em `.streamlit/config.toml`
  (XSRF ligada, upload limitado a 10 MB, telemetria desligada).
- Rate limiting não se aplica: não há login nem API pública — o
  servidor é local, de um usuário. A coleta externa já tem delays
  educados, `robots.txt` e timeout (`TALENTPULSE_API_TIMEOUT`, 20 s).
- CORS: sem API cross-origin; o dashboard só serve o próprio HTML.

## Fora de escopo (não são vulnerabilidades)

- O site coletado mudar o layout e a coleta parar de encontrar vagas
  (falha funcional, não de segurança).
- A ausência de autenticação no dashboard Streamlit: ele é um painel
  local de um usuário, não um serviço publicado. Se você publicar o
  painel na internet sem autenticação, o risco é seu — avalie antes.
- Relatos sem prova de impacto (varreduras automatizadas genéricas sem
  demonstração de exploração neste repositório).
- Problemas em dependências de terceiros sem um caminho de exploração
  neste projeto (relate ao mantenedor da dependência).
