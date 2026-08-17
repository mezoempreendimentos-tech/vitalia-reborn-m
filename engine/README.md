# Aethernus

MUD text-first escrito em **Python 3.12+ asyncio puro, sem dependências externas**, ambientado no mundo de **Aetherion** e movido pelo **Yggdrasil** (tronco) + 8 motores isolados por competência.

> Referências de design: Tolkien (lore denso) + Stephen King / Conan (combate brutal e grounded). Veja [`docs/architecture.md`](docs/architecture.md) §1.1 para os 8 pilares.

> **Última sincronização:** 2026-08-13 (Jordh v0.2 REBUILT — 7 seasons × 52d, 2 luas Vael 28d / Dusca 35d, 8 fases canônicas)
> **Versão do projeto:** v0.3.3-Jordh-Rebuilt (ver `pyproject.toml`).
> **Status:** fundação validada — **8 motores** rodando (Tlaloc, Ares, Izanami, Interactions, Angra, Hermes, **Hécate**, **Jordh**), 1 zona jogável (**6 salas** — 4 originais + Whisper Gallery + Arcane Sanctum), **1080+ testes OK / 0 FAIL**, **i18n 423 chaves** (EN ∩ PT 100%), sistema de cores ANSI.

---

## Quick Start

```powershell
# 1. Subir o servidor (Python 3.12+ requerido)
python main.py

# 2. Em outro terminal, conectar via telnet
telnet 127.0.0.1 4000
```

Sobrescreva host/porta:

```powershell
python main.py --port 5000
$env:YGGDRASIL_TELNET_PORT=5000; python main.py
```

No cliente telnet, tente:

```
olhar                # ver a sala (O Vazio) — mobs em vermelho, nodes em ciano
norte                # mover pra A Primeira Forma
olhar                # auto-look mostra a nova sala + saídas
atacar espectro      # entrar em combate com o shadow wraith (na Arena)
beber                # beber do node drinkable (poço)
coletar tangerina    # gather de fruit do node
estudar pergaminho   # aprender receita do scroll
cozinhar             # iniciar o state machine de craft
lançar ignis         # conjurar magia (auto-cast, self)
lançar ignis espectro # conjurar magia no mob (resolve nome→entity_id, padrão MUD)
estudar pergaminho   # aprender codex scroll (Hécate — ignis/aer/etc)
codex                # ver vocabulário mágico conhecido
inventário           # ver o que carrega
ajuda                # lista de comandos por domínio
dizer olá            # say (room-local) — visível pra quem está na sala
contar alice = oi / tudo                        # mail (correio offline)
contar alice = oi / tudo via mensageiro         # mail via courier (entrega atrasada)
language            # ver suas línguas e compreensão
nocolor             # desativar cores ANSI (alias PT: cor, cores, mono)
```

Aliases em **inglês** (`look`, `north`, `attack`, `gather`, `cast`, ...) também funcionam — `command_aliases.toml` mapeia tudo.

---

## O que é o projeto

- **1 zona jogável** (O Limbo — `data/world/01/01/01/01/`): **6 salas** (O Vazio, A Primeira Forma, A Arena das Sombras, A Cozinha do Lar, **A Galeria dos Sussurros**, **O Sanctum Arcano**), **2 mobs** (M001 shadow wraith, **M002 wraith apprentice**), 6 nodes, **9 objetos** (incluindo 2 codex scrolls pra Hécate), **26 materiais** (14 base + 12 catalysts), **2 receitas** (fruit_tart + elven_fruit_tart).
- **8 motores rodando**:
  - `tlaloc` (clima), `ares` (combate), `izanami` (morte), `interactions` (nodes do mundo), `angra` (gather/craft/skin),
  - `hermes` (comunicação — 5 slices completos: canais + toggles + mail + language + messenger),
  - **`hecate` (magia arcana — 5 slices: cast 1-elem, fusões + fizzle, study + codex + catalisadores, tiers 2/3 + save rolls, integração Ares com damage + DoT/buff)**,
  - **`jordh` (ecossistema — v0.2 REBUILT: cycle de tempo determinístico (1 tick = 3s, 20 ticks = 1h), 13 meses × 28d = 364d, 7 seasons (verge/loam/cairn/hale/shorn/brume/hollow) × 52d, 2 luas (Vael 28d / Dusca 35d, 8 fases canônicas), weather reaction, plant lifecycle (em DIAS), soil depletion, seasonal effects; comandos time/season/moon/plant/harvest + smoke E2E)**.
