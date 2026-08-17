# Yggdrasil — Constituição da Arquitetura

> Documento de referência do projeto. Toda decisão de design vive aqui.
> Decisões são debatidas antes de virarem código, e este documento é atualizado
> para refletir os acordos. Em caso de dúvida, este doc prevalece.
>
> **Última sincronização:** 2026-08-17 (expansão web, progressão persistida, grupos cooperativos e contratos ampliados de combate)
> **Versão declarada do núcleo:** `0.2.0` (ver `pyproject.toml`)
> **Status atual:** Yggdrasil executa **14 motores** configurados, **20 zonas públicas** com 80 salas e Limbo reservado a testes. A sessão web persiste o estado vivo da personagem em JSON atômico e publica frames de status estruturado para a bridge.

---

## 0. Como ler este doc

- **§1 Visão** — os 8 pilares, anti-pilares, audiência, "great session". Não muda.
- **§2 Escopo** — o que está dentro e fora da v0.1.
- **§3 Topologia** — filesystem real, VNUM, alfabeto de tipos, persistência.
- **§4 Runtime** — TICK, barramento, tags, schema de evento, exemplo end-to-end.
- **§5 Decisões** — o que está aberto vs o que já foi decidido.
- **§6 Glossário** — termos pra quem chega agora.
- **§7 Changelog** — tabela enxuta versão→entregável.
- **§8 Histórico narrativo** — diário de bordo (curto, só o que importa).

O catálogo de runtime dos **motores** (quem é carregado e com qual
configuração) vive em `src/yggdrasil/engines.toml`; a matriz de
responsabilidades e cobertura está em [`quality/engine-coverage.md`](quality/engine-coverage.md).

---

## 1. Visão

A visão define **o que o jogo é** na essência. Tudo o que vem depois (engine,
arquitetura, conteúdo) é consequência dela.

### 1.1 Pilares

Oito pilares inegociáveis. Sem eles, o projeto não vale existir.

1. **Exploração e lore denso.** Andar pelo mundo devagar, ler muito, descobrir
   história escondida. Cada região tem voz própria. Referência: Tolkien.
2. **Combate tático e consequente.** Combate lento, cada erro tem custo real.
   Mover mal = morrer. Referência: King / Conan — brutal e grounded.
3. **Social e política como motor central.** Facções, aliança, traição, RP
   pesado. O mundo gira em torno das relações dos jogadores.
4. **História emergente.** As sagas nascem dos jogadores. O sistema provê
   ferramentas (quests, eventos, NPC vivos), não roteiros fixos. Canon e
   emergência convivem.
5. **Mundo persistente e vivo.** O mundo segue mesmo offline. NPCs têm
   rotinas, facções têm agendas, a cidade que você deixou ontem ainda está
   lá amanhã.
6. **Crafting e construção.** Criar objetos, erguer estruturas, deixar marca
   permanente. Mundo moldado pelas mãos dos jogadores.
7. **Micro-IA em motores isolados por competência.** A IA opera em domínios
   específicos: cérebro de NPC, mediador social, controle climático, magia,
   craft.
8. **Isolamento por competência.** Cada motor é um módulo Python com API
   estrita e política de fallback. O runtime atual executa os motores no mesmo
   processo asyncio; a separação em subprocessos continua sendo uma evolução
   futura, não uma característica já entregue.

### 1.2 Anti-pilares

O que o projeto **NÃO** é, sob nenhuma circunstância:

- **Não é pay-to-win, não é grindy.** Progressão é por jogo e história, não
  por tempo gasto ou dinheiro.
- **Não é MMO de ação** (turno/comando, não twitch).
- **Não é single-player** (precisa do social).
- **Não é casual/mobile** (sessão longa, teclado, lore denso).
- **Não é puramente emergente** (tem canon, tem autoria humana forte).

**Em aberto (a decidir conforme audiência e protótipo):**
- Friendly a novatos vs assumindo conhecimento de MUD.
- Competitivo / PvP balanceado vs puramente social.

### 1.3 Audiência

- **Veterano de MUD (lead).** Conhece comandos, não tolera hand-holding,
  quer profundidade técnica.
- **Roleplayer de mesa (cola social).** Vem de D&D/Pathfinder. Foco em RP e
  identidade.
- **Novato curioso (feeder).** Nunca jogou MUD. Precisa de onboarding gentil.

**Reconciliação:** o mesmo parser serve aos três (robusto + mensagens claras).
A curva de aprendizado é o que varia. Onboarding skippable.

### 1.4 Great Session

Seis momentos que definem o sucesso do projeto. Referência aspiracional,
não feature list.

1. **A taverna que lembra.** Volta 3 meses depois. O bardo lembra de você.
2. **A consequência política.** Sua decisão derrubou um lorde. O mundo reagiu.
3. **A revelação pessoal.** Lore desbloqueado pela SUA história.
4. **A colab épica.** Quest que exigiu 5 jogadores e semanas.
5. **A perda que dói.** Você perdeu algo importante. O mundo reconhece.
6. **A construção que permanece.** Você ergueu algo. Outro jogador o usa.

---

## 2. Escopo histórico da v0.1

### 2.1 Foundation-first + gameplay vertical fatiado

A v0.1 **não entrega conteúdo massivo**. Entrega a **fundação validada com
um slice vertical jogável** — entrar, olhar, mover, atacar, morrer,
coletar, craftar.

**Dentro da v0.1 (entregue):**
- Yggdrasil core: barramento, tick, tag store, engine host, fallback, telnet
- 5 motores rodando: **tlaloc, ares, izanami, interactions, angra**
- 1 zona jogável: O Limbo (`data/world/01/01/01/01/`) — 4 salas, 1 mob, 10
  materiais, 7 objetos, 1 receita
- Pipeline de morte completa: combate → dano → death → corpse + soul + ghost
- Pipeline de gather/craft: node → coleta → inventário → recipe → output
- i18n bilíngue (EN + pt-BR) em dados, comandos e i18n strings

**Fora da v0.1 (planejado):**
- Magia (Hécate), economia (Midas), facções (Týr), ecologia (Jörð), quests
  (Moiras), NPCs inteligentes (Athena).
- Múltiplas zonas — só existe O Limbo.
- Persistência de live state em disco (atualmente in-memory).
- Subprocess isolation (motores rodam in-process).

### 2.2 Critério de "funcionou" (alcançado)

A v0.1 está pronta quando:
- Yggdrasil sobe, gera ticks a cada 3s, mantém estado de tags ✓
- 5 motores registram, recebem ticks, leem/escrevem tags, emitem eventos ✓
  (v0.2.0 adicionou o 6º: hermes, depois o 7º: hecate)
- O motor morre (simulado) e o Yggdrasil detecta, substitui por fallback,
  segue rodando ✓ (mecanismo presente, exercitado em testes)
- O log mostra tudo de forma auditável ✓
- Telnet conecta, jogador entra, anda, ataca, morre, vê corpse, faz craft ✓
- v0.2.0+: jogador estuda codex, conjura magia, e a magia acerta um mob real com
  damage + DoT (Hécate+Ares integration) ✓
- v0.2.0+: 918+ testes / 0 FAIL, i18n 301 chaves (EN ∩ PT 100%) ✓

---

### 2.3 Estado operacional atual — 2026-08-17

As seções anteriores preservam a fundação histórica do projeto. A tabela a
seguir registra a arquitetura efetivamente em operação e substitui qualquer
leitura das linhas de roadmap antigas como status presente.

