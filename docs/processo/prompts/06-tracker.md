Monte o docs/TRACKER.md, a matriz de rastreabilidade do pacote de design docs da feature de webhooks, em português do Brasil, substituindo o placeholder atual.

Objetivo: cada item registrado nos documentos (docs/PRD.md, docs/RFC.md, docs/FDD.md e docs/adrs/ADR-*.md) tem uma linha ligando-o à origem na transcrição (TRANSCRICAO.md) ou no código. É a defesa contra alucinação: se um item não tem origem identificável, ele não pode ficar no documento.

Formato OBRIGATÓRIO — uma única tabela Markdown com exatamente estas colunas, nesta ordem:
| ID | Documento | Tipo | Conteúdo (resumo) | Fonte | Localização |
- ID: único, com prefixo do documento + ID local que EXISTE literalmente no documento. Ex.: PRD-RF-01 (o PRD tem "RF-01"), PRD-RNF-03, PRD-O1, PRD-R2, RFC-Q3, RFC-ALT-02, FDD-CONTRATO-03, FDD-ERR-05, ADR-002.
- Documento: o caminho do arquivo (docs/PRD.md, docs/RFC.md, docs/FDD.md, docs/adrs/ADR-002-...md).
- Tipo: Requisito Funcional, Requisito Não Funcional, Decisão, Restrição, Trade-off, Alternativa Descartada, Questão em Aberto, Fora de Escopo, Risco, Métrica, Contrato, Erro, Integração, Contexto.
- Conteúdo (resumo): uma linha.
- Fonte: exatamente TRANSCRICAO ou CODIGO.
- Localização: para TRANSCRICAO, o timestamp e o falante no formato [hh:mm] Nome (o da fala principal; se precisar, até duas falas separadas por "; "). Para CODIGO, o caminho do arquivo real (e o símbolo entre parênteses, se ajudar).

Cobertura (critérios de aceite do desafio): pelo menos 80% dos itens identificáveis dos documentos devem ter linha; pelo menos 70% das linhas devem ter Fonte = TRANSCRICAO com [hh:mm] Nome válido; pelo menos 5 linhas com Fonte = CODIGO com caminho real. Itens a cobrir, no mínimo:
- PRD: todos os RF, RNF, objetivos (O1…), riscos (R1…), itens de "Fora de escopo" e as decisões da tabela de trade-offs.
- RFC: cada alternativa descartada, cada questão em aberto (Q1…), cada risco da tabela e cada bloco da proposta técnica.
- FDD: cada endpoint e o contrato de saída (FDD-CONTRATO-xx), cada código da matriz de erros (FDD-ERR-xx), os parâmetros de resiliência (timeout, backoff, polling, 64 KB, grace period), os pontos da seção "Integração com o sistema existente" (estes com Fonte = CODIGO), e as questões QF.
- ADRs: uma linha por ADR (a decisão central) e, se quiser, linhas extras para alternativas de cada ADR (ID ADR-003-ALT-1 etc.).

Rótulos de ID: se um item não tiver ID local no documento (por exemplo, as linhas da tabela de alternativas do RFC, os endpoints e os erros do FDD, os itens de fora de escopo do PRD), ADICIONE ao documento apenas um rótulo curto (ex.: uma coluna "ID" na tabela com ALT-01, ALT-02…, ou um prefixo **CONTRATO-01** no título do endpoint, **ERR-01** na linha do erro, **OUT-01** no item de fora de escopo), sem alterar nenhum outro texto. Os IDs do tracker precisam ser encontráveis no documento correspondente.

Regras de origem:
- Confira CADA [hh:mm] Nome na TRANSCRICAO.md: aquele falante tem que ter falado naquele minuto e a fala tem que sustentar o item. Use a fala que de fato origina o item (quem propôs/decidiu), não o resumo das 09:48, a menos que o item só apareça no resumo.
- Confira CADA caminho de código no repositório.
- Itens que o documento marca como "detalhe de implementação proposto" ou "proposta do PRD" também entram: Fonte = CODIGO quando o padrão vem de um arquivo real; senão, a fala da reunião que motivou o detalhe.
- Se encontrar um item nos documentos SEM origem identificável, não invente localização: liste-o numa seção final "Itens sem origem identificável" (fora da tabela) para eu revisar.

Antes da tabela, um parágrafo curto explicando o propósito e as convenções do tracker. Depois da tabela, uma seção "Resumo de cobertura" com: total de linhas, quantas TRANSCRICAO, quantas CODIGO, e a contagem por documento.
