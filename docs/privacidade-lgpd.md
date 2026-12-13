# Privacidade — desidentificação e retenção/exclusão (LGPD)

**Data:** 2026-12-05 (P1)
**Código:** `privacidade.py` · **config:** `config.py` (seção "Privacidade")

## O problema

Os resumos de vagas (raspados do Infojobs ou vindos das APIs) podem
conter dados pessoais: e-mail e telefone do recrutador, CPF em
descrições, nomes de pessoas. O dataset processado é o que o dashboard
lê — esses dados não podem chegar lá como estão.

## O que é feito

Antes de salvar `data/vagas_infojobs_processadas.xlsx`,
`processamento_dados.py` aplica `desidentificar_dataframe` nas
colunas `titulo`, `empresa`, `localizacao`, `link`, `resumo` e
`resumo_limpo` — dado pessoal não mora só no resumo; no link, userinfo
e parâmetros sensíveis (`?email=`, `?cpf=`, `?token=`...) são
removidos (auditoria 13/12). Desligável por
`TALENTPULSE_DESIDENTIFICAR_DADOS=false` — o desligamento é registrado
em log como aviso). A desidentificação acontece **depois** da extração
de tecnologias/nível/modalidade, então não altera as contagens.

### Motor 1 — Presidio (preferido, opcional)

`presidio-analyzer` + `presidio-anonymizer` (Microsoft Presidio, ver
referências do arsenal). Instalação — **opcional**, não está em
`requirements.txt` para não pesar o CI:

```bash
pip install presidio-analyzer presidio-anonymizer
python -m spacy download en_core_web_sm   # modelo NER pequeno
```

Com o Presidio disponível, `privacidade.py` detecta e-mail, telefone,
CPF (reconhecedor próprio com validação de dígito verificador) e
**nomes de pessoas** (NER do spaCy). Sem modelo spaCy instalado, o
Presidio não sobe e o código cai para o fallback — com aviso em log.
Os marcadores são os mesmos nos dois motores (`<EMAIL>`,
`<TELEFONE>`, `<CPF>`, `<PESSOA>`).

**Sobre a separação do Presidio (verificado 2026-12-06):** o
Presidio é opcional e **não** está em `requirements.txt` porque é
pesado (spaCy + modelo NER) — o CI o testa num job isolado
(`presidio`, em `.github/workflows/ci.yml`), sem o `selenium`, para o
job de testes principal continuar leve. A separação NÃO é porque a
instalação conjunta seja impossível: em 2026-12-06 foi verificado ao
vivo que `presidio-analyzer==2.2.355` + `selenium==4.33.0` resolvem
juntos no pip (`typing_extensions==4.13.2` + `pydantic-core==2.33.2`)
e o motor Presidio sobe e desidentifica de verdade no mesmo venv
(`python privacidade.py --demo`, 11/11 testes de
`tests/test_privacidade.py` passando, incluindo o caminho real do
Presidio). A afirmação anterior (2026-12-05) de que o `pydantic-core`
exigiria `typing_extensions>=4.14` não se reproduz com as versões
pinadas atuais — corrigido aqui em 2026-12-06. Para usar o Presidio
localmente, o recomendado continua sendo um venv separado só para o
processamento (ou o job isolado do CI).
O motor de desidentificação resolve o modelo spaCy sem tentar baixar
nada — o `AnalyzerEngine()` padrão tenta baixar `en_core_web_lg`
(~400 MB) quando ausente e aborta se o download falhar.

### Motor 2 — fallback por regex (sempre disponível)

Sem dependências: e-mail, telefone brasileiro e CPF (com validação de
dígito verificador — sequências inválidas são preservadas).

- Telefone: exige código de país (`+55`), DDD entre parênteses, um
  separador entre os grupos, ou o formato sem formatação (DDD + 9 +
  8 dígitos no móvel; DDD + 8 no fixo). Uma sequência solta de 9
  dígitos **não** casa — descrições com HTML escapado trazem IDs
  numéricos (ex.: `335559738`) que o padrão antigo marcava como
  telefone (verificado: 2.434 substituições falsas → 4 reais).
- **Limitação conhecida:** nomes próprios NÃO são detectados sem NER.
  O fallback marca e-mail, telefone e CPF; um nome solto no resumo
  ("fale com Ana Souza") passa. É o preço de não depender do Presidio
  — documentado aqui, não escondido.

Verificação ao vivo em 2026-12-05 (239 vagas reais das APIs): 4
substituições, todas telefones reais de recrutadores; 0 falsos
positivos de IDs numéricos após a correção.

## Política de retenção e exclusão

| Dataset | Prazo | Config |
|---|---|---|
| Bruto (`data/vagas_infojobs_brutas.xlsx`) | 90 dias | `TALENTPULSE_RETENCAO_BRUTO_DIAS` |
| Processado (`data/vagas_infojobs_processadas.xlsx`) | 365 dias | `TALENTPULSE_RETENCAO_PROCESSADO_DIAS` |

- `aplicar_retencao(df, dias)` descarta linhas com `data_coleta`
  mais antiga que o prazo. É aplicada nos DOIS datasets: na gravação
  do bruto (coleta/APIs) e na leitura do bruto pelo processamento —
  que reescreve o arquivo bruto sem as linhas vencidas — e sempre no
  processado, **independente** de a desidentificação estar ligada.
  Linhas sem data válida são **descartadas** (fail-closed, auditoria
  13/12): sem data não há como provar que estão dentro do prazo.
- `excluir_vaga_por_link(df, link)` remove as linhas de um link —
  é a implementação do pedido de exclusão (LGPD, Art. 18). Pedidos de
  exclusão chegam pelos canais do projeto (ver `SECURITY.md`); a
  exclusão é a remoção da linha nos dois arquivos `data/` e o
  reprocessamento.
- Os arquivos `data/` são locais e ignorados pelo Git (`.gitignore`) —
  nenhum dado pessoal é commitado.

## Base legal (resumo, não é parecer jurídico)

Coleta de anúncios públicos de vagas para análise agregada de mercado
de trabalho, com desidentificação antes de qualquer exibição e
retenção limitada. Os dados exibidos no dashboard são agregados
(contagens por tecnologia, nível, modalidade, localização) — nenhuma
vaga individual é publicada com dados pessoais.

## Demonstração

```bash
python privacidade.py --demo
```
