# PRD — Sistema de Webhooks de Notificação de Pedidos

**Convenções deste documento**

- **[hh:mm] Nome**: fala da reunião registrada em `TRANSCRICAO.md`.
- **Proposta do PRD**: interpretação ou estimativa feita por este documento, sem fala correspondente na reunião. Aparece sempre marcada.
- Este PRD responde **por que** e **o quê**. O **como** está no [FDD](FDD.md), a argumentação técnica no [RFC](RFC.md) e cada decisão de arquitetura nos [ADRs](adrs/).

---

## 1. Resumo e contexto da feature

Três clientes B2B pediram para ser avisados quando o status dos seus pedidos muda, em vez de consultar a API repetidamente ([09:00] Marcos). A feature entrega **webhooks de saída**: a plataforma chama, por HTTPS, um endereço cadastrado pelo cliente sempre que um pedido dele muda de status, em menos de 10 segundos ([09:02] Marcos), com assinatura que prova a origem ([09:19] Sofia) e retentativas quando o cliente está fora do ar ([09:15] Diego). O fluxo é só de saída: "Eles querem receber, não mandar." ([09:02] Marcos).

| Campo | Valor |
|---|---|
| **Feature** | Sistema de Webhooks de Notificação de Pedidos (webhooks outbound de mudança de status) |
| **Responsáveis** | **Larissa** (Tech Lead): conduziu a reunião e abre o design doc ([09:50] Larissa) · **Marcos** (Product Manager): dono dos requisitos, da relação com os clientes e da documentação no portal ([09:31] Marcos; [09:40] Marcos) · **Bruno** (Eng. Pleno, time de Pedidos): integração com o fluxo de pedidos ([09:40] Bruno) · **Diego** (Eng. Sênior, time de Plataforma): outbox, worker e retry ([09:06] Diego) · **Sofia** (Eng. de Segurança): requisitos de segurança e revisão antes do deploy ([09:46] Sofia) |
| **Status** | Em revisão. Bruno e Diego revisam o design antes de começar a codar ([09:50] Larissa) |
| **Data da reunião** | **Não registrada.** A transcrição traz apenas "quinta-feira, 09:00", sem data de calendário |
| **Referências** | [RFC](RFC.md) · [FDD](FDD.md) · ADRs: [001](adrs/ADR-001-outbox-no-mysql.md), [002](adrs/ADR-002-worker-em-processo-separado-com-polling.md), [003](adrs/ADR-003-retry-com-backoff-exponencial-e-dlq.md), [004](adrs/ADR-004-hmac-sha256-com-secret-por-endpoint.md), [005](adrs/ADR-005-entrega-at-least-once-com-x-event-id.md), [006](adrs/ADR-006-reuso-dos-padroes-existentes-do-projeto.md), [007](adrs/ADR-007-snapshot-do-payload-e-filtro-na-insercao.md) |

---

## 2. Problema e motivação

**Pedido formal de três clientes.** Atlas Comercial, MaxDistribuição e Nova Cargo pediram, "na semana passada", notificação "em tempo real quando o status dos pedidos deles muda" ([09:00] Marcos).

**A integração atual é lenta e cara.** Hoje os clientes "ficam batendo no GET /orders de tempos em tempos pra ver se mudou alguma coisa, e isso tá deixando a integração lenta e cara pra eles" ([09:00] Marcos). Quem quer saber de uma mudança precisa perguntar o tempo todo, e a maioria das perguntas volta sem novidade.

**Risco comercial.** A Atlas "chegou a sugerir que se a gente não entregar isso até fim do trimestre, eles podem migrar pro nosso concorrente" ([09:00] Marcos). Mais adiante, Marcos disse que "A Atlas quer pra fim de novembro" ([09:45] Marcos). As duas falas são registradas separadamente; este PRD não as funde numa data.

**O que significa "tempo real" para o cliente.** "Qualquer coisa abaixo de 10 segundos já é 'tempo real'. O importante é que não fique pendurado e eles tenham que ficar atualizando manualmente." ([09:02] Marcos)

**Fato verificável no código: não existe hoje nenhum mecanismo de notificação.** Não há webhook, outbox, fila, emissor de eventos nem qualquer forma de aviso ativo em `src/`, `prisma/schema.prisma` ou `package.json` (busca por `webhook`, `outbox`, `EventEmitter`, `notif`, `queue` sem ocorrências). Os módulos existentes são `auth`, `customers`, `orders`, `products` e `users`. A única forma de um integrador descobrir que um pedido mudou é consultar `GET /api/v1/orders` ou `GET /api/v1/orders/:id`. A mudança de status acontece em `OrderService.changeStatus` (`src/modules/orders/order.service.ts`), que hoje não avisa ninguém.

