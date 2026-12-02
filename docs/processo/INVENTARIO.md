# Inventário Factual — Sistema de Webhooks de Notificação de Pedidos

**Fontes (exclusivas):** `TRANSCRICAO.md` (reunião de quinta-feira, 09:00–09:53) e o código em `src/`, `prisma/`, `tests/`.
**Convenção:** cada item traz ID, resumo, citação literal curta e localização `[hh:mm] Falante`. Quando o item é **inferência minha** a partir das fontes (e não fala literal), ele aparece marcado como **(derivado)**.
**Participantes:** Larissa (Tech Lead), Marcos (PM), Bruno (Eng. Pleno, Pedidos), Diego (Eng. Sênior, Plataforma; entrou às 09:05), Sofia (Eng. de Segurança). Marcos e Sofia saíram às 09:50, **antes** das decisões D-17 e D-18.

---

## 1. DECISÕES FECHADAS

| ID | Decisão | Citação literal | Localização |
|---|---|---|---|
| D-01 | Webhook apenas **outbound** (plataforma → cliente) | "Só saindo da gente pra eles." / "Então é outbound webhook" | [09:02] Marcos; [09:03] Sofia |
| D-02 | Disparo **não** síncrono dentro do service de orders | "Síncrono não rola." / "Síncrono está fora de questão." / "Concordo." | [09:04] Bruno; [09:04] Larissa; [09:06] Diego |
| D-03 | **Padrão outbox no MySQL existente** (tabela tipo `webhook_outbox`), na mesma transação da mudança de status | "Tá decidido então: outbox em MySQL." | [09:06] Diego; [09:07] Diego; [09:08] Larissa; [09:48] Larissa (resumo) |
| D-04 | Worker lê a outbox por **polling a cada 2 s** | "Vamos registrar isso como uma decisão. Worker em polling, 2s." | [09:09] Diego; [09:10] Marcos; [09:10] Larissa |
| D-05 | Worker roda como **processo separado** da API (mesmo banco, mesma stack), entry-point `src/worker.ts` + script `npm run worker` | "o worker tem que rodar como processo separado" / "criar um src/worker.ts e um script \"npm run worker\"" / "Só não pode ser o mesmo processo." / "Anotado." | [09:11] Diego; [09:11] Larissa; [09:11] Bruno; [09:11] Diego; [09:12] Larissa |
| D-06 | **Single-worker**; ordering garantido apenas por `order_id` e enquanto houver um único worker — registrado como **limitação conhecida** | "Documentamos como limitação conhecida. Não é garantia de ordering global, só por order_id e enquanto for single-worker." | [09:12] Diego; [09:13] Larissa; [09:14] Marcos |
| D-07 | Retry com **backoff exponencial, 5 tentativas, 1m/5m/30m/2h/12h**; depois falha permanente → DLQ | "Decidido: 5 tentativas, backoff 1m/5m/30m/2h/12h." | [09:15] Diego; [09:16] Larissa; [09:17] Diego; [09:17] Larissa; [09:48] Larissa |
| D-08 | **DLQ em tabela separada** (`webhook_dead_letter`) com payload, motivo da falha e timestamp | "Eu fazia uma tabela webhook_dead_letter separada" / "depois DLQ persistida em tabela separada" | [09:18] Diego; [09:18] Bruno; [09:48] Larissa (só confirmada no resumo) |
| D-09 | **Replay manual de DLQ via endpoint admin** que recoloca o evento na outbox como pendente | "Manual via endpoint admin. [...] Recoloca na outbox como pendente." / "Endpoint admin pra replay manual de DLQ." | [09:18] Diego; [09:19] Larissa; [09:35] Diego |
| D-10 | **HMAC-SHA256 sobre o corpo do request, secret por endpoint, rotação com grace period de 24 h** | "Decidido: HMAC-SHA256 sobre o corpo do request, secret por endpoint, suporte a rotação com grace period de 24h." | [09:20] Sofia; [09:21] Sofia; [09:22] Sofia; [09:48] Larissa |
| D-11 | **Entrega at-least-once**; dedup do lado do cliente via `X-Event-Id` (UUID) | "At-least-once com X-Event-Id pra dedup do lado do cliente. Decisão." | [09:24] Diego; [09:25] Diego; [09:26] Larissa |
| D-12 | **Reuso máximo dos padrões existentes**: AppError, Pino, error middleware, módulo em `src/modules/webhooks`, schemas Zod, códigos de erro | "Decisão: reuso máximo do que já existe." | [09:27] Bruno; [09:29] Bruno; [09:30] Larissa; [09:48] Larissa |
| D-13 | **Prefixo `WEBHOOK_`** em todos os códigos de erro do módulo | "Prefixo WEBHOOK_ pra tudo do módulo." | [09:28] Bruno; [09:29] Larissa |
| D-14 | Worker usa **PrismaClient próprio** (mesma `DATABASE_URL`, instância nova por processo) | "Separado. PrismaClient é por processo." | [09:29] Diego; [09:30] Bruno |
| D-15 | **Replay de DLQ exige role ADMIN**, reaproveitando `requireRole` | "Decidido, role ADMIN obrigatório no replay e a gente reaproveita o requireRole que já existe." | [09:35] Larissa; [09:36] Sofia; [09:36] Larissa |
| D-16 | **CRUD de configuração**: qualquer role autenticada (por enquanto) | "Por enquanto sim. Mais pra frente a gente pode endurecer." / "Endpoints CRUD de configuração autenticados normal" | [09:36] Marcos; [09:37] Sofia; [09:48] Larissa |
| D-17 | **IDs da outbox em UUID** (padrão do projeto) | "UUID, segue o padrão do resto do projeto. Tudo é uuid." | [09:51] Diego; [09:51] Larissa (pós-reunião, sem Marcos/Sofia) |
| D-18 | **Payload renderizado (snapshot) na inserção** na outbox, não no envio | "Eu prefiro renderizado já, na hora da inserção." / "Beleza, snapshot. Decidido." | [09:51] Bruno; [09:52] Larissa; [09:52] Diego; [09:52] Bruno (pós-reunião) |
| D-19 | **Filtro de eventos aplicado na inserção** da outbox (se nenhum webhook do customer quer aquele status, não insere) | "Na inserção. Se nenhum webhook do customer quer aquele status, nem insere." / "Concordo." | [09:34] Diego; [09:34] Bruno; [09:34] Diego (sem confirmação explícita da Larissa) |
| D-20 | **Inserção na outbox dentro da transação de `changeStatus`**; se falhar, rollback da mudança de status | "Se a outbox falhar de inserir, rollback. Não pode ter caso de status mudar e evento não sair." / "Essencial." | [09:40] Bruno; [09:41] Diego; [09:48] Larissa ("transação atômica com mudança de status") |
| D-21 | Integração via **função `publishWebhookEvent(tx, order, fromStatus, toStatus)`** recebendo o tx client, sem injetar repository no OrderService | "Vou propor uma função publishWebhookEvent(tx, order, fromStatus, toStatus)" / "Boa, função pura recebendo o tx." | [09:41] Bruno; [09:41] Diego |
| D-22 | **Timeout HTTP do worker: 10 s** — sem resposta = falha, vai pra retry | "10 segundos. Cliente lento que não responde em 10s a gente trata como falha e marca pra retry." / "Bom." | [09:42] Sofia; [09:42] Diego; [09:42] Sofia |
| D-23 | **Limite de payload 64 KB; erro (não trunca) se ultrapassar** | "64KB de limite, erro caso ultrapasse. Anotado, mas não vejo como decisão arquitetural separada, é só requisito não funcional." | [09:23] Sofia; [09:24] Diego; [09:24] Larissa |
| D-24 | **URL obrigatoriamente HTTPS**, validada no schema Zod | "URL do webhook tem que ser https. Se o cliente cadastrar http, recusamos com erro de validação." | [09:23] Sofia |
| D-25 | Email de alerta **fora desta fase**; dashboard **fora de escopo**; rate limiting **observar** (ver seção 5) | "Email como fallback fica pra próxima fase. Rate limiting de saída a gente observa. Dashboard visual fora de escopo." | [09:37] Larissa; [09:39] Larissa; [09:40] Larissa; [09:48] Larissa |
| D-26 | **Prazo: três sprints, incluindo a revisão de segurança da Sofia no fim** | "Combinado. Três sprints com a revisão da Sofia incluída no fim." | [09:46] Larissa; [09:47] Larissa; [09:48] Larissa |
| D-27 | `customer_id` **não vem do JWT** (vem no body ou no path) | "Então é endpoint autenticado normal, e o customer_id é passado no body ou no path. Não vem do JWT." | [09:32] Larissa (ver Q-02: body vs path não escolhido) |

