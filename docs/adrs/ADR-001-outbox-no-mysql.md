# ADR-001: Padrão outbox no MySQL existente, gravado na mesma transação de `changeStatus`

- **Status:** Aceito — decisão fechada na reunião técnica ("Tá decidido então: outbox em MySQL.", [09:08] Larissa; reconfirmada no resumo de [09:48] Larissa).
- **Data:** a transcrição registra apenas "quinta-feira, 09:00"; a data do calendário não consta nas fontes.
- **Decisores:** Larissa (Tech Lead, conduziu e fechou a decisão), Diego (Engenheiro Sênior, Plataforma, propôs o padrão outbox), Bruno (Engenheiro Pleno, Pedidos, dono do `changeStatus` e autor da proposta `publishWebhookEvent`).

## Contexto

Três clientes B2B querem ser notificados quando o status dos pedidos muda, em vez de ficar "batendo no GET /orders de tempos em tempos" ([09:00] Marcos). A primeira pergunta foi se o disparo seria síncrono no service de orders ou via fila/outbox ([09:03] Larissa).

Forças em jogo:

- **A transação de mudança de status já é pesada.** Bruno descreve que ela "atualiza orders, insere na order_status_history, decrementa stock_quantity" e que um HTTP call no meio faria "qualquer cliente lento [...] travar mudança de status pra outros pedidos" ([09:04] Bruno). Também não há resposta aceitável para cliente fora do ar: "dá rollback na mudança de status? Não dá." ([09:04] Bruno).
- **Atomicidade entre status e evento.** "Se a transação principal commitou, o evento foi registrado, e se ela deu rollback, o evento some junto." ([09:06] Diego). "Não pode ter caso de status mudar e evento não sair." ([09:40] Bruno). "Se ficar fora da transação, perde a garantia toda." ([09:41] Diego).
- **Time pequeno, sem apetite para infra nova** ([09:07] Larissa; [09:07] Diego).

No código, o ponto de integração existe e já é transacional: `src/modules/orders/order.service.ts`, método `OrderService.changeStatus`, executa tudo dentro de `this.prisma.$transaction(async (tx) => …)`: lê o pedido com itens, valida a transição (`canTransition`), chama `debitStock`/`replenishStock` condicionalmente, faz `tx.order.update` e `tx.orderStatusHistory.create`, e relê o pedido. Ressalva factual: o estoque só é debitado em PENDING→PAID (`shouldDebitStock`) e reposto em transições para CANCELLED (`shouldReplenishStock`), em `src/modules/orders/order.status.ts`; a descrição de [09:04] vale só para essas transições. O tipo do client transacional já existe no arquivo como `type TxClient = Prisma.TransactionClient` (linha 24), mas é local e não exportado.

## Decisão

1. Os eventos de webhook são registrados numa tabela de outbox no **MySQL já usado pelo projeto** (nome de trabalho `webhook_outbox`, [09:06] Diego), e não em infraestrutura de mensageria nova.
2. A inserção na outbox acontece **dentro da mesma transação** de `OrderService.changeStatus` (`prisma.$transaction`). **Se a inserção falhar, a mudança de status sofre rollback** ([09:40] Bruno; [09:41] Diego).
3. A integração é feita por uma função **`publishWebhookEvent(tx, order, fromStatus, toStatus)`**, que recebe o client da transação corrente. O `OrderService` chama essa função; **não** recebe um repository de webhook injetado ([09:41] Bruno; [09:41] Diego: "função pura recebendo o tx").
4. A tabela tem índice em **status** (pendente, processando, falhou, entregue) e em **created_at** ([09:08] Diego).
5. O id das linhas da outbox é **UUID**, seguindo o padrão do projeto ([09:51] Diego; [09:51] Larissa: "Tudo é uuid."), o mesmo `@id @default(uuid()) @db.Char(36)` usado nos modelos de `prisma/schema.prisma`.

A leitura da tabela (worker, polling) é tratada no ADR-002; o conteúdo da linha (snapshot e filtro), no ADR-007.

## Alternativas Consideradas

1. ALT-1 — **Disparo HTTP síncrono dentro de `changeStatus`.** Descartada porque um cliente lento travaria as mudanças de status de outros pedidos e porque não há como reverter a mudança de status se o cliente estiver fora ([09:04] Bruno; [09:04] Larissa: "Concordo."; [09:06] Diego: "Síncrono está fora de questão.").
2. ALT-2 — **Redis Streams / Redis Cluster como fila externa.** Levantada por Larissa ("a gente acabaria precisando subir mais infra", [09:07] Larissa) e descartada por Diego: "a gente é um time pequeno. Subir Redis Cluster pra isso é overengineering. Outbox no MySQL existente resolve." ([09:07] Diego).
3. ALT-3 — **Injetar um repository de webhook inteiro no `OrderService`.** Mencionada por Bruno como uma das formas de integrar ([09:41] Bruno) e preterida em favor da função que recebe o `tx`: "Não precisa injetar repository inteiro." ([09:41] Diego).

## Consequências

**Positivas**

- Atomicidade entre mudança de status e registro do evento: "Não tem inconsistência possível." ([09:06] Diego).
- A API não faz chamada HTTP para o cliente dentro da transação, então um cliente lento ou fora do ar não afeta `PATCH /api/v1/orders/:id/status`.
- Nenhuma infraestrutura nova: mesmo MySQL (`provider = "mysql"` em `prisma/schema.prisma`) e mesmo Prisma.
- O acoplamento do módulo de pedidos com o de webhooks fica restrito a uma chamada de função com o `tx`.

**Negativas**

- Uma falha ao inserir na outbox **impede a mudança de status**. É intencional ([09:40] Bruno), mas transforma a outbox em dependência obrigatória do fluxo de pedidos.
- A tabela cresce continuamente. O arquivamento das linhas entregues ("depois de 30 dias ou assim") foi declarado **fora do escopo desta feature** ([09:08] Diego), então não há política de retenção decidida.
- `TxClient` é privado em `order.service.ts`. O módulo de webhooks vai precisar usar `Prisma.TransactionClient` diretamente ou exportar o alias.
- `OrderService.create` também grava `OrderStatusHistory` (`null → PENDING`) na própria transação, fora de `changeStatus`. Só `changeStatus` foi citado como ponto de integração ([09:40] Bruno). Se a criação do pedido deve ou não gerar evento continua **em aberto**.

**Trade-off:** mais trabalho dentro da transação de status (um INSERT extra que pode causar rollback) em troca de garantia de que todo status commitado tem evento registrado, sem subir infraestrutura nova.

## Referências

- Transcrição: [09:00] Marcos; [09:03] Larissa; [09:04] Bruno; [09:04] Larissa; [09:06] Diego; [09:07] Larissa; [09:07] Diego; [09:08] Diego; [09:08] Larissa; [09:40] Bruno; [09:41] Bruno; [09:41] Diego; [09:48] Larissa; [09:51] Diego; [09:51] Larissa.
- Código:
  - `src/modules/orders/order.service.ts` — `OrderService.changeStatus`, `prisma.$transaction`, `tx.order.update`, `tx.orderStatusHistory.create`, `debitStock`, `replenishStock`, `type TxClient` (linha 24), `OrderService.create`.
  - `src/modules/orders/order.status.ts` — `canTransition`, `shouldDebitStock`, `shouldReplenishStock`.
  - `prisma/schema.prisma` — `datasource db` (mysql), `model Order`, `model OrderStatusHistory`, ids `@default(uuid()) @db.Char(36)`.
