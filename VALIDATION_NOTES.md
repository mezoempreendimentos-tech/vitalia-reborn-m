# Validação visual — criação de personagem

Em 17 de agosto de 2026, o fluxo autenticado de `/jogar` foi verificado em viewport desktop de 1280×720 e mobile de 375×812.

| Verificação | Resultado |
| --- | --- |
| Composição desktop | A narrativa inicial, o formulário, as opções de herança e as vocações ficaram visíveis sem sobreposição. |
| Hierarquia visual | As escolhas selecionadas possuem contraste próprio e o CTA continua reconhecível. |
| Responsividade mobile | A composição muda para uma coluna, mantém o texto legível, as opções tocáveis e o CTA acessível ao final do formulário. |
| Tema | A paleta escura, os acentos ouro/ciano e a tipografia narrativa mantêm a linguagem visual do terminal Aethernus. |

As capturas repetidas após a integração da árvore progressiva e dos filtros de placar preservaram a tela de criação como porta de entrada autenticada. Em desktop, a composição em duas colunas mantém o formulário e a narrativa inteiramente visíveis. Em mobile, as escolhas de herança e vocação refluem para uma única coluna, e o botão de confirmação continua ao alcance após as opções.

O smoke concorrente também abriu duas identidades web com heranças e vocações distintas e confirmou que cada frame de status contém a árvore de vocação correspondente, incluindo o nó inicial desbloqueado. Essa verificação cobre o contrato que alimenta a interface de vocação após a criação.

## Validação visual — círculos cooperativos

Em 17 de agosto de 2026, a rota local de inspeção `/_ui/gameplay-panels` confirmou em desktop de 1280×900 e mobile de 375×812 a composição conjunta de vocação, contratos e círculos cooperativos. A rota usa exclusivamente estado de inspeção e não executa ações persistentes.

| Verificação | Resultado |
| --- | --- |
| Hierarquia desktop | A árvore, a mesa de recompensas e o painel de círculo mantêm áreas separadas, leitura vertical clara e estados de contrato distinguíveis. |
| Grupo cooperativo | Código copiável, capacidade, liderança, presença conectada/afastada e contrato compartilhado permanecem legíveis sem competir com o terminal. |
| Responsividade mobile | Os três painéis refluem para uma coluna; filtros, código, nomes e ações preservam legibilidade e áreas de toque adequadas. |
| Segurança da inspeção | Os controles de criação, saída, abertura e resgate são suprimidos ou desabilitados na rota local; nenhum perfil, contrato ou grupo é alterado. |

As suítes confirmaram ainda a persistência de duas identidades no mesmo grupo, o bloqueio de resgate concorrente, o crédito para as integrantes no placar e a transferência de liderança após a saída da líder.
