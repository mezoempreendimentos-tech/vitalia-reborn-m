"""PlayerSession — gerencia a conexão de um jogador via telnet."""
from __future__ import annotations

import asyncio
import json
import logging
import os
from typing import TYPE_CHECKING, Any

from yggdrasil import component as component_mod
from yggdrasil import needs as needs_mod
from yggdrasil import position as position_mod
from yggdrasil import inventory as inv_mod
from yggdrasil import skills as skills_mod
from yggdrasil import character as char_mod
from yggdrasil import heritage as heritage_mod
from yggdrasil.bus import EventBus
from yggdrasil.colors import apply_colors
from commands.registry import CommandRegistry
from yggdrasil.component import Component
from yggdrasil.i18n import pick
from yggdrasil.room_loader import RoomLoader
from yggdrasil.tag_store import TagStore
from shared.live_state import load_json, player_path, save_json

if TYPE_CHECKING:
    from engines.hermes import Hermes
    from engines.hermes.sessions import SessionRegistry
    from yggdrasil.material_loader import MaterialLoader
    from yggdrasil.mob_loader import MobLoader
    from yggdrasil.node_loader import NodeLoader
    from yggdrasil.object_loader import ObjectLoader
    from yggdrasil.recipe_loader import RecipeLoader

log = logging.getLogger("yggdrasil.session.player")

# Stats do player
PLAYER_MAX_HP = 100
PLAYER_DEFENSE = 0
PLAYER_DAMAGE_DICE = "1d6+1"
PLAYER_DAMAGE_TYPE = "blunt"
PLAYER_WEAPON_SPEED = 3

# Perfis criados antes da remoção do devkit recebiam materiais, receitas e
# ferramentas automaticamente. A assinatura é propositalmente diferente do
# par pergaminho/faca agora disponível no chão do Limbo, para não remover itens
# que a personagem tenha recolhido no fluxo atual.
LEGACY_DEVKIT_MARKER = "development.legacy_devkit_migrated"
LEGACY_DEVKIT_SIGNATURE = frozenset({
    "O010101010003",
    "A010101010008",
    "A010101010009",
    "A010101010010",
    "A010101010012",
    "A010101010013",
    "A010101010014",
})
LEGACY_DEVKIT_ITEMS = LEGACY_DEVKIT_SIGNATURE | {"O010101010001", "O010101010006"}


def _strip_legacy_devkit(tag_store: TagStore, entity_id: str) -> bool:
    """Remove uma única vez o kit automático antigo de perfis de desenvolvimento.

    O teste pela assinatura evita apagar um pergaminho ou uma faca que tenha
    sido recolhido legitimamente da sala inicial após a migração.
    """
    if tag_store.get(entity_id, LEGACY_DEVKIT_MARKER) == "1":
        return False
    entries = inv_mod.Inventory.get_items(tag_store, entity_id)
    if not any(str(entry.get("vnum", "")) in LEGACY_DEVKIT_SIGNATURE for entry in entries):
        return False
    for entry in list(entries):
        if str(entry.get("vnum", "")) in LEGACY_DEVKIT_ITEMS:
            inv_mod.Inventory.remove_entry(
                tag_store, entity_id, entry, qty=max(1, int(entry.get("qty", 1))),
            )
    skill_component = component_mod.get(tag_store, entity_id, "Skills")
    if skill_component is not None:
        for skill_name in ("cook", "gather"):
            skill_component.tags[skill_name] = 0
            skill_component.tags[f"xp_{skill_name}"] = 0
        skill_component.tags["recipes_known"] = "[]"
        component_mod.attach(tag_store, entity_id, skill_component)
    tag_store.set(entity_id, LEGACY_DEVKIT_MARKER, "1")
    return True