---

## 2. REQUISITOS FUNCIONAIS

| ID | Requisito | Citação literal | Localização |
|---|---|---|---|
| RF-01 | Notificar o cliente quando o **status de um pedido muda** | "querem ser notificados em tempo real quando o status dos pedidos deles muda" | [09:00] Marcos |
| RF-02 | **Cadastrar webhook** via `POST`, campos: `url`, lista de status desejados; `customer_id` (body ou path) | "O cliente precisa cadastrar webhook. Endpoint POST. Campos: url, [...] Lista de status que ele quer receber." | [09:31] Marcos; [09:32] Larissa |
| RF-03 | **Secret gerada pela plataforma e devolvida na criação** | "secret é gerada pela gente e devolvida na criação" | [09:31] Marcos (ver Q-07) |
| RF-04 | Configuração armazena **url + secret + customer_id + estado ativo** | "a tabela de configuração de webhook armazena url + secret + customer_id + estado ativo?" / "Sim." | [09:21] Bruno; [09:21] Sofia |
| RF-05 | **Editar webhook** (`PATCH`) | "PATCH pra editar" | [09:33] Bruno |
| RF-06 | **Remover webhook** (`DELETE`) | "DELETE pra remover" | [09:33] Bruno |
| RF-07 | **Listar webhooks de um customer** (`GET`) | "GET pra listar os webhooks de um customer" | [09:33] Bruno |
| RF-08 | **Filtro de eventos por endpoint**: lista de status que o webhook quer ouvir (ex.: SHIPPED, DELIVERED) | "Filtro de eventos é uma lista dos status que o webhook quer ouvir. Tipo \"só quero saber quando vira SHIPPED e DELIVERED\"" | [09:33] Bruno; [09:33] Marcos |
| RF-09 | **Histórico de entregas** `GET /webhooks/:id/deliveries`: últimos 100, sucesso/falha, payload, response, tempo de resposta | "esses são os últimos 100 webhooks que vocês mandaram pra mim, sucesso/falha, payload, response, tempo de resposta\". GET /webhooks/:id/deliveries." | [09:34] Marcos; [09:35] Larissa |
| RF-10 | **Replay de DLQ** `POST /admin/webhooks/dead-letter/:id/replay` → recoloca na outbox como pendente | "POST /admin/webhooks/dead-letter/:id/replay. Recoloca na outbox como pendente." | [09:18] Diego; [09:35] Diego |
| RF-11 | Replay deve **registrar quem fez** (auditoria) | "o endpoint de admin tem que logar quem fez o replay, pra auditoria." | [09:36] Sofia |
| RF-12 | **Rotação de secret via API**: cliente pede nova secret; antiga válida por 24 h em paralelo | "Endpoint pro cliente conseguir pedir nova secret pela API. Quando ele rotaciona, a antiga fica válida por 24 horas em paralelo" | [09:21] Sofia |
| RF-13 | Worker **lê pendentes mais antigos em batch pequeno, processa, marca como entregue** | "Worker lê só os pendentes em batch pequeno, processa, marca como entregue." / "busca os eventos pendentes mais antigos, processa, marca." | [09:08] Diego; [09:09] Diego |
| RF-14 | Após esgotar tentativas, **mover para DLQ** | "depois de um teto de tentativas considera falha permanente e move pra DLQ." | [09:15] Diego |
| RF-15 | Gravar evento na outbox na **mesma transação** de `orders` + `order_status_history` (+ estoque) | "dentro da mesma transação SQL que atualiza orders e order_status_history, a gente também insere uma linha numa tabela tipo webhook_outbox" | [09:06] Diego; [09:40] Bruno |
| RF-16 | Enviar **headers** `X-Event-Id`, `X-Signature`, `X-Timestamp`, `X-Webhook-Id`, `Content-Type: application/json` | "X-Event-Id com o UUID, X-Signature com o HMAC, X-Timestamp com o timestamp do envio [...] Content-Type application/json" / "Adiciona um X-Webhook-Id também" | [09:44] Diego; [09:44] Sofia; [09:45] Diego |
| RF-17 | Recusar cadastro com URL `http` (erro de validação) | "Se o cliente cadastrar http, recusamos com erro de validação." | [09:23] Sofia |
| RF-18 | Recusar (erro) evento acima de 64 KB | "64KB de limite, erro caso ultrapasse." | [09:24] Larissa |

---

## 3. REQUISITOS NÃO FUNCIONAIS / RESTRIÇÕES

| ID | Requisito | Citação literal | Localização |
|---|---|---|---|
| RNF-01 | **Latência < 10 s** ("tempo real" para o cliente) | "qualquer coisa abaixo de 10 segundos já é \"tempo real\"" | [09:02] Marcos |
| RNF-02 | Polling de 2 s → latência de 2 s "no pior caso" aceita (ver Q-05) | "A latência mínima vai ser 2 segundos no pior caso. Aceitamos." | [09:10] Larissa |
| RNF-03 | Mudança de status **não pode ser bloqueada** por cliente lento/fora do ar | "qualquer cliente lento vai travar mudança de status pra outros pedidos" / "dá rollback na mudança de status? Não dá." | [09:04] Bruno; [09:04] Bruno |
| RNF-04 | **Atomicidade** status ↔ evento: sem inconsistência | "Garante que se a transação principal commitou, o evento foi registrado, e se ela deu rollback, o evento some junto." | [09:06] Diego; [09:41] Diego |
| RNF-05 | **Sem infra nova** (time pequeno; nada de Redis) | "a gente é um time pequeno. Subir Redis Cluster pra isso é overengineering." | [09:07] Larissa; [09:07] Diego |
| RNF-06 | Índices da outbox em **status** (pendente, processando, falhou, entregue) e **created_at** | "A tabela tem índice no campo de status (pendente, processando, falhou, entregue) e em created_at." | [09:08] Diego |
| RNF-07 | Resiliência: worker isolado sobrevive a restart da API | "Senão se a API reinicia, perde o worker." | [09:11] Diego |
| RNF-08 | Janela de retry ≈ 15 h (cobre indisponibilidades longas, ex.: 2 h de manutenção) | "Total de quase 15 horas entre primeira falha e última tentativa." / "indisponibilidade de duas horas em manutenção planejada." | [09:16] Diego; [09:17] Diego; [09:17] Marcos |
| RNF-09 | **Autenticidade e integridade** do payload (cliente valida origem e não adulteração) | "O cliente tem que conseguir validar que a requisição veio realmente da gente, e que ninguém adulterou o payload no meio." | [09:19] Sofia |
| RNF-10 | **HMAC-SHA256**, secret **única por endpoint** (não global) | "cada endpoint de webhook do cliente tem que ter uma secret única. [...] Senão se vaza uma, vaza tudo." | [09:20] Sofia; [09:21] Sofia |
| RNF-11 | **Grace period de 24 h** na rotação | "a antiga fica válida por 24 horas em paralelo" | [09:21] Sofia |
| RNF-12 | **TLS obrigatório** (https) | "TLS obrigatório. URL do webhook tem que ser https." | [09:23] Sofia |
| RNF-13 | **Teto de payload 64 KB** | "Acho que 64KB já é um teto generoso." | [09:24] Diego; [09:24] Larissa |
| RNF-14 | **Timeout HTTP 10 s** por chamada | "10 segundos." | [09:42] Diego |
| RNF-15 | **At-least-once** (duplicatas possíveis) | "a gente vai garantir at-least-once. Pode acontecer de o cliente receber o mesmo evento duas vezes." | [09:24] Diego |
| RNF-16 | **Ordering** só por `order_id` e só com single-worker | "não é garantia de ordering global, só por order_id e enquanto for single-worker." | [09:13] Larissa |
| RNF-17 | **Autorização**: replay = ADMIN; CRUD = qualquer autenticado | "Tem que ser ADMIN sim. Mexer em fila de entrega de notificação não é coisa de operador." | [09:36] Sofia; [09:37] Sofia |
| RNF-18 | **Auditoria** de replay | "tem que logar quem fez o replay, pra auditoria." | [09:36] Sofia |
| RNF-19 | **Revisão de segurança** (HMAC e geração de secret) com ≥ 2 dias úteis antes do deploy | "Reservem pelo menos dois dias úteis pra eu revisar o código de segurança antes do deploy." | [09:46] Sofia; [09:49] Sofia |
| RNF-20 | Mesma stack: mesmo banco, mesma `DATABASE_URL`, Prisma, Pino (nada novo) | "Sim, mesmo banco, mesma stack." / "Não vamos botar nada novo." | [09:11] Diego; [09:29] Bruno; [09:30] Bruno |

