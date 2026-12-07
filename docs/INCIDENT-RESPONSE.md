# Resposta a incidentes — talent-pulse-ai

Data: 2026-12-07 · Baseline v2.3 (A26)

## Quem age

O pipeline é operado por uma única pessoa (Manoel Victor Duarte).
Não há equipe de plantão: quem detecta, contém e registra é o
operador. Se o operador não estiver disponível, o pipeline fica
parado — nunca continua coletando sem supervisão após um incidente.

## Como detectar

- Logs do pipeline (`coleta_dados.py`, `fontes_api.py`,
  `processamento_dados.py`) — falhas de coleta e de validação.
- CI vermelho, Dependabot ou CodeQL com alerta novo.
- O dataset processado (`data/`) com conteúdo estranho (fórmulas
  vivas, dado pessoal visível, volume fora do padrão).

## Contenção (nesta ordem)

1. **Pare o pipeline** (o agendamento e qualquer execução manual).
   Nada mais é coletado nem processado até a causa ser conhecida.
2. **Isole o dataset suspeito**: mova o `.xlsx` bruto/processado
   para fora de `data/` (não apague — é evidência) e marque-o como
   suspeito no nome do arquivo.
3. **Se houver dado pessoal no dataset** (falha na
   desidentificação): não compartilhe o arquivo com ninguém, não
   abra em máquina compartilhada e avalie a comunicação (LGPD —
   ver abaixo). A desidentificação é o controle central deste
   projeto; a falha dela é incidente crítico.
4. **Se houver suspeita de SSRF** (requisição a IP interno):
   confira os logs de rede e a allowlist; nenhuma credencial vive
   no pipeline, mas o IP da máquina pode ter sido bloqueado pelos
   alvos — pause a coleta por 24 h.
5. **Se a chave da Adzuna vazar**: revogue-a no painel da Adzuna
   e gere outra; atualize o `.env` (nunca commite o `.env`).

## Classificação e prazo

| Severidade | Exemplo | Prazo para conter |
|---|---|---|
| Crítica | Dado pessoal (CPF/e-mail/telefone) no dataset processado; chave de API vazada | Imediato (minutos) |
| Alta | Fórmula viva no `.xlsx` distribuído; SSRF confirmado; coleta bloqueada por abuso | Até 4 h |
| Média | CI vermelho, alerta Dependabot, falha de coleta recorrente | Até 24 h |
| Baixa | Documentação desatualizada, aviso de depreciação | Próxima janela de manutenção |

## Comunicação

- Não há usuários finais: a comunicação é o registro (abaixo).
- **Se houver dado pessoal exposto**: avalie a comunicação à ANPD
  e aos titulares nos prazos da LGPD (art. 48) e registre a
  avaliação na issue — mesmo que a conclusão seja "sem risco
  relevante", ela fica documentada.

## Registro (obrigatório — nenhum incidente some sem registro)

Abra uma issue no repositório com:

- data/hora (America/Sao_Paulo), como foi detectado;
- o que aconteceu (arquivos afetados, volume, amostras — sem colar
  dado pessoal nem chaves);
- contenção aplicada e horário de cada passo;
- causa raiz (quando conhecida) e correção aplicada (commit);
- o que muda para não repetir (teste, alerta, controle novo).

## Pós-incidente

- Regenere o dataset do zero (coleta + processamento) se o
  incidente envolver dado corrompido ou desidentificação falha;
  não reutilize o arquivo suspeito.
- Rode a suíte completa (`pytest tests/`) + o teste adversário
  antes de religar o pipeline.
- Reavalie o `THREAT-MODEL.md` se o incidente revelar um vetor
  novo — o modelo de ameaça é atualizado, não arquivado.
