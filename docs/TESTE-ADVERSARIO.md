# Teste adversário — talent-pulse-ai

Data: 2026-12-07 · Baseline v2.3 (A21) · Executor: teste automatizado
`tests/test_adversario.py` (47 testes, `pytest`) + verificação manual
dos controles que não cabem em teste.

O adversário aqui é o **dado público da internet**: títulos,
descrições e links de vagas vêm de scrapers e APIs de terceiros, e o
dataset processado (`.xlsx`) é aberto por um operador no Excel. Cada
vetor tem que resultar em **dado tratado como texto** — nunca em
requisição interna, execução de fórmula, vazamento de dado pessoal ou
quebra do pipeline.

## Vetores executados (todos passam)

| # | Vetor | Resultado |
|---|---|---|
| 1 | SSRF por codificação alternativa de IP no link da vaga (`https://2130706433/`, `0x7f000001`, `0x7f.0.0.1`, `0177.0.0.1`, `127.1`, `127.0.1`, `3232235521` = 192.168.0.1, `2852039166` = 169.254.169.254) | **ACHADO REAL — corrigido.** Antes: todos PERMITIDOS (o `ipaddress` não normaliza essas formas; o Chrome/Selenium as resolve para IPs internos). Depois: normalização via `socket.inet_aton` + nova checagem; todos bloqueados. Hosts legítimos (`evil.com`, `infojobs`, `123.com`) continuam permitidos. |
| 2 | Item não-dicionário no array `data` da API Arbeitnow (`"string"`, `123`, `null`) | **ACHADO REAL — corrigido.** Antes: `AttributeError` derrubava a coleta inteira. Depois: guarda `isinstance(item, dict)` + log de aviso, pula o item ruim. |
| 3 | Injeção de fórmula no `.xlsx` (título `=2+2`, `=HYPERLINK(...)`, `=CMD(...)`) | **ACHADO REAL — corrigido.** Antes: o `to_excel` gravava `<f>2+2</f>` (fórmula viva — verificado no XML do arquivo; o Excel a executaria ao abrir). Depois: `salvar_excel_seguro()` reescreve as células-fórmula como texto (`inlineStr` + `quotePrefix`); a releitura com `pd.read_excel` devolve o valor original, byte a byte. Aplicado nos 3 pontos de gravação (`coleta_dados.py`, `fontes_api.py`, `processamento_dados.py`). |
| 4 | HTML/JavaScript no título/descrição da vaga (`<script>`, `<img onerror>`, entidades duplamente codificadas) | Seguro: `_limpar_html` remove `script`/`style` e decodifica entidades duplamente codificadas. |
| 5 | CPF/e-mail/telefone válidos no resumo da vaga | Seguro: a regex de desidentificação mascara CPF, e-mail e telefone válidos. |
| 6 | CPF inválido no resumo | Seguro: preservado como está (só o válido é mascarado — não há falso positivo). |
| 7 | Texto de 100 KB no resumo | Seguro: processado rápido, sem travamento. |
| 8 | Célula `None`/int/lista no DataFrame | Seguro: os helpers guardam `isinstance(..., str)`; `processar` não quebra. |
| 9 | `aplicar_retencao` com datas inválidas | Fail-closed (auditoria 13/12): linha sem data válida é descartada — sem data não há prova de idade dentro do prazo. |
| 10 | `excluir_vaga_por_link` com regex no link | Seguro: comparação exata (não é regex). |
| 11 | Variável de ambiente com lixo (`_env_int("abc")`, `_env_float("NaN")`) | Seguro: volta para o padrão. |
| 12 | Payload da API com campos faltando/tipos errados (Arbeitnow) | Seguro: itens malformados são pulados; as vagas válidas passam. |
| 13 | Título com `@SUM`, `+cmd`, `-2+3`, `\|calc`, `%x`, espaço/tab antes de `=` | Seguro: só `=` no início vira fórmula no openpyxl — e o vetor 3 neutraliza exatamente esse caso; os demais já eram texto. |
| 14 | Link de vaga com host vazio / `None` / não-string | Seguro: `_link_detalhe_permitido` devolve `False` para não-string. |

## Correções aplicadas (2026-12-07)

- `coleta_dados.py`: normalização de IP por `socket.inet_aton` na
  allowlist de links (`_link_detalhe_permitido`); gravação via
  `salvar_excel_seguro`.
- `fontes_api.py`: guarda `isinstance(item, dict)` em
  `coletar_arbeitnow`; gravação via `salvar_excel_seguro`.
- `processamento_dados.py`: `salvar_excel_seguro(df, caminho)` (novo)
  + gravação do processado via ele.

## Como rodar

```bash
python -m pytest tests/test_adversario.py -q   # 47 testes
python -m pytest tests/ -q                     # suíte completa
```

## Limitações (o que NÃO foi testado)

- As APIs reais (Arbeitnow, Adzuna) e o InfoJobs nunca foram
  chamados nos testes: as respostas são simuladas. O SSRF foi
  verificado na função de allowlist, não numa requisição real.
- O Selenium real não foi exercitado: a allowlist é a defesa
  testada; o navegador é o consumidor dela.
