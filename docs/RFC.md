# RFC — Sistema de Webhooks de Notificação de Pedidos

## 1. Metadados

| Campo | Valor |
|---|---|
| **Título** | Sistema de Webhooks de Notificação de Pedidos |
| **Autor** | Larissa (Tech Lead). Ela disse que abriria o design doc: "Eu vou abrir o doc de design da feature" ([09:50] Larissa) |
| **Status** | Em revisão |
| **Data** | A transcrição registra apenas "quinta-feira, 09:00". A data do calendário não consta nas fontes |
| **Revisores** | Bruno (Eng. Pleno, time de Pedidos) e Diego (Eng. Sênior, time de Plataforma), chamados para revisar o design antes de começar a codar ([09:50] Larissa). Sofia (Eng. de Segurança) fará a revisão de segurança antes do deploy, com pelo menos dois dias úteis ([09:46] Sofia). Marcos (Product Manager) valida escopo e requisitos de negócio |
| **Documentos relacionados** | [PRD](PRD.md) · [FDD](FDD.md) · [ADRs](adrs/) |

## 2. Resumo executivo (TL;DR)

Propomos webhooks **outbound** que avisam clientes B2B da mudança de status de pedidos em menos de 10 s. O evento é gravado numa **outbox no MySQL** na mesma transação de `OrderService.changeStatus`. Um **worker separado**, em polling de 2 s, entrega o evento assinado com **HMAC-SHA256**, garantia **at-least-once**. Falhas seguem **backoff exponencial** e terminam numa **DLQ** com replay por ADMIN. Sem infraestrutura nova. Os pontos abertos mais sérios são de autorização (seção 6).

## 3. Contexto e problema

Atlas Comercial, MaxDistribuição e Nova Cargo pediram formalmente notificação quando o status dos seus pedidos muda. Hoje fazem polling em `GET /orders`, o que deixa a integração "lenta e cara", e a Atlas pode migrar para um concorrente se não houver entrega até o fim do trimestre ([09:00] Marcos). Para eles, "qualquer coisa abaixo de 10 segundos já é 'tempo real'" ([09:02] Marcos). O fluxo é só de saída ([09:02] Marcos).

A aplicação **não tem hoje nenhum mecanismo de eventos, filas ou notificação**: não há webhook, outbox, fila ou emissor de eventos em `src/`, `prisma/` ou `package.json`. Consultar a API é a única forma de saber que um pedido mudou.

O ponto natural de disparo seria `OrderService.changeStatus` (`src/modules/orders/order.service.ts`), mas não de forma síncrona. O método roda num único `prisma.$transaction` (valida a transição, debita ou repõe estoque quando aplicável, atualiza `orders`, insere em `order_status_history`). Com HTTP ali dentro, "qualquer cliente lento vai travar mudança de status pra outros pedidos", e desfazer o status porque o cliente está fora do ar não é opção ([09:04] Bruno).

## 4. Proposta técnica

PROP-01 — **Captura atômica do evento.** Dentro da transação de `changeStatus`, `publishWebhookEvent(tx, order, fromStatus, toStatus)` grava o evento numa outbox no MySQL existente. Se a inserção falhar, o status sofre rollback junto. → [ADR-001](adrs/ADR-001-outbox-no-mysql.md)

PROP-02 — **O que é gravado.** Payload renderizado como snapshot e filtro por status aplicados na inserção; se nenhum webhook do customer quer o status, nada é gravado. → [ADR-007](adrs/ADR-007-snapshot-do-payload-e-filtro-na-insercao.md)

PROP-03 — **Entrega.** Um único worker em processo separado (`src/worker.ts`, novo, com PrismaClient próprio) lê pendentes a cada 2 s e faz o POST com timeout de 10 s. Ordering só por `order_id` e só com um worker, como limitação conhecida. → [ADR-002](adrs/ADR-002-worker-em-processo-separado-com-polling.md)

PROP-04 — **Falhas.** Backoff exponencial 1m/5m/30m/2h/12h; esgotadas as tentativas, o evento vai para uma tabela de dead letter, com replay admin de volta à outbox. → [ADR-003](adrs/ADR-003-retry-com-backoff-exponencial-e-dlq.md)

PROP-05 — **Autenticidade.** HMAC-SHA256 do corpo em `X-Signature`, secret por endpoint, rotação com 24 h de validade da antiga; URL obrigatoriamente HTTPS. → [ADR-004](adrs/ADR-004-hmac-sha256-com-secret-por-endpoint.md)

PROP-06 — **Semântica de entrega.** At-least-once; o cliente deduplica pelo `X-Event-Id` (UUID). → [ADR-005](adrs/ADR-005-entrega-at-least-once-com-x-event-id.md)