# i18n strings (subset — full set in TRANSLATIONS dict)
TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": {
        "angra.unavailable": "[EN-TBD] Angra não está disponível.\r\n",
        "attack.combat_over": "A luta acabou.\r\n",
        "attack.corpse_drop": "[EN-TBD] O cadáver de {name} jaz aqui.\r\n",
        "attack.mob_dies": "{name} colapsa e morre.\r\n",
        "attack.mob_hits_you": "{name} te atinge causando {amount} de dano.\r\n",
        "attack.mob_retaliates": "{name} revida!\r\n",
        "attack.no_mobs": "[EN-TBD] Não há ninguém aqui para atacar.\r\n",
        "attack.nothing_here": "[EN-TBD] Não há '{target}' aqui.\r\n",
        "attack.target_dead": "[EN-TBD] {name} já está morto.\r\n",
        "attack.xp_gain": "[EN-TBD] Você ganha {amount} de experiência.\r\n",
        "attack.you_die": "[EN-TBD] Você caiu. Tudo fica escuro.\r\n",
        "attack.you_engage": "[EN-TBD] Você entra em combate com {name}.\r\n",
        "attack.you_hit": "[EN-TBD] Você atinge {name} causando {amount} de dano.\r\n",
        "attack.you_missed": "[EN-TBD] Você ataca {name} mas não causa dano.\r\n",
        "banner.welcome": "Welcome to the Limbo. The threshold between nothing and everything.\r\nType 'look' to see around, 'help' for commands, 'quit' to leave.\r\n",
        "commands.error": "Algo deu errado ao processar esse comando.\r\n",
        "commands.help": "Available commands:\r\n  look / olhar — see your surroundings\r\n  examine / examinar <tgt> — examine a mob, node, etc.\r\n  <direction> — move (north, south, east, west, etc.)\r\n  go <dir> / ir <dir> — move (explicit verb)\r\n  gather / coletar <node> — collect from a node\r\n  skin / esfolar <mob> — skin a dead mob (requires knife)\r\n  attack <mob> / atacar — engage a mob in combat\r\n  flee / fugir — try to escape combat (50%)\r\n  surrender / render — yield combat\r\n  drink / beber — drink from a drinkable node\r\n  eat / comer — eat a food item from inventory (or node)\r\n  inventory / inventario — show your inventory\r\n  recipes — show known recipes\r\n  study / estudiar <rec> — learn a recipe from a scroll\r\n  craft / forjar / cozinhar — start crafting (stateful)\r\n  needs / necessidades — show thirst, hunger, HP, level\r\n  cast / lancar <verb> <elem> [adv] [target] — arcane magic (Hécate)\r\n  codex — show your Hécate codex (studied fusions, known elements)\r\n  help / ajuda — this message\r\n  quit / sair — leave\r\n",
        "commands.unknown": "[EN-TBD] Comando desconhecido. Digite 'ajuda' para ver o que você pode fazer.\r\n",
        "comms.away_off": "[EN-TBD] Você não está mais ausente.\r\n",
        "comms.away_on": "[EN-TBD] Você agora está marcado como ausente.\r\n",
        "comms.gossip_disabled": "[EN-TBD] O canal de fofoca está desabilitado no momento.\r\n",
        "comms.no_reply_target": "[EN-TBD] Não há ninguém pra responder.\r\n",
        "comms.no_such_player": "[EN-TBD] Não há '{name}' online.\r\n",
        "comms.no_target": "Dizer pra quem? (ex: 'contar <nome> <mensagem>')\r\n",
        "comms.nocolor_off": "Colors are now {c_header}enabled{c_reset}.\r\n",
        "comms.nocolor_on": "Colors are now {c_muted}disabled{c_reset}.\r\n",
        "comms.not_in_room": "[EN-TBD] {name} não está nesta sala.\r\n",
        "comms.target_notell": "[EN-TBD] {name} não está recebendo tells agora.\r\n",
        "comms.tell_self": "[EN-TBD] Você murmura pra si mesmo.\r\n",
        "comms.toggle_off": "[EN-TBD] Você voltará a ouvir {channel}.\r\n",
        "comms.toggle_on": "[EN-TBD] Você não ouvirá mais {channel}.\r\n",
        "comms.toggle_unknown": "Toggle desconhecido: {name}.\r\n",
        "comms.toggle_usage": "[EN-TBD] Uso: <togg>le <canal>. Disponíveis: notell, nogossip, noshout, nograts, noauction, nosummon, away, norepeat.\r\n",
        "comms.unknown_channel": "Canal desconhecido: {channel}\r\n",
        "comms.say_self": "Você disse: {text}\r\n",
        "comms.say_other": "{name} disse: {text}\r\n",
        "comms.usage_ask": "Uso: perguntar <pergunta>.\r\n",
        "comms.usage_gemote": "[EN-TBD] Uso: gemote <ação>.\r\n",
        "comms.usage_grats": "[EN-TBD] Uso: parabéns <mensagem>.\r\n",
        "comms.usage_holler": "Uso: berrar <mensagem>.\r\n",
        "comms.usage_say": "Uso: dizer <mensagem>.\r\n",
        "comms.usage_shout": "Uso: gritar <mensagem>.\r\n",
        "comms.usage_tell": "Uso: contar <player> <mensagem>.\r\n",
        "comms.whisper_usage": "Uso: sussurrar <player> <mensagem>.\r\n",
        "craft.ask_slot": "  Slot '{slot}' ({label}) -- escolha o material ({qty}):\r\n",
        "craft.ask_slot_pick": "  Escolha o material para o slot '{slot}' (precisa {qty}).\r\n",
        "craft.bad_material_choice": "[EN-TBD] Escolha inválida.\r\n",
        "craft.cancelled": "Craft cancelado.\r\n",
        "craft.confirm_prompt": "Confirmar craft? (s/n)\r\n",
        "craft.error.bad_material": "Material invalido: {vnum}.\r\n",
        "craft.error.fail": "[EN-TBD] Você tenta forjar, mas a mistura não pega. Os materiais são preservados.\r\n",
        "craft.error.level_too_low": "[EN-TBD] Você precisa do nível {level} para forjar esta receita.\r\n",
        "craft.error.missing_material": "[EN-TBD] Você não tem {qty}x {name}.\r\n",
        "craft.error.missing_slot": "[EN-TBD] Esta receita exige um slot '{slot}' que você não preencheu.\r\n",
        "craft.error.no_inputs": "[EN-TBD] Você não tem os materiais.\r\n",
        "craft.error.no_loader": "Servidor mal-configurado: sem recipe loader.\r\n",
        "craft.error.no_object_loader": "Servidor mal-configurado: sem object loader.\r\n",
        "craft.error.no_recipe": "[EN-TBD] Não existe a receita '{recipe_id}'.\r\n",
        "craft.error.no_skill_required": "[EN-TBD] Esta receita não exige skill específica.\r\n",
        "craft.error.no_space": "[EN-TBD] Você não tem espaço no inventário.\r\n",
        "craft.error.no_station": "[EN-TBD] Você precisa de uma estação: {station}.\r\n",
        "craft.error.no_tool": "[EN-TBD] Você precisa de uma ferramenta: {tool}.\r\n",
        "craft.error.skill_too_low": "[EN-TBD] Você precisa de {skill} {level} para forjar esta receita.\r\n",
        "craft.error.wrong_category": "[EN-TBD] {vnum} não é da categoria {cat}.\r\n",
        "craft.error.wrong_material": "[EN-TBD] {vnum} não é um recurso aceito nesta receita regional.\r\n",
        "craft.from_station": "[EN-TBD] (usando estação: {station})\r\n",
        "craft.list_header": "[EN-TBD] Receitas disponíveis:\r\n",
        "craft.list_line": "  {num}. {name} (id: {id})\r\n",
        "craft.list_prompt": "[EN-TBD] Qual receita você quer forjar? (nome ou id, ou 'cancelar')\r\n",
        "craft.no_materials_in_category": "[EN-TBD] Você não tem materiais da categoria {cat}.\r\n",
        "craft.no_recipes": "[EN-TBD] Nenhuma receita disponível para esta estação.\r\n",
        "craft.not_enough": "[EN-TBD] Você não tem material suficiente.\r\n",
        "craft.option_line": "[EN-TBD]     {num}. {name} (você tem {qty})\r\n",
        "craft.output_description": "  {desc}\r\n",
        "craft.recipe_not_found": "[EN-TBD] Receita não encontrada.\r\n",
        "craft.skill_levelup": "Sua skill {skill} subiu para {level}!\r\n",
        "craft.success": "[EN-TBD] Você forjou: {name}!\r\n",
        "craft.summary_header": "Resumo do craft:\r\n",
        "craft.summary_line": "  {label}: {name}\r\n",
        "direction.down": "baixo",
        "direction.east": "leste",
        "direction.north": "norte",
        "direction.northeast": "nordeste",
        "direction.northwest": "noroeste",
        "direction.south": "sul",
        "direction.southeast": "sudeste",
        "direction.southwest": "sudoeste",
        "direction.up": "cima",
        "direction.west": "oeste",
        "drink.cant": "[EN-TBD] Você não pode beber disso.\r\n",
        "drink.empty": "[EN-TBD] {name} não tem nada agora.\r\n",
        "drink.full": "[EN-TBD] Você não está com sede.\r\n",
        "drink.no_node": "[EN-TBD] Não há nada para beber aqui.\r\n",
        "drink.others": "{actor} bebe de {name}.\r\n",
        "drink.success": "[EN-TBD] Você bebe de {name}. (+{amount} sede)\r\n",
        "drink.you_are": "[EN-TBD] Você está saciado.\r\n",
        "drink.you_drank": "[EN-TBD] Você bebe de {name}. (+{amount} sede)\r\n",
        "eat.cooked_success": "[EN-TBD] Você come {name}. (+{hp} HP, +{mp} MP, +{satiety} fome)\r\n",
        "eat.cooked_success_bonus": "[EN-TBD] Você come {name}. (+{hp} HP, +{mp} MP, fome cheia +{bonus} ticks sem decay)\r\n",
        "eat.full": "[EN-TBD] Você não está com fome.\r\n",
        "eat.inv_success": "[EN-TBD] Você come {name}. (+{hp} HP, +{mp} MP)\r\n",
        "eat.no_item": "[EN-TBD] Não há nada para comer aqui.\r\n",
        "eat.no_node": "[EN-TBD] Não há nada para comer aqui.\r\n",
        "eat.not_edible": "[EN-TBD] {name} não é comestível.\r\n",
        "eat.not_food": "[EN-TBD] {query} não é comida.\r\n",
        "eat.not_found": "[EN-TBD] Você não tem {query} no inventário.\r\n",
        "eat.object_success": "[EN-TBD] Você come {name}. (+{hp} HP, +{mp} MP)\r\n",
        "eat.others": "{actor} come {name}.\r\n",
        "eat.raw_success": "[EN-TBD] Você come {name} cru. (+{satiety} fome)\r\n",
        "eat.you_are": "[EN-TBD] Você está saciado.\r\n",
        "eat.you_ate": "[EN-TBD] Você come {name}. (+{amount} fome)\r\n",
        "examine.flavor": "  * {flavor}\r\n",
        "examine.item_body": "{description}\r\n",
        "examine.item_header": "=== {c_item}{name}{c_reset} (x{qty}) ===\r\n",
        "examine.item_meta": "  [category: {category} | vnum: {vnum}]\r\n",
        "examine.kind_drinkable": "[EN-TBD] bebível",
        "examine.kind_edible": "[EN-TBD] comestível",
        "examine.kind_unknown": "coisa",
        "examine.mob_body": "{description}\r\n",
        "examine.mob_header": "{c_mob}{name}{c_reset}\r\n",
        "examine.mob_hostile": "  Parece hostil.\r\n",
        "examine.mob_status": "  HP: {hp}/{max_hp}\r\n",
        "examine.no_target": "[EN-TBD] Examinar o quê?\r\n",
        "examine.node_body": "{description}\r\n",
        "examine.node_header": "=== {c_node}{name}{c_reset} ===\r\n",
        "examine.node_resource": "  ({kind}: {resource})\r\n",
        "examine.not_found": "[EN-TBD] Você não vê '{query}' aqui.\r\n",
        "exits.label": "{c_header}Exits:{c_reset} ",
        "exits.none": "[EN-TBD] Não há saídas visíveis.\r\n",
        "flee.fail": "[EN-TBD] Você não consegue escapar! {name} bloqueia seu caminho.\r\n",
        "flee.not_in_combat": "[EN-TBD] Você não está em combate.\r\n",
        "flee.success": "[EN-TBD] Você foge do combate!\r\n",
        "flee.you_ran": "[EN-TBD] Você corre para {direction}.\r\n",
        "gather.error.cooldown": "Espere um momento antes de tentar de novo.\r\n",
        "gather.error.empty": "[EN-TBD] Não há mais nada para coletar aqui.\r\n",
        "gather.error.fail": "[EN-TBD] Você tenta coletar, mas falha.\r\n",
        "gather.error.level_too_low": "[EN-TBD] Você precisa do nível {level} para coletar aqui.\r\n",
        "gather.error.no_node": "[EN-TBD] Esse node não existe.\r\n",
        "gather.error.no_node_loader": "Servidor mal-configurado: sem node loader.\r\n",
        "gather.error.no_space": "[EN-TBD] Você não tem espaço no inventário.\r\n",
        "gather.error.no_tool": "[EN-TBD] Você precisa de uma ferramenta: {tool}.\r\n",
        "gather.error.not_gatherable": "[EN-TBD] Você não pode coletar daí.\r\n",
        "gather.error.skill_too_low": "[EN-TBD] Você precisa de {skill} {level} para coletar aqui.\r\n",
        "gather.nothing_here": "[EN-TBD] Não há nada para coletar aqui.\r\n",
        "gather.skill_levelup": "Sua skill de coleta subiu para {level}!\r\n",
        "gather.success": "[EN-TBD] Você coleta {qty}x {name}.\r\n",
        "goodbye": "[EN-TBD] Até mais.\r\n",
        "goodbye.farewell": "[EN-TBD] Até mais.\r\n",
        "hecate.cast.ok": "[EN-TBD] Você {verb} {element} ({scope}, -{cost} MP).\r\n",
        "hecate.cast.usage": "Usage: cast <verb> <element> [adverb] [target].\r\n  Ex: cast ignis wraith, cast ignis on wraith, cast ignis on room.\r\n",
        "hecate.codex.header": "=== Codex ===\r\n",
        "hecate.codex.section_adverbs": "[EN-TBD]   Advérbios: {items}\r\n",
        "hecate.codex.section_elements": "  Elementos: {items}\r\n",
        "hecate.codex.section_fusions": "[EN-TBD]   Fusões: {items}\r\n",
        "hecate.codex.section_verbs": "  Verbos: {items}\r\n",
        "hecate.error.cannot_cast": "[EN-TBD] Você não pode conjurar agora.\r\n",
        "hecate.error.fusion_not_implemented": "[EN-TBD] Fusões de {n} elementos ainda não foram implementadas (slice 2).\r\n",
        "hecate.error.no_bus": "[EN-TBD] O mundo está silencioso — barramento desconectado.\r\n",
        "hecate.error.no_elements": "[EN-TBD] A conjuração precisa de ao menos um elemento. Uso: lançar <verbo> <elemento>.\r\n",
        "hecate.error.no_engine": "[EN-TBD] O motor Hécate não está disponível.\r\n",
        "hecate.error.no_mana": "[EN-TBD] Mana insuficiente (você tem {have}, precisa de {cost}).\r\n",
        "hecate.error.no_mana_pool": "[EN-TBD] Você não tem pool de mana.\r\n",
        "hecate.error.no_such_spell": "Magia inexistente: '{spell}'.\r\n",
        "hecate.error.no_target": "[EN-TBD] Não há '{target_name}' aqui pra alvejar.\r\n",
        "hecate.error.required_location": "[EN-TBD] This rite must be cast at {required_room}.\r\n",
        "hecate.error.on_cooldown": "Em cooldown — espere mais {ticks} tick(s).\r\n",
        "hecate.error.unknown": "A magia falhou: {reason}.\r\n",
        "hecate.error.unknown_adverb": "[EN-TBD] Advérbio desconhecido: '{word}'.\r\n",
        "hecate.error.unknown_element": "Elemento desconhecido: '{word}'.\r\n",
        "hecate.error.unknown_verb": "Verbo desconhecido: '{verb}'.\r\n",
        "hecate.error.usage": "[EN-TBD] Conjuração inválida. Uso: lançar <verbo> <elemento> [advérbio] [alvo].\r\n  Ex: lançar ignis, lançar ignis espectro, lançar ignis no alvo espectro, lançar ignis na sala.\r\n",
        "hecate.fizzle.flavor_1": "Os elementos se recusam a se misturar.\\r\\n",
        "hecate.fizzle.flavor_2": "Uma fagulha nasce e morre entre seus dedos.\\r\\n",
        "hecate.fizzle.flavor_3": "As palavras morrem na sua boca antes de terminarem.\\r\\n",
        "hecate.fizzle.flavor_4": "[EN-TBD] Você sente o gosto de ferro. A magia não responde.\\r\\n",
        "hecate.fizzle.flavor_5": "[EN-TBD] A magia se desfaz como fumaça entre seus dedos.\\r\\n",
        "hecate.fizzle.generic": "A magia falha.\\r\\n",
        "hecate.lore.hit.blizzard.self": "The blizzard covers you. You do not feel cold — you ARE the cold. The three dress you, protect you, isolate you.",
        "hecate.lore.hit.blizzard.target": "A blizzard is born from nothing around {target_name}. Cutting wind, closed ice, water that enters the pores. Visibility: zero. Temperature: -40.",
        "hecate.lore.hit.composite.self": "The elements cover you. You are no longer a single body. You are what happens when water, fire, earth, air, ice, and lightning decide to coexist.",
        "hecate.lore.hit.composite.target": "The elements entwine in you. They fuse into something that {target_name} should not see. Something that has no name yet.",
        "hecate.lore.hit.earth.self": "Your feet sink an inch into the ground — and return firm. The earth knows you, and holds you upright.",
        "hecate.lore.hit.earth.target": "The ground beneath {target_name} splits into two hands of mud and closes with the strength of a root. There is no escape — earth does not forgive.",
        "hecate.lore.hit.earth_ice.self": "You feel the ground harden. Your feet are firm. No wind knocks you down, no charge makes you lose a step.",
        "hecate.lore.hit.earth_ice.target": "The ground beneath {target_name} hardens instantly. The feet are caught in permafrost. There is no pulling free. There is no waiting.",
        "hecate.lore.hit.earth_lightning.self": "You place your hand on the ground. The electricity climbs up your arm — but it does not hurt you. It recognizes you.",
        "hecate.lore.hit.earth_lightning.target": "The ground around {target_name} becomes a net of electric arcs. Each step is a discharge. Each breath is static.",
        "hecate.lore.hit.earth_water.self": "Your feet sink. The mud holds you, but does not hurt you. You stand still for a moment — and the mud returns you whole.",
        "hecate.lore.hit.earth_water.target": "The ground beneath {target_name} turns to sinking mud. It sinks an inch. Another. Another. The mud does not let go.",
        "hecate.lore.hit.fire.self": "Fire wraps around you like living armor. The heat is an embrace — the pain is part of it. You do not flinch.",
        "hecate.lore.hit.fire.target": "Orange flames bloom from your fingers and lick at {target_name} until the skin hisses. The air around smells of burning hair and old regret.",
        "hecate.lore.hit.fire_earth.self": "Your feet fuse with the stone. You are stone for a moment — and stone does not feel cold, or fear.",
        "hecate.lore.hit.fire_earth.target": "The ground beneath {target_name} cracks and spits lava. The magma does not fall in a cascade — it rises, slowly, embracing the ankles like something alive.",
        "hecate.lore.hit.fire_ice.self": "You feel both extremes. They fight inside, and the result is balance. You are more alive than a second ago.",
        "hecate.lore.hit.fire_ice.target": "Cold and heat meet inside {target_name}'s body. The flesh cracks like ice in a frying pan. The sound is porcelain breaking.",
        "hecate.lore.hit.fire_lightning.self": "Your fists flame and spark at the same time. You did not burn yourself. The fire chose you, or you chose it.",
        "hecate.lore.hit.fire_lightning.target": "A ray of fire — not flame, not lightning, what exists between the two — strikes {target_name}. The air ionizes. The smell is iron and sulfur.",
        "hecate.lore.hit.fire_water.self": "You bathe in steam. The skin burns and cools at the same time — you come out clean. And cleansed.",
        "hecate.lore.hit.fire_water.target": "The water that existed inside {target_name}'s body begins to boil. From the inside out. Steam comes from the pores. The scream that comes is not just pain.",
        "hecate.lore.hit.fire_wind.self": "You dance among your own flames. Each step raises embers that circle you — no enemy comes close, and you pass through unharmed.",
        "hecate.lore.hit.fire_wind.target": "You summon a whirlwind of embers that advances on {target_name}. The flames spin, gain speed, and cut like lit razors.",
        "hecate.lore.hit.fireball.self": "You gather the three elements around you. They do not attack you. They intertwine into armor — and the armor is hot, is mobile, is heavy.",
        "hecate.lore.hit.fireball.target": "You gather air, fire, and earth into a single point. The point explodes on {target_name}. It is not a fireball — it is what a fireball wanted to be.",
        "hecate.lore.hit.firestorm.self": "You stand at the center of a column of flame. Lightning forks from it. The wind wraps around you. You are the storm's heart, and the storm knows it.",
        "hecate.lore.hit.firestorm.target": "A column of flame rises around {target_name}, and from the column lightning forks. The wind feeds both. The heat is not the worst part — the worst is the sound.",
        "hecate.lore.hit.frozen_wind.self": "You breathe ice. The wind is yours, and it is freezing. What freezes others, refreshes you. You walk through snow as if it were home.",
        "hecate.lore.hit.frozen_wind.target": "Wind that carries ice shards and frozen mist cuts at {target_name}. Each breath is a small death. Each step is a small collapse.",
        "hecate.lore.hit.ice.self": "An ancient cold climbs up your feet. Your skin goes pale for an instant — then steady. You do not feel the wind.",
        "hecate.lore.hit.ice.target": "Ice crystals bloom from nothing around {target_name}, covering it in a crust that creaks when it moves.",
        "hecate.lore.hit.ice_lightning.self": "Your body goes white. Then blue. Then white. You are covered in ice that vibrates with current. The wind does not touch you.",
        "hecate.lore.hit.ice_lightning.target": "Ice crystals cover {target_name}, and between them the current runs. The ice cracks at each spark. The pain is rhythmic.",
        "hecate.lore.hit.lightning.self": "Your fingers spark. It does not hurt, but the light coming from them is too white to be looked at directly.",
        "hecate.lore.hit.lightning.target": "A snap. {target_name} did not even have time to blink — the lightning came from above and passed through the shadow. The smell is ozone and metal.",
        "hecate.lore.hit.meteoric_strike.self": "The earth lifts you. Ice and fire dance around. You are at the center of something that looks like a meteor stopped in the air.",
        "hecate.lore.hit.meteoric_strike.target": "From the ground rises a pillar of earth wrapped in ice. In the center of the pillar, fire. {target_name} is inside. The pillar descends.",
        "hecate.lore.hit.steam_burst.self": "You gather the three into a whirlwind. Hot steam covers you. You do not breathe it — you become it.",
        "hecate.lore.hit.steam_burst.target": "The groundwater beneath {target_name} meets the magma. The steam explodes. It is not an explosion — it is a cutaneous eruption.",
        "hecate.lore.hit.thunderstorm.self": "You summon the storm. It comes — but leaves you in the eye. From the eye, you control the discharge. The lightning obeys you.",
        "hecate.lore.hit.thunderstorm.target": "The cloud above {target_name} is no longer a cloud. It is lightning trapped in water. It comes down like a tongue of storm.",
        "hecate.lore.hit.water.self": "The water from the nearest stream seeks you out. You feel moisture enter through the pores — clean, dense, restorative.",
        "hecate.lore.hit.water.target": "The water that was in the air condenses around {target_name} like a fist of liquid ice. Pressure. Then partial drowning.",
        "hecate.lore.hit.water_ice.self": "You feel the water in your body crystallize. Then melt. You come out colder, but whole. The water knows you.",
        "hecate.lore.hit.water_ice.target": "All the water in {target_name}'s body — sweat, tears, saliva — turns to ice. The skin cracks. The mouth cannot open.",
        "hecate.lore.hit.water_lightning.self": "The rainwater seeks you. It carries you — and with it, the discharge. You come out whole. The hair stands up.",
        "hecate.lore.hit.water_lightning.target": "{target_name} is wet — every creature is, at the core. The lightning crosses the surface water and runs down through the nerves.",
        "hecate.lore.hit.wind.self": "The wind lifts you. You do not fly — you float, and the next step is lighter than it should be.",
        "hecate.lore.hit.wind.target": "An invisible blade of air cuts at {target_name}. The sound it makes is fabric tearing in silence.",
        "hecate.lore.hit.wind_earth.self": "You raise a cloud of dust around you. It hides you. You breathe sand, but no one sees you.",
        "hecate.lore.hit.wind_earth.target": "Sand and air mix into a cyclone that engulfs {target_name}. There is nowhere to run — visibility is zero, breathing is sand.",
        "hecate.lore.hit.wind_ice.self": "The cold dresses you like a cloak. You go white for a second. The snow falls around you as if it knew you.",
        "hecate.lore.hit.wind_ice.target": "Snow and wind intertwine. {target_name} is pushed back while ice crystals cut the face. Visibility: zero. Warmth: zero.",
        "hecate.lore.hit.wind_lightning.self": "Your hair stands up. You are the highest point on the plain. The lightning seeks you, and finds you.",
        "hecate.lore.hit.wind_lightning.target": "The cloud above {target_name} discharges in sequence — not one lightning bolt, several, and between them the wind pushes the sound of the discharge.",
        "hecate.lore.hit.wind_water.self": "A moist mist covers you. You become invisible. Whoever comes close will cut their own finger before touching you.",
        "hecate.lore.hit.wind_water.target": "Dense fog covers {target_name}. Inside it, shards of solid water cut in every direction. It is not an attack — it is statistics.",
        "hecate.lore.room.composite": "{caster_name} weaves several elements together. The air itself bends. {target_name} is at the center of the result.",
        "hecate.lore.room.earth": "The ground opens beneath {target_name} by the will of {caster_name}. Two hands of mud close around the ankles.",
        "hecate.lore.room.fire": "{caster_name} unleashes a column of flame at {target_name}.",
        "hecate.lore.room.ice": "Ice crystals bloom around {target_name} at the gesture of {caster_name}. A creaking crust forms in an instant.",
        "hecate.lore.room.lightning": "A bolt of lightning descends from above onto {target_name}. The air smells of ozone — and of {caster_name}.",
        "hecate.lore.room.water": "The humidity in the air condenses around {target_name} at the call of {caster_name}. Pressure. Drowning.",
        "hecate.lore.room.wind": "{caster_name} calls the wind. It cuts at {target_name} with the sound of tearing cloth.",
        "hecate.lore.save.earth": "The earth refuses to swallow {target_name}. It is already more stone than flesh.",
        "hecate.lore.save.fire": "The flames lick {target_name}, but its skin was already ember. Nothing catches.",
        "hecate.lore.save.ice": "{target_name} is already cold. The ice has nothing to bite.",
        "hecate.lore.save.lightning": "The lightning seeks {target_name}, but its shadow is a better conductor. The discharge goes elsewhere.",
        "hecate.lore.save.water": "The water runs off {target_name} without entering. It is already more river than person.",
        "hecate.lore.save.wind": "The wind passes through {target_name} without touching. It is more air than body.",
        "hecate.study.bad_scroll": "[EN-TBD] Este pergaminho não é um codex válido.\r\n",
        "hecate.study.error.already_known": "[EN-TBD] Você já sabe {codex_type} '{target}'.\r\n",
        "hecate.study.error.consume_failed": "[EN-TBD] Falha ao consumir o catalisador do inventário.\r\n",
        "hecate.study.error.invalid_codex_type": "[EN-TBD] Tipo de codex inválido: {type}.\r\n",
        "hecate.study.error.missing_catalyst": "[EN-TBD] Você precisa de um catalisador: {catalyst}.\r\n",
        "hecate.study.error.missing_params": "Estudo requer codex_type e target.\r\n",
        "hecate.study.error.unknown": "Estudo falhou: {reason}.\r\n",
        "hecate.study.learned": "[EN-TBD] Você aprendeu {codex_type} '{target}'.\r\n",
        "hecate.study.no_inventory": "[EN-TBD] Você não tem inventário.\r\n",
        "hecate.study.not_found": "[EN-TBD] Nenhum pergaminho de codex com '{query}' no seu inventário.\r\n",
        "hecate.study.usage": "Uso: estudar <pergaminho>.\r\n",
        "help.aliases_label": "  Aliases: {aliases}\r\n",
        "help.banner_title": "[EN-TBD]   AETHERNUS — Comandos disponíveis\r\n",
        "help.command_header": "=== {canonical} ===\r\n",
        "help.domain_header": "=== {label} ({count} comandos) ===\r\n",
        "help.domain_label": "[EN-TBD]   Domínio: {domain}\r\n",
        "help.domain_line": "  {label:<20} {count:>4} cmd(s)  — help {label}\r\n",
        "help.hint_command_details": "  Use 'help <comando>' para detalhes de um comando.\r\n",
        "help.hint_list_domains": "[EN-TBD]   Use 'help <categoria>' para listar comandos de um domínio.\r\n",
        "help.registry_unavailable": "[EN-TBD] (registry não disponível)\r\n",
        "help.total_line": "  Total: {count} comandos\r\n",
        "help.unknown_domain": "  (desconhecido)\r\n",
        "help.unknown_query": "[EN-TBD] '{query}' não é comando nem domínio. Use 'ajuda' para ver domínios.\r\n",
        "inv.container_closed": "    (fechado — abra com 'abrir {name}')\r\n",
        "inv.container_line": "    - {c_item}{name}{c_reset} (container, +{slots} slots)\r\n",
        "inv.container_summary": "  Dentro de {name}: {used}/{total} slots usados\r\n",
        "inv.containers_header": "[EN-TBD]   Contêineres:\r\n",
        "inv.crafted_header": "  Items crafted:\r\n",
        "inv.empty": "[EN-TBD] Seu inventário está vazio.\r\n",
        "inv.empty_body": "[EN-TBD] Seu corpo está vazio.\r\n",
        "inv.header": "[EN-TBD] === {c_header}Seu inventário{c_reset} ===\r\n",
        "inv.item_line": "{c_item}{name} (x{qty}){c_reset}\r\n",
        "inv.items_header": "  Itens:\r\n",
        "inv.slots": "  Slots: {used}/{total} (base {base})\r\n",
        "inv.weight": "  Peso:  {current:.1f}/{max:.1f}\r\n",
        "jordh.day.advanced": "[EN-TBD] Day {day} of {season} dawns.\r\n",
        "jordh.eclipse.line": "[EN-TBD] {type} — {label} ({lore}).\r\n",
        "jordh.biome.desert": "[EN-TBD] desert (arid, clear sky)\r\n",
        "jordh.biome.forest": "[EN-TBD] forest (dense, dark)\r\n",
        "jordh.biome.highlands": "[EN-TBD] highlands (high, thin air)\r\n",
        "jordh.biome.line": "[EN-TBD] You are in {biome} ({feeling}).\r\n",
        "jordh.biome.list_header": "[EN-TBD] === World biomes ===\r\n",
        "jordh.biome.list_item": "[EN-TBD]   {id} — {display} ({feeling}){lore}\r\n",
        "jordh.biome.marsh": "[EN-TBD] marsh (wet, slow growth)\r\n",
        "jordh.biome.plains": "[EN-TBD] plains (default, welcoming)\r\n",
        "jordh.biome.tundra": "[EN-TBD] tundra (cold, eternal winter)\r\n",
        "jordh.biome.usage": "[EN-TBD] Usage: biome (or `bioma`).\r\n",
        "jordh.error.no_engine": "[EN-TBD] Jordh is not available.\r\n",
        "jordh.harvest.no_crop": "[EN-TBD] Nothing to harvest here.\r\n",
        "jordh.harvest.no_node": "[EN-TBD] No node called '{query}' here.\r\n",
        "jordh.harvest.not_mature": "[EN-TBD] The plant is not ready (state: {state}).\r\n",
        "jordh.harvest.success": "[EN-TBD] You harvest {node}.\r\n",
        "jordh.harvest.usage": "[EN-TBD] Usage: harvest <node> (or `colher <node>`).\r\n",
        "jordh.moon.dusca": "[EN-TBD] Dusca (the late moon, 35d cycle).\r\n",
        "jordh.moon.phase.dusca": "[EN-TBD] Dusca is in {phase}.\r\n",
        "jordh.moon.phase.vael": "[EN-TBD] Vael is in {phase}.\r\n",
        "jordh.moon.usage": "[EN-TBD] Usage: moon (or `luas`).\r\n",
        "jordh.moon.vael": "[EN-TBD] Vael (the early moon, 28d cycle).\r\n",
        "jordh.phase.full": "[EN-TBD] full\r\n",
        "jordh.phase.new": "[EN-TBD] new\r\n",
        "jordh.plant.already_planted": "[EN-TBD] {node} already has a crop growing.\r\n",
        "jordh.plant.invalid_seed": "[EN-TBD] {seed} is not a valid seed for {kind}.\r\n",
        "jordh.plant.no_inventory": "[EN-TBD] You have no inventory.\r\n",
        "jordh.plant.no_node": "[EN-TBD] No node called '{query}' here.\r\n",
        "jordh.plant.no_room": "[EN-TBD] You need to be somewhere to plant.\r\n",
        "jordh.plant.no_seed": "[EN-TBD] You don't have any '{query}' in your inventory.\r\n",
        "jordh.plant.success": "[EN-TBD] You plant at {node}.\r\n",
        "jordh.plant.usage": "[EN-TBD] Usage: plant <seed> <node> (or `plantar <seed> <node>`).\r\n",
        "jordh.season.brume": "[EN-TBD] Brume — the world holds its breath.\r\n",
        "jordh.season.cairn": "[EN-TBD] Cairn — the long stone stands still.\r\n",
        "jordh.season.changed": "[EN-TBD] {from} has become {to}.\r\n",
        "jordh.season.effects_table": "[EN-TBD] Active season effects: {table}\r\n",
        "jordh.season.hale": "[EN-TBD] Hale — the world is whole.\r\n",
        "jordh.season.hollow": "[EN-TBD] Hollow — the year empties out.\r\n",
        "jordh.season.loam": "[EN-TBD] Loam — the soil remembers what to grow.\r\n",
        "jordh.season.shorn": "[EN-TBD] Shorn — what was cut does not grow back yet.\r\n",
        "jordh.season.usage": "[EN-TBD] Usage: season (or `estação`).\r\n",
        "jordh.season.verge": "[EN-TBD] Verge — the year begins at the edge.\r\n",
        "jordh.soil.depleted": "[EN-TBD] The soil looks tired.\r\n",
        "jordh.soil.recovering": "[EN-TBD] The soil slowly recovers.\r\n",
        "jordh.time.line": "[EN-TBD] Day {day} of {season}, weather: {weather}.\r\n",
        "jordh.time.usage": "[EN-TBD] Usage: time (or `hora`/`tempo`).\r\n",
        "jordh.weather.cleared": "[EN-TBD] The sky clears.\r\n",
        "jordh.weather.rainy": "[EN-TBD] Rain begins to fall.\r\n",
        "jordh.weather.stormy": "[EN-TBD] A storm rolls in.\r\n",
        "jordh.weather.foggy": "[EN-TBD] A thick fog settles over the land.\r\n",
        "language.cant_speak": "[EN-TBD] Você não fala {lang} bem o suficiente (precisa de pelo menos 25%).\r\n",
        "language.empty": "[EN-TBD]   (você não fala nenhuma língua)\r\n",
        "language.header": "[EN-TBD] === Suas línguas ===\r\n",
        "language.learn_stub": "[EN-TBD] Aprender {lang} ainda não foi implementado. Ache um professor ou use um pergaminho (v0.3+).\r\n",
        "language.line": "  {code} [{bar}] {level}%{mark}\r\n",
        "language.now_speaking": "[EN-TBD] Você agora está falando {lang}.\r\n",
        "language.unknown_lang": "[EN-TBD] Você não tem '{lang}' na sua lista de línguas.\r\n",
        "language.usage": "Uso: language | language falar <lang> | language aprender <lang>\r\n",
        "look.body": "{description}\r\n",
        "look.corpse_jaz": "  {c_corpse}The corpse of {name} lies here.\r\n",
        "look.corpse_line": "[EN-TBD]   - o cadáver de {c_item_corpse}{name}{c_reset}\r\n",
        "look.ground.f.pl": "  {c_item_ground}{qty}\u00d7 {name} lie forgotten here.{c_reset}\r\n",
        "look.ground.f.sg": "  {c_item_ground}A {name} lies forgotten here.{c_reset}\r\n",
        "look.ground.flavor": "  {c_item_ground}{flavor}{c_reset}\r\n",
        "look.ground.lore.f.sg": "  {c_item_ground}A {name} {verb}.{c_reset}\r\n",
        "look.ground.lore.m.sg": "  {c_item_ground}A {name} {verb}.{c_reset}\r\n",
        "look.ground.m.pl": "  {c_item_ground}{qty}\u00d7 {name} lie forgotten here.{c_reset}\r\n",
        "look.ground.m.sg": "  {c_item_ground}A {name} lies forgotten here.{c_reset}\r\n",
        "look.ground_line": "  {c_item_ground}On the ground:{c_reset} {qty}\u00d7 {name}.\r\n",
        "look.header": "=== {c_header}{name}{c_reset} ===\r\n",
        "look.mob_line": "{c_mob}A {name} is here. (HP: {hp}/{max_hp}){c_reset}\r\n",
        "look.no_weather": "[EN-TBD] O ar está parado.\r\n",
        "look.node_line": "{c_node}{name}.{c_reset}\r\n",
        "look.nodes_header": "[EN-TBD] Você vê aqui:\r\n",
        "look.weather": "[EN-TBD] O clima está: {weather}.\r\n",
        "mail.deleted": "Mail {mid} deletado.\r\n",
        "mail.empty_body": "[EN-TBD] Corpo não pode ser vazio.\r\n",
        "mail.empty_inbox": "[EN-TBD] Sua caixa postal está vazia.\r\n",
        "mail.empty_subject": "[EN-TBD] Assunto não pode ser vazio.\r\n",
        "mail.inbox_header": "[EN-TBD] === Caixa postal ({total} mensagens, {unread} não lidas) ===\r\n",
        "mail.list_line": "  {marker} {mid} de {sender}: {subject}\r\n",
        "mail.marker_unread": "*",
        "mail.no_recipient": "Enviar pra quem? Use: mail <user> = <assunto> / <corpo>\r\n",
        "mail.no_such_mail": "[EN-TBD] Mail não encontrado.\r\n",
        "mail.no_such_player": "[EN-TBD] Não há '{name}' online.\r\n",
        "mail.not_your_mail": "[EN-TBD] Esse mail não é pra você.\r\n",
        "mail.read_body": "{body}\r\n",
        "mail.read_header": "=== {mid} de {sender} em {sent_at} ===\r\n",
        "mail.read_subject": "Assunto: {subject}\r\n",
        "mail.self_mail": "[EN-TBD] Você não pode mandar mail pra si mesmo.\r\n",
        "mail.sent": "Mail enviado pra {name} (id: {mid}).\r\n",
        "mail.unavailable": "[EN-TBD] Correio não está disponível.\r\n",
        "mail.usage": "Uso: mail | mail <user> = <assunto> / <corpo> | mail ler <id> | mail deletar <id>\r\n",
        "mail.you_have": "[EN-TBD] Você tem {count} mail não lida. Use 'mail' pra ler.\r\n",
        "messenger.arrived_recipient": "Um mensageiro chega e entrega uma carta de {name}: {subject}\r\n",
        "messenger.arrived_sender": "Seu mensageiro entregou a mensagem para {name}.\r\n",
        "messenger.sent": "[EN-TBD] Você contratou um mensageiro para entregar a {name} (chega em ~{ticks} ticks).\r\n",
        "messenger.usage": "Uso: mail <user> = <subject> / <body> [via courier]\r\n",
        "move.cant": "[EN-TBD] Você não pode ir por ali.\r\n",
        "move.no_direction": "[EN-TBD] Ir para onde? Use uma direção (norte, sul, etc).\r\n",
        "move.you_went": "[EN-TBD] Você foi para {direction}.\r\n",
        "needs.already_full": "[EN-TBD] Você está saciado. Não aguenta mais.\r\n",
        "needs.bar_critical": "##........",
        "needs.bar_empty": "..........",
        "needs.bar_full": "##########",
        "needs.bar_high": "##########",
        "needs.bar_low": "####......",
        "needs.bar_mid": "######....",
        "needs.bar_partial": "########..",
        "needs.drink_others": "{actor} bebe de {name}.\r\n",
        "needs.drink_you": "[EN-TBD] Você bebe de {name}. Sede - {amount}.\r\n",
        "needs.eat_others": "{actor} come {name}.\r\n",
        "needs.eat_you": "[EN-TBD] Você come {name}. Fome - {amount}.\r\n",
        "needs.header": "=== Suas necessidades ===\r\n",
        "needs.hp": "  HP:     {value}/{max}  {bar}\n\n",
        "needs.hunger": "  Hunger: {value}/{max}  {bar}\n\n",
        "needs.level": "  Level:  {level}  (XP: {xp}/{next})\n\n",
        "needs.not_drinkable": "[EN-TBD] {name} não é bebível.\r\n",
        "needs.not_edible": "[EN-TBD] {name} não é comestível.\r\n",
        "needs.not_hungry": "[EN-TBD] Você não está com fome.\r\n",
        "needs.not_thirsty": "[EN-TBD] Você não está com sede.\r\n",
        "needs.skills": "  Skills: gather={gather}  cook={cook}  forge={forge}\r\n",
        "needs.thirst": "  Sede:   [{bar}] {value}/{max}\r\n",
        "prompt": "> ",
        "recipes.header": "=== Receitas conhecidas ({count}) ===\r\n",
        "recipes.line": "  {num}. {name} (id: {id})\r\n",
        "recipes.none": "[EN-TBD] Você ainda não conhece nenhuma receita. Encontre pergaminhos (study <scroll>).\r\n",
        "room.not_found": "[EN-TBD] Você não está em lugar nenhum.\r\n",
        "skin.error.fail": "[EN-TBD] Você tenta esfolar, mas estraga a peça.\r\n",
        "skin.error.empty": "[EN-TBD] O cadáver já foi esfolado até o último retalho.\r\n",
        "skin.error.no_loader": "[EN-TBD] Não há carregador de mobs.\r\n",
        "skin.error.no_mob": "[EN-TBD] Esse corpo não corresponde a nenhuma criatura conhecida.\r\n",
        "skin.error.cooldown": "[EN-TBD] Você acabou de esfolar — espere um pouco.\r\n",
        "skin.error.level_too_low": "[EN-TBD] Você precisa do nível {level} para esfolar isso.\r\n",
        "skin.error.no_skin": "[EN-TBD] Não há nada para esfolar.\r\n",
        "skin.error.no_tool": "[EN-TBD] Você precisa de uma ferramenta: {tool}.\r\n",
        "skin.error.no_yield": "[EN-TBD] Você não conseguiu nada.\r\n",
        "skin.error.not_skinable": "[EN-TBD] Você não pode esfolar isso.\r\n",
        "skin.error.skill_too_low": "[EN-TBD] Você precisa de {skill} {level} para esfolar isso.\r\n",
        "skin.got_yield": "[EN-TBD] Você consegue {qty}x {name}.\r\n",
        "skin.must_kill_first": "[EN-TBD] Você precisa matar o mob antes de esfolar.\r\n",
        "skin.nothing_here": "[EN-TBD] Não há nada para esfolar aqui.\r\n",
        "skin.success": "[EN-TBD] Você esfola {name} e obtém {yield_qty}x {yield_name}.\r\n",
        "socials.header": "[EN-TBD] === Sociais disponíveis ({count}) ===\r\n",
        "socials.none_loaded": "(nenhum social carregado)\r\n",
        "socials.not_found": "[EN-TBD] (social '{name}' não encontrado)\r\n",
        "socials.nothing_here": "[EN-TBD] Não há '{name}' aqui.\r\n",
        "socials.room_sees_emote": "{actor} {action}.\r\n",
        "socials.usage": "[EN-TBD] Uso: emote <ação>.\r\n",
        "socials.you_emote": "[EN-TBD] Você {action}.\r\n",
        "study.already_known": "[EN-TBD] Você já sabe: {name} (id: {id}).\r\n",
        "study.learned": "[EN-TBD] Você aprendeu: {name} (id: {id}).\r\n",
        "study.no_recipe": "[EN-TBD] Este pergaminho não tem uma receita.\r\n",
        "study.no_target": "[EN-TBD] Estudar o quê?\r\n",
        "study.not_found": "[EN-TBD] Você não tem um pergaminho de receita para '{query}'.\r\n",
        "study.not_scroll": "[EN-TBD] Você não pode estudar {name}.\r\n",
        "study.nothing": "[EN-TBD] Não há nada para estudar aqui.\r\n",
        "surrender.not_in_combat": "[EN-TBD] Você não está em combate.\r\n",
        "surrender.you_surrender": "[EN-TBD] Você ergue as mãos e se rende. A luta termina.\r\n",
    },
    "pt": {
        "angra.unavailable": "Angra não está disponível.\r\n",
        "attack.combat_over": "A luta acabou.\r\n",
        "attack.corpse_drop": "O cadáver de {name} jaz aqui.\r\n",
        "attack.mob_dies": "{name} colapsa e morre.\r\n",
        "attack.mob_hits_you": "{name} te atinge causando {amount} de dano.\r\n",
        "attack.mob_retaliates": "{name} revida!\r\n",
        "attack.no_mobs": "Não há ninguém aqui para atacar.\r\n",
        "attack.nothing_here": "Não há '{target}' aqui.\r\n",
        "attack.target_dead": "{name} já está morto.\r\n",
        "attack.xp_gain": "Você ganha {amount} de experiência.\r\n",
        "attack.you_die": "Você caiu. Tudo fica escuro.\r\n",
        "attack.you_engage": "Você entra em combate com {name}.\r\n",
        "attack.you_hit": "Você atinge {name} causando {amount} de dano.\r\n",
        "attack.you_missed": "Você ataca {name} mas não causa dano.\r\n",
        "banner.welcome": "Bem-vindo a Aethernus. O mundo responde a cada escolha.\r\nDigite 'olhar' para ver ao redor, 'ajuda' para comandos, 'sair' para sair.\r\n",
        "commands.error": "Algo deu errado ao processar esse comando.\r\n",
        "commands.help": "Comandos disponíveis:\r\n  look / olhar            — ver ao redor\r\n  examine / examinar <tgt> — examinar um mob, node, etc.\r\n  <direção>                — mover (norte, sul, leste, oeste, etc.)\r\n  go <dir> / ir <dir>      — mover (verbo explícito)\r\n  gather / coletar <node>  — coletar de um node\r\n  skin / esfolar <mob>     — esfolar um mob morto (precisa de faca)\r\n  attack <mob> / atacar    — entrar em combate com mob\r\n  flee / fugir             — tentar fugir do combate (50%)\r\n  surrender / render       — se render (encerra combate)\r\n  drink / beber            — beber de um node com líquido\r\n  eat / comer              — comer item de comida do inventário (ou node)\r\n  inventory / inventario   — ver seu inventário\r\n  recipes                  — ver receitas conhecidas\r\n  study / estudiar <rec>   — aprender receita de pergaminho\r\n  craft / forjar / cozinhar — começar craft (stateful)\r\n  needs / necessidades     — ver sede, fome, HP, nível\r\n  help / ajuda             — esta mensagem\r\n  quit / sair              — sair\r\n",
        "commands.unknown": "Comando desconhecido. Digite 'ajuda' para ver o que você pode fazer.\r\n",
        "comms.away_off": "Você não está mais ausente.\r\n",
        "comms.away_on": "Você agora está marcado como ausente.\r\n",
        "comms.gossip_disabled": "O canal de fofoca está desabilitado no momento.\r\n",
        "comms.no_reply_target": "Não há ninguém pra responder.\r\n",
        "comms.no_such_player": "Não há '{name}' online.\r\n",
        "comms.no_target": "Dizer pra quem? (ex: 'contar <nome> <mensagem>')\r\n",
        "comms.nocolor_off": "Cores ativadas. Códigos ANSI restaurados.\r\n",
        "comms.nocolor_on": "Cores desativadas. Códigos ANSI removidos da saída.\r\n",
        "comms.not_in_room": "{name} não está nesta sala.\r\n",
        "comms.target_notell": "{name} não está recebendo tells agora.\r\n",
        "comms.tell_self": "Você murmura pra si mesmo.\r\n",
        "comms.toggle_off": "Você voltará a ouvir {channel}.\r\n",
        "comms.toggle_on": "Você não ouvirá mais {channel}.\r\n",
        "comms.toggle_unknown": "Toggle desconhecido: {name}.\r\n",
        "comms.toggle_usage": "Uso: <togg>le <canal>. Disponíveis: notell, nogossip, noshout, nograts, noauction, nosummon, away, norepeat.\r\n",
        "comms.unknown_channel": "Canal desconhecido: {channel}\r\n",
        "comms.say_self": "Você disse: {text}\r\n",
        "comms.say_other": "{name} disse: {text}\r\n",
        "comms.usage_ask": "Uso: perguntar <pergunta>.\r\n",
        "comms.usage_gemote": "Uso: gemote <ação>.\r\n",
        "comms.usage_grats": "Uso: parabéns <mensagem>.\r\n",
        "comms.usage_holler": "Uso: berrar <mensagem>.\r\n",
        "comms.usage_say": "Uso: dizer <mensagem>.\r\n",
        "comms.usage_shout": "Uso: gritar <mensagem>.\r\n",
        "comms.usage_tell": "Uso: contar <player> <mensagem>.\r\n",
        "comms.whisper_usage": "Uso: sussurrar <player> <mensagem>.\r\n",
        "craft.ask_slot": "  Slot '{slot}' ({label}) -- escolha o material ({qty}):\r\n",
        "craft.ask_slot_pick": "  Escolha o material para o slot '{slot}' (precisa {qty}).\r\n",
        "craft.bad_material_choice": "Escolha inválida.\r\n",
        "craft.cancelled": "Craft cancelado.\r\n",
        "craft.confirm_prompt": "Confirmar craft? (s/n)\r\n",
        "craft.error.bad_material": "Material invalido: {vnum}.\r\n",
        "craft.error.fail": "Você tenta forjar, mas a mistura não pega. Os materiais são preservados.\r\n",
        "craft.error.level_too_low": "Você precisa do nível {level} para forjar esta receita.\r\n",
        "craft.error.missing_material": "Você não tem {qty}x {name}.\r\n",
        "craft.error.missing_slot": "Esta receita exige um slot '{slot}' que você não preencheu.\r\n",
        "craft.error.no_inputs": "Você não tem os materiais.\r\n",
        "craft.error.no_loader": "Servidor mal-configurado: sem recipe loader.\r\n",
        "craft.error.no_object_loader": "Servidor mal-configurado: sem object loader.\r\n",
        "craft.error.no_recipe": "Não existe a receita '{recipe_id}'.\r\n",
        "craft.error.no_skill_required": "Esta receita não exige skill específica.\r\n",
        "craft.error.no_space": "Você não tem espaço no inventário.\r\n",
        "craft.error.no_station": "Você precisa de uma estação: {station}.\r\n",
        "craft.error.no_tool": "Você precisa de uma ferramenta: {tool}.\r\n",
        "craft.error.skill_too_low": "Você precisa de {skill} {level} para forjar esta receita.\r\n",
        "craft.error.wrong_category": "{vnum} não é da categoria {cat}.\r\n",
        "craft.error.wrong_material": "{vnum} não é um recurso aceito nesta receita regional.\r\n",
        "craft.from_station": "(usando estação: {station})\r\n",
        "craft.list_header": "Receitas disponíveis:\r\n",
        "craft.list_line": "  {num}. {name} (id: {id})\r\n",
        "craft.list_prompt": "Qual receita você quer forjar? (nome ou id, ou 'cancelar')\r\n",
        "craft.no_materials_in_category": "Você não tem materiais da categoria {cat}.\r\n",
        "craft.no_recipes": "Nenhuma receita disponível para esta estação.\r\n",
        "craft.not_enough": "Você não tem material suficiente.\r\n",
        "craft.option_line": "    {num}. {name} (você tem {qty})\r\n",
        "craft.output_description": "  {desc}\r\n",
        "craft.recipe_not_found": "Receita não encontrada.\r\n",
        "craft.skill_levelup": "Sua skill {skill} subiu para {level}!\r\n",
        "craft.success": "Você forjou: {name}!\r\n",
        "craft.summary_header": "Resumo do craft:\r\n",
        "craft.summary_line": "  {label}: {name}\r\n",
        "direction.down": "baixo",
        "direction.east": "leste",
        "direction.north": "norte",
        "direction.northeast": "nordeste",
        "direction.northwest": "noroeste",
        "direction.south": "sul",
        "direction.southeast": "sudeste",
        "direction.southwest": "sudoeste",
        "direction.up": "cima",
        "direction.west": "oeste",
        "drink.cant": "Você não pode beber disso.\r\n",
        "drink.empty": "{name} não tem nada agora.\r\n",
        "drink.full": "Você não está com sede.\r\n",
        "drink.no_node": "Não há nada para beber aqui.\r\n",
        "drink.others": "{actor} bebe de {name}.\r\n",
        "drink.success": "Você bebe de {name}. (+{amount} sede)\r\n",
        "drink.you_are": "Você está saciado.\r\n",
        "drink.you_drank": "Você bebe de {name}. (+{amount} sede)\r\n",
        "eat.cooked_success": "Você come {name}. (+{hp} HP, +{mp} MP, +{satiety} fome)\r\n",
        "eat.cooked_success_bonus": "Você come {name}. (+{hp} HP, +{mp} MP, fome cheia +{bonus} ticks sem decay)\r\n",
        "eat.full": "Você não está com fome.\r\n",
        "eat.inv_success": "Você come {name}. (+{hp} HP, +{mp} MP)\r\n",
        "eat.no_item": "Não há nada para comer aqui.\r\n",
        "eat.no_node": "Não há nada para comer aqui.\r\n",
        "eat.not_edible": "{name} não é comestível.\r\n",
        "eat.not_food": "{query} não é comida.\r\n",
        "eat.not_found": "Você não tem {query} no inventário.\r\n",
        "eat.object_success": "Você come {name}. (+{hp} HP, +{mp} MP)\r\n",
        "eat.others": "{actor} come {name}.\r\n",
        "eat.raw_success": "Você come {name} cru. (+{satiety} fome)\r\n",
        "eat.you_are": "Você está saciado.\r\n",
        "eat.you_ate": "Você come {name}. (+{amount} fome)\r\n",
        "examine.flavor": "  * {flavor}\r\n",
        "examine.item_body": "{description}\r\n",
        "examine.item_header": "=== {c_item}{name}{c_reset} (x{qty}) ===\r\n",
        "examine.item_meta": "  [category: {category} | vnum: {vnum}]\r\n",
        "examine.kind_drinkable": "bebível",
        "examine.kind_edible": "comestível",
        "examine.kind_unknown": "coisa",
        "examine.mob_body": "{description}\r\n",
        "examine.mob_header": "=== {c_mob}{name}{c_reset} ===\r\n",
        "examine.mob_hostile": "  Parece hostil.\r\n",
        "examine.mob_status": "  HP: {hp}/{max_hp}\r\n",
        "examine.no_target": "Examinar o quê?\r\n",
        "examine.node_body": "{description}\r\n",
        "examine.node_header": "=== {c_node}{name}{c_reset} ===\r\n",
        "examine.node_resource": "  ({kind}: {resource})\r\n",
        "examine.not_found": "Você não vê '{query}' aqui.\r\n",
        "exits.label": "{c_header}Saídas:{c_reset} ",
        "exits.none": "Não há saídas visíveis.\r\n",
        "flee.fail": "Você não consegue escapar! {name} bloqueia seu caminho.\r\n",
        "flee.not_in_combat": "Você não está em combate.\r\n",
        "flee.success": "Você foge do combate!\r\n",
        "flee.you_ran": "Você corre para {direction}.\r\n",
        "gather.error.cooldown": "Espere um momento antes de tentar de novo.\r\n",
        "gather.error.empty": "Não há mais nada para coletar aqui.\r\n",
        "gather.error.fail": "Você tenta coletar, mas falha.\r\n",
        "gather.error.level_too_low": "Você precisa do nível {level} para coletar aqui.\r\n",
        "gather.error.no_node": "Esse node não existe.\r\n",
        "gather.error.no_node_loader": "Servidor mal-configurado: sem node loader.\r\n",
        "gather.error.no_space": "Você não tem espaço no inventário.\r\n",
        "gather.error.no_tool": "Você precisa de uma ferramenta: {tool}.\r\n",
        "gather.error.not_gatherable": "Você não pode coletar daí.\r\n",
        "gather.error.skill_too_low": "Você precisa de {skill} {level} para coletar aqui.\r\n",
        "gather.nothing_here": "Não há nada para coletar aqui.\r\n",
        "gather.skill_levelup": "Sua skill de coleta subiu para {level}!\r\n",
        "gather.success": "Você coleta {qty}x {name}.\r\n",
        "goodbye": "Até mais.\r\n",
        "goodbye.farewell": "Até mais.\r\n",
        "hecate.cast.ok": "Você {verb} {element} ({scope}, -{cost} MP).\r\n",
        "hecate.cast.usage": "Uso: lançar <verbo> <elemento> [advérbio] [alvo].\r\n  Ex: lançar ignis espectro, lançar ignis no alvo espectro, lançar ignis na sala.\r\n",
        "hecate.codex.header": "=== Codex ===\r\n",
        "hecate.codex.section_adverbs": "  Advérbios: {items}\r\n",
        "hecate.codex.section_elements": "  Elementos: {items}\r\n",
        "hecate.codex.section_fusions": "  Fusões: {items}\r\n",
        "hecate.codex.section_verbs": "  Verbos: {items}\r\n",
        "hecate.error.cannot_cast": "Você não pode conjurar agora.\r\n",
        "hecate.error.fusion_not_implemented": "Fusões de {n} elementos ainda não foram implementadas (slice 2).\r\n",
        "hecate.error.no_bus": "O mundo está silencioso — barramento desconectado.\r\n",
        "hecate.error.no_elements": "A conjuração precisa de ao menos um elemento. Uso: lançar <verbo> <elemento>.\r\n",
        "hecate.error.no_engine": "O motor Hécate não está disponível.\r\n",
        "hecate.error.no_mana": "Mana insuficiente (você tem {have}, precisa de {cost}).\r\n",
        "hecate.error.no_mana_pool": "Você não tem pool de mana.\r\n",
        "hecate.error.no_such_spell": "Magia inexistente: '{spell}'.\r\n",
        "hecate.error.no_target": "Não há '{target_name}' aqui pra alvejar.\r\n",
        "hecate.error.required_location": "Este rito só pode ser ancorado em {required_room}.\r\n",
        "hecate.error.on_cooldown": "Em cooldown — espere mais {ticks} tick(s).\r\n",
        "hecate.error.unknown": "A magia falhou: {reason}.\r\n",
        "hecate.error.unknown_adverb": "Advérbio desconhecido: '{word}'.\r\n",
        "hecate.error.unknown_element": "Elemento desconhecido: '{word}'.\r\n",
        "hecate.error.unknown_verb": "Verbo desconhecido: '{verb}'.\r\n",
        "hecate.error.usage": "Conjuração inválida. Uso: lançar <verbo> <elemento> [advérbio] [alvo].\r\n  Ex: lançar ignis, lançar ignis espectro, lançar ignis no alvo espectro, lançar ignis na sala.\r\n",
        "hecate.fizzle.flavor_1": "Os elementos se recusam a se misturar.\\r\\n",
        "hecate.fizzle.flavor_2": "Uma fagulha nasce e morre entre seus dedos.\\r\\n",
        "hecate.fizzle.flavor_3": "As palavras morrem na sua boca antes de terminarem.\\r\\n",
        "hecate.fizzle.flavor_4": "Você sente o gosto de ferro. A magia não responde.\\r\\n",
        "hecate.fizzle.flavor_5": "A magia se desfaz como fumaça entre seus dedos.\\r\\n",
        "hecate.fizzle.generic": "A magia falha.\\r\\n",
        "hecate.lore.hit.blizzard.self": "O nevasco te cobre. Você não sente frio — você É o frio. Os três te vestem, te protegem, te isolam.",
        "hecate.lore.hit.blizzard.target": "Um nevasco nasce do nada ao redor de {target_name}. Vento cortante, gelo cerrado, água que entra nos poros. Visibilidade: zero. Temperatura: -40.",
        "hecate.lore.hit.composite.self": "Os elementos te cobrem. Você não é mais um único corpo. Você é o que acontece quando água, fogo, terra, ar, gelo e raio decidem coexistir.",
        "hecate.lore.hit.composite.target": "Os elementos se entrelaçam em você. Se fundem em algo que {target_name} não deveria ver. Algo que não tem nome ainda.",
        "hecate.lore.hit.earth.self": "Seus pés afundam um palmo no chão — e voltam firmes. A terra te conhece, e te segura de pé.",
        "hecate.lore.hit.earth.target": "O chão sob {target_name} se abre em duas mãos de lama e fecha com a força de uma raiz. Não há fuga — a terra não perdoa.",
        "hecate.lore.hit.earth_ice.self": "Você sente o chão ficar duro. Seus pés estão firmes. Nenhum vento te derruba, nenhuma investida te faz perder o passo.",
        "hecate.lore.hit.earth_ice.target": "A terra sob {target_name} endurece instantaneamente. Os pés estão presos em permafrost. Não dá pra puxar. Não dá pra esperar.",
        "hecate.lore.hit.earth_lightning.self": "Você coloca a mão no chão. A eletricidade sobe pelo braço — mas não te machuca. Ela te reconhece.",
        "hecate.lore.hit.earth_lightning.target": "O chão ao redor de {target_name} vira uma rede de arcos elétricos. Cada passo é uma descarga. Cada respiração é estática.",
        "hecate.lore.hit.earth_water.self": "Seus pés afundam. A lama te segura, mas não te machuca. Você fica parado por um momento — e a lama te devolve inteiro.",
        "hecate.lore.hit.earth_water.target": "O chão sob {target_name} vira lama movediça. Ele afunda um palmo. Mais um. Mais. A lama não larga.",
        "hecate.lore.hit.fire.self": "O fogo te envolve como uma armadura viva. O calor é um abraço — a dor é parte dele. Você não recua.",
        "hecate.lore.hit.fire.target": "Chamas alaranjadas brotam dos seus dedos e lambem {target_name} até a pele chiar. O ar em volta cheira a cabelo queimado e remorso antigo.",
        "hecate.lore.hit.fire_earth.self": "Seus pés se fundem com a pedra. Você é pedra por um instante — e a pedra não sente o frio, nem o medo.",
        "hecate.lore.hit.fire_earth.target": "A terra sob {target_name} racha e cospe lava. O magma não cai em cascata — sobe, devagar, abraçando os tornozelos como coisa viva.",
        "hecate.lore.hit.fire_ice.self": "Você sente os dois extremos. Eles brigam por dentro, e o resultado é equilíbrio. Você está mais vivo do que há um segundo.",
        "hecate.lore.hit.fire_ice.target": "Frio e calor se encontram no corpo de {target_name}. A carne trinca como gelo numa frigideira. O som é de porcelana quebrando.",
        "hecate.lore.hit.fire_lightning.self": "Seus punhos se inflamam e faiscam ao mesmo tempo. Você não se queimou. O fogo te escolheu, ou você escolheu ele.",
        "hecate.lore.hit.fire_lightning.target": "Um raio de fogo — não chama, não relâmpago, o que existe entre os dois — atinge {target_name}. O ar se ioniza. O cheiro é de ferro e enxofre.",
        "hecate.lore.hit.fire_water.self": "Você se banha em vapor. A pele queima e refresca ao mesmo tempo — você sai limpo. E purificado.",
        "hecate.lore.hit.fire_water.target": "A água que existia no corpo de {target_name} começa a ferver. De dentro pra fora. Vapor sai dos poros. O grito que vem não é só de dor.",
        "hecate.lore.hit.fire_wind.self": "Você dança entre as próprias chamas. Cada passo teu levanta brasas que te cercam — nenhum inimigo chega perto, e você sai ileso.",
        "hecate.lore.hit.fire_wind.target": "Você invoca um redemoinho de brasas que avança sobre {target_name}. As chamas giram, ganham velocidade e cortam como navalhas acesas.",
        "hecate.lore.hit.fireball.self": "Você junta os três elementos ao seu redor. Eles não te atacam. Se entrelaçam em armadura — e a armadura é quente, é móvel, é pesada.",
        "hecate.lore.hit.fireball.target": "Você reúne ar, fogo e terra num único ponto. O ponto explode em {target_name}. Não é bola de fogo — é o que a bola de fogo queria ser.",
        "hecate.lore.hit.firestorm.self": "Você está no centro de uma coluna de chama. Raios partem dela. O vento te envolve. Você é o coração da tempestade, e a tempestade sabe.",
        "hecate.lore.hit.firestorm.target": "Uma coluna de chama se ergue ao redor de {target_name}, e da coluna partem raios. O vento alimenta os dois. O calor não é a pior parte — a pior é o som.",
        "hecate.lore.hit.frozen_wind.self": "Você respira gelo. O vento é seu, e ele é congelante. O que congela os outros, te refresca. Você anda pela neve como se fosse casa.",
        "hecate.lore.hit.frozen_wind.target": "Vento carregando cacos de gelo e névoa congelada corta {target_name}. Cada respiração é uma pequena morte. Cada passo é um pequeno colapso.",
        "hecate.lore.hit.ice.self": "Um frio antigo sobe pelos seus pés. Sua pele fica pálida por um instante — depois firme. Você não sente o vento.",
        "hecate.lore.hit.ice.target": "Cristais de gelo brotam do nada ao redor de {target_name}, cobrindo-o numa crosta que range quando se move.",
        "hecate.lore.hit.ice_lightning.self": "Seu corpo fica branco. Depois azul. Depois branco. Você está coberto de gelo que vibra com corrente. O vento não te toca.",
        "hecate.lore.hit.ice_lightning.target": "Cristais de gelo cobrem {target_name}, e entre eles a corrente corre. O gelo trinca a cada faísca. A dor é rítmica.",
        "hecate.lore.hit.lightning.self": "Seus dedos faiscam. Não dói, mas a luz que sai deles é branca demais pra ser olhada diretamente.",
        "hecate.lore.hit.lightning.target": "Um estalo. {target_name} nem teve tempo de piscar — o raio veio de cima e atravessou a sombra. O cheiro é de ozônio e metal.",
        "hecate.lore.hit.meteoric_strike.self": "A terra te eleva. Gelo e fogo dançam ao redor. Você está no centro de algo que parece um meteoro parado no ar.",
        "hecate.lore.hit.meteoric_strike.target": "Do chão sobe um pilar de terra envolta em gelo. No centro do pilar, fogo. {target_name} está dentro. O pilar desce.",
        "hecate.lore.hit.steam_burst.self": "Você junta os três num redemoinho. Vapor quente te cobre. Você não respira ele — se torna ele.",
        "hecate.lore.hit.steam_burst.target": "A água subterrânea sob {target_name} encontra o magma. O vapor explode. Não é explosão — é erupção cutânea.",
        "hecate.lore.hit.thunderstorm.self": "Você chama a tempestade. Ela vem — mas te deixa no olho. Do olho, você controla a descarga. Os relâmpagos te obedecem.",
        "hecate.lore.hit.thunderstorm.target": "A nuvem sobre {target_name} não é mais nuvem. É raio preso em água. Ela desce como uma língua de tempestade.",
        "hecate.lore.hit.water.self": "A água do riacho mais próximo te procura. Você sente a umidade entrar pelos poros — limpa, densa, restauradora.",
        "hecate.lore.hit.water.target": "A água que estava no ar se condensa ao redor de {target_name} como um punho de gelo líquido. Pressão. Depois afogamento parcial.",
        "hecate.lore.hit.water_ice.self": "Você sente a água do seu corpo se cristalizar. Depois derreter. Você sai mais frio, mas inteiro. A água te conhece.",
        "hecate.lore.hit.water_ice.target": "Toda a água do corpo de {target_name} — suor, lágrima, saliva — vira gelo. A pele racha. A boca não consegue abrir.",
        "hecate.lore.hit.water_lightning.self": "A água da chuva te procura. Ela te carrega — e com ela, a descarga. Você sai inteiro. O cabelo está em pé.",
        "hecate.lore.hit.water_lightning.target": "{target_name} está molhado — toda criatura está, no fundo. O raio atravessa a água superficial e desce pelos nervos.",
        "hecate.lore.hit.wind.self": "O vento te ergue. Você não voa — flutua, e o próximo passo é mais leve do que deveria.",
        "hecate.lore.hit.wind.target": "Uma lâmina invisível de ar corta {target_name}. O som que faz é tecido rasgando em silêncio.",
        "hecate.lore.hit.wind_earth.self": "Você ergue uma nuvem de poeira ao seu redor. Ela te esconde. Você respira areia, mas ninguém te vê.",
        "hecate.lore.hit.wind_earth.target": "Areia e ar se misturam num ciclone que envolve {target_name}. Não há pra onde correr — visibilidade é zero, a respiração é areia.",
        "hecate.lore.hit.wind_ice.self": "O frio te veste como um manto. Você fica branco por um segundo. A neve cai ao seu redor como se te conhecesse.",
        "hecate.lore.hit.wind_ice.target": "Neve e vento se entrelaçam. {target_name} é empurrado pra trás enquanto cristais de gelo cortam o rosto. Visibilidade zero, calor zero.",
        "hecate.lore.hit.wind_lightning.self": "Seus cabelos se erguem. Você é o ponto mais alto da planície. O raio te procura, e encontra.",
        "hecate.lore.hit.wind_lightning.target": "A nuvem sobre {target_name} descarrega em sequência — não um raio, vários, e entre eles o vento empurra o som da descarga.",
        "hecate.lore.hit.wind_water.self": "Uma bruma úmida te cobre. Você fica invisível. Quem chegar perto vai cortar o próprio dedo antes de te tocar.",
        "hecate.lore.hit.wind_water.target": "Névoa densa cobre {target_name}. Dentro dela, cacos de água sólida cortam em todas as direções. Não é ataque — é estatística.",
        "hecate.lore.room.composite": "{caster_name} entrelaça vários elementos. O ar se dobra. {target_name} está no centro do resultado.",
        "hecate.lore.room.earth": "O chão se abre sob {target_name} por vontade de {caster_name}. Duas mãos de lama fecham nos tornozelos.",
        "hecate.lore.room.fire": "{caster_name} desencadeia uma coluna de chamas contra {target_name}.",
        "hecate.lore.room.ice": "Cristais de gelo brotam ao redor de {target_name} ao gesto de {caster_name}. Uma crosta que range se forma num instante.",
        "hecate.lore.room.lightning": "Um raio desce de cima sobre {target_name}. O ar cheira a ozônio — e a {caster_name}.",
        "hecate.lore.room.water": "A umidade do ar se condensa ao redor de {target_name} ao chamado de {caster_name}. Pressão. Afogamento.",
        "hecate.lore.room.wind": "{caster_name} invoca o vento. Ele corta {target_name} com o som de tecido rasgando.",
        "hecate.lore.save.earth": "A terra se recusa a engolir {target_name}. Ele já é mais pedra que carne.",
        "hecate.lore.save.fire": "As chamas lambem {target_name}, mas a pele dele já era de brasa. Nada pega.",
        "hecate.lore.save.ice": "{target_name} já é frio. O gelo não tem o que morder.",
        "hecate.lore.save.lightning": "O raio procura {target_name}, mas a sombra dele é condutora melhor. A descarga vai pra outro lugar.",
        "hecate.lore.save.water": "A água escorre por {target_name} sem entrar. Ele já é mais rio que gente.",
        "hecate.lore.save.wind": "O vento passa por {target_name} sem tocar. Ele é mais ar do que corpo.",
        "hecate.study.bad_scroll": "Este pergaminho não é um codex válido.\r\n",
        "hecate.study.error.already_known": "Você já sabe {codex_type} '{target}'.\r\n",
        "hecate.study.error.consume_failed": "Falha ao consumir o catalisador do inventário.\r\n",
        "hecate.study.error.invalid_codex_type": "Tipo de codex inválido: {type}.\r\n",
        "hecate.study.error.missing_catalyst": "Você precisa de um catalisador: {catalyst}.\r\n",
        "hecate.study.error.missing_params": "Estudo requer codex_type e target.\r\n",
        "hecate.study.error.unknown": "Estudo falhou: {reason}.\r\n",
        "hecate.study.learned": "Você aprendeu {codex_type} '{target}'.\r\n",
        "hecate.study.no_inventory": "Você não tem inventário.\r\n",
        "hecate.study.not_found": "Nenhum pergaminho de codex com '{query}' no seu inventário.\r\n",
        "hecate.study.usage": "Uso: estudar <pergaminho>.\r\n",
        "help.aliases_label": "  Aliases: {aliases}\r\n",
        "help.banner_title": "  AETHERNUS — Comandos disponíveis\r\n",
        "help.command_header": "=== {canonical} ===\r\n",
        "help.domain_header": "=== {label} ({count} comandos) ===\r\n",
        "help.domain_label": "  Domínio: {domain}\r\n",
        "help.domain_line": "  {label:<20} {count:>4} cmd(s)  — help {label}\r\n",
        "help.hint_command_details": "  Use 'help <comando>' para detalhes de um comando.\r\n",
        "help.hint_list_domains": "  Use 'help <categoria>' para listar comandos de um domínio.\r\n",
        "help.registry_unavailable": "(registry não disponível)\r\n",
        "help.total_line": "  Total: {count} comandos\r\n",
        "help.unknown_domain": "  (desconhecido)\r\n",
        "help.unknown_query": "'{query}' não é comando nem domínio. Use 'ajuda' para ver domínios.\r\n",
        "inv.container_closed": "    (fechado — abra com 'abrir {name}')\r\n",
        "inv.container_line": "    - {c_item}{name}{c_reset} (container, +{slots} slots)\r\n",
        "inv.container_summary": "  Dentro de {name}: {used}/{total} slots usados\r\n",
        "inv.containers_header": "  Contêineres:\r\n",
        "inv.crafted_header": "  Items crafted:\r\n",
        "inv.empty": "Seu inventário está vazio.\r\n",
        "inv.empty_body": "Seu corpo está vazio.\r\n",
        "inv.header": "=== {c_header}Seu inventário{c_reset} ===\r\n",
        "inv.item_line": "    - {qty}x {c_item}{name}{c_reset}\r\n",
        "inv.items_header": "  Itens:\r\n",
        "inv.slots": "  Slots: {used}/{total} (base {base})\r\n",
        "inv.weight": "  Peso:  {current:.1f}/{max:.1f}\r\n",
        "jordh.day.advanced": "Amanhece o dia {day} de {season}.\r\n",
        "jordh.eclipse.line": "{type} — {label} ({lore}).\r\n",
        "jordh.biome.desert": "deserto (árido, céu claro)\r\n",
        "jordh.biome.forest": "floresta (densa, escura)\r\n",
        "jordh.biome.highlands": "montanhas (alto, ar rarefeito)\r\n",
        "jordh.biome.line": "Você está em {biome} ({feeling}).\r\n",
        "jordh.biome.list_header": "=== Biomas do mundo ===\r\n",
        "jordh.biome.list_item": "  {id} — {display} ({feeling}){lore}\r\n",
        "jordh.biome.marsh": "pântano (úmido, crescimento lento)\r\n",
        "jordh.biome.plains": "planícies (padrão, acolhedor)\r\n",
        "jordh.biome.tundra": "tundra (frio, inverno eterno)\r\n",
        "jordh.biome.usage": "Uso: bioma (ou `biome`).\r\n",
        "jordh.error.no_engine": "Jordh não está disponível.\r\n",
        "jordh.harvest.no_crop": "Não há nada para colher aqui.\r\n",
        "jordh.harvest.no_node": "Não há node chamado '{query}' aqui.\r\n",
        "jordh.harvest.not_mature": "A planta não está pronta (estado: {state}).\r\n",
        "jordh.harvest.success": "Você colhe {node}.\r\n",
        "jordh.harvest.usage": "Uso: colher <node> (ou `harvest <node>`).\r\n",
        "jordh.moon.dusca": "Dusca (a lua tardia, ciclo 35d).\r\n",
        "jordh.moon.phase.dusca": "Dusca está em {phase}.\r\n",
        "jordh.moon.phase.vael": "Vael está em {phase}.\r\n",
        "jordh.moon.usage": "Uso: luas (ou `moon`).\r\n",
        "jordh.moon.vael": "Vael (a lua cedo, ciclo 28d).\r\n",
        "jordh.phase.full": "cheia\r\n",
        "jordh.phase.new": "nova\r\n",
        "jordh.plant.already_planted": "{node} já tem uma planta crescendo.\r\n",
        "jordh.plant.invalid_seed": "{seed} não é uma semente válida para {kind}.\r\n",
        "jordh.plant.no_inventory": "Você não tem inventário.\r\n",
        "jordh.plant.no_node": "Não há node chamado '{query}' aqui.\r\n",
        "jordh.plant.no_room": "Você precisa estar em algum lugar para plantar.\r\n",
        "jordh.plant.no_seed": "Você não tem '{query}' no inventário.\r\n",
        "jordh.plant.success": "Você planta em {node}.\r\n",
        "jordh.plant.usage": "Uso: plantar <seed> <node> (ou `plant <seed> <node>`).\r\n",
        "jordh.season.brume": "Brume — o mundo segura a respiração.\r\n",
        "jordh.season.cairn": "Cairn — a pedra longa fica parada.\r\n",
        "jordh.season.changed": "{from} tornou-se {to}.\r\n",
        "jordh.season.effects_table": "Efeitos sazonais ativos: {table}\r\n",
        "jordh.season.hale": "Hale — o mundo está inteiro.\r\n",
        "jordh.season.hollow": "Hollow — o ano se esvazia.\r\n",
        "jordh.season.loam": "Loam — o solo lembra o que crescer.\r\n",
        "jordh.season.shorn": "Shorn — o que foi cortado ainda não volta.\r\n",
        "jordh.season.usage": "Uso: estação (ou `season`).\r\n",
        "jordh.season.verge": "Verge — o ano começa na borda.\r\n",
        "jordh.soil.depleted": "O solo parece cansado.\r\n",
        "jordh.soil.recovering": "O solo se recupera lentamente.\r\n",
        "jordh.time.line": "Dia {day} de {season}, clima: {weather}.\r\n",
        "jordh.time.usage": "Uso: hora (ou `time`/`tempo`).\r\n",
        "jordh.weather.cleared": "O céu limpa.\r\n",
        "jordh.weather.rainy": "A chuva começa a cair.\r\n",
        "jordh.weather.stormy": "Uma tempestade chega.\r\n",
        "jordh.weather.foggy": "Uma névoa densa cobre a terra.\r\n",
        "language.cant_speak": "Você não fala {lang} bem o suficiente (precisa de pelo menos 25%).\r\n",
        "language.empty": "  (você não fala nenhuma língua)\r\n",
        "language.header": "=== Suas línguas ===\r\n",
        "language.learn_stub": "Aprender {lang} ainda não foi implementado. Ache um professor ou use um pergaminho (v0.3+).\r\n",
        "language.line": "  {code} [{bar}] {level}%{mark}\r\n",
        "language.now_speaking": "Você agora está falando {lang}.\r\n",
        "language.unknown_lang": "Você não tem '{lang}' na sua lista de línguas.\r\n",
        "language.usage": "Uso: language | language falar <lang> | language aprender <lang>\r\n",
        "look.body": "{description}\r\n",
        "look.corpse_line": "  - o cadáver de {c_item_corpse}{name}{c_reset}\r\n",
        "look.header": "=== {c_header}{name}{c_reset} ===\r\n",
        "look.mob_line": "  - {c_mob}{name}{c_reset} (HP: {hp}/{max_hp})\r\n",
        "look.no_weather": "O ar está parado.\r\n",
        "look.node_line": "  - {c_node}{name}{c_reset}\r\n",
        "look.corpse_jaz": "  {c_corpse}O cadáver de {name} jaz aqui.\r\n",
        "look.ground.f.pl": "  {c_item_ground}{qty}× {name} jazem esquecidas aqui.{c_reset}\r\n",
        "look.ground.f.sg": "  {c_item_ground}Uma {name} jaz esquecida aqui.{c_reset}\r\n",
        "look.ground.flavor": "  {c_item_ground}{flavor}{c_reset}\r\n",
        "look.ground.lore.f.sg": "  {c_item_ground}Uma {name} {verb}.{c_reset}\r\n",
        "look.ground.lore.m.sg": "  {c_item_ground}Um {name} {verb}.{c_reset}\r\n",
        "look.ground.m.pl": "  {c_item_ground}{qty}× {name} jazem esquecidos aqui.{c_reset}\r\n",
        "look.ground.m.sg": "  {c_item_ground}Um {name} jaz esquecido aqui.{c_reset}\r\n",
        "look.ground_line": "  {c_item_ground}No chão:{c_reset} {qty}× {name}.\r\n",
        "look.nodes_header": "Você vê aqui:\r\n",
        "look.weather": "O clima está: {weather}.\r\n",
        "mail.deleted": "Mail {mid} deletado.\r\n",
        "mail.empty_body": "Corpo não pode ser vazio.\r\n",
        "mail.empty_inbox": "Sua caixa postal está vazia.\r\n",
        "mail.empty_subject": "Assunto não pode ser vazio.\r\n",
        "mail.inbox_header": "=== Caixa postal ({total} mensagens, {unread} não lidas) ===\r\n",
        "mail.list_line": "  {marker} {mid} de {sender}: {subject}\r\n",
        "mail.marker_unread": "*",
        "mail.no_recipient": "Enviar pra quem? Use: mail <user> = <assunto> / <corpo>\r\n",
        "mail.no_such_mail": "Mail não encontrado.\r\n",
        "mail.no_such_player": "Não há '{name}' online.\r\n",
        "mail.not_your_mail": "Esse mail não é pra você.\r\n",
        "mail.read_body": "{body}\r\n",
        "mail.read_header": "=== {mid} de {sender} em {sent_at} ===\r\n",
        "mail.read_subject": "Assunto: {subject}\r\n",
        "mail.self_mail": "Você não pode mandar mail pra si mesmo.\r\n",
        "mail.sent": "Mail enviado pra {name} (id: {mid}).\r\n",
        "mail.unavailable": "Correio não está disponível.\r\n",
        "mail.usage": "Uso: mail | mail <user> = <assunto> / <corpo> | mail ler <id> | mail deletar <id>\r\n",
        "mail.you_have": "Você tem {count} mail não lida. Use 'mail' pra ler.\r\n",
        "messenger.arrived_recipient": "Um mensageiro chega e entrega uma carta de {name}: {subject}\r\n",
        "messenger.arrived_sender": "Seu mensageiro entregou a mensagem para {name}.\r\n",
        "messenger.sent": "Você contratou um mensageiro para entregar a {name} (chega em ~{ticks} ticks).\r\n",
        "messenger.usage": "Uso: mail <user> = <subject> / <body> [via courier]\r\n",
        "move.cant": "Você não pode ir por ali.\r\n",
        "move.no_direction": "Ir para onde? Use uma direção (norte, sul, etc).\r\n",
        "move.you_went": "Você foi para {direction}.\r\n",
        "needs.already_full": "Você está saciado. Não aguenta mais.\r\n",
        "needs.bar_critical": "##........",
        "needs.bar_empty": "..........",
        "needs.bar_full": "##########",
        "needs.bar_high": "##########",
        "needs.bar_low": "####......",
        "needs.bar_mid": "######....",
        "needs.bar_partial": "########..",
        "needs.drink_others": "{actor} bebe de {name}.\r\n",
        "needs.drink_you": "Você bebe de {name}. Sede - {amount}.\r\n",
        "needs.eat_others": "{actor} come {name}.\r\n",
        "needs.eat_you": "Você come {name}. Fome - {amount}.\r\n",
        "needs.header": "=== Suas necessidades ===\r\n",
        "needs.hp": "  HP:     [{bar}] {value}/{max}\r\n",
        "needs.hunger": "  Fome:   [{bar}] {value}/{max}\r\n",
        "needs.level": "  Nível:  {level}  |  XP: {xp}/{next}\r\n",
        "needs.not_drinkable": "{name} não é bebível.\r\n",
        "needs.not_edible": "{name} não é comestível.\r\n",
        "needs.not_hungry": "Você não está com fome.\r\n",
        "needs.not_thirsty": "Você não está com sede.\r\n",
        "needs.skills": "  Skills: gather={gather}  cook={cook}  forge={forge}\r\n",
        "needs.thirst": "  Sede:   [{bar}] {value}/{max}\r\n",
        "prompt": "> ",
        "recipes.header": "=== Receitas conhecidas ({count}) ===\r\n",
        "recipes.line": "  {num}. {name} (id: {id})\r\n",
        "recipes.none": "Você ainda não conhece nenhuma receita. Encontre pergaminhos (study <scroll>).\r\n",
        "room.not_found": "Você não está em lugar nenhum.\r\n",
        "skin.error.fail": "Você tenta esfolar, mas estraga a peça.\r\n",
        "skin.error.empty": "O cadáver já foi esfolado até o último retalho.\r\n",
        "skin.error.no_loader": "Não há carregador de mobs.\r\n",
        "skin.error.no_mob": "Esse corpo não corresponde a nenhuma criatura conhecida.\r\n",
        "skin.error.cooldown": "Você acabou de esfolar — espere um pouco.\r\n",
        "skin.error.level_too_low": "Você precisa do nível {level} para esfolar isso.\r\n",
        "skin.error.no_skin": "Não há nada para esfolar.\r\n",
        "skin.error.no_tool": "Você precisa de uma ferramenta: {tool}.\r\n",
        "skin.error.no_yield": "Você não conseguiu nada.\r\n",
        "skin.error.not_skinable": "Você não pode esfolar isso.\r\n",
        "skin.error.skill_too_low": "Você precisa de {skill} {level} para esfolar isso.\r\n",
        "skin.got_yield": "Você consegue {qty}x {name}.\r\n",
        "skin.must_kill_first": "Você precisa matar o mob antes de esfolar.\r\n",
        "skin.nothing_here": "Não há nada para esfolar aqui.\r\n",
        "skin.success": "Você esfola {name} e obtém {yield_qty}x {yield_name}.\r\n",
        "socials.header": "=== Sociais disponíveis ({count}) ===\r\n",
        "socials.none_loaded": "(nenhum social carregado)\r\n",
        "socials.not_found": "(social '{name}' não encontrado)\r\n",
        "socials.nothing_here": "Não há '{name}' aqui.\r\n",
        "socials.room_sees_emote": "{actor} {action}.\r\n",
        "socials.usage": "Uso: emote <ação>.\r\n",
        "socials.you_emote": "Você {action}.\r\n",
        "study.already_known": "Você já sabe: {name} (id: {id}).\r\n",
        "study.learned": "Você aprendeu: {name} (id: {id}).\r\n",
        "study.no_recipe": "Este pergaminho não tem uma receita.\r\n",
        "study.no_target": "Estudar o quê?\r\n",
        "study.not_found": "Você não tem um pergaminho de receita para '{query}'.\r\n",
        "study.not_scroll": "Você não pode estudar {name}.\r\n",
        "study.nothing": "Não há nada para estudar aqui.\r\n",
        "surrender.not_in_combat": "Você não está em combate.\r\n",
        "surrender.you_surrender": "Você ergue as mãos e se rende. A luta termina.\r\n",
},
}