---

## 4. ALTERNATIVAS DESCARTADAS

| ID | Alternativa | Motivo do descarte (dito na reunião) | Localização |
|---|---|---|---|
| ALT-01 | **Disparo síncrono** dentro do `changeStatus` | Transação já pesada; cliente lento trava mudanças de status de outros pedidos; não dá pra dar rollback se cliente estiver fora | [09:04] Bruno; [09:04] Larissa; [09:06] Diego |
| ALT-02 | **Redis Streams / Redis Cluster** (fila externa) | "a gente acabaria precisando subir mais infra" / "a gente é um time pequeno. [...] é overengineering" | [09:07] Larissa; [09:07] Diego |
| ALT-03 | **Trigger de banco / notificação reativa** (tipo NOTIFY/LISTEN) | "MySQL não tem listener nativo tipo o NOTIFY/LISTEN do Postgres. Trigger [...] não notifica processo externo [...] fica esquisito. Polling de 2 segundos atende" | [09:09] Bruno; [09:09] Diego |
| ALT-04 | **Worker dentro do processo da API** | "Senão se a API reinicia, perde o worker." | [09:11] Diego |
| ALT-05 | **Múltiplos workers em paralelo** (agora) | Perde garantia de ordering; "isso é problema do futuro, não agora." | [09:12] Diego; [09:13] Diego |
| ALT-06 | **Retry indefinido** com backoff | "traz o problema de evento ficar pendurado pra sempre se o cliente sumiu" | [09:15] Diego |
| ALT-07 | **3 tentativas** | "3 é pouco. [...] retentaria três vezes em 30 minutos e mataria. Já tinha cliente [...] com indisponibilidade de duas horas" | [09:16] Bruno (propôs); [09:16] Diego |
| ALT-08 | **DLQ como status "failed" na própria outbox** | "Mais limpa a leitura da outbox principal, e fica como evidence pra debug e reprocessamento." | [09:17] Larissa (opção); [09:18] Diego |
| ALT-09 | **Secret global** da plataforma | "Senão se vaza uma, vaza tudo." | [09:21] Sofia |
| ALT-10 | **Truncar** payload grande | "Eu sou a favor de erra. Se chegou nesse tamanho, tem algo errado." | [09:23] Sofia |
| ALT-11 | **Exactly-once** | "exigiria coordenação dos dois lados e fica muito mais complexo." | [09:25] Diego |
| ALT-12 | **`customer_id` implícito do JWT** | "o JWT atual é do usuário operador, não do cliente." → "Não vem do JWT." | [09:31] Marcos (propôs); [09:32] Bruno; [09:32] Larissa |
| ALT-13 | **Filtrar eventos na hora do envio** | "Na inserção. [...] Economiza linha na tabela." | [09:34] Diego (pergunta); [09:34] Bruno |
| ALT-14 | **Injetar repository de webhook inteiro no OrderService** | "função pura recebendo o tx. Não precisa injetar repository inteiro." | [09:41] Bruno; [09:41] Diego |
| ALT-15 | **Reusar o mesmo PrismaClient** da API no worker | "PrismaClient é por processo." | [09:29] Diego; [09:30] Bruno |
| ALT-16 | **ID auto incremental** na outbox | "UUID, segue o padrão do resto do projeto." | [09:51] Diego; [09:51] Larissa |
| ALT-17 | **Guardar só `order_id` e renderizar no envio** | "Se o pedido mudar depois, o evento ainda reflete o estado de quando o status mudou. Senão tem caso esquisito." | [09:51] Bruno; [09:52] Larissa |
| ALT-18 | **Incluir `items` no payload** | "Não manda items pra não inflar. Se o cliente quiser detalhes, ele bate no GET /orders/:id depois." | [09:43] Diego |
| ALT-19 | **Chamar de "fila"** (em vez de outbox) — terminológico | "eu nem chamaria de \"fila\" — o que a gente quer aqui é um padrão outbox." | [09:06] Diego |

---

## 5. ADIADO / FORA DE ESCOPO

| ID | Item | Status | Citação literal | Localização |
|---|---|---|---|---|
| OUT-01 | **Webhooks inbound** (cliente → plataforma) | Excluído | "Só saindo da gente pra eles. Eles querem receber, não mandar." | [09:02] Marcos |
| OUT-02 | **Arquivamento** de linhas entregues (~30 dias) | Fora do escopo desta feature | "Linhas entregues a gente arquiva depois de 30 dias ou assim, fora do escopo dessa feature." | [09:08] Diego |
| OUT-03 | **Escalar para múltiplos workers** (particionar por `order_id` ou lock pessimista) | Futuro | "Aí dá pra particionar por order_id, ou usar lock pessimista. Mas isso é problema do futuro" | [09:13] Diego |
| OUT-04 | **Ordering global** | Não garantido; clientes não pediram | "Os clientes nunca pediram garantia de ordering global" | [09:13] Larissa; [09:14] Marcos |
| OUT-05 | **Email de alerta** ao cliente quando webhook falha repetidamente | Próxima fase | "Não. Email tá fora de escopo dessa fase. Talvez próxima fase, depois que a gente medir o impacto." / "anotado como \"futuro\"." | [09:37] Marcos; [09:37] Larissa; [09:38] Marcos |
| OUT-06 | **Rate limiting de envio** ao cliente | Fora do escopo; "observar e decidir depois" (também é ponto em aberto, ver Q-12) | "Eu acho que não. A gente observa e implementa se virar problema." / "Fica como \"observar e decidir depois\"." | [09:38] Diego; [09:39] Diego; [09:39] Larissa |
| OUT-07 | **Dashboard visual** para o cliente | Fora de escopo; projeto separado do time de frontend | "Não, agora não. Só endpoints. Painel é projeto separado do time de frontend." | [09:39] Marcos; [09:40] Larissa |
| OUT-08 | **Endurecer permissões do CRUD** | "Mais pra frente" | "Por enquanto sim. Mais pra frente a gente pode endurecer." | [09:37] Sofia |
| OUT-09 | Payload com **detalhes/itens** do pedido | Excluído; cliente consulta `GET /orders/:id` | "Não manda items pra não inflar." | [09:43] Diego |
| OUT-10 | **Detecção de replay attack** pelo cliente | Opcional, a cargo do cliente ("se quiser") | "X-Timestamp com o timestamp do envio (pra cliente conseguir detectar replay attack se quiser)" | [09:44] Diego |

