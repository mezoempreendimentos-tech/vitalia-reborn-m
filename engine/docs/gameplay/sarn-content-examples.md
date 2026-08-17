# Exemplos de conteúdo — Marca de Sarn

Este documento registra quatro peças reais do catálogo `01/01/01`, úteis como referência de autoria e como prova do contrato entre cartografia, economia e ecologia.

| Tipo | Identificador | Exemplo | Função em jogo |
| --- | --- | --- | --- |
| Receita | `E010101020001` | **Kit de vigia** | Receita de ofício do Portão de Brasa. |
| Receita-modelo | `E010101020002` | **Espada Longa de Sarn** | Arma de cinco barras, madeira, couro, gema e estilos. |
| Material | `A010101040002` | **Cera de abelha** | Reagente da Feira das Sete Amarras. |
| Objeto | `O010101020001` | **Kit de vigia** | Provisão fabricada e empilhável. |
| Mob | `M010101020002` | **Cobrador sem brasão** | Ameaça hostil de baixa progressão no Portão de Brasa. |

## Receita: kit de vigia

O registro `E010101020001` produz `O010101020001` na estação `sarn-station-02` com a ferramenta `workknife`. O alias histórico `sarn_02_oficio` permanece apenas para carregar estados antigos. Ele pede um recurso **primário** da categoria `wood`, um recurso **secundário** da categoria `reagent` e um **ligante** também da categoria `reagent`. Os três slots aceitam materiais de qualquer zona; a procedência é mantida no item como metadado, mas não restringe a escolha.

O efeito técnico da receita é `hp_bonus: 2`. Os efeitos dos ingredientes são somados de maneira ponderada: `1,0` no primário, `0,5` no secundário e `0,25` no ligante. Assim, uma madeira defensiva, uma resina curativa e uma cera impermeabilizante podem produzir variações do mesmo kit sem exigir que todos os insumos venham do Portão de Brasa.

## Receita-modelo: espada longa com estilos

`E010101020002` produz `O010101020003`, a **Espada Longa de Sarn**. Ela exige cinco unidades de `metal`, uma de `wood`, uma de `leather` e uma de `gem`; cada categoria pode vir de qualquer zona. O padrão `sarn_standard` está sempre disponível. Ao estudar `O010101020005`, o jogador aprende `elfic_longblade`, que multiplica `damage`, `armor_penetration` e `magic`, concede precisão e registra a forma élfica no nome, na descrição e nos metadados do item.

## Material: cera de abelha

`A010101040002`, a **cera de abelha**, é um `reagent` com `water_resist: 1`, qualidade `1`, peso `1` e valor `12`. Sua origem é a zona `04`, **Feira das Sete Amarras**, e suas tags incluem `sarn.zone.04` e `resource.reagent`. A origem explica a disponibilidade e o lore do material; uma receita de outra zona pode utilizá-lo normalmente se pedir um reagente.

## Objeto: kit de vigia

`O010101020001`, o **kit de vigia**, é uma `provision` empilhável do Portão de Brasa. Seu blueprint fornece `hp_bonus: 2`, peso `1`, valor `22` e as tags `crafted` e `sarn.zone.02`. Quando fabricado, ele também carrega os efeitos compostos e a lista dos materiais efetivamente usados, permitindo que duas unidades do mesmo blueprint tenham propriedades rastreáveis diferentes.

## Mob: cobrador sem brasão

`M010101020002`, o **cobrador sem brasão**, ocupa o Portão de Brasa como antagonista de entrada. Está no nível `3`, tem `60` de vida e concede `19` de XP. As flags `aggressive: true` e `is_hostile: true`, junto das tags `sarn`, `hostile` e `zone.02`, permitem que os sistemas de combate e IA o tratem como encontro hostil. Sua descrição — “Ele chama de pedágio o que os outros chamam de extorsão.” — oferece uma pista de lore sem explicar toda a disputa de Sarn.
