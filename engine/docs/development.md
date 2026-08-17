# DEVELOPING — Guia do Desenvolvedor Aethernus

> Como rodar, testar, debugar, e contribuir no Aethernus.
> Última atualização: 2026-08-13 (Jordh v0.2 REBUILT — 7 seasons + 2 luas + 8 fases)

## TL;DR

```bash
# Roda o servidor telnet
python -m yggdrasil.server

# Roda o suite completo de testes
python -m tests

# Roda um smoke específico
python -m tests.smoke_hecate

# Sincroniza PT translations a partir do JSON canônico
python scripts/sync_translations.py

# Verifica cast damage em mob real (Hécate+Ares integration)
python -B tools/verify_cast_damage.py
```

## Estrutura de testes

Aethernus tem **dois níveis de teste**:

### 1. `tests/test_*.py` — Unit tests (rode automaticamente)

- **29 arquivos**, **1080+ testes**.
- Roda em `python -m tests` (o `__main__.py` descobre todos `test_*.py`).
- Devem ser **rápidos** (< 5s) e **determinísticos**.
- Cobrem: i18n, motor Angra, Ares, Tlaloc, Izanami, Hermes (5 slices), **Hécate (5 slices)**, **Jordh (slice 1: ciclo de tempo)**, color system, sync de translations, telnet, etc.
- Pra rodar um só: `python -m tests.test_hecate`.

### 2. `tests/smoke_*.py` — Smoke tests (manuais)

- **22+ arquivos**, **~80 cenários** end-to-end.
- **NÃO** rodam no `python -m tests` (filtro só pega `test_*`).
- Mais lentos e interativos — simulam jogadores reais.
- Cenários comuns: boot, combate, craft, cores, socials, **cast em mob (Hécate+Ares)**, etc.

**Como rodar smoke tests:**

```bash
# Um smoke
python -m tests.smoke_hecate
python -m tests.smoke_hermes_messenger
python -m tests.smoke_combat
python -m tests.smoke_colors

# Todos os smokes (loop manual)
Get-ChildItem tests/smoke_*.py | ForEach-Object { python -m "tests.$($_.BaseName)" }
```

### Quando usar cada um

| Situação | Use |
|----------|-----|
| Adicionei uma função nova | `test_*.py` (cobre unitariamente) |
| Refatorei uma feature existente | `test_*.py` (cobre regressão) |
| Quero ver o fluxo end-to-end | `smoke_*.py` (cobre integração) |
| Vou fechar uma versão / release | Ambos |
| Debug de bug estranho | Smoke + print + debug |

## i18n — Adicionando uma nova tradução

### Fluxo padrão (3 passos)

1. **Adicione a chave no EN block** em `src/session/player.py`:
   ```python
   "en": {
       ...
       "minha.nova.key": "My new key translation.\r\n",
   }
   ```

2. **Adicione a tradução no JSON canônico** `data/i18n/pt_manifest.json`:
   ```json
   {
     "translations": {
       "minha.nova.key": "Minha nova tradução.\r\n",
       ...
     }
   }
   ```

3. **Sincronize**:
   ```bash
   python scripts/sync_translations.py
   ```

O script:
- Lê o JSON
- Lê o EN block
- Constrói PT block (JSON overrides + EN-as-fallback)
- Reescreve o PT block em player.py

**Verificação automática** (rodar depois):
```bash
python -m tests.test_sync_translations
```

### Adicionando várias chaves de uma vez (script seguro)

Se você tem 5+ chaves novas, use o pattern seguro (NÃO use slicing do PT block — isso destrói o PT block!):

```python
# Crie /tmp/add_keys.py
import ast, re, json
from pathlib import Path

PLAYER_PY = Path("src/session/player.py")
JSON_FILE = Path("data/i18n/pt_manifest.json")

# 1. Adicione ao EN inline
text = PLAYER_PY.read_text(encoding="utf-8")
# ... (edita o EN block, adiciona as keys novas)

# 2. Adicione ao JSON
data = json.loads(JSON_FILE.read_text(encoding="utf-8"))
data["translations"]["minha.nova.key"] = "Minha nova tradução.\r\n"
JSON_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

# 3. Sync
import subprocess
subprocess.run(["python", "scripts/sync_translations.py"], check=True)
```

## Cores ANSI

O sistema tem 24 cores em `src/yggdrasil/colors.py`. Templates i18n usam tokens `{c_X}`:

- `{c_mob}` — vermelho (mobs)
- `{c_node}` — ciano (nodes interagíveis)
- `{c_item}` — branco (itens)
- `{c_exit}` — azul (saídas)
- `{c_header}` — branco bold (cabeçalhos)
- `{c_player}` — amarelo brilhante (outros players)
- `{c_player_self}` — amarelo bold (você mesmo)
- `{c_reset}` — reset