---

## 6. QUESTÕES EM ABERTO / AMBIGUIDADES

| ID | Questão | Por que está aberta / onde não fecha | Localização |
|---|---|---|---|
| Q-01 | **"5 tentativas" vs 5 intervalos de backoff** | São 5 intervalos (1m/5m/30m/2h/12h). Se cada intervalo precede um *retry*, são 1 tentativa inicial + 5 retries = **6 envios**. O resumo diz "total 5 tentativas". Ou a tentativa inicial conta e o último intervalo (12h) não é usado, ou são 6. "Total de quase 15 horas" (1+5+30+120+720 min = 14h36) só fecha se os 5 intervalos forem todos usados → 6 envios. | [09:15] Diego; [09:17] Diego; [09:17] Larissa; [09:48] Larissa ("total 5 tentativas") |
| Q-02 | **`customer_id` no body ou no path?** | Larissa ofereceu duas opções e não escolheu. Também não se definiu o prefixo de rota (`/webhooks` vs `/customers/:id/webhooks`). | [09:32] Larissa ("passado no body ou no path") |
| Q-03 | **Afirmação de Marcos corrigida**: `customer_id` "implícito do JWT" | Marcos afirmou; Bruno corrigiu (JWT é do operador); Larissa decidiu que não vem do JWT. | [09:31] Marcos → [09:32] Bruno → [09:32] Larissa |
| Q-04 | **"Usuários que representam o cliente"** | Marcos diz que existem; o código **não** tem vínculo User↔Customer (ver G-DIV-01). Não foi decidido como um usuário fica restrito ao próprio customer. Com D-16 (qualquer autenticado) + `customer_id` vindo do request, **qualquer usuário pode ver/editar webhooks (e secrets) de qualquer customer**. | [09:32] Marcos; [09:37] Sofia |
| Q-05 | **"Latência mínima de 2 s no pior caso"** é contraditório | Polling a cada 2 s gera atraso de *até* ~2 s (máximo, não mínimo) só na detecção. Somando timeout de 10 s (D-22) e worker single-thread processando em batch, a entrega real pode passar de 10 s (RNF-01). Não foi discutido. | [09:10] Larissa; [09:42] Diego; [09:02] Marcos |
| Q-06 | **Janela de retry: "12 ou 24 horas" vs "quase 15 horas"** | Diego primeiro diz que 5 tentativas cobrem "até 12 ou 24 horas"; depois a progressão dá ~14h36. O valor final é o da progressão. | [09:15] Diego; [09:17] Diego |
| Q-07 | **Quem gera a secret?** | Marcos: "secret é gerada pela gente e devolvida na criação". Bruno propõe código `WEBHOOK_SECRET_REQUIRED`, que sugere secret fornecida pelo cliente. Sofia quer revisar "geração de secret" (consistente com gerar no servidor). | [09:31] Marcos; [09:28] Bruno; [09:46] Sofia |
| Q-08 | **Como funciona o grace period de 24 h em webhook outbound?** | Quem valida a assinatura é o cliente. Não se definiu se durante as 24 h a plataforma assina com as duas secrets (dois headers/assinaturas?) ou com qual delas. "Antiga fica válida" não tem semântica clara do nosso lado. Endpoint de rotação também não teve rota nomeada. | [09:21] Sofia; [09:22] Sofia |
| Q-09 | **Armazenamento da secret** | Ela precisa ser recuperável para assinar (não dá para guardar só hash). Plaintext vs criptografada não foi discutido. Diego citou vazamento de secret em log, mas nada sobre redaction nos nossos logs (ver G-DIV-08). Também não foi definido se `GET`/listagem devolve a secret. | [09:21] Bruno; [09:22] Diego; [09:31] Marcos |
| Q-10 | **Uma linha de outbox por evento ou por (evento × webhook)?** | Customer pode ter vários webhooks (o `X-Webhook-Id` existe por isso), cada um com secret e filtro próprios. `X-Event-Id` é "único por evento". Não se definiu se o fan-out vira N linhas e se o `event_id` é compartilhado entre webhooks. Também não se definiu como DLQ/replay/deliveries se relacionam com o webhook. | [09:25] Diego; [09:34] Bruno; [09:44] Sofia |
| Q-11 | **Ordering × retry** | Com backoff, se o evento PAID falha e o PROCESSING do mesmo pedido entra depois, o worker (lendo "pendentes mais antigos") pode entregar PROCESSING antes do retry de PAID. A garantia "por order_id com single-worker" não considera retry nem replay de DLQ. Não discutido. | [09:12] Diego; [09:13] Larissa; [09:15] Diego |
| Q-12 | **Rate limiting** | Registrado explicitamente como "ponto em aberto" / "observar e decidir depois". Sem métrica ou gatilho definidos. | [09:38] Diego; [09:39] Diego; [09:39] Larissa |
| Q-13 | **Estados da outbox × DLQ** | Outbox tem status "falhou", mas falha permanente vai para tabela separada. Não se definiu se "falhou" é falha temporária aguardando retry ou se a linha é removida/mantida ao ir pra DLQ. Também não há campo de agendamento do próximo retry (ex.: próxima tentativa / contador); só índices em status e created_at foram citados. | [09:08] Diego; [09:15] Diego; [09:18] Diego |
| Q-14 | **Recuperação de eventos presos em "processando"** | Se o worker cair no meio, nada foi dito sobre lease/timeout para voltar a pendente. | [09:08] Diego (estados) — lacuna |
| Q-15 | **Worker single-thread + timeout de 10 s** | O mesmo problema que motivou descartar o modo síncrono (cliente lento trava os outros, [09:04] Bruno) reaparece *dentro* do worker: um cliente que estoura 10 s atrasa a fila inteira. Não discutido. | [09:04] Bruno; [09:12] Diego; [09:42] Diego |
| Q-16 | **Em que momento o limite de 64 KB é verificado?** | Com snapshot na inserção (D-18) dentro da transação (D-20), lançar erro de tamanho em `publishWebhookEvent` **faria rollback da mudança de status**. Se o erro for no envio, o evento vai pra DLQ ou é descartado? Não definido. | [09:23] Sofia; [09:24] Larissa; [09:40] Bruno; [09:52] Larissa |
| Q-17 | **Critério de sucesso da entrega** | Só se definiu que timeout = falha. Nada sobre quais códigos HTTP contam como sucesso (2xx?), redirects, 4xx vs 5xx (retentar 4xx?). | [09:42] Diego |
| Q-18 | **O que exatamente é assinado e em que formato?** | "HMAC-SHA256 sobre o corpo do request" (Sofia) vs "sobre payload" (resumo). `X-Timestamp` (envio) não entra na assinatura, então é falsificável e a detecção de replay fica frágil. Encoding da assinatura (hex/base64, prefixo) não definido. | [09:22] Sofia; [09:44] Diego; [09:48] Larissa |
| Q-19 | **Evento de criação do pedido** | O filtro é por "status" e o evento é `order.status_changed`. A criação (`OrderService.create`) grava history `null → PENDING` **fora** de `changeStatus`. Um webhook que filtra `PENDING` recebe evento na criação? Só `changeStatus` foi citado como ponto de integração. | [09:40] Bruno; [09:33] Marcos |
| Q-20 | **Histórico de deliveries: onde fica e quanto guarda?** | "Últimos 100" e campos (payload, response, tempo de resposta), mas nenhuma tabela foi nomeada (outbox? DLQ? `webhook_deliveries`?). Não se definiu se guarda uma linha por tentativa, nem paginação, nem o tamanho máximo de response armazenado. | [09:34] Marcos |
| Q-21 | **Auditoria do replay: log Pino ou tabela?** | "logar quem fez o replay" não especifica mecanismo nem retenção. | [09:36] Sofia |
| Q-22 | **Nome do arquivo de processamento** | `webhook.worker.ts` **ou** `webhook.processor.ts`: duas opções, nenhuma escolhida. | [09:28] Bruno |
| Q-23 | **Prazo: "fim do trimestre" vs "fim de novembro" vs "três sprints"** | O prazo citado mudou entre falas. A duração da sprint e a data da reunião ("quinta-feira", sem data) não foram informadas, então não dá para verificar se três sprints cabem. | [09:00] Marcos; [09:45] Marcos; [09:47] Larissa |
| Q-24 | **Soma da estimativa não fecha exatamente** | 1 (outbox/DLQ) + 1 (worker/retry) + 0,5 (CRUD/deliveries) + 0,5 (integração/e2e) = 3 sprints, **mais** "HMAC, schemas, validações, mais um pouco", **mais** ≥ 2 dias úteis de revisão. Mesmo assim fechou em "três sprints incluindo revisão". | [09:46] Larissa; [09:46] Sofia; [09:47] Larissa |
| Q-25 | **"Estamos a uma hora de reunião" às 09:27** | Só tinham passado 27 min (a reunião toda durou ~53–55 min). Inconsistência de fala; sem impacto técnico. | [09:27] Larissa |
| Q-26 | **Decisões tomadas sem Marcos/Sofia** | UUID (D-17) e snapshot (D-18) foram decididos depois que Marcos e Sofia saíram. Snapshot afeta segurança/payload (o que é assinado e quando). | [09:50]–[09:52] |
| Q-27 | **"Estado ativo"** | O campo existe (RF-04), mas não se definiu quem desativa, se há desativação automática após falhas, nem se o filtro ignora webhooks inativos. | [09:21] Bruno |
| Q-28 | **Validação da lista de status** | Não se disse se a lista é obrigatória, se pode ser vazia, se vazia significa "todos" nem se deve ser validada contra o enum `OrderStatus`. | [09:33] Marcos |
| Q-29 | **DLQ não foi confirmada explicitamente na hora** | Larissa perguntou "tabela separada ou failed na outbox?"; Diego e Bruno opinaram e a Larissa seguiu sem dizer "decidido". A confirmação só aparece no resumo. | [09:17] Larissa; [09:18] Diego/Bruno; [09:48] Larissa |

