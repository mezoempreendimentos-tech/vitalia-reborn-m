# Matriz de cobertura dos motores — Expansão Aethernus

Este registro separa o **escopo histórico** do núcleo do escopo que foi ampliado nesta entrega. A cópia atual do projeto não contém `ENGINES.md`; por isso, a fonte canônica para o runtime é `src/yggdrasil/engines.toml`, cruzada com o roadmap em `ARCHITECTURE.md`.

| Motor | Papel no mundo | Evidência de runtime | Validação funcional |
| --- | --- | --- | --- |
| Kairós | Fases temporais globais | `engines.toml` | `test_all_expansion_engines_are_enabled_and_kairos_updates_world_time` |
| Midas | Carteira, compra, venda e recompensa | `engines.toml`, `commands/world.py` | `test_midas_persiste_carteira_por_personagem` e smoke `carteira` |
| Moiras | Aceite e acompanhamento de quests | `engines.toml`, `commands/world.py` | `test_moiras_isola_quests_por_personagem` e smoke `aceitar` |
| Athena | Intenção determinística de NPCs | `engines.toml` | `test_athena_define_intencao_para_npc_posicionado` |
| Týr | Reputação e juramentos de facção | `engines.toml`, `commands/world.py` | `test_tyr_isola_reputacao_por_personagem` e smoke `jurar` |
| Kali | Mutações persistentes | `engines.toml`, `commands/world.py` | `test_kali_persiste_mutacao_por_personagem` e smoke `mutações` |
| Estado vivo | Persistência JSON atômica dos motores | `shared/live_state.py` | testes de isolamento e smoke com duas identidades |

Os motores legados já presentes — Tlaloc, Ares, Izanami, Interactions, Angra, Hermes, Hécate e Jordh — permanecem habilitados no catálogo do runtime. Esta expansão não substitui seus contratos existentes; integra os motores documentados como pendentes no roadmap e garante que a superfície web receba seus estados estruturados.

> A validação multiplayer abre duas identidades simultâneas no mesmo processo `asyncio`, atravessa a primeira fronteira entre zonas e executa `aceitar`, `jurar`, `carteira`, `hora` e `mutações`, exigindo respostas textuais e o frame de status enriquecido.
