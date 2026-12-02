# Tracker — Matriz de rastreabilidade dos design docs de webhooks

Esta matriz liga cada item registrado no [PRD](PRD.md), no [RFC](RFC.md), no [FDD](FDD.md) e nos [ADRs](adrs/) à sua origem: uma fala da reunião em `TRANSCRICAO.md` ou um arquivo real do repositório. Ela é a defesa contra alucinação: item sem origem identificável não fica no documento. **Convenções:** o **ID** é o prefixo do documento (`PRD-`, `RFC-`, `FDD-`) somado ao ID local que existe literalmente no documento (ex.: `PRD-RF-01` → "RF-01" no PRD); os ADRs usam o próprio número (`ADR-003`) e as alternativas, `ADR-003-ALT-1`. Itens que não tinham ID local receberam um rótulo curto no próprio documento (`OUT-xx` e `DEC-xx` no PRD; `ALT-xx`, `RISCO-xx` e `PROP-xx` no RFC; `CONTRATO-xx`, `ERR-xx` e `INT-xx` no FDD; `ALT-n` nos ADRs). A **Fonte** é `TRANSCRICAO` ou `CODIGO`. Na **Localização**, `TRANSCRICAO` traz `[hh:mm] Nome` da fala que origina o item (quem propôs ou decidiu; até duas falas separadas por "; "), e `CODIGO` traz o caminho do arquivo real, com o símbolo entre parênteses quando ajuda. Itens marcados nos documentos como "detalhe de implementação proposto" ou "proposta do PRD" apontam para o arquivo cujo padrão foi seguido ou para a fala que motivou o detalhe.