---

## 7. DETALHES TÉCNICOS SECUNDÁRIOS

| ID | Detalhe | Citação literal | Localização |
|---|---|---|---|
| DT-01 | Nome da tabela de outbox: `webhook_outbox` ("tipo") | "uma tabela tipo webhook_outbox com o evento" | [09:06] Diego |
| DT-02 | Estados da outbox: pendente, processando, falhou, entregue | "(pendente, processando, falhou, entregue)" | [09:08] Diego |
| DT-03 | Tabela DLQ `webhook_dead_letter`: payload, motivo da falha, timestamp | "com a payload, motivo da falha e timestamp" | [09:18] Diego |
| DT-04 | Payload JSON: `event_id`, `event_type` (`"order.status_changed"`), `timestamp` ISO 8601, `order_id`, `order_number`, `from_status`, `to_status`, `customer_id`, campos básicos (ex.: `total_cents`); sem `items` | "JSON com event_id, event_type tipo \"order.status_changed\", timestamp ISO 8601, order_id, order_number, from_status, to_status, customer_id, e os campos básicos da order tipo total_cents." | [09:43] Diego; [09:44] Bruno |
| DT-05 | `X-Event-Id`: UUID gerado quando o evento entra na outbox, único por evento | "um UUID gerado quando o evento entra na outbox. É único por evento." | [09:25] Diego |
| DT-06 | `X-Signature`: HMAC | "X-Signature com o HMAC" | [09:20] Sofia; [09:44] Diego |
| DT-07 | `X-Timestamp`: timestamp **do envio** (não do evento) | "X-Timestamp com o timestamp do envio" | [09:44] Diego |
| DT-08 | `X-Webhook-Id`: id do endpoint cadastrado | "com o id do endpoint webhook, pra cliente que tem vários" | [09:44] Sofia; [09:45] Diego |
| DT-09 | `Content-Type: application/json` | "Content-Type application/json" | [09:44] Diego |
| DT-10 | IDs UUID | "Tudo é uuid." | [09:51] Larissa |
| DT-11 | Snapshot do payload na inserção | "snapshot na inserção." | [09:52] Diego |
| DT-12 | Estrutura de módulo: `src/modules/webhooks` com controller, service, repository, routes, schemas | "Vou propor uma pasta src/modules/webhooks com toda a estrutura." | [09:27] Bruno |
| DT-13 | Entry-point `src/worker.ts`; script `npm run worker` | "criar um src/worker.ts e um script \"npm run worker\"" | [09:11] Larissa; [09:28] Bruno |
| DT-14 | Exemplos de códigos de erro: `WEBHOOK_NOT_FOUND`, `WEBHOOK_INVALID_URL`, `WEBHOOK_SECRET_REQUIRED` ("etc.") | "Códigos tipo WEBHOOK_NOT_FOUND, WEBHOOK_INVALID_URL, WEBHOOK_SECRET_REQUIRED, etc." | [09:28] Bruno |
| DT-15 | Assinatura `publishWebhookEvent(tx, order, fromStatus, toStatus)` | (literal) | [09:41] Bruno |
| DT-16 | Validação https no schema Zod | "é só uma validação no schema Zod." | [09:23] Sofia |
| DT-17 | Processamento ordenado por `created_at` da outbox | "ele processa em ordem de created_at do outbox." | [09:12] Diego |
| DT-18 | Batch pequeno por ciclo (tamanho não definido) | "em batch pequeno" | [09:08] Diego |
| DT-19 | Futuro: particionar por `order_id` ou lock pessimista | (ver OUT-03) | [09:13] Diego |
| DT-20 | Dedup no cliente via `event_id`; documentar no portal do desenvolvedor | "Eu posso documentar isso bem destacado no portal de desenvolvedor" | [09:25] Diego; [09:26] Marcos |

---

## 8. CONTEXTO DE NEGÓCIO / PRAZO / ESTIMATIVA

