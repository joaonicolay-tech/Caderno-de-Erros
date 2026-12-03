# Mesa de Estudos — fundação visual / Lote 1

Decisão aprovada pelo responsável em 15/11/2026: combinar navegação estruturada
com leitura e resposta confortáveis. Base pública V1.0 Local r1, sem incorporar
o checkout privado. Esta implementação não constitui release nem nova
qualificação para dados reais.

## Temas e navegação

- Escuro é o padrão determinístico, inclusive com JavaScript desativado. O tema
  do sistema operacional não participa da decisão.
- `src/static/js/theme.js`, local e carregado antes do CSS, recupera somente
  `light`/`dark` da chave `cei.theme` no localStorage da origem do aplicativo.
- O botão nativo informa a ação de destino e uma região de status anuncia a
  mudança. Tab, Enter e Espaço mantêm o comportamento nativo do navegador.
- A preferência persiste nesse navegador/perfil e origem (protocolo, host e
  porta). Limpar os dados do site ou trocar de origem volta ao padrão escuro.
  Se o navegador bloquear armazenamento, a troca funciona na página, mas a
  preferência não pode sobreviver à reabertura; isso é informado ao alternar.
- Sem JavaScript, as funções de estudo continuam usando formulários normais;
  o botão fica oculto e há explicação do tema fixo escuro.
- Navegação agrupada em Estudar, Organizar e Seu espaço. A localização ativa
  usa texto, borda, contraste e `aria-current`; telas de resposta mantêm o menu
  mesmo quando a view não passa `workspace` ao template. Primeiro acesso não
  oferece cadastros de um espaço ainda inexistente.

## Limites arquiteturais

Esta decisão estende explicitamente o ADR-006 apenas quanto ao pequeno script
de aparência solicitado. Não introduz framework, bundler, dependência runtime,
HTMX, fontes remotas, chamadas de rede ou lógica de estudo no cliente. CSS próprio
e Django Templates continuam responsáveis pela apresentação; regras e segurança
permanecem no servidor.

Tokens comuns cobrem superfícies, texto, controles, foco, feedback, ações
primárias e destrutivas. Os componentes existentes recebem esses tokens sem
reorganização ampla das telas. F2 (cascata de perigo), F4 (orientação global) e
F6 (controles e erro de textarea) são tratados neste lote. F1, F3 e F5 aguardam os
lotes correspondentes.

Os testes focais de Python ficam em `tests/test_visual_foundation.py`; a lógica
local do tema é verificada por `node --test tests/theme.test.js`, com módulos
nativos e sem instalar pacotes Node. Node é usado apenas nessa verificação de
desenvolvimento, não na execução do CEI. Testes e medições não substituem a
avaliação humana do resultado visual antes do Lote 2.
