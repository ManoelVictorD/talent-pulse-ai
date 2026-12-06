# Contribuindo — talent-pulse-ai

Obrigado por querer contribuir. Este é um projeto educacional que
coleta anúncios públicos de vagas e trata dados que podem conter dados
pessoais — por isso o bar é alto nas regras de coleta e de privacidade
abaixo, e elas não são opcionais. Leia `docs/architecture.md` antes de
mexer na coleta, no processamento ou no dashboard, e
`docs/privacidade-lgpd.md` antes de mexer em qualquer coisa que toque
os resumos das vagas.

## O que precisa saber antes

- **Coleta educada, sempre.** O coletor respeita o `robots.txt` do
  Infojobs (URLs bloqueadas viram marcador, nunca visita), usa
  pausas aleatórias entre requisições (2–5 s) e coleta no máximo 3
  páginas por padrão. Não remova nem afrouxe esses limites, não
  contorne o `robots.txt` e não transforme o projeto num crawler de
  larga escala (ver `SECURITY.md`).
- **Nunca commite dados nem segredos.** A pasta `data/` (Excel bruto
  e processado) e o `.env` estão no `.gitignore`. As chaves da Adzuna
  vivem só no `.env`; o `.env.example` contém só placeholders. Se
  uma chave vazar num commit, ela está comprometida para sempre — é
  preciso revogá-la, não apagar o commit.
- **Privacidade (LGPD) não é opcional.** Os resumos são
  desidentificados antes de salvar o dataset processado (Presidio
  quando disponível, fallback por regex). Não desligue a
  desidentificação, não publique o dataset bruto e não exponha dados
  pessoais no dashboard (os gráficos exibem agregados; a tabela exibe
  vagas individuais sem dados pessoais).
- **Acessibilidade (a11y) faz parte do produto.** Todo gráfico tem
  alternativa em texto (`texto_alternativo()` no dashboard,
  `data/resumo_graficos.txt` no `analise_dados.py`) e valores escritos
  nas barras (o número não depende só da cor). Não adicione gráfico
  sem a alternativa em texto correspondente.
- **O Presidio é opcional e isolado.** `presidio-analyzer` /
  `presidio-anonymizer` NÃO estão em `requirements.txt` (o motor é
  pesado e o CI o testa num job isolado, sem Selenium — ver
  `.github/workflows/ci.yml`, job `presidio`). Para usar o Presidio
  localmente, crie um venv separado (ver `docs/privacidade-lgpd.md`).
  Não o adicione ao `requirements.txt` sem discutir na issue/PR.

## Ambiente de desenvolvimento

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install pytest bandit        # ferramentas de teste/análise
cp .env.example .env             # só parâmetros operacionais; a chave
                                 # da Adzuna é opcional (sem ela a fonte
                                 # é pulada, nunca é erro)
```

> Para rodar só os testes de lógica, bastam `pandas`, `numpy`,
> `python-dotenv`, `beautifulsoup4`, `openpyxl` e `pytest` — `selenium`,
> `streamlit` e as libs de plotagem são stubadas em `tests/stubs.py`
> (nenhum teste abre navegador nem sobe o Streamlit).

## Testes

```bash
python -m pytest tests/ -q        # todos os testes
python -m pytest tests/test_privacidade.py -v   # um arquivo
node js/analytics.test.js         # teste do carregador de analytics
```

- **Todo comportamento novo vem com teste.** Funções puras (matcher
  de tecnologias, classificação de nível/modalidade, desidentificação,
  retenção, métricas) são testáveis sem rede, sem navegador e sem o
  Streamlit — use essa propriedade.
- Não quebre os testes existentes. Se um teste precisa mudar, o motivo
  vai no commit (e, se for mudança de comportamento, no CHANGELOG).
- Cobertura mínima esperada: a lógica de decisão (matcher, nível,
  modalidade), a desidentificação (regex e Presidio), a retenção, o
  `robots.txt` e os limites do dashboard (slider, frame vazio).

## Análise estática (o CI roda tudo isso)

```bash
bandit -r . -ll                  # 0 issues em medium+ (ver CI)
node --check js/analytics.js     # sintaxe do carregador de analytics
```

- Bandit, Semgrep, CodeQL e Gitleaks rodam em CI a cada push/PR.
  Um `# nosec` precisa de justificativa no comentário.
- **Não** desative uma regra de segurança para "facilitar" — discuta
  na PR.

## Estilo de código

- Python 3.11+, type hints nos módulos novos, docstrings em pt-BR
  (o projeto é documentado em português).
- Módulos por responsabilidade: coleta, processamento, análise,
  privacidade, dashboard, fontes de API — não misture decisão com
  rede. Funções puras onde for possível (é o que torna o código
  testável).
- Logs: nunca inclua valores de segredos nem dados pessoais
  (o `.env` é só parâmetro operacional, mas a chave da Adzuna não
  pode aparecer em log, nem por engano).
- Timestamps: use `datetime` com timezone quando houver data
  (`data_coleta` é `datetime` com `errors="coerce"` no dashboard);
  nunca introduza datetime naive onde se espera data de coleta.

## Como propor uma mudança

1. Abra uma issue descrevendo o problema ou a ideia (o que muda, por
   quê, e o que pode quebrar).
2. Faça a mudança numa branch e abra um PR para a `main`, com:
   - descrição do que muda e do porquê;
   - testes novos/ajustados passando (`pytest`);
   - entrada no `CHANGELOG.md` (seção Unreleased);
   - atualização do `docs/architecture.md` se a mudança for
     arquitetural (novo módulo, novo fluxo, nova decisão) e do
     `README.md` se mudar como o projeto é usado.
3. O PR só é aceito com o CI verde (testes, Presidio, Bandit,
   Semgrep, CodeQL, Gitleaks).

## O que NÃO será aceito

- Remoção do respeito ao `robots.txt`, dos delays entre requisições
  ou do limite de páginas da coleta.
- Remoção ou afrouxamento da desidentificação (LGPD) ou da retenção.
- Commit com segredo, `.env` ou qualquer arquivo de `data/`.
- Gráfico novo sem alternativa em texto (a11y).
- Dependência nova sem justificativa (o projeto é deliberadamente
  leve; o Presidio é opcional por decisão — ver acima).
- Código que coleta com login, contorna bloqueio do site ou usa a
  chave da Adzuna para outro fim que não a busca de vagas.

## Reportando vulnerabilidades

Não abra issue pública. Siga `SECURITY.md` (GitHub Security Advisories).