| ID | Documento | Tipo | Conteúdo (resumo) | Fonte | Localização |
|---|---|---|---|---|---|
| PRD-RF-01 | docs/PRD.md | Requisito Funcional | Notificação automática a cada webhook ativo interessado quando o pedido muda de status | TRANSCRICAO | [09:00] Marcos; [09:40] Bruno |
| PRD-RF-02 | docs/PRD.md | Requisito Funcional | Cadastro de webhook (URL + status de interesse) por usuário autenticado; cliente informado na requisição | TRANSCRICAO | [09:31] Marcos; [09:32] Larissa |
| PRD-RF-03 | docs/PRD.md | Requisito Funcional | Secret gerada pela plataforma e devolvida na criação | TRANSCRICAO | [09:31] Marcos |
| PRD-RF-04 | docs/PRD.md | Requisito Funcional | Filtro por status: mudanças fora da lista não geram notificação | TRANSCRICAO | [09:33] Marcos; [09:34] Bruno |
| PRD-RF-05 | docs/PRD.md | Requisito Funcional | Listagem dos webhooks de um cliente | TRANSCRICAO | [09:33] Bruno |
| PRD-RF-06 | docs/PRD.md | Requisito Funcional | Edição de webhook (URL, status, ativo/inativo) | TRANSCRICAO | [09:33] Bruno; [09:21] Bruno |
| PRD-RF-07 | docs/PRD.md | Requisito Funcional | Remoção de webhook | TRANSCRICAO | [09:33] Bruno |
| PRD-RF-08 | docs/PRD.md | Requisito Funcional | Rotação de secret pela API com 24 h de validade da antiga | TRANSCRICAO | [09:21] Sofia |
| PRD-RF-09 | docs/PRD.md | Requisito Funcional | Histórico das últimas 100 entregas com sucesso/falha, payload, resposta e tempo | TRANSCRICAO | [09:34] Marcos |
| PRD-RF-10 | docs/PRD.md | Requisito Funcional | Retentativa automática com intervalos crescentes e dead letter com motivo | TRANSCRICAO | [09:15] Diego; [09:18] Diego |
| PRD-RF-11 | docs/PRD.md | Requisito Funcional | Replay da DLQ só por ADMIN, com auditoria de quem fez | TRANSCRICAO | [09:18] Diego; [09:36] Sofia |
| PRD-RF-12 | docs/PRD.md | Requisito Funcional | Assinatura verificável de toda notificação com a secret do webhook | TRANSCRICAO | [09:19] Sofia; [09:20] Sofia |
| PRD-RF-13 | docs/PRD.md | Requisito Funcional | Identificador único do evento, estável entre reenvios, para dedup | TRANSCRICAO | [09:25] Diego |
| PRD-RF-14 | docs/PRD.md | Requisito Funcional | Identificação do webhook de origem em toda notificação | TRANSCRICAO | [09:44] Sofia; [09:45] Diego |
| PRD-RF-15 | docs/PRD.md | Requisito Funcional | Conteúdo enxuto (sem itens) e fiel ao momento da mudança | TRANSCRICAO | [09:43] Diego; [09:52] Larissa |
| PRD-RNF-01 | docs/PRD.md | Requisito Não Funcional | Latência abaixo de 10 s para cliente saudável | TRANSCRICAO | [09:02] Marcos |
| PRD-RNF-02 | docs/PRD.md | Requisito Não Funcional | Detecção de novos eventos a cada 2 s | TRANSCRICAO | [09:09] Diego; [09:10] Larissa |
| PRD-RNF-03 | docs/PRD.md | Requisito Não Funcional | Timeout de 10 s por chamada; estouro conta como falha | TRANSCRICAO | [09:42] Diego |
| PRD-RNF-04 | docs/PRD.md | Requisito Não Funcional | 5 tentativas com backoff 1m/5m/30m/2h/12h (contagem em aberto) | TRANSCRICAO | [09:17] Diego; [09:17] Larissa |
| PRD-RNF-05 | docs/PRD.md | Requisito Não Funcional | Garantia at-least-once | TRANSCRICAO | [09:24] Diego |
| PRD-RNF-06 | docs/PRD.md | Requisito Não Funcional | URL obrigatoriamente HTTPS; `http` recusado com erro de validação | TRANSCRICAO | [09:23] Sofia |
| PRD-RNF-07 | docs/PRD.md | Requisito Não Funcional | HMAC-SHA256 sobre o corpo com secret única por webhook | TRANSCRICAO | [09:20] Sofia; [09:21] Sofia |
| PRD-RNF-08 | docs/PRD.md | Requisito Não Funcional | Limite de 64 KB por notificação; erro, nunca truncamento | TRANSCRICAO | [09:23] Sofia; [09:24] Diego |
| PRD-RNF-09 | docs/PRD.md | Requisito Não Funcional | Atomicidade entre mudança de status e registro do evento | TRANSCRICAO | [09:06] Diego; [09:40] Bruno |
| PRD-RNF-10 | docs/PRD.md | Requisito Não Funcional | Worker em processo separado da API | TRANSCRICAO | [09:11] Diego |
| PRD-RNF-11 | docs/PRD.md | Requisito Não Funcional | Ordem garantida só por pedido e com worker único | TRANSCRICAO | [09:12] Diego; [09:13] Larissa |
| PRD-RNF-12 | docs/PRD.md | Requisito Não Funcional | Reuso dos padrões do projeto e nenhuma infraestrutura nova | TRANSCRICAO | [09:07] Diego; [09:30] Larissa |
| PRD-RNF-13 | docs/PRD.md | Requisito Não Funcional | Gestão para qualquer autenticado "por enquanto"; replay só ADMIN | TRANSCRICAO | [09:36] Sofia; [09:37] Sofia |
| PRD-RNF-14 | docs/PRD.md | Requisito Não Funcional | Revisão de segurança da Sofia, mínimo 2 dias úteis, antes do deploy | TRANSCRICAO | [09:46] Sofia |
| PRD-O1 | docs/PRD.md | Métrica | Latência mudança→entrega abaixo de 10 s (consulta M5) | TRANSCRICAO | [09:02] Marcos |
| PRD-O2 | docs/PRD.md | Métrica | Atraso de detecção de 2 s; backlog mais antigo abaixo de 10 s (M2) | TRANSCRICAO | [09:09] Diego; [09:10] Marcos |
| PRD-O3 | docs/PRD.md | Métrica | Janela de ~15 h; indisponibilidade de 2 h termina com 0 eventos na DLQ | TRANSCRICAO | [09:17] Diego; [09:16] Diego |
| PRD-O4 | docs/PRD.md | Métrica | 3 de 3 clientes solicitantes integrados | TRANSCRICAO | [09:00] Marcos |
| PRD-O5 | docs/PRD.md | Métrica | Entrega em 3 sprints com a revisão de segurança incluída | TRANSCRICAO | [09:46] Larissa; [09:47] Larissa |
| PRD-R1 | docs/PRD.md | Risco | Atraso na entrega e migração da Atlas para o concorrente | TRANSCRICAO | [09:00] Marcos; [09:45] Marcos |
| PRD-R2 | docs/PRD.md | Risco | Cliente processa o mesmo evento duas vezes | TRANSCRICAO | [09:24] Diego; [09:25] Sofia |
| PRD-R3 | docs/PRD.md | Risco | Vazamento de secret permite forjar notificações | TRANSCRICAO | [09:22] Diego |
| PRD-R4 | docs/PRD.md | Risco | Registro público aceita role ADMIN, tornando o replay restrito só no nome | CODIGO | src/modules/auth/auth.schemas.ts (registerSchema) |
| PRD-R5 | docs/PRD.md | Risco | Sem vínculo usuário↔cliente; um usuário gerencia webhooks de outro cliente | CODIGO | prisma/schema.prisma (model User) |
| PRD-R6 | docs/PRD.md | Risco | Cliente lento atrasa todos com worker único e timeout de 10 s | TRANSCRICAO | [09:12] Diego; [09:42] Diego |
| PRD-R7 | docs/PRD.md | Risco | Eventos do mesmo pedido fora de ordem em retentativa ou replay | TRANSCRICAO | [09:13] Larissa; [09:15] Diego |
| PRD-OUT-01 | docs/PRD.md | Fora de Escopo | E-mail de alerta ao cliente quando o webhook falha (próxima fase) | TRANSCRICAO | [09:37] Larissa |
| PRD-OUT-02 | docs/PRD.md | Fora de Escopo | Dashboard visual para o cliente | TRANSCRICAO | [09:40] Larissa |
| PRD-OUT-03 | docs/PRD.md | Fora de Escopo | Rate limiting de saída ("observar e decidir depois") | TRANSCRICAO | [09:39] Diego; [09:39] Larissa |
| PRD-OUT-04 | docs/PRD.md | Fora de Escopo | Arquivamento das linhas entregues (~30 dias) | TRANSCRICAO | [09:08] Diego |
| PRD-OUT-05 | docs/PRD.md | Fora de Escopo | Múltiplos workers / escala horizontal | TRANSCRICAO | [09:13] Diego |
| PRD-OUT-06 | docs/PRD.md | Fora de Escopo | Garantia exactly-once | TRANSCRICAO | [09:25] Diego |
| PRD-OUT-07 | docs/PRD.md | Fora de Escopo | Webhooks de entrada (cliente → plataforma) | TRANSCRICAO | [09:02] Marcos |
| PRD-OUT-08 | docs/PRD.md | Fora de Escopo | Evento na criação do pedido (só `changeStatus` foi incluído) | TRANSCRICAO | [09:40] Bruno |
| PRD-OUT-09 | docs/PRD.md | Fora de Escopo | Garantia de ordem global entre pedidos | TRANSCRICAO | [09:13] Larissa; [09:14] Marcos |
| PRD-OUT-10 | docs/PRD.md | Fora de Escopo | Itens do pedido na notificação | TRANSCRICAO | [09:43] Diego |
| PRD-DEC-01 | docs/PRD.md | Trade-off | Outbox no MySQL na mesma transação; falha no registro desfaz o status | TRANSCRICAO | [09:06] Diego; [09:40] Bruno |
| PRD-DEC-02 | docs/PRD.md | Trade-off | Worker único separado a cada 2 s; atraso de detecção e sem escala horizontal | TRANSCRICAO | [09:09] Diego; [09:12] Diego |
| PRD-DEC-03 | docs/PRD.md | Trade-off | Backoff + DLQ com replay manual; cliente fora mais de ~15 h depende de ADMIN | TRANSCRICAO | [09:17] Diego; [09:18] Diego |
| PRD-DEC-04 | docs/PRD.md | Trade-off | HMAC com secret por webhook e rotação de 24 h; secret guardada de forma recuperável | TRANSCRICAO | [09:21] Sofia; [09:22] Sofia |
| PRD-DEC-05 | docs/PRD.md | Trade-off | At-least-once com id de evento; dedup fica com o cliente | TRANSCRICAO | [09:25] Diego |
| PRD-DEC-06 | docs/PRD.md | Trade-off | Reuso dos padrões do projeto; herda as lacunas de autorização | TRANSCRICAO | [09:30] Larissa |
| PRD-DEC-07 | docs/PRD.md | Trade-off | Snapshot e filtro no registro; mudanças posteriores não afetam eventos já gravados | TRANSCRICAO | [09:52] Larissa; [09:34] Bruno |
| RFC-PROP-01 | docs/RFC.md | Decisão | Captura atômica: `publishWebhookEvent(tx, …)` grava na outbox dentro de `changeStatus` | TRANSCRICAO | [09:06] Diego; [09:41] Bruno |
| RFC-PROP-02 | docs/RFC.md | Decisão | Payload como snapshot e filtro por status na inserção | TRANSCRICAO | [09:52] Larissa; [09:34] Bruno |
| RFC-PROP-03 | docs/RFC.md | Decisão | Worker único em processo separado, polling 2 s, timeout 10 s | TRANSCRICAO | [09:09] Diego; [09:11] Diego |
| RFC-PROP-04 | docs/RFC.md | Decisão | Backoff 1m/5m/30m/2h/12h, dead letter e replay admin | TRANSCRICAO | [09:17] Diego; [09:18] Diego |
| RFC-PROP-05 | docs/RFC.md | Decisão | HMAC-SHA256 em `X-Signature`, secret por endpoint, rotação 24 h, HTTPS | TRANSCRICAO | [09:20] Sofia; [09:21] Sofia |
| RFC-PROP-06 | docs/RFC.md | Decisão | At-least-once com dedup pelo `X-Event-Id` | TRANSCRICAO | [09:25] Diego |
| RFC-PROP-07 | docs/RFC.md | Decisão | Módulo `src/modules/webhooks` no padrão atual, prefixo `WEBHOOK_` | TRANSCRICAO | [09:27] Bruno; [09:30] Larissa |
| RFC-ALT-01 | docs/RFC.md | Alternativa Descartada | Disparo HTTP síncrono no `changeStatus` | TRANSCRICAO | [09:04] Bruno; [09:06] Diego |
| RFC-ALT-02 | docs/RFC.md | Alternativa Descartada | Redis Streams / infra de fila nova | TRANSCRICAO | [09:07] Larissa; [09:07] Diego |
| RFC-ALT-03 | docs/RFC.md | Alternativa Descartada | Trigger do banco / LISTEN-NOTIFY | TRANSCRICAO | [09:09] Bruno; [09:09] Diego |
| RFC-ALT-04 | docs/RFC.md | Alternativa Descartada | Múltiplos workers em paralelo agora | TRANSCRICAO | [09:12] Diego; [09:13] Diego |
| RFC-ALT-05 | docs/RFC.md | Alternativa Descartada | Retry indefinido | TRANSCRICAO | [09:15] Diego |
| RFC-ALT-06 | docs/RFC.md | Alternativa Descartada | 3 tentativas | TRANSCRICAO | [09:16] Bruno; [09:16] Diego |
| RFC-ALT-07 | docs/RFC.md | Alternativa Descartada | DLQ como status na própria outbox | TRANSCRICAO | [09:17] Larissa; [09:18] Diego |
| RFC-ALT-08 | docs/RFC.md | Alternativa Descartada | Secret global da plataforma | TRANSCRICAO | [09:21] Sofia |
| RFC-ALT-09 | docs/RFC.md | Alternativa Descartada | Exactly-once | TRANSCRICAO | [09:25] Diego |
| RFC-ALT-10 | docs/RFC.md | Alternativa Descartada | Renderizar o payload no envio | TRANSCRICAO | [09:51] Bruno; [09:52] Larissa |
| RFC-Q1 | docs/RFC.md | Questão em Aberto | Rate limiting de saída sem gatilho para reabrir | TRANSCRICAO | [09:38] Diego; [09:39] Larissa |
| RFC-Q2 | docs/RFC.md | Questão em Aberto | `customer_id` no body ou no path | TRANSCRICAO | [09:32] Larissa |
| RFC-Q3 | docs/RFC.md | Questão em Aberto | "5 tentativas" × 5 intervalos (5 ou 6 envios) | TRANSCRICAO | [09:17] Diego; [09:48] Larissa |
| RFC-Q4 | docs/RFC.md | Questão em Aberto | Armazenamento e exposição da secret | TRANSCRICAO | [09:21] Sofia; [09:22] Diego |
| RFC-Q5 | docs/RFC.md | Questão em Aberto | Sem vínculo User↔Customer com CRUD aberto a qualquer autenticado | CODIGO | prisma/schema.prisma (model User) |
| RFC-Q6 | docs/RFC.md | Questão em Aberto | Registro público aceita ADMIN; restrição do replay é contornável | CODIGO | src/modules/auth/auth.schemas.ts (registerSchema) |
| RFC-RISCO-01 | docs/RFC.md | Risco | Cliente lento segura o worker único e ameaça os < 10 s | TRANSCRICAO | [09:12] Diego; [09:42] Diego |
| RFC-RISCO-02 | docs/RFC.md | Risco | Cliente recebe o mesmo evento duas vezes | TRANSCRICAO | [09:24] Diego |
| RFC-RISCO-03 | docs/RFC.md | Risco | Retry ou replay entrega fora de ordem evento antigo do mesmo pedido | TRANSCRICAO | [09:13] Larissa; [09:15] Diego |
| RFC-RISCO-04 | docs/RFC.md | Risco | Vazamento de secret | TRANSCRICAO | [09:22] Diego |
| RFC-RISCO-05 | docs/RFC.md | Risco | Prazo: Atlas ameaça migrar para o concorrente | TRANSCRICAO | [09:00] Marcos; [09:45] Marcos |
| FDD-OT-1 | docs/FDD.md | Métrica | Latência commit→entrega abaixo de 10 s | TRANSCRICAO | [09:02] Marcos |
| FDD-OT-2 | docs/FDD.md | Restrição | Intervalo de polling de 2 s (`POLL_INTERVAL_MS`) | TRANSCRICAO | [09:09] Diego; [09:10] Larissa |
| FDD-OT-3 | docs/FDD.md | Restrição | Timeout HTTP de 10 s por chamada (`AbortSignal.timeout`) | TRANSCRICAO | [09:42] Diego |
| FDD-OT-4 | docs/FDD.md | Restrição | Corpo máximo de 64 KB, erro se passar, sem truncar | TRANSCRICAO | [09:24] Diego; [09:24] Larissa |
| FDD-OT-5 | docs/FDD.md | Restrição | Backoff 1 min, 5 min, 30 min, 2 h, 12 h (`RETRY_SCHEDULE_MS`) | TRANSCRICAO | [09:17] Diego; [09:17] Larissa |
| FDD-OT-6 | docs/FDD.md | Restrição | Teto de "5 tentativas" parametrizável (`MAX_DELIVERY_ATTEMPTS`) | TRANSCRICAO | [09:15] Diego; [09:16] Larissa |
| FDD-OT-7 | docs/FDD.md | Restrição | Grace period de 24 h da secret antiga após rotação | TRANSCRICAO | [09:21] Sofia |
| FDD-OT-8 | docs/FDD.md | Restrição | Rollback de status ou evento desfaz o outro | TRANSCRICAO | [09:06] Diego; [09:40] Bruno |
| FDD-OT-9 | docs/FDD.md | Restrição | Nenhuma infraestrutura nova: só MySQL, Prisma e Node | TRANSCRICAO | [09:07] Diego; [09:11] Diego |
| FDD-CONTRATO-01 | docs/FDD.md | Contrato | `POST /api/v1/customers/:customerId/webhooks` cria webhook e devolve a secret (201) | TRANSCRICAO | [09:31] Marcos |
| FDD-CONTRATO-02 | docs/FDD.md | Contrato | `GET /api/v1/customers/:customerId/webhooks` lista sem expor secret (200) | TRANSCRICAO | [09:33] Bruno |
| FDD-CONTRATO-03 | docs/FDD.md | Contrato | `PATCH /api/v1/webhooks/:id` edita URL, statuses e active (200) | TRANSCRICAO | [09:33] Bruno |
| FDD-CONTRATO-04 | docs/FDD.md | Contrato | `DELETE /api/v1/webhooks/:id` remove fisicamente com cascade (204) | TRANSCRICAO | [09:33] Bruno |
| FDD-CONTRATO-05 | docs/FDD.md | Contrato | `POST /api/v1/webhooks/:id/rotate-secret` devolve nova secret e expiração da antiga (200) | TRANSCRICAO | [09:21] Sofia |
| FDD-CONTRATO-06 | docs/FDD.md | Contrato | `GET /api/v1/webhooks/:id/deliveries` com página padrão de 100 entregas (200) | TRANSCRICAO | [09:34] Marcos |
| FDD-CONTRATO-07 | docs/FDD.md | Contrato | `POST /api/v1/admin/webhooks/dead-letter/:id/replay` só ADMIN, mesmo `event_id` (200) | TRANSCRICAO | [09:18] Diego; [09:36] Sofia |
| FDD-CONTRATO-08 | docs/FDD.md | Contrato | POST de saída: headers `X-Event-Id`, `X-Webhook-Id`, `X-Timestamp`, `X-Signature` e corpo JSON de nove campos | TRANSCRICAO | [09:43] Diego; [09:44] Diego |
| FDD-ERR-01 | docs/FDD.md | Erro | `WEBHOOK_NOT_FOUND` (404) para webhook inexistente | TRANSCRICAO | [09:28] Bruno |
| FDD-ERR-02 | docs/FDD.md | Erro | `WEBHOOK_CUSTOMER_NOT_FOUND` (404) para `:customerId` inexistente | TRANSCRICAO | [09:32] Larissa |
| FDD-ERR-03 | docs/FDD.md | Erro | `WEBHOOK_DEAD_LETTER_NOT_FOUND` (404) no replay | TRANSCRICAO | [09:18] Diego |
| FDD-ERR-04 | docs/FDD.md | Erro | `WEBHOOK_DEAD_LETTER_ALREADY_REPLAYED` (409) em replay repetido | TRANSCRICAO | [09:18] Diego |
| FDD-ERR-05 | docs/FDD.md | Erro | `WEBHOOK_INACTIVE` (409) no replay de webhook desativado | TRANSCRICAO | [09:21] Bruno |
| FDD-ERR-06 | docs/FDD.md | Erro | `WEBHOOK_PAYLOAD_TOO_LARGE` (422) no replay acima de 64 KB | TRANSCRICAO | [09:23] Sofia; [09:24] Larissa |
| FDD-ERR-07 | docs/FDD.md | Erro | `WEBHOOK_INVALID_URL` não emitido; HTTPS fica no Zod como `VALIDATION_ERROR` | TRANSCRICAO | [09:28] Bruno; [09:23] Sofia |
| FDD-ERR-08 | docs/FDD.md | Erro | `WEBHOOK_SECRET_REQUIRED` não adotado: a secret é gerada pela plataforma | TRANSCRICAO | [09:28] Bruno; [09:31] Marcos |
| FDD-ERR-09 | docs/FDD.md | Erro | `WEBHOOK_DELIVERY_TIMEOUT`: sem resposta em 10 s, vai para retry | TRANSCRICAO | [09:42] Diego |
| FDD-ERR-10 | docs/FDD.md | Erro | `WEBHOOK_DELIVERY_HTTP_ERROR`: resposta não-2xx, vai para retry | TRANSCRICAO | [09:14] Larissa; [09:15] Diego |
| FDD-ERR-11 | docs/FDD.md | Erro | `WEBHOOK_DELIVERY_NETWORK_ERROR`: DNS, conexão ou TLS, vai para retry | TRANSCRICAO | [09:14] Larissa; [09:15] Diego |
| FDD-ERR-12 | docs/FDD.md | Erro | `WEBHOOK_MAX_ATTEMPTS_EXCEEDED`: tentativas esgotadas, outbox FAILED + DLQ | TRANSCRICAO | [09:15] Diego; [09:18] Diego |
| FDD-ERR-13 | docs/FDD.md | Erro | `WEBHOOK_PAYLOAD_TOO_LARGE` no worker: DLQ sem envio | TRANSCRICAO | [09:23] Sofia; [09:24] Larissa |
| FDD-ERR-14 | docs/FDD.md | Erro | `WEBHOOK_INACTIVE` no worker: evento pendente de webhook desativado vai à DLQ | TRANSCRICAO | [09:21] Bruno |
| FDD-ERR-15 | docs/FDD.md | Erro | Webhook removido durante o processamento: só log `webhook_event_discarded` | TRANSCRICAO | [09:33] Bruno |
| FDD-ERR-16 | docs/FDD.md | Erro | Erro inesperado no ciclo: log `webhook_worker_cycle_failed`, tenta no próximo ciclo | TRANSCRICAO | [09:09] Diego |
| FDD-QF-1 | docs/FDD.md | Questão em Aberto | Duas assinaturas no `X-Signature` durante as 24 h da rotação | TRANSCRICAO | [09:21] Sofia; [09:22] Sofia |
| FDD-QF-2 | docs/FDD.md | Questão em Aberto | `X-Timestamp` deveria entrar na assinatura? | TRANSCRICAO | [09:44] Diego; [09:22] Sofia |
| FDD-QF-3 | docs/FDD.md | Questão em Aberto | Correlação direta `requestId` → `event_id` | CODIGO | src/middlewares/request-logger.middleware.ts (requestLogger) |
| FDD-QF-4 | docs/FDD.md | Questão em Aberto | Como o ADMIN descobre o id da dead letter sem endpoint de listagem | TRANSCRICAO | [09:35] Diego |
| FDD-QF-5 | docs/FDD.md | Questão em Aberto | `WEBHOOK_INVALID_URL` no service ou `VALIDATION_ERROR` do Zod | TRANSCRICAO | [09:28] Bruno; [09:23] Sofia |
| FDD-INT-01 | docs/FDD.md | Integração | `changeStatus` chama `publishWebhookEvent(tx, …)` dentro do `$transaction` | CODIGO | src/modules/orders/order.service.ts (OrderService.changeStatus) |
| FDD-INT-02 | docs/FDD.md | Integração | Novas classes de erro `Webhook*` no padrão de `InsufficientStockError` | CODIGO | src/shared/errors/http-errors.ts (InsufficientStockError) |
| FDD-INT-03 | docs/FDD.md | Integração | Exportação das novas classes de erro | CODIGO | src/shared/errors/index.ts |
| FDD-INT-04 | docs/FDD.md | Integração | `AppError` como base dos 404 com código próprio | CODIGO | src/shared/errors/app-error.ts (AppError) |
| FDD-INT-05 | docs/FDD.md | Integração | `errorMiddleware` serializa os erros do módulo sem mudança | CODIGO | src/middlewares/error.middleware.ts (errorMiddleware) |
| FDD-INT-06 | docs/FDD.md | Integração | `authenticate` em todas as rotas; `requireRole('ADMIN')` no replay | CODIGO | src/middlewares/auth.middleware.ts (requireRole) |
| FDD-INT-07 | docs/FDD.md | Integração | `validate({ params, body, query })` com os schemas do módulo | CODIGO | src/middlewares/validate.middleware.ts (validate) |
| FDD-INT-08 | docs/FDD.md | Integração | Fonte do `requestId` dos logs da API | CODIGO | src/middlewares/request-logger.middleware.ts (requestLogger) |
| FDD-INT-09 | docs/FDD.md | Integração | Registro dos routers de webhook em `buildApiRouter` antes de `/customers` | CODIGO | src/routes/index.ts (buildApiRouter) |
| FDD-INT-10 | docs/FDD.md | Integração | Injeção manual repository → service → controller em `buildControllers` | CODIGO | src/app.ts (buildControllers) |
| FDD-INT-11 | docs/FDD.md | Integração | Novos `redactPaths` para secret e assinatura no logger Pino | CODIGO | src/shared/logger/index.ts (redactPaths) |
| FDD-INT-12 | docs/FDD.md | Integração | `src/server.ts` como modelo do entry-point do worker | CODIGO | src/server.ts (bootstrap) |
| FDD-INT-13 | docs/FDD.md | Integração | Worker importa `prisma` com instância própria e mesma `DATABASE_URL` | CODIGO | src/config/database.ts (prisma) |
| FDD-INT-14 | docs/FDD.md | Integração | Worker herda `loadEnv()`, que exige `JWT_SECRET` | CODIGO | src/config/env.ts (loadEnv) |
| FDD-INT-15 | docs/FDD.md | Integração | `paginated()` nas listagens | CODIGO | src/shared/http/response.ts (paginated) |
| FDD-INT-16 | docs/FDD.md | Integração | Modelo de `z.nativeEnum(OrderStatus)` e de paginação (máx. 100) | CODIGO | src/modules/orders/order.schemas.ts (listOrdersQuerySchema) |
| FDD-INT-17 | docs/FDD.md | Integração | Enum e quatro models novos; campo inverso `webhooks` em `Customer` | CODIGO | prisma/schema.prisma (model Customer) |
| FDD-INT-18 | docs/FDD.md | Integração | Limpeza das quatro tabelas novas no `beforeEach` | CODIGO | tests/setup.ts |
| FDD-INT-19 | docs/FDD.md | Integração | Helper `createTestWebhook` no estilo de `createTestCustomer` | CODIGO | tests/helpers/factories.ts (createTestCustomer) |
| FDD-INT-20 | docs/FDD.md | Integração | Regressão: testes atuais de `changeStatus` continuam passando | CODIGO | tests/orders.test.ts |
| FDD-INT-21 | docs/FDD.md | Integração | Scripts `worker` e `worker:dev` espelhando `start` e `dev`; nenhuma dependência nova | CODIGO | package.json (scripts) |
| ADR-001 | docs/adrs/ADR-001-outbox-no-mysql.md | Decisão | Outbox no MySQL gravada na mesma transação de `changeStatus` via `publishWebhookEvent(tx, …)` | TRANSCRICAO | [09:06] Diego; [09:08] Larissa |
| ADR-001-ALT-1 | docs/adrs/ADR-001-outbox-no-mysql.md | Alternativa Descartada | Disparo HTTP síncrono dentro de `changeStatus` | TRANSCRICAO | [09:04] Bruno; [09:06] Diego |
| ADR-001-ALT-2 | docs/adrs/ADR-001-outbox-no-mysql.md | Alternativa Descartada | Redis Streams / Redis Cluster como fila externa | TRANSCRICAO | [09:07] Larissa; [09:07] Diego |
| ADR-001-ALT-3 | docs/adrs/ADR-001-outbox-no-mysql.md | Alternativa Descartada | Injetar repository de webhook inteiro no `OrderService` | TRANSCRICAO | [09:41] Bruno; [09:41] Diego |
| ADR-002 | docs/adrs/ADR-002-worker-em-processo-separado-com-polling.md | Decisão | Worker único em processo separado, polling de 2 s, ordering só por `order_id` | TRANSCRICAO | [09:09] Diego; [09:11] Diego |
| ADR-002-ALT-1 | docs/adrs/ADR-002-worker-em-processo-separado-com-polling.md | Alternativa Descartada | Trigger de banco / notificação reativa | TRANSCRICAO | [09:09] Bruno; [09:09] Diego |
| ADR-002-ALT-2 | docs/adrs/ADR-002-worker-em-processo-separado-com-polling.md | Alternativa Descartada | Worker dentro do processo da API | TRANSCRICAO | [09:11] Diego |
| ADR-002-ALT-3 | docs/adrs/ADR-002-worker-em-processo-separado-com-polling.md | Alternativa Descartada | Múltiplos workers em paralelo desde já | TRANSCRICAO | [09:12] Diego; [09:13] Diego |
| ADR-002-ALT-4 | docs/adrs/ADR-002-worker-em-processo-separado-com-polling.md | Alternativa Descartada | Reusar no worker o mesmo PrismaClient da API | TRANSCRICAO | [09:29] Diego; [09:30] Bruno |
| ADR-003 | docs/adrs/ADR-003-retry-com-backoff-exponencial-e-dlq.md | Decisão | Backoff 1m/5m/30m/2h/12h, teto de 5 tentativas, DLQ em tabela separada e replay admin | TRANSCRICAO | [09:15] Diego; [09:17] Larissa |
| ADR-003-ALT-1 | docs/adrs/ADR-003-retry-com-backoff-exponencial-e-dlq.md | Alternativa Descartada | Retry indefinido com backoff | TRANSCRICAO | [09:15] Diego |
| ADR-003-ALT-2 | docs/adrs/ADR-003-retry-com-backoff-exponencial-e-dlq.md | Alternativa Descartada | 3 tentativas | TRANSCRICAO | [09:16] Bruno; [09:16] Diego |
| ADR-003-ALT-3 | docs/adrs/ADR-003-retry-com-backoff-exponencial-e-dlq.md | Alternativa Descartada | DLQ como status "failed" na própria outbox | TRANSCRICAO | [09:17] Larissa; [09:18] Diego |
| ADR-004 | docs/adrs/ADR-004-hmac-sha256-com-secret-por-endpoint.md | Decisão | HMAC-SHA256 do corpo em `X-Signature`, secret por endpoint, rotação com 24 h | TRANSCRICAO | [09:20] Sofia; [09:22] Sofia |
| ADR-004-ALT-1 | docs/adrs/ADR-004-hmac-sha256-com-secret-por-endpoint.md | Alternativa Descartada | Secret global da plataforma | TRANSCRICAO | [09:21] Sofia |
| ADR-004-ALT-2 | docs/adrs/ADR-004-hmac-sha256-com-secret-por-endpoint.md | Alternativa Descartada | Rotação sem período de convivência (afastada implicitamente) | TRANSCRICAO | [09:21] Sofia |
| ADR-005 | docs/adrs/ADR-005-entrega-at-least-once-com-x-event-id.md | Decisão | At-least-once com `X-Event-Id` (UUID) e dedup no cliente | TRANSCRICAO | [09:24] Diego; [09:25] Diego |
| ADR-005-ALT-1 | docs/adrs/ADR-005-entrega-at-least-once-com-x-event-id.md | Alternativa Descartada | Exactly-once | TRANSCRICAO | [09:25] Diego |
| ADR-006 | docs/adrs/ADR-006-reuso-dos-padroes-existentes-do-projeto.md | Decisão | Reuso de módulo, `AppError`, Pino, error middleware, Zod e `requireRole`, prefixo `WEBHOOK_` | TRANSCRICAO | [09:30] Larissa; [09:28] Bruno |
| ADR-006-ALT-1 | docs/adrs/ADR-006-reuso-dos-padroes-existentes-do-projeto.md | Alternativa Descartada | Infraestrutura própria do módulo (erros, resposta, logger) | TRANSCRICAO | [09:29] Bruno |
| ADR-006-ALT-2 | docs/adrs/ADR-006-reuso-dos-padroes-existentes-do-projeto.md | Alternativa Descartada | `customer_id` implícito do JWT | TRANSCRICAO | [09:32] Bruno; [09:32] Larissa |
| ADR-007 | docs/adrs/ADR-007-snapshot-do-payload-e-filtro-na-insercao.md | Decisão | Snapshot do payload e filtro por status na inserção na outbox | TRANSCRICAO | [09:52] Larissa; [09:34] Bruno |
| ADR-007-ALT-1 | docs/adrs/ADR-007-snapshot-do-payload-e-filtro-na-insercao.md | Alternativa Descartada | Guardar só `order_id` e renderizar no envio | TRANSCRICAO | [09:51] Bruno; [09:52] Larissa |
| ADR-007-ALT-2 | docs/adrs/ADR-007-snapshot-do-payload-e-filtro-na-insercao.md | Alternativa Descartada | Filtrar na hora do envio | TRANSCRICAO | [09:34] Diego; [09:34] Bruno |