| Camada | Estado atual | Evidência canônica |
| --- | --- | --- |
| Runtime | Python `asyncio`, barramento, `TagStore`, tick e carregamento declarativo de motores. | `src/yggdrasil/` e `src/yggdrasil/engines.toml` |
| Motores | Tlaloc, Ares, Izanami, Interactions, Angra, Hermes, Hécate, Jordh, Kairós, Midas, Moiras, Athena, Týr e Kali. | `engines.toml` |
| Mundo | Vinte zonas públicas interligadas, quatro salas por zona; Limbo isolado para desenvolvimento e smoke. | `data/world/world_manifest.json` |
| Persistência | Estado vivo path-mirrored em `live/`, com `save_json()` atômico e restauração por identidade. | `src/shared/live_state.py` |
| Sessão web | A bridge supervisiona o processo Python, autentica o WebSocket e injeta identidade, herança e vocação no handshake. | `../../server/mudBridge.ts` |
| Status | `PlayerSession` emite `OSC 9;AET_STATUS` com localização, recursos, inventário, progressão e projeção de estados/efeitos de combate. | `src/session/player.py` |
| Combate e magia | Ares centraliza armadura, resistência e escudo; Hécate controla custo, recarga, silêncio e efeitos persistentes; Angra publica telemetria de ações confirmadas. | `src/engines/ares/`, `src/engines/hecate/`, `src/engines/angra/` e [`gameplay/combat-engines.md`](gameplay/combat-engines.md) |
| Progressão | Heranças, vocações, XP, treino com recarga e nós desbloqueáveis persistem entre reconexões. | `src/yggdrasil/heritage.py` e `src/commands/progression.py` |

> A porta padrão do núcleo isolado é **4000**. Na execução integrada pelo
> projeto web, a bridge define `YGGDRASIL_TELNET_PORT=4010` para a conexão
> interna Node.js–Python; essa porta não deve ser exposta como protocolo público.

---

## 3. Topologia

### 3.1 Árvore de pastas (fundação histórica; complementada pelo estado de 2026-08-17)

```
Aethernus - Minimax/
├── src/                                # Código
│   ├── yggdrasil/                      # O tronco. Só wiring + core
│   │   ├── bus.py                      # EventBus pub-sub (isolamento de falhas)
│   │   ├── tag_store.py                # Store de tags tipado
│   │   ├── component.py                # Componentes (pacote nomeado de tags)
│   │   ├── tick.py                     # TickGenerator (loop assíncrono)
│   │   ├── engine_host.py              # EngineHost (ciclo de vida + fallback)
│   │   ├── protocol.py                 # Contrato Engine (Protocol)
│   │   ├── fallback.py                 # FallbackMode / FallbackPolicy
│   │   ├── loader.py                   # Carrega engines do TOML (auto-inject mob_loader, etc)
│   │   ├── server.py                   # YggdrasilServer — só wiring
│   │   ├── telnet_server.py            # TelnetServer (camada de rede)
│   │   ├── zone_manifest.py            # ZoneManifest (índice de spawn por room)
│   │   ├── command_aliases.toml        # aliases bilíngues
│   │   ├── engines.toml                # lista de chamada dos motores
│   │   ├── i18n.py                     # pick() / normalize_lang() / fallback order
│   │   ├── room_loader.py              # VNUM → path path-mirrored
│   │   ├── mob_loader.py               # mob blueprints
│   │   ├── mob_spawn.py                # spawn_mob + spawn_mobs_in_room (do manifesto)
│   │   ├── object_loader.py            # objetos
│   │   ├── material_loader.py          # materiais
│   │   ├── recipe_loader.py            # receitas
│   │   ├── node_loader.py              # nodes (poços, árvores, fontes)
│   │   ├── inventory.py                # Inventory (body + containers + crafted)
│   │   ├── needs.py                    # sede/fome + drink/eat
│   │   ├── character.py                # Character (level/xp/remort)
│   │   ├── skills.py                   # Skills (skill por domínio, level cap 100)
│   │   ├── position.py                 # Position component (sala atual)
│   │   ├── colors.py                   # 24 ANSI colors + nocolor toggle + tokens {c_X}
│   │   └── commands/                   # SHIM: re-exporta de src/commands/
│   │       └── __init__.py             # pra callers legados (e.g. tests/test_loader.py)
│   ├── commands/                       # Pacote canônico de comandos
│   │   ├── registry.py                 # CommandRegistry (resolve, dispatch, aliases)
│   │   ├── __init__.py                 # build_default_registry() + register_all()
│   │   ├── _base.py                    # CommandHandler base + stub()
│   │   ├── _helpers.py                 # find_mob_in_room, find_drinkable, etc
│   │   ├── _i18n.py                    # _i18n_reason_message() helper
│   │   ├── look.py                     # look, examine
│   │   ├── movement.py                 # go, flee, surrender
│   │   ├── combat.py                   # attack
│   │   ├── needs.py                    # drink, eat, needs
│   │   ├── angra.py                    # gather, skin, craft, study, inventory, recipes
│   │   ├── hecate.py                   # cast, study (codex), codex (slice 3+, motor magic)
│   │   ├── meta.py                     # quit
│   │   ├── character.py                # pericias, score
│   │   ├── comms.py                    # canais, tell, say
│   │   ├── info.py                     # help (com constantes _BANNER_WIDTH, _CMDS_PER_LINE)
│   │   ├── items.py                    # get, drop, wear, remove
│   │   ├── magic.py                    # spell stub (v0.2+) — pre-Hécate, hoje redireciona pra hecate.py
│   │   ├── socials.py                  # socials (carregados de data/i18n/)
│   │   ├── toggles.py                  # toggles (brief, compact, nocolor, etc)
│   │   ├── util.py                     # save, quit, etc
│   │   └── wiz.py                      # comandos de wizard
│   ├── engines/                        # 14 motores em pacotes isolados
│   │   ├── tlaloc/                     # clima (mínimo)
│   │   ├── ares/                       # combate (modelo v0.2 — 1 round/tick) + spell_cast
│   │   ├── izanami/                    # morte (corpse + soul + ghost)
│   │   ├── interactions/               # nodes do mundo + regeneração
│   │   ├── angra/                      # gather + craft + skin + skill check
│   │   ├── hermes/                     # comunicação (5 slices: canais/toggles/mail/language/messenger) — v0.2.0
│   │   ├── hecate/                     # magia, alvo hostil, dano e DoT
│   │   ├── jordh/                      # ecossistema, estações e cultivo
│   │   ├── kairos/                     # fases temporais
│   │   ├── midas/                      # carteira e economia
│   │   ├── moiras/                     # quests e progresso
│   │   ├── athena/                     # NPCs e caçadores
│   │   ├── tyr/                        # reputação e facções
│   │   └── kali/                       # mutações persistidas
│   ├── session/                        # camada de sessão do jogador
│   │   └── player.py                   # PlayerSession (login, i18n, dispatch, 301 keys)
│   └── shared/                         # utilidades cross-engine (reservado)
├── data/                               # BLUEPRINTS — imutável, versionado
│   ├── world/                          # 20 zonas públicas + Limbo isolado
│   │   ├── world_manifest.json         # catálogo de entradas e biomas públicos
│   │   └── <MM>/<CC>/<RR>/<ZZ>/         # zone.json + blueprints da zona
│   ├── hecate/                         # data files do motor de magia
│   │   ├── elements.json               # 18 entries (6 elem × 3 tiers), latin + PT alias
│   │   ├── adverbs.json                # 3 entries (self/target/room)
│   │   └── effects.json                # 48 entries (8 verbos × 6 t1; t2/t3 fallback)
│   └── i18n/                           # strings localizáveis
│       ├── pt_manifest.json            # fonte canônica de PT-BR
│       ├── socials_en.json
│       └── socials_pt.json
├── live/                               # estado vivo persistido (path-mirrored)
│   ├── hermes/                         # mail + sessions
│   └── hecate/                         # codex por player (live/hecate/codex/<eid>.json)
├── tests/                              # test_world_expansion.py (16 regressões atuais)
├── tools/                              # scripts utilitários (verify, run_dev_server, run_race)
│   ├── run_dev_server.py               # sobe Yggdrasil com YGGDRASIL_DEV=1
│   ├── run_race_server.py              # race-condition test server
│   ├── fix_pt_block.py                # batch fix do PT block em player.py
│   ├── fix_pt_manifest.py              # batch fix do pt_manifest.json
│   ├── verify_5_fixes.py               # smoke dos 5 user-reported issues
│   └── verify_cast_damage.py           # smoke de cast em mob real
├── scripts/                            # scripts de geração e smoke multiplayer
│   ├── generate_world_zones.py         # gera a malha pública idempotentemente
│   └── smoke_multiplayer.py             # duas identidades e status de vocação
├── _archive/                           # tentativas anteriores (não usar)
│   ├── v0.1-failed/                    # Vitalia Reborn (DikuMUD/Circle port)
│   ├── migration-scripts/              # patch.py, check.py
│   └── debug-tools/                    # dump_*.py, debug_*.py
├── _research/vitalia-notes.md          # análise histórica do codebase Vitalia
├── docs/architecture.md                # este documento (o porquê)
├── docs/quality/engine-coverage.md     # motores e cobertura (o quê)
├── docs/development.md                 # guia do dev (o como)
├── README.md                           # como subir e rodar
├── pyproject.toml                      # config Python
├── .gitignore                          # python, venv, OS, yggdrasil runtime
└── main.py                             # entry point
```

