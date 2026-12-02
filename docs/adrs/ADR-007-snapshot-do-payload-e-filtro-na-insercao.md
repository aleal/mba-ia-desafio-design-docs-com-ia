# ADR-007: Payload renderizado (snapshot) e filtro de eventos aplicados no momento da inserção na outbox

- **Status:** Aceito — as duas partes foram fechadas na reunião, mas **nenhuma aparece no resumo oficial de [09:48] Larissa**. O snapshot foi decidido depois da saída de Marcos e Sofia ("Beleza, snapshot. Decidido.", [09:52] Bruno, após [09:52] Larissa e [09:52] Diego). O filtro na inserção foi acordado entre Marcos, Bruno e Diego ([09:33]–[09:34]) sem confirmação explícita da Larissa.
- **Data:** a transcrição registra apenas "quinta-feira, 09:00"; a data do calendário não consta nas fontes.
- **Decisores:** Snapshot: Larissa (Tech Lead, propôs), Diego (Engenheiro Sênior, Plataforma, concordou), Bruno (Engenheiro Pleno, Pedidos, levantou a dúvida e fechou). Filtro na inserção: Marcos (Product Manager, definiu o filtro por lista de status), Bruno (definiu "na inserção"), Diego (concordou). Sofia não participou da decisão de snapshot.

## Contexto

`publishWebhookEvent(tx, order, fromStatus, toStatus)` (ADR-001) é chamada dentro de `OrderService.changeStatus`, em `src/modules/orders/order.service.ts`. Faltava decidir **o que** essa função grava e **para quem**.

**O que gravar.** Bruno perguntou se a outbox "guarda o payload renderizado já, ou guarda só order_id e renderiza na hora do envio" ([09:51] Bruno). A força é a fidelidade ao momento do evento: com retries que podem levar horas (ADR-003), o pedido pode mudar entre a mudança de status e o envio. "Se o pedido mudar depois, o evento ainda reflete o estado de quando o status mudou. Senão tem caso esquisito." ([09:52] Larissa). O formato foi definido antes: JSON com `event_id`, `event_type` (`"order.status_changed"`), `timestamp` ISO 8601, `order_id`, `order_number`, `from_status`, `to_status`, `customer_id` e campos básicos como `total_cents`, **sem items** ([09:43] Diego). No código, esses dados vêm de `model Order` em `prisma/schema.prisma` (`orderNumber`, `totalCents`, `customerId`, `status`), em camelCase, enquanto o payload foi especificado em snake_case.

**Para quem gravar.** Cada endpoint escolhe os status que quer ouvir: "só quero saber quando vira SHIPPED e DELIVERED" ([09:33] Marcos). Diego perguntou se o filtro seria aplicado na inserção ou no envio ([09:34] Diego). A força é o volume da outbox: "Economiza linha na tabela." ([09:34] Bruno). Os status válidos são os do `enum OrderStatus` (`PENDING`, `PAID`, `PROCESSING`, `SHIPPED`, `DELIVERED`, `CANCELLED`) em `prisma/schema.prisma`.

## Decisão

1. **Snapshot na inserção:** o payload JSON é renderizado e gravado na outbox no momento da inserção, dentro da transação de `changeStatus`. O worker envia o payload gravado e não relê o pedido ([09:52] Larissa; [09:52] Diego: "snapshot na inserção."; [09:52] Bruno).
2. **Filtro na inserção:** `publishWebhookEvent` consulta os webhooks do customer do pedido e só insere evento se algum deles ouvir o `toStatus`. "Se nenhum webhook do customer quer aquele status, nem insere." ([09:34] Bruno; [09:33] Marcos: "a gente filtra na hora de inserir na outbox"; [09:34] Diego: "Concordo.").

## Alternativas Consideradas

1. ALT-1 — **Guardar só o `order_id` e renderizar o payload na hora do envio.** Levantada por Bruno ([09:51] Bruno) e preterida porque o evento deixaria de refletir o estado do pedido no momento da mudança: "Senão tem caso esquisito." ([09:52] Larissa).
2. ALT-2 — **Filtrar na hora do envio** (inserir sempre e descartar no worker). Levantada por Diego como pergunta ([09:34] Diego) e preterida em favor da inserção, para economizar linhas na tabela ([09:34] Bruno).

## Consequências

**Positivas**

- O cliente recebe o estado do pedido no instante da transição, mesmo que a entrega aconteça horas depois, em retry ou replay de DLQ.
- O worker não lê `orders` nem `order_items`, só a outbox.
- A outbox só recebe eventos que alguém vai consumir. Customers sem webhook não geram linhas.

**Negativas**

- **Mais trabalho dentro da transação de status:** `publishWebhookEvent` passa a consultar a configuração de webhooks e a montar o JSON dentro de `prisma.$transaction`. Qualquer erro nessa etapa faz rollback da mudança de status (ADR-001).
- **Momento da checagem de 64 KB indefinido:** o limite de 64 KB com erro em vez de truncamento ([09:23] Sofia; [09:24] Diego; [09:24] Larissa) foi registrado como RNF. Com o payload montado na inserção, lançar esse erro em `publishWebhookEvent` derrubaria a mudança de status. Onde e como checar não foi definido.
- **Mudanças de configuração não são retroativas:** como o filtro é avaliado na inserção, um webhook criado, editado (PATCH) ou com o filtro alterado depois da mudança de status não recebe eventos que já entraram (ou deixaram de entrar) na outbox.
- **Granularidade da linha em aberto:** não se definiu se é uma linha por evento ou uma por par evento × webhook, nem como webhooks inativos ("estado ativo", [09:21] Bruno) entram no filtro.
- **Decisão de snapshot sem Segurança e Produto:** foi tomada depois que Marcos e Sofia saíram ([09:50]). Ela define o que é assinado e quando (ADR-004), então precisa entrar na revisão de segurança da Sofia ([09:46] Sofia).
- O payload exige mapeamento de camelCase (Prisma) para snake_case (contrato do webhook).

**Trade-off:** fidelidade do evento ao momento da mudança e uma outbox enxuta, em troca de mais trabalho e mais pontos de falha dentro da transação de `changeStatus` e de filtros que não se aplicam a eventos já registrados.

## Referências

- Transcrição: [09:21] Bruno; [09:23] Sofia; [09:24] Diego; [09:24] Larissa; [09:33] Marcos; [09:34] Diego; [09:34] Bruno; [09:43] Diego; [09:46] Sofia; [09:48] Larissa; [09:50] (saída de Marcos e Sofia); [09:51] Bruno; [09:52] Larissa; [09:52] Diego; [09:52] Bruno.
- Código:
  - `src/modules/orders/order.service.ts` — `OrderService.changeStatus`, `prisma.$transaction`.
  - `prisma/schema.prisma` — `model Order` (`orderNumber`, `totalCents`, `customerId`, `status`), `enum OrderStatus`.