| ID | Item | Citação literal | Localização |
|---|---|---|---|
| NEG-01 | Pedido formal de **3 clientes B2B: Atlas Comercial, MaxDistribuição, Nova Cargo** | "um pedido formal de três clientes B2B: Atlas Comercial, MaxDistribuição e Nova Cargo." | [09:00] Marcos |
| NEG-02 | Dor atual: **polling em `GET /orders`**, integração lenta e cara | "Hoje eles ficam batendo no GET /orders de tempos em tempos [...] isso tá deixando a integração lenta e cara pra eles." | [09:00] Marcos |
| NEG-03 | **Risco de churn**: Atlas pode migrar para concorrente se não entregar até o fim do trimestre | "se a gente não entregar isso até fim do trimestre, eles podem migrar pro nosso concorrente." | [09:00] Marcos |
| NEG-04 | Definição de "tempo real" do cliente: < 10 s, sem atualização manual | "qualquer coisa abaixo de 10 segundos já é \"tempo real\"" | [09:02] Marcos |
| NEG-05 | Clientes **não** pedem ordering global | "eles só querem saber se cada pedido deles mudou." | [09:14] Marcos |
| NEG-06 | Indisponibilidade de 15 h é aceitável perder | "Se um cliente meu cair por 15 horas, ele já tá com problema sério dele. Acho aceitável." | [09:17] Marcos |
| NEG-07 | Histórico: cliente já ficou 2 h fora em manutenção planejada | "indisponibilidade de duas horas em manutenção planejada." | [09:16] Diego |
| NEG-08 | Histórico: cliente já vazou secret em log | "A gente já teve cliente que vazou secret em log de aplicação dele uma vez." | [09:22] Diego |
| NEG-09 | Time pequeno | "a gente é um time pequeno." | [09:07] Diego |
| NEG-10 | **Atlas quer até fim de novembro** | "A Atlas quer pra fim de novembro." | [09:45] Marcos |
| NEG-11 | **Estimativa por bloco**: outbox+DLQ = 1 sprint; worker+retry = 1; CRUD+deliveries = 0,5; integração `order.service` + e2e = 0,5; HMAC/schemas/validações = "mais um pouco" → **3 sprints incluindo revisão** | "Eu chuto três sprints incluindo revisão da Sofia." | [09:46] Larissa; [09:47] Larissa |
| NEG-12 | **Revisão de segurança**: ≥ 2 dias úteis antes do deploy (HMAC e geração de secret); agendar | "Reservem pelo menos dois dias úteis [...] HMAC e geração de secret eu quero olhar com calma." / "não esqueçam de me agendar" | [09:46] Sofia; [09:49] Sofia |
| NEG-13 | Marcos documenta no portal de desenvolvedor (at-least-once/dedup; integração via API) | "Eu documento no portal pros clientes saberem como integrar via API." | [09:26] Marcos; [09:40] Marcos |
| NEG-14 | Marcos confirma o prazo com a Atlas e atualiza os clientes "hoje à tarde" | "Eu confirmo prazo com eles." / "Eu atualizo os clientes hoje à tarde." | [09:47] Marcos; [09:49] Marcos |
| NEG-15 | Próximos passos: Larissa abre o design doc e marca sessão de revisão com Bruno e Diego antes de codar | "Eu vou abrir o doc de design da feature e marcar uma sessão pro Bruno e o Diego revisarem comigo" | [09:50] Larissa |
| NEG-16 | Dashboard é responsabilidade de outro time (frontend) | "Painel é projeto separado do time de frontend." | [09:40] Larissa |

---

## 9. GANCHOS NO CÓDIGO

### 9.1 Pontos da reunião → código existente (conferido)

| ID | Ponto da reunião | Arquivo / símbolo real | Conferência |
|---|---|---|---|
| G-01 | "GET /orders" que os clientes consultam ([09:00] Marcos); "GET /orders/:id" ([09:43] Diego) | `src/modules/orders/order.routes.ts` → `buildOrderRouter` (`router.get('/')`, `router.get('/:id')`); montado em `src/routes/index.ts` → `buildApiRouter` sob `/orders`; prefixo global `/api/v1` em `src/app.ts` → `buildApp` | Existe. Caminho real: **`/api/v1/orders`** e **`/api/v1/orders/:id`**, ambos com `authenticate`. |
| G-02 | "transação de mudança de status" / "método changeStatus" ([09:04], [09:40] Bruno) | `src/modules/orders/order.service.ts` → `OrderService.changeStatus` (linhas 126–179), usa `this.prisma.$transaction(async (tx) => …)` | Existe. Faz: lê order+items, valida transição, `debitStock`/`replenishStock` condicionais, `tx.order.update`, `tx.orderStatusHistory.create`, relê o pedido com relações. Ponto natural para `publishWebhookEvent(tx, …)`: depois do `orderStatusHistory.create`, antes do `findUnique` final. Rota: `PATCH /api/v1/orders/:id/status` → `OrderController.changeStatus`. |
| G-03 | Tipo do `tx` para `publishWebhookEvent(tx, …)` ([09:41] Bruno) | `order.service.ts` linha 24: `type TxClient = Prisma.TransactionClient` (local, não exportado) | Existe, mas é **privado ao arquivo**. O módulo webhooks terá que usar `Prisma.TransactionClient` direto ou exportar o alias. |
| G-04 | Tabelas `orders` e `order_status_history` ([09:04] Bruno, [09:06] Diego) | `prisma/schema.prisma` → `model Order` (`@@map("orders")`), `model OrderStatusHistory` (`@@map("order_status_history")`) | Existem. `OrderStatusHistory` tem `fromStatus` (nullable), `toStatus`, `changedById`, `reason`. |
| G-05 | `stock_quantity` ([09:04] Bruno) | `model Product.stockQuantity` (coluna `stockQuantity`, camelCase na migration); `OrderService.debitStock` / `replenishStock`; `order.status.ts` → `shouldDebitStock`, `shouldReplenishStock` | Existe. Ver divergência G-DIV-03. |
| G-06 | Status PAID, PROCESSING, SHIPPED, DELIVERED ([09:12] Larissa; [09:33] Marcos) | `prisma/schema.prisma` → `enum OrderStatus { PENDING PAID PROCESSING SHIPPED DELIVERED CANCELLED }`; transições em `src/modules/orders/order.status.ts` → `transitions`, `canTransition`, `isTerminal` | Existe. A lista de filtros do webhook pode validar contra `z.nativeEnum(OrderStatus)`, como `order.schemas.ts` → `updateOrderStatusSchema` já faz. |
| G-07 | MySQL ([09:07], [09:08], [09:09]) | `prisma/schema.prisma` → `datasource db { provider = "mysql" }`; `docker-compose.yml` → `mysql:8.0` | Confirmado. |
| G-08 | "src/server.ts" como modelo de entry-point ([09:11] Larissa) | `src/server.ts` → `bootstrap()` (cria app, `listen`, shutdown em SIGINT/SIGTERM com `prisma.$disconnect()`) | Existe. **`src/worker.ts` não existe.** |
| G-09 | Script `npm run worker` ([09:11] Larissa) | `package.json` → `scripts` | **Não existe.** Hoje há só `dev`/`start` apontando para `server.ts`. O `tsconfig.build.json` inclui `src/**/*.ts`, então `src/worker.ts` seria compilado para `dist/worker.js`. |
| G-10 | "mesmo Prisma client" / "pool de conexão do Prisma já tá lá" / "PrismaClient é por processo" ([09:11], [09:29], [09:30]) | `src/config/database.ts` → `createPrismaClient()` e singleton `prisma` | Existe. Importar `prisma` num processo novo já gera instância própria; `createPrismaClient()` também está disponível. |
| G-11 | "mesma DATABASE_URL" ([09:30] Bruno) | `src/config/env.ts` → `envSchema.DATABASE_URL`; `.env.example` | Existe. Ver G-DIV-09 (env exige `JWT_SECRET` até no worker). |
| G-12 | Padrão de módulos controller/service/repository/routes/schemas ([09:27] Bruno) | `src/modules/{orders,customers,products,users}/*.{controller,service,repository,routes,schemas}.ts`; DI manual em `src/app.ts` → `buildControllers`; registro de rotas em `src/routes/index.ts` → `Controllers` + `buildApiRouter` | Confirmado para orders/customers/products/users. `auth` não tem repository; `orders` também tem `order.status.ts`. O módulo webhooks precisa ser registrado em `buildControllers`, no tipo `Controllers` e em `buildApiRouter`. **`src/modules/webhooks` não existe.** |
| G-13 | "classe AppError" ([09:28] Bruno) | `src/shared/errors/app-error.ts` → `AppError(message, statusCode, errorCode, details?)` | Existe. |
| G-14 | "InsufficientStockError, InvalidStatusTransitionError" com códigos `INSUFFICIENT_STOCK`, `INVALID_STATUS_TRANSITION` ([09:28] Bruno) | `src/shared/errors/http-errors.ts` → `InsufficientStockError` (extends `UnprocessableEntityError`, 422, `INSUFFICIENT_STOCK`), `InvalidStatusTransitionError` (extends `ConflictError`, 409, `INVALID_STATUS_TRANSITION`); exportados em `src/shared/errors/index.ts` | Confirmado. Há também códigos ad hoc inline: `INACTIVE_PRODUCT`, `INVALID_ORDER_STATE_FOR_DELETE` (`order.service.ts`), `EMAIL_ALREADY_USED` (`user.service.ts`). |
| G-15 | "logger, que é Pino" ([09:29] Bruno) | `src/shared/logger/index.ts` → `createLogger()`, `logger` (pino, `redact`, `base: { service: 'order-management-api' }`) | Confirmado. Ver G-DIV-06 e G-DIV-08. |
| G-16 | "middleware de erro centralizado já trata AppError, Zod e Prisma" ([09:29] Bruno) | `src/middlewares/error.middleware.ts` → `errorMiddleware` | Confirmado, com ressalvas. Ver G-DIV-05. |
| G-17 | "padrão de schemas Zod" / validação https no Zod ([09:23] Sofia; [09:30] Larissa) | `src/middlewares/validate.middleware.ts` → `validate({ body, query, params })`; schemas em `*.schemas.ts` (ex.: `order.schemas.ts`) | Existe. Não há hoje nenhum validador de URL/https no projeto. |
| G-18 | "requireRole que já existe" ([09:36] Larissa) | `src/middlewares/auth.middleware.ts` → `requireRole(...roles)`; hoje só é usado em `src/modules/users/user.routes.ts` (`requireRole('ADMIN')`) | Confirmado. |
| G-19 | "role ADMIN do JWT" ([09:35] Larissa) | `prisma/schema.prisma` → `enum UserRole { ADMIN OPERATOR }`; `auth.middleware.ts` → `AuthUser.role`, `JwtPayload { sub, email, role }`; `auth.service.ts` → `AuthService.signToken` | Confirmado: role vem no JWT. |
| G-20 | "endpoint autenticado normal" ([09:32] Larissa) | `auth.middleware.ts` → `authenticate` (Bearer JWT → `req.user = { id, email, role }`) | Confirmado. |
| G-21 | "logar quem fez o replay" ([09:36] Sofia) | `req.user.id` disponível após `authenticate`; `src/middlewares/request-logger.middleware.ts` → `requestLogger` já loga `userId`, `method`, `path`, `statusCode` | Parcial: o log de request já traz `userId` e path, mas não há trilha de auditoria dedicada (tabela/evento). |
| G-22 | "Tudo é uuid" ([09:51] Larissa) | `prisma/schema.prisma`: `@id @default(uuid()) @db.Char(36)` em User, Customer, Product, Order, OrderItem, OrderStatusHistory | Quase tudo. Ver G-DIV-07. |
| G-23 | Campos do payload `order_number`, `total_cents`, `customer_id` ([09:43] Diego) | `model Order` → `orderNumber` (formato `ORD-000001`, via `OrderService.reserveOrderNumber`), `totalCents`, `customerId`, `status` | Existem, em **camelCase**; o payload foi especificado em snake_case, então é preciso mapear. |
| G-24 | Customers (Atlas etc.) e `customer_id` ([09:00] Marcos) | `prisma/schema.prisma` → `model Customer`; `prisma/seed.ts` | Ver G-DIV-10. |
| G-25 | Paginação / "últimos 100" ([09:34] Marcos) | `src/shared/http/response.ts` → `paginated`, `buildPagination`; `order.schemas.ts` → `listOrdersQuerySchema` (`pageSize` máx. 100) | Padrão existe e pode ser reusado em `GET …/deliveries`. |
| G-26 | Testes ponta a ponta ([09:46] Larissa) | `tests/orders.test.ts`, `tests/auth.test.ts`, `tests/helpers/factories.ts` (`getTestApp`, `createTestUser`, `loginAndGetToken`, `createTestCustomer`), `tests/setup.ts`, `vitest.config.ts` | Existem. `tests/setup.ts` → `beforeEach` limpa tabelas em ordem de FK; **novas tabelas de webhook precisam entrar nessa limpeza**. Teste "transitions PENDING -> PAID and decrements stock" cobre `changeStatus` e é o ponto de regressão. |
| G-27 | Tabelas `webhook_outbox`, `webhook_dead_letter`, config de webhook, deliveries | `prisma/schema.prisma`, `prisma/migrations/20260519182739_init/migration.sql` | **Não existem.** Nenhuma ocorrência de "webhook"/"outbox" em `src/`, `prisma/` ou `tests/`. |
| G-28 | `publishWebhookEvent` | — | **Não existe** (função proposta). |
| G-29 | Rotas `/webhooks…` e `/admin/webhooks/…` | `src/routes/index.ts` → `buildApiRouter` | **Não existem.** Não há nenhum router `/admin` no projeto; com o padrão atual, ficariam em `/api/v1/webhooks` e `/api/v1/admin/webhooks/...`. |
| G-30 | Biblioteca para UUID do `X-Event-Id` | `package.json` → `uuid` 11.0.3; uso em `request-logger.middleware.ts` (`v4 as uuidv4`) | Existe. Prisma também gera UUID com `@default(uuid())`. |
| G-31 | Cliente HTTP para o worker / HMAC | `package.json` | Nenhuma lib HTTP-client listada. `engines.node >= 20`. Nada além disso consta nas fontes; a escolha não foi discutida. |

