# Webhooks de Notificação de Pedidos: design docs gerados com IA

Pacote de design docs (PRD, RFC, FDD, ADRs e Tracker) do **Sistema de Webhooks de Notificação de Pedidos** do OMS, produzido a partir da reunião em [`TRANSCRICAO.md`](TRANSCRICAO.md) e do código deste repositório. O enunciado original está no [repositório base](https://github.com/devfullcycle/mba-ia-desafio-design-docs-com-ia#readme).

## Sumário

- [Sobre o desafio](#sobre-o-desafio)
- [Ferramentas de IA utilizadas](#ferramentas-de-ia-utilizadas)
- [Workflow adotado](#workflow-adotado)
- [Prompts customizados](#prompts-customizados)
- [Iterações e ajustes](#iterações-e-ajustes)
- [Como navegar a entrega](#como-navegar-a-entrega)

## Sobre o desafio

Um OMS em produção (Express + Prisma + MySQL) vai ganhar webhooks de saída: quando um pedido muda de status, os sistemas dos clientes recebem uma notificação assinada. A arquitetura foi decidida numa call de cerca de 55 minutos entre tech lead, PM, dois engenheiros e segurança, mas o único registro é a transcrição. A tarefa foi transformar essa conversa, junto com o código existente, num pacote de documentação que o time consiga usar para começar a implementar.

A parte difícil não é escrever, é não inventar. A reunião tem decisões fechadas, propostas descartadas, itens adiados, números que não fecham ("5 tentativas" com 5 intervalos de backoff) e decisões tomadas depois que PM e segurança saíram da call, que por isso não aparecem no resumo oficial das 09:48. Cada item dos documentos precisa apontar para uma fala (`[hh:mm] Nome`) ou para um arquivo real do código. O código da aplicação (`src/`, `prisma/`, `tests/`, configs) e a transcrição não foram alterados.

## Ferramentas de IA utilizadas

| Ferramenta | Papel |
| --- | --- |
| **Claude Code (Claude Opus), sessão interativa** | Sessão "maestro": li a transcrição e o código, escrevi os prompts, revisei cada entrega, corrigi trechos à mão e fiz os commits. |
| **Claude Code em modo headless** (`claude -p "<prompt>" --session-id <uuid>`) | Uma sessão nova para cada documento (inventário, ADRs, RFC, FDD, PRD, Tracker). Cada uma lê só as fontes permitidas e devolve o arquivo com um relatório do que conferiu e do que ficou em dúvida. Sessões isoladas evitam que um documento herde suposições não verificadas do anterior. |
| **Script de verificação** ([`docs/processo/check-docs.py`](docs/processo/check-docs.py)) | Script em Python, escrito com ajuda da IA, que confere de forma determinística o que a IA costuma errar: se cada `[hh:mm] Nome` existe na transcrição com aquele falante naquele minuto, se cada caminho de código citado existe (ou está marcado como novo), se os ADRs seguem nome e seções obrigatórias, a contagem de endpoints e códigos `WEBHOOK_*`, e os percentuais do tracker. |

## Workflow adotado

```
TRANSCRICAO.md + código
        │
        ▼
1. Inventário ──► revisão manual ──► docs/processo/INVENTARIO.md
        │          (decisões, RF, RNF, descartes, adiados, questões, ganchos no código, armadilhas)
        ▼
2. ADRs (7) ──► 3. RFC ──► 4. FDD ──► 5. PRD ──► 6. Tracker ──► 7. README
        │
        └─ após cada passo: check-docs.py + leitura crítica + correções + commit
```

1. **Inventário antes de qualquer documento.** Primeiro a IA classificou tudo o que a reunião diz em oito categorias, com citação literal e `[hh:mm] Nome`. Em seguida mapeou os ganchos no código, as divergências entre o que foi dito e o que o código tem, e as "armadilhas" (coisas que um gerador erraria). Revisei o inventário e ele passou a ser o mapa de todos os passos seguintes. Mesmo assim, cada prompt manda conferir as citações direto na transcrição.
2. **ADRs primeiro.** Decisões isoladas, uma por arquivo, no formato MADR. São a base que RFC, FDD e PRD linkam em vez de repetir a argumentação.
3. **RFC** curto: proposta em blocos que apontam para os ADRs, alternativas descartadas com autor e minuto, e questões em aberto.
4. **FDD**: o "como construir". Modelos Prisma propostos, fluxos com Mermaid, contratos, matriz de erros, resiliência, observabilidade e a seção de integração com arquivos reais.
5. **PRD** por último entre os documentos de conteúdo, porque precisa de métricas e escopo coerentes com o que RFC e FDD já fixaram.
6. **Tracker** montado a partir dos documentos prontos. Ele acrescenta rótulos curtos de ID (`ALT-01`, `ERR-05`, `OUT-03`…) para que cada linha seja localizável.
7. **README** (este arquivo), por último.

Regras que valeram para todos os prompts: usar só as fontes permitidas; nada de número, requisito ou risco sem origem; o que for detalhe de implementação ou estimativa minha precisa vir marcado como tal; uma questão em aberto não pode ser resolvida em silêncio; o arquivo não deve ser commitado pela sessão headless, porque o commit só acontecia depois da minha revisão.

Os seis prompts completos estão em [`docs/processo/prompts/`](docs/processo/prompts/). Só os caminhos de arquivos temporários locais foram trocados pelos caminhos finais no repositório.

## Prompts customizados

### Prompt 1: inventário da reunião (base de todo o pacote)

```text
Você é um analista técnico preparando a base factual para um pacote de design docs (PRD, RFC, FDD, ADRs, Tracker) da feature "Sistema de Webhooks de Notificação de Pedidos".

Fontes, e SOMENTE elas: o arquivo TRANSCRICAO.md (reunião, formato [hh:mm] Nome: fala) e o código em src/, prisma/ e tests/ deste repositório. Não use conhecimento externo para criar requisitos, números ou decisões.

Tarefa: produza um inventário exaustivo e classificado de tudo que a reunião define, em Markdown. Para CADA item: ID, categoria, resumo de uma linha, citação curta literal e a localização exata no formato [hh:mm] Nome (o timestamp e o falante da fala de onde o item vem; se vier de várias falas, liste todas).

Categorias obrigatórias, cada uma numa seção:
1. DECISÃO fechada (o que foi explicitamente decidido, normalmente confirmado pela Larissa).
2. REQUISITO FUNCIONAL (endpoints, comportamentos, filtros, campos).
3. REQUISITO NÃO FUNCIONAL / RESTRIÇÃO (latência, limites, timeouts, segurança, TLS, tamanho).
4. ALTERNATIVA DESCARTADA (o que foi proposto e rejeitado) — com o motivo do descarte dito na reunião.
5. ADIADO / FORA DE ESCOPO (o que ficou para depois ou foi excluído).
6. QUESTÃO EM ABERTO / AMBIGUIDADE (o que foi levantado e não decidido, ou dito de forma ambígua/contraditória). Seja rigoroso: procure correções feitas no meio da conversa (alguém afirma algo e outro corrige depois), números que não fecham, e pontos onde a reunião ofereceu duas opções sem escolher.
7. DETALHE TÉCNICO SECUNDÁRIO (formato de payload, headers, tipos de id, snapshot etc.).
8. CONTEXTO DE NEGÓCIO / PRAZO / ESTIMATIVA (clientes, prazos, sprints, revisão de segurança).

Depois, uma seção 9 "GANCHOS NO CÓDIGO": para cada ponto da reunião que cita ou depende do código existente, o caminho real do arquivo e o símbolo (classe, função, middleware, modelo Prisma), conferindo no código que existe. Liste também divergências entre o que foi dito na reunião e o que o código realmente tem (por exemplo, uma afirmação sobre usuários, roles, transações ou erros que o código não confirma). Não invente caminhos: se não encontrar, diga que não existe.

Ao final, uma seção 10 "ARMADILHAS": itens que um gerador de documentos poderia errar (algo citado mas descartado, algo dito e depois corrigido, algo adiado que parece requisito).
```

### Prompt 2: FDD (trecho: fontes, papel e regra para lacunas)

```text
Escreva o docs/FDD.md (Feature Design Document) da feature "Sistema de Webhooks de Notificação de Pedidos", em português do Brasil, substituindo o placeholder atual.

Fontes permitidas, e somente elas: TRANSCRICAO.md, o código (src/, prisma/, tests/, package.json, vitest.config.ts), os ADRs em docs/adrs/, o docs/RFC.md e o inventário revisado em docs/processo/INVENTARIO.md. Proibido inventar requisitos, números, limites, códigos de status ou comportamentos sem origem. Quando o FDD precisar fixar um detalhe que a reunião não fixou (ex.: nome de campo, código HTTP), faça uma escolha coerente com o padrão do código existente, deixe isso explícito como "detalhe de implementação proposto" e diga de onde vem o padrão (arquivo real). Quando a reunião deixou uma questão em aberto (ver seção 6 do RFC), NÃO a resolva em silêncio: adote no contrato uma das opções ditas na reunião, marcada como "assumido até a decisão da Q<n> do RFC".

Papel: é o documento mais técnico do pacote, acionável o bastante para um dev começar a codar. Fala em IMPLEMENTAÇÃO. Não repita a argumentação dos ADRs nem do RFC (linke-os); aqui entra o "como construir".

Seções obrigatórias, nesta ordem:
1. Contexto e motivação técnica (curto, linkando RFC e ADRs).
2. Objetivos técnicos (mensuráveis quando houver número na reunião: < 10 s, polling 2 s, timeout 10 s, 64 KB, backoff, 24 h de rotação).
3. Escopo e exclusões (exclusões com [hh:mm] Nome: email de alerta, dashboard, rate limiting, arquivamento de 30 dias, múltiplos workers, exactly-once; e evento na criação do pedido via OrderService.create, que a reunião não incluiu — só changeStatus).
4. Modelo de dados: proposta de modelos Prisma (blocos `prisma`) [...] seguindo as convenções de prisma/schema.prisma (ids `String @id @default(uuid()) @db.Char(36)` — [09:51] Larissa —, camelCase, `@@map` snake_case, `@@index`).
5. Fluxos detalhados, cada um com diagrama de sequência Mermaid e passos numerados [...]
```

### Prompt 3: Tracker (trecho: regras de origem)

```text
Regras de origem:
- Confira CADA [hh:mm] Nome na TRANSCRICAO.md: aquele falante tem que ter falado naquele minuto e a fala tem que sustentar o item. Use a fala que de fato origina o item (quem propôs/decidiu), não o resumo das 09:48, a menos que o item só apareça no resumo.
- Confira CADA caminho de código no repositório.
- Itens que o documento marca como "detalhe de implementação proposto" ou "proposta do PRD" também entram: Fonte = CODIGO quando o padrão vem de um arquivo real; senão, a fala da reunião que motivou o detalhe.
- Se encontrar um item nos documentos SEM origem identificável, não invente localização: liste-o numa seção final "Itens sem origem identificável" (fora da tabela) para eu revisar.
```

## Iterações e ajustes

Foram **6 ciclos principais** de geração (inventário, ADRs, RFC, FDD, PRD e Tracker). Cada ciclo teve revisão crítica, verificação com o script e correções antes do commit. Os ajustes mais relevantes:

1. **Gerar direto da transcrição deixaria decisões de fora.** Ao ler a transcrição antes de escrever qualquer prompt, vi que UUID como id ([09:51] Larissa) e o snapshot do payload foram decididos depois que Marcos e Sofia saíram ([09:50]). O filtro por status na inserção foi combinado entre Bruno e Diego. Nenhum dos três está no resumo das 09:48. Por isso o primeiro passo virou um inventário com uma seção de "armadilhas", e todos os prompts seguintes mandam usar a fala de origem, não o resumo. O ADR-007 existe por causa disso.
2. **"5 tentativas" com 5 intervalos não fecham.** O inventário mostrou que 1m+5m+30m+2h+12h ≈ 14h36, o "quase 15 horas" de [09:17] Diego, só acontece com 1 envio inicial + 5 retries = 6 envios. Se forem 5 envios, a janela cai para ~2h36. Pedi que a ambiguidade não fosse resolvida em silêncio: ela está explícita no ADR-003, aparece como questão em aberto no RFC e o FDD pede confirmação antes de implementar o contador.
3. **Atribuição errada no RFC.** A sessão do RFC atribuiu a alternativa "múltiplos workers" ao Bruno ([09:13]). Na conferência, a fala dele é só "E se algum dia a gente quiser escalar?". Quem descreveu o cenário e o problema de ordering foi o Diego ([09:12]). Corrigi à mão. No ADR-004 houve um exagero parecido ("Bruno definiu o algoritmo", quando ele só perguntou qual seria), corrigido na revisão da própria sessão.
4. **Exemplo da reunião que contradiz uma decisão.** Bruno citou `WEBHOOK_SECRET_REQUIRED` como exemplo de código de erro ([09:28] Bruno). Isso pressupõe que o cliente envia a secret, mas a decisão foi que "a secret é gerada pela gente" ([09:31] Marcos). Um gerador ingênuo transformaria o exemplo em requisito. O inventário marcou o conflito como armadilha, e o FDD lista o código como **não adotado**, com a justificativa. `WEBHOOK_INVALID_URL` também ficou como não emitido: pelo `validate.middleware.ts` existente, URL inválida vira `VALIDATION_ERROR`.
5. **O limite de 64 KB podia derrubar a mudança de status.** Checar o tamanho na inserção da outbox, dentro da transação de `changeStatus`, faria um payload grande desfazer a mudança de status do pedido. O FDD move a checagem para o worker, que manda o evento à DLQ com `WEBHOOK_PAYLOAD_TOO_LARGE`, e deixa o trade-off registrado.
6. **Não inventar infraestrutura de observabilidade.** O desafio pede métricas, logs e tracing, e o caminho fácil seria propor Prometheus ou OpenTelemetry. O `package.json` não tem nenhuma dessas ferramentas e a reunião não decidiu nada sobre isso. Ajustei o prompt do FDD para proibir esse tipo de proposta. A versão final deriva métricas de consultas SQL sobre as tabelas da feature, usa os logs Pino existentes (com redaction de secret e `X-Signature`, que o `redactPaths` atual não cobre) e faz tracing por IDs de correlação (`event_id`, `X-Webhook-Id`, `X-Request-Id` do `request-logger.middleware.ts`).
7. **Achados no código entraram como risco, sem mudar o código.** A leitura do código mostrou que `POST /api/v1/auth/register` é público e aceita `role: 'ADMIN'` (`auth.routes.ts` e `auth.schemas.ts`), o que enfraquece o replay "só ADMIN". Mostrou também que não há vínculo User↔Customer no `schema.prisma`. Os dois aparecem como risco e questão em aberto, sem proposta de alterar o código.
8. **Métricas e estimativas do PRD marcadas como tais.** A reunião não define metas de taxa de entrega nem probabilidade de riscos. O PRD marca essas metas como "proposta do PRD" e as probabilidades/impactos como estimativas. "Latência mínima de 2 s" ([09:10] Larissa) não virou meta, porque é o atraso de detecção do polling.
9. **Tracker localizável.** Para que cada ID do tracker existisse no documento, a sessão adicionou rótulos curtos (`ALT-xx`, `CONTRATO-xx`, `ERR-xx`, `OUT-xx`) em colunas e prefixos, não nos títulos, para não quebrar as âncoras que o PRD usa para linkar o FDD. O script de verificação também precisou de ajuste para casar `PRD-RF-01` com o `RF-01` do documento. Os itens de origem indireta (por exemplo, alternativas que os próprios ADRs dizem "não discutida na reunião") estão listados no fim do tracker.

Resultado da última execução de `python3 docs/processo/check-docs.py`: 7 ADRs, 15 RFs, 7 endpoints da API mais o contrato de saída, 12 códigos `WEBHOOK_*`, tracker com 169 linhas (85% TRANSCRICAO, 26 CODIGO) e nenhuma citação ou caminho inexistente.

## Como navegar a entrega

Ordem sugerida de leitura:

1. [`docs/PRD.md`](docs/PRD.md): por que e o quê. Problema, público, métricas, escopo e fora de escopo, RF/RNF, riscos, aceite e testes.
2. [`docs/RFC.md`](docs/RFC.md): a proposta técnica em 2–4 páginas, as alternativas descartadas e as questões em aberto.
3. [`docs/adrs/`](docs/adrs/): o porquê de cada decisão.
   - [ADR-001](docs/adrs/ADR-001-outbox-no-mysql.md): outbox no MySQL, na mesma transação do `changeStatus`
   - [ADR-002](docs/adrs/ADR-002-worker-em-processo-separado-com-polling.md): worker em processo separado com polling de 2 s
   - [ADR-003](docs/adrs/ADR-003-retry-com-backoff-exponencial-e-dlq.md): retry com backoff exponencial e DLQ
   - [ADR-004](docs/adrs/ADR-004-hmac-sha256-com-secret-por-endpoint.md): HMAC-SHA256 com secret por endpoint e rotação
   - [ADR-005](docs/adrs/ADR-005-entrega-at-least-once-com-x-event-id.md): entrega at-least-once com `X-Event-Id`
   - [ADR-006](docs/adrs/ADR-006-reuso-dos-padroes-existentes-do-projeto.md): reuso dos padrões existentes (erros, auth, validação, logger)
   - [ADR-007](docs/adrs/ADR-007-snapshot-do-payload-e-filtro-na-insercao.md): snapshot do payload e filtro na inserção
4. [`docs/FDD.md`](docs/FDD.md): como construir. Modelo de dados, fluxos, contratos, matriz de erros, resiliência, observabilidade e integração com o código existente.
5. [`docs/TRACKER.md`](docs/TRACKER.md): de onde veio cada item (transcrição ou código).
6. [`docs/processo/`](docs/processo/): o processo. Inventário revisado, os seis prompts e o script de verificação.

```
├── README.md                  (este arquivo: processo)
├── TRANSCRICAO.md             (fonte, inalterada)
└── docs/
    ├── PRD.md
    ├── RFC.md
    ├── FDD.md
    ├── TRACKER.md
    ├── adrs/
    │   ├── README.md          (índice dos ADRs)
    │   └── ADR-001 … ADR-007
    └── processo/
        ├── INVENTARIO.md      (inventário da reunião, base dos documentos)
        ├── check-docs.py      (verificação de citações, caminhos e critérios)
        └── prompts/           (01-inventario … 06-tracker)
```

Para rodar a verificação: `python3 docs/processo/check-docs.py`.