**Princípios que a árvore codifica:**

- **Yggdrasil é wiring, não lógica.** `src/yggdrasil/server.py` (~5KB) é só
  orquestração: carrega loaders, instancia host, monta registry, sobe
  telnet. A lógica de comando vive em `src/commands/` (pacote plano).
- **Motor é pacote.** Cada motor vive em `src/engines/<name>/`. Sem
  cross-imports entre motores — eles só falam pelo barramento.
- **Blueprints vs Live.** O que é do AUTOR (lore, definições) está em
  `data/` e não muda em runtime. O que é do MUNDO VIVO está em `live/` —
  **planejado pra v0.2**, hoje o estado vivo fica in-memory no `TagStore`.
- **Espelhamento por caminho.** O live state de uma entidade está no mesmo
  caminho (relativo a `data/` ou `live/`) do blueprint dela. Endereçamento
  derivável, sem índice externo.
- **Yggdrasil não conhece motores específicos.** Ele descobre pelo
  `protocol.py`, e cada motor implementa esse contrato.

### 3.2 VNUM — namespace do mundo (corrigido em 2026-08-10)

VNUM = **V**irtual **NUM**ber. É o "endereço" de qualquer entidade. A partir
de uma VNUM, é possível derivar o caminho do arquivo no disco.

**Estrutura (vigente):**

```
VNUM = <TIPO><MM><CC><RR><ZZ><NNNN>
```

| Parte   | Significado           | Exemplo |
|---------|-----------------------|---------|
| `TIPO`  | 1 letra ASCII         | `R` (room) |
| `MM`    | mundo (2 dígitos)     | `01` (Aetherion) |
| `CC`    | continente (2 dígitos)| `01` |
| `RR`    | região (2 dígitos)    | `01` |
| `ZZ`    | zona (2 dígitos)      | `01` |
| `NNNN`  | entidade (4 dígitos)  | `0001` |

**Total: 13 caracteres, todos em UPPERCASE.**

**Exemplo real:** `R010101010001`
- `R` = room
- `01` = mundo 01
- `01` = continente 01
- `01` = região 01
- `01` = zona 01
- `0001` = 1ª sala da zona

> **Correção (2026-08-10):** a versão antiga do doc dizia "1-3 letras" pro
> tipo. Errado. A realidade do código (ver `room_loader._vnum_to_path` e os
> arquivos `*.json` da zona) é **sempre 1 letra + 12 dígitos**. Se um dia
> precisar de 2 ou 3 letras (ex: tipo novo que colide), o alfabeto
> (§3.3) vai dizer como, mas por enquanto é 1.

### 3.3 Alfabeto de tipos (vigente)

Tipos reconhecidos pelo código. O `name` do motor é separado do tipo VNUM.

| Letra | Tipo            | Quem produz                          |
|-------|-----------------|--------------------------------------|
| `R`   | rooms           | RoomLoader                           |
| `M`   | mobs            | MobLoader / MobSpawn                 |
| `O`   | objects         | ObjectLoader                         |
| `A`   | materials       | MaterialLoader                       |
| `E`   | recipes         | RecipeLoader                         |
| `N`   | nodes           | NodeLoader (interactions)            |
| `S`   | skills          | (inferred, used by Angra)            |

**Convenção de escolha:** primeira letra do nome em inglês; se já usada,
vai pra segunda. Por enquanto todos os tipos em uso são primeira-letra —
nenhuma colisão.

> **NPC é mob com flag**, não tipo separado. O motor Angra já modela
> `is_hostile: true` como flag (ver `mobs.json`).

### 3.4 Persistência — espelhamento path-mirrored + spawn manifesto (vigente 2026-08-10)

**Path-mirrored:** o loader atual (`RoomLoader`) já faz o path-mirrored.
O blueprint em `data/world/01/01/01/01/rooms.json` é lido a partir de uma
VNUM derivada do próprio nome do arquivo + posição hierárquica.

**Granularidade por zona, não por entidade.** Cada arquivo JSON contém o
conjunto de entidades daquela combinação (zona + tipo).

**Separação de responsabilidades por arquivo dentro de uma zona:**

| Arquivo         | O que tem                                              |
|-----------------|--------------------------------------------------------|
| `zone.json`     | **manifesto de spawn** da zona + `spawn_rules`        |
| `rooms.json`    | salas (geografia, descrição, componentes Environment) |
| `mobs.json`     | blueprints de mob (stats, loot, gather_on_corpse) — **sem `room`** |
| `objects.json`  | blueprints de objeto (ferramentas, food, recipe scroll)|
| `materials.json`| registry de matérias-primas (metal, wood, fruit, ...) |
| `recipes.json`  | receitas (inputs por slot, output, skill_required)    |
| `nodes.json`    | nodes (poços, fontes, árvores) com regen — **sem `room`** |

**Schema do `spawn` em `zone.json` (mudança de 2026-08-10):**

```json
{
  "spawn_rules": {
    "respawn_check_interval_seconds": 60,
    "max_entities_per_room": 10
  },
  "spawn": [
    {
      "vnum": "M010101010001",   // VNUM do blueprint (mobs.json ou nodes.json)
      "type": "mob",              // "mob" | "node"
      "rooms": ["R010101010003"], // salas onde spawna (1 ou N)
      "qty": 1,                   // quantidade por sala (v0.1: sempre 1)
      "respawn_ticks": 60         // cadência de respawn
    },
    {
      "vnum": "N010101010002",    // mesma árvore em 2 salas!
      "type": "node",
      "rooms": ["R010101010002", "R010101010004"],
      "qty": 1
    }
  ]
}
```

**Por que saiu `room` do blueprint?**

Antes (v0.1 velha): o blueprint de mob/node tinha `room: "R010101010003"`,
o que forçava o autor a **duplicar o blueprint inteiro** pra spawnar a
mesma entidade em salas diferentes. Querer "uma árvore de tangerina em 10
salas" = 10 cópias idênticas do mesmo blueprint com `room` diferente.

Agora (vigente): o `zone.json` é o **manifesto de spawn**. O mesmo
VNUM pode aparecer em `rooms: [...]` de N salas, gerando N instâncias
em N salas com 1 único blueprint. **Sem duplicação.**

**Implementação:**
- `src/yggdrasil/zone_manifest.py` — classe `ZoneManifest` que carrega
  todos os `zone.json` de `data/world/` e indexa por `room_vnum` (O(1)
  lookup) e por `vnum` (1º registro).
- `MobLoader` e `NodeLoader` aceitam `manifest` opcional no construtor.
  Se injetado, `get_in_room(room)` consulta o manifesto; se não, faz
  fallback pro comportamento legado (filtra por `room` no blueprint).
