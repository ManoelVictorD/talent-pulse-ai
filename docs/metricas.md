# Métricas do pipeline (Prometheus + Grafana) — talent-pulse-ai

**Data:** 2026-12-06 (P3)
**Código:** `metricas.py` · **config:** `config.py` (seção "Métricas")

## O problema

O pipeline é batch: roda 1x/dia (Airflow, 06:00) ou sob demanda
(`executar_fluxo.*`) e termina. Não há processo de longa duração para
o Prometheus raspar — por isso **não existe endpoint `/metrics`**
neste projeto (não há servidor onde ele caberia: o dashboard é
Streamlit local e o pipeline morre ao terminar). Sem métricas, a
única forma de saber se a coleta de ontem funcionou é ler os logs.

## O que é feito

`python metricas.py --resumo` lê o Excel processado e escreve
`data/metrics.prom` no formato de exposição do Prometheus (linhas
`# HELP` / `# TYPE` + valores). O arquivo é o snapshot do último run;
o histórico vive no Prometheus, não aqui. A escrita é atômica
(arquivo temporário + `os.replace`).

### Métricas emitidas

| Métrica | Tipo | O que mede |
|---|---|---|
| `talentpulse_vagas_processadas` | gauge | Vagas no dataset processado (último run). |
| `talentpulse_vagas_por_fonte{fonte}` | gauge | Vagas por fonte (`infojobs`, `arbeitnow`, `adzuna`, `aidevjobs`). |
| `talentpulse_vagas_por_nivel{nivel}` | gauge | Vagas por nível de experiência. |
| `talentpulse_vagas_por_modalidade{modalidade}` | gauge | Vagas por modalidade de trabalho. |
| `talentpulse_execucao_status{etapa}` | gauge | Status da última execução (1 = ok, 0 = erro). |
| `talentpulse_execucao_duracao_segundos{etapa}` | gauge | Duração da etapa, quando informada (`--duracao-segundos`). |
| `talentpulse_execucao_ultima_timestamp` | gauge | Timestamp Unix da última execução que gerou métricas. |

Só a biblioteca padrão: nenhuma dependência nova (o pandas só é
importado dentro de `resumo_execucao`, para ler o Excel).

### Onde o `--resumo` roda

- **Airflow:** a DAG `talentpulse_pipeline` tem a tarefa `metricas`
  por último (depois de `analise`). Se a análise falhar, a tarefa não
  roda — a visibilidade da falha vem do próprio Airflow.
- **Fluxo manual:** `executar_fluxo.sh` / `.bat` rodam o `--resumo`
  ao final, como passo **não-fatal** (se a geração falhar, o fluxo já
  concluiu; só há um aviso no log).

### Uso manual

```bash
python metricas.py --resumo [--status ok|erro] [--duracao-segundos N] [--push]
python metricas.py --etapa coleta --status ok --duracao-segundos 42 --vagas 239
python metricas.py --resumo --arquivo /tmp/outro.prom   # outro caminho
```

Sem o Excel processado, o `--resumo` falha com erro claro ("rode o
processamento antes de gerar as métricas") e exit 1.

## Como ligar o Prometheus (quando houver onde hospedar)

**Status: sem instância ainda — as métricas são só um arquivo local
hoje.** O padrão para batch é o textfile collector do node_exporter:

1. **Subir Prometheus + node_exporter** (auto-hospedados, gratuitos —
   o servidor em si é decisão à parte; custo zero de licença).
2. **Apontar o textfile collector** para a pasta do `.prom` no host
   onde o pipeline roda:
   `node_exporter --collector.textfile.directory=/caminho/para/data`
   (o arquivo precisa estar no mesmo host do node_exporter — é um
   arquivo local, não uma URL).
3. **Scrape no `prometheus.yml`** (o node_exporter já expõe as
   métricas do textfile junto com as do host):
   ```yaml
   scrape_configs:
     - job_name: talentpulse
       static_configs:
         - targets: ['localhost:9100']   # node_exporter do host do pipeline
   ```
4. **Grafana:** apontar para o Prometheus como datasource e montar
   os painéis (sugestões abaixo). Não há dashboard JSON versionado
   aqui — os painéis dependem da instância e do datasource, e não
   existe instância hoje.

### Alternativa — Pushgateway (opcional)

Se o host do pipeline não for o mesmo do Prometheus, o Pushgateway
resolve (o job empurra em vez de ser raspado):

```bash
# .env
TALENTPULSE_PUSHGATEWAY_URL=http://localhost:9091
# e rode com --push (a DAG não usa --push por padrão)
python metricas.py --resumo --push
```

Sem a URL configurada, `--push` só avisa e não falha (o `.prom`
continua sendo escrito). Atenção: o Pushgateway guarda o último valor
enviado para sempre — um job que para de rodar continua parecendo
"ok" no último valor; o `talentpulse_execucao_ultima_timestamp`
existe para detectar isso (se o timestamp não avança, o pipeline
não rodou). Por isso o textfile é o padrão, e o Pushgateway é a
alternativa.

## Painéis sugeridos no Grafana

| Painel | Query (PromQL) / ideia |
|---|---|
| Vagas processadas (último run) | `talentpulse_vagas_processadas` (stat) |
| Vagas por fonte | `talentpulse_vagas_por_fonte` (barra empilhada) |
| Vagas por nível / modalidade | `talentpulse_vagas_por_nivel`, `talentpulse_vagas_por_modalidade` |
| Status da última execução | `talentpulse_execucao_status` (1 = ok, 0 = erro; alerta se 0) |
| Pipeline rodou hoje? | `time() - talentpulse_execucao_ultima_timestamp < 86400` (alerta se o timestamp não avança há mais de 1 dia) |
| Duração da execução | `talentpulse_execucao_duracao_segundos` (quando informada) |

## O que NÃO fazer

- Não inventar um servidor HTTP só para expor `/metrics`: o pipeline
  é batch e morre ao terminar — um servidor parado não responde, e
  um servidor permanente para um job diário é complexidade sem ganho.
- Não commitar `data/metrics.prom`: `data/` é ignorada pelo Git (o
  arquivo é estado local do último run, como os Excels).
- Não usar o `.prom` como histórico: ele é sobrescrito a cada run. O
  histórico é o Prometheus; sem ele, só existe o último valor.
- Não apontar o textfile collector para uma pasta que não existe no
  host do node_exporter (o arquivo é local; não há URL para raspar).
