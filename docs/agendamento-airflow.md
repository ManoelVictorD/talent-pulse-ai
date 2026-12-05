# Agendamento — Airflow no lugar de .bat/.sh

**Data:** 2026-12-05 (P1)
**DAG:** `dags/talentpulse_pipeline.py` · **Compose:** `docker-compose.yml`

## O que mudou

O agendamento era ad hoc: `executar_fluxo.sh` / `executar_fluxo.bat`
rodados à mão (ou por agendador do SO). Agora o padrão é a DAG
`talentpulse_pipeline`, **1 execução por dia às 06:00
(America/Sao_Paulo)**:

```
coleta → processamento → analise
```

- `coleta`: `coleta_dados.py` (APIs primeiro; scraper como fallback).
- `processamento`: `processamento_dados.py` (limpeza + LGPD + retenção).
- `analise`: `analise_dados.py` (PNGs + resumo em texto).

Cada tarefa tem 1 retentativa após 5 minutos. Os scripts `.bat`/`.sh`
continuam no repo para uso manual (depuração), mas o agendamento
oficial é a DAG.

## Rodar localmente (Docker)

Pré-requisito: **Docker + Docker Compose instalados** (não estão
nesta VM — ver "Verificação" abaixo).

```bash
docker compose up -d        # 1ª vez: inicializa o banco e cria o admin
docker compose logs -f      # acompanha
# UI: http://localhost:8080  (usuário/senha: airflow / airflow)
```

Na UI, a DAG nasce pausada — ative-a (`Paused` → off). Para um teste
imediato, use o botão ▶ (Trigger DAG). Os dados ficam em `data/`
(volume `./:/opt/talentpulse` — o mesmo diretório do repo).

Credenciais locais: usuário `airflow` / senha `airflow` são **somente
para desenvolvimento local** — nunca reutilize esses valores em
ambiente compartilhado ou produção. A chave Fernet do Airflow vem do
`.env` (`AIRFLOW_FERNET_KEY`) e **nunca é commitada** — gere uma com:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
# coloque o valor em .env como: AIRFLOW_FERNET_KEY=<valor gerado>
```

> Histórico: o commit P1 (`7b9ba6d`) incluiu por engano uma chave
> Fernet de dev no compose; ela foi removida da árvore no commit
> seguinte e nunca foi usada em nenhum deploy (valor descartado,
> nunca reutilizar). Como o Gitleaks escaneia o histórico completo,
> o fingerprint dessa ocorrência está liberado em `.gitleaks.toml`
> — qualquer segredo novo continua falhando o CI.

## Estrutura do compose

- `postgres:13` — metadados do Airflow.
- `airflow-init` — `airflow db migrate` + cria o usuário admin.
- `airflow-webserver` (porta 8080) e `airflow-scheduler`.
- Executor `LocalExecutor` (sem Redis/Celery — suficiente para 1 DAG
  diária). Imagem `apache/airflow:2.10.5`.
- Timezone `America/Sao_Paulo` (`AIRFLOW__CORE__DEFAULT_TIMEZONE`).
- As dependências dos scripts entram via `_PIP_ADDITIONAL_REQUIREMENTS`
  (pandas, bs4, requests, dotenv, openpyxl).

## Limitações conhecidas

- **Sem Chrome no container:** a coleta via APIs funciona; o fallback
  Selenium do scraper precisa de Chrome. Para habilitar o fallback no
  container, estender a imagem com o Chrome (fora do escopo P1).
- **Kestra (alternativa):** o plano citava Airflow/Kestra; Airflow foi
  o escolhido (referencial do arsenal, Python nativo, sem JVM).
  Kestra continua válido como alternativa, mas não foi implementado.

## Verificação (status em 2026-12-05)

- ✅ DAG com sintaxe válida (`py_compile` + `ast` — 3 tarefas,
  dependências `coleta >> processamento >> analise`).
- ✅ `docker-compose.yml` com YAML válido e serviços conferidos.
- ✅ **DAG validada com Airflow 2.10.5 real** (instalado no venv de
  verificação): `DagBag` sem `import_errors`; `schedule_interval`
  `0 6 * * *`, `catchup=False`, tarefas e dependências conferidas.
- ❌ **Execução ao vivo NÃO verificada: Docker não está instalado
  nesta VM** (`docker: command not found`). **Antes de confiar no
  agendamento, rode `docker compose up -d` numa máquina com Docker e
  dispare a DAG manualmente uma vez.** Este item fica como **pendente
  de verificação ao vivo** — a DAG e o compose estão no repo e a DAG
  foi validada no Airflow real, mas a primeira execução no container
  ainda não aconteceu.
