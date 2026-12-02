# ADR-006: Reuso máximo dos padrões existentes do projeto no módulo de webhooks

- **Status:** Aceito — decisão fechada na reunião técnica ("Decisão: reuso máximo do que já existe. AppError, Pino, error middleware, padrão de módulos, padrão de schemas Zod, padrão de códigos de erro. Webhook fica como módulo igual aos outros.", [09:30] Larissa; "role ADMIN obrigatório no replay e a gente reaproveita o requireRole que já existe", [09:36] Larissa; reconfirmada no resumo de [09:48] Larissa).
- **Data:** a transcrição registra apenas "quinta-feira, 09:00"; a data do calendário não consta nas fontes.
- **Decisores:** Bruno (Engenheiro Pleno, Pedidos, propôs a estrutura e os padrões), Larissa (Tech Lead, fechou a decisão e o prefixo `WEBHOOK_`), Diego (Engenheiro Sênior, Plataforma, concordou com a estrutura), Sofia (Engenheira de Segurança, definiu ADMIN no replay e auditoria).

## Contexto

Bruno abriu o bloco de estrutura afirmando que "a gente tem um padrão claro na codebase" ([09:27] Bruno) e que a feature não deve trazer nada novo: "o logger, que é Pino, já tá no projeto inteiro. Não vamos botar nada novo." ([09:29] Bruno). Conferência no código:

- **Módulos por domínio:** `src/modules/<domínio>/` com `<x>.controller.ts`, `<x>.service.ts`, `<x>.repository.ts`, `<x>.routes.ts` e `<x>.schemas.ts`, como em `src/modules/orders/`, `src/modules/customers/` e `src/modules/products/`. A injeção de dependência é manual em `src/app.ts` (`buildControllers`), e as rotas são registradas em `src/routes/index.ts` (tipo `Controllers` e `buildApiRouter`), sob `/api/v1`.
- **Erros:** `src/shared/errors/app-error.ts` define a classe `AppError(message, statusCode, errorCode, details?)`. `src/shared/errors/http-errors.ts` define as subclasses (`NotFoundError`, `ConflictError`, `UnprocessableEntityError`, `ValidationError` etc.) e os erros de domínio `InsufficientStockError` (422, `INSUFFICIENT_STOCK`) e `InvalidStatusTransitionError` (409, `INVALID_STATUS_TRANSITION`) citados em [09:28] Bruno. Tudo é reexportado por `src/shared/errors/index.ts`.
- **Middleware de erro centralizado:** `src/middlewares/error.middleware.ts` (`errorMiddleware`) trata `AppError`, `ZodError` e `Prisma.PrismaClientKnownRequestError` (só `P2002` → 409 e `P2025` → 404; o resto vira 500).
- **Validação:** `src/middlewares/validate.middleware.ts` (`validate({ body, query, params })`) com schemas Zod em `*.schemas.ts`. Por exemplo, `src/modules/orders/order.schemas.ts` valida status com `z.nativeEnum(OrderStatus)`.
- **Logger:** `src/shared/logger/index.ts` (`createLogger()`, `logger`), Pino com `redact` e `base: { service: 'order-management-api', … }`.
- **Autenticação/autorização:** `src/middlewares/auth.middleware.ts` com `authenticate` (Bearer JWT → `req.user = { id, email, role }`) e `requireRole(...roles)`. Hoje, `requireRole('ADMIN')` só é usado em `src/modules/users/user.routes.ts`.

## Decisão

1. O webhook vira um módulo como os demais: **`src/modules/webhooks/`**, com controller, service, repository, routes e schemas ([09:27] Bruno; [09:28] Diego: "Faz."; [09:30] Larissa).
2. **Erros** derivam de `AppError` (direto ou via as subclasses de `src/shared/errors/http-errors.ts`), com **prefixo `WEBHOOK_`** em todos os códigos do módulo ([09:28] Bruno; [09:29] Larissa). Os exemplos citados foram `WEBHOOK_NOT_FOUND`, `WEBHOOK_INVALID_URL` e `WEBHOOK_SECRET_REQUIRED` ([09:28] Bruno).
3. **Respostas de erro HTTP** passam pelo `errorMiddleware` existente, sem alterá-lo ([09:29] Bruno).
4. **Validação** de entrada com schemas Zod via `validate`, incluindo a regra de URL `https` ([09:23] Sofia).
5. **Log** com o Pino de `src/shared/logger/index.ts`, sem biblioteca nova ([09:29] Bruno).
6. **Autorização:** o CRUD de configuração usa `authenticate` e aceita qualquer role autenticada, "por enquanto" ([09:36] Marcos; [09:37] Sofia). O replay da DLQ exige **role ADMIN via `requireRole('ADMIN')`** ([09:36] Sofia; [09:36] Larissa) e deve **logar quem fez o replay** para auditoria ([09:36] Sofia). `req.user.id` está disponível depois de `authenticate`.
7. `customer_id` **não vem do JWT**. Vem no body ou no path ([09:32] Larissa). A escolha entre os dois não foi feita.

## Alternativas Consideradas