---

## 3. Público-alvo e cenários de uso

### 3.1 Quem usa a feature

| Público | O que faz com a feature | Origem |
|---|---|---|
| **Clientes B2B que integram via API** (hoje Atlas Comercial, MaxDistribuição e Nova Cargo) | Recebem as notificações no endpoint HTTPS deles, verificam a assinatura e deduplicam pelo identificador do evento | [09:00] Marcos; [09:20] Sofia; [09:25] Diego |
| **Operador / usuário que cadastra o webhook** pela API autenticada da plataforma, em nome do cliente | Cadastra, edita, lista, remove webhooks, rotaciona a secret e consulta o histórico de entregas. "A gente tem usuários que representam o cliente." O cadastro é "pela nossa API direto, autenticado com JWT do nosso sistema" | [09:32] Marcos; [09:32] Larissa; [09:37] Sofia |
| **ADMIN da plataforma** | Reprocessa manualmente eventos que esgotaram as tentativas (DLQ). "Mexer em fila de entrega de notificação não é coisa de operador." | [09:18] Diego; [09:36] Sofia |
| **Suporte / engenharia** | Consulta o histórico de entregas e a dead letter para investigar falhas reportadas por um cliente. A dead letter fica "como evidence pra debug e reprocessamento" | [09:18] Diego; [09:34] Marcos |

O código ainda não tem vínculo entre usuário e cliente (ver risco R5 na seção 10): "usuário que representa o cliente" é hoje uma convenção operacional, não uma regra do sistema.

### 3.2 Cenários de uso

**C1. Cliente que só quer saber de SHIPPED e DELIVERED.** Um cliente cadastra um webhook dizendo "só quero saber quando vira SHIPPED e DELIVERED" ([09:33] Marcos). Quando um pedido dele passa para `PAID` ou `PROCESSING`, nada é enviado; quando vira `SHIPPED`, ele recebe a notificação em menos de 10 s. Mudanças que nenhum webhook do cliente quer ouvir nem geram evento ([09:34] Bruno).

**C2. Cliente com manutenção planejada de 2 horas.** "Já tinha cliente nosso com indisponibilidade de duas horas em manutenção planejada." ([09:16] Diego). Durante a janela, as entregas falham e a plataforma tenta de novo em intervalos crescentes (1 min, 5 min, 30 min, 2 h, 12 h, [09:17] Diego). Quando o cliente volta, os eventos pendentes chegam sem que ninguém precise intervir.

**C3. Cliente que vazou a secret e rotaciona.** "A gente já teve cliente que vazou secret em log de aplicação dele uma vez." ([09:22] Diego). O usuário pede uma nova secret pela API; a antiga continua valendo por 24 horas em paralelo, para o cliente ter tempo de atualizar os sistemas dele, e depois deixa de valer ([09:21] Sofia).

**C4. Evento recebido em duplicidade.** A entrega é "at-least-once": "Pode acontecer de o cliente receber o mesmo evento duas vezes." ([09:24] Diego). O cliente reconhece a repetição pelo identificador único do evento e descarta a segunda cópia ([09:25] Diego). Marcos documenta esse comportamento em destaque no portal do desenvolvedor ([09:26] Marcos).

**C5. Cliente com vários webhooks cadastrados.** Um cliente com mais de um endpoint precisa saber "qual cadastro caiu naquele envio"; cada notificação traz o identificador do webhook de origem ([09:44] Sofia; [09:45] Diego).

**C6. Cliente fora do ar por mais tempo que a janela de retentativas.** Esgotada a janela de quase 15 horas ([09:17] Diego), o evento vai para a dead letter. "Se um cliente meu cair por 15 horas, ele já tá com problema sério dele. Acho aceitável." ([09:17] Marcos). Quando o cliente se recupera, um ADMIN reprocessa o evento ([09:18] Diego), e o sistema registra quem fez o reprocessamento ([09:36] Sofia).

---

## 4. Objetivos e métricas de sucesso

