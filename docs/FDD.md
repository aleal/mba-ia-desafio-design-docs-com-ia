# FDD — Sistema de Webhooks de Notificação de Pedidos

| Campo | Valor |
|---|---|
| **Feature** | Webhooks outbound de mudança de status de pedido |
| **Status** | Em revisão (Bruno e Diego antes de codar, [09:50] Larissa; revisão de segurança da Sofia antes do deploy, [09:46] Sofia) |
| **Documentos relacionados** | [RFC](RFC.md) · [PRD](PRD.md) · [ADRs](adrs/) |

**Convenções deste documento**

- **[hh:mm] Nome**: fala da reunião (`TRANSCRICAO.md`).
- **Detalhe de implementação proposto**: algo que a reunião não fixou e este FDD fixa para dar para codar. Sempre que existe, indica o arquivo do código cujo padrão foi seguido.
- **Assumido até a decisão da Q*n* do RFC**: questão que o [RFC, seção 6](RFC.md#6-questões-em-aberto) deixou aberta. O contrato adota uma das opções ditas na reunião, mas a decisão continua com quem o RFC aponta.
- **QF-*n***: questão nova, levantada neste FDD (seção 13.2).
- **(NOVO)**: arquivo que ainda não existe no repositório.

---

## 1. Contexto e motivação técnica

Clientes B2B fazem polling em `GET /api/v1/orders` para descobrir mudanças de status ([09:00] Marcos) e querem ser avisados em menos de 10 s ([09:02] Marcos). O problema, as alternativas e a argumentação estão no [RFC](RFC.md). As decisões estão nos ADRs:

| Tema | ADR |
|---|---|
| Outbox no MySQL, gravada na transação de `changeStatus` | [ADR-001](adrs/ADR-001-outbox-no-mysql.md) |
| Worker único, processo separado, polling de 2 s | [ADR-002](adrs/ADR-002-worker-em-processo-separado-com-polling.md) |
| Backoff 1m/5m/30m/2h/12h, DLQ e replay | [ADR-003](adrs/ADR-003-retry-com-backoff-exponencial-e-dlq.md) |
| HMAC-SHA256, secret por endpoint, rotação com 24 h | [ADR-004](adrs/ADR-004-hmac-sha256-com-secret-por-endpoint.md) |
| At-least-once com `X-Event-Id` | [ADR-005](adrs/ADR-005-entrega-at-least-once-com-x-event-id.md) |
| Reuso dos padrões do projeto e prefixo `WEBHOOK_` | [ADR-006](adrs/ADR-006-reuso-dos-padroes-existentes-do-projeto.md) |
| Snapshot do payload e filtro por status na inserção | [ADR-007](adrs/ADR-007-snapshot-do-payload-e-filtro-na-insercao.md) |

Este FDD não volta à argumentação: ele descreve **como construir**, ou seja, modelo de dados, fluxos, contratos, erros, resiliência, observabilidade e os pontos de integração com o código atual.

---

## 2. Objetivos técnicos

| # | Objetivo | Valor | Origem | Como medir |
|---|---|---|---|---|
| OT-1 | Latência entre o commit da mudança de status e a entrega para um cliente saudável | **< 10 s** | [09:02] Marcos | `deliveredAt - createdAt` da outbox (consulta M5, seção 9.1) |
| OT-2 | Intervalo de polling do worker | **2 s** | [09:09] Diego; [09:10] Larissa | Constante `POLL_INTERVAL_MS = 2000`; teste unitário do loop |
| OT-3 | Timeout por chamada HTTP de saída | **10 s** (estourou = falha → retry) | [09:42] Diego | `AbortSignal.timeout(10_000)`; teste com servidor que não responde |
| OT-4 | Tamanho máximo do corpo enviado | **64 KB**, erro se passar (não trunca) | [09:24] Diego; [09:24] Larissa | `Buffer.byteLength(body) > 65_536` → DLQ com `WEBHOOK_PAYLOAD_TOO_LARGE`. *Detalhe proposto:* 64 KB lido como 64 × 1024 bytes |
| OT-5 | Progressão de retry | **1 min, 5 min, 30 min, 2 h, 12 h** | [09:17] Diego; [09:17] Larissa | `RETRY_SCHEDULE_MS`; teste de tabela do agendamento |
| OT-6 | Teto de tentativas | **"5 tentativas"**, com contagem ambígua (Q3) | [09:48] Larissa | `MAX_DELIVERY_ATTEMPTS` parametrizável (seção 5.3) |
| OT-7 | Validade da secret antiga após rotação | **24 h** | [09:21] Sofia | `previousSecretExpiresAt = rotação + 24 h`; teste com relógio injetado |
| OT-8 | Atomicidade entre status e evento | Rollback de um desfaz o outro | [09:06] Diego; [09:40] Bruno | Teste: falha forçada na outbox mantém o status anterior |
| OT-9 | Nenhuma infraestrutura nova | Só MySQL, Prisma e Node | [09:07] Diego; [09:11] Diego | `package.json` sem dependências novas (seção 10) |

O "2 segundos" da reunião foi chamado de "latência mínima" ([09:10] Larissa). Na prática é o atraso **máximo de detecção** que o polling acrescenta. OT-1 é o objetivo que vale; o risco de um cliente lento estourá-lo está na seção 13.

---

## 3. Escopo e exclusões

### 3.1 Dentro do escopo

- Tabelas de configuração de webhook, outbox, dead letter e histórico de entregas (seção 4).
- `publishWebhookEvent(tx, order, fromStatus, toStatus)` chamado **somente** em `OrderService.changeStatus` ([09:40] Bruno; [09:41] Bruno).
- Worker `src/worker.ts` (NOVO) com `npm run worker` ([09:11] Larissa).
- Endpoints de CRUD, rotação de secret, histórico de entregas e replay de DLQ (seção 6).
- Assinatura HMAC-SHA256, headers de saída e payload JSON ([09:43] Diego; [09:44] Diego; [09:44] Sofia).

### 3.2 Exclusões

| Item | Situação | Origem |
|---|---|---|
| E-mail de alerta ao cliente quando o webhook falha | Próxima fase | [09:37] Larissa |
| Dashboard visual | Fora de escopo, é projeto do time de frontend | [09:40] Larissa |
| Rate limiting de saída | Não será implementado; "observar e decidir depois" (Q1 do RFC) | [09:39] Larissa |
| Arquivamento das linhas entregues (~30 dias) | Fora de escopo desta feature | [09:08] Diego |
| Múltiplos workers, particionamento por `order_id`, lock pessimista | Futuro | [09:13] Diego |
| Exactly-once | Descartado; a garantia é at-least-once | [09:25] Diego |
| Evento na **criação** do pedido (`OrderService.create`) | Fora. A reunião só incluiu `changeStatus` ([09:40] Bruno). `create` grava `null → PENDING` em `order_status_history` na própria transação, mas não chama `publishWebhookEvent`. Por isso um filtro com `PENDING` nunca dispara: nenhuma transição válida leva a `PENDING` (`src/modules/orders/order.status.ts`) | [09:40] Bruno |
| Webhooks inbound | Excluído | [09:02] Marcos |
| `items` no payload | Excluído; o cliente consulta `GET /api/v1/orders/:id` | [09:43] Diego |

---

## 4. Modelo de dados

### 4.1 Convenções seguidas (de `prisma/schema.prisma`)

- IDs `String @id @default(uuid()) @db.Char(36)` ("Tudo é uuid", [09:51] Larissa).
- Campos em camelCase **sem** `@map` de coluna. As colunas físicas ficam em camelCase, como em `prisma/migrations/20260519182739_init/migration.sql` (`stockQuantity`, `createdAt`). O "created_at" de [09:08] Diego é a coluna `createdAt`.
- Tabelas em snake_case via `@@map`; índices com `@@index`.
- Enums em inglês e MAIÚSCULAS, como `OrderStatus` e `UserRole`.
- Boolean de ativação `active Boolean @default(true)`, como em `Product`.
- JSON em coluna `Json`, como em `Customer.address`.

### 4.2 Diagrama

```mermaid
erDiagram
    customers ||--o{ webhooks : "customerId (Cascade)"
    webhooks ||--o{ webhook_outbox : "webhookId (Cascade)"
    webhooks ||--o{ webhook_deliveries : "webhookId (Cascade)"
    webhook_outbox ||--o{ webhook_deliveries : "outboxEventId (Cascade)"
    webhook_outbox ||--o{ webhook_dead_letter : "outboxEventId (Cascade)"
    orders ..o{ webhook_outbox : "orderId (SEM FK, snapshot)"
```

### 4.3 Modelos Prisma

Os modelos entram em `prisma/schema.prisma`. O model `Customer` ganha só o campo de relação inverso `webhooks Webhook[]`, que o Prisma exige (é campo virtual e não altera a tabela `customers`).

```prisma
enum WebhookOutboxStatus {
  PENDING     // "pendente"   ([09:08] Diego)
  PROCESSING  // "processando"
  FAILED      // "falhou"
  DELIVERED   // "entregue"
}

/// Configuração de um endpoint de webhook ("url + secret + customer_id + estado ativo", [09:21] Bruno/Sofia).
model Webhook {
  id                      String    @id @default(uuid()) @db.Char(36)
  customerId              String    @db.Char(36)
  url                     String    @db.VarChar(2048)   // detalhe proposto: tamanho
  statuses                Json                          // lista de OrderStatus que o endpoint ouve ([09:33] Marcos)
  secret                  String    @db.VarChar(128)    // ver Q4 do RFC (armazenamento)
  previousSecret          String?   @db.VarChar(128)    // detalhe proposto: rotação ([09:21] Sofia)
  previousSecretExpiresAt DateTime?                     // detalhe proposto: fim das 24 h
  active                  Boolean   @default(true)
  createdAt               DateTime  @default(now())
  updatedAt               DateTime  @updatedAt

  customer     Customer             @relation(fields: [customerId], references: [id], onDelete: Cascade)
  outboxEvents WebhookOutboxEvent[]
  deliveries   WebhookDelivery[]

  @@index([customerId])
  @@map("webhooks")
}

/// Outbox ([09:06] Diego). Uma linha por (mudança de status × webhook interessado).
model WebhookOutboxEvent {
  id            String              @id @db.Char(36)          // = event_id / X-Event-Id; gerado na aplicação (uuid v4)
  webhookId     String              @db.Char(36)
  orderId       String              @db.Char(36)              // SEM FK para orders (ver 4.4)
  eventType     String              @db.VarChar(64)           // "order.status_changed"
  payload       Json                                          // snapshot renderizado na inserção ([09:52] Larissa)
  status        WebhookOutboxStatus @default(PENDING)
  attempts      Int                 @default(0)               // detalhe proposto: envios já feitos
  nextAttemptAt DateTime            @default(now())           // detalhe proposto: agenda do retry
  lockedAt      DateTime?                                     // detalhe proposto: quando foi para PROCESSING
  lastError     String?             @db.VarChar(500)          // detalhe proposto: último código/motivo
  deliveredAt   DateTime?                                     // detalhe proposto: para medir OT-1
  createdAt     DateTime            @default(now())
  updatedAt     DateTime            @updatedAt

  webhook     Webhook             @relation(fields: [webhookId], references: [id], onDelete: Cascade)
  deliveries  WebhookDelivery[]
  deadLetters WebhookDeadLetter[]

  @@index([status])                                           // [09:08] Diego
  @@index([createdAt])                                        // [09:08] Diego
  @@index([status, nextAttemptAt, createdAt])                 // detalhe proposto: consulta do worker
  @@index([webhookId])
  @@index([orderId])
  @@map("webhook_outbox")
}

/// DLQ em tabela separada: "a payload, motivo da falha e timestamp" ([09:18] Diego).
model WebhookDeadLetter {
  id            String    @id @default(uuid()) @db.Char(36)
  outboxEventId String    @db.Char(36)
  webhookId     String    @db.Char(36)                       // desnormalizado para consulta; a FK real vem via outbox
  payload       Json
  failureCode   String    @db.VarChar(64)                    // detalhe proposto: código da seção 7.2
  failureReason String    @db.VarChar(500)                   // "motivo da falha"
  attempts      Int                                          // detalhe proposto
  failedAt      DateTime  @default(now())                    // "timestamp"
  replayedAt    DateTime?                                    // detalhe proposto: auditoria ([09:36] Sofia)
  replayedById  String?   @db.Char(36)                       // detalhe proposto: quem fez o replay; sem FK (ver 4.4)

  outboxEvent WebhookOutboxEvent @relation(fields: [outboxEventId], references: [id], onDelete: Cascade)

  @@index([outboxEventId])
  @@index([webhookId])
  @@index([failedAt])
  @@map("webhook_dead_letter")
}

/// Histórico de entregas: "sucesso/falha, payload, response, tempo de resposta" ([09:34] Marcos).
/// Uma linha por tentativa de envio.
model WebhookDelivery {
  id            String   @id @default(uuid()) @db.Char(36)
  webhookId     String   @db.Char(36)
  outboxEventId String   @db.Char(36)
  attempt       Int                                          // 1 = envio inicial
  success       Boolean
  httpStatus    Int?                                         // null em timeout/erro de rede
  responseBody  String?  @db.Text                            // detalhe proposto: truncado em RESPONSE_BODY_MAX_BYTES
  errorCode     String?  @db.VarChar(64)                     // código de falha da seção 7.2
  durationMs    Int
  createdAt     DateTime @default(now())

  webhook     Webhook            @relation(fields: [webhookId], references: [id], onDelete: Cascade)
  outboxEvent WebhookOutboxEvent @relation(fields: [outboxEventId], references: [id], onDelete: Cascade)

  @@index([webhookId, createdAt])
  @@index([outboxEventId])
  @@map("webhook_deliveries")
}
```

### 4.4 Decisões de modelagem (todas são detalhes de implementação propostos)

1. **Outbox sem FK para `orders`.** `OrderService.delete` (`src/modules/orders/order.service.ts`) apaga pedidos em `PENDING`/`CANCELLED`, e `order_items` e `order_status_history` têm `ON DELETE CASCADE` (`prisma/schema.prisma`; `migration.sql`). Com FK em cascade, apagar um pedido `CANCELLED` apagaria o evento `→ CANCELLED` ainda não entregue. Com FK `RESTRICT`, o `DELETE /api/v1/orders/:id` passaria a falhar com `P2003`, que o `errorMiddleware` não trata (só `P2002` e `P2025`) e devolveria 500, mudando um comportamento existente. Como a outbox guarda um **snapshot** ([09:52] Larissa; ADR-007), ela não precisa do pedido vivo. `orderId` fica só como coluna indexada, para consulta e correlação.
2. **Uma linha de outbox por webhook interessado** (fan-out na inserção). Cada endpoint tem secret, filtro, estado de retry e `X-Webhook-Id` próprios ([09:21] Sofia; [09:44] Sofia). Logo, **`event_id` = `webhook_outbox.id`**: "um UUID gerado quando o evento entra na outbox. É único por evento" ([09:25] Diego), entendendo "evento" como a entrega lógica para um endpoint. O id é gerado na aplicação com `uuid` v4 (padrão de `src/middlewares/request-logger.middleware.ts`) porque precisa entrar no payload antes do `INSERT`.
3. **Estados da outbox.** `PENDING` cobre tanto "aguardando primeiro envio" quanto "aguardando retry" (`nextAttemptAt` no futuro). `PROCESSING` significa reivindicado pelo worker. `DELIVERED` é terminal. `FAILED` também é terminal: as tentativas acabaram e **uma linha foi copiada para `webhook_dead_letter`**. A linha `FAILED` continua na outbox para que o replay devolva o **mesmo** `event_id`. O worker só lê `PENDING`, então a DLQ separada mantém a leitura da outbox "mais limpa" ([09:18] Diego).
4. **`statuses` em `Json`.** O MySQL não tem coluna array, e o Prisma no MySQL não suporta listas escalares. O filtro é feito em memória sobre os webhooks ativos do customer, que são poucos e indexados por `customerId`. O Zod valida cada item contra `OrderStatus`, como `updateOrderStatusSchema` faz em `src/modules/orders/order.schemas.ts`.
5. **`Webhook → Customer` com `onDelete: Cascade`**, no padrão de `OrderItem → Order`. Com `RESTRICT`, `DELETE /api/v1/customers/:id` de um customer com webhooks viraria 500 (`P2003` não tratado). Um customer com pedidos já não pode ser apagado, por causa da FK `RESTRICT` de `orders`.
6. **`replayedById` sem FK para `users`.** O registro de auditoria precisa sobreviver independentemente do usuário, e uma FK exigiria campo inverso no model `User`. Sem FK, o model `User` fica intocado.
7. **Exclusão do webhook é física, com cascade** para outbox, entregas e dead letter. Eventos pendentes de um endpoint removido não têm mais destino nem secret para assinar. A corrida com o worker está tratada em 8.6.
8. **Payload como `Json`:** o MySQL normaliza a ordem das chaves de colunas JSON. Por isso a assinatura **nunca é pré-calculada**. O worker serializa (`JSON.stringify`) e assina os mesmos bytes que envia (seção 5.2). Retries e replays de um mesmo evento enviam bytes idênticos, porque o JSON armazenado não muda.

### 4.5 Migração

Executar `npm run db:migrate -- --name webhooks` (script `db:migrate` = `prisma migrate dev`, `package.json`). Isso gera `prisma/migrations/<timestamp>_webhooks/migration.sql` (NOVO), só com `CREATE TABLE`, índices e FKs das quatro tabelas novas. Nenhuma tabela existente é alterada.

---

## 5. Fluxos detalhados

### 5.1 Criação do evento na outbox dentro de `changeStatus`

```mermaid
sequenceDiagram
    autonumber
    participant C as Cliente da API (operador)
    participant OC as OrderController
    participant OS as OrderService.changeStatus
    participant TX as prisma.$transaction (tx)
    participant PUB as publishWebhookEvent (NOVO)
    C->>OC: PATCH /api/v1/orders/:id/status {toStatus}
    OC->>OS: changeStatus(id, input, userId)
    OS->>TX: abre transação
    TX->>TX: findUnique(order + items), canTransition
    TX->>TX: debitStock / replenishStock (se aplicável)
    TX->>TX: order.update + orderStatusHistory.create
    OS->>PUB: publishWebhookEvent(tx, order, from, to)
    PUB->>TX: webhook.findMany({customerId, active: true})
    alt nenhum webhook ouve "to"
        PUB-->>OS: 0 (nada inserido)
    else há interessados
        PUB->>TX: webhookOutboxEvent.createMany(snapshot por webhook)
        PUB-->>OS: n
    end
    TX->>TX: findUnique(refreshed)
    TX-->>OS: commit (status + eventos) ou rollback (tudo)
    OS-->>OC: pedido atualizado
    OC-->>C: 200
```

**Passos**

1. `changeStatus` segue igual até `tx.orderStatusHistory.create`. As validações (`from === to`, `canTransition`) acontecem antes, então transição inválida não gera evento.
2. Logo depois do `orderStatusHistory.create` e antes do `findUnique` final, o service chama `await publishWebhookEvent(tx, order, from, to)`. `order` é o objeto já lido no início da transação; dele só se usa `id`, `orderNumber`, `customerId` e `totalCents`.
3. `publishWebhookEvent` (em `src/modules/webhooks/webhook.publisher.ts`, NOVO) busca os webhooks **ativos** do customer pelo mesmo `tx` e filtra os que têm `to` em `statuses` (filtro na inserção, [09:34] Bruno). Ignorar inativos é detalhe proposto.
4. Sem interessados, nada é inserido ("nem insere", [09:34] Bruno).
5. Com interessados, para cada webhook: gera `id = uuidv4()` e monta o snapshot ([09:52] Larissa) com os campos de [09:43] Diego (seção 6.3). `timestamp` é o instante da inserção em ISO 8601 (`new Date().toISOString()`), um só para todos os webhooks da mesma mudança. Tudo é gravado com um único `createMany`, `status = PENDING`, `nextAttemptAt = now`.
6. Se qualquer `INSERT` falhar, a exceção sobe, o `$transaction` faz rollback e a mudança de status é desfeita ([09:40] Bruno; [09:41] Diego). O erro chega ao `errorMiddleware` como hoje.
7. **Não** se loga nada dentro da transação, porque um log de "evento enfileirado" seguido de rollback seria falso. O primeiro log do evento é do worker (seção 9.2).
8. **O limite de 64 KB não é checado aqui** (justificativa em 8.5).

Esboço (detalhe de implementação proposto):

```ts
// src/modules/webhooks/webhook.publisher.ts (NOVO)
import type { Order, OrderStatus, Prisma } from '@prisma/client';
import { v4 as uuidv4 } from 'uuid';

export const ORDER_STATUS_CHANGED = 'order.status_changed';

export async function publishWebhookEvent(
  tx: Prisma.TransactionClient,
  order: Pick<Order, 'id' | 'orderNumber' | 'customerId' | 'totalCents'>,
  fromStatus: OrderStatus,
  toStatus: OrderStatus,
): Promise<number> {
  const webhooks = await tx.webhook.findMany({
    where: { customerId: order.customerId, active: true },
    select: { id: true, statuses: true },
  });
  const targets = webhooks.filter((w) => (w.statuses as OrderStatus[]).includes(toStatus));
  if (targets.length === 0) return 0;

  const timestamp = new Date().toISOString();
  await tx.webhookOutboxEvent.createMany({
    data: targets.map((w) => {
      const id = uuidv4();
      return {
        id,
        webhookId: w.id,
        orderId: order.id,
        eventType: ORDER_STATUS_CHANGED,
        payload: {
          event_id: id,
          event_type: ORDER_STATUS_CHANGED,
          timestamp,
          order_id: order.id,
          order_number: order.orderNumber,
          from_status: fromStatus,
          to_status: toStatus,
          customer_id: order.customerId,
          total_cents: order.totalCents,
        },
      };
    }),
  });
  return targets.length;
}
```

### 5.2 Processamento pelo worker

```mermaid
sequenceDiagram
    autonumber
    participant W as src/worker.ts (NOVO)
    participant P as WebhookProcessor (NOVO)
    participant DB as MySQL (PrismaClient do worker)
    participant CL as Endpoint do cliente
    loop a cada 2 s (ou imediatamente se o lote veio cheio)
        W->>P: runCycle()
        P->>DB: SELECT PENDING com nextAttemptAt <= now ORDER BY createdAt LIMIT BATCH_SIZE
        P->>DB: UPDATE → PROCESSING, lockedAt = now (WHERE status = PENDING)
        loop cada evento, em sequência
            P->>DB: carrega webhook (url, secret, previousSecret, active)
            P->>P: body = JSON.stringify(payload); checa 64 KB
            P->>P: X-Signature = HMAC-SHA256(secret, body)
            P->>CL: POST url (headers, body), timeout 10 s
            CL-->>P: resposta / timeout / erro de rede
            P->>DB: $transaction: INSERT webhook_deliveries + UPDATE outbox (DELIVERED | PENDING+backoff | FAILED+DLQ)
        end
    end
```

**Passos**

1. **Boot.** `src/worker.ts` (NOVO) importa `prisma` de `src/config/database.ts`. Por ser outro processo Node, a instância é nova: "PrismaClient é por processo" ([09:30] Bruno). Em seguida recupera eventos presos (8.4), loga `webhook_worker_started` e entra no loop.
2. **Seleção.** Busca `status = PENDING AND nextAttemptAt <= now()`, `ORDER BY createdAt ASC`, `LIMIT BATCH_SIZE`, com "pendentes mais antigos" ([09:09] Diego), "batch pequeno" ([09:08] Diego) e ordem por `created_at` ([09:12] Diego). *Detalhe proposto:* `BATCH_SIZE = 10`, constante em `webhook.config.ts` (NOVO). Com timeout de 10 s, um lote de 10 eventos lentos já ocupa 100 s, por isso o lote não deve crescer sem medir (seção 13).
3. **Reivindicação.** `updateMany({ where: { id: { in: ids }, status: 'PENDING' }, data: { status: 'PROCESSING', lockedAt: now } })`. Com worker único (ADR-002) não existe disputa; o filtro `status: PENDING` protege contra um replay concorrente.
4. **Processamento sequencial**, na ordem de `createdAt`, sem paralelismo dentro do lote, para preservar a ordem por pedido ([09:12] Diego). Para cada evento:
   1. Carrega o webhook. Se ele foi removido, a linha já sumiu por cascade e o evento é descartado com log `webhook_event_discarded`. Se está `active = false`, o evento vai direto para a DLQ com `WEBHOOK_INACTIVE` (*detalhe proposto*; o replay funciona depois de reativar).
   2. `body = JSON.stringify(event.payload)`. Se `Buffer.byteLength(body, 'utf8') > MAX_PAYLOAD_BYTES`, vai direto para a DLQ com `WEBHOOK_PAYLOAD_TOO_LARGE`, sem enviar e sem retry ("erro caso ultrapasse", [09:24] Larissa).
   3. Assina: `createHmac('sha256', secret).update(body).digest('hex')`, mais a assinatura com a secret anterior se ela estiver dentro das 24 h (5.5).
   4. `fetch(url, { method: 'POST', headers, body, redirect: 'manual', signal: AbortSignal.timeout(HTTP_TIMEOUT_MS) })`, com os headers da seção 6.3.
   5. Classifica o resultado (sucesso = 2xx; critério proposto em 6.3) e mede `durationMs` com `process.hrtime.bigint()`, como em `src/middlewares/request-logger.middleware.ts`.
   6. Lê no máximo `RESPONSE_BODY_MAX_BYTES` do corpo da resposta (*detalhe proposto*: 2048 bytes), para guardar no histórico sem inflar a tabela.
   7. Numa única `prisma.$transaction([...])`: `INSERT` em `webhook_deliveries` (`attempt = attempts + 1`) e `UPDATE` da outbox:
      - sucesso → `DELIVERED`, `deliveredAt = now`, `attempts + 1`;
      - falha → seção 5.3.
   8. Loga `webhook_delivery_succeeded` ou `webhook_delivery_failed` (seção 9.2).
5. **Cadência.** Se o lote voltou com menos de `BATCH_SIZE` eventos, dorme `POLL_INTERVAL_MS = 2000` ([09:09] Diego). Se voltou cheio, roda o próximo ciclo de imediato para esvaziar a fila (*detalhe proposto*, a favor de OT-1). O sono é interrompível pelo shutdown (8.7).
6. **Erro inesperado no ciclo** (banco fora, por exemplo): loga `webhook_worker_cycle_failed` com `err` e tenta no próximo ciclo. Eventos já reivindicados ficam em `PROCESSING` até a recuperação (8.4).

O worker roda fora do Express, então o `errorMiddleware` não o cobre. Todo erro é tratado e logado no próprio processor (ADR-002; [09:29] Bruno vale só para a API).

### 5.3 Retry com backoff

```mermaid
sequenceDiagram
    autonumber
    participant P as WebhookProcessor
    participant DB as MySQL
    P->>P: falha (timeout, rede ou não-2xx); attempts := attempts + 1
    P->>P: delay = nextRetryDelayMs(attempts)
    alt delay != null
        P->>DB: outbox: status=PENDING, nextAttemptAt=now+delay, lastError, lockedAt=null
    else tentativas esgotadas
        P->>DB: outbox: status=FAILED + INSERT webhook_dead_letter (mesma transação)
    end
```

**A ambiguidade (Q3 do RFC).** "5 tentativas" ([09:48] Larissa) e cinco intervalos 1m/5m/30m/2h/12h ([09:17] Diego). Com todos os intervalos em uso, são 1 envio inicial + 5 retries = **6 envios** e ~14h36, o "quase 15 horas" de [09:17] Diego. Com 5 envios no total, o intervalo de 12 h nunca acontece e a janela fica em ~2h36. Ver [ADR-003](adrs/ADR-003-retry-com-backoff-exponencial-e-dlq.md).

**Contrato adotado:** 6 envios (1 inicial + 5 retries), **assumido até a decisão da Q3 do RFC**. É a única leitura em que valem ao mesmo tempo os cinco intervalos e o "quase 15 horas" que Marcos aceitou ([09:17] Marcos).

**Implementação parametrizável** (detalhe proposto). A decisão da Q3 muda **uma constante**, sem refatoração:

```ts
// src/modules/webhooks/webhook.config.ts (NOVO)
const MIN = 60_000;
const HOUR = 60 * MIN;

export const POLL_INTERVAL_MS = 2_000;                     // [09:09] Diego
export const HTTP_TIMEOUT_MS = 10_000;                     // [09:42] Diego
export const MAX_PAYLOAD_BYTES = 64 * 1024;                // [09:24] Larissa
export const SECRET_GRACE_PERIOD_MS = 24 * HOUR;           // [09:21] Sofia
export const RETRY_SCHEDULE_MS = [1 * MIN, 5 * MIN, 30 * MIN, 2 * HOUR, 12 * HOUR] as const; // [09:17] Diego

/** Total de envios (inicial + retries). Assumido até a decisão da Q3 do RFC.
 *  6 = usa os 5 intervalos ("quase 15 horas"); 5 = o intervalo de 12 h nunca é usado. */
export const MAX_DELIVERY_ATTEMPTS = 6;

export const BATCH_SIZE = 10;                              // detalhe proposto ("batch pequeno")
export const RESPONSE_BODY_MAX_BYTES = 2_048;              // detalhe proposto

/** attemptsMade = envios já feitos (>= 1). null => vai para a DLQ. */
export function nextRetryDelayMs(attemptsMade: number): number | null {
  if (attemptsMade >= MAX_DELIVERY_ATTEMPTS) return null;
  return RETRY_SCHEDULE_MS[Math.min(attemptsMade, RETRY_SCHEDULE_MS.length) - 1]!;
}
```

| Envio (`attempt`) | Falhou → próximo envio em | Acumulado desde a 1ª falha |
|---|---|---|
| 1 (inicial) | 1 min | 1 min |
| 2 | 5 min | 6 min |
| 3 | 30 min | 36 min |
| 4 | 2 h | 2h36 |
| 5 | 12 h (não ocorre se a Q3 fixar 5 envios) | 14h36 |
| 6 | — → DLQ | — |

O intervalo conta a partir do fim do envio que falhou: `nextAttemptAt = now + delay`. Não há distinção entre 4xx e 5xx, já que a reunião só definiu timeout como falha ([09:42] Diego). Toda falha entra no mesmo backoff (*detalhe proposto*, revisável com dados reais).

### 5.4 Envio para a DLQ e replay admin

```mermaid
sequenceDiagram
    autonumber
    participant P as WebhookProcessor
    participant A as ADMIN
    participant API as POST /api/v1/admin/webhooks/dead-letter/:id/replay
    participant DB as MySQL
    P->>DB: $transaction: outbox.status=FAILED, lastError + INSERT webhook_dead_letter
    P->>P: log webhook_event_dead_lettered
    A->>API: Bearer JWT (role ADMIN)
    API->>API: authenticate → requireRole('ADMIN') → validate(params)
    API->>DB: $transaction: dead_letter.updateMany(id, replayedAt IS NULL) + outbox.updateMany(status=FAILED → PENDING, attempts=0, nextAttemptAt=now)
    API->>API: log webhook_dead_letter_replayed (adminUserId, requestId)
    API-->>A: 200 {eventId, status: "PENDING", ...}
    Note over P,DB: próximo ciclo do worker reenvia com o MESMO event_id
```

**Envio para a DLQ** (worker):

1. Acontece quando `nextRetryDelayMs` devolve `null` (`WEBHOOK_MAX_ATTEMPTS_EXCEEDED`), quando o payload passa de 64 KB (`WEBHOOK_PAYLOAD_TOO_LARGE`) ou quando o webhook está inativo (`WEBHOOK_INACTIVE`).
2. Numa única transação: outbox → `FAILED` com `lastError`, e `INSERT` em `webhook_dead_letter` com `payload` (cópia do snapshot), `failureCode`, `failureReason` (por exemplo, `"HTTP 503 after 6 attempts"`), `attempts` e `failedAt` ([09:18] Diego).
3. Loga `webhook_event_dead_lettered` em `warn`.

**Replay** ([09:18] Diego; [09:35] Diego; ADMIN, [09:36] Sofia):

1. `authenticate` → `requireRole('ADMIN')` → `validate({ params })`, os mesmos middlewares de `src/modules/users/user.routes.ts`.
2. O service carrega a dead letter (senão, `WEBHOOK_DEAD_LETTER_NOT_FOUND`) e o webhook. Se o webhook estiver inativo → `WEBHOOK_INACTIVE`. Se o payload passar de 64 KB → `WEBHOOK_PAYLOAD_TOO_LARGE`, porque o reenvio falharia de novo.
3. Em transação: `webhookDeadLetter.updateMany({ where: { id, replayedAt: null }, data: { replayedAt: now, replayedById: req.user.id } })` e `webhookOutboxEvent.updateMany({ where: { id: outboxEventId, status: 'FAILED' }, data: { status: 'PENDING', attempts: 0, nextAttemptAt: now, lockedAt: null, lastError: null } })`. Se algum `count` for 0 → `WEBHOOK_DEAD_LETTER_ALREADY_REPLAYED`, e o rollback desfaz a outra atualização.
4. "Recoloca na outbox como pendente" ([09:18] Diego) **reaproveitando a linha original**. O `event_id` continua o mesmo, o que permite ao cliente deduplicar se já tiver processado a entrega (ADR-005). O payload também continua o mesmo, com o `timestamp` original; só o `X-Timestamp` muda, porque é o horário do envio ([09:44] Diego).
5. Auditoria "logar quem fez o replay" ([09:36] Sofia), em duas camadas: (a) `replayedAt` e `replayedById` gravados na dead letter; (b) log `webhook_dead_letter_replayed` com `adminUserId`, `requestId`, `deadLetterId` e `eventId`. A forma da auditoria é detalhe proposto.
6. O contador volta a 0, então o evento ganha de novo a janela completa de backoff (*detalhe proposto*).

### 5.5 Rotação de secret com grace period de 24 h

```mermaid
sequenceDiagram
    autonumber
    participant U as Usuário autenticado
    participant API as POST /api/v1/webhooks/:id/rotate-secret
    participant DB as MySQL
    participant P as WebhookProcessor
    participant CL as Endpoint do cliente
    U->>API: rotate-secret
    API->>DB: previousSecret=secret, previousSecretExpiresAt=now+24h, secret=nova
    API-->>U: 200 {secret: nova, previousSecretExpiresAt}
    Note over P,CL: durante as 24 h
    P->>P: sig1 = HMAC(nova, body); sig2 = HMAC(antiga, body)
    P->>CL: X-Signature: sig1,sig2
    Note over P,CL: após previousSecretExpiresAt
    P->>CL: X-Signature: sig1
```

**Passos**

1. O cliente pede uma nova secret pela API ([09:21] Sofia). A rota não foi nomeada na reunião; `POST /api/v1/webhooks/:id/rotate-secret` é detalhe proposto.
2. Gera `randomBytes(32).toString('hex')` (`node:crypto`; *detalhe proposto*, sujeito à revisão da Sofia, [09:46] Sofia).
3. Atualiza numa única operação: `previousSecret = secret`, `previousSecretExpiresAt = now + 24 h`, `secret = nova`. A nova é devolvida **só nesta resposta**.
4. Uma segunda rotação dentro das 24 h descarta de imediato a secret anterior a ela (só uma secret antiga é mantida). *Detalhe proposto:* quem rotaciona duas vezes seguidas está, em geral, reagindo a um vazamento.
5. **O que o worker usa para assinar durante a janela.** A reunião disse que "a antiga fica válida por 24 horas em paralelo" ([09:21] Sofia), mas não disse como isso funciona num fluxo outbound, em que quem valida é o cliente. Este FDD adota **duas assinaturas** no mesmo `X-Signature`, separadas por vírgula, primeiro a nova e depois a antiga, enquanto `previousSecretExpiresAt > now`. É a única opção em que o "em paralelo" tem efeito: um cliente que ainda não migrou valida com a antiga, um que já migrou valida com a nova. Assinar só com a nova quebraria quem não migrou; assinar só com a antiga quebraria quem migrou cedo. **Assumido até a decisão da QF-1** (seção 13.2, a validar com a Sofia).
6. A expiração é preguiçosa: o worker compara `previousSecretExpiresAt` com o relógio a cada envio. Não é preciso job de limpeza. A coluna é sobrescrita na próxima rotação.

---

## 6. Contratos públicos

### 6.1 Convenções comuns da API

- **Prefixo:** tudo sob `/api/v1`, porque `src/app.ts` monta `app.use('/api/v1', buildApiRouter(controllers))`.
- **Autenticação:** `Authorization: Bearer <JWT>` via `authenticate` (`src/middlewares/auth.middleware.ts`). CRUD aceita qualquer role autenticada ([09:37] Sofia). Replay exige `requireRole('ADMIN')` ([09:36] Larissa).
- **Request ID:** toda resposta traz `X-Request-Id`, gerado ou propagado por `src/middlewares/request-logger.middleware.ts`.
- **Corpo das respostas:** camelCase, como os demais recursos (objetos Prisma devolvidos pelos controllers). O payload **de saída** para o cliente é snake_case ([09:43] Diego). São contratos diferentes.
- **Erros:** formato de `src/middlewares/error.middleware.ts`:
  ```json
  { "error": { "code": "WEBHOOK_NOT_FOUND", "message": "Webhook not found" } }
  ```
  `details` só aparece quando existe. Erros de Zod chegam via `validate` (`src/middlewares/validate.middleware.ts`) como:
  ```json
  { "error": { "code": "VALIDATION_ERROR", "message": "Validation failed",
      "details": [ { "path": "url", "message": "url must use https" } ] } }
  ```
- **Listagens paginadas:** `{ data, pagination: { page, pageSize, total, totalPages } }` via `paginated()` de `src/shared/http/response.ts`; query `page`/`pageSize` no padrão de `listOrdersQuerySchema` (`src/modules/orders/order.schemas.ts`).
- **Erros comuns a todos os endpoints:** `401 UNAUTHORIZED` (sem token ou token inválido), `400 VALIDATION_ERROR` (params/body/query), `500 INTERNAL_SERVER_ERROR`. São gerados pelo código existente e não levam prefixo `WEBHOOK_`.
- **`customerId` no path** (`/customers/:customerId/webhooks`), **assumido até a decisão da Q2 do RFC**. Larissa ofereceu "no body ou no path" ([09:32] Larissa). Path foi escolhido porque o `GET` de listagem não tem body. Se a Q2 fechar em body, criação vira `POST /api/v1/webhooks` com `customerId` no corpo e só a listagem continua no path.
- **Acesso por customer:** qualquer usuário autenticado administra webhooks de qualquer customer, **assumido até a decisão da Q5 do RFC** ([09:37] Sofia: "Por enquanto sim"). O código não tem vínculo User↔Customer (seção 13).

### 6.2 Endpoints

#### 6.2.1 Criar webhook — `POST /api/v1/customers/:customerId/webhooks`

- **Auth:** `authenticate` (qualquer role).
- **Headers:** `Authorization`, `Content-Type: application/json`.
- **Semântica:** cadastra um endpoint ([09:31] Marcos). A **secret é gerada pela plataforma e devolvida somente nesta resposta** ([09:31] Marcos). Nenhum outro endpoint a devolve, exceto a rotação (6.2.5). A URL precisa ser `https` ([09:23] Sofia) e `statuses` são os status que o endpoint quer ouvir ([09:33] Marcos).
- **Validação (Zod, `webhook.schemas.ts`, NOVO):** `url: z.string().url().max(2048).refine(u => u.startsWith('https://'), 'url must use https')`; `statuses: z.array(z.nativeEnum(OrderStatus)).min(1)` sem duplicatas; `active: z.boolean().default(true)`. Exigir pelo menos um status é *detalhe proposto*, porque a reunião não disse se lista vazia significa "todos". Um campo `secret` enviado no body é descartado pelo strip padrão do `z.object`.

Request:
```json
{
  "url": "https://hooks.cliente.example/pedidos",
  "statuses": ["SHIPPED", "DELIVERED"]
}
```

Response `201 Created`:
```json
{
  "id": "3f1c2b8e-6a0d-4f7e-9c1a-2b5d8e7f9a10",
  "customerId": "a7d4e2c1-0b3f-4c6e-8d9a-1e2f3a4b5c6d",
  "url": "https://hooks.cliente.example/pedidos",
  "statuses": ["SHIPPED", "DELIVERED"],
  "active": true,
  "secret": "9b1f0c3e5a7d2b4f6e8a0c1d3e5f7a9b2c4d6e8f0a1b3c5d7e9f1a2b4c6d8e0f",
  "createdAt": "2026-11-26T12:00:00.000Z",
  "updatedAt": "2026-11-26T12:00:00.000Z"
}
```

| Status | Código | Quando |
|---|---|---|
| 201 | — | Criado |
| 400 | `VALIDATION_ERROR` | URL inválida ou não-https, `statuses` vazio ou com valor fora de `OrderStatus`, `customerId` não-UUID |
| 401 | `UNAUTHORIZED` | Sem JWT ou JWT inválido |
| 404 | `WEBHOOK_CUSTOMER_NOT_FOUND` | `customerId` inexistente |

#### 6.2.2 Listar webhooks de um customer — `GET /api/v1/customers/:customerId/webhooks`

- **Auth:** `authenticate`. **Query:** `page` (padrão 1), `pageSize` (padrão 20, máximo 100), como `listOrdersQuerySchema`.
- **Semântica:** lista os endpoints do customer ([09:33] Bruno), mais recentes primeiro. **Não devolve `secret` nem `previousSecret`** (*detalhe proposto*, a confirmar na Q4 do RFC). Devolve `previousSecretExpiresAt` para o cliente saber até quando a antiga vale.

Response `200 OK`:
```json
{
  "data": [
    {
      "id": "3f1c2b8e-6a0d-4f7e-9c1a-2b5d8e7f9a10",
      "customerId": "a7d4e2c1-0b3f-4c6e-8d9a-1e2f3a4b5c6d",
      "url": "https://hooks.cliente.example/pedidos",
      "statuses": ["SHIPPED", "DELIVERED"],
      "active": true,
      "previousSecretExpiresAt": null,
      "createdAt": "2026-11-26T12:00:00.000Z",
      "updatedAt": "2026-11-26T12:00:00.000Z"
    }
  ],
  "pagination": { "page": 1, "pageSize": 20, "total": 1, "totalPages": 1 }
}
```

| Status | Código | Quando |
|---|---|---|
| 200 | — | Lista (pode ser vazia) |
| 400 | `VALIDATION_ERROR` | `customerId` não-UUID; `page`/`pageSize` inválidos |
| 401 | `UNAUTHORIZED` | — |
| 404 | `WEBHOOK_CUSTOMER_NOT_FOUND` | Customer inexistente |

#### 6.2.3 Editar webhook — `PATCH /api/v1/webhooks/:id`

- **Auth:** `authenticate`. **Body:** qualquer subconjunto de `url`, `statuses` e `active`, com pelo menos um campo (`refine`). `customerId` e `secret` não são editáveis.
- **Semântica:** "PATCH pra editar" ([09:33] Bruno). Mudanças valem para **eventos futuros**. Eventos já na outbox mantêm o snapshot ([09:52] Larissa), mas são enviados para a URL **atual** do webhook, porque o worker lê a configuração no envio. Desativar (`active: false`) para de gerar eventos novos, e os pendentes vão para a DLQ com `WEBHOOK_INACTIVE` (5.2).

Request:
```json
{ "statuses": ["PAID", "SHIPPED", "DELIVERED"], "active": true }
```

Response `200 OK`: mesmo objeto da listagem (sem `secret`).

| Status | Código | Quando |
|---|---|---|
| 200 | — | Atualizado |
| 400 | `VALIDATION_ERROR` | Body vazio, URL não-https, status inválido |
| 401 | `UNAUTHORIZED` | — |
| 404 | `WEBHOOK_NOT_FOUND` | `id` inexistente |

#### 6.2.4 Remover webhook — `DELETE /api/v1/webhooks/:id`

- **Auth:** `authenticate`.
- **Semântica:** "DELETE pra remover" ([09:33] Bruno). Remoção física, com cascade para outbox, entregas e dead letter (4.4, item 7). Eventos pendentes daquele endpoint deixam de ser enviados.
- **Response:** `204 No Content`, sem corpo, como `OrderController.delete` (`src/modules/orders/order.controller.ts`).

| Status | Código | Quando |
|---|---|---|
| 204 | — | Removido |
| 400 | `VALIDATION_ERROR` | `id` não-UUID |
| 401 | `UNAUTHORIZED` | — |
| 404 | `WEBHOOK_NOT_FOUND` | `id` inexistente |

#### 6.2.5 Rotacionar secret — `POST /api/v1/webhooks/:id/rotate-secret`

- **Auth:** `authenticate`. **Body:** vazio.
- **Semântica:** seção 5.5 ([09:21] Sofia). Rota com nome proposto. Devolve a nova secret uma única vez.
- **Status de sucesso `200 OK`** (*detalhe proposto*): a operação altera um recurso existente, como `PATCH /orders/:id/status` responde 200 em `OrderController.changeStatus`.

Response `200 OK`:
```json
{
  "id": "3f1c2b8e-6a0d-4f7e-9c1a-2b5d8e7f9a10",
  "secret": "0e8d6c4b2a1f9e7d5c3b1a0f8e6d4c2b9a7f5e3d1c0b8a6f4e2d0c9b7a5f3e1d",
  "previousSecretExpiresAt": "2026-11-27T12:00:00.000Z"
}
```

| Status | Código | Quando |
|---|---|---|
| 200 | — | Rotacionada |
| 400 | `VALIDATION_ERROR` | `id` não-UUID |
| 401 | `UNAUTHORIZED` | — |
| 404 | `WEBHOOK_NOT_FOUND` | `id` inexistente |

#### 6.2.6 Histórico de entregas — `GET /api/v1/webhooks/:id/deliveries`

- **Auth:** `authenticate`. **Query:** `page` (padrão 1), `pageSize` (**padrão 100**, máximo 100). Com isso a página 1 sem parâmetros são "os últimos 100" ([09:34] Marcos). O padrão de 100 é *detalhe proposto*; o máximo de 100 segue `listOrdersQuerySchema`.
- **Semântica:** uma linha por tentativa, mais recentes primeiro, com sucesso/falha, payload, response e tempo de resposta ([09:34] Marcos). `payload` vem do snapshot da outbox (join por `outboxEventId`). `responseBody` vem truncado em `RESPONSE_BODY_MAX_BYTES`.

Response `200 OK`:
```json
{
  "data": [
    {
      "id": "c2e4a6b8-1d3f-4a5c-8e7b-9d0f1a2b3c4d",
      "eventId": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
      "attempt": 2,
      "success": true,
      "httpStatus": 200,
      "durationMs": 184,
      "errorCode": null,
      "responseBody": "{\"received\":true}",
      "payload": {
        "event_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
        "event_type": "order.status_changed",
        "timestamp": "2026-11-26T12:00:03.120Z",
        "order_id": "5b0e3c7a-9d2f-4e1b-8a6c-3f4d5e6a7b8c",
        "order_number": "ORD-000042",
        "from_status": "PROCESSING",
        "to_status": "SHIPPED",
        "customer_id": "a7d4e2c1-0b3f-4c6e-8d9a-1e2f3a4b5c6d",
        "total_cents": 125000
      },
      "createdAt": "2026-11-26T12:01:04.010Z"
    }
  ],
  "pagination": { "page": 1, "pageSize": 100, "total": 2, "totalPages": 1 }
}
```

| Status | Código | Quando |
|---|---|---|
| 200 | — | Lista (pode ser vazia) |
| 400 | `VALIDATION_ERROR` | `id` não-UUID; paginação inválida |
| 401 | `UNAUTHORIZED` | — |
| 404 | `WEBHOOK_NOT_FOUND` | `id` inexistente |

#### 6.2.7 Replay da DLQ — `POST /api/v1/admin/webhooks/dead-letter/:id/replay`

- **Auth:** `authenticate` + `requireRole('ADMIN')` ([09:35] Diego; [09:36] Sofia; [09:36] Larissa). `:id` é o id de `webhook_dead_letter`.
- **Semântica:** seção 5.4. Recoloca o evento na outbox como `PENDING`, com o mesmo `event_id`, e registra quem fez.
- **Status de sucesso `200 OK`** (*detalhe proposto*): o projeto não usa 202 em lugar nenhum; segue o 200 de `OrderController.changeStatus`.

Request: sem body.

Response `200 OK`:
```json
{
  "deadLetterId": "e1f2a3b4-c5d6-4e7f-8a9b-0c1d2e3f4a5b",
  "eventId": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
  "webhookId": "3f1c2b8e-6a0d-4f7e-9c1a-2b5d8e7f9a10",
  "status": "PENDING",
  "replayedAt": "2026-11-27T09:15:00.000Z",
  "replayedById": "0a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d"
}
```

| Status | Código | Quando |
|---|---|---|
| 200 | — | Reenfileirado |
| 400 | `VALIDATION_ERROR` | `id` não-UUID |
| 401 | `UNAUTHORIZED` | — |
| 403 | `FORBIDDEN` | Role diferente de ADMIN (`requireRole`, mensagem `Insufficient permissions`) |
| 404 | `WEBHOOK_DEAD_LETTER_NOT_FOUND` | Dead letter inexistente |
| 409 | `WEBHOOK_DEAD_LETTER_ALREADY_REPLAYED` | Já reenfileirada (`replayedAt` preenchido ou outbox fora de `FAILED`) |
| 409 | `WEBHOOK_INACTIVE` | Webhook desativado; é preciso reativar via PATCH antes |
| 422 | `WEBHOOK_PAYLOAD_TOO_LARGE` | Snapshot acima de 64 KB; o reenvio falharia de novo |

A reunião não definiu como o ADMIN descobre o `:id` da dead letter, porque não há endpoint de listagem da DLQ. Por enquanto a descoberta é pela consulta M4 (seção 9.1). Isso fica registrado em QF-4.

#### 6.2.8 Resumo

| ID | Método e path | Auth | Sucesso |
|---|---|---|---|
| CONTRATO-01 | `POST /api/v1/customers/:customerId/webhooks` | autenticado | 201 |
| CONTRATO-02 | `GET /api/v1/customers/:customerId/webhooks` | autenticado | 200 |
| CONTRATO-03 | `PATCH /api/v1/webhooks/:id` | autenticado | 200 |
| CONTRATO-04 | `DELETE /api/v1/webhooks/:id` | autenticado | 204 |
| CONTRATO-05 | `POST /api/v1/webhooks/:id/rotate-secret` | autenticado | 200 |
| CONTRATO-06 | `GET /api/v1/webhooks/:id/deliveries` | autenticado | 200 |
| CONTRATO-07 | `POST /api/v1/admin/webhooks/dead-letter/:id/replay` | ADMIN | 200 |

### 6.3 Contrato de saída: o POST do worker no endpoint do cliente

**CONTRATO-08**

**Requisição**

```http
POST /pedidos HTTP/1.1
Host: hooks.cliente.example
Content-Type: application/json
X-Event-Id: 7c9e6679-7425-40de-944b-e07fc1f90ae7
X-Webhook-Id: 3f1c2b8e-6a0d-4f7e-9c1a-2b5d8e7f9a10
X-Timestamp: 2026-11-26T12:00:04.512Z
X-Signature: 5d41402abc4b2a76b9719d911017c592aa7f3e8c2d1b0a9f8e7d6c5b4a3f2e1d
```

| Header | Valor | Origem |
|---|---|---|
| `Content-Type` | `application/json` | [09:44] Diego |
| `X-Event-Id` | `event_id` (UUID, = `webhook_outbox.id`), igual em retries e replays | [09:25] Diego; [09:44] Diego |
| `X-Webhook-Id` | id do cadastro do webhook | [09:44] Sofia; [09:45] Diego |
| `X-Timestamp` | Horário **do envio**, diferente a cada tentativa. *Formato proposto:* ISO 8601 UTC, o mesmo do `timestamp` do payload e do logger (`pino.stdTimeFunctions.isoTime` em `src/shared/logger/index.ts`) | [09:44] Diego |
| `X-Signature` | HMAC-SHA256 do corpo, hex minúsculo. Durante o grace period: `<hex_nova>,<hex_antiga>` (5.5). *Formato proposto:* hex sem prefixo (o código não tem precedente) | [09:20] Sofia; [09:22] Sofia |

**Corpo** (snapshot; campos de [09:43] Diego, sem `items`):

```json
{
  "event_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
  "event_type": "order.status_changed",
  "timestamp": "2026-11-26T12:00:03.120Z",
  "order_id": "5b0e3c7a-9d2f-4e1b-8a6c-3f4d5e6a7b8c",
  "order_number": "ORD-000042",
  "from_status": "PROCESSING",
  "to_status": "SHIPPED",
  "customer_id": "a7d4e2c1-0b3f-4c6e-8d9a-1e2f3a4b5c6d",
  "total_cents": 125000
}
```

- `timestamp` é o momento da mudança de status (inserção na outbox); `X-Timestamp` é o momento do envio.
- `order_number` segue o formato `ORD-000042` gerado por `OrderService.reserveOrderNumber`.
- Dos "campos básicos da order" só `total_cents` foi nomeado ([09:43] Diego). Outros campos (`subtotal_cents`, `discount_cents`) **não** entram até alguém decidir.
- A ordem das chaves no corpo pode variar (normalização do JSON no MySQL, 4.4). O cliente deve validar a assinatura sobre os **bytes recebidos**, nunca sobre um JSON re-serializado.

**Como o cliente valida** (exemplo em Node, `node:crypto`):

```ts
import { createHmac, timingSafeEqual } from 'node:crypto';

export function isValidSignature(rawBody: Buffer, header: string, secret: string): boolean {
  const expected = createHmac('sha256', secret).update(rawBody).digest();
  return header.split(',').some((candidate) => {
    const received = Buffer.from(candidate.trim(), 'hex');
    return received.length === expected.length && timingSafeEqual(received, expected);
  });
}
// 1) validar a assinatura com o corpo cru; 2) deduplicar por X-Event-Id (at-least-once, [09:24] Diego);
// 3) responder 2xx rápido (< 10 s) e processar de forma assíncrona do lado do cliente.
```

O `X-Timestamp` **não** entra na assinatura, porque a decisão foi assinar "o corpo do request" ([09:22] Sofia). Detectar replay com ele é opcional para o cliente ([09:44] Diego) e frágil, porque o header pode ser adulterado. Fica registrado em QF-2.

**Sucesso e falha**

| Resultado | Classificação | Código gravado | Origem |
|---|---|---|---|
| Sem resposta em 10 s | Falha → retry | `WEBHOOK_DELIVERY_TIMEOUT` | [09:42] Diego |
| HTTP 2xx | **Sucesso** | — | *Detalhe proposto* |
| HTTP 3xx (redirect não é seguido, `redirect: 'manual'`) | Falha → retry | `WEBHOOK_DELIVERY_HTTP_ERROR` | *Detalhe proposto*: seguir redirect poderia levar o POST assinado para fora do `https` cadastrado |
| HTTP 4xx / 5xx | Falha → retry | `WEBHOOK_DELIVERY_HTTP_ERROR` | *Detalhe proposto* |
| DNS, conexão recusada, erro de TLS | Falha → retry | `WEBHOOK_DELIVERY_NETWORK_ERROR` | *Detalhe proposto* |

---

## 7. Matriz de erros

### 7.1 Erros da API (passam pelo `errorMiddleware`)

Todos os códigos do módulo usam o prefixo `WEBHOOK_` ([09:29] Larissa). As classes ficam em `src/shared/errors/http-errors.ts`, junto de `InsufficientStockError` e `InvalidStatusTransitionError`, que foram o padrão citado em [09:28] Bruno.

| ID | Código | HTTP | Classe base reutilizada | Quando ocorre | Mensagem |
|---|---|---|---|---|---|
| ERR-01 | `WEBHOOK_NOT_FOUND` | 404 | `AppError` (ver nota 1) | `:id` de webhook inexistente (PATCH, DELETE, rotate-secret, deliveries) | `Webhook not found` |
| ERR-02 | `WEBHOOK_CUSTOMER_NOT_FOUND` | 404 | `AppError` (nota 1) | `:customerId` inexistente (criar, listar) | `Customer not found` |
| ERR-03 | `WEBHOOK_DEAD_LETTER_NOT_FOUND` | 404 | `AppError` (nota 1) | `:id` de dead letter inexistente | `Dead letter entry not found` |
| ERR-04 | `WEBHOOK_DEAD_LETTER_ALREADY_REPLAYED` | 409 | `ConflictError` | Replay repetido ou concorrente | `Dead letter entry was already replayed` |
| ERR-05 | `WEBHOOK_INACTIVE` | 409 | `ConflictError` | Replay de evento cujo webhook está `active = false` | `Webhook is inactive` |
| ERR-06 | `WEBHOOK_PAYLOAD_TOO_LARGE` | 422 | `UnprocessableEntityError` | Replay de snapshot acima de 64 KB | `Webhook payload exceeds 65536 bytes` |
| ERR-07 | `WEBHOOK_INVALID_URL` | — | — | **Não emitido nesta proposta** (nota 2) | — |
| ERR-08 | `WEBHOOK_SECRET_REQUIRED` | — | — | **Não adotado** (nota 3) | — |

Erros que vêm do código existente e não levam prefixo: `VALIDATION_ERROR` (400), `UNAUTHORIZED` (401), `FORBIDDEN` (403), `INTERNAL_SERVER_ERROR` (500).

**Nota 1: `NotFoundError` não serve.** O construtor de `NotFoundError` (`src/shared/errors/http-errors.ts`) fixa o código em `'NOT_FOUND'` e não aceita outro, então não há como produzir `WEBHOOK_NOT_FOUND` com ele. Os 404 do módulo estendem `AppError` direto (`super(message, 404, 'WEBHOOK_NOT_FOUND')`). `ConflictError` e `UnprocessableEntityError` aceitam `code` e são reutilizados como estão.

**Nota 2: `WEBHOOK_INVALID_URL` ([09:28] Bruno).** A regra de `https` fica no schema Zod, como pediu a Sofia ("é só uma validação no schema Zod", [09:23] Sofia). Só que o `validate` (`src/middlewares/validate.middleware.ts`) converte **todo** `ZodError` em `ValidationError` com código fixo `VALIDATION_ERROR`. Uma regra no Zod nunca produz `WEBHOOK_INVALID_URL`; a resposta é `400 VALIDATION_ERROR` com `details[].path = "url"`. Para ter o código específico seria preciso tirar a checagem do Zod e lançar `BadRequestError('Webhook URL must use https', 'WEBHOOK_INVALID_URL')` no service, contrariando [09:23] Sofia. Este FDD fica com o Zod; Bruno e Larissa decidem se o código específico vale a troca.

**Nota 3: `WEBHOOK_SECRET_REQUIRED` não faz sentido.** O exemplo de [09:28] Bruno pressupõe que o cliente envia a secret, mas a decisão foi que a secret "é gerada pela gente e devolvida na criação" ([09:31] Marcos). Nenhuma requisição exige secret, então não há caso que dispare esse erro. A situação parecida do lado do worker (webhook sem secret utilizável) não acontece por construção, porque `secret` é `NOT NULL` e é gerada na criação. O código foi descartado.

### 7.2 Erros do worker (não passam pelo `errorMiddleware`)

Esses códigos ficam gravados em `webhook_deliveries.errorCode`, `webhook_outbox.lastError` e `webhook_dead_letter.failureCode`, e aparecem nos logs. Nunca viram resposta HTTP.

| ID | Código | Onde é gravado | Quando | Efeito |
|---|---|---|---|---|
| ERR-09 | `WEBHOOK_DELIVERY_TIMEOUT` | delivery, outbox | Sem resposta em 10 s (`AbortSignal.timeout`, `TimeoutError`) | Retry (5.3) |
| ERR-10 | `WEBHOOK_DELIVERY_HTTP_ERROR` | delivery, outbox | Resposta não-2xx (`httpStatus` guardado) | Retry |
| ERR-11 | `WEBHOOK_DELIVERY_NETWORK_ERROR` | delivery, outbox | `fetch` rejeita (DNS, conexão, TLS) | Retry |
| ERR-12 | `WEBHOOK_MAX_ATTEMPTS_EXCEEDED` | dead letter (`failureCode`); `failureReason` traz o último erro | `nextRetryDelayMs` devolveu `null` | Outbox `FAILED` + DLQ |
| ERR-13 | `WEBHOOK_PAYLOAD_TOO_LARGE` | outbox, dead letter | Corpo > 64 KB | DLQ sem envio e sem retry |
| ERR-14 | `WEBHOOK_INACTIVE` | outbox, dead letter | Webhook desativado com evento pendente | DLQ sem envio |
| ERR-15 | — (só log `webhook_event_discarded`) | — | Webhook removido durante o processamento (`P2025`/`P2003` ao gravar) | Evento descartado (cascade) |
| ERR-16 | — (só log `webhook_worker_cycle_failed`) | — | Erro inesperado (banco indisponível etc.) | Nada muda; tenta no próximo ciclo; presos são recuperados (8.4) |

---

## 8. Estratégias de resiliência

### 8.1 Timeouts

`AbortSignal.timeout(HTTP_TIMEOUT_MS)` (10 s, [09:42] Diego) cobre conexão, envio e leitura do corpo da resposta, que também é limitada a `RESPONSE_BODY_MAX_BYTES`. Nenhum envio prende o worker por mais de ~10 s.

### 8.2 Retries e backoff

Seção 5.3: 1m/5m/30m/2h/12h ([09:17] Diego), com `MAX_DELIVERY_ATTEMPTS` parametrizável (Q3). Como o agendamento usa `nextAttemptAt`, um evento esperando retry não bloqueia os outros: o worker continua entregando os demais.

### 8.3 Fallback

- **DLQ + replay manual** (5.4) é o único fallback ([09:18] Diego).
- **E-mail ao cliente não é fallback desta fase** ([09:37] Larissa).
- Para o cliente, o fallback é o que já existe hoje: `GET /api/v1/orders/:id` ([09:43] Diego).

### 8.4 Eventos presos em `PROCESSING`

A reunião não tratou do caso de o worker cair no meio de um ciclo. Proposta, que se apoia no worker único do ADR-002:

1. **No boot**, antes do primeiro ciclo: `updateMany({ where: { status: 'PROCESSING' }, data: { status: 'PENDING', lockedAt: null } })`. Com um só worker, qualquer `PROCESSING` no boot é órfão da instância anterior. Loga `webhook_worker_recovered_stuck_events` com `count`.
2. **Durante a execução**, nada a fazer: o próprio worker é o único dono das linhas `PROCESSING`.
3. **Consequência aceita:** o evento pode ter sido entregue antes da queda e antes de virar `DELIVERED`. Nesse caso ele é reenviado com o mesmo `X-Event-Id`, o que é exatamente o at-least-once combinado ([09:24] Diego; ADR-005).
4. Se um dia houver mais de um worker (futuro, [09:13] Diego), essa regra precisa virar lease por `lockedAt` com timeout. A coluna já existe para isso.

### 8.5 Onde checar o limite de 64 KB

| Opção | Efeito | Veredito |
|---|---|---|
| A. Lançar erro em `publishWebhookEvent` (dentro da transação) | **Desfaz a mudança de status**: a feature de notificação bloquearia a operação de negócio, que é o que se quis evitar ao descartar o síncrono ([09:04] Bruno) | Descartada |
| B. Detectar na transação e desviar direto para a DLQ | Status preservado, mas a lógica de DLQ e o log ficam dentro da transação de pedidos (log antes do commit pode mentir) | Viável, mais acoplada |
| C. **Inserir normalmente; o worker checa o corpo serializado antes de enviar** e manda para a DLQ com `WEBHOOK_PAYLOAD_TOO_LARGE` | Status preservado; um único ponto de checagem, que mede **exatamente os bytes que seriam enviados**; logs fora da transação | **Escolhida** |

O custo de C é uma linha acima do limite viver brevemente na outbox. Com o payload fixo de nove campos escalares, chegar a 64 KB é praticamente impossível ("Nenhum evento nosso vai chegar perto disso", [09:24] Diego). A checagem é uma guarda, e o comportamento continua sendo "erro, não trunca" ([09:24] Larissa). O replay repete a checagem e responde 422 (6.2.7).

### 8.6 Corridas com a configuração

- **Webhook removido com evento em voo:** o cascade apaga a linha da outbox; o `INSERT` em `webhook_deliveries` falha com `P2003` ou o `UPDATE` com `P2025`. O worker captura, loga `webhook_event_discarded` e segue.
- **URL alterada com evento pendente:** o envio vai para a URL atual (6.2.3).
- **Rotação com evento pendente:** a assinatura usa as secrets vigentes no envio (5.5).

### 8.7 Desligamento gracioso do worker

Espelha `src/server.ts` (`SIGINT`/`SIGTERM` → `shutdown_initiated` → `prisma.$disconnect()` → `process.exit(0)`):

```ts
// src/worker.ts (NOVO) — esboço
import { prisma } from './config/database.js';
import { logger } from './shared/logger/index.js';
import { WebhookProcessor } from './modules/webhooks/webhook.processor.js';
import { BATCH_SIZE, POLL_INTERVAL_MS } from './modules/webhooks/webhook.config.js';

async function bootstrap(): Promise<void> {
  const log = logger.child({ component: 'webhook-worker' });
  const processor = new WebhookProcessor(prisma, { fetch, now: () => new Date(), logger: log });
  let stopping = false;
  let wake: (() => void) | undefined;

  const recovered = await processor.recoverStuckEvents();
  log.info({ recovered, pollIntervalMs: POLL_INTERVAL_MS, batchSize: BATCH_SIZE }, 'webhook_worker_started');

  const shutdown = (signal: string): void => {
    if (stopping) return;
    stopping = true;
    log.info({ signal }, 'shutdown_initiated');
    wake?.();                                   // interrompe o sleep
  };
  process.on('SIGINT', () => shutdown('SIGINT'));
  process.on('SIGTERM', () => shutdown('SIGTERM'));

  while (!stopping) {
    let processed = 0;
    try {
      processed = await processor.runCycle(() => stopping); // checa entre eventos; termina o envio em voo
    } catch (err) {
      log.error({ err }, 'webhook_worker_cycle_failed');
    }
    if (!stopping && processed < BATCH_SIZE) {
      await new Promise<void>((r) => { wake = r; setTimeout(r, POLL_INTERVAL_MS); });
    }
  }

  await prisma.$disconnect();
  log.info('webhook_worker_stopped');
  process.exit(0);
}

bootstrap().catch((err) => {
  logger.fatal({ err }, 'bootstrap_failed');
  process.exit(1);
});
```

Regras:

1. O sinal **não** aborta o envio em andamento, que termina em até 10 s. O orquestrador deve dar mais de 10 s de prazo antes do `SIGKILL`; o valor depende do ambiente de deploy, que a reunião não discutiu.
2. Eventos reivindicados mas não iniciados voltam para `PENDING` antes de sair (`runCycle` libera o resto do lote quando `shouldStop()` vira `true`).
3. Se o processo morrer sem graça (`SIGKILL`, OOM), vale 8.4.

---

## 9. Observabilidade

O projeto **não tem** stack de métricas nem de tracing: `package.json` tem só `pino`/`pino-http`/`pino-pretty` como ferramentas de observação, e a reunião não decidiu nenhuma ("Não vamos botar nada novo", [09:29] Bruno). Por isso não entram aqui Prometheus, OpenTelemetry ou similares. A observabilidade sai das próprias tabelas, dos logs Pino e da correlação de IDs.

### 9.1 Métricas derivadas das tabelas (SQL de exemplo, MySQL 8)

As colunas são camelCase (4.1). O Prisma grava `DateTime` em UTC, então as consultas usam `UTC_TIMESTAMP(3)` e não `NOW()`, que depende do fuso da sessão.

```sql
-- M1. Pendentes prontos para envio e aguardando retry
SELECT SUM(nextAttemptAt <= UTC_TIMESTAMP(3)) AS ready,
       SUM(nextAttemptAt >  UTC_TIMESTAMP(3)) AS waiting_retry
FROM webhook_outbox WHERE status = 'PENDING';

-- M2. Idade (s) do evento pronto mais antigo: alerta de backlog contra OT-1 (< 10 s)
SELECT TIMESTAMPDIFF(SECOND, MIN(createdAt), UTC_TIMESTAMP(3)) AS oldest_ready_age_s
FROM webhook_outbox
WHERE status = 'PENDING' AND nextAttemptAt <= UTC_TIMESTAMP(3);

-- M3. Taxa de sucesso por tentativa na última hora, por webhook
SELECT webhookId, COUNT(*) AS attempts, AVG(success) AS success_rate,
       AVG(durationMs) AS avg_ms, MAX(durationMs) AS max_ms
FROM webhook_deliveries
WHERE createdAt >= UTC_TIMESTAMP(3) - INTERVAL 1 HOUR
GROUP BY webhookId ORDER BY success_rate ASC;

-- M4. Tamanho da DLQ (não reenfileirados) e lista para o ADMIN escolher o replay
SELECT id, webhookId, outboxEventId, failureCode, failureReason, attempts, failedAt
FROM webhook_dead_letter WHERE replayedAt IS NULL ORDER BY failedAt DESC;

-- M5. Latência ponta a ponta (commit → entrega) na última hora: verifica OT-1
SELECT COUNT(*) AS delivered,
       AVG(TIMESTAMPDIFF(MICROSECOND, createdAt, deliveredAt)) / 1e6 AS avg_s,
       MAX(TIMESTAMPDIFF(MICROSECOND, createdAt, deliveredAt)) / 1e6 AS max_s,
       SUM(TIMESTAMPDIFF(MICROSECOND, createdAt, deliveredAt) > 10e6) AS over_10s
FROM webhook_outbox
WHERE status = 'DELIVERED' AND deliveredAt >= UTC_TIMESTAMP(3) - INTERVAL 1 HOUR;

-- M6. Eventos presos em PROCESSING há mais de 1 minuto (worker travado ou morto)
SELECT COUNT(*) FROM webhook_outbox
WHERE status = 'PROCESSING' AND lockedAt < UTC_TIMESTAMP(3) - INTERVAL 1 MINUTE;
```

Para não depender só de consulta manual, o worker loga a cada 60 s (*detalhe proposto*) um `webhook_outbox_backlog` com o resultado de M1 e M2. Qualquer agregador de logs consegue alertar a partir dele, sem stack nova.

### 9.2 Logs estruturados (Pino, `src/shared/logger/index.ts`)

- O worker usa `logger.child({ component: 'webhook-worker' })`. O `base.service` continua `'order-management-api'`, e o `component` distingue o processo sem mexer no logger.
- Os nomes de evento seguem o snake_case já usado (`server_started`, `shutdown_initiated`, `http_server_closed`, `bootstrap_failed` em `src/server.ts`; `http_request` no request logger).
- O objeto `webhook` nunca é logado inteiro; só ids.

| Evento | Nível | Processo | Campos |
|---|---|---|---|
| `webhook_worker_started` | info | worker | `recovered`, `pollIntervalMs`, `batchSize` |
| `webhook_worker_recovered_stuck_events` | warn | worker | `count` |
| `shutdown_initiated` / `webhook_worker_stopped` | info | worker | `signal` |
| `webhook_worker_cycle_failed` | error | worker | `err` |
| `webhook_outbox_backlog` | info | worker | `ready`, `waitingRetry`, `oldestReadyAgeS` |
| `webhook_delivery_succeeded` | info | worker | `eventId`, `webhookId`, `orderId`, `attempt`, `httpStatus`, `durationMs` |
| `webhook_delivery_failed` | warn | worker | os anteriores + `errorCode`, `nextAttemptAt` |
| `webhook_event_dead_lettered` | warn | worker | `eventId`, `webhookId`, `orderId`, `failureCode`, `attempts`, `deadLetterId` |
| `webhook_event_discarded` | warn | worker | `eventId`, `webhookId`, `reason` |
| `webhook_created` / `webhook_updated` / `webhook_deleted` | info | API | `requestId`, `userId`, `webhookId`, `customerId` |
| `webhook_secret_rotated` | info | API | `requestId`, `userId`, `webhookId`, `previousSecretExpiresAt` |
| `webhook_dead_letter_replayed` | info | API | `requestId`, `adminUserId`, `deadLetterId`, `eventId`, `webhookId` (auditoria, [09:36] Sofia) |

**Redaction** ([09:22] Diego). Hoje `redactPaths` em `src/shared/logger/index.ts` cobre `authorization`, `cookie`, `password`, `passwordHash`, `token` e `accessToken`, mas **não** cobre secret nem assinatura. Entram:

```ts
const redactPaths = [
  // ...existentes
  '*.secret',
  '*.previousSecret',
  'secret',
  'previousSecret',
  'headers["x-signature"]',
  '*.headers["x-signature"]',
  'req.headers["x-signature"]',
];
```

O `*` do Pino (fast-redact) cobre **um** nível. A proteção real é a regra "não logar objeto de webhook nem headers de saída", e a redaction é a rede de segurança. Isso é item da revisão da Sofia ([09:46] Sofia).

### 9.3 Tracing por correlação de IDs

| ID | Onde nasce | Onde aparece |
|---|---|---|
| `X-Request-Id` | `src/middlewares/request-logger.middleware.ts` (gera ou propaga) | Log `http_request` do `PATCH /api/v1/orders/:id/status` (o path contém o `orderId`); logs de CRUD e replay |
| `orderId` | Pedido | Path da requisição, `webhook_outbox.orderId`, payload `order_id`, logs do worker |
| `event_id` / `X-Event-Id` | `publishWebhookEvent` (uuid v4) | `webhook_outbox.id`, payload, header de saída, `webhook_deliveries.outboxEventId`, `webhook_dead_letter.outboxEventId`, logs, **sistema do cliente** |
| `X-Webhook-Id` | Cadastro | Header de saída, todas as tabelas, logs |

Caminho de ponta a ponta: `requestId` → (`orderId` + horário) → `webhook_outbox` (`orderId`, `createdAt`) → `eventId` → `webhook_deliveries` → `X-Event-Id` nos logs do cliente. O elo `requestId → eventId` é **indireto**, porque a assinatura combinada `publishWebhookEvent(tx, order, fromStatus, toStatus)` ([09:41] Bruno) não recebe `requestId`. Torná-lo direto exige uma coluna e um parâmetro novos. Fica como QF-3, sem mudar a assinatura acordada.

---

## 10. Dependências e compatibilidade

**Dependências reaproveitadas (`package.json`), nenhuma nova:**

| Dependência | Uso na feature |
|---|---|
| `@prisma/client` / `prisma` 5.22.0 | Modelos novos, `$transaction`, `createMany`, migração |
| `zod` 3.23.8 | `webhook.schemas.ts` (NOVO): https, `z.nativeEnum(OrderStatus)`, paginação |
| `pino` 9.5.0 | Logs do worker e da API; redaction |
| `uuid` 11.0.3 | `event_id` gerado na aplicação |
| `express` 4.21.1 | Routers novos (`Router({ mergeParams: true })` para `:customerId`) |
| Node `>= 20` (`engines`) | `fetch` e `AbortSignal.timeout` nativos; `node:crypto` (`createHmac`, `randomBytes`, `timingSafeEqual`), sem cliente HTTP externo |
| `vitest` / `supertest` | Testes (seção 12) |

**Migração:** só aditiva (4.5). Rollback do deploy = remover as quatro tabelas; nenhuma tabela existente muda.

**Compatibilidade da API:** só rotas **novas**. Nenhuma rota existente muda de contrato. O efeito colateral visível em rota existente: `PATCH /api/v1/orders/:id/status` passa a falhar (com rollback) se a escrita na outbox falhar, como foi decidido ([09:40] Bruno).

**Build:** `tsconfig.build.json` inclui `src/**/*.ts`, então `src/worker.ts` (NOVO) compila para `dist/worker.js` sem ajuste.

**Testes:** `tests/setup.ts` limpa as tabelas em ordem de FK no `beforeEach`, e as quatro novas precisam entrar (seção 11). Como `vitest.config.ts` usa `fileParallelism: false` e `singleFork`, os testes de webhook compartilham o banco sem paralelismo, igual aos atuais.

---

## 11. Integração com o sistema existente

### 11.1 Arquivos existentes alterados ou reutilizados

| ID | Arquivo | Muda? | O que e como |
|---|---|---|---|
| INT-01 | `src/modules/orders/order.service.ts` | **Sim** | Em `changeStatus`, dentro do `this.prisma.$transaction(async (tx) => …)`, depois de `tx.orderStatusHistory.create` e antes do `findUnique` final: `await publishWebhookEvent(tx, order, from, to);`. O `tx` é o mesmo tipo do alias local `type TxClient = Prisma.TransactionClient` já usado por `debitStock` e `replenishStock`; o publisher declara `Prisma.TransactionClient` direto, para não importar um tipo privado do módulo de orders. `create` e `delete` **não** mudam (seção 3.2) |
| INT-02 | `src/shared/errors/http-errors.ts` | **Sim** | Novas classes no padrão de `InsufficientStockError`: `WebhookNotFoundError`, `WebhookCustomerNotFoundError`, `WebhookDeadLetterNotFoundError` (estendem `AppError`, nota 1 da seção 7.1), `WebhookDeadLetterAlreadyReplayedError`, `WebhookInactiveError` (estendem `ConflictError`) e `WebhookPayloadTooLargeError` (estende `UnprocessableEntityError`) |
| INT-03 | `src/shared/errors/index.ts` | **Sim** | Exporta as classes novas |
| INT-04 | `src/shared/errors/app-error.ts` | Não | Reutilizada como base dos 404 com código próprio |
| INT-05 | `src/middlewares/error.middleware.ts` | **Não** | Já serializa qualquer `AppError` em `{ error: { code, message, details? } }`, trata `ZodError` e `P2002`/`P2025`. Os erros do módulo são `AppError`, então chegam ao formato certo sem mudança ([09:29] Bruno). A outbox sem FK para `orders` (4.4) evita introduzir um `P2003` que cairia no 500. O worker não passa por aqui (7.2) |
| INT-06 | `src/middlewares/auth.middleware.ts` | Não | `authenticate` em todas as rotas novas; `requireRole('ADMIN')` no replay ([09:36] Larissa), como em `src/modules/users/user.routes.ts`; `req.user.id` alimenta `replayedById` |
| INT-07 | `src/middlewares/validate.middleware.ts` | Não | `validate({ params, body, query })` com os schemas de `webhook.schemas.ts` (NOVO) |
| INT-08 | `src/middlewares/request-logger.middleware.ts` | Não | Fonte do `requestId` para os logs da API (9.3) |
| INT-09 | `src/routes/index.ts` | **Sim** | `Controllers` ganha `webhooks: WebhookController`. Em `buildApiRouter`: `router.use('/customers/:customerId/webhooks', buildCustomerWebhookRouter(c.webhooks))` **antes** de `router.use('/customers', …)` (o router de customers faz `router.use(authenticate)` em tudo que entra nele), `router.use('/webhooks', buildWebhookRouter(c.webhooks))` e `router.use('/admin/webhooks', buildWebhookAdminRouter(c.webhooks))` |
| INT-10 | `src/app.ts` | **Sim** | Em `buildControllers`, injeção manual como nos outros módulos: `new WebhookRepository(prisma)` → `new WebhookService(webhookRepository)` → `new WebhookController(webhookService)`; retorno com `webhooks: webhookController`. O `app.use('/api/v1', …)` não muda |
| INT-11 | `src/shared/logger/index.ts` | **Sim** | Novos `redactPaths` (9.2). O resto fica igual; o worker usa `logger.child` |
| INT-12 | `src/server.ts` | Não | Modelo para `src/worker.ts` (NOVO) (bootstrap, sinais, `$disconnect`, `bootstrap_failed`) |
| INT-13 | `src/config/database.ts` | Não | O worker importa `prisma`, que no processo dele é uma instância própria ([09:30] Bruno), com a mesma `DATABASE_URL` |
| INT-14 | `src/config/env.ts` | Não | O worker herda `loadEnv()`, que **exige `JWT_SECRET`** (mín. 16) e sai com `exit(1)` se faltar, mesmo sem usar JWT. Operacionalmente, o worker roda com o mesmo `.env` da API. Os parâmetros da feature são constantes (`webhook.config.ts`), não variáveis de ambiente |
| INT-15 | `src/shared/http/response.ts` | Não | `paginated()` nas listagens |
| INT-16 | `src/modules/orders/order.schemas.ts` | Não | Modelo de `z.nativeEnum(OrderStatus)` e da paginação (`pageSize` máx. 100) |
| INT-17 | `prisma/schema.prisma` | **Sim** | Enum e quatro models da seção 4.3; campo inverso `webhooks Webhook[]` em `Customer` |
| INT-18 | `tests/setup.ts` | **Sim** | No `beforeEach`, **antes** de `prisma.customer.deleteMany()`: `webhookDelivery.deleteMany()`, `webhookDeadLetter.deleteMany()`, `webhookOutboxEvent.deleteMany()`, `webhook.deleteMany()` |
| INT-19 | `tests/helpers/factories.ts` | **Sim** | Helper `createTestWebhook(customerId, overrides)`, no estilo de `createTestCustomer` |
| INT-20 | `tests/orders.test.ts` | Não | Regressão: os testes atuais de `changeStatus` (por exemplo, "transitions PENDING -> PAID and decrements stock") precisam continuar passando sem webhooks cadastrados |
| INT-21 | `package.json` | **Sim** | Scripts ([09:11] Larissa): `"worker": "node --env-file=.env dist/worker.js"` (espelha `start`) e `"worker:dev": "tsx watch --env-file=.env src/worker.ts"` (espelha `dev`; `src/worker.ts` é NOVO). Nomes e forma são detalhe proposto. Nenhuma dependência nova |

### 11.2 Arquivos NOVOS

| Arquivo (NOVO) | Responsabilidade |
|---|---|
| `src/worker.ts` | Entry-point do worker (8.7) |
| `src/modules/webhooks/webhook.routes.ts` | `buildCustomerWebhookRouter` (`mergeParams`), `buildWebhookRouter`, `buildWebhookAdminRouter` |
| `src/modules/webhooks/webhook.controller.ts` | Handlers no padrão `RequestHandler` + `try/next(err)` de `OrderController` |
| `src/modules/webhooks/webhook.service.ts` | CRUD, geração e rotação de secret, deliveries, replay |
| `src/modules/webhooks/webhook.repository.ts` | Acesso Prisma às quatro tabelas |
| `src/modules/webhooks/webhook.schemas.ts` | Schemas Zod (https, statuses, paginação, params) |
| `src/modules/webhooks/webhook.publisher.ts` | `publishWebhookEvent` (5.1) |
| `src/modules/webhooks/webhook.processor.ts` | Ciclo do worker (5.2–5.4). Entre `webhook.worker.ts` e `webhook.processor.ts`, as duas opções de [09:28] Bruno, o nome escolhido foi `processor`, para não confundir com o entry-point `src/worker.ts` |
| `src/modules/webhooks/webhook.signature.ts` | `signBody(body, secrets)` → valor do `X-Signature` |
| `src/modules/webhooks/webhook.config.ts` | Constantes e `nextRetryDelayMs` (5.3) |
| `prisma/migrations/<timestamp>_webhooks/migration.sql` | Migração aditiva |
| `tests/webhooks.test.ts` | Testes de API (CRUD, rotação, deliveries, replay) |
| `tests/webhook-worker.test.ts` | Testes do processor com `fetch` e relógio injetados |

---

## 12. Critérios de aceite técnicos

Cada item vira pelo menos um teste em `tests/webhooks.test.ts` ou `tests/webhook-worker.test.ts` (NOVOS), salvo indicação.

**Outbox e integração**

1. `PATCH /api/v1/orders/:id/status` para um status presente em `statuses` de um webhook ativo do customer cria exatamente uma linha `PENDING` em `webhook_outbox` por webhook interessado, com `payload.event_id === id` e os nove campos de 6.3, sem `items`.
2. Se nenhum webhook ativo do customer ouve o `toStatus`, nenhuma linha é criada.
3. Webhook com `active = false` não recebe evento novo.
4. Falha forçada no `INSERT` da outbox (por exemplo, `publishWebhookEvent` mockado lançando erro) faz o `PATCH` responder 500, e o pedido **mantém** o status anterior, sem linha nova em `order_status_history` e sem débito de estoque.
5. Transição inválida (409) não cria evento.
6. `POST /api/v1/orders` não cria evento, mesmo com webhook que ouve `PENDING`.
7. Apagar um pedido `CANCELLED` com evento pendente (`DELETE /api/v1/orders/:id` → 204) mantém a linha da outbox.
8. Todos os testes existentes de `tests/orders.test.ts` passam sem alteração.

**Worker**

9. Evento `PENDING` com cliente respondendo 200 vira `DELIVERED`, com `deliveredAt` preenchido e uma linha `success = true` em `webhook_deliveries`.
10. A requisição de saída traz `Content-Type: application/json`, `X-Event-Id`, `X-Webhook-Id`, `X-Timestamp` (ISO 8601) e `X-Signature` igual a `HMAC-SHA256(secret, corpo recebido)` em hex.
11. Cliente que não responde em 10 s gera falha `WEBHOOK_DELIVERY_TIMEOUT` (teste com timeout injetado ou relógio falso, sem esperar 10 s reais).
12. Respostas 3xx, 4xx, 5xx e erro de rede geram falha com o código de 7.2 e reagendam com o delay de `nextRetryDelayMs`.
13. Tabela de `nextRetryDelayMs`: com `MAX_DELIVERY_ATTEMPTS = 6` → 1m, 5m, 30m, 2h, 12h, `null`; com `MAX_DELIVERY_ATTEMPTS = 5` → 1m, 5m, 30m, 2h, `null`. Os dois casos são testados, provando que a decisão da Q3 é só de configuração.
14. Esgotadas as tentativas, a outbox fica `FAILED` e existe uma linha em `webhook_dead_letter` com `failureCode = WEBHOOK_MAX_ATTEMPTS_EXCEEDED`, payload igual ao snapshot e `attempts` igual ao teto.
15. Corpo acima de 65 536 bytes vai para a DLQ com `WEBHOOK_PAYLOAD_TOO_LARGE`, sem chamada HTTP.
16. Eventos de um mesmo pedido sem falha são enviados na ordem de `createdAt`.
17. `recoverStuckEvents()` devolve linhas `PROCESSING` para `PENDING` no boot.
18. Com `shouldStop()` verdadeiro no meio do lote, o evento em voo termina e os restantes voltam a `PENDING`.

**API**

19. `POST /api/v1/customers/:customerId/webhooks` com `http://` → 400 `VALIDATION_ERROR`, `details[0].path = "url"`.
20. Criação devolve 201 com `secret` de 64 caracteres hex; `GET` da listagem **não** contém `secret` nem `previousSecret`.
21. Customer inexistente → 404 `WEBHOOK_CUSTOMER_NOT_FOUND`; webhook inexistente → 404 `WEBHOOK_NOT_FOUND` em PATCH, DELETE, rotate-secret e deliveries.
22. Rotação devolve secret nova e `previousSecretExpiresAt` = agora + 24 h. Durante a janela o worker envia `X-Signature` com duas assinaturas válidas (nova, antiga); depois da janela, só a nova.
23. `GET /api/v1/webhooks/:id/deliveries` sem query devolve até 100 itens, mais recentes primeiro, no formato `{ data, pagination }`.
24. Replay com OPERATOR → 403 `FORBIDDEN`; com ADMIN → 200, a outbox volta a `PENDING` com o **mesmo id** e `attempts = 0`, a dead letter registra `replayedAt` e `replayedById`, e o log `webhook_dead_letter_replayed` é emitido.
25. Segundo replay da mesma dead letter → 409 `WEBHOOK_DEAD_LETTER_ALREADY_REPLAYED`.
26. Um logger de teste que recebe `{ webhook: { secret: 'x' } }` e `{ headers: { 'x-signature': 'y' } }` emite `[REDACTED]` nos dois.
27. `package.json` contém o script `worker` e nenhuma dependência nova em relação à versão atual (verificação por revisão).

---

## 13. Riscos e mitigação

### 13.1 Riscos técnicos

| Risco | Origem | Mitigação |
|---|---|---|
| **Registro público aceita ADMIN.** `POST /api/v1/auth/register` não tem `authenticate` (`src/modules/auth/auth.routes.ts`), e `registerSchema.role` aceita `'ADMIN'` (`src/modules/auth/auth.schemas.ts`). Qualquer pessoa vira ADMIN e faz replay, então o `requireRole('ADMIN')` do replay é nominal | Divergência do código com [09:36] Sofia; Q6 do RFC | Fora do escopo deste FDD mudar o código existente. A auditoria (`replayedById` + log) ao menos registra quem foi. Decisão com Sofia e Larissa (Q6) |
| **Sem vínculo User↔Customer.** `model User` não tem `customerId`; o JWT só carrega `sub`, `email` e `role` (`src/middlewares/auth.middleware.ts`). Com CRUD liberado a qualquer autenticado ([09:37] Sofia), um usuário de um cliente lista, edita e **redireciona** webhooks de outro e rotaciona a secret dele | [09:32] Marcos ("usuários que representam o cliente"); Q5 do RFC | Contrato assumido até a Q5. Mitigação parcial: a secret não aparece em `GET`. Não se propõe mudar `User` aqui |
| Cliente lento segura o worker único: até 10 s por envio, em sequência, atrasando todos | [09:04] Bruno; [09:12] Diego; [09:42] Diego | Lote pequeno; métricas M2 e M5 para detectar; escalar fica para o futuro ([09:13] Diego) |
| Retry ou replay entrega fora de ordem eventos do mesmo pedido (um `PAID` em backoff sai depois do `PROCESSING`) | [09:13] Larissa (ordering só por `order_id`), combinado com [09:15] Diego | Limitação documentada; `from_status`/`to_status` e `timestamp` no payload permitem ao cliente detectar |
| Entrega duplicada (queda entre o POST e o `DELIVERED`, recuperação de `PROCESSING`, replay) | [09:24] Diego | `X-Event-Id` estável; dedup documentada no portal ([09:26] Marcos) |
| Secret em texto no banco, necessária para assinar | [09:21] Bruno/Sofia; Q4 do RFC | Nunca devolvida após criação ou rotação; redaction no logger; revisão da Sofia ([09:46] Sofia) |
| Vazamento de secret ou assinatura em log | [09:22] Diego | `redactPaths` novos + regra de logar só ids (9.2) |
| Mais de uma instância do worker rodando por engano: perde a ordem e a recuperação de 8.4 rouba eventos em voo | ADR-002 (single-worker) | Operar com uma réplica. Guarda opcional (*detalhe proposto*): `SELECT GET_LOCK('webhook_worker', 0)` no boot, saindo se não conseguir |
| Worker não sobe sem `JWT_SECRET` | `src/config/env.ts` | Mesmo `.env` da API (seção 11) |
| Assinatura calculada sobre JSON re-serializado não bate (ordem de chaves do JSON do MySQL) | 4.4, item 8 | Assinar sempre o `body` exato enviado; documentar para o cliente "validar sobre os bytes crus" |
| Crescimento da outbox e de `webhook_deliveries` | Arquivamento fora de escopo, [09:08] Diego | Índices compostos; acompanhar volume com M1/M3; arquivamento em fase futura |
| Tabelas `PENDING` acumulando por cliente fora do ar | [09:16] Diego (indisponibilidade de 2 h) | Backoff por `nextAttemptAt` não bloqueia os demais; DLQ após a janela |

### 13.2 Questões novas levantadas por este FDD (QF)

Somam-se às Q1–Q6 do [RFC](RFC.md#6-questões-em-aberto).

| # | Questão | Contrato adotado até decidir | Quem decide |
|---|---|---|---|
| QF-1 | Durante as 24 h da rotação, o worker manda **duas assinaturas**? A reunião não definiu ([09:21] Sofia; [09:22] Sofia) | Duas assinaturas no `X-Signature`, separadas por vírgula, nova primeiro (5.5) | Sofia |
| QF-2 | O `X-Timestamp` deveria entrar na assinatura para a detecção de replay pelo cliente valer ([09:44] Diego)? Hoje a decisão é "sobre o corpo" ([09:22] Sofia) | Só o corpo é assinado | Sofia |
| QF-3 | Correlacionar `requestId` → `event_id` de forma direta (coluna `requestId` na outbox + parâmetro em `publishWebhookEvent`) | Correlação indireta por `orderId` e horário (9.3) | Bruno e Diego |
| QF-4 | Como o ADMIN descobre o id da dead letter para o replay? Não há endpoint de listagem da DLQ | Consulta M4 (9.1) | Larissa e Diego |
| QF-5 | Código `WEBHOOK_INVALID_URL` específico (regra no service) ou `VALIDATION_ERROR` do Zod? | `VALIDATION_ERROR` (7.1, nota 2) | Bruno e Larissa |
