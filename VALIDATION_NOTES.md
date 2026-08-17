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
