# Cobertura e responsabilidade dos motores

> **Última sincronização:** 2026-08-18. O catálogo em `src/yggdrasil/engines.toml` é a fonte de verdade para habilitação, eventos extras e política de fallback.

| Motor | Responsabilidade atual | Evento ou estado relevante |
| --- | --- | --- |
| Tlaloc | Clima e ambiente por sala, zona e setor. | `Environment.weather`, `tlaloc.zone_weather`, `zone_weather_changed`. |
| Ares | Combate, dano e integração de efeitos mágicos. | `attack`, `state_change`, `spell_cast`. |
| Izanami | Morte, corpo no templo, alma na zona especial, esferas, respawn espiritual e ressurgimento. | `death`, `ghost_entered`, `soul_sphere_acquired`, `resurrection`. |
| Interactions | Nós interagíveis, regeneração e exaustão contextual. | Clima por sala, estação e estado de nós por tick. |
| Angra | Coleta, crafting, checks de habilidade e XP de uso. | Dados de inventário e habilidade. |
| Hermes | Canais, correio, idioma e mensageiro. | `player_message`. |
| Hécate | Conjuração declarativa, alvo hostil ou espiritual, dano/DoT, cura e salvaguardas. | `cast_attempt`, `spell_cast`. |
| Jordh | Calendário, estações, luas, cultivo e solo. | Estado mundial por tick. |
| Kairós | Fases temporais determinísticas. | Fase global e `time_phase`. |
| Midas | Carteira de cobre, mercado P2P e economia local. `on_tick` recalcula cotação a cada `quote_interval_ticks` (drift determinístico via `quote_seed`, faixa 0.5–2.0) e expira ofertas P2P; transferências entre carteiras com `tax_rate` configurável; cotação perturbada por `citadel_horde_mobilized` e `resource_delivered`. Telemetria `quote_updated`. Carteira isolada por personagem. | `quest_completed`, `citadel_horde_mobilized`, `resource_delivered`; estado persistido (wallets/shop_stock/quotes). |
| Moiras | Quests declarativas com **ciclo completo**: aceite, abandono, progresso, expiração, falha por `fail_on`, reentrada com cooldown, pré-requisitos, cap por ator, telemetria `quest_completed`/`quest_expired`/`quest_failed`. Catálogo ampliável via `config["catalog"]`. | `room_entered`, `death`, `gather_success`, `resurrection` (e demais declarados). |
| Athena | Intenções de NPC, patrulha e caçadores de recompensa. | `attack`, `room_entered`. |
| Týr | Reputação, juramentos e facções. Reputação agora é **reativa**: mapeamento declarativo `attack`/`death`/`room_entered`/`gather_success`/`citadel_project_completed`/`quest_completed` em deltas por facção, com cap diário (50 por facção, 200 global) e telemetria `reputation_changed`. | `attack`, `death`, `room_entered`, `gather_success`, `quest_completed`, `citadel_project_completed`; reputação persistida. |
| Kali | Mutações, efeitos temporários e suas expirações. Aceita múltiplas mutações co-existentes com snapshot JSON; fontes declarativas em `MUTATION_SOURCES` para `spell_cast`, `gather_success` (bioma contaminado), `item_used` (cursed/blessed), `death` (resíduo espiritual na vítima) e `citadel_project_completed` (bênção). Política de empilhamento configurável (`replace`/`stack`/`refresh`), cap de 16 simultâneas, telemetria `mutation_applied`/`mutation_expired`. Compat: API legada `apply`/`describe`. | `death`, `spell_cast`, `gather_success`, `item_used`, `citadel_project_completed`; `Mutation` component. |
| Citadel | Logística, obras, Alphas, mercado, relações regionais e hordas agregadas de Omphália. | `resource_delivered`, `citadel_project_completed`, `citadel_leader_changed`, `citadel_horde_mobilized`. |

## Cobertura vigente

`engine/tests/test_world_expansion.py` contém 40 testes de regressão que validam zonas, VNUMs, conexões, progressão, combate, fabricação, estado cívico, microclima por sala, pressão sazonal, separação corpo–alma, rito declarativo de ressurreição, respawn espiritual, esferas persistentes e seus consumidores canônicos. `engine/tests/test_tyr.py` adiciona 20 cenários focados em Týr: API, reativo por evento, anti-farm (cap por facção e global) e configuração. `engine/tests/test_kali.py` adiciona 27 cenários cobrindo API legada e nova, fontes declarativas de mutação, empilhamento (replace/stack/refresh), cap de simultaneidade, expiração por tick, telemetria e leitura de snapshot legado. `engine/tests/test_moiras.py` adiciona 22 cenários de ciclo completo de quest: aceite, abandono, progresso, conclusão com telemetria, expiração por tick, falha por `fail_on`, reentrada com cooldown, pré-requisitos, cap e isolamento entre atores. `engine/tests/test_midas.py` adiciona 40 cenários de mercado: carteira, transferências com taxa, cotação periódica, estoque de balcão, ofertas P2P com expiração, histórico com cap, reações a eventos de Citadel e configuração. `tests/conftest.py` padroniza o path e isola o estado vivo da suíte. `scripts/smoke_multiplayer.py` abre duas identidades web concorrentes, percorre a topologia urbana, fabrica na Rua dos Ofícios e confirma status OSC, corrupção e reconexão.

O estado vivo é compartilhado por motores e sessões através de `src/shared/live_state.py`; esse helper é a única API de persistência JSON atômica do núcleo. A camada web amplia contratos, placar e grupos cooperativos, mas não substitui a autoridade Python para combate, provas de caçada ou estado da personagem.

O contrato detalhado de clima, ecologia e pós-vida está em [world-ecology-afterlife-2026-08-18.md](world-ecology-afterlife-2026-08-18.md). Ele deve ser consultado antes de criar zonas, recursos ou recompensas que dependam de microclima, estações ou legado espiritual.
