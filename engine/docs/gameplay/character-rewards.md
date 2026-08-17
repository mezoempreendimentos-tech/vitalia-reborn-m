# Criação, vocações e recompensas

O primeiro acesso autenticado cria somente uma identidade técnica de personagem. A entrada no mundo permanece bloqueada pela interface até que o jogador confirme um nome, uma herança e uma vocação. A confirmação persiste as escolhas no perfil vinculado ao OAuth e a bridge as injeta no handshake para que o núcleo Python aplique os modificadores ao personagem persistente.

| Sistema | Fonte de verdade | Atualização |
| --- | --- | --- |
| Criação de personagem | `characterProfiles` | Mutação autenticada antes da primeira sessão |
| Árvore de vocação | Catálogo de `heritage.py` e estado do personagem | Status WebSocket após cada comando |
| Contratos | Tabelas de contratos e aceitações | Consulta autenticada e conclusão verificada no motor |
| Placar | Aceitações concluídas e recompensas recebidas | Consulta pública, ordenada por pontos |

Os contratos miram caçadores de recompensa controlados por Athena. Quando um jogador derrota um caçador, Athena grava uma prova de conclusão de baixa frequência no estado vivo do mundo. A API valida a prova contra uma aceitação aberta antes de liberar a recompensa e atualizar o placar. A interface não cria conclusões de forma autônoma.
