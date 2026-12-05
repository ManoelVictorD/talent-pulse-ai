# Fontes de dados — APIs de empregos + scraping (fallback)

**Data:** 2026-12-05 (P1)
**Código:** `fontes_api.py` · **config:** `config.py` (seção "Fontes de dados via API")

## Decisão

O projeto coletava vagas só por raspagem do Infojobs (Selenium +
Chrome). Desde P1, a ordem é **APIs primeiro, scraper como fallback**:
`coleta_dados.main()` tenta as APIs e só abre o navegador quando
nenhuma API devolve vagas. Motivos: dados estruturados (sem depender
do layout HTML do site), sem navegador (mais rápido e mais estável) e
cobertura maior que as 3 páginas do Infojobs.

Nada foi removido: o scraper continua inteiro e é o fallback automático.

## Fontes (verificadas em 2026-12-05)

| Fonte | Auth | Endpoint | Páginas | Observações |
|---|---|---|---|---|
| Arbeitnow | nenhuma | `https://www.arbeitnow.com/api/job-board-api` | 300/pág. | Sem busca por palavra-chave no servidor — o filtro é feito no cliente (`fontes_api.py`). Europa/ATS. Uso pessoal, não comercial; link de volta apreciado. |
| AI Dev Jobs | nenhuma (leitura pública) | `https://aidevboard.com/api/v1/jobs` | 50/pág. | Só vagas de IA/ML. Throttle por IP/hora; chave gratuita opcional. `q=developer` por padrão. |
| Adzuna | **chave gratuita** (`app_id` + `app_key`) | `https://api.adzuna.com/v1/api/jobs/br/search/{página}` | 50/pág. | **Correção ao plano original: NÃO é sem chave.** Cadastro gratuito em developer.adzuna.com; sem as chaves a fonte é pulada com aviso. Brasil (`br`), `what=desenvolvedor software`. Limite do plano gratuito: ver o portal. |

Verificação ao vivo em 2026-12-05 (nesta VM): Arbeitnow devolveu 300
vagas/página; AI Dev Jobs 50/página; a coleta real trouxe **239 vagas
(189 Arbeitnow + 50 AI Dev Jobs)**; Adzuna pulada sem chaves, como
projetado. O pipeline completo (processamento + análise) rodou sobre
esses dados.

## Esquema comum

Todas as fontes devolvem o esquema do dataset bruto
(`config.COLUNAS_BRUTAS` + `fonte`): `titulo, empresa, localizacao,
link, resumo, data_coleta, fonte`. A coluna `fonte` registra a origem
(`infojobs`, `arbeitnow`, `adzuna`, `aidevjobs`) — proveniência dos
dados. Processamento, análise e dashboard não distinguem a origem.

Detalhes de normalização:

- **Arbeitnow:** `description` vem em HTML (às vezes com o HTML
  escapado — `&lt;span ...&gt;`); `_limpar_html` desfaz o escape antes
  de extrair o texto, senão os atributos (ex.: `data-ccp-props` com
  IDs numéricos) sobrevivem como texto. `created_at` é Unix (string).
  `remote` é string (`"True"`/`"False"`).
- **AI Dev Jobs:** `description` é texto puro; `apply_url` tem
  preferência sobre `url` (a ficha no board).
- **Adzuna:** `company.display_name`, `location.display_name`,
  `redirect_url`; `description` pode conter HTML.

## Configuração (.env)

```bash
TALENTPULSE_USAR_APIS=true            # false = só o scraper
TALENTPULSE_FONTES_API=arbeitnow,aidevjobs,adzuna
TALENTPULSE_API_TIMEOUT=20             # segundos por requisição
TALENTPULSE_API_MAX_PAGINAS=1          # páginas por fonte
TALENTPULSE_ADZUNA_APP_ID=             # cadastro gratuito (Adzuna)
# TALENTPULSE_ADZUNA_APP_KEY=            # chave do cadastro gratuito (Adzuna)
TALENTPULSE_ADZUNA_PAIS=br
TALENTPULSE_ADZUNA_CONSULTA="desenvolvedor software"
TALENTPULSE_AIDEVJOBS_CONSULTA=developer
```

## Robustez

- Cada fonte falha sozinha: erro de rede/HTTP/JSON devolve lista
  vazia com aviso; as demais continuam.
- Sessão com retentativas (3 tentativas, backoff 1s/2s) para GET —
  o egress da VM fecha conexões de forma intermitente.
- **User-Agent das APIs:** `talent-pulse-ai/1.0` (curto). O User-Agent
  completo de `config.py` (com `+https://...`) é rejeitado pelo proxy
  de egresso desta VM — a conexão é fechada antes da resposta
  (verificado em 2026-12-05). O UA do scraper (Selenium/Chrome) não
  passa por aqui e continua o de `config.py`.
- Dedup por `link` entre fontes (`dedup_por_link`); o processamento
  ainda remove duplicatas por título+empresa+localização+link.

## Uso

```bash
python fontes_api.py      # só as APIs; salva data/vagas_infojobs_brutas.xlsx
python coleta_dados.py    # APIs primeiro; scraper se as APIs zerarem
```

## Limites conhecidos

- A Arbeitnow é Europa/ATS: poucas vagas brasileiras e o filtro por
  palavra-chave é aproximado (título + descrição).
- A AI Dev Jobs só tem vagas de IA/ML — não cobre todo o mercado de
  desenvolvimento de software.
- A Adzuna exige cadastro (gratuito) e tem limite de chamadas no
  plano gratuito; sem chaves, não há dados brasileiros das APIs —
  o scraper do Infojobs continua sendo a fonte brasileira principal.
