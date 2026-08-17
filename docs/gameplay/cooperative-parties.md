# Círculos cooperativos

O Aethernus agora permite formar **círculos de expedição** para até quatro personagens. O sistema é persistente por conta, exige que cada personagem tenha concluído sua criação e mantém uma liderança explícita para evitar disputas de autorização.

| Ação | Regra de servidor |
| --- | --- |
| Criar círculo | A personagem criada torna-se liderança e recebe um código hexadecimal de oito caracteres. |
| Entrar | Uma personagem só pode pertencer a um círculo ativo; a capacidade máxima é quatro. |
| Sair | Saída é bloqueada enquanto existir contrato cooperativo não resgatado; ao sair a liderança, a integrante seguinte assume. |
| Abrir contrato | Apenas a liderança pode abrir um contrato e o grupo precisa ter ao menos duas integrantes. |
| Resgatar | Qualquer integrante pode apresentar uma prova de vitória; o crédito e o cobre são concedidos a todas as integrantes registradas no momento do resgate. |

> O resgate cooperativo usa uma transição atômica de `accepted` para `claiming`. Assim, duas tentativas simultâneas não conseguem consumir a mesma prova nem distribuir a mesma recompensa duas vezes.

## Interface

A aba **Grupo** da sessão web mostra o código compartilhável, a lotação, a liderança, o estado de presença das integrantes e os contratos em aberto. A presença é atualizada a cada dez segundos a partir das sessões ativas da bridge, sem interferir no terminal do MUD.

O painel de contratos pessoais também assinala quando um contrato já está ativo para o círculo. Isso impede que a interface ofereça uma ação pessoal que o servidor recusaria por conflito de escopo.

## Persistência

As tabelas `parties`, `partyMembers` e `partyBountyClaims` preservam grupos, membros e contratos cooperativos. A associação de membro é única por usuário e a combinação de grupo e contrato também é única. As migrations `0003_flashy_thundra.sql` e `0004_regular_meteorite.sql` aplicam o modelo e a contagem atômica de capacidade.

## Validação

O marco foi coberto por testes de rotas, integração com banco real para duas identidades, tentativa de resgate concorrente, crédito compartilhado, troca de liderança, tipagem, build, núcleo Python e smoke multiplayer. A composição dos painéis foi inspecionada em desktop e mobile; os detalhes estão em [`../validation/character-and-party-flows.md`](../validation/character-and-party-flows.md).
