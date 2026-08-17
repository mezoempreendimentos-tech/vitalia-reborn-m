# Matriz de adaptação — Vitalia Reborn para Aethernus

Este documento registra uma **adaptação de repertório**, não uma cópia de código, dados ou identidade do Vitalia Reborn. As ideias foram remodeladas para os contratos de eventos, componentes, VNUMs, persistência e comandos em português do Aethernus.

| Domínio do repertório | Adaptação entregue no Aethernus | Validação |
| --- | --- | --- |
| Raças | `Herança` declarativa persistida por personagem, com atributos, afinidade e modificadores. | O perfil de personagem preserva a herança entre sessões. |
| Classes | `Vocação` de combate, arcana ou sobrevivência, com skills iniciais e progressão própria. | Comandos de perfil e treino retornam o estado real da personagem. |
| Curva de XP | Curva crescente centralizada em `character.py`, usada por progressão e recompensas de combate. | Testes do núcleo e smoke multiplayer confirmam a progressão sem múltiplos níveis indevidos. |
| Skills | Catálogo de combate, sobrevivência e vocação, com proficiência, uso e recarga. | `skills`, `treinar` e golpes de vocação foram integrados ao registrador sem placeholders. |
| Comandos | `score`, `herança`, `vocação`, `skills`, `treinar`, `caçadores` e comandos de combate foram incorporados ao domínio de personagem. | O conflito do comando `skills` com um stub de Hécate foi removido. |
| IA de mobs | Athena executa caçadores de recompensa: seleciona alvo por nível, encontra rota por exits, persegue, engaja e aumenta rank/vida após uma vitória. | Teste dedicado cobre perseguição entre salas, evento de ataque e evolução do caçador. |
| Hécate | Conjuração ofensiva escolhe um hostil local se não houver alvo explícito; o escopo é expandido para área e o dano/DoT chega a Ares. | Teste determinístico comprova redução de HP do alvo sem ferir o caster. |
| Interface web | Frames de status levam herança, vocação, skills, economia, quests, facções, mutações e ciclo temporal; o terminal tem a aba Sistemas. | Prévia autenticada confirmou a sessão viva e o painel de personagem. |

## Decisões de compatibilidade

1. **O Aethernus continua usando seu próprio Hécate.** Nenhum sistema externo substitui a magia procedural por verbos, elementos e escopo.
2. **Identidade é declarativa e persistida por personagem.** Herança e vocação pertencem ao componente de personagem, não ao navegador.
3. **A IA é determinística e cooperativa.** Nenhuma decisão usa operação bloqueante, chamadas externas ou laços sem limite; a avaliação ocorre em intervalos de tick.
4. **Os VNUMs continuam sendo a fonte de identidade de entidades de mundo.** Caçadores recebem VNUM/instância própria e as rotas são resolvidas pelas exits já carregadas.
5. **O Limbo não participa da progressão.** Cenários de teste podem invocar sistemas, mas caçadores, XP e criação normal começam nas zonas públicas.

## Correção aplicada em Hécate

O pipeline ofensivo agora reconhece entidades runtime e não exige que o jogador conheça o identificador interno do mob. Uma conjuração como `lançar ignis` procura o primeiro hostil vivo na sala; o uso explícito continua possível com `lançar ignis alvo <nome>`. O resultado só consome mana depois que o alvo é validado. Para escopos de sala, Hécate expande a lista de entidades e Ares aplica dano e DoT a cada alvo elegível.

As salvaguardas marcadas como `save_negates` agora interrompem a aplicação do efeito em Ares e emitem `spell_resisted`, em vez de apenas informarem uma defesa no payload e ainda causarem dano. A regressão de alvo, dano e autoproteção do caster é coberta por um teste determinístico. A tabela de resistências permanece no ponto único de cálculo de dano de Ares, preservando o contrato de herança e demais modificadores já existentes.

## Proveniência

O repertório funcional foi estudado no repositório público [Vitalia Reborn][1]. Aethernus não reutiliza seu código, dados, texto ou identidade: as adaptações foram reescritas sobre os próprios eventos, componentes, VNUMs e comandos do Aethernus.

[1]: https://github.com/Forneck/vitalia-reborn "Forneck/vitalia-reborn"
