# Documentação do Aethernus

Este diretório concentra a documentação do produto web e separa arquitetura, sistemas jogáveis e evidências de validação. A documentação do núcleo Python permanece em [`../engine/docs/README.md`](../engine/docs/README.md), incluindo a topologia de 15 motores, vinte zonas públicas, persistência de personagem e cidade, e protocolo de status.

| Área | Documento | Conteúdo |
| --- | --- | --- |
| Releases | [Changelog](changelog.md) | Histórico detalhado dos checkpoints e marcos arquiteturais recentes. |
| Arquitetura | [Experiência web](architecture/web-experience.md) | Relação entre OAuth, bridge Node.js, WebSocket, terminal e núcleo Python; consulte também o [guia operacional do núcleo](../engine/docs/development.md). |
| Gameplay | [Círculos cooperativos](gameplay/cooperative-parties.md) | Grupos, liderança, contratos compartilhados e regras de resgate. |
| Mundo vivo | [Valedouro](../engine/docs/design/cidadela-viva.md) | Cidade-base de 48 salas, logística, Alphas, obras, segredos condicionais e recuperação local determinística. |
| Mundo vivo | [Calendário de Aetherion](../engine/docs/design/calendario-de-aetherion.md) | Treze meses, sete estações, duas luas, clima e efeitos persistentes do mundo. |
| Operação | [Regência do Mundo](operations/regencia-do-mundo.md) | Controles administrativos protegidos para motores, qualidade e premiações de evento. |
| Validação | [Criação e grupos](validation/character-and-party-flows.md) | Evidências responsivas e de protocolo para criação, vocação e cooperação. |
| Validação | [Painéis](validation/panels.md) | Inspeção visual de vocação, contratos e placar. |

> Documentos de produto devem ser incluídos neste índice e organizados pelo domínio a que pertencem. Relatórios de teste e captura visual ficam em `validation/`; regras de sistemas jogáveis ficam em `gameplay/`. Regras de runtime, comandos de execução e contratos de motores pertencem a `engine/docs/`.
