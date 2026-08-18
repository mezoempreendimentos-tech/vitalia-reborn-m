# Qualidade de itens de Angra

Angra atribui qualidade a **instâncias** de item; o VNUM, a receita, os materiais e a proveniência continuam sendo a identidade do conteúdo. A qualidade ajusta somente os atributos-base declarados pela receita ou objeto, deixando efeitos vindos de ingredientes rastreáveis.

| Qualidade | Chance normal | Multiplicador | Spawn | Fabricação |
| --- | ---: | ---: | --- | --- |
| Comum | 50% | 1,00× | Sim | Sim |
| Incomum | 35% | 1,10× | Sim | Sim |
| Raro | 10% | 1,25× | Sim | Sim |
| Épico | 4,6% | 1,50× | Sim | Sim |
| Lendário | 0,4% | 2,00× | Sim | Sim |
| Obra-prima | tentativa crítica exclusiva de forja | 2,50× | Nunca | Sim, uma vez por receita |
| Divino | não rolável | 3,50× | Nunca | Somente evento administrativo |

As cinco probabilidades normais somam 100%. A Obra-prima é uma tentativa adicional de forja, antes da rolagem normal, e seu registro é atômico em `live/angra/masterpieces.json`. O primeiro resultado válido grava VNUM da receita, identificador e nome do criador — jogador ou NPC — e o identificador da instância; novas tentativas para a mesma receita retornam à tabela normal.

Itens Divinos não são resultado de spawn, coleta ou comando de fabricação. A concessão exige uma fila administrativa de evento e fica marcada com proveniência administrativa. Isso torna a categoria uma premiação controlada, auditável e impossível de obter por repetição de chance.

O comando de inventário e a inspeção mostram a qualidade e, quando aplicável, a autoria. A telemetria persiste os metadados no estado da personagem para que reconexões não reduzam um item a seu VNUM de origem.
