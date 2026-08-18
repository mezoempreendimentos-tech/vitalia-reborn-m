# Documentação do núcleo Aethernus

Esta documentação descreve o runtime Python/Yggdrasil: **15 motores**, vinte zonas públicas, Limbo exclusivo para teste e estado vivo JSON atômico por personagem e por cidade. Ela complementa a documentação da camada web em [`../../docs/README.md`](../../docs/README.md).

| Área | Documento | Conteúdo |
| --- | --- | --- |
| Releases | [Changelog do projeto](../../docs/changelog.md) | Marcos da bridge, mundo, progressão, Valedouro, calendário, qualidade e documentação. |
| Arquitetura | [Constituição do Yggdrasil](architecture.md) | Visão, topologia, runtime, eventos, VNUMs, persistência e decisões. |
| Desenvolvimento | [Guia do desenvolvedor](development.md) | Execução isolada e integrada, testes, smoke multiplayer, motores e manutenção. |
| Gameplay | [Criação, vocações e recompensas](gameplay/character-rewards.md) | Fluxos e contratos de progressão da personagem. |
| Gameplay | [Combate, magia e criação](gameplay/combat-engines.md) | Contratos de mitigação, efeitos, telemetria e status de Angra, Ares e Hécate. |
| Gameplay | [Fabricação por categorias](gameplay/crafting-categories.md) | Ingredientes interzonais, slots, proveniência e composição de efeitos. |
| Gameplay | [Receitas e estilos de fabricação](gameplay/crafting-recipes-and-styles.md) | VNUMs `E`, cobertura de objetos fabricáveis, multiplicadores e escolas de ofício. |
| Gameplay | [Exemplos da Marca de Sarn](gameplay/sarn-content-examples.md) | Receita, material, objeto e mob canônicos do catálogo reconstruído. |
| Mundo vivo | [Valedouro](design/cidadela-viva.md) | Contrato de cidade-base, logística, governo Alpha, obras, hordas e recuperação offline. |
| Mundo vivo | [Calendário de Aetherion](design/calendario-de-aetherion.md) | Treze meses, sete estações, duas luas, efeitos e recuperação do relógio. |
| Gameplay | [Qualidade de itens](gameplay/qualidade-de-itens.md) | Chances, bônus, autoria única de Obra-prima e concessões Divinas. |
| Operação | [Regência do Mundo](../../docs/operations/regencia-do-mundo.md) | Painel protegido para motores, qualidade e premiações administrativas. |
| Planejamento | [Expansão do mundo](planning/world-expansion.md) | Catálogo e escopo das vinte zonas públicas. |
| Mundo | [Cartografia de Aetherion](world/cartografia-de-aetherion.md) | Contrato Mundo → Continente → Região → Zona, Marca de Sarn e regras de conteúdo. |
| Qualidade | [Cobertura dos motores](quality/engine-coverage.md) | Matriz de testes e responsabilidades dos motores. |
| Qualidade | [Auditoria de motores — 2026-08-18](quality/motor-audit-2026-08-18.md) | Inventário dos 15 motores, lacunas comprovadas e prioridade de implantação. |
| Qualidade | [Ecologia e pós-vida — 2026-08-18](quality/world-ecology-afterlife-2026-08-18.md) | Contratos de microclima, pressão sazonal, almas, esferas e ressurgimento. |
| Pesquisa | [Adaptação Vitalia](research/vitalia-adaptation.md) | Decisões de compatibilidade com Vitalia Reborn. |
| Pesquisa | [Referências Vitalia](research/vitalia-reference.md) | Notas de pesquisa que embasaram a adaptação. |

> O [`../README.md`](../README.md) é o ponto de entrada para executar e jogar o núcleo. No modo isolado, o Telnet usa a porta `4000`; na aplicação web, a bridge usa `4010` internamente e o navegador usa WebSocket autenticado.
