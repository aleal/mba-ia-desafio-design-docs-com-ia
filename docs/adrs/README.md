# Architectural Decision Records

Este diretório armazena os ADRs (Architectural Decision Records) do projeto.
Cada decisão arquitetural relevante deve ser registrada aqui em um arquivo individual,
no formato MADR, nomeado sequencialmente como `ADR-NNN-titulo-em-kebab-case.md`
(por exemplo, `ADR-001-outbox-no-mysql.md`).

## Índice

### Sistema de Webhooks de Notificação de Pedidos

| ADR | Status | Resumo |
|---|---|---|
| [ADR-001: Outbox no MySQL](ADR-001-outbox-no-mysql.md) | Aceito | Eventos gravados numa tabela de outbox no MySQL existente, na mesma transação de `OrderService.changeStatus`, via `publishWebhookEvent(tx, …)`; Redis e disparo síncrono descartados. |
| [ADR-002: Worker em processo separado com polling](ADR-002-worker-em-processo-separado-com-polling.md) | Aceito | Worker único em `src/worker.ts` (`npm run worker`), com PrismaClient próprio e polling a cada 2 s; ordering só por `order_id` enquanto houver um único worker. |
| [ADR-003: Retry com backoff exponencial e DLQ](ADR-003-retry-com-backoff-exponencial-e-dlq.md) | Aceito | Backoff 1m/5m/30m/2h/12h, teto de "5 tentativas" (contagem ambígua, a confirmar), timeout de 10 s, DLQ na tabela `webhook_dead_letter` e replay manual via endpoint admin. |
| [ADR-004: HMAC-SHA256 com secret por endpoint](ADR-004-hmac-sha256-com-secret-por-endpoint.md) | Aceito | Assinatura HMAC-SHA256 do corpo no header `X-Signature`, secret única por endpoint e rotação com grace period de 24 h; armazenamento da secret não decidido. |
| [ADR-005: Entrega at-least-once com X-Event-Id](ADR-005-entrega-at-least-once-com-x-event-id.md) | Aceito | Garantia at-least-once com UUID no `X-Event-Id`; a dedup fica com o cliente e será documentada no portal do desenvolvedor; exactly-once descartado. |
| [ADR-006: Reuso dos padrões existentes do projeto](ADR-006-reuso-dos-padroes-existentes-do-projeto.md) | Aceito | Módulo `src/modules/webhooks` reusando `AppError`, `errorMiddleware`, Zod, Pino e `requireRole('ADMIN')`, com prefixo `WEBHOOK_`; registra o risco do registro público com role ADMIN. |
| [ADR-007: Snapshot do payload e filtro na inserção](ADR-007-snapshot-do-payload-e-filtro-na-insercao.md) | Aceito | Payload renderizado e filtro por status aplicados quando o evento é inserido na outbox, não no envio; nenhum dos dois consta do resumo oficial da reunião. |
