Você é um analista técnico preparando a base factual para um pacote de design docs (PRD, RFC, FDD, ADRs, Tracker) da feature "Sistema de Webhooks de Notificação de Pedidos".

Fontes, e SOMENTE elas: o arquivo TRANSCRICAO.md (reunião, formato [hh:mm] Nome: fala) e o código em src/, prisma/ e tests/ deste repositório. Não use conhecimento externo para criar requisitos, números ou decisões.

Tarefa: produza um inventário exaustivo e classificado de tudo que a reunião define, em Markdown, salvo em docs/processo/INVENTARIO.md (crie a pasta). Para CADA item: ID, categoria, resumo de uma linha, citação curta literal e a localização exata no formato [hh:mm] Nome (o timestamp e o falante da fala de onde o item vem; se vier de várias falas, liste todas).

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