- `mob_spawn.spawn_mob(blueprint, room=<vnum>, ...)` — `room` agora é
  **parâmetro**, não vem mais do blueprint. O chamador (spawn loop)
  passa o room que veio do manifesto.

**API pública de `ZoneManifest` (não acessar `_by_vnum` direto):**
```python
manifest = ZoneManifest.load_all(data_root)
manifest.rooms_with_spawns("mob" | "node" | None)  # list[str]
manifest.spawns_in_room(room_vnum, type_=None)      # list[SpawnEntry]
manifest.all_spawns()                                # list[SpawnEntry] únicos
manifest.spawn_of(vnum)                              # SpawnEntry | None
manifest.has_spawn(vnum)                             # bool
manifest.mob_vnums_in_room(room)                     # list[str]
manifest.node_vnums_in_room(room)                    # list[str]
manifest.zone_data(zone_path)                        # dict | None (raw zone.json)
manifest.all_zones()                                 # list[str] (zone paths)
```

**No `server.py`:** `_spawn_all_mobs(manifest, mob_loader, tag_store, tick)`
percorre `manifest.rooms_with_spawns("mob")` e chama `spawn_mobs_in_room()`
pra cada. Mesma função `_build_default_registry(host)` é extraída e
reusada pelos smoke tests.

**Live state (planejado v0.2):** o espelho `live/world/.../mobs.json` etc
vai guardar UUIDs instanciados, HP atual, tags, last_tick. Hoje (v0.1) o
live state vive no `TagStore` in-memory e some no reboot.

### 3.5 Configuração

**Dois níveis de config (vigente):**

1. **Lista de chamada dos motores** — `src/yggdrasil/engines.toml`:
   ```toml
   [engines.ares]
   enabled = true
   critical = false
   on_failure = "log"
   listen_to = ["attack", "state_change"]
   ```
2. **Config por motor** — `src/engines/<motor>/config.toml`. Yggdrasil
   carrega na inicialização e injeta como `dict` no `__init__` do motor.

O `loader.py` usa `inspect.signature` para detectar quais kwargs o motor
aceita e injeta `config`, `bus`, `tag_store`, mais extras opcionais
(`node_loader`, `material_loader`, etc).

**Aliases de comandos** ficam em `src/yggdrasil/command_aliases.toml` —
forma canônica em inglês, aliases em pt-BR.

**Secrets** (chaves de API de LLM, etc) ficam em `.env` separado, nunca
versionado.

> **Por que TOML e não YAML?** TOML é stdlib desde Python 3.11
> (`tomllib`), é o formato padrão de Python config (`pyproject.toml` é
> TOML), e não exige dependência externa. Decisão fechada.

### 3.6 Convenções de Linguagem e i18n (firmado 2026-08-09, refinado 2026-08-11)

**Em código:**
- **Identificadores** (variáveis, funções, classes, módulos): **inglês**.
- **Comentários e docstrings:** **português (pt-BR)**.
- **Logs e mensagens de sistema:** **português (pt-BR)**.

**Em dados (lore, descrições, falas de NPC, mensagens de sistema visíveis):**
- **Bilingue obrigatório: inglês + pt-BR.** Schema padrão:
  ```json
  {
    "name": {"en": "The Void", "pt": "O Vazio"},
    "description": {"en": "...", "pt": "..."}
  }
  ```
- **Fallback:** EN → pt-BR → string vazia (nunca).
- **Idioma do jogador:** definido na sessão (default: pt-BR).

**Em comandos do jogador:**
- **Sinônimos bilíngues.** Canônico = inglês; pt-BR é o sinônimo.
- Tabela de sinônimos em `command_aliases.toml` (viva).

**Pattern de erro i18n (engines) — 207 chaves, 100% EN ∩ PT:**
- **Engines nunca retornam texto pronto.** Retornam `{"ok": bool, "reason": str, **params}`.
  Ex: `try_gather(...)` → `{"ok": False, "reason": "no_tool", "tool": "pan"}`.
- **A camada de comando traduz** via `session.t(f"{domain}.error.{reason}")` com
  `format(**params)`. Helper genérico em `src/commands/_i18n.py`:
  `_i18n_reason_message(session, domain, result)`.
- **Domínios atuais:** `craft`, `gather`, `skin`. Cada um tem seu próprio
  conjunto de `error.<reason>` em `TRANSLATIONS["en"]` e `TRANSLATIONS["pt"]`.
- **Nenhum hardcoded PT-BR no código de comando.** Qualquer string visível
  ao jogador deve passar por `session.t()`. Exceção: chaves em `commands/help`
  (`info.py`) que têm versão inline já que são help text estático, mas
  também passaram pelo `session.t()` no polish 2026-08-11.

**`session.t(key, **kwargs)`:**
- Procura `TRANSLATIONS[lang][key]`. Se vazio, fallback pra PT.
- **Não** faz fallback EN → PT automaticamente (decisão deliberada pra
  forçar paridade explícita; bugs em PT ficam visíveis).
- `session.pick(dict, lang)` (do `i18n.pick` module) SÍ tem fallback
  EN → pt-BR → "" — use pra dados de lore bilíngues.

---

## 4. Runtime — os 3 pilares

### 4.1 TICK

Yggdrasil emite `TICK` a cada N segundos (configurável, default **3s**).
Todos os motores escutam `TICK`. Cada motor faz seu trabalho do tick:
Ares calcula combate, Izanami decai corpses, Interactions regenera nodes,
Angra ticka skills, Tlaloc rotaciona weather.

### 4.2 Barramento de eventos (pub-sub broadcast)

`EventBus` (`src/yggdrasil/bus.py`) é um pub-sub em memória:

```python
bus.subscribe("attack", callback)   # listener se inscreve por 'type'
await bus.emit({...event dict...})  # entrega a TODOS os listeners do 'type'
```

Listeners que falham são logados e isolados — falha de um listener NÃO
derruba o barramento (try/except dentro do `emit`).

### 4.3 Tags — chave=valor + Component

**Estado compartilhado entre motores.** Cada entidade tem um conjunto de
tags (dict) que qualquer motor pode ler ou escrever.

**Modelo de `Component` (acima de Tag):** um Component é um agrupamento
lógico de tags com prefixo `component.<Nome>.<key>`. Ex:

```python
component.attach(tag_store, "M010101010001",
    Component("Health", {"hp": 30, "max_hp": 30, "regen": 1}))
# → tag_store.set("M010101010001", "component.Health.hp", 30)
# → tag_store.set("M010101010001", "component.Health.max_hp", 30)
# → tag_store.set("M010101010001", "component.Health.regen", 1)
```

Componentes hoje em uso:

| Componente        | Quem anexa                | Campos                                       |
|-------------------|---------------------------|----------------------------------------------|
| `Health`          | spawn, ares, angra        | `hp`, `max_hp`, `regen`                      |
| `Environment`     | RoomLoader (de blueprint) | `light`, `weather`, `terrain`                |
| `Spawn`           | RoomLoader                | `is_spawn_point`, `is_safe`                  |
| `Ghost`           | izanami                   | `is_ghost`, `expire_at`                      |
| `Soul`            | izanami                   | `bound`, `extracted`, `extracted_at`, `released` |
| `Corpse`          | izanami                   | `of`, `room`, `killed_by`, `decay_at`, `seq` |
| `Position`        | mob_spawn, server         | `room`                                       |
| `Mob`             | mob_spawn                 | `vnum`, `is_hostile`, `xp_reward`            |
| `Weapon`          | mob_spawn, PlayerSession  | `damage_dice`, `damage_type`, `speed`        |
| `Defense`         | mob_spawn, PlayerSession  | `armor_class`                                |
| `Needs`           | PlayerSession             | `thirst`, `hunger`, `thirst_decay`, `hunger_decay` |
| `Inventory`       | PlayerSession (angra)     | `body_slots`, `body_weight`, `body_weight_current`, `items`, `containers` |
| `CraftedItems`    | angra                     | `items` (JSON-serialized crafted com metadata) |
| `Skills`          | angra                     | `<skill_name>_level`, `<skill_name>_xp`       |
| `Character`       | character module          | `level`, `xp`, `xp_to_next`                  |