As consultas de medição citadas (M1–M6) e o log `webhook_outbox_backlog` estão definidos na [seção 9 (Observabilidade) do FDD](FDD.md#9-observabilidade). Não há stack de métricas no projeto; a medição sai das tabelas da feature e dos logs Pino ([FDD 9](FDD.md#9-observabilidade)).

| # | Objetivo | Métrica e como medir | Meta | Origem da meta |
|---|---|---|---|---|
| O1 | Avisar o cliente da mudança de status "em tempo real" | Latência entre a mudança de status e a entrega: consulta **M5** do FDD (`max_s`, `over_10s`, a partir de `createdAt` → `deliveredAt` da outbox) | **< 10 s** | [09:02] Marcos |
| O2 | O atraso de detecção introduzido pela plataforma ser pequeno | Idade do evento pronto mais antigo ainda não enviado: consulta **M2** do FDD, também emitida a cada 60 s no log `webhook_outbox_backlog` | Intervalo de verificação de **2 s**; idade do mais antigo **sempre abaixo de 10 s** | [09:09] Diego; [09:10] Marcos; [09:02] Marcos |
| O3 | Não perder eventos durante indisponibilidades comuns do cliente | Eventos entregues depois de retentativa (histórico por tentativa, consulta **M3**) versus eventos na dead letter (consulta **M4**) | Janela de retentativas de **~15 h** (1m/5m/30m/2h/12h); uma indisponibilidade de **2 h** termina com **0** eventos na DLQ | [09:17] Diego; [09:16] Diego |
| O4 | Reter os clientes que pediram a feature | Clientes solicitantes com webhook ativo e entregas bem-sucedidas (consulta **M3**, agrupada por webhook e cruzada com o customer) | **3 de 3**: Atlas Comercial, MaxDistribuição e Nova Cargo integrados | [09:00] Marcos |
| O5 | Entregar dentro do prazo combinado | Sprints decorridas do início do desenvolvimento ao deploy, com a revisão de segurança concluída | **3 sprints**, revisão da Sofia incluída | [09:46] Larissa; [09:47] Larissa |

**O que é proposta do PRD, e não da reunião:**

- **O1 — recorte da medição.** A reunião fixou "< 10 s" sem dizer se vale para todo evento ou percentil. Este PRD propõe medir **apenas entregas bem-sucedidas na primeira tentativa a clientes saudáveis**, com meta de `over_10s = 0` (100%, não percentil). Eventos que passaram por retentativa ficam fora por definição, já que o primeiro intervalo é de 1 minuto. A consulta M5 do FDD hoje não faz esse recorte; precisa de um filtro por tentativa.
- **O2 — "sempre abaixo de 10 s"** como limiar de alerta do backlog é proposta do PRD; a reunião disse só que o polling de 2 s "atende o requisito de 'abaixo de 10 segundos' tranquilo" ([09:09] Diego). A expressão "latência mínima de 2 segundos" ([09:10] Larissa) não é usada como meta: na prática, 2 s é o atraso **máximo** de detecção, como o [FDD, seção 2](FDD.md#2-objetivos-técnicos) já registra.
- **O3 — "0 eventos na DLQ após 2 h fora"** é derivação do PRD a partir do argumento de Diego contra 3 tentativas ([09:16] Diego).
- **O4 e O5 — prazo.** A reunião registra "fim do trimestre" ([09:00] Marcos), "fim de novembro" ([09:45] Marcos) e "três sprints" ([09:46] Larissa), mas não a data da reunião nem a duração da sprint. Por isso este PRD não converte a meta em data de calendário.

---

## 5. Escopo

### 5.1 Incluso

- Notificação automática quando o status de um pedido muda ([09:00] Marcos; [09:40] Bruno).
- Gestão de webhooks pela API autenticada: cadastro, listagem, edição, remoção e filtro por status ([09:31] Marcos; [09:33] Bruno; [09:33] Marcos).
- Secret gerada pela plataforma, devolvida na criação, e rotação com 24 h de convivência ([09:31] Marcos; [09:21] Sofia).
- Assinatura verificável de cada notificação ([09:20] Sofia).
- Retentativas automáticas, dead letter e reprocessamento manual por ADMIN com auditoria ([09:15] Diego; [09:18] Diego; [09:36] Sofia).
- Histórico das entregas de cada webhook ([09:34] Marcos).
- Documentação de integração no portal do desenvolvedor, a cargo do Marcos ([09:26] Marcos; [09:40] Marcos).

### 5.2 Fora de escopo

| ID | Item | Situação | Origem |
|---|---|---|---|
| OUT-01 | E-mail de alerta ao cliente quando o webhook falha repetidamente | Próxima fase, "depois que a gente medir o impacto" | [09:37] Marcos; [09:37] Larissa; [09:38] Marcos |
| OUT-02 | Dashboard visual para o cliente ver seus webhooks | Fora de escopo: "Só endpoints. Painel é projeto separado do time de frontend." | [09:39] Marcos; [09:40] Larissa |
| OUT-03 | Rate limiting de saída | Não será implementado agora: "observar e decidir depois" (questão Q1 do RFC) | [09:38] Diego; [09:39] Diego; [09:39] Larissa |
| OUT-04 | Arquivamento das linhas já entregues (~30 dias) | Fora do escopo desta feature | [09:08] Diego |
| OUT-05 | Múltiplos workers / escala horizontal | Futuro: "isso é problema do futuro, não agora" | [09:13] Diego |
| OUT-06 | Garantia exactly-once | Descartada; a garantia é at-least-once | [09:25] Diego |
| OUT-07 | Webhooks de entrada (cliente → plataforma) | Excluído: "Só saindo da gente pra eles." | [09:02] Marcos |
| OUT-08 | Evento na **criação** do pedido | Não discutido. A reunião só tratou da mudança de status em `changeStatus`; criação não gera notificação (ver [FDD 3.2](FDD.md#32-exclusões)) | [09:40] Bruno |
| OUT-09 | Garantia de ordem global entre pedidos | Não garantida; os clientes "nunca pediram" | [09:13] Larissa; [09:14] Marcos |
| OUT-10 | Itens do pedido na notificação | Excluídos; quem quiser detalhes consulta o pedido depois | [09:43] Diego |

---

## 6. Requisitos funcionais

**Prioridade (proposta do PRD):** **Alta** = sem isso os clientes solicitantes não conseguem integrar com segurança; **Média** = necessário para operar e dar suporte, mas a integração básica funciona sem ele.

| ID | Requisito (visão de produto) | Prioridade | Origem |
|---|---|---|---|
| RF-01 | **Notificação automática na mudança de status.** Sempre que um pedido muda de status, cada webhook ativo do cliente dono do pedido que escolheu aquele status recebe uma notificação, sem ação manual de ninguém | Alta | [09:00] Marcos; [09:40] Bruno |
| RF-02 | **Cadastro de webhook.** Um usuário autenticado cadastra, para um cliente, a URL que receberá as notificações e a lista de status de interesse. O cliente é informado na requisição, não deduzido do login | Alta | [09:31] Marcos; [09:32] Larissa |
| RF-03 | **Secret gerada e devolvida na criação.** A plataforma gera a secret do webhook e a devolve na resposta do cadastro, para o cliente configurar a verificação de assinatura. Detalhe de exibição em [FDD 6.2.1](FDD.md#621-criar-webhook--post-apiv1customerscustomeridwebhooks) | Alta | [09:31] Marcos |
| RF-04 | **Filtro por status.** Cada webhook define quais status quer ouvir (ex.: só `SHIPPED` e `DELIVERED`); mudanças fora da lista não geram notificação para ele | Alta | [09:33] Marcos; [09:34] Bruno |
| RF-05 | **Listagem.** Listar os webhooks cadastrados de um cliente | Média | [09:33] Bruno |
| RF-06 | **Edição.** Alterar um webhook existente (URL, status de interesse, estado ativo/inativo) | Média | [09:33] Bruno; [09:21] Bruno |
| RF-07 | **Remoção.** Remover um webhook; ele deixa de receber notificações | Média | [09:33] Bruno |
| RF-08 | **Rotação de secret com 24 h.** O usuário pede uma nova secret pela API; a antiga continua válida por 24 horas em paralelo e depois deixa de valer | Alta | [09:21] Sofia; [09:22] Sofia |
| RF-09 | **Histórico das últimas 100 entregas.** Para cada webhook, consultar as entregas mais recentes com sucesso/falha, conteúdo enviado, resposta do cliente e tempo de resposta | Média | [09:34] Marcos |
| RF-10 | **Retentativa e dead letter.** Uma entrega que falha é repetida automaticamente em intervalos crescentes; esgotadas as tentativas, o evento é guardado numa dead letter, com o motivo da falha, para análise e reprocessamento | Alta | [09:15] Diego; [09:18] Diego |
| RF-11 | **Replay da DLQ por ADMIN com auditoria.** Somente um ADMIN reprocessa um evento da dead letter, que volta a ser entregue; o sistema registra quem fez o replay | Alta | [09:18] Diego; [09:36] Sofia; [09:36] Larissa |
| RF-12 | **Assinatura verificável.** Toda notificação é assinada com a secret do webhook, de modo que o cliente confirme que veio da plataforma e que o conteúdo não foi alterado | Alta | [09:19] Sofia; [09:20] Sofia |
| RF-13 | **Identificação do evento para dedup.** Toda notificação traz um identificador único do evento, estável entre reenvios, para o cliente descartar duplicatas | Alta | [09:25] Diego; [09:26] Larissa |
| RF-14 | **Identificação do webhook de origem.** Toda notificação informa qual webhook cadastrado a originou, para clientes com vários cadastros | Média | [09:44] Sofia; [09:45] Diego |
| RF-15 | **Conteúdo enxuto e fiel ao momento.** A notificação traz o pedido, o status anterior e o novo, o cliente e dados básicos do pedido (sem itens), refletindo o estado do momento da mudança, mesmo que o pedido mude depois. Formato em [FDD 6.3](FDD.md#63-contrato-de-saída-o-post-do-worker-no-endpoint-do-cliente) | Média | [09:43] Diego; [09:52] Larissa |

---

## 7. Requisitos não funcionais

| ID | Requisito | Origem |
|---|---|---|
| RNF-01 | **Latência:** a notificação chega ao cliente saudável em **menos de 10 s** após a mudança de status | [09:02] Marcos |
| RNF-02 | **Detecção:** a plataforma verifica novos eventos a cada **2 s** | [09:09] Diego; [09:10] Larissa |
| RNF-03 | **Timeout:** o cliente tem **10 s** para responder; sem resposta, a entrega conta como falha e vai para retentativa | [09:42] Diego |
| RNF-04 | **Retentativas:** **5 tentativas**, backoff **1m/5m/30m/2h/12h**, janela de quase 15 h. A contagem exata (o envio inicial conta ou não) está em aberto, ver [ADR-003](adrs/ADR-003-retry-com-backoff-exponencial-e-dlq.md) e Q3 do RFC | [09:17] Diego; [09:17] Larissa; [09:48] Larissa |
| RNF-05 | **At-least-once:** nenhum evento registrado é perdido, mas o cliente pode recebê-lo mais de uma vez | [09:24] Diego; [09:26] Larissa |
| RNF-06 | **HTTPS obrigatório:** cadastro com URL `http` é recusado com erro de validação | [09:23] Sofia |
| RNF-07 | **HMAC-SHA256** sobre o corpo da notificação, com **secret única por webhook** (nunca global) | [09:20] Sofia; [09:21] Sofia; [09:22] Sofia |
| RNF-08 | **Limite de 64 KB** por notificação; acima disso é erro, nunca truncamento | [09:23] Sofia; [09:24] Diego; [09:24] Larissa |
| RNF-09 | **Atomicidade com a mudança de status:** se o status mudou, o evento foi registrado; se a mudança foi desfeita, o evento também some. Um cliente lento ou fora do ar nunca bloqueia nem desfaz a mudança de status | [09:04] Bruno; [09:06] Diego; [09:40] Bruno; [09:41] Diego |
| RNF-10 | **Worker em processo separado** da API: reinício da API não interrompe as entregas | [09:11] Diego |
| RNF-11 | **Ordem garantida só por pedido e só com um único worker.** Não há ordem global; é limitação conhecida e documentada | [09:12] Diego; [09:13] Larissa; [09:14] Marcos |
| RNF-12 | **Reuso dos padrões do projeto e nenhuma infraestrutura nova:** mesmo banco MySQL, mesma stack, padrões de módulo, erro, validação e log existentes | [09:07] Diego; [09:29] Bruno; [09:30] Larissa |
| RNF-13 | **Controle de acesso:** gestão de webhooks para qualquer usuário autenticado ("por enquanto"); replay da DLQ só para ADMIN | [09:36] Sofia; [09:37] Sofia |
| RNF-14 | **Revisão de segurança** da Sofia, com pelo menos **2 dias úteis**, antes do deploy, focada em HMAC e geração de secret | [09:46] Sofia; [09:49] Sofia |

---

## 8. Decisões e trade-offs principais

| ID | Decisão | Trade-off aceito | ADR |
|---|---|---|---|
| DEC-01 | Registrar o evento numa outbox no MySQL, na mesma transação da mudança de status | Uma falha ao registrar o evento passa a desfazer a mudança de status | [ADR-001](adrs/ADR-001-outbox-no-mysql.md) |
| DEC-02 | Worker único, em processo separado, verificando a cada 2 s | Até 2 s de atraso de detecção; um cliente lento pode atrasar os demais; não escala horizontalmente sem perder a ordem | [ADR-002](adrs/ADR-002-worker-em-processo-separado-com-polling.md) |
| DEC-03 | Retentativas com backoff e dead letter com replay manual | Cliente fora por mais de ~15 h depende de ação de um ADMIN | [ADR-003](adrs/ADR-003-retry-com-backoff-exponencial-e-dlq.md) |
| DEC-04 | Assinatura HMAC-SHA256 com secret por webhook e rotação de 24 h | A plataforma precisa guardar a secret de forma recuperável; o cliente precisa implementar a verificação | [ADR-004](adrs/ADR-004-hmac-sha256-com-secret-por-endpoint.md) |
| DEC-05 | Entrega at-least-once com identificador de evento | A deduplicação fica com o cliente | [ADR-005](adrs/ADR-005-entrega-at-least-once-com-x-event-id.md) |
| DEC-06 | Reuso dos padrões existentes do projeto | Herda também as lacunas atuais de autorização (seção 10) | [ADR-006](adrs/ADR-006-reuso-dos-padroes-existentes-do-projeto.md) |
| DEC-07 | Conteúdo da notificação congelado no momento da mudança e filtro por status aplicado no registro | Mudar o filtro não afeta eventos já registrados; a notificação não reflete alterações posteriores do pedido | [ADR-007](adrs/ADR-007-snapshot-do-payload-e-filtro-na-insercao.md) |

---

## 9. Dependências

### 9.1 Internas

**Código existente** (pontos de integração detalhados em [FDD 11](FDD.md#11-integração-com-o-sistema-existente)):

- `src/modules/orders/order.service.ts` (`OrderService.changeStatus`): ponto onde a mudança de status passa a registrar o evento ([09:40] Bruno).
- `src/middlewares/auth.middleware.ts` (`authenticate`, `requireRole`): autenticação da gestão de webhooks e restrição do replay a ADMIN ([09:36] Larissa).
- `src/shared/logger/index.ts` (Pino) e `src/middlewares/error.middleware.ts`: log, auditoria e tratamento de erro reaproveitados ([09:29] Bruno).
- `prisma/schema.prisma` e o MySQL existente: novas tabelas no mesmo banco ([09:08] Larissa; [09:11] Diego).
- `tests/setup.ts`: precisa limpar as novas tabelas entre testes.

**Times e pessoas:**

| Quem | Dependência | Origem |
|---|---|---|
| Time de Pedidos (Bruno) | Alteração do fluxo de mudança de status | [09:40] Bruno |
| Time de Plataforma (Diego) | Outbox, worker e retentativas | [09:06] Diego; [09:09] Diego |
| Segurança (Sofia) | Revisão de pelo menos 2 dias úteis, agendada antes do deploy | [09:46] Sofia; [09:49] Sofia |
| Produto (Marcos) | Confirmação do prazo com a Atlas e atualização dos clientes | [09:47] Marcos; [09:49] Marcos |

O time de frontend **não** é dependência desta fase: o painel é projeto separado ([09:40] Larissa).

### 9.2 Externas

- **Clientes precisam implementar a verificação HMAC** com a secret recebida ([09:20] Sofia: "Cliente verifica do lado dele").
- **Clientes precisam deduplicar** pelo identificador do evento ([09:25] Diego).
- **Clientes precisam expor endpoint HTTPS** ([09:23] Sofia) que responda em até 10 s ([09:42] Diego).
- **Documentação no portal do desenvolvedor**, a cargo do Marcos: at-least-once e dedup "bem destacado" ([09:26] Marcos) e como integrar via API ([09:40] Marcos).

---

## 10. Riscos e mitigação

Probabilidade e impacto são **estimativas deste PRD**; a coluna "Origem" aponta de onde vem cada risco. Os riscos R4 e R5 vêm do código e **não** são acompanhados de proposta de mudança no código existente: são pontos de decisão da equipe (Q5 e Q6 do RFC).

| # | Risco | Origem | Prob. | Impacto | Mitigação |
|---|---|---|---|---|---|
| R1 | **Prazo / perda da Atlas.** A entrega atrasa e a Atlas migra para o concorrente | [09:00] Marcos; [09:45] Marcos | Média | Alto | Estimativa de três sprints já com a revisão de segurança incluída ([09:47] Larissa); Marcos confirma o prazo com a Atlas ([09:47] Marcos); itens não essenciais explicitamente fora de escopo (seção 5.2) |
| R2 | **Duplicidade no cliente.** O cliente processa o mesmo evento duas vezes (ex.: duplica uma ação de expedição) | [09:24] Diego; [09:25] Sofia | Alta | Médio | Identificador único por evento ([09:25] Diego); documentação destacada no portal ([09:26] Marcos); cenário de duplicidade coberto no teste de aceitação com os clientes (seção 12) |
| R3 | **Vazamento de secret** permite forjar notificações | [09:22] Diego | Média | Alto | Secret por webhook, não global ([09:21] Sofia); rotação com 24 h ([09:21] Sofia); secret não exposta em listagem e mascarada nos logs ([FDD 9.2](FDD.md#92-logs-estruturados-pino-srcsharedloggerindexts)); revisão da Sofia ([09:46] Sofia). Forma de armazenamento ainda aberta (Q4 do RFC) |
| R4 | **Registro público aceita ADMIN.** `POST /api/v1/auth/register` é público e `registerSchema.role` aceita `'ADMIN'` (`src/modules/auth/auth.schemas.ts`, `src/modules/auth/auth.routes.ts`). Qualquer pessoa pode se tornar ADMIN e fazer replay, então a restrição pedida em [09:36] Sofia é só nominal | Código; divergência com [09:36] Sofia | Média | Alto | A auditoria do replay registra quem fez (RF-11); decisão com Sofia e Larissa (Q6 do RFC). Este PRD não propõe mudar o código |
| R5 | **Sem vínculo usuário ↔ cliente.** `model User` em `prisma/schema.prisma` não se relaciona com `Customer`. Com a gestão liberada a qualquer autenticado, um usuário pode ver, editar ou redirecionar webhooks de outro cliente | Código; [09:32] Marcos; [09:37] Sofia | Média | Alto | Secret não aparece em listagem ([FDD 13.1](FDD.md#131-riscos-técnicos)); decisão de modelo de acesso com Sofia, Larissa e Marcos (Q5 do RFC). Este PRD não propõe mudar o código |
| R6 | **Cliente lento atrasa todos.** Com um único worker e timeout de 10 s, um cliente que não responde pode empurrar outros clientes para além de 10 s | [09:04] Bruno; [09:12] Diego; [09:42] Diego | Média | Alto | Acompanhar O1 e O2 (consultas M2 e M5 do FDD); escalar é evolução prevista ([09:13] Diego) |
| R7 | **Eventos do mesmo pedido fora de ordem** quando um deles passa por retentativa ou replay | [09:13] Larissa; [09:15] Diego | Média | Médio | Limitação documentada (RNF-11); a notificação traz status anterior e novo, o que permite ao cliente detectar |

---

## 11. Critérios de aceitação

Critérios de produto. Os critérios técnicos detalhados, um teste para cada, estão em [FDD 12](FDD.md#12-critérios-de-aceite-técnicos).

- [ ] **CA-01 (RF-01, RF-04, RNF-01).** **Dado** um webhook ativo que ouve `SHIPPED`, **quando** um pedido do cliente passa para `SHIPPED`, **então** o endpoint recebe uma notificação em menos de 10 s com o status anterior e o novo.
- [ ] **CA-02 (RF-04).** **Dado** o mesmo webhook, **quando** o pedido passa para `PAID`, **então** nenhuma notificação é enviada.
- [ ] **CA-03 (RF-02, RF-03, RNF-06).** **Dado** um usuário autenticado, **quando** cadastra um webhook com URL `https`, **então** recebe o cadastro com a secret gerada pela plataforma; **e quando** usa uma URL `http`, **então** recebe erro de validação.
- [ ] **CA-04 (RF-05, RF-06, RF-07).** **Dado** um webhook cadastrado, **quando** o usuário o lista, edita os status de interesse e depois o remove, **então** cada operação é refletida e, após a remoção, nenhuma notificação nova é enviada.
- [ ] **CA-05 (RF-12, RNF-07).** **Dado** uma notificação recebida, **quando** o cliente calcula o HMAC-SHA256 do corpo com a sua secret, **então** o valor confere com a assinatura enviada; **e** um corpo alterado não confere.
- [ ] **CA-06 (RF-08).** **Dado** um webhook, **quando** o usuário rotaciona a secret, **então** durante 24 h a notificação é verificável tanto com a secret nova quanto com a antiga, e após 24 h apenas com a nova.
- [ ] **CA-07 (RF-13, RF-14, RNF-05).** **Dado** um evento reenviado, **então** ele chega com o mesmo identificador de evento da primeira tentativa e com o identificador do webhook de origem.
- [ ] **CA-08 (RF-10, RNF-03, RNF-04).** **Dado** um endpoint que fica indisponível por 2 h, **quando** volta, **então** os eventos do período são entregues pelas retentativas, sem replay manual; **e** um endpoint que não responde em 10 s conta como falha.
- [ ] **CA-09 (RF-10, RF-11).** **Dado** um evento que esgotou as tentativas, **então** ele está na dead letter com o motivo; **quando** um OPERATOR tenta o replay, **então** é recusado; **quando** um ADMIN faz o replay, **então** o evento volta a ser entregue e o registro mostra quem fez.
- [ ] **CA-10 (RF-09).** **Dado** um webhook com entregas, **quando** o usuário consulta o histórico, **então** vê as últimas 100 entregas, mais recentes primeiro, com sucesso/falha, conteúdo, resposta e tempo de resposta.
- [ ] **CA-11 (RNF-09).** **Dado** que o registro do evento falha, **quando** a mudança de status é tentada, **então** o pedido mantém o status anterior; **e** um endpoint de cliente fora do ar nunca impede a mudança de status.
- [ ] **CA-12 (RF-15).** **Dado** uma notificação, **então** ela não contém os itens do pedido e reflete o pedido no momento da mudança, mesmo que ele seja alterado antes da entrega.
- [ ] **CA-13 (RNF-14).** A revisão de segurança da Sofia foi concluída antes do deploy.
- [ ] **CA-14 (O4).** Atlas Comercial, MaxDistribuição e Nova Cargo têm webhook ativo e entregas bem-sucedidas em produção.

---

## 12. Estratégia de testes e validação

**Testes automatizados, no padrão do projeto.** O projeto testa com **vitest + supertest** em `tests/` (hoje `tests/auth.test.ts` e `tests/orders.test.ts`, com fábricas em `tests/helpers/factories.ts`). `vitest.config.ts` roda os arquivos em sequência (`fileParallelism: false`, `singleFork`) contra o banco real, e `tests/setup.ts` limpa as tabelas antes de cada teste. A feature segue o mesmo modelo:

- **API (integração HTTP com supertest):** gestão de webhooks, rotação, histórico e replay, incluindo os casos de acesso (OPERATOR × ADMIN), em `tests/webhooks.test.ts` (novo).
- **Worker:** entrega, assinatura, timeout, retentativas, dead letter e limite de 64 KB, em `tests/webhook-worker.test.ts` (novo), com relógio e servidor de destino controlados, sem esperar 10 s ou 12 h reais.
- **Regressão:** `tests/orders.test.ts` continua passando sem alteração, e `tests/setup.ts` passa a limpar as novas tabelas.
- A lista de casos é a dos [critérios de aceite técnicos do FDD](FDD.md#12-critérios-de-aceite-técnicos).

**Revisão de segurança.** Pelo menos 2 dias úteis da Sofia antes do deploy, com foco em HMAC e geração de secret ([09:46] Sofia), agendada com antecedência ([09:49] Sofia). Entram também os riscos R3–R5 e as questões Q4–Q6 do RFC.

**Aceitação com os clientes piloto (proposta do PRD).** A reunião não definiu um piloto. Este PRD propõe validar CA-01, CA-05, CA-06 e CA-07 com Atlas Comercial, MaxDistribuição e Nova Cargo, os três solicitantes ([09:00] Marcos), apoiados na documentação do portal ([09:26] Marcos). O canal com eles é o Marcos ([09:49] Marcos).

**Validação das métricas da seção 4.**

| Objetivo | Como validar |
|---|---|
| O1 (< 10 s) | Antes do deploy: teste automatizado de ponta a ponta com destino saudável. Depois: consulta M5 do FDD, filtrada para entregas na primeira tentativa, com `over_10s = 0` |
| O2 (2 s; backlog < 10 s) | Teste do intervalo de verificação; em produção, acompanhar `oldestReadyAgeS` no log `webhook_outbox_backlog` (M2) |
| O3 (~15 h; 2 h sem DLQ) | Teste do agendamento de retentativas com relógio controlado, simulando 2 h de indisponibilidade; em produção, acompanhar M3 e M4 |
| O4 (3 de 3 clientes) | Consulta M3 por webhook, cruzada com os três customers, mais a confirmação do Marcos com cada cliente |
| O5 (3 sprints) | Acompanhamento da Larissa, com a revisão da Sofia dentro das três sprints ([09:47] Larissa) |

---

## 13. Questões em aberto

A argumentação de cada uma está na [seção 6 do RFC](RFC.md#6-questões-em-aberto) e na [seção 13.2 do FDD](FDD.md#132-questões-novas-levantadas-por-este-fdd-qf). Aqui ficam só as que afetam o produto:

- **Q1** — Rate limiting de saída: quando e com qual gatilho reabrir.
- **Q2** — Cliente informado no corpo ou no caminho da requisição de cadastro.
- **Q3** — "5 tentativas": o envio inicial conta ou não (muda quando o evento vai para a DLQ).
- **Q4** — Como a secret é armazenada e protegida.
- **Q5** — Vínculo entre usuário e cliente (risco R5).
- **Q6** — Registro público aceitando ADMIN (risco R4).
- **QF-1** — Duas assinaturas durante as 24 h da rotação.
- **QF-4** — Como o ADMIN encontra o evento a reprocessar, já que não há listagem da DLQ.
- **Prazo** — "fim do trimestre" ([09:00] Marcos) × "fim de novembro" ([09:45] Marcos) × "três sprints" ([09:46] Larissa), sem data da reunião nem duração da sprint registradas; Marcos confirma com a Atlas ([09:47] Marcos).
