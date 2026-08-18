# Contratos ambientais e de pós-vida — 2026-08-18

> **Objetivo.** Este documento fixa os contratos operacionais de Tláloc, Jörð, Interactions e Izanami após a entrega de microclimas, ecologia sazonal e pós-vida jogável. A fonte executável permanece em `engine/src/`; este texto descreve as invariantes que manutenção e novas zonas devem preservar.

## Clima local e ecologia

Tláloc calcula o tempo por sala a cada pulso, agrupando a topologia por zona e setor. Em Valedouro, dique, mercado, ofícios, muralha, docas e baixo distrito recebem avaliações independentes. O motor atualiza `Environment.weather` na própria sala, publica o mapa completo em `tlaloc.zone_weather` e emite `zone_weather_changed`. Não é permitido que uma interface ou motor consumidor deduza o clima de uma única sala como se fosse global.

Jörð é o integrador do ecossistema. Depois de publicar a fotografia `jordh.calendar`, ele lê o mapa de Tláloc e chama `Interactions.apply_zone_weather()` com a associação sala–clima. No mesmo ciclo, passa a estação canônica e `harvest_multiplier` para `Interactions.apply_seasonal_ecology()`. O caminho legado por clima único permanece apenas como fallback quando nenhum mapa zonal é publicado.

| Fonte | Estado publicado | Consumidor | Garantia funcional |
| --- | --- | --- | --- |
| Tláloc | `Environment.weather` por sala e `tlaloc.zone_weather` | Jörð e Interactions | Distritos podem ter clima distinto no mesmo tick. |
| Jörð | `jordh.calendar.influences` | Interactions, Hécate, Angra e Citadel | Estação e luas são calculadas uma vez e compartilhadas. |
| Interactions | Recursos por nó, sala e zona | Coleta e regeneração | Clima local e estação influenciam rendimento sem acumular multiplicadores entre ticks. |

## Izanami: corpo, alma e retorno

Na morte de uma personagem, Izanami guarda os pertences no cadáver persistente, ancora o corpo no **Santuário das Três Chamas** (`R010101020016`) e cria o estado `Ghost`. A sessão acompanha o evento `ghost_entered` e passa a operar no **Portal das Almas** (`R010101000001`), dentro da zona especial `01/01/01/00`. A alma não carrega o inventário corporal. Quando retorna, Izanami restaura o inventário salvo, repõe uma fração segura de vitalidade e coloca a personagem no templo.

A Zona das Almas contém portal, sete câmaras de caça e o Limiar do Retorno. Almas errantes NPC podem conceder esferas ao serem derrotadas por uma alma de personagem. Seus tipos, salas de origem, demora de retorno e intenções de patrulha ou perseguição são declarados no manifesto de spawn; Izanami somente agenda e materializa os contratos no tick já existente. Ressurreição pode ocorrer automaticamente ao vencer `ghost_duration_ticks` ou por `ressuscitar <nome-ou-id>` no templo.

O comando `ressuscitar` não contém uma magia embutida. Ele descobre o único efeito de Hécate cujo campo declarativo `spiritual_effect` é `resurrection`, emite o `cast_attempt` habitual e deixa Hécate validar custo, alvo, local, conhecimento e efeito. Izanami consome o `spell_cast` resultante e efetiva o retorno; portanto, novos ritos podem ser criados, balanceados ou revogados no catálogo sem alterar o motor nem o comando.

| Evento | Origem | Efeito na sessão ou no mundo |
| --- | --- | --- |
| `death` | Ares | Izanami separa corpo e alma. |
| `ghost_entered` | Izanami | A sessão muda para a Zona das Almas. |
| `soul_sphere_acquired` | Izanami | O legado é atualizado e notificado. |
| `resurrection` | Izanami | Corpo, inventário e posição no templo são restaurados. |

## Legado das esferas

Cada personagem possui três slots persistidos em `live/izanami/souls/<entity_id>.json`. Uma esfera repetida evolui até o grau três; depois disso, o mesmo tipo não amplia mais o efeito. O armazenamento é atômico pelo helper de estado vivo e o legado sobrevive a mortes e reconexões.

| Esfera | Efeito na próxima vida | Graus 1 / 2 / 3 |
| --- | --- | --- |
| Força | Dano físico | 5% / 8% / 12% |
| Resistência | Vida máxima | 5% / 8% / 12% |
| Éter | Mana máxima | 5% / 8% / 12% |
| Velocidade | Redução de recarga | 5% / 8% / 12% |
| Coleta | Rendimento de coleta | 5% / 8% / 12% |
| Forja | Chance de qualidade superior | 5% / 8% / 12% |
| Sorte | Raridade de drops | 1% / 2% / 3% |
| Cura | Eficácia de cura | 5% / 8% / 12% |
| Coragem | Resistência à corrupção | 5% / 8% / 12% |
| Sabedoria | Experiência recebida | 5% / 8% / 12% |

Os valores não são apenas informativos. `get_sphere_bonuses()` é a leitura canônica e sem escrita do legado: Ares a consulta para dano físico e cura; Hécate para recarga; Angra para coleta, raridade, qualidade de forja e resistência à corrupção; e os módulos de personagem e perícia para experiência. Resistência e Éter são aplicadas somente na reconstrução da próxima vida por Izanami, preservando o contrato de que a evolução espiritual não altera retroativamente o corpo que morreu.

## Comandos, telemetria e validação

O terminal disponibiliza `alma`, `esferas` e `ressuscitar`. O frame `AET_STATUS` publica `systems.soul` com flag de ghost, sala espiritual, expiração, ciclos restantes, três slots e bônus agregados. A interface web exibe a aba **Alma** somente enquanto `isGhost` estiver ativo e retorna automaticamente a pessoa à aba de status quando o corpo é reatado.

| Verificação | Resultado registrado nesta entrega |
| --- | --- |
| Regressões Python `engine.tests.test_world_expansion` | 40 testes aprovados. |
| Smoke multiplayer | Duas identidades concorrentes aprovadas. |
| Vitest | 18 testes aprovados. |
| TypeScript e build de produção | Aprovados. |
