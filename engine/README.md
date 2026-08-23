# Aethernus

MUD text-first escrito em **Python 3.11+ asyncio puro, sem dependências externas**, ambientado no mundo de **Aetherion** e movido pelo **Yggdrasil** (tronco) + 15 motores isolados por competência.

> Referências de design: Tolkien (lore denso) + Stephen King / Conan (combate brutal e grounded). Veja [`docs/architecture.md`](docs/architecture.md) §1.1 para os 8 pilares.

> **Última sincronização:** 2026-08-17.
> **Versão declarada do núcleo:** `0.2.0` (ver `pyproject.toml`).
> **Status:** 15 motores configurados, 20 zonas públicas, Limbo exclusivamente de teste, persistência JSON atômica por personagem e por cidade, e bridge WebSocket autenticada para o cliente web.

---

## Quick Start

```powershell
# 1. Subir o servidor (Python 3.11+ requerido)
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

## Estado atual do projeto

- **20 zonas públicas** em `data/world/`, com transições bidirecionais; Valedouro (`01/01/01/02`) reúne 48 salas urbanas, serviços e passagens condicionais. O Limbo (`01/01/01/01`) é exclusivo para ensaio; o spawn público é `R010101020001` (Portão do Dique).
- **15 motores configurados**: Tlaloc, Ares, Izanami, Interactions, Angra, Hermes, Hécate, Jordh, Kairós, Midas, Moiras, Athena, Týr, Kali e Citadel.
- **Sessão persistente**: `PlayerSession` restaura posição, tags, herança, vocação e árvore de habilidades usando `shared.live_state`; a escrita é atômica em `live/players/`.
- **Integração web**: bridge Node.js (Manus-free desde 2026-08-23) → Telnet interno → frame OSC de status → terminal e painéis React. A bridge usa a porta interna `4010`; o núcleo isolado preserva o padrão `4000`. O "login" é character_key direto — o cliente envia `@AETHERNUS_WEB` no frame de WS e o engine cria/restaura o personagem pelo `characterKey`.
- **Progressão**: heranças, vocações, curva de XP, treino com recarga e nós de vocação desbloqueados por proficiência.
- **Recompensas**: Athena gera caçadores e provas; contratos e grupos cooperativos são protegidos no servidor web e refletem as provas do mundo.
- **Valedouro vivo**: o motor Citadel mantém estoques, consumo, caravanas, escassez, obras, Alphas, relações e hordas agregadas em `live/citadel/sarn.json`; a recuperação local por `last_processed_at` recompõe o período offline de forma determinística. Portas usam requisitos declarativos de obra, senha e fase de Kairós.
- **Pipeline de morte completa**: dano → `death` event → corpse + soul + ghost.
- **Pipeline de gather/craft**: node → coleta → inventário → recipe → output (com skill check + per-slot weight + quality_bonus).
- **Pipeline de magia (Hécate)**: codex scroll → study → aprende verb/element/adverb/fusion → catalisador consome → cast ignis → spell_cast event → Ares aplica damage + DoT/buff.
- **Spawn via manifesto** (zone.json): o `zone.json` controla onde cada entidade vive. O mesmo blueprint de node pode spawnar em N salas sem duplicação.
- **i18n bilíngue** (EN + pt-BR), com o padrão `engine retorna reason+params → comando traduz via session.t()`. A fonte canônica de PT continua em `data/i18n/pt_manifest.json`.
- **Hermes completo**: 10 canais (say/tell/reply/gossip/whisper/shout/holler/grats/gemote/ask) + 8 toggles + mail (correio offline com expiração) + language (barreiras de compreensão) + messenger (courier NPC abstrato).
- **Sistema de cores ANSI** (24 cores): mobs em vermelho, nodes em ciano, items em branco, exits em azul, headers em bold. Toggle `nocolor` desativa.
- **Telnet puro** (sem dependência externa).
- **Validação atual**: 30 testes de regressão do núcleo em `engine/tests/test_world_expansion.py` e smoke multiplayer de duas identidades em `scripts/smoke_multiplayer.py`.

---

## Documentos

O índice completo está em [`docs/README.md`](docs/README.md). Os pontos de partida são:

- **[`docs/architecture.md`](docs/architecture.md)** — o "porquê". Visão, pilares, topologia, VNUM, runtime, eventos, decisões e glossário. **Leia primeiro.**
- **[`docs/development.md`](docs/development.md)** — o "como". Guia do dev, testes, i18n, anti-patterns, cores, Hermes e Hécate.
- **[`docs/quality/engine-coverage.md`](docs/quality/engine-coverage.md)** — a cobertura e a responsabilidade efetiva dos motores.
- **[`docs/design/cidadela-viva.md`](docs/design/cidadela-viva.md)** — Valedouro: cidade-base, governo, economia, obras, segredos, relações e recuperação offline.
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
│   ├── engines/           # 15 motores em pacotes isolados
│   │   ├── tlaloc/        # clima (mínimo)
│   │   ├── ares/          # combate (modelo v0.2 — 1 round/tick) + spell_cast
│   │   ├── izanami/       # morte (corpse + soul + ghost)
│   │   ├── interactions/  # nodes do mundo + regeneração (serviço)
│   │   ├── angra/         # gather + craft + skin + skill check
│   │   ├── hermes/        # comunicação (5 slices: canais/toggles/mail/language/messenger) — v0.2.0
│   │   ├── hecate/        # magia arcana, alvo hostil, dano e DoT
│   │   ├── jordh/         # ecossistema, estações e cultivo
│   │   ├── kairos/        # fases determinísticas do tempo
│   │   ├── midas/         # cobre e economia local
│   │   ├── moiras/        # quests e progresso
│   │   ├── athena/        # IA de NPC e caçadores
│   │   ├── tyr/           # facções e reputação
│   │   ├── kali/          # mutações com expiração
│   │   └── citadel/       # simulação cívica de Valedouro
│   ├── session/           # PlayerSession
│   └── shared/            # cross-engine utils (reservado)
├── data/
│   ├── world/             # 20 zonas públicas + Limbo de teste
│   │   # zone.json e world_manifest.json definem spawns e entradas
│   ├── hecate/            # data files do motor de magia (elements, adverbs, effects)
│   └── i18n/              # pt_manifest.json (fonte canônica PT-BR, 301 keys)
├── scripts/               # sync_translations.py (JSON → player.py)
├── tests/                 # test_world_expansion.py (30 regressões do núcleo atual)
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
# Regressões do núcleo
python3 -m unittest discover -s engine/tests -p 'test_*.py' -v

# Smoke concorrente de duas identidades web
python3 scripts/smoke_multiplayer.py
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
| v0.2.x+ | Live state JSON, 20 zonas, Kairós, Midas, Moiras, Athena, Týr e Kali | **done** (2026-08-17) |
| web     | OAuth, bridge WebSocket, perfis, contratos e grupos cooperativos | **done** (2026-08-17) |
| v0.8.0  | Omphália: cidade-base viva, logística, governo Alpha, obras e recuperação offline | **done** (2026-08-17) |
| v0.6.0  | Subprocess isolation de motores                          | planned  |

Detalhes: [`docs/architecture.md`](docs/architecture.md) §7.

---

## Licença

Privado, em desenvolvimento. Veja `_archive/v0.1-failed/README.md` para o histórico de uma versão anterior (DikuMUD/Circle port em Python — Vitalia Reborn).
