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
