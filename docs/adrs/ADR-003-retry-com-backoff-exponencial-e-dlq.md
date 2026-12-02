# ADR-003: Retry com backoff exponencial (1m/5m/30m/2h/12h), teto de 5 tentativas e DLQ em tabela separada

- **Status:** Aceito — decisão fechada na reunião técnica ("Decidido: 5 tentativas, backoff 1m/5m/30m/2h/12h.", [09:17] Larissa). A DLQ em tabela separada não foi declarada "decidida" no momento em que foi discutida; a confirmação está no resumo ("depois DLQ persistida em tabela separada", [09:48] Larissa). **Há uma ambiguidade a confirmar sobre a contagem de tentativas** (ver Decisão).
- **Data:** a transcrição registra apenas "quinta-feira, 09:00"; a data do calendário não consta nas fontes.
- **Decisores:** Larissa (Tech Lead, fechou o número de tentativas e a progressão), Diego (Engenheiro Sênior, Plataforma, propôs backoff, progressão, DLQ e replay), Bruno (Engenheiro Pleno, Pedidos, contrapropôs 3 tentativas e concordou com a DLQ), Marcos (Product Manager, aceitou a janela de ~15 h do ponto de vista do cliente).

## Contexto

O worker (ADR-002) vai encontrar clientes fora do ar. A pergunta foi "Se o cliente tá offline, o que a gente faz?" ([09:14] Larissa). Forças:

- **Indisponibilidades reais duram horas:** "Já tinha cliente nosso com indisponibilidade de duas horas em manutenção planejada." ([09:16] Diego).
- **Eventos não podem ficar pendurados para sempre** se o cliente sumiu ([09:15] Diego).
- **Tolerância do negócio:** "Se um cliente meu cair por 15 horas, ele já tá com problema sério dele. Acho aceitável." ([09:17] Marcos).
- **Falha permanente precisa de destino auditável e reprocessável:** a DLQ deve servir "como evidence pra debug e reprocessamento" ([09:18] Diego).
- **O que conta como falha:** cliente que não responde em 10 segundos "a gente trata como falha e marca pra retry" ([09:42] Diego).

Nada disso existe no código: não há tabela de outbox, de dead letter, nem router `/admin` (`src/routes/index.ts` → `buildApiRouter` monta só `/auth`, `/users`, `/customers`, `/products`, `/orders`, todos sob `/api/v1` em `src/app.ts`).

## Decisão

1. **Backoff exponencial** com teto de tentativas. Ao atingir o teto, o evento é considerado falha permanente e vai para a DLQ ([09:15] Diego).
2. **Teto: "5 tentativas"** e **progressão 1 minuto, 5 minutos, 30 minutos, 2 horas, 12 horas** ([09:15] Diego; [09:17] Diego; [09:17] Larissa; [09:48] Larissa: "total 5 tentativas").
3. **Timeout HTTP de 10 segundos** por chamada; estourou, é falha e vai para retry ([09:42] Diego).
4. **DLQ em tabela separada**, `webhook_dead_letter`, com a payload, o motivo da falha e o timestamp ([09:18] Diego).
5. **Reprocessamento manual** por endpoint admin `POST /admin/webhooks/dead-letter/:id/replay`, que recoloca o evento na outbox como pendente ([09:18] Diego; [09:35] Diego). Seguindo o prefixo atual, o caminho real seria `/api/v1/admin/webhooks/dead-letter/:id/replay`. A autorização desse endpoint (role ADMIN via `requireRole`) e o log de auditoria de quem fez o replay ([09:36] Sofia) são tratados no ADR-006.

### Ponto a confirmar: "5 tentativas" × 5 intervalos

A reunião registrou os dois números sem conciliá-los, e **este ADR não resolve a ambiguidade**:

- São **5 intervalos** de espera (1m, 5m, 30m, 2h, 12h). Cada intervalo precede um *novo* envio. Se todos forem usados, há **1 envio inicial + 5 retries = 6 envios**.
- A soma dos 5 intervalos é 1 + 5 + 30 + 120 + 720 = 876 min ≈ **14h36**. Esse é o "quase 15 horas entre primeira falha e última tentativa" de [09:17] Diego. **Essa conta só fecha com 6 envios.**
- Se "5 tentativas" significar 5 envios no total (o inicial conta), só os 4 primeiros intervalos são usados (1 + 5 + 30 + 120 = 156 min ≈ 2h36) e o intervalo de 12 h nunca ocorre. Isso contradiz o "quase 15 horas" e reduz a janela a pouco mais que a indisponibilidade de 2 h citada em [09:16] Diego.
- Antes de [09:17], Diego também estimou a janela como "até 12 ou 24 horas" ([09:15] Diego). O valor consolidado é o da progressão.

**Ação:** confirmar com Larissa e Diego se o teto é de 5 envios ou de 5 retries (6 envios) antes de implementar o contador.

## Alternativas Consideradas

1. ALT-1 — **Retry indefinido com backoff.** Citada por Diego como algo que "algumas pessoas defendem" e descartada porque "traz o problema de evento ficar pendurado pra sempre se o cliente sumiu" ([09:15] Diego).
2. ALT-2 — **3 tentativas.** Proposta por Bruno ("Mais agressivo", [09:16] Bruno). Descartada: "3 é pouco. Se o cliente teve indisponibilidade de manhã, a gente retentaria três vezes em 30 minutos e mataria." ([09:16] Diego). Larissa: "Cinco fica bom." ([09:16] Larissa).
3. ALT-3 — **DLQ como status "failed" na própria outbox.** Opção levantada por Larissa ([09:17] Larissa). Preterida pela tabela separada, que deixa "mais limpa a leitura da outbox principal, e fica como evidence pra debug e reprocessamento" ([09:18] Diego; [09:18] Bruno: "Faz sentido.").

## Consequências

**Positivas**

- Indisponibilidades da ordem de horas (como a manutenção planejada de 2 h) não fazem o cliente perder eventos, desde que a progressão completa seja usada.
- Todo evento chega a um estado final: entregue ou na DLQ. Nada fica em retry eterno.
- A outbox principal fica só com o que ainda está em trânsito. A DLQ guarda motivo e payload para diagnóstico.
- Reprocessamento é explícito e controlado (replay manual), sem reinjeção automática.

**Negativas**

- **Contagem de tentativas ambígua** (ver acima). Implementar com a interpretação errada muda a janela de retry de ~14h36 para ~2h36.
- Indisponibilidade maior que a janela manda os eventos para a DLQ, e eles só voltam por ação manual de um ADMIN. Não há aviso ao cliente: email de alerta ficou **para a próxima fase** ([09:37] Larissa).
- A reunião só citou índices em status e `created_at` ([09:08] Diego). Não foi definido onde ficam o contador de tentativas e o horário da próxima tentativa, nem se o estado "falhou" da outbox significa "aguardando retry" ou se a linha sai da outbox quando vai para a DLQ.
- Só o timeout foi definido como falha ([09:42] Diego). Quais códigos HTTP contam como sucesso e se respostas 4xx são retentadas não foi discutido.
- Retries com backoff podem inverter a ordem de eventos do mesmo pedido (um PAID em retry pode ser entregue depois de um PROCESSING posterior). Isso enfraquece a garantia de ordering por `order_id` do ADR-002 e não foi discutido.

**Trade-off:** janela longa de retry (~14h36, se confirmados 6 envios) e DLQ manual em troca de eventos que podem chegar horas atrasados e de trabalho operacional para reprocessar falhas permanentes.

## Referências

- Transcrição: [09:08] Diego; [09:14] Larissa; [09:15] Diego; [09:15] Bruno; [09:16] Bruno; [09:16] Diego; [09:16] Larissa; [09:17] Diego; [09:17] Marcos; [09:17] Larissa; [09:18] Diego; [09:18] Bruno; [09:19] Larissa; [09:35] Diego; [09:36] Sofia; [09:37] Larissa; [09:42] Diego; [09:48] Larissa.
- Código:
  - `src/routes/index.ts` — `buildApiRouter` (sem router `/admin`).
  - `src/app.ts` — prefixo `/api/v1`.
