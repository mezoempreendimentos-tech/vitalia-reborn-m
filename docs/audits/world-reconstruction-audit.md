# Auditoria de reconstrução do mundo

**Status:** em andamento. Este registro separa os contratos recuperados das escolhas novas que ainda dependem de reconstrução.

## Fontes auditadas

| Fonte | Papel na auditoria | Achado relevante |
|---|---|---|
| Backup local `Aethernus - Minimax.backup-20260817-1410.zip` | Desenho original preservado antes da sincronização | `ARCHITECTURE.md` define o namespace VNUM, os blueprints por zona e o manifesto de spawn. |
| `mezoempreendimentos-tech/vitalia-reborn-m` | Repertório de referência do usuário | Mantém o mundo Vitalia em arquivos separados de salas (`.wld`), objetos (`.obj`), mobs (`.mob`), zonas (`.zon`) e lojas (`.shp`). |
| `engine/data/world/world_manifest.json` | Implementação atual do Aethernus | Distribui as vinte zonas entre caminhos `01/02/*/*` e `01/03/*/*`, contrariando a necessidade de concentrá-las na mesma região ou, no mínimo, no mesmo continente. |

## Contrato VNUM recuperado

> `VNUM = <TIPO><MM><CC><RR><ZZ><NNNN>`

O contrato original estabelece um tipo de entidade seguido por Mundo, Continente, Região, Zona e identificador local, sempre com dois dígitos para cada nível geográfico e quatro para a entidade. A árvore de arquivos deve espelhar exatamente `MM/CC/RR/ZZ`.

| Campo | Significado | Contrato de autoria |
|---|---|---|
| `MM` | Mundo | Rege tempo, estações e regras globais. |
| `CC` | Continente | Delimita cartografia e variações continentais das estações. |
| `RR` | Região | Representa país, macroclima e identidade regional. |
| `ZZ` | Zona | Define a área jogável de microclima, cidade, ruína, mata ou pântano. |
| `NNNN` | Entidade | Numera salas, mobs, objetos, materiais, receitas e nós dentro da zona. |

O alfabeto original reserva `R` para salas, `M` para mobs, `O` para objetos, `A` para materiais, `E` para receitas, `N` para nós e `S` para habilidades. NPCs continuam sendo mobs com flags, não um novo tipo VNUM.

## Regras de conteúdo recuperadas

Os blueprints são imutáveis e vivem em `data/`; o estado dinâmico é separado em `live/`. Cada zona contém manifesto, salas, mobs, objetos, materiais, receitas e nós. O arquivo `zone.json` centraliza spawns; blueprints de mobs e nós não devem duplicar uma sala de origem.

Os materiais do desenho original possuem VNUM `A`, nome localizado, categoria, efeitos, descrição e papel de recurso. As receitas possuem VNUM `E`, ingredientes identificados, quantidades, estação/ferramenta e produto. A reconstrução deve manter essa cadeia econômica: recurso coletável → material funcional → receita declarativa → objeto útil, sem nomes ou funções desconectados do mundo.

## Falhas a corrigir

1. Reorganizar as vinte zonas em uma cartografia única, começando por `01/01/01/01` a `01/01/01/20` caso a região inaugural seja escolhida como eixo de implantação.
2. Restaurar a semântica de materiais, receitas, nós e flags declarada pelo desenho original, usando Vitalia como padrão de densidade, ecologia e encadeamento entre salas, mobs e objetos.
3. Reescrever as descrições de sala, mob e recurso com pistas de lore contextual, em vez de nomes soltos ou efeitos sem função econômica.