**Tipos de valor (v0.1):** `str | int | float | bool`. Nada de listas ou
objetos aninhados.

**Derivação de tags:** regras "SE tem `weather=rain` E `terrain=earth` ENTÃO
`terrain=mud`" são responsabilidade do motor que escreve (v0.1) — a
"inteligência ambiental" é distribuída, não centralizada. Não há motor
dedicado (Themis foi cogitado mas absorvido pela simplicidade: hoje cada
motor que precisa de uma tag derivada, lê os inputs e escreve o output).

### 4.4 Schema do evento (vigente)

```json
{
  "type": "damage",
  "source": "ares",
  "target": "M010101010001",
  "tick": 42,
  "timestamp": "2026-08-09T15:00:00Z",
  "priority": "normal",
  "payload": {
    "amount": 50,
    "damage_type": "slashing"
  }
}
```

| Campo       | Tipo   | Obrigatório | Descrição                                            |
|-------------|--------|-------------|------------------------------------------------------|
| `type`      | string | sim         | Endereço — listeners se inscrevem por type.          |
| `source`    | string | sim         | Quem emitiu (`ares`, `tlaloc`, `yggdrasil`, ...).    |
| `target`    | string | não         | VNUM/UUID do afetado, ou `null` para broadcast.      |
| `tick`      | int    | sim         | Número do tick em que foi emitido.                   |
| `timestamp` | string | sim         | ISO 8601.                                            |
| `priority`  | string | sim         | `"low" \| "normal" \| "high" \| "critical"`.         |
| `payload`   | object | sim         | O miolo. Varia de type pra type.                     |

**`correlation_id` foi REMOVIDO da v0.1** (estava na doc antiga, não foi
implementado). Não há, no schema atual, jeito de agrupar eventos
correlatos. Planejado pra v0.2 se a auditoria pedir.

**Campos deferidos (não estão no v0.1):**
- `cancelable` (motor pode vetar)
- `source_filter` (lista de quem já processou)

### 4.5 Exemplo end-to-end — a sombra no Limbo

Este é o exemplo canônico. Serve como teste de fumaça da arquitetura.

1. Tick #42 começa. Yggdrasil emite `TICK`.
2. Ares recebe o tick. Pra cada par em combate na sala, calcula dano
   (1 round por tick, modelo v0.2) e emite `damage`.
3. Izanami escuta `death` (filtrando) e, quando HP ≤ 0, emite `death`.
4. Ao receber `death`, Izanami:
   - Cria um `Corpse` component na entity do mob.
   - Extrai a `Soul` (extraída = true).
   - Coloca a entity em `Ghost` state.
   - Emite `corpse_created`, `soul_extracted`.
5. Angra escuta `death` e prepara o material de skin no corpse (link
   futuro com o `gather_on_corpse` configurado no blueprint do mob).
6. Na próxima round, Ares emite `combat_start` quando um player entra em
   combate, e `combat_end` quando termina.

**O que esse exemplo prova:**
- TICK funciona e é ouvido.
- Motores emitem e escutam via bus.
- Tags via `Component` são o estado compartilhado.
- Pipeline de "dano → morte → corpse → soul" tem múltiplos estágios e
  nenhum motor conhece os outros.

---

## 5. Decisões

### 5.1 Adotadas (saíram do limbo durante o desenvolvimento)

| Decisão                       | Adotada em | Como ficou                                                  |
|-------------------------------|-----------:|-------------------------------------------------------------|
| Stack: Python 3.12+ asyncio puro | 2026-08-09 | `pyproject.toml`, sem deps externas                         |
| Modelo de execução: in-process  | 2026-08-09 | Motores são módulos Python carregados in-process pelo Yggdrasil. Subprocess fica pra v0.2+. |
| TOML como config                | 2026-08-09 | `tomllib` stdlib, sem YAML                                  |
| Tick default = 3s               | 2026-08-09 | `TickGenerator(interval_seconds=3.0)`                       |
| Identificador VNUM = 1 letra + 12 dígitos | 2026-08-10 | corrigido §3.2 — antes era "1-3 letras" |
| Live state in-memory (v0.1)     | 2026-08-09 | TagStore em RAM. `live/` directory fica pra v0.2.          |
| Componentes como pacote de tags | 2026-08-10 | §4.3 — `component.attach / get / has / detach / list_components` |
| Themis (derivation) absorvido   | 2026-08-10 | Sem motor dedicado. Cada motor que precisa de uma tag derivada lê os inputs e escreve o output. Simplicidade > generalidade na v0.1. |
| `correlation_id` removido       | 2026-08-10 | Não estava no código. Removido da doc pra não confundir.   |
| Bilíngue (EN + pt-BR) obrigatório | 2026-08-09 | Schema `{en, pt}` em todos os dados de lore                |
| Canônico = inglês              | 2026-08-09 | pt-BR é o sinônimo (não o contrário)                        |
| Primeiro motor = Tlaloc         | 2026-08-09 | Já implementado e renomeado de `weather` para `tlaloc`     |
| Combat model v0.2 (1 round/tick)| 2026-08-10 | Sem cooldown; combate é fluxo persistente                   |
| Spawn via manifesto (zone.json) | 2026-08-10 | `ZoneManifest` é a fonte de verdade. Blueprint de mob/node **não** tem `room`. 1 VNUM em N rooms = N instâncias, sem duplicação. |
| `src/commands/` como canônico + shim em `yggdrasil/commands/` | 2026-08-11 | Compat pra callers que importam do path antigo. O shim re-exporta `CommandRegistry`, `CommandHandler`, `register_all`. |
| API pública de ZoneManifest     | 2026-08-11 | `rooms_with_spawns()`, `all_spawns()`, `spawns_in_room()`, `mob_vnums_in_room()`, `node_vnums_in_room()`, `spawn_of()`, `has_spawn()`. Ninguém acessa `_by_vnum` privado. |
| i18n reason+params pattern      | 2026-08-11 | Engines retornam `{"ok": False, "reason": str, **params}`. Comando traduz via `_i18n_reason_message(session, domain, result)`. 207 chaves, EN ∩ PT 100%. |
| `_build_default_registry(host)` extraído em server.py | 2026-08-11 | Smoke tests reusam o helper em vez de duplicar setup de registry. |
| Magic numbers em constantes     | 2026-08-11 | `INFINITE_MATERIAL_QTY=999`, `GATHER_QTY_MULTIPLIER_CRITICAL=2`, `GATHER_QTY_BONUS_NARROW=1`. `_BANNER_WIDTH=60`, `_CMDS_PER_LINE=5` em info.py. |
| Removido private API do mob_spawn | 2026-08-11 | `mob_spawn.py` agora expõe `spawn_mob(blueprint, room, ...)` e `spawn_mobs_in_room(mob_loader, tag_store, room, tick)`. Sem hacks de ler `room` do blueprint. |
| Removido `"forge"` fallback     | 2026-08-11 | Recipes sem `station_required` retornam `reason: "no_skill_required"`. Helper `recipe.get("skill_required", "")` no angra. |
| `craft_state` no PlayerSession | 2026-08-11 | State machine do craft mora na sessão (não em tag). Limpo quando craft termina/cancela. |
| Recipe scrolls O010101010006 + O010101010007 | 2026-08-11 | Scroll `fruit_tart` (PT) e `elven_fruit_tart` (Élfico, value=50). `study <scroll>` aprende a receita. |
| Recipe `elven_fruit_tart` com per-slot weight + quality_bonus | 2026-08-11 | Slots têm weight individual. `quality_bonus` por slot ajusta o output final. Modelo v0.2 de craft. |

### 5.2 Em aberto (não bloqueia v0.1, mas vai precisar decidir)

