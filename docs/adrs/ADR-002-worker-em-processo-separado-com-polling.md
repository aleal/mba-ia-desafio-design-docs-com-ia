# ADR-002: Worker único, em processo separado da API, lendo a outbox por polling de 2 segundos

- **Status:** Aceito — decisão fechada na reunião técnica ("Vamos registrar isso como uma decisão. Worker em polling, 2s.", [09:10] Larissa; "Worker separado em polling de 2 segundos.", resumo de [09:48] Larissa).
- **Data:** a transcrição registra apenas "quinta-feira, 09:00"; a data do calendário não consta nas fontes.
- **Decisores:** Larissa (Tech Lead, registrou a decisão e aceitou a limitação de ordering), Diego (Engenheiro Sênior, Plataforma, propôs polling, processo separado e single-worker), Bruno (Engenheiro Pleno, Pedidos, definiu o PrismaClient próprio do worker), Marcos (Product Manager, validou os 2 s frente ao requisito do cliente).

## Contexto

Com os eventos gravados na outbox (ADR-001), falta decidir como eles saem da tabela até o cliente. As forças:

- **Requisito de latência do cliente:** "qualquer coisa abaixo de 10 segundos já é \"tempo real\"" ([09:02] Marcos).
- **MySQL não avisa processos externos.** Bruno perguntou por trigger ([09:09] Bruno); Diego explicou que "MySQL não tem listener nativo tipo o NOTIFY/LISTEN do Postgres" e que trigger "não notifica processo externo, ela só executa SQL" ([09:09] Diego). Não há trigger nenhum na migration atual (`prisma/migrations/20260519182739_init/migration.sql`).
- **Ciclo de vida independente da API:** "Senão se a API reinicia, perde o worker." ([09:11] Diego).
- **Ordering:** a pergunta foi se PAID → PROCESSING → SHIPPED em sequência rápida chegam na ordem ([09:12] Larissa). Os clientes "nunca pediram garantia de ordering global" ([09:14] Marcos).

No código, a única entry-point é `src/server.ts` (função `bootstrap()`, que sobe o Express e trata SIGINT/SIGTERM com `prisma.$disconnect()`). O `package.json` só tem `dev`/`start` apontando para `server.ts`. O client do banco vem de `src/config/database.ts` (`createPrismaClient()` e o singleton `prisma`), configurado por `DATABASE_URL` em `src/config/env.ts`.

## Decisão

1. **Polling em loop a cada 2 segundos.** A cada ciclo o worker busca os eventos pendentes mais antigos, em batch pequeno, processa e marca ([09:08] Diego; [09:09] Diego). O tamanho do batch não foi definido.
2. **Processo separado da API**, com nova entry-point `src/worker.ts` (no molde de `src/server.ts`) e script `npm run worker` ([09:11] Larissa). Mesmo banco e mesma stack, "só não pode ser o mesmo processo" ([09:11] Diego).
3. **PrismaClient próprio no worker:** mesma `DATABASE_URL`, instância nova, porque "PrismaClient é por processo" ([09:30] Bruno).
4. **Um único worker (single-worker)**, processando em ordem de `created_at` da outbox ([09:12] Diego).
5. **Limitação conhecida, registrada como tal:** "Não é garantia de ordering global, só por order_id e enquanto for single-worker." ([09:13] Larissa).
6. A lógica de processamento fica dentro do módulo, em `src/modules/webhooks/webhook.worker.ts` **ou** `webhook.processor.ts` ([09:28] Bruno). O nome não foi escolhido.

## Alternativas Consideradas

1. ALT-1 — **Trigger de banco / notificação reativa (estilo NOTIFY/LISTEN).** Proposta por Bruno para ser "mais reativo" ([09:09] Bruno). Descartada: o MySQL não tem listener nativo, e avisar o worker exigiria "improvisar algo tipo escrever em arquivo ou bater num endpoint, fica esquisito. Polling de 2 segundos atende o requisito de \"abaixo de 10 segundos\" tranquilo." ([09:09] Diego).
2. ALT-2 — **Worker dentro do processo da API.** Descartada porque um restart da API derrubaria o worker ([09:11] Diego).
3. ALT-3 — **Múltiplos workers em paralelo desde já.** Descartada para esta fase porque "perde a garantia" de ordem ([09:12] Diego). Particionar por `order_id` ou usar lock pessimista ficou como "problema do futuro, não agora" ([09:13] Diego).
4. ALT-4 — **Reusar no worker o mesmo PrismaClient da API.** Levantada como pergunta ([09:29] Diego) e respondida por Bruno: client separado, porque é outro processo Node ([09:30] Bruno).

## Consequências

**Positivas**

- Atende ao requisito de < 10 s com folga na etapa de detecção ([09:09] Diego; [09:10] Marcos: "2 segundos serve, perfeito.").
- Nenhum mecanismo extra de notificação: polling só usa os índices de status e `created_at` da outbox (ADR-001).
- Reinício ou deploy da API não interrompe as entregas, e vice-versa.
- Ordem preservada por pedido enquanto houver um único worker.

**Negativas**

- **Latência de 2 s aceita explicitamente:** "A latência mínima vai ser 2 segundos no pior caso. Aceitamos." ([09:10] Larissa). Tecnicamente, o polling soma *até* ~2 s de detecção; a frase da reunião mistura "mínima" e "pior caso", e o requisito de negócio continua sendo < 10 s ([09:02] Marcos).
- **Ordering só por `order_id` e só com single-worker** ([09:13] Larissa). Escalar horizontalmente quebra essa garantia até que se implemente particionamento ou lock ([09:13] Diego).
- **Throughput limitado a um processo.** Com timeout HTTP de 10 s por chamada ([09:42] Diego), um único cliente lento atrasa todos os eventos atrás dele no mesmo worker, e a entrega pode passar de 10 s. Isso não foi discutido na reunião.
- Novo processo para operar (deploy, monitoramento, shutdown) e ainda não existe: `src/worker.ts` e o script `worker` em `package.json` precisam ser criados.
- Importar `src/config/env.ts` no worker herda a validação atual: `loadEnv()` exige `JWT_SECRET` e encerra o processo se faltar, mesmo que o worker não use JWT.
- Não foi definido o que acontece com eventos que ficam em "processando" se o worker cair no meio do ciclo.

**Trade-off:** simplicidade operacional (polling num único processo, sem infra nova) em troca de até ~2 s de latência de detecção, throughput de um só worker e ordering restrito a `order_id` com single-worker.

## Referências

- Transcrição: [09:02] Marcos; [09:08] Diego; [09:09] Bruno; [09:09] Diego; [09:10] Marcos; [09:10] Larissa; [09:11] Diego; [09:11] Larissa; [09:11] Bruno; [09:12] Larissa; [09:12] Diego; [09:13] Bruno; [09:13] Diego; [09:13] Larissa; [09:14] Marcos; [09:28] Bruno; [09:29] Diego; [09:30] Bruno; [09:42] Diego; [09:48] Larissa.
- Código:
  - `src/server.ts` — `bootstrap()`, tratamento de SIGINT/SIGTERM com `prisma.$disconnect()`.
  - `src/config/database.ts` — `createPrismaClient()`, `prisma`.
  - `src/config/env.ts` — `DATABASE_URL`, `JWT_SECRET`, `loadEnv()`.
  - `package.json` — `scripts` (`dev`, `start`; sem `worker`).
  - `prisma/migrations/20260519182739_init/migration.sql` — sem triggers.
