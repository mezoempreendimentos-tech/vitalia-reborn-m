# Contratos de combate, magia e criação

> **Estado:** implementado e coberto pela suíte do núcleo em 2026-08-17.

Este documento descreve a fronteira de responsabilidade entre **Angra**,
**Ares** e **Hécate**. Os catorze motores registrados em
[`../architecture.md`](../architecture.md) estão ativos; esta expansão não cria
um motor paralelo, mas fecha contratos de integração que antes eram apenas
parcialmente declarativos.

## Ares: trilha única de dano

Ares centraliza a resolução de dano físico, mágico e contínuo em
`engines/ares/damage.py`. Cada resolução informa `raw`, tipo de dano e a
telemetria auditável de absorção:

| Etapa | Regra |
| --- | --- |
| Armadura | Aplicada somente a `blunt`, `slash` e `pierce`, incluindo bônus temporários de `SpellEffect`. |
| Resistência | Soma `component.Resistance` e efeitos temporários compatíveis; corrupção de Angra reduz o total pela metade de sua intensidade, sem permitir valor negativo; o total é limitado a 80%. |
| Escudo | Consome `absorb_dice` dos efeitos compatíveis depois da resistência. |
| Resultado | Retorna dano final e as parcelas absorvidas por armadura, resistência e escudo. |

O limite de resistência preserva dano observável e evita imunidades implícitas.
Todos os consumidores, inclusive DoT mágico, usam a mesma trilha.

## Hécate: custo, contrajogo e duração

Hécate continua dono de custo de mana, recarga, codex e expiração de
`SpellEffect`. Antes de verificar mana e recarga, o motor bloqueia conjuradores
com `component.States.silenced`. Efeitos de dano, resistência, escudo e
modificadores persistem no `TagStore`, sofrem tick-down no motor e delegam a
aplicação de dano a Ares.

Assim, silêncio é contrajogo explícito; resistência e escudo reduzem dano por
tipo; e a persistência dos efeitos acompanha o estado vivo da personagem.

## Angra: telemetria e corrupção ambiental

Angra mantém coleta, esfolamento e forja síncronos para não comprometer o
inventário. Após um resultado `ok`, os comandos emitem eventos normalizados
para o barramento por `Angra.emit_result()`:

| Evento | Origem | Dados úteis |
| --- | --- | --- |
| `gather_success` | Coleta confirmada | ator, material, quantidade, XP, recurso restante |
| `skin_success` | Esfolamento confirmado | ator, materiais e XP |
| `craft_success` | Forja confirmada | ator, receita, produtos e XP |

Eventos nunca alteram retroativamente o resultado de inventário. Eles são a
superfície estável para Moiras, objetivos futuros, telemetria e UI.

Recursos públicos podem declarar `angra_corruption` com `amount`,
`duration_seconds` e `source`. Após uma coleta confirmada, o comando publica
`angra_corruption_apply`; Angra persiste o estado em
`component.AngraCorruption.*`, marca `component.States.corrupted` e emite
`angra_corruption_applied`. A **Coroa de Khar** contém o primeiro risco
ambiental declarativo dessa trilha. A cada tick, o motor remove estados
expirados. Ares lê a intensidade persistida e reduz resistências elementais de
forma auditável, sem transformar a corrupção em vulnerabilidade negativa.

## Status web e persistência

`PlayerSession` salva as tags vivas em JSON atômico e inclui em
`OSC 9;AET_STATUS` o campo `systems.combat`. O contrato contém estados ativos
(`silenced`, `stunned`, `corrupted`, entre outros), corrupção projetada sem
dados internos de inventário, e uma projeção segura de efeitos
persistentes (`id`, ticks restantes, tipo de dano e modificador). A bridge
repasse esse frame ao navegador sem alterar a saída ANSI do terminal.

## Verificação

As proteções são verificadas por testes de resistência permanente + temporária,
escudo, silêncio, corrupção com expiração, evento ambiental de Angra,
regressão do núcleo e smoke multiplayer.
Os comandos atuais estão em [`../development.md`](../development.md).