def _format(template: str, **kwargs: Any) -> str:
    try:
        return template.format(**kwargs)
    except KeyError:
        return template


def _bar_for(value: int, max_value: int, lang: str) -> str:
    if max_value <= 0:
        pct = 1.0
    else:
        pct = max(0.0, min(1.0, value / max_value))
    if pct >= 0.95:
        key = "needs.bar_full"
    elif pct >= 0.75:
        key = "needs.bar_high"
    elif pct >= 0.50:
        key = "needs.bar_mid"
    elif pct >= 0.20:
        key = "needs.bar_low"
    else:
        key = "needs.bar_empty"
    strings = TRANSLATIONS.get(lang, TRANSLATIONS["pt"])
    return strings.get(key) or TRANSLATIONS["pt"].get(key, "")


class PlayerSession:
    """Sessão conectada de um jogador — todo o estado per-player vive aqui.

        A `PlayerSession` é o "ator" do servidor telnet. Ela:
        - Lê linhas do socket e despacha via `CommandRegistry`
        - Mantém a `current_room`, `lang` e o `craft_state`
        - Sincroniza com o `TagStore` (componentes ECS)
        - Subscreve eventos do `EventBus` (tick, damage, death, corpse)
        - Centraliza a i18n (`t()`, `pick()`) e I/O (`write()`, `write_line()`)
        - Se registra no `SessionRegistry` do Hermes (se injetado) pra
          receber tells/gossips direcionados

        A entity_id do player (ex: P000000000123) é derivada do peer
        e funciona como chave no TagStore. Componentes iniciais:
        Health, Weapon, Defense, Soul, Position, Inventory, Skills, Character.
        """
    def __init__(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        *,
        tag_store: TagStore,
        room_loader: RoomLoader,
        registry: CommandRegistry,
        bus: EventBus | None = None,
        node_loader: "NodeLoader | None" = None,
        mob_loader: "MobLoader | None" = None,
        npc_loader: "Any | None" = None,  # NpcLoader (imported lazily to avoid cycle)
        material_loader: "MaterialLoader | None" = None,
        object_loader: "ObjectLoader | None" = None,
        recipe_loader: "RecipeLoader | None" = None,
        speech_loader: "SpeechLoader | None" = None,
        session_registry: "SessionRegistry | None" = None,
        hermes: "Hermes | None" = None,
        default_lang: str = "pt",
        spawn_room: str = "R010101020001",
    ) -> None:
        self.reader = reader
        self.writer = writer
        self._tag_store = tag_store
        self._room_loader = room_loader
        self._session_registry = session_registry
        self._hermes = hermes
        self._node_loader = node_loader
        self._mob_loader = mob_loader
        # Slice 3 (2026-09-05): NPC imortal (kind=npc, is_attackable=False).
        # Loader próprio (prefixo VNUM 'N'). Pode ser None em testes que não
        # passam npc_loader.
        self._npc_loader = npc_loader
        self._material_loader = material_loader
        self._object_loader = object_loader
        self._recipe_loader = recipe_loader
        self._speech_loader = speech_loader
        # Contexto de conversa/comércio é apenas uma referência a registros
        # declarativos; não contém falas nem regras de NPC codificadas.
        self.dialogue_context: dict[str, str] | None = None
        self._registry = registry
        self._bus = bus
        self.lang: str = default_lang
        self._spawn_room: str = spawn_room
        self.current_room: str = spawn_room
        self.magic_debug: bool = os.environ.get("YGGDRASIL_DEV") == "1"
        self.alive: bool = True
        peer = writer.get_extra_info("peername")
        self.peer = f"{peer[0]}:{peer[1]}" if peer else "?"
        self.entity_id: str = self._derive_entity_id()
        # Craft state
        self.craft_state: dict | None = None
        # Toggles de comunicação (Hermes). True = bloqueado.
        # notell: bloqueia tells. nogossip: bloqueia gossip. noshout: bloqueia shout/holler.
        # nograts: bloqueia grats. noauction: bloqueia auction. nosummon: bloqueia page.
        # away: marca como ausente (visível em who). norepeat: não recebe echo do próprio say.
        self.toggles: dict[str, bool] = {
            "notell": False, "nogossip": False, "noshout": False,
            "nograts": False, "noauction": False, "nosummon": False,
            "away": False, "norepeat": False,
            "nocolor": False,  # 2026-08-11: cores ON por default
        }
        # Línguas conhecidas (Hermes slice 2c). dict lang_code → comprehension_level (0-100).
        # default_lang = 100 (nativa). Outras = 0 (não conhece).
        # O Hermes usa isso pra garble mensagens de quem fala em língua desconhecida.
        self.languages: dict[str, int] = {
            default_lang: 100,
            "en": 100 if default_lang == "en" else 0,
            "pt": 100 if default_lang == "pt" else 0,
        }
        # Codex de magia (Hécate slice 1). v0.2: tudo grátis (8 verbos + 6 elem t1
        # + 3 advérbios). v0.3+ popula via `study` (slice 3).
        self.codex: dict[str, set[str]] = {
            "known_verbs": {
                "cast", "evoke", "abjure", "enchant", "illude",
                "divine", "necromance", "transmute",
            },
            "known_elements": {
                "ignis.t1", "aer.t1", "terra.t1", "aqua.t1",
                "glacies.t1", "fulmen.t1",
            },
            "known_adverbs": {"self", "target", "room"},
            "known_fusions": set(),  # slice 2 preenche
        }
        # Metadados transitórios injetados pela bridge web local. Não são
        # necessários para telnet convencional e nunca contêm credenciais.
        self.web_session: dict[str, str] | None = None
        # Inicializa componentes
        self._init_player_components()
        # Subscreve
        if self._bus is not None:
            self._bus.subscribe("tick", self._on_tick)
            self._bus.subscribe("damage", self._on_damage)
            self._bus.subscribe("death", self._on_death_event)
            self._bus.subscribe("corpse_created", self._on_corpse_created)
            self._bus.subscribe("corpse_decayed", self._on_corpse_decayed)
            self._bus.subscribe("spell_cast", self._on_spell_cast)
            self._bus.subscribe("spell_failed", self._on_spell_failed)
            self._bus.subscribe("study_result", self._on_study_result)
            self._bus.subscribe("ghost_entered", self._on_ghost_entered)
            self._bus.subscribe("resurrection", self._on_resurrection)
            self._bus.subscribe("soul_sphere_acquired", self._on_soul_sphere_acquired)
        log.info(
            "PlayerSession inicializada: peer=%s lang=%s entity=%s",
            self.peer, self.lang, self.entity_id,
        )

    def _derive_entity_id(self) -> str:
        h = abs(hash(self.peer)) % 10**12
        return f"P{h:012d}"

    def _init_player_components(self) -> None:
        needs_mod.init_needs(self._tag_store, self.entity_id)
        component_mod.attach(
            self._tag_store, self.entity_id,
            Component(name="Health", tags={"hp": PLAYER_MAX_HP, "max_hp": PLAYER_MAX_HP, "regen": 0}),
        )
        component_mod.attach(
            self._tag_store, self.entity_id,
            Component(name="Stamina", tags={"stamina": 100, "max_stamina": 100, "regen": 1}),
        )
        component_mod.attach(
            self._tag_store, self.entity_id,
            Component(name="Weapon", tags={
                "damage_dice": PLAYER_DAMAGE_DICE,
                "damage_type": PLAYER_DAMAGE_TYPE,
                "speed": PLAYER_WEAPON_SPEED,
            }),
        )
        component_mod.attach(
            self._tag_store, self.entity_id,
            Component(name="Defense", tags={"armor_class": PLAYER_DEFENSE}),
        )
        from engines.izanami.soul import bind_soul
        bind_soul(self._tag_store, self.entity_id)
        position_mod.set_position(self._tag_store, self.entity_id, self.current_room, tick=0)
        # Angra
        inv_mod.Inventory.init(self._tag_store, self.entity_id)
        skills_mod.init_skills(self._tag_store, self.entity_id)
        char_mod.init_character(self._tag_store, self.entity_id)
        # Hécate: MP pool (slice 1: 100 MP, 2/tick regen base)
        from engines.hecate.mana import init_mana
        init_mana(self._tag_store, self.entity_id, max_mp=100, base_regen=2)
        heritage_mod.init_identity(self._tag_store, self.entity_id)
    def t(self, key: str, **kwargs: Any) -> str:
        """Busca template i18n, aplica substituição de placeholders e cores.

        Ordem importante:
        1. Aplica tokens `{c_X}` PRIMEIRO (vira códigos ANSI ou vazio).
        2. Depois aplica str.format() com kwargs (placeholders normais).

        Se inverter a ordem, `str.format()` quebra com KeyError nos
        tokens `{c_X}` (que não estão em kwargs) e `_format` retorna
        o template intacto.
        """
        strings = TRANSLATIONS.get(self.lang, TRANSLATIONS["pt"])
        template = strings.get(key) or TRANSLATIONS["pt"].get(key, "")
        # 1. Cores (tokens {c_X} viram ANSI ou vazio)
        nocolor = bool(self.toggles.get("nocolor", False))
        template = apply_colors(template, enabled=not nocolor)
        # 2. Format com kwargs (placeholders normais {name}, {hp}, etc)
        return _format(template, **kwargs)

    def _enable_web_session(self, raw: str) -> None:
        """Ativa o protocolo de status para uma conexão oriunda da bridge local."""
        try:
            payload = json.loads(raw)
        except (TypeError, ValueError):
            return
        character_key = str(payload.get("characterKey", ""))[:64]
        display_name = str(payload.get("displayName", ""))[:80]
        requested_heritage = str(payload.get("heritage", ""))[:32]
        requested_vocation = str(payload.get("vocation", ""))[:32]
        if character_key:
            old_entity_id = self.entity_id
            if character_key != old_entity_id:
                if self._session_registry is not None:
                    self._session_registry.unregister(old_entity_id)
                initial_tags = self._tag_store._tags.pop(old_entity_id, {})
                persisted = load_json(player_path(character_key), {})
                persisted_tags = persisted.get("tags") if isinstance(persisted, dict) else None
                self._tag_store._tags[character_key] = persisted_tags if isinstance(persisted_tags, dict) else initial_tags
                self.entity_id = character_key
                if self._session_registry is not None:
                    self._session_registry.register(self.entity_id, self)
            persisted_room = persisted.get("current_room") if isinstance(persisted, dict) else None
            component_room = position_mod.get_position(self._tag_store, self.entity_id)
            # Desenvolvimento sempre parte do Limbo, ainda que a personagem
            # tenha uma posição persistida. O fluxo público segue normal.
            requested_room = self._spawn_room if os.environ.get("YGGDRASIL_DEV") == "1" else (
                persisted_room if isinstance(persisted_room, str) else component_room
            )
            self.current_room = self._reconcile_room(requested_room)
            position_mod.set_position(self._tag_store, self.entity_id, self.current_room, tick=0)
            self.web_session = {
                "characterKey": character_key,
                "displayName": display_name or character_key,
            }
            # Sincroniza self.name com o display name (binding 2026-08-24 — antes
            # _actor_name caía em session.peer "127.0.0.1:51255" e o say mostrava
            # IP em vez do nome do personagem).
            self.name = display_name or character_key
            migrated_devkit = False
            if os.environ.get("YGGDRASIL_DEV") == "1":
                migrated_devkit = _strip_legacy_devkit(self._tag_store, self.entity_id)
            heritage_mod.init_identity(self._tag_store, self.entity_id)
            if requested_heritage:
                heritage_mod.choose_heritage(self._tag_store, self.entity_id, requested_heritage)
            if requested_vocation:
                heritage_mod.choose_vocation(self._tag_store, self.entity_id, requested_vocation)
            if migrated_devkit:
                self._save_web_state()
                log.info("Perfil DEV legado migrado sem devkit automático: %s", self.entity_id)

    def _reconcile_room(self, requested_room: object) -> str:
        """Retorna uma sala carregada; estados antigos nunca deixam a sessão sem lugar."""
        candidate = str(requested_room or "")
        if candidate and self._room_loader.get(candidate) is not None:
            return candidate
        fallback = getattr(self, "_spawn_room", "R010101020001")
        if self._room_loader.get(fallback) is not None:
            if candidate:
                log.warning(
                    "Sala persistida inválida para %s: %s; retornando a %s",
                    self.entity_id, candidate, fallback,
                )
            return fallback
        raise RuntimeError(f"A sala inicial configurada não foi carregada: {fallback}")

    def _save_web_state(self) -> None:
        if self.web_session is None:
            return
        save_json(player_path(self.entity_id), {
            "current_room": self.current_room,
            "tags": self._tag_store.get_all(self.entity_id),
            "saved_at": int(asyncio.get_running_loop().time() * 1000),
        })

    def _web_status(self) -> dict[str, Any]:
        health = component_mod.get(self._tag_store, self.entity_id, "Health")
        mana = component_mod.get(self._tag_store, self.entity_id, "Mana")
        stamina = component_mod.get(self._tag_store, self.entity_id, "Stamina")
        location = self._location_context()
        room = self._room_loader.get(self.current_room) or {}
        exits = room.get("exits", {})
        exits_list = list(exits.keys()) if isinstance(exits, dict) else []
        inventory: list[dict[str, Any]] = []
        for item in inv_mod.Inventory.get_items(self._tag_store, self.entity_id):
            vnum = str(item.get("vnum", ""))
            name = vnum or "objeto"
            if self._object_loader is not None and vnum:
                blueprint = self._object_loader.get(vnum)
                if blueprint is not None:
                    name = self.pick(blueprint.get("name", {}), self.lang) or name
            if name == vnum and self._material_loader is not None and vnum:
                material = self._material_loader.get(vnum)
                if material is not None:
                    name = self.pick(material.get("name", {}), self.lang) or name
            crafted_id = str(item.get("crafted_id", ""))
            crafted = inv_mod.Inventory.get_crafted_item(self._tag_store, self.entity_id, crafted_id) if crafted_id else None
            metadata = dict(crafted.get("metadata", {})) if isinstance(crafted, dict) else {}
            quality = metadata.get("quality", {}) if isinstance(metadata.get("quality", {}), dict) else {}
            if isinstance(crafted, dict):
                name = str(crafted.get("name", name) or name)
            serialized_item: dict[str, Any] = {
                "name": name,
                "quantity": int(item.get("qty", item.get("quantity", 1)) or 1),
                "vnum": vnum,
            }
            if quality:
                serialized_item["quality"] = {
                    "key": str(quality.get("key", "common")),
                    "label": str(quality.get("label", "Comum")),
                    "multiplier": float(quality.get("multiplier", 1)),
                    "creatorName": str(quality.get("creator_name", "")),
                }
            inventory.append(serialized_item)
        wallets = load_json("midas/wallets.json", {})
        quests = load_json("moiras/quests.json", {})
        reputations = load_json("tyr/reputation.json", {})
        citadel = load_json("citadel/sarn.json", {})
        mutation = component_mod.get(self._tag_store, self.entity_id, "Mutation")
        archetype = component_mod.get(self._tag_store, self.entity_id, "Archetype")
        heritage = component_mod.get(self._tag_store, self.entity_id, "Heritage")
        abilities = component_mod.get(self._tag_store, self.entity_id, "Abilities")
        character_quests = quests.get(self.entity_id, {}) if isinstance(quests, dict) else {}
        character_reputations = reputations.get(self.entity_id, {}) if isinstance(reputations, dict) else {}
        raw_spell_effects = self._tag_store.get(self.entity_id, "component.SpellEffect", "[]")
        try:
            spell_effects = json.loads(raw_spell_effects) if isinstance(raw_spell_effects, str) else list(raw_spell_effects)
        except (json.JSONDecodeError, TypeError):
            spell_effects = []
        active_effects = [
            {
                "id": str(effect.get("id", effect.get("name", effect.get("stat", "arcano")))),
                "remainingTicks": int(effect.get("ticks_remaining", effect.get("remaining_ticks", 0)) or 0),
                "damageType": str(effect.get("damage_type", "")),
                "modifier": int(effect.get("modifier", 0) or 0),
            }
            for effect in spell_effects if isinstance(effect, dict)
        ]
        combat_states = sorted(
            key.rsplit(".", 1)[-1]
            for key in self._tag_store.get_keys(self.entity_id)
            if key.startswith("component.States.")
            and not key.endswith("_ticks")
            and self._tag_store.get(self.entity_id, key) is True
        )
        corruption_amount = int(self._tag_store.get(self.entity_id, "component.AngraCorruption.amount", 0) or 0)
        corruption = (
            {
                "amount": corruption_amount,
                "expiresAt": int(float(self._tag_store.get(self.entity_id, "component.AngraCorruption.expires_at", 0) or 0)),
                "source": str(self._tag_store.get(self.entity_id, "component.AngraCorruption.source", "angra")),
            }
            if corruption_amount > 0 else None
        )
        raw_calendar = self._tag_store.get("WORLD", "jordh.calendar", "{}")
        try:
            calendar = json.loads(raw_calendar) if isinstance(raw_calendar, str) else {}
        except json.JSONDecodeError:
            calendar = {}
        from engines.izanami.ghost import get_ghost_expires_at, is_ghost
        from engines.izanami.spheres import get_sphere_bonuses, list_spheres
        world_tick = int(getattr(self, "current_tick", 0) or 0)
        ghost_active = is_ghost(self._tag_store, self.entity_id)
        ghost_expires_at = get_ghost_expires_at(self._tag_store, self.entity_id) if ghost_active else 0
        soul_spheres = list_spheres(self.entity_id)
        return {
            "characterName": self.web_session.get("displayName", self.entity_id) if self.web_session else self.entity_id,
            "characterKey": self.web_session.get("characterKey", self.entity_id) if self.web_session else self.entity_id,
            "hp": int(health.get("hp", 0)) if health else 0,
            "maxHp": int(health.get("max_hp", 0)) if health else 0,
            "mana": int(mana.get("mp", 0)) if mana else 0,
            "maxMana": int(mana.get("max_mp", 0)) if mana else 0,
            "stamina": int(stamina.get("stamina", 0)) if stamina else 0,
            "maxStamina": int(stamina.get("max_stamina", 0)) if stamina else 0,
            "level": int(char_mod.get_level(self._tag_store, self.entity_id)),
            "xp": int(char_mod.get_xp(self._tag_store, self.entity_id)),
            "xpToNext": int(char_mod.get_xp_to_next(self._tag_store, self.entity_id)),
            "location": {
                "id": self.current_room,
                "name": location["roomName"],
                "zoneId": location["zoneId"],
                "zoneName": location["zoneName"],
                "continentName": location["continentName"],
                "regionName": location["regionName"],
                "districtName": location["districtName"],
                "exits": exits_list,
            },
            "inventory": inventory,
            "systems": {
                "wallet": int(wallets.get(self.entity_id, 40)) if isinstance(wallets, dict) else 40,
                "timePhase": str(self._tag_store.get("WORLD", "kairos.phase", "dawn")),
                "calendar": calendar,
                "className": str(archetype.get("name", "errante")) if archetype else "errante",
                "heritage": heritage.tags if heritage else {},
                "abilities": abilities.tags if abilities else {},
                "vocationTree": heritage_mod.vocation_tree(self._tag_store, self.entity_id),
                "quests": [
                    {"id": str(quest_id), "progress": int(quest.get("progress", 0)), "done": bool(quest.get("done", 0))}
                    for quest_id, quest in character_quests.items() if isinstance(quest, dict)
                ],
                "factions": {str(name): int(value) for name, value in character_reputations.items()},
                "mutation": mutation.tags if mutation else {},
                "combat": {"states": combat_states, "effects": active_effects, "corruption": corruption},
                "soul": {
                    "isGhost": ghost_active,
                    "room": self.current_room if ghost_active else "",
                    "expiresAt": ghost_expires_at,
                    "remainingTicks": max(0, ghost_expires_at - world_tick) if ghost_active else 0,
                    "spheres": soul_spheres,
                    "bonuses": get_sphere_bonuses(self.entity_id),
                },
                "citadel": {
                    "cityId": str(citadel.get("city_id", "omphalia")),
                    "name": str(citadel.get("name", "Omphália")),
                    "cycle": int(citadel.get("cycle", 0)),
                    "population": citadel.get("population", {}),
                    "mayor": citadel.get("leaders", {}).get("mayor", {}),
                    "market": citadel.get("market", {}),
                    "defense": citadel.get("defense", {}),
                    "campaign": citadel.get("campaign", {}),
                    "projects": citadel.get("projects", {}),
                    "relations": citadel.get("relations", {}),
                } if isinstance(citadel, dict) else {},
            },
            "updatedAt": int(asyncio.get_running_loop().time() * 1000),
        }

    async def _emit_web_status(self) -> None:
        if self.web_session is None or not self.alive:
            return
        frame = json.dumps(self._web_status(), ensure_ascii=False, separators=(",", ":"))
        await self.write(f"\x1b]9;AET_STATUS;{frame}\x07")

    def _location_context(self) -> dict[str, str]:
        """Projeta os metadados de cartografia para a língua da sessão."""
        raw = self._room_loader.location_context(self.current_room)

        def text(value: Any, fallback: str) -> str:
            if isinstance(value, dict):
                return self.pick(value, self.lang) or fallback
            return str(value or fallback)

        return {
            "roomName": text(raw.get("room_name"), self.current_room),
            "zoneId": str(raw.get("zone_id", "")),
            "zoneName": text(raw.get("zone_name"), "Zona desconhecida"),
            "continentName": text(raw.get("continent_name"), "Continente desconhecido"),
            "regionName": text(raw.get("region_name"), "Região desconhecida"),
            "districtName": text(raw.get("district_name"), "Distrito da zona"),
        }

    async def _announce_zone_transition(self, previous_room: str) -> None:
        """Escreve uma única transição breve quando um comando cruza de zona."""
        if previous_room == self.current_room:
            return
        previous = self._room_loader.location_context(previous_room)
        current = self._location_context()
        if str(previous.get("zone_id", "")) == current["zoneId"]:
            return
        previous_name = self.pick(previous.get("zone_name", {}), self.lang) or "a zona anterior"
        if self.lang == "en":
            message = f"— The horizon changes: you leave {previous_name} and enter {current['zoneName']}, in {current['districtName']}."
        else:
            message = f"— O horizonte se altera: você deixa {previous_name} e entra em {current['zoneName']}, em {current['districtName']}."
        await self.write_line(message)

    def pick(self, text: dict[str, Any], lang: str | None = None) -> str:
        from yggdrasil import i18n as i18n_mod
        return i18n_mod.pick(text, lang or self.lang)

    async def write(self, text: str) -> None:
        if not self.alive:
            return
        try:
            self.writer.write(text.encode("utf-8"))
            await self.writer.drain()
        except (ConnectionError, asyncio.CancelledError):
            self.alive = False

    async def write_line(self, text: str = "") -> None:
        if text and not text.endswith("\r\n"):
            text = text + "\r\n"
        await self.write(text)

    async def show_prompt(self) -> None:
        await self.write(self.t("prompt"))

    async def send_banner(self) -> None:
        await self.write_line(self.t("banner.welcome"))
        if os.environ.get("YGGDRASIL_DEV") == "1":
            await self.write_line(
                "[MODO DEV ATIVO] A faca, o pergaminho e a faca de esfolar de teste estão soltos no chão do Limbo.\r\n"
            )
        await self.show_prompt()

    def _is_mob(self, entity_id: str) -> bool:
        return component_mod.has(self._tag_store, entity_id, "Mob")

    def _mob_display_name(self, mob_vnum: str) -> str:
        if self._mob_loader is None:
            return mob_vnum
        bp = self._mob_loader.get(mob_vnum)
        if bp is None:
            return mob_vnum
        return self.pick(bp.get("name", {}), self.lang)

    async def _on_tick(self, event: dict) -> None:
        if not self.alive:
            return
        self.current_tick = int(event.get("tick", getattr(self, "current_tick", 0)) or 0)
        try:
            needs_mod.tick_needs(self._tag_store, self.entity_id)
        except Exception as e:  # noqa: BLE001
            log.exception("tick_needs falhou para %s: %s", self.entity_id, e)
        try:
            from yggdrasil.movement import recover_stamina
            combat = component_mod.get(self._tag_store, self.entity_id, "Combat")
            if combat is None or not bool(combat.get("in_combat", False)):
                recover_stamina(self._tag_store, self.entity_id)
        except Exception as e:  # noqa: BLE001
            log.exception("recover_stamina falhou para %s: %s", self.entity_id, e)
        await self._emit_web_status()

    async def _on_damage(self, event: dict) -> None:
        if not self.alive:
            return
        # Se está em craft state, suprime notificações
        if self.craft_state is not None:
            return
        payload = event.get("payload", {})
        attacker = payload.get("attacker", "")
        defender = payload.get("defender", "")
        amount = int(payload.get("amount", 0))
        if not (attacker or defender):
            return
        if attacker == self.entity_id and self._is_mob(defender):
            name = self._mob_display_name(defender)
            if self.magic_debug and payload.get("via") == "spell":
                health = component_mod.get(self._tag_store, defender, "Health")
                remaining = int(health.get("hp", 0)) if health is not None else 0
                await self.write_line(
                    f"[DEPURAÇÃO/HÉCATE] dano aplicado: alvo={defender}, dano={amount}, vida_restante={remaining}."
                )
            if amount > 0:
                await self.write_line(self.t("attack.you_hit", name=name, amount=amount))
            else:
                await self.write_line(self.t("attack.you_missed", name=name))
            return
        if defender == self.entity_id and self._is_mob(attacker):
            name = self._mob_display_name(attacker)
            await self.write_line(self.t("attack.mob_hits_you", name=name, amount=amount))
            return

    async def _on_death_event(self, event: dict) -> None:
        if not self.alive:
            return
        if self.craft_state is not None:
            return
        payload = event.get("payload", {})
        entity_id = payload.get("entity", "")
        killer = payload.get("killer", "")
        if entity_id == self.entity_id:
            await self.write_line(self.t("attack.you_die"))
            return
        if killer == self.entity_id and self._is_mob(entity_id):
            name = self._mob_display_name(entity_id)
            await self.write_line(self.t("attack.mob_dies", name=name))
            # XP do mob → char level
            mob_comp = component_mod.get(self._tag_store, entity_id, "Mob")
            if mob_comp is not None:
                xp = int(mob_comp.get("xp_reward", 0))
                if xp > 0:
                    leveled, capped = char_mod.add_xp(self._tag_store, self.entity_id, xp)
                    await self.write_line(self.t("attack.xp_gain", amount=xp))
                    if capped:
                        await self.write_line("Você atingiu o nível máximo (100). Use 'remort' para renascer.")

    async def _on_spell_cast(self, event: dict) -> None:
        """Feedback do Hécate quando o cast do player foi resolvido com sucesso."""
        payload = event.get("payload", {})
        caster = event.get("caster") or payload.get("caster", "")
        if caster != self.entity_id:
            return
        verb = payload.get("verb", "?")
        element_word_pt = payload.get("element_word_pt", payload.get("element_word", "?"))
        scope = payload.get("scope", "self")
        cost = int(payload.get("mp_cost", 0))
        if self.magic_debug:
            target = str(payload.get("target") or event.get("target") or "sem alvo")
            targets = payload.get("targets", [])
            await self.write_line(
                f"[DEPURAÇÃO/HÉCATE] conjuração resolvida: verbo={verb}, elemento={element_word_pt}, "
                f"alvo_runtime={target}, alvos={targets}, custo_éter={cost}, escopo={scope}."
            )

        # v0.2.0+: usa a lore key do engine (romanceada, com cor) se disponível.
        # Fallback: mensagem genérica "hecate.cast.ok" (preserva compat).
        lore_key = payload.get("lore_key")
        if lore_key and lore_key != "hecate.fizzle.flavor_X":
            target_name = payload.get("target_name", "") or "?"
            caster_name = "você" if self.lang == "pt" else "you"
            # Constrói params: engine mandou lore_params (primary_category, n, etc)
            # + handler adiciona target_name / caster_name.
            params = dict(payload.get("lore_params") or {})
            params["target_name"] = target_name
            params["caster_name"] = caster_name
            # Aplica a cor do element ANTES do texto
            color = payload.get("lore_color", "c_damage")
            lore_text = self.t(lore_key, **params)
            if lore_text and not lore_text.startswith("hecate.lore."):
                # Envelopa com cor
                wrapped = f"{{{color}}}{lore_text}{{c_reset}}"
                await self.write_line(wrapped)
                return
        # Fallback: msg genérica
        text = self.t(
            "hecate.cast.ok",
            verb=verb, element=element_word_pt, scope=scope, cost=cost,
        )
        await self.write_line(text)

    async def _on_spell_failed(self, event: dict) -> None:
        """Feedback do Hécate quando o cast falhou (sem MP, cooldown, etc)."""
        payload = event.get("payload", {})
        caster = event.get("caster") or payload.get("caster", "")
        if caster != self.entity_id:
            return
        reason = payload.get("reason", "unknown")
        if self.magic_debug:
            target = str(payload.get("target") or event.get("target") or "sem alvo")
            await self.write_line(f"[DEPURAÇÃO/HÉCATE] conjuração falhou: motivo={reason}, alvo={target}.")
        # Slice 2: fizzle tem flavor_key próprio; renderiza flavor em vez da msg de erro
        if reason == "fizzle":
            flavor_key = payload.get("flavor_key", "hecate.fizzle.flavor_1")
            text = self.t(flavor_key)
            if not text or text == flavor_key:
                text = self.t("hecate.fizzle.generic")
            await self.write_line(text)
            return
        params = {k: v for k, v in payload.items() if k != "reason"}
        text = self.t(f"hecate.error.{reason}", **params)
        if not text or text.startswith("hecate.error."):
            # Fallback se a key não existir
            text = self.t("hecate.error.unknown", reason=reason)
        await self.write_line(text)

    async def _on_study_result(self, event: dict) -> None:
        """Feedback do Hécate quando o study_attempt resolve."""
        payload = event.get("payload", {})
        caster = event.get("caster") or payload.get("caster", "")
        if caster != self.entity_id:
            return
        if payload.get("ok"):
            codex_type = payload.get("codex_type", "?")
            target = payload.get("target", "?")
            await self.write_line(
                self.t("hecate.study.learned", codex_type=codex_type, target=target)
            )
            # Slice 3: session.codex é atualizado via comando `codex` (refetch do disco).
            # Auto-sync via engine exigiria passar hecate pro PlayerSession (slice 4+).
            return
        # Falha
        reason = payload.get("reason", "unknown")
        params = {k: v for k, v in payload.items()
                  if k not in ("ok", "caster", "codex_type", "target")}
        text = self.t(f"hecate.study.error.{reason}", **params)
        if not text or text.startswith("hecate.study.error."):
            text = self.t("hecate.study.error.unknown", reason=reason)
        await self.write_line(text)

    async def _on_corpse_created(self, event: dict) -> None:
        if not self.alive:
            return
        if self.craft_state is not None:
            return
        payload = event.get("payload", {})
        of = payload.get("of", "")
        killer = payload.get("killer", "")
        if killer == self.entity_id and self._is_mob(of):
            name = self._mob_display_name(of)
            await self.write_line(self.t("attack.corpse_drop", name=name))

    async def _on_corpse_decayed(self, event: dict) -> None:
        """Mostra a decomposição apenas a quem presencia o fim do cadáver."""
        if not self.alive or self.craft_state is not None:
            return
        payload = event.get("payload", {})
        if str(payload.get("room", "")) != self.current_room:
            return
        fallen = str(payload.get("of", ""))
        name = self._mob_display_name(fallen) if fallen and self._is_mob(fallen) else "um aventureiro"
        await self.write_line(f"O cadáver de {name} se decompõe e retorna à terra.")

    async def _on_ghost_entered(self, event: dict) -> None:
        payload = event.get("payload", {})
        if payload.get("entity") != self.entity_id:
            return
        soul_room = str(payload.get("soul_room", ""))
        if soul_room:
            self.current_room = soul_room
        await self.write_line("Sua alma se desprende do corpo. Você desperta no Portal das Almas, sem os pertences que ficaram sob a guarda do templo.")
        await self._emit_web_status()

    async def _on_resurrection(self, event: dict) -> None:
        payload = event.get("payload", {})
        if payload.get("entity") != self.entity_id:
            return
        room = str(payload.get("room", ""))
        if room:
            self.current_room = room
        await self.write_line("As Três Chamas reatam alma e corpo. Você retorna ao Santuário de Valedouro.")
        await self._emit_web_status()

    async def _on_soul_sphere_acquired(self, event: dict) -> None:
        payload = event.get("payload", {})
        if payload.get("entity") != self.entity_id:
            return
        result = payload.get("result", {})
        sphere = str(payload.get("sphere", "esfera"))
        if result.get("ok"):
            verb = "evolui" if result.get("action") == "evolved" else "vincula"
            await self.write_line(f"A alma derrotada deixa uma esfera: {sphere}. Seu legado {verb}.")
            await self._emit_web_status()

    async def run(self) -> None:
        log.info("jogador conectado: %s (lang=%s)", self.peer, self.lang)
        # Registra no SessionRegistry (Hermes usa pra tell/gossip)
        if self._session_registry is not None:
            self._session_registry.register(self.entity_id, self)
        # Notifica mail pendente (slice 2b)
        if self._hermes is not None:
            unread = self._hermes.notify_pending_mail(self.entity_id)
            if unread > 0:
                await self.write_line(
                    self.t("mail.you_have", count=unread)
                )
        try:
            await self.send_banner()
            while self.alive:
                line = await self.reader.readline()
                if not line:
                    break
                text = line.decode("utf-8", errors="replace").rstrip("\r\n")
                if text.startswith("@AETHERNUS_WEB "):
                    self._enable_web_session(text[len("@AETHERNUS_WEB "):])
                    await self._emit_web_status()
                    await self.show_prompt()
                    continue
                if not text:
                    await self.show_prompt()
                    continue
                previous_room = self.current_room
                await self._registry.dispatch(self, text)
                if not self.alive:
                    break
                await self._announce_zone_transition(previous_room)
                await self._emit_web_status()
                await self.show_prompt()
        except (ConnectionError, asyncio.IncompleteReadError, asyncio.CancelledError):
            pass
        finally:
            self.alive = False
            self._save_web_state()
            # Desregistra do SessionRegistry
            if self._session_registry is not None:
                self._session_registry.unregister(self.entity_id)
            if self._bus is not None:
                self._bus.unsubscribe("tick", self._on_tick)
                self._bus.unsubscribe("damage", self._on_damage)
                self._bus.unsubscribe("death", self._on_death_event)
                self._bus.unsubscribe("corpse_created", self._on_corpse_created)
                self._bus.unsubscribe("corpse_decayed", self._on_corpse_decayed)
                self._bus.unsubscribe("spell_cast", self._on_spell_cast)
                self._bus.unsubscribe("spell_failed", self._on_spell_failed)
                self._bus.unsubscribe("study_result", self._on_study_result)
            try:
                self.writer.close()
                await self.writer.wait_closed()
            except Exception:  # noqa: BLE001
                pass
            log.info("jogador desconectado: %s", self.peer)
