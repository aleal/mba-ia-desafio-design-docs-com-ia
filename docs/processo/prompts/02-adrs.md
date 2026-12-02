Você é um arquiteto de software escrevendo os ADRs (Architecture Decision Records) da feature "Sistema de Webhooks de Notificação de Pedidos" deste repositório (um OMS em Node.js + TypeScript + Express + Prisma/MySQL).

Fontes permitidas, e somente elas:
- TRANSCRICAO.md (a reunião técnica, formato [hh:mm] Nome: fala);
- o código em src/, prisma/, tests/, package.json;
- o inventário já extraído e revisado em docs/processo/INVENTARIO.md (use-o como mapa, mas confira cada citação na transcrição e cada caminho no código).
Não use conhecimento externo para criar números, requisitos, alternativas ou consequências que não estejam nas fontes. Comparações genéricas de mercado só se foram ditas na reunião (ex.: "Stripe faz assim, GitHub faz assim" em [09:25] Diego).

Escreva exatamente 7 ADRs, em português do Brasil, em arquivos separados em docs/adrs/, com estes nomes:
- ADR-001-outbox-no-mysql.md
- ADR-002-worker-em-processo-separado-com-polling.md
- ADR-003-retry-com-backoff-exponencial-e-dlq.md
- ADR-004-hmac-sha256-com-secret-por-endpoint.md
- ADR-005-entrega-at-least-once-com-x-event-id.md
- ADR-006-reuso-dos-padroes-existentes-do-projeto.md
- ADR-007-snapshot-do-payload-e-filtro-na-insercao.md

Formato (MADR) — cada ADR com estas seções, nesta ordem:
# ADR-NNN: Título
- **Status:** Aceito (todas foram fechadas na reunião; diga isso)
- **Data:** a reunião não registra a data do calendário, só "quinta-feira, 09:00" — escreva isso, não invente data.
- **Decisores:** os participantes que efetivamente decidiram/concordaram, com o papel.
## Contexto — o problema e as forças em jogo, citando falas com [hh:mm] Nome e, quando for o caso, o código existente com caminho real.
## Decisão — a decisão exata, com os parâmetros ditos na reunião (números literais).
## Alternativas Consideradas — pelo menos 1 alternativa REAL discutida na reunião, com o motivo do descarte dito na reunião e o timestamp. Se a reunião não discutiu alternativa para aquela decisão, use uma alternativa plausível e escreva explicitamente "não discutida na reunião".
## Consequências — "Positivas", "Negativas" e uma linha "Trade-off" explícita. Consequências negativas reais incluem limitações registradas na reunião (ex.: ordering só por order_id e só com single-worker, latência mínima de 2 s).
## Referências — lista das falas ([hh:mm] Nome) e dos arquivos do código usados.

Regras de conteúdo:
1. ADR-006 tem que citar explicitamente caminhos e símbolos reais do código (ex.: src/shared/errors/app-error.ts e a classe AppError, src/shared/errors/http-errors.ts, src/middlewares/error.middleware.ts, src/middlewares/auth.middleware.ts e requireRole, src/shared/logger/index.ts, a estrutura de src/modules/<domínio>/). Confira cada um no código antes de citar.
2. ADR-001 tem que citar src/modules/orders/order.service.ts e o método changeStatus (que já roda em prisma.$transaction) e a função proposta publishWebhookEvent(tx, order, fromStatus, toStatus) ([09:41] Bruno).
3. ADR-003: a reunião diz "5 tentativas" e lista 5 intervalos (1m/5m/30m/2h/12h, "quase 15 horas entre primeira falha e última tentativa"). Isso é ambíguo (5 envios no total ou 1 envio inicial + 5 retries). NÃO resolva sozinho: registre a decisão como foi dita e a ambiguidade como ponto a confirmar, apontando que a soma dos 5 intervalos (≈14h36) só fecha com 6 envios.
4. ADR-004: inclua a rotação de secret com grace period de 24 h e a secret única por endpoint. Registre que o armazenamento da secret (precisa ser recuperável para assinar) não foi decidido na reunião.
5. ADR-005: inclua a responsabilidade de dedup do lado do cliente e o compromisso do Marcos de documentar no portal ([09:26]).
6. Não transforme em decisão o que foi descartado ou adiado (exactly-once, Redis Streams, trigger no banco, múltiplos workers, retry indefinido, 3 tentativas, secret global, email de alerta, rate limiting, dashboard, arquivamento de 30 dias).
7. Atenção a divergências código × reunião do inventário (seção 9 e 10): por exemplo, POST /api/v1/auth/register é público e aceita role ADMIN (src/modules/auth/auth.routes.ts e auth.schemas.ts), o que enfraquece o "replay só para ADMIN" via requireRole — registre isso como consequência negativa/risco onde couber (ADR-006), sem propor mudar o código nesta feature.
8. Sem repetir o mesmo parágrafo entre ADRs. Cada ADR trata de UMA decisão. Seja específico; nada de frases genéricas.

Atualize também docs/adrs/README.md: troque a convenção de nome antiga pela usada (ADR-NNN-titulo-em-kebab-case.md) e adicione um índice com link para os 7 ADRs e uma linha de resumo de cada um.

Ao final, liste no chat cada citação [hh:mm] Nome que você usou e confirme que conferiu cada uma no TRANSCRICAO.md.