- **Persistência de live state em disco** (`live/` directory).
- **Subprocess isolation** (motores como processos separados).
- **Friendly a novatos vs assumindo conhecimento de MUD.**
- **PvP balanceado vs puramente social.**
- **Integração com LLMs externas** (chave de API, rate limit, custo).
- **Política de reset / backup do live state.**
- **Multi-servidor** (sharding, federation).

---

## 6. Glossário

- **Yggdrasil.** O tronco. Norse: a árvore que conecta os 9 mundos. Aqui,
  orquestrador central (tick + bus + tags + monitora motores).
- **Motor (engine).** Subsistema com responsabilidade bem definida. Implementa
  o protocolo `Engine` e vive isolado dos outros.
- **Barramento (bus).** Onde eventos trafegam. Pub-sub em memória.
- **Tick.** Pulso do mundo. A cada N segundos (3s default).
- **Tag.** Par chave=valor anexado a uma entidade. Estado compartilhado.
- **Component.** Agrupamento nomeado de tags com prefixo
  `component.<Nome>.<key>`. Ex: `Health`, `Environment`, `Ghost`.
- **VNUM.** Endereço único de uma entidade (1 letra + 12 dígitos).
- **Blueprint.** Definição imutável, em `data/`. Não muda em runtime.
- **Live state.** Estado vivo da entidade, com HP, posição, tags e progresso.
  O núcleo usa `shared.live_state` para leitura tolerante e escrita JSON
  atômica em `live/`, incluindo o snapshot de identidade web em
  `live/players/<entity>.json`.
- **UUID.** Identificador único de instância viva. Plano: instâncias
  múltiplas do mesmo blueprint (100 esqueletos = 1 VNUM, N UUIDs).
- **Listener.** Quem se inscreveu pra receber certos types de evento.
- **Fallback.** Política quando motor falha. `log` / `restart` / `fail`.
- **Path-mirrored.** Espelhamento de `data/` em `live/` pelo mesmo caminho
  relativo — endereçamento derivável, sem índice externo.
- **ZoneManifest.** Índice de spawns lido de `zone.json`. `rooms_with_spawns()`,
  `all_spawns()`, `spawns_in_room()` — fonte de verdade do spawn. Substitui
  o campo `room` nos blueprints em 2026-08-10.
- **Manifesto (de spawn).** Cada `zone.json` define onde cada blueprint
  vive. Mesmo VNUM em N `rooms` = N instâncias com 1 blueprint.
- **Skill check (Angra).** `d100 ≤ skill_value`. XP por uso, level cap 100,
  remort zera level e dá +1 ascension_point.
- **Bilingual canonical = EN.** Toda string tem EN + pt-BR. Canônico é
  inglês; pt-BR é o sinônimo, nunca o contrário.
- **i18n reason+params.** Engines retornam `{"ok": bool, "reason": str, **params}`.
  Comando traduz via `session.t(f"{domain}.error.{reason}")` com `format(**params)`.
  Engine nunca sabe a língua do jogador.
- **Shim.** Módulo de compat. `src/yggdrasil/commands/__init__.py` re-exporta
  do canônico `src/commands/`. Existe pra callers legados
  (e.g. `tests/test_loader.py` que importa de `yggdrasil.commands`).
  Não duplica lógica — só re-exporta.

---

## 7. Changelog

| Versão  | Data       | Entregável                                                  | Status   |
|---------|------------|-------------------------------------------------------------|----------|
| v0.0.x  | 2026-08-03 | versão falhada arquivada (`_archive/v0.1-failed/`)         | archived |
| v0.1.0  | 2026-08-09 | Yggdrasil core: bus, tag_store, tick, engine_host, protocol | done     |
| v0.1.0  | 2026-08-09 | Tlaloc (clima) — 1º motor                                   | done     |
| v0.1.0  | 2026-08-09 | Telnet + PlayerSession bilíngue + CommandRegistry          | done     |
| v0.1.0  | 2026-08-09 | 1ª zona: O Limbo (4 salas, 1 mob, 10 materiais, 7 obj)     | done     |
| v0.1.0  | 2026-08-10 | Ares (combate v0.2 — 1 round/tick)                          | done     |
| v0.1.0  | 2026-08-10 | Izanami (morte: corpse + soul + ghost)                      | done     |
| v0.1.0  | 2026-08-10 | Angra (gather + craft + skill check + level cap 100)        | done     |
| v0.1.0  | 2026-08-10 | Interactions (nodes + regen)                                | done     |
| v0.1.0  | 2026-08-10 | Sincronização deste doc com o código real                    | done     |
| v0.1.x  | 2026-08-10 | Spawn via manifesto (zone.json) — substitui `room` no blueprint | done |
| v0.1.x  | 2026-08-10 | Per-slot weight + quality_bonus em recipes (modelo v0.2 craft) | done |
| v0.1.x  | 2026-08-11 | Polish pass: 55+ docstrings, dead code, encoding (BOM, Latin-1) | done |
| v0.1.x  | 2026-08-11 | i18n reason+params pattern + 207 chaves (EN ∩ PT 100%)     | done     |
| v0.1.x  | 2026-08-11 | Shim `yggdrasil/commands/__init__.py` (compat callers legados) | done |
| v0.1.x  | 2026-08-11 | O010101010007 elven_fruit_tart recipe scroll               | done     |
| v0.1.x  | 2026-08-11 | Sincronização deste doc com o código real (polish)          | done     |
| v0.2.0  | 2026-08-11 | Hermes v0.2.0 slice 1 — say, tell, reply, gossip            | done     |
| v0.2.0  | 2026-08-11 | Hermes v0.2.0 slice 2a — whisper/shout/holler/grats/gemote/ask + 8 toggles | done |
| v0.2.0  | 2026-08-11 | Hermes v0.2.0 slice 2b — mail (correio offline, persistido) | done     |
| v0.2.0  | 2026-08-11 | SessionRegistry (entity_id↔PlayerSession)                  | done     |
| v0.2.0  | 2026-08-11 | Hermes v0.2.0 slice 2c — language (barreiras + garble)      | done     |
| v0.2.0  | 2026-08-11 | Hermes v0.2.0 slice 2d — messenger (courier abstrato)      | done     |
| v0.2.0  | 2026-08-11 | 6 motores rodando, 583 testes OK / 0 FAIL, 260 i18n keys   | done     |
| v0.2.0  | 2026-08-11 | Sistema de cores ANSI (look/examine/exits/inv + nocolor)  | done     |
| v0.2.0  | 2026-08-11 | Polish pass — PT block cleanup + pt_manifest.json + DEVELOPING.md | done     |
| v0.2.0  | 2026-08-11 | 6 motores rodando, 708 testes OK / 0 FAIL, 262 i18n keys | done     |
| v0.2.0  | 2026-08-12 | Hécate slice 1 — fundação + cast 1-elem (procedural) | done     |
| v0.2.0  | 2026-08-12 | Hécate slice 2 — fusões 2-4 elem + fizzle (unstudied 100% / 3+ elem 5%+) | done     |
| v0.2.0  | 2026-08-12 | Hécate slice 3 — study + codex persistence + catalisadores (consumed in study) | done     |
| v0.2.0  | 2026-08-12 | Hécate slice 4 — tiers 2/3 (tier_factor 1.0/1.5/2.0) + 5 save types (d100) + 12 catalisadores em materials.json | done |
| v0.2.0  | 2026-08-12 | Hécate slice 5 — integração Ares (damage + DoT + buffs via SpellEffect) + smoke_hecate.py | done |
| v0.2.0  | 2026-08-12 | 7 motores rodando, 918 testes OK / 0 FAIL, 300 i18n keys | done     |
| v0.2.0  | 2026-08-12 | R005 "A Galeria dos Sussurros" (north de R002) + R006 "O Sanctum Arcano" (up de R002) + M002 wraith apprentice + 12 catalysts (A010101020001..012) + 2 codex scrolls (O008/O009) | done |
| v0.2.0  | 2026-08-12 | Hécate refactor: engine-side target resolution (padrão MUD Discworld/MUDE-style). Hécate aceita `mob_loader` via __init__; cmd_cast simplificado. Pré-validação (no_target) ANTES de spend_mp. | done |
| v0.2.0  | 2026-08-12 | i18n fix: cmd_recipes passa `count=len(known)` no template; cmd_cast prepende "cast" no raw_input; 24 PT templates driftados corrigidos (idx→num, {recipe_id}→{id}, etc). pt_manifest.json é a fonte canônica (sync_translations.py reescreve player.py). | done |
| v0.2.x+ | 2026-08-17 | Live state JSON atômico, 20 zonas públicas, 6 motores adicionais, Hécate com dano real, heranças/vocações e status web OSC. | done |
| web      | 2026-08-17 | Bridge supervisionada, OAuth, perfis persistentes, contratos, placar e grupos cooperativos. | done |
| v0.5.0  | planejado  | Subprocess isolation de motores                             | planned  |