Toggle por player: `nocolor` (aliases: `cor`, `cores`, `color`, `mono`, `semcor`, `nocor`).

**Testar**:
```bash
python -m tests.test_colors    # 110 tests unitários
python -m tests.smoke_colors   # 4 cenários visuais
```

## Hermes — Motor de Comunicação

Hermes v0.2.0 cobre 5 slices (slices 1, 2a, 2b, 2c, 2d):

| Slice | Função | Tests |
|-------|--------|-------|
| 1 | `say`, `tell`, `reply`, `gossip` | `test_hermes.py` (41) |
| 2a | +6 canais (whisper/shout/holler/grats/gemote/ask) + 8 toggles | `test_hermes2a.py` (31) |
| 2b | `mail` (correio offline) | `test_hermes_mail.py` (37) |
| 2c | `language` (barreiras de compreensão) | `test_hermes_language.py` (25) |
| 2d | `messenger` (courier NPC abstrato) | `test_hermes_messenger.py` (45) |

Total: **179 tests Hermes + 53 keys de i18n (comms/mail/language/messenger)** + 15 tests de sync_translations + 110 tests de cores.

## Hécate — Motor de Magia Arcana

Hécate v0.2.0 cobre 5 slices (slices 1, 2, 3, 4, 5):

| Slice | Função | Tests |
|-------|--------|-------|
| 1 | Fundação + `cast <verb> <element>` 1-elemento (ignis, aer, etc) | `test_hecate.py` parte 1 (35 tests) |
| 2 | Fusões 2+ elementos + fizzle (unstudied 100%, studied 0%) | `test_hecate.py` parte 2 (fizzle_e2e) |
| 3 | `study` codex scrolls + codex persistence + 12 catalisadores | `test_hecate.py` parte 3 (codex_*) |
| 4 | Tiers 2/3 (incendium/pyra/etc) + save rolls (para/rod/petri/breath/spell) | `test_hecate.py` parte 4 (t23_e2e, save_roll) |
| 5 | Integração Ares: `spell_cast` event → damage via `set_hp` + SpellEffect (DoT/buff) | `test_hecate.py` parte 5 (ares_integration_*) |

Total: **204 tests Hécate** + `tests/smoke_hecate.py` (5 cenários E2E) + **301 keys de i18n** (hecate.* + hecate.error.* + hecate.study.* + hecate.fizzle.* + hecate.codex.*).

### Data files (Hécate)
- `data/hecate/elements.json` — 18 elementos (6 tipos × 3 tiers), nomes latin canônico + PT alias
- `data/hecate/adverbs.json` — 3 adverbs (self/target/room)
- `data/hecate/effects.json` — 48 effects (8 verbs × 6 t1 elements); `cast.ignis` tem `dot: "burn"` (1d2 fire, 3 ticks)

### Arquitetura (engine-side target resolution, padrão MUD)
- `cmd_cast` (`src/commands/hecate.py`) é fino: só faz parse + emit `cast_attempt`
- Hécate (`src/engines/hecate/`) resolve o target via `mob_loader.find_by_name()` engine-side (Discworld/MUDE-style)
- Pré-validação no Hécate (`_resolve_target`) ANTES de `spend_mp` — cast sem alvo válido = erro, MP NÃO gasto
- Ares (`src/engines/ares/`) ouve `spell_cast` event, aplica damage via `set_hp`, anexa SpellEffect (DoT/buff)
- Hécate on_tick tick-down SpellEffects (DoT damage + expira effects)

### Workflow de mudança (Hécate)
1. Mudar código em `src/engines/hecate/` ou `src/commands/hecate.py`
2. `python -B -m tests.test_hecate` — confirma regressão
3. `python -B tools/verify_cast_damage.py` — confirma cast real com damage em mob
4. `python -B -m tests` — full suite
5. Restart dev server

## Jordh — Motor de Ecossistema & World State (v0.2 REBUILT)

Jordh v0.2 REBUILT cobre 5 slices entregues (após reversão):

| Slice | Função | Tests |
|-------|--------|-------|
| 1 | **Cycle de tempo determinístico** (1 tick = 3s real, 20 ticks = 1h, 24h = 1d, 28d = 1m, 13m = 1y = 364d, 7 seasons × 52d) + **2 luas** (Vael 28d / Dusca 35d, 8 fases canônicas) | `test_jordh.py` (105 checks) |
| 2 | **Weather reaction** (Tlaloc → Jordh regen modifiers via reactions.json) | incluido |
| 3 | **Plant lifecycle** (timings em DIAS, plant/harvest commands) | incluido |
| 4 | **Soil depletion** (overgather degrada soil_health, recovery por season) | incluido |
| 5 | **Seasonal effects** (multipliers per-kind per-season, tabela em cmd_season) + **cmd_moon** (display das fases) | incluido |

