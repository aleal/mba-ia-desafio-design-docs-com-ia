# ADR-005: Garantia de entrega at-least-once, com `X-Event-Id` para deduplicação do lado do cliente

- **Status:** Aceito — decisão fechada na reunião técnica ("At-least-once com X-Event-Id pra dedup do lado do cliente. Decisão.", [09:26] Larissa; reconfirmada no resumo de [09:48] Larissa: "Idempotência por X-Event-Id, garantia at-least-once.").
- **Data:** a transcrição registra apenas "quinta-feira, 09:00"; a data do calendário não consta nas fontes.
- **Decisores:** Diego (Engenheiro Sênior, Plataforma, propôs a garantia e o mecanismo), Larissa (Tech Lead, fechou a decisão), Marcos (Product Manager, assumiu documentar no portal do desenvolvedor). Sofia (Engenheira de Segurança) registrou a ressalva de que a decisão transfere responsabilidade ao cliente.

## Contexto

Com outbox (ADR-001), worker (ADR-002) e retries (ADR-003), uma mesma entrega pode ser repetida. Por exemplo, o cliente processa a requisição mas a resposta não chega antes do timeout de 10 s ([09:42] Diego), e o evento volta para retry. Diego deixou isso explícito: "Pode acontecer de o cliente receber o mesmo evento duas vezes. Ele tem que estar preparado." ([09:24] Diego). Bruno perguntou como o cliente diferencia um evento repetido ([09:25] Bruno).

Forças:

- **Custo de coordenação:** "Garantir exactly-once exigiria coordenação dos dois lados e fica muito mais complexo." ([09:25] Diego).
- **Prática de mercado citada na reunião:** "Stripe faz assim, GitHub faz assim." ([09:25] Diego).
- **Transferência de responsabilidade:** "Isso joga responsabilidade pro cliente." ([09:25] Sofia).

No código, a biblioteca `uuid` (11.0.3) já é dependência em `package.json` e é usada em `src/middlewares/request-logger.middleware.ts` (`v4 as uuidv4`) para o `X-Request-Id`. Os modelos Prisma também geram UUID com `@default(uuid())`.

## Decisão

1. A plataforma garante **at-least-once**: todo evento é entregue uma ou mais vezes, e duplicatas são possíveis ([09:24] Diego).
2. Cada request leva o header **`X-Event-Id`** com um **UUID gerado quando o evento entra na outbox**, **único por evento** ([09:25] Diego). O mesmo valor também aparece no campo `event_id` do payload JSON ([09:43] Diego).
3. **A deduplicação é responsabilidade do cliente**, pelo `event_id`: "Se o cliente recebeu duas vezes, ele dedupica pelo event_id do lado dele." ([09:25] Diego).
4. **Marcos documenta isso no portal do desenvolvedor**, com destaque: "Eu posso documentar isso bem destacado no portal de desenvolvedor pros clientes, sem problema." ([09:26] Marcos).
5. Junto com o `X-Event-Id` vai o `X-Timestamp`, com o horário do envio, "pra cliente conseguir detectar replay attack se quiser" ([09:44] Diego). A detecção é opcional e fica a cargo do cliente.

## Alternativas Consideradas

1. ALT-1 — **Exactly-once.** Descartada porque "exigiria coordenação dos dois lados e fica muito mais complexo. At-least-once com event_id resolve 99% dos casos." ([09:25] Diego).

## Consequências

**Positivas**

- Nenhum evento commitado se perde por falha de rede ou timeout: na dúvida, reenvia.
- O worker não precisa de protocolo de confirmação com o cliente além da resposta HTTP.
- O contrato segue o modelo que Diego citou para Stripe e GitHub ([09:25] Diego), familiar para integradores.

**Negativas**

- **O cliente precisa implementar e manter dedup** (guardar `event_id`s já processados). Sofia registrou isso como transferência de responsabilidade ([09:25] Sofia). Um cliente que não fizer dedup vai processar o mesmo evento duas vezes.
- A mitigação depende da **documentação no portal** prometida por Marcos ([09:26] Marcos). Esse é um entregável fora do código.
- **Fan-out não definido:** um customer pode ter vários webhooks (por isso existe o `X-Webhook-Id`, [09:44] Sofia). A reunião não definiu se um evento gera uma linha por webhook na outbox nem se o `event_id` é compartilhado entre webhooks do mesmo customer. Isso afeta a chave de dedup do cliente.
- **O replay manual da DLQ** (ADR-003) também pode gerar entregas repetidas. Não foi definido se o evento reprocessado mantém o `event_id` original. Se não mantiver, a dedup do cliente não funciona nesse caso.

**Trade-off:** simplicidade e confiabilidade do lado da plataforma em troca de trabalho obrigatório de deduplicação do lado de cada cliente.

## Referências

- Transcrição: [09:24] Diego; [09:25] Bruno; [09:25] Diego; [09:25] Sofia; [09:26] Marcos; [09:26] Larissa; [09:42] Diego; [09:43] Diego; [09:44] Diego; [09:44] Sofia; [09:48] Larissa.
- Código:
  - `package.json` — dependência `uuid` 11.0.3.
  - `src/middlewares/request-logger.middleware.ts` — uso de `v4 as uuidv4`.
  - `prisma/schema.prisma` — `@default(uuid())`.