---

## 8. Histórico narrativo (resumido)

**2026-08-03** — Fechada a v0.0 (Vitalia Reborn, archive) e iniciado o Yggdrasil
v0.1 do zero. Stack: Python 3.12+ asyncio puro, sem deps externas.

**2026-08-09 (manhã)** — Documento criado. Captura as decisões debatidas:
8 pilares, audiência, great session, foundation-first, topologia, VNUM,
alfabeto de tipos, persistência path-mirrored, 3 pilares do runtime
(TICK/Eventos/Tags), schema do evento.

**2026-08-09 (tarde)** — Stack definido. Criada a 1ª sala
(`R010101010001` "O Vazio") na zona 01/01/01/01 ("O Limbo"). Adicionada
§3.5 "Convenções de Linguagem e i18n".

**2026-08-09 (fase 1)** — Yggdrasil core: `bus.py`, `tag_store.py`,
`component.py`, `tick.py`, `engine_host.py`, `protocol.py`, `fallback.py`,
`server.py`. 47 testes verdes.

**2026-08-09 (fase 2)** — Tlaloc (1º motor) em `src/engines/tlaloc/`. Loader
genérico lê `engines.toml` e instancia cada motor com
`(config, bus, tag_store)`. 17 testes novos.

**2026-08-09 (fase 3)** — Telnet server. PlayerSession bilíngue.
CommandRegistry com aliases do `command_aliases.toml`. Comandos `look`,
`help`, `quit`, `examine`, `go` (10 direções). RoomLoader com path-mirror.
Config trocada pra TOML. 105/105 testes verdes.

**2026-08-09 (rename)** — Motor `weather` renomeado pra `tlaloc`. A tag
`Environment.weather` continua existindo — o nome do motor é separado
do que ele manipula.

**2026-08-09 (movimento + 2ª sala)** — `R010101010002` "A Primeira Forma"
conectada via norte/sul. Sistema de movimento bilíngue. 113/113 testes.

**2026-08-10 (slice vertical jogável)** — Ares (combate), Izanami (morte),
Angra (gather/craft), Interactions (nodes). Pipeline de morte completa
(dano → death → corpse + soul + ghost). 1 mob (shadow wraith) na Arena.
10 materiais, 7 objetos, 1 receita (fruit_tart).

**2026-08-10 (sincronização deste doc)** — VNUM corrigido (1 letra, não
1-3 letras). Themis absorvido. `correlation_id` removido. Status
atualizado. `live/` marcado como planejado v0.2. Changelog enxuto.
Motores: 5 implementados (era: "1 motor candidato").

**2026-08-10 (spawn via manifesto)** — Substituído o campo `room` no
blueprint de mob/node pelo manifesto `zone.json`. `ZoneManifest`
indexa spawns por room (O(1)). Mesmo VNUM em N rooms = N instâncias.
Bug crítico do `server.py` corrigido (não usava `manifest.rooms_with_spawns`,
acesso privado a `_by_vnum`). 402 testes verdes.