- **Pipeline de morte completa**: dano → `death` event → corpse + soul + ghost.
- **Pipeline de gather/craft**: node → coleta → inventário → recipe → output (com skill check + per-slot weight + quality_bonus).
- **Pipeline de magia (Hécate)**: codex scroll → study → aprende verb/element/adverb/fusion → catalisador consome → cast ignis → spell_cast event → Ares aplica damage + DoT/buff.
- **Spawn via manifesto** (zone.json): o `zone.json` controla onde cada entidade vive. O mesmo blueprint de node pode spawnar em N salas sem duplicação.
- **i18n bilíngue** (EN + pt-BR) com **301 chaves player-facing**, pattern `engine retorna reason+params → comando traduz via session.t()`. Fonte canônica de PT em `data/i18n/pt_manifest.json` + sync script.
- **Hermes completo**: 10 canais (say/tell/reply/gossip/whisper/shout/holler/grats/gemote/ask) + 8 toggles + mail (correio offline com expiração) + language (barreiras de compreensão) + messenger (courier NPC abstrato).
- **Sistema de cores ANSI** (24 cores): mobs em vermelho, nodes em ciano, items em branco, exits em azul, headers em bold. Toggle `nocolor` desativa.
- **Telnet puro** (sem dependência externa).
- **1080+ testes verdes** (29 test files, +1 Jordh) + 22+ smoke tests manuais.

---

## Documentos

O índice completo está em [`docs/README.md`](docs/README.md). Os pontos de partida são:

- **[`docs/architecture.md`](docs/architecture.md)** — o "porquê". Visão, pilares, topologia, VNUM, runtime, eventos, decisões e glossário. **Leia primeiro.**
- **[`docs/development.md`](docs/development.md)** — o "como". Guia do dev, testes, i18n, anti-patterns, cores, Hermes e Hécate.
- **[`docs/quality/engine-coverage.md`](docs/quality/engine-coverage.md)** — a cobertura e a responsabilidade efetiva dos motores.
- **`README.md`** — este arquivo. Como subir e jogar.
- **`pyproject.toml`** — configuração Python, versão e dependências.
- **`main.py`** — ponto de entrada.

---

## Estrutura

```
Aethernus - Minimax/
├── src/
│   ├── yggdrasil/         # tronco (bus, tick, tag_store, server, telnet,
│   │   #                  #   zone_manifest, room_loader, mob_spawn, loaders,
│   │   #                  #   i18n, protocol, engine_host, fallback, ...)
│   │   # commands/ (shim) # compat: re-exporta de src/commands/ pra legacy callers
│   ├── commands/          # pacote canônico (registry, look, combat,
│   │   #                  #   movement, needs, angra, hecate, meta, character,
│   │   #                  #   comms, info, items, magic, socials, toggles, util, wiz)
│   ├── engines/           # 7 motores em pacotes isolados
│   │   ├── tlaloc/        # clima (mínimo)
│   │   ├── ares/          # combate (modelo v0.2 — 1 round/tick) + spell_cast
│   │   ├── izanami/       # morte (corpse + soul + ghost)
│   │   ├── interactions/  # nodes do mundo + regeneração (serviço)
│   │   ├── angra/         # gather + craft + skin + skill check
│   │   ├── hermes/        # comunicação (5 slices: canais/toggles/mail/language/messenger) — v0.2.0
│   │   └── hecate/        # magia arcana (5 slices: 1-elem/fusões-fizzle/study-codex/tiers-saves/Ares-int) — v0.2.0
│   ├── session/           # PlayerSession
│   └── shared/            # cross-engine utils (reservado)
├── data/
│   ├── world/01/01/01/01/ # O Limbo (1 zona, 6 salas, 2 mobs, 6 nodes)
│   │   # zone.json tem o manifesto de spawn (rooms, qty, respawn_ticks)
│   ├── hecate/            # data files do motor de magia (elements, adverbs, effects)
│   └── i18n/              # pt_manifest.json (fonte canônica PT-BR, 301 keys)
├── scripts/               # sync_translations.py (JSON → player.py)
├── tests/                 # 28 test files (962+ OK) + 22+ smoke_* manuais
├── tools/                 # scripts utilitários (verify, transcoder, run_dev_server, run_race)
├── _archive/              # tentativas anteriores (não usar)
│   ├── v0.1-failed/       # Vitalia Reborn (DikuMUD/Circle port)
│   ├── migration-scripts/ # patch.py, check.py
│   └── debug-tools/       # dump_*.py, debug_*.py
├── _research/             # notas históricas de pesquisa
├── docs/                  # arquitetura, desenvolvimento, gameplay, qualidade e pesquisa
├── README.md              # como rodar
└── pyproject.toml
```

---

## Como o spawn funciona (zone.json)

O spawn é dirigido pelo `data/world/<MM>/<CC>/<RR>/<ZZ>/zone.json`, **não**
pelos blueprints. Cada entrada em `spawn` referencia um VNUM (de
`mobs.json` ou `nodes.json`) e diz em quais salas ele vive:

```json
{
  "zone_name": {"en": "The Limbo", "pt": "O Limbo"},
  "spawn_rules": {
    "respawn_check_interval_seconds": 60,
    "max_entities_per_room": 10
  },
  "spawn": [
    {
      "vnum": "M010101010001",
      "type": "mob",
      "rooms": ["R010101010003"],
      "qty": 1,
      "respawn_ticks": 60
    },
    {
      "vnum": "N010101010002",
      "type": "node",
      "rooms": ["R010101010002", "R010101010004"],
      "qty": 1
    }
  ]
}
```

**Sacada principal:** o mesmo VNUM pode estar em múltiplas `rooms` →
**1 blueprint, N instâncias** em N salas. Zero duplicação de JSON.

Exemplo real (O Limbo hoje): a tangerineira (`N010101010002`) vive em
`R010101010002` (A Primeira Forma) E em `R010101010004` (A Cozinha do
Lar) com um único blueprint em `nodes.json`.

**API pública de `ZoneManifest`:**
- `ZoneManifest.load_all(data_root)` — carrega todos os `zone.json`
- `manifest.rooms_with_spawns("mob" | "node" | None)` — lista rooms com spawns
- `manifest.spawns_in_room(room_vnum, type_=None)` — spawns que atuam numa sala
- `manifest.all_spawns()` — todos os `SpawnEntry` únicos
- `manifest.spawn_of(vnum)` / `manifest.has_spawn(vnum)` — lookup por VNUM
- `manifest.mob_vnums_in_room(room)` / `manifest.node_vnums_in_room(room)`

Detalhes: [`docs/architecture.md`](docs/architecture.md) §3.4.

---

## Como rodar os testes

```powershell
# Suite automática (708 OK / 0 FAIL)
python -m tests

# Smoke tests manuais (22 scripts, cada um roda um cenário isolado)
python -m tests.smoke_visual
python -m tests.smoke_examine
python -m tests.smoke_combat
python -m tests.smoke_hermes_messenger
# etc.
```

Detalhes em **[`docs/development.md`](docs/development.md)**.

> **Encoding no Windows:** use `PYTHONIOENCODING=utf-8` e `PYTHONUTF8=1` no
> terminal pra evitar problemas com acentos no `print` (cp1252 vs UTF-8).

---

## Convenções de código (resumo)

- **Identificadores em inglês.** Variáveis, funções, classes, módulos, chaves de config.
- **Comentários e docstrings em pt-BR.**
- **Logs e mensagens de sistema em pt-BR.**
- **Dados de lore bilíngues** (`{"en": "...", "pt": "..."}`).
- **Forma canônica dos comandos = inglês** (`look`, `north`); pt-BR é o sinônimo (`olhar`, `norte`).
- **i18n reason+params:** engines retornam `{"ok": False, "reason": str, **params}`. A camada de comando traduz via `session.t(f"{domain}.error.{reason}")` com `format(**params)`. PT-BR do jogador nunca é hardcoded em código de comando.
- **TOML** para config (não YAML, não JSON-porque-stdlib). `pyproject.toml` + `engines.toml` + `command_aliases.toml` + `engines/<x>/config.toml`.

Detalhes: [`docs/architecture.md`](docs/architecture.md) §3.6.

---

## Roadmap (resumo)

| Versão  | Entregável                                              | Status   |
|---------|---------------------------------------------------------|----------|
| v0.1.0  | Yggdrasil + 5 motores + 1 zona (O Limbo)                | **done** |
| v0.1.x  | Polish pass (i18n, docstrings, dead code, BOM, encoding) | **done** (2026-08-11) |
| v0.2.0  | **Hermes (comunicação, 5 slices completos)** + cores + polish | **done** (2026-08-11) |
| v0.2.0  | **Hécate (magia arcana, 5 slices)** + R005 (Whisper Gallery) + R006 (Arcane Sanctum) + M002 (wraith apprentice) + 12 catalysts + 2 codex scrolls | **done** (2026-08-12) |
| v0.3.0  | Kairós (tempo) + Midas (economia)                        | planned  |
| v0.3.x  | Live state em disco (`live/` espelhado)                  | planned  |
| v0.4.0  | Moiras (quests) + Athena (NPC IA) + Jörð (ecologia)     | planned  |
| v0.5.0  | Týr (facções) + Kali (mutações)                          | planned  |
| v0.6.0  | Subprocess isolation de motores                          | planned  |

Detalhes: [`docs/architecture.md`](docs/architecture.md) §7.

---

## Licença

Privado, em desenvolvimento. Veja `_archive/v0.1-failed/README.md` para o histórico de uma versão anterior (DikuMUD/Circle port em Python — Vitalia Reborn).