### Modelo do tempo (binding input, confirmado)

```
1 tick = 3s real-time
20 ticks = 1 hora in-world
24 horas = 1 dia in-world (480 ticks)
28 dias = 1 mês in-world (13.440 ticks)
13 meses = 1 ano in-world (364 dias, 174.720 ticks)
7 seasons × 52 dias = 364 (alinha com ano)
```

**7 seasons canônicas** (geradas pelo Aetherion LORE-Agent, multi-root, sem AS): `verge`, `loam`, `cairn`, `hale`, `shorn`, `brume`, `hollow`.

**2 luas**:
- **Vael** (28d cycle, offset 0)
- **Dusca** (35d cycle, offset 18)
- Invariante estrutural: quando Vael está em fase `new` (D=0), Dusca está em fase `full`. Em outros dias, o offset varia (cycles diferentes, drift natural).
- **8 fases canônicas**: `new`, `waxing_crescent`, `first_quarter`, `waxing_gibbous`, `full`, `waning_gibbous`, `last_quarter`, `waning_crescent`.

### Comandos Jordh (handler-side)
- `time` / `hora` / `tempo` — mostra day, season, hour, weather
- `season` / `estação` — descreve season + tabela de modifiers ativos
- `moon` / `luas` — mostra phase de Vael e Dusca
- `plant <seed> <node>` / `plantar` — planta seed num node
- `harvest <node>` / `colher` — colhe crop mature

### Arquivos (Jordh v0.2 REBUILT)
- `data/jordh/reactions.json` — weather + season effects (declarative, 7 seasons)
- `data/jordh/plant_lifecycle.json` — timings em DIAS
- `src/engines/jordh/state.py` — WorldState + derive_state() (single source of truth: hour/day/month/season/moon)
- `src/engines/jordh/moon.py` — get_moon_state, are_moons_opposite, get_moons_state
- `src/engines/jordh/reactions.py` — Reactions class
- `src/engines/jordh/lifecycle.py` — Lifecycle class (timings em DIAS)
- `src/engines/jordh/__init__.py` — Jordh engine
- `src/engines/jordh/config.toml` — ticks_per_hour, days_per_season, etc
- `src/commands/jordh.py` — cmd_time, cmd_season, cmd_moon, cmd_plant, cmd_harvest

### Workflow de mudança (Jordh)
1. Mudar código em `src/engines/jordh/` ou `src/commands/jordh.py`
2. `python -B -m tests.test_jordh` — confirma regressão (105 checks)
3. `python -B tools/verify_jordh.py` — confirma smoke E2E
4. `python -B -m tests.test_i18n_placeholders` — confirma paridade i18n
5. `python -B -m tests` — full suite
6. Restart dev server

## Anti-patterns (gotchas que já nos mordaram)

### 1. NUNCA use `text[pt_start:pt_end] = new_content` no PT block

Sempre use `python scripts/sync_translations.py` ou o pattern do `recover_and_add_*.py` (parse EN, rebuild PT inteiro).

**Sintoma do bug**: PT block fica com só as keys novas, perde as 200+ originais.

### 2. Em `PlayerSession.t()`, ordem é `apply_colors` → `format`

Tokens `{c_X}` quebram o `str.format()` se ficarem no template. Aplique cores ANTES de format.

**Sintoma**: `look` mostra `{name}` literal em vez de `Goblin`.

### 3. Skill checks usam d100 + difficulty — tests podem ser flaky

Use `random.seed(42)` no test se quiser determinismo.

### 4. PowerShell não é bash

- `&&` → `;` (ou use statements separados)
- `ls -la` → `Get-ChildItem`
- `head/tail/grep/wc` → `Get-Content` / `Select-Object` / `Select-String` / `Measure-Object`
- Encoding: use `PYTHONIOENCODING=utf-8` antes de `python` quando o output tiver `→`, `ç`, `ã`, etc.

## Roadmap

Veja `ENGINES.md` pra lista completa de motores e roadmap.
- **v0.1.x** ✅ — Yggdrasil + 5 motores + O Limbo
- **v0.2.0** ✅ — Hermes (5 slices completos) + cores + polish
- **v0.2.0** ✅ — Hécate (5 slices completos, **integração Ares**) + 962 testes OK
- **v0.2.1** ✅ — Jordh v0.2 REBUILT (5 slices: cycle determinístico 1tick=3s/20t=1h/13m×28d×7seasons + 2 luas Vael/Dusca com 8 fases + weather + plant + soil + seasonal + 5 comandos; 105 tests Jordh; smoke E2E `tools/verify_jordh.py`)
- **v0.3.0** (próximo) — Kairós (tempo) + Midas (economia) + Moiras (quests) + Athena (NPC IA) + Hécate v0.3 (class table, WIS regen, real NPC courier)