**2026-08-11 (polish pass #1 — bug audit + fix)** — Deep review #2
encontrou 23 bugs; todos corrigidos em batch: 5 Latin-1 quebrados,
2 dead functions, 8+ unused imports, 1 docstring com bug de indentação,
`except: pass` em código de save, dead code em `_now_tick()`. Code review
revelou self-introduced bugs (docstring no meio de assinatura multi-linha).

**2026-08-11 (polish pass #2 — i18n + docstrings)** — 38 docstrings em
batch (PlayerSession 282 linhas, TelnetServer, run, helpers, izanami,
loaders). 16+ strings hardcoded PT-BR em `info.py` e `socials.py`
movidas pra `session.t()`. Constantes nomeadas (`_BANNER_WIDTH=60`,
`_CMDS_PER_LINE=5`). 19 novas chaves i18n (`help.*` e `socials.*`).
Deep review #3 encontrou mais 8+ bugs; corrigidos.

**2026-08-11 (polish pass #3 — recovery do bloco PT i18n)** — Bug grave:
insert script sobrescreveu o bloco PT inteiro (de 161 → 19 chaves).
Reconstruí do zero: 161 originais + 19 help/socials + 27 EN-as-fallback
= 207 chaves PT. Restaurei paridade EN=207 / PT=207, cobertura 100%.
Quebrei `test_telnet` durante a recovery, corrigido.

**2026-08-11 (sincronização deste doc — polish)** — Topologia reflete
o estado real (shim, mob_spawn, _i18n, helpers). §3.4 documenta a API
pública de `ZoneManifest`. §3.6 inclui o pattern i18n reason+params.
§4.3 lista 15 componentes (era 8). §5.1 adiciona 9 decisões
(2026-08-11). §6 glossário: ZoneManifest, manifesto, i18n reason+params,
shim.

**2026-08-11 (Hermes v0.2.0 — slice 1)** — Motor de comunicação.
`SessionRegistry` (entity_id↔PlayerSession) para entrega direta de tell/gossip.
`Hermes` engine escuta `player_message` events do bus, roteia por canal
(say/tell/reply/gossip), entrega mensagens. Comandos reais: say, tell,
reply, gossip (24 stubs restantes pra slice 2). 8 i18n keys novas
(`comms.*`). 41 testes novos em `tests/test_hermes.py` + smoke
`tests/smoke_hermes.py` (8 cenários end-to-end). 443 OK / 0 FAIL.

**2026-08-11 (Hermes v0.2.0 — slice 2a)** — Canais adicionais
(whisper, shout, holler, grats, gemote, ask) + 8 toggles de comunicação
(notell, nogossip, noshout, nograts, noauction, nosummon, away,
norepeat). Toggles vivem no `PlayerSession.toggles` e são checados
pelo Hermes no roteamento. `away` é marcador (não bloqueia).
Norepeat suprime o echo do próprio say. 14 i18n keys novas.
31 testes em `tests/test_hermes2a.py` + smoke
`tests/smoke_hermes2a.py` (11 cenários). 476 OK / 0 FAIL.

**2026-08-11 (Hermes v0.2.0 — slice 2b — mail)** — Correio offline
com expiração (30 dias). Persiste em `live/hermes/mail/<entity_id>.json`
(path-mirrored, lazy load). `Mail` + `MailStore` em
`src/engines/hermes/mail.py`. Comandos: `mail` (list), `mail <user>
= <subject> / <body>` (Diku-style send), `mail read <id>`,
`mail delete <id>`. Notificação no login se há mail não-lida.
20 i18n keys novas (`mail.*`). Tick limpa mail expirado a cada 100
ticks. FIFO cap 100 por recipient. 37 testes em
`tests/test_hermes_mail.py`. 513 OK / 0 FAIL.

**2026-08-11 (Hermes v0.2.0 — slice 2c — language)** — Sistema de
línguas e barreiras de compreensão. `PlayerSession.languages:
dict[str, int]` (lang_code → comprehension 0-100, default: native=100,
outras=0). `Hermes.garble(text, comprehension)` aplica garble em 4
níveis: 0% → "???"; 1-24% → "primeira_palavra ???"; 25-49% →
"metade_palavras ..."; 50-99% → "corte_n% ...". `Hermes._deliver_to`
aplica garble baseado em `sender.lang` vs `listener.languages[sender_lang]`.
Todos os `_route_*` (10) chamam `_deliver_to` (exceto tell/whisper que
são 1-para-1). Comando `cmd_language` (list, speak, learn) — speak
exige compreensão mínima de 25%. `cmd_speak` e `cmd_learn` como aliases.
9 i18n keys novas (`language.*`; 1 morta removida → 8 finais). 25 testes em
`tests/test_hermes_language.py`. 538 OK / 0 FAIL.

**2026-08-11 (Hermes v0.2.0 — slice 2d — messenger)** — Courier NPC
(modelo abstrato, v0.2.0; vira entidade real em v0.3+). `Messenger` em
`src/engines/hermes/messenger.py`: `schedule()` agenda entrega com
`arrival_tick = current + courier_delivery_ticks`; `tick(current)`
processa due, cria `Mail` com `via_courier=True`, adiciona à inbox.
Persiste em `live/hermes/deliveries.json` (atômico, single-file).
API Hermes: `send_mail_via_courier(...)`, `get_pending_deliveries()`,
`count_pending_deliveries()`. Notifica recipient (se online) e sender
(se online) ao chegar. Emite `courier_arrived` no bus. Comando:
`mail <user> = <subject> / <body> via courier` (sufixo aceita
"via courier" / "via mensageiro" / "por mensageiro"). 4 i18n keys
novas (`messenger.*`). 45 testes em `tests/test_hermes_messenger.py` +
smoke `tests/smoke_hermes_messenger.py` (6 cenários). 583 OK / 0 FAIL.
**Hermes v0.2.0 está completo (4 slices: 1, 2a, 2b, 2c, 2d).**

**2026-08-11 (sistema de cores ANSI)** — Identificação visual rápida
de tipos no `look`, `examine`, `inventory`, `exits`. `colors.py` em
`src/yggdrasil/` com paleta de 24 cores (mob=vermelho, node=ciano,
item=branco, exit=azul, player=amarelo brilhante, header=branco bold,
etc). Templates i18n usam tokens `{c_X}` (`{c_mob}`, `{c_node}`, etc)
que são substituídos por códigos ANSI por `apply_colors()` antes do
`str.format()`. Toggle `nocolor` (alias PT/EN: `cor`, `cores`, `color`,
`mono`, `semcor`, `nocor`) desativa cores. 12 i18n keys com tokens
(`look.header`, `look.mob_line`, `look.node_line`, `look.corpse_line`,
`examine.mob_header`, `examine.node_header`, `exits.label`,
`inv.header`, `inv.item_line`, `inv.container_line` + 2 chaves
`comms.nocolor_on/off`). 110 testes em `tests/test_colors.py` +
smoke `tests/smoke_colors.py` (4 cenários). 693 OK / 0 FAIL.
**Gotcha crítico**: ordem em `PlayerSession.t()` é
`apply_colors` → `str.format()` (não o contrário). Tokens `{c_X}`
causam `KeyError` no `format()` se a expansão de cores não vier antes.
`_format` engole o KeyError e retorna o template intacto, então o bug
passa silencioso até alguém testar look.

**2026-08-11 (v0.2.0 polish)** — Encerramento do v0.2.0:
- PT block cleanup: indentação normalizada (EN 20→8, PT 28→8 spaces,
  closing `},` 0→4 spaces). 7KB economizados em `player.py`.
- `data/i18n/pt_manifest.json` — fonte canônica de traduções PT-BR
  (262 keys). Script `scripts/sync_translations.py` rebuild o PT
  block do `player.py` a partir do JSON.
- `tests/test_sync_translations.py` — 15 tests de regressão do sync.
- [`development.md`](development.md) — guia do dev: testes unit vs smoke, fluxo de i18n,
  anti-patterns (PT slicing bug, color order bug), cores, Hermes.
- 708 OK / 0 FAIL (693 + 15 sync). v0.2.0 fechado.

**2026-08-12 (Hécate v0.2.0 — slice 4: tiers 2/3 + save rolls)** — Magia
arcana procedural expandida:
- `data/hecate/elements.json` agora tem 18 entries (6 elem × 3 tiers t1/t2/t3),
  t2/t3 com nomes latinos: ignis→incendium→pyra, aer→ventus→tempestas, etc.
- `tier_factor` no config (1.0/1.5/2.0 para t1/t2/t3). `_scale_effect_by_tier()`
  escala `dice`, `duration_ticks`, `modifier` no effect entry.
- `resolve_spell` tem fallback chain de 3 níveis: `effects.get(verb, name_en)`
  → `effects.get(verb, element_type)` → `effects.get(verb, t1_word)`. T2/T3
  resolvem pra mesma entry do t1 mas com scaling.
- 12 catalisadores adicionados em `data/world/01/01/01/01/materials.json`
  (vnum A010101020001..012, tags `catalyst.<elem>.t<n>`, `consumable`).
  `station_required` em recipes referencia tag simbólica, não vnum.
- `src/engines/hecate/save_throw.py` — sistema de save rolls (d100):
  `saving_throw_with_tag_store()` resolve target level via Character
  component. Save types: para/rod/petri/breath/spell. v0.2 base_save =
  target_level (v0.3+ usa class table). `spell_cast` event agora inclui
  `payload.save = {save_type, saved, negated}`.
- Codex v0.2 default: 8 verbos + 6 elem t1 + 3 adverbs grátis no first
  load (enquanto disco vazio). T2/T3 continuam precisando catalisador.
- 178 checks / 32 tests em `tests/test_hecate.py`. **888 OK / 0 FAIL**.

**2026-08-12 (Hécate v0.2.0 — slice 5: integração Ares — Hécate fechado)**
— Magia arcana agora se conecta ao combate:
- `src/engines/ares/__init__.py` — novo handler `_on_spell_cast`:
  - `effect.kind == "damage"` → rola dice via `roll_dice`, aplica
    `set_hp` no target, emite `damage` event com `via: "spell"`. Se
    target morre, emite `death`.
  - `effect.kind == "debuff"` → anexa `SpellEffect` component no target
    com `damage_dice` + `ticks_remaining`. (DoT vive aqui.)
  - `effect.kind == "buff"` → anexa `SpellEffect` no caster (placeholder
    p/ v0.3+ reflection).
  - Bonus: `cast.ignis` tem `dot: "burn"` embutido — além do instant
    1d6, spawna SpellEffect de burn (1d2 fire, 3 ticks).
- `Hecate._tick_spell_effects(tick)` — novo loop no `on_tick`:
  percorre entidades com `component.SpellEffect`, decrementa
  `ticks_remaining`, aplica DoT (rola dice + set_hp direto + emite
  `damage via dot`), emite `effect_expired` ao acabar.
- Novo evento: `effect_expired` (caster→target, payload spell_key+kind).
- `spell_cast` event agora carrega `target` no TOP-LEVEL (não no payload)
  — convenção consistente com `attack`, `damage` (Ares já esperava
  assim, ajuste retroativo).
- `tests/test_hecate.py` ganhou 3 tests focados:
  `test_ares_integration_damage`, `test_ares_integration_debuff_dot`,
  `test_ares_integration_buff`. 204 checks / 35 tests.
- `tests/smoke_hecate.py` — 5 cenários E2E: damage+burn, debuff puro,
  buff puro, combat dance (cast + 3 ticks da dance), full DoT cycle
  (cast + 5 ticks). Print narrativo, não assertivo (smoke).
- **Hécate v0.2.0 está completo (5 slices: 1, 2, 3, 4, 5).**
- **918 OK / 0 FAIL** (888 + 30 novos checks).