1. ALT-1 — **Criar infraestrutura própria para o módulo** (hierarquia de erros, formato de resposta ou logger específicos de webhook). *Não discutida na reunião* como opção concreta. A frase "Não vamos botar nada novo" ([09:29] Bruno) afasta qualquer componente transversal novo sem comparar alternativas.
2. ALT-2 — **`customer_id` implícito do JWT.** Proposto por Marcos ([09:31] Marcos) e descartado porque "o JWT atual é do usuário operador, não do cliente" ([09:32] Bruno). Larissa: "Não vem do JWT." ([09:32] Larissa). Bate com o código: o `JwtPayload` de `auth.middleware.ts` só carrega `sub`, `email` e `role`.

## Consequências

**Positivas**

- Curva de aprendizado zero para quem já mexe em `orders`/`customers`. As respostas de erro do módulo saem no mesmo formato `{ error: { code, message, details? } }` do resto da API.
- Nenhuma dependência nova. A validação de status do filtro pode reusar `z.nativeEnum(OrderStatus)`, como faz `order.schemas.ts`.
- `requireRole` já existe e já é testado em produção na rota de usuários.

**Negativas / riscos**

- **O "replay só para ADMIN" é contornável pelo autorregistro.** `POST /api/v1/auth/register` é público (`src/modules/auth/auth.routes.ts` registra `/register` sem `authenticate`), e `registerSchema` em `src/modules/auth/auth.schemas.ts` aceita `role: z.enum(['ADMIN', 'OPERATOR'])`. Qualquer pessoa pode criar um usuário ADMIN e passar pelo `requireRole('ADMIN')` do replay. Isso **não foi levantado na reunião**. Fica registrado como risco para a revisão de segurança da Sofia; mudar o fluxo de registro **não faz parte desta feature**.
- **Não há vínculo usuário ↔ customer.** Marcos disse que "a gente tem usuários que representam o cliente" ([09:32] Marcos), mas `model User` em `prisma/schema.prisma` não tem `customerId` e `UserRole` só tem `ADMIN`/`OPERATOR`. Com o CRUD aberto a qualquer autenticado e `customer_id` vindo do request, qualquer usuário consegue ver e editar webhooks (e secrets) de qualquer customer. Sofia já sinalizou que "mais pra frente a gente pode endurecer" ([09:37] Sofia).
- **O `errorMiddleware` só cobre a API HTTP.** O worker (ADR-002) roda fora do Express, então "vai pegar nossos erros sem precisar mudar nada" ([09:29] Bruno) não vale para ele. O worker precisa do próprio tratamento e log de erro.
- **Logs do worker sairiam com `service: 'order-management-api'`**, porque o `base` de `createLogger()` em `src/shared/logger/index.ts` é fixo. Também não há redaction para campos de secret (ver ADR-004).
- **Auditoria do replay sem mecanismo definido:** o `requestLogger` (`src/middlewares/request-logger.middleware.ts`) já registra `userId`, método e path, mas "logar quem fez o replay" ([09:36] Sofia) não especificou se basta isso ou se precisa de uma trilha dedicada.
- O nome do arquivo de processamento (`webhook.worker.ts` ou `webhook.processor.ts`, [09:28] Bruno) ficou em aberto.

**Trade-off:** consistência e velocidade de entrega ao reusar tudo o que existe, em troca de herdar as lacunas atuais da base (registro público com role ADMIN, ausência de vínculo usuário ↔ customer, middleware de erro restrito ao HTTP).

## Referências

- Transcrição: [09:23] Sofia; [09:27] Bruno; [09:28] Diego; [09:28] Bruno; [09:29] Larissa; [09:29] Bruno; [09:30] Larissa; [09:31] Marcos; [09:32] Bruno; [09:32] Marcos; [09:32] Larissa; [09:36] Sofia; [09:36] Larissa; [09:36] Marcos; [09:37] Sofia; [09:48] Larissa.
- Código:
  - `src/modules/<domínio>/` — `src/modules/orders/`, `src/modules/customers/`, `src/modules/products/`, `src/modules/users/`, `src/modules/auth/`.
  - `src/app.ts` — `buildControllers`, `app.use('/api/v1', …)`.
  - `src/routes/index.ts` — `Controllers`, `buildApiRouter`.
  - `src/shared/errors/app-error.ts` — `AppError`.
  - `src/shared/errors/http-errors.ts` — `NotFoundError`, `ConflictError`, `UnprocessableEntityError`, `InsufficientStockError`, `InvalidStatusTransitionError`.
  - `src/shared/errors/index.ts` — reexportações.
  - `src/middlewares/error.middleware.ts` — `errorMiddleware`.
  - `src/middlewares/validate.middleware.ts` — `validate`.
  - `src/middlewares/auth.middleware.ts` — `authenticate`, `requireRole`, `AuthUser`, `JwtPayload`.
  - `src/middlewares/request-logger.middleware.ts` — `requestLogger`.
  - `src/shared/logger/index.ts` — `createLogger`, `logger`, `redactPaths`.
  - `src/modules/users/user.routes.ts` — uso atual de `requireRole('ADMIN')`.
  - `src/modules/auth/auth.routes.ts` — `POST /register` sem `authenticate`.
  - `src/modules/auth/auth.schemas.ts` — `registerSchema.role`.
  - `src/modules/orders/order.schemas.ts` — `z.nativeEnum(OrderStatus)`.
  - `prisma/schema.prisma` — `model User`, `enum UserRole`.
