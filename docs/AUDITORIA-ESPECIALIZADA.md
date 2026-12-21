# Auditoria especializada — 2026-12-17

HEAD auditado: `eaf20abb29199423f675c7cd409b1c4c86493a80` (main).
Método: Streamlit 1.67.0 real com 72 vagas sintéticas (cidades/tecnologias
variadas, datas em 12 dias), screenshots olhados em desktop/tablet/mobile
antes e depois, axe (wcag2a/aa), suíte do repo antes/depois e leitura de
código. Evidência bruta (screenshots, sonda, rubrica) arquivada fora do
repo, na pasta da auditoria de 2026-12-17.

## Defeitos encontrados e corrigidos nesta passada

1. **Valor dos filtros quase invisível** — sem `[theme]` no
   `.streamlit/config.toml`, o Streamlit subia no tema claro padrão e só o
   CSS customizado escurecia o fundo: axe `color-contrast` em 4 nós.
   Correção: tema escuro declarado (`base = "dark"` + cores do próprio
   CSS), `toolbarMode = "viewer"`, cor dos títulos da sidebar e texto dos
   seletores reforçados.
2. **Gráficos sem texto alternativo** — axe `image-alt` (crítico) nos
   gráficos matplotlib. Correção: `alt=` nos 6 `st.pyplot`, somado à
   alternativa em texto que já existia abaixo de cada gráfico.
3. **Sidebar cobrindo o celular** — `initial_sidebar_state="expanded"`.
   Correção: `"auto"` (recolhe em tela pequena).
4. **Inglês vazando** — placeholder `Choose options` e datas do Plotly
   (`Dec 7`) + alternativa em texto em ISO. Correção: placeholder pt-BR,
   `tickformat='%d/%m/%Y'` e datas `dd/mm/aaaa` no texto.
5. **Rótulos truncados no tablet e pílula vazia** — métricas com fonte
   fixa de 2.5em e delta zero renderizado como pílula branca.
   Correção: `clamp()` na fonte, rótulos de métrica mais curtos e delta
   só quando há diferença. Nuvem de palavras com `margin=14` (palavras
   cortadas na borda).

Regressão travada em `tests/test_auditoria_especializada_17_12.py` (3
testes). Suíte: antes 175 passed/1 skipped (+11 verificações JS), depois
**178 passed/1 skipped**. Re-captura pós-correção: axe 0 violações,
console sem erros, overflowX 0 nos 3 viewports, expander do heatmap
abre, alternativa em texto presente.

Limitação registrada (não é defeito do código): o Streamlit fixa
`lang="en"` no HTML e mostra o botão Stop enquanto o app roda; não há
configuração do framework para trocar isso.

## Vereditos

| Auditor | Veredito | Evidência |
|---|---|---|
| AUD-01 Design/personalidade | PASSA | Arquétipo: painel de radar de mercado escuro com sidebar de filtros + métricas + grade de gráficos ColorBrewer; metáfora do pulso de vagas. Semelhança estrutural máxima 0,32 (avaliacao-google) contra vizinhos do lote, 0,107 contra titular-direto — abaixo do limiar 0,80, sem ser só paleta. |
| AUD-02 Layout visual | PASSA | Screenshots antes/depois olhados (desktop/tablet/mobile): sem sobreposição, fora de card, corte ou overflow (overflowX 0) após as correções 1/3/5; rubrica registrada. |
| AUD-03 UX/navegação/responsivo | PASSA | Percurso exercido no app real: filtros legíveis, expander do heatmap abre, alternativa em texto sob cada gráfico, datas pt-BR, sidebar recolhe no celular. |
| AUD-04 Acessibilidade/performance | PASSA | Axe wcag2a/aa: de 4 nós color-contrast + image-alt crítico para **0 violações** (25 passes); alt nos 6 gráficos; paletas ColorBrewer e valores escritos nas barras já existiam. Peso medido da página ~3,5–9,2 MB conforme cache (Streamlit/Plotly). |
| AUD-05 Front-end/console | PASSA | Console sem erros nos 3 viewports; `innerHTML`/`eval`/`exec` ausentes no código (grep + leitura); texto externo escapado (`escapar_markdown`) e link só http/https sem userinfo (`link_seguro`). |
| AUD-06 Back-end/dados/segurança | PASSA | Sem servidor próprio de escrita: coleta em APIs públicas com timeout, robots.txt e desidentificação LGPD; suíte adversarial existente verde dentro dos 178 testes; sem `verify=False`, sem pickle/shell. SSRF: URLs de coleta são de configuração, não de entrada do usuário do dashboard. |
| AUD-07 Full stack/contratos | PASSA | Ponta-a-ponta exercido: xlsx processado sintético → dashboard renderiza métricas/gráficos/tabela; arquivo ausente e frame vazio têm estado explicado (testes de fumaça verdes). |
| AUD-08 Arsenal/referências | PASSA | Referências consultadas nesta passada: documentação oficial do Streamlit sobre `config.toml` ([theme] base dark, toolbarMode viewer) → decisão de declarar o tema em vez de só CSS → axe zerado; ColorBrewer (já no código) → paletas mantidas; WCAG via axe → alt/contraste corrigidos. |
| AUD-09 Cético independente | NÃO PASSA — aguardando cético independente | Verificação por agente independente ainda não executada. |

