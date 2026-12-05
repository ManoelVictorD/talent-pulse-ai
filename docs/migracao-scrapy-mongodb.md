# Caminho para Scrapy + MongoDB com dedup (documentação, não reescrita)

**Data:** 2026-12-05 (P1)
**Status:** documento de migração. O pipeline atual (Selenium +
Excel) continua como está — esta é a rota quando o volume ou a
fragilidade do scraper atual justificar a troca.

## Por que migrar (um dia)

- **Volume:** hoje são ~60 vagas/coleta (3 páginas do Infojobs) ou
  ~240 das APIs. O teto do Excel + Selenium chega com paginação maior
  ou mais fontes.
- **Robustez:** o scraper atual depende de classes CSS do Infojobs
  (que já mudaram antes — ver o bug `class_` corrigido em P1) e de um
  Chrome real. Scrapy é feito para isso: seletores, paginação,
  retentativas e respeito a robots.txt como primitivas.
- **Dedup de verdade:** hoje a dedup é por link em memória, por
  execução. Com MongoDB, a dedup é persistente (índice único) entre
  execuções — a mesma vaga nunca entra duas vezes, mesmo coletada em
  dias diferentes.

## Arquitetura alvo

```
Infojobs / APIs de empregos
        │  Scrapy (spiders, um por fonte)
        ▼
Item Pipeline: limpeza → validação → desidentificação (privacidade.py)
        │  dedup por índice único
        ▼
MongoDB: coleção `vagas` (um documento por vaga)
        │  processamento_dados.py lê do Mongo (em vez do Excel bruto)
        ▼
Excel processado → análise → dashboard (inalterados)
```

## Modelo de dados (coleção `vagas`)

```python
{
    "_id": ObjectId(...),
    "link": "https://www.infojobs.com.br/...",   # único (índice)
    "titulo": "Desenvolvedor Python",
    "empresa": "Empresa A",
    "localizacao": "São Paulo",
    "resumo": "...",                              # já desidentificado
    "fonte": "infojobs",                          # ou arbeitnow/adzuna/aidevjobs
    "data_coleta": ISODate("2026-12-05T09:00:00Z"),
    "hash_conteudo": "sha256(titulo+empresa+resumo)",  # detecta republicação alterada
}
```

## Dedup (o ponto central)

1. **Índice único em `link`:**
   `db.vagas.createIndex({ "link": 1 }, { unique: true })`.
   Inserção duplicada levanta `DuplicateKeyError` — o pipeline ignora
   (não é erro, é a dedup funcionando).
2. **Hash de conteúdo:** se o link já existe mas o `hash_conteudo`
   mudou, a vaga foi republicada com texto alterado — atualizar o
   documento (upsert) em vez de duplicar.
3. **Normalização antes do hash:** o `link` passa por `urljoin` +
   remoção de parâmetros de rastreamento (`utm_*`, `fbclid`) — o mesmo
   anúncio com URLs diferentes não vira duas vagas. (Hoje, no Excel,
   isso não existe: dois links com `utm` diferente são duas linhas.)

## Spiders (um por fonte, mesma interface dos coletores atuais)

- `infojobs.py`: herda o comportamento de `coleta_dados.py`
  (robots.txt, paginação, detalhe por vaga). Selenium continua
  necessário aqui (o Infojobs renderiza via JS) — via
  `scrapy-selenium` ou `scrapy-playwright`, não via Chrome manual.
- `arbeitnow.py`, `aidevjobs.py`, `adzuna.py`: portam os clientes de
  `fontes_api.py` (JSON direto, sem navegador).

## Item Pipeline (ordem)

1. `LimpezaPipeline`: normaliza espaços, remove HTML restante.
2. `DesidentificacaoPipeline`: reutiliza `privacidade.py`
   (`desidentificar_texto`) — o dado pessoal nunca chega ao banco.
3. `ValidacaoPipeline`: descarta itens sem título/link (o equivalente
   ao `if` de `coleta_dados.py`).
4. `MongoPipeline`: upsert por `link` + `hash_conteudo`.

## Migração em etapas (sem big-bang)

1. Subir MongoDB local (`docker run mongo:7`) + criar o índice único.
2. Escrever o spider da Arbeitnow primeiro (fonte JSON, sem Selenium)
   e validar a dedup contra o Excel atual.
3. Portar os demais coletores; manter o Excel bruto como saída
   paralela por 2 semanas (comparar contagens).
4. Trocar a leitura do processamento para o Mongo; o Excel bruto vira
   export, não fonte.
5. Desligar o Selenium manual quando o spider do Infojobs estiver
   estável (manter `coleta_dados.py` como referência, não apagar).

## O que NÃO fazer nesta migração

- Não reescrever `processamento_dados.py` (o matcher de tecnologias,
  nível e modalidade já é testado e correto) — só muda a origem dos
  dados.
- Não expor o MongoDB na internet (bind local, autenticação, sem
  porta pública) — dados com PII, mesmo desidentificados.
- Não coletar mais páginas só porque ficou fácil: o limite de 3
  páginas e os delays educados continuam (robots.txt + termos).