### 9.2 Divergências entre a reunião e o código

| ID | Afirmado na reunião | O que o código mostra |
|---|---|---|
| G-DIV-01 | "A gente tem usuários que representam o cliente." ([09:32] Marcos) | **Não confirmado.** `model User` não tem `customerId` nem relação com `Customer`; `UserRole` só tem `ADMIN`/`OPERATOR`; o JWT (`JwtPayload`) carrega só `sub`, `email`, `role`. Não existe como restringir um usuário ao próprio customer. Somado a D-16, qualquer OPERATOR acessa webhooks de qualquer customer. |
| G-DIV-02 | "o JWT atual é do usuário operador" ([09:32] Bruno) | Parcial: o JWT é de qualquer `User` (ADMIN ou OPERATOR). Além disso, **`POST /api/v1/auth/register` é público e aceita `role: 'ADMIN'`** (`auth.routes.ts` sem `authenticate`; `auth.schemas.ts` → `registerSchema.role: z.enum(['ADMIN','OPERATOR'])`). Ou seja, **o requisito "replay exige ADMIN" (D-15) é contornável por autorregistro**. Isso não foi levantado na reunião. |
| G-DIV-03 | "A transação de mudança de status hoje [...] atualiza orders, insere na order_status_history, decrementa stock_quantity" ([09:04] Bruno) | Parcialmente impreciso: o débito de estoque só ocorre em **PENDING→PAID** (`shouldDebitStock`), e há **reposição** em PAID/PROCESSING→CANCELLED (`shouldReplenishStock`). Nas demais transições não há operação de estoque. A transação também relê o pedido com relações. |
| G-DIV-04 | "Trigger no banco a gente até tem" ([09:09] Diego) | Nenhum trigger na migration (`migration.sql`, 0 ocorrências). Leitura provável: "MySQL suporta trigger", não "o projeto tem trigger". |
| G-DIV-05 | "O middleware de erro centralizado já trata AppError, Zod e Prisma. Vai pegar nossos erros sem precisar mudar nada." ([09:29] Bruno) | Verdade **só para a API HTTP**. Ressalvas: (a) Prisma: só `P2002` (409) e `P2025` (404) são tratados; o resto vira 500; (b) ZodError da `validate` chega como `ValidationError` (AppError), e o ramo `ZodError` cobre Zod lançado fora da `validate`; (c) o **worker não passa pelo Express**, então `errorMiddleware` não captura nada nele. O worker precisa do próprio tratamento e log. |
| G-DIV-06 | "o logger, que é Pino, já tá no projeto inteiro" ([09:29] Bruno) | Confirmado (`src/shared/logger`). Porém `pino-http` está nas dependências e **não é usado** (o log de request é o `requestLogger` customizado). `base.service` é fixo em `'order-management-api'`, então os logs do worker sairiam com o mesmo `service` se reusar `logger` sem ajuste. |
| G-DIV-07 | "Tudo é uuid." ([09:51] Larissa) | Quase: `model OrderNumberSequence` usa `id Int @id @default(1)`. Os demais modelos usam UUID em `Char(36)`. |
| G-DIV-08 | Preocupação com vazamento de secret em log ([09:22] Diego) | `logger` → `redactPaths` cobre `authorization`, `cookie`, `password`, `passwordHash`, `token`, `accessToken`; **não cobre `secret`** nem `X-Signature`. Nada disso foi decidido na reunião; é risco para a revisão da Sofia. |
| G-DIV-09 | Worker "mesma stack" reusando config ([09:11] Diego) | `src/config/env.ts` → `loadEnv()` exige `JWT_SECRET` (min. 16) e chama `process.exit(1)` se faltar. Um worker que importe `env`/`logger`/`database` herda essa exigência. Não há variáveis de config de webhook (intervalo, timeout etc.) no `envSchema`. |
| G-DIV-10 | Clientes Atlas Comercial, MaxDistribuição, Nova Cargo ([09:00] Marcos) | `prisma/seed.ts` tem **"Logística Atlas Comercial Ltda"**; **não há** MaxDistribuição nem Nova Cargo (há "Distribuidora Nordeste S.A."). É seed, não dado de produção, então é só referência. |
| G-DIV-11 | Integração só em `changeStatus` ([09:40] Bruno) | `OrderService.create` também grava `OrderStatusHistory` (`null → PENDING`) na própria transação. Se a criação deve gerar evento, há um segundo ponto de integração (ver Q-19). |
| G-DIV-12 | Snapshot na outbox + FKs (D-18) | `OrderService.delete` apaga pedidos em PENDING/CANCELLED e `order_status_history`/`order_items` têm `ON DELETE CASCADE`. Se a outbox tiver FK para `orders` com cascade, apagar um pedido apagaria eventos ainda não entregues. Não discutido (derivado). |
| G-DIV-13 | Rotas citadas sem prefixo (`/webhooks/:id/deliveries`, `/admin/webhooks/...`, `/orders`) | Todas as rotas da API ficam sob **`/api/v1`** (`app.use('/api/v1', …)` em `src/app.ts`). |
| G-DIV-14 | Limite de 64 KB no payload outbound | O único limite de tamanho no código é o **inbound** `express.json({ limit: '1mb' })` em `src/app.ts`. Não tem relação com o limite de 64 KB e não deve ser confundido com ele. |