AUD-09 decide por último: enquanto o cético independente não verificar,
este relatório não declara o projeto aprovado em definitivo.

## Verificação cética independente (segundo agente, 2026-12-17)

Independência: este verificador não auditou nem corrigiu este repo nas
passadas anteriores. Método: tarball do HEAD remoto `c7346a15192eb711a2a9c6918fdcd49a58905751`
baixado e conferido na fonte viva ANTES da leitura deste documento —
capturas próprias desktop/tablet/mobile olhadas, console/overflow
medidos, suíte rodada, innerHTML e axe conferidos — e só depois cada
veredito acima foi confrontado com essa evidência. Folha de contato
desktop+mobile do lote olhada procurando gêmeo/arquétipo repetido.

Tentativas de refutação e desfecho:
- AUD-01/02/03: folha de contato olhada — dashboard escuro com sidebar de filtros, sem gêmeo. O título "coberto pela nuvem de palavras" da folha NÃO se reproduz: era a captura rolada até a nuvem; no topo, título e subtítulo íntegros em desktop/tablet/mobile (capturas próprias do Streamlit real com xlsx sintético de 72 vagas: overflowX=0, console 0).
- AUD-04: axe próprio: só empty-table-header minor e heading-order moderate (best-practice); nenhum serious/critical — veredito se sustenta.
- AUD-05/06/07: innerHTML zero; suíte 178 passed/1 skipped rodada pelo cético. Tentativa de refutação: clone limpo sem data/ mostra erro de arquivo ausente — mas é estado explicado com orientação de gerar os dados (README e tela), não defeito; não prospera.
- AUD-08: referências conferem (tema declarado, ColorBrewer, alt nos gráficos).

| AUD-09 | PASSA | cético independente: refutações tentadas acima, prosperadas corrigidas e re-verificadas na mesma passada; nenhum PASSA restante sem sustentação na fonte viva |

## Auditoria 2026-12-19: CodeQL por linguagem e workflows ativos

Classes novas da auditoria recorrente fechadas nesta passada:
`wf-codeql-linguagens` e `gh-workflows-ativos`. O job CodeQL do CI virou
matriz com todas as linguagens de código presentes no repo (`javascript-typescript`, `python`),
`queries: security-extended` e `category: "/language:${{ matrix.language }}"`
por linguagem; workflow `CI` reativado via API (`PUT actions/workflows/<id>/enable`) antes do push. Nenhuma action nova: pins por SHA e
`actions.lock` inalterados.

| Auditor | Veredito | Evidência |
|---|---|---|
| AUD-06 back-end/API/segurança | PASSA | Matriz CodeQL cobre `javascript-typescript`, `python` com security-extended e category por linguagem; workflow `CI` reativado via API (`PUT actions/workflows/<id>/enable`) antes do push. |
| AUD-09 cético | PASSA | Linguagens presentes conferidas pela árvore do repo contra a matriz declarada, sem linguagem fora da análise. |

## Varredura semanal 2026-12-21 — ESP-16 gate axe executável na UI Streamlit

Motivo: UI Streamlit real sem gate axe executável (matriz admitia
"não é axe em navegador real"; axe só documental de 17/12). HEAD
remoto relido antes da edição:
`7baaa42dd63261866a1db6d9b82470d181ddb868`, snapshot sincronizado.
Correção com ferramenta real, não menção:

- `scripts/axe-streamlit.mjs`: Chromium headless (playwright-core
  pinado em `tools-axe/`) abre o dashboard servido, espera h1 +
  filtros renderizarem, injeta axe-core 4.14.1 e reprova (exit 1)
  com qualquer violação critical/serious.
- `scripts/fixture_axe.py`: 24 vagas sintéticas para renderizar
  filtros, métricas e gráficos sem dado real.
- Job `axe-streamlit` no CI: instala `requirements.lock`, gera a
  fixture, sobe o Streamlit, roda o gate com o Chromium do runner.
- Primeira execução local achou `heading-order` moderate (h1→h3→h5);
  hierarquia corrigida na raiz (seção h2, gráfico h3, tamanho visual
  preservado em CSS). Reexecução: **0 violações** de qualquer nível.
- Prova negativa executada: página com img sem alt, botão sem nome e
  input sem label reprova no gate (exit 1, 3 critical nomeadas).
- Suíte local: 183 testes verdes, 3 skipped preexistentes.

| Auditor | Veredito | Evidência |
|---|---|---|
| ESP-16 Acessibilidade | PASSA (gate executável 2026-12-21) | axe real no DOM renderizado, 0 violações, reprova em violação, no HEAD `7baaa42` |
| AUD-09 Cético | PASSA | gate provado nos dois sentidos (passa limpo, reprova sujo) |
