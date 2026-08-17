# Validação visual — vocação e recompensas

Em 17 de agosto de 2026, os painéis de vocação e recompensas foram inspecionados em uma rota local de validação que não cria personagem, contrato, pontos ou dados de usuário.

| Viewport | Resultado observado |
| --- | --- |
| Desktop 1280×720 | A árvore e a mesa de recompensas ocupam duas colunas equilibradas. Os nós despertos, o nó bloqueado, os pré-requisitos, os contratos e os três filtros do placar permanecem legíveis sem colisão. |
| Mobile 375×812 | Os painéis refluem para uma coluna. Os cards mantêm área de toque, os filtros ficam empilhados e o estado vazio do placar continua visível no fim do fluxo. |

> A rota `/_ui/gameplay-panels` existe somente em desenvolvimento. Ela reutiliza os componentes reais e dados de demonstração estáticos de vocação/contratos para inspeção visual, sem expor a rota em produção nem fabricar atividade de jogadores.