---

## 10. ARMADILHAS (para o gerador de documentos)

1. **Redis Streams / Redis Cluster** foi citado e **descartado** ([09:07]). Não pode aparecer como solução; só como alternativa rejeitada em ADR.
2. **Trigger / NOTIFY-LISTEN** foi descartado ([09:09]). O mecanismo é polling de 2 s.
3. **"Fila"**: Diego rejeitou o termo ([09:06]). O padrão é **outbox**. A DLQ é uma tabela MySQL (`webhook_dead_letter`), não uma fila de mensageria.
4. **`customer_id` do JWT**: Marcos afirmou ([09:31]) e foi **corrigido** ([09:32] Bruno/Larissa). Não vem do JWT. Body **ou** path continua **em aberto**; não escolher por conta própria.
5. **3 tentativas** (Bruno) e **retry indefinido** foram descartados. Valem 5 tentativas com 1m/5m/30m/2h/12h. Não converter para "6 tentativas" nem "5 retries" sem marcar a ambiguidade (Q-01).
6. **"12 ou 24 horas"** ([09:15]) foi chute preliminar. O número consolidado é **"quase 15 horas"** (~14h36).
7. **"Latência mínima de 2 s"** ([09:10]) está mal formulado. Não registrar "latência mínima" como requisito; o requisito de negócio é **< 10 s** (Q-05).
8. **500 KB** é só exemplo hipotético da Sofia ([09:23]). O limite é **64 KB**, e o comportamento é **erro, não truncar**. Larissa disse explicitamente que **não é ADR**, é RNF ([09:24]).
9. **TLS/https** também **não é decisão arquitetural** (Sofia, [09:23]), é validação de schema. Não criar ADR para isso.
10. **Email de alerta** (após 3 falhas seguidas) parece requisito ([09:37] Marcos), mas foi **adiado** para a próxima fase. O "3 falhas" desse trecho **não** tem relação com o número de tentativas.
11. **Rate limiting** é **ponto em aberto / observar** ([09:39]). Não é requisito nem foi descartado de vez.
12. **Dashboard** está fora de escopo (projeto do time de frontend). Não incluir telas.
13. **Arquivamento de 30 dias** está **fora do escopo** ([09:08]) e o "30 dias ou assim" é aproximado. Não tratar como RNF de retenção.
14. **Múltiplos workers / particionamento por order_id / lock pessimista** são futuro ([09:13]). Não descrever como parte da solução.
15. **Ordering**: é **apenas por `order_id` e apenas com single-worker**, documentado como **limitação conhecida**. Não prometer ordering global. Retry pode quebrar ordering mesmo assim (Q-11).
16. **Exactly-once** foi descartado. A garantia é **at-least-once**, e a dedup é **responsabilidade do cliente**.
17. **Items no payload** foram excluídos explicitamente ([09:43]).
18. **`WEBHOOK_SECRET_REQUIRED`** é exemplo de código de erro de Bruno e **conflita** com "secret gerada pela gente" (Q-07). Não usar como evidência de que o cliente fornece a secret.
19. **Nome do processor**: `webhook.worker.ts` **ou** `webhook.processor.ts` não foi decidido (Q-22).
20. **UUID e snapshot** foram decididos **depois** que Marcos e Sofia saíram ([09:50]–[09:52]). São decisões válidas (Larissa confirmou UUID; Bruno/Larissa/Diego, snapshot), mas **não aparecem no resumo oficial das 09:48**. Um gerador que se baseie só no resumo vai omiti-las.
21. **Filtro na inserção** (D-19) foi acordado por Bruno e Diego, mas **não aparece no resumo das 09:48**, e Larissa não o confirmou explicitamente.
22. **Rotação de secret** consta do resumo, mas **não tem rota definida**, e a semântica de "a antiga fica válida" em fluxo outbound não está clara (Q-08).
23. **Prazo**: "fim do trimestre" (ameaça da Atlas), "fim de novembro" (pedido da Atlas) e "três sprints" (estimativa) são três coisas diferentes. Não fundir em uma data. A data da reunião e a duração da sprint não estão nas fontes.
24. **Revisão de segurança** são ≥ 2 **dias úteis**, **incluídos** nas três sprints (não somados a elas).
25. **"Usuários que representam o cliente"** **não existe no código** (G-DIV-01). E o **autorregistro público como ADMIN** (G-DIV-02) anula o controle "replay só ADMIN". Não afirmar que a autorização está resolvida só reusando `requireRole`.
26. **"Decrementa stock_quantity"** só acontece em PENDING→PAID (G-DIV-03). Não descrever `changeStatus` como sempre debitando estoque.
27. **"Error middleware pega tudo sem mudar nada"** vale só na API. O worker é outro processo, fora do Express (G-DIV-05).
28. **"Trigger no banco a gente até tem"**: não há triggers no schema (G-DIV-04).
29. **Paths**: todas as rotas reais ficam sob `/api/v1` (G-DIV-13). `src/worker.ts`, `npm run worker`, `src/modules/webhooks`, as tabelas de webhook e `publishWebhookEvent` **ainda não existem**; são propostas.
30. **`X-Timestamp`** é o horário **do envio**; o `timestamp` do payload é outro campo (ISO 8601, do evento). Não confundir. Também não foi decidido que a assinatura cobre o timestamp.
31. **"Estamos a uma hora de reunião"** ([09:27]) é factualmente errado (27 min). Não usar como dado de duração.
32. **Seções de deliveries**: "últimos 100" é exemplo de UX do Marcos, não limite técnico decidido. A tabela de deliveries não foi nomeada (Q-20).