PROP-07 — **Organização do código.** Módulo novo `src/modules/webhooks` no padrão atual, reusando `AppError`, middleware de erro, Zod, Pino e `requireRole`, com prefixo `WEBHOOK_`. → [ADR-006](adrs/ADR-006-reuso-dos-padroes-existentes-do-projeto.md)

Haverá CRUD de configuração, histórico de entregas e replay de DLQ (ADMIN); contratos, modelo de dados e algoritmo do worker ficam no [FDD](FDD.md).

```mermaid
flowchart LR
    subgraph API["Processo da API"]
        C[PATCH /orders/:id/status] --> S["OrderService.changeStatus<br/>(transação única)"]
        S --> T1[(orders +<br/>order_status_history)]
        S -- "publishWebhookEvent(tx, …)<br/>filtro + snapshot" --> OB[(webhook_outbox)]
        ADM["Replay DLQ<br/>(role ADMIN)"] -- "volta a pendente" --> OB
        CFG[CRUD de webhooks /<br/>histórico de entregas] --> WC[(configuração<br/>de webhooks)]
    end
    subgraph WK["Processo do worker (src/worker.ts, novo)"]
        W["Polling a cada 2 s"]
    end
    OB --> W
    WC -. url + secret .-> W
    W -- "POST HTTPS + HMAC<br/>X-Event-Id, timeout 10 s" --> CL[Endpoint do cliente]
    W -- "falha → backoff<br/>1m/5m/30m/2h/12h" --> OB
    W -- "tentativas esgotadas" --> DLQ[(webhook_dead_letter)]
    DLQ --> ADM
```

## 5. Alternativas consideradas

| ID | Alternativa | Quem propôs/levantou | Trade-off / motivo do descarte |
|---|---|---|---|
| ALT-01 | Disparo HTTP síncrono no `changeStatus` | Larissa, como primeira opção ([09:03] Larissa) | Cliente lento trava mudanças de status de outros pedidos; não dá para desfazer o status ([09:04] Bruno; [09:06] Diego) |
| ALT-02 | Redis Streams / infra de fila nova | Larissa ([09:07] Larissa) | Infra nova para um time pequeno: "overengineering" ([09:07] Diego) |
| ALT-03 | Trigger do banco / LISTEN-NOTIFY para reatividade | Bruno ([09:09] Bruno) | MySQL não tem LISTEN/NOTIFY e trigger não avisa processo externo; polling de 2 s já atende ([09:09] Diego) |
| ALT-04 | Múltiplos workers em paralelo agora | Diego, ao explicar o ordering ([09:12] Diego); Bruno perguntou sobre escalar ([09:13] Bruno) | Perde o ordering por pedido; "problema do futuro" ([09:12]–[09:13] Diego) |
| ALT-05 | Retry indefinido | Citado por Diego como posição de terceiros ([09:15] Diego) | O evento pode "ficar pendurado pra sempre se o cliente sumiu" ([09:15] Diego) |
| ALT-06 | 3 tentativas | Bruno ([09:16] Bruno) | Não cobre indisponibilidades reais, já houve uma de 2 h ([09:16] Diego) |
| ALT-07 | DLQ como status na própria outbox | Larissa, como opção ([09:17] Larissa) | Tabela separada deixa a outbox "mais limpa" e guarda evidência para reprocessar ([09:18] Diego) |
| ALT-08 | Secret global da plataforma | Descartada por Sofia ([09:21] Sofia) | "Senão se vaza uma, vaza tudo." ([09:21] Sofia) |
| ALT-09 | Exactly-once | Descartado por Diego ([09:25] Diego) | "exigiria coordenação dos dois lados e fica muito mais complexo" ([09:25] Diego) |
| ALT-10 | Renderizar o payload no envio | Bruno, como pergunta ([09:51] Bruno) | O evento não refletiria o estado do momento da mudança ([09:52] Larissa) |

## 6. Questões em aberto

