# Auditoria de referência: Midgaard e Valedouro

**Referência local:** `/home/ubuntu/reference-vitalia-reborn`, revisão `6143ed73`.

## Achados relevantes

| Aspecto | Midgaard no Vitalia | Estado anterior de Valedouro | Decisão de reconstrução |
|---|---|---|---|
| População | Arquétipos recorrentes distribuídos por ruas e edifícios, com guardas, sentinelas, moradores, atendentes, cães e criaturas menores. | Dezoito blueprints, predominantemente pessoas com nomes próprios e uma presença hostil isolada. | Criar arquétipos civis, de patrulha, de comércio, animais e vermes, com nomes comuns e distribuição por distrito. |
| Segurança | Pacificadores e sentinelas repetidos nas rotas urbanas; a segurança comunica ordem em vez de hostilidade genérica. | A cidade declara guardas, mas não tinha grupos recorrentes nas vias de acesso. | Guardas passam a ser neutros e patrulham portões, praça, mercado, docas e muralhas. |
| Vida cotidiana | Padeiro, merceeiro, mestres de classe, garçons, zelador, vendedor de jornais, animais domésticos e serviços de cidade. | Serviços existiam como personagens singulares, mas a prosa das salas não se materializava em população. | Preservar figuras de liderança e adicionar população ambiental compatível com cada serviço. |
| Ameaça inicial | A zona urbana não substitui progressão por agressão; riscos vivem em masmorras, limites e situações explícitas. | A população não deixa clara a separação entre vida urbana, presas e inimigos. | Ratos, cães e aves não iniciam combate. Ameaças de rua só entram em contratos, eventos ou zonas externas. |
| Classe | Sete opções explícitas: Mago, Clérigo, Ladrão, Guerreiro, Druida, Bardo e Ranger. | Cinco vocações abstratas sem ancoragem reconhecível para jogador de MUD. | Adotar sete classes legíveis, mantendo habilidades existentes do núcleo e árvores declarativas de três graus. |
| Raça | O repertório consultado não oferece um fluxo de raça jogável equivalente. | Quatro heranças inventadas e pouco reconhecíveis. | Adotar espécies de fantasia clássica, com bônus modestos e sem invalidação de qualquer classe. |

## Contratos implementáveis

O VNUM continua sendo a identidade do *blueprint*. Um mesmo blueprint pode originar múltiplas entidades de execução: cada cópia recebe identificador de instância determinístico, preserva o VNUM de origem nos componentes e pode ser encontrada pelos nomes e aliases do arquétipo. Isso permite que `guarda`, `cidadão` e `rato` existam em mais de uma sala sem copiar o desenho de combate ou o texto de lore.

As figuras já existentes de Valedouro permanecem como lideranças raras e legíveis. A população comum deve preencher o mundo entre elas: patrulhas, trabalhadores, comerciantes, aprendizes, viajantes, animais e fauna de esgoto. A neutralidade é a regra dentro da cidade; hostilidade somente aparece quando a própria entrada de spawn declara um contexto de risco.

No cliente, a sessão deve ocupar uma única altura de viewport em telas de mesa. O terminal e os painéis laterais passam a ter rolagem interna independente, enquanto controles e contexto espacial ficam fixos dentro da janela de jogo.
