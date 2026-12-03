# Mesa de Estudos — Lote 2 / estudo e consulta

Escopo aprovado em 15/11/2026: painel prioriza revisões sem novos cálculos;
catálogo mantém todos os critérios em um GET nativo, com filtros adicionais
expansíveis; conteúdo precede contexto no detalhe; cadastro e respostas mantêm
campos, ações, tokens e validação; histórico recebe apresentação cronológica.

O menu usa `details`/`summary` nativos. Um pequeno script local abre o menu no
desktop e o fecha em larguras inferiores a 64rem, inclusive com zoom. A mudança
de breakpoint retorna foco ao resumo se o foco estava dentro do menu que fecha.
Sem JavaScript, o menu continua acessível pelo resumo, inclusive no desktop.
Temas, preferência e padrão escuro do Lote 1 permanecem intactos.

F1 é resolvido por contexto de apresentação e links nativos, sem alterar o
selector: páginas normalizadas, ordem, contagens, limite de 20 e critérios
temporais permanecem. Cada seção oferece controles no começo e no fim quando
há mais de uma página; mudar a página conserva as páginas das outras seções e
o filtro de seção válido. Futuras continuam sem link para responder.

Filtros adicionais abrem se há critério ativo ou erro; o usuário pode fechá-los
sem apagar valores. Filtros salvos incompatíveis ficam expostos para ajuste.
Explicações/origem opcionais no cadastro abrem ao reapresentar formulário
submetido. Não há autoavaliação, autosave ou gravação ao trocar tema/menu.

F3/F5, telas de gestão e inicialização continuam fora deste lote. A verificação
é focal, com dados sintéticos e capturas no Chrome; não substitui qualificação
global, leitor de tela completo ou aprovação humana do Lote 3.