| # | Questão | Origem | Impacto de ficar aberto | Quem decide |
|---|---|---|---|---|
| Q1 | **Rate limiting de saída** (50 mudanças/min = 50 chamadas) | [09:38] Diego; "observar e decidir depois" ([09:39] Larissa) | Sem métrica ou gatilho para reabrir; cliente pode ser sobrecarregado | Larissa e Diego, depois de observar em produção |
| Q2 | **`customer_id` no body ou no path** | "passado no body ou no path. Não vem do JWT." ([09:32] Larissa) | Bloqueia o contrato das rotas no FDD | Larissa e Bruno |
| Q3 | **"5 tentativas" × 5 intervalos.** Envio inicial + 5 intervalos = 6 envios; "quase 15 horas" só fecha usando todos | [09:17] Diego; "total 5 tentativas" ([09:48] Larissa) | Muda quando o evento vai à DLQ e a janela prometida | Larissa e Diego (ver [ADR-003](adrs/ADR-003-retry-com-backoff-exponencial-e-dlq.md)) |
| Q4 | **Armazenamento da secret.** Precisa ser recuperável para assinar; texto puro ou criptografada, e se `GET` a devolve, não foi definido. O `redact` de `src/shared/logger` não cobre `secret` nem `X-Signature` | [09:21] Bruno/Sofia; vazamento em log citado em [09:22] Diego | Vazamento via banco, log ou API | Sofia |
| Q5 | **Sem vínculo User↔Customer** em `prisma/schema.prisma`. Com CRUD aberto a qualquer autenticado, qualquer usuário administra webhooks (e secrets) de qualquer customer | "A gente tem usuários que representam o cliente." ([09:32] Marcos); "Por enquanto sim" ([09:37] Sofia) | Um cliente poderia ler ou redirecionar eventos de outro | Sofia e Larissa, com Marcos (modelo de acesso) |
| Q6 | **Registro público aceita ADMIN.** `POST /api/v1/auth/register` é público e `registerSchema.role` aceita `'ADMIN'` (`src/modules/auth/auth.schemas.ts`); "replay só ADMIN" é contornável | [09:36] Sofia/Larissa (divergência não levantada na reunião) | O controle de acesso à DLQ é nominal | Sofia e Larissa |

Este RFC não propõe mudanças no código existente para Q5 e Q6. São pontos para decisão da equipe.

## 7. Impacto e riscos

**Impacto no código existente**

- **`OrderService.changeStatus`**: ganha `publishWebhookEvent(tx, …)` na transação; falha na outbox passa a desfazer a mudança de status ([09:40] Bruno).
- **Schema Prisma**: novas tabelas (outbox, dead letter, configuração); `tests/setup.ts` precisa limpá-las.
- **Novo entry-point** `src/worker.ts` + `npm run worker` ([09:11] Larissa): fora do Express, sem cobertura do `errorMiddleware`, e herda as exigências de `src/config/env.ts`.
- **Roteamento**: registro em `src/app.ts` e `src/routes/index.ts`, sob `/api/v1`.

**Riscos**

Probabilidade e impacto são estimativas deste RFC; a coluna "Origem" aponta de onde cada risco vem.

| ID | Risco | Origem | Prob. | Impacto | Mitigação |
|---|---|---|---|---|---|
| RISCO-01 | Cliente lento segura o worker único (até 10 s por chamada), repetindo o problema que descartou o síncrono | [09:04] Bruno; [09:12], [09:42] Diego | Média | Alto (ameaça os < 10 s) | Medir latência fim a fim; escalar é futuro previsto ([09:13] Diego) |
| RISCO-02 | Cliente recebe o mesmo evento duas vezes | [09:24] Diego | Alta | Médio | `X-Event-Id` e documentação no portal ([09:26] Marcos) |
| RISCO-03 | Retry ou replay entregam fora de ordem um evento antigo do mesmo pedido | Limitação de ordering em [09:13] Larissa, combinada com o retry de [09:15] Diego | Média | Médio | Limitação documentada; `from_status`/`to_status` permitem ao cliente detectar |
| RISCO-04 | Vazamento de secret | [09:22] Diego | Média | Alto | Secret por endpoint, rotação com 24 h, revisão da Sofia (Q4) |
| RISCO-05 | Prazo: Atlas ameaça migrar para um concorrente | [09:00], [09:45] Marcos | Média | Alto | Três sprints, com a revisão de segurança incluída ([09:47] Larissa) |

Fora de escopo desta proposta: e-mail de alerta ao cliente (próxima fase, [09:37] Larissa), dashboard ([09:40] Larissa), arquivamento das linhas entregues ([09:08] Diego) e múltiplos workers ([09:13] Diego).

## 8. Decisões relacionadas

- [ADR-001](adrs/ADR-001-outbox-no-mysql.md): outbox no MySQL, gravada na mesma transação de `changeStatus`.
- [ADR-002](adrs/ADR-002-worker-em-processo-separado-com-polling.md): worker único, em processo separado, com polling de 2 s e ordering só por `order_id`.
- [ADR-003](adrs/ADR-003-retry-com-backoff-exponencial-e-dlq.md): backoff 1m/5m/30m/2h/12h, DLQ em tabela separada e replay admin.
- [ADR-004](adrs/ADR-004-hmac-sha256-com-secret-por-endpoint.md): HMAC-SHA256 do corpo, secret por endpoint e rotação com 24 h de grace period.
- [ADR-005](adrs/ADR-005-entrega-at-least-once-com-x-event-id.md): at-least-once com `X-Event-Id` para dedup no cliente.
- [ADR-006](adrs/ADR-006-reuso-dos-padroes-existentes-do-projeto.md): reuso dos padrões do projeto (módulo, `AppError`, Pino, Zod, `requireRole`, prefixo `WEBHOOK_`).
- [ADR-007](adrs/ADR-007-snapshot-do-payload-e-filtro-na-insercao.md): snapshot do payload e filtro de status na inserção na outbox.
