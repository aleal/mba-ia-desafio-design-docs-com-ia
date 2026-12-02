# ADR-004: Assinatura HMAC-SHA256 do corpo do request, com secret única por endpoint e rotação com grace period de 24 h

- **Status:** Aceito — decisão fechada na reunião técnica ("Decidido: HMAC-SHA256 sobre o corpo do request, secret por endpoint, suporte a rotação com grace period de 24h.", [09:22] Sofia; reconfirmada no resumo de [09:48] Larissa).
- **Data:** a transcrição registra apenas "quinta-feira, 09:00"; a data do calendário não consta nas fontes.
- **Decisores:** Sofia (Engenheira de Segurança, propôs e fechou a decisão), Bruno (Engenheiro Pleno, Pedidos, perguntou o algoritmo e propôs o conteúdo da tabela de configuração, confirmado por Sofia), Diego (Engenheiro Sênior, Plataforma, endossou a rotação), Larissa (Tech Lead, reconfirmou no resumo).

## Contexto

Os webhooks são **outbound**: só saem da plataforma para o cliente ([09:02] Marcos; [09:03] Sofia). Isso expõe dados de pedidos a endpoints fora da infraestrutura própria, e "o cliente tem que conseguir validar que a requisição veio realmente da gente, e que ninguém adulterou o payload no meio" ([09:19] Sofia).

Forças:

- **Interoperabilidade:** "HMAC-SHA256 é o padrão de mercado, todo cliente sério tem biblioteca pra isso." ([09:20] Sofia).
- **Raio de impacto de vazamento:** "Senão se vaza uma, vaza tudo." ([09:21] Sofia).
- **Vazamentos acontecem de verdade:** "A gente já teve cliente que vazou secret em log de aplicação dele uma vez." ([09:22] Diego).
- **O cliente precisa trocar a secret sem parar de receber eventos:** a antiga continua válida em paralelo "pra ele ter tempo de migrar os sistemas dele" ([09:21] Sofia).

No código não há nada de HMAC, secret de webhook ou tabela de configuração de webhook. O logger (`src/shared/logger/index.ts`, `redactPaths`) mascara `req.headers.authorization`, `req.headers.cookie`, `*.password`, `*.passwordHash`, `*.token` e `*.accessToken`, mas **não** mascara `secret` nem `X-Signature`.

## Decisão

1. Cada request é assinado com **HMAC-SHA256 sobre o corpo do request** ([09:20] Sofia; [09:22] Sofia). A assinatura vai no header **`X-Signature`** ([09:20] Sofia; [09:44] Diego).
2. A **secret é única por endpoint de webhook** cadastrado. Não existe secret global da plataforma ([09:21] Sofia).
3. A configuração de webhook armazena **url + secret + customer_id + estado ativo** ([09:21] Bruno; [09:21] Sofia: "Sim.").
4. A secret é **gerada pela plataforma e devolvida na criação** do webhook ([09:31] Marcos).
5. **Rotação via API:** o cliente pede uma nova secret. A antiga continua **válida por 24 horas em paralelo** e depois "morre" ([09:21] Sofia).
6. HMAC e geração de secret passam por **revisão de segurança da Sofia, com pelo menos dois dias úteis, antes do deploy** ([09:46] Sofia; [09:49] Sofia).

Fica fora desta decisão a exigência de URL `https`, que a própria Sofia classificou como "nem é decisão arquitetural, é só uma validação no schema Zod" ([09:23] Sofia).

## Alternativas Consideradas

1. ALT-1 — **Secret global da plataforma, compartilhada por todos os endpoints.** Descartada porque o vazamento de uma secret comprometeria todos os clientes: "Senão se vaza uma, vaza tudo." ([09:21] Sofia).
2. ALT-2 — **Rotação sem período de convivência (troca imediata).** *Não discutida na reunião* como alternativa explícita. O grace period de 24 h foi justificado pela necessidade de o cliente "ter tempo de migrar os sistemas dele" ([09:21] Sofia), o que implicitamente afasta a troca imediata.

## Consequências

**Positivas**

- O cliente verifica origem e integridade com bibliotecas comuns de HMAC-SHA256.
- Um vazamento atinge um único endpoint, não a plataforma inteira.
- A rotação com 24 h de convivência permite responder a vazamentos (como o caso citado em [09:22] Diego) sem perder eventos durante a migração.

**Negativas / pontos não decididos**

- **O armazenamento da secret não foi decidido na reunião.** Como a plataforma precisa da secret em claro para calcular o HMAC a cada envio, ela não pode ser guardada só como hash, como uma senha (`passwordHash`). Guardar em texto puro ou cifrada, e com qual chave, ficou em aberto. Também não se definiu se `GET`/listagem devolve a secret depois da criação.
- **A semântica do grace period no fluxo outbound não foi definida.** Quem valida a assinatura é o cliente. Não se decidiu se, durante as 24 h, a plataforma assina com a secret nova, com a antiga ou com as duas, nem a rota do endpoint de rotação.
- **O que entra na assinatura ficou impreciso:** "sobre o corpo do request" ([09:22] Sofia) × "sobre payload" ([09:48] Larissa). O `X-Timestamp` ([09:44] Diego) não foi incluído na assinatura, e o encoding (hex/base64, prefixo) não foi definido.
- **Quem gera a secret tem sinal conflitante:** Marcos disse que é gerada pela plataforma ([09:31] Marcos), mas Bruno citou o código de erro `WEBHOOK_SECRET_REQUIRED` ([09:28] Bruno), que sugere uma secret fornecida pelo cliente.
- **Risco de log:** o `redactPaths` atual de `src/shared/logger/index.ts` não cobre campos `secret` nem o header `X-Signature`. O tratamento disso não foi discutido e fica como item para a revisão de segurança.

**Trade-off:** mais estado e operação por endpoint (secret individual, rotação, convivência de duas secrets por 24 h) em troca de autenticidade verificável pelo cliente e de vazamentos com impacto restrito a um endpoint.

## Referências

- Transcrição: [09:02] Marcos; [09:03] Sofia; [09:19] Sofia; [09:20] Sofia; [09:20] Bruno; [09:21] Sofia; [09:21] Bruno; [09:22] Diego; [09:22] Sofia; [09:23] Sofia; [09:28] Bruno; [09:31] Marcos; [09:44] Diego; [09:46] Sofia; [09:48] Larissa; [09:49] Sofia.
- Código:
  - `src/shared/logger/index.ts` — `redactPaths`, `createLogger()`.
  - `prisma/schema.prisma` — `model User.passwordHash` (padrão de hash, que não serve para a secret de webhook).