## Resumo de cobertura

- **Total de linhas:** 169
- **Fonte = TRANSCRICAO:** 143 (84,6%), todas com `[hh:mm] Nome` conferido na transcrição
- **Fonte = CODIGO:** 26 (15,4%), todas com caminho existente no repositório
- **Por documento:**
  - `docs/PRD.md`: 58 (15 RF, 14 RNF, 5 objetivos, 7 riscos, 10 fora de escopo, 7 trade-offs)
  - `docs/RFC.md`: 28 (7 blocos da proposta, 10 alternativas, 6 questões, 5 riscos)
  - `docs/FDD.md`: 59 (9 objetivos técnicos/parâmetros, 8 contratos, 16 erros, 5 questões QF, 21 pontos de integração)
  - `docs/adrs/`: 24 (7 decisões centrais + 17 alternativas)

## Itens sem origem identificável

Nenhum item da tabela ficou sem origem. Os itens abaixo estão na tabela, mas a origem é **indireta** (o documento constrói o item a partir da fala, sem que ela o diga literalmente). Vale revisar:

- **ADR-004-ALT-2** (rotação sem convivência): o próprio ADR diz que não foi discutida; a origem é a justificativa do grace period em [09:21] Sofia.
- **ADR-006-ALT-1** (infraestrutura própria do módulo): não discutida como opção concreta; afastada por "Não vamos botar nada novo" ([09:29] Bruno).
- **FDD-ERR-10, FDD-ERR-11, FDD-ERR-15, FDD-ERR-16**: classificação de falhas do worker marcada no FDD como detalhe proposto; a localização aponta a fala que motiva o comportamento (retry em [09:15] Diego, remoção em [09:33] Bruno, ciclo de polling em [09:09] Diego), não uma fala que defina o código.
- **FDD-QF-3**: questão levantada só a partir do código (`requestId` em `src/middlewares/request-logger.middleware.ts`); nenhuma fala da reunião trata de correlação.
- **PRD-OUT-08** (evento na criação do pedido): a reunião não discutiu; a exclusão vem de [09:40] Bruno ter citado só `changeStatus`.
