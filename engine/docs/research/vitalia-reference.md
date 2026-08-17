# Referência externa: Vitalia Reborn

Fonte principal: [Forneck/vitalia-reborn](https://github.com/Forneck/vitalia-reborn), revisada em 17 de agosto de 2026. O repositório é tratado como **referência de arquitetura e repertório**, não como código a ser copiado para Aethernus.

| Área observada | Ideia adaptável | Decisão para Aethernus |
| --- | --- | --- |
| Comandos de jogador | Superfície ampla de informação, combate, inventário, grupo, comunicação e administração de personagem | Manter comandos canônicos em português, com aliases; implementar apenas os contratos compatíveis com o registrador assíncrono do Aethernus. |
| Raças e classes | Identidade de personagem, modificadores e progressão por arquétipo | Introduzir dados declarativos próprios, sem acoplar os IDs ou estruturas do Vitalia. |
| Skills e XP | Curvas por nível e habilidades aprendíveis | Usar progressão configurável por arquétipo e habilidades com custo, recarga e teste de proficiência. |
| Magia | Dano passa por um ponto único que valida fórmula, limites, resistência e aplicação final | Reforçar Hécate com um pipeline explícito: resolver alvo → validar custo/recarga → calcular dano → resistência → aplicar HP → registrar feedback. |
| IA de mobs | Personalidade influencia apenas escolhas deliberativas, não reações mecânicas; decisão acontece uma vez por ciclo | Implementar caçadores de recompensa com perfil, avaliação de alvo, busca por salas, combate e desistência segura; sem bloquear o loop `asyncio`. |

## Notas de IA

O Vitalia descreve uma separação útil entre reflexos e decisões: atributos de personalidade devem modular escolhas entre alternativas, não a matemática de dano ou reações emergenciais. Também recomenda aplicar a modulação somente uma vez por ciclo para evitar loops e atrasos artificiais. Em Aethernus, esse princípio será traduzido em uma máquina de estados de caçador: `patrulhar → avaliar → rastrear → caçar → recuperar → desistir`.

## Notas de magia

No Vitalia, magias ofensivas são encaminhadas por um ponto de aplicação que limita a fórmula, processa resistências e chama a rotina final de dano. Essa separação orientará a correção do Hécate, permitindo testar de forma determinística custo, alvo, dano, resistência e morte.

## Fontes

1. [Repositório Vitalia Reborn](https://github.com/Forneck/vitalia-reborn)
2. [Conscientiousness Decision Pipeline Integration](https://github.com/Forneck/vitalia-reborn/blob/master/CONSCIENTIOUSNESS_DECISION_PIPELINE.md)
